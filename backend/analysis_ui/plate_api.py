"""HTTP routes of the plate reader page (the work itself is in ``plates.py``)."""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, File, UploadFile
from pydantic import BaseModel

from . import plates
from .core.dataset import jsonable
from .core.errors import AnalysisError

log = logging.getLogger("analysis_ui")
router = APIRouter(prefix="/api/plate")
HERE = Path(__file__).resolve().parent


class TextPlate(BaseModel):
    text: str


class AnalyzePlate(BaseModel):
    reads: list[dict]
    layout: dict = {}
    settings: dict = {}


def _error(exc: Exception) -> dict:
    if isinstance(exc, AnalysisError):
        return {"status": "error", "message": str(exc)}
    log.exception("plate request failed")
    return {"status": "error", "message": f"{type(exc).__name__}: {exc}"}


def analyze_reads(reads: list[dict], layout: dict, settings: dict) -> dict:
    """``plates.analyze`` on the read (and reference read) that ``settings`` names."""
    if not reads:
        raise AnalysisError("Import a plate first.")

    def pick(key, default=None):
        v = settings.get(key, default)
        if v is None or v == "":
            return None
        names = [str(r.get("name")) for r in reads]
        if isinstance(v, str):                      # a name first: a read may well be called "450"
            if v in names:
                return reads[names.index(v)]
            if not v.isdigit():
                raise AnalysisError(f"There is no read called “{v}”. The reads are: {', '.join(names)}.")
        i = int(v)
        if not 0 <= i < len(reads):
            raise AnalysisError(f"There is no read number {i}; the file has {len(reads)}.")
        return reads[i]
    read = pick("read", 0)
    reference = pick("reference_read")
    return plates.analyze(read, layout, settings, reference if reference is not read else None)


@router.post("/parse-text")
def parse_text(req: TextPlate):
    try:
        return {"status": "ok", **plates.parse_text(req.text)}
    except Exception as exc:
        return _error(exc)


@router.post("/parse-file")
async def parse_file(file: UploadFile = File(...)):
    try:
        return {"status": "ok", **plates.parse_file(file.filename or "plate.csv", await file.read())}
    except Exception as exc:
        return _error(exc)


@router.post("/analyze")
def analyze(req: AnalyzePlate):
    try:
        return {"status": "ok", "result": jsonable(analyze_reads(req.reads, req.layout, req.settings))}
    except Exception as exc:
        return _error(exc)


@lru_cache(maxsize=1)
def _examples() -> list[dict]:
    items = json.loads((HERE / "sample_data" / "plate_examples.json").read_text(encoding="utf-8"))
    out = []
    for it in items:
        parsed = plates.parse_file(it["file"], (HERE / "sample_data" / it["file"]).read_bytes())
        wells = plates.expand_layout(it["layout"], parsed["format"])
        out.append({"id": it["id"], "name": it["name"], "description": it["description"], "file": it["file"],
                    "format": parsed["format"], "reads": parsed["reads"],
                    "layout": {"format": it["layout"]["format"], "wells": wells}, "settings": it["settings"]})
    return out


@router.get("/examples")
def examples():
    return _examples()


@router.get("/guide")
def guide():
    return json.loads((HERE / "help" / "plate_reader.json").read_text(encoding="utf-8"))
