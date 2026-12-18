"""LLM calls through OpenRouter (OpenAI-compatible chat API): query parsing and explanations.

Configuration (.env, never committed):
    OPENROUTER_API_KEY=sk-or-...
    OPENROUTER_MODEL=<model id>     # e.g. a free model; list them with `python scripts/try_llm.py models`

Every call can fail (no key, rate limit, bad JSON); callers fall back to e5 concept linking and
template explanations, so the demo keeps working offline.
"""
from __future__ import annotations

import json
import hashlib
import os
import re
import tempfile
import time
from contextvars import ContextVar
from pathlib import Path

import httpx

from .dataio import ROOT
from .schema import FACET_TO_TYPE, FACETS, Concept, QueryConcepts

API = "https://openrouter.ai/api/v1"


class LLMError(RuntimeError):
    """Message is safe to show to users / logs: never contains upstream response bodies."""


def extract_json(text: str):
    """First JSON object/array in a model reply (tolerates ```json fences and <think> blocks)."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)
    dec = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch in "{[":
            try:
                return dec.raw_decode(text[i:])[0]
            except json.JSONDecodeError:
                continue
    raise LLMError("no JSON in model reply")


class OpenRouterClient:
    def __init__(self, api_key: str, model: str, timeout: float = 60.0,
                 transport: httpx.BaseTransport | None = None, cache_dir: Path | None = None,
                 *, retries: int = 2, backoff: float = 4.0):
        if not api_key or not model:
            raise LLMError("OPENROUTER_API_KEY and OPENROUTER_MODEL must both be set")
        self.model = model
        self.retries, self.backoff = retries, backoff
        reasoning = os.getenv("OPENROUTER_REASONING", "none").strip().lower()
        self.reasoning = reasoning if reasoning in {"low", "medium", "high"} else "none"
        self.cache_dir = cache_dir if cache_dir is not None else ROOT / ".cache/llm"
        self._cached = ContextVar("llm_cached", default=False)
        self.http = httpx.Client(base_url=API, timeout=timeout, transport=transport, headers={
            "Authorization": f"Bearer {api_key}", "X-Title": "MemeGraph"})

    @classmethod
    def from_env(cls, *, interactive: bool = False) -> "OpenRouterClient | None":
        """Client from .env, or None when not configured (caller falls back)."""
        from dotenv import load_dotenv
        load_dotenv()
        key, model = os.getenv("OPENROUTER_API_KEY", ""), os.getenv("OPENROUTER_MODEL", "")
        if not (key and model):
            return None
        try:
            if interactive:
                return cls(key, model, timeout=25.0, retries=1, backoff=1.0)
            return cls(key, model)
        except Exception as e:                      # bad config must not take the API down
            import logging
            logging.getLogger("memegraph").warning("LLM disabled (%s)", type(e).__name__)
            return None

    @property
    def last_cached(self) -> bool:
        return self._cached.get()

    def chat(self, system: str, user: str, temperature: float = 0.0, max_tokens: int = 4000,
             retries: int | None = None, backoff: float | None = None) -> str:
        retries = self.retries if retries is None else retries
        backoff = self.backoff if backoff is None else backoff
        self._cached.set(False)
        cache_path = None
        # off by default so every search is a real call; MEMEGRAPH_LLM_CACHE=1 reuses identical replies (testing)
        if os.getenv("MEMEGRAPH_LLM_CACHE") == "1":
            key = json.dumps([self.model, system, user, temperature, max_tokens, self.reasoning],
                             ensure_ascii=False, separators=(",", ":"))
            cache_path = self.cache_dir / (hashlib.sha256(key.encode()).hexdigest() + ".txt")
            try:
                cached = cache_path.read_text(encoding="utf-8")
                if cached.strip():
                    self._cached.set(True)
                    return cached
            except (OSError, UnicodeError):
                pass
        body = dict(model=self.model, temperature=temperature, max_tokens=max_tokens,
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        if self.reasoning != "none":
            body["reasoning"] = {"effort": self.reasoning}
        for attempt in range(retries + 1):
            try:
                r = self.http.post("/chat/completions", json=body)
            except httpx.HTTPError as e:
                raise LLMError(f"network error ({type(e).__name__})") from None
            if r.status_code not in (429, 502, 503) or attempt == retries:
                break
            if r.status_code == 429 and "per-day" in r.text:     # daily quota: retrying only wastes time
                raise LLMError("OpenRouter daily free-model limit reached")
            time.sleep(backoff * (attempt + 1))      # free models are often rate-limited upstream
        if r.status_code != 200:
            raise LLMError(f"OpenRouter HTTP {r.status_code}")
        try:
            choice = r.json()["choices"][0]
            content = choice["message"].get("content") or ""
        except (KeyError, IndexError, ValueError, TypeError, AttributeError):
            raise LLMError("unexpected OpenRouter reply format") from None
        if not isinstance(content, str):
            raise LLMError("unexpected OpenRouter reply format")
        if not content.strip() and choice.get("finish_reason") == "length":
            raise LLMError("reply cut off at max_tokens (reasoning used the budget)")
        if cache_path is not None and content.strip():
            temporary = None
            try:
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=self.cache_dir, mode="w", encoding="utf-8",
                                                 delete=False) as stream:
                    temporary = Path(stream.name)
                    stream.write(content)
                temporary.replace(cache_path)
            except OSError:
                if temporary is not None:
                    try:
                        temporary.unlink(missing_ok=True)
                    except OSError:
                        pass
        return content


# ---------------------------------------------------------------------------- query parsing

PARSE_SYSTEM = """你是台灣梗圖推薦系統的查詢解析器。使用者會描述一個聊天情境，你要把它對應到概念詞表。

