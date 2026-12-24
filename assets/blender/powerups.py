"""Power ups that float over the map: first aid, rage, speed, shield, magnet, bomb. One loud colour each.

    py -3 run.py powerups.py [--only PowerBomb] [--draft]      then: py -3 run.py powerups.py --pack

Seen from 74 studs above while they spin, so flat shapes lean back and everything is thick.
The helpers are the ones of loot.py (which builds its models when imported).
"""

import math
import os
import sys
from contextlib import contextmanager

import bmesh
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import INK

S = kit.Set("powerups")
WHITE = "#FFFFFF"


# ------------------------------------------------------------------ helpers
def rad(a):
    return math.radians(a)


def move(p, M):
    p["ob"].data.transform(M)
    if p["eye"]:
        p["eye"]["c"] = M @ p["eye"]["c"]
        p["eye"]["d"] = (M.to_3x3() @ p["eye"]["d"]).normalized()


@contextmanager
def group(m, rot=(0, 0, 0), at=(0, 0, 0)):
    """Everything added inside is turned about the origin, then moved to `at`."""
    parts = m.pieces[m.current]["parts"]
    n = len(parts)
    yield
    M = Matrix.Translation(Vector(at)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4()
    for p in parts[n:]:
        move(p, M)


def settle(m):
    """Lowest point on Z = 0, centred on X = Y = 0, pivot at the middle of the base so pickups spin in place."""
    pts = [v.co for p in m.pieces.values() for q in p["parts"] for v in q["ob"].data.vertices]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    d = Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    for name, p in m.pieces.items():
        p["joint"] = p["joint"] + d if name != "Body" else Vector((0, 0, 0))
        for q in p["parts"]:
            move(q, Matrix.Translation(d))


def rings(m, rows, color, cap0=True, cap1=True, poke=0.0, **kw):
    """Skin over rings of points; a one-point ring is a tip. Rings must have equal counts.
    poke = split faces larger than this at their middle. Needed for panels whose corners hide in posts:
    the kit removes a face when its corners and its middle are buried, even if the rest shows."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rows]
    n = max(len(r) for r in rows)
    for a, b in zip(vs, vs[1:]):
        for i in range(n):
            j = (i + 1) % n
            q = list(dict.fromkeys([a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    for r, c in ((vs[0], cap0), (vs[-1], cap1)):
        if c and len(r) > 2:
            bm.faces.new(r)
    if poke:
        bmesh.ops.poke(bm, faces=[f for f in bm.faces if f.calc_area() > poke])
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def ring(r, z, n, off=0.0, sy=1.0):
    return [(r * math.cos(2 * math.pi * (i + off) / n), r * sy * math.sin(2 * math.pi * (i + off) / n), z) for i in range(n)]


class PerVertex:
    """Stands in for a part's single colour: the kit unpacks it once per vertex, in order, and gets the next colour each time."""

    def __init__(self, colors):
        self.colors, self.i = colors, 0

    def __iter__(self):
        c = self.colors[self.i % len(self.colors)]
        self.i += 1
        return iter(c)


def tint(m, fn, keys=("c",)):
    """Smooth gradient on the shape added last: fn(point) -> "#RRGGBB"."""
    q = m.pieces[m.current]["parts"][-1]
    for k in keys:
        q[k] = PerVertex([kit._lin(fn(v.co)) for v in q["ob"].data.vertices])
    return m


def blend(a, b, t):
    t = max(0.0, min(1.0, t))
    a, b = ([int(c[i : i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def drape(m, at, d, rx, ry, color=WHITE, n=8, spin=0, lift=0.01, host=-1):
    """Highlight that follows the surface: an oval stamped along d onto a part, cut out of that part's own faces.
    Almost flush, bends with the shape and never sticks out. host = which part of the piece, last one by default."""
    d = Vector(d).normalized()
    q = d.to_track_quat("-Z", "Y").to_matrix() @ Matrix.Rotation(rad(spin), 3, "Z")
    pts = [Vector(at) + q @ Vector((x * rx, y * ry, 0)) for x, y, _ in ring(1, 0, n, 0.5)]
    bm = bmesh.new()
    bm.from_mesh(m.pieces[m.current]["parts"][host]["ob"].data)
    bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.dot(d) > -0.05], context="FACES")
    mid = sum(pts, Vector()) / n
    for a, b in zip(pts, pts[1:] + pts[:1]):
        out = (b - a).cross(d).normalized()
        out = out if out.dot(a - mid) > 0 else -out
        bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=a, plane_no=out, clear_outer=True)
    assert bm.faces, "drape missed the part"
    bm.normal_update()
    for v, nn in [(v, v.normal.copy()) for v in bm.verts]:
        v.co += nn * lift
    m._add(bm, (0, 0, 0), (0, 0, 0), color, tex="glow")
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    if sum(f.area * f.normal.dot(d) for f in me.polygons) > 0:
        me.flip_normals()
    return m


def sweep(m, path, half, d, color, y=0.0, closed=False, **kw):
    """Flat strap along a path of (x, z): half = half thickness in the path's plane, d = half width along Y."""
    rows, k = [], len(path)
    for i, (x, z) in enumerate(path):
        a, b = (path[i - 1], path[(i + 1) % k]) if closed else (path[max(i - 1, 0)], path[min(i + 1, k - 1)])
        t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        rows.append([(x - t.y * u, y + v, z + t.x * u) for u, v in ((-half, -d), (half, -d), (half, d), (-half, d))])
    return rings(m, rows, color, **kw)


def puff(m, outline, mid, t, color, rim=0.35, inner=0.62, crown=1.12, back=1.0, y=0.0, **kw):
    """Inflated cut-out facing +Y: outline of (x, z), thickest in the middle. back 0 = flat back."""
    c = Vector((mid[0], 0, mid[1]))
    pt = lambda p, s, d: Vector((mid[0] + (p[0] - mid[0]) * s, y + d, mid[1] + (p[1] - mid[1]) * s))
    rows = [[c + Vector((0, y - (t * crown * back or t * rim), 0))]]
    if back:
        rows.append([pt(p, inner, -t * back) for p in outline])
    rows.append([pt(p, 1, -t * rim) for p in outline])
    rows.append([pt(p, 1, t * rim) for p in outline])
    rows.append([pt(p, inner, t) for p in outline])
    rows.append([c + Vector((0, y + t * crown, 0))])
    kw.setdefault("smooth", True)
    return rings(m, rows, color, **kw)


def star(r, r2, n=5, blunt=0.0, a0=90):
    """Star outline; blunt > 0 cuts the tips into two points."""
    out = []
    for i in range(n):
        a = a0 + 360 * i / n
        tips = (a - blunt, a + blunt) if blunt else (a,)
        out += [(r * math.cos(rad(t)), r * math.sin(rad(t))) for t in tips]
        out.append((r2 * math.cos(rad(a + 180 / n)), r2 * math.sin(rad(a + 180 / n))))
    return out


def orb(m, loc, r, color, u=10, v=7, **kw):
    """Round ball that stays round for few triangles. r = number or (x, y, z)."""
    r = (r, r, r) if not hasattr(r, "__len__") else r
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1)
    bmesh.ops.scale(bm, vec=r, verts=bm.verts)
    return m._add(bm, loc, (0, 0, 0), color, **kw)


def heart(m, k, t, y=0.0):
    """Puffy heart facing +Y, about 2k wide."""
    half = [(0.24, 0.74), (0.58, 0.84), (0.9, 0.64), (1.0, 0.26), (0.86, -0.16), (0.46, -0.6)]
    pts = [(0, 0.44)] + half + [(0, -0.98)] + [(-x, z) for x, z in reversed(half)]
    puff(m, [(x * k, z * k) for x, z in pts], (0, 0.02 * k), t, "#FF2A62", rim=0.55, inner=0.7, back=0, y=y)
    tint(m, lambda p: blend("#E0104A", "#FF4F86", (p.z / k + 0.9) / 1.6))
    drape(m, (-0.52 * k, 3 + y, 0.4 * k), (0, -1, 0), 0.12 * k, 0.24 * k, spin=42)


# ------------------------------------------------------------------ models
@S.model(tris=800, res=512)
def PowerHealth(m):
    CREAM, GREY, ROSE = "#FFFFFF", "#C4D6F0", "#FF4F86"
    m.piece("Body")
    with group(m, rot=(14, 0, 0)):
        m.box((0, 0, 0.62), (3.3, 2.5, 1.24), CREAM, bevel=0.22, tex="plain", c2=GREY)
        m.box((0, 0, 1.3), (3.1, 2.3, 0.3), ROSE, bevel=0.0, tex="plain", c2="#D81E58")
        m.box((0, 0, 1.88), (3.4, 2.6, 0.94), CREAM, bevel=0.24, tex="plain", c2=GREY)
        for s in (-1, 1):  # soft corner guards
            for y in (-1, 1):
                m.box((s * 1.5, y * 1.1, 0.4), (0.56, 0.56, 0.72), "#9FC0EA", bevel=0.14, tex="metal", c2="#6E93D0")
        sweep(m, [(-0.85, 2.1), (-0.85, 2.85), (-0.55, 3.15), (0.55, 3.15), (0.85, 2.85), (0.85, 2.1)], 0.17, 0.2, ROSE, y=-1.0, tex="plain", c2="#D81E58")
        with group(m, rot=(90, 0, 0), at=(0, 0.2, 2.3)):  # on the lid, its point towards the front
            heart(m, 1.02, 0.42)
        with group(m, at=(0, 1.22, 1.12)):
            heart(m, 0.82, 0.34)
    settle(m)


@S.model(tris=800, res=512)
def PowerRage(m):
    m.piece("Body")
    body = [(0.62, 0), (0.7, 0.1), (0.7, 0.3), (0.56, 0.38), (0.56, 0.5), (0.7, 0.62), (0.7, 1.9)]
    tip = [(0.62, 1.86), (0.6, 2.25), (0.46, 2.75), (0.22, 3.12), (0, 3.22)]
    with group(m, rot=(34, 0, 0)):
        for a, x, y, z, k in ((0, 0, 0.35, 0.3, 1.2), (-19, -0.98, 0.1, 0, 1.06), (19, 0.98, 0.1, 0, 1.06)):
            with group(m, rot=(0, a, 0), at=(x, y, z)):
                m.lathe((0, 0, 0), [(r * k, h * k) for r, h in body], "#FF6A14", sides=10, tex="plain", c2="#FF4A10", smooth=False)
                m.lathe((0, 0, 0), [(r * k, h * k) for r, h in tip], "#FF2A10", sides=10, tex="plain", c2="#C40A28")
                drape(m, (-0.28 * k, 3, 2.38 * k), (0, -1, 0), 0.09, 0.3, "#FFD9B0", spin=-8)
                m.lathe((0, 0, 0), [(0.76 * k, 1.72 * k), (0.76 * k, 1.96 * k)], "#FFD23A", sides=10, tex="metal", c2="#FF8A12", smooth=False)
    for q in m.pieces["Body"]["parts"]:
        move(q, Matrix.Scale(0.88, 4))
    settle(m)


def outline(x0, x1, w, z, n=12):
    """Shoe section at height z: round at both ends, x0 heel, x1 toe."""
    c, h = (x0 + x1) / 2, (x1 - x0) / 2
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        u, v = math.cos(a), math.sin(a)
        out.append((c + h * math.copysign(abs(u) ** 0.75, u), w * math.copysign(abs(v) ** 0.7, v), z))
    return out


@S.model(tris=880, res=512)
def PowerSpeed(m):
    """The shoe shows its side to the front, toe to the right, leaning back."""
    YEL, ORA = "#FFE414", "#FFD000"
    lean = (38, 0, 0)
    m.piece("Body")
    with group(m, rot=lean):
        rings(m, [outline(-1.62, 1.95, 0.86, 0.0), outline(-1.75, 2.1, 0.98, 0.14), outline(-1.72, 2.12, 0.98, 0.52), outline(-1.6, 2.0, 0.86, 0.6)], WHITE, tex="plain", c2="#D5DCF0")
        rings(m, [outline(-1.77, 2.13, 1.0, 0.24), outline(-1.77, 2.13, 1.0, 0.36)], "#FF9A00", tex="plain", c2="#E07000", cap0=False, cap1=False)
        up = [(-1.56, 1.9, 0.84, 0.5), (-1.56, 1.92, 0.86, 0.85), (-1.52, 1.62, 0.8, 1.22), (-1.46, 0.95, 0.7, 1.55), (-1.42, 0.42, 0.64, 1.95), (-1.5, 0.28, 0.68, 2.45)]
        rings(m, [outline(*r) for r in up], YEL, tex="plain", c2=ORA, smooth=True, cap0=False, cap1=False)
        rings(m, [outline(-1.62, 0.4, 0.78, 2.38), outline(-1.66, 0.44, 0.82, 2.55), outline(-1.6, 0.36, 0.76, 2.74), outline(-1.3, 0.06, 0.46, 2.72), outline(-1.25, 0.0, 0.42, 2.4)], WHITE, tex="plain", c2="#D5DCF0", smooth=True, cap0=False, cap1=False)
        rings(m, [outline(-1.32, 0.08, 0.5, 2.46), outline(-1.32, 0.08, 0.5, 2.5)], "#C85A00", tex="plain")
        for x, z, a in ((0.52, 1.98, 52), (0.86, 1.68, 48), (1.24, 1.44, 34)):  # laces
            m.box((x, 0, z), (0.24, 1.0, 0.24), WHITE, rot=(0, a, 0), bevel=0.05, tex="plain", c2="#D5DCF0")
        rings(m, [outline(1.0, 2.0, 0.8, 0.5, 8), outline(1.05, 2.02, 0.82, 0.86, 8), outline(1.1, 1.74, 0.6, 1.16, 8)], WHITE, tex="plain", c2="#D5DCF0", smooth=True)
    # three fat feathers, longest on top, sweeping back past the heel
    wing = [(0.35, -0.3), (0.45, 0.2), (0.1, 0.62), (-0.7, 1.12), (-1.9, 1.5), (-1.55, 0.98), (-1.72, 0.86), (-1.18, 0.46), (-1.3, 0.3), (-0.6, -0.12)]
    for s, name in ((1, "WingR"), (-1, "WingL")):
        joint = Euler([rad(a) for a in lean]).to_matrix() @ Vector((-0.7, s * 0.78, 1.35))
        m.piece(name, joint=joint)
        with group(m, rot=lean):
            with group(m, rot=(-16 * s, 0, 0), at=(-0.7, s * 0.86, 1.4)):
                m.plate((0, 0, 0), wing, 0.3, WHITE, bevel=0.07, tex="plain", c2="#BFE4FF")
                m.plate((0, s * 0.12, 0), [(x * 0.55 - 0.08, z * 0.55 + 0.02) for x, z in wing], 0.22, "#FFC400", tex="plain", c2=ORA)
    settle(m)


@S.model(tris=500, res=512)
def PowerShield(m):
    m.piece("Body")
    half = [(0.62, 1.72), (1.4, 1.5), (1.72, 1.3), (1.7, 0.35), (1.42, -0.62), (0.84, -1.42)]
    pts = [(0, 1.98)] + half + [(0, -2.05)] + [(-x, z) for x, z in reversed(half)]
    small = lambda k: [(x * k, z * k) for x, z in pts]
    with group(m, rot=(62, 0, 0)):
        rings(m, [[(x * k, y, z * k) for x, z in pts] for y, k in ((-1.1, 0.62), (-0.2, 0.97))], "#2C8CF0", tex="metal", c2="#1A5FD8", smooth=False)
        puff(m, pts, (0, 0), 0.42, "#8FE3FF", rim=0.72, inner=0.86, back=0.7, crown=1.0, tex="metal", c2="#4FB4F5", smooth=False)
        puff(m, small(0.79), (0, 0), 0.36, "#1677FF", rim=0.3, inner=0.6, back=0, crown=1.25, y=0.3, tex="plain", c2="#0A3FD0", smooth=False)
        tint(m, lambda p: "#2F93FF" if p.x < 0.01 else "#0F5CF0")
        puff(m, [(x, z + 0.1) for x, z in star(1.02, 0.52, blunt=7)], (0, 0.1), 0.34, "#F4FCFF", rim=0.3, inner=0.55, back=0, crown=1.3, y=0.62, tex="plain", c2="#A8E4FF", smooth=False)
        for s in (-1, 1):
            m.lathe((s * 1.42, 0.32, 1.22), [(0.2, 0), (0.12, 0.16)], WHITE, rot=(-90, 0, 0), sides=6, tex="metal", c2="#8FD0FF", smooth=False)
    settle(m)


@S.model(tris=500, res=512)
def PowerMagnet(m):
    m.piece("Body")
    R, w, d = 1.12, 0.54, 0.66
    path = [(-R, 1.1), (-R, 0.0)] + [(-R * math.cos(rad(a)), -R * math.sin(rad(a))) for a in range(20, 180, 20)] + [(R, 0.0), (R, 1.1)]

    def bar(path, half, d, color, c2, **kw):  # strap with cut edges
        rows, k = [], len(path)
        for i, (x, z) in enumerate(path):
            a, b = path[max(i - 1, 0)], path[min(i + 1, k - 1)]
            t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
            c = 0.16
            sec = ((-half + c, -d), (half - c, -d), (half, -d + c), (half, d - c), (half - c, d), (-half + c, d), (-half, d - c), (-half, -d + c))
            rows.append([(x - t.y * u, v, z + t.x * u) for u, v in sec])
        rings(m, rows, color, c2=c2, **kw)

    with group(m, rot=(60, 0, 0)):
        bar(path, w, d, "#A436FF", "#6A14D8", tex="metal")
        for s in (-1, 1):
            bar([(s * R, 1.02), (s * R, 1.98)], w + 0.07, d + 0.07, WHITE, "#D9CCF5", tex="plain")
            bar([(s * R, 0.86), (s * R, 1.04)], w + 0.12, d + 0.12, "#5A12B8", "#3A0A80", tex="metal")
        shine = [(-(R + 0.12) * math.cos(rad(a)), -(R + 0.12) * math.sin(rad(a))) for a in (8, 26, 44, 62)]
        sweep(m, shine, 0.09, 0.03, "#E9C8FF", y=d, tex="glow")
    settle(m)


@S.model(tris=880, res=512)
def PowerBomb(m):
    VIO, DARK, R = "#4A2C78", "#24123F", 1.42
    m.piece("Body")
    with group(m, rot=(10, 0, 0)):
        orb(m, (0, 0, 0), R, VIO, u=14, v=9, tex="plain", c2=DARK)
        tint(m, lambda p: blend(DARK, "#5B36A0", (p.z / R + 0.8) / 1.8))

        def on(n, up=(0, 0, 1)):
            q = Vector(n).normalized().to_track_quat("Y", "Z").to_matrix()
            return lambda x, z, r: (q @ Vector((x, 1.0, z))).normalized() * r * R

        for s in (-1, 1):  # angry eyes wrapped on the ball
            at = on((s * 0.36, 0.74, 0.56))
            eye = [(-0.25, -0.2), (-0.08, -0.33), (0.16, -0.32), (0.31, -0.12), (0.33, 0.3), (-0.25, 0.04)]
            put = lambda pts, r0, r1, c, mid: rings(m, [[at(s * x, z, r) for x, z in pts] for r in (r0, r1)] + [[at(s * mid[0], mid[1], r1 + 0.02)]], c, tex="glow")
            put(eye, 0.9, 1.05, WHITE, (0.03, -0.08))
            put([(-0.15, -0.2), (0.08, -0.22), (0.1, 0.12), (-0.15, 0.0)], 1.0, 1.1, INK, (-0.03, -0.08))
            put([(-0.36, 0.02), (0.38, 0.35), (0.38, 0.56), (-0.36, 0.2)], 0.95, 1.15, "#FF7A14", (0.0, 0.28))
        at = on((0.1, 0.98, 0.02))  # crooked grin
        rings(m, [[at(x, z, r) for x, z in ((-0.42, 0.06), (-0.2, -0.2), (0.14, -0.24), (0.42, 0.02), (0.5, 0.2), (0.12, 0.0), (-0.16, 0.0))] for r in (0.92, 1.05)] + [[at(0.02, -0.1, 1.06)]], "#FF7A14", tex="glow")
        rings(m, [[at(x, z, r) for x, z in ((0.14, 0.02), (0.34, 0.12), (0.22, -0.12))] for r in (1.0, 1.1)], WHITE, tex="glow")
        drape(m, Vector((-0.75, 0.1, 0.8)) * 4, (0.75, -0.1, -0.8), 0.16, 0.34, "#D9C2FF", spin=30, host=0)
        m.lathe((0, -0.1, 1.24), [(0.62, 0), (0.62, 0.26), (0.48, 0.36)], "#9A6BFF", sides=8, tex="metal", c2="#5A2FC0", smooth=False)
        fuse = [(0, -0.1, 1.45), (0.1, -0.15, 1.85), (0.55, -0.2, 2.12), (0.95, -0.2, 2.1)]
        m.tube(fuse, [0.2, 0.19, 0.18, 0.17], "#FFE2B8", sides=5, tex="cloth", c2="#C88A50")
    m.piece("Extra", joint=(1.05, -0.55, 2.1))
    with group(m, rot=(50, 0, 0), at=(1.05, -0.55, 2.1)):
        puff(m, star(0.92, 0.46, n=7, a0=96), (0, 0), 0.24, "#FF6A00", rim=0.4, inner=0.5, back=1, crown=1.2, tex="glow", smooth=False)
        puff(m, star(0.55, 0.28, n=7, a0=96), (0, 0), 0.16, "#FFE24A", rim=0.3, inner=0.5, back=0, crown=1.5, y=0.22, tex="glow", smooth=False)
    settle(m)


S.run()
