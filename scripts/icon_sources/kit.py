"""Shared helpers for the second generation of icons (tissues, assays, instruments ...).

Icons made with `fitter` are drawn in free coordinates: the drawing is
rasterised once to find its painted extent and the view box is fitted round it
(so these scripts need cairosvg and Pillow, like therapeutics.py).

Cells and soft shapes are painted with the shading kit of cell_art.py, where
``fill2`` is the highlight colour (white by default)."""
import io, json, math, os, random, re

import lib
from lib import (F, A, D, O, F2, N, n, el, P, g, path, circ, ell, rect, line, poly, pline, stroke, smooth, pol,
                 regpts, starpts, blob, tubes, arc, SLATE, PINK, CORAL, RED, BLUE, VIOLET, TEAL, YELLOW, SKY, LILAC,
                 CREAM, GOLD, GREEN, PEACH, LPINK, LGREEN, LBLUE)
from cell_art import Sh, radial, ribbon, circ_k, rr_k, body, nuc, minicell, mito, gran, ves, specks, hairs, inside

WHITE = "#FFFFFF"
STEEL = "#C9D1DC"


# ------------------------------------------------------------------ adding icons
def _extent(svg, lo=-160, hi=320, k=2):
    import cairosvg
    from PIL import Image
    doc = re.sub(r"\{\{\w+\}\}", "#000000", svg)
    doc = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%d %d %d %d">%s</svg>' % (lo, lo, hi - lo, hi - lo, doc)
    png = cairosvg.svg2png(bytestring=doc.encode(), output_width=(hi - lo) * k, output_height=(hi - lo) * k)
    bb = Image.open(io.BytesIO(png)).convert("RGBA").split()[3].point(lambda v: 255 if v > 20 else 0).getbbox()
    x0, y0, x1, y1 = bb
    return x0 / k + lo, y0 / k + lo, x1 / k + lo, y1 / k + lo


def fit(svg, pad=2.5, least=44):
    """(svg moved into a view box fitted round it, (w, h))."""
    x0, y0, x1, y1 = _extent(svg)
    w, h = x1 - x0 + 2 * pad, y1 - y0 + 2 * pad
    sc = min(1.0, 198.0 / max(w, h))
    W, H = max(least, math.ceil(w * sc)), max(least, math.ceil(h * sc))
    tx, ty = (W - (x1 - x0) * sc) / 2 - x0 * sc, (H - (y1 - y0) * sc) / 2 - y0 * sc
    if abs(tx) > 0.05 or abs(ty) > 0.05 or sc < 1:
        svg = g(svg, "translate(%.1f %.1f)" % (tx, ty) + (" scale(%.3f)" % sc if sc < 1 else ""))
    return svg, (W, H)


def fitter(L, **defaults):
    """add(id, name, keywords, svg, **colours) for a lib.Lib, with the view box fitted."""
    base = dict(fill=LBLUE, accent=CORAL, detail=TEAL, fill2=GOLD, outline=SLATE)
    base.update(defaults)

    def add(id, name, kw, svg, pad=2.5, **cols):
        c = dict(base); c.update(cols)
        svg, vb = fit(svg, pad)
        used = {k: v for k, v in c.items() if "{{%s}}" % k in svg}
        L.icons.append(dict(id=id, name=name, keywords=kw, viewBox="0 0 %d %d" % vb, colors=used, svg=svg))
    return add


# ------------------------------------------------------------------ reuse of our own drawings
_LIB = {}


def icon(cat, id):
    if cat not in _LIB:
        with open(os.path.join(lib.OUT, cat + ".json")) as f:
            _LIB[cat] = {i["id"]: i for i in json.load(f)["icons"]}
    return _LIB[cat][id]


def use(cat, id, x, y, w=None, h=None, slots=None, flip=False, rot=0):
    """Another icon of this library placed with its centre at (x, y), w wide or h high.
    slots renames colour tokens, e.g. {"fill": "detail"}."""
    ic = icon(cat, id)
    _, _, W, H = map(float, ic["viewBox"].split())
    s = w / W if w else h / H
    svg = ic["svg"]
    if slots:
        svg = re.sub(r"\{\{(\w+)\}\}", lambda m: "{{%s}}" % slots.get(m.group(1), m.group(1)), svg)
    t = "translate(%s %s)" % (n(x), n(y)) + (" rotate(%s)" % n(rot) if rot else "")
    t += " scale(%s %s)" % ("%.3g" % (-s if flip else s), "%.3g" % s) + " translate(%s %s)" % (n(-W / 2), n(-H / 2))
    return g(svg, t)


