"""DrugConflict - Streamlit frontend.  Run:  streamlit run app/streamlit_app.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from app.graph_viz import KIND_STYLE, LEGEND, render_graph_html
from graph import export
from services.engine import get_engine
from services.safety import DISCLAIMER, STATUS_TEXT

st.set_page_config(page_title="DrugConflict", page_icon="⚕️", layout="wide")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=Source+Serif+4:wght@600;700&display=swap');
html, body, [class*="css"] { font-family: 'IBM Plex Sans', system-ui, sans-serif; }
h1, h2, h3 { font-family: 'Source Serif 4', Georgia, serif; letter-spacing: -0.01em; color: #12303A; }
.dc-banner { border-left: 5px solid #B7791F; background: #FFF8E6; padding: .7rem 1rem; border-radius: 4px; font-size: .88rem; }
.dc-badge { display: inline-block; padding: .15rem .7rem; border-radius: 999px; color: #fff; font-weight: 600; font-size: .82rem; }
.dc-known { background: #A4262C; } .dc-potential { background: #B7791F; } .dc-unknown { background: #5F6F78; }
.dc-card { border: 1px solid #D5DEDD; border-left-width: 6px; background: #fff; border-radius: 6px; padding: .8rem 1.1rem; margin: .6rem 0; }
.dc-card.known { border-left-color: #A4262C; } .dc-card.potential { border-left-color: #B7791F; } .dc-card.unknown { border-left-color: #5F6F78; }
.dc-path { font-family: 'IBM Plex Sans', sans-serif; background: #F0F5F5; border-radius: 4px; padding: .45rem .7rem; margin: .25rem 0; font-size: .9rem; }
.dc-legend span { display:inline-block; margin-right:.9rem; font-size:.82rem; }
.dc-dot { display:inline-block; width:.7rem; height:.7rem; border-radius:50%; margin-right:.3rem; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


@st.cache_resource
def engine():
    return get_engine()


E = engine()
PAGES = ["Home Dashboard", "Drug Interaction Checker", "Knowledge Graph Explorer", "Multi-Hop Path Explorer",
         "Drug Information", "Evidence and References", "About the Project"]


def badge(status: str) -> str:
    text = {"known": "Documented", "potential": "Potential (hypothesis)", "unknown": "Unknown"}[status]
    return f'<span class="dc-badge dc-{status}">{text}</span>'


def drug_label(did: str) -> str:
    d = E.drugs[did]
    brands = f" ({', '.join(d.brand_names)})" if d.brand_names else ""
    return f"{d.generic_name}{brands}"


def table(data, **kw):
    """st.dataframe with forward/backward-compatible full-width behaviour."""
    try:
        st.dataframe(data, hide_index=True, width="stretch", **kw)
    except TypeError:
        st.dataframe(data, hide_index=True, use_container_width=True, **kw)


def show_graph(g, hl_edges=(), hl_nodes=(), height=620, hide=None):
    html = render_graph_html(g, hl_edges, hl_nodes, height, hide)  # built only from curated data, never user text
    if hasattr(st, "iframe"):
        st.iframe(html, height=height + 10)
    else:
        components.html(html, height=height + 10, scrolling=False)
    st.markdown('<div class="dc-legend">' + "".join(
        f'<span><i class="dc-dot" style="background:{c}"></i>{k}</span>' for k, c in LEGEND.items()) + "</div>",
        unsafe_allow_html=True)


def path_edges(paths):
    edges, nodes = set(), set()
    for p in paths:
        nodes |= set(p.nodes)
        edges |= {(s.edge_from, s.edge_to, s.relation) for s in p.steps}
    return edges, nodes


def render_paths(paths, key):
    for p in paths:
        st.markdown(f'<div class="dc-path"><b>{p.title}</b><br>{p.text}</div>', unsafe_allow_html=True)
        with st.expander("Why this path? (explanation, sources)"):
            st.write(p.explanation)
            st.caption("Sources: " + ", ".join(p.source_ids))


def render_interaction(i):
    sev = i.severity or "Not graded in source"
    st.markdown(f"**{i.description}**")
    st.markdown(f"**Mechanism ({i.mechanism_type}):** {i.mechanism}")
    st.markdown(f"**Documented effect(s):** {', '.join(i.effect_names)}  \n**Severity:** {sev}"
                + (f" - _{i.severity_basis}_" if i.severity_basis else ""))
    st.markdown(f"**Evidence status:** `{i.evidence_status}` - {i.evidence_summary}")
    st.markdown("**References:** " + "; ".join(f"[{s.source_id}]({s.url})" for s in i.sources))
    st.caption(f"Limitations: {i.limitations}")


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("## ⚕️ DrugConflict")
    st.caption("Explainable drug-interaction knowledge graph")
    page = st.radio("Navigate", PAGES, label_visibility="collapsed")
    st.markdown(f'<div class="dc-banner"><b>Educational prototype.</b> Not medical advice. '
                f'Never start, stop or change medicine based on this tool.</div>', unsafe_allow_html=True)
    st.caption("No personal data is collected or stored; selections live only in your browser session.")

drug_ids = list(E.drugs)

# ------------------------------------------------------------------ pages
if page == "Home Dashboard":
    st.title("Why might two medicines conflict?")
    st.write("DrugConflict does not just return a warning. It shows the biological connections behind a documented "
             "interaction - and surfaces mechanistic hypotheses clearly labelled as such.")
    s = E.stats()
    c = st.columns(5)
    for col, (label, val) in zip(c, [("Drugs", s["drugs"]), ("Documented interactions", s["interactions"]),
                                     ("Graph nodes", s["nodes"]), ("Graph edges", s["edges"]),
                                     ("Sources", s["sources"])]):
        col.metric(label, val)
    st.subheader("Three result states")
    for status in ("known", "potential", "unknown"):
        st.markdown(f'<div class="dc-card {status}">{badge(status)} &nbsp; {STATUS_TEXT[status]}</div>',
                    unsafe_allow_html=True)
    st.subheader("Try an example")
    ex = {"Clopidogrel + omeprazole": ["drug:clopidogrel", "drug:omeprazole"],
          "Fluoxetine + metoprolol (hypothesis)": ["drug:fluoxetine", "drug:metoprolol"],
          "Sildenafil + nitroglycerin": ["drug:sildenafil", "drug:nitroglycerin"],
          "Digoxin + amiodarone": ["drug:digoxin", "drug:amiodarone"]}
    pick = st.selectbox("Example combinations", list(ex))
    res = E.service.check(ex[pick])
    pair = res.pairs[0]
    st.markdown(f'{badge(pair.status)} &nbsp; **{pair.drug_a_name} + {pair.drug_b_name}**', unsafe_allow_html=True)
    ed, nd = path_edges([p for p in pair.paths if p.tier <= 2])
    sub = E.kg.subgraph_around(ex[pick], 1, {"enzyme", "protein", "pathway", "effect", "interaction"})
    show_graph(sub, ed, nd, 480, {"ingredient", "disease"})
    st.info(DISCLAIMER)

elif page == "Drug Interaction Checker":
    st.title("Drug Interaction Checker")
    sel = st.multiselect("Search and select two or more medicines (generic or brand name)", drug_ids,
                         format_func=drug_label, placeholder="Start typing, e.g. Coumadin, Plavix...")
    if len(sel) < 2:
        st.info("Select at least two medicines to check.")
    else:
        res = E.service.check(sel)
        c1, c2, c3 = st.columns(3)
        c1.metric("Documented", res.counts["known"])
        c2.metric("Potential (hypothesis)", res.counts["potential"])
        c3.metric("Unknown / not in dataset", res.counts["unknown"])
        order = {"known": 0, "potential": 1, "unknown": 2}
        for p in sorted(res.pairs, key=lambda p: order[p.status]):
            st.markdown(f'<div class="dc-card {p.status}">{badge(p.status)} &nbsp; '
                        f'<b>{p.drug_a_name} + {p.drug_b_name}</b><br><small>{p.headline}</small></div>',
                        unsafe_allow_html=True)
            for i in p.interactions:
                with st.expander(f"Evidence: {i.interaction_id} - {', '.join(i.effect_names)}", expanded=True):
                    render_interaction(i)
            strong = [x for x in p.paths if x.tier <= 2]
            if strong:
                with st.expander(f"Interaction Path Explorer: {len(strong)} mechanistic connection(s)",
                                 expanded=p.status == "potential"):
                    st.caption("Mechanistic connections require clinical evidence; graph proximity is not proof.")
                    render_paths(strong, f"{p.drug_a}{p.drug_b}")
            with st.expander("Plain-language explanation"):
                text, gen = E.explain_pair(p.drug_a, p.drug_b, use_llm=False)
                st.markdown(text)
        st.subheader("Graph of the selected medicines")
        allp = [x for p in res.pairs for x in p.paths if x.tier <= 2]
        ed, nd = path_edges(allp)
        sub = E.g.subgraph(set(sel) | nd | {n for p in res.pairs for i in p.interactions
                                           for n in [f"interaction:{i.interaction_id}"]}
                           | {e for p in res.pairs for i in p.interactions for e in i.effects}).copy()
        show_graph(sub, ed, nd, 560)
        st.download_button("Download result (JSON)", res.model_dump_json(indent=2), "drugconflict_check.json")
    st.caption(DISCLAIMER)

elif page == "Knowledge Graph Explorer":
    st.title("Knowledge Graph Explorer")
    c1, c2, c3 = st.columns([2, 1, 2])
    centers = c1.multiselect("Centre on medicine(s)", drug_ids, default=["drug:warfarin"], format_func=drug_label)
    radius = c2.slider("Radius (hops)", 1, 3, 1)
    all_kinds = sorted(KIND_STYLE)
    kinds = c3.multiselect("Show entity types", all_kinds,
                           default=[k for k in all_kinds if k not in ("ingredient", "disease")])
    if centers:
        sub = E.kg.subgraph_around(centers, radius, set(kinds))
        st.caption(f"{sub.number_of_nodes()} nodes, {sub.number_of_edges()} edges. Drag to move, scroll to zoom, hover for details.")
        show_graph(sub, height=640, hide=set(all_kinds) - set(kinds))
        node = st.selectbox("Inspect a node", list(sub.nodes), format_func=lambda n: f"{sub.nodes[n]['label']} ({sub.nodes[n]['kind']})")
        nd = E.g.nodes[node]
        st.markdown(f"### {nd['label']}  \n`{nd['kind']}` {nd.get('xref', '')}  \n{nd.get('description', '')}")
        rows = E.kg.neighbors(node)
        if rows:
            table(pd.DataFrame(rows)[["direction", "relation", "other_label", "other_kind", "source_ids"]])
        st.subheader("Export")
        d1, d2, d3, d4 = st.columns(4)
        d1.download_button("JSON", json.dumps(export.to_json(sub), indent=2), "drugconflict_graph.json")
        d2.download_button("Nodes CSV", export.nodes_csv(sub), "drugconflict_nodes.csv")
        d3.download_button("Edges CSV", export.edges_csv(sub), "drugconflict_edges.csv")
        d4.download_button("GraphML", export.graphml(sub), "drugconflict_graph.graphml")
    else:
        st.info("Choose a medicine to start exploring.")

elif page == "Multi-Hop Path Explorer":
    st.title("Multi-Hop Path Explorer")
    st.caption("Experimental. Finds indirect mechanistic connections between two medicines. "
               "These are hypotheses, not confirmed clinical interactions.")
    c1, c2 = st.columns(2)
    a = c1.selectbox("Medicine A", drug_ids, index=drug_ids.index("drug:fluoxetine"), format_func=drug_label)
    b = c2.selectbox("Medicine B", drug_ids, index=drug_ids.index("drug:metoprolol"), format_func=drug_label)
    if a == b:
        st.warning("Choose two different medicines.")
    else:
        pair = E.service.assess_pair(a, b)
        st.markdown(f'{badge(pair.status)} &nbsp; {pair.headline}', unsafe_allow_html=True)
        for t in (1, 2, 3):
            tp = [p for p in pair.paths if p.tier == t]
            if tp:
                st.markdown(f"#### {tp[0].tier_label}")
                render_paths(tp, f"t{t}")
        if not pair.paths:
            st.info("No typed mechanistic path found.")
        with st.expander("Exploratory graph paths (generic, up to N hops)"):
            hops = st.slider("Maximum hops", 2, 5, 4)
            ex = E.service.analyzer.exploratory_paths(a, b, hops, 12)
            for p in ex:
                st.markdown(f'<div class="dc-path">{p.text}</div>', unsafe_allow_html=True)
            st.caption("Path existence is not evidence.")
        shown = [p for p in pair.paths if p.tier <= 2] or pair.paths[:3]
        ed, nd = path_edges(shown)
        if nd:
            sub = E.g.subgraph(nd | {a, b}).copy()
            st.subheader("Highlighted path graph")
            show_graph(sub, ed, nd | {a, b}, 520)

elif page == "Drug Information":
    st.title("Drug Information")
    did = st.selectbox("Medicine", drug_ids, format_func=drug_label)
    d, prof = E.drugs[did], E.kg.drug_profile(did)
    st.header(d.generic_name)
    c1, c2 = st.columns(2)
    c1.markdown(f"**Brand names:** {', '.join(d.brand_names) or 'n/a'}  \n**Active ingredient:** {d.active_ingredient}  \n"
                f"**ATC code:** {d.atc_code}  \n**Drug class:** {', '.join(prof['classes'])}")
    c2.markdown(f"**Indications (label):** {', '.join(prof['indications'])}  \n"
                f"**Contraindications recorded:** {', '.join(prof['contraindications']) or 'none recorded'}")
    st.subheader("Metabolic enzymes and transporters")
    st.markdown(f"- Metabolised / transported by: {', '.join(prof['metabolised_by']) or '-'}\n"
                f"- Inhibits: {', '.join(prof['inhibits']) or '-'}\n- Induces: {', '.join(prof['induces']) or '-'}")
    st.subheader("Documented adverse effects (recorded from labelling)")
    st.write(", ".join(prof["adverse_effects"]) or "none recorded")
    st.subheader("Documented interactions in the dataset")
    rows = []
    for pair_key, recs in E.service.by_pair.items():
        if did in pair_key:
            other = next(x for x in pair_key if x != did)
            for r in recs:
                rows.append({"With": E.drugs[other].generic_name, "Effect": "; ".join(E.kg.label(e) for e in r["effects"].split(";")),
                             "Severity (if in source)": r["severity"] or "not graded", "Sources": r["source_ids"]})
    if rows:
        table(pd.DataFrame(rows))
    else:
        st.info("No documented interactions for this medicine in the sample dataset (this is not evidence of safety).")
    src = E.service.sources[d.label_source]
    st.markdown(f"**Reference:** [{src.title}]({src.url})")
    show_graph(E.kg.subgraph_around([did], 1, {"class", "enzyme", "protein", "effect", "interaction"}), height=480)

elif page == "Evidence and References":
    st.title("Evidence and References")
    st.write("Every relation and interaction carries source ids. Source links are landing/search pages - "
             "open the current label and confirm the cited section.")
    table(pd.DataFrame([s.model_dump() for s in E.service.sources.values()])
          [["source_id", "publisher", "kind", "license", "verification_status", "url"]],
          column_config={"url": st.column_config.LinkColumn("url")})
    st.subheader("Interaction evidence table")
    table(pd.DataFrame([{
        "id": r["interaction_id"], "drug A": E.kg.label(r["drug_a"]), "drug B": E.kg.label(r["drug_b"]),
        "mechanism type": r["mechanism_type"], "evidence status": r["evidence_status"],
        "severity": r["severity"] or "not graded", "sources": r["source_ids"]} for r in E.repo.interactions()]))
    st.warning("Verification status 'transcribed_requires_manual_verification' means records were hand-transcribed "
               "from public labelling and must be checked by a qualified reviewer before any reuse.")

else:
    st.title("About the Project")
    st.markdown("""
**DrugConflict** is an open-source, educational biomedical knowledge-graph prototype.

**How it works.** Curated records (drugs, enzymes, targets, pathways, adverse effects, documented interactions)
become a directed graph. A documented interaction is shown with its mechanism and sources. A multi-hop analyser
then searches for *mechanistic* connections - for example `Drug A → inhibits → CYP2D6 → metabolises → Drug B` -
and labels them as hypotheses.

**What it is not.** It is not a clinical decision tool and gives no personalised advice, dosing or instructions to
change medicines. Graph proximity is never proof of a clinical interaction, and an 'unknown' result is never a
safety statement.

**Privacy.** No accounts, no storage of selections, no analytics.

**Licence.** Code: MIT. Sample data: see `docs/DATASETS.md`.
""")
    st.code("""Streamlit UI ─┐
              ├─> DrugConflictEngine ─> KnowledgeGraph (NetworkX) ─> MultiHopAnalyzer
FastAPI API  ─┘          │                       ▲
                         └─> Repository (SQLite ← CSV seed data + source ids)""", language="text")
    st.info(DISCLAIMER)
