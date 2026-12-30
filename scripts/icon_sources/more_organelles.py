"""More organelles, membrane specialisations and cell structures (added to
organelles.json by organelles.py).

Slots: fill = the membrane or main body, accent = its contents or coat,
detail = a second component, fill2 = highlights and pale interiors."""
import math, random

from kit import *
from lib import blobpts


def build(L):
    add = fitter(L, fill="#A9C4EE", accent="#E07A5F", detail="#81B29A", fill2="#FFFFFF", outline=SLATE)
    r_ = random.Random(3)
    add("organelle_nucleolus", "Nucleolus", "ribosome biogenesis rRNA fibrillar centre granular component",
        blob(60, 60, 54, 10, .07, 4, fill=F, sw=2.8) + "".join(circ(x, y, 14, fill=A, sw=1.8) + circ(x, y, 6, fill=F2, sw=1.4) for x, y in [(44, 46), (76, 58), (52, 80)]) + "".join(circ(60 + r_.uniform(-40, 40), 60 + r_.uniform(-40, 40), 2.6, fill=D, stroke=None) for _ in range(34)),
        fill="#B39DDB", accent="#7A5FA8", detail="#5B3F8F", fill2="#E6DAF5")
    add("organelle_nuclear_envelope", "Nuclear envelope segment", "double membrane nuclear lamina pores",
        "".join(rect(x, 14, w, 13, rx=6.5, fill=F, sw=2.4) + rect(x, 40, w, 13, rx=6.5, fill=F, sw=2.4) for x, w in [(4, 54), (84, 54), (164, 30)]) + "".join(rect(x, 10, 10, 47, rx=4, fill=A, sw=2.2) + rect(x + 16, 10, 10, 47, rx=4, fill=A, sw=2.2) for x in (58, 138))
        + pline([(4 + 8 * i, 62 if i % 2 else 68) for i in range(25)], D, 3) + pline([(4 + 8 * i, 68 if i % 2 else 62) for i in range(25)], D, 3))
    add("organelle_chromatin_fibre", "Chromatin fibre (beads on a string)", "nucleosomes histones DNA packaging epigenetics",
        stroke("M2,56 C20,40 26,26 40,28 C62,30 52,66 72,66 C94,66 84,26 106,28 C128,30 118,66 138,64 C152,62 158,48 176,44", O, 3.4) + "".join(ell(x, y, 15, 13, fill=A, sw=2.4) + stroke("M%s q15,8 30,0 M%s q14,7 28,0" % (P(x - 15, y - 5), P(x - 14, y + 4)), O, 2.4) for x, y in [(38, 32), (70, 62), (106, 32), (138, 60)]))
    mito_ = lambda x, y, rx, ry, rot=0, c=F: T(ell(0, 0, rx, ry, fill=c, sw=2.6) + ell(0, 0, rx - 5, ry - 5, fill=F2, sw=1.6) + pline([(-rx + 10 + i * (2 * rx - 20) / 6, (ry - 9) * (1 if i % 2 else -1)) for i in range(7)], c, 3.6), x, y, rot)
    add("organelle_mito_fission", "Mitochondrial fission", "DRP1 division fragmentation dynamics mitochondria",
        mito_(36, 46, 34, 20, -12) + mito_(116, 46, 34, 20, 12) + rect(71, 28, 9, 36, rx=4, fill=A, sw=2) + arrow(66, 80, 36, 80, O, 3, 9) + arrow(86, 80, 116, 80, O, 3, 9), fill="#F4B183", fill2="#FBE3CF")
    add("organelle_mito_fusion", "Mitochondrial fusion", "MFN OPA1 elongation dynamics mitochondria",
        mito_(36, 30, 32, 19) + mito_(116, 30, 32, 19) + arrow(56, 58, 70, 66, O, 3, 9) + arrow(96, 58, 82, 66, O, 3, 9) + mito_(76, 92, 68, 21), fill="#F4B183", fill2="#FBE3CF")
    add("organelle_damaged_mitochondrion", "Damaged mitochondrion", "mitochondrial dysfunction depolarised ROS stress",
        blob(66, 46, 54, 11, .12, 6, fill=F, sw=2.8, ry=34) + blob(66, 46, 42, 9, .1, 2, fill=F2, sw=1.8, ry=24) + "".join(pline(p_, F, 4) for p_ in [[(36, 40), (44, 52), (52, 38)], [(64, 58), (74, 44), (80, 52)], [(86, 36), (96, 46)]]) + "".join(poly(starpts(x, y, 9, 4, 6), fill=A, sw=1.6) for x, y in [(118, 18), (14, 76), (108, 82)]), fill="#C9B7A6", fill2="#EFE6DC", accent="#D1495B")
    add("organelle_mitophagy", "Mitophagy", "autophagy mitochondrion quality control PINK1 Parkin",
        path("M84,10 C40,0 6,28 8,70 C10,116 60,140 102,124 C128,114 138,94 134,78 C130,70 122,74 120,82 C114,104 86,118 58,110 C26,100 20,72 26,54 C34,30 60,20 90,28 C100,30 104,14 84,10Z", fill=D, sw=2.8) + mito_(72, 68, 36, 24, -20) + "".join(circ(x, y, 4, fill=A, sw=1.4) for x, y in [(52, 46), (80, 40), (102, 62), (44, 80), (90, 94), (64, 98)]), fill="#F4B183", fill2="#FBE3CF")
    add("organelle_stress_granule", "Stress granule", "RNA granule G3BP phase separation translation arrest",
        blob(60, 60, 50, 12, .16, 9, fill=F, sw=2.6, fill_opacity=.6) + "".join(wave(x, y, x + 30 * math.cos(a), y + 30 * math.sin(a), 3.4, 2, A, 2.6) for x, y, a in [(30, 40, .4), (52, 26, 1.2), (60, 62, -.5), (30, 76, -.2), (58, 88, .3)]) + "".join(circ(x, y, 7, fill=D, sw=1.8) for x, y in [(74, 36), (44, 54), (86, 74), (66, 46), (46, 92), (30, 62)]))
    add("organelle_p_body", "Processing body (P-body)", "mRNA decay decapping RNA granule condensate",
        circ(56, 56, 48, fill=F, sw=2.6, fill_opacity=.55) + "".join(circ(x, y, 11, fill=D, sw=2) for x, y in [(40, 42), (68, 34), (76, 62), (52, 72), (34, 66)]) + "".join(wave(x, y, x + 22, y + 6, 3, 2, A, 2.6) for x, y in [(42, 56), (56, 46), (58, 84)]) + path("M92,88 l16,-10 v20Z", fill=A, sw=1.8), fill="#C9CDEB")
    add("organelle_condensate", "Biomolecular condensate", "liquid-liquid phase separation LLPS droplet membraneless",
        blob(52, 52, 44, 9, .06, 1, fill=F, sw=2.6, fill_opacity=.6) + circ(114, 78, 24, fill=F, sw=2.4, fill_opacity=.6) + circ(100, 22, 12, fill=F, sw=2.2, fill_opacity=.6) + "".join(circ(x, y, 4.6, fill=c, sw=1.4) for x, y, c in [(30, 40, A), (48, 30, D), (68, 44, A), (40, 62, D), (60, 66, A), (50, 48, A), (72, 66, D), (28, 58, A), (58, 82, D), (108, 72, A), (122, 84, D), (116, 68, D), (100, 22, A)])
        + ell(34, 24, 12, 6, fill=F2, stroke=None, fill_opacity=.7), fill="#9AD0C2")
    add("organelle_mvb", "Multivesicular body", "MVB late endosome intraluminal vesicles exosome biogenesis ESCRT",
        circ(66, 66, 60, fill=F, sw=3) + circ(66, 66, 50, fill=F2, sw=1.6) + "".join(circ(x, y, 12, fill=F, sw=2) + circ(x, y, 3.4, fill=A, stroke=None) for x, y in [(46, 42), (76, 36), (94, 62), (40, 72), (66, 66), (82, 92), (52, 98)]), fill2="#E4EDFB")
    add("organelle_melanosome", "Melanosome", "pigment melanin granule skin melanocyte",
        "".join(T(ell(0, 0, 52, 26, fill=F, sw=2.8) + "".join(line(x, -20, x + 6, 20, A, 4.4) for x in (-32, -14, 4, 22)) + ell(-22, -12, 12, 5, fill=F2, stroke=None, fill_opacity=.4), x, y, a) for x, y, a in [(60, 44, -20)]), fill="#A8745A", accent="#5B3A29")
    add("organelle_synaptic_vesicle", "Synaptic vesicle", "neurotransmitter SV2 synaptotagmin SNARE neuron",
        circ(62, 62, 42, fill=F, sw=3.4) + circ(62, 62, 32, fill=F2, sw=2) + "".join(circ(x, y, 5, fill=A, sw=1.4) for x, y in [(50, 52), (70, 48), (78, 68), (58, 76), (44, 68), (62, 62)]) + "".join(T(rect(-6, -16, 12, 22, rx=5, fill=D, sw=2), *pol(62, 62, 46, a), a + 90) for a in (-90, -25, 40, 110, 180, 225)))
    add("organelle_clathrin_coated_pit", "Clathrin-coated pit", "endocytosis receptor-mediated clathrin AP2 dynamin",
        stroke("M2,26 H40 C54,26 50,42 50,56 C50,104 130,104 130,56 C130,42 126,26 140,26 H178", O, 13) + stroke("M2,26 H40 C54,26 50,42 50,56 C50,104 130,104 130,56 C130,42 126,26 140,26 H178", F, 8)
        + "".join(poly(regpts(*pol(90, 56, 52, a), 10, 6, a), fill=N, stroke=A, sw=3.4) for a in (10, 36, 63, 90, 117, 144, 170)) + "".join(path("M%s l-6,-12 h12Z" % P(x, 90 - abs(x - 90) * .42), fill=D, sw=1.8) for x in (68, 90, 112)) + "".join(circ(x, 12, 6, fill=D, sw=1.8) for x in (74, 98)))
    add("organelle_coated_vesicle", "Coated vesicle", "clathrin COPI COPII vesicle transport cage",
        circ(64, 64, 34, fill=F, sw=3) + circ(64, 64, 25, fill=F2, sw=1.8) + "".join(poly(regpts(*pol(64, 64, 44, a), 13, 6, a), fill=N, stroke=A, sw=3.6) for a in range(0, 360, 36)) + "".join(circ(x, y, 5, fill=D, sw=1.4) for x, y in [(56, 56), (74, 68), (58, 74)]))
    add("organelle_caveola", "Caveola", "caveolin flask invagination membrane endocytosis",
        stroke("M2,24 H34 C52,24 56,34 50,46 C30,82 46,108 72,108 C98,108 114,82 94,46 C88,34 92,24 110,24 H142", O, 13) + stroke("M2,24 H34 C52,24 56,34 50,46 C30,82 46,108 72,108 C98,108 114,82 94,46 C88,34 92,24 110,24 H142", F, 8) + "".join(line(*pol(72, 74, 37, a), *pol(72, 74, 47, a), A, 5) for a in (-20, 10, 40, 68, 90, 112, 140, 170, 200)))
    add("organelle_cytoskeleton_stress_fibres", "Actin stress fibres", "cytoskeleton actomyosin focal adhesion contractility",
        blob(80, 58, 74, 10, .14, 8, fill=F, sw=2.8, ry=52, fill_opacity=.6) + "".join(line(x1, y1, x2, y2, A, 3.4) + circ(x1, y1, 5, fill=D, sw=1.6) + circ(x2, y2, 5, fill=D, sw=1.6) for x1, y1, x2, y2 in [(24, 38, 116, 90), (32, 26, 132, 72), (26, 72, 110, 22), (44, 92, 134, 40), (20, 54, 80, 100)]) + ell(78, 56, 18, 14, fill=F2, sw=2.2), fill2="#C9CDEB")
    add("organelle_focal_adhesion", "Focal adhesion", "integrin talin vinculin paxillin mechanotransduction matrix",
        rect(2, 100, 140, 16, rx=4, fill=D, sw=2.4) + "".join(line(x, 100, x + 6, 116, O, 1.4) for x in range(8, 134, 14)) + rect(2, 56, 140, 12, rx=5, fill=F, sw=2.4) + "".join(line(x, 100, x, 68, O, 7) + line(x, 100, x, 68, A, 3.6) + line(x + 14, 100, x + 6, 68, O, 7) + line(x + 14, 100, x + 6, 68, A, 3.6) for x in (30, 68, 106))
        + "".join(circ(x, 46, 9, fill=F2, sw=2) for x in (34, 60, 84, 108)) + "".join(line(x0, 4, x1, 40, D, 4) for x0, x1 in [(6, 34), (30, 60), (62, 84), (138, 108)]), fill2="#E9B44C")
    add("organelle_desmosome", "Desmosome", "cell junction cadherin plaque keratin adhesion epithelium",
        rect(48, 6, 12, 108, rx=4, fill=F, sw=2.4) + rect(94, 6, 12, 108, rx=4, fill=F, sw=2.4) + rect(34, 30, 14, 60, rx=4, fill=A, sw=2.4) + rect(106, 30, 14, 60, rx=4, fill=A, sw=2.4) + "".join(line(60, y, 94, y, O, 2.6) + circ(77, y, 2.6, fill=O, stroke=None) for y in range(36, 90, 8))
        + "".join(stroke("M34,%s C14,%s 24,%s 4,%s" % (y, y - 12, y + 14, y + 2), D, 3.4) + stroke("M120,%s C140,%s 130,%s 150,%s" % (y, y - 12, y + 14, y + 2), D, 3.4) for y in (38, 52, 66, 80)))
    add("organelle_adherens_junction", "Epithelial junctional complex", "apical junction tight adherens desmosome epithelial polarity",
        path("M6,4 H62 V136 H6Z", fill=F, sw=2.6) + path("M72,4 H128 V136 H72Z", fill=F, sw=2.6) + "".join(line(62, y, 72, y, A, 6) for y in (20, 28, 36)) + "".join(line(62, y, 72, y, D, 4) for y in (60, 66, 72, 78)) + rect(52, 102, 10, 18, rx=3, fill=F2, sw=2) + rect(72, 102, 10, 18, rx=3, fill=F2, sw=2) + "".join(line(62, y, 72, y, O, 2.4) for y in (106, 111, 116)), fill2="#E9B44C")
    add("organelle_microvilli", "Microvilli (brush border)", "apical surface absorption epithelium actin",
        path("M4,86 " + " ".join("L%s,86 V18 Q%s,6 %s,18 V86" % (x, x + 8, x + 16) for x in range(10, 150, 22)) + " L162,86 V112 H4Z", fill=F, sw=2.6) + "".join(line(x + 8 + dx, 20, x + 8 + dx, 96, A, 2) for x in range(10, 150, 22) for dx in (-3.4, 3.4)) + "".join(line(8, y, 158, y, D, 2.4, stroke_dasharray="6 4") for y in (94, 103)))
    add("organelle_filopodia_lamellipodium", "Lamellipodium and filopodia", "leading edge cell migration actin protrusion Arp2/3",
        path("M6,132 V62 C20,52 34,60 40,44 L30,6 C34,0 38,2 40,8 L56,40 C66,34 76,34 84,30 L92,4 C96,-2 100,0 100,6 L98,30 C110,30 116,38 126,40 L150,22 C156,20 158,24 154,28 L134,48 C142,58 142,70 140,80 C136,108 100,132 60,132Z", fill=F, sw=2.8)
        + "".join(line(x1, y1, x2, y2, A, 2.4) for x1, y1, x2, y2 in [(34, 10, 58, 86), (94, 8, 82, 82), (150, 26, 96, 90), (50, 60, 70, 52), (60, 72, 96, 50), (78, 76, 118, 58), (46, 80, 84, 64)]) + circ(52, 106, 18, fill=D, sw=2.4))
    cs = circ(70, 70, 62, fill=F, sw=3) + circ(70, 70, 54, fill=F2, sw=1.8)
    for a in range(0, 360, 40):
        x, y = pol(70, 70, 40, a)
        cs += line(x, y, *pol(70, 70, 10, a), O, 1.6) + circ(x, y, 9, fill=A, sw=1.8) + circ(*pol(x, y, 11, a + 105), 7, fill=D, sw=1.8)
    cs += circ(70, 70, 9, fill=A, sw=1.8) + circ(61, 70, 0.1, fill=N, stroke=None) + circ(65, 68, 6, fill=D, sw=1.4) + circ(77, 72, 6, fill=D, sw=1.4)
    add("organelle_axoneme", "Axoneme cross-section (9+2)", "cilium flagellum microtubule doublets dynein ciliopathy", cs, fill2="#F1E6F4", fill="#C9A7D9")
    trip = circ(70, 70, 62, fill=F2, sw=2, fill_opacity=.5, stroke_dasharray="5 4")
    for a in range(0, 360, 40):
        x, y = pol(70, 70, 44, a)
        trip += T("".join(circ(-9 + 9 * i, 0, 6.4, fill=A if i else F, sw=1.8) for i in range(3)), x, y, a + 125)
    add("organelle_centriole_cross_section", "Centriole cross-section (9×3)", "centrosome basal body microtubule triplets cartwheel",
        trip + circ(70, 70, 9, fill=D, sw=2) + "".join(line(*pol(70, 70, 9, a), *pol(70, 70, 34, a), D, 2.4) for a in range(0, 360, 40)), fill2="#F6E6D0")
    add("organelle_kinetochore", "Kinetochore attachment", "centromere microtubule spindle checkpoint chromosome segregation",
        path("M32,6 C52,6 46,40 62,52 C78,62 62,72 58,82 C52,96 56,124 34,124 C14,124 22,94 28,78 C32,68 42,62 30,52 C16,40 12,6 32,6Z", fill=F, sw=2.8) + ell(64, 62, 10, 18, fill=A, sw=2.4) + "".join(line(72, 62 + dy, 172, 62 + dy * 2.6, O, 6) + line(72, 62 + dy, 172, 62 + dy * 2.6, D, 3) for dy in (-10, 0, 10)))
    add("organelle_midbody", "Cytokinesis (midbody)", "abscission cleavage furrow cell division actomyosin ring",
        path("M44,10 C74,10 82,40 92,46 H108 C118,40 126,10 156,10 C184,10 196,32 196,54 C196,76 184,98 156,98 C126,98 118,68 108,62 H92 C82,68 74,98 44,98 C16,98 4,76 4,54 C4,32 16,10 44,10Z", fill=F, sw=2.8) + circ(44, 54, 19, fill=D, sw=2.4) + circ(156, 54, 19, fill=D, sw=2.4) + "".join(line(78, y, 122, y, O, 1.8) for y in (50, 54, 58)) + rect(96, 44, 8, 20, rx=3, fill=A, sw=1.8))
    add("organelle_primary_cilium_signalling", "Primary cilium on a cell", "sensory antenna Hedgehog ciliopathy basal body",
        path("M4,82 C40,78 46,82 62,82 V20 Q70,6 78,20 V82 C96,82 112,78 136,82 V126 H4Z", fill=F, sw=2.8) + line(67, 18, 67, 86, D, 3) + line(73, 18, 73, 86, D, 3) + rect(61, 84, 18, 14, rx=4, fill=A, sw=2.2) + "".join(circ(x, y, 4.6, fill=A, sw=1.4) for x, y in [(62, 34), (78, 48), (62, 62)]) + circ(30, 108, 12, fill=F2, sw=2) + "".join(circ(x, y, 4, fill=D, sw=1.2) for x, y in [(38, 20), (102, 30), (110, 56), (30, 50)]), fill2="#C9CDEB")
    add("organelle_dendritic_spine", "Dendritic spines", "neuron synapse plasticity postsynaptic density",
        path("M4,82 H26 C36,82 36,70 34,58 C22,52 20,30 38,30 C56,30 54,52 44,58 C42,70 42,82 52,82 H72 C78,82 78,60 76,50 C74,42 90,42 88,50 C86,60 86,82 94,82 H108 C118,82 118,66 114,54 C100,56 96,38 112,34 C128,22 146,34 138,48 C134,56 124,54 122,56 C120,68 122,82 132,82 H160 V106 H4Z", fill=F, sw=2.8) + "".join(stroke(d, A, 5) for d in ["M32,34 Q39,30 46,34", "M78,46 Q82,44 86,46", "M112,34 Q122,29 132,36"]))
    add("organelle_growth_cone", "Axon growth cone", "neuron axon guidance filopodia neurite outgrowth",
        path("M4,96 C30,88 52,80 68,66 C74,52 70,36 62,14 C70,20 80,34 84,44 C88,30 98,14 110,6 C104,24 100,36 100,46 C110,40 130,30 146,30 C132,40 118,50 112,58 C124,58 140,64 150,74 C130,72 116,72 104,74 C110,84 116,98 116,112 C104,98 96,86 86,82 C64,92 36,104 4,110Z", fill=F, sw=2.8) + "".join(line(x1, y1, x2, y2, A, 2.4) for x1, y1, x2, y2 in [(8, 103, 74, 72), (74, 72, 66, 22), (78, 68, 106, 12), (80, 70, 140, 34), (82, 74, 142, 72), (80, 76, 112, 106)]))
    add("organelle_axon_myelin_section", "Myelinated axon (cross-section)", "myelin sheath g-ratio Schwann oligodendrocyte demyelination",
        "".join(circ(62, 62, r, fill=F if i % 2 == 0 else F2, sw=2) for i, r in enumerate((58, 51, 44, 37, 30))) + circ(62, 62, 23, fill=A, sw=2.6) + "".join(circ(x, y, 3.6, fill=O, stroke=None, fill_opacity=.5) for x, y in [(54, 54), (70, 58), (60, 72), (72, 70)]), fill="#B39DDB", fill2="#E6DAF5", accent="#F6D49A")
    add("organelle_collagen_fibril", "Collagen fibril", "triple helix banded fibre fibrosis stroma",
        "".join(rect(4, 10 + 20 * i, 168, 17, rx=8.5, fill=F, sw=2.4) + "".join(rect(x + (i % 2) * 12, 11.5 + 20 * i, 9, 14, fill=A, stroke=None, fill_opacity=.65) for x in range(12, 150, 26)) for i in range(3)), fill="#F6D49A", accent="#C98A3D")
    add("organelle_glycogen_granules", "Glycogen granules", "carbohydrate storage liver muscle metabolism",
        "".join(line(62, 62, *pol(62, 62, 30, a), O, 2.6) + "".join(line(*pol(62, 62, 30, a), *pol(62, 62, 54, a + d), O, 2.2) + circ(*pol(62, 62, 54, a + d), 7.6, fill=F, sw=1.8) for d in (-17, 17)) + circ(*pol(62, 62, 30, a), 8, fill=F, sw=1.8) for a in range(0, 360, 60)) + circ(62, 62, 11, fill=A, sw=2.2), fill="#F6D49A")


