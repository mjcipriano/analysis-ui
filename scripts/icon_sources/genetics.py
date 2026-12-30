"""Genetics and genomics: chromosomes and their rearrangements, alleles,
constructs, recombination, cloning and DNA damage (writes
backend/analysis_ui/icons/genetics.json).

Slots: fill = the first DNA or chromosome, accent = the changed or inserted
part, detail = a second partner or regulatory element, fill2 = pale parts."""
import math, random

from kit import *

L = lib.Lib("Genetics & genomics", 31, "genetics.json")
add = fitter(L, fill="#7B8CDE", accent="#E07A5F", detail="#81B29A", fill2="#FFFFFF")


def arm(x, y0, y1, w, col):
    return rect(x - w / 2, y0, w, y1 - y0, rx=w / 2, fill=col, sw=2.2)


def chromatid(x, top=6, bottom=110, cen=48, w=13, col=F, bands=(), shade=True):
    """A single chromosome drawn as two arms with a waist at the centromere; bands = (y0, y1, colour)."""
    h = w / 2
    d = ("M%s C%s %s %s C%s %s %s C%s %s %s C%s %s %s C%s %s %s C%s %s %sZ" %
         (P(x - h, top + h), P(x - h, top - 1), P(x + h, top - 1), P(x + h, top + h),
          P(x + h, cen - 12), P(x + h * .45, cen - 5), P(x + h * .45, cen),
          P(x + h * .45, cen + 5), P(x + h, cen + 12), P(x + h, bottom - h),
          P(x + h, bottom + 1), P(x - h, bottom + 1), P(x - h, bottom - h),
          P(x - h, cen + 12), P(x - h * .45, cen + 5), P(x - h * .45, cen),
          P(x - h * .45, cen - 5), P(x - h, cen - 12), P(x - h, top + h)))
    s = path(d, fill=col, sw=2.4)
    for y0, y1, c in bands:
        s += rect(x - h + 1.2, y0, w - 2.4, y1 - y0, fill=c, stroke=None)
    s += path(d, fill=N, sw=2.4)
    if shade: s += line(x - h * .45, top + 6, x - h * .45, cen - 14, F2, 1.8, stroke_opacity=.7)
    return s


def xchrom(x, y, s=1.0, col=F, bands=()):
    """A replicated chromosome: two sister chromatids crossing at the centromere. Bands are relative to it (-40..58)."""
    q = chromatid(0, -44, 58, 0, 12.5, col, bands)
    return T(T(q, -2.5, 0, -17) + T(q, 2.5, 0, 17) + circ(0, 0, 6, fill=O, stroke=None), x, y, 0, s)


add("gen_homologous_pair", "Homologous chromosomes", "maternal paternal pair diploid alleles",
    xchrom(30, 60, 1, F) + xchrom(84, 60, 1, A))
add("gen_crossover", "Chromosomal crossover", "meiotic recombination chiasma linkage",
    chromatid(20, 6, 112, 52, 14, F) + path("M36,8 C36,40 48,60 62,76 C70,86 74,96 74,110 H60 C60,98 58,90 50,82 C34,66 22,46 22,8Z", fill=F, sw=2.4) if False else
    "".join(tube(d, 11, c, 2.2) for d, c in [("M14,8 V112", F), ("M36,8 C36,56 66,64 66,112", F), ("M66,8 C66,56 36,64 36,112", A), ("M88,8 V112", A)]) + circ(51, 60, 7, fill=N, sw=2.2, stroke_dasharray="4 3"))
add("gen_translocation", "Chromosomal translocation", "fusion gene reciprocal rearrangement BCR-ABL Philadelphia",
    chromatid(14, 8, 108, 46, 15, F) + chromatid(38, 26, 108, 66, 15, A) + arrow(52, 62, 78, 62, O, 3, 9)
    + chromatid(92, 8, 108, 46, 15, F, [(80, 100, A), (100, 107, A)]) + chromatid(116, 26, 108, 66, 15, A, [(84, 107, F)]))
