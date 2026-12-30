"""The Cells category: illustrated cell icons (writes backend/analysis_ui/icons/cells.json).

One look for the whole set (see cell_art.py): light from the upper left, a soft
shadow crescent on the lower right, a pale wash and a gloss arc on the lit side,
nuclei with envelope, chromatin and nucleolus, organelles as low-contrast hints.
Slots: fill = cell body, accent = nucleus, detail = third colour, outline,
fill2 = highlights (white by default; in a few icons also a pale second body).
"""
from lib import *
from cell_art import *

L = Lib("Cells", 10, "cells.json")


# Measured bounding boxes (x0, y0, x1, y1, strokes included) of drawings that are scaled/centred into their view box.
BOX = {"cell_immune_synapse": (-3, 4, 140, 93), "cell_melanocyte": (10, 18, 96, 94), "cell_satellite": (3, 14, 148, 67), "cell_osteoblast": (4, 16, 116, 89), "cell_pericyte": (2, 20, 158, 74), "cell_esc_colony": (2, 18, 118, 86), "cell_pyroptotic": (12, 6, 97, 90), "cell_spermatogonium": (4, 34, 96, 92), "cell_neuron": (-6, -7, 156, 102), "cell_neuron_myelinated": (-2, 6, 178, 82), "cell_neuron_pyramidal": (6, 14, 99, 148), "cell_neuron_purkinje": (-2, 22, 113, 158), "cell_interneuron": (14, 16, 84, 98), "cell_neuron_motor": (-2, 8, 176, 90), "cell_astrocyte": (-2, 4, 100, 98), "cell_microglia": (3, 12, 100, 96)}


def add(id, name, kw, svg, vb=(100, 100), **c):
    if id in BOX and not os.environ.get("CELLS_NOFIT"): svg = fitted(svg, BOX[id], vb)
    c.setdefault("fill2", WHITE); L.add(id, name, kw, svg, vb=vb, **c)


def rb(cx=50, cy=50, r=38, ry=None, seed=1, jit=0.03, bumps=(), waves=(), rot=0):
    """A soft, slightly irregular round/oval body."""
    return Sh(poly=radial(cx, cy, r, bumps=bumps, ry=ry, jit=jit, seed=seed, rot=rot, waves=waves))


def bean(cx, cy, r, ry=None, notch=90, depth=0.5, width=62, rot=0, seed=1, jit=0.03):
    """A kidney/bean shape with its notch facing notch degrees."""
    return Sh(poly=radial(cx, cy, r, ry=ry or r * 0.82, bumps=[(notch, -depth, width)], jit=jit, seed=seed, rot=rot))


def fitted(svg, bbox, vb, margin=3.0):
    """Scale and centre a drawing whose measured bounding box is bbox = (x0, y0, x1, y1) into the view box."""
    x0, y0, x1, y1 = bbox; s = min((vb[0] - 2 * margin) / (x1 - x0), (vb[1] - 2 * margin) / (y1 - y0), 1.0)
    return g(svg, "translate(%s %s) scale(%s)" % (n(vb[0] / 2 - s * (x0 + x1) / 2), n(vb[1] / 2 - s * (y0 + y1) / 2), "%.3g" % s))


def sc(sh, k, seed=1, mind=6, avoid=(), margin=5): return inside(sh, k, seed=seed, mind=mind, avoid=avoid, margin=margin)
def chain(*parts): return "".join(parts)
def dash(d, color=O, w=1.2, op=0.5, da="2 2.5"): return stroke(d, color, w, stroke_opacity=op, stroke_dasharray=da)
def tube(d, w, fill=F, sw=1.2): return stroke(d, O, w + 2 * sw) + stroke(d, fill, w)
def arrowhead(x, y, ang, s=5, color=D):
    a = math.radians(ang); c, sn = math.cos(a), math.sin(a)
    pts = [(x + s * c, y + s * sn), (x - s * 0.7 * c - s * 0.75 * sn, y - s * 0.7 * sn + s * 0.75 * c), (x - s * 0.7 * c + s * 0.75 * sn, y - s * 0.7 * sn - s * 0.75 * c)]
    return poly(pts, fill=color, stroke=color, sw=1)


# =============================================================== generic
b = rb(50, 50, 39, ry=36, seed=3, bumps=[(20, .1, 50), (150, .08, 60), (255, .07, 50)])
add("cell_animal", "Animal cell", "eukaryote eukaryotic generic mammalian cytoplasm nucleus organelles",
    body(b) + er(44, 50, 18.5, -62, 62) + mito(73, 35, 10, 4.4, 38) + mito(70, 69, 10, 4.4, -32) + mito(27, 73, 9, 4.2, 22)
    + golgi(21, 43, -72, size=10) + ves([(56, 21), (61, 81), (83, 52), (36, 24)], 1.9) + nuc(44, 50, 15, seed=4))
b = rb(50, 50, 40, seed=2)
add("cell_round", "Round cell", "generic simple cell suspension lymphocyte circle",
    body(b) + er(51, 51, 23.5, -55, 55, layers=2) + mito(24, 61, 9, 4.2, 62, fill=F, op=1) + ves([(34, 22), (70, 76)], 1.8) + nuc(51, 51, 19, seed=3))
wall = Sh(rr_k(8, 10, 84, 80, 12, seed=2, bulge=1.2)); inner = Sh(rr_k(15.5, 17.5, 69, 65, 8, seed=3, bulge=1))
vac = Sh([(46, 27), (60, 25), (73, 27), (78, 34), (79, 50), (78, 66), (73, 74), (60, 76), (50, 75), (44, 68), (45, 54), (43, 40), (43, 32)])
chl = lambda x, y, a, s=1: g(ell(0, 0, 7.6, 4.3, fill=D, sw=1.3) + ell(0.3, 0.5, 6.6, 3.3, fill=O, stroke=None, fill_opacity=.16) + ell(-0.6, -0.5, 5.6, 2.5, fill=D, stroke=None)
                             + stroke("M-4,0 H4 M-3,-1.5 H3 M-3,1.5 H3", O, 0.8, stroke_opacity=.35) + stroke("M-4.5,-1.8 Q-1,-3.4 2.5,-2.7", F, 1, stroke_opacity=.7),
                             "translate(%s %s) rotate(%s) scale(%s)" % (x, y, a, s))
add("cell_plant", "Plant cell", "cell wall vacuole chloroplast leaf mesophyll",
    path(wall.d, fill=D, stroke=O, sw=OSW) + path(wall.d, fill=O, stroke=None, fill_opacity=.18) + path(wall.inset(1.4, 2.2), fill=D, stroke=None)
    + stroke(smooth([(13, 30), (13.5, 20), (18, 15), (30, 13.4)], closed=False), F, 1.6, stroke_opacity=.6)
    + path(inner.d, fill=F, stroke=O, sw=1.6) + path(inner.d, fill=O, stroke=None, fill_opacity=.13) + path(inner.inset(1, 4.5), fill=F, stroke=None)
    + path(vac.d, fill=A, stroke=O, sw=1.4) + path(vac.d, fill=O, stroke=None, fill_opacity=.14) + path(vac.inset(1, 5), fill=A, stroke=None)
    + stroke(smooth([(48, 44), (48.5, 34), (52, 30.5), (60, 29.5)], closed=False), F, 1.8, stroke_opacity=.75) + circ(64.5, 29.6, 1, fill=F, stroke=None, fill_opacity=.75)
    + chl(29, 27, -12) + chl(27.5, 40, 8) + chl(30, 75, -6, .9)
    + nuc(30, 57, 8.6, seed=5, fill=F2, hi=F, sw=1.4), fill=LGREEN, accent=LBLUE, detail=GREEN, fill2=VIOLET)

# =============================================================== blood: erythroid, platelets
b = rb(50, 50, 42, ry=36, seed=8, jit=.025)
dim = rb(49, 49, 21, ry=14.5, seed=3, jit=.03)
rbc_dimple = (path(dim.d, fill=O, stroke=None, fill_opacity=.24) + path(dim.inset(0.3, 7.5, dirn=LT, power=1.2), fill=F, stroke=None, fill_opacity=.8)
              + stroke(smooth(arcpts(49, 49, 18.5, 25, 120, ry=12), closed=False), F2, 1.8, stroke_opacity=.55))
add("cell_rbc", "Red blood cell", "erythrocyte RBC blood biconcave",
    body(b, depth=8.5, wash=.16) + rbc_dimple, fill=RED)
b = rb(50, 50, 40, ry=36, seed=18, jit=.04)
net = chain(stroke("M30,44 Q38,36 47,42 T62,38 M33,56 Q42,50 50,57 T68,52 M44,32 Q48,44 43,54 T48,68 M60,34 Q56,46 62,56 T58,68", D, 1.6, stroke_opacity=.75),
            specks([(38, 40), (52, 40), (58, 48), (42, 60), (55, 62), (66, 44), (36, 50), (48, 50)], 1.5, .8, D))
add("cell_reticulocyte", "Reticulocyte", "immature red blood cell erythrocyte reticulum RNA erythropoiesis",
    body(b, depth=7) + net, fill="#E58A8F", detail="#5B5BA8")
b = rb(50, 50, 38, seed=21)
nb = rb(52, 51, 22, seed=22, jit=.03)
checker = "".join(path(smooth(circ_k(x, y, r, r * .7, k=5, jit=.2, seed=i + 1, rot=40 * i)), fill=O, stroke=None, fill_opacity=.32)
                  for i, (x, y, r) in enumerate([(44, 42, 5), (58, 40, 4.5), (63, 52, 5), (54, 61, 5.5), (42, 56, 4.5), (52, 50, 3.5)]))
add("cell_erythroblast", "Erythroblast", "normoblast erythroid precursor nucleated red cell erythropoiesis bone marrow",
    body(b) + nucsh(nb, nl=0, chrom=0) + checker, fill="#E7A6B4", accent="#6C5BA8")
b = Sh(poly=radial(50, 50, 30, ry=24, seed=5, jit=.04, rot=-12, bumps=[(8, .42, 16, 1.6), (78, .34, 15, 1.6), (150, .45, 16, 1.6), (218, .36, 15, 1.6), (292, .4, 16, 1.6)]))
add("cell_platelet", "Platelet", "thrombocyte clot activated coagulation",
    body(b, depth=5) + gran(sc(b, 7, seed=2, mind=7.5, margin=9), 2.4, fill=A, seed=3) + ves([(44, 58), (60, 44)], 1.6)
    + stroke(smooth(arcpts(50, 50, 19, 150, 300, ry=14), closed=False), O, 1, stroke_opacity=.25), fill=LILAC, accent=VIOLET)
b = rb(47, 52, 39, ry=37, seed=31, jit=.05, bumps=[(35, .1, 30), (120, .08, 40)], waves=[(9, .025, 20)])
mk_lobes = [(33, 40, 13, 11, 20), (51, 34, 12, 10, 70), (63, 48, 12.5, 10.5, 120), (55, 64, 12, 10, 10), (37, 60, 12.5, 10.5, 60)]
buds = [(88, 28, 4.6), (95, 44, 3.8), (93, 60, 4.4), (85, 78, 3.6), (97, 74, 2.8)]
add("cell_megakaryocyte", "Megakaryocyte", "platelet precursor polyploid bone marrow thrombopoiesis proplatelet",
    "".join(tube("M%s L%s" % (P(*pol(47, 52, 34, math.degrees(math.atan2(y - 52, x - 47)))), P(x, y)), 1.6) for x, y, r in buds[:4])
    + "".join(circ(x, y, r, fill=F, stroke=O, sw=1.6) + circ(x - r * .3, y - r * .3, r * .3, fill=F2, stroke=None, fill_opacity=.6) for x, y, r in buds)
    + body(b) + gran(sc(b, 12, seed=5, mind=7, avoid=[(47, 50, 27)], margin=5), 1.5, fill=D, ring=0, shine=False)
    + lobed(mk_lobes + [mk_lobes[0]], strand=5, chrom=2), vb=(104, 100), fill=LILAC, detail=VIOLET)
b = rb(50, 50, 30, seed=41)
add("cell_hsc", "Haematopoietic stem cell", "HSC hematopoietic stem progenitor bone marrow CD34 blood stem",
    hairs(b, 0, 1, 26, 4.5, 1.3, 1.5, op=.8, seed=2) + body(b) + ves([(71, 62), (28, 60)], 1.6) + nuc(49, 49, 21.5, seed=42, nl=2), fill="#F4C6A8", accent="#C2607A")

# =============================================================== granulocytes and myeloid
b = rb(50, 50, 40, seed=7)
nlob = [(32, 45, 10.5, 9, 20), (48, 31, 9.5, 8, 70), (67, 41, 10.5, 9, 130), (61, 62, 10, 8.5, 30)]
add("cell_neutrophil", "Neutrophil", "granulocyte PMN polymorphonuclear innate immune",
    body(b) + gran(sc(b, 17, seed=4, mind=6.5, avoid=[(x, y, 13) for x, y, *_ in nlob], margin=6), 1.6, fill=D, ring=0, shine=False)
    + lobed(nlob), fill=LPINK, detail=CORAL)
# a neutrophil throwing out NETs: chromatin threads studded with granule proteins
b = Sh(poly=radial(40, 54, 30, seed=9, jit=.05, bumps=[(-20, -.28, 40), (-55, .1, 20), (25, .08, 20)]))
nets = ["M58,40 C70,30 76,36 88,22 S104,20 114,8", "M62,46 C76,44 84,50 96,42 S108,46 116,38", "M63,54 C78,58 82,66 96,62 S106,70 115,72",
        "M60,62 C70,72 80,74 88,86 S100,88 108,96", "M70,34 C74,42 82,40 84,50 S92,56 90,64 S96,76 92,84", "M90,24 C96,32 104,30 106,40 S100,52 108,58"]
add("cell_neutrophil_net", "Neutrophil releasing NETs", "NETosis neutrophil extracellular traps chromatin DNA web innate immune",
    "".join(stroke(d, A, 1.7, stroke_opacity=.85) for d in nets)
    + gran([(76, 34), (88, 22), (97, 42), (84, 50), (96, 62), (88, 86), (106, 40), (104, 20), (80, 72), (108, 58), (112, 72), (70, 44), (100, 90)], 1.9, fill=D, seed=2, ring=.6, shine=False)
    + body(b) + gran(sc(b, 12, seed=6, mind=6.5, avoid=[(36, 50, 17)], margin=6), 1.6, fill=D, ring=0, shine=False)
    + lobed([(28, 50, 9.5, 8, 10), (40, 40, 9, 7.5, 60), (50, 54, 9, 7.5, 100)], chrom=1)
    + stroke("M56,44 Q60,46 58,40 M58,56 Q62,54 63,54 M56,62 Q59,62 60,62", A, 1.7, stroke_opacity=.85), vb=(120, 100), fill=LPINK, detail=CORAL)
b = rb(50, 50, 40, seed=11)
elob = [(35, 43, 13, 11.5, 30), (63, 55, 13, 11.5, 100)]
add("cell_eosinophil", "Eosinophil", "granulocyte allergy parasite innate immune",
    body(b) + gran(sc(b, 22, seed=7, mind=7.2, avoid=[(x, y, 15.5) for x, y, *_ in elob], margin=6.5), 2.9, fill=D, seed=3, ring=.45)
    + lobed(elob, strand=2.2), fill=LPINK, detail=CORAL)
b = rb(50, 50, 40, seed=13)
add("cell_basophil", "Basophil", "granulocyte histamine allergy innate immune",
    body(b) + g(lobed([(37, 45, 13, 11.5, 30), (63, 55, 13, 11.5, 100)], strand=2.2, gl=False), opacity=.7)
    + gran(sc(b, 20, seed=11, mind=9.5, margin=7.5), 4.2, fill=D, seed=5, ring=.7), fill=LPINK, detail="#5B5BA8")
b = rb(50, 50, 40, ry=38, seed=15, jit=.045)
kid = bean(47, 47, 22, 17, notch=62, depth=.55, width=58, seed=3)
add("cell_monocyte", "Monocyte", "blood mononuclear kidney nucleus innate immune",
    body(b) + ves([(68, 70), (60, 77), (76, 58), (30, 72)], 2.1) + specks(sc(b, 10, seed=3, mind=7, avoid=[(47, 47, 24)], margin=6), .9, .25)
    + nucsh(kid, seed=2, nl=0), fill=LBLUE)
