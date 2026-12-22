"""Neon Undercity: 11 painted-metal machine monsters (magenta, cyan, taxi yellow, orange, white, lime)."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from kit import INK, shade
from mathutils import Euler, Matrix, Vector

S = kit.Set("neon")

PINK, CYAN, TAXI, ORANGE, WHITE, LIME = "#FF3DA5", "#1FDCFF", "#FFD42E", "#FF7A24", "#F4F2FF", "#9BEA2C"
STEEL, STEEL2 = "#C9D2EA", "#8E8CC4"
RUBBER = "#5C5488"
MAW = "#3A0F45"


def _mat(loc, rot):
    return Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4()


class Frame:
    """A tilted workbench: shapes placed in here are given in its own coordinates.
    Rot (20, 0, 0) leans a front face back so the high camera sees it. Everything defaults to painted metal."""

    def __init__(self, m, loc=(0, 0, 0), rot=(0, 0, 0), up=None):
        self.m = m
        self.M = (up.M if up else Matrix()) @ _mat(loc, rot)

    def _at(self, loc, rot):
        w = self.M @ _mat(loc, rot)
        return tuple(w.translation), tuple(math.degrees(a) for a in w.to_euler())

    def box(self, loc, size, c, rot=(0, 0, 0), **kw):
        kw.setdefault("tex", "metal")
        l, r = self._at(loc, rot)
        self.m.box(l, size, c, rot=r, **kw)

    def cyl(self, loc, r, h, c, rot=(0, 0, 0), **kw):
        kw.setdefault("tex", "metal")
        l, ro = self._at(loc, rot)
        self.m.cyl(l, r, h, c, rot=ro, **kw)

    def cone(self, loc, r, h, c, rot=(0, 0, 0), **kw):
        l, ro = self._at(loc, rot)
        self.m.cone(l, r, h, c, rot=ro, **kw)

    def ball(self, loc, r, c, rot=(0, 0, 0), **kw):
        kw.setdefault("tex", "metal")
        l, ro = self._at(loc, rot)
        self.m.ball(l, r, c, rot=ro, **kw)

    def lathe(self, loc, prof, c, rot=(0, 0, 0), **kw):
        kw.setdefault("tex", "metal")
        l, ro = self._at(loc, rot)
        self.m.lathe(l, prof, c, rot=ro, **kw)

    def plate(self, loc, outline, thick, c, rot=(0, 0, 0), **kw):
        kw.setdefault("tex", "metal")
        l, ro = self._at(loc, rot)
        self.m.plate(l, outline, thick, c, rot=ro, **kw)

    def tube(self, pts, radii, c, **kw):
        kw.setdefault("tex", "metal")
        self.m.tube([tuple(self.M @ Vector(p)) for p in pts], radii, c, **kw)

    def cable(self, pts, radii, c, sides=7, smooth=2, cuts=(), closed=False, **kw):
        """Tube that never twists: each ring is the last one carried along. smooth = points per span.
        cuts = ring numbers where the mesh is split, so spirals do not unwrap on top of themselves.
        closed = the last point joins the first with no end caps; only for flat loops with smooth=1."""
        kw.setdefault("tex", "metal")
        P = [self.M @ Vector(p) for p in pts]
        R = list(radii) if hasattr(radii, "__len__") else [radii] * len(P)
        if smooth > 1:
            q, rr = [], []
            for i in range(len(P) - 1):
                a, b, c2_, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
                for k in range(smooth):
                    t = k / smooth
                    q.append(0.5 * ((2 * b) + (c2_ - a) * t + (2 * a - 5 * b + 4 * c2_ - d) * t * t + (3 * b - a - 3 * c2_ + d) * t**3))
                    rr.append(R[i] + (R[i + 1] - R[i]) * t)
            P, R = q + [P[-1]], rr + [R[-1]]
        bm = bmesh.new()
        rows, x, last = [], None, None
        for i, p in enumerate(P):
            d = (P[(i + 1) % len(P)] - P[i - 1] if closed else P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            if x is None:
                x = d.orthogonal().normalized()
            else:
                x = last.rotation_difference(d) @ x
                x = (x - d * x.dot(d)).normalized()
            last = d
            y = d.cross(x)
            rows.append([bm.verts.new(p + (x * math.cos(2 * math.pi * j / sides) + y * math.sin(2 * math.pi * j / sides)) * R[i]) for j in range(sides)])
        for i, (a, b) in enumerate(zip(rows, rows[1:] + rows[:1] if closed else rows[1:])):
            if i in cuts:
                a = [bm.verts.new(v.co) for v in a]
            for j in range(sides):
                bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j]))
        if not closed:
            bm.faces.new(rows[0])
            bm.faces.new(rows[-1])
        self.m._add(bm, (0, 0, 0), (0, 0, 0), c, **kw)

    def eye(self, loc, r, look=(0, 1, 0.75), **kw):
        """look stays in world space."""
        self.m.eye(tuple(self.M @ Vector(loc)), r, look=look, **kw)

    def ring(self, loc, prof, c, rot=(0, 0, 0), sides=12, **kw):
        """Closed (radius, z) loop spun around Z: tyres, bezels, rotor guards. No caps."""
        kw.setdefault("tex", "metal")
        bm = bmesh.new()
        rows = [[bm.verts.new((r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), z)) for r, z in prof] for i in range(sides)]
        n = len(prof)
        for i in range(sides):
            a, b = rows[i], rows[(i + 1) % sides]
            for j in range(n):
                bm.faces.new((a[j], b[j], b[(j + 1) % n], a[(j + 1) % n]))
        l, ro = self._at(loc, rot)
        self.m._add(bm, l, ro, c, **kw)

    def decal(self, loc, pts, c, rot=(0, 0, 0), lift=0.02, sink=0.05, **kw):
        """Flat painted patch facing local +Y, outline (x, z): two triangles per quad.
        Its hidden twin sinks into the surface, so the kit sees a closed shape and drops it."""
        kw.setdefault("tex", "plain")
        bm = bmesh.new()
        for y in (lift, -sink):
            bm.faces.new([bm.verts.new((x, y, z)) for x, z in pts])
        l, ro = self._at(loc, rot)
        self.m._add(bm, l, ro, c, smooth=False, **kw)
        me = self.m.pieces[self.m.current]["parts"][-1]["ob"].data
        want = Euler([math.radians(a) for a in ro]).to_matrix() @ Vector((0, 1, 0))
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        for f, sign in zip(bm.faces, (1, -1)):
            f.normal_update()
            if f.normal.dot(want) * sign < 0:
                f.normal_flip()
        bm.to_mesh(me)
        bm.free()

    def rect(self, loc, w, h, c, rot=(0, 0, 0), skew=0.0, **kw):
        w, h = w / 2, h / 2
        self.decal(loc, [(-w - skew, -h), (w - skew, -h), (w + skew, h), (-w + skew, h)], c, rot, **kw)

    def disc(self, loc, r, c, rot=(0, 0, 0), n=8, **kw):
        self.decal(loc, [(r * math.cos(2 * math.pi * (i + 0.5) / n), r * math.sin(2 * math.pi * (i + 0.5) / n)) for i in range(n)], c, rot, **kw)

    def hazard(self, loc, w, h, n, rot=(0, 0, 0), lift=0.02, base=TAXI, dark="#2C2350"):
        """Yellow strip with n slanted dark bars."""
        if base:
            self.rect(loc, w, h, base, rot, lift=lift)
        step = w / n
        sk = min(h * 0.4, step * 0.45)
        for i in range(n):
            x = -w / 2 + step * (i + 0.5)
            q = Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4() @ Vector((x, 0, 0))
            self.rect(tuple(q), step * 0.42, h, dark, rot, skew=sk, lift=lift * 2)

    def fangs(self, loc, width, n, h, down=True, c="#FFF7E0", r=None, bow=0.0, tilt=0, sides=4):
        """Row of teeth across local X."""
        r = r or width / n * 0.52
        for i in range(n):
            t = 0 if n == 1 else (i / (n - 1)) * 2 - 1
            hh = h * (1 - 0.22 * abs(t))
            self.cone((loc[0] + t * (width / 2 - r * 0.7), loc[1] - bow * t * t, loc[2] + (-hh if down else hh) * 0.42), r, hh, c,
                      rot=((180 if down else 0) + tilt, 0, 0), sides=sides, tex="bone", c2="#E0B27A", smooth=False)


def inset(pts, d):
    """The same outline, d smaller all round (mitred corners), so a decal stays inside its plate."""
    P = [Vector((x, z)) for x, z in pts]
    turn = 1 if sum(a.x * b.y - b.x * a.y for a, b in zip(P, P[1:] + P[:1])) > 0 else -1
    out = []
    for i, p in enumerate(P):
        u, v = (p - P[i - 1]).normalized(), (P[(i + 1) % len(P)] - p).normalized()
        n = Vector((-u.y, u.x)) + Vector((-v.y, v.x))
        out.append(tuple(p + n * (d * turn / max(0.5 * n.length_squared, 0.05))))
    return out


def along(d):
    """Rotation that turns local Z into direction d."""
    return tuple(math.degrees(a) for a in Vector(d).to_track_quat("Z", "Y").to_euler())


def both(fn):
    for s in (-1, 1):
        fn(s, "L" if s < 0 else "R")


@S.model(tris=1100)
def Glitchling(m):
    P2 = "#C013C9"
    m.piece("Body", joint=(0, 0, 0.7))
    b = Frame(m, (0, -0.1, 0.62), (17, 0, 0))
    b.box((-0.05, 0, 0.34), (2.2, 1.95, 0.72), PINK, c2=P2)
    b.box((0.5, 0.03, 0.8), (2.3, 1.95, 0.3), CYAN, c2="#1C7BFF", bevel=0.07)
    b.box((-0.15, 0, 1.3), (2.35, 2.05, 0.8), PINK, c2=P2)
    b.box((-0.62, 0.02, 1.76), (2.2, 1.95, 0.26), TAXI, c2=ORANGE, bevel=0.07)
    b.box((0.18, 0, 2.2), (2.35, 2.05, 0.76), PINK, c2=P2)
    # torn-off pixels climbing off one corner, dropping off the other
    b.box((1.15, -0.6, 2.62), (0.8, 0.8, 0.6), CYAN, c2="#1C7BFF", bevel=0.06)
    b.box((1.5, -0.62, 2.98), (0.5, 0.5, 0.46), WHITE, bevel=0)
    b.box((0.62, -0.55, 2.72), (0.45, 0.45, 0.42), TAXI, bevel=0)
    b.box((1.68, -0.45, 2.5), (0.36, 0.36, 0.36), PINK, bevel=0)
    # dead pixels on the top and front
    up = (90, 0, 0)
    for x, y, w, h, c in ((-0.55, -0.5, 0.42, 0.42, "#FF9AD6"), (-0.2, -0.72, 0.28, 0.28, WHITE), (0.1, -0.2, 0.9, 0.16, "#C013C9"), (-0.45, 0.12, 0.6, 0.16, "#C013C9"), (0.75, 0.3, 0.3, 0.3, "#FF9AD6"), (-0.62, 0.42, 0.24, 0.24, CYAN)):
        b.rect((x, y, 2.58), w, h, c, up)
    for x, z, w, c in ((-0.7, 0.42, 0.5, "#C013C9"), (0.35, 0.3, 0.8, "#C013C9"), (0.8, 0.5, 0.2, WHITE), (-0.35, 0.22, 0.22, CYAN)):
        b.rect((x, 0.975, z), w, 0.14, c)
    b.box((-1.2, 0.75, 0.75), (0.5, 0.5, 0.4), CYAN, bevel=0)
    b.box((-1.3, -0.6, 2.2), (0.55, 0.55, 0.5), CYAN, bevel=0)
    # face
    b.box((-0.12, 0.96, 1.28), (1.7, 0.2, 0.6), MAW, tex="glow", bevel=0)
    for x, w in ((-0.72, 0.3), (-0.36, 0.26), (0.0, 0.3), (0.42, 0.34)):
        b.box((x, 1.05, 1.47), (w, 0.16, 0.24), WHITE, bevel=0, tex="bone", c2="#C9B8F0")
    for x, w in ((-0.55, 0.28), (0.18, 0.3)):
        b.box((x, 1.05, 1.08), (w, 0.16, 0.22), WHITE, bevel=0, tex="bone", c2="#C9B8F0")
    b.eye((-0.4, 0.92, 2.28), 0.47, iris="#0FA8D8", size=0.6)
    b.eye((0.72, 0.95, 2.16), 0.4, iris="#0FA8D8", size=0.6)

    def side(s, n):
        m.piece("Arm" + n, joint=(s * 1.05, 0.1, 1.75))
        w = Frame(m)
        w.box((s * 1.45, 0.25, 1.72), (0.95, 0.5, 0.46), WHITE, rot=(0, s * -14, 0), bevel=0.06, c2=STEEL2)
        w.box((s * 1.95, 0.55, 1.95), (0.72, 0.85, 0.68), PINK, c2=P2, bevel=0.08)
        for k in (-0.24, 0.02, 0.28):
            w.box((s * 1.95 + k, 1.08, 2.05), (0.18, 0.4, 0.24), WHITE, bevel=0, tex="bone")
        m.piece("Leg" + n, joint=(s * 0.55, 0, 0.8))
        w.box((s * 0.55, 0, 0.62), (0.55, 0.6, 0.6), CYAN, c2="#1C7BFF", bevel=0)
        w.box((s * 0.6, 0.2, 0.24), (0.85, 1.2, 0.48), TAXI, c2=ORANGE, bevel=0.1)

    both(side)


@S.model(tris=1100)
def Scootron(m):
    T, T2 = "#1FE0C4", "#0B8FC4"
    CREAM = "#FFF0D2"
    m.piece("Body", joint=(0, 0, 0.95))
    w = Frame(m)
    u = Frame(m, (0, 0, 0.3))  # everything above the wheel
    ax = (0, 90, 0)
    c = (0, 0.75, 1.1)
    w.lathe(c, [(0.68, -0.38), (1.05, -0.22), (1.05, 0.22), (0.68, 0.38)], RUBBER, rot=ax, sides=14, c2="#3E3470")
    w.ring(c, [(1.0, -0.15), (1.1, -0.15), (1.1, 0.15), (1.0, 0.15)], CYAN, rot=ax, sides=14, tex="glow")
    w.cyl(c, 0.7, 0.82, CREAM, rot=ax, sides=12, bevel=0, c2="#E8A060")
    w.cyl(c, 0.34, 1.02, ORANGE, rot=ax, sides=8, bevel=0, c2="#E0243C")
    for s in (-1, 1):
        w.box((s * 0.54, 0.52, 1.8), (0.16, 0.42, 1.6), STEEL, rot=(17, 0, 0), bevel=0, c2=STEEL2)
    # mudguard: the top slice of a bigger wheel
    w.lathe(c, [(1.14, -0.38), (1.28, -0.22), (1.28, 0.22), (1.14, 0.38)], CREAM, rot=ax, sides=14, c2="#E8A060")
    part = m.pieces["Body"]["parts"][-1]["ob"].data
    bm = bmesh.new()
    bm.from_mesh(part)
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(0, 0.75, 1.8), plane_no=(0, 0.6, -1), clear_outer=True)
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
    bm.to_mesh(part)
    bm.free()
    # leg shield with a cream trim, rounded tail, two-tone side panels, long seat
    u.box((0, 0.44, 2.2), (2.2, 0.22, 1.5), CREAM, rot=(20, 0, 0), bevel=0, taper=1.05, c2="#E8A060")
    u.box((0, 0.6, 2.18), (1.9, 0.22, 1.3), T, rot=(20, 0, 0), bevel=0.1, taper=1.05, c2=T2)
    u.box((0, -0.95, 2.05), (1.6, 2.6, 1.15), T, rot=(6, 0, 0), bevel=0.32, taper=(0.75, 0.9), c2=T2)
    for s in (-1, 1):
        q = Frame(m, (s * 0.82, -1.2, 1.78), (6, s * -8, 0), up=u)
        q.box((0, 0, 0), (0.42, 1.7, 0.8), CREAM, bevel=0.16, c2="#E8A060")
        for i in range(3):
            q.rect((s * 0.21, 0.32 - i * 0.32, 0.02), 0.14, 0.4, ORANGE, rot=(0, 0, s * -90), skew=0.08)
    u.box((0, -1.05, 2.72), (0.95, 1.7, 0.34), ORANGE, rot=(6, 0, 0), bevel=0.12, tex="cloth", c2="#D42A4A")
    u.box((0, -2.0, 2.95), (0.8, 0.24, 0.6), CREAM, rot=(-14, 0, 0), bevel=0, c2="#E8A060")
    u.box((0, -2.22, 2.2), (0.6, 0.2, 0.3), PINK, bevel=0, tex="glow")
    u.tube([(0.75, -0.7, 1.35), (0.95, -1.7, 1.25), (1.02, -2.5, 1.7)], [0.15, 0.17, 0.3], STEEL, sides=7, c2=STEEL2, curve=False)
    u.box((0, 0.98, 2.42), (1.35, 0.5, 0.5), MAW, bevel=0, tex="glow")

    m.piece("Jaw", joint=(0, 0.55, 2.5))
    j = Frame(m, (0, 0.6, 2.1), (14, 0, 0), up=u)
    j.box((0, 0.5, 0.02), (1.55, 0.95, 0.3), CREAM, bevel=0.1, c2="#E8A060")
    j.fangs((0, 0.86, 0.14), 1.3, 4, 0.36, down=False)

    m.piece("Head", joint=(0, 0.4, 3.0))
    u.ball((0, 0.35, 3.05), (0.98, 0.78, 0.58), T, c2=T2, soft="h")
    u.box((0, 0.1, 3.58), (0.3, 1.0, 0.3), CREAM, rot=(12, 0, 0), bevel=0, taper=0.6, c2="#E8A060")
    # face: a dark visor with two glowing headlight slots
    v = Frame(m, (0, 0.96, 3.24), (40, 0, 0), up=u)
    v.box((0, -0.16, 0), (2.12, 0.46, 0.86), CREAM, bevel=0.1, c2="#E8A060")
    v.box((0, 0.05, 0), (1.9, 0.24, 0.66), "#2C2350", bevel=0.06, tex="plain")
    for s in (-1, 1):
        v.box((s * 0.47, 0.17, 0), (0.75, 0.12, 0.32), "#FFF07A", rot=(0, s * -14, 0), bevel=0, tex="glow")
    u.fangs((0, 1.08, 2.76), 1.0, 3, 0.26)
    for s in (-1, 1):
        u.tube([(s * 0.6, 0.15, 3.15), (s * 1.35, 0.0, 3.2), (s * 1.75, 0.1, 3.75)], [0.17, 0.16, 0.15], STEEL, sides=6, c2=STEEL2, curve=False)
        u.tube([(s * 1.68, 0.08, 3.6), (s * 1.84, 0.2, 4.0), (s * 1.8, 0.42, 4.4)], [0.23, 0.24, 0.15], ORANGE, sides=6, c2="#D42A4A", curve=False)
        u.cyl((s * 1.55, -0.28, 3.3), 0.36, 0.14, PINK, rot=(-55, 0, 0), sides=8, bevel=0)
        u.disc((s * 1.55, -0.28 + 0.07 * math.sin(math.radians(55)), 3.3 + 0.07 * math.cos(math.radians(55))), 0.27, CYAN, rot=(35, 0, 0), tex="glow")


@S.model(tris=1100)
def Dumpstron(m):
    G, G2, G3 = "#5BD836", "#12A36B", "#A6F04A"
    m.piece("Body", joint=(0, 0, 0.8))
    b = Frame(m, (0, 0, 0.55))
    b.box((0, 0, 0.75), (2.55, 1.65, 1.5), G, c2=G2, taper=(1.16, 1.14), bevel=0.12)
    b.hazard((0, 0.875, 0.34), 2.3, 0.44, 6, rot=(-4, 0, 0))
    for x in (-0.95, 0, 0.95):
        b.box((x, 0.93, 0.98), (0.2, 0.16, 0.7), G3, c2=G, rot=(-4, 0, 0), bevel=0)
    # rim, open top full of rubbish
    b.box((0, 0.98, 1.52), (3.25, 0.3, 0.3), G3, c2=G, bevel=0.08)
    b.box((0, -0.95, 1.52), (3.25, 0.26, 0.3), G3, c2=G, bevel=0)
    for s in (-1, 1):
        b.box((s * 1.5, 0, 1.52), (0.26, 1.8, 0.3), G3, c2=G, bevel=0)
        b.box((s * 1.6, 0.05, 1.0), (0.4, 0.95, 0.42), TAXI, c2=ORANGE, bevel=0.08)
    b.rect((0, 0.0, 1.5), 2.8, 1.8, MAW, rot=(90, 0, 0), tex="glow")
    m.ball((-0.75, -0.3, 2.1), (0.62, 0.55, 0.45), "#B25CFF", detail=1, tex="cloth", c2="#5C2BD0")
    m.ball((0.55, -0.45, 2.1), (0.55, 0.5, 0.42), "#FF5FA8", detail=1, tex="cloth", c2="#B0209A")
    tg = dict(tex="spots", c2="#FF9CC0", ts=1.6, soft="t")
    m.ball((0.25, 0.55, 2.2), (0.42, 0.85, 0.16), "#FF5C94", rot=(4, 0, 0), **tg)
    m.ball((0.28, 1.3, 1.85), (0.42, 0.17, 0.5), "#FF5C94", rot=(-6, 0, 0), **tg)
    # teeth: whatever was in the bin
    t = Frame(m, (0, 0.98, 2.18))
    t.cone((-1.25, 0, 0.2), 0.24, 0.62, WHITE, rot=(0, 8, 0), sides=5, tex="bone", smooth=False)
    t.cyl((-0.75, 0, 0.2), 0.17, 0.5, CYAN, sides=6, top=0.1, bevel=0, rot=(0, -10, 0), tex="crystal", c2="#1C7BFF")
    t.cone((-0.3, 0, 0.18), 0.2, 0.5, "#FFE9B8", sides=5, tex="bone", smooth=False)
    t.cone((0.82, 0, 0.2), 0.24, 0.6, WHITE, rot=(0, -6, 0), sides=5, tex="bone", smooth=False)
    t.cyl((1.28, 0, 0.17), 0.17, 0.46, "#FF5A3C", sides=6, bevel=0, rot=(0, 12, 0))

    m.piece("Head", joint=(0, -0.95, 2.2))
    h = Frame(m, (0, -0.98, 2.2), (36, 0, 0))
    h.box((0, 1.02, 0.12), (3.3, 2.15, 0.26), G3, c2=G, bevel=0.09)
    for x in (-1.0, 0, 1.0):
        h.box((x, 0.85, 0.28), (0.26, 1.7, 0.16), G, c2=G2, bevel=0)
    star = [(0.42 * k * math.cos(math.radians(90 + 36 * i)), 0.42 * k * math.sin(math.radians(90 + 36 * i))) for i, k in ((i, 1 if i % 2 == 0 else 0.45) for i in range(10))]
    h.decal((0.5, 0.75, 0.25), [(-x, z) for x, z in star], PINK, rot=(90, 0, 180))
    h.rect((-0.5, 0.95, 0.25), 0.55, 0.36, WHITE, rot=(90, 0, 14))
    h.cyl((0, 0.02, 0.05), 0.2, 2.9, STEEL, rot=(0, 90, 0), sides=6, bevel=0, c2=STEEL2)
    h.fangs((-0.62, 1.95, 0.05), 1.3, 3, 0.42)
    h.fangs((0.85, 1.95, 0.05), 0.95, 2, 0.5)
    h.eye((-0.68, 1.9, 0.42), 0.48, iris="#8A2BE2", lid=G2, lid_open=0.75)
    h.eye((0.62, 1.92, 0.36), 0.4, iris="#8A2BE2", lid=G2, lid_open=0.5)

    def leg(s, n):
        m.piece("Leg" + n, joint=(s * 0.7, 0, 0.75))
        w = Frame(m)
        w.cyl((s * 0.7, 0, 0.55), 0.3, 0.6, STEEL, sides=7, bevel=0, c2=STEEL2)
        w.box((s * 0.74, 0.18, 0.24), (0.88, 1.25, 0.48), ORANGE, c2="#E0243C", bevel=0.12, taper=(0.85, 0.8))

    both(leg)


@S.model(tris=1100)
def Dronee(m):
    W2 = "#B9A8F0"
    m.piece("Body", joint=(0, 0, 2.5))
    w = Frame(m)
    f = Frame(m, (0, 0.1, 2.5), (38, 0, 0))  # local +Y = where the lens looks
    k = dict(tex="metal", c2=W2, soft="b")
    m.ball((0, 0, 2.5), (1.0, 1.05, 0.78), WHITE, **k)
    m.box((0, -0.75, 2.6), (1.15, 1.0, 0.7), WHITE, bevel=0.25, **k)
    f.ring((0, 0.62, 0), [(0.7, 0.3), (0.98, 0.22), (1.02, -0.2), (0.72, -0.3)], WHITE, rot=(-90, 0, 0), sides=14, c2=W2)
    f.ring((0, 0.62, 0), [(0.64, 0.2), (0.84, 0.36), (0.84, 0.1)], "#FF5A1F", rot=(-90, 0, 0), sides=14, c2="#E0243C")
    f.eye((0, 0.42, 0), 0.8, iris="#0AB4F0", white="#DDF8FF", look=(0, 1, 0.78), size=0.68)
    # hazard battery on its back, antenna, status lights
    w.box((0, -1.0, 2.98), (0.9, 0.75, 0.34), TAXI, bevel=0.08, c2=ORANGE)
    w.hazard((0, -1.0, 3.15), 0.76, 0.6, 3, rot=(90, 0, 0), base=None)
    w.tube([(0.35, -0.55, 3.0), (0.42, -0.75, 3.6)], [0.08, 0.06], STEEL, sides=5, curve=False)
    m.ball((0.42, -0.75, 3.7), 0.18, PINK, detail=1, tex="glow")
    m.box((0, 0.62, 1.84), (0.95, 0.6, 0.42), MAW, bevel=0, tex="glow")
    w.fangs((0, 0.94, 1.95), 0.86, 3, 0.24)

    m.piece("Jaw", joint=(0, 0.1, 1.75))
    j = Frame(m, (0, 0.1, 1.6), (12, 0, 0))
    j.box((0, 0.62, 0), (1.25, 1.1, 0.3), ORANGE, bevel=0.1, c2="#E0243C")
    j.fangs((0, 1.04, 0.13), 1.1, 4, 0.34, down=False)

    def wing(s, n):
        m.piece("Wing" + n, joint=(s * 0.75, -0.1, 2.6))
        for y, z in ((0.8, 2.75), (-1.2, 2.95)):
            c = (s * 1.9, y, z)
            q = Frame(m, c, (0, s * -10, 0))
            w.tube([(s * 0.6, y * 0.35, 2.6), (c[0], y, z - 0.05)], [0.2, 0.13], WHITE, sides=5, curve=False, c2=W2)
            q.ring((0, 0, 0.02), [(0.72, -0.1), (0.9, -0.12), (0.9, 0.12), (0.72, 0.1)], ORANGE if y > 0 else PINK, sides=12, c2="#E0243C" if y > 0 else "#8E1BD0")
            q.cyl((0, 0, 0), 0.2, 0.4, STEEL, sides=6, bevel=0, c2=STEEL2)
            for a in (20, 110):
                q.box((0, 0, 0.1), (1.42, 0.24, 0.05), CYAN, rot=(12, 0, a + y * 30), bevel=0, tex="plain")

    both(wing)


@S.model(tris=1100)
def Zapcan(m):
    B, B2 = "#2F8BFF", "#5A3CF0"
    m.piece("Body", joint=(0, 0, 0.7))
    b = Frame(m, (0, -0.12, 0.62), (15, 0, 0))
    b.lathe((0, 0, 0), [(0.92, 0), (1.08, 0.14), (1.08, 0.72), (1.08, 1.72)], TAXI, sides=14, c2=ORANGE)
    b.lathe((0, 0, 0), [(1.14, 1.62), (1.14, 2.3), (0.98, 2.46), (0.5, 2.46)], B, sides=14, c2=B2)
    b.lathe((0, 0, 0), [(1.0, -0.02), (1.14, 0.08), (1.14, 0.3), (1.0, 0.36)], STEEL, sides=14, c2=STEEL2)
    # cap: steel disc with a big white plus, the terminal is its centre
    b.cyl((0, 0, 2.48), 0.92, 0.14, "#7C78C8", sides=14, bevel=0, c2="#4A3A9A")
    for sz in ((1.72, 0.4, 0.12), (0.4, 1.72, 0.12)):
        b.box((0, 0, 2.58), sz, WHITE, bevel=0, tex="glow", c2="#D8D0FF")
    b.lathe((0, 0, 0), [(0.33, 2.55), (0.33, 2.78), (0.24, 2.85)], STEEL, sides=8, c2=STEEL2)
    for i in range(5):
        a = math.radians(i * 72 + 20)
        d = Vector((math.cos(a), math.sin(a), 1.35)).normalized()
        b.cone(tuple(Vector((0, 0, 2.76)) + d * 0.34), 0.17, 0.95 if i % 2 else 0.7, "#BFF8FF" if i % 2 else CYAN, rot=along(d), sides=4, tex="glow")
    # face: electrocuted, two bulging eyes of different size staring at each other
    b.eye((-0.44, 0.9, 1.9), 0.55, look=(0.35, 1, 0.75), iris="#E0189A", white="#FFF9C8", size=0.35)
    b.eye((0.56, 0.93, 1.84), 0.42, look=(-0.35, 1, 0.75), iris="#E0189A", white="#FFF9C8", size=0.35)
    b.box((0, 0.9, 1.1), (1.42, 0.6, 0.64), MAW, bevel=0.08, tex="glow")
    b.fangs((0, 1.19, 1.44), 1.35, 4, 0.34, c=WHITE)
    b.fangs((0, 1.19, 0.95), 1.0, 3, 0.28, down=False, c=WHITE)
    # charge meter
    for i, c in enumerate((LIME, LIME, "#FFE14A")):
        b.box((-0.34 + 0.34 * i, 1.03 - 0.1 * abs(i - 1), 0.54), (0.27, 0.18, 0.2), c, rot=(0, 0, 18 * (1 - i)), bevel=0, tex="glow")
    # plus sign on the back of the cap
    for sz in ((0.62, 0.14, 0.2), (0.2, 0.14, 0.62)):
        b.box((0, -1.1, 1.98), sz, WHITE, bevel=0)

    def side(s, n):
        m.piece("Arm" + n, joint=(s * 0.95, 0, 2.0))
        a = Frame(m, (s * 0.9, 0.05, 2.05), (48, 0, 0))
        bolt = [(-0.1, 0.3), (0.85, 0.75), (0.85, 0.28), (2.0, 0.85), (0.95, -0.55), (0.82, -0.05), (-0.1, -0.35)]
        a.plate((0, 0, 0), [(s * x, z) for x, z in bolt], 0.3, TAXI, c2=ORANGE, bevel=0.05)
        a.decal((0, 0.15, 0), [(s * x, z) for x, z in inset(bolt, 0.13)], "#FFF6B0", tex="glow")
        m.piece("Leg" + n, joint=(s * 0.48, 0, 0.75))
        w = Frame(m)
        w.cyl((s * 0.48, 0, 0.55), 0.26, 0.6, STEEL, sides=7, bevel=0, c2=STEEL2)
        w.box((s * 0.52, 0.2, 0.24), (0.8, 1.15, 0.48), B, c2=B2, bevel=0.12, taper=(0.85, 0.8))

    both(side)


@S.model(tris=1100)
def Boombox(m):
    R, R2 = "#FF4848", "#C2188A"
    CREAM = "#FFF0D2"
    m.piece("Body", joint=(0, 0, 0.9))
    b = Frame(m, (0, -0.1, 0.85), (22, 0, 0))
    b.box((0, 0, 1.0), (3.7, 1.35, 2.05), R, bevel=0.2, c2=R2)
    b.box((0, 0.03, 1.0), (3.85, 1.05, 0.3), CREAM, bevel=0, c2="#E8A060")
    fr = (0, 0.675)
    for s in (-1, 1):
        b.ring((s * 1.1, 0.7, 1.05), [(0.6, 0.1), (0.8, 0.12), (0.86, -0.1), (0.6, -0.1)], CREAM, rot=(-90, 0, 0), sides=14, c2="#E8A060")
        b.disc((s * 1.1, 0.7, 1.05), 0.66, "#5B3A9E", n=12)
        b.eye((s * 1.1, 0.66, 1.05), 0.5, iris="#0AB4F0", size=0.64)
        b.box((s * 1.1, 0.72, 1.78), (1.15, 0.5, 0.2), R2, rot=(0, s * 14, 0), bevel=0.06)
    # tape-deck mouth
    b.box((0, 0.66, 0.82), (0.95, 0.14, 0.95), MAW, bevel=0, tex="glow")
    b.fangs((0, 0.76, 1.26), 0.9, 3, 0.34)
    for i, h in enumerate((0.16, 0.3, 0.22, 0.34, 0.12)):  # equaliser
        b.rect((-0.36 + i * 0.18, 0.675, 1.46 + h / 2), 0.13, h, (LIME, LIME, TAXI, "#FF9AD6", LIME)[i], tex="glow")
    # big keys on top
    for i, c in enumerate((CYAN, WHITE, TAXI, WHITE, LIME)):
        b.box((-0.96 + i * 0.48, 0.28, 2.08), (0.38, 0.42, 0.26 if i != 1 else 0.14), c, bevel=0)
    b.tube([(-1.45, -0.3, 1.9), (-1.35, -0.3, 2.62), (1.35, -0.3, 2.62), (1.45, -0.3, 1.9)], 0.17, STEEL, sides=6, curve=False, c2=STEEL2)
    b.box((0, -0.3, 2.62), (1.5, 0.44, 0.42), CREAM, bevel=0.1, c2="#E8A060")
    b.tube([(1.62, -0.45, 1.9), (2.05, -0.55, 2.75)], [0.08, 0.06], STEEL, sides=5, curve=False)
    # back: battery door and vents
    b.box((0, -0.68, 0.85), (1.7, 0.16, 1.0), CREAM, bevel=0.06, c2="#E8A060")
    b.rect((0, -0.76, 0.85), 1.3, 0.16, PINK, rot=(0, 0, 180))
    for s in (-1, 1):
        for k in range(3):
            b.rect((s * 1.32, -0.675, 0.6 + 0.3 * k), 0.7, 0.14, CYAN, rot=(0, 0, 180), tex="glow")
    m.ball(tuple(b.M @ Vector((2.07, -0.55, 2.82))), 0.22, CYAN, detail=1, tex="glow")

    m.piece("Jaw", joint=(0, 0.3, 1.1))
    b.box((0, 0.86, 0.36), (1.15, 0.5, 0.3), CREAM, bevel=0.08, c2="#E8A060")
    b.fangs((0, 1.0, 0.48), 1.0, 4, 0.3, down=False)

    def leg(s, n):
        m.piece("Leg" + n, joint=(s * 0.95, 0, 1.0))
        w = Frame(m)
        w.cyl((s * 0.95, 0, 0.75), 0.5, 0.95, R2, sides=9, bevel=0, c2="#7A1BC0")
        w.box((s * 1.0, 0.25, 0.32), (1.15, 1.5, 0.5), WHITE, c2="#B9A8F0", bevel=0.14, taper=(0.85, 0.75))
        w.box((s * 1.0, 0.25, 0.1), (1.2, 1.55, 0.22), CYAN, bevel=0, c2="#1C7BFF")

    both(leg)


@S.model(tris=1100)
def Stoplite(m):
    Y2 = "#FF8A1C"
    m.piece("Body", joint=(0, 0, 0.6))
    w = Frame(m)
    u = Frame(m, (0, 0, 0.45))  # plate, cone and head stand high enough for the boots to swing under them
    u.box((0, 0, 0.66), (2.25, 2.0, 0.3), "#FF5A1F", bevel=0.1, c2="#D4204A")
    u.lathe((0, 0, 0), [(0.88, 0.76), (0.8, 1.0), (0.62, 1.3), (0.4, 1.7)], "#FF6A24", sides=12, c2="#E0243C")
    u.lathe((0, 0, 0), [(0.87, 0.95), (0.7, 1.24)], WHITE, sides=12, c2="#B9A8F0")
    u.rect((0, 1.0, 0.66), 1.3, 0.18, TAXI)

    m.piece("Head", joint=(0, 0, 1.95))
    h = Frame(m, (0, 0.2, 1.66), (26, 0, 0), up=u)
    h.box((0, 0, 1.4), (2.0, 0.95, 3.6), TAXI, bevel=0.2, c2=Y2)
    h.box((0, -0.42, 1.42), (2.5, 0.26, 3.8), WHITE, bevel=0.1, c2="#B9A8F0")
    lights = ((2.62, "#FF2E2E", "#FF1414", 0.78), (1.81, "#FFA60A", "#FF9400", 0.92), (1.0, "#3BE63B", "#1EE01E", 1.0))
    for z, c, ir, op in lights:
        h.disc((0, 0.475, z), 0.62, "#4A3590", n=12)
        h.eye((0, 0.42, z), 0.5, white=c, iris=ir, lid=TAXI if z > 1 else None, lid_open=op, size=0.5)
        for s in (-1, 1):  # swept-back sun shades: spiky outline from above
            h.plate((s * 0.95, 0.1, z), [(0, 0.36), (s * 0.66, 0.46), (s * 0.32, -0.05), (0, -0.32)], 0.44, "#FF5A1F", c2="#C2185A")
    h.box((0, 0.42, 0.2), (1.6, 0.2, 0.46), MAW, bevel=0, tex="glow")
    h.fangs((0, 0.53, 0.42), 1.5, 5, 0.27)
    h.fangs((0, 0.53, 0.09), 1.0, 3, 0.2, down=False)
    # back: hazard band and a pair of arrows
    h.hazard((0, -0.55, 0.6), 1.9, 0.5, 5, rot=(0, 0, 180))
    for z, c in ((1.55, CYAN), (2.35, PINK)):
        h.decal((0, -0.55, z), [(-0.6, -0.35), (0, 0.05), (0.6, -0.35), (0.6, 0.05), (0, 0.45), (-0.6, 0.05)], c, rot=(0, 0, 180))
    # amber beacon
    h.cyl((0, -0.05, 3.2), 0.42, 0.24, STEEL, sides=8, bevel=0, c2=STEEL2)
    h.lathe((0, -0.05, 3.28), [(0.33, 0), (0.33, 0.2), (0.18, 0.38)], "#FF9A2E", sides=8, tex="glow")

    def leg(s, n):
        m.piece("Leg" + n, joint=(s * 0.5, 0, 1.0))
        w.cyl((s * 0.5, 0, 0.72), 0.27, 0.9, WHITE, sides=7, bevel=0, c2="#B9A8F0")
        w.box((s * 0.56, 0.16, 0.24), (0.88, 1.08, 0.48), CYAN, c2="#1C7BFF", bevel=0.13, taper=(0.85, 0.78))

    both(leg)


@S.model(tris=1100)
def Cablecoil(m):
    C2 = "#149CF0"
    m.piece("Body", joint=(0, 0, 0.4))
    w = Frame(m)

    def spiral(i, r0, z0, k=30.0):
        a = math.radians(60 + i * k)
        rr = r0 - 0.033 * i * k / 30
        return (math.cos(a) * rr, math.sin(a) * rr, z0 + 0.045 * i * k / 30)

    Z0 = 0.46  # leaves room for the cable ties under the lowest loop
    coil = [spiral(i, 1.32, Z0, 37.5) for i in range(15)]
    w.cable(coil + [(0.2, -0.85, 1.45), (0.12, -0.95, 1.95), (0.02, -0.84, 2.33)], [0.38] * 15 + [0.4, 0.42, 0.42], CYAN, sides=6, smooth=1, cuts=(3, 10), c2=C2)

    def band(t, prof, c, **kw):
        """Ring around the coil, t = coil points from its start."""
        p = Vector(coil[int(t)]).lerp(Vector(coil[int(t) + 1]), t % 1)
        w.ring(tuple(p), prof, c, rot=(90, 0, 60 + t * 37.5), sides=6, **kw)

    # the pink cable stops behind the neck; both ends dive into the coil
    w.cable([spiral(-0.7, 1.15, Z0 + 0.1, 43)] + [spiral(i, 1.26, Z0 + 0.4, 43) for i in range(6)] + [spiral(5.6, 0.95, Z0 + 0.45, 43)], 0.18, PINK, sides=5, smooth=1, cuts=(4,), c2="#8E1BD0")
    for t in (0, 3):  # cable ties, the first one hides the tail joint; none under the chin, the plug prongs are the same yellow
        band(t, [(0.3, -0.13), (0.47, -0.13), (0.47, 0.13), (0.3, 0.13)], TAXI, c2=ORANGE)
    for t in (0.75, 1.5, 2.25):  # ribs
        band(t, [(0.3, -0.09), (0.43, -0.08), (0.43, 0.08), (0.3, 0.09)], "#2A4BE0", c2="#5A2BD0")
    # collar round the top of the neck, the head cable comes out of it
    w.ring((0.03, -0.86, 2.26), [(0.3, -0.13), (0.5, -0.13), (0.5, 0.13), (0.3, 0.13)], TAXI, rot=along((-0.12, 0.13, 0.45)), sides=6, c2=ORANGE)

    m.piece("Tail", joint=(0.7, 1.15, Z0))
    w.cable([(0.55, 1.2, Z0), (1.2, 0.95, Z0), (1.75, 0.95, 0.8), (1.9, 1.0, 1.3)], [0.3, 0.33, 0.3, 0.27], CYAN, sides=6, smooth=1, c2=C2)
    w.cyl((1.92, 1.01, 1.38), 0.36, 0.3, TAXI, rot=(0, 10, 0), sides=6, bevel=0, c2=ORANGE)
    for x, y, h, c in ((-22, 14, 0.8, "#FF9A4A"), (24, 10, 0.7, "#FFD27A"), (4, -22, 0.9, "#FF7A2E")):
        w.cone((1.95 + math.sin(math.radians(x)) * 0.35, 1.02 - math.sin(math.radians(y)) * 0.35, 1.78), 0.17, h, c, rot=(y, x, 0), sides=4, tex="glow")

    m.piece("Head", joint=(0, -0.85, 2.05))
    w.cable([(0.1, -0.95, 1.9), (0, -0.82, 2.4), (0, -0.4, 2.85), (0, 0.0, 3.05)], [0.24, 0.28, 0.36, 0.4], CYAN, smooth=1, c2=C2)
    # cobra hood: a sheet of ribbon cable with a fat cable for a rim
    q = Frame(m, (0, -0.72, 2.75), (32, 0, 0))
    rim = [(0.25, -1.0), (1.15, -0.55), (1.95, 0.25), (1.85, 0.95), (0.95, 1.35)]
    rim = rim + [(-x, z) for x, z in reversed(rim)]
    q.plate((0, 0, 0), rim, 0.14, "#CF45F0", c2="#7A35F0")
    q.cable([(x, 0.02, z) for x, z in rim], 0.17, TAXI, sides=5, smooth=1, closed=True, c2=ORANGE)
    for s in (-1, 1):
        q.decal((0, 0.07, 0), [(s * x, z) for x, z in ((0.5, -0.5), (1.55, 0.35), (1.5, 0.75), (0.5, 0.0))], PINK)
        q.decal((0, 0.07, 0), [(s * x, z) for x, z in ((0.5, 0.25), (1.35, 0.85), (0.95, 1.05), (0.5, 0.75))], CYAN)
    h = Frame(m, (0, -0.05, 3.1), (4, 0, 0))
    h.cyl((0, -0.12, 0.1), 0.56, 0.3, WHITE, rot=(-90, 0, 0), sides=7, bevel=0, c2="#B9A8F0")
    h.box((0, 0.68, 0.18), (1.75, 1.5, 0.86), PINK, bevel=0.24, taper=(0.86, 0.9), c2="#A01BD0")
    # lower jaw hangs open and juts past the snout, so the dark mouth shows between the prongs from above
    j = Frame(m, (0, 0, -0.3), (-10, 0, 0), up=h)
    j.box((0, 0.82, -0.12), (1.45, 1.64, 0.22), WHITE, bevel=0.07, c2="#B9A8F0")
    j.rect((0, 0.8, 0), 1.23, 1.48, MAW, rot=(90, 0, 0), tex="glow")
    h.box((0, 0.6, -0.27), (1.2, 1.0, 0.36), MAW, bevel=0, tex="glow")
    for s in (-1, 1):  # plug prongs are the fangs
        h.box((s * 0.46, 1.5, -0.08), (0.34, 0.75, 0.2), "#FFE08A", rot=(-14, 0, 0), bevel=0, c2="#D88A1A")
        h.disc((s * 0.46, 1.64, -0.015), 0.08, "#7A3A10", rot=(76, 0, 0), n=5)
        h.eye((s * 0.46, 0.98, 0.6), 0.44, iris="#1FA83A", slit=True, lid="#B01BC4", lid_open=0.75, angry=True)
    j.fangs((0, 1.5, 0.02), 0.5, 2, 0.32, down=False, r=0.12)


def letters(f, text, loc, u, c, rot=(0, 0, 0), **kw):
    """Blocky 3x5 pixel lettering that reads left to right for someone looking at the front."""
    font = {
        "A": "010101111101101", "C": "111100100100111", "E": "111100110100111", "G": "111100101101111", "O": "111101101101111",
        "K": "101101110101101", "R": "110101110101101", "V": "101101101101010", "N": "111101101101101", "D": "110101101101110", "0": "111101101101111", "1": "010110010010111", "!": "010010010000010",
    }
    q = Frame(f.m, loc, rot, up=f)
    n = len(text)
    for k, ch in enumerate(text):
        g = font[ch]
        x0 = ((n * 4 - 1) / 2 - k * 4) * u
        for row in range(5):  # runs of lit pixels become one rect
            col = 0
            while col < 3:
                if g[row * 3 + col] == "1":
                    end = col
                    while end < 3 and g[row * 3 + end] == "1":
                        end += 1
                    q.rect((x0 - (col + end) / 2 * u, 0, (2 - row) * u), (end - col) * u, u, c, **kw)
                    col = end
                else:
                    col += 1


@S.model(tris=2000)
def ArcadeAce(m):
    P2, IND = "#A01BD0", "#5B45C8"
    m.piece("Body", joint=(0, 0, 1.5))
    w = Frame(m)
    side = (0, 0, 90)

    def cheek(x, outline, thick, art):
        """Side panel: yellow edge trim around pink artwork."""
        s = -1 if x < 0 else 1
        w.plate((x, 0, 0), outline, thick, TAXI, rot=side, c2=ORANGE, bevel=0.06)
        cy, cz = sum(a for a, _ in outline) / len(outline), sum(b for _, b in outline) / len(outline)
        w.decal((x + s * thick / 2, 0, 0), [(-s * (cy + (a - cy) * 0.88), cz + (b - cz) * 0.88) for a, b in outline], PINK, rot=(0, 0, -s * 90), lift=0.03, tex="metal", c2=P2)
        for pts, c in art:
            w.decal((x + s * thick / 2, 0, 0), [(-s * a, b) for a, b in pts], c, rot=(0, 0, -s * 90), lift=0.06)

    low = [(-1.5, 1.15), (1.1, 1.15), (1.25, 2.45), (2.05, 2.75), (2.1, 3.2), (1.2, 3.75), (-1.5, 3.75)]
    for s in (-1, 1):
        cheek(s * 1.72, low, 0.32, [([(-1.2, 1.4), (-0.7, 1.4), (1.0, 3.0), (0.6, 3.3)], CYAN), ([(-0.4, 1.4), (0.1, 1.4), (0.9, 2.2), (1.05, 2.8)], WHITE)])
    w.box((0, -0.15, 2.4), (3.2, 2.6, 2.5), "#E02A92", bevel=0, c2=P2)
    w.box((0, 1.16, 1.9), (1.7, 0.2, 1.1), STEEL, bevel=0.06, c2=STEEL2)
    for s in (-1, 1):
        w.box((s * 0.4, 1.27, 2.05), (0.5, 0.12, 0.42), "#FF8A1C", bevel=0, tex="glow")
        w.rect((s * 0.4, 1.33, 2.05), 0.1, 0.28, INK)
    # back door with vents, a hazard strip and a plug socket
    w.box((0, -1.42, 2.3), (2.5, 0.2, 1.7), IND, bevel=0.06, c2="#8E1BD0")
    w.hazard((0, -1.52, 1.75), 2.1, 0.36, 5, rot=(0, 0, 180))
    for k in range(3):
        w.rect((0, -1.52, 2.35 + 0.26 * k), 1.7, 0.13, CYAN, rot=(0, 0, 180), tex="glow")
    # control deck, sloping towards the player
    c = Frame(m, (0, 1.5, 3.28), (-22, 0, 0))
    c.box((0, 0, 0), (3.15, 1.35, 0.5), IND, bevel=0.08, c2="#8E1BD0")
    c.rect((0, 0.02, 0.25), 2.9, 1.1, WHITE, rot=(90, 0, 0))
    for x, y, col in ((-0.15, 0.2, LIME), (-0.15, -0.28, TAXI), (-0.65, 0.28, "#FF3B3B"), (-0.65, -0.2, CYAN), (-1.15, 0.2, PINK), (-1.15, -0.28, ORANGE)):
        c.cyl((x, y, 0.32), 0.2, 0.2, col, sides=7, bevel=0, top=0.16, tex="glow")
    c.cyl((0.85, 0, 0.45), 0.1, 0.6, STEEL, sides=6, bevel=0)
    c.ball((0.85, 0, 0.82), 0.27, "#FF3B3B", detail=1, c2=P2)

    m.piece("Head", joint=(0, -0.4, 3.6))
    up = [(-1.5, 3.5), (1.05, 3.5), (1.3, 3.8), (0.1, 5.8), (0.45, 6.0), (0.1, 6.95), (-1.2, 6.95), (-1.65, 6.3)]
    for s in (-1, 1):
        cheek(s * 1.72, up, 0.4, [([(-1.3, 3.9), (-0.8, 3.7), (0.3, 5.4), (-0.1, 5.8)], CYAN), ([(-0.4, 3.75), (0.1, 3.75), (0.55, 4.5), (0.4, 5.0)], WHITE)])
    w.box((0, -0.8, 5.2), (3.2, 1.5, 3.3), "#E02A92", bevel=0, c2=P2)
    t = Frame(m, (0, 0.62, 4.72), (29, 0, 0))
    t.box((0, -0.35, 0), (3.2, 0.9, 2.5), IND, bevel=0, c2="#8E1BD0")
    t.box((0, 0.06, 0), (2.95, 0.24, 2.2), CYAN, bevel=0.1, tex="glow")
    for z in (-0.85, -0.05, 0.75):
        t.rect((0, 0.18, z), 2.7, 0.12, "#6BEBFF", tex="glow", lift=0.015)
    # pixel face
    for s in (-1, 1):
        t.rect((s * 0.66, 0.18, 0.34), 1.0, 0.94, INK, lift=0.03, tex="glow")
        t.rect((s * 0.66, 0.18, 0.34), 0.78, 0.72, WHITE, lift=0.045, tex="glow")
        t.rect((s * 0.54, 0.18, 0.3), 0.42, 0.46, INK, lift=0.06, tex="glow")
        t.rect((s * 0.54 + 0.1, 0.18, 0.42), 0.17, 0.17, WHITE, lift=0.075, tex="glow")
        for k in range(3):  # angry staircase brows
            t.rect((s * (0.24 + 0.36 * k), 0.18, 0.72 + 0.12 * k), 0.38, 0.26, "#E0189A", lift=0.09, tex="glow")
    t.rect((0, 0.18, -0.62), 2.1, 0.72, INK, lift=0.03, tex="glow")
    for x in (-0.78, -0.26, 0.26, 0.78):
        t.rect((x, 0.18, -0.4), 0.34, 0.28, WHITE, lift=0.05, tex="glow")
    for x in (-0.52, 0, 0.52):
        t.rect((x, 0.18, -0.86), 0.34, 0.24, WHITE, lift=0.05, tex="glow")
    # marquee
    q = Frame(m, (0, 0.04, 6.42), (34, 0, 0))
    q.box((0, -0.25, 0), (3.2, 0.9, 1.05), IND, bevel=0, c2="#8E1BD0")
    q.box((0, 0.2, 0), (3.0, 0.2, 0.92), "#FFE96B", bevel=0.07, tex="glow")
    letters(q, "ACE", (0, 0.3, 0), 0.145, "#E0189A", lift=0.03, tex="glow")
    for s in (-1, 1):
        q.disc((s * 1.18, 0.3, 0), 0.22, CYAN, n=5, tex="glow", lift=0.03)
    for s_, k in ((a, b) for a in (-1, 1) for b in range(3)):
        w.rect((s_ * 1.2, -0.55 - 0.32 * k, 6.85), 0.5, 0.14, IND, rot=(90, 0, 0), lift=0.03)
    w.box((0, -1.56, 5.1), (2.3, 0.2, 1.9), TAXI, bevel=0.06, c2=ORANGE)
    bolt = [(-0.1, 0.75), (0.45, 0.75), (0.15, 0.15), (0.5, 0.15), (-0.3, -0.8), (-0.08, -0.1), (-0.45, -0.1)]
    w.decal((0, -1.66, 5.1), bolt, "#E0189A", rot=(0, 0, 180), lift=0.03)
    for x in (-0.95, 0.95):
        for z in (4.35, 5.85):
            w.disc((x, -1.66, z), 0.1, WHITE, rot=(0, 0, 180), n=5, lift=0.03)
    # joystick horn
    j = Frame(m, (0, -0.95, 6.78), (24, 0, 0))
    j.lathe((0, 0, 0), [(0.78, -0.2), (0.78, 0.18), (0.36, 0.4)], STEEL, sides=10, c2=STEEL2)
    j.cyl((0, 0, 0.75), 0.2, 0.9, WHITE, sides=7, bevel=0, c2=STEEL2)
    j.ball((0, 0, 1.45), 0.55, "#FF3B3B", detail=2, c2=P2)

    def limbs(s, n):
        m.piece("Arm" + n, joint=(s * 1.85, 0.1, 3.1))
        w.ball((s * 2.0, 0.1, 3.1), 0.55, IND, detail=1, c2="#8E1BD0")
        w.cable([(s * 1.95, 0.1, 3.1), (s * 2.75, 0.15, 2.65), (s * 2.95, 0.85, 2.45), (s * 2.95, 1.4, 2.75)], [0.32, 0.3, 0.3, 0.34], STEEL, sides=7, c2=STEEL2)
        f = Frame(m, (s * 2.95, 1.75, 3.05), (38, 0, 0))
        f.box((0, 0.1, 0), (1.35, 1.2, 1.25), TAXI, bevel=0.24, c2=ORANGE)
        f.box((-s * 0.6, 0.25, 0.42), (0.5, 0.75, 0.42), TAXI, rot=(0, 0, s * 25), bevel=0.1, c2=ORANGE)
        f.cyl((0, 0.78, -0.05), 0.55, 0.28, WHITE, rot=(-90, 0, 0), sides=10, bevel=0, c2=STEEL2)
        f.lathe((0, 0.88, -0.05), [(0.42, 0), (0.42, 0.18), (0.24, 0.32)], "#FF3B3B" if s < 0 else LIME, rot=(-90, 0, 0), sides=10, tex="glow")
        m.piece("Leg" + n, joint=(s * 0.85, 0, 1.35))
        w.cyl((s * 0.85, 0, 0.95), 0.42, 1.0, STEEL, sides=8, bevel=0, c2=STEEL2)
        w.box((s * 0.95, 0.3, 0.42), (1.5, 2.1, 0.8), CYAN, bevel=0.2, taper=(0.85, 0.75), c2="#1C7BFF")
        w.box((s * 0.95, 0.35, 0.13), (1.64, 2.3, 0.26), WHITE, bevel=0, c2=STEEL2)

    both(limbs)


@S.model(tris=2000)
def Forkliftor(m):
    O, O2 = "#FF7A1F", "#E0243C"
    Y2 = ORANGE
    DK = "#4A3A9A"
    m.piece("Body", joint=(0, -0.6, 2.2))
    w = Frame(m, (0, -0.6, 0))
    w.box((0, -0.5, 2.4), (3.3, 4.4, 1.6), O, bevel=0.25, c2=O2)
    w.box((0, -2.55, 2.85), (3.7, 1.5, 2.3), O, bevel=0.5, c2=O2)
    w.hazard((0, -3.3, 2.7), 2.6, 0.8, 5, rot=(0, 0, 180))
    for s in (-1, 1):
        w.hazard((s * 1.65, -0.45, 2.75), 2.4, 0.5, 5, rot=(0, 0, s * -90))
    w.box((0, -1.6, 3.55), (2.3, 1.5, 0.6), "#FF3DA5", bevel=0.18, tex="cloth", c2="#8E1BD0")
    # glowing engine under the cage
    w.box((0, 0.35, 3.35), (1.9, 1.3, 0.5), STEEL, bevel=0, c2=STEEL2)
    w.box((0, 0.35, 3.62), (1.3, 0.8, 0.2), CYAN, bevel=0, tex="glow")
    # roll cage with hazard-coloured slats
    for s in (-1, 1):
        w.tube([(s * 1.45, 1.05, 3.0), (s * 1.3, 0.55, 6.0)], 0.17, TAXI, sides=5, curve=False, c2=Y2)
        w.tube([(s * 1.5, -2.4, 3.6), (s * 1.3, -2.1, 6.0)], 0.17, TAXI, sides=5, curve=False, c2=Y2)
        w.box((s * 1.4, -0.75, 6.05), (0.36, 3.4, 0.34), TAXI, bevel=0, c2=Y2)
    for i in range(5):
        w.box((0, -2.2 + i * 0.72, 6.05), (2.6, 0.38, 0.22), DK if i % 2 else TAXI, bevel=0, c2=Y2 if not i % 2 else "#2C2350")
    w.cyl((0, -0.75, 6.3), 0.5, 0.3, STEEL, sides=8, bevel=0, c2=STEEL2)
    w.lathe((0, -0.75, 6.4), [(0.4, 0), (0.4, 0.4), (0.2, 0.62)], "#FF4A2E", sides=8, tex="glow")
    w.tube([(1.2, -2.7, 3.8), (1.25, -2.85, 5.2), (1.35, -3.2, 5.6)], [0.22, 0.22, 0.32], STEEL, sides=7, curve=False, c2=STEEL2)
    # mast rails flank the head like horns
    for s in (-1, 1):
        w.box((s * 1.78, 1.45, 3.3), (0.48, 0.62, 3.4), STEEL, rot=(6, 0, 0), bevel=0, c2=STEEL2)
        # horns curl out of a steel collar that caps the rail
        w.cyl((s * 1.78, 1.28, 4.9), 0.54, 0.44, STEEL, rot=(6, 0, 0), sides=9, bevel=0, c2=STEEL2)
        w.cable([(s * 1.78, 1.28, 4.9), (s * 2.08, 1.26, 5.38), (s * 2.68, 1.2, 5.7), (s * 3.2, 1.05, 6.15), (s * 3.3, 0.9, 6.9)], [0.42, 0.42, 0.36, 0.26, 0.04], TAXI, sides=7, smooth=1, c2=Y2)
        w.ring((s * 2.38, 1.23, 5.54), [(0.36, -0.12), (0.47, -0.12), (0.47, 0.12), (0.36, 0.12)], DK, rot=along((s * 0.6, -0.06, 0.32)), sides=7, c2="#2C2350")

    m.piece("Head", joint=(0, 0.6, 3.0))
    h = Frame(m, (0, 0.75, 3.05), (22, 0, 0))
    h.box((0, 0.35, 0.25), (2.95, 1.9, 2.2), O, bevel=0.35, c2=O2)
    h.box((0, 0.65, 1.42), (2.5, 1.3, 0.24), TAXI, bevel=0, c2=Y2)
    h.hazard((0, 0.65, 1.54), 2.3, 1.1, 5, rot=(90, 0, 0), base=None)
    # face: a row of four work-lamp eyes under the hazard brow
    for s in (-1, 1):
        h.eye((s * 0.45, 1.2, 0.72), 0.45, iris="#5A2BD0", white="#FFF9C8", size=0.36)
        h.eye((s * 1.17, 1.18, 0.84), 0.34, iris="#5A2BD0", white="#FFF9C8", size=0.36)
    h.box((0, 1.2, -0.3), (2.3, 0.35, 0.8), MAW, bevel=0, tex="glow")
    h.fangs((0, 1.42, 0.08), 2.2, 5, 0.45, c=STEEL)

    m.piece("Jaw", joint=(0, 0.9, 2.2))
    j = Frame(m, (0, 0.75, 2.05), (8, 0, 0))
    j.box((0, 0.95, 0.1), (3.0, 1.5, 0.55), STEEL, bevel=0.14, c2=STEEL2)
    j.fangs((0, 1.55, 0.36), 2.0, 4, 0.42, down=False)
    tusk = [(0, 1.15), (0.4, 1.0), (0.42, 0.14), (2.35, 0.14), (3.75, 0.95), (2.8, -0.38), (0, -0.38)]
    for s in (-1, 1):
        j.plate((s * 1.18, 1.35, 0.05), tusk, 0.56, STEEL, rot=(0, 0, 90), bevel=0.05, c2=STEEL2)
        j.box((s * 1.18, 2.55, 0.05), (0.62, 0.4, 0.62), TAXI, bevel=0, c2=Y2)

    def wheel(name, s, y):
        c = (s * 1.75, y, 1.05)
        m.piece("Body").box((s * 1.72, y, 2.12), (1.15, 2.1, 0.5), O, bevel=0.16, taper=(0.9, 0.7), tex="metal", c2=O2)  # mudguard
        m.piece(name, joint=c)  # on the axle, so the wheel can spin
        ax = (0, 90, 0)
        q = Frame(m)
        q.lathe(c, [(0.7, -0.48), (1.05, -0.32), (1.05, 0.32), (0.7, 0.48)], RUBBER, rot=ax, sides=12, c2="#3E3470")
        q.cyl(c, 0.72, 1.02, TAXI, rot=ax, sides=8, bevel=0, c2=Y2)
        q.cyl(c, 0.3, 1.16, O2, rot=ax, sides=6, bevel=0)

    for n, y in (("Leg", 0.35), ("LegB", -2.6)):
        for s in (-1, 1):
            wheel(n + ("L" if s < 0 else "R"), s, y)


def can(f, loc, r, h, c, band, n=5):
    """Front half of a drink can, flat back sunk into the shelf wall."""
    for prof, col in (([(r, 0), (r, h * 0.84)], c), ([(r, h * 0.84), (r * 0.7, h)], "#E6ECFF"), ([(r * 1.05, h * 0.26), (r * 1.05, h * 0.62)], band)):
        bm = bmesh.new()
        rows = [[bm.verts.new((x * math.cos(math.pi * i / n), x * math.sin(math.pi * i / n), z)) for i in range(n + 1)] for x, z in prof]
        for a, b in zip(rows, rows[1:]):
            for i in range(n):
                bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
        bm.faces.new(rows[0])
        bm.faces.new(rows[-1])
        bm.faces.new([a[0] for a in rows] + [a[-1] for a in reversed(rows)])
        l, ro = f._at(loc, (0, 0, 0))
        f.m._add(bm, l, ro, col, tex="glow", smooth=False)


@S.model(tris=5500, res=1024)
def Vendzilla(m):
    C, C2, P, P2 = "#22CBF5", "#2A6BFF", "#FF3399", "#A01BD0"
    m.piece("Body", joint=(0, 0, 4.2))
    w = Frame(m)
    b = Frame(m, (0, 1.0, 3.7), (16, 0, 0))
    # cabinet: a back block, then a frame around the lit window. Keypad column on the viewer's right.
    b.box((0, -1.3, 4.1), (8.6, 3.7, 8.4), C, bevel=0.4, c2=C2)
    b.box((-3.25, 0.7, 4.1), (2.1, 1.7, 8.3), C, bevel=0.22, c2=C2)
    b.box((3.8, 0.7, 4.1), (1.0, 1.7, 8.3), C, bevel=0.22, c2=C2)
    b.box((0.55, 0.7, 7.75), (6.6, 1.6, 1.0), C, bevel=0.15, c2=C2)
    b.box((0.55, 0.75, 0.85), (6.6, 1.8, 1.8), C, bevel=0.2, c2=C2)
    b.rect((0.55, 0.55, 4.5), 5.6, 5.8, "#FFF6BE", tex="glow")
    # neon tube around the window
    for loc, sz in (((0.55, 1.5, 7.3), (5.9, 0.26, 0.26)), ((0.55, 1.6, 1.75), (5.9, 0.26, 0.26)), ((-2.25, 1.52, 4.5), (0.26, 0.26, 5.8)), ((3.35, 1.52, 4.5), (0.26, 0.26, 5.8))):
        b.box(loc, sz, P, bevel=0.07, tex="glow")
    cans = [("#FF3B4E", WHITE), (LIME, "#FFF07A"), (ORANGE, WHITE), ("#8E4BFF", "#FFB0E0"), ("#1C8CFF", WHITE), (PINK, "#FFF07A"), (TAXI, "#FF5A1F"), ("#14C99A", WHITE)]
    for row in range(4):
        z = 1.9 + row * 1.36
        b.box((0.55, 0.9, z), (5.5, 0.9, 0.14), "#FFEFB0", bevel=0, tex="glow")
        for k in range(5):
            x = 2.75 - k * 1.1
            col, band = cans[(row * 3 + k * 2 + row // 2) % 8]
            can(b, (x, 0.5, z + 0.05), 0.47, 1.06, col, band)
            b.rect((x, 1.35, z), 0.42, 0.13, (LIME, "#FF5A8A", TAXI)[(k + row) % 3], tex="glow")
    # dispenser hatch with one can stuck in it
    b.box((0.55, 1.6, 0.85), (3.9, 0.24, 1.0), STEEL, bevel=0.08, c2=STEEL2)
    b.rect((0.55, 1.72, 0.85), 3.4, 0.66, MAW, tex="glow", lift=0.03)
    b.cyl((1.2, 1.75, 0.78), 0.33, 1.1, "#FF3B4E", rot=(0, 78, 0), sides=8, bevel=0)
    b.cyl((1.2, 1.75, 0.78), 0.35, 0.36, WHITE, rot=(0, 78, 0), sides=8, bevel=0)
    b.hazard((0.55, 1.65, 0.12), 6.0, 0.42, 9, lift=0.03)
    # keypad column
    b.box((-3.25, 1.56, 6.55), (1.5, 0.2, 0.9), "#2C2350", bevel=0.06, tex="plain")
    letters(b, "10", (-3.25, 1.66, 6.55), 0.13, LIME, lift=0.03, tex="glow")
    for i in range(12):
        b.box((-2.77 - (i % 3) * 0.48, 1.58, 5.62 - (i // 3) * 0.48), (0.36, 0.2, 0.36), (WHITE, WHITE, TAXI, PINK)[(i * 5 + i // 3) % 4], bevel=0, tex="glow")
    b.box((-3.25, 1.58, 3.2), (1.4, 0.24, 0.62), STEEL, bevel=0.06, c2=STEEL2)
    b.rect((-3.25, 1.7, 3.2), 1.0, 0.16, LIME, tex="glow", lift=0.03)
    b.disc((-3.25, 1.55, 2.2), 0.42, TAXI, n=8, lift=0.03)
    b.rect((-3.25, 1.55, 2.2), 0.12, 0.5, INK, lift=0.06)
    # side art, panel lines, rivets
    for s in (-1, 1):
        rs = (0, 0, s * -90)
        zig = [(-1.5, 0.6), (-0.4, 0.6), (0.5, 3.4), (-0.3, 3.4), (1.2, 7.6), (0.1, 7.6), (-1.0, 4.2), (-0.2, 4.2)]
        b.decal((s * 4.3, -1.3, 0), zig, P, rot=rs, lift=0.05)
        for z in (0.35, 7.95):
            for y in (-2.7, 0.1):
                b.disc((s * 4.3, y, z), 0.16, WHITE, rot=rs, n=5, lift=0.05)
        for k in range(4):
            b.rect((s * 1.6, -3.15, 2.0 + k * 0.9), 2.2, 0.4, "#2C2350", rot=(0, 0, 180), lift=0.05)
    # shoulders and dorsal plates
    for s in (-1, 1):
        b.box((s * 4.6, -0.8, 7.0), (2.0, 2.9, 2.2), TAXI, bevel=0.35, rot=(0, s * 10, 0), c2=ORANGE)
        q = Frame(m, (s * 4.6, -0.8, 7.0), (0, s * 10, 0), up=b)
        q.hazard((0, 0, 1.1), 1.4, 2.3, 3, rot=(90, 0, 0), base=None, lift=0.03)
    fin = [(0, -1.3), (0.9, -0.9), (1.9, 0.4), (3.3, 2.6), (1.3, 2.0), (0.7, 2.7), (-0.6, 1.2)]
    for x, z, k in ((0, 6.6, 1.15), (0, 3.6, 0.9), (0, 1.2, 0.6)):
        b.plate((x, -2.9, z), [(-a * k, c * k) for a, c in fin], 0.5, "#FF5AC0", rot=(0, 0, 90), bevel=0.08, tex="crystal", c2=P2)

    # ---- head: a coin mech with eyes
    m.piece("Head", joint=(0, -2.0, 12.3))
    h = Frame(m, (0, -1.5, 12.35), (20, 0, 0))
    h.box((0, -0.1, 2.35), (7.2, 4.6, 2.7), P, bevel=0.5, taper=(0.9, 0.85), c2=P2)
    h.box((0, -0.4, 0.4), (5.6, 3.6, 2.1), P2, bevel=0, c2="#5B2BD0")
    h.box((0, 1.75, 1.3), (6.2, 1.2, 0.75), STEEL, bevel=0.18, c2=STEEL2)
    h.box((0, 1.4, 0.55), (5.2, 1.2, 1.0), MAW, bevel=0, tex="glow")
    h.fangs((0, 2.05, 1.05), 5.6, 7, 0.95, c="#DCE6FF")
    for s in (-1, 1):
        h.eye((s * 1.6, 1.75, 2.75), 1.18, iris="#FFB400", lid="#8E1BD0", angry=True, lid_open=0.7, look=(0, 1, 0.8), size=0.58)
        h.cyl((s * 3.55, -0.1, 2.5), 0.85, 0.7, TAXI, rot=(0, 90, 0), sides=10, bevel=0.12, c2=ORANGE)
        # neon-tube horns
        h.cable([(s * 3.7, -0.1, 2.6), (s * 4.7, -0.2, 3.1), (s * 5.1, -0.1, 4.2), (s * 4.5, 0.3, 5.3)], [0.42, 0.42, 0.34, 0.06], LIME, sides=7, tex="glow")
    # a coin caught in the teeth
    h.cyl((1.55, 2.4, 0.62), 0.78, 0.2, "#FFD23A", rot=(62, 0, 14), sides=12, bevel=0, c2="#E8801A")
    # light-box sign as a crown
    q = Frame(m, (0, -0.55, 4.35), (12, 0, 0), up=h)
    q.box((0, 0, 0), (6.0, 1.2, 2.0), TAXI, bevel=0.2, c2=ORANGE)
    q.box((0, 0.56, 0), (5.3, 0.2, 1.45), "#FFF3A0", bevel=0.06, tex="glow")
    letters(q, "VEND", (0, 0.66, 0), 0.23, P, lift=0.03, tex="glow")
    for i in range(6):
        q.ball((-2.5 + i, 0.05, 1.08), 0.24, (CYAN, "#FF6FC0")[i % 2], detail=1, tex="glow")

    m.piece("Jaw", joint=(0, -0.1, 12.6))  # hinge at the front edge, so the open jaw clears the cabinet
    j = Frame(m, (0, -1.4, 12.15), (12, 0, 0))
    j.box((0, 1.0, -0.1), (6.0, 4.0, 0.95), STEEL, bevel=0.28, c2=STEEL2)
    j.hazard((0, 3.0, -0.1), 4.6, 0.5, 7, lift=0.03)
    j.fangs((0, 2.6, 0.3), 5.2, 6, 0.95, down=False, c="#DCE6FF")

    def limbs(s, n):
        m.piece("Arm" + n, joint=(s * 4.9, -0.6, 10.2))
        a, e = Vector((s * 5.2, -0.5, 9.9)), Vector((s * 6.5, 2.0, 5.9))
        w.cable([tuple(a), tuple((a + e) / 2), tuple(e)], 0.42, "#6B52D8", sides=6, smooth=1, c2="#3E3470")
        d = (e - a).normalized()
        x = d.orthogonal().normalized()
        y = d.cross(x)
        turns, per = 4.5, 7
        N = int(turns * per)
        pts = [tuple(a + (e - a) * (i / N) + (x * math.cos(i * 2 * math.pi / per) + y * math.sin(i * 2 * math.pi / per)) * 0.85) for i in range(N + 1)]
        w.cable(pts, 0.26, STEEL, sides=5, smooth=1, cuts=range(6, N, 6), c2=STEEL2)
        f = Frame(m, (s * 6.6, 2.9, 4.9), (30, 0, s * -6))
        f.cyl((0, -1.2, 0.5), 1.25, 0.9, P, rot=(-70, 0, 0), sides=10, bevel=0.15, c2=P2)
        f.box((0, 0.4, 0), (3.2, 2.7, 2.9), TAXI, bevel=0.45, c2=ORANGE)
        for k in range(4):
            f.box((-1.17 + 0.78 * k, 1.85, 0.05), (0.72, 1.1, 2.3 - 0.12 * abs(k - 1.5)), TAXI, bevel=0.2, c2=ORANGE)
            f.box((-1.17 + 0.78 * k, 1.6, 1.32), (0.5, 0.6, 0.34), STEEL, bevel=0, c2=STEEL2)
        f.box((-s * 1.65, 1.0, 0.5), (0.95, 2.0, 0.95), TAXI, rot=(0, 0, s * 22), bevel=0.22, c2=ORANGE)
        m.piece("Leg" + n, joint=(s * 2.2, 0.2, 4.2))
        w.cyl((s * 2.3, 0.2, 2.9), 0.95, 3.4, STEEL, sides=10, bevel=0, c2=STEEL2)
        w.ring((s * 2.3, 0.2, 2.3), [(0.9, -0.2), (1.25, -0.2), (1.25, 0.2), (0.9, 0.2)], TAXI, sides=10, c2=ORANGE)
        w.box((s * 2.35, 0.9, 3.1), (2.5, 1.5, 1.7), P, rot=(8, 0, 0), bevel=0.28, c2=P2)
        w.box((s * 2.5, 0.7, 0.95), (3.3, 4.4, 1.5), P, bevel=0.35, taper=(0.8, 0.7), c2=P2)
        w.box((s * 2.5, 0.8, 0.25), (3.6, 4.9, 0.5), CYAN, bevel=0.1, c2=C2)
        for k in (-1, 0, 1):
            w.box((s * 2.5 + k * 1.1, 3.0, 0.5), (0.9, 1.1, 0.95), STEEL, bevel=0.2, taper=(0.8, 0.6), c2=STEEL2)

    both(limbs)

    # ---- power-cord tail with its plug
    m.piece("Tail", joint=(0, -2.6, 4.6))
    w.cable([(0, -2.0, 4.8), (0.6, -4.4, 3.4), (2.8, -6.2, 1.3), (6.2, -6.0, 0.75), (8.95, -3.6, 1.05)], [0.85, 0.75, 0.65, 0.58, 0.55], "#FF8A1C", sides=8, smooth=2, c2="#E0243C")
    t = Frame(m, (9.0, -3.5, 1.05), (10, 0, -18))
    t.box((0, 0.3, 0), (2.0, 1.7, 1.5), WHITE, bevel=0.3, c2="#B9A8F0")
    for s in (-1, 1):
        t.box((s * 0.5, 1.6, 0), (0.24, 1.3, 0.6), "#FFD23A", bevel=0, c2="#E8801A")


S.run()
