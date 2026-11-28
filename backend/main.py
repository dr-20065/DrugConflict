"""DrugConflict REST API.  Run:  uvicorn backend.main:app --reload   (docs at /docs)"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from graph import export
from services.engine import get_engine
from services.safety import DISCLAIMER

app = FastAPI(
    title="DrugConflict API", version="1.0.0",
    description="Educational drug-interaction knowledge-graph API. NOT medical advice. " + DISCLAIMER,
)
engine = get_engine()


class CheckRequest(BaseModel):
    drugs: List[str] = Field(..., min_length=2, max_length=10,
                             description="Generic names, brand names or drug ids (e.g. 'warfarin', 'Plavix').")


def _resolve(name: str) -> str:
    d = engine.resolve(name)
    if d is None:
        raise HTTPException(404, f"Unknown drug: {name}")
    return d


@app.get("/health")
def health():
    return {"status": "ok", **engine.stats()}


@app.get("/disclaimer")
def disclaimer():
    return {"disclaimer": DISCLAIMER}


@app.get("/drugs")
def list_drugs(q: Optional[str] = Query(None, description="Search generic, brand or ingredient name")):
    if q:
        ids = [d["drug_id"] for d in engine.repo.search_drugs(q)]
        return [engine.drugs[i] for i in ids]
    return list(engine.drugs.values())


@app.get("/drugs/{name}")
def drug_detail(name: str):
    did = _resolve(name)
    drug = engine.drugs[did]
    interactions = [engine.service._result(r) for pair, rows in engine.service.by_pair.items()
                    if did in pair for r in rows]
    return {"drug": drug, "profile": engine.kg.drug_profile(did), "documented_interactions": interactions,
            "sources": [engine.service.sources[s] for s in [drug.label_source]], "disclaimer": DISCLAIMER}


@app.post("/check")
def check(req: CheckRequest):
    try:
        return engine.check(req.drugs)
    except KeyError as e:
        raise HTTPException(404, f"Unknown drug: {e.args[0]}")


@app.get("/paths")
def paths(a: str, b: str, include_exploratory: bool = False, max_hops: int = Query(4, ge=2, le=6)):
    da, db = _resolve(a), _resolve(b)
    assessment = engine.service.assess_pair(da, db)
    result = {"status": assessment.status, "headline": assessment.headline, "mechanistic_paths": assessment.paths,
              "disclaimer": DISCLAIMER}
    if include_exploratory:
        result["exploratory_paths"] = engine.service.analyzer.exploratory_paths(da, db, max_hops)
    return result


@app.get("/explain")
def explain(a: str, b: str, use_llm: bool = False):
    _resolve(a), _resolve(b)
    text, generator = engine.explain_pair(a, b, use_llm)
    return {"explanation": text, "generator": generator}


@app.get("/graph")
def graph(center: Optional[str] = None, radius: int = Query(1, ge=0, le=3)):
    if center:
        sub = engine.kg.subgraph_around([_resolve(center)], radius)
        return export.to_json(sub)
    return export.to_json(engine.g)


@app.get("/graph/export")
def graph_export(format: str = Query("json", pattern="^(json|graphml|nodes_csv|edges_csv)$")):
    if format == "json":
        return export.to_json(engine.g)
    media = {"graphml": "application/xml", "nodes_csv": "text/csv", "edges_csv": "text/csv"}[format]
    body = {"graphml": export.graphml, "nodes_csv": export.nodes_csv, "edges_csv": export.edges_csv}[format](engine.g)
    return Response(body, media_type=media,
                    headers={"Content-Disposition": f"attachment; filename=drugconflict_{format}"})


@app.get("/interactions")
def interactions():
    return [engine.service._result(r) for r in engine.repo.interactions()]


@app.get("/sources")
def sources():
    return list(engine.service.sources.values())


@app.get("/sources/{source_id}")
def source(source_id: str):
    s = engine.service.sources.get(source_id)
    if not s:
        raise HTTPException(404, "Unknown source")
    return s
