"""World kit for Molten Keep: a lava castle. The monsters here are violet basalt, orange, red and gold, so the
places to stand on are pale ash stone and blue-grey iron, the ground is dark charcoal, and lava only shows in
thin seams, never as a big pattern on a top face."""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Euler, Matrix, Vector

import kit
from kit import INK, shade

S = kit.Set("molten_env")

ASH, ASH2 = "#BFC3D2", "#6C84C0"  # pale stone you stand on
STONE, STONE2 = "#6E7488", "#3D4668"  # castle walls
COAL, COAL2 = "#4A4C58", "#2A2C3C"  # basalt
IRON, IRON2 = "#66789A", "#2F4470"
DARK, DARK2 = "#414B63", "#252C4A"
GOLD, GOLD2 = "#FFC52E", "#D9661A"
CRIM, CRIM2 = "#D8233F", "#7E0F45"
EMBER, YEL, RED = "#FF8420", "#FFE35A", "#F0431C"
WOOD, WOOD2 = "#A8683C", "#6A2F2A"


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


FLAME = [(0, -0.5), (0.25, -0.4), (0.37, -0.12), (0.34, 0.22), (0.19, 0.04), (0.05, 0.5), (-0.13, 0.12), (-0.3, 0.32), (-0.37, -0.12), (-0.25, -0.4)]
SPARK = [(0, -0.36), (0.15, -0.26), (0.16, -0.06), (0.04, 0.2), (-0.13, -0.02), (-0.16, -0.24)]


def flame_flat(m, x, y, z, size, color=GOLD, heart=YEL, th=0.12, turn=0.0, **kw):
    """Castle badge lying on a floor, its feet towards -Y before turn."""
    c, s = math.cos(rad(turn)), math.sin(rad(turn))

    def put(pts):
        return [(x + (a * c - b * s) * size, y + (a * s + b * c) * size) for a, b in pts]

    kw.setdefault("tex", "metal")
    kw.setdefault("c2", GOLD2)
    chunk(m, put(FLAME), z - 0.1, z + th, color, ch=0.04 * size, **kw)
    if heart:
        chunk(m, put(SPARK), z, z + th + 0.05, heart, ch=0.03 * size, tex="glow")
    return m


def swirl(m, x, y, z, size, color=GOLD, arms=4, th=0.1, turn=0.0, **kw):
    """Pinwheel of fire: the castle badge for floors, reads the same from every side."""
    pts = []
    for i in range(arms):
        for a, k in ((-30, 0.36), (-14, 0.74), (34, 1.0), (22, 0.62)):
            t = rad(turn + 360 * i / arms + a)
            pts.append((x + math.cos(t) * k * size, y + math.sin(t) * k * size))
    kw.setdefault("tex", "metal")
    kw.setdefault("c2", GOLD2)
    return loft(m, [(pts, z - 0.1), (pts, z + th)], color, **kw)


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


def banner(m, x, y, top, bottom, w, face=0, gold=True, badge=0.0, notch=0.5, th=0.16):
    """Crimson swallow-tailed cloth hanging flat. face = degrees round Z that its front looks (0 = +Y)."""
    a = rad(face)
    h = w / 2

    def out(k, up=0.0):  # k = how far in front of the wall
        return (x - math.sin(a) * k, y + math.cos(a) * k, up)

    def tail(e):
        return [(-h - e, top), (-h - e, bottom - e), (0, bottom + notch - e), (h + e, bottom - e), (h + e, top)]

    if gold:
        m.plate(out(0), tail(0.16), th, GOLD, rot=(0, 0, face), tex="metal", c2=GOLD2)
    m.plate(out(th * 0.55), tail(0), th, CRIM, rot=(0, 0, face), tex="cloth", c2=CRIM2)
    if badge:
        mid = top - (top - bottom) * 0.42
        m.plate(out(th * 1.15, 0), [(-px * badge, mid + pz * badge) for px, pz in FLAME], th * 0.8, GOLD, rot=(0, 0, face), tex="metal", c2=GOLD2)
    return m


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


