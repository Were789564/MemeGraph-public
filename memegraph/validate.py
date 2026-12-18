"""Structural checks for the KG data (V2 in the plan).

    python -m memegraph.validate [data_dir]

Errors make the exit code 1; warnings are informational.
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path

from .dataio import DATA, ROOT, Dataset
from .schema import concept_type_of


def find_cycles(edges: list[tuple[str, str]]) -> list[list[str]]:
    graph: dict[str, list[str]] = defaultdict(list)
    for a, b in edges:
        graph[a].append(b)
    WHITE, GREY, BLACK = 0, 1, 2
    color: dict[str, int] = defaultdict(int)
    cycles, stack = [], []

    def dfs(n: str) -> None:
        color[n] = GREY
        stack.append(n)
        for m in graph[n]:
            if color[m] == GREY:
                cycles.append(stack[stack.index(m):] + [m])
            elif color[m] == WHITE:
                dfs(m)
        stack.pop()
        color[n] = BLACK

    for n in list(graph):
        if color[n] == WHITE:
            dfs(n)
    return cycles


def validate(ds: Dataset, check_images: bool = True) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    def dup(kind: str, ids: list[str]) -> None:
        for i, n in Counter(ids).items():
            if n > 1:
                errors.append(f"duplicate {kind} id {i} (x{n})")

    dup("meme", [m.id for m in ds.memes])
    dup("usage", [u.id for u in ds.usages])
    dup("concept", [c.id for c in ds.concepts])

    meme_ids = {m.id for m in ds.memes}
    concepts = {c.id: c for c in ds.concepts}

    # names / aliases must not collide inside one type (synonyms belong to one concept)
    seen: dict[tuple[str, str], str] = {}
    for c in ds.concepts:
        for label in [c.name, *c.aliases]:
            key = (c.type, label)
            if key in seen and seen[key] != c.id:
                errors.append(f"label {label!r} used by both {seen[key]} and {c.id}")
            seen[key] = c.id
        if not c.definition:
            warnings.append(f"concept {c.id} has no definition")

    if check_images:
        for m in ds.memes:
            if not (ROOT / m.image_path).exists():
                warnings.append(f"meme {m.id}: image {m.image_path} not found")

    used = set()
    per_meme = Counter()
    for u in ds.usages:
        if u.meme_id not in meme_ids:
            errors.append(f"usage {u.id}: unknown meme {u.meme_id}")
        for facet in ("situation", "intent", "emotion"):
            for cid in u.concepts(facet):
                used.add(cid)
                if cid not in concepts:
                    errors.append(f"usage {u.id}: unknown concept {cid}")
        if not (u.situation_ids or u.intent_ids or u.emotion_ids):
            warnings.append(f"usage {u.id}: no concept mapped")
        if u.review_status != "rejected":
            per_meme[u.meme_id] += 1
    for mid, n in per_meme.items():
        if n > 3:
            warnings.append(f"meme {mid}: {n} usages (plan says 1-3)")
    for m in ds.memes:
        if per_meme[m.id] == 0:
            warnings.append(f"meme {m.id}: no non-rejected usage (excluded from core retrieval)")

    edges = []
    rel_keys = Counter()
    for r in ds.relations:
        tag = f"{r.source_id}-{r.relation}->{r.target_id}"
        rel_keys[(r.source_id, r.relation, r.target_id)] += 1
        if r.source_id == r.target_id:
            errors.append(f"relation {tag}: self loop")
        for cid in (r.source_id, r.target_id):
            if cid not in concepts:
                errors.append(f"relation {tag}: unknown concept {cid}")
        if concept_type_of(r.source_id) != concept_type_of(r.target_id):
            errors.append(f"relation {tag}: BROADER must link concepts of the same type")
        if not r.reason:
            warnings.append(f"relation {tag}: no reason")
        if r.review_status != "rejected":
            edges.append((r.source_id, r.target_id))
    for k, n in rel_keys.items():
        if n > 1:
            errors.append(f"duplicate relation {k} (x{n})")
    for cyc in find_cycles(edges):
        errors.append("BROADER cycle: " + " -> ".join(cyc))

    for cid in concepts:
        linked = cid in used or any(cid in e for e in edges)
        if not linked:
            warnings.append(f"concept {cid} is isolated (no usage, no relation)")

    return errors, warnings


def main(argv: list[str]) -> int:
    folder = Path(argv[1]) if len(argv) > 1 else DATA
    ds = Dataset.load(folder)
    errors, warnings = validate(ds, check_images=folder == DATA)
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    a = ds.approved()
    print(f"\n{len(ds.memes)} memes, {len(ds.usages)} usages ({len(a.usages)} approved), "
          f"{len(ds.concepts)} concepts, {len(ds.relations)} relations ({len(a.relations)} approved)")
    print(f"{len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
