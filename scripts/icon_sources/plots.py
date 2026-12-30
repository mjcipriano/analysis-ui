"""Small data graphics that stand for an analysis or a readout (writes
backend/analysis_ui/icons/plots.json). Slots: fill = first series,
accent = second series or highlight, detail = third series, fill2 = background."""
import math, random

from kit import *

L = lib.Lib("Plots & data", 82, "plots.json")
add = fitter(L, fill="#7B8CDE", accent="#E07A5F", detail="#81B29A", fill2="#FFFFFF")


def pt(x, y, c=F, r=3.6): return circ(x, y, r, fill=c, sw=1.3)


def ax(w=130, h=100): return axes(8, 4, w, h, 3)


def gauss(cx, base, sd, h, c, op=.75, k=30):
    pts = [(cx + sd * (-3 + 6 * i / k), base - h * math.exp(-((-3 + 6 * i / k) ** 2) / 2)) for i in range(k + 1)]
    return path(smooth(pts, closed=False) + " Z", fill=c, sw=2, fill_opacity=op)


def rnd(seed): return random.Random(seed)


def boxp(x, lo, q1, med, q3, hi, c, w=22):
    return line(x, lo, x, q1, O, 2.2) + line(x, q3, x, hi, O, 2.2) + line(x - 6, lo, x + 6, lo, O, 2.2) + line(x - 6, hi, x + 6, hi, O, 2.2) + rect(x - w / 2, q3, w, q1 - q3, fill=c, sw=2.2) + line(x - w / 2, med, x + w / 2, med, O, 3)


add("plot_box", "Box plot", "box and whisker distribution median quartiles comparison",
    ax() + boxp(36, 94, 80, 68, 56, 40, F) + boxp(74, 76, 58, 44, 34, 14, A) + boxp(112, 90, 72, 62, 50, 30, D))
violin = lambda x, c, a, b, d: path(smooth([(x, a), (x + d, a + (b - a) * .3), (x + 6, a + (b - a) * .55), (x + d * 1.2, a + (b - a) * .78), (x + 2, b), (x - 2, b), (x - d * 1.2, a + (b - a) * .78), (x - 6, a + (b - a) * .55), (x - d, a + (b - a) * .3)]), fill=c, sw=2.2) + line(x, a + (b - a) * .25, x, a + (b - a) * .8, O, 2.4) + circ(x, a + (b - a) * .55, 3, fill=F2, sw=1.4)
add("plot_violin", "Violin plot", "distribution density comparison single cell expression", ax() + violin(36, F, 30, 96, 12) + violin(74, A, 10, 82, 15) + violin(112, D, 36, 92, 16))
s = ax()
for x, m, c in [(36, 72, F), (74, 40, A), (112, 56, D)]:
    r = rnd(x)
    s += "".join(pt(x + r.uniform(-11, 11), m + r.uniform(-18, 18), c) for _ in range(11)) + line(x - 14, m, x + 14, m, O, 3)
add("plot_dot_strip", "Dot plot with mean", "strip scatter individual values replicates column graph", s)
add("plot_bar_points", "Bar chart with data points", "bar graph error bars replicates significance",
    ax() + "".join(rect(x - 14, 104 - h, 28, h, fill=c, sw=2.2, fill_opacity=.75) + line(x, 104 - h - 10, x, 104 - h + 8, O, 2.2) + line(x - 6, 104 - h - 10, x + 6, 104 - h - 10, O, 2.2)
                  + "".join(pt(x + dx, 104 - h + dy, F2, 3) for dx, dy in [(-7, -5), (5, 4), (8, -8), (-4, 9)]) for x, h, c in [(34, 34, F), (74, 72, A), (114, 54, D)]) + pline([(34, 14), (34, 10), (74, 10), (74, 14)], O, 2) + star(54, 3, 4.6, O, 6, .4, .6))
