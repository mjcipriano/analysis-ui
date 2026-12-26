"""Drawing kit for the illustrated cell icons (used by cells.py).

Everything is flat SVG with colour-slot tokens, so the "painting" is done by
layering translucent shapes:

* light comes from the upper left;
* a cell body is: fill + outline, the same shape in the outline colour at low
  opacity (the shade), then the fill colour again on an inset copy of the
  contour that is pushed towards the light (leaving a soft shadow crescent on
  the lower right and a thin darker rim all round), a pale wash of the
  highlight colour over the lit part of the cytoplasm, and a gloss arc with a
  dot on the upper left;
* nuclei follow the same recipe on a smaller scale, plus chromatin clumps and
  a nucleolus;
* organelles are hints at low contrast.

The inset contours are computed, not clipped (the icon format has no clipping):
each contour point moves inwards along its normal by a distance that depends
on which way the normal faces, limited by the local half-thickness of the
shape so thin parts (pseudopodia, processes) never fold over.
"""
import math, random
import numpy as np
import lib
from lib import (F, A, D, O, F2, N, n, el, P, g, path, circ, ell, line, pol)

SH = np.array([0.62, 0.78])          # where the shadow falls (y points down)
LT = -SH
OSW = OSW_ = 2.4                     # outer outline
WHITE = "#FFFFFF"


# ------------------------------------------------------------------ compact markup
def _r(v, prec=1): return round(float(v) + 0.0, prec)


def _nums(vals):
    """Numbers of a path command, as short as the grammar allows (no leading zero, no space before a minus)."""
    out = ""
    for v in vals:
        t = ("%.1f" % v).rstrip("0").rstrip(".")
        if t in ("-0", ""): t = "0"
        if t.startswith("0.") : t = t[1:]
        elif t.startswith("-0."): t = "-" + t[2:]
        out += t if (not out or t[0] == "-") else " " + t
    return out


nums = _nums


def smooth(pts, closed=True, t=1.0, prec=1):
    """The same Catmull-Rom curve as lib.smooth, written compactly: relative coordinates and the
    smooth-curve shorthand (the first control point of every segment mirrors the last of the one before)."""
    q = lambda v: _r(v, prec)
    m = len(pts); cur = (q(pts[0][0]), q(pts[0][1])); d = "M" + _nums(cur); first = True
    for i in (range(m) if closed else range(m - 1)):
        p0 = pts[(i - 1) % m] if (closed or i > 0) else pts[i]
        p1 = pts[i]; p2 = pts[(i + 1) % m]
        p3 = pts[(i + 2) % m] if (closed or i + 2 < m) else p2
        c1 = (q(p1[0] + (p2[0] - p0[0]) / 6 * t), q(p1[1] + (p2[1] - p0[1]) / 6 * t))
        c2 = (q(p2[0] - (p3[0] - p1[0]) / 6 * t), q(p2[1] - (p3[1] - p1[1]) / 6 * t))
        e = (q(p2[0]), q(p2[1]))
        if first: d += "c" + _nums([c1[0] - cur[0], c1[1] - cur[1], c2[0] - cur[0], c2[1] - cur[1], e[0] - cur[0], e[1] - cur[1]]); first = False
        else: d += "s" + _nums([c2[0] - cur[0], c2[1] - cur[1], e[0] - cur[0], e[1] - cur[1]])
        cur = e
    return d + ("Z" if closed else "")


def cpath(d, fill=F, stroke_=None, sw=OSW_, **kw):
    """A closed smooth shape (no cap/join attributes: it has no corners)."""
    a = dict(d=d, fill=fill)
    if stroke_: a.update(stroke=stroke_, stroke_width=sw)
    a.update(kw); return el("path", **a)


def stroke(d, color=O, sw=2.5, **kw):
    """An unfilled line: round caps; round joins only where the path can have corners."""
    a = dict(d=d, fill=N, stroke=color, stroke_width=sw, stroke_linecap="round")
    if any(ch in d for ch in "LlHhVv") or d.count("M") + d.count("m") > 1: a["stroke_linejoin"] = "round"
    a.update(kw); return el("path", **a)


def grp(content, **attrs):
    """A group that carries the paint shared by its children."""
    return "<g%s>%s</g>" % ("".join(' %s="%s"' % (k.replace("_", "-"), n(v)) for k, v in attrs.items() if v is not None), content) if content else ""


def dot(x, y, r): return '<circle cx="%s" cy="%s" r="%s"/>' % (n(x), n(y), n(r))


# ------------------------------------------------------------------ geometry
def cr_dense(knots, closed=True, t=1.0, step=1.0):
    """Points along the Catmull-Rom curve that lib.smooth draws through knots."""
    pts = []; m = len(knots)
    for i in (range(m) if closed else range(m - 1)):
        p0 = knots[(i - 1) % m] if (closed or i > 0) else knots[i]
        p1 = knots[i]; p2 = knots[(i + 1) % m]
        p3 = knots[(i + 2) % m] if (closed or i + 2 < m) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6 * t, p1[1] + (p2[1] - p0[1]) / 6 * t)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6 * t, p2[1] - (p3[1] - p1[1]) / 6 * t)
        k = max(3, int(math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / step))
        for j in range(k):
            u = j / k; v = 1 - u
            pts.append((v * v * v * p1[0] + 3 * v * v * u * c1[0] + 3 * v * u * u * c2[0] + u * u * u * p2[0],
                        v * v * v * p1[1] + 3 * v * v * u * c1[1] + 3 * v * u * u * c2[1] + u * u * u * p2[1]))
    if not closed: pts.append(tuple(knots[-1]))
    return pts


