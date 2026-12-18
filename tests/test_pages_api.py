"""Bilingual demo API and ranking contracts, with no external services."""
import json
import shutil

import httpx
import pytest
from fastapi.testclient import TestClient
from rdflib import Graph, RDF

from api import main as api
from memegraph.dataio import ROOT, Dataset, load_concepts, save_concepts
from memegraph.pages import MG
from memegraph.llm import OpenRouterClient, template_explanation
from memegraph.schema import QueryConcepts
from memegraph.search import SearchEngine
from test_pipeline import FakeEncoder, data_dir  # fixture uses temporary copies


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("MEMEGRAPH_BACKEND", "memory")
    return TestClient(api.app)


def test_concept_translation_roundtrip(tmp_path):
    path = tmp_path / "concepts.csv"
    concept = next(c for c in Dataset.load().concepts if c.id == "I002")
    assert concept.name_en == "Comfort"
    save_concepts(path, [concept])
    assert "name_en" not in path.read_text()
    assert load_concepts(path)[0].name_en == ""
    (tmp_path / "concepts_en.csv").write_text("id,name_en\nI002,Comfort\n")
    assert load_concepts(path)[0].name_en == "Comfort"


@pytest.fixture
def demo_search(client, monkeypatch, data_dir, tmp_path):
    names = "id,name_en\nS001,Poor performance\nS003,Bad exam result\nI001,Self-mockery\n"
    # data_dir has module scope and is reused by the original tests. Use a separate copy here.
    folder = tmp_path / "data"
    shutil.copytree(data_dir, folder)
    (folder / "concepts_en.csv").write_text(names)
    requests = []

    def answer(request):
        body = json.loads(request.content)
        requests.append(body)
        system = body["messages"][0]["content"]
        if "查詢解析器" in system:
            content = json.dumps(dict(situation_ids=["S003"], intent_ids=["I001"], target="other"))
        else:
            ids = [line[2:6] for line in body["messages"][1]["content"].splitlines() if line.startswith("- M")]
            content = json.dumps({mid: "This is a partial match." for mid in ids})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    monkeypatch.setenv("MEMEGRAPH_LLM_CACHE", "1")  # the test checks that a repeat search is served from the cache
    llm = OpenRouterClient("test-key", "test-model", cache_dir=tmp_path / "cache",
                           transport=httpx.MockTransport(answer))
    eng = SearchEngine(folder, encoder=FakeEncoder(), link_threshold=.3, llm=llm)
    monkeypatch.setattr(api, "engine", lambda: eng)
    return client, eng, requests


def test_search_breakdown_and_bilingual_api(demo_search):
    client, _, requests = demo_search
    payload = client.get("/api/search", params=dict(q="考砸了", lang="en", explain=True, k=10)).json()
    assert payload["config"]["max_hops"] == 2
    assert payload["parsed"]["names_en"]["situation"] == ["Bad exam result"]
    assert payload["llm_cached"] is False
    assert "English" in requests[-1]["messages"][0]["content"]
    assert "not matched" in requests[-1]["messages"][1]["content"]
    assert all(row["explanation"] for row in payload["results"])
    kinds = set()
    mismatch = False
    for row in payload["results"]:
        b = row["breakdown"]
        kinds.add(row["match"]["kind"])
        mismatch |= b["target_mismatch"]
        if b["graph_on"]:
            assert row["score"] == pytest.approx(b["alpha"] * b["semantic"] + (1 - b["alpha"]) * b["graph"])
            facets = b["facets"].values()
            mean = sum(f["score"] * f["weight"] for f in facets) / sum(f["weight"] for f in facets)
            assert b["graph"] == pytest.approx(mean * b["target_penalty_applied"])
        for path in row["knowledge_paths"]:
            assert len(path["names_en"]) == len(path["nodes"])
            assert path["names_en"][-2] == "Usage"
            assert path["names_en"][-1] == row["meme"]["title"]
    # The only hit covering both facets targets self, while the query targets other.
    assert kinds == {"partial", "semantic_only"}
    assert "different target" in requests[-1]["messages"][1]["content"]
    assert mismatch
    assert any(f["matched"] == [{"query_id": "S003", "usage_concept_id": "S001", "hops": 2}]
               for row in payload["results"] for f in row["breakdown"]["facets"].values())
    assert client.get("/api/search", params=dict(q="考砸了", lang="en", explain=True, k=10)).json()["llm_cached"]
    assert client.get("/api/concept/I001").json()["concept"]["name_en"] == "Self-mockery"
    assert any(c["name_en"] == "Self-mockery" for c in client.get("/api/concepts").json())
    assert any(c.get("label_en") == "Self-mockery" for c in client.get("/api/graph").json()["nodes"])
    assert client.get("/api/meme/M001").json()["usages"][0]["intent"][0]["name_en"] == "Self-mockery"


