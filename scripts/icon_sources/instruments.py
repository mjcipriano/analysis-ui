"""Instruments and labware beyond the basics in lab_equipment.json: plate
formats, separation and purification, microscopes and analysers, culture and
processing equipment (writes backend/analysis_ui/icons/instruments.json).

Slots: fill = casing / glass, accent = liquid, light or screen trace,
detail = fittings and controls, fill2 = highlights."""
import math, random

from kit import *

L = lib.Lib("Instruments & labware", 51, "instruments.json")
add = fitter(L, fill="#DCE6F2", accent="#5B8DEF", detail="#F2B872", fill2="#FFFFFF")


def knob(x, y, r=4):
    return circ(x, y, r, fill=D, sw=1.6) + line(x, y, x, y - r * .8, O, 1.4)


def keys(x, y, n_=3, gap=9, r=2.6):
    return "".join(circ(x + i * gap, y, r, fill=D, sw=1.3) for i in range(n_))


def feet(x0, x1, y):
    return "".join(rect(x, y, 10, 4.5, rx=1.5, fill=O, sw=1) for x in (x0, x1 - 10))


def liquid_well(cx, y, w, h, bottom="flat", level=.55, liquid=A):
    """One well in side section."""
    x0, x1 = cx - w / 2, cx + w / 2
    b = y + h
    shape_ = {"flat": "M%s V%s H%s V%s" % (P(x0, y), n(b - 2), n(x1), n(y)),
              "u": "M%s V%s A%s %s 0 0 0 %s V%s" % (P(x0, y), n(b - w / 2), n(w / 2), n(w / 2), P(x1, b - w / 2), n(y)),
              "v": "M%s V%s L%s L%s V%s" % (P(x0, y), n(b - w * .5), P(cx, b), P(x1, b - w * .5), n(y))}[bottom]
    ly = y + h * (1 - level)
    fillq = {"flat": "M%s V%s H%s V%sZ" % (P(x0, ly), n(b - 2), n(x1), n(ly)),
             "u": "M%s V%s A%s %s 0 0 0 %s V%sZ" % (P(x0, ly), n(b - w / 2), n(w / 2), n(w / 2), P(x1, b - w / 2), n(ly)),
             "v": "M%s V%s L%s L%s V%sZ" % (P(x0, ly), n(b - w * .5), P(cx, b), P(x1, b - w * .5), n(ly))}[bottom]
    return path(shape_ + "Z", fill=F, stroke=None) + path(fillq, fill=liquid, stroke=None) + path(shape_, fill=N, stroke=O, sw=2.6)


def plate_top(rows, cols, w=132, h=92, r=None, colors=lambda i, j: F2):
    s = path("M10,4 H%s Q%s,4 %s,8 V%s Q%s,%s %s,%s H10 L4,%s V10Z" % (n(w - 4), n(w), n(w), n(h - 8), n(w), n(h - 4), n(w - 4), n(h - 4), n(h - 10)), fill=F, sw=2.6)
    px = (w - 20) / cols; py = (h - 20) / rows
    r = r or min(px, py) * .42
    for i in range(rows):
        for j in range(cols):
            s += circ(10 + px * (j + .5), 10 + py * (i + .5), r, fill=colors(i, j), sw=max(.9, min(2, r * .22)))
    return s


# ------------------------------------------------------------------ plates and wells
add("lab_12well_plate", "12-well plate", "multiwell culture dish twelve", plate_top(3, 4, colors=lambda i, j: A if (i + j) % 3 == 0 else F2))
add("lab_24well_plate", "24-well plate", "multiwell culture dish twenty four", plate_top(4, 6, colors=lambda i, j: A if j < 2 else D if j < 4 else F2))
add("lab_48well_plate", "48-well plate", "multiwell culture dish forty eight", plate_top(6, 8, colors=lambda i, j: A if i < 3 else F2))
add("lab_96well_dose_response", "96-well plate (dilution series)", "serial dilution titration gradient dose response microplate assay",
    plate_top(8, 12) + "".join(circ(10 + (112 / 12) * (j + .5), 10 + 9 * (i + .5), 3.6, fill=A, stroke=None, fill_opacity=max(.08, 1 - j * .09)) for i in range(8) for j in range(12)))
add("lab_96well_heatmap", "96-well plate (hit map)", "high-throughput screening HTS plate readout hits microplate",
    plate_top(8, 12, colors=lambda i, j: D if (i, j) in ((1, 3), (4, 8), (5, 2), (6, 10), (2, 7)) else A if j in (0, 11) else F2))
for id, name, kw, b in [("lab_well_flat", "Flat-bottom wells (section)", "microplate well profile adherent culture ELISA", "flat"),
                        ("lab_well_u", "U-bottom wells (section)", "round bottom microplate spheroid suspension", "u"),
                        ("lab_well_v", "V-bottom wells (section)", "conical microplate pellet", "v")]:
    add(id, name, kw, rect(2, 2, 126, 8, rx=3, fill=F, sw=2.4) + "".join(liquid_well(x, 8, 32, 56, b) for x in (24, 65, 106)))
add("lab_transwell", "Transwell insert", "Boyden chamber migration invasion permeable support co-culture barrier",
    path("M10,30 V104 Q10,112 18,112 H102 Q110,112 110,104 V30", fill=N, stroke=O, sw=3) + path("M11.5,58 V103 Q11.5,110.5 18,110.5 H102 Q108.5,110.5 108.5,103 V58Z", fill=A, stroke=None, fill_opacity=.45)
    + path("M28,24 V86 H92 V24", fill=F, sw=2.6, fill_opacity=.6) + rect(29.5, 44, 61, 40, fill=A, stroke=None, fill_opacity=.6)
    + line(14, 24, 106, 24, O, 4) + line(28, 86, 92, 86, O, 5, stroke_dasharray="5 3", stroke_linecap="butt")
    + "".join(ell(x, 81, 6.5, 3.6, fill=D, sw=1.6) for x in (38, 52, 68, 82)) + ell(46, 92, 4, 3.4, fill=D, sw=1.4) + ell(74, 96, 4, 3.4, fill=D, sw=1.4))
add("lab_multiwell_stack", "Plate stack", "microplates stacked batch screening",
    "".join(T(path("M6,0 H96 L106,14 V22 H-4 V14Z", fill=F, sw=2.4) + rect(0, 16, 102, 3.4, fill=A, stroke=None), 0, y) for y in (0, 26, 52)))
add("lab_glass_bottom_dish", "Glass-bottom imaging dish", "confocal live cell imaging dish coverslip",
    ell(60, 40, 56, 24, fill=F, sw=2.6) + path("M4,40 V56 C4,70 29,82 60,82 S116,70 116,56 V40 C116,54 91,66 60,66 S4,54 4,40Z", fill=F, sw=2.6)
    + ell(60, 42, 46, 18, fill=A, sw=1.6, fill_opacity=.35) + ell(60, 44, 20, 8, fill=F2, sw=2.2) + "".join(ell(x, y, 3.4, 2, fill=D, sw=1) for x, y in [(52, 43), (64, 41), (68, 47), (58, 48)]))
add("lab_reagent_reservoir", "Reagent reservoir", "trough multichannel reservoir basin",
    path("M6,14 H124 L112,54 Q110,60 104,60 H26 Q20,60 18,54Z", fill=F, sw=2.6, fill_opacity=.7) + path("M13,32 H117 L111,53 Q109,57 104,57 H26 Q21,57 19,53Z", fill=A, stroke=None) + line(2, 14, 128, 14, O, 4.4))
add("lab_cell_factory", "Multilayer culture vessel", "multilayer flask scale-up manufacturing adherent",
    "".join(rect(8, y, 112, 16, rx=3, fill=F, sw=2.2) + rect(10.5, y + 8, 107, 6, fill=A, stroke=None, fill_opacity=.75) for y in (22, 40, 58, 76)) + rect(120, 26, 12, 62, rx=3, fill=F, sw=2.2) + rect(118, 8, 16, 18, rx=3, fill=D, sw=2.2))