add("gen_deletion", "Chromosomal deletion", "loss of segment copy number loss",
    chromatid(14, 6, 112, 44, 16, F, [(70, 88, A)]) + arrow(28, 62, 54, 62, O, 3, 9) + chromatid(68, 6, 94, 44, 16, F) + T(rect(-8, -9, 16, 18, rx=4, fill=A, sw=2.2), 96, 92, 20) + carrow(78, 78, 92, 68, 96, 80, O, 2, 6))
add("gen_duplication", "Chromosomal duplication", "tandem duplication copy number gain amplification",
    chromatid(14, 6, 100, 40, 16, F, [(64, 80, A)]) + arrow(28, 58, 54, 58, O, 3, 9) + chromatid(68, 6, 118, 40, 16, F, [(64, 80, A), (84, 100, A)]))
add("gen_inversion", "Chromosomal inversion", "rearrangement reversed segment",
    chromatid(14, 6, 112, 40, 16, F, [(62, 76, A), (76, 90, D)]) + arrow(28, 58, 54, 58, O, 3, 9) + chromatid(68, 6, 112, 40, 16, F, [(62, 76, D), (76, 90, A)]) + carrow(84, 62, 100, 76, 84, 90, O, 2.4, 7))
add("gen_aneuploidy", "Trisomy (aneuploidy)", "extra chromosome copy number instability trisomy 21",
    xchrom(22, 56, .9) + xchrom(68, 56, .9) + xchrom(114, 56, .9, A))
add("gen_karyotype", "Karyotype", "chromosome set cytogenetics spread",
    rect(2, 2, 164, 128, rx=7, fill=F2, sw=2.6) + "".join(T(chromatid(-4, -h, h, -h * .25, 6.4, F, shade=False) + chromatid(4, -h, h, -h * .25, 6.4, F, shade=False), 18 + 27 * j, y) for y, h, k in [(30, 22, 6), (74, 17, 6), (110, 12, 6)] for j in range(k))
    + T(chromatid(0, -9, 9, -3, 6.4, A, shade=False), 162 - 8, 110) if False else
    rect(2, 2, 164, 128, rx=7, fill=F2, sw=2.6) + "".join(chromatid(x - 4, y - h, y + h, y - h * .25, 6.4, F, shade=False) + chromatid(x + 4, y - h, y + h, y - h * .25, 6.4, F, shade=False) for y, h in [(30, 22), (74, 17), (110, 12)] for x in [18 + 26 * j for j in range(5)])
    + chromatid(146, 98, 122, 106, 6.4, A, shade=False) + chromatid(155, 108, 122, 113, 6.4, A, shade=False))


def parent(x, y, t):
    return rect(x - 14, y - 11, 28, 22, rx=5, fill=F2, sw=1.8) + text(t, x, y, 12)


punnett = rect(36, 36, 84, 84, rx=3, fill=F2, sw=2.8) + rect(37.4, 37.4, 40, 40, fill=F, stroke=None, fill_opacity=.55) + rect(79, 37.4, 40, 40, fill=D, stroke=None, fill_opacity=.55) + rect(37.4, 79, 40, 40, fill=D, stroke=None, fill_opacity=.55) + rect(79, 79, 40, 40, fill=A, stroke=None, fill_opacity=.55)
punnett += line(78, 36, 78, 120, O, 2.4) + line(36, 78, 120, 78, O, 2.4)
for t, x, y in [("A", 57, 20), ("B", 99, 20), ("A", 20, 57), ("B", 20, 99)]:
    punnett += parent(x, y, t)
punnett += "".join(text(t, x, y, 13) for t, x, y in [("AA", 57, 57), ("AB", 99, 57), ("AB", 57, 99), ("BB", 99, 99)])
add("gen_punnett_square", "Punnett square", "Mendelian inheritance genotype cross segregation", punnett)


