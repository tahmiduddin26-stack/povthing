"""More parkour gear for every planet: neutral, almost white, with dark arrows. The game multiplies it with planet colours.

Sizes, pivots and directions: PLANETS2.md, "New parkour gear". Same look as parkour.py."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *

import kit

S = kit.Set("parkour2")
WHITE, WHITE2 = "#E8EBF2", "#CFD4E0"  # main surface: comes out nearly white, the game multiplies it
LIGHT_, LIGHT2 = "#F4F6FA", "#D4D8E2"  # raised trims
MID, MID2 = "#A3A9BA", "#7C8296"  # frames, sides
DARK, DARK2 = "#4A4E60", "#34384A"  # arrows, gaps, rubber
base_ = dict(tex="stone", c2=WHITE2, ts=1.1)
wood_ = dict(tex="wood", c2="#C3C8D6", ts=1.2)
trim_ = dict(tex="skin", c2=LIGHT2, ts=1.4)
mid_ = dict(tex="metal", c2=MID2, ts=1.5)
dark_ = dict(tex="metal", c2=DARK2, ts=1.5)
paint_ = dict(tex="skin", c2=DARK2, ts=2.0)


class FlatPainter(kit.Painter):
    """Even light from top to bottom, for things that spin, repeat or get tinted."""

    def __init__(self, radius, height):
        super().__init__(radius, 0.01)


kit.Painter = FlatPainter

# Models seen from below or centred on the origin are built this much higher and exported at their true place:
# the kit deletes soles near the floor and paints everything under up = 0 dark.
LIFT = {"ParkWheel": 18.0, "ParkTubeMouth": 7.0, "ParkTubeRing": 5.0, "ParkGondola": 1.0, "ParkMetroDeck": 1.0}
_export = S._export


def _export_at_home(name, m, jobs, img, budget):
    up = Matrix.Translation((0, 0, LIFT.get(name, 0)))
    for js in jobs.values():
        for j in js:
            j[0].data.transform(up.inverted())
    _export(name, m, jobs, img, budget)
    for ob in S.final:
        ob.data.transform(up)


S._export = _export_at_home


def lifted(m):
    return moved(m, loc=(0, 0, LIFT[m.name]))


# ---------------------------------------------------------------------- helpers
def chevron(x, y, w, d, t, az=90):
    """Arrow head outline centred on x, y, pointing to az. w = width, d = depth of the point, t = thickness."""
    p = [(-w / 2, -d / 2 - t / 2), (0, d / 2 - t / 2), (w / 2, -d / 2 - t / 2), (w / 2, -d / 2 + t / 2), (0, d / 2 + t / 2), (-w / 2, -d / 2 + t / 2)]
    return turned(p, az - 90, x, y)


def patch(m, pts, color, up=(0, 0, 1), **kw):
    """landkit.patch, but arrows keep their notch: the kit's version cuts triangles with a stale normal."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    for q in me.polygons:
        if q.normal.dot(Vector(up)) < 0:
            q.flip()
    me.update()


def clip(poly, hull):
    """Part of a polygon inside a convex counter-clockwise outline."""
    for a, b in zip(hull, hull[1:] + hull[:1]):
        side = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        new = []
        for p, q in zip(poly, poly[1:] + poly[:1]):
            u, v = side(p), side(q)
            if u >= 0:
                new.append(p)
            if (u < 0) != (v < 0):
                t = u / (u - v)
                new.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        poly = new
        if len(poly) < 3:
            return []
    out = [p for p, q in zip(poly, poly[-1:] + poly[:-1]) if (Vector(p) - Vector(q)).length > 1e-3]
    return out if len(out) > 2 else []


