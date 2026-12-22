"""World kit for Crystal Glacier: everything grows in six-sided crystals under an aurora. Ground is deep ice blue, the places
to stand on are near-white ice with thick snow rims, the accents are aurora mint, violet and pink. No wood, no boats."""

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

S = kit.Set("glacier_env")

SNOW, SNOW2 = "#F8FBFF", "#B4C8F4"
PALE, PALE2 = "#D4F1FF", "#86BCEE"  # polished ice you stand on
ICE, ICE2 = "#7FD6FF", "#2C74DC"
DEEP, DEEP2 = "#3B78DC", "#233A9C"
VIO, VIO2 = "#B48AFF", "#6638D2"
MINT, MINT2 = "#74F7CB", "#1BA3B4"
PINK, PINK2 = "#FF94DC", "#B046DC"
GOLD, GOLD2 = MINT, MINT2
AURORA = ((MINT, MINT2), (VIO, VIO2), (PINK, PINK2))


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


snow_ = dict(tex="skin", c2=SNOW2, ts=1.2)
ice_ = dict(tex="crystal", c2=ICE2)
pale_ = dict(tex="crystal", c2=PALE2)


# ---------------------------------------------------------------------- ice shapes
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


def icicles(m, a, b, z, n, r=0.26, h=1.1, seed=3):
    q = random.Random(seed)
    for i in range(n):
        t = (i + 0.5) / n
        m.lathe((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z), [(r * q.uniform(0.8, 1.2), 0), (0, -h * q.uniform(0.6, 1.15))], "#C8F2FF", sides=4, smooth=False, tex="crystal", c2=ICE2)


def bank(m, d, h, seed, color=SNOW, x=8.0, **kw):
    """Snow drift 16 long whose ends never change."""
    r = random.Random(seed)
    xs = (-x, -5.2, -2.6, 0.4, 3.2, 5.6, x)
    k = [1.0 if abs(q) == x else r.uniform(0.86, 1.0) for q in xs]
    t = [h if abs(q) == x else h * r.uniform(0.7, 1.35) for q in xs]
    bm = bmesh.new()
    rows = []
    for q, a, b in zip(xs, k, t):
        rows.append([bm.verts.new((q, y * d / 2 * a, z * b)) for y, z in ((-1, 0), (-0.93, 0.55), (-0.6, 1.0), (0.6, 1.0), (0.93, 0.55), (1, 0))])
    for a, b in zip(rows, rows[1:]):
        for i in range(6):
            bm.faces.new((a[i], a[(i + 1) % 6], b[(i + 1) % 6], b[i]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1][::-1])
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=True, **{**snow_, **kw})


def drift(m, seed, r, h, n=11, x=0.0, y=0.0, sx=1.0, sy=1.0, color=SNOW):
    """Round snow mound under a prop."""
    p = pool(seed, n, r, 0.09, x, y, sx, sy)
    return loft(m, [(p, 0), (inset(p, r * 0.07), h * 0.6), (inset(p, r * 0.3), h)], color, **{**snow_, "smooth": True})


