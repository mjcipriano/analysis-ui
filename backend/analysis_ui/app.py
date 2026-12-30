"""HTTP API (FastAPI) and static hosting of the web app."""
from __future__ import annotations

import base64
import io
import json
import logging
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__, adjust, ai, figure_templates, figures, importer, layouts, my_icons, transforms
from . import help as help_content
from .agent_bridge import bridge, event_stream
from .claude_api import router as _claude_router
from .core import registry
from .core.curvefit import MODELS
from .core.errors import AnalysisError
from .core.rbridge import pool, r_info
from .graphs import GRAPHS, registry as graph_registry, style
from .security import OriginGuard, allowed_origins

log = logging.getLogger("analysis_ui")
HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
SAMPLES = HERE / "sample_data"

registry.discover()

try:        # native-format exports (Excel, PowerPoint, Word, Prism …)
    from .export_api import router as _export_router
except ImportError:      # pragma: no cover
    _export_router = None

app = FastAPI(title="Analysis UI", version=__version__)
app.add_middleware(GZipMiddleware, minimum_size=2048)
# Only the app's own page may call the API (see security.py): no other web site the user visits can. Other web apps
# named in AUI_ALLOWED_ORIGINS also get the CORS headers they need.
if allowed_origins():
    app.add_middleware(CORSMiddleware, allow_origins=sorted(allowed_origins()), allow_methods=["*"], allow_headers=["*"])
app.add_middleware(OriginGuard)                # added last = outermost


if _export_router is not None:
    app.include_router(_export_router)
app.include_router(_claude_router)             # "Connect to Claude"
from .plate_api import router as _plate_router  # noqa: E402
app.include_router(_plate_router)              # plate-reader import

if os.environ.get("AUI_DESKTOP"):      # the desktop application (analysis_ui.desktop): open / save / single instance
    from .desktop_api import router as _desktop_router
    app.include_router(_desktop_router)


@app.on_event("startup")
def _startup():
    pool().warm()


class RunRequest(BaseModel):
    analysis: str
    options: dict[str, Any] = {}
    data: dict[str, Any] | None = None


class GraphRequest(BaseModel):
    graph: dict[str, Any]
    data: dict[str, Any] | None = None
    format: str = "svg"
    dpi: int = 300
    editable_text: bool = False


class LayoutRequest(BaseModel):
    layout: dict[str, Any]
    format: str = "svg"
    dpi: int = 300


class LayoutCheck(BaseModel):
    layout: dict[str, Any]
    min_pt: float = 5.0
    min_dpi: float = 300.0
    max_height_mm: float | None = 247.0


class TextImport(BaseModel):
    text: str
    name: str = "Pasted data"


class TransformRequest(BaseModel):
    data: dict[str, Any]
    op: str
    columns: list[str] = []
    formula: str = ""
    name: str = ""
    id_column: str | None = None
    value_column: str | None = None


def _error(exc: Exception) -> dict:
    if isinstance(exc, AnalysisError):
        return {"status": "error", "message": str(exc)}
    log.exception("Unexpected error")
    return {"status": "error", "message": f"{type(exc).__name__}: {exc}"}


@app.get("/api/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/api/catalog")
def catalog():
    r = r_info()
    from . import desktop_api
    from .core.rbridge import r_missing_hint
    return {
        "version": __version__,
        "engines": {"python": True, "r": bool(r["available"]), "r_version": r.get("version"),
                    "r_hint": "" if r["available"] else r_missing_hint(),
                    "plotly": graph_registry.plotly_status()},
        "desktop": desktop_api.info(),
        "analysis_categories": registry.CATEGORIES,
        "analyses": [a.public() for a in registry.ANALYSES.values() if not a.id.startswith("_")],
        "graph_categories": graph_registry.CATEGORIES,
        "graphs": [g.public() for g in GRAPHS.values()],
        "palettes": style.palettes()["palettes"],
        "colormaps": style.palettes()["colormaps"],
        "themes": style.themes(),
        "stylesets": style.stylesets(),
        "glossary": help_content.glossary(),
        "chooser": help_content.chooser(),
        "figure_guide": help_content.figure_guide(),
        "ai": ai.server_config(),
        "transforms": transforms.TRANSFORMS,
        "curve_models": [{"id": m.id, "name": m.name, "equation": m.equation, "group": m.group}
                         for m in MODELS.values()],
        "import_extensions": importer.EXTENSIONS,
        "image_extensions": figures.IMAGE_EXTENSIONS,
    }


