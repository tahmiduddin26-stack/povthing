"""Tidal Trench: coral, hot pink, violet, lime and bioluminescent dots on a deep blue-teal seabed."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from kit import INK, shade
from mathutils import Matrix, Vector

S = kit.Set("reef")
BONE = "#FFF6DC"


# ---------------------------------------------------------------------- helpers
def aim(d):
    """Rotation (degrees) that points a shape's Z axis along d."""
    return tuple(math.degrees(a) for a in Vector(d).to_track_quat("Z", "Y").to_euler())


def on(c, r, az, el, out=0.0):
    """Point and outward normal on an ellipsoid. az 0 = front (+Y), 90 = right (+X). el 90 = top."""
    r = (r, r, r) if not hasattr(r, "__len__") else r
    a, e = math.radians(az), math.radians(el)
    u = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    n = Vector((u.x / r[0], u.y / r[1], u.z / r[2])).normalized()
    return Vector(c) + Vector((u.x * r[0], u.y * r[1], u.z * r[2])) + n * out, n


def rope(m, pts, radii, color, sides=6, steps=2, flat=1.0, level=False, **kw):
    """Like m.tube, but the ring frame is carried along, so curls that pass through vertical do not pinch.
    flat squashes it to a ribbon; level = the ribbon's wide side stays level (carrying the frame slowly rolls it)."""
    pts = [Vector(p) for p in pts]
    radii = [radii] * len(pts) if not hasattr(radii, "__len__") else list(radii)
    P, R = [], []
    for i in range(len(pts) - 1):
        p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for k in range(steps):
            t = k / steps
            P.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
            R.append(radii[i] + (radii[i + 1] - radii[i]) * t)
    P.append(pts[-1])
    R.append(radii[-1])
    bm = bmesh.new()
    rings, x = [], None
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        if x is None or level:
            x = d.cross(Vector((0.013, 0.021, 1)))
        x = (x - d * x.dot(d)).normalized()
        y = d.cross(x)
        if R[i] < 0.02 and rings:
            rings.append([bm.verts.new(p)])
            continue
        rings.append([bm.verts.new(p + (x * math.cos(2 * math.pi * j / sides) + y * math.sin(2 * math.pi * j / sides) * flat) * R[i]) for j in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for j in range(sides):
            q = list(dict.fromkeys([a[j % len(a)], a[(j + 1) % sides % len(a)], b[(j + 1) % sides % len(b)], b[j % len(b)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    for ring in (rings[0], rings[-1]):
        if len(ring) > 2:
            bm.faces.new(ring)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    return P, R


def dot(m, pn, r, color, h=0.45, sides=7, tex="glow", **kw):
    """Shallow button on a surface: glowing spots, suckers, warts."""
    p, n = pn
    m.lathe(p, [(r, -r * 0.5), (r * 0.75, r * h * 0.7), (0, r * h)], color, rot=aim(n), sides=sides, tex=tex, **kw)


def thorn(m, pn, r, h, color, sides=5, sink=0.12, **kw):
    """Cone standing on a surface point."""
    p, n = pn
    kw.setdefault("tex", "bone")
    m.cone(Vector(p) + Vector(n) * (h / 2 - h * sink), r, h, color, rot=aim(n), sides=sides, **kw)


def bead(m, loc, r, look, iris, size=0.6, seg=9, rows=6):
    """m.eye without a lid, with fewer triangles: for rows of small eyes."""
    d = Vector(look).normalized()
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rows, radius=r)
    bm.transform(d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    m._add(bm, loc, (0, 0, 0), "#FFFFFF", tex="eye", c2=iris, eye={"c": Vector(loc), "d": d, "size": size, "slit": False, "pupil": kit._lin(INK)})


def fib(n):
    """n evenly spread directions."""
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n
        a = i * 2.39996
        q = math.sqrt(1 - z * z)
        yield Vector((q * math.cos(a), q * math.sin(a), z))


def fan(m, loc, n, length, spread, color, rot, thick=0.16, root=0.18, notch=0.8, mid=0, flip=1, **kw):
    """Scalloped fish fin: n rays spread around the outline direction mid (0 = +X, 90 = up). flip = -1 mirrors X."""
    m0 = math.radians(mid)
    ax, nx = Vector((math.cos(m0), math.sin(m0))), Vector((-math.sin(m0), math.cos(m0)))
    pts = [-nx * root]
    for i in range(n):
        a = math.radians(-spread / 2 + spread * i / (n - 1))
        k = 1 - 0.18 * abs(2 * i / (n - 1) - 1)
        pts.append((ax * math.cos(a) + nx * math.sin(a)) * length * k)
        if i < n - 1:
            b = a + math.radians(spread / (n - 1) / 2)
            pts.append((ax * math.cos(b) + nx * math.sin(b)) * length * notch * k)
    pts.append(nx * root)
    m.plate(loc, [(flip * p.x, p.y) for p in pts], thick, color, rot=rot, **kw)


def crest(m, rows, thick, color, **kw):
    """Thin fin along a path. rows = [(base point, outward direction, height)], alternate heights for a spiny edge."""
    rows = [(Vector(p), Vector(o).normalized(), h) for p, o, h in rows]
    bm = bmesh.new()
    rings = []
    for i, (p, o, h) in enumerate(rows):
        t = (rows[min(i + 1, len(rows) - 1)][0] - rows[max(i - 1, 0)][0]).normalized()
        w = t.cross(o).normalized() * thick / 2
        rings.append([bm.verts.new(q) for q in (p - w, p + w, p + w * 0.35 + o * h, p - w * 0.35 + o * h)])
    for a, b in zip(rings, rings[1:]):
        for j in range(4):
            bm.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def hinge(origin, deg):
    """Shapes drawn lying flat, then swung up by deg around the X axis through origin. Returns (point, rotation) makers."""
    R = Matrix.Rotation(math.radians(deg), 3, "X")
    o = Vector(origin)
    at = lambda x, y, z=0.0: o + R @ Vector((x, y, z))
    rot = lambda yaw=0.0: tuple(math.degrees(q) for q in (R @ Matrix.Rotation(math.radians(yaw), 3, "Z")).to_euler())
    way = lambda x, y, z: (R @ Vector((x, y, z))).normalized()
    return at, rot, way


# ---------------------------------------------------------------------- regulars
@S.model(tris=1100)
def Pufferpop(m):
    y, o = "#FFCB1F", "#FF7A1A"
    c, r = (0, 0, 1.95), (1.45, 1.38, 1.35)
    m.piece("Body", joint=(0, 0, 0.6))
    m.ball(c, r, y, tex="spots", c2=o, soft="b", ts=1.25)
    m.ball((0, 0.3, 1.55), (1.22, 1.2, 1.1), "#FFFBEA", tex="skin", c2="#FFD9A0", soft="b")
    face = Vector((0, 0.86, 0.5)).normalized()
    for d in fib(46):
        if d.dot(face) > 0.66 or d.z < -0.62 or (abs(d.x) > 0.86 and abs(d.z) < 0.35):
            continue
        p = Vector(c) + Vector((d.x * r[0], d.y * r[1], d.z * r[2]))
        thorn(m, (p, d), 0.21, 0.72, "#FF5A2B" if d.z > -0.2 else BONE, c2="#C4204A", ts=1.4)
    for s in (-1, 1):
        m.eye((s * 0.6, 0.93, 2.62), 0.48, iris="#1FB6C9", size=0.55)
    m.torus((0, 1.38, 2.0), 0.3, 0.14, "#FF6FA5", rot=(-66, 0, 0), sides=10, ring=6, tex="skin", c2="#D93A7C")
    m.ball((0, 1.36, 2.0), (0.28, 0.16, 0.28), "#5A1030", detail=1, tex="glow")
    for s in (-1, 1):
        m.box((s * 0.12, 1.6, 2.1), (0.21, 0.12, 0.3), BONE, rot=(24, 0, 0), bevel=0.03, tex="bone")
    fan(m, (0, -1.15, 2.3), 5, 1.75, 105, o, (38, 0, 0), mid=90, root=0.3, tex="leaf", c2="#D12F4A")
    for s in (-1, 1):
        q = "L" if s < 0 else "R"
        m.piece("Arm" + q, joint=(s * 1.25, 0.15, 1.95))
        fan(m, (s * 1.2, 0.15, 1.95), 5, 1.35, 105, o, (48, 0, 0), thick=0.18, root=0.24, flip=s, tex="leaf", c2="#D12F4A")
        m.piece("Leg" + q, joint=(s * 0.62, 0.2, 0.75))
        m.ball((s * 0.64, 0.25, 0.65), (0.34, 0.34, 0.45), y, tex="skin", c2=o, soft="l")
        m.ball((s * 0.74, 0.85, 0.24), (0.46, 0.7, 0.24), o, rot=(0, 0, -s * 14), tex="skin", c2="#D12F4A", soft="l")


@S.model(tris=1240)
def Jellyzap(m):
    p, v = "#FF4DA6", "#A02BE8"
    m.piece("Body", joint=(0, 0, 2.2))
    prof = [(1.45, 1.8), (1.62, 2.1), (1.5, 2.6), (1.12, 3.1), (0.6, 3.38), (0, 3.45)]
    m.lathe((0, 0, 0), prof, p, sides=16, tex="goo", c2=v, soft="b")
    for i in range(9):
        a = math.radians(i * 40 + 10)
        m.ball((math.cos(a) * 1.48, math.sin(a) * 1.48, 1.85), (0.42, 0.42, 0.3), "#FFA3D4", tex="goo", c2=p, soft="b")
    bell = ((0, 0, 2.0), (1.6, 1.6, 1.45))
    for az, el, r in ((38, 68, 0.3), (-38, 68, 0.3), (140, 62, 0.3), (-140, 62, 0.3), (100, 40, 0.24), (-100, 40, 0.24), (180, 30, 0.24)):
        dot(m, on(*bell, az, el), r, "#8DFFF2", h=0.42)
    # five eyes in a row, a tiny "o" of a mouth under the middle one
    for az, el, r in ((0, 40, 0.44), (33, 36, 0.34), (-33, 36, 0.34), (60, 30, 0.24), (-60, 30, 0.24)):
        q, n = on(*bell, az, el, -r * 0.25)
        bead(m, q, r, n + Vector((0, 0.35, 0.35)), "#19D3E0", seg=11 if az == 0 else 9, rows=7 if az == 0 else 6)
    q, n = on(*bell, 0, 13)
    m.torus(q, 0.17, 0.075, "#FFA3D4", rot=aim(n), sides=9, ring=4, tex="skin", c2=p)
    m.ball(q, (0.17, 0.17, 0.07), "#5A0F4A", rot=aim(n), detail=1, tex="glow")
    # ribbons: wide and flat, trailing out and back in one soft wave to a curled point
    for s in (-1, 1):
        q = "L" if s < 0 else "R"
        for piece, arms in (("Arm" + q, ((62, 1.0),)), ("Leg" + q, ((108, 1.0), (152, -1.0)))):
            j = math.radians(arms[0][0])
            m.piece(piece, joint=(s * math.sin(j) * 1.2, math.cos(j) * 1.2, 1.9))
            for az, k in arms:
                a = math.radians(az)
                out = Vector((s * math.sin(a), math.cos(a), 0))
                side = Vector((out.y, -out.x, 0)) * s
                back = Vector((0, -1, 0))
                wave = ((1.0, 0, 1.95), (1.5, 0.28, 1.45), (2.0, 0.24, 0.98), (2.45, -0.14, 0.68), (2.9, -0.36, 0.52), (3.3, -0.08, 0.62))
                pts = [out * o + side * w * k + back * 0.12 * i * i / 6 + Vector((0, 0, z)) for i, (o, w, z) in enumerate(wave)]
                rope(m, pts, [0.4, 0.5, 0.48, 0.4, 0.24, 0.0], v if az != 108 else "#FF8CCB", sides=4, flat=0.26, level=True, tex="goo", c2="#FF4DA6" if az != 108 else v)


@S.model(tris=1100)
def Anglerfright(m):
    v, d = "#9A55FF", "#E0369A"
    m.piece("Body", joint=(0, 0, 0.8))
    m.ball((0, -0.2, 1.7), (1.4, 1.25, 1.15), v, tex="spots", c2=d, soft="b")
    m.ball((0, 0.45, 2.2), (1.2, 0.8, 0.42), v, tex="spots", c2=d, soft="b")
    m.ball((0, 0.55, 1.6), (1.12, 0.85, 0.6), "#5C0E3C", detail=1, tex="glow")
    m.teeth((0, 1.2, 1.98), 1.7, 6, 0.42, bow=0.35)
    for s in (-1, 1):
        m.eye((s * 0.58, 0.72, 2.72), 0.45, iris="#7CE02B", lid=shade(v, 0.62), lid_open=0.75, angry=True)
        for az, el, r in ((105, 28, 0.17), (128, 5, 0.2), (150, 34, 0.15)):
            dot(m, on((0, -0.2, 1.7), (1.4, 1.25, 1.15), s * az, el), r, "#5FF7FF")
    m.ball((0, 0.62, 2.58), (0.42, 0.44, 0.19), v, detail=1, tex="spots", c2=d)  # bridge between the eyelids
    rope(m, [(0.1, 0.1, 2.75), (0.35, -0.25, 3.5), (1.05, 0.05, 3.85), (1.65, 0.6, 3.5)], [0.2, 0.13, 0.1, 0.09], shade(v, 0.75), sides=5, tex="skin", c2=d)
    m.ball((1.75, 0.75, 3.25), 0.36, "#FFF04A", detail=1, tex="glow")
    m.piece("Jaw", joint=(0, 0.0, 1.35))
    m.ball((0, 0.75, 1.0), (1.32, 1.15, 0.5), v, tex="skin", c2=d, soft="j")
    arc = [on((0, 0.45, 1.35), (1.25, 1.5, 0.1), a, 0)[0] for a in (-95, -60, -30, 0, 30, 60, 95)]
    rope(m, arc, [0.2, 0.24, 0.26, 0.27, 0.26, 0.24, 0.2], "#B06BFF", sides=8, tex="skin", c2=d, soft="j")
    m.ball((0, 1.05, 1.42), (0.72, 0.68, 0.2), "#FF6FA5", detail=1, tex="skin", c2="#D93A7C")
    for a, h in ((-78, 0.45), (-52, 0.68), (-26, 0.5), (0, 0.72), (26, 0.5), (52, 0.68), (78, 0.45)):
        p, n = on((0, 0.45, 1.5), (1.25, 1.5, 0.1), a, 0)
        thorn(m, (p, Vector((n.x * 0.15, n.y * 0.15, 1)).normalized()), 0.17, h, BONE)
    for s in (-1, 1):
        q = "L" if s < 0 else "R"
        m.piece("Leg" + q, joint=(s * 0.95, -0.65, 0.9))
        m.ball((s * 1.0, -0.65, 0.64), (0.36, 0.36, 0.6), v, tex="skin", c2=d, soft="l")
        # short and turned out, so it clears the wide jaw when the leg swings
        m.plate((s * 1.2, -0.65, 0.14), [(-0.3, -0.35), (-0.6, 0.8), (-0.24, 0.62), (0, 0.95), (0.24, 0.62), (0.6, 0.8), (0.3, -0.35)], 0.26, "#FF5FA8", rot=(-90, 0, -s * 50), tex="leaf", c2="#A02BB0")
    m.piece("Tail", joint=(0, -1.15, 1.7))
    m.ball((0, -1.35, 1.75), (0.4, 0.55, 0.42), v, tex="skin", c2=d, soft="t")
    fan(m, (0, -1.5, 1.8), 5, 1.7, 110, "#FF5FA8", (42, 0, 0), mid=90, root=0.3, tex="leaf", c2="#A02BB0")


@S.model(tris=1100)
def Clampjaw(m):
    c, v, pink = "#FFF6E0", "#A65CFF", "#FF3F8E"
    h = (0, -1.2, 0.62)
    ribs = [(a, 2.55 - 0.55 * abs(a / 66) ** 2) for a in (-66, -44, -22, 0, 22, 44, 66)]
    m.piece("Body", joint=(0, 0, 0))
    m.ball((0, -0.1, 0.45), (1.45, 1.2, 0.42), c, tex="shell", c2=v, soft="b")
    for a, L in ribs:
        q = math.radians(a)
        m.ball((math.sin(q) * L * 0.52, h[1] + math.cos(q) * L * 0.52, 0.48), (0.5, L * 0.52, 0.42), c, rot=(0, 0, -a), tex="shell", c2=v, soft="b")
    m.ball((0, 0, 0.85), (1.4, 1.08, 0.3), pink, tex="goo", c2="#B01E9A", soft="m")
    for i in range(9):
        q = math.radians(-80 + 20 * i)
        w, f = (1.3, 0.25) if abs(i - 4) > 2 else (1.62, 0.34)  # drawn in at the sides, so the teeth there stand clear on the rim
        m.ball((math.sin(q) * w, -0.12 + math.cos(q) * 1.12, 0.92), (f, f, 0.24), "#FF8CC4", tex="goo", c2=pink, soft="m")
    m.ball((0, 0.1, 0.95), (0.98, 0.85, 0.35), pink, tex="goo", c2="#B01E9A", soft="m")
    m.eye((0, 0.2, 1.17), 0.66, iris="#FF9A1F", white="#FFF2FA", size=0.55, slit=True, lid="#D92A86", lid_open=0.75)
    for a, L in ribs:
        q = math.radians(a * 1.06)
        thorn(m, ((math.sin(q) * L * 0.96, h[1] + math.cos(q) * L * 0.96, 0.78), Vector((math.sin(q) * 0.25, math.cos(q) * 0.25, 1)).normalized()), 0.21, 0.62, "#FFE27A")
    m.piece("Jaw", joint=h)
    at, rot, way = hinge(h, 80)
    up = 0.45  # the shell arches over the eye, so it can snap 30 degrees shut without touching it
    m.ball(h, (1.0, 0.4, 0.4), c, tex="shell", c2=v, soft="j")
    m.ball(at(0, 1.15, 0.1 + up), (1.45, 1.2, 0.36), c, rot=rot(), tex="shell", c2=v, soft="j")
    for a, L in ribs:
        q = math.radians(a)
        m.ball(at(math.sin(q) * L * 0.52, math.cos(q) * L * 0.52, 0.12 + up), (0.5, L * 0.52, 0.38), c, rot=rot(-a), tex="shell", c2=v, soft="j")
        thorn(m, (at(math.sin(q) * L * 0.9, math.cos(q) * L * 0.9, up - 0.16), way(math.sin(q) * 0.25, 0.35, -1)), 0.2, 0.62, "#FFE27A")
    m.ball(at(0, 1.12, up - 0.2), (1.5, 1.0, 0.2), pink, rot=rot(), tex="goo", c2="#B01E9A", soft="k")
    for a, L in ribs[1:-1]:
        q = math.radians(a)
        dot(m, (at(math.sin(q) * L * 0.66, math.cos(q) * L * 0.66, up - 0.34), way(0, 0, -1)), 0.2, "#6DFFF0")


@S.model(tris=1100)
def Eelectric(m):
    g, v, yl = "#A4EE2C", "#7A2BE0", "#FFF02E"
    m.piece("Body", joint=(0, 0, 0.5))
    ring = lambda a, r=1.12: (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))
    pts = [(*ring(-60), 0.42), (*ring(0), 0.45), (*ring(60), 0.48), (*ring(120), 0.52), (*ring(180), 0.6), (*ring(232, 1.0), 0.95), (-0.1, -0.75, 1.6), (0, -0.55, 2.3), (0, -0.2, 2.95)]
    rope(m, pts, [0.36, 0.46, 0.52, 0.56, 0.58, 0.58, 0.55, 0.52, 0.52], g, sides=10, steps=3, tex="spots", c2=v, soft="b", ts=1.2)
    rope(m, [(0, -0.3, 1.75), (0, -0.08, 2.35), (0, 0.3, 2.85)], [0.34, 0.38, 0.36], "#F6FFC2", sides=8, tex="skin", c2="#C6E86A", soft="b")
    m.ball((0, 0.1, 3.4), (0.95, 1.0, 0.7), g, tex="spots", c2=v, soft="b", ts=1.2)
    m.ball((0, 0.95, 3.32), (0.78, 0.62, 0.4), g, tex="spots", c2=v, soft="b", ts=1.2)
    m.ball((0, 0.8, 3.0), (0.68, 0.62, 0.32), "#5A0F4A", detail=1, tex="glow")
    m.teeth((0, 1.36, 3.12), 1.0, 4, 0.38, bow=0.3)
    fin = []
    for i, a in enumerate(range(-20, 231, 25)):
        q = math.radians(a)
        fin.append(((*ring(a, 1.36), 0.75 + max(0, a - 160) * 0.006), (math.cos(q), math.sin(q), 1.0), 0.95 if i % 2 else 0.42))
    crest(m, fin, 0.16, v, tex="leaf", c2="#FF4DA6")
    for s in (-1, 1):
        m.eye((s * 0.52, 0.5, 3.86), 0.48, iris="#FF4DA6", slit=True, lid=v, lid_open=0.7, angry=True)
    bolt = [(0, 0.28), (0.85, 0.8), (0.8, 0.42), (1.95, 1.2), (1.1, 0.0), (1.15, 0.36), (0, -0.28)]
    m.plate((0, -0.35, 3.85), [(-0.36, 0), (-0.5, 0.7), (-0.18, 0.62), (-0.12, 1.45), (0.52, 0.45), (0.2, 0.48), (0.38, 0)], 0.18, yl, rot=(28, 0, 0), tex="glow")
    m.piece("Jaw", joint=(0, 0.05, 3.0))
    m.ball((0, 0.85, 2.66), (0.72, 0.88, 0.22), "#CFF56A", rot=(-14, 0, 0), tex="skin", c2=g, soft="j")
    m.ball((0, 0.9, 2.8), (0.42, 0.62, 0.13), "#FF6FA5", rot=(-14, 0, 0), detail=1, tex="skin")
    for x, y in ((-0.52, 1.15), (-0.2, 1.48), (0.2, 1.48), (0.52, 1.15)):
        thorn(m, ((x, y, 2.64), Vector((0, 0.1, 1)).normalized()), 0.14, 0.4, BONE)
    for s in (-1, 1):
        m.piece("Arm" + ("L" if s < 0 else "R"), joint=(s * 0.4, -0.45, 2.45))
        m.plate((s * 0.3, -0.45, 2.45), [(s * x * 1.15, z * 1.15) for x, z in bolt], 0.2, yl, rot=(42, 0, 0), tex="glow")
    m.piece("Tail", joint=(*ring(-60), 0.45))
    m.ball((*ring(-60), 0.45), 0.47, g, tex="spots", c2=v, ts=1.2)  # round joint: hides both cut ends at any angle
    rope(m, [(*ring(-60), 0.45), (0.95, -1.3, 0.45), (1.75, -1.35, 0.5), (2.35, -0.95, 0.85)], [0.4, 0.38, 0.28, 0.16], g, sides=7, tex="spots", c2=v, ts=1.2)
    m.plate((2.35, -0.95, 0.75), [(-0.14, 0), (-0.4, 0.55), (-0.1, 0.5), (-0.05, 1.05), (0.42, 0.36), (0.15, 0.38), (0.18, 0)], 0.18, yl, rot=(30, 40, 0), tex="glow")


@S.model(tris=1100)
def Starstomp(m):
    o, r, y = "#FF8B26", "#E52E3D", "#FFF3A0"
    kw = dict(tex="spots", c2=r, ts=1.35)
    m.piece("Body", joint=(0, 0, 1.4))
    m.ball((0, 0, 2.15), (1.08, 0.66, 1.0), o, soft="b", **kw)
    rope(m, [(0, 0, 2.3), (0, -0.12, 3.1), (0.05, -0.35, 3.9), (0.22, -0.5, 4.35)], [0.85, 0.72, 0.42, 0.14], o, sides=10, soft="b", **kw)
    m.ball((0, 0.28, 1.8), (0.78, 0.5, 0.66), "#FFD98A", tex="skin", c2=o, soft="b")
    for s in (-1, 1):  # cross-eyed, with one buck tooth
        m.eye((s * 0.46, 0.52, 2.88), 0.5, look=(-s * 0.5, 1, 0.75), iris="#8A2BE0", size=0.45)
    m.ball((0, 0.68, 2.05), (0.5, 0.2, 0.3), "#5A0F2A", rot=(18, 0, 0), detail=2, tex="glow")
    m.box((0.1, 0.87, 2.22), (0.28, 0.12, 0.34), BONE, rot=(18, 0, 0), bevel=0.03, tex="bone")
    m.ball((-0.04, 0.8, 1.9), (0.28, 0.14, 0.12), "#FF6FA5", detail=1, tex="skin")
    for z, q, k in ((3.42, 0.46, 0.2), (3.85, 0.13, 0.15)):
        dot(m, ((0.02, q, z), Vector((0, 0.9, 0.45)).normalized()), k, y)
    arms = {"L": [(-0.7, 0, 2.45), (-1.45, 0.05, 2.65), (-2.0, 0.1, 3.2), (-2.2, 0.1, 3.75)], "R": [(0.7, 0, 2.45), (1.5, 0.05, 2.35), (2.1, 0.25, 2.5), (2.55, 0.4, 2.85)]}
    for s in (-1, 1):
        q = "L" if s < 0 else "R"
        m.piece("Arm" + q, joint=(s * 0.8, 0, 2.45))
        a = arms[q]
        rope(m, a, [0.62, 0.52, 0.34, 0.12], o, sides=9, soft="a", **kw)
        for i, k in ((1, 0.17), (2, 0.14)):
            n = Vector((0, 0.7, 0.7)).normalized()
            dot(m, (Vector(a[i]) + n * (0.53, 0.37)[i - 1], n), k + 0.05, y)
        m.piece("Leg" + q, joint=(s * 0.45, 0, 1.5))
        rope(m, [(s * 0.4, 0, 1.7), (s * 0.72, 0.05, 1.0), (s * 0.95, 0.2, 0.4), (s * 1.08, 0.75, 0.24), (s * 1.12, 1.15, 0.42)], [0.62, 0.52, 0.4, 0.3, 0.12], o, sides=9, soft="l", **kw)


@S.model(tris=1100)
def Spurchin(m):
    r, d = "#F0304E", "#9A1FB0"
    c, R = (0, 0, 1.85), 1.08
    m.piece("Body", joint=(0, 0, 0.9))
    m.ball(c, R, r, tex="skin", c2=d, soft="b")
    face = Vector((0, 0.8, 0.6)).normalized()
    for i, dr in enumerate(fib(50)):
        k = dr.dot(face)
        if k > 0.62 or dr.z < -0.72 or (dr.y > 0.45 and dr.z < 0 and abs(dr.x) < 0.65):  # room for the eye, legs and mouth
            continue
        h = 1.0 if k > 0.35 else (1.55, 1.25, 1.4)[i % 3]
        p = Vector(c) + dr * R
        thorn(m, (p, dr), 0.2, h, r, sides=4, c2=d, tex="stripes", ts=2.2)
        thorn(m, (p + dr * h * 0.56, dr), 0.098, h * 0.36, "#FFF0B8", sides=4, sink=0.0)
    m.ball((0, 1.0, 1.42), (0.75, 0.55, 0.42), r, tex="skin", c2=d, soft="b")
    m.eye((0, 0.62, 2.42), 0.78, iris="#12B7D6", size=0.38, lid="#C41F63", lid_open=1.0)
    # the mouth lies on the upper front slope of the muzzle, tilted 45 degrees so the high camera looks into it
    lip = lambda x, u, out=0.0: Vector((x, 1.4 + (out - u) * 0.7071, 1.68 + (out + u) * 0.7071))
    m.ball(lip(0, 0, -0.05), (0.5, 0.14, 0.27), "#4A0B34", rot=(45, 0, 0), detail=1, tex="glow")
    for i, x in enumerate((-0.27, -0.09, 0.09, 0.27)):  # leaning back 20 degrees more than the mouth, so the roots hug the muzzle
        h = 0.23 if i in (1, 2) else 0.18
        m.box(lip(x, 0.03 + 0.47 * h, 0.1 - 0.17 * h - 0.4 * x * x), (0.165, 0.06, h), BONE, rot=(65, 0, math.degrees(-0.45 * x)), bevel=0.0, tex="bone")
    rope(m, [lip(x, -0.26 + 0.95 * x * x, 0.04 - 0.6 * x * x) for x in (-0.56, -0.38, -0.14, 0.14, 0.38, 0.56)], [0.05, 0.1, 0.115, 0.115, 0.1, 0.05], "#FF5A5F", sides=5, steps=1, tex="skin", c2=r)
    m.lathe((-0.64, 0.5, 3.14), [(0, -0.2), (0.17, -0.06), (0.14, 0.08), (0, 0.36)], "#8DF6FF", rot=(20, 14, 0), sides=6, tex="glow")
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.42, 0.05, 1.05))
        rope(m, [(s * 0.4, 0.05, 1.15), (s * 0.55, 0.12, 0.65), (s * 0.5, 0.2, 0.25)], [0.26, 0.2, 0.22], "#FF8FB8", sides=7, tex="skin", c2=r)
        m.ball((s * 0.52, 0.42, 0.2), (0.34, 0.52, 0.2), "#FF8FB8", rot=(0, 0, -s * 12), detail=1, tex="skin", c2=r)


@S.model(tris=1100)
def Kelpie(m):
    l, d, pk = "#DDB0FF", "#A45CF0", "#FF5FA8"
    kw = dict(tex="scales", c2=d, ts=0.8)
    m.piece("Body", joint=(0, 0, 0.6))
    rope(m, [(0, -0.05, 0.75), (0, -0.05, 1.2), (0, 0.05, 1.85), (0, -0.1, 2.5), (0, -0.2, 3.1)], [0.42, 0.68, 0.92, 0.72, 0.5], l, sides=10, soft="b", **kw)
    for i, (y, z, w) in enumerate(((0.7, 1.25, 0.48), (0.88, 1.6, 0.62), (0.84, 1.98, 0.62), (0.6, 2.34, 0.5))):
        m.ball((0, y - 0.18, z), (w, 0.32, 0.23), "#FFF3D6", rot=(-18 + 16 * i, 0, 0), tex="skin", c2="#FFC9B0", soft="b")
    # kelp: a garland round the shoulders with long blades hanging from it
    g, gd = "#7FD63A", "#1F8A4A"
    ringp = [on((0, -0.12, 2.58), (0.82, 0.86, 0.1), a, 0)[0] + Vector((0, 0, 0.12 * math.cos(math.radians(a * 3)) - 0.16 * math.cos(math.radians(a)))) for a in range(0, 361, 45)]
    rope(m, ringp, [0.2, 0.25] * 4 + [0.2], g, sides=6, steps=1, tex="leaf", c2=gd)
    for i in (0, 1, 3, 5, 7):
        dot(m, (ringp[i] + Vector((0, 0, 0.17)) + ringp[i].normalized() * 0.08, Vector((ringp[i].x, ringp[i].y, 0.9)).normalized()), 0.2, "#F4FF6E", h=0.8, sides=6)
    for a, L, k in ((38, 1.1, 0.5), (-30, 1.45, 0.52), (78, 1.7, 0.56), (-82, 1.75, 0.56), (135, 1.8, 0.6), (-135, 1.8, 0.6)):
        q = math.radians(a)
        o = Vector((math.sin(q), math.cos(q), 0))
        side = Vector((o.y, -o.x, 0))
        p0 = Vector((0, -0.1, 2.6)) + o * 0.72
        pts = [p0, p0 + o * k * 0.75 + Vector((0, 0, -0.3 * L)), p0 + o * k * 1.15 + side * 0.22 + Vector((0, 0, -0.65 * L)), p0 + o * k * 1.8 - side * 0.12 + Vector((0, 0, -L))]
        rope(m, pts, [0.2, 0.33, 0.29, 0.0], g, sides=4, steps=1, flat=0.35, tex="leaf", c2=gd)
    m.piece("Head", joint=(0, -0.15, 3.05))
    m.ball((0, 0.05, 3.5), (0.72, 0.78, 0.62), l, soft="h", **kw)
    rope(m, [(0, 0.5, 3.35), (0, 1.0, 3.2), (0, 1.42, 3.22)], [0.44, 0.3, 0.4], l, sides=8, soft="h", **kw)
    m.torus((0, 1.45, 3.24), 0.26, 0.12, pk, rot=(-72, 0, 0), sides=9, ring=5, tex="skin", c2=d)
    m.ball((0, 1.43, 3.24), (0.24, 0.12, 0.24), "#4A0B44", detail=1, tex="glow")
    for s in (-1, 1):
        m.eye((s * 0.5, 0.42, 3.72), 0.43, iris="#FF9A1F", lid=d, lid_open=0.8, angry=True)
        fan(m, (s * 0.5, -0.12, 3.5), 4, 0.95, 95, pk, (38, 0, 0), thick=0.14, root=0.2, mid=18, flip=s, tex="leaf", c2="#B01E9A")
    fan(m, (0, -0.1, 3.95), 5, 0.85, 120, pk, (22, 0, 0), thick=0.16, root=0.3, mid=90, notch=0.6, tex="leaf", c2="#B01E9A")
    for s in (-1, 1):
        m.piece("Arm" + ("L" if s < 0 else "R"), joint=(s * 0.7, -0.05, 1.75))
        fan(m, (s * 0.72, -0.05, 1.75), 4, 1.15, 90, pk, (45, 0, 0), thick=0.15, root=0.2, flip=s, tex="leaf", c2="#B01E9A")
    m.piece("Tail", joint=(0, -0.05, 0.95))
    rope(m, [(0, -0.05, 1.1), (0.08, 0.3, 0.4), (0.7, 1.1, 0.32), (1.42, 1.1, 0.75), (1.2, 0.85, 1.32), (0.8, 0.9, 0.98)], [0.54, 0.42, 0.34, 0.27, 0.21, 0.1], l, sides=7, **kw)


# ---------------------------------------------------------------------- elites
def coral(m, p, n, size, r, color, k=4, turn=0, **kw):
    """Little branching coral bush: a trunk with k stubby fingers."""
    p, n = Vector(p), Vector(n).normalized()
    x = n.orthogonal().normalized()
    y = n.cross(x)
    kw.setdefault("tex", "skin")
    rope(m, [p - n * r, p + n * size * 0.55, p + n * size, p + n * (size + r * 0.7)], [r * 1.2, r, r * 1.05, r * 0.45], color, steps=1, **kw)
    for i in range(k):
        a = math.radians(turn + i * 360 / k)
        o = x * math.cos(a) + y * math.sin(a)
        b = p + n * size * (0.25 + 0.4 * (i % 2))
        e = b + o * size * 0.42 + n * size * 0.42
        rope(m, [b, b + o * size * 0.33 + n * size * 0.1, e, e + n * r * 0.75], [r * 0.85, r * 0.8, r * 0.85, r * 0.35], color, steps=1, sides=5, **{q: w for q, w in kw.items() if q != "sides"})


@S.model(tris=2000)
def Krabkrush(m):
    r, d, cr = "#FF4A2B", "#C4164F", "#FFE9BE"
    kw = dict(tex="spots", c2="#FFB42E", ts=1.9)
    c, R = (0, 0, 2.85), (2.85, 2.15, 1.45)
    m.piece("Body", joint=(0, 0, 1.6))
    m.ball(c, R, r, soft="b", **kw)
    m.ball((0, 0.4, 2.15), (2.3, 1.85, 1.0), cr, tex="skin", c2="#FFB07A", soft="b")
    for a in (62, 84, 106, 130, 155, 180, -62, -84, -106, -130, -155):
        thorn(m, on(c, R, a, 6), 0.3, 0.8, cr, c2="#FF8A4A")
    # mismatched eyes echo the mismatched claws: a huge stare over the small claw, a squint beside the big one
    rope(m, [(-0.75, 0.95, 3.7), (-1.05, 1.2, 4.6)], [0.52, 0.4], r, sides=7, steps=1, tex="skin", c2=d)
    m.eye((-1.05, 1.35, 5.1), 1.0, iris="#23B7E8", size=0.5)
    rope(m, [(0.8, 1.0, 3.6), (0.95, 1.25, 4.3)], [0.44, 0.34], r, sides=7, steps=1, tex="skin", c2=d)
    m.eye((0.95, 1.35, 4.5), 0.55, iris="#23B7E8", lid=d, lid_open=0.3)
    # underbite: the lower lip juts out and two tusks stand up from it
    m.ball((0, 1.95, 3.1), (1.35, 0.36, 0.55), "#4A0B24", rot=(28, 0, 0), detail=2, tex="glow")
    rope(m, [(-1.35, 1.72, 3.12), (-0.95, 2.08, 2.8), (0, 2.3, 2.62), (0.95, 2.08, 2.8), (1.35, 1.72, 3.12)], [0.12, 0.23, 0.27, 0.23, 0.12], cr, sides=7, tex="skin", c2="#FFB07A")
    for s in (-1, 1):
        thorn(m, ((s * 0.68, 2.27, 2.8), Vector((s * 0.12, 0.05, 1)).normalized()), 0.25, 0.85, BONE, sides=6)
    coral(m, on(c, R, 195, 58)[0], (-0.12, -0.3, 1), 2.0, 0.31, "#FF7AD0", k=5, c2="#B02BE0")
    coral(m, on(c, R, -100, 46)[0], (-0.6, -0.15, 1), 1.5, 0.27, "#FFD23F", k=4, turn=40, c2="#FF7A1A")
    for az, el, k in ((90, 61, 0.5), (116, 45, 0.4), (150, 60, 0.34)):
        dot(m, on(c, R, az, el), k, "#B98CFF", h=0.8, tex="spots", c2="#FFF2FA", ts=2)
    m.piece("ArmR", joint=(2.1, 0.6, 2.9))
    rope(m, [(1.9, 0.5, 2.9), (2.9, 1.3, 2.5), (3.6, 1.55, 3.0), (3.95, 1.4, 3.7)], [0.62, 0.62, 0.7, 0.8], r, sides=9, soft="a", **kw)
    m.ball((4.0, 1.2, 4.5), (1.75, 1.2, 1.5), r, rot=(18, 8, 0), soft="a", **kw)
    rope(m, [(4.9, 1.1, 4.8), (5.75, 0.8, 5.9), (5.45, 0.45, 7.2), (4.5, 0.25, 7.95)], [1.15, 1.0, 0.7, 0.12], r, sides=9, soft="a", **kw)
    rope(m, [(3.1, 1.1, 4.9), (2.25, 0.85, 5.8), (2.4, 0.55, 6.8), (3.2, 0.35, 7.4)], [0.95, 0.75, 0.55, 0.1], r, sides=9, soft="a", **kw)
    rope(m, [(5.5, 0.48, 7.0), (5.2, 0.38, 7.5), (4.4, 0.2, 8.05)], [0.78, 0.58, 0.1], cr, sides=8, soft="a", tex="bone", c2="#FFB07A")
    rope(m, [(2.36, 0.58, 6.65), (2.6, 0.48, 7.05), (3.3, 0.32, 7.5)], [0.63, 0.48, 0.1], cr, sides=8, soft="a", tex="bone", c2="#FFB07A")
    for p, n in (((4.82, 0.95, 5.75), (-1, 0.2, 0.5)), ((4.9, 0.75, 6.4), (-1, 0.2, 0.1)), ((4.85, 0.6, 6.95), (-1, 0.2, -0.3)), ((2.98, 0.95, 5.95), (1, 0.2, 0.4)), ((2.95, 0.72, 6.5), (1, 0.2, 0))):
        thorn(m, (p, Vector(n).normalized()), 0.28, 0.6, cr, sink=0.3)
    for x, z, k in ((-0.55, 0.62, 0.34), (0.5, 0.55, 0.28), (0.0, -0.1, 0.24)):
        dot(m, on((4.0, 1.25, 4.5), (1.75, 1.3, 1.5), x * 50, 22 + z * 40), k, cr, tex="bone", h=0.8)
    m.piece("ArmL", joint=(-2.1, 0.6, 2.8))
    rope(m, [(-1.9, 0.5, 2.8), (-2.9, 1.3, 2.4), (-3.2, 2.0, 3.0)], [0.48, 0.42, 0.48], r, sides=8, soft="a", **kw)
    m.ball((-3.25, 2.1, 3.35), (0.7, 0.58, 0.65), r, soft="a", **kw)
    rope(m, [(-3.6, 2.1, 3.6), (-3.9, 2.0, 4.2), (-3.35, 1.85, 4.7)], [0.46, 0.34, 0.06], cr, sides=7, soft="a", tex="bone", c2="#FFB07A")
    rope(m, [(-2.95, 2.1, 3.6), (-2.6, 2.0, 4.05), (-3.0, 1.85, 4.45)], [0.36, 0.27, 0.06], cr, sides=7, soft="a", tex="bone", c2="#FFB07A")
    for s in (-1, 1):
        q = "L" if s < 0 else "R"
        for piece, ys in (("Leg" + q, (0.6, -0.4)), ("LegB" + q, (-1.3,))):
            m.piece(piece, joint=(s * 1.9, ys[0], 2.4))
            for y in ys:
                rope(m, [(s * 1.8, y * 0.8, 2.4), (s * 2.95, y * 1.3, 3.15), (s * 3.35, y * 1.45, 2.95), (s * 3.75, y * 1.8, 1.3), (s * 4.0, y * 2.0, 0.0)], [0.5, 0.52, 0.5, 0.34, 0.06], r, sides=6, steps=1, tex="stripes", c2=d, ts=1.3)


@S.model(tris=2000)
def Turtank(m):
    g, gd = "#7BDB4C", "#1FA06A"
    sh, sd, co, cr = "#9B5BF0", "#4A1FA8", "#FF6A4D", "#FFE9BE"
    c, R = (0, -0.4, 1.9), (2.85, 2.85, 2.0)
    m.piece("Body", joint=(0, 0, 1.6))
    m.lathe((0, -0.4, 0), [(2.6, 1.6), (2.85, 1.95), (2.62, 2.72), (2.05, 3.35), (1.2, 3.75), (0, 3.9)], sh, sides=18, tex="scales", c2=sd, ts=0.42, soft="b")
    rim = [on((0, -0.4, 1.85), (2.85, 2.85, 0.1), a, 0)[0] for a in range(0, 361, 24)]
    rope(m, rim, 0.42, "#FFD98A", sides=8, steps=1, tex="stripes", c2="#FF9A4A", soft="r")
    m.ball((0, -0.3, 1.35), (2.4, 2.6, 0.75), "#FFF0C8", tex="skin", c2="#FFB07A", soft="u")
    for az, el, h, w in ((-128, 48, 1.7, 0.62), (128, 48, 1.7, 0.62), (-52, 45, 1.25, 0.5), (52, 45, 1.25, 0.5)):
        p, _ = on(c, R, az, el)
        x, y, z = p
        m.lathe((x, y, z - 0.5), [(w * 1.15, 0), (w * 0.9, 0.7), (w * 0.95, h + 0.1), (w * 1.25, h + 0.3), (w * 1.25, h + 0.55), (w * 0.8, h + 0.55), (w * 0.75, h + 0.35)], co, sides=8, tex="skin", c2="#C4205A")
        for i in range(4):
            a = math.radians(i * 90 + 45)
            m.box((x + math.cos(a) * w * 1.03, y + math.sin(a) * w * 1.03, z - 0.5 + h + 0.7), (0.34, 0.34, 0.34), co, rot=(0, 0, i * 90 + 45), bevel=0, tex="skin", c2="#C4205A")
        dot(m, ((x, y + w * 0.88, z - 0.5 + h * 0.72), Vector((0, 1, 0.1)).normalized()), 0.2, "#7DFFF0", h=0.4)
    m.piece("Head", joint=(0, 2.1, 2.0))
    rope(m, [(0, 1.9, 1.9), (0, 2.8, 2.2), (0, 3.6, 2.7)], [0.8, 0.85, 1.0], g, sides=9, tex="scales", c2=gd, soft="h")
    m.ball((0, 3.75, 2.95), (1.43, 1.36, 1.17), g, tex="scales", c2=gd, soft="h")
    snout = ((0, 4.6, 2.62), (1.1, 0.94, 0.72))
    m.ball(*snout, "#D8F27A", tex="skin", c2=g, soft="h")
    for s in (-1, 1):  # half asleep: he has seen worse than you
        m.eye((s * 0.78, 4.27, 3.72), 0.68, iris="#FF7A1A", lid=gd, lid_open=0.25)
    rope(m, [on(*snout, az, el, 0.0)[0] for az, el in ((-62, 6), (-42, 20), (0, 30), (42, 20), (62, 6))], [0.05, 0.1, 0.1, 0.1, 0.05], "#4A0B24", sides=5, tex="plain")
    rope(m, [(0, 4.85, 2.9), (0, 5.36, 3.0), (0, 5.68, 2.76), (0, 5.7, 2.42)], [0.46, 0.52, 0.36, 0.1], cr, sides=7, tex="bone")  # hooked beak
    m.piece("Extra", joint=(0, -0.7, 3.8))
    m.cyl((0, -0.7, 3.95), 1.15, 0.6, "#FFC23A", sides=10, tex="metal", c2="#C46A1A")
    prof = [(0, -1.75), (0.28, -1.55), (0.42, -1.2), (0.62, -1.1), (0.66, -0.7), (0.86, -0.6), (0.88, -0.1), (1.02, 0.0), (0.98, 1.2), (0.92, 1.9), (1.3, 2.25), (1.3, 2.5), (0.95, 2.5), (0.82, 1.2), (0, 1.15)]
    m.lathe((0, -0.55, 4.85), prof, "#FFF3DC", rot=(-52, 0, 0), sides=12, tex="stripes", c2="#FF7AB8", ts=1.4)
    way = Vector((0, math.sin(math.radians(52)), math.cos(math.radians(52))))
    m.lathe((0, -0.55, 4.85), [(0, 1.25), (0.74, 1.3), (0.88, 2.46), (0.96, 2.44), (0.86, 1.18), (0, 1.12)], "#1B3A55", rot=(-52, 0, 0), sides=12, tex="plain")
    m.ball(Vector((0, -0.55, 4.85)) + way * 1.5, 0.5, "#7DFFF0", detail=1, tex="glow")
    for s in (-1, 1):
        q = "L" if s < 0 else "R"
        m.piece("Leg" + q, joint=(s * 1.9, 1.5, 1.4))
        rope(m, [(s * 1.7, 1.4, 1.4), (s * 2.8, 2.1, 1.0), (s * 3.7, 2.4, 0.45), (s * 4.3, 1.9, 0.25)], [0.72, 0.85, 0.72, 0.25], g, sides=9, flat=0.5, tex="scales", c2=gd, soft="l")
        m.piece("LegB" + q, joint=(s * 1.8, -2.0, 1.3))
        rope(m, [(s * 1.6, -1.9, 1.3), (s * 2.5, -2.8, 0.8), (s * 3.0, -3.5, 0.3)], [0.65, 0.68, 0.3], g, sides=9, flat=0.5, tex="scales", c2=gd, soft="l")


# ---------------------------------------------------------------------- boss
def barnacle(m, pn, r, h, glow=False):
    p, n = pn
    m.lathe(p, [(r, -r * 0.4), (r * 0.9, h * 0.22), (r * 0.52, h), (r * 0.34, h * 0.94), (r * 0.3, h * 0.6)], "#FFE6BC", rot=aim(n), sides=7, tex="stripes", c2="#FF9A5A", ts=3)
    if glow:
        dot(m, (Vector(p) + Vector(n) * h * 0.62, n), r * 0.4, "#7DFFF0", h=0.9, sides=5)


def tentacle(m, pts, radii, base, tip, c2, n_suckers, key, front=0.8):
    """Curling arm: colour melts from base to tip, pale suckers follow the inside of the curl."""
    P, R = rope(m, pts, radii, base, sides=10, steps=3, tex="spots", c2=c2, ts=1.7, soft=key)
    k = int(len(P) * 0.52)
    rope(m, P[k:], [r * 1.05 for r in R[k:]], tip, sides=10, steps=1, tex="spots", c2="#C4205A", ts=1.7, soft=key)
    cam = Vector((0, 0.545, 0.839))
    # suckers sit closer together as the arm gets thinner
    i, spots = 2.0, []
    while i < len(P) - 1.5:
        spots.append(int(i))
        i += max(1, (len(P) - 4) / n_suckers)
    for i in spots:
        t = (P[i + 1] - P[i - 1]).normalized()
        bend = P[max(i - 3, 0)] + P[min(i + 3, len(P) - 1)] - 2 * P[i]
        n = bend.normalized() + cam * front if bend.length > 0.05 else cam
        n = (n - t * n.dot(t)).normalized()
        dot(m, (P[i] + n * R[i] * 0.93, n), max(0.2, R[i] * 0.52), "#FFE0CC", h=0.45, sides=7, tex="skin", c2="#FF8FA8")


@S.model(tris=5500, res=1024)
def Krakhan(m):
    v, d, co = "#A63BEB", "#5A1FC4", "#FF6A55"
    kw = dict(tex="spots", c2=d, ts=1.5)
    m.piece("Body", joint=(0, 0, 0))
    m.ball((0, 0, 3.2), (4.0, 3.6, 2.3), v, soft="b", **kw)
    m.piece("Head", joint=(0, 0, 4.6))
    c, R = (0, -0.8, 10.0), (4.7, 4.4, 4.7)
    hv = "#C850F2"
    m.ball((0, 0.1, 6.4), (4.1, 3.8, 3.0), hv, soft="h", **kw)
    m.ball(c, R, hv, soft="h", **kw)
    m.ball((0, 3.2, 5.4), (2.5, 1.2, 1.6), "#D98CFF", tex="skin", c2="#FF7AD0", soft="h")
    for s in (-1, 1):
        m.ball((s * 2.1, 2.7, 8.5), (1.9, 1.5, 1.8), hv, soft="h", **kw)
        m.eye((s * 2.05, 3.45, 8.8), 1.65, look=(-s * 0.08, 1, 1.2), white="#FFE633", iris="#F06A00", slit=True, size=0.62, lid="#6A22D0", lid_open=0.7, angry=True)
        rope(m, [(s * 0.3, 4.0, 9.75), (s * 1.6, 3.4, 10.75), (s * 3.1, 2.65, 11.5), (s * 4.4, 1.4, 11.8)], [0.4, 0.62, 0.55, 0.2], "#6A22D0", sides=6, steps=1, tex="skin", c2="#3A1590")
    crown = [on(c, R, a, 40, 0.1)[0] for a in range(0, 361, 30)]
    rope(m, crown, 0.55, "#FFC98A", sides=6, steps=1, tex="stone", c2="#C4205A", ts=2)
    for i in range(10):
        p, n = on(c, R, i * 36, 43)
        barnacle(m, (p, (n + Vector((0, 0, 0.75))).normalized()), 1.3 if i % 2 == 0 else 0.95, 2.5 if i % 2 == 0 else 1.5, glow=True)
    for az, el, r in ((38, 8, 0.6), (52, 18, 0.45), (-50, 12, 0.62), (-70, 2, 0.45), (0, 14, 0.5)):
        barnacle(m, on(c, R, az, el), r, r * 1.1)
    for az, el, r in ((0, 74, 0.6), (90, 72, 0.45), (180, 70, 0.45), (-90, 72, 0.45), (75, -2, 0.42), (95, 14, 0.55), (-95, -6, 0.5), (-112, 16, 0.6), (120, 2, 0.45), (-16, 28, 0.36), (16, 27, 0.3)):
        dot(m, on(c, R, az, el), r, "#7DFFF0", h=0.4, sides=8)
    m.ball((0, 3.8, 4.9), (1.7, 1.0, 1.25), "#4A0B34", tex="glow")
    rope(m, [(0, 3.3, 6.0), (0, 4.8, 6.1), (0, 5.8, 5.4), (0, 6.0, 4.5)], [1.4, 1.12, 0.62, 0.0], "#FFC02E", sides=9, tex="bone", c2="#FF6A1F", ts=0.7)
    m.piece("Jaw", joint=(0, 2.9, 4.5))
    rope(m, [(0, 2.9, 3.8), (0, 4.9, 3.0), (0, 6.5, 3.1), (0, 7.1, 4.0)], [1.45, 1.25, 0.75, 0.0], "#FFA51F", sides=9, tex="bone", c2="#E84A1F", ts=0.7)
    for x, y, z in ((1.0, 4.5, 3.95), (0.9, 5.4, 3.75), (0.62, 6.2, 3.7)):
        for s in (-1, 1):
            thorn(m, ((s * x, y, z), Vector((s * 0.25, 0.1, 1)).normalized()), 0.24, 0.85, BONE, sink=0.25)
    m.ball((0, 4.9, 4.0), (0.8, 1.4, 0.42), "#FF7AB0", rot=(-4, 0, 0), detail=1, tex="skin", c2="#D93A7C")
    arms = {
        "ArmR": [(2.9, 1.8, 4.2), (5.2, 3.4, 3.2), (7.5, 3.8, 5.0), (8.4, 3.2, 8.0), (7.3, 2.6, 10.6), (5.6, 2.6, 10.7), (5.3, 2.8, 9.3), (6.2, 2.9, 8.8)],
        "ArmL": [(-2.9, 1.8, 4.0), (-5.4, 3.9, 2.7), (-7.9, 5.4, 4.0), (-9.1, 5.4, 6.6), (-8.4, 4.9, 8.9), (-6.8, 4.8, 9.0), (-6.5, 5.0, 7.7), (-7.3, 5.1, 7.2)],
        "LegR": [(1.9, 2.4, 2.7), (3.4, 4.8, 1.5), (5.6, 6.9, 1.15), (7.9, 7.3, 1.3), (9.3, 6.5, 2.7), (8.5, 6.0, 4.0), (7.4, 6.3, 3.4), (7.8, 6.5, 2.7)],
        "LegL": [(-1.9, 2.4, 2.7), (-3.0, 5.0, 1.5), (-3.2, 7.6, 1.15), (-4.9, 9.2, 1.25), (-7.0, 9.0, 2.3), (-7.2, 8.0, 3.6), (-6.0, 7.9, 3.6), (-5.7, 8.3, 2.9)],
        "WingR": [(3.0, 0.0, 3.2), (6.0, 0.4, 1.8), (8.7, -0.3, 1.3), (10.6, -0.9, 2.5), (10.8, -1.2, 4.7), (9.4, -1.2, 5.6), (8.6, -1.1, 4.6), (9.3, -1.0, 3.9)],
        "WingL": [(-3.0, 0.0, 3.2), (-6.0, 0.2, 1.8), (-8.6, 0.6, 1.3), (-10.6, 0.2, 2.6), (-11.0, -0.4, 5.0), (-9.7, -0.6, 6.2), (-8.7, -0.5, 5.3), (-9.3, -0.4, 4.5)],
        "LegBR": [(2.2, -2.2, 2.9), (4.8, -4.4, 1.7), (7.2, -5.6, 1.4), (9.0, -6.6, 3.2), (8.6, -7.0, 6.0), (6.9, -6.8, 6.9), (6.1, -6.6, 5.7), (6.9, -6.5, 5.0)],
        "LegBL": [(-2.2, -2.2, 2.9), (-4.6, -4.6, 1.7), (-6.8, -6.2, 1.4), (-8.8, -6.6, 3.0), (-9.0, -6.8, 5.6), (-7.5, -6.8, 6.8), (-6.4, -6.6, 5.8), (-7.0, -6.5, 5.0)],
    }
    for name, pts in arms.items():
        big = name.startswith("Arm")
        m.piece(name, joint=pts[0])
        radii = [1.5, 1.4, 1.25, 1.05, 0.82, 0.62, 0.46, 0.22]
        tentacle(m, pts, [r * (1.08 if big else 1.0) for r in radii], v, co, d, 9 if big else 7, "t", front=0.9)


S.run()
