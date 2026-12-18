"""Collect meme entries from 台灣迷因圖鑑 (itshsinyu.github.io/TWmeme) into a meta jsonl.

    python3 -I scripts/fetch_twmd.py <out.jsonl>

Reads category.html (name, category, image, origin link) and history.html (year), merges by
image path. Text only -- images are downloaded later by download_selected.py.
Record ids look like  twmd:popular/popular04.png .
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.request

BASE = "https://itshsinyu.github.io/TWmeme/"
CAT_NAMES = {"popular": "熱門", "new": "最新", "animals": "動物", "celebrities": "名人", "drama": "戲劇"}
UA = {"User-Agent": "Mozilla/5.0 (course research; non-commercial)"}


def get(page: str) -> str:
    data = urllib.request.urlopen(urllib.request.Request(BASE + page, headers=UA), timeout=20).read()
    time.sleep(1.0)
    return data.decode("utf-8", "replace")


def main() -> int:
    out = sys.argv[1]
    recs: dict[str, dict] = {}

    cat = get("category.html")
    for link, img, name in re.findall(
            r'<a href="([^"]*)"[^>]*>\s*<img src="\./(images/[^"]+)" alt="([^"]*)"', cat):
        folder = img.split("/")[1]
        if folder not in CAT_NAMES:
            continue
        recs[img] = dict(name=html.unescape(name).strip(), img=img, link=link.strip(),
                         category=CAT_NAMES[folder], year="")

    hist = get("history.html")
    for when, name, link, img in re.findall(
            r'<p>(\d{4}(?:\.\d{2})?) ([^<]+)</p>\s*<a[^>]*href="([^"]*)"[^>]*>\s*<img src="\./(images/[^"]+)"', hist):
        r = recs.setdefault(img, dict(name=html.unescape(name).strip(), img=img, link=link.strip(),
                                      category=CAT_NAMES.get(img.split("/")[1], ""), year=""))
        r["year"] = r["year"] or when
        r["name"] = html.unescape(name).strip() or r["name"]   # history titles are the fuller form

    with open(out, "w", encoding="utf-8") as f:
        for img, r in sorted(recs.items()):
            sid = "twmd:" + img.split("/", 1)[1]          # e.g. twmd:popular/popular04.png (unique)
            ctx = "；".join(x for x in [
                f"{r['year']} 流行" if r["year"] else "",
                f"台灣迷因圖鑑分類：{r['category']}" if r["category"] else "",
            ] if x)
            f.write(json.dumps(dict(
                source_id=sid, source_site="台灣迷因圖鑑", source_url=BASE + "category.html",
                title=r["name"], source_image_url=BASE + img, date=r["year"], guide=None, visual=None,
                tags=[r["category"]] if r["category"] else [],
                original_post_url=r["link"], cultural_context=ctx,
                context_source_url=BASE + "history.html" if r["year"] else BASE + "category.html",
            ), ensure_ascii=False) + "\n")
    print(f"{len(recs)} entries -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
