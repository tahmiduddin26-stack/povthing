"""Cosmic Crater world kit: moon-dust ground, pearl hover discs with light rims, saucers, crystals and space junk.

Monsters here are saturated (orange, magenta, cyan, green, indigo), so the ground is a quiet grey-violet and every
standing top is pearl white; strong colours stay in thin rims, arrows and emblems.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Euler, Matrix, Vector

import kit
from kit import shade

S = kit.Set("cosmos_env")

PEARL, PEARL2 = "#EAE5FC", "#8C86E6"  # tops get painted a warm light on top of this, so pure white would clip
ICE, ICE2 = "#CFE2FD", "#7C9AF0"
LILAC, LILAC2 = "#BDB3EA", "#7C6CDA"
VIO, VIO2 = "#6A3FD6", "#33189A"
CYAN, CYAN2 = "#25DBFF", "#1C6BE8"
MAG, MAG2 = "#FF3BA2", "#9A1FC4"
SUN, SUN2 = "#FFC928", "#FF7A2E"
ACID, ACID2 = "#A6F02A", "#12B87A"
ROCK, ROCK2 = "#8D84B4", "#5A4596"
DUST, DUST2 = "#6C6691", "#554D7E"


# ------------------------------------------------------------------ helpers
def rad(a):
    return math.radians(a)


def circle(r, n, start=0.0, sx=1.0, sy=1.0):
    return [(r * math.cos(rad(start) + 2 * math.pi * i / n) * sx, r * math.sin(rad(start) + 2 * math.pi * i / n) * sy) for i in range(n)]


def star(r, k=0.45, n=5, start=90.0):
    return [((r if i % 2 == 0 else r * k) * math.cos(rad(start + 180 / n * i)), (r if i % 2 == 0 else r * k) * math.sin(rad(start + 180 / n * i))) for i in range(n * 2)]


def wedge(r0, r1, a0, a1, seg=2, gap=0.0, sx=1.0, sy=1.0):
    """Outline of one slice of a ring; gap = width of the straight groove it leaves to its neighbours."""
    def row(r):
        g = math.degrees(gap / 2 / r)
        return [rad(a0 + g + (a1 - a0 - 2 * g) * i / seg) for i in range(seg + 1)]
    out = [(r1 * math.cos(a) * sx, r1 * math.sin(a) * sy) for a in row(r1)]
    return out + [(r0 * math.cos(a) * sx, r0 * math.sin(a) * sy) for a in reversed(row(r0))]


def move(pts, dx=0.0, dy=0.0, turn=0.0, k=1.0):
    c, s = math.cos(rad(turn)), math.sin(rad(turn))
    return [((x * c - y * s) * k + dx, (x * s + y * c) * k + dy) for x, y in pts]


def shrink(pts, d):
    """Move every edge of a counter-clockwise outline inwards by d."""
    out = []
    for i in range(len(pts)):
        a, b, c = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % len(pts)])
        e, f = (b - a).normalized(), (c - b).normalized()
        n1, n2 = Vector((-e.y, e.x)), Vector((-f.y, f.x))
        k = n1 + n2
        out.append(tuple(b + k * (d / max(0.35, 1 + n1.dot(n2)))))
    return out


def prism(m, pts, z0, z1, color, bevel=0.0, base=0.0, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Slab with the outline pts seen from above. bevel = chamfer of the top edge, base = how much smaller the bottom is."""
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) < 0:
        pts = pts[::-1]
    levels = [(shrink(pts, base) if base else pts, z0), (pts, z1 - bevel)] + ([(shrink(pts, bevel), z1)] if bevel else [])
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for x, y in p] for p, z in levels]
    n = len(pts)
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bm.normal_update()  # new faces have no normal yet, and hollow outlines triangulate wrongly without one
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def hoop(m, loop, color, n=12, loc=(0, 0, 0), rot=(0, 0, 0), start=0.0, sx=1.0, sy=1.0, **kw):
    """Spin a closed loop of (radius, z) points around Z: rims, crater walls, rings with a hole."""
    bm = bmesh.new()
    rows = [[bm.verts.new((r * math.cos(rad(start) + 2 * math.pi * i / n) * sx, r * math.sin(rad(start) + 2 * math.pi * i / n) * sy, z)) for r, z in loop] for i in range(n)]
    k = len(loop)
    for i in range(n):
        for j in range(k):
            bm.faces.new((rows[i][j], rows[(i + 1) % n][j], rows[(i + 1) % n][(j + 1) % k], rows[i][(j + 1) % k]))
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def spin(m, profile, color, n=16, sx=1.0, sy=1.0, loc=(0, 0, 0), rot=(0, 0, 0), start=0.0, cap=True, **kw):
    """The kit's lathe with an oval option and hard facets (they get painted edge highlights)."""
    bm = bmesh.new()
    rows = []
    for r, z in profile:
        rows.append([bm.verts.new((0, 0, z))] if r < 1e-3 else [bm.verts.new((x, y, z)) for x, y in circle(r, n, start, sx, sy)])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            q = list(dict.fromkeys([a[i % len(a)], a[(i + 1) % n % len(a)], b[(i + 1) % n % len(b)], b[i % len(b)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    for r in (rows[0], rows[-1]) if cap else ():
        if len(r) > 2:
            bm.faces.new(r)
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def beam(m, x0, x1, section, color, **kw):
    """Extrude a (y, z) outline along X."""
    bm = bmesh.new()
    a, b = [bm.verts.new((x0, y, z)) for y, z in section], [bm.verts.new((x1, y, z)) for y, z in section]
    n = len(section)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    bm.normal_update()  # new faces have no normal yet, and hollow outlines triangulate wrongly without one
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def gem(m, loc, r, h, color, c2, d=(0, 0, 1), n=6, cut=0.0, start=0.0, **kw):
    """Crystal standing on loc and pointing along d. cut > 0 = flat top that wide (share of r)."""
    e = Vector(d).normalized().to_track_quat("Z", "Y").to_euler()
    prof = [(r * 0.72, 0), (r, h * 0.45), (r * 0.95, h * 0.86), (r * cut, h)] if cut else [(r * 0.7, 0), (r, h * 0.55), (0, h)]
    return spin(m, prof, color, n=n, loc=loc, rot=tuple(math.degrees(x) for x in e), start=start, tex="crystal", c2=c2, **kw)


class Frame:
    """A tilted local space: at(loc, rot) gives the loc and rot to pass to any shape."""

    def __init__(self, pivot, rot):
        self.m = Matrix.Translation(Vector(pivot)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4()

    def at(self, loc=(0, 0, 0), rot=(0, 0, 0)):
        q = self.m @ Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4()
        return dict(loc=tuple(q.translation), rot=tuple(math.degrees(a) for a in q.to_euler()))


# ------------------------------------------------------------------ ground
def ground(m, bm, color, **kw):
    """Smooth faces with sharp edges: even light on the flat top and no painted highlight along the seams between tiles."""
    for e in bm.edges:
        e.smooth = False
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def crater(m, x, y, r, n, h=0.27, start=0.0):
    k = dict(n=n, loc=(x, y, 0), start=start, smooth=True)
    hoop(m, [(r, 1.9), (r * 0.8, 2 + h), (r * 0.72, 1.9)], shade(DUST, 1.2), tex="bone", c2=DUST, ts=2.5, **k)
    hoop(m, [(r * 0.785, 1.98 + h * 0.8), (r * 0.42, 1.98), (r * 0.785, 1.9)], shade(DUST2, 0.98), tex="skin", c2=shade(DUST2, 0.8), ts=3, **k)
    # well above the slab top (2.0): two faces closer than this flicker at camera distance
    spin(m, [(r * 0.55, 2.03), (0, 2.08)], shade(DUST2, 0.86), tex="skin", c2=shade(DUST2, 0.72), ts=3, cap=False, **k)


@S.model(tris=300, res=1024)
def CosmosTile(m):
    m.piece("Body")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=(32, 32, 2), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, 1), verts=bm.verts)
    ground(m, bm, DUST, tex="bone", c2=DUST2, ts=2.5)
    # dust thrown out of the big crater: a low apron in nearly the slab's colour. Its edge touches the slab at 2.0 exactly:
    # an edge sunk below it gets baked black there and shows as a thin dark outline
    r = 5.6
    spin(m, [(r * 1.34, 2.0), (r * 0.88, 2.09)], shade(DUST, 1.05), n=13, loc=(-4.6, 4.4, 0), cap=False, smooth=True, tex="bone", c2=DUST2, ts=2.5)
    crater(m, -4.6, 4.4, r, 13)
    crater(m, 7.4, -7.2, 4.0, 9, start=10)
    crater(m, 9.6, 7.8, 2.6, 7, 0.24)
    for x, y, r in ((-9.4, -9.0, 2.2), (-1.6, -9.8, 1.4)):
        crater(m, x, y, r, 6 if r > 2 else 5, 0.2, start=x * 20)


# ------------------------------------------------------------------ platforms
@S.model(tris=500)
def CosmosCap(m):
    m.piece("Body")
    spin(m, [(4.45, 0), (4.85, 0.75), (5.55, 1.35), (5.7, 2.75)], VIO, tex="metal", c2=VIO2)
    spin(m, [(5.5, 1.45), (6.0, 1.7), (6.0, 2.15), (5.5, 2.4)], CYAN, tex="glow")
    for i in range(8):
        prism(m, wedge(3.45, 5.55, i * 45, i * 45 + 45, 2, gap=0.26), 2.4, 3.0, ICE if i % 2 else PEARL, tex="metal", c2=ICE2 if i % 2 else PEARL2, ts=1.6)
    prism(m, circle(3.2, 16), 2.4, 3.0, LILAC, tex="metal", c2=LILAC2)
    prism(m, star(1.9), 2.8, 3.05, SUN, tex="metal", c2=SUN2)


@S.model(tris=250)
def CosmosColumn(m):
    m.piece("Body")
    for lo, hi, c in ((0, 1.5, PEARL), (8, 6.5, LILAC)):
        d = 1 if hi > lo else -1
        spin(m, [(4.5, lo), (4.5, hi - d * 0.5), (4.05, hi)], c, n=12, tex="metal", c2=PEARL2)
    spin(m, [(2.9, 1.2), (2.9, 6.8)], CYAN, n=8, tex="crystal", c2=CYAN2)
    hoop(m, [(2.7, 3.3), (3.45, 3.55), (3.45, 4.45), (2.7, 4.7)], MAG, n=8, tex="glow")
    for i in range(4):
        a = 45 + 90 * i
        prism(m, move([(-0.85, -0.6), (0.85, -0.6), (0.55, 0.6), (-0.55, 0.6)], *[3.45 * f(rad(a)) for f in (math.cos, math.sin)], turn=a - 90), 1.0, 7.0, VIO, tex="metal", c2=VIO2)


@S.model(tris=800)
def CosmosTower(m):
    m.piece("Body")
    spin(m, [(4.5, 0), (4.7, 0.9), (4.2, 1.3), (6.2, 3.7), (6.75, 4.4), (6.75, 5.75)], VIO, tex="metal", c2=VIO2)
    spin(m, [(6.5, 4.5), (7.0, 4.75), (7.0, 5.15), (6.5, 5.4)], MAG, tex="glow")
    for i in range(8):
        prism(m, wedge(4.3, 6.55, i * 45, i * 45 + 45, 2, gap=0.3), 5.4, 6.0, ICE if i % 2 else PEARL, tex="metal", c2=ICE2 if i % 2 else PEARL2, ts=1.8)
    prism(m, circle(4.0, 16), 5.4, 6.0, LILAC, tex="metal", c2=LILAC2)
    hoop(m, [(3.3, 5.8), (3.3, 6.04), (2.75, 6.04), (2.75, 5.8)], SUN, n=16, tex="metal", c2=SUN2)
    prism(m, star(2.0, 0.42, 4), 5.8, 6.05, MAG, tex="metal", c2=MAG2)
    for i in range(4):
        a = 45 + 90 * i
        F = Frame((0, 0, 0), (0, 0, a))
        p = F.at((0, 0, 0), (0, 0, 0))
        m.plate(p["loc"], [(5.2, 3.0), (6.7, 3.7), (7.5, 5.0), (7.75, 6.6), (7.2, 7.7), (6.55, 7.4), (6.3, 6.0), (5.9, 5.6)], 1.15, PEARL, rot=p["rot"], tex="metal", c2=PEARL2)
        q = F.at((6.95, 0, 7.2))
        gem(m, q["loc"], 0.62, 1.7, CYAN, CYAN2, d=(math.cos(rad(a)) * -0.15, math.sin(rad(a)) * -0.15, 1), n=5)
    for i in range(8):
        F = Frame((0, 0, 0), (0, 0, 45 * i + 22.5))
        q = F.at((5.3, 0, 2.75), (0, 40, 0))
        m.box(q["loc"], (0.9, 0.9, 0.5), SUN, rot=q["rot"], bevel=0, tex="glow")


@S.model(tris=500)
def CosmosBouncer(m):
    m.piece("Body")
    spin(m, [(3.9, 0), (4.0, 0.7), (3.5, 1.35), (2.6, 1.35)], PEARL, tex="metal", c2=PEARL2)
    for i in range(4):
        a = 45 + 90 * i
        F = Frame((0, 0, 0), (0, 0, a))
        p = F.at()
        m.plate(p["loc"], [(3.0, 0.1), (3.95, 0.05), (4.4, 1.5), (4.1, 2.6), (3.65, 2.5), (3.5, 1.3)], 0.95, VIO, rot=p["rot"], tex="metal", c2=VIO2)
        gem(m, F.at((3.88, 0, 2.3))["loc"], 0.45, 1.0, CYAN, CYAN2, n=5)
    m.piece("Extra", joint=(0, 0, 1.3))
    spin(m, [(2.2, 1.0), (2.2, 1.7)], MAG, n=10, tex="glow")
    spin(m, [(2.7, 1.55), (3.1, 1.95), (3.0, 2.45), (2.6, 2.75)], ACID, tex="goo", c2=ACID2, ts=0.9)
    hoop(m, [(2.35, 2.6), (2.35, 2.82), (1.95, 2.82), (1.95, 2.6)], "#EFFFAE", n=14, tex="glow")
    for y in (-1.05, 0.15):
        prism(m, [(-1.05, y - 0.45), (0, y + 0.35), (1.05, y - 0.45), (1.05, y + 0.2), (0, y + 1.0), (-1.05, y + 0.2)], 2.6, 2.86, PEARL, tex="glow")


@S.model(tris=400)
def CosmosMover(m):
    m.piece("Body")
    k = 0.667
    spin(m, [(2.6, 0), (3.2, 0.4)], CYAN, n=10, sy=0.8, tex="glow")
    spin(m, [(2.4, 0.25), (5.0, 0.65), (6.0, 1.5)], VIO, sy=k, tex="metal", c2=VIO2)
    prism(m, circle(5.6, 16, sy=0.66), 1.35, 1.96, ICE, tex="metal", c2=ICE2, ts=1.6)
    prism(m, circle(4.85, 16, sy=0.62), 1.7, 2.0, PEARL, tex="metal", c2=PEARL2, ts=1.6)
    prism(m, circle(2.15, 12), 1.8, 2.02, CYAN, tex="glow")
    prism(m, circle(1.8, 12), 1.8, 2.05, LILAC, tex="metal", c2=LILAC2)
    for s in (-1, 1):
        for x in (2.35, 3.45):
            prism(m, [(s * (x + a), b) for a, b in ((0, -1.25), (0.55, -1.25), (1.35, 0), (0.55, 1.25), (0, 1.25), (0.75, 0))], 1.8, 2.05, SUN, tex="metal", c2=SUN2)
    for i in range(6):
        a = rad(30 + 60 * i)
        spin(m, [(0.5, 0.9), (0.5, 1.45), (0, 1.8)], MAG, n=5, loc=(5.72 * math.cos(a), 5.72 * k * math.sin(a), 0), tex="glow")


@S.model(tris=350)
def CosmosCrumble(m):
    m.piece("Body")
    c, c2 = "#F6D9C4", "#B4649E"
    spin(m, [(1.6, 0), (3.0, 0.7), (3.25, 1.35)], MAG, n=8, start=10, tex="lava", c2=SUN)
    shards = [
        [(-3.9, -0.6), (-2.6, -3.1), (-0.9, -1.5), (-1.5, 0.3)],
        [(-2.4, -3.3), (0.1, -4.0), (0.9, -1.9), (-0.7, -1.7)],
        [(0.35, -4.0), (2.8, -3.0), (3.4, -1.2), (1.1, -1.75)],
        [(3.6, -1.0), (4.0, 1.0), (2.0, 1.2), (0.9, 0.0), (1.2, -1.5)],
        [(-0.6, -1.4), (0.95, -1.6), (0.65, 0.1), (1.7, 1.3), (-0.2, 1.7), (-1.2, 0.4)],
        [(-3.95, -0.3), (-1.5, 0.6), (-0.6, 1.9), (-2.0, 3.4), (-3.7, 1.8)],
        [(3.9, 1.3), (2.9, 3.1), (1.0, 4.0), (0.3, 1.95), (1.95, 1.5)],
        [(-0.3, 2.0), (0.05, 2.05), (0.75, 4.0), (-1.7, 3.6)],
    ]
    for i, p in enumerate(shards):
        prism(m, shrink(p, 0.1), 0.5 + 0.13 * (i % 3), 2.0 - 0.07 * (i % 2), c if i % 2 else shade(c, 0.93), base=0.35, bevel=0.14, tex="stone", c2=c2, ts=0.75)


@S.model(tris=800)
def CosmosCannon(m):
    P = (0, -0.4, 3.8)
    m.piece("Body")
    spin(m, [(3.7, 0), (3.8, 0.6), (3.3, 1.1)], VIO, n=14, tex="metal", c2=VIO2)
    hoop(m, [(3.5, 0.45), (4.0, 0.65), (3.6, 0.95)], CYAN, n=14, tex="glow")
    prism(m, circle(2.7, 12), 0.9, 1.25, LILAC, tex="metal", c2=LILAC2)
    for s in (-1, 1):
        m.plate((s * 3.1, 0, 0), [(-1.8, 0.6), (1.5, 0.6), (0.7, 4.1), (0.2, 4.8), (-1.0, 4.8), (-1.5, 4.1)], 0.6, PEARL, rot=(0, 0, 90), tex="metal", c2=PEARL2)
        # axle from outside the post into the barrel wall (x 2.15 to 3.7); the tube is hollow inside x 2.12
        spin(m, [(0.8, 2.15), (0.8, 3.62), (0.7, 3.72)], SUN, n=8, loc=(0, P[1], P[2]), rot=(0, 90 * s, 0), tex="metal", c2=SUN2)
    m.piece("Head", joint=P)
    F = Frame(P, (-40, 0, 0))
    # the hole is 4.2 wide so a player with both arms fits inside
    spin(m, [(0, -2.35), (1.5, -2.1), (2.35, -1.0), (2.35, 2.4), (2.85, 3.6), (2.9, 4.3), (2.45, 4.3), (2.12, 3.0), (2.1, -0.4), (0, -0.4)], PEARL, n=12, tex="metal", c2=PEARL2, **F.at())
    spin(m, [(2.05, -0.5), (2.05, -0.2)], CYAN, n=12, tex="goo", c2=MAG, ts=0.8, **F.at())
    hoop(m, [(2.2, 1.95), (1.98, 2.3), (2.2, 2.65)], CYAN, n=12, tex="glow", **F.at())
    for z, c, e in ((-0.8, MAG, MAG2), (0.7, VIO, VIO2), (2.15, MAG, MAG2)):
        hoop(m, [(2.25, z - 0.36), (2.7, z - 0.24), (2.7, z + 0.24), (2.25, z + 0.36)], c, n=12, tex="metal", c2=e, **F.at())
    hoop(m, [(2.7, 3.6), (3.12, 3.75), (3.12, 4.1), (2.7, 4.22)], CYAN, n=12, tex="glow", **F.at())


@S.model(tris=500)
def CosmosWall(m):
    m.piece("Body")
    beam(m, -8, 8, [(-2.5, 0), (2.5, 0), (2.4, 1.2), (1.7, 1.7), (-1.7, 1.7), (-2.4, 1.2)], ROCK, tex="stone", c2=ROCK2, ts=1.6)
    # no two end faces share a plane: the pearl beam stops inside the posts, the posts at 7.98, stone and violet run to 8
    beam(m, -7.5, 7.5, [(-1.6, 1.4), (1.6, 1.4), (1.25, 6.3), (0.8, 7.0), (-0.8, 7.0), (-1.25, 6.3)], PEARL, tex="metal", c2=PEARL2)
    beam(m, -8, 8, [(-1.65, 5.2), (1.65, 5.2), (1.6, 5.8), (-1.6, 5.8)], VIO, tex="metal", c2=VIO2)
    beam(m, -7.2, 7.2, [(-0.45, 6.9), (0.45, 6.9), (0.45, 7.5), (0, 7.75), (-0.45, 7.5)], CYAN, tex="glow")
    for s in (-1, 1):
        m.box((s * 7.5, 0, 4.6), (0.96, 3.7, 7.4), LILAC, bevel=0, taper=(1, 0.72), tex="metal", c2=LILAC2)
        m.box((s * 7.5, 0, 8.6), (1.0, 1.7, 0.8), MAG, bevel=0, taper=(1, 0.7), tex="glow")
    for x in (-4.4, 0, 4.4):
        r = 1.45
        hoop(m, [(r, -0.3), (r, 0.35), (r * 0.72, 0.35), (r * 0.62, -0.3)], SUN, n=10, loc=(x, 1.4, 3.4), rot=(-86, 0, 0), tex="metal", c2=SUN2)
        spin(m, [(r * 0.8, -0.3), (r * 0.8, 0.12)], VIO2, n=10, loc=(x, 1.4, 3.4), rot=(-86, 0, 0), tex="spots", c2="#CFF6FF", ts=4.5)
    F = Frame((0, 1.4, 3.4), (-86, 0, 0))
    spin(m, [(0.62, 0.05), (0.42, 0.42), (0, 0.55)], SUN2, n=8, tex="stripes", c2=SUN, ts=3, **F.at())
    hoop(m, [(0.98, 0.0), (0.98, 0.08), (0.6, 0.08), (0.6, 0.0)], CYAN, n=10, tex="glow", **F.at((0, 0, 0.22), (22, 0, 25)))
    for x in (-2.2, 2.2):
        m.box((x, 0, 3.4), (0.75, 3.35, 3.9), LILAC, bevel=0, taper=(1, 0.84), tex="metal", c2=LILAC2)
        m.box((x, 0, 7.3), (0.9, 2.1, 0.9), SUN, bevel=0, taper=(0.8, 0.6), tex="metal", c2=SUN2)
    for x, y, r, h, dx, c, c2 in ((-6.2, 1.6, 0.85, 3.0, -0.1, CYAN, CYAN2), (-5.0, 1.75, 0.6, 1.9, 0.3, CYAN, CYAN2), (2.2, 1.75, 0.7, 2.1, -0.15, MAG, MAG2), (6.1, 1.6, 0.85, 2.9, 0.12, MAG, MAG2), (-2.2, -1.75, 0.75, 2.6, 0.1, MAG, MAG2), (4.0, -1.75, 0.75, 2.4, -0.2, CYAN, CYAN2)):
        gem(m, (x, y, 0.9), r, h, c, c2, d=(dx, 0.1 if y > 0 else -0.1, 1), n=5)


# ------------------------------------------------------------------ props
@S.model(tris=500)
def CosmosPropRocket(m):
    m.piece("Body")
    spin(m, [(2.5, 0), (2.3, 0.55)], ROCK, n=9, tex="stone", c2=ROCK2)
    spin(m, [(1.0, 0.45), (1.35, 0.7), (0.85, 2.0)], VIO, n=10, tex="metal", c2=VIO2)
    spin(m, [(1.2, 1.75), (1.85, 2.9), (2.05, 4.6), (1.95, 6.3), (1.5, 8.2)], PEARL, n=12, tex="metal", c2=PEARL2, smooth=True)
    spin(m, [(1.6, 8.0), (1.05, 9.7), (0.45, 11.0), (0, 11.5)], MAG, n=12, tex="skin", c2=MAG2, smooth=True)
    hoop(m, [(1.5, 7.75), (1.78, 7.85), (1.7, 8.25), (1.4, 8.3)], SUN, n=12, tex="metal", c2=SUN2)
    hoop(m, [(1.7, 2.7), (2.1, 2.9), (2.1, 3.4), (1.8, 3.5)], SUN, n=12, tex="metal", c2=SUN2)
    for i in range(4):
        m.plate((0, 0, 0), [(1.3, 1.9), (1.75, 4.6), (2.6, 3.7), (3.1, 2.2), (3.0, 0.1), (2.3, 1.2)], 0.45, MAG, rot=(0, 0, 45 + 90 * i), tex="metal", c2=MAG2)
    hoop(m, [(1.0, -0.4), (1.0, 0.3), (0.65, 0.3), (0.6, -0.4)], SUN, n=10, loc=(0, 1.9, 5.7), rot=(-88, 0, 0), tex="metal", c2=SUN2)
    m.ball((0, 1.75, 5.7), (0.8, 0.5, 0.8), CYAN, detail=1, tex="crystal", c2=CYAN2)


@S.model(tris=500)
def CosmosPropDish(m):
    m.piece("Body")
    prism(m, circle(2.0, 6), 0, 0.7, ROCK, bevel=0.25, tex="stone", c2=ROCK2)
    spin(m, [(1.35, 0.6), (0.75, 3.4)], VIO, n=6, tex="metal", c2=VIO2)
    m.box((0, 0, 3.6), (1.7, 1.4, 1.0), SUN, bevel=0.15, tex="metal", c2=SUN2)
    F = Frame((0, 0.1, 4.3), (-38, 0, 0))
    spin(m, [(0.7, -0.2), (1.8, 0.35), (2.9, 1.25), (3.35, 2.0), (3.05, 2.0), (1.7, 0.95), (0, 0.55)], PEARL, n=14, tex="shell", c2=PEARL2, ts=1.0, **F.at())
    hoop(m, [(3.0, 1.75), (3.45, 1.75), (3.45, 2.1), (3.0, 2.1)], SUN, n=14, tex="metal", c2=SUN2, **F.at())
    spin(m, [(1.6, 0.6), (1.6, 0.98), (0, 0.66)], ICE, n=14, tex="metal", c2=ICE2, **F.at())
    hoop(m, [(1.0, 1.6), (1.3, 1.65), (1.2, 2.1), (0.9, 2.1)], MAG, n=6, tex="glow")
    m.box((1.1, 0.9, 1.0), (0.9, 0.8, 0.9), LILAC, rot=(0, 0, 30), bevel=0.1, tex="metal", c2=LILAC2)
    for i in range(3):
        a = rad(90 + 120 * i)
        p, q = F.m @ Vector((2.5 * math.cos(a), 2.5 * math.sin(a), 1.35)), F.m @ Vector((0.1 * math.cos(a), 0.1 * math.sin(a), 3.1))
        m.tube([p, q], 0.11, VIO, sides=4, curve=False)
    m.ball(F.at((0, 0, 3.15))["loc"], 0.55, MAG, detail=1, tex="glow")


@S.model(tris=500)
def CosmosPropRover(m):
    m.piece("Body")
    m.box((0, 0, 1.5), (2.7, 6.2, 0.6), SUN, bevel=0.15, tex="metal", c2=SUN2)
    for y in (-2.15, 2.15):
        m.box((0, y, 1.094), (3.4, 0.5, 0.5), ICE, bevel=0, tex="metal", c2=ICE2)  # axle, ends inside the wheels
    for s in (-1, 1):
        for y in (-2.15, 2.15):
            spin(m, [(1.15, -0.5), (1.15, 0.5)], VIO, n=10, loc=(s * 1.95, y, 1.094), rot=(0, 90, 0), start=18, tex="metal", c2=VIO2)
            spin(m, [(0.6, -0.3), (0.45, 0.3)], ICE, n=6, loc=(s * 2.45, y, 1.094), rot=(0, 90 * s, 0), tex="metal", c2=ICE2)
            m.plate((s * 1.85, y, 1.15), [(-1.45, 0.45), (-0.95, 1.4), (0.95, 1.4), (1.45, 0.45), (1.2, 0.35), (0.8, 1.15), (-0.8, 1.15), (-1.2, 0.35)], 1.4, PEARL, rot=(0, 0, 90), tex="metal", c2=PEARL2)
    for s in (-1, 1):
        m.box((s * 0.66, 0.35, 2.05), (1.1, 1.1, 0.6), MAG, bevel=0, tex="cloth", c2=MAG2)
        m.box((s * 0.66, -0.35, 2.75), (1.1, 0.45, 1.5), MAG, rot=(12, 0, 0), bevel=0, tex="cloth", c2=MAG2)
    m.box((0, -2.0, 2.4), (2.4, 1.5, 1.3), LILAC, bevel=0.12, tex="metal", c2=LILAC2)
    prism(m, move(star(0.62), 0, -2.0), 2.9, 3.12, SUN, tex="metal", c2=SUN2)
    m.box((0, 2.6, 1.95), (1.9, 0.7, 0.6), CYAN, bevel=0, taper=(0.9, 0.6), tex="glow")
    m.tube([(0.75, 1.75, 1.7), (0.75, 1.75, 3.9)], 0.13, VIO, sides=4, curve=False)
    F = Frame((0.75, 1.75, 3.9), (-24, 0, 0))
    spin(m, [(0.3, -0.15), (1.2, 0.5), (0, 0.18)], PEARL, n=9, tex="shell", c2=PEARL2, **F.at())
    m.ball(F.at((0, 0, 0.42))["loc"], 0.26, MAG, detail=1, tex="glow")


@S.model(tris=500)
def CosmosPropSatellite(m):
    m.piece("Body")
    hoop(m, [(3.2, 0), (2.5, 0.95), (1.5, 0.0)], ROCK, n=10, tex="stone", c2=ROCK2, ts=1.3)
    spin(m, [(2.2, 0), (0, 0.5)], ROCK2, n=10, tex="stone", c2=shade(ROCK2, 0.6))
    F = Frame((0, 0.2, 2.46), (-26, 16, 0))
    spin(m, [(1.1, -2.2), (1.4, -1.7), (1.4, 1.2), (1.0, 1.7)], SUN, n=8, tex="cloth", c2=SUN2, start=22.5, **F.at())
    hoop(m, [(1.35, 0.0), (1.6, 0.05), (1.6, 0.5), (1.35, 0.55)], PEARL, n=8, start=22.5, tex="metal", c2=PEARL2, **F.at())
    spin(m, [(0.45, 1.5), (1.65, 2.5), (0, 2.05)], PEARL, n=10, tex="shell", c2=PEARL2, **F.at())
    spin(m, [(0.26, 1.95), (0.16, 2.7)], VIO, n=6, tex="metal", c2=VIO2, **F.at())
    m.ball(F.at((0, 0, 2.75))["loc"], 0.34, CYAN, detail=1, tex="glow")

    def panel(G, s, cols):
        r = G.at()["rot"]
        m.box(G.at((s * (0.7 + 0.61 * cols), 0, 0))["loc"], (0.26 + 1.22 * cols, 2.7, 0.3), PEARL, rot=r, bevel=0, tex="metal", c2=PEARL2)
        for i in range(cols):
            for y in (-0.62, 0.62):
                m.box(G.at((s * (1.31 + 1.22 * i), y, 0.12))["loc"], (1.06, 1.08, 0.22), "#3A6CF0", rot=r, bevel=0, tex="crystal", c2=VIO2, ts=0.5)  # wider pattern: at 1 a lone white squiggle lands on a cell

    for s, tilt in ((-1, 26), (1, -14)):
        t = F.at((s * 1.3, 0, 0.27), (0, tilt, 0))
        G = Frame(t["loc"], t["rot"])
        m.box(G.at((s * 0.4, 0, 0))["loc"], (1.2, 0.4, 0.4), PEARL, rot=t["rot"], bevel=0, tex="metal", c2=PEARL2)
        panel(G, s, 3 if s > 0 else 2)
    panel(Frame((-2.64, 3.77, -0.08), (0, -26, -55)), 1, 1)  # the piece that broke off leans on the crater rim


@S.model(tris=500)
def CosmosPropCrystals(m):
    m.piece("Body")
    spin(m, [(2.9, 0), (2.5, 0.55), (1.3, 0.9)], ROCK, n=9, tex="stone", c2=ROCK2)
    for x, y, r, h, c, c2, dx, dy in (
        (0.1, -0.3, 1.2, 4.6, CYAN, CYAN2, 0.04, -0.04), (-1.35, 0.35, 0.9, 3.1, MAG, MAG2, -0.25, 0.08), (1.2, 0.75, 0.85, 2.6, "#9B6BFF", VIO2, 0.26, 0.2),
        (-0.25, 1.4, 0.7, 1.9, CYAN, CYAN2, -0.05, 0.32), (1.55, -0.9, 0.7, 2.0, MAG, MAG2, 0.4, -0.25), (-1.1, -1.35, 0.7, 1.9, "#9B6BFF", VIO2, -0.3, -0.4)):
        gem(m, (x, y, 0.3), r, h, c, c2, d=(dx, dy, 1), cut=0.72, start=x * 40)
    for a, h in ((35, 0.9), (110, 1.1), (170, 0.9), (250, 1.0), (315, 0.9)):
        gem(m, (2.1 * math.cos(rad(a)), 2.1 * math.sin(rad(a)), 0.35), 0.3, h, SUN, SUN2, d=(math.cos(rad(a)) * 0.6, math.sin(rad(a)) * 0.6, 1), n=5)


S.run()
