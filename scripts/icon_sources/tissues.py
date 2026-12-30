"""Tissues and multicellular scenes: cross-sections, niches and microenvironments
(writes backend/analysis_ui/icons/tissues.json; needs cairosvg, Pillow, numpy).

Slots: fill = the main tissue, accent = nuclei or the cells the scene is about,
detail = a second cell type or structure, fill2 = a third one (or highlights)."""
import math, random

from kit import *
from cell_art import cpath

L = lib.Lib("Tissues & multicellular scenes", 12, "tissues.json")
add = fitter(L, fill="#F6CDBE", accent="#7B8CDE", detail="#E9B44C", fill2="#FFFFFF")
TUM = "#E7A6B4"; BLOOD = "#D1495B"; STROMA = "#E9C98F"; MINT = "#A9D3C0"


def fc(sh, col=F, sw=2.0, depth=3.5):
    """A flat cell with a soft shadow crescent (no highlight colour needed)."""
    if not isinstance(sh, Sh): sh = Sh(sh)
    return (cpath(sh.d, col, O, sw) + cpath(sh.under(), O, fill_opacity=.16) + cpath(sh.inset(1, depth, prec=1), col))


def dot_(x, y, r, col=A, sw=1.3):
    """A small nucleus."""
    return circ(x, y, r, fill=col, sw=sw) + circ(x + r * .2, y + r * .2, r * .45, fill=O, stroke=None, fill_opacity=.22)


def rc(cx, cy, r, col=F, nr=.5, seed=1, jit=.07, ry=None, nc=A, sw=1.9, rot=0):
    """A small cell with a nucleus."""
    s = fc(rnd_sh(cx, cy, r, ry, seed, jit, rot=rot), col, sw, min(4, r * .25))
    return s + (dot_(cx - r * .05, cy, r * nr, nc) if nr else "")


def lymph_(x, y, r=7, col=A, seed=1):
    """A lymphocyte: mostly nucleus."""
    return circ(x, y, r, fill=col, sw=1.8) + circ(x, y, r * .66, fill=O, stroke=None, fill_opacity=.32) + circ(x - r * .35, y - r * .35, r * .18, fill=col, stroke=None)


def star_cell(cx, cy, r, col=D, seed=1, arms=(-150, -40, 30, 140), nr=.5, long=1.0):
    sh = Sh(poly=radial(cx, cy, r, bumps=[(a, long, 24, 1.5) for a in arms], seed=seed, jit=.06))
    return fc(sh, col, 1.8, 2.5) + dot_(cx, cy, r * nr)


def spindle_cell(x, y, l, w, ang, col=D, nuc_=True):
    pts = tf([(-l / 2, 0), (-l / 6, -w / 2), (l / 6, -w / 2), (l / 2, 0), (l / 6, w / 2), (-l / 6, w / 2)], ang, 0, 0, 1, dx=x, dy=y)
    s = fc(Sh(pts, t=.8), col, 1.7, 2)
    return s + (g(ell(0, 0, l * .11, w * .24, fill=A, sw=1.1), "translate(%s %s) rotate(%s)" % (n(x), n(y), n(ang))) if nuc_ else "")


def tf(pts, ang=0, cx=0, cy=0, sx=1, sy=None, dx=0, dy=0):
    from cell_art import tf as t
    return t(pts, ang, cx, cy, sx, sy, dx, dy)


def rbc(x, y, rx=7, ry=5, rot=0, col=A):
    return g(ell(0, 0, rx, ry, fill=col, sw=1.6) + ell(0, 0, rx * .45, ry * .4, fill=O, stroke=None, fill_opacity=.2), "translate(%s %s) rotate(%s)" % (n(x), n(y), n(rot)))


def vessel(d, w, wall=D, lumen=BLOOD):
    """A blood vessel seen from the side: wall colour with a lighter lumen."""
    return stroke(d, O, w + 4) + stroke(d, wall, w) + stroke(d, O, w * .45, stroke_opacity=.18)


def collagen(y, x0, x1, col=D, amp=3, w=2.6, phase=0):
    pts = [(x0 + (x1 - x0) * i / 8, y + amp * math.sin(i * 1.3 + phase)) for i in range(9)]
    return curve(pts, col, w)


def frame(x, y, w, h, fill=F, op=.45, rx=12):
    """The background field of a tissue patch."""
    return rect(x, y, w, h, rx=rx, fill=fill, sw=2.2, fill_opacity=op)


# ------------------------------------------------------------------ tumour
def tme(kind):
    s = ""
    rnd = random.Random({"full": 1, "hot": 2, "cold": 3}[kind])
    nest = [(70, 56, 17), (96, 46, 16), (92, 74, 17), (64, 82, 14), (118, 64, 15), (80, 34, 11)]
    for i, y in enumerate((14, 24, 106)):
        s += collagen(y, 8, 152, D, 4, 2.4, i)
    s += "".join(rc(x, y, r, F, nr=.52, seed=i + 3, jit=.11) for i, (x, y, r) in enumerate(nest))
    if kind == "full":
        s += vessel("M4,98 C30,88 30,62 14,44 C4,32 14,16 30,10", 13, F2) + rbc(23, 82, 4.4, 3.4, -50, F2 if False else D)
        s += spindle_cell(126, 30, 46, 14, 28, D) + spindle_cell(38, 106, 44, 13, -8, D) + spindle_cell(144, 90, 40, 13, -62, D)
        s += star_cell(42, 44, 10, F2, 5, (-160, -60, 20, 110)) + star_cell(132, 100, 8, F2, 6, (-30, 80, 190))
        s += "".join(lymph_(x, y, r) for x, y, r in [(34, 68, 7), (52, 22, 6.5), (114, 92, 7), (145, 48, 6.5), (106, 22, 6), (44, 84, 6)])
    elif kind == "hot":
        s += "".join(lymph_(x, y, 6.4, seed=i) for i, (x, y) in enumerate([(52, 46), (82, 58), (108, 56), (78, 74), (104, 34), (56, 68), (80, 96), (130, 82), (110, 80), (68, 30), (136, 46), (40, 90), (30, 36), (124, 98)]))
    else:
        ringpts = [(30, 54), (34, 36), (46, 22), (64, 16), (86, 16), (108, 22), (126, 36), (142, 52), (146, 72), (136, 90), (116, 100), (92, 102), (66, 104), (42, 94), (30, 76)]
        s = s + "".join(collagen(y, 24, 150, D, 2, 2.2, y) for y in (28, 96))
        s += "".join(spindle_cell(x, y, 26, 8, a, D, False) for x, y, a in [(46, 34, -45), (124, 28, 40), (134, 80, -55), (50, 96, 25)])
        s += "".join(lymph_(x - 14 if x < 60 else x + 10 if x > 120 else x, y - 9 if y < 30 else y + 9 if y > 88 else y, 6) for x, y in ringpts)
    return s