# ---------------------------------------------------------------------- ground and walls
@S.model(tris=300, res=1024)
def GlacierTile(m):
    m.piece("Body")
    loft(m, [(rect(32, 32), 0), (rect(32, 32), 1.76)], "#2C4F9E", tex="stone", c2="#1D3278", ts=4)
    seeds = [(-5.5, -5.0), (4.6, -6.2), (-6.6, 3.6), (0.4, 0.6), (6.6, 2.4), (0.6, 7.6)]
    tints = [("#4C8CC8", "#3A6DB8"), ("#4682C0", "#3A5FB0"), ("#5496CC", "#3E78BE"), ("#5A84CE", "#4A5FBC"), ("#479AC4", "#3A74B8")]
    for i, c in enumerate(tile_cells(11, seeds, depth=(4.5, 7.5), gap=0.15)):
        q, q2 = tints[i * 3 % 5]
        cracked = i % 5 == 1
        chunk(m, c, 1.66, 2.0, q, ch=0.15, tex="stone" if cracked else "skin", c2="#7FBCE4" if cracked else q2, ts=2.2 if cracked else 3)
    # stars of cracks and a dusting of snow
    for x, y, r, t in ((0.6, 0.2, 3.4, 10), (-10.4, 9.6, 2.4, 40)):
        for i in range(5):
            a = t + 72 * i
            ribbon(m, [(x, y), polar(r * 0.5, a + 10, x, y), polar(r * (0.75 + 0.25 * (i % 2)), a - 4, x, y)], [0.24, 0.17, 0.03], 2.03, "#A4D4F0", tex="plain")
    for k, (x, y, r, sx, sy) in enumerate(((6.8, 6.6, 2.5, 1.35, 0.8), (-6.4, -7.0, 2.2, 0.9, 1.3))):
        p = pool(40 + k, 9, r, 0.16, x, y, sx, sy)
        chunk(m, p, 1.95, 2.14, "#9CC4E6", ch=0.4, tex="skin", c2="#76A4D8", ts=3)


@S.model(tris=500)
def GlacierWall(m):
    m.piece("Body")
    bank(m, 5.0, 1.3, 2)
    loft(m, [(rect(16, 2.9), 0.6), (rect(16, 2.3), 3.7), (rect(16, 1.5), 4.4)], DEEP, tex="crystal", c2=DEEP2)
    r = random.Random(6)
    cols = [(ICE, ICE2), (VIO, VIO2), (ICE, ICE2), (DEEP, DEEP2), (MINT, MINT2), (ICE, ICE2), (PINK, PINK2), (ICE, ICE2)]
    for i, (x, h) in enumerate(((-6.45, 7.0), (-4.7, 8.6), (-2.6, 7.4), (-0.6, 9.3), (1.5, 7.8), (3.4, 9.0), (5.1, 7.2), (6.5, 6.6))):
        shard(m, (x, r.uniform(-0.25, 0.25), 0.6), 1.42 + 0.1 * (h - 7), h - 0.6, cols[i], az=0 if i % 2 else 180, tilt=r.uniform(1, 5), turn=r.uniform(0, 60), belly=0.72)
    for s in (-1, 1):
        for i, (x, h) in enumerate(((-6.6, 3.6), (-3.6, 4.9), (-0.9, 3.4), (2.4, 5.0), (6.0, 4.1))):
            j = i if s > 0 else i + 2
            shard(m, (x * s, s * 1.2, 0.7), 0.88, h, cols[(j * 3 + 1) % 8], az=90 * s, tilt=9 + 3 * (i % 2), turn=17 * i, sides=5, sink=0.3)


# ---------------------------------------------------------------------- pillars
def deck(m, w, z, rimw, mid, cols):
    """Walking surface all platforms share: snow rim, six pale plates, coloured heart with a snowflake."""
    o, f, c = hexa(w), hexa(w - 2 * rimw), hexa(mid)
    rim(m, o, f, z - 1.0, z, SNOW, ch=0.24, **snow_)
    for i in range(6):
        j = (i + 1) % 6
        chunk(m, inset(ccw([f[i], f[j], c[j], c[i]]), 0.07), z - 0.3, z, (PALE, "#E6F8FF")[i % 2], ch=0.1, tex="crystal", c2=PALE2, ts=0.8)
    chunk(m, inset(c, 0.06), z - 0.3, z, cols[0], ch=0.1, tex="crystal", c2=cols[1])
    flake(m, 0, 0, z + 0.03, mid * 0.39, turn=30)


@S.model(tris=500)
def GlacierCap(m):
    m.piece("Body")
    loft(m, [(hexa(9.0), 0), (hexa(10.2), 0.9), (hexa(11.3), 2.68)], ICE, **ice_)
    deck(m, 12, 3.0, 1.0, 5.2, (VIO, VIO2))
    o = hexa(11.4)
    for i in range(6):
        icicles(m, o[i], o[(i + 1) % 6], 2.1, 3, seed=i)


