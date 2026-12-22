"""Parkour gear for every planet: neutral, almost white, with dark arrows. The game multiplies it with planet colours.

Sizes, origins and directions: PARKOUR.md, "Models". Everything that throws or carries you points to +Y."""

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


S = kit.Set("parkour")
WHITE, WHITE2 = "#E8EBF2", "#CFD4E0"  # main surface: comes out nearly white, the game multiplies it
LIGHT_, LIGHT2 = "#F4F6FA", "#D4D8E2"  # raised trims
MID, MID2 = "#A3A9BA", "#7C8296"  # frames, sides
DARK, DARK2 = "#4A4E60", "#34384A"  # arrows, gaps, rubber
base_ = dict(tex="stone", c2=WHITE2, ts=1.1)
trim_ = dict(tex="skin", c2=LIGHT2, ts=1.4)
mid_ = dict(tex="metal", c2=MID2, ts=1.5)
dark_ = dict(tex="metal", c2=DARK2, ts=1.5)
paint_ = dict(tex="skin", c2=DARK2, ts=2.0)


def even():
    LIGHT["h"] = 0.01


def bolts(m, pts, z, r=0.34, h=0.16):
    for x, y in pts:
        m.lathe((x, y, z - 0.02), [(r, 0), (r * 0.7, h)], MID, sides=6, smooth=False, **mid_)


@S.model(tris=500)
def ParkZipPost(m):
    """Mast with a wheel. The cable sits in the groove at z = 9."""
    even()
    m.piece("Body")
    chunk(m, octo(4.4, 1.2), 0, 0.9, WHITE, ch=0.35, drop=0.35, **base_)
    chunk(m, octo(2.6, 0.7), 0.85, 1.7, MID, ch=0.3, drop=0.3, **mid_)
    for z0, z1, c, kw in ((1.6, 3.6, LIGHT_, trim_), (3.6, 4.6, DARK, dark_), (4.6, 6.4, LIGHT_, trim_), (6.4, 7.2, DARK, dark_)):
        chunk(m, octo(1.7, 0.45), z0, z1, c, ch=0.02, **kw)
    # fork that carries the wheel, seen from above as a bright bracket
    for s in (-1, 1):
        chunk(m, rect(0.5, 2.6, s * 1.05), 7.1, 9.6, LIGHT_, ch=0.12, drop=0.2, **trim_)
    chunk(m, octo(2.6, 0.5, 2.6), 6.9, 7.5, MID, ch=0.1, **mid_)
    m.lathe((0, 0, 8.7), [(1.25, -0.42), (0.85, -0.12), (0.85, 0.12), (1.25, 0.42)], WHITE, rot=(0, 90, 0), sides=12, smooth=False, tex="metal", c2=WHITE2, ts=2)
    for s in (-1, 1):
        m.cyl((s * 1.42, 0, 8.7), 0.5, 0.3, DARK, rot=(0, 90, 0), sides=8, smooth=False, **dark_)
    # arrow plate on top of the fork points down the line
    for s in (-1, 1):
        decal(m, chevron(s * 1.05, 0.1, 0.42, 0.5, 0.35), 9.64, DARK, **paint_)
    for a in range(4):
        with moved(m, rot=(0, 0, 90 * a)):
            decal(m, chevron(0, 1.72, 1.3, 0.35, 0.32), 0.95, DARK, **paint_)


@S.model(tris=480)
def ParkZipHandle(m):
    """Trolley and bar. The cable runs along Y through the wheels at z = 3, hands go on the bar at z = 0.35."""
    even()
    m.piece("Body")
    m.cyl((0, 0, 0.35), 0.35, 3.6, WHITE, rot=(0, 90, 0), sides=8, smooth=False, tex="metal", c2=WHITE2, ts=1.5)
    for s in (-1, 1):
        m.cyl((s * 1.25, 0, 0.35), 0.46, 0.9, DARK, rot=(0, 90, 0), sides=8, smooth=False, tex="stripes", c2="#6A6F84", ts=4)
        m.box((s * 1.9, 0, 0.42), (0.3, 0.85, 0.85), LIGHT_, bevel=0.14, **trim_)
        bar(m, (s * 0.5, 0, 0.4), (0, 0, 2.2), 0.4, MID, c2=MID2)
    m.box((0, 0, 2.55), (1.0, 2.2, 1.1), WHITE, bevel=0.2, **base_)
    for s in (-1, 1):
        m.cyl((0, s * 0.6, 3.0), 0.55, 1.2, MID, rot=(0, 90, 0), sides=8, smooth=False, **mid_)
    chunk(m, octo(1.3, 0.3, 2.6), 3.3, 3.8, LIGHT_, ch=0.15, **trim_)
    decal(m, chevron(0, 0.15, 0.9, 0.6, 0.4), 3.84, DARK, **paint_)