# ---------------------------------------------------------------------- ground and walls
@S.model(tris=300, res=1024)
def MoltenTile(m):
    m.piece("Body")
    base = 1.72
    loft(m, [(rect(32, 32), 0), (rect(32, 32), base)], "#3A2230", tex="stone", c2="#23182A", ts=4)
    greys = ["#484B59", "#41444F", "#4E5160", "#3C3F4B", "#454A5C"]
    cool, warm = "#30344A", "#63302C"
    g, k = 0.17, 0.1  # half a groove, half a crack

    def flag(poly, i, cracks=(), hot=False):
        d = [k if j in cracks else g for j in range(len(poly))]
        chunk(m, inset(poly, d), base - 0.12, 2.0, greys[i % 5], ch=0.15, tex="stone", c2=warm if hot else cool, ts=1.9)

    def box(x0, y0, x1, y1, i, cut=None):
        """cut = (corner, size): a knocked-off corner, 0 = lower left, counter-clockwise."""
        p = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        if cut:
            c, s = cut
            a, b, e = Vector(p[c - 1]), Vector(p[c]), Vector(p[(c + 1) % 4])
            p[c : c + 1] = [tuple(b + (a - b).normalized() * s), tuple(b + (e - b).normalized() * s * 0.8)]
        flag(p, i)

    def split(x0, y0, x1, y1, i, path, across=False):
        """Flag broken in two by a zigzag that glows. path runs bottom to top, or left to right when across."""
        n = len(path)
        if across:
            low = [(x0, y0), (x1, y0)] + path[::-1]
            high = path + [(x1, y1), (x0, y1)]
            flag(low, i, range(2, 1 + n), True)
            flag(high, i + 1, range(0, n - 1), True)
        else:
            left = [(x0, y0)] + path + [(x0, y1)]
            right = path[::-1] + [(x1, y0), (x1, y1)]
            flag(left, i, range(1, n), True)
            flag(right, i + 1, range(0, n - 1), True)
        seam(m, path, base + 0.05, EMBER, w=0.24)

    box(-16, -16, -4, -7, 0, (2, 1.3))
    split(-16, -7, -10, 5, 1, [(-13.6, -7), (-12.5, -3.4), (-13.7, -0.4), (-12.4, 5)])
    box(-10, -7, -4, 5, 3, (0, 1.0))
    box(-16, 5, -9, 16, 2)
    box(-9, 5, -4, 16, 4, (0, 1.1))
    split(-4, -16, 7, -6, 2, [(-4, -9.6), (-0.6, -11.4), (2.4, -9.8), (7, -11.9)], True)
    box(-4, -6, 7, 2, 0, (3, 1.2))
    box(7, -16, 16, -9, 3, (3, 1.2))
    box(7, -9, 16, 2, 1)
    box(-4, 2, 4, 9, 3)
    split(4, 2, 16, 9, 4, [(8.8, 2), (10.4, 4.4), (9.3, 6.4), (11.0, 9)])
    box(-4, 9, 9, 16, 1, (0, 1.2))
    box(9, 9, 16, 16, 0)
    seam(m, [(-4, -4.6), (-4, 0.5), (-4, 3.2)], base + 0.03, "#E2571C", w=0.16)
    seam(m, [(1.0, 9), (4, 9), (7.4, 9)], base + 0.03, "#E2571C", w=0.16)


@S.model(tris=500)
def MoltenWall(m):
    m.piece("Body")
    loft(m, [(rect(16, 5), 0), (rect(16, 5), 0.95), (rect(16, 4.2), 1.4)], COAL, tex="stone", c2=COAL2, ts=1.6)
    loft(m, [(rect(16, 3.3), 1.3), (rect(16, 3.3), 6.6)], STONE, tex="brick", c2=STONE2, ts=0.55)
    loft(m, [(rect(16, 3.3), 6.1), (rect(16, 4.5), 6.7), (rect(16, 4.5), 7.2)], DARK, tex="stone", c2=DARK2, ts=1.5)
    # half buttresses at both ends: two walls side by side share a whole one, which hides the joint
    for s in (-1, 1):
        x = s * 7.45
        loft(m, [(rect(1.1, 4.6, x), 1.2), (rect(1.1, 4.6, x), 4.4), (rect(1.1, 3.4, x), 5.9)], ASH, tex="stone", c2=ASH2, ts=1.4)
        # merlons with pale caps
        loft(m, [(rect(4.3, 3.9, s * 4), 7.1), (rect(4.3, 3.9, s * 4), 8.4)], STONE, tex="stone", c2=STONE2, ts=1.5)
        loft(m, [(rect(4.9, 4.5, s * 4), 8.3), (rect(4.9, 4.5, s * 4), 8.75), (rect(3.9, 3.5, s * 4), 9.2)], ASH, tex="stone", c2=ASH2, ts=1.3)
        # glowing arrow slit in an iron frame
        x = s * 4.45
        m.plate((x, 1.72, 0), [(x_, z_) for x_, z_ in ((-1.0, 2.0), (1.0, 2.0), (1.0, 4.6), (0, 5.7), (-1.0, 4.6))], 0.5, IRON, tex="metal", c2=IRON2)
        m.plate((x, 1.95, 0), [(-0.42, 2.5), (0.42, 2.5), (0.42, 4.45), (0, 5.0), (-0.42, 4.45)], 0.24, EMBER, tex="glow")
        m.box((x, 2.02, 3.5), (1.0, 0.2, 0.2), DARK, bevel=0, tex="metal")
        stud(m, (s * 4, 0, 9.2), (0, 0, 1), 0.62, 0.5, sides=4)
        for f in (-1, 1):  # single stones that stand proud of the brickwork
            for bx, bz, w in ((2.35, 5.2, 1.1), (6.15, 2.2, 1.2), (6.2, 5.0, 1.0), (2.5, 2.0, 1.0)):
                m.box((s * bx, f * 1.65, bz), (w, 0.4, 0.62), ASH if (bx > 5) == (bz > 3) else STONE, bevel=0, tex="stone", c2=ASH2)
    # lava running through the gutter behind the battlements
    loft(m, [(rect(16, 1.3), 7.0), (rect(16, 1.3), 7.32)], EMBER, tex="lava", c2=YEL, ts=1.4)
    banner(m, 0, 1.78, 6.3, 1.9, 3.3, badge=2.0, notch=0.8)
    m.box((0, 2.0, 6.35), (4.3, 0.34, 0.34), IRON, bevel=0, tex="metal", c2=IRON2)
    for s in (-1, 1):
        stud(m, (s * 2.1, 2.0, 6.35), (s, 0, 0), 0.34, 0.4)


