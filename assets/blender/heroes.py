"""Hero outfits, worn over the player's own avatar. Head = hat, Body = chest and back item, arms, legs.

Extra preview flags, all writing to HEROES_TMP (an environment variable naming a scratch folder), so the real
files in out/heroes are never touched:
    --turn 180    turned around Z, to see the back item
    --swing 30    arms and legs swung about their joints like a walking avatar
    --skin        (with --draft) paints the mannequin bright green, so skin poking through shows up at once
"""

import math
import os
import sys

import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import INK, shade

S = kit.Set("heroes")
TOOTH = "#FFF7E0"


# ------------------------------------------------------------------ helpers
def rad(a):
    return math.radians(a)


def both(fn):
    fn(-1, "L")
    fn(1, "R")


def aim(d):
    """Rotation that points a shape's Z axis along d."""
    return tuple(math.degrees(x) for x in Vector(d).normalized().to_track_quat("Z", "Y").to_euler())


def raw(m, bm, color, **kw):
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def sweep(m, rows, color, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Skin over equal loops of points, both ends closed."""
    bm = bmesh.new()
    rings = [[bm.verts.new(p) for p in r] for r in rows]
    for a, b in zip(rings, rings[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def loft(m, secs, color, cx=0.0, cy=0.0, cut=0.14, flat=0, notch=False, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Stack of rectangles with chamfered corners: (half x, half y, z[, shift x, shift y[, chamfer]]). Fits blocky limbs.
    flat = -1 / +1 keeps the corners on that x side square (inner side of a limb: no groove for skin to show in),
    notch cuts the front one again so two feet read as two."""
    rows = []
    for hx, hy, z, *o in secs:
        ox, oy, c = o + [0, 0, cut][len(o):]
        c = min(c, hx * 0.45, hy * 0.45)
        pts = [(hx, -hy + c), (hx, hy - c), (hx - c, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c), (-hx + c, -hy), (hx - c, -hy)]
        if flat and notch:
            pts = pts[:5] + [(-hx, -hy), (hx - c, -hy)] if flat < 0 else [(hx, -hy)] + pts[1:7]
        elif flat > 0:
            pts = [(hx, -hy), (hx, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c), (-hx + c, -hy)]
        elif flat < 0:
            pts = [(hx, -hy + c), (hx, hy - c), (hx - c, hy), (-hx, hy), (-hx, -hy), (hx - c, -hy)]
        if not c:
            pts = [(hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy)]
        rows.append([(cx + ox + x, cy + oy + y, z) for x, y in pts])
    return sweep(m, rows, color, loc, rot, **kw)


def arc(m, prof, r_in, a0, a1, color, sides=10, stretch=None, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Partly spun profile [(radius, z)] with a solid inside down to r_in. Angle 90 = front (+Y)."""
    rows = []
    for i in range(sides + 1):
        a = rad(a0 + (a1 - a0) * i / sides)
        k = stretch(a) if stretch else 1.0
        c, s = math.cos(a), math.sin(a)
        ring = [(r_in, prof[0][1])] + [(r * k, z) for r, z in prof] + [(r_in, prof[-1][1])]
        rows.append([(r * c, r * s, z) for r, z in ring])
    return sweep(m, rows, color, loc, rot, **kw)


def ribbon(m, pts, widths, thick, color, side=(1, 0, 0), curve=True, **kw):
    """Flat strap through points. side = width direction, one for all or one per point."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    widths = [widths] * n if not hasattr(widths, "__len__") else list(widths)
    sides = [Vector(side)] * n if not hasattr(side[0], "__len__") else [Vector(s) for s in side]
    if curve and n > 2:
        a, b, c = [], [], []
        for i in range(n - 1):
            p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, n - 1)]
            for t in (0, 0.5):
                a.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
                b.append(widths[i] + (widths[i + 1] - widths[i]) * t)
                c.append(sides[i].lerp(sides[i + 1], t))
        pts, widths, sides = a + [pts[-1]], b + [widths[-1]], c + [sides[-1]]
    rows = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        x = sides[i]
        x = (x - d * x.dot(d)).normalized()
        y = d.cross(x)
        w, t = widths[i] / 2, thick / 2
        rows.append([p + x * w + y * t, p - x * w + y * t, p - x * w - y * t, p + x * w - y * t])
    return sweep(m, rows, color, **kw)


def sheet(m, grid, thick, color, **kw):
    """Solid cloth through a grid of points (rows of equal length)."""
    g = [[Vector(p) for p in r] for r in grid]
    R, C = len(g), len(g[0])
    bm = bmesh.new()
    top, bot = [], []
    for i in range(R):
        ta, ba = [], []
        for j in range(C):
            u = g[min(i + 1, R - 1)][j] - g[max(i - 1, 0)][j]
            v = g[i][min(j + 1, C - 1)] - g[i][max(j - 1, 0)]
            n = u.cross(v).normalized() * thick / 2
            ta.append(bm.verts.new(g[i][j] + n))
            ba.append(bm.verts.new(g[i][j] - n))
        top.append(ta)
        bot.append(ba)
    for i in range(R - 1):
        for j in range(C - 1):
            bm.faces.new((top[i][j], top[i][j + 1], top[i + 1][j + 1], top[i + 1][j]))
            bm.faces.new((bot[i][j], bot[i + 1][j], bot[i + 1][j + 1], bot[i][j + 1]))
    rim = [(0, j) for j in range(C)] + [(i, C - 1) for i in range(1, R)] + [(R - 1, j) for j in range(C - 2, -1, -1)] + [(i, 0) for i in range(R - 2, 0, -1)]
    for (a, b), (c, d) in zip(rim, rim[1:] + rim[:1]):
        bm.faces.new((top[a][b], bot[a][b], bot[c][d], top[c][d]))
    kw.setdefault("smooth", False)
    return raw(m, bm, color, **kw)


def pillow(m, loc, outline, thick, rise, color, face=-1, inner=0.0, rot=(0, 0, 0), **kw):
    """Cut-out like kit's plate, but domed towards face * Y (-1 = back, +1 = front). inner 0 = ridges run to the middle."""
    n = len(outline)
    cx, cz = sum(p[0] for p in outline) / n, sum(p[1] for p in outline) / n
    bm = bmesh.new()
    a = [bm.verts.new((x, -face * thick / 2, z)) for x, z in outline]
    b = [bm.verts.new((x, face * thick / 2, z)) for x, z in outline]
    top = b
    if inner:
        top = [bm.verts.new((cx + (x - cx) * inner, face * (thick / 2 + rise * 0.8), cz + (z - cz) * inner)) for x, z in outline]
    mid = bm.verts.new((cx, face * (thick / 2 + rise), cz))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
        if inner:
            bm.faces.new((b[i], b[j], top[j], top[i]))
        bm.faces.new((top[i], top[j], mid))
    f = bm.faces.new(a)
    f.normal_update()  # without a normal the cut spans the notches of a star
    bmesh.ops.triangulate(bm, faces=[f])
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def star(r, inner=0.48, n=5, spin=0):
    """Outline of a star, one point up."""
    out = []
    for i in range(n * 2):
        a = math.pi / 2 + math.pi * i / n + rad(spin)
        k = r if i % 2 == 0 else r * inner
        out.append((k * math.cos(a), k * math.sin(a)))
    return out


def oval(w, h, n=10, spin=0):
    return [(w * math.cos(2 * math.pi * i / n + rad(spin)), h * math.sin(2 * math.pi * i / n + rad(spin))) for i in range(n)]


BOLT = [(0.1, 0.62), (-0.34, -0.08), (-0.04, -0.08), (-0.16, -0.66), (0.34, 0.12), (0.04, 0.12), (0.3, 0.62)]


def bolt(k, flip=1):
    return [(x * k * flip, z * k) for x, z in BOLT]