def duplex(y, x0=6, x1=150, col=F, mark=None, gap=14, pairs=12, mcol=A):
    """A straight duplex with base-pair rungs; mark = indices of changed pairs."""
    s = ""
    step = (x1 - x0 - 12) / (pairs - 1)
    for i in range(pairs):
        x = x0 + 6 + i * step
        c = mcol if mark and i in mark else F2
        s += rect(x - 3.4, y, 6.8, gap, rx=1.5, fill=c, sw=1.4)
    return s + tube("M%s H%s" % (P(x0, y), x1), 6, col, 1.8) + tube("M%s H%s" % (P(x0, y + gap), x1), 6, col, 1.8)


add("gen_snp", "Single-nucleotide variant (SNP)", "SNP SNV point mutation polymorphism variant",
    duplex(10, mark=()) + duplex(56, mark=(6,)) + star(89, 90, 9, A, 5, .48, 1.8))
add("gen_insertion", "Insertion (indel)", "insertion indel frameshift mutation",
    duplex(52, mark=(5, 6, 7)) + path("M64,44 L78,30 H92 L80,44", fill=N, stroke=O, sw=2.4) if False else
    duplex(56, mark=(5, 6)) + path("M62,32 L72,48 L82,32Z", fill=A, sw=2) + rect(60, 8, 24, 14, rx=3, fill=A, sw=2) + line(72, 22, 72, 32, O, 2.2))
add("gen_indel_deletion", "Deletion (indel)", "frameshift small deletion mutation",
    duplex(52, 6, 66, pairs=5) + duplex(52, 90, 150, pairs=5) + path("M66,66 Q78,96 90,66", fill=N, stroke=O, sw=2.4) + rect(66, 4, 24, 14, rx=3, fill=A, sw=2, stroke_dasharray="4 3") + arrow(78, 22, 78, 40, A, 3, 9))
add("gen_cnv", "Copy number variation", "CNV amplification gain loss",
    "".join(line(8, y, 156, y, O, 3) + "".join(rect(x, y - 9, 30, 18, rx=3, fill=c, sw=2.2) for x, c in zip(xs, cs)) for y, xs, cs in [(20, (20, 100), (F, D)), (54, (16, 52, 122), (F, F, D)), (88, (60,), (D,))]))

# ------------------------------------------------------------------ genes and constructs
def exon(x, w, y=30, col=F, h=26):
    return rect(x, y - h / 2, w, h, rx=3, fill=col, sw=2.4)


def tss(x, y=30, col=O):
    return pline([(x, y), (x, y - 26), (x + 16, y - 26)], col, 3) + head(x + 26, y - 26, 0, 10, col)


def loxp(x, y=30, col=A, ang=0):
    return poly([(x - 8, y - 11), (x + 10, y), (x - 8, y + 11)], fill=col, sw=2.2)


add("gen_structure_exons", "Gene structure (exons and introns)", "exon intron UTR promoter transcript locus",
    line(4, 40, 186, 40, O, 3) + tss(14, 40) + exon(34, 16, 40, F2, 18) + exon(50, 16, 40) + exon(88, 26, 40) + exon(132, 18, 40) + exon(162, 14, 40) + exon(176, 8, 40, F2, 18))
add("gen_floxed_allele", "Floxed allele", "loxP sites conditional knockout Cre-lox",
    line(4, 30, 176, 30, O, 3) + exon(16, 24) + loxp(60) + exon(74, 36, col=D) + loxp(124) + exon(144, 22))
add("gen_cre_recombination", "Cre–lox recombination", "conditional deletion excision Cre recombinase loxP",
    line(4, 24, 176, 24, O, 3) + exon(14, 22, 24) + loxp(56, 24) + exon(70, 38, 24, D) + loxp(124, 24) + exon(146, 22, 24) + arrow(90, 46, 90, 74, O, 3, 10) + prot(120, 60, 15, D, seed=2) + text("CRE", 152, 60, 12)
    + line(20, 98, 160, 98, O, 3) + exon(34, 24, 98) + loxp(90, 98) + exon(122, 24, 98) + circ(90, 144, 22, fill=N, stroke=O, sw=7.4) + circ(90, 144, 22, fill=N, stroke=D, sw=4) + loxp(90, 122))
