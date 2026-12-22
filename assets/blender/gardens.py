"""Gloop Gardens: slime, leaves and bugs. World floor is mid grass green, so nothing here is plain green."""

import math
import os
import sys

import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import INK, shade

S = kit.Set("gardens")
CREAM, TOOTH, MAW, TONGUE = "#FFF0CF", "#FFF7E0", "#4A0F3C", "#FF6FA3"


# ------------------------------------------------------------------ helpers
def rad(a):
    return math.radians(a)


def frame(loc, out):
    """Local x = right, y = out of the face, z = up along the face."""
    o = Vector(out).normalized()
    r = o.cross(Vector((0, 0, 1)))
    r = r.normalized() if r.length > 1e-3 else Vector((1, 0, 0))
    u = r.cross(o).normalized()
    m = Matrix((r, o, u)).transposed().to_4x4()
    m.translation = Vector(loc)
    return m


def on(c, r, az, el, push=0.0):
    """Point and normal on an ellipsoid. az 0 = front (+Y), 90 = right (+X); el = degrees up."""
    a, e = rad(az), rad(el)
    d = Vector((math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), math.sin(e)))
    p = Vector((c[0] + r[0] * d.x, c[1] + r[1] * d.y, c[2] + r[2] * d.z))
    n = Vector((d.x / r[0], d.y / r[1], d.z / r[2])).normalized()
    return p + n * push, n


def claw(m, base, tip, r, color, bend=(0, 0, 0), sides=5, tex="bone", **kw):
    """Curved spike from base to tip; bend pushes its middle sideways."""
    b, t = Vector(base), Vector(tip)
    mid = b.lerp(t, 0.5) + Vector(bend)
    return m.tube([b, mid, t], [r, r * 0.66, 0.0], color, sides=sides, curve=False, tex=tex, **kw)


def spike(m, base, d, r, h, color, sides=5, **kw):
    """Straight cone standing on base, pointing along d."""
    d = Vector(d).normalized()
    kw.setdefault("tex", "bone")
    e = d.to_track_quat("Z", "Y").to_euler()
    return m.cone(Vector(base) + d * h / 2, r, h, color, rot=tuple(math.degrees(x) for x in e), sides=sides, **kw)


LEAF = [0.3, 0.82, 1.0, 0.9, 0.58, 0.0]
PETAL = [0.35, 0.7, 0.95, 1.0, 0.72, 0.0]


