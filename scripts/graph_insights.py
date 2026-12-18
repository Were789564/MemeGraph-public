"""Two follow-up analyses for the graph ML part, written for a non-specialist audience.

1. Shuffle test: do the Louvain communities really group usages by intent, or would any graph of
   this shape do that? We shuffle which usage has which intent (each intent keeps its number of
   usages), run Louvain again, and compare how often usages in one community share an intent.
   The same is done for situations and for broad topics (a situation's top broader concept).

2. Suggesting new usages: two memes used with similar intents and emotions are probably usable in
   each other's situations ("people who used this also used ..."). We check the idea by hiding one
   known situation of a meme and seeing whether it comes back among the top 10 suggestions.

    python scripts/graph_insights.py [--runs 100]
Outputs results/graph_ml/insights.json and insights.md.
"""
from __future__ import annotations

import argparse
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memegraph.dataio import DATA, Dataset, write_json  # noqa: E402
from scripts.graph_ml import SEED, build_graph  # noqa: E402

TOP_N = 10
REAL_SEEDS = 30

# First-pass sanity notes on the top suggestions, judged from title and known usages only (images not
# re-checked). They are not added to the KG; a team member confirms them in the normal review step.
REVIEW = {
    ("M115", "表現良好"): ("keep", "誇人可愛，也能用來誇對方表現好"),
    ("M137", "遇到離譜言行"): ("keep", "老闆的離譜要求正是這張圖的笑點"),
    ("M053", "遇到離譜言行"): ("keep", "對離譜表現直接吐槽"),
    ("M092", "遇到離譜言行"): ("keep", "對出乎意料的離譜事反諷"),
    ("M057", "得知意外消息"): ("keep", "察覺到意外的事"),
    ("M096", "得知意外消息"): ("keep", "聽到意外的話時回「你在說什麼」"),
    ("M077", "遇到離譜言行"): ("unsure", "只適合被亂叫稱呼這種特定離譜"),
    ("M136", "遇到離譜言行"): ("unsure", "語氣是反向鼓勵，未必是吐槽"),
    ("M120", "犯錯"): ("unsure", "要看對方是否在冷戰，不是一般犯錯"),
    ("M048", "得知意外消息"): ("unsure", "更像「遇到離譜要求」"),
    ("M023", "遇到離譜言行"): ("reject", "講的是股票大跌，不是別人的言行"),
    ("M157", "要去上班"): ("reject", "只因為都帶無奈，內容無關"),
}
VERDICT = {"keep": "合理", "unsure": "存疑", "reject": "退回"}


# ----------------------------------------------------------------------------- shuffle test
def topic_of(ds: Dataset) -> dict[str, str]:
    """Situation -> its topmost broader situation, ignoring the over-broad root (not expandable)."""
    concepts = {c.id: c for c in ds.concepts}
    up = defaultdict(list)
    for r in ds.relations:
        up[r.source_id].append(r.target_id)
    for v in up.values():
        v.sort()

    def top(cid, seen=()):
        parents = [p for p in up.get(cid, []) if concepts[p].expandable and p not in seen]
        return top(parents[0], seen + (cid,)) if parents else cid

    return {c.id: top(c.id) for c in ds.concepts if c.type == "Situation"}


def usage_labels(graph: nx.Graph, facet_type: str) -> dict[str, list[str]]:
    return {n: sorted(m for m in graph[n] if graph.nodes[m]["type"] == facet_type)
            for n, a in graph.nodes(data=True) if a["type"] == "Usage"}


def purity(groups, labels: dict[str, list[str]], relabel=None) -> float:
    """Share of usages whose label equals the most common label of their community."""
    same = total = 0
    for group in groups:
        counts = Counter()
        n = 0
        for node in group:
            for lab in labels.get(node, [])[:1]:          # one label per usage (first, sorted)
                counts[relabel.get(lab, lab) if relabel else lab] += 1
                n += 1
        if n:
            same += counts.most_common(1)[0][1]
            total += n
    return same / total if total else 0.0