def resample(poly, step=1.0, closed=True):
    Pn = np.asarray(poly, float)
    Q = np.vstack([Pn, Pn[:1]]) if closed else Pn
    seg = np.hypot(*(Q[1:] - Q[:-1]).T); cum = np.concatenate([[0], np.cumsum(seg)])
    k = max(8, int(cum[-1] / step))
    u = np.linspace(0, cum[-1], k, endpoint=not closed)
    return np.stack([np.interp(u, cum, Q[:, 0]), np.interp(u, cum, Q[:, 1])], 1)


def _rdp(pts, tol):
    if len(pts) < 3: return list(pts)
    a = np.asarray(pts[0]); b = np.asarray(pts[-1]); ab = b - a; L = math.hypot(*ab)
    M = np.asarray(pts[1:-1])
    dist = np.hypot(*(M - a).T) if L < 1e-9 else np.abs(ab[0] * (M[:, 1] - a[1]) - ab[1] * (M[:, 0] - a[0])) / L
    i = int(np.argmax(dist))
    if dist[i] <= tol: return [pts[0], pts[-1]]
    return _rdp(pts[:i + 2], tol)[:-1] + _rdp(pts[i + 1:], tol)


def simplify(poly, tol=0.2, closed=True):
    pts = [tuple(p) for p in np.asarray(poly, float)]
    if not closed: return _rdp(pts, tol)
    a = np.asarray(pts); far = int(np.argmax(np.hypot(*(a - a[0]).T)))
    return _rdp(pts[:far + 1], tol)[:-1] + _rdp(pts[far:] + pts[:1], tol)[:-1]


def fitknots(poly, tol=0.25, closed=True, kmax=90):
    """Few knots whose Catmull-Rom curve (lib.smooth) stays within tol of a dense polygon/polyline."""
    Pn = np.asarray(poly, float); m = len(Pn)
    if m < 5: return [tuple(p) for p in Pn]
    Q = np.vstack([Pn, Pn[:1]]) if closed else Pn
    cum = np.concatenate([[0], np.cumsum(np.hypot(*(Q[1:] - Q[:-1]).T))])
    k0 = 5 if closed else 2
    idx = sorted(set(int(round(i * (m if closed else m - 1) / k0)) for i in range(k0 + (0 if closed else 1))))
    while True:
        k = len(idx); K = Pn[idx]; worst = (0, None)
        for s in (range(k) if closed else range(k - 1)):
            i0 = idx[s]; i1 = idx[(s + 1) % k] if closed else idx[s + 1]
            if closed and i1 <= i0: i1 += m
            if i1 - i0 < 2: continue
            p1 = K[s]; p2 = K[(s + 1) % k]
            p0 = K[(s - 1) % k] if (closed or s > 0) else p1
            p3 = K[(s + 2) % k] if (closed or s + 2 < k) else p2
            c1 = p1 + (p2 - p0) / 6; c2 = p2 - (p3 - p1) / 6
            u = np.linspace(0, 1, 4 * (i1 - i0) + 1)[:, None]; v = 1 - u
            B = v ** 3 * p1 + 3 * v * v * u * c1 + 3 * v * u * u * c2 + u ** 3 * p2
            ii = np.arange(i0 + 1, i1); pts = Pn[ii % m]
            dist = np.sqrt(((pts[:, None, :] - B[None, :, :]) ** 2).sum(2)).min(1)
            j = int(np.argmax(dist))
            if dist[j] > worst[0]: worst = (float(dist[j]), int(ii[j] % m))
        if worst[0] <= tol or k >= kmax or worst[1] in idx: break
        idx = sorted(idx + [worst[1]])
    return [tuple(p) for p in Pn[idx]]


def pd(poly, tol=0.25, closed=True, prec=1):
    """Path data of a smooth curve through a dense polygon/polyline."""
    return smooth(fitknots(poly, tol, closed), closed=closed, prec=prec)


def tf(pts, ang=0, cx=0, cy=0, sx=1, sy=None, dx=0, dy=0):
    """Scale then rotate points about (cx, cy), then shift."""
    sy = sx if sy is None else sy; c = math.cos(math.radians(ang)); s = math.sin(math.radians(ang)); out = []
    for x, y in pts:
        x = (x - cx) * sx; y = (y - cy) * sy
        out.append((cx + x * c - y * s + dx, cy + x * s + y * c + dy))
    return out


