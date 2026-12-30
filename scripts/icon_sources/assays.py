"""Assay schematics: immunoassays, binding and interaction assays, cell-based
assays, microbiology plates, screening and imaging readouts (writes
backend/analysis_ui/icons/assays.json).

Slots: fill = vessels and the first partner, accent = the capture or binding
reagent, detail = the analyte or signal, fill2 = backgrounds."""
import math, random

from kit import *

L = lib.Lib("Assays & readouts", 78, "assays.json")
add = fitter(L, fill="#DCE6F2", accent="#7B8CDE", detail="#E9B44C", fill2="#FFFFFF")


def well(w=110, h=100, x=10, y=10, liquid=None, level=.6):
    s = path("M%s V%s Q%s %s H%s Q%s %s V%s" % (P(x, y), n(y + h - 10), P(x, y + h), P(x + 10, y + h), n(x + w - 10), P(x + w, y + h), P(x + w, y + h - 10), n(y)), fill=F, sw=3, fill_opacity=.5)
    return s


def yb(x, y, s=.34, rot=0, c=A):
    return ab(x, y, s, rot, c, c, 2.6)


def antigen(x, y, r=6, c=D):
    return poly(starpts(x, y, r, r * .72, 4, 45), fill=c, sw=1.8)


def enzyme(x, y, r=6):
    return circ(x, y, r, fill=D, sw=1.8) + circ(x - r * .3, y - r * .3, r * .3, fill=F2, stroke=None)


def signal(x, y, r=12):
    return "".join(line(*pol(x, y, r * .55, a), *pol(x, y, r, a), D, 2.4) for a in range(-160, -10, 35))


def mol(x, y, r=4, c=D):
    return circ(x, y, r, fill=c, sw=1.5)


def cellx(x, y, r=11, c=F, seed=1, nr=.45):
    return cell(x, y, r, c, A, seed=seed, nr=nr, sw=2)


# ------------------------------------------------------------------ immunoassays
base = well(120, 110)
coat = lambda xs: "".join(antigen(x, 112, 6.4) for x in xs)
add("assay_elisa_direct", "Direct ELISA", "enzyme linked immunosorbent assay antigen detection antibody HRP",
    base + coat((34, 70, 106)) + "".join(yb(x, 88, .34, 180) + enzyme(x, 66, 7) + signal(x, 66, 16) for x in (34, 70, 106)))
add("assay_elisa_indirect", "Indirect ELISA", "serology primary secondary antibody titre enzyme immunoassay",
    base + coat((46, 94)) + "".join(yb(x, 91, .33, 180) + yb(x + 1, 58, .3, 180, F) + enzyme(x + 1, 37, 6.4) + signal(x + 1, 37, 15) for x in (46, 94)))
add("assay_elisa_sandwich", "Sandwich ELISA", "capture detection antibody cytokine quantification immunoassay",
    base + "".join(yb(x, 105, .32) + antigen(x, 81, 6.4) + yb(x, 57, .3, 180, F) + enzyme(x, 36, 6.4) + signal(x, 36, 15) for x in (45, 95)))
add("assay_elisa_competitive", "Competitive ELISA", "competition immunoassay labelled antigen small analyte",
    base + "".join(yb(x, 105, .34) for x in (34, 70, 106)) + antigen(27, 81, 6) + antigen(63, 81, 6, F2) + antigen(99, 81, 6, F2) + enzyme(31, 68, 5) + antigen(55, 44, 6, F2) + antigen(90, 36, 6) + enzyme(94, 24, 5) + antigen(112, 56, 6, F2) + carrow(56, 54, 58, 68, 60, 72, O, 2, 5))
add("assay_elispot", "ELISpot", "enzyme linked immunospot cytokine secreting cells spots T cell response",
    circ(64, 64, 58, fill=F, sw=3) + circ(64, 64, 50, fill=F2, sw=2) + "".join(circ(x, y, r, fill=D, stroke=None, fill_opacity=.45) + circ(x, y, r * .55, fill=D, stroke=None) for x, y, r in
    [(40, 36, 6), (66, 30, 4), (86, 46, 7.5), (52, 58, 5), (30, 66, 4.4), (72, 68, 6), (96, 72, 4), (46, 86, 7), (74, 92, 5), (62, 46, 3), (34, 50, 2.6), (88, 88, 2.8), (58, 100, 3.4)]))
add("assay_multiplex_bead", "Multiplex bead immunoassay", "cytometric bead array multiplex cytokine panel",
    "".join(circ(x, y, 17, fill=c, sw=2.4) + circ(x - 5, y - 5, 4, fill=F2, stroke=None) + "".join(yb(*pol(x, y, 23, a), .17, a + 90) for a in (-90, 30, 150)) for x, y, c in [(36, 38, A), (94, 42, D), (64, 92, F)]), fill="#81B29A")
add("assay_proximity_ligation", "Proximity ligation assay", "PLA protein interaction in situ rolling circle amplification",
    prot(34, 100, 20, A, seed=1) + prot(96, 100, 20, F, seed=2) + yb(38, 68, .34, -14, A) + yb(94, 68, .34, 14, F)
    + wave(42, 44, 66, 14, 3, 2, O, 2.4) + wave(90, 44, 66, 14, 3, 2, O, 2.4) + circ(66, 14, 9, fill=N, stroke=D, sw=3.4) + spark(66, 14, 17, D, 8, 2.4), fill="#81B29A")

