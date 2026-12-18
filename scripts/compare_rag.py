"""5-question side-by-side comparison: traditional RAG vs our GraphRAG.

Traditional RAG = vector search of the raw query over usage descriptions only (method B0).
GraphRAG        = LLM query parsing -> concept match + BROADER multi-hop -> semantic + graph score
                  (method M) + LLM explanations.
Q5 starts from a meme instead of a query: RAG = nearest memes to its usage text;
GraphRAG = meme -> usage -> concepts (-> BROADER) -> other memes.

LLM outputs (parses, explanations) are cached in results/compare/llm_cache.json, so re-running
gives the same tables; delete the cache to call the LLM again.

    .venv/bin/python scripts/compare_rag.py           # -> results/compare/compare5.{json,md}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memegraph import llm as L  # noqa: E402
from memegraph.schema import QueryConcepts  # noqa: E402
from memegraph.search import SearchEngine  # noqa: E402

OUT = ROOT / "results" / "compare"
CACHE = OUT / "llm_cache.json"
K = 3
QUERIES = [
    ("Q1", "期中考直接爆掉，想找一張圖嘲笑自己", "多跳：考試表現不佳 → 學業表現不佳 → 表現不佳"),
    ("Q2", "報告被老闆退件，想自嘲一下", "多跳：工作表現不佳沒有直接用法，要靠上位概念找圖"),
    ("Q3", "朋友考試考砸了，想安慰他", "與 Q1 情境相同、意圖與對象相反"),
    ("Q4", "朋友講了一個超扯的藉口，想吐槽他", "意圖與語氣的區分（吐槽 vs. 抱怨／自嘲）"),
]
Q5_MEME = "M123"   # 讀了書，成績還是一樣爛

# Written by hand after reading the results (re-check if the data or the LLM cache changes).
ANALYSIS = {
    "Q1": "**GraphRAG 較好。** RAG 第 2 名 M131（上課被點名回答）只是字面上跟「考試」接近，情境不對；GraphRAG 前 3 名都是考差自嘲。"
          "M126 的用法標的是更廣的「表現不佳」，靠 BROADER 兩跳（考試表現不佳 → 學業表現不佳 → 表現不佳）才被找到，說明上下位階層的作用。",
    "Q2": "**互有勝負，GraphRAG 的第 3 名較弱。** 「工作表現不佳」沒有任何梗圖直接使用，GraphRAG 靠上位概念「表現不佳」找到 M126（做不好的自嘲），"
          "這是純向量搜尋找不到的連結；RAG 則靠「老闆」字面相似找到 M137、M118，其中 M137 也合理。GraphRAG 第 3 名 M112 只符合意圖「自嘲」，"
          "情境（被塞額外工作）不符，LLM 推薦理由仍硬湊出關聯，顯示理由生成可能替弱結果合理化，這是目前的限制。資料面原因：工作表現不佳的梗圖太少。",
    "Q3": "**GraphRAG 明顯較好。** 與 Q1 情境相同但意圖相反。RAG 第 2、3 名 M149、M123 是自嘲圖，傳給難過的朋友會變成嘲笑他；"
          "GraphRAG 解析出意圖「安慰」與對象「他人」，意圖權重加上對象不符的懲罰，讓前 3 名全是安慰圖。向量搜尋分不出「同情境、不同意圖」。",
    "Q4": "**GraphRAG 較好。** RAG 第 2、3 名 M123（考試）、M110（我又幹嘛了）只是句型相似，與吐槽無關；"
          "GraphRAG 透過情境「遇到離譜言行」＋意圖「吐槽」找到 3 張都適合回嘴的圖，且推薦理由說明各自適用的細部情況（雙標、反問、以朋友名義）。",
    "Q5": "**GraphRAG 提供不同角度。** 從梗圖出發時，RAG 只能找描述文字相近的圖（多半同樣是考試）；GraphRAG 沿 梗圖 → 用法 → 概念 → 其他梗圖 走，"
          "因 M123 有「調侃朋友」這個第二種用法，找到 M053（你遜斃了）這類吐槽圖，呈現「同一張圖的不同用法連到不同社群」的 N 元關係效果。"
          "兩者都有 M149、M126，表示考試自嘲這一群在兩種方法下都很集中。",
}


def short(r: dict) -> dict:
    return dict(id=r["meme"]["id"], title=r["meme"]["title"], score=r["score"],
                semantic=r["semantic_score"], graph=r["graph_score"],
                usage=r["best_usage"]["description"],
                path=" → ".join(r["knowledge_paths"][0]["names"][:-2]) if r["knowledge_paths"] else "",
                explanation=r.get("explanation", ""), explanation_source=r.get("explanation_source", ""))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    client = L.OpenRouterClient.from_env()
    e = SearchEngine(llm=None)          # LLM is called here explicitly so its output can be cached
    out = []
    for qid, text, focus in QUERIES:
        c = cache.setdefault(qid, {})
        if c.get("query") != text:                 # cache entries are only valid for the same question
            c.clear()
            c["query"] = text
        if "parsed" not in c:
            if client is None:
                raise SystemExit("no cached parse and OPENROUTER_* not set in .env")
            c["parsed"] = L.parse_query(client, text, e.ds.concepts).model_dump()
            c["model"] = client.model
        parsed = QueryConcepts(**c["parsed"])
        rag = [short(r) for r in e.search(text, "B0", top_k=K)["results"]]
        g = e.search(text, "M", parsed=parsed, top_k=K)
        if "explanations" not in c and client is not None:
            try:
                c["explanations"] = L.explain(client, text, g["results"])
            except L.LLMError as err:
                print(f"{qid}: explanation failed ({err}); using templates")
        for r in g["results"]:
            reason = c.get("explanations", {}).get(r["meme"]["id"])
            r["explanation"] = reason or L.template_explanation(r)
            r["explanation_source"] = "llm" if reason else "template"
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        out.append(dict(id=qid, query=text, focus=focus, llm_model=c.get("model", ""),
                        parsed=g["parsed"]["names"], target=parsed.target,
                        rag=rag, graphrag=[short(r) for r in g["results"]]))

    d = e.meme_detail(Q5_MEME, related_k=K)
    usage_text = " ".join(u["description"] for u in d["usages"])
    rag5 = [short(r) for r in e.search(usage_text, "B0", top_k=K + 1)["results"] if r["meme"]["id"] != Q5_MEME][:K]
    graph5 = []
    for rel in d["related"]:
        hits = [h for u in d["usages"] for c in u["situation"] + u["intent"]
                for h in e.concept_memes(c["id"], top_k=50)["results"] if h["meme"]["id"] == rel["meme"]["id"]]
        best = max(hits, key=lambda h: h["graph_score"]) if hits else None
        graph5.append(dict(id=rel["meme"]["id"], title=rel["meme"]["title"], graph=rel["graph_score"],
                           usage=best["usage"]["description"] if best else "",
                           path=" → ".join(best["knowledge_paths"][0]["names"][:-2]) if best else ""))
    out.append(dict(id="Q5", query=f"「{d['meme']['title']}」還能用在哪些情境？（從梗圖出發）",
                    focus="多跳：梗圖 → 用法 → 概念（→ 上位）→ 其他梗圖",
                    source_usages=[u["description"] for u in d["usages"]], rag=rag5, graphrag=graph5))

    (OUT / "compare5.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    md = ["# 5 題比較：傳統 RAG vs. GraphRAG", "",
          "傳統 RAG＝只用查詢文字對用法描述做向量搜尋（B0）。GraphRAG＝LLM 解析＋概念比對＋上下位多跳＋語意分數（M）＋LLM 推薦理由。", ""]
    for q in out:
        md += [f"## {q['id']}　{q['query']}", "", f"測試重點：{q['focus']}", ""]
        if "parsed" in q:
            md += [f"LLM 解析（{q['llm_model']}）：情境 {q['parsed']['situation']}、意圖 {q['parsed']['intent']}、"
                   f"情緒 {q['parsed']['emotion']}、對象 {q['target'] or '未知'}", ""]
        else:
            md += ["來源用法：" + "；".join(q["source_usages"]), ""]
        md += ["| # | 傳統 RAG | GraphRAG | GraphRAG 的圖譜路徑 |", "| --- | --- | --- | --- |"]
        for i in range(K):
            a = q["rag"][i] if i < len(q["rag"]) else None
            b = q["graphrag"][i] if i < len(q["graphrag"]) else None
            md.append(f"| {i + 1} | {a and a['id'] + ' ' + a['title']} | {b and b['id'] + ' ' + b['title']} | "
                      f"{(b and b['path']) or '—'} |")
        if q["id"] != "Q5":
            md += ["", "GraphRAG 推薦理由："]
            md += [f"- {b['id']}（{b['explanation_source']}）：{b['explanation']}" for b in q["graphrag"]]
        md += ["", "**比較與原因：**" + ANALYSIS.get(q["id"], "（待填）"), ""]
    md += ["## 總結", "",
           "- GraphRAG 在 4/5 題較好或提供 RAG 沒有的結果；優勢來自三處：意圖／對象區分（Q3、Q4）、上下位多跳補足資料稀少的情境（Q1、Q2）、用法節點連到不同用途（Q5）。",
           "- 傳統 RAG 的錯誤多為字面相似（同樣提到考試、老闆），但用途不對。",
           "- GraphRAG 的弱點：資料少的情境只剩意圖相符的圖可推（Q2 第 3 名），且 LLM 理由會替它合理化；需更多梗圖或在理由中標示「僅部分相符」。", ""]
    (OUT / "compare5.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
