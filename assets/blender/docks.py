"""Frostbite Docks: ice, snow, rust, rope and wood. The floor is pale teal ice, so everything carries
deep blue shadows and a warm accent."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from kit import INK, shade
from mathutils import Euler, Vector

S = kit.Set("docks")

SNOW, SNOW2 = "#C4D8FF", "#4668E0"
RUST, RUST2 = "#E8702A", "#9A2F2C"
ROPE, ROPE2 = "#FFCB3D", "#C9702A"
RED, RED2 = "#F0353F", "#9A1446"
MAW = "#3A1050"


# ---------------------------------------------------------------- helpers
def aim(d):
    """Euler degrees that point a shape's Z axis along d."""
    return tuple(math.degrees(a) for a in Vector(d).normalized().to_track_quat("Z", "Y").to_euler())


def hull(m, pts, color, **kw):
    """Faceted solid around a cloud of points: ice chunks, beaks, blades."""
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    r = bmesh.ops.convex_hull(bm, input=list(bm.verts))
    junk = {v for v in r["geom_interior"] + r["geom_unused"] if isinstance(v, bmesh.types.BMVert)}
    if junk:
        bmesh.ops.delete(bm, geom=list(junk), context="VERTS")
    kw.setdefault("smooth", False)
    kw.setdefault("tex", "crystal")
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def snowcap(m, pts, axis, top, mid, hem, color, n=10, gap=0.09, **kw):
    """Snow draped over the hull of pts: every rim point sits just outside the ice, hem = (low, high) drips."""
    bm = bmesh.new()
    bmesh.ops.convex_hull(bm, input=[bm.verts.new(p) for p in pts])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    walls = [(f.normal.copy(), f.verts[0].co.copy()) for f in bm.faces]
    bm.free()

    def out(a, z):
        c, d = Vector((*axis, z)), Vector((math.cos(a), math.sin(a), 0))
        return c + d * (min(w.dot(p - c) / w.dot(d) for w, p in walls if w.dot(d) > 1e-3) + gap)

    bm = bmesh.new()
    rows = [[bm.verts.new(out(2 * math.pi * i / n, z if k else hem[i % 2])) for i in range(n)] for k, z in enumerate((0, mid))]
    tip = bm.verts.new((*axis, top))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((rows[0][i], rows[0][j], rows[1][j], rows[1][i]))
        bm.faces.new((rows[1][i], rows[1][j], tip))
    bm.faces.new([bm.verts.new(v.co) for v in rows[0]])  # own corners, so the rim is not shaded like an underside
    m._add(bm, (0, 0, 0), (0, 0, 0), color, tex="skin", **kw)


def glint(m, pts, outline, color, lift=0.03):
    """Pale streak lying on the front of the hull of pts, outline = (x, z) corners seen from the front."""
    bm = bmesh.new()
    bmesh.ops.convex_hull(bm, input=[bm.verts.new(p) for p in pts])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    walls = [(f.normal.copy(), f.verts[0].co.copy()) for f in bm.faces if f.normal.y > 0.1]
    bm.free()
    out = []
    for x, z in outline:
        y, n = min(((w.dot(p) - w.x * x - w.z * z) / w.y, tuple(w)) for w, p in walls)
        out += [Vector((x, y, z)) + Vector(n) * lift, Vector((x, y, z)) - Vector(n) * 0.06]
    hull(m, out, color, tex="glow")


