"""Cocoa world kit: a planet made of chocolate bars, caramel, wafers and gold foil.

The ground is calm milk chocolate, so every standing top is white chocolate, caramel gold or toffee.
Red paper and gold foil are the accents; no icing and no pastel, that is the Candy planet.
"""

import math
import os
import random
import sys

import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

S = kit.Set("cocoa_env")

# colour, richer second colour
GROUND = ("#6E3D25", "#5A2B20")
MILK = ("#A8643A", "#7A3526")
DARK = ("#74402A", "#4A2028")
WHITE = ("#FFEBC8", "#F2C488")
CARAMEL = ("#FFAE2E", "#E8701E")
TOFFEE = ("#FFA03A", "#D85A1C")
WAFER = ("#F6C77C", "#D18744")
FOIL = ("#FFD24A", "#EE8E26")
RED = ("#EC3450", "#A81455")
TEAL = ("#27B9C4", "#1B72B4")
MALLOW = ("#FFF6EC", "#FFD2D0")
LEAF = ("#7CC53E", "#1F8C5C")


# ------------------------------------------------------------------ kit workarounds (this script only)
# Open shells (no hidden undersides) save a third of the triangles, but the kit's "is it buried" test needs closed
# shapes: an open top would delete everything below it. Open parts are therefore invisible to that test.
_kit_tree, _KitPainter, LIGHT = kit._tree, kit.Painter, {}


def _tree(ob):
    if ob.data.get("open"):
        return BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])
    return _kit_tree(ob)


class _Painter(_KitPainter):
    """The painted light gets darker towards the floor. Stacked columns need it even: LIGHT["height"] = 0.01."""

    def __init__(self, radius, height):
        super().__init__(radius, LIGHT.pop("height", height))


kit._tree, kit.Painter = _tree, _Painter


# ------------------------------------------------------------------ mesh helpers
def rad(a):
    return math.radians(a)


def place(loc=(0, 0, 0), rot=(0, 0, 0)):
    return Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4()


def look(loc, normal, spin=0):
    """Matrix whose Z axis is the surface normal."""
    k = Vector(normal).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(rad(spin), 4, "Z")
    k.translation = Vector(loc)
    return k