# ---------------------------------------------------------------------- pillars
@S.model(tris=500)
def MoltenCap(m):
    m.piece("Body")
    low, wide = octo(9.2, 2.0), octo(11.5, 2.6)
    loft(m, [(low, 0), (low, 0.35), (wide, 1.7), (inset(octo(9.9, 2.2), 0.04), 2.78)], STONE, tex="brick", c2=STONE2, ts=0.8)
    outer, inner = octo(12, 2.8), octo(9.9, 2.2)
    rim(m, outer, inner, 1.75, 3.0, IRON, ch=0.2, tex="metal", c2=IRON2)
    mid = octo(4.4, 1.25)
    for i in range(8):
        j = (i + 1) % 8
        chunk(m, inset([inner[i], inner[j], mid[j], mid[i]], 0.09), 2.7, 3.0, (ASH, "#A9B0C4")[i % 2], ch=0.12, tex="stone", c2=ASH2, ts=0.9)
    chunk(m, inset(mid, 0.12), 2.7, 3.0, DARK, ch=0.14, tex="metal", c2=DARK2)
    swirl(m, 0, 0, 2.97, 1.8, arms=5, th=0.09)
    m.lathe((0, 0, 2.9), [(0.42, 0), (0.3, 0.19)], EMBER, sides=6, smooth=False, tex="glow")
    for k in range(4):
        a = 90 * k
        c, s = math.cos(rad(a)), math.sin(rad(a))
        banner(m, -s * 5.85, c * 5.85, 2.1, 0.55, 2.5, face=a, gold=False, notch=0.45)
        for t in (-1, 1):  # corbels carry the rim beside each pennant
            x, y = t * 2.35, 5.3
            m.box((x * c - y * s, x * s + y * c, 1.25), (0.8, 1.1, 1.1), ASH, rot=(0, 0, a), bevel=0, taper=(1, 1.0), tex="stone", c2=ASH2)
        q = Vector((c - s, s + c, 0)).normalized()
        stud(m, (q.x * 6.45, q.y * 6.45, 2.4), q, 0.42, 0.22)


