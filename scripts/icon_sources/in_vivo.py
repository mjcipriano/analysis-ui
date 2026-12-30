"""Animal studies: routes of administration, procedures, imaging, housing and
behaviour assays (writes backend/analysis_ui/icons/in_vivo.json).

The mouse is the library's own "Mouse (side view)" drawing from
organisms.json. Slots: fill = the animal, accent = its pink parts,
detail = what is given or measured, fill2 = equipment."""
import math, random

from kit import *

L = lib.Lib("Animal studies & dosing", 55, "in_vivo.json")
add = fitter(L, fill="#ECE7E1", accent="#F2A7A0", detail="#5B8DEF", fill2="#DCE6F2")
FUR = "#ECE7E1"


def M(x=70, y=40, w=140, **kw):
    """The side-view mouse; at the defaults drawing coordinates are its own:
    nose (129, 52), eye (114, 46), ear (100, 26), back (70, 21), belly y 68, rump x 22, tail x 8."""
    return mouse(x, y, w, **kw)


def syr(tx, ty, ang, s=1.0, liquid=D):
    return syringe(tx, ty, ang, s, liquid=liquid, body_=F2, needle=15)


def drop(x, y, r=4, fill=D):
    return path("M%s C%s %s %s Z" % (P(x, y - r * 1.8), P(x + r * .5, y - r * .9, x + r, y - r * .4, x + r, y), P(x + r, y + r * 1.3, x - r, y + r * 1.3, x - r, y), P(x - r, y - r * .4, x - r * .5, y - r * .9, x, y - r * 1.8)), fill=fill, sw=1.6)


def site(x, y):
    """A small ring marking the injection site."""
    return circ(x, y, 5.5, fill=N, stroke=D, sw=2.4, stroke_dasharray="3 2.4")


# ------------------------------------------------------------------ routes
for id, name, kw, tip, ang in [
        ("vivo_inject_iv", "Intravenous injection (tail vein)", "IV i.v. tail vein mouse administration dosing route", (10, 50), -122),
        ("vivo_inject_ip", "Intraperitoneal injection", "IP i.p. abdomen mouse administration dosing route", (58, 63), 112),
        ("vivo_inject_sc", "Subcutaneous injection", "SC s.c. under skin mouse administration dosing route", (62, 24), -38),
        ("vivo_inject_im", "Intramuscular injection", "IM i.m. leg muscle mouse vaccination administration route", (40, 52), -118),
        ("vivo_inject_id", "Intradermal injection", "ID i.d. skin mouse vaccination administration route", (46, 28), -162),
        ("vivo_inject_intracranial", "Intracranial injection", "i.c. brain stereotactic mouse orthotopic glioma administration route", (105, 31), -90),
        ("vivo_inject_intrathecal", "Intrathecal injection", "i.t. spinal cord CSF mouse administration route", (42, 27), -100),
        ("vivo_inject_retroorbital", "Retro-orbital injection", "eye venous sinus mouse administration route", (116, 43), -52),
        ("vivo_inject_footpad", "Footpad injection", "paw hind foot immunisation lymph node mouse administration route", (40, 70), 120),
        ("vivo_inject_intratracheal", "Intratracheal instillation", "airway lung trachea mouse administration route", (103, 60), 62)]:
    extra = M(70, 40) + (ell(40, 69, 8, 3.6, fill=A, sw=2) if id == "vivo_inject_footpad" else "")
    add(id, name, kw, extra + site(*tip) + syr(tip[0], tip[1], ang, .9))

add("vivo_inject_intravitreal", "Intravitreal injection (eye)", "ocular eyeball retina administration route ophthalmology",
    circ(50, 54, 38, fill=F, sw=2.6) + path("M82,34 C98,44 98,64 82,74 C88,62 88,46 82,34Z", fill=F2, sw=2.2, fill_opacity=.8) + ell(80, 54, 5.5, 13, fill=A, sw=2)
    + path("M14,44 C2,46 2,62 14,64", fill=N, stroke=O, sw=5) + circ(46, 56, 10, fill=D, stroke=None, fill_opacity=.45) + syr(46, 54, -112, 1.15),
    fill="#F4F7FB", accent="#8C6BB1")

tumor = blob(52, 25, 13, 9, .12, 4, ry=11, fill=D, sw=2.4)
add("vivo_inject_intratumoral", "Intratumoural injection", "intratumoral i.t. tumour oncolytic virus mouse administration route",
    M() + tumor + syr(52, 24, -105, .9, F2), detail="#D97B8E", fill2="#5B8DEF")