add("lab_spinner_flask", "Spinner flask", "suspension culture stirred expansion organoid",
    path("M36,30 H84 V40 Q108,52 108,82 V108 Q108,122 94,122 H26 Q12,122 12,108 V82 Q12,52 36,40Z", fill=F, sw=2.6, fill_opacity=.7)
    + path("M14,76 H106 V108 Q106,120 94,120 H26 Q14,120 14,108Z", fill=A, stroke=None, fill_opacity=.6) + rect(32, 16, 56, 16, rx=4, fill=D, sw=2.4)
    + line(60, 4, 60, 100, O, 3.4) + rect(38, 92, 44, 12, rx=3, fill=F2, sw=2) + tube("M84,42 L112,22", 9, F, 2) + rect(106, 12, 16, 10, rx=2, fill=D, sw=2))

# ------------------------------------------------------------------ purification and separation
add("lab_chromatography_column", "Chromatography column", "affinity purification resin protein A gravity column elution",
    rect(30, 4, 40, 10, rx=3, fill=D, sw=2.2) + rect(34, 14, 32, 104, fill=F, sw=2.6, fill_opacity=.6) + rect(36, 24, 28, 24, fill=A, stroke=None, fill_opacity=.3)
    + rect(36, 48, 28, 62, fill=A, stroke=None, fill_opacity=.35) + "".join(circ(x, y, 3.6, fill=F2, sw=1.1) for y in range(54, 110, 8) for x in ((41, 50, 59) if y % 16 == 6 else (45.5, 54.5)))
    + rect(30, 112, 40, 9, rx=3, fill=D, sw=2.2) + path("M44,121 H56 L52,134 H48Z", fill=F, sw=2) + circ(50, 144, 4, fill=A, sw=1.6))
add("lab_spin_column", "Spin column", "miniprep DNA RNA extraction kit silica membrane",
    path("M18,32 H62 V92 L48,124 Q40,132 32,124 L18,92Z", fill=F, sw=2.4, fill_opacity=.55) + path("M22,98 H58 L48,122 Q40,128 32,122Z", fill=A, stroke=None)
    + path("M26,20 H54 V76 L45,88 H35 L26,76Z", fill=F2, sw=2.4) + rect(28, 66, 24, 8, fill=D, sw=1.6) + rect(14, 30, 52, 7, rx=2.5, fill=F, sw=2.2) + rect(22, 8, 36, 12, rx=3, fill=D, sw=2.2))
add("lab_magnetic_rack", "Magnetic separation rack", "magnetic beads cell isolation immunoprecipitation magnet",
    rect(78, 10, 26, 108, rx=4, fill=D, sw=2.6) + text("N", 91, 34, 14) + text("S", 91, 94, 14) + rect(10, 112, 100, 14, rx=4, fill=F, sw=2.4)
    + path("M34,16 H72 V84 L62,108 Q56,114 50,108 L34,84Z", fill=F, sw=2.4, fill_opacity=.6) + path("M36,40 H70 V84 L61,106 Q56,111 50,106 L36,84Z", fill=A, stroke=None, fill_opacity=.4)
    + "".join(circ(x, y, 3.8, fill=O, stroke=None) for x, y in [(68, 56), (68, 66), (68, 76), (62, 62), (63, 72), (67, 86), (60, 82), (56, 68)]))
add("lab_filter_unit", "Vacuum filter unit", "sterile filtration media bottle top filter",
    path("M22,8 H88 V54 H22Z", fill=F, sw=2.6, fill_opacity=.6) + rect(24, 26, 62, 26, fill=A, stroke=None) + rect(20, 54, 70, 8, rx=2, fill=D, sw=2.2) + rect(16, 2, 78, 8, rx=3, fill=D, sw=2.2)
    + rect(40, 62, 30, 10, fill=F, sw=2.2) + path("M24,72 H86 Q92,74 92,82 V122 Q92,130 84,130 H26 Q18,130 18,122 V82 Q18,74 24,72Z", fill=F, sw=2.6, fill_opacity=.6)
    + path("M20,100 H90 V122 Q90,128 84,128 H26 Q20,128 20,122Z", fill=A, stroke=None) + tube("M90,57 H112", 9, D, 2) + arrow(116, 57, 134, 57, O, 2.6, 7))
add("lab_syringe_filter", "Syringe filter", "sterile filtration 0.22 um membrane",
    T(rect(-16, -52, 32, 44, rx=4, fill=F, sw=2.4) + rect(-13.5, -34, 27, 24, fill=A, stroke=None) + rect(-20, -60, 40, 8, rx=3, fill=F, sw=2.2) + rect(-4, -82, 8, 24, fill=D, sw=2) + rect(-18, -88, 36, 7, rx=3, fill=D, sw=2)
      + rect(-5, -8, 10, 10, fill=F, sw=2) + rect(-34, 2, 68, 18, rx=8, fill=D, sw=2.6) + rect(-5, 20, 10, 12, fill=F, sw=2), 0, 0) + circ(0, 42, 3.6, fill=A, sw=1.6))
add("lab_dialysis", "Dialysis", "buffer exchange membrane desalting",
    path("M12,30 V112 Q12,122 22,122 H108 Q118,122 118,112 V30", fill=N, stroke=O, sw=3) + path("M13.5,48 V112 Q13.5,120.5 22,120.5 H108 Q116.5,120.5 116.5,112 V48Z", fill=A, stroke=None, fill_opacity=.25)
    + line(20, 30, 110, 30, O, 4) + path("M46,30 Q38,60 46,96 Q64,106 84,96 Q92,60 84,30Z", fill=F2, sw=2.4, stroke_dasharray="6 3") + "".join(circ(x, y, r, fill=D, sw=1.4) for x, y, r in [(58, 56, 7), (72, 72, 8), (56, 82, 6)])
    + "".join(circ(x, y, 2.2, fill=A, sw=.9) for x, y in [(28, 62), (32, 88), (98, 56), (104, 84), (90, 108), (36, 108), (66, 44)]) + rect(48, 108, 34, 7, rx=3.5, fill=F2, sw=2))
add("lab_density_gradient", "Density gradient tube", "ultracentrifugation sucrose gradient fractionation bands",
    path("M22,8 H58 V118 Q58,134 40,134 Q22,134 22,118Z", fill=F, sw=2.6, fill_opacity=.6) + "".join(rect(23.5, y, 33, 26, fill=A, stroke=None, fill_opacity=op) for y, op in [(22, .12), (48, .3), (74, .5), (100, .72)])
    + path("M23.5,126 Q27,132.5 40,132.5 Q53,132.5 56.5,126Z", fill=A, stroke=None) + "".join(rect(23.5, y, 33, 5, fill=D, stroke=O, sw=1) for y in (44, 70, 96)) + line(18, 8, 62, 8, O, 4))
add("lab_fplc", "FPLC purification system", "protein purification chromatography UV fraction",
    box(6, 8, 116, 118, 8) + screen(16, 16, 60, 38, trace([(0, .08), (.15, .1), (.28, .75), (.4, .12), (.55, .1), (.68, .95), (.82, .12), (1, .1)], 20, 20, 52, 30, A, 2), fill=F2)
    + "".join(circ(x, y, 9, fill=D, sw=2) + circ(x, y, 3, fill=F2, sw=1.2) for x, y in [(94, 24), (94, 48)]) + rect(106, 62, 8, 52, rx=2, fill=F2, sw=2) + rect(107.5, 74, 5, 36, fill=A, stroke=None)
    + "".join(rect(18 + 11 * i, 92, 8, 24, rx=3, fill=F2, sw=1.6) + rect(19.5 + 11 * i, 104 - (i % 3) * 3, 5, 11 + (i % 3) * 3, fill=A, stroke=None) for i in range(6))
    + tube("M94,57 Q94,76 60,76 L30,90", 2.6, A, 1.2) + feet(10, 118, 126))
