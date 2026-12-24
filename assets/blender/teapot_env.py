"""World kit for Teapot Terrace: a giant tea party. China is white with cobalt painting and gold edges, every plate has a
scalloped outline, cups stack into pillars, cake stands carry the towers. Ground is a mint tablecloth with lace embroidery."""

import contextlib
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit
from kit import INK, shade

S = kit.Set("teapot_env")


def _closed_tree(ob, plain=kit._tree):
    """Painted sheets have no inside, so they must never hide (and delete) the china below them."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    shut = all(e.is_manifold for e in bm.edges)
    bm.free()
    return plain(ob) if shut else BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])


kit._tree = _closed_tree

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


# ---------------------------------------------------------------------- china
WHITE, COB, ROSE, GOLD = "#F8FBFF", "#2F5FD0", "#FF9BB5", "#FFC93C"
china = dict(tex="plain", c2="#C9D8F6")
cobalt = dict(tex="plain", c2="#1E3A9C")
rose_ = dict(tex="skin", c2="#F0608E", ts=2)
gold_ = dict(tex="metal", c2="#D98A1E")
tea_ = dict(tex="goo", c2="#8A3F14", ts=1.5)
TEA = "#D07A2A"
LEMON, lemon_ = "#FFE45E", dict(tex="skin", c2="#F5B92E", ts=2)
SPONGE, sponge_ = "#FFD98A", dict(tex="skin", c2="#E8A544", ts=2)
BERRY, berry_ = "#E8386E", dict(tex="goo", c2="#A01050", ts=2)
MINTY = "#5FB8A0"


def scallop(n, r, depth=0.1, x=0.0, y=0.0, turn=0.0, per=3):
    """Plate outline with n round lobes, r = outermost."""
    out = []
    for i in range(n * per):
        t = (i % per) / per
        k = 1 - depth * (1 - math.sin(math.pi * t)) ** 1.5
        out.append(polar(r * k, turn + 360 * i / (n * per), x, y))
    return out


def scaled(poly, k, x=0.0, y=0.0):
    return [(x + (a - x) * k, y + (b - y) * k) for a, b in poly]


def band(m, outer, inner, z, color, **kw):
    """Flat painted ring between two outlines."""
    bm = bmesh.new()
    a, b = [[bm.verts.new((*p, z)) for p in q] for q in (inner, outer)]
    n = len(a)
    for i in range(n):
        bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    return face_up(m)


def leafpoly(r0, r1, w, a, x=0.0, y=0.0):
    """Pointed petal from radius r0 to r1 in direction a."""
    mid = r0 + (r1 - r0) * 0.6
    return turned([(r0, 0), (mid, -w / 2), (r1, 0), (mid, w / 2)], a, x, y)


def bloom(m, x, y, z, r, c=ROSE, c2="#F0608E", mid=GOLD, n=5, turn=90, leaves=True):
    """Painted china flower."""
    if leaves:
        for a in (turn + 36, turn + 156, turn + 276):
            decal(m, leafpoly(r * 0.4, r * 1.55, r * 0.62, a, x, y), z, COB, **cobalt)
    pts = []
    for i in range(n):
        for d, k in ((-0.5, 0.52), (-0.24, 0.98), (0.24, 0.98)):
            pts.append(polar(r * k, turn + 360 * (i + d) / n, x, y))
    decal(m, pts, z + 0.012, c, tex="plain", c2=c2)
    decal(m, ngon(6, r * 0.3, x, y), z + 0.024, mid, tex="plain")
    return m


def plate_deck(m, n, r, z0, z1, foot, color=WHITE, col=china, gold=True, depth=0.1, lip=0.3, turn=0.0, per=3, sharp=False):
    """Scalloped plate with a flat top at z1, flaring up from a round foot."""
    o = scallop(n, r, depth, turn=turn, per=per)
    loft(m, [(scaled(o, foot / r), z0), (scaled(o, 0.985), z1 - lip)] + ([] if sharp else [(o, z1 - lip * 0.55)]) + [(scaled(o, 0.975 if not sharp else 0.99), z1)], color, smooth=False, **col)
    if gold:
        band(m, scaled(o, 0.98), scaled(o, 0.925), z1 + 0.012, GOLD, tex="plain", c2="#F0A828")
    return o


def handle(m, pts, r, color=GOLD, sides=5, **kw):
    kw = {**gold_, **kw}
    return m.tube(pts, r, color, sides=sides, curve=False, smooth=True, **kw)


def cup(m, z, h, r, color, col, n=12, tea=None, x=0.0, y=0.0, foot=0.6):
    """Bowl-shaped cup, thick lip, flat bottom inside."""
    prof = [(r * foot, z), (r * 0.84, z + h * 0.32), (r * 0.97, z + h * 0.72), (r, z + h), (r * 0.88, z + h), (r * 0.82, z + h * 0.8)]
    m.lathe((x, y, 0), prof, color, sides=n, **col)
    if tea:
        decal(m, ngon(n, r * 0.82, x, y), z + h * 0.8 + 0.02, tea, **tea_)


def spoon(m, L, w, color=GOLD, col=None, dish="#F0A828", both=False):
    """Teaspoon standing on its handle in the XZ plane, foot at the origin."""
    col = col or gold_
    b = w * 0.78
    m.plate((0, 0, 0), [(-w * 0.36, 0), (w * 0.36, 0), (w * 0.42, L * 0.12), (w * 0.17, L * 0.3), (w * 0.17, L - 2 * b + 0.2), (-w * 0.17, L - 2 * b + 0.2), (-w * 0.17, L * 0.3), (-w * 0.42, L * 0.12)], w * 0.32, color, **col)
    with moved(m, (0, 0, L - b), scale=(w / 2, w * 0.24, b)):
        m.lathe((0, 0, 0), [(0, -1), (0.62, -0.78), (1, -0.05), (0.72, 0.66), (0, 1)], color, sides=8, **col)
    for s in (-1, 1) if both else (1,):
        pts = [(0.62 * w / 2 * math.cos(rad(a)), L - b + 0.62 * b * math.sin(rad(a))) for a in range(0, 360, 45)]
        m.plate((0, s * w * 0.215, 0), pts, w * 0.06, dish, tex="plain", c2="#D98A1E")


def macaron(m, x, y, z, r, color, col, n=6, cream=WHITE):
    m.lathe((x, y, z), [(r * 0.86, 0), (r, r * 0.42)], color, sides=n, **col)
    m.lathe((x, y, z), [(r * 0.84, r * 0.4), (r * 0.84, r * 0.72)], cream, sides=n, tex="plain")
    m.lathe((x, y, z), [(r, r * 0.7), (r * 0.72, r * 1.15), (0, r * 1.25)], color, sides=n, **col)


def berry(m, x, y, z, r, rot=(0, 0, 0)):
    m.lathe((x, y, z), [(r, 0), (r * 0.8, r * 0.9), (0, r * 1.7)], BERRY, rot=rot, sides=5, **berry_)


def cube(m, x, y, z, s, turn, color=WHITE, c2="#CFDCF4", rot=None, bevel=0.09):
    m.box((x, y, z + s / 2), (s, s, s), color, rot=rot or (0, 0, turn), bevel=s * bevel, tex="bone", c2=c2, ts=0.7)


def lace_drop(m, n, r, z, w, h, color=WHITE, col=china):
    """Paper doily hanging over an edge: a ring of pointed tongues."""
    for i in range(n):
        a = 360 * (i + 0.5) / n
        with moved(m, (*polar(r, a), z), (0, 0, a - 90)):
            m.plate((0, 0, 0), [(-w / 2, 0), (-w * 0.46, -h * 0.62), (0, -h), (w * 0.46, -h * 0.62), (w / 2, 0)], 0.22, color, **col)
            patch(m, [(0, 0.13, -h * 0.3), (-w * 0.17, 0.13, -h * 0.52), (0, 0.13, -h * 0.76), (w * 0.17, 0.13, -h * 0.52)], COB, up=(0, 1, 0), **cobalt)


# ---------------------------------------------------------------------- ground and walls
@S.model(tris=300, res=1024)
def TeapotTile(m):
    m.piece("Body")
    cl = dict(tex="cloth", c2="#4AA391", ts=3)
    loft(m, [(rect(32, 32), 0), (rect(32, 32), 2)], "#5FB8A0", **cl)
    lace, lc = "#86D2BB", dict(tex="cloth", c2="#74C4AC", ts=3)
    line = "#A6E2CE"

    def doily(x, y, r, a0, a1, n, full):
        """Lace round (or the slice of it that lies on this tile)."""
        steps = n * 2
        P = []
        for i in range(steps + (0 if full else 1)):
            P.append(polar(r * (0.93 if i % 2 == 0 else 1.0), a0 + (a1 - a0) * i / steps, x, y))
        decal(m, P if full else P + [(x, y)], 2.012, lace, **lc)
        for i in range(n):
            a = a0 + (a1 - a0) * (i + 0.5) / n
            decal(m, leafpoly(r * 0.3, r * 0.66, r * 0.15, a, x, y), 2.03, "#5FB8A0", **cl)
            decal(m, turned(ngon(4, r * 0.055), a, *polar(r * 0.83, a, x, y)), 2.03, "#4DA48F", **cl)

    doily(0, 0, 8.6, 0, 360, 12, True)
    ringpaint(m, 0, 0, 2.0, 1.2, 1.7, line, n=10, lift=0.034, **lc)
    for k, (x, y) in enumerate(((-16, -16), (16, -16), (16, 16), (-16, 16))):
        doily(x, y, 6.4, 90 * k, 90 * k + 90, 3, False)
    for k in range(4):  # stitched sprig half way along every edge
        for s in (-1, 1):
            decal(m, turned([(s * 1.0, -15.2), (s * 3.2, -14.0), (s * 4.4, -12.2), (s * 2.2, -13.0)], 90 * k), 2.02, lace, **lc)
        decal(m, turned([(0, -15.6), (0.8, -13.8), (0, -11.4), (-0.8, -13.8)], 90 * k), 2.02, line, **lc)


@S.model(tris=500)
def TeapotWall(m):
    m.piece("Body")
    loft(m, [(rect(16, 5), 0), (rect(16, 5), 0.7), (rect(16, 3.6), 1.2)], ROSE, **rose_)
    loft(m, [(rect(16, 2.4), 1.0), (rect(16, 2.4), 1.9), (rect(16, 1.6), 2.2)], COB, **cobalt)
    # two half doilies stand side by side, scalloped edge up
    for x, a0, a1 in ((0, 0, 180), (-8, 0, 90), (8, 90, 180)):
        n = (a1 - a0) // 15
        arc = [((4.28 - 0.34 * (i % 2)) * math.cos(rad(a0 + 15 * i)), (4.28 - 0.34 * (i % 2)) * math.sin(rad(a0 + 15 * i))) for i in range(n + 1)]
        if a1 - a0 == 90:
            arc.append((0, 0))
        with moved(m, (x, 0, 2.0), scale=(1, 1, 1.15)):
            m.plate((0, 0, 0), arc, 0.9, WHITE, **china)
            for s in (-1, 1):
                for i in range(n):
                    p = [(r * math.cos(rad(a0 + 15 * k)), s * 0.47, r * math.sin(rad(a0 + 15 * k))) for r, k in ((3.05, i), (3.4, i), (3.4, i + 1), (3.05, i + 1))]
                    patch(m, p, COB, up=(0, s, 0), **cobalt)
                for i in range(5):
                    a = 22.5 + 33.75 * i
                    if a0 < a < a1:
                        patch(m, [(p[0], s * 0.47, p[1] + 0.05) for p in leafpoly(1.25, 2.85, 0.95, a)], COB if i % 2 else ROSE, up=(0, s, 0), tex="plain")
                half = [(1.0 * math.cos(rad(a)), s * 0.47, 1.0 * math.sin(rad(a))) for a in range(a0, a1 + 1, 45)]
                patch(m, half if a1 - a0 == 180 else half + [(0, s * 0.47, 0)], GOLD, up=(0, s, 0), tex="plain")
    for x in (-4.0, 4.0):
        with moved(m, (x, 0, 0.9)):
            spoon(m, 8.1, 2.7, both=True)


# ---------------------------------------------------------------------- pillars
@S.model(tris=500)
def TeapotCap(m):
    m.piece("Body")
    m.lathe((0, 0, 0), [(4.5, 0), (4.5, 0.55), (4.1, 0.75)], COB, sides=14, smooth=False, **cobalt)
    o = plate_deck(m, 10, 6.0, 0.6, 3.0, 4.2, lip=0.6)
    for i in range(10):
        a = 36 * (i + 0.5)
        decal(m, leafpoly(3.7, 5.35, 1.35, a), 3.014, COB, **cobalt)
    ringpaint(m, 0, 0, 3.0, 3.05, 3.4, COB, n=20, lift=0.014, **cobalt)
    bloom(m, 0, 0, 3.02, 1.65)


@S.model(tris=250)
def TeapotColumn(m):
    m.piece("Body")
    n = 10
    # half a saucer below and above, so the joint between two columns lies inside one saucer
    m.lathe((0, 0, 0), [(4.5, 0), (2.4, 0.6)], uncool(WHITE, 0.5), sides=n, **china)
    for z, c, col in ((0.5, COB, cobalt), (4.1, ROSE, rose_)):
        m.lathe((0, 0, z), [(2.2, 0), (3.5, 1.2), (3.9, 3.1)], c, sides=n, **col)
        a = 45 if z < 2 else 225
        handle(m, [(*polar(r, a), z + h) for r, h in ((3.2, 0.7), (5.2, 1.0), (5.2, 2.5), (3.5, 2.6))], 0.36, sides=4)
    m.lathe((0, 0, 0), [(3.7, 3.4), (4.5, 3.85), (2.3, 4.25)], WHITE, sides=n, **china)
    m.lathe((0, 0, 0), [(3.7, 7.0), (4.5, 8)], WHITE, sides=n, **china)


def cakelet(m, i, x, y, z, k=1.0):
    if i % 2:
        macaron(m, x, y, z, 1.05 * k, *((ROSE, rose_) if i % 4 == 1 else (LEMON, lemon_)))
    else:
        m.lathe((x, y, z), [(0.65 * k, 0), (0.92 * k, 0.8 * k)], COB, sides=6, smooth=False, **cobalt)
        m.lathe((x, y, z), [(1.02 * k, 0.7 * k), (0.5 * k, 1.5 * k)], WHITE, sides=6, tex="plain", c2="#FFD6E2")
        berry(m, x, y, z + 1.4 * k, 0.5 * k)


@S.model(tris=800)
def TeapotTower(m):
    m.piece("Body")
    m.lathe((0, 0, 0), [(4.5, 0), (4.5, 0.4), (2.1, 1.6), (2.3, 2.7), (5.0, 4.4)], WHITE, sides=12, **china)
    m.lathe((0, 0, 0), [(2.2, 1.7), (2.8, 2.05), (2.3, 2.45)], GOLD, sides=9, smooth=False, **gold_)
    o = plate_deck(m, 12, 7.0, 4.6, 6.0, 4.9, lip=0.4, per=2, depth=0.09, sharp=True)
    lace_drop(m, 10, 6.4, 5.35, 3.8, 2.0)
    band(m, ngon(14, 4.9), ngon(14, 4.55), 6.014, COB, **cobalt)
    for i in range(8):
        decal(m, leafpoly(2.5, 4.3, 1.1, 45 * i + 22.5), 6.014, COB if i % 2 else ROSE, tex="plain")
    bloom(m, 0, 0, 6.02, 1.9)
    for i in range(6):
        cakelet(m, i, *polar(5.95, 60 * i), 5.95, 0.95)


# ---------------------------------------------------------------------- moving platforms
@S.model(tris=500)
def TeapotBouncer(m):
    """Raspberry jelly fresh out of its fluted mould."""
    m.piece("Body")
    m.lathe((0, 0, 0), [(2.4, 0), (2.5, 0.25)], COB, sides=10, **cobalt)
    plate_deck(m, 8, 4.0, 0.2, 0.75, 2.4, lip=0.25, depth=0.12)
    m.piece("Extra", joint=(0, 0, 0.7))
    lob = lambda r, d=0.13: [polar(r * (1 - d * (i % 2)), 18 * i) for i in range(20)]
    loft(m, [(lob(3.15), 0.7), (lob(3.2), 1.0), (lob(2.85), 1.75)], BERRY, **{**berry_, "smooth": True})
    loft(m, [(lob(2.6), 1.6), (lob(2.72), 1.85), (lob(2.45), 2.75), (lob(2.2, 0.08), 3.0)], "#FF6C9C", tex="goo", c2="#D02468", ts=1.5, smooth=True)
    ringpaint(m, 0, 0, 3.0, 1.45, 1.8, WHITE, n=16, lift=0.015, tex="plain")
    decal(m, starpoly(1.15), 3.016, WHITE, tex="plain")
    for a in (200, 215):  # wet shine
        decal(m, turned([(1.95, -0.16), (2.1, -0.16), (2.1, 0.16), (1.95, 0.16)], a), 3.016, WHITE, tex="glow")


@S.model(tris=400)
def TeapotMover(m):
    """Tea tray on castors, gold handles at both ends."""
    m.piece("Body")

    def tray(w, d, c):
        a, b = w / 2, d / 2
        q = [(a, -b + c), (a, b - c), (a - c * 0.75, b - c * 0.75), (a - c, b)]  # bitten-in corners
        return ccw(q + [(-x, y) for x, y in q[::-1]] + [(-x, -y) for x, y in q] + [(x, -y) for x, y in q[::-1]])

    out = [(5.2, -2.6), (5.2, 2.6), (4.5, 2.8), (4.3, 3.6), (3.6, 4.0), (-3.6, 4.0), (-4.3, 3.6), (-4.5, 2.8), (-5.2, 2.6), (-5.2, -2.6), (-4.5, -2.8), (-4.3, -3.6), (-3.6, -4.0), (3.6, -4.0), (4.3, -3.6), (4.5, -2.8)]
    loft(m, [(scaled(out, 0.86), 0.7), (scaled(out, 0.97), 1.3), (out, 1.7), (scaled(out, 0.975), 2.0)], COB, **cobalt)
    band(m, scaled(out, 0.965), scaled(out, 0.9), 2.012, GOLD, tex="plain", c2="#F0A828")
    decal(m, scaled(out, 0.84), 2.012, WHITE, **china)
    for s in (-1, 1):
        for x in (2.5, 3.65):
            decal(m, [(s * (x + 0.45), 0), (s * (x - 0.55), 1.8), (s * (x - 1.2), 1.8), (s * (x - 0.25), 0), (s * (x - 1.2), -1.8), (s * (x - 0.55), -1.8)], 2.03, COB, **cobalt)
        handle(m, [(s * 4.8, -1.9, 1.45), (s * 5.7, -1.5, 1.5), (s * 5.7, 1.5, 1.5), (s * 4.8, 1.9, 1.45)], 0.28, sides=5)
        for x in (-3.2, 3.2):
            m.cyl((x, s * 2.9, 0.6), 0.6, 0.6, GOLD, rot=(90, 0, 0), sides=9, bevel=0, smooth=False, **gold_)
    bloom(m, 0, 0, 2.025, 1.15)


@S.model(tris=350)
def TeapotCrumble(m):
    """Old blue plate in pieces, tea welling up through the cracks."""
    m.piece("Body")
    rnd = random.Random(9)
    edge = scallop(9, 4.1, 0.14, per=2)
    loft(m, [(ngon(10, 2.4), 0), (ngon(10, 3.05), 1.2)], TEA, **tea_)
    seeds = [polar(2.7, 72 * i + 10 + rnd.uniform(-12, 12)) for i in range(5)] + [(0.3, -0.2)]
    for i, c in enumerate(shards(seeds, edge, 0.17)):
        dz = (0, -0.12, 0, -0.05, -0.15, 0)[i]
        loft(m, [(inset(c, 0.12), 0.9), (c, 2.0 + dz)], WHITE, **china)
        n = len(c)
        far = [Vector(p).length > 3.2 for p in c]
        k = next((k for k in range(n) if far[k] and not far[k - 1]), None)
        if k is not None:  # blue border along the outer edge only
            run = []
            while far[k % n]:
                run.append(c[k % n])
                k += 1
            bm = bmesh.new()
            a, b = [[bm.verts.new((x * q, y * q, 2.015 + dz)) for x, y in run] for q in (0.97, 0.83)]
            for p in range(len(run) - 1):
                bm.faces.new((a[p], a[p + 1], b[p + 1], b[p]))
            m._add(bm, (0, 0, 0), (0, 0, 0), COB, smooth=False, **cobalt)
            face_up(m)
            g = 72 * i + 10
            decal(m, leafpoly(1.9, 3.1, 0.85, g), 2.015 + dz, COB, **cobalt)
            q = [polar(3.35, g + 17), polar(2.9, g + 12), polar(2.6, g + 19), polar(1.9, g + 13)]
            ribbon(m, q, [0.26, 0.18, 0.14, 0.03], 2.03 + dz, INK, tex="plain")
    bloom(m, 0.3, -0.2, 2.015, 0.85, leaves=False)


@S.model(tris=800)
def TeapotCannon(m):
    """Teapot tipped back on two gold scrolls: you are poured out of the spout."""
    m.piece("Body")
    m.lathe((0, 0, 0), [(3.2, 0), (3.2, 0.3)], COB, sides=12, **cobalt)
    plate_deck(m, 9, 4.2, 0.2, 0.8, 3.0, lip=0.3, depth=0.13, per=2)
    for s in (-1, 1):
        side_plate(m, s * 2.95, [(-1.9, 0.6), (1.9, 0.6), (1.5, 1.5), (0.75, 2.4), (0.8, 4.0), (0.45, 4.7), (-0.45, 4.7), (-0.8, 4.0), (-0.75, 2.4), (-1.5, 1.5)], 0.7, GOLD, **gold_)
        m.cyl((s * 3.2, 0, 3.95), 0.62, 0.7, ROSE, rot=(0, 90, 0), sides=8, bevel=0, **rose_)
    m.piece("Head", joint=(0, 0, 3.95))
    with moved(m, (0, 0, 3.95), (-46, 0, 0)):
        with moved(m, (0, 0, -1.2), (90, 0, 0)):  # belly, its own up = away from the ground
            m.lathe((0, 0, 0), [(1.5, -2.5), (2.55, -1.3), (2.6, 0.2), (1.6, 1.9)], WHITE, sides=12, **china)
            m.lathe((0, 0, 0), [(2.5, -0.95), (2.78, -0.8), (2.8, -0.3), (2.5, -0.15)], COB, sides=12, smooth=False, **cobalt)
            m.lathe((0, 0, 0), [(1.75, 1.75), (1.75, 2.0), (0.9, 2.6)], COB, sides=10, **cobalt)
            m.ball((0, 0, 3.05), 0.55, GOLD, detail=1, **gold_)
        # spout: open tube with a flared, gold rimmed lip
        m.lathe((0, 0, 0), [(2.0, 0.6), (2.1, 2.4), (2.45, 3.7), (2.0, 3.7), (1.8, 1.8)], WHITE, sides=12, **china)
        decal(m, ngon(12, 1.78), 1.82, TEA, **tea_)
        hoop(m, [(ngon(12, 2.0), 3.45), (ngon(12, 2.65), 3.5), (ngon(12, 2.65), 4.05), (ngon(12, 1.98), 4.05)], GOLD, **gold_)
        for i in range(6):
            a = 60 * i + 15
            patch(m, [(*polar(r * 0.97 + 0.06, a + d), z) for r, d, z in ((2.08, 0, 1.5), (2.12, 11, 2.3), (2.3, 0, 3.1), (2.12, -11, 2.3))], ROSE if i % 2 else COB, up=(*polar(1, a), 0), tex="plain")
        handle(m, [(0, -1.5, -2.9), (0, -2.2, -4.0), (0, -1.2, -4.9), (0, 0.3, -4.8), (0, 1.1, -3.3)], [0.42, 0.45, 0.45, 0.42, 0.36], COB, sides=5, **cobalt)


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def TeapotPropStand(m):
    """The tall one: three-storey cake stand."""
    m.piece("Body")
    m.lathe((0, 0, 0), [(2.6, 0), (2.4, 0.5), (0.8, 1.1), (0.6, 2.2)], COB, sides=7, **cobalt)
    m.tube([(0, 0, 1.5), (0, 0, 10.2)], 0.32, GOLD, sides=4, curve=False, **gold_)
    m.torus((0, 0, 11.0), 0.85, 0.26, GOLD, rot=(90, 0, 0), sides=6, ring=3, **gold_)
    for z, r, n in ((2.2, 3.7, 8), (5.7, 2.8, 6), (8.8, 1.9, 5)):
        o = scallop(n, r, 0.16, per=2)
        loft(m, [(scaled(o, 0.6), z - 0.25), (o, z + 0.3)], WHITE, **china)
        band(m, scaled(o, 0.98), scaled(o, 0.85), z + 0.315, COB, **cobalt)
    macaron(m, *polar(2.35, 30), 2.45, 1.15, ROSE, rose_)
    macaron(m, *polar(2.35, 150), 2.45, 1.15, LEMON, lemon_)
    x, y = polar(2.3, 270)
    m.box((x, y, 3.1), (2.2, 1.6, 1.3), SPONGE, bevel=0, **sponge_)
    m.box((x, y, 3.95), (2.3, 1.7, 0.45), ROSE, bevel=0, **rose_)
    for i in range(2):
        cakelet(m, 0, *polar(1.65, 180 * i + 85), 5.95, 0.85)
    berry(m, 0.95, 0.5, 9.05, 0.6)
    berry(m, -0.85, 0.65, 9.05, 0.6)


@S.model(tris=500)
def TeapotPropSpill(m):
    """Teacup lying on its side in a pool of tea, lemon slice floating."""
    m.piece("Body")
    p = pool(5, 13, 3.6, 0.14, 0.6, 1.6, 1.15, 1.0)
    loft(m, [(p, 0), (inset(p, 0.35), 0.35)], TEA, **{**tea_, "smooth": True})
    with moved(m, (-1.2, -0.6, 3.2), (-78, 0, 28)):
        prof = [(1.5, -2.6), (1.65, -2.2), (2.75, -0.9), (3.1, 0.8), (3.3, 2.2), (2.95, 2.2), (2.7, 0.8), (2.3, -0.8), (1.2, -1.7)]
        m.lathe((0, 0, 0), prof, WHITE, sides=14, **china)
        hoop(m, [(ngon(14, 2.85), 1.9), (ngon(14, 3.4), 1.95), (ngon(14, 3.42), 2.35), (ngon(14, 2.85), 2.35)], GOLD, **gold_)
        decal(m, ngon(14, 2.36), -0.72, TEA, **tea_)
        for i in range(7):  # painted leaves, one on every second facet
            a = 360 * (2 * i + 0.5) / 14
            patch(m, [(*polar(r + 0.05, a + d), z) for r, d, z in ((2.72, 0, -0.7), (2.92, 9, 0.35), (3.1, 0, 1.4), (2.92, -9, 0.35))], COB if i % 2 else ROSE, up=(*polar(1, a), 0), tex="plain")
        handle(m, [(-2.7, 0, -0.9), (-4.4, 0, -0.8), (-4.9, 0, 0.4), (-4.2, 0, 1.4), (-3.1, 0, 1.2)], 0.36, COB, sides=5, **cobalt)
    m.cyl((2.5, 3.0, 0.5), 1.25, 0.4, LEMON, rot=(6, 0, 0), sides=10, bevel=0, **lemon_)
    for i in range(5):
        decal(m, leafpoly(0.2, 1.0, 0.55, 72 * i, 2.5, 3.0), 0.76 + 0.03, WHITE, tex="plain", c2=LEMON)
    cube(m, 3.4, -0.6, 0.0, 1.5, 24)


@S.model(tris=500)
def TeapotPropJug(m):
    """Fluted milk jug."""
    m.piece("Body")
    n = 16

    def ring(r, d, lip=0.0, up=0.0):
        out = []
        for i in range(n):
            a = 360 * i / n
            k = max(0, math.cos(rad(a))) ** 6
            x, y = polar(r * (1 - d * (i % 2)), a)
            out.append((x + lip * k, y, up * k))
        return out

    lv = [(2.2, 0, 0, 0, 0), (2.3, 0, 0, 0, 0.45), (1.8, 0.04, 0, 0, 0.8), (2.9, 0.1, 0, 0, 2.4), (2.8, 0.1, 0, 0, 3.8), (1.75, 0.08, 0.2, 0, 5.4), (2.1, 0.0, 1.3, 0.7, 6.8), (1.8, 0, 1.2, 0.7, 6.8), (1.5, 0, 0.4, 0, 5.8)]
    ringpts = [[(x, y, z + u) for x, y, u in ring(r, d, lip, up)] for r, d, lip, up, z in lv]
    sweep(m, ringpts[:3], GOLD, **gold_)
    sweep(m, ringpts[2:6], COB, **cobalt)
    sweep(m, ringpts[5:], WHITE, smooth=True, **china)
    m.lathe((0, 0, 0), [(1.8, 5.1), (2.15, 5.4), (1.8, 5.7)], GOLD, sides=12, smooth=False, **gold_)
    decal(m, [(x, y) for x, y, _ in ring(1.5, 0, 0.4)][::2], 5.85, "#FFFDF2", tex="plain")
    handle(m, [(-1.8, 0, 6.2), (-3.2, 0, 6.7), (-4.2, 0, 5.4), (-3.8, 0, 3.6), (-2.6, 0, 2.6)], [0.3, 0.38, 0.4, 0.36, 0.3], WHITE, sides=6, **china)
    for s in (-1, 1):
        with moved(m, (0.0, s * 2.72, 3.1), (-90 if s > 0 else 90, 0, 0)):
            m.lathe((0, 0, 0), [(1.35, -0.4), (1.25, 0.2)], WHITE, sides=10, smooth=False, **china)
            bloom(m, 0, 0, 0.215, 0.85, leaves=False)


@S.model(tris=500)
def TeapotPropCake(m):
    """Chequered sponge loaf in marzipan with one slice cut."""
    m.piece("Body")
    o = [(4.2, -2.2), (4.6, 0), (4.2, 2.2), (0, 2.6), (-4.2, 2.2), (-4.6, 0), (-4.2, -2.2), (0, -2.6)]
    loft(m, [(scaled(o, 0.85), 0), (o, 0.45), (scaled(o, 0.96), 0.65)], COB, **cobalt)
    band(m, scaled(o, 0.95), scaled(o, 0.88), 0.665, GOLD, tex="plain")

    def loaf(L):
        """Origin at the middle of the sole, runs along X."""
        m.box((0, 0, 1.55), (L, 3.1, 3.1), "#FFF0B8", bevel=0.22, tex="skin", c2="#F5D67A", ts=2)
        for s in (-1, 1):
            for j, k in ((-1, 0), (1, 0), (-1, 1), (1, 1)):
                c = (ROSE, LEMON)[(k + (j > 0) + (s > 0)) % 2]
                y, z = j * 0.68, 0.87 + 1.36 * k
                patch(m, [(s * (L / 2 + 0.02), y + a * 0.63, z + b * 0.63) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], c, up=(s, 0, 0), **(rose_ if c == ROSE else lemon_))

    with moved(m, (-1.9, 0, 0.6)):
        loaf(4.4)
        for i in range(3):
            x = -1.4 + 1.4 * i
            m.lathe((x, 0, 3.0), [(0.75, 0), (0.6, 0.5), (0.2, 0.85)], WHITE, sides=8, tex="plain", c2="#FFD6E2")
            berry(m, x, 0, 3.7, 0.5)
    with moved(m, (0.75, -0.15, 1.12), (0, 90, 8)):
        loaf(0.95)


@S.model(tris=500)
def TeapotPropSugar(m):
    """Sugar bowl heaped with cubes, gold tongs holding the top one."""
    m.piece("Body")
    m.lathe((0, 0, 0), [(1.7, 0), (1.5, 0.5), (2.8, 1.3), (3.3, 2.2), (3.0, 2.25), (2.5, 1.6)], ROSE, sides=12, **rose_)
    hoop(m, [(scallop(9, 3.2, 0.0, per=2), 2.0), (scallop(9, 3.75, 0.13, per=2), 2.4), (scallop(9, 2.95, 0.0, per=2), 2.35)], WHITE, **china)
    B, B2 = "#E9B46C", "#C07A34"
    for i in range(6):
        x, y = polar(1.75, 60 * i)
        cube(m, x, y, 1.5 + 0.2 * (i % 2), 1.6, 60 * i + 14 * (i % 3), bevel=0, *((B, B2) if i % 3 == 1 else (WHITE, "#CFDCF4")))
    for i in range(3):
        x, y = polar(0.95, 120 * i + 25)
        cube(m, x, y, 3.05, 1.5, 120 * i + 40, *((B, B2) if i == 1 else (WHITE, "#CFDCF4")))
    cube(m, 0, 0, 4.5, 1.5, 20)
    for s in (-1, 1):
        with moved(m, (0, 0, 5.2), (-24, 0, 20)):
            handle(m, [(s * 0.86, 0, -0.35), (s * 1.0, 0, 0.6), (s * 0.7, 0, 2.2), (0, 0, 3.4)], [0.36, 0.22, 0.22, 0.26], sides=5)


S.run()
