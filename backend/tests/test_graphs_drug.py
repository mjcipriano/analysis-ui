"""Data preparation of the drug-discovery graphs (the engines themselves are
swept by test_graphs_mpl / _ggplot / _plotly through the gallery cases)."""
from pathlib import Path

import pytest

from analysis_ui import importer
from analysis_ui.core.errors import AnalysisError
from analysis_ui.graphs import GRAPHS, build_payload, render_graph

SAMPLES = Path(__file__).resolve().parents[1] / "analysis_ui" / "sample_data"


def sample(name):
    return {"columns": importer.read_file(f"{name}.csv", (SAMPLES / f"{name}.csv").read_bytes())[0]["columns"]}


def table(**cols):
    return {"columns": [{"name": k, "type": "nominal" if any(isinstance(x, str) for x in v) else "continuous",
                         "values": v} for k, v in cols.items()]}


def payload(graph, data, **options):
    return build_payload({"type": graph, "options": options}, data)


def test_spider_converts_raw_values_and_colours_by_best_change():
    data = table(t=[0, 1, 2, 0, 1, 2], id=["a"] * 3 + ["b"] * 3, size=[10, 6, 8, 20, 26, 28])
    p, _ = payload("spider", data, layout="long", time="t", subject="id", value="size", values="percent")
    lines = p["frames"]["lines"]
    assert lines["y"].tolist() == pytest.approx([0, -40, -20, 0, 30, 40])
    assert [k for k in p["computed"]["keys"]] == ["Best change ≥ +20 %", "Best change ≤ −30 %"]


def test_swimmer_orders_by_duration_and_checks_events():
    data = table(id=["a", "b", "c"], weeks=[5, 20, 11], resp=[2, None, 4])
    p, _ = payload("swimmer", data, subject="id", end="weeks", events=["resp"])
    assert p["computed"]["subjects"] == ["b", "c", "a"]
    assert [e["name"] for e in p["computed"]["events"]] == ["resp"]
    with pytest.raises(AnalysisError):
        payload("swimmer", table(id=[], weeks=[]), subject="id", end="weeks")


@pytest.mark.parametrize("value", ["response", "zip", "bliss", "hsa", "loewe"])
@pytest.mark.parametrize("graph", ["synergy_map", "synergy_surface"])
def test_every_synergy_quantity_draws(graph, value):
    options = {"layout": "long", "dose_a": "Drug A (µM)", "dose_b": "Drug B (µM)", "response": "Inhibition (%)",
               "replicate": "Replicate", "value": value}
    image, _ = render_graph({"type": graph, "options": options}, sample("synergy_matrix"), fmt="png", dpi=60)
    assert image[:4] == b"\x89PNG"


def test_surface_needs_a_block_of_doses():
    data = table(a=[0, 0, 1, 1], b=[0, 1, 0, 1], e=[0, 30, 40, 70])
    with pytest.raises(AnalysisError, match="two doses"):
        payload("synergy_surface", data, layout="long", dose_a="a", dose_b="b", response="e", value="bliss")


def test_new_graphs_are_registered():
    assert {"synergy_map", "synergy_surface", "spider", "swimmer"} <= set(GRAPHS)