mb = [(-80, .62, 30, .8), (-22, .4, 30), (28, .7, 26, .8), (78, .3, 30), (125, .6, 30, .8), (178, .42, 28), (228, .66, 26, .8)]
b = Sh([(48, 12), (58, 15), (62, 26), (72, 27), (84, 21), (92, 28), (89, 40), (79, 47), (82, 58), (92, 66), (93, 77), (84, 83), (73, 78), (64, 80), (58, 90), (47, 92), (40, 84), (40, 74), (30, 73), (19, 80), (9, 75), (9, 64), (19, 57), (22, 48), (14, 40), (8, 30), (14, 21), (25, 22), (34, 28), (40, 20)])
kid = bean(48, 50, 15, 11, notch=70, depth=.55, width=60, seed=5, rot=-10)
add("cell_macrophage", "Macrophage", "phagocyte phagocytosis innate immune TAM kupffer",
    body(b, depth=5, runs=3) + gran([(68, 42, 4.8), (64, 64, 3.6), (40, 66, 2.8), (26, 36, 2.2)], fill=D) + circ(68.6, 42.6, 1.8, fill=O, stroke=None, fill_opacity=.5)
    + ves([(76, 58), (54, 28), (28, 62), (50, 78), (82, 32)], 1.7) + nucsh(kid, seed=2, nl=0), fill="#F2C9A0")
# M1: rounded, bristling with filopodia, hot palette
b = Sh(poly=radial(50, 50, 27, seed=14, jit=.04, waves=[(17, .05, 0)], bumps=[(a, .38 + .1 * ((i * 7) % 3), 6.5, 1.6) for i, a in enumerate(range(8, 360, 30))]))
kid = bean(47, 48, 14, 10.5, notch=75, depth=.5, seed=6)
add("cell_macrophage_m1", "M1 macrophage", "classically activated pro-inflammatory macrophage iNOS TNF inflammation",
    body(b, depth=5) + gran([(65, 46, 3.2), (61, 61, 2.6), (40, 64, 2.4), (54, 68, 2), (67, 55, 1.8)], fill=D) + nucsh(kid, seed=3, nl=0), fill="#F4B5A0", detail=RED)
# M2: elongated, calm palette
b = Sh(poly=ribbon([(7, 46), (26, 36), (52, 33), (80, 34), (106, 28), (123, 17)], [3, 20, 40, 36, 15, 3]))
kid = bean(58, 35, 13.5, 9.5, notch=80, depth=.45, seed=7)
add("cell_macrophage_m2", "M2 macrophage", "alternatively activated anti-inflammatory macrophage repair CD206 arginase TAM",
    body(b, depth=4.5) + ves([(36, 34), (80, 40), (90, 30), (28, 40)], 1.9) + gran([(78, 28, 3), (40, 44, 2.6), (96, 36, 2.2)], fill=D) + mito(42, 28, 8, 3.6, -12, fill=D, op=.6) + nucsh(kid, seed=3, nl=0),
    vb=(130, 66), fill="#BFE0D2", detail=TEAL)
b = Sh(poly=radial(50, 50, 36, seed=24, jit=.06, bumps=[(-60, .14, 24), (10, .12, 26), (100, .15, 24), (190, .14, 26), (255, .1, 22)], waves=[(11, .025, 0)]))
drops = [(31, 37, 7), (46, 27, 6), (64, 31, 7.5), (74, 46, 6.5), (72, 63, 7), (57, 73, 6.5), (40, 71, 6), (27, 55, 6.5), (61, 48, 4.5), (36, 62, 3.2), (50, 40, 3), (25, 45, 2.6), (66, 74, 2.5), (80, 55, 2.4)]
add("cell_foam", "Foam cell", "lipid laden macrophage atherosclerosis plaque oxLDL cholesterol",
    body(b, wash=.12) + nuc(47, 55, 10.5, 8.5, rot=20, seed=4, nl=0) + gran(drops, fill=D, ring=.45), fill="#F2C9A0", detail=YELLOW)
kb = [(-88, .95, 13, 1.5), (-35, 1.1, 11, 1.6), (20, .8, 13, 1.5), (75, 1.05, 11, 1.6), (130, .85, 13, 1.5), (180, 1.1, 11, 1.6), (232, .8, 13, 1.5)]
b = Sh(poly=radial(50, 50, 21, bumps=kb, seed=8, jit=.06, swirl=-16))
kid = bean(48, 49, 11.5, 8.5, notch=70, depth=.5, seed=8)
add("cell_kupffer", "Kupffer cell", "liver macrophage sinusoid stellate phagocyte resident",
    body(b, depth=4, wash=.15) + g(ell(0, 0, 4.4, 3.1, fill=D, sw=1) + ell(0, 0, 1.8, 1.1, fill=O, stroke=None, fill_opacity=.3), "translate(62 55) rotate(30)")
    + g(ell(0, 0, 3.4, 2.4, fill=D, sw=1) + ell(0, 0, 1.4, .9, fill=O, stroke=None, fill_opacity=.3), "translate(40 61) rotate(-20)")
    + ves([(58, 40), (36, 44)], 1.6) + nucsh(kid, seed=4, nl=0), fill="#EDB98F", detail=RED)
b = Sh(poly=radial(50, 50, 37, seed=27, jit=.03, waves=[(19, .045, 0), (7, .02, 40)]))
kid = bean(45, 47, 15, 12, notch=60, depth=.4, seed=9)
add("cell_alveolar_macrophage", "Alveolar macrophage", "lung dust cell phagocyte airway resident macrophage surfactant",
    body(b) + ves([(66, 36, 3.6), (70, 58, 4.2), (56, 70, 3), (34, 68, 2.6)]) + specks([(66, 36), (69, 57), (71.5, 59.5), (56, 70), (67.5, 34.5)], 1.2, .75)
    + specks(sc(b, 9, seed=5, mind=6, avoid=[(45, 47, 18)], margin=7), .8, .3) + nucsh(kid, seed=5, nl=1), fill="#E9C9B4")
# phagocytosis: two arms closing round a bacterium
b = Sh([(14, 52), (18, 32), (34, 19), (54, 16), (72, 20), (88, 13), (103, 15), (110, 25), (104, 31), (94, 30), (86, 36), (84, 50), (87, 63), (96, 69), (106, 69), (111, 76), (104, 86), (88, 87), (74, 81), (56, 86), (36, 84), (20, 72)])
bact = Sh(poly=ribbon([(95, 43), (104, 49), (112, 56)], [13, 14, 13]))
kid = bean(44, 50, 15, 11.5, notch=40, depth=.5, seed=10)
add("cell_macrophage_phagocytosing", "Phagocytosing macrophage", "phagocytosis engulf bacteria particle uptake phagocytic cup efferocytosis",
    hairs(bact, 0, 1, 16, 3.6, 1.1, 1, op=.9) + body(bact, fill=D, sw=1.8, depth=3, base=1.2, mid=False, wash=0, glw=1.4)
    + body(b, depth=5.5) + gran([(66, 34, 4.2), (62, 66, 3.4)], fill=D) + ves([(70, 50), (30, 70), (52, 28), (76, 62)], 1.8) + nucsh(kid, seed=6, nl=0),
    vb=(122, 100), fill="#F2C9A0", detail=GREEN)
db = [(-90, 1.2, 13, 1.5), (-48, .9, 12, 1.5), (-8, 1.25, 12, 1.5), (36, .95, 13, 1.5), (80, 1.2, 12, 1.5), (124, .95, 13, 1.5), (166, 1.2, 12, 1.5), (212, 1.0, 13, 1.5), (250, .6, 11, 1.5)]
b = Sh(poly=radial(50, 50, 20, bumps=db, seed=9, jit=.08, swirl=14))
kid = bean(49, 50, 10.5, 8, notch=120, depth=.5, seed=11)
add("cell_dendritic", "Dendritic cell", "DC antigen presenting APC",
    body(b, depth=3.5, wash=.15) + ves([(57, 42), (42, 57)], 1.4) + nucsh(kid, seed=5, nl=0), fill=LILAC)
b = rb(50, 50, 36, ry=33, seed=33, jit=.04, bumps=[(a, .16, 7, 1.5) for a in (-70, 15, 100, 160, 230)])
add("cell_pdc", "Plasmacytoid dendritic cell", "pDC interferon type I IFN plasmacytoid antiviral",
    body(b) + er(42, 50, 16, -58, 58, layers=4, gap=3.1, op=.34) + ves([(72, 34), (70, 68)], 1.6) + nuc(41, 50, 13.5, seed=8, nl=1), fill="#D5CDEF")
lb = [(-80, 1.0, 13, 1.5), (-30, 1.15, 12, 1.5), (15, .85, 13, 1.5), (65, 1.1, 12, 1.5), (115, .95, 13, 1.5), (160, 1.15, 12, 1.5), (210, .9, 13, 1.5)]
b = Sh(poly=radial(50, 50, 21.5, bumps=lb, seed=19, jit=.07, swirl=-13))
birb = lambda x, y, a: g(line(0, 0, 5, 0, O, 1.5) + ell(6.6, 0, 2.2, 1.7, fill=D, sw=1), "translate(%s %s) rotate(%s)" % (x, y, a))
kid = bean(48, 51, 10.5, 8.5, notch=20, depth=.45, seed=12)
add("cell_langerhans", "Langerhans cell", "epidermis skin dendritic cell Birbeck granule langerin CD1a",
    body(b, depth=3.5, wash=.15) + birb(56, 42, -40) + birb(58, 57, 30) + birb(44, 62, 120) + birb(39, 43, 200) + nucsh(kid, seed=6, nl=0), fill="#F0D7A8", detail=TEAL)
b = rb(50, 50, 40, seed=16, jit=.035)
add("cell_mast", "Mast cell", "histamine granules degranulation allergy",
    body(b) + gran(sc(b, 30, seed=3, mind=7.6, avoid=[(50, 50, 15)], margin=6), 3.1, fill=D, seed=2, ring=.55) + nuc(50, 50, 11.5, seed=6), fill=LPINK, detail=VIOLET)
b = Sh(poly=radial(42, 52, 34, seed=17, jit=.04, waves=[(14, .03, 0)], bumps=[(-35, .07, 12), (0, .08, 10), (30, .07, 12)]))
out = [(84, 26, 3.2), (92, 38, 2.6), (86, 46, 3.4), (96, 54, 2.8), (88, 62, 3.2), (94, 72, 2.4), (82, 76, 3), (100, 44, 2), (102, 64, 2.2), (78, 18, 2.2), (104, 30, 1.8), (76, 86, 2)]
add("cell_mast_degranulating", "Degranulating mast cell", "degranulation histamine release allergy IgE anaphylaxis tryptase",
    gran(out, fill=D, ring=.55) + specks([(98, 22), (106, 52), (100, 80), (90, 88), (108, 40), (86, 12)], 1, .9, D)
    + body(b) + gran(sc(b, 22, seed=5, mind=7.6, avoid=[(38, 52, 14)], margin=6), 3, fill=D, seed=4, ring=.55) + nuc(38, 52, 11, seed=7), vb=(112, 100), fill=LPINK, detail=VIOLET)
b = rb(50, 50, 38, seed=36, jit=.04)
ringn = Sh(poly=radial(49, 50, 19, seed=4, jit=.05)); hole = rb(49, 50, 8.5, seed=6, jit=.05)
add("cell_mdsc", "Myeloid-derived suppressor cell", "MDSC immature myeloid suppressive tumour immunosuppression ring nucleus",
    body(b) + nucsh(ringn, nl=0, chrom=4, seed=2) + path(hole.d, fill=F, stroke=O, sw=1.5) + path(hole.d, fill=O, stroke=None, fill_opacity=.1)
    + gran(sc(b, 9, seed=8, mind=7, avoid=[(49, 50, 22)], margin=6), 1.7, fill=D, ring=0, shine=False), fill="#D9D3EA", accent="#7C6BB5", detail="#B56576")

# =============================================================== lymphocytes
def lymph(seed=1, r=30, nr=None, rec="", extra="", under="", jit=.03, bumps=(), waves=(), nc=(49, 49), nkw=None, bkw=None):
    b = rb(50, 50, r, seed=seed, jit=jit, bumps=bumps, waves=waves)
    rs = rec(b) if callable(rec) else rec
    return under + rs + body(b, **(bkw or {})) + extra + nuc(nc[0], nc[1], nr or r * .71, seed=seed + 1, **(nkw or {}))


tcr = rod2(); bcr = ypart(); cd4 = knob(8, 2.3, 1.6, fill=A); cd8 = rod2(8, 2.2, .8, fill=A)
add("cell_t", "T cell", "lymphocyte TCR CD4 CD8 adaptive immune T-cell",
    lymph(5, rec=lambda b: around(b, 8, tcr, start=.03)), fill=LBLUE, detail=TEAL)
add("cell_t_cd4", "CD4 T cell", "helper T cell Th CD4+ lymphocyte TCR adaptive immune",
    lymph(51, rec=lambda b: around(b, 6, tcr, start=.02) + around(b, 6, cd4, start=.02 + 1 / 12)), fill="#CFE6F3", detail=TEAL, accent="#6F8FD6")
add("cell_t_cd8", "CD8 T cell", "cytotoxic T lymphocyte CTL killer CD8+ granzyme perforin TCR",
    lymph(52, nr=19.5, nc=(46, 47), rec=lambda b: around(b, 6, tcr, start=.02) + around(b, 6, cd8, start=.02 + 1 / 12),
          extra=gran([(70, 58, 2), (66, 66, 1.7), (59, 71, 1.9), (72, 50, 1.5)], fill=D, shine=False)), fill="#F3D5D0", detail=RED, accent="#8E7CC3")
add("cell_treg", "Regulatory T cell", "Treg FOXP3 suppressor CD25 tolerance immunosuppression",
    lymph(53, rec=lambda b: around(b, 5, tcr, start=.04) + around(b, 5, knob(6, 3, 2), start=.14)), fill="#DCCFF0", detail="#8E6BB8", accent="#6C6FA8")
add("cell_t_activated", "Activated T cell", "T cell blast effector proliferating activation CD69 CD25 lymphoblast",
    lymph(54, r=36, nr=21, jit=.05, waves=[(9, .035, 30)], nc=(47, 48), rec=lambda b: around(b, 10, tcr, start=.03),
          extra=er(47, 48, 24.5, -40, 60, layers=2, op=.3) + mito(74, 66, 8, 3.8, -40, fill=A, op=.5) + mito(30, 72, 7.5, 3.6, 30, fill=A, op=.5) + ves([(76, 40), (58, 78)], 1.7),
          nkw=dict(nl=2)), fill="#BFDDF2", detail=CORAL)
add("cell_t_memory", "Memory T cell", "Tcm Tem central effector memory long-lived CD45RO lymphocyte",
    lymph(55, r=27, nr=20.5, rec=lambda b: around(b, 6, tcr, start=.05), under=stroke(arc(50, 50, 40, 205, 325), D, 1.6, stroke_opacity=.55, stroke_dasharray="1 4")
          + stroke(arc(50, 50, 40, 25, 145), D, 1.6, stroke_opacity=.55, stroke_dasharray="1 4")), fill="#D4E8D8", detail="#4F8F7B", accent="#6C8FC9")
gd = rod_ab()
add("cell_t_gamma_delta", "γδ T cell", "gamma delta T cell gdT unconventional innate-like lymphocyte epithelial",
    lymph(56, nr=19.5, nc=(47, 48), rec=lambda b: around(b, 8, gd, start=.03), extra=gran([(70, 60, 1.8), (64, 68, 1.6)], fill=D, shine=False)),
    fill="#F6E3B4", detail=GOLD, accent="#7B8CDE")
add("cell_nkt", "NKT cell", "natural killer T cell iNKT CD1d invariant lipid antigen",
    lymph(57, r=32, nr=19, nc=(45, 47), rec=lambda b: around(b, 5, tcr, start=.03) + around(b, 5, knob(7, 2.6, 1.8, fill=A), start=.13),
          extra=gran([(70, 44, 2.3), (73, 54, 2), (69, 64, 2.4), (61, 71, 2), (64, 58, 1.6)], fill=D)), fill="#CFE3F5", detail=RED)
