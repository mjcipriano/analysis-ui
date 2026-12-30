"""Therapeutic modalities: small molecules and degraders, oligonucleotides,
gene-therapy vectors and editors, cell therapies, mechanism scenes, dosage
forms and delivery devices.

Colour slots follow the library convention: fill = main body, accent = the
feature that stands out, detail = secondary parts, fill2 = a second body
colour (payload, liquid, partner), outline = line work.

Each view box is fitted to the painted extent of its drawing, which is found
by rasterising it: run this script with cairosvg and Pillow installed
(backend/.venv has both)."""
from lib import *

L = Lib("Therapeutic modalities", 34, "therapeutics.json")
STEEL = "#C9D1DC"; DV = "#5B5BA8"; MEM = "#F2B5A4"; GLASS = "#E4EEF5"


def _extent(svg, vb, pad=30, k=3):
    """The painted extent of a drawing (it is rasterised, so this script needs cairosvg and Pillow)."""
    import io, re, cairosvg
    from PIL import Image
    doc = re.sub(r"\{\{\w+\}\}", "#000000", svg)
    doc = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s %s %s %s">%s</svg>' % (-pad, -pad, vb[0] + 2 * pad, vb[1] + 2 * pad, doc)
    png = cairosvg.svg2png(bytestring=doc.encode(), output_width=int((vb[0] + 2 * pad) * k), output_height=int((vb[1] + 2 * pad) * k))
    x0, y0, x1, y1 = Image.open(io.BytesIO(png)).convert("RGBA").split()[3].getbbox()
    return x0 / k - pad, y0 / k - pad, x1 / k - pad, y1 / k - pad


def add(id, name, kw, svg, vb=(100, 100), pad=3, **cols):
    """Add an icon; the view box is fitted around what is drawn (vb is only the working area)."""
    base = dict(fill=LBLUE, accent=CORAL, detail=TEAL, fill2=GOLD, outline=SLATE); base.update(cols)
    x0, y0, x1, y1 = _extent(svg, vb)
    w, h = math.ceil(x1 - x0 + 2 * pad), math.ceil(y1 - y0 + 2 * pad)
    sc = min(1.0, 198.0 / max(w, h))
    w, h = max(40, math.ceil(w * sc)), max(40, math.ceil(h * sc))
    tx, ty = (w - (x1 - x0) * sc) / 2 - x0 * sc, (h - (y1 - y0) * sc) / 2 - y0 * sc
    if abs(tx) > 0.05 or abs(ty) > 0.05 or sc < 1:
        svg = g(svg, "translate(%.1f %.1f)" % (tx, ty) + (" scale(%.3f)" % sc if sc < 1 else ""))
    L.add(id, name, kw, svg, vb=(w, h), **base)


def T(svg, x=0, y=0, rot=0, s=1):
    t = "translate(%s %s)" % (n(x), n(y)) + (" rotate(%s)" % n(rot) if rot else "") + (" scale(%s)" % ("%.3g" % s) if s != 1 else "")
    return g(svg, t)


def hexa(cx, cy, r, fill=F, sw=2.4, start=-90, double=(0, 2, 4), **kw):
    pts = regpts(cx, cy, r, 6, start); inner = regpts(cx, cy, r * .68, 6, start)
    return poly(pts, fill=fill, sw=sw, **kw) + "".join(line(*inner[i], *inner[(i + 1) % 6], O, sw * .75) for i in double)


def tube(d, w, fill=F, sw=2.0, **kw):
    o, f = tubes(d, w, fill, sw, **kw); return o + f


def cell(cx, cy, r, fill=F, nuc=A, seed=1, k=10, jit=.05, nr=.5, ry=None, ndx=0, ndy=0, sw=2.5):
    return blob(cx, cy, r, k, jit, seed, ry=ry, fill=fill, sw=sw) + nucleus(cx + ndx, cy + ndy, r * nr, fill=nuc, sw=sw * .85)


def yab(x, y, s=0.4, rot=0, cf=F, ca=A, sw=2.2):
    """A small antibody (heavy chains cf, light chains ca), its hinge at the origin, arms up."""
    oh, fh = tubes(["M-4,30 V0 L-21,-27", "M4,30 V0 L21,-27"], 6.5, cf, sw)
    ol, fl = tubes(["M-29,-19 L-15,3", "M29,-19 L15,3"], 5.5, ca, sw)
    return T(oh + ol + fh + fl, x, y, rot, s)


def recv(x, y, ang, kind="car", c1=D, c2=D, ln=7, s=1.0):
    """A receptor standing on a cell surface at (x, y), pointing along ang (degrees, 0 = right)."""
    if kind == "car":
        b = line(0, 0, ln, 0, O, 2) + rect(ln, -5.6, 8.5, 5, rx=2.4, fill=c1, sw=1.5) + rect(ln, 0.6, 8.5, 5, rx=2.4, fill=c2, sw=1.5)
    elif kind == "tcr":
        b = rect(0, -4.6, ln + 7, 4.2, rx=2, fill=c1, sw=1.5) + rect(0, 0.4, ln + 7, 4.2, rx=2, fill=c2, sw=1.5)
    elif kind == "stub":
        b = line(0, 0, ln, 0, O, 2) + circ(ln + 3, 0, 3.6, fill=c1, sw=1.5)
    elif kind == "cup":
        b = line(0, 0, ln, 0, O, 2) + stroke("M%s,-4.5 q-5,4.5 0,9" % n(ln + 5), c1, 3.4)
    return T(b, x, y, ang, s)


def star_(x, y, r=4, fill=F2, k=6, sw=1.3): return poly(starpts(x, y, r, r * .55, k), fill=fill, sw=sw)


def trefoil(x, y, r, fill=A):
    s = ""
    for k in range(3):
        a0, a1 = -120 + 120 * k, -60 + 120 * k
        p0, p1 = pol(x, y, r, a0), pol(x, y, r, a1); q0, q1 = pol(x, y, r * .32, a0), pol(x, y, r * .32, a1)
        s += path("M%s A%s %s 0 0 1 %s L%s A%s %s 0 0 0 %s Z" % (P(*p0), n(r), n(r), P(*p1), P(*q1), n(r * .32), n(r * .32), P(*q0)), fill=fill, stroke=None)
    return s + circ(x, y, r * .17, fill=fill, stroke=None)


def arrow(x1, y1, x2, y2, sw=2.4, head=5, col=O, **kw):
    a = math.atan2(y2 - y1, x2 - x1); bx, by = x2 - head * .9 * math.cos(a), y2 - head * .9 * math.sin(a)
    pts = [(x2, y2), (bx - head * .55 * math.sin(a), by + head * .55 * math.cos(a)), (bx + head * .55 * math.sin(a), by - head * .55 * math.cos(a))]
    return line(x1, y1, bx, by, col, sw, **kw) + poly(pts, fill=col, stroke=col, sw=1)


def lipid_ring(cx, cy, r, k, hr=3, fill=F2, tail=6, sw=1.2, inner=False):
    s = ""
    for i in range(k):
        a = 360.0 * i / k; x, y = pol(cx, cy, r, a); tx, ty = pol(cx, cy, r - tail if not inner else r + tail, a)
        s += line(x, y, tx, ty, O, 1.1)
    for i in range(k):
        x, y = pol(cx, cy, r, 360.0 * i / k); s += circ(x, y, hr, fill=fill, sw=sw)
    return s


# =================================================================== small molecules, degraders, peptides
s = hexa(34, 46, 17) + hexa(63.4, 46, 17, double=(1, 3))
s += line(*pol(34, 46, 17, 150), *pol(34, 46, 31, 150), O, 2.4) + line(*pol(63.4, 46, 17, -90), *pol(63.4, 46, 29, -90), O, 2.4)
s += line(*pol(63.4, 46, 17, 30), 90, 62, O, 2.4) + line(90, 62, 90, 76, O, 2.4)
s += circ(*pol(34, 46, 34, 150), 6.5, fill=A, sw=2) + circ(63.4, 13, 6, fill=F2, sw=2) + circ(90, 80, 6, fill=A, sw=2)
add("tx_small_molecule", "Small-molecule drug", "small molecule drug compound inhibitor chemical entity NCE oral skeletal structure", s, vb=(104, 92), fill=LBLUE)