# ------------------------------------------------------------------ binding and interactions
bait = lambda: circ(58, 82, 34, fill=F2, sw=2.6) + circ(46, 70, 7, fill=F, stroke=None) + yb(58, 36, .46, 0, A) + prot(58, 14 - 6, 14, D, seed=3)
add("assay_co_ip", "Co-immunoprecipitation", "co-IP pull-down protein interaction beads complex", bait() + prot(80, 2, 11, F, seed=5), fill="#81B29A", fill2="#D3D8E4")
add("assay_pull_down", "Affinity pull-down", "GST His tag bead capture protein interaction",
    circ(40, 78, 34, fill=F2, sw=2.6) + circ(29, 66, 7, fill=F, stroke=None) + line(70, 64, 86, 52, O, 3.4) + hexagon(92, 48, 10, D) + prot(112, 36, 17, A, seed=2) + prot(132, 56, 14, F, seed=4) + arrow(40, 122, 40, 146, O, 3, 9), fill="#81B29A", fill2="#D3D8E4")
add("assay_chip", "Chromatin immunoprecipitation", "ChIP transcription factor histone DNA binding antibody",
    helix(6, 92, 164, amp=10, period=38, c1=A, c2=F) + "".join(circ(x, 92, 15, fill=F2, sw=2.2) + helix(x - 15, 92, x + 15, amp=8, period=20, c1=A, c2=F, w=2.2, rungs=False) for x in (36,))
    + prot(100, 80, 17, D, seed=3) + yb(114, 46, .42, 30, A) + circ(140, 18, 16, fill=F, sw=2.4), fill="#81B29A", fill2="#F6D7B0")
add("assay_emsa", "Gel shift assay (EMSA)", "electrophoretic mobility shift protein DNA RNA binding",
    rect(6, 6, 116, 132, rx=6, fill=F, sw=2.8) + "".join(rect(x, 14, 24, 7, rx=1.5, fill=O, stroke=None) for x in (18, 52, 86))
    + "".join(rect(x, y, 24, 7, rx=3.5, fill=A, stroke=None, fill_opacity=op) for x, y, op in [(18, 112, 1), (52, 112, .6), (52, 58, .65), (86, 112, .2), (86, 58, 1)]) + prot(116, 62, 9, D, seed=2))

pair = lambda x1, x2, y, c1=A, c2=D: prot(x1, y, 21, c1, seed=3) + prot(x2, y, 21, c2, seed=4)
add("assay_fret", "FRET", "Förster resonance energy transfer fluorescence proximity biosensor",
    pair(46, 92, 72) + circ(30, 62, 9, fill=F, sw=2.2) + circ(108, 62, 9, fill=F2, sw=2.2) + wave(2, 16, 26, 52, 4, 3, A, 2.6) + head(28, 56, 56, 8, A)
    + carrow(34, 50, 70, 18, 102, 50, O, 2.6, 8) + wave(112, 52, 134, 14, 4, 3, D, 2.6) + head(137, 9, -58, 8, D), fill="#6FCB6B", fill2="#E9746A", accent="#7B8CDE")
add("assay_bret", "BRET", "bioluminescence resonance energy transfer luciferase donor acceptor GPCR",
    pair(46, 92, 72) + circ(30, 58, 11, fill=F, sw=2.2) + spark(30, 58, 20, F, 8, 2.4) + circ(108, 62, 9, fill=F2, sw=2.2) + carrow(40, 44, 72, 18, 102, 50, O, 2.6, 8) + wave(112, 52, 134, 14, 4, 3, D, 2.6) + head(137, 9, -58, 8, D),
    fill="#5BC8E8", fill2="#6FCB6B")
add("assay_tr_fret", "Time-resolved FRET", "TR-FRET lanthanide homogeneous binding screening",
    prot(66, 78, 25, F, seed=2) + yb(32, 66, .36, -38, A) + yb(100, 66, .36, 38, D) + star(14, 40, 10, A, 6, .55, 2) + star(118, 40, 10, D, 6, .55, 2)
    + carrow(30, 34, 66, 4, 102, 32, O, 2.6, 8) + text("TR", 66, 122, 14), fill="#81B29A")
add("assay_proximity_bead", "Proximity bead assay", "luminescent oxygen channelling donor acceptor beads homogeneous screening",
    circ(36, 74, 30, fill=A, sw=2.6) + circ(114, 74, 30, fill=D, sw=2.6) + prot(66, 76, 10, F, seed=2) + prot(84, 72, 10, F2, seed=3) + wave(4, 4, 24, 46, 4, 3, F, 2.6) + head(26, 51, 66, 8, F)
    + carrow(48, 40, 75, 16, 102, 40, O, 2.6, 8) + wave(126, 46, 146, 8, 4, 3, D, 2.6) + head(149, 3, -60, 8, D), fill="#D1495B", fill2="#81B29A")