def leaf(m, base, tip, width, color, lift=0.0, up=(0, 0, 1), thick=0.16, cup=0.3, shape=LEAF, rib=None, ribr=0.06, **kw):
    """Bent, folded leaf with a real thickness. lift = how high it arches; rib = colour of a raised midrib."""
    b, t, u = Vector(base), Vector(tip), Vector(up).normalized()
    ctrl = (b + t) / 2 + u * lift * 2
    n = len(shape) - 1
    bm, rows, spine = bmesh.new(), [], []
    for i, f in enumerate(shape):
        s = i / n
        p = b * (1 - s) ** 2 + ctrl * 2 * s * (1 - s) + t * s * s
        d = ((ctrl - b) * (1 - s) + (t - ctrl) * s).normalized()
        side = d.cross(u).normalized()
        nn = side.cross(d).normalized()
        w = width / 2 * f
        spine.append(p + nn * thick * 0.5)
        if f < 1e-3:
            rows.append([bm.verts.new(p)])
        else:
            rows.append([bm.verts.new(q) for q in (p - side * w + nn * cup * w, p + nn * thick / 2, p + side * w + nn * cup * w, p - nn * thick / 2)])
    for a, c in zip(rows, rows[1:]):
        for j in range(4):
            q = list(dict.fromkeys([a[j % len(a)], a[(j + 1) % 4 % len(a)], c[(j + 1) % 4 % len(c)], c[j % len(c)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    bm.faces.new(rows[0])
    kw.setdefault("tex", "leaf")
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    if rib:
        m.tube(spine[:-1], [ribr * (1.25 - 0.8 * i / n) for i in range(n)], rib, sides=4, curve=False)
    return m


def flower(m, loc, r, color, mid="#FFD23C", normal=(0, 0, 1), n=5, cup=0.28, thick=0.4, core=0.32, spin=0, **kw):
    """Chunky blossom: one cupped petal star plus a button in the middle."""
    q = Vector(normal).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    q.translation = Vector(loc)
    bm = bmesh.new()
    top, bot = bm.verts.new((0, 0, thick * r * 0.4)), bm.verts.new((0, 0, -thick * r * 0.6))
    ring = []
    for i in range(n * 4):
        a, k = 2 * math.pi * i / (n * 4) + rad(spin), i % 4
        ring.append(bm.verts.new((r * (0.66, 0.95, 1.0, 0.95)[k] * math.cos(a), r * (0.66, 0.95, 1.0, 0.95)[k] * math.sin(a), cup * r * (0.2, 0.85, 1.0, 0.85)[k])))
    for i in range(len(ring)):
        a, b = ring[i], ring[(i + 1) % len(ring)]
        bm.faces.new((top, a, b))
        bm.faces.new((bot, b, a))
    bm.transform(q)
    kw.setdefault("tex", "skin")
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    if core:
        orb(m, q @ Vector((0, 0, thick * r * 0.42)), r * core, mid, u=6, v=4, squash=0.8, tex="skin")
    return m


def orb(m, loc, r, color, u=10, v=7, squash=1.0, **kw):
    """Round ball that stays round for 120 tris (detail=1 looks hexagonal, detail=2 costs 320)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bmesh.ops.scale(bm, vec=(1, 1, squash), verts=bm.verts)
    return m._add(bm, loc, (0, 0, 0), color, **kw)


def oval(m, loc, out, size, slant, color, detail=2, **kw):
    """Flat egg facing `out`: size = (half width, half depth, half height). slant > 0 lifts its +X end."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.transform(frame(loc, out) @ Matrix.Rotation(rad(-slant), 4, "Y"))
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def ring(m, loc, out, rx, rz, thick, slant, color, n=11, sides=5, **kw):
    """Fat oval ring facing `out`, the frame of a knot-hole."""
    q = frame(loc, out) @ Matrix.Rotation(rad(-slant), 4, "Y")
    pts = [q @ Vector((rx * math.cos(2 * math.pi * i / n), 0, rz * math.sin(2 * math.pi * i / n))) for i in range(n)]
    o = (q.to_3x3() @ Vector((0, 1, 0))).normalized()
    bm, rows = bmesh.new(), []
    for i in range(n):
        d = (pts[(i + 1) % n] - pts[i - 1]).normalized()
        x = d.cross(o).normalized()
        rows.append([bm.verts.new(pts[i] + (x * math.cos(2 * math.pi * j / sides) + o * math.sin(2 * math.pi * j / sides)) * thick) for j in range(sides)])
    for i in range(n):
        a, b = rows[i], rows[(i + 1) % n]
        for j in range(sides):
            bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j]))
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def vine(m, points, radii, color, sides=6, **kw):
    """Tube whose rings never twist (the kit's tube pinches where a curve points straight up)."""
    pts = [Vector(p) for p in points]
    bm, rows, x = bmesh.new(), [], None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        x = (x - d * x.dot(d)).normalized() if x else d.orthogonal().normalized()
        y = d.cross(x)
        rows.append([bm.verts.new(p + (x * math.cos(2 * math.pi * j / sides) + y * math.sin(2 * math.pi * j / sides)) * radii[i]) for j in range(sides)])
    for a, b in zip(rows, rows[1:]):
        for j in range(sides):
            bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def floor(m):
    """Press everything made so far flat onto Z = 0, so round bellies do not sink into the ground."""
    for q in m.pieces[m.current]["parts"]:
        for v in q["ob"].data.vertices:
            v.co.z = max(v.co.z, 0.0)


def mini_eye(m, loc, r, look=(0, 1, 0.75), iris="#3A2A6B", size=0.7, white="#FFFFFF", u=8, v=6):
    """Same painted eye as the kit's on a cheaper ball, for tiny faces."""
    d = Vector(look).normalized()
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bm.transform(d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    return m._add(bm, loc, (0, 0, 0), white, tex="eye", c2=iris, eye={"c": Vector(loc), "d": d, "size": size, "slit": False, "pupil": kit._lin(INK)})


def grin(m, loc, w, h, look=(0, 1, 0.35), color=MAW, ell=None, push=0.07, sag=0.25, bow=0.2, dep=0.35, top=5, bottom=0, th=0.3, tr=None, tooth=TOOTH, tongue=TONGUE, lip=None, lipr=0.1, soft="b", frown=False, ltex="plain", lc2=None, spread=0.78):
    """Cartoon mouth: a D-shaped maw bent around the body, teeth along its edges, an optional melted-in lip.
    ell = (centre, radii) of the ellipsoid it hugs, then loc = (az, el) on it. sag = how far the top lip
    droops in the middle (0..1 of h). top / bottom = number of teeth, or a list of (x -1..1, radius, length).
    Without ell, bow = how far the corners wrap back."""
    if ell:
        c0, r0 = Vector(ell[0]), Vector(ell[1])
        loc, look = on(c0, r0, *loc)
    M = frame(loc, look)
    flip = -1 if frown else 1

    def hi(x):
        return flip * h * (0.5 - sag * (1 - x * x))

    def lo(x):
        return flip * h * (0.5 - (1 - x * x) ** 0.6)

    def pt(x, z, y=0.0):
        if not ell:
            return M @ Vector((x * w / 2, y + push - bow * x * x, z))
        q = M @ Vector((x * w / 2, 0, z)) - c0
        d = Vector([q[i] / r0[i] for i in range(3)]).normalized()
        n = Vector([d[i] / r0[i] for i in range(3)]).normalized()
        return c0 + Vector([d[i] * r0[i] for i in range(3)]) + n * (y + push)

    xs = [-1, -0.72, -0.36, 0, 0.36, 0.72, 1]
    line = [(x, hi(x)) for x in xs] + [(x, lo(x)) for x in (0.86, 0.5, 0, -0.5, -0.86)]
    mz = (hi(0) + lo(0)) / 2
    bm = bmesh.new()
    front, back = [bm.verts.new(pt(x, z)) for x, z in line], [bm.verts.new(pt(x, z, -dep)) for x, z in line]
    inner = [bm.verts.new(pt(x * 0.5, mz + (z - mz) * 0.5)) for x, z in line]
    c, cb = bm.verts.new(pt(0, mz)), bm.verts.new(pt(0, mz, -dep))
    for i in range(len(line)):
        j = (i + 1) % len(line)
        bm.faces.new((c, inner[i], inner[j]))
        bm.faces.new((inner[i], front[i], front[j], inner[j]))
        bm.faces.new((front[i], back[i], back[j], front[j]))
        bm.faces.new((cb, back[j], back[i]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, tex="glow", smooth=False)
    if lip:
        pts = [pt(x, z, -push * 0.5) for x, z in line]
        m.tube(pts + [pts[0]], lipr, lip, sides=6, curve=False, soft=soft, tex=ltex, c2=lc2)
    a, b = (lo, hi) if frown else (hi, lo)
    for n, f, sgn in ((top, a, -1), (bottom, b, 1)):
        if not isinstance(n, int):
            for x, tr_, k in n:
                p0, p1 = pt(x, f(x) - sgn * 0.05, 0.03), pt(x, f(x) + sgn * k, 0.12)
                spike(m, p0, p1 - p0, tr_, (p1 - p0).length, tooth)
            continue
        for i in range(n):
            x = 0 if n == 1 else (-1 + 2 * i / (n - 1)) * spread * (1 if sgn < 0 else 0.85)
            k = th * (1 - 0.3 * abs(x)) * (1 if sgn < 0 else 0.8)
            p0, p1 = pt(x, f(x) - sgn * 0.05, 0.03), pt(x, f(x) + sgn * k, 0.1)
            spike(m, p0, p1 - p0, tr or w / max(n, 4) * (0.42 if sgn < 0 else 0.32), (p1 - p0).length, tooth)
    if tongue:
        p, up, o = pt(0.05, lo(0) + h * 0.27 if not frown else hi(0) + h * 0.2, -0.03), pt(0.05, 0.3) - pt(0.05, 0), None
        o = Vector((0, -up.z, up.y)).normalized() * -1
        m.ball(p, (w * 0.25, 0.12, h * 0.22), tongue, detail=1, rot=(math.degrees(math.atan2(o.z, o.y)), 0, 0), tex="skin")
    return m


# ------------------------------------------------------------------ regulars
@S.model(tris=1100)
def Gloopling(m):
    g, d, p = "#D0F43A", "#43C24E", "#B2E838"
    c, r = (0, 0, 1.35), (1.42, 1.32, 1.28)
    m.piece("Body", joint=(0, 0, 0))
    m.ball(c, r, g, tex="goo", c2=d, soft="b")
    m.ball((0, 0, 0.38), (1.85, 1.75, 0.46), p, tex="goo", c2="#35B878", soft="b")
    for a, k, s in ((25, 1.7, 0.5), (75, 1.75, 0.34), (140, 1.7, 0.42), (215, 1.65, 0.52), (300, 1.7, 0.42)):
        m.ball((math.cos(rad(a)) * k, math.sin(rad(a)) * k, 0.25), (s, s, 0.28), p, tex="goo", c2="#35B878", soft="b")
    m.tube([(0.15, -0.2, 2.4), (0.35, -0.45, 3.05), (0.95, -0.6, 3.3)], [0.42, 0.24, 0.16], g, soft="b", tex="goo", c2=d)
    orb(m, (1.12, -0.62, 3.3), 0.36, "#FF5FA8", tex="glow")
    m.eye(on(c, r, -23, 36)[0], 0.46, iris="#8A2BE2")
    m.eye(on(c, r, 24, 33)[0], 0.38, iris="#8A2BE2")
    grin(m, (2, 2), 1.6, 0.85, ell=(c, r), top=5, bottom=2, spread=0.7, th=0.32, lip=p, lipr=0.13, ltex="goo", lc2=d)


@S.model(tris=1100)
def Sprout(m):
    c, r = (0, 0, 1.65), (1.3, 1.25, 1.15)
    o, d = "#FFE7BE", "#F0709F"
    m.piece("Body", joint=(0, 0, 0.6))
    m.lathe((0, 0, 0), [(0, 0.5), (0.75, 0.58), (1.2, 1.05), (1.33, 1.6), (1.18, 2.15), (0.8, 2.6), (0.45, 2.95), (0.32, 3.3)], o, sides=20, tex="wood", c2=d, ts=0.7, soft="b")
    m.tube([(0, 0, 2.9), (0, -0.05, 3.5)], [0.42, 0.26], "#C8F06A", soft="b")
    for s in (-1, 1):
        leaf(m, (s * 0.05, -0.05, 3.25), (s * 2.35, -0.35, 2.75), 1.25, "#8FE02E", lift=0.95, c2="#1FA85C", rib="#E9FFA0", ribr=0.08)
        m.eye(on(c, r, s * 23, 34)[0], 0.45, iris="#2FA84F", lid="#F58DB4", lid_open=0.75, angry=True)
    leaf(m, (0, -0.1, 3.2), (0.1, -1.35, 4.0), 0.8, "#A6EC3A", lift=0.35, c2="#1FA85C")
    grin(m, (0, 1), 1.35, 0.78, ell=(c, r), top=0, lip="#FBB79A", lipr=0.1)
    for s in (-1, 1):
        m.box(on(c, r, s * 6, 8, 0.12)[0], (0.27, 0.14, 0.34), TOOTH, bevel=0.04, tex="bone", rot=(-4, 0, -s * 6))
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Leg" + side, joint=(s * 0.5, 0, 0.8))
        m.ball((s * 0.55, 0, 0.75), (0.3, 0.3, 0.42), "#F58DB4", tex="wood", c2="#C23E86", soft="l")
        m.ball((s * 0.6, 0.2, 0.3), (0.42, 0.6, 0.32), "#F58DB4", tex="wood", c2="#C23E86", soft="l")
        for k in (-1, 0, 1):
            m.tube([(s * 0.6 + k * 0.2, 0.5, 0.25), (s * 0.6 + k * 0.32, 1.0, 0.16)], [0.17, 0.09], "#F58DB4", c2="#C23E86", soft="l", tex="wood")


@S.model(tris=1100)
def Thornback(m):
    c, r = (0, -0.3, 1.25), (1.5, 1.75, 1.15)
    v, d = "#7A35D8", "#3E1A9C"
    m.piece("Body", joint=(0, 0, 0.6))
    m.ball(c, r, v, tex="fur", c2=d, soft="b")
    m.ball((0, 1.2, 1.1), (1.02, 0.8, 0.82), CREAM, tex="fur", c2="#FFC79A", soft="b")
    m.ball((0, 1.75, 1.22), (0.5, 0.45, 0.32), CREAM, tex="fur", c2="#FFC79A", soft="b")
    m.ball((0, 2.0, 0.66), (0.86, 0.72, 0.34), CREAM, tex="fur", c2="#FFC79A", soft="jaw")
    m.ball((0, 1.98, 0.93), (0.72, 0.56, 0.16), MAW, detail=2, tex="glow")
    orb(m, (0, 2.16, 1.4), 0.27, "#FF4F7E", u=8, v=6)
    for s in (-1, 1):
        m.eye((s * 0.5, 1.6, 1.62), 0.47, look=(s * -0.45, 1, 0.55), iris="#E0362F")
        spike(m, (s * 0.44, 2.42, 0.78), (s * 0.12, 0.1, 1), 0.17, 0.62, TOOTH)
    for el, n, a0, h, w in ((8, 10, 62, 1.0, 0.32), (34, 9, 52, 1.15, 0.34), (60, 6, 40, 1.2, 0.36)):
        for i in range(n):
            az = a0 + (360 - 2 * a0) * i / (n - 1)
            p, nn = on(c, r, az, el, -0.12)
            spike(m, p, nn + Vector((0, -0.55, 0.12)), w, h, "#FF8CC8" if (i + n) % 2 else "#D08CFF", c2="#8B2BD0")
    spike(m, (0, -0.3, 2.3), (0, -0.4, 1), 0.36, 1.2, "#FF7FC0", c2="#8B2BD0")
    for s in (-1, 1):
        for b, y in (("", 0.75), ("B", -1.2)):
            m.piece("Leg" + b + ("L" if s < 0 else "R"), joint=(s * 0.8, y, 0.75))
            m.ball((s * 1.15, y + 0.14, 0.32), (0.42, 0.5, 0.34), "#F7A08A", tex="fur", c2="#D9607A", soft="l")
            for k in (-1, 0, 1):
                spike(m, (s * 1.15 + k * 0.23, y + 0.5 - abs(k) * 0.08, 0.24), (k * 0.35, 1, -0.12), 0.11, 0.34, TOOTH, sides=4)
            m.ball((s * 0.92, y, 0.75), (0.36, 0.34, 0.42), v, tex="fur", c2=d, soft="l")


@S.model(tris=1100)
def Buzzer(m):
    y, d, k = "#FFC91F", "#F07A12", "#5A2A7A"
    c, r = (0, 1.05, 2.8), (1.42, 1.2, 1.32)
    m.piece("Body", joint=(0, 0.5, 2.7))
    m.ball(c, r, y, tex="fur", c2=d, soft="b")
    m.ball((0, 0.2, 2.9), (1.56, 0.72, 1.46), "#FFF6E0", tex="fur", c2="#FFDDA0", soft="b")
    for s in (-1, 1):
        e, n = on(c, r, s * 47, 37, 0.0)
        o = Vector((s * 0.5, 1, 0.8))
        oval(m, e, o, (0.78, 0.42, 0.5), s * 30, "#8A4DFF", tex="scales", c2="#4A1FB8", ts=2.6)
        q = frame(e, o)
        m.ball(q @ Vector((0.14, 0.38, 0.18)), (0.2, 0.12, 0.17), "#FFFFFF", detail=1, tex="glow")
        m.tube([(s * 0.4, 0.95, 3.9), (s * 0.65, 1.15, 4.6), (s * 1.2, 1.5, 4.75)], [0.14, 0.12, 0.11], k, sides=4)
        orb(m, (s * 1.3, 1.58, 4.75), 0.26, k, u=6, v=5)
        for yy, x in ((1.2, 0.65), (0.3, 0.8)):
            m.tube([(s * x, yy, 1.95), (s * (x + 0.15), yy + 0.1, 1.55), (s * (x + 0.05), yy + 0.4, 1.3)], [0.17, 0.15, 0.12], k, sides=5, curve=False)
    grin(m, (0, 3), 1.7, 1.0, ell=(c, r), top=[(-0.52, 0.2, 0.42), (0, 0.23, 0.5), (0.52, 0.2, 0.42)], sag=0.1, lip=d, lipr=0.1, ltex="fur")
    m.piece("Tail", joint=(0, -0.1, 2.75))
    m.ball((0, -1.1, 2.75), (1.42, 1.5, 1.32), y, tex="stripes", c2=k, ts=0.8, soft="t")
    m.tube([(0, -2.1, 2.8), (0, -2.8, 2.95), (0, -3.9, 4.1)], [0.68, 0.5, 0.0], "#FF6FA8", sides=8, tex="shell", c2="#B3246E", ts=1.6)
    for s in (-1, 1):
        m.piece("Wing" + ("L" if s < 0 else "R"), joint=(s * 0.55, 0.25, 4.0))
        leaf(m, (s * 0.45, 0.25, 4.0), (s * 3.2, 0.1, 4.65), 1.7, "#D9F7FF", lift=0.15, cup=0.12, thick=0.12, shape=[0.35, 0.75, 1.0, 1.0, 0.7, 0], c2="#79BDF2")
        leaf(m, (s * 0.45, 0.0, 3.97), (s * 2.5, -1.5, 4.3), 1.2, "#C3EEFF", lift=0.12, cup=0.12, thick=0.12, shape=[0.35, 0.75, 1.0, 1.0, 0.7, 0], c2="#79BDF2")


@S.model(tris=1100)
def Spitpod(m):
    g, d = "#DDF03A", "#58B93A"
    out, up = Vector((0, 0.8, 0.6)), Vector((0, -0.6, 0.8))
    xs = (-2.1, -1.6, -0.9, 0, 0.9, 1.6, 2.1)
    rs = (0.14, 0.55, 0.9, 1.02, 0.9, 0.55, 0.14)

    def path(x, a=0.0, b=0.0):
        k = 1 - abs(x) / 2.3
        return Vector((x, 0, 1.75 + 0.3 * x * x)) + (out * a + up * b) * min(1.0, 0.1 + 1.5 * k)

    m.piece("Body", joint=(0, 0, 1.0))
    m.tube([path(x) for x in xs], rs, g, sides=12, tex="skin", c2=d, soft="b")
    for sgn, c in ((1, g), (-1, "#C4E62E")):
        m.tube([path(x, 0.78, 0.68 * sgn) for x in xs], [0.14, 0.22, 0.25, 0.27, 0.25, 0.22, 0.14], c, sides=8, tex="skin", c2=d, soft="b")
    m.tube([path(x, 0.3) for x in xs[1:-1]], [0.32, 0.68, 0.8, 0.68, 0.32], "#A81E62", sides=8, tex="glow")
    for s in (-1, 1):  # backs the gap between the middle pea and the lower lip
        m.ball(path(s * 0.42, 0.68, -0.33), (0.3, 0.24, 0.24), "#A81E62", detail=1, tex="glow")
    for x, k, a in ((-1.42, 0.31, 0.95), (-0.82, 0.42, 1.0), (0, 0.56, 1.2), (0.82, 0.42, 1.0), (1.42, 0.31, 0.95)):
        orb(m, path(x, a), k, "#B4F79A", u=9, v=6, tex="skin", c2="#55CF86")
    for x in (-1.12, -0.44, 0.44, 1.12):
        spike(m, path(x, 0.95, 0.62), out * 0.45 - up, 0.17, 0.5, TOOTH)
    for s in (-1, 1):
        m.eye((s * 0.5, -0.05, 3.05), 0.48, iris="#D6249A", lid="#A7D22A", angry=True, lid_open=0.75)
    q = path(-1.95)
    vine(m, [q + Vector((x, 0, 0)) + up * z for x, z in ((0.1, -0.1), (-0.35, 0.3), (-0.62, 0.85), (-0.5, 1.42), (-0.02, 1.7), (0.45, 1.5), (0.52, 1.12))],
         [0.26, 0.25, 0.23, 0.21, 0.19, 0.17, 0.13], "#8AD436", sides=6, tex="wood", c2="#3E9E4A")
    for a in (-70, 10, 90):
        q = path(-1.95)
        leaf(m, q + Vector((-0.08, 0, 0.1)), q + Vector((0.55, math.cos(rad(a)) * 0.75, 0.1 + math.sin(rad(a)) * 0.6)), 0.5, "#6FC72E", lift=0.1, c2="#1F8F4E", shape=[0.5, 1, 0.7, 0])
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.55, 0, 1.15))
        w, w2 = "#FFD9A0", "#E0785A"
        m.tube([(s * 0.5, 0, 1.25), (s * 0.75, 0.0, 0.7), (s * 0.8, 0.1, 0.3)], [0.36, 0.3, 0.36], w, tex="wood", c2=w2, soft="l")
        for a in (-55, 0, 55):
            q = Vector((math.sin(rad(a + s * 12)), math.cos(rad(a + s * 12)), 0))
            m.tube([Vector((s * 0.8, 0.1, 0.32)), Vector((s * 0.8, 0.1, 0.2)) + q * 0.5, Vector((s * 0.8, 0.1, 0.14)) + q * 0.95], [0.26, 0.2, 0.1], w, tex="wood", c2=w2, soft="l")


@S.model(tris=1100)
def Snagroot(m):
    w, d = "#D9803E", "#7A2C40"
    c, r = (0, 0, 1.9), (1.16, 1.16, 1.7)
    m.piece("Body", joint=(0, 0, 0.9))
    m.lathe((0, 0, 0), [(0.85, 0.7), (1.28, 0.95), (1.1, 1.5), (1.06, 2.2), (1.2, 2.95), (1.05, 3.08)], w, sides=11, tex="wood", c2=d, smooth=False)
    m.cyl((0, 0, 3.04), 0.95, 0.16, "#FFE3A8", sides=11, bevel=0.0)
    m.cyl((0, 0, 3.07), 0.66, 0.16, "#F0A552", sides=9, bevel=0.0)
    m.cyl((0, 0, 3.10), 0.42, 0.16, "#FFE3A8", sides=7, bevel=0.0)
    for a, h, k in ((-52, 0.9, 0.34), (-14, 1.45, 0.42), (28, 1.05, 0.36), (66, 0.6, 0.3)):
        q = Vector((math.sin(rad(a)), -math.cos(rad(a)), 0))
        spike(m, q * 1.0 + Vector((0, 0, 2.7)), q * 0.22 + Vector((0, 0, 1)), k, h + 0.35, w, sides=5, tex="wood", c2=d, smooth=False)
    m.tube([(0.5, 0.05, 3.0), (0.6, 0.1, 3.5)], [0.2, 0.17], CREAM, sides=6, tex="skin")
    m.lathe((0.62, 0.12, 3.42), [(0.25, 0.02), (0.72, -0.02), (0.68, 0.22), (0.42, 0.46), (0, 0.56)], "#2FDCC6", rot=(-16, 8, 0), sides=9, tex="spots", c2="#E9FFF4", ts=1.2)
    for x, k, sl in ((-0.62, 0.86, -26), (0.52, 1.24, 24)):
        o = (x * 0.45, 1, 0.62)
        q = Vector((x, 1.04, 2.76))
        ring(m, q, o, 0.46 * k, 0.27 * k, 0.13 * k, sl, "#F2A860", tex="wood", c2="#B5583A", smooth=False)
        oval(m, q + Vector(o).normalized() * 0.05, o, (0.45 * k, 0.14, 0.255 * k), sl, "#FFC83A", tex="glow")
    grin(m, (0, -5), 2.05, 1.05, ell=(c, r), push=0.16, top=[(-0.68, 0.22, 0.48), (-0.14, 0.27, 0.62), (0.55, 0.17, 0.38)], sag=0.05, tooth="#FFE3A8")
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Arm" + side, joint=(s * 0.95, 0, 2.35))
        m.tube([(s * 0.9, 0, 2.35), (s * 1.6, 0.05, 2.45), (s * 2.0, 0.45, 1.95), (s * 1.95, 0.9, 1.75)], [0.3, 0.25, 0.24, 0.27], w, tex="wood", c2=d, soft="a")
        for a in (-40, 5, 50):
            q = Vector((math.sin(rad(a)), math.cos(rad(a)), 0.1))
            claw(m, Vector((s * 1.95, 0.9, 1.75)), Vector((s * 1.95, 0.9, 1.65)) + q * 0.75, 0.14, w, bend=(0, 0, 0.12), tex="wood", c2=d, sides=4)
        leaf(m, (s * 1.65, 0.05, 2.6), (s * 2.0, -0.5, 3.15), 0.5, "#B6F03C", c2="#2FA84F", lift=0.12, shape=[0.3, 1, 0.8, 0])
        m.piece("Leg" + side, joint=(s * 0.55, 0, 1.0))
        m.tube([(s * 0.55, 0, 1.15), (s * 0.75, 0.05, 0.65), (s * 0.85, 0.15, 0.32)], [0.42, 0.36, 0.4], w, tex="wood", c2=d, soft="l")
        for a in (-60, 0, 60):
            q = Vector((math.sin(rad(a + s * 15)), math.cos(rad(a + s * 15)), 0))
            m.tube([Vector((s * 0.85, 0.15, 0.34)), Vector((s * 0.85, 0.15, 0.22)) + q * 0.5, Vector((s * 0.85, 0.15, 0.14)) + q * 1.0], [0.28, 0.21, 0.1], w, tex="wood", c2=d, soft="l")


@S.model(tris=1100)
def Shroomer(m):
    red, st = "#FF3B30", "#FFEFCB"
    c, r = (0, 0.05, 1.75), (1.0, 0.98, 1.4)
    m.piece("Body", joint=(0, 0, 0.9))
    m.ball(c, r, st, tex="skin", c2="#F7C08A", soft="b")
    m.ball((0, 0.0, 1.15), (1.1, 1.05, 0.62), st, tex="skin", c2="#F7C08A", soft="b")
    tilt = (31, 0, 0)
    m.lathe((0, -0.42, 2.6), [(0.4, -0.1), (1.58, -0.14), (1.78, 0.1), (1.66, 0.52), (1.18, 1.02), (0.6, 1.25), (0, 1.32)], red, rot=tilt, sides=15, tex="spots", c2="#FFF6E0", ts=0.85)
    m.lathe((0, -0.42, 2.6), [(0.3, -0.24), (1.46, -0.21), (1.46, 0.0), (0, 0.0)], "#FFB4A0", rot=tilt, sides=15, tex="plain")
    for s in (-1, 1):
        m.eye((s * 0.58, 0.9, 2.26), 0.46, iris="#1E8FE0", lid="#FFC49A", sad=True, lid_open=0.62)
    grin(m, (0, 3), 0.95, 0.62, ell=(c, r), top=0, bottom=[(0.3, 0.16, 0.34)], sag=0.45, frown=True, tongue=None, push=0.12)
    m.ball(on(c, r, 0, -12, 0.02)[0], (0.46, 0.24, 0.16), "#FF9E86", tex="skin", c2="#F0705E", soft="b")
    for s in (-1, 1):
        y, y2 = "#FFC22E", "#E8791A"
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.55, 0, 1.0))
        m.tube([(s * 0.55, -0.02, 1.1), (s * 0.66, 0.0, 0.55)], [0.42, 0.46], y, sides=10, tex="skin", c2=y2, soft="l")
        m.ball((s * 0.7, 0.38, 0.46), (0.52, 0.82, 0.42), y, tex="skin", c2=y2, soft="l")
        sole = [(0.6 * math.sin(rad(36 * i)), 1.0 * math.cos(rad(36 * i))) for i in range(10)]
        m.plate((s * 0.7, 0.3, 0.15), sole, 0.3, "#C23A3A", rot=(-90, 0, 0), tex="skin")
        m.torus((s * 0.57, -0.02, 0.95), 0.44, 0.11, "#C23A3A", sides=9, ring=4)