def test_compare_parses_once_and_agrees_with_standalone(demo_search):
    client, eng, requests = demo_search
    p = client.get("/api/compare", params=dict(q="考試", k=4)).json()
    assert len(requests) == 1
    ids = {m: [r["meme"]["id"] for r in rows] for m, rows in p["methods"].items()}
    for method, other in (("B0", "M"), ("M", "B0")):
        assert p["only_in"][method] == [mid for mid in ids[method] if mid not in ids[other]]
    assert p["common"] == [mid for mid in ids["B0"] if mid in ids["M"]]
    assert [r["score"] for r in p["methods"]["B0"]] == [
        r["score"] for r in eng.search("考試", method="B0", top_k=4)["results"]]
    assert all(r["match"]["kind"] == "semantic_only" for r in p["methods"]["B0"])
    assert client.get("/api/compare", params={"q": "考試", "methods": "B0,INVALID"}).status_code == 400


def test_template_names_missing_facets(demo_search):
    _, eng, _ = demo_search
    eng.llm = None
    parsed = QueryConcepts(situation_ids=["S003"], intent_ids=["I001"])
    results = eng.search("自嘲", parsed=parsed, explain=True, lang="en", top_k=10)["results"]
    partial = next(r for r in results if r["match"]["kind"] == "partial")
    assert "Partial match:" in partial["explanation"] and "not matched" in partial["explanation"]
    assert "不相符" in template_explanation(partial, "zh")


def test_overview_totals(client):
    result = client.get("/api/overview").json()
    assert (result["total_collected"], result["total_kept"]) == (178, 109)
    assert sum(row["count"] for row in result["drop_categories"]) == 69
    assert result["counts"] == dict(memes=109, usages=124, concepts=dict(situation=56, intent=21, emotion=15),
                                    broader=33, nodes=325, edges=518)
    assert result["usages_per_meme"] == {"1": 94, "2": 15}
    assert sum(item["count"] for item in result["tone"]) == 124
    assert all(len(group) == 8 and all(c["name_en"] for c in group) for group in result["top_concepts"].values())
    assert result["review"]["usage_accept_rate"] == pytest.approx(124 / 126)


def test_hierarchy_shows_both_parents(client):
    result = client.get("/api/hierarchy").json()
    parents = set()

    def visit(rows, parent=None):
        for row in rows:
            assert row["memes_total"] >= row["memes"]
            if row["id"] == "S037":
                parents.add(parent)
            visit(row["children"], row["id"])

    visit(result["situations"])
    assert parents == {"S001", "S036"}
    assert len(result["intents"]) == 21 and len(result["emotions"]) == 15
    assert all(item["name_en"] for item in result["flat_situations"])


def test_ontology_facts_exist(client):
    result = client.get("/api/ontology").json()
    assert result["reasoning"]["consistent"]
    assert result["reasoning"]["violations"] == 0
    assert result["example_chain"]["meme"] == "M123"
    graphs = {"asserted": Graph().parse(ROOT / "ontology/memegraph_kb.ttl"),
              "inferred": Graph().parse(ROOT / "results/owl/inferred.ttl")}
    for step in result["example_chain"]["steps"]:
        predicate = RDF.type if step["predicate"] == "type" else MG[step["predicate"]]
        assert (MG[step["subject"]], predicate, MG[step["object"]]) in graphs[step["kind"]]
    assert {p["id"]: p for p in result["object_properties"]}["fitsSituation"]["chain"] == [
        "hasUsage", "relevantSituation"]
    assert any(c["id"] == "SetbackMeme" and c["defined"] for c in result["classes"])
    assert {rule["id"] for rule in result["rules"]} == {"C1", "R1", "R2", "R3", "D1"}


def test_graphml_membership(client):
    result = client.get("/api/graphml").json()
    assert len(result["communities"]) == 12 and len(result["node_community"]) == 325
    assert sum(len(c["memes"]) for c in result["communities"]) == 109
    assert result["centrality"][0]["id"] == "I011"
    assert len(result["centrality"]) <= 15
    assert all(row["name_en"] for row in result["centrality"])
    assert [i["key"] for i in result["insights"]] == ["intent_clustering", "bridges", "positive_gap", "new_usages"]
    assert "洗牌" in result["insights"][0]["zh"]


def test_llm_cache_reasoning_and_disabled(monkeypatch, tmp_path):
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "reply"}}]})

    monkeypatch.delenv("OPENROUTER_REASONING", raising=False)
    monkeypatch.setenv("MEMEGRAPH_LLM_CACHE", "1")
    transport = httpx.MockTransport(handler)
    llm = OpenRouterClient("test-key", "model", transport=transport, cache_dir=tmp_path)
    assert llm.chat("system", "user") == "reply" and not llm.last_cached
    assert "reasoning" not in sent[0]
    assert llm.chat("system", "user") == "reply" and llm.last_cached
    assert len(sent) == 1
    monkeypatch.setenv("OPENROUTER_REASONING", "high")
    other = OpenRouterClient("test-key", "model", transport=transport, cache_dir=tmp_path)
    assert other.chat("system", "user") == "reply" and not other.last_cached
    assert sent[-1]["reasoning"] == {"effort": "high"}
    monkeypatch.delenv("MEMEGRAPH_LLM_CACHE")  # default: off
    assert llm.chat("system", "user") == "reply" and not llm.last_cached
    assert len(sent) == 3
