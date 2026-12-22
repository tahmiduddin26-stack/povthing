"""Landmarks, set c: one huge climbable centrepiece for Swamp, Wreck, Sundae, Forge, Sunken, Jungle, Station and Cosmos.
About 44 x 44, up to 26 high. Every flat standing top is declared with step(); landmarks_c_check.py measures them on the
baked mesh and writes src/shared/Landmarks/<Id>.luau."""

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
from kit import INK

S = kit.Set("landmarks_c")


def _closed_tree(ob, plain=kit._tree):
    """Open sheets have no inside, so they must never hide other faces."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    shut = all(e.is_manifold for e in bm.edges)
    bm.free()
    return plain(ob) if shut else BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])


kit._tree = _closed_tree


def landmark(fn):
    """Model plus its list of standing tops (kept beside the baked model for the check script)."""
    def build(m):
        m.steps = []
        m.piece("Body")
        fn(m)
        for q in m.pieces["Body"]["parts"]:  # nothing dips below the floor
            for v in q["ob"].data.vertices:
                v.co.z = max(v.co.z, 0.0)
        with open(os.path.join(S.dir, fn.__name__ + "_steps.txt"), "w") as f:
            json.dump(m.steps, f)

    build.__name__ = fn.__name__
    return S.model(tris=5000, res=1024)(build)


def step(m, x, y, top, half, half_y=None):
    m.steps.append([x, y, top, half, half_y or half])


# ---------------------------------------------------------------------- helpers
def rad(a):
    return math.radians(a)


def uncool(c, k=1.0):
    """The bake darkens low side faces towards violet. This undoes it, so stacked pieces match at the joint."""
    v = [int(c[i : i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(min(255, round(x * (1 + (f - 1) * k))) for x, f in zip(v, (1.15, 1.12, 1.03)))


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


def seam(m, path, z, color, w=0.2, ends=(0.45, 0.45), **kw):
    """Flat glowing line that lies in a crack and always faces up. ends = width factor at both ends."""
    P = [Vector(p) for p in path]
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        k = w / 2 * (ends[0] if i == 0 else ends[1] if i == len(P) - 1 else 1.0)
        rows.append([bm.verts.new((p.x - d.y * s * k, p.y + d.x * s * k, z)) for s in (-1, 1)])
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[0], b[0], b[1], a[1]))
    kw.setdefault("tex", "glow")
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    if me.polygons[0].normal.z < 0:
        me.flip_normals()
    return m


def stud(m, loc, out, r=0.22, h=0.2, color="#FFC22E", sides=5, **kw):
    """Pyramid rivet on a surface."""
    d = Vector(out).normalized()
    e = tuple(math.degrees(x) for x in d.to_track_quat("Z", "Y").to_euler())
    kw.setdefault("tex", "metal")
    kw.setdefault("c2", "#C85F1C")
    kw.setdefault("smooth", False)
    return m.lathe(Vector(loc) - d * 0.06, [(r, 0), (r * 0.55, h + 0.06), ], color, e, sides, **kw)


def tongue(m, p, h, r, color, tip=(0, 0), sides=5, turn=0, full=False, tex="glow", **kw):
    """One hard flame lick standing on p; tip bends the point sideways."""
    p = Vector(p)
    lv = [(0.78, 0.0, 0.0), (1.0, 0.2, 0.06), (0.5, 0.58, 0.42)] if full else [(0.8, 0.0, 0.0), (1.0, 0.24, 0.1)]
    bm = bmesh.new()
    rows = [[bm.verts.new((p.x + tip[0] * t + r * k * math.cos(rad(turn + 360 * i / sides)), p.y + tip[1] * t + r * k * math.sin(rad(turn + 360 * i / sides)), p.z + h * z)) for i in range(sides)] for k, z, t in lv]
    top = bm.verts.new((p.x + tip[0], p.y + tip[1], p.z + h))
    for a, b in zip(rows, rows[1:]):
        for i in range(sides):
            bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
    for i in range(sides):
        bm.faces.new((rows[-1][i], rows[-1][(i + 1) % sides], top))
    bm.faces.new(rows[0][::-1])
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, tex=tex, smooth=True, **kw)


def side_plate(m, x, outline, th, color, **kw):
    """Cut-out standing in the YZ plane: outline = (y, z) points."""
    return m.plate((x, 0, 0), outline, th, color, rot=(0, 0, 90), **kw)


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


def shards(seeds, edge, gap=0.16):
    """Cut an outline into one cell per seed (Voronoi), each shrunk by gap."""
    out = []
    for i, p in enumerate(seeds):
        cell = ccw(edge)
        for j, q in enumerate(seeds):
            if i == j:
                continue
            n = Vector((q[0] - p[0], q[1] - p[1]))
            mid = Vector(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))
            new = []
            for a, b in zip(cell, cell[1:] + cell[:1]):
                da, db = (Vector(a) - mid).dot(n), (Vector(b) - mid).dot(n)
                if da <= 0:
                    new.append(a)
                if (da < 0) != (db < 0) and abs(da - db) > 1e-6:
                    t = da / (da - db)
                    new.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            cell = new
        cell = [c for c, d in zip(cell, cell[1:] + cell[:1]) if (Vector(c) - Vector(d)).length > 0.3]
        out.append(inset(cell, gap) if gap else cell)
    return out


def rock(m, seed, x, y, r, h, color, n=7, top=0.7, z=0.0, rough=0.16, sx=1.0, sy=1.0, **kw):
    """Chunky boulder: wobbly outline, widest a third of the way up."""
    p = pool(seed, n, r, rough, x, y, sx, sy)
    return loft(m, [(inset(p, r * 0.08), z), (p, z + h * 0.4), (inset(p, r * (1 - top)), z + h)], color, **kw)


def gear(r, n, depth, x=0.0, y=0.0, turn=0.0, fat=0.27):
    """Cog outline with n blunt teeth, tooth 0 centred on turn."""
    out, p = [], 360 / n
    for i in range(n):
        for a, k in ((-fat - 0.09, r - depth), (-fat + 0.07, r), (fat - 0.07, r), (fat + 0.09, r - depth)):
            out.append(polar(k, turn + p * (i + a), x, y))
    return out


def drum(m, x, y, levels, color, n=10, turn=0.0, **kw):
    """Round-ish solid standing at x, y: levels = [(radius, z), ...]."""
    return loft(m, [(ngon(n, r, x, y, turn), z) for r, z in levels], color, **kw)


def sweep(m, rings, color, **kw):
    """Closed solid through a list of rings of 3D points."""
    bm = bmesh.new()
    rows = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def patch(m, pts, color, up=(0, 0, 1), **kw):
    """Painted flat polygon anywhere in space, facing up."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    bmesh.ops.triangulate(bm, faces=[f])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    for p in me.polygons:
        if p.normal.dot(Vector(up)) < 0:
            p.flip()
    me.update()
    return m


def front(m, poly, y, color, x=0.0, z=0.0, **kw):
    """Paint on a wall that looks towards +Y."""
    return patch(m, [(x + a, y, z + b) for a, b in poly], color, up=(0, 1, 0), **kw)


def planks(m, x0, x1, y0, y1, z, th, n, cols, along="y", gap=0.14, rag=0.0, seed=1, c2=None, **kw):
    """Deck of n boards. rag = how uneven the board ends are."""
    q = random.Random(seed)
    w = ((x1 - x0) if along == "y" else (y1 - y0)) / n
    kw.setdefault("tex", "wood")
    for i in range(n):
        a, b = q.uniform(0, rag), q.uniform(0, rag)
        c = cols[i % len(cols)]
        r = (x0 + i * w + gap / 2, x0 + (i + 1) * w - gap / 2, y0 + a, y1 - b) if along == "y" else (x0 + a, x1 - b, y0 + i * w + gap / 2, y0 + (i + 1) * w - gap / 2)
        chunk(m, [(r[0], r[2]), (r[1], r[2]), (r[1], r[3]), (r[0], r[3])], z - th, z, c, ch=0.09, drop=0.12, c2=c2, **kw)


def twist(m, path, n, color, lobe=0.16, spin=40, **kw):
    """Gnarled trunk: path = [(x, y, z, radius), ...], fluted and turning as it climbs."""
    rings = []
    for i, (x, y, z, r) in enumerate(path):
        rings.append([(*polar(r * (1 + (lobe if k % 2 else -lobe)), spin * i + 360 * k / (2 * n), x, y), z) for k in range(2 * n)])
    return sweep(m, rings, color, **kw)


def spot(m, x, y, z, r, color, n=8, lift=0.06, turn=0, **kw):
    return decal(m, ngon(n, r, x, y, turn), z + lift, color, **kw)


def ringpaint(m, x, y, z, r0, r1, color, n=12, lift=0.06, turn=0.0, **kw):
    """Painted ring on a deck."""
    bm = bmesh.new()
    a, b = [[bm.verts.new((*p, z + lift)) for p in ngon(n, r, x, y, turn)] for r in (r0, r1)]
    for i in range(n):
        bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    return face_up(m)


def starpoly(r, x=0.0, y=0.0, n=5, k=0.45, turn=90):
    return [polar(r if i % 2 == 0 else r * k, turn + 180 * i / n, x, y) for i in range(2 * n)]