add("tissue_tumor_microenvironment", "Tumour microenvironment (tissue scene)", "TME stroma cancer fibroblasts immune cells vessel extracellular matrix", tme("full"), fill=TUM, accent="#7B8CDE", detail=STROMA, fill2=MINT)
add("tissue_tumor_inflamed", "Inflamed (hot) tumour", "immune infiltrated tumour TILs checkpoint response", tme("hot"), fill=TUM, accent="#4F7FD1", detail=STROMA)
add("tissue_tumor_excluded", "Immune-excluded (cold) tumour", "cold tumour desert stroma barrier checkpoint resistance", tme("cold"), fill=TUM, accent="#4F7FD1", detail=STROMA)

s = vessel("M4,92 C40,70 66,104 96,88 S140,72 156,84", 17, D)
s += "".join(rbc(x, y, 5.5, 4, a, A) for x, y, a in [(24, 83, -28), (62, 90, 20), (118, 82, -15), (142, 79, 25)])
s += "".join(line(x, y - 14, x + 3, y - 1, O, 2.2, stroke_dasharray="3 3") for x, y in [(50, 80), (90, 86), (128, 72)])
s += "".join(rc(x, y, r, F, seed=i + 40, jit=.12, nc=F2) for i, (x, y, r) in enumerate([(52, 36, 17), (82, 26, 16), (108, 38, 17), (74, 52, 14), (38, 56, 13), (130, 56, 13)]))
s += circ(104, 74, 3, fill=A, sw=1.3) + circ(94, 66, 2.4, fill=A, sw=1.2) + circ(58, 70, 2.6, fill=A, sw=1.2)
add("tissue_tumor_vasculature", "Tumour with leaky vessels", "angiogenesis permeability EPR effect cancer blood supply", s, fill=TUM, accent=BLOOD, detail="#F2B8A2", fill2="#8C6BB1")

# adenoma-carcinoma progression along one epithelium
s = ""
for i in range(5): s += fc(Sh(rr_k(6 + 14 * i, 46, 13, 26, 4, seed=i, bulge=.4)), F, 1.6, 2) + dot_(12.5 + 14 * i, 64, 3.8)
s += "".join(rc(x, y, 8.4, F, nr=.55, seed=50 + i, nc=A) for i, (x, y) in enumerate([(84, 66), (99, 66), (114, 66), (90, 53), (106, 51), (98, 40), (84, 45)]))
s += "".join(rc(x, y, r, D, nr=.56, seed=60 + i, jit=.15) for i, (x, y, r) in enumerate([(132, 62, 11), (150, 56, 12), (142, 40, 10), (160, 70, 11), (150, 88, 10), (168, 96, 8), (130, 82, 7)]))
s += stroke("M4,76 H126", O, 5.4) + stroke("M4,76 H126", F2, 2.6) + stroke("M160,80 H190 M126,76 l6,3", O, 5.4) + stroke("M160,80 H190 M126,76 l6,3", F2, 2.6)
s += "".join(fc(Sh(rr_k(174 + 0 * i, 52, 14, 24, 4, seed=9, bulge=.4)), F, 1.6, 2) + dot_(181, 68, 3.8) for i in range(1))
s += carrow(30, 34, 90, 4, 150, 24, O, 2.4, 7)
add("tissue_carcinoma_progression", "Carcinoma progression", "normal hyperplasia dysplasia carcinoma in situ invasion basement membrane stages", s, fill="#F6CDBE", accent="#8C6BB1", detail=TUM, fill2="#E9B44C")

# intravasation into a vessel
s = rect(6, 58, 128, 34, rx=4, fill=A, stroke=None, fill_opacity=.22)
for x0, x1 in [(6, 46), (92, 134)]:
    s += fc(Sh(rr_k(x0, 52, x1 - x0, 9, 4.5, bulge=.3)), D, 1.8, 2) + fc(Sh(rr_k(x0, 90, x1 - x0, 9, 4.5, bulge=.3)), D, 1.8, 2)
    s += dot_((x0 + x1) / 2, 56.5, 3.2) + dot_((x0 + x1) / 2, 94.5, 3.2)
s += fc(Sh(rr_k(46, 90, 46, 9, 4.5, bulge=.3)), D, 1.8, 2) + dot_(69, 94.5, 3.2)
s += rc(30, 22, 16, F, seed=71, jit=.12, nc=F2) + rc(58, 14, 13, F, seed=72, jit=.12, nc=F2) + rc(42, 36, 11, F, seed=73, jit=.14, nc=F2)
cellsh = Sh([(62, 34), (74, 30), (82, 40), (76, 52), (74, 60), (86, 70), (84, 82), (70, 84), (62, 74), (68, 60), (66, 52), (58, 44)])
s += fc(cellsh, F, 2, 3) + dot_(73, 73, 6.5, F2) + rc(118, 76, 9.5, F, seed=74, nc=F2) + rbc(22, 76, 7, 5, 10) + rbc(44, 68, 7, 5, -25) + rbc(100, 68, 6.5, 5, 30)
add("tissue_intravasation", "Intravasation", "metastasis tumour cell entering blood vessel CTC invasion", s, fill=TUM, accent=BLOOD, detail="#F2B8A2", fill2="#8C6BB1")

# ------------------------------------------------------------------ immune niches
s = circ(70, 70, 62, fill=F2, sw=2.2, fill_opacity=.35)
s += "".join(spindle_cell(*pol(70, 70, 57, a), 30, 8, a + 90, D, False) for a in range(0, 360, 40))
s += "".join(lymph_(*pol(70, 70, 46, a), 6) for a in range(10, 370, 22))
s += "".join(rc(*pol(70, 70, 30, a), 11.5, F, nr=.42, seed=80 + i, ry=8.6, rot=a + 90) for i, a in enumerate(range(0, 360, 45)))
gc = rnd_sh(70, 70, 19, seed=88, jit=.08)
s += fc(gc, F) + "".join(dot_(x, y, 3.4) for x, y in [(62, 62), (72, 58), (80, 66), (80, 77), (71, 82)]) + "".join(rbc(x, y, 3.6, 1.6, a, MINT and A) for x, y, a in [(64, 72, 30), (70, 68, -40), (73, 74, 70), (66, 78, 0)])
add("tissue_granuloma", "Granuloma", "tuberculosis mycobacterium epithelioid macrophages giant cell lymphocyte cuff chronic inflammation", s, fill="#F2CBA5", accent="#6F7FC8", detail="#C98F6A", fill2="#FBEFD9")

s = blob(72, 66, 60, 12, .06, 3, ry=54, fill=F, fill_opacity=.3, sw=2.2)
follicle = rnd_sh(62, 58, 31, seed=90)
s += fc(follicle, D, 2) + circ(64, 56, 16, fill=F2, sw=1.6)
s += "".join(lymph_(x, y, 4.6, D if False else A) for x, y in [(44, 48), (50, 34), (66, 30), (82, 40), (86, 58), (80, 76), (64, 82), (46, 74), (38, 62)])
s += "".join(lymph_(x, y, 4.6, A) for x, y in [(58, 52), (70, 50), (64, 64)])
s += "".join(lymph_(x, y, 5.4, F) for x, y in [(100, 42), (112, 56), (102, 68), (114, 76), (96, 88), (80, 100), (60, 104), (104, 30), (92, 20)])
s += star_cell(106, 94, 7.5, F2, 3, (-120, -20, 80, 170)) + vessel("M20,100 C30,88 24,70 14,60", 8, BLOOD if False else D)
add("tissue_tertiary_lymphoid", "Tertiary lymphoid structure", "TLS ectopic lymphoid aggregate B cell follicle T cell zone germinal centre", s, fill="#E7A6B4", accent="#5B6FC0", detail="#CFE3F5", fill2="#FBEFD9")

