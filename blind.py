#!/usr/bin/env python3
"""白樺公園の静止画にランダムなIDを付け、推定の記録後に撮影時刻を戻す。"""
import argparse
import csv
from datetime import datetime
import hashlib
from pathlib import Path
import re
import secrets
import shutil
import sys

from score import at, score
from snow import JST

STAMP = re.compile(r"(\d{8}-\d{6})\.(jpg|jpeg|png|webp)", re.I)
KEY_COLUMNS = ("id", "captured_at", "sha256", "suffix")
ANSWER_COLUMNS = ("id", "estimate_cm", "note")


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def write_new(path, header, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def prepare(frames, trial):
    if trial.exists():
        raise ValueError("出力先は新しいフォルダを指定してください")
    plan, times, hashes = [], set(), set()
    for source in sorted(frames.iterdir()):
        if not source.is_file() or source.name.startswith(".") or source.name.lower() == "thumbs.db":
            continue
        m = STAMP.fullmatch(source.name)
        if not m or source.stat().st_size == 0:
            raise ValueError(f"空ファイルまたは撮影日時を読めません {source.name}")
        t = datetime.strptime(m.group(1), "%Y%m%d-%H%M%S").replace(tzinfo=JST)
        sha = digest(source)
        if t in times or sha in hashes:
            raise ValueError(f"同じ撮影時刻または同じファイルの重複 {source.name}")
        times.add(t)
        hashes.add(sha)
        plan.append((source, t.isoformat(), sha))
    if not plan:
        raise ValueError("静止画がありません")
    secrets.SystemRandom().shuffle(plan)
    images = trial / "images"
    trial.mkdir(parents=True, exist_ok=False)
    images.mkdir()
    key = []
    for i, (source, stamp, sha) in enumerate(plan, 1):
        label = f"frame-{i:05}"
        ext = source.suffix.lower()
        dest = images / (label + ext)
        shutil.copyfile(source, dest)
        if digest(dest) != sha:
            raise ValueError("コピー中にファイルが変化しました。別の出力先で再実行してください")
        key.append((label, stamp, sha, ext))
    write_new(trial / "key.csv", KEY_COLUMNS, key)
    write_new(trial / "estimates.csv", ANSWER_COLUMNS, ((r[0], "", "") for r in key))
    return len(key)


def read_table(path, required):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != required:
            raise ValueError(f"CSVの見出しが不正です {path.name}")
        table = {}
        for r in reader:
            label = r["id"]
            if not re.fullmatch(r"frame-\d{5,}", label or "") or label in table:
                raise ValueError(f"画像IDが不正または重複しています {label}")
            if None in r or None in r.values():
                raise ValueError(f"列数が不正です {label}")
            table[label] = r
    if not table:
        raise ValueError(f"入力行がありません {path.name}")
    return table


def reveal(trial):
    key = read_table(trial / "key.csv", KEY_COLUMNS)
    answers = read_table(trial / "estimates.csv", ANSWER_COLUMNS)
    if set(key) != set(answers):
        raise ValueError("静止画と回答のIDが一致しません")
    predictions = []
    for label, entry in key.items():
        ext = entry["suffix"]
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            raise ValueError(f"画像形式が不正です {label}")
        if digest(trial / "images" / (label + ext)) != entry["sha256"]:
            raise ValueError(f"画像が差し替わっています {label}")
        ans = answers[label]
        value = ans["estimate_cm"].strip()
        if not value and not ans["note"].strip():
            raise ValueError(f"未記入の行です。推定不能なら note に理由を記入してください {label}")
        predictions.append({"station_id": "001", "captured_at": at(entry["captured_at"]).isoformat(),
                            "estimate_cm": value})
    # 観測データを読まずに、採点時と同じ入力チェックを行う。
    score([], predictions)
    predictions.sort(key=lambda r: r["captured_at"])
    write_new(trial / "predictions.csv", ("station_id", "captured_at", "estimate_cm"),
              (("001", p["captured_at"], p["estimate_cm"]) for p in predictions))
    return len(predictions)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    group = sub.add_parser("prepare", help="画像を複製して撮影時刻の対応表と記入用CSVを作成")
    group.add_argument("frames", type=Path, help="YYYYMMDD-HHMMSS.jpg などを集めた入力フォルダ")
    group.add_argument("trial", type=Path, help="試験ごとに別の保存先を指定")
    join = sub.add_parser("reveal", help="記入後の推定値を元の時刻と結合")
    join.add_argument("trial", type=Path)
    args = p.parse_args()
    if args.command == "prepare":
        n = prepare(args.frames, args.trial)
        print(f"{n}枚を準備しました。推定者は images/ と estimates.csv のみ参照してください")
    else:
        n = reveal(args.trial)
        print(f"{n}件を保存しました {args.trial / 'predictions.csv'}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, csv.Error) as e:
        sys.exit(f"検証エラー: {e}")
