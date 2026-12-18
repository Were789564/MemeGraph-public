"""Warm the LLM cache for the live demo and check the explanations it will show.

The demo runs live queries. On the free OpenRouter tier every search costs 2+ requests (parse +
explanation) out of 50 a day, and a slow or failed reply in front of the class is the main risk.
This script runs the two demo queries once (English by default, as in ?lang=en; about 8 requests)
with the reply cache on, so the server
(started with MEMEGRAPH_LLM_CACHE=1) answers the same queries instantly on demo day.

It also checks each LLM explanation with simple rules, because the explanation is generated text:
  1. no meme ID in the text (the prompt forbids it; the audience never sees IDs)
  2. a partial match must say what does NOT match (a contrast word such as 但／不／沒有／雖然／not／but)
  3. a graph match must name at least one concept that really matched (it is grounded in the graph)

    MEMEGRAPH_LLM_CACHE=1 .venv/bin/python scripts/demo_check.py [--offline]
Outputs results/demo/demo_check.json and demo_check.md (model and date included).
--offline skips the LLM and only checks the template explanations (no requests used).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DEMO_QUERIES = ["朋友考試考砸了，想安慰他", "我考試考砸了，想自嘲"]      # the demo's queries (demo mode replays web/public/demo/snapshot.json)
SPARES = ["作業寫到半夜還是寫不出來，想自嘲", "主管又在下班前丟工作給我", "朋友升職了，想恭喜他"]  # only with --spares
# requests per query and language with the cache on: 1 parse (shared) + 1 explanation for search
# + 2 for compare (B0 and M)
REQUESTS_PER_QUERY = 4
CONTRAST = re.compile(r"但|不過|雖|不相符|不符|沒有|並非|而非|只有|只符合|\bbut\b|\bthough\b|\bnot\b|\bno\b|\bpartial",
                      re.IGNORECASE)
MEME_ID = re.compile(r"\bM\d{3}\b")


def check_reason(result: dict, lang: str = "zh") -> list[str]:
    """Return the rules this explanation breaks (empty list = fine)."""
    text = result.get("explanation") or ""
    problems = []
    if MEME_ID.search(text):
        problems.append("mentions a meme ID")
    match = result.get("match") or {}
    kind = match.get("kind")
    if kind == "partial" and not CONTRAST.search(text):
        problems.append("partial match but says nothing about what does not match")
    if kind in ("full", "partial"):
        facets = result.get("breakdown", {}).get("facets", {})
        ids = {m["usage_concept_id"] for f in match.get("matched", []) for m in facets.get(f, {}).get("matched", [])}
        usage = result.get("best_usage") or {}
        names = set()
        for facet in ("situation", "intent", "emotion"):
            for item in usage.get(facet, []):
                if item["id"] in ids:
                    names.add(item["name"])
                    if item.get("name_en"):
                        names.add(item["name_en"].lower())
        low = text.lower()
        if names and not any(n and n in (text if lang == "zh" else low) for n in names):
            problems.append("names none of the matched concepts")
    return problems


def run(offline: bool, queries: list[str] = DEMO_QUERIES, langs: tuple[str, ...] = ("en",)) -> dict:
    from memegraph.search import SearchEngine
    llm = None
    if not offline:
        from memegraph.llm import OpenRouterClient
        llm = OpenRouterClient.from_env()
        if llm is None:         # otherwise templates would be checked and the run would look fine
            raise SystemExit("no LLM configured: set OPENROUTER_API_KEY and OPENROUTER_MODEL in .env, or use --offline")
    engine = SearchEngine(llm=llm)
    rows, calls = [], []
    for lang in langs:
        for q in queries:
            for name, resp in (("search", engine.search(q, method="M", top_k=8, explain=True, lang=lang)),
                               ("compare", engine.compare(q, methods=("B0", "M"), top_k=5, explain=True, lang=lang))):
                calls.append(dict(query=q, lang=lang, call=name, parse_mode=resp["parse_mode"],
                                  cached=resp["llm_cached"], error=resp["llm_error"]))
                results = resp["results"] if name == "search" else [r for v in resp["methods"].values() for r in v]
                for r in results:
                    rows.append(dict(query=q, lang=lang, call=name, meme=r["meme"]["id"],
                                     kind=(r.get("match") or {}).get("kind"), source=r.get("explanation_source"),
                                     explanation=r.get("explanation"), problems=check_reason(r, lang)))
    llm_rows = [r for r in rows if r["source"] == "llm"]
    return dict(
        queries=len(queries), langs="、".join(langs),
        date=dt.date.today().isoformat(), model=getattr(engine.llm, "model", "") or "none (offline)",
        cache_on=os.getenv("MEMEGRAPH_LLM_CACHE") == "1", calls=calls,
        explanations=len(rows), llm_explanations=len(llm_rows),
        with_problems=[r for r in rows if r["problems"]],
        partial=sum(r["kind"] == "partial" for r in llm_rows),
        partial_ok=sum(r["kind"] == "partial" and not r["problems"] for r in llm_rows),
    )


def markdown(res: dict) -> str:
    errs = [c for c in res["calls"] if c["error"]]
    lines = ["# Demo 檢查", "",
             f"- 日期：{res['date']}；模型：`{res['model']}`；回覆快取：{'開' if res['cache_on'] else '關'}",
             f"- 呼叫 {len(res['calls'])} 次（{res['queries']} 個查詢 × {res['langs']} × 搜尋與比較），"
             f"其中 LLM 出錯 {len(errs)} 次。",
             f"- 理由共 {res['explanations']} 則，LLM 產生 {res['llm_explanations']} 則（其餘是範本理由）。",
             f"- 部分相符的 LLM 理由 {res['partial']} 則，其中 {res['partial_ok']} 則有說出哪裡不相符。",
             f"- 違反規則的理由：{len(res['with_problems'])} 則。", "",
             "規則：不提梗圖編號；部分相符要說哪裡不符；有圖譜比對時至少說出一個真的比對到的概念。"]
    if res["with_problems"]:
        lines += ["", "| 查詢 | 語言 | 梗圖 | 問題 | 理由 |", "| --- | --- | --- | --- | --- |"]
        for r in res["with_problems"][:30]:
            lines.append(f"| {r['query']} | {r['lang']} | {r['meme']} | {'；'.join(r['problems'])} | {r['explanation']} |")
    if errs:
        lines += ["", "## LLM 錯誤", ""] + [f"- {c['query']}（{c['lang']}, {c['call']}）：{c['error']}" for c in errs]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--lang", default="en", choices=["en", "zh", "both"],
                    help="the demo link uses ?lang=en; each extra language doubles the requests")
    ap.add_argument("--spares", action="store_true", help="also warm 3 spare queries (about 12 more requests)")
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "demo")
    a = ap.parse_args()
    if not a.offline and os.getenv("MEMEGRAPH_LLM_CACHE") != "1":
        print("note: MEMEGRAPH_LLM_CACHE is not 1, so nothing is stored for demo day")
    queries = DEMO_QUERIES + (SPARES if a.spares else [])
    langs = ("zh", "en") if a.lang == "both" else (a.lang,)
    if not a.offline:
        print(f"about {len(queries) * len(langs) * REQUESTS_PER_QUERY} LLM requests (free tier: 50 a day in total)")
    res = run(a.offline, queries, langs)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "demo_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (a.out / "demo_check.md").write_text(markdown(res), encoding="utf-8")
    print(markdown(res))
    no_llm = not a.offline and res["llm_explanations"] == 0
    return 1 if no_llm or res["with_problems"] or any(c["error"] for c in res["calls"]) else 0


if __name__ == "__main__":
    sys.exit(main())
