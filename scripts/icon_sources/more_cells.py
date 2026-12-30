"""More cells, in the same painted style as cells.py (which calls build()):
haematopoiesis and immune subsets, epithelia and tissue cells, the nervous
system and senses, tumour cells and cell states."""
import math, random

from lib import *
from cell_art import *
from kit import fitter, T, text, arrow, carrow, head, ab, spark, use, curve, soft


def build(c):
    globals().update({k: v for k, v in c.items() if not k.startswith("__") and k not in ("build",)})
    add_ = fitter(L, fill=PEACH, accent="#7B8CDE", detail="#81B29A", fill2=WHITE)

    def add2(id, name, kw, svg, **cc):
        add_(id, name, kw, svg, **cc)

    blood(add2); immune(add2); epithelia(add2); tissue(add2); neural(add2); tumour(add2); states(add2)


def badge(x, y, label, r=11):
    w = max(2 * r, len(label) * r * .98 + r * .7)
    return rect(x - w / 2, y - r, w, 2 * r, rx=r, fill=F2, sw=2) + text(label, x, y, r * 1.05)


def small(cx, cy, r, fill, nfill=A, nr=.6, seed=1, jit=.04, ndx=0, ndy=0, sw=2.2):
    b = rb(cx, cy, r, seed=seed, jit=jit)
    return body(b, fill=fill, sw=sw, depth=r * .15, base=1, mid=False, glw=1.5) + nuc(cx + ndx, cy + ndy, r * nr, seed=seed + 1, fill=nfill, gl=r * nr > 7, sw=1.4)


# =============================================================== blood and marrow
def blood(add):
    nucleoli = lambda pts: "".join(circ(x, y, rr, fill=F2, stroke=O, sw=.9, fill_opacity=.75) for x, y, rr in pts)
    b = rb(50, 50, 38, seed=301)
    add("cell_myeloblast", "Myeloblast", "myeloid blast precursor bone marrow immature haematopoiesis",
        body(b) + nuc(48, 48, 27, seed=302, nl=0, chrom=4) + nucleoli([(40, 40, 4.2), (57, 46, 3.6), (46, 58, 3.2)]), fill="#C9CDEB", accent="#8B78C4")
    b = rb(50, 50, 40, seed=303)
    add("cell_promyelocyte", "Promyelocyte", "myeloid precursor azurophil granules granulopoiesis bone marrow",
        body(b) + gran(sc(b, 22, seed=3, mind=7, avoid=[(41, 45, 23)], margin=6), 2.4, fill=D, ring=.4) + nuc(41, 45, 20, 18, seed=304) , fill="#D3D4EE", detail="#B5526E")
    b = rb(50, 50, 39, seed=305)
    u = "M32,36 C28,58 36,70 50,70 C64,70 72,58 68,36"
    add("cell_neutrophil_band", "Band neutrophil", "immature neutrophil stab cell left shift granulocyte precursor",
        body(b) + gran(sc(b, 14, seed=6, mind=8, avoid=[(50, 52, 24)], margin=6), 1.6, fill=D, ring=0, shine=False)
        + stroke(u, O, 16) + stroke(u, A, 12.6) + stroke("M32.5,40 C30,56 38,66 48,67", F2, 2, stroke_opacity=.55)
        + specks([(33, 46), (37, 61), (50, 70), (63, 62), (68, 44)], 2.2, .3), fill=LPINK, detail=CORAL)
    b = rb(50, 50, 39, seed=307, jit=.04)
    add("cell_lymphoblast", "Lymphoblast", "lymphoid blast precursor ALL leukaemia immature lymphocyte",
        body(b) + nuc(49, 49, 31, seed=308, nl=2, chrom=5), fill="#CBE3F4", accent="#7468B5")
    b = rb(50, 50, 39, seed=309)
    add("cell_proerythroblast", "Proerythroblast", "pronormoblast erythroid precursor erythropoiesis bone marrow",
        body(b) + nuc(50, 50, 27, seed=310, nl=2, chrom=5), fill="#8FA8D8", accent="#5F4F8F")
    b = rb(50, 50, 38, seed=311)
    add("cell_leukemia_blast", "Leukaemic blast (Auer rod)", "AML acute myeloid leukemia leukaemia blast cancer blood",
        body(b) + nuc(44, 46, 25, 23, seed=312, nl=0, chrom=4) + nucleoli([(36, 40, 4), (52, 48, 3.4)])
        + g(rect(-11, -2.6, 22, 5.2, rx=2.6, fill=D, sw=1.4), "translate(68 67) rotate(-42)") + gran([(72, 40, 1.8), (30, 72, 1.6), (44, 78, 1.8)], fill=D, shine=False),
        fill="#D6CBE8", accent="#7A5FA8", detail=RED)
    b = rb(50, 50, 40, ry=37, seed=313, jit=.04)
    lob = lambda x, ry_: nuc(x, 48, 13, 16, rot=ry_, seed=314 + x, nl=0, chrom=2) + circ(x, 48, 6.2, fill=F2, stroke=None, fill_opacity=.8) + circ(x, 48, 3.8, fill=O, stroke=None, fill_opacity=.75)
    add("cell_reed_sternberg", "Reed–Sternberg cell", "Hodgkin lymphoma binucleate owl-eye cancer",
        body(b) + lob(37, -14) + lob(64, 14) + ves([(50, 74), (38, 76), (62, 75)], 2), fill="#E8C3D2", accent="#8C6BB1")
    bb = Sh(poly=radial(48, 51, 37, ry=34, seed=315, jit=.06))
    add("cell_myeloma", "Myeloma cell", "multiple myeloma malignant plasma cell cancer paraprotein",
        placed(ypart(7, 5.5, 2.2, fill=D), [(92, 25, -40), (99, 62, 15), (86, 82, 60)])
        + body(bb) + nuc(33, 45, 14, seed=316, nl=1, chrom=4) + nuc(48, 66, 12, seed=317, nl=1) + circ(55, 40, 11, fill=F2, stroke=None, fill_opacity=.55)
        + er(40, 52, 28, -35, 30, layers=3, op=.35), fill="#C3D3F0", detail=CORAL, accent="#6F5FA8")
    sickle = Sh(poly=ribbon([(14, 24), (30, 56), (52, 72), (76, 70), (94, 50)], [3, 20, 27, 20, 3]))
    add("cell_sickle", "Sickle cell", "sickle cell disease erythrocyte HbS red blood cell",
        body(sickle, depth=6, wash=.18), fill=RED)
    b = rb(50, 50, 36, seed=318, jit=.015)
    add("cell_spherocyte", "Spherocyte", "spherocytosis round dense red blood cell erythrocyte haemolysis",
        body(b, depth=9, wash=.26, rim=.3), fill="#B83B4E")
    disc = lambda x: T(body(rb(0, 0, 11, ry=30, seed=320, jit=.02), sw=2.2, depth=4, wash=.18, glw=1.5), x, 50)
    add("cell_rouleaux", "Red cell rouleaux", "rouleaux stacked erythrocytes aggregation blood",
        "".join(disc(x) for x in (18, 36, 54, 72, 90)), fill=RED)
    b = rb(50, 50, 40, seed=321)
    add("cell_progenitor", "Progenitor cell", "multipotent common myeloid lymphoid progenitor CMP CLP precursor haematopoiesis",
        body(b) + ves([(74, 62), (66, 76), (28, 66)], 2) + mito(34, 76, 9, 4, 30) + nuc(47, 47, 24, seed=322, nl=2, chrom=4)
        + renew_mark(), fill="#F3D2B8", accent="#B0628A", detail="#3F8F86")


def renew_mark():
    return carrow(84, 22, 104, 38, 92, 56, color=D, w=3, s=7)