def mesh(m, verts, faces, col, M=None, smooth=False, solid=False, **kw):
    """Part from raw verts and faces, keeping my own face directions (outside = counter-clockwise)."""
    verts = [tuple(M @ Vector(v)) if M else tuple(v) for v in verts]
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    kw.setdefault("c2", col[1])
    m._add(bm, (0, 0, 0), (0, 0, 0), col[0], smooth=smooth, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    me.clear_geometry()
    me.from_pydata(verts, [], faces)
    me.update()
    for f in me.polygons:
        f.use_smooth = smooth
    if not solid:
        me["open"] = 1
    return m


def bridge(ia, ib):
    """Faces between ring ia (outer or lower) and ring ib (inner or upper); counts may differ."""
    na, nb = len(ia), len(ib)
    if nb == 1:
        return [(ia[i], ia[(i + 1) % na], ib[0]) for i in range(na)]
    if na == 1:
        return [(ia[0], ib[(i + 1) % nb], ib[i]) for i in range(nb)]
    if na == nb:
        return [(ia[i], ia[(i + 1) % na], ib[(i + 1) % nb], ib[i]) for i in range(na)]
    out, i, j = [], 0, 0
    while i < na or j < nb:
        if j >= nb or (i < na and (i + 1) / na <= (j + 1) / nb):
            out.append((ia[i % na], ia[(i + 1) % na], ib[j % nb]))
            i += 1
        else:
            out.append((ia[i % na], ib[(j + 1) % nb], ib[j % nb]))
            j += 1
    return out


def loft(m, rings, col, top=False, bottom=False, M=None, **kw):
    """Skin over rings listed from low/outside to high/inside, each counter-clockwise seen from above."""
    verts, idx, faces = [], [], []
    for r in rings:
        idx.append(list(range(len(verts), len(verts) + len(r))))
        verts += r
    for a, b in zip(idx, idx[1:]):
        faces += bridge(a, b)
    if top and len(idx[-1]) > 2:
        faces.append(tuple(idx[-1]))
    if bottom and len(idx[0]) > 2:
        faces.append(tuple(reversed(idx[0])))
    return mesh(m, verts, faces, col, M, **kw)


def ring(r, z, n, start=0.0):
    """n = number of even points, or a list of positions 0..1 round the circle."""
    ts = n if hasattr(n, "__len__") else [i / n for i in range(n)]
    return [(r * math.cos(rad(start) + 2 * math.pi * t), r * math.sin(rad(start) + 2 * math.pi * t), z) for t in ts]


def squircle(h, r, n, z=0.0, d=None):
    """Points round a rounded rectangle (half sizes h, d) starting at +X. n = count, or a list of positions 0..1."""
    d = d or h
    seg = [((h, -d + r), (h, d - r)), ((h - r, d), (-h + r, d)), ((-h, d - r), (-h, -d + r)), ((-h + r, -d), (h - r, -d))]
    corner = [(h - r, d - r, 0), (-h + r, d - r, 90), (-h + r, -d + r, 180), (h - r, -d + r, 270)]
    pts = []
    for k in range(4):
        u, v = (Vector(p) for p in seg[k])
        cx, cy, s = corner[k]
        pts += [u.lerp(v, i / 24) for i in range(24)]
        pts += [Vector((cx + r * math.cos(rad(s + 90 * i / 24)), cy + r * math.sin(rad(s + 90 * i / 24)))) for i in range(24)]
    pts = pts[12:] + pts[:12]  # start in the middle of the +X side
    dist = [0]
    for u, v in zip(pts, pts[1:] + pts[:1]):
        dist.append(dist[-1] + (v - u).length)
    out, j = [], 0
    for t in n if hasattr(n, "__len__") else [i / n for i in range(n)]:
        t *= dist[-1]
        while dist[j + 1] < t:
            j += 1
        u, v = pts[j], pts[(j + 1) % len(pts)]
        p = u.lerp(v, (t - dist[j]) / max(1e-6, dist[j + 1] - dist[j]))
        out.append((p.x, p.y, z))
    return out


def grow(pts, d, z=None):
    """Push a ring outwards by d (number or one per point), optionally at a new height (number or list)."""
    n, out = len(pts), []
    for i, p in enumerate(pts):
        u, v = Vector(p[:2]) - Vector(pts[i - 1][:2]), Vector(pts[(i + 1) % n][:2]) - Vector(p[:2])
        t = (u.normalized() + v.normalized()).normalized()
        k = d[i] if hasattr(d, "__len__") else d
        h = p[2] if z is None else z[i] if hasattr(z, "__len__") else z
        out.append((p[0] + t.y * k, p[1] - t.x * k, h))
    return out


def drips(n, seed, short=0.6, long=(1.0, 1.9)):
    """n drips as (positions 0..1, lengths): each one is a steep-sided tongue, then a flat gap."""
    rnd, ts, lens = random.Random(seed), [], []
    for i in range(n):
        w, k = rnd.uniform(0.4, 0.56), rnd.uniform(*long)
        for t, x in ((0.0, short), (0.13, k), (0.13 + w, k * rnd.uniform(0.84, 1.0)), (0.26 + w, short + rnd.uniform(0, 0.08))):
            ts.append((i + t) / n)
            lens.append(x)
    return ts, lens


def icing(m, outline, zt, lens, col, hole=None, bev=0.3, lip=0.4, **kw):
    """Thick icing poured over a cake: flat top at zt, rounded shoulder, drips running down the side."""
    fat = [0.0 if x < min(lens) + 0.2 else 0.1 for x in lens]
    rings = [
        grow(outline, -lip, [zt - x + 0.12 for x in lens]),
        grow(outline, fat, [zt - x for x in lens]),
        grow(outline, 0, zt - bev),
        grow(outline, -bev, zt),
    ]
    if hole:
        rings.append(hole)
    return loft(m, rings, col, top=not hole, **kw)


def pearls(m, items, r, n=6, **kw):
    """items = (matrix, colour): half balls sitting on a surface, 3 * n triangles each, one part per colour."""
    by = {}
    for M, col in items:
        by.setdefault(col, []).append(M)
    for col, ms in by.items():
        verts, faces = [], []
        for M in ms:
            b = len(verts)
            verts += [tuple(M @ Vector(p)) for p in ring(r, 0, n) + ring(r * 0.72, r * 0.68, n, start=180 / n) + [(0, 0, r)]]
            for i in range(n):
                j = (i + 1) % n
                faces += [(b + i, b + j, b + n + i), (b + j, b + n + j, b + n + i), (b + n + i, b + n + j, b + 2 * n)]
        mesh(m, verts, faces, col, smooth=True, **kw)
    return m


def gumdrop(m, loc, r, h, col, n=10, rot=(0, 0, 0), **kw):
    kw.setdefault("tex", "skin")
    prof = [(1.0, 0.0), (0.98, 0.14), (0.74, 0.84), (0.56, 0.97)]
    return loft(m, [ring(r * a, h * b, n) for a, b in prof] + [[(0, 0, h)]], col, M=place(loc, rot), smooth=True, **kw)


def dollop(m, loc, r, h, col, lobes=5, **kw):
    """Star-nozzle cream peak: lobed rings that twist as they climb."""
    rings = []
    for i, (a, b) in enumerate(((1.0, 0.0), (0.98, 0.3), (0.56, 0.68))):
        rings.append([(x * (0.76 if k % 2 else 1), y * (0.76 if k % 2 else 1), z) for k, (x, y, z) in enumerate(ring(r * a, h * b, lobes * 2, start=24 * i))])
    return loft(m, rings + [[(0, 0, h)]], col, M=place(loc), smooth=True, tex="skin", **kw)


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


def loop(n, r, wob=0.0, seed=1, x=0.0, y=0.0, sq=1.0, turn=0.0):
    """Uneven round blob outline."""
    g = random.Random(seed)
    return [(x + r * (1 + g.uniform(-wob, wob)) * math.cos(rad(turn + 360 * i / n)), y + sq * r * (1 + g.uniform(-wob, wob)) * math.sin(rad(turn + 360 * i / n))) for i in range(n)]


def flat(m, polys, z, col, M=None, **kw):
    """Outlines (x, y) painted on a level top at height z (or in the plane of M)."""
    verts, faces = [], []
    for p in polys:
        p = ccw(list(p))
        faces.append(tuple(range(len(verts), len(verts) + len(p))))
        verts += [(q[0], q[1], z) for q in p]
    return mesh(m, verts, faces, col, M, **kw)


def strip(pts, w, closed=False):
    """Quads along a line: grooves, cracks, chevrons. w = half width, one number or one per point."""
    n, out, rows = len(pts), [], []
    for i in range(n):
        a = Vector(pts[i - 1] if closed or i else pts[0])
        b = Vector(pts[(i + 1) % n] if closed or i < n - 1 else pts[-1])
        c, k = Vector(pts[i]), w[i] if hasattr(w, "__len__") else w
        u, v = (c - a), (b - c)
        u = u.normalized() if u.length else v.normalized()
        v = v.normalized() if v.length else u
        t = (u + v).normalized()
        k /= max(0.5, t.dot(u))
        rows.append(((c.x - t.y * k, c.y + t.x * k), (c.x + t.y * k, c.y - t.x * k)))
    for i in range(n if closed else n - 1):
        a, b = rows[i], rows[(i + 1) % n]
        out.append([a[1], b[1], b[0], a[0]])
    return out


def oval(a, b, n=12, x=0.0, y=0.0, turn=0.0):
    c, s = math.cos(rad(turn)), math.sin(rad(turn))
    p = [(a * math.cos(2 * math.pi * i / n), b * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in p]


def pillows(m, rects, col, M=None, g=0.12, b=0.4, d=0.4, **kw):
    """Chocolate-bar segments standing out of a surface: rects = (x0, x1, y0, y1) in the plane of M."""
    verts, faces = [], []
    for x0, x1, y0, y1 in rects:
        k = len(verts)
        for i, z in ((g, 0), (g + b, d)):
            verts += [(x0 + i, y0 + i, z), (x1 - i, y0 + i, z), (x1 - i, y1 - i, z), (x0 + i, y1 - i, z)]
        faces += [(k + 4, k + 5, k + 6, k + 7)] + [(k + i, k + (i + 1) % 4, k + (i + 1) % 4 + 4, k + i + 4) for i in range(4)]
    return mesh(m, verts, faces, col, M, **kw)


def turnery(m, prof, n, col, M=None, start=0.0, **kw):
    """Lathe from (radius, z) points listed low/outside to high/inside; radius 0 closes it to a point."""
    kw.setdefault("smooth", True)
    return loft(m, [ring(r, z, n, start) if r else [(0, 0, z)] for r, z in prof], col, M=M, **kw)


def frond(m, base, tip, w, col, sag=0.25, up=(0, 0, 1), **kw):
    """Simple closed leaf from base to tip, folded along its middle, 12 triangles."""
    a, b = Vector(base), Vector(tip)
    d = b - a
    side = d.cross(Vector(up)).normalized()
    n = side.cross(d).normalized()
    at = lambda t, s, h: a + d * t + side * w * s + n * h
    v = [a, at(0.3, 0.8, -0.1 * w), at(0.62, 1, -0.2 * w), b - n * sag, at(0.62, -1, -0.2 * w), at(0.3, -0.8, -0.1 * w), at(0.48, 0, 0.28 * w), at(0.48, 0, -0.45 * w)]
    f = [(i, (i + 1) % 6, 6) for i in range(6)] + [((i + 1) % 6, i, 7) for i in range(6)]
    kw.setdefault("tex", "leaf")
    return mesh(m, v, f, col, solid=True, **kw)


def rrect(h, r, d=None, k=3):
    """Rounded rectangle (half sizes h, d) whose points sit on its corners: k points per corner, evenly placed."""
    d, out = d or h, []
    for sx, sy, a in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(k):
            t = rad(a + 90 * i / (k - 1))
            out.append((sx * (h - r) + r * math.cos(t), sy * (d - r) + r * math.sin(t), 0.0))
    return out


# ------------------------------------------------------------------ chocolate bits
def bean(m, a, z, col, crease, x=0.0, y=0.0, turn=0.0, M=None, n=12, h=0.02, **kw):
    """Painted cocoa bean: an oval with a wavy split along it. a = half length."""
    kw.setdefault("tex", "skin")
    flat(m, [oval(a, a * 0.64, n, x, y, turn)], z, col, M, **kw)
    c, s = math.cos(rad(turn)), math.sin(rad(turn))
    line = [(x + (u * c - v * s) * a, y + (u * s + v * c) * a) for u, v in ((-0.86, 0.02), (-0.42, 0.15), (0, 0), (0.42, -0.15), (0.86, -0.02))]
    return flat(m, strip(line, [0.03 * a, 0.1 * a, 0.11 * a, 0.1 * a, 0.03 * a]), z + h, crease, M)


def coin(m, M, r, w, n=10, back=False):
    """Gold-foil chocolate coin, its face at the origin of M looking along Z, w thick."""
    rings = [ring(r, -w, n), ring(r, -0.12 * r, n), ring(r * 0.88, 0, n)]
    loft(m, rings, FOIL, top=True, bottom=back, M=M, tex="metal")
    flat(m, [oval(r * 0.66, r * 0.66, 8)], 0.03, CARAMEL, M, tex="metal")
    return flat(m, [star(r * 0.55)], 0.06, WHITE, M)


# ------------------------------------------------------------------ ground, wall, platforms
@S.model(tris=300, res=1024)
def CocoaTile(m):
    m.piece("Body")
    h = 16.0
    sq = [(-h, -h), (h, -h), (h, h), (-h, h)]
    loft(m, [[(x, y, 0) for x, y in sq], [(x, y, 1.8) for x, y in sq]], ("#5E3220", "#46221E"), top=True, tex="plain", smooth=True)
    pillows(m, [(-16 + 8 * i, -8 + 8 * i, -16 + 8 * j, -8 + 8 * j) for i in range(4) for j in range(4)], GROUND, place((0, 0, 1.8)), g=0.14, b=0.4, d=0.2, tex="skin", ts=5)
    for x, y, t in ((-12, 4, 35), (-4, -12, -30), (4, 12, 70), (12, -4, 20), (4, -4, -55)):
        bean(m, 2.1, 2.01, ("#7B472C", "#67331F"), ("#54291D", "#54291D"), x, y, t, n=10, ts=5)
    for x, y, r, s in ((-7.6, 8.3, 1.75, 5), (8.4, 7.6, 1.2, 9), (-8.5, -7.4, 1.0, 2)):
        p = loop(9, r, 0.16, s, x, y)
        loft(m, [[(*q, 1.82) for q in p], [(*q, 2.05) for q in offset(p, -0.16)]], ("#A9642B", "#8A4524"), top=True, smooth=True, tex="goo", ts=4)


@S.model(tris=500)
def CocoaWall(m):
    m.piece("Body")
    # chocolate bar standing on its edge, unwrapped at the top
    y0 = 1.75
    box = [(-8, y0, 4), (8, y0, 4), (8, y0, 8.6), (-8, y0, 8.6), (-8, -y0, 4), (8, -y0, 4), (8, -y0, 8.6), (-8, -y0, 8.6)]
    mesh(m, box, [(1, 0, 3, 2), (4, 5, 6, 7), (3, 7, 6, 2), (0, 4, 7, 3), (5, 1, 2, 6)], DARK, tex="plain")
    cols = [(-8 + 4 * i, -4 + 4 * i) for i in range(4)]
    for s in (1, -1):
        pillows(m, [(a, b, 5.6, 8.6) for a, b in cols], MILK, look((0, s * y0, 0), (0, s, 0)), b=0.45, d=0.45, tex="skin", ts=0.9)
    pillows(m, [(a, b, -y0, y0) for a, b in cols], MILK, place((0, 0, 8.6)), b=0.45, d=0.4, tex="skin", ts=0.9)
    # paper sleeve with torn foil
    low, high = 2.3, 2.42
    zig = [5.9, 6.7, 6.0, 6.9, 5.8, 6.6, 6.1, 7.0, 5.9, 6.5, 6.0, 6.8, 5.9]
    for s in (1, -1):
        xs = [-8 + 16 * i / 12 for i in range(13)]
        verts, faces = [], []
        for x, z in zip(xs, zig if s > 0 else zig[::-1]):
            verts += [(x, s * low, 4.9), (x, s * high, z), (x, s * 1.7, z - 0.5)]
        for i in range(12):
            for j in range(2):
                q = (3 * i + j, 3 * i + 3 + j, 3 * i + 4 + j, 3 * i + 1 + j)
                faces.append(q if s < 0 else q[::-1])
        mesh(m, verts, faces, FOIL, tex="metal", ts=1.2)
        M = look((0, s * low, 0), (0, s, 0))
        flat(m, [square(16, 5.0, y=2.5)], 0, RED, M, tex="cloth", ts=0.8)
        flat(m, [square(16, 0.35, y=0.75), square(16, 0.35, y=4.25)], 0.03, FOIL, M, tex="metal")
        flat(m, [square(11.4, 2.7, 0.5, y=2.5)], 0.05, WHITE, M, tex="skin")
        word = []
        for x, c in zip((-4.2, -2.1, 0, 2.1, 4.2), "COCOA"):
            b = lambda x0, x1, z0, z1: [(x + x0, 2.5 + z0), (x + x1, 2.5 + z0), (x + x1, 2.5 + z1), (x + x0, 2.5 + z1)]
            word += [b(-0.75, -0.25, -0.95, 0.95), b(-0.25, 0.75, 0.5, 0.95)]
            word += [b(-0.25, 0.75, -0.95, -0.5)] if c != "A" else [b(-0.25, 0.25, -0.25, 0.15)]
            word += [b(0.25, 0.75, -0.5 if c == "O" else -0.95, 0.5)] if c != "C" else []
        flat(m, word, 0.08, DARK, M, tex="plain")
    for x in (-8, 8):
        s = 1 if x > 0 else -1
        flat(m, [square(4.6, 5.0, y=2.5)], 0, RED, look((x * 0.9995, 0, 0), (s, 0, 0)), tex="cloth")


@S.model(tris=500)
def CocoaCap(m):
    m.piece("Body")
    o = rrect(5.9, 1.3)
    loft(m, [grow(o, -0.9, 0), grow(o, -0.45, 0.35), grow(o, -0.45, 1.0)], MILK, tex="skin", ts=1.2)
    loft(m, [grow(o, -0.6, 0.85), grow(o, 0.02, 1.15), grow(o, 0.02, 1.4), grow(o, -0.5, 1.7)], CARAMEL, smooth=True, tex="goo", ts=1.2)
    loft(m, [grow(o, -0.45, 1.55), grow(o, -0.45, 2.7)], MILK, tex="skin", ts=1.2)
    ts, lens = drips(8, 5, 0.6, (1.1, 1.7))
    icing(m, squircle(5.85, 1.3, ts), 3.0, lens, WHITE, bev=0.28, tex="skin", ts=1.1)
    flat(m, strip([p[:2] for p in rrect(4.75, 1.0)], 0.2, closed=True), 3.015, CARAMEL, tex="goo")
    bean(m, 3.5, 3.015, CARAMEL, DARK, turn=28, n=16, tex="goo", ts=1.2)


@S.model(tris=250)
def CocoaColumn(m):
    LIGHT["height"] = 0.01  # even light from top to bottom: columns stack
    m.piece("Body")
    q = square(8.3)
    loft(m, [[(x, y, 0) for x, y in ccw(q)], [(x, y, 8) for x, y in ccw(q)]], DARK, top=True, tex="skin", ts=1.2)
    for k, d in enumerate(((0, 1, 0), (1, 0, 0), (0, -1, 0), (-1, 0, 0))):
        M = look(Vector(d) * 4.15, d)
        for c, col in enumerate((WHITE, MILK)):
            pillows(m, [(-4.15 + 4.15 * i, 4.15 * i, 4 * j, 4 + 4 * j) for i in (0, 1) for j in (0, 1) if (i + j) % 2 == c], col, M, g=0.1, b=0.5, d=0.35, tex="skin", ts=1.1)


def truffle(m, loc, r, n=8, start=0):
    """Foil-wrapped ball in a brown paper cup."""
    M = place(loc)
    cup = lambda q, z: [(x * (1 if i % 2 else 0.86), y * (1 if i % 2 else 0.86), z) for i, (x, y, _) in enumerate(ring(q, z, 2 * n, start))]
    loft(m, [cup(r * 0.8, 0), cup(r * 1.14, r * 0.62), ring(r * 0.86, r * 0.5, n, start)], DARK, M=M, tex="cloth")
    prof = [(0.72, 0.42), (1.0, 0.85), (0.8, 1.42), (0.4, 1.72)]
    return loft(m, [ring(r * a, r * b, n, start + 22 * i) for i, (a, b) in enumerate(prof)] + [[(0, 0, r * 1.78)]], FOIL, M=M, tex="metal", ts=1.6)


@S.model(tris=800)
def CocoaTower(m):
    m.piece("Body")
    o = square(13.0, cut=2.2)
    up = lambda p, z: [(x, y, z) for x, y in ccw(list(p))]
    loft(m, [up(offset(ccw(square(13.4, cut=2.4)), 0.25), 0), up(offset(ccw(square(13.4, cut=2.4)), 0.25), 0.55), up(o, 0.8), up(o, 5.4)], DARK, tex="skin", ts=1.4)
    for d in ((0, 1, 0), (1, 0, 0), (0, -1, 0), (-1, 0, 0)):
        M = look(Vector(d) * 6.5, d)
        pillows(m, [(-4.3 + 4.3 * i, 4.3 * i, 0.9 + 2.3 * j, 3.2 + 2.3 * j) for i in (0, 1) for j in (0, 1)], MILK, M, g=0.1, b=0.38, d=0.4, tex="skin", ts=1.1)
    ts, lens = drips(8, 11, 0.7, (1.4, 3.0))
    icing(m, squircle(6.95, 2.6, ts), 6.0, lens, CARAMEL, bev=0.32, lip=0.5, tex="goo", ts=1.4)
    flat(m, [oval(5.0, 5.0, 16)], 6.015, WHITE, tex="skin", ts=1.2)
    flat(m, strip(oval(4.45, 4.45, 16), 0.17, closed=True), 6.03, MILK)
    flat(m, [star(3.3, 8, 0.55, turn=22)], 6.03, CARAMEL, tex="goo")
    bean(m, 1.35, 6.05, DARK, WHITE, turn=28)
    for i, (x, y) in enumerate(((5.0, 5.0), (-5.0, 5.0), (-5.0, -5.0), (5.0, -5.0))):
        truffle(m, (x, y, 5.95), 1.35, n=6, start=i * 20)


@S.model(tris=500)
def CocoaBouncer(m):
    m.piece("Body")
    n = 14
    turnery(m, [(2.6, 0.0), (3.9, 0.3), (3.95, 0.5), (2.4, 0.35)], n, FOIL, tex="metal", smooth=False)
    turnery(m, [(2.5, 0.3), (3.2, 0.7), (3.45, 1.35)], n, RED, tex="skin")
    turnery(m, [(3.45, 1.35), (3.5, 1.75)], n, WHITE, tex="skin")
    turnery(m, [(3.5, 1.75), (3.5, 2.0), (3.2, 2.05), (3.1, 1.6)], n, RED, tex="skin")
    turnery(m, [(3.12, 1.7), (0, 1.7)], n, MILK, tex="goo")
    for s in (-1, 1):
        m.tube([(s * 3.2, 0, 1.7), (s * 3.8, 0, 1.55), (s * 3.8, 0, 0.95), (s * 3.1, 0, 0.8)], 0.22, RED[0], c2=RED[1], sides=5, curve=False)
    m.piece("Extra", joint=(0, 0, 1.0))
    k = 14
    turnery(m, [(2.2, 1.0), (2.75, 1.35), (2.8, 2.45), (2.62, 2.82), (2.25, 3.0)], k, MALLOW, tex="skin", top=True)
    flat(m, strip(oval(1.95, 1.95, 14), 0.14, closed=True), 3.02, CARAMEL, tex="goo")
    flat(m, [star(1.6, 5, 0.46, turn=-90)], 3.03, RED, tex="skin")


@S.model(tris=400)
def CocoaMover(m):
    m.piece("Body")
    o = rrect(5.95, 0.5, 3.55, k=2)
    loft(m, [grow(o, -0.35, 0.3), grow(o, -0.05, 0.5), grow(o, -0.05, 0.95)], MILK, tex="skin", ts=1.2)
    loft(m, [grow(o, -0.3, 0.9), grow(o, -0.3, 1.25)], WAFER, tex="cloth", ts=1.2)
    loft(m, [grow(o, -0.4, 1.15), grow(o, 0, 1.25), grow(o, 0, 1.78), grow(o, -0.22, 2.0)], CARAMEL, top=True, tex="goo", ts=1.2)
    flat(m, [square(11.4, 0.18, y=y) for y in (-1.25, 1.25)], 2.012, TOFFEE)
    for s in (-1, 1):
        marks = [[(s * (k + dx), y) for dx, y in ((0, -2.3), (1.0, -2.3), (2.4, 0), (1.0, 2.3), (0, 2.3), (1.4, 0))] for k in (0.65, 2.55)]
        flat(m, marks, 2.03, WHITE, tex="skin")
    for x in (-3.7, 3.7):
        for s in (-1, 1):
            coin(m, look((x, s * 3.98, 1.0), (0, s, 0)), 1.0, 0.6)


@S.model(tris=350)
def CocoaCrumble(m):
    m.piece("Body")
    out = [(3.7, -2.6), (3.75, 2.2), (2.5, 3.7), (-1.0, 3.8), (-3.6, 3.3), (-3.8, -0.6), (-3.3, -3.6), (1.0, -3.75), (2.9, -3.6)]
    loft(m, [[(*p, 0) for p in offset(out, -0.55)], [(*p, 1.45) for p in offset(out, -0.4)]], DARK, top=True, tex="skin")
    seeds = [(-2.1, 2.2), (0.9, 1.5), (3.4, 2.7), (0.3, -0.6), (-2.9, -0.4), (-1.6, -3.4), (2.0, -2.2), (3.3, 0.2)]
    drop = {2: (-3, 6, 0), 5: (5, -3, 0)}
    for i, c in enumerate(cells(seeds, ccw(offset(out, 0.12)))):
        c = offset(ccw(c), -0.17)
        cx, cy = sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c)
        M = place((cx, cy, -0.32), drop[i]) @ place((-cx, -cy, 0)) if i in drop else None
        rings = [[(*p, 0.55) for p in offset(c, -0.12)], [(*p, 1.8) for p in c], [(*p, 2.0) for p in offset(c, -0.18)]]
        loft(m, rings, TOFFEE if i % 2 else CARAMEL, top=True, M=M, tex="goo", ts=1.3)
        nut = [(place((cx + dx, cy + dy, 1.97)) if M is None else M @ place((cx + dx, cy + dy, 1.97)), WHITE) for dx, dy in ((0.5, 0.35), (-0.4, -0.45))[i % 2 :]]
        pearls(m, nut if i in (0, 1, 3, 4, 6) else nut[:0], 0.3, n=4, tex="skin")
    # hairline cracks: it will not hold for long
    lines = strip([(0.3, 2.9), (0.75, 2.2), (0.35, 1.5), (1.0, 0.75)], [0.12, 0.09, 0.07, 0.02]) + strip([(0.75, 2.2), (1.45, 1.9)], [0.08, 0.02])
    lines += strip([(1.35, -0.9), (0.6, -0.5), (0.15, -1.1), (-0.6, -0.75)], [0.12, 0.09, 0.07, 0.02]) + strip([(-3.6, 0.3), (-2.8, 0.05), (-2.5, -0.6), (-1.9, -0.7)], [0.12, 0.09, 0.07, 0.02])
    flat(m, lines + strip([(-1.0, 3.5), (-1.7, 2.7), (-1.5, 2.0), (-2.4, 1.4)], [0.12, 0.09, 0.07, 0.02]), 2.015, DARK)


@S.model(tris=800)
def CocoaCannon(m):
    m.piece("Body")
    base = rrect(2.45, 0.3, 3.55, k=2)
    loft(m, [grow(base, 0, 0), grow(base, 0, 0.45)], DARK, top=True, tex="skin")
    pillows(m, [(-2.35 + 2.35 * i, 2.35 * i, -3.45 + 2.3 * j, -1.15 + 2.3 * j) for i in (0, 1) for j in range(3)], MILK, place((0, 0, 0.45)), g=0.08, b=0.3, d=0.35, tex="skin")
    for s in (-1, 1):
        side = [(-2.6, 0.6), (2.2, 0.6), (0.95, 3.5), (0.3, 4.0), (-0.6, 4.0), (-1.2, 3.4)]
        verts, k = [(s * x, y, z) for x in (2.02, 2.55) for y, z in side], len(side)
        faces = [tuple(range(k, 2 * k)), tuple(reversed(range(k)))] + [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]
        mesh(m, verts, [f if s > 0 else tuple(reversed(f)) for f in faces], WAFER, tex="cloth", ts=0.8)
        coin(m, look((s * 3.35, -0.2, 1.85), (s, 0, 0)), 1.85, 0.75, n=14, back=True)
        pearls(m, [(look((s * 2.55, -0.15, 3.35), (s, 0, 0)), RED)], 0.48, n=6)
    piv = (0, -0.15, 3.3)
    m.piece("Head", joint=piv)
    # cocoa tin: gold ends, red paper label
    M, n = place(piv, (-42, 0, 0)), 16
    turnery(m, [(0, -2.7), (1.75, -2.7), (1.95, -2.5), (1.95, -2.05), (1.82, -1.95)], n, FOIL, M, tex="metal", smooth=False)
    turnery(m, [(1.85, -2.0), (1.85, -0.9)], n, RED, M, tex="cloth")
    turnery(m, [(1.85, -0.9), (1.92, -0.85), (1.92, 1.15), (1.85, 1.2)], n, WHITE, M, tex="skin")
    turnery(m, [(1.85, 1.2), (1.85, 3.4)], n, RED, M, tex="cloth")
    for a in (90, 270):
        d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0))
        bean(m, 0.8, 0.09, MILK, WHITE, M=M @ look(d * 1.92 + Vector((0, 0, 0.15)), d), n=10)
    turnery(m, [(1.85, 3.3), (2.35, 3.45), (2.4, 4.0), (2.15, 4.2), (1.7, 4.15)], n, FOIL, M, tex="metal", smooth=False)
    turnery(m, [(1.7, 4.15), (1.6, 2.1)], n, ("#8A4A2E", "#4A2028"), M)
    turnery(m, [(1.62, 2.1), (0, 2.35)], n, CARAMEL, M, tex="goo")
    flat(m, [[(x, y + d) for x, y in ((-0.85, -0.2), (0, 0.6), (0.85, -0.2), (0.85, -0.65), (0, 0.15), (-0.85, -0.65))] for d in (0.45, -0.4)], 2.42, WHITE, M @ place((0, 0, 0), (0, 0, 180)))


