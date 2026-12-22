"""World kit for Obsidian Forge: a clockwork smithy of black glass and gold. Ground is near-black glass with a thin red channel
that runs on from tile to tile, the places to stand on are bright brass gears, accents are red-hot metal and lilac steel."""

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

S = kit.Set("forge_env")

GLASS, GLASS2 = "#5A4478", "#241A3A"  # black glass, lifted so it still reads on screen
GOLD, GOLD2 = "#FFC22E", "#C85F1C"
BRASS, BRASS2 = "#F7D998", "#D0905A"  # pale plates you stand on
COPPER, COPPER2 = "#E08A52", "#94383C"
STEEL, STEEL2 = "#A8A6D0", "#5A5290"
HOT, HOT2 = "#F2362A", "#FFB43C"
GLOW = "#FF5A34"
YEL = "#FFE27A"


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


gold_ = dict(tex="metal", c2=GOLD2)
glass_ = dict(tex="crystal", c2=GLASS2)
brass_ = dict(tex="metal", c2=BRASS2)
steel_ = dict(tex="metal", c2=STEEL2)
hot_ = dict(tex="lava", c2=HOT2)


# ---------------------------------------------------------------------- clockwork
def gear(r, n, depth, x=0.0, y=0.0, turn=0.0, fat=0.27):
    """Cog outline with n blunt teeth, tooth 0 centred on turn."""
    out, p = [], 360 / n
    for i in range(n):
        for a, k in ((-fat - 0.09, r - depth), (-fat + 0.07, r), (fat - 0.07, r), (fat + 0.09, r - depth)):
            out.append(polar(k, turn + p * (i + a), x, y))
    return out


