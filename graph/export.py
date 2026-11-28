"""Graph export: JSON (node-link), CSV (nodes / edges) and GraphML."""
from __future__ import annotations

import csv
import io
from pathlib import Path

import networkx as nx

NODE_FIELDS = ["id", "label", "kind", "role", "xref", "description", "brand_names", "atc_code"]
EDGE_FIELDS = ["source", "target", "relation", "label", "source_ids"]


def _clean(v):
    return "" if v is None else str(v)


def to_json(g: nx.MultiDiGraph) -> dict:
    nodes = [{"id": n, **{k: _clean(d.get(k)) for k in NODE_FIELDS if k != "id"}} for n, d in g.nodes(data=True)]
    edges = [{"source": u, "target": v, **{k: _clean(d.get(k)) for k in EDGE_FIELDS[2:]}}
             for u, v, d in g.edges(data=True)]
    return {"nodes": nodes, "edges": edges}


def nodes_csv(g: nx.MultiDiGraph) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=NODE_FIELDS)
    w.writeheader()
    w.writerows(to_json(g)["nodes"])
    return buf.getvalue()


def edges_csv(g: nx.MultiDiGraph) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=EDGE_FIELDS)
    w.writeheader()
    w.writerows(to_json(g)["edges"])
    return buf.getvalue()


def graphml(g: nx.MultiDiGraph) -> str:
    h = nx.MultiDiGraph()
    for n, d in g.nodes(data=True):
        h.add_node(n, **{k: _clean(v) for k, v in d.items()})
    for u, v, k, d in g.edges(keys=True, data=True):
        h.add_edge(u, v, key=k, **{kk: _clean(vv) for kk, vv in d.items()})
    return "\n".join(nx.generate_graphml(h))


def export_all(g: nx.MultiDiGraph, out_dir: str) -> list:
    import json
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = {"graph.json": json.dumps(to_json(g), indent=2), "nodes.csv": nodes_csv(g),
             "edges.csv": edges_csv(g), "graph.graphml": graphml(g)}
    for name, content in files.items():
        (out / name).write_text(content, encoding="utf-8")
    return sorted(files)
