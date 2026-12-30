"""Antibodies & engineered formats: every icon is assembled from one domain kit
(Ig-domain blocks, hinge lines with disulfide ticks, linkers) at one scale.

Colour slots: fill = variable domains of specificity A, accent = specificity B,
fill2 = specificity C or the payload / fusion partner, detail = constant
domains and Fc, outline = line work. Light-chain domains (VL, CL) are the same
slot at lower opacity than the heavy-chain ones (VH, CH)."""
from lib import *

L = Lib("Antibodies & engineered formats", 32, "antibodies.json")
STEEL = "#C3CCDA"
W, H, G, SW, RX = 12.0, 18.0, 1.2, 1.7, 4.2      # domain width, height, gap, stroke, corner
K = W + G                                         # distance between paired columns
LOP = 0.5                                         # fill opacity of light-chain domains
LW = 1.5                                          # linker / hinge line width
MINSIDE = 58


# ------------------------------------------------------------------ the kit
class Fr:
    """A frame: origin, the direction of its long axis (0 = up, degrees
    clockwise) and whether its lateral axis is mirrored (m = -1)."""
    def __init__(s, x, y, a=0, m=1): s.x, s.y, s.a, s.m = x, y, a, m
    def pt(s, u, v=0):
        t = math.radians(s.a)
        return (s.x + u * math.sin(t) + v * s.m * math.cos(t), s.y - u * math.cos(t) + v * s.m * math.sin(t))
    def at(s, u, v=0, da=0, m=None):
        x, y = s.pt(u, v)
        return Fr(x, y, s.a + da * s.m, s.m if m is None else m)


class Cv:
    """A drawing in three layers that knows its extent."""
    def __init__(s): s.lay = {"back": [], "mid": [], "front": []}; s.P = []
    def add(s, svg, layer="mid", pts=(), pad=1.2):
        s.lay[layer].append(svg)
        for x, y in pts: s.P += [(x - pad, y - pad), (x + pad, y + pad)]
    def svg(s): return "".join(s.lay["back"] + s.lay["mid"] + s.lay["front"])
    def bbox(s):
        xs = [p[0] for p in s.P]; ys = [p[1] for p in s.P]
        return min(xs), min(ys), max(xs), max(ys)
    def place(s, sub, tx=0, ty=0, rot=0, sc=1, layer="mid"):
        t = "translate(%s %s)" % (n(tx), n(ty)) + (" rotate(%s)" % n(rot) if rot else "") + (" scale(%s)" % ("%.3g" % sc) if sc != 1 else "")
        a = math.radians(rot); ca, sa = math.cos(a), math.sin(a)
        pts = [(tx + sc * (x * ca - y * sa), ty + sc * (x * sa + y * ca)) for x, y in sub.P]
        s.add(g(sub.svg(), t), layer, pts, pad=0)
    # ---- domains
    def dom(s, fr, u, v, col, op=1, mark=None, w=W, h=H, layer="mid", rx=RX, sw=SW):
        x, y = fr.pt(u, v)
        inner = rect(-w / 2, -h / 2, w, h, rx=rx, fill=col, sw=sw, fill_opacity=op if op < 1 else None)
        if mark:
            inner += _mark(mark, w, h, fr.m)
        f2 = Fr(x, y, fr.a)
        s.add(g(inner, "translate(%s %s)" % (n(x), n(y)) + (" rotate(%s)" % n(fr.a) if fr.a % 360 else "")), layer,
              [f2.pt(a * h / 2, b * w / 2) for a in (-1, 1) for b in (-1, 1)], pad=sw / 2 + 0.2)
        return (x, y)
    # ---- lines
    def line(s, p, q, sw=LW, layer="back", col=O, **kw):
        s.add(line(p[0], p[1], q[0], q[1], col, sw, **kw), layer, [p, q], pad=sw / 2 + 0.3)
    def curve(s, pts, sw=LW, layer="back", col=O, t=1.0, **kw):
        s.add(stroke(smooth(pts, closed=False, t=t), col, sw, **kw), layer, pts, pad=sw / 2 + 1)
    def wavy(s, p, q, amp=1.8, waves=2.5, sw=LW, layer="back", col=O, **kw):
        k = max(2, int(waves * 4)); dx, dy = q[0] - p[0], q[1] - p[1]; d = math.hypot(dx, dy) or 1
        nx, ny = -dy / d, dx / d
        pts = [(p[0] + dx * i / k + nx * amp * math.sin(math.pi * i / 2) * (0 if i in (0, k) else 1),
                p[1] + dy * i / k + ny * amp * math.sin(math.pi * i / 2) * (0 if i in (0, k) else 1)) for i in range(k + 1)]
        s.curve(pts, sw, layer, col, **kw)
    def tick(s, p, q, sw=1.3, layer="back"): s.line(p, q, sw, layer)
    # ---- shapes
    def circ(s, x, y, r, fill=F2, layer="mid", sw=SW, stroke=O, **kw):
        s.add(circ(x, y, r, fill=fill, stroke=stroke, sw=sw, **kw), layer, [(x - r, y - r), (x + r, y + r)], pad=sw / 2 + 0.2)
    def ell(s, x, y, rx, ry, fill=F2, layer="mid", sw=SW, rot=0, **kw):
        e = ell(0, 0, rx, ry, fill=fill, sw=sw, **kw); m = max(rx, ry) if rot else None
        s.add(g(e, "translate(%s %s)" % (n(x), n(y)) + (" rotate(%s)" % n(rot) if rot else "")), layer,
              [(x - (m or rx), y - (m or ry)), (x + (m or rx), y + (m or ry))], pad=sw / 2 + 0.2)
    def poly(s, pts, fill=F2, layer="mid", sw=SW, **kw): s.add(poly(pts, fill=fill, sw=sw, **kw), layer, pts, pad=sw / 2 + 0.3)
    def shape(s, pts, fill=F2, layer="mid", sw=SW, t=1.0, **kw):
        s.add(path(smooth(pts, t=t), fill=fill, sw=sw, **kw), layer, pts, pad=sw / 2 + 1.2)
    def rect(s, x, y, w, h, rx=0, fill=D, layer="mid", sw=SW, **kw):
        s.add(rect(x, y, w, h, rx=rx, fill=fill, sw=sw, **kw), layer, [(x, y), (x + w, y + h)], pad=sw / 2 + 0.2)
    def raw(s, svg, pts, layer="mid", pad=1.2): s.add(svg, layer, pts, pad)


def _mark(mark, w, h, m=1):
    """Marks drawn inside a domain, in its own coordinates."""
    kind, _, arg = mark.partition(":")
    if kind == "slash":      # effector-silenced CH2
        return line(-w / 2 + 2.2, h / 2 - 3.5, w / 2 - 2.2, -h / 2 + 3.5, O, 1.6)
    if kind == "plus":
        return line(-2.6, 0, 2.6, 0, O, 1.5) + line(0, -2.6, 0, 2.6, O, 1.5)
    if kind == "minus":
        return line(-2.6, 0, 2.6, 0, O, 1.5)
    if kind == "hatch":      # lambda light chain
        return "".join(line(-w / 2 + 2.4, y + 2.2, w / 2 - 2.4, y - 2.2, O, 1.1, stroke_opacity=.75) for y in (-4.5, 0, 4.5))
    if kind == "bars":       # kappa light chain
        return "".join(line(-w / 2 + 2.6, y, w / 2 - 2.6, y, O, 1.1, stroke_opacity=.75) for y in (-3, 3))
    if kind == "split":      # a variable domain that binds two antigens: upper part in a second colour
        x0, x1, r = -w / 2, w / 2, RX
        d = "M%s Q%s %s H%s Q%s %s L%s Z" % (P(x0, -h / 2 + r), P(x0, -h / 2), P(x0 + r, -h / 2), n(x1 - r), P(x1, -h / 2), P(x1, -h / 2 + r),
                                             P(x1 * 1, -2.5 * m) + " L" + P(x0, 2.5 * m))
        return path(d, fill="{{%s}}" % arg, sw=SW)
    if kind == "tip":        # binding site engineered into the end of a constant domain (Fcab)
        x0, x1, r = -w / 2, w / 2, RX
        d = "M%s H%s V%s Q%s %s H%s Q%s %s Z" % (P(x0, h / 2 - 6.5), n(x1), n(h / 2 - r), P(x1, h / 2), P(x1 - r, h / 2), n(x0 + r), P(x0, h / 2), P(x0, h / 2 - r))
        return path(d, fill="{{%s}}" % arg, sw=SW)
    if kind == "itam":       # signalling motifs
        return "".join(line(-w / 2 + 2.4, y, w / 2 - 2.4, y, O, 1.4) for y in ([-5, 0, 5] if h > 16 else [0]))
    if kind == "stripes":    # a fourth specificity: striped
        return "".join(line(-w / 2 + 1.2, y, w / 2 - 1.2, y, O, 1.2) for y in (-5.4, -1.8, 1.8, 5.4))
    raise ValueError(mark)


def lv(h=None, l=None, gap=G, link="h"):
    return dict(h=h, l=l, gap=gap, link=link)


def fablv(vh=F, vl=None, cross=None, lam=None, ch=None, cl=None, cc=D, lc=True):
    """The two levels of a Fab: constant pair, then variable pair.
    cross: 'ch1cl' (constant domains swapped), 'vhvl' (variable domains
    swapped) or 'fab' (whole light chain on the heavy-chain side)."""
    vl = vl or vh
    hv, lvv, hc, lcc = (vh, 1), (vl, LOP), (cc, 1, ch), (cc, LOP, cl or lam)
    if cross in ("ch1cl", "fab"): hc, lcc = (cc, LOP, cl or lam), (cc, 1, ch)
    if cross in ("vhvl", "fab"): hv, lvv = lvv, hv
    return [lv(hc, lcc if lc else None), lv(hv, lvv if lc else None)]