add("lab_gc", "Gas chromatograph", "GC-MS volatile analysis metabolomics",
    box(4, 26, 130, 90, 8) + rect(14, 38, 66, 66, rx=6, fill=F2, sw=2.4) + "".join(circ(47, 71, r, fill=N, stroke=D, sw=2.6) for r in (26, 20, 14)) + tube("M47,45 V30", 3, D, 1.4)
    + screen(90, 36, 34, 26, trace([(0, .1), (.3, .12), (.42, .9), (.52, .15), (.7, .55), (.8, .12), (1, .1)], 93, 39, 28, 20, A, 1.8), fill=F2) + keys(96, 76) + keys(96, 90)
    + rect(20, 8, 12, 18, rx=3, fill=D, sw=2) + rect(56, 8, 12, 18, rx=3, fill=D, sw=2) + feet(8, 130, 116))
add("lab_nmr", "NMR spectrometer", "nuclear magnetic resonance magnet structural biology metabolomics",
    "".join(rect(x, 92, 10, 34, fill=D, sw=2.2) for x in (20, 90)) + path("M14,30 Q14,12 60,12 Q106,12 106,30 V92 Q106,104 60,104 Q14,104 14,92Z", fill=F, sw=2.6)
    + ell(60, 30, 46, 14, fill=F2, sw=2) + rect(53, 2, 14, 28, rx=3, fill=D, sw=2.2) + line(16, 52, 104, 52, O, 1.6, stroke_opacity=.5) + rect(86, 34, 10, 60, rx=3, fill=O, stroke=None, fill_opacity=.09)
    + screen(32, 62, 56, 32, pline([(37, 86), (48, 86), (50, 70), (52, 86), (60, 86), (62, 76), (64, 86), (70, 86), (72, 66), (74, 86), (83, 86)], A, 1.6), fill=F2))
add("lab_xray_diffractometer", "X-ray diffractometer", "crystallography diffraction structure beamline",
    box(4, 20, 148, 96, 8) + rect(14, 30, 112, 60, rx=5, fill=F2, sw=2.2, fill_opacity=.85) + rect(14, 50, 28, 20, rx=3, fill=D, sw=2.2) + line(42, 60, 70, 60, A, 3, stroke_dasharray="5 3")
    + poly([(70, 52), (80, 60), (70, 68), (62, 60)], fill=A, sw=2) + rect(100, 36, 10, 48, rx=2, fill=O, sw=1.6) + "".join(line(80, 60, 99, y, A, 1.4, stroke_dasharray="3 3") for y in (44, 74))
    + keys(20, 104, 4) + screen(100, 96, 40, 14, "", fill=A) + feet(10, 148, 116))
add("lab_cryo_em", "Cryo-electron microscope", "cryoEM TEM single particle structure tomography",
    box(34, 6, 62, 120, 14) + rect(46, 0, 38, 8, rx=3, fill=D, sw=2) + "".join(rect(28, y, 74, 7, rx=3, fill=D, sw=2) for y in (28, 52)) + rect(2, 86, 126, 16, rx=5, fill=F, sw=2.4)
    + box(8, 102, 114, 34, 6) + screen(54, 62, 22, 18, "".join(circ(65 + dx, 71 + dy, 1.8, fill=A, stroke=None) for dx, dy in [(-5, -3), (2, -4), (5, 2), (-3, 4), (0, 0)]), fill=F2) + keys(20, 119, 3) + keys(92, 119, 3)
    + tube("M96,42 Q124,42 124,62 V86", 5, A, 1.6))
add("lab_confocal", "Confocal microscope", "laser scanning confocal fluorescence imaging CLSM",
    box(10, 112, 112, 16, 6) + path("M82,112 V46 Q82,30 66,30 H44 V46 H62 Q68,46 68,54 V112Z", fill=F, sw=2.6) + rect(36, 6, 24, 40, rx=5, fill=F, sw=2.6) + rect(40, 0, 16, 8, rx=2, fill=D, sw=2)
    + path("M40,46 H56 L52,62 H44Z", fill=D, sw=2.4) + rect(20, 76, 52, 7, rx=3, fill=D, sw=2.2) + ell(46, 74, 16, 4, fill=F2, sw=1.8) + line(48, 63, 48, 72, A, 4)
    + box(94, 56, 40, 56, 5) + screen(99, 62, 30, 22, circ(109, 73, 5, fill=A, stroke=None) + circ(120, 72, 3.6, fill=D, stroke=None), fill=O) + keys(101, 98, 3) + tube("M94,66 Q84,62 84,30 Q84,14 60,18", 3.4, A, 1.4))
add("lab_fluorescence_microscope", "Fluorescence microscope", "epifluorescence widefield lamp filter imaging",
    box(14, 108, 92, 18, 6) + path("M76,108 V40 Q76,28 62,28 H40 V46 H58 Q62,46 62,52 V108Z", fill=F, sw=2.6) + box(76, 30, 36, 24, 6) + line(62, 42, 76, 42, A, 5)
    + path("M36,14 H52 V46 H36Z", fill=F, sw=2.4) + rect(30, 4, 28, 10, rx=3, fill=O, sw=1.6) + path("M38,46 H50 L48,60 H40Z", fill=D, sw=2.2) + rect(22, 72, 44, 7, rx=3, fill=D, sw=2.2)
    + path("M40,62 H48 L56,72 H32Z", fill=A, stroke=None, fill_opacity=.7) + knob(69, 88, 7))
add("lab_light_sheet", "Light-sheet microscope", "SPIM whole-organism cleared tissue imaging",
    rect(30, 46, 70, 70, rx=4, fill=F, sw=2.6, fill_opacity=.55) + rect(32, 62, 66, 52, fill=A, stroke=None, fill_opacity=.22)
    + "".join(T(rect(-30, -10, 30, 20, rx=4, fill=D, sw=2.4) + path("M0,-8 L10,-4 V4 L0,8Z", fill=F, sw=2), x, 88, a) for x, a in ((28, 0), (102, 180)))
    + rect(40, 85, 50, 6, fill=A, stroke=None, fill_opacity=.85) + rect(54, 4, 22, 34, rx=5, fill=D, sw=2.4) + path("M58,38 H72 L69,50 H61Z", fill=F, sw=2.2) + ell(65, 88, 13, 16, fill=F2, sw=2.2) + circ(65, 88, 5, fill=D, sw=1.6))
add("lab_objective_lens", "Objective lens", "microscope objective magnification numerical aperture",
    rect(20, 4, 40, 14, rx=2, fill=D, sw=2.4) + rect(14, 18, 52, 42, rx=4, fill=F, sw=2.6) + rect(14, 34, 52, 8, fill=A, stroke=None) + path("M20,60 H60 L52,90 H28Z", fill=F, sw=2.6)
    + rect(30, 90, 20, 12, rx=2, fill=D, sw=2.2) + path("M33,102 Q40,110 47,102Z", fill=F2, sw=2) + "".join(line(24 + 5 * i, 6, 24 + 5 * i, 16, O, 1) for i in range(7)) + line(19, 24, 19, 30, F2, 2.4))
add("lab_slide_scanner", "Slide scanner", "digital pathology whole slide imaging histology",
    box(8, 34, 128, 78, 10) + screen(78, 46, 48, 34, blob(101, 63, 13, 8, .2, 3, ry=10, fill=A, sw=1.2), fill=F2) + rect(16, 56, 54, 9, rx=2, fill=O, stroke=None, fill_opacity=.85)
    + "".join(rect(x, 46, 12, 30, rx=1.5, fill=F2, sw=1.8) + circ(x + 6, 58, 3.6, fill=D, sw=1) for x in (22, 38, 54)) + keys(84, 96, 4) + feet(14, 130, 112))

