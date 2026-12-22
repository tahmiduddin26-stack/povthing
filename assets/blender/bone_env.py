"""World kit for Bone Canyon: red rock strata and the giant fossils that lie in it. Ground is red brown mud with footprints,
the places to stand on are ivory slabs framed with whole bones, accents are lime desert plants and amber."""

import contextlib
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Euler, Matrix, Vector

import kit
from kit import INK, shade

S = kit.Set("bone_env")

BONE, BONE2 = "#F3E6C6", "#C79468"  # fossils
SLAB, SLAB2 = "#EBD9BC", "#C08A70"  # pale stone you stand on
ROCK, ROCK2 = "#A84E38", "#6E2B34"  # canyon strata, dark to light
CLAY, CLAY2 = "#CC6E40", "#93392F"
OCHRE, OCHRE2 = "#E8A25A", "#BE5C36"
MUD, MUD2 = "#8C5A44", "#5E3638"
AMBER, AMBER2 = "#FFB02E", "#D9581E"
GOLD, GOLD2 = AMBER, AMBER2
LIME, LIME2 = "#A6DB3C", "#3F8E3E"
PINK, PINK2 = "#FF7BA8", "#C93A7C"
DARK = "#4A1F2A"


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


def stud(m, loc, out, r=0.22, h=0.2, color=GOLD, sides=5, **kw):
    """Pyramid rivet on a surface."""
    d = Vector(out).normalized()
    e = tuple(math.degrees(x) for x in d.to_track_quat("Z", "Y").to_euler())
    kw.setdefault("tex", "metal")
    kw.setdefault("c2", GOLD2)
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


def tile_cells(seed, seeds, joints=(-8, 0, 8), depth=(4.5, 6.5), gap=0.16):
    """Ground split into cells. Joints meet all four edges at the same mirrored spots, so tiles fit in any turn."""
    rnd = random.Random(seed)
    inner = [[(t + rnd.uniform(-1.3, 1.3), -16 + rnd.uniform(*depth)) for t in joints] for _ in range(4)]
    cells, hole = [], []
    for s in range(4):
        last = turned([inner[s - 1][-1]], -90)[0]
        P = inner[s]
        cells.append(turned([(-16, -16), (joints[0], -16), P[0], last, (-16, joints[0])], 90 * s))
        for a, b, p, q in zip(joints, joints[1:], P, P[1:]):
            cells.append(turned([(a, -16), (b, -16), q, p], 90 * s))
        hole += turned(P, 90 * s)
    return [inset(ccw(c), gap) for c in cells] + shards(seeds, hole, gap)


def rock(m, seed, x, y, r, h, color, n=7, top=0.7, z=0.0, rough=0.16, sx=1.0, sy=1.0, **kw):
    """Chunky boulder: wobbly outline, widest a third of the way up."""
    p = pool(seed, n, r, rough, x, y, sx, sy)
    return loft(m, [(inset(p, r * 0.08), z), (p, z + h * 0.4), (inset(p, r * (1 - top)), z + h)], color, **kw)


bone_ = dict(tex="bone", c2=BONE2)
slab_ = dict(tex="stone", c2=SLAB2)


# ---------------------------------------------------------------------- fossils
def shaft(m, a, b, r, flare=1.45, sides=6, color=BONE, waist=0.16, slim=False, **kw):
    """Straight leg bone: slim shaft that flares into a rounded head at both ends."""
    A, B = Vector(a), Vector(b)
    L = (B - A).length
    e = tuple(math.degrees(x) for x in (B - A).to_track_quat("Z", "Y").to_euler())
    prof = [(r * flare * 0.72, 0), (r * flare, L * waist * 0.5), (r, L * waist * 1.6), (r, L * (1 - waist * 1.6)), (r * flare, L * (1 - waist * 0.5)), (r * flare * 0.72, L)]
    if slim:
        prof = [(r * flare, 0), (r, L * waist * 1.4), (r, L * (1 - waist * 1.4)), (r * flare, L)]
    return m.lathe(A, prof, color, e, sides, smooth=False, **{**bone_, **kw})


def bone_flat(L, w, k):
    """Cartoon bone outline lying along X: length, shaft width, knob width."""
    a, b = L / 2, k / 2
    q = [(-a + b * 1.5, -w / 2), (a - b * 1.5, -w / 2), (a - b * 0.7, -b), (a, -b * 0.75), (a - b * 0.4, 0)]
    up = [(x, -y) for x, y in q[:4]][::-1]
    left = [(-a + b * 0.4, 0), (-a, -b * 0.75), (-a + b * 0.7, -b)]
    return q + up + [(-a + b * 0.7, b), (-a, b * 0.75)] + left