s = frame(6, 8, 140, 118, D, .3)
for i, (x, y) in enumerate([(34, 34), (72, 28), (112, 36), (30, 100), (118, 100), (74, 106)]):
    s += spindle_cell(x, y, 34, 11, [20, -10, -30, -25, 30, 5][i], D)
s += "".join(rc(x, y, 7.5, F, nr=.55, seed=95 + i) for i, (x, y) in enumerate([(52, 58), (66, 52), (80, 60), (60, 72), (76, 76), (46, 76), (90, 74)]))
s += star_cell(108, 66, 10, F2, 8, (-150, -50, 20, 140)) + rc(30, 64, 9, A, nr=.0, seed=4) + "".join(circ(x, y, 2.2, fill=F2, sw=1) for x, y in [(96, 52), (44, 46), (94, 92)])
add("tissue_bone_marrow_niche", "Haematopoietic niche", "bone marrow stem cell niche stromal CXCL12 HSC", s, fill="#F6D7B0", accent="#7B8CDE", detail="#F4B8B0", fill2=MINT)

# ------------------------------------------------------------------ barriers and organs
def villus(cx, top, base, w, seed=1):
    return fc(Sh([(cx - w / 2, base), (cx - w / 2, top + w / 2), (cx - w * .35, top + w * .12), (cx, top), (cx + w * .35, top + w * .12), (cx + w / 2, top + w / 2), (cx + w / 2, base)], t=.55), F, 2.2, 3)


s = ""
for cx in (30, 78, 126):
    s += villus(cx, 22, 100, 34)
    s += stroke("M%s V46 Q%s %s Q%s %s V100" % (P(cx - 8, 100), P(cx - 8, 30), P(cx, 30), P(cx + 8, 30), P(cx + 8, 48)), O, 1.3, stroke_opacity=.5)
    for y in (44, 56, 68, 80, 92):
        s += dot_(cx - 12.6, y, 2.8) + dot_(cx + 12.6, y + 3, 2.8)
    s += dot_(cx - 6, 29, 2.8) + dot_(cx + 7, 30, 2.8)
    s += stroke("M%s Q%s %s" % (P(cx - 15, 33), P(cx, 6), P(cx + 15, 33)), O, 4.6, stroke_dasharray="1.6 3", stroke_linecap="butt")
    s += ell(cx + 12.6, 62, 3.6, 5.6, fill=F2, sw=1.3)
    s += lymph_(cx, 66, 4.6, D) + lymph_(cx - 1, 86, 4.2, D)
s += fc(Sh(rr_k(8, 100, 140, 14, 5, bulge=.4)), D, 1.8, 2.5)
s += "".join(g(rect(-5, -2.2, 10, 4.4, rx=2.2, fill=A, sw=1.2), "translate(%s %s) rotate(%s)" % (x, y, a)) for x, y, a in [(54, 24, 30), (56, 46, -60), (102, 30, -20), (100, 56, 70), (54, 70, 10), (103, 78, -45), (152, 34, 40), (6, 40, -40), (78, 6, 15)])
add("tissue_intestinal_epithelium", "Intestinal barrier with microbiota", "gut villi mucosa lamina propria commensal bacteria goblet immune epithelium", s, fill="#F6CDBE", accent="#6FAE7B", detail="#9A8FD6", fill2="#CFE3F5")

# alveolus and capillary
s = circ(64, 64, 52, fill=F2, sw=2.2, fill_opacity=.5)
s += stroke(arc(64, 64, 52, -50, 300), O, 13) + stroke(arc(64, 64, 52, -50, 300), F, 9)
s += stroke(arc(64, 64, 66, 30, 160), O, 19) + stroke(arc(64, 64, 66, 30, 160), D, 15)
s += "".join(rbc(*pol(64, 64, 66, a), 7, 5, a + 90) for a in (45, 75, 105, 135))
s += "".join(g(ell(0, 0, 7, 4.2, fill=A, sw=1.3), "translate(%s %s) rotate(%s)" % (n(pol(64, 64, 52, a)[0]), n(pol(64, 64, 52, a)[1]), a + 90)) for a in (-20, 190, 265))
s += rc(*pol(64, 64, 49, -105), 11, F, nr=.5, seed=3) + rc(48, 80, 12, D, nr=.4, seed=5, jit=.14)
s += carrow(60, 58, 62, 92, 48, 116, O, 2.2, 6) + carrow(90, 116, 86, 90, 82, 58, O, 2.2, 6) + text("O2", 52, 46, 10) + text("CO2", 86, 44, 10)
add("tissue_alveolus_gas_exchange", "Alveolus (gas exchange)", "lung air sac capillary pneumocyte macrophage oxygen barrier", s, fill="#F4B8B0", accent="#7B8CDE", detail="#F2A0A0", fill2="#E4F2F8")

# vessel, seen along its length
s = rect(4, 26, 152, 56, rx=3, fill=A, stroke=None, fill_opacity=.2)
for y in (14, 82):
    s += rect(4, y - 2, 152, 16, rx=4, fill=D, sw=1.8, fill_opacity=.75) if False else ""
s += rect(4, 6, 152, 11, rx=4, fill=D, sw=2) + rect(4, 91, 152, 11, rx=4, fill=D, sw=2)
for y in (17, 80):
    for i in range(4):
        s += fc(Sh(rr_k(4 + 38 * i, y, 38, 11, 5.5, bulge=.3)), F, 1.8, 2) + dot_(23 + 38 * i, y + 5.5, 3.6, F2)
s += "".join(rbc(x, y, 9, 6.4, a, A) for x, y, a in [(22, 45, -15), (48, 62, 20), (70, 40, 30), (104, 60, -10), (138, 44, 15), (132, 68, -30), (20, 66, 30)])
s += rc(90, 45, 11, F2, nr=.55, seed=5) + circ(62, 56, 3, fill=D, sw=1.2) + circ(118, 40, 2.6, fill=D, sw=1.2)
add("tissue_blood_vessel_section", "Blood vessel (longitudinal section)", "endothelium lumen erythrocytes leukocyte circulation platelet", s, fill="#F6CDBE", accent=BLOOD, detail="#E9B44C", fill2="#C9CDEB")

