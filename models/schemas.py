"""Pydantic data models shared by the API, services and UI."""
from __future__ import annotations

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

Status = Literal["known", "potential", "unknown"]


class Source(BaseModel):
    source_id: str
    title: str
    publisher: str
    url: str
    license: str
    kind: str
    verification_status: str
    notes: str = ""


class Drug(BaseModel):
    drug_id: str
    generic_name: str
    brand_names: List[str] = Field(default_factory=list)
    active_ingredient: str
    atc_code: str = ""
    drug_classes: List[str] = Field(default_factory=list)
    label_source: str = ""


class InteractionRecord(BaseModel):
    interaction_id: str
    drug_a: str
    drug_b: str
    mechanism_type: str
    description: str
    mechanism: str
    effects: List[str]
    severity: Optional[str] = None
    severity_basis: str = ""
    evidence_status: str
    evidence_summary: str
    source_ids: List[str]
    limitations: str


class InteractionResult(InteractionRecord):
    effect_names: List[str] = Field(default_factory=list)
    sources: List[Source] = Field(default_factory=list)


class PathStep(BaseModel):
    source: str
    target: str
    source_label: str
    target_label: str
    relation: str
    display_label: str
    edge_from: str  # actual direction of the stored graph edge
    edge_to: str
    source_ids: List[str] = Field(default_factory=list)


class MechanisticPath(BaseModel):
    pattern: str
    tier: int
    tier_label: str
    title: str
    nodes: List[str]
    steps: List[PathStep]
    text: str
    explanation: str
    source_ids: List[str]
    requires_clinical_evidence: bool = True


class PairAssessment(BaseModel):
    drug_a: str
    drug_b: str
    drug_a_name: str
    drug_b_name: str
    status: Status
    headline: str
    interactions: List[InteractionResult] = Field(default_factory=list)
    paths: List[MechanisticPath] = Field(default_factory=list)


class CheckResponse(BaseModel):
    drugs: List[str]
    pairs: List[PairAssessment]
    counts: Dict[str, int]
    disclaimer: str
