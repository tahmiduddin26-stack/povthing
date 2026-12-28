"""Haunted Hollow: cartoon Halloween monsters. The floor there is dusky blue-purple, so nothing here is."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon

import kit
from kit import INK, shade

S = kit.Set("hollow")

BONE, BONE2 = "#FFF1CF", "#D9A86A"
MOUTH = "#4A1038"


# ---------------------------------------------------------------- helpers for this set
def at(c, r, az, el, k=1.0):
    """Point on an ellipsoid. az: degrees from the front (+ = monster's right side of the picture, +X), el: up."""
    r = (r, r, r) if not hasattr(r, "__len__") else r
    a, e = math.radians(az), math.radians(el)
    return Vector((c[0] + r[0] * k * math.sin(a) * math.cos(e), c[1] + r[1] * k * math.cos(a) * math.cos(e), c[2] + r[2] * k * math.sin(e)))


def nrm(c, r, az, el):
    """Outward normal at the same spot."""
    r = (r, r, r) if not hasattr(r, "__len__") else r
    p = at((0, 0, 0), 1, az, el)
    return Vector((p.x / r[0], p.y / r[1], p.z / r[2])).normalized()


def aim(d):
    """Euler degrees that turn +Z towards d."""
    return tuple(math.degrees(x) for x in Vector(d).to_track_quat("Z", "Y").to_euler())


def spike(m, base, d, r, h, color, sides=5, **kw):
    d = Vector(d).normalized()
    kw.setdefault("tex", "bone")
    m.cone(Vector(base) + d * h * 0.5, r, h, color, rot=aim(d), sides=sides, **kw)


def bead(m, loc, r, color, sides=6, **kw):
    """24-triangle ball for small things."""
    m.lathe(loc, [(0, -r), (r * 0.87, -r * 0.5), (r * 0.87, r * 0.5), (0, r)], color, sides=sides, **kw)


def strip(m, c, r, cols, color, k0=0.9, k1=1.03, rows=2, tex="glow", **kw):
    """Curved panel hugging an ellipsoid. cols = [(az, low el, high el), ...] from left to right."""
    bm = bmesh.new()
    grid = []
    for k in (k0, k1):
        grid.append([[bm.verts.new(at(c, r, az, lo + (hi - lo) * j / rows, k)) for j in range(rows + 1)] for az, lo, hi in cols])
    n = len(cols)
    for g in grid:
        for i in range(n - 1):
            for j in range(rows):
                bm.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]))
    a, b = grid
    for i in range(n - 1):
        for j in (0, rows):
            bm.faces.new((a[i][j], a[i + 1][j], b[i + 1][j], b[i][j]))
    for i in (0, n - 1):
        for j in range(rows):
            bm.faces.new((a[i][j], a[i][j + 1], b[i][j + 1], b[i][j]))
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, tex=tex, **kw)


def grin(m, c, r, half, el, curve, gape, color=MOUTH, up=0, dn=0, th=0.28, tw=None, tooth="#FFF6DC", lift=1.03, n=7, az0=0, rows=2, tilt=0):
    """Smiling mouth on an ellipsoid. el = top lip in the middle, corners rise by curve, gape = opening (degrees)."""
    top = lambda t: el + curve * t * t + tilt * t
    low = lambda t: top(t) - gape * (1 - abs(t) ** 2.4) - 2.0
    strip(m, c, r, [(az0 + half * t, low(t), top(t)) for t in (-1 + 2 * i / (n - 1) for i in range(n))], color, k1=lift, rows=rows)
    for count, down in ((up, True), (dn, False)):
        for i in range(count):
            t = 0 if count == 1 else (-1 + 2 * i / (count - 1)) * (0.8 if down else 0.5)
            e = top(t) + 1 if down else low(t) + 1
            p = at(c, r, az0 + half * t, e, lift + 0.01)
            q = at(c, r, az0 + half * t, e + (-6 if down else 6), lift + 0.025)
            w = tw or (r[0] if hasattr(r, "__len__") else r) * math.radians(half) * 1.5 / max(count, 1) * 0.5
            spike(m, p, q - p, w, th * (1 - 0.25 * abs(t)), tooth, sides=5)


def band(m, pts, widths, thick, color, side=(1, 0, 0), curve=True, **kw):
    """Flat ribbon with rounded edges through points: tongues, straps, leaves, cloth."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    widths = [widths] * n if not hasattr(widths, "__len__") else list(widths)
    thick = [thick] * n if not hasattr(thick, "__len__") else list(thick)
    if curve and n > 2:
        a, b, c = [], [], []
        for i in range(n - 1):
            p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, n - 1)]
            for t in (0, 0.5):
                a.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
                b.append(widths[i] + (widths[i + 1] - widths[i]) * t)
                c.append(thick[i] + (thick[i + 1] - thick[i]) * t)
        pts, widths, thick = a + [pts[-1]], b + [widths[-1]], c + [thick[-1]]
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        x = Vector(side)
        x = (x - d * x.dot(d)).normalized()
        y = d.cross(x)
        w, t = widths[i], thick[i]
        rings.append([bm.verts.new(p + x * u * w + y * v * t) for u, v in ((1, 0), (0.6, 1), (-0.6, 1), (-1, 0), (-0.6, -1), (0.6, -1))])
    for a, b in zip(rings, rings[1:]):
        for j in range(6):
            bm.faces.new((a[j], a[(j + 1) % 6], b[(j + 1) % 6], b[j]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def pumpkin(m, c, r, color, c2, lobes=9, start=90, **kw):
    """Ribbed pumpkin melted from fat segments; the front (+Y) is the middle of a segment."""
    for i in range(lobes):
        a = 360 * i / lobes + start
        x, y = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.ball((c[0] + x * r[0] * 0.5, c[1] + y * r[1] * 0.5, c[2]), (r[0] * 0.5, r[0] * 2.6 / lobes, r[2]), color, rot=(0, 0, a), tex="stripes" if kw.get("tex") is None else kw["tex"], c2=c2, soft=kw.get("soft", "b"), ts=kw.get("ts", 1.0))


def aimz(d, roll):
    """Like aim(), spun by roll degrees around d."""
    q = Vector(d).to_track_quat("Z", "Y").to_matrix() @ Matrix.Rotation(math.radians(roll), 3, "Z")
    return tuple(math.degrees(x) for x in q.to_euler())


def button(m, p, n, r, color, thread="#FFF6DC", sides=10):
    """Sewn-on button eye with a cross of thread."""
    n = Vector(n).normalized()
    m.lathe(p, [(r * 0.9, -0.12), (r, 0.0), (r, 0.12), (r * 0.8, 0.18), (r * 0.7, 0.1), (0, 0.1)], color, rot=aim(n), sides=sides, tex="plain", c2=shade(color, 0.6))
    for a in (45, -45):
        m.box(Vector(p) + n * 0.13, (r * 1.0, r * 0.22, 0.1), thread, rot=aimz(n, a), bevel=0, tex="glow")


def eyeball(m, c, r, look, iris, white="#FFFFFF", size=0.4, seg=(18, 11), slit=False):
    """The kit's painted eye with a finer outline, for creatures that are mostly eye."""
    d = Vector(look).normalized()
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg[0], v_segments=seg[1], radius=r)
    bm.transform(d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    m._add(bm, c, (0, 0, 0), white, tex="eye", c2=iris, eye={"c": Vector(c), "d": d, "size": size, "slit": slit, "pupil": kit._lin(INK)})


def sheet(m, pts, thick, color, **kw):
    """Any flat-ish outline of 3D points, thickened along Z: wing skins, cloth, leaves."""
    bm = bmesh.new()
    lo = [bm.verts.new(Vector(p) - Vector((0, 0, thick / 2))) for p in pts]
    hi = [bm.verts.new(Vector(p) + Vector((0, 0, thick / 2))) for p in pts]
    n = len(pts)
    for tri in tessellate_polygon([[Vector((p[0], p[1], 0)) for p in pts]]):  # flat view from above, so notches stay open
        for q in (lo, hi):
            bm.faces.new([q[i] for i in tri])
    for i in range(n):
        bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]))
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def eye2(m, c, r, look=(0, 1, 0.75), iris="#3A2A6B", white="#FFFFFF", size=0.62, lid=None, lid_open=0.6, tilt=0, seg=(10, 7), slit=False):
    """The kit eye with fewer triangles. tilt > 0 = angry, < 0 = sad."""
    eyeball(m, c, r, look, iris, white, size, seg, slit)
    if m.mean:  # kit.mean_eyes makes the lid
        m.pieces[m.current]["parts"][-1]["eye"]["lid"] = lid
    elif lid:
        d = Vector(look).normalized()
        right = d.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(d).normalized()
        t = math.radians(tilt)
        up = (up * math.cos(t) + Vector((1 if c[0] < 0 else -1, 0, 0)) * math.sin(t)).normalized()
        cut = math.radians(-4 + 52 * lid_open)
        n = up * math.cos(cut) - d * math.sin(cut)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=seg[0], v_segments=6, radius=r * 1.1)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context="VERTS")
        bmesh.ops.contextual_create(bm, geom=[e for e in bm.edges if e.is_boundary])
        bm.transform(n.to_track_quat("Z", "Y").to_matrix().to_4x4())
        m._add(bm, c, (0, 0, 0), lid)