@S.model(tris=250)
def ParkRailPost(m):
    """Stand of a grind rail. The rail rests in the cradle at z = 3."""
    even()
    m.piece("Body")
    chunk(m, octo(3.2, 0.9), 0, 0.7, WHITE, ch=0.3, drop=0.3, **base_)
    loft(m, [(octo(1.8, 0.5), 0.65), (octo(1.1, 0.3), 1.3), (octo(1.1, 0.3), 2.2), (octo(1.7, 0.4, 1.9), 2.75)], MID, **mid_)
    chunk(m, octo(1.9, 0.4, 2.0), 2.7, 3.0, DARK, ch=0.05, **dark_)
    for s in (-1, 1):
        chunk(m, rect(1.5, 0.4, 0, s * 0.85), 2.7, 3.45, LIGHT_, ch=0.1, **trim_)
    bolts(m, [(sx * 1.05, sy * 1.05) for sx in (-1, 1) for sy in (-1, 1)], 0.7, 0.24, 0.14)


@S.model(tris=300)
def ParkRail(m):
    """Grind rail, 16 long on X, ends identical and open to the next piece. Top at z = 1."""
    even()
    m.piece("Body")
    prof = [(-0.75, 0.0), (0.75, 0.0), (0.75, 0.5), (0.45, 1.0), (-0.45, 1.0), (-0.75, 0.5)]  # y, z
    bm = bmesh.new()
    a, b = [[bm.verts.new((x, y, z)) for y, z in prof] for x in (-8, 8)]
    for i in range(6):
        bm.faces.new((a[i], a[(i + 1) % 6], b[(i + 1) % 6], b[i]))
    bm.faces.new(a)
    bm.faces.new(b)
    m._add(bm, (0, 0, 0), (0, 0, 0), WHITE, smooth=False, tex="metal", c2=WHITE2, ts=2)
    # bright spine and arrows both ways: you can grind in either direction
    decal(m, rect(16, 0.22), 1.03, LIGHT_, tex="plain", c2=LIGHT2)
    for k in (1, 3, 5, 7):
        for s in (-1, 1):
            decal(m, chevron(s * k, 0, 0.86, 0.5, 0.4, 0 if s > 0 else 180), 1.06, DARK, **paint_)
    for x in (-4, 4):
        for s in (-1, 1):
            chunk(m, rect(1.1, 0.24, x, s * 0.8), 0.04, 0.46, MID, ch=0.06, **mid_)


@S.model(tris=450)
def ParkBar(m):
    """Swing bar, 10 long on X, axis at z = 0.7. Stretch it on X to fit."""
    even()
    m.piece("Body")
    m.cyl((0, 0, 0.7), 0.4, 9.2, LIGHT_, rot=(0, 90, 0), sides=8, smooth=False, tex="metal", c2=LIGHT2, ts=2)
    for x in (-3.1, -1.55, 0, 1.55, 3.1):
        m.cyl((x, 0, 0.7), 0.5, 0.7, DARK, rot=(0, 90, 0), sides=8, smooth=False, bevel=0.1, **dark_)
    for s in (-1, 1):
        m.lathe((s * 4.1, 0, 0.7), [(0.5, 0), (0.7, 0.25), (0.7, 0.75), (0.5, 0.9)], WHITE, rot=(0, 90 * s, 0), sides=8, smooth=False, tex="metal", c2=WHITE2, ts=2)


