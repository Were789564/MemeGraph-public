"""OpenRouter client with a mocked transport (no network, no key)."""
import json
from pathlib import Path

import httpx
import pytest

from memegraph.dataio import Dataset
from memegraph.llm import LLMError, OpenRouterClient, explain, extract_json, parse_query

TOY = Path(__file__).resolve().parent.parent / "data" / "fixtures" / "toy"


@pytest.fixture(autouse=True)
def disable_cache(monkeypatch):
    monkeypatch.setenv("MEMEGRAPH_LLM_CACHE", "0")


def client(reply: str, status: int = 200):
    def handler(req):
        return httpx.Response(status, json={"choices": [{"message": {"content": reply}}]})
    return OpenRouterClient("k", "m", transport=httpx.MockTransport(handler))


def test_extract_json_tolerates_fences_and_think():
    assert extract_json('<think>{"x":0}</think>好的\n```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(LLMError):
        extract_json("沒有 JSON")


def test_parse_keeps_only_valid_same_facet_ids():
    ds = Dataset.load(TOY)
    reply = json.dumps({"situation_ids": ["S003", "I001", "S999"], "intent_ids": ["I001"],
                        "emotion_ids": [], "target": "me", "intent_status": "explicit",
                        "semantic_query": "自嘲考試"})
    q = parse_query(client(reply), "考爛了", ds.concepts)
    assert q.situation_ids == ["S003"] and q.intent_ids == ["I001"]
    assert q.target is None and q.intent_status == "explicit" and q.semantic_query == "自嘲考試"


def test_http_error_raises():
    with pytest.raises(LLMError):
        client("", status=429).chat("s", "u", backoff=0)


def test_explain_filters_unknown_ids():
    res = [{"meme": {"id": "M001", "title": "t"}, "best_usage": {"description": "d"}, "knowledge_paths": []}]
    assert explain(client('{"M001": "適合", "M999": "x"}'), "q", res) == {"M001": "適合"}


def test_missing_config_means_no_client(monkeypatch):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert OpenRouterClient.from_env() is None


def test_errors_never_include_upstream_body():
    def handler(req):
        return httpx.Response(401, text="SECRET-TOKEN-XYZ")
    c = OpenRouterClient("k", "m", transport=httpx.MockTransport(handler))
    with pytest.raises(LLMError) as e:
        c.chat("s", "u")
    assert "SECRET" not in str(e.value) and "401" in str(e.value)


def test_network_error_becomes_llm_error():
    def handler(req):
        raise httpx.ReadTimeout("slow")
    with pytest.raises(LLMError):
        OpenRouterClient("k", "m", transport=httpx.MockTransport(handler)).chat("s", "u")


def test_parse_without_any_signal_fails_so_caller_falls_back():
    ds = Dataset.load(TOY)
    with pytest.raises(LLMError):
        parse_query(client("{}"), "x", ds.concepts)
    with pytest.raises(LLMError):
        parse_query(client('{"situation_ids": ["I001"]}'), "x", ds.concepts)


def test_explain_ignores_null_and_empty_reasons():
    res = [{"meme": {"id": i, "title": "t"}, "best_usage": {"description": "d"}, "knowledge_paths": []}
           for i in ("M001", "M002")]
    assert explain(client('{"M001": null, "M002": " "}'), "q", res) == {}