def artery(plaque=False, clot=False):
    s = circ(60, 60, 56, fill=D, sw=2.4) + "".join(collagen_ring(52, a) for a in range(0, 360, 36))
    s += circ(60, 60, 44, fill=F, sw=2)
    s += "".join(g(ell(0, 0, 5.4, 1.6, fill=A, stroke=None), "translate(%s %s) rotate(%s)" % (n(pol(60, 60, r, a)[0]), n(pol(60, 60, r, a)[1]), a + 90)) for r, off in ((39, 0), (33.5, 18)) for a in range(off, 360 + off, 40))
    s += circ(60, 60, 29, fill=F2, sw=2.4)
    lum = 24
    s += circ(60, 60, lum, fill=A, sw=1.8, fill_opacity=.45)
    return s


def collagen_ring(r, a):
    x, y = pol(60, 60, r - 2, a)
    return g(stroke("M-6,0 q3,-3 6,0 t6,0", O, 1.2, stroke_opacity=.4), "translate(%s %s) rotate(%s)" % (n(x), n(y), a + 90))


s = artery() + "".join(rbc(x, y, 6.4, 4.8, a) for x, y, a in [(52, 52, 20), (68, 60, -35), (54, 70, -5), (68, 46, 60)])
add("tissue_artery_cross_section", "Artery (cross-section)", "vessel wall intima media adventitia smooth muscle lumen histology", s, fill="#F4B8B0", accent="#C8475A", detail="#F2D29A", fill2="#FBEFD9")
s = circ(60, 60, 56, fill=D, sw=2.4) + "".join(collagen_ring(52, a) for a in range(0, 360, 36)) + circ(60, 60, 44, fill=F, sw=2)
core = Sh([(22, 62), (34, 46), (52, 58), (74, 62), (94, 52), (96, 76), (80, 94), (58, 100), (36, 90)])
s += fc(core, F2, 2)
s += fc(Sh([(30, 44), (46, 28), (68, 24), (86, 34), (90, 48), (72, 56), (52, 52)]), A, 2)
s += "".join(rc(x, y, 7, D, nr=.4, seed=i) + circ(x + 2, y - 2, 1.8, fill=F2, stroke=None) + circ(x - 3, y + 2, 1.5, fill=F2, stroke=None) for i, (x, y) in enumerate([(40, 70), (80, 74), (58, 68)]))
s += "".join(g(rect(-6, -1.4, 12, 2.8, fill=D, sw=.9), "translate(%s %s) rotate(%s)" % (x, y, a)) for x, y, a in [(56, 86, 30), (70, 88, -40), (44, 84, -20), (68, 72, 70)])
add("tissue_atherosclerotic_plaque", "Atherosclerotic plaque (artery)", "atherosclerosis lipid core foam cells cholesterol crystals stenosis cardiovascular", s, fill="#F4B8B0", accent="#C8475A", detail="#E9B44C", fill2="#FBE7B5")

s = rect(4, 22, 132, 62, rx=3, fill=A, stroke=None, fill_opacity=.18)
for y in (10, 84):
    for i in range(3):
        s += fc(Sh(rr_k(4 + 44 * i, y, 44, 12, 6, bulge=.3)), F, 1.8, 2) + dot_(26 + 44 * i, y + 6, 3.6, F2)
clot = Sh(poly=radial(70, 62, 30, ry=23, jit=.13, seed=11))
s += fc(clot, D, 2) + "".join(stroke(d, F2, 1.6) for d in ["M44,54 Q70,66 98,58", "M46,70 Q66,52 92,74", "M58,42 Q68,66 62,84", "M84,44 Q72,64 90,80"])
s += "".join(rbc(x, y, 7.5, 5.4, a) for x, y, a in [(62, 56, 20), (80, 66, -30), (60, 74, 5)]) + "".join(star(x, y, 6, F2, 6, .55, 1.2) for x, y in [(46, 62), (76, 46), (92, 64), (74, 80), (30, 44), (114, 38)])
s += rbc(22, 56, 8, 6, 10) + rbc(118, 62, 8, 6, -20) + rbc(116, 80 - 8, 7, 5, 25)
add("tissue_thrombus", "Blood clot (thrombus)", "coagulation fibrin platelets thrombosis clot haemostasis", s, fill="#F6CDBE", accent=BLOOD, detail="#C9606E", fill2="#FBE7B5")

# wound healing
s = fc(Sh(rr_k(6, 40, 138, 68, 8, bulge=.5)), D, 2.2, 3)
s += fc(Sh([(6, 28), (30, 26), (52, 30), (58, 44), (44, 46), (6, 46)]), F, 2, 2.5) + fc(Sh([(144, 28), (120, 26), (98, 30), (92, 44), (106, 46), (144, 46)]), F, 2, 2.5)
s += "".join(dot_(x, 37, 3.2) for x in (14, 28, 41, 109, 122, 136))
s += fc(Sh([(50, 30), (62, 20), (78, 22), (94, 28), (90, 48), (76, 62), (64, 56), (54, 44)]), A, 2, 3)
s += "".join(rbc(x, y, 5, 3.6, a, A) for x, y, a in [(66, 30, 10), (80, 38, -30), (70, 46, 25)])
s += spindle_cell(36, 76, 30, 9, -28, F) + spindle_cell(112, 74, 30, 9, 30, F) + spindle_cell(74, 92, 34, 9, 4, F) + lymph_(58, 72, 5.4, F2) + lymph_(92, 66, 5.4, F2) + star_cell(78, 74, 6, F2, 2, (-150, -30, 90))
s += arrow(30, 18, 50, 18, O, 2.4, 6) + arrow(120, 18, 100, 18, O, 2.4, 6)
add("tissue_wound_healing", "Wound healing", "skin repair re-epithelialisation clot fibroblast granulation tissue injury", s, fill="#F6CDBE", accent="#C8475A", detail="#F8E3C4", fill2="#CFE3F5")

# liver sinusoid and lobule
s = ""
for y in (6, 74):
    for i in range(3):
        s += fc(Sh(rr_k(8 + 46 * i, y, 44, 34, 9, seed=i + y, bulge=1.2)), F, 2, 3) + dot_(30 + 46 * i, y + (14 if y < 40 else 20), 7, A)
s += rect(8, 46, 136, 22, fill=D, stroke=None, fill_opacity=.5)
for y in (45, 69):
    s += "".join(stroke("M%s H%s" % (P(x, y), x + 24), O, 6) + stroke("M%s H%s" % (P(x, y), x + 24), F2, 3) for x in (8, 38, 68, 98, 126 - 6))
s += "".join(rbc(x, y, 7.5, 5.4, a, BLOOD and D) for x, y, a in [(24, 57, 10), (104, 56, -20), (130, 58, 15)])
s += star_cell(70, 57, 9.5, F2, 3, (-170, -20, 40, 160)) + star_cell(44, 42, 4.5, A, 7, (-60, 30, 180), nr=0)
add("tissue_liver_sinusoid", "Liver sinusoid", "hepatocytes Kupffer cell LSEC fenestrae stellate space of Disse", s, fill="#E6A98F", accent="#7B8CDE", detail="#D1606E", fill2=MINT)