car = lolly2()
add("cell_car_t", "CAR-T cell", "chimeric antigen receptor T cell therapy CAR scFv engineered immunotherapy",
    lymph(58, nr=20.5, rec=lambda b: around(b, 7, car, start=.0) + around(b, 7, rod2(7, 2.2, .8, fill=A), start=1 / 14)), fill=LBLUE, detail=CORAL, accent="#7B8CDE")
pd1 = tbar()
add("cell_t_exhausted", "Exhausted T cell", "exhaustion PD-1 TIM-3 LAG-3 dysfunctional chronic checkpoint Tex",
    lymph(59, r=30, nr=19, jit=.05, waves=[(12, .04, 10), (5, .04, 80)], rec=lambda b: around(b, 4, tcr, start=.03) + around(b, 4, pd1, start=.03 + 1 / 8) + around(b, 4, knob(4.5, 2, 1.4, fill=A), start=.03 + 1 / 16, span=1),
          extra=ves([(70, 62), (64, 70), (30, 64)], 2), bkw=dict(wash=.1, gl=False), nkw=dict(gl=False, chrom=5)), fill="#D5D3D8", detail="#8E6BB8", accent="#8A8FB5")
add("cell_b", "B cell", "lymphocyte BCR antibody adaptive immune B-cell",
    lymph(61, rec=lambda b: around(b, 8, bcr, start=.03)), fill=LBLUE, detail=CORAL)
add("cell_b_naive", "Naive B cell", "mature naive B lymphocyte IgM IgD follicular resting",
    lymph(62, r=28, nr=21, rec=lambda b: around(b, 6, ypart(7, 5, 2), start=.03) + around(b, 6, ypart(5, 4, 1.8, fill=A), start=.03 + 1 / 12)), fill="#D6EAF4", detail=CORAL)
add("cell_b_memory", "Memory B cell", "long-lived memory B lymphocyte class switched IgG recall CD27",
    lymph(63, r=28, nr=20, rec=lambda b: around(b, 7, bcr, start=.05), under=stroke(arc(50, 50, 43, 205, 325), D, 1.6, stroke_opacity=.55, stroke_dasharray="1 4")
          + stroke(arc(50, 50, 43, 25, 145), D, 1.6, stroke_opacity=.55, stroke_dasharray="1 4")), fill="#D4E8D8", detail="#C9703F", accent="#6C8FC9")
add("cell_b_germinal_center", "Germinal-centre B cell", "GC B cell centroblast centrocyte somatic hypermutation affinity maturation AID",
    lymph(64, r=33, nr=20, jit=.045, nc=(47, 48), rec=lambda b: around(b, 9, bcr, start=.03),
          extra=er(47, 48, 24, -45, 55, layers=2, op=.3) + mito(73, 68, 8, 3.8, -40, fill=A, op=.5) + ves([(76, 42), (56, 78), (28, 68)], 1.6),
          nkw=dict(nl=2, chrom=4)), fill="#C6DBF3", detail=CORAL)
# plasma cell: egg-shaped, eccentric clock-face nucleus, pale Golgi zone, stacks of rough ER, antibodies leaving
b = Sh(poly=radial(44, 51, 36, ry=33, seed=44, jit=.03, bumps=[(0, .1, 60)]))
pn = rb(29, 50, 15.5, seed=45, jit=.03)
clock = "".join(path(smooth(circ_k(*pol(29, 50, 10.2, a), 3.2, 2.3, k=5, jit=.15, seed=i + 2, rot=a + 90)), fill=O, stroke=None, fill_opacity=.34) for i, a in enumerate(range(15, 360, 60)))
hof = rb(50, 50, 8, 10, seed=4, jit=.06)
add("cell_plasma", "Plasma cell", "antibody secreting B cell ASC immunoglobulin",
    placed(ypart(7, 5.5, 2.2), [(92, 21, -40), (101, 50, 0), (92, 79, 40), (106, 30, -15), (106, 70, 15)])
    + body(b) + path(hof.d, fill=F2, stroke=None, fill_opacity=.6) + golgi(47, 46.5, 90, size=9, layers=3, op=.3)
    + er(38, 50, 26, -50, 50, layers=4, gap=3.4, ry=24, op=.36, w=1.3) + er(32, 50, 20, 110, 250, layers=2, gap=3, op=.3)
    + nucsh(pn, nl=0, chrom=0) + clock + circ(29, 50, 2.6, fill=O, stroke=None, fill_opacity=.45), vb=(122, 100), fill=LBLUE, detail=CORAL)
b = rb(50, 50, 38, seed=47, jit=.04)
kid = bean(43, 47, 20, 17, notch=45, depth=.32, width=55, seed=13)
add("cell_nk", "NK cell", "natural killer lymphocyte cytotoxic granules innate",
    around(b, 6, knob(6, 2.6, 1.8, fill=D), start=.02) + body(b) + gran([(70, 37, 3.2), (76, 50, 2.6), (72, 63, 3.4), (62, 72, 2.8), (66, 54, 2.2), (60, 62, 1.7)], fill=D)
    + nucsh(kid, seed=4, nl=1), fill=LBLUE, detail=RED)
add("cell_ilc", "Innate lymphoid cell", "ILC ILC1 ILC2 ILC3 innate lymphocyte tissue resident cytokine",
    lymph(66, r=33, nr=21, nc=(47, 48), rec=lambda b: around(b, 7, knob(5.5, 2.4, 1.6), start=.05),
          extra=gran([(73, 56, 1.9), (68, 65, 1.6), (60, 72, 1.8), (75, 46, 1.4)], fill=D, shine=False)), fill="#CDE9DF", detail="#3F8F86", accent="#6C8FC9")
# immune synapse: a T cell pressed against an antigen-presenting cell, receptors paired in the cleft
apc = Sh(poly=radial(98, 50, 23, seed=71, jit=.05, bumps=[(-80, 1.0, 10, 1.6), (-35, .95, 9, 1.6), (15, .8, 10, 1.6), (60, .95, 9, 1.6), (105, .9, 10, 1.6), (180, .18, 40), (250, .7, 9, 1.6)]))
tc = Sh(poly=radial(36, 50, 29, seed=72, jit=.03, bumps=[(0, -.16, 38)]))
syn = "".join(line(59, y, 72, y, O, 3.6) + line(59, y, 65, y, A, 1.9) + line(66, y, 72, y, O, 1.9) + line(66.5, y, 72, y, D, 1.9) for y in (38, 44.5, 51, 57.5, 64))
add("cell_immune_synapse", "Immune synapse", "immunological synapse T cell APC antigen presentation TCR MHC contact cSMAC",
    around(tc, 5, rod2(fill=A), start=.28, span=.5) + path(apc.d, fill=D, stroke=O, sw=OSW) + shade(apc, D, depth=4.5, wash=.15)
    + nucsh(bean(100, 50, 12, 9.5, notch=200, depth=.4, seed=15), seed=3, nl=0)
    + syn + body(tc) + nuc(33, 49, 19.5, seed=74),
    vb=(140, 100), fill=LBLUE, detail="#E3C4EE", accent="#7B8CDE")


# =============================================================== epithelia
def villi(x0, x1, y, length, k, w=1.7, fill=F, jit=0.0, seed=1):
    """A brush border: k upright fingers between x0 and x1, rooted at y."""
    rnd = random.Random(seed)
    d = "".join("M%sv%s" % (nums([x0 + (x1 - x0) * i / (k - 1), y]), n(-length * (1 + rnd.uniform(-jit, jit)))) for i in range(k))
    return stroke(d, O, w + 1.9) + stroke(d, fill, w)


def cilia(x0, x1, y, length, k, w=1.3, seed=1, lean=3):
    rnd = random.Random(seed); d = ""
    for i in range(k):
        x = x0 + (x1 - x0) * i / (k - 1); l = length * rnd.uniform(.85, 1.1); s = lean * rnd.uniform(.6, 1.3)
        d += "M%sc%s" % (nums([x, y]), nums([-s, -l * .35, s * 1.6, -l * .6, s * .7, -l]))
    return stroke(d, O, w)


def junctions(x, ys, h=3.2, w=2.2):
    """Small dark plaques on a lateral membrane."""
    return "".join(line(x, y, x, y + h, O, w, stroke_opacity=.55) for y in ys)


col = Sh(rr_k(14, 17, 42, 87, 7, seed=4, bulge=1.2))
add("cell_epithelial_columnar", "Columnar epithelial cell", "epithelium enterocyte microvilli brush border intestine",
    villi(19, 51, 20, 11, 9) + body(col, depth=5) + golgi(35, 58, 0, size=11, layers=3) + mito(26, 44, 8, 3.6, 80, fill=A, op=.45) + mito(44, 40, 8, 3.6, 100, fill=A, op=.45)
    + ves([(28, 28), (40, 26), (46, 31), (34, 33)], 1.5) + nuc(35, 82, 12, 14, seed=5), vb=(70, 110), fill=PINK)
cub = Sh(rr_k(13, 14, 74, 73, 13, seed=6, bulge=1.6))
add("cell_epithelial_cuboidal", "Cuboidal epithelial cell", "epithelium cube kidney tubule duct",
    body(cub) + er(50, 51, 22, -55, 55, layers=2) + mito(27, 34, 9, 4, 30, fill=A, op=.45) + mito(26, 70, 9, 4, -35, fill=A, op=.45) + mito(70, 76, 8, 3.8, 20, fill=A, op=.45)
    + ves([(68, 26), (42, 24), (80, 40)], 1.7) + nuc(50, 51, 17.5, seed=7), fill=PINK)
sq = Sh(poly=ribbon([(5, 29), (28, 28), (47, 26), (65, 25), (83, 26), (102, 28), (125, 29)], [1.2, 10, 22, 31, 22, 10, 1.2]))
add("cell_epithelial_squamous", "Squamous epithelial cell", "epithelium flat thin alveolar endothelium",
    body(sq, depth=4) + ves([(34, 28), (97, 29), (42, 24)], 1.4) + mito(88, 24, 7, 3.2, 8, fill=A, op=.45) + nuc(65, 25, 15, 8.5, seed=8), vb=(130, 52), fill=PINK)
add("cell_epithelial_ciliated", "Ciliated epithelial cell", "cilia airway bronchial multiciliated epithelium",
    cilia(19, 51, 21, 16, 10, seed=2) + body(col, depth=5) + specks([(19 + 3.55 * i, 22.5) for i in range(10)], 1.2, .6)
    + mito(28, 34, 8, 3.6, 85, fill=A, op=.45) + mito(42, 36, 8, 3.6, 95, fill=A, op=.45) + mito(35, 48, 8, 3.6, 90, fill=A, op=.45)
    + golgi(35, 60, 0, size=11, layers=3) + nuc(35, 84, 12, 13.5, seed=9), vb=(70, 110), fill=PINK)
s = ""
bm = Sh(slab(6, 73.5, 138, 9, 3.5), t=.7)
for i in range(5):
    x = 9 + 26.4 * i
    cs = Sh(rr_k(x, 15 + (i % 2) * 1.2, 26.4, 58 - (i % 2) * 1.2, 6, seed=10 + i, bulge=.8, jit=.4))
    s += body(cs, sw=2, depth=3.5, mid=False, wash=.18, glw=1.5) + nuc(x + 13.2, 54, 7.5, 9.5, seed=20 + i, sw=1.4, chrom=2)
add("cell_epithelial_sheet", "Epithelial sheet", "epithelium monolayer barrier tissue basement membrane layer",
    body(bm, fill=D, sw=2, depth=2, base=1.2, mid=False, wash=0, gl=False) + s, vb=(150, 90), fill=PINK, detail=TEAL)
gob = Sh([(30, 104), (29.5, 90), (31, 78), (27, 66), (19, 52), (15, 36), (19, 20), (30, 11), (40, 9), (50, 11), (61, 20), (65, 36), (61, 52), (53, 66), (49, 78), (50.5, 90), (50, 104), (40, 105)])
add("cell_goblet", "Goblet cell", "mucus mucin secretory intestine airway",
    body(gob, depth=5) + gran([(31, 26, 6.2), (46, 23, 5.6), (39, 37, 6.4), (26, 41, 5.2), (52, 39, 5.8), (40, 52, 5.6), (30, 54, 3.6), (50, 52, 3.4), (38, 15.5, 3.2), (24, 31, 2.6), (56, 29, 2.6), (40, 63, 3)], fill=D, ring=.5)
    + nuc(40, 91, 7.8, 6.5, seed=4, sw=1.4), vb=(80, 112), fill=PINK, detail=TEAL)
ker = Sh(poly=radial(50, 50, 34, seed=5, jit=.03, waves=[(7, .035, 20)]))
tono = "".join(stroke("M%s Q%s %s" % (P(*pol(50, 50, 17.5, a)), P(*pol(50, 50, 24, a + 9)), P(*pol(50, 50, 31, a + 3))), O, 1, stroke_opacity=.28) for a in range(10, 370, 30))
add("cell_keratinocyte", "Keratinocyte", "skin epidermis prickle spinous desmosome",
    hairs(ker, 0, 1, 22, 6.5, 2.2, 0, seed=3) + body(ker) + tono + nuc(50, 50, 14, seed=6), fill=YELLOW)
ent = Sh(rr_k(15, 22, 42, 84, 7, seed=14, bulge=1.4))
add("cell_enterocyte", "Enterocyte", "intestinal absorptive epithelial cell brush border microvilli villus absorption gut",
    villi(19.5, 52.5, 25, 15, 12, w=1.5, fill=D) + body(ent, depth=5) + stroke("M19,28.5 H53", O, 1.4, stroke_opacity=.4)
    + ves([(26, 35), (34, 33), (43, 36), (30, 42), (40, 44), (47, 41)], 1.5) + mito(27, 54, 8, 3.6, 85, fill=A, op=.45) + mito(45, 56, 8, 3.6, 95, fill=A, op=.45)
    + golgi(36, 62, 0, size=11, layers=3) + junctions(15.4, [30, 40]) + junctions(56.6, [30, 40]) + nuc(36, 86, 12, 13, seed=15), vb=(72, 112), fill="#F6C6B4", detail="#E59A7F")
pan = Sh([(40, 8), (48, 10), (52, 20), (58, 40), (66, 62), (74, 84), (74, 98), (64, 104), (40, 105), (16, 104), (6, 98), (6, 84), (14, 62), (22, 40), (28, 20), (32, 10)])
add("cell_paneth", "Paneth cell", "intestinal crypt antimicrobial defensin lysozyme secretory granules",
    body(pan, depth=5) + gran([(40, 20, 4.6), (34, 32, 5), (46, 33, 4.8), (40, 44, 5.4), (29, 46, 4.4), (51, 47, 4.6), (35, 57, 4.8), (46, 58, 4.4), (24, 59, 3.4), (57, 60, 3.4), (40, 68, 3.2)], fill=D, ring=.5)
    + er(40, 88, 13, 15, 165, layers=2, ry=9, op=.3) + nuc(40, 87, 12, 8.5, seed=16), vb=(80, 112), fill="#F6D2C0", detail=RED)
tuft = Sh([(34, 22), (40, 20), (46, 22), (48, 34), (52, 50), (58, 66), (61, 84), (58, 100), (40, 105), (22, 100), (19, 84), (22, 66), (28, 50), (32, 34)])
add("cell_tuft", "Tuft cell", "brush cell chemosensory taste type 2 immunity IL-25 DCLK1 intestine airway",
    villi(35.5, 44.5, 24, 17, 5, w=1.5, jit=.12, seed=2) + body(tuft, depth=5)
    + stroke("M36,27 V52 M40,27 V58 M44,27 V52", O, 1, stroke_opacity=.3) + ves([(30, 88), (50, 90), (40, 96)], 1.5) + nuc(40, 74, 10.5, 11.5, seed=17), vb=(80, 112), fill="#E8D3EE", accent="#7B6CC0")
eec = Sh([(37, 10), (43, 10), (46, 24), (50, 44), (60, 62), (68, 80), (68, 96), (58, 104), (40, 105), (22, 104), (12, 96), (12, 80), (20, 62), (30, 44), (34, 24)])
add("cell_enteroendocrine", "Enteroendocrine cell", "gut hormone L cell K cell EC cell GLP-1 serotonin secretory basal granules",
    villi(37.5, 42.5, 12, 6, 3, w=1.3) + body(eec, depth=5) + nuc(40, 62, 10.5, 10, seed=18)
    + gran([(24, 84, 3), (33, 80, 2.6), (44, 82, 3), (54, 84, 2.8), (20, 94, 2.6), (30, 92, 3), (40, 94, 2.8), (50, 94, 3), (59, 94, 2.4), (36, 100, 2.2), (46, 100.5, 2)], fill=D, ring=.5), vb=(80, 112), fill="#F7D9B5", detail="#5B5BA8")
