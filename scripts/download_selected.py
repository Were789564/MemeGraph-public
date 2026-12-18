"""Download the selected images and write data/metadata.csv.

    .venv/bin/python -I scripts/download_selected.py <selection.txt> <meta.jsonl> [<meta2.jsonl> ...] [--start 1]

selection.txt: one item per line, text after '#' is a comment. An item is either
  * a TWmeme meme-page URL or its UUID           (from crawl_twmeme_meta.py)
  * a 台灣迷因圖鑑 id, e.g. twmd:popular/popular04.png   (from fetch_twmd.py)
  * a 梗圖倉庫 id, e.g. memestw:445024                   (from select_memestw.py)
Order of lines = Meme ID order. Already-downloaded items are skipped, so the script can be re-run.
Images go to images/M###.<ext>; GIFs are stored as their first frame (PNG, static memes only).
Exact duplicates (SHA-256 of the stored file) are skipped. rights_status is always 'pending'.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "images"
META_CSV = ROOT / "data" / "metadata.csv"
ALLOWED_HOSTS = {"pub-26dcc45acd9349968b1ee689f0113ee1.r2.dev", "itshsinyu.github.io",
                 "memeprod.sgp1.digitaloceanspaces.com", "memeprod.s3.ap-northeast-1.amazonaws.com"}
FIELDS = ["meme_id", "title", "image_path", "source_site", "source_url", "original_post_url",
          "source_image_url", "source_id", "original_tags", "original_text",
          "cultural_context", "context_source_url", "collected_at", "rights_note",
          "rights_status", "sha256"]
RIGHTS = {
    "TWmeme": "TWmeme 索引圖片；網站聲明不擁有圖片著作權、著作權屬原作者；條款禁止商業用途。",
    "台灣迷因圖鑑": "台灣迷因圖鑑（學員專題）轉載圖片；網站聲明資料源自網路、僅供學習展示，未授權再利用。",
    "梗圖倉庫": "梗圖倉庫使用者上傳作品（經官方列表 API 取得）；網站條款頁無法讀取，權利屬上傳者／原素材權利人，未確認。",
}
LOCAL_ONLY = "僅供課堂研究本機使用，不公開散布。"
ITEM = re.compile(r"twmd:\S+|memestw:\d+|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def ocr_text(guide: str | None) -> str:
    m = re.search(r"畫面核心文字：\s*「(.*?)」", guide or "")
    return m.group(1) if m else ""


def fetch(url: str) -> bytes:
    if urllib.parse.urlparse(url).hostname not in ALLOWED_HOSTS:
        raise ValueError(f"unexpected image host: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (course research; non-commercial)"})
    data = urllib.request.urlopen(req, timeout=30).read()
    time.sleep(1.0)
    return data


def to_static(data: bytes, ext: str) -> tuple[bytes, str]:
    """GIF -> first frame PNG; other formats unchanged."""
    if ext != ".gif":
        return data, ext
    from PIL import Image
    with Image.open(io.BytesIO(data)) as im:
        im.seek(0)
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "PNG")
    return buf.getvalue(), ".png"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("selection", type=Path)
    ap.add_argument("meta", type=Path, nargs="+")
    ap.add_argument("--start", type=int, default=1, help="first Meme number")
    args = ap.parse_args()

    meta = {}
    for path in args.meta:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                meta[r["source_id"]] = r
    wanted = []
    for line in args.selection.read_text(encoding="utf-8").splitlines():
        m = ITEM.search(line.split("#")[0])
        if m and m.group(0) not in wanted:
            wanted.append(m.group(0))

    IMAGES.mkdir(exist_ok=True)
    rows, seen_hash = [], {}
    if META_CSV.exists():
        with open(META_CSV, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        seen_hash = {r["sha256"]: r["meme_id"] for r in rows}
    have = {r["source_id"] for r in rows}
    num = max([args.start - 1] + [int(r["meme_id"][1:]) for r in rows])

    failed = 0
    for sid in wanted:
        if sid in have:
            continue
        r = meta.get(sid)
        if r is None:
            print("not in any meta file (crawl it first):", sid, file=sys.stderr)
            failed += 1
            continue
        url = r["source_image_url"]
        try:
            data = fetch(url)
            data, ext = to_static(data, Path(urllib.parse.urlparse(url).path).suffix.lower() or ".jpg")
        except Exception as e:  # network / image errors: report and continue
            print(f"FAILED {sid}: {e}", file=sys.stderr)
            failed += 1
            continue
        digest = hashlib.sha256(data).hexdigest()
        if digest in seen_hash:
            print(f"duplicate of {seen_hash[digest]}, skipped: {sid}", file=sys.stderr)
            continue
        num += 1
        mid = f"M{num:03d}"
        rel = f"images/{mid}{ext}"
        (ROOT / rel).write_bytes(data)
        seen_hash[digest] = mid
        site = r.get("source_site", "TWmeme")
        rows.append(dict(
            meme_id=mid, title=r.get("title") or "", image_path=rel, source_site=site,
            source_url=r["source_url"], original_post_url=r.get("original_post_url", ""),
            source_image_url=url, source_id=sid,
            original_tags="|".join(r.get("tags") or []),
            original_text=r.get("original_text") or ocr_text(r.get("guide")),
            cultural_context=r.get("cultural_context", ""), context_source_url=r.get("context_source_url", ""),
            collected_at=dt.date.today().isoformat(), rights_note=RIGHTS.get(site, "") + LOCAL_ONLY,
            rights_status="pending", sha256=digest,
        ))
        print(mid, sid, r.get("title"))

    META_CSV.parent.mkdir(exist_ok=True)
    with open(META_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows in {META_CSV.relative_to(ROOT)}; {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