@S.model(tris=1100)
def Snailrod(m):
    f, d, sh = "#FFAE4A", "#E8553F", "#2E86FF"
    m.piece("Body", joint=(0, 0, 0.4))
    m.tube([(0, -2.5, 0.2), (0, -1.5, 0.42), (0, 0.2, 0.5), (0, 1.35, 0.62)], [0.1, 0.55, 0.78, 0.6], f, sides=10, tex="skin", c2=d, soft="b")
    m.ball((0, -0.3, 0.2), (1.12, 1.75, 0.24), "#FFD08A", tex="skin", c2=d, soft="b")
    floor(m)
    wheel = (0, 90, 0)
    m.lathe((0, -0.6, 1.8), [(0, -0.74), (0.6, -0.74), (1.12, -0.6), (1.42, -0.3), (1.42, 0.3), (1.12, 0.6), (0.6, 0.74), (0, 0.74)], sh, rot=wheel, sides=16, tex="shell", c2="#3A2BC4")
    m.lathe((0, -0.6, 1.8), [(1.2, -0.2), (1.52, -0.2), (1.52, 0.2), (1.2, 0.2)], "#FFF3D6", rot=wheel, sides=16, tex="plain")
    for s in (-1, 1):
        pts = []
        for i in range(12):
            t, k = rad(-40 + i * 48), 0.14 + 1.0 * i / 11
            pts.append((s * (0.75 if k < 0.6 else 0.75 - 0.27 * (k - 0.6)), -0.6 + k * math.sin(t), 1.8 + k * math.cos(t)))
        m.tube(pts, [0.12] + [0.14] * 10 + [0.09], "#FFF3D6", sides=4, curve=False)
        m.tube([(s * 0.55, -0.5, 0.55), (s * 1.0, -1.5, 0.75), (s * 1.12, -2.3, 1.25)], [0.2, 0.23, 0.3], "#D5DCEB", sides=6, curve=False, tex="metal", c2="#8A90B8")
        spike(m, (s * 1.12, -2.28, 1.24), (0, -0.8, 0.5), 0.24, 0.95, "#FFB81F", tex="glow", sides=5)
    c, r = (0, 1.65, 1.35), (0.86, 0.78, 0.75)
    m.piece("Head", joint=(0, 1.2, 0.8))
    m.ball(c, r, f, tex="skin", c2=d, soft="h")
    m.tube([(0, 1.0, 0.65), (0, 1.5, 1.0)], [0.62, 0.7], f, tex="skin", c2=d, soft="h")
    for s in (-1, 1):
        m.tube([(s * 0.35, 1.5, 1.8), (s * 0.5, 1.6, 2.35), (s * 0.56, 1.75, 2.8)], [0.27, 0.2, 0.24], f, tex="skin", c2=d, soft="h")
        m.eye((s * 0.58, 1.9, 2.95), 0.47, iris="#19A35B", lid="#E8553F", angry=True, lid_open=0.6)
    grin(m, (0, 8), 1.25, 0.6, ell=(c, r), top=5, bottom=0, th=0.24, lip="#FFC97A", lipr=0.08)


