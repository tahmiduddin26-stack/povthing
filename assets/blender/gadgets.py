"""Gadgets the player throws or places: grapple hook, goo bomb, air dancer, bubble machine, jack-in-the-box, party ball.

Front is +Y (Roblox -Z), bottom centre on the origin. Only the hook differs: its grip end sits on the origin."""

import contextlib
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit
from kit import shade

LIGHT = {"h": None}


class FlatPainter(kit.Painter):
    """LIGHT["h"] = 0.01 paints even light from top to bottom, for things that tile or get tinted."""

    def __init__(self, radius, height):
        super().__init__(radius, LIGHT["h"] or height)


def _closed_tree(ob, plain=kit._tree):
    """Open sheets have no inside, so they must never hide other faces."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    shut = all(e.is_manifold for e in bm.edges)
    bm.free()
    return plain(ob) if shut else BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])


kit.Painter, kit._tree = FlatPainter, _closed_tree


# ---------------------------------------------------------------------- helpers
def rad(a):
    return math.radians(a)


def rect(w, d, x=0.0, y=0.0):
    """Counter-clockwise rectangle centred on x, y."""
    return [(x - w / 2, y - d / 2), (x + w / 2, y - d / 2), (x + w / 2, y + d / 2), (x - w / 2, y + d / 2)]


def octo(w, cut, d=None, x=0.0, y=0.0):
    """Rectangle with cut corners (8 points, counter-clockwise, starting on the front-left of the -Y side)."""
    a, b = w / 2, (d or w) / 2
    c = cut
    return [(x + p, y + q) for p, q in ((-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c))]


def ngon(n, r, x=0.0, y=0.0, turn=0.0):
    return [(x + r * math.cos(rad(turn + 360 * i / n)), y + r * math.sin(rad(turn + 360 * i / n))) for i in range(n)]


def inset(poly, d):
    """Push every edge of a counter-clockwise polygon inwards. d = distance or one per edge (edge i runs i -> i + 1)."""
    n = len(poly)
    d = [d] * n if not hasattr(d, "__len__") else d
    out = []
    for i in range(n):
        a, b, c = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % n])
        e0, e1 = (b - a).normalized(), (c - b).normalized()
        n0, n1 = Vector((-e0.y, e0.x)), Vector((-e1.y, e1.x))
        det = e0.x * e1.y - e0.y * e1.x
        if abs(det) < 1e-4:
            out.append(tuple(b + n0 * d[i - 1]))
            continue
        # line through b + n0 * d0 along e0 meets the line through b + n1 * d1 along e1
        q = (n1 * d[i]) - (n0 * d[i - 1])
        t = (q.x * e1.y - q.y * e1.x) / det
        out.append(tuple(b + n0 * d[i - 1] + e0 * t))
    return out


def loft(m, levels, color, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Stack of outlines [(polygon, z), ...] joined into one closed hard-edged solid. Same point count everywhere."""
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for x, y in poly] for poly, z in levels]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def chunk(m, poly, z0, z1, color, ch=0.15, drop=None, **kw):
    """Slab with a sloped rim. drop = height of the slope (None = all the way down, cheapest)."""
    poly = ccw(poly)
    levels = [(poly, z0), (inset(poly, ch), z1)] if drop is None else [(poly, z0), (poly, z1 - drop), (inset(poly, ch), z1)]
    return loft(m, levels, color, **kw)


def hoop(m, loop, color, **kw):
    """Closed ring: loop = [(polygon, z), ...] goes once round the cross-section."""
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for x, y in poly] for poly, z in loop]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    loc, rot = kw.pop("loc", (0, 0, 0)), kw.pop("rot", (0, 0, 0))
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def rim(m, outer, inner, z0, z1, color, ch=0.15, **kw):
    """Flat-topped frame between two outlines."""
    return hoop(m, [(outer, z0), (outer, z1 - ch), (inset(outer, ch), z1), (inner, z1), (inner, z0)], color, **kw)


def bar(m, a, b, w, color, sides=4, **kw):
    """Straight square bar from a to b."""
    kw.setdefault("tex", "metal")
    kw.setdefault("smooth", False)
    return m.tube([a, b], [w / 2, w / 2] if not hasattr(w, "__len__") else [w[0] / 2, w[1] / 2], color, sides=sides, curve=False, **kw)


