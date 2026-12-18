from pathlib import Path

import numpy as np
import pytest

from memegraph.dataio import Dataset
from memegraph.evaluate import ndcg_at_k, precision_at_k, weighted_kappa
from memegraph.graph_backend import InMemoryBackend
from memegraph.graph_retrieve import graph_retrieve
from memegraph.ranking import RankConfig, rank
from memegraph.schema import QueryConcepts, Usage
from memegraph.validate import validate

TOY = Path(__file__).resolve().parent.parent / "data" / "fixtures" / "toy"


@pytest.fixture(scope="module")
def ds():
    return Dataset.load(TOY)


@pytest.fixture(scope="module")
def be(ds):
    return InMemoryBackend(ds)


def hit(res, uid):
    return next((h for h in res.results if h.usage_id == uid), None)


Q = {"situation_ids": ["S003"], "intent_ids": ["I001"]}


def test_fixture_is_valid(ds):
    errors, _ = validate(ds, check_images=False)
    assert errors == []


def test_two_hop_score_is_082(be):
    h = hit(graph_retrieve(Q, expand=True, backend=be), "U001_1")
    assert h.graph_score == pytest.approx((0.8 ** 2 + 1) / 2)
    assert h.facet_scores == {"situation": pytest.approx(0.64), "intent": 1.0}
    sit = next(p for p in h.knowledge_paths if p.nodes[0] == "S003")
    assert sit.nodes == ["S003", "S002", "S001", "U001_1", "M001"]
    assert sit.edges == ["BROADER", "BROADER", "IN_SITUATION_REVERSE", "HAS_USAGE_REVERSE"]


def test_no_expansion_is_050(be):
    h = hit(graph_retrieve(Q, expand=False, backend=be), "U001_1")
    assert h.graph_score == pytest.approx(0.5)


def test_max_hops_limits_expansion(be):
    h = hit(graph_retrieve(Q, expand=True, max_hops=1, backend=be), "U001_1")
    assert h.facet_scores["situation"] == 0.0


def test_usage_mode_does_not_mix_usages_but_flat_does(be):
    u = graph_retrieve(Q, expand=False, mode="usage", backend=be)
    assert max(h.graph_score for h in u.results if h.meme_id == "M004") == pytest.approx(0.5)
    f = graph_retrieve(Q, expand=False, mode="flat", backend=be)
    flat = [h for h in f.results if h.meme_id == "M004"]
    assert {h.usage_id for h in flat} == {"U004_1", "U004_2"}
    assert all(h.graph_score == pytest.approx(1.0) for h in flat)
    assert all(p.flat for h in flat for p in h.knowledge_paths)


def test_no_sideways_or_downward_expansion(be):
    res = graph_retrieve({"situation_ids": ["S003"]}, backend=be)
    assert hit(res, "U006_1") is None          # S003 -/-> S005 (sibling)
    res = graph_retrieve({"situation_ids": ["S001"]}, backend=be)
    assert hit(res, "U003_1") is None          # S001 -/-> S003 (downward)


def test_pending_relation_and_usage_ignored(be):
    res = graph_retrieve({"situation_ids": ["S004"]}, backend=be)
    assert hit(res, "U001_1") is None          # S004->S001 is only pending
    res = graph_retrieve(Q, backend=be)
    assert hit(res, "U005_1") is None          # pending usage


def test_unexpandable_root_not_reached_but_direct_ok(be):
    assert "S006" not in be.broader_reach("S001", 2)
    assert hit(graph_retrieve({"situation_ids": ["S001"]}, backend=be), "U007_1") is None
    assert hit(graph_retrieve({"situation_ids": ["S006"]}, backend=be), "U007_1").graph_score == 1.0


def test_graph_unavailable(be):
    assert graph_retrieve({}, backend=be).graph_available is False
    assert graph_retrieve({"intent_ids": ["I999"]}, backend=be).graph_available is False


def test_multiple_query_concepts_averaged(be):
    res = graph_retrieve({"intent_ids": ["I001", "I002"]}, backend=be)
    assert hit(res, "U001_1").graph_score == pytest.approx(0.5)
    assert hit(res, "U001_2").graph_score == pytest.approx(0.5)


def test_validate_detects_problems(ds):
    from memegraph.schema import Relation
    bad = Dataset(ds.memes, ds.usages, ds.concepts, ds.relations + [
        Relation(source_id="S001", target_id="S003", review_status="approved"),   # cycle
        Relation(source_id="S001", target_id="I001", review_status="approved"),   # cross type
    ])
    errors, _ = validate(bad, check_images=False)
    assert any("cycle" in e for e in errors)
    assert any("same type" in e for e in errors)


