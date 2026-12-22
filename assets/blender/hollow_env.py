"""Haunted Hollow world kit: a cartoon graveyard at dusk. The ground is a dusky violet, platform tops are
pale lavender, cream or gold, so the pink, lime, teal and orange monsters pop against both."""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Vector

import kit
from kit import shade

S = kit.Set("hollow_env")

SLATE, SLATE2 = "#7E76B8", "#43379A"
PALE, PALE2 = "#C6BCE8", "#8A78D2"
BONE, BONE2 = "#FFEFCF", "#DDA468"
MOSS, MOSS2 = "#9CC53A", "#23906C"
WOOD, WOOD2 = "#C9794A", "#7C2A5E"
PUMP, PUMP2 = "#FF8B22", "#C42C2A"
CANDLE, FLAME = "#FFD34A", "#FFF0A0"
GOLD, GOLD2 = "#FFC338", "#D9702A"


# ------------------------------------------------------------------ flat shapes
def rad(a):
    return math.radians(a)


def ccw(pts):
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    return pts if a > 0 else pts[::-1]


def offset(pts, d):
    """Grow (d > 0) or shrink a counter-clockwise outline, corners stay mitred."""
    out, n = [], len(pts)
    for i in range(n):
        a, b, c = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        e, f = (b - a).normalized(), (c - b).normalized()
        n1, n2 = Vector((e.y, -e.x)), Vector((f.y, -f.x))
        k = (n1 + n2) / max(0.45, 1 + n1.dot(n2))
        out.append((b.x + k.x * d, b.y + k.y * d))
    return out


def clip(pts, p, n):
    """Part of a polygon on the far side of the line through p with normal n is cut away."""
    out = []
    for a, b in zip(pts, pts[1:] + pts[:1]):
        da = (a[0] - p[0]) * n[0] + (a[1] - p[1]) * n[1]
        db = (b[0] - p[0]) * n[0] + (b[1] - p[1]) * n[1]
        if da <= 0:
            out.append(a)
        if da * db < 0:
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def within(pts, shape):
    """Polygon pts cut down to a convex counter-clockwise shape."""
    for a, b in zip(shape, shape[1:] + shape[:1]):
        if len(pts) < 3:
            return []
        pts = clip(pts, a, (b[1] - a[1], a[0] - b[0]))
    return pts


def cells(seeds, bounds, reach=99):
    """Voronoi cells of the seeds inside a bounding polygon: cobbles and broken slabs."""
    out = []
    for i, s in enumerate(seeds):
        c = list(bounds)
        for j, q in enumerate(seeds):
            if i != j and math.dist(s, q) < reach and len(c) > 2:
                c = clip(c, ((s[0] + q[0]) / 2, (s[1] + q[1]) / 2), (q[0] - s[0], q[1] - s[1]))
        # drop hair-thin edges, they cost triangles and show nothing
        c = [p for k, p in enumerate(c) if math.dist(p, c[k - 1]) > 0.22]
        out.append(c)
    return out


def square(w, d=None, cut=0.0, x=0.0, y=0.0):
    """Rectangle outline with cut-off corners."""
    a, b, c = w / 2, (d or w) / 2, cut
    p = [(a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b), (a - c, -b), (a, -b + c)] if c else [(a, b), (-a, b), (-a, -b), (a, -b)]
    return [(x + u, y + v) for u, v in p]


def star(r, n=5, k=0.45, turn=90):
    return [((r if i % 2 == 0 else r * k) * math.cos(rad(turn + 180 * i / n)), (r if i % 2 == 0 else r * k) * math.sin(rad(turn + 180 * i / n))) for i in range(2 * n)]


def moon(r, turn=0, n=8, fat=0.5, inner=0.8):
    """Crescent outline, horns pointing along turn. fat = how far the bite circle sits off centre."""
    k = (1 - inner**2 + fat**2) / (2 * fat)  # where the two circles meet
    a, b = math.degrees(math.acos(k)), math.degrees(math.atan2(math.sqrt(1 - k * k), k - fat))
    p = [(r * math.cos(rad(a + (360 - 2 * a) * i / (n - 1))), r * math.sin(rad(a + (360 - 2 * a) * i / (n - 1)))) for i in range(n)]
    p += [(r * (fat + inner * math.cos(rad(t))), r * inner * math.sin(rad(t))) for t in (360 - b - (360 - 2 * b) * i / (n - 2) for i in range(1, n - 2))]
    c, s = math.cos(rad(turn)), math.sin(rad(turn))
    return ccw([(x * c - y * s, x * s + y * c) for x, y in p])


def arch(w, h, n=3, sharp=0.55):
    """Gothic window outline standing on y = 0."""
    a, k = w / 2, h - w * (0.5 + sharp)
    r = [(a * math.cos(rad(90 * i / n)) ** 0.8 if i < n else 0, k + (h - k) * math.sin(rad(90 * i / n))) for i in range(n + 1)]
    return ccw([(-a, 0), (a, 0)] + r + [(-x, y) for x, y in r[-2::-1]])


def loop(n, r, wob=0.0, seed=1, x=0.0, y=0.0, sq=1.0, turn=0.0):
    """Uneven round blob outline."""
    g = random.Random(seed)
    return [(x + r * (1 + g.uniform(-wob, wob)) * math.cos(rad(turn + 360 * i / n)), y + sq * r * (1 + g.uniform(-wob, wob)) * math.sin(rad(turn + 360 * i / n))) for i in range(n)]