@app.post("/api/analyses/run")
def run(req: RunRequest):
    return registry.run_analysis(req.analysis, req.data, req.options)


@app.post("/api/graphs/render")
def render(req: GraphRequest):
    """Preview: always returns JSON with an SVG string."""
    try:
        if (req.graph or {}).get("engine") == "plotly":      # interactive: the browser draws the figure
            fig, meta = graph_registry.graph_figure(req.graph, req.data)
            return {"status": "ok", "figure": fig, "meta": meta}
        img, meta = graph_registry.render_graph(req.graph, req.data, fmt="svg")
        return {"status": "ok", "svg": img.decode("utf-8"), "meta": meta}
    except Exception as exc:
        return _error(exc)


@app.post("/api/graphs/export")
def export(req: GraphRequest):
    """Export: returns the image file itself."""
    try:
        img, _ = graph_registry.render_graph(req.graph, req.data, fmt=req.format, dpi=req.dpi,
                                             editable_text=req.editable_text)
    except Exception as exc:
        return JSONResponse(_error(exc), status_code=400)
    return Response(content=img, media_type=graph_registry.FORMATS[req.format])


@app.post("/api/layouts/render")
def layout_render(req: LayoutRequest):
    try:
        return {"status": "ok", "svg": layouts.render_layout(req.layout, "svg").decode("utf-8")}
    except Exception as exc:
        return _error(exc)


@app.post("/api/layouts/export")
def layout_export(req: LayoutRequest):
    try:
        img = layouts.render_layout(req.layout, req.format, req.dpi)
    except Exception as exc:
        return JSONResponse(_error(exc), status_code=400)
    return Response(content=img, media_type=graph_registry.FORMATS.get(req.format, "application/octet-stream"))


@app.get("/api/icons")
def icon_library():
    """The icon library for figures: categories with their icons (inner SVG markup with {{slot}} colour tokens)."""
    from . import icons
    return JSONResponse(icons.catalog(), headers={"Cache-Control": "public, max-age=300"})


@app.get("/api/fonts")
def font_families():
    """Font families that text in figures can use (the ones installed here, as for graphs)."""
    from . import elements
    return {"fonts": elements.font_list()}


@app.get("/api/fonts/file")
def font_face(family: str, bold: bool = False, italic: bool = False):
    """The font file of an installed family, so that the on-screen preview uses the same font as the exports."""
    from fastapi.responses import FileResponse

    from . import elements
    path = elements.font_file(family, bold, italic) if family in elements.families() else None
    if not path:
        return JSONResponse({"status": "error", "message": "This font is not installed."}, status_code=404)
    kind = {"ttf": "font/ttf", "otf": "font/otf", "ttc": "font/collection"}.get(path.rsplit(".", 1)[-1].lower(), "application/octet-stream")
    return FileResponse(path, media_type=kind, headers={"Cache-Control": "public, max-age=86400"})


class WrapRequest(BaseModel):
    items: list[dict[str, Any]]


@app.post("/api/elements/wrap")
def elements_wrap(req: WrapRequest):
    """Where the exports break the lines of text elements that have a width, so that the preview breaks them at the
    same words: ``items`` = [{text, font, size, bold, italic, w, page_width (in)}] → ``lines`` = one list of lines per item."""
    from . import elements
    try:
        return {"status": "ok", "lines": elements.wrap_lines(req.items)}
    except AnalysisError as exc:
        return {"status": "error", "message": str(exc)}


