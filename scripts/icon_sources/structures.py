"""Proteins, nucleic-acid structures and structural biology (writes
backend/analysis_ui/icons/structures.json).

Slots: fill = the main chain or subunit, accent = the second one or the
feature of interest, detail = ligand or third part, fill2 = pale parts."""
import math, random

from kit import *

L = lib.Lib("Proteins & structures", 33, "structures.json")
add = fitter(L, fill="#7B8CDE", accent="#E07A5F", detail="#E9B44C", fill2="#FFFFFF")


def dstroke(d, c, w, sw=2.2, **k):
    """A thick coloured line with an outline."""
    return stroke(d, O, w + sw * 2, **k) + stroke(d, c, w, **k)


def helix_coil(x, y0, y1, w=20, c=F, turns=None, pitch=17):
    """An alpha helix seen from the side: overlapping slanted ribbon turns."""
    n_ = turns or max(1, int(round((y1 - y0) / pitch)))
    step = (y1 - y0) / n_
    back, front = "", ""
    for i in range(n_):
        y = y0 + i * step
        back += dstroke("M%s C%s %s %s" % (P(x + w, y + step * .45), P(x + w * .4, y + step * .2), P(x - w * .4, y + step * .5), P(x - w, y + step)), c, step * .34, 1.8, stroke_linecap="round") + stroke("M%s C%s %s %s" % (P(x + w, y + step * .45), P(x + w * .4, y + step * .2), P(x - w * .4, y + step * .5), P(x - w, y + step)), O, step * .34, stroke_opacity=.22)
        front += dstroke("M%s C%s %s %s" % (P(x - w, y), P(x - w * .4, y - step * .1), P(x + w * .4, y + step * .7), P(x + w, y + step * .45)), c, step * .46, 1.8, stroke_linecap="round")
    return back + front


def strand(x0, y0, x1, y1, w=15, c=F):
    """A beta strand: a flat arrow from (x0,y0) to (x1,y1)."""
    a = math.atan2(y1 - y0, x1 - x0); ux, uy = math.cos(a), math.sin(a); px, py = -uy, ux; hl = w * 1.15
    bx, by = x1 - ux * hl, y1 - uy * hl
    return poly([(x0 + px * w / 2, y0 + py * w / 2), (bx + px * w / 2, by + py * w / 2), (bx + px * w, by + py * w), (x1, y1),
                 (bx - px * w, by - py * w), (bx - px * w / 2, by - py * w / 2), (x0 - px * w / 2, y0 - py * w / 2)], fill=c, sw=2.4)


add("struct_alpha_helix", "Alpha helix", "secondary structure protein helix ribbon", helix_coil(40, 6, 122, 24, F, 6))
add("struct_beta_strand", "Beta strand", "secondary structure arrow protein", strand(10, 40, 140, 40, 30, F))
add("struct_beta_sheet", "Beta sheet", "antiparallel pleated sheet secondary structure",
    stroke("M118,14 C150,10 154,52 118,52", O, 4) + stroke("M30,52 C-2,52 -4,92 30,90", O, 4) + strand(14, 14, 124, 14, 20) + strand(134, 52, 24, 52, 20) + strand(24, 90, 134, 90, 20))
add("struct_beta_barrel", "Beta barrel", "porin GFP barrel membrane protein beta strands",
    ell(70, 24, 52, 14, fill=N, stroke=O, sw=3) + "".join(strand(22 + 20 * i, 34 if i % 2 == 0 else 122, 38 + 20 * i, 122 if i % 2 == 0 else 34, 13, F) for i in range(5)) + stroke("M18,126 Q70,152 122,126", O, 3) + stroke("M18,24 V118", O, 3) + stroke("M122,24 V118", O, 3))
add("struct_coiled_coil", "Coiled coil", "leucine zipper dimerisation helices",
    "".join(dstroke(d, c, 14, 2.2) for d, c in [("M20,6 C20,26 48,26 48,46", F), ("M48,6 C48,26 20,26 20,46", A), ("M20,46 C20,66 48,66 48,86", F), ("M48,46 C48,66 20,66 20,86", A), ("M20,86 C20,106 48,106 48,126", F), ("M48,86 C48,106 20,106 20,126", A)]))
