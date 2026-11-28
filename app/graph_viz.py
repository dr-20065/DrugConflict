"""PyVis rendering of knowledge-graph subgraphs (interactive, zoom/pan, directed labelled edges)."""
from __future__ import annotations

from typing import Iterable, Optional, Set, Tuple

import networkx as nx
from pyvis.network import Network

KIND_STYLE = {
    "drug": ("#0E7C7B", "dot", 26), "ingredient": ("#7FB7B5", "diamond", 14),
    "class": ("#5B8C5A", "box", 18), "enzyme": ("#D9822B", "square", 20),
    "protein": ("#7B5EA7", "triangle", 20), "pathway": ("#2F6DB5", "hexagon", 22),
    "effect": ("#B3261E", "triangleDown", 18), "disease": ("#8A949B", "ellipse", 16),
    "contraindication": ("#C2185B", "star", 18), "interaction": ("#1B1B1B", "diamond", 16),
}
LEGEND = {k: v[0] for k, v in KIND_STYLE.items()}
HIGHLIGHT = "#E11D48"

OPTIONS = """{
  "interaction": {"hover": true, "navigationButtons": true, "keyboard": true, "tooltipDelay": 120},
  "physics": {"solver": "forceAtlas2Based", "forceAtlas2Based": {"gravitationalConstant": -70, "springLength": 120},
              "stabilization": {"iterations": 180}},
  "edges": {"smooth": {"type": "dynamic"}, "font": {"size": 10, "align": "middle", "strokeWidth": 3}},
  "nodes": {"font": {"size": 13}}
}"""


def render_graph_html(g: nx.MultiDiGraph, highlight_edges: Optional[Iterable[Tuple[str, str, str]]] = None,
                      highlight_nodes: Optional[Iterable[str]] = None, height: int = 620,
                      hide_kinds: Optional[Set[str]] = None) -> str:
    hl_e = set(highlight_edges or [])
    hl_n = set(highlight_nodes or [])
    hide = hide_kinds or set()
    net = Network(height=f"{height}px", width="100%", directed=True, bgcolor="#FBFCFC", font_color="#12303A",
                  cdn_resources="in_line")
    shown = set()
    for n, d in g.nodes(data=True):
        if d["kind"] in hide and n not in hl_n:
            continue
        color, shape, size = KIND_STYLE.get(d["kind"], ("#999", "dot", 14))
        tip = f"{d['label']} ({d['kind']})"
        if d.get("xref"):
            tip += f"\n{d['xref']}"
        if d.get("brand_names"):
            tip += f"\nBrands: {d['brand_names'].replace(';', ', ')}"
        if d.get("description"):
            tip += f"\n{d['description']}"
        net.add_node(n, label=d["label"], title=tip, color={"background": color, "border": HIGHLIGHT if n in hl_n else color},
                     shape=shape, size=size + (8 if n in hl_n else 0), borderWidth=4 if n in hl_n else 1)
        shown.add(n)
    for u, v, k, d in g.edges(keys=True, data=True):
        if u in shown and v in shown:
            on = (u, v, d["relation"]) in hl_e
            net.add_edge(u, v, label=d["label"], title=f"{d['label']}\nsources: {d['source_ids']}", arrows="to",
                         color=HIGHLIGHT if on else "#9AA7AD", width=4 if on else 1)
    net.set_options(OPTIONS)
    return net.generate_html(notebook=False)