TOE = [(-0.14, -0.5), (0.14, -0.5), (0.24, -0.12), (0.5, 0.1), (0.62, 0.44), (0.3, 0.26), (0.17, 0.16), (0.16, 0.36), (0, 0.72), (-0.16, 0.36), (-0.17, 0.16), (-0.3, 0.26), (-0.62, 0.44), (-0.5, 0.1), (-0.24, -0.12)]


def footprint(m, x, y, z, size, turn=0.0, color=LIME, **kw):
    """Three-toed dinosaur track, toes towards +Y before turn."""
    return decal(m, turned(TOE, turn, x, y, size), z, color, **kw)


def ammonite(m, x, y, z, r, color, groove, ribs=14):
    """Fossil spiral seen from above."""
    decal(m, ngon(14, r, x, y), z, groove, tex="stone", c2=DARK)
    n, path, w = 22, [], []
    for i in range(n + 1):
        t = i / n
        k = 0.08 + 0.92 * (t**1.35)
        path.append(polar(r * 0.8 * k, 40 + 760 * t, x, y))
        w.append(r * (0.12 + 0.24 * t))
    return ribbon(m, path, w, z + 0.03, color, tex="bone", c2=shade(color, 0.6), ts=1.4)


def plant(m, x, y, h=1.6, n=5, seed=1, color=LIME, z=0.0):
    """Spiky desert succulent."""
    r = random.Random(seed)
    for i in range(n):
        a = 360 * i / n + r.uniform(-15, 15)
        k = h * r.uniform(0.75, 1.1)
        p, q, e = polar(0.1, a, x, y), polar(k * 0.42, a, x, y), polar(k * 0.8, a, x, y)
        m.tube([(*p, z - 0.1), (*q, z + k * 0.62), (*e, z + k)], [k * 0.12, k * 0.17, 0.0], color if i % 2 else shade(color, 0.86), sides=3, curve=False, smooth=False, tex="leaf", c2=LIME2)
    return m


def ledge(m, w, d, z0, z1, seed, color, c2, lip=0.25, ends=True):
    """Rock layer 16 long whose ends never change, so walls join."""
    r = random.Random(seed)
    xs = (-8, -4.8, -1.4, 2.2, 5.2, 8)
    f = [d / 2 + (0 if abs(x) == 8 else r.uniform(-0.35, 0.3)) for x in xs]
    b = [d / 2 + (0 if abs(x) == 8 else r.uniform(-0.35, 0.3)) for x in xs]

    def line(k):
        return [(x, -y + k) for x, y in zip(xs, b)] + [(x, y - k) for x, y in zip(xs[::-1], f[::-1])]

    return loft(m, [(line(0), z0), (line(lip), z1)], color, tex="stone", c2=c2, ts=1.1)


# ---------------------------------------------------------------------- ground and walls
@S.model(tris=300, res=1024)
def BoneTile(m):
    m.piece("Body")
    loft(m, [(rect(32, 32), 0), (rect(32, 32), 1.76)], "#5C3434", tex="stone", c2="#3E2229", ts=4)
    seeds = [(-5.5, -5.5), (3.5, -6), (-6.4, 1.2), (1.2, 0.2), (7, 2.6), (-3.2, 7), (3.4, 7.2)]
    tints = ["#8C5A44", "#83523F", "#94624A", "#7C4C3C", "#8F5B40"]
    for i, c in enumerate(tile_cells(7, seeds, gap=0.17)):
        chunk(m, c, 1.66, 2.0, tints[i * 2 % 5], ch=0.14, tex="stone" if i % 4 == 1 else "skin", c2=MUD2 if i % 4 == 1 else "#6E4038", ts=2.4 if i % 4 == 1 else 4)
    # a walk of footprints across the mud, and a small fossil
    for x, y, t in ((-9.4, -8.6, -38), (-4.4, -5.8, -62), (0.6, -1.4, -35), (5.6, 2.2, -52)):
        footprint(m, x, y, 2.03, 3.0, t, "#6B4140", tex="skin", c2="#552F34", ts=4)
    spine = [(-9.6, 9.3), (-7.6, 7.6), (-5.0, 6.8), (-2.4, 7.2)]
    ribbon(m, spine, [0.25, 0.5, 0.55, 0.2], 2.05, "#C9A27C", tex="bone", c2="#96674E", ts=3)
    for i, (x, y) in enumerate(((-7.9, 7.8), (-6.6, 7.2), (-5.2, 6.8), (-3.9, 6.9))):
        k = (1.3, 1.8, 1.7, 1.1)[i]
        for s in (-1, 1):
            ribbon(m, [(x, y), (x + 0.5, y + s * k * 0.7), (x + 0.1, y + s * k * 1.25)], [0.36, 0.34, 0.12], 2.04, "#BD9470", tex="bone", c2="#96674E", ts=3)