r = rnd(4)
add("plot_scatter_fit", "Scatter plot with regression", "correlation linear regression fit",
    ax() + line(16, 92, 130, 20, A, 3.2) + "".join(pt(x, 92 - (x - 16) * .63 + r.uniform(-12, 12)) for x in range(20, 130, 7)))
s = ax()
for cx, cy, c, sd in [(36, 34, F, 1), (92, 40, A, 2), (66, 80, D, 3)]:
    r = rnd(sd)
    s += ell(cx, cy, 24, 17, fill=c, sw=1.4, fill_opacity=.18) + "".join(pt(cx + r.gauss(0, 9), cy + r.gauss(0, 6), c) for _ in range(12))
add("plot_pca", "PCA plot", "principal component analysis ordination clusters samples", s + text("PC1", 118, 116, 9) + text("PC2", -10, 14, 9))
add("plot_bubble_matrix", "Bubble (dot) plot matrix", "marker genes single cell dot plot pathway enrichment",
    rect(4, 4, 136, 110, rx=3, fill=F2, sw=2.6) + "".join(circ(16 + 19 * j, 17 + 21 * i, [2.4, 4, 5.6, 7.6][(i * 3 + j * 5 + i * j) % 4] if i != j % 5 else 8.4, fill=[F, F, A][(i + j * 2) % 3] if i != j % 5 else A, sw=1.2) for i in range(5) for j in range(7)))
r = rnd(9)
s = ax(160, 100)
for i in range(10):
    s += "".join(pt(14 + i * 15.4 + r.uniform(0, 12), 100 - abs(r.gauss(0, 12)) - 2, F if i % 2 else D, 2.4) for _ in range(12))
s += "".join(pt(x, y, A, 3) for x, y in [(48, 22), (50, 34), (52, 46), (46, 48), (54, 58), (110, 40), (112, 56), (108, 62)]) + line(10, 58, 168, 58, A, 2, stroke_dasharray="6 4")
add("plot_manhattan", "Manhattan plot", "GWAS genome-wide association study SNP significance", s)
r = rnd(11)
s = ax() + line(8, 54, 138, 54, O, 2, stroke_dasharray="5 4")
for i in range(90):
    x = r.uniform(14, 134); spread = 40 * (1 - (x - 14) / 130) + 5; y = 54 + r.gauss(0, spread / 2.2)
    if 6 < y < 100: s += pt(x, y, A if y < 36 and x > 30 else F if y > 72 and x > 30 else D, 2.6)
add("plot_ma", "MA plot", "differential expression log fold change mean abundance RNA-seq", s)
add("plot_waterfall", "Waterfall plot", "best response tumour change clinical trial RECIST drug sensitivity",
    line(8, 4, 8, 110, O, 3) + line(8, 48, 168, 48, O, 2.4) + "".join(rect(14 + 12.6 * i, 48 - v if v > 0 else 48, 10, abs(v), fill=A if v > 0 else F, sw=1.6) for i, v in enumerate([42, 30, 20, 12, 5, -6, -12, -20, -28, -36, -44, -54])) + line(8, 66, 168, 66, O, 1.4, stroke_dasharray="4 4"))
add("plot_swimmer", "Swimmer plot", "duration of response patient treatment timeline oncology trial",
    line(8, 4, 8, 112, O, 3) + line(8, 112, 168, 112, O, 3) + "".join(rect(10, 10 + 17 * i, w, 11, rx=2, fill=c, sw=1.6) + (poly([(12 + w, 10 + 17 * i), (24 + w, 15.5 + 17 * i), (12 + w, 21 + 17 * i)], fill=O, sw=1) if on else "") + star(10 + w * .4, 15.5 + 17 * i, 5, D, 5, .48, 1)
                                                                   for i, (w, c, on) in enumerate([(142, F, True), (118, F, False), (100, A, True), (76, F, False), (58, A, False), (34, A, False)])))
