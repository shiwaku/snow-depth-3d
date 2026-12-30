"""実測データを再配布せずに実行するオフライン試験。"""
import csv
import io
import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
from unittest.mock import patch

import demo
import snow
from score import score

DAY = date(2000, 1, 1)


def report():
    clocks = [f"{i//60:02d}:{i%60:02d}" for i in range(10, 1441, 10)]
    return {
        "information": dict(title="当別町気象観測システム", list_name="気象時報",
                            date=[2000, 1, 1], time_values=clocks),
        "structure": [dict(element=[dict(fld=f, unit="cm")])
                      for f in ("snow_level", "snow_hour")],
        "data_values": [["0", "1"], ["-", "0"]] + [[None, None] for _ in range(141)]
                       + [["16", "2"]],
    }


class TestWeather(unittest.TestCase):
    def test_download(self):
        data = json.dumps(report()).encode()
        response = io.BytesIO(data)
        response.url = snow.report_url("001", DAY)
        with patch("urllib.request.urlopen", return_value=response) as request:
            points, raw = snow.download("001", DAY)
        self.assertEqual(request.call_args.args[0].full_url, response.url)
        self.assertEqual(raw, data)
        self.assertEqual([p["snow_depth_cm"] for p in points], [0, None, 16])
        self.assertEqual(points[-1]["observed_at"], "2000-01-02T00:00:00+09:00")

    def test_fields_units_and_date(self):
        data = report()
        expected = snow.parse_report(json.dumps(data), "001", DAY)
        data["structure"].reverse()
        for row in data["data_values"]:
            row.reverse()
        self.assertEqual(snow.parse_report(json.dumps(data), "001", DAY), expected)
        with self.assertRaises(ValueError):
            snow.parse_report(json.dumps(data), "001", date(2000, 2, 1))
        data["structure"][0]["element"][0]["unit"] = "m"
        with self.assertRaises(ValueError):
            snow.parse_report(json.dumps(data), "001", DAY)

    def test_archive(self):
        lines = ["白樺公園", "時刻,積雪深,時間降雪", "単位", ",cm,cm"]
        lines += [f"{i:02d}:00,{i},0" for i in range(1, 25)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "archive.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("station_daily_20000101.csv", "\n".join(lines).encode("cp932"))
            pts = snow.read_archive(path)
        self.assertEqual(len(pts), 24)
        self.assertEqual(pts[-1]["snow_depth_cm"], 24)
        self.assertEqual(pts[-1]["observed_at"], "2000-01-02T00:00:00+09:00")

    def test_offline_demo_and_map(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            folder = Path(tmp)
            demo.create(folder)
            for name in ["columns", "latest"]:
                data = json.loads((folder / (name + ".geojson")).read_text("utf-8"))
                features = data["features"]
                self.assertEqual([f["properties"]["snow_depth_m"] for f in features], [0.44, 0.3])
                for f in features:
                    self.assertEqual(f["properties"]["kind"], "synthetic")
                    if name == "columns":
                        ring = f["geometry"]["coordinates"][0]
                        self.assertEqual(ring[0], ring[-1])
                    else:
                        self.assertEqual(f["geometry"]["type"], "Point")
            with (folder / "predictions.csv").open(encoding="utf-8-sig", newline="") as fp:
                scores = score(demo.rows(), csv.DictReader(fp))
            self.assertEqual([r["status"] for r in scores["rows"]],
                             ["matched", "no_estimate", "no_observation"])
            self.assertEqual(scores["summary"]["mae_cm"], 3)

    def test_predictions(self):
        samples = [
            dict(station_id="001", captured_at="2000-01-01T00:00:00Z", estimate_cm="43"),
            dict(station_id="001", captured_at="2000-01-01 08:47", estimate_cm="15"),
            dict(station_id="002", captured_at="2000-01-01 09:00", estimate_cm=""),
        ]
        result = score(demo.rows(), samples)
        self.assertEqual(result["summary"]["matched"], 1)
        self.assertEqual(result["summary"]["mae_cm"], 1)
        self.assertEqual(result["summary"]["gain_cm"], 13)
        self.assertEqual([r["status"] for r in result["rows"]],
                         ["matched", "no_exact_time", "no_estimate"])
        with self.assertRaises(ValueError):
            score(demo.rows(), samples * 2)
        self.assertIsNone(score(demo.rows(), samples[1:])["summary"]["mae_cm"])
        samples[0]["estimate_cm"] = "0"
        self.assertEqual(score(demo.rows(), samples)["summary"]["mae_cm"], 44)


if __name__ == "__main__":
    unittest.main()