add("gen_flp_frt", "FLP–FRT recombination", "flippase FRT sites conditional allele",
    line(4, 30, 176, 30, O, 3) + exon(14, 24) + rect(52, 20, 9, 20, fill=D, sw=2) + exon(70, 40, col=A) + rect(120, 20, 9, 20, fill=D, sw=2) + exon(142, 24) + text("FRT", 56, 54, 10) + text("FRT", 124, 54, 10))
add("gen_lox_stop_reporter", "Lox-stop-lox reporter", "lineage tracing Rosa26 tdTomato conditional reporter",
    line(4, 36, 196, 36, O, 3) + tss(12, 36) + loxp(46, 36) + poly(regpts(76, 36, 17, 8, -67.5), fill=A, sw=2.6) + text("STOP", 76, 36, 8, F2, 2) + loxp(108, 36) + exon(130, 52, 36, D) + spark(156, 8, 11, D, 8, 2.4), accent="#D1495B", detail="#6FAE7B", fill2="#FFFFFF")
add("gen_reporter_construct", "Reporter gene construct", "promoter GFP luciferase enhancer reporter assay",
    line(4, 36, 176, 36, O, 3) + rect(14, 26, 46, 20, rx=10, fill=D, sw=2.4) + tss(66, 36) + path("M94,24 H148 L164,36 L148,48 H94Z", fill=A, sw=2.6) + spark(136, 8, 10, A, 8, 2.2), accent="#6FCB6B", detail="#E9B44C")
add("gen_inducible_system", "Tet-inducible expression", "doxycycline Tet-On Tet-Off inducible promoter",
    line(4, 70, 190, 70, O, 3) + "".join(rect(x, 60, 9, 20, fill=D, sw=1.8) for x in (18, 30, 42, 54)) + tss(70, 70) + exon(104, 60, 70) + prot(36, 40, 17, A, seed=3) + hexagon(36, 14, 9, F2) + arrow(36, 24, 36, 30, O, 2, 5) + text("DOX", 70, 14, 11), accent="#E07A5F", detail="#E9B44C")
add("gen_operon", "Operon", "bacterial operator promoter polycistronic genes lac",
    line(4, 36, 196, 36, O, 3) + tss(10, 36) + rect(38, 28, 16, 16, fill=O, sw=1.6) + "".join(path("M%s h30 l12,12 l-12,12 h-30Z" % P(x, 24), fill=c, sw=2.4) for x, c in [(62, F), (108, A), (154, D)]))
add("gen_expression_cassette", "Polycistronic cassette (2A / IRES)", "bicistronic vector T2A P2A self-cleaving multigene",
    line(4, 36, 186, 36, O, 3) + tss(10, 36) + exon(40, 40, 36, F) + poly([(84, 26), (96, 36), (84, 46), (90, 36)], fill=F2, sw=2) + text("2A", 90, 14, 11) + exon(100, 40, 36, A) + exon(150, 26, 36, D, 18))
add("gen_library_pool", "Pooled guide library", "CRISPR screen sgRNA library barcodes lentiviral pool",
    "".join(line(x, y, x + 26, y, O, 3) + rect(x + 26, y - 6, 22, 12, rx=3, fill=c, sw=1.8) + wave(x + 48, y, x + 76, y, 4, 2, O, 2.4) for (x, y), c in zip([(6, 16), (62, 34), (14, 54), (74, 70), (4, 90), (58, 108)], [F, A, D, F2, A, F])), fill2="#E9B44C")