@S.model(tris=500)
def BoneWall(m):
    m.piece("Body")
    ledge(m, 16, 4.5, 0, 2.2, 1, ROCK, ROCK2)
    ledge(m, 16, 4.1, 2.0, 3.5, 2, OCHRE, OCHRE2)
    ledge(m, 16, 3.8, 3.3, 5.6, 3, CLAY, CLAY2)
    ledge(m, 16, 3.5, 5.4, 6.4, 4, SLAB, OCHRE2)
    ledge(m, 16, 3.2, 6.2, 7.7, 5, ROCK, ROCK2, lip=0.4)
    # backbone along the crest, its ribs hugging the rock on both faces
    for i, x in enumerate((-6, -2, 2, 6)):
        loft(m, [(rect(3.1, 1.6, x), 7.4), (rect(3.4, 2.1, x), 8.1), (rect(2.3, 1.0, x), 8.7)], BONE, **bone_)
        m.lathe((x, 0, 8.5), [(0.5, 0), (0.16, 1.0)], BONE, sides=4, smooth=False, **bone_)
        for s in (-1, 1):
            k = 2.0 + 0.7 * (i % 2)
            m.tube([(x, s * 0.7, 8.1), (x, s * 1.95, 7.3), (x + 0.1, s * 2.3, 5.0), (x + 0.3, s * 2.25, k)], [0.5, 0.58, 0.52, 0.2], BONE, sides=4, curve=False, smooth=False, **bone_)


# ---------------------------------------------------------------------- pillars
def skirt(m, levels, band=OCHRE):
    """Layered rock under a platform."""
    cols = ((ROCK, ROCK2), (OCHRE, OCHRE2), (CLAY, CLAY2))
    for i, (a, z0, b, z1) in enumerate(levels):
        c, c2 = cols[i % 3]
        loft(m, [(octo(a, a * 0.27), z0), (octo(b, b * 0.27), z1)], c, tex="stone", c2=c2)


@S.model(tris=500)
def BoneCap(m):
    m.piece("Body")
    skirt(m, [(9.2, 0, 10.0, 1.0), (10.4, 0.9, 10.9, 1.7), (11.2, 1.6, 11.2, 2.78)])
    for k in range(4):
        a = 90 * k
        chunk(m, turned(bone_flat(7.6, 1.15, 1.9), a, *polar(5.05, a - 90)), 1.9, 3.0, BONE, ch=0.18, drop=0.25, **bone_)
        # rough stone in the corner, between two bone heads
        chunk(m, turned([(-1.25, -0.9), (1.25, -0.9), (1.7, 0.75), (-1.7, 0.75)], a + 135, *polar(5.75, a + 45)), 2.0, 2.95, CLAY, ch=0.16, drop=0.2, tex="stone", c2=CLAY2)
    f, mid = octo(8.7, 2.55), octo(4.9, 1.43)
    for i in range(8):
        j = (i + 1) % 8
        chunk(m, inset([f[i], f[j], mid[j], mid[i]], 0.07), 2.79, 3.0, (SLAB, "#F4E7D0")[i % 2], ch=0.1, ts=0.8, **slab_)
    ammonite(m, 0, 0, 3.03, 2.3, AMBER, "#8A3B32")


@S.model(tris=250)
def BoneColumn(m):
    m.piece("Body")
    for i, (z0, z1, w, c, c2) in enumerate(((0.4, 2.7, 7.3, ROCK, ROCK2), (2.7, 4.2, 6.8, OCHRE, OCHRE2), (4.2, 7.6, 7.1, CLAY, CLAY2))):
        loft(m, [(octo(w, 2.0), z0), (octo(w - 0.3, 1.9), z1)], c, tex="stone", c2=c2)
    for z0, z1, c in ((0, 0.65, uncool(BONE)), (7.35, 8, BONE)):
        o, i = octo(9, 2.6), octo(8.5, 2.4)
        loft(m, [(o, 0), (o, 0.35), (i, 0.65)] if not z0 else [(i, z0), (o, z0 + 0.3), (o, z1)], c, **bone_)
    for k in range(4):
        x, y = polar(4.0, 45 + 90 * k)
        shaft(m, (x, y, 0.45), (x, y, 7.55), 0.82, flare=1.4, sides=5, slim=True)