def shuffled(graph: nx.Graph, facet_type: str, rng: random.Random) -> nx.Graph:
    """Same graph, but the usage→facet edges are re-dealt at random (degrees kept on both sides)."""
    g = graph.copy()
    edges = [(u, c) for u, c in g.edges() if {g.nodes[u]["type"], g.nodes[c]["type"]} == {"Usage", facet_type}]
    edges = [(u, c) if g.nodes[u]["type"] == "Usage" else (c, u) for u, c in edges]
    g.remove_edges_from(edges)
    users = [u for u, _ in edges]
    targets = [c for _, c in edges]
    rng.shuffle(targets)
    g.add_edges_from(zip(users, targets))
    return g


def shuffle_test(ds: Dataset, runs: int = 100) -> dict:
    graph = build_graph(ds)
    topics = topic_of(ds)
    groups = nx.community.louvain_communities(graph, seed=SEED)
    # Louvain depends on its random seed, so the real graph is also grouped with many seeds
    real_runs = [nx.community.louvain_communities(graph, seed=r) for r in range(REAL_SEEDS)]
    facets = {"intent": ("Intent", None), "situation": ("Situation", None), "topic": ("Situation", topics)}
    out = {}
    for name, (ftype, relabel) in facets.items():
        labels = usage_labels(graph, ftype)
        reals = sorted(purity(g, labels, relabel) for g in real_runs)
        real = sum(reals) / len(reals)
        rng = random.Random(SEED)
        sims = []
        for r in range(runs):
            g = shuffled(graph, ftype, rng)
            sims.append(purity(nx.community.louvain_communities(g, seed=r), usage_labels(g, ftype), relabel))
        sims.sort()
        mean = sum(sims) / len(sims)
        out[name] = dict(real=real, real_low=reals[0], real_high=reals[-1],
                         real_seed42=purity(groups, labels, relabel), shuffled_mean=mean, shuffled_low=sims[int(0.025 * runs)],
                         shuffled_high=sims[min(runs - 1, int(0.975 * runs))],
                         times_random=real / mean if mean else None,
                         share_of_shuffles_at_least_real=sum(s >= real for s in sims) / runs)
    out["runs"] = runs
    out["real_seeds"] = REAL_SEEDS
    out["communities"] = len(groups)
    out["communities_range"] = [min(map(len, real_runs)), max(map(len, real_runs))]
    sizes = Counter(topics.values())
    out["topic_groups"] = dict(situations=len(topics), groups=len(sizes), single=sum(v == 1 for v in sizes.values()))
    return out


# ----------------------------------------------------------------------------- usage suggestions
def meme_profiles(ds: Dataset):
    """Per meme: intents+emotions it is used with (its 'role'), and the situations it is used in."""
    role, sits = defaultdict(set), defaultdict(set)
    for u in ds.usages:
        role[u.meme_id] |= set(u.intent_ids) | set(u.emotion_ids)
        sits[u.meme_id] |= set(u.situation_ids)
    return role, sits


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def suggest(meme: str, role, sits, situations: list[str], hide: str | None = None):
    """Rank situations the meme is not (known to be) used in, by how similar the memes that use them are."""
    known = sits[meme] - {hide} if hide else sits[meme]
    score = Counter()
    why = defaultdict(list)
    for other, osits in sits.items():
        if other == meme:
            continue
        s = jaccard(role[meme], role[other])
        if s <= 0:
            continue
        for sid in osits:
            if sid not in known:
                score[sid] += s
                why[sid].append((s, other))
    ranked = sorted((sid for sid in situations if sid not in known), key=lambda x: (-score[x], x))
    return ranked, score, why