def arm(c, fr, levels):
    """Stack levels of (heavy-side, light-side) domains along a frame."""
    u = 0; first = True
    for d in levels:
        gap = 0 if first else d["gap"]
        if not first and gap > G + 0.4:
            for col in d["link"]:
                v = 0 if col == "h" else K
                c.line(fr.pt(u - 0.4, v), fr.pt(u + gap + 0.4, v))
        u += gap; first = False
        if d["h"]: c.dom(fr, u + H / 2, 0, *d["h"])
        if d["l"]: c.dom(fr, u + H / 2, K, *d["l"])
        u += H
    return dict(fr=fr, top=u, h_top=fr.pt(u, 0), l_top=fr.pt(u, K), h_bot=fr.pt(0, 0), l_bot=fr.pt(0, K), mid_top=fr.pt(u, K / 2))


def scfv(c, fr, col=F, col2=None, vl_first=False, loop=True, ds=False, mark=None):
    """An scFv standing on a frame: the domain at the origin is the one the
    rest of the molecule is attached to; its partner sits beside it; the
    peptide linker is the small loop under the pair."""
    a, b = (col, 1, mark), (col2 or col, LOP, mark)
    if vl_first: a, b = (col, LOP, mark), (col2 or col, 1, mark)
    c.dom(fr, H / 2, 0, *a); c.dom(fr, H / 2, K, *b)
    if loop: c.curve([fr.pt(0.3, 2.2), fr.pt(-2.6, 3.4), fr.pt(-3.4, K / 2), fr.pt(-2.6, K - 3.4), fr.pt(0.3, K - 2.2)], LW)
    if ds: c.tick(fr.pt(H - 2.4, W / 2 - 1.5), fr.pt(H - 2.4, K - W / 2 + 1.5), 1.5, "front")
    return dict(fr=fr, top=H, h_top=fr.pt(H, 0), l_top=fr.pt(H, K), h_bot=fr.pt(0, 0), l_bot=fr.pt(0, K), mid_top=fr.pt(H, K / 2))


def vhh(c, fr, col=F, mark=None):
    c.dom(fr, H / 2, 0, col, 1, mark)
    return dict(fr=fr, top=H, h_top=fr.pt(H, 0), h_bot=fr.pt(0, 0))


def fc(c, cx, y, nd=2, kih=None, left=True, right=True, col=D, col_r=None, marks=None, apart=0, tail=0, sw=SW):
    """The Fc: `nd` paired constant domains per chain below y. kih: 'knob'
    (left chain carries the knob), 'knob_r', 'duo' (matched point mutations),
    'charge' (+/- pair). marks: {domain index: mark} for both chains, or
    {(index, 'l'|'r'): mark}."""
    marks = marks or {}; out = {}
    for i in range(nd):
        yc = y + H / 2 + i * (H + G); off = W / 2 + (2.0 if i == apart else 0.45)
        last = i == nd - 1
        ml = marks.get((i, "l"), marks.get(i)); mr = marks.get((i, "r"), marks.get(i))
        if last and kih == "charge": ml, mr = "plus", "minus"
        f0 = Fr(cx, yc, 0)
        if right: c.dom(f0, 0, off, col_r or col, 1, mr)
        if last and left and right and kih in ("knob", "knob_r", "duo"):
            sgn = -1 if kih == "knob_r" else 1
            if kih == "duo":
                c.poly([(cx - sgn * 0.6, yc - 3.4), (cx + sgn * 3.6, yc), (cx - sgn * 0.6, yc + 3.4)], fill=col, sw=sw)
            else:
                c.circ(cx + sgn * 1.5, yc, 3.0, fill=col if sgn > 0 else (col_r or col), sw=sw)
            if sgn > 0:
                c.dom(f0, 0, -off, col, 1, ml)
                c.rect(cx - 1.75, yc - 2.0, 1.9, 4.0, fill=col, sw=0, stroke=None)
            else:
                c.dom(f0, 0, off, col_r or col, 1, mr)       # redraw the right domain over the knob base
                c.rect(cx - 0.15, yc - 2.0, 1.9, 4.0, fill=col_r or col, sw=0, stroke=None)
                c.dom(f0, 0, -off, col, 1, ml)
        elif left:
            c.dom(f0, 0, -off, col, 1, ml)
        out[i] = dict(l=(cx - off, yc), r=(cx + off, yc), off=off, y=yc)
    yb = y + nd * H + (nd - 1) * G; o2 = out[nd - 1]["off"]; o0 = out[0]["off"]
    if tail:
        if left: c.curve([(cx - o2, yb - 1), (cx - o2 + 1.5, yb + tail * .5), (cx - o2 - 1, yb + tail)], LW)
        if right: c.curve([(cx + o2, yb - 1), (cx + o2 - 1.5, yb + tail * .5), (cx + o2 + 1, yb + tail)], LW)
    return dict(doms=out, top_l=(cx - o0, y), top_r=(cx + o0, y), bot_l=(cx - o2, yb), bot_r=(cx + o2, yb), yb=yb, cx=cx, y=y)


def as_arm(spec):
    if spec is None or callable(spec): return spec
    return lambda c, fr: arm(c, fr, spec)


def igg(c, cx=0, y=0, Larm=None, Rarm=None, fck=None, hinge=9, ticks=2, ang=33, spread=6.5, left=True, right=True, nofc=False, hstub=0):
    """An antibody: two arms on a hinge over an Fc. y is the top of the Fc.
    Arms are lists of levels (see fablv/lv) or functions (canvas, frame)."""
    fck = dict(fck or {})
    if nofc:
        r = dict(top_l=(cx - 8, y), top_r=(cx + 8, y), cx=cx, y=y)
        if hstub: r["top_l"] = (cx - 6.8, y - hinge + hstub); r["top_r"] = (cx + 6.8, y - hinge + hstub)
    else:
        r = fc(c, cx, y, left=left, right=right, **fck)
    PL, PR = (cx - spread, y - hinge), (cx + spread, y - hinge)
    out = dict(fc=r, PL=PL, PR=PR)
    if left:
        c.line((PL[0], PL[1] - 1.5), (r["top_l"][0], r["top_l"][1] + (1.5 if not nofc else 0)))
        if Larm: out["L"] = as_arm(Larm)(c, Fr(PL[0], PL[1], -ang, -1))
    if right:
        c.line((PR[0], PR[1] - 1.5), (r["top_r"][0], r["top_r"][1] + (1.5 if not nofc else 0)))
        if Rarm: out["R"] = as_arm(Rarm)(c, Fr(PR[0], PR[1], ang, 1))
    if left and right and ticks:
        ye = r["top_l"][1]
        for i in range(ticks):
            t = (i + 0.8) / (ticks + 0.6)
            yy = PL[1] + (ye - PL[1]) * t
            xl = PL[0] + (r["top_l"][0] - PL[0]) * t; xr = PR[0] + (r["top_r"][0] - PR[0]) * t
            c.tick((xl, yy), (xr, yy))
    return out


def hang(c, p, ang=180, m=1, drop=5, wav=False, dx=0):
    """A frame hanging from point p on a short linker (for C-terminal fusions)."""
    t = math.radians(ang)
    q = (p[0] + drop * math.sin(t) + dx, p[1] - drop * math.cos(t))
    (c.wavy if wav else c.line)((p[0], p[1] - 1.5 * (-math.cos(t))) if False else p, q)
    return Fr(q[0], q[1], ang, m)


def memb(c, x0, x1, y, th=15, r=2.5, col=D):
    """A piece of lipid bilayer between x0 and x1, outer leaflet heads at y."""
    k = max(2, int((x1 - x0) / (2 * r + 0.6))); s = ""; hs = ""
    for i in range(k):
        x = x0 + r + (x1 - x0 - 2 * r) * i / (k - 1)
        s += line(x, y, x, y + th * .44, O, 1.0, stroke_opacity=.55) + line(x, y + th, x, y + th * .56, O, 1.0, stroke_opacity=.55)
        hs += circ(x, y, r, fill=col, sw=1.1, fill_opacity=.6) + circ(x, y + th, r, fill=col, sw=1.1, fill_opacity=.6)
    c.raw(s + hs, [(x0, y - r), (x1, y + th + r)], "back", pad=0.8)
    return y, y + th


def fin(c, id, name, kw, pad=3, **cols):
    x0, y0, x1, y1 = c.bbox(); w = x1 - x0 + 2 * pad; h = y1 - y0 + 2 * pad
    sc = min(1.0, 196.0 / max(w, h))
    Wd, Hd = math.ceil(w * sc), math.ceil(h * sc)
    if max(Wd, Hd) < MINSIDE:                    # small fragments keep some margin so line weights stay comparable
        f = MINSIDE / max(Wd, Hd); Wd, Hd = math.ceil(Wd * f), math.ceil(Hd * f)
    Wd, Hd = max(40, Wd), max(40, Hd)
    tx = (Wd - (x1 - x0) * sc) / 2 - x0 * sc; ty = (Hd - (y1 - y0) * sc) / 2 - y0 * sc
    svg = g(c.svg(), "translate(%s %s)" % ("%.2f" % tx, "%.2f" % ty) + (" scale(%.3f)" % sc if sc < 1 else ""))
    base = dict(fill=BLUE, accent=CORAL, detail=STEEL, fill2=GOLD, outline=SLATE); base.update(cols)
    L.add(id, name, kw, svg, vb=(Wd, Hd), **base)