# =============================================================== immune
def immune(add):
    tcr_ = rod2()

    def subset(seed, label, dots, **cc):
        b = rb(48, 50, 30, seed=seed, jit=.03)
        s = around(b, 7, tcr_, start=.03) + body(b) + nuc(47, 49, 20, seed=seed + 1)
        s += gran([(90, 26, 4), (100, 40, 3.2), (92, 52, 2.8), (102, 22, 2.4)], fill=D) if dots else ""
        return s + badge(84, 80, label)
    for i, (id, label, name, kw, col) in enumerate([
            ("cell_th1", "TH1", "Th1 cell", "T helper 1 IFN-gamma cellular immunity CD4 subset", ("#F9D6C4", CORAL)),
            ("cell_th2", "TH2", "Th2 cell", "T helper 2 IL-4 IL-5 IL-13 allergy CD4 subset", ("#DDEBC8", GREEN)),
            ("cell_th17", "TH17", "Th17 cell", "T helper 17 IL-17 autoimmunity CD4 subset", ("#F7E2AE", GOLD)),
            ("cell_tfh", "TFH", "Follicular helper T cell (Tfh)", "Tfh germinal centre IL-21 CXCR5 CD4 subset", ("#DCD0F2", VIOLET))]):
        add(id, name, kw, subset(330 + i * 3, label, True), fill=col[0], detail=col[1], accent="#6F7FC8")
    b = rb(50, 50, 27, seed=345, jit=.01)
    add("cell_t_naive", "Naive T cell", "resting naive lymphocyte CD45RA CCR7 thymic emigrant",
        around(b, 6, tcr_, start=.02) + body(b) + nuc(50, 50, 21.5, seed=346, chrom=4), fill="#E1EEF8", accent="#8F9FD8", detail=TEAL)
    b = Sh(poly=radial(42, 50, 31, ry=29, seed=347, jit=.03, bumps=[(0, .14, 40)]))
    add("cell_t_effector", "Cytotoxic T cell releasing granules", "effector CTL degranulation perforin granzyme killing CD8",
        around(b, 5, tcr_, start=.3, span=.62) + body(b) + nuc(32, 48, 16, seed=348)
        + gran([(62, 38, 3.4), (66, 50, 3.8), (61, 62, 3.2), (55, 45, 2.6), (53, 58, 2.4), (80, 40, 2.6), (86, 52, 2.2), (81, 63, 2.6), (95, 45, 1.7), (93, 60, 1.8), (102, 53, 1.4)], fill=D),
        fill="#F3D5D0", detail=RED, accent="#8E7CC3")
    add("cell_mait", "MAIT cell", "mucosal-associated invariant T cell MR1 unconventional",
        lymph(350, r=31, nr=19, nc=(46, 48), rec=lambda b: around(b, 7, tcr_, start=.03),
              extra=gran([(70, 48, 2.2), (69, 62, 2), (60, 70, 1.8), (73, 56, 1.6)], fill=D, shine=False)) + badge(80, 82, "MR1", 9),
        fill="#D3EBE4", detail="#3F8F86", accent="#6C8FC9")
    b = rb(48, 50, 31, seed=352)
    add("cell_breg", "Regulatory B cell", "Breg IL-10 suppressor B lymphocyte tolerance",
        around(b, 7, ypart(), start=.03) + body(b) + nuc(47, 49, 21, seed=353)
        + gran([(94, 30, 3.6), (103, 44, 3), (96, 56, 2.6)], fill=D) + badge(84, 82, "IL10"), fill="#D9D0EE", detail="#8E6BB8", accent="#6F7FC8")
    pb = Sh(poly=radial(46, 52, 34, ry=31, seed=354, jit=.04))
    add("cell_plasmablast", "Plasmablast", "proliferating antibody secreting cell B cell differentiation",
        placed(ypart(6, 5, 2.1), [(88, 32, -30), (94, 58, 10), (84, 78, 50)]) + around(pb, 5, ypart(6, 4.5, 2), start=.36, span=.52)
        + body(pb) + nuc(39, 50, 21, seed=355, nl=2, chrom=5) + er(39, 50, 26, -45, 45, layers=2, op=.35), fill="#C9DDF4", detail=CORAL)
    db = [(a, .55 if i % 2 else .42, 16, 1.4) for i, a in enumerate(range(-80, 280, 45))]
    b = Sh(poly=radial(50, 50, 28, bumps=db, seed=356, jit=.05, swirl=8))
    kid = bean(49, 50, 13, 10, notch=120, depth=.5, seed=357)
    add("cell_dendritic_immature", "Immature dendritic cell", "DC antigen uptake sampling tolerogenic",
        body(b, depth=4) + ves([(62, 42, 4), (60, 62, 3.4), (36, 66, 3), (38, 34, 2.6)]) + specks([(62, 42), (61, 63), (36, 66)], 1.6, .7)
        + nucsh(kid, seed=3, nl=0), fill="#E3D3F0")
    db = [(a, 1.35 if i % 2 == 0 else .9, 11, 1.6) for i, a in enumerate(range(-85, 275, 36))]
    b = Sh(poly=radial(50, 50, 21, bumps=db, seed=358, jit=.07, swirl=20))
    kid = bean(48, 50, 11, 9, notch=100, depth=.45, seed=359)
    y_ = rod2(6, 2.6, .9, fill=D)
    spots = [b.toward(a) for a in (-85, -13, 59, 131, 203)]
    add("cell_dendritic_mature", "Mature dendritic cell", "activated DC MHC CD80 CD86 antigen presentation T cell priming",
        body(b, depth=3.5, runs=2) + placed(y_, [(x, y, a) for x, y, a in spots]) + nucsh(kid, seed=4, nl=0), fill="#C9B6EA", detail=GOLD)
    fdc_t = []
    del ST[:]
    for i, a in enumerate(range(-80, 280, 40)):
        fdc_t.append(tree(*pol(50, 50, 9, a), a, 22 + 4 * (i % 2), 3, seed=360 + i, spread=34, shrink=.6, stub=ST))
    soma = rb(50, 50, 14, seed=361, jit=.09)
    o1, f1 = arbor(fdc_t, widths=(4, 2.6, 1.7), soma=soma, sw=1.8)
    add("cell_follicular_dendritic", "Follicular dendritic cell", "FDC germinal centre lymph node immune complex stroma",
        o1 + f1 + gran([(20, 26, 2.6), (81, 24, 2.6), (86, 66, 2.6), (25, 76, 2.6), (54, 9, 2.4), (10, 52, 2.4), (58, 90, 2.4)], fill=D) + nuc(50, 50, 9, seed=362),
        fill="#C7DDB5", detail=RED)
    gc = Sh(poly=radial(50, 50, 44, ry=38, seed=363, jit=.07, waves=[(7, .03, 0)]))
    ring_ = [(24, 37), (30, 24), (44, 17), (60, 18), (73, 27), (79, 40), (78, 56), (69, 69)]
    add("cell_giant_multinucleated", "Multinucleated giant cell", "Langhans giant cell granuloma fused macrophages tuberculosis foreign body",
        body(gc) + gran(sc(gc, 14, seed=4, mind=9, avoid=[(x, y, 9) for x, y in ring_], margin=7), 2.2, fill=D, ring=.4)
        + "".join(nuc(x, y, 7.6, 6.4, rot=30 * i, seed=364 + i) for i, (x, y) in enumerate(ring_)), fill="#EFC7A4", detail=GOLD)
    ep = Sh([(8, 56), (22, 40), (44, 34), (66, 28), (86, 34), (98, 46), (92, 60), (70, 64), (50, 74), (28, 70)])
    add("cell_epithelioid", "Epithelioid macrophage", "granuloma activated macrophage sarcoidosis tuberculosis",
        body(ep, depth=4) + nucsh(bean(52, 50, 15, 9, notch=80, depth=.35, seed=5, rot=-12), seed=6, nl=1) + ves([(78, 46), (28, 54), (72, 56)], 2), fill="#F2D0B0")
    car = lolly2()
    mb = Sh(poly=radial(50, 50, 31, seed=366, jit=.09, bumps=[(-30, .28, 24), (70, .22, 24), (160, .3, 24), (250, .2, 22)]))
    add("cell_car_macrophage", "CAR macrophage", "CAR-M engineered phagocyte immunotherapy solid tumour",
        around(mb, 7, car, start=.05) + body(mb, depth=5) + gran([(66, 62, 4), (36, 66, 3), (64, 36, 2.6)], fill=D)
        + nucsh(bean(47, 48, 14, 10.5, notch=70, depth=.5, seed=7), seed=8, nl=0), fill="#F2C9A0", detail=CORAL, accent="#7B8CDE")
    nk = rb(44, 52, 30, seed=368, jit=.04)
    add("cell_nk_activated", "Activated NK cell", "natural killer degranulation cytotoxicity granzyme perforin",
        around(nk, 6, knob(6, 2.6, 1.8, fill=D), start=.32, span=.62) + body(nk) + nucsh(bean(35, 50, 16, 13, notch=40, depth=.32, seed=9), seed=10)
        + gran([(62, 40, 3.6), (66, 54, 4), (60, 66, 3), (56, 47, 2.4), (82, 42, 2.8), (86, 56, 2.2), (80, 68, 2.6), (95, 50, 1.6), (93, 66, 1.8)], fill=D), fill=LBLUE, detail=RED)
    # a killer cell pressed against its target, which is blebbing
    t = Sh(poly=radial(32, 50, 27, seed=370, jit=.03, bumps=[(0, -.14, 40)]))
    tg = rb(86, 50, 27, seed=371, jit=.08)
    blebs = [(98, 25, 8), (112, 46, 7), (108, 70, 9), (86, 78, 6)]
    o1, f1 = compound([tg] + [rb(x, y, r, seed=372 + i) for i, (x, y, r) in enumerate(blebs)], fill=D)
    add("cell_t_killing", "T cell killing a target cell", "cytotoxic T lymphocyte tumour lysis immune synapse apoptosis CTL",
        o1 + f1 + shade(tg, D, depth=5) + nuc(90, 52, 9, seed=373, fill=A, chrom=3, nl=0)
        + stroke("M84,46 l12,12 M96,44 l-10,6", O, 1.6, stroke_opacity=.55)
        + body(t) + nuc(25, 49, 15, seed=374) + gran([(47, 42, 3), (50, 51, 3.4), (46, 60, 2.8), (58, 50, 2)], fill=GRAN_), fill="#C9DDF4", detail="#F2B8C2", accent="#7B8CDE")
    eat = Sh([(12, 50), (18, 28), (36, 16), (56, 18), (74, 10), (94, 16), (100, 30), (88, 30), (78, 36), (76, 50), (80, 64), (90, 70), (101, 70), (96, 84), (76, 90), (56, 82), (34, 84), (18, 72)])
    dead = [rb(94, 50, 12.5, seed=375, jit=.12), rb(108, 42, 5.5, seed=376), rb(106, 62, 4.6, seed=377)]
    o1, f1 = compound(dead, fill=D, sw=1.8)
    add("cell_efferocytosis", "Efferocytosis", "clearance of apoptotic cells macrophage phagocytosis resolution",
        body(eat, depth=5) + o1 + f1 + specks([(91, 46), (98, 54), (93, 56), (108, 42)], 2.6, .5) + nucsh(bean(40, 50, 15, 11.5, notch=20, depth=.5, seed=11), seed=12, nl=0)
        + ves([(62, 32), (60, 70), (30, 68)], 2.6), fill="#F2C9A0", detail="#D9C8F0")
    op = rb(55, 55, 25, seed=378)
    add("cell_opsonised", "Antibody-coated cell", "opsonised opsonization ADCC ADCP antibody bound target",
        "".join(ab(*pol(55, 55, 36, a), s=.26, rot=a - 90, cf=D, ca=D, sw=4) for a in range(-90, 270, 60)) + body(op, depth=4) + nuc(55, 55, 13, seed=379),
        fill="#F4B8B0", detail=GOLD, accent="#7B8CDE")
    hb = rb(50, 50, 38, seed=380)
    add("cell_hybridoma", "Hybridoma cell", "monoclonal antibody production fused B cell myeloma",
        placed(ypart(7, 5.5, 2.2), [(97, 30, -30), (101, 56, 5), (92, 78, 40)]) + body(hb) + nuc(39, 44, 16, seed=381) + nuc(58, 62, 14, seed=382, fill=F2 if False else D)
        + er(48, 52, 29, -50, 20, layers=2), fill="#CDE9DF", detail="#B46FA0", accent="#7B8CDE")
    a_, b_ = rb(32, 50, 25, seed=383), rb(78, 50, 25, seed=384)
    add("cell_t_proliferating", "Proliferating T cells", "clonal expansion division activated lymphocyte daughter cells",
        around(a_, 4, tcr_, start=.3, span=.6) + around(b_, 4, tcr_, start=.8, span=.6) + body(a_, depth=4) + body(b_, depth=4)
        + nuc(34, 50, 15, seed=385) + nuc(76, 50, 15, seed=386), fill="#D6E6F7", detail=TEAL)