s = blob(26, 42, 21, 9, .1, 3, fill=F) + blob(124, 42, 21, 9, .1, 7, fill=A)
s += stroke(wave(52, 42, 98, 4.5, 2.5), O, 2.4)
s += poly(regpts(46, 42, 8.5, 6), fill=F2, sw=2) + poly(regpts(104, 42, 8.5, 5), fill=D, sw=2)
ub = [(22, 15), (33, 7), (45, 10)]
s += line(24, 22, 22, 15, O, 2) + "".join(circ(x, y, 5.6, fill=D, sw=1.6) for x, y in ub)
add("tx_protac", "PROTAC degrader", "PROTAC proteolysis targeting chimera bifunctional degrader E3 ligase ligand linker target protein ubiquitin TPD", s, vb=(150, 68), fill=LBLUE, detail=TEAL)

s = blob(36, 40, 24, 9, .1, 3, fill=F) + blob(74, 40, 24, 9, .1, 7, fill=A) + poly(regpts(55, 40, 9, 6), fill=F2, sw=2.2)
add("tx_molecular_glue", "Molecular glue", "molecular glue degrader induced proximity ternary complex cereblon IMiD neo-substrate", s, vb=(110, 80), fill=LBLUE)

# cyclic peptide: ring of residues with a disulfide
ring_ = regpts(50, 50, 31, 9)
s = poly(ring_, fill=N, sw=2.6) + line(*ring_[2], *ring_[7], O, 2, stroke_dasharray="3.5 3")
s += "".join(circ(x, y, 9, fill=(A if i in (2, 7) else F if i % 2 else F2), sw=2.2) for i, (x, y) in enumerate(ring_))
add("tx_cyclic_peptide", "Cyclic peptide", "cyclic peptide macrocyclic peptide disulfide constrained peptide drug cyclotide", s, fill=LBLUE, fill2=LILAC)

hel = [(14 + 9 * i, 40 + (9 if i % 2 else -9)) for i in range(9)]
d = smooth(hel, closed=False, t=1.4)
s = stroke(d, O, 11.5) + stroke(d, F, 7.5)
s += stroke("M32,49 C36,78 68,78 68,49", O, 6.5) + stroke("M32,49 C36,78 68,78 68,49", A, 3)
s += circ(32, 49, 4.2, fill=A, sw=1.6) + circ(68, 49, 4.2, fill=A, sw=1.6)
add("tx_stapled_peptide", "Stapled peptide", "stapled peptide hydrocarbon staple alpha helix stabilised helical peptide PPI inhibitor", s, vb=(100, 80), fill=LBLUE)

mc = [(50 + (38 if i % 2 else 32.5) * math.cos(math.radians(360.0 * i / 14 - 90)), 50 + (33 if i % 2 else 28) * math.sin(math.radians(360.0 * i / 14 - 90))) for i in range(14)]
s = poly(mc, fill=F, sw=2.6, fill_opacity=.5)
def out_(i, d=11): return (mc[i][0] + (mc[i][0] - 50) / 36 * d, mc[i][1] + (mc[i][1] - 50) / 31 * d)
s += "".join(line(*mc[i], *out_(i), O, 2.4) for i in (3, 9, 13)) + line(mc[6][0] - 2.5, mc[6][1] - 3, mc[7][0] - 2.5, mc[7][1] - 3, O, 1.8)
s += "".join(circ(*mc[i], 5.2, fill=A if k % 2 else F2, sw=1.8) for k, i in enumerate((0, 4, 8, 11)))
s += circ(*out_(9, 14), 5, fill=D, sw=1.8) + circ(*out_(3, 14), 5, fill=A, sw=1.8) + poly(regpts(*out_(13, 18), 8, 6), fill=F, sw=2)
add("tx_macrocycle", "Macrocycle", "macrocycle macrocyclic drug large ring natural product beyond rule of five", s, fill=LBLUE)

s = hexa(20, 40, 13, sw=2.2) + hexa(42.5, 40, 13, double=(1, 3), sw=2.2) + stroke(wave(56, 40, 88, 4, 2), O, 2.4)
s += circ(108, 40, 19, fill=N, sw=6.5, stroke=O) + circ(108, 40, 19, fill=N, sw=3, stroke=F2) + "".join(circ(*pol(108, 40, 19, a), 4, fill=F2, sw=1.5) for a in (45, 135, 225, 315))
s += circ(108, 40, 10.5, fill=D, sw=1.8) + trefoil(108, 40, 8.2, A)
add("tx_radioligand", "Radioligand", "radioligand therapy RLT radiopharmaceutical chelator DOTA radionuclide lutetium actinium PSMA theranostic", s, vb=(136, 80), fill=LBLUE, detail=CREAM)

# PEGylated protein
s = "".join(stroke(wave(0, 0, 30, 4, 2.5), O, 2.4).replace("<path ", '<path transform="translate(%s %s) rotate(%s)" ' % (n(pol(50, 50, 20, a)[0]), n(pol(50, 50, 20, a)[1]), n(a))) for a in (-150, -95, -35, 30, 95, 160))
s += blob(50, 50, 22, 9, .12, 4, fill=F) + stroke("M40,46 q5,-9 10,0 t10,0", O, 2, stroke_opacity=.45) + stroke("M42,58 q5,-7 9,0", O, 2, stroke_opacity=.45)
add("tx_pegylated_protein", "PEGylated protein", "polymer drug conjugate PEGylation PEG polyethylene glycol half-life extension pegylated interferon", s, fill=CORAL)

# therapeutic enzyme
p0, p1 = pol(46, 52, 30, 12), pol(46, 52, 30, -48)
s = path("M%s A30 30 0 1 1 %s L%s Z" % (P(*p0), P(*p1), P(*pol(46, 52, 8, -18))), fill=F)
s += stroke("M30,44 q6,-10 12,0", O, 2, stroke_opacity=.45) + stroke("M28,62 q7,-9 13,0", O, 2, stroke_opacity=.45)
s += poly([(62, 44), (74, 36), (78, 47), (68, 53)], fill=F2, sw=2) + poly([(84, 24), (95, 22), (93, 34), (84, 35)], fill=F2, sw=2) + line(79, 38, 83, 33, O, 2, stroke_dasharray="2 2.5")
s += line(34, 26, 28, 15, O, 2.2) + poly(regpts(26, 10, 6.5, 6), fill=D, sw=1.8) + circ(15, 8, 4.2, fill=A, sw=1.6) + line(19.5, 9, 20.5, 9.3, O, 2)
add("tx_enzyme_therapy", "Therapeutic enzyme", "enzyme replacement therapy ERT recombinant enzyme lysosomal mannose-6-phosphate substrate cleavage biologic", s, fill=TEAL, detail=LBLUE)

# cytokine: four-helix bundle
s = ""
for i, (x, tilt, col, op) in enumerate(((27, -9, F, 1), (43, 7, F, .7), (58, -7, F, 1), (74, 9, F, .7))):
    s += T(rect(-6.5, -30, 13, 60, rx=6.5, fill=col, fill_opacity=op if op < 1 else None) + "".join(stroke("M-6.5,%s q6.5,5 13,0" % n(y), O, 1.5, stroke_opacity=.5) for y in (-18, -8, 2, 12)), x, 52, tilt)
s = stroke("M27,22 C30,6 42,6 44,20", O, 2.4) + stroke("M43,83 C46,96 58,96 59,83", O, 2.4) + stroke("M58,22 C60,6 74,6 75,22", O, 2.4) + s
add("tx_cytokine_therapy", "Cytokine therapeutic", "cytokine therapy four helix bundle interleukin IL-2 interferon recombinant cytokine mutein", s, fill=GOLD)