FAB = fablv()                       # specificity A
FABB = fablv(A)                     # specificity B
FABC = fablv(F2)                    # specificity C


def simple(id, name, kw, Larm=FAB, Rarm=FAB, post=None, **k):
    cols = {x: k.pop(x) for x in list(k) if x in ("fill", "accent", "detail", "fill2", "outline")}
    c = Cv(); r = igg(c, Larm=Larm, Rarm=Rarm, **k)
    if post: post(c, r)
    fin(c, id, name, kw, **cols)


# =================================================================== natural isotypes and fragments
simple("ab_igg1", "IgG1 antibody (domains)", "immunoglobulin G IgG mAb monoclonal antibody heavy light chain VH VL CH1 CL CH2 CH3 Fc Fab hinge domain structure")
simple("ab_igg2", "IgG2 antibody", "immunoglobulin G2 isotype subclass rigid short hinge four disulfides", hinge=10, ticks=4, ang=40)
simple("ab_igg3", "IgG3 antibody", "immunoglobulin G3 isotype subclass long extended hinge many disulfides", hinge=26, ticks=7, ang=30)
simple("ab_igg4", "IgG4 antibody", "immunoglobulin G4 isotype subclass short hinge Fab arm exchange S228P low effector", hinge=6, ticks=2, ang=48)


def D2(ang, d=1.0):
    t = math.radians(ang); return (d * math.sin(t), -d * math.cos(t))


def off(p, ang, d):
    v = D2(ang, d); return (p[0] + v[0], p[1] + v[1])


def star(c, x, y, r=4.0, fill=F2, k=6, layer="mid"):
    c.poly(starpts(x, y, r, r * .55, k), fill=fill, sw=1.3, layer=layer)


def payload(c, p, ang, ln=6.0, r=4.0, kind="star", fill=F2, wav=False):
    q = off(p, ang, ln)
    (c.wavy if wav else c.line)(p, q, **(dict(amp=1.3, waves=1.5) if wav else {}))
    x, y = off(q, ang, r * .8)
    if kind == "star": star(c, x, y, r, fill)
    else: c.circ(x, y, r * .8, fill=fill, sw=1.4)
    return (x, y)


def cyto(c, x, y, r=8.0, fill=F2, seed=3, rot=0):
    """A small cytokine: a rounded body with two helix strokes."""
    c.shape(blobpts(x, y, r, 8, .13, seed, ry=r * .82), fill=fill)
    c.raw(stroke("M%s q%s %s %s %s" % (P(x - r * .45, y - r * .2), n(r * .25), n(-r * .5), n(r * .5), 0), O, 1.2, stroke_opacity=.55)
          + stroke("M%s q%s %s %s %s" % (P(x - r * .15, y + r * .35), n(r * .25), n(-r * .5), n(r * .5), 0), O, 1.2, stroke_opacity=.55), [(x, y)], "front")


def antigen(c, x, y, r=6.5, fill=F2, seed=5):
    c.shape(blobpts(x, y, r, 7, .2, seed), fill=fill)


def cterm(c, r, side, ang=None, drop=5, m=None):
    """A frame hanging under the C-terminus of the left or right heavy chain."""
    p = r["fc"]["bot_l" if side == "l" else "bot_r"]
    a = ang if ang is not None else (196 if side == "l" else 164)
    q = off(p, a, drop); c.line((p[0], p[1] - 1), q)
    return Fr(q[0], q[1], a, (1 if side == "l" else -1) if m is None else m)


def lcterm(c, armr, side, drop=4.5):
    """A frame hanging off the C-terminus of a light chain (bottom of CL), pointing outwards and down."""
    p = armr["l_bot"]; a = -156 if side == "l" else 156
    q = off(p, a, drop); c.line(off(p, a, -0.3), q)
    return Fr(q[0], q[1], a, 1 if side == "l" else -1)


def nterm(c, armr, gap=4.5, col="h"):
    fr = armr["fr"]; v = 0 if col == "h" else K
    c.line(fr.pt(armr["top"] - 0.4, v), fr.pt(armr["top"] + gap + 0.4, v))
    return fr.at(armr["top"] + gap, v)


SIL = {0: "slash"}

# ---------------------------------------------------------------- other isotypes
c = Cv(); r = igg(c, Larm=FAB, Rarm=FAB, hinge=14, ticks=1, fck=dict(tail=6))
for sx in (-1, 1):
    for yy in (-11, -6.5): c.circ(sx * 10.2, yy, 1.5, fill=A, sw=1.0)
fin(c, "ab_iga", "IgA monomer", "immunoglobulin A IgA1 serum monomeric tailpiece O-glycosylated hinge mucosal")

def iga_unit():
    u = Cv(); igg(u, Larm=FAB, Rarm=FAB, hinge=9, ticks=1, ang=38); return u
c = Cv(); yb = 2 * H + G
c.place(iga_unit(), -(yb + 8), 0, -90); c.place(iga_unit(), yb + 8, 0, 90)
c.curve([(-9, -6.5), (-3, -3.5), (3, -3.5), (9, -6.5)], LW); c.curve([(-9, 6.5), (-3, 3.5), (3, 3.5), (9, 6.5)], LW)
c.ell(0, 0, 6.5, 4.6, fill=F2, layer="front")
sc_pts = [(-27, -22), (-14, -24.5), (0, -23), (14, -24.5), (27, -22)]
c.curve([(sc_pts[0][0] - 2, sc_pts[0][1])] + sc_pts[1:-1] + [(sc_pts[-1][0] + 2, sc_pts[-1][1])], LW)
for i, (x, y) in enumerate(sc_pts): c.ell(x, y, 6.2, 4.6, fill=A, rot=[12, -6, 6, -6, 12][i] if False else 0)
fin(c, "ab_iga_dimer", "Secretory IgA dimer", "immunoglobulin A sIgA dimeric J chain joining chain secretory component pIgR mucosal")

def igm_unit(fabs=True):
    u = Cv(); igg(u, Larm=FAB if fabs else None, Rarm=FAB if fabs else None, hinge=5, ticks=0, ang=27, fck=dict(nd=3, apart=1)); return u
def igm(nu, slots, id, name, kw, j=False):
    c = Cv(); ap = 21.5; yb = 3 * H + 2 * G
    c.add(circ(0, 0, ap - 4.5, fill=N, sw=LW), "back", [])
    for i in range(nu):
        a = 360.0 * i / slots + (30 if j else 0); t = math.radians(a)
        d = yb + ap
        c.place(igm_unit(), d * math.sin(t), -d * math.cos(t), a)
    if j:
        a = 360.0 * 5 / 6 + 30; x, y = off((0, 0), a, ap + 9)
        c.ell(x, y, 8.5, 6.5, fill=F2, rot=a)
        c.line(off((0, 0), a, ap - 4.5), off((0, 0), a, ap + 3))
    fin(c, id, name, kw)
igm(5, 6, "ab_igm_pentamer", "IgM pentamer with J chain", "immunoglobulin M IgM pentameric J chain joining chain decavalent natural antibody complement", j=True)
igm(6, 6, "ab_igm_hexamer", "IgM hexamer", "immunoglobulin M IgM hexameric without J chain dodecavalent complement")

simple("ab_ige", "IgE antibody", "immunoglobulin E IgE allergy mast cell Fc epsilon four constant domains no hinge", hinge=4, ticks=0, ang=36, fck=dict(nd=3, apart=1))
c = Cv(); r = igg(c, Larm=FAB, Rarm=FAB, hinge=30, ticks=1, ang=36, spread=7.5)
for sx in (-1, 1):
    for yy in (-25, -19.5, -14): c.circ(sx * 11.2, yy, 1.5, fill=A, sw=1.0)
fin(c, "ab_igd", "IgD antibody", "immunoglobulin D IgD long flexible O-glycosylated hinge naive B cell")
simple("ab_hcab", "Heavy-chain-only antibody", "HCAb camelid llama alpaca VHH-Fc heavy chain antibody no light chain no CH1", Larm=[lv((F, 1))], Rarm=[lv((F, 1))], hinge=11, ang=30)
simple("ab_ignar", "Shark IgNAR", "immunoglobulin new antigen receptor shark VNAR cartilaginous fish heavy chain only five constant domains",
       Larm=[lv((D, 1)), lv((F, 1))], Rarm=[lv((D, 1)), lv((F, 1))], hinge=6, ticks=1, ang=30, fck=dict(nd=4, apart=-1))

