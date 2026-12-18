"""Load / save the shared data files (data/memes.json, usages.json, concepts.csv, relations.csv)."""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

from .schema import Concept, Meme, Relation, Usage

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _split(s: str) -> list[str]:
    return [x.strip() for x in (s or "").split("|") if x.strip()]


def load_concepts(path: Path) -> list[Concept]:
    translations = Path(path).with_name("concepts_en.csv")
    names_en = {}
    if translations.is_file():
        with translations.open(encoding="utf-8-sig", newline="") as f:
            names_en = {r["id"].strip(): r["name_en"].strip() for r in csv.DictReader(f)}
    with open(path, encoding="utf-8", newline="") as f:
        return [
            Concept(
                id=r["id"].strip(), type=r["type"].strip(), name=r["name"].strip(),
                name_en=names_en.get(r["id"].strip(), ""),
                aliases=_split(r.get("aliases", "")), definition=(r.get("definition") or "").strip(),
                expandable=(r.get("expandable", "true") or "true").strip().lower() not in ("false", "0", "no"),
            )
            for r in csv.DictReader(f)
        ]


def save_concepts(path: Path, concepts: list[Concept]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "type", "name", "aliases", "definition", "expandable"])
        for c in sorted(concepts, key=lambda c: c.id):
            w.writerow([c.id, c.type, c.name, "|".join(c.aliases), c.definition, str(c.expandable).lower()])


def load_relations(path: Path) -> list[Relation]:
    with open(path, encoding="utf-8", newline="") as f:
        return [Relation(**{k: (v or "").strip() for k, v in r.items()}) for r in csv.DictReader(f)]


def save_relations(path: Path, relations: list[Relation]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source_id", "relation", "target_id", "reason", "origin", "review_status"])
        for r in relations:
            w.writerow([r.source_id, r.relation, r.target_id, r.reason, r.origin, r.review_status])


def load_memes(path: Path) -> list[Meme]:
    return [Meme(**m) for m in read_json(path)]


def load_usages(path: Path) -> list[Usage]:
    return [Usage(**u) for u in read_json(path)]


@dataclass
class Dataset:
    memes: list[Meme] = field(default_factory=list)
    usages: list[Usage] = field(default_factory=list)
    concepts: list[Concept] = field(default_factory=list)
    relations: list[Relation] = field(default_factory=list)

    @classmethod
    def load(cls, folder: Path = DATA) -> "Dataset":
        folder = Path(folder)
        return cls(
            memes=load_memes(folder / "memes.json"),
            usages=load_usages(folder / "usages.json"),
            concepts=load_concepts(folder / "concepts.csv"),
            relations=load_relations(folder / "relations.csv"),
        )

    def approved(self) -> "Dataset":
        """Only reviewed knowledge takes part in retrieval / Neo4j import."""
        return Dataset(
            memes=self.memes,
            usages=[u for u in self.usages if u.review_status == "approved"],
            concepts=self.concepts,
            relations=[r for r in self.relations if r.review_status == "approved"],
        )


def dropped_memes(path: Path = DATA / "curation.csv") -> set[str]:
    """Meme ids excluded during curation (decision == drop); kept on disk for the exclusion report."""
    path = Path(path)
    if not path.exists():
        return set()
    with open(path, encoding="utf-8", newline="") as f:
        return {r["meme_id"] for r in csv.DictReader(f) if r["decision"].strip().lower() == "drop"}