# =================================================================== oligonucleotides
s = ""
for i in range(16):
    x = 14 + 8.8 * i; wing = i < 4 or i > 11
    s += line(x, 26, x, 44, A if wing else F, 3.6, stroke_linecap="butt")
s += tube("M8,26 H152", 5, F, 1.8) + tube(["M8,26 H44", "M116,26 H152"], 5, A, 1.8)
s += "".join(circ(14 + 8.8 * i + 4.4, 26, 1.7, fill=F2, sw=0.9) for i in range(15))
add("tx_aso_gapmer", "Antisense oligonucleotide (gapmer)", "ASO antisense oligonucleotide gapmer MOE wings DNA gap phosphorothioate RNase H knockdown", s, vb=(160, 56), fill=LBLUE, accent=DV)

s = "".join(line(x, 22, x, 40, D, 2.6) for x in range(22, 90, 8))
s += tube("M8,22 H90", 4.5, F, 1.7) + tube("M18,40 H100", 4.5, A, 1.7)
s += stroke("M100,40 H112 M112,40 L124,22 M112,40 L128,40 M112,40 L124,58", O, 2.2)
s += "".join(poly(regpts(x, y, 7.5, 6), fill=F2, sw=1.8) for x, y in ((129, 16), (136, 40), (129, 64)))
add("tx_sirna_galnac", "siRNA-GalNAc conjugate", "siRNA GalNAc conjugate triantennary N-acetylgalactosamine ASGPR hepatocyte delivery RNAi therapeutic", s, vb=(150, 80), fill=CORAL, accent=DV, detail=YELLOW)

d = "M42,98 V62 C20,52 18,16 46,14 C74,12 76,52 54,62 V90"
s = "".join(line(42, y, 54, y, D, 2.6) for y in (67, 74, 81, 88)) + tube(d, 4.5, F, 1.8) + blob(47, 36, 12.5, 9, .1, 3, fill=A, sw=2.2)
s += stroke("M41,33 q6,-7 11,0", O, 1.8, stroke_opacity=.45)
add("tx_aptamer", "Aptamer", "aptamer folded oligonucleotide stem loop nucleic acid ligand binds target protein pegaptanib-like SELEX", s, fill=CORAL, accent=LBLUE, detail=YELLOW)

# =================================================================== nanoparticles
s = circ(50, 50, 40, fill=F, sw=2.5, fill_opacity=.55) + lipid_ring(50, 50, 40, 26, hr=3.6)
s += tube("M26,50 C28,34 40,34 42,46 C44,60 54,62 56,48 C58,36 70,34 74,48", 3.6, A, 1.5)
s += tube("M32,66 C40,58 46,74 56,68 C62,64 66,70 70,62", 3.6, A, 1.5) + "".join(circ(x, y, 2.6, fill=D, sw=1) for x, y in ((36, 30), (62, 28), (50, 38), (28, 56), (72, 60), (48, 58), (60, 76), (40, 76)))
add("tx_mrna_lnp", "mRNA-lipid nanoparticle (cutaway)", "mRNA LNP lipid nanoparticle cutaway encapsulated mRNA ionisable lipid vaccine delivery", s, fill=CREAM, accent=CORAL, detail=DV, fill2=GOLD)

s = circ(50, 54, 30, fill=F, sw=2.5, fill_opacity=.55) + lipid_ring(50, 54, 30, 20, hr=3.4)
s += tube("M34,54 C38,42 46,44 48,54 C50,64 60,64 64,52", 3.4, A, 1.5)
for a in (-150, -90, -30):
    x, y = pol(50, 54, 33, a); s += yab(x, y, 0.3, a + 90, D, D, sw=2.6).replace("M-4,30", "M-4,14").replace("M4,30", "M4,14")
add("tx_lnp_targeted", "Targeted lipid nanoparticle", "targeted LNP antibody conjugated lipid nanoparticle in vivo CAR-T delivery ligand decorated tLNP", s, vb=(100, 96), fill=CREAM, accent=CORAL, detail=BLUE, fill2=GOLD)

s = "".join(stroke("M%s q4,-5 8,0 t8,0" % P(0, 0), O, 2).replace("<path ", '<path transform="translate(%s %s) rotate(%s)" ' % (n(pol(50, 50, 29, a)[0]), n(pol(50, 50, 29, a)[1]), n(a))) for a in range(0, 360, 30))
s += circ(50, 50, 30, fill=F) + circ(50, 50, 19, fill=F2, sw=2, fill_opacity=.8)
s += "".join(circ(x, y, 3.4, fill=A, sw=1.2) for x, y in scatter(50, 50, 15, 9, seed=4, mind=7.5))
s += "".join(poly([(x - 4, y - 3), (x + 4, y - 3), (x, y + 4)], fill=D, sw=1.4).replace("<polygon ", '<polygon transform="rotate(%s %s %s)" ' % (n(a - 90), n(x), n(y))) for a in (45, 165, 285) for x, y in [pol(50, 50, 48, a)])
add("tx_polymer_nanoparticle", "Nanoparticle drug carrier", "polymeric nanoparticle drug carrier PLGA PEG corona encapsulated drug targeting ligand nanomedicine", s, fill=SKY, fill2=CREAM, detail=GREEN)

# =================================================================== vectors
hx = regpts(50, 50, 40, 6)
s = poly(hx, fill=F) + "".join(line(*hx[i], 50, 50, O, 1.6, stroke_opacity=.35) for i in range(6))
s += poly(regpts(50, 50, 27, 6), fill=F2, sw=2)
d = "M36,54 C34,42 44,40 46,50 C48,60 54,60 56,50 C58,40 66,42 64,54"
s += tube(d, 3.4, A, 1.5) + tube(["M36,54 q-5,6 0,9 q6,2 5,-6", "M64,54 q5,6 0,9 q-6,2 -5,-6"], 2.6, D, 1.3)
add("tx_aav_vector", "AAV vector with genome", "AAV adeno-associated virus vector capsid cutaway single-stranded DNA genome ITR transgene gene therapy", s, fill="#F2B880", fill2=CREAM, accent=DV, detail=CORAL)

s = ""
for a in range(0, 360, 30):
    x, y = pol(50, 50, 36, a); x2, y2 = pol(50, 50, 44, a)
    s += line(x, y, x2, y2, O, 2.2) + circ(x2, y2, 3.6, fill=D, sw=1.5)
s += circ(50, 50, 36, fill=F) + circ(50, 50, 30.5, fill=N, sw=1.4, stroke_opacity=.4)
s += path("M36,30 Q50,22 64,30 L57,74 Q50,79 43,74 Z", fill=F2, sw=2.2)
s += tube(["M45,36 C41,46 51,50 46,60 C44,65 47,68 47,70", "M55,36 C59,46 49,50 54,60 C56,65 53,68 53,70"], 2.6, A, 1.3)
add("tx_lentiviral_vector", "Lentiviral vector (cutaway)", "lentiviral vector LV cutaway conical capsid RNA genome envelope VSV-G pseudotyped ex vivo gene therapy", s, fill=LPINK, fill2=CREAM, accent=DV, detail=CORAL)

hx = regpts(50, 52, 30, 6); s = ""
for (x, y), a in zip(hx, range(-90, 270, 60)):
    x2, y2 = pol(x, y, 13, a); s += line(x, y, x2, y2, O, 2.4) + circ(x2, y2, 4.2, fill=D, sw=1.6)
s += poly(hx, fill=F) + line(*hx[0], *hx[2], O, 1.5, stroke_opacity=.35) + line(*hx[2], *hx[4], O, 1.5, stroke_opacity=.35) + line(*hx[4], *hx[0], O, 1.5, stroke_opacity=.35)
s += poly(regpts(50, 52, 18.5, 6), fill=F2, sw=1.8)
s += tube("M38,52 q3,-9 6,0 t6,0 t6,0 t6,0", 2.6, A, 1.3) + tube("M38,52 q3,9 6,0 t6,0 t6,0 t6,0", 2.6, A, 1.3)
add("tx_adenoviral_vector", "Adenoviral vector (cutaway)", "adenoviral vector Ad5 ChAdOx cutaway icosahedral capsid fibre knob double-stranded DNA genome vaccine vector", s, vb=(100, 104), fill=LGREEN, fill2=CREAM, accent=DV, detail=GREEN)