# ---------------------------------------------------------------- fragments
c = Cv(); arm(c, Fr(0, 0), FAB); c.tick((W / 2 - 1.2, -3.5), (K - W / 2 + 1.2, -3.5), 1.5, "front")
fin(c, "ab_fab", "Fab fragment (domains)", "Fab antigen binding fragment VH CH1 VL CL papain monovalent")
c = Cv(); arm(c, Fr(0, 0), FAB); c.tick((W / 2 - 1.2, -3.5), (K - W / 2 + 1.2, -3.5), 1.5, "front")
c.curve([(0, -1), (1.2, 4), (-0.8, 8), (0, 11)], LW); c.circ(0, 13.2, 2.2, fill=A, sw=1.2)
fin(c, "ab_fab_prime", "Fab' fragment", "Fab prime hinge free thiol cysteine sulfhydryl reduced fragment conjugation")
c = Cv(); igg(c, Larm=FAB, Rarm=FAB, nofc=True, hinge=11, ticks=2)
fin(c, "ab_fab2", "F(ab')2 fragment", "F(ab')2 pepsin bivalent fragment hinge disulfide no Fc IdeS")
c = Cv(); scfv(c, Fr(0, 0), loop=False)
fin(c, "ab_fv", "Fv fragment", "Fv variable fragment VH VL non-covalent smallest binding unit")
c = Cv(); scfv(c, Fr(0, 0))
fin(c, "ab_scfv", "scFv", "single-chain variable fragment scFv VH VL glycine serine linker G4S phage display")
c = Cv(); scfv(c, Fr(0, 0), loop=False, ds=True)
fin(c, "ab_dsfv", "Disulfide-stabilised Fv", "dsFv disulfide stabilized Fv interchain cysteine VH44 VL100")
def cdrs(c, x, long=False):
    d = "M%s q1.6 -6 3.2 0" % P(x - 4.6, -H) + "M%s q1.6 -6 3.2 0" % P(x - 1.6, -H - .2)
    d += ("M%s q5 -10 4 5" % P(x + 1.6, -H)) if long else ("M%s q1.6 -6 3.2 0" % P(x + 1.4, -H))
    c.raw(stroke(d, O, 1.4), [(x - 5, -H - 6), (x + 6.5, -H - 6)], "back")
c = Cv(); vhh(c, Fr(0, 0)); cdrs(c, 0, True)
fin(c, "ab_vhh", "Single-domain antibody (VHH)", "nanobody VHH sdAb single domain antibody camelid long CDR3")
c = Cv(); vhh(c, Fr(0, 0)); cdrs(c, 0)
fin(c, "ab_vh_dab", "VH domain antibody", "dAb domain antibody human VH single domain autonomous heavy chain variable")
c = Cv(); igg(c, hinge=7, ticks=2)
fin(c, "ab_fc", "Fc fragment", "Fc crystallisable fragment CH2 CH3 hinge effector FcRn")
c = Cv(); igg(c, Larm=FAB, right=False)
fin(c, "ab_half", "Half antibody (HL)", "half molecule heavy light chain pair monovalent HL half-antibody")
c = Cv(); arm(c, Fr(0, 0), [lv((D, LOP), (D, LOP)), lv((F, LOP), (F, LOP))]); c.tick((W / 2 - 1.2, -3.5), (K - W / 2 + 1.2, -3.5), 1.5, "front")
fin(c, "ab_lc_dimer", "Light chain dimer", "Bence Jones protein free light chain dimer kappa lambda myeloma amyloid")

# =================================================================== bispecific IgG-like, asymmetric (1+1)
KIH = dict(kih="knob")
simple("ab_bs_kih", "Bispecific IgG, knobs-into-holes", "bispecific antibody bsAb knob hole KiH heterodimer Fc 1+1 asymmetric IgG-like", Rarm=FABB, fck=KIH)
simple("ab_bs_common_lc", "Bispecific IgG, common light chain", "bispecific knobs-into-holes common light chain cLC heterodimer 1+1 emicizumab-like", Rarm=fablv(A, vl=F), fck=KIH)
simple("ab_bs_crossmab", "Bispecific IgG, CH1-CL crossover", "CrossMab domain crossover CH1 CL swap knobs-into-holes correct light chain pairing 1+1", Rarm=fablv(A, cross="ch1cl"), fck=KIH)
simple("ab_bs_fab_exchange", "Bispecific IgG, Fab-arm exchange", "DuoBody controlled Fab arm exchange cFAE K409R F405L matched mutations IgG4-like 1+1", Rarm=FABB, fck=dict(kih="duo"))
simple("ab_bs_kappa_lambda", "Bispecific κλ-body", "kappa lambda body common heavy chain two light chains bispecific 1+1 native IgG",
       Larm=fablv(F, lam="bars"), Rarm=fablv(F, vl=A, lam="hatch"))
simple("ab_bs_charge_pair", "Bispecific IgG, charge pairs", "electrostatic steering charge pair heterodimer DD KK CH3 CH1 CL orthogonal Fab interface 1+1",
       Rarm=fablv(A, ch="plus", cl="minus"), Larm=fablv(F, ch="minus", cl="plus"), fck=dict(kih="charge"))
simple("ab_bs_art_ig", "Bispecific IgG, common LC + charge steering", "ART-Ig asymmetric re-engineering technology common light chain electrostatic steering Fc heterodimer",
       Rarm=fablv(A, vl=F), fck=dict(kih="charge"))
simple("ab_bs_fab_scfv_fc", "Bispecific Fab × scFv-Fc", "Fab scFv Fc heterodimer XmAb-like one arm Fab other arm scFv knobs-into-holes 1+1",
       Rarm=lambda c, fr: scfv(c, fr, A), fck=KIH)
simple("ab_one_armed", "One-armed antibody", "monovalent one arm antibody MetMAb-like single Fab Fc heterodimer knobs-into-holes", Rarm=None, fck=KIH)
simple("ab_bs_triomab", "Trifunctional antibody (rat/mouse)", "Triomab quadroma hybrid hybridoma rat mouse chimeric halves trifunctional catumaxomab-like",
       Rarm=fablv(A, cc=F2), fck=dict(col_r=F2))

# =================================================================== bispecific IgG-like, symmetric / appended
def post_hc_c(col=A, sides="lr", unit=scfv):
    def f(c, r):
        for sd in sides: unit(c, cterm(c, r, sd), col)
    return f
simple("ab_igg_scfv_hc_c", "IgG-scFv (heavy chain C-terminus)", "IgG-scFv Morrison format bispecific tetravalent 2+2 scFv fused heavy chain C-terminus appended", post=post_hc_c())
def post_lc_c(c, r):
    scfv(c, lcterm(c, r["L"], "l"), A); scfv(c, lcterm(c, r["R"], "r"), A)
simple("ab_igg_scfv_lc_c", "IgG-scFv (light chain C-terminus)", "IgG-scFv bispecific tetravalent 2+2 scFv fused light chain C-terminus appended", post=post_lc_c, hinge=10)
def arm_scfv_n(col_in=F, col_out=A, colm="h", unit=scfv):
    def f(c, fr):
        a = arm(c, fr, fablv(col_in)); unit(c, nterm(c, a, col=colm), col_out); return a
    return f
simple("ab_igg_scfv_hc_n", "scFv-IgG (heavy chain N-terminus)", "scFv-IgG bispecific tetravalent 2+2 scFv fused heavy chain N-terminus appended", Larm=arm_scfv_n(), Rarm=arm_scfv_n())
DVD = FAB + [lv((A, 1), (A, LOP), gap=3.6, link="hl")]
simple("ab_dvd_ig", "Dual-variable-domain IgG", "DVD-Ig dual variable domain immunoglobulin tetravalent 2+2 stacked VH VL bispecific", Larm=DVD, Rarm=DVD)
FIT = fablv(A) + [lv((D, LOP), (D, 1), gap=2.6, link="h"), lv((F, LOP), (F, 1))]
simple("ab_fit_ig", "Fabs-in-tandem IgG", "FIT-Ig Fab in tandem immunoglobulin tetravalent 2+2 three polypeptides outer Fab crossover bispecific", Larm=FIT, Rarm=FIT)
TWO = [lv((D, 1), (D, LOP)), lv((F, 1, "split:accent"), (F, LOP, "split:accent"))]
simple("ab_two_in_one", "Two-in-one antibody", "dual action Fab DAF two-in-one each Fab binds two antigens bispecific symmetric", Larm=TWO, Rarm=TWO)
VN = FAB + [lv((A, 1), None, gap=4.2)]
simple("ab_igg_vhh_n", "VHH-IgG (N-terminal fusion)", "nanobody IgG fusion VHH appended heavy chain N-terminus bispecific tetravalent 2+2", Larm=VN, Rarm=VN)
simple("ab_igg_vhh_c", "IgG-VHH (C-terminal fusion)", "nanobody IgG fusion VHH appended heavy chain C-terminus bispecific tetravalent 2+2", post=post_hc_c(unit=vhh))
SC = lambda col: (lambda c, fr: scfv(c, fr, col))
simple("ab_scfv_fc", "scFv-Fc", "scFv-Fc homodimer single chain Fv Fc fusion bivalent SMIP", Larm=SC(F), Rarm=SC(F))
simple("ab_scfv_fc_hetero", "Bispecific scFv-Fc heterodimer", "scFv-Fc heterodimer bispecific knobs-into-holes 1+1 (scFv)2-Fc", Larm=SC(F), Rarm=SC(A), fck=KIH)
def arm_tandem_scfv(c, fr):
    a = scfv(c, fr, A); c.line(fr.pt(H - 0.4, 0), fr.pt(H + 4.9, 0)); return scfv(c, fr.at(H + 4.5, 0), F)
simple("ab_tandem_scfv_fc", "Tandem scFv-Fc", "(scFv)2-Fc tandem scFv Fc tetravalent bispecific 2+2 taFv-Fc", Larm=arm_tandem_scfv, Rarm=arm_tandem_scfv)
c = Cv(); igg(c, hinge=7, ticks=2, fck=dict(marks={1: "tip:accent"}))
fin(c, "ab_fcab", "Fcab (antigen-binding Fc)", "Fcab Fc antigen binding engineered CH3 loops binding site in Fc fragment")
simple("ab_mab2", "IgG with Fcab (mAb²)", "mAb2 mAb squared Fcab bispecific tetravalent binding site in CH3 2+2", fck=dict(marks={1: "tip:accent"}))