@S.model(tris=250)
def MoltenColumn(m):
    m.piece("Body")
    rnd = random.Random(4)
    for i in range(6):
        a = 60 * i + 30
        x, y = 2.72 * math.cos(rad(a)), 2.72 * math.sin(rad(a))
        r, t = 1.7, a + rnd.uniform(-9, 9)
        c = ("#5B5F70", "#6A6F82", "#535667")[i % 3]
        if i % 2:  # basalt breaks into drums
            z = (3.2, 4.9, 4.0)[i // 2]
            loft(m, [(ngon(6, r, x, y, t), 0), (ngon(6, r, x, y, t), z)], uncool(shade(c, 1.06)), tex="stone", c2=COAL2, ts=1.2)
            loft(m, [(ngon(6, r * 0.96, x, y, t + 7), z - 0.1), (ngon(6, r * 0.96, x, y, t + 7), 7.8)], c, tex="stone", c2=COAL2, ts=1.2)
        else:
            loft(m, [(ngon(6, r, x, y, t), 0), (ngon(6, r, x, y, t), 7.8)], shade(c, 1.06), tex="stone", c2=COAL2, ts=1.2)
    loft(m, [(ngon(6, 3.7), 0), (ngon(6, 3.7), 7.8)], EMBER, tex="lava", c2=YEL, ts=1.3)
    # half an iron collar at each end: stacked columns share a whole one
    o, i = octo(9, 2.3), octo(8.7, 2.25)
    loft(m, [(o, 0), (o, 0.55), (i, 0.75)], uncool(IRON), tex="metal", c2=IRON2)
    loft(m, [(i, 7.25), (o, 7.45), (o, 8)], IRON, tex="metal", c2=IRON2)
    for k in range(4):
        q = Vector((math.cos(rad(45 + 90 * k)), math.sin(rad(45 + 90 * k)), 0))
        stud(m, q * 4.74 + Vector((0, 0, 7.72)), q, 0.26, 0.16, sides=4)


@S.model(tris=800)
def MoltenTower(m):
    m.piece("Body")
    low, wide = octo(9.2, 2.0), octo(13.0, 3.2)
    loft(m, [(low, 0), (low, 0.7), (wide, 3.4), (inset(octo(11.4, 2.7), 0.04), 5.75)], STONE, tex="brick", c2=STONE2, ts=0.8)
    band = octo(13.6, 3.35)
    loft(m, [(band, 3.3), (band, 4.1)], DARK, tex="metal", c2=DARK2)
    outer, inner = octo(14, 3.5), octo(11.4, 2.7)
    rim(m, outer, inner, 4.9, 6.0, IRON, ch=0.22, tex="metal", c2=IRON2)
    ring, mid = octo(6.4, 1.8), octo(5.4, 1.5)
    for i in range(8):
        j = (i + 1) % 8
        chunk(m, inset([inner[i], inner[j], ring[j], ring[i]], 0.1), 5.7, 6.0, (ASH, "#A9B0C4")[i % 2], ch=0.14, tex="stone", c2=ASH2, ts=1.0)
    rim(m, ring, mid, 5.7, 6.03, GOLD, ch=0.08, tex="metal", c2=GOLD2)
    chunk(m, inset(mid, 0.05), 5.7, 5.98, CRIM, ch=0.1, tex="cloth", c2=CRIM2)
    swirl(m, 0, 0, 5.95, 2.5, arms=5, th=0.1)
    m.lathe((0, 0, 5.9), [(0.75, 0), (0.6, 0.2)], EMBER, sides=6, smooth=False, tex="glow")
    for k in range(4):
        a = 90 * k
        c, s = math.cos(rad(a)), math.sin(rad(a))
        banner(m, -s * 7.0, c * 7.0, 5.3, 1.7, 3.4, face=a, notch=0.8)
        stud(m, (-s * 7.15, c * 7.15, 3.9), (-s, c, 0), 0.75, 0.3, sides=4)
        # corner turret with a fire bowl
        q = Vector((c - s, s + c)).normalized()
        turn = a + 45

        def spin(pts):
            return [(q.x * 7.35 + u * math.cos(rad(turn)) - v * math.sin(rad(turn)), q.y * 7.35 + u * math.sin(rad(turn)) + v * math.cos(rad(turn))) for u, v in pts]

        loft(m, [(spin(rect(1.0, 2.0)), 3.4), (spin(rect(2.1, 3.2)), 4.6), (spin(rect(2.1, 3.2)), 6.35)], STONE, tex="stone", c2=STONE2, ts=1.2)
        chunk(m, spin(rect(2.6, 3.7)), 6.2, 6.75, ASH, ch=0.28, tex="stone", c2=ASH2, ts=1.2)
        x, y = q.x * 7.35, q.y * 7.35
        m.lathe((x, y, 6.65), [(0.6, 0), (1.08, 0.5), (0.9, 0.55)], GOLD, sides=6, smooth=False, tex="metal", c2=GOLD2)
        tongue(m, (x, y, 7.0), 2.0, 0.8, EMBER, tip=(q.x * 0.45, q.y * 0.45), turn=turn)
        tongue(m, (x - q.x * 0.5, y - q.y * 0.5, 7.0), 1.4, 0.5, YEL, tip=(0.05, 0.05), sides=4, turn=turn)


# ---------------------------------------------------------------------- moving platforms
@S.model(tris=500)
def MoltenBouncer(m):
    """Forge bellows: the leather bag is the spring, the nozzle breathes fire."""
    m.piece("Body")
    o = octo(7.4, 2.0)
    loft(m, [(o, 0), (o, 0.55), (octo(6.6, 1.8), 0.9)], DARK, tex="metal", c2=DARK2)
    m.lathe((0, 2.9, 1.0), [(0.95, 0), (0.62, 0.6), (0.62, 0.95), (0.8, 1.15)], GOLD, rot=(-90, 0, 0), sides=8, smooth=False, tex="metal", c2=GOLD2)
    m.lathe((0, 3.9, 1.0), [(0.55, 0), (0.55, 0.2)], EMBER, rot=(-90, 0, 0), sides=8, smooth=False, tex="glow")
    for s in (-1, 1):
        bar(m, (s * 0.9, -2.8, 0.45), (s * 1.35, -4.1, 0.65), (0.6, 0.8), WOOD, tex="wood", c2=WOOD2, sides=5)
        for t in (-1, 1):
            m.box((s * 2.75, t * 2.75, 0.75), (1.0, 1.5, 0.7), IRON, rot=(0, 0, -45 * s * t), bevel=0, taper=0.7, tex="metal", c2=IRON2)
    m.piece("Extra", joint=(0, 0, 0.8))
    for i, (r, c) in enumerate(((2.9, "#B5532E"), (3.0, "#D0683A"), (2.9, "#B5532E"))):
        z = 0.75 + i * 0.55
        m.lathe((0, 0, z), [(2.35, 0), (r, 0.28), (2.35, 0.56)], c, sides=12, smooth=False, tex="cloth", c2="#6E1F34")
    m.lathe((0, 0, 2.35), [(3.1, 0), (3.45, 0.2), (3.45, 0.5), (3.2, 0.62), (2.9, 0.55)], GOLD, sides=12, smooth=False, tex="metal", c2=GOLD2)
    for i in range(6):
        a0, a1 = 60 * i + 3, 60 * i + 57
        p = [(1.15 * math.cos(rad(a0 + 4)), 1.15 * math.sin(rad(a0 + 4))), (2.85 * math.cos(rad(a0)), 2.85 * math.sin(rad(a0))), (2.85 * math.cos(rad((a0 + a1) / 2)), 2.85 * math.sin(rad((a0 + a1) / 2))), (2.85 * math.cos(rad(a1)), 2.85 * math.sin(rad(a1))), (1.15 * math.cos(rad(a1 - 4)), 1.15 * math.sin(rad(a1 - 4)))]
        chunk(m, p, 2.8, 3.02, (CRIM, "#FFE9C2")[i % 2], ch=0.1, tex="cloth", c2=(CRIM2, "#E8A860")[i % 2])
    m.lathe((0, 0, 2.8), [(1.05, 0), (0.95, 0.35), (0.5, 0.5)], EMBER, sides=6, smooth=False, tex="glow")


def half_gear(m, x, y, z, r, th, color, out, teeth=3, **kw):
    """The part of a cog that sticks out of the deck, pointing along out (degrees)."""
    pts = []
    for i in range(teeth):
        for a, k in ((-17, 0.72), (-10, 1.0), (10, 1.0), (17, 0.72)):
            t = rad(out + 58 * (i - (teeth - 1) / 2) + a)
            pts.append((x + r * k * math.cos(t), y + r * k * math.sin(t)))
    return loft(m, [(pts, z), (pts, z + th)], color, **kw)


@S.model(tris=400)
def MoltenMover(m):
    """Chain lift: iron deck that rides on two chains between four gold cogs."""
    m.piece("Body")
    inner = octo(10, 1.6, 5.6)
    loft(m, [(octo(9.4, 1.7, 5.2), 0), (inset(inner, 0.04), 1.78)], DARK, tex="metal", c2=DARK2)
    rim(m, octo(11.4, 2.1, 7.0), inner, 0.95, 2.0, IRON, ch=0.16, tex="metal", c2=IRON2)
    chunk(m, rect(3.1, 5.4), 1.7, 2.0, "#A9B0C4", ch=0.12, tex="metal", c2=ASH2)
    for s in (-1, 1):
        end = [(1.65, -2.7), (3.35, -2.7), (4.9, -1.15), (4.9, 1.15), (3.35, 2.7), (1.65, 2.7)]
        chunk(m, [(s * x, y) for x, y in end][::s], 1.7, 2.0, ASH, ch=0.12, tex="metal", c2=ASH2)
        chunk(m, [(s * a, b) for a, b in ((4.5, 0), (3.1, 1.8), (2.1, 1.8), (3.5, 0), (2.1, -1.8), (3.1, -1.8))][::s], 1.9, 2.07, GOLD, ch=0.05, tex="metal", c2=GOLD2)
        for t in (-1, 1):
            half_gear(m, s * 4.15, t * 2.15, 0.6, 2.1, 0.75, GOLD, math.degrees(math.atan2(t, s)), tex="metal", c2=GOLD2)
        for k in range(4):  # chain links, on edge and lying down by turns
            flat = k % 2
            m.box((1.45 * (k - 1.5), s * 3.68, 1.4), (1.35 if flat else 1.6, 0.8 if flat else 0.36, 0.26 if flat else 0.7), ASH if flat else DARK, bevel=0, tex="metal", c2=IRON2)
    chunk(m, ngon(4, 1.05), 1.9, 2.07, CRIM, ch=0.08, tex="cloth", c2=CRIM2)


@S.model(tris=350)
def MoltenCrumble(m):
    """Cooling crust: ash-coloured shards adrift on lava."""
    m.piece("Body")
    rnd = random.Random(11)
    edge = pool(5, 11, 4.0, 0.05, sx=1.0, sy=1.0)
    edge = [(max(-4, min(4, x * 1.12)), max(-4, min(4, y * 1.12))) for x, y in edge]
    lava = inset(edge, 0.4)
    loft(m, [(inset(edge, 2.0), 0), (inset(edge, 0.9), 0.55), (lava, 1.35)], EMBER, tex="lava", c2=YEL, ts=0.9)
    seeds = [(-3.0, -2.6), (-0.6, -3.1), (2.6, -2.7), (-3.3, 0.9), (-1.2, -0.7), (1.3, -0.3), (3.4, 0.9), (-1.5, 2.7), (1.7, 3.0)]
    for i, p in enumerate(seeds):
        cell = edge
        for j, q in enumerate(seeds):
            if i == j:
                continue
            n = Vector((q[0] - p[0], q[1] - p[1]))
            mid = Vector(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))
            out = []
            for a, b in zip(cell, cell[1:] + cell[:1]):
                da, db = (Vector(a) - mid).dot(n), (Vector(b) - mid).dot(n)
                if da <= 0:
                    out.append(a)
                if (da < 0) != (db < 0) and abs(da - db) > 1e-6:
                    t = da / (da - db)
                    out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            cell = out
        cell = [c for c, d in zip(cell, cell[1:] + cell[:1]) if (Vector(c) - Vector(d)).length > 0.25]
        cell = inset(cell, 0.16)
        c = ("#9B959B", "#ABA5A8", "#8B868F")[i % 3]
        loft(m, [(inset(cell, 0.12), 0.95 + rnd.uniform(-0.25, 0.1)), (cell, 1.72), (inset(cell, 0.16), 2.0)], c, tex="stone", c2="#54303C", ts=0.8)
        top = [Vector(q) for q in inset(cell, 0.16)]
        mid = sum(top, Vector((0, 0))) / len(top)
        start = min(((a + b) / 2 for a, b in zip(top, top[1:] + top[:1])), key=lambda q: (q - Vector((0.4, 0.2))).length)
        d = mid - start
        side = Vector((-d.y, d.x)).normalized() * (0.17 if i % 2 else -0.17)
        seam(m, [start + d * 0.0, start + d * 0.45 + side, start + d * 1.0 - side, start + d * 1.6 + side * 0.6], 2.035, EMBER, w=0.17, ends=(1.8, 0.2))