@S.model(tris=800)
def BoneTower(m):
    m.piece("Body")
    skirt(m, [(9.2, 0, 10.4, 1.5), (10.9, 1.4, 11.8, 2.8), (12.1, 2.7, 13.0, 5.7)])
    for k in range(4):
        a = 90 * k
        chunk(m, turned(bone_flat(8.2, 1.3, 2.2), a, *polar(5.95, a - 90)), 4.7, 6.0, BONE, ch=0.2, drop=0.28, **bone_)
        # jaw of teeth hanging under every side
        for t in (-2.0, 0, 2.0):
            m.lathe((*turned([(t, -6.35)], a)[0], 4.95), [(0.78, 0), (0, -2.1 if t == 0 else -1.7)], "#FFF6E0", sides=4, smooth=False, tex="bone", c2=BONE2)
        # curved horn on the corner, set in a rock
        q = a + 45
        chunk(m, turned(octo(3.1, 0.8, 2.5), q + 90, *polar(6.95, q)), 4.2, 6.45, ROCK, ch=0.5, tex="stone", c2=ROCK2)
        pts = [(*polar(7.0, q), 6.0), (*polar(8.0, q), 7.0), (*polar(8.0, q), 8.1), (*polar(7.0, q), 8.95)]
        m.tube(pts, [0.98, 0.8, 0.5, 0.0], BONE, sides=4, smooth=False, tex="stripes", c2="#E0A060", ts=2.2)
    f, mid = octo(9.7, 2.85), octo(6.6, 1.93)
    for i in range(8):
        j = (i + 1) % 8
        chunk(m, inset([f[i], f[j], mid[j], mid[i]], 0.08), 5.65, 6.0, (SLAB, "#F4E7D0")[i % 2], ch=0.12, ts=0.9, **slab_)
    chunk(m, inset(mid, 0.05), 5.65, 5.98, AMBER, ch=0.12, tex="stone", c2=AMBER2, ts=0.8)
    decal(m, ngon(12, 2.85), 6.01, "#8A3B32", tex="stone", c2=DARK)
    # friendly skull badge
    half = [(0, -2.2), (0.75, -2.15), (0.95, -1.2), (1.05, -0.5), (1.9, 0.0), (2.05, 0.95), (1.45, 1.8), (0.6, 2.15), (0, 2.2)]
    decal(m, half + [(-x, y) for x, y in half[1:-1]][::-1], 6.05, BONE, **bone_)
    for s in (-1, 1):
        decal(m, turned(ngon(7, 0.58), 0, s * 1.0, 0.75), 6.08, DARK, tex="plain")
        decal(m, [(s * 0.2, -1.35), (s * 0.5, -1.2), (s * 0.45, -0.75), (s * 0.18, -0.95)], 6.08, DARK, tex="plain")


# ---------------------------------------------------------------------- moving platforms
@S.model(tris=500)
def BoneBouncer(m):
    """Hide drum stretched in a ring of bones."""
    m.piece("Body")
    loft(m, [(octo(7.6, 2.1), 0), (octo(7.8, 2.2), 0.5), (octo(6.8, 1.9), 0.95)], ROCK, tex="stone", c2=ROCK2)
    for k in range(8):
        a = 45 * k + 22.5
        shaft(m, (*polar(3.35, a), 0.5), (*polar(3.6, a), 2.35), 0.4, flare=1.5, sides=5, waist=0.24, slim=True)
    m.piece("Extra", joint=(0, 0, 0.8))
    m.lathe((0, 0, 0), [(2.75, 0.8), (2.95, 1.6), (2.8, 2.35)], "#F08A34", sides=12, smooth=False, tex="spots", c2="#7E2E2C", ts=1.7)
    m.lathe((0, 0, 0), [(2.75, 2.2), (3.2, 2.35), (3.2, 2.65), (2.95, 2.85)], BONE, sides=12, smooth=False, **bone_)
    m.lathe((0, 0, 0), [(2.6, 2.8), (2.45, 3.0)], LIME, sides=12, smooth=False, tex="skin", c2="#5DB544")
    footprint(m, 0, -0.15, 3.04, 2.9, 0, "#FFF3D6", tex="bone", c2="#E3C48C")


