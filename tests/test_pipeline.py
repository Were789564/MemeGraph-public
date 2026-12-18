"""End-to-end tests on the toy graph with a fake (character-overlap) encoder: search engine,
API, experiment run/score. No e5 download, no Neo4j."""
import csv
import hashlib
import importlib.util
import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from memegraph.dataio import Dataset
from memegraph.schema import QueryConcepts

ROOT = Path(__file__).resolve().parent.parent
TOY = ROOT / "data" / "fixtures" / "toy"


class FakeEncoder:
    dim = 256

    def _vec(self, text):
        v = np.zeros(self.dim, dtype=np.float32)
        for ch in text:
            v[int(hashlib.md5(ch.encode()).hexdigest(), 16) % self.dim] += 1
        n = np.linalg.norm(v)
        return v / n if n else v

    def encode_query(self, text):
        return self._vec(text)

    def encode_passages(self, texts):
        return np.stack([self._vec(t) for t in texts]) if texts else np.zeros((0, self.dim))


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("data")
    for f in TOY.iterdir():
        shutil.copy(f, d / f.name)
    from memegraph.embed import usage_text
    ds = Dataset.load(d)
    usages = sorted(ds.approved().usages, key=lambda u: u.id)
    enc = FakeEncoder()
    np.save(d / "embeddings.npy", enc.encode_passages([usage_text(ds, u) for u in usages]))
    (d / "usage_ids.json").write_text(json.dumps([u.id for u in usages]))
    (d / "usage_texts.json").write_text(json.dumps({u.id: usage_text(ds, u) for u in usages}, ensure_ascii=False),
                                        encoding="utf-8")
    return d


@pytest.fixture(scope="module")
def engine(data_dir):
    from memegraph.search import SearchEngine
    return SearchEngine(data_dir, encoder=FakeEncoder(), link_threshold=0.3)


def test_search_with_cached_parse(engine):
    parsed = QueryConcepts(situation_ids=["S003"], intent_ids=["I001"], semantic_query="考試考砸 想自嘲")
    res = engine.search("期中考爆掉，想嘲笑自己", method="M", parsed=parsed, top_k=3)
    assert res["parse_mode"] == "cached_parse"
    top = res["results"][0]
    assert top["meme"]["id"] == "M001" and top["best_usage"]["id"] == "U001_1"
    assert top["graph_score"] == pytest.approx(0.4 * 0.64 + 0.6 * 1.0)   # intent weighted above situation
    assert ["考試表現不佳", "學業表現不佳", "表現不佳"] == top["knowledge_paths"][0]["names"][:3]
    assert len({r["meme"]["id"] for r in res["results"]}) == len(res["results"])   # one row per meme


def test_methods_differ_as_designed(engine):
    parsed = QueryConcepts(situation_ids=["S003"], intent_ids=["I001"])
    b1 = engine.search("x", method="B1", parsed=parsed, top_k=0)
    assert all(r["graph_score"] == 0 and r["match_type"] == "semantic" for r in b1["results"])
    b2 = {r["meme"]["id"]: r for r in engine.search("x", method="B2", parsed=parsed, top_k=0)["results"]}
    b3 = {r["meme"]["id"]: r for r in engine.search("x", method="B3", parsed=parsed, top_k=0)["results"]}
    assert b2["M004"]["graph_score"] == pytest.approx(1.0)      # flat tags mix two usages
    assert b3["M004"]["graph_score"] == pytest.approx(0.6)      # best single usage matches the intent only


def test_live_linking_and_exploration(engine):
    res = engine.search("自嘲", method="M")
    assert res["parse_mode"] == "live_linking"
    assert "I001" in res["parsed"]["intent_ids"]
    d = engine.meme_detail("M001")
    assert [u["id"] for u in d["usages"]] == ["U001_1", "U001_2"]
    assert all(r["meme"]["id"] != "M001" for r in d["related"])
    c = engine.concept_memes("S003")
    assert {r["meme"]["id"] for r in c["results"]} >= {"M003", "M004"}
    with pytest.raises(KeyError):
        engine.meme_detail("M999")


def test_stale_embeddings_detected(data_dir, tmp_path):
    from memegraph.search import SearchEngine
    for f in data_dir.iterdir():
        shutil.copy(f, tmp_path / f.name)
    (tmp_path / "usage_ids.json").write_text(json.dumps(["U001_1"]))
    with pytest.raises(RuntimeError):
        SearchEngine(tmp_path, encoder=FakeEncoder())