def cog(m, pts, z0, z1, color=GOLD, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    return loft(m, [(pts, z0), (pts, z1)], color, loc=loc, rot=rot, **{**gold_, **kw})


def flame_line(m, path, z, w, **kw):
    """Red-hot metal lying in a channel."""
    return ribbon(m, path, [w] * len(path), z, HOT, **{**hot_, **kw})


HAMMER = [(-0.13, -1.0), (0.13, -1.0), (0.13, 0.3), (0.62, 0.3), (0.62, 0.85), (-0.5, 0.85), (-0.8, 0.62), (-0.62, 0.3), (-0.13, 0.3)]


def link(m, loc, rot, r=0.8, th=0.24, stretch=1.4, color=GOLD, c2=GOLD2):
    """Chain link, long along its own X."""
    with moved(m, loc, rot, (stretch, 1, 1)):
        m.torus((0, 0, 0), r, th, color, sides=8, ring=4, smooth=False, tex="metal", c2=c2)


# ---------------------------------------------------------------------- ground and walls
@S.model(tris=300, res=1024)
def ForgeTile(m):
    m.piece("Body")
    loft(m, [(rect(32, 32), 0), (rect(32, 32), 1.7)], "#2A1A2E", tex="stone", c2="#1A1020", ts=4)
    tints = ["#3E2D44", "#38283C", "#443048", "#352638", "#3F2F4C"]
    for k in range(4):
        cells = ([(6.9, 0.5), (16, 0.5), (16, 8), (8, 8), (4.9, 4.9)], [(0.5, 6.9), (4.9, 4.9), (8, 8), (8, 16), (0.5, 16)], [(8, 8), (16, 8), (16, 16), (8, 16)])
        for i, c in enumerate(cells):
            j = k * 3 + i
            cracked = j in (2, 4, 9)
            chunk(m, inset(ccw(turned(c, 90 * k)), 0.14), 1.6, 2.0, tints[j * 2 % 5], ch=0.14, tex="stone" if cracked else "skin", c2="#241829" if not cracked else "#6A4A62", ts=2.2 if cracked else 3)
        # brass corner irons, worn dull
        b = [(9.0, 9.0), (12.4, 9.0), (11.9, 9.6), (9.6, 9.6), (9.6, 11.9), (9.0, 12.4)]
        decal(m, turned(b, 90 * k), 2.03, "#7E5C3C", tex="metal", c2="#533545")
        flame_line(m, turned([(16, 0), (11.4, 0), (6.4, 0)], 90 * k), 1.8, 0.8, ts=3)
        flame_line(m, [polar(6.42, 90 * k + a) for a in (0, 45, 90)], 1.79, 0.8, ts=3)
    chunk(m, inset(ngon(8, 6.0), 0.1), 1.6, 2.0, "#3E2D44", ch=0.14, tex="skin", c2="#241829", ts=3)
    decal(m, gear(4.2, 8, 0.9, turn=22.5), 2.03, "#7E5C3C", tex="metal", c2="#533545", ts=2)
    decal(m, ngon(8, 1.9), 2.05, "#38283C", tex="skin", c2="#241829", ts=3)


@S.model(tris=500)
def ForgeWall(m):
    m.piece("Body")
    loft(m, [(rect(16, 5), 0), (rect(16, 5), 1.0), (rect(16, 4.2), 1.5)], "#6C5488", tex="stone", c2=GLASS2, ts=1.4)
    loft(m, [(rect(16, 3.5), 1.4), (rect(16, 3.5), 6.8)], GLASS, **glass_)
    loft(m, [(rect(16, 3.5), 6.5), (rect(16, 4.6), 7.0), (rect(16, 4.6), 7.55)], GOLD, **gold_)
    # solid on purpose: under an open sheet the kit takes the wall for hidden and drops its faces
    loft(m, [(rect(16, 3.6), 7.4), (rect(16, 3.6), 7.61)], HOT, **hot_)
    for i in (-1, 0, 1):  # row of meshing cogs along the crest
        x = i * 5.333
        c = (GOLD, GOLD2) if i else (STEEL, STEEL2)
        cog(m, gear(2.55, 6, 0.65, x, 0, 30 if i else 0), 7.62, 8.35, c[0], c2=c[1])
        m.lathe((x, 0, 8.3), [(1.0, 0), (0.8, 0.5)], GLASS if i else GOLD, sides=5, smooth=False, tex="crystal" if i else "metal", c2=GLASS2 if i else GOLD2)
    for s in (-1, 1):
        loft(m, [(rect(1.1, 4.4, s * 7.45), 1.3), (rect(1.1, 4.4, s * 7.45), 6.7)], STEEL, **steel_)
        for f in (-1, 1):
            # furnace door with a glowing grille
            x = s * 3.65
            arch = [(-1.5, 1.6), (1.5, 1.6), (1.5, 4.3), (0.8, 5.5), (-0.8, 5.5), (-1.5, 4.3)]
            m.plate((x, f * 1.75, 0), arch, 0.6, GOLD, **gold_)
            m.plate((x, f * 1.95, 0), [(a * 0.72, 2.0 + (b - 1.6) * 0.8) for a, b in arch], 0.4, GLOW, **hot_)
    for f in (1,):  # hammer badge
        m.plate((0, f * 1.8, 3.9), ngon(8, 1.35, turn=22.5), 0.4, STEEL, **steel_)
        m.plate((0, f * 2.0, 3.9), [(a * 0.95, b * 0.95) for a, b in HAMMER], 0.34, GOLD, **gold_)


# ---------------------------------------------------------------------- pillars
def dial(m, z, r, mid, n, core=GLASS):
    """Brass plates laid like a clock face around a glass hub."""
    o, c = ngon(8, r, turn=22.5), ngon(8, mid, turn=22.5)
    for i in range(8):
        j = (i + 1) % 8
        chunk(m, inset([o[i], o[j], c[j], c[i]], 0.08), z - 0.2, z, (BRASS, "#FFE9B8")[i % 2], ch=0.08, ts=0.9, **brass_)
    chunk(m, inset(c, 0.06), z - 0.2, z, core, ch=0.1, **glass_)


@S.model(tris=500)
def ForgeCap(m):
    """A whole cog to stand on."""
    m.piece("Body")
    loft(m, [(ngon(8, 4.9, turn=22.5), 0), (ngon(8, 5.0, turn=22.5), 0.5), (ngon(8, 5.35, turn=22.5), 1.9)], GLASS, **glass_)
    for i in range(8):
        a = 45 * i
        m.box((*polar(4.75, a), 1.05), (0.36, 1.7, 0.7), GLOW, rot=(0, -12, a), bevel=0, **hot_)
    pts = gear(6.05, 8, 1.0, turn=0, fat=0.3)
    loft(m, [(pts, 1.75), (pts, 2.65), (gear(5.85, 8, 1.0, fat=0.27), 2.88)], GOLD, **gold_)
    dial(m, 3.0, 4.95, 2.6, 8)
    decal(m, gear(1.75, 8, 0.45), 3.03, HOT, **hot_)
    decal(m, ngon(8, 0.62), 3.05, YEL, tex="glow")


@S.model(tris=250)
def ForgeColumn(m):
    m.piece("Body")
    o, i = octo(9, 2.6), octo(8.4, 2.4)
    loft(m, [(octo(7.0, 2.05), 0.4), (octo(6.4, 1.9), 4.0), (octo(7.0, 2.05), 7.6)], GLASS, **glass_)
    loft(m, [(o, 0), (o, 0.5), (i, 0.8)], uncool(GOLD, 0.7), **gold_)
    loft(m, [(i, 7.2), (o, 7.5), (o, 8)], GOLD, **gold_)
    loft(m, [(octo(7.0, 2.05), 3.6), (octo(7.0, 2.05), 4.4)], STEEL, **steel_)
    for k in range(4):
        a = 90 * k
        for z in (4.0,):
            m.box((*polar(3.3, a), z), (0.36, 1.5, 5.6), GLOW, rot=(0, 0, a), bevel=0, **hot_)
        x, y = polar(3.95, a + 45)
        m.cyl((x, y, 4.0), 0.55, 7.0, COPPER, sides=5, bevel=0, smooth=False, tex="metal", c2=COPPER2)
        m.lathe((x, y, 3.4), [(0.78, 0), (0.78, 1.2)], GOLD, sides=5, smooth=False, **gold_)


@S.model(tris=800)
def ForgeTower(m):
    """Master cog with four smith's hammers standing guard."""
    m.piece("Body")
    e = 22.5
    loft(m, [(ngon(8, 4.9, turn=e), 0), (ngon(8, 5.3, turn=e), 1.4), (ngon(8, 6.0, turn=e), 4.4)], GLASS, **glass_)
    loft(m, [(ngon(8, 5.5, turn=e), 1.3), (ngon(8, 5.65, turn=e), 2.0)], GOLD, **gold_)
    for i in range(8):
        a = 45 * i
        m.box((*polar(5.42, a), 3.1), (0.4, 1.9, 1.6), GLOW, rot=(0, -11, a), bevel=0, **hot_)
    loft(m, [(gear(7.1, 10, 1.0, turn=18), 4.3), (gear(7.1, 10, 1.0, turn=18), 5.6), (gear(6.9, 10, 1.0, turn=18, fat=0.25), 5.88)], GOLD, **gold_)
    dial(m, 6.0, 5.6, 3.3, 8)
    for t in (45, -45):  # crossed hammers on the glass
        decal(m, turned([(x * (1 if t > 0 else -1), y) for x, y in HAMMER], t, k=2.25), 6.03 if t > 0 else 6.045, GOLD if t > 0 else "#FFE07A", **gold_)
    for k in range(4):
        q = 45 + 90 * k
        x, y = polar(6.95, q)
        chunk(m, turned(octo(2.5, 0.6), q, x, y), 4.0, 6.3, GLASS, ch=0.25, drop=0.3, **glass_)
        m.lathe((x, y, 6.4), [(0.4, -0.2), (0.34, 1.0)], COPPER, sides=6, smooth=False, tex="wood", c2=COPPER2)
        with moved(m, (x, y, 8.0), (0, 0, q + 90)):
            loft(m, [(octo(1.5, 0.35), -1.25), (octo(1.5, 0.35), 1.25)], STEEL, rot=(0, 90, 0), **steel_)
            m.box((0, 0, 0), (0.75, 1.62, 1.72), GOLD, bevel=0, **gold_)


# ---------------------------------------------------------------------- moving platforms
@S.model(tris=500)
def ForgeBouncer(m):
    """Clock spring under a cog."""
    m.piece("Body")
    loft(m, [(octo(7.6, 2.2), 0), (octo(7.6, 2.2), 0.45), (octo(6.8, 2.0), 0.8)], GLASS, **glass_)
    m.lathe((0, 0, 0.7), [(2.9, 0), (2.9, 0.22), (2.2, 0.22), (0, 0.2)], GLOW, sides=12, smooth=False, **hot_)
    for k in range(4):
        x, y = polar(3.55, 45 + 90 * k)
        m.lathe((x, y, 0.5), [(0.62, 0), (0.62, 0.8), (0.35, 1.05)], GOLD, sides=6, smooth=False, **gold_)
    m.piece("Extra", joint=(0, 0, 0.8))
    pts = [(*polar(1.95, 60 * i), 0.85 + 1.4 * i / 14) for i in range(15)]
    m.tube(pts, 0.24, STEEL, sides=4, curve=False, smooth=False, **steel_)
    cog(m, gear(3.55, 10, 0.55, fat=0.3), 2.2, 2.85)
    m.lathe((0, 0, 2.75), [(2.6, 0), (2.45, 0.25)], HOT, sides=12, smooth=False, tex="skin", c2="#A81C4A")
    up_ = [(0, 1.7), (1.45, 0.25), (0.62, 0.25), (0.62, -1.4), (-0.62, -1.4), (-0.62, 0.25), (-1.45, 0.25)]
    decal(m, up_, 3.03, YEL, tex="plain")


@S.model(tris=400)
def ForgeMover(m):
    """Crawler deck riding on two treads."""
    m.piece("Body")
    loft(m, [(octo(10.6, 1.2, 5.6), 0.6), (octo(10.6, 1.2, 5.6), 1.78)], GLASS, **glass_)
    rim(m, octo(11.6, 1.5, 6.6), octo(10.2, 1.2, 5.2), 1.0, 2.0, GOLD, ch=0.18, **gold_)
    chunk(m, rect(3.0, 5.0), 1.79, 2.0, GLASS, ch=0.12, **glass_)
    decal(m, gear(1.35, 8, 0.38), 2.03, GOLD, **gold_)
    decal(m, ngon(8, 0.5), 2.05, GLOW, tex="glow")
    for s in (-1, 1):
        end = [(1.6, -2.5), (3.85, -2.5), (5.0, -1.35), (5.0, 1.35), (3.85, 2.5), (1.6, 2.5)]
        chunk(m, [(s * x, y) for x, y in end], 1.79, 2.0, BRASS, ch=0.12, **brass_)
        for x in (2.9, 4.1):
            decal(m, [(s * (x + 0.55), 0), (s * (x - 0.35), 1.75), (s * (x - 1.0), 1.75), (s * (x - 0.15), 0), (s * (x - 1.0), -1.75), (s * (x - 0.35), -1.75)], 2.03, HOT, tex="skin", c2="#A81C4A")
        # tread: dark belt, gold wheels
        belt = [(-4.6, 0), (4.6, 0), (5.7, 0.55), (5.7, 1.0), (4.9, 1.45), (-4.9, 1.45), (-5.7, 1.0), (-5.7, 0.55)]
        m.plate((0, s * 3.3, 0), belt, 1.3, STEEL, **steel_)
        for x in (-4.3, -1.45, 1.45, 4.3):
            m.lathe((x, s * 3.85, 0.72), [(0.62, 0), (0.5, 0.25)], GOLD, rot=(-90 * s, 0, 0), sides=6, smooth=False, **gold_)


@S.model(tris=350)
def ForgeCrumble(m):
    """Broken copper cog, still red hot inside."""
    m.piece("Body")
    rnd = random.Random(8)
    edge = gear(4.25, 8, 0.75, turn=22.5, fat=0.3)
    loft(m, [(ngon(8, 1.8), 0), (ngon(8, 2.9), 0.6), (ngon(8, 3.35), 1.35)], GLOW, tex="lava", c2=YEL, ts=0.9)
    seeds = [(-2.6, -2.2), (0.3, -2.9), (2.8, -1.6), (-3.0, 0.8), (0.0, 0.1), (2.6, 1.7), (-0.9, 3.0)]
    for i, cell in enumerate(shards(seeds, edge, 0.0)):
        cell = [Vector(p) for p in cell]
        c = sum(cell, Vector((0, 0))) / len(cell)
        cell = [tuple(p + (c - p).normalized() * 0.2) for p in cell]
        lo = [tuple(Vector(p).lerp(c, 0.12)) for p in cell]
        hi = [tuple(Vector(p).lerp(c, 0.07)) for p in cell]
        loft(m, [(lo, 0.9 + rnd.uniform(-0.2, 0.15)), (cell, 1.8), (hi, 2.0)], ("#F0A468", COPPER, "#FFC08A")[i % 3], tex="stone", c2="#8E2F36", ts=1.1)


@S.model(tris=800)
def ForgeCannon(m):
    """Steam mortar slung between two drive cogs."""
    m.piece("Body")
    loft(m, [(octo(6.4, 1.5, 8.2), 0), (octo(6.4, 1.5, 8.2), 0.6), (octo(5.6, 1.3, 7.4), 1.0)], GLASS, **glass_)
    loft(m, [(octo(4.4, 1.0, 6.0), 0.9), (octo(4.0, 0.9, 5.4), 1.35)], GOLD, **gold_)
    for s in (-1, 1):
        side_plate(m, s * 2.85, [(-2.9, 0.9), (2.9, 0.9), (1.1, 3.9), (0.5, 4.5), (-0.5, 4.5), (-1.1, 3.9)], 0.6, STEEL, **steel_)
        cog(m, gear(1.8, 6, 0.5), 0, 0.5, loc=(s * 3.1, 0, 3.8), rot=(0, 90 * s, 0))
        m.lathe((s * 3.5, 0, 3.8), [(0.8, 0), (0.55, 0.3)], GLOW, rot=(0, 90 * s, 0), sides=6, smooth=False, tex="glow")
    m.piece("Head", joint=(0, 0, 3.8))
    with moved(m, (0, 0, 3.8), (-45, 0, 0)):
        m.lathe((0, 0, 0), [(0, -3.0), (1.3, -2.8), (2.15, -1.7), (2.3, 0.4), (2.2, 3.3), (1.95, 3.3), (1.9, 0.5), (0, 0.4)], GLASS, sides=12, smooth=False, **glass_)
        m.lathe((0, 0, 0.35), [(1.95, 0), (1.92, 0.3)], GLOW, sides=12, smooth=False, **hot_)
        for i in range(6):  # hot slits between the hoops
            a = 60 * i + 15
            m.box((*polar(2.2, a), 0.75), (0.3, 0.55, 1.6), GLOW, rot=(0, 0, a), bevel=0, **hot_)
        for z0, z1, r in ((-1.3, -0.45, 2.55),):
            hoop(m, [(ngon(12, 2.0), z0), (ngon(12, r), z0 + 0.1), (ngon(12, r), z1 - 0.1), (ngon(12, 2.0), z1)], GOLD, **gold_)
        # the mouth is a cog
        t = gear(3.15, 7, 0.55)
        inn = [polar(1.97, math.degrees(math.atan2(y, x))) for x, y in t]
        hoop(m, [(t, 3.0), (t, 3.75), (inn, 3.95), (inn, 3.0)], GOLD, **gold_)
        # exhaust pipes on the breech
        for s in (-1, 1):
            m.tube([(s * 0.95, -1.6, -1.9), (s * 0.95, -2.75, -1.6), (s * 0.95, -2.95, -0.2)], [0.36, 0.36, 0.42], COPPER, sides=6, curve=False, smooth=False, tex="metal", c2=COPPER2)


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def ForgePropHammer(m):
    """The tall one: trip hammer about to strike a glowing bar."""
    m.piece("Body")
    loft(m, [(octo(7.4, 1.4, 5.0), 0), (octo(7.4, 1.4, 5.0), 0.6), (octo(6.8, 1.2, 4.4), 0.95)], GLASS, **glass_)
    for s in (-1, 1):
        loft(m, [(rect(1.5, 2.0, s * 2.75), 0.8), (rect(1.1, 1.5, s * 2.75), 9.2)], GLASS, **glass_)
        for z in (1.5, 5.2):
            m.box((s * 2.75, 0, z), (1.8, 2.2, 0.55), GOLD, bevel=0, **gold_)
        m.box((s * 2.75, 0.72, 3.4), (0.5, 0.75, 2.4), GLOW, bevel=0, **hot_)
    loft(m, [(rect(7.6, 2.1), 9.0), (rect(7.6, 2.1), 10.0), (rect(6.6, 1.5), 10.5)], GOLD, **gold_)
    cog(m, gear(1.7, 8, 0.42), -0.3, 0.3, COPPER, loc=(0, 1.2, 9.6), rot=(-90, 0, 0), c2=COPPER2)
    m.lathe((0, 1.45, 9.6), [(0.65, 0), (0.45, 0.3)], GLOW, rot=(-90, 0, 0), sides=6, smooth=False, tex="glow")
    m.cyl((0, 0, 7.7), 0.5, 3.0, COPPER, sides=6, bevel=0, smooth=False, tex="metal", c2=COPPER2)
    loft(m, [(octo(2.6, 0.5, 2.3), 4.0), (octo(3.1, 0.6, 2.7), 4.4), (octo(3.1, 0.6, 2.7), 6.2), (octo(2.2, 0.45, 1.9), 6.7)], STEEL, **steel_)
    loft(m, [(octo(3.35, 0.65, 2.95), 5.0), (octo(3.35, 0.65, 2.95), 5.6)], GOLD, **gold_)
    loft(m, [(rect(2.6, 2.2), 0.9), (rect(1.7, 1.5), 1.5), (rect(2.9, 2.4), 1.9), (rect(2.9, 2.4), 2.5)], STEEL, **steel_)
    m.box((0, 0.2, 2.72), (1.1, 3.6, 0.5), GLOW, bevel=0.08, tex="glow")
    m.box((0, 0.2, 2.8), (0.55, 3.0, 0.5), YEL, bevel=0, tex="glow")


@S.model(tris=500)
def ForgePropGears(m):
    """Clockwork heap: three cogs leaning in a slab of glass."""
    m.piece("Body")
    loft(m, [(pool(3, 9, 3.4, 0.08, sy=0.75), 0), (pool(3, 9, 3.4, 0.08, sy=0.75), 0.6), (pool(3, 9, 2.9, 0.08, sy=0.75), 1.0)], GLASS, **glass_)

    def wheel(x, y, z, r, n, col, turn, tilt, th=0.7, yaw=0):
        with moved(m, (x, y, z), (0, 0, yaw)):
            with moved(m, (0, 0, 0), (tilt, 0, 0)):
                cog(m, gear(r, n, r * 0.22, turn=turn), -th / 2, th / 2, col[0], c2=col[1])
                for s in ((-1, 1) if r > 2 else (1,)):
                    m.lathe((0, 0, s * th * 0.45), [(r * 0.58, 0), (r * 0.52, 0.16)], GLASS, rot=(0 if s > 0 else 180, 0, 0), sides=8, smooth=False, **glass_)
                    m.lathe((0, 0, s * (th * 0.45 + 0.1)), [(r * 0.24, 0), (r * 0.18, 0.28)], GLOW if col[0] != STEEL else GOLD, rot=(0 if s > 0 else 180, 0, 0), sides=6, smooth=False, tex="glow" if col[0] != STEEL else "metal", c2=GOLD2)

    wheel(-0.5, -0.5, 3.5, 2.9, 10, (GOLD, GOLD2), 0, -66)
    wheel(1.9, 1.1, 2.0, 1.75, 8, (COPPER, COPPER2), 10, -58, yaw=-18)
    wheel(-2.3, 1.45, 1.25, 1.45, 6, (STEEL, STEEL2), 15, -30, 0.6, yaw=20)


@S.model(tris=500)
def ForgePropGlass(m):
    """Obsidian growing out of a red-hot crack, bound with gold."""
    m.piece("Body")
    loft(m, [(pool(5, 10, 3.2, 0.12), 0), (pool(5, 10, 2.7, 0.12), 0.35)], GLOW, tex="lava", c2=YEL)

    def spike(p, r, h, az, tilt, turn, col=GLASS, band=0.0):
        with moved(m, (*p, 0), (0, 0, az)):
            with moved(m, (0, 0, 0), (0, tilt, 0)):
                m.lathe((0, 0, 0), [(r * 0.8, 0.12), (r, h * 0.55), (r * 0.35, h * 0.88), (0, h)], col, rot=(0, 0, turn), sides=6, smooth=False, **glass_)
                if band:
                    m.lathe((0, 0, h * band), [(r * 1.06, 0), (r * 1.14, 0.12), (r * 1.14, 0.55), (r * 1.08, 0.67)], GOLD, rot=(0, 0, turn), sides=6, smooth=False, **gold_)

    spike((0, -0.3), 1.35, 7.4, 100, 4, 60, "#6A5090", 0.3)
    spike((1.35, 0.3), 1.0, 5.2, 20, 14, 30, GLASS, 0.34)
    spike((-1.3, 0.3), 1.05, 4.5, 165, 16, -110, "#7A5CA2", 0.32)
    spike((0.3, 1.3), 0.85, 3.0, 80, 22, 10, GLASS)
    spike((-0.5, -1.6), 0.8, 3.2, 255, 18, 10, GLASS)
    spike((2.1, -1.1), 0.55, 1.8, -30, 24, 0, "#7A5CA2")
    spike((-2.2, -0.9), 0.55, 1.6, 205, 24, 0, "#6A5090")


@S.model(tris=500)
def ForgePropIngots(m):
    """Stack of gold bars, the top one fresh from the mould."""
    m.piece("Body")
    loft(m, [(octo(7.0, 0.9, 6.6, 0, 0.6), 0), (octo(7.0, 0.9, 6.6, 0, 0.6), 0.4), (octo(6.6, 0.8, 6.2, 0, 0.6), 0.6)], GLASS, **glass_)

    def bar_(x, y, z, turn, col=GOLD, c2=GOLD2, tex="metal"):
        with moved(m, (x, y, z), (0, 0, turn)):
            loft(m, [(rect(3.4, 1.45), 0), (rect(2.9, 1.0), 0.95)], col, tex=tex, c2=c2)
            decal(m, turned(HAMMER, 90, k=0.42) if tex != "glow" else rect(2.2, 0.5), 0.98, COPPER if tex != "glow" else YEL, tex="metal" if tex != "glow" else "glow", c2=COPPER2)

    for y in (-1.5, 0, 1.5):
        bar_(-1.0 if y else -0.8, y, 0.58, 0)
    bar_(2.05, 0, 0.58, 90, STEEL, STEEL2)
    for x in (-1.75, -0.15):
        bar_(x, 0, 1.5, 90, "#FFD257" if x < -1 else GOLD)
    bar_(-0.95, 0.1, 2.42, 8, GLOW, HOT2, "glow")
    # the smith's hammer lies in front
    bar(m, (-1.9, 3.0, 0.85), (1.6, 2.85, 0.95), 0.42, COPPER, sides=5, tex="wood", c2=COPPER2)
    m.box((1.75, 2.85, 1.05), (0.95, 1.5, 0.95), STEEL, rot=(0, 0, -3), bevel=0.14, **steel_)


@S.model(tris=500)
def ForgePropChain(m):
    """Giant chain rising out of the ground and diving back in."""
    m.piece("Body")
    n = 7
    P = [(-4.0 + 8.0 * i / (n - 1), 0, 1.35 + 2.7 * math.sin(math.pi * i / (n - 1))) for i in range(n)]
    for i, p in enumerate(P):
        a = P[max(i - 1, 0)]
        b = P[min(i + 1, n - 1)]
        pitch = -math.degrees(math.atan2(b[2] - a[2], b[0] - a[0]))
        if i in (0, n - 1):
            pitch = -72 if i == 0 else 72
        link(m, p, (90 if i % 2 else 0, pitch, 0), 0.84, 0.3, 1.38, GOLD if i % 2 else "#FFD86A", GOLD2)
    for s in (-1, 1):
        x = s * 4.0
        loft(m, [(ngon(8, 1.75, x), 0), (ngon(8, 1.75, x), 0.5), (ngon(8, 1.45, x), 0.85)], GLASS, **glass_)
        m.lathe((x, 0, 0.8), [(1.05, 0), (0.95, 0.1)], GLOW, sides=8, smooth=False, **hot_)


S.run()