# ------------------------------------------------------------------ decorations
def pod(m, top, r, h, col, lean=(0, 0, 0), n=6):
    """Cocoa pod hanging from top."""
    prof = [(0, -h), (0.62, -h * 0.82), (1.0, -h * 0.48), (0.8, -h * 0.16), (0.25, 0)]
    return turnery(m, [(r * a, z) for a, z in prof], n, col, place(top, lean), tex="stripes", ts=2.2, smooth=False, top=True)


@S.model(tris=500)
def CocoaPropPodtree(m):
    m.piece("Body")
    turnery(m, [(3.1, 0), (2.9, 0.5), (1.9, 0.95), (0, 1.1)], 10, MILK, tex="goo")
    bark = ("#C98E5C", "#8A4632")
    kw = dict(c2=bark[1], tex="wood", curve=False, ts=1.2)
    m.tube([(0, 0, 0.7), (-0.35, 0, 3.4), (0.25, 0, 6.2), (0.0, 0, 8.6)], [1.05, 0.78, 0.68, 0.5], bark[0], sides=7, **kw)
    m.tube([(0.15, 0, 5.6), (1.7, 0.3, 7.2), (2.4, 0.5, 8.4)], [0.5, 0.38, 0.25], bark[0], sides=5, **kw)
    m.tube([(-0.1, 0, 4.7), (-1.7, 0.4, 6.0), (-2.4, 0.6, 7.3)], [0.5, 0.38, 0.25], bark[0], sides=5, **kw)
    g = random.Random(4)
    for (x, y, z), k, r, s in (((0, 0, 8.5), 6, 3.1, 0), ((2.4, 0.5, 8.2), 4, 2.4, -70), ((-2.4, 0.6, 7.1), 4, 2.4, 100)):
        for i in range(k):
            a = rad(s + (360 if k == 6 else 230) * i / k + g.uniform(-8, 8))
            q = r * g.uniform(0.9, 1.08)
            frond(m, (x, y, z), (x + math.cos(a) * q, y + math.sin(a) * q, z + (1.3 if i % 2 else 0.2) * (1 if k == 6 else 0.7)), 1.05, LEAF if i % 2 else ("#A5D94A", "#3E9E50"), sag=0.5, ts=1.4)
    frond(m, (0, 0, 8.4), (0.5, 0.3, 11.2), 0.8, LEAF, up=(0, 1, 0))
    for p, r, h, c, l in (((0.35, 0.95, 5.0), 0.72, 2.0, (CARAMEL), (8, 0, 0)), ((-1.75, 0.75, 5.7), 0.66, 1.9, RED, (6, 0, 0)), ((1.75, 0.65, 6.9), 0.7, 2.0, ("#FF7A2E", "#C8302E"), (6, 0, 0)), ((-0.85, 0.75, 3.6), 0.6, 1.7, ("#FFC83A", "#F07A1E"), (6, 0, 0))):
        pod(m, p, r, h, c, l)


