"""Assemble data/memes.json and data/usages.json from extraction files + review decisions.

Inputs
  data/metadata.csv                 source rows (rights_status != excluded)
  extractions/raw/M###.json         RawExtraction (round 1, image-based)
  extractions/mapped/M###.json      concept mapping (round 2, text-only):
      {"meme_id": "M001", "usages": [
          {"index": 1, "situation_ids": ["S001"], "intent_ids": ["I001"], "emotion_ids": ["E001"],
           "unmapped": ""}]}
  review/usages_review.csv          optional human decisions (see scripts/review.py)

Usage ids are stable: U<meme number>_<index>, e.g. U001_1.

    .venv/bin/python scripts/build_dataset.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memegraph.dataio import dropped_memes, write_json  # noqa: E402
from memegraph.schema import Meme, RawExtraction, Usage  # noqa: E402

RAW, MAPPED = ROOT / "extractions" / "raw", ROOT / "extractions" / "mapped"
REVIEW = ROOT / "review" / "usages_review.csv"


def split_ids(s: str) -> list[str]:
    return [x.strip() for x in (s or "").replace(",", "|").split("|") if x.strip()]


def main() -> int:
    with open(ROOT / "data" / "metadata.csv", encoding="utf-8", newline="") as f:
        meta = {r["meme_id"]: r for r in csv.DictReader(f)}
    decisions = {}
    if REVIEW.exists():
        with open(REVIEW, encoding="utf-8", newline="") as f:
            decisions = {r["usage_id"]: r for r in csv.DictReader(f)}

    dropped = dropped_memes()
    memes, usages, missing = [], [], []
    for mid, row in sorted(meta.items()):
        if row.get("rights_status") == "excluded" or mid in dropped:
            continue
        raw_p, map_p = RAW / f"{mid}.json", MAPPED / f"{mid}.json"
        if not raw_p.exists():
            missing.append(f"{mid}: no raw extraction")
            continue
        raw = RawExtraction(**json.loads(raw_p.read_text(encoding="utf-8")))
        memes.append(Meme(
            id=mid, title=raw.title or row["title"], image_path=row["image_path"],
            local_context=raw.local_context, global_context=raw.global_context,
            meaning=raw.semantic_meaning, cultural_context=raw.cultural_context,
            source_url=row["source_url"],
        ).model_dump())
        mapped = {}
        if map_p.exists():
            mapped = {u["index"]: u for u in json.loads(map_p.read_text(encoding="utf-8"))["usages"]}
        else:
            missing.append(f"{mid}: no concept mapping")
        for k, ru in enumerate(raw.usages, start=1):
            uid = f"U{mid[1:]}_{k}"
            m = mapped.get(k, {})
            d = decisions.get(uid, {})
            decision = (d.get("decision") or "").strip().lower()
            status = {"accept": "approved", "edit": "approved", "reject": "rejected"}.get(decision, "pending")
            u = Usage(
                id=uid, meme_id=mid,
                description=(d.get("edit_description") or "").strip() or ru.description,
                situation_ids=split_ids(d.get("edit_situation_ids")) or m.get("situation_ids", []),
                intent_ids=split_ids(d.get("edit_intent_ids")) or m.get("intent_ids", []),
                emotion_ids=split_ids(d.get("edit_emotion_ids")) or m.get("emotion_ids", []),
                target=(d.get("edit_target") or "").strip() or ru.target,
                tone=ru.tone, evidence=ru.evidence,
                raw_labels={"situation": ru.situation, "intent": ru.intent, "emotion": ru.emotion},
                review_status=status,
            )
            usages.append(u.model_dump())

    write_json(ROOT / "data" / "memes.json", memes)
    write_json(ROOT / "data" / "usages.json", usages)
    print(f"{len(memes)} memes, {len(usages)} usages "
          f"({sum(u['review_status'] == 'approved' for u in usages)} approved)")
    for m in missing:
        print("TODO", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