class Sh:
    """A closed shape: path data plus a dense contour with normals and local half-thickness."""
    def __init__(self, knots=None, poly=None, t=1.0, tol=0.35):
        if poly is None:
            self.d = smooth(knots, t=t); Pn = resample(cr_dense(knots, True, t, 0.6), 1.0)
        else:
            Pn = resample(poly, 1.0); self.d = pd(Pn, tol)
        self.P = Pn
        T = np.roll(Pn, -1, 0) - np.roll(Pn, 1, 0); T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]
        x, y = Pn.T; area = 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
        self.area = abs(area); self.R = math.sqrt(self.area / math.pi)
        Nn = np.stack([T[:, 1], -T[:, 0]], 1)
        if area < 0: Nn = -Nn
        self.N = Nn
        # centroid
        cr = x * np.roll(y, -1) - np.roll(x, -1) * y
        self.c = (float(np.sum((x + np.roll(x, -1)) * cr) / (6 * area)), float(np.sum((y + np.roll(y, -1)) * cr) / (6 * area)))
        # radius of the largest inscribed circle touching each contour point
        V = Pn[None, :, :] - Pn[:, None, :]
        dot = -(V * Nn[:, None, :]).sum(2); d2 = (V * V).sum(2)
        with np.errstate(divide="ignore", invalid="ignore"):
            r = np.where(dot > 1e-6, d2 / (2 * dot), np.inf)
        m = len(Pn); idx = np.arange(m); gapm = np.abs((idx[None, :] - idx[:, None] + m // 2) % m - m // 2)
        r[gapm < 4] = np.inf
        rho = np.minimum(r.min(1), 1e3); w = max(3, min(15, m // 6)) | 1
        rs = np.convolve(np.concatenate([rho[-w:], rho, rho[:w]]), np.ones(w) / w, "same")[w:-w]
        self.rho = np.minimum(rho * 1.1, rs)

    def _offset(self, base, depth, power=1.5, k=0.72, dirn=SH):
        s = np.clip((self.N @ dirn + 1) / 2, 0, 1) ** power
        off = np.minimum(base + depth * s, k * self.rho)
        w = max(3, min(13, len(off) // 7)) | 1; ker = np.ones(w) / w
        for _ in range(2):
            off = np.convolve(np.concatenate([off[-w:], off, off[:w]]), ker, "same")[w:-w]
        off = np.minimum(off, 0.92 * self.rho)
        return self.P - self.N * off[:, None]

    def under(self, d=0.35):
        """A cheap copy of the contour, just inside it (its edge hides under the outline)."""
        return pd(self._offset(d, 0), 0.6, prec=0)

    def inset(self, base, depth=0, power=1.5, k=0.72, dirn=SH, tol=0.5, prec=1, soft=5):
        """Path of the contour moved inwards (more on the side facing dirn); soft rounds off the creases
        that an inset contour gets opposite the corners of the shape."""
        Q = self._offset(base, depth, power, k, dirn)
        w = min(soft, len(Q) // 6) | 1
        if w >= 3:
            ker = np.ones(w) / w
            Q = np.stack([np.convolve(np.concatenate([Q[-w:, j], Q[:, j], Q[:w, j]]), ker, "same")[w:-w] for j in (0, 1)], 1)
        return pd(Q, tol, prec=prec)

    def gloss(self, off=3.4, thr=0.7, w=2.2, op=0.75, maxruns=1, minlen=7, dot=True, hi=F2, trim=0.1):
        """Highlight arc(s) just inside the contour where it faces the light."""
        m = len(self.P); mask = (self.N @ LT > thr) & (self.rho > off * 1.35)
        if mask.all(): mask[0] = False
        if not mask.any(): return ""
        start = int(np.argmin(mask)); runs = []; cur = []
        for j in range(1, m + 1):
            i = (start + j) % m
            if mask[i]: cur.append(i)
            elif cur: runs.append(cur); cur = []
        if cur: runs.append(cur)
        runs = sorted([r for r in runs if len(r) >= minlen], key=len, reverse=True)[:maxruns]
        Q = self.P - self.N * off; out = ""
        for r in runs:
            t0 = int(len(r) * trim); r = r[t0:len(r) - t0] if len(r) - 2 * t0 >= 4 else r
            # the dot goes at the end that is further to the right (the arc "runs out" along the top)
            if Q[r[0]][0] > Q[r[-1]][0]: r = r[::-1]
            cut = max(3, int(w * 2.1)) if (dot and len(r) > 14) else 0
            body = r[:len(r) - cut] if cut else r
            dd = pd(Q[body], 0.3, closed=False)
            if cut: dd += "M%sh.01" % _nums([_r(Q[r[-1]][0]), _r(Q[r[-1]][1])])
            out += el("path", d=dd, fill=N, stroke=hi, stroke_width=w, stroke_opacity=op, stroke_linecap="round")
        return out

    def at(self, frac):
        """Point on the contour at a fraction of its length and the angle (deg) of the outward normal there."""
        i = int(round(frac * len(self.P))) % len(self.P)
        return float(self.P[i][0]), float(self.P[i][1]), math.degrees(math.atan2(self.N[i][1], self.N[i][0]))

    def toward(self, deg, c=None):
        """The contour point furthest out in the direction deg from the centre (or c)."""
        c = c or self.c; a = math.radians(deg); V = self.P - np.asarray(c)
        ang = np.arctan2(V[:, 1], V[:, 0]); dv = np.abs((ang - a + math.pi) % (2 * math.pi) - math.pi)
        i = int(np.argmin(dv - 1e-4 * np.hypot(*V.T)))
        return float(self.P[i][0]), float(self.P[i][1]), math.degrees(math.atan2(self.N[i][1], self.N[i][0]))


# ------------------------------------------------------------------ contours
def circ_k(cx, cy, r, ry=None, k=9, jit=0.04, seed=1, rot=0, aj=5):
    """Knots of a slightly irregular circle/ellipse."""
    rnd = random.Random(seed); ry = ry or r; pts = []
    for i in range(k):
        f = 1 + rnd.uniform(-jit, jit); a = math.radians(360.0 * i / k + rnd.uniform(-aj, aj))
        pts.append((cx + math.cos(a) * r * f, cy + math.sin(a) * ry * f))
    return tf(pts, rot, cx, cy) if rot else pts


def rr_k(x, y, w, h, r=8, jit=0.6, seed=1, bulge=1.5, rs=None):
    """Knots of a soft rounded rectangle; rs = radii (tl, tr, br, bl); sides bow out by bulge."""
    rnd = random.Random(seed); tl, tr, br, bl = rs or (r, r, r, r); j = lambda: rnd.uniform(-jit, jit); c = 0.29
    pts = [(x + tl, y), (x + w / 2, y - bulge), (x + w - tr, y), (x + w - tr * c, y + tr * c),
           (x + w, y + tr), (x + w + bulge, y + h / 2), (x + w, y + h - br), (x + w - br * c, y + h - br * c),
           (x + w - br, y + h), (x + w / 2, y + h + bulge), (x + bl, y + h), (x + bl * c, y + h - bl * c),
           (x, y + h - bl), (x - bulge, y + h / 2), (x, y + tl), (x + tl * c, y + tl * c)]
    return [(px + j(), py + j()) for px, py in pts]


def radial(cx, cy, r, bumps=(), ry=None, jit=0.03, seed=1, rot=0, m=180, waves=(), swirl=0):
    """Dense contour r(theta) = r * (1 + bumps + waves + noise).
    bumps: (angle_deg, height, width_deg[, power]) - smooth cosine bumps (height in units of r, may be negative);
    waves: (count, amplitude, phase_deg); swirl: degrees of twist per unit of extra radius."""
    rnd = random.Random(seed); ry = ry or r
    ph = [(rnd.uniform(0, 6.28), rnd.uniform(0.5, 1)) for _ in range(3)]
    pts = []
    for i in range(m):
        th = 360.0 * i / m; a = math.radians(th); f = 1.0
        for b in bumps:
            ang, hgt, wid = b[:3]; pw = b[3] if len(b) > 3 else 1.0
            d = abs((th - ang + 180) % 360 - 180)
            if d < wid: f += hgt * (0.5 + 0.5 * math.cos(math.pi * d / wid)) ** pw
        for cnt, amp, p0 in waves: f += amp * math.sin(cnt * a + math.radians(p0))
        f += jit * sum(w * math.sin((q + 2) * a + p) for q, (p, w) in enumerate(ph)) / 1.5
        a += math.radians(swirl * (f - 1))            # arms lean and curl the further out they reach
        pts.append((cx + math.cos(a) * r * f, cy + math.sin(a) * ry * f))
    return tf(pts, rot, cx, cy) if rot else pts


def lobes(cx, cy, circles, m=220, jit=0.0, seed=1):
    """Dense outline of a union of overlapping circles (x, y, r) as seen from (cx, cy): rounded lobes with creases between them."""
    rnd = random.Random(seed); ph = rnd.uniform(0, 6.28); pts = []
    for i in range(m):
        a = 2 * math.pi * i / m; dx, dy = math.cos(a), math.sin(a); best = 0.0
        for x, y, r in circles:
            bx, by = x - cx, y - cy; t = bx * dx + by * dy; disc = r * r - (bx * bx + by * by - t * t)
            if disc >= 0: best = max(best, t + math.sqrt(disc))
        best *= 1 + jit * math.sin(3 * a + ph)
        pts.append((cx + dx * best, cy + dy * best))
    # soften the creases a little so the contour stays smooth
    Pn = np.asarray(pts); k = np.array([1, 2, 3, 2, 1]) / 9
    for j in (0, 1): Pn[:, j] = np.convolve(np.concatenate([Pn[-2:, j], Pn[:, j], Pn[:2, j]]), k, "valid")
    return [tuple(p) for p in Pn]


def ribbon(center, widths, cap=True, closed_center=False, step=1.5):
    """Outline (dense) of a band along a smooth centre line; widths = full width at each centre knot."""
    C = np.asarray(cr_dense(center, closed_center, 1.0, step)); m = len(center)
    kn = np.linspace(0, 1, len(widths)); u = np.linspace(0, 1, len(C)); W = np.interp(u, kn, widths) / 2
    T = np.gradient(C, axis=0); T /= np.maximum(np.hypot(*T.T), 1e-9)[:, None]; Nn = np.stack([T[:, 1], -T[:, 0]], 1)
    L = C + Nn * W[:, None]; Rr = C - Nn * W[:, None]
    out = [tuple(p) for p in L]
    if cap:
        e = C[-1]; a0 = math.atan2(Nn[-1][1], Nn[-1][0])
        out += [(e[0] + W[-1] * math.cos(a0 - q), e[1] + W[-1] * math.sin(a0 - q)) for q in np.linspace(0.3, math.pi - 0.3, 5)] if W[-1] > 0.8 else [tuple(e + T[-1] * 0.6)]
    out += [tuple(p) for p in Rr[::-1]]
    if cap:
        e = C[0]; a0 = math.atan2(-Nn[0][1], -Nn[0][0])
        out += [(e[0] + W[0] * math.cos(a0 - q), e[1] + W[0] * math.sin(a0 - q)) for q in np.linspace(0.3, math.pi - 0.3, 5)] if W[0] > 0.8 else [tuple(e - T[0] * 0.6)]
    return out


def along(center, fr, closed=False):
    """Point and tangent angle (deg) at fraction fr of a smooth open centre line."""
    C = resample(cr_dense(center, closed, 1.0, 0.8), 0.5, closed=closed); i = min(len(C) - 2, max(0, int(fr * (len(C) - 1))))
    return float(C[i][0]), float(C[i][1]), math.degrees(math.atan2(C[i + 1][1] - C[i][1], C[i + 1][0] - C[i][0]))


# ------------------------------------------------------------------ painting
def shade(sh, fill=F, base=2.0, depth=6.0, rim=0.2, mid=None, wash=0.22, gl=True, hi=F2, glw=2.2, gloff=None, runs=1):
    """Shading layers for a shape whose flat fill is already drawn."""
    s = cpath(sh.under(), O, fill_opacity=rim)
    big = sh.R > 20
    if mid is None: mid = sh.R > 24 and len(sh.d) < 520
    if mid: s += cpath(sh.inset(max(base * 0.5, 0), depth * 0.45, tol=0.7, prec=0, soft=7), fill, fill_opacity=0.55)
    s += cpath(sh.inset(base, depth, prec=0 if big else 1), fill)
    if wash: s += cpath(sh.inset(base + 2.5, depth * 2.6, power=1.0, k=0.62, tol=0.8, prec=0, soft=19), hi, fill_opacity=wash)
    if gl: s += sh.gloss(off=gloff or (base + glw * 0.5 + 1.4), w=glw, hi=hi, maxruns=runs)
    return s


def body(sh, fill=F, sw=OSW, **kw):
    """A complete cell body: fill, outline and shading."""
    return cpath(sh.d, fill, O, sw) + shade(sh, fill, **kw)


def blobs(pts, r, seed=1, fill=O, op=0.16, jit=0.25):
    rnd = random.Random(seed); s = ""
    for x, y in pts:
        rr = r * rnd.uniform(0.75, 1.2)
        s += el("ellipse", rx=rr, ry=rr * rnd.uniform(0.55, 0.85), transform="translate(%s %s) rotate(%s)" % (n(x), n(y), n(rnd.uniform(0, 180))))
    return grp(s, fill=fill, fill_opacity=op)


def nucsh(sh, fill=A, sw=1.6, nl=1, chrom=3, seed=1, hi=F2, gl=True, nlpos=None, depth=None):
    """A nucleus on any shape: envelope, shading, chromatin clumps, nucleolus, gloss."""
    R = sh.R; rnd = random.Random(seed * 7 + 3)
    s = cpath(sh.d, fill, O, sw)
    s += cpath(sh.under(0.3) if R > 9 else sh.d, O, fill_opacity=0.24)
    s += cpath(sh.inset(0.9, depth or max(1.5, R * 0.34), k=0.7), fill)
    m = len(sh.P); pts = []
    for q in range(chrom):
        i = int((q + rnd.uniform(0.1, 0.9)) / chrom * m) % m
        d = min(sh.rho[i] * 0.55, R * rnd.uniform(0.3, 0.42))
        pts.append(tuple(sh.P[i] - sh.N[i] * d))
    if chrom: s += blobs(pts, max(1.0, R * 0.2), seed=seed, op=0.17)
    if nl:
        cx, cy = sh.c
        spots = nlpos or ([(cx + R * 0.16, cy + R * 0.12)] if nl == 1 else [(cx - R * 0.25, cy - R * 0.12), (cx + R * 0.3, cy + R * 0.2)])
        rn = max(1.1, R * (0.24 if nl == 1 else 0.17))
        for x, y in spots:
            s += circ(x, y, rn, fill=O, stroke=None, fill_opacity=0.5)
            if rn > 2: s += circ(x - rn * 0.32, y - rn * 0.34, rn * 0.28, fill=hi, stroke=None, fill_opacity=0.55)
    if gl and R > 5: s += sh.gloss(off=max(1.7, R * 0.2), w=max(1.0, min(1.8, R * 0.13)), op=0.6, hi=hi, dot=False, minlen=4, thr=0.75)
    return s


def nuc(cx, cy, r, ry=None, rot=0, seed=1, k=8, jit=0.05, **kw):
    if max(r, ry or r) <= 9.6: return nuc_small(cx, cy, r, ry, rot, seed=seed, **kw)
    return nucsh(Sh(circ_k(cx, cy, r, ry, k=k, jit=jit, seed=seed, rot=rot)), seed=seed, **kw)


def _lit(rot, d):
    """The offset (towards the light) of an inner shape, in the frame of a part rotated by rot degrees."""
    a = math.radians(-rot); x, y = LT[0] * d, LT[1] * d
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def nuc_small(cx, cy, r, ry=None, rot=0, seed=1, fill=A, sw=1.4, nl=1, chrom=2, hi=F2, gl=True, nlpos=None, depth=None):
    """A small nucleus from plain ellipses (same recipe as nucsh, a fraction of the markup)."""
    ry = ry or r; rm = min(r, ry); d = depth or max(0.7, rm * 0.2); ox, oy = _lit(rot, d); rnd = random.Random(seed * 7 + 3)
    e = lambda rx_, ry_, x=0, y=0, **kw: el("ellipse", cx=x or None, cy=y or None, rx=rx_, ry=ry_, **kw) if abs(rx_ - ry_) > 0.05 else el("circle", cx=x or None, cy=y or None, r=rx_, **kw)
    s = e(r, ry, fill=fill, stroke=O, stroke_width=sw) + e(r - 0.3, ry - 0.3, fill=O, fill_opacity=0.24) + e(r - 0.7 - d, ry - 0.7 - d, ox, oy, fill=fill)
    if chrom and rm > 5:
        a0 = rnd.uniform(0, 360)
        s += grp("".join(dot(*pol(0, 0, rm * 0.52, a0 + 360 * q / chrom + rnd.uniform(-25, 25)), rm * rnd.uniform(0.13, 0.2)) for q in range(chrom)), fill=O, fill_opacity=0.17)
    if nl:
        rn = max(1.0, rm * (0.24 if nl == 1 else 0.17)); lx, ly = _lit(rot, -rm * 0.2)
        spots = [(lx, ly)] if nl == 1 else [_lit(rot, rm * 0.3), _lit(rot, -rm * 0.4)]
        if nlpos:
            a = math.radians(-rot); spots = [((x - cx) * math.cos(a) - (y - cy) * math.sin(a), (x - cx) * math.sin(a) + (y - cy) * math.cos(a)) for x, y in nlpos]
        s += grp("".join(dot(x, y, rn) for x, y in spots), fill=O, fill_opacity=0.5)
    if gl and rm > 4.5:
        hx, hy = _lit(rot, rm * 0.55); hw = max(0.9, min(1.4, rm * 0.16))
        s += g(el("path", d="M%sA%s 0 0 1 %s" % (_nums([-rm * 0.42, -rm * 0.1]), _nums([rm * 0.5, rm * 0.5]), _nums([rm * 0.1, -rm * 0.42])), fill=N, stroke=hi, stroke_width=hw, stroke_opacity=0.6, stroke_linecap="round"),
               "translate(%s %s) rotate(%s)" % (n(hx + rm * 0.16), n(hy + rm * 0.16), n(-rot + math.degrees(math.atan2(LT[1], LT[0])) + 135)))
    return g(s, "translate(%s %s)%s" % (n(cx), n(cy), (" rotate(%s)" % n(rot)) if rot else ""))


def minicell(cx, cy, r, fill=F, sw=1.8, depth=3.0, hi=F2, wash=0.2):
    """A small round cell from plain circles: outline, shadow crescent, wash and gloss."""
    d = depth / 2; ox, oy = LT[0] * d, LT[1] * d; a0 = math.degrees(math.atan2(LT[1], LT[0])); rg = r - sw * 0.5 - 1.9
    s = circ(cx, cy, r, fill=fill, stroke=O, sw=sw) + circ(cx, cy, r - 0.3, fill=O, stroke=None, fill_opacity=0.2)
    s += circ(cx + ox, cy + oy, r - sw * 0.5 - 0.6 - d, fill=fill, stroke=None)
    if wash: s += circ(cx + ox * 2.4, cy + oy * 2.4, r * 0.62, fill=hi, stroke=None, fill_opacity=wash)
    p0 = pol(cx, cy, rg, a0 - 34); p1 = pol(cx, cy, rg, a0 + 30); p2 = pol(cx, cy, rg, a0 + 52)
    s += el("path", d="M%sA%s 0 0 1 %sM%sh.01" % (_nums(p0), _nums([rg, rg]), _nums(p1), _nums(p2)), fill=N, stroke=hi, stroke_width=max(1.1, min(1.8, r * 0.13)), stroke_opacity=0.75, stroke_linecap="round")
    return s


def lobed(lobes, fill=A, seed=1, strand=1.6, order=None, **kw):
    """A segmented nucleus: lobes (x, y, r[, ry, rot]) joined in order by thin chromatin strands."""
    s = ""
    for a, b in zip(lobes[:-1], lobes[1:]):
        mx = (a[0] + b[0]) / 2 + (b[1] - a[1]) * 0.12; my = (a[1] + b[1]) / 2 - (b[0] - a[0]) * 0.12
        dd = "M%s Q%s %s" % (P(a[0], a[1]), P(mx, my), P(b[0], b[1]))
        s += stroke(dd, O, strand + 2.4) + stroke(dd, fill, strand)
    for i, lb in enumerate(lobes):
        x, y, r = lb[:3]; ry = lb[3] if len(lb) > 3 else r * 0.86; rt = lb[4] if len(lb) > 4 else 37 * i
        kw2 = dict(nl=0, chrom=2); kw2.update(kw)
        s += nuc(x, y, r, ry, rot=rt, seed=seed + i, k=7, jit=0.07, fill=fill, **kw2)
    return s


def compound(parts, fill=F, sw=OSW):
    """Several overlapping pieces drawn as one silhouette: returns (outline layer, fill layer).
    A piece is an Sh, or (d, width[, colour]) for a stroked tube (d may hold many sub-paths)."""
    o = ""; f = ""; shapes = [p for p in parts if isinstance(p, Sh)]
    for p in parts:
        if not isinstance(p, Sh):
            d, w = p[0], p[1]; col = p[2] if len(p) > 2 else fill
            o += stroke(d, O, w + 2 * sw); f += stroke(d, col, w)
    if shapes:
        dd = " ".join(p.d for p in shapes)
        o += el("path", d=dd, fill=O, stroke=O, stroke_width=2 * sw, stroke_linejoin="round"); f += el("path", d=dd, fill=fill)
    return o, f


def tree(x, y, ang, length, depth, seed=1, spread=30, curl=5, shrink=0.64, out=None, lvl=0, fork=2, stub=None):
    """A branching process (dendrite, ramified arm): returns path data per branch level, thickest first.
    stub: a list that collects the first half of each trunk."""
    out = out if out is not None else [[] for _ in range(depth)]
    rnd = random.Random(seed); a = math.radians(ang)
    ex = x + length * math.cos(a); ey = y + length * math.sin(a); c = rnd.uniform(-curl, curl)
    mx = (x + ex) / 2 - c * math.sin(a); my = (y + ey) / 2 + c * math.cos(a)
    out[lvl].append("M%sQ%s %s" % (nums([x, y]), nums([mx, my]), nums([ex, ey])))
    if lvl == 0 and stub is not None:              # the first half again, to be drawn thicker: a tapering trunk
        stub.append("M%sQ%s %s" % (nums([x, y]), nums([(x + mx) / 2, (y + my) / 2]), nums([(x + 2 * mx + ex) / 4, (y + 2 * my + ey) / 4])))
    if depth - lvl > 1:
        k = fork if rnd.random() < 0.8 else 1
        for j in range(k):
            sg = (1 if j == 0 else -1) if k == 2 else rnd.choice([-1, 1])
            tree(ex, ey, ang + sg * spread * rnd.uniform(0.6, 1.25), length * shrink * rnd.uniform(0.8, 1.15), depth, rnd.randint(1, 9999), spread, curl * shrink, shrink, out, lvl + 1, fork)
    return ["".join(v) for v in out]


def slab(x, y, w, h, r=3, bow=0.5):
    """Knots of a plain bar (matrix, basement membrane, a cut fibre)."""
    return [(x + r, y), (x + w / 2, y - bow), (x + w - r, y), (x + w, y + r), (x + w + bow * 0.4, y + h / 2), (x + w, y + h - r),
            (x + w - r, y + h), (x + w / 2, y + h + bow), (x + r, y + h), (x, y + h - r), (x - bow * 0.4, y + h / 2), (x, y + r)]


# ------------------------------------------------------------------ inner life
def mito(cx, cy, l=9, w=4.2, ang=0, fill=D, op=0.9):
    h = l / 2; r = w / 2
    zz = "M%s" % P(-h + r, 0) + "".join(" L%s" % P(-h + r + (i + 1) * (l - 2 * r) / 5, (r * 0.45) * (1 if i % 2 else -1)) for i in range(4)) + " L%s" % P(h - r, 0)
    s = el("rect", x=-h, y=-r, width=l, height=w, rx=r, fill=fill, stroke=O, stroke_width=1, stroke_opacity=0.6, fill_opacity=op)
    s += stroke(zz, O, 0.8, stroke_opacity=0.45)
    return g(s, "translate(%s %s) rotate(%s)" % (n(cx), n(cy), n(ang)))


def arcpts(cx, cy, r, a0, a1, ry=None, k=None):
    k = k or max(3, int(abs(a1 - a0) / 25) + 2)
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / (k - 1))), cy + (ry or r) * math.sin(math.radians(a0 + (a1 - a0) * i / (k - 1)))) for i in range(k)]


def er(cx, cy, r, a0, a1, layers=3, gap=2.6, ry=None, op=0.3, w=1.1, color=O):
    """Concentric ER cisternae around a nucleus at (cx, cy)."""
    s = ""
    for i in range(layers):
        sh_ = 6 * i
        s += el("path", d=smooth(arcpts(cx, cy, r + gap * i, a0 + sh_, a1 - sh_, (ry + gap * i) if ry else None), closed=False))
    return grp(s, fill=N, stroke=color, stroke_width=w, stroke_opacity=op, stroke_linecap="round")


def golgi(cx, cy, ang=0, size=9, layers=4, color=O, op=0.35, w=1.2):
    s = ""
    for i in range(layers):
        hw = size * (1 - 0.14 * i) / 2; y = i * 2.3
        s += el("path", d="M%s Q%s %s" % (P(-hw, y + 1.6), P(0, y - 1.6), P(hw, y + 1.6)))
    s += el("path", d="M%s h.1 M%s h.1" % (P(size / 2 + 1.8, 1), P(-size / 2 - 1.5, 4.2)), stroke_width=1.8)
    return grp(s, fill=N, stroke=color, stroke_width=w, stroke_opacity=op, stroke_linecap="round", transform="translate(%s %s) rotate(%s)" % (n(cx), n(cy), n(ang)))


def ves(pts, r=2, seed=1, fill=F2, op=0.6, hi=None):
    """Vesicles: pale bubbles with a faint membrane."""
    rnd = random.Random(seed)
    return grp("".join(dot(p[0], p[1], p[2] if len(p) > 2 else r * rnd.uniform(0.7, 1.25)) for p in pts),
               fill=fill, stroke=O, stroke_width=0.8, fill_opacity=op, stroke_opacity=0.4)


def gran(pts, r=2.5, seed=1, fill=D, vary=0.3, ring=0.5, shine=True, hi=F2, op=1):
    """Granules with size variation, a soft edge and a speck of light."""
    rnd = random.Random(seed); a = ""; b = ""
    for p in pts:
        rr = p[2] if len(p) > 2 else r * rnd.uniform(1 - vary, 1 + vary)
        a += dot(p[0], p[1], rr)
        if shine and rr >= 2.2: b += dot(p[0] - rr * 0.3, p[1] - rr * 0.33, rr * 0.27)
    at = dict(fill=fill)
    if ring: at.update(stroke=O, stroke_width=0.9, stroke_opacity=ring)
    if op < 1: at.update(fill_opacity=op)
    return grp(a, **at) + grp(b, fill=hi, fill_opacity=0.6)


def specks(pts, r=0.9, op=0.22, fill=O):
    return grp("".join(dot(x, y, r) for x, y in pts), fill=fill, fill_opacity=op)


def inside(sh, k, seed=1, mind=6, avoid=(), margin=4, tries=6000):
    """k scattered points inside a shape, at least margin from its edge and outside the avoid circles (x, y, r)."""
    rnd = random.Random(seed); x0, y0 = sh.P.min(0); x1, y1 = sh.P.max(0); pts = []
    for _ in range(tries):
        if len(pts) >= k: break
        x = rnd.uniform(x0, x1); y = rnd.uniform(y0, y1)
        if not _inside(sh.P, x, y): continue
        if np.min(np.hypot(sh.P[:, 0] - x, sh.P[:, 1] - y)) < margin: continue
        if any(math.hypot(x - a, y - b) < c for a, b, c in avoid): continue
        if any(math.hypot(x - a, y - b) < mind for a, b in pts): continue
        pts.append((x, y))
    return pts


def _inside(Pn, x, y):
    x1 = Pn[:, 0]; y1 = Pn[:, 1]; x2 = np.roll(x1, -1); y2 = np.roll(y1, -1)
    c = ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1)
    return bool(np.sum(c) % 2)


# ------------------------------------------------------------------ surface things
class Part:
    """A small repeated part (receptor, antibody ...) drawn pointing up from (0, 0).
    layers: (paint attributes, element markup with a %s where a transform attribute goes)."""
    def __init__(self, *layers): self.layers = list(layers)
    def __add__(self, other): return Part(*(self.layers + other.layers))


def _tr(x, y, ang, s=1.0):
    return ' transform="translate(%s %s) rotate(%s)%s"' % (n(x), n(y), n(ang + 90), (" scale(%s)" % n(s)) if s != 1 else "")


def placed(part, spots):
    """Copies of a Part at spots (x, y, angle of the outward normal[, scale]): one group per paint layer."""
    return "".join(grp("".join(m % _tr(*sp) for sp in spots), **paint) for paint, m in part.layers)


def place(part, x, y, ang, s=1.0):
    if isinstance(part, Part): return placed(part, [(x, y, ang, s)])
    return g(part, "translate(%s %s) rotate(%s)%s" % (n(x), n(y), n(ang + 90), (" scale(%s)" % n(s)) if s != 1 else ""))


def around(sh, k, part, start=0.0, span=1.0, s=1.0, sink=1.5):
    """k copies of a part evenly along (a span of) the contour, stems tucked sink units under the membrane."""
    spots = []
    for i in range(k):
        x, y, a = sh.at(start + span * (i + (0.5 if span < 1 else 0)) / k)
        r = math.radians(a); spots.append((x - sink * math.cos(r), y - sink * math.sin(r), a, s))
    if isinstance(part, Part): return placed(part, spots)
    return "".join(place(part, *sp) for sp in spots)


_LINE = dict(fill=N, stroke_linecap="round", stroke_linejoin="round")


def _rod(x, h, w):
    """A bar with a rounded outer end, from y = 2 up to y = -h."""
    r = w / 2
    return "M%sa%s 0 0 1 %s 0v%sh%sz" % (_nums([x, -h + r]), _nums([r, r]), n(w), n(h + 2 - r), n(-w))


def rod2(h=11, w=2.8, gap=1.0, fill=D):
    """Two parallel chains (TCR-like)."""
    return Part((dict(fill=fill, stroke=O, stroke_width=1.2, stroke_linejoin="round"), '<path d="%s%s"%%s/>' % (_rod(-w - gap / 2, h, w), _rod(gap / 2, h, w))))


def rod_ab(h=11, w=2.8, gap=1.0, c1=D, c2=A):
    """Two parallel chains in two colours."""
    return Part((dict(fill=c1, stroke=O, stroke_width=1.2, stroke_linejoin="round"), '<path d="%s"%%s/>' % _rod(-w - gap / 2, h, w)),
                (dict(fill=c2, stroke=O, stroke_width=1.2, stroke_linejoin="round"), '<path d="%s"%%s/>' % _rod(gap / 2, h, w)))


def ypart(h=8, arm=5.5, w=2.2, fill=D, spread=4.6):
    """A Y (antibody/BCR-like) with an outline."""
    d = "M0 2V%sM0 %sL%sM0 %sL%s" % (n(-h), n(-h + 0.5), _nums([-spread, -h - arm]), n(-h + 0.5), _nums([spread, -h - arm]))
    m = '<path d="%s"%%s/>' % d
    return Part((dict(stroke=O, stroke_width=w + 2.0, **_LINE), m), (dict(stroke=fill, stroke_width=w, **_LINE), m))


def knob(h=7, r=2.6, w=1.8, fill=D):
    """A stalk with a round head."""
    m = '<path d="M0 2V%s"%%s/>' % n(-h)
    return Part((dict(stroke=O, stroke_width=w + 1.8, **_LINE), m), (dict(stroke=fill, stroke_width=w, **_LINE), m),
                (dict(fill=fill, stroke=O, stroke_width=1.1), '<circle cx="0" cy="%s" r="%s"%%s/>' % (n(-h - r * 0.6), n(r))))


def tbar(h=5, half=3.2, w=1.6, fill=D):
    """A stalk with a flat cap (inhibitory receptor)."""
    m = '<path d="M0 2V%sM%sH%s"%%s/>' % (n(-h), _nums([-half, -h - 1]), n(half))
    return Part((dict(stroke=O, stroke_width=w + 1.9, **_LINE), m), (dict(stroke=fill, stroke_width=w, **_LINE), m))


def lolly2(h=7, w=1.6, stem=A, head=D):
    """A stalk carrying two tilted lobes (a CAR: hinge + scFv)."""
    m = '<path d="M0 2V%s"%%s/>' % n(-h)
    lobes = "M0 %sc-2.6-1.2-5.4-5-4.6-7.6s3.6-1.2 4.6 1.6c1-2.8 3.8-4.2 4.6-1.6s-2 6.4-4.6 7.6Z" % n(-h + 1)
    return Part((dict(stroke=O, stroke_width=w + 1.8, **_LINE), m), (dict(stroke=stem, stroke_width=w, **_LINE), m),
                (dict(fill=head, stroke=O, stroke_width=1.1, stroke_linejoin="round"), '<path d="%s"%%s/>' % lobes))


def hairs(sh, start, span, k, length=6, w=1.2, curl=2.5, color=O, op=1, seed=1):
    """Fine curved hairs (cilia, microvilli as lines, glycocalyx) along part of a contour."""
    rnd = random.Random(seed); d = ""
    for i in range(k):
        x, y, a = sh.at(start + span * (i + 0.5) / k); r = math.radians(a); l = length * rnd.uniform(0.85, 1.1)
        ex = x + l * math.cos(r); ey = y + l * math.sin(r); c = curl * (1 if i % 2 else -1) * rnd.uniform(0.6, 1.2)
        mx = (x + ex) / 2 - c * math.sin(r); my = (y + ey) / 2 + c * math.cos(r)
        d += "M%s Q%s %s " % (P(x, y), P(mx, my), P(ex, ey))
    return stroke(d.strip(), color, w, **(dict(stroke_opacity=op) if op < 1 else {}))
