"""Report statistics for the approved knowledge graph and its source records."""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memegraph.dataio import DATA, Dataset, read_json, write_json
from memegraph.schema import FACET_TO_TYPE

FACET_EDGES = {
    "situation": "IN_SITUATION",
    "intent": "HAS_INTENT",
    "emotion": "EXPRESSES_EMOTION",
}
NODE_TYPES = ("Meme", "Usage", *FACET_TO_TYPE.values())
EDGE_TYPES = ("HAS_USAGE", *FACET_EDGES.values(), "BROADER")


def graph_records(dataset):
    """Use the Neo4j import's node scope, including unused vocabulary."""
    nodes = {
        **{m.id: {"type": "Meme", "name": m.title or m.id} for m in dataset.memes},
        **{u.id: {"type": "Usage", "name": u.description} for u in dataset.usages},
        **{c.id: {"type": c.type, "name": c.name} for c in dataset.concepts},
    }
    edges = {(r.source_id, r.relation, r.target_id) for r in dataset.relations}
    for usage in dataset.usages:
        edges.add((usage.meme_id, "HAS_USAGE", usage.id))
        edges.update(
            (usage.id, relation, concept_id)
            for facet, relation in FACET_EDGES.items()
            for concept_id in usage.concepts(facet)
        )
    dangling = {node for source, _, target in edges for node in (source, target)} - nodes.keys()
    if dangling:
        raise ValueError(f"Unknown KG endpoints: {', '.join(sorted(dangling))}")
    return dict(sorted(nodes.items())), sorted(edges)


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def source_stats(folder):
    curation = folder / "curation.csv"
    scope = folder.parent
    review = scope / "review/usages_review.csv"
    raw_dir = scope / "extractions/raw"
    result = {"curation": None, "review": None, "extraction_models": None}
    if curation.is_file():
        rows = csv_rows(curation)
        decisions = Counter(r["decision"].strip().lower() for r in rows)
        reasons = Counter(
            r["reason"].strip() or "（未填）"
            for r in rows if r["decision"].strip().lower() == "drop"
        )
        result["curation"] = {"keep": decisions["keep"], "drop": decisions["drop"],
                              "drop_reasons": dict(sorted(reasons.items()))}
    if review.is_file():
        decisions = Counter(r["decision"].strip().lower() for r in csv_rows(review))
        decided = sum(decisions[d] for d in ("accept", "edit", "reject"))
        result["review"] = {
            "decided": decided,
            "other_or_blank": sum(decisions.values()) - decided,
            "decisions": {
                d: {"count": decisions[d], "ratio": decisions[d] / decided if decided else 0}
                for d in ("accept", "edit", "reject")
            },
        }
    if raw_dir.is_dir():
        models = Counter(
            read_json(path).get("model") or "（未填）" for path in sorted(raw_dir.glob("*.json"))
        )
        result["extraction_models"] = dict(sorted(models.items()))
    return result


def collect_stats(dataset):
    nodes, edges = graph_records(dataset)
    node_counts = Counter(node["type"] for node in nodes.values())
    edge_counts = Counter(relation for _, relation, _ in edges)
    usage_per_meme = dict.fromkeys((m.id for m in dataset.memes), 0)
    usage_counts = Counter()
    memes_by_concept = defaultdict(set)
    for usage in dataset.usages:
        usage_per_meme[usage.meme_id] += 1
        for facet in FACET_EDGES:
            for cid in usage.concepts(facet):
                usage_counts[cid] += 1
                memes_by_concept[cid].add(usage.meme_id)

    concepts = [
        {"id": c.id, "name": c.name, "type": c.type, "usage_count": usage_counts[c.id],
         "meme_count": len(memes_by_concept[c.id])}
        for c in sorted(dataset.concepts, key=lambda c: c.id)
    ]
    shared = {}
    for kind in FACET_TO_TYPE.values():
        total = node_counts[kind]
        used = sum(row["type"] == kind and row["meme_count"] > 0 for row in concepts)
        common = sum(row["type"] == kind and row["meme_count"] >= 2 for row in concepts)
        shared[kind] = {"shared": common, "total": total, "used": used,
                        "ratio": common / total if total else 0,
                        "ratio_among_used": common / used if used else 0}

    hierarchy = nx.DiGraph(
        (source, target) for source, relation, target in edges if relation == "BROADER"
    )
    if not nx.is_directed_acyclic_graph(hierarchy):
        raise ValueError("Approved BROADER relations form a cycle")
    targets = Counter(u.target for u in dataset.usages)
    return {
        "nodes": {kind: node_counts[kind] for kind in NODE_TYPES},
        "node_total": len(nodes),
        "edges": {kind: edge_counts[kind] for kind in EDGE_TYPES},
        "triple_total": len(edges),
        "usage_count_distribution": dict(sorted(Counter(usage_per_meme.values()).items())),
        "concept_usage": concepts,
        "shared_concepts": shared,
        "broader": {"edges": hierarchy.number_of_edges(), "concepts": hierarchy.number_of_nodes(),
                    "longest_chain_edges": nx.dag_longest_path_length(hierarchy)},
        "targets": {target: targets[target] for target in ("self", "other", "event", "")},
        "tones": dict(sorted(Counter(u.tone for u in dataset.usages).items())),
    }


