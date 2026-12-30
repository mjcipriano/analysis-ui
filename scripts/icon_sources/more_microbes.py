"""More bacteria, viruses, fungi and parasites (added to microbes.json by microbes.py).

Slots: fill = the body, accent = its inner markings, detail = a second
structure (flagella base, host part, spores), fill2 = pale interiors."""
import math, random

from kit import *
from lib import blobpts

DEEP = "#4E8A72"


def rod(cx, cy, ln, w, ang=0, c=F, sw=2.5):
    return T(rect(-ln / 2, -w / 2, ln, w, rx=w / 2, fill=c, sw=sw), cx, cy, ang)


def dna(x, y, s=1.0, c=A, w=3):
    return T(stroke("M-20,0 q5,-12 10,0 q5,12 10,-2 q5,-12 10,0 q5,12 10,2", c, w), x, y, 0, s)


def flag(x, y, ln=44, ang=0, amp=5, c=O, w=2.2):
    pts = [(ln * i / 24, amp * math.sin(2 * math.pi * i / 10) * min(1, i / 4)) for i in range(25)]
    return T(stroke(smooth(pts, closed=False), c, w), x, y, ang)


def env_spikes(cx, cy, r, k, ln, c=D, knob=4):
    return "".join(line(*pol(cx, cy, r - 2, a), *pol(cx, cy, r + ln, a), O, 2.2) + circ(*pol(cx, cy, r + ln + knob * .6, a), knob, fill=c, sw=1.8) for a in [360 * i / k for i in range(k)])


def hexa(cx, cy, r, c=F, op=1.0):
    hx = regpts(cx, cy, r, 6); tr = regpts(cx, cy, r * .5, 3)
    s = poly(hx, fill=c, sw=2.4, fill_opacity=op) + poly(tr, fill=N, sw=1.6, stroke_opacity=.55)
    for i, t in enumerate(tr):
        for k in (-1, 0, 1):
            s += line(*t, *hx[(2 * i + k) % 6], O, 1.6, stroke_opacity=.55)
    return s