# ------------------------------------------------------------------ solids
def slab(m, pts, z0, z1, color, bevel=0.0, foot=0.0, drop=None, belt=None, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Outline (x, y) pulled up from z0 to a level top at z1. bevel = chamfered top edge, foot = how much wider
    the bottom is, drop = list of bottom heights per corner (moss drips), belt = height of an extra ring of corners
    (a wall whose corners are all buried in other shapes is thrown away by the kit, the belt keeps it)."""
    pts = ccw(list(pts))
    bm = bmesh.new()
    low = offset(pts, foot) if foot else pts
    rows = [[bm.verts.new((p[0], p[1], drop[i] if drop else z0)) for i, p in enumerate(low)]]
    if belt:
        rows.append([bm.verts.new((*p, belt)) for p in pts])
    if bevel:
        rows.append([bm.verts.new((*p, z1 - bevel)) for p in pts])
        rows.append([bm.verts.new((*p, z1)) for p in offset(pts, -bevel)])
    else:
        rows.append([bm.verts.new((*p, z1)) for p in pts])
    n = len(pts)
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def sheet(m, polys, color, up=(0, 0, 1), sink=0.12, **kw):
    """Loose faces with no sides, for painted-on detail: cobbles, letters, emblems. polys = lists of 3D points.
    Each has a twin sunk into the solid below: the kit removes it, but needs it to tell inside from outside."""
    bm, u = bmesh.new(), Vector(up).normalized()
    for p in polys:
        for d in (0, sink):
            if len(p) > 2:
                f = bm.faces.new([bm.verts.new(Vector(q) - u * d) for q in p])
                f.normal_update()  # without it concave outlines are cut up wrongly
                if len(p) > 4:
                    bmesh.ops.triangulate(bm, faces=[f])
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    for f in me.polygons:
        if f.normal.dot(u) < 0:
            f.flip()
    me.update()
    return m


def decal(m, polys, z, color, **kw):
    """Level sheet: 2D outlines painted on a top at height z."""
    return sheet(m, [[(x, y, z) for x, y in p] for p in polys if len(p) > 2], color, **kw)


def basis(o, out, roll=0.0):
    """Origin, right, up of a surface looking along out."""
    f = Vector(out).normalized()
    r = Vector((0, 0, 1)).cross(f).normalized()
    u = f.cross(r).normalized()
    c, s = math.cos(rad(roll)), math.sin(rad(roll))
    return Vector(o), r * c + u * s, u * c - r * s, f


def mural(m, polys, o, out, color, push=0.04, roll=0.0, **kw):
    """Sheet on a wall at o facing out."""
    p0, r, u, f = basis(o, out, roll)
    return sheet(m, [[p0 + r * x + u * y + f * push for x, y in p] for p in polys], color, up=out, **kw)


def relief(m, pts, o, out, depth, color, sink=0.3, roll=0.0, shrink=1.0, **kw):
    """Outline standing out of a wall at o by depth."""
    p0, r, u, f = basis(o, out, roll)
    bm = bmesh.new()
    pts = ccw(list(pts))
    a = [bm.verts.new(p0 + r * x + u * y - f * sink) for x, y in pts]
    b = [bm.verts.new(p0 + r * x * shrink + u * y * shrink + f * depth) for x, y in pts]
    n = len(pts)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


# ------------------------------------------------------------------ graveyard bits
def moss(m, edge, z, depth=1.4, n=9, seed=1, low=1.2, thick=0.07, out=0.14, color=MOSS, c2=MOSS2, **kw):
    """Moss creeping over the rim of a top at height z. edge = points along the rim, counter-clockwise;
    the pad bulges inwards by depth and drips down the side by up to low."""
    g, e = random.Random(seed), [Vector(p) for p in edge]
    runs = [(b - a).length for a, b in zip(e, e[1:])]
    walk = []
    for i in range(n):
        t, k = i / (n - 1) * sum(runs), 0
        while k < len(runs) - 1 and t > runs[k]:
            t, k = t - runs[k], k + 1
        walk.append(e[k] + (e[k + 1] - e[k]).normalized() * t)
    outer, inner, drop = [], [], []
    for i, p in enumerate(walk):
        d = (walk[min(i + 1, n - 1)] - walk[max(i - 1, 0)]).normalized()
        nr, side = Vector((d.y, -d.x)), math.sin(math.pi * (0.1 + 0.8 * i / (n - 1)))
        outer.append(p + nr * out)
        drop.append(z - low * side * ((0.3, 1.0, 0.45, 0.8)[i % 4]) * g.uniform(0.8, 1.1))
        if 0 < i < n - 1:
            inner.append(p - nr * depth * side * ((1.0, 0.78)[i % 2]) * g.uniform(0.85, 1.1))
    kw.setdefault("ts", 1.4)
    return slab(m, outer + inner[::-1], 0, z + thick, color, bevel=0.06, drop=drop + [z - 0.25] * len(inner), tex="fur", c2=c2, **kw)


def shoulder(m, loc, arc, thick, rot=(0, 0, 0), deep=0.8, seed=1, color=MOSS, c2=MOSS2):
    """Moss cap over the top edge of an upright slab: arc = (x, z) points along its rim from left to right."""
    g, n = random.Random(seed), len(arc)
    top = [Vector(p) for p in arc]
    low = []
    for i in range(1, n - 1):
        d = (top[i + 1] - top[i - 1]).normalized()
        low.append(top[i] + Vector((d.y, -d.x)) * deep * ((1.0, 0.45)[i % 2]) * g.uniform(0.85, 1.15))
    pts = [(p.x, p.y) for p in top + low[::-1]]
    bm = bmesh.new()
    a, b = [bm.verts.new((x, -thick / 2, z)) for x, z in pts], [bm.verts.new((x, thick / 2, z)) for x, z in pts]
    for i in range(len(pts)):
        k = (i + 1) % len(pts)
        bm.faces.new((a[i], a[k], b[k], b[i]))
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    return m._add(bm, loc, rot, color, tex="fur", c2=c2, ts=1.4, smooth=False)


def candle(m, loc, r, h, sides=7, wax=BONE, flame=1.0, drips=2, lean=(0, 0)):
    """Fat melted candle with a teardrop flame."""
    x, y, z = loc
    rot = (lean[0], lean[1], 0)
    m.lathe(loc, [(r * 1.25, 0), (r * 1.0, h * 0.18), (r * 0.92, h * 0.85), (r * 1.04, h * 0.95), (r * 0.7, h)], wax, rot=rot, sides=sides, tex="skin", c2="#F0B26A")
    top = Vector((x + math.sin(rad(lean[1])) * h, y - math.sin(rad(lean[0])) * h, z + h * math.cos(rad(math.hypot(*lean)))))
    m.lathe(top, [(0, -0.05), (r * 0.5 * flame, r * 0.55 * flame), (r * 0.36 * flame, r * 1.1 * flame), (0, r * 2.2 * flame)], CANDLE, sides=5, tex="glow", smooth=True)
    for i in range(drips):
        a = rad(40 + 170 * i)
        q = Vector((math.cos(a) * r * 0.95, math.sin(a) * r * 0.95, 0))
        m.lathe(Vector((x, y, z + h * (0.74 - 0.18 * i))) + q, [(0, -h * 0.2), (r * 0.3, -h * 0.06), (r * 0.2, h * 0.16), (0, h * 0.2)], wax, sides=5, tex="skin", c2="#F0B26A")
    return m


def pumpkin(m, loc, r, prof, color, c2, ribs=8, per=2, deep=0.12, rot=(0, 0, 0), turn=0.0, **kw):
    """Ribbed gourd: prof = (radius factor, z) from the bottom up, per = corners per rib (2 = simple, 4 = round)."""
    bm = bmesh.new()
    n, rows = ribs * per, []
    for k, z in prof:
        if k < 1e-3:
            rows.append([bm.verts.new((0, 0, z))])
            continue
        ring = []
        for i in range(n):
            t = (i % per) / per
            groove = 1 - deep * (1 - math.sin(math.pi * t) ** 0.7)
            a = rad(turn) + 2 * math.pi * i / n
            ring.append(bm.verts.new((r * k * groove * math.cos(a), r * k * groove * math.sin(a), z)))
        rows.append(ring)
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            q = list(dict.fromkeys([a[i % len(a)], a[(i + 1) % n % len(a)], b[(i + 1) % n % len(b)], b[i % len(b)]]))
            bm.faces.new(q)
    for ring in (rows[0], rows[-1]):
        if len(ring) > 2:
            bm.faces.new(ring)
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    kw.setdefault("tex", "wood")
    m._add(bm, loc, rot, color, c2=c2, **kw)


def rim(r, k, ribs, per, deep, turn=0.0):
    """Outline of one ring of pumpkin(), so a cut face can match it."""
    out = []
    for i in range(ribs * per):
        t = (i % per) / per
        g = 1 - deep * (1 - math.sin(math.pi * t) ** 0.7)
        a = rad(turn) + 2 * math.pi * i / (ribs * per)
        out.append((r * k * g * math.cos(a), r * k * g * math.sin(a)))
    return out


def leaf(m, loc, r, normal=(0, 0, 1), turn=0.0, color=MOSS, c2=MOSS2, droop=0.25):
    """Five-lobed pumpkin leaf, r = length, lying on a surface that faces normal. Its stalk end is at loc, the tip points along turn."""
    p0, x, y, f = basis(loc, normal, turn) if abs(Vector(normal).normalized().z) < 0.99 else (Vector(loc), Vector((math.cos(rad(turn)), math.sin(rad(turn)), 0)), Vector((-math.sin(rad(turn)), math.cos(rad(turn)), 0)), Vector((0, 0, 1)))
    edge = [(0, 0), (-0.05, 0.42), (0.22, 0.3), (0.38, 0.56), (0.62, 0.26), (1.0, 0), (0.62, -0.26), (0.38, -0.56), (0.22, -0.3), (-0.05, -0.42)]
    bm = bmesh.new()
    ring = [bm.verts.new(p0 + (x * u + y * v) * r - f * droop * r * (u * u + v * v)) for u, v in edge]
    top, low = bm.verts.new(p0 + x * 0.36 * r + f * 0.12 * r), bm.verts.new(p0 + x * 0.36 * r - f * 0.16 * r)
    for a, b in zip(ring, ring[1:] + ring[:1]):
        bm.faces.new((top, a, b))
        bm.faces.new((low, b, a))
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, tex="leaf", c2=c2, ts=1.4, smooth=False)


def stem(m, pts, r, color="#8DBB3C", sides=5):
    """Twisted pumpkin stalk with a cut end."""
    return m.tube(pts, [r * 1.5] + [r] * (len(pts) - 2) + [r * 1.25], color, sides=sides, curve=False, tex="wood", c2=MOSS2, ts=1.5)


# ------------------------------------------------------------------ ground
@S.model(tris=300, res=1024)
def HollowTile(m):
    g = random.Random(11)
    m.piece("Body", joint=(0, 0, 0))
    q = square(32)
    slab(m, q, 0, 1.5, "#4C3F7C", tex="stone", c2="#2F2A66", ts=3)
    slab(m, q, 1.5, 2.0, "#514F8A", tex="fur", c2="#3C4788", ts=4.5)
    for p in m.pieces["Body"]["parts"]:  # one smooth face switches the kit's painted edge line off: seams must not show
        p["ob"].data.polygons[-1 if p["ob"].data.polygons[-1].normal.z < 0 else next(f.index for f in p["ob"].data.polygons if f.normal.z < -0.9)].use_smooth = True
    # worn paths: loose islands of cobbles, all well inside the edges so tiles join as plain grass
    size, seeds = 2.15, []
    for i in range(-7, 8):
        for j in range(-7, 8):
            seeds.append(((i + 0.5 * (j % 2)) * size + g.uniform(-0.45, 0.45), j * size * 0.92 + g.uniform(-0.45, 0.45)))
    isles = [((-5.0, 4.6), (6.6, 3.7), 35), ((7.4, -6.4), (5.2, 3.8), -40), ((-10.2, -8.8), (3.0, 2.4), 0), ((9.0, 9.4), (3.6, 2.6), 35)]
    shades = [("#6B679C", "#4A468C"), ("#615F96", "#434388"), ("#736C9C", "#524488")]
    lots = [[], [], []]
    for s, c in zip(seeds, cells(seeds, square(30), reach=6)):
        for (cx, cy), (a, b), t in isles:
            u, v = s[0] - cx, s[1] - cy
            u, v = u * math.cos(rad(t)) + v * math.sin(rad(t)), v * math.cos(rad(t)) - u * math.sin(rad(t))
            if (u / a) ** 2 + (v / b) ** 2 < 1 and len(c) > 2:
                lots[g.randrange(3)].append(offset(ccw(c), -0.17))
                break
    for k, lot in enumerate(lots):
        decal(m, lot, 2.05 + 0.02 * k, shades[k][0], tex="stone", c2=shades[k][1], ts=1.3)
    # tufts of longer grass, only a shade lighter than the lawn
    for k, (x, y, t) in enumerate(((-13, 12, 0), (1.5, 11.5, 8), (12.5, 1.5, -10), (3.4, -0.8, 5), (-3, -6.5, -8), (0.5, -13, 0), (-13, -1.0, 10), (13, -13, -5), (-6, -13, 6), (13.4, 13.6, 0), (-7.5, 12.6, -6), (6.2, 4.4, 4), (-13.2, -13.4, 5))):
        blades, q = [], (1.0, 0.72, 0.86)[k % 3]
        for a, h in ((-52, 0.95), (-24, 1.45), (4, 1.8), (29, 1.35), (56, 0.85)):
            d = Vector((math.sin(rad(a + t)), math.cos(rad(a + t)), 0))
            e, o = Vector((d.y, -d.x, 0)), Vector((x + a * 0.011 * q, y, 2.05))
            blades.append([o - e * 0.27 * q, o + e * 0.27 * q, o + d * h * q + Vector((0, 0, 0.12))])
        sheet(m, blades, "#5E66A4", sink=0.2, tex="fur", c2="#465C9E", ts=3)


@S.model(tris=500)
def HollowWall(m):
    m.piece("Body", joint=(0, 0, 0))
    m.box((0, 0, 1.1), (16, 3.8, 2.2), SLATE, bevel=0, tex="brick", c2=SLATE2, ts=1.6)
    slab(m, square(16, 4.8), 2.1, 2.9, PALE, bevel=0.2, tex="stone", c2=PALE2, ts=1.6)
    # crooked pickets on both sides of a tall tombstone
    for i, x in enumerate((-7.15, -5.6, -4.0, 3.95, 5.5, 7.1)):
        h, w = (5.2, 4.3, 5.4, 4.6, 5.3, 4.2)[i], 0.7
        m.plate((x, 0.12 * (-1) ** i, 2.7), [(-w, 0), (w, 0), (w * 0.94, h - 0.9), (0.1, h), (-w * 0.94, h - 1.1)], 0.7, WOOD if i % 2 else "#B9664E", rot=(0, (-6, 7, -4, 6, -8, 4)[i], 0), tex="wood", c2=WOOD2, ts=1.6)
    for s in (-1, 1):
        for y, z, a in ((0.6, 4.7, 4), (-0.6, 4.9, -3)):
            m.box((s * 5.2, y, z), (5.6, 0.5, 0.75), "#A2505A", rot=(0, s * a, 0), bevel=0, tex="wood", c2="#5C2456")
    stone = [(-2.5, 0), (2.5, 0), (2.5, 4.4), (1.85, 5.9), (0, 6.7), (-1.85, 5.9), (-2.5, 4.4)]
    m.plate((0, 0, 2.7), stone, 2.0, SLATE, bevel=0.22, tex="stone", c2=SLATE2, ts=1.3)
    for d in (1, -1):
        mural(m, [[(x * 0.72, 0.7 + y * 0.78) for x, y in stone]], (0, d, 2.7), (0, d, 0), PALE, push=0.05, tex="stone", c2=PALE2, ts=1.4)
        mural(m, [moon(1.25, turn=35 * d)], (0, d, 6.3), (0, d, 0), GOLD, push=0.12, tex="bone", c2=GOLD2)
    shoulder(m, (0, 0, 2.7), [(0.0, 6.55), (0.9, 6.5), (1.95, 5.98), (2.3, 5.2), (2.6, 4.3), (2.62, 3.4)], 2.2, seed=6, deep=0.85)
    candle(m, (-1.5, 1.65, 2.85), 0.6, 1.7, sides=6, drips=1)
    candle(m, (-0.35, 1.8, 2.85), 0.48, 0.95, drips=0, sides=5)
    moss(m, [(7.2, 2.4), (2.6, 2.4)], 2.9, seed=3, depth=1.1, n=8, low=1.6)


@S.model(tris=500)
def HollowCap(m):
    m.piece("Body", joint=(0, 0, 0))
    slab(m, square(9.4, cut=1.1), 0, 0.9, SLATE, tex="stone", c2=SLATE2)
    slab(m, square(10.8, cut=1.3), 0.7, 1.6, "#9187C8", foot=-0.5, tex="stone", c2=SLATE2)
    slab(m, square(12, cut=1.5), 1.45, 2.9, SLATE, bevel=0.28, tex="stone", c2=SLATE2, ts=0.9)
    slab(m, square(10.3, cut=1.4), 2.7, 3.0, PALE, bevel=0.1, tex="stone", c2=PALE2, ts=0.8)
    ring = [loop(16, r, turn=11.25) for r in (3.75, 3.3)]
    decal(m, [[ring[0][i], ring[0][(i + 1) % 16], ring[1][(i + 1) % 16], ring[1][i]] for i in range(16)], 3.02, "#7F6FC4", tex="stone", c2=SLATE2)
    decal(m, [[(x - 0.35, y - 0.25) for x, y in moon(2.6, turn=35)]], 3.03, GOLD, tex="bone", c2="#F09A3A")
    decal(m, [[(x + 1.2, y + 0.85) for x, y in star(0.95)]], 3.03, GOLD, tex="bone", c2="#F09A3A")
    moss(m, [(6, 0.6), (6, 4.5), (4.5, 6), (0.8, 6)], 2.98, seed=2, depth=2.1, n=11, low=1.8)
    moss(m, [(-6, -0.8), (-6, -4.5), (-4.5, -6), (-2.2, -6)], 2.98, seed=7, depth=1.9, n=10, low=1.6)
    moss(m, [(3.4, -6), (4.5, -6), (6, -4.5), (6, -3.6)], 2.98, seed=9, depth=1.2, n=6, low=1.1)


@S.model(tris=250)
def HollowColumn(m):
    m.piece("Body", joint=(0, 0, 0))
    slab(m, square(8.1, cut=1.1), 0.4, 7.6, SLATE, belt=4, tex="stone", c2=SLATE2, ts=1.0)
    for z0, z1 in ((0, 0.85), (7.15, 8)):
        slab(m, square(9, cut=1.2), z0, z1, PALE, tex="stone", c2=PALE2)
    for i, d in enumerate(((0, 1, 0), (1, 0, 0), (0, -1, 0), (-1, 0, 0))):
        o = Vector(d) * 4.05
        relief(m, arch(3.5, 5.0), o + Vector((0, 0, 1.55)), d, 0.16, BONE, tex="bone", c2=BONE2)
        mural(m, [arch(2.6, 4.15)], o + Vector((0, 0, 1.85)), d, CANDLE, push=0.2, tex="glow")
        mural(m, [square(0.26, 4.0, y=2.0), square(2.5, 0.26, y=1.75)], o + Vector((0, 0, 1.85)), d, "#6A3A78", push=0.24, tex="wood")
        for x, z in ((-2.35, 6.1), (2.3, 5.2), (2.4, 2.2), (-2.4, 2.9))[i % 2 :: 2]:
            mural(m, [square(1.1, 0.7)], o + Vector((0, 0, z)) + Vector((-d[1], d[0], 0)) * x, d, PALE, push=0.05, tex="stone", c2=PALE2)


@S.model(tris=800)
def HollowTower(m):
    ribs, per, deep = 10, 3, 0.1
    m.piece("Body", joint=(0, 0, 0))
    prof = [(0.7, 0), (0.92, 1.1), (1.0, 2.7), (0.96, 4.4), (0.86, 5.6), (0.81, 5.95)]
    pumpkin(m, (0, 0, 0), 6.95, prof, PUMP, PUMP2, ribs=ribs, per=per, deep=deep, ts=0.9)
    decal(m, [offset(rim(6.95, 0.81, ribs, per, deep), -0.14)], 6.0, "#FFE9AE", tex="skin", c2="#FFC24D", ts=1.4)
    decal(m, [loop(18, 4.35, 0.03, 3)], 6.02, "#FFC65C", tex="wood", c2="#FF9A3C", ts=1.2)
    decal(m, [loop(15, 3.35, 0.02, 5)], 6.04, "#FFE9AE", tex="skin", c2="#FFCB62", ts=1.4)
    seeds = []
    for i in range(10):
        a, r = rad(36 * i + 12), 3.88
        c, s = math.cos(a), math.sin(a)
        seeds.append([(c * (r + u) - s * v, s * (r + u) + c * v) for u, v in ((-0.42, 0.0), (-0.05, -0.3), (0.42, 0), (-0.05, 0.3))])
    decal(m, seeds, 6.06, BONE, tex="bone", c2=BONE2)
    # candle light through cut-out moons and stars
    for a, shape in ((90, moon(1.4, turn=35, n=7)), (18, star(1.3)), (162, star(1.3)), (270, moon(1.4, turn=35, n=7))):
        out = Vector((math.cos(rad(a)), math.sin(rad(a)), 0.02))
        relief(m, shape, out * 6.75 + Vector((0, 0, 2.8)), out, 0.3, "#FFDB55", tex="glow")
    # the lid leans on the back rim
    pumpkin(m, (-3.75, -4.75, 5.75), 2.6, [(1.0, 0), (0.95, 0.6), (0.6, 1.2), (0.0, 1.35)], PUMP, PUMP2, ribs=8, per=2, deep=0.12, rot=(38, -30, 0), ts=1.2)
    stem(m, [(-4.3, -5.45, 6.8), (-4.75, -5.95, 7.5), (-4.45, -6.05, 8.05), (-3.7, -5.85, 8.25)], 0.42, sides=6)
    # vine: up one rib groove (0 deg), along the inside of the rim and down the groove at 72 deg
    path = [(rad(a), r, z) for a, r, z in ((0, 5.9, 4.0), (0, 5.55, 5.65), (13, 4.95, 6.12), (36, 4.72, 6.12), (59, 4.95, 6.12), (72, 5.55, 5.65), (72, 5.9, 4.0))]
    m.tube([(r * math.cos(a), r * math.sin(a), z) for a, r, z in path], [0.2, 0.3, 0.3, 0.32, 0.3, 0.3, 0.2], "#6FB53A", sides=4, curve=False, tex="wood", c2=MOSS2)
    # leaves hang from it over the shoulder, tips down
    for a, r, size, color in ((20, 4.95, 2.9, MOSS), (53, 5.0, 2.5, "#84B23A")):
        c, s = math.cos(rad(a)), math.sin(rad(a))
        leaf(m, (c * r, s * r, 6.42), size, (0.55 * c, 0.55 * s, 0.835), -90, color=color)
    candle(m, (-5.0, 2.0, 5.9), 0.55, 1.3, sides=6, drips=0)
    candle(m, (-4.3, 3.2, 5.9), 0.44, 0.75, drips=0, sides=5)


@S.model(tris=500)
def HollowBouncer(m):
    m.piece("Body", joint=(0, 0, 0))
    slab(m, loop(16, 3.3), 0, 0.75, SLATE, bevel=0.2, foot=0.25, tex="stone", c2=SLATE2)
    m.torus((0, 0, 1.45), 3.12, 0.26, BONE, sides=16, ring=4, tex="cloth", c2=BONE2, ts=1.5)
    for i in range(8):
        a = rad(45 * i + 22.5)
        c, s = math.cos(a), math.sin(a)
        k = (0.0, 0.25, -0.1, 0.15)[i % 4]
        m.tube([(c * 2.75, s * 2.75, 0.4), (c * 3.55, s * 3.55, 2.35), (c * (3.85 + k * 0.4), s * (3.85 + k * 0.4), 3.1 + k)], [0.4, 0.33, 0.0], WOOD if i % 2 else "#B96A52", sides=5, curve=False, tex="wood", c2=WOOD2, smooth=False)
    m.piece("Extra", joint=(0, 0, 1.65))
    out, zc = [], 1.95
    for i in range(16):
        a, far = rad(22.5 * i + 22.5), i % 2 == 0
        out.append(((3.42 if far else 2.62) * math.cos(a), (3.42 if far else 2.62) * math.sin(a), 2.45 if far else 2.25))
    bm = bmesh.new()
    top = [bm.verts.new(p) for p in out]
    low = [bm.verts.new((p[0] * 0.97, p[1] * 0.97, p[2] - 0.35)) for p in out]
    mid, base = bm.verts.new((0, 0, zc + 0.1)), bm.verts.new((0, 0, zc - 0.3))
    for i in range(16):
        j = (i + 1) % 16
        bm.faces.new((mid, top[i], top[j]))
        bm.faces.new((base, low[j], low[i]))
        bm.faces.new((top[i], low[i], low[j], top[j]))
    m._add(bm, (0, 0, 0), (0, 0, 0), "#7A3FC2", tex="cloth", c2="#4A1F96", smooth=False)
    c0 = Vector((0, 0, zc + 0.1))

    def pt(i, t):
        """Point on the web: t of the way from the middle to outline corner i."""
        return c0.lerp(Vector(out[i % 16]), t) + Vector((0, 0, 0.05))

    web = []
    for i in range(0, 16, 2):
        d = Vector((out[i][0], out[i][1], 0)).normalized()
        e = Vector((-d.y, d.x, 0))
        web.append([pt(i, 0.2) - e * 0.07, pt(i, 0.94) - e * 0.1, pt(i, 0.94) + e * 0.1, pt(i, 0.2) + e * 0.07])
        for t in (0.44, 0.68, 0.94):
            w = (0.09 if t < 0.9 else 0.17) / 3.4
            for a, b, ta, tb in ((i, i + 1, t, t * 0.98), (i + 1, i + 2, t * 0.98, t)):
                web.append([pt(a, ta - w), pt(a, ta + w), pt(b, tb + w), pt(b, tb - w)])
    sheet(m, web, "#FFFFFF", tex="plain", c2="#CFE8FF")
    m.lathe((0, 0, zc), [(0.98, 0.05), (0.9, 0.32), (0.0, 0.42)], CANDLE, sides=8, tex="glow", smooth=False)


@S.model(tris=400)
def HollowMover(m):
    m.piece("Body", joint=(0, 0, 0))
    box = [(6.0, 1.9), (-2.4, 3.55), (-6.0, 2.1), (-6.0, -2.1), (-2.4, -3.55), (6.0, -1.9)]
    slab(m, offset(box, -0.35), 0.4, 1.4, WOOD, foot=-0.35, tex="wood", c2=WOOD2, ts=1.2)
    slab(m, box, 1.25, 1.92, "#E08A4A", bevel=0.18, tex="wood", c2="#A83E5C", ts=1.2)
    slab(m, offset(box, -0.65), 1.8, 2.0, "#FFCB86", bevel=0.07, tex="wood", c2="#F3A463", ts=0.8)
    for s in (-1, 1):  # chevrons pointing both ways along the ride
        marks = []
        for k in (2.0, 3.35):
            x = s * k - 0.4
            marks.append([(x, 1.25), (x + s * 0.55, 1.25), (x + s * 1.35, 0), (x + s * 0.8, 0)])
            marks.append([(x, -1.25), (x + s * 0.8, 0), (x + s * 1.35, 0), (x + s * 0.55, -1.25)])
        decal(m, marks, 2.02, "#7A2F8E", tex="cloth", c2="#4A1F96")
    decal(m, [moon(1.35, turn=0)], 2.02, "#7A2F8E", tex="cloth", c2="#4A1F96")
    for x, y, r in ((3.3, 2.72, 0.95), (-3.6, 3.35, 0.95), (3.3, -2.72, 0.95), (-3.6, -3.35, 0.95)):
        s = 1 if y > 0 else -1
        m.cyl((x, y, r), r, 0.6, SLATE, rot=(90, 0, 0), sides=10, bevel=0, tex="metal", c2=SLATE2, smooth=False)
        m.cyl((x, y + s * 0.3, r), 0.42, 0.3, GOLD, rot=(90, 0, 0), sides=6, bevel=0, tex="metal", c2=GOLD2, smooth=False)
    for x, y in offset(box, -0.33):
        m.cone((x, y, 2.0), 0.28, 0.24, GOLD, sides=5, tex="metal", c2=GOLD2)
    for x in (6.05, -6.05):
        m.box((x, 0, 1.0), (0.4, 1.7, 0.5), GOLD, bevel=0.1, tex="metal", c2=GOLD2)


@S.model(tris=350)
def HollowCrumble(m):
    m.piece("Body", joint=(0, 0, 0))

    def turned(pts):  # drawn with y up, laid down so it reads from the front (+Y)
        return ccw([(-x, -y) for x, y in pts])

    out = [(3.9, -4.0), (3.9, 0.4)] + [(3.9 * math.cos(rad(a)), 0.4 + 3.6 * math.sin(rad(a))) for a in (30, 60, 90, 120, 150)] + [(-3.9, 0.4), (-3.9, -4.0)]
    slab(m, offset(turned(out), -0.06), 0, 1.4, "#7564B4", foot=-0.4, tex="stone", c2="#46358F")
    # the top three stones are sized to hold one whole letter each
    seeds = turned([(-2.2, 0.55), (0.1, 1.0), (2.35, 0.75), (-3.0, -2.6), (0.5, -2.7), (3.3, -2.8), (0.9, 4.3), (-1.0, -4.1)])
    tops = (2.0, 1.93, 1.98, 1.95, 2.0, 1.9, 1.88, 1.9)

    def bar(x0, y0, x1, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    letters = [bar(-0.2, -0.45, 0.4, 2.0)]
    for x, leg in ((-3.15, 1), (1.65, 0)):  # R and P share a shape
        letters += [bar(x, -0.45, x + 0.55, 2.0), bar(x + 0.55, 1.52, x + 1.5, 2.0), bar(x + 0.98, 0.87, x + 1.5, 1.52), bar(x + 0.55, 0.4, x + 1.5, 0.87)]
        if leg:
            letters.append([(x + 0.6, 0.4), (x + 1.2, 0.4), (x + 1.65, -0.45), (x + 1.05, -0.45)])
    letters = [turned(l) for l in letters]
    for k, c in enumerate(cells(seeds, turned(out))):
        c = offset(ccw(c), -0.15)
        slab(m, c, 1.0, tops[k], ("#DCD3E0", "#CFC4DC", "#E6DCDA")[k % 3], bevel=0.14, foot=-0.1, tex="stone", c2="#8F7FC0", ts=0.9)
        cut = [p for p in (within(l, offset(c, -0.16)) for l in letters) if len(p) > 2 and abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))) > 0.12]
        if cut:
            decal(m, cut, tops[k] + 0.02, "#6A4AA6", tex="stone", c2=SLATE2)
    moss(m, [(3.9, 1.0), (3.9, 4.0), (0.9, 4.0)], 1.97, seed=3, depth=1.3, n=8, low=1.1, thick=0.05)


@S.model(tris=800)
def HollowCannon(m):
    piv = Vector((0, -0.5, 3.5))
    m.piece("Body", joint=(0, 0, 0))
    slab(m, square(6.6, 7.0, 0.8, y=-0.3), 0, 0.7, SLATE, bevel=0.15, tex="stone", c2=SLATE2)
    for s in (-1, 1):
        m.plate((s * 2.95, -0.5, 0.5), [(-2.6, 0), (2.2, 0), (1.0, 3.4), (-0.9, 3.7)], 0.55, WOOD, rot=(0, 0, 90), tex="wood", c2=WOOD2, ts=1.3)
        m.cyl((s * 3.65, -0.6, 2.3), 2.3, 0.7, "#8C84C4", rot=(0, 90, 0), sides=12, bevel=0, tex="metal", c2=SLATE2, smooth=False)
        m.cyl((s * 3.7, -0.6, 2.3), 1.85, 0.85, "#B96A52", rot=(0, 90, 0), sides=12, bevel=0, tex="wood", c2=WOOD2, smooth=False)
        m.cyl((s * 4.0, -0.6, 2.3), 0.62, 0.65, GOLD, rot=(0, 90, 0), sides=8, bevel=0, tex="metal", c2=GOLD2, smooth=False)
    for x, h, r in ((-0.9, 1.5, 0.6), (0.2, 1.9, 0.75), (1.2, 1.4, 0.55)):
        m.lathe((x, 1.7, 0.6), [(r * 0.8, 0), (r, h * 0.28), (r * 0.5, h * 0.66), (0, h)], "#FF9A2A" if x != 0.2 else CANDLE, sides=5, tex="glow")
    m.piece("Head", joint=tuple(piv))
    tilt = (-42, 0, 0)
    pot = [(0, -2.7), (1.7, -2.5), (2.65, -1.5), (2.95, -0.1), (2.7, 1.5), (2.45, 2.3), (2.75, 2.75), (2.1, 2.8), (2.05, 1.2), (0, 1.1)]
    m.lathe(piv, pot, "#8A86CE", rot=tilt, sides=14, tex="skin", c2="#5A3FB4", ts=0.8)
    ax = Vector((0, math.sin(rad(42)), math.cos(rad(42))))
    m.torus(piv + ax * 2.75, 2.65, 0.45, GOLD, rot=tilt, sides=14, ring=6, tex="stone", c2="#E8662E", ts=1.6)
    m.torus(piv + ax * -0.1, 2.85, 0.3, GOLD, rot=tilt, sides=14, ring=4, tex="stone", c2="#E8662E", ts=1.6)
    goo = dict(tex="goo", c2="#54C23A", ts=1.2)
    m.lathe(piv + ax * 1.35, [(2.15, -0.1), (2.15, 0.17), (0, 0.25)], "#C6F43C", rot=tilt, sides=10, **goo)
    up = Vector((0, -math.cos(rad(42)), math.sin(rad(42))))
    # purple arrows say "this way", like on the coffin (bubbles here looked like eyes)
    arrow = [(-1.05, -0.35), (0, 0.6), (1.05, -0.35), (1.05, -0.9), (0, 0.05), (-1.05, -0.9)]
    mural(m, [[(x, y + d) for x, y in arrow] for d in (0.85, -0.2)], piv + ax * 1.35, ax, "#6A34B4", push=0.28, sink=0.3, tex="cloth", c2="#4A1F96")
    # slime boiling over the front lip: one collar with drips of uneven length, thicker than the gold rim to its
    # last ring; the end rings sit inside the rim, so it ends blunt and thick instead of letting the rim poke through
    bm, rows = bmesh.new(), []
    for a, k, h in ((-142, 0.3, 0.1), (-138.5, 0.95, 0.25), (-125, 1.0, 0.8), (-111, 1.0, 0.35), (-97, 1.0, 1.4), (-83, 1.0, 0.45), (-69, 1.0, 1.05), (-55, 1.0, 0.35), (-41.5, 0.95, 0.2), (-38, 0.3, 0.1)):
        q = Vector((math.cos(rad(a)), 0, 0)) + up * math.sin(rad(a))
        c = piv + ax * 2.75 + q * 2.65
        tip = c + q * 0.68 * k + ax * 0.12 * k
        rows.append([bm.verts.new(p) for p in (c - q * 0.66 * k + ax * 0.05, c - q * 0.05 + ax * 0.74 * k, tip, tip - Vector((0, 0, h)) - q * 0.06)])
    for a, b in zip(rows, rows[1:]):
        for t in range(4):
            bm.faces.new((a[t], a[(t + 1) % 4], b[(t + 1) % 4], b[t]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), "#C6F43C", **goo)


# ------------------------------------------------------------------ props
@S.model(tris=500)
def HollowPropTree(m):
    b, d = "#C9B2DC", "#7B52AE"
    kw = dict(tex="wood", c2=d, soft="b", ts=1.2)
    m.piece("Body", joint=(0, 0, 0))
    m.tube([(0, 0, 0.2), (-0.35, 0, 2.4), (0.35, 0, 4.8), (-0.2, 0, 7.0)], [1.75, 1.15, 1.0, 0.75], b, **kw)
    m.tube([(-0.2, 0, 6.6), (-1.5, 0.2, 8.4), (-1.2, 0.3, 10.0), (-2.2, 0.2, 11.4)], [0.75, 0.55, 0.42, 0.14], b, **kw)
    m.tube([(0.0, 0, 6.2), (1.7, 0.4, 7.6), (3.4, 0.9, 7.7), (4.6, 1.2, 8.7)], [0.72, 0.5, 0.42, 0.14], b, **kw)
    m.tube([(1.7, 0.4, 7.5), (2.0, 0.1, 9.0), (3.0, -0.3, 10.2)], [0.42, 0.34, 0.12], b, **kw)
    m.tube([(-0.2, 0, 5.2), (-2.0, 0.6, 6.0), (-3.2, 1.2, 7.4)], [0.55, 0.42, 0.13], b, **kw)
    for a in (35, 145, 200, 262, 325):
        c, s = math.cos(rad(a)), math.sin(rad(a))
        m.tube([(c * 0.8, s * 0.8, 1.1), (c * 1.9, s * 1.9, 0.45), (c * 2.9, s * 2.9, 0.12)], [0.7, 0.45, 0.14], b, **kw)
    m.tube([(3.3, 0.9, 7.6), (3.3, 0.95, 6.3)], [0.09, 0.09], BONE, sides=4, tex="plain")
    lantern(m, (3.3, 0.95, 4.1), 0.9)
    # somebody lives in there
    door = Vector((-0.2, 1.6, 0.5)), (0, 1, 0.1)
    slab(m, square(2.3, 1.7, x=-0.2, y=1.75), 0, 0.55, BONE, bevel=0.12, tex="bone", c2=BONE2)
    relief(m, arch(1.9, 2.75, n=2), *door, 0.12, BONE, sink=0.9, tex="bone", c2=BONE2)
    relief(m, arch(1.35, 2.3, n=2), door[0] + Vector((0, 0, 0.02)), door[1], 0.24, "#E07A3A", sink=0.3, tex="wood", c2="#96304E")
    mural(m, [square(0.45, 0.45, y=1.45)], *door, CANDLE, push=0.32, tex="glow")
    # last leaves of autumn
    for p, r, t, c in (((-2.1, 0.2, 11.2), 2.0, 160, PUMP), ((4.4, 1.15, 8.55), 2.1, 30, "#FFB02E"), ((2.95, -0.3, 10.05), 1.9, -60, PUMP), ((-3.1, 1.1, 7.25), 2.0, 120, "#FFB02E")):
        leaf(m, p, r, turn=t, color=c, c2="#C42C2A", droop=0.35)


def lantern(m, loc, r):
    """Hanging graveyard lantern standing on loc, r = half width."""
    x, y, z = loc
    m.cyl((x, y, z + 0.13 * r), r * 1.15, 0.3 * r, GOLD, sides=6, bevel=0, tex="metal", c2=GOLD2, smooth=False)
    m.cyl((x, y, z + 0.95 * r), r * 0.8, 1.5 * r, "#FFE36A", sides=6, bevel=0, top=r * 0.95, tex="glow", smooth=False)
    m.cone((x, y, z + 2.1 * r), r * 1.3, 0.95 * r, PUMP, sides=6, tex="metal", c2=PUMP2, smooth=False)
    return m


@S.model(tris=500)
def HollowPropCrypt(m):
    m.piece("Body", joint=(0, 0, 0))
    slab(m, square(9.2, 8.2, 0.6), 0, 0.7, SLATE, bevel=0.15, tex="stone", c2=SLATE2)
    slab(m, square(8.0, 7.0), 0.6, 1.3, PALE, bevel=0.15, tex="stone", c2=PALE2)
    m.box((0, -0.3, 3.4), (6.2, 5.2, 4.4), SLATE, bevel=0.15, tex="brick", c2=SLATE2, ts=1.3)
    for s in (-1, 1):
        m.cyl((s * 2.65, 2.75, 3.4), 0.55, 4.3, PALE, sides=8, bevel=0, top=0.47, tex="stone", c2=PALE2)
    slab(m, square(7.6, 7.2, y=0.0), 5.4, 6.1, PALE, bevel=0.15, foot=-0.2, tex="stone", c2=PALE2)
    m.plate((0, -0.05, 5.95), [(-4.0, 0), (4.0, 0), (0, 2.9)], 7.4, "#6C9CC0", tex="scales", c2="#44509E", ts=1.0)
    m.box((0, -0.05, 8.85), (0.7, 7.9, 0.6), PALE, bevel=0.12, tex="stone", c2=PALE2)
    for y in (3.7, -3.8):
        m.lathe((0, y, 8.95), [(0.42, 0), (0.3, 0.3), (0.62, 0.75), (0.5, 1.15), (0, 1.35)], GOLD, sides=6, tex="metal", c2=GOLD2, smooth=False)
    eave = [(-2.1, -2.62), (2.0, -2.62), (1.7, -1.5), (1.1, -1.95), (0.5, -0.8), (-0.2, -1.45), (-0.8, -0.95), (-1.5, -1.9)]
    relief(m, eave, (2.0, 1.3, 7.42), (0.587, 0, 0.81), 0.12, MOSS, tex="fur", c2=MOSS2, ts=1.4)
    relief(m, [(x * 0.8, y) for x, y in eave], (-2.0, -1.6, 7.42), (-0.587, 0, 0.81), 0.12, MOSS, tex="fur", c2=MOSS2, ts=1.4)
    relief(m, [(-2.9, 0.3), (2.9, 0.3), (0, 2.3)], (0, 3.62, 5.95), (0, 1, 0), 0.12, PALE, tex="stone", c2=PALE2)
    relief(m, moon(0.72, turn=35), (0, 3.72, 6.95), (0, 1, 0), 0.16, GOLD, tex="bone", c2=GOLD2)
    relief(m, arch(3.0, 3.9), (0, 2.3, 1.25), (0, 1, 0), 0.18, BONE, tex="bone", c2=BONE2)
    mural(m, [arch(2.2, 3.3)], (0, 2.3, 1.3), (0, 1, 0), "#C8F04A", push=0.22, tex="glow")
    slab(m, square(3.6, 1.6, y=4.3), 0, 0.4, PALE, bevel=0.12, tex="stone", c2=PALE2)
    candle(m, (-3.35, 3.45, 0.6), 0.5, 1.2, sides=6, drips=1)
    candle(m, (3.4, 3.45, 0.6), 0.45, 0.8, sides=5, drips=0)


@S.model(tris=500)
def HollowPropGraves(m):
    m.piece("Body", joint=(0, 0, 0))
    slab(m, loop(11, 3.7, 0.1, 4, sq=0.72), 0, 0.5, "#8078C0", bevel=0.25, foot=0.3, tex="fur", c2="#4E68B0", ts=1.3)
    big = [(-1.8, 0), (1.8, 0), (1.75, 3.5), (1.2, 4.6), (0, 5.1), (-1.2, 4.6), (-1.75, 3.5)]
    tilt = (5, -5, 0)
    m.plate((-0.7, -0.9, 0.2), big, 1.2, "#D6CDF0", rot=tilt, bevel=0.18, tex="stone", c2="#9A88D8", ts=0.7)
    strokes = []
    for x, leg in ((-1.25, 1), (0.45, 0)):
        strokes += [square(0.28, 1.3, x=x + 0.14, y=0), square(0.42, 0.28, x=x + 0.49, y=0.51), square(0.28, 0.4, x=x + 0.56, y=0.2), square(0.42, 0.26, x=x + 0.49, y=-0.1)]
        if leg:
            strokes.append([(x + 0.3, -0.22), (x + 0.62, -0.22), (x + 0.85, -0.65), (x + 0.53, -0.65)])
    strokes.append(square(0.28, 1.3, x=-0.02, y=0))
    face, up = Vector((0, math.cos(rad(5)), math.sin(rad(5)))), Vector((0, -math.sin(rad(5)), math.cos(rad(5))))
    c = Vector((-0.7, -0.9, 0.2)) + up * 2.9 + face * 0.6 + Vector((0.1, 0, 0))
    mural(m, strokes, c, face, "#4A2F92", push=0.04, roll=-5, tex="skin", c2="#38207A")
    m.plate((2.15, 0.2, 0.2), [(-1.05, 0), (1.05, 0), (1.05, 2.3), (0.5, 3.05), (-0.5, 3.05), (-1.05, 2.3)], 0.95, "#A69AD8", rot=(-4, 11, 14), bevel=0.14, tex="stone", c2="#5C4AAE", ts=0.9)
    pumpkin(m, (-2.35, 1.15, 0.3), 0.95, [(0.5, 0), (0.98, 0.42), (0.95, 0.92), (0.5, 1.3), (0.0, 1.18)], PUMP, PUMP2, ribs=6, deep=0.18, rot=(6, 8, 0), ts=1.2)
    stem(m, [(-2.2, 1.1, 1.35), (-2.1, 1.1, 1.85), (-1.8, 1.2, 2.05)], 0.14)
    leaf(m, (-2.15, 1.25, 1.55), 0.95, (0.2, 0.4, 0.9), 60)
    candle(m, (0.05, 1.35, 0.42), 0.42, 1.15, sides=6, drips=1)
    candle(m, (-0.95, 1.6, 0.42), 0.34, 0.65, sides=5, drips=0)
    shoulder(m, (-0.7, -0.9, 0.2), [(-1.88, 2.7), (-1.86, 3.5), (-1.3, 4.68), (-0.6, 4.98), (0.0, 5.2), (0.7, 4.95)], 1.36, rot=tilt, seed=4, deep=0.9)


@S.model(tris=500)
def HollowPropPumpkins(m):
    m.piece("Body", joint=(0, 0, 0))
    prof = [(0.5, 0), (0.92, 0.18), (1.0, 0.48), (0.86, 0.8), (0.42, 0.94), (0.0, 0.84)]
    small = [(0.5, 0), (0.98, 0.3), (0.95, 0.65), (0.5, 0.94), (0.0, 0.84)]
    pumpkin(m, (-0.9, -0.3, 0), 2.35, [(k, z * 3.3) for k, z in prof], BONE, "#F9C98A", ribs=8, deep=0.2, ts=0.8)
    pumpkin(m, (2.05, 0.75, 0), 1.6, [(k, z * 2.0) for k, z in small], PUMP, PUMP2, ribs=7, deep=0.16, rot=(-8, 6, 0), ts=1.0)
    pumpkin(m, (0.55, 2.25, 0), 1.05, [(k, z * 1.45) for k, z in small], "#A9CC4E", "#2F8F74", ribs=6, deep=0.16, rot=(-6, -8, 0), ts=1.3)
    out = Vector((-0.2, 0.95, 0.12))
    relief(m, star(0.85), Vector((-0.9, -0.3, 1.6)) + out.normalized() * 2.12, out, 0.16, "#FFDB55", tex="glow")
    stem(m, [(-0.9, -0.3, 2.7), (-0.8, -0.35, 3.5), (-0.3, -0.45, 3.95)], 0.3, sides=6)
    stem(m, [(2.1, 0.75, 1.6), (2.2, 0.75, 2.15), (2.6, 0.9, 2.35)], 0.2)
    stem(m, [(0.5, 2.25, 1.1), (0.4, 2.3, 1.65), (0.15, 2.4, 1.8)], 0.15)
    leaf(m, (-0.95, -0.1, 3.1), 1.9, (-0.25, 0.5, 0.9), 120)
    leaf(m, (2.0, 0.9, 1.75), 1.2, (0.3, 0.4, 0.9), 60, color="#84B23A")


@S.model(tris=500)
def HollowPropCandles(m):
    m.piece("Body", joint=(0, 0, 0))

    def book(x, y, z, w, d, h, turn, color, c2):
        c, s_ = math.cos(rad(turn)), math.sin(rad(turn))
        m.box((x, y, z + h / 2), (w * 0.94, d * 0.94, h * 0.7), BONE, rot=(0, 0, turn), bevel=0, tex="cloth", c2=BONE2, ts=2)
        for k in (0.11, 0.89):
            m.box((x, y, z + h * k), (w, d, h * 0.22), color, rot=(0, 0, turn), bevel=0, tex="cloth", c2=c2)
        m.box((x - c * w * 0.47, y - s_ * w * 0.47, z + h / 2), (w * 0.1, d, h), color, rot=(0, 0, turn), bevel=0, tex="cloth", c2=c2)

    book(0, 0, 0, 4.6, 3.6, 0.85, 8, "#3E8FA8", "#244C96")
    book(-0.2, -0.1, 0.85, 4.0, 3.1, 0.75, -14, "#C4476E", "#6E1F6E")
    slab(m, loop(9, 1.5, 0.14, 5, -0.55, -0.35), 1.4, 1.72, BONE, bevel=0.1, tex="skin", c2="#F0B26A")
    candle(m, (-0.75, -0.55, 1.6), 0.72, 2.2)
    candle(m, (0.55, 0.1, 1.55), 0.55, 1.2, sides=6, drips=1)
    candle(m, (-0.65, 0.75, 1.55), 0.45, 0.7, sides=6, drips=0)



if "--count" in sys.argv:  # where do the triangles go
    add = kit.Model._add

    def _count(self, bm, loc, rot, color, tex="plain", **kw):
        print("KIT   ", self.name, tex, color, sum(len(f.verts) - 2 for f in bm.faces), sys._getframe(2).f_lineno, sys._getframe(1).f_code.co_name)
        return add(self, bm, loc, rot, color, tex=tex, **kw)

    kit.Model._add = _count
S.run()