s = ax(160, 110) + line(8, 50, 168, 50, O, 1.6, stroke_dasharray="5 4")
for c, vals in [(F, [50, 62, 76, 88, 96]), (F, [50, 58, 72, 70, 84, 90]), (A, [50, 40, 28, 22, 14]), (A, [50, 46, 34, 20, 8, 6]), (D, [50, 58, 54, 40, 36]), (F, [50, 66, 80, 90])]:
    p_ = [(10 + 27 * i, v) for i, v in enumerate(vals)]
    s += pline(p_, c, 2.8) + pt(*p_[-1], c)
add("plot_spider", "Spider plot", "individual tumour volume trajectories over time response", s)
add("plot_roc", "ROC curve", "receiver operating characteristic sensitivity specificity AUC diagnostic",
    ax(110, 110) + path("M8,114 C12,50 32,22 118,8 V114Z", fill=F, stroke=None, fill_opacity=.22) + curve([(8, 114), (14, 72), (28, 42), (54, 24), (86, 14), (118, 8)], F, 3.6) + line(8, 114, 118, 8, O, 2, stroke_dasharray="6 5"))
add("plot_venn2", "Venn diagram (two sets)", "overlap intersection gene lists",
    circ(46, 50, 42, fill=F, sw=2.8, fill_opacity=.55) + circ(94, 50, 42, fill=A, sw=2.8, fill_opacity=.55))
add("plot_venn3", "Venn diagram (three sets)", "overlap intersection gene lists three",
    circ(50, 46, 38, fill=F, sw=2.6, fill_opacity=.5) + circ(92, 46, 38, fill=A, sw=2.6, fill_opacity=.5) + circ(71, 82, 38, fill=D, sw=2.6, fill_opacity=.5))
add("plot_upset", "UpSet plot", "set intersections matrix many gene lists overlap",
    "".join(rect(44 + 18 * i, 60 - h, 12, h, fill=F, sw=1.8) for i, h in enumerate([58, 44, 34, 26, 16, 10])) + line(38, 60, 152, 60, O, 2.4)
    + "".join(circ(50 + 18 * i, 74 + 17 * j, 5, fill=O if on else F2, sw=1.4) for i, col in enumerate([(1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1)]) for j, on in enumerate(col))
    + "".join(line(50 + 18 * i, 74 + 17 * a, 50 + 18 * i, 74 + 17 * b, O, 3) for i, a, b in [(2, 0, 1), (4, 0, 2), (5, 0, 2)]) + "".join(rect(36 - w, 69 + 17 * j, w, 10, fill=A, sw=1.6) for j, w in enumerate([32, 24, 18])))


def flow_band(y0, y1, h, c, x0=20, x1=130):
    m = (x0 + x1) / 2
    return path("M%s C%s %s %s V%s C%s %s %sZ" % (P(x0, y0), P(m, y0), P(m, y1), P(x1, y1), n(y1 + h), P(m, y1 + h), P(m, y0 + h), P(x0, y0 + h)), fill=c, stroke=None, fill_opacity=.6)


add("plot_sankey", "Sankey (alluvial) diagram", "flow transitions lineage clonotype alluvial",
    flow_band(8, 4, 28, F) + flow_band(36, 52, 16, F) + flow_band(62, 32, 20, A) + flow_band(82, 80, 16, A) + flow_band(108, 96, 20, D)
    + rect(10, 8, 10, 44, fill=F, sw=2) + rect(10, 62, 10, 36, fill=A, sw=2) + rect(10, 108, 10, 20, fill=D, sw=2) + rect(130, 4, 10, 48, fill=F, sw=2) + rect(130, 52, 10, 16, fill=F, sw=2) + rect(130, 80, 10, 36, fill=D, sw=2))