# ------------------------------------------------------------------ elites
def gloop_baby(m, at, k, color, c2, look, group, drip=1.0):
    """One-eyed baby slime, k = size. Colours are its own soft group, so it stays a separate blob."""
    a = Vector(at)
    q = Vector((look[0], look[1], 0)).normalized()
    m.ball(a + Vector((0, 0, k * 0.55)), (k, k, k * 0.86), color, tex="goo", c2=c2, soft=group, ts=1.4)
    m.ball(a + Vector((0, 0, k * 0.12)), (k * 1.3, k * 1.3, k * 0.3), color, tex="goo", c2=c2, soft=group, ts=1.4)
    m.tube([a + Vector((0, 0, k * 1.2)), a + Vector((k * 0.1, -k * 0.2, k * 1.65)), a + Vector((k * 0.45, -k * 0.2, k * 1.85))], [k * 0.34, k * 0.24, k * 0.16], color, tex="goo", c2=c2, soft=group)
    mini_eye(m, a + q * k * 0.72 + Vector((0, 0, k * 0.88)), k * 0.5, look=(q.x, q.y, 0.8), iris=c2)
    side = Vector((q.y, -q.x, 0))
    m.ball(a + q * k * 1.0 + Vector((0, 0, k * 0.32)), (k * 0.36, k * 0.14, k * 0.13), MAW, detail=1, tex="glow", rot=(0, 0, -math.degrees(math.atan2(q.x, q.y))))
    for e in (-1, 1):
        spike(m, a + q * k * 1.1 + side * k * 0.17 * e + Vector((0, 0, k * 0.44)), (0, 0, -1), k * 0.09, k * 0.24, TOOTH, sides=4)


