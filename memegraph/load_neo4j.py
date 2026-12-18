"""Import validated, approved data into Neo4j (AuraDB) and run post-import checks.

    python -m memegraph.load_neo4j [--data data] [--wipe] [--check-only]

Credentials come from .env: NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD (optional NEO4J_DATABASE).
Only usages / relations with review_status == "approved" are imported.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .dataio import DATA, Dataset
from .validate import validate

CONSTRAINTS = [
    "CREATE CONSTRAINT meme_id IF NOT EXISTS FOR (n:Meme) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT usage_id IF NOT EXISTS FOR (n:Usage) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT concept_id IF NOT EXISTS FOR (n:Concept) REQUIRE n.id IS UNIQUE",
]

CHECKS = {
    "BROADER between different types": """
        MATCH (a:Concept)-[:BROADER]->(b:Concept)
        WHERE labels(a) <> labels(b) RETURN a.id + '->' + b.id AS item""",
    "BROADER cycles": """
        MATCH p = (a:Concept)-[:BROADER*1..10]->(a) RETURN DISTINCT a.id AS item""",
    "usages without meme": """
        MATCH (u:Usage) WHERE NOT ()-[:HAS_USAGE]->(u) RETURN u.id AS item""",
    "usages without any concept": """
        MATCH (u:Usage) WHERE NOT (u)-->(:Concept) RETURN u.id AS item""",
    "memes without usage": """
        MATCH (m:Meme) WHERE NOT (m)-[:HAS_USAGE]->() RETURN m.id AS item""",
    "isolated concepts (info)": """
        MATCH (c:Concept) WHERE NOT (c)--() RETURN c.id AS item""",
    "duplicate relationships": """
        MATCH (a)-[r]->(b) WITH a, b, type(r) AS t, count(*) AS n WHERE n > 1
        RETURN a.id + '-' + t + '->' + b.id AS item""",
}


def import_dataset(driver, ds: Dataset, database: str | None, wipe: bool) -> None:
    ds = ds.approved()
    usage_memes = {u.meme_id for u in ds.usages}
    memes = [m.model_dump() for m in ds.memes if m.id in usage_memes]   # memes w/o approved usage excluded

    def run(q, **p):
        driver.execute_query(q, p, database_=database)

    if wipe:
        run("MATCH (n) WHERE n:Meme OR n:Usage OR n:Concept DETACH DELETE n")
    for c in CONSTRAINTS:
        run(c)

    for ctype in ("Situation", "Intent", "Emotion"):
        rows = [c.model_dump() for c in ds.concepts if c.type == ctype]
        run(f"""
            UNWIND $rows AS r
            MERGE (c:Concept {{id: r.id}})
            SET c:{ctype}, c.name = r.name, c.aliases = r.aliases,
                c.definition = r.definition, c.expandable = r.expandable""", rows=rows)

    run("""
        UNWIND $rows AS r
        MERGE (m:Meme {id: r.id})
        SET m.title = r.title, m.image_path = r.image_path, m.local_context = r.local_context,
            m.global_context = r.global_context, m.meaning = r.meaning,
            m.cultural_context = r.cultural_context, m.source_url = r.source_url""", rows=memes)

    urows = [dict(u.model_dump(exclude={"raw_labels"})) for u in ds.usages]
    run("""
        UNWIND $rows AS r
        MATCH (m:Meme {id: r.meme_id})
        MERGE (u:Usage {id: r.id})
        SET u.description = r.description, u.target = r.target, u.tone = r.tone,
            u.evidence = r.evidence, u.review_status = r.review_status
        MERGE (m)-[:HAS_USAGE]->(u)
        WITH u, r
        CALL (u, r) {
          UNWIND r.situation_ids AS cid MATCH (c:Situation {id: cid}) MERGE (u)-[:IN_SITUATION]->(c)
        }
        CALL (u, r) {
          UNWIND r.intent_ids AS cid MATCH (c:Intent {id: cid}) MERGE (u)-[:HAS_INTENT]->(c)
        }
        CALL (u, r) {
          UNWIND r.emotion_ids AS cid MATCH (c:Emotion {id: cid}) MERGE (u)-[:EXPRESSES_EMOTION]->(c)
        }""", rows=urows)

    run("""
        UNWIND $rows AS r
        MATCH (a:Concept {id: r.source_id}), (b:Concept {id: r.target_id})
        MERGE (a)-[e:BROADER]->(b)
        SET e.reason = r.reason, e.origin = r.origin, e.review_status = r.review_status""",
        rows=[r.model_dump() for r in ds.relations])


def run_checks(driver, database: str | None) -> int:
    problems = 0
    counts, _, _ = driver.execute_query(
        "MATCH (n) WHERE n:Meme OR n:Usage OR n:Concept "
        "RETURN [l IN labels(n) WHERE l <> 'Concept'][0] AS label, count(*) AS n ORDER BY label",
        database_=database)
    print("nodes:", {r["label"]: r["n"] for r in counts})
    rels, _, _ = driver.execute_query(
        "MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS n ORDER BY t", database_=database)
    print("relationships:", {r["t"]: r["n"] for r in rels})
    for name, q in CHECKS.items():
        rows, _, _ = driver.execute_query(q, database_=database)
        items = [r["item"] for r in rows]
        if items:
            print(f"{'INFO ' if '(info)' in name else 'ERROR'} {name}: {items[:20]}")
            if "(info)" not in name:
                problems += 1
    return problems


def main(argv=None) -> int:
    from dotenv import load_dotenv
    from neo4j import GraphDatabase

    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--wipe", action="store_true", help="delete existing Meme/Usage/Concept nodes first")
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args(argv)

    load_dotenv()
    database = os.environ.get("NEO4J_DATABASE") or None
    with GraphDatabase.driver(os.environ["NEO4J_URI"],
                              auth=(os.environ["NEO4J_USERNAME"], os.environ["NEO4J_PASSWORD"])) as driver:
        driver.verify_connectivity()
        if not args.check_only:
            ds = Dataset.load(args.data)
            errors, _ = validate(ds, check_images=False)
            if errors:
                print("validation failed, fix data first:\n  " + "\n  ".join(errors))
                return 1
            import_dataset(driver, ds, database, args.wipe)
            print("import done")
        return 1 if run_checks(driver, database) else 0


if __name__ == "__main__":
    sys.exit(main())