add("assay_split_reporter", "Split reporter complementation", "split-luciferase BiFC protein interaction",
    prot(36, 88, 22, A, seed=2) + prot(108, 88, 22, D, seed=3) + path("M50,56 A24,24 0 0 1 72,32 V66 Q60,66 50,56Z", fill=F, sw=2.4) + path("M94,56 A24,24 0 0 0 72,32 V66 Q84,66 94,56Z", fill=F, sw=2.4) + spark(72, 46, 36, F, 10, 2.6)
    + line(42, 68, 54, 58, O, 2.8) + line(102, 68, 90, 58, O, 2.8), fill="#6FCB6B")
add("assay_binding_competition", "Competitive binding assay", "ligand displacement receptor affinity radioligand",
    membrane(4, 146, 104, 16, F) + path("M46,100 V60 Q46,48 56,48 Q60,70 75,70 Q90,70 94,48 Q104,48 104,60 V100Z", fill=A, sw=2.6) + poly([(62, 46), (75, 68), (88, 46), (75, 36)], fill=D, sw=2.2)
    + poly([(108, 6), (121, 28), (134, 6), (121, -4)], fill=F2, sw=2.2) + carrow(108, 26, 96, 30, 90, 40, O, 2.4, 7) + carrow(60, 38, 40, 22, 22, 26, O, 2.4, 7), fill="#F2C9A0")

# ------------------------------------------------------------------ cell-based assays
dish = lambda: circ(70, 70, 64, fill=F, sw=3) + circ(70, 70, 56, fill=F2, sw=2)
add("assay_colony_formation", "Colony formation assay", "clonogenic survival crystal violet radiosensitivity proliferation",
    dish() + "".join(circ(x, y, r, fill=D, sw=1.2) for x, y, r in [(46, 40, 7), (74, 32, 4), (96, 52, 8), (58, 66, 9), (34, 74, 5), (82, 80, 6), (102, 86, 4), (50, 98, 8), (76, 106, 5), (66, 48, 3), (88, 68, 3.4), (30, 56, 3), (94, 104, 2.6), (40, 90, 2.6)]), detail="#7A5FA8")
add("assay_soft_agar", "Soft agar assay", "anchorage independent growth transformation tumorigenicity",
    path("M8,20 V104 Q8,116 20,116 H120 Q132,116 132,104 V20", fill=N, stroke=O, sw=3) + rect(10, 80, 120, 34, rx=4, fill=D, stroke=None, fill_opacity=.45) + rect(10, 38, 120, 42, fill=D, stroke=None, fill_opacity=.2)
    + "".join(cellx(x, y, 7, F, i) for i, (x, y) in enumerate([(30, 56), (38, 64), (41, 52), (86, 50), (96, 58), (86, 66), (98, 46), (62, 68)])), fill="#F6CDBE")
s = rect(6, 6, 140, 108, rx=8, fill=F2, sw=3)
for i, (x, y) in enumerate([(22, 22), (42, 30), (24, 46), (38, 62), (20, 76), (40, 92), (22, 100), (130, 24), (112, 34), (128, 50), (108, 62), (130, 78), (110, 92), (126, 100)]):
    s += cellx(x, y, 11, F, i + 1)
add("assay_scratch_wound", "Scratch wound assay", "wound healing migration cell motility monolayer gap closure",
    s + line(56, 10, 56, 110, O, 2, stroke_dasharray="6 4") + line(96, 10, 96, 110, O, 2, stroke_dasharray="6 4") + arrow(46, 60, 70, 60, D, 3.4, 9) + arrow(106, 60, 82, 60, D, 3.4, 9), fill="#F6D7B0")
s = circ(70, 70, 64, fill=F2, sw=3)
pts = [(34, 46), (70, 26), (106, 46), (56, 72), (92, 76), (30, 92), (68, 112), (110, 100)]
for a, b in [(0, 1), (1, 2), (0, 3), (1, 3), (2, 4), (3, 4), (3, 5), (5, 6), (4, 6), (4, 7), (6, 7), (2, 7)]:
    (x1, y1), (x2, y2) = pts[a], pts[b]; mx, my = (x1 + x2) / 2 + 3, (y1 + y2) / 2 + 3
    s += stroke("M%s Q%s %s" % (P(x1, y1), P(mx, my), P(x2, y2)), O, 8) + stroke("M%s Q%s %s" % (P(x1, y1), P(mx, my), P(x2, y2)), F, 4.4)
add("assay_tube_formation", "Endothelial tube formation", "angiogenesis assay capillary network matrix", s + "".join(circ(x, y, 6, fill=F, sw=2) + circ(x, y, 2.4, fill=A, stroke=None) for x, y in pts), fill="#F4B8B0")
add("assay_viability", "Cell viability assay", "MTT resazurin ATP cytotoxicity plate colorimetric IC50",
    "".join(path("M%s V74 Q%s,88 %s,88 Q%s,88 %s,74 V8" % (P(x, 8), n(x), n(x + 14), n(x + 28), n(x + 28)), fill=F2, sw=2.8) + path("M%s V74 Q%s,86.5 %s,86.5 Q%s,86.5 %s,74 V34Z" % (P(x + 1.4, 34), n(x + 1.4), n(x + 14), n(x + 26.6), n(x + 26.6)), fill=D, stroke=None, fill_opacity=op)
            for x, op in zip((6, 42, 78, 114), (1, .68, .36, .08))) + arrow(8, 108, 142, 108, O, 3, 10), detail="#7A5FA8")