add("vivo_intranasal", "Intranasal administration", "i.n. nose drops mouse vaccine airway route",
    M() + drop(137, 47, 3.4) + drop(143, 58, 2.6)
    + T(path("M0,0 L5,-9 L8,-34 L-8,-34 L-5,-9Z", fill=F2, sw=2) + path("M-4,-10 L4,-10 L1,-2 L-1,-2Z", fill=D, stroke=None) + rect(-10, -52, 20, 18, rx=4, fill=D, sw=2), 133, 40, 36))

add("vivo_oral_water", "Oral dosing in drinking water", "ad libitum water bottle p.o. mouse doxycycline administration route",
    M(62, 52, 124) + T(rect(-14, -46, 28, 48, rx=8, fill=F2, sw=2.4) + rect(-12, -26, 24, 26, rx=6, fill=D, stroke=None, fill_opacity=.75)
                       + path("M-7,2 L7,2 L4,12 L-4,12Z", fill=F2, sw=2) + path("M-2.6,12 L2.6,12 L2,26 L-2,26Z", fill=O, sw=1.5), 137, 34, 36) + drop(122, 62, 3))

pellet = lambda x, y, a: g(rect(-8, -4, 16, 8, rx=4, fill=D, sw=1.8), "translate(%s %s) rotate(%s)" % (x, y, a))
add("vivo_diet", "Special diet (food pellets)", "chow high-fat diet HFD feeding mouse nutrition",
    M(62, 42, 124) + pellet(134, 61, -20) + pellet(148, 62, 25) + pellet(140, 52, 10) + path("M122,66 H164 L158,80 H128Z", fill=F2, sw=2.4), detail="#C98F4F")

add("vivo_topical", "Topical application", "skin cream gel ointment mouse dermal route",
    M() + path("M44,26 Q66,18 86,25 Q66,32 44,26Z", fill=D, sw=2) + T(rect(-7, -40, 14, 30, rx=3, fill=F2, sw=2.2) + path("M-4,-10 L4,-10 L1.6,0 L-1.6,0Z", fill=O, sw=1) + rect(-9, -46, 18, 7, rx=2, fill=D, sw=2), 72, 20, 30))

mist = "".join(circ(x, y, r, fill=D, stroke=None, fill_opacity=.55) for x, y, r in [(30, 22, 3), (44, 16, 2.2), (58, 24, 3.4), (76, 14, 2.4), (94, 20, 3), (112, 26, 2.2), (124, 16, 3), (36, 34, 2), (138, 34, 2.6), (18, 40, 2.4), (130, 46, 2), (84, 28, 1.8)])
add("vivo_inhalation", "Inhalation exposure chamber", "aerosol nebuliser smoke exposure lung mouse route",
    rect(6, 4, 142, 94, rx=10, fill=F2, sw=2.6, fill_opacity=.55) + tube("M146,30 H164 V8", 8, F2, 2) + mist + M(72, 66, 112))

cap = lambda x, y, a: T(rect(-2.6, -34, 5.2, 34, rx=1.5, fill=F2, sw=1.8) + rect(-1.2, -18, 2.4, 17, fill=D, stroke=None), x, y, a)
add("vivo_blood_tail", "Tail vein blood sampling", "bleed capillary collection pharmacokinetics PK mouse sample",
    M() + drop(8, 62, 4) + cap(5, 76, 48), detail="#D1495B")
add("vivo_blood_submandibular", "Submandibular bleed", "cheek blood sampling lancet mouse collection",
    M() + drop(102, 72, 4.2) + drop(108, 84, 3) + T(poly([(0, 0), (-3, -10), (-3, -30), (3, -30), (3, -10)], fill=F2, sw=1.8), 104, 60, 120), detail="#D1495B")
add("vivo_tail_snip", "Tail clip genotyping", "genotype biopsy PCR mouse DNA sample",
    M() + line(2, 34, 24, 56, O, 3.4) + line(2, 56, 24, 34, O, 3.4) + circ(27, 30, 4.6, fill=N, sw=2.6) + circ(27, 62, 4.6, fill=N, sw=2.6) + helix(34, 92, 96, amp=8, period=28, c1=D, c2=F2))
add("vivo_ear_tag", "Ear tagged mouse", "identification ear punch mouse colony",
    M() + rect(100, 12, 10, 16, rx=2.5, fill=D, sw=2) + circ(105, 17, 2, fill=F2, sw=1.2), detail="#E9B44C")

