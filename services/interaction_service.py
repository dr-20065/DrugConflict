"""Curated interaction matching and pair assessment."""
from __future__ import annotations

from itertools import combinations
from typing import Dict, List

from graph.knowledge_graph import KnowledgeGraph
from graph.multihop import MultiHopAnalyzer
from models.schemas import CheckResponse, InteractionResult, PairAssessment, Source
from services.repository import Repository, split
from services.safety import DISCLAIMER

HEADLINES = {
    "known": "Documented interaction found in the curated dataset.",
    "potential": "No curated interaction record. Mechanistic connection(s) found - hypothesis only, not confirmed.",
    "unknown": ("No curated interaction record and no strong mechanistic connection in this dataset. "
                "This is NOT evidence that the combination is safe."),
}


class InteractionService:
    def __init__(self, repo: Repository, kg: KnowledgeGraph):
        self.repo, self.kg = repo, kg
        self.analyzer = MultiHopAnalyzer(kg)
        self.sources: Dict[str, Source] = {s["source_id"]: Source(**s) for s in repo.sources()}
        self.by_pair: Dict[frozenset, List[dict]] = {}
        for i in repo.interactions():
            self.by_pair.setdefault(frozenset((i["drug_a"], i["drug_b"])), []).append(i)

    def _result(self, row: dict) -> InteractionResult:
        data = dict(row, effects=split(row["effects"]), source_ids=split(row["source_ids"]),
                    severity=row["severity"] or None)
        return InteractionResult(**data, effect_names=[self.kg.label(e) for e in data["effects"]],
                                 sources=[self.sources[s] for s in data["source_ids"]])

    def assess_pair(self, a: str, b: str) -> PairAssessment:
        records = [self._result(r) for r in self.by_pair.get(frozenset((a, b)), [])]
        paths = self.analyzer.analyse(a, b)
        if records:
            status = "known"
        elif any(p.tier <= 2 for p in paths):
            status = "potential"
        else:
            status = "unknown"
        return PairAssessment(drug_a=a, drug_b=b, drug_a_name=self.kg.label(a), drug_b_name=self.kg.label(b),
                              status=status, headline=HEADLINES[status], interactions=records, paths=paths)

    def check(self, drug_ids: List[str]) -> CheckResponse:
        unique = list(dict.fromkeys(drug_ids))
        pairs = [self.assess_pair(a, b) for a, b in combinations(unique, 2)]
        counts = {s: sum(1 for p in pairs if p.status == s) for s in ("known", "potential", "unknown")}
        return CheckResponse(drugs=unique, pairs=pairs, counts=counts, disclaimer=DISCLAIMER)
