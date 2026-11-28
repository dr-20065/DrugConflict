"""Multi-hop mechanistic path discovery (the 'Interaction Path Explorer').

Every path produced here is a HYPOTHESIS derived from graph structure.  Graph
proximity is never treated as proof of a clinical interaction.
"""
from __future__ import annotations

from itertools import islice
from typing import List, Optional

import networkx as nx

from graph.builder import INVERSE_LABELS, REL_LABELS
from graph.knowledge_graph import KnowledgeGraph
from models.schemas import MechanisticPath, PathStep
from services.repository import split

ACTIONS = {"inhibits", "activates", "antagonises", "induces"}
SUBSTRATE_REL = {"metabolised_by", "transported_by"}

TIERS = {
    1: "Tier 1 - shared metabolic enzyme/transporter with inhibition or induction",
    2: "Tier 2 - shared pharmacological target or pathway",
    3: "Tier 3 - weak association (shared class, adverse effect, contraindication or substrate)",
}
CAVEAT = (" This is a mechanistic hypothesis derived from graph structure and requires clinical evidence "
          "before it can be classified as a clinically significant interaction.")


class MultiHopAnalyzer:
    def __init__(self, kg: KnowledgeGraph):
        self.kg = kg

    # ------------------------------------------------------------ step helpers
    def _step(self, frm: str, to: str, edge_from: str, edge_to: str, relation: str) -> PathStep:
        forward = (frm, to) == (edge_from, edge_to)
        label = REL_LABELS[relation] if forward else INVERSE_LABELS[relation]
        return PathStep(source=frm, target=to, source_label=self.kg.label(frm), target_label=self.kg.label(to),
                        relation=relation, display_label=label, edge_from=edge_from, edge_to=edge_to,
                        source_ids=self.kg.edge_sources(edge_from, edge_to, relation))

    def _make(self, pattern: str, tier: int, title: str, nodes: List[str], edges: List[tuple],
              explanation: str) -> MechanisticPath:
        steps = [self._step(nodes[i], nodes[i + 1], *edges[i]) for i in range(len(edges))]
        text = self.kg.label(nodes[0]) + "".join(
            f" → {s.display_label} → {s.target_label}" for s in steps)
        src = sorted({x for s in steps for x in s.source_ids})
        return MechanisticPath(pattern=pattern, tier=tier, tier_label=TIERS[tier], title=title, nodes=nodes,
                               steps=steps, text=text, explanation=explanation + CAVEAT, source_ids=src)

    def _lab(self, n):
        return self.kg.label(n)

    # ------------------------------------------------------------ patterns
    def _pk(self, a: str, b: str) -> List[MechanisticPath]:
        """a inhibits/induces X; b is metabolised/transported by X (X is an enzyme/transporter)."""
        out = []
        for rel_a in ("inhibits", "induces"):
            for x in self.kg.out_targets(a, {rel_a}):
                if self.kg.role(x) != "pk":
                    continue
                for rel_b in SUBSTRATE_REL:
                    if x in self.kg.out_targets(b, {rel_b}):
                        verb = "raise" if rel_a == "inhibits" else "lower"
                        how = "metabolised" if rel_b == "metabolised_by" else "transported"
                        out.append(self._make(
                            f"pk_{rel_a}", 1,
                            f"{self._lab(a)} {rel_a} {self._lab(x)}, which handles {self._lab(b)}",
                            [a, x, b], [(a, x, rel_a), (b, x, rel_b)],
                            f"{self._lab(a)} is recorded as {rel_a.replace('inhibits', 'an inhibitor of').replace('induces', 'an inducer of')} "
                            f"{self._lab(x)}, and {self._lab(b)} is recorded as {how} via {self._lab(x)}. "
                            f"Such a relationship could {verb} exposure to {self._lab(b)}."))
        return out

    def _shared_substrate(self, a: str, b: str) -> List[MechanisticPath]:
        out = []
        for rel in SUBSTRATE_REL:
            for x in set(self.kg.out_targets(a, {rel})) & set(self.kg.out_targets(b, {rel})):
                out.append(self._make(
                    "shared_substrate", 3, f"Both drugs use {self._lab(x)}", [a, x, b],
                    [(a, x, rel), (b, x, rel)],
                    f"Both {self._lab(a)} and {self._lab(b)} are recorded as handled by {self._lab(x)}; "
                    f"they could compete for it, but no inhibition or induction is recorded here."))
        return out

    def _shared_target(self, a: str, b: str) -> List[MechanisticPath]:
        out = []
        ta = {x: r for r in ACTIONS for x in self.kg.out_targets(a, {r}) if self.kg.role(x) == "target"}
        tb = {x: r for r in ACTIONS for x in self.kg.out_targets(b, {r}) if self.kg.role(x) == "target"}
        for x in set(ta) & set(tb):
            out.append(self._make(
                "shared_target", 2, f"Both drugs act on {self._lab(x)}", [a, x, b],
                [(a, x, ta[x]), (b, x, tb[x])],
                f"{self._lab(a)} and {self._lab(b)} both act on {self._lab(x)}; their pharmacodynamic effects "
                f"could overlap, add together or interfere."))
        return out

    def _shared_pathway(self, a: str, b: str) -> List[MechanisticPath]:
        out = []
        for ra in ACTIONS:
            for t1 in self.kg.out_targets(a, {ra}):
                if self.kg.role(t1) != "target":
                    continue
                for pw in self.kg.out_targets(t1, {"participates_in"}):
                    for rb in ACTIONS:
                        for t2 in self.kg.out_targets(b, {rb}):
                            if t2 == t1 or self.kg.role(t2) != "target":
                                continue
                            if pw in self.kg.out_targets(t2, {"participates_in"}):
                                out.append(self._make(
                                    "shared_pathway", 2,
                                    f"Both drugs affect the pathway '{self._lab(pw)}'",
                                    [a, t1, pw, t2, b],
                                    [(a, t1, ra), (t1, pw, "participates_in"), (t2, pw, "participates_in"),
                                     (b, t2, rb)],
                                    f"{self._lab(a)} acts on {self._lab(t1)} and {self._lab(b)} acts on "
                                    f"{self._lab(t2)}; both targets participate in {self._lab(pw)}, so effects on "
                                    f"this pathway could combine."))
        return out

    def _shared_neighbor(self, a: str, b: str, rel: str, pattern: str, title: str, expl: str) -> List[MechanisticPath]:
        out = []
        for x in set(self.kg.out_targets(a, {rel})) & set(self.kg.out_targets(b, {rel})):
            out.append(self._make(pattern, 3, title.format(x=self._lab(x)), [a, x, b], [(a, x, rel), (b, x, rel)],
                                  expl.format(a=self._lab(a), b=self._lab(b), x=self._lab(x))))
        return out

    def analyse(self, a: str, b: str) -> List[MechanisticPath]:
        paths = self._pk(a, b) + self._pk(b, a) + self._shared_substrate(a, b) + self._shared_target(a, b)
        paths += self._shared_pathway(a, b)
        paths += self._shared_neighbor(
            a, b, "belongs_to", "shared_class", "Same drug class: {x}",
            "{a} and {b} both belong to '{x}'. Members of a class share pharmacology but are not necessarily interacting.")
        paths += self._shared_neighbor(
            a, b, "may_cause", "shared_effect", "Shared documented adverse effect: {x}",
            "{a} and {b} are both documented to be able to cause '{x}', so the effects could be additive.")
        paths += self._shared_neighbor(
            a, b, "contraindicated_with", "shared_contraindication", "Shared contraindication: {x}",
            "{a} and {b} share the contraindication '{x}'.")
        # de-duplicate by (pattern, nodes) and order strongest first
        seen, uniq = set(), []
        for p in paths:
            key = (p.pattern, tuple(p.nodes))
            if key not in seen:
                seen.add(key)
                uniq.append(p)
        return sorted(uniq, key=lambda p: (p.tier, p.pattern, p.text))

    # ------------------------------------------------------------ exploratory paths
    def exploratory_paths(self, a: str, b: str, max_hops: int = 4, limit: int = 12) -> List[MechanisticPath]:
        """Generic simple paths ignoring edge direction, excluding other drugs, interaction and ingredient nodes."""
        g = self.kg.g
        skip = {n for n, d in g.nodes(data=True)
                if d["kind"] in ("interaction", "ingredient") or (d["kind"] == "drug" and n not in (a, b))}
        und = nx.Graph()
        for u, v in g.edges():
            if u not in skip and v not in skip:
                und.add_edge(u, v)
        if a not in und or b not in und:
            return []
        raw = list(islice(nx.all_simple_paths(und, a, b, cutoff=max_hops), 2000))
        raw.sort(key=lambda p: (len(p), [self.kg.kind(n) == "class" for n in p].count(True)))
        out = []
        for nodes in raw[:limit]:
            edges = []
            for u, v in zip(nodes, nodes[1:]):
                if g.has_edge(u, v):
                    rel = next(iter(g[u][v]))
                    edges.append((u, v, rel))
                else:
                    rel = next(iter(g[v][u]))
                    edges.append((v, u, rel))
            out.append(self._make("exploratory", 3, f"{len(nodes) - 1}-hop path", nodes, edges,
                                  "Generic graph path shown for exploration only; path existence is not evidence."))
        return out