@S.model(tris=400)
def BoneMover(m):
    """Stone sled rolling on three leg bones."""
    m.piece("Body")
    for x in (-3.7, 0, 3.7):
        shaft(m, (x, -4.0, 0.53), (x, 4.0, 0.53), 0.42, flare=1.45, sides=6, waist=0.1)
    loft(m, [(octo(10.6, 1.2, 5.8), 0.75), (octo(11.6, 1.4, 6.9), 1.15), (octo(11.6, 1.4, 6.9), 1.65), (octo(11.2, 1.3, 6.5), 1.8)], CLAY, tex="stone", c2=CLAY2)
    for i, x in enumerate((-3.75, 0, 3.75)):
        p = rect(3.55, 5.9, x) if x == 0 else ([(x - 1.77, -2.95), (x + 0.75, -2.95), (x + 1.6, -2.1), (x + 1.6, 2.1), (x + 0.75, 2.95), (x - 1.77, 2.95)] if x > 0 else [(x + 1.77, -2.95), (x - 0.75, -2.95), (x - 1.6, -2.1), (x - 1.6, 2.1), (x - 0.75, 2.95), (x + 1.77, 2.95)])
        chunk(m, p, 1.65, 2.0, SLAB if i != 1 else "#F4E7D0", ch=0.12, **slab_)
    for s in (-1, 1):
        for x in (2.6, 4.1):
            decal(m, [(s * (x + 0.95), 0), (s * (x - 0.05), 1.75), (s * (x - 0.85), 1.75), (s * (x + 0.1), 0), (s * (x - 0.85), -1.75), (s * (x - 0.05), -1.75)], 2.03, LIME, tex="skin", c2="#5DB544")
    footprint(m, 0, 0, 2.03, 2.6, -90, AMBER, tex="skin", c2=AMBER2)


@S.model(tris=350)
def BoneCrumble(m):
    """Dried mud plates about to drop, old bones showing in the cracks."""
    m.piece("Body")
    rnd = random.Random(5)
    edge = pool(9, 11, 4.0, 0.05)
    edge = [(max(-4, min(4, x * 1.12)), max(-4, min(4, y * 1.12))) for x, y in edge]
    loft(m, [(inset(edge, 2.1), 0), (inset(edge, 1.0), 0.5), (inset(edge, 0.5), 1.3)], "#7A2A2C", tex="lava", c2="#C2452E", ts=0.9)
    seeds = [(-2.9, -2.7), (0.3, -3.0), (3.0, -2.2), (-3.1, 0.6), (-0.5, -0.4), (2.6, 0.9), (-1.8, 3.1), (1.3, 3.2)]
    for i, cell in enumerate(shards(seeds, edge, 0.19)):
        c = ("#E8B384", "#DB9E6E", "#F0C397")[i % 3]
        loft(m, [(inset(cell, 0.3), 0.75 + rnd.uniform(-0.2, 0.15)), (cell, 1.7), (inset(cell, 0.16), 2.0)], c, tex="stone", c2="#8E3A34", ts=1.3)
    for a, b in (((-3.9, -1.5, 0.95), (-0.6, -1.9, 1.5)), ((1.0, 1.0, 1.5), (3.9, 3.0, 0.95))):
        shaft(m, a, b, 0.3, flare=1.5, sides=5)