def surface(cx, cy, r, c, seed, n_=26):
    """A space-filling surface: a cluster of shaded spheres."""
    rn = random.Random(seed); pts = []
    for ring_, k, rr in ((r * .78, 13, r * .3), (r * .42, 8, r * .3), (0, 1, r * .34)):
        for i in range(k):
            a = i * 360 / k + rn.uniform(-9, 9)
            x, y = pol(cx, cy, ring_ * rn.uniform(.86, 1.1), a)
            pts.append((x, y, rr * rn.uniform(.85, 1.2)))
    return "".join(circ(x, y, rr, fill=c, sw=1.8) + circ(x - rr * .3, y - rr * .34, rr * .34, fill=F2, stroke=None, fill_opacity=.4) for x, y, rr in pts)


add("struct_surface", "Protein surface model", "space filling molecular surface structure", surface(70, 70, 60, F, 3))
add("struct_complex_surface", "Protein complex (surface)", "multi-subunit assembly structure", surface(52, 62, 42, F, 1) + surface(106, 50, 34, A, 2) + surface(92, 106, 36, D, 4))
add("struct_ribbon_protein", "Protein ribbon diagram", "tertiary structure fold helices strands cartoon",
    stroke("M18,96 C0,60 6,24 34,14", O, 3.4) + stroke("M34,108 C56,128 76,118 72,96", O, 3.4) + stroke("M108,18 C130,4 150,24 136,44", O, 3.4) + stroke("M140,96 C146,128 116,132 100,118", O, 3.4)
    + helix_coil(36, 16, 106, 15, F, 5) + strand(74, 104, 74, 22, 16, D) + stroke("M74,22 C78,4 102,4 100,26", O, 3.4) + strand(100, 24, 100, 116, 16, D) + helix_coil(134, 40, 98, 13, A, 3))
def body_pocket():
    return "M24,30 C40,2 84,0 110,14 C136,26 142,50 122,56 C108,60 96,48 84,56 C70,66 74,84 90,86 C104,88 120,78 132,90 C142,104 120,132 84,132 C40,134 6,108 6,76 C6,56 14,46 24,30Z"


add("struct_binding_pocket", "Binding pocket with ligand", "active site ligand receptor enzyme substrate drug target",
    path(body_pocket(), fill=F, sw=3) + blob(44, 46, 18, 8, .1, 2, fill=F2, stroke=None, fill_opacity=.25) + poly(regpts(102, 70, 14, 6, 0), fill=D, sw=2.6) + poly(regpts(126, 68, 11, 5, -18), fill=A, sw=2.6))
add("struct_induced_fit", "Induced fit / conformational change", "allostery conformation open closed",
    path("M48,14 C16,14 4,44 8,68 C12,100 40,108 58,96 C40,84 36,62 58,58 L40,34Z", fill=F, sw=2.8) + arrow(70, 60, 96, 60, O, 3, 9) + path("M148,14 C116,14 104,44 108,68 C112,100 140,108 158,96 C150,84 140,72 150,58 C158,48 168,40 172,32 C170,20 162,14 148,14Z", fill=F, sw=2.8)
    + poly(regpts(158, 74, 12, 6), fill=D, sw=2.4))
add("struct_allosteric", "Allosteric regulation", "allosteric site effector inhibitor enzyme",
    path("M30,20 C70,0 120,12 122,46 C124,62 108,60 104,72 C100,86 122,88 116,104 C104,130 56,128 30,112 C14,102 26,90 26,80 C26,68 6,70 6,54 C6,36 14,28 30,20Z", fill=F, sw=3)
    + poly(regpts(126, 74, 14, 6), fill=D, sw=2.4) + circ(8, 76, 13, fill=A, sw=2.4) + carrow(22, 104, 40, 140, 100, 128, O, 2.6, 8))
sub = lambda x, y, c, r=26, s=1: blob(x, y, r, 8, .09, s, fill=c, sw=2.6) + ell(x - r * .3, y - r * .36, r * .34, r * .22, fill=F2, stroke=None, fill_opacity=.4)
add("struct_homodimer", "Homodimer", "dimer two identical subunits oligomer", sub(34, 40, F, 30, 1) + T(sub(0, 0, F, 30, 1), 84, 40, 180))
add("struct_heterodimer", "Heterodimer", "dimer two different subunits complex", sub(34, 40, F, 30, 1) + sub(82, 40, A, 28, 5))
add("struct_trimer", "Trimer", "homotrimer three subunits oligomer",
    "".join(sub(*pol(60, 60, 28, a), F, 28, 2) for a in (-90, 30, 150)) + poly(regpts(60, 60, 9, 3), fill=F2, sw=2))
add("struct_tetramer", "Tetramer", "four subunits quaternary structure MHC haemoglobin",
    "".join(sub(x, y, c, 26, s) for x, y, c, s in [(32, 32, F, 1), (80, 32, A, 2), (32, 80, A, 2), (80, 80, F, 1)]))