at1 = Sh(poly=ribbon([(5, 44), (28, 33), (52, 26), (75, 23.5), (98, 26), (122, 33), (145, 44)], [1.2, 9, 15, 30, 15, 9, 1.2]))
add("cell_alveolar_type1", "Alveolar type I cell", "AT1 pneumocyte lung alveolus gas exchange thin squamous",
    body(at1, depth=3, wash=.15) + nuc(75, 22.5, 14, 9, seed=19, sw=1.4) + ves([(50, 28), (102, 28)], 1.4) + dash("M12,54 Q75,33 138,54", D, 2, .85, "1 3.8"), vb=(150, 60), fill="#F4C3BC", detail=SKY)
at2 = Sh(rr_k(14, 20, 72, 68, 20, seed=21, bulge=2.5, rs=(26, 26, 12, 12)))
lam = lambda x, y, r: circ(x, y, r, fill=D, sw=1) + circ(x, y, r * .62, fill=N, stroke=O, sw=.8, stroke_opacity=.5) + circ(x, y, r * .28, fill=N, stroke=O, sw=.8, stroke_opacity=.5)
add("cell_alveolar_type2", "Alveolar type II cell", "AT2 pneumocyte surfactant lamellar body lung alveolus progenitor",
    hairs(at2, .08, .22, 9, 5, 2, 0, seed=2) + body(at2) + lam(34, 40, 6.5) + lam(66, 38, 5.8) + lam(72, 62, 6.2) + lam(30, 68, 5.4) + lam(50, 30, 4.4)
    + nuc(50, 58, 14, 12.5, seed=22), fill="#F4C3BC", detail=SKY)
club = Sh([(16, 104), (15, 80), (15, 56), (13, 40), (15, 24), (24, 12), (36, 8), (48, 12), (56, 24), (58, 40), (56, 56), (56, 80), (55, 104), (36, 105)])
add("cell_club", "Club cell", "clara cell bronchiole secretory CC10 SCGB1A1 airway",
    body(club, depth=5) + gran([(28, 22, 3.4), (38, 17, 3), (46, 26, 3.4), (33, 32, 3), (42, 36, 2.6), (24, 34, 2.4), (36, 25, 2)], fill=D, ring=.5)
    + er(36, 82, 14, 200, 340, layers=3, ry=14, op=.3) + mito(27, 50, 8, 3.6, 80, fill=A, op=.45) + mito(45, 52, 8, 3.6, 100, fill=A, op=.45) + nuc(36, 82, 11.5, 13, seed=23), vb=(72, 112), fill="#F3C9B0", detail=GOLD)
chol = Sh(rr_k(14, 26, 72, 64, 12, seed=24, bulge=1.5))
add("cell_cholangiocyte", "Cholangiocyte", "bile duct epithelial cell biliary primary cilium liver",
    stroke("M50,27 c-2,-7 3,-12 0,-21", O, 1.8) + villi(22, 42, 28, 5, 6, w=1.4) + villi(58, 78, 28, 5, 6, w=1.4) + body(chol)
    + circ(50, 31.5, 1.6, fill=O, stroke=None, fill_opacity=.6) + ves([(30, 40), (70, 42), (40, 38)], 1.6) + mito(28, 72, 8, 3.8, 20, fill=A, op=.45) + mito(74, 70, 8, 3.8, -30, fill=A, op=.45)
    + nuc(50, 60, 15, 14, seed=25), fill="#D9E7B8", accent="#6C8FC9")
# podocyte: cell body, primary processes, interdigitating foot processes on the capillary wall
cap = Sh(poly=ribbon([(4, 94), (30, 81), (60, 77), (90, 81), (116, 94)], [1.2, 9, 10, 9, 1.2]))
pb = Sh(poly=radial(60, 30, 21, ry=17, seed=26, jit=.04))
arms = ["M46,38 C36,46 24,52 18,70", "M54,44 C48,54 44,60 44,68", "M66,44 C72,54 76,60 76,68", "M74,38 C84,46 96,52 102,70", "M60,46 V66"]
feet = "".join("M%s l%s" % (P(x, y), P(dx, dy)) for x, y, dx, dy in
               [(18, 70, -5, 6), (18, 70, 2, 7), (18, 70, 8, 5), (44, 68, -6, 5), (44, 68, 0, 6.5), (44, 68, 6, 5), (60, 66, -4, 7), (60, 66, 4, 7),
                (76, 68, -6, 5), (76, 68, 0, 6.5), (76, 68, 6, 5), (102, 70, -8, 5), (102, 70, -2, 7), (102, 70, 5, 6)])
o1, f1 = compound([(d, 5) for d in arms] + [(feet, 3)])
add("cell_podocyte", "Podocyte", "kidney glomerulus foot processes slit diaphragm filtration nephrin",
    body(cap, fill=D, sw=2, depth=2.5, base=1.2, mid=False, wash=0, gl=False) + o1 + cpath(pb.d, O, O, 2 * OSW) + f1 + cpath(pb.d, F) + shade(pb, F, base=0, depth=5)
    + nuc(60, 30, 11, 9.5, seed=27), vb=(120, 100), fill="#C9DDF2", detail=CORAL)
thy = Sh(rr_k(14, 30, 72, 62, 10, seed=28, bulge=1.5))
colloid = Sh([(8, 12), (28, 6), (50, 4.5), (72, 6), (92, 12), (93, 22), (88, 29), (50, 31), (12, 29), (7, 22)])
add("cell_thyroid_follicular", "Thyroid follicular cell", "thyrocyte thyroid hormone colloid thyroglobulin follicle T3 T4",
    cpath(colloid.d, D, O, 1.4, fill_opacity=.75) + villi(22, 78, 32, 5.5, 12, w=1.4) + body(thy)
    + gran([(30, 42, 3.2), (44, 40, 2.6), (60, 43, 3.4), (72, 41, 2.4), (52, 47, 2)], fill=D, ring=.4) + er(50, 68, 16, 20, 160, layers=2, op=.3)
    + nuc(50, 68, 14.5, 13, seed=29), fill="#F3CDBE", detail="#F2B6C6")
# two neighbouring cells and the junctions that hold them together
ja = Sh(rr_k(8, 14, 54, 74, 12, seed=31, bulge=1.4)); jb = Sh(rr_k(68, 14, 54, 74, 12, seed=32, bulge=1.4))
tj = "".join(line(60, y, 70, y, O, 1.5) for y in (21, 24.5, 28))
aj = "".join(line(59, y, 71, y, O, 3.6) + line(59.5, y, 64.6, y, D, 1.9) + line(65.4, y, 70.5, y, D, 1.9) for y in (37, 43))
ds = (rect(57.5, 52, 3.4, 10, rx=1.2, fill=A, sw=1) + rect(69.1, 52, 3.4, 10, rx=1.2, fill=A, sw=1) + "".join(line(61, y, 69, y, O, 1) for y in (54, 57, 60))
      + stroke("M57,54 Q50,52 44,56 M57,60 Q50,62 45,60 M73,54 Q80,52 86,56 M73,60 Q80,62 85,60", O, 1, stroke_opacity=.4))
gj = "".join(rect(59.5, y, 11, 3.2, rx=1.2, fill=F2, sw=1) for y in (70, 75.5))
add("cell_junction_pair", "Cell–cell junctions", "tight junction adherens desmosome gap junction cadherin adhesion barrier neighbouring cells",
    body(ja) + body(jb) + tj + aj + ds + gj + nuc(32, 56, 13, seed=33) + nuc(98, 56, 13, seed=34), vb=(130, 100), fill=PINK, detail=CORAL)
mel = Sh(poly=radial(50, 68, 18, seed=35, jit=.07, swirl=7,
                     bumps=[(-165, 1.3, 13, 1.4), (-128, 2.1, 10, 1.4), (-97, 1.7, 10, 1.4), (-64, 2.3, 10, 1.4), (-30, 1.6, 12, 1.4), (20, .5, 16), (150, .6, 15), (85, .3, 20)]))
msome = sc(mel, 30, seed=4, mind=5.2, avoid=[(50, 69, 12.5)], margin=2.4)
add("cell_melanocyte", "Melanocyte", "melanin melanosome pigment skin epidermis dendritic pigmentation",
    body(mel, depth=3.5, wash=.15) + nuc(50, 69, 10, 8.5, seed=36)
    + grp("".join(el("ellipse", rx=2, ry=1.3, transform="translate(%s %s) rotate(%s)" % (n(x), n(y), int(x * 7 + y * 3) % 180)) for x, y in msome), fill=D, stroke=O, stroke_width=.8, stroke_opacity=.5),
    fill="#EBCBA4", detail="#5A4636")

# =============================================================== connective tissue, muscle
def fibres(ds, color=O, w=1, op=.26): return stroke(" ".join(ds), color, w, stroke_opacity=op)


fb = Sh([(5, 24), (38, 28), (62, 19), (92, 21), (120, 21), (145, 9), (131, 31), (145, 48), (114, 43), (90, 52), (62, 51), (38, 44), (9, 61), (25, 39)])
add("cell_fibroblast", "Fibroblast", "stroma connective tissue mesenchymal spindle CAF",
    body(fb, depth=4.5, runs=2) + fibres(["M28,36 Q60,30 120,30", "M30,42 Q62,42 118,36", "M46,46 Q80,48 112,40", "M44,27 Q70,24 100,25"])
    + ves([(42, 36), (108, 33)], 1.4) + nuc(76, 36, 14, 9, seed=3), vb=(150, 70), fill=YELLOW)
mf = Sh([(4, 20), (30, 22), (56, 13), (88, 14), (116, 16), (146, 6), (136, 28), (146, 54), (118, 50), (90, 60), (60, 58), (34, 50), (6, 64), (20, 40)])
add("cell_myofibroblast", "Myofibroblast", "cardiac fibroblast activated fibroblast alpha-SMA stress fibres fibrosis contractile wound healing CAF",
    body(mf, depth=4.5) + fibres(["M18,26 Q70,20 138,14", "M22,34 Q70,26 134,24", "M24,42 Q76,36 136,34", "M20,52 Q76,48 138,44", "M36,48 Q84,56 124,46"], D, 1.7, .75)
    + specks([(12, 24), (10, 58), (142, 12), (142, 50)], 1.6, .55) + nuc(76, 36, 15, 9.5, seed=4), vb=(150, 70), fill="#F1C38E", detail=RED)
msc = Sh([(6, 60), (24, 50), (40, 34), (58, 22), (80, 14), (104, 10), (124, 6), (134, 10), (126, 22), (112, 30), (120, 44), (134, 58), (136, 70), (124, 72), (106, 62), (90, 58), (76, 66), (64, 82), (52, 86), (48, 76), (52, 62), (40, 60), (22, 68), (8, 70)])
add("cell_msc", "Mesenchymal stem cell", "MSC mesenchymal stromal cell multipotent bone marrow adipose stroma",
    body(msc, depth=5) + fibres(["M30,56 Q60,34 120,14", "M48,56 Q80,40 118,22", "M70,58 Q92,52 124,62", "M62,60 Q60,70 56,80"])
    + ves([(54, 46), (100, 50), (60, 72)], 1.6) + mito(98, 26, 8, 3.6, -25, fill=A, op=.45) + nuc(80, 40, 14, 10, rot=-20, seed=5, nl=2), vb=(142, 92), fill="#F3D3A0")
sm = Sh(poly=ribbon([(5, 26), (30, 25.5), (52, 25), (70, 26), (88, 27), (110, 26.5), (135, 26)], [1.2, 16, 27, 32, 27, 16, 1.2]))
add("cell_smooth_muscle", "Smooth muscle cell", "spindle vascular SMC contractile",
    body(sm, depth=4.5) + fibres(["M22,24 Q70,18 118,25", "M20,28 Q70,34 120,28", "M36,20 Q70,13 104,21", "M36,32 Q70,39 104,32"])
    + specks([(34, 25), (48, 20), (50, 31), (96, 22), (92, 32), (108, 27)], 1.1, .45) + nuc(70, 26, 17.5, 6, seed=6, jit=.03, chrom=3), vb=(140, 52), fill="#F2A99B")
mfb = Sh(rr_k(6, 13, 148, 34, 12, seed=7, bulge=.8))
stri = lambda xs, y0, y1, w=2: stroke("".join("M%sV%s" % (nums([x, y0]), n(y1)) for x in xs), A, w, stroke_opacity=.5)
fl = lambda x, y, rx=10, seed=1: nuc(x, y, rx, 3.6, seed=seed, fill=D, sw=1.3, nl=0, chrom=2, gl=False)
add("cell_muscle_fiber", "Skeletal muscle fibre", "myofiber myocyte striated sarcomere myotube",
    body(mfb, depth=4.5) + stri(range(18, 146, 8), 17.5, 42.5) + stroke("".join("M%sV42.5" % nums([x, 17.5]) for x in range(22, 146, 8)), O, .8, stroke_opacity=.3)
    + fl(40, 18.5, seed=2) + fl(104, 18.5, seed=3) + fl(72, 41.5, seed=4) + fl(132, 41.5, 8, seed=5), vb=(160, 60), fill="#F2A99B", accent=RED, detail=VIOLET)
mbl = Sh(poly=ribbon([(5, 34), (22, 30), (40, 27), (56, 26), (72, 28), (90, 25), (105, 20)], [1.2, 10, 22, 27, 20, 9, 1.2]))
add("cell_myoblast", "Myoblast", "muscle progenitor myogenic precursor MyoD C2C12 differentiation",
    body(mbl, depth=4) + fibres(["M22,31 Q54,22 92,25", "M26,33 Q56,34 88,28"]) + ves([(34, 30), (78, 27)], 1.3) + nuc(55, 27, 12.5, 8, rot=-4, seed=8), vb=(110, 54), fill="#F2B5A5")
fibre = Sh(slab(5, 34, 140, 31, 4), t=.7)
sat = Sh(poly=ribbon([(42, 31), (60, 26.5), (75, 25), (90, 26.5), (108, 31)], [3, 9, 13, 9, 3]))
add("cell_satellite", "Satellite cell", "muscle stem cell Pax7 regeneration quiescent basal lamina niche",
    body(fibre, depth=4.5, gl=False, wash=.12) + stri(range(14, 140, 8), 38, 61) + fl(124, 39.5, 9, seed=3) + fl(26, 59.5, 9, seed=4)
    + body(sat, fill=D, sw=2, depth=3, mid=False, wash=.2, glw=1.4) + nuc(75, 26, 8.5, 4.6, seed=10, sw=1.3, nl=0)
    + dash("M30,33 C46,22 60,15 75,15 S104,22 120,33", O, 1.4, .6, "3 3"), vb=(150, 72), fill="#F2A99B", accent=RED, detail="#BFE0D2")
mt = Sh(poly=ribbon([(5, 32), (24, 30), (50, 29), (80, 30), (110, 29), (136, 30), (155, 28)], [1.2, 17, 25, 27, 25, 17, 1.2]))
add("cell_myotube", "Myotube", "multinucleated syncytium myogenesis fusion differentiated muscle C2C12",
    body(mt, depth=4.5) + stri(range(30, 132, 7), 21, 39, 1.4)
    + "".join(nuc(x, 30 - (i % 2) * .6, 8.5, 6.2, seed=11 + i, sw=1.4, chrom=2) for i, x in enumerate((38, 59, 80, 101, 122))), vb=(160, 60), fill="#F2B5A5", accent="#8E7CC3")
