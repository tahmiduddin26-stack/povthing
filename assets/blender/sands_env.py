"""Scorch Sands world kit: desert ruins. The ground is a calm dark orange-tan; everything players stand on is pale
sandstone framed by a turquoise line and gold, so platforms and monsters both lift off the floor."""

import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from kit import INK, shade
from mathutils import Euler, Matrix, Vector

S = kit.Set("sands_env")

SAND, SAND_D = "#C07A3A", "#A85C2C"  # floor
PAVE, PAVE_D = "#B5804C", "#945234"
STONE, STONE_D = "#F2D08F", "#DB8F52"  # platforms
BLOCK, BLOCK_D = "#E0AC68", "#B4623E"
GOLD, GOLD_D = "#FFB92B", "#D8561E"
TURQ, TURQ_D = "#22CFC0", "#1377B4"
LAPIS, LAPIS_D = "#3266EA", "#3426A0"
PALM, PALM_D = "#62C63C", "#12805E"
CLAY, CLAY_D = "#D9653A", "#8E2C4A"
DEEP = "#5A2338"  # shadow gaps

stone = dict(tex="bone", c2=STONE_D)
block = dict(tex="brick", c2=BLOCK_D)
gold = dict(tex="metal", c2=GOLD_D)
turq = dict(tex="skin", c2=TURQ_D)
lapis = dict(tex="skin", c2=LAPIS_D)


# ---------------------------------------------------------------------- helpers
def rad(a):
    return math.radians(a)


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


def up(m, sign=1):
    """Open shapes have no inside, so point the last part's faces up by hand."""
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    if sum(f.normal.z * f.area for f in me.polygons) * sign < 0:
        me.flip_normals()
    return m


def ccw(pts):
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    return list(pts) if a > 0 else list(pts)[::-1]


def inset(pts, d):
    """Shrink a counter-clockwise outline by d."""
    out = []
    for i, p in enumerate(pts):
        a, b, c = Vector(pts[i - 1]), Vector(p), Vector(pts[(i + 1) % len(pts)])
        e, f = (b - a).normalized(), (c - b).normalized()
        n1, n2 = Vector((-e.y, e.x)), Vector((-f.y, f.x))
        q = b + (n1 + n2) / max(0.35, 1 + n1.dot(n2)) * d
        out.append((q.x, q.y))
    return out


def poly(m, pts, top, depth, color, ch=0.1, chz=None, gap=0.0, taper=0.0, **kw):
    """Paving stone: flat outline in XY, level top at Z = top, bevelled rim. Always a closed
    solid: the kit decides what is buried by counting walls, and open shapes make it delete faces that show.
    gap shrinks the outline so neighbours leave a joint; taper pulls the foot inwards."""
    pts = inset(ccw([tuple(p) for p in pts]), gap) if gap else ccw([tuple(p) for p in pts])
    chz = ch if chz is None else chz
    rings = [(inset(pts, ch), top), (pts, top - chz), (inset(pts, taper) if taper else pts, top - depth)]
    if not ch:
        del rings[1]  # square rim, no zero-width chamfer
        rings[0] = (pts, top)
    bm = bmesh.new()
    vs = [[bm.verts.new((x, y, z)) for x, y in ring] for ring, z in rings]
    bm.faces.new(vs[0])
    n = len(pts)
    for a, b in zip(vs, vs[1:]):
        for i in range(n):
            bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]))
    kw.setdefault("smooth", False)
    bm.faces.new(vs[-1])
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def ngon(r, n, start=0.0, c=(0, 0)):
    return [(c[0] + r * math.cos(rad(start + 360 * i / n)), c[1] + r * math.sin(rad(start + 360 * i / n))) for i in range(n)]


