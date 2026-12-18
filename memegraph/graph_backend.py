"""Graph access used by graph_retrieve.

Two interchangeable backends expose the same two operations:

* ``broader_reach(concept_id, max_hops)`` -> {reachable concept id: shortest path [start, ..., end]}
  following *approved* BROADER edges upward only (specific -> broader), including the start
  itself at distance 0. Concepts with ``expandable=False`` (over-broad roots) are never
  reached through expansion.
* ``usage_records()`` -> approved usages with their concept ids.

InMemoryBackend is used by unit tests and offline experiments; Neo4jBackend runs the same
traversal with Cypher on AuraDB. Both must give identical results (see tests).
"""
from __future__ import annotations

import os
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .dataio import DATA, Dataset


@dataclass(frozen=True)
class UsageRecord:
    usage_id: str
    meme_id: str
    situation_ids: tuple[str, ...]
    intent_ids: tuple[str, ...]
    emotion_ids: tuple[str, ...]
    target: str = ""            # "self" | "other" | "event" | "" (unknown)

    def concepts(self, facet: str) -> tuple[str, ...]:
        return getattr(self, f"{facet}_ids")


class GraphBackend(Protocol):
    def has_concept(self, concept_id: str) -> bool: ...
    def broader_reach(self, concept_id: str, max_hops: int) -> dict[str, list[str]]: ...
    def usage_records(self) -> list[UsageRecord]: ...


class InMemoryBackend:
    def __init__(self, ds: Dataset):
        ds = ds.approved()
        self._concepts = {c.id: c for c in ds.concepts}
        self._up: dict[str, list[str]] = {}
        for r in ds.relations:
            self._up.setdefault(r.source_id, []).append(r.target_id)
        for v in self._up.values():
            v.sort()
        self._usages = [
            UsageRecord(u.id, u.meme_id, tuple(u.situation_ids), tuple(u.intent_ids), tuple(u.emotion_ids),
                        u.target)
            for u in sorted(ds.usages, key=lambda u: u.id)
        ]

    @classmethod
    def from_folder(cls, folder: Path = DATA) -> "InMemoryBackend":
        return cls(Dataset.load(folder))

    def has_concept(self, concept_id: str) -> bool:
        return concept_id in self._concepts

    def broader_reach(self, concept_id: str, max_hops: int) -> dict[str, list[str]]:
        if concept_id not in self._concepts:
            return {}
        paths = {concept_id: [concept_id]}
        queue = deque([concept_id])
        while queue:                      # BFS => first visit is a shortest path
            node = queue.popleft()
            if len(paths[node]) - 1 >= max_hops:
                continue
            for nxt in self._up.get(node, []):
                if nxt in paths or not self._concepts[nxt].expandable:
                    continue
                paths[nxt] = paths[node] + [nxt]
                queue.append(nxt)
        return paths

    def usage_records(self) -> list[UsageRecord]:
        return list(self._usages)


class Neo4jBackend:
    """Reads the graph written by memegraph.load_neo4j (only approved data is imported)."""

    def __init__(self, uri: str | None = None, user: str | None = None, password: str | None = None,
                 database: str | None = None):
        from neo4j import GraphDatabase
        from dotenv import load_dotenv

        load_dotenv()
        self._driver = GraphDatabase.driver(
            uri or os.environ["NEO4J_URI"],
            auth=(user or os.environ["NEO4J_USERNAME"], password or os.environ["NEO4J_PASSWORD"]),
        )
        self._db = database or os.environ.get("NEO4J_DATABASE") or None
        self._usage_cache: list[UsageRecord] | None = None
        self._concept_cache: set[str] | None = None

    def close(self) -> None:
        self._driver.close()

    def _run(self, query: str, **params):
        records, _, _ = self._driver.execute_query(query, params, database_=self._db)
        return records

    def has_concept(self, concept_id: str) -> bool:
        if self._concept_cache is None:
            self._concept_cache = {r["id"] for r in self._run("MATCH (c:Concept) RETURN c.id AS id")}
        return concept_id in self._concept_cache

    def broader_reach(self, concept_id: str, max_hops: int) -> dict[str, list[str]]:
        if not self.has_concept(concept_id):
            return {}
        max_hops = int(max_hops)   # variable-length bounds cannot be parameters
        rows = self._run(
            f"""
            MATCH p = (q:Concept {{id: $id}})-[:BROADER*0..{max_hops}]->(c:Concept)
            WHERE all(n IN tail(nodes(p)) WHERE coalesce(n.expandable, true))
            WITH c, p ORDER BY length(p), [n IN nodes(p) | n.id]
            WITH c, collect(p)[0] AS p
            RETURN c.id AS id, [n IN nodes(p) | n.id] AS path
            """,
            id=concept_id,
        )
        return {r["id"]: list(r["path"]) for r in rows}

    def usage_records(self) -> list[UsageRecord]:
        if self._usage_cache is None:
            rows = self._run(
                """
                MATCH (m:Meme)-[:HAS_USAGE]->(u:Usage)
                OPTIONAL MATCH (u)-[:IN_SITUATION]->(s:Situation)
                OPTIONAL MATCH (u)-[:HAS_INTENT]->(i:Intent)
                OPTIONAL MATCH (u)-[:EXPRESSES_EMOTION]->(e:Emotion)
                RETURN u.id AS uid, m.id AS mid, coalesce(u.target, '') AS target, collect(DISTINCT s.id) AS s,
                       collect(DISTINCT i.id) AS i, collect(DISTINCT e.id) AS e
                ORDER BY uid
                """
            )
            self._usage_cache = [
                UsageRecord(r["uid"], r["mid"], tuple(sorted(r["s"])), tuple(sorted(r["i"])), tuple(sorted(r["e"])),
                            r["target"])
                for r in rows
            ]
        return list(self._usage_cache)