@S.model(tris=2000)
def MamaGloop(m):
    g, d, pud = "#FF86BE", "#C044C4", "#F25CA2"
    c, r = (0, 0, 3.1), (2.95, 2.75, 2.7)
    h, hr = (0, -0.15, 5.0), (2.05, 1.95, 1.7)
    m.piece("Body", joint=(0, 0, 0))
    m.ball(c, r, g, tex="goo", c2=d, soft="b")
    m.ball(h, hr, g, tex="goo", c2=d, soft="b")
    m.ball((0, 0, 0.75), (3.75, 3.5, 0.9), pud, tex="goo", c2="#9A35C9", soft="b")
    for a, k, s in ((35, 3.4, 0.95), (100, 3.4, 0.8), (165, 3.5, 0.9), (235, 3.3, 1.0), (300, 3.5, 0.75)):
        m.ball((math.cos(rad(a)) * k, math.sin(rad(a)) * k, 0.45), (s, s, 0.5), pud, tex="goo", c2="#9A35C9", soft="b")
    floor(m)
    for s in (-1, 1):
        p = on(h, hr, s * 25, 3, 0.14)[0]
        m.eye(p, 0.82, iris="#7A2BE0", lid="#B02A9A", lid_open=0.68, angry=True)
        for a in (22, 58):
            q = Vector((s * math.cos(rad(a)), 0.25, math.sin(rad(a)))).normalized()
            claw(m, p + q * 0.74, p + q * 1.42 + Vector((0, 0.12, 0.1)), 0.17, "#5A1470", sides=4, tex="plain")
    grin(m, (0, 13), 3.3, 1.55, ell=(c, r), push=0.12, top=6, bottom=2, th=0.62, lip="#E0308A", lipr=0.26, ltex="goo", lc2="#A81E8C", dep=0.7, spread=0.72)
    m.torus((0, -0.4, 6.12), 1.62, 0.2, "#8BDB35", rot=(10, 0, 0), sides=14, ring=4, tex="leaf", c2="#2FA04F")
    cols = [("#FFF8EA", "#FFC61F"), ("#FFD02E", "#F0702A"), ("#A566FF", "#FFE46B")]
    for i in range(7):
        a = i * 360 / 7
        p = Vector((1.68 * math.sin(rad(a)), -0.4 + 1.66 * math.cos(rad(a)), 6.2 + 0.3 * math.cos(rad(a))))
        n = Vector((math.sin(rad(a)), math.cos(rad(a)) + 0.1, 1.15))
        flower(m, p + n * 0.12, 0.74 if i % 2 == 0 else 0.62, cols[i % 3][0], cols[i % 3][1], normal=n, spin=i * 40, c2=shade(cols[i % 3][0], 0.82), core=0.36)
    p, _ = on(c, r, 88, 36, -0.1)
    gloop_baby(m, p, 0.78, "#B8F03A", "#2FA05A", (0.5, 1), "b1")
    gloop_baby(m, (-2.35, 2.35, 0.95), 0.72, "#FFE34A", "#E8842A", (-0.25, 1), "b2")
    m.piece("Extra", joint=(0, -0.35, 6.4))
    gloop_baby(m, (0, -0.35, 6.45), 0.9, "#6FE6E0", "#2B6FD6", (0.05, 1), "b3")
    for s in (-1, 1):
        m.piece("Arm" + ("L" if s < 0 else "R"), joint=(s * 2.35, 0.3, 3.7))
        hand = Vector((s * 3.95, 1.95, 3.5))
        m.tube([(s * 2.2, 0.3, 3.7), (s * 3.3, 0.55, 3.15), (s * 3.85, 1.2, 3.15), hand], [0.72, 0.6, 0.5, 0.45], g, sides=10, tex="goo", c2=d, soft="a")
        orb(m, hand, 0.78, g, u=9, v=6, tex="goo", c2=d)
        for a in (-62, 0, 62):
            q = Vector((math.sin(rad(a - s * 10)), math.cos(rad(a - s * 10)), 0.35)).normalized()
            orb(m, hand + q * 0.95, 0.42, "#FFA6CE", u=7, v=5, tex="goo", c2=d)
        m.ball((s * 3.5, 0.85, 2.5), (0.28, 0.28, 0.5), pud, tex="goo", c2=d, soft="a")


