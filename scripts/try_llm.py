"""Try the OpenRouter setup.

    .venv/bin/python scripts/try_llm.py models            # list free models (no key needed)
    .venv/bin/python scripts/try_llm.py "朋友考試考砸了，想安慰他"   # parse + search + explanations
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memegraph.llm import API, OpenRouterClient  # noqa: E402


def list_free_models() -> None:
    models = httpx.get(f"{API}/models", timeout=30).json()["data"]
    free = [m for m in models if str(m.get("pricing", {}).get("prompt")) == "0"
            and str(m.get("pricing", {}).get("completion")) == "0"]
    for m in sorted(free, key=lambda m: -int(m.get("context_length") or 0)):
        print(f"{m['id']:60} ctx={m.get('context_length')}")
    print(f"\n{len(free)} free models. Put one in .env as OPENROUTER_MODEL=<id>")


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    if sys.argv[1] == "models":
        list_free_models()
        return 0
    llm = OpenRouterClient.from_env()
    if llm is None:
        print("OPENROUTER_API_KEY / OPENROUTER_MODEL not set in .env")
        return 1
    from memegraph.search import SearchEngine
    res = SearchEngine(llm=llm).search(sys.argv[1], top_k=3, explain=True)
    print("model:", res["llm_model"], "| parse mode:", res["parse_mode"], "| error:", res["llm_error"] or "-")
    print("parsed:", json.dumps(res["parsed"]["names"], ensure_ascii=False), "target:", res["parsed"]["target"])
    for r in res["results"]:
        print(f"  {r['meme']['id']} {r['meme']['title']}  score={r['score']}  [{r['explanation_source']}] {r['explanation']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