add("gen_barcode_lineage", "Lineage barcoding", "clonal tracing cellular barcodes clones",
    "".join(line(x1, y1, x2, y2, O, 3) for x1, y1, x2, y2 in [(80, 24, 40, 62), (80, 24, 120, 62), (40, 62, 18, 104), (40, 62, 62, 104), (120, 62, 98, 104), (120, 62, 142, 104)])
    + "".join(circ(x, y, 17, fill=F2, sw=2.6) + "".join(rect(x - 10 + 5.4 * i, y - 6, 4, 12, fill=c, stroke=None) for i, c in enumerate(cs)) for x, y, cs in [(80, 24, (F, F, F, F)), (40, 62, (F, A, F, F)), (120, 62, (F, F, D, F)), (18, 104, (F, A, F, F)), (62, 104, (F, A, F, A)), (98, 104, (F, F, D, F)), (142, 104, (D, F, D, F))]))
add("gen_hdr_template", "Homology-directed repair template", "donor template homology arms knock-in CRISPR",
    duplex(20, 6, 170, pairs=14) + path("M82,4 l12,44 M94,4 l-12,44", fill=N, stroke=A, sw=3.4) + line(24, 74, 152, 74, O, 3) + rect(24, 64, 34, 20, rx=4, fill=F, sw=2.4) + rect(58, 64, 60, 20, rx=4, fill=A, sw=2.4) + rect(118, 64, 34, 20, rx=4, fill=F, sw=2.4))
add("gen_knock_in", "Gene knock-in", "targeted insertion transgene safe harbour",
    line(4, 22, 62, 22, O, 3) + line(114, 22, 172, 22, O, 3) + exon(14, 34, 22) + exon(128, 34, 22) + exon(62, 52, 78, A) + carrow(88, 62, 100, 44, 90, 28, O, 3, 9) + path("M62,22 L88,30 L114,22", fill=N, stroke=O, sw=2.4))
add("gen_transposon", "Transposon", "transposable element jumping gene Sleeping Beauty piggyBac",
    line(4, 80, 180, 80, O, 3) + loxp(30, 80, D) + T(loxp(0, 0, D), 94, 80, 180) + exon(38, 50, 80, A) + carrow(62, 62, 100, 6, 146, 68, O, 3, 10) + line(146, 68, 146, 92, D, 4, stroke_dasharray="4 3"))
add("gen_retrotransposition", "Retrotransposition", "LINE-1 retrotransposon reverse transcription copy and paste",
    duplex(10, 6, 70, pairs=5, gap=12) + wave(84, 44, 144, 44, 7, 3, A, 3.4) + carrow(76, 14, 100, 12, 108, 32, O, 2.6, 8) + prot(122, 78, 20, D, seed=4) + carrow(100, 66, 84, 70, 72, 92, O, 2.6, 8) + duplex(100, 6, 70, pairs=5, gap=12, mcol=A, mark=(1, 2, 3)))

# ------------------------------------------------------------------ cloning
add("gen_sticky_ends", "Restriction digest (sticky ends)", "restriction enzyme EcoRI overhang cloning",
    path("M4,20 H74 V34 H50 V48 H4Z", fill=F, sw=2.6) + path("M82,20 H152 V48 H58 V34 H82Z", fill=A, sw=2.6) if False else
    path("M4,16 H70 V34 H44 V52 H4Z", fill=F, sw=2.6) + path("M94,16 H152 V52 H68 V34 H94Z", fill=A, sw=2.6) + "".join(line(x, 18, x, 32, O, 1.6) for x in (16, 30, 44, 58, 108, 122, 136)) + "".join(line(x, 36, x, 50, O, 1.6) for x in (16, 30, 80, 108, 122, 136)))
add("gen_blunt_ends", "Blunt-end cut", "restriction enzyme blunt ends",
    rect(4, 16, 66, 36, fill=F, sw=2.6) + rect(86, 16, 66, 36, fill=A, sw=2.6) + line(4, 34, 70, 34, O, 2) + line(86, 34, 152, 34, O, 2) + "".join(line(x, 18, x, 50, O, 1.6) for x in (18, 32, 46, 58, 100, 114, 128, 140)))
def ring(x, y, r, c, ins=None, w=7):
    s = circ(x, y, r, fill=N, stroke=O, sw=w + 4) + circ(x, y, r, fill=N, stroke=c, sw=w)
    if ins: s += stroke(arc(x, y, r, ins[0], ins[1]), ins[2], w, stroke_linecap="butt")
    return s


