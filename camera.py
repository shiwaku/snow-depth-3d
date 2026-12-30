#!/usr/bin/env python3
"""白樺公園の町公式ページから、現在掲載されている YouTube 配信先を特定する。"""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

PAGE = "https://www.town.tobetsu.hokkaido.jp/soshiki/kensetsu/42367.html"
HOSTS = {"youtube.com", "www.youtube.com", "youtube-nocookie.com", "www.youtube-nocookie.com"}
MAX_SIZE = 2_000_000


class CameraPage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.heading = []
        self.in_heading = False

    def handle_starttag(self, tag, attrs):
        if tag in {"title", "h1"}:
            self.in_heading = True
        if tag != "iframe":
            return
        src = dict(attrs).get("src")
        if not src:
            return
        u = urlsplit(urljoin(PAGE, src))
        m = re.fullmatch(r"/embed/([A-Za-z0-9_-]{11})/?", u.path)
        if m and u.scheme == "https" and u.hostname in HOSTS and not u.username:
            self.ids.add(m.group(1))

    def handle_endtag(self, tag):
        if tag in {"title", "h1"}:
            self.in_heading = False

    def handle_data(self, data):
        if self.in_heading:
            self.heading.append(data)


def identify(html):
    page = CameraPage()
    page.feed(html)
    page.close()
    if "白樺公園" not in "".join(page.heading) or len(page.ids) != 1:
        raise ValueError("白樺公園の配信先を一意に特定できません。町の掲載ページを確認してください")
    video_id = next(iter(page.ids))
    return {"station_id": "001", "official_page": PAGE, "video_id": video_id,
            "watch_url": f"https://www.youtube.com/watch?v={video_id}"}


def fetch_page():
    request = Request(PAGE, headers={"User-Agent": "TobetsuSnowStudy/1.0", "Accept": "text/html"})
    with urlopen(request, timeout=15) as response:
        if urlsplit(response.url)[:3] != urlsplit(PAGE)[:3]:
            raise ValueError("町の掲載ページのURLが変わっています")
        html = response.read(MAX_SIZE + 1)
        if len(html) > MAX_SIZE:
            raise ValueError("町のページがサイズ上限を超えています")
        return html.decode(response.headers.get_content_charset() or "utf-8-sig")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--html", type=Path, help="保存済みの公式HTML。指定時は通信しません")
    args = p.parse_args()
    html = args.html.read_text("utf-8-sig") if args.html else fetch_page()
    print(json.dumps(identify(html), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, LookupError) as e:
        sys.exit(f"配信先の確認エラー: {e}\n公式ページ {PAGE}")
