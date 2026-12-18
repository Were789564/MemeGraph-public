"""Compute concept centrality and Louvain communities for the approved KG."""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter, defaultdict
from colorsys import hls_to_rgb
from pathlib import Path

import networkx as nx
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.kg_stats import FACET_EDGES, graph_records, markdown_table
from memegraph.dataio import DATA, Dataset, write_json
from memegraph.schema import FACET_TO_TYPE

SEED = 42
TOP_LIMIT = 10
CONCEPT_TYPES = frozenset(FACET_TO_TYPE.values())
COMMUNITY_COLORS = (
    "#3569a9", "#d37239", "#348254", "#864b91", "#ba415a", "#008586",
    "#8e6825", "#6569bc", "#9b4e33", "#5c803b", "#ad4892", "#426178", "#766628",
)


def build_graph(dataset):
    nodes, triples = graph_records(dataset)
    graph = nx.Graph()
    graph.add_nodes_from(nodes.items())
    graph.add_edges_from((source, target) for source, _, target in triples)
    return graph


def centrality_rows(graph):
    concepts = [node for node, attrs in graph.nodes(data=True) if attrs["type"] in CONCEPT_TYPES]
    for metric, scores in (
        ("degree", nx.degree_centrality(graph)),
        ("betweenness", nx.betweenness_centrality(graph)),
    ):
        ranked = sorted(concepts, key=lambda node: (-scores[node], node))[:TOP_LIMIT]
        for rank, node in enumerate(ranked, start=1):
            yield {"metric": metric, "rank": rank, "id": node, **graph.nodes[node],
                   "value": scores[node]}


def detect_communities(graph):
    if graph.number_of_edges():
        groups = nx.community.louvain_communities(graph, seed=SEED)
    else:
        groups = [{node} for node in graph]
    return sorted((sorted(group) for group in groups), key=lambda group: (-len(group), group))


def describe_communities(graph, groups):
    for index, members in enumerate(groups, start=1):
        concepts = []
        memes = []
        facet_ranks = defaultdict(list)
        for node in members:
            attrs = graph.nodes[node]
            if attrs["type"] == "Meme":
                memes.append(node)
            if attrs["type"] in CONCEPT_TYPES:
                uses = sum(graph.nodes[neighbor]["type"] == "Usage" for neighbor in graph[node])
                row = {"id": node, **attrs, "usage_count": uses}
                concepts.append(row)
                if uses:
                    facet_ranks[attrs["type"]].append(row)
        yield {
            "id": index, "node_count": len(members), "member_ids": members,
            "concepts": concepts, "meme_count": len(memes), "meme_ids": memes,
            "top_situations": sorted(facet_ranks["Situation"],
                                     key=lambda row: (-row["usage_count"], row["id"]))[:3],
            "top_intents": sorted(facet_ranks["Intent"],
                                  key=lambda row: (-row["usage_count"], row["id"]))[:3],
        }


def community_markdown(groups):
    def ranked(rows):
        return "、".join(f'{row["name"]}（{row["usage_count"]}）' for row in rows) or "—"

    overview = markdown_table(
        ("社群", "節點數", "梗圖數", "主要 Situation（用法數）", "主要 Intent（用法數）", "概念成員"),
        [(g["id"], g["node_count"], g["meme_count"], ranked(g["top_situations"]),
          ranked(g["top_intents"]), "、".join(c["name"] for c in g["concepts"]) or "—") for g in groups],
    )
    key = markdown_table(
        ("圖中 ID", "概念名稱", "類型", "社群"),
        [(c["id"], c["name"], c["type"], g["id"]) for g in groups for c in g["concepts"]],
    )
    return ("# Louvain 社群\n\n"
            "以固定種子 42 分析完整無向圖。梗圖數以社群內的 Meme 節點計算。"
            "主要概念依直接連結的已核准用法數排序，用法可能位於不同社群。\n\n"
            f"{overview}\n\n"
            "## 網路圖標籤對照\n\n"
            "圖中方塊為梗圖，圓點為概念，小點為用法。概念一律以 ID 標記。\n\n"
            f"{key}\n")


