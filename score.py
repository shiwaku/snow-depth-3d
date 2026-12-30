#!/usr/bin/env python3
"""AI推定CSVと町の実測を同一地点・同時刻で照合。未入力や欠測は0に置き換えない。"""
import argparse
import csv
import json
import math
import statistics
import sys
from datetime import datetime
from pathlib import Path
from snow import JST, SITES, write_json


def at(value):
    if "T" not in value and " " not in value:
        raise ValueError("撮影日時は日付と時刻の両方が必要です")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt.astimezone(JST) if dt.tzinfo else dt.replace(tzinfo=JST)


def average(values):
    return round(statistics.mean(values), 3) if values else None


def metrics(rows):
    scored = [r for r in rows if r["status"] == "matched"]
    both = [r for r in scored if r["other_error_cm"] is not None]
    return {
        "attempted": len(rows),
        "estimated": sum(r["estimate_cm"] is not None for r in rows),
        "matched": len(scored),
        "mae_cm": average([r["error_cm"] for r in scored]),
        "paired": len(both),
        "paired_mae_cm": average([r["error_cm"] for r in both]),
        "paired_other_mae_cm": average([r["other_error_cm"] for r in both]),
        "gain_cm": average([r["other_error_cm"]-r["error_cm"] for r in both])
    }


def score(observations, predictions):
    truth, seen, matched = {}, set(), []
    for item in observations:
        key = (item["station_id"], at(item["observed_at"]))
        if key in truth:
            raise ValueError(f"実測の重複 {key}")
        truth[key] = item["snow_depth_cm"]
    for p in predictions:
        station = p["station_id"].strip().zfill(3)
        stamp = at(p["captured_at"].strip())
        key = (station, stamp)
        if station not in SITES or key in seen:
            raise ValueError(f"地点番号が不明、または撮影時刻の重複 {key}")
        seen.add(key)
        raw = p["estimate_cm"].strip()
        est = float(raw) if raw else None
        if est is not None and (not math.isfinite(est) or est < 0):
            raise ValueError("推定値は0以上の数値または空欄にしてください")
        obs = truth.get(key)
        alt = truth.get(("002" if station == "001" else "001", stamp))
        status = "matched"
        if est is None:
            status = "no_estimate"
        elif key not in truth:
            status = "no_exact_time"
        elif obs is None:
            status = "no_observation"
        ok = status == "matched"
        matched.append(dict(station_id=station, captured_at=stamp.isoformat(), status=status,
                            estimate_cm=est, observed_cm=obs, other_cm=alt,
                            error_cm=abs(est-obs) if ok else None,
                            other_error_cm=abs(alt-obs) if ok and alt is not None else None))
    if not matched:
        raise ValueError("評価用の推定データがありません")
    return {"summary": metrics(matched),
            "by_station": {s: metrics([r for r in matched if r["station_id"] == s])
                           for s in sorted({r["station_id"] for r in matched})},
            "rows": matched}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("observations", type=Path)
    p.add_argument("predictions", type=Path)
    p.add_argument("-o", "--out", type=Path, default=Path("score.json"))
    a = p.parse_args()
    try:
        if a.out.resolve() in (a.observations.resolve(), a.predictions.resolve()):
            raise ValueError("出力は入力と異なるファイル名にしてください")
        with a.predictions.open(encoding="utf-8-sig", newline="") as f:
            result = score(json.loads(a.observations.read_text(encoding="utf-8")), csv.DictReader(f))
        write_json(a.out, result)
        print(json.dumps(result["summary"], ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        sys.exit(f"評価エラー: {e}")
