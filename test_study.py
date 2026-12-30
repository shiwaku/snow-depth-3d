"""映像用の手順と実測の比較に対するオフライン試験。"""
import csv
import io
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch

import benchmark
import blind
import camera
from score import at

ROOT = Path(__file__).resolve().parent


class TestCameraPage(unittest.TestCase):
    def test_latest_link(self):
        template = ('<h1>白樺公園ライブカメラと気象の情報</h1>'
                    '<iframe src="//www.youtube.com/embed/{}?si=ignored"></iframe>')
        for vid in ("XZb4Zy0DmRQ", "JC0RRruX_5Y"):
            # フレームのURLと見出しを再現した最小限のHTML。実際の配信への接続は行わない。
            doc = io.BytesIO(template.format(vid).encode("utf-8"))
            doc.url = camera.PAGE
            doc.headers = Message()
            with patch("camera.urlopen", return_value=doc) as req:
                info = camera.identify(camera.fetch_page())
                self.assertEqual(req.call_args.args[0].full_url, camera.PAGE)
                self.assertEqual(info["watch_url"], f"https://www.youtube.com/watch?v={vid}")

    def test_unknown_camera(self):
        link = '<iframe src="https://www.youtube.com/embed/XZb4Zy0DmRQ"></iframe>'
        site = "<title>白樺公園</title>"
        for fragment in ("", site, link, site + link.replace(".com/", ".com.invalid/"),
                         site + link + link.replace("XZb4Zy0DmRQ", "JC0RRruX_5Y")):
            with self.subTest(fragment=fragment), self.assertRaises(ValueError):
                camera.identify(fragment)


class TestBenchmark(unittest.TestCase):
    def test_same_numbers_from_both_formats(self):
        import demo
        import snow
        with tempfile.TemporaryDirectory() as temp:
            d = Path(temp)
            snow.write_json(d / "example.json", demo.rows())
            snow.write_csv(d / "example.csv", demo.rows())
            reports = [benchmark.evaluate(benchmark.load_records(d / ("example." + ext)),
                                          at("2000-01-01 09:00")) for ext in ("json", "csv")]
        self.assertEqual(*reports)
        r = reports[0]
        self.assertEqual(r["calibration"]["n"], 2)
        self.assertEqual(r["all"]["n"], 2)
        self.assertEqual(r["rising"]["n"], 1)
        self.assertIsNone(r["all"]["image_mae_cm"])
        self.assertEqual(r["all"]["baselines"]["nearby"]["mae_cm"], 14)

    def test_hourly_and_gaps(self):
        records = [dict(station_id="001", observed_at=f"2000-01-01T{i:02}:00:00+09:00",
                        snow_depth_cm=cm) for i, cm in enumerate([14, 18, None, 22, 20])]
        result = benchmark.evaluate(records, at("2000-01-01 01:00"))
        self.assertEqual(result["calibration"]["n"], 1)
        self.assertEqual(result["missing_depth"], 1)
        self.assertEqual(result["all"]["n"], 3)
        self.assertEqual(result["all"]["baselines"]["lag_1h"]["n"], 2)
        self.assertEqual(result["all"]["baselines"]["lag_1h"]["mae_cm"], 3)
        self.assertIsNone(result["all"]["baselines"]["lag_10m"]["mae_cm"])
        self.assertEqual(result["rising"]["n"], 1)
        self.assertEqual(result["rising"]["baselines"]["lag_1h"]["mae_cm"], 4)

    def test_same_instant_comparisons_only(self):
        def read(t, cm, station="001"):
            return dict(observed_at="2026-12-30 " + t, station_id=station, snow_depth_cm=cm)

        def guess(t, cm):
            return dict(captured_at="2026-12-30 " + t, station_id="001", estimate_cm=cm)

        records = [read("08:00", 2), read("08:00", 1, "002"), read("09:00", 10),
                   read("09:00", 4, "002"), read("09:10", 0), read("09:20", None),
                   read("09:30", 16)]
        preds = [guess("09:00", "9"), guess("09:10", "0"), guess("09:20", "1"),
                 guess("09:30", ""), guess("09:00:01", "9"), guess("08:00", "1")]
        r = benchmark.evaluate(records, at("2026-12-30 09:00"), predictions=preds)
        self.assertEqual(r["calibration"]["constant_cm"], 2)
        self.assertEqual(r["calibration"]["median_difference_cm"], 1)
        self.assertEqual(r["prediction_status"], {"matched": 2, "no_exact_time": 1,
                         "no_observation": 1, "no_estimate": 1, "outside_period": 1})
        self.assertEqual(r["all"]["image_n"], 2)
        self.assertEqual(r["all"]["image_mae_cm"], 0.5)
        comp = r["all"]["baselines"]["nearby"]
        self.assertEqual((comp["paired"], comp["paired_image_mae_cm"], comp["gain_cm"]), (1, 1, 5))
        self.assertEqual(r["rising"]["baselines"]["lag_1h"]["gain_cm"], 7)
        self.assertEqual(r["all"]["baselines"]["lag_10m"]["n"], 1)
        with self.assertRaises(ValueError):
            benchmark.evaluate(records * 2, at("2026-12-30 09:00"))


class TestBlinding(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.frames = Path(temp.name) / "frames"
        self.trial = Path(temp.name) / "trial"
        self.frames.mkdir()
        # この試験では複製と照合だけを検査し、写真の代わりに異なるバイト列を使う。
        self.a = self.frames / "20261230-090000.jpg"
        self.b = self.frames / "20261229-235959.png"
        self.a.write_bytes(b"test-A")
        self.b.write_bytes(b"test-B")

    def test_roundtrip(self):
        self.assertEqual(blind.prepare(self.frames, self.trial), 2)
        key = blind.read_table(self.trial / "key.csv", blind.KEY_COLUMNS)
        self.assertEqual(len(set(row["sha256"] for row in key.values())), 2)
        with self.assertRaises(ValueError):
            blind.prepare(self.frames, self.trial)
        with self.assertRaises(ValueError):
            blind.reveal(self.trial)
        with (self.trial / "estimates.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(blind.ANSWER_COLUMNS)
            for label, row in reversed(list(key.items())):
                if row["sha256"] == blind.digest(self.a):
                    writer.writerow((label, "0", ""))
                else:
                    writer.writerow((label, "", "不明"))
        self.assertEqual(blind.reveal(self.trial), 2)
        with (self.trial / "predictions.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[1], ["001", "2026-12-29T23:59:59+09:00", ""])
        self.assertEqual(rows[2], ["001", "2026-12-30T09:00:00+09:00", "0"])
        with self.assertRaises(FileExistsError):
            blind.reveal(self.trial)

    def test_duplicate_and_replaced_bytes(self):
        self.b.write_bytes(self.a.read_bytes())
        with self.assertRaisesRegex(ValueError, "重複"):
            blind.prepare(self.frames, self.trial)
        self.assertFalse(self.trial.exists())
        self.b.write_bytes(b"another picture")
        blind.prepare(self.frames, self.trial)
        first = next((self.trial / "images").glob("frame-00001.*"))
        first.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "差し替"):
            blind.reveal(self.trial)


if __name__ == "__main__":
    unittest.main()