@S.model(tris=2000)
def HedgeHulk(m):
    g, g2, wood = "#EEFB6E", "#E2F25C", "#B5623F"
    kw = dict(tex="fur", c2="#A2CF36", ts=1.6)
    bloom = dict(tex="fur", c2="#E0486A", ts=1.6)  # shoulders and topknot are blossom bushes
    coral = "#FF9A5C"
    c, r = (0, -0.25, 4.75), (2.55, 1.75, 1.75)

    def planter(at, w, h, turn):
        x, y, _ = at
        m.box((x, y, h * 0.45), (w * 0.86, w * 0.86, h * 0.9), "#FFF3DC", rot=(0, 0, turn), taper=1.14, bevel=0, tex="wood", c2="#F0C79C", ts=0.8)
        m.box((x, y, h * 0.9), (w * 1.1, w * 1.1, h * 0.24), "#FF9CC6", rot=(0, 0, turn), bevel=0.1, tex="wood", c2="#E0589A", ts=0.8)

    m.piece("Body", joint=(0, -0.6, 2.4))
    m.ball(c, r, g, soft="b", **kw)
    m.box((0, -0.1, 3.7), (3.3, 2.5, 1.7), g, bevel=0.5, soft="b", **kw)
    m.ball((0, -0.85, 2.45), (1.6, 1.25, 1.2), g2, soft="b", **kw)
    for az, el, k, i in ((-125, 45, 0.74, 0), (180, 62, 0.82, 1), (135, 48, 0.7, 2)):
        p, n = on(c, r, az, el, 0.05)
        flower(m, p, k, ("#FF6FB2", "#FFF4E4", "#FF9ACB")[i], normal=n, c2="#C2308C" if i != 1 else "#FFC2D8")
    m.piece("Head", joint=(0, 1.0, 5.4))
    hc, hr = (0, 1.6, 5.65), (1.42, 1.2, 1.25)
    m.ball(hc, hr, g, soft="h", **kw)
    m.ball((0, 2.35, 5.1), (1.2, 0.85, 0.8), "#FFFBD6", tex="fur", c2="#EDF29A", ts=1.1, soft="h")
    m.box((0, 2.25, 6.52), (2.4, 0.85, 0.36), "#8FC23A", rot=(24, 0, 0), bevel=0.14, tex="fur", c2="#4F9A3C", ts=1.1)
    m.cyl((0, 1.25, 7.1), 0.19, 0.9, wood, sides=6, tex="wood", c2="#5A2438")
    m.ball((0, 1.2, 7.8), 0.82, coral, soft="top", **bloom)
    for s in (-1, 1):
        m.eye((s * 0.7, 2.55, 6.0), 0.68, iris="#FF6A1A", white="#FFF6B0")
        if s > 0:
            flower(m, (s * 1.42, 1.6, 6.05), 0.6, "#FF6FB2", normal=(s, 0.3, 0.7), c2="#C2308C")
    grin(m, (0, 6), 2.0, 0.85, ell=((0, 2.35, 5.0), (1.2, 0.9, 0.8)), top=0, tongue=None, push=0.05, sag=0.1)
    for i in range(5):  # a garden-fence grin
        x = (i - 2) * 0.34
        q, n = on((0, 2.35, 5.0), (1.2, 0.9, 0.8), math.degrees(math.asin(x / 1.2)) * 1.05, 9, 0.1)
        m.plate(q, [(-0.145, -0.3), (0.145, -0.3), (0.145, 0.17), (0, 0.33), (-0.145, 0.17)], 0.12, "#FFFDF2", rot=(-6, 0, -x * 40), tex="wood", c2="#E8D9C0")
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Arm" + side, joint=(s * 2.2, 0.0, 5.0))
        sc, sr = (s * 2.75, 0.0, 5.05), (1.25, 1.2, 1.2)
        m.ball(sc, sr, coral, soft="a", **bloom)
        m.cyl((s * 3.05, 0.35, 3.85), 0.36, 1.2, wood, rot=(16, s * -12, 0), sides=8, tex="wood", c2="#5A2438")
        m.ball((s * 3.25, 0.65, 2.95), (1.0, 1.0, 1.0), g, soft="a2", **kw)
        m.ball((s * 3.32, 0.85, 1.95), (1.12, 1.12, 0.5), g2, soft="a2", **kw)
        planter((s * 3.35, 0.95, 0.0), 2.05, 1.7, s * -6)
        for az, el, k, i in ((s * 95, 38, 0.72, 0), (s * 20, 45, 0.6, 1), (s * 160, 48, 0.64, 2)):
            p, n = on(sc, sr, az, el, 0.05)
            flower(m, p, k, ("#FFF4E4", "#FFF4E4", "#FFE27A")[i], mid="#FFC21F" if i < 2 else "#E0486A", normal=n, spin=az, c2="#FFD0B8")
        m.piece("Leg" + side, joint=(s * 0.95, -0.85, 2.0))
        m.cyl((s * 1.05, -0.8, 1.75), 0.36, 0.9, wood, sides=8, tex="wood", c2="#5A2438")
        m.ball((s * 1.12, -0.7, 1.45), (0.95, 0.95, 0.6), g2, soft="l", **kw)
        planter((s * 1.15, -0.65, 0.0), 1.65, 1.25, 0)