@S.model(tris=800)
def MoltenCannon(m):
    m.piece("Body")
    # carriage: planks, iron-strapped cheeks, four truck wheels
    chunk(m, rect(5.0, 7.6), 0.7, 1.3, WOOD, ch=0.12, drop=0.12, tex="wood", c2=WOOD2)
    for s in (-1, 1):
        cheek = [(-3.4, 1.0), (3.2, 1.0), (2.6, 2.6), (1.0, 4.3), (-1.0, 4.3), (-2.2, 2.6), (-3.4, 2.1)]
        side_plate(m, s * 2.85, cheek, 0.7, WOOD, tex="wood", c2=WOOD2)
        side_plate(m, s * 2.87, [(-1.25, 3.3), (1.25, 3.3), (1.0, 4.42), (-1.0, 4.42)], 0.82, IRON, tex="metal", c2=IRON2)
        m.lathe((s * 3.2, 0, 3.8), [(0.85, 0), (0.75, 0.3), (0.35, 0.42)], GOLD, rot=(0, 90 * s, 0), sides=8, smooth=False, tex="metal", c2=GOLD2)
        for y in (-2.3, 2.2):
            m.lathe((s * 2.95, y, 1.05), [(1.05, 0), (1.05, 0.62), (0.5, 0.74)], DARK, rot=(0, 90 * s, 0), sides=8, smooth=False, tex="metal", c2=DARK2)
            stud(m, (s * 3.68, y, 1.05), (s, 0, 0), 0.4, 0.2)
    m.piece("Head", joint=(0, 0, 3.8))
    tilt = (-45, 0, 0)
    P = (0, 0, 3.8)
    m.lathe(P, [(0, -3.3), (0.62, -3.05), (0.5, -2.6), (1.65, -2.45), (2.35, -1.6), (2.4, 0.2), (2.25, 3.4), (2.05, 3.4), (2.0, 0.3), (0, 0.3)], IRON, rot=tilt, sides=12, smooth=False, tex="metal", c2=IRON2)
    m.lathe(P, [(1.99, 0.2), (1.97, 0.42)], EMBER, rot=tilt, sides=12, smooth=False, tex="lava", c2=YEL)

    def ring(z0, z1, r0, r1, color, c2, tex="metal", ch=0.12):
        hoop(m, [(ngon(12, r0), z0), (ngon(12, r1), z0 + ch), (ngon(12, r1), z1 - ch), (ngon(12, r0), z1)], color, loc=P, rot=tilt, tex=tex, c2=c2)

    ring(3.0, 4.2, 2.04, 2.85, GOLD, GOLD2, ch=0.22)
    ring(1.5, 2.2, 2.2, 2.55, CRIM, CRIM2, tex="cloth")
    ring(-1.35, -0.65, 2.2, 2.62, DARK, DARK2)
    # lit fuse on the breech
    m.tube([(0, -1.75, 3.5), (0, -2.6, 3.95), (0, -2.9, 4.5)], [0.2, 0.16, 0.14], "#FFE9C2", sides=4, curve=False, tex="cloth", c2="#C08A50")
    tongue(m, (0, -2.9, 4.4), 1.0, 0.42, EMBER, tip=(0.15, -0.2))


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def MoltenPropKiln(m):
    """Bottle kiln, the tall one: glowing mouth, iron hoops, fire out of the top."""
    m.piece("Body")
    m.lathe((0, 0, 0), [(3.3, 0), (3.3, 0.7), (2.95, 0.9)], COAL, rot=(0, 0, 22.5), sides=8, smooth=False, tex="stone", c2=COAL2)
    m.lathe((0, 0, 0), [(2.85, 0.8), (2.95, 3.4), (2.4, 5.2), (1.45, 7.0), (1.2, 8.7)], "#C67A62", rot=(0, 0, 22.5), sides=8, smooth=False, tex="brick", c2="#7A3558", ts=0.9)
    m.lathe((0, 0, 0), [(1.2, 8.5), (1.75, 9.0), (1.75, 9.5), (1.3, 9.55), (1.2, 9.2)], ASH, rot=(0, 0, 22.5), sides=8, smooth=False, tex="stone", c2=ASH2)
    for z, r0, r1 in ((3.35, 3.12, 3.05), (6.3, 1.98, 1.8)):
        m.lathe((0, 0, z), [(r0, 0), (r1, 0.5)], IRON, rot=(0, 0, 22.5), sides=8, smooth=False, tex="metal", c2=IRON2)
    arch = [(-1.0, 0.6), (1.0, 0.6), (1.0, 2.0), (0.6, 2.75), (-0.6, 2.75), (-1.0, 2.0)]
    m.plate((0, 2.8, 0), [(x * 1.75, 0.6 + (z - 0.6) * 1.5) for x, z in arch], 0.7, IRON, tex="metal", c2=IRON2)
    m.plate((0, 3.05, 0), [(x * 1.25, 0.6 + (z - 0.6) * 1.28) for x, z in arch], 0.4, EMBER, tex="lava", c2=YEL, ts=1.2)
    loft(m, [(pool(3, 8, 1.6, 0.12, 0, 3.9, 1.1, 0.9), 0), (pool(3, 8, 1.35, 0.12, 0, 3.9, 1.1, 0.9), 0.3)], EMBER, tex="lava", c2=YEL)
    # lava running out: the top edge sits inside the door plate, then it bends, fans out and sinks into the puddle
    run = [[(-w, 2.95), (w, 2.95), (w, y - c), (w - c, y), (c - w, y), (-w, y - c)] for w, y, c in ((1.45, 4.75, 0.6), (1.3, 3.9, 0.4), (1.24, 3.2, 0.05))]
    loft(m, list(zip(run, (0, 0.45, 1.15))), EMBER, tex="lava", c2=YEL, ts=1.2, smooth=True)
    for k in range(5):  # rivets on the big hoop, clear of the mouth
        a = rad(135 + 45 * k + 22.5)
        stud(m, (math.cos(a) * 3.0, math.sin(a) * 3.0, 3.6), (math.cos(a), math.sin(a), 0), 0.3, 0.25, sides=4)
    # brass flue from the firebox to the neck
    m.tube([(2.6, 0.9, 1.7), (3.7, 1.1, 2.2), (3.6, 0.9, 5.2), (1.2, 0.3, 6.9)], [0.42, 0.42, 0.42, 0.42], GOLD, sides=6, curve=False, smooth=False, tex="metal", c2=GOLD2)
    m.lathe((3.66, 1.0, 3.5), [(0.6, 0), (0.6, 0.45)], CRIM, sides=6, smooth=False, tex="metal", c2=CRIM2)
    tongue(m, (0.1, 0, 9.1), 2.9, 1.05, EMBER, tip=(0.4, 0.1), full=True, sides=6)
    tongue(m, (-0.65, 0.1, 9.1), 1.9, 0.6, RED, tip=(-0.6, 0.0), full=True)
    tongue(m, (0.15, 0.6, 9.1), 1.9, 0.6, YEL, tip=(0.15, 0.1), full=True)


