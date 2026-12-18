"""Shared data contracts for MemeGraph (A <-> B interface).

All files under data/ are validated against these models.
"""
from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MEME_ID = r"^M\d{3,4}$"
USAGE_ID = r"^U\d{3,4}_\d$"          # e.g. U001_1 = 1st usage of M001 (stable across re-builds)
CONCEPT_ID = r"^[SIE]\d{3}$"         # S=Situation, I=Intent, E=Emotion

ConceptType = Literal["Situation", "Intent", "Emotion"]
PREFIX_TO_TYPE: dict[str, ConceptType] = {"S": "Situation", "I": "Intent", "E": "Emotion"}
FACETS = ("situation", "intent", "emotion")
FACET_TO_TYPE: dict[str, ConceptType] = {"situation": "Situation", "intent": "Intent", "emotion": "Emotion"}

Target = Literal["self", "other", "event", ""]
ReviewStatus = Literal["pending", "approved", "rejected"]


def concept_type_of(cid: str) -> ConceptType:
    return PREFIX_TO_TYPE[cid[0]]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- raw LLM output

class RawUsage(_Strict):
    description: str = Field(min_length=1)
    situation: str = ""
    intent: str = ""
    emotion: str = ""
    target: Target = ""
    tone: str = ""
    evidence: str = ""          # why this usage is plausible (image text / visual cue / source)
    uncertainty: str = ""       # what the model is unsure about


class RawExtraction(_Strict):
    """Output of the first, open-ended extraction round (one file per meme)."""
    meme_id: str = Field(pattern=MEME_ID)
    title: str = ""
    local_context: str = ""      # text in the image / post title
    global_context: str = ""     # visual description of the base image
    semantic_meaning: str = ""
    cultural_context: str = ""   # only with a source, else ""
    usages: list[RawUsage] = Field(default_factory=list, max_length=3)
    no_usage_reason: str = ""    # filled when usages is empty (not a reaction meme, unreadable...)
    model: str
    prompt_version: str
    created_at: str = ""


# ---------------------------------------------------------------- canonical KG data

class Concept(_Strict):
    id: str = Field(pattern=CONCEPT_ID)
    type: ConceptType
    name: str = Field(min_length=1)
    name_en: str = ""
    aliases: list[str] = Field(default_factory=list)
    definition: str = ""
    expandable: bool = True      # False = over-broad root: never reached via BROADER expansion

    @model_validator(mode="after")
    def _prefix_matches_type(self):
        if concept_type_of(self.id) != self.type:
            raise ValueError(f"{self.id}: prefix does not match type {self.type}")
        return self


class Relation(_Strict):
    source_id: str = Field(pattern=CONCEPT_ID)
    relation: Literal["BROADER"] = "BROADER"
    target_id: str = Field(pattern=CONCEPT_ID)
    reason: str = ""
    origin: str = ""             # e.g. "llm:claude-opus-5-5/relations_v1", "human"
    review_status: ReviewStatus = "pending"


class Meme(_Strict):
    id: str = Field(pattern=MEME_ID)
    title: str = ""
    image_path: str
    local_context: str = ""
    global_context: str = ""
    meaning: str = ""
    cultural_context: str = ""
    source_url: str = ""


class Usage(_Strict):
    id: str = Field(pattern=USAGE_ID)
    meme_id: str = Field(pattern=MEME_ID)
    description: str = Field(min_length=1)
    situation_ids: list[str] = Field(default_factory=list)
    intent_ids: list[str] = Field(default_factory=list)
    emotion_ids: list[str] = Field(default_factory=list)
    target: Target = ""
    tone: str = ""
    evidence: str = ""
    raw_labels: dict[str, str] = Field(default_factory=dict)   # labels before canonicalisation
    review_status: ReviewStatus = "pending"

    @field_validator("situation_ids", "intent_ids", "emotion_ids")
    @classmethod
    def _ids_ok(cls, v: list[str]) -> list[str]:
        for cid in v:
            if not re.match(CONCEPT_ID, cid):
                raise ValueError(f"bad concept id {cid!r}")
        if len(set(v)) != len(v):
            raise ValueError(f"duplicate concept ids {v}")
        return v

    @model_validator(mode="after")
    def _facet_prefixes(self):
        for facet in FACETS:
            want = FACET_TO_TYPE[facet]
            for cid in getattr(self, f"{facet}_ids"):
                if concept_type_of(cid) != want:
                    raise ValueError(f"{self.id}: {cid} is not a {want}")
        if not self.id.startswith("U" + self.meme_id[1:] + "_"):
            raise ValueError(f"usage id {self.id} does not belong to {self.meme_id}")
        return self

    def concepts(self, facet: str) -> list[str]:
        return getattr(self, f"{facet}_ids")


# ---------------------------------------------------------------- online query / A->B interface

class QueryConcepts(BaseModel):
    """Structured query from LLM parsing (or concept linking)."""
    situation_ids: list[str] = Field(default_factory=list)
    intent_ids: list[str] = Field(default_factory=list)
    emotion_ids: list[str] = Field(default_factory=list)
    target: Optional[Target] = None
    tone: Optional[str] = None
    intent_status: Literal["explicit", "inferred", "unknown"] = "unknown"
    semantic_query: str = ""

    def concepts(self, facet: str) -> list[str]:
        return getattr(self, f"{facet}_ids")

    def active_facets(self) -> list[str]:
        return [f for f in FACETS if self.concepts(f)]


class KnowledgePath(BaseModel):
    nodes: list[str]
    edges: list[str]
    flat: bool = False   # True: B2 flat-tag evidence, may combine labels of different usages


class GraphHit(BaseModel):
    meme_id: str
    usage_id: str
    graph_score: float
    facet_scores: dict[str, float]
    knowledge_paths: list[KnowledgePath]
    target_mismatch: bool = False   # query target differs from the usage's target (score penalised)


class GraphResult(BaseModel):
    graph_available: bool
    results: list[GraphHit] = Field(default_factory=list)
