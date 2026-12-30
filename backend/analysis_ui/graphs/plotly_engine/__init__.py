"""Plotly drawing engine: interactive graphs (hover values, zoom / pan, click
a legend entry to hide a series) from the same payload as the other engines.

    figure(payload) -> dict     JSON-serialisable Plotly figure {"data", "layout", "config"}
    render(payload) -> bytes    static image (svg | png | pdf | jpg | tiff) through kaleido

``payload`` is produced by :func:`analysis_ui.graphs.registry.build_payload`
(the ``_prep_*`` docstrings in ``graphs/types.py`` are the per-type contract).
The engine only draws: every number on the canvas comes from the payload.
The matplotlib engine is the behavioural reference; the drawers here are
ports of its modules and keep their structure.

Modules
-------
base         ``Plot``: theme, pixel layout, axes and scales, legend, facets,
             significance brackets, point labels, annotations -> figure dict
categorical  column_* / box / violin / raincloud / before_after / grouped_* /
             interaction_line (shared "cell" model)
xy           xy (scatter, line, dose–response, bubble)
distribution histogram, density (+ ridgeline), qq, ecdf
survival     Kaplan–Meier curves with risk table
parts        pie / donut, count_bar
matrix       heatmap (+ correlation matrix)
special      bland_altman, roc, volcano, forest, waterfall
modern       superplot, estimation_plot, venn, upset, dot_matrix
export       static images through a persistent kaleido (headless Chrome) server
"""
from __future__ import annotations

from ...core.errors import AnalysisError
from . import categorical, distribution, matrix, modern, parts, special, survival, xy
from .base import Plot
from .export import FORMATS, to_image

DRAWERS: dict = {}
from . import extra  # noqa: E402  (rose, ma_plot, manhattan, flow_diagram)
from . import drug  # noqa: E402  (synergy surface, spider, swimmer)
for _mod in (categorical, xy, distribution, survival, parts, matrix, special, modern, extra, drug):
    DRAWERS.update(_mod.DRAWERS)


def figure(payload: dict) -> dict:
    """Build the Plotly figure for one graph. Pure Python, no browser needed."""
    draw = DRAWERS.get(payload.get("type"))
    if draw is None:
        raise AnalysisError(f"The Plotly engine cannot draw “{payload.get('type')}”.")
    p = Plot(payload)
    if p.full_computed.get("facets"):
        p.draw_facets(draw)
    else:
        draw(p)
    return p.finish()


def render(payload: dict) -> bytes:
    """Static image of the figure in ``payload["format"]`` at ``payload["dpi"]``."""
    fmt = str(payload.get("format") or "svg").lower()
    if fmt not in FORMATS:
        raise AnalysisError(f"Unsupported image format: {payload.get('format')}")
    fig = figure(payload)
    return to_image(fig, fmt, int(payload.get("dpi") or 300),
                    opaque=payload["options"]["_theme"].get("bg") or "#FFFFFF")
