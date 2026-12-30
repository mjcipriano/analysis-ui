"""Starting points for common schematics, made only of the app's own elements and
icons. A template is an ordinary list of free elements (see ``elements``): once
it is on a canvas every part can be moved, recoloured, relabelled or deleted,
and the arrows stay attached to what they join.

All positions are fractions of the figure width.
"""
from __future__ import annotations

from . import icons

INK, SOFT = "#222222", "#555555"
BLUE, GREEN, AMBER, ROSE, VIOLET, GREY = "#DCE8F8", "#DDF0E4", "#FBEBC8", "#F8DDDD", "#E9E3F7", "#EEEEEE"


class _Canvas:
    """Collects the elements of one template; every element gets an id."""

    def __init__(self):
        self.elements: list[dict] = []

    def add(self, el: dict, eid: str = "") -> str:
        el["id"] = eid or f"t{len(self.elements) + 1}"
        self.elements.append(el)
        return el["id"]

    def text(self, x, y, text, size=9.0, align="center", bold=False, color=INK, w=None, eid="", italic=False) -> str:
        el = {"kind": "text", "x": x, "y": y, "text": text, "size": size, "align": align, "color": color}
        if bold:
            el["bold"] = True
        if italic:
            el["italic"] = True
        if w:
            el["w"] = w
        return self.add(el, eid)

    def icon(self, name, cx, cy, w, eid="", **more) -> str:
        """An icon centred on (cx, cy)."""
        ic = icons.get(name)
        h = w * ic["height"] / ic["width"]
        return self.add({"kind": "icon", "icon": name, "x": round(cx - w / 2, 4), "y": round(cy - h / 2, 4), "w": w, **more},
                        eid)

    def shape(self, shape, x, y, w, h, fill="", stroke=INK, width=1.0, eid="", **more) -> str:
        return self.add({"kind": "shape", "shape": shape, "x": x, "y": y, "w": w, "h": h, "fill": fill,
                         "stroke": stroke, "width": width, **more}, eid)

    def box(self, x, y, w, h, label, fill, eid="", size=9.0, bold=False, shape="roundrect", stroke=INK) -> str:
        """A filled shape with its label (two elements, grouped by their ids)."""
        eid = eid or f"b{len(self.elements) + 1}"
        self.shape(shape, x, y, w, h, fill=fill, stroke=stroke, eid=eid, group=f"g_{eid}")
        lines = label.count("\n") + 1
        pt = 1 / (180 / 25.4 * 72)                              # one point as a fraction of a 180 mm wide figure
        self.text(x + w / 2, round(y + h / 2 - lines * size * 1.2 * pt / 2, 4), label, size, bold=bold,
                  eid=f"{eid}_label")
        self.elements[-1]["group"] = f"g_{eid}"
        return eid

    def line(self, x, y, x2, y2, head="none", width=1.25, eid="", **more) -> str:
        return self.add({"kind": "shape", "shape": "arrow" if head == "triangle" else "line", "x": x, "y": y, "x2": x2,
                         "y2": y2, "head": head, "width": width, "stroke": INK, **more}, eid)

    def link(self, a, b, head="triangle", side_a="auto", side_b="auto", bend=0.0, width=1.25, stroke=INK, dash="solid",
             eid="", gap=3, tail="none") -> str:
        """A connector attached to two elements."""
        shape = "curve" if bend else "arrow" if head == "triangle" else "line"
        return self.add({"kind": "shape", "shape": shape, "x": 0, "y": 0, "x2": 0.1, "y2": 0.1, "head": head, "tail": tail,
                         "bend": bend, "width": width, "stroke": stroke, "dash": dash, "gap": gap,
                         "from": {"element": a, "side": side_a}, "to": {"element": b, "side": side_b}}, eid)


def _timeline() -> _Canvas:
    c = _Canvas()
    c.text(0.5, 0.015, "Experimental timeline", 11, bold=True)
    c.line(0.05, 0.225, 0.97, 0.225, head="triangle", width=1.5)
    for i, day in enumerate((0, 7, 14, 21, 28)):
        x = round(0.1 + 0.2 * i, 3)
        c.line(x, 0.215, x, 0.235, width=1.5)
        c.text(x, 0.24, f"Day {day}", 8.5)
    c.text(0.1, 0.08, "Baseline\nblood sample", 8)
    c.icon("clin_blood_tube", 0.1, 0.165, 0.032)
    for x in (0.3, 0.5):
        c.text(x, 0.093, "Dose", 8)
        c.icon("lab_syringe", x, 0.165, 0.09)
    c.text(0.7, 0.093, "Imaging", 8)
    c.icon("lab_microscope", 0.7, 0.162, 0.065)
    c.text(0.9, 0.08, "Tissue\nharvest", 8)
    c.icon("lab_scalpel", 0.9, 0.165, 0.05)
    c.box(0.1, 0.283, 0.195, 0.04, "Acclimation", GREY, size=8, stroke="#999999")
    c.box(0.305, 0.283, 0.39, 0.04, "Treatment period", BLUE, size=8, stroke="#5B8DEF")
    c.box(0.705, 0.283, 0.195, 0.04, "Follow-up", GREEN, size=8, stroke="#5FA57F")
    return c