cm = Sh([(10, 31), (30, 29), (56, 29), (78, 28), (90, 20), (98, 11), (114, 10), (130, 12), (131, 24), (130, 36), (116, 37), (108, 39), (103, 45), (108, 51), (116, 53), (130, 54), (131, 66), (130, 78), (114, 80), (98, 79), (90, 70), (78, 62), (56, 61), (30, 61), (10, 59), (9, 45)], t=.8)
step = lambda x, y0, y1: stroke("M%s v%s h3 v%s h-3 v%s" % (P(x, y0), n((y1 - y0) / 3), n((y1 - y0) / 3), n((y1 - y0) / 3)), O, 2.6)
add("cell_cardiomyocyte", "Cardiomyocyte", "heart cardiac muscle myocyte intercalated disc",
    body(cm, depth=5) + stri(range(18, 84, 7), 33.5, 56.5, 1.7) + stri((100, 107, 114, 121), 15, 32.5, 1.7) + stri((100, 107, 114, 121), 57.5, 75, 1.7)
    + mito(30, 37, 7, 3, 0, fill=F2, op=.5) + mito(68, 53, 7, 3, 0, fill=F2, op=.5) + mito(92, 45, 7, 3, 90, fill=F2, op=.5)
    + nuc(50, 45, 13, 8.5, seed=12, fill=D) + step(9.5, 32, 58) + step(129.5, 13, 35) + step(129.5, 55, 77), vb=(140, 90), fill="#F2A99B", accent=RED, detail=VIOLET)

# =============================================================== fat, liver, endocrine
b = rb(50, 50, 42, seed=9, jit=.025); dr = rb(47, 47, 33.5, seed=10, jit=.025)
add("cell_adipocyte", "Adipocyte", "fat cell lipid droplet adipose white",
    body(b, wash=0, gl=False) + cpath(dr.d, A, O, 1.5) + shade(dr, A, base=1, depth=9, glw=3, wash=.34)
    + nuc(78.6, 78.4, 8.5, 3.7, rot=-45, seed=2, fill=D, nl=0, chrom=0, sw=1.4) + ves([(86, 62), (62, 86)], 1.4), fill=PEACH, accent=YELLOW, detail=VIOLET)
hep = Sh(poly=radial(50, 50, 40, seed=12, jit=.02, waves=[(6, .042, 0)]))
add("cell_hepatocyte", "Hepatocyte", "liver cell binucleate parenchyma",
    body(hep) + er(37, 48, 14, 150, 290, layers=2) + er(63, 55, 14, -40, 80, layers=2) + mito(52, 27, 8.5, 3.8, 10, fill=F2, op=.45) + mito(30, 68, 8.5, 3.8, -30, fill=F2, op=.45) + mito(70, 30, 8, 3.6, 50, fill=F2, op=.45)
    + specks(sc(hep, 16, seed=3, mind=6, avoid=[(37, 48, 16), (63, 55, 16)], margin=6), 1.1, .3) + nuc(37, 48, 11, seed=13) + nuc(63, 55, 11, seed=14), fill="#E2A28B")
hsb = [(-100, 1.3, 12, 1.5), (-45, 1.6, 10, 1.5), (5, 1.2, 12, 1.5), (60, 1.5, 10, 1.5), (120, 1.3, 12, 1.5), (180, 1.6, 10, 1.5), (225, 1.0, 12, 1.5)]
hsc_ = Sh(poly=radial(50, 50, 18, bumps=hsb, seed=15, jit=.06, swirl=9))
add("cell_hepatic_stellate", "Hepatic stellate cell", "Ito cell HSC liver vitamin A lipid droplets fibrosis perisinusoidal",
    body(hsc_, depth=3.5, wash=.15) + nuc(47, 49, 8.5, 7, seed=16, nl=0)
    + gran([(60, 44, 3.6), (58, 56, 3), (44, 60, 3.2), (38, 42, 2.6), (52, 38, 2.4), (66, 52, 1.8), (36, 54, 1.8)], fill=D, ring=.45), fill="#CFE0B8", detail=GOLD)
ac = Sh([(34, 8), (46, 8), (52, 14), (58, 34), (68, 60), (76, 84), (76, 98), (66, 104), (40, 105), (14, 104), (4, 98), (4, 84), (12, 60), (22, 34), (28, 14)])
add("cell_acinar", "Pancreatic acinar cell", "exocrine pancreas zymogen granules digestive enzymes amylase secretory",
    body(ac, depth=5) + er(40, 92, 15, 185, 355, layers=4, gap=3, ry=11, op=.34)
    + gran([p for p in sc(ac, 60, seed=6, mind=6.4, margin=4.5) if p[1] < 62], 2.9, fill=D, seed=2, ring=.5) + nuc(40, 84, 11.5, 9.5, seed=17), vb=(80, 112), fill="#E9C6E2", detail="#B5527E")
b = rb(50, 50, 40, seed=18)
add("cell_alpha", "Alpha cell", "pancreas islet glucagon endocrine secretory granules",
    body(b) + gran(sc(b, 26, seed=9, mind=7, avoid=[(42, 49, 17)], margin=6), 2.4, fill=D, seed=3, ring=.5) + nuc(42, 49, 14, seed=19), fill="#F4D3C2", detail=RED)
b = rb(50, 50, 40, seed=20)
gr = sc(b, 13, seed=12, mind=12.5, avoid=[(40, 50, 20)], margin=8)
add("cell_beta", "Beta cell", "pancreas islet insulin granules endocrine secretory",
    body(b) + grp("".join(dot(x, y, 5.4) for x, y in gr), fill=F2, stroke=O, stroke_width=1.1, stroke_opacity=.7)
    + grp("".join('<path d="M%sl2.6-1.6 2.4 2.6-2.8 2.2-2.6-1.2z"/>' % nums([x - 1.2, y - .8]) for x, y in gr), fill=D, stroke=D, stroke_width=1, stroke_linejoin="round")
    + nuc(40, 50, 14, seed=21), fill=PEACH, detail="#5B5BA8", fill2=CREAM)
chf = Sh(poly=radial(50, 50, 39, seed=22, jit=.03, waves=[(5, .05, 30)]))
add("cell_chromaffin", "Chromaffin cell", "adrenal medulla adrenaline epinephrine catecholamine dense core vesicles neuroendocrine",
    body(chf) + gran(sc(chf, 30, seed=14, mind=6.4, avoid=[(47, 48, 16)], margin=6), 2.2, fill=D, seed=5, ring=.5, vary=.45) + nuc(47, 48, 13.5, seed=23), fill="#F0D9A8", detail="#7A4E2D")

# =============================================================== cartilage, bone
terr = Sh(rr_k(8, 10, 84, 80, 26, seed=24, bulge=3)); lac = rb(50, 50, 31, ry=28, seed=25, jit=.04); cc = rb(50, 50, 25, ry=22, seed=26, jit=.06)
add("cell_chondrocyte", "Chondrocyte", "cartilage lacuna extracellular matrix collagen II aggrecan",
    cpath(terr.d, D, O, OSW) + cpath(terr.d, O, fill_opacity=.14) + cpath(terr.inset(2, 6), D) + fibres(["M16,28 Q30,16 48,15", "M84,72 Q72,86 52,86", "M16,60 Q18,76 30,84", "M70,16 Q84,24 86,40"], O, 1.1, .22)
    + cpath(lac.d, F2, O, 1.3, fill_opacity=.75) + body(cc, sw=2, depth=5) + gran([(64, 40, 3), (36, 62, 2.4), (62, 62, 2)], fill=F2, ring=.4, shine=False, op=.7) + nuc(47, 49, 11.5, 10, seed=27),
    fill="#CFE3F5", detail="#B8D8C8")
ocb = [(-90, .9, 10, 1.4), (-45, 1.5, 7, 1.6), (0, 1.3, 8, 1.5), (45, 1.5, 7, 1.6), (90, .9, 10, 1.4), (135, 1.5, 7, 1.6), (180, 1.3, 8, 1.5), (225, 1.5, 7, 1.6)]
oc = Sh(poly=radial(50, 50, 16, bumps=ocb, seed=28, jit=.05, swirl=7))
mat = Sh(rr_k(5, 8, 90, 84, 14, seed=29, bulge=2))
add("cell_osteocyte", "Osteocyte", "bone lacuna canaliculi mechanosensing sclerostin mineralised matrix",
    cpath(mat.d, D, O, OSW) + cpath(mat.d, O, fill_opacity=.14) + cpath(mat.inset(2, 6), D)
    + stroke("M12,30 Q30,24 50,26 T88,28 M12,74 Q34,80 54,77 T88,72", O, 1.1, stroke_opacity=.2)
    + ell(50, 50, 25, 18, fill=F2, stroke=O, sw=1.2, fill_opacity=.7) + body(oc, sw=2, depth=3.5, wash=.15, mid=False) + nuc(50, 50, 11, 7.5, seed=30), fill="#CFE3F5", detail="#EAD9B5")
ocl = Sh(poly=radial(60, 52, 50, ry=40, seed=31, jit=.025, bumps=[(90, -.38, 78, .6)]))
bone = Sh(slab(5, 74, 110, 20, 5), t=.7)
ruf = "".join("M%sq-2.4 8-4.8 0" % nums([x, 70]) for x in range(34, 92, 7))
add("cell_osteoclast", "Osteoclast", "bone resorption multinucleated giant cell ruffled border",
    cpath(bone.d, F2, O, 2.2) + cpath(bone.d, O, fill_opacity=.14) + cpath(bone.inset(1.5, 4), F2) + path("M30,75 Q60,88 90,75 Z", fill=O, stroke=None, fill_opacity=.22)
    + specks([(48, 80), (60, 82), (72, 80), (55, 78), (66, 77.5)], 1, .4)
    + body(ocl) + stroke(ruf, O, 1.6, stroke_opacity=.75) + ves([(40, 62), (58, 64), (78, 61), (68, 66), (49, 66)], 1.9)
    + "".join(nuc(x, y, 8.5, 7.5, seed=33 + i, sw=1.4, chrom=2) for i, (x, y) in enumerate([(38, 42), (58, 30), (80, 42), (60, 49)])), vb=(120, 100), fill=PINK, fill2=CREAM)
s = ""
for i in range(3):
    x = 13 + 32 * i; y = 17 + (i % 2)
    ob = Sh([(x + 3, 65), (x, 61), (x - .4, 44), (x, 28), (x + 5, 20), (x + 15, y), (x + 25, 20), (x + 30, 28), (x + 30.4, 44), (x + 30, 61), (x + 27, 65), (x + 15, 65.6)])
    s += body(ob, sw=2.1, depth=4, mid=False, wash=.2, glw=1.6) + er(28 + 32 * i, 34, 10, 20, 160, layers=2, gap=2.4, op=.3) + nuc(28 + 32 * i, 33, 8, seed=50 + i, sw=1.4, chrom=2)
osd = Sh(slab(7, 63.5, 106, 8, 3), t=.7); bn = Sh(slab(6, 71, 108, 16, 4), t=.7)
add("cell_osteoblast", "Osteoblasts", "bone formation osteoid matrix deposition",
    cpath(bn.d, F2, O, 2.2) + cpath(bn.d, O, fill_opacity=.14) + cpath(bn.inset(1.5, 4), F2) + body(osd, fill=D, sw=2, depth=2, base=1.2, mid=False, wash=0, gl=False) + s,
    vb=(120, 92), fill=LBLUE, fill2=CREAM, detail=YELLOW)

# =============================================================== vessels
endo = Sh([(6, 35), (20, 33), (34, 28), (46, 18), (58, 12), (72, 12), (84, 18), (96, 28), (110, 33), (124, 35), (125, 40), (118, 43), (90, 43.5), (65, 43.5), (40, 43.5), (12, 43), (5, 40)])
add("cell_endothelial", "Endothelial cell", "vessel lining endothelium vascular HUVEC",
    body(endo, depth=4) + ves([(30, 36), (100, 36), (38, 33)], 1.3) + stroke("M12,39.5 H118", O, 1, stroke_opacity=.2) + nuc(65, 27.5, 16, 8.5, seed=6), vb=(130, 52), fill="#F2A99B")
wall = rb(50, 50, 43, seed=61, jit=.02); lum = rb(50, 50, 27, seed=62, jit=.04)
ering = rb(50, 50, 34.5, seed=63, jit=.03)
ecs = cpath(ering.d, F, O, 1.6) + cpath(ering.under(.3), O, fill_opacity=.18) + cpath(ering.inset(1, 5), F)
ecs += "".join(line(*pol(50, 50, 27.5, a), *pol(50, 50, 33.5, a), O, 1.2, stroke_opacity=.6) for a in range(8, 360, 60))
ecs += grp("".join(el("ellipse", rx=5, ry=2.2, transform="translate(%s) rotate(%s)" % (P(*pol(50, 50, 31, a)), a + 90)) for a in range(38, 360, 60)), fill=O, fill_opacity=.5)
rbcs = "".join(g(ell(0, 0, 7.6, 6, fill=A, sw=1.5) + ell(0.6, 0.8, 6, 4.4, fill=O, stroke=None, fill_opacity=.16) + ell(-.5, -.6, 5.4, 3.9, fill=A, stroke=None) + ell(0, 0, 3, 2, fill=O, stroke=None, fill_opacity=.22)
                 + stroke("M-4.6,-2 Q-2,-4.4 1.6,-4", F2, 1.1, stroke_opacity=.7), "translate(%s %s) rotate(%s)" % (x, y, r)) for x, y, r in [(42, 42, -20), (60, 50, 15), (45, 60, 30)])
add("cell_blood_vessel", "Blood vessel cross-section", "capillary artery vein endothelium lumen vasculature",
    body(wall, fill=D, depth=5, wash=.15) + ecs + cpath(lum.d, F2, O, 1.6) + cpath(lum.d, O, fill_opacity=.12) + cpath(lum.inset(1, 5, dirn=LT), F2) + rbcs,
    fill=PINK, accent=RED, detail=CORAL, fill2=CREAM)
# pericyte: body sitting on a capillary, processes wrapped round it
capl = Sh(slab(5, 46, 150, 25, 4, bow=1.2), t=.7)
per = Sh(poly=ribbon([(20, 44), (50, 39), (80, 33), (110, 39), (140, 44)], [1.2, 8, 22, 8, 1.2]))
wraps = ["M48,40 C44,50 46,62 52,71", "M66,38 C60,50 62,62 68,71.5", "M96,38 C102,50 100,62 94,71.5", "M114,40 C118,50 116,62 110,71", "M30,43 C27,52 28,62 32,70.5", "M131,43 C134,52 133,62 129,70.5"]
o1, f1 = compound([(d, 3.4) for d in wraps], sw=1.3)
add("cell_pericyte", "Pericyte", "mural cell capillary vessel wall blood-brain barrier PDGFRB NG2 microvasculature",
    body(capl, fill=D, depth=6, wash=.2, sw=2.2) + stroke("M10,59 H150", O, 1, stroke_opacity=.25, stroke_dasharray="6 5")
    + specks([(22, 60), (58, 59), (102, 59), (138, 60)], 2.4, .22) + o1 + f1 + body(per, depth=4, sw=2.2) + nuc(80, 34, 11, 6.5, seed=7, sw=1.4),
    vb=(160, 84), fill="#CFE0B8", detail="#F2A99B")


# =============================================================== stem cells, cell states
def renew(cx=50, cy=50, r=43, color=D, w=3.2, two=True):
    """Self-renewal arrows circling a cell."""
    s = stroke(arc(cx, cy, r, 200, 316), color, w) + arrowhead(*pol(cx, cy, r, 322), 322 + 86, 5.2, color)
    if two: s += stroke(arc(cx, cy, r, 20, 136), color, w) + arrowhead(*pol(cx, cy, r, 142), 142 + 86, 5.2, color)
    return s


b = rb(50, 50, 29, seed=81)
add("cell_stem", "Stem cell", "pluripotent iPSC ESC progenitor self-renewal",
    renew() + body(b) + ves([(70, 60), (30, 62)], 1.5) + nuc(49.5, 49.5, 19.5, seed=82, nl=2), fill=YELLOW, detail=TEAL)
b = Sh(poly=radial(50, 50, 28, seed=83, jit=.09, bumps=[(30, .14, 22), (200, .12, 24), (290, .1, 20)]))
cn = Sh(poly=radial(49, 50, 17.5, seed=84, jit=.12, bumps=[(120, -.25, 30)]))
add("cell_cancer_stem", "Cancer stem cell", "CSC tumour initiating cell self-renewal stemness resistance CD44 CD133",
    renew() + body(b) + nucsh(cn, nl=2, chrom=4, seed=3), fill="#E8A9C0", accent="#8E6BB8", detail=RED)