# ------------------------------------------------------------------ tumour models, imaging, treatments
lump = lambda x, y, r: blob(x, y, r, 9, .12, 6, ry=r * .85, fill=D, sw=2.4)
add("vivo_tumor_caliper", "Tumour measurement with calipers", "tumour volume caliper growth xenograft syngeneic mouse",
    M() + lump(54, 22, 14) + path("M32,-12 H84 V-4 H76 L71,16 L68,28 L68,-4 H40 L40,28 L37,16 L32,-4Z", fill=F2, sw=2.2) + "".join(line(x, -12, x, -8, O, 1.1) for x in range(38, 82, 6)), detail="#D97B8E")
add("vivo_orthotopic_tumor", "Orthotopic tumour model", "tumour in organ of origin mouse cancer model",
    M() + ell(66, 48, 24, 14, fill=F2, sw=2, fill_opacity=.9) + lump(74, 47, 9) + circ(76, 47, 16, fill=N, stroke=D, sw=2, stroke_dasharray="3 3"), detail="#C9485F", fill2="#E8A28C")
add("vivo_metastasis", "Metastatic mouse model", "metastases lung liver dissemination cancer mouse",
    M() + lump(48, 30, 11) + lump(72, 48, 5) + lump(90, 54, 4) + lump(66, 34, 3.4) + lump(84, 40, 3) + carrow(48, 18, 70, 2, 92, 30, O, 2.4, 7), detail="#C9485F")
add("vivo_tumor_free", "Tumour regression (responder)", "complete response remission cured mouse therapy",
    M() + circ(52, 26, 12, fill=N, stroke=D, sw=2.4, stroke_dasharray="4 3") + circ(52, 6, 11, fill=D, sw=2.2) + stroke("M46,6 l4.5,5 L58,1", F2, 3.4), detail="#6FAE7B", fill2="#FFFFFF")

glow = lambda x, y, r: circ(x, y, r, fill=D, stroke=None, fill_opacity=.5) + circ(x, y, r * .66, fill=F2, stroke=None, fill_opacity=.85) + circ(x, y, r * .34, fill=A, stroke=None)
add("vivo_imaging_bioluminescence", "In vivo bioluminescence imaging", "BLI luciferase optical imaging tumour burden heat map",
    rect(2, 2, 92, 150, rx=10, fill=O, sw=2) + mouse_top(48, 77, 136, fill=F, acc=F) + glow(48, 66, 18) + glow(38, 100, 8)
    + rect(102, 24, 11, 36, fill=A, stroke=None) + rect(102, 60, 11, 36, fill=F2, stroke=None) + rect(102, 96, 11, 36, fill=D, stroke=None) + rect(102, 24, 11, 108, rx=2, fill=N, sw=2.2),
    fill="#D9D9E3", accent="#D1495B", detail="#4F7FD1", fill2="#F2C94C")
add("vivo_imaging_fluorescence", "In vivo fluorescence imaging", "optical imaging biodistribution NIR dye mouse",
    M() + circ(58, 46, 14, fill=D, stroke=None, fill_opacity=.45) + circ(58, 46, 7, fill=D, stroke=None) + path("M40,-16 H76 L70,-4 H46Z", fill=F2, sw=2.2) + "".join(line(58 + dx * .4, 0, 58 + dx, 20, D, 2.6, stroke_dasharray="4 3") for dx in (-16, 0, 16)),
    detail="#4CB56A")
trefoil = lambda x, y, r: circ(x, y, r, fill=D, sw=2.4) + "".join(path("M%s L%s A%s %s 0 0 1 %s Z" % (P(x, y), P(*pol(x, y, r * .82, a - 30)), n(r * .82), n(r * .82), P(*pol(x, y, r * .82, a + 30))), fill=O, stroke=None) for a in (-90, 30, 150)) + circ(x, y, r * .24, fill=D, stroke=None) + circ(x, y, r * .13, fill=O, stroke=None)
add("vivo_irradiation", "Irradiated mouse", "irradiation radiation X-ray gamma conditioning bone marrow transplant",
    M() + trefoil(64, -8, 16) + "".join(wave(x, 10, x2, 24, 2.2, 2, D, 2.6) for x, x2 in [(50, 40), (64, 64), (78, 88)]), detail="#F2C94C")