@S.model(tris=800)
def BoneCannon(m):
    m.piece("Body")
    loft(m, [(octo(6.6, 1.6, 7.6), 0), (octo(6.8, 1.7, 7.8), 0.6), (octo(6.0, 1.5, 7.0), 1.1)], ROCK, tex="stone", c2=ROCK2)
    loft(m, [(octo(5.4, 1.3, 6.2), 1.0), (octo(5.0, 1.2, 5.8), 1.5)], OCHRE, tex="stone", c2=OCHRE2)
    for s in (-1, 1):
        shaft(m, (s * 2.75, -2.6, 0.9), (s * 2.95, 0.2, 4.1), 0.5, sides=6)
        shaft(m, (s * 2.75, 2.5, 0.9), (s * 2.95, -0.2, 4.1), 0.5, sides=6)
        m.lathe((s * 2.5, 0, 3.8), [(1.05, 0), (1.05, 1.0), (0.75, 1.32)], AMBER, rot=(0, 90 * s, 0), sides=8, smooth=False, tex="metal", c2=AMBER2)
    m.piece("Head", joint=(0, 0, 3.8))
    with moved(m, (0, 0, 3.8), (-50, 0, 0)):
        # hollow leg bone: two round heads at the breech, wide mouth
        m.lathe((0, 0, 0), [(0, -2.6), (1.3, -2.45), (2.1, -1.5), (2.15, 0.6), (2.4, 2.6), (2.75, 3.3), (2.75, 3.9), (2.45, 4.1), (2.0, 3.9), (1.95, 0.7), (0, 0.6)], BONE, sides=12, smooth=False, **bone_)
        m.lathe((0, 0, 0.55), [(1.97, 0), (1.95, 0.3)], AMBER, sides=12, smooth=False, tex="glow")
        for z in (-0.9, 1.3):
            hoop(m, [(ngon(12, 2.05), z), (ngon(12, 2.45), z + 0.12), (ngon(12, 2.45), z + 0.6), (ngon(12, 2.05), z + 0.72)], "#F08A34", tex="spots", c2="#7E2E2C", ts=1.6)
        # skull riding on the barrel, its snout over the mouth
        with moved(m, (0, -2.25, 2.3), scale=0.9):
            m.ball((0, -0.75, -0.6), (1.65, 1.15, 1.35), BONE, soft="k", **bone_)
            m.ball((0, -0.7, 1.2), (1.15, 0.85, 1.6), BONE, soft="k", **bone_)
            m.ball((0, -0.75, 2.3), (0.95, 0.7, 0.7), BONE, soft="k", **bone_)
            for s in (-1, 1):
                m.ball((s * 0.95, -1.25, 0.05), (0.5, 0.42, 0.55), DARK, detail=1, tex="glow")
                m.ball((s * 0.4, -1.32, 2.45), (0.17, 0.12, 0.24), DARK, detail=1, tex="glow")
                for z in (1.2, 1.95):
                    m.cone((s * 0.98, 0.0, z), 0.26, 0.9, "#FFF8E8", rot=(-90, 0, 0), sides=4, tex="bone")
            m.cone((0.36, 0.05, 2.75), 0.26, 0.9, "#FFF8E8", rot=(-90, 0, 0), sides=4, tex="bone")
            m.cone((-0.36, 0.05, 2.75), 0.26, 0.9, "#FFF8E8", rot=(-90, 0, 0), sides=4, tex="bone")


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def BonePropRibs(m):
    """The tall one: a giant ribcage still standing in the sand."""
    m.piece("Body")
    loft(m, [(pool(2, 12, 5.2, 0.08, sx=0.95, sy=1.08), 0), (pool(2, 12, 4.4, 0.08, sx=0.95, sy=1.08), 0.55), (pool(2, 12, 2.6, 0.08, sx=0.95, sy=1.08), 0.9)], CLAY, tex="skin", c2=CLAY2, smooth=True)
    for i, (y, h) in enumerate(((-3.6, 8.4), (-1.2, 11.0), (1.3, 9.8), (3.6, 7.0))):
        k = h / 10
        for s in (-1, 1):
            t = 0.5 if s > 0 else 0.0
            pts = [(s * 2.7 * k, y, 0.2), (s * 4.0 * k, y - 0.1, h * 0.3), (s * 3.9 * k, y - 0.1, h * 0.62), (s * 2.5 * k, y + 0.1, h * 0.88), (s * 0.75, y + 0.35, h - t)]
            m.tube(pts, [0.8 * k, 0.76 * k, 0.66 * k, 0.46 * k, 0.14], BONE, sides=4, curve=False, smooth=False, **bone_)
        loft(m, [(octo(1.7, 0.4, 1.7, 0, y), 0.5), (octo(1.5, 0.35, 1.4, 0, y), 1.5)], "#E8D4AC", **bone_)
        m.lathe((0, y, 1.4), [(0.4, 0), (0.12, 0.9)], BONE, sides=4, smooth=False, **bone_)
    plant(m, -3.9, 3.6, 1.9, seed=3, z=0.4)
    plant(m, 3.9, -3.7, 1.5, seed=5, z=0.4)


