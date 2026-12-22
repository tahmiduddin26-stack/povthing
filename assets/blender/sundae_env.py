"""Sundae world kit: ice cream mountains. Scoops, waffles, popsicles, wafers and cherries on pink cream.

The ground is a dusty lilac cream. Standing tops are golden waffle, vanilla, bright popsicle or dark chocolate shell.
Compared with Candy: scooped ruffles and waffle grids instead of icing drips and peppermint swirls.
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

S = kit.Set("sundae_env")

# colour, richer second colour
GROUND = ("#C88CB8", "#B87BB0")
STRAW = ("#FF86AC", "#E94E92")
VANILLA = ("#FFF2CC", "#FFD68C")
MINT = ("#74E6C0", "#22AEA8")
BLUE = ("#6FA2FA", "#5B5ADB")
CHOCO = ("#99573C", "#5E2A3C")
FUDGE = ("#7A3D2C", "#4A1C30")
WAFFLE = ("#E89A42", "#BE5E28")
WAFER = ("#FFCB7A", "#F09A46")
CHERRY = ("#F2264C", "#A20A62")
GLASS = ("#A9E6FB", "#58B2EE")
LEMON = ("#FFD63A", "#FF8F2A")
CREAM = ("#FFFAF2", "#FFD9E4")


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


def sprinkles(m, items, size=(1.0, 0.34, 0.16), **kw):
    """items = (matrix, colour): little pills lying on a surface, 6 triangles each, one part per colour."""
    by = {}
    for M, col in items:
        by.setdefault(col, []).append(M)
    l, w, h = size[0] / 2, size[1] / 2, size[2]
    for col, ms in by.items():
        verts, faces = [], []
        for M in ms:
            b = len(verts)
            verts += [tuple(M @ Vector(p)) for p in ((-l, -w, -0.02), (l, -w, -0.02), (l, w, -0.02), (-l, w, -0.02), (-l * 0.72, 0, h), (l * 0.72, 0, h))]
            faces += [(b, b + 1, b + 5, b + 4), (b + 2, b + 3, b + 4, b + 5), (b + 1, b + 2, b + 5), (b + 3, b, b + 4)]
        mesh(m, verts, faces, col, **kw)
    return m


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


def glint(m, M, w, h, col=("#FFFFFF", "#FFFFFF"), up=0.05):
    """Painted shine: a small white lozenge just above a glossy surface."""
    return mesh(m, [(-w, 0, up), (-w * 0.5, -h, up), (w * 0.5, -h, up), (w, 0, up), (w * 0.5, h, up), (-w * 0.5, h, up)], [(0, 1, 2, 3, 4, 5)], col, M, tex="glow")


def dollop(m, loc, r, h, col, lobes=5, **kw):
    """Star-nozzle cream peak: lobed rings that twist as they climb."""
    rings = []
    for i, (a, b) in enumerate(((1.0, 0.0), (0.98, 0.3), (0.56, 0.68))):
        rings.append([(x * (0.76 if k % 2 else 1), y * (0.76 if k % 2 else 1), z) for k, (x, y, z) in enumerate(ring(r * a, h * b, lobes * 2, start=24 * i))])
    return loft(m, rings + [[(0, 0, h)]], col, M=place(loc), smooth=True, tex="skin", **kw)


def cherry(m, loc, r, n=6):
    x, y, z = loc
    loft(m, [ring(r * 0.88, r * 0.3, n), ring(r, r * 0.85, n), ring(r * 0.68, r * 1.48, n), [(0, 0, r * 1.66)]], CHERRY, M=place(loc), smooth=True, tex="skin", ts=0.8)
    a, b, w = Vector((x, y, z + r * 1.5)), Vector((x + r * 0.45, y - r * 0.35, z + r * 2.35)), r * 0.13
    loft(m, [[(a.x + w * c, a.y + w * d, a.z) for c, d in ((1, 0), (-0.5, 0.87), (-0.5, -0.87))], [(b.x + w * c, b.y + w * d, b.z) for c, d in ((1, 0), (-0.5, 0.87), (-0.5, -0.87))]], ("#6CC23C", "#2E8E4A"), top=True)
    glint(m, look((x - r * 0.38, y + r * 0.38, z + r * 1.5), (-0.5, 0.5, 0.8), 45), r * 0.26, r * 0.15, up=0.09 * r)
    return m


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


def loop(n, r, wob=0.0, seed=1, x=0.0, y=0.0, sq=1.0, turn=0.0):
    """Uneven round blob outline."""
    g = random.Random(seed)
    return [(x + r * (1 + g.uniform(-wob, wob)) * math.cos(rad(turn + 360 * i / n)), y + sq * r * (1 + g.uniform(-wob, wob)) * math.sin(rad(turn + 360 * i / n))) for i in range(n)]


def turned(pts):
    """Drawing with y up, laid on a top so that it reads from the front (+Y)."""
    return ccw([(-p[0], -p[1]) for p in pts])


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


# ------------------------------------------------------------------ ice cream bits
def scoop(m, loc, r, col, n=10, tall=1.0, rot=(0, 0, 0), start=0.0, **kw):
    """Ball of ice cream with the ruffled skirt a scoop leaves. loc = middle of its base."""
    ruff = lambda q, z: [(x * (1 if i % 2 else 0.88), y * (1 if i % 2 else 0.88), z + (0 if i % 2 else 0.1 * r)) for i, (x, y, _) in enumerate(ring(q * r, z * r * tall, n, start))]
    kw.setdefault("ts", 1.2)
    return loft(m, [ruff(1.02, -0.06), ruff(1.17, 0.12)] + [ring(r * a, r * tall * b, n, start) for a, b in ((0.97, 0.3), (0.88, 0.66), (0.55, 1.0))] + [[(0, 0, r * tall * 1.12)]], col, M=place(loc, rot), smooth=True, tex="skin", **kw)


def lattice(m, shape, step, w, z, col, M=None, turn=45, **kw):
    """Crossing waffle lines painted over a convex outline."""
    shape, polys = ccw(list(shape)), []
    big = max(math.hypot(*p) for p in shape) + step
    for a in (turn, turn + 90):
        c, s = math.cos(rad(a)), math.sin(rad(a))
        for i in range(-int(big / step), int(big / step) + 1):
            q = [(-big, i * step - w), (big, i * step - w), (big, i * step + w), (-big, i * step + w)]
            p = within([(x * c - y * s, x * s + y * c) for x, y in q], shape)
            if len(p) > 2:
                polys.append(p)
    return flat(m, polys, z, col, M, **kw)


def cone(m, levels, k, M=None, cols=(WAFFLE, WAFER)):
    """Waffle cone: diamond checks, levels = (radius, z) from the wide mouth to the tip or back, low to high."""
    rows = [ring(r, z, k, 180 / k * j) for j, (r, z) in enumerate(levels)]
    for c in (0, 1):
        verts, faces = [v for r in rows for v in r], []
        for j in range(len(rows) - 1):
            for i in range(k):
                if (i + j) % 2 == c:
                    a = j * k
                    faces.append((a + i, a + (i + 1) % k, a + k + (i + 1) % k, a + k + i))
        mesh(m, verts, faces, cols[c], M, tex="skin")
    return m


def wafer(m, loc, size, rot=(0, 0, 0)):
    """Layered wafer biscuit standing on loc: size = (w, d, h)."""
    M, (w, d, h) = place(loc, rot), size
    for y0, y1, g, col in ((-0.5, -0.18, 0, WAFER), (-0.18, 0.18, 0, CHOCO), (0.18, 0.5, 0, WAFER)):
        a, b, c, e = -w / 2 + g, w / 2 - g, y0 * d, y1 * d
        v = [(a, c, 0), (b, c, 0), (b, e, 0), (a, e, 0), (a, c, h - g), (b, c, h - g), (b, e, h - g), (a, e, h - g)]
        f = [(4, 5, 6, 7), (1, 2, 6, 5), (3, 0, 4, 7)] + ([(0, 1, 5, 4)] if y0 < -0.4 else []) + ([(2, 3, 7, 6)] if y1 > 0.4 else [])
        mesh(m, v, f, col, M, tex="cloth")
    return m


def scatter(m, items, size=(0.7, 0.27, 0.12)):
    """Sprinkles: items = (point, normal, angle, colour)."""
    return sprinkles(m, [(look(p, n, a), c) for p, n, a, c in items], size=size)


def on_scoop(loc, r, tall, a, e):
    """Point and normal on a scoop at azimuth a, elevation e."""
    prof = [(0.98, 0.25), (0.97, 0.3), (0.88, 0.66), (0.55, 1.0), (0, 1.12)]
    t = 0.26 + 0.8 * math.sin(rad(e))
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        if t <= z1:
            break
    q = r0 + (r1 - r0) * (t - z0) / (z1 - z0)
    d = Vector(((z1 - z0) * tall * math.cos(rad(a)), (z1 - z0) * tall * math.sin(rad(a)), r0 - r1)).normalized()
    return Vector(loc) + Vector((q * r * 0.97 * math.cos(rad(a)), q * r * 0.97 * math.sin(rad(a)), t * r * tall)), d


def heart(r):
    """Heart outline, tip pointing down."""
    p = [(0, -1.0), (0.55, -0.45), (0.98, 0.1), (0.95, 0.55), (0.65, 0.82), (0.3, 0.8), (0, 0.5)]
    return [(x * r, y * r) for x, y in p + [(-x, y) for x, y in p[-2:0:-1]]]


# ------------------------------------------------------------------ ground, wall, platforms
@S.model(tris=300, res=1024)
def SundaeTile(m):
    m.piece("Body")
    h = 16.0
    sq = [(-h, -h), (h, -h), (h, h), (-h, h)]
    mesh(m, [(x, y, 2.0) for x, y in sq], [(0, 1, 2, 3)], GROUND, smooth=True, tex="skin", ts=5)
    loft(m, [[(x, y, 1.2) for x, y in sq], [(x, y, 2.0) for x, y in sq]], GROUND, smooth=True, tex="skin", ts=5)
    loft(m, [[(x, y, 0.0) for x, y in sq], [(x, y, 1.2) for x, y in sq]], ("#EBC79A", "#CE9A70"), smooth=True, tex="skin", ts=8)
    # raspberry ripple running through the cream
    wave = lambda x0, y0, l, a, k, t: [(x0 + u * math.cos(rad(t)) - v * math.sin(rad(t)), y0 + u * math.sin(rad(t)) + v * math.cos(rad(t))) for u, v in ((l * (i / 9 - 0.5), a * math.sin(i * k)) for i in range(10))]
    fat = [0.05, 0.4, 0.7, 0.85, 0.7, 0.55, 0.75, 0.7, 0.4, 0.05]
    lines = []
    for x, y, l, a, k, t in ((-5.5, 9.0, 16, 1.3, 0.95, 24), (8.5, 5.5, 12, 1.0, 1.05, 34), (-8.0, -1.8, 12, 1.1, 1.0, 30), (3.5, -8.0, 18, 1.4, 0.85, 26)):
        lines += strip(wave(x, y, l, a, k, t), fat)
    flat(m, lines, 2.012, ("#B768A2", "#A9589E"), smooth=True, tex="skin", ts=5)
    # flat puddles of melted vanilla, a few crumbs
    for x, y, r, s in ((1.6, 1.2, 2.0, 3), (-12.0, -11.0, 1.6, 6), (12.4, -4.0, 1.4, 8)):
        p = loop(11, r, 0.2, s, x, y)
        loft(m, [[(*q, 2.0) for q in p], [(*q, 2.13) for q in offset(p, -0.3)]], ("#DDB0C6", "#D49CC0"), top=True, smooth=True, tex="skin", ts=5)
    g, items = random.Random(7), []
    for i, (x, y) in enumerate(((-13, 12.5), (-1.5, 13), (12.5, 13), (13.2, 0.6), (-4.6, -13.2), (4, -12.8), (-13, -13.2), (-11.5, -3.4), (4.0, 12.0), (-1.8, -3.2))):
        items.append((place((x, y, 2.0), (0, 0, g.uniform(0, 180))), (("#E9D3A4", "#D9B080"), ("#A8CFC8", "#84B4C4"), ("#A6607E", "#8C4A74"))[i % 3]))
    sprinkles(m, items, size=(1.4, 0.5, 0.2))


@S.model(tris=500)
def SundaeWall(m):
    m.piece("Body")
    # waffle trough
    v = [(-8, 1.9, 0), (8, 1.9, 0), (8, 2.35, 4.3), (-8, 2.35, 4.3), (-8, -1.9, 0), (8, -1.9, 0), (8, -2.35, 4.3), (-8, -2.35, 4.3)]
    mesh(m, v, [(1, 0, 3, 2), (4, 5, 6, 7), (0, 4, 7, 3), (5, 1, 2, 6)], WAFER, tex="skin", ts=0.9)
    for s in (1, -1):
        d = Vector((0, 4.3, -0.45 * 1)) if s > 0 else Vector((0, -4.3, -0.45))
        lattice(m, square(16, 4.32), 2.0, 0.15, 0.03, WAFFLE, look((0, s * 2.125, 2.15), d), turn=45)
    prof = [(2.35, 4.2), (2.5, 4.35), (2.5, 4.8), (2.1, 4.95), (-2.1, 4.95), (-2.5, 4.8), (-2.5, 4.35), (-2.35, 4.2)]
    n = len(prof)
    v = [(x, y, z) for x in (-8, 8) for y, z in prof]
    mesh(m, v, [(i, i + 1, i + 1 + n, i + n) for i in range(n - 1)] + [tuple(reversed(range(n))), tuple(range(n, 2 * n))], WAFFLE, tex="skin", ts=0.9)
    cols, items = (STRAW, VANILLA, MINT, BLUE), []
    for i, x in enumerate((6, 2, -2, -6)):
        tall = (1.8, 1.5, 1.85, 1.6)[i]
        scoop(m, (x, 0, 4.95), 1.72, cols[i], n=9, tall=tall, start=18, ts=1.8)
        for a, e in (((62, 48), (112, 30), (80, 22)), ((125, 45), (70, 20)), ((55, 30), (95, 52), (130, 24)), ((105, 18), (72, 50)))[i]:
            p, d = on_scoop((x, 0, 4.95), 1.72, tall, a, e)
            items.append((p, d, a * 3 + 40 * i, (LEMON, CHERRY, CREAM, FUDGE)[(len(items) + i) % 4]))
    scatter(m, items[:12], size=(0.62, 0.26, 0.13))
    cherry(m, (6.0, 0, 8.1), 0.62)


@S.model(tris=500)
def SundaeCap(m):
    m.piece("Body")
    o = rrect(5.9, 1.5, k=4)
    loft(m, [grow(o, -0.7, 0), grow(o, -0.5, 0.25), grow(o, -0.5, 0.95)], CHOCO, tex="spots", ts=2.2)
    loft(m, [grow(o, -0.65, 0.85), grow(o, -0.1, 1.15), grow(o, -0.1, 1.9), grow(o, -0.3, 2.1)], STRAW, smooth=True, tex="skin", ts=1.2)
    ts, lens = drips(7, 9, 0.35, (0.75, 1.35))
    ol = squircle(5.88, 1.5, ts)
    loft(m, [grow(ol, 0.06, [2.25 - x for x in lens]), grow(ol, 0.1, 2.0), grow(ol, -0.15, 2.3)], MINT, smooth=True, tex="goo", ts=1.2)
    loft(m, [grow(o, -0.12, 2.15), grow(o, 0, 2.3), grow(o, 0, 2.75), grow(o, -0.25, 3.0)], WAFER, top=True, tex="skin", ts=1.2)
    lattice(m, [p[:2] for p in grow(o, -0.28)], 2.35, 0.17, 3.012, WAFFLE)
    p = loop(13, 3.1, 0.12, 12)
    flat(m, [p], 3.025, CREAM, tex="skin", ts=1.4)
    flat(m, [turned(heart(1.9))], 3.04, CHERRY, tex="goo")


@S.model(tris=250)
def SundaeColumn(m):
    LIGHT["height"] = 0.01  # even light from top to bottom: columns stack
    m.piece("Body")
    n = 12
    edge = lambda r, z, k: [(x, y, z + (k if i % 2 else -k)) for i, (x, y, _) in enumerate(ring(r, z, n, 15))]
    cuts = [(0, 0), (2.7, 0.35), (5.35, 0.35), (8, 0)]
    for (z0, k0), (z1, k1), col in zip(cuts, cuts[1:], (CHOCO, VANILLA, STRAW)):
        loft(m, [edge(4.2, z0, k0), edge(4.5, z0 + 0.4, k0), edge(4.5, z1 - 0.4, k1), edge(4.2, z1, k1)], col, smooth=True, tex="skin", ts=1.2)
    loft(m, [edge(4.2, 8, 0)], STRAW, top=True, smooth=True, tex="skin")


@S.model(tris=800)
def SundaeTower(m):
    m.piece("Body")
    n = 20
    flute = lambda r, z, k=0.1: [(x * (1 if i % 2 else 1 - k), y * (1 if i % 2 else 1 - k), z) for i, (x, y, _) in enumerate(ring(r, z, n))]
    loft(m, [ring(4.9, 0, n), ring(4.9, 0.35, n), ring(4.0, 0.95, n)], GLASS, tex="crystal", smooth=True)
    loft(m, [ring(4.0, 0.95, n), flute(5.6, 2.1), flute(6.6, 4.0), flute(6.95, 5.3)], GLASS, tex="crystal")
    loft(m, [flute(6.95, 5.3), flute(7.0, 5.65, 0.05), ring(6.45, 6.0, n), ring(6.1, 5.99, n)], CREAM, smooth=True, tex="skin")
    loft(m, [ring(6.12, 6.0, n)], VANILLA, top=True, smooth=True, tex="skin", ts=1.3)
    flat(m, [loop(18, 4.35, 0.13, 6)], 6.015, FUDGE, tex="goo", ts=1.2)
    flat(m, [oval(2.7, 2.7, 14)], 6.03, STRAW, tex="skin", ts=1.2)
    flat(m, [turned(heart(1.75))], 6.045, CREAM, tex="skin")
    items = [((3.45 * math.cos(rad(a)), 3.45 * math.sin(rad(a)), 6.0), (0, 0, 1), a * 2.3, (LEMON, MINT, CREAM, STRAW)[i % 4]) for i, a in enumerate(range(10, 360, 45))]
    scatter(m, items, size=(0.8, 0.3, 0.07))
    for a in (45, 135, 315):
        x, y = 5.35 * math.cos(rad(a)), 5.35 * math.sin(rad(a))
        dollop(m, (x, y, 5.95), 1.35, 1.6, CREAM)
        cherry(m, (x, y, 6.85), 0.72, n=6)
    scoop(m, (-3.75, -3.75, 5.95), 1.5, MINT, n=10)
    wafer(m, (-4.7, -3.6, 6.4), (1.3, 0.5, 2.9), (14, -16, 25))


@S.model(tris=500)
def SundaeBouncer(m):
    m.piece("Body")
    n = 16
    for c, col in enumerate((CREAM, BLUE)):
        verts, faces = [], []
        for i in range(c, n, 2):
            b = len(verts)
            verts += [(r * math.cos(rad(a)), r * math.sin(rad(a)), z) for r, z in ((3.05, 0), (3.6, 1.75)) for a in (22.5 * i, 22.5 * i + 22.5)]
            faces.append((b, b + 1, b + 3, b + 2))
        mesh(m, verts, faces, col, tex="cloth", ts=1.2)
    turnery(m, [(3.6, 1.7), (3.92, 1.75), (3.92, 2.05), (3.6, 2.15), (3.4, 1.4)], n, CREAM, tex="cloth")
    turnery(m, [(3.42, 1.4), (0, 1.4)], n, ("#B9D3FF", "#8FB0F4"), tex="plain")
    m.piece("Extra", joint=(0, 0, 1.0))
    ruff = lambda r, z, k: [(x * (1 if i % 2 else 1 - k), y * (1 if i % 2 else 1 - k), z) for i, (x, y, _) in enumerate(ring(r, z, 16))]
    loft(m, [ruff(3.0, 1.0, 0), ruff(3.3, 1.9, 0.05), ruff(3.38, 2.2, 0.07), ring(3.0, 2.6, 16), ring(2.65, 2.92, 16), ring(2.3, 3.0, 16)], STRAW, smooth=True, tex="skin", ts=1.2)
    loft(m, [ring(2.3, 3.0, 16)], CREAM, top=True, smooth=True, tex="skin")
    flat(m, [turned(heart(1.6))], 3.025, CHERRY, tex="goo")


@S.model(tris=400)
def SundaeMover(m):
    m.piece("Body")
    # double popsicle, three flavours
    arc = [(-3.4 + 2.5 * math.cos(rad(a)), 1.45 + 2.5 * math.sin(rad(a))) for a in (90, 118, 150, 180)]
    out = ccw([(4.3, -3.95), (4.6, -3.6), (4.6, 3.6), (4.3, 3.95)] + arc + [(x, -y) for x, y in arc[::-1]])
    for x0, x1, col in ((-7, -2.35, CHERRY), (-2.35, 1.2, CREAM), (1.2, 7, BLUE)):
        p = clip(clip(out, (x0, 0), (-1, 0)), (x1, 0), (1, 0))
        up = lambda d, z: [(*q, z) for q in offset(ccw(p), d)]
        loft(m, [up(-0.35, 0.1), up(-0.03, 0.4), up(-0.03, 1.65), up(-0.3, 2.0)], col, top=True, tex="goo", ts=1.3)
    # deep grooves of the mould, painted
    for col, a, b in ((("#C81448", "#8E0A5C"), -4.9, -2.75), (("#F0C9C4", "#E8A8B8"), -1.95, 0.8), (("#4C74DC", "#4644BC"), 1.6, 4.1)):
        flat(m, [square(b - a, 0.22, x=(a + b) / 2, y=y) for y in (-3.0, 3.0)], 2.012, col)
    for s, k in ((-1, 2.95), (1, 1.65)):
        flat(m, [[(s * (k + dx), y) for dx, y in ((0, -2.2), (0.9, -2.2), (2.2, 0), (0.9, 2.2), (0, 2.2), (1.3, 0))]], 2.02, CREAM, tex="skin")
    flat(m, [turned(heart(1.25))], 2.0, STRAW, place((-0.57, 0, 0.02)), tex="goo")
    for y in (-1.9, 1.9):
        o = [(4.4, y - 0.62), (5.6, y - 0.62), (6.0, y - 0.3), (6.0, y + 0.3), (5.6, y + 0.62), (4.4, y + 0.62)]
        loft(m, [[(*q, 0.75) for q in o], [(*q, 1.3) for q in o]], WAFER, top=True, bottom=True, tex="wood")


@S.model(tris=350)
def SundaeCrumble(m):
    m.piece("Body")
    n = 14
    ruff = lambda r, z, k: [(x * (1 if i % 2 else 1 - k), y * (1 if i % 2 else 1 - k), z) for i, (x, y, _) in enumerate(ring(r, z, n))]
    loft(m, [ruff(3.4, 0, 0.1), ruff(3.7, 0.4, 0.1), ring(3.35, 0.9, n), ring(3.3, 1.55, n)], CREAM, top=True, smooth=True, tex="skin")
    out = [(x, y) for x, y, _ in ring(3.95, 0, 11, 8)]
    seeds = [(-2.3, 1.9), (0.5, 2.7), (2.9, 1.5), (0.2, 0.35), (-3.1, -0.9), (-0.9, -1.9), (1.3, -3.2), (2.9, -1.2)]
    drop = {2: (-6, 8, 0), 5: (0, -4, 0)}
    items = []
    for i, c in enumerate(cells(seeds, ccw(out))):
        c = offset(ccw(c), -0.16)
        cx, cy = sum(p[0] for p in c) / len(c), sum(p[1] for p in c) / len(c)
        M = place((cx, cy, -0.24), drop[i]) @ place((-cx, -cy, 0)) if i in drop else place()
        edge = [1.0 if math.hypot(*p) < 3.5 else (0.75 if k % 2 else 1.05) for k, p in enumerate(c)]
        loft(m, [[(*p, z) for p, z in zip(offset(c, 0.02), edge)], [(*p, 1.82) for p in c], [(*p, 2.0) for p in offset(c, -0.17)]], FUDGE, top=True, M=M, tex="goo", ts=1.3)
        dx, dy = ((0.2, 0.75), (0.5, 0.2), (0.1, 0.1), (-0.55, -0.6), (0.1, 0.4), (0.6, -0.5), (-0.4, 0.1), (0.1, -0.2))[i]
        items.append((M @ place((cx + dx, cy + dy, 1.99), (0, 0, 50 * i)), (LEMON, MINT, STRAW, CREAM)[i % 4]))
    sprinkles(m, items, size=(0.62, 0.25, 0.09))
    crack = strip([(-0.9, 0.9), (-0.2, 0.55), (0.1, -0.05), (0.8, 0.1)], [0.11, 0.08, 0.07, 0.02]) + strip([(-1.9, -2.6), (-1.4, -1.9), (-0.7, -1.6)], [0.11, 0.08, 0.02]) + strip([(-2.9, 2.0), (-2.3, 1.75), (-2.0, 1.1)], [0.11, 0.08, 0.02])
    flat(m, crack, 2.012, CREAM)


@S.model(tris=800)
def SundaeCannon(m):
    m.piece("Body")
    o = rrect(2.55, 0.5, 3.6, k=2)
    loft(m, [grow(o, 0, 0), grow(o, 0, 0.32)], CHOCO, tex="skin")
    loft(m, [grow(o, -0.12, 0.28), grow(o, -0.02, 0.4), grow(o, -0.12, 0.62)], CREAM, smooth=True, tex="skin")
    loft(m, [grow(o, 0, 0.58), grow(o, 0, 0.8), grow(o, -0.12, 0.9)], CHOCO, top=True, tex="spots", ts=2.0)
    for s in (-1, 1):
        side = [(-2.6, 0.75), (2.2, 0.75), (0.95, 3.5), (0.3, 4.0), (-0.6, 4.0), (-1.2, 3.4)]
        verts, k = [(s * x, y, z) for x in (2.05, 2.55) for y, z in side], len(side)
        faces = [tuple(range(k, 2 * k)), tuple(reversed(range(k)))] + [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]
        mesh(m, verts, [f if s > 0 else tuple(reversed(f)) for f in faces], WAFER, tex="cloth", ts=0.8)
        # cookie wheels
        W = look((s * 3.35, -0.2, 1.85), (s, 0, 0))
        turnery(m, [(1.7, -0.75), (1.85, -0.6), (1.85, -0.15), (1.6, 0.02)], 13, WAFFLE, W, top=True, bottom=True, tex="skin")
        pearls(m, [(W @ place((q * math.cos(rad(a)), q * math.sin(rad(a)), -0.03)), FUDGE) for q, a in ((1.15, 20), (1.05, 100), (1.2, 170), (1.1, 245), (1.15, 310), (0.1, 0))], 0.3, n=4, tex="skin")
        pearls(m, [(look((s * 2.55, -0.15, 3.35), (s, 0, 0)), CHERRY)], 0.5, n=6, tex="goo")
    piv = (0, -0.15, 3.3)
    m.piece("Head", joint=piv)
    M, k = place(piv, (-42, 0, 0)), 14
    cone(m, [(0.5, -2.9), (0.92, -1.65), (1.32, -0.4), (1.68, 0.85), (1.95, 2.1), (2.05, 3.3)], 12, M)
    loft(m, [[(0, 0, -3.25)], ring(0.5, -2.9, 12)], WAFFLE, M=M, tex="skin")
    turnery(m, [(2.02, 3.1), (2.45, 3.3), (2.5, 3.95), (2.2, 4.2), (1.75, 4.15)], k, WAFER, M, tex="skin")
    turnery(m, [(1.75, 4.15), (1.55, 2.1)], k, STRAW, M, tex="skin")
    turnery(m, [(1.58, 2.1), (0, 2.35)], k, MINT, M, tex="goo")
    flat(m, [[(x, y + d) for x, y in ((-0.85, -0.2), (0, 0.6), (0.85, -0.2), (0.85, -0.65), (0, 0.15), (-0.85, -0.65))] for d in (0.45, -0.4)], 2.42, CREAM, M @ place((0, 0, 0), (0, 0, 180)))
    # sprinkles stuck to the rim
    sprinkles(m, [(M @ place((2.2 * math.cos(rad(a)), 2.2 * math.sin(rad(a)), 4.17), (0, 0, a * 2)), (CHERRY, MINT, BLUE)[i % 3]) for i, a in enumerate(range(15, 360, 40))], size=(0.6, 0.24, 0.12))


# ------------------------------------------------------------------ decorations
@S.model(tris=500)
def SundaePropCone(m):
    LIGHT["height"] = 7
    m.piece("Body")
    p = loop(11, 2.9, 0.12, 4)
    loft(m, [[(*q, 0) for q in p], [(*q, 0.5) for q in offset(p, -0.35)], ring(1.2, 1.15, 11)], CREAM, top=True, smooth=True, tex="skin")
    cone(m, [(0.75, 0.6), (1.15, 1.75), (1.55, 2.9), (1.9, 4.05), (2.2, 5.1)], 10)
    turnery(m, [(2.15, 4.95), (2.5, 5.1), (2.5, 5.5), (2.1, 5.6)], 10, WAFER, tex="skin")
    scoop(m, (0, 0, 5.4), 2.15, STRAW, n=10, start=9)
    scoop(m, (0.15, 0, 7.15), 1.75, MINT, n=9, rot=(0, 5, 0))
    scoop(m, (0.0, 0, 8.6), 1.35, VANILLA, n=9, rot=(0, -6, 0))
    cherry(m, (-0.15, 0, 9.9), 0.62)
    items = []
    for i, (l, r, a, e) in enumerate((((0, 0, 5.4), 2.15, 40, 25), ((0, 0, 5.4), 2.15, 92, 30), ((0, 0, 5.4), 2.15, 135, 24), ((0.15, 0, 7.15), 1.75, 65, 30), ((0.15, 0, 7.15), 1.75, 118, 28))):
        q, d = on_scoop(l, r, 1.0, a, e)
        items.append((q, d, 60 * i, (LEMON, BLUE, CREAM, FUDGE, CHERRY)[i]))
    scatter(m, items, size=(0.6, 0.24, 0.12))


@S.model(tris=500)
def SundaePropGlass(m):
    m.piece("Body")
    n = 12
    turnery(m, [(2.1, 0), (2.0, 0.3), (0.65, 0.75), (0.6, 1.2)], n, GLASS, tex="crystal", smooth=False)
    turnery(m, [(0.6, 1.2), (1.35, 1.75), (1.6, 2.5)], n, STRAW, tex="skin")
    turnery(m, [(1.6, 2.5), (1.8, 3.3)], n, CREAM, tex="skin")
    turnery(m, [(1.8, 3.3), (2.0, 4.1)], n, FUDGE, tex="goo")
    turnery(m, [(2.0, 4.1), (2.45, 4.45), (2.45, 4.75), (2.05, 4.85)], n, GLASS, tex="crystal", smooth=False)
    flat(m, [oval(2.08, 2.08, n)], 4.75, CREAM, tex="skin")
    scoop(m, (0.85, 0.45, 4.6), 1.35, STRAW, n=9)
    scoop(m, (-0.9, 0.4, 4.6), 1.3, BLUE, n=9, start=20)
    dollop(m, (0, -0.2, 5.6), 1.2, 1.7, CREAM)
    cherry(m, (0, -0.15, 6.7), 0.58)
    wafer(m, (-0.95, -1.05, 4.7), (1.1, 0.42, 3.4), (12, -14, 18))
    M = place((1.05, -1.0, 4.6), (10, 14, 0))
    for i, c in enumerate((CHERRY, CREAM, CHERRY, CREAM)):
        turnery(m, [(0.24, 0.85 * i), (0.24, 0.85 * i + 0.85)], 5, c, M, tex="skin", top=i == 3)


@S.model(tris=500)
def SundaePropPops(m):
    m.piece("Body")
    p = loop(12, 3.4, 0.1, 9, sq=0.8)
    loft(m, [[(*q, 0) for q in p], [(*q, 0.55) for q in offset(p, -0.4)], [(*q, 0.95) for q in offset(p, -1.3)]], CREAM, top=True, smooth=True, tex="skin")

    def pop(loc, rot, w, h, cols):
        M = place(loc, rot)
        q = ccw(square(0.75, 0.32))
        loft(m, [[(*u, 0) for u in q], [(*u, 1.9) for u in q]], WAFER, M=M, tex="wood")
        out = ccw([(-w, 0), (w, 0), (w, h - w * 0.9), (w * 0.72, h - w * 0.28), (w * 0.28, h), (-w * 0.28, h), (-w * 0.72, h - w * 0.28), (-w, h - w * 0.9)])
        F = M @ place((0, 0, 1.6)) @ look((0, 0, 0), (0, 1, 0))
        cut = [0, h * 0.36, h * 0.62, h + 1]
        for z0, z1, col in zip(cut, cut[1:], cols):
            q = clip(clip(out, (0, z0), (0, -1)), (0, z1), (0, 1))
            q = [a for k, a in enumerate(q) if math.dist(a, q[k - 1]) > 0.02]
            if len(q) > 2:
                lay = lambda d, t: [(*a, t) for a in offset(ccw(q), d)]
                loft(m, [lay(-0.14, -0.62), lay(0, -0.45), lay(0, 0.45), lay(-0.14, 0.62)], col, M=F, top=True, bottom=True, tex="goo", ts=1.3)

    pop((0.1, -0.5, 0.6), (-4, 0, 0), 1.5, 4.4, (BLUE, CREAM, CHERRY))
    pop((2.0, 0.45, 0.4), (-8, 17, -8), 1.1, 3.1, (MINT, MINT, LEMON))
    pop((-2.0, 0.5, 0.4), (-8, -16, 8), 1.1, 3.0, (STRAW, STRAW, FUDGE))
    scatter(m, [((x, y, 0.72), (x * 0.1, y * 0.2, 1), a, c) for x, y, a, c in ((0.6, 1.75, 30, CHERRY), (-0.7, 1.9, 110, MINT), (1.6, 1.8, 70, BLUE), (-1.9, 1.75, 10, LEMON))], size=(0.6, 0.24, 0.14))


@S.model(tris=500)
def SundaePropCherries(m):
    m.piece("Body")
    ruff = lambda q, z, k: [(x * (1 if i % 2 else 1 - k), y * (1 if i % 2 else 1 - k), z) for i, (x, y, _) in enumerate(ring(q, z, 16))]
    loft(m, [ruff(3.2, 0, 0.14), ruff(3.35, 0.45, 0.14), ruff(2.5, 1.0, 0.12)], CREAM, top=True, smooth=True, tex="skin")
    for x, y, r, s in ((1.15, 0.25, 1.4, 0), (-1.25, 0.05, 1.25, 20)):
        turnery(m, [(r * 0.55, 0), (r * 0.95, r * 0.42), (r, r * 0.95), (r * 0.8, r * 1.5), (r * 0.35, r * 1.78), (0, r * 1.62)], 10, CHERRY, place((x, y, 0.65)), start=s, tex="goo", ts=1.2)
        d = Vector((-0.35, 0.6, 0.72)).normalized()
        glint(m, look(Vector((x, y, 0.65 + r * 0.95)) + d * r * 0.98, d, 35), r * 0.26, r * 0.15, up=0.05)
    knot = (0.15, -0.55, 5.0)
    m.tube([(1.15, 0.25, 2.85), (0.95, -0.15, 4.0), knot], [0.13, 0.13, 0.18], "#7CC53E", c2="#2E8E4A", sides=5, curve=True, tex="wood")
    m.tube([(-1.25, 0.05, 2.6), (-0.75, -0.2, 4.0), knot], [0.13, 0.13, 0.18], "#7CC53E", c2="#2E8E4A", sides=5, curve=True, tex="wood")
    for tip in ((2.2, -0.2, 5.1), (-1.7, 0.1, 5.35)):
        frond(m, knot, tip, 0.62, ("#8AD648", "#2C9A5C"), sag=0.3)
    scatter(m, [((2.7 * math.cos(rad(a)), 2.7 * math.sin(rad(a)), 0.93), (math.cos(rad(a)), math.sin(rad(a)), 1.4), a * 3, (BLUE, LEMON, STRAW, MINT)[i % 4]) for i, a in enumerate(range(20, 360, 48))], size=(0.6, 0.24, 0.14))


@S.model(tris=500)
def SundaePropSplit(m):
    m.piece("Body")
    n = 14
    boat = lambda a, b, z, lift=0.0: [(a * math.cos(2 * math.pi * i / n), b * math.sin(2 * math.pi * i / n), z + lift * abs(math.cos(2 * math.pi * i / n)) ** 3) for i in range(n)]
    loft(m, [boat(2.3, 1.2, 0), boat(2.6, 1.5, 0.3), boat(3.9, 2.35, 1.35, 0.5), boat(4.05, 2.5, 1.6, 0.5), boat(3.6, 2.1, 1.55, 0.5)], GLASS, tex="crystal")
    loft(m, [boat(3.7, 2.2, 1.45, 0.45)], CREAM, top=True, smooth=True, tex="skin")
    for s in (-1, 1):
        m.tube([(-3.5, s * 1.0, 2.35), (-1.8, s * 1.5, 1.75), (1.8, s * 1.5, 1.75), (3.5, s * 1.0, 2.35)], [0.2, 0.52, 0.52, 0.2], LEMON[0], c2="#FFB02A", sides=6, curve=False, tex="skin")
    for x, c, s in ((-2.0, MINT, 0), (0, VANILLA, 12), (2.0, STRAW, 20)):
        scoop(m, (x, 0, 1.75), 1.12 if x else 1.25, c, n=9, start=s, tall=1.15)
    drip = [(x, y, z - (0.0, 0.5, 0.15)[i % 3]) for i, (x, y, z) in enumerate(ring(1.3, 2.75, 9, 12))]
    loft(m, [drip, ring(1.12, 2.9, 9, 12), ring(0.76, 3.28, 9, 12), [(0, 0, 3.48)]], FUDGE, smooth=True, tex="goo")
    cherry(m, (0, 0, 3.35), 0.5)


S.run()
