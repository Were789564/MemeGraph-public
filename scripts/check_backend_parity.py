"""Read-only check that Neo4j (AuraDB) and the in-memory backend give identical graph results.

    .venv/bin/python scripts/check_backend_parity.py [data_dir]
Run after memegraph.load_neo4j; uses every concept as a single-concept query, all three modes.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from memegraph.dataio import Dataset  # noqa: E402
from memegraph.graph_backend import InMemoryBackend, Neo4jBackend  # noqa: E402
from memegraph.graph_retrieve import graph_retrieve  # noqa: E402


def main() -> int:
    ds = Dataset.load(Path(sys.argv[1])) if len(sys.argv) > 1 else Dataset.load()
    mem, neo = InMemoryBackend(ds), Neo4jBackend()
    diffs = 0
    try:
        for c in ds.concepts:
            facet = {"S": "situation_ids", "I": "intent_ids", "E": "emotion_ids"}[c.id[0]]
            for mode, expand in (("flat", False), ("usage", False), ("usage", True)):
                a = graph_retrieve({facet: [c.id]}, expand=expand, mode=mode, backend=mem).model_dump()
                b = graph_retrieve({facet: [c.id]}, expand=expand, mode=mode, backend=neo).model_dump()
                if a != b:
                    diffs += 1
                    print("DIFF", c.id, mode, expand)
    finally:
        neo.close()
    print("parity OK" if not diffs else f"{diffs} differences")
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