規則：
- situation：發生了什麼事；intent：使用者想用梗圖做什麼（安慰、自嘲、吐槽…）；emotion：傳送者的感受。
- 只能使用詞表中「同類型」的 ID，每類最多 2 個；沒有適合的就給空陣列，不要硬套。
- target：被評論的對象。self＝講自己、other＝講對方或別人、event＝針對事情本身；無法判斷給 ""。
- intent_status：使用者明說想做什麼＝explicit；從語氣推得＝inferred；看不出＝unknown。
- semantic_query：用一句中文改寫「需要什麼樣的梗圖」，供向量檢索。
- 只輸出 JSON，不要其他文字：
{"situation_ids":[],"intent_ids":[],"emotion_ids":[],"target":"","tone":"","intent_status":"unknown","semantic_query":""}"""


def concept_table(concepts: list[Concept]) -> str:
    lines = []
    for facet in FACETS:
        lines.append(f"## {FACET_TO_TYPE[facet]}（{facet}）")
        for c in concepts:
            if c.type == FACET_TO_TYPE[facet]:
                alias = f"（{'、'.join(c.aliases)}）" if c.aliases else ""
                en = f" / {c.name_en}" if c.name_en else ""
                lines.append(f"{c.id} {c.name}{en}{alias}")
    return "\n".join(lines)


def parse_query(client: OpenRouterClient, text: str, concepts: list[Concept]) -> QueryConcepts:
    """LLM parse -> QueryConcepts with only valid, same-facet IDs (max 2 per facet)."""
    reply = client.chat(PARSE_SYSTEM, f"概念詞表：\n{concept_table(concepts)}\n\n使用者情境：{text}")
    d = extract_json(reply)
    if not isinstance(d, dict):
        raise LLMError("parse reply is not a JSON object")
    types = {c.id: c.type for c in concepts}
    out = {}
    for f in FACETS:
        candidates = d.get(f"{f}_ids")
        if candidates is not None and not isinstance(candidates, list):
            raise LLMError("parse reply has invalid concept lists")
        ids = [i for i in candidates or [] if isinstance(i, str) and types.get(i) == FACET_TO_TYPE[f]]
        out[f"{f}_ids"] = list(dict.fromkeys(ids))[:2]
    target = d.get("target") if d.get("target") in ("self", "other", "event") else None
    status = d.get("intent_status") if d.get("intent_status") in ("explicit", "inferred") else "unknown"
    if not out["intent_ids"]:
        status = "unknown"
    semantic = d.get("semantic_query")
    semantic = semantic.strip() if isinstance(semantic, str) else ""
    if not any(out.values()) and not semantic:
        raise LLMError("parse gave no usable concepts")      # -> caller falls back to e5 linking
    tone = d.get("tone")
    return QueryConcepts(**out, target=target, tone=tone if isinstance(tone, str) else None,
                         intent_status=status, semantic_query=semantic[:200])


# ---------------------------------------------------------------------------- explanations

EXPLAIN_SYSTEM = """你是台灣梗圖推薦系統的解說員。根據提供的知識圖譜路徑與用法，用繁體中文為每張梗圖寫一句（40 字內）推薦理由，
說明它為什麼適合使用者的情境。只能根據提供的資料，不可捏造梗圖內容。
若只有部分相符，明說哪些面向相符、哪些不相符；不要把語意相近說成有圖譜證據。理由內不要寫梗圖編號。
只輸出 JSON：{"<梗圖ID>": "理由", ...}"""

EXPLAIN_EN = """You explain Taiwanese reaction meme recommendations. Write one English sentence
of about 25 words or fewer per meme. Use the supplied usage, graph paths and match evidence.
Say plainly when only some facets match and which facets do not. For semantic-only results, state
that there is no graph match. Do not invent a link or meme content. Do not mention meme IDs in the
reason; write it for the person choosing a meme (e.g. "Matches the breakup and self-mockery, though not sadness: …").
Output only JSON: {"<meme ID>": "reason", ...}"""


def match_evidence(result: dict, lang: str) -> str:
    match = result.get("match")
    if not match:
        return ""
    if match["kind"] == "semantic_only":
        return "Semantic similarity only; no graph match." if lang == "en" else "僅語意相近，沒有圖譜比對。"
    labels = {"situation": "情境", "intent": "意圖", "emotion": "情緒"}
    usage = result.get("best_usage") or {}
    matched = []
    for facet in match["matched"]:
        ids = {entry["usage_concept_id"]
               for entry in result.get("breakdown", {}).get("facets", {}).get(facet, {}).get("matched", [])}
        names = [((item.get("name_en") or item["name"]) if lang == "en" else item["name"])
                 for item in usage.get(facet, []) if item["id"] in ids]
        label = facet if lang == "en" else labels[facet]
        matched.append(label + (" " + " / ".join(names) if names else ""))
    reasons = match.get("reasons")
    if reasons is None:
        reasons = [f for f in match["queried"] if f not in match["matched"]]
    if lang == "en":
        found = ", ".join(matched)
        gaps = ["different target" if f == "target" else f"{f} not matched" for f in reasons]
        return f"Partial match: {found} matched; {', '.join(gaps)}." if gaps else f"Matched: {found}."
    found = "、".join(matched)
    gaps = ["對象不符" if f == "target" else labels[f] + "不相符" for f in reasons]
    return f"部分符合（{found}），{'、'.join(gaps)}。" if gaps else f"符合{found}。"


def explain(client: OpenRouterClient, query: str, results: list[dict], lang: str = "zh") -> dict[str, str]:
    """One call for all results; returns {meme_id: reason}. `results` are SearchEngine result views."""
    items = []
    for r in results:
        m, u = r["meme"], r.get("best_usage") or {}
        paths = [" → ".join(p.get("names_en", p["names"]) if lang == "en" else p["names"])
                 for p in r.get("knowledge_paths", [])[:3]]
        if lang == "en":
            item = f"- {m['id']} ({m['title']}) Usage: {u.get('description', '')}; graph paths: {'; '.join(paths) or 'none'}."
        else:
            item = f"- {m['id']}「{m['title']}」用法：{u.get('description', '')}；圖譜路徑：{'；'.join(paths) or '無'}。"
        items.append(f"{item} {match_evidence(r, lang)}")
    heading = f"Query: {query}\n\nCandidates:\n" if lang == "en" else f"使用者情境：{query}\n\n候選梗圖：\n"
    d = extract_json(client.chat(EXPLAIN_EN if lang == "en" else EXPLAIN_SYSTEM, heading + "\n".join(items),
                                 temperature=0.3, max_tokens=8000))
    if not isinstance(d, dict):
        raise LLMError("explain reply is not a JSON object")
    ids = {r["meme"]["id"] for r in results}
    return {k: (" ".join(v.split()[:25]) if lang == "en" else v.strip()[:120])
            for k, v in d.items() if k in ids and isinstance(v, str) and v.strip()}


def template_explanation(r: dict, lang: str = "zh") -> str:
    """Offline fallback: build the reason from the first knowledge path."""
    p = r.get("knowledge_paths") or []
    if evidence := match_evidence(r, lang):
        return evidence
    if not p:
        return "Semantically similar to your query." if lang == "en" else "與你的描述語意相近。"
    if lang == "en":
        return f'The query matches the concept “{p[0].get("names_en", p[0]["names"])[0]}”.'
    names = p[0]["names"]
    return f"你的情境對應到「{names[0]}」，這張圖常用在：{(r.get('best_usage') or {}).get('description', '')}"