GRAN_ = "{{accent}}"


# =============================================================== epithelia and glands
def cuboid(x, y, w, h, fill=F, r=6, seed=1, sw=2.2, **kw):
    sh = Sh(rr_k(x, y, w, h, r, seed=seed, bulge=.7, jit=.3))
    return body(sh, fill=fill, sw=sw, depth=min(4, w * .12), base=1.2, mid=False, wash=.2, glw=1.5, **kw)


def base_membrane(x0, x1, y, col=None, w=4.5):
    return stroke("M%s Q%s %s" % (P(x0, y), P((x0 + x1) / 2, y + 3), P(x1, y)), O, w + 2.4) + stroke("M%s Q%s %s" % (P(x0, y), P((x0 + x1) / 2, y + 3), P(x1, y)), col or D, w)


def epithelia(add):
    s = base_membrane(2, 128, 94)
    for i in range(6):
        s += cuboid(6 + 20 * i, 70, 19, 21, r=5, seed=400 + i) + nuc(15.5 + 20 * i, 80, 5.8, 6.6, seed=410 + i)
    for i in range(5):
        s += cuboid(7 + 24 * i, 50, 23, 19, r=8, seed=420 + i) + nuc(18.5 + 24 * i, 59.5, 5.6, seed=425 + i)
    for i in range(4):
        s += cuboid(5 + 30.5 * i, 34, 29, 15, r=7, seed=430 + i) + nuc(19.5 + 30.5 * i, 41.5, 6.5, 4, seed=435 + i)
    for i in range(3):
        s += cuboid(4 + 41 * i, 21, 40, 11.5, r=6, seed=440 + i) + nuc(24 + 41 * i, 26.8, 7.5, 2.8, seed=445 + i)
    add("cell_epithelium_stratified", "Stratified squamous epithelium", "epidermis skin mucosa layers keratinocytes basement membrane tissue", s,
        fill="#F4C3B4", accent="#8C6BB1", detail="#E9B44C")
    s = base_membrane(2, 118, 96)
    spec = [(6, 16, 26, 62, 74), (30, 14, 46, 96, 60), (43, 14, 24, 61, 80), (55, 18, 22, 94, 40), (72, 14, 44, 96, 72), (84, 15, 22, 60, 82), (97, 17, 28, 94, 48)]
    for i, (x, w, top, bot, ny) in enumerate(spec):
        kn = [(x + w / 2, top), (x + w, top + 8), (x + w - 2, bot - 14), (x + w * .72, 95), (x + w * .28, 95), (x + 2, bot - 14), (x, top + 8)] if bot > 90 else \
             [(x + w / 2, top), (x + w, top + 6), (x + w - 1, bot - 6), (x + w / 2, bot), (x + 1, bot - 6), (x, top + 6)]
        s += soft(Sh(kn), F, 2.1, depth=3, base=1, mid=False, glw=1.4)
    s += "".join(cuboid(x, 74, 15, 20, r=7, seed=450 + j) for j, x in enumerate((17, 44, 89)))
    for x, y in ((14, 62), (37, 44), (50, 40), (63, 56), (79, 66), (91, 38), (106, 52), (24.5, 85), (51.5, 85), (96.5, 85)):
        s += nuc(x, y, 5.4, 7.2, seed=int(x))
    for x, w, top in ((6, 16, 26), (43, 14, 24), (84, 15, 22), (30, 14, 46), (97, 17, 28)):
        if top < 30: s += cilia(x + 3, x + w - 3, top + 1.5, 12, 6, 1.3, seed=x)
    add("cell_epithelium_pseudostratified", "Pseudostratified ciliated epithelium", "airway respiratory trachea bronchus cilia basal cells tissue", s,
        fill="#F6CDBE", accent="#8C6BB1", detail="#E9B44C")
    um = Sh([(8, 34), (22, 22), (40, 25), (58, 19), (78, 24), (92, 22), (106, 36), (104, 56), (88, 66), (60, 70), (30, 66), (10, 54)])
    add("cell_urothelial", "Umbrella cell (urothelium)", "urothelial bladder superficial cell binucleate transitional epithelium",
        body(um, depth=5) + stroke("M14,32 Q24,24 40,28 Q58,22 78,27 Q92,25 100,36", O, 3.4, stroke_opacity=.4) + nuc(44, 46, 11, 9, seed=461) + nuc(70, 46, 11, 9, seed=462)
        + ves([(24, 42), (90, 40), (30, 56), (86, 54), (58, 34)], 2.4), fill="#F3CBB0")
    fl = Sh([(34, 14), (50, 10), (66, 14), (76, 40), (82, 66), (76, 90), (50, 95), (24, 90), (18, 66), (24, 40)])
    add("cell_ionocyte", "Ionocyte", "pulmonary ionocyte CFTR airway gill ion transport cystic fibrosis",
        hairs(fl, .93, .14, 6, 7, 1.6, 1) + body(fl) + mito(34, 40, 11, 4.8, 70) + mito(66, 40, 11, 4.8, 110) + mito(30, 62, 11, 4.8, 80) + mito(70, 62, 11, 4.8, 100)
        + mito(40, 30, 9, 4, 20) + mito(62, 28, 9, 4, -30) + nuc(50, 70, 13, seed=464) + gran([(46, 44, 2.6), (56, 50, 2.2), (50, 36, 2)], fill=A),
        fill="#BEE0DA", detail=CORAL)
    m = Sh([(10, 28), (24, 22), (38, 26), (50, 22), (62, 26), (76, 22), (90, 28), (88, 90), (76, 92), (70, 66), (58, 54), (42, 54), (30, 66), (24, 92), (12, 90)])
    lym = small(50, 74, 17, F2 if False else D, seed=466, nr=.64)
    add("cell_m_cell", "M cell", "microfold cell Peyer patch gut antigen transcytosis mucosal immunity",
        lym + body(m, depth=4) + nuc(50, 40, 12, 8.5, seed=467) + ves([(24, 40, 4), (74, 36, 3.6), (30, 52, 3)])
        + gran([(24, 40, 1.8), (74, 36, 1.6), (44, 15, 2.6), (66, 12, 2.2)], fill=A), fill="#F6CDBE", detail=SKY, accent="#8C6BB1")
    pc = Sh([(36, 12), (50, 9), (64, 12), (80, 40), (92, 68), (84, 88), (50, 94), (16, 88), (8, 68), (20, 40)])
    can = "M50,12 C46,24 58,30 50,40 C44,46 36,44 30,50 M50,30 C58,36 66,34 72,44 M50,22 C42,26 40,32 32,32"
    add("cell_parietal", "Parietal cell", "oxyntic cell stomach gastric acid HCl proton pump intrinsic factor",
        body(pc) + stroke(can, O, 8) + stroke(can, F2, 5) + mito(22, 66, 11, 4.8, 60) + mito(78, 66, 11, 4.8, -60) + mito(34, 82, 11, 4.8, 10) + mito(68, 82, 11, 4.8, -10)
        + mito(76, 52, 9, 4, 80) + nuc(50, 66, 13, seed=469), fill="#F4B5A0", detail=GOLD)
    ch = Sh([(32, 10), (50, 8), (68, 10), (78, 40), (84, 80), (72, 92), (50, 94), (28, 92), (16, 80), (22, 40)])
    add("cell_chief", "Chief cell", "zymogenic peptic cell stomach pepsinogen gastric gland",
        body(ch) + gran([(36, 22, 4.6), (50, 19, 5), (64, 23, 4.4), (42, 33, 5), (58, 34, 4.6), (33, 43, 4), (50, 46, 4.4), (66, 45, 4)], fill=D)
        + er(50, 74, 17, 100, 440 if False else 170, layers=3) + er(50, 74, 17, 10, 80, layers=3) + nuc(50, 76, 13, 11, seed=471), fill="#F2D3DC", detail="#C76B8A")
    mu = Sh([(28, 12), (50, 8), (72, 12), (80, 34), (76, 90), (50, 95), (24, 90), (20, 34)])
    add("cell_mucous", "Mucous cell", "mucus neck cell gastric submandibular mucin gland",
        body(mu) + "".join(circ(x, y, r, fill=F2, stroke=O, sw=1.1, fill_opacity=.85) for x, y, r in
                           [(36, 24, 8), (53, 21, 8.5), (66, 30, 7), (44, 38, 9), (62, 46, 8.5), (32, 42, 6.5), (48, 55, 7.5), (65, 62, 6), (33, 57, 7)])
        + nuc(50, 79, 17, 9.5, seed=473), fill="#C7D9EE", accent="#7468B5")
    ls = [(4, 46), (20, 41), (40, 40), (52, 33), (68, 33), (80, 41), (100, 41), (126, 46), (100, 55), (76, 55), (66, 60), (50, 58), (30, 54)]
    l = Sh(ls)
    add("cell_lsec", "Liver sinusoidal endothelial cell", "LSEC fenestrae sinusoid fenestrated endothelium",
        body(l, depth=3.5) + nuc(60, 45.5, 13, 8.5, seed=475) + grp("".join(dot(x, y, r) for x, y, r in
              [(16, 47.5, 2.2), (23, 46, 2.5), (31, 49, 2.3), (38, 45.5, 2), (86, 47, 2.4), (94, 49.5, 2.1), (102, 46.5, 2.4), (111, 47.5, 1.7), (80, 50.5, 1.8)]), fill=F2, stroke=O, stroke_width=1.2),
        fill="#F6C1C1", accent="#8C6BB1")
    me = Sh([(4, 56), (24, 47), (42, 38), (62, 36), (80, 46), (124, 56), (90, 62), (60, 63), (30, 62)])
    add("cell_mesothelial", "Mesothelial cell", "serosa peritoneum pleura mesothelium microvilli",
        villi(36, 90, 41, 11, 9, 1.8, fill=F, jit=.15, seed=2) + body(me, depth=3.5) + nuc(62, 49, 14, 8.5, seed=477) + ves([(34, 55), (90, 55)], 2), fill="#D7E6C9")
    s = base_membrane(4, 96, 90)
    b_ = Sh(rr_k(26, 24, 48, 62, 14, seed=480, bulge=2))
    add("cell_keratinocyte_basal", "Basal keratinocyte", "basal cell epidermis stem hemidesmosome skin",
        s + body(b_) + fibres(["M34,80 Q40,58 36,32", "M66,80 Q58,60 66,32"], O, 1.1, .28) + nuc(50, 62, 15, 17, seed=481)
        + gran([(40, 34, 2.6), (48, 30, 2.2), (57, 36, 2.4), (62, 30, 1.8)], fill="{{outline}}", ring=0, shine=False)
        + "".join(line(x, 85, x + 7, 85, O, 4) for x in (31, 46.5, 62)), fill="#F4C9A8", detail="#E9B44C")
    co = [(12, 50), (30, 34), (70, 32), (90, 48), (74, 66), (28, 68)]
    s = ""
    for i, dy in enumerate((16, 2, -12)):
        sh = Sh([(x + (i - 1) * 5, 50 + (y - 50) * .34 + dy + (x - 50) * -.04) for x, y in co], t=.5)
        s += body(sh, sw=2.2, depth=2.5, base=1, mid=False, wash=.2, glw=1.3) + specks([(34 + i * 5, 50 + dy), (52, 52 + dy), (66 - i * 4, 48 + dy)], 1.3, .3)
    add("cell_corneocyte", "Corneocytes", "stratum corneum dead keratin skin barrier flakes", s, fill="#F0D9A8")
    se = rb(50, 50, 40, seed=484)
    drops = sc(se, 30, seed=5, mind=10.5, avoid=[(50, 52, 16)], margin=8)
    add("cell_sebocyte", "Sebocyte", "sebaceous gland lipid sebum skin acne",
        body(se) + "".join(circ(x, y, 5.4, fill=D, sw=1.1) + circ(x - 1.8, y - 1.8, 1.4, fill=F2, stroke=None) for x, y in drops) + nuc(50, 52, 12, seed=485), fill="#F8E6BC", detail="#F2CC8F")
    am = Sh(rr_k(36, 12, 30, 90, 8, seed=486, bulge=1.2))
    add("cell_ameloblast", "Ameloblast", "enamel forming tooth development Tomes process",
        path("M34,14 L40,2 L47,11 L54,1 L60,10 L67,3 L68,16Z", fill=D, sw=2.2) + body(am) + nuc(51, 84, 11, 13, seed=487)
        + gran([(46, 26, 2.6), (56, 30, 3), (50, 40, 2.6), (44, 36, 2), (57, 44, 2.2)], fill=D) + er(51, 62, 8, -150, -30, layers=3, gap=4), fill="#F3D3C4", detail="#E9E1C6")
    od = Sh([(48, 30), (55, 34), (64, 74), (66, 92), (54, 102), (40, 98), (38, 82), (42, 40)])
    add("cell_odontoblast", "Odontoblast", "dentin forming tooth pulp development",
        path("M14,6 Q50,-2 86,6 L84,24 Q50,31 16,24Z", fill=D, sw=2.2) + stroke("M24,7 q4,9 -1,19 M35,5 q4,10 -1,22 M62,4 q4,10 -1,22 M74,6 q4,9 -1,19", O, 1.2, stroke_opacity=.45) + tube("M48,33 C46,20 52,14 46,3", 4.6, F, 1.9)
        + body(od) + nuc(52, 84, 10, 12, seed=489) + golgi(50, 60, 0, size=11) + er(52, 84, 14, -150, -30, layers=2), fill="#F6D7B0", detail="#E9E1C6")
    ms = Sh(poly=radial(50, 50, 24, seed=490, jit=.06, bumps=[(-90, 1.0, 20, 1.3), (25, .85, 20, 1.3), (155, .95, 20, 1.3), (-30, .3, 18), (90, .35, 18)]))
    mtx = [(x, y, r) for x, y, r in [(74, 28, 10), (25, 30, 9), (52, 82, 11)]]
    add("cell_mesangial", "Mesangial cell", "kidney glomerulus matrix contractile",
        "".join(circ(x, y, r, fill=D, stroke=O, sw=1.4, fill_opacity=.6) for x, y, r in mtx) + body(ms, depth=4) + nuc(50, 50, 12.5, seed=491)
        + fibres(["M50,28 L48,36", "M70,60 L60,56", "M30,62 L40,57"], O, 1.3, .35), fill="#F4C3B4", detail="#C9D9A8")
    s = base_membrane(6, 94, 93, col=D)
    pt = Sh(rr_k(20, 34, 60, 55, 8, seed=492, bulge=1))
    add("cell_proximal_tubule", "Proximal tubule cell", "kidney nephron brush border reabsorption PTEC",
        s + villi(25, 75, 37, 23, 12, 2.2, fill=F) + body(pt) + nuc(50, 58, 13, seed=493)
        + "".join(mito(x, 78, 12, 4.6, 90) for x in (28, 36, 44, 57, 65, 72)) + ves([(30, 46), (70, 48), (38, 44)], 2.6), fill="#F2CFA8", detail=CORAL)
    ic = Sh(rr_k(18, 26, 64, 60, 18, seed=494, bulge=2))
    add("cell_intercalated", "Intercalated cell", "kidney collecting duct acid base proton secretion",
        base_membrane(8, 92, 90) + hairs(ic, .0, .22, 7, 6, 2, 1.5) + body(ic) + nuc(50, 62, 14, seed=495)
        + "".join(mito(x, y, 10, 4.4, a) for x, y, a in [(30, 46, 60), (70, 44, -60), (28, 68, 90), (73, 66, 90), (50, 39, 0)]) + badge(78, 16, "H+", 9),
        fill="#CDE3F2", detail=CORAL)
    dc = rb(50, 50, 38, seed=496, jit=.035)
    add("cell_delta", "Pancreatic δ cell", "delta cell somatostatin islet endocrine",
        body(dc) + nuc(43, 46, 15, seed=497) + gran(sc(dc, 24, seed=6, mind=8, avoid=[(43, 46, 19)], margin=6), 3, fill=D, ring=.5) + badge(80, 84, "SST", 9), fill="#DDEBC8", detail="#6FAE7B")
    s = ""
    for i in range(6):
        a = 60 * i - 90
        sh = Sh(poly=[pol(50, 50, rr, a + da) for rr, da in [(16, -28), (27, -29), (42, -28), (44, -10), (44, 10), (42, 28), (27, 29), (16, 28), (15, 0)]])
        sh = Sh([pol(50, 50, rr, a + da) for rr, da in [(17, -24), (41, -27), (44, 0), (41, 27), (17, 24)]], t=.7)
        s += body(sh, sw=2.2, depth=3, base=1.2, mid=False, glw=1.3) + nuc(*pol(50, 50, 32, a), 6.6, seed=500 + i)
    add("cell_ductal", "Ductal cells (duct cross-section)", "pancreas duct bile duct breast ductal epithelium lumen tubule cross section",
        circ(50, 50, 17, fill=D, sw=2, fill_opacity=.45) + s, fill="#F6CDBE", detail=SKY, accent="#8C6BB1")
    br = rb(50, 50, 40, seed=506, jit=.03)
    lips = sc(br, 14, seed=7, mind=15, avoid=[(36, 62, 14)], margin=9)
    add("cell_adipocyte_brown", "Brown adipocyte", "brown fat thermogenic multilocular UCP1 mitochondria",
        body(br) + "".join(circ(x, y, 7.2, fill=D, sw=1.2) + circ(x - 2.3, y - 2.3, 1.8, fill=F2, stroke=None) for x, y in lips)
        + "".join(mito(x, y, 7, 3.4, a, fill=A, op=.85) for x, y, a in [(50, 50, 20), (64, 62, -50), (34, 34, 70), (70, 34, 10), (52, 80, -10), (24, 50, 90)]) + nuc(36, 64, 10, seed=507),
        fill="#D9A679", detail="#F6DE9A", accent="#D1495B")
    bg = rb(50, 50, 40, seed=508)
    add("cell_adipocyte_beige", "Beige adipocyte", "browning brite fat inducible thermogenic adipose",
        body(bg) + circ(43, 44, 19, fill=D, sw=1.6) + circ(36, 37, 4, fill=F2, stroke=None, fill_opacity=.9)
        + "".join(circ(x, y, r, fill=D, sw=1.2) for x, y, r in [(70, 38, 8), (68, 60, 9), (48, 73, 8), (28, 68, 6)])
        + "".join(mito(x, y, 7, 3.4, a, fill=A, op=.85) for x, y, a in [(64, 76, -40), (80, 50, 80), (56, 22, 0)]) + nuc(20, 52, 7.5, 11, seed=509),
        fill="#F3D9B8", detail="#F6DE9A", accent="#E07A5F")
    s = ""
    pts = [(24, 30), (52, 22), (80, 32), (18, 58), (48, 50), (78, 60), (32, 82), (64, 80)]
    for i, (x, y) in enumerate(pts):
        sh = Sh(poly=radial(x, y, 17.5, ry=16, seed=510 + i, jit=.06))
        s += body(sh, sw=1.9, depth=2.5, base=1, mid=False, glw=1.2) + nuc(x, y, 6.5, seed=520 + i)
    add("cell_monolayer", "Cell monolayer", "confluent culture adherent cells epithelial layer top view", s, fill="#F6D7B0")