# oncolytic virus: virions bursting from a lysed tumour cell
pts = blobpts(44, 56, 34, 12, .1, 5)
d = smooth(pts[2:] + pts[:1], closed=False)
s = path(smooth(pts), fill=F, stroke=None) + stroke(d, O, 2.6, stroke_dasharray="9 4.5")
s += nucleus(36, 62, 12, fill=A, sw=2) + "".join(circ(x, y, 2, fill=O, stroke=None, fill_opacity=.3) for x, y in ((56, 76), (22, 46), (48, 40)))
def virion(x, y, r=7, a0=0):
    return "".join(line(*pol(x, y, r, a0 + 60 * i), *pol(x, y, r + 3.4, a0 + 60 * i), O, 1.6) for i in range(6)) + poly(regpts(x, y, r, 6, a0), fill=D, sw=1.7)
s += virion(62, 48, 6.5) + virion(78, 34, 7.5, 20) + virion(90, 54, 6.5, 10) + virion(86, 16, 6, 0) + virion(52, 62, 5.5, 15)
s += stroke("M70,42 l3,-3 M84,46 l2,2 M82,25 l1,-3", O, 1.8)
add("tx_oncolytic_virus", "Oncolytic virus", "oncolytic virus virotherapy tumour cell lysis T-VEC replication viral release", s, vb=(102, 96), fill=PINK, accent=VIOLET, detail=GREEN)

s = circ(50, 50, 36, fill=N, sw=10.5) + circ(50, 50, 36, fill=N, stroke=F, sw=6.5) + circ(50, 50, 36, fill=N, sw=1.2, stroke_opacity=.5)
s += stroke(arc(50, 50, 36, -110, -62), O, 14, stroke_linecap="butt") + stroke(arc(50, 50, 36, -108, -64), D, 10, stroke_linecap="butt")
s += stroke(arc(50, 50, 36, -56, 40), O, 14, stroke_linecap="butt") + stroke(arc(50, 50, 36, -54, 34), A, 10, stroke_linecap="butt")
x, y = pol(50, 50, 36, 44); s += T(poly([(-9, -9.5), (6, 0), (-9, 9.5)], fill=A, sw=2), x, y, 134)
s += stroke(arc(50, 50, 36, 50, 78), O, 14, stroke_linecap="butt") + stroke(arc(50, 50, 36, 52, 76), F2, 10, stroke_linecap="butt")
s += stroke(arc(50, 50, 36, 150, 200), O, 12.5, stroke_linecap="butt") + stroke(arc(50, 50, 36, 152, 198), D, 8.5, stroke_linecap="butt")
s += arrow(40, 50, 60, 50, 2.2, 5) + stroke("M40,50 V58", O, 2.2)
add("tx_plasmid_dna", "Plasmid DNA therapeutic", "plasmid DNA therapeutic naked DNA vaccine expression cassette promoter transgene polyA non-viral gene therapy", s, fill=BLUE, detail=TEAL)

# payload cassette map
s = tube("M16,36 H164", 5, F, 1.8)
for x, sg in ((12, -1), (168, 1)):
    s += tube("M%s,36 c%s,0 %s,-22 0,-22 c%s,0 %s,10 %s,12" % (n(x + sg * -4), n(sg * 12), n(sg * 14), n(sg * -9), n(sg * -9), n(sg * -1)), 3.4, D, 1.5)
s += rect(34, 26, 26, 20, rx=3, fill=F2, sw=2.2) + arrow(47, 26, 47, 12, 2.2, 0.1)[:0] + stroke("M47,26 V12 H58", O, 2.4) + poly([(57, 7), (57, 17), (66, 12)], fill=O, sw=1.2)
s += path("M66,24 H112 L124,36 L112,48 H66 Z", fill=A, sw=2.2) + rect(130, 27, 20, 18, rx=3, fill=D, sw=2.2, fill_opacity=.6)
s += "".join(line(x, 31, x, 41, O, 1.6, stroke_opacity=.6) for x in (136, 140, 144))
add("tx_gene_cassette", "Gene-therapy payload cassette", "expression cassette ITR promoter transgene polyA inverted terminal repeat vector genome map payload construct", s, vb=(180, 60), fill=BLUE, detail=TEAL)


# =================================================================== genome editors
def dna(x0, x1, y=62, gap=None, col=D, w=3.4, dy=8, rungs=True):
    segs = [(x0, x1)] if not gap else [(x0, gap[0]), (gap[1], x1)]
    s = ""
    if rungs:
        for a, b in segs:
            x = a + 4
            while x < b - 2: s += line(x, y, x, y + dy, O, 1.4, stroke_opacity=.6); x += 6
    return s + tube(["M%s,%s H%s" % (n(a), n(yy), n(b)) for a, b in segs for yy in (y, y + dy)], w, col, 1.5)
CASB = [(40, 44), (50, 28), (70, 24), (86, 32), (100, 34), (112, 46), (112, 66), (100, 78), (82, 76), (66, 82), (48, 78), (38, 62)]
def cas(fill=F): return path(smooth(CASB), fill=fill) + stroke("M84,34 C80,46 82,58 80,74", O, 1.8, stroke_opacity=.3)
GRNA = "M52,55 H86 C97,55 99,44 103,34 C106,26 100,18 108,13 C118,8 126,20 117,26 C110,31 114,38 111,46"
s = cas() + dna(8, 142, 62, gap=(72, 78)) + tube(GRNA, 3.4, A, 1.5)
s += poly([(75, 52), (71, 45), (79, 45)], fill=F2, sw=1.4) + poly([(75, 80), (71, 87), (79, 87)], fill=F2, sw=1.4)
add("tx_crispr_rnp", "CRISPR-Cas9 RNP cutting DNA", "CRISPR Cas9 ribonucleoprotein RNP sgRNA double-strand break genome editing knockout ex vivo editing", s, vb=(150, 100), fill=SKY, accent=CORAL, detail=BLUE)

s = cas() + dna(8, 142, 66, rungs=False, gap=(50, 96))
s += tube(["M50,74 H96", "M50,66 C58,66 58,50 66,50 H80 C88,50 88,66 96,66"], 3.4, D, 1.5) + tube(GRNA.replace("M52,55 H86", "M54,60 H84").replace("C97,55 99,44", "C97,60 99,46"), 3.2, A, 1.4)
s += stroke("M56,36 C50,28 46,26 40,24", O, 2.2) + blob(28, 20, 15, 8, .12, 6, fill=F2, sw=2.2) + stroke("M34,30 L62,46", O, 1.6, stroke_dasharray="2.5 2.5")
s += star_(67, 49, 6, A, 5, 1.4)
add("tx_base_editor", "Base editor", "base editor BE cytosine adenine deaminase Cas9 nickase ABE CBE single base conversion no double-strand break", s, vb=(150, 100), fill=SKY, accent=CORAL, detail=BLUE)

s = cas() + dna(8, 142, 66, rungs=False, gap=(74, 104))
s += tube(["M74,74 H104 H142"], 3.4, D, 1.5) + tube(["M104,66 H142"], 3.4, D, 1.5)
s += tube(GRNA.replace("M52,55 H86 C97,55 99,44 103,34", "M44,60 H70 C80,60 82,46 88,36 C90,32 96,30 103,34"), 3.2, A, 1.4)
s += tube("M111,46 C112,54 116,58 122,58 H134", 3.2, A, 1.4) + tube("M74,66 C84,66 90,52 104,51 H134", 3.2, F2, 1.4)
s += "".join(line(x, 52.5, x, 56.5, O, 1.3) for x in (112, 118, 124, 130))
s += blob(128, 30, 15, 8, .12, 9, fill=F2, sw=2.2) + stroke("M108,36 C112,30 114,30 116,30", O, 2.2)
add("tx_prime_editor", "Prime editor", "prime editor PE prime editing Cas9 nickase reverse transcriptase pegRNA primer binding site RT template search and replace", s, vb=(150, 100), fill=SKY, accent=CORAL, detail=BLUE)

