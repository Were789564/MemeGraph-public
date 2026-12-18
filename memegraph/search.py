"""Search engine used by the API and the experiments.

* SearchEngine.search(text, method, parsed=None)
    parsed given  -> experiments: cached LLM query parsing (shared by B1-M)
    parsed absent -> live demo: LLM parsing via OpenRouter when `llm` is set, else (or on any LLM
                     failure) embedding-based concept linking (ConceptLinker)
* meme_detail / concept_memes / concepts for the exploration pages.

The encoder is injectable so tests run without downloading e5.
"""
from __future__ import annotations

import dataclasses
import json
from collections import defaultdict
from pathlib import Path
from typing import Protocol

import numpy as np

from .dataio import DATA, Dataset
from .graph_backend import GraphBackend, InMemoryBackend
from .graph_retrieve import graph_retrieve
from .ranking import METHODS, RankConfig, RankedMeme, rank
from .schema import FACETS, FACET_TO_TYPE, QueryConcepts

EXPLAIN_TOP = 5          # LLM explanations only for the top results; the rest get template reasons
TARGET_ZH = {"self": "自己", "other": "他人", "event": "事件", "": ""}


class Encoder(Protocol):
    def encode_query(self, text: str) -> np.ndarray: ...
    def encode_passages(self, texts: list[str]) -> np.ndarray: ...


class E5Encoder:
    def encode_query(self, text: str) -> np.ndarray:
        from .embed import encode_query
        return encode_query(text)

    def encode_passages(self, texts: list[str]) -> np.ndarray:
        from .embed import encode_passages
        return encode_passages(texts)


class ConceptLinker:
    """Demo-time concept linking without an LLM: nearest concept per facet above a threshold.

    Weaker than LLM parsing (no negation, no target); thresholds must be tuned on the dev
    queries and reported separately from the experiment (which uses cached LLM parses).
    """

    def __init__(self, concepts, encoder: Encoder, threshold: float = 0.84, facets=("situation", "intent")):
        self.encoder, self.threshold, self.facets = encoder, threshold, facets
        self.concepts = list(concepts)
        texts = [f"{c.name}（{'、'.join(c.aliases)}）：{c.definition}" if c.aliases else f"{c.name}：{c.definition}"
                 for c in self.concepts]
        self.vecs = encoder.encode_passages(texts) if texts else np.zeros((0, 1))

    def link(self, text: str, query_vec: np.ndarray | None = None) -> QueryConcepts:
        qv = self.encoder.encode_query(text) if query_vec is None else query_vec
        sims = self.vecs @ qv if len(self.concepts) else np.array([])
        picked: dict[str, list[str]] = {f: [] for f in FACETS}
        for facet in self.facets:
            idx = [i for i, c in enumerate(self.concepts) if c.type == FACET_TO_TYPE[facet]]
            if not idx:
                continue
            best = max(idx, key=lambda i: sims[i])
            if sims[best] >= self.threshold:
                picked[facet].append(self.concepts[best].id)
        return QueryConcepts(
            situation_ids=picked["situation"], intent_ids=picked["intent"], emotion_ids=picked["emotion"],
            intent_status="inferred" if picked["intent"] else "unknown", semantic_query="",
        )