def pool(seed, n, r, rough=0.18, x=0.0, y=0.0, sx=1.0, sy=1.0):
    """Wobbly blob outline."""
    rnd = random.Random(seed)
    return [(x + math.cos(2 * math.pi * i / n) * r * sx * (1 + rnd.uniform(-rough, rough)), y + math.sin(2 * math.pi * i / n) * r * sy * (1 + rnd.uniform(-rough, rough))) for i in range(n)]


@contextlib.contextmanager
def moved(m, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Everything built inside the block is moved as one."""
    seen = {id(q) for p in m.pieces.values() for q in p["parts"]}
    yield
    k = scale if hasattr(scale, "__len__") else (scale,) * 3
    M = Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4() @ Matrix.Diagonal((*k, 1))
    for p in m.pieces.values():
        for q in p["parts"]:
            if id(q) not in seen:
                q["ob"].data.transform(M)
                if q["eye"]:  # the painted iris follows the ball
                    q["eye"]["c"] = M @ q["eye"]["c"]
                    q["eye"]["d"] = (M.to_3x3() @ q["eye"]["d"]).normalized()


def ccw(pts):
    pts = [tuple(p) for p in pts]
    return pts if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1])) > 0 else pts[::-1]


def turned(pts, deg, x=0.0, y=0.0, k=1.0):
    """Scale, turn, then shift an outline."""
    c, s = math.cos(rad(deg)) * k, math.sin(rad(deg)) * k
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in pts]


def polar(r, deg, x=0.0, y=0.0):
    return (x + r * math.cos(rad(deg)), y + r * math.sin(rad(deg)))


def face_up(m):
    """Open sheets have no inside, so turn every face of the last part upwards by hand."""
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    for p in me.polygons:
        if p.normal.z < 0:
            p.flip()
    me.update()
    return m


def decal(m, poly, z, color, **kw):
    """Flat paint on a deck, always facing up."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x, y, z)) for x, y in ccw(poly)])
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    return face_up(m)


def ribbon(m, path, widths, z, color, **kw):
    """Flat painted line with its own width at every point."""
    P = [Vector(p) for p in path]
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        k = widths[i] / 2
        rows.append([bm.verts.new((p.x - d.y * s * k, p.y + d.x * s * k, z)) for s in (-1, 1)])
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[0], b[0], b[1], a[1]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    return face_up(m)


@contextlib.contextmanager
def on_wall(m, az, p):
    """Draw flat things on an upright face. az = where the face looks (0 = +X, 90 = +Y). Local x = viewer's right, local y = up."""
    with moved(m, loc=p, rot=(90, 0, az + 90)):
        yield


def chevron(x, y, w, d, t, az=90):
    """Arrow head outline centred on x, y, pointing to az. w = width, d = depth of the point, t = thickness."""
    p = [(-w / 2, -d / 2 - t / 2), (0, d / 2 - t / 2), (w / 2, -d / 2 - t / 2), (w / 2, -d / 2 + t / 2), (0, d / 2 + t / 2), (-w / 2, -d / 2 + t / 2)]
    return turned(p, az - 90, x, y)


def star(n, r, r2, x=0.0, y=0.0, turn=90.0):
    return [polar(r if i % 2 == 0 else r2, turn + 180 * i / n, x, y) for i in range(2 * n)]


SOLES = {"keep": False}
_kit_cull = kit._cull
kit._cull = lambda ob, trees, height: _kit_cull(ob, trees, -1e6 if SOLES["keep"] else height)  # flying things show their underside

S = kit.Set("gadgets")
GOO, GOO2 = "#7CF23F", "#12A56A"
NAVY, NAVY2 = "#3A4C9C", "#232766"
CREAM, CREAM2 = "#FFF2D4", "#E8B888"
ORG, ORG2 = "#FF8A2A", "#D9403C"
YEL, YEL2 = "#FFD23C", "#F58A1E"
TEAL, TEAL2 = "#2FD0C0", "#1377A8"
PINK, PINK2 = "#FF5AA8", "#B0249A"
STEEL, STEEL2 = "#B4C2DA", "#6474A8"
goo_ = dict(tex="goo", c2=GOO2)
navy_ = dict(tex="metal", c2=NAVY2)
steel_ = dict(tex="metal", c2=STEEL2)
org_ = dict(tex="skin", c2=ORG2)
yel_ = dict(tex="skin", c2=YEL2)


def shine(m, p, r, color="#FFFFFF"):
    """Glossy toy highlight."""
    m.ball(p, r, color, detail=1, tex="glow")


@S.model(tris=1500)
def GadgetHook(m):
    """Goo grapple head. The grip ends at the origin, the claws reach forward to +Y, the middle axis is z = 0."""
    SOLES["keep"] = True
    LIGHT["h"] = 0.01
    m.piece("Body")
    back = (-90, 0, 0)  # lathe axis Z -> +Y
    m.lathe((0, 0, 0), [(0.3, 0), (0.42, 0.06), (0.42, 0.18), (0.3, 0.26)], YEL, rot=back, sides=10, smooth=True, **yel_)
    m.lathe((0, 0.2, 0), [(0.27, 0), (0.33, 0.12), (0.27, 0.24), (0.33, 0.36), (0.27, 0.48)], NAVY, rot=back, sides=10, smooth=False, **navy_)
    m.lathe((0, 0.62, 0), [(0.3, 0), (0.5, 0.1), (0.5, 0.26), (0.38, 0.36)], ORG, rot=back, sides=12, smooth=False, **org_)
    m.ball((0, 1.08, 0), (0.46, 0.4, 0.46), GOO, soft="b", **goo_)
    for i in range(3):
        a = 90 + 120 * i  # one claw on top, two below
        u = Vector((math.cos(rad(a)), 0, math.sin(rad(a))))
        P = [u * 0.3 + Vector((0, 0.98, 0)), u * 0.78 + Vector((0, 1.12, 0)), u * 0.98 + Vector((0, 1.5, 0)), u * 0.86 + Vector((0, 1.88, 0)), u * 0.5 + Vector((0, 2.12, 0))]
        m.tube(P[:4], [0.24, 0.24, 0.23, 0.2], ORG, sides=8, tex="skin", c2=ORG2)
        m.tube([P[3] - (P[4] - P[3]) * 0.1, P[3].lerp(P[4], 0.55), P[4]], [0.23, 0.19, 0.1], CREAM, sides=8, tex="bone", c2=CREAM2)
        m.ball(P[1], 0.29, YEL, detail=1, **yel_)
        m.ball(P[2] + u * 0.12, (0.2, 0.26, 0.2), GOO, soft="", detail=1, **goo_)
    for x, z, r in ((0.2, 0.3, 0.09), (-0.24, 0.26, 0.06), (0.05, 0.4, 0.05)):
        shine(m, (x, 1.22, z), r, "#E9FFB8")
    m.lathe((0, 1.36, 0), [(0.3, 0), (0.24, 0.12), (0, 0.2)], "#C8FF7A", rot=back, sides=10, tex="glow")


@S.model(tris=1800)
def GadgetGooBomb(m):
    """Glass ball of goo in an orange harness, cork on top."""
    SOLES["keep"] = False
    m.piece("Body")
    m.lathe((0, 0, 0), [(0.75, 0), (0.95, 0.12), (0.8, 0.4)], NAVY, sides=14, smooth=False, **navy_)
    m.ball((0, 0, 1.32), 1.24, "#8CFF45", detail=3, tex="goo", c2="#1CB85A", ts=0.8)
    # harness: belt and two straps
    m.lathe((0, 0, 1.12), [(1.24, 0), (1.36, 0.06), (1.36, 0.34), (1.24, 0.4)], ORG, sides=20, smooth=False, **org_)
    for a in range(0, 360, 60):
        with moved(m, rot=(0, 0, a + 30)):
            m.lathe((1.33, 0, 1.32), [(0.16, 0), (0.1, 0.12)], YEL, rot=(0, 90, 0), sides=6, smooth=False, **yel_)
    # silly face, tipped up towards the camera
    for s in (-1, 1):
        m.eye((s * 0.4, 0.98, 1.98), 0.31 if s < 0 else 0.25, look=(0.1 * s, 0.8, 0.8), iris="#8A3CF0", size=0.55)
    with moved(m, loc=(0, 1.22, 1.68), rot=(12, 0, 0)):
        m.ball((0, 0, 0), (0.34, 0.1, 0.13), "#0E5238", detail=1, tex="plain")
    # neck, cork, fuse
    m.lathe((0, 0, 2.38), [(0.62, 0), (0.72, 0.08), (0.72, 0.24), (0.58, 0.32)], NAVY, sides=12, smooth=False, **navy_)
    m.lathe((0, 0, 2.62), [(0.46, 0), (0.56, 0.38), (0.48, 0.46)], "#E2A868", sides=12, smooth=False, tex="skin", c2="#A8622E", ts=2)
    decal(m, ngon(10, 0.3), 3.1, "#F6C98C", tex="plain")
    # goo running out under the cork
    for a, L in ((20, 0.75), (165, 0.6), (280, 0.65)):
        x, y = polar(0.74, a)
        m.tube([(x * 0.8, y * 0.8, 2.78), (x * 1.02, y * 1.02, 2.66), (x * 1.25, y * 1.25, 2.66 - L * 0.6), (x * 1.42, y * 1.42, 2.66 - L)], [0.12, 0.16, 0.13, 0.17], "#C4FF5A", sides=7, tex="glow")
    for a, z, r in ((130, 2.1, 0.15), (200, 2.1, 0.2), (320, 2.0, 0.13), (250, 2.2, 0.1), (0, 1.8, 0.12)):
        d = math.sqrt(max(0, 1.24**2 - (z - 1.32) ** 2))
        m.ball(polar(d, a) + (z,), r, "#D8FF8A", detail=1, tex="glow")
    m.ball((-0.78, 0.12, 2.24), (0.24, 0.12, 0.07), "#FFFFFF", rot=(0, -40, 60), detail=1, tex="glow")


@S.model(tris=2400, res=1024)
def GadgetDecoy(m):
    """Air dancer: striped tube on a fan box, silly face, ribbons for hair and fingers."""
    m.piece("Body", joint=(0, 0, 0.9))
    chunk(m, octo(2.6, 0.5), 0, 0.95, NAVY, ch=0.15, drop=0.2, **navy_)
    for az in (0, 90, 180, 270):
        with on_wall(m, az, polar(1.31, az) + (0.44,)):
            decal(m, ngon(10, 0.32), 0, YEL, tex="plain")
            decal(m, ngon(10, 0.23), 0.02, NAVY2, tex="plain")
    m.lathe((0, 0, 0.9), [(1.0, 0), (1.05, 0.14), (0.88, 0.2)], YEL, sides=14, smooth=False, **yel_)
    # wobbly tube, one colour per section
    spine = [(0, 0, 0.95), (0.12, 0, 1.7), (0.2, 0.02, 2.45), (0.08, 0.02, 3.2), (-0.1, 0, 3.95), (-0.08, 0, 4.7)]
    for i, (a, b) in enumerate(zip(spine, spine[1:])):
        a, b = Vector(a), Vector(b)
        c, k = ((ORG, ORG2), (YEL, YEL2))[i % 2]
        m.tube([a, a.lerp(b, 0.15), a.lerp(b, 0.5), a.lerp(b, 0.85), b], [0.7, 0.8, 0.86, 0.8, 0.7], c, sides=14, curve=False, tex="cloth", c2=k, ts=1.2)
    m.lathe((0.12, 0.84, 2.75), [(0.42, 0), (0.34, 0.12)], TEAL, rot=(-90, 0, 0), sides=5, smooth=False, tex="plain")
    m.piece("Head", joint=(-0.08, 0, 4.65))
    with moved(m, loc=(-0.08, 0, 4.65)):
        m.lathe((0, 0, -0.1), [(0.68, 0), (0.95, 0.35), (1.08, 0.95), (1.02, 1.5), (0.78, 1.92), (0.35, 2.12), (0, 2.16)], ORG, sides=16, smooth=True, tex="cloth", c2=ORG2, ts=1.2)
        for s in (-1, 1):
            m.eye((s * 0.42, 0.72, 1.36), 0.43 if s < 0 else 0.35, look=(0.12 * s, 0.8, 0.75), iris="#2A6BD8", size=0.5)
        # goofy open mouth with one tooth and a tongue
        with moved(m, loc=(0, 0.98, 0.6), rot=(8, 0, 0)):
            m.ball((0, 0, 0), (0.62, 0.17, 0.32), "#6A1440", detail=2, tex="plain")
            m.ball((0.1, 0.1, -0.12), (0.34, 0.16, 0.15), "#FF7AA8", detail=1, tex="skin", c2=PINK2)
            m.box((-0.14, 0.12, 0.2), (0.26, 0.14, 0.24), "#FFFFFF", bevel=0.04, tex="plain")
        m.ball((0, 1.06, 1.02), 0.2, PINK, detail=1, tex="skin", c2=PINK2)
        for i in range(7):  # ribbon hair, lies flat enough for the camera above
            a = 128 + 284 / 6 * i  # none over the face
            c = (YEL, TEAL, PINK)[i % 3]
            d = Vector(polar(1, a) + (0,))
            t = Vector((-d.y, d.x, 0))
            with moved(m, loc=(0, 0, 1.98)):
                m.tube([d * 0.1, d * 0.5 + Vector((0, 0, 0.36)), d * 1.0 + t * 0.12 + Vector((0, 0, 0.34)), d * 1.35 - t * 0.1 + Vector((0, 0, 0.02))], [0.15, 0.17, 0.14, 0.05], c, sides=5, tex="cloth", c2=shade(c, 0.7))
    for s, nm in ((-1, "ArmL"), (1, "ArmR")):
        j = Vector((-0.1 + s * 0.62, 0, 4.1))
        m.piece(nm, joint=tuple(j))
        up = 0.75 if s < 0 else 0.35
        P = [j + Vector(v) for v in ((-s * 0.2, 0, 0), (s * 0.55, 0.05, 0.1 + up * 0.2), (s * 1.15, 0.15, up), (s * 1.8, 0.1, up * 1.1 + 0.1))]
        m.tube(P[:3], [0.36, 0.38, 0.34], YEL if s < 0 else ORG, sides=10, tex="cloth", c2=YEL2 if s < 0 else ORG2, ts=1.2)
        m.tube(P[1:], [0.3, 0.37, 0.3], ORG if s < 0 else YEL, sides=10, tex="cloth", c2=ORG2 if s < 0 else YEL2, ts=1.2)
        e = P[3]
        for k in (-1, 0, 1):
            c = (TEAL, PINK, TEAL)[k + 1]
            m.tube([e - Vector((s * 0.15, 0, 0)), e + Vector((s * 0.38, k * 0.26, 0.12)), e + Vector((s * 0.78, k * 0.46, -0.08 + 0.1 * k))], [0.16, 0.16, 0.07], c, sides=6, tex="cloth", c2=shade(c, 0.7))


@S.model(tris=2400, res=1024)
def GadgetBubbleTrap(m):
    """Bubble machine: soap tub, wheel of wands (Extra, spins round its own axle) and a few fat bubbles."""
    m.piece("Body")
    chunk(m, octo(3.2, 0.7, 2.7), 0.25, 1.35, TEAL, ch=0.25, drop=0.3, tex="skin", c2=TEAL2)
    chunk(m, octo(3.35, 0.7, 2.85), 0.55, 0.85, CREAM, ch=0.04, tex="skin", c2=CREAM2)
    for x in (-1.1, 1.1):
        for y in (-0.85, 0.85):
            m.ball((x, y, 0.28), (0.36, 0.36, 0.28), ORG, detail=1, **org_)
    # tub with soap in front
    m.lathe((0, 0.35, 1.25), [(1.0, 0), (1.12, 0.12), (1.12, 0.36), (0.94, 0.36), (0.9, 0.16)], PINK, sides=16, smooth=False, tex="skin", c2=PINK2)
    m.lathe((0, 0.35, 1.36), [(0.95, 0), (0.92, 0.12)], "#8CEBFF", sides=16, smooth=False, tex="goo", c2="#3E9CF0")
    # motor block at the back carries the wheel
    m.box((0, -0.78, 1.75), (1.35, 0.85, 1.3), ORG, bevel=0.2, **org_)
    m.lathe((-0.95, -0.75, 1.3), [(0.32, 0), (0.32, 0.75), (0.2, 0.9)], YEL, sides=10, smooth=False, **yel_)
    m.lathe((0.95, -0.75, 1.3), [(0.12, 0), (0.12, 0.6)], STEEL, sides=6, smooth=False, **steel_)
    m.ball((0.95, -0.75, 1.98), 0.23, "#FF4A4A", detail=1, tex="skin", c2=ORG2)
    with on_wall(m, 90, (0, 1.42, 0.98)):
        pass
    tilt = -52  # the axle looks forward and up, so the camera above sees the whole wheel
    hub = Vector((0, -0.28, 2.42))
    ax = Vector((0, math.sin(rad(-tilt)), math.cos(rad(-tilt))))
    m.tube([hub - ax * 0.75, hub], [0.2, 0.2], STEEL, sides=8, curve=False, **steel_)
    for x, y, z, r, c, c2 in ((-1.15, 0.95, 2.3, 0.48, "#8CF0FF", "#4F9CF4"), (1.2, 1.05, 2.0, 0.36, "#FFB4E4", "#C46CF0"), (1.42, 0.2, 2.95, 0.3, "#8CF0FF", "#4F9CF4"), (0.3, 1.1, 1.78, 0.3, "#D8FFF4", "#5CC8F0"), (-0.35, 0.95, 1.7, 0.22, "#FFB4E4", "#C46CF0")):
        m.ball((x, y, z), r, c, detail=2, tex="goo", c2=c2, ts=1.6)
        shine(m, (x - r * 0.4, y + r * 0.35, z + r * 0.72), r * 0.24)
    # soap foam joins the free bubbles to the machine
    for x, y, z, r in ((-1.0, 0.9, 1.6, 0.34), (-1.2, 0.7, 1.9, 0.26), (1.0, 0.95, 1.55, 0.3), (1.25, 0.6, 1.6, 0.34), (1.35, 0.4, 2.1, 0.3), (1.38, 0.3, 2.5, 0.24)):
        m.ball((x, y, z), r, "#F2FDFF", detail=1, tex="skin", c2="#A8DCF8")
    m.piece("Extra", joint=tuple(hub))
    with moved(m, loc=hub, rot=(tilt, 0, 0)):
        m.lathe((0, 0, -0.1), [(0.36, 0), (0.42, 0.1), (0.3, 0.32), (0, 0.38)], YEL, sides=10, smooth=True, **yel_)
        for i in range(5):
            a = 72 * i + 90
            c, c2 = ((PINK, PINK2), (ORG, ORG2), (TEAL, TEAL2), (YEL, YEL2), ("#9A6CFF", "#5A34C8"))[i]
            bar(m, polar(0.2, a) + (0.05,), polar(0.62, a) + (0.05,), 0.18, CREAM, tex="skin", c2=CREAM2)
            x, y = polar(0.95, a)
            m.torus((x, y, 0.05), 0.36, 0.1, c, sides=12, ring=5, tex="skin", c2=c2)
            m.lathe((x, y, 0.02), [(0.32, 0), (0.24, 0.1), (0, 0.15)], "#A8F4FF", sides=10, smooth=True, tex="goo", c2="#7AA8FF", ts=2)


@S.model(tris=2500, res=1024)
def GadgetSpringBox(m):
    """Jack-in-the-box, modelled popped open. Head = goo clown and its spring. Extra = lid, open 110 degrees: turn it back round X to close."""
    m.piece("Body")
    w, t = 5.0, 0.3
    hoop(m, [(rect(w, w), 0), (rect(w, w), 2.7), (rect(w - 2 * t, w - 2 * t), 2.7), (rect(w - 2 * t, w - 2 * t), 0.3), (rect(w - 2 * t, w - 2 * t), 0)], "#8A4CF0", tex="skin", c2="#5224B4")
    decal(m, rect(w - 0.5, w - 0.5), 0.35, "#2A1658", tex="plain")
    for az in (0, 90, 180, 270):
        with on_wall(m, az, polar(w / 2, az) + (1.35,)):
            decal(m, rect(3.7, 1.85), 0.02, YEL if az % 180 else TEAL, tex="skin", c2=YEL2 if az % 180 else TEAL2)
            decal(m, star(5, 0.85, 0.4, 0, -0.03), 0.05, "#FFFFFF" if az % 180 == 0 else PINK, tex="plain")
            for x in (-1.45, 1.45):
                decal(m, ngon(8, 0.24, x, 0), 0.05, "#FFFFFF", tex="plain")
    for x in (-1, 1):
        for y in (-1, 1):
            m.box((x * 2.32, y * 2.32, 1.35), (0.62, 0.62, 2.72), ORG, bevel=0.12, **org_)
            m.ball((x * 2.32, y * 2.32, 0.34), 0.34, YEL, detail=1, **yel_)
    hoop(m, [(rect(w + 0.24, w + 0.24), 2.45), (rect(w + 0.24, w + 0.24), 2.75), (rect(w - 0.8, w - 0.8), 2.75), (rect(w - 0.8, w - 0.8), 2.45)], ORG, **org_)
    # crank
    m.tube([(2.5, 0.2, 1.3), (3.05, 0.2, 1.3), (3.05, 0.2, 2.1)], [0.14, 0.14, 0.14], STEEL, sides=6, curve=False, **steel_)
    m.cyl((3.3, 0.2, 2.1), 0.22, 0.62, "#FF4A4A", rot=(0, 90, 0), sides=8, tex="skin", c2=ORG2)
    # lid
    m.piece("Extra", joint=(0, -2.5, 2.75))
    with moved(m, loc=(0, -2.5, 2.75), rot=(110, 0, 0)):
        slab_ = [(-2.6, -0.1), (2.6, -0.1), (2.6, 5.1), (-2.6, 5.1)]
        chunk(m, slab_, 0, 0.3, "#8A4CF0", ch=0.1, drop=0.12, tex="skin", c2="#5224B4")
        decal(m, inset(slab_, 0.4), 0.32, YEL, tex="skin", c2=YEL2)
        decal(m, star(5, 1.7, 0.8, 0, 2.5), 0.34, PINK, tex="plain")
        with moved(m, loc=(0, 5.0, 0), rot=(180, 0, 0)):  # inside of the lid
            decal(m, inset([(-2.6, -0.1), (2.6, -0.1), (2.6, 5.1), (-2.6, 5.1)], 0.45), 0.02, PINK, tex="skin", c2=PINK2)
            for k in range(3):
                decal(m, rect(3.9, 0.45, 0, 1.2 + 1.3 * k), 0.05, "#FFC0DC", tex="plain")
    # clown
    m.piece("Head", joint=(0, 0, 0.5))
    pts = [(0.62 * math.cos(rad(60 * i)), 0.62 * math.sin(rad(60 * i)), 0.4 + 0.115 * i) for i in range(27)]
    m.tube(pts, 0.13, STEEL, sides=5, curve=False, **steel_)
    for i in range(10):  # frilly collar
        a = 36 * i
        c, c2 = ((TEAL, TEAL2), (CREAM, CREAM2))[i % 2]
        with moved(m, rot=(0, 0, a)):
            m.ball((0.95, 0, 3.42), (0.55, 0.36, 0.2), c, rot=(0, 18, 0), detail=1, tex="skin", c2=c2)
    m.ball((0, 0, 4.55), (1.5, 1.35, 1.3), GOO, soft="b", **goo_)
    m.ball((0, 0.25, 4.0), (1.3, 1.2, 0.85), GOO, soft="b", **goo_)
    for s in (-1, 1):
        m.eye((s * 0.58, 1.02, 4.95), 0.44, iris="#D8307A", size=0.55)
        for dx, dy, dz, r in ((0, 0, 0, 0.62), (0.32, -0.3, 0.42, 0.5), (0.3, 0.35, -0.3, 0.44)):  # orange clown hair
            m.ball((s * (1.45 + dx * 0.8), -0.15 + dy, 4.95 + dz), r, ORG, soft="h" + str(s), tex="goo", c2=ORG2)
        m.ball((s * 1.0, 1.02, 4.28), (0.26, 0.14, 0.22), "#FFB03C", rot=(0, 0, -s * 25), detail=1, tex="plain")
    m.ball((0, 1.45, 4.55), 0.33, "#FF3B4E", detail=2, tex="skin", c2="#B0143C")
    shine(m, (-0.1, 1.62, 4.77), 0.09)
    with moved(m, loc=(0, 1.36, 3.92), rot=(10, 0, 0)):
        m.ball((0, 0, 0), (0.72, 0.16, 0.3), "#4A1040", detail=2, tex="plain")
        for x in (-0.4, 0, 0.4):
            m.cone((x, 0.14, 0.17), 0.15, 0.24, "#FFF3D2", rot=(180, 0, 0), sides=5, tex="bone")
    # party hat, tipped back a little so the face stays visible
    with moved(m, loc=(0.1, -0.35, 5.62), rot=(16, 8, 0)):
        m.lathe((0, 0, 0), [(0.92, 0), (0.62, 0.6)], PINK, sides=14, smooth=True, tex="skin", c2=PINK2)
        m.lathe((0, 0, 0), [(0.64, 0.58), (0.32, 1.2)], YEL, sides=14, smooth=True, **yel_)
        m.lathe((0, 0, 0), [(0.34, 1.18), (0.05, 1.75)], PINK, sides=14, smooth=True, tex="skin", c2=PINK2)
        m.lathe((0, 0, -0.08), [(1.0, 0), (1.02, 0.12), (0.9, 0.2)], CREAM, sides=14, smooth=True, tex="fur", c2=CREAM2)
        m.ball((0, 0, 1.8), 0.27, TEAL, detail=1, tex="fur", c2=TEAL2)
    for q in m.pieces["Head"]["parts"]:  # a big head on a spring is funnier
        q["ob"].data.transform(Matrix.Translation((0, 0, 0.5)) @ Matrix.Diagonal((1.24, 1.24, 1.12, 1)) @ Matrix.Translation((0, 0, -0.5)))
        if q["eye"]:
            c = q["eye"]["c"]
            q["eye"]["c"] = Vector((c.x * 1.24, c.y * 1.24, 0.5 + (c.z - 0.5) * 1.12))


@S.model(tris=2400, res=1024)
def GadgetPartyBall(m):
    """Mirror ball on a little stage stand. Head = the ball, spin it round Z."""
    m.piece("Body")
    m.lathe((0, 0, 0), [(1.5, 0), (1.55, 0.2), (1.35, 0.42), (0.6, 0.55)], NAVY, sides=16, smooth=False, **navy_)
    for i in range(8):
        x, y = polar(1.17, 45 * i)
        m.ball((x, y, 0.48), 0.17, (YEL, PINK, TEAL, "#8CFF45")[i % 4], detail=1, tex="glow")
    m.lathe((0, 0, 0.5), [(0.36, 0), (0.24, 0.3), (0.42, 0.55)], YEL, sides=10, smooth=False, **yel_)
    # fork that holds the ball left and right
    for s in (-1, 1):
        m.tube([(0, 0, 0.8), (s * 1.0, 0, 0.92), (s * 1.6, 0, 1.55), (s * 1.62, 0, 2.5)], [0.2, 0.19, 0.18, 0.18], YEL, sides=8, **yel_)
        m.ball((s * 1.58, 0, 2.55), 0.25, ORG, detail=1, **org_)
    c = Vector((0, 0, 2.55))
    R = 1.36
    m.piece("Head", joint=tuple(c))
    m.ball(c, R - 0.06, "#3A2A78", detail=2, tex="plain")
    pal = [("#F4F8FF", "#A8C4F4"), ("#7CE8FF", "#3A8CF0"), ("#FF8AD8", "#C43CC0"), ("#FFE27A", "#FF9A3C"), ("#C49AFF", "#7440E0")]
    rnd = random.Random(8)
    groups = {i: bmesh.new() for i in range(5)}
    rows = [(-72, -52, 8), (-52, -31, 12), (-31, -10, 16), (-10, 11, 16), (11, 32, 16), (32, 53, 12), (53, 74, 8)]
    for lo, hi, n in rows:
        for i in range(n):
            g = 1.6 / math.cos(rad((lo + hi) / 2))
            a0, a1 = 360 * i / n + g, 360 * (i + 1) / n - g
            k = rnd.choice([0, 0, 0, 1, 1, 2, 3, 4])
            q = [c + Vector((math.cos(rad(la)) * math.cos(rad(lo_)), math.cos(rad(la)) * math.sin(rad(lo_)), math.sin(rad(la)))) * R for lo_, la in ((a0, lo + 1.5), (a1, lo + 1.5), (a1, hi - 1.5), (a0, hi - 1.5))]
            a, b = [[groups[k].verts.new(c + (v - c) * f) for v in q] for f in (0.93, 1.0)]
            groups[k].faces.new(a[::-1])
            groups[k].faces.new(b)
            for j in range(4):
                groups[k].faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]))
    for k, bm in groups.items():
        m._add(bm, (0, 0, 0), (0, 0, 0), pal[k][0], smooth=False, tex="crystal", c2=pal[k][1], ts=1.6)
    m.lathe(c, [(0.42, 1.2), (0.36, 1.45), (0.16, 1.56)], YEL, sides=10, smooth=False, **yel_)
    # sparkles on the top
    for a, l, r in ((50, 48, 0.3), (190, 40, 0.22), (300, 55, 0.18)):
        with moved(m, loc=c, rot=(0, 0, a)):
            with moved(m, rot=(0, 90 - l, 0)):
                loft(m, [(star(4, r, r * 0.25), R - 0.1), (star(4, r, r * 0.25), R + 0.04)], "#FFFFFF", tex="glow")


S.run()