def nuclease_pair(nmod, mw, id, name, kw, alt=False):
    Wd = 2 * (nmod * mw) + 64
    s = dna(6, Wd - 6, 40, dy=8)
    xl = 12; xr = Wd - 12 - nmod * mw; cx = Wd / 2
    s += stroke("M%s,28 C%s,28 %s,34 %s,38" % (n(xl + nmod * mw), n(cx - 18), n(cx - 12), n(cx - 9)), O, 2.2) + stroke("M%s,60 C%s,60 %s,54 %s,50" % (n(xr), n(cx + 18), n(cx + 12), n(cx + 9)), O, 2.2)
    for i in range(nmod):
        c1 = F if not alt or i % 3 else F2
        s += rect(xl + i * mw, 16, mw, 22, rx=min(4, mw / 2.4), fill=c1, sw=1.8) + rect(xr + i * mw, 50, mw, 22, rx=min(4, mw / 2.4), fill=(F if not alt or (i + 1) % 3 else F2), sw=1.8)
    s += circ(cx - 9, 44, 11.5, fill=A, sw=2) + circ(cx + 9, 44, 11.5, fill=A, sw=2, fill_opacity=.6)
    s += stroke("M%s,31 V57" % n(cx), O, 1.8, stroke_dasharray="2.5 2.5")
    add(id, name, kw, s, vb=(Wd, 88), fill=SKY, accent=CORAL, detail=BLUE, fill2=GOLD)
nuclease_pair(3, 15, "tx_zfn_pair", "Zinc-finger nuclease pair", "ZFN zinc finger nuclease pair FokI dimer genome editing zinc finger array")
nuclease_pair(10, 6, "tx_talen_pair", "TALEN pair", "TALEN transcription activator-like effector nuclease repeat array RVD FokI dimer genome editing", alt=True)

# =================================================================== cell therapies
def lymph(cx, cy, r, fill=F, nuc=A, seed=2, nr=.62, **kw): return cell(cx, cy, r, fill, nuc, seed, 11, .035, nr, **kw)
def around(cx, cy, r, angs, kind, c1, c2, ln=7, s=1.0):
    return "".join(recv(*pol(cx, cy, r - 1, a), a, kind, c1, c2, ln, s) for a in angs)
s = around(52, 52, 27, (-150, -100, -45, 10, 60, 120, 175), "car", F2, F2) + lymph(52, 52, 27)
add("tx_car_t_cell", "CAR-T cell", "CAR-T cell therapy chimeric antigen receptor T cell adoptive cell therapy engineered T lymphocyte", s, vb=(104, 104), fill=LBLUE, accent=BLUE, fill2=CORAL)
s = around(52, 52, 28, (-150, -100, -45, 10, 60, 120, 175), "car", F2, F2)
s += blob(52, 52, 28, 11, .04, 5, fill=F) + path("M38,40 C48,30 64,34 66,46 C67,56 56,54 52,60 C48,66 38,64 36,54 C35,48 35,44 38,40 Z", fill=A, sw=2.1)
s += "".join(circ(x, y, 3, fill=D, sw=1.1) for x, y in ((64, 62), (58, 70), (70, 54), (48, 72), (68, 68)))
add("tx_car_nk_cell", "CAR-NK cell", "CAR-NK natural killer cell therapy chimeric antigen receptor cytotoxic granules allogeneic off-the-shelf", s, vb=(104, 104), fill=LILAC, accent=VIOLET, fill2=CORAL, detail=RED)
s = around(52, 52, 27, (-150, -100, -45, 10, 60, 120, 175), "tcr", F2, D, ln=4) + lymph(52, 52, 27)
add("tx_tcr_t_cell", "TCR-T cell", "TCR-T cell therapy engineered T cell receptor transgenic TCR alpha beta adoptive cell therapy", s, vb=(104, 104), fill=LBLUE, accent=BLUE, fill2=CORAL, detail=GOLD)
s = lymph(46, 54, 26)
for a in (-60, -5, 50):
    x0, y0 = pol(46, 54, 30, a); x1, y1 = pol(46, 54, 41, a)
    s += line(x0, y0, x1, y1, O, 2.6) + line(*pol(x1, y1, 6.5, a + 90), *pol(x1, y1, 6.5, a - 90), O, 3.2)
s += "".join(circ(*pol(46, 54, 38, a), 3.2, fill=F2, sw=1.2) for a in (-88, -33, 22, 78))
add("tx_treg_cell", "Regulatory T-cell therapy", "Treg regulatory T cell therapy FOXP3 suppressive tolerance immunosuppressive cell therapy", s, vb=(100, 100), fill=LGREEN, accent=GREEN, fill2=CREAM, detail=GOLD)
# TIL
tum = [(34, 40, 20, 3), (66, 36, 19, 5), (50, 66, 21, 7), (82, 62, 17, 9), (22, 68, 15, 11)]
s = "".join(blob(x, y, r, 9, .1, sd, fill=F, sw=2.2) + circ(x + 2, y + 2, r * .42, fill=O, stroke=None, fill_opacity=.25) for x, y, r, sd in tum)
s += "".join(lymph(x, y, 8.5, F2, A, 3, sw=1.9) for x, y in ((50, 42), (67, 55), (33, 60), (84, 40), (100, 22)))
s += arrow(99, 30, 92, 36, 2, 4)[:0]
add("tx_til", "Tumour-infiltrating lymphocytes", "TIL therapy tumour infiltrating lymphocytes T cells in tumour adoptive cell transfer lifileucel-like", s, vb=(112, 92), fill=PINK, fill2=LBLUE, accent=BLUE)
# iPSC-derived
s = "".join(lymph(x, y, 13, F2, A, sd, nr=.55, sw=2.2) for x, y, sd in ((18, 30, 2), (36, 48, 4), (16, 58, 6)))
s += arrow(54, 44, 76, 44, 2.6, 6)
st = starpts(106, 44, 30, 11, 6, jit=.14, seed=3)
s += path(smooth(st, t=.75), fill=F, sw=2.4) + nucleus(106, 44, 9, fill=A, sw=2)
add("tx_ipsc_derived", "iPSC-derived cell", "iPSC induced pluripotent stem cell derived differentiated cell allogeneic cell therapy reprogramming differentiation", s, vb=(140, 88), fill=LBLUE, fill2=CREAM, accent=VIOLET)
pts = [(6, 40), (30, 30), (52, 22), (74, 26), (100, 20), (134, 12), (108, 32), (132, 44), (100, 42), (78, 52), (56, 50), (36, 54), (14, 62), (24, 46)]
s = path(smooth(pts, t=.8), fill=F, sw=2.4) + nucleus(62, 37, 11, fill=A, ry=8, sw=2) + stroke("M84,34 L102,28 M40,42 L24,48", O, 1.4, stroke_opacity=.35)
add("tx_msc", "Mesenchymal stromal cell", "MSC mesenchymal stem cell stromal cell spindle fibroblast-like cell therapy", s, vb=(140, 74), fill=CREAM, accent=CORAL)
# cell therapy infusion bag
s = stroke("M34,18 V8 M46,18 V8", O, 2.2)[:0]
s += path("M16,22 Q16,14 24,14 H56 Q64,14 64,22 V88 Q64,98 54,98 H26 Q16,98 16,88 Z", fill=F, sw=2.5, fill_opacity=.7)
s += path("M16,52 Q28,47 40,52 T64,52 V88 Q64,98 54,98 H26 Q16,98 16,88 Z", fill=F2, stroke=None, fill_opacity=.85)
s += rect(33, 4, 14, 8, rx=4, fill=N, sw=2.4) + line(40, 12, 40, 14, O, 2.4)
s += "".join(circ(x, y, 4, fill=A, sw=1.3) for x, y in ((26, 64), (38, 60), (52, 66), (30, 78), (44, 74), (55, 82), (38, 88), (24, 90)))
s += rect(24, 22, 32, 18, rx=2.5, fill=D, sw=1.8) + line(29, 28, 51, 28, O, 1.6) + line(29, 34, 44, 34, O, 1.6)
s += rect(27, 98, 8, 10, rx=1.5, fill=D, sw=1.8) + rect(45, 98, 8, 10, rx=1.5, fill=D, sw=1.8) + stroke("M49,108 C49,120 60,116 62,126", O, 2.4)
s += path("M16,22 Q16,14 24,14 H56 Q64,14 64,22 V88 Q64,98 54,98 H26 Q16,98 16,88 Z", fill=N, sw=2.5)
add("tx_cell_bag", "Cell therapy infusion bag", "cell therapy infusion bag cryobag apheresis product CAR-T product bag leukapheresis", s, vb=(80, 130), fill=GLASS, fill2=LPINK, accent=CORAL, detail=CREAM)