@S.model(tris=500, res=1024)
def ParkWall(m):
    """Wall-run slab, 16 long on X, 14 high, 2 thick, ends open to the next one. Same on both sides."""
    even()
    m.piece("Body")

    def slab(z0, z1, d, color, ch=0.0, **kw):
        lv = [(rect(16, d), z0), (rect(16, d), z1 - ch)] + ([(rect(16, d - 2 * ch), z1)] if ch else [])
        loft(m, lv, color, **kw)

    slab(0, 1.4, 2.0, MID, 0.12, **mid_)
    slab(1.2, 12.9, 1.6, WHITE, **base_)
    slab(12.8, 14.0, 2.0, LIGHT_, 0.2, **trim_)
    decal(m, rect(16, 0.5), 14.03, DARK, **paint_)
    for az, s in ((90, 1), (-90, -1)):
        with on_wall(m, az, (0, s * 0.83, 0)):
            # running lane: band, chevrons up and along
            decal(m, rect(16, 0.35, 0, 3.6), 0, DARK, **paint_)
            decal(m, rect(16, 0.35, 0, 10.6), 0, DARK, **paint_)
            for x in (-6, -2, 2, 6):
                decal(m, chevron(x, 7.1, 3.0, 1.7, 1.15), 0.02, DARK, **paint_)
                decal(m, rect(2.6, 0.7, x, 11.75), 0, MID, **mid_)
                decal(m, rect(2.6, 0.7, x, 2.45), 0, MID, **mid_)
    # posts between the arrows, every 4 studs; half a post at each end hides the joint of two walls
    for s in (-1, 1):
        for x in (-7.85, 7.85):
            m.box((x, s * 0.85, 7.1), (0.3, 0.4, 11.4), LIGHT_, bevel=0, **trim_)
        for x in (-4, 0, 4):
            m.box((x, s * 0.9, 7.1), (0.5, 0.5, 5.2), LIGHT_, bevel=0.14, **trim_)


@S.model(tris=600)
def ParkNet(m):
    """Climbing net, 8 wide, 12 high, rope every 2 studs: repeats on X and upwards."""
    even()
    m.piece("Body")
    rope = dict(tex="cloth", c2=WHITE2, ts=3, smooth=False)
    for x in (-3, -1, 1, 3):
        m.tube([(x, 0, 0), (x, 0, 12)], [0.24, 0.24], WHITE, sides=4, curve=False, **rope)
    for z in (1, 3, 5, 7, 9, 11):
        m.tube([(-4, 0, z), (4, 0, z)], [0.26, 0.26], LIGHT_, sides=4, curve=False, tex="cloth", c2=LIGHT2, ts=3, smooth=False)
        for x in (-3, -1, 1, 3):
            m.lathe((x, 0, z), [(0, -0.5), (0.5, 0), (0, 0.5)], MID, rot=(90, 0, 0), sides=4, smooth=False, tex="cloth", c2=MID2, ts=3)


@S.model(tris=800, res=1024)
def ParkFan(m):
    """Updraft fan, 10 x 10 x 2.4. Extra = the rotor, spin it around Z."""
    even()
    m.piece("Body")
    o = ngon(16, 5.0, turn=11.25)
    hoop(m, [(o, 0), (o, 1.7), (ngon(16, 4.75, turn=11.25), 2.2), (ngon(16, 3.35, turn=11.25), 2.2), (ngon(16, 3.2, turn=11.25), 0.35), (ngon(16, 3.2, turn=11.25), 0)], WHITE, **base_)
    decal(m, ngon(16, 3.25, turn=11.25), 0.36, DARK, **dark_)
    for i in range(8):  # fat outward arrows on the rim
        a = 45 * i
        decal(m, chevron(*polar(4.0, a), 2.0, 0.55, 0.5, a), 2.23, DARK, **paint_)
    for i in range(4):  # corner feet
        with moved(m, rot=(0, 0, 45 + 90 * i)):
            m.box((4.85, 0, 0.6), (1.1, 2.4, 1.2), MID, bevel=0.2, **mid_)
    m.piece("Extra", joint=(0, 0, 0.9))
    for i in range(5):
        with moved(m, rot=(0, 0, 72 * i), loc=(0, 0, 1.0)):
            with moved(m, rot=(22, 0, 0)):
                chunk(m, [(0.4, -0.45), (2.9, -1.1), (3.05, 0.5), (2.4, 1.15), (0.4, 0.55)], -0.12, 0.14, LIGHT_, ch=0.08, **trim_)
    m.lathe((0, 0, 0.45), [(0.95, 0), (1.1, 0.5), (0.95, 1.1), (0.4, 1.4)], MID, sides=10, smooth=False, **mid_)
    decal(m, ngon(8, 0.32), 1.88, LIGHT_, **trim_)


