"""Scorch Sands: bone, lapis, turquoise, gold and crimson. The floor is orange-tan, so no plain sand bodies."""

import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from kit import INK, shade
from mathutils import Euler, Matrix, Vector

S = kit.Set("sands")

BONE, BONE_D = "#FFF3DA", "#D79A78"
GOLD, GOLD_D = "#FFC62E", "#D9661F"
LAPIS, LAPIS_D = "#3E72F5", "#3B2BB0"
TURQ, TURQ_D = "#22D6C6", "#1478B8"
CRIM, CRIM_D = "#E8344A", "#8C1452"
PLUM = "#3A1550"


# ---------------------------------------------------------------------- helpers
@contextlib.contextmanager
def moved(m, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Everything built inside the block is moved as one: build a head at the origin, then place it."""
    seen = {id(q) for p in m.pieces.values() for q in p["parts"]}
    old = set(m.pieces)
    yield
    r3 = Euler([math.radians(a) for a in rot]).to_matrix()
    k = scale if hasattr(scale, "__len__") else (scale,) * 3
    M = Matrix.Translation(Vector(loc)) @ r3.to_4x4() @ Matrix.Diagonal((*k, 1))
    for name, p in m.pieces.items():
        if name not in old:
            p["joint"] = M @ p["joint"]
        for q in p["parts"]:
            if id(q) not in seen:
                q["ob"].data.transform(M)
                if q["eye"]:
                    q["eye"]["c"] = M @ q["eye"]["c"]
                    q["eye"]["d"] = (r3 @ q["eye"]["d"]).normalized()


def on(c, r, d, k=1.0):
    """Point on the ellipsoid (centre c, radii r) in direction d, k = 1 on the skin."""
    r = (r, r, r) if not hasattr(r, "__len__") else r
    q = math.sqrt(sum((d[i] / r[i]) ** 2 for i in range(3)))
    return tuple(c[i] + d[i] / q * k for i in range(3))


def ribbon(m, pts, width, thick, color, wide=(1, 0, 0), **kw):
    """Flat strip of cloth through points. wide = direction of its width."""
    pts = [Vector(p) for p in pts]
    widths = width if hasattr(width, "__len__") else [width] * len(pts)
    w0 = Vector(wide)
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        w = (w0 - d * w0.dot(d)).normalized()
        n = d.cross(w).normalized()
        a, b = w * widths[i] / 2, n * thick / 2
        rows.append([bm.verts.new(p + v) for v in (-a - b, a - b, a + b, -a + b)])
    for r, s in zip(rows, rows[1:]):
        for j in range(4):
            bm.faces.new((r[j], r[(j + 1) % 4], s[(j + 1) % 4], s[j]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def cuff(m, loc, d, r, h, color, thick=0.1, sides=8, ry=None, taper=0.94, hollow=False, **kw):
    """Hard band around a limb or body: d = axis direction, r = inner radius (ry = radius along Y before turning).
    hollow = a real ring. The plain band is a solid drum, and the kit deletes the skin buried in it: use hollow on
    limbs that swing, where the camera can look past the edge of the band."""
    e = Vector(d).to_track_quat("Z", "Y").to_euler() if Vector(d).normalized().z < 0.9999 else Euler()
    with moved(m, loc, tuple(math.degrees(a) for a in e), (1, (ry or r) / r, 1)):
        t = r * taper
        prof = [(r - 0.05, -h / 2), (r + thick, -h * 0.38), (t + thick, h * 0.38), (t - 0.05, h / 2)]
        if hollow:
            bm = bmesh.new()
            rows = [[bm.verts.new((q * math.cos(2 * math.pi * i / sides), q * math.sin(2 * math.pi * i / sides), z)) for i in range(sides)] for q, z in prof]
            for a, b in zip(rows, rows[1:] + rows[:1]):
                for i in range(sides):
                    bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
            m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
        else:
            m.lathe((0, 0, 0), prof, color, sides=sides, **kw)
    return m


def coarse_eye(m, loc, r, look, **kw):
    """m.eye with half the triangles, for small extra eyes."""
    m.eye(loc, r, look=look, **kw)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=9, v_segments=6, radius=r)
    bm.transform(Matrix.Translation(Vector(loc)) @ Vector(look).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4())
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(m.pieces[m.current]["parts"][-1]["ob"].data)
    bm.free()


def wind(m, c, r, d, lo, hi, thick, color, sides=12, **kw):
    """Bandage wound around the ellipsoid (centre c, radii r): d = its axis, lo..hi = latitudes in degrees it covers
    (hi = 90 closes it into a cap). Sits thick proud of the skin with a hard step at both edges."""
    c, r, q = Vector(c), Vector(r), Vector(d).to_track_quat("Z", "Y")
    lift = 1 + thick / (sum(r) / 3)
    rows = [(lo, 0.9), (lo, lift), (hi, lift), (hi, 0.9)] if hi < 90 else [(lo, 0.9), (lo, lift), ((lo + 90) / 2, lift), (90, lift)]
    bm = bmesh.new()
    rings = []
    for lat, k in rows:
        a = math.radians(lat)
        n = 1 if lat == 90 else sides
        ring = [q @ Vector((math.cos(a) * math.cos(2 * math.pi * i / n), math.cos(a) * math.sin(2 * math.pi * i / n), math.sin(a))) * k for i in range(n)]
        rings.append([bm.verts.new((c.x + v.x * r.x, c.y + v.y * r.y, c.z + v.z * r.z)) for v in ring])
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], a[j], b[j], b[i]) if len(b) > 1 else (a[i], a[j], b[0]))
    for ring in (rings[0], rings[-1]):
        if len(ring) > 1:
            bm.faces.new(ring)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def side(s):
    return "L" if s < 0 else "R"


# ---------------------------------------------------------------------- regulars
@S.model(tris=1100)
def Bonelet(m):
    b, d = BONE, BONE_D
    m.piece("Body", joint=(0, -0.5, 1.0))
    c, r = (0, 0.55, 2.1), (1.25, 1.12, 1.02)
    m.ball(c, r, b, tex="bone", c2=d, soft="b")
    m.box((0, 1.3, 1.62), (1.3, 0.8, 0.62), b, tex="bone", c2=d, soft="b", bevel=0.2)
    for s in (-1, 1):
        m.ball((s * 0.86, 1.1, 1.72), (0.36, 0.36, 0.3), b, tex="bone", c2=d, soft="b")
    # spotted bandana over the crown, knotted at the back
    with moved(m, c, (24, 0, 0), (1.1, 1.0, 0.92)):
        R = 1.2
        m.lathe((0, 0, 0), [(R * 0.8, R * 0.42), (R * 0.88, R * 0.52), (R * 0.66, R * 0.78), (R * 0.34, R * 0.95), (0, R)], TURQ, sides=12, tex="spots", c2=BONE, ts=1.5)
    k = Vector((0.2, -0.4, 2.86))
    m.ball(tuple(k), (0.3, 0.25, 0.25), TURQ, detail=1, tex="cloth", c2=TURQ_D)
    for sx, ln in ((-1, 0.85), (1, 1.0)):  # both tails start inside the knot at full width, then fall back and down
        pts = [k + Vector((sx * x * ln, y * ln, z * ln)) for x, y, z in ((0.0, 0.0, 0.02), (0.4, -0.36, -0.06), (0.78, -0.66, -0.4), (1.05, -0.9, -0.95))]
        ribbon(m, pts, [0.4, 0.46, 0.54, 0.6], 0.15, TURQ, wide=(0.75, sx * 0.62, 0), tex="cloth", c2=TURQ_D)
    # ribs and spine trail behind the big skull
    m.tube([(0, -0.2, 1.7), (0, -0.9, 1.55), (0, -1.6, 1.2)], [0.26, 0.24, 0.2], b, tex="bone", c2=d, soft="r")
    for i, (y, z, q) in enumerate(((-0.62, 1.32, 0.56), (-1.0, 1.24, 0.5), (-1.36, 1.1, 0.4))):
        m.torus((0, y, z), q, 0.12, b, rot=(78, 0, 0), tex="bone", c2=d, soft="r")
    for s, q in ((-1, 0.42), (1, 0.36)):
        p = on(c, r, (s * 0.57, 0.84, 0.36), 0.95)
        m.ball(on(c, r, (s * 0.57, 0.84, 0.36), 0.9), (q * 1.26, 0.3, q * 1.28), PLUM, rot=(28, 0, s * -26), detail=2, tex="glow")
        m.eye(p, q, look=(s * 0.12, 1, 0.75), iris="#12B8B0", size=0.58)
    m.cone((0, 1.68, 1.86), 0.17, 0.26, PLUM, rot=(-20, 0, 0), sides=4, tex="glow")
    m.box((0, 1.2, 1.2), (1.05, 0.7, 0.3), PLUM, bevel=0.05, tex="glow")
    m.teeth((0, 1.64, 1.3), 1.15, 5, 0.32, bow=0.14)
    m.piece("Jaw", joint=(0, 0.6, 1.4))
    m.box((0, 1.15, 0.86), (1.15, 1.15, 0.36), b, rot=(-8, 0, 0), tex="bone", c2=d, soft="j", bevel=0.12)
    for s in (-1, 1):  # hinge prongs reach up into the skull, so the jaw stays attached when it opens
        m.box((s * 0.44, 0.66, 1.22), (0.3, 0.44, 0.76), b, tex="bone", c2=d, soft="j", bevel=0.08)
    m.teeth((0, 1.56, 1.06), 0.8, 4, 0.28, down=False, bow=0.1)
    m.piece("Tail", joint=(0, -1.5, 1.25))
    m.tube([(0, -1.4, 1.25), (0, -2.0, 1.35), (0.1, -2.35, 1.9), (0.25, -2.2, 2.5)], [0.2, 0.17, 0.15, 0.13], b, tex="bone", c2=d, soft="t")
    for x in (0.08, 0.44):
        m.ball((x, -2.18, 2.66), 0.24, b, tex="bone", c2=d, soft="t")
    for s in (-1, 1):
        m.piece("Leg" + side(s), joint=(s * 0.45, -0.75, 1.15))
        m.tube([(s * 0.35, -0.75, 1.2), (s * 0.95, -0.3, 0.8), (s * 0.9, -0.45, 0.25)], [0.2, 0.22, 0.17], b, tex="bone", c2=d, soft="l")
        m.ball((s * 0.95, 0.0, 0.22), (0.42, 0.66, 0.22), b, tex="bone", c2=d, soft="l")
        for k in (-1, 0, 1):
            m.cone((s * 0.95 + k * 0.24, 0.66, 0.15), 0.14, 0.4, TURQ, rot=(-90, 0, 0), sides=4, tex="crystal", c2=TURQ_D)


@S.model(tris=1100)
def DuneDog(m):
    with moved(m, (0, -0.2, 0), scale=0.92):
        _dune_dog(m)


def _dune_dog(m):
    b, d, lt = "#5C90FF", "#4B38DC", "#B9DEFF"
    fur = dict(tex="fur", c2=d)
    m.piece("Body", joint=(0, 0, 1.6))
    m.ball((0, 0.3, 1.8), (0.68, 0.85, 0.74), b, soft="b", **fur)
    m.ball((0, -0.5, 1.8), (0.5, 0.8, 0.5), b, soft="b", **fur)
    m.ball((0, -1.2, 1.75), (0.56, 0.55, 0.56), b, soft="b", **fur)
    m.tube([(0, 0.6, 2.1), (0, 0.85, 2.6)], [0.5, 0.5], b, soft="b", **fur)
    k = 1.24  # the head grows around the neck
    with moved(m, (0, 0.7 * (1 - k), 2.5 * (1 - k)), scale=k):
        c, r = (0, 1.05, 2.9), (0.86, 0.8, 0.72)
        m.ball(c, r, b, soft="b", **fur)
        m.box((0, 1.98, 2.66), (0.66, 1.15, 0.46), lt, bevel=0.16, taper=(0.75, 0.95), tex="fur", c2=b, soft="b", rot=(-6, 0, 0))
        # the lower jaw is wider than the muzzle, so its teeth show from above
        m.box((0, 1.9, 2.16), (0.84, 1.2, 0.28), lt, bevel=0.1, tex="fur", c2=b, soft="b", rot=(-14, 0, 0))
        m.box((0, 1.9, 2.36), (0.78, 1.16, 0.22), PLUM, bevel=0.04, tex="glow", rot=(-11, 0, 0))
        m.ball((0, 2.56, 2.8), (0.24, 0.2, 0.18), "#2B1440", detail=1)
        for s in (-1, 1):
            m.tooth((s * 0.27, 2.44, 2.38), 0.1, 0.32)
            for y in (2.3, 2.02) if s > 0 else (2.38,):
                m.tooth((s * 0.4, y, 2.42 - (y - 2) * 0.2), 0.11, 0.36, down=False)
            # crazed: no lids, odd sizes, tiny irises that both stare at the nose
            m.eye(on(c, r, (s * 0.52, 0.62, 0.52), 0.92), 0.46 if s < 0 else 0.36, look=(-s * 0.34, 1, 0.8), iris="#FFB31A", size=0.42)
            ear = [(-0.42, -0.25), (0.42, -0.25), (0.52, 0.55), (0.12, 1.5), (-0.42, 0.55)]
            with moved(m, (s * 0.52, 0.85, 3.3), (20, s * 20, s * -16)):
                m.plate((0, 0, 0), [(s * x, z) for x, z in ear], 0.26, b, bevel=0.07, **fur)
                m.plate((0, 0.12, 0), [(s * x * 0.62 + s * 0.02, z * 0.66 + 0.16) for x, z in ear], 0.1, GOLD, tex="skin", c2=GOLD_D)
        # tongue flopping out over one side of the jaw
        ribbon(m, [(-0.05, 1.98, 2.5), (-0.42, 2.06, 2.52), (-0.72, 2.12, 2.3), (-0.8, 2.16, 1.86)], [0.44, 0.46, 0.5, 0.36], 0.13, "#FF7DB4", wide=(0, 1, 0), tex="skin", c2="#E0409A")
    m.torus((0, 0.68, 2.3), 0.56, 0.24, CRIM, rot=(-28, 0, 0), sides=10, ring=5, tex="cloth", c2=CRIM_D)
    # both scarf tails lie along the back and trail off to one side
    ribbon(m, [(-0.2, 0.3, 2.5), (-0.52, -0.3, 2.38), (-1.05, -0.8, 2.22), (-1.75, -1.15, 2.26)], [0.4, 0.5, 0.54, 0.64], 0.13, CRIM, wide=(0.7, -0.7, 0), tex="cloth", c2=CRIM_D)
    ribbon(m, [(-0.35, 0.42, 2.34), (-0.85, 0.1, 2.06), (-1.45, -0.1, 1.96)], [0.36, 0.44, 0.54], 0.13, CRIM, wide=(0.4, -0.9, 0), tex="cloth", c2=CRIM_D)
    m.tube([(0, -1.5, 1.9), (-0.1, -2.1, 2.1), (-0.3, -2.5, 2.7)], [0.22, 0.34, 0.3], b, soft="b", **fur)
    m.ball((-0.38, -2.62, 3.0), (0.3, 0.3, 0.42), GOLD, tex="fur", c2=GOLD_D, soft="b")
    for s in (-1, 1):
        for nm, y in (("Leg", 0.55), ("LegB", -1.2)):
            m.piece(nm + side(s), joint=(s * 0.42, y, 1.6))
            k = 0 if nm == "Leg" else -0.25
            m.tube([(s * 0.42, y, 1.65), (s * 0.52, y + 0.02 + k, 0.95), (s * 0.5, y, 0.3)], [0.32, 0.25, 0.24], b, soft="l", **fur)
            m.ball((s * 0.5, y + 0.14, 0.2), (0.28, 0.4, 0.2), GOLD, tex="fur", c2=GOLD_D, soft="l")


@S.model(tris=1100)
def Headstone(m):
    st, d = "#E2564C", "#8E2358"
    rock = dict(tex="stone", c2=d)
    out = [(-1.3, 0), (1.3, 0), (1.45, 2.15), (1.28, 2.85), (0.8, 3.3), (0, 3.48), (-0.75, 3.3), (-0.95, 2.95), (-1.4, 2.7), (-1.45, 2.15)]
    m.piece("Body", joint=(0, 0, 0.7))
    with moved(m, (0, 0.1, 0.55), (16, 0, 0)):
        m.plate((0, 0, 0), out, 1.15, st, bevel=0.1, **rock)
        m.plate((0, -0.05, 0.02), [(x * 1.1, z * 1.06 - 0.06) for x, z in out], 0.42, GOLD, bevel=0.08, tex="metal", c2=GOLD_D)
        for s in (-1, 1):
            # carved sockets with light burning inside: no eyeballs
            m.box((s * 0.62, 0.56, 2.32), (1.0, 0.26, 0.62), PLUM, rot=(0, s * -14, 0), bevel=0.06, tex="glow")
            m.box((s * 0.62, 0.69, 2.32), (0.74, 0.16, 0.34), "#4FF5E2", rot=(0, s * -14, 0), bevel=0.05, tex="glow")
            m.box((s * 0.62, 0.6, 2.82), (1.0, 0.36, 0.24), d, rot=(0, s * -14, 0), bevel=0.07, tex="stone", c2=PLUM)
            m.plate((s * 0.62, 0.6, 1.76), [(s * x, z) for x, z in ((-0.1, 0.16), (0.28, 0.08), (0.46, -0.26), (0.7, -0.26), (0.72, 0.08), (0.5, 0.34), (-0.05, 0.34))], 0.16, GOLD, tex="metal", c2=GOLD_D)
        m.box((0, 0.56, 1.25), (1.65, 0.16, 0.66), PLUM, bevel=0.05, tex="glow")
        for x in (-0.6, -0.2, 0.2, 0.6):
            m.box((x, 0.68, 1.45), (0.34, 0.2, 0.28), BONE, bevel=0.05, tex="bone", c2=BONE_D)
        for x in (-0.4, 0.05, 0.45):
            m.box((x, 0.68, 1.03), (0.34, 0.2, 0.24), BONE, bevel=0.05, tex="bone", c2=BONE_D)
        g = dict(tex="glow")
        m.plate((-0.8, 0.6, 0.32), [(-0.2, 0), (0.2, 0), (0, 0.4)], 0.1, "#4FF5E2", **g)
        m.cyl((0, 0.6, 0.5), 0.21, 0.1, "#4FF5E2", rot=(90, 0, 0), sides=8, bevel=0, **g)
        m.plate((0.8, 0.6, 0.32), [(-0.28, 0), (-0.12, 0), (0, 0.16), (0.12, 0), (0.28, 0), (0, 0.38)], 0.1, "#4FF5E2", **g)
    for s in (-1, 1):
        m.piece("Arm" + side(s), joint=(s * 1.35, -0.1, 2.4))
        m.box((s * 1.7, 0.0, 2.35), (0.75, 0.75, 0.75), st, bevel=0.16, **rock)
        m.box((s * 1.95, 0.4, 1.75), (0.6, 0.6, 0.9), GOLD, rot=(28, 0, 0), bevel=0.1, tex="metal", c2=GOLD_D)
        m.box((s * 2.0, 0.75, 1.2), (0.95, 0.95, 0.85), st, rot=(28, 0, 0), bevel=0.2, **rock)
        m.piece("Leg" + side(s), joint=(s * 0.7, 0, 0.75))
        m.box((s * 0.72, 0.12, 0.4), (0.95, 1.15, 0.8), d, bevel=0.16, taper=0.85, tex="stone", c2=PLUM)


@S.model(tris=1100)
def Scarab(m):
    gem, gd = "#25E0C8", "#1B6FE0"
    leg = dict(tex="metal", c2=GOLD_D, sides=5)
    m.piece("Body", joint=(0, 0, 0.9))
    m.lathe((0, -0.2, 0.95), [(0.9, -0.52), (1.42, -0.16), (1.42, 0.2)], LAPIS, sides=9, tex="shell", c2=LAPIS_D)
    with moved(m, (0, -0.4, 0.95), (6, 0, 0), (1, 1.14, 1)):
        m.lathe((0, 0, 0), [(1.62, 0), (1.6, 0.4), (1.22, 1.0), (0.6, 1.4), (0, 1.5)], gem, sides=11, tex="crystal", c2=gd, smooth=False)
        m.torus((0, 0, 0.06), 1.6, 0.2, GOLD, sides=11, ring=4, tex="metal", c2=GOLD_D)
        arc = [(0, 1.66, 0.25), (0, 1.42, 0.82), (0, 0.8, 1.36), (0, 0, 1.56), (0, -0.8, 1.36), (0, -1.42, 0.82), (0, -1.68, 0.2)]
        ribbon(m, arc, 0.24, 0.2, GOLD, tex="metal", c2=GOLD_D)
        for s in (-1, 1):
            for x, y, z, q in ((0.78, 0.55, 1.12, 0.34), (0.95, -0.4, 1.02, 0.27), (0.6, -1.02, 0.98, 0.2)):
                e = Vector((s * x, y, z - 0.2)).to_track_quat("Z", "Y").to_euler()
                m.lathe((s * x, y, z), [(q * 0.9, -q * 0.6), (q * 1.05, q * 0.3), (q * 0.55, q * 0.8)], CRIM, rot=tuple(math.degrees(a) for a in e), sides=5, tex="crystal", c2="#FF7AA8", smooth=False)
    m.piece("Head", joint=(0, 1.1, 1.2))
    c, r = (0, 1.55, 1.3), (1.0, 0.85, 0.72)
    m.ball(c, r, "#5B8BFF", tex="shell", c2=LAPIS_D, soft="h")
    horn = dict(tex="shell", c2=CRIM_D)
    for s in (-1, 1):
        # four small bug eyes in an arc
        m.eye(on(c, r, (s * 0.42, 0.62, 0.56), 0.98), 0.36, look=(s * 0.1, 1, 0.85), iris="#E8203F", size=0.6)
        coarse_eye(m, on(c, r, (s * 1.0, 0.3, 0.46), 1.0), 0.25, (s * 0.55, 1, 0.85), iris="#E8203F", size=0.6)
        m.tube([(s * 0.42, 2.2, 0.95), (s * 0.72, 2.75, 0.95), (s * 0.3, 3.05, 1.05)], [0.2, 0.17, 0.0], GOLD, curve=False, **leg)
        m.tube([(0, 0.95, 3.5), (s * 0.68, 0.7, 3.62), (s * 1.0, 0.35, 4.2), (s * 0.78, 0.05, 4.9)], [0.28, 0.27, 0.2, 0.0], CRIM, sides=5, **horn)
    # the horn sweeps up and back over the shell, a ball hides where it forks
    m.tube([(0, 1.3, 1.7), (0, 1.4, 2.6), (0, 0.95, 3.5)], [0.44, 0.33, 0.28], CRIM, sides=6, **horn)
    m.ball((0, 0.95, 3.5), 0.35, CRIM, detail=1, **horn)
    m.ball((0, 2.2, 1.12), (0.5, 0.28, 0.24), PLUM, tex="glow", detail=1)
    m.teeth((0, 2.42, 1.24), 0.66, 4, 0.24)
    for s in (-1, 1):
        # the three legs fan out from one hip, so their roots stay in the belly when they swing
        m.piece("Leg" + side(s), joint=(s * 1.0, -0.1, 0.9))
        for y, y2 in ((0.75, 1.35), (-0.3, -0.35), (-1.2, -1.95)):
            m.tube([(s * 0.95, y * 0.3, 0.9), (s * 2.0, (y + y2) / 2, 1.24), (s * 2.24, (y + 2 * y2) / 3, 0.85), (s * 2.36, y2, 0.0)], [0.2, 0.27, 0.24, 0.0], GOLD, curve=False, **leg)


@S.model(tris=1100)
def Wrapshot(m):
    sk, sd, li, ld = "#8E4DF2", "#4E1FA0", "#FFF6E2", "#E0B48E"
    skin = dict(tex="skin", c2=sd)
    wrap = dict(tex="cloth", c2=ld)
    li2 = "#F3DDB8"
    m.piece("Body", joint=(0, 0, 0.8))
    m.ball((0, 0, 1.5), (0.98, 0.84, 0.95), sk, soft="b", **skin)
    c, r = (0, 0.02, 2.92), (1.08, 0.94, 0.98)
    m.ball(c, r, sk, soft="b", **skin)
    cuff(m, (0, 0, 1.0), (0.16, 0.05, 1), 0.88, 0.5, li, ry=0.76, taper=1.08, sides=10, **wrap)
    cuff(m, (0, 0, 1.52), (-0.22, 0, 1), 0.98, 0.46, li2, ry=0.84, taper=0.98, sides=10, **wrap)
    # head: bands wound at different tilts, purple shows only in the gaps
    wind(m, c, r, (0.2, -0.3, 1), 48, 90, 0.19, li, sides=10, **wrap)
    wind(m, c, r, (-0.3, -0.42, 1), 16, 45, 0.12, li2, sides=11, **wrap)
    wind(m, c, r, (0.2, 0.22, 1), -16, 10, 0.21, li, sides=11, **wrap)
    m.eye((0.04, 0.78, 3.14), 0.62, look=(0, 1, 0.78), white="#F2FF7E", iris="#2FB52E", lid=li, lid_open=0.8, size=0.66)
    with moved(m, (0, 0.77, 2.3), (-80, 0, 0), (0.74, 0.36, 0.52)):
        m.lathe((0, 0, 0), [(0.9, -0.5), (1, 0), (0.8, 0.6), (0.42, 0.9), (0, 1)], "#260A38", sides=10, tex="glow")
    for x, q, h in ((-0.45, 0.14, 0.42), (-0.16, 0.12, 0.28), (0.16, 0.12, 0.28), (0.45, 0.14, 0.42)):
        m.tooth((x, 1.27 - 0.6 * x * x, 2.52 - h * 0.4), q, h, rot=(24, 0, 0))
    ribbon(m, [(-0.35, -0.4, 3.6), (-0.6, -1.0, 3.95), (-0.9, -1.6, 3.8), (-1.15, -2.1, 3.45), (-1.5, -2.7, 3.7)], [0.5, 0.52, 0.5, 0.46, 0.4], 0.14, li, **wrap)
    for s in (-1, 1):
        up = 0.75 if s > 0 else 0.0
        m.piece("Arm" + side(s), joint=(s * 0.8, 0.05, 2.0))
        hand = Vector((s * 1.45, 1.3, 2.15 + up))
        elbow = Vector((s * 1.38, 0.45, 1.95 + up * 0.25))
        d = (hand - elbow).normalized()
        m.tube([(s * 0.7, 0.0, 1.95), tuple(elbow), tuple(hand)], [0.33, 0.32, 0.28], sk, sides=7, curve=False, **skin)
        cuff(m, tuple(elbow + d * 0.12), tuple(d), 0.31, 0.38, li2, sides=7, hollow=True, **wrap)
        # bandaged mitt with three fat fingers
        e = tuple(math.degrees(a) for a in d.to_track_quat("Z", "Y").to_euler())
        with moved(m, tuple(hand), e):
            m.lathe((0, 0, 0), [(0.3, -0.4), (0.4, -0.3), (0.47, 0.02), (0.4, 0.28), (0.2, 0.4)], li, sides=7, **wrap)
        for k in (-1, 0, 1):
            f = (d + Vector((k * 0.42, 0, 0.05))).normalized()
            with moved(m, tuple(hand + Vector((k * 0.25, 0, 0)) + f * 0.2), tuple(math.degrees(a) for a in f.to_track_quat("Z", "Y").to_euler())):
                m.lathe((0, 0, 0), [(0.15, 0), (0.18, 0.4), (0.13, 0.55), (0, 0.61)], sk, sides=5, **skin)
        if s < 0:
            ribbon(m, [(-1.5, 1.0, 2.0), (-1.75, 1.1, 1.35), (-1.65, 0.9, 0.7), (-1.95, 0.95, 0.12)], [0.4, 0.42, 0.4, 0.34], 0.14, li, wide=(0.8, 0.6, 0), **wrap)
        m.piece("Leg" + side(s), joint=(s * 0.45, 0, 0.8))
        m.tube([(s * 0.42, 0, 0.9), (s * 0.5, 0.02, 0.3)], [0.38, 0.36], sk, soft="l", **skin)
        m.ball((s * 0.52, 0.2, 0.24), (0.44, 0.58, 0.26), li, soft="l", **wrap)


@S.model(tris=1100)
def Sandworm(m):
    a, b, d = "#FF5FA6", "#FFA6C9", "#A82BC0"
    segs = [(-0.45, 0.4, -8, 1.12), (-0.6, 1.0, -4, 1.05), (-0.6, 1.6, 6, 1.0), (-0.45, 2.15, 20, 0.98), (-0.15, 2.65, 36, 1.0), (0.25, 3.05, 48, 1.08)]

    def seg(i):
        y, z, t, r = segs[i]
        m.ball((0, y, z), (r, r, 0.42), a if i % 2 else b, rot=(-t, 0, 0), tex="skin", c2=d if i % 2 else a, soft="b")
        t = math.radians(t)
        p = (0, y - math.cos(t) * r * 1.04, z + math.sin(t) * r * 1.04)
        m.cone(p, 0.24, 0.66, BONE, rot=(math.degrees(t) + 70, 0, 0), sides=5, tex="bone", c2=BONE_D)

    m.piece("Body", joint=(0, -0.5, 0))
    for i in range(3):
        seg(i)
    sand = dict(tex="stone", c2="#E8892E", ts=1.4)
    m.lathe((0, -0.4, 0), [(1.75, 0), (1.62, 0.25), (1.2, 0.46), (0.7, 0.55)], "#FFD678", sides=12, **sand)
    for k, q, h in ((15, 0.52, 0.5), (75, 0.46, 0.42), (150, 0.58, 0.55), (215, 0.5, 0.7), (285, 0.55, 0.55), (330, 0.42, 0.7)):
        t = math.radians(k)
        m.lathe((math.cos(t) * 1.55, -0.4 + math.sin(t) * 1.55, 0), [(q, 0), (q * 0.86, h * 0.55), (0, h)], "#FFD678", rot=(0, 0, k), sides=6, **sand)
    m.piece("Head", joint=(0, -0.55, 1.8))
    for i in range(3, 6):
        seg(i)
    with moved(m, (0, 0.5, 3.28), (-48, 0, 0)):
        m.lathe((0, 0, 0), [(0.95, -0.25), (1.2, 0.0), (1.22, 0.25), (1.0, 0.42), (0.82, 0.3), (0.82, 0.05)], "#C42C93", sides=14, tex="skin", c2="#7A1E9E")
        m.cyl((0, 0, 0.1), 0.86, 0.1, PLUM, sides=12, bevel=0, tex="glow")
        m.ball((0, 0, 0.12), (0.42, 0.42, 0.12), "#FF3F6E", tex="glow", detail=1)
        for i in range(9):
            t = 2 * math.pi * (i + 0.5) / 9
            e = Vector((-math.cos(t) * 0.75, -math.sin(t) * 0.75, 0.66)).to_track_quat("Z", "Y").to_euler()
            m.cone((math.cos(t) * 0.74, math.sin(t) * 0.74, 0.4), 0.2, 0.62, BONE, rot=tuple(math.degrees(x) for x in e), sides=5, tex="bone", c2=BONE_D)
        for s in (-1, 1):
            m.eye((s * 0.62, -1.12, 0.12), 0.44, look=(s * 0.1, -0.15, 1), iris="#1FA9C9", lid="#C42C93", lid_open=0.75, angry=True)


@S.model(tris=1100)
def Cactoid(m):
    g, gd, lt = "#1F9E5A", "#0B6E78", "#86EE55"
    core, rib = dict(tex="skin", c2=gd, soft="b"), dict(tex="skin", c2=g, soft="b")
    m.piece("Body", joint=(0, 0, 0.7))
    m.ball((0, 0, 1.4), (0.82, 0.76, 0.9), g, **core)
    m.ball((0, 0, 2.7), (0.88, 0.8, 1.12), g, **core)
    for i in range(9):
        a = 2 * math.pi * (i + 0.5) / 9 + math.pi / 2
        x, y = math.cos(a), math.sin(a)
        m.tube([(x * 0.56, y * 0.5, 0.7), (x * 0.8, y * 0.74, 1.4), (x * 0.84, y * 0.76, 2.6), (x * 0.6, y * 0.55, 3.5), (x * 0.12, y * 0.12, 3.85)], [0.15, 0.17, 0.18, 0.16, 0.08], lt, **rib)
        for z, k in ((1.95, 1.0), (3.2, 0.85)):
            if y < 0.7 and (y > 0 or (i + (z > 3)) % 2):
                m.cone((x * k * 1.08, y * k, z), 0.13, 0.46, BONE, rot=tuple(math.degrees(q) for q in Vector((x, y, 0.35)).to_track_quat("Z", "Y").to_euler()), sides=4, tex="bone", c2=BONE_D)
    for s in (-1, 1):
        m.eye((s * 0.41, 0.72, 3.08), 0.42, look=(s * 0.08, 1, 0.8), iris="#FF8A1F", lid=gd, lid_open=0.68, angry=True)
    m.box((0, 0.9, 2.26), (1.0, 0.24, 0.46), PLUM, bevel=0.08, tex="glow", rot=(8, 0, 0))
    for x in (-0.33, 0.0, 0.33):
        m.box((x, 1.01, 2.39), (0.3, 0.16, 0.22), BONE, bevel=0, tex="bone", c2=BONE_D)
    m.box((0.2, 1.01, 2.14), (0.26, 0.14, 0.18), BONE, bevel=0, tex="bone", c2=BONE_D)
    cuff(m, (0, 0, 1.25), (0, 0, 1), 0.92, 0.42, "#6B2FB8", ry=0.85, sides=9, tex="cloth", c2=PLUM)
    m.cyl((0, 0.96, 1.3), 0.46, 0.26, GOLD, rot=(-66, 0, 0), sides=8, tex="metal", c2=GOLD_D)
    m.ball((0, 1.08, 1.36), (0.22, 0.14, 0.22), TURQ, detail=1, tex="crystal", c2=LAPIS, smooth=False)
    with moved(m, (0.1, -0.12, 3.86), (-14, 10, 0), 0.95):
        for i in range(5):
            with moved(m, (0, 0, 0), (0, 0, i * 72)):
                m.plate((0, 0, 0.06), [(-0.12, 0.05), (0.12, 0.05), (0.36, 0.5), (0.2, 0.86), (-0.2, 0.86), (-0.36, 0.5)], 0.12, "#FF6CC0", rot=(-68, 0, 0), tex="leaf", c2="#C81F8E")
        m.ball((0, 0, 0.16), (0.28, 0.28, 0.22), "#FFE14A", detail=1, tex="skin", c2=GOLD_D)
    for s in (-1, 1):
        m.piece("Arm" + side(s), joint=(s * 0.8, 0, 1.95))
        pts = [(s * 0.75, 0, 1.95), (s * 1.6, 0.05, 1.85), (s * 1.85, 0.3, 2.45)] if s < 0 else [(0.75, 0, 2.0), (1.5, 0.35, 1.75), (1.45, 1.1, 1.85)]
        hand = Vector((-1.9, 0.55, 3.0) if s < 0 else (1.35, 1.75, 2.05))
        m.tube(pts, [0.34, 0.34, 0.3], lt, tex="skin", c2=g, soft="a")
        d = hand - Vector(pts[-1])
        cuff(m, tuple(Vector(pts[-1]) + d * 0.1), tuple(d), 0.33, 0.3, "#FFF6E2", sides=7, tex="cloth", c2="#C98FC0")
        glove = dict(tex="skin", c2=CRIM_D, soft="a")
        m.ball(tuple(hand), (0.6, 0.62, 0.58), "#FF3B4E", **glove)
        m.ball((hand[0], hand[1] + 0.3, hand[2] + 0.1), (0.54, 0.46, 0.46), "#FF3B4E", **glove)
        m.ball((hand[0] - s * 0.5, hand[1] + 0.12, hand[2] + 0.24), (0.24, 0.36, 0.24), "#FF3B4E", **glove)
        m.piece("Leg" + side(s), joint=(s * 0.45, 0, 0.8))
        m.tube([(s * 0.42, 0, 0.95), (s * 0.48, 0.02, 0.35)], [0.36, 0.34], g, tex="skin", c2=gd, soft="l")
        m.ball((s * 0.5, 0.18, 0.26), (0.42, 0.58, 0.28), lt, tex="skin", c2=g, soft="l")


@S.model(tris=1100)
def Vulch(m):
    p, pd, pk = "#C247A2", "#5A2CB4", "#FF9E94"
    fe = dict(tex="feather", c2=pd, ts=1.45)
    m.piece("Body", joint=(0, -0.1, 2.4))
    m.ball((0, -0.25, 2.35), (0.92, 1.15, 0.86), p, soft="b", **fe)
    m.ball((0, 0.62, 2.75), (0.98, 0.52, 0.6), "#FFF6E2", rot=(35, 0, 0), tex="fur", c2="#D9A6D6", soft="b")
    m.tube([(0, 0.6, 2.75), (0, 1.15, 3.1)], [0.4, 0.4], pk, tex="skin", c2="#D94A78", soft="h")
    c, q = (0, 1.4, 3.32), (0.76, 0.74, 0.66)
    m.ball(c, q, pk, tex="skin", c2="#D94A78", soft="h")
    for s, e in ((-1, 0.46), (1, 0.38)):
        m.eye(on(c, q, (s * 0.55, 0.62, 0.45), 0.95), e, look=(s * 0.12, 1, 0.8), iris="#19B7C9", lid="#C93C7A", lid_open=0.7, sad=s < 0, angry=s > 0)
    m.tube([(0, 1.85, 3.25), (0, 2.5, 3.2), (0, 2.75, 2.66)], [0.4, 0.31, 0.0], GOLD, sides=7, tex="shell", c2=GOLD_D)
    for x, y, a in ((-0.22, 1.2, -22), (0.1, 1.05, 8), (0.3, 1.3, 34)):
        m.plate((x, y, 3.85), [(-0.12, 0), (0.12, 0), (0.16, 0.45), (0.02, 0.8), (-0.14, 0.4)], 0.12, p, rot=(14, a, 0), **fe)
    for a in (-26, 0, 26):
        m.plate((a / 90, -1.1, 2.4), [(-0.2, 0), (0.2, 0), (0.34, 0.9), (0.12, 1.25), (0, 1.05), (-0.16, 1.3), (-0.34, 0.9)], 0.12, "#8A4BDC", rot=(76, 0, -a), **fe)
    for s in (-1, 1):
        m.tube([(s * 0.4, -0.2, 1.7), (s * 0.42, 0.1, 1.35)], [0.17, 0.14], GOLD, sides=5, tex="shell", c2=GOLD_D)
        for k in (-1, 0, 1):
            m.cone((s * 0.42 + k * 0.17, 0.32, 1.22), 0.1, 0.46, GOLD, rot=(-105, 0, k * -22), sides=4, tex="shell", c2=GOLD_D)
    m.piece("Jaw", joint=(0, 1.5, 3.0))
    m.tube([(0, 1.6, 2.98), (0, 2.1, 2.82), (0, 2.45, 2.72)], [0.34, 0.27, 0.0], "#FFAE2A", sides=6, tex="shell", c2=GOLD_D)
    for s in (-1, 1):
        m.piece("Wing" + side(s), joint=(s * 0.7, -0.1, 2.75))
        with moved(m, (s * 0.6, 0.05, 2.75), (-106, s * -16, 0)):
            for i, (x, z, a, ln) in enumerate(((0.35, 0.1, 4, 1.25), (0.85, 0.25, 10, 1.45), (1.35, 0.35, 20, 1.6), (1.8, 0.35, 38, 1.65), (2.1, 0.3, 60, 1.5), (2.2, 0.35, 86, 1.25))):
                w = 0.34
                o = [(-w * 0.7, 0), (w * 0.7, 0), (w, -ln * 0.6), (w * 0.35, -ln), (0, -ln * 0.84), (-w * 0.55, -ln * 0.95), (-w, -ln * 0.55)]
                m.plate((s * x, i * 0.03, z), [(s * u, v) for u, v in o], 0.1, p if i % 2 else "#8A4BDC", rot=(0, -s * a, 0), **fe)
            cov = [(0, 0.35), (1.3, 0.62), (2.15, 0.5), (2.35, 0.1), (1.95, -0.32), (1.75, -0.12), (1.45, -0.48), (1.15, -0.2), (0.85, -0.55), (0.55, -0.25), (0.2, -0.5), (0, -0.3)]
            m.plate((0, -0.1, 0), [(s * u, v) for u, v in cov], 0.12, TURQ, tex="feather", c2=TURQ_D, ts=1.45)
            m.tube([(0, -0.1, 0.2), (s * 1.3, -0.12, 0.58), (s * 2.3, -0.1, 0.4)], [0.24, 0.18, 0.1], p, sides=5, curve=False, **fe)


# ---------------------------------------------------------------------- elites
@S.model(tris=2000)
def GoldenGuardian(m):
    au = dict(tex="metal", c2=GOLD_D)
    la = dict(tex="metal", c2=LAPIS_D)
    blue, tq = "#4B82FF", "#2BE0CE"
    m.piece("Body", joint=(0, 0.15, 1.4))
    for s in (-1, 1):
        m.piece("Leg" + side(s), joint=(s * 0.75, 0, 1.3))
        m.box((s * 0.78, 0.0, 0.95), (1.15, 1.3, 1.1), blue, bevel=0.15, **la)
        m.box((s * 0.8, 0.25, 0.32), (1.4, 1.9, 0.64), GOLD, bevel=0.18, taper=0.86, **au)
    with moved(m, (0, 0.35, 0), (8, 0, 0)):
        m.piece("Body")
        tiers = [(1.1, 2.1, 0.0), (1.8, 2.7, 0.12), (2.5, 3.3, 0.0), (3.2, 3.9, 0.12), (3.9, 4.3, 0.0), (4.75, 3.0, None)]
        for i, ((z0, w0, dy), (z1, w1, _)) in enumerate(zip(tiers, tiers[1:])):
            o = [(-w0 / 2, z0), (w0 / 2, z0), (w1 / 2, z1), (-w1 / 2, z1)]
            m.plate((0, 0, 0), o, 2.35 - 2 * dy, blue if i % 2 else GOLD, bevel=0.1, **(la if i % 2 else au))
        # broad collar and sun gem
        for q, y, c, t in ((1.62, 1.2, tq, TURQ_D), (1.28, 1.3, CRIM, CRIM_D), (0.94, 1.4, GOLD, GOLD_D)):
            arc = [(q * math.cos(math.radians(a)), 4.5 + q * 1.02 * math.sin(math.radians(a))) for a in range(180, 361, 30)]
            m.plate((0, y, 0), arc, 0.2, c, tex="metal", c2=t)
        m.plate((0, 1.18, 2.0), [(-0.9, 0.0), (-0.55, -0.34), (0, -0.5), (0.55, -0.34), (0.9, 0), (0.55, 0.16), (0, 0.24), (-0.55, 0.16)], 0.2, tq, tex="metal", c2=TURQ_D)
        m.ball((0, 1.3, 1.88), (0.32, 0.16, 0.32), "#FF4A52", tex="glow", detail=1, smooth=False)

        # sarcophagus mask: a big head pushed forward, so the open jaw and beard clear the chest
        k, fwd = 1.3, 0.42
        grow = ((0, 0.1 * (1 - k) + fwd, 4.7 * (1 - k)), (0, 0, 0), k)
        with moved(m, *grow):
            m.piece("Head", joint=(0, 0.1, 4.7))
            m.box((0, 0.55, 5.62), (1.95, 1.6, 1.35), tq, bevel=0.14, tex="metal", c2=TURQ_D)
            m.box((0, -0.3, 5.6), (2.7, 1.8, 1.9), blue, bevel=0.35, taper=0.85, **la)
            m.box((0, 0.3, 6.42), (2.15, 1.75, 0.42), GOLD, bevel=0.12, taper=0.9, **au)
            for s in (-1, 1):
                for i, c in enumerate((GOLD, blue, GOLD)):
                    m.box((s * (1.2 + 0.03 * i), 0.55, 5.55 - i * 0.4), (0.5 + 0.06 * i, 0.8, 0.42), c, bevel=0, tex="metal", c2=GOLD_D if c == GOLD else LAPIS_D)
            m.box((0, 1.25, 5.08), (1.35, 0.3, 0.3), PLUM, bevel=0, tex="glow")
            for x in (-0.48, -0.16, 0.16, 0.48):
                m.box((x, 1.42, 5.14), (0.27, 0.18, 0.26), "#FFF1D2", bevel=0, tex="glow")
        for s in (-1, 1):
            # painted almond stare: flat plates tipped up to the camera
            with moved(m, (s * 0.62, 2.13, 6.1), (22, 0, 0)):
                m.plate((0, -0.1, 0), [(s * x, z) for x, z in ((-0.56, -0.06), (-0.3, -0.29), (0.05, -0.36), (0.4, -0.27), (0.59, 0.08), (0.36, 0.3), (0.0, 0.37), (-0.34, 0.24))], 0.6, INK, tex="glow")
                m.plate((0, 0.21, 0), [(s * x, z) for x, z in ((-0.46, -0.04), (-0.26, -0.2), (0.03, -0.26), (0.3, -0.18), (0.49, 0.05), (0.28, 0.2), (0.0, 0.27), (-0.28, 0.16))], 0.12, "#FFFFFF", tex="glow")
                m.cyl((0, 0.27, 0), 0.21, 0.12, INK, rot=(-90, 0, 0), sides=10, bevel=0, tex="glow")
            m.plate((s * 0.62, 2.16, 5.62), [(s * x, z) for x, z in ((-0.4, 0.16), (0.1, 0.02), (0.36, -0.44), (0.62, -0.4), (0.6, 0.05), (0.3, 0.26))], 0.24, blue, **la)
            m.tube([(s * 0.35, 0.5, 7.15), (s * 1.25, 0.4, 7.4), (s * 1.6, 0.3, 8.25), (s * 1.2, 0.2, 8.95)], [0.27, 0.25, 0.18, 0.0], GOLD, sides=6, **au)
        m.cyl((0, 0.4, 7.95), 1.02, 0.36, GOLD, rot=(-52, 0, 0), sides=12, bevel=0.08, **au)
        m.cyl((0, 0.48, 8.01), 0.8, 0.36, "#FF4A52", rot=(-52, 0, 0), sides=12, bevel=0.08, tex="glow")
        with moved(m, *grow):
            m.piece("Jaw", joint=(0, 0.6, 5.0))
            m.box((0, 0.95, 4.72), (1.55, 1.2, 0.4), tq, bevel=0.12, tex="metal", c2=TURQ_D)
            for x in (-0.34, 0.0, 0.34):
                m.box((x, 1.4, 4.97), (0.28, 0.18, 0.2), "#FFF1D2", bevel=0, tex="glow")
            for i, c in enumerate((GOLD, blue, GOLD)):  # the beard curls forward
                m.box((0, 1.5 + 0.12 * i, 4.45 - i * 0.3), (0.56 - 0.06 * i, 0.46, 0.33), c, bevel=0.07, rot=(12 * i, 0, 0), tex="metal", c2=GOLD_D if c == GOLD else LAPIS_D)

        for s in (-1, 1):
            m.piece("Arm" + side(s), joint=(s * 2.0, 0, 4.2))
            with moved(m, (s * 2.35, 0, 4.3), (0, s * 14, 0)):
                m.lathe((0, 0, -0.4), [(1.0, 0), (1.04, 0.3), (0.72, 0.76)], GOLD, sides=8, smooth=False, **au)
                m.lathe((0, 0, -0.4), [(0.7, 0.7), (0.56, 0.96), (0, 1.12)], tq, sides=8, smooth=False, tex="crystal", c2=LAPIS)
                cuff(m, (0, 0, -0.38), (0, 0, 1), 0.98, 0.3, blue, sides=8, taper=1.0, **la)
            m.box((s * 2.6, 0.15, 3.5), (0.85, 0.85, 1.0), tq, bevel=0.12, tex="metal", c2=TURQ_D)
            with moved(m, (s * 2.75, 0.55, 2.45), (24, 0, 0)):
                m.box((0, 0, 0), (1.25, 1.25, 1.5), GOLD, bevel=0.18, taper=0.78, **au)
                m.box((0, 0, 0.12), (1.3, 1.3, 0.3), blue, bevel=0.06, taper=0.95, **la)
                m.box((0, 0.1, -1.12), (1.5, 1.5, 1.05), GOLD, bevel=0.28, **au)
                for x in (-0.45, 0, 0.45):
                    m.box((x, 0.86, -1.0), (0.36, 0.3, 0.46), tq, bevel=0, tex="metal", c2=TURQ_D)


@S.model(tris=2000)
def Urnaconda(m):
    sk, sd = "#FF4263", "#A01A8C"
    sc = dict(tex="scales", c2=sd, ts=1.35)
    au = dict(tex="metal", c2=GOLD_D)
    m.piece("Body", joint=(0, 0, 0))
    pot = dict(sides=14, tex="stone", ts=0.8)
    m.lathe((0, 0, 0), [(1.05, 0), (1.15, 0.22), (0.95, 0.4)], GOLD, sides=14, **au)
    m.lathe((0, 0, 0), [(0.95, 0.3), (1.6, 0.95), (1.85, 1.4)], LAPIS, c2=LAPIS_D, **pot)
    m.lathe((0, 0, 0), [(1.84, 1.36), (1.98, 1.42), (2.0, 2.05), (1.86, 2.12)], BONE, c2=BONE_D, sides=14, tex="bone")
    m.lathe((0, 0, 0), [(1.88, 2.08), (1.6, 2.65), (1.2, 2.95)], TURQ, c2=TURQ_D, **pot)
    m.lathe((0, 0, 0), [(1.18, 2.85), (1.5, 3.1), (1.5, 3.38), (1.25, 3.45), (1.1, 3.2)], GOLD, sides=14, **au)
    for i in range(12):
        a = 360 * i / 12
        t = math.radians(a)
        m.plate((-math.sin(t) * 1.97, math.cos(t) * 1.97, 1.5), [(-0.36, 0), (0.36, 0), (0, 0.5)], 0.12, CRIM, rot=(0, 0, a), tex="cloth", c2=CRIM_D)
    for s in (-1, 1):
        m.torus((s * 1.72, 0, 2.55), 0.6, 0.19, GOLD, rot=(90, 0, 0), sides=12, ring=5, **au)  # half sunk in the pot
        # painted eyes on the pot
        with moved(m, (s * 0.62, 1.52, 2.45), (30, 0, s * -24)):
            m.plate((0, 0, 0), [(-0.42, 0), (0, -0.2), (0.42, 0), (0, 0.24)], 0.12, BONE, tex="bone", c2=BONE_D)
            m.ball((0, 0.05, 0.02), (0.15, 0.08, 0.15), INK, detail=1)
    m.torus((0, 0, 3.28), 0.95, 0.42, sk, soft="b", **sc)
    m.tube([(0, 0.0, 3.0), (0, -0.45, 3.9), (0, -0.6, 4.6)], [0.85, 0.78, 0.72], sk, soft="b", **sc)

    # the tail pokes out of the side of the pot and curls around it, in plain sight
    m.piece("Tail", joint=(-1.1, -1.1, 1.6))
    m.tube([(-0.9, -0.9, 1.65), (-2.15, -1.6, 1.3), (-3.0, -0.7, 1.05), (-3.0, 0.35, 1.4), (-3.4, 0.7, 2.15)], [0.5, 0.48, 0.42, 0.34, 0.26], sk, soft="t", **sc)
    m.tube([(-3.33, 0.64, 2.0), (-3.55, 0.8, 2.5), (-3.5, 0.75, 3.05)], [0.34, 0.27, 0.0], GOLD, sides=6, **au)

    m.piece("Head", joint=(0, -0.55, 4.2))
    m.tube([(0, -0.5, 4.1), (0, -0.65, 5.0), (0, -0.35, 5.9), (0, 0.3, 6.4)], [0.72, 0.68, 0.62, 0.66], sk, soft="h", **sc)
    with moved(m, (0, -0.55, 5.35), (22, 0, 0)):
        m.ball((0, 0, 0.15), (2.45, 0.4, 1.45), sk, soft="h", **sc)
        m.ball((0, 0, -0.75), (1.35, 0.4, 1.1), sk, soft="h", **sc)
        # golden front of the hood, a crimson rim stays all round it
        m.ball((0, 0.2, 0.2), (2.08, 0.36, 1.14), "#FFDC5E", tex="shell", c2="#FF8E2B", ts=1.5)
        for s in (-1, 1):
            m.cyl((s * 1.36, 0.42, 0.3), 0.56, 0.24, LAPIS, rot=(-82, 0, s * -14), sides=10, bevel=0.05, tex="metal", c2=LAPIS_D)
            m.cyl((s * 1.36, 0.5, 0.31), 0.35, 0.24, "#35F0DC", rot=(-82, 0, s * -14), sides=8, bevel=0.05, tex="glow")
        for k in range(4):
            w = (0.95, 1.1, 1.05, 0.85)[k]
            m.box((0, 0.66 - 0.03 * k, 0.05 - k * 0.42), (w, 0.3, 0.46), "#FFD65A" if k % 2 else "#FFF0C0", bevel=0.09, tex="bone", c2=GOLD_D)
    c, q = (0, 0.75, 6.65), (0.95, 1.1, 0.62)
    m.ball(c, q, sk, soft="h", **sc)
    m.box((0, 1.6, 6.45), (1.25, 1.0, 0.5), sk, bevel=0.2, soft="h", **sc)
    for s in (-1, 1):
        m.eye(on(c, q, (s * 0.62, 0.42, 0.55), 0.95), 0.44, look=(s * 0.2, 1, 0.8), white="#FFF27A", iris="#2FAE3C", slit=True, size=0.75, lid=sd, lid_open=0.68, angry=True)
        m.tooth((s * 0.42, 1.95, 6.02), 0.17, 0.75)
        m.tube([(s * 0.3, 0.3, 7.15), (s * 0.5, 0.0, 7.5), (s * 0.42, -0.25, 7.8)], [0.19, 0.14, 0.0], GOLD, sides=5, **au)
    m.box((0, 1.35, 6.1), (1.0, 1.3, 0.3), PLUM, bevel=0.05, tex="glow")
    m.piece("Jaw", joint=(0, 0.7, 6.1))
    m.box((0, 1.25, 5.72), (1.05, 1.5, 0.34), "#FFE08A", rot=(-18, 0, 0), bevel=0.14, tex="bone", c2=GOLD_D)
    for s in (-1, 1):
        m.tooth((s * 0.36, 1.78, 5.78), 0.12, 0.36, down=False)
    ribbon(m, [(0, 1.0, 5.98), (0, 1.9, 5.92), (0, 2.4, 6.15), (0, 2.75, 5.85)], [0.36, 0.34, 0.3, 0.42], 0.13, "#FF9BD0", tex="skin", c2="#E0409A")


# ---------------------------------------------------------------------- boss
@S.model(tris=5500, res=1024)
def PharaohPinch(m):
    with moved(m, (0, -1.7, 0)):  # keep pincers and tail balanced around the centre
        _pharaoh(m)


def _pharaoh(m):
    v, vd, vl = "#B46CFF", "#6C30D0", "#D3A6FF"
    blue, bd, tq = "#3F7BFF", "#3326B4", "#2BE0CE"
    ch = dict(tex="scales", c2=vd, ts=1.7)
    au = dict(tex="metal", c2=GOLD_D, ts=1.3)
    la = dict(tex="metal", c2=bd, ts=1.3)
    glow = "#45FFE6"

    def band(c):
        return dict(color=GOLD, **au) if c else dict(color=blue, **la)

    # ---------------- body: chitin under overlapping gold plates
    m.piece("Body", joint=(0, 0, 3.6))
    m.ball((0, -1.6, 3.7), (3.5, 5.0, 1.9), v, soft="b", **ch)
    m.ball((0, 2.2, 4.2), (3.4, 2.4, 2.1), v, soft="b", **ch)
    for i, (y, w, h, z) in enumerate(((0.9, 3.75, 3.0, 3.5), (-0.7, 3.85, 3.05, 3.4), (-2.3, 3.7, 2.9, 3.35), (-3.8, 3.3, 2.6, 3.3), (-5.2, 2.7, 2.2, 3.3))):
        arc = [(w * math.cos(math.radians(a)), y - 0.25, z + h * math.sin(math.radians(a))) for a in range(0, 181, 30)]
        ribbon(m, arc, 1.95, 0.4, GOLD if i % 2 == 0 else blue, wide=(0, 1, -0.22), **(au if i % 2 == 0 else la))
        trim = [(p[0] * 1.03, p[1] - 0.95, z + (p[2] - z) * 1.02 + 0.2) for p in arc]
        ribbon(m, trim, 0.42, 0.4, CRIM if i % 2 == 0 else GOLD, wide=(0, 1, -0.22), tex="metal", c2=CRIM_D if i % 2 == 0 else GOLD_D)
        m.ball((0, y - 0.1, z + h + 0.22), (0.62 - 0.05 * i, 0.55, 0.36), tq, detail=1, tex="crystal", c2=LAPIS, smooth=False)
    # broad royal collar around the neck
    with moved(m, (0, 2.9, 4.6), (-16, 0, 0), (1, 0.9, 1)):
        for q0, q1, z, c, c2 in ((4.3, 3.7, 0.0, tq, TURQ_D), (3.8, 3.2, 0.42, CRIM, CRIM_D), (3.3, 2.6, 0.84, GOLD, GOLD_D)):
            m.lathe((0, 0, z), [(q0 - 0.3, -0.5), (q0, -0.1), (q1, 0.55), (q1 - 0.6, 0.6)], c, sides=14, smooth=False, tex="metal", c2=c2)

    # ---------------- legs: two per piece
    for s in (-1, 1):
        for nm, joint_y, legs in (("Leg", 1.0, ((1.8, 2.6, 3.9), (0.1, 0.4, 0.7))), ("LegB", -2.6, ((-1.7, -2.2, -2.7), (-3.4, -4.6, -6.0)))):
            m.piece(nm + side(s), joint=(s * 2.8, joint_y, 3.6))
            for y0, y1, y2 in legs:
                a, b, c = Vector((s * 2.6, y0, 3.5)), Vector((s * 6.1, y1, 5.7)), Vector((s * 7.9, y2, 0.0))
                m.tube([tuple(a), tuple((a + b) / 2 + Vector((0, 0, 0.5))), tuple(b)], [0.72, 0.62, 0.55], v, sides=6, curve=False, **ch)
                m.tube([tuple(b), tuple(b.lerp(c, 0.5) + Vector((s * 0.35, 0, 0.2))), tuple(b.lerp(c, 0.72))], [0.55, 0.5, 0.4], v, sides=6, curve=False, **ch)
                m.tube([tuple(b.lerp(c, 0.62) + Vector((s * 0.12, 0, 0.1))), tuple(b.lerp(c, 0.7)), tuple(c)], [0.62, 0.55, 0.0], GOLD, sides=6, curve=False, **au)
                m.ball(tuple(b + Vector((0, 0, 0.12))), (0.85, 0.85, 0.8), GOLD, detail=1, smooth=False, **au)

    # ---------------- pincers
    for s in (-1, 1):
        m.piece("Arm" + side(s), joint=(s * 3.0, 3.4, 4.4))
        m.tube([(s * 2.6, 3.2, 4.2), (s * 4.8, 3.4, 4.6), (s * 6.6, 4.3, 5.0)], [1.1, 0.95, 0.9], v, soft="u", **ch)
        m.ball((s * 6.7, 4.4, 5.1), (1.35, 1.35, 1.25), GOLD, detail=1, smooth=False, **au)
        with moved(m, (s * 6.9, 4.9, 5.0), (-10, 0, s * 8), 1.02):
            m.tube([(0, -0.4, 0), (0, 1.4, 0)], [0.85, 0.95], v, soft="u", **ch)
            cuff(m, (0, 1.1, 0), (0, 1, 0), 0.98, 0.8, blue, thick=0.25, sides=9, hollow=True, smooth=False, **la)
            m.ball((s * 0.1, 3.1, 0), (2.25, 2.3, 1.45), v, soft="u", **ch)
            m.tube([(s * 1.1, 4.0, 0), (s * 2.35, 5.6, 0.05), (s * 2.1, 7.2, 0.05), (s * 1.2, 8.3, 0)], [1.25, 1.1, 0.85, 0.6], v, soft="u", **ch)
            m.tube([(-s * 0.9, 4.2, 0), (-s * 1.8, 5.5, 0.0), (-s * 1.75, 6.7, 0)], [0.95, 0.85, 0.62], v, soft="u", **ch)
            m.tube([(s * 2.15, 7.0, 0.05), (s * 1.35, 8.35, 0), (-s * 0.2, 9.1, -0.1)], [0.98, 0.78, 0.0], GOLD, sides=7, **au)
            m.tube([(-s * 1.8, 6.3, 0), (-s * 1.6, 7.3, 0), (-s * 0.85, 8.2, 0)], [0.78, 0.6, 0.0], GOLD, sides=7, **au)
            for x, y, d in ((1.15, 5.6, -1), (1.25, 6.7, -1), (-0.95, 5.3, 1), (-1.05, 6.3, 1)):
                m.cone((s * x, y, 0.0), 0.42, 1.2, BONE, rot=(0, s * d * 90, 0), sides=5, tex="bone", c2=BONE_D)
            with moved(m, (s * 0.1, 2.9, 0.75), (0, 0, 0), (1, 1.1, 1)):
                m.lathe((0, 0, 0), [(1.95, -0.1), (1.9, 0.25), (1.35, 0.7)], GOLD, sides=9, smooth=False, **au)
                m.lathe((0, 0, 0), [(1.35, 0.6), (0.95, 1.0), (0, 1.12)], blue, sides=9, smooth=False, **la)
                m.ball((0, 0, 1.08), (0.55, 0.55, 0.3), glow, detail=1, tex="glow", smooth=False)

    # ---------------- tail
    m.piece("Tail", joint=(0, -5.6, 4.2))
    path = [(0, -5.2, 4.0), (0, -7.6, 5.4), (0, -9.0, 8.0), (0, -9.3, 11.2), (0, -8.6, 14.4), (0, -6.7, 16.5), (0, -4.7, 16.9)]
    rad = [1.7, 1.6, 1.5, 1.4, 1.3, 1.2, 1.0]
    m.tube(path, [q * 0.82 for q in rad], v, soft="t", **ch)
    for i in range(1, 6):
        a, b, c = Vector(path[i - 1]), Vector(path[i]), Vector(path[i + 1])
        e = (c - a).to_track_quat("Z", "Y").to_euler()
        q = rad[i]
        with moved(m, path[i], tuple(math.degrees(x) for x in e)):
            m.lathe((0, 0, 0), [(q * 0.7, -0.85), (q * 1.12, -0.5), (q * 1.05, 0.45), (q * 0.65, 0.75)], GOLD if i % 2 else blue, sides=9, smooth=False, **(au if i % 2 else la))
            cuff(m, (0, 0, -0.05), (0, 0, 1), q * 1.08, 0.34, tq if i % 2 else GOLD, thick=0.14, taper=0.99, sides=9, smooth=False, tex="metal", c2=TURQ_D if i % 2 else GOLD_D)
    m.ball((0, -3.8, 16.8), (1.65, 1.75, 1.6), "#38FFE4", detail=2, tex="glow")
    for k in (0, 90):
        with moved(m, (0, -3.8, 16.8), (100, 0, 0)):
            m.torus((0, 0, 0), 1.66, 0.22, GOLD, rot=(90, 0, k + 45), sides=12, ring=4, **au)
    m.cone((0, -2.25, 16.75), 1.15, 1.3, GOLD, rot=(-92, 0, 0), sides=8, **au)
    m.tube([(0, -2.2, 16.75), (0, -0.7, 16.6), (0, 0.4, 15.6), (0, 0.6, 14.1)], [0.85, 0.7, 0.45, 0.0], "#FF4FA3", sides=8, tex="glow")

    # ---------------- head
    with moved(m, (0, 3.2, 5.6), (15, 0, 0), 1.12):
        m.piece("Head", joint=(0, 0, 0.4))
        zs = (0.1, 1.15, 2.15, 3.1, 4.0, 4.85, 5.6, 6.25, 6.7)
        rs = (5.3, 5.15, 4.7, 4.1, 3.6, 3.1, 2.5, 1.65, 0.0)
        with moved(m, (0, -0.75, 0), (0, 0, 0), (1, 0.7, 1)):
            for i in range(8):
                f = 1.05 if i % 2 else 1.0
                prof = [(rs[i] * f - 0.35, zs[i] - 0.05), (rs[i] * f, zs[i]), (rs[i + 1] * f, zs[i + 1])]
                if rs[i + 1] > 0:
                    prof.append((rs[i + 1] * f - 0.35, zs[i + 1] + 0.05))
                m.lathe((0, 0, 0), prof, sides=12, smooth=False, **band(i % 2 == 0))
        c, q = (0, 1.35, 3.1), (2.85, 1.85, 2.25)
        m.ball(c, q, v, soft="h", tex="skin", c2=vd, ts=1.5)
        m.ball((0, 2.5, 2.55), (1.9, 0.9, 0.85), vl, soft="h", tex="skin", c2=v, ts=1.5)
        brow = [(-3.5, -0.2, 4.2), (-2.6, 1.6, 4.95), (-1.1, 2.65, 5.35), (1.1, 2.65, 5.35), (2.6, 1.6, 4.95), (3.5, -0.2, 4.2)]
        ribbon(m, brow, 0.85, 0.5, GOLD, wide=(0, -0.35, 1), **au)
        # blue band over the forehead: closes the gap between the brow band and the headdress
        ribbon(m, [(-3.35, -0.75, 4.35), (-2.5, 0.75, 5.2), (-1.05, 1.7, 5.68), (1.05, 1.7, 5.68), (2.5, 0.75, 5.2), (3.35, -0.75, 4.35)], 1.7, 0.4, blue, wide=(0, -1, 0.3), **la)
        for s in (-1, 1):
            m.eye(on(c, q, (s * 0.52, 0.75, 0.32), 0.97), 1.22, look=(s * 0.06, 1, 0.75), white="#FFFFFF", iris="#FFA000", slit=True, size=0.64, lid="#5B22B8", lid_open=0.7, angry=True)
            m.plate((s * 1.7, 2.75, 2.75), [(s * x, z) for x, z in ((-0.8, 0.25), (0.4, 0.1), (1.05, -0.5), (1.35, -0.05), (0.95, 0.5), (-0.5, 0.55))], 0.35, blue, rot=(0, 0, s * -22), **la)
            m.box((s * 1.25, 3.29, 4.82), (2.1, 0.8, 0.78), blue, rot=(-12, s * -20, s * -16), bevel=0.16, **la)
            for k in range(5):
                m.box((s * (3.25 + 0.08 * k), 1.75 + 0.12 * k, 1.75 - 0.86 * k), (1.45 + 0.1 * k, 1.0, 0.9), bevel=0.12, **band(k % 2 == 0))
        with moved(m, (0, 2.8, 5.45), (26, 0, 0), 1.3):  # royal cobra: hood, head, one big gem
            m.plate((0, 0, 0), [(-0.34, -0.2), (0.34, -0.2), (0.5, 0.45), (0.74, 0.95), (0.62, 1.45), (0.28, 1.72), (-0.28, 1.72), (-0.62, 1.45), (-0.74, 0.95), (-0.5, 0.45)], 0.42, GOLD, bevel=0.08, **au)
            m.ball((0, 0.36, 1.72), (0.44, 0.62, 0.4), GOLD, detail=1, **au)
            m.ball((0, 0.3, 0.82), (0.4, 0.24, 0.5), "#FF3D5A", detail=1, smooth=False, tex="glow")
        m.ball((0, 2.66, 1.4), (1.7, 0.6, 1.06), "#2A0A3E", tex="glow", detail=2)  # reaches down as a throat
        for x, h in ((-1.35, 1.15), (-0.8, 0.6), (-0.27, 0.6), (0.27, 0.6), (0.8, 0.6), (1.35, 1.15)):
            m.tooth((x, 3.42 - 0.22 * x * x, 2.25 - h / 2), 0.3 if h < 1 else 0.36, h)
        m.piece("Jaw", joint=(0, 1.2, 1.6))
        m.box((0, 2.85, 0.92), (3.1, 1.9, 0.75), vl, soft="j", bevel=0.25, tex="skin", c2=v, ts=1.5)
        for x in (-0.95, -0.35, 0.35, 0.95):
            m.tooth((x, 3.55 - 0.15 * x * x, 1.5), 0.27, 0.6, down=False)
        for k in range(5):
            m.box((0, 3.65 + 0.16 * k, 0.35 - 0.62 * k), (1.15 - 0.1 * k, 0.95 - 0.06 * k, 0.66), bevel=0.12, rot=(14, 0, 0), **band(k % 2 == 0))


S.run()
