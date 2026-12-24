"""World kit for Topsy Turvy: a dream town that stands on its head. Houses rest on the tips of their roofs, doors and stairs lead nowhere,
clocks have no numbers. Ground is a calm wavy coral chequer, platforms are cream and navy chequers in crooked golden picture frames.
Nothing here is turquoise or mint (that is the usable gear). land_topsy.py and globe_topsy.py borrow the helpers."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math

import bmesh
from mathutils import Vector

import kit
from landkit import *  # noqa: F403

S = kit.Set("topsy_env")

NAVY, NAVY2 = "#322D5C", "#1D1A38"
CREAM, CREAM2 = "#FFF6E4", "#EBCFAE"
VIO, VIO2 = "#A06BFF", "#6A35D8"
LIL, LIL2 = "#D8C0FF", "#A783F0"
YEL, YEL2 = "#FFD23F", "#F0901E"
RED, RED2 = "#F0604E", "#B0344C"
PINK, PINK2 = "#FF9CC2", "#D8509A"

cream_ = dict(tex="skin", c2=CREAM2, ts=2)
navy_ = dict(tex="skin", c2=NAVY2, ts=2)
vio_ = dict(tex="skin", c2=VIO2, ts=2)
gold_ = dict(tex="metal", c2=YEL2, ts=1.4)
tiles_ = dict(tex="scales", c2=VIO2, ts=0.8)
brick_ = dict(tex="brick", c2=RED2, ts=1.6)


# ---------------------------------------------------------------------- flat paint
def sheets(m, polys, z, color, **kw):
    """Many flat polygons as one part, facing up."""
    bm = bmesh.new()
    fs = [bm.faces.new([bm.verts.new((x, y, z)) for x, y in ccw(p)]) for p in polys]
    bmesh.ops.triangulate(bm, faces=[f for f in fs if len(f.verts) > 4])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    return face_up(m)


def bilin(q, u, v, bow=0.0):
    """Point in a crooked four-corner, bow bends the inner lines."""
    a, b, c, d = (Vector(p) for p in q)
    p = a * (1 - u) * (1 - v) + b * u * (1 - v) + c * u * v + d * (1 - u) * v
    k = bow * 16 * u * (1 - u) * v * (1 - v)
    return (p.x + k * math.sin(5.2 * v), p.y - k * math.sin(5.2 * u))


def chequer(m, q, n, z, color=NAVY, bow=0.5, odd=1, gap=0.0, **kw):
    """Crooked chequer inside four corners."""
    out = []
    for i in range(n):
        for j in range(n):
            if (i + j) % 2 == odd:
                c = [bilin(q, (i + a) / n, (j + b) / n, bow) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
                out.append(inset(ccw(c), gap) if gap else c)
    return sheets(m, out, z, color, **{**navy_, **kw})


def whirl(m, x, y, z, radii, n, twist, color=NAVY, start=0, **kw):
    """Round chequer whose rows are wound up like a spiral."""
    out = []
    for k, (a, b) in enumerate(zip(radii, radii[1:])):
        for i in range(n):
            if (i + k) % 2 == 0:
                s = 360 / n
                t0, t1 = start + twist * k, start + twist * (k + 1)
                out.append([polar(a, t0 + s * i, x, y), polar(b, t1 + s * i, x, y), polar(b, t1 + s * (i + 1), x, y), polar(a, t0 + s * (i + 1), x, y)])
    return sheets(m, out, z, color, **{**navy_, **kw})


def curl(r, turns=2.0, n=14, x=0.0, y=0.0, start=0.0, hand=1):
    """Centre line of a spiral."""
    return [polar(r * (0.08 + 0.92 * i / n), start + hand * 360 * turns * i / n, x, y) for i in range(n + 1)]


def spiral(m, r, z, color, w=0.3, x=0.0, y=0.0, turns=2.0, n=14, start=0.0, hand=1, **kw):
    return ribbon(m, curl(r, turns, n, x, y, start, hand), [w * (0.55 + 0.45 * math.sin(math.pi * (i + 1) / (n + 2))) for i in range(n + 1)], z, color, **kw)


def keyhole(k=1.0, n=7):
    """Keyhole outline, round part up."""
    a = [polar(0.5 * k, -55 + 290 * i / n, 0, 0.35 * k) for i in range(n + 1)]
    return a + [(-0.42 * k, -1.0 * k), (0.42 * k, -1.0 * k)]


# ---------------------------------------------------------------------- crooked picture frame
def ornate(q, k=1.0, flat=False):
    """Outline of a picture frame: every side has a crest in the middle and waists beside it."""
    q, out = ccw(q), []
    for i in range(4):
        a, b = Vector(q[i]), Vector(q[(i + 1) % 4])
        d = (b - a).normalized()
        n = Vector((d.y, -d.x))
        for t, o in ((0, 0), (0.2, -0.42), (0.37, -0.36), (0.5, 0.42), (0.63, -0.36), (0.8, -0.42)):
            out.append(tuple(a.lerp(b, t) + n * (0 if flat else o * k)))
    return out


def picture(m, q, z, wide=1.3, deep=1.1, k=1.0, lobe=1.0, col=YEL, kw=None, knob=VIO, lite=False):
    """Golden frame round a deck, flat on top at z, round bosses on the corners."""
    kw = kw or gold_
    o = ornate(q, k)
    i = inset(ccw(q), wide)
    low = [(o, z - deep)] if lite else [(ornate(inset(ccw(q), 0.35), k), z - deep), (o, z - deep * 0.7)]
    hoop(m, low + [(o, z - 0.22), (ornate(inset(ccw(q), 0.2), k * 0.8), z), (ornate(i, 0, True), z), (ornate(i, 0, True), z - deep)], col, **kw)
    for j, p in enumerate(ccw(q)):
        p = Vector(p) * (1 - 0.35 / Vector(p).length)
        loft(m, ([] if lite else [(ngon(6, lobe * 0.8, *p, 22), z - deep * 0.9)]) + [(ngon(6, lobe, *p, 22), z - deep * (0.9 if lite else 0.5)), (ngon(6, lobe, *p, 22), z - 0.1), (ngon(6, lobe * 0.85, *p, 22), z + 0.06)], CREAM, **cream_)
        sheets(m, [ngon(6, lobe * 0.5, *p, 22)], z + 0.1, knob, **vio_)
    return i


# ---------------------------------------------------------------------- pieces of house
def archway(w, h, n=5, flip=False, slim=0.5):
    """Door or window outline standing on 0. flip = round end down."""
    r = w / 2
    s = [(-r, 0), (r, 0)] + [(r * math.cos(math.pi * i / n), h - r * slim * 2 * (1 - math.sin(math.pi * i / n))) for i in range(n + 1)]
    return [(x, h - z) for x, z in s][::-1] if flip else s


def shrink(o, d):
    return inset(ccw(o), d)


def window(m, p, az, w, h, flip=True, frame=CREAM, glass=YEL, lean=0.0, roll=0.0, sill=True, out=0.5, box=None):
    """Window on a wall that looks towards az. p = middle of its lower edge."""
    with moved(m, p, (lean, roll, az - 90)):
        o = archway(w, h, 4, flip)
        m.plate((0, 0, 0), o, out, frame, **cream_)
        i = shrink(o, 0.17 * w)
        front(m, i, out / 2 + 0.03, glass, tex="glow")
        zs = [z for _, z in i]
        front(m, rect(0.09 * w, max(zs) - min(zs), 0, (max(zs) + min(zs)) / 2), out / 2 + 0.06, NAVY)
        front(m, rect(0.62 * w, 0.09 * w, 0, h * 0.5), out / 2 + 0.06, NAVY)
        if sill:
            m.box((0, 0.2, h if flip else 0), (w * 1.24, out + 0.35, 0.3), box or VIO, bevel=0, **vio_)


def door(m, p, az, w, h, col, c2, flip=False, lean=0.0, roll=0.0, th=0.7, frame=CREAM, both=False, panels=True, knob=True):
    """Door in its frame. flip = hangs upside down. both = seen from two sides."""
    with moved(m, p, (lean, roll, az - 90)):
        o = archway(w, h, 4, flip)
        m.plate((0, 0, 0), o, th, frame, **cream_)
        i = [(x, max(0.12, min(h - 0.12, z))) for x, z in shrink(o, 0.13 * w)]
        m.plate((0, 0, 0), i, th + 0.3, col, tex="wood", c2=c2, ts=1.5)
        for s in (1, -1) if both else (1,):
            y = s * (th / 2 + 0.18)
            if panels:
                for zz, hh in ((0.29, 0.26), (0.62, 0.24)):
                    patch(m, [(a, y, b) for a, b in rect(w * 0.46, h * hh, 0, h * ((1 - zz) if flip else zz))], kit.shade(col, 1.35), up=(0, s, 0), tex="wood", c2=col, ts=1.5)
            if knob:
                m.lathe((w * 0.27 * s, y, h * (0.55 if flip else 0.45)), [(0.09 * w, -0.05), (0.09 * w, 0.2), (0, 0.32)], YEL, rot=(-90 * s, 0, 0), sides=5, **gold_)


def sq(w, x=0.0, y=0.0, turn=0.0, d=None):
    return turned(rect(w, d or w), turn, x, y)


def flipped(m, x, y, z0, z1, z2, w0, w1, w2, w3, turn=0.0, shift=(0, 0), wall=CREAM, wkw=None, roof=VIO, rkw=None, lip=NAVY, lkw=None):
    """House on its head: roof from its cut tip at z0 (w0 wide) to the eaves at z1 (w1), walls up to z2 (w2 -> w3), shifted sideways as they rise."""
    sx, sy = shift
    loft(m, [(sq(w0, x, y, turn), z0), (sq(w1, x, y, turn), z1 - 0.5)], roof, **(rkw or tiles_))
    loft(m, [(sq(w1 + 0.25, x, y, turn), z1 - 0.55), (sq(w1 + 0.5, x, y, turn), z1 - 0.15), (sq(w1 + 0.2, x, y, turn), z1)], lip, **(lkw or navy_))
    zm = z1 + (z2 - z1) * 0.5
    loft(m, [(sq(w2, x, y, turn), z1 - 0.1), (sq((w2 + w3) / 2, x + sx, y + sy, turn), zm), (sq(w3, x, y, turn), z2)], wall, **(wkw or cream_))


def brolly(m, r, h, cols, n=8, scal=0.86, thick=0.14):
    """Open umbrella canopy with its tip at the origin, hanging down h at the ribs. Closed gores, colours take turns."""
    for k, (c, c2) in enumerate(cols):
        bm = bmesh.new()
        for g in range(k, n, len(cols)):
            a0, a1 = 360 * g / n, 360 * (g + 1) / n
            am = (a0 + a1) / 2
            v = lambda rr, a, z: bm.verts.new((*polar(rr * r, a), z * h))
            A, B1, B2, Bm = v(0, 0, 0), v(0.55, a0, -0.24), v(0.55, a1, -0.24), v(0.53, am, -0.3)
            E1, E2, M = v(1, a0, -1), v(1, a1, -1), v(scal, am, -0.82)
            C = bm.verts.new((*polar(0.6 * r, am), -0.42 * h - thick))
            for f in ((A, B1, Bm), (A, Bm, B2), (B1, E1, M), (B1, M, Bm), (Bm, M, E2), (Bm, E2, B2), (C, B1, A), (C, E1, B1), (C, M, E1), (C, E2, M), (C, B2, E2), (C, A, B2)):
                bm.faces.new(f)
        m._add(bm, (0, 0, 0), (0, 0, 0), c, smooth=False, tex="cloth", c2=c2, ts=1.5)


def crook(m, z0, z1, r, hook, color=YEL, dx=1):
    """Umbrella stick with a hooked handle at z1 (z1 below z0 = hangs down)."""
    s = 1 if z1 > z0 else -1
    m.tube([(0, 0, z0), (0, 0, z1)], [r, r], NAVY, sides=5, curve=False, **navy_)
    pts = [(0, 0, z1 - s * 0.1)] + [(dx * (hook - hook * math.cos(math.radians(a))), 0, z1 + s * (0.25 + hook * math.sin(math.radians(a)))) for a in (0, 60, 120, 180)]
    pts.append((dx * hook * 2, 0, z1 - s * hook * 0.35))
    m.tube(pts, [r * 1.5] * len(pts), color, sides=5, curve=False, **gold_)


def key(m, L, r, th, col=YEL, kw=None, teeth=2):
    """Giant key in the XZ plane: bow of three rings on top (centre 0, 0, 0), shank down to -L, teeth towards +X."""
    kw = kw or gold_
    for a in (0, 90, 180):
        x, z = polar(r * 0.78, a)
        m.torus((x, 0, z), r * 0.52, r * 0.24, col, rot=(90, 0, 0), sides=7, ring=3, smooth=False, **kw)
    m.box((0, 0, 0), (r * 0.8, th * 1.05, r * 0.8), VIO, rot=(0, 45, 0), bevel=0, **vio_)
    m.tube([(0, 0, -r * 0.35), (0, 0, -L)], [th * 0.52, th * 0.52], col, sides=6, curve=False, smooth=False, **kw)
    m.cyl((0, 0, -r * 0.95), th * 0.85, th * 0.5, col, sides=8, bevel=0, smooth=False, **kw)
    for i in range(teeth):
        l = r * (0.95 if i == 0 else 0.68)
        m.box((l / 2, 0, -L + th * 0.4 + i * r * 0.62), (l, th * 0.6, r * 0.4), col, bevel=0, **kw)


def mound(m, seed, r, h, x=0.0, y=0.0, col="#E8705C", c2="#C04A4A", n=11, sx=1.0, sy=1.0):
    p = pool(seed, n, r, 0.08, x, y, sx, sy)
    return loft(m, [(p, 0), (inset(p, r * 0.05), h * 0.6), (inset(p, r * 0.24), h)], col, tex="skin", c2=c2, ts=2)


# ---------------------------------------------------------------------- ground and walls
@S.model(tris=300, res=1024)
def TopsyTile(m):
    m.piece("Body")
    loft(m, [(rect(32, 32), 0), (rect(32, 32), 2.0)], "#D9604F", tex="skin", c2="#C9504A", ts=5)
    k, A = 2 * math.pi / 16, 1.25

    def warp(x, y):  # same after a quarter turn, still on the border
        return (x - A * math.sin(k * y) * math.cos(math.pi * x / 32), y + A * math.sin(k * x) * math.cos(math.pi * y / 32))

    g = (-16, -12, -4, 4, 12, 16)  # half cells at the border: they grow whole with the neighbour
    out = []
    for i in range(5):
        for j in range(5):
            if (i + j) % 2:
                continue
            P = [(g[i], g[j]), (g[i + 1], g[j]), (g[i + 1], g[j + 1]), (g[i], g[j + 1])]
            p = []
            for a, b in zip(P, P[1:] + P[:1]):
                n = 3 if max(abs(b[0] - a[0]), abs(b[1] - a[1])) > 5 else 1
                p += [warp(a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in range(n)]
            out.append(p)
    sheets(m, out, 2.02, "#BE4B4A", tex="skin", c2="#AC4048", ts=5)
    spiral(m, 2.4, 2.04, "#E8816C", 0.42, *warp(8, 0), turns=2.2, n=17)
    spiral(m, 2.4, 2.04, "#E8816C", 0.42, *warp(-8, 0), turns=2.2, n=17, start=140, hand=-1)
    sheets(m, [turned(keyhole(2.1), 20, *warp(0, 8))], 2.04, "#E8816C", tex="plain")


@S.model(tris=500)
def TopsyWall(m):
    """Row of doors to nowhere, every one crooked in its own way, some on their heads."""
    m.piece("Body")
    loft(m, [(rect(16, 5), 0), (rect(16, 5), 0.8), (rect(16, 4.4), 1.1)], VIO, **vio_)
    for s in (-1, 1):
        for i in range(4):
            patch(m, [(-8 + 4 * i + a, s * 2.53, b) for a, b in rect(2, 0.8, 1 if s > 0 else 3, 0.42)], CREAM, up=(0, s, 0), **cream_)
    loft(m, [(rect(16, 1.3), 0.9), (rect(16, 1.3), 5.2)], NAVY, **navy_)
    rows = ((-6.35, 3.3, 7.2, 4, YEL, YEL2, 0), (-3.05, 3.2, 6.2, -5, PINK, PINK2, 1), (0.1, 3.5, 7.9, 3, VIO, VIO2, 0), (3.3, 3.1, 6.6, -4, RED, RED2, 1), (6.4, 3.0, 7.4, -3, LIL, LIL2, 0))
    for i, (x, w, h, a, c, c2, f) in enumerate(rows):
        door(m, (x, 0.12 if i % 2 else -0.12, 0.9), 90, w, h, c, c2, flip=bool(f), roll=a, th=1.7 + 0.3 * (i % 2), both=True)


# ---------------------------------------------------------------------- pillars
Q12 = [(-5.5, -4.9), (4.9, -5.55), (5.55, 4.8), (-4.8, 5.5)]


@S.model(tris=500)
def TopsyCap(m):
    m.piece("Body")
    loft(m, [(rect(9, 9), 0), (rect(9, 9), 0.5), (rect(8.2, 8.2), 0.7), (inset(ccw(Q12), 0.9), 1.9)], VIO, **vio_)
    i = picture(m, Q12, 3.0)
    loft(m, [(inset(i, -0.15), 1.7), (inset(i, -0.05), 3.0)], CREAM, **cream_)
    chequer(m, i, 5, 3.03)


@S.model(tris=250)
def TopsyColumn(m):
    """One storey of a tower that stands on its head: roof below, walls above."""
    m.piece("Body")
    loft(m, [(rect(9, 9), 0), (rect(9, 9), 0.45)], VIO, **vio_)
    flipped(m, 0, 0, 0.4, 2.7, 7.6, 5.6, 8.3, 7.0, 7.4, shift=(0.35, -0.3), roof="#C79AFF", lip=YEL, lkw=gold_)
    loft(m, [(rect(8.2, 8.2), 7.3), (rect(9, 9), 7.6), (rect(9, 9), 8)], VIO, **vio_)
    for i, a in enumerate((0, 90, 180, 270)):
        w, h = ((2.8, 3.8), (3.3, 4.0), (2.6, 3.6), (3.2, 3.9))[i]
        x, y = polar((3.85, 3.35, 3.35, 3.85)[i], a)
        window(m, (x + (0.35 if i % 2 else 0), y - (0 if i % 2 else 0.3), 3.1), a, w, h, roll=(6, -5, -7, 5)[i], box=(VIO, RED)[i % 2], out=0.6)


@S.model(tris=800)
def TopsyTower(m):
    """Roof turned over: tip down, flat side up, four chimneys right through the eaves."""
    m.piece("Body")
    loft(m, [(rect(9, 9), 0), (rect(9, 9), 0.5)], NAVY, **navy_)
    loft(m, [(rect(8.4, 8.4), 0.4), (rect(12.2, 12.2), 4.6)], "#C79AFF", **tiles_)
    for a in range(4):  # round dormers, upside down
        with moved(m, (*polar(4.75, 90 * a), 1.3), (-24, 0, 90 * a - 90)):
            m.plate((0, 0, 0), archway(3.0, 2.9, 5, True), 1.4, CREAM, **cream_)
            front(m, shrink(archway(3.0, 2.9, 5, True), 0.42), 0.74, YEL, tex="glow")
            front(m, rect(0.28, 2.1, 0, 1.45), 0.78, NAVY)
    o = octo(13.4, 1.4)
    loft(m, [(inset(o, 0.6), 4.3), (o, 4.8), (o, 5.65), (inset(o, 0.3), 6.0)], YEL, **gold_)
    loft(m, [(ngon(16, 5.9), 5.8), (ngon(16, 5.8), 6.02)], CREAM, **cream_)
    whirl(m, 0, 0, 6.05, (0.9, 2.5, 4.1, 5.5), 12, 16)
    sheets(m, [ngon(12, 0.9)], 6.05, VIO, **vio_)
    for i, a in enumerate((45, 135, 225, 315)):
        x, y = polar(8.3, a)
        with moved(m, (x, y, 0), (0, 0, (8, -10, 6, -7)[i])):
            loft(m, [(rect(2.0, 2.0), 1.9), (rect(2.0, 2.0), 7.0)], RED, **brick_)
            loft(m, [(rect(2.5, 2.5), 6.8), (rect(2.5, 2.5), 7.4)], CREAM, **cream_)
            # the pot is on its head too: wide lip above, neck in the stack
            hh = (1.5, 2.1, 1.3, 1.8)[i]
            m.lathe((0, 0, 7.3), [(0.55, 0), (0.7, hh * 0.65), (1.05, hh * 0.75), (1.05, hh), (0.62, hh), (0.5, hh * 0.5)], YEL, sides=6, smooth=False, tex="skin", c2=YEL2)
            m.lathe((0, 0, 1.0), [(0.95, 0), (0.95, 0.35), (0.6, 0.45), (0.7, 1.0)], YEL, sides=6, smooth=False, tex="skin", c2=YEL2)


# ---------------------------------------------------------------------- moving platforms
@S.model(tris=500)
def TopsyBouncer(m):
    """Umbrella on a fat spring."""
    m.piece("Body")
    loft(m, [(ngon(12, 3.9), 0), (ngon(12, 3.9), 0.45), (ngon(12, 3.5), 0.7)], NAVY, **navy_)
    whirl(m, 0, 0, 0.73, (2.0, 3.35), 12, 12, color=CREAM, **cream_)
    for i in range(6):
        stud(m, (*polar(3.88, 60 * i + 15), 0.28), (*polar(1, 60 * i + 15), 0), r=0.32, h=0.2, color=YEL, c2=YEL2)
    m.piece("Extra", joint=(0, 0, 0.7))
    m.torus((0, 0, 0.95), 1.75, 0.3, YEL, rot=(5, 0, 0), sides=10, ring=4, smooth=False, **gold_)
    m.torus((0, 0, 1.5), 1.5, 0.3, YEL, rot=(-5, 0, 0), sides=10, ring=4, smooth=False, **gold_)
    m.cyl((0, 0, 1.6), 0.4, 1.8, NAVY, sides=6, bevel=0, **navy_)
    with moved(m, (0, 0, 2.85)):
        brolly(m, 4.0, 1.05, ((VIO, VIO2), (CREAM, CREAM2)), n=10)
        m.lathe((0, 0, -0.12), [(0.75, 0), (0.6, 0.27), ], YEL, sides=8, smooth=False, **gold_)


@S.model(tris=400)
def TopsyMover(m):
    """Door that left its house and rolls about on castors."""
    m.piece("Body")
    r = [(-6, -3.5), (3.6, -3.9), (5.2, -2.9), (6, -0.9), (6, 1.0), (5.2, 2.9), (3.6, 3.9), (-6, 3.6)]
    loft(m, [(inset(ccw(r), 0.3), 0.75), (ccw(r), 1.05), (ccw(r), 1.8), (inset(ccw(r), 0.18), 2.0)], CREAM, **cream_)
    i = inset(ccw(r), 0.75)
    chunk(m, i, 1.8, 2.03, YEL, ch=0.05, tex="wood", c2=YEL2, ts=1.2)
    for a, b in ((-5.0, -1.55), (1.75, 5.0)):  # panels with chevrons that point both ways
        k = -0.5 if a < 0 else 0.5
        p = [(a, -2.35), (b if b < 4 else 3.4, -2.45), (b, -1.2 if b > 4 else -2.45), (b, 1.2 if b > 4 else 2.45), (b if b < 4 else 3.4, 2.45), (a, 2.4)]
        sheets(m, [inset(ccw([q for n, q in enumerate(p) if q not in p[:n]]), 0.02)], 2.05, CREAM, **cream_)
        for x in (-0.75, 0.55):
            c = (a + b) / 2 + x
            s = 1 if k > 0 else -1
            sheets(m, [[(c + s * 0.7, 0), (c - s * 0.35, 1.5), (c - s * 1.0, 1.5), (c + s * 0.05, 0)], [(c + s * 0.7, 0), (c + s * 0.05, 0), (c - s * 1.0, -1.5), (c - s * 0.35, -1.5)]], 2.08, VIO, **vio_)
    sheets(m, [ngon(10, 1.3, 0.1, 0)], 2.06, VIO, **vio_)
    sheets(m, [[(x + 0.1, -y) for x, y in keyhole(0.85, 6)]], 2.09, NAVY)
    for y in (-2.1, 2.2):  # hinges
        m.box((-6.0, y, 1.5), (0.5, 1.5, 0.75), YEL, bevel=0, **gold_)
    for x in (-4.4, 3.6):
        for s in (-1, 1):
            m.cyl((x, s * 2.9, 0.55), 0.55, 0.6, NAVY, rot=(90, 0, 0), sides=8, bevel=0, smooth=False, **navy_)
            m.cyl((x, s * 3.0, 0.55), 0.24, 0.6, YEL, rot=(90, 0, 0), sides=6, bevel=0, smooth=False, **gold_)


@S.model(tris=350)
def TopsyCrumble(m):
    """Cracked clock without numbers, spring showing through."""
    m.piece("Body")
    edge = ngon(12, 4.05, turn=15)
    loft(m, [(ngon(12, 2.6, turn=15), 0), (ngon(12, 3.7, turn=15), 1.3)], NAVY, tex="metal", c2="#5A4A9A")
    seeds = [(-2.6, 2.0), (0.6, 3.0), (3.0, 1.2), (2.3, -2.2), (-0.8, -3.0), (-3.2, -0.9), (0.2, 0.2)]
    for i, c in enumerate(shards(seeds, edge, 0.17)):
        d = (0.0, -0.06, 0.02, -0.1, 0.0, -0.05, 0.03)[i]
        loft(m, [(inset(c, 0.3), 0.7 - 0.1 * (i % 3)), (c, 1.7 + d), (inset(c, 0.12), 2.0 + d)], (CREAM, "#FFE9C4")[i % 2], tex="stone", c2="#D8B08C", ts=1.4)
    for i in range(12):
        a = 30 * i
        big = i % 3 == 0
        if i in (2, 7):
            continue
        sheets(m, [turned(rect(0.85 if big else 0.5, 0.4 if big else 0.24), a, *polar(3.15, a))], 2.07, VIO if big else NAVY)
    sheets(m, [turned([(-0.7, -0.2), (1.6, -0.3), (2.3, 0), (1.6, 0.3), (-0.7, 0.2)], 118)], 2.09, NAVY)
    sheets(m, [turned([(-0.5, -0.24), (0.9, -0.36), (1.6, 0), (0.9, 0.36), (-0.5, 0.24)], 20)], 2.11, RED)
    sheets(m, [ngon(8, 0.42)], 2.14, YEL, **gold_)
    for a0, a1 in ((18, 88), (150, 225), (255, 310)):  # what is left of the golden rim
        o = [polar(4.1, a0 + (a1 - a0) * t / 2) for t in range(3)] + [polar(3.72, a1 - (a1 - a0) * t / 2) for t in range(3)]
        loft(m, [(o, 0.9), (o, 1.9)], YEL, **gold_)


@S.model(tris=800)
def TopsyCannon(m):
    """Chimney that swings between two giant keys."""
    m.piece("Body")
    b = ccw([(-3.5, -4.0), (3.2, -4.3), (3.5, 3.9), (-3.1, 4.3)])
    loft(m, [(b, 0), (b, 0.5), (inset(b, 0.3), 0.8)], VIO, **vio_)
    chequer(m, inset(b, 0.7), 4, 0.84, CREAM, bow=0.3, **cream_)
    for s in (-1, 1):
        with moved(m, (s * 2.95, 0, 3.8), (0, 0, 90)):
            key(m, 3.4, 1.7, 0.7)
        m.box((s * 2.95, 0, 0.95), (1.0, 2.6, 0.7), NAVY, bevel=0, **navy_)
    m.piece("Head", joint=(0, 0, 3.8))
    with moved(m, (0, 0, 3.8), (-46, 0, 0)):
        m.lathe((0, 0, 0), [(1.5, -2.7), (2.0, -2.5), (2.0, 1.7), (1.7, 1.7), (1.65, 0.6), (0, 0.5)], RED, rot=(0, 0, 22.5), sides=8, smooth=False, **brick_)
        m.lathe((0, 0, 0), [(2.2, -3.1), (2.35, -2.9), (2.3, -2.3)], CREAM, rot=(0, 0, 22.5), sides=8, smooth=False, **cream_)
        m.lathe((0, 0, 0), [(1.95, -3.05), (0.9, -3.6)], NAVY, rot=(0, 0, 22.5), sides=8, smooth=False, **navy_)
        hoop(m, [(ngon(8, 1.8, turn=22.5), 1.2), (ngon(8, 2.45, turn=22.5), 1.25), (ngon(8, 2.45, turn=22.5), 1.9), (ngon(8, 1.8, turn=22.5), 1.95)], CREAM, **cream_)
        hoop(m, [(ngon(12, 1.5), 1.5), (ngon(12, 2.05), 1.7), (ngon(12, 2.0), 2.5), (ngon(12, 2.8), 3.05), (ngon(12, 2.8), 3.65), (ngon(12, 2.55), 3.85), (ngon(12, 1.85), 3.85)], YEL, tex="skin", c2=YEL2)
        m.lathe((0, 0, 0.45), [(1.7, 0), (1.65, 0.3)], VIO, rot=(0, 0, 22.5), sides=8, smooth=False, tex="glow")
        whirl(m, 0, 0, 0.8, (0.5, 1.5), 8, 25, color=CREAM, tex="glow")


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def TopsyPropHouse(m):
    """The tall one: a whole crooked house balancing on its roof ridge."""
    m.piece("Body")
    mound(m, 3, 3.5, 0.7)
    with moved(m, (0.3, 0, 0), (0, 5, 0)):
        ridge = 0.35
        # gable walls (cream) with the roof slabs outside, point down
        body = [(-2.1, 4.7), (0, 1.1), (2.1, 4.7), (2.5, 7.4), (2.1, 10.0), (-1.9, 10.0), (-1.7, 7.4)]
        m.plate((0, 0, 0), body, 4.0, CREAM, **cream_)
        for s in (-1, 1):
            m.plate((0, 0, 0), [(0, ridge), (s * 3.3, 5.7), (s * 2.6, 6.05), (0, 1.55)], 5.0, VIO, tex="scales", c2=VIO2, ts=0.8)
        m.box((0.1, 0, 10.2), (4.7, 4.7, 0.5), NAVY, bevel=0, **navy_)
        chequer(m, [(-2.0, -2.1), (2.2, -2.1), (2.2, 2.1), (-2.0, 2.1)], 4, 10.49, CREAM, bow=0.2, **cream_)
        door(m, (0.95, 2.0, 7.1), 90, 1.8, 2.9, RED, RED2, flip=True, roll=-3)
        window(m, (-0.75, 2.0, 7.6), 90, 1.3, 1.8, roll=5)
        window(m, (0.0, 2.0, 3.2), 90, 1.5, 2.1, roll=-4)
        window(m, (-0.2, -2.0, 7.2), 270, 1.7, 2.3, roll=-4)
        window(m, (2.35, 0, 7.4), 0, 1.6, 2.2, roll=4)
        window(m, (-1.85, 0, 7.4), 180, 1.6, 2.2, roll=4)
        # chimney hangs out of the roof, smoke pot nearly on the ground
        loft(m, [(rect(1.1, 1.1, -2.3, -0.9), 1.7), (rect(1.1, 1.1, -2.3, -0.9), 4.8)], RED, **brick_)
        loft(m, [(rect(1.45, 1.45, -2.3, -0.9), 1.4), (rect(1.45, 1.45, -2.3, -0.9), 1.85)], CREAM, **cream_)
        # what grows on the doorstep, now that it is the top
        m.tube([(-1.1, -0.9, 10.3), (-1.0, -0.9, 11.3)], [0.14, 0.12], NAVY, sides=4, curve=False)
        m.plate((-1.0, -0.9, 11.6), starpoly(0.75, n=6, k=0.6), 0.4, YEL, rot=(-40, 0, 0), **gold_)


@S.model(tris=500)
def TopsyPropUmbrella(m):
    """Umbrella planted on its tip, open to the sky, with a small one beside it."""
    m.piece("Body")
    mound(m, 6, 2.8, 0.6)
    m.lathe((0, 0, 0.3), [(0.3, 0), (0.5, 1.1), (0.25, 2.2)], YEL, sides=6, smooth=False, **gold_)
    with moved(m, (0, 0, 2.2), (0, 172, 0)):
        brolly(m, 4.2, 2.1, ((YEL, YEL2), (NAVY, NAVY2)), n=8)
    with moved(m, (0.35, 0, 2.2), (0, -8, 0)):
        crook(m, 0, 5.2, 0.2, 0.75)
    with moved(m, (-3.1, 2.0, 0), (-14, -16, 0)):
        with moved(m, (0, 0, 3.4)):
            brolly(m, 1.9, 1.0, ((VIO, VIO2), (CREAM, CREAM2)), n=8)
            m.lathe((0, 0, -0.1), [(0.2, 0), (0, 0.7)], YEL, sides=5, smooth=False, **gold_)
        crook(m, 3.3, 0.9, 0.14, 0.45)


@S.model(tris=500)
def TopsyPropStairs(m):
    """Winding stairs up to a door that stands in the air."""
    m.piece("Body")
    loft(m, [(ngon(10, 3.3), 0), (ngon(10, 3.3), 0.4), (ngon(10, 2.9), 0.7)], VIO, **vio_)
    m.lathe((0, 0, 0.5), [(0.62, 0), (0.42, 2.3), (0.55, 4.6), (0.42, 6.2)], YEL, sides=6, smooth=False, **gold_)
    n = 11
    for i in range(n):
        a, z = 200 - 33 * i, 1.1 + 0.52 * i
        w = 19
        p = [polar(0.35, a - w * 1.6), polar(3.0, a - w), polar(3.0, a + w), polar(0.35, a + w * 1.6)]
        loft(m, [(inset(ccw(p), 0.12), z - 0.42), (ccw(p), z)], (CREAM, NAVY)[i % 2], **(cream_, navy_)[i % 2])
        if i < n - 1:
            m.box((*polar(2.8, a), z + 0.5), (0.2, 0.2, 1.1), YEL, rot=(0, 0, a), bevel=0, **gold_)
    m.tube([(*polar(2.8, 200 - 33 * i), 2.15 + 0.52 * i) for i in range(n - 1)], [0.2] * (n - 1), VIO, sides=4, curve=False, **vio_)
    a = 200 - 33 * (n - 1)
    x, y = polar(1.75, a)
    loft(m, [(turned(rect(3.0, 1.9), a - 14, x, y), 6.1), (turned(rect(3.3, 2.2), a - 14, x, y), 6.6)], NAVY, **navy_)
    door(m, (x, y, 6.5), a + 76, 2.3, 3.7, RED, RED2, roll=5, th=0.6, both=True)


@S.model(tris=500)
def TopsyPropClock(m):
    """Alarm clock on its head: it stands on its bells, its feet kick the air, and nobody painted the numbers."""
    m.piece("Body")
    mound(m, 9, 2.9, 0.5, sx=1.15)
    with moved(m, (0, 0, 3.55), (90 - 24, 7, 180)):  # local Z looks to the front and up
        loft(m, [(ngon(12, 2.0), -1.5), (ngon(12, 2.6), -0.9), (ngon(12, 2.6), 0.5)], VIO, **vio_)
        hoop(m, [(ngon(12, 2.25), 0.3), (ngon(12, 2.85), 0.35), (ngon(12, 2.85), 0.85), (ngon(12, 2.5), 1.1), (ngon(12, 2.2), 0.95)], YEL, **gold_)
        loft(m, [(ngon(12, 2.35), 0.4), (ngon(12, 2.3), 0.75)], CREAM, **cream_)
        spiral(m, 1.75, 0.8, LIL, 0.3, turns=2.5, n=20)
        sheets(m, [turned(rect(0.45 if i % 3 == 0 else 0.26, 0.24 if i % 3 == 0 else 0.15), 30 * i, *polar(1.98, 30 * i)) for i in range(12)], 0.8, NAVY)
        sheets(m, [turned([(-0.4, -0.13), (1.1, -0.2), (1.65, 0), (1.1, 0.2), (-0.4, 0.13)], 65)], 0.86, NAVY)
        sheets(m, [turned([(-0.3, -0.16), (0.6, -0.26), (1.15, 0), (0.6, 0.26), (-0.3, 0.16)], 190)], 0.9, RED)
        m.cyl((0, 0, 0.9), 0.24, 0.3, YEL, sides=6, bevel=0, smooth=False, **gold_)
        for s in (-1, 1):
            d = Vector((s * 0.74, -0.68, 0)).normalized()  # bells hang below
            e = tuple(math.degrees(q) for q in d.to_track_quat("Z", "Y").to_euler())
            m.lathe(d * 3.0 + Vector((0, 0, -0.2)), [(1.25, 0), (1.15, 0.45), (0.65, 0.85), (0, 0.95)], YEL, rot=e, sides=7, smooth=False, **gold_)
            d = Vector((s * 0.6, 0.8, 0)).normalized()
            e = tuple(math.degrees(q) for q in d.to_track_quat("Z", "Y").to_euler())
            m.lathe(d * 2.4 + Vector((0, 0, -0.2)), [(0.3, 0), (0.24, 0.8), (0.42, 0.9), (0.36, 1.35)], NAVY, rot=e, sides=6, smooth=False, **navy_)


@S.model(tris=500)
def TopsyPropKey(m):
    """Giant key turned in a keyhole in the ground."""
    m.piece("Body")
    mound(m, 12, 3.6, 0.5, n=9)
    o = [(x, y * 1.12) for x, y in ngon(10, 2.25)]
    loft(m, [(o, 0.3), (o, 0.85), (inset(o, 0.2), 1.05)], VIO, **vio_)
    sheets(m, [ngon(12, 1.45)], 1.08, CREAM, **cream_)
    sheets(m, [turned(keyhole(1.15), 15, 0.05, 0.1)], 1.11, NAVY)
    with moved(m, (0.3, -1.35, 3.55), (32, 8, 8)):
        key(m, 3.0, 1.35, 0.62, teeth=0)
        with moved(m, (0, 0, -1.55)):
            m.cyl((0, 0, 0), 0.62, 0.3, YEL, sides=8, bevel=0, smooth=False, **gold_)
    with moved(m, (1.7, 2.55, 0.72), (90, 0, 102), 0.72):
        key(m, 4.0, 1.2, 0.6, col=CREAM, kw=cream_)


if __name__ == "__main__":
    S.run()