def holdout_test(ds: Dataset, k: int = TOP_N) -> dict:
    role, sits = meme_profiles(ds)
    # same candidate set as the suggestions shown to people: the over-broad root is never suggested
    situations = sorted(c.id for c in ds.concepts if c.type == "Situation" and c.expandable)
    root = {c.id for c in ds.concepts if c.type == "Situation" and not c.expandable}
    sits = {m: v - root for m, v in sits.items()}
    popularity = Counter(s for ss in sits.values() for s in ss)
    up = defaultdict(set)
    for r in ds.relations:
        up[r.source_id].add(r.target_id)
        up[r.target_id].add(r.source_id)            # neighbours in either direction
    trials = hits = near = pop_hits = 0
    expected_random = 0.0
    for meme in sorted(sits):
        for hidden in sorted(sits[meme]):
            if popularity[hidden] < 2:               # nobody else uses it: impossible to recover
                continue
            trials += 1
            ranked, _, _ = suggest(meme, role, sits, situations, hide=hidden)
            top = ranked[:k]
            hits += hidden in top
            near += hidden in top or bool(up[hidden] & set(top))
            known = sits[meme] - {hidden}
            cands = [s for s in situations if s not in known]
            pop_rank = sorted(cands, key=lambda x: (-(popularity[x] - (x == hidden)), x))[:k]
            pop_hits += hidden in pop_rank
            expected_random += min(1.0, k / len(cands))
    return dict(k=k, trials=trials, hit_rate=hits / trials, near_hit_rate=near / trials,
                popular_baseline=pop_hits / trials, random_baseline=expected_random / trials)


def top_suggestions(ds: Dataset, n: int = 12) -> list[dict]:
    role, sits = meme_profiles(ds)
    # the over-broad root (not expandable) is left out: "fits a setback" says too little to be useful
    situations = sorted(c.id for c in ds.concepts if c.type == "Situation" and c.expandable)
    names = {c.id: c.name for c in ds.concepts} | {m.id: m.title for m in ds.memes}
    rows = []
    for meme in sorted(sits):
        ranked, score, why = suggest(meme, role, sits, situations)
        if ranked and score[ranked[0]] > 0:
            sid = ranked[0]
            peers = [m for _, m in sorted(why[sid], reverse=True)[:2]]
            verdict, note = REVIEW.get((meme, names[sid]), ("unchecked", ""))
            rows.append(dict(meme=meme, title=names[meme], situation=sid, situation_name=names[sid],
                             review=verdict, review_note=note,
                             score=round(score[sid], 3), because=[dict(meme=p, title=names[p]) for p in peers],
                             shared_role=sorted(names[c] for c in role[meme] & set().union(*(role[p] for p in peers)))))
    rows.sort(key=lambda r: (-r["score"], r["meme"]))
    return rows[:n]