def mouse(x, y, w=80, flip=False, fill=F, acc=A):
    return use("organisms", "org_mouse", x, y, w=w, flip=flip, slots={"fill": fill[2:-2], "accent": acc[2:-2]})


def mouse_top(x, y, h=90, rot=0, fill=F, acc=A):
    return use("organisms", "org_mouse_top", x, y, h=h, rot=rot, slots={"fill": fill[2:-2], "accent": acc[2:-2]})


# ------------------------------------------------------------------ transforms and lines
def T(svg, x=0, y=0, rot=0, s=1, sy=None):
    t = "translate(%s %s)" % (n(x), n(y)) + (" rotate(%s)" % n(rot) if rot else "")
    if sy is not None: t += " scale(%s %s)" % ("%.3g" % s, "%.3g" % sy)
    elif s != 1: t += " scale(%s)" % ("%.3g" % s)
    return g(svg, t)


def tube(d, w, fill=F, sw=2.0, **kw):
    """A thick outlined line."""
    o, f = tubes(d, w, fill, sw, **kw)
    return o + f


def head(x, y, ang, s=6, color=O):
    """An arrow head with its tip at (x, y), pointing along ang degrees."""
    a = math.radians(ang); c, sn = math.cos(a), math.sin(a)
    bx, by = x - s * c, y - s * sn
    return poly([(x, y), (bx - s * .62 * sn, by + s * .62 * c), (bx + s * .62 * sn, by - s * .62 * c)], fill=color, stroke=color, sw=1)


def arrow(x1, y1, x2, y2, color=O, w=2.4, s=6, dash=None):
    a = math.degrees(math.atan2(y2 - y1, x2 - x1)); r = math.radians(a)
    kw = dict(stroke_dasharray=dash) if dash else {}
    return line(x1, y1, x2 - s * .8 * math.cos(r), y2 - s * .8 * math.sin(r), color, w, **kw) + head(x2, y2, a, s, color)


def carrow(x1, y1, cx, cy, x2, y2, color=O, w=2.4, s=6, dash=None):
    """A curved (quadratic) arrow."""
    a = math.degrees(math.atan2(y2 - cy, x2 - cx)); r = math.radians(a)
    kw = dict(stroke_dasharray=dash) if dash else {}
    return stroke("M%s Q%s %s" % (P(x1, y1), P(cx, cy), P(x2 - s * .6 * math.cos(r), y2 - s * .6 * math.sin(r))), color, w, **kw) + head(x2, y2, a, s, color)


def curve(pts, color=O, w=2.5, closed=False, **kw):
    return stroke(smooth(pts, closed=closed), color, w, **kw)


def wave(x1, y1, x2, y2, amp=3, waves=3, color=O, w=2.0, **kw):
    """A wavy strand from one point to another."""
    k = max(4, int(waves * 8)); dx, dy = x2 - x1, y2 - y1; d = math.hypot(dx, dy) or 1; nx, ny = -dy / d, dx / d
    pts = [(x1 + dx * i / k + nx * amp * math.sin(2 * math.pi * waves * i / k),
            y1 + dy * i / k + ny * amp * math.sin(2 * math.pi * waves * i / k)) for i in range(k + 1)]
    return curve(pts, color, w, **kw)


def helix(x1, y, x2, amp=9, period=34, c1=A, c2=D, w=3.0, rungs=True, phase=0, rc=O):
    """A horizontal double helix."""
    s = ""; L = x2 - x1
    f = lambda x, p: y + amp * math.sin(2 * math.pi * (x - x1) / period + p + phase)
    if rungs:
        x = x1 + period / 14
        while x < x2:
            if abs(f(x, 0) - f(x, math.pi)) > amp * .5:
                s += line(x, f(x, 0), x, f(x, math.pi), rc, 1.5, stroke_opacity=.55)
            x += period / 7
    k = max(8, int(L / period * 16))
    for p, c in ((math.pi, c2), (0, c1)):
        pts = [(x1 + L * i / k, f(x1 + L * i / k, p)) for i in range(k + 1)]
        s += curve(pts, O, w + 2.0) + curve(pts, c, w)
    return s