def mallow(m, loc, r, h, rot=(0, 0, 0), n=8):
    return turnery(m, [(r * 0.8, 0), (r, h * 0.2), (r, h * 0.8), (r * 0.8, h)], n, MALLOW, place(loc, rot), top=True, tex="skin")


@S.model(tris=500)
def CocoaPropMug(m):
    m.piece("Body")
    n = 14
    turnery(m, [(2.4, 0), (3.6, 0.35), (3.6, 0.55), (1.8, 0.45)], n, FOIL, tex="metal", smooth=False)
    turnery(m, [(1.9, 0.4), (2.3, 0.7), (2.45, 1.7)], n, TEAL, tex="skin")
    turnery(m, [(2.45, 1.7), (2.5, 3.1)], n, WHITE, tex="skin")
    turnery(m, [(2.5, 3.1), (2.55, 4.3), (2.4, 4.45), (2.2, 4.3), (2.15, 3.7)], n, TEAL, tex="skin")
    turnery(m, [(2.2, 3.85), (0, 3.95)], n, MILK, tex="goo", ts=1.4)
    bean(m, 0.75, 0.0, CARAMEL, DARK, M=look((0, 2.52, 2.4), (0, 1, 0.02)) @ place((0, 0, 0.04)), n=10, turn=28)
    m.tube([(2.3, 0.0, 3.8), (3.6, 0, 3.75), (3.9, 0, 2.5), (3.3, 0, 1.5), (2.25, 0, 1.3)], 0.36, TEAL[0], c2=TEAL[1], sides=6, curve=False, tex="skin")
    mallow(m, (0.75, 0.75, 3.5), 0.85, 1.25, (-14, 12, 0))
    mallow(m, (-0.8, 0.95, 3.45), 0.78, 1.2, (-20, -14, 0))
    dollop(m, (-0.35, -0.55, 3.8), 1.3, 1.9, MALLOW)
    # rolled wafer straw
    M = place((0.95, -0.85, 3.6), (14, 16, 0))
    turnery(m, [(0.38, 0), (0.38, 2.3)], 6, WAFER, M, tex="stripes", ts=2.5)
    turnery(m, [(0.44, 2.2), (0.44, 3.1), (0.3, 3.25)], 6, DARK, M, top=True, tex="skin")