def colony(sh, k, seed, r=5.2, mind=11.5, margin=7.5, sw=1.2):
    """Tightly packed small cells inside a colony outline: nuclei with nucleoli and faint boundaries."""
    pts = sc(sh, k, seed=seed, mind=mind, margin=margin)
    return (grp("".join(dot(x, y, r + 2.6) for x, y in pts), fill=N, stroke=O, stroke_width=1, stroke_opacity=.28)
            + grp("".join(dot(x, y, r) for x, y in pts), fill=A, stroke=O, stroke_width=sw)
            + grp("".join(dot(x + r * .25, y + r * .2, r * .32) for x, y in pts), fill=O, fill_opacity=.45)
            + grp("".join(dot(x - r * .4, y - r * .42, r * .22) for x, y in pts), fill=F2, fill_opacity=.6))


ipc = Sh(poly=radial(50, 50, 42, ry=39, seed=85, jit=.035))
add("cell_ipsc_colony", "iPSC colony", "induced pluripotent stem cells reprogramming colony culture hiPSC pluripotency",
    body(ipc, depth=7) + colony(ipc, 24, 3), fill="#F7E3B0", accent="#7B8CDE")
dome = Sh([(8, 70), (10, 52), (22, 34), (40, 22), (60, 19), (80, 23), (97, 35), (109, 52), (112, 70), (104, 76), (60, 78), (16, 76)])
feed = Sh(slab(4, 76, 112, 9, 3.5), t=.7)
add("cell_esc_colony", "Embryonic stem cell colony", "ESC ES cells pluripotent dome colony feeder mESC hESC culture",
    body(feed, fill=D, sw=2, depth=2, base=1.2, mid=False, wash=0, gl=False) + "".join(ell(x, 80.5, 6, 2, fill=O, stroke=None, fill_opacity=.3) for x in (22, 60, 98))
    + body(dome, depth=7) + colony(dome, 19, 5, r=5.4, mind=12.5), vb=(120, 92), fill="#CFE6D8", accent="#7B8CDE", detail="#E9C9A8")


# --- mitosis
def aster(x, y, k=7, r=5, start=0):
    d = "".join("M%sL%s" % (nums(pol(x, y, 1.5, start + 360 * i / k)), nums(pol(x, y, r, start + 360 * i / k))) for i in range(k))
    return stroke(d, O, .9, stroke_opacity=.45) + circ(x, y, 1.9, fill=O, stroke=None, fill_opacity=.8)


def spindle(p1, p2, ys, xm=None, op=.38):
    xm = (p1[0] + p2[0]) / 2 if xm is None else xm
    d = "".join("M%sQ%s %s" % (nums(p1), nums([(p1[0] + xm) / 2, (p1[1] + y) / 2 + (y - p1[1]) * .28]), nums([xm, y])) for y in ys)
    d += "".join("M%sQ%s %s" % (nums(p2), nums([(p2[0] + xm) / 2, (p2[1] + y) / 2 + (y - p2[1]) * .28]), nums([xm, y])) for y in ys)
    return stroke(d, O, 1, stroke_opacity=op)


def chroms(ds, w=3.4):
    d = "".join(ds); return stroke(d, O, w + 2) + stroke(d, A, w) + stroke(d, F2, .9, stroke_opacity=.35)


b = rb(50, 50, 40, seed=91)
env = rb(50, 50, 23, seed=92, jit=.05)
xs = lambda x, y, a, l=5: "M%sL%sM%sL%s" % (nums(pol(x, y, l, a)), nums(pol(x, y, l, a + 180)), nums(pol(x, y, l, a + 70)), nums(pol(x, y, l, a + 250)))
add("cell_prophase", "Mitosis: prophase", "mitosis prophase chromosome condensation nuclear envelope centrosome cell cycle M phase",
    body(b) + cpath(env.d, A, fill_opacity=.22) + stroke(env.d, O, 1.4, stroke_opacity=.6, stroke_dasharray="5 3.5")
    + chroms([xs(41, 42, 20), xs(57, 40, 80), xs(60, 55, 140), xs(46, 59, 50), xs(51, 49, 110, 4)], 2.8) + aster(27, 28, start=20) + aster(74, 30, start=50), fill=PEACH)
add("cell_metaphase", "Mitosis: metaphase", "mitosis metaphase plate spindle chromosome alignment kinetochore cell cycle",
    body(b) + spindle((17, 50), (83, 50), (30, 38, 46, 54, 62, 70)) + chroms(["M%sl-3.4-3.2M%sl3.4-3.2M%sl-3.4 3.2M%sl3.4 3.2" % ((nums([50, y]),) * 4) for y in (30, 38, 46, 54, 62, 70)], 2.8)
    + aster(17, 50, 6, 5, 60) + aster(83, 50, 6, 5, 0), fill=PEACH)
b2 = rb(50, 50, 44, ry=35, seed=93)
vee = lambda x, y, sgn: "M%sl%sl%s" % (nums([x + sgn * 5.5, y - 2.6]), nums([-sgn * 5.5, 2.6]), nums([sgn * 5.5, 2.6]))
add("cell_anaphase", "Mitosis: anaphase", "mitosis anaphase sister chromatid separation spindle segregation cell cycle",
    body(b2) + spindle((12, 50), (88, 50), (30, 40, 50, 60, 70), op=.3) + stroke("M36,36 H64 M36,50 H64 M36,64 H64", O, 1, stroke_opacity=.3)
    + chroms([vee(31, y, 1) for y in (30, 40, 50, 60, 70)] + [vee(69, y, -1) for y in (30, 40, 50, 60, 70)], 2.6) + aster(12, 50, 6, 4.5, 60) + aster(88, 50, 6, 4.5, 0), fill=PEACH)
telo = Sh(poly=radial(60, 45, 47, ry=34, seed=94, jit=.02, bumps=[(90, -.42, 24), (270, -.42, 24)]))
tn = lambda x, sd: (cpath(rb(x, 45, 12.5, 14, seed=sd, jit=.06).d, A, fill_opacity=.9) + stroke(rb(x, 45, 12.5, 14, seed=sd, jit=.06).d, O, 1.4, stroke_opacity=.7, stroke_dasharray="6 3")
                    + blobs([(x - 4, 40), (x + 4, 43), (x - 2, 50), (x + 3, 52)], 3.2, seed=sd, op=.3))
add("cell_telophase", "Mitosis: telophase and cytokinesis", "mitosis telophase cytokinesis cleavage furrow midbody daughter cells abscission cell cycle",
    body(telo) + stroke("M44,41 H76 M44,45 H76 M44,49 H76", O, 1, stroke_opacity=.35) + rect(57.5, 39.5, 5, 11, rx=2, fill=O, stroke=None, fill_opacity=.4)
    + tn(32, 3) + tn(88, 4) + stroke("M60,22 v5 M60,68 v-5", D, 2.6) + arrowhead(60, 30, 90, 3.6, D) + arrowhead(60, 60, -90, 3.6, D), vb=(120, 90), fill=PEACH, detail=CORAL)
dv = Sh(poly=radial(60, 45, 49, ry=33, seed=95, jit=.02, bumps=[(90, -.24, 28), (270, -.24, 28)]))
arcc = lambda x, f: ["M%sq%s 0 %s" % (nums([x, y]), nums([f * 6, 4.5]), "9") for y in (24, 36, 48, 60)]
add("cell_dividing", "Dividing cell", "mitosis cytokinesis proliferation division anaphase",
    body(dv) + spindle((13, 45), (107, 45), (24, 38, 52, 66), op=.3) + chroms(arcc(40, -1) + arcc(80, 1), 3.6) + aster(13, 45, 6, 4.5, 60) + aster(107, 45, 6, 4.5, 0), vb=(120, 90), fill=PEACH)

# --- death and stress
core = rb(48, 52, 22, seed=101, jit=.05)
blebs = [(27, 36, 10.5), (49, 25, 9), (71, 35, 11.5), (77, 59, 9), (61, 78, 10.5), (35, 75, 9.5), (22, 56, 8)]
bl_ = [rb(x, y, r, seed=102 + i, jit=.04) for i, (x, y, r) in enumerate(blebs)]
o1, f1 = compound([core] + bl_)
frag = [(41, 46, 5.5), (55, 50, 6.2), (45, 60, 5), (71, 35, 3.6), (35, 75, 3)]
bodies = [(92, 40, 4.6), (88, 86, 5), (10, 22, 4.4), (93, 68, 3), (12, 84, 3.6)]
add("cell_apoptotic", "Apoptotic cell", "apoptosis cell death blebbing dying caspase",
    "".join(minicell(x, y, r, sw=1.6, depth=2, wash=0) for x, y, r in bodies) + circ(88, 86, 1.8, fill=A, stroke=O, sw=.9)
    + o1 + f1 + "".join(cpath(b_.d, O, fill_opacity=.2) + cpath(b_.inset(0, 4), F) + b_.gloss(off=2.2, w=1.5, dot=False, minlen=4) for b_ in bl_)
    + cpath(core.d, O, fill_opacity=.12) + cpath(core.inset(0, 5), F)
    + "".join(circ(x, y, r, fill=A, sw=1.4) + circ(x + .4, y + .5, r * .7, fill=O, stroke=None, fill_opacity=.3) + circ(x - r * .3, y - r * .3, r * .25, fill=F2, stroke=None, fill_opacity=.55) for x, y, r in frag),
    fill="#D8D2C4", accent="#6C6FA8")
ne = Sh(poly=radial(44, 50, 36, seed=103, jit=.06, waves=[(7, .03, 0)]))
add("cell_necrotic", "Necrotic cell", "necrosis necroptosis cell death swelling membrane rupture lysis DAMPs",
    cpath(ne.d, F) + shade(ne, F, depth=6, gl=False, wash=.3) + stroke(ne.d, O, OSW, stroke_dasharray="13 6")
    + cpath(rb(40, 48, 14, seed=5, jit=.08).d, A, fill_opacity=.4) + stroke(rb(40, 48, 14, seed=5, jit=.08).d, O, 1.3, stroke_opacity=.55, stroke_dasharray="4 3")
    + ves([(60, 36, 4.5), (62, 62, 5.5), (36, 72, 4), (24, 34, 3.4), (52, 76, 2.6)])
    + specks([(86, 30), (91, 44), (88, 62), (82, 78), (95, 54), (84, 18), (76, 90), (94, 70), (89, 86)], 1.5, .7, D) + specks([(92, 36), (87, 70), (96, 62), (80, 12)], .9, .5), fill="#E3DCCB", accent="#8A8FB5", detail="#B56576")
py = Sh(poly=radial(50, 50, 28, seed=105, jit=.03, bumps=[(-60, .2, 20, .6), (10, .24, 18, .6), (95, .2, 20, .6), (170, .22, 18, .6), (240, .18, 18, .6)]))
pores = [py.at(f) for f in (.04, .16, .3, .43, .57, .7, .84, .93)]
add("cell_pyroptotic", "Pyroptotic cell", "pyroptosis gasdermin pore inflammasome IL-1 beta caspase-1 inflammatory cell death",
    grp("".join(dot(x + 9 * math.cos(math.radians(a)) + 3 * ((i * 5) % 3 - 1), y + 9 * math.sin(math.radians(a)) + 2 * ((i * 3) % 3 - 1), 1.9 - .3 * (i % 2)) for i, (x, y, a) in enumerate(pores))
        + "".join(dot(x + 15 * math.cos(math.radians(a + 14)), y + 15 * math.sin(math.radians(a + 14)), 1.3) for x, y, a in pores), fill=D, stroke=O, stroke_width=.8, stroke_opacity=.5)
    + body(py, depth=5.5) + "".join(circ(x, y, 3, fill=F2, sw=1.5) + circ(x, y, 1, fill=O, stroke=None, fill_opacity=.6) for x, y, a in pores)
    + ves([(62, 60, 3.6), (38, 62, 2.8)]) + nuc(47, 48, 11.5, seed=106, chrom=4), fill="#F4C9B0", detail="#D1495B", accent="#8A7BC8")
b = rb(50, 50, 40, seed=107, jit=.035)
aph = lambda x, y, r, a=0: (circ(x, y, r, fill=F2, sw=1.1, fill_opacity=.8) + circ(x, y, r - 1.7, fill=N, stroke=O, sw=.9, stroke_opacity=.6)
                            + g(el("rect", x=-r * .45, y=-r * .2, width=r * .9, height=r * .4, rx=r * .2, fill=D, stroke=O, stroke_width=.8, stroke_opacity=.6), "translate(%s %s) rotate(%s)" % (x, y, a)))
add("cell_autophagic", "Autophagic cell", "autophagy autophagosome LC3 phagophore lysosome mitophagy starvation",
    body(b) + aph(70, 40, 6.5, 30) + aph(66, 64, 5.6, -40) + aph(34, 70, 5, 70) + aph(28, 36, 4.6, 10)
    + stroke(arc(52, 78, 6, 150, 380), O, 2.6) + stroke(arc(52, 78, 6, 150, 380), F2, 1) + mito(52, 78, 6.5, 3, 20) + mito(52, 24, 8, 3.6, -10) + nuc(46, 50, 14, seed=108), fill=PEACH, detail=TEAL)
sn = Sh(poly=radial(65, 50, 44, ry=34, seed=109, jit=.07, bumps=[(-30, .3, 30, .7), (40, .26, 34, .7), (130, .3, 30, .7), (200, .28, 30, .7), (270, .12, 30)], waves=[(9, .02, 0)]))
add("cell_senescent", "Senescent cell", "senescence SASP flattened enlarged SA-beta-gal p16 p21 ageing growth arrest",
    body(sn, depth=5, wash=.16) + fibres(["M24,44 Q60,30 108,36", "M22,56 Q64,60 112,52", "M36,70 Q70,76 104,66", "M40,28 Q70,20 100,26"], O, 1, .2)
    + ves([(92, 40, 4.4), (96, 60, 3.4), (36, 62, 4), (44, 34, 2.8), (84, 72, 2.6), (30, 48, 2.2)]) + specks(sc(sn, 14, seed=4, mind=8, avoid=[(64, 50, 22)], margin=6), 1.2, .5, D)
    + nuc(64, 50, 19, 15, seed=110, chrom=0, nl=0) + specks([(56, 44), (66, 42), (72, 50), (62, 54), (70, 58), (56, 54), (63, 48)], 2, .42), vb=(130, 100), fill="#CFE3DD", detail="#3F8FB5", accent="#8A9BD8")
mig = Sh([(6, 48), (20, 43), (36, 36), (50, 28), (66, 16), (84, 9), (102, 8), (116, 14), (124, 24), (129, 36), (131, 48), (129, 60), (124, 71), (115, 79), (101, 83), (84, 80), (66, 72), (50, 64), (36, 58), (20, 53)])
add("cell_migrating", "Migrating cell", "migration motility lamellipodium leading edge chemotaxis polarity crawling invasion",
    body(mig, depth=5) + grp("".join(el("path", d=smooth(arcpts(70, 45, r, -48, 48, ry=r * .72), closed=False)) for r in (38, 46, 54)), fill=N, stroke=O, stroke_width=1.1, stroke_opacity=.28, stroke_linecap="round")
    + hairs(mig, .31, .2, 9, 4.5, 1.4, 0, op=.9) + fibres(["M22,46 Q50,38 86,30", "M22,50 Q50,52 86,62"], O, 1, .22) + ves([(90, 56), (96, 36)], 1.5)
    + nuc(56, 46, 13, 9.5, seed=111) + stroke("M134,45 h12", D, 3) + arrowhead(149, 45, 0, 5, D), vb=(158, 90), fill="#F6D7B0", detail=CORAL)

# --- tumour
tb_ = Sh(poly=radial(50, 50, 37, seed=113, jit=.11, bumps=[(40, .1, 30), (160, .12, 30), (275, .1, 26)]))
tnu = Sh(poly=radial(48, 50, 20, seed=114, jit=.14, bumps=[(60, -.22, 26)]))
add("cell_tumor", "Tumour cell", "cancer malignant neoplastic transformed tumor",
    body(tb_) + mito(74, 66, 8, 3.6, -40, fill=A, op=.45) + ves([(76, 38), (26, 66)], 1.6) + nucsh(tnu, nl=2, chrom=4, seed=5), fill="#E8A9C0", accent="#8E6BB8")