@S.model(tris=500)
def BonePropSkull(m):
    """Huge friendly skull with a flower on its head."""
    m.piece("Body")
    rock(m, 4, 0, -0.2, 3.3, 1.5, ROCK, n=9, top=0.82, sy=1.1, tex="stone", c2=ROCK2)
    B = dict(soft="k", **bone_)
    m.ball((0, -1.2, 3.7), (2.1, 1.7, 1.75), BONE, **B)
    m.ball((0, 1.2, 3.0), (1.45, 2.0, 1.15), BONE, **B)
    m.ball((0, 2.6, 2.95), (1.15, 0.9, 0.95), BONE, **B)
    for s in (-1, 1):
        m.ball((s * 1.45, 0.0, 4.35), (0.75, 0.85, 0.65), BONE, **B)  # brow
        m.ball((s * 1.35, 0.55, 3.75), (0.62, 0.66, 0.66), DARK, detail=1, tex="glow")
        m.ball((s * 0.5, 2.95, 3.62), (0.2, 0.3, 0.24), DARK, detail=1, tex="glow")
        for i, y in enumerate((0.9, 1.7, 2.5)):
            m.cone((s * (1.2 - 0.12 * i), y, 1.95), 0.3, 0.95, "#FFF8E8", rot=(180, 0, 0), sides=4, tex="bone")
    for x in (-0.4, 0.4):
        m.cone((x, 3.2, 2.05), 0.28, 0.85, "#FFF8E8", rot=(180, 0, 0), sides=4, tex="bone")
    loft(m, [([(-1.5, -1.6), (1.5, -1.6), (1.15, 2.6), (0.5, 3.2), (-0.5, 3.2), (-1.15, 2.6)], 1.0), ([(-1.6, -1.6), (1.6, -1.6), (1.25, 2.7), (0.55, 3.35), (-0.55, 3.35), (-1.25, 2.7)], 1.75)], "#E8D4AC", **bone_)
    for i in range(6):  # flower
        a = 60 * i
        chunk(m, turned([(0.2, -0.16), (0.75, -0.34), (1.05, 0), (0.75, 0.34), (0.2, 0.16)], a, -0.75, -1.2), 4.9, 5.6, PINK if i % 2 else "#FF9CC0", ch=0.06, tex="skin", c2=PINK2)
    m.lathe((-0.75, -1.2, 5.3), [(0.42, 0), (0.36, 0.45)], AMBER, sides=6, smooth=False, tex="plain")
    plant(m, 2.9, 1.6, 1.6, seed=2)
    plant(m, -3.0, -1.4, 1.4, seed=8)


@S.model(tris=500)
def BonePropHoodoo(m):
    """Balanced rock: layers worn by the wind, one boulder on top."""
    m.piece("Body")
    layers = [(2.6, 2.4, 0, 1.3, ROCK, ROCK2), (2.0, 1.8, 1.2, 2.3, OCHRE, OCHRE2), (1.55, 1.35, 2.2, 3.9, CLAY, CLAY2), (1.6, 1.45, 3.8, 4.5, SLAB, SLAB2), (1.2, 1.05, 4.4, 5.7, ROCK, ROCK2)]
    for i, (r0, r1, z0, z1, c, c2) in enumerate(layers):
        x, y = 0.18 * i, -0.08 * i
        loft(m, [(pool(20 + i, 8, r0 * 0.94, 0.08, x, y), z0), (pool(20 + i, 8, r0, 0.08, x, y), (z0 + z1) / 2), (pool(20 + i, 8, r1 * 0.9, 0.08, x, y), z1)], c, tex="stone", c2=c2, ts=0.9)
    p = pool(31, 9, 2.5, 0.09, 0.75, -0.2, 1.1, 0.95)
    loft(m, [(inset(p, 1.1), 5.5), (p, 6.4), (inset(p, 0.1), 7.0), (inset(p, 0.9), 7.75)], OCHRE, tex="stone", c2=OCHRE2, ts=0.8)
    p = pool(32, 7, 1.3, 0.09, 0.6, -0.2)
    loft(m, [(p, 7.6), (inset(p, 0.35), 8.15)], SLAB, **slab_)
    rock(m, 6, -2.3, 1.7, 1.0, 1.1, CLAY, tex="stone", c2=CLAY2)
    rock(m, 8, 2.4, 1.5, 0.75, 0.8, OCHRE, tex="stone", c2=OCHRE2)
    shaft(m, (-1.0, 2.1, 0.5), (1.5, 2.6, 0.45), 0.3, flare=1.55, sides=5)
    plant(m, 2.5, -1.4, 1.7, seed=4)
    plant(m, -2.4, -0.9, 1.4, seed=6)