class SearchEngine:
    def __init__(self, folder: Path = DATA, backend: GraphBackend | None = None,
                 encoder: Encoder | None = None, cfg: RankConfig | None = None,
                 link_threshold: float = 0.84, llm=None):
        folder = Path(folder)
        self.ds = Dataset.load(folder)
        approved = self.ds.approved()
        self.cfg = cfg or RankConfig()
        self.backend = backend or InMemoryBackend(self.ds)
        self.encoder = encoder or E5Encoder()

        self.usage_ids: list[str] = json.loads((folder / "usage_ids.json").read_text(encoding="utf-8"))
        self.vecs = np.load(folder / "embeddings.npy")
        expected = sorted(u.id for u in approved.usages)
        if self.usage_ids != expected or len(self.vecs) != len(self.usage_ids):
            raise RuntimeError("embeddings are out of date: run `python -m memegraph.embed` again")
        texts_p = folder / "usage_texts.json"            # same ids but edited text -> stale vectors
        if texts_p.exists():
            from .embed import usage_text
            saved = json.loads(texts_p.read_text(encoding="utf-8"))
            stale = [u.id for u in approved.usages if saved.get(u.id) != usage_text(self.ds, u)]
            if stale:
                raise RuntimeError(f"embeddings are out of date for {stale[:3]}: run `python -m memegraph.embed` again")

        self.memes = {m.id: m for m in self.ds.memes}
        self.usages = {u.id: u for u in approved.usages}
        self.concepts = {c.id: c for c in self.ds.concepts}
        self.usage_meme = {u.id: u.meme_id for u in approved.usages}
        self.linker = ConceptLinker(self.ds.concepts, self.encoder, link_threshold)
        self.llm = llm          # memegraph.llm.OpenRouterClient or None

    # ------------------------------------------------------------------ helpers
    def _name(self, node: str) -> str:
        if node in self.concepts:
            return self.concepts[node].name
        if node in self.usages:
            return "用法：" + self.usages[node].description
        if node in self.memes:
            return self.memes[node].title or node
        return node

    def _name_en(self, node: str) -> str:
        if node in self.concepts:
            concept = self.concepts[node]
            return concept.name_en or concept.name
        if node in self.usages:
            return "Usage"
        return self._name(node)

    def _path_view(self, path) -> dict:
        return dict(nodes=path.nodes, names=[self._name(n) for n in path.nodes],
                    names_en=[self._name_en(n) for n in path.nodes], edges=path.edges, flat=path.flat)

    def _usage_view(self, uid: str) -> dict:
        u = self.usages[uid]
        return dict(
            id=u.id, description=u.description, target=TARGET_ZH.get(u.target, u.target), tone=u.tone,
            **{f: [dict(id=c, name=self.concepts[c].name, name_en=self.concepts[c].name_en)
                   for c in u.concepts(f) if c in self.concepts]
               for f in FACETS},
        )

    def _meme_view(self, mid: str) -> dict:
        m = self.memes[mid]
        return dict(id=m.id, title=m.title, image_url="/" + m.image_path, meaning=m.meaning, source_url=m.source_url)

    def _result_view(self, r: RankedMeme, queried: dict, cfg: RankConfig) -> dict:
        hit = r.graph_hit
        paths = hit.knowledge_paths if hit else []
        facets = {}
        max_hops = 0
        for facet, ids in queried.items():
            matches = []
            for path in paths:
                if path.nodes[0] in ids:
                    hops = path.edges.count("BROADER")
                    matches.append(dict(query_id=path.nodes[0], usage_concept_id=path.nodes[hops], hops=hops))
                    max_hops = max(max_hops, hops)
            # Only graph-known IDs participate in the denominator.
            n_query = sum(self.backend.has_concept(cid) for cid in ids)
            facets[facet] = dict(score=hit.facet_scores.get(facet, 0.0) if hit else 0.0,
                                 weight=cfg.facet_weights.get(facet, 1.0) if r.graph_on and n_query else 0.0,
                                 n_query=n_query, n_matched=len({m["query_id"] for m in matches}),
                                 query_concepts=ids, matched=matches)
        active = [f for f, v in facets.items() if v["weight"] > 0]
        matched = [f for f in active if facets[f]["n_matched"]]
        reasons = [f for f in active if f not in matched]
        mismatch = bool(hit and hit.target_mismatch)
        if mismatch:
            reasons.append("target")
        kind = "semantic_only" if not hit else "partial" if reasons else "full"
        breakdown = dict(semantic=r.semantic_score, graph=r.graph_score, alpha=cfg.alpha,
                         graph_on=r.graph_on, decay=cfg.decay, facets=facets, target_mismatch=mismatch,
                         target_penalty_applied=cfg.target_penalty if mismatch else 1.0)
        return dict(
            meme=self._meme_view(r.meme_id), best_usage=self._usage_view(r.best_usage_id),
            score=r.score, semantic_score=round(r.semantic_score, 4), graph_score=round(r.graph_score, 4),
            facet_scores=hit.facet_scores if hit else {}, match_type=r.match_type,
            knowledge_paths=[self._path_view(path) for path in paths], target_mismatch=mismatch,
            breakdown=breakdown, match=dict(queried=list(queried), matched=matched, hops=max_hops, kind=kind, reasons=reasons),
        )

    def _prepare_query(self, text, parsed, *, skip_parse=False):
        from . import llm as L

        raw_vec = self.encoder.encode_query(text)
        mode, error, cached = ("cached_parse" if parsed is not None else "live_linking"), "", False
        if parsed is None and skip_parse:
            parsed, mode = QueryConcepts(), "none"
        if parsed is None and self.llm is not None:
            try:
                parsed, mode = L.parse_query(self.llm, text, self.ds.concepts), "llm_parse"
                cached = getattr(self.llm, "last_cached", False)
            except L.LLMError as exc:
                error = f"parse: {exc}"
        if parsed is None:
            parsed = self.linker.link(text, raw_vec)
        return raw_vec, parsed, mode, error, cached

    def _ranked_views(self, method, raw_vec, parsed_vec, parsed, top_k):
        cfg = dataclasses.replace(self.cfg, top_k=self.cfg.top_k if top_k is None else top_k)
        ranked = rank(method, self.usage_ids, self.usage_meme, self.vecs, raw_vec, parsed_vec,
                      parsed, cfg, backend=self.backend)
        queried = {f: list(dict.fromkeys(parsed.concepts(f))) for f in FACETS if parsed.concepts(f)}
        return [self._result_view(row, queried, cfg) for row in ranked]

    def _explain(self, text, results, lang):
        from . import llm as L

        reasons, error, cached = {}, "", False
        if self.llm is not None and results:
            try:
                reasons = L.explain(self.llm, text, results[:EXPLAIN_TOP], lang=lang)
                cached = getattr(self.llm, "last_cached", False)
            except L.LLMError as exc:
                error = f"explain: {exc}"
        for result in results:
            reason = reasons.get(result["meme"]["id"])
            result["explanation"] = reason or L.template_explanation(result, lang)
            result["explanation_source"] = "llm" if reason else "template"
        return error, cached

    def _response_context(self, text, parsed, mode, error, cached):
        return dict(
            query=text, parse_mode=mode, llm_model=getattr(self.llm, "model", ""),
            llm_error=error, llm_cached=cached,
            config={k: v for k, v in dataclasses.asdict(self.cfg).items() if k != "top_k"},
            parsed={**parsed.model_dump(),
                    "names": {f: [self._name(c) for c in parsed.concepts(f)] for f in FACETS},
                    "names_en": {f: [self._name_en(c) for c in parsed.concepts(f)] for f in FACETS}},
        )

    # ------------------------------------------------------------------ public API
    def search(self, text: str, method: str = "M", parsed: QueryConcepts | None = None,
               top_k: int | None = None, explain: bool = False, lang: str = "zh") -> dict:
        raw_vec, parsed, mode, error, cached = self._prepare_query(text, parsed, skip_parse=method == "B0")
        parsed_vec = (self.encoder.encode_query(parsed.semantic_query)
                      if METHODS[method]["parsed"] and parsed.semantic_query else None)
        results = self._ranked_views(method, raw_vec, parsed_vec, parsed, top_k)
        if explain:
            explain_error, explain_cached = self._explain(text, results, lang)
            error = " ".join(filter(None, (error, explain_error)))
            cached = cached or explain_cached
        return dict(**self._response_context(text, parsed, mode, error, cached), method=method, results=results)

    def compare(self, text: str, methods=("B0", "M"), top_k: int | None = None,
                explain: bool = False, lang: str = "zh", parsed: QueryConcepts | None = None) -> dict:
        raw_vec, parsed, mode, error, cached = self._prepare_query(text, parsed)
        parsed_vec = self.encoder.encode_query(parsed.semantic_query) if parsed.semantic_query else None
        results = {}
        errors = [error] if error else []
        for method in methods:
            rows = self._ranked_views(method, raw_vec, parsed_vec, parsed, top_k)
            if explain:
                explain_error, explain_cached = self._explain(text, rows, lang)
                if explain_error:
                    errors.append(f"{method} {explain_error}")
                cached = cached or explain_cached
            results[method] = rows
        ids = {method: [row["meme"]["id"] for row in rows] for method, rows in results.items()}
        frequencies = defaultdict(int)
        for method_ids in ids.values():
            for meme_id in method_ids:
                frequencies[meme_id] += 1
        common = [mid for mid in next(iter(ids.values()), []) if frequencies[mid] == len(ids)]
        only_in = {method: [mid for mid in method_ids if frequencies[mid] == 1]
                   for method, method_ids in ids.items()}
        return dict(**self._response_context(text, parsed, mode, " ".join(errors), cached),
                    methods=results, common=common, only_in=only_in)

    def meme_detail(self, mid: str, related_k: int = 6) -> dict:
        if mid not in self.memes:
            raise KeyError(mid)
        uids = sorted(u for u, m in self.usage_meme.items() if m == mid)
        related: dict[str, float] = defaultdict(float)
        for uid in uids:
            u = self.usages[uid]
            q = QueryConcepts(situation_ids=u.situation_ids, intent_ids=u.intent_ids)
            for h in graph_retrieve(q, expand=True, max_hops=self.cfg.max_hops, decay=self.cfg.decay,
                                    backend=self.backend).results:
                if h.meme_id != mid:
                    related[h.meme_id] = max(related[h.meme_id], h.graph_score)
        top = sorted(related.items(), key=lambda kv: (-kv[1], kv[0]))[:related_k]
        return dict(meme=self._meme_view(mid), usages=[self._usage_view(u) for u in uids],
                    related=[dict(meme=self._meme_view(m), graph_score=round(s, 4)) for m, s in top])

    def concept_memes(self, cid: str, top_k: int = 12) -> dict:
        if cid not in self.concepts:
            raise KeyError(cid)
        c = self.concepts[cid]
        facet = {v: k for k, v in FACET_TO_TYPE.items()}[c.type]
        res = graph_retrieve(QueryConcepts(**{f"{facet}_ids": [cid]}), expand=True,
                             max_hops=self.cfg.max_hops, decay=self.cfg.decay, backend=self.backend)
        best: dict[str, object] = {}
        for h in res.results:                       # results are sorted; first hit per meme is its best
            best.setdefault(h.meme_id, h)
        items = []
        for mid, h in list(best.items())[:top_k]:
            items.append(dict(meme=self._meme_view(mid), usage=self._usage_view(h.usage_id),
                              graph_score=h.graph_score,
                              knowledge_paths=[self._path_view(p) for p in h.knowledge_paths]))
        return dict(concept=c.model_dump(), results=items)

    def graph(self) -> dict:
        """Whole KG for the graph view: every meme, usage and concept, with review status on edges."""
        nodes, edges = [], []
        used: set[str] = set()
        for m in self.ds.memes:
            nodes.append(dict(id=m.id, type="Meme", label=m.title or m.id, image_url="/" + m.image_path))
        for u in self.ds.usages:
            if u.review_status == "rejected":
                continue
            nodes.append(dict(id=u.id, type="Usage", label=u.description, status=u.review_status))
            edges.append(dict(source=u.meme_id, target=u.id, type="HAS_USAGE", status=u.review_status))
            for facet, rel in (("situation", "IN_SITUATION"), ("intent", "HAS_INTENT"),
                               ("emotion", "EXPRESSES_EMOTION")):
                for c in u.concepts(facet):
                    used.add(c)
                    edges.append(dict(source=u.id, target=c, type=rel, status=u.review_status))
        for r in self.ds.relations:
            if r.review_status != "rejected":
                used.update((r.source_id, r.target_id))
                edges.append(dict(source=r.source_id, target=r.target_id, type="BROADER", status=r.review_status))
        for c in self.ds.concepts:
            if c.id in used:
                nodes.append(dict(id=c.id, type=c.type, label=c.name, label_en=c.name_en, definition=c.definition,
                                  expandable=c.expandable))
        return dict(nodes=nodes, edges=edges)

    def concept_list(self) -> list[dict]:
        return [c.model_dump() for c in sorted(self.concepts.values(), key=lambda c: c.id)]