@S.model(tris=500)
def CocoaPropFountain(m):
    m.piece("Body")
    n = 11
    turnery(m, [(2.8, 0), (2.7, 0.45), (1.3, 0.95), (1.2, 1.5)], n, FOIL, tex="metal", smooth=False)
    flow = dict(tex="goo", ts=1.2)
    for r, z, col, h in ((3.1, 1.3, FOIL, 1.0), (2.15, 3.6, FOIL, 0.8), (1.3, 5.5, FOIL, 0.6)):
        turnery(m, [(r * 0.35, z), (r, z + h), (r * 0.84, z + h + 0.12)], n, col, tex="metal", smooth=False)
        turnery(m, [(r * 0.86, z + h + 0.09), (r * 0.3, z + h + 0.2)], n, MILK, **flow)
    for r, r1, z0, z1 in ((1.8, 1.52, 2.35, 4.12), (1.05, 0.88, 4.45, 5.87)):
        turnery(m, [(r * 1.25, z0), (r, z0 + 0.55), (r1, z1)], n, MILK, **flow)
    turnery(m, [(0.85, 6.1), (0.75, 6.9), (0.45, 7.3), (0, 7.45)], n, MILK, **flow)
    for a, c in ((55, RED), (118, WHITE), (190, CARAMEL)):
        d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0))
        gumdrop(m, d * 2.55 + Vector((0, 0, 2.25)), 0.55, 0.85, c, n=6)


