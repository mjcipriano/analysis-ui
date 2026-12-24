"""HTTP endpoints for the native-format exports (logic in ``exports.py``).

Mount with ``app.include_router(router)``. Every endpoint is a POST with a
JSON body. Success: the file itself, with its media type and a
``Content-Disposition: attachment; filename="…"`` header. Failure: HTTP 400
with ``{"status": "error", "message": "…"}``.

    /api/export/data     {tables: [{name, columns}], format, name?}
                         format: xlsx | csv | tsv | pzfx | sav | dta | rds | parquet | json
    /api/export/results  {title, items: [{name, subtitle?, results: {elements, warnings}}], format, name?}
                         format: docx | xlsx | md | html
    /api/export/graph    {graph, data, format, dpi?, name?, options?: {slide: "16:9" | "4:3", native_chart: bool}}
                         format: pptx | xlsx
    /api/export/layout   {layout, format, dpi?, name?, options?: {slide: "figure" | "16:9" | "4:3"}}
                         format: pptx
    /api/export/bundle   {name, tables, results: [{name, subtitle?, results}], graphs: [{name, graph, data}],
                          layouts: [{name, layout}],
                          options: {image_format, dpi, data_format, editable_text, slide, include: {pptx, docx}}}
                         -> zip

The functions are synchronous (plain ``def``), so FastAPI runs them in its
thread pool.
"""
from __future__ import annotations

import logging
from typing import Any, Callable
from urllib.parse import quote

from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from . import exports
from .core.errors import AnalysisError

log = logging.getLogger("analysis_ui")
router = APIRouter(prefix="/api/export", tags=["export"])


class DataExport(BaseModel):
    tables: list[dict[str, Any]] = []
    format: str = "xlsx"
    name: str | None = None


class ResultsExport(BaseModel):
    title: str | None = None
    items: list[dict[str, Any]] = []
    format: str = "docx"
    name: str | None = None


class GraphExport(BaseModel):
    graph: dict[str, Any]
    data: dict[str, Any] | None = None
    format: str = "pptx"
    dpi: int = 300
    name: str | None = None
    options: dict[str, Any] | None = None


class LayoutExport(BaseModel):
    layout: dict[str, Any]
    format: str = "pptx"
    dpi: int = 300
    name: str | None = None
    options: dict[str, Any] | None = None


class BundleExport(BaseModel):
    name: str | None = None
    tables: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []
    graphs: list[dict[str, Any]] = []
    layouts: list[dict[str, Any]] = []
    options: dict[str, Any] | None = None


def _disposition(filename: str) -> str:
    """``attachment`` header with an ASCII fallback and the exact UTF-8 name."""
    ascii_name = filename.encode("ascii", "replace").decode("ascii").replace("?", "_").replace('"', "_").replace("\\", "_")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename, safe='')}"


def _send(make: Callable[[], exports.Exported]) -> Response:
    try:
        out = make()
    except AnalysisError as exc:
        return JSONResponse({"status": "error", "message": str(exc)}, status_code=400)
    except Exception as exc:
        log.exception("Export failed")
        return JSONResponse({"status": "error", "message": f"{type(exc).__name__}: {exc}"}, status_code=400)
    return Response(content=out.content, media_type=out.media_type,
                    headers={"Content-Disposition": _disposition(out.filename),
                             "Access-Control-Expose-Headers": "Content-Disposition"})


@router.post("/data")
def export_data(req: DataExport):
    """Data tables as Excel, CSV/TSV, Prism, SPSS, Stata, R, Parquet or JSON."""
    return _send(lambda: exports.export_data(req.tables, req.format, req.name))


@router.post("/results")
def export_results(req: ResultsExport):
    """Analysis results as a Word document, an Excel workbook, Markdown or HTML."""
    return _send(lambda: exports.export_results(req.title, req.items, req.format, req.name))


@router.post("/graph")
def export_graph(req: GraphExport):
    """One graph as a PowerPoint deck or an Excel workbook with a native, editable chart."""
    return _send(lambda: exports.export_graph(req.graph, req.data, req.format, req.dpi, req.name, req.options))


@router.post("/layout")
def export_layout(req: LayoutExport):
    """A multi-panel figure as one PowerPoint slide with separately movable panels."""
    return _send(lambda: exports.export_layout(req.layout, req.format, req.dpi, req.name, req.options))


@router.post("/bundle")
def export_bundle(req: BundleExport):
    """Data, results, graphs, figures and slides for a paper in one zip."""
    return _send(lambda: exports.export_bundle(req.name, req.tables, req.results, req.graphs, req.layouts, req.options))