ep = Sh(rr_k(5, 16, 44, 50, 9, seed=115, bulge=1))
ms = Sh([(80, 52), (96, 38), (114, 32), (132, 24), (150, 8), (158, 12), (148, 30), (154, 48), (160, 64), (152, 68), (138, 58), (122, 58), (106, 64), (88, 70), (80, 64)])
add("cell_emt", "Epithelial–mesenchymal transition", "EMT tumour cell invasion metastasis mesenchymal vimentin E-cadherin loss plasticity",
    villi(11, 43, 18, 5, 8, w=1.4) + body(ep, depth=4, mid=False) + nuc(27, 44, 11, seed=116, sw=1.5)
    + stroke("M55,41 h14", D, 3.2) + arrowhead(73, 41, 0, 5.4, D)
    + body(ms, depth=4, mid=False) + fibres(["M92,52 Q120,40 150,18", "M94,58 Q124,50 152,60"], O, 1, .25) + nuc(114, 47, 12, 8, rot=-14, seed=117, sw=1.5), vb=(164, 76), fill="#E8A9C0", accent="#8E6BB8", detail=CORAL)
ctc = [(36, 38, 21, 1), (64, 34, 19, 2), (70, 62, 20, 3), (42, 66, 20, 4), (52, 50, 15, 5)]
s = ""
for x, y, r, sd in ctc:
    cs = Sh(poly=radial(x, y, r, seed=120 + sd, jit=.09))
    s += body(cs, sw=2.1, depth=4, mid=False, wash=.18, glw=1.6) + nucsh(Sh(poly=radial(x - 1, y, r * .52, seed=130 + sd, jit=.13)), sw=1.4, chrom=2, seed=sd)
plt_ = lambda x, y, a: g(ell(0, 0, 5.4, 3.2, fill=D, sw=1.2) + ell(-.8, -.6, 3.2, 1.5, fill=F2, stroke=None, fill_opacity=.45), "translate(%s %s) rotate(%s)" % (x, y, a))
add("cell_ctc_cluster", "Circulating tumour cell cluster", "CTC circulating tumor cells microemboli metastasis liquid biopsy bloodstream platelets",
    s + plt_(14, 56, 60) + plt_(88, 46, 100) + plt_(58, 88, 10) + plt_(52, 13, -10), fill="#E8A9C0", accent="#8E6BB8", detail=LILAC)
sph = rb(50, 50, 43, seed=141, jit=.03, waves=[(12, .02, 0)])
cells_ = [(50 + 14.6 * (q + r_ / 2), 50 + 14.6 * .866 * r_) for q in range(-3, 4) for r_ in range(-3, 4)]
cells_ = [(x, y) for x, y in cells_ if math.hypot(x - 50, y - 50) < 34]
core = rb(50, 50, 17, seed=142, jit=.08)
add("cell_spheroid", "Tumour spheroid", "cancer cell cluster aggregate 3D culture tumoroid",
    body(sph, depth=8) + cpath(core.d, O, fill_opacity=.16) + grp("".join(dot(x, y, 7.6) for x, y in cells_), fill=N, stroke=O, stroke_width=1.1, stroke_opacity=.4)
    + grp("".join(dot(x + .3, y + .3, 3.3) for x, y in cells_), fill=A, stroke=O, stroke_width=.9, stroke_opacity=.7)
    + grp("".join(dot(x - 1, y - 1, .9) for x, y in cells_), fill=F2, fill_opacity=.6), fill="#E8A9C0", accent="#8E6BB8")
buds_ = [(50, 57, 28), (25, 30, 14), (76, 27, 12), (83, 72, 10.5)]
org = Sh(poly=lobes(50, 54, buds_, jit=.02))
lums = [rb(50, 57, 17.5, seed=144, jit=.05)] + [rb(x, y, r - 8.2, seed=145 + i, jit=.05) for i, (x, y, r) in enumerate(buds_[1:])]
npts = resample(org._offset(4.9, 0), 7.4)
add("cell_organoid", "Organoid", "3D culture mini organ enteroid crypt lumen budding",
    body(org, depth=5, runs=3) + "".join(cpath(l_.d, F2, O, 1.4) + cpath(l_.d, O, fill_opacity=.14) + cpath(l_.inset(.8, 3.5 if i else 5, dirn=LT), F2) for i, l_ in enumerate(lums))
    + grp("".join(dot(x, y, 2.5) for x, y in npts), fill=A, stroke=O, stroke_width=.8, stroke_opacity=.7)
    + stroke("".join("M%sL%s" % (nums(a), nums(b_)) for a, b_ in zip(org._offset(1.5, 0)[4::9], org._offset(7.6, 0, k=.6)[4::9])), O, .9, stroke_opacity=.28), fill=PINK, fill2=CREAM)


# =============================================================== gametes, embryo, gonad
head = Sh([(46, 28), (42, 20), (33, 14.5), (22, 13), (11, 17), (5, 28), (11, 39), (22, 43), (33, 41.5), (42, 36)])
acro = Sh([(24, 13), (11, 17), (5, 28), (11, 39), (24, 43), (20.5, 35.5), (19.5, 28), (20.5, 20.5)])
tail = Sh(poly=ribbon([(62, 28), (74, 21), (88, 28), (102, 35), (116, 28), (130, 21), (144, 28), (155, 33)], [3.8, 3.4, 3, 2.6, 2.2, 1.8, 1.4, 1]))
mid = Sh(rr_k(43, 23.5, 21, 9, 4, seed=3, bulge=.4, jit=.2))
add("cell_sperm", "Sperm", "spermatozoon gamete male fertilization flagellum",
    cpath(tail.d, O, O, 1.2) + body(mid, fill=D, sw=1.8, depth=2.5, base=1, mid=False, wash=0, glw=1.2) + stroke("M48,24.5 v7 M52,24.5 v7 M56,24.5 v7 M60,24.5 v7", O, .9, stroke_opacity=.4)
    + body(head, depth=4.5, gl=False) + cpath(acro.d, A, O, 1.5) + cpath(acro.d, O, fill_opacity=.18) + cpath(acro.inset(.8, 2.5), A)
    + stroke("M9.5,23 Q11.5,18 17,15.5", F2, 1.5, stroke_opacity=.7) + stroke("M27,17.5 Q33,17 38,21", F2, 1.4, stroke_opacity=.6), vb=(160, 56), fill=LBLUE, detail=CORAL)


def zona(r=43, seed=1):
    z = rb(50, 50, r, seed=seed, jit=.015); sp = rb(50, 50, r - 7, seed=seed + 1, jit=.02)
    return body(z, fill=D, depth=5, wash=.25) + cpath(sp.d, F2, O, 1.3, fill_opacity=.7) + cpath(sp.d, O, fill_opacity=.08)


oo = rb(49, 51, 33, seed=151, jit=.02)
add("cell_oocyte", "Oocyte", "egg ovum gamete female zona pellucida germinal vesicle",
    zona(seed=2) + body(oo, sw=2, depth=7) + specks([pol(49, 51, 29, a) for a in range(0, 360, 20)], 1, .3) + mito(66, 66, 7, 3.2, -30, fill=A, op=.4) + mito(30, 62, 7, 3.2, 40, fill=A, op=.4)
    + nuc(43, 47, 12.5, seed=152) + minicell(78.5, 25, 4.6, sw=1.5, depth=2, wash=0), fill=YELLOW, detail="#BFE3D6")
zy = rb(49, 51, 33, seed=153, jit=.02)
add("cell_zygote", "Zygote", "fertilised egg one-cell embryo pronuclei fertilization conception",
    zona(seed=3) + body(zy, sw=2, depth=7) + nuc(40, 50, 9.5, seed=154, nl=2, chrom=0) + nuc(60, 53, 8.5, seed=155, nl=2, chrom=0, fill=D)
    + minicell(77.5, 24.5, 4.2, sw=1.5, depth=2, wash=0) + minicell(71.5, 19, 3.2, sw=1.4, depth=1.6, wash=0), fill=YELLOW, detail="#BFE3D6")
c1 = rb(34.5, 50, 17.5, 19, seed=156, jit=.03); c2 = rb(65.5, 50, 17.5, 19, seed=157, jit=.03)
add("cell_embryo_2cell", "Two-cell embryo", "zygote cleavage blastomere early embryo development",
    zona(seed=4) + body(c1, sw=2, depth=5) + body(c2, sw=2, depth=5) + nuc(34, 50, 7, seed=158, sw=1.4) + nuc(65, 50, 7, seed=159, sw=1.4)
    + minicell(50, 22, 3, sw=1.3, depth=1.6, wash=0), fill=YELLOW, detail="#BFE3D6")
mor = [(50, 30, 12), (33, 40, 12), (67, 41, 12), (29, 59, 11.5), (71, 60, 11.5), (50, 72, 12), (40, 53, 12.5), (60, 54, 12.5), (50, 44, 11)]
add("cell_morula", "Morula", "embryo cleavage compaction blastomeres 16-cell early development",
    zona(seed=5) + "".join(minicell(x, y, r, depth=3.5) + nuc(x - .5, y, r * .42, seed=170 + i, sw=1.2, chrom=0, gl=False) for i, (x, y, r) in enumerate(mor)),
    fill=YELLOW, detail="#BFE3D6")
te = rb(50, 50, 35, seed=181, jit=.015); cav = rb(50, 50, 28.5, seed=182, jit=.03)
icm = [(33, 62, 6.6), (44, 68, 6.4), (32, 50, 6.2), (45, 57, 6.8), (55, 65, 6.2), (38, 41, 5.4)]
add("cell_blastocyst", "Blastocyst", "embryo inner cell mass trophoblast trophectoderm ICM blastocoel",
    zona(seed=6) + cpath(te.d, F, O, 1.8) + cpath(te.under(.3), O, fill_opacity=.18) + cpath(te.inset(1, 4), F)
    + cpath(cav.d, F2, O, 1.4, fill_opacity=.85) + stroke("".join("M%sL%s" % (nums(pol(50, 50, 29, a)), nums(pol(50, 50, 34.4, a))) for a in range(5, 360, 26)), O, 1.1, stroke_opacity=.6)
    + grp("".join(el("ellipse", rx=3.6, ry=1.6, transform="translate(%s) rotate(%s)" % (P(*pol(50, 50, 31.8, a)), a + 90)) for a in range(18, 360, 26)), fill=O, fill_opacity=.45)
    + "".join(minicell(x, y, r, fill=A, sw=1.4, depth=2.4, wash=0) for x, y, r in icm), fill=YELLOW, detail="#BFE3D6")
syn_ = Sh([(8, 20), (30, 14), (60, 12), (90, 14), (112, 20), (113, 34), (108, 41), (90, 39), (60, 40), (30, 39), (12, 41), (7, 34)])
add("cell_trophoblast", "Trophoblast", "placenta syncytiotrophoblast cytotrophoblast villus implantation hCG",
    hairs(syn_, .93, .26, 22, 5, 1.4, 0, seed=3) + "".join(body(Sh(rr_k(x, 42, 30, 36, 9, seed=190 + i, bulge=1)), sw=2.1, depth=4, mid=False, wash=.2, glw=1.6, fill=D) + nuc(x + 15, 60, 9, seed=195 + i, sw=1.4)
                                                           for i, x in enumerate((14, 45, 76)))
    + body(syn_, depth=4.5) + "".join(nuc(x, 27, 7.5, 5.6, seed=198 + i, sw=1.3, chrom=2) for i, x in enumerate((24, 46, 70, 94))) + ves([(35, 33), (58, 21), (82, 33)], 1.4),
    vb=(120, 86), fill="#F2B6C6", detail="#F6D7B0")
pgc = Sh(poly=radial(50, 52, 33, seed=201, jit=.04, bumps=[(-40, .34, 26, .8), (200, .1, 30)]))
add("cell_pgc", "Primordial germ cell", "PGC germline precursor migration germ plasm gonad specification",
    body(pgc) + gran([(72, 34, 2.2), (78, 40, 1.8), (68, 28, 1.6), (30, 70, 2), (64, 72, 1.8), (28, 40, 1.6)], fill=D, shine=False) + ves([(74, 62), (36, 76)], 1.6)
    + nuc(47, 53, 19, seed=202, chrom=2, nlpos=[(49, 55)]), fill="#F6E0B0", detail=CORAL, accent="#8FA0E0")
bl = Sh(slab(6, 82, 88, 9, 3.5), t=.7)
sg = Sh([(14, 78), (14, 60), (24, 44), (40, 36), (60, 36), (76, 44), (86, 60), (86, 78), (72, 83), (50, 84), (28, 83)])
add("cell_spermatogonium", "Spermatogonium", "spermatogonial stem cell SSC testis germ cell basement membrane spermatogenesis",
    body(bl, fill=D, sw=2, depth=2, base=1.2, mid=False, wash=0, gl=False) + body(sg, depth=5.5) + mito(26, 70, 7, 3.2, 20, fill=A, op=.4) + mito(74, 70, 7, 3.2, -20, fill=A, op=.4)
    + nuc(50, 60, 17, 15, seed=203, chrom=5, nl=2), vb=(100, 96), fill="#D7E6F4", detail=TEAL)
ser = Sh([(10, 122), (12, 104), (24, 92), (30, 78), (24, 68), (22, 56), (30, 46), (30, 32), (36, 18), (46, 8), (56, 10), (62, 20), (60, 34), (68, 44), (72, 56), (66, 66), (62, 78), (68, 92), (80, 104), (82, 122), (46, 125)])
germ = lambda x, y, r, sd: minicell(x, y, r, fill=D) + nuc(x, y, r * .55, seed=sd + 1, sw=1.2, chrom=0, gl=False, nl=0)
add("cell_sertoli", "Sertoli cell", "testis seminiferous tubule nurse cell blood-testis barrier spermatogenesis support",
    body(Sh(slab(5, 122, 82, 8, 3.5), t=.7), fill=F2, sw=2, depth=2, base=1.2, mid=False, wash=0, gl=False) + body(ser, depth=5)
    + germ(16, 58, 9.5, 211) + germ(77, 78, 9, 213) + germ(20, 32, 8, 215) + germ(74, 30, 7.5, 217)
    + fibres(["M46,96 V30", "M40,96 Q38,60 44,26", "M52,96 Q54,60 50,26"], O, 1, .2) + nuc(46, 106, 15, 10, seed=219, chrom=1, nlpos=[(46, 106)]),
    vb=(92, 134), fill="#F3D3B4", detail="#BFD9F0", fill2=CREAM)
gc = Sh(poly=radial(50, 54, 35, ry=33, seed=221, jit=.03, waves=[(5, .04, 40)]))
add("cell_granulosa", "Granulosa cell", "ovary follicle cumulus steroidogenic estradiol FSH oocyte support",
    hairs(gc, .68, .2, 6, 11, 1.5, 3, seed=2) + body(gc) + gran([(70, 44, 3.6), (72, 62, 3), (62, 74, 3.4), (34, 72, 2.8), (28, 46, 2.4), (56, 30, 2.2)], fill=D, ring=.45)
    + er(46, 54, 17.5, 130, 250, layers=2) + mito(44, 78, 7.5, 3.4, 10, fill=A, op=.4) + nuc(47, 54, 14, seed=222), fill="#F2C7D2", detail=YELLOW)

# =============================================================== nervous system and senses
ST = []          # trunk stubs collected by tree(..., stub=ST); arbor() uses and empties it


def arbor(trees, widths=(4.6, 3.2, 2.2), extra=(), soma=None, fill=F, sw=2.1):
    """Processes (tree(...) results merged by level) plus an optional soma, as one silhouette."""
    lv = ["".join(t[i] for t in trees if i < len(t)) for i in range(max(len(t) for t in trees))]
    parts = [(d, widths[min(i, len(widths) - 1)]) for i, d in enumerate(lv) if d] + list(extra)
    if ST: parts.insert(0, ("".join(ST), widths[0] * 1.5)); del ST[:]
    return compound(parts + ([soma] if soma is not None else []), fill=fill, sw=sw)


def boutons(pts, r=3.2, fill=F): return grp("".join(dot(x, y, r) for x, y in pts), fill=fill, stroke=O, stroke_width=1.8)


soma = Sh([(48, 31), (61, 40), (65, 52), (58, 65), (45, 69), (33, 60), (31, 46), (37, 35)])
trs = [tree(40, 40, -138, 20, 3, seed=1, stub=ST), tree(36, 54, 172, 20, 3, seed=2, stub=ST), tree(42, 62, 118, 21, 3, seed=3, stub=ST), tree(52, 36, -78, 20, 3, seed=4, stub=ST)]
axon = "M60,52 C82,50 100,60 134,58"
term = "M134,58 l14-12 M134,58 l17 2 M134,58 l13 15"
o1, f1 = arbor(trs, extra=[(axon, 4.2), (term, 2.6)], soma=soma)
add("cell_neuron", "Neuron", "nerve cell axon dendrite soma brain neural",
    o1 + f1 + shade(soma, F, base=0, depth=5, wash=.2) + boutons([(149, 45), (152, 60.5), (148, 72)]) + nuc(48, 50, 9, seed=5, sw=1.5), vb=(160, 100), fill="#F2CC8F")
