#!/usr/bin/env python3
"""当別町気象時報の取得・変換。Python 3.10 以上、外部パッケージ不要。"""
import argparse
import csv
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

JST = timezone(timedelta(hours=9))
ENDPOINT = "https://tobetsu.tenki.ne.jp/json/weather_minutely.php"
ARCHIVE = "https://www.town.tobetsu.hokkaido.jp/soshiki/kensetsu/45044.html"
# 施設の代表点（経度、緯度）。センサー位置やカメラ位置とは別。
SITES = {
    "001": ("白樺公園", 141.51426, 43.22341, "https://mapcarta.com/ja/W565178407"),
    "002": ("西当別コミュニティーセンター", 141.44282, 43.19254, "https://mapcarta.com/ja/W566491810"),
}
CREDITS = "当別町気象観測システム / 施設位置 © OpenStreetMap contributors (ODbL), via Mapcarta"
MAX_BYTES = 2_000_000
RAW_NAME = re.compile(r"tobetsu-(001|002)-(\d{8})\.json")
MISSING = {"", "-", "--", "---", "欠測", "×", "－", "///", "－.－"}


def parse_day(value):
    return datetime.strptime(value, "%Y%m%d").date() if re.fullmatch(r"\d{8}", value) else date.fromisoformat(value)


def report_url(station, day):
    if station not in SITES:
        raise ValueError("地点は001または002を指定してください")
    return ENDPOINT + "?" + urllib.parse.urlencode(
        {"pnt": station, "trg": day.strftime("%Y%m%d"), "idx": ""}
    )


def cm(value):
    """欠測とゼロを区別。未知の表記は推測で補わない。"""
    if value is None or str(value).strip() in MISSING:
        return None
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]+(?:[.]0+)?", text):
        raise ValueError(f"想定外の積雪・降雪値 {text!r}")
    return int(text.split(".")[0])


def timestamp(day, clock):
    hour, minute = map(int, clock.split(":"))
    return (datetime(day.year, day.month, day.day, tzinfo=JST)
            + timedelta(hours=hour, minutes=minute)).isoformat(timespec="seconds")


def observation(station, day, clock, depth, snow, interval, source):
    return dict(observed_at=timestamp(day, clock), station_id=station,
                station_name=SITES[station][0], snow_depth_cm=cm(depth),
                hourly_snowfall_cm=cm(snow), interval_minutes=interval,
                report_date=day.isoformat(), report_time=clock, source_url=source)


def parse_report(payload, station, day):
    """1日144枠を検証。まだ観測されていない空行は出力しない。"""
    url = report_url(station, day)
    doc = json.loads(payload)
    try:
        info = doc["information"]
        if info["title"] != "当別町気象観測システム" or info["list_name"] != "気象時報":
            raise ValueError("当別町の気象時報ではありません")
        if list(map(int, info["date"])) != [day.year, day.month, day.day]:
            raise ValueError("要求した日付と応答日が異なります")
        time_values, rows = info["time_values"], doc["data_values"]
        fields = [el for group in doc["structure"] for el in group["element"]]
        names = [el["fld"] for el in fields]
        if len(set(names)) != len(names):
            raise ValueError("項目名に重複があります")
        i, j = names.index("snow_level"), names.index("snow_hour")
        if any(fields[k]["unit"] != "cm" for k in (i, j)):
            raise ValueError("積雪・降雪の単位がcmではありません")
        clocks = [f"{t//60:02}:{t%60:02}" for t in range(10, 1441, 10)]
        if time_values != clocks or len(rows) != len(clocks):
            raise ValueError("時刻または行数が10分間隔の気象時報と異なります")
        result = []
        for clock, row in zip(clocks, rows):
            if not isinstance(row, list) or len(row) != len(names):
                raise ValueError(f"{clock} の列数が一致しません")
            if all(x is None or str(x).strip() == "" for x in row):
                continue
            result.append(observation(station, day, clock, row[i], row[j], 10, url))
        return result
    except (TypeError, KeyError, IndexError) as error:
        raise ValueError("観測データの構造を確認してください") from error


def read_archive(path):
    """町の公開する月ごとの日報ZIPを展開せず読み込む。時報とは別集計。"""
    sites = {v[0]: k for k, v in SITES.items()}
    rows = []
    with zipfile.ZipFile(path) as archive:
        for z in archive.infolist():
            name = z.filename
            if not (z.flag_bits & 0x800):
                name = name.encode("cp437").decode("cp932")
            match = re.search(r"_daily_(\d{8})\.csv$", name)
            if match is None:
                continue
            if z.file_size > MAX_BYTES:
                raise ValueError("日報1件のサイズが上限を超えています")
            day = parse_day(match.group(1))
            raw = archive.read(z)
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("cp932")
            table = [r for r in csv.reader(text.splitlines()) if r]
            if len(table) < 28 or table[0][0] not in sites:
                raise ValueError(f"観測地点または行数が不明です {name}")
            station = sites[table[0][0]]
            i, j = table[1].index("積雪深"), table[1].index("時間降雪")
            if any(table[3][k] != "cm" for k in (i, j)):
                raise ValueError("CSVの単位がcmではありません")
            samples = [r for r in table if re.fullmatch(r"\d{2}:00", r[0])]
            if [r[0] for r in samples] != [f"{h:02}:00" for h in range(1, 25)]:
                raise ValueError(f"日報の時刻が一致しません {name}")
            for r in samples:
                rows.append(observation(station, day, r[0], r[i], r[j], 60, ARCHIVE))
    if not rows:
        raise ValueError(f"日報のCSVがありません {path}")
    return rows


