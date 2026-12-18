"""Checks for the KG analysis scripts against the reviewed toy dataset."""
import csv
import json

from PIL import Image

from memegraph.dataio import DATA, Dataset
from scripts.graph_ml import run
from scripts.kg_stats import collect_stats, source_stats

TOY = DATA / "fixtures/toy"


def test_approved_kg_counts():
    stats = collect_stats(Dataset.load(TOY).approved())

    assert stats["nodes"] == {"Meme": 7, "Usage": 8, "Situation": 6, "Intent": 3, "Emotion": 2}
    assert stats["edges"] == {
        "HAS_USAGE": 8, "IN_SITUATION": 7, "HAS_INTENT": 7, "EXPRESSES_EMOTION": 2, "BROADER": 5,
    }
    assert stats["node_total"] == 26
    assert stats["triple_total"] == 29
    assert stats["usage_count_distribution"] == {0: 1, 1: 4, 2: 2}
    assert stats["broader"] == {"edges": 5, "concepts": 6, "longest_chain_edges": 3}
    assert stats["shared_concepts"]["Situation"]["ratio"] == 2 / 6
    assert source_stats(TOY) == {"curation": None, "review": None, "extraction_models": None}


def test_graph_ml_outputs(tmp_path):
    graph, groups = run(TOY, tmp_path)
    assert (graph.number_of_nodes(), graph.number_of_edges()) == (26, 29)
    assert "U005_1" not in graph
    assert not graph.has_edge("S004", "S001")

    data = json.loads((tmp_path / "communities.json").read_text(encoding="utf-8"))
    assert data["seed"] == 42
    assert data["community_count"] == len(groups)
    assert data["communities"] == groups
    assert sorted(node for group in groups for node in group["member_ids"]) == sorted(graph)
    assert sum(group["meme_count"] for group in groups) == 7
    assert any(group["top_situations"] and group["top_intents"] for group in groups)

    with (tmp_path / "centrality.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for metric in ("degree", "betweenness"):
        subset = [row for row in rows if row["metric"] == metric]
        assert [int(row["rank"]) for row in subset] == list(range(1, 11))
        assert all(row["name"] and row["type"] in {"Situation", "Intent", "Emotion"} for row in subset)
        ranks = [(-float(row["value"]), row["id"]) for row in subset]
        assert ranks == sorted(ranks)

    assert "圖中 ID" in (tmp_path / "communities.md").read_text(encoding="utf-8")
    assert "29 條邊" in (tmp_path / "summary.md").read_text(encoding="utf-8")
    with Image.open(tmp_path / "communities.png") as image:
        assert image.format == "PNG"
        image.verify()


def test_graph_insights_on_toy(tmp_path):
    from scripts.graph_insights import run as insights
    result = insights(TOY, tmp_path, runs=5)
    shuf = result["shuffle_test"]
    for facet in ("intent", "situation", "topic"):
        assert 0 <= shuf[facet]["real"] <= 1
        assert shuf[facet]["shuffled_low"] <= shuf[facet]["shuffled_high"]
        assert shuf[facet]["real_low"] <= shuf[facet]["real"] <= shuf[facet]["real_high"]
    hold = result["holdout"]
    assert hold["trials"] > 0
    assert 0 <= hold["random_baseline"] <= 1 and 0 <= hold["hit_rate"] <= hold["near_hit_rate"] <= 1
    assert "洗牌" in (tmp_path / "insights.md").read_text(encoding="utf-8")