hexp = regpts(70, 68, 62, 6, -90)
s = poly(hexp, fill=F, sw=2.6)
for i, (x, y) in enumerate(hexp):
    for k in (-1, 0, 1):
        s += ""
for a in range(-90, 270, 30):
    x, y = pol(70, 68, 52 if (a + 90) % 60 == 0 else 46, a)
    s += stroke("M%s L%s" % (P(x, y), P(*pol(70, 68, 13, a))), O, 6.4) + stroke("M%s L%s" % (P(x, y), P(*pol(70, 68, 13, a))), D, 3.6)
for a in range(-75, 285, 30):
    for r in (24, 36, 46):
        s += dot_(*pol(70, 68, r, a), 2.6, F2)
s += circ(70, 68, 12, fill=A, sw=2.4)
for x, y in hexp:
    s += circ(x, y, 8, fill="{{fill}}", sw=2) + circ(x - 2.6, y - 1, 3.4, fill=D, sw=1.4) + circ(x + 3, y - 1.6, 2.8, fill=A, sw=1.4) + circ(x + .6, y + 3.6, 2.2, fill=F2, sw=1.4)
add("tissue_liver_lobule", "Liver lobule", "hepatic lobule portal triad central vein zonation metabolic", s, fill="#E6A98F", accent="#4F7FD1", detail="#D1606E", fill2="#8BBF7A")

# glomerulus
s = circ(64, 68, 56, fill=F2, sw=2.4)
s += tube("M112,96 C128,108 140,104 150,100", 20, F2, 2.2)
s += tube("M42,4 C46,22 46,30 54,40", 10, A, 2) + tube("M88,4 C84,22 84,30 76,40", 8, A, 2)
loops = ["M54,40 C20,40 22,76 46,72 S60,42 64,62", "M64,62 C38,78 34,108 60,106 S76,84 66,70", "M64,62 C84,44 112,52 104,74 S74,76 74,92", "M74,92 C76,116 108,100 100,82 S80,60 76,40"]
s += "".join(stroke(d, O, 15) + stroke(d, D, 11) + stroke(d, A, 5) for d in loops)
s += "".join(rc(x, y, 6, F, nr=.5, seed=i, nc=A) for i, (x, y) in enumerate([(30, 56), (44, 92), (70, 108), (102, 90), (108, 60), (62, 80), (86, 68)]))
add("tissue_glomerulus", "Glomerulus", "kidney renal corpuscle Bowman capsule podocyte filtration capillary tuft", s, fill="#9A8FD6", accent="#D1495B", detail="#F4B8B0", fill2="#FBEFD9")

s = blob(62, 60, 54, 11, .06, 5, ry=50, fill=F2, sw=2, fill_opacity=.5)
s += vessel("M6,40 C34,52 44,36 58,58 S92,70 120,62", 9, D)
pts = [(44, 26), (64, 22), (83, 30), (30, 42), (54, 42), (74, 46), (96, 46), (26, 64), (46, 68), (67, 74), (90, 66), (102, 74), (38, 86), (58, 92), (80, 90)]
for i, (x, y) in enumerate(pts):
    col = A if i in (1, 6, 9, 12) else D if i in (3, 14) else F
    s += rc(x, y, 9.8, col, nr=.42, seed=100 + i, nc=F2)
add("tissue_pancreatic_islet", "Pancreatic islet", "islet of Langerhans alpha beta delta cells insulin glucagon diabetes", s, fill="#F6C6A0", accent="#7B8CDE", detail="#6FAE7B", fill2="#FBEFD9")

s = frame(6, 6, 140, 120, F2, .55)
for i, (x, y, r) in enumerate([(36, 36, 24), (82, 30, 21), (122, 44, 20), (32, 88, 21), (74, 76, 26), (118, 94, 24), (76, 116, 13), (20, 60, 9)]):
    s += fc(rnd_sh(x, y, r, seed=110 + i, jit=.05), F, 2, 3) + g(ell(0, 0, 6, 3, fill=A, sw=1.2), "translate(%s %s) rotate(%s)" % (n(x - r * .66), n(y + r * .52), 50))
s += vessel("M6,70 C40,56 52,56 58,48 S96,56 100,66 S130,70 146,72", 6, D) + lymph_(102, 64, 6, A) + star_cell(52, 110, 6.5, D, 3, (-150, -30, 80))
add("tissue_adipose", "Adipose tissue", "fat tissue adipocytes obesity crown-like structure stromal vascular fraction", s, fill="#F9E3A3", accent="#8C6BB1", detail="#E07A5F", fill2="#FBEFD9")

s = frame(6, 6, 144, 108, F2, .5)
for i, y in enumerate((18, 30, 48, 62, 80, 94, 104)):
    s += collagen(y, 12, 144, D if i % 2 else F, 5, 4.6 if i % 3 == 0 else 3, i * 2.1)
s += spindle_cell(52, 40, 52, 14, -10, A, True) + spindle_cell(100, 74, 56, 14, 14, A, True)
s += "".join(circ(x, y, 3, fill=F, sw=1.2) for x, y in [(28, 70), (120, 28), (76, 100), (132, 56), (30, 26)])
s += stroke("M92,30 l8,8 m0,-8 l-8,8 M36,88 l8,8 m0,-8 l-8,8", O, 2.6)
add("tissue_extracellular_matrix", "Extracellular matrix", "ECM collagen fibres fibronectin fibroblasts connective tissue stroma", s, fill="#C98F6A", accent="#F2C0A2", detail="#E9B44C", fill2="#FBEFD9")

s = frame(6, 6, 144, 108, F2, .5)
for y in (14, 22, 30, 40, 50, 58, 66, 76, 86, 94, 104):
    s += collagen(y, 12, 144, D, 2.4, 4.4, y)
s += "".join(spindle_cell(x, y, 40, 12, a, A) for x, y, a in [(44, 30, -14), (108, 44, 10), (50, 66, 8), (112, 86, -10), (48, 98, -4)])
s += "".join(fc(rnd_sh(x, y, r, seed=i, jit=.08), F, 2, 2.5) + dot_(x, y, r * .45, A) for i, (x, y, r) in enumerate([(84, 26, 11), (80, 74, 12), (132, 66, 9)]))
add("tissue_fibrosis", "Fibrosis", "scarring collagen deposition myofibroblasts cirrhosis pulmonary fibrosis", s, fill="#E6A98F", accent="#F2C0A2", detail="#8FA8D8", fill2="#FBEFD9")

s = ""
for i in range(6):
    s += fc(Sh(rr_k(6 + 22 * i, 18, 21, 42, 6, seed=i, bulge=.5)), F, 1.9, 2.5) + dot_(16.5 + 22 * i, 45, 6)
    s += "".join(line(x, 9, x, 18, O, 4) + line(x, 9, x, 18, F, 2) for x in (11 + 22 * i, 16 + 22 * i, 21 + 22 * i))
s += stroke("M4,64 H140", O, 9) + stroke("M4,64 H140", D, 5.6)
for i, y in enumerate((76, 86)):
    s += collagen(y, 8, 136, D, 3, 2.4, i * 2)