add("struct_ring_complex", "Ring complex (hexamer)", "hexameric ring helicase ATPase pore AAA",
    "".join(sub(*pol(70, 70, 45, a), F if (a // 60) % 2 == 0 else A, 24, 3) for a in range(0, 360, 60)) + circ(70, 70, 13, fill=F2, sw=2.4))
add("struct_filament", "Protein filament", "polymer fibril actin monomers polymerisation",
    "".join(circ(16 + 19 * i, 46 - 13 * math.sin(i * .9), 13, fill=A, sw=2.2) for i in range(9)) + "".join(circ(16 + 19 * i, 46 + 13 * math.sin(i * .9), 13, fill=F, sw=2.2) for i in range(9)))
add("struct_amyloid_fibril", "Amyloid fibril", "amyloid beta tau alpha-synuclein cross-beta neurodegeneration plaque",
    "".join(strand(16, 14 + 17 * i, 62, 14 + 17 * i, 10, F) + strand(116, 24 + 17 * i, 70, 24 + 17 * i, 10, A) for i in range(7)) + line(10, 4, 10, 130, O, 2, stroke_dasharray="4 4") + line(122, 4, 122, 130, O, 2, stroke_dasharray="4 4"))
r = random.Random(4)
add("struct_aggregate", "Protein aggregate", "misfolded aggregation inclusion body proteostasis",
    "".join(blob(x, y, rr, 7, .26, i, fill=c, sw=2.2) for i, (x, y, rr, c) in enumerate([(44, 40, 22, F), (78, 34, 18, A), (100, 58, 20, F), (58, 68, 24, A), (30, 70, 17, F), (84, 86, 21, F), (52, 98, 18, A), (110, 90, 13, A), (66, 46, 14, D)]))
    + stroke("M16,40 q-12,6 -4,16 q10,10 -4,18", F, 3.4) + stroke("M108,34 q14,-10 16,4 q2,12 14,8", A, 3.4) + stroke("M70,108 q0,14 14,10 q14,-4 18,8", F, 3.4))
add("struct_misfolded", "Unfolded or misfolded protein", "denatured polypeptide chaperone client",
    dstroke("M8,70 C16,30 46,24 50,52 C54,78 22,88 36,104 C52,120 80,96 66,78 C52,60 66,20 92,26 C120,34 104,62 86,58 C70,54 76,96 98,104 C118,112 132,94 126,78 C120,62 138,44 148,52", F, 8, 2.2))
add("struct_idp", "Intrinsically disordered region", "IDR disordered tail flexible linker protein",
    sub(34, 46, F, 30, 2) + dstroke("M60,54 C86,66 70,96 100,98 C130,100 118,58 144,52 C166,48 168,82 188,80", A, 7, 2) + "".join(circ(x, y, 5, fill=D, sw=1.8) for x, y in [(88, 90), (130, 72), (168, 68)]))
add("struct_folding_funnel", "Protein folding funnel", "energy landscape folding pathway thermodynamics",
    path("M6,8 C24,14 30,40 44,48 C50,52 52,40 58,44 C66,52 62,96 80,100 C98,96 94,60 102,56 C108,52 110,64 116,60 C130,48 136,14 154,8", fill=F, sw=3, fill_opacity=.45)
    + wave(58, 14, 74, 34, 4, 2.5, A, 3) + carrow(80, 42, 92, 66, 80, 86, O, 2.6, 8) + circ(80, 108, 9, fill=A, sw=2.4))
add("struct_domain_architecture", "Domain architecture", "protein domains linear schematic motif UniProt",
    line(4, 30, 196, 30, O, 4) + rect(14, 17, 38, 26, rx=13, fill=F, sw=2.6) + rect(66, 14, 30, 32, rx=4, fill=A, sw=2.6) + poly([(124, 13), (144, 30), (124, 47), (104, 30)], fill=D, sw=2.6) + rect(156, 17, 30, 26, rx=4, fill=F, sw=2.6)
    + line(81, 14, 81, 2, O, 2) + circ(81, 1, 5, fill=F2, sw=2), detail="#81B29A")
add("struct_truncation_mutants", "Deletion constructs", "truncation mutants domain mapping protein engineering",
    "".join(line(x0, y, x1, y, O, 4) + "".join(rect(x, y - 9, w, 18, rx=4, fill=c, sw=2.2) for x, w, c in ds) for y, x0, x1, ds in [(14, 6, 150, [(18, 34, F), (66, 30, A), (112, 28, D)]), (44, 56, 150, [(66, 30, A), (112, 28, D)]), (74, 6, 104, [(18, 34, F), (66, 30, A)]), (104, 6, 150, [(18, 34, F), (112, 28, D)])]))
add("struct_point_mutation_protein", "Protein with point mutation", "missense variant residue substitution hotspot",
    sub(62, 62, F, 54, 6) + star(82, 48, 16, A, 7, .52, 2.4) + line(96, 36, 124, 10, O, 2.4) + circ(130, 8, 11, fill=D, sw=2.4))
add("struct_disulfide", "Disulfide bond", "cysteine S-S bridge oxidation",
    dstroke("M6,22 C40,4 80,4 134,26", F, 11) + dstroke("M6,90 C50,108 90,104 134,82", F, 11) + line(62, 12, 62, 100, O, 7) + line(62, 12, 62, 100, D, 3.6) + circ(62, 42, 11, fill=D, sw=2.4) + circ(62, 70, 11, fill=D, sw=2.4) + text("S", 62, 42, 11) + text("S", 62, 70, 11))
add("struct_hydrogen_bond", "Hydrogen bonds", "non-covalent interaction base pairing contacts",
    path("M6,10 H42 L60,28 V60 L42,80 H6Z", fill=F, sw=2.8) + path("M146,10 H110 L92,28 V60 L110,80 H146Z", fill=A, sw=2.8) + "".join(line(62, y, 90, y, O, 3.4, stroke_dasharray="4 4") for y in (32, 46, 60)))
add("struct_salt_bridge", "Electrostatic interaction", "salt bridge charge ionic contact",
    circ(30, 38, 26, fill=F, sw=2.8) + circ(114, 38, 26, fill=A, sw=2.8) + text("+", 30, 38, 24, F2, 5) + text("-", 114, 38, 24, F2, 5) + "".join(line(62, y, 82, y, O, 3, stroke_dasharray="4 4") for y in (30, 46)))
add("struct_hydrophobic_patch", "Hydrophobic interaction", "hydrophobic core patch water exclusion interface",
    path("M6,20 C30,0 62,8 62,38 C62,68 34,84 6,70Z", fill=F, sw=2.8) + path("M138,20 C114,0 82,8 82,38 C82,68 110,84 138,70Z", fill=F, sw=2.8) + "".join(circ(x, y, 7, fill=D, sw=2) for x, y in [(62, 22), (66, 40), (60, 56), (82, 24), (78, 42), (84, 56)])
    + "".join(path("M%s q6,9 0,12 q-6,-3 0,-12Z" % P(x, y), fill=A, sw=1.6) for x, y in [(66, -12), (82, -6), (72, 80)]), accent="#8EC9E8")
add("struct_glycan_branched", "Branched glycan", "N-glycan sugar chain glycosylation oligosaccharide",
    "".join(line(x1, y1, x2, y2, O, 3) for x1, y1, x2, y2 in [(60, 124, 60, 100), (60, 100, 60, 76), (60, 76, 34, 54), (60, 76, 86, 54), (34, 54, 18, 28), (34, 54, 48, 28), (86, 54, 102, 28)])
    + "".join(rect(x - 9, y - 9, 18, 18, rx=1.5, fill=F, sw=2.2) for x, y in [(60, 124), (60, 100), (18, 28), (102, 28)]) + "".join(circ(x, y, 10, fill="{{detail}}" if False else D, sw=2.2) for x, y in [(60, 76), (34, 54), (86, 54), (48, 28)])
    + "".join(poly(regpts(x, y, 10.5, 4), fill=A, sw=2.2) for x, y in [(18, 4), (102, 4)]) + poly([(84, 92), (94, 108), (74, 108)], fill=F2, sw=2.2) + line(60, 100, 82, 102, O, 3))
add("struct_phosphoprotein", "Phosphorylated protein", "phosphorylation post-translational modification kinase substrate",
    sub(48, 58, F, 44, 3) + "".join(line(*pol(48, 58, 40, a), *pol(48, 58, 56, a), O, 3) + circ(*pol(48, 58, 65, a), 13, fill=D, sw=2.4) + text("P", *pol(48, 58, 65, a), 12) for a in (-55, 5)))
add("struct_acetylated_protein", "Acetylated or methylated protein", "acetylation methylation PTM modification lysine",
    sub(48, 58, F, 44, 7) + line(78, 26, 92, 14, O, 3) + poly(regpts(100, 8, 13, 6), fill=A, sw=2.4) + text("AC", 100, 8, 9) + line(90, 66, 106, 72, O, 3) + circ(116, 76, 12, fill=D, sw=2.4) + text("ME", 116, 76, 9), accent="#81B29A")
add("struct_lipid_anchor", "Lipid-anchored protein", "GPI anchor prenylation palmitoylation membrane",
    membrane(2, 130, 102, 26, D) + sub(66, 34, F, 30, 2) + hexagon(66, 72, 7, D) + stroke("M62,78 q-10,9 0,16 q10,8 -2,18", A, 4) + stroke("M70,78 q-6,10 4,16 q10,8 0,18", A, 4))
# ------------------------------------------------------------------ lipids and small structures
def lipid_tail(x, y0, y1, kink=False, c=A):
    pts = [(x + (3.5 if i % 2 else -3.5), y0 + (y1 - y0) * i / 8) for i in range(9)]
    if kink: pts = [(px + (max(0, i - 4)) * 4.5, py - max(0, i - 4) * 1.4) for i, (px, py) in enumerate(pts)]
    return pline(pts, O, 7) + pline(pts, c, 3.6)


add("struct_phospholipid_detail", "Phospholipid (detailed)", "lipid head group fatty acid tails membrane",
    lipid_tail(26, 44, 124) + lipid_tail(50, 44, 124, True) + rect(18, 34, 40, 14, rx=4, fill=F2, sw=2.4) + circ(38, 22, 17, fill=F, sw=2.8))
add("struct_fatty_acid_saturated", "Saturated fatty acid", "lipid chain palmitic stearic",
    pline([(8 + 16 * i, 30 if i % 2 else 48) for i in range(10)], O, 8) + pline([(8 + 16 * i, 30 if i % 2 else 48) for i in range(10)], A, 4) + circ(166, 30, 13, fill=F, sw=2.6))
add("struct_fatty_acid_unsaturated", "Unsaturated fatty acid", "double bond kink oleic PUFA omega-3",
    (lambda p_: pline(p_, O, 8) + pline(p_, A, 4) + line(68, 60, 84, 66, A, 3.4) + circ(152, 26, 13, fill=F, sw=2.6))([(8, 24), (22, 42), (38, 30), (52, 48), (66, 52), (86, 60), (96, 44), (112, 52), (124, 30), (140, 38)]))
add("struct_cholesterol", "Cholesterol / steroid", "sterol steroid rings hormone lipid",
    "".join(poly(regpts(x, y, 20, 6, -90), fill=D, sw=2.6) for x, y in [(30, 70), (64.6, 70), (81.9, 40)]) + poly([(91.5, 56), (112, 63), (112, 84), (92, 90), (81, 72)], fill=D, sw=2.6) if False else
    "".join(poly(regpts(x, y, 20, 6, -90), fill=D, sw=2.6) for x, y in [(30, 80), (64.6, 80), (81.9, 50)]) + poly([(99.2, 40), (118, 34), (130, 50), (118, 66), (99.2, 60)], fill=D, sw=2.6)
    + line(12.7, 90, 0, 98, O, 3.4) + circ(-6, 102, 8, fill=A, sw=2.2) + pline([(118, 34), (126, 18), (142, 14), (150, 0)], O, 3.4))
add("struct_triglyceride", "Triglyceride", "triacylglycerol fat storage lipid",
    rect(8, 12, 16, 100, rx=6, fill=F, sw=2.6) + "".join(pline(p_, O, 7) + pline(p_, A, 3.6) for p_ in [[(24 + 13 * i, y + (6 if i % 2 else -6)) for i in range(9)] for y in (22, 62, 102)]))
# ------------------------------------------------------------------ nucleic-acid structures
def ds(d, c=F, w=6):
    return dstroke(d, c, w, 1.8)


add("struct_rna_hairpin", "Stem-loop (hairpin)", "RNA secondary structure shRNA miRNA precursor",
    "".join(line(40, y, 74, y, O, 2.6) for y in (62, 76, 90, 104, 118)) + ds("M40,134 V56 C10,30 22,4 57,4 C92,4 104,30 74,56 V134", F, 7))
add("struct_g_quadruplex", "G-quadruplex", "G4 guanine quartet telomere structure",
    "".join(poly([(20, y + 14), (70, y), (120, y + 14), (70, y + 28)], fill=D, sw=2.4, fill_opacity=.75) for y in (84, 52, 20)) + "".join(line(x, y1, x, y2, O, 3.4) for x, y1, y2 in [(20, 34, 98), (70, 48, 112), (120, 34, 98), (70, 20, 84)])
    + "".join(circ(x, y + dy, 6, fill=F, sw=1.8) for y in (20, 52, 84) for x, dy in [(20, 14), (70, 0), (120, 14), (70, 28)]) + circ(70, 66, 8, fill=A, sw=2))
add("struct_r_loop", "R-loop", "RNA DNA hybrid displaced strand transcription",
    ds("M4,58 H40 C60,58 56,10 96,10 C136,10 132,58 152,58 H188", F, 6) + ds("M4,70 H40 C60,70 60,82 96,82 C132,82 132,70 152,70 H188", F, 6) + ds("M62,70 C76,68 116,68 130,72 C148,80 144,106 164,112", A, 5)
    + "".join(line(x, 60, x, 68, O, 2.2) for x in (12, 24, 36, 160, 172, 182)) + "".join(line(x, 68, x, 82, O, 2.2) for x in (80, 96, 112)))
add("struct_holliday_junction", "Holliday junction", "recombination intermediate four-way DNA",
    ds("M6,44 H50 Q64,44 64,30 V6", F) + ds("M82,6 V30 Q82,44 96,44 H140", A) + ds("M6,62 H50 Q64,62 64,76 V100", A) + ds("M82,100 V76 Q82,62 96,62 H140", F) + "".join(line(x, 47, x, 59, O, 2.2) for x in (16, 30, 44, 102, 116, 130)) + "".join(line(67, y, 79, y, O, 2.2) for y in (12, 24, 82, 94)))
add("struct_supercoil", "Supercoiled DNA", "plasmid topology supercoiling topoisomerase",
    "".join(ds(d, F, 6) for d in ["M70,8 C110,8 110,36 70,48 C40,58 40,70 70,80 C100,90 100,102 70,112 C40,122 46,140 70,140", "M70,8 C30,8 30,36 70,48 C100,58 100,70 70,80 C40,90 40,102 70,112 C100,122 94,140 70,140"]))
add("struct_dna_bent", "DNA bent by protein", "transcription factor DNA bending TBP complex",
    ds("M4,88 C40,88 50,24 80,24 C110,24 120,88 156,88", F) + ds("M4,104 C52,104 58,40 80,40 C102,40 108,104 156,104", F) + sub(80, 56, A, 24, 4))
add("struct_pre_mrna_splicing", "Splicing lariat", "spliceosome intron lariat exon RNA processing",
    rect(4, 66, 40, 18, rx=3, fill=F, sw=2.4) + rect(128, 66, 40, 18, rx=3, fill=D, sw=2.4) + ds("M44,75 C70,75 56,8 86,8 C118,8 120,50 92,50 C76,50 68,34 80,26", A, 5) + ds("M92,50 C108,56 108,75 128,75", A, 5) + circ(92, 50, 5, fill=O, stroke=None))
add("struct_ribosome_subunits", "Ribosomal subunits", "40S 60S large small subunit translation",
    blob(70, 40, 44, 10, .1, 3, fill=F, sw=3, ry=34) + ell(56, 28, 14, 9, fill=F2, stroke=None, fill_opacity=.35) + blob(70, 112, 40, 9, .12, 6, fill=A, sw=3, ry=18) + text("60S", 70, 42, 13, F2, 3) + text("40S", 70, 112, 11, F2, 3))
add("struct_polysome", "Polysome", "polyribosome translation profiling mRNA multiple ribosomes",
    wave(2, 78, 188, 78, 5, 5, O, 3.2) + "".join(ell(x, 86, 16, 8, fill=A, sw=2.4) + blob(x, 68, 18, 8, .1, i, fill=F, sw=2.4, ry=14) + "".join(circ(x + 4 + 7 * k, 50 - 9 * k, 4.6, fill=D, sw=1.6) for k in range(n_)) for i, (x, n_) in enumerate([(32, 1), (76, 2), (120, 4), (164, 5)])))
add("struct_proteasome", "Proteasome (structure)", "26S proteasome barrel degradation",
    "".join(rect(28, 30 + 22 * i, 66, 19, rx=9, fill=c, sw=2.6) + "".join(line(28 + 16.5 * k, 33 + 22 * i, 28 + 16.5 * k, 46 + 22 * i, O, 1.4, stroke_opacity=.5) for k in range(1, 4)) for i, c in enumerate([A, F, F, A]))
    + path("M34,30 C28,12 50,2 62,10 C76,2 96,12 88,30Z", fill=D, sw=2.6) + path("M34,118 C28,136 50,146 62,138 C76,146 96,136 88,118Z", fill=D, sw=2.6))
add("struct_chaperonin", "Chaperonin", "GroEL GroES folding cage chaperone",
    path("M14,40 Q14,8 60,8 Q106,8 106,40Z", fill=D, sw=2.8) + "".join(rect(x, y, 31, 52, rx=10, fill=F, sw=2.6) for y in (42, 96) for x in (10, 44.5, 79)) + ell(60, 66, 20, 15, fill=F2, sw=2.2) + stroke("M50,70 q6,-14 12,-2 q6,10 8,-6", A, 3.4))
add("struct_nuclear_pore_complex", "Nuclear pore (top view)", "NPC eightfold symmetry nucleoporins",
    circ(70, 70, 64, fill=F2, sw=2.6) + "".join(blob(*pol(70, 70, 43, a), 15, 7, .1, 2, fill=F, sw=2.4) + line(*pol(70, 70, 30, a), *pol(70, 70, 14, a + 14), A, 3) for a in range(0, 360, 45)) + circ(70, 70, 30, fill=N, sw=2.4) + circ(70, 70, 8, fill=D, sw=2), fill2="#F1E6F4")
add("struct_viral_capsid_symmetry", "Icosahedral assembly", "capsid symmetry subunits virus-like particle",
    (lambda P_: "".join(poly([P_[i] for i in f], fill=c, sw=2.4, fill_opacity=op) for f, c, op in [((0, 1, 6), F, 1), ((1, 2, 7), F, .7), ((2, 3, 8), F, .55), ((3, 4, 9), F, .7), ((4, 5, 10), F, .85), ((5, 0, 11), F, 1), ((0, 6, 11), A, 1), ((1, 7, 6), A, .8), ((2, 8, 7), F, .85), ((3, 9, 8), A, .7), ((4, 10, 9), F, .6), ((5, 11, 10), A, .85), ((6, 7, 8), F, .4), ((8, 9, 10), D, 1), ((10, 11, 6), F, .5), ((6, 8, 10), F, .9)]))(
        [pol(70, 70, 66, -90 + 60 * i) for i in range(6)] + [pol(70, 70, 36, -60 + 60 * i) for i in range(6)]))

# ------------------------------------------------------------------ methods
r = random.Random(12)
add("struct_cryoem_micrograph", "Cryo-EM micrograph", "electron microscopy particles vitrified ice grid",
    rect(4, 4, 132, 132, rx=4, fill=F, sw=2.8, fill_opacity=.55) + "".join(blob(x, y, 9, 6, .3, i, fill=O, stroke=None, fill_opacity=.6) for i, (x, y) in enumerate([(28, 26), (68, 20), (108, 34), (44, 56), (90, 62), (120, 84), (24, 88), (62, 92), (98, 108), (38, 118), (70, 122), (116, 120), (58, 38), (20, 56)]))
    + "".join(rect(x - 13, y - 13, 26, 26, fill=N, stroke=A, sw=2.4) for x, y in [(68, 20), (90, 62), (62, 92)]), fill="#C7CCD8")
add("struct_2d_classes", "2D class averages", "single particle analysis cryo-EM classification",
    "".join(rect(x, y, 44, 44, rx=3, fill=O, sw=1.6) + T(ell(0, 0, rx, ry, fill=F, stroke=None, fill_opacity=.85) + ell(0, 0, rx * .45, ry * .45, fill=F2, stroke=None, fill_opacity=.9) + "".join(circ(*pol(0, 0, max(rx, ry) * .8, a), 4, fill=F2, stroke=None, fill_opacity=.7) for a in pts), x + 22, y + 22, rot)
            for x, y, rx, ry, rot, pts in [(4, 4, 17, 17, 0, (0, 90, 180, 270)), (52, 4, 18, 9, 0, (90, 270)), (100, 4, 12, 18, 25, (0, 180)), (4, 52, 17, 11, 40, (45,)), (52, 52, 16, 16, 30, (30, 150, 270)), (100, 52, 18, 8, -35, ())]), fill="#AEB6C9")
add("struct_density_map", "Cryo-EM density map", "3D reconstruction volume fitting atomic model",
    path("M30,20 C52,0 92,8 104,30 C128,40 138,70 118,90 C114,116 80,134 56,120 C28,122 6,98 14,74 C2,52 10,30 30,20Z", fill=F, sw=2.6, fill_opacity=.35)
    + "".join(stroke(d, F, 1.2) for d in ["M22,40 Q70,22 116,48", "M14,66 Q68,46 128,70", "M16,90 Q70,70 122,92", "M34,114 Q70,96 108,112", "M44,14 Q26,70 52,122", "M76,10 Q62,70 84,128"]) + helix_coil(52, 34, 98, 13, A, 4) + helix_coil(92, 46, 108, 12, D, 4), detail="#81B29A")
add("struct_crystal", "Protein crystal", "X-ray crystallography crystallisation",
    poly([(40, 6), (92, 6), (116, 40), (70, 56), (18, 40)], fill=F, sw=2.8, fill_opacity=.55) + poly([(18, 40), (70, 56), (70, 132), (30, 100)], fill=F, sw=2.8) + poly([(70, 56), (116, 40), (104, 100), (70, 132)], fill=F, sw=2.8, fill_opacity=.78) + line(30, 44, 38, 92, F2, 3.4, stroke_opacity=.7))
r = random.Random(21)
add("struct_diffraction", "Diffraction pattern", "X-ray crystallography reflections electron diffraction",
    circ(70, 70, 66, fill=O, sw=2) + "".join(circ(x, y, max(1.2, 4.6 - math.hypot(x - 70, y - 70) / 18), fill=F2, stroke=None) for i in range(-6, 7) for j in range(-6, 7) for x, y in [(70 + 11.5 * i + 3.5 * j, 70 + 10.5 * j - 1.5 * i)] if 14 < math.hypot(x - 70, y - 70) < 60 and (i * 7 + j * 5) % 3 != 0) + circ(70, 70, 7, fill=A, stroke=None) + line(70, 70, 134, 110, A, 4))
add("struct_ramachandran", "Ramachandran plot", "backbone dihedral angles phi psi validation",
    rect(4, 4, 128, 128, fill=F2, sw=2.8) + blob(40, 36, 24, 8, .2, 1, fill=F, stroke=None, fill_opacity=.45) + blob(42, 90, 20, 8, .15, 3, fill=A, stroke=None, fill_opacity=.45) + blob(100, 68, 10, 7, .2, 5, fill=D, stroke=None, fill_opacity=.6) + line(68, 4, 68, 132, O, 1.4) + line(4, 68, 132, 68, O, 1.4)
    + "".join(circ(cx + r.gauss(0, s_), cy + r.gauss(0, s_), 2.2, fill=O, stroke=None) for r in [random.Random(5)] for cx, cy, s_, k in [(40, 36, 9, 24), (42, 90, 7, 20), (100, 68, 4, 6)] for _ in range(k)))
add("struct_nmr_spectrum", "NMR / mass spectrum", "spectroscopy peaks chemical shift m/z",
    line(4, 100, 176, 100, O, 3) + pline([(8, 98), (24, 98), (28, 62), (32, 98), (50, 98), (54, 20), (58, 98), (62, 46), (66, 98), (94, 98), (98, 78), (102, 98), (126, 98), (130, 36), (134, 98), (138, 14), (142, 98), (146, 58), (150, 98), (172, 98)], F, 3)
    + "".join(line(x, 100, x, 107, O, 2) for x in range(16, 176, 20)))
add("struct_hdx_ms", "Hydrogen–deuterium exchange", "HDX-MS conformational dynamics solvent accessibility",
    sub(56, 62, F, 48, 8) + path("M82,22 C104,34 110,66 96,86 C86,72 70,56 82,22Z", fill=A, sw=2.2) + "".join(circ(x, y, 10, fill=D, sw=2.2) + text("D", x, y, 10) for x, y in [(118, 24), (130, 62), (116, 104)]) + carrow(120, 38, 112, 48, 100, 46, O, 2.4, 7) + carrow(118, 92, 108, 90, 96, 76, O, 2.4, 7))
add("struct_crosslinking", "Cross-linking mass spectrometry", "XL-MS crosslinker proximity restraints",
    sub(40, 48, F, 36, 2) + sub(108, 60, A, 34, 6) + "".join(line(x1, y1, x2, y2, O, 6) + line(x1, y1, x2, y2, D, 3) + circ(x1, y1, 5, fill=D, sw=1.8) + circ(x2, y2, 5, fill=D, sw=1.8) for x1, y1, x2, y2 in [(52, 30, 98, 42), (56, 70, 102, 84)]))
add("struct_alanine_scan", "Alanine scanning / saturation mutagenesis", "deep mutational scanning residues epitope mapping heatmap",
    pline([(12 + 15 * i, 18) for i in range(10)], O, 3) + "".join(circ(12 + 15 * i, 18, 7.4, fill=A if i == 4 else F, sw=1.8) for i in range(10))
    + "".join(rect(5 + 15 * i, 36 + 13 * j, 14, 12, fill=A, stroke=None, fill_opacity=[.1, .25, .5, .75, 1][(i * 7 + j * 3 + i * j) % 5] if i != 4 else 1) for i in range(10) for j in range(6)) + rect(5, 36, 149, 77, fill=N, sw=2.4))

L.save()
