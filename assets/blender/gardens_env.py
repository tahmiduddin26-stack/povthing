"""World kit for Gloop Gardens: a sunny giant garden. Calm green lawn, bright platforms in terracotta, cream,
sky blue, blossom pink and warm wood, so the lime, pink and red monsters stay the loudest things on screen."""

import math
import os
import random
import sys

import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import shade

S = kit.Set("gardens_env")

CLAY, CLAY2, CLAYL = "#FF9A66", "#D9463C", "#FFB681"
CREAM, CREAM2 = "#FFF2D4", "#F2BE8E"
GLAZE, GLAZEB = "#F6DFBE", "#5DB8F2"  # painted patterns on upright faces, used with tex="glow" so shade does not grey them
CREAMT = "#ECDCC6"  # cream for faces that look straight up: the painted sunlight bleaches the lighter one to yellow
SKY, SKY2 = "#6CC9FF", "#3B72E6"
PINK, PINK2 = "#FF9FCB", "#E0489C"
WOOD, WOOD2, WOODL = "#DE9A58", "#96503C", "#F2BD7C"
GREEN, GREEN2 = "#6DBB45", "#1F8560"
SOIL, SOIL2 = "#8C5140", "#4E2340"
SUN, SUN2 = "#FFD23C", "#F58A1E"


# The kit drops faces that lie inside other shapes by counting walls along a ray. One-sided decals and liners have a
# single wall, so everything behind them counted as buried: hide shapes marked "open" from that test (this file only).
_solid_tree = kit._tree
kit._tree = lambda ob: BVHTree.FromPolygons([], []) if ob.get("open") else _solid_tree(ob)


# ------------------------------------------------------------------ helpers
def rad(a):
    return math.radians(a)


def pol(r, a, z=0.0):
    """Point on a circle seen from above; a = 0 is the front (+Y), 90 is right (+X)."""
    return Vector((r * math.sin(rad(a)), r * math.cos(rad(a)), z))


def last(m):
    return m.pieces[m.current]["parts"][-1]["ob"].data


def mark_open(m):
    m.pieces[m.current]["parts"][-1]["ob"]["open"] = True


def crisp(m, z):
    """Keep the flat top of a smooth lathe flat: hard edges where both ends are at height z."""
    me = last(m)
    for e in me.edges:
        if all(me.vertices[i].co.z > z - 0.01 for i in e.vertices):
            e.use_edge_sharp = True


def face_to(m, n):
    """Turn the newest open shape so its surface looks along n (open shapes have no inside to go by)."""
    me = last(m)
    mark_open(m)
    if sum((p.normal * p.area for p in me.polygons), Vector()).dot(Vector(n)) < 0:
        me.flip_normals()
    return m


def decal(m, pts, color, n=(0, 0, 1), **kw):
    """One flat painted-on polygon: costs corners - 2 triangles."""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(p) for p in pts])
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    return face_to(m, n)


def blob(m, x, y, z, r, color, n=9, seed=1, wob=0.18, sx=1.0, **kw):
    """Uneven round spot lying flat."""
    q = random.Random(seed)
    t = q.random() * 6.28
    return decal(m, [(x + r * sx * (1 + q.uniform(-wob, wob)) * math.cos(t + 6.2832 * i / n), y + r * (1 + q.uniform(-wob, wob)) * math.sin(t + 6.2832 * i / n), z) for i in range(n)], color, **kw)


def spin(m, loc, profile, color, rot=(0, 0, 0), sides=12, flip=False, **kw):
    """Lathe without end caps (rims, liners). flip = seen from the inside."""
    bm = bmesh.new()
    rings = [[bm.verts.new((0, 0, z))] if r < 1e-3 else [bm.verts.new((r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), z)) for i in range(sides)] for r, z in profile]
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new(list(dict.fromkeys([a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]])))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    me = last(m)
    mark_open(m)
    out = sum((p.normal.dot(Vector((p.center.x, p.center.y, 0))) for p in me.polygons))
    if (out < 0) != flip:
        me.flip_normals()
    me.transform(Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4())
    return m


def on_side(p0, p1, sides, i, u, v, push=0.04):
    """Point on facet i of a lathe wall between profile points p0 and p1; u across, v up (0..1)."""
    r, z = p0[0] + (p1[0] - p0[0]) * v, p0[1] + (p1[1] - p0[1]) * v
    a, b = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
    x, y = r * (math.cos(a) * (1 - u) + math.cos(b) * u), r * (math.sin(a) * (1 - u) + math.sin(b) * u)
    mid = (a + b) / 2
    return Vector((x + push * math.cos(mid), y + push * math.sin(mid), z)), Vector((math.cos(mid), math.sin(mid), 0))


def side_decal(m, p0, p1, sides, i, uv, color, push=0.04, **kw):
    q = [on_side(p0, p1, sides, i, u, v, push) for u, v in uv]
    return decal(m, [p for p, _ in q], color, n=q[0][1], **kw)


LEAF = [0.3, 0.82, 1.0, 0.9, 0.58, 0.0]
SHORT = [0.45, 1.0, 0.75, 0.0]
PETAL = [0.6, 0.95, 1.0, 0.86, 0.42]


