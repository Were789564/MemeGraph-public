"""Hybrid ranking shared by all compared methods.

Methods:
  B0  raw-query semantic only                 (optional)
  B1  raw + parsed semantic                    no graph score
  B2  B1 + flat tags     (graph mode="flat",  expand=False)
  B3  B1 + usage match   (graph mode="usage", expand=False)
  M   B3 + BROADER expansion (mode="usage", expand=True)

S_KG weights intent above situation (what the user wants to do decides the reply more than
what happened) and penalises a stated target that differs from the usage's target.
Score(q,u) = alpha * S_sem + (1 - alpha) * S_KG; if the graph has no usable query concept,
Score = S_sem. Meme score = max over its usages. Ties broken by meme id.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .graph_retrieve import graph_retrieve
from .schema import GraphHit, QueryConcepts

METHODS = {
    "B0": dict(parsed=False, graph=None),
    "B1": dict(parsed=True, graph=None),
    "B2": dict(parsed=True, graph=dict(mode="flat", expand=False)),
    "B3": dict(parsed=True, graph=dict(mode="usage", expand=False)),
    "M": dict(parsed=True, graph=dict(mode="usage", expand=True)),
}


@dataclass
class RankConfig:
    alpha: float = 0.5
    decay: float = 0.8
    max_hops: int = 2
    top_k: int = 5
    facet_weights: dict[str, float] = field(
        default_factory=lambda: {"situation": 0.4, "intent": 0.6, "emotion": 0.2})
    target_penalty: float = 0.7


@dataclass
class RankedMeme:
    meme_id: str
    score: float
    best_usage_id: str
    semantic_score: float
    graph_score: float
    graph_hit: GraphHit | None = None
    match_type: str = "semantic"      # "graph+semantic" | "semantic"
    graph_on: bool = False


def to_unit(cos: np.ndarray) -> np.ndarray:
    """V(q,u) = (1 + cos) / 2."""
    return (1.0 + cos) / 2.0


def semantic_scores(usage_vecs: np.ndarray, raw_vec: np.ndarray, parsed_vec: np.ndarray | None) -> np.ndarray:
    """S_sem: mean of raw and parsed similarity (raw only when parsing failed/absent)."""
    s = to_unit(usage_vecs @ raw_vec)
    if parsed_vec is not None:
        s = (s + to_unit(usage_vecs @ parsed_vec)) / 2.0
    return s


def rank(
    method: str,
    usage_ids: list[str],
    usage_meme: dict[str, str],
    usage_vecs: np.ndarray,
    raw_vec: np.ndarray,
    parsed_vec: np.ndarray | None,
    query: QueryConcepts | None,
    cfg: RankConfig = RankConfig(),
    backend=None,
) -> list[RankedMeme]:
    spec = METHODS[method]
    sem = semantic_scores(usage_vecs, raw_vec, parsed_vec if spec["parsed"] else None)

    hits: dict[str, GraphHit] = {}
    graph_on = False
    if spec["graph"] is not None and query is not None:
        res = graph_retrieve(query, max_hops=cfg.max_hops, decay=cfg.decay, backend=backend,
                             facet_weights=cfg.facet_weights, target_penalty=cfg.target_penalty, **spec["graph"])
        graph_on = res.graph_available
        hits = {h.usage_id: h for h in res.results}

    best: dict[str, RankedMeme] = {}
    for i, uid in enumerate(usage_ids):
        h = hits.get(uid)
        g = h.graph_score if h else 0.0
        score = cfg.alpha * float(sem[i]) + (1 - cfg.alpha) * g if graph_on else float(sem[i])
        mid = usage_meme[uid]
        cur = best.get(mid)
        if cur is None or score > cur.score or (score == cur.score and uid < cur.best_usage_id):
            best[mid] = RankedMeme(mid, score, uid, float(sem[i]), g, h,
                                   "graph+semantic" if h else "semantic", graph_on)
    ranked = sorted(best.values(), key=lambda r: (-r.score, r.meme_id))
    return ranked[: cfg.top_k] if cfg.top_k else ranked