# =============================================================== reproduction, connective tissue
def tissue(add):
    ly = rb(50, 50, 39, seed=530, jit=.04)
    add("cell_leydig", "Leydig cell", "testis interstitial testosterone steroidogenic",
        body(ly) + "".join(circ(x, y, r, fill=F2, stroke=O, sw=1, fill_opacity=.8) for x, y, r in [(68, 36, 5), (74, 52, 4), (66, 68, 5), (50, 76, 4), (30, 66, 4.4), (60, 24, 3.4)])
        + g(rect(-11, -2, 22, 4, rx=1, fill=D, sw=1.1), "translate(62 58) rotate(-30)") + er(42, 46, 20, 80, 240, layers=2) + nuc(42, 44, 15, seed=531), fill="#F2D9A6", detail="#B56576")
    th = Sh(poly=ribbon([(6, 58), (30, 46), (60, 42), (94, 48), (118, 38)], [3, 18, 26, 18, 3]))
    add("cell_theca", "Theca cell", "ovary follicle androgen steroidogenic",
        body(th, depth=4) + nuc(60, 43, 13, 8, rot=-4, seed=533) + ves([(36, 48), (84, 44), (42, 42), (90, 48)], 2.6) + mito(78, 40, 8, 3.6, -10), fill="#F2C7D2")
    oo = rb(60, 60, 24, seed=535, jit=.02)
    cum = []
    for i in range(18):
        a = 20 * i; x, y = pol(60, 60, 44 + 2 * (i % 2), a)
        cum.append(small(x, y, 8.6, D, nr=.55, seed=536 + i, sw=1.6))
    for i in range(14):
        x, y = pol(60, 60, 55, 25.7 * i + 9); cum.append(small(x, y, 6.8, D, nr=.55, seed=560 + i, sw=1.4))
    add("cell_cumulus_oocyte", "Cumulus–oocyte complex", "COC egg IVF ovary follicle zona pellucida granulosa",
        "".join(cum[18:]) + "".join(cum[:18]) + circ(60, 60, 33, fill=F2, sw=2) + circ(60, 60, 33, fill=O, stroke=None, fill_opacity=.1)
        + body(oo) + nuc(52, 54, 8, seed=575) + specks(sc(oo, 20, seed=8, mind=6, avoid=[(52, 54, 11)], margin=4), 1, .3) + circ(78, 40, 4.5, fill=F, sw=1.6),
        fill="#F6D7B0", detail="#F2B8C2", accent="#8C6BB1", fill2="#FFFFFF")
    sp = rb(50, 50, 37, seed=576)
    curl = "M30,40 C44,28 40,56 54,46 S70,32 70,50 M32,58 C38,44 50,70 58,60 S72,56 66,68 M38,34 C50,36 58,28 62,38"
    add("cell_spermatocyte", "Spermatocyte", "meiosis prophase spermatogenesis testis germ cell",
        body(sp) + circ(50, 49, 27, fill=F2, sw=1.6, fill_opacity=.75) + stroke(curl, A, 3.2) + stroke(curl, O, .8, stroke_opacity=.5), fill="#CFE3F5", accent="#7A5FA8")
    sd = Sh([(48, 26), (70, 30), (80, 50), (72, 72), (50, 80), (30, 72), (22, 52), (28, 32)])
    add("cell_spermatid", "Spermatid", "spermiogenesis acrosome flagellum testis germ cell",
        stroke("M66,72 C78,82 76,96 96,94", O, 4.4) + stroke("M66,72 C78,82 76,96 96,94", F, 2) + body(sd)
        + nuc(45, 46, 15, seed=578, chrom=3, nl=0) + path("M31,38 Q34,24 52,29 Q44,32 40,38 Q34,42 31,38Z", fill=D, sw=1.6)
        + mito(66, 62, 7, 3.4, 40) + mito(60, 68, 7, 3.4, 20) + golgi(62, 38, 60, size=8), fill="#CFE3F5", detail=CORAL, accent="#7A5FA8")
    sy = Sh([(6, 36), (22, 24), (42, 30), (66, 20), (90, 28), (112, 22), (132, 36), (130, 58), (104, 62), (70, 66), (36, 62), (8, 56)])
    add("cell_syncytiotrophoblast", "Syncytiotrophoblast", "placenta syncytium villus trophoblast multinucleate hCG",
        villi(14, 124, 29, 11, 20, 2, fill=F, jit=.2, seed=3) + body(sy, depth=5)
        + "".join(nuc(x, y, 8, 6.6, rot=r, seed=580 + i) for i, (x, y, r) in enumerate([(28, 45, 10), (50, 42, -20), (72, 46, 15), (93, 40, -10), (112, 45, 30)]))
        + ves([(40, 54), (62, 34), (84, 56), (104, 34)], 2.4), fill="#E8C7D8", accent="#7A5FA8")
    fib = ["M2,%s C40,%s 80,%s 138,%s" % (y, y - 3, y + 3, y - 1) for y in (10, 18, 62, 70, 78)]
    tn = Sh(poly=ribbon([(8, 40), (40, 38), (70, 40), (100, 42), (134, 40)], [3, 9, 20, 9, 3]))
    add("cell_tenocyte", "Tenocyte", "tendon fibroblast collagen ligament",
        "".join(tube(d, 4, D, 1.3) for d in fib) + body(tn, depth=3) + nuc(70, 40, 15, 6, seed=585), fill="#F6D7B0", detail="#E9DCC0")
    hz = rb(50, 50, 40, seed=586, jit=.03)
    cav = rb(50, 50, 30, seed=587, jit=.06)
    add("cell_chondrocyte_hypertrophic", "Hypertrophic chondrocyte", "cartilage growth plate ossification collagen X",
        path(rb(50, 50, 46, seed=588).d, fill=D, sw=2.2) + body(cav, depth=4) + ves([(34, 40, 5), (62, 34, 4), (66, 62, 5.5), (38, 66, 4.5)]) + nuc(50, 50, 12, seed=589), fill="#E3F0F6", detail="#A9C9E0")
    pre = Sh(poly=ribbon([(6, 54), (30, 42), (56, 46), (80, 44), (108, 32)], [3, 16, 30, 16, 3]))
    add("cell_preadipocyte", "Preadipocyte", "adipocyte progenitor differentiation fat fibroblast-like",
        body(pre, depth=4) + nuc(52, 46, 11, 9, seed=591) + "".join(circ(x, y, r, fill=D, sw=1.2) for x, y, r in [(70, 45, 4.6), (34, 44, 3.6), (79, 41, 2.8), (66, 54, 2.6), (40, 52, 2.4)]), fill="#F6E0C0", detail="#F2CC4F")
    cf = Sh(poly=radial(60, 50, 26, ry=20, seed=592, jit=.07, bumps=[(0, 1.3, 16, 1.5), (180, 1.4, 16, 1.5), (-55, .8, 18, 1.5), (60, .7, 18, 1.5), (140, .5, 16, 1.5)]))
    matrix = ["M4,%s C34,%s 62,%s 120,%s" % (a, b, c_, d) for a, b, c_, d in [(16, 34, 4, 20), (84, 66, 98, 80), (30, 12, 30, 8), (68, 92, 74, 94)]]
    add("cell_caf", "Cancer-associated fibroblast", "CAF tumour stroma activated fibroblast extracellular matrix collagen",
        "".join(stroke(d, D, 3.4) + stroke(d, O, .9, stroke_opacity=.4) for d in matrix) + body(cf, depth=4) + nuc(60, 50, 12, 9, seed=593)
        + fibres(["M30,52 L48,50", "M72,48 L94,50", "M50,62 L68,60", "M52,38 L70,38"], O, 1.2, .35) + ves([(44, 44), (76, 58)], 2.4), fill="#F2C0A2", detail="#C98F5A", accent="#8C6BB1")