def _animal_study() -> _Canvas:
    c = _Canvas()
    c.text(0.5, 0.012, "Treatment scheme", 11, bold=True)
    mice = c.icon("org_mouse", 0.085, 0.17, 0.13)
    c.text(0.085, 0.215, "30 mice\n8 weeks old", 8.5)
    rand = c.icon("clin_randomisation", 0.265, 0.17, 0.09)
    c.text(0.265, 0.215, "Randomise", 8.5)
    c.link(mice, rand)
    groups = [c.box(0.39, y, 0.25, 0.065, label, fill, size=8.5) for y, label, fill in (
        (0.062, "Group 1 · vehicle\nn = 10", GREY), (0.14, "Group 2 · drug, low dose\nn = 10", BLUE),
        (0.218, "Group 3 · drug, high dose\nn = 10", VIOLET))]
    for g in groups:
        c.link(rand, g, side_a="right", side_b="left", gap=2)
    out = c.box(0.73, 0.105, 0.24, 0.135, "Read-outs\nbody weight\ntumour volume\nserum markers", "#FFFFFF", size=8.5)
    for g in groups:
        c.link(g, out, side_a="right", side_b="left", gap=2)
    c.text(0.05, 0.335, "Dosing: intraperitoneal, twice a week", 9, align="left", bold=True)
    c.line(0.07, 0.445, 0.95, 0.445, head="triangle", width=1.5)
    for i in range(7):
        x = round(0.1 + i * 0.13, 3)
        day = (0, 3, 7, 10, 14, 17, 21)[i]
        c.line(x, 0.437, x, 0.453, width=1.25)
        c.text(x, 0.46, f"d{day}", 8)
        if i < 6:
            c.icon("tx_vaccine_syringe", x, 0.4, 0.045)
    c.text(0.88, 0.39, "Harvest", 8.5, bold=True)
    return c


def _cell_assay() -> _Canvas:
    c = _Canvas()
    c.text(0.5, 0.012, "Cell-based assay workflow", 11, bold=True)
    steps = (("lab_culture_flask", 0.1, "1  Expand cells"), ("lab_96well_plate", 0.09, "2  Seed 96-well plate\n5,000 cells / well"),
             ("lab_multichannel_pipette", 0.062, "3  Add compounds\n8-point dilution"),
             ("lab_incubator", 0.07, "4  Incubate 72 h\n37 °C, 5 % CO_{2}"),
             ("lab_plate_reader", 0.09, "5  Read viability\nluminescence"))
    ids = []
    for i, (name, w, label) in enumerate(steps):
        x = round(0.1 + 0.2 * i, 3)
        ids.append(c.icon(name, x, 0.13, w))
        c.text(x, 0.215, label, 8.5)
    for a, b in zip(ids, ids[1:]):
        c.link(a, b, side_a="right", side_b="left", gap=4)
    return c


def _signalling() -> _Canvas:
    c = _Canvas()
    c.text(0.5, 0.012, "Signalling pathway", 11, bold=True)
    c.shape("rect", 0.04, 0.16, 0.92, 0.05, fill=AMBER, stroke="#C9A24A")
    c.text(0.06, 0.125, "Outside the cell", 8, align="left", color=SOFT, italic=True)
    c.text(0.06, 0.22, "Cytoplasm", 8, align="left", color=SOFT, italic=True)
    ligand = c.box(0.43, 0.055, 0.14, 0.055, "Ligand", GREEN, shape="ellipse")
    receptor = c.box(0.42, 0.145, 0.16, 0.085, "Receptor", BLUE, bold=True)
    k1 = c.box(0.42, 0.29, 0.16, 0.06, "Kinase 1", VIOLET)
    k2 = c.box(0.42, 0.41, 0.16, 0.06, "Kinase 2", VIOLET)
    drug = c.box(0.11, 0.41, 0.16, 0.06, "Inhibitor", ROSE)
    c.shape("ellipse", 0.2, 0.53, 0.6, 0.24, fill="#F1F1FB", stroke="#7B7BB8", width=1.5)
    c.text(0.245, 0.64, "Nucleus", 8, align="left", color=SOFT, italic=True)
    tf = c.box(0.41, 0.56, 0.18, 0.055, "Transcription factor", AMBER, size=8.5)
    gene = c.icon("mol_dna_helix", 0.5, 0.68, 0.2)
    c.text(0.5, 0.72, "Target genes", 8.5)
    c.link(ligand, receptor)
    c.link(receptor, k1)
    c.link(k1, k2)
    c.link(drug, k2, head="tbar", side_a="right", side_b="left")
    c.link(k2, tf)
    c.link(tf, gene, side_a="bottom", side_b="top", gap=2)
    for y in (0.29, 0.41):
        c.box(0.57, y - 0.016, 0.034, 0.034, "P", "#FFE08A", size=7.5, bold=True, shape="ellipse")
    return c