@S.model(tris=500)
def BonePropNest(m):
    """Dinosaur nest, one egg has already hatched."""
    m.piece("Body")
    m.lathe((0, 0, 0), [(3.0, 0), (3.35, 0.6), (2.9, 1.25), (2.3, 1.15), (1.9, 0.6), (0, 0.5)], "#B8743E", sides=12, smooth=False, tex="wood", c2="#6E3530", ts=1.2)
    r = random.Random(3)
    for i in range(9):  # sticks
        a = 40 * i + r.uniform(-8, 8)
        p, q = polar(3.15, a - 24), polar(3.0, a + 24)
        bar(m, (*p, 0.75 + r.uniform(-0.2, 0.3)), (*q, 1.15 + r.uniform(-0.2, 0.3)), 0.3, "#D79A58" if i % 2 else "#8E4E38", sides=3, tex="wood", c2="#6E3530")
    for x, y, z, k, c, c2, rx, ry in ((-0.95, -0.55, 1.7, 1.0, "#8FE0C8", "#2F9A9A", 10, -14), (1.0, -0.6, 1.6, 0.92, "#FFD479", "#E0702E", 8, 16), (0.05, 1.05, 1.5, 0.85, "#F6B5C8", "#C94F86", -14, 0)):
        prof = [(0, -1.15), (0.72, -0.85), (1.0, -0.15), (0.82, 0.65), (0.4, 1.2), (0, 1.35)]
        m.lathe((x, y, z), [(a * k, b * k) for a, b in prof], c, rot=(rx, ry, 0), sides=8, smooth=True, tex="spots", c2=c2, ts=0.75)
    # empty shell beside the nest
    bm_out = [polar(0.95, 45 * i) for i in range(8)]
    zig = [1.25 if i % 2 else 0.8 for i in range(8)]
    bm = bmesh.new()
    rows = []
    for k, zf in ((0.5, lambda i: 0.0), (1.0, lambda i: 0.45), (0.98, lambda i: zig[i]), (0.78, lambda i: zig[i] - 0.05), (0.72, lambda i: 0.35)):
        rows.append([bm.verts.new((x * k + 3.1, y * k + 2.3, zf(i))) for i, (x, y) in enumerate(bm_out)])
    for a, b in zip(rows, rows[1:]):
        for i in range(8):
            bm.faces.new((a[i], a[(i + 1) % 8], b[(i + 1) % 8], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), "#F6EBD2", tex="spots", c2="#6FC3D8", ts=0.7, smooth=False)


@S.model(tris=500)
def BonePropAmmonite(m):
    """Big spiral shell leaning on a rock."""
    m.piece("Body")
    rock(m, 14, 0, -0.9, 2.5, 1.7, ROCK, n=8, top=0.7, sx=1.25, tex="stone", c2=ROCK2)
    rock(m, 15, 2.5, 0.5, 0.9, 0.9, OCHRE, tex="stone", c2=OCHRE2)
    n, pts, rr = 17, [], []
    for i in range(n + 1):
        t = i / n
        k = 0.06 + 0.94 * t**1.3
        a = 100 + 810 * t
        x, z = polar(1.95 * k, a)
        pts.append((x, 0, z))
        rr.append(0.2 + 0.78 * t**1.15)
    with moved(m, (0, 0.55, 2.85), (28, 0, 0)):
        rings = []
        for (x, _, z), r in zip(pts, rr):
            d = Vector((x, 0, z)).normalized()
            rings.append([Vector((x, 0, z)) + d * r * math.cos(rad(60 * j + 30)) + Vector((0, 1.15 * r * math.sin(rad(60 * j + 30)), 0)) for j in range(6)])
        for i in range(n):  # one band per rib, alternating colours, sharing the ring between them
            bm = bmesh.new()
            u, v = [[bm.verts.new(p) for p in ring] for ring in rings[i : i + 2]]
            for j in range(6):
                bm.faces.new((u[j], u[(j + 1) % 6], v[(j + 1) % 6], v[j]))
            bm.faces.new(u[::-1])
            bm.faces.new(v)
            m._add(bm, (0, 0, 0), (0, 0, 0), (AMBER, "#F6DDB0")[i % 2], tex="bone", c2=(AMBER2, "#D98A4A")[i % 2], smooth=False)
        d = (Vector(pts[-1]) - Vector(pts[-2])).normalized()
        e = tuple(math.degrees(q) for q in d.to_track_quat("Z", "Y").to_euler())
        m.lathe(Vector(pts[-1]) - d * 0.12, [(1.12, 0), (1.12, 0.3), (0.8, 0.32)], BONE, rot=e, sides=8, smooth=False, **bone_)
        m.lathe(Vector(pts[-1]) + d * 0.1, [(0.82, 0), (0.78, 0.14)], DARK, rot=e, sides=8, smooth=False, tex="glow")
    plant(m, -2.6, 0.7, 1.6, seed=9)


S.run()