# ------------------------------------------------------------------ biophysics
add("lab_spr", "Surface plasmon resonance instrument", "SPR binding kinetics affinity kon koff biosensor",
    box(4, 30, 136, 84, 9) + screen(70, 40, 60, 40, trace([(0, .08), (.15, .1), (.22, .45), (.32, .72), (.45, .86), (.55, .88), (.62, .66), (.75, .45), (.9, .3), (1, .24)], 75, 45, 50, 30, A, 2.2), fill=F2)
    + rect(16, 44, 40, 30, rx=4, fill=F2, sw=2.2) + rect(22, 50, 28, 7, fill=D, sw=1.4) + "".join(circ(x, 66, 3.4, fill=A, sw=1.2) for x in (24, 34, 44)) + keys(20, 96, 3) + keys(96, 96, 4) + feet(10, 134, 114))
add("lab_bli", "Biolayer interferometry", "BLI biosensor tips binding affinity kinetics",
    "".join(rect(x - 5, 6, 10, 36, rx=2, fill=D, sw=2) + path("M%s L%s L%s L%sZ" % (P(x - 4, 42), P(x - 2, 82), P(x + 2, 82), P(x + 4, 42)), fill=F, sw=1.8) + rect(x - 2.6, 80, 5.2, 8, fill=A, sw=1.4) for x in (24, 52, 80, 108))
    + rect(6, 0, 120, 10, rx=3, fill=F, sw=2.4) + "".join(liquid_well(x, 70, 22, 40, "flat", .6) for x in (24, 52, 80, 108)) + rect(6, 110, 120, 10, rx=3, fill=F, sw=2.4))
add("lab_itc", "Isothermal titration calorimeter", "ITC binding thermodynamics heat affinity",
    box(8, 40, 64, 86, 8) + ell(40, 72, 20, 22, fill=F2, sw=2.4) + path("M28,72 q12,-10 24,0 v6 q-12,16 -24,0Z", fill=A, stroke=None) + rect(34, 6, 12, 48, rx=3, fill=D, sw=2.2) + line(40, 54, 40, 82, O, 2.6) + keys(24, 112, 3)
    + screen(80, 40, 56, 54, "".join(pline([(x, 48), (x + 2, 48 + d), (x + 5, 48)], A, 1.8) for x, d in zip(range(86, 130, 7), (34, 33, 28, 18, 9, 5, 4))) + line(84, 48, 132, 48, O, 1), fill=F2) + rect(102, 94, 12, 14, fill=D, sw=2) + rect(88, 108, 40, 7, rx=3, fill=D, sw=2))
add("lab_microvolume_spectrophotometer", "Microvolume spectrophotometer", "nucleic acid protein concentration A260 A280",
    path("M10,70 H120 L130,112 H4Z", fill=F, sw=2.6) + path("M34,70 V40 Q34,22 52,22 H94 Q104,22 104,32 V38 H60 Q52,38 52,48 V70Z", fill=F, sw=2.6) + rect(74, 38, 12, 14, fill=D, sw=2)
    + rect(70, 66, 20, 8, rx=2, fill=O, sw=1.4) + circ(80, 61, 5, fill=A, sw=1.8) + screen(20, 84, 40, 18, trace([(0, .2), (.35, .95), (.6, .35), (1, .05)], 24, 88, 32, 10, A, 1.6), fill=F2) + keys(88, 94, 3))
add("lab_cd_spectrometer", "Circular dichroism spectrometer", "CD secondary structure thermal melt polarised light",
    box(4, 40, 144, 72, 9) + rect(52, 50, 26, 30, rx=3, fill=F2, sw=2.2) + rect(56, 62, 18, 16, fill=A, stroke=None) + wave(14, 66, 50, 66, 8, 2, A, 2.4) + wave(80, 66, 108, 66, 4, 2, D, 2.4)
    + rect(108, 52, 28, 28, rx=4, fill=D, sw=2.2) + screen(30, 4, 80, 34, trace([(0, .5), (.2, .9), (.35, .2), (.5, .35), (.62, .22), (.8, .55), (1, .52)], 36, 9, 68, 24, A, 2), fill=F2) + keys(16, 96, 3) + feet(10, 142, 112))
add("lab_dls", "Light scattering instrument", "DLS dynamic light scattering particle size nanoparticle polydispersity",
    box(6, 36, 128, 80, 10) + circ(46, 76, 24, fill=F2, sw=2.4) + rect(40, 62, 12, 28, rx=2, fill=A, sw=1.8, fill_opacity=.6) + line(8, 76, 39, 76, D, 3.4)
    + "".join(line(*pol(46, 76, 10, a), *pol(46, 76, 22, a), D, 1.8, stroke_dasharray="3 3") for a in (-55, -20, 25, 60))
    + screen(80, 48, 46, 34, trace([(0, .05), (.25, .08), (.45, .9), (.65, .08), (1, .05)], 85, 53, 36, 24, A, 2.2), fill=F2) + keys(86, 100, 4) + feet(12, 128, 116))

# ------------------------------------------------------------------ cells and sequencing
add("lab_cell_counter", "Automated cell counter", "count viability trypan blue counting",
    path("M14,30 Q14,18 26,18 H94 Q106,18 106,30 L114,118 Q114,126 106,126 H14 Q6,126 6,118Z", fill=F, sw=2.6) + screen(24, 30, 72, 52, "".join(circ(x, y, 3.6, fill=N, stroke=A, sw=1.8) for x, y in [(38, 44), (54, 56), (70, 42), (80, 62), (44, 68), (66, 70)]) + circ(58, 40, 3.6, fill=D, sw=1) + circ(82, 46, 3.6, fill=D, sw=1), fill=F2)
    + rect(44, 112, 32, 14, fill=O, stroke=None, fill_opacity=.85) + rect(48, 100, 24, 22, rx=2, fill=F2, sw=2) + rect(52, 104, 16, 6, fill=A, sw=1.2))
add("lab_cell_sorter", "Cell sorter", "FACS fluorescence activated sorting droplets instrument",
    box(6, 8, 130, 116, 10) + rect(20, 18, 62, 96, rx=4, fill=F2, sw=2.2) + path("M40,18 H62 L54,40 H48Z", fill=D, sw=2) + "".join(circ(51, y, 3.2, fill=c, sw=1.2) for y, c in [(48, A), (58, D), (68, A)])
    + line(24, 58, 46, 58, A, 3) + carrow(48, 74, 38, 86, 32, 96, A, 2, 5) + carrow(54, 74, 64, 86, 70, 96, D, 2, 5) + "".join(path("M%s h16 v10 q-8,8 -16,0Z" % P(x, 96), fill=c, sw=1.8) for x, c in ((24, A), (62, D)))
    + screen(92, 20, 36, 28, "".join(circ(x, y, 1.8, fill=A, stroke=None) for x, y in [(100, 40), (103, 37), (106, 41), (101, 34), (116, 28), (119, 31), (114, 32)]), fill=F2) + keys(96, 62) + keys(96, 76) + feet(10, 134, 124))
add("lab_mass_cytometer", "Mass cytometer", "metal isotope single cell high-dimensional",
    box(4, 40, 144, 76, 9) + tube("M24,40 V18 H64", 12, F, 2.2) + path("M64,8 L96,18 L64,28Z", fill=D, sw=2.2) + rect(96, 8, 44, 32, rx=4, fill=F, sw=2.4) + "".join(line(x, 40, x, 40 - h, A, 3.6) for x, h in zip(range(104, 136, 7), (14, 26, 9, 20, 12)))
    + screen(20, 54, 52, 34, "".join(circ(x, y, 2, fill=c, stroke=None) for x, y, c in [(30, 78, A), (34, 74, A), (38, 80, A), (52, 64, D), (56, 68, D), (50, 70, D), (62, 80, O), (58, 82, O)]), fill=F2) + keys(90, 70, 4) + keys(90, 88, 4) + feet(10, 146, 116))