soma = Sh([(34, 28), (46, 35), (50, 46), (44, 58), (33, 62), (22, 55), (19, 43), (24, 32)])
trs = [tree(26, 36, -140, 15, 2, seed=11, stub=ST), tree(22, 46, 178, 14, 2, seed=12, stub=ST), tree(28, 56, 120, 15, 2, seed=13, stub=ST), tree(38, 32, -75, 15, 2, seed=14, stub=ST), tree(42, 58, 70, 13, 2, seed=15, stub=ST)]
o1, f1 = arbor(trs, widths=(3.8, 2.4), extra=[("M46,45 H162", 3.6), ("M162,45 l10-12 M162,45 l12 3 M162,45 l9 15", 2.4)], soma=soma)
my = ""
for i in range(4):
    sg_ = Sh(rr_k(59 + 24 * i, 36, 20, 18, 8.5, seed=20 + i, bulge=.6, jit=.3))
    my += body(sg_, fill=D, sw=1.9, depth=3, base=1.2, mid=False, wash=.25, glw=1.5)
add("cell_neuron_myelinated", "Myelinated neuron", "myelin sheath axon node of Ranvier nerve schwann",
    o1 + f1 + shade(soma, F, base=0, depth=4.5, wash=.2) + nuc(35, 45, 8.5, seed=16, sw=1.5) + my + boutons([(172.5, 32.5), (174.5, 48.5), (171.5, 60.5)], 3),
    vb=(182, 90), fill="#F2CC8F", detail=SKY)
soma = Sh([(50, 78), (60, 92), (66, 106), (60, 112), (50, 114), (40, 112), (34, 106), (40, 92)])
trs = [tree(50, 84, -90, 44, 1, seed=31, curl=2, stub=ST), tree(50, 42, -112, 15, 2, seed=32, stub=ST), tree(50, 42, -66, 15, 2, seed=33, stub=ST), tree(50, 62, -150, 13, 2, seed=34, stub=ST), tree(50, 54, -28, 13, 2, seed=35, stub=ST),
       tree(38, 106, 158, 20, 2, seed=36, stub=ST), tree(62, 106, 22, 20, 2, seed=37, stub=ST)]
o1, f1 = arbor(trs, widths=(4.2, 2.6), extra=[("M50,112 C49,124 52,132 50,144", 3)], soma=soma)
spines = hairs(Sh(poly=ribbon([(50, 80), (50, 44)], [5, 5])), .06, .88, 16, 2.6, 1, 0, op=.8)
add("cell_neuron_pyramidal", "Pyramidal neuron", "cortex hippocampus excitatory glutamatergic apical dendrite principal cell",
    spines + o1 + f1 + shade(soma, F, base=0, depth=4.5, wash=.2) + nuc(50, 100, 8.5, seed=38, sw=1.5), vb=(100, 150), fill="#F2CC8F")
soma = Sh([(60, 104), (71, 110), (75, 122), (68, 132), (60, 134), (52, 132), (45, 122), (49, 110)])
trs = [tree(60, 108, -90, 22, 1, seed=41, curl=1, stub=ST), tree(60, 88, -126, 26, 4, seed=42, spread=27, shrink=.74, stub=ST), tree(60, 88, -90, 24, 4, seed=43, spread=27, shrink=.74, stub=ST), tree(60, 88, -54, 26, 4, seed=44, spread=27, shrink=.74, stub=ST)]
o1, f1 = arbor(trs, widths=(5, 3.6, 2.6, 1.9), extra=[("M60,132 C58,140 62,146 60,154", 2.8)], soma=soma)
add("cell_neuron_purkinje", "Purkinje neuron", "cerebellum Purkinje cell dendritic arbor GABAergic cerebellar cortex",
    o1 + f1 + shade(soma, F, base=0, depth=4.5, wash=.2) + nuc(60, 121, 8.5, seed=45, sw=1.5), vb=(120, 160), fill="#F2C2A0")
soma = rb(50, 52, 13, 12, seed=51, jit=.06)
trs = [tree(*pol(50, 52, 8, a), a, 16, 2, seed=52 + i, spread=34, stub=ST) for i, a in enumerate((-150, -95, -30, 30, 150))]
bask = ["M52,62 C56,74 48,80 54,90", "M54,90 C44,92 40,86 44,80 C48,74 60,76 62,84 C64,92 56,96 50,94", "M54,90 C64,94 70,88 68,82"]
o1, f1 = arbor(trs, widths=(3.6, 2.2), extra=[(bask[0], 2.6), (bask[1] + bask[2], 1.8)], soma=soma)
add("cell_interneuron", "Interneuron", "inhibitory GABAergic basket cell local circuit parvalbumin somatostatin",
    o1 + f1 + shade(soma, F, base=0, depth=4, wash=.2) + nuc(50, 52, 7.5, seed=58, sw=1.5), fill="#D9C8F0", accent="#7C6BB5")
soma = Sh(poly=radial(34, 44, 15, seed=61, jit=.06, bumps=[(a, .35, 18) for a in (-150, -85, -20, 100, 170)]))
trs = [tree(*pol(34, 44, 13, a), a, 13, 2, seed=62 + i, spread=30, stub=ST) for i, a in enumerate((-150, -85, 100, 170))] + [tree(*pol(34, 44, 13, -20), -20, 10, 1, seed=67, stub=ST)]
musc = Sh(slab(118, 62, 56, 26, 4), t=.7)
o1, f1 = arbor(trs, widths=(4, 2.6), extra=[("M46,48 C70,52 96,40 118,48 S140,58 146,64", 3.8), ("M146,64 l-14 3 M146,64 l-2 5 M146,64 l12 3", 2.6)], soma=soma)
add("cell_neuron_motor", "Motor neuron", "motoneuron neuromuscular junction NMJ spinal cord acetylcholine end plate ALS",
    body(musc, fill=D, depth=4, wash=.15, gl=False) + stroke("".join("M%sv18" % nums([x, 66]) for x in range(124, 172, 6)), O, 1.2, stroke_opacity=.35)
    + o1 + f1 + shade(soma, F, base=0, depth=4.5, wash=.2) + boutons([(131, 67.5), (144, 70), (158.5, 67.5)], 3) + nuc(34, 44, 8.5, seed=68, sw=1.5),
    vb=(180, 96), fill="#F2CC8F", detail="#F2A99B")
soma = rb(80, 26, 17, 15, seed=71, jit=.04)
o1, f1 = compound([("M80,38 C80,48 78,52 80,60", 4.2), ("M80,60 C60,62 40,56 16,62 M80,60 C100,62 124,56 150,62", 3.6), ("M16,62 l-8-9 M16,62 l-10 2 M16,62 l-7 10", 2.4), soma], sw=2.1)
add("cell_neuron_sensory", "Sensory neuron", "pseudounipolar dorsal root ganglion DRG nociceptor afferent somatosensory",
    o1 + f1 + shade(soma, F, base=0, depth=5, wash=.2) + boutons([(151, 62)], 3.4) + stroke("M24,61 h6 M36,60 h6 M118,60 h6 M130,61 h6", O, 1, stroke_opacity=.3)
    + nuc(80, 26, 9.5, seed=72, sw=1.5), vb=(160, 84), fill="#F2CC8F")
soma = rb(50, 66, 14, 13, seed=75, jit=.05)
trs = [tree(44, 58, -128, 17, 3, seed=76, spread=40, shrink=.8, stub=ST), tree(50, 54, -90, 15, 3, seed=77, spread=42, shrink=.8, stub=ST), tree(56, 58, -52, 17, 3, seed=78, spread=40, shrink=.8, stub=ST)]
o1, f1 = arbor(trs, widths=(4, 2.8, 2), extra=[("M60,72 C80,84 104,82 134,84", 3.4)], soma=soma)
add("cell_retinal_ganglion", "Retinal ganglion cell", "RGC retina optic nerve glaucoma axon vision output neuron",
    dash("M8,18 H100", D, 1.6, .8, "2 4") + o1 + f1 + shade(soma, F, base=0, depth=4.5, wash=.2) + arrowhead(139, 84, 0, 4, O) + nuc(50, 66, 8, seed=79, sw=1.5),
    vb=(146, 96), fill="#F2CC8F", detail=SKY)


def photoreceptor(cone):
    os_ = Sh([(22, 8), (30, 6), (38, 8), (39, 30), (38, 50), (30, 52), (22, 50), (21, 30)]) if not cone else Sh([(27, 14), (30, 12), (33, 14), (37, 30), (41, 48), (30, 51), (19, 48), (23, 30)])
    w = 13 if cone else 9
    is_ = Sh(rr_k(30 - w, 55, 2 * w, 30, 7, seed=3, bulge=1.2))
    cb = rb(30, 104, 12.5, 13, seed=4, jit=.03)
    discs = "".join("M%sH%s" % (nums([30 - hw, y]), n(30 + hw)) for y, hw in [(y, (6.5 if not cone else 2 + (y - 14) * .22)) for y in range(13 if not cone else 18, 49, 4)])
    term = (path("M22,146 Q30,134 38,146 Q30,150 22,146Z", sw=2) if not cone else path("M16,147 Q18,136 30,135 Q42,136 44,147 Q30,150 16,147Z", sw=2))
    return (tube("M30,114 V138", 3, sw=1.8) + term + stroke("M30,50 V57", O, 4.4) + stroke("M30,50 V57", F, 1.6)
            + body(os_, fill=D, sw=2, depth=3.5, mid=False, wash=.2, glw=1.5) + stroke(discs, O, 1, stroke_opacity=.4)
            + body(is_, sw=2.1, depth=4, mid=False) + "".join(mito(x, y, 8, 3.2, 90, fill=F2, op=.6) for x, y in ([(25, 66), (35, 66), (30, 76)] if not cone else [(22, 66), (30, 64), (38, 66), (26, 77), (34, 77)]))
            + body(cb, sw=2.1, depth=4, mid=False) + nuc(30, 104, 8.5, 9, seed=5, sw=1.4))


add("cell_photoreceptor_rod", "Rod photoreceptor", "retina rod rhodopsin outer segment discs scotopic vision phototransduction",
    photoreceptor(False), vb=(60, 154), fill="#D9D0EE", detail="#B79AD6")
add("cell_photoreceptor_cone", "Cone photoreceptor", "retina cone opsin colour vision outer segment photopic fovea",
    photoreceptor(True), vb=(60, 154), fill="#F6D9B0", detail="#E59A7F")
hc = Sh([(26, 38), (40, 35), (54, 38), (58, 52), (62, 70), (64, 88), (58, 104), (40, 110), (22, 104), (16, 88), (18, 70), (22, 52)])
stc = "".join("M%sV%s" % (nums([x, 38]), n(38 - h)) for x, h in [(27, 9), (31.5, 13), (36, 17), (40.5, 21), (45, 25)])
add("cell_hair_cell", "Cochlear hair cell", "inner ear stereocilia hair bundle mechanotransduction hearing vestibular kinocilium",
    stroke("M51,38 C52,26 50,16 53,6", O, 1.6) + circ(53, 6, 1.6, fill=O, stroke=None) + stroke(stc, O, 4.4) + stroke(stc, D, 2.4)
    + stroke("M27,30 l4.5-4 M31.5,26 l4.5-4 M36,22 l4.5-4 M40.5,18 l4.5-4", O, .8, stroke_opacity=.7)
    + path("M22,116 Q28,104 40,108 Q52,104 58,116 Q40,124 22,116Z", fill=A, sw=1.8, fill_opacity=.55)
    + body(hc, depth=5) + rect(24, 40.5, 32, 3, rx=1.5, fill=O, stroke=None, fill_opacity=.3) + ves([(34, 100), (46, 100), (40, 96), (30, 94), (50, 94)], 1.4)
    + stroke("M40,100 v5", O, 2.2, stroke_opacity=.6) + nuc(40, 74, 11, 12, seed=81), vb=(80, 126), fill="#CFE6E8", detail=GOLD, accent="#7B8CDE")
ax_ = Sh(slab(5, 44, 150, 12, 5), t=.7)
sw_ = Sh([(28, 50), (30, 36), (44, 30), (62, 27), (80, 20), (98, 27), (116, 30), (130, 36), (132, 50), (130, 64), (116, 70), (80, 72), (44, 70), (30, 64)])
add("cell_schwann", "Schwann cell", "peripheral nerve myelin glia PNS axon ensheathing neurolemma internode",
    body(ax_, fill=D, sw=2, depth=3, base=1.2, mid=False, wash=.2, glw=1.4) + body(sw_, depth=5)
    + grp("".join(el("path", d="M%sQ%s %s" % (nums([36 + 2 * i, 40 + 2.2 * i]), nums([80, 32 + 3.4 * i]), nums([124 - 2 * i, 40 + 2.2 * i]))) for i in range(3))
          + "".join(el("path", d="M%sQ%s %s" % (nums([36 + 2 * i, 60 - 2.2 * i]), nums([80, 69 - 2.6 * i]), nums([124 - 2 * i, 60 - 2.2 * i]))) for i in range(3)), fill=N, stroke=O, stroke_width=1, stroke_opacity=.3, stroke_linecap="round")
    + stroke("M36,50 H124", D, 5, stroke_opacity=.55) + nuc(80, 27.5, 11, 5.6, seed=83, sw=1.4), vb=(160, 84), fill=SKY, detail="#F2CC8F", accent="#7B8CDE")
soma = rb(50, 50, 10.5, seed=85, jit=.08)
trs = [tree(*pol(50, 50, 6, a), a, 19 + (i % 3) * 2, 3, seed=86 + i, spread=27, shrink=.62, stub=ST) for i, a in enumerate((-90, -38, 14, 66, 118, 170, 222))]
o1, f1 = arbor(trs, widths=(4.4, 3, 2), soma=soma)
add("cell_astrocyte", "Astrocyte", "glia glial star brain GFAP",
    o1 + f1 + shade(soma, F, base=0, depth=3.5, wash=.2, gl=False) + nuc(50, 50, 6.5, seed=94, sw=1.4, chrom=0), fill="#F2B880")
soma = rb(50, 50, 11, 8.5, seed=95, jit=.06, rot=20)
trs = [tree(*pol(50, 50, 5, a), a, 19, 3, seed=96 + i, spread=44, shrink=.7, curl=4, stub=ST) for i, a in enumerate((-128, -62, 0, 62, 118, 178))]
o1, f1 = arbor(trs, widths=(3.4, 2.5, 1.8), soma=soma, sw=1.9)
add("cell_microglia", "Microglia", "glia ramified brain macrophage immune CNS",
    o1 + f1 + shade(soma, F, base=0, depth=3, wash=.2, gl=False) + nuc(50, 50, 7, 5, rot=20, seed=101, sw=1.3, chrom=0, nl=0), fill="#A9D3C0")
soma = rb(60, 50, 13, seed=103, jit=.05)
shs = [(12, 8, 42, 16), (66, 8, 42, 16), (12, 76, 42, 16), (66, 76, 42, 16)]
o1, f1 = compound([("M60,50 Q40,40 33,24 M60,50 Q80,40 87,24 M60,50 Q40,60 33,76 M60,50 Q80,60 87,76", 4), soma], sw=2.1)
add("cell_oligodendrocyte", "Oligodendrocyte", "glia myelin sheath CNS white matter",
    stroke("M6,16 H114 M6,84 H114", O, 6) + stroke("M6,16 H114 M6,84 H114", F2, 2.2) + o1 + f1 + shade(soma, F, base=0, depth=4, wash=.2) + nuc(60, 50, 8, seed=104, sw=1.5)
    + "".join(body(Sh(rr_k(x, y, w, h, 7.5, seed=105 + i, bulge=.6, jit=.3)), fill=D, sw=2, depth=3, base=1.2, mid=False, wash=.25, glw=1.5) for i, (x, y, w, h) in enumerate(shs)),
    vb=(120, 100), fill="#F2B880", detail=SKY)

import more_cells
more_cells.build(globals())

L.save()