add("vivo_anesthesia", "Anaesthetised mouse", "isoflurane anesthesia anaesthesia nose cone surgery sleep",
    M() + tube("M150,56 H172 Q184,56 184,72", 9, F2, 2) + path("M122,44 L150,48 V66 L122,62 Q116,53 122,44Z", fill=F2, sw=2.4, fill_opacity=.85) + text("Z", 128, 22, 14, O, 3) + text("Z", 141, 8, 10, O, 2.4))
add("vivo_surgery", "Survival surgery", "operation incision scalpel implantation mouse",
    M() + path("M46,44 Q62,38 80,44", fill=N, stroke=D, sw=3) + "".join(line(x, 38, x + 2, 49, O, 2) for x in (52, 62, 72))
    + T(rect(-3.5, -44, 7, 32, rx=3, fill=F2, sw=2) + path("M-3,-12 L3,-12 L4,2 Q-1,-1 -3,-12Z", fill=F2, sw=1.8), 82, 40, 40), detail="#D1495B")
add("vivo_osmotic_pump", "Implanted osmotic pump", "minipump continuous infusion subcutaneous delivery mouse",
    M() + rect(42, 34, 38, 15, rx=7.5, fill=D, sw=2.4) + rect(72, 36, 6, 11, rx=2, fill=F2, sw=1.6) + stroke("M42,42 Q32,44 30,56", O, 2.4) + drop(29, 62, 2.6, D))
add("vivo_fiber_implant", "Optogenetics fibre implant", "optogenetic light stimulation implant brain mouse neuroscience",
    M() + rect(100, 17, 13, 9, rx=2, fill=F2, sw=2) + line(106.5, 26, 107, 40, D, 3.4) + tube("M106.5,17 C104,-2 130,4 134,-12", 3, D, 1.6) + "".join(line(*pol(107, 40, 4, a), *pol(107, 40, 10, a), D, 2) for a in (20, 90, 160)), detail="#4F7FD1")
add("vivo_electrode_implant", "Electrode implant (EEG)", "electrophysiology recording brain implant mouse seizure",
    M() + rect(94, 16, 22, 10, rx=2.5, fill=F2, sw=2) + "".join(line(x, 26, x, 35, O, 2) for x in (99, 105, 111)) + "".join(line(x, 10, x, 16, O, 2) for x in (99, 105, 111))
    + pline([(100, 4), (112, 4), (118, -8), (124, 12), (130, -2), (136, 8), (142, -10), (148, 6), (154, 2), (166, 2)], D, 2.4))
add("vivo_cranial_window", "Cranial window imaging", "two-photon intravital microscopy brain mouse objective",
    M() + ell(104, 33, 12, 5, fill=F2, sw=2.2) + path("M88,-14 H120 V-4 L112,18 H96 L88,-4Z", fill=F2, sw=2.4) + rect(90, -28, 28, 14, rx=3, fill=F2, sw=2.4) + path("M97,19 L111,19 L104,31Z", fill=D, stroke=None, fill_opacity=.8), detail="#4F7FD1")
add("vivo_stereotaxic", "Stereotaxic frame", "stereotactic brain injection coordinates neuroscience mouse head holder",
    rect(2, 92, 176, 12, rx=4, fill=F2, sw=2.4) + M(70, 54, 130) + rect(150, 6, 9, 86, rx=2, fill=F2, sw=2.2) + "".join(line(159, y, 164, y, O, 1.4) for y in range(12, 88, 7))
    + rect(96, 8, 62, 8, rx=2, fill=F2, sw=2) + rect(96, 2, 14, 30, rx=3, fill=D, sw=2) + line(103, 32, 103, 44, O, 2.4)
    + path("M130,62 L150,56 V68Z", fill=F2, sw=2) + rect(142, 72, 8, 20, fill=F2, sw=2))
add("vivo_weighing", "Body weight monitoring", "weigh scale balance mouse toxicity weight loss",
    rect(14, 72, 130, 9, rx=3, fill=F2, sw=2.4) + path("M28,81 H130 L140,112 H18Z", fill=F2, sw=2.4) + screen(54, 88, 50, 18, text("22G", 79, 97, 10, D), fill=F2) + M(78, 46, 108))
add("vivo_necropsy", "Organ harvest", "necropsy dissection tissues biodistribution collection mouse",
    M(64, 40, 128) + carrow(96, 62, 130, 70, 134, 92, O, 2.4, 7) + ell(134, 108, 30, 12, fill=F2, sw=2.4)
    + path("M116,104 q10,-12 20,-2 q-8,8 -20,2Z", fill=D, sw=1.8) + ell(146, 104, 7, 5, fill=A, sw=1.8) + ell(132, 111, 5, 3.4, fill=D, sw=1.6), detail="#B85A4C")