@S.model(tris=500)
def MoltenPropAnvil(m):
    m.piece("Body")
    m.lathe((0, 0, 0), [(2.0, 0), (1.7, 0.5), (1.6, 2.2)], WOOD, sides=9, smooth=False, tex="wood", c2=WOOD2)
    m.lathe((0, 0, 1.35), [(1.76, 0), (1.74, 0.45)], DARK, sides=9, smooth=False, tex="metal", c2=DARK2)
    st, d = "#8FA0C2", IRON2
    loft(m, [(rect(2.3, 1.8), 2.1), (rect(2.3, 1.8), 2.5), (rect(1.5, 1.1), 3.0), (rect(1.6, 1.2), 3.4), (rect(3.4, 1.9), 3.8), (rect(3.4, 1.9), 4.6), (rect(3.2, 1.7), 4.7)], st, tex="metal", c2=d)
    m.lathe((-1.6, 0, 4.25), [(0.62, 0), (0.45, 1.0), (0, 2.1)], st, rot=(0, -84, 0), sides=6, smooth=False, tex="metal", c2=d)
    m.box((2.0, 0, 4.35), (1.2, 1.4, 0.55), st, bevel=0.1, tex="metal", c2=d)
    # hot blade on the face, hammer against the stump
    m.plate((0.2, 0.05, 4.78), [(-1.7, -0.3), (1.5, -0.3), (2.3, 0.0), (1.5, 0.3), (-1.7, 0.3)], 0.16, EMBER, rot=(90, 0, 18), tex="glow")
    m.plate((0.2, 0.05, 4.82), [(-1.6, -0.09), (1.45, -0.09), (1.9, 0.0), (1.45, 0.09), (-1.6, 0.09)], 0.2, YEL, rot=(90, 0, 18), tex="glow")
    c, w = math.cos(rad(18)), math.sin(rad(18))
    m.box((0.2 - 1.8 * c, 0.05 - 1.8 * w, 4.86), (0.34, 1.5, 0.34), GOLD, rot=(0, 0, 18), bevel=0.06, tex="metal", c2=GOLD2)
    bar(m, (0.2 - 1.9 * c, 0.05 - 1.9 * w, 4.86), (0.2 - 3.0 * c, 0.05 - 3.0 * w, 4.86), 0.36, CRIM, sides=5, tex="cloth", c2=CRIM2)
    m.lathe((0.2 - 3.1 * c, 0.05 - 3.1 * w, 4.6), [(0.18, 0), (0.3, 0.26), (0.18, 0.52)], GOLD, sides=5, smooth=False, tex="metal", c2=GOLD2)
    bar(m, (-1.35, 1.75, 0.05), (-0.55, 1.5, 3.0), 0.3, "#D9A05A", tex="wood", c2=WOOD, sides=5)
    m.box((-0.5, 1.5, 3.1), (1.7, 0.8, 0.8), IRON, rot=(0, 16, 0), bevel=0.1, tex="metal", c2=IRON2)


