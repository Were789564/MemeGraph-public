"""Graph score (S_KG) and knowledge paths -- the A -> B interface.

    graph_retrieve(query_concepts, expand=True, max_hops=2, decay=0.8, mode="usage")

mode="flat",  expand=False -> B2 (union of each meme's approved usage labels)
mode="usage", expand=False -> B3 (one usage's own concept combination, direct match)
mode="usage", expand=True  -> M  (B3 + approved Situation BROADER expansion, <= max_hops)

Scoring:
  M(a,b) = 1 if a == b; decay**d if b is reachable from a by d approved BROADER hops
           (1 <= d <= max_hops, Situation only); else 0.
  facet score = mean over the facet's query concepts of the best match among the usage's
                concepts of that facet.
  S_KG = weighted mean of facet scores over the facets present in the query
         (facet_weights; default equal weights).
  Target: if the query states a target (self / other / event) and the usage states a
          different one, S_KG *= target_penalty (default 1.0 = off). Unknown targets on
          either side are never penalised. In flat mode a meme is penalised only when none
          of its usages has the query's target.
Tone is not scored.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Literal

from .graph_backend import GraphBackend, InMemoryBackend, UsageRecord
from .schema import FACETS, GraphHit, GraphResult, KnowledgePath, QueryConcepts

EXPANDABLE_FACETS = ("situation",)
FACET_EDGE = {"situation": "IN_SITUATION", "intent": "HAS_INTENT", "emotion": "EXPRESSES_EMOTION"}

_default_backend: GraphBackend | None = None


def set_default_backend(backend: GraphBackend | None) -> None:
    global _default_backend
    _default_backend = backend


def _backend() -> GraphBackend:
    global _default_backend
    if _default_backend is None:
        _default_backend = InMemoryBackend.from_folder()
    return _default_backend


def _best_match(item_ids: Iterable[str], reach_q: dict[str, list[str]], decay: float):
    """Best M(q, c) over the item's concepts c; reach_q maps reachable c -> path from q."""
    best_score, best_path = 0.0, None
    for c in sorted(item_ids):
        path = reach_q.get(c)
        if path is None:
            continue
        score = decay ** (len(path) - 1)
        if score > best_score:
            best_score, best_path = score, path
    return best_score, best_path


def graph_retrieve(
    query_concepts: QueryConcepts | dict,
    expand: bool = True,
    max_hops: int = 2,
    decay: float = 0.8,
    mode: Literal["usage", "flat"] = "usage",
    backend: GraphBackend | None = None,
    facet_weights: dict[str, float] | None = None,
    target_penalty: float = 1.0,
) -> GraphResult:
    q = query_concepts if isinstance(query_concepts, QueryConcepts) else QueryConcepts(**query_concepts)
    be = backend or _backend()

    # keep only concept ids that exist in the graph; unknown ids carry no evidence
    facets: dict[str, list[str]] = {}
    for f in FACETS:
        ids = [c for c in dict.fromkeys(q.concepts(f)) if be.has_concept(c)]
        if ids:
            facets[f] = ids
    if not facets:
        return GraphResult(graph_available=False, results=[])

    # reachable concepts per query concept: {facet: {q: {concept: path}}}
    hops = max_hops if expand else 0
    reach = {
        f: {c: (be.broader_reach(c, hops) if f in EXPANDABLE_FACETS else {c: [c]}) for c in ids}
        for f, ids in facets.items()
    }

    records = be.usage_records()
    if mode == "usage":
        units = [(r.meme_id, [r.usage_id], r) for r in records]
    elif mode == "flat":
        by_meme: dict[str, list[UsageRecord]] = defaultdict(list)
        for r in records:
            by_meme[r.meme_id].append(r)
        units = []
        for mid, rs in sorted(by_meme.items()):
            targets = {r.target for r in rs}
            union = UsageRecord(
                usage_id="*", meme_id=mid,
                situation_ids=tuple(sorted({c for r in rs for c in r.situation_ids})),
                intent_ids=tuple(sorted({c for r in rs for c in r.intent_ids})),
                emotion_ids=tuple(sorted({c for r in rs for c in r.emotion_ids})),
                target="" if "" in targets or (q.target in targets) else sorted(targets)[0],
            )
            units.append((mid, [r.usage_id for r in rs], union))
    else:
        raise ValueError(f"unknown mode {mode!r}")

    hits: list[GraphHit] = []
    for meme_id, usage_ids, rec in units:
        facet_scores: dict[str, float] = {}
        paths: list[tuple[str, list[str]]] = []   # (facet, concept path)
        for f, qids in facets.items():
            scores = []
            for qc in qids:
                s, p = _best_match(rec.concepts(f), reach[f][qc], decay)
                scores.append(s)
                if p is not None:
                    paths.append((f, p))
            facet_scores[f] = sum(scores) / len(scores)
        w = {f: (facet_weights or {}).get(f, 1.0) for f in facet_scores}
        total = sum(facet_scores[f] * w[f] for f in facet_scores) / sum(w.values())
        if total <= 0:
            continue
        target_mismatch = bool(q.target and rec.target and q.target != rec.target)
        if target_mismatch:
            total *= target_penalty
        for uid in usage_ids:
            kps = []
            for f, p in paths:
                if mode == "flat":
                    kps.append(KnowledgePath(
                        nodes=p + [meme_id],
                        edges=["BROADER"] * (len(p) - 1) + ["FLAT_TAG_REVERSE"],
                        flat=True,
                    ))
                else:
                    kps.append(KnowledgePath(
                        nodes=p + [uid, meme_id],
                        edges=["BROADER"] * (len(p) - 1) + [FACET_EDGE[f] + "_REVERSE", "HAS_USAGE_REVERSE"],
                    ))
            hits.append(GraphHit(
                meme_id=meme_id, usage_id=uid, graph_score=total,
                facet_scores=facet_scores,
                knowledge_paths=kps, target_mismatch=target_mismatch,
            ))
    hits.sort(key=lambda h: (-h.graph_score, h.usage_id))
    return GraphResult(graph_available=True, results=hits)
