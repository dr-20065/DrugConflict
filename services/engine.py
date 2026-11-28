"""Assembles repository, graph and services into one engine."""
from __future__ import annotations

from functools import lru_cache
from typing import Dict, List, Optional

from graph.builder import build_graph
from graph.knowledge_graph import KnowledgeGraph
from models.schemas import Drug
from services.explainer import explain
from services.interaction_service import InteractionService
from services.repository import Repository, split
from services.validation import validate_dataset


class DrugConflictEngine:
    def __init__(self, repo: Optional[Repository] = None):
        self.repo = repo or Repository()
        problems = validate_dataset(self.repo)
        if problems:
            raise ValueError("Dataset validation failed:\n" + "\n".join(problems))
        self.g = build_graph(self.repo)
        self.kg = KnowledgeGraph(self.g)
        self.service = InteractionService(self.repo, self.kg)
        self.drugs: Dict[str, Drug] = {}
        for d in self.repo.drugs():
            profile = self.kg.drug_profile(d["drug_id"])
            self.drugs[d["drug_id"]] = Drug(
                drug_id=d["drug_id"], generic_name=d["generic_name"], brand_names=split(d["brand_names"]),
                active_ingredient=d["active_ingredient"], atc_code=d["atc_code"], drug_classes=profile["classes"],
                label_source=d["label_source"])
        self._lookup: Dict[str, str] = {}
        for d in self.drugs.values():
            for name in [d.drug_id, d.generic_name, d.active_ingredient, *d.brand_names]:
                self._lookup[name.lower()] = d.drug_id

    def resolve(self, name: str) -> Optional[str]:
        """Resolve an id, generic name, ingredient or brand name to a drug id."""
        key = name.strip().lower()
        return self._lookup.get(key) or self._lookup.get(f"drug:{key}")

    def resolve_many(self, names: List[str]) -> List[str]:
        out = []
        for n in names:
            d = self.resolve(n)
            if d is None:
                raise KeyError(n)
            out.append(d)
        return out

    def check(self, names: List[str]):
        return self.service.check(self.resolve_many(names))

    def explain_pair(self, a: str, b: str, use_llm: bool = False):
        return explain(self.service.assess_pair(self.resolve(a), self.resolve(b)), use_llm)

    def stats(self) -> dict:
        kinds: Dict[str, int] = {}
        for _, d in self.g.nodes(data=True):
            kinds[d["kind"]] = kinds.get(d["kind"], 0) + 1
        return {"nodes": self.g.number_of_nodes(), "edges": self.g.number_of_edges(), "node_kinds": kinds,
                "drugs": len(self.drugs), "interactions": len(self.repo.interactions()),
                "sources": len(self.repo.sources())}


@lru_cache(maxsize=1)
def get_engine() -> DrugConflictEngine:
    return DrugConflictEngine()