add("assay_cytotoxicity", "Cytotoxicity (killing) assay", "T cell killing LDH chromium release effector target ratio",
    well(132, 104, 6, 26) + cellx(44, 100, 20, D, 3) + cellx(104, 104, 17, D, 5, .4) + cellx(38, 62, 14, F, 7, .65) + cellx(78, 78, 14, F, 8, .65)
    + "".join(mol(x, y, 3.4, F2) for x, y in [(96, 70), (114, 76), (108, 58), (124, 92), (92, 50)]) + spark(96, 88, 9, O, 8, 2), fill="#A9C4EE", detail="#E7A6B4", fill2="#E9B44C")
add("assay_annexin_pi", "Apoptosis assay (annexin V / PI)", "flow cytometry early late apoptotic necrotic quadrant",
    rect(6, 6, 128, 128, rx=4, fill=F2, sw=3) + line(70, 6, 70, 134, O, 2) + line(6, 70, 134, 70, O, 2)
    + "".join(mol(x + rnd.uniform(-20, 20), y + rnd.uniform(-20, 20), 2.6, c) for rnd in [random.Random(3)] for x, y, c, k in [(38, 102, A, 40), (102, 102, D, 18), (102, 38, F, 24), (38, 38, O, 7)] for _ in range(k)), fill="#D1495B")
add("assay_cfse_dilution", "Proliferation dye dilution", "CFSE division generations flow histogram T cell",
    axes(10, 6, 150, 100, 3) + "".join(path("M%s C%s %s %s C%s %s %sZ" % (P(x - 16, 106), P(x - 8, 106), P(x - 8, 106 - h), P(x, 106 - h), P(x + 8, 106 - h), P(x + 8, 106), P(x + 16, 106)), fill=A, sw=2.2, fill_opacity=op)
                                          for x, h, op in [(138, 46, 1), (112, 62, .82), (86, 86, .64), (60, 66, .48), (34, 36, .32)]))
add("assay_uptake", "Cellular uptake assay", "internalisation endocytosis transporter labelled compound delivery",
    cell(62, 66, 48, F, A, seed=4, nr=.34, ndy=8) + "".join(mol(x, y, 5, D) + spark(x, y, 9, D, 6, 1.4) for x, y in [(44, 44), (80, 46), (38, 74)]) + "".join(mol(x, y, 5, D) for x, y in [(128, 30), (136, 66), (126, 100)]) + carrow(124, 38, 108, 40, 92, 46, O, 2.6, 8), fill="#F6D7B0", detail="#6FCB6B")
add("assay_cell_painting", "Cell painting (phenotypic imaging)", "high-content imaging morphology profiling phenotypic screen",
    rect(4, 4, 132, 132, rx=8, fill=O, sw=2) + "".join(blob(x, y, r, 9, .18, s_, ry=r * .8, fill=A, sw=1.8, fill_opacity=.85) + circ(x + 2, y, r * .4, fill=D, sw=1.6)
                                                    + "".join(stroke("M%s q5,-4 10,0" % P(x - r * .6 + dx, y + dy), F, 2.6) for dx, dy in [(0, -r * .4), (r * .5, r * .42)]) for x, y, r, s_ in [(40, 40, 28, 1), (98, 50, 26, 3), (56, 100, 30, 5), (112, 108, 18, 7)]),
    fill="#F2994A", accent="#4FA87A", detail="#5B8DEF")
add("assay_extracellular_flux", "Extracellular flux analysis", "OCR ECAR mitochondrial respiration metabolism",
    axes(10, 6, 150, 100) + pline([(20, 56), (32, 58), (44, 57), (56, 84), (68, 86), (80, 85), (92, 30), (104, 26), (116, 28), (128, 94), (140, 96), (152, 95)], A, 3)
    + "".join(circ(x, y, 3.4, fill=A, sw=1.2) for x, y in [(20, 56), (32, 58), (44, 57), (56, 84), (68, 86), (80, 85), (92, 30), (104, 26), (116, 28), (128, 94), (140, 96), (152, 95)])
    + "".join(line(x, 14, x, 104, D, 2.4, stroke_dasharray="5 4") for x in (50, 86, 122)))
add("assay_pulse_chase", "Pulse-chase", "metabolic labelling protein turnover half-life",
    cell(34, 40, 27, F, A, seed=2) + cell(128, 40, 27, F, A, seed=3) + "".join(mol(x, y, 4, D) for x, y in [(24, 26), (46, 30), (20, 50), (44, 56)]) + mol(116, 30, 4, D) + arrow(68, 40, 94, 40, O, 3, 10)
    + arrow(8, 90, 160, 90, O, 2.6, 9) + rect(20, 84, 34, 12, rx=2, fill=D, sw=2) + text("0H", 37, 108, 11) + text("8H", 128, 108, 11), fill="#F6D7B0", detail="#D1495B")