C = (70, 70)
seg = [(-88, -20, F), (-14, 60, A), (66, 140, D), (146, 200, F), (206, 266, A)]
band = lambda a0, a1, c, r=62, w=10: stroke(arc(70, 70, r, a0, a1), O, w + 3, stroke_linecap="butt") + stroke(arc(70, 70, r, a0, a1), c, w, stroke_linecap="butt")
def chord(a0, a1, b0, b1, c):
    return path("M%s A55 55 0 0 1 %s Q70,70 %s A55 55 0 0 1 %s Q70,70 %sZ" % (P(*pol(70, 70, 55, a0)), P(*pol(70, 70, 55, a1)), P(*pol(70, 70, 55, b0)), P(*pol(70, 70, 55, b1)), P(*pol(70, 70, 55, a0))), fill=c, sw=1.4, fill_opacity=.6)


add("plot_chord", "Chord diagram", "interactions cell-cell communication translocations connectivity",
    "".join(band(*s_) for s_ in seg) + chord(-80, -50, 80, 110, F) + chord(0, 30, 215, 250, A) + chord(115, 135, 160, 190, D) + chord(-42, -28, 35, 52, F))
add("plot_circos", "Circos plot", "genome circular plot chromosomes structural variants",
    "".join(band(a, a + 30, [F, A, D][(a // 36) % 3], 64, 8) for a in range(-90, 270, 36)) + "".join(line(*pol(70, 70, 57, a), *pol(70, 70, 57 - 4 - (a * 7 % 13), a), O, 2) for a in range(-88, 270, 9))
    + "".join(curve([pol(70, 70, 40, a), (70 + (a % 7) - 3, 70), pol(70, 70, 40, b)], c, 2.4) for a, b, c in [(-70, 60, A), (-30, 150, F), (20, 220, D), (100, 250, A), (180, -50, F), (130, 40, D)]))
add("plot_ridge", "Ridge plot", "ridgeline density distributions stacked flow cytometry",
    "".join(line(8, y, 150, y, O, 2) + gauss(x, y, sd, 34, c, .85) for y, x, sd, c in [(40, 96, 14, F), (64, 78, 12, A), (88, 64, 16, D), (112, 48, 11, F)]))
wedge = lambda a0, a1, c, r0=30, r=60: path("M%s A%s %s 0 %d 1 %s L%s A%s %s 0 %d 0 %sZ" % (P(*pol(70, 70, r, a0)), r, r, int(a1 - a0 > 180), P(*pol(70, 70, r, a1)), P(*pol(70, 70, r0, a1)), r0, r0, int(a1 - a0 > 180), P(*pol(70, 70, r0, a0))), fill=c, sw=2.4)
add("plot_donut", "Donut chart", "proportion composition ring pie percentage", wedge(-90, 90, F) + wedge(90, 180, A) + wedge(180, 236, D) + wedge(236, 270, F2))
add("plot_pie", "Pie chart", "proportion composition percentage fraction",
    "".join(path("M70,70 L%s A60 60 0 %d 1 %sZ" % (P(*pol(70, 70, 60, a0)), int(a1 - a0 > 180), P(*pol(70, 70, 60, a1))), fill=c, sw=2.4) for a0, a1, c in [(-90, 100, F), (100, 195, A), (195, 270, D)]))
add("plot_stacked_bar", "Stacked bar chart", "cell type composition proportions 100 percent",
    ax() + "".join(rect(x, 104 - a, 22, a, fill=F, sw=1.8) + rect(x, 104 - a - b, 22, b, fill=A, sw=1.8) + rect(x, 10, 22, 94 - a - b, fill=D, sw=1.8) for x, a, b in [(18, 52, 26), (48, 40, 30), (78, 24, 46), (108, 16, 32)]))
add("plot_growth_curve", "Growth curve", "proliferation bacterial growth lag log stationary OD",
    ax(140, 100) + curve([(12, 94), (30, 93), (46, 86), (60, 64), (74, 36), (90, 20), (110, 16), (144, 15)], F, 3.4) + "".join(pt(x, y) for x, y in [(12, 94), (30, 93), (46, 86), (60, 64), (74, 36), (90, 20), (110, 16), (144, 15)])
    + curve([(12, 96), (40, 94), (62, 86), (82, 72), (100, 60), (144, 52)], A, 3.4) + "".join(pt(x, y, A) for x, y in [(40, 94), (82, 72), (144, 52)]))
sig = lambda x0, x1, y0, y1, mid: [(x0 + (x1 - x0) * i / 24, y0 + (y1 - y0) / (1 + math.exp(-(i - mid) * .55))) for i in range(25)]
add("plot_dose_response", "Dose–response curves", "IC50 EC50 four parameter logistic potency pharmacology",
    ax(140, 100) + curve(sig(14, 142, 16, 94, 9), F, 3.4) + curve(sig(14, 142, 16, 94, 16), A, 3.4) + "".join(pt(x, y, F) for x, y in sig(14, 142, 16, 94, 9)[1::4]) + "".join(pt(x, y, A) for x, y in sig(14, 142, 16, 94, 16)[2::4])
    + line(8, 55, 90, 55, O, 1.4, stroke_dasharray="4 4") + line(62, 55, 62, 104, F, 1.8, stroke_dasharray="4 4") + line(100, 55, 100, 104, A, 1.8, stroke_dasharray="4 4"))
add("plot_enzyme_kinetics", "Michaelis–Menten kinetics", "enzyme Km Vmax substrate velocity saturation inhibitor",
    ax(140, 100) + line(8, 18, 148, 18, O, 1.6, stroke_dasharray="6 4") + curve([(8, 104)] + [(8 + x, 104 - 92 * x / (x + 16)) for x in (6, 14, 26, 44, 70, 100, 138)], F, 3.4)
    + curve([(8, 104)] + [(8 + x, 104 - 92 * x / (x + 56)) for x in (8, 20, 40, 70, 100, 138)], A, 3.4) + line(24, 58, 24, 104, O, 1.6, stroke_dasharray="4 4"))
add("plot_sensorgram", "SPR sensorgram", "binding kinetics association dissociation concentration series",
    ax(150, 100) + "".join(curve([(10, 96), (30, 96)], c, 2.8) + curve([(30, 96), (38, 96 - h * .55), (50, 96 - h * .83), (66, 96 - h * .96), (84, 96 - h)], c, 2.8) + curve([(84, 96 - h), (98, 96 - h * .66), (116, 96 - h * .45), (154, 96 - h * .24)], c, 2.8) for h, c in [(82, F), (58, A), (34, D)])
    + line(30, 8, 30, 104, O, 1.4, stroke_dasharray="4 4") + line(84, 8, 84, 104, O, 1.4, stroke_dasharray="4 4"))
add("plot_melt_curve", "Thermal shift (melt) curve", "DSF thermal stability Tm protein melting ligand qPCR",
    ax(140, 100) + curve(sig(14, 142, 90, 16, 9), F, 3.4) + curve(sig(14, 142, 90, 16, 15), A, 3.4) + line(62, 53, 62, 104, F, 1.8, stroke_dasharray="4 4") + line(93, 53, 93, 104, A, 1.8, stroke_dasharray="4 4") + arrow(66, 40, 88, 40, O, 2.4, 7))
add("plot_gsea", "Enrichment plot (GSEA)", "gene set enrichment analysis running score ranked genes pathway",
    axes(8, 4, 150, 76, 3) + curve([(8, 80), (20, 40), (34, 18), (50, 14), (68, 30), (90, 44), (118, 62), (140, 74), (158, 80)], D, 3.6) + "".join(line(x, 86, x, 100, O, 1.8) for x in (12, 15, 19, 22, 26, 31, 33, 39, 44, 52, 63, 80, 104, 137))
    + "".join(rect(8 + 25 * i, 104, 25, 10, fill=c, stroke=None, fill_opacity=op) for i, (c, op) in enumerate([(A, 1), (A, .65), (A, .3), (F, .3), (F, .65), (F, 1)])) + rect(8, 104, 150, 10, fill=N, sw=2))
heights = [(("A", 30), ("T", 8)), (("G", 46),), (("C", 22), ("A", 14)), (("T", 48),), (("A", 18), ("G", 10)), (("C", 40),), (("T", 16), ("C", 14))]
cols = dict(A=D, C=F, G=A, T=O)
s = line(4, 66, 160, 66, O, 3)
for i, col in enumerate(heights):
    y = 64
    for ch, h in col:
        s += g(text(ch, 0, 0, 12, cols[ch], 3), "translate(%s %s) scale(1.9 %s)" % (16 + 22 * i, n(y - h / 2), "%.3g" % (h / 13))); y -= h + 2
add("plot_sequence_logo", "Sequence logo", "motif consensus binding site PWM CDR", s, accent="#E9B44C", detail="#6FAE7B")
r = rnd(6)
add("plot_alignment", "Multiple sequence alignment", "MSA conservation homologues orthologues sequences",
    rect(2, 2, 160, 96, rx=4, fill=F2, sw=2.6) + "".join(rect(10 + 10.3 * j, 10 + 14 * i, 9, 11, rx=1.5, fill=[F, F, A, D][j % 4] if j in (1, 2, 6, 9, 10, 13) else r.choice([F, A, D, F2, F2, F2]), sw=.9) for i in range(6) for j in range(14)))
peak = lambda y, ps, c: path("M6,%s " % y + " ".join("L%s,%s C%s %s %s C%s %s %s" % (n(x - 9), y, P(x - 3, y), P(x - 3, y - h), P(x, y - h), P(x + 3, y - h), P(x + 3, y), P(x + 9, y)) for x, h in ps) + " L162,%s Z" % y, fill=c, sw=1.8)
add("plot_peak_tracks", "Genome browser tracks", "ChIP-seq ATAC-seq CUT&RUN peaks coverage epigenomics",
    peak(36, [(30, 30), (84, 14), (130, 26)], F) + peak(72, [(32, 26), (86, 28), (132, 8)], A) + peak(108, [(30, 10), (60, 26), (130, 30)], D) + line(6, 126, 162, 126, O, 2.4) + "".join(rect(x, 121, w, 10, rx=1.5, fill=O, stroke=None) for x, w in [(22, 18), (52, 6), (70, 26), (120, 22)]))
n_ = 10
add("plot_hic", "Hi-C contact map", "chromatin conformation 3D genome TAD contact matrix",
    rect(4, 4, 120, 120, fill=F2, sw=2.8) + "".join(rect(4 + 12 * j, 4 + 12 * i, 12, 12, fill=A, stroke=None, fill_opacity=min(1, max(.04, 1 - abs(i - j) * .28 + (.34 if (i < 4 and j < 4) or (4 <= i < 7 and 4 <= j < 7) or (i >= 7 and j >= 7) else 0) - .06))) for i in range(10) for j in range(10))
    + "".join(rect(4 + 12 * a, 4 + 12 * a, 12 * k, 12 * k, fill=N, sw=2) for a, k in [(0, 4), (4, 3), (7, 3)]))
s = ""
for i in range(6):
    for j in range(6):
        v = 1 if i == j else max(-1, min(1, math.cos((i + j) * 1.7 + i * j) * (1 - abs(i - j) * .12)))
        s += circ(16 + 20 * j, 16 + 20 * i, 2.4 + 6.6 * abs(v), fill=A if v > 0 else F, sw=1.2, fill_opacity=.45 + .55 * abs(v))
add("plot_correlation_matrix", "Correlation matrix", "heatmap pairwise correlation co-expression", rect(4, 4, 124, 124, rx=4, fill=F2, sw=2.8) + s)
r = rnd(8)
traj = [(16, 100), (36, 82), (52, 66), (68, 54), (88, 48)]
br1 = [(88, 48), (104, 30), (126, 18), (146, 14)]; br2 = [(88, 48), (110, 62), (128, 78), (146, 96)]
s = ""
for pts_, c in ((traj, F), (br1, A), (br2, D)):
    for i in range(len(pts_) - 1):
        for k in range(8):
            t = k / 8; x = pts_[i][0] + (pts_[i + 1][0] - pts_[i][0]) * t; y = pts_[i][1] + (pts_[i + 1][1] - pts_[i][1]) * t
            s += pt(x + r.gauss(0, 5), y + r.gauss(0, 5), c, 2.6)
    s += curve(pts_, O, 2.6)
add("plot_trajectory", "Pseudotime trajectory", "single cell differentiation lineage branching pseudotime", s + arrow(20, 122, 90, 122, O, 2.4, 8) + "".join(circ(x, y, 5, fill=O, stroke=None) for x, y in [(16, 100), (88, 48)]))
r = rnd(2)
s = "".join(line(x, 8 + 12 * i, x, 16 + 12 * i, O, 1.6) for i in range(6) for x in [r.uniform(10, 60) for _ in range(4)] + [r.uniform(62, 96) for _ in range(11)] + [r.uniform(100, 156) for _ in range(5)])
s += line(60, 4, 60, 116, A, 2, stroke_dasharray="5 4") + "".join(rect(8 + 15 * i, 116 - h if False else 156 - h, 13, h, fill=F, sw=1.6) for i, h in enumerate([8, 10, 7, 12, 34, 28, 22, 11, 9, 8])) + line(6, 156, 160, 156, O, 2.6)
add("plot_raster_psth", "Spike raster and histogram", "PSTH neuronal firing electrophysiology trials", s)
add("plot_traces", "Time-series traces", "recording signals electrophysiology calcium imaging kinetics",
    "".join(line(8, y + 14, 160, y + 14, O, 1, stroke_opacity=.35) + pline([(x, y + 14 - (h if x in peaks else h * .45 if x - 6 in peaks else 0) + (2 if (x // 6) % 2 else 0)) for x in range(8, 162, 6)], c, 2.6) for y, c, peaks, h in [(14, F, (38, 104), 24), (54, A, (62, 128), 28), (94, D, (38, 86, 140), 20)]))
add("plot_gating", "Flow cytometry gating", "FACS gate population hierarchy polygon",
    axes(8, 4, 120, 116, 3) + "".join(pt(36 + r.gauss(0, 9), 92 + r.gauss(0, 8), F, 2.2) for r in [rnd(5)] for _ in range(40)) + "".join(pt(92 + r.gauss(0, 10), 40 + r.gauss(0, 9), D, 2.2) for r in [rnd(7)] for _ in range(45))
    + poly([(70, 26), (90, 14), (118, 24), (114, 56), (86, 66), (68, 48)], fill=N, sw=3) + arrow(120, 62, 150, 62, O, 2.6, 8) + axes(154, 30, 56, 64, 2.4) + "".join(pt(178 + r.gauss(0, 8), 68 + r.gauss(0, 8), D, 2.2) for r in [rnd(9)] for _ in range(20)) + line(182, 34, 182, 94, A, 2.2))
add("plot_gantt", "Project timeline (Gantt)", "schedule plan milestones study phases",
    rect(4, 4, 160, 108, rx=5, fill=F2, sw=2.8) + line(4, 24, 164, 24, O, 2) + "".join(line(x, 24, x, 112, O, 1, stroke_opacity=.3) for x in (44, 84, 124))
    + "".join(rect(x, 33 + 19 * i, w, 12, rx=3, fill=c, sw=1.8) for i, (x, w, c) in enumerate([(12, 56, F), (44, 60, A), (84, 46, D), (112, 44, F)])) + "".join(poly([(x, 9), (x + 6, 15), (x, 21), (x - 6, 15)], fill=A, sw=1.4) for x in (68, 130)))

L.save()