def orb(m, loc, r, color, u=10, v=7, squash=1.0, rot=(0, 0, 0), **kw):
    """Round ball, cheaper than kit's ball."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bmesh.ops.scale(bm, vec=(1, 1, squash), verts=bm.verts)
    return m._add(bm, loc, rot, color, **kw)


def spike(m, base, d, r, h, color, sides=5, **kw):
    d = Vector(d).normalized()
    kw.setdefault("tex", "bone")
    kw.setdefault("smooth", kw["tex"] == "bone")
    return m.cone(Vector(base) + d * h / 2, r, h, color, rot=aim(d), sides=sides, **kw)


def gem(m, base, d, r, h, color, sides=5, **kw):
    """Crystal shard standing on base, pointing along d."""
    return m.crystal(base, r, h, color, rot=aim(d), sides=sides, **kw)


def eyeball(m, loc, r, look=(0, 1, 0.75), iris="#3A2A6B", size=0.62, u=9, v=6, white="#FFFFFF"):
    """The kit's painted eye on a cheaper ball."""
    d = Vector(look).normalized()
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bm.transform(d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    return m._add(bm, loc, (0, 0, 0), white, tex="eye", c2=iris, eye={"c": Vector(loc), "d": d, "size": size, "slit": False, "pupil": kit._lin(INK)})


def brim(m, z, r, reach, half, drop, th, color, n=8, **kw):
    """Cap visor: a crescent in front of a round hat of radius r."""
    rows = []
    for i in range(n + 1):
        t = -1 + 2 * i / n
        a = rad(90 - t * half)
        d = Vector((math.cos(a), math.sin(a), 0))
        e = reach * max(1 - t * t, 0.02) ** 0.6
        p, q = d * (r - 0.14) + Vector((0, 0, z)), d * r + Vector((0, e, z - drop * e / reach))
        rows.append([p + Vector((0, 0, th)), q + Vector((0, 0, th * 0.7)), q, p])
    return sweep(m, rows, color, **kw)


def tile(m, prof, sides, j, k, color):
    """One bright facet laid on a spun shape: side j, between profile points k and k + 1. A closed 6-triangle wedge."""
    q = []
    for a, (r, z) in ((j, prof[k]), (j + 1, prof[k]), (j + 1, prof[k + 1]), (j, prof[k + 1])):
        t = 2 * math.pi * a / sides
        q.append(Vector((r * math.cos(t), r * math.sin(t), z)))
    return wedge(m, q, color)


def wedge(m, q, color):
    """Bright four-cornered patch on a surface (corners counter-clockwise from outside)."""
    mid = sum(q, Vector()) / 4
    n = (q[1] - q[0]).cross(q[3] - q[0]).normalized()
    bm = bmesh.new()
    v = [bm.verts.new(mid + (p - mid) * 0.9 + n * 0.025) for p in q]
    low = bm.verts.new(mid - n * 0.2)
    bm.faces.new(v)
    for i in range(4):
        bm.faces.new((v[(i + 1) % 4], v[i], low))
    return raw(m, bm, color, tex="glow", smooth=False)


def blade(m, base, tip, width, thick, color, up=(0, 0, 1), belly=0.42, **kw):
    """Flat diamond-section shard: wings, feathers, leaves. up = roughly the direction its flat side faces."""
    b, t = Vector(base), Vector(tip)
    d = (t - b).normalized()
    side = d.cross(Vector(up)).normalized()
    n = side.cross(d).normalized()
    rows = []
    for f, w in ((0.0, 0.45), (belly, 1.0), (1.0, 0.03)):
        p = b.lerp(t, f)
        rows.append([p + side * width / 2 * w, p + n * thick / 2 * w, p - side * width / 2 * w, p - n * thick / 2 * w])
    return sweep(m, rows, color, **kw)


def plume(m, base, d, back, length, width, color, tip, **kw):
    """Broad feather curling backwards, its flat side to the front, with a lighter tip."""
    b, d = Vector(base), Vector(d).normalized()
    side = d.cross(Vector((0, 1, 0.3))).normalized()

    def ring(f, w):
        p = b + d * length * f + Vector((0, -1, -0.25)) * back * f * f
        n = side.cross(d + Vector((0, -1, -0.25)) * 2 * back * f / length).normalized()
        return [p + side * width / 2 * w, p + n * 0.13 * w, p - side * width / 2 * w, p - n * 0.13 * w]

    sweep(m, [ring(0, 0.45), ring(0.36, 0.95), ring(0.76, 0.86)], color, **kw)
    sweep(m, [ring(0.72, 0.95), ring(0.86, 0.66), ring(1.0, 0.05)], tip, **kw)


def disc(m, loc, d, r, h, color, sides=10, **kw):
    """Flat round button facing along d (no bevel)."""
    kw.setdefault("smooth", False)
    return m.cyl(loc, r, h, color, rot=aim(d), sides=sides, bevel=0, **kw)


def arch(m, y0, y1, hw, top, th, zb, color, **kw):
    """Frame around the face: an upside-down U, hw = half width of the opening, top = its upper edge."""
    o = [(-hw - th, zb), (-hw - th, top - 0.12), (-hw - th * 0.3, top + th), (hw + th * 0.3, top + th), (hw + th, top - 0.12), (hw + th, zb), (hw, zb), (hw, top - 0.2), (hw - 0.2, top), (-hw + 0.2, top), (-hw, top - 0.2), (-hw, zb)]
    return m.plate((0, (y0 + y1) / 2, 0), o, y1 - y0, color, **kw)


# ------------------------------------------------------------------ clothes that fit the grey avatar
def trunk(m, color, chest=0.0, **kw):
    loft(m, [(1.07, 0.57, 1.99), (1.1, 0.62 + chest, 3.4), (1.07, 0.57 + chest * 0.4, 3.98), (0.94, 0.48, 4.09)], color, **kw)


def belt(m, color, z=2.12, h=0.32, w=1.16, d=0.68, **kw):
    loft(m, [(w, d, z - h / 2), (w, d, z + h / 2)], color, **kw)


def collar(m, color, w=0.86, d=0.68, z0=3.98, z1=4.2, **kw):
    loft(m, [(w, d, z0), (w - 0.16, d - 0.14, z1)], color, **kw)


def sleeve(m, s, color, z0=2.5, puff=0.0, pad=False, **kw):
    loft(m, [(0.57, 0.58, z0), (0.57 + puff, 0.58 + puff, 4.03 if pad else 3.88), (0.47, 0.48, 4.09)][: 2 if pad else 3], color, cx=s * 1.54, flat=-s, **kw)


def glove(m, s, color, z1=2.6, w=0.66, **kw):
    loft(m, [(w - 0.06, w - 0.02, 1.84), (w, w + 0.06, 2.06), (w - 0.05, w, z1)], color, cx=s * (0.96 + w), flat=-s, cut=0.2, **kw)


def cuff(m, s, color, z=2.6, h=0.28, w=0.68, flare=0.08, **kw):
    loft(m, [(w, w + 0.03, z - h / 2), (w + flare, w + 0.03 + flare, z + h / 2)], color, cx=s * (0.96 + w), flat=-s, cut=0.18, **kw)


def pants(m, s, color, z0=1.0, **kw):
    loft(m, [(0.54, 0.57, z0), (0.53, 0.55, 2.06)], color, cx=s * 0.54, cut=0, **kw)


def boot(m, s, color, sole, top=1.1, rim=None, toe=0.74, sh=0.2, **kw):
    loft(m, [(0.61, toe + 0.05, 0.0, 0, 0.16), (0.61, toe + 0.05, sh, 0, 0.16)], sole, cx=s * 0.59, flat=-s, notch=True, cut=0.24, tex="skin", c2=shade(sole, 0.7))
    loft(m, [(0.57, toe, sh - 0.02, 0, 0.16, 0.24), (0.56, toe - 0.08, sh + 0.32, 0, 0.13, 0.2), (0.565, 0.6, sh + 0.58, 0, 0, 0.08), (0.565, 0.6, top, 0, 0, 0.05)], color, cx=s * 0.57, flat=-s, notch=True, cut=0.12, **kw)
    if rim:
        loft(m, [(0.62, 0.66, top - 0.12), (0.65, 0.69, top + 0.14)], rim, cx=s * 0.62, flat=-s, tex="cloth", c2=shade(rim, 0.7))


# ------------------------------------------------------------------ the ten heroes
@S.model(tris=1400)
def HeroRookie(m):
    O, O2, C, C2, N, N2, T, T2, G, G2 = "#FF7A1A", "#E0332A", "#FFF0CF", "#E8AE7A", "#33479E", "#231C6B", "#35DDE8", "#1C7FD6", "#FFD23C", "#F08A1C"
    m.mannequin()
    m.piece("Head", joint=(0, 0, 4))
    m.lathe((0, 0, 0), [(0.88, 4.84), (0.93, 5.24)], N, sides=12, tex="cloth", c2=N2)
    m.lathe((0, 0, 5.16), [(0.88, -0.02), (1.12, 0.38), (1.09, 0.54), (0.68, 0.67), (0, 0.71)], O, rot=(7, 0, 0), sides=14, tex="cloth", c2=O2)
    m.torus((0, -0.05, 5.55), 1.12, 0.09, C, rot=(7, 0, 0), sides=14, ring=3, tex="cloth", c2=C2)
    pillow(m, (0, -0.08, 5.8), star(0.66), 0.16, 0.1, C, face=1, rot=(97, 0, 0), tex="cloth", c2=C2)
    brim(m, 4.88, 0.88, 0.62, 64, 0.1, 0.12, T, n=7, tex="shell", c2=T2)
    pillow(m, (0, 1.24, 5.34), star(0.4), 0.16, 0.1, G, face=1, rot=(16, 0, 0), tex="metal", c2=G2)

    m.piece("Body", joint=(0, 0, 3))
    trunk(m, O, tex="cloth", c2=O2)
    collar(m, T, w=0.94, d=0.78, z0=3.95, z1=4.28, tex="cloth", c2=T2)
    m.plate((0, 0.78, 3.72), [(-0.52, 0.32), (0.52, 0.32), (0.0, -0.4)], 0.12, T, rot=(4, 0, 0), tex="cloth", c2=T2)
    belt(m, N, tex="cloth", c2=N2)
    m.box((0, 0.7, 2.12), (0.46, 0.14, 0.4), G, bevel=0, tex="metal", c2=G2)
    for s in (-1, 1):
        ribbon(m, [(s * 0.72, 0.66, 2.25), (s * 0.72, 0.7, 3.4), (s * 0.72, 0.6, 4.02), (s * 0.72, 0.3, 4.1), (s * 0.72, -0.7, 4.1)], 0.3, 0.12, N, curve=False, tex="cloth", c2=N2)
    disc(m, (0, 0.72, 2.95), (0, 1, 0), 0.4, 0.14, C, sides=9, tex="metal", c2=C2)
    orb(m, (0, 0.74, 2.95), 0.3, "#6FF0FF", u=8, v=5, tex="goo", c2="#2A6BE8")
    # bubble backpack
    loft(m, [(0.95, 0.24, 2.25), (0.95, 0.24, 3.9), (0.75, 0.2, 4.1)], N, cy=-0.76, tex="metal", c2=N2)
    at = (0, -1.95, 3.95)
    orb(m, at, 1.18, "#4FE6F0", u=10, v=6, tex="goo", c2="#2A8BF0", ts=1.4)
    m.lathe(at, [(0.55, -1.3), (1.2, -0.7), (1.25, -0.42)], O, sides=10, tex="metal", c2=O2, smooth=False)
    m.torus(at, 1.24, 0.13, O, rot=(0, 90, 0), sides=12, ring=3, tex="metal", c2=O2)
    m.lathe(at, [(0.62, 1.0), (0.56, 1.3), (0.3, 1.38)], O, sides=8, tex="metal", c2=O2, smooth=False)
    m.lathe(at, [(0.2, 1.3), (0.2, 1.6), (0.4, 1.86), (0.24, 1.88)], C, sides=7, tex="metal", c2=C2, smooth=False)
    orb(m, (0, -1.95, 6.12), 0.42, "#6FF0FF", u=8, v=6, tex="goo", c2="#FF7AD0")
    orb(m, (-0.34, -2.0, 6.66), 0.3, "#FF9BE0", u=6, v=5, tex="goo", c2="#6FA8FF")

    def limb(s, side):
        m.piece("Arm" + side, joint=(s * 1.5, 0, 3.7))
        sleeve(m, s, O, z0=2.6, puff=0.06, pad=True, tex="cloth", c2=O2)
        loft(m, [(0.66, 0.66, 3.98), (0.6, 0.6, 4.24)], N, cx=s * 1.62, flat=-s, tex="cloth", c2=N2)
        glove(m, s, N, tex="skin", c2=N2)
        cuff(m, s, C, z=2.68, h=0.3, tex="cloth", c2=C2)
        m.piece("Leg" + side, joint=(s * 0.5, 0, 2))
        pants(m, s, N, tex="cloth", c2=N2)
        boot(m, s, C, O, top=1.05, rim=O, tex="skin", c2=C2)

    both(limb)


@S.model(tris=1400)
def HeroSlammer(m):
    ST, ST2, G, G2, B, B2, R, R2 = "#C2D6F5", "#5568DC", "#FFC42E", "#E8701A", "#2F6BF0", "#4A1FB8", "#FF3B3B", "#B0126E"
    m.mannequin()
    m.piece("Head", joint=(0, 0, 4))
    arc(m, [(0.95, 3.98), (0.95, 5.0)], 0.45, 146, 394, ST, sides=7, tex="metal", c2=ST2)
    m.lathe((0, 0, 0), [(0.96, 4.88), (1.0, 5.1), (0.78, 5.56), (0, 5.84)], ST, sides=10, tex="metal", c2=ST2)
    m.lathe((0, 0, 0), [(0.9, 4.84), (1.1, 4.98), (0.9, 5.12)], G, sides=10, tex="metal", c2=G2, smooth=False)
    for s in (-1, 1):  # cheek guards
        m.plate((s * 0.76, 0.42, 4.45), [(-0.3 * s, 0.5), (0.26 * s, 0.5), (0.26 * s, -0.42), (0.02 * s, -0.55), (-0.12 * s, -0.1)], 0.2, ST, rot=(0, 0, -s * 52), tex="metal", c2=ST2)
        disc(m, (s * 1.06, 0.1, 5.16), (s, 0, 0), 0.26, 0.24, G, sides=6, tex="metal", c2=G2)
    # raised visor, a beak pointing up
    arc(m, [(1.02, 5.14), (1.3, 5.26), (1.24, 5.5), (0.9, 5.86)], 0.7, 18, 162, ST, sides=6, stretch=lambda a: 1 + 0.26 * max(0, math.sin(a)) ** 6, tex="metal", c2=ST2)
    for s in (-1, 1):
        ribbon(m, [(s * 0.1, 1.5, 5.52), (s * 0.5, 1.14, 5.6), (s * 0.86, 0.75, 5.62)], 0.16, 0.14, INK, side=(0, -0.6, 1), curve=False, tex="glow")
    # red ridge that closes the gaps between the feathers
    m.plate((0, 0, 0), [(0.05, 5.6), (-0.05, 6.1), (-0.3, 6.5), (-0.75, 6.7), (-1.2, 6.5), (-1.3, 6.1), (-0.7, 5.4)], 0.36, "#D81E30", rot=(0, 0, 90), tex="plain", c2="#D01830")
    for i, (y, z, dy, k, w, x) in enumerate(((0.26, 5.72, 0.16, 1.0, 0.8, 0), (0.08, 5.76, -0.08, 1.35, 1.0, 0.1), (-0.1, 5.76, -0.3, 1.55, 1.12, -0.1), (-0.28, 5.72, -0.55, 1.6, 1.14, 0.1), (-0.46, 5.66, -0.9, 1.5, 1.02, 0))):
        plume(m, (0, y, z - 0.1), (x, dy, 1), 0.3, k, w, R if i % 2 else "#E8242E", "#FF8E5E", tex="plain", c2="#D01830")

    m.piece("Body", joint=(0, 0, 3))
    trunk(m, ST, chest=0.16, tex="metal", c2=ST2)
    collar(m, G, w=0.92, d=0.76, tex="metal", c2=G2)
    m.plate((0, 0.72, 2.05), [(-0.5, 0.75), (0.5, 0.75), (0.5, -0.55), (0, -0.85), (-0.5, -0.55)], 0.1, B, rot=(3, 0, 0), tex="cloth", c2=B2)
    belt(m, G, z=2.2, h=0.3, w=1.17, d=0.78, tex="metal", c2=G2)
    pillow(m, (0, 0.84, 3.4), star(0.52, 0.42, 4), 0.1, 0.12, G, face=1, rot=(4, 0, 0), tex="metal", c2=G2)
    # shield: high and wide, blue on both sides so it shows from every camera angle
    sh = [(0, 1.8), (1.85, 1.75), (2.05, 0.5), (1.4, -1.1), (0, -2.1), (-1.4, -1.1), (-2.05, 0.5), (-1.85, 1.75)]
    sy, sz = -1.42, 3.85
    m.box((0, -0.95, 3.2), (1.1, 0.8, 0.8), G, bevel=0, tex="metal", c2=G2)
    m.plate((0, sy, sz), sh, 0.3, G, tex="metal", c2=G2)
    inn = [(x * 0.84, z * 0.84) for x, z in sh]
    for f in (-1, 1):
        pillow(m, (0, sy + f * 0.17, sz), inn, 0.1, 0.2 if f < 0 else 0.1, "#3D7DFF", face=f, inner=0.5 if f < 0 else 0, tex="metal", c2=B)
    fist = lambda x, z, w, h, c=G, c2=G2: m.box((x, sy - 0.46, sz + z), (w, 0.3, h), c, bevel=0, tex="metal", c2=c2)
    for i in range(4):
        fist(-0.51 + i * 0.34, 0.58 + (0.06 if i in (1, 2) else 0), 0.3, 0.68)
    fist(0.0, 0.06, 1.32, 0.4)
    m.box((0.2, sy - 0.62, sz + 0.1), (0.82, 0.26, 0.28), G, bevel=0, rot=(0, -18, 0), tex="metal", c2=G2)

    def limb(s, side):
        m.piece("Arm" + side, joint=(s * 1.5, 0, 3.7))
        loft(m, [(0.57, 0.58, 2.7), (0.57, 0.58, 3.9)], "#7D92C8", cx=s * 1.54, flat=-s, tex="scales", c2="#3F3F98", ts=1.6)
        m.lathe((s * 1.62, 0, 3.86), [(0.86, -0.2), (0.88, 0.06), (0.62, 0.46), (0, 0.66)], ST, rot=(0, s * 16, 0), sides=8, tex="metal", c2=ST2)
        m.lathe((s * 1.6, 0, 3.78), [(0.8, -0.24), (0.98, -0.12), (0.8, 0.02)], G, rot=(0, s * 16, 0), sides=8, tex="metal", c2=G2, smooth=False)
        spike(m, (s * 1.76, 0, 4.42), (s * 0.3, 0, 1), 0.22, 0.55, G, sides=5, tex="metal", c2=G2)
        loft(m, [(0.6, 0.62, 2.35), (0.8, 0.84, 2.98)], G, cx=s * 1.68, flat=-s, tex="metal", c2=G2)
        loft(m, [(0.62, 0.72, 1.62), (0.76, 0.88, 1.85), (0.74, 0.8, 2.5)], ST, cx=s * 1.74, flat=-s, cy=0.06, cut=0.2, tex="metal", c2=ST2)
        for k in (-1, 1):
            spike(m, (s * 1.74 + k * 0.32, 0.86, 2.1), (0, 1, 0.1), 0.22, 0.32, G, sides=4, tex="metal", c2=G2)
        m.piece("Leg" + side, joint=(s * 0.5, 0, 2))
        pants(m, s, B, z0=1.2, tex="cloth", c2=B2)
        boot(m, s, ST, G, top=1.25, tex="metal", c2=ST2)
        pillow(m, (s * 0.57, 0.66, 1.3), [(0, 0.42), (0.42, 0.1), (0.24, -0.36), (-0.24, -0.36), (-0.42, 0.1)], 0.16, 0.16, G, face=1, tex="metal", c2=G2)

    both(limb)


@S.model(tris=1400)
def HeroVolt(m):
    Y, Y2, D, D2, G, K, K2, L = "#FFD646", "#FF9A1F", "#6A4CF0", "#3A1FB0", "#4FF2FF", "#FF7F2E", "#D8402F", "#FFF766"
    m.mannequin()
    m.piece("Head", joint=(0, 0, 4))
    hat = [(1.16, 4.82), (1.18, 4.96), (0.94, 5.04), (0.72, 5.56), (0.4, 5.7)]
    m.lathe((0, 0, 0), hat, Y, sides=10, tex="glow", smooth=False)
    for j in (0, 4, 6, 8):  # bold panels round the dome
        tile(m, hat, 10, j, 2, D)
    prof = []
    for i in range(3):
        prof += [(0.4 - i * 0.05, 5.56 + i * 0.3), (0.66 - i * 0.09, 5.72 + i * 0.3)]
    m.lathe((0, 0, 0), prof + [(0.22, 6.48)], K, sides=6, tex="metal", c2=K2, smooth=False)
    top = Vector((0, 0, 6.75))
    orb(m, top, 0.46, G, u=7, v=5, tex="glow")
    for s, a, k in ((-1, 60, 1.3), (1, -56, 1.4), (1, 12, 1.05)):
        M = Matrix.Rotation(rad(42), 3, "X") @ Matrix.Rotation(rad(-a), 3, "Y")  # leaning back, so the camera sees them full on
        m.plate(top + M @ Vector((0, 0, 0.4 + 0.55 * k)), bolt(k, s), 0.2, L, rot=tuple(math.degrees(v) for v in M.to_euler()), tex="glow")
    for s in (-1, 1):
        q = Vector((s * 0.12, 1, 0.6)).normalized()
        disc(m, (s * 0.42, 0.98, 5.24), q, 0.44, 0.42, K, sides=8, tex="metal", c2=K2)
        disc(m, Vector((s * 0.42, 0.98, 5.24)) + q * 0.2, q, 0.32, 0.12, G, sides=8, tex="glow")
        disc(m, Vector((s * 0.42 - 0.1, 0.98, 5.35)) + q * 0.24, q, 0.11, 0.08, "#FFFFFF", sides=4, tex="glow")

    m.piece("Body", joint=(0, 0, 3))
    trunk(m, Y, tex="glow")
    collar(m, D, tex="cloth", c2=D2)
    belt(m, D, tex="cloth", c2=D2)
    disc(m, (0, 0.66, 3.2), (0, 1, 0), 0.58, 0.2, D, sides=8, tex="metal", c2=D2)
    m.plate((0, 0.8, 3.2), bolt(0.74), 0.12, G, tex="glow")
    # battery pack: two giant cells whose caps stand above the shoulders
    m.box((0, -0.9, 3.2), (1.7, 0.8, 1.7), D, bevel=0, tex="metal", c2=D2)
    m.plate((0, -1.36, 3.2), bolt(1.05, -1), 0.24, L, tex="glow")
    for s in (-1, 1):
        x, y = s * 1.0, -1.6
        m.lathe((x, y, 0), [(0.6, 2.0), (0.62, 4.5)], D, sides=7, tex="metal", c2=D2, smooth=False)
        m.lathe((x, y, 0), [(0.62, 4.45), (0.66, 4.5), (0.66, 5.1), (0.5, 5.25)], K, sides=7, tex="metal", c2=K2, smooth=False)
        disc(m, (x, y, 5.38), (0, 0, 1), 0.4, 0.44, G, sides=7, tex="glow")
        m.lathe((x, y, 0), [(0.69, 3.2), (0.69, 3.62)], Y, sides=7, tex="glow", smooth=False)

    def limb(s, side):
        m.piece("Arm" + side, joint=(s * 1.5, 0, 3.7))
        sleeve(m, s, Y, z0=2.7, pad=True, tex="glow")
        m.plate((s * 1.6, 0.6, 3.5), bolt(0.78, s), 0.14, D, tex="glow")
        m.plate((s * 2.12, 0, 3.5), bolt(0.78, s), 0.14, D, rot=(0, 0, 90), tex="glow")
        m.lathe((s * 1.58, 0, 4.18), [(0.66, -0.18), (0.44, 0.0), (0.58, 0.1), (0.34, 0.3)], K, rot=(0, s * 6, 0), sides=6, tex="metal", c2=K2, smooth=False)
        disc(m, (s * 1.61, 0, 4.58), (s * 0.1, 0, 1), 0.27, 0.36, G, sides=6, tex="glow")
        glove(m, s, D, z1=2.5, w=0.7, tex="skin", c2=D2)
        cuff(m, s, G, z=2.52, h=0.14, w=0.73, flare=0, tex="glow")
        cuff(m, s, D, z=2.78, h=0.4, w=0.66, flare=0.12, tex="skin", c2=D2)
        m.piece("Leg" + side, joint=(s * 0.5, 0, 2))
        pants(m, s, Y, z0=1.05, tex="glow")
        m.plate((s * 0.56, 0.58, 1.5), [(-0.3, 0.3), (0.3, 0.3), (0.3, -0.3), (-0.3, -0.3)], 0.16, K, tex="metal", c2=K2)
        boot(m, s, D, G, top=1.1, tex="skin", c2=D2)

    both(limb)


@S.model(tris=1400)
def HeroFrostine(m):
    C, C2, F, F2, V, V2, I, I2 = "#3FA9F5", "#5B45E0", "#F7FAFF", "#A9BDF7", "#B08CFF", "#FF7FD0", "#8FF0FF", "#4A8CFF"
    m.mannequin()
    m.piece("Head", joint=(0, 0, 4))
    m.ball((0, -0.26, 4.8), (0.94, 0.76, 0.9), C, tex="cloth", c2=C2, soft="h")
    m.ball((0, -0.38, 4.3), (0.88, 0.62, 0.5), C, tex="cloth", c2=C2, soft="h")
    m.tube([(0, -0.4, 5.35), (0, -0.95, 5.4), (0, -1.4, 5.0)], [0.5, 0.36, 0.16], C, tex="cloth", c2=C2, soft="h")
    orb(m, (0, -1.5, 4.86), 0.32, F, u=7, v=5, tex="fur", c2=F2)
    half = [(0.84, 0.36, 4.0), (0.94, 0.38, 4.55), (0.84, 0.42, 5.1), (0.46, 0.48, 5.45)]
    m.tube([(-x, y, z) for x, y, z in half] + [(0, 0.5, 5.55)] + half[::-1], [0.24, 0.28, 0.3, 0.32, 0.33, 0.32, 0.3, 0.28, 0.24], F, tex="fur", c2=F2, soft="f")
    for s in (-1, 1):
        a, d1 = Vector((s * 0.5, -0.05, 5.35)), Vector((s * 0.7, -0.12, 0.85)).normalized()
        gem(m, a, d1, 0.27, 1.35, I, c2=I2)
        b = a + d1 * 0.95
        gem(m, b, (s * 0.95, 0.15, 0.42), 0.25, 1.2, V, c2=V2)
        gem(m, b, (s * 0.12, -0.15, 1), 0.28, 1.7, V, c2=V2)
        gem(m, a + d1 * 0.45, (s * 0.05, 0.8, 0.6), 0.2, 0.9, "#FFB0E8", sides=4, c2=V2)
    pillow(m, (0, 0.74, 5.7), star(0.42, 0.5, 6), 0.14, 0.12, I, face=1, rot=(42, 0, 0), tex="crystal", c2=I2)

    m.piece("Body", joint=(0, 0, 3))
    trunk(m, C, tex="cloth", c2=C2)
    loft(m, [(1.14, 0.66, 1.88), (1.26, 0.78, 2.06), (1.1, 0.62, 2.3)], F, cut=0.22, tex="fur", c2=F2)
    m.tube([(0, 0.62, 3.94), (0.62, 0.56, 3.98), (1.08, 0.1, 4.12), (0.95, -0.55, 4.12), (0, -0.72, 4.16), (-0.95, -0.55, 4.12), (-1.08, 0.1, 4.12), (-0.62, 0.56, 3.98), (0, 0.62, 3.94)], 0.27, F, tex="fur", c2=F2, soft="m")
    m.box((0, 0.64, 2.95), (0.34, 0.16, 1.4), F, bevel=0, tex="fur", c2=F2)
    # cape
    rows = []
    for z, y, w, wav in ((4.08, -0.72, 0.95, 0.0), (2.9, -1.02, 1.32, 0.09), (1.2, -1.62, 1.8, 0.16)):
        rows.append([(w * t, y + (wav if j % 2 else -wav) + 0.3 * t * t, z) for j, t in enumerate((-1, -0.6, -0.2, 0.2, 0.6, 1))])
    sheet(m, rows, 0.14, C2, tex="cloth", c2="#A24BE8")
    m.tube([Vector(p) + Vector((0, 0, -0.02)) for p in rows[-1]], 0.21, F, sides=5, curve=False, tex="fur", c2=F2)
    flake = Vector((0, -1.36, 2.7))
    for k in range(6):
        a = rad(60 * k + 30)
        d = Vector((math.cos(a), 0.34 * math.sin(a), math.sin(a)))
        blade(m, flake, flake + d * 1.05, 0.4, 0.26, I if k % 2 else F, up=(0, 1, -0.34), belly=0.55, tex="crystal", c2=I2)
    orb(m, flake + Vector((0, -0.05, 0)), 0.24, V, u=6, v=4, tex="crystal", c2=V2)

    def limb(s, side):
        m.piece("Arm" + side, joint=(s * 1.5, 0, 3.7))
        sleeve(m, s, C, z0=2.6, puff=0.05, tex="cloth", c2=C2)
        gem(m, (s * 1.62, 0.1, 3.95), (s * 0.5, 0.15, 1), 0.29, 1.0, I, c2=I2)
        gem(m, (s * 1.8, -0.15, 3.85), (s * 1.1, -0.2, 0.8), 0.22, 0.8, V, sides=4, c2=V2)
        glove(m, s, V, tex="cloth", c2="#7A3FE0")
        loft(m, [(0.64, 0.66, 2.42), (0.78, 0.82, 2.6), (0.64, 0.66, 2.8)], F, cx=s * 1.62, flat=-s, cut=0.22, tex="fur", c2=F2)
        m.piece("Leg" + side, joint=(s * 0.5, 0, 2))
        pants(m, s, C2, tex="cloth", c2="#3A1FA8")
        boot(m, s, V, F, top=0.95, tex="cloth", c2="#7A3FE0")
        loft(m, [(0.64, 0.68, 0.9), (0.72, 0.76, 1.08), (0.6, 0.62, 1.3)], F, cx=s * 0.64, flat=-s, cut=0.22, tex="fur", c2=F2)

    both(limb)


@S.model(tris=1400)
def HeroKaboom(m):
    R, R2, Y, Y2, D, D2, C, C2, A = "#FF4A2A", "#B3123F", "#FFCB1F", "#F07A10", "#464C82", "#241F56", "#FFF1D6", "#F0A070", "#FFB21F"
    m.mannequin()
    m.piece("Head", joint=(0, 0, 4))
    arc(m, [(1.02, 3.98), (1.06, 5.0)], 0.45, 142, 398, R, sides=7, tex="skin", c2=R2)
    m.lathe((0, 0, 0), [(1.06, 4.9), (1.08, 5.15), (0.86, 5.72), (0.36, 6.02)], R, sides=11, tex="skin", c2=R2)
    m.lathe((0, 0, 0), [(1.14, 4.98), (1.14, 5.22)], Y, sides=12, tex="metal", c2=Y2, smooth=False)
    arc(m, [(1.12, 5.16), (1.36, 5.3), (1.12, 5.82)], 0.7, 28, 152, "#3D4CE0", sides=6, tex="crystal", c2="#2A1770")
    f = [Vector((r * math.cos(rad(t)), r * math.sin(rad(t)), z)) for r, z in ((1.36, 5.3), (1.12, 5.82)) for t in (90, 110.67)]
    for u0, u1 in ((0.3, 0.62), (0.76, 0.9)):  # two slanted glints on one pane of the glass
        wedge(m, [f[0].lerp(f[1], u).lerp(f[2].lerp(f[3], u), v) for u, v in ((u0, 0.12), (u1, 0.12), (u1 - 0.22, 0.88), (u0 - 0.22, 0.88))], "#E8F4FF")
    for s in (-1, 1):
        disc(m, (s * 1.18, -0.05, 4.68), (s, 0, 0), 0.44, 0.4, Y, sides=8, tex="metal", c2=Y2)
    disc(m, (0, 0, 6.08), (0, 0, 1), 0.4, 0.34, D, sides=8, tex="metal", c2=D2)
    m.tube([(0, 0, 6.2), (-0.05, -0.05, 6.55), (0.25, -0.1, 6.8), (0.6, -0.1, 6.75)], 0.11, C, sides=4, curve=False, tex="stripes", c2="#C07A50", ts=2)
    pillow(m, (0.78, -0.08, 6.78), star(0.55, 0.45, 6), 0.16, 0.16, "#FF8A1F", face=1, rot=(38, 0, 12), tex="glow")
    orb(m, (0.77, 0.03, 6.9), 0.27, "#FFF25A", u=6, v=4, tex="glow")

    m.piece("Body", joint=(0, 0, 3))
    trunk(m, R, chest=0.04, tex="cloth", c2=R2)
    collar(m, D, w=1.0, d=0.76, z1=4.24, tex="cloth", c2=D2)
    belt(m, D, tex="cloth", c2=D2)
    m.box((0, 0.7, 3.12), (1.56, 0.22, 0.92), Y, bevel=0, tex="metal", c2=Y2)
    for i in range(3):
        x = -0.52 + i * 0.52
        m.plate((x, 0.8, 3.12), [(-0.27, -0.42), (-0.01, -0.42), (0.27, 0.42), (0.01, 0.42)], 0.08, D, tex="plain", c2=D2)
    m.box((0, 0.7, 2.12), (0.56, 0.16, 0.42), Y, bevel=0, tex="metal", c2=Y2)
    # rockets
    m.box((0, -0.78, 3.1), (1.5, 0.4, 1.5), D, bevel=0, tex="metal", c2=D2)
    for s in (-1, 1):
        d = Vector((s * 0.3, -0.16, 1)).normalized()
        b, e = Vector((s * 0.62, -1.25, 1.55)), aim(d)
        at = lambda t: b + d * t
        m.lathe(b, [(0.3, 0), (0.48, 0.3), (0.48, 2.3)], C, rot=e, sides=8, tex="metal", c2=C2)
        m.lathe(b, [(0.51, 0.95), (0.51, 1.25)], Y, rot=e, sides=8, tex="metal", c2=Y2, smooth=False)
        m.lathe(b, [(0.52, 2.2), (0.47, 2.75), (0, 3.6)], R, rot=e, sides=8, tex="skin", c2=R2)
        spike(m, at(0.1), -d, 0.32, 0.75, A, sides=6, tex="glow")
        side = d.cross(Vector((0, 1, 0))).normalized()
        for f in (side, -side, side.cross(d) * (1 if side.cross(d).y < 0 else -1)):
            sheet(m, [[at(1.05) + f * 0.4, at(0.55) + f * 0.95], [at(0.2) + f * 0.4, at(-0.15) + f * 1.0]], 0.16, Y, tex="metal", c2=Y2)
        fr = Vector((-s * 0.1, 1, 0.35))
        for k in (-1, 1):
            eyeball(m, at(2.62) + side * k * 0.23 + Vector((0, 0.36, 0.05)), 0.24, look=fr, iris="#E8361A", u=7, v=4)

    def limb(s, side):
        m.piece("Arm" + side, joint=(s * 1.5, 0, 3.7))
        sleeve(m, s, R, z0=2.6, puff=0.05, pad=True, tex="cloth", c2=R2)
        loft(m, [(0.8, 0.8, 3.7), (0.76, 0.78, 4.12), (0.5, 0.56, 4.36)], Y, cx=s * 1.78, flat=-s, cut=0.2, tex="metal", c2=Y2)
        glove(m, s, D, w=0.7, tex="skin", c2=D2)
        cuff(m, s, Y, z=2.7, h=0.3, w=0.7, tex="metal", c2=Y2)
        m.piece("Leg" + side, joint=(s * 0.5, 0, 2))
        pants(m, s, D, tex="cloth", c2=D2)
        boot(m, s, R, Y, top=1.05, tex="skin", c2=R2)
        pillow(m, (s * 0.57, 0.68, 1.34), [(-0.38, -0.28), (0.38, -0.28), (0.38, 0.28), (-0.38, 0.28)], 0.18, 0.1, Y, face=1, inner=0.6, tex="metal", c2=Y2)

    both(limb)


@S.model(tris=1400)
def HeroShade(m):
    D, D2, T, P, P2, ST, ST2, G = "#4A5AA8", "#2B1D70", "#8E9CF0", "#FF2F78", "#A012C0", "#B9CBFF", "#5E5FD8", "#5DFBE0"
    m.mannequin()
    m.piece("Head", joint=(0, 0, 4))
    m.ball((0, -0.24, 4.78), (0.9, 0.78, 0.88), D, tex="cloth", c2=D2, soft="h")
    m.ball((0, -0.34, 4.3), (0.86, 0.6, 0.5), D, tex="cloth", c2=D2, soft="h")
    for s in (-1, 1):
        m.ball((s * 0.72, 0.08, 4.5), (0.2, 0.46, 0.62), D, tex="cloth", c2=D2, soft="h")
    half = [(0.76, 0.42, 4.0), (0.8, 0.46, 4.55), (0.74, 0.48, 5.0)]
    m.tube([(-x, y, z) for x, y, z in half] + [(-0.35, 0.5, 5.08), (0.35, 0.5, 5.08)] + half[::-1], 0.2, D, tex="cloth", c2=D2, soft="h")
    for s in (-1, 1):  # folded points of the hood
        m.tube([(s * 0.46, -0.1, 5.3), (s * 0.66, -0.2, 5.8), (s * 0.78, -0.45, 6.35)], [0.36, 0.24, 0.03], D, tex="cloth", c2=D2, soft="h")
    m.lathe((0, -0.16, 0), [(0.93, 4.98), (0.93, 5.24)], P, rot=(0, 0, 0), sides=12, tex="cloth", c2=P2)
    arc(m, [(1.05, 4.9), (0.95, 5.4)], 0.5, 38, 142, ST, sides=6, loc=(0, -0.12, 0), tex="metal", c2=ST2)
    pillow(m, (0, 0.92, 5.15), star(0.27, 0.36, 4, spin=0), 0.08, 0.08, D2, face=1, tex="metal", c2=INK)
    orb(m, (0, -1.06, 5.1), 0.2, P, u=6, v=4, tex="cloth", c2=P2)
    for s in (-1, 1):
        ribbon(m, [(0, -1.05, 5.1), (s * 0.35, -1.5, 5.2), (s * 0.75, -1.95, 4.95)], [0.2, 0.32, 0.36], 0.1, P, side=(0, 0.3, 1), curve=False, tex="cloth", c2=P2)

    m.piece("Body", joint=(0, 0, 3))
    trunk(m, D, tex="cloth", c2=D2)
    for s in (-1, 1):
        ribbon(m, [(s * 0.62, 0.62, 4.0), (0, 0.7, 3.1), (-s * 0.55, 0.68, 2.2)], 0.3, 0.12 + 0.05 * s, T, side=(1, 0, s * 0.6), curve=False, tex="cloth", c2=D)
    belt(m, P, h=0.36, tex="cloth", c2=P2)
    ribbon(m, [(0.35, 0.72, 2.2), (0.45, 0.8, 1.75), (0.5, 0.86, 1.3)], [0.26, 0.32, 0.36], 0.1, P, curve=False, tex="cloth", c2=P2)
    loop = [(0, 0.66, 4.0), (0.62, 0.52, 4.06), (0.84, 0.0, 4.14), (0.6, -0.56, 4.2), (0, -0.74, 4.22), (-0.6, -0.56, 4.2), (-0.84, 0.0, 4.14), (-0.62, 0.52, 4.06), (0, 0.66, 4.0)]
    m.tube(loop, 0.28, P, sides=5, curve=False, tex="cloth", c2=P2)
    for s, k in ((-1, 1.0), (1, 0.72)):  # scarf tails, flat side up so the high camera sees them
        out = Vector((s * 0.62, -0.78, 0))
        pts = [Vector((s * 0.2, -0.55, 4.3)) + out * (t * k) + Vector((0, 0, z)) for t, z in ((0, 0), (0.95, 0.42), (1.9, 0.05), (2.9, 0.45), (3.8, 0.1))]
        ribbon(m, pts, [0.42, 0.7, 0.84, 0.98, 1.1], 0.14, P, side=[(0.78, s * 0.62, z) for z in (0.0, 0.3, -0.1, 0.3, 0.0)], tex="cloth", c2=P2)
    # giant throwing star
    tips = []
    for k in range(4):
        a = 90 * k + 45
        for r, o in ((2.3, 0), (1.08, 26), (0.68, 52)):
            tips.append((r * math.cos(rad(a + o)), r * math.sin(rad(a + o))))
    pillow(m, (0, -0.98, 3.05), tips, 0.12, 0.2, ST, rot=(-10, 0, 0), tex="metal", c2=ST2)
    m.box((0, -0.72, 3.1), (0.9, 0.34, 0.9), D2, bevel=0, tex="cloth")
    disc(m, (0, -1.2, 3.02), (0, -1, 0.17), 0.46, 0.22, D, sides=8, tex="metal", c2=D2)
    orb(m, (0, -1.28, 3.04), 0.27, G, u=6, v=4, tex="glow")

    def limb(s, side):
        m.piece("Arm" + side, joint=(s * 1.5, 0, 3.7))
        sleeve(m, s, D, z0=2.6, pad=True, tex="cloth", c2=D2)
        loft(m, [(0.74, 0.76, 3.62), (0.7, 0.72, 3.92)], D2, cx=s * 1.72, flat=-s, cut=0.2, tex="metal", c2=INK)
        loft(m, [(0.7, 0.72, 3.88), (0.46, 0.5, 4.28)], ST, cx=s * 1.68, flat=-s, cut=0.2, tex="metal", c2=ST2)
        glove(m, s, D2, z1=2.4, tex="cloth", c2=INK)
        loft(m, [(0.64, 0.66, 2.3), (0.74, 0.76, 2.95)], ST, cx=s * 1.7, flat=-s, cut=0.18, tex="metal", c2=ST2)
        for k in range(2):
            spike(m, (s * 2.4, 0, 2.45 + 0.3 * k), (s, 0, 0.5), 0.16, 0.42, G, sides=4, tex="glow")
        m.piece("Leg" + side, joint=(s * 0.5, 0, 2))
        pants(m, s, D, tex="cloth", c2=D2)
        boot(m, s, D2, P, top=0.7, tex="cloth", c2=INK)
        loft(m, [(0.57, 0.6, 0.66), (0.63, 0.66, 0.82), (0.58, 0.61, 0.96), (0.63, 0.66, 1.12), (0.58, 0.61, 1.26)], "#FFF0DC", cx=s * 0.57, flat=-s, cut=0.12, tex="cloth", c2="#D8A8C8")

    both(limb)


@S.model(tris=1400)
def HeroDisco(m):
    P, P2, W, W2, C, L, V, V2, G, G2 = "#FF4FB0", "#9B2BE0", "#2FD2F0", "#8A45FF", "#35E8FF", "#C8FF3A", "#6A3CE8", "#341A9A", "#FFD23C", "#F0801C"
    m.mannequin()
    m.piece("Head", joint=(0, 0, 4))
    rings = [(0.94, 4.86), (0.99, 5.14), (0.9, 5.44), (0.62, 5.74), (0.24, 5.9), (0, 5.92)]
    m.lathe((0, 0, 0), rings, "#D6E4FF", sides=12, tex="crystal", c2="#A48BFF", smooth=False)
    for i, (j, k) in enumerate(((0, 1), (2, 2), (4, 0), (1, 3), (5, 2), (3, 0), (6, 1), (9, 2), (7, 3), (11, 0), (10, 3))):
        tile(m, rings, 12, j, k, (P, C, L, "#A25BFF", G)[i % 5])
    r = 1.2
    band = [(r * math.cos(rad(a)), -0.05, 4.95 + r * 1.06 * math.sin(rad(a))) for a in (0, 30, 60, 90, 120, 150, 180)]
    m.tube(band, [0.17, 0.18, 0.22, 0.25, 0.22, 0.18, 0.17], P, sides=5, curve=False, tex="skin", c2=P2)
    for s in (-1, 1):
        at = lambda x: (s * x, -0.05, 4.88)
        m.lathe(at(1.18), [(0.62, -0.42), (0.78, -0.3), (0.84, 0.06), (0.7, 0.26)], P, rot=(0, s * 90, 0), sides=9, tex="skin", c2=P2)
        disc(m, at(1.46), (s, 0, 0), 0.62, 0.16, C, sides=9, tex="glow")
        pillow(m, at(1.56), star(0.44), 0.12, 0.08, G, face=1, rot=(0, 0, -s * 90), tex="glow")

    m.piece("Body", joint=(0, 0, 3))
    trunk(m, W, tex="scales", c2=W2, ts=2.2)
    belt(m, L, tex="glow")
    m.box((0, 0.68, 2.12), (0.5, 0.14, 0.44), P, bevel=0, tex="metal", c2=P2)
    m.plate((0, 0.62, 3.6), [(-0.5, 0.42), (0.5, 0.42), (0, -0.85)], 0.14, V, rot=(3, 0, 0), tex="cloth", c2=V2)
    for s in (-1, 1):  # big disco collar
        m.plate((s * 0.52, 0.68, 3.86), [(-0.42 * s, 0.26), (0.3 * s, 0.34), (0.56 * s, -0.1), (0.1 * s, -0.62)], 0.12, P, rot=(6, 0, 0), tex="cloth", c2=P2)
    collar(m, P, tex="cloth", c2=P2)
    pillow(m, (0, 0.78, 3.2), star(0.3), 0.1, 0.08, G, face=1, tex="metal", c2=G2)
    # speaker backpack
    m.box((0, -1.08, 3.2), (2.1, 0.9, 2.3), V, bevel=0.12, tex="wood", c2=V2)
    bk = Vector((0, -1, 0))
    for z, rr in ((2.72, 0.66), (3.88, 0.4)):
        disc(m, (0, -1.56, z), bk, rr, 0.16, C, sides=9, tex="glow")
        disc(m, (0, -1.6, z), bk, rr * 0.8, 0.18, V2, sides=6, tex="metal", c2=INK)
        orb(m, (0, -1.66, z), rr * 0.4, P, u=6, v=4, tex="skin", c2=P2)
    for i, (h, c) in enumerate(((0.5, C), (0.95, L), (0.7, G), (1.15, P), (0.6, C))):
        m.box((-0.72 + i * 0.36, -1.1, 4.3 + h / 2), (0.28, 0.4, h), c, bevel=0, tex="glow")
    for s in (-1, 1):
        q = Vector((s * 0.35, 1, 0.55)).normalized()
        o = Vector((s * 1.55, -1.05, 4.72))
        m.box(o, (0.95, 0.8, 0.95), V, bevel=0, rot=(29, 0, -s * 19), tex="wood", c2=V2)
        disc(m, o + q * 0.42, q, 0.4, 0.1, L, sides=8, tex="glow")
        orb(m, o + q * 0.46, 0.2, P, u=5, v=4, tex="skin", c2=P2)
        m.box((s * 1.1, -1.1, 4.3), (0.7, 0.3, 0.3), G, bevel=0, rot=(0, -s * 30, 0), tex="metal", c2=G2)

    def limb(s, side):
        m.piece("Arm" + side, joint=(s * 1.5, 0, 3.7))
        loft(m, [(0.82, 0.84, 2.5), (0.6, 0.62, 3.3), (0.57, 0.59, 4.05)], W, cx=s * 1.6, flat=-s, tex="scales", c2=W2, ts=2.2)
        pillow(m, (s * 1.62, 0.02, 4.1), star(0.62), 0.14, 0.1, P, face=1, rot=(90, 0, 0), tex="cloth", c2=P2)
        loft(m, [(0.82, 0.84, 2.42), (0.82, 0.84, 2.6)], P, cx=s * 1.62, flat=-s, tex="glow")
        glove(m, s, V, z1=2.5, w=0.64, tex="skin", c2=V2)
        m.piece("Leg" + side, joint=(s * 0.5, 0, 2))
        loft(m, [(0.66, 0.87, 0.44, 0, 0.02), (0.56, 0.62, 1.2), (0.54, 0.56, 2.06)], W, cx=s * 0.56, flat=-s, cut=0.04, tex="scales", c2=W2, ts=2.2)
        loft(m, [(0.68, 0.9, 0.42, 0, 0.02), (0.64, 0.85, 0.62, 0, 0.02)], P, cx=s * 0.6, flat=-s, cut=0.04, tex="cloth", c2=P2)
        loft(m, [(0.62, 0.98, 0, 0, 0.14, 0.26), (0.58, 0.92, 0.46, 0, 0.12, 0.26)], L, cx=s * 0.57, tex="glow")

    both(limb)


@S.model(tris=1400)
def HeroNova(m):
    B, B2, G, G2, N, N2, C, ST = "#3A46E8", "#8A1FD8", "#FFCB2E", "#F07A1A", "#FF6AD5", "#8A3CF0", "#6FF6FF", "#FFF6B8"
    m.mannequin()
    m.piece("Head", joint=(0, 0, 4))
    m.lathe((0, 0, 0), [(0.92, 4.84), (1.04, 4.92), (1.0, 5.24)], G, sides=10, tex="metal", c2=G2, smooth=False)
    m.lathe((0, 0, 0), [(0.98, 5.1), (0.9, 5.45), (0.55, 5.76), (0, 5.88)], "#4630D8", sides=10, tex="spots", c2="#FFE98A", ts=2.6)
    for k in range(1, 10):
        a = rad(90 + 36 * k)
        d = Vector((math.cos(a) * 0.62, math.sin(a) * 0.62, 1)).normalized()
        b = Vector((math.cos(a) * 0.96, math.sin(a) * 0.96, 5.05))
        if k % 2:
            spike(m, b, d, 0.24, 0.72, G, sides=4, tex="metal", c2=G2)
        else:
            spike(m, b, d, 0.3, 1.25, G, sides=4, tex="metal", c2=G2)
            m.crystal(b + d * 1.05, 0.2, 0.55, C if k in (4, 6) else N, rot=aim(d), sides=4, tex="glow")
    spike(m, (0, 0.9, 5.0), (0, 0.1, 1), 0.3, 0.9, G, sides=4, tex="metal", c2=G2)
    pillow(m, (0, 1.0, 5.34), star(0.74), 0.16, 0.14, G, face=1, rot=(30, 0, 0), tex="metal", c2=G2)
    orb(m, (0, 1.13, 5.43), 0.26, C, u=6, v=4, tex="glow")

    m.piece("Body", joint=(0, 0, 3))
    trunk(m, B, tex="spots", c2="#C9A8FF", ts=2.6)
    collar(m, G, w=1.0, d=0.76, z1=4.24, tex="metal", c2=G2)
    belt(m, G, tex="metal", c2=G2)
    pillow(m, (0, 0.72, 3.2), star(0.68, 0.42), 0.16, 0.16, G, face=1, rot=(3, 0, 0), tex="metal", c2=G2)
    orb(m, (0, 0.86, 3.2), 0.24, C, u=6, v=4, tex="glow")
    m.box((0, -0.68, 3.25), (1.1, 0.3, 1.1), G, bevel=0, tex="metal", c2=G2)
    pillow(m, (0, -0.88, 3.25), star(0.64, 0.45), 0.14, 0.14, C, tex="glow")
    for s in (-1, 1):
        root = Vector((s * 0.4, -0.86, 3.5))
        e1, e2 = Vector((s * 0.94, 0, 0.34)), Vector((0, -0.9, 0.44))  # wings lean back: seen from above and from the front
        up = e1.cross(e2) * s
        for a, l, c in ((66, 2.4, B2), (41, 2.75, "#6A35F0"), (17, 2.75, "#4A5CFF"), (-7, 2.2, "#2FA8FF")):
            d = e1 * math.cos(rad(a)) + e2 * math.sin(rad(a))
            blade(m, root + d * 0.2, root + d * l, 0.95, 0.22, c, up=up, tex="spots", c2="#FFE9FF", ts=2.6)
        for a, l in ((54, 1.8), (24, 2.0)):
            d = e1 * math.cos(rad(a)) + e2 * math.sin(rad(a))
            blade(m, root + d * 0.1 + up * 0.12, root + d * l + up * 0.12, 0.6, 0.2, N, up=up, tex="crystal", c2=N2)
        orb(m, root + Vector((s * 0.1, 0, 0.05)), 0.34, G, u=5, v=4, tex="metal", c2=G2)

    def limb(s, side):
        m.piece("Arm" + side, joint=(s * 1.5, 0, 3.7))
        sleeve(m, s, B, z0=2.6, pad=True, tex="spots", c2="#C9A8FF", ts=2.6)
        m.lathe((s * 1.62, 0, 4.0), [(0.94, -0.2), (0.88, 0.1), (0.4, 0.3)], G, rot=(0, s * 12, 0), sides=8, tex="metal", c2=G2, smooth=False)
        p = Vector((s * 1.72, 0, 4.5))
        if s < 0:  # ringed planet
            orb(m, p, 0.42, N, u=7, v=5, tex="stripes", c2="#FFD0F4", ts=2.4)
            m.torus(p, 0.62, 0.09, C, rot=(22, 24, 0), sides=10, ring=3, tex="glow")
        else:  # little sun
            orb(m, p, 0.38, "#FFB52E", u=6, v=4, tex="glow")
            for k in range(6):
                a = rad(60 * k)
                spike(m, p + Vector((math.cos(a), math.sin(a), 0)) * 0.3, (math.cos(a), math.sin(a), 0.25), 0.16, 0.38, "#FF7A2A", sides=4, tex="glow")
        glove(m, s, "#F2ECFF", z1=2.4, tex="cloth", c2="#A88CF5")
        cuff(m, s, G, z=2.62, h=0.56, w=0.66, flare=0.14, tex="metal", c2=G2)
        m.piece("Leg" + side, joint=(s * 0.5, 0, 2))
        pants(m, s, B, tex="spots", c2="#C9A8FF", ts=2.6)
        boot(m, s, "#F2ECFF", G, top=1.05, rim=G, tex="cloth", c2="#A88CF5")

    both(limb)


@S.model(tris=1400)
def HeroChomp(m):
    W, W2, R, R2, T, T2, ST, ST2, G, G2 = "#FFFAF0", "#D9B8E0", "#FF4B3E", "#C01A5A", "#1CCBB8", "#137A9A", "#D8E6F8", "#7C8BD0", "#FFC42E", "#F0801C"
    m.mannequin()
    m.piece("Head", joint=(0, 0, 4))
    m.lathe((0, 0, 0), [(0.88, 4.84), (0.94, 5.6)], W, sides=12, tex="cloth", c2=W2)
    m.lathe((0, 0, 0), [(0.98, 4.86), (0.99, 5.14)], R, sides=12, tex="cloth", c2=R2)
    for k in range(6):
        a = rad(60 * k + 30)
        m.ball((0.78 * math.cos(a), 0.78 * math.sin(a), 5.95), (0.66, 0.66, 0.6), W, tex="cloth", c2=W2, soft="p")
    m.ball((0, 0, 6.2), (0.95, 0.95, 0.62), W, tex="cloth", c2=W2, soft="p")
    # tomato sauce and a meatball that looks back
    m.ball((0, 0.05, 6.66), (0.9, 0.86, 0.26), R, tex="goo", c2=R2, soft="s")
    for a, r, l in ((70, 0.95, 0.42), (130, 0.98, 0.2), (200, 0.95, 0.3), (265, 1.0, 0.38), (335, 0.95, 0.22)):
        x, y = math.cos(rad(a)), math.sin(rad(a))
        m.tube([(x * 0.5, y * 0.5, 6.7), (x * r, y * r, 6.52), (x * (r + 0.28), y * (r + 0.28), 6.45 - l)], [0.2, 0.22, 0.2], R, tex="goo", c2=R2, soft="s")
    orb(m, (0, -0.02, 7.12), 0.56, "#A8582E", u=9, v=6, tex="stone", c2="#5A2230", ts=1.8)
    eyeball(m, (0, 0.34, 7.3), 0.36, look=(0, 1, 0.8), iris="#2FBF4A")
    for a in (30, 150):
        blade(m, (0, -0.2, 7.55), (0.62 * math.cos(rad(a)), -0.2 + 0.3 * math.sin(rad(a)), 7.82), 0.34, 0.1, "#7BE04A", tex="leaf", c2="#1F9E5C")

    m.piece("Body", joint=(0, 0, 3))
    trunk(m, W, tex="cloth", c2=W2)
    collar(m, T, w=0.9, d=0.72, tex="cloth", c2=T2)
    m.plate((0, 0.74, 3.78), [(-0.44, 0.3), (0.44, 0.3), (0.0, -0.34)], 0.14, T, tex="cloth", c2=T2)
    for s in (-1, 1):
        disc(m, (s * 0.62, 0.62, 3.62), (0, 1, 0), 0.13, 0.12, G, sides=6, tex="metal", c2=G2)
    # apron with a bite of its own
    loft(m, [(1.18, 0.7, 1.9), (1.17, 0.7, 2.28)], R, tex="cloth", c2=R2)
    m.plate((0, 0.7, 2.5), [(-0.82, 0.78), (0.82, 0.78), (0.95, -1.1), (0.5, -1.3), (-0.5, -1.3), (-0.95, -1.1)], 0.16, R, tex="cloth", c2=R2)
    m.plate((0, 0.78, 2.62), [(-0.62, 0.34), (0.62, 0.34), (0.56, -0.12), (0.26, -0.44), (-0.26, -0.44), (-0.56, -0.12)], 0.12, "#4A0F3C", tex="glow")
    for i in range(4):
        m.tooth((-0.42 + i * 0.28, 0.87, 2.84), 0.15, 0.3, TOOTH)
    for x in (-0.16, 0.16):
        m.tooth((x, 0.87, 2.34), 0.12, 0.24, TOOTH, down=False)
    # crossed fork and spoon
    def lean(s, y):
        d = Vector((s * 0.8, 0, 1)).normalized()
        return Vector((0, y, 3.05)), d, Vector((d.z, 0, -d.x)), math.degrees(math.atan2(d.x, d.z))

    c0, d, _, tilt = lean(1, -0.92)
    m.tube([c0 - d * 2.35, c0 - d * 1.9, c0 + d * 1.5], [0.24, 0.17, 0.13], T, sides=6, curve=False, tex="wood", c2=T2)
    tines = [(-0.14, -0.2), (0.14, -0.2), (0.5, 0.2), (0.56, 1.3), (0.32, 1.3), (0.26, 0.5), (0.13, 0.5), (0.13, 1.42), (-0.13, 1.42), (-0.13, 0.5), (-0.26, 0.5), (-0.32, 1.3), (-0.56, 1.3), (-0.5, 0.2)]
    m.plate(c0 + d * 1.5, [(x * 1.35, z * 1.3) for x, z in tines], 0.24, ST, rot=(0, tilt, 0), tex="metal", c2=ST2)
    c0, d, _, tilt = lean(-1, -1.16)
    m.tube([c0 - d * 2.35, c0 - d * 1.9, c0 + d * 1.6], [0.24, 0.17, 0.13], G, sides=6, curve=False, tex="wood", c2=G2)
    m.lathe(c0 + d * 2.3, [(0.82, -0.12), (0.87, 0.07), (0.45, -0.03), (0, -0.06)], ST, rot=(-90, 0, 0), sides=10, tex="metal", c2=ST2)
    # pot lid
    m.lathe((0, -1.24, 3.05), [(0.98, 0), (1.0, 0.12), (0.6, 0.34), (0, 0.42)], ST, rot=(90, 0, 0), sides=12, tex="metal", c2=ST2)
    disc(m, (0, -1.72, 3.05), (0, -1, 0), 0.22, 0.24, R, sides=7, tex="skin", c2=R2)

    def limb(s, side):
        m.piece("Arm" + side, joint=(s * 1.5, 0, 3.7))
        sleeve(m, s, W, z0=2.7, puff=0.08, tex="cloth", c2=W2)
        cuff(m, s, R, z=2.95, h=0.24, w=0.66, flare=0.04, tex="cloth", c2=R2)
        loft(m, [(0.62, 0.7, 1.66), (0.76, 0.86, 1.95), (0.66, 0.7, 2.86)], T, cx=s * 1.72, flat=-s, cut=0.24, tex="spots", c2="#FFF0A8", ts=1.9)
        m.tube([(s * 1.4, 0.5, 2.3), (s * 1.2, 0.95, 2.42)], [0.28, 0.24], T, sides=6, tex="spots", c2="#FFF0A8", ts=1.3)
        m.piece("Leg" + side, joint=(s * 0.5, 0, 2))
        pants(m, s, "#3F62C8", z0=0.9, tex="stripes", c2=W, ts=2.0)
        boot(m, s, G, W, top=0.95, tex="skin", c2=G2)

    both(limb)


@S.model(tris=1400)
def HeroFang(m):
    P, P2, L, L2, H, H2, MAW, E = "#A052FF", "#4B1FC8", "#F2A8FF", "#C05AF0", "#FFE7B0", "#E08A4A", "#4A0F3C", "#C6FF3A"
    m.mannequin()
    m.piece("Head", joint=(0, 0, 4))
    m.ball((0, -0.25, 5.2), (1.18, 0.98, 0.86), P, tex="fur", c2=P2, soft="h")
    m.ball((0, -0.4, 4.5), (1.0, 0.66, 0.62), P, tex="fur", c2=P2, soft="h")
    m.ball((0, 0.5, 5.3), (1.02, 0.62, 0.36), P, tex="fur", c2=P2, soft="h")
    for s in (-1, 1):
        m.ball((s * 0.86, 0.05, 4.5), (0.24, 0.5, 0.62), P, tex="fur", c2=P2, soft="h")
        m.ball((s * 0.5, 0.15, 5.86), (0.5, 0.44, 0.42), P, tex="fur", c2=P2, soft="h")
        eyeball(m, (s * 0.5, 0.42, 5.98), 0.42, look=(s * 0.08, 1, 0.75), iris="#2FBF4A", white="#FFF7C8", u=10, v=7)
        m.tube([(s * 0.85, -0.35, 5.7), (s * 1.4, -0.45, 6.05), (s * 1.55, -0.3, 6.65)], [0.32, 0.24, 0.0], H, sides=6, tex="shell", c2=H2)
    for i in range(6):
        t = -1 + 2 * i / 5
        h = 0.5 if i in (0, 5) else 0.3
        m.tooth((t * 0.82, 0.92 - 0.34 * t * t, 5.02 - h * 0.4), 0.15, h + 0.12, TOOTH)
    for i in range(3):
        spike(m, (0, -0.3 - 0.38 * i, 5.98 - 0.16 * i * i), (0, -0.2 - 0.4 * i, 1 - 0.25 * i), 0.28, 0.75, E, sides=4, tex="leaf", c2="#2FBF6A")

    m.piece("Body", joint=(0, 0, 3))
    trunk(m, P, tex="fur", c2=P2)
    m.plate((0, 0.62, 3.0), [(-0.5, 0.8), (0.5, 0.8), (0.74, 0.2), (0.6, -0.7), (0, -0.98), (-0.6, -0.7), (-0.74, 0.2)], 0.16, L, tex="fur", c2=L2)
    jaw = [(-0.98, -0.3, 4.1), (-0.94, 0.4, 4.06), (-0.5, 0.82, 4.02), (0.5, 0.82, 4.02), (0.94, 0.4, 4.06), (0.98, -0.3, 4.1)]
    m.tube(jaw, 0.24, P, sides=6, curve=False, tex="fur", c2=P2)
    for x, y, h in ((-0.8, 0.58, 0.42), (-0.32, 0.84, 0.28), (0.32, 0.84, 0.28), (0.8, 0.58, 0.42)):
        m.tooth((x, y, 4.2 + h * 0.4), 0.14, h, TOOTH, down=False)
    belt(m, E, h=0.26, tex="scales", c2="#2FBF6A")
    tail = [(0, -0.3, 2.45), (-0.1, -1.2, 2.0), (-0.55, -2.0, 2.2), (-1.3, -2.35, 3.0), (-1.9, -2.15, 3.9), (-2.05, -1.8, 4.7)]
    m.tube(tail, [0.5, 0.56, 0.54, 0.5, 0.42, 0.1], P, tex="fur", c2=P2, soft="t")
    for i, (p, d) in enumerate((((0.0, -1.0, 2.5), (0, -0.1, 1)), ((-0.35, -1.75, 2.65), (0.2, -0.1, 1)), ((-0.85, -2.18, 3.05), (0.7, -0.3, 0.8)), ((-1.42, -2.35, 3.75), (0.9, -0.4, 0.5)))):
        spike(m, p, d, 0.26, 0.6, E, sides=4, tex="leaf", c2="#2FBF6A")
    for a in (-1, 0, 1):
        blade(m, (-2.03, -1.9, 4.4), (-2.1 + a * 0.62, -1.6 - 0.12 * abs(a), 5.6 - 0.35 * abs(a)), 0.6, 0.36, E, up=(0, 1, 0.2), tex="fur", c2="#2FBF6A")

    def limb(s, side):
        m.piece("Arm" + side, joint=(s * 1.5, 0, 3.7))
        sleeve(m, s, P, z0=2.5, puff=0.1, tex="fur", c2=P2)
        for a in (-1, 0, 1):
            spike(m, (s * 1.7, a * 0.36, 3.95), (s * 0.7, a * 0.3, 0.9), 0.24, 0.55, P, sides=4, tex="fur", c2=P2)
        loft(m, [(0.64, 0.74, 1.62), (0.8, 0.9, 1.95), (0.72, 0.76, 2.6)], P, cx=s * 1.74, flat=-s, cy=0.04, cut=0.26, tex="fur", c2=P2)
        m.plate((s * 1.76, 0.94, 2.05), oval(0.4, 0.32, 7), 0.1, L, tex="skin", c2=L2)
        for k in (-1, 0, 1):
            spike(m, (s * 1.74 + k * 0.44, 0.7, 1.82), (k * 0.1, 1, -0.45), 0.17, 0.52, TOOTH, sides=5)
        m.piece("Leg" + side, joint=(s * 0.5, 0, 2))
        pants(m, s, P, tex="fur", c2=P2)
        loft(m, [(0.65, 0.92, 0.0, 0, 0.2, 0.3), (0.65, 0.88, 0.4, 0, 0.2, 0.26), (0.58, 0.62, 0.85, -s * 0.07, 0)], P, cx=s * 0.64, flat=-s, notch=True, cut=0.12, tex="fur", c2=P2)
        loft(m, [(0.7, 0.72, 0.84), (0.57, 0.6, 1.2, -s * 0.1, 0)], L, cx=s * 0.66, flat=-s, cut=0.18, tex="fur", c2=L2)
        for k in (-1, 0, 1):
            spike(m, (s * 0.64 + k * 0.38, 1.02, 0.2), (0, 1, -0.12), 0.17, 0.42, TOOTH, sides=5)

    both(limb)


# ------------------------------------------------------------------ build wrapper
def _wrap(fn, turn=0, count=False, swing=0, skin=False):
    def build(m):
        fn(m)
        for pn, p in m.pieces.items():
            for i, q in enumerate(p["parts"]):
                # the kit's normal repair leaves a few closed shapes inside out (dark bake, invisible in the game)
                bm = bmesh.new()
                bm.from_mesh(q["ob"].data)
                if bm.calc_volume(signed=True) < 0:
                    bmesh.ops.reverse_faces(bm, faces=bm.faces)
                    bm.to_mesh(q["ob"].data)
                    if count:
                        print(f"KIT  turned {pn} part {i} ({q['tex']}) right side out")
                bm.free()
            if count:
                print(f"KIT  {pn}: " + " ".join(f"{q['tex']}{'*' if q['soft'] else ''}{sum(len(f.vertices) - 2 for f in q['ob'].data.polygons)}" for q in p["parts"]))
            sign = {"ArmL": 1, "ArmR": -1, "LegL": -1, "LegR": 1}.get(pn)
            if swing and sign:
                at = Matrix.Translation(p["joint"])
                M = at @ Matrix.Rotation(rad(swing * sign), 4, "X") @ at.inverted()
                for ob in [q["ob"] for q in p["parts"]] + [m.ghosts[{"LegL": 2, "LegR": 3, "ArmL": 4, "ArmR": 5}[pn]]]:
                    ob.data.transform(M)
            if turn:
                R = Matrix.Rotation(rad(turn), 4, "Z")
                for q in p["parts"]:
                    q["ob"].data.transform(R)
                    if q["eye"]:
                        q["eye"]["c"], q["eye"]["d"] = R @ q["eye"]["c"], R @ q["eye"]["d"]
        for g in m.ghosts:
            if turn:
                g.data.transform(Matrix.Rotation(rad(turn), 4, "Z"))
            if skin:
                a = g.data.attributes.new("Col", "FLOAT_COLOR", "POINT")
                for d in a.data:
                    d.color = (0, 1, 0, 1)

    return build


angle = float(sys.argv[sys.argv.index("--turn") + 1]) if "--turn" in sys.argv else 0
step = float(sys.argv[sys.argv.index("--swing") + 1]) if "--swing" in sys.argv else 0
if angle or step or "--skin" in sys.argv:
    S.dir = os.environ["HEROES_TMP"]
S.defs = [(n, _wrap(f, angle, "--count" in sys.argv, step, "--skin" in sys.argv), t, r) for n, f, t, r in S.defs]

S.run()
