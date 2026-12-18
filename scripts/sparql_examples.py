"""SPARQL queries over the reasoned OWL knowledge base (asserted + inferred facts).

    .venv/bin/python scripts/sparql_examples.py      # -> results/owl/sparql_examples.md

Every query depends on facts the reasoner adds (defined classes, transitive BROADER, property chains,
SKOS alignment); the report shows how many result rows would be found on the asserted graph alone.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memegraph.dataio import Dataset  # noqa: E402

spec = importlib.util.spec_from_file_location("build_owl", ROOT / "scripts" / "build_owl.py")
bo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bo)

PREFIX = """PREFIX mg: <https://example.org/memegraph#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""
QUERIES = [
    ("推論類別：哪些梗圖屬於「挫折類梗圖」（SetbackMeme）？",
     "SetbackMeme 是定義類別（∃fitsSituation.SetbackSituation），資料中沒有任何梗圖直接標這個類別。",
     """SELECT ?meme ?title WHERE {
  ?meme a mg:SetbackMeme ; mg:title ?title .
} ORDER BY ?meme"""),
    ("階層查詢：哪些用法適用於「表現不佳」（含所有下位情境）？",
     "用屬性鏈 inSituation ∘ broader ⊑ inBroaderSituation 與 broader 遞移推出。",
     """SELECT ?usage ?specific ?desc WHERE {
  ?target skos:prefLabel "表現不佳"@zh .
  ?usage mg:relevantSituation ?target ; mg:inSituation ?s ; mg:description ?desc .
  ?s skos:prefLabel ?specific .
} ORDER BY ?usage"""),
    ("一圖多用：既能自嘲、又能吐槽別人的梗圖",
     "SelfMockeryMeme 與 RoastUsage 都是推論出的類別；體現 Usage 作為 N 元關係節點的價值。",
     """SELECT ?meme ?title ?roast WHERE {
  ?meme a mg:SelfMockeryMeme ; mg:title ?title ; mg:hasUsage ?u .
  ?u a mg:RoastUsage , mg:OtherDirectedUsage ; mg:description ?roast .
} ORDER BY ?meme"""),
    ("重用 SKOS：用別名「考砸」找概念，並沿 skos:broaderTransitive 列出所有上位概念",
     "mg:broader ⊑ skos:broaderTransitive（對齊公理），所以標準 SKOS 工具不需認識 mg: 也能走階層。",
     """SELECT ?concept ?name ?broader WHERE {
  ?c skos:altLabel "考砸"@zh ; skos:prefLabel ?name ; skos:broaderTransitive ?b .
  ?b skos:prefLabel ?broader .
  BIND(STRAFTER(STR(?c), "#") AS ?concept)
} ORDER BY ?broader"""),
]


def short(v) -> str:
    s = str(v)
    return s.split("#")[-1] if s.startswith(str(bo.MG)) else s


def main() -> int:
    ds = Dataset.load().approved()
    g, _ = bo.build(ds)
    closure, errors = bo.reason(g)
    if errors:
        raise SystemExit(f"knowledge base is inconsistent: {errors[:2]}")
    md = ["# SPARQL 查詢範例（OWL 推理後的知識庫）", "",
          "查詢對象：`ontology/memegraph_kb.ttl` 經 owlrl（OWL 2 RL）推理後的圖。"
          "每題都列出「只用斷言事實」時能找到的筆數，以顯示推理的貢獻。", ""]
    for i, (title, why, q) in enumerate(QUERIES, 1):
        rows = list(closure.query(PREFIX + q))
        asserted = len(list(g.query(PREFIX + q)))
        md += [f"## {i}. {title}", "", why, "", "```sparql", q, "```", "",
               f"推理後 **{len(rows)}** 筆；只用斷言事實 **{asserted}** 筆。", ""]
        if rows:
            cols = [str(v) for v in rows[0].labels] if hasattr(rows[0], "labels") else []
            cols = cols or [f"c{k}" for k in range(len(rows[0]))]
            md += ["| " + " | ".join(cols) + " |", "|" + " --- |" * len(cols)]
            for r in rows[:12]:
                md.append("| " + " | ".join(short(v).replace("|", "／") for v in r) + " |")
            if len(rows) > 12:
                md.append(f"| …（共 {len(rows)} 筆） |" + " |" * (len(cols) - 1))
        md.append("")
    out = ROOT / "results" / "owl" / "sparql_examples.md"
    out.write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