add("lab_nanopore_sequencer", "Nanopore sequencer", "long read portable sequencing device USB",
    rect(14, 34, 118, 54, rx=12, fill=F, sw=2.6) + rect(30, 46, 58, 30, rx=4, fill=F2, sw=2.2) + "".join(circ(40 + 10 * i, 54 + 8 * j, 2.6, fill=A, stroke=None) for i in range(5) for j in range(3) if (i + j) % 2 == 0 or j == 1)
    + rect(132, 50, 20, 22, rx=2, fill=D, sw=2.2) + line(152, 61, 168, 61, O, 4) + circ(106, 61, 8, fill=D, sw=2) + wave(30, 18, 96, 18, 8, 2.5, A, 2.4) + rect(20, 80, 106, 5, fill=O, stroke=None, fill_opacity=.13))
add("lab_single_cell_controller", "Single-cell partitioning instrument", "droplet single cell RNA-seq library controller",
    box(8, 40, 120, 80, 12) + rect(24, 22, 88, 20, rx=4, fill=F, sw=2.4) + "".join(rect(x, 26, 10, 12, fill=A, sw=1.4) for x in (32, 48, 64, 80, 96))
    + screen(22, 54, 56, 34, "".join(circ(x, y, 6, fill=F2, stroke=A, sw=1.6) + circ(x, y, 2, fill=D, stroke=None) for x, y in [(34, 66), (50, 76), (66, 64)]), fill=F2) + knob(102, 66, 9) + keys(92, 96, 3) + feet(14, 122, 120))
add("lab_microarray", "Microarray chip", "DNA array genotyping expression profiling spots",
    rect(8, 4, 76, 124, rx=8, fill=F, sw=2.6) + rect(18, 20, 56, 78, rx=3, fill=F2, sw=2)
    + "".join(circ(25 + 10.5 * j, 28 + 10.5 * i, 3.8, fill=[A, D, F2, A, O][(i * 3 + j * 5 + i * j) % 5], sw=1) for i in range(7) for j in range(5)) + rect(26, 106, 40, 10, rx=2, fill=A, sw=1.6))
add("lab_spatial_slide", "Spatial transcriptomics slide", "spatial omics barcoded spots capture tissue section",
    rect(4, 14, 150, 66, rx=6, fill=F, sw=2.6, fill_opacity=.7) + rect(16, 26, 46, 42, fill=F2, sw=2) + blob(39, 47, 17, 9, .16, 5, ry=14, fill=D, sw=1.6)
    + rect(74, 26, 46, 42, fill=F2, sw=2) + "".join(circ(80 + 7 * j + (3.5 if i % 2 else 0), 32 + 6 * i, 2.6, fill=A if (i - 2) ** 2 + (j - 2.5) ** 2 < 6 else F, sw=.8) for i in range(6) for j in range(6)) + rect(128, 26, 18, 42, fill=A, sw=1.8, fill_opacity=.5))

# ------------------------------------------------------------------ culture, mixing, processing
add("lab_shaker_incubator", "Shaking incubator", "bacterial culture flask orbital shaking 37C",
    box(4, 6, 132, 118, 9) + rect(14, 16, 112, 80, rx=6, fill=F2, sw=2.4) + line(18, 84, 122, 84, O, 4)
    + "".join(path("M%s h10 v14 l14,24 q2,6 -4,6 h-30 q-6,0 -4,-6 l14,-24Z" % P(x, 36), fill=F, sw=2.2) + path("M%s H%s L%s q2,6 -4,6 h-30 q-6,0 -4,-6Z" % (P(x - 7, 62), n(x + 17), P(x + 24, 74)), fill=A, stroke=None) for x in (37, 93))
    + screen(20, 102, 34, 14, text("37", 37, 109, 8, A), fill=F2) + keys(96, 109, 3) + feet(10, 130, 124))
add("lab_orbital_shaker", "Orbital shaker", "plate shaking mixing platform",
    box(12, 68, 120, 40, 8) + knob(44, 88, 7) + knob(100, 88, 7) + rect(6, 46, 132, 14, rx=4, fill=D, sw=2.4) + rect(30, 60, 12, 8, fill=O, sw=1) + rect(102, 60, 12, 8, fill=O, sw=1)
    + path("M34,26 H110 L116,46 H28Z", fill=F, sw=2.2, fill_opacity=.6) + carrow(52, 14, 74, -2, 96, 14, A, 2.6, 7) + carrow(92, 20, 72, 28, 54, 22, A, 2.2, 6) + feet(16, 128, 108))
add("lab_rocker", "Rocking platform", "rocker blot incubation gentle mixing",
    path("M54,96 L72,68 L90,96Z", fill=D, sw=2.4) + box(20, 96, 104, 26, 6) + knob(100, 109, 6) + T(rect(-68, -10, 136, 14, rx=4, fill=F, sw=2.6) + rect(-44, -30, 88, 20, rx=3, fill=F2, sw=2.2) + rect(-41, -21, 82, 8, fill=A, stroke=None), 72, 64, -10) + carrow(6, 56, 2, 76, 12, 94, O, 2.4, 6))
add("lab_tube_rotator", "Tube rotator", "end-over-end mixing immunoprecipitation rotation",
    box(6, 112, 116, 18, 6) + rect(54, 60, 20, 52, fill=F, sw=2.4) + circ(64, 56, 36, fill=F, sw=2.6) + circ(64, 56, 7, fill=D, sw=2)
    + "".join(T(path("M-7,-20 H7 V6 L2,18 Q0,20 -2,18 L-7,6Z", fill=F2, sw=2) + path("M-5,-2 H5 V6 L1,16 H-1 L-5,6Z", fill=A, stroke=None) + rect(-9, -26, 18, 7, rx=2, fill=D, sw=1.8), *pol(64, 56, 34, a), a + 90) for a in range(-90, 270, 60)))
add("lab_heat_block", "Heat block", "dry bath incubator denaturation tubes",
    path("M10,56 H126 L134,108 H2Z", fill=F, sw=2.6) + rect(22, 40, 92, 20, rx=3, fill=D, sw=2.4) + "".join(path("M%s h14 v12 l-4,16 q-3,4 -6,0 l-4,-16Z" % P(x, 24), fill=F2, sw=2) + rect(x - 1, 18, 16, 7, rx=2, fill=A, sw=1.6) for x in (30, 52, 74, 96))
    + screen(28, 76, 42, 20, text("95", 49, 86, 11, A), fill=F2) + knob(98, 86, 9) + feet(6, 130, 108))
add("lab_sonicator", "Sonicator", "ultrasonic probe cell lysis DNA shearing chromatin",
    box(4, 30, 60, 78, 7) + screen(12, 40, 44, 22, wave(16, 51, 52, 51, 6, 3, A, 1.8), fill=F2) + knob(22, 84, 7) + knob(46, 84, 7) + rect(84, 4, 30, 40, rx=6, fill=D, sw=2.4) + path("M94,44 H104 L102,96 H96Z", fill=F, sw=2.2)
    + tube("M64,46 Q76,46 76,24 Q76,14 84,14", 3, O, 1) + path("M80,76 H118 V118 Q118,128 99,128 Q80,128 80,118Z", fill=F, sw=2.4, fill_opacity=.55) + path("M81.5,92 H116.5 V118 Q116,126.5 99,126.5 Q82,126.5 81.5,118Z", fill=A, stroke=None, fill_opacity=.6)
    + "".join(path("M%s q%s,6 0,12" % (P(x, 92), d), fill=N, stroke=O, sw=1.6) for x, d in [(90, -4), (86, -6), (108, 4), (112, 6)]))
add("lab_homogenizer", "Bead-beating homogeniser", "tissue lysis bead mill disruption",
    box(14, 56, 108, 72, 16) + path("M24,56 Q24,20 68,20 Q112,20 112,56Z", fill=F2, sw=2.6, fill_opacity=.7) + "".join(T(path("M-8,-18 H8 V8 Q8,18 0,18 Q-8,18 -8,8Z", fill=F, sw=2) + rect(-10, -24, 20, 7, rx=2, fill=D, sw=1.8) + "".join(circ(x, y, 2.6, fill=A, stroke=None) for x, y in [(-3, 8), (3, 11), (0, 3), (-4, -2), (4, 1)]), x, 46, a) for x, a in ((48, -22), (88, 22)))
    + screen(32, 82, 42, 20, "", fill=A) + knob(98, 92, 9) + keys(34, 114, 4) + feet(18, 118, 128))