# ------------------------------------------------------------------ biology pieces
def soft(sh, fill=F, sw=2.4, **kw):
    """Any closed shape, painted like a cell."""
    kw.setdefault("wash", .2)
    return body(sh, fill=fill, sw=sw, **kw)


def shape(knots, fill=F, sw=2.4, t=1.0, **kw):
    return soft(Sh(knots, t=t), fill, sw, **kw)


def rnd_sh(cx, cy, r, ry=None, seed=1, jit=.04, bumps=(), waves=(), rot=0):
    return Sh(poly=radial(cx, cy, r, ry=ry, jit=jit, seed=seed, bumps=bumps, waves=waves, rot=rot))


def cell(cx, cy, r, fill=F, nfill=A, ry=None, seed=1, jit=.05, nr=.45, ndx=0, ndy=0, sw=2.2, bumps=(), waves=(), rot=0, nry=None):
    """A shaded cell with a nucleus."""
    if r <= 14 and not bumps and not waves and not ry:
        s = minicell(cx, cy, r, fill=fill, sw=sw)
    else:
        sh = rnd_sh(cx, cy, r, ry, seed, jit, bumps, waves, rot)
        s = body(sh, fill=fill, sw=sw, depth=min(6, r * .16), base=min(2, r * .06), mid=False, glw=min(2.2, max(1.1, r * .07)), wash=.2)
    if nr:
        s += nuc(cx + ndx, cy + ndy, r * nr, (nry * r) if nry else None, rot=rot, seed=seed + 3, fill=nfill, gl=r * nr > 6, sw=1.4)
    return s


def prot(cx, cy, r, fill=F, ry=None, seed=1, jit=.09, rot=0, sw=2.0, bumps=()):
    """A globular protein."""
    sh = rnd_sh(cx, cy, r, ry, seed, jit, bumps, (), rot)
    return body(sh, fill=fill, sw=sw, depth=min(5, r * .18), base=min(1.5, r * .06), mid=False, wash=.18, glw=min(2, max(1, r * .08)))


def ab(x, y, s=0.4, rot=0, cf=A, ca=None, sw=2.2):
    """A small antibody, hinge at (x, y), arms up (about 70 wide and 60 high at s = 1)."""
    ca = ca or cf
    oh, fh = tubes(["M-4,30 V0 L-21,-27", "M4,30 V0 L21,-27"], 6.5, cf, sw)
    ol, fl = tubes(["M-29,-19 L-15,3", "M29,-19 L15,3"], 5.5, ca, sw)
    return T(oh + ol + fh + fl, x, y, rot, s)


def membrane(x1, x2, y, t=10, fill=F, curve_=0, heads=True, pitch=6.2, sw=1.0):
    """A horizontal lipid bilayer band centred on y; curve_ bows it (positive = upwards)."""
    f = lambda x: y - curve_ * (1 - ((x - (x1 + x2) / 2) / ((x2 - x1) / 2)) ** 2)
    xs = []; x = x1 + pitch / 2
    while x <= x2 - pitch / 2 + .1:
        xs.append(x); x += pitch
    s = ""
    for x in xs:
        s += line(x - 1, f(x) - t / 2, x - 1, f(x) + t / 2, O, .9, stroke_opacity=.45) + line(x + 1.3, f(x) - t / 2, x + 1.3, f(x) + t / 2, O, .9, stroke_opacity=.45)
    if heads:
        for x in xs:
            s += circ(x, f(x) - t / 2, pitch / 2, fill=fill, sw=sw) + circ(x, f(x) + t / 2, pitch / 2, fill=fill, sw=sw)
    return s