def _bispecific() -> _Canvas:
    c = _Canvas()
    c.text(0.5, 0.012, "A bispecific antibody brings a T cell to a tumour cell", 11, bold=True)
    t = c.icon("cell_t", 0.17, 0.165, 0.17)
    tumour = c.icon("cell_tumor", 0.83, 0.165, 0.19)
    ab = c.icon("ab_tce_1p1", 0.5, 0.165, 0.13)
    name = c.text(0.17, 0.262, "T cell", 9.5, bold=True)
    c.text(0.83, 0.272, "Tumour cell", 9.5, bold=True)
    c.text(0.5, 0.24, "Bispecific antibody", 9.5, bold=True)
    c.link(ab, t, head="circle", side_a="left", gap=1)
    c.link(ab, tumour, head="circle", side_a="right", gap=1)
    c.text(0.345, 0.14, "binds CD3", 8.5)
    c.text(0.655, 0.104, "binds tumour\nantigen", 8.5)
    active = c.icon("cell_t_activated", 0.17, 0.39, 0.11)
    cyto = c.icon("mol_cytokine", 0.5, 0.39, 0.075)
    dead = c.icon("cell_apoptotic", 0.83, 0.39, 0.12)
    c.text(0.17, 0.455, "① T cell is activated", 8.5)
    c.text(0.5, 0.455, "② Cytokines, perforin\nand granzymes released", 8.5)
    c.text(0.83, 0.455, "③ Tumour cell dies", 8.5)
    c.link(name, active, side_a="bottom", side_b="top", gap=3)
    c.link(active, cyto, side_a="right", side_b="left", gap=6)
    c.link(cyto, dead, side_a="right", side_b="left", gap=6)
    return c


_TEMPLATES = (
    ("timeline", "Experimental timeline", "Days on an axis with sampling, dosing and imaging marked above and the "
     "study phases below.", 180, 62, _timeline),
    ("animal_study", "Animal study: treatment scheme", "Randomisation into three groups, read-outs and a dosing "
     "schedule.", 180, 90, _animal_study),
    ("cell_assay", "Cell-assay workflow", "Five steps from cell culture to plate reading, joined by arrows.", 180, 46,
     _cell_assay),
    ("signalling", "Signalling pathway", "Ligand, receptor at the membrane, a kinase cascade with an inhibitor, and "
     "gene regulation in the nucleus.", 180, 140, _signalling),
    ("bispecific", "Bispecific antibody: mechanism", "A T-cell engager joining a T cell and a tumour cell, and what "
     "follows.", 180, 90, _bispecific),
)


def catalog() -> list[dict]:
    """Every template as ``{"id", "name", "description", "width_mm", "height_mm", "elements"}``."""
    out = []
    for tid, name, description, width, height, make in _TEMPLATES:
        out.append(_placed({"id": tid, "name": name, "description": description, "width_mm": width,
                            "height_mm": height, "elements": make().elements}))
    return out


def _placed(template: dict) -> dict:
    """The attached lines with the end points they have now, so that the stored figure is right before anything
    is moved."""
    from . import elements
    width = template["width_mm"] / 25.4
    U = width * 72.0
    for e in elements.resolve(layout_of(template), width):
        if e.get("bind"):
            template["elements"][e["n"] - 1].update({k: round(e[k] / U, 5) for k in ("x", "y", "x2", "y2")})
    return template


def get(template_id: str) -> dict:
    for t in catalog():
        if t["id"] == template_id:
            return t
    from .core.errors import AnalysisError
    raise AnalysisError(f"There is no schematic template “{str(template_id)[:40]}”. Use "
                        f"{', '.join(t[0] for t in _TEMPLATES)}.")


def layout_of(template: dict) -> dict:
    """A layout spec (empty canvas of the template's size) holding its elements."""
    return {"panels": [], "width": template["width_mm"] / 25.4, "canvas": {"height": template["height_mm"] / 25.4},
            "labels": "none", "elements": template["elements"]}