@S.model(tris=900, res=1024)
def ParkRing(m):
    """Boost hoop, flies you out along +Y. Centre at z = 6, hole radius 4."""
    even()
    m.piece("Body")

    def ring_at(r, y):
        return [(math.cos(rad(22.5 * i)) * r, y, 6 + math.sin(rad(22.5 * i)) * r) for i in range(16)]

    def spin(loop, color, **kw):
        bm = bmesh.new()
        rows = [[bm.verts.new(p) for p in ring_at(r, y)] for r, y in loop]
        for a, b in zip(rows, rows[1:] + rows[:1]):
            for i in range(16):
                bm.faces.new((a[i], a[(i + 1) % 16], b[(i + 1) % 16], b[i]))
        m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)

    spin([(4.0, -1.5), (4.9, -1.7), (5.5, -1.2), (5.5, 1.0), (5.0, 1.5), (4.0, 1.3)], WHITE, **base_)
    spin([(5.3, -1.95), (5.9, -1.75), (5.9, -1.0), (5.3, -0.9)], MID, **mid_)
    # arrows on the outside, so the camera above sees where the hoop throws you
    for i in range(12):
        with moved(m, loc=(0, 0, 6)):
            with moved(m, rot=(0, 30 * i + 15, 0)):
                chunk(m, chevron(0, 0.45, 2.1, 1.0, 0.75), 5.2, 5.68, DARK, ch=0.06, **paint_)
    # fins sweep forward like a jet
    for a in (-50, 0, 50):
        with moved(m, loc=(0, 0, 6)):
            with moved(m, rot=(0, a, 0)):
                m.plate((0, 0, 0), [(-1.6, 5.2), (0.9, 5.2), (2.6, 6.9), (0.4, 6.5)], 0.6, LIGHT_, rot=(0, 0, 90), **trim_)


@S.model(tris=300, res=1024)
def ParkRamp(m):
    """Slope 12 wide on X, 16 long on Y, low edge at -Y, top edge 8 high at +Y. Solid."""
    even()
    m.piece("Body")

    def wedge(x0, x1, y0, y1, lift, color, **kw):
        f = lambda y: (y + 8) / 2
        bm = bmesh.new()
        a, b = [[bm.verts.new((x, y, z)) for y, z in ((y0, 0), (y1, 0), (y1, f(y1) + lift), (y0, max(f(y0) + lift, 0.02)))] for x in (x0, x1)]
        for i in range(4):
            bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
        bm.faces.new(a)
        bm.faces.new(b)
        m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)

    wedge(-5.2, 5.2, -8, 7.9, 0, WHITE, **base_)
    for s in (-1, 1):
        wedge(min(s * 5.1, s * 6), max(s * 5.1, s * 6), -8, 8, 0.3, LIGHT_, **trim_)
    slope = math.degrees(math.atan2(8, 16))
    n = math.hypot(8, 16)
    with moved(m, loc=(0, 0, 4), rot=(slope, 0, 0)):
        for k in range(4):
            decal(m, chevron(0, (k - 1.5) * n / 4.3, 7.6, 2.6, 1.6), 0.05, DARK, **paint_)
    with on_wall(m, 90, (0, 7.92, 0)):
        for z in (2.2, 5.4):
            decal(m, rect(9, 2.0, 0, z), 0, MID, **mid_)
    for s in (-1, 1):  # tyre-like ribs on the flanks
        with on_wall(m, 0 if s > 0 else 180, (s * 6.02, 0, 0)):
            q = [(s * a, b) for a, b in ((-2.5, 0.5), (6.8, 0.5), (6.8, 5.6))]
            decal(m, q, 0, MID, **mid_)


