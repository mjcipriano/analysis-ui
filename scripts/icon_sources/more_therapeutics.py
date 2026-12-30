"""More therapeutic modalities: proximity inducers and degraders, inhibitor
modes, oligonucleotides and editors, delivery systems, cell manufacturing,
vaccines, devices and radiation (added to therapeutics.json by therapeutics.py).

Slots: fill = main body or target, accent = the active part, detail = the
recruited partner or secondary part, fill2 = payload or second colour."""
import math, random

from kit import *


def prot_(x, y, r, c=F, seed=1):
    return blob(x, y, r, 8, .1, seed, fill=c, sw=2.6)


def ub(x, y, r=8, c=None):
    return circ(x, y, r, fill=c or F2, sw=2.2)


def chain(pts, r=8, c=F2):
    return "".join(line(*pts[i], *pts[i + 1], O, 2.6) for i in range(len(pts) - 1)) + "".join(ub(x, y, r, c) for x, y in pts[1:])


def ds(d, c=F, w=6):
    return stroke(d, O, w + 3.6) + stroke(d, c, w)


def nt(x0, y, k, step=9, c=F, h=10, up=False):
    """A short oligonucleotide: backbone with base ticks."""
    s = "".join(rect(x0 + i * step, y - h if up else y, 5, h, rx=1.5, fill=c, sw=1.4) for i in range(k))
    return s + ds("M%s H%s" % (P(x0 - 3, y), n(x0 + (k - 1) * step + 8)), c, 4)