@S.model(tris=500)
def CocoaPropBonbons(m):
    m.piece("Body")
    o = rrect(3.4, 0.35, 2.5, k=2)
    loft(m, [grow(o, -0.12, 0), grow(o, 0, 1.15), grow(o, -0.22, 1.15), grow(o, -0.25, 0.55)], RED, tex="cloth")
    loft(m, [grow(o, -0.2, 0.56)], WHITE, top=True, tex="cloth")
    for i, (x, y) in enumerate(((-2.05, 1.1), (0, 1.1), (2.05, 1.1), (-2.05, -1.1), (0, -1.1), (2.05, -1.1))):
        col = (MILK, WHITE, CARAMEL, WHITE, CARAMEL, MILK)[i]
        if i in (0, 4):
            pillows(m, [(-0.95, 0.95, -0.9, 0.9)], col, place((x, y, 0.55)), g=0.0, b=0.25, d=1.35, tex="skin")
        else:
            gumdrop(m, (x, y, 0.55), 0.95, 1.5, col, n=8)
        top = 1.92 if i in (0, 4) else 2.02
        trim = (WHITE, MILK, DARK, RED, WHITE, CARAMEL)[i]
        if i in (0, 4):
            flat(m, strip([(x - 0.6, y - 0.35), (x - 0.2, y + 0.35), (x + 0.2, y - 0.35), (x + 0.6, y + 0.35)], 0.12), top, trim)
        else:
            pearls(m, [(place((x, y, top - 0.12)), trim)], 0.36, n=5)
    # the lid leans against the back
    M = place((0.2, -2.75, 0.15), (96, 0, 4)) @ place((0, 2.5, 0))
    loft(m, [grow(o, 0.08, -0.35), grow(o, 0.08, 0.1), grow(o, -0.08, 0.25)], RED, top=True, bottom=True, M=M, tex="cloth")
    R = M @ place((0, 0, 0.27))
    flat(m, [square(0.7, 4.9), square(6.7, 0.7)], 0, FOIL, R, tex="metal")
    for s in (-1, 1):
        frond(m, tuple(R @ Vector((0, 0, 0.1))), tuple(R @ Vector((s * 1.6, 0.75, 0.55))), 0.65, FOIL, tex="metal", up=(0, 1, 0.3))
    pearls(m, [(R, FOIL)], 0.42, n=6, tex="metal")