# =============================================================== nervous system and senses
def neural(add):
    del ST[:]
    soma = Sh([(48, 30), (62, 40), (66, 54), (56, 66), (42, 68), (32, 58), (32, 44), (38, 34)])
    trs = [tree(40, 38, -135, 19, 3, seed=601, stub=ST), tree(36, 56, 165, 20, 3, seed=602, stub=ST), tree(52, 34, -68, 20, 3, seed=603, stub=ST), tree(44, 64, 110, 19, 3, seed=604, stub=ST)]
    ax = "M62,56 C86,64 98,48 122,54 S148,60 158,52"
    o1, f1 = arbor(trs, extra=[(ax, 4)], soma=soma)
    var = [(84, 58), (104, 49), (128, 55), (148, 57), (158, 52)]
    add("cell_neuron_dopaminergic", "Dopaminergic neuron", "dopamine midbrain substantia nigra Parkinson neuromelanin",
        o1 + f1 + boutons(var, 3.6) + shade(soma, F, base=0, depth=4, wash=.2) + nuc(47, 48, 10, seed=605)
        + gran([(56, 56, 2.6), (40, 60, 2.2), (57, 44, 2), (48, 62, 1.8)], fill="{{outline}}", ring=0, shine=False)
        + gran([(100, 40, 2.4), (132, 46, 2.4), (86, 68, 2.2), (150, 46, 2)], fill=D), fill="#F2C9A0", detail=RED)
    soma = rb(50, 60, 13, ry=17, seed=606)
    t1 = [tree(50, 22, -125, 12, 3, seed=607, stub=ST), tree(50, 22, -55, 12, 3, seed=608, stub=ST)]
    o1, f1 = arbor(t1, widths=(3.6, 2.6, 2), extra=[("M50,46 V22", 4.4), ("M50,74 V100", 3.8), ("M50,100 L40,111 M50,100 L60,111 M50,100 V113", 2.8)], soma=soma)
    add("cell_neuron_bipolar", "Bipolar neuron", "retina olfactory vestibular nerve cell",
        o1 + f1 + shade(soma, F, base=0, depth=4, wash=.2) + nuc(50, 60, 9, 11, seed=609) + boutons([(40, 111), (50, 114), (60, 111)], 3), fill="#C9E4D6")
    soma = rb(50, 70, 13, seed=610)
    t1 = [tree(*pol(50, 70, 9, a), a, 18, 2, seed=611 + i, spread=34, stub=ST) for i, a in enumerate((150, 90, 30, 200))]
    o1, f1 = arbor(t1, widths=(3.8, 2.6), extra=[("M50,58 V20", 2.6), ("M6,22 Q50,14 94,20", 2.4)], soma=soma)
    add("cell_neuron_granule", "Cerebellar granule cell", "granule neuron parallel fibre cerebellum",
        o1 + f1 + shade(soma, F, base=0, depth=4, wash=.2) + nuc(50, 70, 9.5, seed=615), fill="#F2B8C2")
    soma = rb(56, 50, 13, seed=616)
    t1 = [tree(*pol(56, 50, 9, a), a, 17, 3, seed=617 + i, spread=28, stub=ST) for i, a in enumerate((-90, -30, 40, 100, 160, -150))]
    o1, f1 = arbor(t1, widths=(4, 2.8, 2), soma=soma)
    spines = []
    rnd = random.Random(5)
    for i in range(26):
        a = rnd.uniform(0, 360); r = rnd.uniform(22, 40); x, y = pol(56, 50, r, a); spines.append((x, y, 1.7))
    add("cell_neuron_medium_spiny", "Medium spiny neuron", "MSN striatum GABAergic dendritic spines basal ganglia Huntington",
        o1 + f1 + grp("".join(dot(*s) for s in spines), fill=D, stroke=O, stroke_width=1) + shade(soma, F, base=0, depth=4, wash=.2) + nuc(56, 50, 8.5, seed=624), fill="#C8D3F2", detail=VIOLET)
    soma = rb(46, 36, 12, seed=625)
    t1 = [tree(*pol(46, 36, 8, a), a, 16, 3, seed=626 + i, stub=ST) for i, a in enumerate((-90, -150, 170, -30))]
    targets = [(36, 92), (80, 80), (122, 92)]
    ax = "M54,44 C70,56 50,66 36,76 M62,56 C80,58 84,64 80,70 M68,56 C96,48 120,60 122,78"
    o1, f1 = arbor(t1, widths=(3.6, 2.6, 1.8), extra=[(ax, 3)], soma=soma)
    add("cell_neuron_basket", "Basket cell", "interneuron GABAergic parvalbumin perisomatic inhibition",
        "".join(body(rb(x, y, 14, seed=630 + i), fill=D, sw=2.1, depth=3, base=1, mid=False) + nuc(x, y + 2, 6, seed=633 + i) for i, (x, y) in enumerate(targets))
        + o1 + f1 + "".join(boutons([pol(x, y, 15, a) for a in (-150, -100, -50, 0 if i == 9 else 190, -10)], 2.8) for i, (x, y) in enumerate(targets))
        + shade(soma, F, base=0, depth=4, wash=.2) + nuc(46, 36, 8, seed=636), fill="#F4B5A0", detail="#D5DCF5")
    soma = rb(70, 40, 12, ry=10, seed=637)
    t1 = [tree(*pol(70, 40, 8, a), a, 15, 3, seed=638 + i, spread=40, stub=ST) for i, a in enumerate((60, 90, 130, 40))]
    o1, f1 = arbor(t1, widths=(3.6, 2.6, 1.8), extra=[("M60,38 C40,30 26,44 6,34", 3.2), ("M80,38 C100,30 114,44 134,34", 3.2)], soma=soma)
    add("cell_horizontal", "Horizontal cell", "retina interneuron outer plexiform lateral inhibition",
        o1 + f1 + boutons([(6, 34), (134, 34), (26, 39), (112, 39)], 3.2) + shade(soma, F, base=0, depth=3, wash=.2) + nuc(70, 40, 7.5, 6.5, seed=642), fill="#BFE0D2")
    soma = rb(50, 24, 13, seed=643)
    t1 = [tree(50, 40, a, 21, 3, seed=644 + i, spread=42, stub=ST) for i, a in enumerate((35, 90, 145, 62, 118))]
    o1, f1 = arbor(t1, widths=(3.4, 2.4, 1.7), extra=[("M50,30 V44", 5.5)], soma=soma)
    add("cell_amacrine", "Amacrine cell", "retina interneuron inner plexiform starburst",
        o1 + f1 + shade(soma, F, base=0, depth=4, wash=.2) + nuc(50, 24, 8.5, seed=650), fill="#D9C8F0")
    mg = Sh([(34, 6), (50, 9), (66, 6), (62, 14), (54, 24), (55, 44), (68, 52), (70, 64), (58, 70), (55, 90), (66, 112), (78, 122), (62, 124), (50, 117), (38, 124), (22, 122), (34, 112), (45, 90), (43, 70), (32, 62), (34, 50), (46, 42), (46, 24), (38, 14)])
    add("cell_muller_glia", "Müller glia", "Mueller cell retina radial glia",
        hairs(mg, .99, .06, 6, 5, 1.4, 0) + body(mg, depth=3.5) + fibres(["M50,14 V42", "M50,74 V112"], O, 1, .25)
        + stroke("M54,32 l10,-4 M46,80 l-11,3 M55,96 l11,-3 M45,34 l-9,3", F, 3) + nuc(52, 58, 9.5, 11, seed=652), fill="#A9D3C0")
    s = base_membrane(2, 98, 96, col=D)
    for i in range(3):
        sh = Sh(rr_k(5 + 31 * i, 34, 29, 60, 7, seed=655 + i, bulge=.6))
        s = s + cilia(10 + 31 * i, 29 + 31 * i, 36, 24, 6, 1.5, seed=660 + i) + body(sh, sw=2.2, depth=3, base=1.2, mid=False) + nuc(19.5 + 31 * i, 70, 9, 11, seed=663 + i)
    add("cell_ependymal", "Ependymal cells", "ventricle lining cerebrospinal fluid cilia ependyma CSF", s, fill="#CDE3F2", detail="#C9A0C9")
    soma = rb(50, 50, 13, seed=666)
    t1 = [tree(*pol(50, 50, 9, a), a, 22, 3, seed=667 + i, spread=36, curl=9, stub=ST) for i, a in enumerate((-100, -10, 70, 170))]
    o1, f1 = arbor(t1, widths=(3.4, 2.4, 1.7), soma=soma, sw=1.9)
    add("cell_opc", "Oligodendrocyte precursor cell", "OPC NG2 glia progenitor myelination",
        o1 + f1 + shade(soma, F, base=0, depth=4, wash=.2) + nuc(50, 50, 9, seed=671), fill="#F6D49A", accent="#7B8CDE")
    s = base_membrane(14, 86, 130, col=D) + rect(16, 3, 68, 7, rx=3.5, fill=D, sw=2)
    rg = Sh([(46, 8), (54, 8), (52, 40), (54, 70), (64, 92), (68, 108), (58, 118), (54, 128), (46, 128), (42, 118), (32, 108), (36, 92), (46, 70), (48, 40)])
    add("cell_radial_glia", "Radial glial cell", "neural stem cell cortex development neurogenesis scaffold",
        s + body(rg, depth=3.5) + nuc(50, 102, 12, 13, seed=672) + small(68, 56, 10, F2, nr=.55, seed=673, sw=1.8) + small(33, 34, 9, F2, nr=.55, seed=674, sw=1.8),
        fill="#C9E4D6", detail="#C9A0C9")
    s = ""
    for i in range(8):
        a = 45 * i - 90
        sh = Sh([pol(50, 50, rr, a + da) for rr, da in [(9, -9), (22, -19), (36, -21), (45, 0), (36, 21), (22, 19), (9, 9)]], t=.8)
        s += body(sh, sw=1.9, depth=2.4, base=1, mid=False, glw=1.2) + nuc(*pol(50, 50, 33, a), 5.4, 8.4, rot=a + 90, seed=675 + i)
    add("cell_neural_rosette", "Neural rosette", "neural progenitor stem cells neuroepithelium iPSC differentiation organoid",
        s + circ(50, 50, 6, fill=F2, sw=1.8), fill="#CFE3F5")
    soma = Sh(poly=radial(50, 52, 15, seed=683, jit=.14))
    t1 = [tree(*pol(50, 52, 10, a), a, 23, 3, seed=684 + i, spread=26, shrink=.65, stub=ST) for i, a in enumerate((-90, -40, 8, 55, 105, 150, 200, 250))]
    o1, f1 = arbor(t1, widths=(7, 4.4, 2.6), soma=soma)
    add("cell_astrocyte_reactive", "Reactive astrocyte", "astrogliosis activated astrocyte GFAP injury neuroinflammation",
        o1 + f1 + shade(soma, F, base=0, depth=4.5, wash=.2) + nuc(50, 52, 10, seed=692) + fibres(["M50,36 V18", "M62,58 L78,70", "M38,58 L22,70"], D, 1.6, .9), fill="#F2B177", detail=RED)
    mgl = Sh(poly=radial(50, 52, 32, seed=693, jit=.08, bumps=[(-40, .36, 24, 1.3), (60, .28, 26, 1.3), (165, .42, 22, 1.3), (250, .2, 24)]))
    add("cell_microglia_activated", "Activated microglia", "amoeboid reactive microglia neuroinflammation phagocytic CNS",
        body(mgl, depth=5, runs=2) + ves([(66, 44, 5), (58, 68, 4.4), (34, 66, 3.4), (30, 40, 2.6)]) + specks([(66, 44), (59, 69), (34, 66)], 2.2, .6)
        + nucsh(bean(45, 49, 12, 9, notch=40, depth=.45, seed=13), seed=14, nl=0), fill="#A9D3C0", accent="#6C6FA8")
    soma = rb(52, 50, 16, seed=694)
    ax = "M38,56 C26,66 18,60 8,70"
    o1, f1 = arbor([[""]], extra=[(ax, 4), ("M66,44 C80,36 84,26 96,26", 3.4), ("M58,66 Q64,76 62,86", 2.6)], soma=soma)
    gcn = "M8,70 L1,62 M8,70 L0,73 M8,70 L5,81"
    add("cell_neuron_immature", "Immature neuron (neurite outgrowth)", "developing neuron growth cone axon outgrowth differentiation iPSC",
        stroke(gcn, O, 2.4) + stroke("M96,26 L102,18 M96,26 L106,27 M96,26 L101,35 M62,86 L58,94 M62,86 L68,93", O, 2) + o1 + f1
        + boutons([(8, 70), (96, 26)], 4) + shade(soma, F, base=0, depth=4.5, wash=.2) + nuc(52, 49, 11, seed=695), fill="#F6D7B0")
    mk = Sh(poly=radial(50, 40, 32, ry=23, seed=696, jit=.05))
    term = Sh([(14, 66), (30, 72), (50, 66), (70, 74), (88, 68), (84, 82), (50, 86), (18, 80)])
    add("cell_merkel", "Merkel cell", "touch receptor skin mechanosensory epidermis",
        tube("M50,80 C50,92 66,92 70,100", 6, D, 1.8) + body(term, fill=D, sw=2, depth=3, base=1, mid=False) + hairs(mk, .55, .4, 6, 8, 2.4, 1.5)
        + body(mk, depth=4) + nucsh(bean(42, 38, 14, 10, notch=90, depth=.35, seed=15), seed=16, nl=1) + gran([(x, 55, 2.4) for x in (30, 39, 48, 57, 66, 74)] + [(66, 47, 2), (73, 41, 2)], fill=RED_), fill="#F6D7B0", detail="#F2CC8F", accent="#7B8CDE")
    ol = Sh([(46, 26), (54, 26), (55, 50), (64, 62), (64, 78), (54, 88), (46, 88), (36, 78), (36, 62), (45, 50)])
    add("cell_olfactory_neuron", "Olfactory sensory neuron", "smell receptor nose olfactory epithelium cilia",
        stroke("M50,22 C38,18 24,24 16,14 M50,21 C44,10 32,12 30,3 M50,21 C52,10 44,8 50,1 M50,21 C58,12 70,12 70,3 M50,22 C62,18 74,26 84,14", O, 2.2)
        + circ(50, 24, 6.5, fill=F, sw=2) + tube("M50,86 C50,100 40,104 44,118", 3.4, F, 1.8) + body(ol, depth=3.5) + nuc(50, 71, 9.5, 11, seed=697)
        + gran([(16, 14, 2.4), (30, 3, 2.4), (70, 3, 2.4), (84, 14, 2.4)], fill=D), fill="#D9C8F0", detail=CORAL)
    s = ""
    for i, (kn, col) in enumerate([([(30, 14), (38, 30), (44, 60), (38, 90), (22, 94), (14, 66), (20, 30)], F), ([(44, 14), (58, 26), (66, 58), (60, 90), (40, 92), (40, 60), (38, 30)], D), ([(64, 14), (72, 28), (86, 58), (80, 90), (62, 92), (64, 60), (52, 28)], F)]):
        s += body(Sh(kn), fill=col, sw=2.1, depth=3, base=1, mid=False) + nuc(*[(28, 70), (52, 68), (73, 70)][i], 6.5, 10, seed=698 + i)
    add("cell_taste", "Taste receptor cells", "taste bud gustatory tongue microvilli",
        stroke("M30,16 l-2,-13 M36,18 l3,-13 M48,16 l0,-13 M55,20 l4,-13 M66,16 l1,-13 M72,22 l6,-12", O, 2.2) + s
        + tube("M26,96 Q50,106 76,94", 3.6, A, 1.6), fill="#F4B8B0", detail="#F2CC8F", accent="#7B8CDE")
    s = base_membrane(4, 116, 90, col=D)
    for i in range(3):
        sh = Sh(rr_k(8 + 35 * i, 42, 34, 45, 8, seed=705 + i, bulge=.5))
        s += (villi(14 + 35 * i, 36 + 35 * i, 44, 22, 6, 1.9, fill=F) + body(sh, sw=2.2, depth=3, base=1.2, mid=False) + nuc(25 + 35 * i, 74, 9.5, 8, seed=708 + i)
              + "".join(g(ell(0, 0, 2.2, 4.6, fill=A, sw=1), "translate(%s %s)" % (n(x + 35 * i), n(y))) for x, y in [(17, 50), (25, 47), (33, 51), (21, 60), (31, 61)]))
    add("cell_rpe", "Retinal pigment epithelium", "RPE melanin retina photoreceptor support macular degeneration", s, fill="#E7B98F", accent="#5B4636", detail="#C9A0C9")