add("assay_frap", "FRAP", "fluorescence recovery after photobleaching diffusion mobility",
    blob(34, 38, 28, 10, .08, 2, fill=A, sw=2.4) + circ(42, 36, 9, fill=F2, sw=1.8) + path("M70,-2 L52,28 h9 l-6,18 l24,-28 h-10 l8,-20Z", fill=D, sw=2)
    + axes(96, 8, 84, 62, 2.6) + pline([(102, 20), (118, 20), (118, 66)], A, 3) + curve([(118, 66), (128, 44), (142, 32), (158, 27), (176, 26)], A, 3), detail="#F2C94C", accent="#4FA87A")
add("assay_optical_tweezers", "Optical tweezers", "single molecule force spectroscopy laser trap",
    path("M14,4 H58 L40,56 L58,108 H14 L32,56Z", fill=D, sw=0 if False else 1.6, fill_opacity=.35) + path("M122,4 H166 L148,56 L166,108 H122 L140,56Z", fill=D, sw=1.6, fill_opacity=.35)
    + circ(36, 56, 18, fill=A, sw=2.4) + circ(144, 56, 18, fill=A, sw=2.4) + wave(54, 56, 82, 56, 6, 1.5, O, 2.4) + wave(98, 56, 126, 56, 6, 1.5, O, 2.4) + prot(90, 56, 11, F, seed=3), detail="#D1495B", fill="#81B29A")
add("assay_afm", "Atomic force microscopy", "AFM cantilever tip surface topography force",
    path("M4,100 q14,-16 26,0 q10,-30 24,0 q16,-12 26,0 q12,-24 26,0 q14,-14 28,0 q10,-8 22,0 V118 H4Z", fill=A, sw=2.4) + path("M22,24 L96,46 L92,56 L18,34Z", fill=F, sw=2.4) + rect(4, 16, 22, 26, rx=3, fill=F, sw=2.4)
    + path("M84,52 L94,55 L86,76Z", fill=O, sw=1.6) + line(130, 4, 92, 44, D, 3) + line(92, 44, 152, 30, D, 3) + rect(148, 18, 16, 24, rx=3, fill=D, sw=2), detail="#D1495B")
add("assay_single_molecule", "Single-molecule imaging", "TIRF tracking zero-mode waveguide fluorescence",
    rect(4, 76, 150, 16, rx=3, fill=F, sw=2.6) + "".join(line(x, 76, x, 52, O, 2.6) + prot(x, 44, 10, A, seed=i) for i, x in enumerate((30, 78, 126))) + circ(78, 22, 7, fill=D, sw=2) + spark(78, 22, 15, D, 8, 2.2)
    + wave(12, 136, 70, 96, 4, 4, D, 2.4) + line(70, 96, 100, 112, D, 2, stroke_dasharray="4 3") + wave(100, 112, 140, 136, 4, 3, D, 2.4), detail="#4CB56A")
add("assay_patch_clamp", "Patch clamp recording", "electrophysiology whole-cell ion channel current pipette neuroscience",
    cell(52, 90, 38, F, A, seed=5, nr=.34, ndy=8) + path("M62,56 L74,62 L122,14 L104,2Z", fill=F2, sw=2.4, fill_opacity=.85) + line(88, 32, 116, 6, D, 2.4) + tube("M118,8 Q134,-4 142,14", 3, D, 1.4)
    + pline([(100, 92), (118, 92), (120, 58), (123, 112), (127, 92), (142, 92), (144, 70), (147, 106), (151, 92), (176, 92)], A, 2.8), fill="#F6D7B0", accent="#5B6FC0", detail="#D1495B")
add("assay_calcium_imaging", "Calcium imaging", "GCaMP neuronal activity fluorescence traces neuroscience",
    "".join(circ(28, y, 17, fill=A, sw=2.4, fill_opacity=op) + circ(28, y, 6, fill=O, stroke=None, fill_opacity=.35) for y, op in ((24, 1), (66, .55), (108, .25)))
    + "".join(pline([(54, y + 8), (66, y + 8), (71, y - 14), (80, y - 2), (90, y + 6), (104, y + 8), (109, y - 8), (118, y + 2), (128, y + 8), (158, y + 8)], D, 2.6) for y in (24, 66, 108)), accent="#6FCB6B", detail="#3F8F5A")
add("assay_mea", "Multielectrode array", "MEA neuronal network firing cardiomyocyte field potential",
    rect(4, 4, 104, 104, rx=8, fill=F, sw=2.8) + rect(22, 22, 68, 68, rx=4, fill=F2, sw=2) + "".join(circ(30 + 17.3 * i, 30 + 17.3 * j, 3.8, fill=D, sw=1.2) + line(30 + 17.3 * i, 30 + 17.3 * j, (8 if i < 2 else 104), 30 + 17.3 * j, O, .7, stroke_opacity=.35) for i in range(4) for j in range(4))
    + blob(56, 56, 24, 8, .22, 4, fill=A, sw=1.6, fill_opacity=.5) + "".join(pline([(116, y), (126, y), (129, y - 14), (132, y + 8), (136, y), (150, y), (153, y - 10), (156, y + 6), (159, y), (170, y)], O, 2) for y in (32, 60, 88)))

