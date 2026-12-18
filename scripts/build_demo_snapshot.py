"""Record the demo data: real system answers for the demo sentences, replayed by the website's demo mode.

Demo mode (?demo=1) is the normal website. Only the two requests that call the LLM, /api/search and
/api/compare, are answered from this file, and only for the sentences recorded here; everything else
(ontology, graph, graph analysis, meme pages, images) still comes from the running API. The page header
says "Demo data · recorded <date>".

    .venv/bin/python scripts/build_demo_snapshot.py            # LLM: 5 requests per sentence
    .venv/bin/python scripts/build_demo_snapshot.py --offline  # no LLM: e5 linking + template reasons

Each sentence is parsed by the LLM once; the parse is reused for the search and the comparison, in both
languages (only the reasons are written per language). The responses are what the API returns for the
requests the search page sends (search with reasons, compare B0 vs M with reasons). Checks before writing:
the parse found the expected intent, the multi-hop sentence has a broader-step result, every path edge is in
the graph, every image exists, and (with the LLM) the top results have LLM reasons. If a check fails nothing
is written and the old file stays.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from demo_check import check_reason  # noqa: E402  (same reason rules as the live demo check)

OUT = ROOT / "web" / "public" / "demo" / "snapshot.json"
# (sentence, English gloss, intent the parse must find, needs a broader-step result); same list as App.jsx EXAMPLES
SENTENCES = [
    ("朋友考試考砸了，想安慰他", "My friend failed an exam and I want to comfort him", "I002", False),
    ("我考試考砸了，想自嘲", "I failed my exam and want to make fun of myself", "I001", True),
    ("同事又雙標，好想吐槽", "My coworker has double standards again; I want to roast him", "I011", False),
    ("朋友說他終於脫單了", "My friend says he finally has a partner", None, False),
]
LANGS = ("en", "zh")
SEARCH_K, COMPARE_K = 8, 5               # what the search page asks for (App.jsx)
FINGERPRINT_FILES = ("memes.json", "usages.json", "concepts.csv", "relations.csv", "embeddings.npy")


class SnapshotError(RuntimeError):
    pass


def need(cond, msg):
    if not cond:
        raise SnapshotError(msg)


def git_version() -> str:
    try:
        run = lambda *a: subprocess.run(a, cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        return run("git", "rev-parse", "--short", "HEAD") + ("+uncommitted" if run("git", "status", "--porcelain", "--untracked-files=no") else "")
    except Exception:
        return "unknown"


def data_fingerprint(folder: Path) -> str:
    h = hashlib.sha256()
    for name in FINGERPRINT_FILES:
        h.update((folder / name).read_bytes())
    return h.hexdigest()[:12]


def check_rows(engine, rows, where):
    """Every knowledge-path edge exists in the graph and every image exists."""
    broader = {(r.source_id, r.target_id) for r in engine.ds.approved().relations}
    for r in rows:
        need((ROOT / r["meme"]["image_url"].lstrip("/")).exists(), f"{where}: image missing for {r['meme']['id']}")
        for p in r["knowledge_paths"]:
            n, edges = p["nodes"], p["edges"]
            for i, kind in enumerate(edges):
                a, b = n[i]["id"] if isinstance(n[i], dict) else n[i], n[i + 1]["id"] if isinstance(n[i + 1], dict) else n[i + 1]
                kind = kind["type"] if isinstance(kind, dict) else kind
                if kind == "BROADER":
                    ok = (a, b) in broader
                elif b in engine.usages:
                    u = engine.usages[b]
                    ok = a in set(u.situation_ids) | set(u.intent_ids) | set(u.emotion_ids)
                else:
                    ok = engine.usage_meme.get(a) == b
                need(ok, f"{where}: {r['meme']['id']} path edge {a} -{kind}- {b} is not in the graph")


def record(engine, text, lang, parsed, parse_ctx, offline):
    """The two responses the search page gets for this sentence, as the API would return them."""
    search = engine.search(text, method="M", parsed=parsed, top_k=SEARCH_K, explain=True, lang=lang)
    compare = engine.compare(text, methods=("B0", "M"), parsed=parsed, top_k=COMPARE_K, explain=False, lang=lang)
    # M rows rank exactly as in the search above, so reuse its reasons; B0 rows get their own
    reasons = {r["meme"]["id"]: (r["explanation"], r["explanation_source"]) for r in search["results"]}
    for r in compare["methods"]["M"]:
        r["explanation"], r["explanation_source"] = reasons[r["meme"]["id"]]
    err, _ = engine._explain(text, compare["methods"]["B0"], lang)
    compare["llm_error"] = " ".join(filter(None, (compare["llm_error"], err and f"B0 {err}")))
    for resp in (search, compare):
        resp.update(parse_ctx)                 # the parse came from the LLM once; say so, as the API would
    if not offline:
        need(not search["llm_error"] and not compare["llm_error"], f"{text} ({lang}): LLM error {search['llm_error']} {compare['llm_error']}")
        need(all(r["explanation_source"] == "llm" for r in search["results"][:5]), f"{text} ({lang}): top results lack LLM reasons")
    return search, compare


def build(offline: bool) -> tuple[dict, list[str]]:
    from memegraph import llm as L
    from memegraph.dataio import DATA
    from memegraph.search import SearchEngine

    client = None
    if not offline:
        client = L.OpenRouterClient.from_env()
        need(client is not None, "no LLM configured (OPENROUTER_API_KEY / OPENROUTER_MODEL); use --offline")
    engine = SearchEngine(llm=client)
    warnings, queries = [], []
    for text, gloss, intent, multihop in SENTENCES:
        if offline:
            parsed, mode = engine.linker.link(text, engine.encoder.encode_query(text)), "live_linking"
        else:
            try:
                parsed, mode = L.parse_query(client, text, engine.ds.concepts), "llm_parse"
            except L.LLMError as e:
                raise SnapshotError(f"{text}: LLM parse failed ({e})")
        if intent:
            need(intent in parsed.intent_ids, f"{text}: parse did not find intent {intent} (got {parsed.intent_ids})")
        ctx = dict(parse_mode=mode, llm_model=getattr(client, "model", ""), llm_cached=False)
        entry = dict(q=text, gloss=gloss, search={}, compare={})
        for lang in LANGS:
            s, c = record(engine, text, lang, parsed, ctx, offline)
            for rows, where in ((s["results"], "search"), (c["methods"]["B0"], "B0"), (c["methods"]["M"], "M")):
                check_rows(engine, rows, f"{text} {where}")
            if multihop:
                need(any(r["match"]["hops"] > 0 for r in s["results"][:5]), f"{text}: no top-5 result reached through a broader step")
            for r in s["results"][:5] + c["methods"]["B0"][:5]:
                if r["explanation_source"] == "llm":
                    warnings += [f"{text} ({lang}) {r['meme']['id']}: {p}" for p in check_reason(r, lang)]
            entry["search"][lang], entry["compare"][lang] = s, c
        queries.append(entry)
        print(f"  {text}: {mode} {s['parsed']['names']} target={s['parsed'].get('target')}")
        print("    M:  " + ", ".join(f"{r['meme']['id']}({r['match']['kind']},{r['match']['hops']})" for r in s["results"][:5]))
        print("    B0: " + ", ".join(r["meme"]["id"] for r in c["methods"]["B0"]))
    meta = dict(generated_at=dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                code_version=git_version(), data_fingerprint=data_fingerprint(DATA),
                llm_model=getattr(client, "model", "") or None, warnings=warnings,
                command="python scripts/build_demo_snapshot.py" + (" --offline" if offline else ""))
    return dict(meta=meta, queries=queries), warnings


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="no LLM: e5 concept linking and template reasons")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    if not a.offline:
        print(f"about {len(SENTENCES) * (1 + 2 * len(LANGS))} LLM requests")
    try:
        snap, warnings = build(a.offline)
    except SnapshotError as e:
        print(f"demo data NOT written: {e}", file=sys.stderr)
        return 1
    a.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = a.out.with_suffix(".tmp")
    tmp.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(a.out)
    print(f"wrote {a.out.name} ({snap['meta']['code_version']}, data {snap['meta']['data_fingerprint']})")
    for w in warnings:
        print("  WARNING reason check:", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