s += spindle_cell(46, 82, 34, 9, -4, F2) + lymph_(104, 80, 5.6, A)
add("tissue_epithelium_stroma", "Epithelium on basement membrane", "simple columnar epithelium basal lamina stroma mucosa polarity", s, fill="#F6CDBE", accent="#8C6BB1", detail="#E9B44C", fill2="#CFE3F5")

# ------------------------------------------------------------------ nervous tissue
# tripartite synapse
s = fc(Sh([(8, 70), (14, 48), (30, 38), (38, 46), (30, 62), (30, 82), (18, 92), (6, 84)]), F2, 2, 3)
pre = Sh([(48, 6), (76, 6), (76, 24), (96, 34), (100, 50), (88, 62), (62, 66), (38, 62), (26, 50), (30, 34), (48, 24)])
s += fc(pre, F, 2.4, 4)
s += "".join(circ(x, y, 6.6, fill=F2 if False else "{{fill}}", sw=1.6) + "".join(circ(x + dx, y + dy, 1.5, fill=D, stroke=None) for dx, dy in [(-2, -1), (2, -1.4), (0, 2.2)])
             for x, y in [(46, 36), (62, 32), (78, 40), (54, 48), (70, 48), (87, 51), (40, 52), (62, 58), (78, 57)])
s += "".join(circ(x, y, 2, fill=D, sw=.8) for x, y in [(44, 72), (52, 76), (60, 72), (70, 77), (80, 73), (56, 82), (74, 84), (36, 74)])
post = Sh([(24, 96), (32, 86), (48, 90), (66, 88), (86, 90), (100, 86), (108, 96), (90, 108), (80, 122), (50, 122), (42, 108)])
s += fc(post, A, 2.4, 4)
s += "".join(rect(x, 83.5, 6, 9, rx=2, fill=D, sw=1.5) for x in (42, 56, 70, 84))
add("tissue_synapse_tripartite", "Tripartite synapse", "synapse neurotransmitter vesicles astrocyte postsynaptic glutamate neuron", s, fill="#F6D7B0", accent="#A8C5F0", detail="#9A8FD6", fill2="#BFE0D2")

# neuromuscular junction
s = fc(Sh(rr_k(8, 74, 144, 52, 14, bulge=1)), A, 2.4, 4)
s += "".join(stroke("M%s V%s" % (P(x, 80), 122), O, 1.2, stroke_opacity=.3) for x in range(22, 150, 9))
s += g(ell(0, 0, 13, 7, fill=D, sw=1.5), "translate(34 106)") + g(ell(0, 0, 13, 7, fill=D, sw=1.5), "translate(122 102)")
s += tube("M4,8 C40,8 52,20 66,30", 13, F, 2.2)
term = Sh([(52, 30), (68, 22), (94, 24), (118, 36), (126, 52), (114, 64), (100, 58), (86, 68), (72, 60), (58, 68), (46, 58), (44, 44)])
s += fc(term, F, 2.2, 4)
s += "".join(circ(x, y, 4.8, fill=F2, sw=1.5) + circ(x, y, 1.6, fill=D, stroke=None) for x, y in [(62, 40), (76, 36), (92, 40), (108, 46), (70, 51), (87, 53), (102, 51), (56, 54)])
s += stroke("M42,78 q8,-3 12,0 q3,12 7,0 h10 q3,12 7,0 h12 q3,12 7,0 h12 q3,12 7,0 q6,-3 14,0", O, 2.4)
s += "".join(circ(x, y, 1.8, fill=D, sw=.8) for x, y in [(62, 70), (72, 73), (84, 74), (96, 70), (108, 72)])
add("tissue_neuromuscular_junction", "Neuromuscular junction", "motor end plate acetylcholine motor neuron muscle synapse ALS", s, fill="#F6D7B0", accent="#E8938A", detail="#8C6BB1", fill2="#FBEFD9")

s = tube("M4,40 H156", 16, F2, 2.2)
for x in (4, 86):
    for i, (dy, w) in enumerate([(0, 70), (7, 62), (14, 52)]):
        pass
    s += fc(Sh(rr_k(x, 12, 70, 56, 24, bulge=1)), F, 2.4, 5)
    s += "".join(stroke("M%s H%s" % (P(x + 8, y), x + 62), O, 1.3, stroke_opacity=.4) for y in (19, 26, 54, 61))
s += tube("M2,40 H158", 16, F2, 2.2)
s += "".join(rect(x, y, 4, 9, rx=2, fill=A, sw=1.4) for x in (74, 81) for y in (28, 43))
s += carrow(38, 10, 80, -16, 122, 10, D, 3, 8)
add("tissue_node_of_ranvier", "Node of Ranvier", "myelin axon saltatory conduction sodium channels internode", s, fill="#F2CC8F", accent="#D1495B", detail="#7B8CDE", fill2="#CFE3F5")

s = circ(64, 64, 58, fill=D, sw=2.4, fill_opacity=.6)
for i, (x, y, r) in enumerate([(44, 40, 26), (90, 50, 24), (56, 92, 24)]):
    s += circ(x, y, r, fill=F2, sw=2)
    for j, (dx, dy) in enumerate([(-11, -9), (6, -13), (13, 3), (-2, 2), (-14, 9), (3, 15)]):
        rr = 6.8 if j % 2 == 0 else 5.6
        s += circ(x + dx * r / 24, y + dy * r / 24, rr, fill=F, sw=1.6) + circ(x + dx * r / 24, y + dy * r / 24, rr * .42, fill=A, sw=1.1)
s += rbc(96, 94, 8, 8, 0, A) + circ(96, 94, 3, fill=F2, sw=1.4)
add("tissue_peripheral_nerve_section", "Peripheral nerve (cross-section)", "fascicle myelinated axons epineurium perineurium neuropathy", s, fill="#F2CC8F", accent="#8C6BB1", detail="#F6C9A8", fill2="#FBEFD9")


def layers(bands, w=100, x=10, y=8):
    s = ""; yy = y
    for h, col, op in bands:
        s += rect(x, yy, w, h, fill=col, stroke=None, fill_opacity=op) + line(x, yy + h, x + w, yy + h, O, 1, stroke_opacity=.45)
        yy += h
    return s + rect(x, y, w, yy - y, rx=3, fill=N, sw=2.4)


def pyr(x, y, r, col=A):
    return stroke("M%s V%s" % (P(x, y - r), y - r * 4), O, 2) + poly([(x, y - r * 1.5), (x + r, y + r), (x - r, y + r)], fill=col, sw=1.4)