# =================================================================== mechanism scenes
def ncl(x, y, r): return circ(x, y, r, fill=O, sw=2, fill_opacity=.28)
s = blob(22, 50, 20, 11, .04, 2, fill=F) + ncl(20, 51, 11.5) + blob(126, 50, 22, 10, .09, 6, fill=F2) + ncl(129, 51, 10)
s += line(41.5, 50, 48, 50, O, 2.4) + stroke("M54.5,42 q-8,8 0,16", O, 7) + stroke("M54.5,42 q-8,8 0,16", D, 3.6)
s += line(104.5, 50, 99, 50, O, 2.4) + poly(regpts(94.5, 50, 6.5, 4, 0), fill=D, sw=1.8, fill_opacity=.55)
s += line(70, 50, 76, 50, O, 2.2) + rect(55, 41, 15.5, 8.4, rx=4, fill=A, sw=1.8) + rect(55, 50.6, 15.5, 8.4, rx=4, fill=A, sw=1.8, fill_opacity=.55)
s += rect(74.5, 41, 15.5, 8.4, rx=4, fill=D, sw=1.8) + rect(74.5, 50.6, 15.5, 8.4, rx=4, fill=D, sw=1.8, fill_opacity=.55)
s += "".join(circ(x, y, 2.4, fill=A, sw=1) for x, y in ((33, 39), (35, 60), (30, 50)))
s += "".join(line(x1, y1, x2, y2, O, 1.9) for x1, y1, x2, y2 in ((108, 31, 103, 27), (112, 26, 110, 20), (108, 69, 103, 73), (112, 74, 110, 80)))
add("tx_engager_synapse", "T-cell engager bridging T cell and tumour cell", "bispecific T cell engager synapse CD3 tumour antigen redirected lysis immunological synapse BiTE mechanism", s, vb=(156, 92), fill=LBLUE, fill2=PINK, accent=CORAL, detail=BLUE)

s = blob(26, 52, 24, 11, .04, 2, fill=F) + ncl(23, 53, 14) + blob(138, 52, 26, 10, .09, 6, fill=F2) + ncl(142, 53, 12)
s += line(49.5, 56, 62, 56, O, 2.4) + circ(67.5, 56, 6, fill=D, sw=1.8)
s += line(112.5, 56, 104, 56, O, 2.4) + circ(98.5, 56, 6, fill=D, sw=1.8, fill_opacity=.5)
s += yab(80, 41, 0.5, -135, A, A, 2.4)
add("tx_checkpoint_blockade", "Checkpoint blockade (anti-PD-1)", "immune checkpoint blockade inhibitor anti-PD-1 PD-L1 antibody T cell tumour cell immunotherapy pembrolizumab-like", s, vb=(160, 92), fill=LBLUE, fill2=PINK, accent=CORAL, detail=GOLD)

# ADC internalisation
s = path("M4,58 Q60,22 126,58 V116 H4 Z", fill=F, stroke=None) + stroke("M4,58 Q60,22 126,58", O, 2.6)
s += path("M92,116 Q94,92 126,88 V116 Z", fill=O, stroke=None, fill_opacity=.25)
def adc(x, y, s_=.3, rot=0):
    return yab(x, y, s_, rot, D, D, 2.6) + T(star_(-12, 16, 7, F2, 6, 1.6) + star_(12, 16, 7, F2, 6, 1.6), x, y, rot, s_)
s += line(40, 46, 40, 37, O, 2) + line(33, 49, 33, 40, O, 2)[:0] + adc(40, 18, .34, 180)
s += stroke("M56,50 C60,54 60,58 58,62", O, 2, stroke_dasharray="3 3") + circ(52, 76, 13.5, fill=A, sw=2, fill_opacity=.45) + adc(52, 76, .22, 150)
s += arrow(67, 80, 77, 84, 2, 4.5) + circ(92, 90, 11.5, fill=A, sw=2)
s += "".join(star_(x, y, 3.6, F2, 6, 1.1) for x, y in ((90, 88), (97, 94), (106, 78), (112, 96), (100, 70)))
add("tx_adc_internalisation", "ADC internalisation and payload release", "ADC mechanism internalisation endosome lysosome payload release receptor-mediated endocytosis bystander", s, vb=(130, 120), fill=CREAM, accent=VIOLET, detail=BLUE, fill2=GOLD)


# =================================================================== dosage forms and devices
s = rect(22, 34, 36, 62, rx=6, fill=F, fill_opacity=.75) + path("M22,58 H58 V90 Q58,96 52,96 H28 Q22,96 22,90 Z", fill=F2, stroke=None)
s += rect(22, 34, 36, 62, rx=6, fill=N) + rect(28, 22, 24, 13, rx=2, fill=F, fill_opacity=.75, sw=2.2) + rect(25, 8, 30, 15, rx=3.5, fill=A) + line(25, 17, 55, 17, O, 1.6, stroke_opacity=.5)
s += rect(22, 62, 36, 22, fill=D, sw=2) + line(28, 69, 52, 69, O, 1.8) + line(28, 76, 44, 76, O, 1.8) + line(27, 40, 27, 54, O, 1.6, stroke_opacity=.3)
add("tx_vaccine_vial", "Vaccine vial", "vaccine vial injectable drug product glass vial stopper flip-off cap sterile solution", s, vb=(80, 104), fill=GLASS, fill2=SKY, accent=CORAL, detail=CREAM)

b = line(-2, 0, 14, 0, O, 2.6) + line(-2, -9, -2, 9, O, 3.2) + rect(14, -3, 30, 6, rx=1, fill=D, sw=1.8)[:0]
b += rect(30, -8, 52, 16, rx=2.5, fill=F, fill_opacity=.75, sw=2.4) + rect(46, -6.6, 34.8, 13.2, rx=1.5, fill=F2, stroke=None)
b += line(14, 0, 40, 0, O, 2.6) + rect(40, -7, 6, 14, rx=1.5, fill=D, sw=1.8) + line(28, -12, 28, 12, O, 3.2)
b += "".join(line(x, -8, x, -3.5, O, 1.4) for x in (54, 61, 68, 75))
b += path("M82,-5 H88 L91,-2.5 V2.5 L88,5 H82 Z", fill=A, sw=1.8) + line(91, 0, 112, 0, O, 2)
s = T(b, 14, 86, -42) + path("M103,6 q-5.5,7 0,10 q5.5,-3 0,-10 Z", fill=F2, sw=1.6)
add("tx_vaccine_syringe", "Syringe with vaccine dose", "vaccine syringe injection dose intramuscular subcutaneous prefilled syringe immunisation shot", s, vb=(120, 110), fill=GLASS, fill2=SKY, accent=CORAL, detail=STEEL)

