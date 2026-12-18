"""Human review of usages + acceptance statistics (V1 in the plan).

    .venv/bin/python scripts/review.py export   # -> review/usages_review.csv (+ review/review.html)
    # fill column `decision` with accept / edit / reject (edit_* columns optional)
    .venv/bin/python scripts/review.py stats    # usage acceptance rate, relation precision

Existing decisions are kept when re-exporting.
"""
from __future__ import annotations

import csv
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memegraph.dataio import dropped_memes, load_concepts, load_relations  # noqa: E402

OUT = ROOT / "review" / "usages_review.csv"
COLS = ["usage_id", "meme_id", "image_path", "title", "description", "raw_situation", "raw_intent",
        "raw_emotion", "target", "tone", "mapped", "evidence", "uncertainty", "decision", "note",
        "edit_description", "edit_situation_ids", "edit_intent_ids", "edit_emotion_ids", "edit_target"]


def export() -> None:
    concepts_p = ROOT / "data" / "concepts.csv"
    names = {c.id: c.name for c in load_concepts(concepts_p)} if concepts_p.exists() else {}
    with open(ROOT / "data" / "metadata.csv", encoding="utf-8", newline="") as f:
        meta = {r["meme_id"]: r for r in csv.DictReader(f)}
    dropped = dropped_memes()
    old = {}
    if OUT.exists():
        with open(OUT, encoding="utf-8", newline="") as f:
            old = {r["usage_id"]: r for r in csv.DictReader(f)}
    rows = []
    for raw_p in sorted((ROOT / "extractions" / "raw").glob("M*.json")):
        raw = json.loads(raw_p.read_text(encoding="utf-8"))
        mid = raw["meme_id"]
        if mid in dropped:
            continue
        map_p = ROOT / "extractions" / "mapped" / f"{mid}.json"
        mapped = {}
        if map_p.exists():
            mapped = {u["index"]: u for u in json.loads(map_p.read_text(encoding="utf-8"))["usages"]}
        for k, u in enumerate(raw["usages"], start=1):
            uid = f"U{mid[1:]}_{k}"
            m = mapped.get(k, {})
            ids = m.get("situation_ids", []) + m.get("intent_ids", []) + m.get("emotion_ids", [])
            row = dict(
                usage_id=uid, meme_id=mid, image_path=meta.get(mid, {}).get("image_path", ""),
                title=raw.get("title", ""), description=u["description"], raw_situation=u["situation"],
                raw_intent=u["intent"], raw_emotion=u["emotion"], target=u["target"], tone=u["tone"],
                mapped=" ".join(f"{i}:{names.get(i, '?')}" for i in ids) + (f" [未對應:{m['unmapped']}]" if m.get("unmapped") else ""),
                evidence=u.get("evidence", ""), uncertainty=u.get("uncertainty", ""),
            )
            for c in COLS:
                row.setdefault(c, "")
                if c in ("decision", "note") or c.startswith("edit_"):
                    row[c] = old.get(uid, {}).get(c, "")
            rows.append(row)
    OUT.parent.mkdir(exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        w.writerows(rows)

    # read-only visual sheet: image next to its usages
    cards = []
    for r in rows:
        cards.append(
            f"<tr><td><img src='../{html.escape(r['image_path'])}' loading=lazy></td>"
            f"<td><b>{r['usage_id']}</b> {html.escape(r['title'])}<br>{html.escape(r['description'])}"
            f"<br><small>情境:{html.escape(r['raw_situation'])}｜意圖:{html.escape(r['raw_intent'])}"
            f"｜情緒:{html.escape(r['raw_emotion'])}｜對象:{r['target']}｜語氣:{html.escape(r['tone'])}</small>"
            f"<br><small>{html.escape(r['mapped'])}</small>"
            f"<br><small>依據:{html.escape(r['evidence'])}｜不確定:{html.escape(r['uncertainty'])}</small></td>"
            f"<td>{html.escape(r['decision'])}</td></tr>")
    (OUT.parent / "review.html").write_text(
        "<!doctype html><meta charset=utf-8><title>Usage review</title><style>"
        "body{font-family:sans-serif;margin:16px}td{vertical-align:top;border-bottom:1px solid #ccc;padding:8px}"
        "img{max-width:260px;max-height:260px}</style><table>" + "".join(cards) + "</table>",
        encoding="utf-8")
    print(f"{len(rows)} usages -> {OUT.relative_to(ROOT)} and review/review.html")


def stats() -> None:
    with open(OUT, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    decided = [r for r in rows if r["decision"].strip()]
    acc = sum(r["decision"].strip().lower() == "accept" for r in decided)
    edit = sum(r["decision"].strip().lower() == "edit" for r in decided)
    print(f"usages: {len(rows)} total, {len(decided)} reviewed")
    if decided:
        print(f"  accepted as-is: {acc}/{len(decided)} = {acc / len(decided):.1%}")
        print(f"  accepted incl. edits: {acc + edit}/{len(decided)} = {(acc + edit) / len(decided):.1%}")
    rel_p = ROOT / "data" / "relations.csv"
    if rel_p.exists():
        rels = [r for r in load_relations(rel_p) if r.origin.startswith("llm")]
        done = [r for r in rels if r.review_status != "pending"]
        ok = sum(r.review_status == "approved" for r in done)
        print(f"LLM relations: {len(rels)} total, {len(done)} reviewed, precision "
              + (f"{ok}/{len(done)} = {ok / len(done):.1%}" if done else "N/A"))


if __name__ == "__main__":
    {"export": export, "stats": stats}[sys.argv[1] if len(sys.argv) > 1 else "export"]()
