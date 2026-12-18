"""Rule checks for LLM explanations shown in the demo."""
from scripts.demo_check import check_reason


def result(kind, text, matched=("intent",)):
    return dict(explanation=text,
                match=dict(kind=kind, queried=["situation", "intent"], matched=list(matched)),
                breakdown=dict(facets={"intent": dict(matched=[dict(usage_concept_id="I001")])}),
                best_usage=dict(intent=[dict(id="I001", name="自嘲", name_en="self-mockery")]))


def test_good_partial_reason_passes():
    assert check_reason(result("partial", "能拿來自嘲，但情境不是考試。")) == []


def test_partial_without_contrast_is_flagged():
    assert "partial match but says nothing about what does not match" in check_reason(
        result("partial", "很適合自嘲考試失利。"))


def test_meme_id_and_ungrounded_reason_flagged():
    problems = check_reason(result("full", "M012 很好笑，推薦。"))
    assert "mentions a meme ID" in problems and "names none of the matched concepts" in problems


def test_english_reason_matches_case_insensitively():
    assert check_reason(result("full", "Good for Self-mockery after a bad exam."), lang="en") == []


def test_semantic_only_has_no_grounding_rule():
    assert check_reason(dict(explanation="語意相近。", match=dict(kind="semantic_only"))) == []


def test_run_stops_when_no_llm_is_configured(monkeypatch):
    """Without --offline the check must use the LLM, not silently check template reasons."""
    import pytest
    from memegraph.llm import OpenRouterClient
    from scripts import demo_check
    monkeypatch.setattr(OpenRouterClient, "from_env", classmethod(lambda cls: None))
    with pytest.raises(SystemExit):
        demo_check.run(offline=False)