# ------------------------------------------------------------------ strains and states
def badge_dna(x, y):
    return circ(x, y, 20, fill=F2, sw=2.4) + helix(x - 14, y, x + 14, amp=6, period=20, c1=D, c2=A, w=2.4)


add("vivo_mouse_knockout", "Knockout mouse", "KO gene deletion genetically engineered GEMM",
    M() + circ(32, 2, 19, fill=F2, sw=2.4) + helix(19, 2, 45, amp=6, period=19, c1=D, c2=D, w=2.2) + stroke("M20,-10 L44,14 M44,-10 L20,14", O, 3.4), detail="#8FA8D8")
add("vivo_mouse_transgenic", "Transgenic mouse", "genetically modified knock-in GEMM reporter", M() + badge_dna(32, 2))
add("vivo_mouse_humanized", "Humanised mouse", "humanized immune system PDX xenograft NSG",
    M() + circ(32, 2, 20, fill=F2, sw=2.4) + circ(32, -7, 5.4, fill=D, sw=2) + path("M22,15 Q22,0 32,0 Q42,0 42,15Z", fill=D, sw=2))
add("vivo_mouse_nude", "Nude mouse (immunodeficient)", "athymic hairless immunocompromised NSG xenograft host",
    M() + stroke("M54,30 q4,-4 8,0 M70,32 q4,-4 8,0 M86,40 q3,-3 6,0", O, 1.6, stroke_opacity=.55), fill="#F6CFC4", accent="#E8938A")
add("vivo_mouse_germfree", "Germ-free isolator", "gnotobiotic sterile microbiome mouse bubble",
    path("M8,104 C-6,30 40,6 84,6 S174,30 160,104Z", fill=F2, sw=2.6, fill_opacity=.6) + rect(2, 104, 164, 10, rx=4, fill=F2, sw=2.4)
    + circ(36, 48, 11, fill=D, sw=2.4) + circ(36, 48, 5, fill=F2, sw=1.8) + M(92, 76, 100) + stroke("M54,22 Q84,12 116,20", F, 3.4))
add("vivo_mouse_microbiota", "Gut microbiota transfer (mouse)", "faecal microbiota transplant FMT gnotobiotic colonisation",
    M() + "".join(g(rect(-6, -2.8, 12, 5.6, rx=2.8, fill=D, sw=1.3), "translate(%s %s) rotate(%s)" % (x, y, a)) for x, y, a in [(48, 46, 30), (62, 54, -20), (76, 46, 60), (58, 38, -50), (80, 58, 10)])
    + circ(68, 48, 24, fill=N, stroke=O, sw=1.8, stroke_dasharray="4 3"), detail="#6FAE7B")
add("vivo_mouse_obese", "Obese mouse", "diet-induced obesity DIO metabolic ob/ob diabetes",
    tube("M26,66 C6,72 4,52 14,46", 5, A, 2) + ell(70, 50, 52, 40, fill=F) + ell(104, 22, 9, 10, fill=F) + ell(104, 23, 4.6, 5.6, fill=A, stroke=None)
    + path("M100,30 C120,30 136,48 138,58 C132,70 116,72 104,68Z", fill=F) + circ(122, 50, 2.6, fill=O, stroke=None) + circ(137, 59, 3.4, fill=A, sw=1.8)
    + ell(52, 90, 10, 4, fill=A, sw=2) + ell(94, 90, 10, 4, fill=A, sw=2))
add("vivo_mouse_aged", "Aged mouse", "ageing aging old mouse senescence lifespan",
    M() + stroke("M108,36 q6,-4 12,-1", O, 2.4) + stroke("M50,28 l8,6 M62,24 l8,7 M42,38 l7,5", D, 2.4) + text("Z", 126, 18, 9, O, 2), detail="#A8ADB8")
add("vivo_mouse_pregnant", "Pregnant mouse", "timed mating gestation embryo dam",
    M() + ell(66, 54, 26, 13, fill=A, sw=2, fill_opacity=.45) + "".join(circ(x, 54, 6.4, fill=D, sw=1.6) for x in (52, 66, 80)), detail="#F6D7B0")