# ------------------------------------------------------------------ boss
def trap(m, hinge, yaw, pitch, L, W, D, upper, outer, inner, lip, lipr, teeth, th, tr, n=18, k=5, wall=0.14, soff=0.0, sides=6, otex="spots", oc2=None, ic2=None, ots=1.0, glands=(), gr=0.5, skip=()):
    """One flytrap lobe: a deep half shell growing forward from its hinge, pink lining, fat lip, long curved
    teeth. Returns its matrix (x right, y towards the tip, z up) so more can be placed on it."""
    M = Matrix.Translation(Vector(hinge)) @ Matrix.Rotation(rad(yaw), 4, "Z") @ Matrix.Rotation(rad(pitch), 4, "X")
    sg = 1 if upper else -1

    def pt(phi, psi, s=1.0, dz=0.0):
        c = max(math.cos(rad(psi)), 0) ** 0.7
        return M @ Vector((W * s * math.cos(rad(phi)) * c, L / 2 + L / 2 * s * math.sin(rad(phi)) * c, sg * D * s * math.sin(rad(psi)) + dz))

    def solid(s0, s1, color, **kw):
        bm = bmesh.new()
        grids = []
        for s_ in (s0, s1):
            rows = [[bm.verts.new(pt(360 * i / n, 90 * j / k, s_)) for i in range(n)] for j in range(k)]
            rows.append([bm.verts.new(pt(0, 90, s_))])
            for a, b in zip(rows, rows[1:]):
                for i in range(n):
                    q = list(dict.fromkeys([a[i], a[(i + 1) % n], b[(i + 1) % len(b)], b[i % len(b)]]))
                    bm.faces.new(q)
            grids.append(rows[0])
        for i in range(n):
            bm.faces.new((grids[0][i], grids[0][(i + 1) % n], grids[1][(i + 1) % n], grids[1][i]))
        m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)

    solid(1.0, 1.0 - wall, outer, tex=otex, c2=oc2, ts=ots)
    solid(1.0 - wall * 0.5, 1.0 - wall * 1.12, inner, tex="glow")
    si = (1.0 - wall * 1.12) * math.cos(math.pi / n) * math.cos(math.pi / 4 / k) - 0.004
    for phi, psi, f in glands:  # painted-on gland spots that follow the lining
        o = pt(phi, psi, si)
        du, dv = (pt(phi + 1, psi, si) - o).length, (pt(phi, psi + 1, si) - o).length
        bm = bmesh.new()
        hub = [bm.verts.new(o), bm.verts.new(pt(phi, psi, si + 0.03))]
        ring = [bm.verts.new(pt(phi + gr * f * math.cos(rad(45 * i)) / du, psi + gr * f * math.sin(rad(45 * i)) / dv, si)) for i in range(8)]
        for i in range(8):
            for h_ in hub:
                bm.faces.new((h_, ring[i], ring[(i + 1) % 8]))
        m._add(bm, (0, 0, 0), (0, 0, 0), ic2, tex="glow")
    ln = max(9, n - 3)
    m.tube([pt(-62 + 304 * i / ln, 0, 1.0 - wall / 2) for i in range(ln + 1)], [lipr * 0.6] + [lipr] * (ln - 1) + [lipr * 0.6], lip, sides=sides, curve=False, tex="skin")
    for i in range(teeth):
        if i in skip:
            continue
        phi = -18 + 216 * (i + soff) / (teeth - 1)
        f = 0.72 + 0.28 * max(0.0, math.sin(rad(phi)))
        base = pt(phi, 0, 1.0 - wall / 2)
        o = M.to_3x3() @ Vector((math.cos(rad(phi)), math.sin(rad(phi)), 0))
        z = M.to_3x3() @ Vector((0, 0, -sg))
        claw(m, base - z * lipr * 0.4, base + z * th * f + o * th * 0.12, tr * f, TOOTH, bend=o * th * 0.16, c2="#E8B77A")
    return M


