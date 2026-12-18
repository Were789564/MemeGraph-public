"""OWL ontology + OWL 2 RL reasoning on the toy fixture."""
import importlib.util
from pathlib import Path

import pytest
from rdflib import RDF

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_owl", ROOT / "scripts" / "build_owl.py")
bo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bo)
MG = bo.MG

from memegraph.dataio import Dataset  # noqa: E402


@pytest.fixture(scope="module")
def kb():
    ds = Dataset.load(ROOT / "data" / "fixtures" / "toy").approved()
    g, rules = bo.build(ds)
    closure, errors = bo.reason(g)
    return g, rules, closure, errors


def test_consistent_and_rules_generated_by_name(kb):
    _, rules, _, errors = kb
    assert errors == []
    assert "ComfortUsage" in rules and "SelfMockeryUsage" in rules
    assert "RoastUsage" not in rules          # toy has no 吐槽 concept -> rule skipped


def test_broader_is_transitive_and_pending_relation_excluded(kb):
    g, _, closure, _ = kb
    assert (MG.S003, MG.broader, MG.S001) not in g and (MG.S003, MG.broader, MG.S001) in closure
    assert (MG.S004, MG.broader, MG.S001) not in closure     # only pending in the fixture


def test_property_chain_and_defined_classes(kb):
    _, _, closure, _ = kb
    assert (MG.U003_1, MG.inBroaderSituation, MG.S001) in closure      # S003 -> S002 -> S001
    assert (MG.M001, MG.fitsSituation, MG.S001) in closure
    assert (MG.U003_1, RDF.type, MG.ComfortUsage) in closure
    assert (MG.M003, RDF.type, MG.ComfortMeme) in closure
    assert (MG.U001_1, RDF.type, MG.SelfMockeryUsage) in closure


def test_disjointness_violation_detected(kb):
    g, _, _, _ = kb
    bad = bo.Graph()
    for t in g:
        bad.add(t)
    bad.add((MG.S001, RDF.type, MG.Intent))
    _, errors = bo.reason(bad)
    assert errors and "Disjoint" in errors[0]


def test_retrieval_expansion_is_entailed_by_reasoner(kb):
    """Every broader situation GraphRAG uses must also follow from the OWL rules (R1 + R2)."""
    _, _, closure, _ = kb
    ds = Dataset.load(ROOT / "data" / "fixtures" / "toy").approved()
    check = bo.retrieval_check(ds, closure)
    assert check["retrieval_pairs"] > 0
    assert check["missing"] == []
    assert check["entailed"] == check["retrieval_pairs"]
