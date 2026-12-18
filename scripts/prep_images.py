"""Make LLM-friendly copies: long side <= 1024 px, JPEG, in images_llm/. Originals untouched.
Memes marked drop in data/curation.csv get no copy (an existing one is removed).

    .venv/bin/python scripts/prep_images.py [--max 1024]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import sys

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memegraph.dataio import dropped_memes  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=1024)
    args = ap.parse_args()
    out = ROOT / "images_llm"
    out.mkdir(exist_ok=True)
    dropped = dropped_memes()
    for p in sorted((ROOT / "images").glob("M*.*")):
        dst = out / (p.stem + ".jpg")
        if p.stem in dropped:          # curated out: no LLM copy
            dst.unlink(missing_ok=True)
            continue
        if dst.exists():
            continue
        with Image.open(p) as im:
            im = im.convert("RGB")
            im.thumbnail((args.max, args.max))
            im.save(dst, "JPEG", quality=88)
        print(dst.relative_to(ROOT), im.size)


if __name__ == "__main__":
    main()