def test_edited_usage_text_with_same_ids_is_stale(data_dir, tmp_path):
    from memegraph.search import SearchEngine
    for f in data_dir.iterdir():
        shutil.copy(f, tmp_path / f.name)
    us = json.loads((tmp_path / "usages.json").read_text(encoding="utf-8"))
    next(u for u in us if u["id"] == "U001_1")["description"] = "完全不同的文字"
    (tmp_path / "usages.json").write_text(json.dumps(us, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(RuntimeError, match="U001_1"):
        SearchEngine(tmp_path, encoder=FakeEncoder())


class CountingLLM:
    model = "fake"

    def __init__(self, reply):
        self.reply, self.calls = reply, 0

    def chat(self, *a, **k):
        self.calls += 1
        return self.reply


def test_b0_never_calls_llm_and_empty_parse_falls_back(engine):
    llm = CountingLLM("{}")
    engine.llm = llm
    try:
        assert engine.search("自嘲", method="B0")["parse_mode"] == "none" and llm.calls == 0
        res = engine.search("自嘲", method="M")
        assert llm.calls == 1 and res["parse_mode"] == "live_linking" and "no usable" in res["llm_error"]
        assert "I001" in res["parsed"]["intent_ids"]
    finally:
        engine.llm = None


def test_api(engine, monkeypatch):
    from fastapi.testclient import TestClient
    import api.main as api_main
    monkeypatch.setattr(api_main, "engine", lambda: engine)
    c = TestClient(api_main.app)
    assert c.get("/api/health").json()["ok"] is True
    r = c.get("/api/search", params={"q": "考試考砸想自嘲", "method": "M", "k": 3})
    assert r.status_code == 200 and len(r.json()["results"]) <= 3
    assert c.get("/api/search", params={"q": "x", "method": "ZZ"}).status_code == 400
    assert c.get("/api/meme/M001").status_code == 200
    assert c.get("/api/meme/M999").status_code == 404
    assert c.get("/api/concept/S003").status_code == 200
    assert len(c.get("/api/concepts").json()) == 11


def test_experiment_run_and_score(engine, tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("run_experiment", ROOT / "scripts" / "run_experiment.py")
    rx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rx)
    (tmp_path / "queries").mkdir()
    q = tmp_path / "queries" / "queries.csv"
    q.write_text("query_id,split,category,text,gold_situation,gold_intent,gold_target,pair\n"
                 "T1,test,explicit,考試考砸想自嘲,S003,I001,self,\nT2,test,implicit,被批評了,S004,I001,self,\n",
                 encoding="utf-8")
    p = tmp_path / "queries" / "parsed_v1.json"
    p.write_text(json.dumps({"T1": {"situation_ids": ["S003"], "intent_ids": ["I001"], "target": "self"},
                             "T2": {"situation_ids": ["S004"]}}), encoding="utf-8")
    monkeypatch.setattr(rx, "ROOT", tmp_path)
    monkeypatch.setattr(rx, "QUERIES", q)
    monkeypatch.setattr(rx, "PARSED", p)
    monkeypatch.setattr(rx, "LINKED", tmp_path / "queries" / "parsed_linker.json")
    monkeypatch.setattr(rx, "make_engine", lambda: engine)

    assert rx.cmd_run(SimpleNamespace(split="test", methods="B1,B2,B3,M", k=3, seed=0)) == 0
    out = tmp_path / "results" / "test"
    rankings = json.loads((out / "rankings.json").read_text(encoding="utf-8"))["rankings"]
    assert set(rankings) == {"B1", "B2", "B3", "M"}
    with open(out / "pool.csv", encoding="utf-8") as f:
        pool = list(csv.DictReader(f))
    assert len({(r["query_id"], r["meme_id"]) for r in pool}) == len(pool)     # de-duplicated
    page = (out / "rate.html").read_text(encoding="utf-8")
    assert "B3" not in page and '"M"' not in page                              # blind: no method names
    assert "__KEY__" not in page and "ratings_rater1.csv" in page

    (out / "ratings_other.csv").write_text("pair_id,grade\nP0001,1\n")
    original = {path: path.read_bytes() for path in out.iterdir()}
    for seed, k in [(1, 3), (0, 1), (0, 6)]:
        with pytest.raises(SystemExit, match="Pool changed"):
            rx.cmd_run(SimpleNamespace(split="test", methods="B1,B2,B3,M", k=k, seed=seed))
        assert all(path.read_bytes() == data for path, data in original.items())
    assert rx.cmd_run(SimpleNamespace(split="test", methods="B1,B2,B3,M", k=3, seed=0)) == 0
    (out / "ratings_rater1.csv").write_text("pair_id,grade\nP0001,0\nP0002,\n")
    with pytest.raises(SystemExit, match=f"{len(pool)-1} of {len(pool)} pairs unrated.*P0002"):
        rx.cmd_score(SimpleNamespace(split="test"))
    assert not (out / "metrics.md").exists()

    with open(out / "ratings_rater1.csv", "w", encoding="utf-8", newline="") as f:
        f.write("pair_id,grade\n" + "".join(f"{r['pair_id']},{2 if r['meme_id'] == 'M001' else 0}\n" for r in pool))
    assert rx.cmd_score(SimpleNamespace(split="test")) == 0
    m = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
    assert m["rated_pairs"] == m["total_pairs"] == len(pool)
    assert set(m["overall"]) == {"B1", "B2", "B3", "M"}
    for s in m["overall"].values():
        assert 0 <= s["good_per_query"] <= 3 and 0 <= s["bad_share"] <= 1
    assert m["parse_accuracy"]["llm"]["n"] == 2 and m["parse_accuracy"]["llm"]["intent"] == 0.5
    assert "前 3 名中合適幾張" in (out / "metrics.md").read_text(encoding="utf-8")

    assert rx.cmd_gold(SimpleNamespace(split="test")) == 0
    assert "同意？" in (out / "gold_review.md").read_text(encoding="utf-8")
    assert "M-B3" in m["comparisons"]


def test_emotion_variant_never_falls_back_to_b1():
    spec = importlib.util.spec_from_file_location("run_experiment", ROOT / "scripts" / "run_experiment.py")
    rx = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rx)
    from memegraph.schema import QueryConcepts
    parsed = QueryConcepts(intent_ids=["I001"], situation_ids=["S003"])
    q, graph_on = rx.variant_query("emotion_only", parsed, QueryConcepts(), ["E001"])
    assert graph_on and q.emotion_ids == ["E001"] and not q.intent_ids and not q.situation_ids
    q, _ = rx.variant_query("emotion_only", QueryConcepts(emotion_ids=["E002"]), QueryConcepts(), ["E001"])
    assert q.emotion_ids == ["E002"]                     # a stated emotion wins over the fallback


def test_active_facets_counts_and_target(engine, monkeypatch):
    monkeypatch.setattr(engine.cfg, "decay", .65)
    parsed = QueryConcepts(situation_ids=["S003", "S004"], intent_ids=["I001"], emotion_ids=["E999"])
    rows = engine.search("自嘲", parsed=parsed, top_k=0)["results"]
    row = next(r for r in rows if r["meme"]["id"] == "M001")
    assert row["match"]["kind"] == "full" and not row["match"]["reasons"]
    b = row["breakdown"]
    assert b["decay"] == .65
    facet = b["facets"]["situation"]
    assert (facet["n_matched"], facet["n_query"]) == (1, 2)
    assert facet["score"] == pytest.approx(.65 ** 2 / 2)
    assert b["facets"]["emotion"]["weight"] == 0
    parsed.target = "other"
    rows = engine.search("自嘲", parsed=parsed, top_k=0, explain=True)["results"]
    row = next(r for r in rows if r["meme"]["id"] == "M001")
    assert row["match"]["kind"] == "partial" and row["match"]["reasons"] == ["target"]
    assert "對象不符" in row["explanation"]
    assert next(r for r in rows if r["meme"]["id"] == "M002")["match"]["reasons"] == ["situation", "target"]


def test_semantic_weight_depends_on_graph_availability(engine):
    for method, ids in [("B0", ["I001"]), ("B1", ["I001"]), ("M", ["I999"]), ("M", ["I001"])]:
        rows = engine.search("自嘲", method=method, parsed=QueryConcepts(intent_ids=ids), top_k=0)["results"]
        row = next(r for r in rows if not r["graph_score"])
        b = row["breakdown"]
        assert b["graph_on"] == (method == "M" and ids == ["I001"])
        assert row["score"] == b["semantic"] * (b["alpha"] if b["graph_on"] else 1)


@pytest.mark.parametrize("failure", ["timeout", 429, 503])
def test_interactive_fallback_budget(failure, engine, monkeypatch):
    import httpx
    from memegraph.llm import OpenRouterClient

    timeouts, sleeps = [], []

    def fail(request):
        timeouts.append(request.extensions["timeout"]["read"])
        if failure == "timeout":
            raise httpx.ReadTimeout("mock timeout")
        return httpx.Response(failure)

    monkeypatch.setenv("OPENROUTER_API_KEY", "test")
    monkeypatch.setenv("OPENROUTER_MODEL", "mock")
    monkeypatch.setenv("MEMEGRAPH_LLM_CACHE", "0")
    monkeypatch.setattr("memegraph.llm.time.sleep", sleeps.append)
    client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: client(**{**kw, "transport": httpx.MockTransport(fail)}))
    batch = OpenRouterClient.from_env()
    assert (batch.http.timeout.read, batch.retries, batch.backoff) == (60, 2, 4)
    monkeypatch.setattr(engine, "llm", OpenRouterClient.from_env(interactive=True))
    result = engine.search("自嘲", explain=True)
    assert result["parse_mode"] == "live_linking" and result["parsed"]["intent_ids"]
    assert all(r["explanation_source"] == "template" for r in result["results"])
    # Parse and explanation each fall back on timeout, or retry once on transient status.
    assert timeouts == [25] * (2 if failure == "timeout" else 4)
    assert sleeps == ([] if failure == "timeout" else [1, 1])