def frame(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# ---------------------------------------------------------------------- swamp: witch's tree house and cauldron
@landmark
def LandmarkSwamp(m):
    WOOD, BARK, PLANK = dict(tex="wood", c2="#7A4848", ts=2.4), dict(tex="wood", c2="#5A3C50", ts=2.4), dict(tex="wood", c2="#C08350", ts=2.6)
    MOSS, PAD, BREW = dict(tex="skin", c2="#2E9158", ts=4), dict(tex="skin", c2="#46B05C", ts=4), dict(tex="goo", c2="#4CD040", ts=3)
    IRON, HAT = dict(tex="metal", c2="#403C74", ts=2), dict(tex="scales", c2="#5C2FA4", ts=1.7)

    def lantern(x, y, z, k=1.0):
        m.lathe((x, y, z), [(0.75 * k, 0), (0.85 * k, 0.2 * k)], "#7472A2", sides=6, smooth=False, **IRON)
        m.lathe((x, y, z + 0.2 * k), [(0.66 * k, 0), (0.7 * k, 1.1 * k)], "#FFCB3E", sides=6, smooth=False, tex="glow")
        m.lathe((x, y, z + 1.3 * k), [(1.0 * k, 0), (0, 1.0 * k)], "#9C5CD6", sides=6, smooth=False, tex="skin", c2="#5C2FA4")

    def toad(x, y, r, h, col="#FF8A3A"):
        m.lathe((x, y, 0), [(r * 0.42, 0), (r * 0.3, h * 0.7)], "#FFE6B4", sides=6, tex="skin", c2="#E8B676")
        m.lathe((x, y, h * 0.62), [(r * 0.95, 0), (r, h * 0.12), (r * 0.6, h * 0.34), (0, h * 0.44)], col, sides=8, tex="spots", c2="#FFE6B4", ts=5)

    # boggy ground that ties it all together
    bog = pool(6, 16, 21.0, 0.06)
    loft(m, [(bog, 0), (inset(bog, 1.0), 0.6)], "#6FA544", **{**MOSS, "c2": "#2C6E56"})
    for sd, x, y, r in ((1, -2.6, 12.4, 4.4), (2, 17.4, 3.6, 2.6), (3, 3.6, -8.6, 3.2)):
        decal(m, pool(sd, 9, r, 0.16, x, y, 1.0, 1.2), 0.66, "#2FA79A", tex="goo", c2="#1C6E86", ts=4)
        for k in range(3):
            q = polar(r * 0.55, 130 * k + 40 * sd, x, y)
            decal(m, [q] + [polar(r * 0.27, 30 + 300 * n / 7 + 50 * k, *q) for n in range(8)], 0.74, "#A2E04E", **PAD)
    # big trunk, roots and the deck it carries
    twist(m, [(-8, -8.5, 0, 9.4), (-8, -8.7, 2.2, 7.4), (-8.6, -9.2, 7, 6.2), (-8.2, -9, 11, 6.5), (-8, -9, 13.7, 8.2)], 6, "#A87A62", spin=16, **BARK)
    for a, L, b in ((68, 7.5, 12), (112, 7.5, -14), (160, 9, 14), (205, 7.5, -12), (252, 7, 12), (-28, 9, 14), (18, 7.5, -12)):
        p, q, r = polar(6.0, a, -8, -9), polar(6.5 + L * 0.45, a + b, -8, -9), polar(6 + L, a + b * 0.4, -8, -9)
        m.tube([(*p, 3.6), (*q, 1.5), (*r, 0.1)], [1.9, 1.35, 0.35], "#A87A62", sides=6, smooth=False, **BARK)
    for i, (x, y) in enumerate(((-17.5, -0.6), (1.6, -0.6), (-17.5, -18), (1.6, -18))):
        bar(m, (x * 0.84 - 1.2, -9 + (y + 9) * 0.5, 7.5), (x, y, 13.8), 1.3, "#96705C", sides=5, **BARK)
    chunk(m, frame(-19.0, 3.0, -20, 1.0), 13.2, 14.35, "#7E5648", ch=0.05, **WOOD)
    planks(m, -19.6, 3.6, -20.6, 1.4, 14.5, 0.55, 11, ("#EBC185", "#DDAE72", "#F4D098"), rag=0.8, seed=4, c2="#C08350", ts=2.6)
    step(m, -8, -2.7, 14.5, 10.6, 3.6)
    # house with a crooked hat for a roof
    loft(m, [(rect(10.6, 8.4, -9.5, -14), 14.4), (rect(11.6, 9.2, -9.5, -14), 19.4)], "#B0785A", **WOOD)
    for x in (-15.2, -3.8):
        for y in (-18.4, -9.5):
            bar(m, (x * 0.95 - 0.4, y, 14.4), (x, y, 19.5), 1.0, "#7E5648", **BARK)
    front(m, [(-1.5, 0), (1.5, 0), (1.5, 3.2), (0.8, 4.0), (-0.8, 4.0), (-1.5, 3.2)], -9.1, "#7E4CC4", x=-11.8, z=14.5, tex="wood", c2="#4A2894", ts=3)
    front(m, ngon(6, 0.3), -9.0, "#FFCB3E", x=-10.8, z=16.3, tex="glow")
    front(m, ngon(8, 1.75, turn=22.5), -9.05, "#7E5648", x=-6.6, z=17, tex="wood")
    front(m, ngon(8, 1.35, turn=22.5), -8.95, "#FFDB5E", x=-6.6, z=17, tex="glow")
    front(m, rect(0.25, 2.6), -8.9, "#7E5648", x=-6.6, z=17)
    front(m, rect(2.6, 0.25), -8.88, "#7E5648", x=-6.6, z=17)
    o = lambda r, x, y, z: ([(x + a * 1.12, y + b * 0.92) for a, b in ngon(10, r)], z)
    loft(m, [o(8.6, -9.5, -14, 18.6), o(8.5, -9.5, -14, 19.1), o(5.4, -9.5, -14.2, 20.5), o(3.9, -9.3, -14.3, 22.2), o(2.3, -8.6, -14.2, 24.0), o(1.2, -7.2, -14.0, 25.2), o(0.25, -5.2, -13.8, 25.9)], "#A868E4", **HAT)
    loft(m, [o(5.65, -9.5, -14.2, 20.2), o(4.9, -9.4, -14.25, 21.4)], "#FFCB3E", tex="skin", c2="#F08C2A", ts=3)
    m.box((-9.3, -9.35, 20.9), (2.0, 0.6, 1.7), "#FFF1A8", rot=(-22, 0, 0), bevel=0.2, tex="metal", c2="#FFCB3E")
    loft(m, [(rect(2.2, 2.2, -16, -17), 19), (rect(2.0, 2.0, -16.4, -17), 24.2)], "#7472A2", tex="brick", c2="#403C74", ts=3)
    chunk(m, rect(2.9, 2.9, -16.4, -17), 24, 24.9, "#8E8CBC", **IRON)

    # cauldron with a lily pad floating on the brew
    cx, cy = 9.6, 10.2
    m.lathe((cx, cy, 0), [(6.0, 0.8), (8.6, 2.6), (9.4, 4.6), (8.8, 6.6), (8.0, 7.4)], "#6E6BA6", sides=14, smooth=False, **IRON)
    loop = [(ngon(14, r, cx, cy), z) for r, z in ((8.0, 7.0), (9.5, 7.3), (9.6, 8.1), (9.2, 8.5), (7.9, 8.5), (7.6, 7.6))]
    hoop(m, loop, "#8886BE", **IRON)
    decal(m, ngon(14, 8.0, cx, cy), 7.8, "#BEFA3E", **BREW)
    pad = [polar(6.9 * (0.96 if i % 2 else 1), 40 + 340 * i / 17, cx, cy) for i in range(18)] + [polar(5.6, 30, cx, cy)]
    chunk(m, pad, 7.7, 8.6, "#A2E04E", ch=0.25, drop=0.25, **PAD)
    inner = [polar(6.2, 44 + 332 * i / 16, cx, cy) for i in range(17)]
    ribbon(m, inner, [0.3] * 17, 8.66, "#E4F79A", tex="plain")
    for i in range(9):
        a = 66 + 36 * i
        ribbon(m, [polar(1.0, a, cx, cy), polar(5.6, a, cx, cy)], [0.42, 0.14], 8.66, "#E4F79A", tex="plain")
    step(m, cx, cy, 8.6, 4.3)
    for a, r, s in ((30, 7.0, 0.9), (22, 7.3, 0.5), (200, 7.4, 0.55), (120, 7.4, 0.6), (300, 7.35, 0.6)):
        m.ball((*polar(r, a, cx, cy), 7.9), s, "#E2FF9A", detail=1, tex="glow")
    drip = [(-3.0, 8.62), (3.0, 8.62), (3.1, 6.4), (2.3, 5.2), (1.5, 6.3), (0.5, 3.2), (-0.7, 5.6), (-1.7, 4.4), (-2.8, 6.4)]
    for az in (62, 185):
        d = Vector((math.cos(rad(az)), math.sin(rad(az)), 0))
        t = Vector((-d.y, d.x, 0))
        bulge = lambda z: 9.75 if z > 4.5 else 9.55
        rows = [[tuple(Vector((cx, cy, z)) + t * x + d * math.sqrt((bulge(z) + k) ** 2 - x * x)) for x, z in drip] for k in (-1.2, 0.05)]
        sweep(m, rows, "#BEFA3E", **BREW)
    for i in range(7):
        a = 20 + 360 * i / 7
        bar(m, (*polar(10.6, a, cx, cy), 0.7), (*polar(4, a, cx, cy), 0.9), 1.7, "#8A5E4C", sides=6, **BARK)
        tongue(m, (*polar(8.3, a + 25, cx, cy), 0), 3.2, 1.2, "#FFB43C" if i % 2 else "#FF7A2E", tip=polar(0.6, a + 25), full=True)
    m.tube([(*polar(7.2, 262, cx, cy), 7.4), (*polar(9.8, 262, cx, cy), 13.5)], [0.55, 0.45], "#EBC185", sides=6, smooth=False, **PLANK)
    m.ball((*polar(9.9, 262, cx, cy), 13.8), 0.9, "#EBC185", detail=1, **PLANK)

    # stump
    sx, sy = -14.2, 13.2
    q = [polar(6.6 if i % 2 else 5.7, 24 * i, sx, sy) for i in range(15)]
    big = [polar(8.0 if i % 2 else 5.9, 24 * i, sx, sy) for i in range(15)]
    loft(m, [(big, 0), ([polar(6.7 if i % 2 else 5.8, 24 * i, sx, sy) for i in range(15)], 1.6), (q, 4.1)], "#B4856A", **BARK)
    chunk(m, [polar(6.8, 24 * i, sx, sy) for i in range(15)], 3.8, 4.45, "#94CE40", ch=0.3, drop=0.3, **MOSS)
    chunk(m, ngon(12, 5.9, sx, sy), 4.2, 4.6, "#FFE6B4", ch=0.1, tex="skin", c2="#E8B676", ts=4)
    for r in (1.0, 2.5, 4.0):
        ringpaint(m, sx, sy, 4.6, r, r + 0.4, "#D99E62", tex="plain")
    step(m, sx, sy, 4.6, 4.0)
    toad(-20.3, 9.6, 1.6, 3.0)
    toad(-21, 12.4, 1.0, 1.9, "#E4564A")

    # giant toadstool
    tx, ty = 15.6, -3.4
    drum(m, tx, ty, [(4.6, 0), (3.5, 1.6), (3.0, 7), (3.6, 9.6)], "#FFE6B4", n=9, tex="skin", c2="#E8B676", ts=3)
    m.lathe((tx, ty, 0), [(3.6, 8.0), (6.2, 8.9), (6.5, 9.7), (6.1, 11.0), (5.2, 11.5)], "#FF7A34", sides=14, tex="skin", c2="#D0403C", ts=3)
    chunk(m, ngon(14, 5.25, tx, ty), 11.3, 11.6, "#FF9448", ch=0.1, tex="skin", c2="#EE6038", ts=3)
    for x, y, r in ((0, 0, 2.1), (3.3, 1.9, 0.9), (-3.1, 2.4, 1.1), (2.4, -3.2, 1.1), (-3.1, -2.2, 0.9)):
        spot(m, tx + x, ty + y, 11.6, r, "#FFF3CF", tex="skin", c2="#FFE0A0", ts=4)
    for a in range(0, 360, 60):
        p = Vector(polar(6.15, a + 20, tx, ty))
        n = Vector((math.cos(rad(a + 20)), math.sin(rad(a + 20)), 0.45)).normalized()
        m.lathe((p.x, p.y, 10.35), [(1.0, -0.2), (0.75, 0.16)], "#FFF3CF", rot=tuple(math.degrees(v) for v in n.to_track_quat("Z", "Y").to_euler()), sides=7, smooth=False)
    step(m, tx, ty, 11.6, 3.6)

    # second trunk with the lookout
    nx, ny = 10.6, -15.0
    twist(m, [(nx + 1, ny + 0.6, 0, 5.4), (nx + 1.2, ny, 3, 3.6), (nx + 0.4, ny - 0.4, 9, 3.0), (nx - 0.5, ny, 15, 2.9), (nx, ny, 19.9, 4.6)], 5, "#A87A62", spin=24, **BARK)
    chunk(m, ngon(10, 6.0, nx, ny), 19.6, 20.6, "#94CE40", ch=0.35, drop=0.4, **MOSS)
    chunk(m, ngon(10, 5.5, nx, ny), 20.4, 20.9, "#F4D098", ch=0.1, tex="wood", c2="#C98A54", ts=2.6)
    decal(m, starpoly(2.6, nx, ny), 20.96, "#9C5CD6", tex="skin", c2="#5C2FA4", ts=4)
    step(m, nx, ny, 20.9, 3.7)
    m.tube([(nx + 0.5, ny - 1.6, 14), (nx + 5, ny - 4.6, 19), (nx + 7.4, ny - 5.4, 24), (nx + 5.6, ny - 6, 25.6)], [1.3, 1.0, 0.7, 0.2], "#A87A62", sides=6, smooth=False, **BARK)
    m.tube([(nx + 6.8, ny - 5.3, 21.6), (nx + 9.6, ny - 3.2, 22.6)], [0.6, 0.25], "#A87A62", sides=5, smooth=False, **BARK)
    lantern(nx + 9.4, ny - 3.4, 19.8, 1.1)
    m.tube([(nx - 0.6, ny + 0.6, 15.4), (nx - 1, ny + 5.6, 17.4), (nx - 0.8, ny + 7.8, 17.0)], [1.1, 0.7, 0.3], "#A87A62", sides=6, smooth=False, **BARK)
    lantern(nx - 0.8, ny + 7.6, 14.4, 1.1)
    for i in range(6):  # moss hanging from the lookout and the deck
        p = polar(5.5, 60 * i + 14, nx, ny)
        m.lathe((*p, 19.9), [(0.9, 0), (0.7, -0.9), (0, -2.6 - (i % 3))], "#7FC23A", sides=4, smooth=False, **MOSS)
    for x, L in ((-18.4, 3.6), (-14.6, 2.2), (-3.4, 3.0), (0.6, 4.2)):
        m.lathe((x, 1.0, 13.9), [(1.1, 0), (0.8, -1.0), (0, -L)], "#7FC23A", sides=4, smooth=False, **MOSS)
    lantern(-19.4, 0.9, 10.4, 1.1)
    # rope ladder up to the deck
    for s in (-1.3, 1.3):
        bar(m, (-10.5 + s, 3.4, 0.1), (-10.5 + s, 1.7, 14.6), 0.5, "#EBC185", **PLANK)
    for i in range(8):
        z = 1.3 + 1.7 * i
        m.box((-10.5, 3.4 - 1.7 * z / 14.5 + 0.1, z), (3.6, 0.6, 0.5), "#F4D098", bevel=0, **PLANK)


# ---------------------------------------------------------------------- wreck: pirate ship broken in two
@landmark
def LandmarkWreck(m):
    HULL, RED, GOLD, IRON = dict(tex="wood", c2="#4A2A40", ts=2.2), dict(tex="wood", c2="#8E1C40", ts=2.4), dict(tex="metal", c2="#D8741C", ts=2), dict(tex="metal", c2="#2E3358", ts=2)
    SAND, KEG = dict(tex="skin", c2="#8E7A5E", ts=5), dict(tex="wood", c2="#6C2F2E", ts=2.4)
    DRIFT = ("#C4D2DA", "#AEBFCB", "#D3DDDD", "#A3B5C2")

    def ship(poly, z0, z1, lean=0.0, ch=1.0):
        """Planked hull box from z0 to z1 in strakes, red below the deck."""
        zs = [z0]
        while zs[-1] + 2.6 < z1 - 1.2:
            zs.append(zs[-1] + 2.3)
        zs += [z1 - 1.1, z1]
        for i, (a, b) in enumerate(zip(zs, zs[1:])):
            k0, k1 = lean * (1 - (a - z0) / (z1 - z0)) ** 2, lean * (1 - (b - z0) / (z1 - z0)) ** 2
            top = b == z1
            loft(m, [(inset(poly, k0 - (0.35 if top else 0.12)), a - (0.05 if i else 0)), (inset(poly, k1 - (0.35 if top else 0.0)), b)], "#E0463C" if top else ("#9C6248", "#84503C")[i % 2], **(RED if top else HULL))

    def rail(pts, z, h=1.1):
        for a, b in zip(pts, pts[1:]):
            bar(m, (*a, z + h), (*b, z + h), 0.75, "#E0463C", **RED)
        for p in pts:
            m.box((*p, z + h * 0.6), (0.9, 0.9, h * 1.35 + 0.4), "#FFCB38", bevel=0.15, **GOLD)

    def port(x, y, z, s):
        m.box((x, y - s * 0.1, z), (2.6, 0.7, 2.2), "#E0463C", bevel=0, **RED)
        m.box((x, y + s * 0.16, z), (1.9, 0.5, 1.6), "#2E1E38", bevel=0)
        m.cyl((x, y + s * 0.9, z), 0.62, 2.4, "#FFCB38", rot=(90, 0, 0), sides=8, bevel=0.15, **GOLD)
        m.cyl((x, y + s * 2.06, z), 0.36, 0.14, INK, rot=(90, 0, 0), sides=8, bevel=0)

    # sand drifts it lies in
    rock(m, 5, -10, 0, 12.6, 2.2, "#C4AA7C", n=12, top=0.75, sx=0.98, sy=0.92, **SAND)
    rock(m, 8, 12.6, 0, 9.4, 2.0, "#C4AA7C", n=11, top=0.7, sy=1.16, **SAND)
    rock(m, 11, 3, 13, 7.4, 1.4, "#C4AA7C", n=10, top=0.65, sx=1.2, **SAND)

    # stern: three decks
    base = ccw([(-0.2, -7.2), (-0.2, 7.2), (-8, 8.0), (-17, 7.6), (-21.6, 6.2), (-21.6, -6.2), (-17, -7.6), (-8, -8.0)])
    ship(base, 0, 7.3, lean=3.0)
    q = ccw([(-7.2, -8.0), (-7.2, 8.0), (-15, 7.7), (-21.6, 6.4), (-21.6, -6.4), (-15, -7.7)])
    ship(q, 7.2, 13.8)
    p = ccw([(-14.5, -7.7), (-14.5, 7.7), (-21.8, 6.6), (-21.8, -6.6)])
    ship(p, 13.7, 20.1)
    planks(m, -7.2, 1.9, -6.9, 6.9, 7.5, 0.5, 9, DRIFT, along="x", rag=1.3, seed=3, c2="#6E7F9C", ts=2.4)
    planks(m, -14.4, -6.5, -7.4, 7.4, 14.0, 0.5, 9, DRIFT[1:] + DRIFT[:1], along="x", c2="#6E7F9C", ts=2.4)
    planks(m, -21.7, -14.2, -6.4, 6.4, 20.3, 0.5, 5, DRIFT, along="y", c2="#6E7F9C", ts=2.4)
    step(m, -3.0, 0, 7.5, 3.5, 5.6)
    step(m, -10.25, 0, 14.0, 3.5, 6.2)
    step(m, -17.95, 0, 20.3, 3.5, 5.2)
    rail([(-14.6, 7.6), (-21.9, 6.5), (-21.9, -6.5), (-14.6, -7.6)], 20.2)
    rail([(-7.0, 7.9), (-14.2, 7.8)], 13.9)
    rail([(-7.0, -7.9), (-14.2, -7.8)], 13.9)
    # captain's doors and windows on the two bulkheads, treasure-gold stern
    for x, z in ((-7.05, 7.6), (-14.35, 14.1)):
        for y, w, h, c in ((0, 2.6, 4.2, "#C0703E"), (-4.6, 2.0, 2.2, "#FFE27A"), (4.6, 2.0, 2.2, "#FFE27A")):
            up = 0 if w > 2.3 else 1.6
            m.box((x, y, z + up + h / 2), (0.7, w + 0.7, h + 0.5), "#FFCB38", bevel=0, **GOLD)
            m.box((x + 0.12, y, z + up + h / 2), (0.7, w, h), c, bevel=0, tex="wood" if c != "#FFE27A" else "glow", c2="#6C2F2E", ts=3)
    for y in (-3.9, 0, 3.9):
        m.box((-21.7, y, 10.6), (0.9, 2.8, 3.4), "#FFCB38", bevel=0, **GOLD)
        m.box((-21.9, y, 10.6), (0.9, 2.0, 2.6), "#FFE27A", bevel=0, tex="glow")
    m.box((-21.9, 0, 15.6), (1.0, 8.4, 2.2), "#FFCB38", bevel=0.3, **GOLD)
    for s in (-1, 1):
        for x, z, y in ((-17.8, 10.6, 7.35), (-12.2, 10.6, 7.95), (-4.2, 4.6, 7.0), (-18.0, 16.8, 7.1)):
            port(x, y * s, z, s)

    # broken edge: ragged planks and ribs
    r = random.Random(7)
    for i in range(7):
        y = -6 + 2 * i
        m.box((0.4 + r.uniform(-0.4, 0.9), y, 1.6 + r.uniform(0, 4)), (r.uniform(2.2, 3.8), 1.7, 1.0), ("#9C6248", "#C0703E")[i % 2], rot=(0, r.uniform(-14, 14), 0), bevel=0, **HULL)
        m.box((5.4 - r.uniform(-0.3, 0.8), y, 1.4 + r.uniform(0, 2.4)), (r.uniform(2.0, 3.4), 1.7, 0.9), ("#C0703E", "#9C6248")[i % 2], rot=(0, r.uniform(-14, 14), 0), bevel=0, **HULL)
    for s in (-1, 1):
        for x, h in ((1.4, 6.6), (4.6, 5.0)):
            m.tube([(x, 4.0 * s, 0.2), (x, 7.4 * s, 2.6), (x, 8.0 * s, h)], [0.7, 0.62, 0.3], "#AEBFCB", sides=5, smooth=False, tex="wood", c2="#5D6C8A", ts=2.4)

    # bow: two decks and the figurehead
    b0 = ccw([(5.2, -7.4), (5.2, 7.4), (13.4, 7.4), (18.6, 5.6), (21.2, 2.2), (21.2, -2.2), (18.6, -5.6), (13.4, -7.4)])
    ship(b0, 0, 5.1, lean=2.2)
    f = ccw([(12.6, -7.4), (12.6, 7.4), (15, 7.0), (19.4, 5.4), (21.8, 2.4), (21.8, -2.4), (19.4, -5.4), (15, -7.0)])
    ship(f, 5.0, 11.2)
    planks(m, 3.8, 12.6, -7.0, 7.0, 5.3, 0.5, 9, DRIFT[2:] + DRIFT[:2], along="x", rag=1.0, seed=9, c2="#6E7F9C", ts=2.4)
    dk = inset(f, 0.35)
    chunk(m, dk, 11.0, 11.5, "#C4D2DA", ch=0.08, tex="wood", c2="#8796AE", ts=2.4)
    for y in (-3.9, -1.3, 1.3, 3.9):
        ribbon(m, [(12.9, y), (20.0 if abs(y) < 2 else 18.8, y)], [0.14, 0.14], 11.55, "#5D6C8A")
    decal(m, starpoly(2.5, 16.3, 0, n=4, k=0.36), 11.57, "#FFCB38", tex="metal", c2="#D8741C")
    step(m, 8.35, 0, 5.3, 3.5, 5.6)
    step(m, 16.5, 0, 11.5, 3.5, 3.9)
    rail([(12.8, 7.2), (15.2, 6.8), (19.4, 5.2)], 11.4)
    rail([(12.8, -7.2), (15.2, -6.8), (19.4, -5.2)], 11.4)
    for s in (-1, 1):
        port(15.2, 6.75 * s, 8.4, s)
    m.box((12.5, 0, 8.0), (0.7, 3.2, 4.2), "#FFCB38", bevel=0, **GOLD)
    m.box((12.36, 0, 7.9), (0.7, 2.4, 3.6), "#C0703E", bevel=0, **KEG)
    m.tube([(19.6, 0, 9.2), (21.8, 0, 11.6), (22.6, 0, 15.0)], [1.0, 0.75, 0.35], "#C0703E", sides=6, smooth=False, **KEG)
    m.ball((21.6, 0, 8.4), (1.2, 1.3, 1.5), "#FFCB38", detail=1, smooth=False, **GOLD)

    # mast between the halves with the torn sail and the crow's nest
    mx = 3.4
    drum(m, mx, 0, [(1.9, 0), (1.3, 2.5), (1.05, 21.0)], "#C0703E", n=8, **KEG)
    for z in (6, 11, 16.5):
        drum(m, mx, 0, [(1.45, z), (1.45, z + 0.8)], "#6C7DA8", n=8, **IRON)
    d = Vector((math.cos(rad(86)), math.sin(rad(86)), 0))
    n = Vector((-d.y, d.x, 0)) 
    at = lambda u, z, k=0.0: Vector((mx, 0, z)) + d * u + n * k
    bar(m, at(-9.6, 18.4, 1.2), at(9.6, 18.4, 1.2), 1.1, "#C4D2DA", sides=6, tex="wood", c2="#5D6C8A", ts=2.4)
    low = [10.2, 8.6, 7.4, 9.4, 8.0, 10.8, 9.0, 11.6]
    W = 2.25
    for i in range(8):
        u0, u1 = -9 + W * i, -9 + W * (i + 1)
        rows = []
        za, zb = low[i], low[i] + (1.6 if i % 2 else -1.2)
        for t in (0, 0.35, 0.75, 1):
            bulge = 1.2 + 0.9 * math.sin(math.pi * min(1, t * 0.9 + 0.05))
            z0, z1 = 18.4 + (za - 18.4) * t, 18.4 + (zb - 18.4) * t
            rows.append([tuple(at(u0, z0, bulge)), tuple(at(u1, z1, bulge)), tuple(at(u1, z1, bulge + 0.3)), tuple(at(u0, z0, bulge + 0.3))])
        sweep(m, rows, "#E0463C" if i % 2 else "#FFF4DA", tex="cloth", c2="#8E1C40" if i % 2 else "#D9BC96", ts=2)
    loft(m, [(ngon(10, 3.4, mx, 0, 18), 19.8), (ngon(10, 5.3, mx, 0, 18), 21.6)], "#C0703E", **KEG)
    drum(m, mx, 0, [(5.55, 21.2), (5.55, 22.0)], "#E0463C", n=10, turn=18, **RED)
    chunk(m, ngon(10, 5.1, mx, 0, 18), 21.8, 22.2, "#C4D2DA", ch=0.08, tex="wood", c2="#8796AE", ts=2.4)
    ringpaint(m, mx, 0, 22.2, 2.7, 3.2, "#FFCB38", tex="metal", c2="#D8741C")
    decal(m, starpoly(2.0, mx, 0), 22.26, "#E0463C", tex="skin", c2="#8E1C40")
    step(m, mx, 0, 22.2, 3.6)
    for a in range(18, 378, 36):
        if a % 72 == 18:
            m.box((*polar(5.4, a, mx, 0), 22.4), (0.7, 0.7, 1.2), "#FFCB38", rot=(0, 0, a), bevel=0, **GOLD)
    bar(m, (mx, -5.3, 20.6), (mx, -5.3, 26.0), 0.5, "#C0703E", sides=5, **KEG)
    m.plate((mx - 2.5, -5.3, 24.3), [(2.4, -1.5), (2.4, 1.5), (-0.4, 1.3), (-2.8, 1.6), (-1.8, 0.1), (-2.8, -1.4), (-0.4, -1.6)], 0.3, "#3B3156", tex="cloth", c2="#1B1830", ts=2)
    for s in (-1, 1):
        patch(m, [(mx - 2.3 + a, -5.3 + 0.2 * s, 24.4 + b) for a, b in ngon(7, 0.8)], "#FFF4DA", up=(0, s, 0))
        for e in (-0.3, 0.3):
            patch(m, [(mx - 2.3 + e + a, -5.3 + 0.25 * s, 24.45 + b) for a, b in ngon(5, 0.2)], INK, up=(0, s, 0))

    # crates and treasure in front: first step up
    chunk(m, turned(rect(8.4, 8.4), 0, 2.2, 14.2), 0, 4.5, "#C4D2DA", ch=0.12, drop=0.2, tex="wood", c2="#7C8CA8", ts=2.4)
    for z in (0.6, 3.6):
        chunk(m, rect(8.8, 8.8, 2.2, 14.2), z, z + 0.7, "#6C7DA8", ch=0.05, **IRON)
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        m.box((2.2 + 3.95 * a, 14.2 + 3.95 * b, 2.3), (1.3, 1.3, 4.4), "#FFCB38", bevel=0.15, **GOLD)
    decal(m, [(2.2 + a * 1.9, 14.2 + b * 1.9) for a, b in ((-1.5, -0.5), (0.2, -0.5), (0.2, -1.1), (1.5, 0), (0.2, 1.1), (0.2, 0.5), (-1.5, 0.5))], 4.56, "#E0463C", tex="skin", c2="#8E1C40", ts=3)
    step(m, 2.2, 14.2, 4.5, 3.8)
    for x, y, h, r_ in ((9.4, 15.6, 3.4, 1.7), (12.4, 13.6, 2.6, 1.4), (-5.2, 16.4, 3.4, 1.7)):
        m.lathe((x, y, 0), [(r_ * 0.8, 0), (r_, h * 0.35), (r_, h * 0.65), (r_ * 0.8, h)], "#D07E48", sides=9, smooth=False, **KEG)
        for z in (0.2, 0.72):
            drum(m, x, y, [(r_ * 1.02, h * z), (r_ * 1.05, h * z + 0.35)], "#6C7DA8", n=9, **IRON)
    rock(m, 3, -11.5, 15.2, 4.0, 1.6, "#FFCB38", n=9, top=0.5, sx=1.3, tex="scales", c2="#D8741C", ts=5)
    for i in range(6):
        x, y = polar(5.6, 62 * i, -11.5, 15.4)
        m.cyl((x, y, 0.2), 0.8, 0.35, "#FFD95A", rot=(8 * (i % 3 - 1), 6, 0), sides=7, bevel=0, **GOLD)
    m.crystal((-12.6, 15.8, 1.1), 0.9, 2.0, "#3FD8E8", c2="#1C7CC8", rot=(14, 10, 0))
    m.crystal((-9.8, 14.8, 1.0), 0.8, 1.7, "#FF5AA0", c2="#A01C80", rot=(-10, 18, 0))
    # anchor leaning on the bow
    with moved(m, (15.5, 9.2, 0.4), (-16, 0, 20), 1.0):
        m.box((0, 0, 4), (1.0, 0.9, 8), "#7C8CB8", bevel=0.2, **IRON)
        m.box((0, 0, 7.0), (5, 0.8, 0.9), "#D07E48", bevel=0.2, **KEG)
        m.torus((0, 0, 8.8), 1.1, 0.35, "#7C8CB8", rot=(90, 0, 0), sides=9, ring=5, smooth=False, **IRON)
        m.tube([(-3.8, 0, 3.0), (-2.6, 0, 0.9), (0, 0, 0.1), (2.6, 0, 0.9), (3.8, 0, 3.0)], [0.3, 0.7, 0.8, 0.7, 0.3], "#7C8CB8", sides=5, smooth=False, **IRON)


# ---------------------------------------------------------------------- sundae: glass, wafer blocks, macarons, cookies
@landmark
def LandmarkSundae(m):
    SKIN = lambda c2, ts=4: dict(tex="skin", c2=c2, ts=ts)
    STRAW, VAN, MINT, BLUE = ("#FF86AC", SKIN("#E94E92")), ("#FFF2CC", SKIN("#FFD68C")), ("#74E6C0", SKIN("#22AEA8")), ("#6FA2FA", SKIN("#5B5ADB"))
    CHOC, WAF, CREAM = ("#A8634A", SKIN("#5E2A3C")), ("#FFCB7A", SKIN("#F09A46")), ("#FFFAEC", SKIN("#FFE3D2"))
    GLASS = dict(tex="crystal", c2="#58B2EE", ts=1.5)
    SPR = ("#F2264C", "#FFD63A", "#3FC9F0", "#FFFFFF", "#6FE08A")

    def sprinkle(x, y, z, seed, r, n=9, r0=0.0, lift=0.07):
        q = random.Random(seed)
        for i in range(n):
            a, d = 360 * (i + q.uniform(-0.2, 0.2)) / n, q.uniform(max(r0, r * 0.45), r)
            c = polar(d, a, x, y)
            decal(m, turned(rect(1.15, 0.38), q.uniform(0, 180), *c), z + lift, SPR[i % 5])

    def scoop(x, y, z, r, c, skirt=11, squash=0.95, cut=None):
        """Ball of ice cream with a frilly foot; cut = height where it is flattened."""
        prof = [(0.98, -0.25), (1.0, 0.05), (0.94, 0.38), (0.72, 0.7), (0.4, 0.9), (0, 0.98)]
        if cut:
            t = (cut - z) / (r * squash)
            prof = [p for p in prof if p[1] < t - 0.05] + [(math.sqrt(max(0.05, 1 - t * t)), t)]
        m.lathe((x, y, z), [(a * r, b * r * squash) for a, b in prof], c[0], sides=14, **c[1])
        pts = [polar(r * (1.14 if i % 2 else 1.0), 180 * i / skirt, x, y) for i in range(2 * skirt)]
        loft(m, [(inset(pts, 0.5), z - 0.25 * r), (pts, z - 0.12 * r), (inset(pts, 0.7), z + 0.1 * r)], c[0], **{**c[1], "smooth": True})

    def waffle(x, y, z, w, d, th):
        """Thick waffle slab with syrup squares, flat top at z."""
        chunk(m, rect(w, d, x, y), z - th, z, WAF[0], ch=0.22, drop=0.3, **WAF[1])
        for i in range(1, 4):
            ribbon(m, [(x - w / 2 + w * i / 4, y - d / 2 + 0.4), (x - w / 2 + w * i / 4, y + d / 2 - 0.4)], [0.34] * 2, z + 0.05, "#E08A3C", **SKIN("#C8662C"))
            ribbon(m, [(x - w / 2 + 0.4, y - d / 2 + d * i / 4), (x + w / 2 - 0.4, y - d / 2 + d * i / 4)], [0.34] * 2, z + 0.055, "#E08A3C", **SKIN("#C8662C"))

    def heart(x, y, z, r, c="#F2264C"):
        pts = [(0, -1), (0.95, 0.05), (0.92, 0.55), (0.5, 0.85), (0, 0.5), (-0.5, 0.85), (-0.92, 0.55), (-0.95, 0.05)]
        decal(m, [(x + a * r, y - b * r) for a, b in pts], z + 0.1, c, tex="goo", c2="#A20A62", ts=3)

    # whipped cream puddle everything stands in
    pud = [polar((21.4 if i % 2 else 19.0) * (1.0 if i % 3 else 0.94), 15 * i, 0, 0) for i in range(24)]
    loft(m, [(pud, 0), (inset(pud, 0.8), 0.8), (inset(pud, 2.4), 1.2)], "#FFFFF4", smooth=True, tex="skin", c2="#FFB9D2", ts=4)
    sprinkle(0, 1, 1.2, 3, 17.4, 26, 12)

    # the glass: foot, short stem, layered bowl
    gx, gy = 0, -6.8
    m.lathe((gx, gy, 0), [(9.6, 0.6), (9.8, 1.6), (6.4, 2.6), (5.4, 3.6), (6.6, 4.8)], "#A9E6FB", sides=16, smooth=False, **GLASS)
    prof = [(6.6, 4.6), (9.0, 6.0), (10.4, 8.2), (11.2, 10.6), (11.7, 13.2), (12.0, 14.2)]
    for (a, b), c in zip(zip(prof, prof[1:]), (CHOC, CREAM, STRAW, VAN, ("#A9E6FB", GLASS))):
        wav = [a, (b[0], b[1])]
        m.lathe((gx, gy, 0), wav, c[0], sides=16, smooth=False, **c[1])
    for i in range(8):  # cut-glass ribs
        a = 45 * i + 11.25
        pts = [(*polar(r + 0.12, a, gx, gy), z) for r, z in prof]
        m.tube(pts, [0.3, 0.55, 0.62, 0.62, 0.55, 0.3], "#D6F6FF", sides=4, curve=False, smooth=False, **GLASS)
    hoop(m, [(ngon(16, r, gx, gy), z) for r, z in ((11.5, 13.8), (12.7, 14.1), (12.9, 14.9), (12.3, 15.4), (11.4, 15.2))], "#DDF8FF", **GLASS)
    chunk(m, ngon(16, 11.7, gx, gy), 14.2, 15.0, VAN[0], ch=0.1, **VAN[1])
    fud = [polar(8.4 if i % 2 else 7.0, 18 * i, 0, -2.2) for i in range(20)]
    fud = [(x * 0.92, max(-6, min(3.3, y * 0.74 + 0.6))) for x, y in fud]
    decal(m, fud, 15.06, "#8A4A38", **SKIN("#5E2A3C"))
    heart(0, -0.5, 15.05, 2.2)
    sprinkle(0, -0.7, 15.05, 8, 6.2, 10, 3.6)
    step(m, 0, -0.9, 15.0, 5.6, 3.5)

    # scoops: the left one carries a waffle disc, the right one the cherry
    scoop(-5.4, -12.4, 15.6, 5.9, STRAW, cut=20.6)
    drum(m, -5.6, -12.6, [(5.2, 20.2), (5.3, 20.5), (5.3, 21.1), (5.15, 21.3)], WAF[0], n=14, **WAF[1])
    ringpaint(m, -5.6, -12.6, 21.3, 4.1, 4.5, "#E08A3C", **SKIN("#C8662C"))
    ringpaint(m, -5.6, -12.6, 21.3, 2.7, 3.0, "#E08A3C", **SKIN("#C8662C"))
    heart(-5.6, -12.6, 21.27, 2.0)
    step(m, -5.6, -12.6, 21.3, 3.6)
    scoop(5.6, -12.6, 15.6, 5.6, BLUE)
    scoop(9.0, -8.2, 15.0, 2.6, MINT, skirt=8)
    m.lathe((5.6, -12.6, 20.2), [(2.9, -0.3), (3.1, 0.5), (2.1, 1.5), (1.0, 2.2)], CREAM[0], sides=9, **CREAM[1])
    m.ball((5.6, -12.6, 23.3), (1.9, 1.9, 1.7), "#F2264C", tex="goo", c2="#A20A62", ts=2, detail=2)
    m.tube([(5.6, -12.6, 24.6), (6.0, -12.8, 25.5), (7.2, -13.2, 25.9)], [0.22, 0.18, 0.24], "#4CB24A", sides=5, smooth=False)
    q = random.Random(4)
    for i in range(9):  # sprinkles on the blue scoop
        a, e = 40 * i, rad(q.uniform(28, 60))
        n = Vector((math.cos(rad(a)) * math.cos(e), math.sin(rad(a)) * math.cos(e), math.sin(e)))
        m.box(Vector((5.6, -12.6, 15.6)) + n * 5.35, (1.1, 0.4, 0.3), SPR[i % 5], rot=tuple(math.degrees(v) for v in n.to_track_quat("Z", "Y").to_euler()), bevel=0)
    # straw and wafer stick in the back
    a, b = Vector((-0.5, -15.6, 14)), Vector((1.6, -19.6, 25.4))
    for i in range(6):
        bar(m, a.lerp(b, i / 6), a.lerp(b, (i + 1) / 6), 1.7, ("#F2264C", "#FFFFFF")[i % 2], sides=8, tex="plain")

    # way up on the left: cookie sandwich, then ice cream sandwich
    x, y = -13.6, 12.2
    drum(m, x, y, [(6.0, 0), (6.3, 0.6), (6.3, 1.4), (6.0, 1.8)], "#E89A52", n=14, **SKIN("#B8602E"))
    pts = [polar(6.35 if i % 2 else 5.8, 15 * i, x, y) for i in range(24)]
    chunk(m, pts, 1.6, 3.0, STRAW[0], ch=0.2, drop=0.3, **STRAW[1])
    drum(m, x, y, [(6.0, 2.8), (6.3, 3.2), (6.3, 4.0), (5.9, 4.5)], "#EEA45C", n=14, **SKIN("#C06A34"))
    for i, (dx, dy, r) in enumerate(((0.6, 0.4, 1.0), (3.6, 1.2, 0.8), (-2.6, 3.0, 0.9), (-3.6, -1.6, 0.8), (1.6, -3.7, 0.9), (1.6, 4.0, 0.6), (-0.8, -2.2, 0.55))):
        spot(m, x + dx, y + dy, 4.5, r, "#7A3D2C", n=6, turn=25 * i, **SKIN("#4A1C30"))
    step(m, x, y, 4.5, 4.0)
    x, y = -17.2, -0.2
    for z0, z1, w, c in ((0, 2.9, 9.4, CHOC), (2.9, 5.0, 8.7, CREAM), (5.0, 7.2, 8.7, MINT)):
        chunk(m, octo(w, 1.0, x=x, y=y), z0, z1, c[0], ch=0.1, drop=0.2, **c[1])
    dr = octo(9.1, 1.0, x=x, y=y)
    chunk(m, dr, 6.4, 7.5, CREAM[0], ch=0.1, drop=0.2, **CREAM[1])
    chunk(m, octo(9.6, 1.1, x=x, y=y), 7.3, 9.6, CHOC[0], ch=0.25, drop=0.35, **CHOC[1])
    ringpaint(m, x, y, 9.6, 2.9, 3.3, "#FFE9D0", tex="plain")
    heart(x, y, 9.55, 1.7, "#FF86AC")
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        for k in (0, 1):
            spot(m, x + a * (3.6 - k * 1.1), y + b * (3.6 - (1 - k) * 0.9), 9.6, 0.28, "#5E2A3C", n=5)
    step(m, x, y, 9.6, 4.0)

    # way up on the right: a wafer ramp of three blocks and a macaron tower
    x = 13.4
    for y, h in ((14.6, 3.4), (7.0, 7.4)):
        n = max(1, round(h / 2.0))
        for i in range(n):
            z0, z1 = (h - 0.7) * i / n, (h - 0.7) * (i + 1) / n
            chunk(m, rect(8.2, 7.2, x, y), z0, z1 - 0.5, WAF[0], ch=0.05, **WAF[1])
            chunk(m, rect(7.8, 6.9, x, y), z1 - 0.6, z1, STRAW[0] if i % 2 else "#A8634A", ch=0, **SKIN("#C85A5A"))
        waffle(x, y, h, 8.4, 7.4, 0.9)
        step(m, x, y, h, 3.8, 3.5)
    with moved(m, (17.9, 11.6, 0), (0, 0, 90)):  # slanting wafer that makes the pair read as a ramp
        L = [(-7.2, 0), (-7.2, 1.6), (7.0, 9.2), (7.0, 0)]
        m.plate((0, 0, 0), [(-a, z) for a, z in L], 0.9, WAF[0], **WAF[1])
    x, y = 16.6, -3.4
    for z, c in ((0.8, BLUE), (5.8, STRAW)):
        drum(m, x, y, [(5.2, z - 0.8), (5.6, z), (5.6, z + 0.8), (5.0, z + 1.6)], c[0], n=14, **c[1])
        drum(m, x, y, [(4.9, z + 1.4), (5.1, z + 2.5)], CREAM[0], n=14, **CREAM[1])
        drum(m, x, y, [(5.0, z + 2.3), (5.6, z + 3.1), (5.7, z + 4.0), (5.2, z + 5.0)], c[0], n=14, **c[1])
    drum(m, x, y, [(5.2, 10.6), (5.0, 11.0)], STRAW[0], n=14, **STRAW[1])
    decal(m, starpoly(2.6, x, y), 11.06, "#FFFAF2", tex="plain")
    sprinkle(x, y, 11.0, 12, 4.5, 8, 3.0)
    step(m, x, y, 11.0, 3.5)
    # a dropped scoop and a fallen cone in front
    scoop(0.6, 15.4, 1.6, 3.2, MINT, skirt=9)
    m.lathe((1.2, 15.4, 3.2), [(2.9, 0), (0.25, 6.2)], "#E89A42", rot=(16, 26, 0), sides=9, smooth=False, tex="scales", c2="#BE5E28", ts=3)
    m.ball((-4.8, 17.4, 2.0), 1.5, "#F2264C", detail=2, tex="goo", c2="#A20A62", ts=2)
    m.tube([(-4.8, 17.4, 3.3), (-4.4, 17.0, 4.6), (-3.4, 16.8, 5.4)], [0.2, 0.16, 0.2], "#4CB24A", sides=5, smooth=False)


# ---------------------------------------------------------------------- forge: clockwork tower with gears as steps
@landmark
def LandmarkForge(m):
    GLASS, GOLD, BRASS = dict(tex="crystal", c2="#2E2048", ts=1.6), dict(tex="metal", c2="#C85F1C", ts=2), dict(tex="metal", c2="#D0905A", ts=2)
    COP, STEEL, HOT = dict(tex="metal", c2="#94383C", ts=2), dict(tex="metal", c2="#5A5290", ts=2), dict(tex="lava", c2="#FFB43C", ts=3)
    GL, HC = "#6A5290", "#F2362A"

    def cogstep(x, y, z, r, n, mat, turn=0, core=None, h=1.7):
        """Lying gear on a drum with red-hot windows; its brass face is a standing top."""
        c, kw = mat
        drum(m, x, y, [(r * 0.86, 0), (r * 0.86, 0.9), (r * 0.72, 1.6), (r * 0.74, z - h)], GL, n=8, turn=22.5, **GLASS)
        for i in range(8):
            a = 45 * i
            H = z - h - 3.2
            if H > 1:
                m.box((*polar(r * 0.68, a, x, y), 2.2 + H / 2), (0.5, 1.9, H), HC, rot=(0, 0, a), bevel=0, **HOT)
            if i % 2 == 0:
                bar(m, (*polar(r * 0.77, a + 22.5, x, y), 0.9), (*polar(r * 0.8, a + 22.5, x, y), z - h), 0.9, "#FFC22E", **GOLD)
        if z > 9:
            hoop(m, [(ngon(8, q, x, y, 22.5), w) for q, w in ((r * 0.7, z * 0.5), (r * 0.84, z * 0.5), (r * 0.84, z * 0.5 + 0.9), (r * 0.7, z * 0.5 + 0.9))], "#B9B6E0", **STEEL)
        g = gear(r, n, r * 0.15, x, y, turn, fat=0.29)
        loft(m, [(inset(g, 0.25), z - h), (g, z - h + 0.3), (g, z - 0.35), (inset(g, 0.22), z - 0.12)], c, **kw)
        R = r * 0.8
        o, k = ngon(8, R, x, y, 22.5), ngon(8, r * 0.36, x, y, 22.5)
        for i in range(8):
            j = (i + 1) % 8
            chunk(m, inset([o[i], o[j], k[j], k[i]], 0.1), z - 0.3, z, ("#F7D998", "#FFE9B8")[i % 2], ch=0.08, **BRASS)
        chunk(m, inset(k, 0.08), z - 0.3, z, GL, ch=0.1, **GLASS)
        decal(m, gear(r * 0.25, 8, r * 0.06, x, y), z + 0.06, HC, **HOT)
        decal(m, ngon(8, r * 0.09, x, y), z + 0.1, "#FFE27A", tex="glow")
        step(m, x, y, z, round(R * 0.68, 2))

    # black glass floor plate with a moat of metal
    fl = ngon(12, 21.6, turn=15)
    chunk(m, fl, 0, 0.7, "#4C3C68", ch=0.5, tex="stone", c2="#2A2040", ts=4)
    ringpaint(m, 0, 0, 0.7, 15.2, 16.4, HC, n=24, **HOT)

    # tower
    tx, ty = 0, -6.5
    T = lambda r: octo(2 * r, r * 0.55, x=tx, y=ty)
    loft(m, [(T(9.2), 0), (T(9.2), 1.8), (T(8.3), 2.8)], "#584478", **GLASS)
    loft(m, [(T(7.3), 2.6), (T(6.9), 11.4)], GL, **GLASS)
    loft(m, [(T(6.9), 11.4), (T(7.3), 20.2)], "#5E4884", **GLASS)
    for z, r in ((2.6, 7.75), (10.9, 7.45), (19.2, 7.8)):
        loft(m, [(T(r), z), (T(r + 0.15), z + 0.4), (T(r), z + 1.2)], "#FFC22E", **GOLD)
    for s in (-1, 1):
        for t in (-1, 1):
            p = Vector((tx + 5.35 * s, ty + 5.35 * t, 0))
            bar(m, p + Vector((0, 0, 2)), p + Vector((0, 0, 20)), 1.7, "#E08A52", sides=6, **COP)
    # clock faces, one on each side
    for az in (90, 0, 180, 270):
        with moved(m, (tx, ty, 15.3), (90, 0, az + 90)):
            drum(m, 0, 0, [(4.3, 6.4), (4.3, 7.55), (4.0, 7.9)], "#FFC22E", n=12, turn=15, **GOLD)
            drum(m, 0, 0, [(3.7, 7.0), (3.7, 8.0)], "#FFF0C8", n=12, turn=15, tex="skin", c2="#F0C080", ts=4)
            for i in range(12):
                if i % 3 == 0 or az == 90:
                    patch(m, [(*q, 8.06) for q in turned(rect(0.9 if i % 3 == 0 else 0.55, 0.36 if i % 3 == 0 else 0.22), 30 * i, *polar(3.0, 30 * i))], INK)
            patch(m, [(*q, 8.14) for q in turned([(-0.5, -0.24), (1.7, -0.34), (2.4, 0), (1.7, 0.34), (-0.5, 0.24)], 145)], "#5A4478")
            patch(m, [(*q, 8.2) for q in turned([(-0.6, -0.2), (2.2, -0.26), (3.1, 0), (2.2, 0.26), (-0.6, 0.2)], 60)], HC)
            m.cyl((0, 0, 8.2), 0.5, 0.5, "#FFC22E", sides=8, bevel=0.1, **GOLD)
    # upright gears turning against the front wall and lava pouring between them
    for x, z, r, n, c, kw, d in ((-2.4, 7.0, 3.9, 10, "#FFC22E", GOLD, 0.5), (3.6, 5.4, 2.9, 8, "#E08A52", COP, 0.9)):
        with moved(m, (x, ty + 7.0, z), (90, 0, 180)):
            loft(m, [(gear(r, n, r * 0.18, turn=9), 0), (gear(r, n, r * 0.18, turn=9), d + 0.9)], c, **kw)
            drum(m, 0, 0, [(r * 0.55, 0), (r * 0.5, d + 1.2)], GL, n=8, **GLASS)
            drum(m, 0, 0, [(r * 0.2, 0), (r * 0.2, d + 1.6)], HC, n=6, **HOT)
    # top gear and four chimneys
    z = 21.8
    g = gear(8.9, 14, 1.2, tx, ty, 0, fat=0.29)
    loft(m, [(inset(g, 0.3), z - 1.9), (g, z - 1.6), (g, z - 0.4), (inset(g, 0.22), z - 0.12)], "#FFC22E", **GOLD)
    o, k = ngon(8, 7.0, tx, ty, 22.5), ngon(8, 3.4, tx, ty, 22.5)
    for i in range(8):
        j = (i + 1) % 8
        chunk(m, inset([o[i], o[j], k[j], k[i]], 0.1), z - 0.3, z, ("#F7D998", "#FFE9B8")[i % 2], ch=0.08, **BRASS)
    chunk(m, inset(k, 0.08), z - 0.3, z, GL, ch=0.1, **GLASS)
    ham = [(-0.13, -1.0), (0.13, -1.0), (0.13, 0.3), (0.62, 0.3), (0.62, 0.85), (-0.5, 0.85), (-0.8, 0.62), (-0.62, 0.3), (-0.13, 0.3)]
    decal(m, [(tx - a * 2.6, ty - b * 2.6 + 0.1) for a, b in ham], z + 0.07, "#FFC22E", **GOLD)
    step(m, tx, ty, z, 4.6)
    for i in range(4):
        x, y = polar(8.2, 45 + 90 * i, tx, ty)
        drum(m, x, y, [(0.9, 17.4), (1.25, 19.8), (0.95, 20.6), (0.95, 23.2), (1.35, 23.6), (1.35, 24.2)], "#7A66A8", n=8, **GLASS)
        drum(m, x, y, [(1.4, 21.6), (1.4, 22.3)], "#FFC22E", n=8, **GOLD)
        tongue(m, (x, y, 24.0), 2.0, 0.85, "#FFB43C", tip=(0.3, 0.2), full=True)

    # the climb: gears round the tower, each higher than the last
    # first step: a giant anvil
    x, y = 12.4, 12.4
    chunk(m, octo(12.6, 1.6, 9.4, x, y), 0, 1.5, "#8C88C0", ch=0.4, drop=0.4, **STEEL)
    loft(m, [(octo(9.6, 1.6, 7.4, x, y), 1.3), (octo(8.2, 1.4, 6.4, x, y), 2.4), (octo(11.6, 1.2, 8.4, x, y), 3.6)], "#7A76B2", **STEEL)
    body = [(x - 6.4, y - 4.4), (x + 5.0, y - 4.4), (x + 5.0, y + 4.4), (x - 6.4, y + 4.4)]
    chunk(m, body, 3.4, 4.8, "#B9B6E0", ch=0.2, drop=0.3, **STEEL)
    sweep(m, [[(x + 4.8, y + a * 3.6, z) for a, z in ((-1, 4.6), (1, 4.6), (0.7, 2.6), (-0.7, 2.6))], [(x + 7.4, y + a * 2.2, z) for a, z in ((-1, 4.6), (1, 4.6), (0.7, 3.2), (-0.7, 3.2))], [(x + 9.0, y + a * 0.4, z) for a, z in ((-1, 4.7), (1, 4.7), (0.7, 4.2), (-0.7, 4.2))]], "#B9B6E0", **STEEL)
    chunk(m, frame(x - 5.6, x + 4.2, y - 3.7, y + 3.7), 4.6, 4.9, "#F7D998", ch=0.08, **BRASS)
    chunk(m, rect(5.6, 2.0, x - 0.7, y), 4.7, 4.95, HC, ch=0.1, **HOT)
    step(m, x - 0.7, y, 4.9, 4.7, 3.5)
    cogstep(-2.0, 13.6, 9.0, 6.6, 10, ("#E08A52", COP), 8)
    cogstep(-14.4, 5.0, 13.2, 6.8, 11, ("#FFC22E", GOLD), 4)
    cogstep(-14.4, -10.4, 17.4, 6.6, 10, ("#B9B6E0", STEEL), 0)
    # furnace with a mouth full of metal, its brass roof is the way up on the right
    x, y = 15.2, -5.6
    chunk(m, octo(12.6, 2.0, x=x, y=y), 0, 1.6, "#4E3E6E", ch=0.3, drop=0.3, **GLASS)
    loft(m, [(octo(11.4, 1.8, x=x, y=y), 1.4), (octo(10.2, 1.6, x=x, y=y), 11.8)], "#C4604A", tex="brick", c2="#6A2A40", ts=2.6)
    for z, w in ((5.6, 11.4), (11.2, 11.2)):
        chunk(m, octo(w, 1.8, x=x, y=y), z, z + 0.9, "#FFC22E", ch=0.1, **GOLD)
    chunk(m, octo(11.6, 1.8, x=x, y=y), 12.0, 12.8, "#E08A52", ch=0.15, drop=0.2, **COP)
    chunk(m, octo(10.6, 1.6, x=x, y=y), 12.6, 13.2, "#F7D998", ch=0.1, **BRASS)
    for i in (-1, 0, 1):
        ribbon(m, [(x + 2.9 * i, y - 4.2), (x + 2.9 * i, y + 4.2)], [0.7, 0.7], 13.27, HC, **HOT)
    step(m, x, y, 13.2, 4.3)
    for az, out in ((90, 5.45), (0, 5.45)):  # arched mouth on the front and the outer side
        with moved(m, (x, y, 1.6), (90, 0, az + 90)):
            arch = [(-3.0, 0), (3.0, 0), (3.0, 4.6), (2.0, 6.6), (0, 7.4), (-2.0, 6.6), (-3.0, 4.6)]
            loft(m, [(arch, out - 1.2), (arch, out + 0.7)], "#FFC22E", **GOLD)
            patch(m, [(a * 0.72, 0.1 + b * 0.84, out + 0.78) for a, b in arch], "#FF5A2E", tex="lava", c2="#FFE27A", ts=2.2)
            for i in (-1, 1):
                bar(m, (i * 0.9, 0.2, out + 1.0), (i * 0.9, 5.6, out + 1.0), 0.4, "#5A5290", **STEEL)
    pour = pool(3, 9, 3.0, 0.14, x, y + 9.0, 1.1, 0.9)
    decal(m, pour, 0.78, HC, **HOT)
    # anvil with a glowing bar behind, chain from tower to the side gear
    for i in range(6):
        t = i / 5
        p = Vector((7.6, -2.4, 18.6)).lerp(Vector((7.4, 5.6, 3.6)), t) - Vector((0, 0, 3.4 * math.sin(math.pi * t)))
        q = Vector((-0.2, 8.0, -15.0)) - Vector((0, 0, 3.4 * math.pi * math.cos(math.pi * t)))
        e = q.to_track_quat("X", "Z" if i % 2 else "Y").to_euler()
        with moved(m, p, tuple(math.degrees(v) for v in e), (1.5, 1, 1)):
            m.torus((0, 0, 0), 0.85, 0.27, "#B9B6E0", sides=7, ring=3, smooth=False, **STEEL)
    for i, (x, y, h, r) in enumerate(((-13.6, 15.2, 5.2, 1.6), (-16.0, 13.4, 3.4, 1.3), (-11.4, 17.2, 2.8, 1.1), (3.6, 18.2, 2.4, 1.0), (19.2, 3.8, 4.4, 1.4), (16.2, -15.4, 6.2, 1.8), (13.0, -17.0, 3.8, 1.3), (-5.2, -19.0, 4.2, 1.4), (6.6, -18.6, 5.4, 1.6))):
        m.lathe((x, y, 0.3), [(r * 0.8, 0), (r, h * 0.55), (0, h)], "#8468B8", rot=(6 * (i % 3 - 1), 5 * (i % 2) - 2, 20 * i), sides=6, smooth=False, tex="crystal", c2="#3A2660")


# ---------------------------------------------------------------------- sunken: temple with a fallen column as bridge
@landmark
def LandmarkSunken(m):
    MARB, DARK, GOLD = dict(tex="stone", c2="#BFA9CC", ts=3), dict(tex="stone", c2="#9A86BC", ts=3), dict(tex="metal", c2="#D9761E", ts=2)
    TERRA, AQUA, DEEP = dict(tex="skin", c2="#B4304A", ts=4), dict(tex="scales", c2="#1A7FB0", ts=2.4), dict(tex="stone", c2="#1C2C74", ts=3)
    WH, WD, GO, TE, AQ, BL = "#FBF3E4", "#E2D6DA", "#FFCC3E", "#F07048", "#35CFC2", "#3F68C0"

    def column(x, y, z0, z1, r, n=10):
        chunk(m, rect(r * 2.7, r * 2.7, x, y), z0, z0 + 0.8, GO, ch=0.1, **GOLD)
        fl = [polar(r if i % 2 else r * 0.86, 180 * i / n, x, y) for i in range(2 * n)]
        loft(m, [(fl, z0 + 0.7), ([(x + (a - x) * 0.88, y + (b - y) * 0.88) for a, b in fl], z1 - 1.0)], WH, **MARB)
        loft(m, [(rect(r * 2.1, r * 2.1, x, y), z1 - 1.3), (rect(r * 2.8, r * 2.8, x, y), z1 - 0.5), (rect(r * 2.8, r * 2.8, x, y), z1)], GO, **GOLD)

    def kelp(x, y, z, h, w, yaw, c="#4CC46A", c2="#127A70"):
        d = Vector((math.cos(rad(yaw)), math.sin(rad(yaw)), 0))
        s = Vector((-d.y, d.x, 0))
        rows = []
        for i in range(8):
            t = i / 7
            c0 = Vector((x, y, z + h * t)) + d * math.sin(t * 7 + x) * w * 0.7 * min(1, 2 * t)
            k = w * (0.75, 1.0, 0.7, 1.05, 0.7, 0.9, 0.5, 0.04)[i]
            rows.append([tuple(c0 + d * k), tuple(c0 + s * 0.22), tuple(c0 - d * k), tuple(c0 - s * 0.22)])
        sweep(m, rows, c, tex="leaf", c2=c2, ts=3)

    def mosaic(x0, x1, y0, y1, z, w, n, cols):
        """Row of coloured tiles round a rectangle."""
        for (ax, ay), (bx, by) in zip(((x0, y0), (x1, y0), (x1, y1), (x0, y1)), ((x1, y0), (x1, y1), (x0, y1), (x0, y0))):
            L = math.hypot(bx - ax, by - ay)
            k = max(2, round(L / n))
            for i in range(k):
                p, q = Vector((ax, ay)).lerp(Vector((bx, by)), (i + 0.12) / k), Vector((ax, ay)).lerp(Vector((bx, by)), (i + 0.88) / k)
                ribbon(m, [p, q], [w, w], z, cols[i % len(cols)], tex="skin", ts=4)

    # seabed plate
    bed = pool(4, 16, 20.6, 0.05)
    loft(m, [(bed, 0), (inset(bed, 0.9), 0.55)], "#4A7CC4", tex="stone", c2="#2C4A98", ts=4)

    # podium: two broad marble steps and the platform in front of the columns
    chunk(m, frame(-21.6, 4.4, -21.4, 3.4), 0, 2.4, WD, ch=0.2, drop=0.3, **DARK)
    chunk(m, frame(-20.6, 3.4, -20.6, 2.0), 2.2, 4.8, WH, ch=0.2, drop=0.3, **MARB)
    m.box((-8.6, 3.35, 1.9), (9, 0.5, 0.9), TE, bevel=0, **TERRA)
    mosaic(-19.8, 2.6, -5.0, 1.2, 4.87, 0.9, 2.2, (TE, AQ))
    decal(m, starpoly(2.2, -8.6, -1.9, n=8, k=0.55, turn=0), 4.86, GO, **GOLD)
    step(m, -8.6, -1.8, 4.8, 11.4, 3.5)
    # inner hall, columns and roof
    cx, cy = -8.6, -13.2
    chunk(m, frame(-17.6, 0.4, -19.2, -8.6), 4.6, 15.2, BL, ch=0, tex="brick", c2="#24388C", ts=3)
    front(m, [(-2, 0), (2, 0), (2, 5), (1.3, 6.6), (0, 7.3), (-1.3, 6.6), (-2, 5)], -8.5, TE, x=cx, z=4.8, **TERRA)
    front(m, [(-1.4, 0), (1.4, 0), (1.4, 4.8), (0.8, 6.0), (0, 6.5), (-0.8, 6.0), (-1.4, 4.8)], -8.42, "#7DF6FF", x=cx, z=4.8, tex="glow")
    for i in range(5):
        column(-19 + 5.2 * i, -7.4, 4.8, 15.2, 1.15, n=7)
    for x in (-19, 1.8):
        for y in (-13.2, -19):
            column(x, y, 4.8, 15.2, 1.15, n=7)
    chunk(m, frame(-21.0, 3.8, -21.2, -5.4), 15.0, 16.3, WH, ch=0, **MARB)
    chunk(m, frame(-20.6, 3.4, -20.8, -5.8), 16.2, 16.9, TE, ch=0, **TERRA)
    chunk(m, frame(-21.4, 4.2, -21.6, -5.0), 16.8, 17.8, WH, ch=0.2, drop=0.3, **MARB)
    for i in range(9):
        m.box((-19.6 + 2.75 * i, -5.75, 16.55), (1.3, 0.3, 0.8), AQ if i % 2 else GO, bevel=0, tex="skin", c2="#1A7FB0" if i % 2 else "#D9761E", ts=3)
    mosaic(-5.6, 3.2, -20.4, -6.2, 17.87, 0.9, 2.1, (TE, AQ))
    drum(m, -1.2, -13.3, [(3.3, 17.6), (3.25, 17.84)], GO, n=16, **GOLD)
    decal(m, ngon(16, 2.8, -1.2, -13.3), 17.9, BL, tex="skin", c2="#24388C", ts=4)
    decal(m, starpoly(2.6, -1.2, -13.3, n=8, k=0.42), 17.94, GO, tex="metal", c2="#D9761E")
    step(m, -1.2, -13.3, 17.8, 4.4, 6.6)
    # big dome
    dx, dy = -13.6, -13.3
    drum(m, dx, dy, [(6.9, 17.6), (6.9, 18.8), (6.5, 19.2)], GO, n=12, **GOLD)
    m.lathe((dx, dy, 0), [(6.3, 19.0), (6.0, 20.8), (4.8, 22.6), (2.8, 23.8), (0.9, 24.2)], AQ, sides=12, smooth=False, **AQUA)
    m.lathe((dx, dy, 0), [(1.3, 23.9), (1.5, 24.5), (0, 26.0)], GO, sides=6, smooth=False, **GOLD)
    for i in range(6):
        a = 60 * i
        m.tube([(*polar(r, a, dx, dy), z) for r, z in ((6.35, 19.0), (6.1, 20.8), (4.9, 22.7), (2.9, 23.9), (1.0, 24.3))], [0.4, 0.4, 0.36, 0.32, 0.25], GO, sides=4, curve=False, smooth=False, **GOLD)

    # the fallen column: fluted drums lying on rubble, its worn top is the bridge
    bx, top = 12.6, 11.2
    R, axis = 5.0, 7.7
    q = [(-3.75, top), (3.75, top)] + [(R * math.cos(rad(a)), axis + R * math.sin(rad(a))) for a in (22, 0, -30, -60, -90, -120, -150, -180, 158)]
    ends = [-13.6, -7.4, -7.1, -0.7, -0.4, 5.6]
    for i in range(0, 6, 2):
        y0, y1 = ends[i], ends[i + 1]
        k = lambda s, y: [(bx + a * s, y, axis + (z - axis) * (1 if z == top else s)) for a, z in q][::-1]
        sweep(m, [k(0.97, y0), k(1.0, y0 + 0.3), k(1.0, y1 - 0.3), k(0.97, y1)], (WH, "#F4E8E0", WH)[i // 2], **MARB)
        for a in (2.6, -2.6):  # flutes
            ribbon(m, [(bx + a, y0 + 0.6), (bx + a, y1 - 0.6)], [0.5, 0.5], top + 0.06, "#CDB9D4", tex="plain")
        decal(m, turned([(-1.0, -1.7), (1.0, -1.7), (1.0, 1.7), (-1.0, 1.7)], 45, bx, (y0 + y1) / 2, 0.9), top + 0.06, (TE, AQ, TE)[i // 2], tex="skin", c2=("#B4304A", "#1A7FB0", "#B4304A")[i // 2], ts=4)
    step(m, bx, -4.0, top, 3.6, 9.2)
    k = lambda s, y: [(bx + a * s, y, axis + (z - axis) * (1 if z == top else s)) for a, z in q][::-1]
    sweep(m, [k(1.1, -16.4), k(1.18, -15.8), k(1.12, -13.8), k(1.0, -13.4)], GO, **GOLD)  # capital
    m.box((bx, -17.2, 7.2), (12.4, 1.9, 9.4), WD, rot=(4, 0, 0), bevel=0.3, **DARK)
    for i, (x, y, r, h) in enumerate(((13.4, -11, 6.0, 4.6), (12.0, -4.6, 5.6, 3.6), (13.2, 2.6, 6.2, 4.8))):
        rock(m, 20 + i, x, y, r, h, "#5A8CD0", n=8, top=0.6, sx=1.05, **DEEP)
    # its standing stump: first step, with a mosaic face
    sx, sy = 12.8, 14.6
    drum(m, sx, sy, [(7.0, 0), (7.0, 1.2), (6.5, 1.5)], GO, n=12, turn=15, **GOLD)
    fl = [polar(6.0 if i % 2 else 5.5, 11.25 * i, sx, sy) for i in range(32)]
    loft(m, [(fl, 1.3), (fl, 5.0), (inset(fl, 0.25), 5.4)], WH, **MARB)
    ringpaint(m, sx, sy, 5.4, 3.6, 4.5, TE, n=16, tex="skin", c2="#B4304A", ts=4)
    decal(m, starpoly(2.9, sx, sy, n=8, k=0.5), 5.46, AQ, tex="skin", c2="#1A7FB0", ts=4)
    step(m, sx, sy, 5.4, 3.8)

    # giant clam shell with a flat pearl-inlaid lid stone: second way in
    ax, ay = -10.4, 13.0
    chunk(m, octo(12.4, 3.0, 10.6, ax, ay), 0, 1.6, WD, ch=0.2, drop=0.3, **DARK)
    chunk(m, octo(10.6, 2.4, 9.2, ax, ay), 1.4, 3.4, WH, ch=0.2, drop=0.3, **MARB)
    mosaic(ax - 4.3, ax + 4.3, ay - 3.6, ay + 3.6, 3.46, 0.7, 2.0, (AQ, TE))
    drum(m, ax, ay, [(2.5, 3.2), (2.5, 3.46)], GO, n=12, **GOLD)
    decal(m, ngon(12, 2.0, ax, ay), 3.52, "#FFE3F4", tex="skin", c2="#C79BFF", ts=4)
    step(m, ax, ay, 3.4, 3.9, 3.5)
    for s in (-1, 1):
        x, y = ax + s * 6.6, ay + 4.2
        drum(m, x, y, [(1.0, 0), (1.3, 1.2), (0.8, 2.0), (1.5, 3.4)], GO, n=8, **GOLD)
        m.ball((x, y, 4.5), 1.5, "#FFE9F6", detail=2, tex="skin", c2="#C79BFF", ts=3)

    # trident, fallen blocks and seaweed
    with moved(m, (18.6, -1.6, 0), (0, 6, 90)):
        bar(m, (0, 0, 0), (0, 0, 19), 1.0, TE, sides=6, **TERRA)
        for x in (-2.8, 0, 2.8):
            bar(m, (x, 0, 18.4), (x, 0, 22.5 + (1.3 if x == 0 else 0)), 0.9, GO, **GOLD)
            m.lathe((x, 0, 22.2 + (1.3 if x == 0 else 0)), [(1.05, 0), (0, 2.5)], GO, sides=4, smooth=False, **GOLD)
        m.box((0, 0, 18.4), (6.6, 1.0, 1.1), GO, bevel=0.2, **GOLD)
    for x, y, z, w, r in ((3.6, 8.2, 1.0, 2.6, 24), (4.8, 11.6, 0.7, 1.8, 50), (-19, 8.4, 0.9, 2.2, 15), (1.2, 17.2, 0.8, 2.0, 70)):
        m.box((x, y, z), (w * 1.4, w, w * 0.8), WH, rot=(8, 6, r), bevel=0.2, **MARB)
    for x, y, h, w, yaw, v in ((6.6, 5.4, 7.5, 1.1, 20, 0), (7.4, 7.2, 5, 0.9, 70, 1), (-20.4, 5.6, 6.5, 1.0, 100, 0), (-18.4, 6.4, 4.4, 0.8, 30, 1), (19.4, 9.0, 6.8, 1.0, 60, 0), (6.2, -19.0, 9.5, 1.2, 10, 0), (4.6, 16.8, 5.2, 0.9, 40, 1), (-1.6, 9.0, 4.2, 0.8, 0, 0)):
        kelp(x, y, 0.2, h, w, yaw, *(("#A56BF0", "#5A2CB0") if v else ("#4CC46A", "#127A70")))


# ---------------------------------------------------------------------- jungle: giant carnivorous plant
@landmark
def LandmarkJungle(m):
    SK = lambda c2, ts=4: dict(tex="skin", c2=c2, ts=ts)
    VIO, VI, TEAL, TE = "#A06CF0", SK("#5A2EB4", 3), "#2ACDAC", SK("#0F7290", 3)
    PINK, PK, LIME, LI, SUN = "#FF6CB0", SK("#B0209A"), "#DDF29A", SK("#8FCB6A"), "#FFE14A"

    def leafpad(x, y, z, az, L, W, root, c=TEAL, kw=TE, half=3.7):
        """Huge leaf held flat on a twisted stalk; az = where its tip points."""
        o = [(-0.86, 0.30), (-0.5, 0.52), (0.0, 0.6), (0.45, 0.48), (0.8, 0.22), (1.18, 0), (0.8, -0.22), (0.45, -0.48), (0.0, -0.6), (-0.5, -0.52), (-0.86, -0.30), (-1.0, 0)]
        P = ccw(turned([(a * L / 2, b * W) for a, b in o], az, x, y))
        loft(m, [(inset(P, 2.0), z - 1.7), (inset(P, 0.25), z - 0.75), (P, z - 0.3), (inset(P, 0.35), z)], c, **kw)
        Q = ccw(turned([(a * L / 2 * 0.86, b * W * 0.84) for a, b in o], az, x, y))
        decal(m, Q, z + 0.06, LIME, **LI)
        at = lambda a, b: turned([(a * L / 2, b * W)], az, x, y)[0]
        ribbon(m, [at(-0.8, 0), at(0.2, 0), at(0.98, 0)], [0.8, 0.6, 0.15], z + 0.1, c, **kw)
        for a in (-0.5, -0.12, 0.26):
            for s in (-1, 1):
                ribbon(m, [at(a, 0), at(a + 0.26, 0.4 * s)], [0.5, 0.14], z + 0.1, c, **kw)
        twist(m, [(x, y, 0, 5.2), (x, y, 1.2, 3.9), (x, y, z * 0.55, 2.9), (x, y, z - 1.0, 3.9)], 4, VIO, lobe=0.2, spin=26, **VI)
        if root:  # stem that joins the leaf to the trunk
            a, b = Vector((x, y, z - 1.6)), Vector(root)
            c0 = a.lerp(b, 0.5) + Vector((0, 0, -1.6))
            m.tube([a, c0, b], [1.5, 1.2, 1.7], VIO, sides=6, smooth=False, **VI)
        step(m, x, y, z, half)

    def pod(x, y, z, r, c="#C8FF5A"):
        m.lathe((x, y, z), [(0, -1.25 * r), (0.72 * r, -0.9 * r), (r, 0), (0.6 * r, 0.9 * r), (0, 1.25 * r)], c, sides=7, tex="glow")

    def petal(p, az, L, w, lift, c, kw, droop=0.0):
        d = Vector((math.cos(rad(az)), math.sin(rad(az)), 0))
        s = Vector((-d.y, d.x, 0))
        rows = []
        for t, k in ((0, 0.45), (0.35, 1.0), (0.7, 0.75), (1.0, 0.03)):
            q = Vector(p) + d * L * t + Vector((0, 0, lift * math.sin(t * math.pi * 0.62) - droop * t * t))
            up = Vector((0, 0, 1))
            rows.append([tuple(q - s * w * k / 2 + up * 0.35 * k), tuple(q - up * 0.4 * k), tuple(q + s * w * k / 2 + up * 0.35 * k), tuple(q + up * 0.1 * k)])
        sweep(m, rows, c, **kw)

    # root bed
    bed = pool(9, 14, 20.5, 0.08)
    loft(m, [(bed, 0), (inset(bed, 1.2), 0.7)], "#5B3C9A", tex="stone", c2="#33206A", ts=4)
    tx, ty = 0, -8.0
    twist(m, [(tx, ty, 0, 11.0), (tx, ty, 2.0, 8.0), (tx - 1.0, ty, 6, 5.8), (tx + 0.4, ty + 0.4, 10.5, 5.6), (tx, ty, 14.2, 7.4)], 6, "#36BFA8", lobe=0.15, spin=20, **TE)
    for a, L, b in ((60, 9, 18), (118, 9, -16), (170, 10, 14), (10, 10, -14), (232, 7, 14), (-56, 7, -10)):
        p, q, r = polar(6.6, a, tx, ty), polar(7 + L * 0.5, a + b, tx, ty), polar(7 + L, a + b * 0.3, tx, ty)
        m.tube([(*p, 3.0), (*q, 1.6), (*r, 0.3)], [2.1, 1.5, 0.4], VIO, sides=6, smooth=False, **VI)
    for i in range(9):  # glowing warts on the trunk
        a, z = 40 * i + 12, 4 + (i * 5 % 9)
        pod(*polar(5.7 if z > 5 else 7.0, a, tx, ty), z, 0.75, "#C8FF5A" if i % 2 else SUN)

    # lower jaw: a bowl of teeth with the tongue as the top step
    z = 18.0
    m.lathe((tx, ty, 0), [(5.6, 13.2), (8.6, 14.6), (10.2, 16.6), (10.4, 18.0)], "#3ED0A0", sides=16, smooth=False, tex="spots", c2="#1390A0", ts=2.4)
    hoop(m, [(ngon(16, r, tx, ty), h) for r, h in ((10.0, 17.4), (10.9, 17.6), (11.1, 18.4), (10.6, 19.0), (9.4, 18.9), (8.6, 17.6))], PINK, **PK)
    m.lathe((tx, ty, 0), [(9.0, 17.0), (8.9, 17.7)], "#C2307E", sides=16, tex="skin", c2="#7A1470", ts=4)
    tong = [(tx + a * 1.2, ty + b * 1.12) for a, b in ((-4.6, -6.0), (4.6, -6.0), (5.9, -3.6), (6.1, 2.0), (5.0, 5.6), (2.2, 7.4), (0, 6.7), (-2.2, 7.4), (-5.0, 5.6), (-6.1, 2.0), (-5.9, -3.6))]
    chunk(m, tong, 17.0, z, "#FF8CC0", ch=0.4, drop=0.4, **SK("#FF5A9A"))
    ribbon(m, [(tx, ty - 5), (tx, ty + 1), (tx, ty + 5.4)], [0.5, 0.8, 0.2], z + 0.06, "#D83C8C", tex="plain")
    for a, b, r in ((-2.8, 2.4, 0.7), (2.9, 3.4, 0.6), (-3.2, -1.6, 0.55), (3.3, -1.0, 0.75), (2.4, -4.2, 0.5), (-2.4, -4.3, 0.6)):
        spot(m, tx + a, ty + b, z, r, "#FFC2DE", n=7, tex="plain")
    step(m, tx, ty + 0.2, z, 5.2, 5.2)
    for i in range(11):  # teeth curl outwards, none lean over the tongue
        a = -20 + 22 * i
        p, q = polar(10.2, a, tx, ty), polar(12.0, a, tx, ty)
        m.tube([(*p, 18.4), (*q, 19.8), (*polar(12.3, a, tx, ty), 21.8)], [1.05, 0.75, 0.05], "#FFF6DC", sides=5, curve=False, smooth=False, tex="bone", c2="#E8C89A", ts=2)

    # upper jaw thrown wide open behind the tongue
    M = Matrix.Translation((tx, ty - 8.6, 17.8)) @ Euler((rad(-12), 0, 0)).to_matrix().to_4x4()
    def dish(k, back, n=14):
        out = []
        for i in range(n + 1):
            t = math.pi * i / n
            out.append((10.4 * k * math.cos(t), back, 6.6 * k * math.sin(t) ** 0.8))
        return out
    P = lambda pts: [tuple(M @ Vector(p)) for p in pts]
    sweep(m, [P(dish(0.92, 0.2)), P(dish(1.0, -0.2)), P(dish(1.0, -1.2)), P(dish(0.86, -2.6)), P(dish(0.5, -3.8))], "#3ED0A0", tex="spots", c2="#1390A0", ts=2.4)
    sweep(m, [P(dish(0.98, 0.45)), P(dish(1.05, 0.2)), P(dish(1.05, -0.5)), P(dish(0.98, -0.6))], PINK, **PK)
    sweep(m, [P(dish(0.86, 0.62)), P(dish(0.9, 0.3))], "#D8408E", tex="skin", c2="#8A1C7C", ts=4)
    for i in range(7):
        t = math.pi * (i + 0.5) / 7
        a, b = M @ Vector((6.9 * math.cos(t), 0.7, 5.0 * math.sin(t) ** 0.8 + 0.3)), M @ Vector((3.2 * math.cos(t), 0.72, 2.0 * math.sin(t) + 0.3))
        u = Vector((-(b - a).z, 0, (b - a).x)).normalized() * 0.32
        patch(m, [a + u, b, a - u], "#FF9CCB", up=(0, 1, 0))
    for i in range(9):
        t = math.pi * (i + 0.6) / 9.2
        a, b = M @ Vector((10.3 * math.cos(t), 0, 7.5 * math.sin(t) ** 0.8)), M @ Vector((12.2 * math.cos(t), 1.0, 9.0 * math.sin(t) ** 0.8))
        if b.z > 25.9:
            b.z = 25.9
        m.tube([a, b], [1.0, 0.05], "#FFF6DC", sides=5, curve=False, smooth=False, tex="bone", c2="#E8C89A", ts=2)

    # leaf ledges on the left, pitchers on the right
    leafpad(-12.6, 13.2, 4.8, 128, 13.6, 9.4, None, VIO, VI)
    leafpad(-15.2, 0.6, 11.2, 164, 13.2, 9.8, (-4.0, -7.0, 10.0))
    def pitcher(x, y, z, r, c, c2, brew, half):
        m.lathe((x, y, 0), [(r * 0.8, 0), (r * 0.72, z * 0.12), (r * 0.98, z * 0.4), (r * 0.86, z * 0.75), (r * 1.0, z - 0.8)], c, sides=12, smooth=True, tex="spots", c2=c2, ts=3)
        hoop(m, [(ngon(12, q, x, y), h) for q, h in ((r * 0.95, z - 1.3), (r * 1.2, z - 1.0), (r * 1.24, z - 0.2), (r * 1.1, z + 0.12), (r * 0.94, z), (r * 0.9, z - 0.8))], SUN, **SK("#FF8A2E"))
        chunk(m, ngon(12, r * 0.97, x, y), z - 0.8, z, brew[0], ch=0.05, tex="goo", c2=brew[1], ts=3)
        for a, b, q in ((-0.45, 0.45, 0.12), (0.5, 0.3, 0.09), (0.2, -0.55, 0.13), (-0.4, -0.35, 0.08)):
            ringpaint(m, x + a * r, y + b * r, z, r * q * 0.6, r * q, "#FFFFFF", n=7, tex="glow")
        step(m, x, y, z, half)
    pitcher(13.2, 11.8, 6.6, 5.6, PINK, "#8A2CC0", ("#A6F25A", "#3CC86A"), 3.6)
    pitcher(15.6, -1.2, 12.4, 5.3, "#B07CFF", "#5A2EB4", ("#5CE6F0", "#2A9AE0"), 3.5)
    m.tube([(10.6, -4.2, 6.6), (7.0, -5.6, 6.0), (3.6, -7.0, 8.0)], [1.3, 1.1, 1.6], VIO, sides=6, smooth=False, **VI)
    for x, y, az, h, r, c in ((13.2, 11.8, 60, 6.4, 5.8, PINK), (15.6, -1.2, -50, 12.2, 5.4, "#B07CFF")):  # their lids
        d, t = Vector((math.cos(rad(az)), math.sin(rad(az)), 0)), Vector((-math.sin(rad(az)), math.cos(rad(az)), 0))
        rows = []
        for u, up, w in ((0.9, -1.4, 1.6), (1.2, 0.8, 2.6), (1.34, 2.8, 4.2), (1.3, 4.8, 3.4), (1.12, 6.2, 0.1)):
            c0 = Vector((x, y, h + up)) + d * r * u
            rows.append([tuple(c0 - t * w - d * 0.5), tuple(c0 + d * 0.5), tuple(c0 + t * w - d * 0.5), tuple(c0 - d * 0.15)])
        sweep(m, rows, c, tex="spots", c2="#8A2CC0", ts=3)
    # curled vines, buds and undergrowth
    for x, y, s, hh in ((-17.6, -10.4, 1, 15.0), (15.8, -14.4, -1, 17.5)):
        pts = [(x, y, 0), (x - 0.6 * s, y, hh * 0.45), (x, y, hh * 0.8)] + [(x + s * (3.0 - (3.0 - 0.45 * i) * math.cos(rad(55 * i))), y, hh * 0.8 + (3.0 - 0.45 * i) * math.sin(rad(55 * i))) for i in range(1, 6)]
        m.tube(pts, [1.6, 1.25, 1.15, 1.05, 0.95, 0.85, 0.7, 0.45], VIO, sides=6, smooth=False, **VI)
        pod(x + s * 2.6, y, hh * 0.8 - 0.6, 1.15, "#C8FF5A" if s > 0 else "#FF9A3C")
    for x, y, az, L, c, kw in ((-4.6, 14.6, 80, 5.2, TEAL, TE), (-3.6, 15.0, 30, 4.6, VIO, VI), (4.6, 17.0, 110, 4.8, TEAL, TE), (5.4, 15.6, 50, 4.0, PINK, PK), (17.0, 4.8, 20, 4.4, TEAL, TE), (16.6, 5.4, 80, 4.2, VIO, VI), (-17.4, 7.0, 140, 3.4, PINK, PK), (-14.5, -13.0, 200, 5.0, TEAL, TE), (-11.6, -15.6, 250, 4.6, VIO, VI), (8.4, -18.0, 290, 4.6, TEAL, TE), (11.0, -16.6, 330, 4.6, PINK, PK), (0.6, 4.6, 70, 5.0, TEAL, TE), (-2.6, 4.4, 115, 5.0, VIO, VI)):
        petal((x, y, 0.4), az, L, 2.6, 3.2, c, kw, droop=1.0)
    for x, y, r, c in ((-2.6, 15.8, 1.2, "#FF9A3C"), (-1.0, 14.6, 0.9, "#C8FF5A"), (3.6, 15.0, 1.1, "#FF7ABA"), (18.0, 4.0, 0.9, "#C8FF5A"), (-13.4, -14.6, 1.3, "#FF9A3C"), (9.6, -16.2, 1.2, "#C8FF5A")):
        pod(x, y, 0.5 + r, r, c)


# ---------------------------------------------------------------------- station: rocket on its launch pad
@landmark
def LandmarkStation(m):
    HULL, ORG, GREY = dict(tex="metal", c2="#A9B4D2", ts=2), dict(tex="skin", c2="#D2401E", ts=4), dict(tex="metal", c2="#6C78A4", ts=2)
    DARK, SKY = dict(tex="metal", c2="#1C2040", ts=2), dict(tex="crystal", c2="#1F74E8", ts=2)
    WH, OR, GR, DK, YE = "#EEF1F8", "#FF7A22", "#A4AFCC", "#3A4270", "#FFC62E"

    def hazard(x0, x1, y0, y1, z, n):
        """Painted yellow and navy stripes on a deck."""
        decal(m, frame(x0, x1, y0, y1), z + 0.05, YE, tex="skin", c2="#F08A28", ts=4)
        ax = (x1 - x0) > (y1 - y0)
        L, k = ((x1 - x0) if ax else (y1 - y0)) / n, 0.5
        for i in range(n):
            a, b = L * i, L * (i + 0.5)
            d = L * k * 0.8 if i < n - 1 else 0
            decal(m, [(x0 + a, y0), (x0 + b, y0), (x0 + b + d, y1), (x0 + a + d, y1)] if ax else [(x0, y0 + a), (x1, y0 + a + d), (x1, y0 + b + d), (x0, y0 + b)], z + 0.09, "#2B3154", tex="plain")

    def deck(x, y, w, d, z, half, half_y, icon=None):
        """Orange rimmed white hull deck, flat top at z."""
        chunk(m, octo(w, 1.2, d, x, y), z - 1.3, z - 0.1, OR, ch=0.25, drop=0.3, **ORG)
        chunk(m, octo(w - 1.4, 0.9, d - 1.4, x, y), z - 0.4, z, WH, ch=0.08, **HULL)
        step(m, x, y, z, half, half_y)

    # the pad
    P = ngon(8, 23.0, turn=22.5)
    loft(m, [(P, 0), (P, 1.9), (inset(P, 0.5), 2.4)], "#8C97BA", **GREY)
    for i in range(8):
        a = 45 * i
        m.box((*polar(21.0, a), 1.2), (1.0, 9, 1.0), OR, rot=(0, 0, a), bevel=0, **ORG)
    chunk(m, ngon(8, 21.4, turn=22.5), 2.2, 2.8, "#C2CADF", ch=0.1, **HULL)
    rx, ry = 2.4, -6.4
    ringpaint(m, rx, ry, 2.8, 8.4, 9.4, OR, n=20, **ORG)
    hazard(-7.2, 7.2, 18.0, 19.2, 2.8, 8)
    decal(m, [(a * 2.6, 13.0 - b * 2.6) for a, b in ((-1.2, 0.1), (0, -1.1), (1.2, 0.1), (1.2, 0.8), (0, -0.4), (-1.2, 0.8))], 2.86, OR, **ORG)
    decal(m, [(a * 2.6, 10.8 - b * 2.6) for a, b in ((-1.2, 0.1), (0, -1.1), (1.2, 0.1), (1.2, 0.8), (0, -0.4), (-1.2, 0.8))], 2.86, OR, **ORG)
    for a, b in (((-20, 7), (-7.6, 7)), ((7.6, 7), (20, 7)), ((0, 5), (0, 8.2))):
        ribbon(m, [a, b], [0.3, 0.3], 2.86, "#6C78A4")
    step(m, 0, 12.6, 2.8, 6.4, 5.6)

    # rocket on its clamps
    drum(m, rx, ry, [(7.2, 2.6), (6.6, 3.8)], DK, n=12, **DARK)
    drum(m, rx, ry, [(4.6, 3.6), (4.6, 3.95)], "#FF9A3C", n=12, tex="glow")
    m.lathe((rx, ry, 0), [(3.6, 3.9), (2.6, 5.6), (3.4, 6.4)], GR, sides=12, smooth=False, **GREY)
    body = [(3.6, 6.2), (4.9, 8.2), (5.3, 11.0), (5.2, 15.4), (4.5, 18.6)]
    m.lathe((rx, ry, 0), body, WH, sides=14, smooth=False, **HULL)
    m.lathe((rx, ry, 0), [(4.55, 18.5), (3.5, 21.2), (1.9, 23.6), (0.6, 24.8), (0, 25.2)], OR, sides=14, smooth=False, **ORG)
    bar(m, (rx, ry, 24.6), (rx, ry, 26.0), 0.4, GR, **GREY)
    for z, r in ((8.3, 5.05), (14.6, 5.42), (18.2, 4.75)):
        drum(m, rx, ry, [(r - 0.1, z - 0.1), (r + 0.12, z), (r + 0.12, z + 0.8), (r - 0.1, z + 0.9)], OR if z != 14.6 else DK, n=14, **(ORG if z != 14.6 else DARK))
    for i in range(4):  # fins
        a = 45 + 90 * i
        with moved(m, (rx, ry, 0), (0, 0, a)):
            m.plate((0, 0, 0), [(4.2, 11.6), (7.0, 8.4), (8.0, 3.6), (6.4, 3.0), (5.4, 5.6), (3.6, 7.0)], 0.9, OR, bevel=0.18, **ORG)
    for az, z in ((90, 12.2), (90, 16.8), (0, 12.2), (180, 12.2)):
        r = 5.0 if z < 15 else 4.7
        with moved(m, (rx, ry, z), (90 - (0 if z < 15 else 10), 0, az + 90)):
            k = 1.45 if z < 15 else 1.0
            drum(m, 0, 0, [(k, r - 0.6), (k, r + 0.35), (k * 0.8, r + 0.5)], DK, n=10, **DARK)
            patch(m, [(*q, r + 0.56) for q in ngon(10, k * 0.72)], "#4FD4FF", **SKY)
            patch(m, [(a + 0.25 * k, b + 0.3 * k, r + 0.6) for a, b in turned(rect(0.7 * k, 0.24 * k), 40)], "#FFFFFF", tex="glow")

    # control block and gantry tower on the left, two decks and the access arm
    gx = -14.6
    chunk(m, octo(11.6, 1.2, 10.4, gx, 2.4), 2.6, 9.2, WH, ch=0.1, **HULL)
    chunk(m, octo(12.0, 1.3, 10.8, gx, 2.4), 2.6, 4.0, DK, ch=0.1, **DARK)
    for i in range(3):
        front(m, octo(2.6, 0.5, 2.6), 7.66, "#4FD4FF", x=gx - 3.4 + 3.4 * i, z=6.6, **SKY)
        front(m, rect(1.2, 0.3), 7.7, "#FFFFFF", x=gx - 3.6 + 3.4 * i, z=7.3, tex="glow")
    deck(gx, 2.4, 12.6, 11.2, 10.2, 4.9, 4.2)
    decal(m, ngon(10, 2.6, gx, 2.4), 10.26, OR, **ORG)
    decal(m, ngon(10, 1.9, gx, 2.4), 10.32, "#2B3154", **DARK)
    decal(m, starpoly(1.5, gx, 2.4, n=4, k=0.34), 10.38, "#4FD4FF", tex="glow")
    gy = -9.6
    for a in (-1, 1):
        for b in (-1, 1):
            m.box((gx + 4.4 * a, gy + 4.4 * b, 9.8), (1.5, 1.5, 14.6), OR, bevel=0, **ORG)
    chunk(m, rect(7.6, 7.6, gx, gy), 2.6, 17.0, "#6A76A6", ch=0.1, **GREY)
    for z in (3.4, 8.0, 12.6):
        for s in (-1, 1):
            bar(m, (gx + 4.5, gy + 4.4 * s, z), (gx + 4.5, gy - 4.4 * s, z + 4.4), 0.7, YE, **ORG)
            bar(m, (gx - 4.4 * s, gy + 4.5, z), (gx + 4.4 * s, gy + 4.5, z + 4.4), 0.7, YE, **ORG)
            bar(m, (gx - 4.5, gy + 4.4 * s, z), (gx - 4.5, gy - 4.4 * s, z + 4.4), 0.7, YE, **ORG)
    deck(gx, gy, 12.0, 11.6, 18.4, 3.9, 3.9)
    m.steps[-1][:2] = [gx + 0.7, gy + 0.6]
    hazard(gx - 4.6, gx + 4.6, gy + 3.9, gy + 4.9, 18.4, 6)
    chevs = [(-1.2, 0.1), (0, -1.1), (1.2, 0.1), (1.2, 0.8), (0, -0.4), (-1.2, 0.8)]
    decal(m, [(gx + 1.0 - b * 2.0, gy + a * 2.0) for a, b in chevs], 18.46, OR, **ORG)
    decal(m, [(gx - 1.4 - b * 2.0, gy + a * 2.0) for a, b in chevs], 18.46, OR, **ORG)
    m.box((-5.6, gy, 17.5), (8.6, 4.4, 1.2), GR, bevel=0.2, **GREY)
    for s in (-1, 1):
        bar(m, (-8.8, gy + 2.0 * s, 19.6), (-1.6, gy + 2.0 * s, 19.6), 0.5, OR, **ORG)
        for x in (-8.4, -5.2, -2.0):
            bar(m, (x, gy + 2.0 * s, 17.9), (x, gy + 2.0 * s, 19.6), 0.5, OR, **ORG)
    for x in (-1.1, 1.1):
        bar(m, (gx + 3.2 + x, 8.4, 2.8), (gx + 3.2 + x, 8.1, 10.0), 0.4, YE, **ORG)
    for i in range(4):
        m.box((gx + 3.2, 8.3, 4.0 + 1.6 * i), (2.2, 0.4, 0.4), YE, bevel=0, **ORG)
    # beacon mast on the gantry's back corner
    bar(m, (gx - 5.2, gy - 5.2, 17), (gx - 5.2, gy - 5.2, 24.4), 0.7, GR, **GREY)
    m.lathe((gx - 5.2, gy - 5.2, 24.2), [(0.9, 0), (0.95, 0.9), (0, 1.6)], "#FF3B4E", sides=6, tex="glow")
    m.lathe((gx - 5.2, gy - 5.0, 21.2), [(0.3, 0), (1.5, 0.7), (1.7, 1.0), (0.3, 0.45)], WH, rot=(-60, 0, -10), sides=9, smooth=False, **HULL)

    # fuel tanks on the right: a low fat one and a tall one, joined by pipes
    def tank(x, y, r, z, c, ckw):
        drum(m, x, y, [(r * 1.08, 2.6), (r * 1.08, 3.8)], DK, n=14, **DARK)
        m.lathe((x, y, 0), [(r, 3.7), (r, z - 1.3)], WH, sides=14, smooth=False, **HULL)
        h = z - 5
        drum(m, x, y, [(r + 0.12, 3.8 + h * 0.36), (r + 0.12, 3.8 + h * 0.62)], c, n=14, **ckw)
        drum(m, x, y, [(r + 0.35, z - 1.4), (r + 0.5, z - 1.0), (r + 0.4, z - 0.25), (r + 0.1, z - 0.05)], OR, n=14, **ORG)
        chunk(m, ngon(14, r * 0.96, x, y), z - 0.5, z, WH, ch=0.08, **HULL)
        ringpaint(m, x, y, z, r * 0.52, r * 0.64, c, n=14, **ckw)
        for i in range(4):
            decal(m, turned(rect(0.9, 0.9), 90 * i, *polar(r * 0.36, 90 * i, x, y)), z + 0.06, "#6C78A4", tex="plain")
        step(m, x, y, z, 3.6)
    tank(14.4, 9.4, 5.5, 8.6, "#4FD4FF", dict(tex="skin", c2="#1F74E8", ts=4))
    tank(15.8, -4.8, 5.4, 14.8, YE, dict(tex="skin", c2="#F08A28", ts=4))
    m.tube([(15.0, 4.8, 5.4), (15.2, 2.6, 5.4), (15.6, 0.4, 5.4)], [0.8, 0.8, 0.8], OR, sides=7, curve=False, smooth=False, **ORG)
    m.tube([(10.6, -4.4, 6.6), (8.8, -5.0, 6.4), (6.2, -6.0, 6.0)], [0.75, 0.75, 0.75], DK, sides=7, smooth=False, **DARK)
    # cargo at the corner, antenna dish and lamps
    m.box((-9.4, 16.0, 4.0), (4.0, 3.6, 2.6), OR, rot=(0, 0, 14), bevel=0.25, **ORG)
    m.box((-13.4, 14.8, 4.4), (3.2, 3.2, 3.2), WH, rot=(0, 0, -10), bevel=0.25, **HULL)
    m.box((-13.4, 14.8, 4.4), (3.35, 0.7, 3.35), DK, rot=(0, 0, -10), bevel=0, **DARK)
    m.box((-9.4, 16.0, 4.0), (4.12, 0.7, 2.72), DK, rot=(0, 0, 14), bevel=0, **DARK)
    drum(m, 14.6, -15.2, [(2.0, 2.6), (1.4, 5.0), (0.9, 8.4)], GR, n=8, **GREY)
    m.lathe((14.6, -15.0, 9.0), [(0.6, -0.5), (2.6, 0.2), (3.8, 1.4), (4.0, 1.9), (3.6, 1.7), (2.2, 0.7), (0.2, 0.3)], WH, rot=(-52, 0, -20), sides=12, smooth=False, **HULL)
    for a in (22.5, 67.5, 112.5, 157.5, 247.5, 337.5):
        x, y = polar(21.2, a)
        drum(m, x, y, [(0.8, 2.2), (0.6, 4.2)], DK, n=6, **DARK)
        m.lathe((x, y, 4.1), [(0.75, 0), (0.8, 0.8), (0, 1.5)], "#FF5A3C" if int(a) % 2 else "#7CF26A", sides=6, tex="glow")
    for i, (x, y) in enumerate(((-3.8, -20.0), (6.6, -19.6))):
        m.lathe((x, y, 2.6), [(1.5, 0), (1.5, 3.2), (0.8, 4.0), (0.6, 4.4)], ("#3FB6F0", "#7CDF6A")[i], sides=9, smooth=False, tex="metal", c2=("#1C5AC0", "#2A9A5A")[i], ts=2)


# ---------------------------------------------------------------------- cosmos: crashed saucer in a crater of crystals
@landmark
def LandmarkCosmos(m):
    ROCK, PEARL, VIO = dict(tex="stone", c2="#5A4596", ts=3), dict(tex="metal", c2="#8C86E6", ts=2), dict(tex="metal", c2="#33189A", ts=2)
    CY, MA, VI = ("#25DBFF", "#1C6BE8"), ("#FF4BAA", "#9A1FC4"), ("#9A6CF6", "#4A22B0")
    XT = dict(tex="crystal", ts=1.6)
    SUN = dict(tex="metal", c2="#FF7A2E", ts=2)

    # crater: broken ring of moon rock around a glowing scorch
    bowl = ngon(18, 17.0, turn=5)
    loft(m, [(ngon(18, 19.6, turn=5), 0), (bowl, 0.5)], "#7A7298", **{**ROCK, "c2": "#554D7E"})
    decal(m, ngon(18, 14.8, turn=5), 0.56, "#5C5088", **{**ROCK, "c2": "#3E3470"})
    q = random.Random(12)
    for i in range(16):
        a = 22.5 * i
        if i in (3, 4, 5):  # open side: the furrow it ploughed on its way in
            continue
        r, h = q.uniform(2.6, 3.6), q.uniform(2.0, 4.0)
        rock(m, 60 + i, *polar(18.6, a), r, h, ("#9C93C2", "#8D84B4", "#A79ECB")[i % 3], n=6, top=0.55, sx=1.1, **ROCK)
    for s, (x, y) in ((-1, (-7.4, 16.6)), (1, (8.6, 16.2))):
        rock(m, 80 + s, x, y, 3.4, 2.4, "#9C93C2", n=8, top=0.55, sx=0.8, sy=1.5, **ROCK)

    # the saucer: nose dug in, tail up
    lean = Matrix.Translation((0, -4.6, 6.2)) @ Euler((rad(17), rad(-7), 0)).to_matrix().to_4x4()
    first = len(m.pieces["Body"]["parts"])
    N = 20
    m.lathe((0, 0, 0), [(4.0, -5.0), (9.0, -3.4), (13.2, -1.0), (13.8, 0.0)], "#6A3FD6", sides=N, smooth=False, **VIO)
    m.lathe((0, 0, 0), [(13.4, -1.0), (14.6, -0.5), (14.6, 0.5), (13.6, 0.95)], "#25DBFF", sides=N, smooth=False, tex="skin", c2="#1C6BE8", ts=4)
    m.lathe((0, 0, 0), [(13.8, 0.6), (7.4, 3.0), (6.6, 3.1)], "#EFEBFD", sides=N, smooth=False, **PEARL)
    m.lathe((0, 0, 0), [(7.6, 2.4), (7.6, 3.4), (6.9, 3.7)], "#FFC928", sides=N, smooth=False, **SUN)
    for i in range(N):  # painted panels, one on every facet, and running lights
        a, b = [Vector((*polar(1.0, 18 * k), 0)) for k in (i, i + 1)]
        P = lambda r, t: a.lerp(b, t) * r + Vector((0, 0, 0.67 + (13.8 - r) * 2.4 / 6.4))
        c = (("#C9C0F2", "#7C6CDA"), ("#FF6CBB", "#9A1FC4"), ("#C9C0F2", "#7C6CDA"), ("#7FE4FF", "#1C6BE8"))[i % 4]
        patch(m, [P(13.1, 0.1), P(13.1, 0.9), P(8.3, 0.86), P(8.3, 0.14)], c[0], tex="metal", c2=c[1], ts=2)
        if i % 2:
            m.ball((*polar(14.4, 18 * i + 9), 0), 0.85, "#FFE27A" if i % 4 == 1 else "#A6F02A", detail=1, tex="glow")
    L = Matrix(lean)
    for p in m.pieces["Body"]["parts"][first:]:
        p["ob"].data.transform(L)
    # glass cockpit, sawn off level by the emergency hatch: a standing top
    hx, hy, hz = 0.4, -5.7, 14.0
    m.lathe((hx, hy, 0), [(6.8, 8.0), (6.7, 10.0), (6.1, 12.2), (5.6, 13.2)], "#62E6FF", sides=14, smooth=False, tex="crystal", c2="#1C6BE8", ts=1.6)
    for i in range(7):
        a = 360 * i / 7 + 12
        m.tube([(*polar(r + 0.1, a, hx, hy), z) for r, z in ((6.8, 8.6), (6.7, 10.0), (6.1, 12.2), (5.6, 13.2))], 0.4, "#FFC928", sides=4, curve=False, smooth=False, **SUN)
    drum(m, hx, hy, [(6.2, 12.8), (6.6, 13.2), (6.6, 13.7), (6.3, 13.95)], "#FFC928", n=14, **SUN)
    chunk(m, ngon(14, 6.1, hx, hy), 13.6, hz, "#EFEBFD", ch=0.08, **PEARL)
    ringpaint(m, hx, hy, hz, 3.3, 3.8, "#25DBFF", n=14, tex="skin", c2="#1C6BE8", ts=4)
    decal(m, starpoly(2.4, hx, hy), hz + 0.06, "#FF4BAA", tex="skin", c2="#9A1FC4", ts=4)
    step(m, hx, hy, hz, 4.2)

    def crystal(x, y, z, r, col, n=6, turn=0, foot=0.85, half=3.6, lean=(0, 0)):
        """Giant crystal sawn flat at z, with bright facets round a clear top."""
        c, c2 = col
        o = lambda k, dx=0, dy=0: ngon(n, r * k, x + dx, y + dy, turn)
        loft(m, [(o(foot, -lean[0], -lean[1]), 0), (o(1.06), z * 0.62), (o(1.06), z - 1.3), (o(0.92), z)], c, c2=c2, **XT)
        decal(m, o(0.86), z + 0.05, kit.shade(c, 1.45), tex="crystal", c2=c, ts=1.6)
        decal(m, starpoly(r * 0.34, x, y, n=6, k=0.3, turn=turn), z + 0.1, "#FFFFFF", tex="glow")
        step(m, x, y, z, half)

    def spike(x, y, r, h, col, az, tilt, n=6):
        d = Vector((math.sin(rad(tilt)) * math.cos(rad(az)), math.sin(rad(tilt)) * math.sin(rad(az)), math.cos(rad(tilt))))
        m.lathe(Vector((x, y, 0)), [(r * 0.8, 0), (r, h * 0.6), (0, h)], col[0], rot=tuple(math.degrees(v) for v in d.to_track_quat("Z", "Y").to_euler()), sides=n, smooth=False, c2=col[1], **XT)

    crystal(13.4, 11.2, 5.2, 6.2, CY, turn=30, half=3.7)
    crystal(-14.2, 10.2, 8.0, 6.0, MA, turn=0, half=3.6)
    crystal(-15.4, -3.8, 15.4, 6.0, VI, turn=30, half=3.6, foot=1.0)
    crystal(15.0, -2.8, 11.4, 6.0, VI, turn=0, half=3.6)
    crystal(9.4, -15.6, 19.4, 6.2, CY, turn=30, half=3.7, foot=1.0)
    crystal(-7.0, -16.0, 22.6, 6.2, MA, turn=30, half=3.7, foot=1.05)
    for k, (x, y, z, col) in enumerate(((13.4, 11.2, 5.2, MA), (-14.2, 10.2, 8.0, CY), (-15.4, -3.8, 15.4, CY), (15.0, -2.8, 11.4, MA), (9.4, -15.6, 19.4, VI), (-7.0, -16.0, 22.6, CY))):
        away = math.degrees(math.atan2(y, x))  # smaller crystals hug the foot of each big one
        for a, r, h in ((away + 62, 1.7, 0.5), (away - 58, 1.5, 0.62), (away + 100, 1.2, 0.34)):
            spike(*polar(5.6, a, x, y), r, max(2.6, z * h), col, a, 11)
    for x, y, r, h, col, az, t in ((19.4, 9.0, 1.9, 6.4, VI, 20, 14), (6.0, 16.8, 1.5, 4.2, MA, 110, 12), (18.2, 16.0, 1.4, 4.0, MA, 60, 18), (-19.2, 6.0, 1.9, 7.2, CY, 190, 12), (-8.0, 17.0, 1.4, 4.0, CY, 100, 14),
                              (-18.6, 14.6, 1.6, 5.0, VI, 150, 16), (17.6, -12.0, 2.4, 13.0, MA, -20, 10), (1.6, -19.2, 2.4, 25.6, VI, 270, 2), (-14.6, -13.6, 2.4, 13.0, CY, 215, 8), (20.4, 1.6, 1.4, 5.6, CY, 10, 10), (-18.6, -11.2, 1.6, 7.6, MA, 200, 10), (16.0, -18.0, 1.8, 9.0, VI, -40, 12)):
        spike(x, y, r, h, col, az, t)
    # torn off landing leg, hull plates and gold nuggets in the furrow
    m.box((1.2, 15.0, 0.9), (4.6, 2.8, 0.5), "#EFEBFD", rot=(14, 9, 24), bevel=0.12, **PEARL)
    m.box((-3.0, 18.0, 0.7), (3.4, 2.2, 0.5), "#FF6CBB", rot=(-10, 6, -30), bevel=0.12, tex="metal", c2="#9A1FC4", ts=2)
    m.tube([(3.6, 18.6, 0.4), (3.0, 16.8, 2.2), (2.2, 17.0, 4.0)], [0.6, 0.5, 0.5], "#FFC928", sides=6, curve=False, smooth=False, **SUN)
    m.ball((2.2, 17.0, 4.3), 0.95, "#A6F02A", detail=1, tex="glow")
    for i, (x, y) in enumerate(((-6.0, 14.0), (6.4, 13.4), (-1.2, 13.4), (-18.0, 1.4), (19.0, 4.6))):
        m.crystal((x, y, 0.3), 0.8, 1.7, "#FFC928", c2="#FF7A2E", rot=(10 * (i % 3 - 1), 12, 30 * i), tex="metal")


S.run()