@S.model(tris=500)
def MoltenPropBrazier(m):
    m.piece("Body")
    for k in range(3):
        a = rad(90 + 120 * k)
        c, s = math.cos(a), math.sin(a)
        m.tube([(c * 2.08, s * 2.08, 0.3), (c * 1.15, s * 1.15, 1.5), (c * 1.4, s * 1.4, 3.2)], [0.36, 0.32, 0.32], IRON, sides=5, tex="metal", c2=IRON2, smooth=False)
        m.box((c * 2.15, s * 2.15, 0.28), (0.96, 0.96, 0.56), GOLD, rot=(0, 0, math.degrees(a)), bevel=0, taper=0.8, tex="metal", c2=GOLD2)
    m.lathe((0, 0, 1.45), [(1.15, 0), (1.15, 0.3)], GOLD, sides=8, smooth=False, tex="metal", c2=GOLD2)
    m.lathe((0, 0, 2.4), [(0.9, 0), (1.9, 0.7), (2.25, 1.6)], DARK, sides=8, smooth=False, tex="metal", c2=DARK2)
    m.lathe((0, 0, 3.8), [(2.3, 0), (2.5, 0.2), (2.4, 0.5), (1.9, 0.5), (1.9, 0.2)], GOLD, sides=8, smooth=False, tex="metal", c2=GOLD2)
    m.lathe((0, 0, 3.95), [(2.02, 0), (1.3, 0.45), (0, 0.75)], EMBER, sides=8, smooth=False, tex="lava", c2=YEL)
    tongue(m, (0, -0.15, 4.2), 3.4, 0.95, EMBER, tip=(0.5, -0.1), full=True, sides=6)
    for k, h in enumerate((1.9, 2.2, 1.7, 2.1, 1.8)):
        a = rad(18 + 72 * k)
        c, w = math.cos(a), math.sin(a)
        tongue(m, (c * 1.15, w * 1.15, 4.1), h, 0.56, (RED, EMBER)[k % 2], tip=(c * 0.85, w * 0.85), sides=4, turn=math.degrees(a))
    tongue(m, (0.25, 0.6, 4.2), 2.3, 0.55, YEL, tip=(0.25, 0.2), full=True)
    tongue(m, (-0.6, 0.35, 4.2), 1.7, 0.45, YEL, tip=(-0.2, 0.2), sides=4)