@S.model(tris=500)
def CocoaPropCoins(m):
    m.piece("Body")
    n = 12
    for i, (x, y, r) in enumerate(((-0.9, -0.3, 1.9), (-0.7, -0.45, 1.9), (-1.05, -0.2, 1.9), (-0.85, -0.35, 1.9))):
        M = place((x, y, 0.7 + 0.7 * i), (0, 0, 17 * i))
        if i < 3:
            loft(m, [ring(r * 0.92, -0.7, n), ring(r, -0.55, n), ring(r, -0.15, n), ring(r * 0.88, 0, n)], FOIL, top=True, M=M, tex="metal")
        else:
            coin(m, M, r, 0.7, n=n)
    coin(m, look((1.55, 1.35, 1.88), (0.35, 0.9, 0.42)), 1.75, 0.6, n=n, back=True)
    # one with the foil peeled off
    M = place((-1.9, 2.75, 0.62), (-5, 0, 0))
    loft(m, [ring(1.5, -0.6, n), ring(1.5, -0.12, n), ring(1.35, 0, n)], MILK, top=True, M=M, tex="skin")
    bean(m, 0.85, 0.02, DARK, CARAMEL, M=M, n=10, turn=40)
    pts = [(x, y, 0.12 if i % 2 else -0.3) for i, (x, y, _) in enumerate(ring(1.85, 0, n))]
    loft(m, [ring(1.6, -0.6, n), pts, ring(1.48, -0.3, n)], FOIL, M=M, tex="metal")


S.run()