def shell(m, grid, t0, t1, color, toward, **kw):
    """Curved cloth from a grid of points, filling the layer t0..t1 measured towards a point (the lined side)."""
    nu, nv = len(grid), len(grid[0])
    g = [[Vector(p) for p in col] for col in grid]
    bm = bmesh.new()
    lay = []
    for t in (t0, t1):
        rows = []
        for i in range(nu):
            col = []
            for j in range(nv):
                n = (g[min(i + 1, nu - 1)][j] - g[max(i - 1, 0)][j]).cross(g[i][min(j + 1, nv - 1)] - g[i][max(j - 1, 0)]).normalized()
                if n.dot(Vector(toward) - g[i][j]) < 0:
                    n = -n
                col.append(bm.verts.new(g[i][j] + n * t))
            rows.append(col)
        lay.append(rows)
    a, b = lay
    for q in lay:
        for i in range(nu - 1):
            for j in range(nv - 1):
                bm.faces.new((q[i][j], q[i + 1][j], q[i + 1][j + 1], q[i][j + 1]))
    for i in range(nu - 1):
        for j in (0, nv - 1):
            bm.faces.new((a[i][j], a[i + 1][j], b[i + 1][j], b[i][j]))
    for j in range(nv - 1):
        for i in (0, nu - 1):
            bm.faces.new((a[i][j], a[i][j + 1], b[i][j + 1], b[i][j]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def star(m, p, r, color, rot=(0, 0, 0), points=5, inner=0.5, thick=0.2, **kw):
    pts = []
    for i in range(points * 2):
        a, k = math.pi * i / points, r if i % 2 == 0 else r * inner
        pts.append((math.sin(a) * k, math.cos(a) * k))
    m.plate(p, pts, thick, color, rot=rot, **kw)


def patch(m, c, r, az, el, w, h, color, ticks=0, thread="#FFF6DC", tick=(0.09, 0.3, 0.08), **kw):
    """Square of cloth sewn on an ellipsoid; w and h are half sizes in degrees."""
    f = 1 / max(0.35, math.cos(math.radians(el)))
    strip(m, c, r, [(az + w * f * u, el - h, el + h) for u in (-1, 0, 1)], color, k0=0.94, **{"k1": 1.05, **kw})
    for u in (-0.6, 0.6)[: ticks]:
        for v in (-1, 1):
            q = (az + w * f * u, el + h * v)
            m.box(at(c, r, *q, kw.get("k1", 1.05)), tick, thread, rot=aim(nrm(c, r, *q)), bevel=0, tex="glow")


def crack(m, c, r, pts, color, k0=0.92, k1=1.03, **kw):
    """Zigzag split running over the top of an ellipsoid. pts = [(sideways, degrees from the front over the crown, half width)]."""
    c, r = Vector(c), Vector(r)
    dirs = [Vector((x, math.cos(math.radians(e)), math.sin(math.radians(e)))).normalized() for x, e, _ in pts]
    bm = bmesh.new()
    rings = []
    for i, u in enumerate(dirs):
        along = dirs[min(i + 1, len(dirs) - 1)] - dirs[max(i - 1, 0)]
        side = along.cross(u).normalized() * pts[i][2]
        rings.append([bm.verts.new(c + Vector([v[j] * r[j] * k for j in range(3)])) for v, k in ((u - side, k0), (u + side, k0), (u + side, k1), (u - side, k1))])
    for a, b in zip(rings, rings[1:]):
        for j in range(4):
            bm.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **{"tex": "glow", **kw})


def hole(m, c, r, az, el, w, h, color, tilt=0, n=10, k0=0.9, k1=1.035, **kw):
    """Dark oval hugging an ellipsoid (eye sockets). w, h = half sizes, tilt > 0 lifts the outer end."""
    c, r = Vector(c), Vector(r)
    p = at((0, 0, 0), 1, az, el)
    out = Vector((math.copysign(math.cos(math.radians(az)), az), -math.sin(math.radians(abs(az))), 0))
    up = p.cross(out)
    up = up if up.z > 0 else -up
    t = math.radians(tilt)
    x, y = out * math.cos(t) + up * math.sin(t), up * math.cos(t) - out * math.sin(t)

    def on(u, v, k):
        q = (p + x * u + y * v).normalized()
        return c + Vector((q.x * r.x, q.y * r.y, q.z * r.z)) * k

    bm = bmesh.new()
    mid = bm.verts.new(on(0, 0, k1))
    a = [2 * math.pi * i / n for i in range(n)]
    rings = [[bm.verts.new(on(math.cos(e) * w * s, math.sin(e) * h * s, k)) for e in a] for s, k in ((0.6, k1), (1, k1), (1, k0))]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((mid, rings[0][i], rings[0][j]))
        for u, v in zip(rings, rings[1:]):
            bm.faces.new((u[i], v[i], v[j], u[j]))
    bm.faces.new(rings[2])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **{"tex": "glow", **kw})