# ------------------------------------------------------------------ microbiology plates
add("assay_disk_diffusion", "Disk diffusion (antibiogram)", "antibiotic susceptibility zone of inhibition Kirby-Bauer AMR",
    dish() + circ(70, 70, 55, fill=D, stroke=None, fill_opacity=.5) + "".join(circ(x, y, r, fill=F2, sw=1.8) + circ(x, y, 6.5, fill=A, sw=1.8) for x, y, r in [(46, 44, 20), (98, 48, 12), (48, 96, 9), (94, 94, 17)]))
add("assay_streak_plate", "Streak plate", "bacterial isolation colonies agar quadrant streaking",
    dish() + circ(70, 70, 55, fill=D, stroke=None, fill_opacity=.4) + stroke("M30,40 L56,22 L34,56 L68,26 L40,66 L60,54", O, 2.6) + stroke("M64,24 L104,34 L74,38 L112,52 L84,54", O, 2.2) + stroke("M108,56 L96,86 L106,82 L86,108", O, 1.8)
    + "".join(mol(x, y, r, A) for x, y, r in [(70, 102, 4), (56, 96, 3.4), (58, 110, 3), (42, 92, 4), (72, 86, 2.6), (34, 80, 3)]), accent="#FBEFD9")
add("assay_colony_plate", "Colony plate (CFU count)", "colony forming units transformation agar bacteria yeast",
    dish() + circ(70, 70, 55, fill=D, stroke=None, fill_opacity=.4) + "".join(mol(x, y, r, A) for x, y, r in [(48, 36, 4.6), (72, 30, 3), (96, 46, 5.4), (58, 56, 4), (34, 64, 3.4), (84, 70, 5), (104, 80, 3), (50, 88, 5.6), (76, 98, 4), (64, 76, 2.6), (90, 98, 3.2), (40, 46, 2.4), (108, 62, 2.4), (30, 86, 2.6)]), accent="#FBEFD9")
add("assay_blue_white", "Blue-white screening", "cloning lacZ recombinant colonies X-gal",
    dish() + circ(70, 70, 55, fill=D, stroke=None, fill_opacity=.35) + "".join(mol(x, y, 5.4, A) for x, y in [(46, 42), (90, 38), (62, 66), (104, 76), (38, 82), (78, 100)]) + "".join(mol(x, y, 5.4, F2) for x, y in [(70, 34), (38, 58), (92, 60), (58, 94), (100, 96), (80, 80)]), accent="#4F7FD1")
add("assay_broth_microdilution", "Broth microdilution (MIC)", "minimum inhibitory concentration antibiotic serial dilution turbidity",
    "".join(path("M%s V66 A11,11 0 0 0 %s V4" % (P(x, 4), P(x + 22, 66)), fill=F2, sw=2.6) + path("M%s V66 A9.6,9.6 0 0 0 %s V24Z" % (P(x + 1.4, 24), P(x + 20.6, 66)), fill=D, stroke=None, fill_opacity=op) for x, op in zip(range(4, 180, 28), (.08, .08, .1, .55, .8, .95)))
    + arrow(160, 94, 8, 94, O, 3, 10) + text("MIC", 71, 112, 12))
add("assay_plaque", "Plaque assay", "virus titre PFU infectivity phage lawn",
    dish() + circ(70, 70, 55, fill=D, stroke=None, fill_opacity=.75) + "".join(circ(x, y, r, fill=F2, sw=1.4) for x, y, r in [(46, 40, 8), (86, 36, 5), (102, 66, 7), (62, 66, 6), (34, 78, 4.6), (80, 92, 9), (54, 102, 4), (106, 94, 3.4), (70, 46, 3)]), detail="#9A8FD6")
add("assay_growth_tube", "Bacterial culture tube (turbidity)", "OD600 overnight culture growth broth",
    "".join(path("M%s V98 Q%s,116 %s,116 Q%s,116 %s,98 V8" % (P(x, 8), n(x), n(x + 17), n(x + 34), n(x + 34)), fill=F2, sw=2.8) + path("M%s V98 Q%s,114.5 %s,114.5 Q%s,114.5 %s,98 V42Z" % (P(x + 1.4, 42), n(x + 1.4), n(x + 17), n(x + 32.6), n(x + 32.6)), fill=D, stroke=None, fill_opacity=op) for x, op in ((10, .18), (60, .9)))
    + "".join(rect(x, 2, 40, 10, rx=3, fill=A, sw=2.2) for x in (7, 57)) + "".join(g(rect(-5, -2, 10, 4, rx=2, fill=O, stroke=None), "translate(%s %s) rotate(%s)" % (x, y, a)) for x, y, a in [(68, 56, 30), (84, 66, -40), (72, 82, 60), (86, 94, 10), (70, 102, -20), (80, 50, 0)]))

# ------------------------------------------------------------------ display and screening
def phage(x, y, rot=0, c=D):
    return T(rect(-6, -62, 12, 66, rx=6, fill=F, sw=2.2) + "".join(line(-6, y_, 6, y_ - 3, O, 1, stroke_opacity=.45) for y_ in range(-52, 0, 8)) + line(0, 4, 0, 16, O, 2.4) + circ(0, 20, 6, fill=c, sw=2), x, y, rot)