# =================================================================== T-cell-engager geometries
XF = fablv(A, cross="fab")
simple("ab_tce_1p1", "T-cell engager 1+1 (silenced Fc)", "T cell engager bispecific 1+1 CD3 CrossMab Fab crossover knobs-into-holes Fc silent LALA PG TCE",
       Rarm=XF, fck=dict(kih="knob", marks=SIL))
TCB = XF + [lv((D, 1), (D, LOP), gap=6, link="h"), lv((F, 1), (F, LOP))]
simple("ab_tce_2p1", "T-cell engager 2+1 (head-to-tail Fab)", "TCB T cell bispecific 2+1 two tumour Fabs one CD3 Fab head-to-tail Fab-Fab CrossFab silenced Fc glofitamab-like",
       Rarm=TCB, fck=dict(kih="knob_r", marks=SIL))
simple("ab_tce_2p1_scfv", "T-cell engager 2+1 (C-terminal scFv)", "bispecific 2+1 IgG with one CD3 scFv on a heavy chain C-terminus knobs-into-holes silenced Fc",
       post=post_hc_c(sides="l"), fck=dict(kih="knob", marks=SIL))
simple("ab_tce_2p2", "T-cell engager 2+2 (tandem Fab)", "bispecific 2+2 tandem Fab Fab-Fab IgG tetravalent CD3 silenced Fc", Larm=TCB, Rarm=TCB, fck=dict(marks=SIL))
TCB2 = fablv(A) + [lv((D, 1), (D, LOP), gap=6, link="h"), lv((F, 1), (F, LOP))]
simple("ab_tce_1p2", "Bispecific 1+2 (Fab-Fab arm)", "bispecific 1+2 trivalent one arm tandem Fab knobs-into-holes asymmetric silenced Fc",
       Larm=FABB, Rarm=TCB2, fck=dict(kih="knob_r", marks=SIL))
simple("ab_igg_silenced", "IgG with silenced Fc", "Fc silent effector null LALA PG N297A aglycosylated no FcgR binding effectorless", fck=dict(marks=SIL))
# half-life-extended tandem scFv on a single-chain Fc
c = Cv(); r = fc(c, 0, 0)
c.curve([(r["bot_l"][0], r["yb"] - 1), (-4, r["yb"] + 6), (10, r["yb"] + 7), (21, r["yb"] - 3), (22.5, 14), (19, -5), (r["top_r"][0] + 1.5, -8), (r["top_r"][0], 0.5)], LW)
p = r["top_l"]; c.line((p[0], 1), (p[0] - 1.5, -8))
f1 = Fr(p[0] - 1.5, -8, -12, -1); scfv(c, f1, A)
c.line(f1.pt(H - 0.4, 0), f1.pt(H + 4.9, 0)); scfv(c, f1.at(H + 4.5, 0), F)
fin(c, "ab_hle_tandem_scfv_fc", "Tandem scFv on single-chain Fc", "half-life extended HLE BiTE tandem scFv single-chain Fc scFc bispecific T cell engager")


# =================================================================== fragment-based formats
HZ = lambda x=0, y=0: Fr(x, y, 90)          # horizontal domains: u runs to the right, v down
c = Cv()
f1 = Fr(K, 0, 0, -1); scfv(c, f1, F); f2 = Fr(K + W + 8, 0, 0, 1); scfv(c, f2, A)
c.curve([(K, 1), (K + 2, -5.5), (K + (W + 8) / 2, -7), (K + W + 6, -5.5), (K + W + 8, 1)], LW)
fin(c, "ab_tandem_scfv", "Tandem scFv (bispecific)", "BiTE bispecific T cell engager BiKE tandem scFv taFv (scFv)2 single chain two specificities blinatumomab-like")

def diabody(c, x0=0, cols=(F, A), gx=9.0, ncol=2):
    """Columns of Fv; the chains zig-zag between rows (VH on top, VL below)."""
    fr = HZ(x0, 0)
    for i in range(ncol):
        u = H / 2 + i * (H + gx)
        c.dom(fr, u, 0, cols[i], 1); c.dom(fr, u, K, cols[i], LOP)
        if i:
            xa, xb = x0 + u - H / 2 - gx - 0.4, x0 + u - H / 2 + 0.4
            c.line((xa, 0), (xb, K)); c.line((xa, K), (xb, 0))
    return x0 + ncol * H + (ncol - 1) * gx
c = Cv(); diabody(c)
fin(c, "ab_diabody", "Diabody (bispecific)", "diabody Db two chains VH-VL cross-pairing short linker bivalent bispecific fragment")
c = Cv(); xe = diabody(c)
c.curve([(xe - 0.3, K + 1), (xe + 4.5, K + 3), (xe + 7.5, K / 2), (xe + 4.5, -3), (xe - 0.3, -1)], LW)
fin(c, "ab_sc_diabody", "Single-chain diabody", "scDb single chain diabody one polypeptide four variable domains bispecific")
c = Cv(); xe = diabody(c); xm = xe / 2
c.curve([(H / 2 + 2, K + W / 2 - 0.3), (xm - 4.5, K + W / 2 + 4), (xm - 2.6, K + W / 2 + 9.5)], LW)
c.curve([(xe - H / 2 - 2, K + W / 2 - 0.3), (xm + 4.5, K + W / 2 + 4), (xm + 2.6, K + W / 2 + 9.5)], LW)
c.tick((xm - 2.8, K + W / 2 + 7), (xm + 2.8, K + W / 2 + 7), 1.5)
fin(c, "ab_dart", "Disulfide-linked diabody", "DART dual affinity retargeting diabody C-terminal interchain disulfide stabilised bispecific")
c = Cv(); diabody(c, cols=(F, A, A, F), gx=8, ncol=4)
fin(c, "ab_tandem_diabody", "Tandem diabody (tetravalent)", "TandAb tandem diabody tetravalent bispecific 2+2 two chains four Fv head-to-tail homodimer")

def multibody(k, r0, id, name, kw):
    c = Cv()
    for i in range(k):
        fr = Fr(0, 0, 360.0 * i / k)
        c.dom(fr, r0 + H / 2, -K / 2, F, 1); c.dom(fr, r0 + H / 2, K / 2, F, LOP)
        f2 = Fr(0, 0, 360.0 * (i + 1) / k)
        a, b = fr.pt(r0 + 0.3, K / 2), f2.pt(r0 + 0.3, -K / 2)
        m = ((a[0] + b[0]) / 2 * .72, (a[1] + b[1]) / 2 * .72)
        c.curve([a, m, b], LW)
    fin(c, id, name, kw)
multibody(3, 8.5, "ab_triabody", "Triabody", "triabody trimer trivalent VH-VL zero linker three Fv multimer")
multibody(4, 12.5, "ab_tetrabody", "Tetrabody", "tetrabody tetramer tetravalent VH-VL four Fv multimer")

c = Cv(); igg(c, Larm=SC(F), Rarm=SC(F), hinge=8, ticks=1, fck=dict(nd=1, apart=-1))
fin(c, "ab_minibody", "Minibody", "minibody scFv-CH3 dimer scFv hinge CH3 bivalent imaging fragment")
c = Cv(); a = arm(c, Fr(0, 0), FAB)
q = (-2.5, 6); c.line((0, -1), q); scfv(c, Fr(q[0], q[1], 190, 1), A)
fin(c, "ab_fab_scfv", "Fab-scFv (bispecific)", "Fab-scFv bibody bispecific 1+1 scFv fused to Fab C-terminus fragment no Fc")
c = Cv(); a = arm(c, Fr(0, 0), FAB)
q = (-3.5, 5.5); c.line((0, -1), q); scfv(c, Fr(q[0], q[1], 205, 1), A)
q = (K + 3.5, 5.5); c.line((K, -0.3), q); scfv(c, Fr(q[0], q[1], 155, -1), A)
fin(c, "ab_fab_scfv2", "Fab-(scFv)2", "tribody Fab-(scFv)2 trivalent bispecific 1+2 scFv on CH1 and CL C-termini fragment")
c = Cv(); a = arm(c, Fr(0, 0), FAB)
q = (-3.5, 5.5); c.line((0, -1), q); scfv(c, Fr(q[0], q[1], 205, 1), A)
q = (K + 3.5, 5.5); c.line((K, -0.3), q); scfv(c, Fr(q[0], q[1], 155, -1), F2)
fin(c, "ab_tribody_trispecific", "Trispecific Fab-(scFv)2", "tribody trispecific Fab scFv scFv three specificities fragment no Fc")
c = Cv(); r = igg(c, Larm=FAB, Rarm=FABB, nofc=True, hinge=13, ticks=0, hstub=4)
c.poly(regpts(0, -3.5, 4.2, 6), fill=D, sw=1.4); c.line((-6.8, -9), (-3.4, -5.5)); c.line((6.8, -9), (3.4, -5.5))
fin(c, "ab_fab2_bispecific", "Bispecific F(ab')2 (chemically linked)", "chemically crosslinked bispecific F(ab')2 Fab' thioether o-PDM linker two different Fab")
c = Cv(); vhh(c, Fr(0, 0), F); vhh(c, Fr(W + 8, 0), A)
c.curve([(2, -3), (W / 2 + 3, -1.5), (W / 2 + 5, -H + 1.5), (W + 6, -H + 3)], LW)
fin(c, "ab_tandem_vhh", "Bispecific tandem VHH", "bispecific nanobody tandem VHH two single domains linker bivalent biparatopic")
c = Cv()
for i, col in enumerate((F, F, F2)):
    vhh(c, Fr(i * (W + 8), 0), col)
    if i: x = i * (W + 8); c.curve([(x - W - 6, -3), (x - W / 2 - 5, -1.5), (x - W / 2 - 3, -H + 1.5), (x - 2, -H + 3)], LW)