def syringe(x, y, ang=-45, s=1.0, liquid=A, body_=F2, needle=18):
    """A syringe with its needle tip at (x, y); ang = direction from the tip to the plunger (degrees)."""
    q = line(0, 0, needle, 0, O, 1.6)
    q += rect(needle, -2.6, 4, 5.2, rx=1, fill=O, sw=1)
    b = needle + 4
    q += rect(b, -6.5, 30, 13, rx=2, fill=body_, sw=2) + rect(b + 1.5, -5, 17, 10, rx=1, fill=liquid, stroke=None)
    for i in range(1, 5): q += line(b + 5.5 * i, -6.5, b + 5.5 * i, -2.8, O, 1)
    q += rect(b + 18, -5.2, 4, 10.4, fill=O, stroke=None)
    q += rect(b + 30, -10, 3.4, 20, rx=1.5, fill=body_, sw=1.8)
    q += rect(b + 33.4, -2.4, 11, 4.8, fill=body_, sw=1.6) + rect(b + 44, -8, 3.6, 16, rx=1.6, fill=body_, sw=1.8)
    return T(q, x, y, ang, s)


def box(x, y, w, h, rx=5, fill=F, sw=2.4, shade=True, gloss=True, hi=F2):
    """A moulded casing: flat colour, a shaded base and side, a highlight on top."""
    s = rect(x, y, w, h, rx=rx, fill=fill, sw=sw)
    if shade and h > 12:
        s += rect(x + 1.6, y + h * .78, w - 3.2, h * .22 - 1.6, rx=min(rx, h * .08), fill=O, stroke=None, fill_opacity=.13)
        s += rect(x + w - max(3, w * .09) - 1.4, y + 2, max(3, w * .09), h - 4, rx=1.5, fill=O, stroke=None, fill_opacity=.08)
    if gloss and w > 14 and h > 8:
        s += line(x + rx + 1, y + 3.6, x + min(w * .55, w - rx - 1), y + 3.6, hi, 2, stroke_opacity=.85)
    return s


def screen(x, y, w, h, content="", fill=F2, rx=2.5):
    return rect(x, y, w, h, rx=rx, fill=O, sw=2) + rect(x + 2.2, y + 2.2, w - 4.4, h - 4.4, rx=1, fill=fill, stroke=None) + content


def trace(pts, x, y, w, h, color=A, sw=2.0, smooth_=True):
    """A small curve in a box; pts in 0..1 with y upwards."""
    q = [(x + px * w, y + h - py * h) for px, py in pts]
    return curve(q, color, sw) if smooth_ else pline(q, color, sw)


def axes(x, y, w, h, sw=2.4):
    return pline([(x, y), (x, y + h), (x + w, y + h)], O, sw)


def bars(x, y, h, vals, bw=9, gap=4, cols=(A,), sw=1.8):
    """Bars standing on y + h."""
    return "".join(rect(x + i * (bw + gap), y + h - v * h, bw, v * h, fill=cols[i % len(cols)], sw=sw) for i, v in enumerate(vals))


def star(cx, cy, r, fill=A, k=5, inner=.48, sw=1.4):
    return poly(starpts(cx, cy, r, r * inner, k), fill=fill, sw=sw)


def spark(x, y, r=5, color=A, k=8, w=1.8):
    return "".join(line(*pol(x, y, r * .45, 360 * i / k), *pol(x, y, r, 360 * i / k), color, w) for i in range(k))


def hexagon(cx, cy, r, fill=F, sw=2.2, start=-90):
    return poly(regpts(cx, cy, r, 6, start), fill=fill, sw=sw)