def download(station, day):
    url = report_url(station, day)
    req = urllib.request.Request(url, headers={"User-Agent": "TobetsuSnowStudy/1.0",
                                              "Accept": "application/json, text/plain, */*"})
    with urllib.request.urlopen(req, timeout=20) as response:
        if urllib.parse.urlsplit(response.url).hostname != "tobetsu.tenki.ne.jp":
            raise ValueError("取得先が異なります")
        payload = response.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise ValueError("応答が大きすぎます")
    return parse_report(payload, station, day), payload


def geometry(lon, lat, columns):
    if not columns:
        return {"type": "Point", "coordinates": [lon, lat]}
    # 半径60 mの記号。観測範囲や積雪の広がりを表さない。
    from math import sin, cos, radians, tau
    ring = [[round(lon + 60 * cos(tau*i/32)/(111320*cos(radians(lat))), 7),
             round(lat + 60 * sin(tau*i/32)/111120, 7)] for i in range(32)]
    return {"type": "Polygon", "coordinates": [ring + [ring[0]]]}


def geojson(rows, columns=False):
    features = []
    for rec in rows:
        if rec["snow_depth_cm"] is None:
            continue
        station = rec["station_id"]
        _, lon, lat, location_url = SITES[station]
        props = dict(rec, snow_depth_m=rec["snow_depth_cm"]/100,
                     location_kind="facility_representative_point", location_url=location_url,
                     attribution=CREDITS)
        if columns:
            props["symbol_radius_m"] = 60
        features.append({"type": "Feature", "id": station,
                         "geometry": geometry(lon, lat, columns), "properties": props})
    return {"type": "FeatureCollection", "features": features, "attribution": CREDITS}


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
        tmp.write(data)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def write_json(path, data):
    atomic_write(path, (json.dumps(data, ensure_ascii=False, indent=2,
                                  allow_nan=False) + "\n").encode("utf-8"))


def write_csv(path, rows):
    import io
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
    atomic_write(path, buf.getvalue().encode("utf-8-sig"))


def export(rows, out, stations):
    if not rows:
        raise ValueError("観測行がありません。未観測または未配信の可能性があります")
    by_time = defaultdict(dict)
    for rec in rows:
        station, timestamp_ = rec["station_id"], rec["observed_at"]
        if station in by_time[timestamp_]:
            raise ValueError(f"重複した観測 {station} {timestamp_}")
        by_time[timestamp_][station] = rec
    rows = sorted(rows, key=lambda v: (v["observed_at"], v["station_id"]))
    # 片方だけ古い値で比較しない。両地点がそろう最新の時刻を地図に採用。
    common = [t for t, group in by_time.items()
              if all(s in group and group[s]["snow_depth_cm"] is not None for s in stations)]
    t = max(common, default=None)
    snapshot = [by_time[t][s] for s in sorted(stations)] if t else []
    summary = {"records": len(rows), "valid_depth": sum(r["snow_depth_cm"] is not None for r in rows),
               "common_times": len(common), "first": rows[0]["observed_at"],
               "last": rows[-1]["observed_at"], "map_time": t,
               "map_depth_cm": {r["station_name"]: r["snow_depth_cm"] for r in snapshot}}
    write_json(out/"observations.json", rows)
    write_csv(out/"observations.csv", rows)
    write_json(out/"latest.geojson", geojson(snapshot))
    write_json(out/"columns.geojson", geojson(snapshot, columns=True))
    write_json(out/"summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))
    if not snapshot:
        print("比較できる同時刻の積雪深がないため、地図の点数は0です。", file=sys.stderr)
    elif t < summary["last"]:
        print(f"地図には共通時刻 {t} の値を使用しています。", file=sys.stderr)
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    live = sub.add_parser("fetch", help="指定日の気象時報を1地点につき1回取得")
    live.add_argument("date", type=parse_day, nargs="?", default=datetime.now(JST).date())
    live.add_argument("--station", choices=list(SITES), help="省略時は2地点")
    live.add_argument("-o", "--out", type=Path)
    cv = sub.add_parser("convert", help="保存した日別JSONから再計算")
    cv.add_argument("raw_dir", type=Path, help="tobetsu-001-YYYYMMDD.json などを含むフォルダ")
    cv.add_argument("-o", "--out", type=Path, default=Path("converted"))
    arc = sub.add_parser("archive", help="町の過去のCSV日報ZIPを変換（毎正時）")
    arc.add_argument("files", type=Path, nargs="+")
    arc.add_argument("-o", "--out", type=Path, default=Path("hourly"))
    args = ap.parse_args()
    rows, raw = [], {}
    out = args.out
    if args.command == "fetch":
        day = args.date
        stations = [args.station] if args.station else list(SITES)
        out = out or Path(f"weather-{day:%Y%m%d}" + (f"-{args.station}" if args.station else ""))
        for s in stations:
            part, body = download(s, day)
            if not part:
                raise ValueError(f"{s} の {day} のデータが空です。00:00は前日分の24:00に含まれます")
            rows.extend(part)
            raw[f"tobetsu-{s}-{day:%Y%m%d}.json"] = body
    elif args.command == "convert":
        stations = set()
        for p in sorted(args.raw_dir.glob("tobetsu-*.json")):
            m = RAW_NAME.fullmatch(p.name)
            if not m:
                raise ValueError(f"地点・日付を特定できません {p.name}")
            s, ds = m.groups()
            stations.add(s)
            rows.extend(parse_report(p.read_bytes(), s, parse_day(ds)))
    else:
        for p in args.files:
            rows.extend(read_archive(p))
        stations = {r["station_id"] for r in rows}
    export(rows, out, stations)
    for filename, body in raw.items():
        atomic_write(out/"raw"/filename, body)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, zipfile.BadZipFile, IndexError) as e:
        sys.exit(f"取得・変換エラー: {e}")