def leaf(m, base, tip, width, color, lift=0.0, up=(0, 0, 1), thick=0.16, cup=0.3, shape=LEAF, **kw):
    """Bent, folded leaf or petal with a real thickness. lift = how high it arches."""
    b, t, u = Vector(base), Vector(tip), Vector(up).normalized()
    ctrl = (b + t) / 2 + u * lift * 2
    n = len(shape) - 1
    bm, rows = bmesh.new(), []
    for i, f in enumerate(shape):
        s = i / n
        p = b * (1 - s) ** 2 + ctrl * 2 * s * (1 - s) + t * s * s
        d = ((ctrl - b) * (1 - s) + (t - ctrl) * s).normalized()
        side = d.cross(u).normalized()
        nn = side.cross(d).normalized()
        w = width / 2 * f
        if f < 1e-3:
            rows.append([bm.verts.new(p)])
        else:
            rows.append([bm.verts.new(q) for q in (p - side * w + nn * cup * w, p + nn * thick / 2, p + side * w + nn * cup * w, p - nn * thick / 2)])
    for a, c in zip(rows, rows[1:]):
        for j in range(4):
            q = list(dict.fromkeys([a[j % len(a)], a[(j + 1) % 4 % len(a)], c[(j + 1) % 4 % len(c)], c[j % len(c)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    for row in (rows[0], rows[-1]):
        if len(row) > 1:
            bm.faces.new(row)
    kw.setdefault("tex", "leaf")
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def bloom(m, loc, r, color, mid=SUN, normal=(0, 0, 1), n=5, cup=0.22, back=False, core=0.34, spin_=0, c2=None, corn=6, dome=0.22, full=True, **kw):
    """Blossom: a cupped petal star and a button. One-sided (cheap) unless back is set."""
    q = Vector(normal).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    q.translation = Vector(loc)
    bm = bmesh.new()
    top, ring = bm.verts.new((0, 0, 0.1 * r)), []
    for i in range(n):
        # full = rounded petal (4 points), else a plain one (3 points) for flowers with many petals
        for da, f, h in ((0, 0.56, 0.0), (0.17, 0.92, 0.9), (0.5, 1.06, 1.0), (0.83, 0.92, 0.9)) if full else ((0, 0.5, 0.0), (0.22, 1.0, 1.0), (0.78, 1.0, 1.0)):
            a = 2 * math.pi * (i + da) / n + rad(spin_)
            ring.append(bm.verts.new((r * f * math.cos(a), r * f * math.sin(a), cup * r * h)))
    bot = bm.verts.new((0, 0, -0.2 * r)) if back else None
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        bm.faces.new((top, a, b))
        if back:
            bm.faces.new((bot, b, a))
    bm.transform(q)
    kw.setdefault("tex", "skin")
    m._add(bm, (0, 0, 0), (0, 0, 0), color, c2=c2 or shade(color, 0.75), smooth=False, **kw)
    if not back:
        face_to(m, normal)
    if core:
        bm = bmesh.new()
        t = bm.verts.new((0, 0, (0.12 + dome) * r))
        c = [bm.verts.new((r * core * math.cos(2 * math.pi * i / corn), r * core * math.sin(2 * math.pi * i / corn), 0.1 * r)) for i in range(corn)]
        for i in range(corn):
            bm.faces.new((t, c[i], c[(i + 1) % corn]))
        bm.transform(q)
        m._add(bm, (0, 0, 0), (0, 0, 0), mid, tex="skin", c2=SUN2, smooth=False)
        face_to(m, normal)
    return m


def orb(m, loc, r, color, u=10, v=7, squash=1.0, **kw):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bmesh.ops.scale(bm, vec=(1, 1, squash), verts=bm.verts)
    return m._add(bm, loc, (0, 0, 0), color, **kw)


# ------------------------------------------------------------------ ground and border
@S.model(tris=300, res=1024)
def GardensTile(m):
    g, g2 = "#3F9142", "#256F55"
    m.piece("Body")
    lawn = dict(tex="fur", c2=g2, ts=2.2, smooth=False)
    for a in range(4):  # sides; loose faces get no painted edge light, so neighbours meet without a line
        t = Matrix.Rotation(rad(90 * a), 3, "Z")
        decal(m, [t @ Vector(p) for p in ((-16, 16, 0), (16, 16, 0), (16, 16, 2), (-16, 16, 2))], g, n=t @ Vector((0, 1, 0)), **lawn)
    # lawn with softer and lusher patches cut into it
    q = random.Random(9)
    outs, cols = [], []
    for x, y, r, c in ((-9, 8.5, 5.4, "#37863F"), (8.5, 10.5, 4.2, "#4A9C45"), (9, -7.5, 6.0, "#37863F"), (-8, -9.5, 4.6, "#4A9C45"), (0.5, 0.5, 3.6, "#37863F")):
        outs.append([Vector((x + r * q.uniform(0.82, 1.18) * math.cos(6.2832 * k / 9), y + r * q.uniform(0.82, 1.18) * math.sin(6.2832 * k / 9))) for k in range(9)])
        cols.append(c)
    pts, faces = [Vector((sx * 16, sy * 16)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [[0, 1, 2, 3]]
    for o in outs:
        faces.append(list(range(len(pts), len(pts) + len(o))))
        pts += o
    vs, _, fs, *_ = delaunay_2d_cdt(pts, [], faces, 1, 1e-4)

    def patch(f):  # 0 = plain lawn, else which patch this triangle belongs to
        c = sum((vs[a] for a in f), Vector((0, 0))) / len(f)
        for k, o in enumerate(outs):
            if sum((a.y > c.y) != (b.y > c.y) and c.x < a.x + (c.y - a.y) / (b.y - a.y) * (b.x - a.x) for a, b in zip(o, o[1:] + o[:1])) % 2:
                return k + 1
        return 0

    for k in range(6):
        bm = bmesh.new()
        ring = [bm.verts.new((v.x, v.y, 2)) for v in vs]
        for f in fs:
            if patch(f) == k:
                bm.faces.new([ring[a] for a in f])
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        m._add(bm, (0, 0, 0), (0, 0, 0), g if k == 0 else cols[k - 1], **lawn)
        for f in last(m).polygons:
            if f.normal.z < 0:
                f.flip()
        mark_open(m)
    # clover and a few daisies
    q = random.Random(4)
    for x, y, r in ((-10.5, 9.5, 1.25), (-7.6, 7.4, 1.0), (-8.4, 11.2, 0.85), (10.5, -8.6, 1.3), (7.4, -6.2, 1.05), (10.2, -5.0, 0.85), (6.8, -9.6, 0.9), (0.6, 1.4, 1.0), (-14.4, -2.5, 0.9), (3.2, 14.3, 0.9), (14.4, 4.2, 0.95), (-3.6, -14.2, 0.95)):
        a0 = q.random() * 120
        pts = []
        for k in range(3):
            for da, f in ((0, 0.3), (25, 0.9), (60, 1.08), (95, 0.9)):
                a = rad(a0 + k * 120 + da)
                pts.append((x + r * f * math.cos(a), y + r * f * math.sin(a), 2.05))
        decal(m, pts, "#5DB04C", tex="skin", c2="#2F8F58", ts=2)
    for x, y, r in ((8.0, 11.5, 0.6), (9.7, 9.7, 0.5), (-7.2, -10.4, 0.6), (-9.4, -8.4, 0.5), (-13.6, 13.8, 0.5), (13.4, -14.2, 0.5)):
        bloom(m, (x, y, 2.04), r, "#E9EBD0", mid="#E0B23A", n=5, cup=0.12, core=0.36, corn=4, spin_=q.random() * 90, tex="plain", dome=0.1, full=False)


@S.model(tris=500)
def GardensWall(m):
    m.piece("Body")
    # giant picket fence
    for i in range(5):
        x, h = (i - 2) * 3.2, 7.1 if i % 2 else 7.6
        m.box((x, -1.45, h / 2), (2.7, 0.85, h), CREAM, bevel=0, tex="wood", c2="#F3CDA2")
        m.plate((x, -1.45, h - 0.15), [(-1.5, 0), (1.5, 0), (1.5, 0.35), (0, 1.55), (-1.5, 0.35)], 1.05, SKY, tex="wood", c2=SKY2)
    for z in (2.9, 5.9):
        m.box((0, -2.15, z), (16, 0.6, 0.9), WOOD, bevel=0, tex="wood", c2=WOOD2)
    m.box((0, -0.85, 5.3), (16, 0.4, 0.8), WOOD, bevel=0, tex="wood", c2=WOOD2)
    # flower trough at its foot
    m.box((0, 0.85, 1.05), (16, 2.7, 2.1), CLAY, bevel=0, taper=(1, 1.12), tex="skin", c2=CLAY2, ts=0.9)
    m.box((0, 0.85, 2.25), (16, 3.3, 0.7), CLAYL, bevel=0, tex="skin", c2=CLAY2, ts=0.9)
    for i in range(5):
        x = (i - 2) * 3.2
        decal(m, [(x, 2.29, 0.45), (x + 0.65, 2.36, 1.1), (x, 2.43, 1.75), (x - 0.65, 2.36, 1.1)], GLAZE, n=(0, 1, 0), tex="glow")
        m.ball((x, 0.75, 2.75), (1.75, 1.25, (1.15, 1.45)[i % 2]), GREEN, tex="fur", c2=GREEN2, ts=1.3, soft="bush")
    for x, y, z, r, c, c2, n in ((-6.5, 1.55, 3.55, 0.85, PINK, PINK2, (0, 0.8, 1)), (-3.3, 1.2, 4.05, 0.75, "#FFF8EC", "#FFC4DC", (0.1, 0.6, 1)), (0.1, 1.6, 3.5, 0.9, PINK, PINK2, (0, 0.8, 1)), (3.1, 1.2, 4.05, 0.75, "#FFF8EC", "#FFC4DC", (-0.1, 0.6, 1)), (6.3, 1.55, 3.55, 0.85, PINK, PINK2, (0, 0.8, 1))):
        bloom(m, (x, y, z), r, c, normal=n, c2=c2, spin_=x * 20)


# ------------------------------------------------------------------ pillars
@S.model(tris=500)
def GardensCap(m):
    m.piece("Body")
    n = 18
    m.lathe((0, 0, 0), [(4.45, 0), (4.5, 0.75), (4.1, 0.85)], CREAM, sides=n, tex="skin", c2=CREAM2, smooth=False)
    m.lathe((0, 0, 0), [(4.0, 0.7), (5.7, 1.3), (6.0, 1.6), (6.0, 2.35), (5.75, 2.8), (5.35, 3.0)], SKY, sides=n, tex="skin", c2=SKY2, ts=1.2)
    crisp(m, 3)
    spin(m, (0, 0, 0), [(5.3, 3.02), (4.85, 3.03)], "#A5E2FF", sides=n, tex="plain", smooth=False)
    face_to(m, (0, 0, 1))
    spin(m, (0, 0, 0), [(4.2, 0.68), (5.72, 1.2)], "#FFD9C0", sides=n, tex="plain", smooth=False)
    for i, (x, y, r) in enumerate(((0.4, 0.3, 1.45), (-2.85, 2.1, 1.1), (2.95, 2.3, 0.95), (2.3, -2.6, 1.15), (-2.2, -2.75, 0.9), (0.2, 3.7, 0.7), (-3.9, -0.5, 0.6), (3.9, -0.2, 0.6), (0.2, -3.9, 0.6))):
        blob(m, x, y, 3.05, r, CREAMT, n=12, seed=i + 20, wob=0.05, tex="skin", c2="#F0B890")


@S.model(tris=250)
def GardensColumn(m):
    m.piece("Body")
    n = 14
    m.lathe((0, 0, 0), [(4.5, 0), (4.5, 0.8), (3.3, 0.95)], CREAM, sides=n, tex="skin", c2=CREAM2, smooth=False)
    p0, p1 = (3.55, 0.7), (4.1, 5.9)
    m.lathe((0, 0, 0), [p0, p1], "#FFA873", sides=n, tex="skin", c2="#EC5846", ts=0.9, smooth=False)
    m.lathe((0, 0, 0), [(4.0, 5.7), (4.5, 6.0), (4.5, 8)], "#FFC08E", sides=n, tex="skin", c2=CLAY2, ts=0.9, smooth=False)
    for i in range(n):
        if i % 2:
            side_decal(m, p0, p1, n, i, [(0.5, 0.3), (0.98, 0.52), (0.5, 0.74), (0.02, 0.52)], GLAZE, tex="glow")
        else:
            side_decal(m, p0, p1, n, i, [(0.5, 0.42), (0.75, 0.52), (0.5, 0.62), (0.25, 0.52)], GLAZEB, tex="glow")


@S.model(tris=800)
def GardensTower(m):
    m.piece("Body")
    n = 16
    p0, p1 = (4.35, 0.0), (4.95, 3.1)
    m.lathe((0, 0, 0), [p0, p1], CLAY, sides=n, tex="skin", c2=CLAY2, ts=0.9, smooth=False)
    m.lathe((0, 0, 0), [(4.8, 2.9), (5.5, 3.1), (5.6, 4.6), (4.9, 4.75)], CLAYL, sides=n, tex="skin", c2=CLAY2, ts=0.9, smooth=False)
    for i in range(n):
        side_decal(m, p0, p1, n, i, [(0.5, 0.24), (0.96, 0.52), (0.5, 0.8), (0.04, 0.52)], GLAZE if i % 2 else GLAZEB, tex="glow")
    m.lathe((0, 0, 0), [(4.2, 4.5), (4.7, 5.5)], GREEN, sides=n, tex="skin", c2=GREEN2)
    for i in range(10):
        a, lo = i * 36 + 18, i % 2
        c, c2 = ((PINK, PINK2), ("#FFC3DE", "#F068AE"))[lo]
        leaf(m, pol(3.6, a, 5.55 - 0.22 * lo), pol(7.25, a, 6.85 - 0.3 * lo), 4.5, c, lift=-0.42, thick=0.4, cup=0.1, shape=PETAL, tex="skin", c2=c2, ts=0.8)
    m.lathe((0, 0, 0), [(4.7, 5.3), (4.85, 5.75), (4.6, 6.0)], "#F4C870", sides=20, tex="skin", c2="#F59A3A", ts=1.2)
    crisp(m, 6)
    for i in range(15):
        p = pol(3.95, i * 24)
        blob(m, p.x, p.y, 6.04, 0.4, "#F5912A", n=6, seed=i, wob=0.05, tex="plain")
    blob(m, 0, 0, 6.04, 2.5, CREAMT, n=16, seed=2, wob=0.0, tex="skin", c2="#F2C98A")


# ------------------------------------------------------------------ gadgets
@S.model(tris=500)
def GardensBouncer(m):
    m.piece("Body")
    n = 14
    p0, p1 = (3.5, 0), (3.95, 0.95)
    m.lathe((0, 0, 0), [p0, p1, (4.1, 1.0), (4.1, 1.5), (3.6, 1.55), (3.5, 1.05), (0, 1.05)], CLAYL, sides=n, tex="skin", c2=CLAY2, ts=0.9, smooth=False)
    decal(m, [pol(3.56, i * 360 / n + 90, 1.16) for i in range(n)], SKY, tex="goo", c2=SKY2, ts=1.2)
    m.piece("Extra", joint=(0, 0, 1.1))
    pts = [(0.95 * math.cos(rad(60 * i)), 0.95 * math.sin(rad(60 * i)), 1.15 + 0.13 * i) for i in range(10)]
    m.tube(pts, 0.24, PINK, sides=4, curve=False, tex="plain")
    # lily pad with its notch at the back right
    k, a0, span = 14, 218, 326
    rings = [(0.0, 2.62), (2.45, 2.66), (3.2, 3.02), (3.25, 2.85), (2.4, 2.42), (0.0, 2.35)]
    bm = bmesh.new()
    rows = [[bm.verts.new(pol(r, a0 + span * i / k, z)) for i in range(k + 1)] if r else [bm.verts.new((0, 0, z))] for r, z in rings]
    for a, b in zip(rows, rows[1:]):
        for i in range(k):
            bm.faces.new(list(dict.fromkeys([a[i % len(a)], a[(i + 1) % len(a)], b[(i + 1) % len(b)], b[i % len(b)]])))
    for e in (0, k):
        bm.faces.new([r[e % len(r)] for r in rows])
    m._add(bm, (0, 0, 0), (0, 0, 0), "#86E8B0", tex="skin", c2="#2FB09A", smooth=False)
    for i in range(7):
        a = a0 + span * (i + 0.5) / 7
        decal(m, [(0, 0, 2.67), pol(0.9, a - 23, 2.68), pol(2.55, a, 2.73), pol(0.9, a + 23, 2.68)], "#ECE6BE", tex="plain")
    c = pol(2.3, 137, 2.72)  # resting on solid pad, between two star rays
    for i in range(6):
        a = 137 + i * 60  # the petals on the rim side rise more, over the pad's slope
        leaf(m, c, c + pol(1.15, a, 0.55 + 0.3 * max(0, math.cos(rad(i * 60)))), 0.95, "#FFB4D6", lift=-0.12, thick=0.14, cup=0.25, shape=SHORT, tex="skin", c2=PINK2)
    orb(m, c + Vector((0, 0, 0.3)), 0.36, SUN, u=6, v=4, tex="skin", c2=SUN2)


@S.model(tris=400)
def GardensMover(m):
    m.piece("Body")
    for i in range(6):
        c = (WOODL, WOOD)[i % 2]
        m.box((-4.8 + 1.92 * i, 0, 1.62), (1.86, 6.9, 0.76), c, bevel=0, tex="wood", c2=WOOD2)
    for s in (-1, 1):
        m.box((0, s * 3.3, 1.2), (11.8, 0.7, 0.8), SKY, bevel=0, tex="wood", c2=SKY2)
        for x in (-3.9, 3.9):
            m.cyl((x, s * 3.75, 1.0), 1.0, 0.55, CLAYL, rot=(90, 0, 0), sides=12, bevel=0, tex="skin", c2=CLAY2, ts=0.9, smooth=False)
            m.cyl((x, s * 3.8, 1.0), 0.45, 0.7, CREAM, rot=(90, 0, 0), sides=6, bevel=0, smooth=False)
        for k in (0, 1):
            x = s * (2.0 + 1.7 * k)
            decal(m, [(x, 1.9, 2.04), (x + s * 0.9, 1.9, 2.04), (x + s * 2.0, 0, 2.04), (x + s * 0.9, -1.9, 2.04), (x, -1.9, 2.04), (x + s * 1.1, 0, 2.04)], CREAMT, tex="skin", c2="#F0B890")


@S.model(tris=350)
def GardensCrumble(m):
    m.piece("Body")
    q = random.Random(11)
    m.lathe((0, 0, 0), [(2.7, 0), (3.6, 0.95), (3.55, 1.4), (0, 1.4)], "#7A2F40", sides=9, tex="plain", smooth=False)
    # shards of one big round plate
    n = 7
    ang = [i * 360 / n + q.uniform(-9, 9) for i in range(n)]
    inner = [pol(1.75 + q.uniform(-0.45, 0.4), a) for a in ang]

    def shard(pts, drop=0.0, tilt=(0, 0), gap=0.13, low=0.9, crack=None):
        c = sum(pts, Vector()) / len(pts)
        bm = bmesh.new()
        rows = []
        for z, g in ((low, gap + 0.25), (1.82, gap), (2.0, gap + 0.14)):
            rows.append([])
            for p in pts:
                d = p - c
                v = c + d * max(0.3, 1 - g / d.length)
                rows[-1].append(bm.verts.new((v.x, v.y, z - drop + tilt[0] * d.x + tilt[1] * d.y)))
        for a, b in zip(rows, rows[1:]):
            for i in range(len(pts)):
                j = (i + 1) % len(pts)
                bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new(rows[-1])
        bm.faces.new(rows[0])
        m._add(bm, (0, 0, 0), (0, 0, 0), "#F2E0C8", tex="shell", c2="#FF8A4C", ts=0.42, smooth=False)
        if crack is not None:  # jagged split across the top
            o, a = crack
            d, w = pol(1, a), pol(1, a + 90)
            v = [o - c + d * p + w * t for p, t in ((0, -0.15), (0.45, 0.12), (0.95, -0.22), (1.6, 0.02), (0.98, -0.36), (0.42, -0.08), (0, -0.34))]
            decal(m, [(c.x + q.x, c.y + q.y, 2.045 - drop + tilt[0] * q.x + tilt[1] * q.y) for q in v], "#7A2F40", tex="plain")

    shard(inner, crack=(pol(1.45, 20), 172))
    for i in range(n):
        j = (i + 1) % n
        a, b = ang[i], ang[j] + (360 if j == 0 else 0)
        r = 3.95
        if i == 2:  # a bite is already gone
            shard([inner[i], inner[j], pol(2.9, b - 4), pol(2.7, (a + b) / 2), pol(3.2, a + 6)], drop=0.18, tilt=(0.03, -0.03))
        else:
            shard([inner[i], inner[j], pol(r, b), pol(r + 0.15, (a + b) / 2), pol(r, a)], drop=0.02 + 0.05 * (i % 3), tilt=(q.uniform(-0.012, 0.012), q.uniform(-0.012, 0.012)), crack=(pol(3.72, (a + b) / 2 + 6), (a + b) / 2 + 188) if i in (0, 3, 4, 6) else None)
    # rubble lying in the bite, sunk into the dark base (top at 1.4)
    for f, r, w, h in ((0.3, 3.08, 0.5, 0.42), (0.56, 2.98, 0.62, 0.58), (0.8, 3.12, 0.4, 0.36)):
        m.box(pol(r, ang[2] + (ang[3] - ang[2]) * f, 1.28 + h / 2), (w, w * 0.85, h), "#F0A070", rot=(0, 0, 70 * f + 200 * r), bevel=0, taper=0.7, tex="plain")


@S.model(tris=800)
def GardensCannon(m):
    m.piece("Body")
    n = 14
    m.lathe((0, -0.6, 0), [(3.9, 0), (4.3, 0.35), (4.3, 0.95), (4.15, 1.1)], CLAY, sides=n, tex="skin", c2=CLAY2, ts=0.9, smooth=False)
    piv = Vector((0, -0.8, 3.95))
    for s in (-1, 1):
        m.plate((s * 3.05, piv.y, 0.8), [(-2.0, 0), (2.0, 0), (1.35, 2.3), (0.95, 3.6), (0.4, 4.0), (-0.4, 4.0), (-0.95, 3.6), (-1.35, 2.3)], 0.6, WOOD, rot=(0, 0, 90), tex="wood", c2=WOOD2)
        m.cyl((s * 3.45, piv.y, piv.z), 0.62, 0.35, SUN, rot=(0, 90, 0), sides=8, bevel=0, tex="metal", c2=SUN2, smooth=False)
    m.piece("Head", joint=piv)
    el = 42
    dr, up = Vector((0, math.cos(rad(el)), math.sin(rad(el)))), Vector((0, -math.sin(rad(el)), math.cos(rad(el))))
    rot = (el - 90, 0, 0)

    def at(x, u, w):
        return piv + Vector((x, 0, 0)) + up * u + dr * w

    spin(m, piv, [(0, -2.7), (2.3, -2.7), (2.65, -2.4), (2.6, 0.0), (1.95, 0.7), (1.9, 2.6), (2.8, 3.6), (2.8, 3.95), (2.05, 4.0)], SKY, rot=rot, sides=n, tex="metal", c2=SKY2)
    spin(m, piv, [(2.06, 4.03), (1.72, 2.7), (1.72, 0.9), (0, 0.8)], "#4F7BE0", rot=rot, sides=n, flip=True, tex="plain")
    for w0, w1, r0, r1, c, c2 in ((-2.2, -1.7, 2.73, 2.72, SUN, SUN2), (-0.65, -0.1, 2.71, 2.69, SUN, SUN2)):
        spin(m, piv, [(r0, w0), (r1, w1)], c, rot=rot, sides=n, tex="metal", c2=c2, smooth=False)
    m.torus(at(0, 0, 3.86), 2.72, 0.24, PINK, rot=rot, sides=n, ring=4, tex="skin", c2=PINK2)
    spin(m, piv, [(2.66, 4.03), (2.04, 4.05)], "#FFE9C8", rot=rot, sides=n, tex="plain", smooth=False)
    face_to(m, dr)
    for i in range(12):
        x, u = 2.33 * math.sin(rad(30 * i + 15)), 2.33 * math.cos(rad(30 * i + 15))
        decal(m, [at(x + 0.19 * math.sin(rad(60 * k)), u + 0.19 * math.cos(rad(60 * k)), 4.09) for k in range(6)], "#3A62C8", n=dr, tex="glow")
    m.tube([at(0, 2.3, -2.3), at(0, 4.0, -2.7), at(0, 4.6, -0.9), at(0, 3.5, 1.0), at(0, 2.15, 2.1)], 0.34, WOOD, sides=5, tex="wood", c2=WOOD2)


# ------------------------------------------------------------------ decorations
def mound(m, r, h, sides=10, x=0, y=0):
    m.lathe((x, y, 0), [(r, 0), (r * 0.82, h * 0.7), (r * 0.4, h), (0, h)], SOIL, sides=sides, tex="stone", c2=SOIL2, ts=1.4, smooth=False)


@S.model(tris=500)
def GardensPropSunflower(m):
    m.piece("Body")
    mound(m, 1.9, 0.7)
    c = Vector((0.1, 0.9, 9.4))
    nn = Vector((0.1, 0.75, 1.0)).normalized()
    m.tube([(0, -0.1, 0.4), (-0.35, -0.5, 3.4), (0.15, -0.7, 6.6), c - nn * 0.3], [0.5, 0.42, 0.36, 0.42], "#7CC94A", sides=6, tex="wood", c2=GREEN2)
    for z, a, ln in ((2.4, 70, 3.6), (3.9, -75, 3.5), (5.6, 140, 2.6)):
        b = Vector((-0.15, -0.5, z))
        leaf(m, b, b + pol(ln, a, 0.8), 2.3, "#86D048", lift=0.75, thick=0.26, c2=GREEN2, shape=[0.25, 0.9, 1.0, 0.6, 0])
    bloom(m, c, 3.2, SUN2, normal=nn, n=11, cup=0.08, back=True, core=0, tex="skin", c2="#D9541E")
    bloom(m, c + nn * 0.28, 3.0, SUN, normal=nn, n=11, cup=0.18, back=True, core=0, spin_=16, tex="skin", c2="#FFA51F")
    e = nn.to_track_quat("Z", "Y").to_euler()
    m.lathe(c + nn * 0.2, [(1.5, 0), (1.55, 0.45), (1.1, 0.78), (0, 0.86)], "#A4583A", rot=tuple(math.degrees(x) for x in e), sides=12, tex="scales", c2="#5A2438", ts=2.2)


@S.model(tris=500)
def GardensPropFlowerpot(m):
    m.piece("Body")
    n = 12
    p0, p1 = (1.45, 0), (2.05, 2.5)
    m.lathe((0, 0, 0), [p0, p1], CLAY, sides=n, tex="skin", c2=CLAY2, ts=0.9, smooth=False)
    m.lathe((0, 0, 0), [(1.95, 2.35), (2.4, 2.5), (2.45, 3.4), (2.05, 3.45), (1.95, 3.1), (0, 3.2)], CLAYL, sides=n, tex="skin", c2=CLAY2, ts=0.9, smooth=False)
    decal(m, [pol(2.02, i * 30, 3.24) for i in range(n)], SOIL, tex="stone", c2=SOIL2, ts=1.6)
    for i in range(n):
        side_decal(m, p0, p1, n, i, [(0.0, 0.35), (0.5, 0.75), (1.0, 0.35), (0.5, 0.52)], GLAZE, tex="glow")
    for a, r, h, c, c2 in ((30, 1.1, 6.1, PINK, PINK2), (150, 0.95, 7.8, "#FFF6E6", "#FFC2A8"), (268, 1.15, 6.6, SKY, SKY2)):
        b, t = pol(0.5, a, 3.1), pol(r * 1.25, a, h - 1.0)
        m.tube([b, (b + t) / 2 + pol(-0.1, a), t], [0.2, 0.17, 0.18], "#7CC94A", sides=5, curve=False, tex="plain")
        bloom(m, t, 1.45, c, normal=(0.55 * math.sin(rad(a)), 0.5 + 0.2 * math.cos(rad(a)), 1), n=6, cup=0.34, back=True, core=0.36, c2=c2, spin_=a)
    for a, ln in ((75, 2.9), (135, 2.4), (200, 2.8), (318, 2.9)):
        leaf(m, pol(0.7, a, 3.0), pol(ln, a, 3.7), 1.5, "#86D048", lift=0.85, thick=0.2, c2=GREEN2, shape=[0.4, 1.0, 0.8, 0])


@S.model(tris=500)
def GardensPropTrowel(m):
    m.piece("Body")
    mound(m, 2.3, 0.8, 11)
    M = Matrix.Translation((0, 0, 0.1)) @ Euler((rad(16), rad(12), rad(12))).to_matrix().to_4x4()

    def P(x, y, z):
        return M @ Vector((x, y, z))

    # scooped blade, point in the soil
    rows, bm = [], bmesh.new()
    for z, w, b in ((0.2, 0.35, 0.1), (1.2, 1.05, 0.3), (2.5, 1.55, 0.5), (3.5, 1.6, 0.45), (4.15, 0.55, 0.0)):
        front = [bm.verts.new(P(x * w, b * x * x * 1.3 + 0.16, z)) for x in (-1, -0.45, 0.45, 1)]
        back = [bm.verts.new(P(x * w * 0.97, b * x * x * 1.3 - 0.16, z)) for x in (1, 0.45, -0.45, -1)]
        rows.append(front + back)
    for a, b in zip(rows, rows[1:]):
        for i in range(8):
            bm.faces.new((a[i], a[(i + 1) % 8], b[(i + 1) % 8], b[i]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), SKY, tex="metal", c2=SKY2, smooth=False)
    m.tube([P(0, 0.2, 2.55), P(0, 0.3, 2.95), P(0, 0.22, 4.2), P(0, -0.05, 5.1)], [0.08, 0.22, 0.32, 0.3], "#E6ECF6", sides=8, curve=False, tex="metal", c2="#8E9CC8")
    rot = tuple(math.degrees(x) for x in M.to_euler())
    m.lathe(P(0, 0, 4.9), [(0.5, 0), (0.62, 0.25), (0.62, 0.7), (0.45, 0.8)], PINK, rot=rot, sides=9, tex="skin", c2=PINK2, smooth=False)
    m.lathe(P(0, 0, 5.6), [(0.42, 0), (0.62, 0.9), (0.5, 1.7), (0.66, 2.3), (0.5, 2.75), (0, 2.9)], WOOD, rot=rot, sides=9, tex="wood", c2=WOOD2)
    for x, y, r in ((1.9, 1.4, 0.55), (-2.0, 1.2, 0.42), (-1.2, -1.9, 0.5), (2.3, -0.8, 0.35)):
        m.lathe((x * 0.93, y * 0.93, 0), [(r * 1.25, 0), (r * 1.15, r * 0.5), (r * 0.7, r * 1.15), (0, r * 1.3)], SOIL, rot=(0, 0, x * 50), sides=6, tex="stone", c2=SOIL2, ts=1.4, smooth=False)
    for s in (-1, 1):
        leaf(m, (-0.9, 1.5, 0.45), Vector((-0.9, 1.5, 1.15)) + pol(1.0, s * 60 + 10), 0.7, "#96DC50", lift=0.25, thick=0.16, c2=GREEN2, shape=SHORT)


@S.model(tris=500)
def GardensPropDaisies(m):
    m.piece("Body")
    for i, a in enumerate((10, 75, 130, 190, 250, 310)):
        leaf(m, pol(0.2, a, 0.1), pol(2.3 + 0.3 * (i % 2), a, 0.35), 1.15, "#6FBE46", lift=0.55, thick=0.2, c2=GREEN2, shape=[0.3, 1.0, 0.8, 0])
    for x, y, z, r, nn in ((0.15, 0.1, 3.3, 1.65, (0.1, 0.45, 1)), (1.5, 1.0, 2.0, 1.25, (0.55, 0.6, 1)), (-1.4, 0.7, 2.3, 1.3, (-0.6, 0.45, 1))):
        c, nv = Vector((x, y, z)), Vector(nn).normalized()
        m.tube([(x * 0.25, y * 0.25 - 0.1, 0.1), (x * 0.55, y * 0.4 - 0.2, z * 0.5), c], [0.19, 0.16, 0.17], "#7CC94A", sides=5, curve=False, tex="plain")
        bloom(m, c, r, "#FFFBEF", normal=nv, n=9, cup=0.12, back=True, core=0, c2="#FFC9DD", spin_=x * 30)
        e = nv.to_track_quat("Z", "Y").to_euler()
        m.lathe(c, [(r * 0.38, 0), (r * 0.36, r * 0.2), (0, r * 0.34)], SUN, rot=tuple(math.degrees(k) for k in e), sides=8, tex="scales", c2=SUN2, ts=1.5)


@S.model(tris=500)
def GardensPropCroquet(m):
    m.piece("Body")
    m.tube([(-1.9, -0.8, 0), (-1.9, -0.8, 2.6), (-1.3, -0.8, 3.7), (0, -0.8, 4.1), (1.3, -0.8, 3.7), (1.9, -0.8, 2.6), (1.9, -0.8, 0)], 0.3, CREAM, sides=6, curve=False, tex="metal", c2=CREAM2)
    for s in (-1, 1):
        m.cyl((s * 1.9, -0.8, 1.1), 0.4, 0.9, PINK, sides=6, bevel=0, tex="skin", c2=PINK2, smooth=False)
    orb(m, (0.2, 1.0, 1.15), 1.15, SKY, u=12, v=8, tex="wood", c2=SKY2)
    spin(m, (0.2, 1.0, 1.15), [(1.12, -0.28), (1.2, -0.2), (1.2, 0.2), (1.12, 0.28)], CREAM, rot=(60, 20, 0), sides=12, tex="skin", c2=CREAM2)
    orb(m, (2.6, 0.9, 0.8), 0.8, PINK, u=9, v=6, tex="wood", c2=PINK2)
    # mallet resting on the hoop
    a, b = Vector((-2.5, 1.35, 1.0)), Vector((0.9, -1.6, 4.9))
    m.tube([a, b], [0.2, 0.24], WOOD, sides=6, curve=False, tex="wood", c2=WOOD2)
    d = Vector((0.75, 0.66, -0.15)).normalized()
    e = tuple(math.degrees(x) for x in d.to_track_quat("Z", "Y").to_euler())
    m.lathe(a, [(0.72, -1.4), (0.75, 1.4)], CLAYL, rot=e, sides=9, tex="wood", c2=CLAY2, smooth=False)
    for t in (-1.0, 1.0):
        spin(m, a, [(0.7, t - 0.2), (0.79, t - 0.18), (0.79, t + 0.18), (0.7, t + 0.2)], CREAM, rot=e, sides=9, tex="plain", smooth=False)


S.run()