add("vivo_mating", "Breeding pair", "mating cross male female colony genetics mouse",
    M(52, 46, 96) + mouse(170, 46, 96, flip=True, fill=D, acc=A) + text("X", 111, 45, 14, O, 3.4), detail="#C9BBAA")
add("vivo_treatment_groups", "Treatment groups", "cohorts arms randomisation vehicle drug comparison mice",
    M(52, 16, 90) + M(52, 60, 90, fill=D) + M(52, 104, 90, fill=F2) + "".join(circ(114, y, 9, fill=c, sw=2.2) for y, c in ((16, F), (60, D), (104, F2))), detail="#A9C4EE", fill2="#F6D49A")
add("vivo_dosing_schedule", "In vivo dosing timeline", "study design schedule days injections timeline experiment",
    M(34, 26, 56) + line(10, 82, 186, 82, O, 3) + head(196, 82, 0, 10) + "".join(line(x, 76, x, 88, O, 2.4) for x in range(20, 190, 24))
    + "".join(syr(x, 72, -90, .62) for x in (68, 116, 164)) + text("D0", 20, 98, 9) + text("D7", 68, 98, 9) + text("D14", 116, 98, 9) + text("D21", 164, 98, 9))

# ------------------------------------------------------------------ housing and behaviour
bars_ = "".join(line(x, 14, x, 52, O, 1.6, stroke_opacity=.7) for x in range(20, 136, 10))
add("vivo_cage", "Mouse cage", "housing home cage vivarium animal facility",
    path("M14,52 H142 L134,100 H22Z", fill=F2, sw=2.6, fill_opacity=.75) + path("M20,86 Q50,78 80,86 T137,84 L134,100 H22Z", fill=D, stroke=None, fill_opacity=.7)
    + M(72, 72, 70) + rect(10, 12, 136, 6, rx=3, fill=F2, sw=2.2) + bars_ + rect(12, 49, 132, 7, rx=3, fill=F2, sw=2.2)
    + T(rect(-7, -20, 14, 24, rx=4, fill=F2, sw=2) + rect(-5.5, -10, 11, 13, rx=3, fill=A, stroke=None, fill_opacity=.6) + rect(-1.6, 4, 3.2, 10, fill=O, sw=1), 122, 32, 26), detail="#E5CFA0", accent="#A8C8F0")
add("vivo_metabolic_cage", "Metabolic cage", "urine faeces collection energy expenditure indirect calorimetry",
    path("M24,10 H112 V70 L84,100 H52 L24,70Z", fill=F2, sw=2.6, fill_opacity=.6) + M(68, 44, 72) + "".join(line(x, 66, x + 6, 66, O, 2.4) for x in range(28, 108, 11))
    + path("M58,100 H78 V132 Q68,140 58,132Z", fill=F2, sw=2.2) + path("M58,116 H78 V132 Q68,140 58,132Z", fill=D, stroke=None) + drop(68, 88, 3.2), detail="#F2C94C")

trail = lambda pts: curve(pts, D, 2.6, stroke_dasharray="5 3.4")
add("behav_open_field", "Open field test", "locomotion anxiety arena behaviour exploration",
    rect(6, 6, 128, 128, rx=8, fill=F2, sw=2.8) + rect(36, 36, 68, 68, fill=N, stroke=O, sw=1.6, stroke_dasharray="5 4")
    + trail([(20, 118), (24, 80), (16, 40), (44, 18), (92, 22), (118, 46), (96, 66), (62, 58), (54, 88), (84, 112), (108, 100)]) + mouse_top(112, 100, 34, rot=40, fill=F, acc=A))
add("behav_morris_water_maze", "Morris water maze", "spatial learning memory hippocampus swim platform behaviour",
    circ(70, 70, 64, fill=F2, sw=3) + circ(70, 70, 55, fill=D, sw=1.8, fill_opacity=.45) + line(70, 15, 70, 125, O, 1.3, stroke_dasharray="4 4") + line(15, 70, 125, 70, O, 1.3, stroke_dasharray="4 4")
    + circ(94, 44, 10, fill=F2, sw=2.2) + trail([(34, 100), (30, 70), (48, 40), (60, 66), (44, 90), (70, 104), (100, 86), (96, 52)]) + mouse_top(34, 104, 30, rot=30, fill=F, acc=A), detail="#4F7FD1", fill2="#E4EDF6")