def draw_communities(graph, groups, path):
    isolates = sorted(nx.isolates(graph))
    columns = 20
    isolate_rows = (len(isolates) + columns - 1) // columns
    isolate_height = 45 + 25 * isolate_rows if isolates else 0
    scale = max(1.0, (graph.number_of_nodes() / 110) ** 0.5)
    width, height = round(1650 * scale), round(1200 * scale) + isolate_height
    canvas = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(canvas)
    try:
        label_font = ImageFont.load_default(size=14)
        title_font = ImageFont.load_default(size=30)
    except TypeError:  # Pillow 10.0 does not accept a size for its built-in font.
        label_font = title_font = ImageFont.load_default()
    draw.text((48, 28), "Knowledge graph | Louvain communities", fill="#23354b", font=title_font)
    draw.text((48, 70), f"{len(groups)} communities  /  {graph.number_of_nodes()} nodes  /  "
                        f"{graph.number_of_edges()} edges", fill="#405269", font=label_font)
    colors = COMMUNITY_COLORS if len(groups) <= len(COMMUNITY_COLORS) else [
        tuple(round(channel * 255) for channel in hls_to_rgb(index / len(groups), 0.46, 0.52))
        for index in range(len(groups))
    ]
    palette = {node: colors[index] for index, group in enumerate(groups) for node in group}
    # Lay out connected nodes separately so isolated vocabulary does not compress the KG.
    isolate_set = set(isolates)
    connected = graph.subgraph([node for node in graph if node not in isolate_set])
    points = {}
    if connected:
        layout = nx.spring_layout(connected, seed=SEED, iterations=200)
        xs, ys = zip(*layout.values())
        plot_bottom = height - isolate_height - 110
        for node, (x, y) in layout.items():
            points[node] = (
                110 + (x - min(xs)) / (max(xs) - min(xs) or 1) * (width - 220),
                138 + (y - min(ys)) / (max(ys) - min(ys) or 1) * (plot_bottom - 138),
            )
    if isolates:
        start_y = height - 100 - 25 * isolate_rows
        draw.text((48, start_y - 30), "Isolated nodes", fill="#405269", font=label_font)
        for index, node in enumerate(isolates):
            row, col = divmod(index, columns)
            points[node] = (60 + col * 78, start_y + row * 25)

    for source, target in graph.edges():
        color = "#c4cfda" if palette[source] == palette[target] else "#e0e6ec"
        draw.line((points[source], points[target]), fill=color, width=2)
    occupied = []
    for node, (x, y) in points.items():
        kind = graph.nodes[node]["type"]
        radius = {"Meme": 7, "Usage": 3}.get(kind, 6)
        bounds = (x - radius, y - radius, x + radius, y + radius)
        occupied.append(bounds)
        shape = draw.rectangle if kind == "Meme" else draw.ellipse
        shape(bounds, fill=palette[node])
    for node, (x, y) in points.items():
        if graph.nodes[node]["type"] not in CONCEPT_TYPES:
            continue
        label_width = draw.textlength(node, font=label_font)
        positions = [(x + 9, y - 8), (x - label_width - 10, y - 8),
                     (x - label_width / 2, y + 9), (x - label_width / 2, y - 24),
                     (x + 9, y + 6), (x - label_width - 10, y - 22)]
        for position in positions:
            left, top, right, bottom = draw.textbbox(position, node, font=label_font, stroke_width=2)
            if not any(left < r and right > l and top < b and bottom > t for l, t, r, b in occupied):
                break
        occupied.append((left, top, right, bottom))
        draw.text(position, node, fill="#23354b", font=label_font,
                  stroke_width=2, stroke_fill="white")

    draw.text((48, height - 45), "Square: meme   /   Large circle: concept   /   Small dot: usage",
              fill="#405269", font=label_font)
    canvas.save(path)


def summary_markdown(graph, rows, groups):
    lines = ["# Graph ML 結果摘要", "",
             f"- 無向圖共有 {graph.number_of_nodes()} 個節點、{graph.number_of_edges()} 條邊。"]
    for key, name in (("degree", "度數中心性"), ("betweenness", "中介中心性")):
        leaders = [row for row in rows if row["metric"] == key][:3]
        if leaders:
            listing = "、".join(f'{r["name"]}（{r["id"]}，{r["value"]:.4f}）' for r in leaders)
            lines.append(f"- {name}最高的前 {len(leaders)} 個概念為{listing}。")
    if groups:
        largest = groups[0]
        singles = sum(group["node_count"] == 1 for group in groups)
        lines.append(f'- Louvain 共分出 {len(groups)} 個社群，其中 {singles} 個是單節點社群。'
                     f'最大社群有 {largest["node_count"]} 個節點，包含 {largest["meme_count"]} 張梗圖'
                     f'與 {len(largest["concepts"])} 個概念。')
        if largest["top_situations"] and largest["top_intents"]:
            situation = largest["top_situations"][0]
            intent = largest["top_intents"][0]
            lines.append(f'- 最大社群的 Situation「{situation["name"]}」直接連到 '
                         f'{situation["usage_count"]} 筆用法，Intent「{intent["name"]}」直接連到 '
                         f'{intent["usage_count"]} 筆用法，分別是該社群同類概念中用法最多者。')
    return "\n".join(lines) + "\n"


def run(folder, out):
    graph = build_graph(Dataset.load(folder).approved())
    rows = list(centrality_rows(graph))
    groups = list(describe_communities(graph, detect_communities(graph)))
    write_json(out / "communities.json", {"seed": SEED, "community_count": len(groups),
                                         "communities": groups})
    with (out / "centrality.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=("metric", "rank", "id", "name", "type", "value"),
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (out / "communities.md").write_text(community_markdown(groups), encoding="utf-8")
    (out / "summary.md").write_text(summary_markdown(graph, rows, groups), encoding="utf-8")
    draw_communities(graph, [group["member_ids"] for group in groups], out / "communities.png")
    return graph, groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--out", type=Path, default=ROOT / "results/graph_ml")
    args = parser.parse_args()
    graph, groups = run(args.data, args.out)
    print(f"Graph ML: {graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges, "
          f"{len(groups)} communities → {args.out}")


if __name__ == "__main__":
    main()