add("lab_rotavap", "Rotary evaporator", "rotavap solvent removal chemistry concentration",
    rect(4, 122, 136, 10, rx=3, fill=F, sw=2.4) + rect(64, 30, 10, 92, fill=F, sw=2.4) + box(50, 40, 40, 26, 6) + tube("M50,54 L32,74", 9, F, 2) + circ(28, 86, 22, fill=F, sw=2.6, fill_opacity=.6) + path("M8,90 A20,20 0 0 0 48,90Z", fill=A, stroke=None)
    + path("M6,96 H56 L50,122 H12Z", fill=D, sw=2.4) + tube("M90,48 Q104,40 104,22", 8, F, 2) + rect(96, 4, 22, 58, rx=10, fill=F, sw=2.4, fill_opacity=.6) + stroke("M100,14 q7,-5 14,0 q-7,6 -14,10 q7,-5 14,0 q-7,6 -14,10 q7,-5 14,0 q-7,6 -14,10", O, 1.6)
    + circ(108, 86, 16, fill=F, sw=2.4, fill_opacity=.6) + path("M94,90 A14,14 0 0 0 122,90Z", fill=A, stroke=None, fill_opacity=.6) + line(108, 62, 108, 70, O, 3))
add("lab_lyophilizer", "Freeze dryer (lyophiliser)", "lyophilisation drying vacuum",
    box(6, 66, 104, 62, 8) + path("M26,66 V16 Q26,4 58,4 Q90,4 90,16 V66Z", fill=F, sw=2.6, fill_opacity=.55) + "".join(line(30, y, 86, y, O, 2.6) for y in (28, 48))
    + "".join(rect(x, y - 13, 10, 13, rx=2, fill=F2, sw=1.6) + rect(x + 1.5, y - 6, 7, 5, fill=A, stroke=None) for y in (27, 47) for x in (36, 52, 68)) + screen(18, 80, 46, 20, text("-50", 41, 90, 10, A), fill=F2) + keys(78, 90, 3) + keys(20, 114, 2) + feet(10, 106, 128))
add("lab_autoclave", "Autoclave", "steam sterilisation decontamination",
    box(8, 10, 114, 116, 12) + circ(65, 70, 40, fill=F2, sw=2.6) + circ(65, 70, 30, fill=F, sw=2) + rect(100, 64, 16, 12, rx=3, fill=D, sw=2) + "".join(circ(*pol(65, 70, 35, a), 2.4, fill=O, stroke=None) for a in range(0, 360, 45))
    + circ(30, 24, 7, fill=F2, sw=2) + line(30, 24, 34, 20, A, 2) + screen(48, 16, 36, 14, "", fill=A) + keys(96, 24, 2) + wave(56, 8, 56, -16, 4, 1.5, O, 2) + wave(76, 8, 76, -16, 4, 1.5, O, 2) + feet(14, 116, 126))
add("lab_fume_hood", "Fume hood", "chemical hood ventilation safety cabinet",
    rect(34, 2, 62, 16, fill=F, sw=2.4) + box(6, 18, 118, 116, 6) + rect(16, 28, 98, 66, fill=F2, sw=2.4) + rect(16, 28, 98, 28, fill=A, stroke=O, sw=2, fill_opacity=.3) + line(48, 56, 82, 56, O, 4)
    + path("M30,94 V82 l8,-10 V64 h6 v8 l8,10 v12Z", fill=D, sw=1.8) + rect(72, 72, 18, 22, fill=F, sw=1.8) + rect(73.5, 82, 15, 10.5, fill=A, stroke=None) + rect(10, 96, 110, 8, fill=D, sw=2) + keys(20, 119, 3) + rect(74, 112, 40, 14, rx=2, fill=F2, sw=1.8) + line(86, 119, 102, 119, O, 2.6))
add("lab_anaerobic_chamber", "Anaerobic chamber (glove box)", "glovebox oxygen-free gut bacteria culture",
    path("M6,88 L22,20 H134 L150,88Z", fill=F2, sw=2.6, fill_opacity=.6) + rect(6, 88, 144, 18, rx=4, fill=F, sw=2.6) + "".join(circ(x, 60, 17, fill=D, sw=2.6) + ell(x, 60, 9, 11, fill=O, stroke=None, fill_opacity=.3) for x in (54, 102))
    + "".join(rect(x, 106, 9, 26, fill=F, sw=2.2) for x in (16, 131)) + rect(150, 60, 20, 30, rx=4, fill=F, sw=2.4) + "".join(ell(x, 38, 9, 4.5, fill=A, sw=1.6) for x in (44, 116)))
add("lab_co2_cylinder", "Gas cylinder", "CO2 nitrogen oxygen tank compressed gas regulator",
    path("M18,48 Q18,30 36,28 H44 Q62,30 62,48 V132 Q62,138 56,138 H24 Q18,138 18,132Z", fill=D, sw=2.6) + rect(33, 16, 14, 13, fill=F, sw=2.2) + rect(26, 8, 28, 9, rx=3, fill=F, sw=2.2) + tube("M54,13 H74", 6, F, 2) + circ(82, 18, 12, fill=F2, sw=2.4) + line(82, 18, 88, 12, A, 2.4)
    + rect(19.4, 66, 41.2, 36, fill=F2, sw=1.8) + text("CO2", 40, 84, 11) + line(24, 46, 24, 128, F2, 3, stroke_opacity=.7))
add("lab_water_purifier", "Water purification system", "ultrapure deionised water dispenser",
    box(6, 16, 66, 110, 9) + screen(18, 28, 42, 26, text("18", 39, 41, 12, A), fill=F2) + keys(24, 70, 3) + rect(18, 84, 42, 30, rx=4, fill=F2, sw=2) + rect(20, 96, 38, 16, fill=A, stroke=None, fill_opacity=.55)
    + tube("M72,40 H100 V56", 7, F, 2) + path("M92,56 H108 L104,70 H96Z", fill=D, sw=2) + path("M94,86 h12 v12 l12,22 q2,6 -4,6 h-28 q-6,0 -4,-6 l12,-22Z", fill=F, sw=2.4, fill_opacity=.6) + path("M90,113 H110 L117,121 q1,4 -4,4 H87 q-5,0 -4,-4Z", fill=A, stroke=None)
    + path("M100,73 q4,5 0,8 q-4,-3 0,-8Z", fill=A, sw=1.2) + feet(10, 68, 126))
add("lab_vacuum_pump", "Vacuum pump", "aspirator suction diaphragm pump",
    box(14, 52, 84, 56, 14) + "".join(line(x, 60, x, 100, O, 2, stroke_opacity=.45) for x in (30, 40, 50, 60)) + rect(68, 26, 24, 28, rx=4, fill=D, sw=2.4) + circ(80, 82, 13, fill=F2, sw=2.4) + line(80, 82, 87, 75, A, 2.6)
    + tube("M68,34 H20 V14", 7, A, 2) + tube("M92,34 H118 V14", 7, D, 2) + rect(6, 108, 100, 10, rx=3, fill=D, sw=2.2))
add("lab_peristaltic_pump", "Peristaltic pump", "tubing perfusion flow roller pump",
    box(10, 14, 108, 106, 10) + circ(64, 56, 30, fill=F2, sw=2.6) + "".join(circ(*pol(64, 56, 19, a), 7, fill=D, sw=2) for a in (-90, 30, 150)) + circ(64, 56, 7, fill=D, sw=1.8)
    + tube("M0,100 Q26,104 30,66 Q34,20 64,20 Q96,20 98,66 Q102,104 130,100", 6, A, 2) + keys(48, 106, 4) + feet(16, 112, 120))
