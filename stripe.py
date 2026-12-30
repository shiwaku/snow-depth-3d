"""固定画角の黒い帯を測定する再現実験。任意の街角写真には使用できない。"""
import argparse
import json
import math
from pathlib import Path
from statistics import mean

import numpy as np
from PIL import Image

X = 1168
Y0, Y1 = 565, 1344
HEIGHT_CM = 100


def read_gray(path):
    with Image.open(path) as im:
        if im.size != (2560, 1920):
            raise ValueError(f"画角・解像度を確認してください {path.name}")
        return np.asarray(im.convert("L"))


def segment(gray):
    """明るい左右の帯に挟まれた黒い帯が続く最長の区間。終点は含めない。"""
    def band(a, b):
        return np.median(gray[Y0:Y1, X+a:X+b], axis=1)

    side = np.minimum(band(-52, -38), band(39, 53))
    center = band(-9, 10)
    dark = (center <= 0.60 * side) & (side - center >= 15)
    stripe = np.convolve(dark.astype(int), np.ones(9, int), mode="same") >= 5
    edges = np.flatnonzero(np.diff(np.r_[0, stripe, 0])).reshape(-1, 2)
    if not len(edges):
        return None
    top, end = max(edges, key=lambda pair: pair[1] - pair[0])
    if top == 0 or end == len(stripe) or end - top < 20:
        return None
    return int(top) + Y0, int(end) + Y0


def taper(gray, top, end):
    """無雪画像で帯の横幅を高さの一次式に当てはめ、下端幅／上端幅を得る。"""
    if end - top < 22:
        raise ValueError("基準の帯が短すぎます")
    ys = np.arange(top+10, end-10)
    lines = gray[ys, X-55:X+56]
    black = np.median(lines[:, 45:66], axis=1)

    def radius(side):
        white = np.median(side[:, 40:54], axis=1)
        mask = side >= ((white + black) / 2)[:, None]
        return np.argmax(mask, axis=1) - 0.5

    width = radius(lines[:, 55:]) + radius(lines[:, 55::-1])
    slope, intercept = np.polyfit((ys-top)/(end-top), width, 1)
    if not (intercept > 0 and slope + intercept > 0):
        raise ValueError("帯の両端の幅を特定できません")
    return float((slope + intercept) / intercept)


def estimate(length, bare, ratio):
    if length is None or not 0 < length <= bare:
        return None
    if not math.isfinite(ratio) or ratio <= 0:
        raise ValueError("幅の比が不正です")
    f = 1 - length / bare
    return HEIGHT_CM * f, HEIGHT_CM * f / (ratio + (1 - ratio) * f)


def measure(directory):
    ref = read_gray(directory / "noSnow.jpeg")
    bounds = segment(ref)
    if not bounds:
        raise ValueError("基準の黒い帯を特定できません")
    top, end = bounds
    ratio = taper(ref, top, end)
    predictions = {}
    for photo in sorted(directory.glob("*.jpeg")):
        if photo.name == "noSnow.jpeg":
            continue
        ends = segment(read_gray(photo))
        length = ends[1] - ends[0] if ends else None
        predictions[photo.name] = (length, estimate(length, end-top, ratio))
    return end-top, ratio, predictions


def compare(predictions):
    results, errors = [], []
    for name, (length, est) in predictions.items():
        # 提供者のノートブックと同じラベルの解釈。予測の後にだけ使う。
        truth = 0.0 if name == "noSnow1.jpeg" else float(name.split("-")[0].replace("_", "."))
        row = dict(file=name, px=length, label_cm=truth, linear_cm=None, perspective_cm=None)
        if est is not None:
            row.update(linear_cm=round(est[0], 3), perspective_cm=round(est[1], 3))
            errors.append([abs(depth - truth) for depth in est])
        results.append(row)
    return dict(attempted=len(results), matched=len(errors),
                linear_mae_cm=mean(v[0] for v in errors) if errors else None,
                perspective_mae_cm=mean(v[1] for v in errors) if errors else None,
                rows=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="元データの patron_detection フォルダ")
    bare, ratio, preds = measure(parser.parse_args().directory)
    print(json.dumps(dict(bare_px=bare, width_ratio=ratio, **compare(preds)),
                     ensure_ascii=False, indent=2, allow_nan=False))
