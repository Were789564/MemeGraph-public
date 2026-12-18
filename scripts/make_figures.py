"""Report / slide figures: ontology diagram and end-to-end architecture (English labels for EMI slides).

    .venv/bin/python scripts/make_figures.py      # -> docs/figures/ontology.png, docs/figures/architecture.png
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures"
for f in font_manager.findSystemFonts():
    if "NotoSansCJK" in f:
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = ["Noto Sans CJK TC", "DejaVu Sans"]

INK, MUTED, LINE = "#1d1d1f", "#6b6b70", "#9ca3af"
COL = dict(meme="#fde2cf", usage="#e5e7eb", sit="#dbeafe", int="#fde68a", emo="#fbcfe8",
           concept="#f3f4f6", ext="#ffffff", defined="#ecfccb", step="#eef2ff", store="#e0f2fe",
           llm="#fef3c7", human="#fce7f3")


def box(ax, x, y, w, h, title, sub="", color="#fff", dashed=False, fs=12):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc=color, ec=INK if not dashed else MUTED, lw=1.4, ls="--" if dashed else "-"))
    if sub:
        ax.text(x, y + h * 0.17, title, ha="center", va="center", fontsize=fs, weight="bold", color=INK)
        ax.text(x, y - h * 0.2, sub, ha="center", va="center", fontsize=fs - 3.5, color=MUTED, linespacing=1.3)
    else:
        ax.text(x, y, title, ha="center", va="center", fontsize=fs, weight="bold", color=INK)


def arrow(ax, a, b, label="", dashed=False, color=INK, rad=0.0, fs=9.5, lw=1.4, style="-|>", off=(0, 0)):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=14, lw=lw, color=color,
                                 ls="--" if dashed else "-", connectionstyle=f"arc3,rad={rad}",
                                 shrinkA=2, shrinkB=2))
    if label:
        mx, my = (a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1]
        ax.text(mx, my, label, ha="center", va="center", fontsize=fs, color=color,
                bbox=dict(fc="white", ec="none", pad=1.2, alpha=0.9))


def ontology() -> None:
    fig, ax = plt.subplots(figsize=(16, 11))
    ax.set_xlim(0, 16); ax.set_ylim(0, 11); ax.axis("off")
    ax.text(0.3, 10.6, "MemeGraph ontology (OWL 2 RL)", fontsize=20, weight="bold", color=INK)
    ax.text(0.3, 10.2, "solid = asserted relation    dashed = inferred by the reasoner    ⊑ = subClassOf / is-a",
            fontsize=11, color=MUTED)

    # core classes
    box(ax, 2.4, 6.8, 3.0, 1.3, "Meme", "title, sourceUrl\n⊑ schema:ImageObject", COL["meme"])
    box(ax, 7.2, 6.8, 3.2, 1.5, "Usage  (n-ary node)", "description : langString\ntarget ∈ {self, other, event}\ntone", COL["usage"])
    box(ax, 12.6, 8.2, 2.6, 0.95, "Situation", "情境 · 56 concepts", COL["sit"])
    box(ax, 12.6, 6.8, 2.6, 0.95, "Intent", "意圖 · 21 concepts", COL["int"])
    box(ax, 12.6, 5.4, 2.6, 0.95, "Emotion", "情緒 · 15 concepts", COL["emo"])
    box(ax, 15.0, 6.8, 1.6, 1.1, "Concept", "⊑ skos:Concept", COL["concept"], fs=11)

    arrow(ax, (3.9, 6.95), (5.6, 6.95), "hasUsage  Meme → Usage")
    arrow(ax, (5.6, 6.6), (3.9, 6.6), "usageOf (inverse, functional)", color=MUTED, fs=8.5)
    arrow(ax, (8.8, 7.3), (11.3, 8.2), "inSituation", off=(0, 0.18))
    arrow(ax, (8.8, 6.8), (11.3, 6.8), "hasIntent")
    arrow(ax, (8.8, 6.3), (11.3, 5.4), "expressesEmotion", off=(0, -0.18))
    for y in (8.2, 6.8, 5.4):
        arrow(ax, (13.9, y), (14.2, 6.8 + (y - 6.8) * 0.25), style="-|>", color=MUTED, lw=1.1)
    ax.text(14.05, 7.75, "⊑", fontsize=13, color=MUTED)
    ax.text(13.6, 4.6, "disjoint: Situation ⊓ Intent ⊓ Emotion = ∅", fontsize=9.5, color=MUTED, ha="center")
    # broader self loop
    ax.add_patch(FancyArrowPatch((12.0, 8.68), (13.2, 8.68), arrowstyle="-|>", mutation_scale=14, lw=1.4,
                                 color=INK, connectionstyle="arc3,rad=-1.1"))
    ax.text(12.6, 9.42, "broader  (transitive, ⊑ skos:broaderTransitive)", ha="center", fontsize=9.5)

    # inferred properties
    arrow(ax, (7.6, 7.55), (11.3, 8.45), "inBroaderSituation = inSituation ∘ broader", dashed=True,
          color="#2563eb", rad=-0.3, off=(-0.9, 0.75), fs=9)
    arrow(ax, (2.0, 7.45), (11.5, 8.68), "fitsSituation = hasUsage ∘ relevantSituation", dashed=True,
          color="#2563eb", rad=-0.28, off=(-1.2, 1.45), fs=9)
    arrow(ax, (2.4, 6.15), (11.4, 6.5), "servesIntent = hasUsage ∘ hasIntent", dashed=True,
          color="#2563eb", rad=0.38, off=(0, -1.35), fs=9)

    # defined classes
    ax.text(0.3, 3.55, "Defined classes (membership inferred)", fontsize=13, weight="bold", color=INK)
    defs = [
        ("SelfDirectedUsage ≡ target ∋ \"self\"", "OtherDirectedUsage ≡ target ∋ \"other\"  (disjoint)"),
        ("ComfortUsage ≡ ∃hasIntent.{安慰}", "SelfMockeryUsage ≡ ∃hasIntent.{自嘲}"),
        ("RoastUsage ≡ ∃hasIntent.{吐槽}", "SetbackSituation ≡ ∃broader.{遭遇挫折}"),
        ("ComfortMeme ≡ ∃hasUsage.ComfortUsage", "SelfMockeryMeme ≡ ∃hasUsage.SelfMockeryUsage"),
        ("SetbackMeme ≡ ∃fitsSituation.SetbackSituation", ""),
    ]
    for i, (a, b) in enumerate(defs):
        y = 3.05 - i * 0.52
        for x, t in ((0.4, a), (5.3, b)):
            if t:
                ax.add_patch(FancyBboxPatch((x, y - 0.2), 4.7, 0.4, boxstyle="round,pad=0.02,rounding_size=0.08",
                                            fc=COL["defined"], ec="#65a30d", lw=1))
                ax.text(x + 0.12, y, t, va="center", fontsize=10, color=INK)

    # alignment / rules panel
    ax.text(10.6, 3.55, "Reuse & rules", fontsize=13, weight="bold", color=INK)
    lines = ["SKOS: Concept, broaderTransitive, prefLabel / altLabel / definition",
             "schema.org: ImageObject, name, url",
             "Wikidata: internet meme (Q2927074), reaction image (Q96754318),",
             "   emotion (Q9415), speech act (Q25481968), 8 emotion concepts",
             "W3C n-ary relation pattern for Usage",
             "C1 disjoint facets · R1 transitive broader",
             "R2 / R3 property chains · D1 defined classes"]
    for i, t in enumerate(lines):
        ax.text(10.6, 3.05 - i * 0.42, t, fontsize=10, color=INK if not t.startswith("   ") else INK)
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "ontology.png", dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def architecture() -> None:
    stats = json.loads((ROOT / "results" / "stats" / "kg_stats.json").read_text(encoding="utf-8"))
    fig, ax = plt.subplots(figsize=(17, 8.6))
    ax.set_xlim(0, 17); ax.set_ylim(0, 8.6); ax.axis("off")
    ax.text(0.3, 8.2, "MemeGraph architecture", fontsize=20, weight="bold", color=INK)
    ax.text(0.3, 7.8, "yellow = LLM step    pink = human step    blue = storage / query", fontsize=11, color=MUTED)

    # row 1: construction
    ax.text(0.3, 7.15, "① Ontology-guided KG construction", fontsize=13, weight="bold")
    xs = [1.5, 4.3, 7.1, 9.9, 12.7, 15.5]
    items = [("Meme sources", "memes.tw · TWmeme\n台灣迷因圖鑑 · 178 images", COL["step"]),
             ("Curation", "keep 109 / drop 69\nreasons logged", COL["human"]),
             ("LLM extraction", "vision LLM reads each image\nprompt = ontology + vocabulary\n(Claude / Codex)", COL["llm"]),
             ("Concept mapping", "entity resolution:\naliases, merges, new concepts\n+ BROADER relations", COL["llm"]),
             ("Human review", "usages 124/126 accepted\nrelations 33/36 approved", COL["human"]),
             ("Knowledge graph", "325 nodes · 518 edges\nJSON/CSV → Neo4j AuraDB\nOWL/RDF + owlrl reasoner", COL["store"])]
    for x, (t, s, c) in zip(xs, items):
        box(ax, x, 6.15, 2.45, 1.45, t, s, c, fs=11.5)
    for a, b in zip(xs, xs[1:]):
        arrow(ax, (a + 1.25, 6.15), (b - 1.25, 6.15))

    # row 2: GraphRAG
    ax.text(0.3, 4.6, "② GraphRAG retrieval (web demo / API)", fontsize=13, weight="bold")
    def sbox(x, y, w, h, t, sub, c):
        box(ax, x, y, w, h, t, sub, c, fs=11.5)
    sbox(1.5, 3.55, 2.45, 1.6, "User situation", "「朋友考砸了，想安慰他」", COL["step"])
    sbox(4.4, 3.55, 2.55, 1.6, "LLM query parsing", "→ situation / intent /\nemotion / target\n(OpenRouter, e5 fallback)", COL["llm"])
    sbox(8.0, 4.15, 3.3, 1.0, "Graph retrieval", "usage match + BROADER multi-hop\n≤2 hops ×0.8 · target mismatch ×0.7", COL["store"])
    sbox(8.0, 2.95, 3.3, 1.0, "Semantic retrieval", "multilingual-e5 over usage descriptions", COL["step"])
    sbox(11.6, 3.55, 2.45, 1.6, "Ranking", "0.5 · semantic + 0.5 · graph\nbest usage per meme", COL["step"])
    sbox(14.9, 3.55, 2.6, 1.6, "Explained answer", "memes + knowledge paths\n+ LLM explanation", COL["llm"])
    arrow(ax, (2.75, 3.55), (3.1, 3.55))
    arrow(ax, (5.7, 3.8), (6.33, 4.15))
    arrow(ax, (5.7, 3.3), (6.33, 2.95))
    arrow(ax, (9.67, 4.15), (10.35, 3.8))
    arrow(ax, (9.67, 2.95), (10.35, 3.3))
    arrow(ax, (12.85, 3.55), (13.58, 3.55))
    arrow(ax, (15.5, 5.42), (8.6, 4.67), "graph queried at search time", dashed=True, color="#2563eb", rad=0.08,
          off=(0, 0.28), fs=9.5)

    # row 3: analysis
    ax.text(0.3, 2.1, "③ Knowledge discovery & evaluation", fontsize=13, weight="bold")
    an = [(2.9, "Graph ML", "degree / betweenness centrality\nLouvain communities"),
          (7.1, "OWL reasoning + SPARQL", "consistency check\ninferred classes & chains"),
          (11.3, "Cypher examples", "hierarchy & n-ary queries\non AuraDB"),
          (15.0, "RAG vs GraphRAG", "5 questions side by side")]
    for x, t, s in an:
        box(ax, x, 1.15, 3.4 if x != 15.0 else 3.0, 1.3, t, s, "#f8fafc", fs=11.5)
    ax.text(16.9, 0.1, f"{stats.get('generated_at', '')}", fontsize=7, color=MUTED, ha="right")
    fig.savefig(OUT / "architecture.png", dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    ontology()
    architecture()
    print("docs/figures/ontology.png, docs/figures/architecture.png")