@S.model(tris=500)
def MoltenPropBasalt(m):
    """Low clump of basalt columns with lava between the feet."""
    m.piece("Body")
    loft(m, [(pool(8, 10, 3.0, 0.12), 0), (pool(8, 10, 2.7, 0.12), 0.35)], EMBER, tex="lava", c2=YEL)
    spots = [(0, -0.4, 4.4, 1.1), (1.55, 0.25, 3.0, 0.95), (-1.5, 0.35, 3.5, 1.0), (0.45, 1.45, 2.0, 0.95), (-1.0, 2.0, 1.1, 0.75), (1.4, -1.6, 2.2, 0.9), (-1.35, -1.6, 2.5, 0.9), (2.5, 1.6, 0.9, 0.65)]
    for i, (x, y, h, r) in enumerate(spots):
        c = ("#5F6479", "#6C7289", "#565A6D")[i % 3]
        p = ngon(6, r, x, y, 11 * i)
        loft(m, [(p, 0), (p, h - 0.3)], c, tex="stone", c2=COAL2, ts=0.9)
        loft(m, [(ngon(6, r * 1.04, x, y, 11 * i), h - 0.35), (ngon(6, r * 0.88, x, y, 11 * i), h)], ASH, tex="stone", c2=ASH2, ts=0.9)


@S.model(tris=500)
def MoltenPropCrucible(m):
    m.piece("Body")
    for s in (-1, 1):
        m.box((s * 1.15, 0, 0.3), (0.7, 4.0, 0.6), WOOD, bevel=0.1, tex="wood", c2=WOOD2)
    m.lathe((0, 0, 0.55), [(1.2, 0), (1.9, 0.7), (2.05, 1.7), (1.75, 2.5)], IRON, sides=10, smooth=False, tex="metal", c2=IRON2)
    m.lathe((0, 0, 2.9), [(1.8, 0), (2.1, 0.15), (2.1, 0.45), (1.6, 0.45), (1.6, 0.1)], DARK, sides=10, smooth=False, tex="metal", c2=DARK2)
    m.lathe((0, 0, 3.0), [(1.6, 0), (1.5, 0.2)], YEL, sides=10, smooth=False, tex="lava", c2="#FFFBD0")
    m.lathe((0, 0, 1.55), [(2.12, 0), (2.14, 0.4)], GOLD, sides=10, smooth=False, tex="metal", c2=GOLD2)
    # pouring lip and the glowing run down the side
    m.plate((0, 2.1, 3.2), [(-0.6, -0.3), (0.6, -0.3), (0.75, 0.15), (-0.75, 0.15)], 0.9, DARK, tex="metal", c2=DARK2)
    m.tube([(0, 1.5, 3.32), (0, 2.55, 3.3), (0, 2.6, 2.0), (0, 2.5, 0.2)], [0.35, 0.38, 0.28, 0.34], EMBER, sides=5, tex="lava", c2=YEL, ts=0.9, smooth=False)
    loft(m, [(pool(6, 8, 1.1, 0.15, 0, 2.7), 0), (pool(6, 8, 0.85, 0.15, 0, 2.7), 0.25)], EMBER, tex="lava", c2=YEL)
    for s in (-1, 1):
        m.torus((s * 2.25, 0, 2.3), 0.55, 0.17, GOLD, rot=(0, 90, 0), sides=8, ring=4, smooth=False, tex="metal", c2=GOLD2)


S.run()
