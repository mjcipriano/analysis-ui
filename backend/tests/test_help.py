"""The in-app help must be complete and consistent with the code."""
import json
from pathlib import Path

import pytest

from analysis_ui import help as H
from analysis_ui.core import registry
from analysis_ui.graphs import GRAPHS

registry.discover()
ANALYSES = {k: v for k, v in registry.ANALYSES.items() if not k.startswith("_")}
SAMPLES = {s["id"] for s in json.loads((Path(H.HERE).parent / "sample_data" / "index.json").read_text(encoding="utf-8"))}
REQUIRED = ["summary", "when", "data", "assumptions", "alternatives", "interpret", "pitfalls", "details", "options"]


def _check_options(owner, schema, overlay):
    by_name = {o["name"]: o for o in schema}
    for name, entry in overlay.items():
        assert name in by_name, f"{owner}: help for unknown option “{name}”"
        assert set(entry) <= {"help", "info", "choices"}, (owner, name, set(entry))
        if "choices" in entry:
            values = {c["value"] for c in by_name[name].get("choices", [])}
            assert set(entry["choices"]) <= values, f"{owner}.{name}: unknown choice values {set(entry['choices']) - values}"


@pytest.mark.parametrize("aid", sorted(ANALYSES))
def test_every_analysis_has_a_complete_guide(aid):
    g = H.analysis_guide(aid)
    assert g, f"no guide for analysis {aid} (backend/analysis_ui/help/analyses/{aid}.json)"
    for f in REQUIRED:
        assert g.get(f), f"{aid}: guide field “{f}” is missing or empty"
    assert set(g) <= set(H.GUIDE_FIELDS), f"{aid}: unknown guide fields {set(g) - set(H.GUIDE_FIELDS)}"
    assert 40 <= len(g["summary"]) <= 260 and len(g["when"]) >= 2 and len(g["interpret"]) >= 2
    for a in g["assumptions"]:
        assert a.get("text") and a.get("check"), f"{aid}: every assumption needs text and check"
    for alt in g["alternatives"]:
        assert alt["analysis"] in ANALYSES and alt["analysis"] != aid and alt.get("when"), (aid, alt)
    if g.get("sample"):
        assert g["sample"] in SAMPLES, (aid, g["sample"])
    _check_options(aid, ANALYSES[aid].options, g["options"])


@pytest.mark.parametrize("aid", sorted(ANALYSES))
def test_every_analysis_option_is_explained(aid):
    pub = ANALYSES[aid].public()
    assert pub["guide"] and "options" not in pub["guide"]
    for o in pub["options"]:
        assert o.get("help") or o.get("info"), f"{aid}: option “{o['name']}” ({o['label']}) has no help text"
        if o["type"] == "choice" and len(o["choices"]) > 1:
            missing = [c["value"] for c in o["choices"] if c["value"] not in (o.get("choice_help") or {})]
            assert not missing, f"{aid}.{o['name']}: choices without an explanation: {missing}"


@pytest.mark.parametrize("gid", sorted(GRAPHS))
def test_every_graph_type_has_a_guide_and_explained_options(gid):
    pub = GRAPHS[gid].public()
    g = pub["guide"]
    assert g, f"no guide for graph type {gid}"
    for f in ("summary", "when", "data", "tips"):
        assert g.get(f), f"{gid}: guide field “{f}” is missing or empty"
    raw = H.graph_guide(gid) or H.graph_guide(GRAPHS[gid].render_type)
    _check_options(gid, GRAPHS[gid].options, raw.get("options", {}))
    for o in pub["options"]:
        if o["type"] in ("group_colors", "annotations"):
            continue
        assert o.get("help") or o.get("info"), f"{gid}: option “{o['name']}” ({o['label']}) has no help text"


def test_glossary_and_chooser():
    terms = H.glossary()
    assert len(terms) >= 40
    names = set()
    for t in terms:
        assert t["term"] and 20 <= len(t["short"]) <= 240 and t.get("long"), t.get("term")
        assert t["term"].lower() not in names
        names.add(t["term"].lower())
    for t in terms:
        for s in t.get("see", []):
            assert s.lower() in names, f"glossary “{t['term']}” refers to unknown term “{s}”"
    ch = H.chooser()
    nodes = ch["nodes"]
    assert ch["start"] in nodes

    def walk(nid, seen):
        assert nid not in seen, f"chooser loops at {nid}"
        node = nodes[nid]
        assert node["question"] and len(node["options"]) >= 2
        for o in node["options"]:
            assert o["label"] and (("next" in o) != ("results" in o)), (nid, o.get("label"))
            if "next" in o:
                assert o["next"] in nodes, (nid, o["next"])
                walk(o["next"], seen | {nid})
            else:
                assert o["results"], (nid, o["label"])
                for r in o["results"]:
                    assert r["analysis"] in ANALYSES and r.get("why"), (nid, r)
    walk(ch["start"], set())
    recommended = {r["analysis"] for n in nodes.values() for o in n["options"] for r in o.get("results", [])}
    assert len(recommended) >= 35, f"the chooser reaches only {len(recommended)} analyses"


def test_catalog_carries_help():
    from fastapi.testclient import TestClient
    from analysis_ui.app import app
    cat = TestClient(app).get("/api/catalog").json()
    t = next(a for a in cat["analyses"] if a["id"] == "ttest_unpaired")
    assert t["guide"]["summary"] and any(o.get("choice_help") for o in t["options"])
    assert cat["glossary"] and cat["chooser"]["start"]
