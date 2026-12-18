"""Crawler for the official 梗圖倉庫 (memes.tw) list API: /wtf/api[?contest=ID]&page=N.

robots.txt does not disallow /wtf/api (it disallows search ?q=, sort= and community= pages,
which are NOT used here). A few parallel connections with a global rate limit (default 5 req/s),
resumable (ids already in the output are skipped), metadata only (no images).

    python3 -I scripts/crawl_memestw.py sample  <out.jsonl> [--step 200]      # category distribution
    python3 -I scripts/crawl_memestw.py contest <out.jsonl> --contest 11 86 ...  # whole categories
    python3 -I scripts/crawl_memestw.py all     <out.jsonl>                       # whole global feed
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

API = "https://memes.tw/wtf/api"
UA = {"User-Agent": "Mozilla/5.0 (course research; non-commercial)"}


class RateLimiter:
    def __init__(self, per_second: float):
        self.interval, self.next_t, self.lock = 1.0 / per_second, time.monotonic(), threading.Lock()

    def wait(self) -> None:
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next_t)
            self.next_t = t + self.interval
        time.sleep(max(0.0, t - now))


def fetch(params: str, limiter: RateLimiter) -> list[dict] | None:
    """Returns the page items ([] = past the end) or None after repeated failures."""
    req = urllib.request.Request(f"{API}?{params}", headers=UA)
    for attempt in range(4):
        limiter.wait()
        try:
            return json.loads(urllib.request.urlopen(req, timeout=30).read())
        except urllib.error.HTTPError as e:
            if e.code == 500 and attempt >= 1:   # broken page on the server side: give up quickly
                print("skip", params, e, file=sys.stderr, flush=True)
                return None
            print("retry", params, e, file=sys.stderr, flush=True)
            time.sleep(5 * (attempt + 1))         # 429/503 etc.: back off
        except Exception as e:  # transient network errors: back off
            print("retry", params, e, file=sys.stderr, flush=True)
            time.sleep(5 * (attempt + 1))
    return None


class Sink:
    def __init__(self, out: Path):
        self.out, self.lock = out, threading.Lock()
        self.seen: set[int] = set()
        if out.exists():
            self.seen = {json.loads(l)["id"] for l in out.read_text(encoding="utf-8").splitlines() if l.strip()}
        self.f = open(out, "a", encoding="utf-8")

    def write(self, items: list[dict], page: int) -> int:
        n = 0
        with self.lock:
            for it in items:
                if it["id"] not in self.seen:
                    self.seen.add(it["id"])
                    self.f.write(json.dumps({**it, "_page": page}, ensure_ascii=False) + "\n")
                    n += 1
            self.f.flush()
        return n


def crawl(prefix: str, sink: Sink, limiter: RateLimiter, workers: int, label: str,
          chunk: int = 40, start: int = 1) -> None:
    page, total, failed = start, 0, []
    pool = ThreadPoolExecutor(workers)
    if True:
        while True:
            pages = list(range(page, page + chunk))
            futs = {p: pool.submit(fetch, f"{prefix}page={p}", limiter) for p in pages}
            results = []
            for p, fu in futs.items():       # watchdog: a hung connection must not stall the crawl
                try:
                    results.append((p, fu.result(timeout=90)))
                except Exception:
                    print("timeout", p, file=sys.stderr, flush=True)
                    results.append((p, None))
            end = False
            for p, items in results:
                if items is None:
                    failed.append(p)
                elif not items:
                    end = True
                else:
                    total += sink.write(items, p)
            print(f"{label}: up to page {pages[-1]}, {total} new", file=sys.stderr, flush=True)
            if end:
                break
            page += chunk
    pool.shutdown(wait=False, cancel_futures=True)
    print(f"{label}: done, {total} new records, failed pages {failed or '-'}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["sample", "contest", "all"])
    ap.add_argument("out", type=Path)
    ap.add_argument("--step", type=int, default=200)
    ap.add_argument("--contest", type=int, nargs="*", default=[])
    ap.add_argument("--rate", type=float, default=5.0, help="max requests per second (global)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--start-page", type=int, default=1, help="resume a crawl from this page")
    args = ap.parse_args()
    limiter, sink = RateLimiter(args.rate), Sink(args.out)

    if args.mode == "sample":
        page = 1
        while (items := fetch(f"page={page}", limiter)):
            sink.write(items, page)
            page += args.step
        rows = [json.loads(l) for l in args.out.read_text(encoding="utf-8").splitlines()]
        for (cid, name), n in Counter((r["contest"]["id"], r["contest"]["name"])
                                      for r in rows if r.get("contest")).most_common(60):
            print(cid, name, n)
    elif args.mode == "contest":
        for c in args.contest:
            crawl(f"contest={c}&", sink, limiter, args.workers, f"contest {c}")
    else:
        crawl("", sink, limiter, args.workers, "global feed", start=args.start_page)
    return 0


if __name__ == "__main__":
    sys.exit(main())