RED_ = "{{accent}}"


# =============================================================== tumour cells
def tumour(add):
    b = Sh(poly=radial(52, 50, 30, seed=720, jit=.12, bumps=[(20, .3, 24), (165, .25, 24)]))
    inv = [(84, 68, 30), (70, 82, 60), (50, 88, 92)]
    add("cell_tumor_invasive", "Invasive tumour cell (invadopodia)", "cancer invasion metastasis invadopodia matrix degradation MMP",
        stroke("M2,86 Q30,82 44,88 M64,90 Q84,86 108,78", D, 5) + "".join(tube("M%s L%s" % (P(*pol(52, 50, 24, a)), P(x, y)), 4.4, F, 2) for x, y, a in inv)
        + body(b, depth=5) + nucsh(Sh(poly=radial(48, 46, 16, seed=721, jit=.15, bumps=[(60, -.22, 26)])), seed=17, nl=2)
        + gran([(78, 90, 2), (92, 76, 2.4), (58, 96, 1.8), (98, 68, 1.6)], fill=RED_), fill="#E7A6B4", accent="#8C6BB1", detail="#C9A77A")
    b = Sh(poly=radial(52, 50, 27, seed=722, jit=.1, bumps=[(-50, 1.0, 17, 1.6), (25, .9, 16, 1.6), (125, .75, 18, 1.6), (195, 1.05, 16, 1.6)]))
    add("cell_melanoma", "Melanoma cell", "skin cancer melanocyte tumour pigment BRAF",
        body(b, depth=5) + nucsh(Sh(poly=radial(48, 50, 15, seed=723, jit=.14)), seed=18, nl=2)
        + gran(sc(b, 16, seed=9, mind=7, avoid=[(48, 50, 17)], margin=4), 2.3, fill="{{detail}}"), fill="#D9A98C", detail="#4F3B34", accent="#8C6BB1")
    del ST[:]
    soma = Sh(poly=radial(50, 50, 20, seed=724, jit=.2))
    t1 = [tree(*pol(50, 50, 12, a), a, 25, 2, seed=725 + i, spread=30, curl=8, stub=ST) for i, a in enumerate((-110, -20, 60, 150, 215))]
    o1, f1 = arbor(t1, widths=(6, 2.8), soma=soma)
    add("cell_glioma", "Glioma cell", "glioblastoma GBM brain tumour cancer astrocytoma",
        o1 + f1 + shade(soma, F, base=0, depth=5, wash=.2) + nucsh(Sh(poly=radial(50, 50, 12, seed=730, jit=.18)), seed=19, nl=2), fill="#C9B1E0", accent="#7A4F8F")
    def tum(seed, extra_under="", extra=""):
        b = Sh(poly=radial(50, 50, 33, seed=seed, jit=.09, bumps=[(40, .1, 30), (170, .12, 30), (275, .1, 26)]))
        return extra_under(b) + body(b, depth=5) + nucsh(Sh(poly=radial(47, 50, 17, seed=seed + 1, jit=.14, bumps=[(60, -.2, 26)])), seed=20, nl=2) + extra
    antigen = Part((dict(stroke=O, stroke_width=3.6, fill=N, stroke_linecap="round"), '<path d="M0 2V-7"%s/>'), (dict(fill=D, stroke=O, stroke_width=1.2), '<polygon points="0,-15 4.6,-10 0,-5.6 -4.6,-10"%s/>'))
    add("cell_tumor_antigen", "Antigen-positive tumour cell", "tumour associated antigen target expressing cancer HER2 CD19",
        tum(731, lambda b: around(b, 11, antigen, start=.02)), fill="#E7A6B4", detail=GOLD, accent="#8C6BB1")
    add("cell_tumor_pdl1", "PD-L1-positive tumour cell", "checkpoint immune evasion PD-L1 cancer",
        tum(733, lambda b: around(b, 9, tbar(6, 3.8, 2.2, fill=D), start=.02), badge(82, 84, "PDL1", 9)), fill="#E7A6B4", detail="#3F8F86", accent="#8C6BB1")
    add("cell_tumor_antigen_loss", "Antigen-loss tumour cell", "immune escape resistance antigen negative relapse",
        tum(735, lambda b: around(b, 3, antigen, start=.6, span=.3), ""), fill="#D9C3CC", detail=GOLD, accent="#8C6BB1")
    b = Sh(poly=radial(50, 50, 34, seed=737, jit=.1))
    add("cell_tumor_resistant", "Drug-resistant tumour cell", "resistance efflux pump persister chemotherapy escape",
        body(b, depth=5) + nucsh(Sh(poly=radial(45, 48, 16, seed=738, jit=.14)), seed=21, nl=2)
        + "".join(g(rect(-6, -4.5, 12, 9, rx=3, fill=D, sw=1.8), "translate(%s %s) rotate(%s)" % (n(b.toward(a)[0]), n(b.toward(a)[1]), n(a))) for a in (-30, 40, 110, 200))
        + "".join(arrow(*pol(50, 50, 30, a), *pol(50, 50, 52, a), color=O, w=2, s=5.5) + circ(*pol(50, 50, 57, a), 3.6, fill=F2, sw=1.4) for a in (-30, 40, 110, 200)),
        fill="#E7A6B4", detail=VIOLET, accent="#8C6BB1", fill2="#FFFFFF")
    pts = [(34, 36, 19), (64, 30, 17), (78, 58, 18), (50, 64, 21), (24, 66, 16)]
    s = ""
    for i, (x, y, r) in enumerate(pts):
        s += body(Sh(poly=radial(x, y, r, seed=740 + i, jit=.11)), depth=3.5, sw=2.2) + nucsh(Sh(poly=radial(x, y, r * .5, seed=746 + i, jit=.18)), seed=22 + i, nl=1, chrom=2)
    add("cell_tumor_cluster", "Tumour cell cluster", "cancer cells nest colony neoplasm carcinoma",
        base_membrane(4, 100, 90, col=D) + s, fill="#E7A6B4", accent="#8C6BB1", detail="#C9A77A")