add("lab_syringe_pump", "Syringe pump", "infusion microfluidics controlled flow",
    box(4, 54, 152, 52, 8) + rect(30, 26, 74, 24, rx=4, fill=F2, sw=2.4) + rect(32, 30, 48, 16, fill=A, stroke=None) + "".join(line(x, 26, x, 32, O, 1.2) for x in range(40, 100, 8)) + rect(104, 34, 24, 8, fill=F, sw=2) + rect(128, 18, 9, 36, rx=2, fill=D, sw=2.2)
    + tube("M30,38 H6", 4, F, 1.6) + screen(16, 66, 46, 28, text("5UL", 39, 80, 10, A), fill=F2) + keys(84, 80, 5, 13, 3.4) + feet(10, 150, 106))
add("lab_plate_washer", "Plate washer", "ELISA washing manifold automation",
    box(6, 70, 128, 50, 9) + rect(20, 56, 100, 14, rx=3, fill=F2, sw=2.2) + "".join(line(x, 56, x, 70, O, 1.2) for x in range(30, 120, 10)) + rect(20, 8, 100, 14, rx=4, fill=D, sw=2.4)
    + "".join(rect(x - 2, 22, 4, 26, fill=F, sw=1.6) + circ(x, 53, 2.4, fill=A, stroke=None) for x in range(30, 120, 12)) + screen(20, 84, 46, 22, "", fill=A) + keys(84, 95, 4) + tube("M6,100 H-14 V128", 5, A, 1.8) + feet(12, 130, 120))
add("lab_liquid_handler", "Liquid handling robot", "automation pipetting workstation robotics HTS",
    rect(6, 112, 148, 16, rx=4, fill=F, sw=2.6) + rect(10, 8, 9, 104, fill=F, sw=2.4) + rect(141, 8, 9, 104, fill=F, sw=2.4) + rect(10, 8, 140, 14, rx=4, fill=F, sw=2.4) + box(58, 20, 46, 30, 5)
    + "".join(rect(x, 50, 6, 18, fill=D, sw=1.6) + path("M%s h6 l-2,16 h-2Z" % P(x, 68), fill=F2, sw=1.4) + rect(x + 2, 77, 2, 7, fill=A, stroke=None) for x in range(62, 100, 10))
    + "".join(rect(x, 96, 34, 16, rx=2, fill=F2, sw=2) + "".join(circ(x + 6 + 7.5 * i, 101, 2.4, fill=A, sw=.8) for i in range(4)) for x in (24, 66, 108)))
add("lab_colony_picker", "Colony picker", "automation bacterial colonies library screening",
    ell(60, 100, 56, 22, fill=F, sw=2.6) + ell(60, 96, 48, 17, fill=D, sw=1.8, fill_opacity=.55) + "".join(circ(x, y, 3.8, fill=F2, sw=1.4) for x, y in [(34, 96), (48, 104), (58, 90), (76, 100), (90, 92), (66, 108), (42, 88)]) + circ(60, 90, 3.8, fill=A, sw=1.4)
    + rect(52, 4, 16, 36, rx=4, fill=F, sw=2.4) + path("M54,40 H66 L63,62 H57Z", fill=D, sw=2.2) + line(60, 62, 60, 84, O, 2.6) + rect(14, 6, 100, 9, rx=3, fill=F, sw=2.2))
add("lab_electroporator", "Electroporator", "electroporation nucleofection transfection pulse cuvette",
    box(4, 40, 88, 76, 9) + screen(14, 50, 68, 28, pline([(20, 70), (30, 70), (30, 57), (46, 57), (46, 70), (56, 70), (56, 57), (72, 57), (72, 70), (76, 70)], A, 2), fill=F2) + keys(24, 98, 4, 16, 4)
    + rect(108, 56, 34, 60, rx=5, fill=D, sw=2.4) + path("M114,22 H136 V70 H114Z", fill=F, sw=2.2, fill_opacity=.7) + rect(116, 44, 18, 24, fill=A, stroke=None) + rect(110, 10, 30, 12, rx=3, fill=F, sw=2.2) + line(114, 46, 114, 68, O, 3.6) + line(136, 46, 136, 68, O, 3.6)
    + path("M129,26 L119,46 h8 l-4,16 l13,-22 h-8 l4,-14Z", fill=D, sw=1.6) + tube("M92,100 H108", 4, O, 1) + feet(8, 88, 116))
add("lab_uv_transilluminator", "Gel imager", "gel documentation UV transilluminator DNA bands",
    box(8, 6, 116, 76, 10) + rect(50, 82, 32, 14, fill=O, sw=1.6) + box(2, 96, 128, 34, 6) + rect(18, 92, 96, 14, rx=2, fill=A, sw=2)
    + screen(22, 16, 88, 56, "".join(rect(x, y, 10, 3.6, rx=1.6, fill=A, stroke=None, fill_opacity=op) for x, y, op in [(30, 26, 1), (30, 40, .6), (30, 58, .9), (48, 30, .9), (48, 50, 1), (66, 36, 1), (84, 30, .5), (84, 46, 1), (84, 62, .7), (96, 36, .9)]), fill=O) + keys(20, 118, 3) + keys(92, 118, 3))
add("lab_blot_transfer", "Western blot transfer stack", "electroblot membrane sandwich PVDF nitrocellulose",
    "".join(path("M20,%s H112 L128,%s H36Z" % (n(y), n(y + 14)), fill=c, sw=2.2) + path("M36,%s H128 V%s H36Z M20,%s L36,%s V%s L20,%sZ" % (n(y + 14), n(y + 22), n(y), n(y + 14), n(y + 22), n(y + 8)), fill=c, sw=2.2) for y, c in [(78, F), (64, D), (50, A), (36, F2), (22, D), (8, F)])
    + text("+", 8, 92, 14, O, 3) + text("-", 8, 14, 14, O, 3))
add("lab_power_supply", "Electrophoresis power supply", "voltage current gel running",
    box(4, 26, 132, 80, 9) + screen(16, 38, 60, 26, text("120V", 46, 51, 13, A), fill=F2) + knob(98, 52, 9) + knob(120, 52, 7) + keys(20, 84, 3, 14, 4) + circ(96, 86, 6, fill=A, sw=2) + circ(116, 86, 6, fill=O, sw=2)
    + tube("M96,92 Q92,124 60,122", 3, A, 1.4) + tube("M116,92 Q116,134 62,130", 3, D, 1.4) + feet(10, 132, 106))

# ------------------------------------------------------------------ histology and small tools
add("lab_microtome", "Microtome", "histology sectioning paraffin ribbon FFPE",
    box(10, 80, 104, 46, 8) + rect(74, 36, 30, 46, rx=5, fill=F, sw=2.6) + circ(118, 66, 24, fill=N, stroke=O, sw=9) + circ(118, 66, 24, fill=N, stroke=D, sw=4) + line(118, 66, 118, 42, O, 4) + circ(118, 40, 5, fill=D, sw=2)
    + rect(58, 40, 18, 24, rx=2, fill=F2, sw=2.2) + rect(56, 44, 8, 16, fill=D, sw=1.6) + poly([(38, 80), (52, 56), (56, 60), (48, 80)], fill=F, sw=2.2) + path("M52,56 Q34,48 24,62 Q14,74 2,66", fill=N, stroke=A, sw=7) + feet(14, 110, 126))
add("lab_cryostat", "Cryostat", "frozen section cryosectioning histology OCT",
    box(6, 46, 120, 84, 9) + path("M18,46 L34,14 H106 L122,46Z", fill=F2, sw=2.6, fill_opacity=.7) + rect(52, 22, 20, 20, fill=D, sw=2) + poly([(62, 42), (80, 42), (72, 52)], fill=F, sw=2) + circ(112, 72, 10, fill=N, stroke=D, sw=4)
    + screen(20, 62, 46, 22, text("-20", 43, 73, 11, A), fill=F2) + keys(26, 104, 4) + spark(92, 104, 9, A, 6, 2) + feet(10, 122, 130))