add("gen_ligation_cloning", "Cloning (insert ligation)", "plasmid insert ligase recombinant vector",
    ring(36, 56, 28, F) + rect(24, 20, 24, 16, fill=F2, stroke=None) + rect(20, 100, 32, 12, rx=3, fill=A, sw=2.4) + text("+", 36, 92, 13) + arrow(76, 56, 98, 56, O, 3, 9) + ring(134, 56, 28, F, (-135, -45, A)))
add("gen_assembly_overlap", "Overlap assembly", "Gibson assembly homology fragments multi-part cloning",
    "".join(rect(x, y, 56, 14, rx=3, fill=c, sw=2.4) for x, y, c in [(6, 8, F), (50, 26, A), (94, 8, D)]) + "".join(line(x, 6, x, 42, O, 1.6, stroke_dasharray="3 3") for x in (50, 62, 94, 106)) + arrow(78, 50, 78, 68, O, 3, 9) + ring(78, 112, 34, F, (-30, 90, A)) + stroke(arc(78, 112, 34, 90, 210), D, 7, stroke_linecap="butt"))
add("gen_golden_gate", "Golden Gate assembly", "type IIS BsaI modular cloning MoClo",
    "".join(path("M%s h30 l10,10 l-10,10 h-30 l10,-10Z" % P(x, 10), fill=c, sw=2.4) for x, c in [(6, F), (44, A), (82, D), (120, F2)]) + arrow(84, 40, 84, 60, O, 3, 9) + ring(84, 100, 30, O, None, 4) + "".join(stroke(arc(84, 100, 30, a, a + 82), c, 9, stroke_linecap="butt") for a, c in [(-90, F), (0, A), (90, D), (180, F2)]), fill2="#E9B44C")

# ------------------------------------------------------------------ damage and repair
add("gen_uv_damage", "UV damage (thymine dimer)", "ultraviolet pyrimidine dimer DNA lesion photodamage",
    duplex(66, mark=(5, 6)) + path("M70,66 q9,-14 18,0", fill=N, stroke=A, sw=4) + circ(26, 20, 13, fill=D, sw=2.4) + "".join(line(*pol(26, 20, 17, a), *pol(26, 20, 23, a), D, 2.6) for a in range(0, 360, 45)) + wave(42, 30, 70, 52, 4, 2.5, O, 2.4) + head(74, 56, 40, 9), detail="#E9B44C")
add("gen_mismatch", "Base mismatch", "mismatch repair MMR replication error",
    tube("M4,16 H62 C70,16 68,4 78,4 C88,4 86,16 94,16 H152", 7, F, 2) + tube("M4,66 H62 C70,66 68,78 78,78 C88,78 86,66 94,66 H152", 7, F, 2) + "".join(line(x, 20, x, 62, O, 2.4) for x in (16, 34, 52, 104, 122, 140))
    + rect(72, 8, 12, 24, rx=2, fill=A, sw=2) + rect(72, 48, 12, 26, rx=2, fill=D, sw=2) + text("?", 78, 40, 11))
add("gen_oxidative_damage", "DNA adduct or lesion", "oxidative damage alkylation 8-oxoG base excision",
    helix(4, 62, 150, amp=16, period=60, c1=F, c2=F) + star(80, 20, 15, A, 7, .5, 2.4) + line(80, 34, 80, 52, O, 2.4))
add("gen_crosslink", "Interstrand crosslink", "DNA crosslink platinum cisplatin mitomycin Fanconi",
    helix(4, 44, 150, amp=18, period=64, c1=F, c2=F, rungs=True) + line(64, 27, 64, 61, A, 7) + circ(64, 44, 9, fill=A, sw=2.4))
add("gen_telomere_shortening", "Telomere shortening", "replicative ageing senescence telomere attrition",
    xchrom(26, 56, .95, F, [(-44, -28, A), (40, 58, A)]) + arrow(56, 56, 82, 56, O, 3, 9) + xchrom(112, 56, .95, F, [(-44, -38, A), (52, 58, A)]))