def turned(pts, a):
    c, s = math.cos(rad(a)), math.sin(rad(a))
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def stack(m, rings, color, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Closed block from rectangles [(half x, half y, z, corner cut)], bottom to top: plinths, cornices, walls."""
    cut = any(len(r) > 3 for r in rings)
    bm = bmesh.new()
    vs = []
    for r in rings:
        hx, hy, z = r[:3]
        c = r[3] if len(r) > 3 else 0.01
        q = [(hx, -hy + c), (hx, hy - c), (hx - c, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c), (-hx + c, -hy), (hx - c, -hy)] if cut else [(hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy)]
        vs.append([bm.verts.new((x, y, z)) for x, y in q])
    n = len(vs[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(vs[0])
    bm.faces.new(vs[-1])
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def band(m, prof, color, sides=12, start=0.0, loop=False, **kw):
    """Closed ring or collar from [(radius, z)]. loop = joins last to first, leaving the middle open (muzzles)."""
    bm = bmesh.new()
    rows = [[bm.verts.new((r * math.cos(rad(start + 360 * i / sides)), r * math.sin(rad(start + 360 * i / sides)), z)) for i in range(sides)] for r, z in prof]
    for a, b in list(zip(rows, rows[1:])) + ([(rows[-1], rows[0])] if loop else []):
        for i in range(sides):
            bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
    if not loop:
        bm.faces.new(rows[0])
        bm.faces.new(rows[-1])
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def holed(m, loops, color, **kw):
    """Closed ring from outlines with the same number of points [(points, z)], joined last to first: a slab with a hole."""
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for x, y in pts] for pts, z in loops]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def facing(d):
    """Turn a plate so its front looks along d."""
    d = Vector(d).normalized()
    return (math.degrees(math.asin(d.z)), 0, math.degrees(math.atan2(-d.x, d.y)))


def on(c, r, d, push=0.0):
    """Point on the ellipsoid (centre c, radii r) in direction d."""
    q = math.sqrt(sum((d[i] / r[i]) ** 2 for i in range(3)))
    n = Vector((d[0] / r[0] ** 2, d[1] / r[1] ** 2, d[2] / r[2] ** 2)).normalized()
    return Vector([c[i] + d[i] / q for i in range(3)]) + n * push, n


def frond(m, base, tip, width, color, lift=1.0, shape=(0.25, 0.9, 0.55, 1.0, 0.55, 0.85, 0.4, 0.0), thick=0.14, droop=0.3, **kw):
    """Palm frond: a toothed blade folded over its rib, arching from base to tip."""
    b, t, u = Vector(base), Vector(tip), Vector((0, 0, 1))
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
            rows.append([bm.verts.new(q) for q in (p - side * w - nn * w * droop, p + nn * thick, p + side * w - nn * w * droop)])
    for a, c in zip(rows, rows[1:]):
        for j in range(3):
            q = list(dict.fromkeys([a[j % len(a)], a[(j + 1) % 3 % len(a)], c[(j + 1) % 3 % len(c)], c[j % len(c)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    bm.faces.new(rows[0])
    kw.setdefault("smooth", False)
    kw.setdefault("tex", "leaf")
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def orb(m, loc, r, color, u=8, v=6, squash=1.0, **kw):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bmesh.ops.scale(bm, vec=(1, 1, squash), verts=bm.verts)
    return m._add(bm, loc, (0, 0, 0), color, **kw)


def mound(m, x, y, rx, ry, h, color=SAND, sides=9, seed=0, **kw):
    """Low drift of sand."""
    bm = bmesh.new()
    rows = []
    for k, z in ((1.0, 0.0), (0.66, 0.68), (0.0, 1.0)):
        if k == 0:
            rows.append([bm.verts.new((x, y, h))])
            continue
        rows.append([])
        for i in range(sides):
            w = 1 + 0.1 * math.sin(i * 2.3 + seed * 1.7)
            a = 2 * math.pi * i / sides
            rows[-1].append(bm.verts.new((x + rx * k * w * math.cos(a), y + ry * k * w * math.sin(a), z * h)))
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((rows[0][i], rows[0][j], rows[1][j], rows[1][i]))
        bm.faces.new((rows[1][i], rows[1][j], rows[2][0]))
    kw.setdefault("tex", "shell")
    kw.setdefault("c2", SAND_D)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=True, **kw)
    return up(m)


def sunburst(m, top, r, rays=8, z0=0.4, sink=0.18, disc=GOLD, ray=GOLD, ring=LAPIS, start=0.0):
    """Sun emblem let into a floor: disc, ring and short rays, all level."""
    poly(m, ngon(r * 0.5, 8, 22.5), top, z0, disc, ch=0.1, chz=sink, **gold)
    for i in range(rays):
        a = start + 360 * i / rays
        w = 180 / rays * 0.62
        p = [(r * 0.62 * math.cos(rad(a - w)), r * 0.62 * math.sin(rad(a - w))), (r * math.cos(rad(a)), r * math.sin(rad(a))), (r * 0.62 * math.cos(rad(a + w)), r * 0.62 * math.sin(rad(a + w)))]
        poly(m, p, top, z0, ray if i % 2 == 0 else ring, ch=0.07, chz=sink, **(gold if i % 2 == 0 else lapis))
    return m


# ---------------------------------------------------------------------- ground
@S.model(tris=300, res=1024)
def SandsTile(m):
    m.piece("Body")
    stack(m, [(16, 16, 0), (16, 16, 1.82)], SAND, tex="skin", c2="#97502A", ts=4.2)
    tints = ((PAVE, PAVE_D), ("#BD8950", "#A05C38"), ("#AC7444", "#8A4B32"))
    k = 0
    for side in range(4):
        runs = [(-16, -11), (-11, -3.2), (-3.2, 3.6), (3.6, 11)]
        for i, (a, b) in enumerate(runs):
            c, d = tints[(side * 5 + i * 2 + (i == 2)) % 3]
            cracked = (side + i) % 4 == 2
            poly(m, turned(rect(a, 11, b, 16), side * 90), 2.0, 0.6, c, ch=0.16, chz=0.21, gap=0.13, tex="stone" if cracked else "bone", c2="#C98C58" if cracked else d, ts=2.0 if cracked else 3)
            k += 1
    # round court in the middle, half taken by the sand
    for i in range(8):
        if i in (2, 5):
            continue
        a0, a1 = 45 * i, 45 * (i + 1)
        c, d = tints[(i * 2 + i // 3) % 3]
        pts = [(r * math.cos(rad(a)), r * math.sin(rad(a))) for r, a in ((4.0, a0), (8.2, a0), (8.2, a1), (4.0, a1))]
        poly(m, pts, 2.0, 0.6, c, ch=0.16, chz=0.21, gap=0.15, tex="bone", c2=d, ts=3)
    # worn sun carved into the middle stone
    poly(m, ngon(3.7, 8, 0), 2.0, 0.6, "#BD8950", ch=0.18, chz=0.21, tex="bone", c2="#A05C38", ts=3)
    poly(m, ngon(1.3, 8, 0), 2.07, 0.3, "#C8955A", ch=0.1, chz=0.12, tex="bone", c2="#A05C38", ts=3)
    for i in range(4):
        a = 90 * i
        poly(m, [(r * math.cos(rad(b)), r * math.sin(rad(b))) for r, b in ((1.6, a - 24), (3.0, a), (1.6, a + 24))], 2.07, 0.3, "#A9713F", ch=0.07, chz=0.12, tex="bone", c2="#8A4B32", ts=3)


# ---------------------------------------------------------------------- arena
def deck(m, top, r, cut, base, frame, line, seal, corner=GOLD, rays=8):
    """The walking surface every platform shares: pale frame, turquoise line, pale field, gold sun."""
    a, b, c = r - frame, r - frame - line, r - 0.05
    for k in range(4):
        poly(m, turned(rect(-a, -c, a, -a), 90 * k), top, 0.5, STONE, ch=0.12, chz=top - base + 0.02, gap=0.05, **stone)
        poly(m, turned([(a, -c), (c - cut, -c), (c, -c + cut), (c, -a), (a, -a)], 90 * k), top, 0.5, corner, ch=0.12, chz=top - base + 0.02, gap=0.05, **gold)
        poly(m, turned([(-a, -a), (a, -a), (b, -b), (-b, -b)], 90 * k), top, 0.5, TURQ, ch=0.08, chz=top - base + 0.02, gap=0.04, **turq)
        q = seal + 0.12
        poly(m, turned([(q, 0), (b, 0), (b, b), (0, b), (0, q), (q * 0.71, q * 0.71)], 90 * k), top, 0.5, STONE if k % 2 else "#EBC27C", ch=0.12, chz=top - base + 0.02, gap=0.06, **stone)
    return sunburst(m, top, seal, rays, start=22.5 if rays == 8 else 0)


@S.model(tris=500)
def SandsWall(m):
    m.piece("Body")
    stack(m, [(8, 2.5, 0), (8, 2.5, 0.85), (8, 2.2, 1.15)], BLOCK, tex="stone", c2=BLOCK_D)
    stack(m, [(8, 2.05, 1.0), (8, 1.95, 2.3), (8, 1.6, 6.9)], BLOCK, ts=0.42, **block)
    stack(m, [(8, 1.6, 6.8), (8, 1.85, 6.95), (8, 1.85, 7.15), (8, 1.6, 7.3)], GOLD, **gold)
    stack(m, [(8, 1.6, 7.2), (8, 1.75, 7.6), (8, 2.2, 8.0), (8, 2.2, 8.3)], TURQ, **turq)
    stack(m, [(8, 2.05, 8.2), (8, 2.05, 8.42)], BLOCK, tex="bone", c2=BLOCK_D)
    for i, x in enumerate((-6, -2, 2, 6)):
        stack(m, [(1.6, 1.6, 0, 0.2), (1.6, 1.6, 0.6 if i != 2 else 0.35, 0.2), (1.3, 1.3, 0.85 if i != 2 else 0.5, 0.2)], STONE, loc=(x, 0, 8.3), **stone)
    # winged sun over the middle
    with moved(m, (0, 1.72, 4.6), (4.4, 0, 0)):
        for s in (-1, 1):
            for z, w, c, kw in ((0.62, 5.2, GOLD, gold), (0.0, 4.4, TURQ, turq), (-0.62, 3.4, LAPIS, lapis)):
                m.plate((0, 0.12, z), [(s * 0.5, -0.36), (s * (w - 0.7), -0.36), (s * w, 0.28), (s * 0.5, 0.28)], 0.34, c, bevel=0.0, **kw)
        m.cyl((0, 0.3, 0), 1.35, 0.5, GOLD, rot=(90, 0, 0), sides=10, bevel=0.14, smooth=False, **gold)
        m.cyl((0, 0.55, 0), 0.8, 0.24, CLAY, rot=(90, 0, 0), sides=8, bevel=0.1, smooth=False, tex="skin", c2=CLAY_D)
    mound(m, -5.2, 2.2, 2.6, 1.0, 1.3, seed=1)


@S.model(tris=250)
def SandsColumn(m):
    m.piece("Body")
    m.lathe((0, 0, 0), [(4.0, 0.5), (3.85, 4.0), (4.0, 7.5)], "#FFE0AA", sides=12, smooth=False, tex="brick", c2="#E59A58", ts=0.55)
    for z0, z1, z2, z3 in ((0, 0.65, 0.55, 1.2), (8, 7.35, 7.45, 6.8)):
        band(m, [(4.5, z0), (4.5, z1)], TURQ, **turq)
        band(m, [(4.42, z2), (3.85, z3)], GOLD, **gold)
    for k in range(4):
        with moved(m, (0, 0, 4), (0, 0, 90 * k + 15)):
            c, kw = (LAPIS, lapis) if k % 2 == 0 else (CLAY, dict(tex="skin", c2=CLAY_D))
            m.plate((0, 3.65, 0), [(0, -2.1), (0.9, -1.5), (0.9, 1.5), (0, 2.1), (-0.9, 1.5), (-0.9, -1.5)], 0.5, c, **kw)
            if k % 2 == 0:
                m.plate((0, 3.86, 0.6), [(0, -0.55), (0.5, 0), (0, 0.55), (-0.5, 0)], 0.3, GOLD, **gold)
            m.plate((0, 3.86, -0.75), [(-0.5, -0.5), (0.5, -0.5), (0, 0.5 + k % 2)], 0.3, GOLD, **gold)


@S.model(tris=500)
def SandsCap(m):
    m.piece("Body")
    stack(m, [(4.5, 4.5, 0, 1.3), (4.6, 4.6, 0.3, 1.3), (5.7, 5.7, 1.45, 0.6)], BLOCK, tex="stone", c2=BLOCK_D)
    stack(m, [(5.6, 5.6, 1.35, 0.5), (6.05, 6.05, 1.6, 0.5), (6.05, 6.05, 1.95, 0.5), (5.8, 5.8, 2.1, 0.5)], TURQ, **turq)
    stack(m, [(5.9, 5.9, 2.0, 0.5), (5.9, 5.9, 2.84, 0.5)], BLOCK, tex="bone", c2=BLOCK_D)
    deck(m, 3.0, 5.9, 0.5, 2.84, 1.35, 0.55, 2.1)
    for k in range(4):  # painted flutes under the lip
        with moved(m, (0, 0, 0), (0, 0, 90 * k)):
            for i in (-1, 0, 1):
                m.plate((i * 2.3, 5.12, 0.92), [(-0.42, -0.66), (0.42, -0.66), (0.62, 0.62), (-0.62, 0.62)], 0.3, GOLD if i == 0 else LAPIS, rot=(-43.7, 0, 0), **(gold if i == 0 else lapis))


@S.model(tris=800)
def SandsTower(m):
    m.piece("Body")
    stack(m, [(4.6, 4.6, 0, 1.3), (4.8, 4.8, 0.5, 1.3), (5.7, 5.7, 1.5, 0.9)], BLOCK, tex="stone", c2=BLOCK_D)
    stack(m, [(5.6, 5.6, 1.4, 0.8), (6.05, 6.05, 1.72, 0.8), (5.7, 5.7, 2.05, 0.8)], GOLD, **gold)
    # the ring at 2.4 keeps the kit from culling this wall as buried (its corners sit in the bands above and below)
    stack(m, [(5.8, 5.8, 1.95, 0.8), (5.72, 5.72, 2.4, 0.8), (5.45, 5.45, 4.4, 0.8)], BLOCK, ts=0.5, **block)
    stack(m, [(5.4, 5.4, 4.3, 0.8), (5.65, 5.65, 4.55, 0.8), (6.85, 6.85, 5.45, 0.9)], TURQ, **turq)
    stack(m, [(6.9, 6.9, 5.4, 0.9), (6.9, 6.9, 5.84, 0.9)], BLOCK, tex="bone", c2=BLOCK_D)
    deck(m, 6.0, 6.9, 0.9, 5.84, 1.9, 0.6, 2.7, rays=12)
    for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):  # braziers with a turquoise flame
        with moved(m, (x * 5.85, y * 5.85, 5.9)):
            m.lathe((0, 0, 0), [(0.75, 0), (0.5, 0.5), (1.15, 1.3), (0.95, 1.55)], LAPIS, sides=6, smooth=False, **lapis)
            for px, py, r, h in ((0, 0, 0.8, 1.85), (0.45, 0.25, 0.42, 1.15)):
                m.lathe((px, py, 1.2), [(r * 0.7, 0), (r, h * 0.28), (0, h)], "#7DFFF0" if px == 0 else "#35E3D6", sides=5, tex="glow", smooth=False)
    for k in range(4):  # winged suns
        with moved(m, (0, 0, 0), (0, 0, 90 * k)):
            for s in (-1, 1):
                m.plate((0, 5.6, 3.3), [(s * 0.5, -0.6), (s * 2.5, -0.4), (s * 4.1, 0.6), (s * 0.5, 0.6)], 0.5, LAPIS, rot=(8, 0, 0), **lapis)
            m.cyl((0, 5.7, 3.3), 1.0, 0.6, GOLD, rot=(98, 0, 0), sides=8, bevel=0, smooth=False, **gold)


# ---------------------------------------------------------------------- parkour pieces
@S.model(tris=500)
def SandsBouncer(m):
    m.piece("Body")
    m.lathe((0, 0, 0), [(3.75, 0), (3.75, 0.55), (3.45, 0.85), (2.4, 0.85)], STONE, sides=12, smooth=False, tex="stone", c2=STONE_D)
    # gold scarab under the pad: toothed head pushing a sun, six legs over the rim
    head = [(-1.35, 2.6), (1.35, 2.6), (1.7, 3.3), (1.35, 3.95), (0.95, 3.7), (0.55, 4.15), (0, 3.85), (-0.55, 4.15), (-0.95, 3.7), (-1.35, 3.95), (-1.7, 3.3)]
    poly(m, head, 1.35, 1.3, GOLD, ch=0.2, **gold)
    for s in (-1, 1):
        m.cyl((s * 0.72, 3.15, 1.36), 0.3, 0.3, TURQ, sides=6, bevel=0, tex="glow")
        for a, l in ((48, 1.0), (92, 0.9), (138, 1.2)):
            with moved(m, (0, 0, 0), (0, 0, -s * a)):
                m.plate((0, 3.55, 0.45), [(-0.45, -0.45), (0.45, -0.45), (0.3, 0.6), (-0.3, 0.6)], l, STONE, **stone)
    m.piece("Extra", joint=(0, 0, 0.8))
    m.lathe((0, 0, 0), [(2.6, 0.8), (3.1, 1.15), (2.6, 1.5), (3.1, 1.85), (2.5, 2.3)], "#FFEFCB", sides=12, smooth=False, tex="cloth", c2="#F0A868")
    m.lathe((0, 0, 0), [(2.75, 2.1), (2.6, 2.5), (2.3, 2.56), (0, 2.56)], TURQ, sides=12, smooth=False, **turq)
    for s in (-1, 1):  # wing cases
        poly(m, [(s * 0.13, -2.1), (s * 1.3, -1.65), (s * 2.05, -0.5), (s * 2.05, 0.5), (s * 1.7, 1.15), (s * 0.13, 1.15)], 2.74, 0.3, LAPIS, ch=0.12, **lapis)
        poly(m, [(s * 0.13, 1.32), (s * 1.55, 1.32), (s * 1.0, 1.9), (s * 0.13, 2.1)], 2.74, 0.3, GOLD, ch=0.1, **gold)
    poly(m, ngon(1.25, 10), 2.86, 0.3, GOLD, ch=0.12, **gold)
    poly(m, ngon(0.8, 10), 2.94, 0.3, "#FFF3C4", ch=0.1, tex="glow")


@S.model(tris=400)
def SandsMover(m):
    m.piece("Body")
    out = [(-6, -2.9), (-5.4, -3.4), (2.2, -4.0), (4.3, -3.6), (6, -2.1), (6, 2.1), (4.3, 3.6), (2.2, 4.0), (-5.4, 3.4), (-6, 2.9)]
    poly(m, inset(out, 0.4), 1.4, 0.9, BLOCK, ch=0.1, tex="stone", c2=BLOCK_D)
    poly(m, out, 1.86, 0.6, GOLD, ch=0.15, **gold)
    # striped headdress and a calm sleeping face, all level with the lid
    head = [(1.75, -3.55), (2.2, -3.55), (4.15, -3.2), (5.5, -1.95), (5.5, 1.95), (4.15, 3.2), (2.2, 3.55), (1.75, 3.55)]
    poly(m, head, 1.96, 0.4, LAPIS, ch=0.1, **lapis)
    for x0, x1, y0, y1 in ((2.0, 2.45, 3.3, 3.25), (2.95, 3.4, 3.15, 3.05), (3.9, 4.35, 2.95, 2.55)):
        for s in (-1, 1):
            poly(m, [(x0, s * 1.6), (x1, s * 1.6), (x1, s * y1), (x0, s * y0)], 2.0, 0.2, GOLD, ch=0.05, **gold)
    poly(m, [(1.95, -0.8), (2.4, -1.45), (4.4, -1.5), (5.0, -1.0), (5.0, 1.0), (4.4, 1.5), (2.4, 1.45), (1.95, 0.8)], 2.02, 0.3, "#FFD873", ch=0.12, **gold)
    for s in (-1, 1):
        poly(m, [(3.86, s * 0.2), (3.98, s * 0.55), (3.92, s * 0.95), (3.7, s * 1.42), (3.74, s * 0.95), (3.7, s * 0.55)], 2.05, 0.2, LAPIS_D, ch=0.03, tex="plain")
        poly(m, [(4.25, s * 0.25), (4.42, s * 0.7), (4.2, s * 1.2), (4.27, s * 0.7)], 2.05, 0.2, LAPIS_D, ch=0.03, tex="plain")
    poly(m, [(2.72, -0.5), (2.78, 0), (2.72, 0.5), (2.5, 0)], 2.05, 0.2, CLAY_D, ch=0.03)
    # chevrons over the wrapped body: the way it slides
    poly(m, [(-5.55, -2.85), (1.55, -3.5), (1.55, 3.5), (-5.55, 2.85)], 1.96, 0.4, STONE, ch=0.1, **stone)
    for i, x in enumerate((0.35, -1.65, -3.65)):
        poly(m, [(x + 0.95, 0), (x + 0.05, 2.85 - i * 0.12), (x - 1.0, 2.85 - i * 0.12), (x - 0.1, 0), (x - 1.0, -2.85 + i * 0.12), (x + 0.05, -2.85 + i * 0.12)], 2.0, 0.3, (TURQ, LAPIS, TURQ)[i], ch=0.08, **(turq, lapis, turq)[i])
    for x, y in ((-3.7, 3.45), (2.9, 3.75)):
        for s in (-1, 1):
            m.cyl((x, s * y, 0.8), 0.8, 0.7, CLAY, rot=(90, 0, 0), sides=10, bevel=0.0, smooth=False, tex="stone", c2=CLAY_D)


@S.model(tris=350)
def SandsCrumble(m):
    m.piece("Body")
    P = dict(a=(-4, -4), b=(4, -4), c=(4, 4), d=(-4, 4), p1=(-1.1, -4), p2=(1.9, -4), r1=(4, -0.9), r2=(4, 2.1), t1=(1.1, 4), t2=(-2.1, 4), l1=(-4, 1.5), l2=(-4, -1.6),
             i1=(-1.6, -1.3), i2=(1.3, -1.7), i3=(1.9, 1.1), i4=(-0.7, 1.7), i5=(0.2, -0.2), b1=(2.7, -4), b2=(4, -2.4), d1=(-4, 2.7), d2=(-2.9, 4))
    # points, height of the top: two corners have already dropped
    cells = [("a p1 i1 l2", 2), ("p1 p2 i2 i1", 2), ("p2 b1 b2 r1 i2", 2), ("r1 r2 i3 i5 i2", 2), ("r2 c t1 i3", 2), ("t1 t2 i4 i3", 2), ("t2 d2 d1 l1 i4", 2), ("l1 l2 i1 i4", 2), ("i1 i2 i5 i4", 2), ("i5 i3 i4", 2), ("b1 b b2", 1.62), ("d2 d d1", 1.72)]
    for i, (cell, top) in enumerate(cells):
        pts = [P[k] for k in cell.split()]
        if i in (8, 9):
            poly(m, pts, top, 0.8, TURQ, ch=0.16, gap=0.13, taper=0.2, tex="stone", c2=TURQ_D, ts=1.1)
        else:
            poly(m, pts, top, (0.95, 0.75, 1.15)[i % 3] if i < 10 else 0.55, (STONE, "#E8B877", "#F0C07E")[i % 3], ch=0.16 if i < 10 else 0.1, gap=0.13 if i < 10 else 0.05, taper=0.28 if i < 10 else 0.12, tex="stone", c2="#C2553A", ts=1.1)
    poly(m, rect(-3.5, -3.5, 3.5, 3.5), 1.45, 0.7, "#8E2F2A", ch=0.3, taper=0.4, tex="lava", c2="#FF8A3A")
    stack(m, [(2.0, 2.0, 0, 0.8), (3.0, 3.0, 0.9, 0.9)], BLOCK, tex="stone", c2=BLOCK_D)


@S.model(tris=800)
def SandsCannon(m):
    sc = dict(tex="scales", c2="#E8A864", ts=0.85)
    m.piece("Body")
    stack(m, [(3.4, 3.4, 0, 1.1), (3.4, 3.4, 0.5, 1.1), (3.1, 3.1, 0.75, 1.0)], BLOCK, tex="stone", c2=BLOCK_D)
    m.torus((0, -0.1, 1.3), 2.3, 0.85, STONE, sides=12, ring=5, **sc)
    m.torus((0, -0.2, 2.15), 1.85, 0.75, "#E9BF78", sides=10, ring=5, **sc)
    m.tube([(2.2, 1.0, 1.0), (2.6, 2.5, 0.95), (1.2, 3.3, 0.95), (0.3, 2.9, 1.5)], [0.75, 0.6, 0.42, 0.0], STONE, sides=5, **sc)
    m.piece("Head", joint=(0, 0, 3.5))
    with moved(m, (0, 0, 3.5), (-50, 0, 0)):
        m.lathe((0, 0, 0), [(0, -2.7), (1.45, -2.5), (2.1, -1.7), (2.15, 3.1), (1.92, 3.1), (1.88, 2.6), (1.8, 1.1), (0, 1.0)], STONE, sides=12, **sc)
        band(m, [(1.86, 2.95), (2.3, 2.9), (2.65, 3.15), (2.6, 3.75), (1.98, 3.85)], GOLD, loop=True, **gold)
        poly(m, ngon(1.9, 12), 1.25, 0.5, DEEP, ch=0.02, tex="glow")
        band(m, [(2.05, -1.3), (2.4, -0.8), (2.05, -0.3)], TURQ, **turq)
        # hood: a flat collar around the bore
        outer = [(0, -4.05), (1.8, -3.9), (3.2, -2.6), (3.7, -0.7), (3.25, 1.2), (2.1, 2.5), (0, 2.75), (-2.1, 2.5), (-3.25, 1.2), (-3.7, -0.7), (-3.2, -2.6), (-1.8, -3.9)]
        inner = ngon(1.98, 12, -90)
        holed(m, [(outer, 1.5), (outer, 2.0), (inset(outer, 0.2), 2.2), (inner, 2.2), (inner, 1.5)], STONE, **sc)
        for s in (-1, 1):
            for i, (y0, y1, x1, x2) in enumerate(((-2.3, -1.45, 2.95, 3.25), (-1.2, -0.35, 3.35, 3.45), (-0.1, 0.75, 3.4, 3.15))):
                poly(m, [(s * 1.9, y0), (s * x1, y0), (s * x2, y1), (s * 1.9, y1)], 2.34, 0.4, (LAPIS, TURQ, LAPIS)[i], ch=0.1, chz=0.17, **(lapis, turq, lapis)[i])
        # carved face over the muzzle: flat front looking where the barrel looks
        m.box((0, -2.95, 3.0), (3.5, 1.9, 2.3), STONE, bevel=0.42, taper=(0.86, 0.88), **sc)
        poly(m, [(0, -3.65), (0.42, -3.3), (0, -2.55), (-0.42, -3.3)], 4.28, 0.4, TURQ, ch=0.1, chz=0.18, **turq)
        for s in (-1, 1):
            poly(m, [(s * 0.38, -2.75), (s * 0.95, -3.35), (s * 1.42, -3.45), (s * 1.3, -2.9), (s * 0.85, -2.6)], 4.26, 0.4, GOLD, ch=0.08, chz=0.16, **gold)
            poly(m, [(s * 0.55, -2.82), (s * 0.98, -3.2), (s * 1.26, -3.25), (s * 1.16, -2.95), (s * 0.85, -2.75)], 4.34, 0.3, LAPIS_D, ch=0.05, chz=0.12, tex="glow")
            m.cone((s * 1.05, -1.75, 3.95), 0.36, 1.5, "#FFF3D6", rot=(-95, 0, 0), sides=5, tex="bone")


# ---------------------------------------------------------------------- decorations
@S.model(tris=500)
def SandsPropPalm(m):
    m.piece("Body")
    mound(m, 0, 0, 2.3, 2.1, 0.7, ts=0.6)
    for i in range(5):
        t = i / 5
        m.lathe((1.7 * t * t, 0.1 * t, 0.2 + 8.6 * t), [(0.85 - 0.34 * t, 0), (1.1 - 0.4 * t, 1.85)], "#CF8F50" if i % 2 else "#B5703C", rot=(0, 3 + 20 * t, 0), sides=7, smooth=False, tex="wood", c2="#7A3B34", ts=2)
    top = Vector((1.8, 0.1, 9.2))
    for i in range(8):
        a = rad(i * 45 + 10)
        L = 5.0 if i % 2 else 4.2
        tip = top + Vector((math.cos(a) * L, math.sin(a) * L, -1.9 if i % 2 else -0.3))
        frond(m, top + Vector((math.cos(a) * 0.2, math.sin(a) * 0.2, 0)), tip, 2.2, PALM if i % 2 else "#8FE04A", lift=1.6 if i % 2 else 2.0, shape=(0.3, 0.95, 0.6, 1.0, 0.55, 0.75, 0.0), c2=PALM_D)
    for x, y in ((0.6, 0.35), (-0.45, 0.55), (0.0, -0.65)):
        orb(m, top + Vector((x, y, -0.4)), 0.5, CLAY, u=6, v=4, tex="wood", c2=CLAY_D)


@S.model(tris=500)
def SandsPropObelisk(m):
    m.piece("Body")
    mound(m, 0.3, 0.35, 3.8, 3.4, 0.8, ts=0.6, seed=2)
    y = lambda z: 1.06 - (z - 2.12) * 0.0727  # face of the shaft at height z
    with moved(m, (-0.1, 0, 0), (0, 0, 14)):  # level plinth, only the shaft leans
        stack(m, [(1.75, 1.75, 0, 0.2), (1.75, 1.75, 1.25, 0.2), (1.5, 1.5, 1.5, 0.2)], BLOCK, tex="stone", c2=BLOCK_D)
    with moved(m, (-0.1, 0, 0.3), (3, 5, 14)):
        stack(m, [(1.22, 1.22, 1.0), (1.22, 1.22, 1.75), (1.05, 1.05, 1.95)], TURQ, **turq)
        stack(m, [(1.15, 1.15, 1.1, 0.16), (1.06, 1.06, 2.12, 0.16), (0.72, 0.72, 6.8, 0.12)], "#FFD79A", tex="bone", c2="#E08A4A")
        stack(m, [(0.7, 0.7, 6.6), (0.9, 0.9, 6.85), (0.9, 0.9, 7.1), (0.04, 0.04, 8.6)], GOLD, **gold)
        for k in range(4):
            c, kw = ("#4FF0E0", dict(tex="glow")) if k % 2 == 0 else (LAPIS, lapis)
            with moved(m, (0, 0, 0), (0, 0, 90 * k)):
                m.cyl((0, y(5.95), 5.95), 0.38, 0.16, c, rot=(94.2, 0, 0), sides=8, bevel=0, **kw)
                for pts, z in (([(-0.5, 0.3), (0, -0.05), (0.5, 0.3), (0.5, -0.02), (0, -0.38), (-0.5, -0.02)], 4.95), ([(-0.6, -0.42), (0.6, -0.42), (0, 0.55)], 3.75), ([(-0.65, -0.14), (0.65, -0.14), (0.65, 0.14), (-0.65, 0.14)], 2.85)):
                    m.plate((0, y(z), z), pts, 0.16, c, rot=(4.2, 0, 0), **kw)
    m.box((2.2, 1.5, 0.58), (1.3, 1.0, 0.9), STONE, rot=(-6, 14, 35), bevel=0.12, tex="stone", c2=STONE_D)


@S.model(tris=500)
def SandsPropCat(m):
    m.piece("Body")
    st = dict(tex="bone", c2="#E39A58")
    stack(m, [(1.75, 2.05, 0, 0.25), (1.75, 2.05, 0.7, 0.25), (1.5, 1.8, 0.95, 0.25)], BLOCK, tex="stone", c2=BLOCK_D)
    c = STONE
    m.ball((0, -0.45, 2.25), (1.05, 1.2, 1.5), c, soft="b", **st)
    m.ball((0, 0.1, 3.0), (0.8, 0.75, 1.35), c, soft="b", **st)
    m.tube([(0, 0.15, 3.7), (0, 0.35, 4.5)], [0.62, 0.5], c, soft="b", **st)
    m.ball((0, 0.5, 5.0), (0.9, 0.82, 0.74), c, soft="b", **st)
    m.ball((0, 1.2, 4.8), (0.48, 0.42, 0.34), c, soft="b", **st)
    m.tube([(0, -1.5, 1.2), (1.1, -1.35, 1.2), (1.5, -0.2, 1.2), (1.15, 0.85, 1.2)], [0.26, 0.28, 0.27, 0.2], c, soft="b", **st)
    for s in (-1, 1):
        m.ball((s * 0.8, -0.3, 1.7), (0.52, 0.95, 0.9), c, soft="b", **st)
        m.tube([(s * 0.45, 0.5, 2.8), (s * 0.48, 0.9, 1.15)], [0.42, 0.34], c, soft="b", **st)
        m.ball((s * 0.5, 1.2, 1.17), (0.42, 0.54, 0.28), c, soft="b", **st)
        with moved(m, (s * 0.52, 0.35, 5.45), (12, s * 10, -s * 20)):
            m.plate((0, 0, 0), [(-0.42, -0.1), (0.42, -0.1), (s * 0.12, 1.2)], 0.36, c, **st)
            m.plate((0, 0.14, 0.06), [(-0.25, 0), (0.25, 0), (s * 0.07, 0.8)], 0.16, GOLD, **gold)
        p, n = on((0, 0.5, 5.0), (0.9, 0.82, 0.74), (s * 0.36, 0.88, 0.2), -0.1)
        m.plate(p, [(s * -0.24, -0.12), (0, -0.16), (s * 0.27, 0.1), (0, 0.17)], 0.3, "#3FE8D8", rot=facing(n + Vector((0, 0.5, 0.15))), tex="glow")
    m.plate((0, 1.36, 4.92), [(-0.17, 0.1), (0, -0.14), (0.17, 0.1)], 0.3, CLAY, rot=(35, 0, 0), tex="skin", c2=CLAY_D)
    with moved(m, (0, 0.2, 3.75), (-14, 0, 0)):
        band(m, [(0.62, 0.35), (1.12, -0.05), (1.2, -0.4)], GOLD, **gold)
        band(m, [(1.18, -0.3), (1.32, -0.6), (1.1, -0.72)], LAPIS, **lapis)
    m.crystal((0, 1.35, 3.0), 0.24, 0.5, TURQ, c2=TURQ_D, sides=5)


def urn(m, x, y, k, cols, tilt=(0, 0, 0), sides=10, z=0.0):
    """Painted jar from stacked colour bands [(colours, last profile point)], gold lip, dark mouth."""
    prof = [(0.5, 0), (1.02, 0.8), (1.18, 1.5), (1.0, 2.1), (0.6, 2.52)]
    with moved(m, (x, y, z), tilt, k):
        i = 0
        for (c, d, t), j in cols:
            r, z = prof[i]
            band(m, ([(r, z)] if i == 0 else [(r - 0.05, z - 0.04)]) + prof[i + 1 : j + 1], c, sides=sides, smooth=True, tex=t, c2=d)
            i = j
        band(m, [(0.52, 2.4), (0.8, 2.6), (0.74, 2.85)], GOLD, sides=8, **gold)
        band(m, [(0.5, 2.7), (0.5, 2.88)], DEEP, sides=8, tex="glow")


@S.model(tris=500)
def SandsPropUrns(m):
    m.piece("Body")
    cl, tu, la, cr = (CLAY, CLAY_D, "skin"), (TURQ, TURQ_D, "skin"), (LAPIS, LAPIS_D, "skin"), ("#FFEFC9", "#E8A56A", "bone")
    mound(m, 0, 0.1, 3.1, 2.4, 0.55, sides=8, ts=0.6, seed=3)
    urn(m, -0.7, -0.55, 1.35, ((cl, 1), (cr, 2), (tu, 3), (cl, 4)))
    urn(m, 1.5, -0.1, 0.98, ((la, 2), (cr, 3), (la, 4)), tilt=(0, 6, 0), sides=8)
    urn(m, 0.25, 1.5, 0.65, ((cr, 2), (cl, 3), (cr, 4)), sides=6)
    urn(m, -2.3, 0.9, 0.7, ((tu, 1), (cr, 2), (tu, 4)), tilt=(-97, 0, 60), sides=7, z=0.93)


@S.model(tris=500)
def SandsPropOasis(m):
    m.piece("Body")
    poly(m, ngon(3.5, 12), 0.42, 0.42, SAND, ch=0.7, chz=0.36, tex="shell", c2=SAND_D)
    poly(m, ngon(2.7, 12), 0.5, 0.3, "#2FD9D0", ch=0.15, tex="goo", c2="#1480C8", ts=0.8)
    for i in range(6):
        a, k = i * 60 + 8 * (i % 3), (1.0, 0.72, 0.9, 0.66)[i % 4]
        m.lathe((3.0 * math.cos(rad(a)), 3.0 * math.sin(rad(a)), 0), [(k, 0), (k * 0.92, k * 0.7), (k * 0.5, k * 1.05)], (STONE, BLOCK)[i % 2], sides=5, rot=(0, 0, i * 25), smooth=False, tex="stone", c2=STONE_D)
    for x, y, r, a in ((0.9, 0.7, 0.85, 20), (-0.8, 1.2, 0.6, 140), (0.2, -1.1, 0.7, 260)):
        poly(m, [(x, y)] + [(x + r * math.cos(rad(a + 25 + 310 * k / 6)), y + r * math.sin(rad(a + 25 + 310 * k / 6))) for k in range(7)], 0.62, 0.2, PALM, ch=0, tex="leaf", c2=PALM_D)
    # two open, nearly flat rings: steeper petals turn a dark underside to the front
    for n, r0, r, z, rise, w, thick, droop, c in ((6, 0.12, 0.92, 0.68, 0.14, 0.62, 0.13, 0.1, "#FF8FC4"), (5, 0.08, 0.62, 0.8, 0.13, 0.46, 0.12, 0.1, "#FFD3E8")):
        for i in range(n):
            a = rad(360 * i / n + 20)
            u, v = math.cos(a), math.sin(a)
            frond(m, (0.9 + u * r0, 0.7 + v * r0, z), (0.9 + u * r, 0.7 + v * r, z + rise), w, c, lift=0.0, shape=(0.5, 1.0, 0.0), thick=thick, droop=droop, tex="skin", c2="#D93A8E")
    m.lathe((0.9, 0.7, 0.8), [(0.2, 0), (0.24, 0.24), (0, 0.42)], GOLD, sides=5, **gold)
    for x, y, h, lx in ((-2.0, -1.0, 4.2, -0.5), (-1.5, -1.5, 3.4, 0.2), (-2.3, -0.3, 3.2, -0.8)):
        m.tube([(x, y, 0.3), (x + lx, y - 0.2, h)], [0.13, 0.1], PALM, sides=4, curve=False, tex="leaf", c2=PALM_D)
        m.lathe((x + lx, y - 0.2, h - 0.2), [(0.2, 0), (0.27, 0.8), (0, 1.0)], "#B5622E", sides=4, smooth=False, tex="fur", c2="#6E2C3A")
    for x, y, tx, ty, h in ((-1.8, -1.1, -1.0, -2.0, 2.4), (-2.1, -0.7, -3.1, -0.2, 2.0)):
        frond(m, (x, y, 0.3), (tx, ty, h), 0.75, "#86DB45", lift=0.3, shape=(0.7, 1.0, 0.7, 0.0), c2=PALM_D)


S.run()