s = rect(18, 22, 24, 78, rx=6, fill=F) + rect(23, 40, 14, 30, rx=4, fill=F2, sw=2) + line(23, 55, 37, 55, O, 1.6, stroke_opacity=.45)
s += rect(20, 8, 20, 15, rx=4, fill=A, sw=2.4) + rect(16, 98, 28, 20, rx=5, fill=D, sw=2.4) + "".join(line(21, y, 39, y, O, 1.5, stroke_opacity=.5) for y in (104, 109))
s += "".join(line(22, y, 38, y, O, 1.5, stroke_opacity=.4) for y in (78, 83, 88))
add("tx_autoinjector", "Autoinjector pen", "autoinjector prefilled pen injector subcutaneous self-administration biologic GLP-1 pen", T(s, 30, -12, 28), vb=(110, 130), fill=LBLUE, fill2=SKY, accent=CORAL, detail=STEEL)

bag = "M22,16 Q22,10 28,10 H62 Q68,10 68,16 V70 Q68,82 50,84 H40 Q22,82 22,70 Z"
s = stroke("M45,10 V4 M36,4 H54", O, 2.6) + path(bag, fill=F, fill_opacity=.7) + path("M22,40 Q34,35 45,40 T68,40 V70 Q68,82 50,84 H40 Q22,82 22,70 Z", fill=F2, stroke=None)
s += path(bag, fill=N) + rect(31, 18, 28, 14, rx=2, fill=D, sw=1.8) + line(35, 23, 55, 23, O, 1.5) + line(35, 27.5, 48, 27.5, O, 1.5)
s += rect(41, 84, 8, 8, fill=D, sw=1.8) + rect(38, 92, 14, 20, rx=3, fill=F, fill_opacity=.7, sw=2) + path("M45,96 q-3.2,4.4 0,6 q3.2,-1.6 0,-6 Z", fill=F2, sw=1.2) + rect(38.9, 105, 12.2, 6.2, rx=2, fill=F2, stroke=None)
s += stroke("M45,112 V120 C45,134 62,128 62,140", O, 2.6) + rect(57, 119, 10, 7, rx=1.5, fill=A, sw=1.6)[:0] + poly([(40, 122), (50, 122), (47, 127), (43, 127)], fill=A, sw=1.5)
add("tx_iv_bag", "IV bag and drip", "intravenous infusion IV bag drip chamber saline infusion line parenteral administration", s, vb=(90, 146), fill=GLASS, fill2=SKY, accent=CORAL, detail=CREAM)

s = line(22, 6, 22, 112, O, 3.2) + stroke("M8,112 H36", O, 3.2) + rect(30, 26, 62, 56, rx=6, fill=F)
s += rect(37, 33, 30, 20, rx=2.5, fill=D, sw=2) + stroke("M41,47 l5,-7 l5,4 l5,-8 l6,5", O, 1.7)
s += "".join(circ(x, y, 3.2, fill=A if (x, y) == (84, 37) else F2, sw=1.4) for x in (75, 84) for y in (37, 47))
s += rect(37, 60, 48, 14, rx=3, fill=F2, sw=1.8) + line(44, 67, 78, 67, O, 2) + circ(61, 67, 4.6, fill=A, sw=1.5)
s += stroke("M52,26 V14 M70,82 V96 C70,108 86,102 88,114", O, 2.4) + line(22, 46, 30, 46, O, 3)
add("tx_infusion_pump", "Infusion pump", "infusion pump volumetric pump continuous infusion IV pole dosing rate hospital administration", s, vb=(100, 120), fill=LBLUE, fill2=CREAM, accent=CORAL, detail=SKY)

s = rect(6, 10, 108, 62, rx=7, fill=F)
for i in range(4):
    for j in range(2):
        x, y = 22 + 25.5 * i, 27 + 28 * j
        s += ell(x, y, 10, 8.5, fill=D, sw=1.6, fill_opacity=.55) + ell(x, y + 0.5, 6.5, 5.2, fill=A if (i + j) % 2 else F2, sw=1.5)
s += line(6, 41, 114, 41, O, 1.3, stroke_dasharray="2.5 3", stroke_opacity=.6)
add("tx_blister_pack", "Blister pack", "blister pack tablets pills oral dosage packaging strip medication adherence", s, vb=(120, 82), fill=STEEL, detail=GLASS, accent=CORAL, fill2=CREAM)

s = rect(18, 30, 48, 62, rx=7, fill=F) + rect(22, 12, 40, 19, rx=3.5, fill=A) + "".join(line(x, 15, x, 28, O, 1.5, stroke_opacity=.45) for x in (29, 36, 42, 48, 55))
s += rect(18, 46, 48, 30, fill=D, sw=2.2) + line(25, 55, 59, 55, O, 2) + line(25, 62, 50, 62, O, 2) + line(25, 69, 44, 69, O, 2)
s += T(rect(-9, -4.5, 18, 9, rx=4.5, fill=F2, sw=1.8) + line(0, -4.5, 0, 4.5, O, 1.5), 82, 86, -25) + ell(76, 70, 6.5, 4.2, fill=F2, sw=1.8)
add("tx_pill_bottle", "Medicine bottle with tablets", "pill bottle prescription tablets oral drug medication container pharmacy", s, vb=(100, 100), fill="#E9A15B", accent=CREAM, detail=CREAM, fill2=LBLUE)

s = rect(32, 6, 26, 40, rx=5, fill=D) + line(32, 16, 58, 16, O, 1.6, stroke_opacity=.45)
s += path("M26,30 H64 V72 H84 Q92,72 92,80 V92 Q92,100 84,100 H34 Q26,100 26,92 Z", fill=F) + line(64, 72, 64, 100, O, 1.6, stroke_opacity=.35)
s += rect(86, 76, 8, 20, rx=3, fill=A, sw=2)
s += "".join(circ(x, y, r, fill=F2, sw=1.2) for x, y, r in ((101, 82, 2.6), (108, 76, 3), (109, 90, 2.8), (116, 82, 3.4), (117, 96, 2.6), (118, 70, 2.4)))
add("tx_inhaler", "Inhaler", "metered dose inhaler pMDI pulmonary delivery inhaled drug asthma COPD aerosol puffer", s, vb=(126, 106), fill=SKY, accent=BLUE, detail=STEEL, fill2=CREAM)

s = rect(24, 62, 36, 44, rx=7, fill=F) + rect(28, 50, 28, 13, rx=2.5, fill=D, sw=2.2) + path("M30,50 H54 L48,40 H36 Z", fill=D, sw=2.2)
s += path("M38,40 L40,18 Q42,13 44,18 L46,40 Z", fill=A, sw=2.2) + rect(24, 76, 36, 16, fill=F2, sw=2)
s += "".join(circ(x, y, r, fill=F2, sw=1.1) for x, y, r in ((42, 8, 2.2), (34, 4, 2.6), (50, 4, 2.6), (28, 11, 2), (56, 11, 2), (42, -2, 2.6)))
add("tx_nasal_spray", "Nasal spray", "nasal spray intranasal delivery spray pump nose mucosal vaccine nose-to-brain", s, vb=(84, 116), fill=LBLUE, accent=CORAL, detail=STEEL, fill2=CREAM)

b = rect(-14, -34, 28, 36, rx=7, fill=F) + rect(-14, -24, 28, 14, fill=D, sw=1.8) + path("M-9,2 H9 L5,10 H-5 Z", fill=A, sw=2) + path("M-3.4,10 H3.4 L1.6,19 H-1.6 Z", fill=A, sw=1.8)
s = T(b, 46, 34, 180 - 28)[:0] + T(b, 34, 46, -35)
s += path("M55,62 q-6.5,8.5 0,12 q6.5,-3.5 0,-12 Z", fill=F2, sw=1.8)
s += path("M22,98 Q55,70 88,98 Q55,122 22,98 Z", fill=D, sw=2.4) + circ(55, 97, 11, fill=A, sw=2) + circ(55, 97, 4.6, fill=O, stroke=None)
s += stroke("M26,86 l-4,-5 M38,79 l-2,-6 M72,79 l2,-6 M84,86 l4,-5", O, 2)
add("tx_eye_drops", "Eye drops", "eye drops ophthalmic solution topical ocular delivery dropper bottle intravitreal alternative", s, vb=(110, 124), fill=LBLUE, accent=BLUE, detail=CREAM, fill2=SKY)