add("assay_phage_display", "Phage display panning", "antibody peptide library selection biopanning filamentous",
    rect(4, 112, 150, 14, rx=3, fill=F, sw=2.6) + "".join(antigen(x, 108, 8, A) for x in (34, 80, 126)) + phage(34, 76, 0) + phage(86, 62, 34, F2) + phage(126, 76, -4) + carrow(120, 2, 156, 20, 156, 56, O, 2.6, 8), fill="#C9CDEB", accent="#E07A5F")
def display_cell(cx, cy, r, c, seed, k=6):
    s = "".join(line(*pol(cx, cy, r - 3, a), *pol(cx, cy, r + 12, a), O, 2.4) + circ(*pol(cx, cy, r + 17, a), 6, fill=D, sw=2) for a in range(-90, 270, 360 // k))
    return s + cell(cx, cy, r, c, A, seed=seed, nr=.4)


add("assay_yeast_display", "Yeast surface display", "affinity maturation library selection Aga2 scFv",
    display_cell(56, 72, 34, F, 2) + circ(94, 42, 17, fill=F, sw=2.4) + yb(16, 30, .34, -30, A) + antigen(32, 45, 7, A), fill="#F6D49A", accent="#7B8CDE", detail="#81B29A")
add("assay_mammalian_display", "Mammalian cell display", "antibody library HEK CHO surface expression selection",
    display_cell(62, 66, 38, F, 6, 8) + yb(122, 18, .4, 32, A), fill="#F6CDBE", accent="#7B8CDE", detail="#81B29A")
add("assay_hybridoma_workflow", "Hybridoma generation", "monoclonal antibody immunisation spleen fusion myeloma HAT selection",
    cellx(22, 26, 18, F, 2) + cellx(22, 82, 18, D, 3, .55) + text("+", 22, 54, 13) + arrow(46, 54, 66, 54, O, 3, 9) + circ(92, 54, 24, fill=F, sw=2.4) + circ(86, 46, 9, fill=A, sw=1.6) + circ(98, 63, 9, fill=D, sw=1.6)
    + arrow(122, 54, 142, 54, O, 3, 9) + yb(168, 56, .5, 0, A), fill="#C9DDF4", detail="#E7A6B4")
add("assay_compound_library", "Compound library", "small molecule screening collection HTS plates",
    "".join(T(rect(0, 0, 90, 58, rx=5, fill=F, sw=2.4) + "".join(circ(9 + 10.3 * j, 9 + 10 * i, 3.6, fill=[A, D, F2, F2, A][(i * 2 + j * 3) % 5], sw=1) for i in range(5) for j in range(8)), x, y) for x, y in ((28, 2), (16, 16), (4, 30)))
    + hexagon(122, 82, 14, A) + hexagon(138, 62, 10, D) + line(132, 75, 134, 70, O, 2.4))
add("assay_dna_encoded_library", "DNA-encoded library", "DEL affinity selection barcoded compounds",
    "".join(hexagon(16, y, 11, c) + line(27, y, 38, y, O, 2.6) + wave(38, y, 132, y, 6, 4, A, 3) + "".join(rect(x, y - 9, 8, 8, rx=1.5, fill=c2, sw=1.4) for x, c2 in zip((62, 84, 106), cs)) for y, c, cs in [(22, D, (D, F, A)), (58, F, (F, A, D)), (94, A, (A, D, F))]), fill="#81B29A")
add("assay_virtual_screen", "Virtual screening / docking", "molecular docking in silico compounds binding pocket computational",
    path("M10,40 Q30,4 66,16 Q96,26 96,52 Q96,62 84,58 Q68,52 62,66 Q58,82 76,84 Q96,84 92,100 Q76,124 40,114 Q4,96 10,40Z", fill=A, sw=2.8) + hexagon(78, 70, 11, D) + line(88, 70, 100, 70, O, 2.6) + hexagon(110, 70, 9, D)
    + "".join(hexagon(x, y, 8, F) for x, y in [(130, 22), (148, 44), (146, 98), (128, 116)]) + carrow(122, 34, 104, 40, 92, 58, O, 2.4, 7))
add("assay_fragment_screen", "Fragment-based screening", "fragment based drug discovery FBDD linking growing",
    path("M8,40 Q28,8 64,14 Q96,18 132,10 Q152,30 142,70 Q150,100 116,108 Q70,118 30,104 Q0,84 8,40Z", fill=A, sw=2.8, fill_opacity=.6) + hexagon(46, 58, 17, D) + poly(regpts(106, 62, 15, 5), fill=F, sw=2.4) + line(62, 60, 92, 62, O, 2.6, stroke_dasharray="4 4"), fill="#81B29A")

# ------------------------------------------------------------------ staining and microscopy
field = lambda: rect(4, 4, 132, 132, rx=8, fill=F, sw=2.8)
spots = [(38, 40, 26, 1), (96, 36, 24, 2), (44, 100, 27, 3), (100, 96, 29, 4)]
add("assay_fish", "Fluorescence in situ hybridisation", "FISH probe chromosome copy number RNA smFISH",
    rect(4, 4, 132, 132, rx=8, fill=O, sw=2) + "".join(blob(x, y, r, 9, .08, s_, fill=A, sw=2, fill_opacity=.6) for x, y, r, s_ in spots)
    + "".join(mol(x, y, 4.4, D) for x, y in [(30, 34), (46, 48), (90, 28), (106, 46), (38, 92), (54, 108), (92, 90), (110, 104), (100, 110)]) + "".join(mol(x, y, 4.4, F) for x, y in [(44, 30), (30, 50), (102, 30), (88, 44), (50, 94), (34, 110), (108, 86), (88, 102)]), fill="#E9746A", detail="#6FCB6B")
add("assay_immunofluorescence", "Immunofluorescence image", "IF confocal staining DAPI actin fluorescent microscopy",
    rect(4, 4, 132, 132, rx=8, fill=O, sw=2) + "".join(blob(x, y, r + 4, 9, .2, s_, fill=N, stroke=D, sw=3.4) + "".join(line(*pol(x, y, r * .2, a), *pol(x, y, r * .9, a + 12), D, 1.6, stroke_opacity=.8) for a in range(20, 360, 60))
                                                      + circ(x, y, r * .46, fill=A, sw=1.6) for x, y, r, s_ in spots) + "".join(mol(x, y, 2.8, F) for x, y in [(56, 30), (80, 54), (26, 90), (66, 104), (118, 82), (112, 24)]),
    fill="#E9746A", accent="#4F7FD1", detail="#5FBF6A")
tissue_bg = lambda: field() + "".join(blob(x, y, 15, 8, .14, i, ry=13, fill=F2, sw=1.6) for i, (x, y) in enumerate([(30, 30), (66, 24), (104, 32), (40, 62), (80, 58), (112, 68), (28, 98), (62, 94), (98, 102), (72, 122)]))
nucs = [(30, 30), (66, 24), (104, 32), (40, 62), (80, 58), (112, 68), (28, 98), (62, 94), (98, 102), (72, 122)]
add("assay_he_stain", "H&E stained section", "histology haematoxylin eosin pathology tissue image",
    tissue_bg() + "".join(g(ell(0, 0, 6, 4.4, fill=A, sw=1), "translate(%s %s) rotate(%s)" % (x + 2, y + 1, i * 41)) for i, (x, y) in enumerate(nucs)), fill="#F2A7C0", accent="#6B4E9B", fill2="#F9D1DC")
add("assay_ihc", "Immunohistochemistry (IHC)", "DAB chromogenic staining pathology antigen scoring PD-L1 Ki67",
    tissue_bg() + "".join(circ(x, y, 12, fill=N, stroke=D, sw=4.4) for i, (x, y) in enumerate(nucs) if i in (0, 2, 4, 6, 9)) + "".join(circ(x + 1, y, 5, fill=A, sw=1) for x, y in nucs), fill="#E9E4F2", accent="#7B8CDE", detail="#A0682F", fill2="#F7F5FA")
add("assay_tunel", "TUNEL staining", "DNA fragmentation apoptosis in situ assay",
    rect(4, 4, 132, 132, rx=8, fill=O, sw=2) + "".join(circ(x, y, 11, fill=A, sw=1.6) for i, (x, y) in enumerate(nucs) if i not in (1, 5, 7)) + "".join(circ(x, y, 9, fill=D, sw=1.6) + "".join(mol(*pol(x, y, 14, a), 2.4, D) for a in (20, 140, 260)) for i, (x, y) in enumerate(nucs) if i in (1, 5, 7)), accent="#4F7FD1", detail="#5FBF6A")
add("assay_multiplex_imaging", "Multiplexed tissue imaging", "mIF spatial proteomics phenotyping cycles",
    "".join(T(rect(0, 0, 90, 90, rx=6, fill=O, sw=2) + "".join(mol(x, y, 6, c) for x, y in pts), ox, oy) for ox, oy, c, pts in
            [(50, 2, A, [(20, 20), (66, 30), (40, 62), (70, 70)]), (28, 22, D, [(30, 30), (58, 18), (22, 66), (60, 56)]), (6, 42, F, [(20, 24), (48, 40), (70, 20), (26, 62), (56, 70), (76, 52)])]), fill="#5FBF6A", accent="#4F7FD1", detail="#E9746A")
add("assay_western_workflow", "Western blot workflow", "SDS-PAGE transfer antibody detection immunoblot",
    rect(4, 10, 46, 66, rx=4, fill=F, sw=2.6) + "".join(rect(x, y, 14, 4, rx=2, fill=A, stroke=None) for x, y in [(10, 24), (30, 24), (10, 40), (30, 50), (10, 62), (30, 62)]) + arrow(56, 43, 76, 43, O, 3, 9)
    + rect(82, 10, 46, 66, rx=4, fill=F2, sw=2.6) + "".join(rect(x, y, 14, 4, rx=2, fill=A, stroke=None) for x, y in [(88, 24), (108, 24), (88, 40), (108, 50)]) + arrow(134, 43, 154, 43, O, 3, 9)
    + rect(160, 10, 46, 66, rx=4, fill=O, sw=2) + rect(166, 38, 14, 6, rx=3, fill=D, stroke=None) + rect(186, 48, 14, 6, rx=3, fill=D, stroke=None) + yb(105, 110, .4, 0, D))

L.save()
