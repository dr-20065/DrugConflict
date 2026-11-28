"""Dataset validation: referential integrity and evidence-quality rules."""
from __future__ import annotations

from typing import List

from graph.builder import REL_LABELS
from services.repository import Repository, split

ALLOWED_SEVERITY = {"", "contraindicated", "avoid", "major", "moderate", "minor"}
ALLOWED_EVIDENCE = {"label_documented", "label_contraindicated", "literature_supported"}
ALLOWED_MECH = {"pharmacokinetic", "pharmacodynamic", "mixed"}
ALLOWED_TYPES = {"drug", "ingredient", "class", "enzyme", "protein", "pathway", "effect", "disease",
                 "contraindication"}


def validate_dataset(repo: Repository) -> List[str]:
    """Return a list of human-readable problems (empty list = valid)."""
    errors: List[str] = []
    source_ids = {s["source_id"] for s in repo.sources()}
    drug_ids = {d["drug_id"] for d in repo.drugs()}
    ents = {e["entity_id"]: e for e in repo.entities()}
    nodes = drug_ids | set(ents)

    for s in repo.sources():
        if not s["url"].startswith("https://"):
            errors.append(f"source {s['source_id']}: url must be https")
        if not s["license"].strip():
            errors.append(f"source {s['source_id']}: missing license")
    for d in repo.drugs():
        if d["label_source"] not in source_ids:
            errors.append(f"drug {d['drug_id']}: unknown label_source")
    for eid, e in ents.items():
        if e["type"] not in ALLOWED_TYPES:
            errors.append(f"entity {eid}: bad type {e['type']}")
        if not eid.startswith(e["type"] + ":"):
            errors.append(f"entity {eid}: id prefix must match type")
    for r in repo.relations():
        for end in (r["subject"], r["object"]):
            if end not in nodes:
                errors.append(f"relation {r['subject']}-{r['relation']}->{r['object']}: unknown node {end}")
        if r["relation"] not in REL_LABELS:
            errors.append(f"relation: unknown type {r['relation']}")
        srcs = split(r["source_ids"])
        if not srcs:
            errors.append(f"relation {r['subject']}-{r['relation']}->{r['object']}: no source")
        errors += [f"relation {r['subject']}->{r['object']}: unknown source {x}" for x in srcs if x not in source_ids]
    seen_pairs = set()
    for i in repo.interactions():
        iid = i["interaction_id"]
        for d in (i["drug_a"], i["drug_b"]):
            if d not in drug_ids:
                errors.append(f"interaction {iid}: unknown drug {d}")
        if i["drug_a"] == i["drug_b"]:
            errors.append(f"interaction {iid}: drug paired with itself")
        pair = frozenset((i["drug_a"], i["drug_b"]))
        if pair in seen_pairs:
            errors.append(f"interaction {iid}: duplicate pair")
        seen_pairs.add(pair)
        srcs = split(i["source_ids"])
        if not srcs:
            errors.append(f"interaction {iid}: no sources (every claim must be traceable)")
        errors += [f"interaction {iid}: unknown source {x}" for x in srcs if x not in source_ids]
        if not i["mechanism"].strip():
            errors.append(f"interaction {iid}: missing mechanism")
        if not i["limitations"].strip():
            errors.append(f"interaction {iid}: missing limitations")
        if i["severity"] not in ALLOWED_SEVERITY:
            errors.append(f"interaction {iid}: bad severity {i['severity']}")
        if i["severity"] and not i["severity_basis"].strip():
            errors.append(f"interaction {iid}: severity given without severity_basis (source support required)")
        if i["evidence_status"] not in ALLOWED_EVIDENCE:
            errors.append(f"interaction {iid}: bad evidence_status")
        if i["mechanism_type"] not in ALLOWED_MECH:
            errors.append(f"interaction {iid}: bad mechanism_type")
        errors += [f"interaction {iid}: unknown effect {e}" for e in split(i["effects"]) if e not in ents]
    return errors