# ----------------------------------------------------------------------------- report
def pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def markdown(shuf: dict, hold: dict, sugg: list[dict]) -> str:
    tg = shuf["topic_groups"]
    lab = {"intent": "意圖相同", "situation": "情境完全相同", "topic": "上位情境相同"}
    lines = ["# 圖分析補充：洗牌對照與新用法建議", "",
             "## 1. 分群真的是依「想做什麼」嗎？（洗牌對照）", "",
             f"Louvain 把圖分成約 {shuf['communities']} 群（隨機種子不同時 {shuf['communities_range'][0]}–{shuf['communities_range'][1]} 群）。"
             "我們看每一群裡的用法，有多少比例和該群最多數的用法相同。真實的圖用 "
             f"{shuf['real_seeds']} 個種子分群，報平均與範圍；再把「哪筆用法連到哪個概念」隨機洗牌 {shuf['runs']} 次"
             "（每個概念被用的次數不變），重新分群比較。如果洗牌後也一樣高，就只是巧合，不算發現。", "",
             "| 看哪一種相同 | 真實的圖（平均，範圍） | 洗牌後平均 | 洗牌後 95% 範圍 | 是隨機的幾倍 |",
             "| --- | --- | ---: | --- | ---: |"]
    for k in ("intent", "situation", "topic"):
        s = shuf[k]
        lines.append(f"| {lab[k]} | {pct(s['real'])}（{pct(s['real_low'])}–{pct(s['real_high'])}） | {pct(s['shuffled_mean'])} | "
                     f"{pct(s['shuffled_low'])}–{pct(s['shuffled_high'])} | {s['times_random']:.1f} 倍 |")
    lines += ["", f"「上位情境」是把每個情境往上歸到最上層（不含根概念「遭遇挫折」）：{tg['situations']} 個情境歸成 "
              f"{tg['groups']} 組，其中 {tg['single']} 組只有一個情境，所以它比「情境完全相同」粗一點，但不是工作／感情／金錢這種大類。"
              "不同欄位的類別數不同，所以要看「是隨機的幾倍」，不要直接比百分比。"]
    lines += ["", "## 2. 預測梗圖的新用法（相似梗圖推薦）", "",
              "想法和「買了這個的人也買了那個」一樣：兩張梗圖如果常被用來表達相同的意圖和情緒，"
              "其中一張用過的情境，另一張多半也能用。", "",
              f"**驗證方式：**把某張圖的一個已知情境藏起來，看它會不會出現在系統建議的前 {hold['k']} 名。"
              f"共測 {hold['trials']} 次（只測其他梗圖也用過的情境，否則不可能猜到）。", "",
              "| 方法 | 藏起來的情境出現在前 10 名的比例 |", "| --- | ---: |",
              f"| 隨便猜 | {pct(hold['random_baseline'])} |",
              f"| 只猜最熱門的情境 | {pct(hold['popular_baseline'])} |",
              f"| 相似梗圖推薦 | {pct(hold['hit_rate'])} |",
              f"| 相似梗圖推薦（猜到它本身或直接的上下位情境也算） | {pct(hold['near_hit_rate'])} |", "",
              "候選情境不含根概念「遭遇挫折」（太籠統，建議它沒有用處）；同一張圖可能被測多次，所以這些次數不是完全獨立。", "",
              "**系統建議的新用法（分數最高的幾筆）：**初步判斷只看標題和已知用法，沒有重新看圖；"
              "不會直接加進 KG，要經過正常的人工審核。", "",
              "| 梗圖 | 建議的新情境 | 依據：用途相似的梗圖 | 共同的意圖／情緒 | 初步判斷 |", "| --- | --- | --- | --- | --- |"]
    for r in sugg:
        verdict = VERDICT.get(r["review"], "未看")
        lines.append(f"| {r['meme']} {r['title']} | {r['situation_name']} | "
                     f"{'、'.join(b['title'] for b in r['because'])} | {'、'.join(r['shared_role'])} | "
                     f"{verdict}{('：' + r['review_note']) if r['review_note'] else ''} |")
    kept = [r for r in sugg if r["review"] == "keep"]
    lines += ["", f"初步判斷：{len(sugg)} 筆中合理 {len(kept)}、存疑 {sum(r['review'] == 'unsure' for r in sugg)}、"
              f"退回 {sum(r['review'] == 'reject' for r in sugg)}。"]
    return "\n".join(lines) + "\n"


def run(folder: Path, out: Path, runs: int = 100) -> dict:
    ds = Dataset.load(folder).approved()
    result = dict(shuffle_test=shuffle_test(ds, runs), holdout=holdout_test(ds),
                  suggestions=top_suggestions(ds))
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "insights.json", result)
    (out / "insights.md").write_text(markdown(result["shuffle_test"], result["holdout"], result["suggestions"]),
                                     encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--out", type=Path, default=ROOT / "results" / "graph_ml")
    ap.add_argument("--runs", type=int, default=100)
    a = ap.parse_args()
    run(a.data, a.out, a.runs)
    print((a.out / "insights.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