@app.post("/api/layouts/check")
def layout_check(req: LayoutCheck):
    """Pre-submission checks of a figure (text sizes, consistent styling, image resolution, page height)."""
    try:
        return {"status": "ok", "report": figures.check_layout(req.layout, req.min_pt, req.min_dpi, req.max_height_mm)}
    except Exception as exc:
        return _error(exc)


@app.post("/api/icons/import")
async def import_icon(file: UploadFile = File(...), name: str = Form("")):
    """Turn an SVG file into a "My icons" icon: only shapes and colours are read, and a new drawing is written from
    them (see ``my_icons``). The icon is returned; the app keeps it in the project."""
    content = await file.read(my_icons.MAX_FILE + 1)
    try:
        from starlette.concurrency import run_in_threadpool
        return {"status": "ok", **await run_in_threadpool(my_icons.import_svg, file.filename or "icon.svg", content, name)}
    except Exception as exc:
        return JSONResponse(_error(exc), status_code=400)


@app.get("/api/figure-templates")
def figure_template_list(previews: bool = True):
    """Starting points for schematics (see ``figure_templates``), each with a small SVG picture of itself."""
    out = []
    for t in figure_templates.catalog():
        if previews:
            try:
                t["preview"] = layouts.render_layout(figure_templates.layout_of(t), "svg").decode("utf-8")
            except Exception:
                t["preview"] = ""
        out.append(t)
    return {"status": "ok", "templates": out}


class ImageRender(BaseModel):
    image: dict[str, Any]
    max_side: int = 1400
    stats: bool = False


@app.post("/api/images/render")
def image_render(req: ImageRender):
    """One picture as it will be drawn, with its display settings (or colour composite) applied, for the figure
    editor; with ``stats`` also the intensity distribution of the original file(s) for the level sliders."""
    try:
        return {"status": "ok", "image": figures.displayed_image(req.image, max(16, min(req.max_side, 4000)), req.stats)}
    except Exception as exc:
        return _error(exc)


class FigureNotes(BaseModel):
    figures: list[dict[str, Any]]


@app.post("/api/layouts/notes")
def layout_notes(req: FigureNotes):
    """What was applied to the images of figures (``[{"name", "layout"}]``; the picture data may be left out) and a
    draft sentence for the methods section."""
    try:
        found = [(str(f.get("name") or "Figure")[:80], adjust.figure_notes(f.get("layout") or {})) for f in req.figures]
        return {"status": "ok", "notes": [{"name": n, "images": x} for n, x in found if x],
                "paragraph": adjust.methods_paragraph(found)}
    except Exception as exc:
        return _error(exc)


@app.post("/api/layouts/image")
async def layout_image(file: UploadFile = File(...), page: int = Form(1)):
    """Prepare an image file for an image panel: PNG/JPEG (or the SVG itself) as a data URL, downscaled to at
    most ``figures.MAX_IMAGE_SIDE`` px, with a small preview copy. A PDF file gives one page (``page``, from 1)
    as a single-page PDF with a PNG preview."""
    content = await file.read()
    try:
        from starlette.concurrency import run_in_threadpool
        return {"status": "ok", "image": await run_in_threadpool(figures.import_image, file.filename or "image", content, page)}
    except AnalysisError as exc:
        return JSONResponse(_error(exc), status_code=400)
    except Exception as exc:
        return JSONResponse(_error(exc), status_code=400)


class ChatRequest(BaseModel):
    config: dict[str, Any] | None = None
    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]] | None = None
    temperature: float | None = 0.2


class AiImportText(BaseModel):
    config: dict[str, Any] | None = None
    text: str
    name: str = "Pasted data"
    hint: str = ""


class AgentCall(BaseModel):
    action: str
    args: dict[str, Any] = {}
    timeout: float = 60.0


class AgentResult(BaseModel):
    id: str
    ok: bool
    result: Any = None
    error: str | None = None