s = layers([(14, F, .25), (18, F, .5), (20, F, .35), (18, F, .6), (26, F, .4), (22, F, .55), (10, D, .5)])
s += "".join(circ(x, y, 2.4, fill=A, sw=1.1) for x, y in [(24, 15), (70, 12), (96, 18)])
s += "".join(circ(x, y, 2.8, fill=A, sw=1.1) for x, y in [(20, 28), (32, 34), (46, 26), (58, 36), (68, 28), (80, 33), (94, 26), (102, 36), (40, 38), (88, 38)])
s += "".join(pyr(x, y, 3.6) for x, y in [(26, 54), (50, 52), (76, 56), (98, 52)])
s += "".join(circ(x, y, 2.4, fill=A, sw=1.1) for x in range(17, 108, 8) for y in (64 + (x % 3), 73 - (x % 4)))
s += "".join(pyr(x, y, 5.4, D) for x, y in [(34, 100), (68, 98), (96, 102)])
s += "".join(g(ell(0, 0, 4, 2.2, fill=A, sw=1.1), "translate(%s %s) rotate(%s)" % (x, y, a)) for x, y, a in [(22, 112, 30), (44, 118, -20), (60, 114, 10), (84, 118, 40), (100, 112, -30), (32, 126, 0), (72, 126, -15)])
s += text("I", 4, 15, 7) + text("IV", 2, 68, 7) + text("VI", 2, 115, 7)
add("tissue_cortex_layers", "Cortical layers", "neocortex lamination layers I-VI pyramidal neurons brain histology", s, fill="#C9CDEB", accent="#7468B5", detail="#E07A5F")

s = layers([(14, D, .75), (16, F, .3), (20, F, .75), (10, F, .15), (18, F, .65), (12, F, .15), (14, F, .55), (8, D, .35)], w=104)
s += "".join(rect(x, 22, 4.4, 17, rx=2.2, fill=A, sw=1.3) if i % 3 else poly([(x - 1, 39), (x + 2.2, 22), (x + 5.4, 39)], fill=F2, sw=1.3) for i, x in enumerate(range(16, 108, 9)))
s += "".join(circ(x, y, 3.4, fill=A, sw=1.1) for x in range(17, 112, 10) for y in (43, 51))
s += "".join(circ(x, 74 + (i % 2) * 4, 3.8, fill=F2, sw=1.1) for i, x in enumerate(range(18, 112, 11)))
s += "".join(circ(x, 100, 4.6, fill=D, sw=1.2) for x in (26, 54, 82, 104))
s += "".join(circ(x, 15, 3, fill=F, sw=1.1) for x in (24, 44, 66, 88, 106))
add("tissue_retina_layers", "Retina layers", "photoreceptors bipolar ganglion cells outer inner nuclear layer eye histology", s, fill="#A9D3C0", accent="#7B8CDE", detail="#C98F6A", fill2="#F2CC8F")

s = blob(70, 62, 60, 12, .05, 7, ry=54, fill=F, sw=2.4)
s += curve([(30, 40), (56, 22), (90, 28), (108, 52), (100, 76), (80, 84)], O, 14) + curve([(30, 40), (56, 22), (90, 28), (108, 52), (100, 76), (80, 84)], A, 10)
s += curve([(92, 66), (74, 46), (50, 48), (40, 68), (52, 92), (80, 100), (104, 90)], O, 12) + curve([(92, 66), (74, 46), (50, 48), (40, 68), (52, 92), (80, 100), (104, 90)], D, 8)
s += text("CA1", 66, 37, 9) + text("CA3", 86, 87, 8) + text("DG", 62, 70, 9)
add("tissue_hippocampus", "Hippocampus (section)", "hippocampal formation CA1 CA3 dentate gyrus memory brain slice", s, fill="#F6D7B0", accent="#9A8FD6", detail="#E07A5F")

s = layers([(30, F, .3), (6, F, .15), (36, F, .75), (16, F2, .7)], w=112)
s += "".join(line(14, y, 118, y, O, 1, stroke_opacity=.35) for y in (14, 22, 30))
for x in (32, 66, 100):
    s += stroke("M%s V32 M%s Q%s %s M%s Q%s %s M%s Q%s %s" % (P(x, 42), P(x, 32), P(x - 14, 28), P(x - 13, 12), P(x, 32), P(x + 14, 28), P(x + 13, 12), P(x, 30), P(x - 2, 20), P(x + 1, 12)), O, 5.4)
    s += stroke("M%s V32 M%s Q%s %s M%s Q%s %s M%s Q%s %s" % (P(x, 42), P(x, 32), P(x - 14, 28), P(x - 13, 12), P(x, 32), P(x + 14, 28), P(x + 13, 12), P(x, 30), P(x - 2, 20), P(x + 1, 12)), D, 2.4)
    s += circ(x, 42, 6.6, fill=D, sw=1.8)
s += "".join(circ(x, y, 2.7, fill=A, sw=1.1) for x in range(16, 120, 8) for y in (50 + (x % 5), 61 - (x % 3), 71))
add("tissue_cerebellar_cortex", "Cerebellar cortex", "molecular Purkinje granule layer white matter cerebellum ataxia", s, fill="#C9CDEB", accent="#7468B5", detail="#E07A5F", fill2="#F6E6C4")

# ------------------------------------------------------------------ muscle and bone
s = rect(10, 12, 140, 76, rx=4, fill=F2, stroke=None, fill_opacity=.4)
for x in (14, 146):
    s += stroke("M%s L%s L%s L%s L%s L%s L%s" % (P(x, 10), P(x - 4, 23), P(x + 4, 36), P(x - 4, 49), P(x + 4, 62), P(x - 4, 75), P(x, 90)), O, 4.4)
for y in (20, 40, 60, 80):
    s += line(16, y, 62, y, D, 3.4) + line(98, y, 144, y, D, 3.4)
for y in (30, 50, 70):
    s += line(44, y, 116, y, O, 7.6) + line(44, y, 116, y, A, 4.6)
    s += "".join(stroke("M%s l%s,%s" % (P(x, y), d, -6), O, 2.2) + stroke("M%s l%s,%s" % (P(x, y), d, 6), O, 2.2) for x, d in [(50, -4), (60, -4), (100, 4), (110, 4)])
s += line(80, 22, 80, 78, O, 2.6, stroke_dasharray="4 4")
s += text("Z", 14, 100, 10) + text("M", 80, 100, 10) + text("Z", 146, 100, 10)
add("tissue_sarcomere", "Sarcomere", "actin myosin Z-line M-line muscle contraction myofibril", s, fill="#F4B8B0", accent="#D1495B", detail="#7B8CDE", fill2="#FBEFD9")

s = circ(64, 64, 58, fill=F, sw=2.6)
for r in (47, 36, 25):
    s += circ(64, 64, r, fill=N, sw=1.6, stroke_opacity=.7)
s += circ(64, 64, 14, fill=F2, sw=2.4) + circ(60, 62, 5.4, fill=A, sw=1.6) + circ(69, 68, 4, fill=D, sw=1.6)
for r, k, off in ((52.5, 12, 0), (41.5, 9, 18), (30.5, 6, 5)):
    for i in range(k):
        a = off + 360 * i / k
        x, y = pol(64, 64, r, a)
        s += stroke("".join("M%s L%s " % (P(*pol(x, y, 3, a + da)), P(*pol(x, y, 8, a + da))) for da in (-80, -100, 80, 100, -30, 160)), O, .9, stroke_opacity=.5)
        s += g(ell(0, 0, 4.6, 2.2, fill=D, sw=1.2), "translate(%s %s) rotate(%s)" % (n(x), n(y), n(a + 90)))