@S.model(tris=250)
def GlacierColumn(m):
    m.piece("Body")
    a, b = hexa(9), hexa(8.0)
    loft(m, [(b, 0.3), (b, 7.7)], "#64BEF6", **ice_)
    loft(m, [(a, 0), (a, 0.45), (b, 0.85)], uncool(SNOW, 0.5), **snow_)
    loft(m, [(b, 7.3), (a, 7.55), (a, 8)], SNOW, **snow_)
    for i in range(6):  # crystals frozen into the faces, up and down by turns
        p, q = Vector(b[i]), Vector(b[(i + 1) % 6])
        c = (p + q) / 2
        up = i % 2
        with moved(m, (c.x * 0.88, c.y * 0.88, 0.5 if up else 7.5), (0 if up else 180, 0, 0)):
            col = AURORA[i // 2]
            m.lathe((0, 0, 0), [(1.1, 0), (1.25, 3.0), (0, 6.2)], col[0], rot=(0, 0, 30 * i), sides=6, smooth=False, tex="crystal", c2=col[1])


@S.model(tris=800)
def GlacierTower(m):
    m.piece("Body")
    loft(m, [(hexa(9.0), 0), (hexa(10.4), 1.6), (hexa(11.8), 3.6), (hexa(13.2), 5.68)], ICE, **ice_)
    deck(m, 14, 6.0, 1.25, 6.4, (PINK, PINK2))
    o, low = hexa(13.4), hexa(11.6)
    for i in range(6):
        p, q = Vector(o[i]), Vector(o[(i + 1) % 6])
        icicles(m, tuple(p.lerp(q, 0.14)), tuple(p.lerp(q, 0.86)), 5.1, 3, r=0.36, h=1.7, seed=i)
        # aurora crystals crown every corner
        az = math.degrees(math.atan2(p.y, p.x))
        c = p * 0.93
        d = Vector((-math.sin(rad(az)), math.cos(rad(az))))
        shard(m, (*c, 5.3), 0.95, 3.75, AURORA[i % 3], az=az, tilt=14, sink=1.2)
        shard(m, (*(c + d * 0.95), 5.3), 0.6, 2.6, (ICE, ICE2), az=az + 60, tilt=24, sides=5, sink=0.8)
        shard(m, (*(c - d * 0.95), 5.3), 0.55, 2.0, AURORA[(i + 1) % 3], az=az - 60, tilt=24, sides=5, sink=0.8)
        # facet stones on the flank
        k = (Vector(low[i]) + Vector(low[(i + 1) % 6])) / 2
        kite(m, (*(k * 0.86), 0.7), (*(k * 1.06), 4.7), 2.6, 0.7, *AURORA[(i + 2) % 3], up=(k.x, k.y, 0))


# ---------------------------------------------------------------------- moving platforms
@S.model(tris=500)
def GlacierBouncer(m):
    """Ice flower: crystal petals around a springy pink pad."""
    m.piece("Body")
    loft(m, [(hexa(6.6), 0), (hexa(6.8), 0.5), (hexa(6.0), 0.9)], DEEP, tex="crystal", c2=DEEP2)
    for i in range(6):
        a = 60 * i + 30
        kite(m, (*polar(1.9, a), 0.75), (*polar(4.1, a), 1.95), 2.7, 0.7, ICE, ICE2)
        a += 30
        kite(m, (*polar(2.0, a), 0.55), (*polar(4.05, a), 1.2), 2.0, 0.6, VIO, VIO2)
    m.piece("Extra", joint=(0, 0, 0.8))
    m.lathe((0, 0, 0), [(1.7, 0.8), (2.35, 1.2), (1.75, 1.6), (2.45, 2.05), (2.2, 2.4)], MINT, sides=12, smooth=False, tex="crystal", c2=MINT2)
    m.lathe((0, 0, 0), [(2.1, 2.2), (2.8, 2.35), (2.8, 2.7), (2.55, 2.88), (2.2, 2.86)], SNOW, sides=12, smooth=False, **snow_)
    m.lathe((0, 0, 0), [(2.3, 2.8), (2.15, 3.0)], PINK, sides=12, smooth=False, tex="goo", c2=PINK2)
    flake(m, 0, 0, 3.03, 1.85)


@S.model(tris=400)
def GlacierMover(m):
    """Sled of ice on crystal runners."""
    m.piece("Body")

    def body(k, e=0.0):
        return [(6 - k * 1.1, 0), (4.4 - k * 0.6, 3.9 - k), (-4.4 + k * 0.6, 3.9 - k), (-6 + k * 1.1, 0), (-4.4 + k * 0.6, -3.9 + k), (4.4 - k * 0.6, -3.9 + k)]

    loft(m, [(body(1.1), 0.7), (body(0.35), 1.72)], ICE, **ice_)
    rim(m, body(0), body(0.95), 1.05, 2.0, SNOW, ch=0.2, **snow_)
    f = body(0.95)
    for s in (-1, 1):
        chunk(m, inset(ccw([(s * 1.9, -2.95), (s * 3.83, -2.95), (s * 4.95, 0), (s * 3.83, 2.95), (s * 1.9, 2.95)]), 0.06), 1.73, 2.0, PALE, ch=0.1, tex="crystal", c2=PALE2, ts=0.8)
        for x in (3.1, 4.3):
            decal(m, [(s * (x + 0.45), 0), (s * (x - 0.45), 1.75), (s * (x - 1.1), 1.75), (s * (x - 0.3), 0), (s * (x - 1.1), -1.75), (s * (x - 0.45), -1.75)], 2.03, VIO, tex="skin", c2=VIO2)
        # runner with curled tips
        side_y = s * 2.7
        m.plate((0, side_y, 0), [(-4.6, 0), (4.6, 0), (5.7, 0.55), (6.0, 1.15), (5.3, 0.95), (4.3, 0.55), (-4.3, 0.55), (-5.3, 0.95), (-6.0, 1.15), (-5.7, 0.55)], 0.55, VIO, tex="crystal", c2=VIO2)
        for x in (-2.8, 2.8):
            m.box((x, side_y, 0.75), (0.9, 0.5, 0.7), MINT, bevel=0, tex="crystal", c2=MINT2)
    chunk(m, rect(3.7, 5.8), 1.73, 2.0, MINT, ch=0.1, tex="crystal", c2=MINT2)
    flake(m, 0, 0, 2.03, 1.5)


@S.model(tris=350)
def GlacierCrumble(m):
    """Thin ice with an impact star, dark water glowing through."""
    m.piece("Body")
    rnd = random.Random(4)
    n = 7
    ang = [360 * i / n + rnd.uniform(-9, 9) for i in range(n)]
    out = []
    for i in range(n):
        for t in (0, 0.5):
            a = ang[i] + ((ang[(i + 1) % n] - ang[i]) % 360) * t
            k = 1 / max(abs(math.cos(rad(a))), abs(math.sin(rad(a))))
            out.append(polar(min(4.0 * k, 4.55) * (1.0 if t == 0 else rnd.uniform(0.9, 1.0)), a))
    edge = ccw(out)
    loft(m, [(inset(edge, 1.7), 0), (inset(edge, 0.5), 1.25)], "#3D35C8", tex="lava", c2="#5CE0FF", ts=0.8)
    ring = [rnd.uniform(1.5, 2.1) for _ in range(n)]
    for i in range(n):
        j = (i + 1) % n
        cell = [polar(ring[i], ang[i]), out[2 * i], out[2 * i + 1], out[(2 * i + 2) % (2 * n)], polar(ring[j], ang[j])]
        cell = inset(ccw(cell), 0.15)
        loft(m, [(inset(cell, 0.18), 0.85 + rnd.uniform(-0.2, 0.2)), (cell, 1.72), (inset(cell, 0.14), 2.0)], (PALE, "#EAF9FF", "#C2E8FF")[i % 3], tex="stone", c2="#4C86E0", ts=1.2)
        for lo, hi in ((0, 1),):  # inner splinters around the point of impact
            tri = inset(ccw([polar(0.25, (ang[i] + 25)), polar(ring[i], ang[i]), polar(ring[j], ang[j])]), 0.1)
            chunk(m, tri, 1.0, 1.98 if i % 2 else 1.88, ("#EAF9FF", "#D9CCFF")[i % 2], ch=0.08, tex="crystal", c2=VIO2 if i % 2 == 1 else PALE2)


@S.model(tris=800)
def GlacierCannon(m):
    m.piece("Body")
    loft(m, [(hexa(8.6), 0), (hexa(8.4), 0.5), (hexa(7.0), 1.0)], SNOW, **snow_)
    loft(m, [(hexa(6.0), 0.9), (hexa(5.4), 1.5)], DEEP, tex="crystal", c2=DEEP2)
    for s in (-1, 1):  # crystal forks hold the barrel
        a = 0 if s > 0 else 180
        shard(m, (s * 3.0, 0, 0.8), 1.05, 5.0, (VIO, VIO2), az=a, tilt=2, belly=0.68)
        shard(m, (s * 3.0, 1.5, 0.8), 0.75, 2.8, (PINK, PINK2), az=70 if s > 0 else 110, tilt=20, sides=5)
        shard(m, (s * 3.0, -1.5, 0.8), 0.75, 3.0, (MINT, MINT2), az=-70 if s > 0 else -110, tilt=20, sides=5)
    m.piece("Head", joint=(0, 0, 3.8))
    with moved(m, (0, 0, 3.8), (-46, 0, 0)):
        m.lathe((0, 0, 0), [(0, -3.0), (1.5, -2.2), (2.25, -0.9), (2.3, 3.1), (2.0, 3.1), (1.9, 0.6), (0, 0.5)], ICE, rot=(0, 0, 30), sides=12, smooth=False, **ice_)
        m.lathe((0, 0, 0.45), [(1.92, 0), (1.9, 0.3)], MINT, rot=(0, 0, 30), sides=12, smooth=False, tex="glow")
        hoop(m, [(ngon(12, 1.98), 2.75), (ngon(12, 2.55), 2.8), (ngon(12, 2.85), 3.25), (ngon(12, 2.65), 3.85), (ngon(12, 2.0), 3.85)], SNOW, **snow_)
        for z, c in ((-0.7, (VIO, VIO2)), (1.2, (MINT, MINT2))):
            hoop(m, [(ngon(12, 2.15), z), (ngon(12, 2.55), z + 0.12), (ngon(12, 2.55), z + 0.55), (ngon(12, 2.15), z + 0.67)], c[0], tex="crystal", c2=c[1])
        # crest of crystals along the top
        for i, (z, h) in enumerate(((-1.4, 1.5), (0.55, 2.1), (2.2, 1.7))):
            with moved(m, (0, -2.45, z), (90 - 20, 0, 0)):
                m.lathe((0, 0, -0.3), [(0.45, 0), (0.6, (h + 0.3) * 0.5), (0, h + 0.3)], AURORA[(i + 2) % 3][0], sides=5, smooth=False, tex="crystal", c2=AURORA[(i + 2) % 3][1])


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def GlacierPropSpire(m):
    """The tall one: a burst of giant crystals in every aurora colour."""
    m.piece("Body")
    drift(m, 3, 3.9, 1.0)
    shard(m, (0, -0.2, 0.6), 1.7, 11.0, (ICE, ICE2), az=60, tilt=3, belly=0.68, turn=15)
    for i, (a, d, r, h, t, c) in enumerate(((20, 1.6, 1.15, 7.4, 16, 1), (95, 1.7, 0.95, 5.2, 22, 0), (160, 1.6, 1.2, 8.2, 15, 2), (235, 1.7, 1.0, 6.4, 20, 0), (300, 1.6, 1.0, 5.6, 22, 1))):
        shard(m, (*polar(d, a), 0.6), r, h, AURORA[c], az=a, tilt=t, turn=20 * i, belly=0.68)
    for i, a in enumerate((55, 125, 200, 265, 335)):
        shard(m, (*polar(2.5, a), 0.5), 0.6, 2.4, ((ICE, ICE2), (DEEP, DEEP2))[i % 2], az=a, tilt=34, sides=5, turn=9 * i)


@S.model(tris=500)
def GlacierPropPine(m):
    """Pine tree frozen into crystal, snow on every tier."""
    m.piece("Body")
    drift(m, 5, 2.7, 0.8)
    m.lathe((0, 0, 0.4), [(0.75, 0), (0.6, 1.6)], VIO, sides=6, smooth=False, tex="crystal", c2=VIO2)
    for i, (z, r, h, c, c2) in enumerate(((1.4, 2.75, 2.7, "#2FC4B4", "#1B6FB4"), (3.2, 2.2, 2.5, "#4ADCB8", "#1F86BC"), (4.9, 1.6, 2.5, MINT, MINT2))):
        t = 30 * i
        m.lathe((0, 0, z), [(r * 0.45, 0.25), (r, 0), (r * 0.3, h)], c, rot=(0, 0, t), sides=6, smooth=False, tex="crystal", c2=c2)
        # snow lies on the upper half of the tier and runs down its ridges
        out, inn = [], []
        for k in range(12):
            q = 0.72 if k % 2 == 0 else 0.42
            rr = (r + (r * 0.3 - r) * (1 - q)) * (1.0 if k % 2 == 0 else 0.866) + 0.12
            out.append((*polar(rr, t + 30 * k), h * (1 - q) + 0.1))
            inn.append((*polar(r * 0.3 + 0.06, t + 30 * k), h + 0.12))
        bm = bmesh.new()
        lo = [bm.verts.new((x * 0.88, y * 0.88, zz - 0.18)) for x, y, zz in out]
        a = [bm.verts.new(p) for p in out]
        b = [bm.verts.new(p) for p in inn]
        for k in range(12):
            j = (k + 1) % 12
            bm.faces.new((a[k], a[j], b[j], b[k]))
            bm.faces.new((lo[k], lo[j], a[j], a[k]))
        bm.faces.new(b)
        bm.faces.new(lo[::-1])
        m._add(bm, (0, 0, z), (0, 0, 0), SNOW, smooth=False, **snow_)
    star = [polar(0.95 if k % 2 == 0 else 0.42, 90 + 36 * k) for k in range(10)]
    m.plate((0, 0, 8.1), star, 0.45, PINK, rot=(38, 0, 0), tex="crystal", c2=PINK2)
    shard(m, (1.9, 1.5, 0.5), 0.45, 1.7, (PINK, PINK2), az=40, tilt=22, sides=5)
    shard(m, (-2.0, 1.2, 0.5), 0.4, 1.3, (ICE, ICE2), az=150, tilt=24, sides=5)


@S.model(tris=500)
def GlacierPropArch(m):
    """Natural ice arch hung with icicles."""
    m.piece("Body")
    pts = [(-3.6, 0, 0), (-3.5, 0, 2.6), (-2.2, 0, 5.0), (0.2, 0, 5.9), (2.6, 0, 4.7), (3.7, 0, 2.3), (3.8, 0, 0)]
    m.tube(pts, [1.45, 1.2, 1.05, 1.0, 1.05, 1.2, 1.5], ICE, sides=6, curve=False, smooth=False, **ice_)
    drift(m, 7, 2.2, 0.9, n=9, x=-3.6, sy=1.1)
    drift(m, 8, 2.2, 0.8, n=9, x=3.8, sy=1.1)
    # snow lying along the top
    m.tube([(-3.1, 0, 4.75), (-2.1, 0, 5.95), (0.2, 0, 6.85), (2.6, 0, 5.7), (3.45, 0, 4.5)], [0.25, 0.75, 0.9, 0.75, 0.25], SNOW, sides=6, curve=False, smooth=True, **snow_)
    for x, z, h in ((-1.7, 4.5, 1.2), (-0.7, 4.85, 1.9), (0.4, 5.0, 1.4), (1.5, 4.5, 2.0), (2.3, 4.0, 1.0)):
        m.lathe((x, 0.1, z), [(0.34, 0.1), (0, -h)], "#C8F2FF", sides=5, smooth=False, tex="crystal", c2=ICE2)
    for i, (x, y, r, h, a) in enumerate(((-4.6, 0.9, 0.65, 2.6, 140), (-3.2, 1.4, 0.5, 1.8, 80), (4.7, 0.9, 0.7, 2.9, 40), (3.4, 1.3, 0.45, 1.6, 100), (4.4, -1.1, 0.5, 2.0, -50), (-4.4, -1.1, 0.5, 2.1, 220))):
        shard(m, (x, y, 0.5), r, h, AURORA[i % 3], az=a, tilt=18, sides=5)


@S.model(tris=500)
def GlacierPropGeode(m):
    """Broken geode: plain blue stone outside, glittering violet inside."""
    m.piece("Body")
    drift(m, 9, 3.4, 0.6, sx=1.1)
    with moved(m, (0, -0.3, 2.15), (-52, 0, 8)):
        m.lathe((0, 0, 0), [(0, -2.0), (1.5, -1.65), (2.55, -0.6), (2.95, 0.5), (2.35, 0.55), (1.5, -0.6), (0, -1.0)], "#5B79C8", sides=10, smooth=False, tex="stone", c2="#33428E")
        m.lathe((0, 0, 0), [(0, -1.2), (1.6, -0.85), (2.5, 0.4), (2.45, 0.75), (2.0, 0.7), (1.45, -0.35), (0, -0.7)], "#F0F4FF", sides=10, smooth=False, tex="crystal", c2="#A9B8FF")
        m.lathe((0, 0, 0.05), [(0, -0.85), (1.5, -0.4), (1.62, 0.05), (1.3, -0.25), (0, -0.55)], VIO, sides=10, smooth=False, tex="crystal", c2=VIO2)
        r = random.Random(2)
        for i in range(7):
            a = 60 * i
            x, y = polar(1.15, a) if i < 6 else (0, 0)
            shard(m, (x, y, -0.3), 0.52 if i < 6 else 0.66, 1.4 if i < 6 else 2.3, ((PINK, PINK2), (VIO, VIO2))[i % 2], az=a, tilt=(r.uniform(4, 16) if i < 6 else 0), sides=5, sink=0.35, turn=15 * i)
    rock(m, 5, 2.9, 1.3, 0.75, 0.9, "#5B79C8", n=6, tex="stone", c2="#33428E")
    shard(m, (-2.7, 1.3, 0.4), 0.5, 1.5, (MINT, MINT2), az=140, tilt=25, sides=5)


@S.model(tris=500)
def GlacierPropFlower(m):
    """Ice lotus on a drift."""
    m.piece("Body")
    drift(m, 12, 3.1, 0.6)
    for i in range(7):
        a = 360 / 7 * i
        kite(m, (*polar(0.3, a), 0.45), (*polar(3.1, a), 1.55), 1.75, 0.5, ICE, ICE2)
    for i in range(7):
        a = 360 / 7 * (i + 0.5)
        kite(m, (*polar(0.3, a), 0.6), (*polar(2.3, a), 2.45), 1.5, 0.5, PINK, PINK2)
    for i in range(5):
        a = 72 * i
        kite(m, (*polar(0.15, a), 0.8), (*polar(1.15, a), 2.9), 1.05, 0.42, "#FFD2F2", PINK, up=(-math.cos(rad(a)), -math.sin(rad(a)), 0.6))
    m.lathe((0, 0, 0.8), [(0.55, 0), (0.6, 1.3), (0, 1.9)], MINT, sides=6, smooth=False, tex="glow")
    for x, y, h in ((2.6, 1.9, 1.2), (-2.7, 1.5, 1.4)):
        shard(m, (x, y, 0.3), 0.42, h, (VIO, VIO2), az=math.degrees(math.atan2(y, x)), tilt=20, sides=5)


S.run()