add("gen_x_inactivation", "X inactivation", "Barr body XIST dosage compensation imprinting",
    cell(60, 60, 54, F2, F, seed=4, nr=.66) + T(chromatid(-4, -20, 20, -4, 8, F, shade=False) + chromatid(4, -20, 20, -4, 8, F, shade=False), 48, 58, -18) + blob(78, 74, 9, 8, .12, 3, fill=A, sw=2), fill="#C9CDEB", fill2="#F6E6D0")
add("gen_germline_somatic", "Germline versus somatic", "inherited variant tumour mutation mosaic",
    circ(28, 14, 10, fill=F2, sw=2.4) + path("M10,52 Q10,28 28,28 Q46,28 46,52 V74 H38 V100 H18 V74 H10Z", fill=F, sw=2.4) + circ(94, 14, 10, fill=F2, sw=2.4) + path("M76,52 Q76,28 94,28 Q112,28 112,52 V74 H104 V100 H84 V74 H76Z", fill=F2, sw=2.4) + star(94, 56, 11, A, 6, .5, 1.8) + star(28, 56, 5, A, 6, .5, 1) + star(20, 70, 4, A, 6, .5, 1) + star(36, 42, 4, A, 6, .5, 1) + star(30, 86, 4, A, 6, .5, 1))
add("gen_allele_zygosity", "Zygosity (wild type, het, hom)", "homozygous heterozygous genotype mutant alleles",
    "".join(chromatid(x, 8, 100, 40, 14, F, [(62, 78, A)] if a else []) + chromatid(x + 18, 8, 100, 40, 14, F, [(62, 78, A)] if b else []) + text(t, x + 9, 116, 11) for x, a, b, t in [(10, 0, 0, "WT"), (68, 1, 0, "HET"), (126, 1, 1, "HOM")]))
add("gen_family_pedigree_trio", "Parent–child trio", "family sequencing de novo inheritance pedigree",
    line(36, 24, 112, 24, O, 3) + line(74, 24, 74, 68, O, 3) + rect(14, 8, 32, 32, fill=F2, sw=3) + circ(112, 24, 17, fill=F2, sw=3) + rect(58, 66, 32, 32, fill=A, sw=3) + arrow(40, 108, 56, 98, O, 3, 9))
add("gen_population_variation", "Population allele frequency", "population genetics allele frequency cohort biobank",
    "".join(circ(x, y - 9, 6, fill=c, sw=1.8) + path("M%s v-4 q0,-7 9,-7 q9,0 9,7 v4Z" % P(x - 9, y + 12), fill=c, sw=1.8) for k, (x, y) in enumerate((14 + 24 * j, 20 + 30 * i) for i in range(3) for j in range(6)) for c in [A if k in (2, 7, 9, 16) else F]))
add("gen_sequence_read", "DNA sequence", "bases ACGT sequence string read",
    "".join(rect(4 + 22 * i, 6, 20, 30, rx=4, fill=c, sw=2) + text(ch, 14 + 22 * i, 21, 15, O, 2.6) for i, (ch, c) in enumerate(zip("ACGTAG", [D, F, A, F2, D, A]))), fill2="#E9B44C")
add("gen_methylation_site", "Methylated CpG site", "CpG island epigenetics methylation bisulfite",
    line(4, 58, 164, 58, O, 3) + "".join(line(x, 58, x, 28, O, 2.4) + circ(x, 20, 10, fill=A if m else F2, sw=2.4) for x, m in zip(range(20, 160, 26), (1, 1, 0, 1, 0, 0))) + tss(146, 76) if False else
    line(4, 58, 164, 58, O, 3) + "".join(line(x, 58, x, 28, O, 2.4) + circ(x, 20, 10, fill=A if m else F2, sw=2.4) for x, m in zip(range(20, 160, 26), (1, 1, 0, 1, 0, 0))) + "".join(text("CG", x, 72, 10) for x in range(20, 160, 26)))

L.save()