add("tissue_osteon", "Osteon (compact bone)", "Haversian system lamellae osteocytes lacunae canaliculi bone histology", s, fill="#F1E3C6", accent="#D1495B", detail="#7B8CDE", fill2="#FBEFD9")

# ------------------------------------------------------------------ 3D culture and development
dome = "M10,86 C12,30 48,14 72,14 S132,30 134,86 Z"
s = rect(4, 86, 136, 14, rx=4, fill=D, sw=2.2) + path(dome, fill=F2, sw=2.2, fill_opacity=.6) + path(dome, fill=A, stroke=None, fill_opacity=.12)
def organo(x, y, r, seed, buds=()):
    out = fc(Sh(poly=radial(x, y, r, bumps=[(a, .55, 34) for a in buds], seed=seed, jit=.05)), F, 1.9, 2.5)
    out += circ(x, y, r * .48, fill=F2, sw=1.5)
    return out + "".join(circ(*pol(x, y, r * .74, a), max(1.1, r * .12), fill=A, stroke=None) for a in range(0, 360, 45))


s += organo(44, 58, 17, 3, (-120, 20)) + organo(90, 46, 15, 5, (-60, 150)) + organo(106, 71, 10, 7) + organo(72, 73, 9, 9) + organo(68, 30, 8, 11) + organo(26, 76, 7, 13)
add("tissue_organoid_dome", "Organoids in a matrix dome", "3D culture hydrogel dome embedded organoid tumoroid", s, fill="#F4B8B0", accent="#7B8CDE", detail="#CFE3F5", fill2="#EAF4FA")

s = blob(64, 64, 56, 12, .08, 13, fill=F)
s += blob(64, 64, 56, 12, .08, 13, fill=O, stroke=None, fill_opacity=.1)
for x, y, r in [(40, 40, 17), (86, 44, 14), (78, 88, 16), (36, 82, 12)]:
    s += circ(x, y, r, fill=D, sw=1.7) + "".join(g(ell(0, 0, 3.6, 1.7, fill=A, stroke=None), "translate(%s %s) rotate(%s)" % (n(pol(x, y, r * .68, a)[0]), n(pol(x, y, r * .68, a)[1]), a)) for a in range(0, 360, 36)) + circ(x, y, r * .34, fill=F2, sw=1.4)
s += "".join(circ(x, y, 3, fill=A, sw=1) for x, y in [(62, 24), (100, 66), (62, 66), (56, 96), (22, 60), (64, 48), (50, 66), (96, 84), (110, 48), (26, 34)])
add("tissue_brain_organoid", "Brain organoid", "cerebral organoid neural rosettes ventricular zone iPSC cortical", s, fill="#F6D7B0", accent="#8C6BB1", detail="#CFE3F5", fill2="#FBEFD9")

s = ""
rnd = random.Random(4)
s += circ(60, 60, 46, fill=F, sw=2.4)
for i, (x, y) in enumerate([(60, 60), (60, 34), (83, 47), (83, 74), (60, 86), (37, 74), (37, 47)] + [pol(60, 60, 45, a) for a in range(10, 370, 30)]):
    s += rc(x, y, 12 if i < 7 else 9.5, F if i % 3 else D, nr=.45, seed=120 + i)
add("tissue_embryoid_body", "Embryoid body", "EB pluripotent stem cell differentiation three germ layers", s, fill="#CFE3F5", accent="#7468B5", detail="#A9C9E8")

s = fc(Sh([(8, 56), (16, 34), (40, 24), (70, 34), (104, 38), (134, 40), (150, 52), (142, 66), (110, 70), (76, 70), (44, 84), (18, 78)]), F, 2.4, 6)
s += blob(40, 54, 24, 10, .06, 3, ry=22, fill=D, sw=1.6, fill_opacity=.85) + blob(84, 52, 20, 9, .06, 4, ry=11, fill=F2, sw=1.6, fill_opacity=.85) + blob(126, 53, 18, 9, .06, 5, ry=9, fill=A, sw=1.6, fill_opacity=.85)
s += "".join(circ(x, y, 2, fill=O, stroke=None, fill_opacity=.4) for x, y in [(28, 48), (40, 40), (52, 56), (36, 66), (46, 52), (76, 50), (90, 54), (100, 49), (118, 52), (132, 55), (24, 62)])
add("tissue_gastruloid", "Gastruloid", "embryo model symmetry breaking germ layers axis stem cells", s, fill="#E3EDF8", accent="#E07A5F", detail="#7B8CDE", fill2="#6FAE7B")

s = rect(10, 10, 128, 100, rx=10, fill=F2, sw=2.4, fill_opacity=.6)
rnd = random.Random(8)
d = ""
for y in range(20, 110, 22):
    d += "M12,%d C40,%d 70,%d 100,%d S128,%d 136,%d " % (y, y - 12, y + 14, y - 2, y - 10, y + 4)
for x in range(24, 140, 24):
    d += "M%d,12 C%d,40 %d,66 %d,108 " % (x, x + 14, x - 14, x + 4)
s += stroke(d, D, 2.4)
s += "".join(rc(x, y, r, F, nr=.5, seed=130 + i) for i, (x, y, r) in enumerate([(34, 32, 11), (80, 26, 9), (112, 46, 12), (54, 62, 12), (90, 74, 10), (34, 90, 9), (116, 94, 9)]))
add("tissue_hydrogel_scaffold", "Cells in a hydrogel scaffold", "biomaterial 3D bioprinting tissue engineering scaffold matrix", s, fill="#F4B8B0", accent="#7B8CDE", detail="#81B29A", fill2="#E4F2F8")

s = rect(4, 6, 152, 34, rx=3, fill=D, stroke=None, fill_opacity=.3) + rect(4, 40, 152, 16, rx=3, fill=D, stroke=None, fill_opacity=.6)
for i in range(7):
    s += fc(Sh(rr_k(4 + 21.7 * i, 58, 21, 36, 6, seed=i, bulge=.4)), F, 1.8, 2.5) + dot_(14.5 + 21.7 * i, 81, 5.6, F2)
s += "".join(g(rect(-6, -2.8, 12, 5.6, rx=2.8, fill=A, sw=1.3), "translate(%s %s) rotate(%s)" % (x, y, a)) for x, y, a in [(18, 16, 30), (44, 28, -40), (68, 12, 10), (94, 26, 60), (118, 14, -25), (142, 28, 15), (32, 34, -10), (106, 40, 8)])
s += "".join(circ(x, y, 2.2, fill=F2, sw=1) for x, y in [(30, 46), (60, 50), (84, 44), (124, 48), (146, 46), (12, 48), (74, 32)])
add("tissue_mucus_barrier", "Mucus layer and microbes", "mucosal barrier commensals pathogen antimicrobial peptides colon airway", s, fill="#F6CDBE", accent="#6FAE7B", detail="#A8D5E5", fill2="#FBEFD9")

L.save()