def deck(m, poly, top, rimw, depth, belly):
    """Shared look of the moving platforms: bright rim, stone middle, dark keel."""
    loft(m, [(inset(poly, belly), top - depth), (inset(poly, belly * 0.35), top - depth * 0.55)], DARK, **dark_)
    chunk(m, inset(poly, 0.25), top - depth * 0.6, top - 0.75, MID, ch=0.0, **mid_)
    chunk(m, poly, top - 0.95, top, LIGHT_, ch=0.28, drop=0.28, **trim_)
    decal(m, inset(poly, rimw), top + 0.03, DARK, **paint_)
    decal(m, inset(poly, rimw + 0.28), top + 0.06, WHITE, **base_)


@S.model(tris=450, res=1024)
def ParkSlab(m):
    """Long bridge slab, 22 x 12, top at z = 3."""
    even()
    m.piece("Body")
    p = octo(22, 1.6, 12)
    deck(m, p, 3.0, 0.95, 3.0, 1.8)
    for x in (-5.5, 0, 5.5):
        decal(m, rect(0.28, 9.6, x), 3.09, DARK, **paint_)
    for x in (-8.1, -2.75, 2.75, 8.1):
        decal(m, turned(rect(2.2, 2.2), 45, x), 3.09, MID, **mid_)
        decal(m, turned(rect(1.2, 1.2), 45, x), 3.12, LIGHT_, **trim_)
    for s in (-1, 1):
        for x in (-7, 0, 7):
            m.box((x, s * 5.75, 1.7), (2.4, 0.7, 1.5), LIGHT_, bevel=0.2, **trim_)


@S.model(tris=620, res=1024)
def ParkLift(m):
    """Lift, 12 x 12, top at z = 3, up and down arrows."""
    even()
    m.piece("Body")
    p = octo(12, 1.6)
    deck(m, p, 3.0, 0.95, 3.0, 2.2)
    decal(m, chevron(0, 2.75, 5.6, 1.9, 1.3, 90), 3.09, DARK, **paint_)
    decal(m, chevron(0, -2.75, 5.6, 1.9, 1.3, 270), 3.09, DARK, **paint_)
    decal(m, rect(4.4, 0.7), 3.09, MID, **mid_)
    for i in range(4):  # guide wheels say: this one rides up and down
        with moved(m, rot=(0, 0, 90 * i)):
            m.box((0, 5.85, 1.5), (3.6, 0.6, 2.0), MID, bevel=0.15, **mid_)
            for s in (-1, 1):
                m.cyl((s * 1.0, 6.1, 1.5), 0.75, 0.5, DARK, rot=(0, 90, 0), sides=8, smooth=False, **dark_)


@S.model(tris=600, res=1024)
def ParkOrbit(m):
    """Round platform that circles a point, 12 across, top at z = 3."""
    even()
    m.piece("Body")
    p = ngon(16, 6, turn=11.25)
    deck(m, p, 3.0, 0.85, 3.0, 2.4)
    for k in range(3):  # three curved arrows chase each other counter-clockwise
        a0 = 120 * k
        pts = [polar(3.3, a0 + t) for t in (0, 18, 36, 54, 70)]
        ribbon(m, pts, [0.95] * 5, 3.09, DARK, **paint_)
        decal(m, [polar(4.55, a0 + 66), polar(3.45, a0 + 96), polar(2.05, a0 + 66)], 3.1, DARK, **paint_)
    decal(m, ngon(12, 1.3), 3.09, MID, **mid_)
    decal(m, ngon(12, 0.75), 3.12, LIGHT_, **trim_)
    for k in range(6):
        with moved(m, rot=(0, 0, 60 * k + 30)):
            m.lathe((5.75, 0, 1.4), [(0.75, 0), (0.55, 0.45)], LIGHT_, rot=(0, 90, 0), sides=6, smooth=False, **trim_)


S.run()