def markdown_table(headers, rows):
    def cell(value):
        return str(value).replace("|", r"\|").replace("\n", "<br>") or "（空白）"

    return "\n".join(
        "| " + " | ".join(map(cell, row)) + " |"
        for row in (headers, ["---"] * len(headers), *rows)
    )


def render_markdown(stats):
    sections = ["# 知識圖譜統計",
                "圖譜僅使用通過審核的用法與 BROADER，節點範圍包含完整概念詞表。"]
    for title, key, header in (
        ("節點", "nodes", "類型"), ("邊", "edges", "關係"),
        ("每張梗圖用法數分布", "usage_count_distribution", "用法數"),
        ("被評論對象", "targets", "target"), ("語氣", "tones", "tone"),
    ):
        rows = list(stats[key].items())
        if key in ("nodes", "edges"):
            rows.append(("合計", stats["node_total" if key == "nodes" else "triple_total"]))
        sections.append(f"## {title}\n\n" + markdown_table((header, "數量"), rows))

    broader = stats["broader"]
    sections.extend([
        "## BROADER 階層\n\n" + markdown_table(("邊數", "階層涉及概念數", "最長鏈（邊數）"),
                                              [(broader["edges"], broader["concepts"], broader["longest_chain_edges"])]),
        "## 至少由兩張梗圖共用的概念\n\n" + markdown_table(
            ("類型", "共用概念", "詞表概念", "占詞表", "有直接用法的概念", "占有直接用法者"),
            [(kind, row["shared"], row["total"], f'{row["ratio"]:.1%}', row["used"],
              f'{row["ratio_among_used"]:.1%}') for kind, row in stats["shared_concepts"].items()],
        ),
        "## 各概念直接使用量\n\n" + markdown_table(
            ("ID", "名稱", "類型", "用法數", "梗圖數"),
            [(row["id"], row["name"], row["type"], row["usage_count"], row["meme_count"])
             for row in stats["concept_usage"]],
        ),
    ])
    curation = stats["curation"]
    if curation is not None:
        sections.append("## 資料篩選\n\n" + markdown_table(
            ("篩選決定", "梗圖數"), [(key, curation[key]) for key in ("keep", "drop")]
        ) + "\n\n" + markdown_table(("排除原因（依原始分類）", "數量"), list(curation["drop_reasons"].items())))
    review = stats["review"]
    if review is not None:
        sections.append(f'## 用法審核\n\n已決定 {review["decided"]} 筆，未填或其他 {review["other_or_blank"]} 筆。\n\n'
                        + markdown_table(("決定", "數量", "占已決定比例"), [
                            (name, review["decisions"][key]["count"], f'{review["decisions"][key]["ratio"]:.1%}')
                            for key, name in (("accept", "接受"), ("edit", "修改"), ("reject", "拒絕"))
                        ]))
    if stats["extraction_models"] is not None:
        sections.append("## 原始抽取模型\n\n" + markdown_table(
            ("模型", "梗圖數"), list(stats["extraction_models"].items())
        ))
    return "\n\n".join(sections) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--out", type=Path, default=ROOT / "results/stats")
    args = parser.parse_args()
    stats = collect_stats(Dataset.load(args.data).approved())
    stats.update(source_stats(args.data.resolve()))
    write_json(args.out / "kg_stats.json", stats)
    (args.out / "kg_stats.md").write_text(render_markdown(stats), encoding="utf-8")
    print(f'KG: {stats["node_total"]} nodes, {stats["triple_total"]} triples → {args.out}')


if __name__ == "__main__":
    main()