s = path("M4,74 Q30,64 56,72 T116,70 V96 H4 Z", fill=F2, sw=2.4)
s += T(rect(-30, -22, 60, 44, rx=10, fill=F) + rect(-19, -12, 38, 24, rx=6, fill=A, sw=2, fill_opacity=.85), 60, 44, -6)
s += path("M84,20 L98,10 Q94,24 88,30 Z", fill=D, sw=2)
s += "".join(arrow(x, 72, x, 84, 1.8, 3.6) for x in (44, 60, 76))
add("tx_transdermal_patch", "Transdermal patch", "transdermal patch skin delivery drug reservoir adhesive patch nicotine fentanyl sustained release", s, vb=(120, 100), fill=CREAM, accent=CORAL, detail=STEEL, fill2=PINK)

s = path("M4,52 H116 V66 Q90,72 60,66 T4,68 Z", fill=F2, sw=2.2) + path("M4,68 Q30,62 60,66 T116,66 V92 H4 Z", fill=D, sw=2.2, fill_opacity=.6)
s += "".join(poly([(x - 6, 30), (x + 6, 30), (x, 60)], fill=A, sw=1.8) for x in range(20, 104, 13))
s += rect(10, 18, 100, 13, rx=4, fill=F) + "".join(circ(x, 76 + (4 if i % 2 else 0), 2.4, fill=A, sw=1) for i, x in enumerate(range(22, 104, 13)))
add("tx_microneedle_patch", "Microneedle patch", "microneedle array patch dissolving microneedles intradermal vaccine delivery skin epidermis", s, vb=(120, 96), fill=STEEL, accent=CORAL, fill2=PINK, detail=CREAM)

s = path("M4,14 H116 V30 Q90,36 60,30 T4,32 Z", fill=F2, sw=2.2) + path("M4,32 Q30,26 60,30 T116,30 V84 H4 Z", fill=F, sw=2.2)
s += T(rect(-27, -7.5, 54, 15, rx=7.5, fill=A, sw=2.4) + line(-17, -3, 14, -3, O, 1.5, stroke_opacity=.4), 58, 58, -8)
s += "".join(circ(x, y, 2.6, fill=D, sw=1.1) for x, y in ((24, 50), (30, 70), (48, 76), (70, 74), (92, 66), (96, 46), (76, 40), (40, 42), (104, 76), (16, 62)))
add("tx_implant", "Subcutaneous implant / depot", "implant depot subcutaneous rod sustained release long-acting injectable drug eluting implant", s, vb=(120, 90), fill=CREAM, accent=BLUE, fill2=PINK, detail=CORAL)

# =================================================================== living therapeutics and transplants
b = rect(-36, -17, 72, 34, rx=17, fill=F, fill_opacity=.6) + path("M0,-17 H-19 A17,17 0 0 0 -19,17 H0 Z", fill=A)
for x, y, r in ((12, -6, 20), (24, 5, -30), (10, 8, 70)):
    b += T(rect(-7, -3.2, 14, 6.4, rx=3.2, fill=D, sw=1.5), x, y, r)
b += circ(27, -7, 2.6, fill=D, sw=1.2) + rect(-36, -17, 72, 34, rx=17, fill=N)
add("tx_microbiome_capsule", "Microbiome therapeutic", "microbiome therapeutic live biotherapeutic product LBP capsule bacteria consortium FMT oral", T(b, 50, 50, -38), fill=GLASS, accent=CORAL, detail=GREEN)

s = rect(8, 70, 104, 30, rx=15, fill=F2) + "".join(circ(x, y, 2, fill=O, stroke=None, fill_opacity=.3) for x, y in ((30, 86), (52, 82), (76, 90), (94, 84)))
def phage(x, y, sc=1.0, rot=0):
    b = "".join(stroke("M%s,24 L%s,34 L%s,44" % (n(sx * 3), n(sx * 13), n(sx * 17)), O, 2) for sx in (-1, 1)) + "".join(stroke("M%s,24 L%s,38" % (n(sx * 2), n(sx * 7)), O, 2) for sx in (-1, 1))
    b += rect(-3.4, 2, 6.8, 24, rx=1.5, fill=D, sw=1.8) + "".join(line(-3.4, yy, 3.4, yy, O, 1.2, stroke_opacity=.6) for yy in (8, 13, 18))
    b += poly(regpts(0, -10, 14, 6), fill=A, sw=2.2) + stroke("M-6,-12 q3,-5 6,0 t6,0", O, 1.6, stroke_opacity=.5)
    return T(b, x, y, rot, sc)
s += phage(44, 28, 1.0, 0) + phage(88, 42, .66, 14) + line(44, 54, 44, 70, O, 1.8, stroke_dasharray="2.5 2.5")
add("tx_phage_therapy", "Phage therapy", "bacteriophage therapy phage infecting bacterium antimicrobial resistance lytic phage", s, vb=(120, 106), fill2=LGREEN, accent=VIOLET, detail=LILAC)

# stem-cell transplant: stem cells homing to bone marrow
b = path("M-44,-8 C-52,-22 -34,-28 -30,-14 H30 C34,-28 52,-22 44,-8 C52,-2 52,2 44,8 C52,22 34,28 30,14 H-30 C-34,28 -52,22 -44,8 C-52,2 -52,-2 -44,-8 Z", fill=F)
b += rect(-26, -8, 52, 16, rx=8, fill=A, sw=2) + "".join(circ(x, y, 3.6, fill=F2, sw=1.2) for x, y in ((-17, -1), (-7, 2), (3, -2), (13, 2), (20, -2)))
s = T(b, 60, 70, -24)
s += "".join(circ(x, y, 6.5, fill=F2, sw=1.8) + circ(x + .6, y + .6, 3, fill=O, stroke=None, fill_opacity=.4) for x, y in ((22, 20), (40, 12), (36, 32)))
s += stroke("M50,22 C62,24 66,32 64,42", O, 2.4) + poly([(64, 48), (59, 40), (69, 40)], fill=O, sw=1)
add("tx_stem_cell_transplant", "Stem-cell transplant", "haematopoietic stem cell transplant HSCT bone marrow transplant engraftment CD34 homing", s, vb=(120, 110), fill=CREAM, accent=PINK, fill2=VIOLET)

s = path("M58,14 C32,10 18,30 22,52 C25,72 40,90 58,88 C70,86 70,74 62,66 C54,58 54,44 62,36 C70,28 72,16 58,14 Z", fill=A)
s += stroke("M34,34 C32,48 36,62 46,72", O, 2, stroke_opacity=.3)
s += tube("M60,46 C72,44 78,40 90,40", 4.5, F, 1.8) + tube("M60,56 C72,58 78,62 90,62", 4.5, D, 1.8) + tube("M58,62 C62,76 66,86 66,98", 4, F2, 1.7)
s += "".join(line(x, y - 4.5, x, y + 4.5, O, 1.6) for x, y in ((80, 40.8), (84, 40.2), (80, 61.2), (84, 61.8)))
s += stroke(arc(26, 86, 13, 110, 250), O, 2.4)[:0]
add("tx_organ_graft", "Organ graft (kidney)", "organ transplant graft kidney transplantation allograft anastomosis donor organ rejection", s, vb=(104, 108), fill=RED, accent="#C97B63", detail=BLUE, fill2=GOLD)

import more_therapeutics
more_therapeutics.build(L)

if __name__ == "__main__":
    L.save()