def upright(m, loop, n, color, **kw):
    """Ring round the Y axis: loop = [(radius, y), ...] goes once round the cross-section. Corner 0 lies on +X."""
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for x, z in ngon(n, r)] for r, y in loop]
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def beam(m, a, b, w, y0, y1, color, w2=None, **kw):
    """Flat bar in the X-up plane from a to b, filling y0..y1 (6 faces)."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    s = Vector((-d.y, d.x))
    w2 = w2 or w
    return m.plate((0, (y0 + y1) / 2, 0), [tuple(p) for p in (a - s * w / 2, b - s * w2 / 2, b + s * w2 / 2, a + s * w / 2)], y1 - y0, color, **kw)


def both(m, poly, y, color, **kw):
    """The same flat paint on the front (+y) and the back (-y)."""
    for s in (1, -1):
        patch(m, [(a, s * y, b) for a, b in poly], color, up=(0, s, 0), **kw)


def on_facet(m, n, i, poly, radius, off, color, **kw):
    """Paint on facet i of an n-sided cone round Y. poly = (sideways, y); radius(y) = corner radius; off < 0 = inside wall."""
    a = rad(360 * (i + 0.5) / n)
    out, side = Vector((math.cos(a), 0, math.sin(a))), Vector((-math.sin(a), 0, math.cos(a)))
    k = math.cos(math.pi / n)
    pts = [out * (radius(y) * k + off) + side * u + Vector((0, y, 0)) for u, y in poly]
    patch(m, pts, color, up=out if off > 0 else -out, **kw)


# ---------------------------------------------------------------------- Ferris wheel
@S.model(tris=1200, res=1024)
def ParkWheel(m):
    """Ferris wheel round the Y axis, centre at the origin, rim middle at radius 14, 2 thick."""
    m.piece("Body")
    with lifted(m):
        for s in (-1, 1):
            y0, y1 = sorted((s * 0.3, s * 0.9))
            upright(m, [(13.3, y0), (14.7, y0), (14.7, y1), (13.3, y1)], 24, LIGHT_, **trim_)
            for k in range(8):
                beam(m, polar(1.2, 45 * k), polar(13.6, 45 * k), 0.95, y0, y1, WHITE, w2=0.62, tex="metal", c2=WHITE2, ts=2)
        for k in range(8):
            with moved(m, rot=(0, -45 * k, 0)):
                # axle block that carries a cabin, then a brace to the next spoke
                m.box((14, 0, 0), (2.0, 2.0, 2.0), MID, bevel=0, **mid_)
                beam(m, (7.6, 0), polar(7.6, 45), 0.6, -0.42, 0.42, MID, **mid_)
                q = [polar(r, a) for r, a in ((13.6, 15), (14.4, 15), (14.4, 30), (13.6, 30))]
                both(m, q, 0.94, DARK, **paint_)
            for a in (15, 30):
                with moved(m, rot=(0, -45 * k - a, 0)):
                    m.lathe((14.3, 0, 0), [(0.8, 0), (0.8, 0.75), (0.4, 1.25)], LIGHT_, rot=(0, 90, 0), sides=5, smooth=False, tex="glow")
        m.lathe((0, 0, 0), [(2.0, -0.96), (2.6, -0.7), (2.6, 0.7), (2.0, 0.96)], MID, rot=(90, 0, 0), sides=8, smooth=False, **mid_)
        both(m, ngon(8, 1.1), 1.0, DARK, **paint_)


@S.model(tris=350, res=1024)
def ParkWheelLeg(m):
    """A-frame, 14 wide, 1.6 deep, 20 high. The axle lies in the open cradle: its middle is at up 20."""
    m.piece("Body")
    for s in (-1, 1):
        m.box((s * 5.6, 0, 0.55), (2.8, 1.6, 1.1), MID, bevel=0.2, **mid_)
        beam(m, (s * 5.6, 0.7), (s * 1.25, 18.6), 1.5, -0.55, 0.55, WHITE, w2=1.25, tex="metal", c2=WHITE2, ts=1.5)
        d = (Vector((s * 1.25, 18.6)) - Vector((s * 5.6, 0.7)))
        for t in (0.13, 0.27, 0.53, 0.8):  # warning bands climb the legs
            a = Vector((s * 5.6, 0.7)) + d * t
            w = 1.5 - 0.25 * t
            both(m, turned(chevron(0, 0, w * 0.86, 0.55, 0.5), math.degrees(math.atan2(d.y, d.x)) - 90, *a), 0.59, DARK, **paint_)
    beam(m, (-4.0, 7.2), (4.0, 7.2), 1.2, -0.42, 0.42, LIGHT_, **trim_)
    beam(m, (-2.5, 13.4), (2.5, 13.4), 1.0, -0.42, 0.42, LIGHT_, **trim_)
    beam(m, (0, 7.4), (0, 13.2), 0.8, -0.35, 0.35, MID, **mid_)
    # cradle: half a ring, open on top
    n = 6
    outer = [polar(2.6, 180 + 180 * i / n, 0, 20) for i in range(n + 1)]
    inner = [polar(1.35, 360 - 180 * i / n, 0, 20) for i in range(n + 1)]
    m.plate((0, 0, 0), outer + inner, 1.54, LIGHT_, **trim_)
    m.plate((0, 0, 0), [polar(1.4, 180 + 180 * i / n, 0, 20) for i in range(n + 1)], 1.0, DARK, **dark_)
    for a in (205, 270, 335):
        both(m, ngon(6, 0.3, *polar(1.98, a, 0, 20)), 0.8, DARK, **paint_)


@S.model(tris=650, res=1024)
def ParkGondola(m):
    """Round cabin roof, 10 across, flat top at up 3, hanger stub at up 0."""
    m.piece("Body")
    n = 16
    with lifted(m):
        drum(m, 0, 0, [(0.9, 0), (0.9, 0.7)], MID, n=8, **mid_)
        drum(m, 0, 0, [(1.5, 0.55), (4.1, 1.6), (4.5, 2.4)], DARK, n=n, **dark_)
        rim(m, ngon(n, 5.0), ngon(n, 4.35), 2.2, 3.0, LIGHT_, ch=0.19, **trim_)
        drum(m, 0, 0, [(4.4, 2.3), (4.4, 2.91)], DARK, n=n, **dark_)
        decal(m, ngon(n, 4.12), 2.94, WHITE, **base_)
        for k in range(8):  # parasol stripes
            a = 45 * k
            decal(m, [polar(1.7, a), polar(4.0, a), polar(4.0, a + 22.5), polar(1.7, a + 22.5)], 2.97, MID, tex="skin", c2="#8F96AA", ts=1.4)
        ringpaint(m, 0, 0, 2.97, 1.25, 1.75, DARK, n=n, lift=0.015, **paint_)
        decal(m, ngon(n, 0.7), 3.0, DARK, **paint_)
        for i in range(n):  # scalloped valance, striped
            with moved(m, rot=(0, 0, 22.5 * i + 11.25)):
                m.plate((0, 4.62, 0), [(-0.93, 2.4), (-0.93, 1.55), (-0.5, 1.05), (0.5, 1.05), (0.93, 1.55), (0.93, 2.4)], 0.36, (WHITE, DARK)[i % 2], **(trim_ if i % 2 == 0 else dark_))


# ---------------------------------------------------------------------- metronome
@S.model(tris=500, res=1024)
def ParkMetroBase(m):
    """Metronome body, 9 x 7 x 7. The arm swings left and right in a trench that is open on top, in front and at the sides."""
    m.piece("Body")
    chunk(m, octo(9, 0.9, 7), 0, 1.2, MID, ch=0.3, drop=0.35, **mid_)
    half = lambda z: 3.85 - (z - 1.1) * 0.27
    face = lambda z: 2.95 - (z - 1.1) * 0.19

    def shell(outline, near, far, color, **kw):
        """Slab whose outside follows the sloping face of the wedge."""
        bm = bmesh.new()
        a, b = [[bm.verts.new((x, f(z), z)) for x, z in outline] for f in (near, far)]
        k = len(a)
        for i in range(k):
            bm.faces.new((a[i], a[(i + 1) % k], b[(i + 1) % k], b[i]))
        caps = [bm.faces.new(a), bm.faces.new(b)]
        bm.normal_update()
        bmesh.ops.triangulate(bm, faces=caps)
        m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)

    trench = 0.7
    u = [(-half(1.1), 1.1), (half(1.1), 1.1), (half(6.4), 6.4), (0.95, 6.4), (0.95, 2.5), (-0.95, 2.5), (-0.95, 6.4), (-half(6.4), 6.4)]
    shell(u, face, lambda z: trench, WHITE, **wood_)
    shell([(-half(1.1), 1.1), (half(1.1), 1.1), (half(6.4), 6.4), (-half(6.4), 6.4)], lambda z: -face(z), lambda z: -trench, WHITE, **wood_)
    m.box((0, 0, 1.6), (6.6, 1.6, 1.4), DARK, bevel=0, **dark_)
    for s in (-1, 1):  # low end walls close the trench at the sides, the arm swings over them
        loft(m, [(rect(0.8, 1.6, s * (half(z) - 0.46)), z) for z in (1.1, 3.6)], MID, **mid_)
    # bright lids on the walls
    w = half(6.4) + 0.2
    d = face(6.4) + 0.2
    for s in (-1, 1):
        chunk(m, [(s * 0.85, trench - 0.1), (s * w, trench - 0.1), (s * w, d), (s * 0.85, d)], 6.3, 7.0, LIGHT_, ch=0.14, drop=0.2, **trim_)
    chunk(m, rect(2 * w, d - trench + 0.1, 0, -(d + trench - 0.1) / 2), 6.3, 7.0, LIGHT_, ch=0.14, drop=0.2, **trim_)

    def paint(poly, s, color, lift=0.04, **kw):
        patch(m, [(x, s * (face(z) + lift), z) for x, z in poly], color, up=(0, s, 0.2), **kw)

    # dial: marks fan out from the foot of the slot
    for s in (-1, 1):
        for r, a in ((2.7, 33), (2.7, 59)):
            c = Vector(polar(r, 90 - s * a, 0, 2.6))
            t = Vector(polar(1, 90 - s * a))
            q = Vector((-t.y, t.x)) * 0.17
            paint([tuple(p) for p in (c - t * 0.5 - q, c + t * 0.5 - q, c + t * 0.5 + q, c - t * 0.5 + q)], 1, DARK, **paint_)
        paint(chevron(s * 2.15, 2.1, 1.0, 0.55, 0.45, 0 if s > 0 else 180), 1, DARK, **paint_)
    # back: one big dial with the needle in the middle
    for a in (-60, -30, 0, 30, 60):
        c, t = Vector(polar(2.45, 90 + a, 0, 2.3)), Vector(polar(1, 90 + a))
        q = Vector((-t.y, t.x)) * 0.17
        l = 0.5
        if abs(c.x) + 0.3 < half(c.y):
            paint([tuple(p) for p in (c - t * l - q, c + t * l - q, c + t * l + q, c - t * l + q)], -1, DARK, **paint_)
    paint(ngon(8, 0.6, 0, 2.3), -1, DARK, **paint_)


@S.model(tris=200)
def ParkMetroArm(m):
    """Swinging arm, foot at the origin, 16 long, weight at two thirds. The game stretches it."""
    m.piece("Body")
    m.plate((0, 0, 0), octo(1.2, 0.35, 1.2, 0, 0.6), 0.9, MID, **mid_)
    beam(m, (0, 0.6), (0, 15.4), 0.62, -0.3, 0.3, LIGHT_, tex="metal", c2=LIGHT2, ts=2)
    for z in (3.4, 6.2, 13.7):
        m.box((0, 0, z), (0.74, 0.72, 0.8), DARK, bevel=0, **dark_)
    m.plate((0, 0, 0), [(-0.45, 9.3), (0.45, 9.3), (0.7, 9.7), (0.7, 11.7), (0.45, 12.1), (-0.45, 12.1), (-0.7, 11.7), (-0.7, 9.7)], 0.94, WHITE, **trim_)
    both(m, rect(1.0, 0.45, 0, 10.25), 0.5, DARK, **paint_)
    both(m, rect(1.0, 0.45, 0, 11.15), 0.5, DARK, **paint_)
    m.box((0, 0, 15.5), (1.0, 0.9, 1.0), MID, bevel=0.15, **mid_)


@S.model(tris=450, res=1024)
def ParkMetroDeck(m):
    """Platform on the tip of the arm, 11 x 11, flat top at up 2.6, joint ball at up 0."""
    m.piece("Body")
    p = octo(11, 2.4)
    with lifted(m):
        m.lathe((0, 0, 0), [(0.7, 0), (1.25, 0.4), (1.25, 0.95), (0.8, 1.4)], LIGHT_, sides=8, smooth=False, **mid_ | dict(c2=LIGHT2))
        loft(m, [(octo(3.2, 0.8), 1.0), (inset(p, 1.3), 1.55), (inset(p, 0.5), 1.95)], DARK, **dark_)
        rim(m, p, inset(p, 0.95), 1.7, 2.6, LIGHT_, ch=0.24, **trim_)
        chunk(m, inset(p, 0.85), 1.8, 2.51, DARK, ch=0, **dark_)
        decal(m, inset(p, 1.2), 2.54, WHITE, **wood_)
        for s in (-1, 1):
            a = 0 if s > 0 else 180
            decal(m, chevron(s * 2.95, 0, 4.6, 1.5, 1.15, a), 2.57, DARK, **paint_)
            # side blocks where the swing pushes
            m.box((s * 4.8, 0, 1.4), (1.0, 4.2, 0.8), MID, bevel=0.14, **mid_)
            m.box((0, s * 4.8, 1.4), (3.2, 1.0, 0.8), MID, bevel=0.14, **mid_)
        decal(m, ngon(8, 1.25, 0, 0, 22.5), 2.57, DARK, **paint_)
        decal(m, ngon(8, 0.8, 0, 0, 22.5), 2.6, LIGHT_, **trim_)


# ---------------------------------------------------------------------- geyser
@S.model(tris=600, res=1024)
def ParkGeyser(m):
    """Steam vent, 9 x 9 x 2.6, hole radius 2.6. Extra = the lid that pops up."""
    m.piece("Body")
    n = 16
    hoop(m, [(ngon(n, 3.9), 0), (ngon(n, 3.9), 1.25), (ngon(n, 2.85), 2.1), (ngon(n, 2.6), 2.1), (ngon(n, 2.6), 0)], DARK, **dark_)
    decal(m, ngon(n, 2.65), 0.2, "#2C3042", tex="metal", c2="#20232F", ts=1.5)
    slope = math.degrees(math.atan2(0.65, 1.45))
    for k in range(8):
        big = k % 2 == 0
        with moved(m, rot=(0, 0, 45 * k)):
            # corner lists: (out, half width) at the hole, at the shoulder and at the foot
            top = 2.6 if big else 2.4
            rows = [[(2.72, -0.98), (4.5, -1.68), (4.5, 1.68), (2.72, 0.98)], [(2.72, -0.98), (4.5, -1.68), (4.5, 1.68), (2.72, 0.98)], [(2.72, -0.98), (4.17, -1.55), (4.17, 1.55), (2.72, 0.98)]]
            zs = [[0, 0, 0, 0], [1.2, 1.2, 1.2, 1.2], [top, top - 0.65, top - 0.65, top]]
            bm = bmesh.new()
            vs = [[bm.verts.new((x, y, z)) for (x, y), z in zip(r, h)] for r, h in zip(rows, zs)]
            for a, b in zip(vs, vs[1:]):
                for i in range(4):
                    bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
            bm.faces.new(vs[0][::-1])
            bm.faces.new(vs[-1])
            m._add(bm, (0, 0, 0), (0, 0, 0), WHITE if big else MID, smooth=False, **(base_ if big else mid_))
            with moved(m, loc=(3.445, 0, top - 0.325), rot=(0, slope, 0)):
                if big:
                    decal(m, chevron(0, 0, 1.9, 0.6, 0.55, 180), 0.04, DARK, **paint_)
                else:
                    m.lathe((0.05, 0, -0.03), [(0.5, 0), (0.36, 0.2)], LIGHT_, sides=6, smooth=False, **trim_)
    m.piece("Extra", joint=(0, 0, 1.8))
    drum(m, 0, 0, [(2.3, 1.5), (2.5, 1.65), (2.5, 1.9), (2.3, 2.04)], LIGHT_, n=n, **trim_)
    for k in range(4):  # slits that let the steam out, and a hub
        with moved(m, rot=(0, 0, 90 * k + 45)):
            decal(m, chevron(1.45, 0, 1.7, 0.45, 0.42, 0), 2.07, DARK, **paint_)
    decal(m, ngon(8, 0.6), 2.07, DARK, **paint_)
    decal(m, ngon(8, 0.33), 2.1, LIGHT_, **trim_)


# ---------------------------------------------------------------------- vacuum tube
@S.model(tris=600, res=1024)
def ParkTubeMouth(m):
    """Funnel you jump into. Opening (radius 3.6) at the origin looks to +Y, narrows to 2.9 at y = -5. Open right through."""
    m.piece("Body")
    n = 16
    inner = lambda y: 3.6 + 0.14 * y
    outer = lambda y: 4.2 + 0.16 * y
    with lifted(m):
        upright(m, [(inner(-0.5), -0.5), (outer(-0.5), -0.5), (outer(-5), -5), (2.9, -5)], n, WHITE, **base_)
        upright(m, [(3.6, 0), (4.35, 0), (4.8, -0.4), (4.8, -1.0), (4.35, -1.4), (inner(-0.6), -0.6)], n, LIGHT_, **trim_)
        upright(m, [(3.3, -4.2), (3.85, -4.2), (3.85, -4.95), (3.3, -4.95)], n, MID, **mid_)
        for i in range(n):
            if i % 2 == 0:
                for y in (-1.5, -3.3):
                    on_facet(m, n, i, chevron(0, y, 1.05, 0.65, 0.55, -90), inner, -0.04, DARK, **paint_)
                on_facet(m, n, i, chevron(0, -2.8, 1.15, 0.75, 0.6, -90), outer, 0.04, DARK, **paint_)
            else:
                on_facet(m, n, i, rect(1.1, 0.42, 0, -0.7), lambda y: 4.8, 0.03, DARK, **paint_)


@S.model(tris=200)
def ParkTubeRing(m):
    """Clamp round the glass tube: inner radius 2.9, outer 3.5, 1 thick, centre at the origin."""
    m.piece("Body")
    n = 16
    with lifted(m):
        upright(m, [(2.9, -0.5), (3.32, -0.5), (3.5, -0.3), (3.5, 0.3), (3.32, 0.5), (2.9, 0.5)], n, LIGHT_, **trim_)
        for i in range(0, n, 2):
            on_facet(m, n, i, rect(0.95, 0.42), lambda y: 3.5, 0.025, DARK, **paint_)


# ---------------------------------------------------------------------- portal
def doorway(r, foot, n=10):
    """Outline of a round-topped opening (x, up), centre of the arch at up 6.5, counter-clockwise."""
    return [(-r, foot), (r, foot)] + [polar(r, 180 * i / n, 0, 6.5) for i in range(n + 1)]


@S.model(tris=1100, res=1024)
def ParkPortal(m):
    """Magic door frame, 10 x 2.4 x 12, hole 7 wide from up 0.4 to 10. Extra = the swirl that fills the hole."""
    m.piece("Body")

    def frame_ring(r0, r1, f0, f1, d, color, ch=0.0, **kw):
        a, b = doorway(r0, f0), doorway(r1, f1)
        c = doorway(r1 - ch, f1 + (ch if f1 > 0 else 0))
        hoop(m, [(a, -d), (c, -d), (b, -d + ch), (b, d - ch), (c, d), (a, d)] if ch else [(a, -d), (b, -d), (b, d), (a, d)], color, rot=(90, 0, 0), **kw)

    frame_ring(3.7, 4.6, 0.2, 0.0, 0.8, WHITE, **base_)
    frame_ring(3.5, 3.95, 0.4, 0.0, 1.0, LIGHT_, **trim_)
    # arch stones, the top one is the keystone
    for i in range(6):
        c = (12, 40, 66)[i % 3]
        a = c if i < 3 else 180 - c
        h = 11.5
        m.plate((0, 0, 0), [polar(3.85, a - h, 0, 6.5), polar(4.95, a - h, 0, 6.5), polar(5.0, a, 0, 6.5), polar(4.95, a + h, 0, 6.5), polar(3.85, a + h, 0, 6.5)], 2.1, (LIGHT_, MID, LIGHT_)[i % 3], **(trim_ if i % 3 != 1 else mid_))
    m.plate((0, 0, 0), [(-0.75, 9.95), (0.75, 9.95), (1.25, 11.5), (0.7, 12.0), (-0.7, 12.0), (-1.25, 11.5)], 2.34, WHITE, bevel=0.0, **trim_)
    both(m, [(0, 10.3), (0.6, 11.05), (0, 11.75), (-0.6, 11.05)], 1.2, DARK, **paint_)
    for s in (-1, 1):
        m.box((s * 4.28, 0, 0.7), (1.44, 2.4, 1.4), MID, bevel=0.18, **mid_)
        m.box((s * 4.28, 0, 5.75), (1.44, 2.3, 0.8), DARK, bevel=0.14, **dark_)
        chunk(m, rect(1.05, 1.9, s * 4.4), 1.3, 5.5, WHITE, ch=0.0, **base_)
        for z in (2.3, 3.4, 4.5):
            both(m, chevron(s * 4.43, z, 0.82, 0.4, 0.42), 0.99, DARK, **paint_)
    m.piece("Extra", joint=(0, 0, 5.2))
    hole = doorway(3.5, 0.4)
    m.plate((0, 0, 0), hole, 0.24, LIGHT_, tex="glow")

    steps = 9
    for k in range(4):
        for a0, wide, color, kw in ((90 * k, 36, DARK, paint_), (90 * k + 54, 14, MID, mid_)):
            for s in (1, -1):
                bm = bmesh.new()
                for i in range(steps):
                    q = []
                    for r, w in ((i, 0), (i + 1, 0), (i + 1, wide), (i, wide)):
                        r = 0.35 + 5.6 * (r / steps) ** 1.15
                        q.append(polar(r, a0 + w + 215 * (r / 6) ** 0.75, 0, 5.2))
                    q = clip(ccw(q), hole)
                    if q:
                        bm.faces.new([bm.verts.new((x, s * 0.15, z)) for x, z in q])
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
                m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
                me = m.pieces["Extra"]["parts"][-1]["ob"].data
                for f in me.polygons:
                    if f.normal.y * s < 0:
                        f.flip()
                me.update()
    both(m, ngon(8, 0.55, 0, 5.2), 0.15, DARK, **paint_)


S.run()
