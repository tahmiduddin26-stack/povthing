"""Junk Food Junction: fast food that bites back."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from kit import INK, shade
from mathutils import Euler, Matrix, Vector

S = kit.Set("diner")

BUN, TOAST = "#F6BC62", "#DB8230"
KETCHUP, MUSTARD, LETTUCE = "#E8302A", "#FFBE12", "#74D430"
MAW = "#7E1237"


# ---------------------------------------------------------------------- helpers
def mark(m):
    return len(m.pieces[m.current]["parts"])


def pose(m, start, rot=(0, 0, 0), pivot=(0, 0, 0), move=(0, 0, 0)):
    """Rotate / move everything added to the current piece since mark()."""
    R = Euler([math.radians(a) for a in rot]).to_matrix()
    M = Matrix.Translation(Vector(pivot) + Vector(move)) @ R.to_4x4() @ Matrix.Translation(-Vector(pivot))
    for p in m.pieces[m.current]["parts"][start:]:
        p["ob"].data.transform(M)
        if p["eye"]:
            p["eye"]["c"], p["eye"]["d"] = M @ p["eye"]["c"], R @ p["eye"]["d"]


def resize(m, k):
    """Scale the whole model about the ground centre."""
    M = Matrix.Scale(k, 4)
    for piece in m.pieces.values():
        piece["joint"] = piece["joint"] * k
        for p in piece["parts"]:
            p["ob"].data.transform(M)
            if p["eye"]:
                p["eye"]["c"] = p["eye"]["c"] * k


def aim(d, axis="Z", up="Y"):
    return tuple(math.degrees(a) for a in Vector(d).to_track_quat(axis, up).to_euler())


def stick(m, a, b, w, color, **kw):
    """Square bar from a to b (fries, chopsticks)."""
    a, b = Vector(a), Vector(b)
    size = (w, w, (b - a).length) if not hasattr(w, "__len__") else (*w, (b - a).length)
    kw.setdefault("bevel", 0)
    m.box(tuple((a + b) / 2), size, color, rot=aim(b - a), **kw)


def seed(m, p, n, r, color, **kw):
    """Tiny 8-triangle nugget lying on a surface."""
    m.lathe(p, [(0, -r[2]), (1, 0), (0, r[2])], color, rot=aim(n), sides=kw.pop("sides", 4), **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    R = Euler([math.radians(a) for a in aim(n)]).to_matrix().to_4x4()
    T = Matrix.Translation(Vector(p))
    me.transform(T @ R @ Matrix.Diagonal((r[0], r[1], 1, 1)) @ R.inverted() @ T.inverted())


def frill(m, loc, r0, r1, n, wave, thick, color, drop=0.0, **kw):
    """Ruffled ring: lettuce, cupcake paper, melted rims."""
    bm = bmesh.new()
    top, bot, out = [], [], []
    for i in range(n):
        a, s = 2 * math.pi * i / n, 1 if i % 2 else -1
        c, sn = math.cos(a), math.sin(a)
        top.append(bm.verts.new((c * r0, sn * r0, thick / 2)))
        bot.append(bm.verts.new((c * r0, sn * r0, -thick / 2)))
        r = r1 * (1 + 0.05 * s + 0.03 * math.sin(i * 2.3))
        out.append(bm.verts.new((c * r, sn * r, wave * s - drop)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top[i], out[i], out[j], top[j]))
        bm.faces.new((bot[i], bot[j], out[j], out[i]))
        bm.faces.new((top[i], top[j], bot[j], bot[i]))
    m._add(bm, loc, kw.pop("rot", (0, 0, 0)), color, **kw)


def ribbon(m, pts, widths, thick, color, **kw):
    """Flat strip along points, wide across X: tongues, noodles, drips."""
    pts = [Vector(p) for p in pts]
    bm, rows = bmesh.new(), []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = Vector((1, 0, 0))
        n = side.cross(d).normalized()
        w = widths[i] / 2
        rows.append([bm.verts.new(p + side * x * w + n * z * thick / 2) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for a, b in zip(rows, rows[1:]):
        for j in range(4):
            bm.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def arc_teeth(m, center, radius, angles, r, h, down=True, color="#FFF3D2", lean=0):
    """Teeth along a round rim. Angles in degrees, 90 = front."""
    for a in angles:
        t = math.radians(a)
        p = (center[0] + math.cos(t) * radius, center[1] + math.sin(t) * radius, center[2])
        d = Vector((math.cos(t) * math.sin(math.radians(lean)), math.sin(t) * math.sin(math.radians(lean)), (-1 if down else 1) * math.cos(math.radians(lean))))
        m.cone(p, r, h, color, rot=aim(d), sides=5, tex="bone")


def shoe(m, x, y, color, sole="#FFF6E0", s=1.0, group="shoe"):
    m.ball((x, y, 0.3 * s), (0.36 * s, 0.56 * s, 0.32 * s), color, soft=group)
    m.box((x, y, 0.09 * s), (0.8 * s, 1.2 * s, 0.18 * s), sole, bevel=0.08 * s)


# ---------------------------------------------------------------------- regulars
@S.model(tris=1100)
def Burgrrr(m):
    m.piece("Body", joint=(0, 0, 0.8))
    i = mark(m)
    m.ball((0, 0, 2.62), (1.85, 1.75, 1.05), TOAST, tex="skin", c2="#B4531C", soft="b")
    m.ball((0, 0.02, 2.28), (1.86, 1.76, 0.42), "#FBD48C", tex="skin", c2=BUN, soft="b")
    m.cyl((0, 0.1, 1.95), 1.4, 0.3, MAW, tex="glow", bevel=0)
    arc_teeth(m, (0, 0.02, 1.82), 1.52, (30, 58, 90, 122, 150), 0.22, 0.52)
    for s in (-1, 1):
        m.eye((s * 0.56, 1.12, 3.02), 0.5, look=(s * 0.1, 1, 0.45), iris="#2FA04A", lid=TOAST, lid_open=0.62, angry=True)
    for az, el in ((-60, 38), (-20, 62), (35, 58), (-100, 62), (-140, 40), (205, 28), (-90, 25), (150, 62), (90, 84)):
        a, e = math.radians(az), math.radians(el)
        n = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        p = Vector((0, 0, 2.62)) + Vector((n.x * 1.85, n.y * 1.75, n.z * 1.05))
        seed(m, p, n, (0.13, 0.2, 0.09), "#FFF4CF")
    pose(m, i, rot=(24, 0, 0), pivot=(0, -1.4, 2.0))
    m.ball((0, -0.75, 1.95), (1.25, 0.85, 0.6), MAW, detail=1, tex="glow")
    m.piece("Jaw", joint=(0, -1.3, 1.7))
    m.lathe((0, 0.1, 0.72), [(1.1, 0), (1.6, 0.16), (1.74, 0.45), (1.62, 0.7)], "#FBD48C", sides=14, tex="skin", c2=TOAST)
    m.lathe((0, 0.1, 1.38), [(1.62, 0), (1.82, 0.12), (1.82, 0.34), (1.6, 0.44)], "#9A4A24", sides=12, tex="skin", c2="#5A2012")
    m.cyl((0, 0.1, 1.98), 1.42, 0.16, "#C92A45", tex="glow", bevel=0)
    frill(m, (0, 0.1, 1.93), 1.35, 2.05, 18, 0.14, 0.12, LETTUCE, tex="leaf", c2="#23A34A", smooth=False)
    for a, w, h in ((52, 0.95, 0.6), (128, 0.8, 0.46), (0, 0.9, 0.5), (180, 0.9, 0.6)):
        t = math.radians(a)
        m.plate((math.cos(t) * 1.8, 0.1 + math.sin(t) * 1.8, 1.74), [(-w / 2, 0), (w / 2, 0), (w * 0.16, -h), (-w * 0.12, -h)], 0.12, MUSTARD, rot=(0, 0, a - 90))
    arc_teeth(m, (0, 0.1, 2.05), 1.5, (40, 65, 115, 140), 0.19, 0.42, down=False)
    ribbon(m, [(0.05, -0.2, 2.0), (0.05, 0.9, 2.2), (0.05, 1.75, 2.3), (0.1, 2.3, 2.0), (0.12, 2.42, 1.45), (0.12, 2.62, 1.15)], [0.6, 0.8, 0.9, 0.95, 0.85, 0.4], 0.14, "#B6F04A", tex="leaf", c2="#4CC23A")
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.75, -0.3, 1.0))
        m.tube([(s * 0.7, -0.45, 1.33), (s * 0.78, -0.1, 0.3)], [0.32, 0.27], "#9A4A24", sides=7)
        shoe(m, s * 0.8, 0.1, KETCHUP)


@S.model(tris=1100)
def Fryclops(m):
    fry, fd = "#FFBE38", "#F0701E"
    red = "#E3262C"
    m.piece("Body", joint=(0, 0, 0.9))
    i = mark(m)
    m.box((0, 0, 1.75), (2.1, 1.35, 2.0), red, taper=(1.28, 1.2), bevel=0.1, tex="cloth", c2="#A8123A")
    for x, w in ((-0.84, 0.24), (-0.42, 0.2), (0.42, 0.2), (0.84, 0.24)):
        m.plate((0, 0.745, 1.78), [(x - w / 2, -0.96), (x + w / 2, -0.96), ((x + w / 2) * 1.26, 0.96), ((x - w / 2) * 1.26, 0.96)], 0.1, "#FFF3DC", rot=(-3.9, 0, 0))
    for s in (-1, 1):
        m.plate((s * 1.2, 0, 1.78), [(-0.22, -0.96), (0.22, -0.96), (0.27, 0.96), (-0.27, 0.96)], 0.1, "#FFF3DC", rot=(0, s * 8.4, 90))
    m.plate((0, -0.78, 2.5), [(-1.3, 0), (1.3, 0), (1.42, 0.6), (0.95, 1.15), (0, 1.38), (-0.95, 1.15), (-1.42, 0.6)], 0.16, red, rot=(6, 0, 0), tex="cloth", c2="#A8123A")
    for x, y, lx, ly, h in (
        (-1.0, -0.35, -0.42, -0.1, 1.75), (-0.62, -0.42, -0.16, -0.12, 2.35), (-0.22, -0.38, -0.05, -0.1, 1.95), (0.2, -0.42, 0.06, -0.08, 2.55), (0.62, -0.38, 0.2, -0.14, 2.05), (1.0, -0.35, 0.4, -0.1, 1.85),
        (-0.95, 0.15, -0.5, 0.1, 1.2), (-0.55, 0.1, -0.12, 0.05, 1.6), (0.0, 0.05, 0.1, 0.05, 1.5), (0.5, 0.12, 0.22, 0.02, 1.75), (0.95, 0.15, 0.55, 0.08, 1.25), (-0.75, 0.42, -0.3, 0.25, 0.75), (0.78, 0.42, 0.25, 0.25, 0.85),
    ):
        a = Vector((x, y, 2.4))
        stick(m, a, a + Vector((lx, ly, 1)).normalized() * h, 0.34, fry, tex="skin", c2=fd)
    m.eye((0, 0.72, 2.55), 0.72, look=(0, 1, 0.45), iris="#1FA0E8", lid=shade(red, 0.8), lid_open=0.72)
    m.ball((0, 0.76, 1.42), (0.66, 0.2, 0.34), "#4A0B22", detail=1, tex="glow")
    m.teeth((0, 0.92, 1.62), 0.95, 4, 0.32)
    m.teeth((0, 0.9, 1.2), 0.6, 2, 0.26, down=False)
    pose(m, i, rot=(13, 0, 0), pivot=(0, 0, 0.8))
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Arm" + side, joint=(s * 1.1, 0, 2.0))
        stick(m, (s * 0.95, 0, 2.1), (s * 1.75, 0.2, 1.5), 0.34, fry, tex="skin", c2=fd)
        stick(m, (s * 1.66, 0.1, 1.5), (s * 1.95, 0.95, 1.95), 0.34, fry, tex="skin", c2=fd)
        for k, l in ((-0.22, 0.42), (0.0, 0.52), (0.22, 0.42)):
            stick(m, (s * 1.93 + k * 0.5, 0.85, 1.9), (s * 1.98 + k * 1.5, 1.05 + l * 0.4, 1.95 + l), 0.19, red)
        m.piece("Leg" + side, joint=(s * 0.55, 0, 0.9))
        stick(m, (s * 0.52, 0, 1.05), (s * 0.58, 0, 0.2), 0.36, fry, tex="skin", c2=fd)
        shoe(m, s * 0.6, 0.18, "#2E7BE8")


@S.model(tris=1100)
def Hotdoggo(m):
    dog, dd = "#E8552F", "#A8231F"
    m.piece("Body", joint=(0, 0, 0.8))
    for s in (-1, 1):
        m.ball((s * 0.68, -0.45, 1.32), (0.62, 1.75, 0.72), TOAST, rot=(0, s * -12, 0), tex="skin", c2="#B4531C", soft="bun")
        m.ball((s * 0.42, -0.45, 1.7), (0.4, 1.62, 0.36), "#FFE2A6", tex="skin", c2=BUN, soft="bun")
    m.ball((0, -0.45, 1.05), (0.9, 1.6, 0.5), TOAST, tex="skin", c2="#B4531C", soft="bun")
    m.tube([(0, -2.75, 2.55), (0, -2.35, 1.95), (0, -1.5, 1.85), (0, 0, 1.85), (0, 1.0, 2.0), (0, 1.5, 2.5)], [0.16, 0.42, 0.52, 0.54, 0.52, 0.5], dog, tex="stripes", c2=dd, soft="dog", ts=0.8)
    m.ball((0, 1.55, 2.75), (0.82, 0.76, 0.72), dog, tex="skin", c2=dd, soft="dog")
    m.ball((0, 2.25, 2.62), (0.5, 0.72, 0.36), dog, tex="skin", c2=dd, soft="dog")
    zig = [(0.32 * (1 if k % 2 else -1), -1.75 + k * 0.36, 2.38) for k in range(8)]
    m.tube(zig, 0.14, "#FFC814", sides=5, curve=False, tex="glow")
    m.ball((0, 2.22, 2.02), (0.6, 0.86, 0.24), dog, detail=1, tex="skin", c2=dd)
    m.ball((0, 2.26, 2.18), (0.5, 0.74, 0.14), "#6E0F2E", detail=1, tex="glow")
    ribbon(m, [(0.1, 2.1, 2.3), (0.12, 2.9, 2.34), (0.16, 3.25, 2.16), (0.18, 3.34, 1.8)], [0.4, 0.42, 0.42, 0.26], 0.1, "#FF7F9E")
    for s in (-1, 1):
        m.eye((s * 0.4, 1.95, 3.18), 0.42, look=(s * 0.08, 1, 0.7), iris="#FFB01F")
        m.ball((s * 0.98, 1.3, 2.6), (0.18, 0.42, 0.72), dd, rot=(10, s * -22, 0), tex="skin", c2="#6E1420", soft="ear")
        m.tooth((s * 0.52, 2.5, 2.4), 0.12, 0.42, down=False)
        m.tooth((s * 0.4, 2.86, 2.36), 0.1, 0.34, down=False)
    m.ball((0, 2.92, 2.84), (0.26, 0.2, 0.2), "#3A1430", detail=1)
    for s in (-1, 1):
        for y, n in ((0.75, "Leg"), (-1.6, "LegB")):
            m.piece(n + ("L" if s < 0 else "R"), joint=(s * 0.7, y, 1.0))
            m.ball((s * 0.74, y, 0.72), (0.34, 0.34, 0.5), dog, tex="skin", c2=dd, soft="l")
            m.ball((s * 0.78, y + 0.14, 0.22), (0.36, 0.46, 0.24), dd, tex="skin", c2="#6E1420", soft="l")
    resize(m, 0.86)


def pizza(m, outline, crust, cheese_z=0.1, pep=(), z=0.0):
    """Flat slice in the XY plane: dough below, cheese on top, pepperoni discs, crust tube."""
    m.plate((0, 0, z - 0.07), [(x * 1.04, y * 1.03) for x, y in outline], 0.14, "#E39A45", rot=(-90, 0, 0), tex="skin", c2="#A8551F")
    m.plate((0, 0, z + cheese_z / 2), outline, cheese_z + 0.04, "#FFC82E", rot=(-90, 0, 0), tex="goo", c2="#FF9A1F")
    for x, y, r in pep:
        m.cyl((x, y, z + cheese_z + 0.04), r, 0.12, "#DB3028", sides=8, bevel=0, tex="skin", c2="#8E1426")
    if crust:
        m.tube(*crust, "#D98434", tex="skin", c2="#8A3F18", sides=6)


@S.model(tris=1100)
def Pizzaptor(m):
    m.piece("Body", joint=(0, 0, 1.9))
    i = mark(m)
    body = [(-1.12, -1.1), (1.12, -1.1), (0.92, -0.1), (0.36, 1.9), (0, 2.3), (-0.36, 1.9), (-0.92, -0.1)]
    pizza(m, body, ([(-1.25, -1.05, 0.05), (-0.65, -1.35, 0.16), (0.65, -1.35, 0.16), (1.25, -1.05, 0.05)], [0.24, 0.33, 0.33, 0.24]), pep=((-0.5, -0.62, 0.3), (0.52, -0.5, 0.27), (0.02, 1.28, 0.24)))
    for s in (-1, 1):
        m.eye((s * 0.44, 0.42, 0.42), 0.45, look=(s * 0.12, 1, 0.85), iris="#E8302A", lid="#E8962E", lid_open=0.62, angry=True)
        for y, x in ((1.75, 0.36), (1.3, 0.48), (0.85, 0.6)):
            m.tooth((s * x, y, -0.24), 0.11, 0.34)
        m.plate((s * 0.2, -1.55, 0.2), [(0, 0), (0.42, 0.35), (0.5, 0.95), (0.1, 1.2), (-0.12, 0.6)] if s > 0 else [(0, 0), (-0.42, 0.35), (-0.5, 0.95), (-0.1, 1.2), (0.12, 0.6)], 0.12, "#55C22E", rot=(62, 0, 0), tex="leaf", c2="#1C8A3E")
    m.ball((0, -0.35, -0.42), (0.72, 0.95, 0.42), "#E39A45", tex="skin", c2="#A8551F", detail=1)
    for s in (-1, 1):
        m.cone((s * 0.34, -0.55, -0.78), 0.16, 0.5, "#D98434", rot=(180, 0, 0), sides=5)
    pose(m, i, rot=(-6, 0, 0), move=(0, 0, 2.1))
    m.piece("Jaw", joint=(0, 0.2, 1.85))
    i = mark(m)
    m.plate((0, 0, 0), [(-0.62, 0), (0.62, 0), (0.3, 1.45), (0, 1.75), (-0.3, 1.45)], 0.16, "#E39A45", rot=(-90, 0, 0), tex="skin", c2="#A8551F")
    m.plate((0, 0, 0.09), [(-0.5, 0), (0.5, 0), (0.22, 1.35), (0, 1.55), (-0.22, 1.35)], 0.06, "#A8142E", rot=(-90, 0, 0), tex="glow")
    for s in (-1, 1):
        m.tooth((s * 0.32, 1.25, 0.18), 0.1, 0.28, down=False)
    pose(m, i, rot=(-28, 0, 0), move=(0, 0.2, 1.85))
    for s in (-1, 1):
        m.piece("Wing" + ("L" if s < 0 else "R"), joint=(s * 0.8, -0.2, 2.05))
        i = mark(m)
        pts = [(-0.2, 0.1), (1.3, 0.2), (2.5, -0.25), (2.25, -0.75), (1.95, -1.25), (1.65, -0.95), (1.3, -1.55), (1.0, -1.1), (0.55, -1.45), (-0.2, -1.0)]
        pizza(m, [(s * x, y) for x, y in pts], ([(s * -0.2, 0.12, 0.05), (s * 1.3, 0.32, 0.08), (s * 2.65, -0.3, 0.05)], [0.26, 0.24, 0.16]), pep=((s * 0.72, -0.5, 0.32), (s * 1.62, -0.42, 0.27)))
        pose(m, i, rot=(0, s * -16, 0), move=(s * 0.8, -0.1, 2.05))


@S.model(tris=1100)
def Fizzler(m):
    cup, cd = "#A04CFF", "#5A24C8"
    m.piece("Body", joint=(0, 0, 0.8))
    i = mark(m)
    m.lathe((0, 0, 0.55), [(0.98, 0), (1.48, 2.95)], cup, sides=14, tex="spots", c2="#C79BFF", ts=1.3)
    m.lathe((0, 0, 0.72), [(1.03, 0), (1.09, 0.03), (1.13, 0.26), (1.05, 0.29)], "#FF4F9A", sides=14)
    lid = mark(m)
    m.lathe((0, 0, 2.86), [(1.5, 0), (1.6, 0.08), (1.6, 0.24), (1.45, 0.34)], "#FF4F9A", sides=14, c2="#C21E72")
    for x, y, z, r in ((0, -0.1, 3.3, 0.95), (-0.95, 0.05, 3.2, 0.52), (0.98, -0.1, 3.18, 0.55), (0.0, 0.5, 3.3, 0.5), (-0.45, -0.75, 3.35, 0.55), (0.55, -0.8, 3.2, 0.5), (0.6, 0.8, 3.14, 0.64), (-0.6, 0.8, 3.14, 0.64), (0, 0.98, 3.1, 0.56), (1.3, 0.25, 3.12, 0.42), (-1.3, 0.1, 3.12, 0.42)):
        m.ball((x, y, z), (r, r, r * 0.82), "#FFE9FA", tex="goo", c2="#E3B0FF", soft="foam")
    m.tube([(1.3, 0.3, 3.15), (1.62, 0.45, 2.85), (1.5, 0.45, 2.2)], [0.34, 0.32, 0.2], "#FFE9FA", tex="goo", c2="#E3B0FF", soft="foam")
    m.tube([(-1.3, 0.0, 3.15), (-1.66, 0.05, 2.85), (-1.55, 0.05, 1.95)], [0.34, 0.32, 0.2], "#FFE9FA", tex="goo", c2="#E3B0FF", soft="foam")
    path = [(0.35, -0.35, 3.5), (0.42, -0.4, 3.95), (0.5, -0.45, 4.4), (0.62, -0.5, 4.8), (1.0, -0.5, 5.08), (1.42, -0.48, 5.18), (1.85, -0.45, 5.2)]
    for k in range(6):
        m.tube([path[k], path[k + 1]], 0.23, KETCHUP if k % 2 else "#FFF6EA", sides=7)
    pose(m, lid, move=(0, 0.06, 0.55))
    # brain freeze: one eye bulging, one shrunk, a small round burp mouth with one tooth
    m.eye((0.5, 1.14, 2.68), 0.68, look=(-0.06, 1, 0.55), iris="#F2BE00", size=0.45)
    m.eye((-0.6, 1.2, 2.72), 0.38, look=(-0.12, 1, 0.55), iris="#F2BE00", size=0.7)
    m.ball((-0.12, 1.16, 1.66), (0.34, 0.2, 0.3), "#2E0B52", detail=1, tex="glow")
    m.torus((-0.12, 1.24, 1.66), 0.36, 0.1, "#FF5C9E", rot=(80, 0, 0), sides=10, ring=5)
    m.tooth((-0.12, 1.38, 1.78), 0.16, 0.36)
    pose(m, i, rot=(19, 0, 0), pivot=(0, 0, 0.7))
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.55, 0, 0.9))
        m.tube([(s * 0.52, 0, 1.1), (s * 0.58, 0.05, 0.4)], [0.26, 0.24], cd, sides=7)
        m.box((s * 0.62, 0.15, 0.36), (0.78, 0.92, 0.72), "#A6E8FF", rot=(0, 0, s * -10), bevel=0.12, tex="crystal", c2="#4AA8F5")
    resize(m, 0.86)


def chip(m, rows, thick, bend, color, **kw):
    """Curved tortilla triangle standing in XZ, rows = [(half width, z)], edges curl forward (+Y)."""
    bm = bmesh.new()
    cols = (-1, -0.5, 0, 0.5, 1)
    w0 = max(r[0] for r in rows)
    grid = {}
    for side in (0, 1):
        for i, (w, z) in enumerate(rows):
            for j, c in enumerate(cols):
                grid[side, i, j] = bm.verts.new((w * c, bend * (w * c / w0) ** 2 + (thick / 2 if side else -thick / 2), z))
    n, k = len(rows), len(cols)
    for side in (0, 1):
        for i in range(n - 1):
            for j in range(k - 1):
                bm.faces.new((grid[side, i, j], grid[side, i, j + 1], grid[side, i + 1, j + 1], grid[side, i + 1, j]))
    for i in range(n - 1):
        for j in (0, k - 1):
            bm.faces.new((grid[0, i, j], grid[1, i, j], grid[1, i + 1, j], grid[0, i + 1, j]))
    for j in range(k - 1):
        for i in (0, n - 1):
            bm.faces.new((grid[0, i, j], grid[1, i, j], grid[1, i, j + 1], grid[0, i, j + 1]))
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), kw.pop("rot", (0, 0, 0)), color, **kw)


@S.model(tris=1100)
def Nachomp(m):
    corn, cd, cheese = "#F79A2B", "#C24E12", "#FFD52E"
    m.piece("Body", joint=(0, 0, 0.8))
    i = mark(m)
    chip(m, [(1.5, 0), (1.78, 0.3), (0.62, 2.4), (0.2, 3.05)], 0.34, 0.35, corn, tex="skin", c2=cd)
    m.plate((0, 0.2, 2.1), [(-0.2, 1.0), (0.2, 1.0), (0.66, 0.25), (0.98, -0.35), (0.9, -0.85), (0.72, -0.4), (0.4, -0.05), (0.1, 0.0), (-0.12, -0.12), (-0.5, -0.1), (-0.72, -0.55), (-0.88, -1.0), (-1.02, -0.45), (-0.66, 0.25)], 0.26, cheese, tex="goo", c2="#FFA01F")
    for s in (-1, 1):
        m.eye((s * 0.5, 0.4, 1.5), 0.48, look=(s * -0.4, 1, 0.45), iris="#9A3BE0", size=0.5)
    m.cyl((0.42, 0.42, 2.62), 0.42, 0.16, "#3FAE34", rot=(-90, 0, 0), sides=10, bevel=0)
    m.cyl((0.42, 0.5, 2.62), 0.28, 0.1, "#C9F08A", rot=(-90, 0, 0), sides=8, bevel=0)
    m.ball((0, 0.15, 0.55), (1.2, 0.35, 0.42), MAW, detail=1, tex="glow")
    m.teeth((0, 0.48, 0.72), 1.9, 5, 0.46, bow=-0.15)
    pose(m, i, rot=(20, 0, 0), pivot=(0, 0, 0), move=(0, -0.55, 0.95))
    m.piece("Jaw", joint=(0, -0.6, 1.05))
    i = mark(m)
    chip(m, [(1.4, 0), (1.62, 0.3), (0.58, 1.9), (0.22, 2.35)], 0.3, -0.4, corn, tex="skin", c2=cd)
    pose(m, i, rot=(-82, 0, 0), move=(0, -0.65, 0.85))
    # cheese puddle: round and well inside the chip, so no corner cuts through and it does not look like a pizza slice
    for x, y, z, rx, ry, rz in ((0, 0.2, 1.31, 0.9, 0.7, 0.21), (0.55, -0.12, 1.3, 0.42, 0.36, 0.18), (-0.6, 0.05, 1.31, 0.4, 0.42, 0.18), (0.05, 0.85, 1.35, 0.42, 0.45, 0.18)):
        m.ball((x, y, z), (rx, ry, rz), cheese, tex="goo", c2="#FFA01F", soft="dip")
    m.tube([(0.04, 1.0, 1.42), (0.05, 1.86, 1.22), (0.05, 1.98, 0.5)], [0.27, 0.27, 0.19], cheese, tex="goo", c2="#FFA01F", soft="dip")
    # two overlapping slices, never side by side: a level pair reads as a second set of eyes
    for x, y, z, r, t in ((0.36, 0.2, 1.47, 0.4, (-6, 8, 0)), (-0.1, 0.72, 1.55, 0.31, (-8, -12, 0))):
        k = mark(m)
        m.cyl((0, 0, 0), r, 0.16, "#3FAE34", sides=10, bevel=0)
        m.cyl((0, 0, 0.06), r * 0.66, 0.1, "#C9F08A", sides=8, bevel=0)
        pose(m, k, rot=t, move=(x, y, z))
    for s in (-1, 1):
        m.tooth((s * 0.90, 0.42, 1.50), 0.16, 0.46, down=False)
        m.tooth((s * 0.43, 1.08, 1.43), 0.15, 0.42, down=False)
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.65, -0.55, 0.95))
        m.tube([(s * 0.65, -0.62, 1.1), (s * 0.7, -0.55, 0.3)], [0.26, 0.22], cd, sides=7)
        shoe(m, s * 0.72, -0.4, "#3FAE34", sole="#C9F08A", s=0.92)


@S.model(tris=1100)
def Meatballer(m):
    meat, md, sauce, noodle = "#B85A30", "#6A2416", "#F0301F", "#FFD968"
    m.piece("Body", joint=(0, 0, 1.2))
    i = mark(m)
    for x, y, z, r in ((0, 0, 2.2, 1.35), (0.7, 0.35, 1.7, 0.75), (-0.75, 0.2, 2.0, 0.75), (-0.3, 0.45, 1.5, 0.8), (0.3, -0.6, 2.1, 0.95)):
        m.ball((x, y, z), r, meat, tex="skin", c2=md, soft="b", ts=0.8)
    for x, y, z, rx, ry, rz in ((0, -0.15, 2.85, 1.42, 1.32, 0.72), (-1.15, 0.05, 2.35, 0.42, 0.75, 0.85), (1.15, 0.0, 2.35, 0.42, 0.75, 0.85), (0, -0.95, 2.2, 1.05, 0.55, 0.95), (0, 0.82, 2.98, 0.42, 0.44, 0.32)):
        m.ball((x, y, z), (rx, ry, rz), noodle, tex="shell", c2="#E07A18", soft="n", ts=2.7)
    m.torus((0, -0.1, 3.42), 0.72, 0.2, noodle, rot=(8, 6, 0), sides=11, ring=5, tex="skin", c2="#F0962A")
    for x, y, z, rx, ry, rz in ((0, -0.1, 3.5, 0.66, 0.66, 0.36), (0.35, 0.75, 3.28, 0.32, 0.55, 0.26), (-0.8, -0.3, 3.3, 0.55, 0.3, 0.26)):
        m.ball((x, y, z), (rx, ry, rz), sauce, tex="goo", c2="#B00F2B", soft="s")
    for pts in (
        [(-0.9, 0.5, 3.15), (-1.4, 0.75, 2.75), (-1.35, 0.95, 2.1), (-1.75, 1.0, 1.65)],
        [(1.0, 0.5, 3.1), (1.45, 0.7, 2.6), (1.4, 0.85, 1.9), (1.8, 0.95, 1.5)],
        [(-1.0, -0.4, 3.1), (-1.68, -0.3, 2.5), (-1.55, -0.3, 1.7), (-1.95, -0.2, 1.3)],
        [(1.0, -0.4, 3.1), (1.68, -0.35, 2.45), (1.55, -0.3, 1.75), (1.9, -0.3, 1.25)],
        [(0.1, -0.9, 3.1), (0.15, -1.62, 2.5), (-0.1, -1.55, 1.7), (0.1, -1.85, 1.2)],
    ):
        m.tube(pts, 0.18, noodle, sides=5, curve=False, tex="skin", c2="#F0962A")
    m.plate((-0.1, -0.25, 3.8), [(0, 0), (0.34, 0.3), (0.36, 0.75), (0, 1.1), (-0.36, 0.75), (-0.34, 0.3)], 0.12, "#4FBF2C", rot=(-82, 0, 30), tex="leaf", c2="#1C8A3E")
    for s in (-1, 1):
        m.eye((s * 0.52, 1.1, 2.42), 0.48, look=(s * -0.05, 1, 0.62), iris="#36B03A", lid="#DE9258", lid_open=0.65, sad=True)
    # sulky underbite: the lower lip juts out and two tusks stick up over it
    m.ball((0, 1.2, 1.62), (0.5, 0.2, 0.27), "#3A0A1C", detail=1, tex="glow")
    m.ball((0, 1.18, 1.3), (0.62, 0.34, 0.2), meat, tex="skin", c2=md, soft="b", ts=0.8)
    for s in (-1, 1):
        m.tooth((s * 0.3, 1.42, 1.62), 0.17, 0.5, down=False)
    pose(m, i, rot=(15, 0, 0), pivot=(0, 0, 1.9))
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.55, 0, 1.2))
        m.tube([(s * 0.4, 0, 1.4), (s * 0.62, 0.02, 0.9), (s * 0.74, 0.04, 0.5), (s * 0.78, 0.05, 0.2)], [0.26, 0.2, 0.2, 0.2], noodle, sides=6, curve=False, tex="skin", c2="#F0962A")
        m.ball((s * 0.76, 0.22, 0.2), (0.46, 0.6, 0.34), meat, detail=1, tex="skin", c2=md)


def shell(m, loc, rings, zig, thick, color, inner, n=14, rot=(0, 0, 0), **kw):
    """Broken egg shell: rings = (radius, z) from the closed end to the broken rim, rim points jump by zig."""
    bm = bmesh.new()

    def ring(r, z, z2=0.0, k=0):
        return [bm.verts.new((r * math.cos(2 * math.pi * (i + k) / n), r * math.sin(2 * math.pi * (i + k) / n), z + (z2 * (1 if i % 2 else -1) * (1 + 0.35 * math.sin(i * 1.9))))) for i in range(n)]

    rows = [ring(r, z) for r, z in rings[:-1]] + [ring(*rings[-1], zig)]
    rows += [ring(rings[-1][0] - thick, rings[-1][1], zig), ring(rings[-2][0] - thick, rings[-2][1])]
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    m._add(bm, loc, rot, color, **kw)


@S.model(tris=1100)
def Eggsplode(m):
    egg, spot, yolk, yd = "#F7C6A0", "#C8683A", "#FFAE14", "#FF6A0A"
    m.piece("Body", joint=(0, 0, 0.9))
    i = mark(m)
    shell(m, (0, 0, 0.62), [(0.55, 0), (1.1, 0.24), (1.45, 0.78), (1.5, 1.42)], 0.24, 0.14, egg, "#FFFFFF", tex="spots", c2=spot, ts=1.5)
    m.ball((0, 0.05, 2.5), (1.24, 1.22, 1.42), yolk, tex="goo", c2=yd, soft="y")
    for a, l in ((38, 1.0), (142, 0.7), (-35, 0.8), (-120, 1.0)):
        c, n = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.tube([(c * q, n * q, z) for q, z in ((1.15, 1.95), (1.5, 2.2), (1.68, 1.9), (1.62, 1.9 - l * 0.8))], [0.3, 0.36, 0.33, 0.24], "#FFFFFF", tex="goo", c2="#CFE6FF", soft="w")
    for s in (-1, 1):
        m.eye((s * 0.52, 0.98, 2.98), 0.5, look=(s * 0.05, 1, 0.6), iris="#D9264A")
    m.ball((0, 1.18, 2.26), (0.62, 0.2, 0.34), "#5A1206", detail=1, tex="glow")
    m.teeth((0, 1.36, 2.5), 0.9, 4, 0.32)
    pose(m, i, rot=(8, 0, 0), pivot=(0, 0, 0.8))
    m.piece("Head", joint=(0, -0.3, 3.2))
    i = mark(m)
    shell(m, (0, 0, 0), [(0.35, 1.05), (0.75, 0.82), (1.02, 0.42), (1.12, 0.0)], 0.2, 0.14, egg, "#FFFFFF", tex="spots", c2=spot, ts=1.5)
    pose(m, i, rot=(16, 20, 0), move=(0.2, -0.62, 3.2))
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Leg" + side, joint=(s * 0.55, 0, 1.0))
        m.tube([(s * 0.52, 0, 1.15), (s * 0.62, -0.08, 0.6), (s * 0.62, 0.05, 0.14)], [0.2, 0.17, 0.17], "#FF7A1A", sides=6, curve=False, tex="scales", c2="#C23A0E")
        for a in (-38, 0, 38):
            t = math.radians(90 + a - s * 8)
            m.tube([(s * 0.62, 0.0, 0.16), (s * 0.62 + math.cos(t) * 0.75, math.sin(t) * 0.75, 0.12)], [0.17, 0.09], "#FF7A1A", sides=5, tex="scales", c2="#C23A0E")


# ---------------------------------------------------------------------- elites
def taco_arc(c):
    """Rim height 0..1 along the taco, c = -1..1 front to back. Fuller than a circle: a leaning wall looks pointed otherwise."""
    return (1 - abs(c) ** 3) ** 0.42


def taco_side(m, s, cy, zb, R, H, color, **kw):
    """One curved wall of a taco: wide at the base, rim leaning in, so the golden outside faces the high camera."""
    bm = bmesh.new()
    cols = [-0.97, -0.82, -0.58, -0.3, 0.0, 0.3, 0.58, 0.82, 0.97]
    grid = {}
    for side in (0, 1):
        for i, c in enumerate(cols):
            for j, t in enumerate((0.0, 0.45, 0.8, 1.0)):
                x = 1.95 - 0.8 * t ** 1.4 - 0.55 * c * c * (0.45 + 0.55 * t) + (0.5 if side else 0.0)
                wob = 0.05 * math.sin(i * 2.7) if t == 1.0 else 0
                grid[side, i, j] = bm.verts.new((s * x, cy + R * c, zb + H * taco_arc(c) * t + 0.45 * c ** 4 * (1 - t) + wob))
    n, k = len(cols), 4
    for i in range(n - 1):
        for side in (0, 1):
            for j in range(k - 1):
                bm.faces.new((grid[side, i, j], grid[side, i + 1, j], grid[side, i + 1, j + 1], grid[side, i, j + 1]))
        for j in (0, k - 1):
            bm.faces.new((grid[0, i, j], grid[0, i + 1, j], grid[1, i + 1, j], grid[1, i, j]))
    for i in (0, n - 1):
        for j in range(k - 1):
            bm.faces.new((grid[0, i, j], grid[0, i, j + 1], grid[1, i, j + 1], grid[1, i, j]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    # smooth walls, crisp rim: a flat rim face keeps the two walls from being shaded round like a cushion
    cut = n - 1, 2 * (k - 1) + 2
    for f in m.pieces[m.current]["parts"][-1]["ob"].data.polygons:
        f.use_smooth = f.index < cut[0] * cut[1] and f.index % cut[1] < cut[1] - 2


def taco_lettuce(m, s, cy, zb, R, H, color, **kw):
    """Ruffled lettuce edge peeking over the rim of a taco_side."""
    bm, rows, n = bmesh.new(), [], 12
    for i in range(n + 1):
        c = -0.88 + 1.76 * i / n
        w = 1 if i % 2 else -1
        x, z = 1.12 - 0.55 * c * c, zb + H * taco_arc(c)
        y = cy + R * c
        rows.append([bm.verts.new((s * (x - 0.75), y, z - 0.5)), bm.verts.new((s * (x + 0.12), y, z - 0.35)), bm.verts.new((s * (x + 0.16 + 0.14 * w), y * 1.03, z + 0.4 + 0.16 * w))])
    for a, b in zip(rows, rows[1:]):
        for j in range(3):
            bm.faces.new((a[j], b[j], b[(j + 1) % 3], a[(j + 1) % 3]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)


@S.model(tris=2000)
def Tacosaur(m):
    g, d, belly = "#62D83A", "#1E9A3C", "#E8F77E"
    m.piece("Body", joint=(0, 0, 2.2))
    m.ball((0, -0.2, 3.1), (1.55, 2.3, 1.6), g, tex="scales", c2=d, soft="b", ts=1.4)
    m.ball((0, 0.7, 2.7), (1.3, 1.8, 1.3), belly, tex="scales", c2="#8CCB3A", soft="b")
    m.tube([(0, 1.0, 3.6), (0, 2.1, 4.3), (0, 2.6, 4.6)], [1.3, 0.95, 0.8], g, tex="scales", c2=d, soft="b", ts=1.4)
    for s in (-1, 1):
        m.tube([(s * 1.05, 1.7, 3.1), (s * 1.5, 2.35, 2.75), (s * 1.35, 2.8, 3.02)], [0.36, 0.3, 0.32], g, tex="scales", c2=d, soft="b", ts=1.4)
        for k in (-1, 1):
            m.cone((s * 1.33 + k * 0.13, 2.98, 3.12), 0.11, 0.34, "#FFF3D2", rot=(-65, 0, 0), sides=5, tex="bone")
        taco_side(m, s, -0.65, 2.3, 2.7, 3.0, "#FFC23A", tex="skin", c2="#DB7418", ts=1.3)
        taco_lettuce(m, s, -0.65, 2.3, 2.7, 3.0, "#A8EE38", tex="leaf", c2="#3FC23A")
    m.ball((0, -0.5, 4.75), (1.25, 2.2, 0.7), "#A5502A", tex="skin", c2="#5A2316", soft="beef")
    for x, y, r in ((0.5, 1.05, 0.42), (-0.55, 0.3, 0.46), (0.45, -0.35, 0.5), (-0.4, -0.75, 0.46), (0.55, -1.35, 0.42), (-0.5, -2.05, 0.4)):
        m.ball((x, y, 5.28), (r, r, r * 0.85), "#A5502A", tex="skin", c2="#5A2316", soft="beef")
    # salad spine: tomato slices and lettuce leaves leaning left and right, broad side up so the high camera sees them
    leaf = [(-0.55, 0), (0.55, 0), (0.95, 0.55), (0.72, 0.8), (0.86, 1.15), (0.45, 1.3), (0.2, 1.7), (-0.12, 1.42), (-0.5, 1.55), (-0.62, 1.12), (-0.95, 1.0), (-0.78, 0.55)]
    for x, y, z, k, tip, turn in ((0.15, 0.6, 5.35, 0.85, -52, -58), (-0.15, -0.75, 5.5, 1.05, -44, 66)):
        m.plate((x, y, z), [(a * k, b * k) for a, b in leaf], 0.16, "#A8EE38", rot=(tip, 0, turn), tex="leaf", c2="#3FC23A")
    for x, y, z, r, t in ((-0.28, 0.55, 5.72, 0.84, -30), (0.3, -1.3, 5.75, 0.9, 30)):
        i = mark(m)
        m.cyl((0, 0, 0), r, 0.26, "#F0321F", sides=11, bevel=0.07)
        m.cyl((0, 0, 0), r * 0.7, 0.34, "#FF8A62", sides=8, bevel=0, tex="spots", c2="#FFE9A0", ts=2.5)
        pose(m, i, rot=(-12, t, 0), move=(x, y, z))
    m.piece("Head", joint=(0, 2.3, 4.5))
    m.ball((0, 2.9, 5.0), (1.15, 1.1, 1.0), g, tex="scales", c2=d, soft="h", ts=1.4)
    m.ball((0, 3.85, 4.8), (0.98, 1.15, 0.62), g, tex="scales", c2=d, soft="h", ts=1.4)
    for s in (-1, 1):
        m.ball((s * 0.42, 4.75, 5.2), (0.26, 0.26, 0.2), g, tex="scales", c2=d, soft="h", ts=1.4)
        m.eye((s * 0.68, 3.4, 5.62), 0.65, look=(s * 0.12, 1, 0.7), iris="#FFB01F", slit=True, size=0.7)
        for x, y in ((0.82, 4.35), (0.88, 3.75), (0.52, 4.78)):
            m.tooth((s * x, y, 4.32), 0.17, 0.5)
    m.tube([(0, 4.4, 5.1), (0, 4.42, 5.65), (0, 4.15, 6.25), (0, 3.7, 6.7)], [0.36, 0.32, 0.2, 0.0], "#F0321F", sides=7, c2="#A8123A")
    m.cyl((0, 4.42, 5.3), 0.46, 0.2, "#B4F03C", rot=(-10, 0, 0), sides=7, bevel=0)
    m.piece("Jaw", joint=(0, 2.7, 4.3))
    i = mark(m)
    m.ball((0, 3.7, 4.0), (0.88, 1.25, 0.34), g, tex="scales", c2=d, soft="j")
    m.ball((0, 3.6, 3.86), (0.7, 1.1, 0.28), belly, tex="scales", c2="#8CCB3A", soft="j")
    m.ball((0, 3.72, 4.18), (0.72, 1.08, 0.2), "#A3143A", detail=1, tex="glow")
    m.ball((0, 4.0, 4.32), (0.4, 0.75, 0.16), "#FF6B8A", detail=1)
    for s in (-1, 1):
        for x, y in ((0.7, 4.3), (0.76, 3.75), (0.34, 4.72)):
            m.tooth((s * x, y, 4.38), 0.14, 0.4, down=False)
    pose(m, i, rot=(-16, 0, 0), pivot=(0, 2.7, 4.3))
    m.piece("Tail", joint=(0, -2.0, 3.0))
    m.tube([(0, -1.6, 3.1), (0, -2.7, 2.7), (0.1, -3.6, 2.7), (0.3, -4.2, 3.3), (0.4, -4.45, 4.0)], [1.15, 0.85, 0.55, 0.32, 0.12], g, tex="scales", c2=d, soft="t", ts=1.4)
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 1.2, -0.3, 2.3))
        m.ball((s * 1.3, -0.35, 1.9), (0.72, 1.05, 1.1), g, tex="scales", c2=d, soft="l", ts=1.4)
        m.tube([(s * 1.4, -0.4, 1.3), (s * 1.45, 0.0, 0.5)], [0.6, 0.5], g, tex="scales", c2=d, soft="l", ts=1.4)
        m.ball((s * 1.45, 0.4, 0.38), (0.7, 1.05, 0.42), g, tex="scales", c2=d, soft="l", ts=1.4)
        for k in (-1, 0, 1):
            m.cone((s * 1.45 + k * 0.42, 1.38 - abs(k) * 0.14, 0.26), 0.19, 0.5, "#FFF3D2", rot=(-90, 0, 0), sides=5, tex="bone")


@S.model(tris=2000)
def Ramenace(m):
    blue, noodle, nd = "#2F6BF0", "#FFD864", "#F08A1E"
    m.piece("Body", joint=(0, 0, 1.6))
    m.lathe((0, 0, 1.0), [(1.35, 0), (1.45, 0.45)], "#FFF6EA", sides=16)
    m.lathe((0, 0, 1.4), [(1.3, 0), (2.1, 0.45), (2.68, 1.15), (2.92, 1.9)], blue, sides=18, tex="spots", c2="#FFFFFF", ts=1.25)
    m.lathe((0, 0, 3.2), [(2.94, 0), (3.12, 0.12), (3.12, 0.36), (2.96, 0.46), (2.7, 0.46), (2.65, 0.1)], "#F0322A", sides=18)
    m.cyl((0, 0, 3.4), 2.72, 0.2, "#F78A1E", sides=16, bevel=0, tex="goo", c2="#D9480F")
    for a, l in ((52, 1.5), (118, 1.0), (-20, 1.2), (200, 1.6)):
        t = math.radians(a)
        c, n = math.cos(t), math.sin(t)
        m.tube([(c * q, n * q, z) for q, z in ((2.6, 3.45), (3.0, 3.78), (3.22, 3.45), (3.12, 3.4 - l))], [0.3, 0.36, 0.36, 0.26], "#F78A1E", tex="goo", c2="#D9480F", soft="broth")
    arc_teeth(m, (0, 0, 3.86), 2.72, (58, 74, 90, 106, 122), 0.3, 0.75, down=False)
    m.piece("Head", joint=(0, -0.4, 3.6))
    m.ball((0, -0.35, 4.55), (2.25, 1.95, 1.35), noodle, tex="shell", c2=nd, soft="n", ts=1.6)
    m.ball((0, 0.5, 4.75), (1.95, 1.65, 0.95), noodle, tex="shell", c2=nd, soft="n", ts=1.6)
    m.ball((0, -0.4, 3.7), (2.3, 2.2, 0.6), noodle, tex="shell", c2=nd, soft="n", ts=1.6)
    m.torus((0, -0.5, 5.55), 1.15, 0.27, noodle, rot=(10, -6, 0), sides=14, ring=5, tex="skin", c2=nd)
    m.ball((0, 1.75, 4.12), (1.5, 0.62, 0.52), "#5A0F1E", detail=1, tex="glow")
    m.teeth((0, 2.42, 4.4), 2.1, 5, 0.6, bow=0.35)
    for pts in ([(-1.0, 1.3, 5.3), (-1.95, 1.5, 4.9), (-2.35, 1.65, 4.2), (-2.75, 2.0, 3.7)], [(1.0, 1.3, 5.3), (1.95, 1.5, 4.9), (2.35, 1.65, 4.2), (2.7, 2.1, 3.6)], [(1.2, -0.8, 5.3), (2.3, -0.9, 4.7), (2.75, -1.0, 3.9), (3.4, -1.1, 3.2)], [(-1.2, -0.8, 5.3), (-2.3, -0.9, 4.7), (-2.75, -1.0, 3.9), (-3.4, -1.1, 3.2)]):
        m.tube(pts, 0.28, noodle, sides=5, curve=False, tex="skin", c2=nd)
    for s in (-1, 1):
        d = Vector((s * 0.1, 1, 0.85)).normalized()
        c = Vector((s * 0.95, 1.4, 5.45))
        i = mark(m)
        m.lathe((0, 0, 0), [(0, -0.4), (0.7, -0.26), (0.94, 0), (0.78, 0.24), (0, 0.34)], "#FFFFFF", sides=12, c2="#CFE0F5")
        pose(m, i, rot=aim(d), move=tuple(c))
        m.eye(tuple(c + d * 0.2), 0.6, look=tuple(d), white="#FFB31F", iris="#E8541A", size=0.6)
        stick(m, (s * 0.7, -0.9, 5.0), (s * 2.5, -2.3, 8.0), 0.36, "#C4202E", tex="plain")
        stick(m, (s * 2.32, -2.16, 7.7), (s * 2.62, -2.39, 8.2), 0.42, "#FFC93C")
    m.box((0, -1.55, 6.3), (2.3, 0.2, 2.5), "#2F8A55", rot=(12, 0, 0), bevel=0.05, tex="cloth", c2="#145A46")
    for q, h, c in ((0.85, 0.34, "#FFFFFF"), (0.58, 0.44, "#FF5C93"), (0.27, 0.54, "#FFFFFF")):
        m.cyl((0, 0.42, 6.1), q, h, c, rot=(-38, 0, 0), sides=11, bevel=0)
    for x, y, z in ((-1.55, 0.2, 5.55), (1.6, 0.0, 5.5), (1.2, -1.0, 5.85), (-1.1, -0.9, 5.85)):
        m.cyl((x, y, z), 0.32, 0.3, "#5FD03A", rot=(x * -12, x * 22, 0), sides=7, bevel=0)
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Arm" + side, joint=(s * 2.5, 0.2, 3.7))
        for k, (dx, dy, dz) in enumerate(((0, 0, 0), (0.1, -0.42, 0.18), (0.25, 0.1, 0.42))):
            m.tube([(s * 2.3, 0.2 + dy, 3.6 + dz), (s * (3.5 + dx), 0.5 + dy, 3.9 + dz), (s * (4.3 + dx), 1.4 + dy, 3.0 + dz * 0.6), (s * (4.1 + dx * 0.5), 2.6 + dy * 0.5, 2.7 + dz * 0.5), (s * (3.5 + dx * 1.6), 3.1 + dy * 0.6 + k * 0.1, 3.4 + dz)], [0.36, 0.36, 0.32, 0.28, 0.15], noodle, sides=5, tex="skin", c2=nd)
        m.piece("Leg" + side, joint=(s * 0.9, 0, 1.5))
        for a in (60, -5, -70):
            t = math.radians(a)
            c, n = math.cos(t) * s, math.sin(t)
            m.tube([(s * 0.8, 0, 1.6), (s * 0.95 + c * 0.7, n * 0.8, 1.05), (s * 1.0 + c * 1.25, n * 1.4, 0.34), (s * 1.0 + c * 2.0, n * 2.1, 0.3)], [0.4, 0.38, 0.34, 0.17], noodle, sides=5, curve=False, tex="skin", c2=nd)


# ---------------------------------------------------------------------- boss
def flames(m, profile, n, color, off=0.07, start=0, arc=360, **kw):
    """Hot-rod flame licks hugging a round body. profile(t) -> (radius, z), t 0..1 from the base to the longest tip."""
    bm = bmesh.new()
    steps = (0.0, 0.34, 0.67, 1.0)
    full = arc == 360
    count = n if full else n + 1
    cols = []
    for i in range(count):
        a = math.radians(start + arc * i / n)
        reach = 0.16 if i % 2 == 0 else (1.0 if i % 4 == 1 else 0.6)
        col = []
        for q in steps:
            r, z = profile(q * reach)
            sway = 0.09 * q * reach * (1 if i % 2 else 0)
            col.append([bm.verts.new(((r + o) * math.cos(a + sway), (r + o) * math.sin(a + sway), z)) for o in (off, -0.12)])
        cols.append(col)
    for i in range(n):
        a, b = cols[i], cols[(i + 1) % count]
        for j in range(3):
            for side in (0, 1):
                bm.faces.new((a[j][side], b[j][side], b[j + 1][side], a[j + 1][side]))
        for j in (0, 3):
            bm.faces.new((a[j][0], b[j][0], b[j][1], a[j][1]))
    if not full:
        for c in (cols[0], cols[-1]):
            for j in range(3):
                bm.faces.new((c[j][0], c[j + 1][0], c[j + 1][1], c[j][1]))
    m._add(bm, kw.pop("loc", (0, 0, 0)), (0, 0, 0), color, **kw)


def hoop(m, loc, profile, sides, color, **kw):
    """Open ring: a closed (radius, z) outline spun around Z, no caps."""
    bm = bmesh.new()
    rows = [[bm.verts.new((r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), z)) for i in range(sides)] for r, z in profile]
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((a[i], a[j], b[j], b[i]))
    m._add(bm, loc, (0, 0, 0), color, **kw)


def wheel(m, x, y, r, w):
    m.lathe((x, y, r), [(r * 0.62, -w / 2), (r * 0.92, -w / 2), (r, -w * 0.3), (r, w * 0.3), (r * 0.92, w / 2), (r * 0.62, w / 2)], "#5B5484", rot=(0, 90, 0), sides=14, c2="#38325E", tex="skin")
    # the kit removes faces that only the floor sees, these blocks keep the tyre whole from the front
    for q, z in ((0.27, 0.0), (0.47, 0.09)):
        m.box((x, y, r * (z + 0.2)), (w * 0.9, r * q * 2, r * 0.4), "#5B5484", bevel=0, c2="#38325E", tex="skin")
    m.cyl((x, y, r), r * 0.68, w * 1.12, MUSTARD, rot=(0, 90, 0), sides=10, bevel=0.1, tex="metal", c2="#F08A1A")
    m.cyl((x, y, r), r * 0.26, w * 1.4, KETCHUP, rot=(0, 90, 0), sides=8, bevel=0.08)


@S.model(tris=5500, res=1024)
def Grillgantua(m):
    red, rd, steel, sd = "#F0332B", "#A8123A", "#AEB9DC", "#6B74A6"
    R, Z = 4.3, 8.2

    def bowl(t):
        a = math.radians(90 * t)
        return R * math.cos(a) ** 0.85, Z - 3.9 * math.sin(a)

    def dome(t):
        a = math.radians(90 * t)
        return (R + 0.1) * math.cos(a) ** 0.85, 0.35 + 3.5 * math.sin(a)

    # ---- kettle, coals and dinner
    m.piece("Body", joint=(0, 0, 5))
    m.lathe((0, 0, 0), [bowl(t) for t in (0.86, 0.68, 0.5, 0.32, 0.15, 0.0)] + [(3.9, Z), (3.8, Z - 0.7)], red, sides=24, tex="metal", c2=rd)
    flames(m, lambda t: bowl(0.03 + t * 0.5), 24, "#FFC02A", tex="skin", c2="#FF6A12")
    hoop(m, (0, 0, Z), [(R - 0.1, -0.22), (R + 0.3, 0), (R - 0.1, 0.22), (R - 0.5, 0.0)], 24, steel, tex="metal", c2=sd)
    m.cyl((0, 0, Z - 0.75), 3.85, 0.3, "#FF7A12", sides=20, bevel=0, tex="glow")
    for k, (x, y, q) in enumerate(((-2.7, 1.2, 0.8), (-1.5, 2.5, 0.85), (0.1, 3.0, 0.75), (1.6, 2.4, 0.85), (2.8, 1.1, 0.75), (-1.3, 0.9, 0.85), (0.3, 1.5, 0.8), (1.6, 0.5, 0.85), (-0.2, 0.1, 0.8), (-2.6, -0.5, 0.8), (2.7, -0.6, 0.8))):
        m.ball((x, y, Z - 0.55), (q, q * 0.9, 0.55), "#3B0F24", rot=(0, 0, k * 47), detail=1, tex="lava", c2="#FF5A0A", smooth=False, ts=1.15)
    for k in range(-3, 4):
        x = k * 1.08
        y = math.sqrt(3.95**2 - x * x)
        m.tube([(x, -y, Z + 0.05), (x, y, Z + 0.05)], 0.13, steel, sides=5, tex="metal", c2=sd)
    m.tube([(-3.7, 1.3, Z + 0.05), (3.7, 1.3, Z + 0.05)], 0.12, steel, sides=5, tex="metal", c2=sd)
    for x, y, a in ((-0.15, 2.75, 7), (0.75, 1.3, -9)):
        i = mark(m)
        m.tube([(0, -1.75, 0.1), (0, -1.45, 0.0), (0, -0.6, -0.04), (0, 0.6, -0.04), (0, 1.45, 0.0), (0, 1.75, 0.1)], [0.2, 0.52, 0.58, 0.58, 0.52, 0.2], "#E0602E", sides=9, curve=False, tex="stripes", c2="#7A2012", ts=3.0)
        pose(m, i, rot=(0, 0, a + 90), move=(x, y, Z + 0.62))
    m.cyl((-2.35, 0.75, Z + 0.42), 1.0, 0.5, "#9A4A26", sides=12, bevel=0.14, tex="skin", c2="#4F1F14", ts=1.5)
    # grate grin: a fence of steel tines along the front rim
    for a in range(24, 157, 12):
        t = math.radians(a)
        c, n = math.cos(t), math.sin(t)
        h = 1.5 + 0.45 * n
        m.lathe((c * 4.2, n * 4.2, Z), [(0.3, 0), (0.3, h * 0.55), (0, h)], "#E4EAFF", rot=aim((c * 0.16, n * 0.16, 1)), sides=6, tex="metal", c2=sd)
    m.lathe((0, 0, 3.9), [(1.2, 0), (2.3, 0.3), (2.3, 0.75), (1.6, 0.95)], steel, sides=16, tex="metal", c2=sd)

    # ---- lid: the upper jaw, hinged at the back
    m.piece("Head", joint=(0, -4.2, Z + 0.3))
    i = mark(m)
    m.lathe((0, 0, 0), [dome(t) for t in (0.0, 0.16, 0.33, 0.5, 0.68, 0.86)] + [(0.0, dome(1.0)[1])], red, sides=24, tex="metal", c2=rd)
    flames(m, lambda t: dome(0.02 + t * 0.52), 24, "#FFC02A", start=7.5, tex="skin", c2="#FF6A12")
    m.lathe((0, 0, 0.2), [(R - 0.4, -0.12), (R + 0.3, -0.16), (R + 0.34, 0.14), (R, 0.26)], steel, sides=24, tex="metal", c2=sd)
    m.cyl((0, 0, 0.14), R - 0.3, 0.24, "#8E1230", sides=20, bevel=0, tex="glow")
    arc_teeth(m, (0, 0, -0.3), R - 0.12, (28, 45, 62, 79, 101, 118, 135, 152), 0.42, 1.15, color="#FFF6E0")
    for s in (-1, 1):
        m.eye((s * 1.5, 2.75, 2.35), 1.2, look=(s * 0.08, 1, 0.42), iris="#FF8A12", lid=rd, lid_open=0.62, angry=True, size=0.66)
        # smoke-stack horns
        p = [(s * 2.7, -0.5, 2.2), (s * 4.0, -0.7, 2.9), (s * 4.75, -0.8, 4.2), (s * 4.95, -0.6, 5.6)]
        m.tube(p, [0.78, 0.74, 0.66, 0.6], steel, sides=10, tex="metal", c2=sd)
        i2 = mark(m)
        m.cyl((0, 0, 0), 0.86, 0.5, KETCHUP, sides=10, bevel=0.1, tex="metal", c2=rd)
        m.cyl((0, 0, 0.2), 0.6, 0.24, "#FFC02A", sides=10, bevel=0, tex="glow")
        m.lathe((0, 0, 0.25), [(0.55, 0), (0.68, 0.35), (0.42, 0.95), (0.0, 1.75)], "#FF7A12", sides=7, tex="glow")
        m.lathe((0.25, 0.25, 0.25), [(0.34, 0), (0.4, 0.3), (0.0, 1.05)], "#FFD52E", sides=6, tex="glow")
        pose(m, i2, rot=(0, s * 10, 0), move=(s * 5.0, -0.55, 5.6))
    n = Vector((0, 0.72, 0.7)).normalized()
    i2 = mark(m)
    m.cyl((0, 0, 0), 0.72, 0.4, steel, sides=14, bevel=0.1, tex="metal", c2=sd)
    m.cyl((0, 0, 0.06), 0.55, 0.4, "#FFFFFF", sides=12, bevel=0)
    m.box((0.08, 0.1, 0.2), (0.14, 0.7, 0.2), KETCHUP, rot=(0, 0, -38), bevel=0)
    pose(m, i2, rot=aim(n), move=(0, 2.3, 3.35))
    m.tube([(-1.3, -0.3, 3.6), (-1.1, -0.35, 4.55), (1.1, -0.35, 4.55), (1.3, -0.3, 3.6)], 0.24, steel, sides=6, curve=False, tex="metal", c2=sd)
    m.cyl((0, -0.35, 4.55), 0.42, 1.9, "#C9753A", rot=(0, 90, 0), sides=9, bevel=0.1, tex="wood", c2="#7A3416")
    for x in (-1.3, 1.3):
        m.box((x, -4.15, 0.1), (0.8, 0.8, 0.9), steel, bevel=0.12, tex="metal", c2=sd)
    pose(m, i, rot=(36, 0, 0), pivot=(0, -4.2, 0.0), move=(0, 0, Z + 0.35))

    # ---- arms: tongs on the left, spatula on the right
    for s in (-1, 1):
        m.piece("Arm" + ("L" if s < 0 else "R"), joint=(s * 4.0, 0.3, 6.9))
        m.ball((s * 4.3, 0.3, 6.9), 1.05, steel, detail=1, tex="metal", c2=sd)
        m.tube([(s * 4.3, 0.3, 6.9), (s * 6.2, 0.4, 6.0), (s * 7.0, 1.4, 5.6)], 0.5, steel, sides=8, curve=False, tex="metal", c2=sd)
        m.ball((s * 7.0, 1.4, 5.6), 0.82, KETCHUP, detail=1, tex="metal", c2=rd)
        m.tube([(s * 7.0, 1.4, 5.6), (s * 7.3, 3.7, 6.7)], [0.62, 0.7], "#C9753A", sides=8, tex="wood", c2="#7A3416")
    m.piece("ArmR")
    i = mark(m)
    m.box((0, 0.6, 0), (0.6, 1.8, 0.3), steel, bevel=0.08, tex="metal", c2=sd)
    m.box((0, 1.75, 0), (3.3, 0.8, 0.3), steel, bevel=0.1, tex="metal", c2=sd)
    m.box((0, 4.75, 0), (3.6, 1.0, 0.3), steel, bevel=0.1, tex="metal", c2=sd)
    for x in (-1.45, -0.72, 0, 0.72, 1.45):
        m.box((x, 3.2, 0), (0.42, 2.6, 0.28), steel, bevel=0, tex="metal", c2=sd)
    pose(m, i, rot=(28, 0, -8), move=(7.35, 3.8, 6.75))
    m.piece("ArmL")
    for k in (-1, 1):
        i = mark(m)
        m.tube([(0, 0, 0), (k * 0.95, 1.3, 0), (k * 1.0, 2.7, 0), (k * 0.62, 3.6, 0)], [0.4, 0.38, 0.36, 0.34], steel, sides=6, tex="metal", c2=sd)
        m.plate((k * 0.55, 4.1, 0), [(-0.3 * k, -0.9), (0.55 * k, -0.7), (0.75 * k, 0.1), (0.45 * k, 1.0), (-0.1 * k, 1.35), (-0.3 * k, 0.95), (-0.12 * k, 0.62), (-0.32 * k, 0.3), (-0.12 * k, -0.02), (-0.32 * k, -0.35)], 1.0, steel, rot=(-90, 0, 0), bevel=0.08, tex="metal", c2=sd)
        pose(m, i, rot=(24, 0, 10), move=(-7.35, 3.7, 6.7))

    # ---- wheeled legs and the gas-tank tail
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Leg" + side, joint=(s * 1.7, 0.9, 4.6))
        m.tube([(s * 1.5, 0.7, 5.0), (s * 2.9, 1.9, 3.6), (s * 2.9, 2.3, 1.7)], [0.78, 0.7, 0.62], steel, sides=8, curve=False, tex="metal", c2=sd)
        m.ball((s * 2.9, 1.95, 3.55), 0.95, KETCHUP, detail=1, tex="metal", c2=rd)
        wheel(m, s * 3.1, 2.5, 1.65, 1.3)
        m.piece("LegB" + side, joint=(s * 1.5, -1.1, 4.6))
        m.tube([(s * 1.4, -0.9, 5.0), (s * 2.6, -2.2, 3.3), (s * 2.6, -2.5, 1.4)], [0.72, 0.62, 0.55], steel, sides=8, curve=False, tex="metal", c2=sd)
        wheel(m, s * 2.8, -2.6, 1.35, 1.1)
    m.piece("Tail", joint=(0, -3.3, 6.0))
    m.tube([(0, -3.0, 6.2), (0, -4.6, 6.4), (0.3, -5.9, 5.4), (0.2, -6.4, 4.2)], 0.36, "#5B5484", sides=7, tex="skin", c2="#38325E")
    m.lathe((0.2, -6.4, 0.9), [(0.8, 0), (1.35, 0.35), (1.45, 1.0), (1.45, 2.0), (1.2, 2.6), (0.6, 2.95), (0.5, 3.4)], "#FFC02A", sides=14, tex="metal", c2="#F0801A")
    m.lathe((0.2, -6.4, 2.0), [(1.4, 0), (1.52, 0.06), (1.52, 0.56), (1.4, 0.62)], KETCHUP, sides=14)


S.run()
