"""Knowledge-graph construction from the repository."""
from __future__ import annotations

import networkx as nx

from services.repository import Repository, split

REL_LABELS = {
    "contains": "contains active ingredient", "belongs_to": "belongs to class", "inhibits": "inhibits",
    "induces": "induces", "activates": "activates", "antagonises": "antagonises",
    "metabolised_by": "is metabolised by", "transported_by": "is transported by", "may_cause": "may cause",
    "treats": "treats", "contraindicated_with": "contraindicated with", "participates_in": "participates in",
    "refers_to": "refers to", "participant_in": "participates in", "results_in": "documented to result in",
}
INVERSE_LABELS = {
    "contains": "is active ingredient of", "belongs_to": "includes", "inhibits": "is inhibited by",
    "induces": "is induced by", "activates": "is activated by", "antagonises": "is antagonised by",
    "metabolised_by": "metabolises", "transported_by": "transports", "may_cause": "may be caused by",
    "treats": "is treated by", "contraindicated_with": "is a contraindication of",
    "participates_in": "includes member", "refers_to": "is referred to by",
    "participant_in": "involves drug", "results_in": "is a documented result of",
}


def build_graph(repo: Repository) -> nx.MultiDiGraph:
    """Build a directed multigraph with typed nodes and sourced edges."""
    g = nx.MultiDiGraph()
    for d in repo.drugs():
        g.add_node(d["drug_id"], label=d["generic_name"], kind="drug", role="",
                   brand_names=d["brand_names"], atc_code=d["atc_code"], xref=f"ATC:{d['atc_code']}",
                   description=f"Active ingredient: {d['active_ingredient']}")
    for e in repo.entities():
        g.add_node(e["entity_id"], label=e["name"], kind=e["type"], role=e["role"], xref=e["xref"],
                   description=e["description"], brand_names="", atc_code="")
    for r in repo.relations():
        for end in (r["subject"], r["object"]):
            if end not in g:
                raise ValueError(f"relation references unknown node: {end}")
        g.add_edge(r["subject"], r["object"], key=r["relation"], relation=r["relation"],
                   label=REL_LABELS[r["relation"]], source_ids=r["source_ids"])
    for i in repo.interactions():
        node = f"interaction:{i['interaction_id']}"
        a, b = i["drug_a"], i["drug_b"]
        g.add_node(node, label=f"{g.nodes[a]['label']} + {g.nodes[b]['label']}", kind="interaction", role="",
                   xref=i["interaction_id"], description=i["description"], brand_names="", atc_code="",
                   evidence_status=i["evidence_status"], severity=i["severity"])
        for d in (a, b):
            g.add_edge(d, node, key="participant_in", relation="participant_in",
                       label=REL_LABELS["participant_in"], source_ids=i["source_ids"])
        for eff in split(i["effects"]):
            g.add_edge(node, eff, key="results_in", relation="results_in",
                       label=REL_LABELS["results_in"], source_ids=i["source_ids"])
    return g