arm = lambda a, w=26, l=60: T(rect(0, -w / 2, l, w, rx=3, fill=F2, sw=2.4), 70, 70, a)
armfill = lambda a, w=26, l=60: T(rect(-2, -w / 2 + 1.4, l - 1.4, w - 2.8, fill=F2, stroke=None), 70, 70, a)
add("behav_elevated_plus_maze", "Elevated plus maze", "anxiety open closed arms behaviour EPM",
    "".join(arm(a) for a in (0, 90, 180, 270)) + "".join(armfill(a) for a in (0, 90, 180, 270))
    + "".join(T(rect(16, -13, 44, 5, fill=D, sw=1.8) + rect(16, 8, 44, 5, fill=D, sw=1.8), 70, 70, a) for a in (90, 270)) + mouse_top(98, 70, 30, rot=90, fill=F, acc=A), detail="#8FA8D8")
add("behav_y_maze", "Y maze", "spontaneous alternation working memory behaviour",
    "".join(arm(a, 24, 62) for a in (-90, 30, 150)) + "".join(armfill(a, 24, 62) for a in (-90, 30, 150)) + mouse_top(70, 38, 32, fill=F, acc=A)
    + text("A", 70, 16, 10, D) + text("B", 113, 95, 10, D) + text("C", 27, 95, 10, D))
add("behav_t_maze", "T maze", "choice alternation reward learning behaviour",
    path("M6,10 H134 V46 H87 V134 H53 V46 H6Z", fill=F2, sw=2.8) + mouse_top(70, 96, 36, fill=F, acc=A) + circ(20, 28, 7, fill=D, sw=2) + carrow(70, 62, 70, 28, 36, 28, O, 2, 6, "4 3"), detail="#E9B44C")
add("behav_radial_arm_maze", "Radial arm maze", "spatial working memory behaviour eight arm",
    "".join(T(rect(16, -8, 52, 16, rx=3, fill=F2, sw=2.2), 70, 70, a) for a in range(0, 360, 45)) + poly(regpts(70, 70, 25, 8, -67.5), fill=F2, sw=2.4)
    + "".join(circ(*pol(70, 70, 60, a), 3.4, fill=D, sw=1.4) for a in (0, 135, 270, 315)) + mouse_top(70, 70, 26, fill=F, acc=A), detail="#E9B44C")
add("behav_barnes_maze", "Barnes maze", "spatial memory escape hole circular platform behaviour",
    circ(70, 70, 64, fill=F2, sw=2.8) + "".join(circ(*pol(70, 70, 54, a), 6.4, fill=O, sw=1.4) for a in range(30, 360, 30)) + circ(*pol(70, 70, 54, 0), 6.8, fill=D, sw=2.4)
    + trail([(70, 70), (56, 46), (86, 32), (106, 52), (118, 68)]) + mouse_top(68, 82, 34, rot=-20, fill=F, acc=A), detail="#E07A5F")
add("behav_rotarod", "Rotarod", "motor coordination balance behaviour rotating rod",
    rect(12, 112, 140, 12, rx=4, fill=F2, sw=2.4) + rect(18, 36, 10, 76, fill=F2, sw=2.4) + rect(136, 36, 10, 76, fill=F2, sw=2.4)
    + rect(24, 66, 116, 26, rx=12, fill=D, sw=2.6) + "".join(line(x, 68, x, 90, O, 1.3, stroke_opacity=.45) for x in range(40, 130, 12)) + M(82, 46, 80) + carrow(64, 100, 82, 112, 100, 100, O, 2.4, 7))
add("behav_novel_object", "Novel object recognition", "memory exploration behaviour NOR",
    rect(6, 6, 128, 128, rx=8, fill=F2, sw=2.8) + rect(24, 26, 28, 28, rx=4, fill=D, sw=2.4) + star(102, 40, 20, A, 5, .5, 2.4) + mouse_top(74, 96, 46, rot=38, fill=F, acc=F), accent="#E07A5F")
add("behav_fear_conditioning", "Fear conditioning chamber", "freezing shock associative memory behaviour amygdala",
    rect(8, 6, 124, 126, rx=6, fill=F2, sw=2.8, fill_opacity=.6) + M(68, 88, 80) + "".join(line(x, 108, x, 126, O, 3) for x in range(18, 128, 11)) + line(10, 108, 130, 108, O, 3)
    + path("M86,20 L70,48 H82 L74,70 L102,36 H88 L98,20Z", fill=D, sw=2.2) + path("M22,22 h10 l12,-9 v30 l-12,-9 h-10Z", fill=F, sw=2.2) + stroke("M50,19 q7,9 0,18 M56,14 q12,14 0,28", O, 2.2), detail="#F2C94C")
