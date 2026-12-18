"""Build the OWL knowledge base (TBox + defined classes + approved data) and run an OWL 2 RL reasoner.

    .venv/bin/python scripts/build_owl.py [--data data] [--out results/owl]

Outputs
  ontology/memegraph_kb.ttl     TBox + generated defined classes + ABox (asserted facts only)
  <out>/inferred.ttl            facts added by the reasoner (closure minus asserted)
  <out>/reasoning.json / .md    counts per rule, example inferred facts, consistency check,
                                and a negative test showing a violation is detected

The reasoner is owlrl (pure-Python OWL 2 RL); no Java needed.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import owlrl
import csv

from rdflib import RDF, RDFS, OWL, SKOS, XSD, BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memegraph.dataio import DATA, Dataset  # noqa: E402

MG = Namespace("https://example.org/memegraph#")
TBOX = ROOT / "ontology" / "memegraph.ttl"
WD = Namespace("http://www.wikidata.org/entity/")
ALIGN = ROOT / "ontology" / "alignment.csv"
ERROR = URIRef("http://www.daml.org/2002/03/agents/agent-ont#ErrorMessage")

# Defined classes generated from concept *names* (skipped when the name is not in the dataset).
#   (class, label, property, concept name)  ->  class ≡ ∃property.{concept}
HAS_VALUE = [
    ("ComfortUsage", "安慰用法", "hasIntent", "安慰"),
    ("SelfMockeryUsage", "自嘲用法", "hasIntent", "自嘲"),
    ("RoastUsage", "吐槽用法", "hasIntent", "吐槽"),
    ("SetbackSituation", "挫折類情境", "broader", "遭遇挫折"),
]
# Classes whose named concept is itself a member: class ≡ {concept} ⊔ ∃property.{concept}
# (遭遇挫折 is a setback situation too, not only the situations below it).
INCLUDE_SELF = {"SetbackSituation"}
#   (class, label, property, filler class)  ->  class ≡ ∃property.filler
SOME = [
    ("ComfortMeme", "安慰梗圖", "hasUsage", "ComfortUsage"),
    ("SelfMockeryMeme", "自嘲梗圖", "hasUsage", "SelfMockeryUsage"),
    ("SetbackMeme", "挫折類梗圖", "fitsSituation", "SetbackSituation"),
]


def iri(x: str) -> URIRef:
    return MG[x]


def restriction(g: Graph, prop: URIRef, kind: URIRef, value) -> BNode:
    r = BNode()
    g.add((r, RDF.type, OWL.Restriction))
    g.add((r, OWL.onProperty, prop))
    g.add((r, kind, value))
    return r


def build(ds: Dataset) -> tuple[Graph, dict]:
    g = Graph()
    g.parse(TBOX, format="turtle")
    g.bind("mg", MG)
    by_name = {c.name: c.id for c in ds.concepts}
    rules = {}
    for cls, label, prop, name in HAS_VALUE:
        if name not in by_name:
            continue
        g.add((iri(cls), RDF.type, OWL.Class))
        g.add((iri(cls), RDFS.label, Literal(label, lang="zh")))
        has_value = restriction(g, iri(prop), OWL.hasValue, iri(by_name[name]))
        if cls in INCLUDE_SELF:
            one = BNode()
            g.add((one, RDF.type, OWL.Class))
            Collection(g, (items := BNode()), [iri(by_name[name])])
            g.add((one, OWL.oneOf, items))
            union = BNode()
            g.add((union, RDF.type, OWL.Class))
            Collection(g, (parts := BNode()), [one, has_value])
            g.add((union, OWL.unionOf, parts))
            g.add((iri(cls), OWL.equivalentClass, union))
            rules[cls] = f"{cls} ≡ {{{name}}} ⊔ ∃{prop}.{{{name}}}"
        else:
            g.add((iri(cls), OWL.equivalentClass, has_value))
            rules[cls] = f"{cls} ≡ ∃{prop}.{{{name}}}"
    for cls, label, prop, filler in SOME:
        if filler not in rules:
            continue
        g.add((iri(cls), RDF.type, OWL.Class))
        g.add((iri(cls), RDFS.label, Literal(label, lang="zh")))
        g.add((iri(cls), OWL.equivalentClass, restriction(g, iri(prop), OWL.someValuesFrom, iri(filler))))
        rules[cls] = f"{cls} ≡ ∃{prop}.{filler}"

    # ABox: only facts; class membership of usages/concept facets is left for the reasoner where
    # the TBox can derive it (domain/range), but we assert the basic types for readability.
    g.bind("skos", SKOS)
    g.bind("wd", WD)
    for c in ds.concepts:
        g.add((iri(c.id), RDF.type, iri(c.type)))
        g.add((iri(c.id), RDFS.label, Literal(c.name, lang="zh")))
        g.add((iri(c.id), SKOS.prefLabel, Literal(c.name, lang="zh")))
        for a in c.aliases:
            g.add((iri(c.id), SKOS.altLabel, Literal(a, lang="zh")))
        if c.definition:
            g.add((iri(c.id), SKOS.definition, Literal(c.definition, lang="zh")))
    known = {c.id for c in ds.concepts}
    if ALIGN.exists():
        with open(ALIGN, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if row["local_id"] in known:          # class-level mappings live in the TBox
                    g.add((iri(row["local_id"]), SKOS[row["match"]], WD[row["external"].split(":")[1]]))
    for r in ds.relations:
        g.add((iri(r.source_id), MG.broader, iri(r.target_id)))
    for m in ds.memes:
        g.add((iri(m.id), RDF.type, MG.Meme))
        g.add((iri(m.id), MG.title, Literal(m.title, lang="zh")))
        if m.source_url:
            g.add((iri(m.id), MG.sourceUrl, Literal(m.source_url, datatype=XSD.anyURI)))
    for u in ds.usages:
        g.add((iri(m_id := u.meme_id), MG.hasUsage, iri(u.id)))
        g.add((iri(u.id), MG.description, Literal(u.description, lang="zh")))
        if u.target:
            g.add((iri(u.id), MG.target, Literal(u.target)))
        if u.tone:
            g.add((iri(u.id), MG.tone, Literal(u.tone, lang="zh")))
        for prop, ids in (("inSituation", u.situation_ids), ("hasIntent", u.intent_ids),
                          ("expressesEmotion", u.emotion_ids)):
            for cid in ids:
                g.add((iri(u.id), iri(prop), iri(cid)))
        del m_id
    return g, rules


def reason(g: Graph) -> tuple[Graph, list[str]]:
    closure = Graph()
    for t in g:
        closure.add(t)
    owlrl.DeductiveClosure(owlrl.OWLRL_Semantics).expand(closure)
    errors = sorted({str(o) for s in closure.subjects(RDF.type, ERROR) for o in closure.objects(s, None)
                     if isinstance(o, Literal)})
    return closure, errors


ZH_REASON = {"root not expanded": "根概念不展開", "more than 2 hops": "超過 2 跳"}


def retrieval_check(ds: Dataset, closure: Graph, max_hops: int = 2) -> dict:
    """Cross-check the two implementations of the hierarchy.

    GraphRAG expands a usage's situation upward in Python (<= max_hops, the root that is marked
    not expandable is skipped, each hop is down-weighted). Every broader situation it uses must also
    be entailed by the reasoner as `usage inBroaderSituation situation` (rule R2 + transitivity R1).
    The reverse is not required: the reasoner also derives facts retrieval deliberately leaves out.
    """
    from memegraph.graph_backend import InMemoryBackend
    be = InMemoryBackend(ds)
    concepts = {c.id: c for c in ds.concepts}
    used, missing = set(), []
    for u in ds.usages:
        for sid in u.situation_ids:
            for cid, path in be.broader_reach(sid, max_hops).items():
                if cid == sid:
                    continue
                used.add((u.id, cid))
                if (MG[u.id], MG.inBroaderSituation, MG[cid]) not in closure:
                    missing.append(dict(usage=u.id, situation=cid, path=path))
    owl = {(local(s), local(o)) for s, o in closure.subject_objects(MG.inBroaderSituation)}
    owl = {(u, c) for u, c in owl if u and c}
    # why the reasoner has more: the root is not expanded, or the concept is more than max_hops up
    unexpandable = {cid for cid, c in concepts.items() if not c.expandable}
    owl_only = owl - used
    reasons = Counter("root not expanded" if c in unexpandable else f"more than {max_hops} hops"
                      for _, c in owl_only)
    return dict(max_hops=max_hops, retrieval_pairs=len(used), entailed=len(used) - len(missing),
                missing=missing, owl_pairs=len(owl), owl_only=len(owl_only), owl_only_reasons=dict(reasons))


def local(x) -> str:
    return str(x).split("#")[-1] if str(x).startswith(str(MG)) else ""


def walkthrough(g: Graph, inferred: Graph, ds: Dataset, names: dict) -> list[str]:
    """Step-by-step derivation for M123, checking which facts are asserted and which are inferred."""
    meme = "M123"
    usage = next((u for u in sorted(ds.usages, key=lambda u: u.id) if u.meme_id == meme and u.situation_ids), None)
    if usage is None or meme not in names:
        return []
    up = {}
    for r in ds.relations:
        up.setdefault(r.source_id, []).append(r.target_id)
    sid, chain = usage.situation_ids[0], [usage.situation_ids[0]]
    while up.get(chain[-1]):
        chain.append(up[chain[-1]][0])
    root = chain[-1]

    def status(t) -> str:
        return "斷言" if t in g else "推論" if t in inferred else "（不成立）"

    def n(x):
        return names.get(x, x)

    rows = [
        ("資料", (MG[meme], MG.hasUsage, MG[usage.id]), f"{meme} hasUsage {usage.id}"),
        ("資料", (MG[usage.id], MG.inSituation, MG[sid]), f"{usage.id} inSituation {n(sid)}"),
    ]
    rows += [("資料", (MG[a], MG.broader, MG[b]), f"{n(a)} broader {n(b)}") for a, b in zip(chain, chain[1:])]
    rows += [
        ("R1 遞移", (MG[sid], MG.broader, MG[root]), f"{n(sid)} broader {n(root)}"),
        ("定義類別", (MG[sid], RDF.type, MG.SetbackSituation), f"{n(sid)} a SetbackSituation"),
        ("子屬性", (MG[usage.id], MG.relevantSituation, MG[sid]), f"{usage.id} relevantSituation {n(sid)}"),
        ("R3 屬性鏈", (MG[meme], MG.fitsSituation, MG[sid]), f"{meme} fitsSituation {n(sid)}"),
        ("定義類別", (MG[meme], RDF.type, MG.SetbackMeme), f"{meme} a SetbackMeme"),
    ]
    out = ["", f"## 逐步推導：{meme}「{names[meme]}」為什麼是 SetbackMeme", "",
           "| 步驟 | 依據 | 事實 | 來源 |", "| ---: | --- | --- | --- |"]
    out += [f"| {i} | {rule} | {text} | {status(t)} |" for i, (rule, t, text) in enumerate(rows, 1)]
    if len(chain) >= 3:
        r2 = (MG[usage.id], MG.inBroaderSituation, MG[chain[2]])
        out += ["", f"這條分類不需要 R2。R2 用在別處：R1 先推出 {n(sid)} broader {n(chain[2])}，R2 再推出 "
                f"{usage.id} inBroaderSituation {n(chain[2])}（{status(r2)}）；SPARQL 範例 2 查「適用於表現不佳的用法」"
                "就是靠這類事實（經子屬性 relevantSituation）。"]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "owl")
    ap.add_argument("--kb", type=Path, default=ROOT / "ontology" / "memegraph_kb.ttl")
    a = ap.parse_args()
    ds = Dataset.load(a.data).approved()
    names = {c.id: c.name for c in ds.concepts} | {m.id: m.title for m in ds.memes}

    g, rules = build(ds)
    closure, errors = reason(g)
    # keep only inferred facts about our own vocabulary/individuals (drop RDFS/OWL axiomatic noise)
    inferred = Graph()
    inferred.bind("mg", MG)
    for s, p, o in closure:
        if (s, p, o) in g or not local(s) or not local(p) and p != RDF.type:
            continue
        if p == RDF.type and not local(o):
            continue
        inferred.add((s, p, o))

    a.out.mkdir(parents=True, exist_ok=True)
    a.kb.parent.mkdir(parents=True, exist_ok=True)
    g.serialize(a.kb, format="turtle")
    inferred.serialize(a.out / "inferred.ttl", format="turtle")

    def name(x) -> str:
        k = local(x)
        return f"{k}（{names[k]}）" if k in names else k

    counts = Counter()
    examples: dict[str, list[str]] = {}
    for s, p, o in sorted(inferred):
        key = f"type {local(o)}" if p == RDF.type else local(p)
        counts[key] += 1
        examples.setdefault(key, [])
        if len(examples[key]) < 4:
            examples[key].append(f"{name(s)} —{local(p) if p != RDF.type else 'a'}→ {name(o)}")

    # negative test: a concept typed both Situation and Intent must be reported as inconsistent
    bad = Graph()
    for t in g:
        bad.add(t)
    first = next(c.id for c in ds.concepts if c.type == "Situation")
    bad.add((iri(first), RDF.type, MG.Intent))
    _, bad_errors = reason(bad)

    usage_count = len(ds.usages)
    sit_closure = {k: v for k, v in counts.items() if k in ("inBroaderSituation", "relevantSituation", "fitsSituation")}
    report = dict(
        asserted_triples=len(g), inferred_triples=len(inferred), consistent=not errors, errors=errors,
        negative_test=dict(injected=f"{first} a Situation, Intent", detected=bool(bad_errors),
                           messages=bad_errors[:2]),
        rules=rules, inferred_by_kind=dict(sorted(counts.items(), key=lambda kv: -kv[1])),
        examples=examples, usages=usage_count, situation_closure=sit_closure,
    )
    # key inferred facts: memes classified as SetbackMeme only through >= 2 BROADER hops
    parents = {}
    for r in ds.relations:
        parents.setdefault(r.source_id, []).append(r.target_id)

    def chain(cid: str, goal: str, path=()) -> list[str] | None:
        path = path + (cid,)
        if cid == goal:
            return list(path)
        for p in parents.get(cid, []):
            c = chain(p, goal, path)
            if c:
                return c
        return None

    root = next((c.id for c in ds.concepts if c.name == "遭遇挫折"), None)
    key_facts = []
    for u in sorted(ds.usages, key=lambda u: u.id) if root else []:
        for sid in u.situation_ids:
            c = chain(sid, root)
            if c and len(c) >= 3 and (MG[u.meme_id], RDF.type, MG.SetbackMeme) in inferred:
                key_facts.append(dict(meme=u.meme_id, title=names[u.meme_id], usage=u.id,
                                      chain=[names[x] for x in c]))
    direct = sum(root in u.situation_ids for u in ds.usages) if root else 0
    report["key_inferred_facts"] = key_facts
    check = retrieval_check(ds, closure)
    report["retrieval_check"] = check
    (a.out / "reasoning.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    md = ["# OWL 推理結果", "",
          f"本體：`ontology/memegraph.ttl`（OWL 2 RL）；推理器：owlrl {owlrl.__version__}。",
          f"已斷言三元組 {len(g)}，推理新增 {len(inferred)}（只計本專案詞彙）。", "",
          f"**一致性：** {'一致，0 個違反' if not errors else '不一致：' + '；'.join(errors[:3])}。",
          f"**反例測試：** 把 {first} 同時標成 Situation 與 Intent → "
          f"{'推理器偵測到違反（' + bad_errors[0][:80] + '…）' if bad_errors else '未偵測到（異常）'}。", "",
          "## 規則", "",
          "| 規則 | 內容 |", "| --- | --- |",
          "| C1 | Situation／Intent／Emotion 互斥；Meme／Usage／Concept 互斥 |",
          "| R1 | broader 具遞移性 |",
          "| R2 | inSituation ∘ broader ⊑ inBroaderSituation（用法也適用於上位情境） |",
          "| R3 | hasUsage ∘ relevantSituation ⊑ fitsSituation；hasUsage ∘ hasIntent ⊑ servesIntent |",
          "| D1 | SelfDirectedUsage ≡ target 值為 self；OtherDirectedUsage ≡ target 值為 other（兩者互斥） |"]
    md += [f"| 定義類別 | {v} |" for v in rules.values()]
    md += ["", "## 推理出的事實（依類型）", "", "| 類型 | 數量 | 例子 |", "| --- | ---: | --- |"]
    for k, v in report["inferred_by_kind"].items():
        md.append(f"| {k} | {v} | {'<br>'.join(examples[k][:2])} |")
    if key_facts:
        md += ["", "## 關鍵推論事實（用法沒有直接標「遭遇挫折」）", "",
               f"直接標「遭遇挫折」的只有 {direct} 筆用法。下列梗圖的用法標的是更具體的情境，推理器把情境接到「遭遇挫折」，"
               "再用 R3 和定義類別把梗圖歸為 SetbackMeme。情境離「遭遇挫折」2 層時，R1 或 R2 擇一即可；"
               "3 層以上時，R1（遞移）不可少，因為屬性鏈只往上接一層。", ""]
        for f in key_facts:
            layers = len(f["chain"]) - 1
            need = "R2 或 R1，加上 R3、定義類別" if layers == 2 else "R1（不可少）、R3、定義類別"
            md.append(f"- {f['meme']}「{f['title']}」：{f['usage']} 的情境 {' → '.join(f['chain'])}"
                      f"（{layers} 層；需要 {need}）⇒ {f['meme']} a SetbackMeme")
    md += walkthrough(g, inferred, ds, names)
    md += ["", "## 檢索與推理器互相核對", "",
           "GraphRAG 在 Python 裡沿 broader 往上找（最多 "
           f"{check['max_hops']} 跳、每跳打折、不展開根概念）；推理器則用規則 R1、R2 推出所有上位情境。"
           "這裡用檢索的同一個往上找函式，從每筆用法標的情境往上（最多 "
           f"{check['max_hops']} 跳），逐筆確認推理器也推得出來。這驗證兩邊對同一棵階層的理解一致；"
           "檢索實際是從查詢的情境往上找，所以這不是逐一驗證每次推薦。", "",
           f"- Python 往上找得到的（用法, 上位情境）組合：{check['retrieval_pairs']} 組，"
           f"推理器推得出的：{check['entailed']} 組，不一致：{len(check['missing'])} 組。",
           f"- 推理器推出、但檢索刻意不用的：{check['owl_only']} 組"
           + (f"（{'、'.join(f'{ZH_REASON.get(k, k)} {v} 組' for k, v in check['owl_only_reasons'].items())}）" if check['owl_only'] else "")
           + "。原因：計分需要知道「隔幾跳」來打折，推理器的遞移結果不保留跳數；"
           "根概念「遭遇挫折」幾乎涵蓋所有負面情境，展開會讓每張負面梗圖都變成候選。"
           "邏輯上這些事實仍然成立，所以 SetbackMeme 等定義類別照樣推得出來。"]
    (a.out / "reasoning.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    # pipeline gate: an inconsistent ontology or a retrieval/reasoner mismatch fails the build
    return 0 if not errors and not check["missing"] else 1


if __name__ == "__main__":
    sys.exit(main())