def feather(m, a, b, w, color, side, c2=None, thick=0.075, **kw):
    """Ridged kite-shaped feather from a to b, w = half width. 14 triangles."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    x = Vector(side)
    x = (x - d * x.dot(d)).normalized()
    y = d.cross(x)
    bm = bmesh.new()
    r0, r1 = [[bm.verts.new(p + x * u * k + y * v * thick) for u, v in ((1, 0), (0, 1), (-1, 0), (0, -1))] for p, k in ((a, w * 0.55), (a.lerp(b, 0.55), w))]
    tip = bm.verts.new(b)
    bm.faces.new(r0)
    for j in range(4):
        bm.faces.new((r0[j], r0[(j + 1) % 4], r1[(j + 1) % 4], r1[j]))
        bm.faces.new((r1[j], r1[(j + 1) % 4], tip))
    kw.setdefault("tex", "feather")
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, c2=c2, **kw)


# ---------------------------------------------------------------- regulars
@S.model(tris=1100)
def Spookle(m):
    w, d = "#F6FFFB", "#7DF0D0"
    k = dict(tex="cloth", c2=d, soft="b", ts=0.6)
    hc, hr = (0, 0, 2.75), (1.25, 1.14, 1.2)
    m.piece("Body", joint=(0, 0, 1.4))
    m.ball(hc, hr, w, **k)
    m.ball((0, -0.05, 1.85), (1.34, 1.24, 0.95), w, **k)
    for i in range(7):
        a = math.radians(360 * i / 7 + 90 + 26)
        m.lathe((math.cos(a) * 1.16, math.sin(a) * 1.08 - 0.05, 0.5), [(0, 0), (0.3, 0.45), (0.5, 1.0), (0.44, 1.5), (0, 1.85)], w, sides=10, **k)
    m.tube([(0, -0.15, 3.75), (0.1, -0.5, 4.3), (0.62, -0.7, 4.35)], [0.5, 0.26, 0.12], w, **k)
    m.eye(at(hc, hr, -25, 34, 0.9), 0.48, iris="#E0318C")
    m.eye(at(hc, hr, 26, 32, 0.92), 0.42, iris="#E0318C", lid="#8BE8D0", lid_open=0.5)
    grin(m, hc, hr, 40, -3, 9, 38, up=2, th=0.32, tw=0.15, n=9)
    for s in (-1, 1):
        n = nrm(hc, hr, s * 56, 6)
        m.lathe(at(hc, hr, s * 56, 6, 0.98), [(0.24, -0.05), (0.2, 0.05)], "#FF9CC6", rot=aim(n), sides=8, tex="glow")
    patch(m, hc, hr, 78, 50, 15, 15, "#FF8A1F", ticks=2, tick=(0.07, 0.2, 0.07), k1=1.075, tex="cloth", c2="#C93A1B")
    m.piece("Jaw", joint=(0.05, 0.95, 2.35))
    band(m, [(0.05, 0.8, 2.3), (0.08, 1.35, 2.2), (0.14, 1.62, 1.7), (0.2, 1.72, 1.2), (0.26, 2.0, 1.0)], [0.3, 0.36, 0.4, 0.38, 0.2], [0.12, 0.14, 0.14, 0.13, 0.08], "#FF4F93", tex="skin", c2="#C21F6B")
    for s in (-1, 1):
        m.piece("ArmL" if s < 0 else "ArmR", joint=(s * 1.05, 0.05, 2.15))
        m.tube([(s * 0.9, 0.0, 2.05), (s * 1.6, 0.4, 2.35), (s * 2.0, 0.75, 2.95)], [0.42, 0.36, 0.34], w, tex="cloth", c2=d, soft="a", ts=0.6)


@S.model(tris=1200)
def Pumpkrawl(m):
    o, d = "#FF8B1E", "#E0402A"
    c, r = (0, 0, 1.62), (1.42, 1.36, 1.1)
    m.piece("Body", joint=(0, 0, 1.3))
    pumpkin(m, c, r, o, d, lobes=9, tex="wood", ts=1.5)
    m.tube([(0, -0.1, 2.4), (0.05, -0.2, 2.95), (0.4, -0.35, 3.2)], [0.3, 0.2, 0.17], "#5FAE3A", sides=6, tex="wood", c2="#2C6B3C")
    for a, s in ((205, 1.0), (330, 0.85)):
        x, y = math.cos(math.radians(a)), math.sin(math.radians(a))
        band(m, [(x * 0.15, y * 0.15 - 0.1, 2.65), (x * 0.65 * s, y * 0.65 * s - 0.1, 2.95), (x * 1.25 * s, y * 1.25 * s - 0.1, 2.65)], [0.12, 0.38 * s, 0.04], 0.05, "#8BE03A", side=(-y, x, 0), tex="leaf", c2="#2E9A4A")
    for s in (-1, 1):
        for az, el, er, seg in ((18, 44, 0.4, (11, 7)), (50, 47, 0.28, (8, 6)), (24, 73, 0.21, (7, 5))):  # six spider eyes
            eyeball(m, at(c, r, s * az, el, 1.02), er, (s * az * 0.004, 1, 0.85), "#5FC21E", size=0.6, seg=seg)
    strip(m, c, r, [(t * 54, 8 + 12 * t * t - 34 * (1 - abs(t) ** 2.4) - 6, 8 + 12 * t * t + 5) for t in (-1, -0.6, -0.2, 0.2, 0.6, 1)], "#9C1F2C", k1=1.03)
    grin(m, c, r, 50, 8, 12, 30, color="#FFE03A", lift=1.07, n=7)
    for az, lo, hi, k in ((-24, 0, 16, 1.12), (24, 0, 16, 1.12), (0, -25, -4, 1.09)):
        strip(m, c, r, [(az + q, lo, hi) for q in ((-7, 0, 7) if az == 0 else (-7, 7))], o, k1=k, rows=2 if az == 0 else 1, tex="wood", c2=d, ts=1.5)
    for s in (-1, 1):
        for name, azs in (("Leg" + "LR"[s > 0], (64, 86)), ("LegB" + "LR"[s > 0], (112, 142))):
            m.piece(name, joint=(s * 0.95, 0.45 if "B" not in name else -0.45, 1.45))
            for az in azs:
                x, y = math.sin(math.radians(az)) * s, math.cos(math.radians(az))
                m.tube([(x * 0.85, y * 0.85, 1.35), (x * 1.95, y * 1.95, 2.2), (x * 2.3, y * 2.3, 1.1), (x * 2.65, y * 2.65, 0.0)], [0.2, 0.2, 0.17, 0.06], "#A6E83C", sides=5, curve=False, tex="stripes", c2="#1F9A5C", ts=1.6)


@S.model(tris=1100)
def Batbrat(m):
    f, d = "#FF4FA3", "#B3148A"
    c, r = (0, 0, 2.35), (1.15, 1.02, 1.05)
    m.piece("Body", joint=(0, 0, 2.2))
    m.ball(c, r, f, tex="fur", c2=d, soft="b")
    m.ball((0, 0.42, 1.95), (0.78, 0.66, 0.66), "#FFD3E6", tex="fur", c2="#FF8FC4", soft="b")
    for s in (-1, 1):
        m.ball((s * 1.05, -0.45, 3.55), (0.66, 0.22, 1.15), f, rot=(24, s * 36, 0), tex="fur", c2=d, soft="b")
        m.ball((s * 1.07, -0.27, 3.6), (0.43, 0.16, 0.86), "#FFD84D", rot=(24, s * 36, 0), detail=1, tex="skin", c2="#FF8A3C")
        m.eye(at(c, r, s * 22, 38, 0.92), 0.46, look=(s * -0.38, 1, 0.75), iris="#2FB38A", size=0.55)
        m.ball((s * 0.42, 0.35, 1.25), (0.26, 0.42, 0.2), d, tex="fur", c2=shade(d, 0.6), detail=1)
    bead(m, at(c, r, 0, 19, 1.04), 0.2, "#7A0F5C", tex="skin")
    grin(m, c, r, 28, 5, 9, 26, up=0, lift=1.06, n=9)
    spike(m, at(c, r, -11, 6, 1.07), (0, 0.4, -1), 0.18, 0.58, "#FFF6DC", sides=6)  # one oversized fang, off centre
    for s in (-1, 1):
        m.piece("Wing" + "LR"[s > 0], joint=(s * 0.95, -0.25, 2.5))
        pts = [(-0.1, -0.25), (0.05, 0.3), (0.55, 0.85), (1.05, 0.75), (1.6, 0.5), (1.4, 0.1), (1.2, -0.3), (0.9, -0.12), (0.62, -0.5), (0.32, -0.25)]
        m.plate((s * 0.95, -0.3, 2.5), [(s * x, z) for x, z in pts], 0.12, "#C026A0", rot=(48, 0, 0), tex="leaf", c2="#7A1280")
        m.tube([(s * 0.9, -0.3, 2.5), (s * 1.5, -0.85, 3.1), (s * 2.55, -0.62, 2.85)], [0.14, 0.13, 0.05], f, sides=5, tex="skin", c2=d)


@S.model(tris=1100)
def Stitches(m):
    y, d = "#FFDF5E", "#FFA733"
    c, r = (0, 0.12, 2.85), (1.14, 1.02, 0.98)
    k = dict(tex="cloth", soft="b", ts=1.3)
    m.piece("Body", joint=(0, 0, 1.0))
    m.ball(c, r, y, c2=d, **k)
    m.ball((0, 0, 1.45), (0.82, 0.66, 0.85), y, c2=d, **k)
    patch(m, (0, 0, 1.45), (0.82, 0.66, 0.85), -8, -8, 36, 26, "#37C8B4", c2="#E9FFF6", tex="spots", ts=2.6, ticks=2, k1=1.1)
    patch(m, c, r, 74, 30, 21, 26, "#FF4F93", c2="#FFE3EF", tex="spots", ts=2.4, ticks=1)
    patch(m, c, r, -78, 26, 20, 24, "#37C8B4", c2="#1C8B9A", tex="stripes", ts=3, ticks=1)
    m.ball((0, -0.95, 2.75), (0.88, 0.62, 0.82), "#E8323F", tex="cloth", c2="#A3124A", soft="c")
    for i, (x, z, h) in enumerate(((-0.95, 0.55, "#A6E83C"), (-0.35, 1.0, "#FF9CD0"), (0.4, 0.95, "#FFFFFF"), (1.0, 0.5, "#4FE3D0"))):
        a, b = Vector((x * 0.5, -1.0, 2.9 + z * 0.4)), Vector((x * 1.25, -1.55, 2.95 + z * 1.35))
        m.tube([a, b], 0.075, "#E9EEF7", sides=5, curve=False, tex="metal")
        bead(m, b, 0.24, h, tex="glow")
    for i, (x, yy, z) in enumerate(((-1.15, 0.1, 3.4), (-0.75, 0.42, 3.72), (0.02, 0.6, 3.92), (0.78, 0.38, 3.76), (1.15, 0.0, 3.4), (0.0, -0.6, 4.1))):
        m.tube([(0, -0.2, 3.7), (x * 0.6, yy * 0.6 - 0.15, z + 0.34), (x, yy, z)], [0.22, 0.22, 0.18], "#E03A8A", sides=8, tex="stripes", c2="#8E1F7A", soft="h", ts=2.5)
    button(m, at(c, r, -25, 33, 1.0), (-0.25, 1, 0.95), 0.46, "#33205C")
    button(m, at(c, r, 27, 31, 1.0), (0.25, 1, 0.9), 0.37, "#D8263F")
    grin(m, c, r, 46, 2, 14, 12, color="#7A1238", lift=1.075, n=7, rows=1)
    for t in (-0.75, -0.38, 0, 0.38, 0.75):
        n = nrm(c, r, 46 * t, -4 + 14 * t * t)
        m.box(at(c, r, 46 * t, -4 + 14 * t * t, 1.05), (0.1, 0.4 - 0.1 * abs(t), 0.08), "#FFF6DC", rot=aim(n), bevel=0, tex="glow")
    for s in (-1, 1):
        m.piece("Arm" + "LR"[s > 0], joint=(s * 0.68, 0.05, 1.95))
        col, dark = (y, d) if s < 0 else ("#FF6FA8", "#C21F6B")
        m.tube([(s * 0.55, 0.0, 1.98), (s * 1.15, 0.35, 1.72), (s * 1.6, 0.95, 1.85)], [0.27, 0.26, 0.24], col, sides=7, tex="stripes" if s > 0 else "cloth", c2=dark, ts=3)
        m.ball((s * 1.66, 1.12, 1.92), (0.34, 0.38, 0.3), "#37C8B4" if s < 0 else y, tex="cloth", c2="#1C8B9A" if s < 0 else d, detail=1)
        col, dark = (y, d) if s > 0 else ("#FF6FA8", "#C21F6B")
        m.piece("Leg" + "LR"[s > 0], joint=(s * 0.4, 0, 0.95))
        m.cyl((s * 0.44, 0.0, 0.7), 0.27, 0.9, col, sides=7, tex="cloth", c2=dark, bevel=0)
        m.box((s * 0.5, 0.18, 0.24), (0.66, 0.98, 0.48), "#E8323F", bevel=0.2, tex="cloth", c2="#A3124A", smooth=True)


@S.model(tris=1100)
def Eyegor(m):
    t, d = "#1FD0B4", "#0F7F9C"
    c, look = (0, 0.12, 2.4), (0, 1, 0.8)
    m.piece("Body", joint=(0, 0, 1.2))
    eyeball(m, c, 1.3, look, "#FF8A1F", size=0.38)
    m.ball((0, -0.12, 1.72), (1.36, 1.28, 0.86), t, tex="skin", c2=d, soft="b")
    dd = Vector(look).normalized()
    up = Vector((1, 0, 0)).cross(dd).normalized()
    cut = math.radians(27)
    n, f = up * math.cos(cut) - dd * math.sin(cut), dd * math.cos(cut) + up * math.sin(cut)
    bm = bmesh.new()  # heavy eyelid: half a ball, melted into the body
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1.44)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context="VERTS")
    bmesh.ops.contextual_create(bm, geom=[e for e in bm.edges if e.is_boundary])
    bm.transform(n.to_track_quat("Z", "Y").to_matrix().to_4x4())
    m._add(bm, c, (0, 0, 0), t, tex="skin", c2=d, soft="b")
    for a in (-52, -18, 18, 52):
        q = f * math.cos(math.radians(a)) + Vector((1, 0, 0)) * math.sin(math.radians(a))
        spike(m, Vector(c) + q * 1.22 + n * 0.26, q + n * 0.7, 0.21, 0.78, "#8E1FA0", tex="plain")
    m.ball((0, 1.12, 1.48), (0.72, 0.3, 0.2), MOUTH, detail=1, tex="glow")
    m.piece("Jaw", joint=(0, 0.6, 1.3))
    m.ball((0, 0.95, 1.2), (0.92, 0.66, 0.34), t, tex="skin", c2=d, soft="j")
    for x, h in ((-0.62, 0.42), (-0.22, 0.26), (0.2, 0.26), (0.6, 0.5)):
        m.tooth((x, 1.36 - 0.3 * x * x, 1.42 + h * 0.4), 0.15, h, down=False)
    m.piece("Tail", joint=(0, -1.2, 2.3))
    m.tube([(0, -0.75, 2.1), (0.05, -1.55, 2.3), (0.22, -2.0, 2.85), (0.2, -2.15, 3.5), (-0.08, -2.3, 4.05), (-0.16, -2.35, 4.17)], [0.34, 0.32, 0.29, 0.27, 0.26, 0.14], "#FF5FA2", sides=8, tex="stripes", c2="#C21F7B", ts=1.6)
    for s in (-1, 1):
        m.piece("Leg" + "LR"[s > 0], joint=(s * 0.55, 0, 1.2))
        m.tube([(s * 0.52, -0.05, 1.3), (s * 0.62, -0.1, 0.3)], [0.27, 0.24], t, sides=7, tex="skin", c2=d)
        m.box((s * 0.66, 0.05, 0.2), (0.82, 1.1, 0.4), "#FFF1DC", bevel=0.18, tex="plain", smooth=True)
        m.ball((s * 0.66, 0.0, 0.34), (0.39, 0.52, 0.3), "#FF7A1F", tex="cloth", c2="#D8321F", detail=1)


@S.model(tris=1200)
def Crowbones(m):
    f, d = "#7E2160", "#D8408F"
    c, r = (0, 0.75, 2.95), (1.0, 1.0, 0.9)
    m.piece("Body", joint=(0, 0, 2.2))
    m.ball(c, r, BONE, tex="bone", c2=BONE2, soft="b")
    m.tube([(0, 1.0, 2.8), (0, 1.7, 2.78), (0, 2.3, 2.7)], [0.72, 0.5, 0.36], BONE, tex="bone", c2=BONE2, soft="b")  # bone beak grows out of the skull
    for s in (-1, 1):  # empty sockets under a bony brow, a mismatched spark glowing in each
        hole(m, c, r, s * 40, 33, 0.52, 0.42, "#3D0B30", tilt=24)
        m.tube([at(c, r, s * 10, 50, 1.0), at(c, r, s * 36, 66, 1.02), at(c, r, s * 72, 56, 1.0)], [0.1, 0.15, 0.1], BONE, tex="bone", c2=BONE2, soft="b")
        m.ball(at(c, r, s * 58, -10, 0.88), (0.28, 0.4, 0.2), BONE, tex="bone", c2=BONE2, soft="b")
        bead(m, at(c, r, s * 36, 33, 1.06), 0.2 if s < 0 else 0.14, "#D4FF3A", tex="glow", sides=7)
        feather(m, (s * 0.78, 0.5, 3.45), (s * 1.5, 0.0, 4.05), 0.27, d, (0.4 * s, 1, 0), f)
        m.tube([(s * 0.28, -0.6, 1.75), (s * 0.34, -0.35, 0.95)], [0.13, 0.11], BONE, sides=5, tex="bone", c2=BONE2)
        for a in (-0.7, 0.7):
            spike(m, (s * 0.34, -0.35, 1.02), (a, 1, -0.55), 0.12, 0.45, BONE, sides=4)
        m.box((s * 0.2, 1.85, 3.17), (0.1, 0.36, 0.2), "#3D0B30", rot=(-8, s * 24, s * -8), bevel=0, tex="glow")
    crack(m, c, r, [(0.02, 58, 0.03), (0.12, 66, 0.08), (-0.12, 77, 0.1), (0.12, 88, 0.11), (-0.1, 102, 0.1), (0.1, 116, 0.07), (0.0, 130, 0.02)], MOUTH)
    m.tube([(0, 2.02, 2.76), (0, 2.5, 2.68), (0, 3.1, 1.95)], [0.53, 0.43, 0.05], "#8E2468", sides=7, curve=False, tex="shell", c2="#3A1038")
    # ribcage running back behind the skull, so the bones show from above
    m.lathe((0, -0.85, 2.3), [(0, -0.95), (0.42, -0.6), (0.5, 0.0), (0.42, 0.6), (0, 0.95)], "#C8F24A", rot=(90, 0, 0), sides=7, tex="glow")
    for y, rr in ((-0.35, 0.62), (-0.85, 0.66), (-1.35, 0.54)):
        m.torus((0, y, 2.3), rr, 0.12, BONE, sides=8, ring=4, rot=(90, 0, 0), tex="bone", c2=BONE2)
    m.tube([(0, 0.1, 2.95), (0, -0.85, 3.0), (0, -1.75, 2.45)], [0.17, 0.17, 0.12], BONE, sides=5, curve=False, tex="bone", c2=BONE2)
    m.piece("Jaw", joint=(0, 1.2, 2.35))
    m.tube([(0, 1.1, 2.35), (0, 1.9, 2.1), (0, 2.6, 1.5)], [0.42, 0.37, 0.06], "#C8F24A", sides=6, curve=False, tex="shell", c2="#5FB02A")
    m.piece("Tail", joint=(0, -1.6, 2.35))
    for x in (-0.6, 0, 0.6):
        feather(m, (x * 0.2, -1.5, 2.4), (x * 1.4, -2.95 + abs(x) * 0.4, 2.2), 0.34, f if x else "#B52F7E", (1, 0, 0), d if x else "#6A1452")
    for s in (-1, 1):
        m.piece("Wing" + "LR"[s > 0], joint=(s * 0.5, -0.75, 2.1))
        arm = [Vector((s * 0.25, -0.6, 2.0)), Vector((s * 1.25, -0.75, 2.65)), Vector((s * 2.2, -0.65, 2.6))]
        m.tube(arm, [0.18, 0.16, 0.12], BONE, sides=5, curve=False, tex="bone", c2=BONE2)
        sheet(m, [(s * x, yy - 0.5, z - 0.4) for x, yy, z in ((0.45, -0.3, 2.3), (0.95, -1.95, 2.12), (1.3, -1.5, 2.35), (1.85, -2.6, 2.46), (2.15, -1.6, 2.58), (2.85, -2.1, 2.62), (2.75, -1.2, 2.76), (3.55, -1.0, 2.9), (2.2, -0.2, 2.82), (1.25, -0.28, 2.84))], 0.06, "#B9F03C", tex="feather", c2="#5FB02A")
        for i, (q, tip, w) in enumerate((((0.8, 2.6), (0.85, -1.45, 2.25), 0.4), ((1.3, 2.92), (1.6, -2.05, 2.6), 0.42), ((1.8, 2.9), (2.45, -1.65, 2.75), 0.4), ((2.1, 2.9), (3.05, -0.95, 3.0), 0.36))):
            feather(m, (s * q[0], -0.72, q[1] - 0.34), (s * tip[0], tip[1] - 0.5, tip[2] - 0.3), w * 1.12, (f, "#B52F7E")[i % 2], Vector((s, 0.1, 0.1)), (d, "#6A1452")[i % 2])


@S.model(tris=1100)
def Cauldrab(m):
    iron, rust = "#A8907C", "#D65A24"
    red, wine = "#FF4B3A", "#A8123F"
    lime, moss = "#B6F230", "#3FAE3A"
    m.piece("Body", joint=(0, 0, 1.1))
    m.lathe((0, 0, 0.6), [(0.6, 0), (1.12, 0.22), (1.45, 0.75), (1.36, 1.2), (1.12, 1.5)], iron, sides=14, tex="metal", c2=rust, ts=1.5)
    m.lathe((0, 0, 2.02), [(1.05, 0), (1.42, 0.02), (1.46, 0.26), (1.14, 0.32)], "#FFA23C", sides=14, tex="metal", c2="#C9401F")
    g = dict(tex="goo", c2=moss, soft="g")
    m.ball((0, 0, 2.25), (1.2, 1.2, 0.36), lime, **g)
    m.ball((0.5, -0.5, 2.55), (0.42, 0.42, 0.36), lime, **g)
    m.tube([(-0.85, 0.75, 2.42), (-1.12, 0.98, 2.38), (-1.18, 1.06, 1.95), (-1.14, 1.04, 1.45)], [0.24, 0.24, 0.19, 0.2], lime, **g)
    m.tube([(1.1, 0.5, 2.42), (1.36, 0.62, 2.36), (1.42, 0.66, 1.9)], [0.22, 0.22, 0.19], lime, **g)
    bead(m, (-0.55, -0.55, 2.72), 0.24, "#E6FF8A", tex="glow")
    bead(m, (0.75, -0.75, 3.1), 0.17, "#E6FF8A", tex="glow")
    for s in (-1, 1):
        # one huge startled eye on a tall stalk, one tiny one on a short stalk, staring different ways
        x, z, er, sr = (-0.46, 3.55, 0.6, 0.23) if s < 0 else (0.6, 2.98, 0.32, 0.19)
        m.tube([(x * 0.85, 0.1, 2.3), (x, 0.3, z - er * 0.6)], [sr * 1.15, sr], red, sides=6, tex="skin", c2=wine)
        eyeball(m, (x, 0.42, z), er, (s * 0.3, 1, 0.8 if s < 0 else 0.6), "#8A2BE0", size=0.36, seg=(14, 9) if s < 0 else (10, 7))
    grin(m, (0, 0, 1.38), (1.44, 1.44, 0.85), 38, 20, 10, 38, color="#DFFF5A", up=4, th=0.4, tw=0.15, lift=1.05)
    for s in (-1, 1):
        big = 1.2 if s > 0 else 0.92
        m.piece("Arm" + "LR"[s > 0], joint=(s * 1.15, 0.45, 1.35))
        m.tube([(s * 1.05, 0.4, 1.3), (s * 1.95, 0.75, 1.25), (s * 2.2, 1.35, 1.85)], [0.22, 0.21, 0.24], red, sides=6, curve=False, tex="skin", c2=wine)
        p = Vector((s * 2.2, 1.5, 2.15))
        k = dict(tex="skin", c2=wine, soft="c")
        m.ball(p, (0.46 * big, 0.36 * big, 0.5 * big), red, **k)
        m.tube([p + Vector((s * 0.2, 0.05, 0.25)) * big, p + Vector((s * 0.48, 0.18, 0.75)) * big, p + Vector((s * 0.1, 0.3, 1.25)) * big], [0.3 * big, 0.24 * big, 0.07], red, **k)
        m.tube([p + Vector((-s * 0.22, 0.05, 0.25)) * big, p + Vector((-s * 0.45, 0.18, 0.6)) * big, p + Vector((-s * 0.22, 0.28, 0.95)) * big], [0.22 * big, 0.17 * big, 0.06], "#FFB04A", **k)
        m.piece("Leg" + "LR"[s > 0], joint=(s * 1.0, -0.2, 1.1))
        for az in (78, 108, 140):
            x, y = math.sin(math.radians(az)) * s, math.cos(math.radians(az))
            m.tube([(x * 1.0, y * 1.0, 1.0), (x * 1.95, y * 1.95, 1.7), (x * 2.45, y * 2.45, 0.0)], [0.22, 0.22, 0.07], red, sides=5, curve=False, tex="stripes", c2=wine, ts=2)


@S.model(tris=1100)
def Hexhat(m):
    h, d = "#E33BE0", "#7A1FC8"
    lime = "#B6F230"
    c, r = (0, 0, 2.2), (1.14, 1.1, 1.0)
    m.piece("Body", joint=(0, 0, 1.55))
    k = dict(tex="cloth", c2=d, soft="b")
    m.ball(c, r, h, **k)
    m.tube([(0, 0, 1.35), (0, -0.05, 2.65), (0.05, -0.3, 3.55), (0.5, -0.6, 4.3), (1.25, -0.6, 4.45), (1.75, -0.4, 3.95)], [1.14, 0.97, 0.62, 0.4, 0.27, 0.16], h, **k)
    bm = bmesh.new()  # wavy brim: purple disc with a lime hem
    rings = []
    for rad, dz in ((0.8, 0.0), (1.72, 0.0)):
        q = [2 * math.pi * i / 15 for i in range(15)]
        rings.append([(rad * math.sin(a) * 1.12, rad * math.cos(a) * (0.88 if math.cos(a) > 0 else 1.0), 1.47 - (0.2 * math.cos(2 * a) if rad > 1 else 0)) for a in q])

    def ring(bm, a, b, t):
        vs = [[bm.verts.new((x, y, z + e)) for x, y, z in q] for q, e in ((a, t), (b, t), (b, -t), (a, -t))]
        for u in range(4):
            for i in range(15):
                j = (i + 1) % 15
                bm.faces.new((vs[u][i], vs[u][j], vs[(u + 1) % 4][j], vs[(u + 1) % 4][i]))

    ring(bm, rings[0], rings[1], 0.07)
    m._add(bm, (0, 0, 0), (0, 0, 0), h, tex="cloth", c2=d)
    bm = bmesh.new()
    ring(bm, [(x * 0.98, y * 0.98, z) for x, y, z in rings[1]], [(x * 1.13, y * 1.13, z) for x, y, z in rings[1]], 0.11)
    m._add(bm, (0, 0, 0), (0, 0, 0), lime, tex="cloth", c2="#4FB83A")
    m.lathe((0, 0, 1.45), [(1.0, 0), (1.24, 0.02), (1.2, 0.34), (1.0, 0.38)], lime, sides=15, tex="cloth", c2="#4FB83A")
    m.box((0, 1.2, 1.67), (0.5, 0.16, 0.42), "#FFD23A", bevel=0.05, tex="metal", c2="#D8781F")
    for s in (-1, 1):
        eye2(m, at(c, r, s * 24, 40, 0.94), 0.44, iris="#FF8A1F", lid=d, lid_open=0.66, tilt=20)
    grin(m, c, r, 42, 11, 12, 25, up=4, dn=2, th=0.26, tw=0.12, lift=1.06, n=9)
    star(m, (1.82, -0.28, 3.65), 0.48, "#FFE14A", rot=(35, 10, 0), tex="glow")
    for s in (-1, 1):
        m.piece("Leg" + "LR"[s > 0], joint=(s * 0.5, 0, 1.45))
        for i, col in enumerate(("#FFF6E0", lime, "#FFF6E0")):
            m.cyl((s * 0.55, 0.0, 0.5 + i * 0.34), 0.25, 0.34, col, sides=7, bevel=0, tex="cloth")
        m.tube([(s * 0.55, -0.34, 0.3), (s * 0.56, 0.0, 0.34), (s * 0.58, 0.32, 0.27), (s * 0.61, 0.6, 0.26), (s * 0.63, 0.74, 0.42)], [0.24, 0.35, 0.28, 0.22, 0.17], "#FF8A1F", sides=7, curve=False, tex="skin", c2="#D8321F")
        bead(m, (s * 0.63, 0.71, 0.53), 0.18, lime, sides=7, tex="cloth", c2="#4FB83A")


# ---------------------------------------------------------------- elites
@S.model(tris=2000)
def Boltbrute(m):
    g, d = "#A9E044", "#2FA873"
    sw, sd = "#FF8A26", "#B52A3C"
    m.piece("Body", joint=(0, 0, 2.4))
    m.box((0, -0.15, 4.9), (3.9, 2.4, 2.1), sw, bevel=0.6, taper=1.08, tex="stripes", c2=sd, soft="b", ts=1.7)
    m.ball((0, 0.2, 3.55), (1.75, 1.5, 1.3), g, tex="skin", c2=d, soft="s")
    m.box((0, -0.05, 2.5), (2.5, 1.9, 1.1), "#2B8F98", bevel=0.3, tex="cloth", c2="#1C4F7A", soft="p")
    for i, a in enumerate((-34, -14, 6, 26)):
        q = at((0, 0.2, 3.55), (1.75, 1.5, 1.3), a, 6 + a * 0.35, 1.0)
        m.box(q, (0.14, 0.55, 0.14), "#FFF6DC", rot=aimz(nrm((0, 0.2, 3.55), (1.75, 1.5, 1.3), a, 6), 20), bevel=0, tex="glow")
    for s in (-1, 1):  # neck coils
        n = Vector((s * 0.62, -0.25, 1)).normalized()
        b = Vector((s * 1.35, -0.45, 5.75))
        m.lathe(b, [(0.36, -0.1), (0.52, 0.12), (0.34, 0.27), (0.5, 0.42), (0.34, 0.57), (0.46, 0.72), (0.3, 0.86), (0.2, 1.1)], "#FFB04A", rot=aim(n), sides=9, tex="metal", c2="#C9401F")
        bead(m, b + n * 1.35, 0.46, "#FFF36B", sides=8, tex="glow")
        for k, a in enumerate((-50, 60)):
            t = (n + Vector((s * math.sin(math.radians(a)), 0, math.cos(math.radians(a)))) * 0.9).normalized()
            m.plate(b + n * 1.35, [(-0.13, 0.2), (0.12, 0.2), (0.0, 0.62), (0.2, 0.6), (-0.1, 1.25), (-0.02, 0.78), (-0.2, 0.8)], 0.13, "#8BF5FF", rot=(35, s * (30 + a), 0), tex="glow")
    m.piece("Head", joint=(0, 0.3, 5.7))
    k = dict(tex="skin", c2=d, soft="h")
    m.box((0, 0.95, 6.55), (2.15, 1.8, 1.7), g, bevel=0.4, **k)
    m.box((0, 1.6, 7.1), (2.1, 0.8, 0.5), g, bevel=0.2, **k)
    m.box((0, 0.7, 7.5), (2.25, 1.75, 0.55), "#E0318C", bevel=0.16, taper=0.92, tex="fur", c2="#8A1478")
    for i, x in enumerate((-0.92, -0.46, 0.0, 0.46, 0.92)):
        spike(m, (x, 1.5, 7.5), (x * 0.1, 0.7, -0.8), 0.3, 0.6 + 0.2 * (i % 2), "#E0318C", sides=4, tex="fur", c2="#8A1478")
    m.plate((0.3, 0.7, 7.83), [(-0.25, -0.8), (0.3, 0.05), (0.02, 0.05), (0.3, 0.8), (-0.3, -0.05), (-0.02, -0.05)], 0.12, "#FFF36B", rot=(-90, 0, 0), tex="glow")
    eye2(m, (-0.56, 1.8, 6.68), 0.58, iris="#FF7A1F", lid="#4FBF5A", lid_open=0.6, tilt=-12, seg=(12, 8))
    eye2(m, (0.6, 1.86, 6.62), 0.43, iris="#FF7A1F", lid="#4FBF5A", lid_open=0.85, tilt=10)
    m.box((0, 1.5, 5.85), (1.9, 1.1, 0.5), MOUTH, bevel=0.1, tex="glow")
    for x in (-0.55, 0.15):
        m.tooth((x, 2.02, 5.85), 0.2, 0.4)
    for s in (-1, 1):
        m.cyl((s * 1.15, 0.75, 6.3), 0.2, 0.5, "#FFB04A", rot=(0, 90, 0), sides=8, tex="metal", c2="#C9401F")
    m.piece("Jaw", joint=(0, 0.6, 5.6))
    m.box((0.18, 1.45, 5.35), (2.35, 1.75, 0.8), g, rot=(0, 9, -4), bevel=0.3, tex="skin", c2=d, soft="j")
    for x, h in ((-0.75, 0.85), (-0.2, 0.42), (0.35, 0.42), (1.0, 0.62)):
        m.tooth((x + 0.1, 2.12, 5.62 - x * 0.14 + h * 0.4), 0.21, h, down=False)
    for s in (-1, 1):
        side = "LR"[s > 0]
        ac, ad = (g, d) if s < 0 else ("#FF8FC0", "#C2327F")
        m.piece("Arm" + side, joint=(s * 1.75, 0, 5.3))
        m.ball((s * 2.15, 0.0, 5.25), (0.95, 0.95, 0.95), sw, tex="stripes", c2=sd, soft="u", ts=1.7)
        a = dict(tex="skin", c2=ad, soft="a")
        m.tube([(s * 2.3, 0.1, 5.0), (s * 2.85, 0.45, 3.9), (s * 2.85, 1.0, 2.9)], [0.62, 0.62, 0.72], ac, **a)
        m.box((s * 2.85, 1.2, 2.2), (1.5, 1.45, 1.25), ac, bevel=0.4, **a)
        for x in (-0.48, 0, 0.48):
            m.ball((s * 2.85 + x, 1.85, 2.0), (0.27, 0.42, 0.5), ac, **a)
        m.torus((s * 2.86, 0.74, 3.4), 0.68, 0.15, "#FFF6DC", rot=(29, 0, 0), sides=10, ring=4, tex="stripes", c2="#7A1238", ts=5)
        m.piece("Leg" + side, joint=(s * 0.75, 0, 2.5))
        m.box((s * 0.85, 0, 1.6), (1.1, 1.25, 1.5), "#2B8F98", bevel=0.2, tex="cloth", c2="#1C4F7A")
        m.box((s * 0.9, 0.3, 0.55), (1.4, 2.0, 1.1), "#B5532A", bevel=0.28, taper=(0.85, 0.75), tex="skin", c2="#6E1F2C")
        m.box((s * 0.9, 0.32, 0.14), (1.5, 2.15, 0.28), "#FFD23A", bevel=0.06, tex="plain")


@S.model(tris=2000)
def Grimgrave(m):
    t, d = "#1FA08C", "#0F5A6E"
    gold, gd = "#FFC93A", "#D8681F"
    k = dict(tex="cloth", c2=d, soft="b")
    m.piece("Body", joint=(0, 0, 1.2))
    m.tube([(0, 0, 1.3), (0, -0.1, 3.0), (0, -0.05, 4.6), (0, 0, 5.6)], [1.9, 1.5, 1.3, 0.9], t, **k)
    for i in range(8):
        a = math.radians(360 * i / 8 + 22)
        m.lathe((math.cos(a) * 1.5, math.sin(a) * 1.5, 0.25 + 0.3 * (i % 2)), [(0, 0), (0.35, 0.5), (0.68, 1.2), (0.6, 1.9), (0, 2.6)], t, sides=10, **k)
    m.lathe((0, -0.02, 4.35), [(1.95, 0), (1.55, 0.75), (0.95, 1.35)], t, sides=14, tex="cloth", c2=d)
    for i in range(14):  # pointed gold hem on the shoulder cape
        a = 2 * math.pi * (i + 0.5) / 14
        spike(m, (math.cos(a) * 1.86, math.sin(a) * 1.86, 4.5), (math.cos(a) * 0.35, math.sin(a) * 0.35, -1), 0.44, 0.75, gold, sides=4, tex="cloth", c2=gd)
    for s in (-1, 1):
        band(m, [(s * 0.45, 1.3, 4.4), (s * 0.5, 1.72, 3.0), (s * 0.56, 2.24, 1.35)], [0.28, 0.32, 0.4], 0.13, gold, tex="cloth", c2=gd)
    m.piece("Head", joint=(0, 0, 5.6))
    h = dict(tex="cloth", c2=d, soft="h")
    m.ball((0, -0.3, 6.65), (1.62, 1.3, 1.5), t, **h)
    m.tube([(0, -0.4, 7.4), (0, -1.0, 8.15), (0.1, -1.75, 8.35), (0.15, -2.2, 7.95)], [1.0, 0.6, 0.34, 0.14], t, **h)
    look = Vector((0, 1, 0.55)).normalized()
    m.torus(Vector((0, -0.1, 6.78)) + look * 0.72, 1.3, 0.27, gold, rot=aim(look), sides=16, ring=6, tex="cloth", c2=gd)
    c, r = (0, 0.85, 6.85), (1.12, 0.95, 1.0)
    m.ball(c, r, BONE, tex="bone", c2=BONE2, soft="k")
    m.box((0, 1.4, 6.15), (1.3, 0.8, 0.55), BONE, bevel=0.18, tex="bone", c2=BONE2, soft="k")
    for s in (-1, 1):
        eye2(m, at(c, r, s * 25, 24, 0.92), 0.46, white="#5A1238", iris="#FFA51F", size=0.7, seg=(12, 8))
    spike(m, at(c, r, 0, -2, 0.98), (0, 0.1, 1), 0.17, 0.32, "#5A1238", sides=4, tex="glow")
    m.teeth((0, 1.77, 5.92), 1.05, 5, 0.32)
    m.box((0, 1.1, 5.75), (0.95, 0.95, 0.75), MOUTH, bevel=0, tex="glow")  # throat: an open mouth is dark, not robe green
    m.piece("Jaw", joint=(0, 0.7, 6.0))
    for s in (-1, 1):
        m.box((s * 0.56, 0.85, 5.8), (0.24, 0.6, 1.0), BONE, bevel=0.06, tex="bone", c2=BONE2)
    m.box((0, 1.33, 5.46), (1.25, 1.15, 0.42), BONE, rot=(-6, 0, 0), bevel=0.14, tex="bone", c2=BONE2)
    m.box((0, 1.35, 5.69), (0.95, 0.85, 0.12), MOUTH, bevel=0, tex="glow")
    m.teeth((0, 1.76, 5.76), 0.8, 4, 0.26, down=False)
    for s in (-1, 1):
        side = "LR"[s > 0]
        m.piece("Arm" + side, joint=(s * 1.2, 0, 5.0))
        m.tube([(s * 0.95, 0, 5.0), (s * 1.9, 0.45, 4.7), (s * 2.55, 1.05, 4.2)], [0.55, 0.66, 0.92], t, tex="cloth", c2=d, soft="a")
        n = Vector((s * 0.62, 0.62, -0.48)).normalized()
        m.torus(Vector((s * 2.55, 1.05, 4.2)), 0.86, 0.19, gold, rot=aim(n), sides=12, ring=5, tex="cloth", c2=gd)
        hand = Vector((s * 2.95, 1.5, 3.95))
        m.tube([(s * 2.4, 0.95, 4.3), hand], [0.24, 0.26], BONE, sides=6, tex="bone", c2=BONE2)
        m.ball(hand, (0.42, 0.42, 0.36), BONE, detail=1, tex="bone", c2=BONE2)
    m.piece("ArmR")
    a, b = Vector((3.05, 1.95, 0.8)), Vector((2.85, 1.25, 7.9))
    m.tube([a, b], 0.16, "#D9702E", sides=7, curve=False, tex="wood", c2="#7A2340")
    for i in range(3):
        m.tube([(2.62, 1.55 + 0.1 * i, 3.75 + i * 0.22), (2.95, 2.1, 3.78 + i * 0.22), (3.3, 1.75, 3.75 + i * 0.22)], 0.12, BONE, sides=5, curve=False, tex="bone", c2=BONE2)
    pts = [(-0.35, -0.3), (0.0, 0.42), (0.7, 0.72), (1.5, 0.62), (2.25, 0.12), (2.75, -0.75), (2.85, -1.55), (2.35, -0.9), (1.7, -0.35), (1.0, -0.12), (0.4, -0.2)]
    m.plate((2.85, 1.25, 7.75), [(x * 1.18, z * 1.3) for x, z in pts], 0.18, "#C9FFEF", rot=(24, 0, 0), tex="metal", c2="#4FD8C0", bevel=0.0)
    bead(m, (2.86, 1.25, 7.75), 0.36, gold, sides=7, tex="metal", c2=gd)
    m.piece("ArmL")
    L = Vector((-3.0, 1.75, 2.75))
    m.torus(L + Vector((0, 0, 0.98)), 0.3, 0.09, gold, rot=(90, 0, 0), sides=8, ring=4, tex="metal", c2=gd)
    m.lathe(L, [(0.62, -0.72), (0.62, -0.55), (0.3, -0.5)], gold, sides=6, tex="metal", c2=gd, smooth=False)
    m.lathe(L, [(0.46, -0.6), (0.66, -0.2), (0.62, 0.2), (0.4, 0.48)], "#FFF07A", sides=6, tex="glow", smooth=False)
    m.lathe(L, [(0.5, 0.42), (0.52, 0.55), (0.12, 0.9)], gold, sides=6, tex="metal", c2=gd, smooth=False)
    for i in range(6):
        a = math.pi * i / 3
        m.box(L + Vector((math.cos(a) * 0.58, math.sin(a) * 0.58, -0.05)), (0.13, 0.13, 1.1), gold, bevel=0, tex="metal", c2=gd)


# ---------------------------------------------------------------- boss
@S.model(tris=5500, res=1024)
def CountGourdula(m):
    o, od = "#FF8A1C", "#D8391F"
    plum, pd = "#A82C62", "#5E1244"
    red, wine = "#F0263F", "#96103F"
    gold, gd = "#FFD03A", "#E0701F"
    v, vd = "#8FDB3A", "#1F8F55"
    glow = "#FFE640"
    c, r = Vector((0, 1.0, 11.6)), (4.7, 4.3, 3.5)
    front = (0, 30, 14)

    # ---- body: velvet coat, red waistcoat, ruffled shirt
    m.piece("Body", joint=(0, 0, 4.0))
    b = dict(tex="cloth", c2=pd, soft="b")
    m.ball((0, -0.2, 6.2), (3.1, 2.2, 2.4), plum, **b)
    m.tube([(0, -0.1, 7.0), (0, -0.1, 5.0), (0, -0.1, 3.2)], [2.7, 2.2, 2.6], plum, **b)
    m.ball((0, 0.75, 5.6), (1.95, 1.75, 2.35), red, tex="cloth", c2=wine, soft="w")
    for z in (4.0, 4.9, 5.8):
        bead(m, (0, 2.62 - 0.12 * (z - 5.2) ** 2, z), 0.3, gold, sides=8, tex="metal", c2=gd)
    for s in (-1, 1):
        band(m, [(s * 1.3, 1.55, 8.0), (s * 1.75, 2.25, 6.3), (s * 1.75, 2.35, 4.6), (s * 1.9, 2.55, 3.0)], [0.35, 0.42, 0.3, 0.3], 0.16, gold, tex="cloth", c2=gd)
    # ---- collar
    ring = []
    for i in range(11):
        a = math.radians(72 + 216 * i / 10)
        k = abs(i - 5) / 5
        x, y = math.sin(a), math.cos(a)
        ring.append([(x * 2.3, y * 1.9 - 0.2, 7.2), (x * 4.7, y * 4.0 - 0.5, 9.0), (x * 6.0, y * 5.0 - 0.6, 11.4 + 0.6 * k), (x * (6.6 + 0.5 * k**3), y * 5.6 - 0.6, 12.9 + 3.6 * k**2.2)])
    shell(m, ring, 0.0, 0.16, red, (0, 0, 12), tex="cloth", c2=wine)
    shell(m, ring, -0.18, 0.0, plum, (0, 0, 12), tex="cloth", c2=pd)
    m.tube([q[3] for q in ring], 0.24, gold, sides=5, curve=False, tex="metal", c2=gd)
    for q in (ring[0], ring[-1]):
        m.tube(q, [0.2, 0.2, 0.22, 0.24], gold, sides=5, curve=False, tex="metal", c2=gd)
    # ---- bat bow tie
    bat = [(0, -0.55), (0.35, -0.95), (0.75, -0.5), (1.25, -0.95), (1.75, -0.45), (2.35, -0.75), (2.75, 0.95), (1.7, 0.75), (0.85, 0.35), (0.62, 1.05), (0.28, 0.62)]
    bat = bat + [(-x, z) for x, z in reversed(bat[1:])]
    m.plate((0, 3.55, 7.0), bat, 0.36, "#FF3F9E", rot=(38, 0, 0), bevel=0.0, tex="cloth", c2="#B3148A")
    for s in (-1, 1):
        bead(m, (s * 0.3, 3.66, 7.25), 0.2, glow, tex="glow")

    # ---- cape halves, lined in crimson
    for s in (-1, 1):
        m.piece("Wing" + "LR"[s > 0], joint=(s * 1.6, -1.6, 8.0))
        grid = []
        for i in range(7):
            u = i / 6
            top = Vector((s * (-0.3 + 3.6 * u), -2.1 + 0.9 * u, 8.3 - 0.4 * u))
            bot = Vector((s * (0.05 + 9.15 * u), -6.4 + 3.9 * u * u, (0.25 if i % 2 == 0 else 1.75) + 2.0 * u**3))
            col = []
            for j in range(5):
                w = j / 4
                p = top.lerp(bot, w)
                p.x += s * 0.9 * u * math.sin(math.pi * w)
                p.y += (0.4 if i % 2 else -0.4) * w
                col.append(p)
            grid.append(col)
        shell(m, grid, 0.0, 0.16, red, front, tex="cloth", c2=wine)
        shell(m, grid, -0.18, 0.0, plum, front, tex="cloth", c2=pd)
        m.tube([q[-1] for q in grid], 0.24, gold, sides=5, curve=False, tex="metal", c2=gd)
        m.tube(grid[-1], 0.22, gold, sides=5, curve=False, tex="metal", c2=gd)

    # ---- head: ribbed pumpkin, carved and lit from inside
    m.piece("Head", joint=(0, 0.2, 8.6))
    pumpkin(m, c, r, o, od, lobes=11, tex="wood", ts=1.7)
    up = 13  # the carved face looks up at the camera
    top = lambda t: up + 2 + 16 * t * t
    low = lambda t: top(t) - 37 * (1 - abs(t) ** 2.4) - 3
    ts = [-1 + 2 * i / 10 for i in range(11)]
    strip(m, c, r, [(t * 64, low(t) - 6, top(t) + 5) for t in ts], "#9C1F2C", k1=1.055, rows=3)
    strip(m, c, r, [(t * 60, low(t), top(t)) for t in ts], glow, k1=1.08, rows=3)
    strip(m, c, r, [(-6, up + 9, up + 10), (0, up + 8, up + 18), (6, up + 9, up + 10)], glow, k1=1.115, rows=1)
    for az in (-40, 40):
        e = top(az / 60)
        strip(m, c, r, [(az - 6.5, e - 11, e + 2), (az + 6.5, e - 11, e + 2)], o, k1=1.125, rows=1, tex="wood", c2=od, ts=1.7)
    for s in (-1, 1):
        q = at(c, r, s * 20, top(0.33) + 2, 1.09)
        spike(m, q, (s * 0.05, 0.22, -1), 0.55, 2.3, "#FFF9E6", sides=7)
        strip(m, c, r, [(s * a, up + lo, up + hi) for a, lo, hi in ((5, 17, 21), (14, 15, 34), (28, 17, 49), (43, 29, 47), (51, 40, 43))], "#7A1238", k1=1.12, rows=3)  # the ribs bulge more the higher up they are
        eye2(m, at(c, r, s * 25, up + 32, 1.0), 1.25, iris="#FFCE00", white="#FF9A2E", size=0.74, lid=od, lid_open=0.8, tilt=26, seg=(16, 10), slit=True)
    m.tube([(0, 0.8, 14.6), (0.1, 0.5, 16.0), (0.8, 0.0, 17.1), (1.7, -0.2, 17.0)], [1.0, 0.62, 0.5, 0.42], "#7CB83A", sides=8, tex="wood", c2="#2C6B3C")
    for az, end, w, col in ((0, 67, 1.1, v), (-58, 58, 1.2, v), (58, 58, 1.2, v), (-112, 20, 1.6, vd), (112, 20, 1.6, vd), (180, 10, 1.7, vd)):
        sx = Vector((math.cos(math.radians(az)), -math.sin(math.radians(az)), 0))
        path = [at(c, r, az, e, k) for e, k in ((82, 1.04), (82 + (end - 82) * 0.4, 1.12 if col == v else 1.15), (82 + (end - 82) * 0.75, 1.12 if col == v else 1.16), (end, 1.06))]
        band(m, path, [0.4, w, w * 0.75, 0.05], [0.12, 0.14, 0.12, 0.04], col, side=sx, tex="leaf", c2="#167A5A" if col == v else "#0E5C52", ts=1.5)
    m.piece("Jaw", joint=(0, 1.2, 9.6))
    strip(m, c, r, [(t * 57, -58, low(t) + 1) for t in ts], o, k0=0.84, k1=1.09, rows=3, tex="wood", c2=od, ts=1.7, smooth=True)
    for az in (-21, 21):
        e = low(az / 57)
        strip(m, c, r, [(az - 6, e - 2, e + 11), (az + 6, e - 2, e + 11)], o, k0=0.92, k1=1.1, rows=1, tex="wood", c2=od, ts=1.7)

    # ---- vine arms with leaf claws
    for s in (-1, 1):
        side = "LR"[s > 0]
        m.piece("Arm" + side, joint=(s * 2.9, 0, 7.5))
        path = [Vector((s * x, y, z)) for x, y, z in ((2.6, 0.0, 7.6), (5.0, 0.2, 6.6), (7.3, 1.4, 7.2), (8.3, 3.0, 9.0))]
        m.tube(path, [0.7, 0.66, 0.62, 0.7], v, tex="leaf", c2=vd, soft="v", ts=2)
        coil = []
        for i in range(10):
            u = i / 9 * 3
            k = min(int(u), 2)
            q = path[k].lerp(path[k + 1], u - k)
            a = i * 1.35
            coil.append(q + Vector((s * 0.25 * math.sin(a), 0.72 * math.cos(a), 0.72 * math.sin(a))))
        m.tube(coil, 0.32, vd, tex="wood", c2="#0E5C52", soft="v")
        m.ball(path[3] + Vector((0, 0.1, 0.2)), (1.1, 0.9, 1.1), v, tex="leaf", c2=vd, soft="v")
        for i, (u, a) in enumerate(((0.9, 1.5), (1.4, 0.3), (1.9, 2.2), (2.4, 0.9))):
            k = min(int(u), 2)
            q = path[k].lerp(path[k + 1], u - k)
            spike(m, q, (s * 0.2, math.cos(a), math.sin(a) + 0.3), 0.32, 1.35, "#FFE9B8", sides=5)
        palm = path[3] + Vector((0, 0.2, 0.3))
        for a, ln in ((-78, 2.7), (-28, 3.7), (18, 3.8), (62, 3.3)):
            a = math.radians(a) * s
            d = Vector((math.sin(a), 0.35 * math.cos(a), 0.94 * math.cos(a)))
            sx = Vector((math.cos(a), -0.35 * math.sin(a), -0.94 * math.sin(a)))
            fwd = Vector((0, 1, -0.35)).normalized()
            band(m, [palm + d * 0.3, palm + d * ln * 0.45 + fwd * 0.15, palm + d * ln * 0.8 + fwd * 0.5, palm + d * ln + fwd * 1.25], [0.4, 0.98, 0.6, 0.05], [0.24, 0.24, 0.2, 0.06], v, side=sx, tex="leaf", c2=vd, ts=2)
        m.ball((s * 3.3, 0, 7.6), (1.5, 1.45, 1.35), plum, tex="cloth", c2=pd, soft="u")
        n = (path[1] - path[0]).normalized()
        m.torus(path[0].lerp(path[1], 0.82), 0.98, 0.3, gold, rot=aim(n), sides=12, ring=5, tex="cloth", c2=gd)
        m.piece("Leg" + side, joint=(s * 1.4, 0, 3.6))
        m.tube([(s * 1.35, 0, 3.8), (s * 1.6, 0.1, 1.2)], [1.15, 0.85], plum, sides=9, tex="stripes", c2=pd, ts=2)
        m.lathe((s * 1.6, 0.1, 1.1), [(1.0, 0), (1.12, 0.3), (1.0, 0.6)], gold, sides=10, tex="cloth", c2=gd)
        m.tube([(s * 1.6, -0.4, 0.82), (s * 1.7, 1.2, 0.86), (s * 1.9, 2.9, 0.68), (s * 2.0, 3.9, 1.1), (s * 2.0, 3.8, 1.85)], [0.85, 0.95, 0.65, 0.36, 0.12], red, sides=8, tex="skin", c2=wine, soft="t")


S.run()