add("behav_three_chamber", "Three-chamber social test", "sociability social interaction autism behaviour",
    rect(6, 14, 168, 92, rx=5, fill=F2, sw=2.8) + "".join(line(x, 14, x, 46, O, 4) + line(x, 74, x, 106, O, 4) for x in (62, 118))
    + circ(32, 60, 22, fill=N, sw=2.4, stroke_dasharray="4 3.4") + circ(148, 60, 22, fill=N, sw=2.4, stroke_dasharray="4 3.4")
    + mouse_top(148, 60, 36, fill=D, acc=A) + mouse_top(90, 62, 44, rot=80, fill=F, acc=A), detail="#C9BBAA")
add("behav_operant_box", "Operant conditioning box", "lever press reward Skinner self-administration behaviour",
    rect(8, 6, 128, 124, rx=6, fill=F2, sw=2.8, fill_opacity=.6) + circ(112, 30, 9, fill=D, sw=2.4) + "".join(line(*pol(112, 30, 12, a), *pol(112, 30, 17, a), O, 2) for a in range(0, 360, 60))
    + rect(112, 62, 24, 8, rx=2, fill=A, sw=2.2) + rect(116, 88, 20, 18, rx=3, fill=F2, sw=2.2) + circ(126, 100, 3.4, fill=D, sw=1.4) + M(64, 96, 88) + "".join(line(x, 116, x, 128, O, 2.6) for x in range(18, 130, 12)) + line(10, 116, 134, 116, O, 2.6), detail="#F2C94C", accent="#E8938A")
add("behav_treadmill", "Treadmill", "exercise endurance running test mouse",
    M(78, 46, 108) + rect(14, 80, 140, 24, rx=12, fill=F2, sw=2.8) + circ(28, 92, 6, fill=D, sw=2) + circ(140, 92, 6, fill=D, sw=2)
    + "".join(line(x, 80, x - 6, 86, O, 1.8) for x in range(46, 130, 14)) + arrow(108, 116, 58, 116, O, 2.6, 8))
add("behav_running_wheel", "Running wheel", "voluntary exercise activity circadian mouse",
    circ(70, 70, 62, fill=F2, sw=3, fill_opacity=.5) + circ(70, 70, 50, fill=N, sw=2) + "".join(line(70, 70, *pol(70, 70, 60, a), O, 1.6, stroke_opacity=.6) for a in range(15, 375, 45))
    + circ(70, 70, 7, fill=D, sw=2.2) + M(70, 98, 74) + rect(62, 130, 16, 10, fill=F2, sw=2.2) + carrow(118, 14, 146, 34, 142, 70, O, 2.4, 7))
add("behav_grip_strength", "Grip strength test", "neuromuscular strength force meter muscle function",
    M(58, 36, 100) + line(108, 44, 108, 66, O, 3.4) + line(96, 56, 108, 56, O, 3.4) + rect(108, 48, 26, 16, rx=4, fill=F2, sw=2.4) + rect(134, 36, 38, 40, rx=6, fill=F2, sw=2.4)
    + screen(140, 44, 26, 14, text("1N", 153, 51, 8, D), fill=F2) + arrow(30, 80, 6, 80, D, 3.4, 9))
add("behav_von_frey", "Von Frey test", "mechanical pain sensitivity allodynia filament paw",
    M(78, 30, 110) + "".join(line(x, 58, x, 66, O, 2.6) for x in range(14, 152, 10)) + line(10, 62, 154, 62, O, 2.4)
    + stroke("M52,104 C54,88 44,78 50,56", O, 2.6) + rect(44, 102, 16, 30, rx=4, fill=D, sw=2.4) + spark(72, 66, 8, A, 6, 2), accent="#D1495B")
add("behav_hot_plate", "Hot plate test", "thermal nociception pain analgesia",
    M(76, 34, 110) + rect(14, 58, 128, 14, rx=3, fill=D, sw=2.6) + rect(22, 72, 112, 26, rx=5, fill=F2, sw=2.6) + circ(44, 85, 5, fill=F, sw=2) + screen(92, 77, 32, 16, text("55", 108, 85, 9, D), fill=F2)
    + "".join(wave(x, 56, x, 42, 2.4, 1.2, D, 2.4) for x in (20, 140)), detail="#E07A5F", accent="#F2A7A0")

L.save()
