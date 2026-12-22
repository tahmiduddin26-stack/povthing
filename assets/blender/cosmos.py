"""Cosmic Crater: 11 alien creatures. Floor is grey-violet, so everything is bright, rimmed or glowing."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Matrix, Vector

import kit
from kit import INK, shade

S = kit.Set("cosmos")

ACID, CYAN, MAG, SUN, PEARL = "#9CF01E", "#2FE3FF", "#FF3FA8", "#FFC91F", "#F6F4FF"
MOUTH, STARS = "#3A0F52", "#F4FBFF"


# ---------------------------------------------------------------- shapes the kit does not have
def _frame(look):
    d = Vector(look).normalized()
    u = (Vector((0, 0, 1)) - d * d.z).normalized()
    return d.cross(u), u, d


def ring(m, loc, r_in, r_out, thick, color, rot=(0, 0, 0), sides=18, **kw):
    """Flat planet ring (annulus) around Z."""
    bm = bmesh.new()
    rows = []
    for i in range(sides):
        a = 2 * math.pi * i / sides
        rows.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in ((r_in, -thick / 2), (r_out, -thick / 2), (r_out, thick / 2), (r_in, thick / 2))])
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for j in range(4):
            bm.faces.new((a[j], b[j], b[(j + 1) % 4], a[(j + 1) % 4]))
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def web(m, hub, pts, thick, color, closed=False, **kw):
    """Thin membrane: a fan of triangles from hub through 3D points. Wings, fins, flames."""
    bm = bmesh.new()
    hub, pts = Vector(hub), [Vector(p) for p in pts]
    n = Vector((0, 0, 0))
    for a, b in zip(pts, pts[1:]):
        n += (a - hub).cross(b - hub)
    n = n.normalized() * thick / 2
    top = [bm.verts.new(p + n) for p in [hub] + pts]
    bot = [bm.verts.new(p - n) for p in [hub] + pts]
    k = len(top)
    for i in range(1, k - 1):
        bm.faces.new((top[0], top[i], top[i + 1]))
        bm.faces.new((bot[0], bot[i + 1], bot[i]))
    for i in range(k):
        j = (i + 1) % k
        bm.faces.new((top[i], bot[i], bot[j], top[j]))
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def nub(m, loc, r, color, rot=(0, 0, 0), sides=8, **kw):
    """Cheap ball (48 tris at 8 sides)."""
    r = (r, r, r) if not hasattr(r, "__len__") else r
    bm = bmesh.new()
    bot, top = bm.verts.new((0, 0, -r[2])), bm.verts.new((0, 0, r[2]))
    rows = [
        [bm.verts.new((r[0] * k * math.cos(2 * math.pi * i / sides), r[1] * k * math.sin(2 * math.pi * i / sides), r[2] * z)) for i in range(sides)]
        for k, z in ((0.82, -0.57), (1.0, 0.05), (0.76, 0.65))
    ]
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((bot, rows[0][j], rows[0][i]))
        bm.faces.new((top, rows[2][i], rows[2][j]))
        for a, b in zip(rows, rows[1:]):
            bm.faces.new((a[i], a[j], b[j], b[i]))
    return m._add(bm, loc, rot, color, **kw)


def bulb(m, loc, r, color, rot=(0, 0, 0), sides=6, tex="glow", **kw):
    """Half ball sitting on a surface: lamps, warts, buttons (22 tris)."""
    return m.lathe(loc, [(r, -r * 0.3), (r * 0.8, r * 0.5), (0, r * 0.85)], color, rot=rot, sides=sides, tex=tex, **kw)


def star(m, loc, r, color=SUN):
    """Tiny glowing diamond (8 tris)."""
    return m.lathe(loc, [(0, -r), (r * 0.72, 0), (0, r)], color, sides=4, tex="glow", smooth=False)


def star5(m, loc, r, thick, color, rot=(0, 0, 0), inner=0.48, **kw):
    pts = [(math.sin(math.pi * i / 5) * r * (inner if i % 2 else 1), math.cos(math.pi * i / 5) * r * (inner if i % 2 else 1)) for i in range(10)]
    return m.plate(loc, pts, thick, color, rot=rot, **kw)


def disc(m, loc, look, w, h, depth, color, bow=0.0, n=12, **kw):
    """Shallow oval dome lying on a surface: visors, bellies, craters."""
    loc = Vector(loc)
    R, U, D = _frame(look)

    def P(x, y, z):
        return loc + R * x + U * y + D * (z - bow * (x / w) ** 2)

    bm = bmesh.new()
    rows = [[bm.verts.new(P(w * k * math.cos(2 * math.pi * i / n), h * k * math.sin(2 * math.pi * i / n), z)) for i in range(n)] for k, z in ((0.96, -depth * 1.5), (1, 0), (0.62, depth * 0.8))]
    mid = bm.verts.new(P(0, 0, depth))
    for i in range(n):
        j = (i + 1) % n
        for a, b in zip(rows, rows[1:]):
            bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new((rows[2][i], rows[2][j], mid))
    bm.faces.new(rows[0][::-1])
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def shell(m, loc, profile, a0, a1, thick, color, sides=8, jag=0.0, **kw):
    """Part of a turned glass or metal wall, from angle a0 to a1. jag = broken, zigzag top edge."""
    bm = bmesh.new()
    grid = []
    for i in range(sides + 1):
        a = math.radians(a0 + (a1 - a0) * i / sides)
        col = []
        for k, (r, z) in enumerate(profile):
            zz = z + (jag * (1 if i % 2 else -1) if k == len(profile) - 1 else 0)
            col.append([bm.verts.new((q * math.cos(a), q * math.sin(a), zz)) for q in (r, r - thick)])
        grid.append(col)
    n = len(profile)
    for a, b in zip(grid, grid[1:]):
        for k in range(n - 1):
            bm.faces.new((a[k][0], b[k][0], b[k + 1][0], a[k + 1][0]))
            bm.faces.new((a[k][1], a[k + 1][1], b[k + 1][1], b[k][1]))
        for k in (0, n - 1):
            bm.faces.new((a[k][0], a[k][1], b[k][1], b[k][0]))
    for col in (grid[0], grid[-1]):
        for k in range(n - 1):
            bm.faces.new((col[k][0], col[k + 1][0], col[k + 1][1], col[k][1]))
    return m._add(bm, loc, (0, 0, 0), color, **kw)


def grin(m, loc, look, w, up, down, depth=0.1, bow=0.12, color=MOUTH, top=5, bottom=0, length=0.24, tongue=None, tooth="#FFF7DF", glow=True, segs=6, spread=0.8, fat=1.0):
    """Smile on a surface. loc = middle of the line between the mouth corners. The upper lip sags by up,
    the lower lip by down. Teeth follow the lips: spread = how far out they reach, fat = tooth width."""
    loc = Vector(loc)
    R, U, D = _frame(look)

    def P(x, y, z):
        return loc + R * x + U * y + D * (z - bow * (x / w) ** 2)

    ts = [-1 + 2 * i / segs for i in range(segs + 1)]
    edge = [(w * t, -up * (1 - t * t)) for t in ts] + [(w * t, -down * (1 - t * t)) for t in ts[-2:0:-1]]
    cy = -(up + down) / 2
    bm = bmesh.new()
    rows = [[bm.verts.new(P(x * k, cy + (y - cy) * k, z)) for x, y in edge] for k, z in ((0.97, -depth * 1.1), (1, 0), (0.7, depth * 0.85))]
    mid = bm.verts.new(P(0, cy, depth))
    n = len(edge)
    for i in range(n):
        j = (i + 1) % n
        for a, b in zip(rows, rows[1:]):
            bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new((rows[2][i], rows[2][j], mid))
    bm.faces.new(rows[0][::-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, tex="glow" if glow else "plain")
    for count, sag, sign in ((top, up, -1), (bottom, down, 1)):
        for i in range(count):
            t = 0 if count == 1 else (i / (count - 1) * 2 - 1) * (spread if sign < 0 else 0.6)
            x, y = w * t, -sag * (1 - t * t) - sign * 0.03
            r = w * 0.8 / count * fat
            h = length * (1 - 0.3 * abs(t)) * (1 if sign < 0 else 0.8)
            z = depth * 0.8
            bm = bmesh.new()
            base = [bm.verts.new(P(x + a * r, y, z + b * r * 0.7)) for a, b in ((-1, 0), (0, 1), (1, 0), (0, -1))]
            tip = bm.verts.new(P(x, y + sign * h, z + 0.04))
            bm.faces.new(base)
            for a in range(4):
                bm.faces.new((base[a], base[(a + 1) % 4], tip))
            m._add(bm, (0, 0, 0), (0, 0, 0), tooth, tex="bone", smooth=False)
    if tongue:
        p = P(0, -down * 0.78, depth * 0.7)
        nub(m, p, (w * 0.42, depth * 1.0, down * 0.2), tongue, sides=8)
    return m


def crack(m, c, r, path, color, lift=0.03, **kw):
    """Flat zigzag lying on an ellipsoid (centre c, radii r). path = (turn from +Y towards -X, height angle, half width)."""
    path = [q for a, b in zip(path, path[1:]) for q in (a, tuple((u + v) / 2 for u, v in zip(a, b)))] + [path[-1]]
    pts, nrm = [], []
    for az, el, _ in path:
        az, el = math.radians(az), math.radians(el)
        d = (-math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))
        pts.append(Vector([c[i] + r[i] * d[i] for i in range(3)]))
        nrm.append(Vector([d[i] / r[i] for i in range(3)]).normalized())
    bm = bmesh.new()
    rows = []
    for i, (p, n) in enumerate(zip(pts, nrm)):
        side = n.cross(pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized() * path[i][2]
        rows.append([bm.verts.new(p + side * q + n * out) for q, out in ((-1, lift), (1, lift), (1, -0.12), (-1, -0.12))])
    for a, b in zip(rows, rows[1:]):
        for j in range(4):
            bm.faces.new((a[j], b[j], b[(j + 1) % 4], a[(j + 1) % 4]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)


def _move(parts, mat):
    for q in parts:
        q["ob"].data.transform(mat)
        if q["eye"]:
            q["eye"]["c"] = mat @ q["eye"]["c"]


def _about(pivot, k):
    p = Vector(pivot)
    return Matrix.Translation(p) @ Matrix.Scale(k, 4) @ Matrix.Translation(-p)


def swell(m, names, pivot, k):
    """Scale finished pieces about a point."""
    mat = _about(pivot, k)
    for n in names:
        m.pieces[n]["joint"] = mat @ m.pieces[n]["joint"]
        _move(m.pieces[n]["parts"], mat)


def lift(m, dz):
    """Raise the whole model (flyers)."""
    mat = Matrix.Translation((0, 0, dz))
    for piece in m.pieces.values():
        piece["joint"] = mat @ piece["joint"]
        _move(piece["parts"], mat)


# ---------------------------------------------------------------- regulars
@S.model(tris=1100)
def Blorbit(m):
    c, d = "#FF3FA8", "#9A22D8"
    m.piece("Body", joint=(0, 0, 0))
    m.ball((0, 0, 1.6), (1.32, 1.2, 1.4), c, tex="goo", c2=d, soft="b")
    m.ball((0, 0, 0.36), (1.62, 1.5, 0.42), c, tex="goo", c2=d, soft="b")
    for s in (-1, 1):
        m.tube([(s * 0.45, -0.3, 2.6), (s * 0.7, -0.45, 3.2), (s * 1.15, -0.4, 3.5)], [0.26, 0.17, 0.13], c, tex="goo", c2=d, soft="b")
        nub(m, (s * 1.2, -0.4, 3.55), 0.25, ACID, tex="glow")
    m.eye((0, 0.72, 2.42), 0.64, iris="#22C8D8", lid=d, lid_open=0.8, size=0.6)
    grin(m, (0, 1.17, 1.68), (0, 1, 0.42), 0.66, 0.06, 0.56, top=4, length=0.24, tongue="#FF9AD0", bow=0.2)
    m.piece("Extra", joint=(0, 0, 0.95))
    ring(m, (0, 0, 0.95), 1.1, 1.72, 0.14, SUN, rot=(-14, 9, 0), sides=18, tex="shell", c2="#FF9416", ts=1.6)
    ring(m, (0, 0, 0.95), 1.72, 2.12, 0.22, "#FF8A1F", rot=(-14, 9, 0), sides=18, tex="shell", c2="#E8402F", ts=1.6)
    nub(m, (-1.35, 1.35, 0.92), 0.36, CYAN, tex="spots", c2="#1B7FE0", ts=1.5)


@S.model(tris=1100)
def Saucerling(m):
    h, hd = "#47D6F7", "#2467D8"
    m.piece("Body", joint=(0, 0, 2.0))
    m.lathe((0, 0, 1.7), [(0.55, -0.3), (0.8, -0.1), (1.8, 0.28), (1.8, 0.4)], "#3B52C9", sides=14, tex="metal", c2="#22307F")
    m.lathe((0, 0, 1.7), [(1.92, 0.24), (1.96, 0.42), (1.75, 0.56), (1.0, 0.86), (0.7, 0.88)], h, sides=14, tex="shell", c2=hd, ts=1.25)
    m.lathe((0, 0, 1.18), [(0.2, 0), (0.6, 0.12), (0.62, 0.3)], ACID, sides=10, tex="glow")
    for i in range(8):
        a = 2 * math.pi * (i + 0.5) / 8
        bulb(m, (math.cos(a) * 1.45, math.sin(a) * 1.45, 2.38), 0.19, SUN if i % 2 else MAG)
    g, gd = "#92E82A", "#1FA66A"
    first = len(m.pieces["Body"]["parts"])
    m.ball((0, 0.1, 3.38), (0.98, 0.8, 0.74), g, tex="skin", c2=gd, soft="a")
    m.ball((0, 0.22, 2.8), (0.64, 0.56, 0.5), g, tex="skin", c2=gd, soft="a")
    for s in (-1, 1):
        m.eye((s * 0.42, 0.56, 3.55), 0.36, look=(s * 0.12, 1, 0.75), iris="#6A1FC4", size=0.72)
        nub(m, (s * 0.72, 0.8, 2.6), (0.2, 0.28, 0.16), g, tex="skin", c2=gd, sides=6)
    grin(m, (0, 0.86, 3.12), (0, 1, 0.3), 0.42, 0.04, 0.34, depth=0.07, top=3, length=0.18, bow=0.12, segs=4)
    m.lathe((0, -0.45, 3.3), [(0, 0.6), (0.8, 0.36), (1.05, 0), (1.18, 0), (0.86, 0.7), (0, 1.0)], "#BDF5FF", rot=(118, 0, 0), sides=12, tex="crystal", c2="#58B8F0", smooth=True)
    _move(m.pieces["Body"]["parts"][first:], _about((0, 0.1, 2.5), 1.17))
    for s in (-1, 1):
        m.piece("Wing" + ("L" if s < 0 else "R"), joint=(s * 1.5, 0, 2.05))
        web(m, (s * 1.5, 0, 2.05), [(s * 1.4, 0.75, 2.0), (s * 2.3, 0.45, 2.1), (s * 3.1, -0.55, 2.35), (s * 3.0, -1.0, 2.42), (s * 2.3, -0.65, 2.25), (s * 1.3, -0.8, 2.05)], 0.16, "#FFC91F", tex="metal", c2="#FF7A1F")
        nub(m, (s * 3.0, -0.75, 2.4), 0.26, MAG, tex="glow", sides=6)
    lift(m, 0.35)


@S.model(tris=1100)
def Astrobug(m):
    o, od = "#FF7A1F", "#D3264E"
    m.piece("Body", joint=(0, 0, 0.9))
    m.ball((0, -0.5, 1.2), (1.2, 1.35, 0.95), o, tex="spots", c2="#B5174F", ts=0.95, soft="b")
    m.ball((0, -0.5, 1.24), (0.2, 1.42, 0.99), PEARL, tex="plain", soft="s")
    m.ball((0, -0.4, 0.75), (0.95, 1.2, 0.42), "#3247C4", tex="plain", soft="b")
    m.ball((0, 0.9, 1.65), (0.98, 0.88, 0.92), PEARL, tex="plain", c2="#A8B8F0", soft="h")
    m.torus((0, 0.42, 1.3), 0.8, 0.17, "#2F6BFF", rot=(-62, 0, 0), sides=12, ring=5)
    disc(m, (0, 1.58, 2.18), (0, 1, 0.8), 0.82, 0.52, 0.12, "#2C2A86", bow=0.24, tex="glow")
    for s in (-1, 1):
        m.eye((s * 0.36, 1.42, 2.14), 0.36, look=(0, 1, 0.8), iris="#1FB4FF", lid="#4A6BFF", lid_open=0.7, angry=True)
        m.tube([(s * 0.3, 1.65, 1.3), (s * 0.62, 2.05, 1.2), (s * 0.18, 2.4, 1.35)], [0.17, 0.15, 0.03], SUN, sides=5, tex="bone", c2="#FF8A1F")
        m.tube([(s * 0.3, 0.7, 2.4), (s * 0.5, 0.55, 2.95), (s * 0.85, 0.75, 3.15)], [0.09, 0.08, 0.07], "#2F6BFF", sides=4, curve=False)
        nub(m, (s * 0.88, 0.78, 3.2), 0.18, ACID, tex="glow", sides=6)
    glass = ((0, 0.9, 1.65), (0.98, 0.88, 0.92))
    for path in ([(56, 42, 0.08), (80, 55, 0.07), (87, 33, 0.065), (111, 43, 0.05), (117, 22, 0.008)], [(81, 53, 0.05), (100, 70, 0.008)], [(87, 35, 0.05), (79, 10, 0.008)]):
        crack(m, *glass, path, "#2C2A86")  # on the side, so it never breaks the helmet's outline

    def leg(s, x, y, x2, y2, x3, y3):
        m.tube([(s * x, y, 0.9), (s * x2, y2, 1.25), (s * x3, y3, 0.3)], [0.2, 0.18, 0.15], o, sides=5, curve=False, tex="stripes", c2="#FFC91F", ts=1.6)
        m.lathe((s * x3, y3, 0), [(0.27, 0), (0.27, 0.16), (0.17, 0.42)], PEARL, sides=6)

    for s in (-1, 1):
        n = "L" if s < 0 else "R"
        m.piece("Leg" + n, joint=(s * 0.8, 0.3, 0.9))
        leg(s, 0.7, 0.3, 1.5, 0.75, 1.75, 1.05)
        m.piece("LegB" + n, joint=(s * 0.9, -0.7, 0.9))
        leg(s, 0.9, -0.45, 1.75, -0.4, 2.1, -0.35)
        leg(s, 0.75, -1.1, 1.45, -1.55, 1.7, -1.85)


@S.model(tris=1100)
def Meteormite(m):
    r, hot = "#3F7FD6", "#FFA414"
    m.piece("Body", joint=(0, 0, 0.9))
    m.ball((0, 0, 1.75), (1.2, 1.1, 1.12), r, tex="lava", c2=hot, soft="b")
    for p, k in (((-0.75, 0.3, 2.35), 0.5), ((0.85, 0.2, 1.35), 0.55), ((-0.8, 0.1, 1.2), 0.5), ((0.6, -0.1, 2.5), 0.5), ((0, 0.75, 1.2), 0.55)):
        m.ball(p, k, r, tex="lava", c2=hot, soft="b")
    for s in (-1, 1):
        m.eye((s * 0.46, 0.86, 2.3), 0.46, look=(-s * 0.45, 1, 0.75), iris="#FFD52E", size=0.42)  # dizzy from the crash
    grin(m, (0, 1.26, 1.62), (0, 1, 0.4), 0.72, 0.0, 0.52, top=0, bottom=4, length=0.4, color="#7A1030", bow=0.34)
    nub(m, (-0.36, 1.5, 1.2), (0.25, 0.4, 0.12), "#FFB01F", rot=(-50, 0, 14))
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.5, 0, 0.95))
        m.ball((s * 0.52, 0, 0.75), (0.36, 0.36, 0.45), r, tex="lava", c2=hot, soft="l")
        m.ball((s * 0.58, 0.16, 0.28), (0.46, 0.6, 0.32), "#2F5FB8", tex="lava", c2=hot, soft="l")
    f, y = "#FF6F14", "#FFD52E"
    m.piece("Tail", joint=(0, -0.5, 2.0))
    m.ball((0, -0.42, 1.98), (1.22, 1.02, 1.1), f, tex="fur", c2="#E8331F", soft="f")
    m.tube([(0, -0.6, 2.4), (0.1, -1.4, 3.2), (-0.1, -1.95, 3.7), (0.1, -2.35, 4.35)], [0.8, 0.62, 0.36, 0.03], f, tex="fur", c2="#E8331F", soft="f")
    for s in (-1, 1):
        m.tube([(s * 0.65, -0.5, 2.4), (s * 1.0, -1.1, 3.15), (s * 0.95, -1.7, 3.9)], [0.55, 0.36, 0.03], f, tex="fur", c2="#E8331F", soft="f")
        m.tube([(s * 0.7, -0.7, 1.6), (s * 1.15, -1.4, 1.9), (s * 1.2, -2.15, 2.5)], [0.5, 0.36, 0.03], f, tex="fur", c2="#E8331F", soft="f")
        m.tube([(s * 0.35, -0.5, 2.25), (s * 0.52, -1.05, 3.3), (s * 0.42, -1.85, 4.0)], [0.2, 0.3, 0.0], y, sides=6, curve=False, tex="glow")
    m.tube([(0, -0.35, 2.4), (0, -1.0, 3.55), (0.1, -2.1, 4.3)], [0.2, 0.38, 0.0], y, sides=6, curve=False, tex="glow")


@S.model(tris=1100)
def Voidling(m):
    v, rim, k = "#4030CC", "#37CFFF", dict(tex="spots", c2=STARS, ts=3.3)
    m.piece("Body", joint=(0, 0, 0.6))
    m.ball((0, 0, 2.35), (1.3, 1.05, 1.0), v, soft="b", **k)
    m.ball((0, -0.05, 1.35), (0.9, 0.8, 1.0), v, soft="b", **k)
    for a in (20, 90, 160, 230, 310):
        x, y = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.tube([(x * 0.45, y * 0.4, 0.95), (x * 0.95, y * 0.85, 0.4), (x * 1.5, y * 1.35, 0.1)], [0.5, 0.36, 0.05], rim, tex="goo", c2="#7A5CFF", soft="b")
    for s in (-1, 1):
        m.tube([(s * 0.72, -0.1, 2.9), (s * 0.95, -0.15, 3.5), (s * 1.12, -0.15, 4.0)], [0.46, 0.3, 0.04], v, soft="b", **k)
        web(m, (s * 0.82, 0.24, 3.08), [(s * 0.6, 0.24, 3.22), (s * 1.08, 0.04, 3.86), (s * 1.12, 0.14, 3.15)], 0.1, MAG, tex="glow")
        m.eye((s * 0.5, 0.74, 2.62), 0.4, white="#FFE94A", iris="#86FF00", slit=True, size=0.9, lid="#6A55FF", lid_open=0.72, angry=True)
    grin(m, (0, 1.02, 2.32), (0, 1, 0.45), 0.85, 0.22, 0.6, top=6, bottom=0, length=0.2, color="#8CFFF2", tooth="#2A1C96", bow=0.38, segs=8)
    for p in ((0.1, 0.3, 3.35), (-0.35, -0.55, 3.2), (0.5, -0.5, 3.15)):
        star(m, p, 0.17, SUN)
    for s in (-1, 1):
        m.piece("Arm" + ("L" if s < 0 else "R"), joint=(s * 0.75, 0.1, 1.6))
        m.tube([(s * 0.7, 0.1, 1.6), (s * 1.3, 0.5, 1.4), (s * 1.4, 1.0, 1.55)], [0.3, 0.27, 0.3], v, soft="a", **k)
        m.ball((s * 1.4, 1.12, 1.58), (0.36, 0.34, 0.32), rim, tex="goo", c2="#7A5CFF", soft="a")
    m.piece("Tail", joint=(0, -0.6, 1.2))
    m.tube([(0, -0.5, 1.2), (0.7, -1.4, 0.9), (1.6, -1.6, 1.5), (1.7, -1.3, 2.4)], [0.32, 0.3, 0.24, 0.2], v, soft="t", **k)
    star5(m, (1.70, -1.35, 2.50), 0.5, 0.2, SUN, rot=(48, 0, -12), tex="glow")


@S.model(tris=1100)
def Squidoid(m):
    g, gd = "#8FE52B", "#17A878"
    m.piece("Body", joint=(0, 0, 1.4))
    m.ball((0, -0.4, 2.95), (1.25, 1.1, 1.05), g, tex="spots", c2=MAG, ts=1.2, soft="b")
    m.tube([(0, -0.6, 3.3), (0, -1.1, 4.0), (0, -1.5, 4.6)], [0.95, 0.6, 0.06], g, tex="spots", c2=MAG, ts=1.2, soft="b")
    m.ball((0, 0.1, 1.95), (0.85, 0.8, 0.75), g, tex="skin", c2=gd, soft="b")
    for s in (-1, 1):
        web(m, (s * 0.35, -1.0, 3.75), [(s * 0.7, -0.6, 3.45), (s * 1.75, -0.95, 3.7), (s * 1.3, -1.35, 4.15), (s * 0.05, -1.45, 4.45)], 0.18, MAG, tex="leaf", c2="#9A22D8")
    m.eye((0.46, 0.6, 2.72), 0.6, look=(0.1, 1, 0.75), iris="#FFD52E", size=0.66)  # one eye for the deep, one for the light
    m.eye((-0.64, 0.56, 2.92), 0.3, look=(-0.1, 1, 0.75), iris="#FFD52E", size=0.66)
    grin(m, (-0.2, 0.93, 2.14), (-0.15, 1, 0.4), 0.34, 0.03, 0.34, top=2, length=0.16, bow=0.08, spread=0.45, segs=4)
    for s in (-1, 1):
        n = "L" if s < 0 else "R"
        m.piece("Leg" + n, joint=(s * 0.4, 0, 1.5))
        m.ball((s * 0.35, -0.05, 1.5), (0.5, 0.75, 0.5), g, tex="skin", c2=gd, soft="l")
        for y0, x1, y1, x2, y2 in ((0.35, 0.85, 0.95, 1.12, 1.4), (-0.05, 1.25, -0.05, 1.75, 0.03), (-0.3, 0.85, -0.95, 1.15, -1.4)):
            k = math.hypot(x2 - x1, y2 - y1)
            dx, dy = (x2 - x1) / k, (y2 - y1) / k  # the tip curls up and outwards to a point
            m.tube([(s * 0.35, y0, 1.6), (s * x1, y1, 0.85), (s * x2, y2, 0.23), (s * (x2 + dx * 0.42), y2 + dy * 0.42, 0.24), (s * (x2 + dx * 0.72), y2 + dy * 0.72, 0.62)], [0.36, 0.3, 0.23, 0.17, 0.0], g, tex="skin", c2=gd, soft="l")
        m.piece("Arm" + n, joint=(s * 0.6, 0.2, 1.9))
        m.tube([(s * 0.35, 0.1, 1.95), (s * 1.35, 0.5, 1.5), (s * 1.9, 0.8, 2.0), (s * 1.95, 0.95, 2.6)], [0.25, 0.2, 0.17, 0.17], gd, tex="skin", c2="#0E6E7A", soft="a")
        m.ball((s * 1.95, 1.0, 2.8), (0.32, 0.22, 0.42), MAG, tex="skin", c2="#9A22D8", soft="a")


@S.model(tris=1100)
def Moonmunch(m):
    c, d, cap = "#FFE36E", "#F0A934", "#3D5BF0"
    C, R, tilt, lean = Vector((0, -0.35, 2.7)), 2.02, 10, math.radians(28)

    def P(phi, out):
        """Point in the moon's plane: phi 0 = bottom, +-150 = the horn tips. out = distance from the moon's middle."""
        a = math.radians(270 + phi + tilt)
        x, z = out * math.cos(a), out * math.sin(a)
        return C + Vector((x, -z * math.sin(lean), z * math.cos(lean)))

    def rad(phi):
        return max(0.04, 0.96 * math.cos(math.radians(phi / 154 * 90)) ** 0.75)

    phis = [-152, -132, -108, -80, -52, -24, 0, 24, 52, 80, 108, 128]  # this horn ends inside the nightcap
    m.piece("Body", joint=(0, 0, 0.9))
    m.tube([P(p, R - rad(p)) for p in phis], [rad(p) for p in phis], c, sides=10, curve=False, tex="spots", c2=d, ts=0.85, soft="b")
    for s in (-1, 1):
        m.eye((s * 0.42, 0.8, 2.3), 0.4, look=(0, 1, 0.9), iris="#2F7BFF", lid=d, lid_open=0.95, angry=True)  # lids stay clear of the pupils from above
    grin(m, (0.0, 1.14, 1.87), (0, 1, 0.35), 0.84, 0.1, 0.62, depth=0.15, top=2, length=0.42, bow=0.3, segs=8, spread=0.5, fat=0.45)
    nub(m, (0, 1.42, 1.18), (0.27, 0.4, 0.12), "#FF6B9D", rot=(-52, 0, 0))
    look = Vector((0, 1, 0.5)).normalized()
    for phi, k in ((-80, 0.26), (68, 0.25), (-112, 0.16)):
        p = P(phi, R - rad(phi)) + look * rad(phi) * 1.0
        m.torus(p, k, 0.08, c, rot=(-63, 0, 0), sides=8, ring=4)
        disc(m, p, look, k, k, 0.05, d, n=8, tex="skin")
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.45, 0, 1.1))
        m.ball((s * 0.45, 0.05, 0.85), (0.3, 0.3, 0.5), c, tex="skin", c2=d, soft="l")
        m.ball((s * 0.52, 0.22, 0.3), (0.42, 0.62, 0.34), cap, tex="skin", c2="#6A2BD8", soft="l")
    m.piece("Extra", joint=tuple(P(118, 1.6)))
    tip = P(150, 1.95)
    m.tube([P(116, 1.58), P(134, 1.76), tip + Vector((0.22, 0, 0.16)), tip + Vector((1.05, 0.12, 0.0)), tip + Vector((1.45, 0.25, -0.8))], [0.48, 0.45, 0.36, 0.22, 0.11], cap, tex="spots", c2="#9FE8FF", ts=1.7, soft="c")
    m.tube([P(111, 1.52), P(120, 1.6)], [0.54, 0.5], PEARL, sides=8, tex="fur", c2="#C3CCF5")
    nub(m, tip + Vector((1.48, 0.27, -1.0)), 0.27, PEARL, tex="fur", c2="#C3CCF5")


@S.model(tris=1100)
def Crystalisk(m):
    c, d, v, vd = "#22DDC0", "#1C6FE0", "#D44DFF", "#5E22D8"
    k = dict(tex="crystal", c2=d, smooth=False)
    m.piece("Body", joint=(0, 0, 1.0))
    m.ball((0, 0.3, 1.2), (0.88, 0.95, 0.68), c, detail=1, **k)
    m.ball((0, -0.85, 1.1), (0.78, 0.95, 0.62), c, detail=1, **k)
    m.ball((0, 1.5, 1.7), (0.95, 0.88, 0.62), c, detail=1, rot=(12, 0, 0), **k)
    m.tube([(0, -1.4, 1.05), (0.35, -2.2, 0.75), (1.1, -2.75, 0.6), (1.9, -2.55, 0.85)], [0.56, 0.42, 0.3, 0.2], c, sides=6, curve=False, **k)
    for s in (-1, 1):
        m.eye((s * 0.5, 1.42, 2.28), 0.42, look=(s * 0.12, 1, 0.8), iris="#FFD52E", slit=True, size=0.75, lid=d, lid_open=0.75, angry=True)
    grin(m, (0, 2.22, 1.82), (0, 1, 0.55), 0.74, 0.02, 0.44, top=6, length=0.2, tongue="#FF8FC8", bow=0.34)
    for p, r, h, rot in (
        ((0, 0.7, 1.75), 0.24, 0.95, (22, 0, 0)), ((0, 0.1, 1.65), 0.32, 1.55, (18, 4, 0)), ((0, -0.6, 1.5), 0.36, 1.85, (26, -5, 0)), ((0.05, -1.35, 1.3), 0.28, 1.35, (38, 6, 0)),
        ((-0.5, -0.1, 1.5), 0.2, 0.95, (16, -34, 0)), ((0.5, -0.1, 1.5), 0.2, 0.95, (16, 34, 0)), ((-0.48, -0.95, 1.35), 0.2, 0.9, (28, -36, 0)), ((0.48, -0.95, 1.35), 0.2, 0.9, (28, 36, 0)),
        ((1.75, -2.6, 0.75), 0.26, 1.1, (-10, 62, 0)),
    ):
        m.crystal(p, r, h, v, rot=rot, sides=5, c2=vd)
    for s in (-1, 1):
        for n, y, y2, x in (("Leg", 0.6, 1.0, 0.65), ("LegB", -0.95, -1.15, 0.55)):
            m.piece(n + ("L" if s < 0 else "R"), joint=(s * (x - 0.1), y, 1.1))
            m.tube([(s * (x - 0.25), y, 1.1), (s * (x + 0.75), y2 - 0.1, 1.05), (s * (x + 0.9), y2, 0.2)], [0.34, 0.27, 0.22], c, sides=5, curve=False, **k)
            nub(m, (s * (x + 0.93), y2 + 0.14, 0.17), (0.32, 0.42, 0.2), d, sides=6, tex="crystal", c2=vd, smooth=False)
            for t in (-1, 0, 1):
                m.cone((s * (x + 0.93) + t * 0.2, y2 + 0.55, 0.14), 0.1, 0.34, v, rot=(-95, 0, -t * 20), sides=4, tex="crystal", c2=vd, smooth=False)


# ---------------------------------------------------------------- elites
@S.model(tris=2000)
def Gravitron(m):
    w, wd, v, vd, gold = "#FFECC2", "#E79B2E", "#5A35D6", "#2B1C96", "#FFB81F"
    st = dict(tex="lava", c2="#FFAE1A", ts=0.8)
    dark = dict(tex="spots", c2="#8FE9FF", ts=2.6)
    hub, n = Vector((0, 0, 4.35)), Vector((0, math.cos(math.radians(30)), math.sin(math.radians(30))))
    m.piece("Body", joint=(0, 0, 2.4))
    m.torus(hub, 1.75, 0.55, w, rot=(-60, 0, 0), sides=14, ring=6, smooth=False, **st)
    disc(m, hub - n * 0.1, n, 1.5, 1.5, 0.08, vd, n=12, **dark)
    m.box((0, -0.1, 2.25), (2.1, 1.5, 0.95), v, bevel=0.2, **dark)
    for a in (0, 60, 120, 180, 240, 300):
        r = math.radians(a + 90)
        p = hub + Vector((math.cos(r) * 1.75, -math.sin(r) * 1.75 * n.z, math.sin(r) * 1.75 * n.y)) + n * 0.5
        if a:
            m.lathe(p, [(0.24, -0.1), (0.2, 0.12), (0, 0.18)], "#37E6FF", rot=(-60, 0, 0), sides=6, tex="glow")
    m.piece("Extra", joint=tuple(hub + n * 0.55))
    m.ball(hub + n * 0.55, 0.86, "#FF7A1F", detail=2, tex="stripes", c2="#FFD45E", ts=2.2, rot=(0, 20, 0))
    ring(m, hub + n * 0.55, 0.95, 1.38, 0.1, ACID, rot=(-28, 18, 0), sides=16, tex="glow")
    m.piece("Head", joint=(0, -0.9, 6.0))
    m.box((0, -1.0, 6.95), (2.1, 1.5, 1.45), w, rot=(10, 0, 0), bevel=0.28, taper=0.86, **st)
    m.box((0, -0.25, 6.3), (1.8, 0.8, 0.5), "#8A62F0", rot=(10, 0, 0), bevel=0.14, tex="stone", c2=v)
    disc(m, (0, -0.2, 7.0), (0, 1, 0.35), 0.96, 0.56, 0.08, vd, n=10, tex="glow")
    for s in (-1, 1):
        m.box((s * 0.43, -0.1, 7.13), (0.68, 0.16, 0.3), "#7DF6FF", rot=(19, -s * 18, 0), bevel=0.06, tex="glow")
        m.crystal((s * 0.95, -1.1, 7.1), 0.32, 1.35, gold, rot=(0, s * 38, 0), sides=5, c2="#FF7A1F")
    m.teeth((0, 0.06, 6.62), 1.4, 5, 0.36, down=False, bow=0.05)
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Arm" + side, joint=(s * 2.0, 0, 5.0))
        m.box((s * 2.65, 0, 5.15), (1.5, 1.5, 1.4), w, bevel=0.3, taper=0.8, **st)
        m.cyl((s * 2.85, 0.25, 4.1), 0.42, 1.4, vd, rot=(18, 0, 0), sides=8, bevel=0, **dark)
        ring(m, (s * 2.9, 0.42, 3.72), 0.35, 0.98, 0.3, gold, rot=(18, 0, 0), sides=12, tex="metal", c2="#FF7A1F")
        m.box((s * 2.95, 0.8, 2.55), (1.75, 1.7, 1.75), w, rot=(18, 0, 0), bevel=0.36, **st)
        for k in (-1, 0, 1):
            m.lathe((s * 2.95 + k * 0.5, 1.6, 2.55), [(0.23, -0.1), (0.19, 0.14), (0, 0.2)], "#37E6FF", rot=(-55, 0, 0), sides=6, tex="glow")
        m.piece("Leg" + side, joint=(s * 0.8, 0, 2.2))
        m.cyl((s * 0.85, 0, 1.6), 0.45, 1.2, vd, sides=8, bevel=0, **dark)
        ring(m, (s * 0.88, 0, 1.45), 0.35, 0.88, 0.28, gold, sides=12, tex="metal", c2="#FF7A1F")
        m.box((s * 0.95, 0.2, 0.62), (1.5, 1.9, 1.24), w, bevel=0.3, taper=0.78, **st)


@S.model(tris=2000)
def Brainbeast(m):
    b, bd, h, hd, y = "#FF86B8", "#D42F8E", "#2F6BFF", "#2A2BA8", "#FFC91F"
    m.piece("Body", joint=(0, 0, 2.8))
    m.lathe((0, 0, 0), [(0.7, 1.95), (1.75, 2.45), (2.15, 3.0), (2.05, 3.4)], h, sides=14, tex="metal", c2=hd)
    m.lathe((0, 0, 0), [(2.2, 3.35), (2.28, 3.5), (2.1, 3.75), (1.5, 3.8)], y, sides=14, tex="stripes", c2="#2B2270", ts=2.0)
    m.lathe((0, 0, 1.6), [(0.3, 0), (0.75, 0.15), (0.8, 0.45)], ACID, sides=10, tex="glow")
    shell(m, (0, 0, 0), [(1.95, 3.7), (2.1, 4.6), (2.08, 5.6), (1.9, 6.35)], 168, 372, 0.16, "#C2F6FF", sides=11, jag=0.3, tex="crystal", c2="#55BDF2", smooth=False)
    for s in (-1, 1):
        c = Vector((s * 0.7, 0.05, 4.95))
        m.ball(c, (0.95, 1.5, 1.25), b, tex="skin", c2=bd, soft="br")
        for lane, wig in ((-0.15, 0.1), (0.5, -0.12), (1.05, 0.1)):
            pts = []
            for i in range(9):
                t = math.radians(-15 + 210 * i / 8)
                q = lane + wig * (1 if i % 2 else -1)
                pts.append(c + Vector((s * math.sin(q) * 0.98, math.cos(t) * math.cos(q) * 1.52, math.sin(t) * math.cos(q) * 1.28)))
            m.tube(pts, 0.25, b, tex="skin", c2=bd, soft="br")
        m.eye((s * 0.66, 1.46, 5.16), 0.6, iris="#7A2BE8", lid=bd, lid_open=0.66, angry=True)
        m.tube([(s * 2.0, 0.7, 3.5), (s * 2.35, 0.75, 4.6), (s * 1.75, 0.55, 5.6), (s * 1.3, 0.45, 5.75)], 0.13, ACID, sides=5, tex="glow")
    m.ball((0, 0.9, 4.0), (1.0, 0.85, 0.55), b, tex="skin", c2=bd, soft="br")
    grin(m, (0, 2.02, 3.22), (0, 1, 0.25), 1.25, 0.05, 0.75, depth=0.14, top=6, length=0.42, bow=0.42, tooth="#F2F4FF", segs=8)
    m.piece("Jaw", joint=(0, 0.9, 2.5))
    m.box((0, 1.75, 2.28), (2.3, 1.2, 0.6), h, rot=(8, 0, 0), bevel=0.2, taper=(1.1, 1.05), tex="metal", c2=hd)
    m.teeth((0, 2.2, 2.72), 1.8, 5, 0.42, down=False, color="#F2F4FF", bow=0.15)
    for s in (-1, 1):
        for n, d, fy in (("Leg", 1, 2.55), ("LegB", -1, -2.45)):
            m.piece(n + ("L" if s < 0 else "R"), joint=(s * 1.5, d * 0.95, 2.95))
            hip, knee, foot = Vector((s * 1.35, d * 0.85, 2.9)), Vector((s * 2.85, d * 1.75, 3.95)), Vector((s * 3.35, fy, 0.45))
            m.tube([hip, knee], [0.34, 0.3], h, sides=6, tex="metal", c2=hd)
            m.tube([knee, foot], [0.4, 0.26], h, sides=6, tex="metal", c2=hd)
            nub(m, knee, 0.5, y, tex="metal", c2="#FF7A1F")
            m.lathe((foot.x, foot.y, 0), [(0.62, 0), (0.6, 0.2), (0.3, 0.6)], y, sides=8, tex="metal", c2="#FF7A1F")


# ---------------------------------------------------------------- boss
@S.model(tris=5500, res=1024)
def Nebulord(m):
    c, pink, pd, gold, gd = "#4034DC", "#FF4FB4", "#8A22D8", "#FFC42B", "#FF7A1F"
    nova = "#8E2FE6"  # hands, feet and tail fade from night blue into nebula violet
    sky = dict(tex="spots", c2="#C9ECFF", ts=4.8)
    lip, plain = "#8A6CFF", dict(tex="skin", c2="#6B45E8")  # muzzle and jaw: no stars, so the teeth stand out
    belly = dict(tex="shell", c2=pd, ts=1.0)
    horn = dict(tex="shell", c2=gd, ts=2.2)

    m.piece("Body", joint=(0, 0, 3.4))
    m.ball((0, -0.3, 5.1), (2.85, 2.6, 2.9), c, soft="b", **sky)
    m.ball((0, -0.9, 3.5), (2.9, 2.5, 1.9), c, soft="b", **sky)
    m.ball((0, 0.1, 7.6), (2.6, 2.0, 2.1), c, soft="b", **sky)
    m.tube([(0, -0.1, 8.0), (0, -0.2, 10.0), (0, 0.6, 12.0), (0, 1.9, 13.6)], [1.8, 1.35, 1.1, 1.05], c, sides=12, soft="b", **sky)
    for z, y, w, h, up in ((3.7, 1.75, 1.5, 0.8, -0.35), (4.9, 2.2, 1.8, 0.85, -0.1), (6.1, 2.2, 1.75, 0.85, 0.1), (7.3, 2.02, 1.5, 0.8, 0.15), (10.3, 1.0, 0.95, 0.62, 0.1), (11.4, 1.35, 0.85, 0.6, -0.1)):
        disc(m, (0, y, z), (0, 1, up), w, h, 0.28, pink, bow=0.55 if z < 9 else 0.4, n=10, **belly)
    for p, h, tilt in (((0, -1.75, 11.0), 1.3, 60), ((0, -1.4, 9.5), 1.7, 65), ((0, -2.3, 7.6), 1.9, 70), ((0, -2.9, 5.6), 1.7, 75)):
        m.crystal((p[0], p[1] + 0.5, p[2]), 0.42, h, "#37E6FF", rot=(tilt, 0, 0), sides=5, c2="#2F6BFF")

    m.piece("Extra", joint=(0, 0, 9.2))
    ring(m, (0, 0, 9.2), 0.9, 2.35, 0.3, gold, rot=(-16, 6, 0), sides=20, tex="shell", c2=gd, ts=2.0)
    ring(m, (0, 0, 9.2), 2.35, 3.05, 0.46, "#FF8A2B", rot=(-16, 6, 0), sides=20, tex="shell", c2="#E8402F", ts=2.0)
    for a, r, col, c2 in ((60, 0.55, CYAN, "#1B7FE0"), (118, 0.42, ACID, "#17A878"), (185, 0.5, pink, pd), (-15, 0.42, "#F6F4FF", "#9FB4E8")):
        q = math.radians(a)
        x, y = 2.75 * math.cos(q), 2.75 * math.sin(q)
        nub(m, (x, y, 9.35 - y * 0.28 - x * 0.1), r, col, tex="spots", c2=c2, ts=3)

    # head: thrown back a little so the face meets the camera, big underbite
    m.piece("Head", joint=(0, 1.5, 13.4))
    m.ball((0, 1.9, 14.4), (1.6, 1.55, 1.3), c, soft="h", **sky)
    m.ball((0, 3.35, 14.35), (1.2, 1.35, 0.72), lip, rot=(12, 0, 0), soft="h", **plain)
    for s in (-1, 1):
        m.ball((s * 0.55, 4.35, 14.95), (0.34, 0.38, 0.3), lip, soft="h", **plain)
        m.ball((s * 1.0, 2.2, 15.25), (0.72, 0.7, 0.5), c, soft="h", **sky)
        nub(m, (s * 0.56, 4.68, 15.05), (0.16, 0.12, 0.13), MOUTH, sides=6, tex="glow")
        m.eye((s * 0.84, 2.92, 15.26), 0.78, look=(s * 0.18, 1, 0.8), white="#F2FF7A", iris="#59E000", slit=True, size=0.8, lid="#6A4BFF", lid_open=0.74, angry=True)
        m.tube([(s * 0.9, 1.3, 15.2), (s * 1.8, 0.5, 15.9), (s * 2.6, -0.1, 16.6), (s * 3.1, -0.65, 17.4), (s * 3.3, -1.3, 18.3)], [0.66, 0.52, 0.36, 0.18, 0.0], gold, sides=7, **horn)
        m.tube([(s * 1.3, 1.6, 14.2), (s * 2.3, 0.9, 14.3), (s * 3.2, 0.5, 14.9)], [0.42, 0.3, 0.0], gold, sides=6, **horn)
        web(m, (s * 1.2, 1.5, 14.0), [(s * 1.9, 1.0, 14.3), (s * 3.0, 0.6, 14.2), (s * 2.2, 0.9, 13.6), (s * 2.3, 0.9, 12.9), (s * 1.2, 1.3, 13.0)], 0.16, pink, tex="leaf", c2=pd)
        for k, (y, h) in enumerate(((4.35, 0.7), (3.7, 0.5), (3.05, 0.45))):
            m.tooth((s * (0.62 + 0.24 * k), y, 13.85), 0.2, h)
    star5(m, (0, 2.6, 15.85), 0.6, 0.24, gold, rot=(42, 0, 0), tex="glow")
    m.ball((0, 3.2, 13.75), (0.95, 1.2, 0.3), "#7CFFF0", detail=1, tex="glow")

    m.piece("Jaw", joint=(0, 1.9, 13.2))
    m.ball((0, 3.5, 12.95), (1.3, 1.9, 0.5), lip, rot=(4, 0, 0), soft="j", **plain)
    m.ball((0, 5.0, 13.15), (0.95, 0.55, 0.42), lip, soft="j", **plain)
    m.ball((0, 3.6, 13.3), (0.95, 1.6, 0.24), MOUTH, detail=1, tex="glow")
    nub(m, (0, 4.3, 13.45), (0.5, 0.95, 0.2), pink)
    for s in (-1, 1):
        for x, y, h in ((0.28, 5.25, 0.5), (0.78, 5.0, 0.95), (1.1, 4.3, 0.55), (1.2, 3.6, 0.45)):
            m.tooth((s * x, y, 13.35 + h * 0.4), 0.21, h, down=False)

    swell(m, ("Head", "Jaw"), (0, 1.2, 13.2), 1.24)

    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Arm" + side, joint=(s * 2.2, 0.5, 7.6))
        m.tube([(s * 2.0, 0.4, 7.7), (s * 3.9, 0.9, 6.5), (s * 4.0, 2.9, 6.3)], [1.0, 0.78, 0.62], c, soft="a", **sky)
        m.ball((s * 4.0, 3.2, 6.3), (0.95, 1.1, 0.65), nova, soft="a", **sky)
        for k in (-1, 0, 1):
            m.tube([(s * 4.0 + k * 0.55, 3.8, 6.4), (s * 4.0 + k * 0.72, 4.6, 6.55), (s * 4.0 + k * 0.6, 5.15, 6.05)], [0.27, 0.22, 0.0], PEARL, sides=5, curve=False, tex="bone", c2="#B7A8F0")
        m.tube([(s * 3.4, 3.2, 6.3), (s * 2.8, 3.8, 6.5), (s * 2.75, 4.2, 6.1)], [0.25, 0.2, 0.0], PEARL, sides=5, curve=False, tex="bone", c2="#B7A8F0")

        m.piece("Leg" + side, joint=(s * 1.9, -0.3, 3.4))
        m.ball((s * 2.4, -0.1, 2.9), (1.45, 1.75, 1.9), c, soft="l", **sky)
        m.ball((s * 2.7, 1.3, 0.8), (1.3, 1.95, 0.9), nova, soft="l", **sky)
        for k in (-1, 0, 1):
            m.cone((s * 2.7 + k * 0.72, 3.25 - abs(k) * 0.25, 0.5), 0.34, 1.1, PEARL, rot=(-100, 0, -k * 12), sides=6, tex="bone", c2="#B7A8F0")

        # wings: a tilted sheet seen from above. u = outwards, w = up the sheet, h = lift
        def f(u, w, h=0.0):
            return Vector((s * u, -1.9 - 0.87 * w, 8.3 + 0.5 * w + h))

        root, wrist = f(1.1, 0), f(4.4, 3.2, 0.9)
        tips = [f(5.2, -2.7, -0.4), f(8.4, -2.1, -0.5), f(10.4, 0.9, -0.4), f(10.3, 4.7, 0)]
        inner = f(1.3, -1.5)

        def edge(pull, grow):
            out, pts = [root, wrist + (inner - wrist) * grow], [inner] + tips
            for a, b in zip(pts, pts[1:]):
                mid = (a + b) / 2
                out += [mid + (wrist - mid) * pull, wrist + (b - wrist) * grow]
            return out

        m.piece("Wing" + side, joint=(s * 1.4, -1.8, 8.3))
        web(m, wrist, edge(0.26, 1.0), 0.2, "#3A25C4", tex="spots", c2=STARS, ts=3.0)
        web(m, wrist - Vector((0, 0.05, 0.16)), [p - Vector((0, 0.05, 0.16)) for p in edge(0.13, 1.04)], 0.14, CYAN, tex="glow")
        m.tube([root, f(2.6, 2.2, 0.75), wrist], [0.7, 0.55, 0.5], pink, sides=7, tex="scales", c2=pd, ts=1.6)
        for t in tips:
            m.tube([wrist, (wrist + t) / 2 + Vector((0, 0, 0.14)), t], [0.42, 0.3, 0.1], pink, sides=5, curve=False, tex="scales", c2=pd, ts=1.6)
        m.tube([wrist, wrist + Vector((s * 0.1, 0.1, 1.0)), wrist + Vector((s * -0.5, 0.5, 1.7))], [0.42, 0.3, 0.0], gold, sides=6, curve=False, **horn)
        con = [f(4.9, 0.4, 0.25), f(6.5, 1.3, 0.35), f(7.6, -0.2, 0.1), f(9.0, 2.6, 0.35)]
        for a, b in zip(con, con[1:]):
            m.tube([a, b], 0.07, "#BDF5FF", sides=3, tex="glow")
        for i, p in enumerate(con):
            star(m, p + Vector((0, 0, 0.1)), 0.42 if i % 2 else 0.32, SUN)

    m.piece("Tail", joint=(0, -2.2, 3.3))
    path = [(0, -1.8, 3.3), (-1.6, -4.4, 1.9), (-4.8, -5.0, 1.2), (-7.4, -3.0, 1.2), (-8.0, -0.2, 1.7)]
    m.tube(path[:3], [1.6, 1.25, 0.9], c, sides=10, soft="t", **sky)
    m.tube([(-4.0, -5.0, 1.3)] + path[2:], [0.96, 0.92, 0.64, 0.44], nova, sides=10, soft="t", **sky)
    for p, h, r in (((-1.6, -4.4, 2.9), 1.5, (20, -10, 0)), ((-3.2, -4.95, 2.4), 1.3, (12, -15, 0)), ((-5.0, -4.9, 1.9), 1.15, (0, -20, 0)), ((-6.6, -3.85, 1.7), 1.0, (-10, -20, 0))):
        m.crystal(p, 0.36, h, "#37E6FF", rot=r, sides=5, c2="#2F6BFF")
    star5(m, (-8.0, -0.1, 1.85), 1.5, 0.5, SUN, rot=(50, 0, 12), tex="glow")


S.run()
