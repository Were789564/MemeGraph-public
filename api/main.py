"""FastAPI backend.

    .venv/bin/uvicorn api.main:app --reload --port 8000

Env
  MEMEGRAPH_BACKEND = neo4j (default, uses .env) | memory
  MEMEGRAPH_DATA    = data folder (default data/)
Images are served from /images for local demos only (rights pending -- do not deploy publicly).
"""
from __future__ import annotations

import logging
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from memegraph import pages
from memegraph.dataio import DATA, ROOT, Dataset
from memegraph.ranking import METHODS
from memegraph.search import SearchEngine

log = logging.getLogger("memegraph.api")
app = FastAPI(title="MemeGraph API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["GET"], allow_headers=["*"])

Lang = Literal["zh", "en"]


def data_folder() -> Path:
    return Path(os.environ.get("MEMEGRAPH_DATA", DATA))


@lru_cache(maxsize=1)
def engine() -> SearchEngine:
    folder = data_folder()
    backend = None
    if os.environ.get("MEMEGRAPH_BACKEND", "neo4j") == "neo4j":
        try:
            from memegraph.graph_backend import Neo4jBackend
            backend = Neo4jBackend()
            backend.usage_records()          # fail fast if the database is unreachable
        except Exception as e:               # demo must keep working without the database
            log.warning("Neo4j unavailable (%s); falling back to in-memory graph", type(e).__name__)
            backend = None
    from memegraph.llm import OpenRouterClient
    llm = OpenRouterClient.from_env(interactive=True)
    log.info("LLM: %s", llm.model if llm else "not configured (e5 linking + template explanations)")
    return SearchEngine(folder, backend=backend, llm=llm)


@app.get("/api/health")
def health():
    e = engine()
    return dict(ok=True, backend=type(e.backend).__name__, memes=len(e.memes), usages=len(e.usages),
                llm=getattr(e.llm, "model", None))


@app.get("/api/search")
def search(q: str = Query(min_length=1, max_length=200), method: str = "M", k: int = Query(5, ge=1, le=20),
           explain: bool = False, lang: Lang = "zh"):
    if method not in METHODS:
        raise HTTPException(400, f"method must be one of {list(METHODS)}")
    return engine().search(q, method=method, top_k=k, explain=explain, lang=lang)


@app.get("/api/compare")
def compare(q: str = Query(min_length=1, max_length=200), k: int = Query(5, ge=1, le=20),
            methods: str = "B0,M", explain: bool = False, lang: Lang = "zh"):
    requested = tuple(dict.fromkeys(method.strip() for method in methods.split(",")))
    if any(method not in METHODS for method in requested):
        raise HTTPException(400, f"methods must be a comma-separated list from {list(METHODS)}")
    return engine().compare(q, methods=requested, top_k=k, explain=explain, lang=lang)


@app.get("/api/overview")
def overview():
    return pages.overview(data_folder(), ROOT)


@app.get("/api/ontology")
def ontology():
    return pages.ontology(ROOT, data_folder())


@app.get("/api/hierarchy")
def hierarchy():
    return pages.hierarchy(Dataset.load(data_folder()))


@app.get("/api/graphml")
def graphml():
    return pages.graphml(data_folder(), ROOT / "results/graph_ml")


@app.get("/api/meme/{meme_id}")
def meme(meme_id: str):
    try:
        return engine().meme_detail(meme_id)
    except KeyError:
        raise HTTPException(404, "meme not found")


@app.get("/api/concept/{concept_id}")
def concept(concept_id: str, k: int = Query(12, ge=1, le=50)):
    try:
        return engine().concept_memes(concept_id, top_k=k)
    except KeyError:
        raise HTTPException(404, "concept not found")


@app.get("/api/graph")
def graph():
    return engine().graph()


@app.get("/api/concepts")
def concepts():
    return engine().concept_list()


if (ROOT / "images").exists():
    app.mount("/images", StaticFiles(directory=ROOT / "images"), name="images")
