"""Landmarks, second third: one huge climbable centrepiece per planet, 44 x 44 studs, up to 26 high.

Every flat top a player may stand on is called a step. The steps are listed in landmarks_b_steps.py, which also measures them
on the finished mesh and writes src/shared/Landmarks/<Id>.luau. Move a top here = change it there and run it again."""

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

S = kit.Set("landmarks_b")
BUDGET = dict(tris=5000, res=1024)

# glacier colours come first: the ice helpers use them
SNOW, SNOW2 = "#F8FBFF", "#B4C8F4"
PALE, PALE2 = "#D4F1FF", "#86BCEE"
ICE, ICE2 = "#7FD6FF", "#2C74DC"
DEEP, DEEP2 = "#3B78DC", "#233A9C"
VIO, VIO2 = "#B48AFF", "#6638D2"
MINT, MINT2 = "#74F7CB", "#1BA3B4"
PINK, PINK2 = "#FF94DC", "#B046DC"
AURORA = ((MINT, MINT2), (VIO, VIO2), (PINK, PINK2))


# ---------------------------------------------------------------------- helpers
def _closed_tree(ob, plain=kit._tree):
    """Painted sheets are open and have no inside, so they must never hide what lies below them."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    shut = all(e.is_manifold for e in bm.edges)
    bm.free()
    return plain(ob) if shut else BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])


kit._tree = _closed_tree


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


def rock(m, seed, x, y, r, h, color, n=7, top=0.7, z=0.0, rough=0.16, sx=1.0, sy=1.0, **kw):
    """Chunky boulder: wobbly outline, widest a third of the way up."""
    p = pool(seed, n, r, rough, x, y, sx, sy)
    return loft(m, [(inset(p, r * 0.08), z), (p, z + h * 0.4), (inset(p, r * (1 - top)), z + h)], color, **kw)


snow_ = dict(tex="skin", c2=SNOW2, ts=1.2)


ice_ = dict(tex="crystal", c2=ICE2)


pale_ = dict(tex="crystal", c2=PALE2)


def hexa(w, x=0.0, y=0.0):
    """Six corners, points on the X axis, as wide as it is deep."""
    return [(x + a * w / 2, y + b * w / 2) for a, b in ((1, 0), (0.54, 0.97), (-0.54, 0.97), (-1, 0), (-0.54, -0.97), (0.54, -0.97))]


def shard(m, p, r, h, col, az=0.0, tilt=0.0, sides=6, sink=0.4, turn=0.0, belly=0.6):
    """Six-sided crystal growing out of p, leaning tilt degrees towards az."""
    d = Vector((math.sin(rad(tilt)) * math.cos(rad(az)), math.sin(rad(tilt)) * math.sin(rad(az)), math.cos(rad(tilt))))
    M = d.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(rad(turn), 4, "Z")
    e = tuple(math.degrees(q) for q in M.to_euler())
    c, c2 = col
    return m.lathe(Vector(p) - d * sink, [(r * 0.74, 0), (r, (h + sink) * belly), (0, h + sink)], c, rot=e, sides=sides, smooth=False, tex="crystal", c2=c2)


def kite(m, p, q, w, th, color, c2, up=(0, 0, 1), at=0.55, **kw):
    """Thick petal from p to q: eight faces."""
    p, q = Vector(p), Vector(q)
    d = (q - p).normalized()
    side = d.cross(Vector(up)).normalized()
    n = side.cross(d).normalized()
    c = p.lerp(q, at)
    bm = bmesh.new()
    v = [bm.verts.new(o) for o in (p, c + side * w / 2, q, c - side * w / 2, c + n * th / 2, c - n * th / 2)]
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        bm.faces.new((v[a], v[b], v[4]))
        bm.faces.new((v[b], v[a], v[5]))
    kw.setdefault("tex", "crystal")
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, c2=c2, smooth=False, **kw)


def flake(m, x, y, z, r, color=SNOW, w=0.16, turn=0.0, **kw):
    """Snowflake painted on a deck."""
    kw.setdefault("tex", "plain")
    for i in range(6):
        a = 60 * i + turn
        ribbon(m, [polar(0.0, a, x, y), polar(r, a, x, y)], [r * w, r * w], z, color, **kw)
        c = Vector(polar(r * 0.52, a, x, y))
        ribbon(m, [polar(r * 0.36, a + 48, *c), tuple(c - Vector(polar(r * 0.08, a))), polar(r * 0.36, a - 48, *c)], [r * w * 0.85] * 3, z + 0.004, color, **kw)
    return m


def drift(m, seed, r, h, n=11, x=0.0, y=0.0, sx=1.0, sy=1.0, color=SNOW):
    """Round snow mound under a prop."""
    p = pool(seed, n, r, 0.09, x, y, sx, sy)
    return loft(m, [(p, 0), (inset(p, r * 0.07), h * 0.6), (inset(p, r * 0.3), h)], color, **{**snow_, "smooth": True})


def sheet(m, polys, n, color, **kw):
    """Painted patches: polygons in space that all face n."""
    bm = bmesh.new()
    fs = [bm.faces.new([bm.verts.new(p) for p in q]) for q in polys]
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=fs)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    for f in me.polygons:
        if f.normal.dot(Vector(n)) < 0:
            f.flip()
    me.update()
    return m


def flats(m, polys, z, color, **kw):
    """Many patches of one colour on a deck."""
    return sheet(m, [[(x, y, z) for x, y in q] for q in polys], (0, 0, 1), color, **kw)


def facing(p, az, tilt=0.0):
    """Maps (u, v) to a wall at p that faces az: u to the right for someone looking at it, v up. tilt > 0 leans the top back."""
    c, s = math.cos(rad(az)), math.sin(rad(az))
    a, b = math.sin(rad(tilt)), math.cos(rad(tilt))
    n = Vector((c * b, s * b, a))
    return lambda u, v, o=0.0: tuple(Vector(p) + Vector((-s, c, 0)) * u + Vector((-c * a, -s * a, b)) * v + n * o), n


def sign(m, p, az, polys, color, tilt=0.0, lift=0.08, **kw):
    """Patches painted on a wall, drawn as (u, v)."""
    put, n = facing(p, az, tilt)
    return sheet(m, [[put(u, v, lift) for u, v in q] for q in polys], n, color, **kw)


def skin(m, rows, color, cap0=True, cap1=True, **kw):
    """Skin over closed rings of 3D points, same count in every ring. Caps are fans round their centre."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in row] for row in rows]
    n = len(vs[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    for row, use in ((vs[0], cap0), (vs[-1], cap1)):
        if use:
            c = bm.verts.new(sum((v.co for v in row), Vector()) / n)
            for i in range(n):
                bm.faces.new((row[i], row[(i + 1) % n], c))
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def star(n, r, k, x=0.0, y=0.0, turn=90.0):
    return [polar(r if i % 2 == 0 else r * k, turn + 180 * i / n, x, y) for i in range(2 * n)]


def frame(m, outer, inner, z, color, **kw):
    """Flat painted ring between two outlines."""
    n = len(outer)
    return flats(m, [[outer[i], outer[(i + 1) % n], inner[(i + 1) % n], inner[i]] for i in range(n)], z, color, **kw)


def pixels(m, rows, s, p, az, pal, tilt=0.0, lift=0.1):
    """Pixel picture on a wall, centred on p. One string per line, one letter per pixel. Equal runs merge."""
    h, w = len(rows), max(map(len, rows))
    out, runs = {}, {}
    for j, line in enumerate(list(rows) + [""]):
        new, i = {}, 0
        while i < len(line):
            k = i
            while k < len(line) and line[k] == line[i]:
                k += 1
            if line[i] in pal:
                new[(i, k, line[i])] = runs.get((i, k, line[i]), j)
            i = k
        for key, top in runs.items():
            if key not in new:
                out.setdefault(key[2], []).append([((u - w / 2) * s, (h / 2 - v) * s) for u, v in ((key[0], j), (key[1], j), (key[1], top), (key[0], top))])
        runs = new
    for c, polys in out.items():
        sign(m, p, az, polys, pal[c], tilt, lift, tex="glow")
    return m


def floor(fn):
    """Cuts a model level at the ground: the game places it by its lowest point."""

    def build(m):
        fn(m)
        for p in m.pieces.values():
            for q in p["parts"]:
                for v in q["ob"].data.vertices:
                    v.co.z = max(v.co.z, 0.0)

    build.__name__ = fn.__name__
    return build


def scatter(seed, n, w, d, x, y, gap):
    """n random spots in a rectangle, at least gap apart."""
    r, out = random.Random(seed), []
    for _ in range(4000):
        p = (x + r.uniform(-w / 2, w / 2), y + r.uniform(-d / 2, d / 2))
        if all(math.dist(p, q) >= gap for q in out):
            out.append(p)
            if len(out) == n:
                break
    return out


# ---------------------------------------------------------------------- Diner: a burger with a staircase of fries
@S.model(**BUDGET)
@floor
def LandmarkDiner(m):
    RED, RED2, CREAM, CREAM2, TEAL, TEAL2 = "#E8362B", "#A3103F", "#FFF0CC", "#F8D3A0", "#2FB8AA", "#17789A"
    MUST, MUST2, BUN, BUN2 = "#FFC726", "#F0801C", "#F2A548", "#C4652A"
    FRY, FRY2, CHROME, CHROME2 = "#FFCB3C", "#F29A24", "#D6DFEC", "#7F93C4"
    m.piece("Body")
    # chequered paper under everything
    paper = octo(43.6, 4)
    loft(m, [(paper, 0), (inset(paper, 0.1), 0.24)], CREAM, tex="cloth", c2=CREAM2, ts=3)
    p = 5.2
    flats(m, [rect(p, p, (i + 0.5) * p, (j + 0.5) * p) for i in range(-4, 4) for j in range(-4, 4) if (i + j) % 2 and abs(i + 0.5) + abs(j + 0.5) < 7], 0.3, TEAL, tex="cloth", c2=TEAL2, ts=3)

    with moved(m, (4, -5, 0)):  # the burger
        m.lathe((0, 0, 0), [(11.6, 0), (13.4, 1.4), (13.9, 4.0), (13.3, 5.6)], BUN, sides=20, smooth=False, tex="skin", c2=BUN2, ts=2)
        m.lathe((0, 0, 0), [(13.5, 5.2), (13.7, 6.2)], "#FFF0C8", sides=20, smooth=False, tex="skin", c2="#F2C070", ts=3)
        n = 40  # lettuce frill
        wob = [1.5 * math.sin(i * math.pi / 2) + 0.5 * math.sin(i * 1.9) for i in range(n)]
        ring = lambda r, z, k=0.0, kr=0.0: [(*polar(r + kr * math.cos(i * math.pi / 2), 9 * i), z + k * wob[i]) for i in range(n)]
        skin(m, [ring(12, 5.6), ring(15.4, 5.6, 0.7, 0.7), ring(15.6, 6.2, 0.7, 0.7), ring(12, 7.3)], "#86D83E", tex="leaf", c2="#3C9E3C", ts=2.5)
        m.lathe((0, 0, 0), [(13.2, 6.6), (14.3, 7.6), (14.2, 9.4), (13.2, 10.2)], "#8E4A2C", sides=20, smooth=False, tex="stone", c2="#5E2A20", ts=3)
        rows = []  # cheese whose corners melt down
        for lift, half in ((0.0, 11.4), (0.8, 11.4)):
            row = []
            for s in range(4):
                for t in (-1, -0.5, 0, 0.5):
                    x, y = turned([(half * t, -half)], 90 * s + 22)[0]
                    row.append((x, y, 10.1 + lift - 1.15 * max(0, math.hypot(x, y) - 13.2)))
            rows.append(row)
        skin(m, rows, MUST, tex="skin", c2=MUST2, ts=2)
        for i in range(7):  # tomato slices peeping out
            a = 360 / 7 * i + 12
            m.lathe((*polar(9.6, a), 11.35), [(4.7, -0.55), (4.7, 0.55)], RED, rot=(0, 0, a), sides=10, smooth=False, tex="skin", c2=RED2, ts=3)
        m.lathe((0, 0, 0), [(12.4, 11.6), (14.1, 12.6), (14.4, 14.6), (13.8, 17.4), (12.6, 19.8), (11.4, 21.4), (10.7, 22.0)], BUN, sides=20, smooth=False, tex="skin", c2=BUN2, ts=2)
        m.lathe((0, 0, 0), [(10.5, 21.8), (10.4, 22.06)], "#FFC670", sides=20, smooth=False, tex="skin", c2="#F0A048", ts=2.5)
        seeds = scatter(5, 15, 15, 15, 0, 0, 3.4)
        flats(m, [turned([(-0.75, 0), (-0.3, -0.42), (0.35, -0.42), (0.85, 0), (0.35, 0.42), (-0.3, 0.42)], 67 * i, *q) for i, q in enumerate(seeds)], 22.12, "#FFF4D4", tex="plain")
        for i in range(22):  # seeds on the slope
            a = 360 / 22 * i + (i % 3) * 4
            r, z, t = ((12.1, 20.5, 48), (13.3, 18.6, 62), (14.2, 16.1, 76))[i % 3]
            m.lathe((*polar(r, a), z), [(0.62, -0.25), (0.5, 0.18), (0, 0.32)], "#FFF4D4", rot=(0, t, a), sides=5, smooth=False, tex="plain")
        # olive on a stick with a flag, behind the standing spot
        q = polar(9.4, -82)
        m.tube([(*q, 20), (*q, 26)], [0.28, 0.28], "#E8C080", sides=5, curve=False, tex="wood")
        m.ball((*q, 22.7), (1.3, 1.3, 1.1), "#9CCF3E", detail=1, c2="#4E8A2E")
        m.plate((q[0], q[1], 0), [(0, 23.9), (3.6, 24.95), (0, 26)], 0.3, RED, tex="cloth", c2=RED2)

    # fries: three thick ones make the stairs, thin ones fill the carton
    def fry(x, y, z, w=8.4, turn=0.0, lean=0.0, c=FRY):
        if w < 6:
            return chunk(m, turned(octo(w, w * 0.1), turn, x, y), 0, z, c, ch=0.25, drop=0.35, tex="skin", c2=FRY2, ts=2.4)
        # a step is a bundle of four fries, cut level
        chunk(m, turned(rect(w - 0.6, w - 0.6), turn, x, y), 0, z - 0.07, FRY2, ch=0.1, drop=0.1, tex="plain")
        for i, (a, b) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
            k = w / 4
            o = turned(octo(w / 2 - 0.12, 0.3, x=a * k, y=b * k), turn, x, y)
            chunk(m, o, 0, z, (c, "#FFD65C")[i % 2], ch=0.18, drop=0.25, tex="skin", c2=FRY2, ts=2.4)
            flats(m, [turned(octo(w / 2 - 1.0, 0.3, x=a * k, y=b * k), turn, x, y)], z + 0.06, ("#FFEDB0", "#FFE79A")[i % 2], tex="skin", c2="#FFD05A", ts=3)

    fry(-15.6, 16.2, 6.0, turn=5)
    fry(-16.8, 6.4, 12.0, turn=-3)
    fry(-13.6, -3.2, 17.2, turn=4)
    carton = [(-21.6, 1.0), (-19.2, -8.6), (-9.4, -8.6), (-8.4, 1.6), (-11.6, 11.6), (-21.4, 11.6)]
    loft(m, [(inset(carton, 0.9), 0), (carton, 8.2), (inset(carton, 0.5), 8.4)], RED, tex="cloth", c2=RED2, ts=3)
    for (a, b), k in zip(zip(carton, carton[1:] + carton[:1]), (3, 3, 0, 0, 3, 3)):
        a, b = Vector(a), Vector(b)
        e = b - a
        az = math.degrees(math.atan2(-e.x, e.y))
        mid = (a + b) / 2 - Vector((math.cos(rad(az)), math.sin(rad(az)))) * 0.45
        w = e.length / (2 * k + 1) if k else 0
        if k:
            sign(m, (*mid, 0.2), az, [[((i - k / 2 + 0.25) * 2 * w * 0.94 - w * 0.45, 0), ((i - k / 2 + 0.25) * 2 * w * 0.94 + w * 0.45, 0), ((i - k / 2 + 0.25) * 2 * w + w * 0.5, 7.8), ((i - k / 2 + 0.25) * 2 * w - w * 0.5, 7.8)] for i in range(k)], CREAM, tilt=-6, lift=0.12, tex="cloth", c2=CREAM2, ts=3)
    for x, y, z, w, t in ((-20.6, -0.6, 14.6, 2.2, 12), (-20.1, -4.2, 17.2, 2.3, 30), (-18.9, -7.2, 13.4, 2.1, 5), (-14.6, -8.0, 14.8, 2.1, 20), (-10.9, -8.3, 12.6, 2.0, 0), (-20.8, 3.0, 11.0, 2.0, -8), (-11.4, 2.2, 10.4, 2.2, 15), (-20.6, 10.4, 9.8, 1.9, 10), (-12.2, 10.6, 9.4, 1.9, -12)):
        fry(x, y, z, w, t)

    # pickles, the low step in front
    for z, c, t in ((0.24, "#78B83A", 0), (2.9, "#86C642", 15)):
        m.lathe((3.6, 16, z), [(5.7, 0), (6.1, 0.5), (6.1, 2.2), (5.7, 2.65)], c, rot=(0, 0, t), sides=14, smooth=False, tex="skin", c2="#3E8230", ts=3)
    m.lathe((3.6, 16, 5.3), [(5.5, 0), (5.4, 0.25)], "#C8EC7C", sides=14, rot=(0, 0, 15), smooth=False, tex="skin", c2="#98CC54", ts=3)
    flats(m, [turned([(0.9, -0.3), (2.6, -0.5), (3.2, 0), (2.6, 0.5), (0.9, 0.3)], 60 * i, 3.6, 16) for i in range(6)], 5.62, "#EEF9B8", tex="plain")

    # soda with a flat lid
    with moved(m, (15.6, 11.4, 0)):
        prof = [(4.5, 0.2), (5.9, 11.4)]
        m.lathe((0, 0, 0), prof, CREAM, sides=16, smooth=False, tex="cloth", c2=CREAM2, ts=3)
        for i in range(0, 16, 2):
            put = lambda r, a, z: (*polar(r + 0.07, a), z)
            sheet(m, [[put(4.52, 22.5 * i, 0.4), put(4.52, 22.5 * (i + 1), 0.4), put(5.85, 22.5 * (i + 1), 11), put(5.85, 22.5 * i, 11)]], (*polar(1, 22.5 * i + 11), 0), RED, tex="cloth", c2=RED2, ts=3)
        m.lathe((0, 0, 0), [(6.2, 11.2), (6.35, 12.4), (6.1, 13.0)], TEAL, sides=16, smooth=False, tex="skin", c2=TEAL2, ts=2)
        frame(m, ngon(16, 5.7), ngon(16, 5.1), 13.06, CREAM, tex="plain")
        flats(m, [star(5, 3.4, 0.45)], 13.06, MUST, tex="plain")
        q = polar(5.0, 0)
        m.tube([(*q, 12.5), (q[0], 0, 18.5), (q[0] + 1.0, 0, 20.4)], [0.5, 0.5, 0.5], RED, sides=6, curve=False, smooth=False, tex="stripes", c2=CREAM, ts=4)


# ---------------------------------------------------------------------- Bone: walk a dinosaur from snout to tail
@S.model(**BUDGET)
@floor
def LandmarkBone(m):
    BONE, BONE2, SLAB, SLAB2 = "#F6EACB", "#C79468", "#F2E2C4", "#C08A70"
    ROCK, ROCK2, CLAY, CLAY2, OCHRE, OCHRE2 = "#A84E38", "#6E2B34", "#CC6E40", "#93392F", "#E8A25A", "#BE5C36"
    AMBER, AMBER2, LIME, LIME2, DARK = "#FFB02E", "#D9581E", "#A6DB3C", "#3F8E3E", "#4A1F2A"
    bone = dict(tex="bone", c2=BONE2, ts=2.2)
    m.piece("Body")

    def strata(seed, x, y, r, h, n=9):
        """Rock pedestal in bands."""
        bands = [(ROCK, ROCK2), (CLAY, CLAY2), (OCHRE, OCHRE2), (CLAY, CLAY2)]
        k = max(2, round(h / 4))
        z, big = 0.0, pool(seed, n, 1.0, 0.07)
        for i in range(k):
            t = h / k
            f = r * (1.22 - 0.24 * (i + 0.5) / k) * (1.04 if i % 2 == 0 else 0.93)
            o = [(x + a * f, y + b * f) for a, b in big]
            c, c2 = bands[i % 4]
            loft(m, [(o, z - 0.3 if i else 0), (inset(o, 0.35), z + t)], c, tex="stone", c2=c2, ts=2.4)
            z += t

    def vertebra(x, y, z, turn, w=9.2, seed=1, wing=True, mark=None):
        """Flat bone slab with a pale walking plate, on its rock."""
        strata(seed, x, y, w * 0.56, z - 2.0)
        o = octo(w, w * 0.14, x=x, y=y)
        loft(m, [(inset(o, 1.3), z - 2.6), (o, z - 1.4), (o, z - 0.35), (inset(o, 0.35), z)], BONE, **bone)
        flats(m, [inset(o, 0.95)], z + 0.06, "#C9805A", tex="stone", c2=CLAY2, ts=3)
        flats(m, [inset(o, 1.25)], z + 0.1, SLAB, tex="stone", c2=SLAB2, ts=3)
        if mark:
            flats(m, [turned(q, turn, x, y) for q in mark[0]], z + 0.14, mark[1], tex="plain")
        if wing:  # side processes
            for s in (-1, 1):
                a = turn + 90 * s
                p, q = Vector((*polar(w * 0.36, a, x, y), z - 1.3)), Vector((*polar(w * 0.7, a, x, y), z - 1.0))
                kite(m, p, q, 3.4, 1.5, BONE, BONE2, tex="bone", ts=2.2, at=0.6)

    toe = [(-0.5, -1.9), (0.5, -1.9), (1.7, 1.6), (0.65, 0.4), (0, 2.5), (-0.65, 0.4), (-1.7, 1.6)]
    path = [((14.6, -3.4, 18.4), 70, 3), ((6.0, -11.4, 24.0), 12, 4), ((-6.0, -11.0, 17.6), -10, 5), ((-15.6, -3.0, 11.2), -72, 6), ((-15.8, 7.8, 5.4), -95, 7)]
    for (p, t, s) in path:
        vertebra(*p, t, seed=s, wing=s != 7, mark=([toe], AMBER if s != 4 else LIME))
    # neck and tail bones join the plates from below, so nothing crosses a top
    line = [((12.4, 6.2, 13.1), 7.3)] + [(p, 5.9) for p, _, _ in path]
    for (p, rp), (q, rq) in zip(line, line[1:]):
        (hi_, rh), (lo_, rl) = ((p, rp), (q, rq)) if p[2] > q[2] else ((q, rq), (p, rp))
        d = (Vector(lo_[:2]) - Vector(hi_[:2])).normalized()
        a, b = Vector(hi_[:2]) + d * 3.2, Vector(lo_[:2]) - d * rl
        a, b = Vector((*a, hi_[2] - 2.0)), Vector((*b, lo_[2] - 1.6))
        m.tube([a, b], [1.7, 1.5], BONE, sides=7, curve=False, smooth=False, **bone)
        for t in (0.3, 0.72):
            m.ball(a.lerp(b, t), (2.1, 2.1, 1.0), BONE, detail=1, smooth=False, **bone)
    m.tube([(-15.6, 12.6, 2.6), (-14.0, 15.4, 2.0), (-8.0, 18.2, 1.2), (-2.6, 17.4, 0.9)], [1.4, 1.2, 0.8, 0.1], BONE, sides=7, smooth=False, **bone)
    for x, y, z, r in ((-15.4, 13.4, 2.2, 1.9), (-12.4, 16.4, 1.7, 1.6), (-9.0, 18.0, 1.2, 1.3), (-6.0, 18.2, 1.0, 1.0)):
        m.lathe((x, y, 0), [(r * 1.1, 0), (r, z + r * 0.4), (r * 0.5, z + r * 1.0)], BONE, sides=6, smooth=False, **bone)
    # belly rock between the shoulders and the hips
    strata(21, 0.2, -10.4, 6.0, 13.5)
    strata(22, 11.6, -8.0, 4.6, 14.5)
    strata(23, -11.4, -8.2, 4.8, 9.5)

    def rib(x, y, z, az, out, h, r=1.05):
        d = Vector((math.cos(rad(az)), math.sin(rad(az)), 0))
        b = Vector((x, y, 0))
        pts = [b + d * 1.0 + Vector((0, 0, z)), b + d * out * 0.62 + Vector((0, 0, z + 0.2)), b + d * out + Vector((0, 0, z * 0.62)), b + d * out * 0.98 + Vector((0, 0, z * 0.28)), b + d * out * 0.7 + Vector((0, 0, h))]
        m.tube(pts, [r, r * 1.15, r * 1.05, r * 0.85, 0.12], BONE, sides=5, smooth=False, **bone)

    for x, y, z, az, out in ((8.4, -9.8, 19.6, 92, 9.6), (5.4, -10.8, 20.4, 90, 13.4), (0.8, -11.2, 18.8, 92, 13.4), (-3.4, -11.0, 15.4, 98, 12.4), (-7.8, -11.0, 13.6, 97, 11.4),
                             (9.8, -9.8, 19.4, -58, 11.2), (4.6, -11.6, 20.0, -88, 9.3), (-0.6, -11.6, 17.6, -92, 9.3), (-6.0, -11.4, 14.2, -100, 9.3)):
        rib(x, y, z, az, out, 0.3)

    # the skull, chin on the ground, looking at whoever arrives
    with moved(m, (12.4, 0, 0)):
        jaw = [(-3.6, 6), (3.6, 6), (4.6, 13), (4.2, 20.2), (2.6, 21.9), (-2.6, 21.9), (-4.2, 20.2), (-4.6, 13)]
        loft(m, [(inset(jaw, 0.3), 0), (jaw, 0.6), (inset(jaw, 0.2), 2.3)], BONE, **bone)
        loft(m, [(inset(jaw, 1.0), 2.0), (inset(jaw, 1.1), 3.6)], DARK, tex="plain")
        for i in range(5):  # teeth
            for s in (-1, 1):
                y = 11.6 + 2.2 * i
                m.lathe((s * (4.35 - 0.12 * i), y, 3.9), [(0.66, 0), (0, -2.0)], "#FFFBEA", sides=4, smooth=False, tex="bone", c2="#E8C89A")
        for x in (-2.2, 0, 2.2):
            m.lathe((x, 21.4, 3.9), [(0.66, 0), (0, -2.0)], "#FFFBEA", sides=4, smooth=False, tex="bone", c2="#E8C89A")
        snout = [(-4.7, 9), (4.7, 9), (5.0, 16), (4.8, 20.9), (3.8, 22), (-3.8, 22), (-4.8, 20.9), (-5.0, 16)]
        loft(m, [(inset(snout, 0.5), 3.3), (snout, 4.0), (snout, 5.4), (inset(snout, 0.7), 6.3)], BONE, **bone)
        flats(m, [turned([(-0.55, -0.9), (0.55, -0.7), (0.6, 0.7), (-0.3, 0.9)], s * 14, s * 1.7, 19.6) for s in (-1, 1)], 6.4, DARK, tex="plain")
        flats(m, [[(-0.35, 13.4), (0.35, 13.4), (0.2, 18.6), (-0.2, 18.6)]], 6.4, "#DDB98E", tex="plain")
        o = lambda w, d, y: [(a, b + y) for a, b in octo(w, 2.2, d)]
        loft(m, [(o(7.6, 8, 5.4), 0), (o(9.2, 9.4, 5.8), 3), (o(12.6, 11.6, 6.0), 7), (o(12.8, 11.8, 6.2), 10.6), (o(11.2, 10.6, 6.2), 12.7), (o(10.2, 9.8, 6.2), 13.1)], BONE, **bone)
        flats(m, [o(9.0, 8.8, 6.2)], 13.18, "#C9805A", tex="stone", c2=CLAY2, ts=3)
        flats(m, [o(8.4, 8.2, 6.2)], 13.22, SLAB, tex="stone", c2=SLAB2, ts=3)
        flats(m, [turned(toe, 0, 0, 6.2)], 13.26, AMBER, tex="plain")
        for s in (-1, 1):  # eye sockets with a friendly glow
            hoop(m, [(ngon(9, 1.9), -0.6), (ngon(9, 2.7), -0.4), (ngon(9, 2.5), 0.7), (ngon(9, 1.9), 0.5)], BONE, loc=(s * 3.1, 11.7, 9.2), rot=(-80, 0, s * -18), **bone)
            m.lathe((s * 3.1, 11.7, 9.2), [(2.1, -0.4), (2.1, 0.1)], DARK, rot=(-80, 0, s * -18), sides=9, smooth=False, tex="plain")
            m.lathe((s * 3.0, 11.95, 9.3), [(1.0, -0.2), (0.7, 0.3)], AMBER, rot=(-80, 0, s * -18), sides=7, smooth=False, tex="glow")
            kite(m, (s * 5.4, 4.4, 9.0), (s * 9.2, 0.4, 12.6), 3.0, 1.6, BONE, BONE2, tex="bone", ts=2.2)
        for i in range(6):  # flower behind the ear
            kite(m, (6.2, 9.4, 12.3), (*polar(2.0, 60 * i, 6.4, 9.4), 12.7 + 0.8 * math.cos(rad(60 * i))), 1.6, 0.4, "#FF7BA8", "#C93A7C")
        m.lathe((6.3, 9.4, 12.4), [(0.7, 0), (0.5, 0.6)], AMBER, sides=6, smooth=False, tex="glow")
    # legs folded beside the body
    for (a, b, c), t in ((((-6, -6.4, 13.4), (-3.6, 1.2, 9.0), (-6.0, 4.6, 1.2)), 95), (((13.8, -6.6, 13), (19.2, -9.6, 7.5), (18.4, -14.4, 1.2)), -80)):
        m.tube([a, b], [1.6, 1.3], BONE, sides=6, curve=False, smooth=False, **bone)
        m.tube([b, c], [1.5, 1.1], BONE, sides=6, curve=False, smooth=False, **bone)
        m.ball(b, 1.9, BONE, detail=1, smooth=False, **bone)
        for k in (-32, 0, 32):
            q = Vector(c)
            kite(m, q, q + Vector((*polar(4.4, t + k), -0.7)), 1.7, 1.4, BONE, BONE2, tex="bone", ts=2)
    for i, (x, y, r, h) in enumerate(((3.4, 12.6, 1.9, 1.9), (20.0, 2.0, 1.7, 2.2), (-19.8, 13.0, 1.6, 1.6), (-2.6, 10.8, 1.3, 1.2))):
        rock(m, i + 3, x, y, r, h, (ROCK, OCHRE)[i % 2], tex="stone", c2=(ROCK2, OCHRE2)[i % 2], ts=3)
    for x, y in ((5.6, 13.4), (-20.6, 1.6), (19.6, 4.6), (-10.4, 12.6)):
        for k in range(5):
            kite(m, (x, y, 0), (*polar(1.7, 72 * k + x, x, y), 2.6 + (k % 2)), 0.9, 0.35, LIME, LIME2, up=(math.cos(k), math.sin(k), 0.3))


# ---------------------------------------------------------------------- Glacier: frozen castle with an ice slide
@S.model(**BUDGET)
@floor
def LandmarkGlacier(m):
    m.piece("Body")
    snow3 = dict(tex="skin", c2=SNOW2, ts=2.5)

    def tower(x, y, w, z, cols, body=(ICE, ICE2), seed=0, crown=True):
        with moved(m, (x, y, 0)):
            loft(m, [(hexa(w * 1.16), 0), (hexa(w * 1.12), 0.9), (hexa(w * 0.94), 1.9)], SNOW, **snow3)
            loft(m, [(hexa(w * 0.88), 0.5), (hexa(w * 0.8), z - 3.4), (hexa(w * 0.96), z - 0.8)], body[0], tex="crystal", c2=body[1], ts=2)
            if z > 12:  # bands of frost
                for k in range(1, int(z / 8) + 1):
                    b = z * k / (int(z / 8) + 1.6)
                    loft(m, [(hexa(w * 0.885), b), (hexa(w * 0.93), b + 0.3), (hexa(w * 0.93), b + 0.9), (hexa(w * 0.87), b + 1.2)], SNOW, **snow3)
            o, f, c = hexa(w), hexa(w * 0.84), hexa(w * 0.42)
            rim(m, o, f, z - 1.1, z, SNOW, ch=0.28, **snow3)
            chunk(m, inset(f, -0.1), z - 1.0, z - 0.1, DEEP, ch=0.05, tex="crystal", c2=DEEP2)
            for i in range(6):
                j = (i + 1) % 6
                chunk(m, inset(ccw([f[i], f[j], c[j], c[i]]), 0.09), z - 0.5, z, (PALE, "#E6F8FF")[i % 2], ch=0.12, tex="crystal", c2=PALE2, ts=2)
            chunk(m, inset(c, 0.08), z - 0.5, z, cols[0], ch=0.12, tex="crystal", c2=cols[1], ts=2)
            flake(m, 0, 0, z + 0.06, w * 0.165, turn=30)
            for i in range(6):  # icicles and windows
                p, q = Vector(o[i]) * 0.97, Vector(o[(i + 1) % 6]) * 0.97
                for t, h in ((0.22, 1.6), (0.5, 2.3), (0.78, 1.4)):
                    e = p.lerp(q, t)
                    m.lathe((e.x, e.y, z - 0.9), [(0.4, 0), (0, -h)], "#C8F2FF", sides=4, smooth=False, tex="crystal", c2=ICE2)
                if z > 12 and i in (0, 1, 2, 5):
                    mid, az = (p + q) / 2, 30 + 60 * i
                    r = mid.length * 0.845
                    win = [(-0.9, 0), (0.9, 0), (0.9, 2.4), (0, 3.7), (-0.9, 2.4)]
                    h = z * 0.58 if i % 2 else z * 0.4
                    sign(m, (*polar(r, az), h), az, [inset(ccw(win), -0.35)], SNOW, tilt=1.5, lift=0.16, tex="plain")
                    sign(m, (*polar(r, az), h), az, [win], (MINT, "#FFE9A8")[i % 2], tilt=1.5, lift=0.24, tex="glow")

    for w, x, y, z in ((13.6, -0.6, -11.6, 24.0), (12.4, -14.4, -3.6, 15.6)):  # crystal crowns lean away from the decks
        for i, c in enumerate(hexa(w)):
            if z < 20 and i in (0, 5):
                continue
            az = math.degrees(math.atan2(c[1], c[0]))
            for k, (da, h, rr) in enumerate(((0, 3.8 if z > 20 else 3.0, 0.95), (9, 2.0, 0.6), (-9, 2.3, 0.6))):
                shard(m, (*polar(w * 0.475, az + da, x, y), z - 0.9), rr, h, AURORA[(i + k) % 3], az=az + da * 3, tilt=16 + abs(da), sides=6 if k == 0 else 5, sink=0.8)
    # two giant crystals hold up the sky behind the keep
    for x, y, r, h, c, t, az in ((-8.6, -18.2, 2.8, 25, (VIO, VIO2), 4, 200), (7.4, -18.4, 2.6, 22, (PINK, PINK2), 5, -20), (0.0, -20.4, 1.7, 17, (MINT, MINT2), 3, -90), (-13.0, -16.6, 2.0, 14, (MINT, MINT2), 12, 210), (12.6, -17.6, 2.0, 15, (ICE, ICE2), 9, -30)):
        shard(m, (x, y, 0.4), r, h, c, az=az, tilt=t, belly=0.76, turn=x * 7)
    tower(-0.6, -11.6, 13.6, 24.0, (PINK, PINK2))
    tower(-14.4, -3.6, 12.4, 15.6, (VIO, VIO2), body=("#8EC4FF", "#3A62D6"))
    tower(14.2, -7.0, 12.0, 16.6, (MINT, MINT2), body=("#8EC4FF", "#3A62D6"))
    tower(-14.6, 13.4, 11.2, 6.6, (MINT, MINT2))
    # snow court joins the towers
    court = [(-13, -12), (13, -12), (12, 4), (9, 7), (-9, 7), (-14, 3)]
    loft(m, [(court, 0), (inset(court, 0.5), 5.6), (inset(court, 1.6), 6.2)], DEEP, tex="stone", c2=DEEP2, ts=3)
    loft(m, [(inset(court, 0.7), 5.9), (inset(court, 1.6), 6.7)], SNOW, **snow3)
    for i, x in enumerate((-4.6, 0.4, 5.4)):  # paved with ice
        flats(m, [rect(4.6, 7.4, x, -0.1)], 6.76, (PALE, "#C9F7EA", "#E6F8FF")[i], tex="crystal", c2=(PALE2, MINT2, PALE2)[i], ts=2)
    flake(m, 0.4, -0.1, 6.82, 1.8, turn=30)
    # gatehouse
    g = [(x - 0.6, y + 8.6) for x, y in octo(16.4, 1.4, 9.4)]
    loft(m, [(inset(g, -0.8), 0), (inset(g, -0.5), 0.9), (inset(g, 0.4), 1.7)], SNOW, **snow3)
    loft(m, [(inset(g, 0.7), 0.5), (inset(g, 0.9), 6.4), (inset(g, 0.1), 7.4)], ICE, tex="brick", c2=ICE2, ts=2)
    rim(m, g, inset(g, 1.1), 7.0, 8.0, SNOW, ch=0.26, **snow3)
    chunk(m, inset(g, 1.0), 7.0, 7.9, DEEP, ch=0.05, tex="crystal", c2=DEEP2)
    for i in range(3):
        chunk(m, rect(4.5, 7.0, -0.6 + (i - 1) * 4.7, 8.6), 7.5, 8.0, (PALE, "#DCCBFF", "#E6F8FF")[i], ch=0.12, tex="crystal", c2=(PALE2, VIO, PALE2)[i], ts=2)
    flake(m, -0.6, 8.6, 8.06, 1.9, turn=30)
    arch = lambda k: [(-2.9 * k, 0), (2.9 * k, 0), (2.9 * k, 2.9 + 0.4 * k), (1.8 * k, 4.4 + 0.9 * k), (0, 5.0 + 1.2 * k), (-1.8 * k, 4.4 + 0.9 * k), (-2.9 * k, 2.9 + 0.4 * k)]
    gate = (-0.6, 12.55, 0.4)
    sign(m, gate, 90, [arch(1.2)], SNOW, lift=0.5, tex="skin", c2=SNOW2)
    sign(m, gate, 90, [arch(1.0)], "#2A3FA8", lift=0.6, tex="glow")
    sign(m, gate, 90, [[(x - 0.22, 0), (x + 0.22, 0), (x + 0.22, 5.4 - abs(x) * 0.7), (x - 0.22, 5.4 - abs(x) * 0.7)] for x in (-2, -0.7, 0.7, 2)] + [[(-2.8, z), (2.8, z), (2.8, z + 0.4), (-2.8, z + 0.4)] for z in (1.5, 3.2)], MINT, lift=0.7, tex="glow")
    # the slide: from the right tower to the snow in front
    a, b = Vector((-1.0, 16.4)), Vector((20.6, 0.35))  # (y, z)
    k = lambda y: a.y + (b.y - a.y) * (y - a.x) / (b.x - a.x)
    m.plate((14.2, 0, 0), [(-3, 0), (b.x, 0), (b.x, b.y - 0.15), (a.x, a.y - 0.15), (-3, a.y - 0.15)], 6.2, DEEP, rot=(0, 0, 90), tex="crystal", c2=DEEP2, ts=2)
    n = (0, 0.6, 0.8)
    q = [(-0.8 + 4.28 * i) for i in range(6)]
    for i in range(5):
        sheet(m, [[(11.3, q[i], k(q[i])), (17.1, q[i], k(q[i])), (17.1, q[i + 1], k(q[i + 1])), (11.3, q[i + 1], k(q[i + 1]))]], n, ("#BFF6F4", "#9BE6FA")[i % 2], tex="crystal", c2="#58C4F0", ts=2)
        y = q[i] + 1.6
        sheet(m, [[(14.2, y + 2.0, k(y + 2.0) + 0.07), (14.2 + s * 1.9, y + 0.6, k(y + 0.6) + 0.07), (14.2 + s * 1.9, y - 0.5, k(y - 0.5) + 0.07), (14.2, y + 0.9, k(y + 0.9) + 0.07)] for s in (-1, 1)], n, VIO, tex="glow")
    for s in (-1, 1):
        m.plate((14.2 + s * 3.35, 0, 0), [(-1.5, 0), (21.2, 0), (21.2, 1.2), (20.4, 1.9), (-0.6, 17.5), (-1.5, 17.5)], 1.1, SNOW, rot=(0, 0, 90), tex="skin", c2=SNOW2, ts=2.5)
        shard(m, (14.2 + s * 3.5, 20.4, 0.8), 1.0, 3.8, AURORA[(s + 1) // 2 * 2], az=90 - 50 * s, tilt=10)
    # crystals grow out of the drifts
    for i, (x, y, r, h, az, t) in enumerate(((-19.0, 4.8, 1.3, 6.4, 170, 14), (-19.6, 7.4, 0.8, 3.6, 150, 20), (-7.0, 15.6, 0.9, 3.4, 120, 14), (6.6, 15.4, 1.1, 4.4, 60, 12), (8.8, 13.4, 0.7, 2.8, 20, 20), (-19.4, -10.8, 1.3, 7.5, 200, 10), (19.2, -14.0, 1.4, 8.6, -30, 10), (20.0, 2.4, 1.0, 5.0, 20, 12), (-18.0, 20.0, 0.8, 3.0, 120, 18), (-8.6, 19.4, 0.9, 3.4, 70, 18))):
        shard(m, (x, y, 0.2), r, h, (AURORA + ((ICE, ICE2),))[i % 4], az=az, tilt=t, sides=6 if r > 1 else 5, turn=13 * i)
        loft(m, [(pool(i, 8, r * 2.1, 0.12, x, y), 0), (pool(i, 8, r * 1.2, 0.12, x, y), 0.8)], SNOW, **snow3)
    for x, y, az in ((-9.4, 10.0, 90), (8.2, 10.0, 90)):  # banners
        sign(m, (x * 0.62, 12.5, 2.0), az, [[(-0.9, 1.2), (0, 0), (0.9, 1.2), (0.9, 4.8), (-0.9, 4.8)]], PINK, lift=0.35, tex="cloth", c2=PINK2, ts=3)


# ---------------------------------------------------------------------- Molten: volcano with basalt ledges and lava spouts
@S.model(**BUDGET)
@floor
def LandmarkMolten(m):
    ASH, ASH2, STONE, STONE2, COAL, COAL2 = "#CDD1DE", "#6C84C0", "#7A8098", "#3D4668", "#5C5A6A", "#332F42"
    IRON, IRON2, GOLD, GOLD2, CRIM, CRIM2 = "#66789A", "#2F4470", "#FFC52E", "#D9661A", "#D8233F", "#7E0F45"
    LAVA, YEL = "#FF7A1C", "#FFE35A"
    hot = dict(tex="lava", c2=YEL, ts=2.6)
    m.piece("Body")
    # lava lake around the foot
    lake = pool(4, 22, 20.6, 0.05)
    loft(m, [(lake, 0), (inset(lake, 0.5), 0.28)], COAL, tex="stone", c2=COAL2, ts=3)
    r = random.Random(8)
    n = 24
    flows = (3, 4, 9, 13, 14, 19, 20)  # which of the 24 faces carry lava
    wob = [r.uniform(-0.06, 0.06) - (0.07 if i in flows or i - 1 in flows else 0) for i in range(n)]
    prof = [(17.4, 0), (12.8, 2.6), (10.8, 7.4), (9.4, 12.6), (8.2, 17.6), (7.7, 21.4), (8.3, 23.6), (7.2, 24.2), (6.4, 23.2)]
    ring = lambda q, z, k: [(*polar(q * (1 + wob[i] * k), 15 * i), z + (r.uniform(-0.5, 0.5) if 0 < z < 20 else 0)) for i in range(n)]
    rows = [ring(q, z, 1 if z < 22 else 0.4) for q, z in prof]
    skin(m, rows, "#6A5560", tex="stone", c2="#3E2A3C", ts=2.6)
    glow = [[tuple(Vector((p[0], p[1], 0)) * (1 + 0.24 / Vector((p[0], p[1])).length) + Vector((0, 0, p[2] + 0.12))) for p in row] for row in rows]
    for i in flows:
        for a, b in zip(glow[:7], glow[1:8]):
            j = (i + 1) % n
            sheet(m, [[a[i], a[j], b[j], b[i]]], (*polar(1, 15 * i + 7), 0.3), LAVA, **hot)
    frame(m, ngon(24, 7.2), ngon(24, 4.0), 23.5, LAVA, **hot)
    for i, a in enumerate((52, 67, 142, 202, 210, 292, 300)):  # the flows end in puddles
        loft(m, [(pool(i, 9, 3.0, 0.14, *polar(18.4, a)), 0.1), (pool(i, 9, 2.7, 0.14, *polar(18.4, a)), 0.5)], LAVA, **hot)

    def hexplate(x, y, z, w, turn, heart):
        """Basalt column cut flat, with the ash plates and iron rim of this world."""
        o = octo(w, w * 0.16, x=x, y=y)
        loft(m, [(inset(o, 0.5), 0), (inset(o, 0.7), z - 1.6)], COAL, tex="stone", c2=COAL2, ts=2.4)
        loft(m, [(inset(o, 0.9), z - 2.2), (o, z - 1.1), (o, z - 0.3), (inset(o, 0.3), z)], IRON, tex="metal", c2=IRON2, ts=2)
        f, c = inset(o, 0.85), octo(w * 0.4, w * 0.11, x=x, y=y)
        for i in range(8):
            j = (i + 1) % 8
            flats(m, [inset(ccw([f[i], f[j], c[j], c[i]]), 0.1)], z + 0.08, (ASH, "#DCDFE8")[i % 2], tex="stone", c2=ASH2, ts=3.4)
        flats(m, [c], z + 0.08, heart[0], tex="skin", c2=heart[1])
        flats(m, [star(6, w * 0.15, 0.5, x, y, turn)], z + 0.12, GOLD, tex="plain")
        for i in range(0, 8, 2):  # glowing cracks up the column
            a = Vector(inset(o, 0.6)[i])
            b = Vector(inset(o, 0.6)[(i + 1) % 8])
            e = (a + b) / 2
            az = math.degrees(math.atan2(e.y - y, e.x - x))
            sign(m, (e.x, e.y, 0.3), az, [[(-0.25, 0), (0.3, 0), (0.5, z * 0.35), (0.05, z * 0.55), (0.25, z - 3.4), (-0.1, z - 2.8), (-0.4, z * 0.5), (0.05, z * 0.3)]], LAVA, lift=0.12, tex="glow")

    for k, (a, d, z, w) in enumerate(((97, 16.4, 5.0, 9.6), (34, 16.0, 11.0, 9.6), (-22, 15.0, 17.0, 9.6), (156, 16.0, 8.0, 9.6), (214, 15.2, 16.0, 9.6))):
        x, y = polar(d, a)
        hexplate(x, y, z, w, a, (CRIM, CRIM2) if k % 2 else (DARKB, IRON2))
        for i, (da, dd, h, rr) in enumerate(((22, 1.6, 0.62, 2.3), (-22, 2.0, 0.42, 2.0), (12, 4.4, 0.24, 1.7))):  # broken columns beside it
            q = polar(d + dd, a + da)
            if max(abs(q[0]), abs(q[1])) < 20.5:
                o = ngon(6, rr, *q, turn=20 * i + a)
                loft(m, [(o, 0), (o, z * h - 0.35), (inset(o, 0.35), z * h)], STONE, tex="stone", c2=STONE2, ts=3)
    # cooled plug in the crater: the summit
    hexplate(0, 0, 24.6, 10.4, 0, (CRIM, CRIM2))
    # dragon spouts pour lava into the lake
    for a in (127, 270, 5):
        with moved(m, rot=(0, 0, a - 90)):
            m.tube([(0, 7.5, 11.6), (0, 13.4, 13.0)], [1.9, 1.5], STONE, sides=6, curve=False, smooth=False, tex="stone", c2=STONE2, ts=3)
            m.box((0, 14.2, 13.5), (3.4, 3.4, 2.6), STONE, bevel=0.4, tex="stone", c2=STONE2, ts=3)
            for s in (-1, 1):
                m.lathe((s * 1.1, 13.0, 14.4), [(0.6, 0), (0, 2.4)], GOLD, rot=(28, s * 14, 0), sides=5, smooth=False, tex="metal", c2=GOLD2)
                m.lathe((s * 1.0, 15.85, 14.0), [(0.5, 0), (0.35, 0.2)], YEL, rot=(-90, 0, 0), sides=6, smooth=False, tex="glow")
            m.tube([(0, 15.2, 12.7), (0, 17.0, 11.6), (0, 17.9, 7), (0, 18.2, 0.2)], [0.8, 0.95, 0.95, 1.3], LAVA, sides=6, smooth=False, **hot)
            loft(m, [(pool(int(a) + 1, 10, 3.2, 0.12, 0, 18.0), 0.1), (pool(int(a) + 1, 10, 2.8, 0.12, 0, 18.0), 0.55)], LAVA, **hot)
    # flames on the rim, away from the way up
    for a, h in ((80, 2.6), (118, 3.2), (185, 2.8), (255, 3.4), (272, 4.6), (288, 3.2), (8, 2.6), (60, 3.0)):
        q = polar(7.5, a)
        tongue(m, (*q, 23.5), h * 0.8, 0.85, ("#FF8420", YEL, "#F0431C")[int(a) % 3], tip=polar(0.8, a), full=True)


DARKB = "#414B63"


# ---------------------------------------------------------------------- Cocoa: chocolate fountain, dippers as stairs
@S.model(**BUDGET)
@floor
def LandmarkCocoa(m):
    MILK, MILK2, DARK, DARK2, WHITE, WHITE2 = "#A8643A", "#7A3526", "#74402A", "#4A2028", "#FFEBC8", "#F2C488"
    CARA, CARA2, WAFER, WAFER2, FOIL, FOIL2 = "#FFAE2E", "#E8701E", "#F6C77C", "#D18744", "#FFD24A", "#EE8E26"
    RED, RED2, TEAL, TEAL2, MALLOW, MALLOW2, LEAF, LEAF2 = "#EC3450", "#A81455", "#27B9C4", "#1B72B4", "#FFF6EC", "#FFD2D0", "#7CC53E", "#1F8C5C"
    choc = dict(tex="goo", c2=MILK2, ts=2)
    gold = dict(tex="metal", c2=FOIL2, ts=2)
    m.piece("Body")
    FLOW = "#CC8350"
    # spilled chocolate on the floor
    p = pool(6, 26, 19.5, 0.1)
    loft(m, [(p, 0), (inset(p, 0.7), 0.3)], MILK, smooth=True, **choc)
    with moved(m, (2.0, -2.6, 0)):
        n = 20
        m.lathe((0, 0, 0), [(9.4, 0), (9.0, 1.0), (7.0, 1.8), (7.4, 3.0), (11.6, 5.0), (12.6, 6.6), (12.6, 7.4), (11.8, 7.4), (11.2, 6.3)], FOIL, sides=n, smooth=False, **gold)
        m.lathe((0, 0, 0), [(11.7, 6.0), (11.6, 6.75)], FLOW, sides=n, smooth=False, **choc)
        for i in range(10):  # studs round the bowl
            q = polar(12.15, 36 * i + 9)
            m.lathe((*q, 5.7), [(0.9, -0.3), (0.6, 0.6)], (RED, TEAL)[i % 2], rot=(0, 78, 36 * i + 9), sides=6, smooth=False, tex="crystal", c2=(RED2, TEAL2)[i % 2])

        def curtain(r0, z0, r1, z1, seed):
            """Falling chocolate in folds."""
            k = 40
            q = random.Random(seed)
            f = [0.42 * (1 if i % 2 else -1) * q.uniform(0.5, 1.2) for i in range(k)]
            row = lambda r, z, a: [(*polar(r + f[i] * a, 9 * i), z) for i in range(k)]
            skin(m, [row(r1, z1, 1.3), row(r0 + (r1 - r0) * 0.25, z1 + (z0 - z1) * 0.55, 1.0), row(r0, z0 - 1.0, 0.7), row(r0 - 0.5, z0, 0.2)], FLOW, **choc)

        def overflow(r, z, seed, k=36):
            """Chocolate running over a gold rim in drips."""
            q = random.Random(seed)
            low = [q.uniform(1.6, 5.2) if i % 3 == 1 else 0.3 for i in range(k)]
            row = lambda rr, dz, f=0.0: [(*polar(rr, 360 / k * i), z + dz - f * low[i]) for i in range(k)]
            skin(m, [row(r - 0.1, -0.25, 1.0), row(r + 0.42, -0.1, 0.8), row(r + 0.4, 0.05), row(r - 0.5, 0.3), row(r - 1.5, 0.05)], FLOW, cap0=False, cap1=False, **choc)

        overflow(9.5, 15.3, 5)

        curtain(8.9, 14.6, 9.5, 6.4, 1)
        m.lathe((0, 0, 0), [(4, 13.0), (8.6, 13.6), (9.5, 14.6), (9.5, 15.3), (8.6, 15.3)], FOIL, sides=n, smooth=False, **gold)
        m.lathe((0, 0, 0), [(9.0, 14.8), (8.8, 15.55), (6.0, 15.9)], FLOW, sides=n, smooth=False, **choc)
        curtain(6.0, 24.0, 6.4, 15.4, 2)
        m.lathe((0, 0, 0), [(4, 22.6), (7.0, 23.3), (7.7, 24.2), (7.7, 24.8), (7.4, 25.0)], FOIL, sides=n, smooth=False, **gold)
        flats(m, [ngon(n, 6.7)], 25.06, MILK, tex="goo", c2=MILK2, ts=2.6)
        frame(m, ngon(n, 5.9), ngon(n, 5.3), 25.1, WHITE, tex="plain")
        flats(m, [star(5, 4.4, 0.46)], 25.1, CARA, tex="goo", c2=CARA2, ts=3)

    # way up on the left: chocolate bar, marshmallows, wafers
    with moved(m, (-14.0, 14.4, 0), (0, 0, 8)):
        o = rect(10.6, 10.6)
        loft(m, [(o, 0), (inset(o, 0.3), 3.4)], RED, tex="cloth", c2=RED2, ts=3)
        zig = [(x, y) for s in range(4) for x, y in turned([(-5.5 + 11 * i / 7 + (0.0), -5.5 - (0.5 if i % 2 else 0)) for i in range(7)], 90 * s)]
        skin(m, [[(*q, 2.6) for q in zig], [(x * 0.99, y * 0.99, 3.6 + (0.7 if i % 2 else 0)) for i, (x, y) in enumerate(zig)], [(x * 0.88, y * 0.88, 3.2) for x, y in zig]], FOIL, **gold)
        chunk(m, rect(9.4, 9.4), 2, 5.92, DARK, ch=0.2, drop=0.2, tex="skin", c2=DARK2, ts=2)
        for x in (-1, 1):
            for y in (-1, 1):
                chunk(m, rect(4.5, 4.5, x * 2.4, y * 2.4), 5.0, 6.0, MILK, ch=0.35, drop=0.4, tex="skin", c2=MILK2, ts=2.4)
                flats(m, [star(4, 1.3, 0.4, x * 2.4, y * 2.4)], 6.06, WHITE, tex="plain")
        for a in (0, 90, 180, 270):
            sign(m, polar(5.2, a) + (1.5,), a, [rect(8, 1.5)], WHITE, tilt=5, lift=0.2, tex="cloth", c2=WHITE2)
    for i, (z, c, c2) in enumerate(((0.2, "#FFC4D4", "#FF94B8"), (6.6, MALLOW, MALLOW2))):
        m.lathe((-15.4, 1.8, z), [(5.0, 0), (6.0, 0.9), (6.1, 5.4), (5.6, 6.2), (5.3, 6.4)], c, rot=(0, 0, 11 * i), sides=16, smooth=False, tex="skin", c2=c2, ts=2)
    flats(m, [ngon(16, 5.0, -15.4, 1.8, turn=11)], 13.06, "#FFFDF6", tex="skin", c2="#FFE6E0", ts=3)
    ribbon(m, [polar(0.4 + 0.24 * i, 40 * i, -15.4, 1.8) for i in range(17)], [0.6] * 17, 13.12, "#FF94B8", tex="plain")
    with moved(m, (-11.8, -10.6, 0), (0, 0, -6)):  # wafer tower
        for i in range(7):
            z = 0.2 + 2.7 * i
            chunk(m, octo(9.4, 0.6), z, z + 1.95, WAFER, ch=0.15, drop=0.2, tex="skin", c2=WAFER2, ts=2.4)
            if i < 6:
                chunk(m, octo(8.7, 0.6), z + 1.8, z + 2.8, (MILK, CARA)[i % 2], ch=0.1, tex="skin", c2=(MILK2, CARA2)[i % 2], ts=2.4)
        z += 1.95
        flats(m, [rect(0.32, 8.2, -3.3 + 2.2 * i, 0) for i in range(4)] + [rect(8.2, 0.32, 0, -3.3 + 2.2 * i) for i in range(4)], z + 0.06, "#C87C3C", tex="plain")
    # way up on the right: bonbon, foil coins, caramel
    m.lathe((15.2, 14.4, 0), [(6.3, 0), (6.6, 1.2), (6.0, 1.3)], RED, sides=16, smooth=False, tex="cloth", c2=RED2, ts=3)
    m.lathe((15.2, 14.4, 0), [(5.9, 1.0), (6.1, 3.2), (5.6, 5.0), (5.2, 5.5)], WHITE, sides=16, smooth=False, tex="skin", c2=WHITE2, ts=2)
    ribbon(m, [(11.2, 13.0), (13.0, 16.4), (14.6, 12.6), (16.2, 16.2), (17.8, 12.6), (19.0, 15.4)], [0.75] * 6, 5.56, RED, tex="plain")
    for i in range(6):
        x, y = (0.3 * math.sin(i * 2.1), 0.3 * math.cos(i * 1.7)) if i < 5 else (0, 0)
        m.lathe((16.0 + x, 2.6 + y, 0.2 + 1.97 * i), [(5.3, 0), (5.9, 0.35), (5.9, 1.6), (5.4, 1.97)], (FOIL, CARA)[i % 2], rot=(0, 0, 9 * i), sides=16, smooth=False, tex="metal", c2=(FOIL2, CARA2)[i % 2], ts=2)
    frame(m, ngon(16, 5.1, 16, 2.6), ngon(16, 4.5, 16, 2.6), 12.08, "#E88A24", tex="plain")
    flats(m, [star(5, 3.7, 0.46, 16, 2.6)], 12.08, "#FFF2B8", tex="plain")
    with moved(m, (14.6, -11.8, 0), (0, 0, 9)):  # caramel cubes
        for z0, z1, w, c, c2, t in ((0, 6.4, 10.4, DARK, DARK2, 0), (6.2, 12.6, 9.9, CARA, CARA2, 4), (12.4, 18.6, 9.4, MILK, MILK2, -3)):
            chunk(m, turned(octo(w, 0.8), t), z0, z1, c, ch=0.4, drop=0.4, tex="goo" if c == CARA else "skin", c2=c2, ts=2)
        o = turned(octo(9.6, 0.8), -3)
        k = 16
        edge = [polar(1, 360 / k * i) for i in range(k)]
        edge = [(x * 4.75 / max(abs(x), abs(y)), y * 4.75 / max(abs(x), abs(y))) for x, y in edge]
        q = random.Random(3)
        skin(m, [[(x * 1.02, y * 1.02, 17.6 - (q.uniform(1.0, 3.4) if i % 2 else 0)) for i, (x, y) in enumerate(edge)], [(x * 1.03, y * 1.03, 18.4) for x, y in edge], [(x * 0.96, y * 0.96, 18.9) for x, y in edge]], CARA, tex="goo", c2=CARA2, ts=2.4)
        flats(m, [turned(rect(0.7, 6.6), 45), ], 18.98, WHITE, tex="plain")
        flats(m, [turned([(-0.9, -2.6), (0.9, -2.6), (1.5, 0), (0.9, 2.6), (-0.9, 2.6), (-1.5, 0)], a, *polar(2.5, a + 90)) for a in (45, 225)], 18.98, WHITE, tex="plain")
    # strawberries and a wafer roll wait in front
    for x, y, r, t in ((1.6, 17.4, 2.7, (62, 0, 30)), (-4.4, 15.2, 2.1, (-50, 20, 80)), (6.6, 19.2, 1.7, (40, 40, 10))):
        with moved(m, (x, y, r * 0.95), t):
            m.lathe((0, 0, 0), [(0.2, -r * 1.35), (r * 0.72, -r * 0.7), (r, r * 0.1)], MILK, sides=9, smooth=False, tex="goo", c2=MILK2, ts=3)
            m.lathe((0, 0, 0), [(r * 1.02, r * 0.0), (r * 0.86, r * 0.75), (r * 0.3, r * 0.95)], RED, sides=9, smooth=False, tex="spots", c2="#FFD07A", ts=5)
            for i in range(6):
                kite(m, (0, 0, r * 0.95), (*polar(r * 0.95, 60 * i), r * 1.05), r * 0.5, 0.25, LEAF, LEAF2)
    m.tube([(-7.6, -18.2, 1.6), (6.0, -18.6, 1.6)], [1.6, 1.6], WAFER, sides=10, curve=False, smooth=False, tex="stripes", c2=MILK, ts=3)


# ---------------------------------------------------------------------- Arcade: cabinet, joystick, button, tokens
@S.model(**BUDGET)
@floor
def LandmarkArcade(m):
    NAVY, NAVY2, DARK, BLUE, BLUE2 = "#34347C", "#25235C", "#232152", "#2F74FF", "#1B3FC4"
    RED, RED2, YEL, YEL2, CREAM, CREAM2 = "#F2364A", "#B0155A", "#FFC92B", "#F2852A", "#F6EACF", "#D8AE84"
    STEEL, STEEL2, GREEN, SKY, WHITE, VI, VI2 = "#C4CDE8", "#6A73B4", "#2FCB78", "#52D8FF", "#FFFFFF", "#8A4CFF", "#5426C0"
    PAL = dict(R=RED, W=WHITE, Y=YEL, B=BLUE, G=GREEN, O="#FF8A2E", P="#B45CFF", C=SKY, D=DARK)
    side3 = dict(rot=(0, 0, 90), tex="skin", ts=2)
    m.piece("Body")

    def slab(o, z0, z1, c, c2, ch=0.3, **kw):
        kw = {"tex": "skin", "ts": 2, **kw}
        return chunk(m, o, z0, z1, c, ch=ch, drop=ch, c2=c2, **kw)

    # cabinet: core between two side boards
    body = [(-21.4, 0), (-6.6, 0), (-6.6, 9), (-9.6, 11.4), (-12.2, 20.2), (-7.4, 20.6), (-6.4, 24.4), (-7.0, 25), (-21.4, 25)]
    m.plate((0, 0, 0), body, 21, NAVY, c2=NAVY2, **side3)
    board = [(-22, 0), (-5.4, 0), (-5.4, 7), (-4.6, 9.8), (-6.4, 11.6), (-9.6, 13.2), (-10.8, 18.8), (-6.4, 20.2), (-5.2, 24.4), (-6.2, 25), (-22, 25)]
    for s in (-1, 1):
        m.plate((s * 11, 0, 0), board, 1.7, RED, c2=RED2, **side3)
        for a, b, c in ((2.0, 4.2, YEL), (5.2, 7.4, SKY), (8.4, 10.6, WHITE)):  # stripes on the side boards
            sheet(m, [[(s * 11.95, -21.6, a), (s * 11.95, -14.0, a), (s * 11.95, -11.2, a + 5.6), (s * 11.95, -11.2, a + 7.8), (s * 11.95, -14.9, a + 2.2), (s * 11.95, -21.6, a + 2.2)]], (s, 0, 0), c, tex="glow")
    chunk(m, rect(22.9, 15.0, 0, -14.4), 24.7, 25.2, RED, ch=0.3, tex="skin", c2=RED2, ts=2)
    top = rect(20.4, 12.8, 0, -14.4)
    flats(m, [top], 25.26, CREAM, tex="metal", c2=CREAM2, ts=3)
    frame(m, inset(top, 0.6), inset(top, 1.1), 25.32, BLUE, tex="plain")
    crown = ["Y___Y___Y", "YY_YYY_YY", "YYYYYYYYY", "YYYYYYYYY", "YRRYBYRRY", "YYYYYYYYY"]
    put = lambda i, j, s: (-(i - 4.5) * s, -14.4 + (j - 3) * s)
    for c in "YRB":  # crown on the roof, read from the front
        polys = []
        for j, line in enumerate(crown):
            i = 0
            while i < 9:
                k = i
                while k < 9 and line[k] == line[i]:
                    k += 1
                if line[i] == c:
                    polys.append(ccw([put(i, j, 1.15), put(k, j, 1.15), put(k, j + 1, 1.15), put(i, j + 1, 1.15)]))
                i = k
        flats(m, polys, 25.32, {"Y": YEL2, "R": RED, "B": BLUE}[c], tex="plain")
    # marquee, screen, coin door
    t = -math.degrees(math.atan2(1.0, 3.8))
    sign(m, (0, -6.9, 22.5), 90, [rect(19.6, 3.4)], YEL, tilt=t, lift=0.12, tex="glow")
    pixels(m, ["R_R_RRR_R_R_RRR_R_R_RRR_R_R", "RRR_RRR_RRR_RRR_RRR_RRR_RRR", "_R___R___R___R___R___R___R_"], 0.68, (0, -6.9, 22.5), 90, dict(R=RED), tilt=t, lift=0.2)
    st = math.degrees(math.atan2(2.6, 8.8))
    sc = (0, -10.9, 15.8)
    sign(m, sc, 90, [rect(19.4, 8.8)], "#3A3F9C", tilt=st, lift=0.1, tex="plain")
    sign(m, sc, 90, [rect(18.0, 7.8)], "#101a5a", tilt=st, lift=0.16, tex="glow")
    pixels(m, ["___P____P___________", "____P__P________W___", "___PPPPPP___________", "__PPWPPWPP__R_______", "_PPPPPPPPPP____Y____", "_P_PPPPPP_P___YYY___", "_P_P____P_P__YYWYY__", "____PP_PP____YYYYY__", "_______________G____", "W____G____R____G__W_", "GGGGGGGGGGGGGGGGGGGG"], 0.68, sc, 90, PAL, tilt=st, lift=0.22)
    for x in (-4.4, 4.4):
        sign(m, (x, -6.6, 4.0), 90, [rect(5.6, 5.8)], STEEL, lift=0.1, tex="metal", c2=STEEL2)

    # the back: a coin, a heart and cooling slits
    sign(m, (0, -21.4, 16.5), 270, [ngon(14, 5.6)], YEL, lift=0.1, tex="metal", c2=YEL2, ts=2)
    pixels(m, ["_RR_RR_", "RWRRRRR", "RWRRRRR", "RRRRRRR", "_RRRRR_", "__RRR__", "___R___"], 1.05, (0, -21.4, 16.2), 270, PAL, lift=0.2)
    sign(m, (0, -21.4, 5.0), 270, [rect(14, 0.9, 0, 1.8 * i - 2.7) for i in range(4)], BLUE, lift=0.1, tex="skin", c2=BLUE2)
    # control panel: the wide first floor
    deck = [(-12.4, -6.8), (12.4, -6.8), (12.4, 3.6), (10.8, 5.2), (-10.8, 5.2), (-12.4, 3.6)]
    loft(m, [(inset(deck, 0.9), 0), (inset(deck, 0.9), 5.6), (deck, 6.6), (deck, 8.6), (inset(deck, 0.4), 9.0)], BLUE, tex="skin", c2=BLUE2, ts=2)
    flats(m, [inset(deck, 0.9)], 9.06, CREAM, tex="metal", c2=CREAM2, ts=3)
    sign(m, (0, 5.2, 7.6), 90, [rect(1.1, 1.1, -9.6 + 2.4 * i, 0) for i in range(9)], YEL, lift=0.1, tex="glow")
    sign(m, (0, 4.3, 3.0), 90, [rect(6.6, 4.6, x, 0) for x in (-5, 5)], NAVY, lift=0.1, tex="skin", c2=NAVY2)
    sign(m, (0, 4.3, 3.0), 90, [rect(0.7, 2.0, x + s * 1.3, 0.3) for x in (-5, 5) for s in (-1, 1)], YEL, lift=0.18, tex="glow")
    for i, (x, y, c) in enumerate(((8.6, 1.2, RED), (4.8, 2.4, YEL), (1.0, 1.8, GREEN), (7.6, -2.8, BLUE), (3.8, -1.8, "#B45CFF"), (0.0, -2.4, SKY))):  # painted buttons
        flats(m, [ngon(12, 1.75, -x, y)], 9.1, DARK, tex="plain")
        flats(m, [ngon(12, 1.45, -x, y)], 9.14, c, tex="glow")
    flats(m, [rect(5.4, 1.8, 7.6, -0.8), rect(1.8, 5.4, 7.6, -0.8)], 9.12, NAVY, tex="skin", c2=NAVY2)

    # joystick with a knob cut flat
    def stepped(w, s):
        a = w / 2
        return [(-a + s, -a), (a - s, -a), (a - s, -a + s), (a, -a + s), (a, a - s), (a - s, a - s), (a - s, a), (-a + s, a), (-a + s, a - s), (-a, a - s), (-a, -a + s), (-a + s, -a + s)]

    with moved(m, (14.4, 13.0, 0)):
        o = stepped(14.6, 1.8)
        loft(m, [(o, 0), (o, 2.6), (inset(o, 0.5), 3.1)], VI, tex="skin", c2=VI2, ts=2)
        flats(m, [inset(o, 1.2)], 3.16, YEL, tex="skin", c2=YEL2, ts=2)
        for a in range(0, 360, 90):
            sign(m, (*polar(7.3, a), 1.4), a, [rect(1.2, 1.2, 2.3 * (i - 1.5), 0) for i in range(4)], SKY, lift=0.1, tex="glow")
        m.lathe((0, 0, 0), [(5.4, 3.0), (5.6, 3.8), (4.6, 4.4), (4.9, 5.1), (3.8, 5.7), (4.0, 6.4), (3.0, 7.0), (3.0, 7.6), (2.2, 8.0), (2.2, 11.5)], DARK, sides=14, smooth=False, tex="skin", c2="#16143C", ts=2)
        r = 6.6
        ball = [(r * math.cos(rad(a)), 13.0 + r * math.sin(rad(a))) for a in (-78, -52, -28, -6, 16, 32)] + [(r * math.cos(rad(40)), 13.0 + r * math.sin(rad(40)))]
        m.lathe((0, 0, 0), ball, RED, sides=18, smooth=False, tex="skin", c2=RED2, ts=2)
        z = ball[-1][1]
        flats(m, [ngon(18, 4.8)], z + 0.05, "#FF6A70", tex="skin", c2=RED, ts=3)
        frame(m, ngon(18, 4.7), ngon(18, 4.2), z + 0.1, WHITE, tex="plain")
        flats(m, [star(5, 3.2, 0.46)], z + 0.1, YEL, tex="glow")

    # start button, the first hop
    with moved(m, (-1.6, 14.8, 0)):
        o = stepped(12.4, 1.5)
        loft(m, [(o, 0), (o, 1.6), (inset(o, 0.4), 2.0)], NAVY, tex="skin", c2=NAVY2, ts=2)
        for a in range(0, 360, 90):
            sign(m, (*polar(6.2, a), 0.9), a, [rect(0.9, 0.9, 2.0 * (i - 1.5), 0) for i in range(4)], YEL, lift=0.1, tex="glow")
        m.lathe((0, 0, 0), [(5.9, 1.8), (5.9, 2.9), (5.2, 3.2)], STEEL, sides=18, smooth=False, tex="metal", c2=STEEL2, ts=2)
        m.lathe((0, 0, 0), [(5.2, 2.6), (5.2, 4.2), (4.9, 4.6)], GREEN, sides=18, smooth=False, tex="skin", c2="#138A7C", ts=2)
        flats(m, [turned([(-2.4, -2.6), (2.9, 0), (-2.4, 2.6)], -90)], 4.66, WHITE, tex="plain")
    # token stacks on the left
    def tokens(x, y, count, z=0.0, th=2.1, r=5.7, seed=1):
        q = random.Random(seed)
        for i in range(count):
            dx, dy = (0, 0) if i == count - 1 else (q.uniform(-0.45, 0.45), q.uniform(-0.45, 0.45))
            c, c2 = ((YEL, YEL2), (RED, RED2), (YEL, YEL2), (SKY, BLUE))[(i + count) % 4 if i < count - 1 else 0]
            m.lathe((x + dx, y + dy, z + th * i), [(r - 0.4, 0), (r, 0.35), (r, th - 0.4), (r - 0.45, th)], c, rot=(0, 0, 13 * i), sides=16, smooth=False, tex="metal", c2=c2, ts=2)
        top = z + th * count
        frame(m, ngon(16, r - 0.8, x, y), ngon(16, r - 1.4, x, y), top + 0.06, YEL2, tex="plain")
        return top

    z = tokens(-15.4, 11.6, 5, seed=3)
    flats(m, [rect(1.7, 5.4, -15.4, 11.6), rect(5.4, 1.7, -15.4, 11.6)], z + 0.06, "#FFF2B0", tex="plain")
    z = tokens(-16.0, -1.0, 8, seed=5)
    flats(m, [star(5, 3.4, 0.46, -16.0, -1.0)], z + 0.06, "#FFF2B0", tex="plain")
    for x, y, a in ((-20.0, 18.6, 20), (6.0, 20.4, 60), (20.0, 2.2, 0)):  # loose tokens
        m.lathe((x, y, 0), [(1.6, 0), (1.8, 0.2), (1.8, 0.7), (1.6, 0.9)], YEL, rot=(0, 0, a), sides=10, smooth=False, tex="metal", c2=YEL2)


# ---------------------------------------------------------------------- Reef: coral arch, giant clam, table coral
@S.model(**BUDGET)
@floor
def LandmarkReef(m):
    PEARL, MINTR, FOAM = "#FFF6E6", "#BDF7E2", "#5FD9C4"
    CORAL, CORAL2, PINKR, PINKR2 = "#FF7B45", "#E22C5C", "#FF62A6", "#A828B4"
    VIOLET, VIOLET2, MARBLE, MARBLE2 = "#9366F5", "#4526B0", "#8FD8D2", "#2C7FA4"
    GOLD, CYAN, LILAC = "#FFCB3D", "#5CF7F0", "#C9A6FF"
    m.piece("Body")
    sand = pool(3, 24, 20.6, 0.05)
    loft(m, [(sand, 0), (inset(sand, 0.8), 0.3)], "#E8D49A", tex="skin", c2="#C8A468", ts=4)
    rock_ = dict(tex="stone", c2=MARBLE2, ts=2.6)

    def lobed(n, r, k, x=0.0, y=0.0, sy=1.0, turn=0.0):
        return [(x + (r + (k if i % 2 == 0 else -k)) * math.cos(rad(turn + 180 * i / n)), y + sy * (r + (k if i % 2 == 0 else -k)) * math.sin(rad(turn + 180 * i / n))) for i in range(2 * n)]

    def shelf(x, y, z, r, seed=0, n=9, cols=(CORAL, CORAL2)):
        """Shell plate you stand on: coral rim, pearl deck with mint waves."""
        o = lobed(n, r, 0.35, x, y, turn=seed * 7)
        loft(m, [(inset(o, 1.3), z - 1.7), (o, z - 1.0), (o, z - 0.3), (inset(o, 0.35), z)], cols[0], tex="spots", c2=cols[1], ts=4)
        flats(m, [inset(o, 0.95)], z + 0.06, PEARL, tex="skin", c2="#FFDCC4", ts=4)
        frame(m, inset(o, 1.6), inset(o, 2.3), z + 0.1, FOAM, tex="plain")
        flats(m, [inset(o, 3.4)], z + 0.1, MINTR, tex="plain")

    # the arch, one rock with three levels
    with moved(m, (0, -11.6, 0)):
        arch = [(-20.4, 0), (-19.6, 6), (-20.6, 12), (-20.2, 16.2), (-10.6, 16.2), (-9.6, 20.4), (-7.6, 23.6), (7.0, 23.6), (9.2, 21.2), (10.2, 17.4), (20.0, 17.4), (20.4, 12), (19.2, 6), (20.2, 0), (10.0, 0), (9.6, 6), (7.4, 11.4), (3.2, 14.4), (-2.4, 14.8), (-7.0, 12.0), (-9.4, 6.4), (-10.0, 0)]
        m.plate((0, 0, 0), arch, 9.4, MARBLE, tex="stone", c2=MARBLE2, ts=2.6, bevel=0.7)
        for x0, x1, z0, z1, c, c2 in ((-19.8, -10.2, 0, 2.2, "#5FBFC8", "#256E98"), (10.2, 19.8, 0, 2.4, "#5FBFC8", "#256E98"), (-20.4, -10.6, 9.8, 11.4, PINKR, PINKR2), (10.4, 20.2, 8.8, 10.6, PINKR, PINKR2)):
            o = octo(x1 - x0, 1.2, 10.8, x=(x0 + x1) / 2)
            loft(m, [(inset(o, 0.7), z0), (o, z0 + 0.5), (o, z1 - 0.5), (inset(o, 0.7), z1)], c, tex="spots" if c == PINKR else "stone", c2=c2, ts=4)
        shelf(-15.4, 0, 17.0, 5.8, 1)
        shelf(15.2, 0, 18.2, 5.8, 2, cols=(PINKR, PINKR2))
        shelf(-0.4, 0, 24.6, 7.0, 3, n=11)
        # a glowing grotto closes the gate, so nobody gets lost inside the rock
        m.box((0, -0.6, 8), (19, 5, 15.4), "#5A3CC8", bevel=0, tex="stone", c2="#2E1C86", ts=3)
        for y in (-3.2, 2.0):
            sheet(m, [[(x + a, y + (0.1 if y > 0 else -0.1), z + b) for a, b in ((-0.7, 0), (0, -0.7), (0.7, 0), (0, 0.7))] for x, z in ((-5, 9), (-2, 12.6), (2.6, 11), (5.4, 8), (0.4, 9), (-6.6, 5), (6.8, 4.6))], (0, 1 if y > 0 else -1, 0), CYAN, tex="glow")
        # corals on the arch, never above a deck
        for i, (x, z, s) in enumerate(((-8.8, 21.6, -1), (8.6, 21.8, 1), (-20.0, 13.6, -1), (20.0, 14.0, 1))):
            for k in range(3):
                q = Vector((x, 2.2 * (k - 1), z))
                e = q + Vector((s * (1.6 + 0.5 * k), 1.0 * (k - 1), 0.4 + 0.5 * (k % 2)))
                if abs(e.x) < 22:
                    m.tube([q, e], [0.75, 0.55], (PINKR, VIOLET, CORAL)[(i + k) % 3], sides=6, curve=False, smooth=False, tex="skin", c2=(PINKR2, VIOLET2, CORAL2)[(i + k) % 3])
        for x, h, c in ((-5.2, 4.2, FOAM), (-2.0, 3.0, "#3FBF7A"), (1.6, 3.8, FOAM), (4.8, 4.6, "#3FBF7A")):  # weed hanging in the arch
            m.lathe((x, 3.4, 15.2 - abs(x) * 0.35), [(0.7, 0), (0.5, -h * 0.6), (0, -h)], c, sides=4, smooth=False, tex="leaf", c2="#1F8C6C")
        for x, z, r, a in ((-14.8, 6.2, 2.6, 10), (15.0, 13.8, 2.3, 40), (0.6, 19.6, 2.5, 0)):  # starfish
            put, nn = facing((x, 4.75, z), 90)
            pts = star(5, r, 0.42, turn=90 + a)
            bm = bmesh.new()
            vs = [bm.verts.new(put(u, v)) for u, v in pts]
            c, d = bm.verts.new(put(0, 0, 0.9)), bm.verts.new(put(0, 0, -0.3))
            for i in range(10):
                bm.faces.new((vs[i], vs[(i + 1) % 10], c))
                bm.faces.new((vs[(i + 1) % 10], vs[i], d))
            m._add(bm, (0, 0, 0), (0, 0, 0), CORAL if x < 10 else GOLD, tex="spots", c2=CORAL2, ts=5, smooth=False)

    # giant clam in the gate
    n = 11
    fan = lambda r, k, x=1.0, y=1.0, z=0.0, kz=0.0: [(((r + k * math.cos(math.pi * i)) * math.cos(math.pi * i / n)) * x, 6.0 + ((r + k * math.cos(math.pi * i)) * math.sin(math.pi * i / n)) * y, z + kz * math.cos(math.pi * i)) for i in range(2 * n)]
    skin(m, [fan(5.0, 0.2, 1.1, 1, 0.1), fan(8.6, 0.6, 1.15, 0.98, 1.8), fan(10.4, 0.8, 1.15, 0.96, 4.6), fan(10.8, 0.8, 1.15, 0.96, 6.2, 0.35), fan(9.6, 0.5, 1.15, 0.96, 6.0, 0.2), fan(9.2, 0.3, 1.15, 0.95, 5.0)], VIOLET, tex="stripes", c2=LILAC, ts=0.01)
    for i in range(0, 2 * n, 2):  # pale ridges run up the shell
        a, b, c = [Vector(fan(r, k, 1.15, 0.97, z)[i]) for r, k, z in ((8.7, 0.7, 1.7), (10.45, 0.9, 4.6), (10.85, 0.9, 6.1))]
        if b.y > 2:
            m.tube([a, b, c], [0.5, 0.75, 0.6], LILAC, sides=4, curve=False, smooth=False, tex="bone", c2=VIOLET)
    mant = [(x, y) for x, y, _ in fan(9.7, 0.55, 1.15, 0.96)]
    loft(m, [(mant, 4.6), (inset(mant, 0.4), 5.6)], "#FF8AC0", tex="spots", c2=PINKR2, ts=5)
    flats(m, [inset(mant, 1.5)], 5.66, "#FFD0E4", tex="skin", c2="#FFA6CE", ts=4)
    frame(m, inset(mant, 1.5), inset(mant, 1.9), 5.7, "#C83C98", tex="plain")
    m.ball((0, 1.6, 7.6), 3.1, "#FFFDF8", tex="skin", c2="#E6D8FF", detail=2)
    # upper shell leans back against the arch
    rows = []
    hinge = Vector((0, -3.2, 5.2))
    tilt = rad(16)
    N = 14
    for th in (0, 1):
        for f in ((0.14, 0.6, 1.0) if th == 0 else (1.0, 0.6, 0.14)):
            row = []
            for i in range(N + 1):
                a = rad(-14 + 208 * i / N)
                R = 9.4 * f * (1 + (0.05 if i % 2 else -0.05) * f)
                bulge = 2.6 * math.sin(math.pi * min(f, 0.94) * 0.75) + (0.45 if i % 2 else -0.45) * f
                p = Vector((R * math.cos(a) * 1.02, -bulge - (0.9 if th == 0 else 0), R * math.sin(a) * 0.98))
                row.append(hinge + Matrix.Rotation(tilt, 3, "X") @ p)
            rows.append(row)
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in row] for row in rows]
    for a, b in zip(vs, vs[1:] + vs[:1]):
        for i in range(N):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bm.faces.new([r[0] for r in vs])
    bm.faces.new([r[-1] for r in vs][::-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), VIOLET, tex="shell", c2=LILAC, ts=1.4, smooth=False)

    # table coral on the left, sponge tubes on the right
    m.lathe((-15.4, 2.4, 0), [(5.6, 0), (4.0, 2.2), (3.6, 6.4), (4.8, 8.6), (6.0, 9.8)], PINKR, sides=11, smooth=False, tex="skin", c2=PINKR2, ts=2)
    shelf(-15.4, 2.4, 11.0, 6.0, 4, n=10, cols=(PINKR, PINKR2))
    with moved(m, (15.4, 3.0, 0)):
        for x, y, r, h, c, c2 in ((0, 0, 5.4, 10.2, VIOLET, VIOLET2), (5.0, 3.6, 1.7, 5.6, PINKR, PINKR2), (-3.4, 5.6, 1.6, 4.6, CORAL, CORAL2), (5.0, -3.6, 1.6, 6.8, CORAL, CORAL2), (1.4, 6.6, 1.3, 3.2, FOAM, "#1C8C9C")):
            m.lathe((x, y, 0), [(r * 0.86, 0), (r * 0.8, h * 0.5), (r * 0.98, h - 0.6), (r, h - 0.1), (r * 0.9, h)] + ([(r * 0.62, h), (r * 0.5, h - 1.2)] if r < 3 else []), c, sides=14 if r > 3 else 8, smooth=False, tex="spots", c2=c2, ts=4)
        flats(m, [ngon(14, 4.7)], 10.26, PEARL, tex="skin", c2="#FFDCC4", ts=4)
        frame(m, ngon(14, 4.1), ngon(14, 3.4), 10.3, LILAC, tex="plain")
        flats(m, [ngon(14, 2.2)], 10.3, CYAN, tex="glow")
    # brain corals, sea fans and barnacles soften the rock
    for i, (x, y, r) in enumerate(((-19.4, -4.6, 2.4), (-10.6, -5.6, 1.9), (10.4, -5.4, 2.1), (19.0, -6.0, 2.0), (-18.8, 9.6, 1.6))):
        m.ball((x, y, r * 0.55), (r, r, r * 0.85), (CORAL, FOAM, PINKR, GOLD, VIOLET)[i], detail=2, tex="spots", c2=(CORAL2, "#1C8C9C", PINKR2, "#D9661C", VIOLET2)[i], ts=6)
    for x, y, z, s, c, c2 in ((-9.6, -6.6, 16.6, 0.9, VIOLET, VIOLET2), (9.8, -6.4, 17.0, 0.8, PINKR, PINKR2), (-17.6, -6.5, 1.5, 1.1, PINKR, PINKR2), (17.2, -6.4, 2.0, 1.2, CORAL, CORAL2)):
        f = [(-0.35, 0)] + [((2.6 + 0.4 * (i % 2)) * math.cos(rad(168 - 26 * i)), 2.6 + (2.6 + 0.4 * (i % 2)) * math.sin(rad(168 - 26 * i))) for i in range(7)] + [(0.35, 0)]
        m.plate((x, y, z), [(a * s, b * s) for a, b in f[::-1]], 0.6, c, rot=(-12, 0, 0), tex="stone", c2=c2, ts=6)
    for i, (x, z) in enumerate(((-17.6, 3.6), (-12.4, 13.2), (12.4, 4.6), (17.8, 12.4), (-5.4, 18.4), (5.6, 18.0), (-12.8, 4.0), (17.6, 7.0))):
        m.lathe((x, -7.0, z), [(1.0, 0), (0.6, 0.9), (0.35, 0.9), (0.25, 0.3)], (PEARL, LILAC)[i % 2], rot=(-90, 0, 0), sides=7, smooth=False, tex="bone", c2="#C79468")
    # branches, pebbles, pearls
    for x, y, h, c, c2 in ((-19.0, 14.6, 5.0, CORAL, CORAL2), (-7.4, 18.4, 3.2, VIOLET, VIOLET2), (9.6, 17.6, 3.6, PINKR, PINKR2), (18.8, 12.4, 4.4, CORAL, CORAL2)):
        m.tube([(x, y, 0), (x, y, h)], [0.9, 0.5], c, sides=6, curve=False, smooth=False, tex="skin", c2=c2)
        for k in range(4):
            a = 90 * k + x * 9
            z = h * (0.3 + 0.14 * k)
            m.tube([(x, y, z), (*polar(1.5, a, x, y), z + 0.6), (*polar(2.0, a, x, y), z + 2.0)], [0.55, 0.5, 0.35], c, sides=5, curve=False, smooth=False, tex="skin", c2=c2)
    for i, (x, y, r) in enumerate(((-3.4, 19.4, 1.0), (4.4, 19.6, 0.8), (-12.0, 16.0, 1.2), (12.6, 15.4, 1.0))):
        m.ball((x, y, r * 0.8), r, ("#FFFDF8", LILAC)[i % 2], detail=1, tex="skin", c2="#E6D8FF")


# ---------------------------------------------------------------------- Picnic: basket, jam jar and a tower of sandwiches
@S.model(**BUDGET)
@floor
def LandmarkPicnic(m):
    RED, RED2, ROSE, CREAM, CREAM2, CREAMT = "#F03C34", "#B0184C", "#FF9C88", "#FFF2DC", "#F2C8A0", "#F0E4D0"
    BLUE, BLUE2, PALEB, SUN, SUN2 = "#3E8CF4", "#2450C0", "#9CC8F8", "#FFCE30", "#F0801E"
    STEEL, STEEL2, WICK, WICK2, WICKD = "#E2EAF6", "#8898C4", "#F0B868", "#B06C30", "#C8843C"
    GREEN, GREEN2, JAM, JAM2, BREAD, BREAD2, CRUST = "#7CCB46", "#1F8458", "#E8203C", "#8E0C44", "#FFE9BC", "#EDB468", "#D98A3C"
    m.piece("Body")

    def checks(w, d, n, k, x, y, z, tones, turn=0.0, **kw):
        """Gingham: tones = (both, one, none) on an n x k grid."""
        cells = [[], []]
        for i in range(n):
            for j in range(k):
                s = i % 2 + j % 2
                if s:
                    cells[s - 1].append(turned(rect(w / n, d / k, (i + 0.5) * w / n - w / 2, (j + 0.5) * d / k - d / 2), turn, x, y))
        for c, polys in zip(tones, cells):
            flats(m, polys, z, c, tex="cloth", c2=shade(c, 0.86), ts=3, **kw)

    # blanket
    o = octo(43.4, 2.0)
    loft(m, [(o, 0), (inset(o, 0.15), 0.22)], CREAMT, tex="cloth", c2=CREAM2, ts=3)
    checks(41, 41, 11, 11, 0, 0, 0.28, (ROSE, RED))

    # basket with one lid thrown open
    with moved(m, (5.6, -7.2, 0)):
        bot, top = octo(24.0, 1.6, 17.0), octo(26.4, 1.6, 19.2)
        loft(m, [(bot, 0.2), (top, 11.6)], WICK, tex="wood", c2=WICK2, ts=3)
        lean = math.degrees(math.atan2(1.1, 11.4))
        for az, half, dist, nx in ((90, 11.2, 9.05, 9), (270, 11.2, 9.05, 9), (0, 7.4, 12.6, 6), (180, 7.4, 12.6, 6)):  # weave
            w, h = 2 * half / nx, 2.0
            sign(m, (*polar(dist, az), 5.9), az, [rect(w * 0.9, h * 0.86, (i + 0.5) * w - half, (k - 2) * h) for i in range(nx) for k in range(5) if (i + k) % 2], WICKD, tilt=-lean, lift=0.12, tex="wood", c2=WICK2, ts=3)
        rim(m, inset(top, -0.7), inset(top, 1.0), 10.9, 12.6, WICK, ch=0.3, tex="wood", c2=WICKD, ts=4)
        cloth = inset(top, 0.6)
        chunk(m, cloth, 11.5, 13.0, BLUE, ch=0.3, drop=0.3, tex="cloth", c2=BLUE2, ts=3)
        flats(m, [inset(cloth, 0.7)], 13.06, CREAMT, tex="cloth", c2=CREAM2, ts=3)
        checks(23.4, 16.2, 9, 7, 0, 0, 13.12, (PALEB, BLUE))
        # the cloth hangs over the front
        tri = [(-6.4, 0), (6.4, 0), (0, -6.2)]
        for s, az in ((1, 90),):
            put, nn = facing((-5.0, 10.45, 12.2), az, -lean)
            m.plate((-5.0, 10.4, 12.7), [(-6.4, 0), (0, -6.4), (6.4, 0), (6.0, 0.4), (-6.0, 0.4)], 0.5, BLUE, tex="cloth", c2=BLUE2, ts=3)
            sign(m, (-5.0, 10.65, 12.7), 90, [rect(1.5, 1.5, 1.5 * i, -0.9 - 1.5 * j) for j in range(4) for i in range(-4, 5) if (i + j) % 2 and abs(i) * 1.5 + 1.5 * j < 4.6], CREAM, lift=0.06, tex="cloth", c2=CREAM2)
        # lid
        with moved(m, (0, -9.4, 12.4), (14, 0, 0)):
            chunk(m, octo(26.4, 0.4, 1.5), 0, 11.6, WICK, ch=0.3, drop=0.3, tex="wood", c2=WICK2, ts=3)
            sign(m, (0, 0.75, 5.8), 90, [rect(2.5, 1.9, (i - 4) * 2.75, (k - 2) * 2.1) for i in range(9) for k in range(5) if (i + k) % 2], WICKD, lift=0.1, tex="wood", c2=WICK2, ts=3)
        for s in (-1, 1):  # handles and leather straps
            m.tube([(s * 13.4, -4, 8.6), (s * 15.4, -3.2, 9.4), (s * 15.4, 3.2, 9.4), (s * 13.4, 4, 8.6)], [0.65] * 4, RED, sides=6, curve=False, smooth=False, tex="skin", c2=RED2)
            m.box((s * 9.6 + 0.9, 9.75, 9.8), (1.7, 0.7, 5.4), RED, bevel=0.15, tex="skin", c2=RED2)
            m.box((s * 9.6 + 0.9, 10.15, 8.6), (2.2, 0.5, 1.6), SUN, bevel=0.15, tex="metal", c2=SUN2)

    def bread(w, d, z, h, turn, x, y, top=False):
        q = [(a * w / 10, b * d / 10) for a, b in ((-4.4, -5), (4.4, -5), (5, -4.2), (5, 2.4), (5.4, 3.6), (4.8, 4.9), (3.4, 5.2), (-3.4, 5.2), (-4.8, 4.9), (-5.4, 3.6), (-5, 2.4), (-5, -4.2))]
        q = turned(q, turn, x, y)
        chunk(m, q, z, z + h, CRUST, ch=0.18, drop=0.2, tex="skin", c2="#A85A24", ts=2.6)
        if top:
            flats(m, [inset(q, 0.55)], z + h + 0.06, BREAD, tex="skin", c2=BREAD2, ts=3)
            for i, (a, b) in enumerate(scatter(int(w * 7), 9, w * 0.72, d * 0.72, 0, 0, w * 0.17)):
                p = turned([(a, b)], turn, x, y)[0]
                flats(m, [pool(i, 6, 0.36, 0.2, *p)], z + h + 0.1, "#E0A45C", tex="plain")
        return z + h

    def ruffle(w, d, z, turn, x, y, color=GREEN, c2=GREEN2, seed=1, out=0.7):
        k, r = 28, random.Random(seed)
        rows = []
        for f, dz, wob in ((0.7, 0.0, 0), (1.0, -0.1, 1), (1.02, 0.35, 1), (0.7, 0.6, 0)):
            row = []
            r.seed(seed)
            for i in range(k):
                a, b = polar(1, 360 / k * i)
                s = min(w / 2 / max(abs(a), 1e-6), d / 2 / max(abs(b), 1e-6), max(w, d) * 0.62) + (out * r.uniform(0.5, 1.2) if wob else 0)
                row.append((*turned([(a * s * f, b * s * f)], turn, x, y)[0], z + dz + (0.45 * (1 if i % 2 else -1) if wob else 0)))
            rows.append(row)
        skin(m, rows, color, tex="leaf", c2=c2, ts=3)

    def cheese(w, z, turn, x, y):
        chunk(m, turned(rect(w, w), turn, x, y), z, z + 0.7, SUN, ch=0.1, tex="skin", c2=SUN2, ts=2)

    # first step: a thick toast
    x, y, t = -13.6, 13.4, 8
    z = bread(12, 11.6, 0.2, 2.0, t, x, y)
    ruffle(12, 11.6, z + 0.1, t, x, y, seed=4)
    for i in range(6):
        a = polar(4.4, 60 * i, x, y)
        m.lathe((*a, z + 0.55), [(2.3, 0), (2.3, 0.75)], JAM, sides=9, smooth=False, tex="skin", c2=JAM2, ts=3)
    cheese(11, z + 1.2, t + 14, x, y)
    z = bread(12, 11.6, z + 1.8, 2.2, t, x, y, top=True)

    # jam jar with a cloth lid
    with moved(m, (-15.4, -2.6, 0)):
        m.lathe((0, 0, 0), [(5.4, 0.2), (6.0, 1.2), (6.0, 9.2), (5.2, 10.6)], JAM, sides=16, smooth=False, tex="goo", c2=JAM2, ts=2)
        for i in (0, 1, 2, 3, 4):  # label
            put = lambda a, zz: (*polar(6.06, a), zz)
            a0 = 45 + 22.5 * i
            sheet(m, [[put(a0, 3.0), put(a0 + 22.5, 3.0), put(a0 + 22.5, 7.8), put(a0, 7.8)]], (*polar(1, a0 + 11), 0), CREAM, tex="cloth", c2=CREAM2)
        sign(m, (0, 6.0, 5.4), 90, [[(0, -1.8), (1.4, 0), (1.2, 1.2), (-1.2, 1.2), (-1.4, 0)]], RED, lift=0.12, tex="glow")
        sign(m, (0, 6.0, 6.5), 90, [star(4, 1.2, 0.5)], GREEN, lift=0.18, tex="glow")
        k = 24
        fr = lambda r, zz, w=0.0, dz=0.0: [(*polar(r + (w if i % 2 else -w), 15 * i), zz + (dz if i % 2 else -dz)) for i in range(k)]
        skin(m, [fr(5.6, 10.8), fr(7.0, 9.8, 0.35, 0.4), fr(7.1, 10.1, 0.35, 0.4), fr(5.75, 12.0)], PALEB, tex="cloth", c2=BLUE, ts=3)
        m.lathe((0, 0, 0), [(5.9, 11.5), (6.1, 11.9), (6.1, 12.3), (5.8, 12.6)], SUN, sides=16, smooth=False, tex="metal", c2=SUN2)
        m.lathe((0, 0, 0), [(5.7, 12.2), (5.85, 13.5), (5.4, 14.0)], BLUE, sides=16, smooth=False, tex="cloth", c2=BLUE2, ts=3)
        flats(m, [ngon(16, 5.1)], 14.06, CREAMT, tex="cloth", c2=CREAM2)
        flats(m, [[p for p in ((a, b), (a + 1.7, b), (a + 1.7, b + 1.7), (a, b + 1.7))] for i, a in enumerate((-4.25, -2.55, -0.85, 0.85, 2.55)) for j, b in enumerate((-4.25, -2.55, -0.85, 0.85, 2.55)) if (i + j) % 2 and abs(a + 0.85) + abs(b + 0.85) < 6], 14.12, BLUE, tex="cloth", c2=BLUE2)

    # juice box
    with moved(m, (13.8, 11.4, 0), (0, 0, -7)):
        chunk(m, octo(9.4, 0.5), 0.2, 8.2, BLUE, ch=0.25, drop=0.25, tex="skin", c2=BLUE2, ts=2)
        for z0 in (0.8, 6.6):
            chunk(m, octo(9.8, 0.5), z0, z0 + 1.0, SUN, ch=0.15, drop=0.15, tex="skin", c2=SUN2, ts=2)
        flats(m, [octo(8.6, 0.5)], 8.26, CREAM, tex="skin", c2=CREAM2, ts=3)
        flats(m, [turned([(0.5, -0.9), (2.9, -1.1), (3.1, 0), (2.9, 1.1), (0.5, 0.9)], 72 * i) for i in range(5)], 8.32, "#FF9A2E", tex="plain")
        for az in (90, 0, 180):
            sign(m, (*polar(4.7, az), 4.1), az, [ngon(12, 2.3)], "#FF9A2E", lift=0.08, tex="glow")
            sign(m, (*polar(4.7, az), 4.1), az, [turned([(0.3, 0), (1.7, -0.62), (1.7, 0.62)], 60 * i) for i in range(6)], "#FFE08A", lift=0.14, tex="glow")
        m.tube([(4.35, -4.3, 7.8), (4.35, -4.3, 11.6), (5.6, -5.0, 13.0)], [0.42] * 3, RED, sides=6, curve=False, smooth=False, tex="stripes", c2=CREAM, ts=6)

    # the sandwich tower stands in the basket
    x, y = 12.6, -8.0
    z = bread(10.8, 10.6, 13.0, 1.7, 4, x, y)
    ruffle(10.8, 10.6, z, 4, x, y, seed=8, out=0.6)
    chunk(m, turned(octo(10.8, 2), -8, x, y), z + 0.5, z + 1.2, "#FF9CA8", ch=0.1, tex="skin", c2="#D85A78", ts=2)
    cheese(9.8, z + 1.1, 20, x, y)
    z = bread(10.6, 10.4, z + 1.7, 1.5, -5, x, y)
    for i in range(6):
        a = polar(3.9, 60 * i, x, y)
        m.lathe((*a, z - 0.05), [(2.0, 0), (2.0, 0.8)], RED, sides=9, smooth=False, tex="skin", c2=RED2, ts=3)
    ruffle(10.6, 10.4, z + 0.7, -5, x, y, seed=11, out=0.6)
    z = bread(10.8, 10.6, z + 1.25, 22.0 - z - 1.25, 0, x, y, top=True)
    m.tube([(17.1, -12.4, 17), (17.1, -12.4, 26)], [0.25, 0.25], "#E8C080", sides=5, curve=False, tex="wood")
    m.ball((17.1, -12.4, 23.3), (1.1, 1.1, 1.0), "#9CCF3E", detail=1, c2="#4E8A2E")

    # strawberries, a fork and a knife
    for x, y, r, rot in ((0.2, 17.2, 2.4, (70, 0, 40)), (4.0, 19.4, 1.7, (60, 30, -40)), (-20.2, 5.8, 1.6, (70, 0, 120))):
        with moved(m, (x, y, r * 0.95), rot):
            m.lathe((0, 0, 0), [(r * 0.2, -r * 1.25), (r * 0.72, -r * 0.6), (r, r * 0.25), (r * 0.82, r * 0.8), (r * 0.3, r)], RED, sides=9, smooth=False, tex="spots", c2=SUN, ts=6)
            for i in range(6):
                kite(m, (0, 0, r), (*polar(r * 1.05, 60 * i), r * 0.95), r * 0.55, 0.25, GREEN, GREEN2)
    for x, c, c2, fork in ((-18.4, SUN, SUN2, True), (-13.2, BLUE, BLUE2, False)):
        m.box((x, -17.6, 5.0), (2.4, 1.6, 9.6), c, bevel=0.3, taper=(0.7, 0.8), tex="skin", c2=c2)
        m.box((x, -17.6, 11.0), (1.0, 0.8, 3.0), STEEL, bevel=0.1, tex="metal", c2=STEEL2)
        f = [(-0.6, 0), (0.6, 0), (2.1, 1.6), (2.1, 7.6), (1.2, 7.6), (1.1, 3.0), (0.5, 3.0), (0.45, 7.6), (-0.45, 7.6), (-0.5, 3.0), (-1.1, 3.0), (-1.2, 7.6), (-2.1, 7.6), (-2.1, 1.6)]
        k = [(-0.6, 0), (0.6, 0), (1.5, 1.0), (1.6, 5.6), (0.6, 8.8), (-0.9, 9.2)]
        m.plate((x, -17.6, 12.2), f if fork else k, 0.8, STEEL, tex="metal", c2=STEEL2)


S.run()