def shard(m, a, b, w, t, color, up=(0, 0, 1), mid=0.38, **kw):
    """Flat faceted blade of ice from a to b, w = half width, t = half thickness (8 tris)."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    side = d.cross(Vector(up)).normalized()
    n = side.cross(d).normalized()
    p = a + (b - a) * mid
    hull(m, [a, b, p + side * w, p - side * w, p + n * t, p - n * t], color, **kw)


def flat(m, loc, pts, thick, color, tilt=(0, 0, 0), **kw):
    """Plate lying down: pts are (x, y) seen from above."""
    m.plate(loc, [(x, -y) for x, y in pts], thick, color, rot=(90 + tilt[0], tilt[1], tilt[2]), **kw)


def widen(pts, w):
    """Outline (clockwise) pushed outwards by w, for a dark rim around a cut-out."""
    out = []
    for i, b in enumerate(pts):
        a, b, c = Vector(pts[i - 1]), Vector(b), Vector(pts[(i + 1) % len(pts)])
        n1, n2 = (Vector((-d.y, d.x)).normalized() for d in (b - a, c - b))
        k = (n1 + n2).normalized()
        out.append(tuple(b + k * min(w / max(k.dot(n1), 0.1), w * 2.6)))
    return out


def banded(m, loc, r, thick, c1, c2, rot=(0, 0, 0), n=8, segs=2, ring=6, **kw):
    """Ring made of alternating coloured arcs (life ring)."""
    for k in range(n):
        bm = bmesh.new()
        rows = []
        for i in range(segs + 1):
            a = 2 * math.pi * (k + i / segs) / n
            rows.append([bm.verts.new(((r + thick * math.cos(2 * math.pi * j / ring)) * math.cos(a), (r + thick * math.cos(2 * math.pi * j / ring)) * math.sin(a), thick * math.sin(2 * math.pi * j / ring))) for j in range(ring)])
        for x, y in zip(rows, rows[1:]):
            for j in range(ring):
                bm.faces.new((x[j], y[j], y[(j + 1) % ring], x[(j + 1) % ring]))
        bm.faces.new(rows[0])
        bm.faces.new(rows[-1])
        m._add(bm, loc, rot, c1 if k % 2 else c2, **kw)


def side(s):
    return "L" if s < 0 else "R"


# ---------------------------------------------------------------- regulars
@S.model(tris=1100)
def Chilly(m):
    m.piece("Body", joint=(0, 0, 0.8))
    m.ball((0, 0, 1.05), (1.2, 1.1, 0.95), "#7DA2FF", tex="skin", c2="#2F48C8", ts=0.7, soft="b")
    m.ball((0, 0.1, 2.55), (1.08, 1.0, 0.98), "#B4CCFF", tex="skin", c2="#3E5FE0", ts=0.7, soft="b")
    # scarf dips at the front to leave the mouth clear, its end hangs from a knot flat against the belly
    m.torus((0, 0.05, 1.52), 0.84, 0.27, RED, rot=(-14, 0, 0), sides=12, ring=5, tex="stripes", c2="#FFD9C0", ts=1.6)
    m.ball((0.38, 1.05, 1.4), 0.26, RED, detail=1, tex="cloth", c2=RED2)
    m.box((0.42, 1.0, 0.98), (0.62, 0.24, 0.85), RED, rot=(-16, 0, -22), bevel=0.05, taper=(0.6, 1), tex="stripes", c2="#FFD9C0", ts=2.6)
    # upside-down rusty bucket
    m.lathe((0.12, -0.42, 3.2), [(0.88, 0), (0.93, 0.1), (0.84, 0.18), (0.62, 0.95), (0.54, 1.0)], RUST, rot=(26, 14, 0), sides=10, tex="metal", c2=RUST2)
    m.lathe((0.12, -0.42, 3.2), [(0.79, 0.3), (0.83, 0.32), (0.77, 0.52), (0.72, 0.52)], "#FFD24A", rot=(26, 14, 0), sides=10, tex="metal", c2=RUST2)
    # mismatched lumps of coal, the carrot knocked sideways so it never hides the mouth
    m.eye((-0.42, 0.74, 3.06), 0.48, white="#2A2440", iris="#FF9A1E", size=0.55)
    m.eye((0.46, 0.84, 2.98), 0.32, white="#2A2440", iris="#FF9A1E", size=0.55)
    # twig brows, inner ends low: grumpy
    for c, q, k in (((-0.42, 0.74, 3.06), 0.52, 1), ((0.46, 0.84, 2.98), 0.36, -1)):
        m.tube([Vector(c) + Vector((k * x, y, z)).normalized() * q * f for x, y, z, f in ((0.68, 0.48, 0.5, 1.13), (0, 0.16, 0.98, 1), (-0.65, -0.18, 1, 1.25))], [0.11, 0.12, 0.07], "#9A5A2C", sides=5, curve=False, tex="wood", c2="#4E2440")
    nose = Vector((0.75, 0.62, 0.12)).normalized()
    m.cone(Vector((0.08, 0.95, 2.7)) + nose * 0.42, 0.23, 1.05, "#FF8A1E", rot=aim(nose), sides=7, tex="shell", c2="#D9431E", ts=1.5)
    m.ball((-0.2, 0.98, 2.26), (0.6, 0.27, 0.27), MAW, detail=1, tex="glow")
    for x, y, h in ((-0.52, 1.11, 0.34), (-0.2, 1.14, 0.42), (0.12, 1.08, 0.3)):
        m.tooth((x, y, 2.22 + h / 2), 0.14, h, down=False)
    for s in (-1, 1):
        m.piece("Arm" + side(s), joint=(s * 0.95, 0.05, 1.6))
        m.tube([(s * 0.9, 0.05, 1.55), (s * 1.6, 0.35, 1.85), (s * 2.1, 0.7, 2.55)], [0.2, 0.18, 0.12], "#9A5A2C", sides=5, curve=False, tex="wood", c2="#4E2440")
        m.tube([(s * 1.72, 0.42, 2.0), (s * 2.35, 0.75, 2.05)], [0.14, 0.09], "#9A5A2C", sides=5, tex="wood", c2="#4E2440")
        m.tube([(s * 1.78, 0.47, 2.1), (s * 1.62, 0.8, 2.6)], [0.14, 0.09], "#9A5A2C", sides=5, tex="wood", c2="#4E2440")
        m.piece("Leg" + side(s), joint=(s * 0.55, 0, 0.6))
        m.ball((s * 0.58, 0.28, 0.32), (0.46, 0.64, 0.34), "#A8562A", tex="skin", c2="#5A1E3A", soft="l")
        m.ball((s * 0.55, 0, 0.55), (0.36, 0.36, 0.4), "#A8562A", tex="skin", c2="#5A1E3A", soft="l")


@S.model(tris=1100)
def Skidder(m):
    n, n2 = "#2F55D0", "#1A1F78"
    m.piece("Body", joint=(0, -0.2, 0.9))
    m.ball((0, -0.3, 1.0), (1.2, 1.75, 0.95), n, tex="fur", c2=n2, soft="b")
    m.ball((0, 0.1, 0.74), (1.16, 1.62, 0.78), "#F4F6FF", tex="skin", c2="#8FA8FF", soft="b")
    m.ball((0, -0.5, 1.2), (0.34, 1.5, 0.96), "#FFC928", tex="plain", soft="b")
    m.ball((0, 1.15, 1.75), (0.95, 0.9, 0.88), n, tex="fur", c2=n2, soft="b")
    m.ball((0, 1.55, 1.66), (0.84, 0.68, 0.68), "#F4F6FF", tex="skin", c2="#8FA8FF", soft="b")
    m.cone((0, -2.1, 1.25), 0.4, 0.9, n, rot=(62, 0, 0), sides=6, tex="fur", c2=n2, soft="b")
    d = Vector((0, 1, 0.8)).normalized()
    for s in (-1, 1):
        e = Vector((s * 0.45, 1.72, 2.12))
        m.eye(e, 0.42, look=d, iris="#19B5E8")
        m.torus(e + d * 0.1, 0.44, 0.12, "#FF6A1E", rot=aim(d), sides=12, ring=5, tex="metal", c2="#B02A2A")
        shard(m, (s * 0.3, 1.3, 2.3), (s * 1.75, 0.35, 2.85), 0.22, 0.12, "#FFC928", tex="feather", c2="#F07A1E")
        shard(m, (s * 0.25, 1.15, 2.3), (s * 1.2, -0.2, 3.1), 0.2, 0.12, "#FFC928", tex="feather", c2="#F07A1E")
    m.tube([(-0.82, 1.75, 2.12), (-0.93, 1.1, 2.14), (0, 0.3, 2.3), (0.93, 1.1, 2.14), (0.82, 1.75, 2.12)], 0.13, "#C23A22", sides=4)
    hull(m, [(-0.42, 2.0, 1.72), (0.42, 2.0, 1.72), (-0.36, 2.0, 1.95), (0.36, 2.0, 1.95), (0, 2.1, 2.05), (0.12, 2.95, 1.85), (-0.12, 2.95, 1.85), (0, 2.95, 1.7)], "#FF9A1E", tex="shell", c2="#E04A1E")
    m.piece("Jaw", joint=(0, 1.95, 1.6))
    hull(m, [(-0.38, 1.9, 1.6), (0.38, 1.9, 1.6), (-0.3, 1.9, 1.35), (0.3, 1.9, 1.35), (0.1, 2.7, 1.42), (-0.1, 2.7, 1.42), (0, 2.6, 1.3)], "#F0701E", tex="shell", c2="#B02A2A")
    m.ball((0, 2.15, 1.55), (0.24, 0.36, 0.1), "#FF5A7A", detail=1)
    for s in (-1, 1):
        m.piece("Arm" + side(s), joint=(s * 1.0, 0.35, 1.15))
        m.ball((s * 1.75, 0.0, 1.05), (1.05, 0.46, 0.17), n, rot=(0, -s * 8, -s * 24), tex="fur", c2=n2, soft="a")
        m.piece("Tail", joint=(0, -1.45, 0.85))
        flat(m, (s * 0.6, -1.5, 0.75), [(s * x, y) for x, y in ((-0.2, 0.2), (0.2, 0.2), (0.55, -0.75), (0.3, -0.68), (0.12, -0.95), (-0.08, -0.68), (-0.38, -0.8))], 0.22, "#FF8A1E", tilt=(-14, 0, s * 10), tex="skin", c2="#C93A1E")


@S.model(tris=1100)
def Snowbrute(m):
    f, f2, k, k2 = "#C9B4FF", "#6A3FD8", "#3F78F5", "#2A2FB0"
    m.piece("Body", joint=(0, 0, 0.8))
    m.ball((0, 0, 1.8), (1.42, 1.25, 1.35), f, tex="fur", c2=f2, soft="b")
    m.ball((0, 0.82, 2.0), (0.98, 0.62, 0.76), k, tex="skin", c2=k2, soft="b")
    # mohawk leans back, so it breaks the outline from the high camera too
    for x, y, z, rx, ry, h in ((0, -0.8, 2.95, 42, 0, 1.3), (-0.5, -0.75, 2.8, 42, -26, 1.1), (0.5, -0.75, 2.8, 42, 26, 1.1), (-1.2, 0.5, 1.5, -30, -115, 0.7), (1.2, 0.5, 1.5, -30, 115, 0.7), (0, -1.2, 1.6, 115, 0, 0.8)):
        m.cone((x, y, z), 0.42, h, f, rot=(rx, ry, 0), sides=8, tex="fur", c2=f2, soft="b")
    for s in (-1, 1):
        m.eye((s * 0.4, 1.16, 2.38), 0.4, iris="#FFB01E", lid=f, lid_open=0.75, angry=True)
        m.tube([(s * 0.6, 0.0, 2.45), (s * 1.55, -0.35, 2.95), (s * 2.0, -1.0, 3.5)], [0.32, 0.24, 0.0], "#FFD79A", sides=6, tex="shell", c2="#D9622A")
    m.ball((0, 1.3, 1.5), (0.78, 0.42, 0.22), k, tex="skin", c2=k2, soft="b")
    m.ball((0, 1.3, 1.78), (0.68, 0.28, 0.26), MAW, detail=1, tex="glow")
    for x, h in ((-0.48, 0.5), (-0.17, 0.28), (0.15, 0.28), (0.46, 0.5)):
        m.tooth((x, 1.58, 1.74), 0.13, h, down=False)
    for s in (-1, 1):
        m.piece("Arm" + side(s), joint=(s * 1.15, 0.1, 2.25))
        m.tube([(s * 1.1, 0.1, 2.25), (s * 1.95, 0.35, 1.9), (s * 2.1, 0.75, 1.15)], [0.42, 0.42, 0.5], f, tex="fur", c2=f2, soft="a")
        m.ball((s * 2.1, 0.95, 0.72), (0.66, 0.66, 0.5), k, tex="skin", c2=k2, soft="a")
        for q in (-1, 0, 1):
            m.ball((s * 2.1 + q * 0.42, 1.45, 0.55), (0.25, 0.36, 0.28), k, tex="skin", c2=k2, soft="a")
            m.cone((s * 2.1 + q * 0.44, 1.85, 0.42), 0.14, 0.4, "#FFE7B8", rot=(-108, 0, 0), sides=5, tex="bone")
        m.piece("Leg" + side(s), joint=(s * 0.6, 0, 0.8))
        m.ball((s * 0.62, 0.3, 0.32), (0.5, 0.7, 0.34), k, tex="skin", c2=k2, soft="l")
        m.ball((s * 0.6, 0, 0.75), (0.46, 0.46, 0.45), f, tex="fur", c2=f2, soft="l")


@S.model(tris=1100)
def Frostfly(m):
    o, o2, c, c3 = "#FF8230", "#E0452E", "#FFF4E2", "#F7B77E"
    m.piece("Body", joint=(0, 0, 2.1))
    m.ball((0, -0.1, 2.15), (0.85, 0.85, 0.8), o, tex="fur", ts=1.5, c2=o2, soft="b")
    m.ball((0, 0.32, 2.17), (1.12, 0.52, 0.95), c, tex="fur", ts=1.5, c2=c3, soft="b")
    m.ball((0, 0.8, 2.4), (0.8, 0.66, 0.68), o, tex="fur", ts=1.5, c2=o2, soft="b")
    m.tube([(0, -0.4, 2.05), (0, -1.2, 1.8), (0, -2.0, 1.95)], [0.66, 0.58, 0.14], o, tex="stripes", c2=c, ts=2.2, soft="b")
    for s in (-1, 1):
        m.eye((s * 0.48, 1.16, 2.7), 0.48, iris="#D9258A", size=0.72)
        shard(m, (s * 0.25, 0.75, 2.85), (s * 1.0, 1.15, 3.95), 0.24, 0.1, "#FFC928", up=(0, 1, 0.4), mid=0.6, tex="leaf", c2="#E0701E")
        m.cone((s * 0.24, 1.7, 2.12), 0.13, 0.44, "#FFF3D2", rot=(170, 0, 0), sides=5, tex="bone")
        for y in (0.45, -0.1):
            m.tube([(s * 0.45, y, 1.6), (s * 0.75, y + 0.1, 1.25), (s * 0.6, y + 0.3, 0.9)], [0.15, 0.13, 0.09], o2, sides=5, curve=False)
    m.ball((0, 1.42, 2.18), (0.5, 0.28, 0.24), MAW, detail=1, tex="glow")
    b, b2 = "#3A6BFF", "#1D1FA8"
    for s in (-1, 1):
        m.piece("Wing" + side(s), joint=(s * 0.5, -0.05, 2.45))
        root = (s * 0.35, -0.05, 2.4)
        for x, y, z, w, col in ((2.75, 1.45, 3.2, 0.5, b), (3.45, 0.45, 3.25, 0.58, "#5A8CFF"), (3.1, -0.85, 3.05, 0.56, b), (2.2, -1.75, 2.6, 0.5, "#8A5CFF"), (1.25, -2.3, 2.3, 0.4, "#6A48E8")):
            shard(m, root, (s * x, y, z), w, 0.14, col, mid=0.62, c2=b2, ts=2.2)
        for x, y, z in ((2.1, 0.23, 3.02), (1.85, -0.5, 2.92)):
            m.ball((s * x, y, z), (0.24, 0.17, 0.07), "#9FF4FF", detail=1, tex="glow", rot=(0, -s * 16, 0))


@S.model(tris=1100)
def Icicler(m):
    b, b2, l = "#4478FF", "#2420B0", "#6FA8FF"
    m.piece("Body", joint=(0, 0, 0))
    m.ball((0, 0, 0.22), (1.35, 1.25, 0.36), SNOW, tex="skin", c2=SNOW2, ts=0.7, soft="b")
    for a, q in ((35, 0.5), (110, 0.45), (170, 0.55), (250, 0.5), (315, 0.45)):
        m.ball((math.cos(math.radians(a)) * 1.2, math.sin(math.radians(a)) * 1.15, 0.2), (q, q, 0.27), SNOW, tex="skin", c2=SNOW2, ts=0.7, soft="b")
    m.crystal((0, -0.5, 0.1), 1.0, 4.35, b, c2=b2, sides=7)
    # front crystal, cut with one facet for the mouth and one tilted at the camera for the eyes
    hull(m, [(s * x, y, z) for s in (-1, 1) for x, y, z in ((0.62, 1.12, 0.1), (0.9, 0.5, 0.1), (0.72, 1.5, 0.85), (1.08, 0.7, 0.85), (0.98, 1.2, 1.68), (1.16, 0.55, 1.68), (0.8, 0.6, 2.6), (0.8, 0.1, 2.5), (0, 0.34, 3.0), (0.9, -0.2, 0.1))], l, c2=b)
    for a, t, q, h, col in ((165, 26, 0.55, 2.5, b), (15, 28, 0.5, 2.2, "#7A5CFF"), (205, 20, 0.62, 3.3, "#7A5CFF"), (-25, 22, 0.6, 3.1, b), (248, 26, 0.55, 2.7, b), (292, 28, 0.5, 2.3, "#7A5CFF")):
        a, t = math.radians(a), math.radians(t)
        d = Vector((math.sin(t) * math.cos(a), math.sin(t) * math.sin(a), math.cos(t)))
        p = Vector((math.cos(a) * 0.62, math.sin(a) * 0.6, 0.12))
        m.crystal(p, q, h, col, c2=b2, rot=aim(d), sides=6)
        if h == 3.1:
            c = p + d * h * 0.74
            m.lathe(c, [(0.56, 0), (0.55, 0.4), (0.34, 0.76), (0, 0.9)], "#FFB31E", rot=aim(d), sides=9, tex="stripes", c2=RED, ts=1.7)
            m.torus(c, 0.52, 0.16, RED, rot=aim(d), sides=9, ring=5, tex="cloth", c2=RED2)
            m.ball(c + d * 0.98, 0.25, "#FFF3D8", detail=1, tex="fur", c2="#F0A050")
    # light shines out of cuts in the ice, inner eye corners low
    zig = [(-0.62, 0.22), (-0.36, 0.05), (-0.17, 0.21), (0, 0.02), (0.17, 0.21), (0.36, 0.05), (0.62, 0.22), (0.36, -0.17), (0.17, 0), (0, -0.21), (-0.17, 0), (-0.36, -0.17)]
    dia = [(-0.42, 0), (-0.08, 0.18), (0.42, 0), (-0.08, -0.18)]
    for (x, y, z), tilt, roll, cut in (((-0.44, 0.93, 2.09), 33, -24, dia), ((0.44, 0.93, 2.09), 33, 24, [(-u, v) for u, v in dia][::-1]), ((0, 1.36, 1.24), 20, 0, zig)):
        c, q = math.cos(math.radians(roll)), math.sin(math.radians(roll))
        cut = [(u * c - v * q, u * q + v * c) for u, v in cut]
        m.plate((x, y, z), widen(cut, 0.075), 0.12, "#241468", rot=(tilt, 0, 0), tex="glow")
        m.plate((x, y, z), cut, 0.2, "#FFE94A", rot=(tilt, 0, 0), tex="glow")
    for s in (-1, 1):
        m.piece("Arm" + side(s), joint=(s * 0.85, 0.4, 1.1))
        shard(m, (s * 0.7, 0.3, 1.0), (s * 1.75, 1.0, 1.5), 0.26, 0.24, l, c2=b2, mid=0.6)
        for x, y, z in ((2.25, 1.2, 1.95), (2.1, 1.65, 1.6), (1.65, 1.75, 1.65)):
            shard(m, (s * 1.5, 0.85, 1.36), (s * x, y, z), 0.15, 0.13, "#9FE4FF", c2=b, mid=0.45)


@S.model(tris=1100)
def Crabberg(m):
    r, r2 = "#FF5630", "#B01A4A"
    m.piece("Body", joint=(0, 0.3, 0.9))
    m.ball((0, 0.6, 1.05), (1.2, 0.9, 0.68), r, tex="spots", c2=r2, ts=1.5, soft="b")
    for s in (-1, 1):
        # stalks splay out in a V, or the eyes would cover them from the high camera
        m.tube([(s * 0.3, 1.0, 1.35), (s * 0.72, 1.12, 1.85), (s * 1.12, 1.2, 2.3)], [0.27, 0.2, 0.2], r, sides=6, curve=False, tex="shell", c2=r2)
        m.eye((s * 1.2, 1.28, 2.52), 0.46, look=(-s * 0.45, 1, 0.75), iris="#2FA84A", size=0.42)
    m.ball((0, 1.38, 1.22), (0.6, 0.22, 0.25), MAW, detail=1, tex="glow")
    m.teeth((0, 1.56, 1.38), 0.84, 5, 0.26)
    # the iceberg it moved into
    deep, ice, cap = "#2A58E8", "#4A7CFF", "#DCE8FF"
    hull(m, [(-1.3, 0.1, 0.75), (1.3, 0.1, 0.75), (1.75, -0.8, 1.0), (1.0, -1.9, 0.75), (-1.1, -1.9, 0.8), (-1.8, -0.9, 1.0), (-1.55, 0.1, 1.7), (1.45, 0.2, 1.6), (1.9, -0.9, 1.75), (1.0, -2.0, 1.7), (-1.1, -1.9, 1.75), (-1.9, -0.9, 1.7)], deep, c2="#1A1C90")
    big = [(-1.5, 0.04, 1.6), (1.4, 0.12, 1.5), (1.82, -0.9, 1.6), (0.95, -1.92, 1.6), (-1.05, -1.83, 1.6), (-1.82, -0.9, 1.6), (-0.9, -0.4, 3.3), (0.1, -0.35, 3.2), (0.2, -1.1, 3.3), (-0.8, -1.2, 3.2), (-0.4, -0.7, 4.2)]
    small = [(0.1, 0.1, 1.6), (1.82, -0.5, 1.6), (1.7, -1.35, 1.6), (0.7, -1.95, 1.6), (-0.4, -1.8, 1.6), (1.0, -0.8, 3.15)]
    hull(m, big, ice, c2=deep)
    hull(m, small, ice, c2=deep)
    # light glancing off the big front facet
    for x0, z0, x1, z1, w in ((0.72, 1.74, 0.23, 2.62, 0.4), (0.18, 1.74, -0.31, 2.62, 0.2), (-0.62, 1.78, -0.9, 2.32, 0.27)):
        glint(m, big, [(x0, z0), (x0 - w, z0 + w * 0.25), (x1 - w, z1), (x1, z1 - w * 0.25)], "#C4D8FF")
    snowcap(m, big, (-0.38, -0.75), 4.36, 3.5, (2.75, 3.15), cap, c2="#86A6FF")
    snowcap(m, small, (1.0, -0.8), 3.36, 2.8, (2.1, 2.45), cap, c2="#86A6FF")
    for s in (-1, 1):
        m.piece("Arm" + side(s), joint=(s * 0.95, 0.9, 1.05))
        m.tube([(s * 0.9, 0.85, 1.0), (s * 1.7, 1.15, 0.95), (s * 1.8, 1.75, 1.15)], [0.26, 0.26, 0.4], r, soft="a", tex="spots", c2=r2, ts=1.5)
        m.ball((s * 1.8, 1.95, 1.2), (0.55, 0.52, 0.42), r, soft="a", tex="spots", c2=r2, ts=1.5)
        m.tube([(s * 2.05, 2.15, 1.3), (s * 2.25, 2.65, 1.45), (s * 1.8, 3.15, 1.5)], [0.36, 0.28, 0.02], r, soft="a", tex="spots", c2=r2, ts=1.5)
        m.tube([(s * 1.5, 2.15, 1.3), (s * 1.25, 2.55, 1.4), (s * 1.5, 2.95, 1.45)], [0.28, 0.2, 0.02], "#FFB08A", soft="a", tex="plain")
        m.piece("Leg" + side(s), joint=(s * 0.85, 0.3, 0.9))
        for y0, y1, x in ((0.55, 0.95, 1.95), (0.15, 0.1, 2.2), (-0.3, -0.75, 2.1)):
            m.tube([(s * 0.8, y0, 0.85), (s * x * 0.8, (y0 + y1) / 2, 0.98), (s * x, y1, 0.0)], [0.2, 0.2, 0.06], r, sides=5, curve=False, tex="shell", c2=r2)


@S.model(tris=1100)
def Sharkle(m):
    b, b2, w, w2 = "#2E86D9", "#1B2C94", "#FFF0E0", "#F0A48C"
    m.piece("Body", joint=(0, 0, 0.9))
    m.ball((0, -0.1, 1.7), (1.1, 1.0, 1.3), b, tex="skin", c2=b2, soft="b")
    m.ball((0, 0.28, 1.5), (0.92, 0.82, 1.05), w, tex="skin", c2=w2, soft="b")
    m.ball((0, 0.35, 2.95), (1.12, 1.15, 0.62), b, rot=(14, 0, 0), tex="skin", c2=b2, soft="b")
    m.cone((0, 1.45, 3.3), 0.62, 1.1, b, rot=(-72, 0, 0), sides=10, tex="skin", c2=b2, soft="b")
    hull(m, [(-0.15, 0.1, 3.0), (0.15, 0.1, 3.0), (-0.14, -0.95, 2.3), (0.14, -0.95, 2.3), (0, -1.0, 4.35), (0, -0.7, 4.3), (0, -1.25, 3.2)], b, tex="skin", c2=b2)
    m.ball((0, 0.72, 2.28), (0.86, 0.7, 0.48), MAW, detail=2, tex="glow")
    for x, y in ((-0.75, 0.95), (-0.48, 1.28), (-0.17, 1.46), (0.17, 1.46), (0.48, 1.28), (0.75, 0.95)):
        m.tooth((x, y, 2.6), 0.15, 0.42)
    for s in (-1, 1):
        m.eye((s * 0.66, 0.98, 3.42), 0.4, iris="#FFC21A", lid=b2, angry=True, lid_open=0.65)
        shard(m, (s * 0.8, 0.0, 2.1), (s * 2.0, -0.55, 1.75), 0.42, 0.14, b, tex="skin", c2=b2, mid=0.3)
        for k in (0, 1, 2):
            m.box((s * (0.98 - k * 0.03), 0.1 - k * 0.24, 2.3), (0.12, 0.09, 0.42), b2, rot=(-14, -s * 16, 0), bevel=0)
    banded(m, (0, 0.04, 1.18), 1.12, 0.32, "#F2F4FF", RED, rot=(9, 0, 0), n=8, segs=2, ring=6, tex="skin")
    m.piece("Jaw", joint=(0, 0.35, 2.05))
    m.ball((0, 0.95, 1.95), (0.92, 0.82, 0.3), w, tex="skin", c2=w2, soft="j")
    m.ball((0, 1.12, 2.16), (0.5, 0.5, 0.14), "#FF6B8A", detail=1)
    for x, y in ((-0.72, 1.3), (-0.4, 1.58), (0, 1.7), (0.4, 1.58), (0.72, 1.3)):
        m.tooth((x, y, 2.28), 0.14, 0.38, down=False)
    for s in (-1, 1):
        m.piece("Leg" + side(s), joint=(s * 0.5, 0, 0.9))
        hull(m, [(s * 0.2, -0.3, 0.95), (s * 0.95, -0.3, 0.95), (s * 0.25, 0.35, 0.95), (s * 0.9, 0.35, 0.95), (s * 0.15, 0.75, 0), (s * 0.45, 1.15, 0), (s * 1.15, 1.05, 0), (s * 1.45, 0.45, 0), (s * 0.3, -0.45, 0), (s * 1.0, -0.4, 0), (s * 0.45, 1.1, 0.16), (s * 1.1, 1.0, 0.16)], b, tex="skin", c2=b2)
    m.piece("Tail", joint=(0, -0.75, 1.3))
    m.tube([(0, -0.6, 1.35), (0, -1.45, 1.2), (0, -2.1, 1.55)], [0.62, 0.36, 0.2], b, tex="skin", c2=b2, soft="t")
    shard(m, (0, -1.9, 1.4), (0, -2.95, 2.95), 0.42, 0.15, b, up=(1, 0, 0), mid=0.35, tex="skin", c2=b2)
    shard(m, (0, -1.9, 1.55), (0, -2.85, 0.75), 0.3, 0.14, b, up=(1, 0, 0), mid=0.35, tex="skin", c2=b2)


@S.model(tris=1100)
def Barnaclunk(m):
    w, w2, t, t2 = "#C9803A", "#6B2C3A", "#E8489A", "#6A1F9E"
    m.piece("Body", joint=(0, 0, 0.7))
    m.lathe((0, 0, 0), [(0.95, 0.5), (1.18, 0.95), (1.3, 1.55), (1.2, 2.2), (1.05, 2.65), (0.88, 2.68), (0.86, 2.4)], w, sides=10, tex="wood", c2=w2, ts=1.3)
    for z, q in ((0.92, 1.21), (2.2, 1.24)):
        m.lathe((0, 0, z), [(q - 0.12, -0.17), (q + 0.07, -0.13), (q + 0.07, 0.13), (q - 0.12, 0.17)], "#5E6FA8", sides=10, tex="metal", c2=RUST, smooth=False)
    m.cyl((0, 0, 2.42), 0.92, 0.1, MAW, sides=8, bevel=0, tex="glow")
    # lid flopped open behind the eyes
    m.cyl((0, -1.35, 3.42), 1.02, 0.24, w, rot=(114, 0, 0), sides=10, bevel=0, smooth=False, tex="wood", c2=w2, ts=1.3)
    m.box((0, -1.22, 3.42), (0.34, 1.7, 0.16), "#5E6FA8", rot=(114, 0, 0), bevel=0, tex="metal", c2=RUST)
    for s in (-1, 1):
        m.eye((s * 0.42, 0.42, 2.85), 0.45, iris="#27B56A", lid=t2, lid_open=0.8, angry=True)
    m.ball((0, 1.2, 1.62), (0.7, 0.22, 0.36), MAW, detail=1, tex="glow")
    m.teeth((0, 1.4, 1.86), 1.0, 5, 0.36, color="#FFE3B0")
    m.teeth((0, 1.4, 1.34), 0.7, 3, 0.3, down=False, color="#FFE3B0")
    for a, z, q in ((38, 1.32, 1.3), (22, 1.72, 1.0), (150, 1.75, 1.2), (165, 1.35, 1.0)):
        a = math.radians(a)
        d = Vector((math.cos(a), math.sin(a), 0.3))
        m.lathe(Vector((math.cos(a) * 1.2, math.sin(a) * 1.2, z)), [(0.27 * q, 0), (0.17 * q, 0.26 * q), (0.1 * q, 0.26 * q), (0, 0.12 * q)], "#FFF1D8", rot=aim(d), sides=5, smooth=False, tex="bone", c2="#C98A8A")
    for s in (-1, 1):
        m.piece("Arm" + side(s), joint=(s * 0.75, -0.1, 2.5))
        m.tube([(s * 0.7, -0.1, 2.35), (s * 1.35, 0.1, 3.1), (s * 2.1, 0.5, 2.7), (s * 2.3, 1.05, 2.15), (s * 1.95, 1.45, 2.4)], [0.36, 0.34, 0.28, 0.2, 0.08], t, tex="spots", c2=t2, ts=1.6, soft="a")
        m.piece("Leg" + side(s), joint=(s * 0.6, 0, 0.75))
        m.tube([(s * 0.5, 0.3, 0.7), (s * 1.1, 0.75, 0.32), (s * 1.75, 1.35, 0.28), (s * 1.6, 1.75, 0.62)], [0.42, 0.34, 0.24, 0.1], t, tex="spots", c2=t2, ts=1.6, soft="l")
        m.tube([(s * 0.5, -0.3, 0.7), (s * 1.1, -0.7, 0.32), (s * 1.8, -1.1, 0.28), (s * 2.1, -0.8, 0.62)], [0.42, 0.34, 0.24, 0.1], t, tex="spots", c2=t2, ts=1.6, soft="l")


# ---------------------------------------------------------------- elites
@S.model(tris=2000)
def FrostWrecker(m):
    f, f2, k, k2 = "#EC7A34", "#A02C3A", "#8A4A5E", "#3E1E50"
    ice, ice2, iron = "#6CC4FF", "#2348D0", "#5468C8"
    m.piece("Body", joint=(0, 0, 3.0))
    m.ball((0, -0.9, 3.9), (2.35, 2.9, 2.0), f, tex="fur", ts=1.9, c2=f2, soft="b")
    m.ball((0, -0.2, 5.3), (1.7, 1.7, 1.35), f, tex="fur", ts=1.9, c2=f2, soft="b")
    for a in range(0, 360, 36):
        c, q = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.cone((c * 2.1, q * 2.5 - 0.9, 2.35), 0.75, 1.9, f2 if (a // 36) % 2 else f, rot=(180, 0, 0), sides=8, tex="fur", ts=1.9, c2=f2, soft="b")
    m.tube([(0, -3.5, 4.3), (0, -4.3, 4.0), (0, -4.6, 3.0)], [0.35, 0.22, 0.3], f2, tex="fur", ts=1.9, c2="#3A1238", soft="b")
    m.ball((0, -0.6, 6.3), (1.45, 1.3, 0.5), SNOW, tex="skin", c2=SNOW2, soft="snow")
    m.ball((0, -2.4, 5.7), (1.7, 1.4, 0.45), SNOW, rot=(26, 0, 0), tex="skin", c2=SNOW2, soft="snow")
    for x, y, z, ry in ((-1.5, -0.4, 5.75, -52), (1.5, -1.0, 5.75, 52), (-1.75, -2.3, 5.2, -46), (1.75, -2.8, 4.95, 50)):
        m.ball((x, y, z), (0.75, 0.55, 0.32), SNOW, rot=(0, ry, 0), tex="skin", c2=SNOW2, soft="snow")
    m.piece("Head", joint=(0, 1.3, 5.0))
    m.ball((0, 2.2, 5.75), (1.95, 1.7, 1.9), f, tex="fur", ts=1.9, c2=f2, soft="h")
    m.ball((0, 3.0, 4.75), (1.6, 1.1, 0.95), f, tex="fur", ts=1.9, c2=f2, soft="h")
    for x, y, z, rx, ry, h in ((0, 2.5, 7.75, -30, 0, 1.6), (-0.7, 2.1, 7.6, -16, -30, 1.5), (0.7, 2.1, 7.6, -16, 30, 1.5), (0, 1.5, 7.8, 10, 0, 1.4)):
        m.cone((x, y, z), 0.7, h, f2, rot=(rx, ry, 0), sides=8, tex="fur", ts=1.9, c2="#3A1238", soft="h")
    m.ball((0, 3.85, 4.45), (1.25, 0.45, 0.48), MAW, detail=1, tex="glow")
    for x in (-0.95, 0.95):
        m.tooth((x, 4.08, 4.42), 0.2, 0.6, down=False)
    for s in (-1, 1):
        m.ball((s * 2.6, 1.6, 5.75), (1.35, 0.3, 1.4), f, rot=(-55, s * 14, -s * 16), tex="fur", ts=1.9, c2=f2, soft="h")
        m.ball((s * 2.65, 1.85, 5.72), (0.98, 0.22, 1.0), "#FFA982", rot=(-55, s * 14, -s * 16), tex="skin", c2=f, soft="h")
        m.eye((s * 0.88, 3.55, 6.12), 0.64, iris="#2FA8FF", lid=f2, angry=True, lid_open=0.65)
        # ivory tusks sweep out around the ball and back in, frost grows from the middle so the tip stays bare
        m.tube([(s * 1.2, 3.2, 4.4), (s * 2.4, 4.3, 3.8), (s * 2.95, 5.6, 3.7), (s * 2.75, 7.0, 4.1), (s * 1.6, 8.0, 4.8)], [0.55, 0.55, 0.47, 0.33, 0.0], "#FFE6B8", sides=7, tex="bone", c2="#D08A5A")
        for a, b, w in (((2.45, 4.5, 3.9), (2.75, 4.1, 5.1), 0.26), ((2.8, 5.1, 3.9), (3.7, 5.0, 4.75), 0.25), ((2.9, 5.7, 3.85), (3.3, 6.0, 5.0), 0.23)):
            shard(m, (s * a[0], a[1], a[2] - 0.2), (s * b[0], b[1], b[2]), w, w, "#B8F0FF", c2=ice, mid=0.45)
    # trunk with a wrecking ball
    m.piece("Extra", joint=(0, 3.3, 5.0))
    m.tube([(0, 3.2, 5.45), (0, 4.3, 5.0), (0, 4.9, 3.9), (0, 5.0, 2.7)], [0.72, 0.62, 0.5, 0.44], f, tex="stripes", c2=f2, ts=2.6, soft="t")
    m.torus((0, 4.95, 2.5), 0.4, 0.17, ROPE, sides=9, ring=5, tex="metal", c2=RUST2)
    m.ball((0, 5.0, 1.35), 1.18, iron, detail=2, tex="metal", c2=RUST)
    for a in range(0, 360, 60):
        c, q = math.cos(math.radians(a + 30)), math.sin(math.radians(a + 30))
        m.cone((c * 1.28, 5.0 + q * 1.28, 1.35), 0.32, 0.55, RUST, rot=aim((c, q, 0.12)), sides=5, tex="metal", c2=RUST2, smooth=False)
        if q > -0.6:
            m.cone((c * 0.78, 5.0 + q * 0.78, 2.35), 0.28, 0.5, RUST, rot=aim((c, q, 1.3)), sides=5, tex="metal", c2=RUST2, smooth=False)
    for y, n in ((0.75, "Leg"), (-2.4, "LegB")):
        for s in (-1, 1):
            m.piece(n + side(s), joint=(s * 1.25, y, 2.7))
            m.tube([(s * 1.25, y, 2.9), (s * 1.4, y + 0.1, 1.5), (s * 1.45, y + 0.15, 0.1)], [0.95, 0.85, 0.95], f, tex="fur", ts=1.9, c2=f2, soft="l")
            m.ball((s * 1.45, y + 0.35, 0.32), (0.98, 1.0, 0.36), k, tex="skin", c2=k2, soft="l")
            for q in (-0.5, 0, 0.5):
                m.ball((s * 1.45 + q * 1.1, y + 1.22 - abs(q) * 0.35, 0.28), (0.26, 0.2, 0.26), "#FFE6B8", tex="plain", soft="l")


@S.model(tris=2000)
def Anchorfin(m):
    b, b2, w, w2 = "#8A5CF0", "#3A2098", "#FFE2D0", "#E88A9A"
    m.piece("Body", joint=(0, 0, 2.2))
    m.ball((0, -0.4, 4.3), (2.2, 1.75, 1.75), b, tex="skin", c2=b2, soft="b")
    m.ball((0, 0, 2.6), (1.5, 1.3, 1.35), b, tex="skin", c2=b2, soft="b")
    m.ball((0, -0.75, 4.75), (1.5, 1.6, 1.5), b2, tex="spots", c2="#B07CFF", ts=1.5, soft="b")
    m.ball((0, 0.75, 3.35), (1.4, 1.0, 1.45), w, tex="skin", c2=w2, soft="b")
    hull(m, [(-0.3, 0.2, 5.6), (0.3, 0.2, 5.6), (-0.28, -1.9, 4.6), (0.28, -1.9, 4.6), (0, -1.6, 7.9), (0, -1.1, 7.7), (0, -2.0, 6.0)], b, tex="skin", c2=b2)
    m.tube([(0, -0.9, 2.4), (0, -2.3, 1.7), (0, -3.4, 2.1)], [1.0, 0.6, 0.3], b, tex="skin", c2=b2, soft="b")
    shard(m, (0, -3.1, 1.9), (0, -4.4, 4.0), 0.6, 0.24, b, up=(1, 0, 0), tex="skin", c2=b2)
    shard(m, (0, -3.1, 2.1), (0, -4.4, 1.1), 0.45, 0.22, b, up=(1, 0, 0), tex="skin", c2=b2)
    m.torus((0, 0.05, 2.15), 1.42, 0.24, ROPE, rot=(5, 0, 0), sides=14, ring=5, tex="stripes", c2=ROPE2, ts=3)
    m.piece("Head", joint=(0, 0.9, 5.2))
    m.ball((0, 1.1, 5.65), (1.5, 1.6, 0.9), b, tex="skin", c2=b2, soft="h")
    m.ball((0, 0.6, 6.25), (0.9, 1.5, 0.5), b2, rot=(-6, 0, 0), tex="spots", c2="#B07CFF", ts=1.5, soft="h")
    m.tube([(-2.85, 1.5, 5.95), (-1.4, 2.05, 6.05), (0, 2.3, 6.05), (1.4, 2.05, 6.05), (2.85, 1.5, 5.95)], [0.6, 0.52, 0.58, 0.52, 0.6], b, tex="skin", c2=b2, soft="h")
    m.ball((0, 1.75, 5.05), (1.35, 1.2, 0.85), MAW, detail=2, tex="glow")
    for x, y in ((-1.15, 2.1), (-0.7, 2.45), (-0.24, 2.6), (0.24, 2.6), (0.7, 2.45), (1.15, 2.1)):
        m.tooth((x, y, 5.42), 0.21, 0.6)
    for s in (-1, 1):
        m.eye((s * 2.9, 1.8, 6.25), 0.76, look=(s * 0.7, 1, 0.75), white="#FFF2A0", iris="#E8302A", size=0.54, slit=True)
    m.piece("Jaw", joint=(0, 0.9, 4.7))
    m.ball((0, 2.15, 4.45), (1.5, 1.4, 0.45), w, tex="skin", c2=w2, soft="j")
    m.ball((0, 2.4, 4.78), (0.85, 0.85, 0.2), "#FF6B8A", detail=1)
    for x, y in ((-1.22, 2.65), (-0.68, 3.25), (0, 3.45), (0.68, 3.25), (1.22, 2.65)):
        m.tooth((x, y, 4.98), 0.22, 0.6, down=False)
    m.piece("ArmL", joint=(-1.8, 0, 4.9))
    m.tube([(-1.7, -0.1, 4.8), (-2.9, 0.3, 3.7), (-3.0, 1.2, 2.3)], [0.85, 0.7, 0.72], b, tex="skin", c2=b2, soft="a")
    m.ball((-3.0, 1.5, 1.85), (0.85, 0.85, 0.7), b, tex="skin", c2=b2, soft="a")
    for q in (-0.5, 0, 0.5):
        m.cone((-3.0 + q * 1.1, 2.4 - abs(q) * 0.4, 1.55), 0.24, 0.75, w, rot=(-115, 0, 0), sides=5, tex="bone")
    shard(m, (-3.0, 0.4, 3.2), (-4.1, -0.9, 3.6), 0.5, 0.2, b, up=(0.4, 0, 1), tex="skin", c2=b2)
    m.piece("ArmR", joint=(1.8, 0, 4.9))
    m.tube([(1.7, -0.1, 4.8), (3.0, 0.1, 4.0), (3.1, 0.9, 3.1)], [0.9, 0.78, 0.7], b, tex="skin", c2=b2, soft="a")
    base, d = Vector((3.05, 0.6, 3.4)), Vector((0.03, 0.66, -0.75)).normalized()

    def at(x, u):
        return tuple(base + d * u + Vector((x, 0, 0)))

    m.lathe(at(0, 0.0), [(0.74, 0), (0.92, 0.18), (0.78, 0.36), (0.94, 0.54), (0.78, 0.72), (0.9, 0.9), (0.5, 1.05)], ROPE, rot=aim(d), sides=9, tex="stripes", c2=ROPE2, ts=3)
    m.tube([at(0, 0.6), at(0, 3.7)], [0.36, 0.42], RUST, sides=6, smooth=False, tex="metal", c2="#6A2A5A")
    m.tube([at(-0.95, 1.5), at(0.95, 1.5)], [0.27, 0.27], RUST, sides=6, smooth=False, tex="metal", c2="#6A2A5A")
    m.tube([at(-1.75, 2.35), at(-1.2, 3.3), at(0, 3.75), at(1.2, 3.3), at(1.75, 2.35)], [0.26, 0.38, 0.46, 0.38, 0.26], RUST, sides=6, curve=False, smooth=False, tex="metal", c2="#6A2A5A")
    n = Vector((1, 0, 0)).cross(d).normalized() * 0.24
    for s in (-1, 1):
        pts = []
        for x, u in ((1.9, 1.35), (1.05, 2.35), (2.35, 2.75), (1.75, 2.75)):
            p = Vector(at(s * x, u))
            pts += [p + n * (0.3 if u < 2 else 1), p - n * (0.3 if u < 2 else 1)]
        hull(m, pts, "#FF9440", tex="metal", c2=RUST2)
    for s in (-1, 1):
        m.piece("Leg" + side(s), joint=(s * 0.85, 0, 1.9))
        m.ball((s * 0.95, 0.05, 1.35), (0.85, 0.85, 1.05), b, tex="skin", c2=b2, soft="l")
        m.ball((s * 1.1, 0.75, 0.34), (0.95, 1.25, 0.38), b, rot=(0, 0, -s * 14), tex="skin", c2=b2, soft="l")


# ---------------------------------------------------------------- boss
def tricorn(m, loc, rot, color, c2, gold):
    """Three-cornered hat: flat turned-up side in front, corners left, right and back."""
    n, edge = 24, []
    e = Euler([math.radians(a) for a in rot]).to_matrix()
    bm = bmesh.new()
    rows = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c = ((1 + math.cos(3 * a - math.pi / 2)) / 2) ** 1.6
        ring = [(2.35, -0.1), (2.75 + 0.9 * c, 0.05), (3.05 + 2.75 * c, 2.35 - 1.15 * c), (2.7 + 2.75 * c, 2.5 - 1.15 * c), (2.45 + 0.9 * c, 0.6), (2.2, 0.5)]
        rows.append([bm.verts.new((q * math.cos(a), q * math.sin(a), z)) for q, z in ring])
        q, z = 2.88 + 2.78 * c, 2.45 - 1.15 * c
        edge.append(Vector(loc) + e @ Vector((q * math.cos(a), q * math.sin(a), z)))
    for i in range(n):
        x, y = rows[i], rows[(i + 1) % n]
        for j in range(6):
            bm.faces.new((x[j], y[j], y[(j + 1) % 6], x[(j + 1) % 6]))
    m._add(bm, loc, rot, color, tex="cloth", c2=c2)
    m.lathe(loc, [(2.45, 0.0), (2.5, 0.6), (2.35, 2.2), (1.9, 3.0), (1.0, 3.4), (0, 3.5)], color, rot=rot, sides=12, tex="cloth", c2=c2)
    m.tube(edge + [edge[0]], 0.2, gold, sides=4, curve=False, tex="metal", c2="#C9601E")
    return lambda p: tuple(Vector(loc) + e @ Vector(p))


def skirt(m, z0, z1, r0, r1, a0, a1, thick, color, n=12, **kw):
    """Open-fronted coat skirt, returns the points of its lower edge."""
    bm = bmesh.new()
    rows, hem = [], []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        wave = 0.28 * math.sin(i * 1.9)
        ring = [(r0, z0), (r1 + wave, z1), (r1 + wave - thick, z1), (r0 - thick, z0)]
        rows.append([bm.verts.new((q * math.cos(a), q * 0.92 * math.sin(a), z)) for q, z in ring])
        hem.append((math.cos(a) * (r1 + wave - thick / 2), 0.92 * math.sin(a) * (r1 + wave - thick / 2), z1))
    for x, y in zip(rows, rows[1:]):
        for j in range(4):
            bm.faces.new((x[j], y[j], y[(j + 1) % 4], x[(j + 1) % 4]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    return hem


@S.model(tris=5500, res=1024)
def CaptainBrrr(m):
    sk, sk2, pad = "#CC6E4E", "#7E2C52", "#FFBE94"
    navy, navy2, gold, gold2 = "#2F4CC4", "#161B70", "#FFC52E", "#C9601E"
    ice, ice2, frost = "#7FD8FF", "#2A5BE0", "#D6F6FF"
    m.piece("Body", joint=(0, 0, 3.0))
    m.ball((0, -0.4, 6.0), (4.9, 4.3, 4.4), navy, tex="cloth", c2=navy2, soft="b")
    m.ball((0, -0.3, 8.6), (3.9, 3.2, 2.3), navy, tex="cloth", c2=navy2, soft="b")
    for k in range(7):  # sailor shirt, one hard-edged band per stripe
        z = [-2.7 + 0.9 * (k + q / 2) for q in range(3)]
        m.lathe((0, 1.3, 5.9), [(3.72 * math.sqrt(1 - (h / 4.05) ** 2), h) for h in z], RED if k % 2 else "#FFF3E0", sides=16, tex="cloth", c2=RED2 if k % 2 else "#F2A890")
    hem = skirt(m, 5.0, 2.0, 4.75, 5.9, 143, 397, 0.4, navy, tex="cloth", c2=navy2)
    m.tube(hem, 0.26, gold, sides=4, curve=False, tex="metal", c2=gold2)
    # belt with a big buckle
    m.lathe((0, 0.45, 3.55), [(4.1, -0.5), (4.5, -0.45), (4.62, 0.45), (4.2, 0.5)], "#8A4A2C", rot=(-4, 0, 0), sides=16, tex="wood", c2="#4A1E34")
    m.box((0, 4.98, 3.35), (2.1, 0.5, 1.7), gold, rot=(-10, 0, 0), bevel=0.2, tex="metal", c2=gold2)
    m.box((0, 5.14, 3.35), (1.15, 0.5, 0.8), "#8A2A3A", rot=(-10, 0, 0), bevel=0.1)
    for s in (-1, 1):
        # red lapels, gold edging, buttons
        m.tube([(s * 1.7, 3.3, 9.6), (s * 2.9, 3.9, 7.6), (s * 3.55, 3.6, 5.6), (s * 3.6, 3.2, 4.0)], [0.42, 0.5, 0.46, 0.4], RED, sides=6, tex="cloth", c2=RED2)
        for x, y, z in ((2.45, 3.9, 8.9), (3.2, 4.15, 7.3), (3.75, 3.85, 5.7)):
            d = Vector((s * x, y + 0.4, z - 6.0 + 0.6))
            m.lathe((s * x, y, z), [(0.6, -0.4), (0.64, 0.12), (0.4, 0.36), (0, 0.42)], gold, rot=aim(d), sides=8, tex="metal", c2=gold2)
    m.torus((0, 0.3, 9.75), 2.75, 0.7, RED, rot=(-8, 0, 0), sides=14, ring=6, tex="cloth", c2=RED2)

    m.piece("Head", joint=(0, 0.6, 10.0))
    m.ball((0, 1.3, 11.5), (3.25, 3.0, 2.7), sk, tex="skin", c2=sk2, soft="h")
    m.ball((0, 2.6, 10.6), (2.7, 2.0, 1.7), sk, tex="skin", c2=sk2, soft="h")
    for s in (-1, 1):
        m.ball((s * 1.35, 4.25, 10.75), (1.65, 1.45, 1.3), pad, tex="spots", c2=sk, ts=2.2, soft="h")
        for x, y, z in ((5.0, 5.0, 11.6), (5.3, 5.4, 10.7), (4.8, 5.6, 9.8)):
            shard(m, (s * 2.2, 4.6, 10.7), (s * x, y, z), 0.3, 0.24, "#F2F8FF", up=(0, 1, 0.6), mid=0.35, tex="crystal", c2=ice)
        m.tube([(s * 1.75, 4.5, 10.0), (s * 2.1, 5.5, 8.4), (s * 2.3, 6.7, 6.9), (s * 1.9, 8.0, 6.3)], [0.78, 0.72, 0.5, 0.0], frost, sides=7, curve=False, smooth=False, tex="crystal", c2="#5AB4FF")
    m.ball((0, 5.35, 11.75), (0.95, 0.65, 0.62), "#4A2A8A", detail=2, tex="goo", c2="#241050")
    m.ball((0, 3.5, 9.55), (1.75, 1.7, 0.95), MAW, detail=2, tex="glow")
    m.eye((1.42, 3.85, 12.75), 1.25, look=(0.02, 1, 0.8), iris="#1FB8F0", lid=sk2, angry=True, lid_open=0.68)
    # eye patch with a snowflake
    d = Vector((-0.12, 1, 0.75)).normalized()
    m.lathe((-1.45, 3.75, 12.6), [(1.3, -0.5), (1.32, 0.35), (1.0, 0.72), (0, 0.85)], navy2, rot=aim(d), sides=12, tex="cloth", c2="#0E1048")
    e = Euler([math.radians(a) for a in aim(d)]).to_matrix()
    for k in range(3):
        a = math.radians(60 * k + 30)
        p, q = Vector((math.cos(a), math.sin(a), 0)) * 0.82, Vector((-1.45, 3.75, 12.6)) + d * 0.8
        m.tube([q - e @ p, q + e @ p], 0.13, "#E8F8FF", sides=4, tex="glow")
    m.tube([(-2.5, 3.0, 12.2), (-3.35, 1.4, 11.6), (-2.6, -0.8, 11.3)], 0.2, navy2, sides=4)
    m.tube([(-0.4, 4.0, 13.2), (1.2, 3.6, 14.0)], 0.2, navy2, sides=4)
    at = tricorn(m, (0, 0.2, 13.25), (19, -6, 0), "#3454D8", navy2, gold)
    # walrus skull badge on the turned-up side
    m.ball(at((0, 3.0, 1.55)), (0.95, 0.42, 0.78), "#FFF6E0", rot=(-2, -6, 0), detail=2, tex="plain")
    m.box(at((0, 3.05, 0.85)), (0.95, 0.5, 0.5), "#FFF6E0", rot=(-2, -6, 0), bevel=0.12)
    for s in (-1, 1):
        m.ball(at((s * 0.36, 3.4, 1.6)), (0.24, 0.16, 0.28), INK, detail=1, tex="glow")
        m.cone(at((s * 0.32, 3.2, 0.35)), 0.17, 0.9, frost, rot=(178, 0, 0), sides=5, tex="plain")
    # red plume
    quill = [(0, 0), (0.9, 0.9), (1.5, 2.1), (1.6, 3.4), (1.1, 4.6), (0.0, 5.4), (-1.3, 5.6), (-0.6, 4.95), (-1.0, 4.6), (-0.25, 4.0), (-0.7, 3.6), (-0.05, 3.0), (-0.55, 2.6), (-0.05, 2.0), (-0.45, 1.5), (-0.1, 1.0)]
    m.plate(at((2.5, -0.9, 0.9)), [(x * 1.35, z * 0.95) for x, z in quill], 0.4, "#FF4A3C", rot=(34, 16, -14), tex="fur", c2=RED2, ts=1.6)
    m.plate(at((2.7, -1.5, 0.8)), [(x * 1.2, z * 0.8) for x, z in quill], 0.4, "#FFA02E", rot=(30, 52, -8), tex="fur", c2=RED, ts=1.6)

    m.piece("Jaw", joint=(0, 2.2, 9.4))
    m.ball((0, 4.1, 8.75), (1.95, 1.85, 0.72), sk, tex="skin", c2=sk2, soft="j")
    m.ball((0, 4.2, 9.25), (1.15, 1.15, 0.3), "#FF6B8A", detail=1)
    for x, y in ((-1.1, 5.35), (-0.4, 5.75), (0.4, 5.75), (1.1, 5.35)):
        m.tooth((x, y, 9.5), 0.3, 0.8, down=False)
    # icicle beard, swept forward: the tips must clear the belly when the jaw opens 25 degrees
    for x, y, z, tx, ty, tz, w, c in (
        (0, 5.6, 8.7, 0, 7.8, 5.2, 0.85, "#3F86FF"), (-0.95, 5.4, 8.8, -1.2, 7.3, 5.6, 0.75, "#7CC8FF"), (0.95, 5.4, 8.8, 1.2, 7.3, 5.6, 0.75, "#7CC8FF"),
        (-1.7, 4.8, 8.9, -2.5, 6.6, 6.0, 0.75, "#2F62F0"), (1.7, 4.8, 8.9, 2.5, 6.6, 6.0, 0.75, "#2F62F0"), (-1.9, 3.9, 9.0, -3.5, 6.0, 6.8, 0.7, "#7CC8FF"), (1.9, 3.9, 9.0, 3.5, 6.0, 6.8, 0.7, "#7CC8FF"),
        (-0.5, 5.9, 8.6, -0.6, 7.6, 6.0, 0.5, "#2F62F0"), (0.5, 5.9, 8.6, 0.6, 7.6, 6.0, 0.5, "#2F62F0"),
    ):
        shard(m, (x, y - 0.5, z + 0.3), (tx, ty, tz), w, w * 0.7, c, up=(0, 1, 0.3), mid=0.3, c2="#1E36C0")

    for s in (-1, 1):
        m.piece("Arm" + side(s), joint=(s * 3.7, 0, 8.9))
        m.tube([(s * 3.3, -0.1, 8.7), (s * 5.7, 0.6, 7.6), (s * 6.5, 2.3, 6.4)], [1.7, 1.55, 1.45], navy, tex="cloth", c2=navy2, soft="a")
        # gold epaulette
        m.lathe((s * 4.3, 0.0, 9.55), [(1.75, -0.2), (1.85, 0.15), (1.3, 0.6), (0, 0.85)], gold, rot=(0, s * 24, 0), sides=10, tex="metal", c2=gold2)
        for k in range(7):
            a = math.radians(-90 + 30 * k)
            p = Vector((s * 4.3, 0, 9.5)) + Vector((s * math.cos(a) * 1.62, math.sin(a) * 1.65, -0.72 * math.cos(a)))
            m.cone(p - Vector((-s * 0.1, 0, 0.45)), 0.36, 1.2, "#FFDD6A", rot=(180, 0, 0), sides=5, tex="metal", c2=gold2)
        d = Vector((s * 0.28, 0.82, -0.5)).normalized()
        c = Vector((s * 6.35, 1.95, 6.6))
        m.lathe(c, [(1.5, 0), (2.0, 0.15), (2.15, 1.3), (1.6, 1.4)], RED, rot=aim(d), sides=10, tex="cloth", c2=RED2)
        m.torus(c + d * 1.25, 2.02, 0.2, gold, rot=aim(d), sides=10, ring=4, tex="metal", c2=gold2)
        if s < 0:
            h = c + d * 2.6
            m.ball(h, (1.45, 1.75, 1.0), sk, rot=(-28, 0, 14), tex="skin", c2=sk2, soft="f")
            for q, l in ((-0.95, 1.5), (0, 1.9), (0.95, 1.5)):
                m.ball(h + Vector((q - 0.25, l, -0.75)), (0.62, 1.15, 0.5), sk, rot=(-28, 0, -q * 16), tex="skin", c2=sk2, soft="f")
                m.cone(h + Vector((q * 1.2 - 0.3, l + 1.15, -1.3)), 0.32, 0.9, frost, rot=(-118, 0, 0), sides=5, tex="crystal", c2=ice)
        else:
            m.lathe(c + d * 1.1, [(1.3, 0), (1.35, 0.7), (0.9, 1.3), (0.55, 1.7)], "#6E82C8", rot=aim(d), sides=9, tex="metal", c2=RUST)
            m.lathe(c + d * 1.9, [(0.95, 0), (1.15, 0.2), (0.95, 0.4), (1.1, 0.6), (0.85, 0.8)], ROPE, rot=aim(d), sides=9, tex="stripes", c2=ROPE2, ts=3)
            base = c + d * 2.2
            hook = [base + Vector((x, 0.84 * u, -0.54 * u)) for x, u in ((0, 0), (0.7, 1.9), (0.7, 3.7), (-0.5, 4.9), (-2.0, 4.6), (-2.6, 3.4))]
            m.tube(hook, [0.7, 0.72, 0.74, 0.7, 0.62, 0.5], "#8C9FE6", sides=6, tex="metal", c2="#C25A3A")
            t = Vector((-0.3, -0.8, 0.52)).normalized()
            m.cone(hook[-1] + t * 0.75, 1.2, 2.4, "#FF8A2E", rot=aim(t), sides=4, smooth=False, tex="metal", c2=RUST2)

    # one peg leg, one boot
    m.piece("LegL", joint=(-2.2, 0.3, 2.9))
    m.lathe((-2.2, 0.6, 0), [(0.75, 0), (0.7, 0.5), (0.62, 1.3), (0.95, 2.1), (1.45, 2.7), (1.3, 3.4)], "#B8743A", sides=9, tex="wood", c2="#5A2438", ts=2)
    m.lathe((-2.2, 0.6, 0), [(0.7, 0.0), (0.98, 0.05), (0.94, 0.6), (0.6, 0.65)], "#6E82C8", sides=9, tex="metal", c2=RUST)
    m.lathe((-2.2, 0.6, 0), [(1.3, 2.35), (1.62, 2.5), (1.62, 2.95), (1.3, 3.05)], gold, sides=10, tex="metal", c2=gold2)
    m.piece("LegR", joint=(2.2, 0.3, 2.9))
    m.tube([(2.2, 0.4, 3.2), (2.25, 0.5, 0.9)], [1.35, 1.2], "#9A4E2E", tex="skin", c2="#4A1E34", soft="l")
    m.ball((2.35, 1.7, 0.72), (1.35, 2.1, 0.8), "#9A4E2E", tex="skin", c2="#4A1E34", soft="l")
    m.lathe((2.2, 0.45, 2.1), [(1.3, 0), (1.85, 0.1), (1.95, 0.75), (1.4, 0.9)], "#C96A3A", sides=10, tex="skin", c2="#7A2E3E")
    m.box((2.4, 3.05, 1.35), (1.1, 0.4, 0.85), gold, rot=(-38, 0, 0), bevel=0.14, tex="metal", c2=gold2)

    # coat tails
    m.piece("Tail", joint=(0, -4.0, 4.2))
    for s in (-1, 1):
        hull(m, [(s * 0.15, -3.6, 4.6), (s * 2.6, -3.0, 4.6), (s * 0.15, -4.1, 4.6), (s * 2.6, -3.6, 4.6), (s * 0.5, -7.6, 1.0), (s * 2.6, -6.6, 1.0), (s * 1.6, -7.9, 0.5), (s * 0.5, -7.2, 0.8), (s * 2.6, -6.2, 0.8)], navy, tex="cloth", c2=navy2)
        m.tube([(s * 0.3, -7.5, 0.95), (s * 1.6, -7.95, 0.5), (s * 2.7, -6.6, 0.95)], 0.24, gold, sides=4, curve=False, tex="metal", c2=gold2)


S.run()
