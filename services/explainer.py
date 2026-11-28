"""Evidence-grounded explanations.

Retrieval step: gather ONLY curated records (interactions, mechanistic paths, sources) for the pair.
Generation step: a deterministic template by default; optionally a local LLM (Ollama) that is
instructed to use only the retrieved context. No paid API is needed. Any LLM output containing
prescribing-style language is discarded and the template is used instead.
"""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Tuple

from models.schemas import PairAssessment
from services.safety import DISCLAIMER, STATUS_TEXT, lint


def retrieve_context(a: PairAssessment) -> dict:
    return {
        "pair": [a.drug_a_name, a.drug_b_name],
        "status": a.status,
        "status_meaning": STATUS_TEXT[a.status],
        "interactions": [
            {"id": i.interaction_id, "description": i.description, "mechanism": i.mechanism,
             "effects": i.effect_names, "severity": i.severity or "not graded in source",
             "evidence_status": i.evidence_status, "evidence_summary": i.evidence_summary,
             "sources": [s.source_id for s in i.sources], "limitations": i.limitations}
            for i in a.interactions],
        "mechanistic_hypotheses": [
            {"tier": p.tier_label, "path": p.text, "explanation": p.explanation, "sources": p.source_ids}
            for p in a.paths if p.pattern != "exploratory"][:8],
    }


def template_explanation(a: PairAssessment) -> str:
    lines = [f"**{a.drug_a_name} + {a.drug_b_name}** - {STATUS_TEXT[a.status]}", ""]
    for i in a.interactions:
        sev = i.severity or "not graded in the source"
        lines += [
            f"**Documented interaction ({i.interaction_id}).** {i.description}",
            f"**Mechanism.** {i.mechanism}",
            f"**Documented effect(s).** {', '.join(i.effect_names)}. Severity: {sev}.",
            f"**Evidence.** {i.evidence_summary} Sources: {', '.join(i.source_ids)}.",
            f"**Limitations.** {i.limitations}", ""]
    hypotheses = [p for p in a.paths if p.pattern != "exploratory" and p.tier <= 2]
    if hypotheses:
        lines.append("**Mechanistic connections found in the graph"
                     + (" (context for the documented interaction)" if a.interactions else " (hypotheses only)")
                     + ":**")
        lines += [f"- {p.text}  (sources: {', '.join(p.source_ids)})" for p in hypotheses[:6]]
        lines.append("These paths show *why* an interaction might occur; they require clinical evidence "
                     "before being treated as clinically significant.")
    elif not a.interactions:
        lines.append("No strong mechanistic connection was found. Absence from this small dataset says nothing "
                     "about real-world safety.")
    lines += ["", f"_{DISCLAIMER}_"]
    return "\n".join(lines)


def _llm(prompt: str) -> str:
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    model = os.environ.get("OLLAMA_MODEL", "llama3.2")
    req = urllib.request.Request(
        f"{host}/api/generate", data=json.dumps({"model": model, "prompt": prompt, "stream": False}).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["response"].strip()


def explain(a: PairAssessment, use_llm: bool = False) -> Tuple[str, str]:
    """Return (text, generator) where generator is 'template' or 'llm'."""
    if use_llm:
        ctx = json.dumps(retrieve_context(a), indent=2)
        prompt = (
            "You explain drug-interaction evidence for education. Use ONLY the facts in CONTEXT. Do not add "
            "facts, doses, or references. Never advise anyone to start, stop or change a medicine. Say clearly "
            "when something is only a hypothesis or absent from the dataset. Cite source ids in square brackets.\n"
            f"CONTEXT:\n{ctx}\n\nWrite a short plain-language explanation (max 150 words).")
        try:
            text = _llm(prompt)
            if text and not lint(text):
                return f"{text}\n\n_LLM-generated from retrieved records only. {DISCLAIMER}_", "llm"
        except Exception:
            pass
    return template_explanation(a), "template"