x = 2 * (W + 8)
c.shape([(x - 9, -H - 8), (x - 5, -H - 15), (x, -H - 11.5), (x + 5, -H - 15), (x + 9, -H - 8), (x + 5, -H - 1), (x, -H + 2.5), (x - 5, -H - 1)], fill=D, layer="back")
fin(c, "ab_trivalent_vhh_hle", "Trivalent VHH with albumin binder", "trivalent nanobody half-life extension albumin binding VHH HSA binder ozoralizumab-like bivalent target")

def albumin(c, x, y, s=1.0, fill=D):
    pts = [(-13, -5), (-8, -12), (0, -8), (8, -12), (13, -5), (10, 4), (0, 13), (-10, 4)]
    c.shape([(x + a * s, y + b * s) for a, b in pts], fill=fill)
    c.raw(stroke("M%s q%s %s %s %s" % (P(x - 6 * s, y - 3 * s), n(3 * s), n(-4 * s), n(6 * s), 0) + "M%s q%s %s %s %s" % (P(x, y - 1 * s), n(3 * s), n(4 * s), n(6 * s), 0), O, 1.2, stroke_opacity=.5), [(x, y)], "front")
c = Cv(); albumin(c, 0, 0)
f1 = Fr(-19, -4, -35, -1); scfv(c, f1, F); c.line((-19, -4), (-11, -3))
f2 = Fr(19, -4, 35, 1); scfv(c, f2, A); c.line((19, -4), (11, -3))
fin(c, "ab_scfv_albumin", "scFv-albumin fusion", "scFv HSA human serum albumin fusion half-life extension bispecific scFv-HSA-scFv")
# dock-and-lock
c = Cv(); r = igg(c, Larm=FAB, Rarm=FAB, nofc=True, hinge=9, ticks=0)
for sx in (-1, 1):
    c.rect(sx * 6.6 - 3.3, -1, 6.6, 19, rx=3.3, fill=D)
c.rect(-3.1, 6, 6.2, 19, rx=3.1, fill=F2, layer="front")
c.line((0, 24), (0, 31)); arm(c, Fr(-K / 2, 30, 180, -1), FABB)
fin(c, "ab_dock_lock", "Dock-and-lock trivalent Fab", "DNL dock and lock DDD AD anchoring domain dimerisation docking domain trivalent bispecific Tri-Fab hexavalent")
c = Cv()
f1 = Fr(K, 0, 0, -1); scfv(c, f1, F); cyto(c, K + 21, -H / 2, 8.5); f2 = Fr(K + 42, 0, 0, 1); scfv(c, f2, A)
c.curve([(K, 1), (K + 5, -4.5), (K + 13, -7)], LW); c.curve([(K + 29, -7), (K + 37, -4.5), (K + 42, 1)], LW)
fin(c, "ab_trike", "Tandem scFv with cytokine linker", "TriKE trispecific killer engager scFv IL-15 scFv NK cell engager CD16 cytokine linker")

# =================================================================== tri- and multispecifics
CODV = [lv((D, 1), (D, LOP)), lv((F2, 1), (A, LOP)), lv((A, 1), (F2, LOP), gap=3.6, link="hl")]
simple("ab_tri_codv", "Trispecific IgG (cross-over dual variable + Fab)", "trispecific antibody CODV cross-over dual variable Fab knobs-into-holes three specificities 1+1+1", Rarm=CODV, fck=KIH)
c = Cv()
for i, col in enumerate((F, A, F2)):
    x = i * (2 * K + 7); scfv(c, Fr(x, 0), col)
    if i: c.curve([(x - K - 7, 1), (x - K - 4.5, -6), (x - 3, -6), (x, 1)], LW)
fin(c, "ab_tri_tandem_scfv", "Trispecific tandem scFv", "trispecific triple tandem scFv sctb single chain triplebody three specificities")
c = Cv()
for i, col in enumerate((F, A, F2)):
    vhh(c, Fr(i * (W + 8), 0), col)
    if i: x = i * (W + 8); c.curve([(x - W - 6, -3), (x - W / 2 - 5, -1.5), (x - W / 2 - 3, -H + 1.5), (x - 2, -H + 3)], LW)
fin(c, "ab_tri_vhh", "Trispecific VHH chain", "trispecific nanobody three VHH single domain chain multispecific")
def post_2(colL, colR, markR=None):
    def f(c, r):
        scfv(c, cterm(c, r, "l"), colL); scfv(c, cterm(c, r, "r"), colR, mark=markR)
    return f
simple("ab_tri_2p1p1", "Trispecific 2+1+1 IgG-scFv", "trispecific 2+1+1 IgG two different scFv on heavy chain C-termini knobs-into-holes tetravalent", post=post_2(A, F2), fck=KIH)
simple("ab_tetraspecific", "Tetraspecific IgG-scFv", "tetraspecific four specificities bispecific IgG with two different C-terminal scFv knobs-into-holes 1+1+1+1",
       Rarm=FABB, post=post_2(F2, F2, "stripes"), fck=KIH)

# =================================================================== conjugates and fusions
def ch2pt(r, side, i=0, dy=0):
    d = r["fc"]["doms"][i]; x, y = d[side]
    return (x + (-W / 2 if side == "l" else W / 2), y + dy)
def post_adc(n_):
    def f(c, r):
        if n_ >= 2:
            payload(c, ch2pt(r, "l", 0, 1), -90, 5); payload(c, ch2pt(r, "r", 0, 1), 90, 5)
        if n_ >= 4:
            payload(c, off(r["L"]["l_bot"], -130, -1), -130, 5.5); payload(c, off(r["R"]["l_bot"], 130, -1), 130, 5.5)
        if n_ >= 8:
            payload(c, ch2pt(r, "l", 1, 0), -90, 5); payload(c, ch2pt(r, "r", 1, 0), 90, 5)
            y = r["fc"]["y"] - 5.5
            payload(c, (-7.3, y), -90, 3.5, r=3.6); payload(c, (7.3, y), 90, 3.5, r=3.6)
    return f
simple("ab_adc", "Antibody-drug conjugate", "ADC antibody drug conjugate cytotoxic payload linker warhead DAR 4 MMAE DXd cysteine conjugation", post=post_adc(4), hinge=11)
simple("ab_adc_dar2", "Antibody-drug conjugate (site-specific, DAR 2)", "ADC site-specific conjugation DAR2 engineered cysteine THIOMAB homogeneous payload linker", post=post_adc(2))
simple("ab_adc_dar8", "Antibody-drug conjugate (DAR 8)", "ADC high drug antibody ratio DAR8 payload linker deruxtecan-like topoisomerase inhibitor", post=post_adc(8), hinge=19, ticks=2)
simple("ab_bs_adc", "Bispecific antibody-drug conjugate", "bispecific ADC biparatopic antibody drug conjugate knobs-into-holes payload linker", Rarm=FABB, fck=KIH, post=post_adc(4), hinge=11)

def trefoil(c, x, y, r, fill=A):
    s = ""
    for k in range(3):
        a0, a1 = -120 + 120 * k, -60 + 120 * k
        p0, p1 = pol(x, y, r, a0), pol(x, y, r, a1); q0, q1 = pol(x, y, r * .32, a0), pol(x, y, r * .32, a1)
        s += path("M%s A%s %s 0 0 1 %s L%s A%s %s 0 0 0 %s Z" % (P(*p0), n(r), n(r), P(*p1), P(*q1), n(r * .32), n(r * .32), P(*q0)), fill=fill, stroke=None)
    s += circ(x, y, r * .17, fill=fill, stroke=None)
    c.raw(s, [(x - r, y - r), (x + r, y + r)], "front")
def post_radio(c, r):
    p = ch2pt(r, "r", 0, 2); q = off(p, 90, 6); c.wavy(p, q, amp=1.2, waves=1.5)
    c.circ(q[0] + 9, q[1], 9.5, fill=F2); trefoil(c, q[0] + 9, q[1], 7)
simple("ab_radioconjugate", "Radio-immunoconjugate", "radioimmunotherapy radiolabelled antibody chelator DOTA DFO radionuclide 177Lu 89Zr 225Ac immuno-PET theranostic", post=post_radio)
def post_ck(c, r):
    for sd, sx in (("l", -1), ("r", 1)):
        p = r["fc"]["bot_" + sd]; q = (p[0] + sx * 5, p[1] + 6); c.line((p[0], p[1] - 1), q); cyto(c, q[0] + sx * 3, q[1] + 6.5, 8, seed=3 + sx)
simple("ab_immunocytokine", "Immunocytokine", "antibody cytokine fusion immunocytokine IL-2 IL-12 IL-15 fused heavy chain C-terminus targeted cytokine", post=post_ck)
def oligo(c, pts, k=7):
    d = smooth(pts, closed=False)
    tk = ""
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i - 1], pts[i + 1]; dx, dy = x1 - x0, y1 - y0; dd = math.hypot(dx, dy) or 1
        tk += line(pts[i][0], pts[i][1], pts[i][0] + dy / dd * 4.2, pts[i][1] - dx / dd * 4.2, O, 1.3)
    c.raw(tk + stroke(d, O, 4.6) + stroke(d, F2, 2.2), [(x + a, y + a) for x, y in pts for a in (-4.5, 4.5)], "mid")