def arc_lathe(m, loc, profile, a0, a1, color, sides=16, **kw):
    """Part of a lathe with flat broken ends: a pot rim with a piece missing."""
    bm = bmesh.new()
    rows = [[bm.verts.new((r * math.sin(rad(a0 + (a1 - a0) * i / sides)), r * math.cos(rad(a0 + (a1 - a0) * i / sides)), z)) for r, z in profile] for i in range(sides + 1)]
    for a, b in zip(rows, rows[1:]):
        for j in range(len(profile)):
            q = (j + 1) % len(profile)
            bm.faces.new((a[j], b[j], b[q], a[q]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    return m._add(bm, loc, (0, 0, 0), color, **kw)


@S.model(tris=5500, res=1024)
def Chompzilla(m):
    clay, clay2 = "#FF8C4A", "#C43D34"
    leafy, leafy2, stem = "#D3EC3E", "#4FB43C", "#A6DB35"
    pink, pink2, lip = "#FF8ABB", "#EE3F8F", "#E81E68"
    root, root2 = "#FFD3A6", "#D9705E"
    m.piece("Body", joint=(0, 0, 2.0))
    # pot
    m.lathe((0, 0, 0), [(2.3, 1.5), (2.9, 1.55), (3.35, 2.7), (3.85, 4.2), (4.15, 5.6), (3.5, 5.7)], clay, sides=20, tex="stone", c2=clay2, ts=0.6)
    arc_lathe(m, (0, 0, 0), [(3.75, 5.25), (4.55, 5.3), (4.8, 5.6), (4.8, 6.55), (4.55, 6.8), (3.85, 6.75)], 52, 372, "#FFA35C", sides=18, tex="stone", c2=clay2, ts=0.6)
    m.lathe((0, 0, 0), [(4.0, 5.2), (4.12, 5.9), (3.6, 6.4), (1.8, 6.75), (0, 6.8)], "#8A4A35", sides=16, tex="stone", c2="#4F2136", ts=1.5)

    def wall(a, z, out=0.0):
        zs = [(1.55, 2.9), (2.7, 3.35), (4.2, 3.85), (5.6, 4.15)]
        for (z0, r0), (z1, r1) in zip(zs, zs[1:]):
            if z <= z1 or z1 == 5.6:
                q = r0 + (r1 - r0) * (z - z0) / (z1 - z0) + out
                return Vector((q * math.sin(rad(a)), q * math.cos(rad(a)), z))

    for line in (((32, 5.6), (25, 4.8), (36, 4.1), (22, 3.3), (30, 2.6)), ((25, 4.8), (12, 4.3), (6, 3.6)), ((36, 4.1), (50, 3.7), (54, 3.0))):
        m.tube([wall(a, z, -0.02) for a, z in line], [0.32] + [0.24] * (len(line) - 2) + [0.08], "#5E1733", sides=4, curve=False, tex="plain")
    # stem and leaves
    m.tube([(0, 0.0, 6.2), (0, -1.6, 8.0), (0, -2.5, 9.8), (0, -2.3, 11.4)], [1.9, 1.4, 1.3, 1.45], stem, sides=12, tex="skin", c2=leafy2, soft="n")
    for a, ln, w in ((-38, 6.6, 2.5), (20, 6.0, 2.2), (78, 6.4, 2.6), (138, 6.4, 2.5), (180, 6.6, 2.4), (-138, 6.4, 2.5), (-84, 6.4, 2.6)):
        q = Vector((math.sin(rad(a)), math.cos(rad(a)), 0))
        leaf(m, q * 0.9 + Vector((0, 0, 6.5)), q * ln + Vector((0, 0, 5.7)), w, leafy, lift=1.5, thick=0.35, cup=0.28, c2="#58BE3E", rib="#FF8DB8", ribr=0.17)
    for z, y in ((8.2, -2.9), (9.6, -3.6)):
        spike(m, (0, y + 0.35, z), (0, -1, 0.45), 0.42, 1.3, "#FF6FA8", c2=pink2)
    # head: upper lobe, eyes, hinge
    hinge = Vector((0, -2.1, 11.6))
    m.piece("Head", joint=(0, -2.3, 10.6))
    m.ball(hinge + Vector((0, -1.0, -0.3)), (2.6, 1.35, 1.75), stem, tex="skin", c2=leafy2, soft="h")
    m.ball(hinge + Vector((0, 0.25, 0.1)), (3.2, 1.0, 1.75), "#FF8ABB", tex="skin", c2=pink2, soft="throat")
    m.ball(hinge + Vector((0, 1.12, 0.2)), (1.35, 0.3, 0.9), MAW, detail=2, tex="glow")
    U = trap(m, hinge, 0, 47, 7.6, 4.5, 2.7, True, leafy, pink, lip, 0.42, 10, 2.1, 0.42, oc2="#FF7FAE", ic2=pink2, ots=0.9, gr=0.55, glands=((150, 36, 1.0), (120, 55, 0.8), (90, 32, 1.0), (60, 55, 0.8), (30, 36, 1.0), (180, 60, 0.9), (0, 60, 0.9)))
    for s in (-1, 1):
        e = U @ Vector((s * 1.75, 4.7, 2.75))
        m.ball(U @ Vector((s * 1.75, 4.3, 2.25)), (1.35, 1.35, 1.02), leafy, tex="skin", c2=leafy2, soft="brow")
        m.ball(U @ Vector((s * 1.75, 4.3, 1.5)), (1.45, 1.45, 0.75), pink, rot=(47, 0, 0), tex="glow", soft="palate")
        m.eye(e, 1.28, iris="#FFB400", lid="#D92B7C", angry=True, lid_open=0.7)
    flower(m, U @ Vector((3.45, 5.6, 1.35)), 1.4, "#FFF9EC", mid="#FFC21F", normal=U.to_3x3() @ Vector((0.55, 0.65, 0.5)), c2="#FFC4DC", core=0.36)
    # lower lobe with tongue
    m.piece("Jaw", joint=hinge)
    J = trap(m, hinge, 0, -14, 7.8, 4.5, 2.5, False, leafy, pink, lip, 0.42, 9, 2.1, 0.42, skip=(4,), oc2="#FF7FAE", ic2=pink2, ots=0.9, gr=0.55, glands=((150, 34, 1.0), (172, 55, 0.8), (205, 38, 0.9), (118, 52, 0.8), (62, 50, 0.9), (28, 34, 1.0), (8, 56, 0.8), (-25, 40, 0.9)))
    m.tube([J @ Vector(q) for q in ((0, 1.4, -0.8), (0.1, 3.6, -0.9), (0.35, 6.0, 0.15), (0.6, 8.0, 0.35), (0.7, 9.0, -0.9))], [0.9, 1.2, 1.3, 1.15, 0.75], "#A24BEA", sides=10, tex="skin", c2="#5B22B8", soft="t")
    # vine arms ending in little flytraps
    for s in (-1, 1):
        m.piece("Arm" + ("L" if s < 0 else "R"), joint=(s * 2.4, 0.2, 6.6))
        end = Vector((s * 8.0, 2.6, 8.6))
        m.tube([(s * 2.2, 0.2, 6.3), (s * 4.6, 0.1, 8.9), (s * 7.2, 0.6, 8.7), (s * 8.2, 1.7, 7.6), end], [0.95, 0.75, 0.62, 0.6, 0.7], stem, sides=8, tex="skin", c2=leafy2)
        for q, dr in (((s * 3.7, 0.1, 8.5), (s * -0.4, -0.3, 1)), ((s * 5.6, 0.2, 9.5), (s * 0.1, -0.3, 1)), ((s * 7.6, 0.7, 8.9), (s * 0.8, -0.3, 1))):
            spike(m, q, dr, 0.3, 0.95, "#FF6FA8", c2=pink2)
        m.ball(end + Vector((0, -0.45, -0.1)), 0.92, stem, detail=1, tex="skin", c2=leafy2)
        m.ball(end + Vector((0, 0.15, 0.0)), 0.72, "#FF8ABB", detail=1, tex="skin", c2=pink2)
        for up, pitch in ((True, 42), (False, -16)):
            trap(m, end, s * -8, pitch, 3.5, 1.85, 1.15, up, leafy, pink, lip, 0.22, 6, 1.05, 0.23, n=11, k=3, wall=0.16, sides=4, oc2="#FF7FAE", ic2=pink2, ots=1.2, gr=0.3, glands=((140, 50, 1.0), (40, 50, 1.0), (90, 40, 0.8)))
    # roots that burst through the pot are its feet
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 1.7, 0, 2.2))
        a = Vector((s * 2.5, 0.4, 0.75))
        m.tube([(s * 1.6, 0, 2.4), (s * 2.2, 0.2, 1.5), a], [1.15, 1.0, 1.0], root, tex="wood", c2=root2, soft="l")
        for ang in (-62, -12, 38, 100):
            q = Vector((s * math.sin(rad(ang + 14)), math.cos(rad(ang + 14)), 0))
            m.tube([a, a + q * 1.3 + Vector((0, 0, -0.2)), a + q * 2.5 + Vector((0, 0, -0.42))], [0.72, 0.52, 0.24], root, tex="wood", c2=root2, soft="l")


S.run()