def build(L):
    add = fitter(L, fill=LBLUE, accent=CORAL, detail=TEAL, fill2=GOLD, outline=SLATE)
    linker = lambda pts: pline(pts, O, 4)
    war = lambda x, y, r=9, c=A: poly(regpts(x, y, r, 6), fill=c, sw=2.4)
    # ---------------------------------------------------------------- induced proximity
    add("tx_ternary_complex", "Degrader ternary complex", "PROTAC E3 ligase target protein ubiquitination ternary complex",
        prot_(36, 56, 30, F, 2) + prot_(118, 56, 30, D, 5) + linker([(60, 62), (77, 72), (94, 60)]) + war(60, 62) + war(94, 60, 9, F2) + chain([(30, 30), (20, 14), (36, 4), (52, 10)], 8))
    add("tx_lytac", "LYTAC (lysosome targeting chimera)", "extracellular protein degradation lysosome receptor CI-M6PR ASGPR antibody glycan",
        membrane(2, 160, 96, 16, D) + ab(72, 46, .5, 0, F, F, 2.4) + prot_(48, 16, 15, A, 3) + "".join(line(*a_, *b_, O, 2.4) for a_, b_ in [((88, 62), (108, 70))]) + "".join(hexagon(x, y, 6.6, F2) for x, y in [(108, 72), (120, 66), (116, 82)]) + path("M118,96 V86 Q132,70 146,86 V96", fill=N, stroke=O, sw=9) + path("M118,96 V86 Q132,70 146,86 V96", fill=N, stroke=D, sw=5) + carrow(30, 56, 22, 84, 40, 130, O, 2.8, 9),
        detail="#81B29A", fill2="#E9B44C")
    add("tx_autac", "Autophagy-targeting degrader", "AUTAC ATTEC AUTOTAC LC3 autophagosome degradation chimera",
        path("M108,14 C70,6 40,30 44,66 C48,104 96,116 128,96 C148,82 152,56 144,40 C138,32 132,38 134,46 C140,70 126,92 98,94 C72,96 62,80 62,64 C62,40 82,28 106,32 C120,34 122,16 108,14Z", fill=D, sw=2.8) + prot_(100, 62, 20, F, 4) + linker([(82, 66), (50, 74), (34, 58)]) + war(84, 66) + war(32, 56, 10, F2), fill2="#E9B44C")
    add("tx_ribotac", "RNA-degrading chimera (RIBOTAC)", "small molecule recruits RNase L targeted RNA degradation",
        ds("M6,96 C20,96 26,92 28,70 C30,40 14,40 20,22 C28,6 56,8 60,24 C64,40 48,44 50,70 C52,94 66,96 90,96 C112,96 128,88 158,96", F, 6) + "".join(line(28, y, 50, y, O, 2.2) for y in (54, 66, 78)) + war(40, 30, 10, A) + linker([(48, 30), (74, 40), (92, 40)]) + prot_(116, 48, 27, D, 3) + path("M100,70 l8,12 M112,72 l0,14", fill=N, stroke=O, sw=3))
    add("tx_dubtac", "Deubiquitinase-targeting chimera", "DUBTAC targeted protein stabilisation deubiquitination",
        prot_(36, 70, 28, F, 2) + prot_(122, 70, 28, D, 6) + linker([(62, 76), (79, 86), (96, 74)]) + war(62, 76) + war(96, 74, 9, F2) + chain([(30, 46), (24, 28)], 8, F2) + ub(46, 10, 8) + ub(66, 12, 8) + line(54, 10, 58, 10, O, 2.6) + carrow(30, 20, 36, 8, 38, 8, O, 2.4, 6))
    add("tx_abtac", "Membrane-protein degrader antibody", "AbTAC PROTAB bispecific E3 ligase RNF43 ZNRF3 cell surface degradation",
        membrane(2, 160, 92, 18, D) + rect(30, 78, 16, 50, rx=7, fill=F, sw=2.4) + prot_(38, 70, 16, F, 2) + rect(112, 78, 16, 50, rx=7, fill=F2, sw=2.4) + prot_(120, 70, 16, F2, 5) + ab(79, 28, .66, 180, A, A, 2.6) + chain([(38, 128), (38, 140), (52, 146), (66, 142)], 7, A), detail="#F2C9A0", fill2="#81B29A")
    # ---------------------------------------------------------------- inhibitor modes
    enz = lambda: path("M24,30 C44,4 92,6 116,28 C132,44 128,62 108,62 L92,48 L80,64 L94,80 L112,70 C134,72 134,104 108,118 C80,134 34,128 16,100 C0,76 6,52 24,30Z", fill=F, sw=3)
    add("tx_competitive_inhibitor", "Competitive inhibitor", "orthosteric active site blocker substrate competition enzyme",
        enz() + poly([(92, 48), (108, 62), (112, 70), (94, 80), (80, 64)], fill=A, sw=2.4) + poly([(142, 36), (158, 50), (162, 58), (144, 68), (130, 52)], fill=D, sw=2.4) + line(126, 40, 150, 76, O, 5) + line(126, 40, 150, 76, A, 2.6))
    add("tx_allosteric_inhibitor", "Allosteric inhibitor", "allosteric pocket non-competitive inhibitor conformational change",
        enz() + circ(30, 40, 14, fill=A, sw=2.6) + poly([(128, 44), (144, 58), (148, 66), (130, 76), (116, 60)], fill=D, sw=2.4) + carrow(122, 34, 140, 14, 158, 30, O, 2.4, 7) + line(152, 40, 164, 52, A, 4) + line(164, 40, 152, 52, A, 4))
    add("tx_covalent_inhibitor", "Covalent inhibitor", "irreversible warhead acrylamide cysteine KRAS G12C BTK",
        enz() + poly([(86, 52), (114, 56), (118, 70), (96, 78), (80, 64)], fill=A, sw=2.4) + line(80, 64, 62, 70, O, 7) + line(80, 64, 62, 70, F2, 3.4) + circ(54, 74, 11, fill=F2, sw=2.4) + text("S", 54, 74, 11))
    add("tx_neutralising_blockade", "Ligand trap / neutralisation", "antibody blocks ligand receptor interaction antagonist cytokine neutralisation",
        membrane(2, 150, 106, 18, D) + path("M58,106 V76 Q58,66 66,66 Q70,82 76,82 Q82,82 86,66 Q94,66 94,76 V106Z", fill=F, sw=2.6) + prot_(58, 38, 14, F2, 3) + ab(98, 28, .5, -128, A, A, 2.4) + line(70, 54, 82, 62, O, 4.4) + line(82, 54, 70, 62, O, 4.4), detail="#F2C9A0")
    add("tx_receptor_agonist", "Receptor agonist", "agonist activation signalling GPCR drug",
        membrane(2, 150, 70, 18, D) + path("M56,100 V60 Q56,46 66,46 Q68,62 76,62 Q84,62 86,46 Q96,46 96,60 V100 Q76,110 56,100Z", fill=F, sw=2.6) + circ(76, 46, 14, fill=A, sw=2.6) + "".join(line(*pol(76, 108, 8, a), *pol(76, 108, 22, a), O, 3) for a in (50, 90, 130)) + spark(76, 46, 26, A, 8, 2), detail="#F2C9A0")
    add("tx_peptide_drug_conjugate", "Peptide–drug conjugate", "PDC targeting peptide linker payload radioligand",
        (lambda pts: pline(pts, O, 3) + "".join(circ(x, y, 10, fill=F if i % 2 else D, sw=2.2) for i, (x, y) in enumerate(pts)))([(16, 36), (30, 18), (52, 14), (68, 28), (64, 50), (44, 56)]) + linker([(74, 30), (90, 36), (100, 28), (114, 34)]) + poly(starpts(130, 36, 18, 9, 8), fill=A, sw=2.4))
    add("tx_small_molecule_conjugate", "Small molecule–drug conjugate", "SMDC folate PSMA ligand linker payload targeted",
        hexagon(22, 40, 17, D) + hexagon(48, 25, 17, D) + linker([(64, 32), (80, 40), (92, 32), (106, 40)]) + poly(starpts(124, 40, 19, 10, 8), fill=A, sw=2.4))
    add("tx_prodrug_activation", "Prodrug activation", "prodrug enzyme cleavage active drug ADEPT GDEPT",
        hexagon(24, 40, 18, A) + rect(40, 30, 20, 20, rx=4, fill=F2, sw=2.4) + arrow(70, 40, 112, 40, O, 3, 10) + path("M80,16 q16,-10 20,4 q-2,14 -16,8 l-2,-8 6,2Z", fill=D, sw=2.2) + hexagon(132, 40, 18, A) + spark(132, 40, 29, A, 10, 2.4) + rect(150, 62, 18, 18, rx=4, fill=F2, sw=2.2))
    # ---------------------------------------------------------------- oligonucleotides and RNA
    add("tx_splice_switching_aso", "Splice-switching oligonucleotide", "SSO exon skipping inclusion antisense pre-mRNA nusinersen-like DMD SMA",
        line(4, 70, 196, 70, O, 3.4) + "".join(rect(x, 58, w, 24, rx=4, fill=c, sw=2.4) for x, w, c in [(10, 36, F), (80, 36, D), (152, 36, F)]) + nt(72, 40, 6, 9, A, 10) + carrow(46, 90, 98, 126, 152, 90, O, 2.8, 8))
    add("tx_antagomir", "Anti-miR / miRNA mimic", "antagomir microRNA inhibitor oligonucleotide miRNA",
        nt(20, 30, 10, 11, F, 12) + nt(24, 70, 10, 11, A, 12, True) + line(146, 34, 164, 52, O, 5) + line(164, 34, 146, 52, O, 5))
    add("tx_sarna_activation", "RNA activation (saRNA)", "small activating RNA promoter gene upregulation",
        line(4, 74, 180, 74, O, 3.4) + pline([(92, 74), (92, 40), (112, 40)], O, 3) + head(124, 40, 0, 11) + rect(112, 62, 60, 24, rx=5, fill=D, sw=2.4) + nt(22, 36, 6, 9, A, 9) + nt(22, 50, 6, 9, F, 9, False) + carrow(60, 20, 80, 8, 96, 26, O, 2.4, 7) + arrow(152, 50, 152, 18, A, 6, 14))
    add("tx_circular_rna", "Circular RNA therapeutic", "circRNA closed loop translation stable",
        circ(66, 66, 50, fill=N, stroke=O, sw=12) + circ(66, 66, 50, fill=N, stroke=F, sw=7) + "".join(line(*pol(66, 66, 45, a), *pol(66, 66, 34, a), O, 2.6) for a in range(0, 360, 20) if not 250 < a < 300) + stroke(arc(66, 66, 50, -60, 10), A, 7) + circ(*pol(66, 66, 50, -90), 9, fill=F2, sw=2.4))
    add("tx_self_amplifying_rna", "Self-amplifying RNA", "saRNA replicon alphavirus vaccine replicase",
        circ(10, 40, 8, fill=F2, sw=2.2) + rect(18, 32, 74, 16, rx=4, fill=D, sw=2.4) + rect(92, 32, 44, 16, rx=4, fill=A, sw=2.4) + wave(136, 40, 184, 40, 4, 3, O, 3) + carrow(96, 26, 66, -6, 36, 26, O, 2.8, 8))
    add("tx_in_vitro_transcribed_mrna", "Modified mRNA (cap, UTRs, poly-A)", "mRNA therapeutic design 5' cap UTR coding sequence pseudouridine polyA",
        circ(12, 30, 10, fill=F2, sw=2.4) + rect(22, 23, 26, 14, rx=3, fill=D, sw=2.4) + rect(48, 18, 76, 24, rx=5, fill=A, sw=2.4) + rect(124, 23, 26, 14, rx=3, fill=D, sw=2.4) + "".join(circ(157 + 9 * i, 30, 4.6, fill=F, sw=1.8) for i in range(5)) + "".join(line(x, 24, x, 36, O, 1.6) for x in (62, 76, 90, 104)))
    cas = lambda x, y, c=F: path("M%s c10,-26 50,-30 74,-12 c22,16 22,52 -2,66 c-22,14 -62,12 -76,-10 c-8,-14 -2,-30 4,-44Z" % P(x, y), fill=c, sw=2.8)
    add("tx_crispr_activation", "CRISPR activation (CRISPRa)", "dCas9 VP64 activator gene upregulation epigenetic editing",
        line(4, 96, 170, 96, O, 3.4) + cas(26, 58) + nt(42, 92, 7, 8, A, 8, True) + prot_(120, 48, 20, D, 4) + line(100, 56, 106, 52, O, 3) + pline([(140, 96), (140, 70), (152, 70)], O, 3) + head(164, 70, 0, 10) + arrow(164, 56, 164, 26, D, 6, 14), detail="#6FCB6B")
    add("tx_crispr_interference", "CRISPR interference (CRISPRi)", "dCas9 KRAB repressor gene silencing epigenetic",
        line(4, 96, 170, 96, O, 3.4) + cas(26, 58) + nt(42, 92, 7, 8, A, 8, True) + prot_(120, 48, 20, D, 4) + line(100, 56, 106, 52, O, 3) + pline([(140, 96), (140, 70), (152, 70)], O, 3) + head(164, 70, 0, 10) + line(150, 56, 170, 76, A, 6) + line(170, 56, 150, 76, A, 6), detail="#9A8FD6")
    add("tx_epigenome_editor", "Epigenome editor", "dCas9 DNMT3A TET1 p300 methylation acetylation editing",
        line(4, 100, 176, 100, O, 3.4) + cas(16, 62) + nt(32, 96, 7, 8, A, 8, True) + prot_(114, 54, 22, D, 2) + "".join(line(x, 100, x, 84, O, 2.4) + circ(x, 78, 7, fill=F2, sw=2) for x in (136, 154, 170)))
    add("tx_cas13_rna_targeting", "RNA-targeting CRISPR (Cas13)", "Cas13 RNA knockdown collateral diagnostics",
        path("M24,40 c14,-30 72,-34 96,-8 c24,24 12,60 -18,68 c-34,10 -82,4 -86,-24 c-2,-14 2,-24 8,-36Z", fill=D, sw=2.8) + wave(2, 66, 158, 66, 6, 4, A, 4.4) + nt(46, 52, 7, 9, F, 8) + path("M96,82 l10,14 M112,80 l0,16", fill=N, stroke=O, sw=3.4))
    add("tx_cas12_cleavage", "Cas12 nuclease", "Cas12a Cpf1 staggered cut CRISPR",
        path("M20,34 c18,-30 90,-30 112,0 c16,24 2,62 -30,68 c-40,8 -84,0 -90,-30 c-3,-14 2,-26 8,-38Z", fill=F, sw=2.8) + ds("M2,58 H62 L76,48 H100 L112,58 H158", F2, 4) + ds("M2,74 H62 L76,84 H100 L112,74 H158", F2, 4) + nt(64, 62, 5, 9, A, 7) + path("M114,46 l8,8 M114,86 l8,-8", fill=N, stroke=O, sw=3.6))
    add("tx_rna_editing", "RNA editing oligonucleotide", "ADAR A-to-I editing guide RNA recruiting",
        wave(4, 76, 180, 76, 5, 4, F, 4.4) + nt(54, 56, 9, 9, A, 8) + prot_(96, 26, 25, D, 3) + star(96, 76, 9, F2, 6, .5, 2) + text("A", 34, 108, 14) + arrow(48, 108, 62, 108, O, 2.6, 7) + text("I", 76, 108, 14))
    add("tx_shrna_vector", "shRNA knockdown", "short hairpin RNA interference lentiviral silencing Dicer",
        ds("M16,110 V46 C-6,22 10,4 34,4 C58,4 74,22 52,46 V110", F, 6) + "".join(line(19, y, 49, y, O, 2.4) for y in (52, 66, 80, 94)) + carrow(70, 54, 92, 36, 112, 54, O, 2.8, 8) + nt(108, 70, 6, 9, A, 9) + nt(108, 92, 6, 9, F, 9, True))
    # ---------------------------------------------------------------- delivery
    add("tx_exosome_delivery", "Engineered extracellular vesicle", "exosome EV drug delivery loaded cargo surface display",
        circ(66, 66, 48, fill=N, stroke=O, sw=12) + circ(66, 66, 48, fill=N, stroke=F, sw=7) + "".join(line(*pol(66, 66, 52, a), *pol(66, 66, 64, a), O, 3) + circ(*pol(66, 66, 66, a), 6, fill=D, sw=2) for a in (-90, -18, 54, 126, 198)) + wave(40, 50, 92, 50, 5, 3, A, 3.4) + hexagon(52, 78, 9, A) + hexagon(78, 84, 9, F2) + prot_(84, 66, 10, D, 3))
    add("tx_virus_like_particle", "Virus-like particle", "VLP delivery vaccine nonreplicating capsid eVLP",
        "".join(circ(*pol(66, 66, 46, a), 11.5, fill=F, sw=2.4) for a in range(0, 360, 30)) + "".join(line(*pol(66, 66, 55, a), *pol(66, 66, 66, a), O, 2.8) + circ(*pol(66, 66, 68, a), 6, fill=A, sw=2) for a in range(15, 360, 60)) + circ(66, 66, 34, fill=F2, sw=2.2) + prot_(56, 60, 11, D, 2) + wave(54, 80, 84, 74, 4, 2, A, 3))
    add("tx_gold_nanoparticle", "Gold nanoparticle", "AuNP functionalised ligands imaging photothermal",
        "".join(line(*pol(66, 66, 36, a), *pol(66, 66, 56, a), O, 3) + circ(*pol(66, 66, 59, a), 6, fill=A if i % 3 == 0 else D, sw=2) for i, a in enumerate(range(0, 360, 30))) + circ(66, 66, 38, fill=F2, sw=3) + ell(54, 52, 13, 9, fill=N, stroke=F, sw=4) , fill="#FFF1C9")
    add("tx_dendrimer", "Dendrimer", "branched polymer nanocarrier PAMAM",
        "".join(line(66, 66, *pol(66, 66, 24, a), O, 3) + "".join(line(*pol(66, 66, 24, a), *pol(66, 66, 44, a + d), O, 2.6) + "".join(line(*pol(66, 66, 44, a + d), *pol(66, 66, 62, a + d + e), O, 2.2) + circ(*pol(66, 66, 62, a + d + e), 5, fill=A, sw=1.8) for e in (-8, 8)) + circ(*pol(66, 66, 44, a + d), 5.4, fill=D, sw=1.8) for d in (-18, 18)) + circ(*pol(66, 66, 24, a), 6.4, fill=F, sw=2) for a in (-90, 30, 150)) + circ(66, 66, 10, fill=F2, sw=2.4))
    add("tx_hydrogel_depot", "Hydrogel depot", "sustained release injectable scaffold controlled delivery biomaterial",
        blob(70, 64, 56, 10, .1, 7, fill=F, sw=2.8, fill_opacity=.75) + "".join(stroke(d, O, 1.8, stroke_opacity=.55) for d in ["M22,48 q30,20 60,-4 t40,6", "M18,76 q26,-20 50,2 t52,-2", "M42,18 q20,30 -2,52 t10,44", "M88,18 q-20,30 4,50 t-6,44"]) + "".join(hexagon(x, y, 7, A) for x, y in [(44, 46), (84, 40), (64, 70), (96, 80), (46, 96), (112, 56)]) + hexagon(140, 40, 6, A) + hexagon(148, 70, 6, A) + arrow(128, 66, 150, 54, O, 2.4, 7))
    add("tx_electroporation_delivery", "Electroporation", "nucleofection gene delivery pulse cell engineering transfection",
        rect(4, 8, 14, 112, rx=3, fill=D, sw=2.6) + rect(130, 8, 14, 112, rx=3, fill=D, sw=2.6) + text("+", 11, 64, 12) + text("-", 137, 64, 12) + circ(74, 64, 38, fill=F, sw=3, stroke_dasharray="18 7") + circ(74, 70, 13, fill=A, sw=2.2) + "".join(circ(x, y, 7, fill=N, stroke=F2, sw=3.4) for x, y in [(30, 30), (58, 42), (112, 96)]) + path("M80,-4 L66,22 h9 l-5,18 l22,-28 h-10 l7,-12Z", fill=F2, sw=2))
    add("tx_in_vivo_car", "In vivo cell engineering", "in vivo CAR-T targeted lipid nanoparticle T cell reprogramming",
        circ(32, 34, 24, fill=F2, sw=2.6) + circ(32, 34, 17, fill=N, sw=1.8, stroke_dasharray="4 3") + wave(22, 34, 44, 34, 4, 2, A, 3) + ab(52, 52, .26, 132, D, D, 2) + carrow(64, 26, 100, 8, 112, 44, O, 3, 10) + cell(112, 82, 38, F, A, seed=3, nr=.5) + "".join(line(*pol(112, 82, 36, a), *pol(112, 82, 48, a), O, 4) + circ(*pol(112, 82, 50, a), 5.6, fill=D, sw=1.8) for a in (-40, 10, 60, 120)))
    # ---------------------------------------------------------------- cell manufacturing and procedures
    add("tx_apheresis", "Apheresis / leukapheresis", "cell collection leukapack blood separation machine CAR-T manufacturing",
        box(52, 18, 68, 88, 8, F) + circ(86, 48, 20, fill=F2, sw=2.6) + circ(86, 48, 7, fill=D, sw=2) + rect(64, 78, 44, 14, rx=4, fill=D, sw=2) + tube("M52,40 C24,40 30,8 6,10", 5, A, 1.8) + tube("M52,70 C26,70 30,104 6,102", 5, A, 1.8) + tube("M120,42 H134 V54", 4, F2, 1.6) + path("M124,54 h22 v32 q0,8 -11,8 q-11,0 -11,-8Z", fill=F2, sw=2.4) + rect(56, 106, 60, 8, rx=3, fill=D, sw=2), fill2="#F6D7B0", detail="#81B29A")
    add("tx_cryobag", "Cryopreserved cell product", "cryobag frozen cell therapy dose bag liquid nitrogen",
        rect(20, 26, 92, 108, rx=14, fill=F, sw=3) + rect(32, 62, 68, 60, rx=8, fill=A, sw=2, fill_opacity=.45) + "".join(circ(x, y, 7, fill=A, sw=1.6) for x, y in [(46, 80), (70, 74), (86, 92), (56, 100), (76, 108)]) + rect(38, 36, 56, 18, rx=3, fill=F2, sw=2) + "".join(rect(x, 8, 12, 20, rx=4, fill=F2, sw=2.2) for x in (38, 82)) + "".join(line(*pol(132, 46, 0, a), *pol(132, 46, 18, a), D, 3.4) for a in range(0, 360, 60)), fill2="#FFFFFF", detail="#5BA8E0")
    add("tx_cell_manufacturing", "Cell therapy manufacturing", "autologous CAR-T workflow collect engineer expand infuse vein to vein",
        "".join(carrow(*pol(80, 80, 58, a + 22), *pol(80, 80, 74, a + 45), *pol(80, 80, 58, a + 68), O, 3, 9) for a in (-90, 0, 90, 180))
        + circ(80, 16, 13, fill=F2, sw=2.4) + path("M64,44 q0,-15 16,-15 q16,0 16,15Z", fill=F2, sw=2.4) + circ(142, 80, 17, fill=F, sw=2.4) + wave(130, 80, 154, 80, 4, 2, A, 3) + "".join(circ(x, y, 11, fill=F, sw=2.2) + circ(x, y, 4, fill=A, stroke=None) for x, y in [(70, 148), (92, 146), (80, 130)]) + path("M6,62 h24 v32 q0,8 -12,8 q-12,0 -12,-8Z", fill=A, sw=2.4) + rect(12, 54, 12, 8, rx=2, fill=F2, sw=2))
    add("tx_suicide_switch", "Safety switch (inducible caspase)", "iCasp9 kill switch dimeriser cell therapy safety",
        prot_(34, 64, 24, F, 2) + prot_(98, 64, 24, F, 2) + hexagon(66, 30, 13, F2) + line(46, 46, 58, 36, O, 3.6) + line(86, 46, 74, 36, O, 3.6) + "".join(poly(starpts(x, y, 11, 5, 6), fill=A, sw=2) for x, y in [(40, 108), (68, 118), (96, 106)]) + arrow(66, 70, 66, 98, O, 3, 9))
    add("tx_gene_therapy_in_vivo", "In vivo versus ex vivo gene therapy", "gene delivery patient cells transduction infusion",
        circ(26, 14, 11, fill=F, sw=2.4) + path("M8,54 Q8,28 26,28 Q44,28 44,54 V78 H36 V108 H16 V78 H8Z", fill=F, sw=2.4) + arrow(82, 36, 50, 46, A, 4, 11) + poly(regpts(100, 30, 15, 6), fill=D, sw=2.4) + circ(132, 84, 25, fill=F2, sw=2.6) + circ(132, 90, 9, fill=D, sw=2) + carrow(52, 80, 72, 108, 102, 96, O, 3, 9) + carrow(120, 24, 148, 30, 138, 56, O, 3, 9))
    # ---------------------------------------------------------------- vaccines
    vial = lambda x, y: rect(x, y, 40, 56, rx=8, fill=F, sw=2.8) + rect(x + 8, y - 12, 24, 13, rx=2, fill=F, sw=2.4) + rect(x + 5, y - 20, 30, 10, rx=3, fill=D, sw=2.4) + rect(x + 1.4, y + 30, 37.2, 24, rx=6, fill=A, stroke=None, fill_opacity=.45)
    add("tx_vaccine_subunit", "Subunit / protein vaccine", "recombinant antigen adjuvant vaccine",
        vial(8, 30) + prot_(78, 32, 17, A, 3) + prot_(96, 66, 14, A, 5) + "".join(poly(regpts(x, y, 8, 4), fill=F2, sw=2) for x, y in [(66, 62), (112, 36), (74, 88), (108, 94)]))
    add("tx_vaccine_inactivated", "Inactivated or attenuated vaccine", "whole virus killed live attenuated vaccine",
        vial(8, 30) + circ(100, 56, 30, fill=A, sw=2.8, stroke_dasharray="7 5") + "".join(line(*pol(100, 56, 30, a), *pol(100, 56, 40, a), O, 3) + circ(*pol(100, 56, 42, a), 5, fill=F2, sw=2) for a in range(0, 360, 45)) + line(86, 42, 114, 70, O, 5) + line(114, 42, 86, 70, O, 5))
    add("tx_neoantigen_vaccine", "Personalised neoantigen vaccine", "cancer vaccine neoepitope tumour mutation individualised",
        vial(8, 30) + (lambda pts: pline(pts, O, 3) + "".join(circ(x, y, 9, fill=A if i == 3 else D, sw=2.2) for i, (x, y) in enumerate(pts)))([(66, 46), (80, 36), (96, 40), (108, 52), (122, 58), (136, 48), (146, 34)]) + star(108, 52, 16, A, 8, .62, 2) + circ(108, 92, 14, fill=F2, sw=2.4) + path("M90,118 q0,-13 18,-13 q18,0 18,13Z", fill=F2, sw=2.4))
    add("tx_dendritic_vaccine", "Dendritic cell vaccine", "DC vaccine antigen loaded sipuleucel cancer immunotherapy",
        "".join(tube("M70,70 Q%s %s" % (P(*pol(70, 70, 40, a + 16)), P(*pol(70, 70, 62, a))), 11, F, 2.4) for a in range(-90, 270, 60)) + blob(70, 70, 34, 9, .12, 3, fill=F, sw=2.6) + blob(62, 76, 14, 8, .18, 4, fill=D, sw=2) + "".join(poly(regpts(x, y, 6.4, 4), fill=A, sw=1.8) for x, y in [(84, 56), (90, 76), (72, 50)]) + syringe(108, 112, 45, .5, A), fill="#B39DDB", detail="#7A5FA8")
    # ---------------------------------------------------------------- radiation, energy, devices
    add("tx_radiotherapy_linac", "Radiotherapy (linear accelerator)", "external beam radiation therapy linac oncology",
        path("M96,8 H140 Q152,8 152,20 V110 H124 V36 H84 V18Z", fill=F, sw=2.8) + rect(46, 10, 44, 34, rx=7, fill=F, sw=2.8) + rect(56, 44, 24, 10, rx=3, fill=D, sw=2.4) + path("M60,54 L44,96 H92 L76,54Z", fill=F2, stroke=None, fill_opacity=.55) + rect(8, 96, 108, 11, rx=5, fill=D, sw=2.4) + rect(52, 107, 20, 22, fill=F, sw=2.4) + circ(20, 86, 9, fill=A, sw=2.4) + path("M32,96 Q34,82 50,82 H94 Q104,86 104,96Z", fill=A, sw=2.4) + rect(30, 129, 122, 9, rx=3, fill=D, sw=2.4))
    add("tx_radiation_beam", "Ionising radiation", "irradiation X-ray gamma DNA damage radiotherapy dose",
        circ(30, 66, 8, fill=F2, sw=2.4) + "".join(path("M%s L%s A36 36 0 0 1 %s L%s A12 12 0 0 0 %sZ" % (P(*pol(30, 66, 12, a - 28)), P(*pol(30, 66, 30, a - 28)), P(*pol(30, 66, 30, a + 28)), P(*pol(30, 66, 12, a + 28)), P(*pol(30, 66, 12, a - 28))), fill=F2, sw=2.4) for a in (-90, 30, 150)) + wave(66, 46, 112, 56, 5, 3, A, 3.4) + wave(66, 80, 112, 74, 5, 3, A, 3.4) + head(122, 58, 14, 10, A) + head(122, 73, -8, 10, A) + cell(152, 66, 26, F, D, seed=4))
    add("tx_photodynamic_therapy", "Photodynamic / photothermal therapy", "PDT light activated photosensitiser laser optogenetics",
        path("M10,10 L34,4 L44,28 L22,38Z", fill=D, sw=2.6) + path("M32,32 L100,70 L74,104Z", fill=A, stroke=None, fill_opacity=.45) + cell(108, 98, 32, F, D, seed=2) + "".join(circ(x, y, 5, fill=F2, sw=1.8) + spark(x, y, 11, F2, 6, 2) for x, y in [(94, 88), (118, 84), (112, 112)]), accent="#E94F64")
    add("tx_focused_ultrasound", "Focused ultrasound", "HIFU sonoporation blood-brain barrier opening microbubbles",
        path("M4,28 Q34,70 4,112 L20,112 Q52,70 20,28Z", fill=D, sw=2.6) + "".join(stroke(arc(36, 70, r, -34, 34), A, 3.4) for r in (16, 34, 52)) + circ(106, 70, 6, fill=A, sw=2) + spark(106, 70, 18, A, 8, 2.4) + "".join(circ(x, y, r, fill=F2, sw=2.2) + circ(x - r * .3, y - r * .3, r * .25, fill=N, sw=1) for x, y, r in [(120, 46, 10), (130, 88, 7), (102, 106, 9), (126, 68, 5)]), fill2="#DCEBFA")
    add("tx_insulin_pen", "Injection pen", "insulin GLP-1 pen injector self-administration diabetes obesity",
        T(rect(20, -12, 86, 24, rx=8, fill=F, sw=2.6) + rect(106, -10, 40, 20, rx=4, fill=F2, sw=2.6) + "".join(line(x, -10, x, -3, O, 1.6) for x in range(112, 144, 7)) + rect(56, -6, 26, 12, rx=3, fill=F2, sw=2) + rect(8, -13, 14, 26, rx=4, fill=A, sw=2.4) + rect(146, -6, 10, 12, rx=2, fill=A, sw=2) + line(146, 0, 164, 0, O, 2.4), 0, 0, -38), fill2="#FFFFFF")
    add("tx_insulin_pump", "Wearable pump", "insulin pump patch pump continuous subcutaneous infusion CGM",
        rect(10, 16, 76, 96, rx=14, fill=F, sw=3) + rect(20, 28, 56, 34, rx=5, fill=F2, sw=2.2) + pline([(24, 52), (34, 48), (44, 54), (54, 40), (62, 44), (72, 36)], D, 3) + "".join(circ(x, 82, 8, fill=D, sw=2.2) for x in (30, 66)) + tube("M86,90 C120,100 96,30 130,38", 4, A, 1.6) + circ(140, 46, 16, fill=F, sw=2.6) + circ(140, 46, 6, fill=A, sw=2), fill2="#FFFFFF")
    add("tx_nebuliser", "Nebuliser", "aerosol inhaled delivery lung mask",
        path("M14,66 C14,34 44,30 62,44 L78,58 V88 L62,96 C40,108 14,98 14,66Z", fill=F, sw=2.8, fill_opacity=.7) + rect(76, 60, 30, 26, rx=4, fill=D, sw=2.6) + path("M84,86 H100 L96,114 H88Z", fill=A, sw=2.4) + tube("M92,114 C92,140 130,142 140,122", 6, D, 1.8) + rect(126, 92, 30, 32, rx=6, fill=F, sw=2.6) + "".join(circ(x, y, r, fill=A, stroke=None, fill_opacity=.75) for x, y, r in [(84, 48, 5), (72, 34, 4), (90, 30, 6), (66, 18, 3), (84, 12, 4.4), (102, 18, 3), (100, 44, 3)]))
    add("tx_deep_brain_stimulation", "Neurostimulator implant", "deep brain stimulation DBS electrode pacemaker neuromodulation",
        path("M62,6 C98,6 118,30 114,56 L124,70 C128,76 122,80 114,80 C114,96 108,102 92,100 L90,118 H42 V92 C20,80 10,62 14,44 C20,20 40,6 62,6Z", fill=F, sw=2.8) + line(62, 8, 70, 62, O, 4) + "".join(circ(*p_, 4.4, fill=A, sw=1.6) for p_ in [(68, 46), (70, 58)]) + tube("M62,8 C28,10 26,70 40,96 C46,112 44,126 60,132", 3.4, F2, 1.4) + rect(60, 122, 34, 26, rx=8, fill=D, sw=2.6) + spark(78, 58, 15, A, 8, 1.8))
    add("tx_stent", "Stent", "vascular stent drug eluting angioplasty",
        path("M6,18 H162 V76 H6Z", fill=F, stroke=None, fill_opacity=.45) + line(4, 16, 164, 16, O, 8) + line(4, 16, 164, 16, A, 4) + line(4, 78, 164, 78, O, 8) + line(4, 78, 164, 78, A, 4) + "".join(pline([(x + 11 * (i % 2), 24 + 9.4 * i) for i in range(6)], O, 5.6) + pline([(x + 11 * (i % 2), 24 + 9.4 * i) for i in range(6)], F2, 2.8) for x in range(26, 130, 18)) + line(26, 24, 134, 24, O, 2.4) + line(37, 71, 145, 71, O, 2.4), fill="#F4A6A6", fill2="#C9D1DC")