def post_aoc(c, r):
    p = ch2pt(r, "r", 1, 0); q = off(p, 90, 5); c.line(p, q)
    oligo(c, [(q[0] + 1 + 4 * i, q[1] + 2 + 3.2 * i + (2.2 if i % 2 else -2.2)) for i in range(8)])
simple("ab_aoc", "Antibody-oligonucleotide conjugate", "AOC antibody oligonucleotide conjugate siRNA ASO delivery DNA barcoded antibody CITE-seq oligo tag", post=post_aoc)
def enzyme(c, x, y, r=10, fill=F2, a0=-35):
    p0, p1 = pol(x, y, r, a0 + 28), pol(x, y, r, a0 - 28)
    d = "M%s A%s %s 0 1 1 %s L%s Z" % (P(*p0), n(r), n(r), P(*p1), P(*pol(x, y, r * .3, a0)))
    c.raw(path(d, fill=fill, sw=SW), [(x - r, y - r), (x + r, y + r)])
def post_hrp(c, r):
    p = r["fc"]["bot_r"]; q = (p[0] + 6, p[1] + 5); c.line((p[0], p[1] - 1), q); enzyme(c, q[0] + 7.5, q[1] + 7.5, 10, a0=20)
    c.circ(q[0] + 21.5, q[1] + 12.5, 2.6, fill=A, sw=1.2)
simple("ab_enzyme_conjugate", "Antibody-enzyme conjugate", "HRP horseradish peroxidase alkaline phosphatase AP enzyme conjugated secondary antibody ELISA western blot substrate", post=post_hrp)
def post_biotin(c, r):
    p = r["fc"]["bot_r"]; q = (p[0] + 4, p[1] + 7); c.line((p[0], p[1] - 1), q)
    cx, cy = q[0] + 9, q[1] + 10.5
    for dx, dy in ((-5.6, -5.6), (5.6, -5.6), (-5.6, 5.6), (5.6, 5.6)): c.circ(cx + dx, cy + dy, 6.6, fill=A, layer="back")
    c.circ(q[0] + 1.6, q[1] + 2.6, 2.7, fill=F2, sw=1.2, layer="front")
    for dx, dy in ((7.4, -7.4), (7.4, 7.4)): c.circ(cx + dx, cy + dy, 2.7, fill=F2, sw=1.2, layer="front")
simple("ab_biotin_streptavidin", "Biotinylated antibody + streptavidin", "biotin streptavidin avidin tetramer biotinylated antibody detection amplification", post=post_biotin)
c = Cv(); scfv(c, Fr(0, 0), F); c.wavy((0, 1), (0, 10), amp=1.5, waves=1.5)
c.poly(starpts(1, 21.5, 11.5, 7.2, 8, jit=.06), fill=F2); c.circ(1, 21.5, 2.6, fill=A, sw=1.2, layer="front")
fin(c, "ab_immunotoxin", "Immunotoxin (scFv-toxin)", "immunotoxin recombinant scFv toxin fusion Pseudomonas exotoxin PE38 diphtheria toxin moxetumomab-like")
OV = lambda col, op=1: (col, op)
c = Cv(); r = igg(c, hinge=10, ticks=2, ang=30)
for fr in (Fr(-6.5, -10, -30, -1), Fr(6.5, -10, 30, 1)):
    c.add(g(ell(0, 0, 6.2, 9, fill=A, sw=SW), "translate(%s %s) rotate(%s)" % (n(fr.pt(9)[0]), n(fr.pt(9)[1]), n(fr.a))), "mid", [fr.pt(0, -6.5), fr.pt(18, 6.5), fr.pt(0, 6.5), fr.pt(18, -6.5)])
    c.add(g(ell(0, 0, 7, 8, fill=A, sw=SW), "translate(%s %s) rotate(%s)" % (n(fr.pt(25.5)[0]), n(fr.pt(25.5)[1]), n(fr.a))), "mid", [fr.pt(18, -7.5), fr.pt(33.5, 7.5), fr.pt(18, 7.5), fr.pt(33.5, -7.5)])
fin(c, "ab_fc_fusion", "Fc-fusion protein (receptor-Fc)", "Fc fusion receptor ectodomain ECD trap decoy receptor etanercept-like aflibercept-like immunoadhesin")
c = Cv(); r = igg(c, hinge=7, ticks=2)
for sx in (-1, 1):
    p = r["fc"]["bot_l" if sx < 0 else "bot_r"]
    pts = [(p[0] + sx * (1 + 1.2 * i) + (2.6 if i % 2 else -2.6), p[1] + 3 + 3.1 * i) for i in range(7)]
    d = smooth(pts, closed=False)
    c.raw(stroke(d, O, 5.2) + stroke(d, A, 2.6), [(x + a, y + a) for x, y in pts for a in (-3, 3)]); c.line((p[0], p[1] - 1), (p[0], p[1] + 3))
fin(c, "ab_peptibody", "Peptibody", "peptibody peptide Fc fusion romiplostim-like bioactive peptide fused to Fc")
def post_mask(c, r):
    for sd in ("L", "R"):
        a = r[sd]; fr = a["fr"]; t = a["top"]
        pts = [fr.pt(t + 0.5, -4.5), fr.pt(t + 6.5, -1.5), fr.pt(t + 8, K / 2), fr.pt(t + 6.5, K + 1.5), fr.pt(t + 0.5, K + 4.5), fr.pt(t + 2.2, K / 2)]
        c.shape(pts, fill=F2, t=.8)
        c.curve([fr.pt(t + 4.5, K + 3.5), fr.pt(t + 1, K + 10.5), fr.pt(t - 8, K + 10), fr.pt(t - 10, K + 5.5)], LW, stroke_dasharray="2.6 2.4")
        q = fr.pt(t - 3.5, K + 11); c.poly([(q[0] - 2.6, q[1] - 2.6), (q[0] + 2.6, q[1] - 2.6), (q[0], q[1] + 2.6)], fill=A, sw=1.1, layer="front")
simple("ab_probody", "Masked antibody (protease-activated)", "Probody masked antibody conditionally active prodrug cleavable linker tumour protease mask peptide paratope", post=post_mask)
def arrowhead(c, p, ang, s=3.4, layer="back"):
    a = off(p, ang, s); b = off(p, ang + 140, s); d = off(p, ang - 140, s)
    c.poly([a, b, d], fill=O, sw=0.8, layer=layer)
def post_ph(c, r):
    a = r["L"]; antigen(c, *a["fr"].pt(a["top"] + 6.5, K / 2), r=6.5)
    b = r["R"]; x, y = b["fr"].pt(b["top"] + 15, K / 2 + 7); antigen(c, x, y, r=6.5, seed=8)
    p0 = b["fr"].pt(b["top"] + 2, K / 2); p1 = b["fr"].pt(b["top"] + 8, K / 2 + 3.5)
    c.line(p0, p1, stroke_dasharray="2.2 2.4")
    cx, cy = r["fc"]["cx"] + 30, r["fc"]["y"] + 22
    c.raw(stroke(arc(cx, cy, 8.5, -150, -20), O, 1.7) + stroke(arc(cx, cy, 8.5, 30, 160), O, 1.7), [(cx - 9, cy - 9), (cx + 9, cy + 9)], "back")
    arrowhead(c, pol(cx, cy, 8.5, -16), 172); arrowhead(c, pol(cx, cy, 8.5, 164), -8)
simple("ab_ph_dependent", "Recycling antibody (pH-dependent binding)", "pH dependent antigen binding recycling sweeping antibody acid switched endosomal release FcRn SMART", post=post_ph)
def glycan(c, r, fuc=True):
    for sd, sx in (("l", -1), ("r", 1)):
        x, y = ch2pt(r, sd, 0, -1)
        xs = [x + sx * 4.2, x + sx * 9.6, x + sx * 15]
        c.line((x, y), (xs[2], y)); c.line((xs[2], y), (xs[2] + sx * 5, y - 4.6)); c.line((xs[2], y), (xs[2] + sx * 5, y + 4.6))
        for xx in xs[:2]: c.rect(xx - 2.3, y - 2.3, 4.6, 4.6, fill=F2, sw=1.1)
        c.circ(xs[2], y, 2.5, fill=F2, sw=1.1, fill_opacity=.45)
        for dy in (-4.6, 4.6): c.circ(xs[2] + sx * 5, y + dy, 2.5, fill=F2, sw=1.1, fill_opacity=.45)
        tx, ty = xs[0], y + 7.2
        c.line((xs[0], y), (tx, ty - 2), **({} if fuc else dict(stroke_dasharray="1.4 1.6")))
        tri = [(tx - 2.9, ty + 2.3), (tx + 2.9, ty + 2.3), (tx, ty - 2.7)]
        if fuc: c.poly(tri, fill=A, sw=1.1)
        else:
            c.poly(tri, fill=N, sw=1.1)
            c.line((tx - 4.6, ty + 3.6), (tx + 4.6, ty - 3.2), 1.6, "front")
simple("ab_igg_glycan", "IgG with Fc N-glycans", "glycosylation N297 Fc glycan G0F fucose GlcNAc mannose glycoform CH2 glycan", post=lambda c, r: glycan(c, r, True), hinge=10)
simple("ab_afucosylated", "Afucosylated (glyco-engineered) IgG", "afucosylated glycoengineered defucosylated enhanced ADCC no core fucose obinutuzumab-like mogamulizumab-like",
       post=lambda c, r: glycan(c, r, False), hinge=10)