# =============================================================== cell states
def states(add):
    def phase(label, inner, r=38, seed=1, fill=F):
        b = rb(50, 50, r, seed=seed, jit=.02)
        return body(b) + inner + badge(82, 84, label)
    def loose(cx, cy, r, k, seed):
        rnd = random.Random(seed)
        return "".join(stroke("M%s q5,-6 10,0 q4,6 8,1" % P(cx + rnd.uniform(-r, r) * .7 - 9, cy + rnd.uniform(-r, r) * .7), O, 1.5, stroke_opacity=.55) for _ in range(k))
    add("cell_phase_g1", "Cell in G1 phase", "cell cycle gap 1 growth interphase",
        phase("G1", nuc(48, 47, 17, seed=751, chrom=0) + loose(48, 47, 13, 6, 3) + ves([(70, 30), (28, 68)], 2.4), r=34, seed=750), fill="#CFE3F5")
    xs = lambda x, y, s: stroke("M%s l%s %s m0 %s l%s %s" % (P(x - 3 * s, y - 4 * s), n(6 * s), n(8 * s), n(-8 * s), n(-6 * s), n(8 * s)), O, 2.2)
    add("cell_phase_s", "Cell in S phase", "cell cycle DNA synthesis replication interphase EdU BrdU",
        phase("S", nuc(48, 47, 22, seed=753, chrom=0, nl=0) + stroke("M34,40 q6,-6 12,0 t12,0 M34,54 q6,6 12,0 t12,0 M40,47 q5,-4 10,0 t10,0", O, 1.7)
              + stroke("M34,43 q6,-6 12,0 t12,0", F2, 1.7), r=38, seed=752), fill="#F6D7B0")
    add("cell_phase_g2", "Cell in G2 phase", "cell cycle gap 2 pre-mitotic duplicated centrosome interphase",
        phase("G2", nuc(48, 48, 24, seed=755, nl=2, chrom=5) + aster(24, 22, 8, 7, 10) + aster(72, 20, 8, 7, 0), r=40, seed=754), fill="#DCCFF0")
    b = rb(50, 50, 40, seed=756)
    ch = [(36, 40, -40), (56, 36, 30), (64, 52, 80), (52, 64, -20), (36, 58, 55), (48, 49, 10)]
    add("cell_prometaphase", "Prometaphase cell", "mitosis nuclear envelope breakdown chromosomes M phase",
        body(b) + circ(50, 50, 27, fill=N, stroke=O, sw=1.6, stroke_dasharray="4 6", stroke_opacity=.55)
        + "".join(line(14, 50, x, y, O, .9, stroke_opacity=.45) + line(86, 50, x, y, O, .9, stroke_opacity=.45) for x, y, a in ch)
        + aster(14, 50, 7, 6, 0) + aster(86, 50, 7, 6, 30)
        + "".join(g(stroke("M-5,-5 Q0,0 -5,5 M5,-5 Q0,0 5,5", O, 6) + stroke("M-5,-5 Q0,0 -5,5 M5,-5 Q0,0 5,5", A, 3.4), "translate(%s %s) rotate(%s)" % (x, y, a)) for x, y, a in ch),
        fill="#F6D7B0")
    dv = Sh(poly=radial(60, 45, 52, ry=30, seed=757, jit=.015, bumps=[(90, -.7, 36, 1.2), (270, -.7, 36, 1.2)]))
    add("cell_cytokinesis", "Cytokinesis", "cell division cleavage furrow midbody contractile ring abscission",
        body(dv, depth=5) + nuc(28, 45, 14, 17, seed=758) + nuc(92, 45, 14, 17, seed=759)
        + stroke("M50,42 H70 M50,45 H70 M50,48 H70", O, 1.2, stroke_opacity=.5) + stroke("M60,34 V56", D, 3.4), fill="#F6D7B0", detail=CORAL)
    b = rb(50, 50, 32, seed=760, jit=.015)
    add("cell_quiescent", "Quiescent cell", "G0 resting dormant non-dividing stem cell",
        body(b, wash=.14) + nuc(50, 52, 20, seed=761, chrom=6, nl=0) + text("Z", 76, 20, 15, O, 3) + text("Z", 90, 8, 10, O, 2.4) + badge(82, 80, "G0"), fill="#D9DCE6", accent="#8A8FB5")
    b = Sh(poly=radial(50, 50, 38, seed=762, jit=.05, waves=[(14, .025, 0)]))
    add("cell_ferroptotic", "Ferroptotic cell", "ferroptosis iron lipid peroxidation GPX4 cell death",
        body(b) + "".join(mito(x, y, 8, 5.4, a, fill=D, op=1) for x, y, a in [(30, 38, 30), (70, 34, -40), (72, 66, 20), (34, 70, -20), (52, 24, 80)])
        + nuc(50, 52, 15, seed=763) + "".join(spark(x, y, 7, D, 8, 2) for x, y in [(14, 24), (86, 20), (92, 70), (16, 80)])
        + badge(52, 80, "FE", 8), fill="#F1D9A5", detail="#C4603C", accent="#7B8CDE")
    b = rb(50, 50, 38, seed=764, jit=.11)
    hx = lambda x, y, r: hexagon_(x, y, r)
    add("cell_virus_infected", "Virus-infected cell", "infection viral replication host budding virions",
        body(b) + nuc(40, 46, 15, seed=765) + "".join(hx(x, y, r) for x, y, r in [(64, 36, 6), (70, 52, 5.4), (60, 64, 6), (46, 72, 5), (30, 66, 4.6), (56, 50, 4.4)])
        + "".join(hx(x, y, r) for x, y, r in [(94, 30, 6), (100, 56, 5), (86, 86, 6), (8, 20, 5.4)]), fill="#F6D7B0", detail="#D1495B")
    b = rb(50, 50, 39, seed=766)
    rodb = lambda x, y, a: g(rect(-9, -4, 18, 8, rx=4, fill=D, sw=1.6) + line(-4, 0, 4, 0, O, 1, stroke_opacity=.5), "translate(%s %s) rotate(%s)" % (x, y, a))
    add("cell_bacteria_infected", "Cell with intracellular bacteria", "infection phagosome Salmonella Listeria Mycobacterium host pathogen",
        body(b) + nuc(34, 42, 14, seed=767) + circ(64, 40, 13, fill=F2, sw=1.4, fill_opacity=.7) + rodb(64, 37, 20) + rodb(62, 46, -30)
        + rodb(58, 68, -12) + rodb(34, 70, 40) + rodb(76, 60, 70), fill="#F6D7B0", detail="#6FAE7B")
    sy = Sh(poly=radial(60, 50, 48, ry=34, seed=768, jit=.08, waves=[(5, .05, 20)]))
    add("cell_syncytium", "Syncytium", "cell fusion multinucleate viral fusion spike giant",
        body(sy, depth=5) + "".join(nuc(x, y, 9.5, 8.5, rot=i * 40, seed=770 + i) for i, (x, y) in enumerate([(36, 40), (58, 32), (82, 42), (44, 64), (68, 60), (88, 64)])), fill="#D5C6EC", accent="#6C5BA8")
    b = rb(50, 50, 39, seed=780)
    add("cell_gfp", "Fluorescent reporter cell", "GFP RFP positive transfected labelled glowing marker expressing",
        "".join(line(*pol(50, 50, 44, a), *pol(50, 50, 52, a), D, 3.4) for a in range(0, 360, 30)) + body(b, fill=D) + nuc(48, 50, 17, seed=781), fill="#F6D7B0", detail="#7FCB6B", accent="#3F8F86")
    plasmid = lambda x, y, r: circ(x, y, r, fill=N, stroke=O, sw=5) + circ(x, y, r, fill=N, stroke=D, sw=2.6) + stroke("M%s A%s %s 0 0 1 %s" % (P(x, y - r), r, r, P(x + r, y)), A, 2.6)
    add("cell_transfected", "Transfected cell", "plasmid delivery engineered expression transformation",
        body(rb(50, 50, 39, seed=782)) + nuc(42, 52, 17, seed=783) + plasmid(69, 36, 9) + plasmid(68, 66, 7.5) + plasmid(40, 25, 6.5), fill="#F6D7B0", detail="#3F8F86", accent="#7B8CDE")
    add("cell_knockout", "Knockout cell", "gene knockout CRISPR KO deletion engineered",
        body(rb(50, 50, 39, seed=784)) + nuc(50, 50, 22, seed=785, nl=0) + circ(74, 74, 14, fill=F2, sw=2.4) + stroke("M67,67 L81,81 M81,67 L67,81", D, 4), fill="#D9DCE6", accent="#8A8FB5", detail=RED)
    b = rb(50, 50, 39, seed=786)
    add("cell_stressed", "Stressed cell (stress granules)", "stress granules integrated stress response oxidative heat shock",
        body(b) + nuc(46, 50, 15, seed=787) + gran([(70, 34, 4.4), (74, 58, 3.6), (58, 74, 4.6), (30, 68, 3.4), (26, 40, 4), (52, 24, 3), (66, 48, 2.4)], fill=D, ring=.7)
        + spark(92, 18, 9, D, 8, 2.4), fill="#F6D7B0", detail="#8E6BB8", accent="#7B8CDE")
    add("cell_hypoxic", "Hypoxic cell", "low oxygen HIF tumour core ischaemia",
        body(rb(50, 50, 39, seed=788), wash=.12) + nuc(48, 50, 18, seed=789) + mito(72, 36, 11, 5, 40, op=.6) + mito(70, 68, 11, 5, -30, op=.6)
        + badge(78, 14, "O2", 9) + line(62, 24, 94, 4, D, 3.4), fill="#C6D2E4", detail="#D1495B", accent="#6C6FA8")
    b = rb(50, 50, 38, seed=790, jit=.05)
    frag_ = [(88, 30, 5), (96, 52, 3.4), (86, 76, 6), (70, 92, 3.2), (100, 70, 2.4), (94, 14, 3)]
    add("cell_lysed", "Lysed cell", "lysis membrane rupture death cytolysis release",
        path(b.d, fill=F, sw=2.4, stroke_dasharray="34 13") + nuc(46, 52, 14, seed=791, gl=False) + ves([(68, 40, 4), (58, 70, 3.4), (32, 36, 3)])
        + "".join(circ(x, y, r, fill=F, sw=1.6) for x, y, r in frag_) + specks([(72, 56), (80, 46), (76, 66), (90, 64), (82, 58), (104, 40)], 1.8, .5), fill="#E3D3C4")
    add("cell_micronucleus", "Cell with micronucleus", "genomic instability DNA damage cGAS mitotic error",
        body(rb(50, 50, 39, seed=792)) + nuc(44, 48, 21, seed=793) + nuc(73, 68, 7.5, seed=794) + ves([(70, 30), (30, 74)], 2), fill="#F6D7B0")
    s = ""
    for i, (x, y, r) in enumerate([(26, 30, 15), (62, 22, 12), (86, 46, 16), (48, 54, 18), (20, 70, 13), (74, 76, 14), (44, 86, 10)]):
        s += small(x, y, r, F, seed=795 + i, nr=.5)
    add("cell_suspension", "Suspension cells", "cells in suspension culture lymphocytes floating population", s, fill="#CFE3F5")
    flat = Sh([(4, 62), (20, 56), (40, 52), (54, 38), (72, 38), (86, 52), (106, 57), (126, 62)], t=.8)
    add("cell_adherent", "Adherent cell (side view)", "attached cell on substrate culture dish focal adhesion",
        rect(0, 64, 130, 12, rx=3, fill=D, sw=2.2) + body(flat, depth=3.5) + nuc(63, 50, 14, 9, seed=802) + stroke("M16,62 h8 M38,62 h8 M82,62 h8 M106,62 h8", O, 4.4), fill="#F6D7B0", detail="#CFE3F5")


def hexagon_(x, y, r):
    return poly(regpts(x, y, r, 6), fill=D, sw=1.6) + circ(x, y, r * .3, fill=O, stroke=None, fill_opacity=.45)