def build(L):
    add = fitter(L, fill=TEAL, accent=DEEP, detail=CORAL, fill2=YELLOW, outline=SLATE)
    # ---------------------------------------------------------------- bacterial envelopes and structures
    def envelope(negative):
        s = ""
        def bilayer(y):
            return "".join(line(x, y + 4, x, y + 22, O, 1.5) + circ(x, y + 2, 4.4, fill=F, sw=1.4) + circ(x, y + 24, 4.4, fill=F, sw=1.4) for x in range(8, 150, 10))
        mesh = lambda y0, rows: "".join(line(4, y0 + 9 * i, 148, y0 + 9 * i, D, 4.4) for i in range(rows)) + "".join(line(x + (5 if i % 2 else 0), y0 + 9 * i, x + (5 if i % 2 else 0), y0 + 9 * i + 9, D, 2.4) for i in range(rows - 1) for x in range(10, 146, 14))
        if negative:
            s += bilayer(14) + "".join(wave_v(x, 16, -6) for x in range(10, 150, 17))
            s += mesh(60, 2) + bilayer(88)
            s += "".join(rect(x, 10, 16, 36, rx=8, fill=F2, sw=2) for x in (30, 108))
        else:
            s += mesh(8, 7) + bilayer(84) + "".join(line(x, 2, x, 80, A, 2.6) + "".join(circ(x, 2 + 9 * k, 3.4, fill=A, sw=1.2) for k in range(3)) for x in (26, 82, 122))
        return s + rect(62, (88 if negative else 82), 24, 32, rx=10, fill=A, sw=2.2)

    def wave_v(x, y, h):
        return pline([(x, y), (x - 3, y - 5), (x + 3, y - 10), (x - 2, y - 15), (x + 1, y - 20)], O, 2)

    add("microbe_envelope_gram_negative", "Gram-negative cell envelope", "outer membrane LPS peptidoglycan periplasm porin lipopolysaccharide", envelope(True))
    add("microbe_envelope_gram_positive", "Gram-positive cell envelope", "thick peptidoglycan cell wall teichoic acid membrane", envelope(False))
    body_ = lambda x, y, ln=80, w=36: rect(x - ln / 2, y - w / 2, ln, w, rx=w / 2, sw=2.6)
    add("microbe_capsule", "Encapsulated bacterium", "polysaccharide capsule virulence pneumococcus Klebsiella vaccine",
        rect(4, 4, 122, 76, rx=38, fill=F2, sw=2.2, stroke_dasharray="6 4", fill_opacity=.55) + body_(65, 42, 86, 42) + dna(65, 42, 1.2))
    add("microbe_peritrichous", "Peritrichous bacterium", "flagella all around motile swarming Proteus",
        "".join(flag(x, y, 32, a, 4) for x, y, a in [(46, 46, -130), (70, 44, -90), (96, 46, -55), (108, 60, 0), (96, 76, 55), (70, 78, 90), (46, 76, 130), (34, 60, 180)]) + body_(71, 61, 76, 36) + dna(71, 61))
    add("microbe_mycobacterium", "Mycobacterium", "tuberculosis TB acid-fast waxy mycolic acid cell wall",
        T(rect(-58, -20, 116, 40, rx=20, fill=D, sw=2.6) + rect(-50, -13, 100, 26, rx=13, fill=F, sw=2.2) + "".join(circ(x, y, 4.6, fill=F2, sw=1.6) for x, y in [(-32, -2), (-8, 3), (20, -3), (38, 2)]), 66, 44, -24),
        fill="#E7A6B4", detail="#B9527A")
    add("microbe_dividing", "Dividing bacterium", "binary fission septum cytokinesis FtsZ replication",
        path("M24,12 H52 C64,12 66,24 72,24 C78,24 80,12 92,12 H120 C152,12 152,60 120,60 H92 C80,60 78,48 72,48 C66,48 64,60 52,60 H24 C-8,60 -8,12 24,12Z", fill=F, sw=2.8) + line(72, 26, 72, 46, D, 3.4, stroke_dasharray="4 4") + dna(36, 36) + dna(108, 36))
    add("microbe_endospore", "Sporulating bacterium", "endospore sporulation Bacillus Clostridium difficile dormant",
        body_(66, 38, 120, 48) + ell(96, 38, 22, 18, fill=F2, sw=2.4) + ell(96, 38, 13, 10, fill=D, sw=2) + dna(42, 38, 1.1))
    add("microbe_conjugation", "Bacterial conjugation", "horizontal gene transfer pilus plasmid F factor resistance",
        body_(42, 36, 76, 40) + body_(150, 70, 76, 40) + tube("M76,48 L118,60", 10, F, 2.2) + circ(34, 36, 11, fill=N, stroke=D, sw=4) + circ(152, 70, 11, fill=N, stroke=D, sw=4) + stroke("M46,38 C70,48 100,50 140,70", D, 2.6, stroke_dasharray="4 3"))
    add("microbe_transduction", "Transduction", "phage mediated gene transfer horizontal",
        body_(96, 82, 96, 42) + dna(100, 82, 1.2) + T(poly(regpts(0, 0, 17, 6), fill=F2, sw=2.4) + rect(-4, 17, 8, 18, fill=F2, sw=2) + pline([(-4, 35), (-14, 42), (-16, 52)], O, 2) + pline([(4, 35), (14, 42), (16, 52)], O, 2) + dna(0, 0, .5, D, 3.4), 30, 30, -38) + carrow(46, 46, 62, 48, 68, 62, O, 2.6, 8))
    add("microbe_toxin_secretion", "Toxin-secreting bacterium", "exotoxin virulence factor secretion endotoxin",
        body_(48, 46, 78, 42) + dna(46, 46) + "".join(poly(starpts(x, y, r, r * .55, 6), fill=D, sw=1.6) for x, y, r in [(106, 22, 9), (124, 44, 11), (108, 70, 8), (138, 70, 7), (136, 18, 6)]) + arrow(92, 46, 104, 46, O, 2.6, 7))
    add("microbe_secretion_system", "Type III secretion system", "injectisome needle effector host cell Salmonella Yersinia",
        path("M4,4 H140 V30 H4Z", fill=F, sw=2.6) + rect(58, 20, 28, 22, rx=5, fill=A, sw=2.4) + rect(66, 42, 12, 46, fill=A, sw=2.2) + "".join(line(66, y, 78, y - 4, O, 1.4) for y in range(52, 90, 9))
        + path("M4,90 H140 V126 H4Z", fill=F2, sw=2.6) + "".join(circ(x, y, 4.4, fill=D, sw=1.4) for x, y in [(72, 56), (72, 74), (68, 100), (86, 108), (56, 112), (98, 98)]), fill2="#F6D7B0")
    add("microbe_persister", "Persister / resistant bacterium", "antibiotic resistance AMR tolerance shield superbug",
        body_(54, 44, 92, 46) + dna(52, 44, 1.2) + circ(52, 26, 7, fill=N, stroke=D, sw=3) + path("M108,18 L134,28 V46 C134,64 122,74 108,80 C94,74 82,64 82,46 V28Z", fill=F2, sw=2.8) + text("R", 108, 46, 24, O, 4.4))
    add("microbe_outer_membrane_vesicles", "Outer membrane vesicles", "OMV bacterial extracellular vesicles",
        body_(44, 50, 74, 44) + dna(42, 50) + "".join(circ(x, y, r, fill=F, sw=2.4) + circ(x, y, r * .4, fill=D, stroke=None) for x, y, r in [(92, 34, 9), (110, 58, 11), (90, 72, 6), (118, 26, 7), (132, 46, 5)]))
    # ---------------------------------------------------------------- viruses
    add("virus_hpv", "Papillomavirus", "HPV non-enveloped icosahedral capsid L1 oncogenic vaccine",
        circ(60, 60, 46, fill=F, sw=2.6) + "".join(circ(*pol(60, 60, r_, a + off), 8.4, fill=F, sw=2) for r_, k, off in ((42, 12, 0), (24, 7, 10), (0, 1, 0)) for a in [360 * i / k for i in range(k)]), fill="#A9C4EE")
    add("virus_herpes", "Herpesvirus", "HSV EBV CMV enveloped tegument double stranded DNA",
        env_spikes(62, 62, 52, 20, 6, D, 3) + circ(62, 62, 52, fill=F2, sw=2.6) + circ(62, 62, 40, fill=A, sw=0 if False else 1.6, fill_opacity=.35) + hexa(60, 60, 26, F), fill="#A9C4EE", accent="#B39DDB", fill2="#F1E6F4", detail="#7A5FA8")
    add("virus_hbv", "Hepatitis B virus", "HBV Dane particle surface antigen HBsAg liver",
        env_spikes(56, 56, 46, 16, 3, D, 3.4) + circ(56, 56, 46, fill=F2, sw=2.6) + hexa(56, 56, 27, F) + circ(56, 56, 12, fill=N, stroke=A, sw=3.4), fill="#F4B183", accent="#A84B2F", fill2="#FBE3CF", detail="#E07A5F")
    add("virus_filovirus", "Filovirus", "Ebola Marburg filamentous haemorrhagic fever",
        tube("M18,116 C18,84 40,80 66,84 C110,92 128,66 116,40 C106,18 74,18 72,40 C70,60 92,64 98,50", 20, F, 2.6) + stroke("M18,112 C20,86 40,82 66,86 C108,92 126,66 114,42 C104,22 76,22 74,40 C74,58 90,62 96,52", A, 4, stroke_dasharray="4 5"), fill="#C9A7D9", accent="#6C4675")
    add("virus_poxvirus", "Poxvirus", "vaccinia mpox smallpox brick shaped large DNA",
        rect(8, 14, 132, 96, rx=40, fill=F, sw=2.8) + rect(22, 26, 104, 72, rx=28, fill=F2, sw=2) + path("M38,46 C60,38 90,38 110,46 C92,56 92,68 110,78 C90,86 60,86 38,78 C56,68 56,56 38,46Z", fill=A, sw=2.2) + "".join(circ(x, y, 3, fill=O, stroke=None, fill_opacity=.35) for x, y in [(20, 40), (16, 70), (44, 20), (86, 18), (122, 32), (132, 66), (104, 104), (60, 104)]), fill="#F4B183", accent="#A84B2F", fill2="#FBE3CF")
    add("virus_rabies", "Rhabdovirus (bullet shaped)", "rabies VSV vesicular stomatitis pseudotype",
        "".join(line(x, y, x, y + dy, O, 2.2) + circ(x, y + dy, 4, fill=D, sw=1.6) for x in range(18, 112, 13) for y, dy in ((20, -9), (68, 9))) + path("M14,20 H104 C130,20 140,32 140,44 C140,56 130,68 104,68 H14Z", fill=F, sw=2.6) + stroke("M22,44 " + " ".join("L%s,%s" % (22 + 9 * i, 32 if i % 2 else 56) for i in range(1, 12)), A, 3.4), fill="#A9C4EE", accent="#3F5FA8")
    add("virus_rotavirus", "Rotavirus (wheel-like)", "reovirus triple layered segmented dsRNA gastroenteritis",
        env_spikes(62, 62, 44, 14, 9, D, 4) + circ(62, 62, 46, fill=F, sw=2.6) + circ(62, 62, 32, fill=F2, sw=2.2) + "".join(wave(48 + (i % 2) * 4, 46 + 8 * i, 74 + (i % 2) * 4, 46 + 8 * i, 3, 2, A, 2.4) for i in range(5)), fill="#A9C4EE", accent="#3F5FA8", detail="#E9B44C", fill2="#EEF3FC")
    add("virus_flavivirus", "Flavivirus", "dengue Zika yellow fever West Nile HCV enveloped smooth",
        circ(60, 60, 50, fill=F, sw=2.8) + "".join(T(ell(0, 0, 15, 5.4, fill=F2, sw=1.6), *pol(60, 60, r_, a), a + 90 + (25 if i % 2 else -25)) for r_, k in ((37, 9), (17, 4)) for i, a in enumerate(360 * j / k for j in range(k))), fill="#81B29A", fill2="#CFE8DB")
    add("virus_paramyxovirus", "Paramyxovirus (measles, RSV)", "measles mumps RSV Nipah pleomorphic enveloped",
        "".join(line(x, y, *pol(62, 62, math.hypot(x - 62, y - 62) + 11, math.degrees(math.atan2(y - 62, x - 62))), O, 2.2) for x, y in blobpts(62, 62, 48, 26, .08, 5)) + blob(62, 62, 48, 9, .1, 5, fill=F, sw=2.8)
        + stroke("M36,52 q10,-22 26,-10 q18,12 26,0 M34,72 q14,-14 28,0 q14,14 28,-4 M46,88 q12,-14 30,-2", A, 4), fill="#F2B5C4", accent="#A4486B")
    add("virus_retrovirus", "Retrovirus particle", "gamma retrovirus MLV reverse transcriptase RNA conical core",
        env_spikes(62, 62, 44, 9, 8, D, 5) + circ(62, 62, 46, fill=F2, sw=2.8) + circ(62, 62, 30, fill=F, sw=2.4) + wave(44, 54, 80, 54, 4, 2.5, A, 3) + wave(44, 70, 80, 70, 4, 2.5, A, 3) + circ(62, 62, 5, fill=D, sw=1.6), fill="#C9A7D9", accent="#6C4675", fill2="#F1E6F4")
    add("virus_filamentous_phage", "Filamentous phage (M13)", "M13 fd phage display vector",
        T(rect(-90, -9, 172, 18, rx=9, fill=F, sw=2.4) + "".join(line(x, -9, x - 6, 9, O, 1.2, stroke_opacity=.5) for x in range(-76, 80, 9)) + "".join(line(82, 0, *p_, O, 2.2) + circ(*p_, 5, fill=D, sw=1.8) for p_ in [(96, -10), (98, 0), (96, 10)]), 100, 50, -18), fill="#B39DDB")
    add("virus_tmv", "Rod-shaped virus (TMV)", "tobacco mosaic virus helical capsid plant virus",
        rect(8, 14, 144, 40, rx=8, fill=F, sw=2.6) + "".join(path("M%s,14 q-12,20 0,40" % x, fill=N, sw=2) for x in range(22, 152, 11)) + stroke("M152,34 q14,-12 18,4 q4,14 18,2", D, 3.4), fill="#81B29A", accent="#3F7A5E")
    add("virus_budding", "Virus budding", "viral egress release enveloped particle host membrane",
        path("M4,110 H44 C58,110 54,96 50,84 C36,48 58,28 76,28 C94,28 116,48 102,84 C98,96 94,110 108,110 H148 V134 H4Z", fill=F2, sw=2.6) + circ(76, 64, 21, fill=F, sw=2.4) + wave(62, 64, 90, 64, 4, 2, A, 3)
        + "".join(line(*pol(76, 62, 34, a), *pol(76, 62, 45, a), O, 2.2) + circ(*pol(76, 62, 47, a), 4, fill=D, sw=1.6) for a in (180, 215, 250, 290, 325, 360)), fill="#B39DDB", accent="#5B3F8F", fill2="#FBD9A8")
    add("virus_pseudovirus", "Pseudotyped reporter virus", "pseudovirus neutralisation assay lentiviral spike reporter",
        env_spikes(58, 58, 40, 10, 10, D, 6) + circ(58, 58, 42, fill=F2, sw=2.8) + hexa(58, 58, 24, F) + spark(58, 58, 12, A, 8, 2.6), fill="#A9C4EE", accent="#4CB56A", fill2="#EEF3FC", detail="#D1495B")
    add("virus_entry", "Virus entry into a cell", "infection receptor binding fusion endocytosis tropism",
        path("M4,86 C50,86 40,104 74,104 C108,104 98,86 144,86 V128 H4Z", fill=F2, sw=2.6) + "".join(path("M%s v12 M%s h12" % (P(x, y), P(x - 6, y)), fill=N, stroke=A, sw=3.6) for x, y in [(58, 92), (90, 92), (22, 74), (124, 74)])
        + env_spikes(74, 62, 24, 10, 7, D, 4) + circ(74, 62, 26, fill=F, sw=2.6) + arrow(74, 6, 74, 24, O, 3, 9), fill="#B39DDB", accent="#3F5FA8", fill2="#FBD9A8")
    add("microbe_prion", "Prion conversion", "PrP misfolding templated neurodegeneration CJD",
        dstroke_coil(34, 46) + plus_prion() + "".join(strand_(112, 14 + 18 * i, 164, 14 + 18 * i) for i in range(4)), fill="#7B8CDE", detail="#E07A5F")
    # ---------------------------------------------------------------- fungi
    bud = lambda x, y, r, ry, c=F: ell(x, y, r, ry, fill=c, sw=2.6) + ell(x - r * .32, y - ry * .38, r * .28, ry * .2, fill=F2, stroke=None, fill_opacity=.6)
    add("microbe_budding_yeast", "Budding yeast cell", "Saccharomyces cerevisiae bud daughter mother fungus",
        bud(52, 66, 40, 44) + circ(96, 34, 22, fill=F, sw=2.6) + circ(46, 74, 13, fill=D, sw=2.2) + circ(68, 48, 7, fill=A, sw=1.8) + circ(98, 34, 7, fill=D, sw=1.8) + circ(34, 46, 8, fill=F2, sw=1.8), fill="#F6D49A", accent="#C98A3D", detail="#9A8FD6", fill2="#FFF3DC")
    add("microbe_fission_yeast", "Fission yeast", "Schizosaccharomyces pombe septum cell cycle",
        rect(6, 16, 148, 52, rx=26, fill=F, sw=2.6) + line(80, 16, 80, 68, D, 5) + circ(46, 42, 13, fill=A, sw=2.2) + circ(116, 42, 13, fill=A, sw=2.2), fill="#F6D49A", accent="#9A8FD6", detail="#C98A3D")
    add("microbe_shmoo", "Mating yeast (shmoo)", "yeast pheromone response mating projection",
        path("M46,14 C74,14 86,34 90,50 C96,54 122,48 126,60 C130,74 100,72 90,70 C84,96 66,108 46,108 C18,108 4,86 4,60 C4,34 20,14 46,14Z", fill=F, sw=2.8) + circ(48, 66, 15, fill=A, sw=2.2) + circ(30, 40, 10, fill=F2, sw=1.8), fill="#F6D49A", accent="#9A8FD6", fill2="#FFF3DC")
    add("microbe_tetrad", "Yeast tetrad", "ascus sporulation meiosis tetrad dissection",
        circ(62, 62, 58, fill=F2, sw=2.6) + "".join(circ(x, y, 24, fill=F, sw=2.4) + circ(x, y, 8, fill=A, sw=1.8) for x, y in [(62, 30), (30, 62), (94, 62), (62, 94)]), fill="#F6D49A", accent="#9A8FD6", fill2="#FFF3DC")
    add("microbe_candida", "Candida (dimorphic fungus)", "Candida albicans pseudohyphae germ tube fungal infection",
        "".join(T(ell(0, 0, rx, ry, fill=F, sw=2.4), x, y, a) for x, y, rx, ry, a in [(24, 102, 17, 14, -35), (48, 84, 19, 10, -38), (72, 66, 19, 10, -36), (98, 50, 20, 10, -30), (126, 38, 20, 10, -18)]) + "".join(ell(x, y, 10, 12, fill=D, sw=2.2) for x, y in [(52, 60), (88, 76), (108, 26)]), fill="#CFE8DB", detail="#81B29A")
    add("microbe_aspergillus", "Aspergillus conidiophore", "mould mold conidia fungus spores",
        tube("M62,150 C66,120 60,100 62,66", 10, F, 2.4) + "".join(line(62, 56, *pol(62, 56, 34, a), O, 2.4) + "".join(circ(*pol(62, 56, 38 + 11 * k, a), 6 - k * .6, fill=D, sw=1.8) for k in range(3)) for a in range(-200, 25, 28)) + circ(62, 56, 20, fill=F, sw=2.6), fill="#CFE8DB", detail="#6FAE7B")
    add("microbe_cryptococcus", "Cryptococcus (capsulated yeast)", "Cryptococcus neoformans capsule India ink",
        circ(66, 66, 62, fill=F2, sw=2, stroke_dasharray="5 4") + circ(60, 70, 30, fill=F, sw=2.6) + circ(92, 42, 14, fill=F, sw=2.4) + circ(54, 76, 11, fill=A, sw=2), fill="#F6D49A", accent="#9A8FD6", fill2="#DDE3EE")
    # ---------------------------------------------------------------- parasites
    add("microbe_toxoplasma", "Toxoplasma (tachyzoite)", "apicomplexan parasite Toxoplasma gondii rhoptry conoid",
        path("M10,70 C24,30 74,6 118,14 C146,20 140,48 110,58 C76,70 44,80 10,70Z", fill=F, sw=2.8) + circ(92, 34, 14, fill=A, sw=2.2) + "".join(tube(d, 4, D, 1.6) for d in ["M16,68 L46,52", "M18,64 L50,42", "M20,70 L48,62"]) + ell(64, 42, 9, 6, fill=F2, sw=1.8), fill="#B39DDB", accent="#5B3F8F", detail="#E07A5F", fill2="#F1E6F4")
    add("microbe_trypanosoma", "Trypanosome", "Trypanosoma brucei cruzi sleeping sickness Chagas flagellate",
        path("M20,70 C36,40 60,66 84,52 C104,40 126,40 150,20 C142,50 116,58 98,70 C72,88 44,58 20,70Z", fill=F, sw=2.8) + stroke("M22,68 q14,-28 30,-10 q10,8 18,-12 q10,4 16,-12 q14,2 22,-10 q16,-2 42,-6 q14,-2 24,-10", A, 3) + circ(82, 60, 8, fill=D, sw=2) + circ(34, 64, 3.6, fill=O, stroke=None), fill="#A9C4EE", accent="#3F5FA8", detail="#9A8FD6")
    add("microbe_leishmania", "Leishmania (promastigote)", "leishmaniasis kinetoplastid flagellum sandfly",
        flag(98, 46, 76, -12, 7, O, 2.8) + path("M6,54 C26,24 78,28 100,44 C82,66 36,76 6,54Z", fill=F, sw=2.8) + circ(48, 50, 11, fill=A, sw=2.2) + ell(82, 45, 6, 4, fill=D, sw=1.8), fill="#A9C4EE", accent="#9A8FD6", detail="#3F5FA8")
    add("microbe_giardia", "Giardia", "Giardia lamblia flagellated protozoan diarrhoea binucleate",
        "".join(stroke(d, O, 2.4) for d in ["M30,40 C6,34 10,14 2,8", "M90,40 C114,34 110,14 118,8", "M30,66 C8,74 14,94 4,100", "M90,66 C112,74 106,94 116,100", "M54,118 C52,132 40,136 40,148", "M66,118 C68,132 80,136 80,148"]) + path("M60,8 C96,8 104,44 92,72 C84,96 70,112 60,122 C50,112 36,96 28,72 C16,44 24,8 60,8Z", fill=F, sw=2.8) + ell(44, 42, 11, 14, fill=A, sw=2.2) + ell(76, 42, 11, 14, fill=A, sw=2.2) + circ(44, 42, 4, fill=O, stroke=None) + circ(76, 42, 4, fill=O, stroke=None) + line(60, 56, 60, 116, O, 2.2), fill="#CFE8DB", accent="#81B29A")
    add("microbe_entamoeba_cyst", "Protozoan cyst", "Entamoeba cyst Cryptosporidium oocyst environmental stage",
        circ(56, 56, 50, fill=F2, sw=3) + circ(56, 56, 40, fill=F, sw=2.2) + "".join(circ(x, y, 10, fill=A, sw=2) + circ(x, y, 3, fill=O, stroke=None) for x, y in [(40, 42), (70, 40), (44, 72), (74, 68)]), fill="#F6D49A", accent="#C98A3D", fill2="#FFF3DC")
    add("microbe_schistosome", "Schistosome (fluke pair)", "helminth trematode parasitic worm bilharzia",
        tube("M16,118 C30,80 20,54 52,42 C90,28 112,58 128,26", 24, F, 2.6) + tube("M4,92 C36,96 34,58 58,46 C86,32 106,74 140,10", 7, D, 2) + circ(18, 114, 6, fill=A, sw=2), fill="#F2B5C4", detail="#A4486B", accent="#FFF3DC")
    add("microbe_tapeworm", "Tapeworm", "cestode helminth Taenia parasitic worm segments",
        "".join(T(rect(-10, -(7 + i * .8), 20, 14 + i * 1.6, rx=4, fill=F, sw=2.2), x, y, a) for i, (x, y, a) in enumerate([(30, 16, 10), (50, 20, 14), (70, 28, 30), (84, 44, 62), (84, 66, 112), (70, 80, 158), (48, 84, 182), (28, 90, 140), (22, 110, 90), (34, 128, 30), (58, 132, -4), (84, 130, -6)])) + circ(14, 16, 11, fill=A, sw=2.4) + "".join(circ(x, y, 3.4, fill=O, stroke=None) for x, y in [(10, 12), (18, 12), (10, 21)]), fill="#FBD9A8", accent="#E07A5F")
    add("microbe_roundworm_egg", "Helminth egg", "parasite ova stool microscopy Ascaris hookworm",
        path(smooth([(64 + (58 + (4 if i % 2 else 0)) * math.cos(i / 26 * 2 * math.pi), 44 + (38 + (4 if i % 2 else 0)) * math.sin(i / 26 * 2 * math.pi)) for i in range(26)]), fill=F, sw=2.6) + ell(64, 44, 44, 28, fill=F2, sw=2) + blob(64, 44, 22, 8, .12, 3, fill=A, sw=2, ry=17), fill="#F6D49A", accent="#C98A3D", fill2="#FFF3DC")
    add("microbe_plasmodium_sporozoite", "Plasmodium sporozoite", "malaria mosquito liver stage parasite",
        path("M6,66 C24,58 34,24 72,16 C104,10 130,18 140,6 C136,34 108,34 82,38 C50,44 40,82 6,66Z", fill=F, sw=2.8) + ell(72, 29, 12, 7.6, fill=A, sw=2.2) + "".join(circ(x, y, 2.6, fill=O, stroke=None) for x, y in [(44, 46), (108, 22)]), fill="#B39DDB", accent="#5B3F8F")
    add("microbe_plasmodium_gametocyte", "Plasmodium gametocyte", "malaria falciparum banana shaped sexual stage",
        path("M8,58 C24,10 112,4 150,34 C118,30 46,36 8,58Z", fill=D, sw=2.4, fill_opacity=.45) + path("M8,58 C16,34 38,30 66,32 C102,32 134,24 150,34 C130,66 40,84 8,58Z", fill=F, sw=2.8) + blob(78, 48, 16, 8, .14, 2, fill=A, sw=2, ry=10), fill="#B39DDB", accent="#5B3F8F", detail="#D1495B")


def dstroke_coil(x, y):
    d = "M%s c-30,-30 30,-40 24,-12 c-4,20 -44,8 -30,28 c14,20 40,-8 30,26 c-6,18 -36,6 -30,-4" % P(x, y - 20)
    return stroke(d, O, 12) + stroke(d, F, 7.4)


def plus_prion():
    return arrow(66, 46, 96, 46, O, 3, 10)


def strand_(x0, y0, x1, y1, w=10):
    bx = x1 - 12
    return poly([(x0, y0 - w / 2), (bx, y0 - w / 2), (bx, y0 - w), (x1, y0), (bx, y0 + w), (bx, y0 + w / 2), (x0, y0 + w / 2)], fill=D, sw=2.2)