# =================================================================== receptors built from antibody parts
def tm(c, x, y0=-3.5, y1=18.5, w=5.6, fill=D, **kw): c.rect(x - w / 2, y0, w, y1 - y0, rx=w / 2, fill=fill, sw=1.4, **kw)
def car(c, x, binder, costim=0, cyt_y=19):
    """One CAR chain through a membrane whose outer leaflet is at y=0."""
    tm(c, x); c.wavy((x, -3), (x, -13), amp=1.3, waves=1.5)
    binder(c, Fr(x, -13.5))
    y = cyt_y; fr = Fr(x, y, 180); u = 0
    c.line((x, 18), (x, y + 1))
    for i in range(costim):
        c.dom(fr, u + 5.5, 0, F2, 1 if i == 0 else LOP, None, w=11, h=11, rx=3.4); u += 11 + 2.2
        c.line(fr.pt(u - 3), fr.pt(u + 1))
    c.dom(fr, u + 10, 0, D, 1, "itam", w=11, h=20, rx=3.4)
    return y + u + 20
def carfig(id, name, kw, costim, binder=None, extra=None, xs=(0,), binders=None):
    c = Cv()
    for i, x in enumerate(xs): car(c, x, (binders[i] if binders else binder or (lambda c, fr: scfv(c, fr, F))), costim)
    memb(c, xs[0] - 21, xs[-1] + K + 21, 0)
    if extra: extra(c)
    fin(c, id, name, kw)
carfig("ab_car_gen1", "CAR, first generation", "chimeric antigen receptor CAR 1st generation scFv hinge transmembrane CD3 zeta ITAM", 0)
carfig("ab_car_gen2", "CAR, second generation", "chimeric antigen receptor CAR 2nd generation scFv CD28 or 4-1BB costimulatory domain CD3 zeta", 1)
carfig("ab_car_gen3", "CAR, third generation", "chimeric antigen receptor CAR 3rd generation scFv CD28 and 4-1BB two costimulatory domains CD3 zeta", 2)
def truck(c):
    for i, (x, y) in enumerate(((27, 33), (34, 41), (26, 46))): star(c, x, y, 3.6, A, k=5)
    c.curve([(14, 40), (19, 39), (22, 38)], LW); arrowhead(c, (23, 37.6), 80, 3)
carfig("ab_car_gen4", "CAR, fourth generation (armoured)", "chimeric antigen receptor CAR 4th generation TRUCK armoured CAR inducible cytokine IL-12 payload cassette", 1, extra=truck)
def tan_binder(c, fr):
    scfv(c, fr, A); c.line(fr.pt(H - 0.4, 0), fr.pt(H + 4.9, 0)); scfv(c, fr.at(H + 4.5, 0), F)
carfig("ab_car_tandem", "Tandem CAR", "tandem CAR TanCAR bispecific CAR two scFv in series one receptor dual antigen targeting", 1, binder=tan_binder)
carfig("ab_car_dual", "Dual CAR", "dual CAR bicistronic two CARs co-expressed dual antigen targeting OR gate", 1, xs=(0, 38),
       binders=[lambda c, fr: scfv(c, fr, F), lambda c, fr: scfv(c, fr, A)])
carfig("ab_car_vhh", "Nanobody CAR", "VHH CAR nanobody-based chimeric antigen receptor single domain binder", 1, binder=lambda c, fr: vhh(c, fr, F))

def tail(c, x, y1, itams, fill, y0=18, op=1):
    c.line((x, y0), (x, y1))
    for i in range(itams):
        yy = y0 + 6 + i * 9.5
        c.rect(x - 2.6, yy, 5.2, 6.4, rx=1.6, fill=fill, sw=1.2, fill_opacity=op if op < 1 else None)
# TCR-CD3
c = Cv(); f0 = Fr(0, 0)
for x, op in ((-K / 2, LOP), (K / 2, 1)):
    c.line((x, -8), (x, -2)); tm(c, x, w=4.8); c.dom(Fr(x, -7), H / 2, 0, D, op); c.dom(Fr(x, -7), H * 1.5 + G, 0, F, op); c.line((x, 18), (x, 22))
c.tick((-1.6, -5), (1.6, -5), 1.3)
for xs_, ops in (((-36, -24), (LOP, 1)), ((24, 36), (1, LOP))):
    for x, op in zip(xs_, ops):
        c.line((x, -7), (x, -2)); tm(c, x, w=4.8); c.dom(Fr(x, -6), 7.5, 0, A, op, None, h=15); tail(c, x, 31, 1, A, op=op)
for x in (-14.5, 14.5):
    tm(c, x, y0=-6.5, w=4.4, fill=F2); tail(c, x, 50, 3, F2)
c.tick((-14.5, -8), (-14.5, -6), 1.3); c.tick((14.5, -8), (14.5, -6), 1.3)
memb(c, -46, 46, 0)
fin(c, "ab_tcr_cd3", "TCR-CD3 complex", "T cell receptor TCR alpha beta CD3 epsilon delta gamma zeta ITAM complex signalling")
# TCR-mimic antibody on peptide-MHC
c = Cv(); tm(c, -6.5, w=4.8); c.line((-6.5, -6), (-6.5, -2))
c.dom(Fr(-6.5, -5), 8, 0, A, 1, None, h=16); c.dom(Fr(6.7, -5), 8, 0, A, LOP, None, h=16)
c.rect(-14.5, -34.5, 29.5, 12, rx=4.5, fill=A)
c.raw(stroke("M-7.5,-36 q3.6,-3.4 7.4,0 q3.6,3.4 7.4,0", O, 5.6) + stroke("M-7.5,-36 q3.6,-3.4 7.4,0 q3.6,3.4 7.4,0", F2, 3), [(-9, -40), (9, -33)], "front")
arm(c, Fr(K / 2 + 0.2, -41 - 2 * H - G, 180, 1), FAB)
memb(c, -30, 30, 0)
fin(c, "ab_tcr_mimic", "TCR-mimic antibody on peptide-MHC", "TCR mimic TCRm antibody peptide MHC pMHC HLA class I intracellular antigen presented peptide Fab")
# BCR
c = Cv(); yb = 3 * H + 2 * G
r = igg(c, cx=0, y=-yb - 5, Larm=FAB, Rarm=FAB, hinge=5, ticks=0, ang=36, fck=dict(nd=3, apart=1))
for x in (-6.45, 6.45): c.line((x, -6), (x, -2)); tm(c, x, w=4.8); c.line((x, 18), (x, 22))
for x, op in ((23, 1), (35, LOP)):
    c.line((x, -7), (x, -2)); tm(c, x, w=4.8); c.dom(Fr(x, -6), 7.5, 0, A, op, None, h=15); tail(c, x, 31, 1, A, op=op)
c.tick((27.5, -4.5), (30.5, -4.5), 1.3)
memb(c, -30, 46, 0)
fin(c, "ab_bcr", "B-cell receptor", "BCR B cell receptor membrane IgM mIgM Ig alpha Ig beta CD79A CD79B ITAM")
# Fc gamma receptor
c = Cv(); r = igg(c, cx=0, y=-62, Larm=FAB, Rarm=FAB, hinge=14)
tm(c, 26, w=4.8); c.line((26, -17), (26, -2)); c.dom(Fr(26, -15), 8, 0, A, 1, None, h=16)
c.dom(Fr(24.6, -32.3, -26), 8, 0, A, 1, None, h=16); tail(c, 26, 28, 1, A)
memb(c, -12, 42, 0)
fin(c, "ab_fcgr_igg", "Fcγ receptor binding IgG", "Fc gamma receptor FcgR CD16 CD32 CD64 binds IgG Fc lower hinge CH2 ADCC ADCP effector function")
# FcRn
c = Cv(); r = igg(c, cx=0, y=-50, Larm=FAB, Rarm=FAB)
for sx in (-1, 1):
    x = sx * 21.5
    tm(c, x, w=4.8); c.line((x, -6), (x, -2)); c.dom(Fr(x, -4.5), 7.5, 0, A, 1, None, h=15)
    c.dom(Fr(x + sx * 12.6, -6.5), 6.5, 0, A, LOP, None, w=11, h=13)
    c.rect(min(sx * 15.2, sx * 35.2), -36.5, 20, 14.5, rx=4.5, fill=A)
memb(c, -40, 40, 0)
fin(c, "ab_fcrn_fc", "FcRn binding IgG Fc", "neonatal Fc receptor FcRn beta-2 microglobulin CH2 CH3 interface IgG recycling half-life endosome")
# immune complex
def mini():
    u = Cv(); r = igg(u, Larm=FAB, Rarm=FAB); return u
c = Cv(); Ra, Rg, S = 36, 25, 0.5
for i in range(3):
    a = 120 * i; x, y = off((0, 0), a, Ra); c.place(mini(), x, y, a + 180, S)
    gx, gy = off((0, 0), a + 60, Rg); antigen(c, gx, gy, 6.8, seed=4 + i)
fin(c, "ab_immune_complex", "Immune complex", "antigen antibody immune complex lattice cross-linking precipitate complement activation")
c = Cv(); r = igg(c, Larm=FAB, Rarm=FAB)
for sd in ("L", "R"):
    a = r[sd]; antigen(c, *a["fr"].pt(a["top"] + 6.3, K / 2), r=6.8, seed=5 if sd == "L" else 9)
fin(c, "ab_antigen_bound", "Antibody bound to antigen", "antibody antigen complex binding bivalent epitope paratope target engagement neutralising")

import more_antibodies
more_antibodies.build(globals())

if __name__ == "__main__":
    L.save()