@app.post("/api/ai/chat")
def ai_chat(req: ChatRequest):
    try:
        return {"status": "ok", **ai.chat(req.config, req.messages, req.tools, req.temperature)}
    except Exception as exc:
        return _error(exc)


def _ai_import(raw, config, hint):
    ids = ", ".join(a.id for a in registry.ANALYSES.values() if not a.id.startswith("_"))
    ids += ". Graph ids: " + ", ".join(GRAPHS)
    plan = ai.plan_import(config, raw, hint, ids)
    return {"status": "ok", "sheets": importer.apply_plan(raw, plan), "summary": str(plan.get("summary") or ""), "plan": plan}


@app.post("/api/ai/import/file")
async def ai_import_file(file: UploadFile = File(...), config: str = Form("{}"), hint: str = Form("")):
    content = await file.read()
    try:
        from starlette.concurrency import run_in_threadpool
        raw = importer.read_raw(file.filename or "data.csv", content)
        return await run_in_threadpool(_ai_import, raw, json.loads(config or "{}"), hint)
    except Exception as exc:
        return _error(exc)


@app.post("/api/ai/import/text")
def ai_import_text(req: AiImportText):
    try:
        return _ai_import(importer.read_raw_text(req.text, req.name), req.config, req.hint)
    except Exception as exc:
        return _error(exc)


# ---- agent bridge (MCP server / scripts <-> the open browser tab) -----------
@app.get("/api/agent/events")
async def agent_events(request: Request):
    return StreamingResponse(event_stream(request), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/agent/result")
async def agent_result(req: AgentResult):
    bridge.resolve(req.id, req.ok, req.result, req.error)
    return {"status": "ok"}


@app.post("/api/agent/call")
async def agent_call(req: AgentCall):
    return await bridge.call(req.action, req.args, min(max(req.timeout, 1.0), 600.0))


@app.get("/api/agent/status")
async def agent_status():
    return {"status": "ok", "connected": bridge.connected}


@app.post("/api/import/file")
async def import_file(file: UploadFile = File(...)):
    try:
        return {"status": "ok", "sheets": importer.read_file(file.filename or "data.csv", await file.read())}
    except Exception as exc:
        return _error(exc)


@app.post("/api/import/text")
def import_text(req: TextImport):
    try:
        return {"status": "ok", "sheets": importer.read_text(req.text, req.name)}
    except Exception as exc:
        return _error(exc)


@app.post("/api/transform")
def transform(req: TransformRequest):
    try:
        if req.op in ("stack", "unstack"):
            return {"status": "ok", **transforms.reshape(req.data, req.op, req.columns, req.id_column, req.value_column)}
        return {"status": "ok", **transforms.transform(req.data, req.op, req.columns, req.formula, req.name)}
    except Exception as exc:
        return _error(exc)


@app.get("/api/samples")
def samples():
    index = SAMPLES / "index.json"
    return json.loads(index.read_text(encoding="utf-8")) if index.exists() else []


@app.get("/api/samples/{sample_id}")
def sample(sample_id: str):
    entry = next((s for s in samples() if s["id"] == sample_id), None)
    if entry is None:
        return JSONResponse({"status": "error", "message": "Unknown sample"}, status_code=404)
    try:
        sheets = importer.read_file(entry["file"], (SAMPLES / entry["file"]).read_bytes())
        sheets[0]["name"] = entry["name"]
        return {"status": "ok", "sheets": sheets, "sample": entry}
    except Exception as exc:
        return _error(exc)


# ---- the web app -----------------------------------------------------------
if STATIC.exists():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        target = (STATIC / path).resolve()
        if path and target.is_file() and STATIC in target.parents:
            return FileResponse(target)
        return FileResponse(STATIC / "index.html")
else:
    @app.get("/", include_in_schema=False)
    def no_frontend():
        return JSONResponse({"message": "The API is running, but the web app has not been built. "
                                        "Run `npm install && npm run build` in frontend/."})
