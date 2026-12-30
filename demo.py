"""オフラインで動作を確認する架空の2地点、5時刻。観測ではない。"""
import argparse
from datetime import date
from pathlib import Path

import snow


def rows():
    sample = []
    for clock, left, right in [("08:00", 37, 23), ("08:10", 38, 25),
                               ("09:00", 44, 30), ("09:10", None, 29), ("09:20", 43, None)]:
        for site, depth in (("001", left), ("002", right)):
            point = snow.observation(site, date(2000, 1, 1), clock, depth, None, 10, "")
            point.update(kind="synthetic", station_name="架空の値 / " + point["station_name"])
            sample.append(point)
    return sample


def create(out):
    snow.export(rows(), out, set(snow.SITES))
    snow.write_csv(out / "predictions.csv", [
        dict(station_id="001", captured_at="2000-01-01T09:00:00+09:00", estimate_cm="41"),
        dict(station_id="001", captured_at="2000-01-01T09:20:00+09:00", estimate_cm=""),
        dict(station_id="001", captured_at="2000-01-01T09:10:00+09:00", estimate_cm="46"),
    ])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-o", "--out", type=Path, default=Path("demo"))
    target = p.parse_args().out
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        p.error("既存ファイルを保護するため、空のフォルダか別の出力先を指定してください")
    create(target)