def test_usage_schema_rejects_wrong_facet():
    with pytest.raises(ValueError):
        Usage(id="U001_1", meme_id="M001", description="x", situation_ids=["I001"])
    with pytest.raises(ValueError):
        Usage(id="U002_1", meme_id="M001", description="x")


def test_ranking_fallback_and_meme_max(be):
    uids = ["U001_1", "U001_2", "U002_1"]
    meme = {"U001_1": "M001", "U001_2": "M001", "U002_1": "M002"}
    vecs = np.eye(3, dtype=np.float32)
    raw = np.array([0, 1, 0], dtype=np.float32)          # most similar to U001_2
    q = QueryConcepts(**Q)
    cfg = RankConfig(top_k=0)
    b1 = rank("B1", uids, meme, vecs, raw, raw, q, cfg, backend=be)
    assert [r.meme_id for r in b1] == ["M001", "M002"] and b1[0].best_usage_id == "U001_2"
    m = rank("M", uids, meme, vecs, raw, raw, q, cfg, backend=be)
    assert m[0].meme_id == "M001"
    # S_sem(U001_1)=0.5, S_KG=0.4*0.64+0.6*1=0.856 -> 0.678 ; S_sem(U001_2)=1, S_KG=0 -> 0.5
    assert m[0].best_usage_id == "U001_1" and m[0].score == pytest.approx(0.678)
    none = rank("M", uids, meme, vecs, raw, raw, QueryConcepts(), cfg, backend=be)
    assert none[0].score == pytest.approx(1.0)            # no concepts -> semantic only


def test_metrics():
    judged = {"a": 3, "b": 2, "c": 0}
    assert ndcg_at_k(["a", "b", "c"], judged) == pytest.approx(1.0)
    assert ndcg_at_k(["c", "b", "a"], judged) < 1.0
    assert ndcg_at_k(["x"], {"x": 0}) == 0.0
    assert precision_at_k(["a", "b", "c", "d", "e"], judged) == pytest.approx(0.4)
    assert weighted_kappa([0, 1, 2, 3], [0, 1, 2, 3]) == pytest.approx(1.0)


# ---------------------------------------------------------------- intent weight + target penalty

def test_facet_weights_favour_intent(be):
    # U001_1: S001 + I001 (self).  Query S003 + I001: situation 0.64 (2 hops), intent 1.0
    h = hit(graph_retrieve(Q, facet_weights={"situation": 0.4, "intent": 0.6}, backend=be), "U001_1")
    assert h.graph_score == pytest.approx(0.4 * 0.64 + 0.6 * 1.0)


def test_target_penalty_only_when_both_known_and_different(be):
    q_other = {**Q, "target": "other"}
    h = hit(graph_retrieve(q_other, target_penalty=0.7, backend=be), "U001_1")     # usage target = self
    assert h.target_mismatch and h.graph_score == pytest.approx((0.64 + 1) / 2 * 0.7)
    h = hit(graph_retrieve({**Q, "target": "self"}, target_penalty=0.7, backend=be), "U001_1")
    assert not h.target_mismatch and h.graph_score == pytest.approx((0.64 + 1) / 2)
    h = hit(graph_retrieve(Q, target_penalty=0.7, backend=be), "U001_1")               # query target unknown
    assert not h.target_mismatch


def test_comfort_beats_self_mockery_for_other_target(be):
    """Regression for the pilot tie: '朋友考砸了想安慰他' -> comfort usage must outrank self-mockery."""
    q = {"situation_ids": ["S003"], "intent_ids": ["I003"], "target": "other"}
    kw = dict(facet_weights={"situation": 0.4, "intent": 0.6}, target_penalty=0.7, backend=be)
    res = graph_retrieve(q, **kw)
    comfort = hit(res, "U003_1")      # S003 + I003, other
    mock = hit(res, "U001_1")         # S001 + I001, self -> situation 0.64 only, penalised
    assert comfort.graph_score == pytest.approx(1.0)
    assert mock is not None and mock.graph_score < comfort.graph_score
    # without the fixes the situation-only match would be 0.32 vs intent-only matches 0.5; with
    # them a same-situation self-mockery usage cannot tie an intent-matching comfort usage:
    assert 0.4 * 1.0 * 0.7 < 0.6 * 1.0
