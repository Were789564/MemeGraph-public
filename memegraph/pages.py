"""Read-only data for the web pages: dataset overview, ontology, situation hierarchy and graph-ML results."""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from rdflib import Graph, Namespace, OWL, RDF, RDFS, URIRef
from rdflib.collection import Collection

from .dataio import Dataset, read_json
from .schema import FACETS, FACET_TO_TYPE

MG = Namespace("https://example.org/memegraph#")
DROP_CATEGORIES = (
    ("unsuitable", "課堂適宜性或隱私", "Class suitability or privacy",
     ("隱私", "裸露", "課堂", "未成年人", "冒犯")),
    ("quality", "畫質不佳", "Low image quality", ("模糊", "切斷", "畫質")),
    ("multi_panel", "非單格反應圖", "Not a single reaction image", ("多格", "兩格", "拼貼", "長篇對話")),
    ("background", "需要作品背景", "Requires source context", ("作品背景", "同溫層", "動漫", "VTuber")),
    ("no_subtitles", "影片截圖無字幕", "Video still without subtitles", ("無字幕的影片", "電影海報")),
    ("unclear", "語意不足", "Unclear meaning", ("不明", "語意不足", "看不懂")),
    ("specific", "情境過於特定", "Too specific for a general reaction", ("特定", "反應圖", "非單句", "不是梗圖")),
    ("other", "其他", "Other", ()),
)


