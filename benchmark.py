#!/usr/bin/env python3
"""白樺公園の推定を、画像なしの予測と同じ観測時刻で比較する。"""
import argparse
import csv
import json
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path
from statistics import median

from score import at, average, score
from snow import SITES, cm, write_json


def load_records(path):
    """snow.py の CSV と JSON に対応。積雪深0cmと欠測は別扱い。"""
    with path.open(encoding="utf-8-sig", newline="") as fp:
        source = csv.DictReader(fp) if path.suffix.lower() == ".csv" else json.load(fp)
        return [{"station_id": item["station_id"], "observed_at": item["observed_at"],
                 "snow_depth_cm": cm(item["snow_depth_cm"])} for item in source]


def comparisons(rows):
    """画像の推定不能や実測欠測があれば、その時刻はペア比較から外す。"""
    out = {}
    for key in ("constant", "nearby", "adjusted_nearby", "lag_10m", "lag_1h", "lag_24h"):
        valid = [(abs(r[key] - r["actual"]), r["image_error"])
                 for r in rows if r[key] is not None]
        pairs = [(base, img) for base, img in valid if img is not None]
        out[key] = {
            "n": len(valid),
            "mae_cm": average([x for x, _ in valid]),
            "paired": len(pairs),
            "paired_baseline_mae_cm": average([x for x, _ in pairs]),
            "paired_image_mae_cm": average([x for _, x in pairs]),
            "gain_cm": average([base - img for base, img in pairs]),
        }
    errors = [r["image_error"] for r in rows if r["image_error"] is not None]
    return {"n": len(rows), "image_n": len(errors), "image_mae_cm": average(errors),
            "baselines": out}


def evaluate(records, start, end=None, predictions=None, rise=3):
    if rise <= 0 or (end is not None and end < start):
        raise ValueError("集計期間または増加量が不正です")
    series = {s: {} for s in SITES}
    for row in records:
        station, t = row["station_id"], at(row["observed_at"])
        if station not in series or t in series[station]:
            raise ValueError(f"地点番号が不明、または実測の重複 {station} {t}")
        series[station][t] = row["snow_depth_cm"]
    local, other = series["001"], series["002"]
    history = [t for t in local if t < start and local[t] is not None]
    paired = [t for t in history if other.get(t) is not None]
    # 検証開始より前に得た情報だけから決定。未来の値で調整しない。
    fixed = median(local[t] for t in history) if history else None
    delta = median(local[t] - other[t] for t in paired) if paired else None

    def in_period(t):
        return start <= t and (end is None or t <= end)

    outcomes, estimates = Counter(), {}
    if predictions is not None:
        for row in score(records, predictions)["rows"]:
            if row["station_id"] != "001":
                raise ValueError("この検証には白樺公園（001）の推定だけを指定してください")
            t = at(row["captured_at"])
            if not in_period(t):
                outcomes["outside_period"] += 1
                continue
            outcomes[row["status"]] += 1
            if row["status"] == "matched":
                estimates[t] = row["error_cm"]

    times = sorted(t for t in local if in_period(t) and local[t] is not None)
    if not times:
        raise ValueError("期間内に白樺公園の有効な実測がありません")
    rows = []
    for t in times:
        ref = other.get(t)
        rows.append({
            "actual": local[t],
            "constant": fixed,
            "nearby": ref,
            "adjusted_nearby": ref + delta if ref is not None and delta is not None else None,
            "lag_10m": local.get(t - timedelta(minutes=10)),
            "lag_1h": local.get(t - timedelta(hours=1)),
            "lag_24h": local.get(t - timedelta(days=1)),
            "image_error": estimates.get(t),
        })
    rising = [r for r in rows if r["lag_1h"] is not None and r["actual"] - r["lag_1h"] >= rise]
    return {
        "station_id": "001", "start": start.isoformat(), "first": times[0].isoformat(),
        "last": times[-1].isoformat(), "missing_depth": sum(
            in_period(t) and value is None for t, value in local.items()),
        "range_cm": [min(local[t] for t in times), max(local[t] for t in times)],
        "calibration": {"n": len(history), "constant_cm": fixed, "paired": len(paired),
                        "median_difference_cm": delta},
        "prediction_status": dict(outcomes),
        "all": comparisons(rows),
        "rise_threshold_cm_in_1h": rise,
        "rising": comparisons(rising),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("observations", type=Path)
    p.add_argument("--start", type=at, required=True, help="評価開始日時。これより前を調整に使用")
    p.add_argument("--end", type=at, help="終了日時を含む。既定は入力データの末尾")
    p.add_argument("--predictions", type=Path, help="白樺公園の推定CSV。省略時は比較対象だけ集計")
    p.add_argument("--rise", type=int, default=3, help="1時間あたりの積雪深の増加量の下限（cm）")
    p.add_argument("-o", "--out", type=Path, help="保存先JSON。省略時は標準出力のみ")
    a = p.parse_args()
    if a.out and any(f and a.out.resolve() == f.resolve() for f in (a.observations, a.predictions)):
        raise ValueError("入力ファイルへの上書きはできません")
    predictions = None
    if a.predictions:
        with a.predictions.open(encoding="utf-8-sig", newline="") as fp:
            predictions = list(csv.DictReader(fp))
    result = evaluate(load_records(a.observations), a.start, a.end, predictions, a.rise)
    if a.out:
        write_json(a.out, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, csv.Error) as e:
        sys.exit(f"比較エラー: {e}")
