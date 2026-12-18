"""Evaluation metrics.

Relevance grades are 0-3; the final grade of a (query, meme) pair is the mean of two raters.
nDCG@k uses the ideal ranking of the merged, judged pool for that query.
Precision@k counts results whose mean grade >= 2.
"""
from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence


def dcg(grades: Sequence[float]) -> float:
    return sum((2 ** g - 1) / math.log2(i + 2) for i, g in enumerate(grades))


def ndcg_at_k(ranked: Sequence[str], judged: Mapping[str, float], k: int = 5) -> float:
    """judged: mean grade for every meme in the merged pool of this query (unjudged = 0)."""
    gains = [judged.get(m, 0.0) for m in ranked[:k]]
    ideal = sorted(judged.values(), reverse=True)[:k]
    idcg = dcg(ideal)
    return dcg(gains) / idcg if idcg > 0 else 0.0     # pre-registered: no relevant item -> 0


def precision_at_k(ranked: Sequence[str], judged: Mapping[str, float], k: int = 5, threshold: float = 2.0) -> float:
    return sum(1 for m in ranked[:k] if judged.get(m, 0.0) >= threshold) / k


def weighted_kappa(a: Sequence[int], b: Sequence[int], n_cat: int = 4, weights: str = "linear") -> float:
    """Weighted Cohen's kappa for ordinal grades 0..n_cat-1."""
    if len(a) != len(b) or not a:
        raise ValueError("need two equal-length, non-empty rating lists")
    n = len(a)
    obs = [[0.0] * n_cat for _ in range(n_cat)]
    for x, y in zip(a, b):
        obs[x][y] += 1
    pa = [sum(obs[i]) / n for i in range(n_cat)]
    pb = [sum(obs[i][j] for i in range(n_cat)) / n for j in range(n_cat)]

    def w(i, j):
        d = abs(i - j) / (n_cat - 1)
        return d if weights == "linear" else d * d

    o = sum(w(i, j) * obs[i][j] / n for i in range(n_cat) for j in range(n_cat))
    e = sum(w(i, j) * pa[i] * pb[j] for i in range(n_cat) for j in range(n_cat))
    return 1.0 - o / e if e > 0 else 1.0


def paired_bootstrap(x: Sequence[float], y: Sequence[float], n_boot: int = 10000, seed: int = 0):
    """95% CI of mean(x - y) over queries (e.g. nDCG of M vs B3)."""
    diffs = [a - b for a, b in zip(x, y)]
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(n_boot))
    return sum(diffs) / len(diffs), means[int(0.025 * n_boot)], means[int(0.975 * n_boot) - 1]


def build_pool(rankings: Mapping[str, Mapping[str, Sequence[str]]], k: int = 5, seed: int = 0):
    """rankings[method][query_id] -> ranked meme ids. Returns {query_id: shuffled unique memes}
    for blind rating (raters never see method names or scores)."""
    pool: dict[str, list[str]] = {}
    for per_query in rankings.values():
        for qid, ranked in per_query.items():
            pool.setdefault(qid, [])
            for m in ranked[:k]:
                if m not in pool[qid]:
                    pool[qid].append(m)
    rng = random.Random(seed)
    for qid in pool:
        rng.shuffle(pool[qid])
    return pool
