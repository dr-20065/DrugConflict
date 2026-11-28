"""Query helpers over the NetworkX knowledge graph."""
from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Set

import networkx as nx

from services.repository import split


class KnowledgeGraph:
    def __init__(self, g: nx.MultiDiGraph):
        self.g = g

    def label(self, n: str) -> str:
        return self.g.nodes[n]["label"]

    def kind(self, n: str) -> str:
        return self.g.nodes[n]["kind"]

    def role(self, n: str) -> str:
        return self.g.nodes[n].get("role", "")

    def out_targets(self, n: str, relations: Iterable[str]) -> Dict[str, dict]:
        rels = set(relations)
        return {v: d for _, v, d in self.g.out_edges(n, data=True) if d["relation"] in rels}

    def edge_sources(self, u: str, v: str, relation: str) -> List[str]:
        d = self.g.get_edge_data(u, v, key=relation) or {}
        return split(d.get("source_ids", ""))

    def neighbors(self, n: str) -> List[dict]:
        """All incident edges with direction, for the node inspector."""
        rows = []
        for _, v, d in self.g.out_edges(n, data=True):
            rows.append(dict(direction="out", relation=d["label"], other=v, other_label=self.label(v),
                             other_kind=self.kind(v), source_ids=d["source_ids"]))
        for u, _, d in self.g.in_edges(n, data=True):
            rows.append(dict(direction="in", relation=d["label"], other=u, other_label=self.label(u),
                             other_kind=self.kind(u), source_ids=d["source_ids"]))
        return rows

    def subgraph_around(self, centers: Iterable[str], radius: int = 1, kinds: Optional[Set[str]] = None,
                        max_nodes: int = 400) -> nx.MultiDiGraph:
        """Ego-network union around the centres, optionally filtered by node kind (centres always kept)."""
        centers = [c for c in centers if c in self.g]
        und = self.g.to_undirected(as_view=True)
        keep: Set[str] = set(centers)
        frontier = set(centers)
        for _ in range(radius):
            nxt: Set[str] = set()
            for n in frontier:
                for m in und.neighbors(n):
                    if kinds is None or self.kind(m) in kinds or m in centers:
                        nxt.add(m)
            keep |= nxt
            frontier = nxt
            if len(keep) > max_nodes:
                break
        return self.g.subgraph(list(keep)[:max_nodes]).copy()

    def drug_profile(self, drug: str) -> dict:
        def names(rels, kind=None):
            return sorted(self.label(v) for v in self.out_targets(drug, rels)
                          if kind is None or self.kind(v) == kind)

        return dict(
            classes=names({"belongs_to"}),
            ingredients=names({"contains"}),
            metabolised_by=names({"metabolised_by", }, None),
            inhibits=names({"inhibits"}),
            induces=names({"induces"}),
            targets=names({"activates", "antagonises"}) + [
                self.label(v) for v in self.out_targets(drug, {"inhibits"}) if self.role(v) == "target"],
            adverse_effects=names({"may_cause"}),
            indications=names({"treats"}),
            contraindications=names({"contraindicated_with"}),
        )