# ------------------------------------------------------------------ a stroke font (for ions, phases, bases)
_G = {
    "A": "M0 6L2 0L4 6M.8 4H3.2", "B": "M0 6V0H2.5Q4 0 4 1.5Q4 3 2.5 3H0M2.5 3Q4.2 3 4.2 4.5Q4.2 6 2.5 6H0",
    "C": "M4 1Q3.2 0 2 0Q0 0 0 3Q0 6 2 6Q3.2 6 4 5", "D": "M0 0H1.6Q4 0 4 3Q4 6 1.6 6H0Z", "E": "M4 0H0V6H4M0 3H3",
    "F": "M4 0H0V6M0 3H3", "G": "M4 1Q3.2 0 2 0Q0 0 0 3Q0 6 2 6Q4 6 4 4V3.2H2.4", "H": "M0 0V6M4 0V6M0 3H4",
    "I": "M2 0V6M1 0H3M1 6H3", "K": "M0 0V6M4 0L0 3.6M1.4 2.6L4 6", "L": "M0 0V6H3.6", "M": "M0 6V0L2 3L4 0V6",
    "N": "M0 6V0L4 6V0", "O": "M2 0Q4 0 4 3Q4 6 2 6Q0 6 0 3Q0 0 2 0Z", "P": "M0 6V0H2.4Q4 0 4 1.7Q4 3.4 2.4 3.4H0",
    "R": "M0 6V0H2.4Q4 0 4 1.6Q4 3.2 2.4 3.2H0M2.2 3.2L4 6",
    "S": "M3.8 .9Q3 0 2 0Q.2 0 .2 1.5Q.2 2.7 2 3Q3.9 3.3 3.9 4.6Q3.9 6 2 6Q.8 6 0 5",
    "T": "M0 0H4M2 0V6", "U": "M0 0V4Q0 6 2 6Q4 6 4 4V0", "V": "M0 0L2 6L4 0", "W": "M0 0L1 6L2 2L3 6L4 0",
    "X": "M0 0L4 6M4 0L0 6", "Y": "M0 0L2 3L4 0M2 3V6", "Z": "M0 0H4L0 6H4", "0": "M2 0Q4 0 4 3Q4 6 2 6Q0 6 0 3Q0 0 2 0Z",
    "1": "M.8 1.2L2.4 0V6", "2": "M.2 1.4Q.6 0 2.1 0Q3.8 0 3.8 1.6Q3.8 2.8 0 6H4", "3": "M.3 .6Q1 0 2 0Q3.8 0 3.8 1.5Q3.8 3 1.8 3Q4 3 4 4.5Q4 6 2 6Q.8 6 .1 5.2",
    "4": "M3 6V0L0 4H4", "5": "M3.7 0H.6L.3 2.8Q1 2.3 2 2.3Q4 2.3 4 4.1Q4 6 2 6Q.8 6 .1 5.3", "6": "M3.4 .2Q.2 .8 .1 4Q.1 6 2 6Q4 6 4 4.2Q4 2.5 2.2 2.5Q.8 2.5 .2 3.6",
    "8": "M2 0Q3.7 0 3.7 1.5Q3.7 3 2 3Q.3 3 .3 1.5Q.3 0 2 0M2 3Q4 3 4 4.5Q4 6 2 6Q0 6 0 4.5Q0 3 2 3",
    "7": "M0 0H4L1.4 6", "9": "M.6 5.8Q3.8 5.2 3.9 2Q3.9 0 2 0Q0 0 0 1.8Q0 3.5 1.8 3.5Q3.2 3.5 3.8 2.4", "J": "M3.6 0V4.2Q3.6 6 1.8 6Q.4 6 0 4.8", "Q": "M2 0Q4 0 4 3Q4 6 2 6Q0 6 0 3Q0 0 2 0ZM2.4 4L4.2 6.2",
    "+": "M2 1.2V4.8M.2 3H3.8", "-": "M.4 3H3.6", "/": "M4 0L0 6", "?": "M.4 1.4Q.8 0 2.1 0Q3.8 0 3.8 1.5Q3.8 2.5 2 3.3V4.2M2 5.8h.1",
}


def text(s, x, y, h=10, color=O, sw=None, anchor="middle"):
    """Capitals and digits drawn as strokes, h high, centred on (x, y)."""
    k = h / 6.0; adv = 5.6 * k; W = adv * len(s) - 1.6 * k; sw = sw or max(1.2, h * .17)
    x0 = x - W / 2 if anchor == "middle" else x
    out = ""
    for i, ch in enumerate(s):
        if ch == " ": continue
        d = re.sub(r"([MLHVQZmh])", r" \1 ", _G[ch.upper()]).split()
        res = []; cmd = None; it = 0
        ox, oy = x0 + i * adv, y - h / 2
        for tok in d:
            if re.fullmatch(r"[MLHVQZmh]", tok):
                cmd = tok; res.append(tok); it = 0; continue
            v = float(tok)
            if cmd == "H": res.append(n(ox + v * k))
            elif cmd == "V": res.append(n(oy + v * k))
            elif cmd == "h": res.append(n(v * k))
            else:
                res.append(n((ox if it % 2 == 0 else oy) + v * k)); it += 1
        out += stroke(" ".join(res), color, sw)
    return out