add("lab_pipette_controller", "Pipette controller", "pipet aid serological pipettor pipette gun",
    path("M28,18 Q28,8 46,8 H74 Q92,8 92,22 Q92,34 80,36 L70,38 L62,86 Q60,94 50,94 H38 Q30,92 32,82 L40,42 L28,36Z", fill=F, sw=2.6) + rect(68, 46, 8, 12, rx=3, fill=D, sw=2) + rect(64, 62, 8, 12, rx=3, fill=A, sw=2)
    + rect(36, 92, 18, 14, rx=3, fill=D, sw=2.2) + path("M41,106 H49 V150 L46,164 H44 L41,150Z", fill=F2, sw=2) + rect(42.4, 124, 5.2, 24, fill=A, stroke=None) + screen(46, 16, 30, 13, "", fill=A))
add("lab_repeater_pipette", "Repeater pipette", "dispenser repetitive pipetting multi-dispense",
    rect(30, 6, 20, 16, rx=4, fill=D, sw=2.4) + path("M22,22 H58 L54,78 H26Z", fill=F, sw=2.6) + screen(29, 32, 22, 18, "", fill=A) + rect(58, 30, 9, 34, rx=4, fill=D, sw=2)
    + rect(30, 78, 20, 52, rx=3, fill=F2, sw=2.4) + rect(32, 96, 16, 32, fill=A, stroke=None, fill_opacity=.7) + "".join(line(30, y, 37, y, O, 1.3) for y in range(88, 126, 8)) + path("M36,130 H44 L41,148 H39Z", fill=F, sw=2))
add("lab_pipette_tip_box", "Tip box", "pipette tips rack sterile",
    "".join(path("M%s h8 l-2,26 h-4Z" % P(x, 14), fill=F2, sw=1.8) for x in range(16, 116, 14)) + rect(8, 34, 116, 12, rx=3, fill=D, sw=2.4) + path("M10,46 H122 L118,82 Q118,88 112,88 H20 Q14,88 14,82Z", fill=F, sw=2.6, fill_opacity=.85)
    + rect(30, 62, 72, 12, rx=3, fill=A, sw=1.8, fill_opacity=.6))
add("lab_sharps_container", "Sharps container", "needle disposal waste safety",
    path("M16,40 H86 L80,120 Q80,126 74,126 H28 Q22,126 22,120Z", fill=D, sw=2.6) + rect(10, 26, 82, 16, rx=4, fill=F, sw=2.4) + rect(30, 14, 42, 12, rx=3, fill=F, sw=2.2) + rect(40, 17, 22, 5, fill=O, stroke=None)
    + rect(32, 66, 38, 34, rx=4, fill=F2, sw=2) + T(line(0, 0, 14, 0, O, 2) + rect(14, -5, 20, 10, rx=2, fill=A, sw=1.8) + line(34, -8, 34, 8, O, 3), 38, 94, -42))
add("lab_sealing_film", "Sealing film", "laboratory film seal flask wrap",
    path("M16,40 H76 V96 H16Z", fill=F, sw=0 if False else 2.4) + ell(16, 68, 12, 28, fill=F, sw=2.4) + ell(76, 68, 12, 28, fill=F2, sw=2.4) + ell(76, 68, 4.5, 11, fill=D, sw=2) + path("M16,96 Q44,108 70,96 H112 L106,120 H10Z", fill=A, sw=2.2, fill_opacity=.45))
add("lab_weighing_boat", "Weigh boat and spatula", "powder weighing reagent",
    path("M8,40 H92 L78,72 H22Z", fill=F, sw=2.6) + path("M30,62 Q40,46 50,52 Q60,42 72,62Z", fill=F2, sw=2) + tube("M66,56 L112,18", 5, D, 2) + path("M58,62 L68,50 L74,58 L64,68Z", fill=D, sw=2.2))
add("lab_volumetric_flask", "Volumetric flask", "calibrated flask solution preparation",
    path("M32,8 H48 V66 Q76,78 76,104 Q76,126 54,128 H26 Q4,126 4,104 Q4,78 32,66Z", fill=F, sw=2.6, fill_opacity=.6) + path("M5.5,104 Q6,86 24,76 Q40,70 56,76 Q74,86 74.5,104 Q74,124.5 54,126.5 H26 Q6,124.5 5.5,104Z", fill=A, stroke=None, fill_opacity=.75)
    + line(32, 42, 48, 42, O, 2) + rect(28, 0, 24, 10, rx=3, fill=D, sw=2.2) + line(14, 94, 18, 84, F2, 3))
add("lab_burette", "Burette and flask", "titration volumetric analysis",
    rect(8, 150, 84, 9, rx=3, fill=D, sw=2.2) + rect(14, 4, 7, 146, fill=D, sw=2) + rect(20, 30, 28, 7, fill=D, sw=1.8) + rect(46, 6, 16, 84, fill=F, sw=2.4, fill_opacity=.6) + rect(48, 30, 12, 58, fill=A, stroke=None)
    + "".join(line(46, y, 53, y, O, 1.2) for y in range(16, 86, 8)) + rect(40, 92, 28, 7, rx=3, fill=D, sw=2) + path("M51,99 H57 L55,108 H53Z", fill=F, sw=1.6) + circ(54, 114, 2.4, fill=A, sw=1)
    + path("M46,120 h16 v8 l16,18 q2,5 -4,5 h-40 q-6,0 -4,-5 l16,-18Z", fill=F, sw=2.4, fill_opacity=.6) + path("M38,140 H70 L76,146 q2,4 -3,4 H35 q-5,0 -3,-4Z", fill=A, stroke=None))
add("lab_cryobox", "Cryostorage box", "freezer box vials sample storage biobank",
    path("M10,48 L34,24 H136 L112,48Z", fill=F, sw=2.4) + rect(10, 48, 102, 60, rx=3, fill=F, sw=2.6) + path("M112,48 L136,24 V84 L112,108Z", fill=F, sw=2.6) + path("M112,48 L136,24 V84 L112,108Z", fill=O, stroke=None, fill_opacity=.12)
    + "".join(ell(30 + 20 * i + 6 * (2 - j), 28.5 + 7.5 * j, 6.4, 3.2, fill=A if (i + j) % 3 else D, sw=1.4) for j in range(3) for i in range(5)) + rect(30, 70, 62, 22, rx=3, fill=F2, sw=2) + text("-80", 61, 81, 11))
add("lab_dry_shipper", "Cell shipper (cryogenic)", "liquid nitrogen dry shipper cold chain cell therapy transport",
    path("M22,40 Q22,28 34,28 H86 Q98,28 98,40 V122 Q98,130 90,130 H30 Q22,130 22,122Z", fill=F, sw=2.6) + rect(40, 14, 40, 14, rx=4, fill=D, sw=2.4) + rect(50, 4, 20, 10, rx=4, fill=D, sw=2.2) + "".join(line(22, y, 98, y, O, 1.8, stroke_opacity=.5) for y in (46, 112))
    + rect(36, 58, 48, 42, rx=4, fill=F2, sw=2) + "".join(line(*pol(60, 79, 4, a), *pol(60, 79, 15, a), A, 3) for a in range(0, 360, 60)) + tube("M22,58 Q6,58 6,78 Q6,96 22,96", 5, D, 2) + tube("M98,58 Q114,58 114,78 Q114,96 98,96", 5, D, 2))
add("lab_bioprinter", "3D bioprinter", "bioprinting tissue engineering bioink",
    rect(6, 118, 128, 16, rx=4, fill=F, sw=2.6) + rect(12, 10, 9, 108, fill=F, sw=2.4) + rect(119, 10, 9, 108, fill=F, sw=2.4) + rect(12, 30, 116, 9, fill=D, sw=2.2) + rect(54, 16, 32, 46, rx=5, fill=F, sw=2.6) + rect(60, 22, 20, 32, fill=A, sw=1.6)
    + path("M62,62 H78 L72,82 H68Z", fill=D, sw=2.2) + line(70, 82, 70, 92, A, 3) + "".join(rect(40 + 4 * i, 108 - 8 * i, 60 - 8 * i, 7, rx=3.5, fill=A, sw=1.6) for i in range(3)))

L.save()