def csv_rows(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def concept_view(concept):
    return dict(id=concept.id, name=concept.name, name_en=concept.name_en)


def concept_memes(dataset):
    result = defaultdict(set)
    for usage in dataset.usages:
        for facet in FACETS:
            for cid in usage.concepts(facet):
                result[cid].add(usage.meme_id)
    return result


def overview(folder: Path, root: Path) -> dict:
    reviewed = Dataset.load(folder)
    ds = reviewed.approved()
    metadata = csv_rows(folder / "metadata.csv")
    curation = csv_rows(folder / "curation.csv")
    source_by_meme = {r["meme_id"]: r["source_site"] for r in metadata}
    collected = Counter(source_by_meme.values())
    kept = Counter(source_by_meme.get(r["meme_id"], "其他") for r in curation if r["decision"] == "keep")
    categories = defaultdict(Counter)
    for row in curation:
        if row["decision"] != "drop":
            continue
        reason = row["reason"]
        key = next(key for key, _, _, keywords in DROP_CATEGORIES
                   if not keywords or any(word in reason for word in keywords))
        categories[key][reason] += 1
    by_concept = concept_memes(ds)
    report = root / "results/stats/kg_stats.json"
    reviews = csv_rows(root / "review/usages_review.csv")
    decisions = Counter(row["decision"].strip().lower() for row in reviews)
    if not reviews and report.is_file():
        saved = (read_json(report).get("review") or {}).get("decisions", {})
        decisions.update({key: row["count"] for key, row in saved.items()})
    usage_total = sum(decisions[key] for key in ("accept", "edit", "reject"))
    relations_decided = sum(r.review_status in {"approved", "rejected"} for r in reviewed.relations)

    counts = Counter(c.type for c in ds.concepts)
    by_facet = {facet: sorted((c for c in ds.concepts if c.type == kind),
                              key=lambda c: (-len(by_concept[c.id]), c.id))[:8]
                for facet, kind in FACET_TO_TYPE.items()}
    per_meme = Counter(u.meme_id for u in ds.usages)
    distribution = Counter(per_meme[m.id] for m in ds.memes)
    targets = Counter(u.target for u in ds.usages)
    tones = Counter(u.tone for u in ds.usages)
    return dict(
        sources=[dict(name=name, collected=collected[name], kept=kept[name])
                 for name in sorted(collected.keys() | kept.keys())],
        total_collected=sum(collected.values()), total_kept=sum(kept.values()),
        drop_categories=[dict(key=key, label_zh=zh, label_en=en, count=sum(categories[key].values()),
                              examples=sorted(reason for reason in categories[key] if reason)[:3])
                         for key, zh, en, _ in DROP_CATEGORIES],
        counts=dict(memes=len(ds.memes), usages=len(ds.usages),
                    concepts={facet: counts[kind] for facet, kind in FACET_TO_TYPE.items()},
                    broader=len(ds.relations), nodes=len(ds.memes) + len(ds.usages) + len(ds.concepts),
                    edges=len(ds.relations) + sum(1 + sum(len(u.concepts(f)) for f in FACETS) for u in ds.usages)),
        usages_per_meme={str(n): distribution[n] for n in sorted(distribution)},
        target={target: targets[target] for target in ("self", "other", "event")},
        tone=[dict(tone=tone, count=count) for tone, count in sorted(tones.items(), key=lambda item: (-item[1], item[0]))],
        top_concepts={facet: [dict(**concept_view(c), memes=len(by_concept[c.id])) for c in concepts]
                      for facet, concepts in by_facet.items()},
        review=dict(usage_accept_rate=(decisions["accept"] + decisions["edit"]) / usage_total if usage_total else None,
                    relation_accept_rate=len(ds.relations) / relations_decided if relations_decided else None),
    )


def hierarchy(ds: Dataset) -> dict:
    ds = ds.approved()
    concepts = {c.id: c for c in ds.concepts}
    by_concept = concept_memes(ds)
    children = defaultdict(set)
    narrower = set()
    for relation in ds.relations:
        child, parent = relation.source_id, relation.target_id
        if concepts[child].type == concepts[parent].type == "Situation":
            children[parent].add(child)
            narrower.add(child)

    @lru_cache(maxsize=None)
    def subtree(cid):
        descendants = [subtree(child) for child in sorted(children.get(cid, ()))]
        memes = by_concept[cid].union(*(mids for _, mids in descendants))
        return (dict(**item(cid), memes_total=len(memes), children=[row for row, _ in descendants]), memes)

    def item(cid):
        return dict(**concept_view(concepts[cid]), memes=len(by_concept[cid]))

    return dict(
        situations=[subtree(cid)[0] for cid in sorted(children.keys() - narrower)],
        flat_situations=[item(cid) for cid, c in sorted(concepts.items())
                         if c.type == "Situation" and cid not in narrower and cid not in children],
        intents=[item(cid) for cid, c in sorted(concepts.items()) if c.type == "Intent"],
        emotions=[item(cid) for cid, c in sorted(concepts.items()) if c.type == "Emotion"],
    )


def graphml(folder: Path, results: Path) -> dict:
    ds = Dataset.load(folder).approved()
    concepts = {c.id: c for c in ds.concepts}
    groups = read_json(results / "communities.json")["communities"]
    communities = []
    membership = {}
    for group in groups:
        cid = group["id"]
        membership.update({node: cid for node in group["member_ids"]})
        # name the group by the intent most usages inside it carry (ties: the order in communities.json)
        members = set(group["member_ids"])
        inside = Counter(i for u in ds.usages if u.id in members for i in u.intent_ids)
        order = [x["id"] for x in group["top_intents"]]
        top = max(inside, key=lambda i: (inside[i], -order.index(i) if i in order else -len(order))) if inside \
            else (order[0] if order else None)
        communities.append(dict(id=cid, size=group["node_count"],
                                dominant_intent=concept_view(concepts[top]) if top else None,
                                concepts=[c["id"] for c in group["concepts"]], memes=group["meme_ids"]))

    metrics = defaultdict(dict)
    for row in csv_rows(results / "centrality.csv"):
        metrics[row["id"]][row["metric"]] = float(row["value"])
    # The source lists a separate top ten for each metric. Missing values are unknown.
    ordered = sorted(metrics, key=lambda cid: (-metrics[cid].get("betweenness", -1),
                                               -metrics[cid].get("degree", -1), cid))
    centrality = [dict(**concept_view(concepts[cid]), type=concepts[cid].type,
                       degree=metrics[cid].get("degree"), betweenness=metrics[cid].get("betweenness"))
                  for cid in ordered[:15]]
    intent_usage = Counter(cid for u in ds.usages for cid in u.intent_ids)
    roast, mock, comfort, thanks, congrats = (intent_usage[cid] for cid in ("I011", "I001", "I002", "I004", "I018"))
    bridge_ids = [cid for cid in ("I011", "I001") if cid in metrics]
    intent_ids = list(dict.fromkeys(group["dominant_intent"]["id"] for group in communities if group["dominant_intent"]))
    extra = read_json(results / "insights.json") if (results / "insights.json").exists() else {}
    shuf, hold = extra.get("shuffle_test", {}), extra.get("holdout")
    # show a suggestion that passed the first sanity check, never an unchecked one
    kept = [x for x in extra.get("suggestions") or [] if x.get("review") == "keep"]
    sug = min(kept, key=lambda x: len(x["title"])) if kept else None     # shortest title reads best on screen

    def pct(d, key, field):
        return f"{d[key][field]:.0%}" if key in d else "?"
    return dict(
        communities=communities, node_community=membership, centrality=centrality,
        # usage suggestions that passed the first sanity check, for the presentation's link-prediction step
        suggestions=kept, holdout=hold,
        insights=[
            dict(key="intent_clustering",
                 zh=f"分群不是巧合：同群用法和該群主要意圖相同的比例平均 {pct(shuf, 'intent', 'real')}"
                    f"（換隨機種子 {pct(shuf, 'intent', 'real_low')}–{pct(shuf, 'intent', 'real_high')}），"
                    f"把連線隨機洗牌後只有 {pct(shuf, 'intent', 'shuffled_mean')}。上位情境也同樣高於隨機"
                    f"（{pct(shuf, 'topic', 'real')} 對 {pct(shuf, 'topic', 'shuffled_mean')}），所以意圖和情境都有影響。",
                 en=f"The groups are not chance: on average {pct(shuf, 'intent', 'real')} of "
                    f"usages share their group's main intent ({pct(shuf, 'intent', 'real_low')}–{pct(shuf, 'intent', 'real_high')} "
                    f"across seeds), against {pct(shuf, 'intent', 'shuffled_mean')} after shuffling the links. Broader "
                    f"situations are above chance too ({pct(shuf, 'topic', 'real')} vs {pct(shuf, 'topic', 'shuffled_mean')}), "
                    "so intent and situation both shape the groups.",
                 highlight=intent_ids),
            dict(key="bridges",
                 zh="吐槽和自嘲是橋樑：它們的中介中心性最高（"
                    + "、".join(f"{metrics[c]['betweenness']:.3f}" for c in bridge_ids) + "）"
                    + "，許多跨群的最短路徑經過它們。",
                 en="Roasting and self-mockery are the bridges: they have the highest betweenness, so many shortest "
                    "paths between groups pass through them.",
                 highlight=bridge_ids),
            dict(key="positive_gap",
                 zh=f"正向用途是缺口：安慰 {comfort}、感謝 {thanks}、祝賀 {congrats} 筆用法，遠少於吐槽 {roast}、自嘲 {mock} 筆；"
                    "之後收集新圖應優先補這類。",
                 en=f"Positive uses are a gap: comfort {comfort}, thanks {thanks} and congratulations {congrats} usages, "
                    f"against roasting {roast} and self-mockery {mock}. New memes should fill this first.",
                 highlight=["I002", "I004", "I018"]),
        ] + ([dict(key="new_usages",
                   zh=f"可以預測新用法：把一張圖已知的情境藏起來，從「用途相似的梗圖」推回來，前 10 名猜中 "
                      f"{hold['hit_rate']:.0%}（只猜熱門情境 {hold['popular_baseline']:.0%}、隨便猜 {hold['random_baseline']:.0%}）。"
                      f"例如「{sug['title']}」也適合「{sug['situation_name']}」（初步判斷合理，仍待審核後才加入）。",
                   en=f"New usages can be predicted: hide one known situation of a meme and recover it from memes "
                      f"used the same way; it is in the top 10 {hold['hit_rate']:.0%} of the time (popular situations "
                      f"{hold['popular_baseline']:.0%}, random {hold['random_baseline']:.0%}).",
                   highlight=[sug["meme"]])] if hold and sug else []),
    )


RULES = (
    ("C1", "情境、意圖及情緒互斥，梗圖、用法及概念也互斥。", "Situation, Intent and Emotion are disjoint, as are Meme, Usage and Concept."),
    ("R1", "BROADER 可遞移。", "BROADER is transitive."),
    ("R2", "用法適用於其直接情境的上位情境。", "A usage also applies to broader situations."),
    ("R3", "梗圖繼承各用法的適用情境及意圖。", "A meme inherits applicable situations and intents through its usages."),
    ("D1", "以條件定義類別，例如挫折類情境、挫折梗圖，以及依對象判定針對自己或他人的用法。", "Defined classes by condition, such as setback situations, setback memes, and usages directed at self or others."),
)


@lru_cache(maxsize=4)
def ontology(root: Path, folder: Path) -> dict:
    schema = Graph().parse(root / "ontology/memegraph.ttl")
    asserted = Graph().parse(root / "ontology/memegraph_kb.ttl")
    inferred = Graph().parse(root / "results/owl/inferred.ttl")
    graph = schema + asserted
    result = read_json(root / "results/owl/reasoning.json")

    def identifier(term):
        if term is None:
            return None
        if str(term).startswith(str(MG)):
            return str(term)[len(str(MG)):]
        return graph.namespace_manager.normalizeUri(term)

    def label(term, lang):
        fallback = identifier(term)
        if lang == "en" and fallback:
            fallback = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", fallback)
        return next((str(v) for v in graph.objects(term, RDFS.label) if v.language == lang), fallback)

    def definition(node, equivalent):
        if not equivalent:
            return next((str(v) for v in graph.objects(node, RDFS.comment)), "")
        prop = graph.value(equivalent, OWL.onProperty)
        if value := graph.value(equivalent, OWL.hasValue):
            return f"{identifier(prop)} = {identifier(value) if isinstance(value, URIRef) else value}"
        if target := graph.value(equivalent, OWL.someValuesFrom):
            return f"∃ {identifier(prop)}.{identifier(target)}"
        return ""

    def local_terms(kind):
        return sorted({node for node in graph.subjects(RDF.type, kind)
                       if isinstance(node, URIRef) and str(node).startswith(str(MG))})

    classes = []
    for node in local_terms(OWL.Class):
        equivalence = graph.value(node, OWL.equivalentClass)
        classes.append(dict(id=identifier(node), label=label(node, "zh"), label_en=label(node, "en"),
                            parent=identifier(graph.value(node, RDFS.subClassOf)), defined=equivalence is not None,
                            definition_text=definition(node, equivalence)))

    def property_view(node):
        return dict(id=identifier(node), domain=identifier(graph.value(node, RDFS.domain)),
                    range=identifier(graph.value(node, RDFS.range)))

    properties = []
    for node in local_terms(OWL.ObjectProperty):
        chain = graph.value(node, OWL.propertyChainAxiom)
        inverse = graph.value(node, OWL.inverseOf) or graph.value(predicate=OWL.inverseOf, object=node)
        properties.append(dict(
            **property_view(node),
            characteristics=sorted(str(kind).split("#")[-1] for kind in graph.objects(node, RDF.type)
                                   if kind != OWL.ObjectProperty),
            inverse=identifier(inverse),
            chain=[identifier(part) for part in Collection(graph, chain)] if chain else [],
        ))

    ds = Dataset.load(folder)
    by_id = {c.id: c for c in ds.concepts}
    by_meme = {m.id: m.title for m in ds.memes}
    # Every inferred step below is needed: 考試表現不佳 is three BROADER steps below 遭遇挫折, so R1 is
    # required (a property chain only climbs one step); R2 is not needed for this classification.
    facts = (
        ("M123", MG.hasUsage, "U123_1", None),
        ("U123_1", MG.inSituation, "S004", None),
        ("S004", MG.broader, "S003", None),
        ("S003", MG.broader, "S002", None),
        ("S002", MG.broader, "S001", None),
        ("S004", MG.broader, "S001", "R1"),
        ("S004", RDF.type, "SetbackSituation", "D1"),
        ("M123", MG.fitsSituation, "S004", "R3"),
        ("M123", RDF.type, "SetbackMeme", "D1"),
    )

    def node_label(node, lang):
        if node in by_id:
            c = by_id[node]
            return (c.name_en or c.name) if lang == "en" else c.name
        return by_meme.get(node) or label(MG[node], lang)

    steps = []
    for subject, predicate, obj, rule in facts:
        triple = (MG[subject], predicate, MG[obj])
        fact_graph = inferred if rule else asserted
        if triple not in fact_graph:
            raise ValueError(f"Ontology example fact missing: {subject} {identifier(predicate)} {obj}")
        steps.append(dict(subject=subject, predicate="type" if predicate == RDF.type else identifier(predicate),
                          object=obj, subject_label=node_label(subject, "zh"),
                          object_label=node_label(obj, "zh"), subject_label_en=node_label(subject, "en"),
                          object_label_en=node_label(obj, "en"),
                          kind="inferred" if rule else "asserted", rule=rule))
    return dict(
        classes=classes, object_properties=properties,
        data_properties=[property_view(node) for node in local_terms(OWL.DatatypeProperty)],
        alignment=csv_rows(root / "ontology/alignment.csv"),
        rules=[dict(id=rid, zh=zh, en=en) for rid, zh, en in RULES],
        reasoning=dict(asserted=result["asserted_triples"], inferred=result["inferred_triples"],
                       consistent=result["consistent"], violations=len(result["errors"]),
                       violation_details=result["errors"]),
        example_chain=dict(meme="M123", steps=steps),
    )
