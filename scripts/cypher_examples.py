"""Run five read-only Cypher examples and write their actual result tables."""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from dotenv import dotenv_values
from neo4j import GraphDatabase, RoutingControl

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = (
    ("依意圖找梗圖與用法", """
MATCH (m:Meme)-[:HAS_USAGE]->(u:Usage)-[:HAS_INTENT]->(i:Intent {id: 'I002'})
RETURN m.id AS meme_id, m.title AS title, u.id AS usage_id, u.description AS usage,
       i.name AS intent
ORDER BY meme_id, usage_id
LIMIT 10
"""),
    ("沿 BROADER 向上找到遭遇挫折", """
MATCH p = (specific:Situation)-[:BROADER*1..2]->(root:Situation {id: 'S001'})
MATCH (m:Meme)-[:HAS_USAGE]->(u:Usage)-[:IN_SITUATION]->(specific)
RETURN m.id AS meme_id, m.title AS title, u.id AS usage_id,
       [n IN nodes(p) | n.name] AS broader_path, length(p) AS hops
ORDER BY hops, meme_id, usage_id, broader_path
LIMIT 10
"""),
    ("同一張梗圖的不同用法", """
MATCH (m:Meme)-[:HAS_USAGE]->(u:Usage)
WITH m, u,
     [(u)-[:IN_SITUATION]->(s:Situation) | s.name] AS situations,
     [(u)-[:HAS_INTENT]->(i:Intent) | i.name] AS intents
WHERE size(situations) > 0 AND size(intents) > 0
WITH m, u, situations, intents ORDER BY m.id, u.id
WITH m, collect({id: u.id, situations: situations, intents: intents}) AS usages
WHERE any(a IN usages WHERE any(b IN usages WHERE a.id <> b.id
    AND (size(a.situations) <> size(b.situations)
         OR any(s IN a.situations WHERE NOT s IN b.situations)
         OR size(a.intents) <> size(b.intents)
         OR any(i IN a.intents WHERE NOT i IN b.intents))))
RETURN m.id AS meme_id, m.title AS title, usages
ORDER BY meme_id
LIMIT 10
"""),
    ("情境與意圖共現", """
MATCH (s:Situation)<-[:IN_SITUATION]-(u:Usage)-[:HAS_INTENT]->(i:Intent)
RETURN s.id AS situation_id, s.name AS situation, i.id AS intent_id, i.name AS intent,
       count(DISTINCT u) AS usage_count
ORDER BY usage_count DESC, situation_id, intent_id
LIMIT 10
"""),
    ("針對他人的吐槽", """
MATCH (m:Meme)-[:HAS_USAGE]->(u:Usage {target: 'other'})-[:HAS_INTENT]->(i:Intent {id: 'I011'})
RETURN m.id AS meme_id, m.title AS title, u.id AS usage_id, u.target AS target,
       i.name AS intent, u.description AS usage
ORDER BY meme_id, usage_id
LIMIT 10
"""),
)


def markdown_cell(value):
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        value = " → ".join(value)
    elif isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value).replace("|", r"\|").replace("\r", "").replace("\n", "<br>")


def render_example(index, title, query, records, keys):
    header = "| " + " | ".join(keys) + " |"
    separator = "| " + " | ".join("---" for _ in keys) + " |"
    rows = ["| " + " | ".join(markdown_cell(row[key]) for key in keys) + " |" for row in records]
    if not rows:
        return f"## {index}. {title}\n\n```cypher\n{query.strip()}\n```\n\n回傳 0 筆。"
    return "\n".join([f"## {index}. {title}", "", "```cypher", query.strip(), "```", "",
                      f"回傳 {len(rows)} 筆（上限 10）。", "", header, separator, *rows])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "results/neo4j/cypher_examples.md")
    args = parser.parse_args()
    logging.getLogger("neo4j").setLevel(logging.CRITICAL + 1)
    try:
        config = dotenv_values(ROOT / ".env", interpolate=False)
        with GraphDatabase.driver(config["NEO4J_URI"],
                                  auth=(config["NEO4J_USERNAME"], config["NEO4J_PASSWORD"])) as driver:
            sections = ["# Neo4j AuraDB 查詢範例", "每個查詢均為唯讀，最多顯示 10 筆實際結果。"]
            counts = []
            for index, (title, query) in enumerate(EXAMPLES, start=1):
                records, _, keys = driver.execute_query(
                    query, database_=config.get("NEO4J_DATABASE") or None, routing_=RoutingControl.READ
                )
                sections.append(render_example(index, title, query, records, keys))
                counts.append(len(records))
        report = "\n\n".join(sections) + "\n"
        for key in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE"):
            value = config.get(key)
            if value:
                report = report.replace(value, "[redacted]")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
        for index, count in enumerate(counts, start=1):
            print(f"Example {index}: {count} rows")
        return 0 if all(counts) else 1
    except KeyError as exc:
        print(f"Cypher examples failed: {exc.args[0]} is not set in .env (see README, Setup)")
        return 1
    except Exception as exc:
        print(f"Cypher examples failed: {type(exc).__name__}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
