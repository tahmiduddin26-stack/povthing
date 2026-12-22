"""Molten Keep: basalt, lava cracks, iron and fire. The world floor is dark charcoal, so nothing here is
dark without a hot crack, a flame or bright trim on it, and the set walks round the wheel:
crimson, fire orange, violet, blue, gold, lilac + steel, wax cream, coal + ember, basalt, steel, worm."""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Euler, Matrix, Vector

import kit

S = kit.Set("molten")

YEL, ORA, RED = "#FFEC6E", "#FF9A1F", "#F0431C"  # fire, inside to outside
GOLD, GOLD2 = "#FFC52E", "#C4561A"
MAW = "#3A0F33"
CAM = Vector((-0.26, 0.48, 0.84))  # from a monster towards the game camera
ROCK, ROCK2 = "#6B5672", "#FF8A1A"  # basalt and the lava in its cracks


# ---------------------------------------------------------------------- helpers
def aim(d):
    """Euler degrees that point a shape's +Z along d."""
    return tuple(math.degrees(a) for a in Vector(d).to_track_quat("Z", "Y").to_euler())


def axes(y, z):
    """Euler degrees that point a shape's +Z along z and turn its +Y as far towards y as that allows."""
    z = Vector(z).normalized()
    y = (Vector(y) - z * z.dot(Vector(y))).normalized()
    return tuple(math.degrees(a) for a in Matrix((y.cross(z), y, z)).transposed().to_euler())


def bend(m, pts, radii, color, sides=6, steps=1, flat=1.0, side=(1, 0, 0), **kw):
    """Tube that never twists (the frame is carried along the path). steps = rings per span,
    flat squashes it across the path, side = which way its wide axis starts."""
    P, R = [Vector(p) for p in pts], list(radii) if hasattr(radii, "__len__") else [radii] * len(pts)
    if steps > 1:
        q, w = [], []
        for i in range(len(P) - 1):
            a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
            for k in range(steps):
                t = k / steps
                q.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3))
                w.append(R[i] + (R[i + 1] - R[i]) * t)
        P, R = q + [P[-1]], w + [R[-1]]
    bm, rings, x = bmesh.new(), [], Vector(side)
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        x = x - d * x.dot(d)
        x = x.normalized() if x.length > 1e-3 else d.orthogonal().normalized()
        y = d.cross(x)
        if R[i] < 0.03 and rings:
            rings.append([bm.verts.new(p)])
        else:
            rings.append([bm.verts.new(p + (x * math.cos(2 * math.pi * (j + 0.5) / sides) + y * flat * math.sin(2 * math.pi * (j + 0.5) / sides)) * R[i]) for j in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for j in range(sides):
            q = list(dict.fromkeys([a[j % len(a)], a[(j + 1) % sides % len(a)], b[(j + 1) % sides % len(b)], b[j % len(b)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    for r in (rings[0], rings[-1]):
        if len(r) > 2:
            bm.faces.new(r)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def lick(m, p, d, h, r, color, tip=(0, 0, 0), sides=6, **kw):
    """One hard flame tongue: fat foot at p, runs along d, the point bends by tip."""
    kw.setdefault("tex", "glow")
    p, d, t = Vector(p), Vector(d).normalized(), Vector(tip)
    pts = [p, p + d * h * 0.3 + t * 0.1, p + d * h * 0.65 + t * 0.45, p + d * h + t]
    return bend(m, pts, [r * 0.75, r, r * 0.55, 0], color, sides, **kw)


def blaze(m, p, h, r, lean=(0, 0), wide=(1, 0), n=3, tex="glow"):
    """A crisp flame on p: red tongues behind, orange in the middle, yellow heart in front.
    wide = direction the side tongues fan out along, n = 1, 2 or 3 tongues."""
    p, w = Vector(p), Vector((wide[0], wide[1], 0))
    up = Vector((lean[0], lean[1], 1))
    front = Vector((0, 1, 0)) * r
    lick(m, p, up, h, r, ORA, tip=w * r * 0.5, tex=tex)
    if n > 1:
        lick(m, p - w * r * 0.55, up - w * 0.42, h * 0.72, r * 0.72, RED, tip=-w * r * 0.1 + Vector((0, 0, h * 0.12)), sides=5, tex=tex)
    if n > 2:
        lick(m, p + w * r * 0.6, up + w * 0.5, h * 0.6, r * 0.66, RED, tip=w * r * 0.1 + Vector((0, 0, h * 0.12)), sides=5, tex=tex)
    lick(m, p + front * 0.5 + Vector((0, 0, -r * 0.1)), up, h * 0.76, r * 0.8, YEL, tip=w * r * 0.45, tex=tex)


def tilt(m, start, pivot, rot, grow=1.0):
    """Rotate (and scale) every shape added to this piece since index start, eyes included."""
    p = Vector(pivot)
    R = Euler([math.radians(a) for a in rot]).to_matrix()
    M = Matrix.Translation(p) @ R.to_4x4() @ Matrix.Scale(grow, 4) @ Matrix.Translation(-p)
    for q in m.pieces[m.current]["parts"][start:]:
        q["ob"].data.transform(M)
        if q["eye"]:
            q["eye"]["c"], q["eye"]["d"] = M @ q["eye"]["c"], (R @ q["eye"]["d"]).normalized()


def maw(m, loc, r, color, up=20, sides=12):
    """Domed ellipse for mouths and tongues: rounder outline than a ball for a third of the triangles.
    r = (half width, depth, half height), up = degrees it leans back to look up."""
    bm, rings = bmesh.new(), []
    for k, y in ((0.94, -0.6), (1.0, 0.0), (0.72, 0.7)):
        rings.append([bm.verts.new((r[0] * k * math.cos(2 * math.pi * i / sides), r[1] * y, r[2] * k * math.sin(2 * math.pi * i / sides))) for i in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
    bm.faces.new(rings[0])
    top = bm.verts.new((0, r[1], 0))
    for i in range(sides):
        bm.faces.new((rings[-1][i], rings[-1][(i + 1) % sides], top))
    return m._add(bm, loc, (up, 0, 0), color, tex="glow")


def count(m):
    return len(m.pieces[m.current]["parts"])


def floor(m):
    """Nothing hangs below Z = 0: flatten whatever would (call it last)."""
    for p in m.pieces.values():
        for q in p["parts"]:
            for v in q["ob"].data.vertices:
                v.co.z = max(v.co.z, 0.0)


def slab(m, loc, size, color, rot=(0, 0, 0), seed=1, taper=1.0, rough=0.1, bevel=0.2, **kw):
    """Chiselled rock: a bevelled box with knocked corners."""
    rnd = random.Random(seed)
    tx, ty = taper if hasattr(taper, "__len__") else (taper, taper)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        if v.co.z > 0:
            v.co.x *= tx
            v.co.y *= ty
        v.co = Vector((v.co[i] + rnd.uniform(-rough, rough)) * size[i] for i in range(3))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(size) * bevel, segments=1, affect="EDGES", profile=0.5)
    kw.setdefault("tex", "lava")
    kw.setdefault("c2", ROCK2)
    kw.setdefault("ts", 0.62)
    return m._add(bm, loc, rot, color, smooth=False, **kw)


# ---------------------------------------------------------------------- regulars
@S.model(tris=1100)
def CinderImp(m):
    c, d = "#F0303F", "#9A1257"
    m.piece("Body", joint=(0, 0, 0.6))
    m.ball((0, 0, 1.5), (1.02, 0.9, 0.95), c, tex="skin", c2=d, soft="b")
    m.ball((0, 0.36, 1.05), (0.68, 0.58, 0.58), "#FFB06A", c2="#F0662E", soft="b", tex="skin")
    for s in (-1, 1):
        m.tube([(s * 0.8, 0, 1.75), (s * 1.35, -0.12, 1.95), (s * 1.95, -0.3, 2.35)], [0.34, 0.26, 0.05], c, tex="skin", c2=d, soft="b")
        bend(m, [(s * 0.5, 0.1, 2.15), (s * 1.0, 0.0, 2.6), (s * 1.12, 0.1, 3.15), (s * 0.75, 0.35, 3.7)], [0.36, 0.33, 0.22, 0.0], GOLD, steps=2, tex="shell", c2=GOLD2)
        m.eye((s * 0.42, 0.74, 1.95), 0.42, iris="#FFB31A", lid=d, angry=True)
        m.tube([(s * 0.85, 0.1, 1.35), (s * 1.35, 0.45, 1.2), (s * 1.42, 0.85, 1.55)], [0.24, 0.2, 0.26], c, tex="skin", c2=d, soft="b")
        for k in (-1, 0, 1):
            m.cone((s * 1.42 + k * 0.17, 1.0, 1.86 - abs(k) * 0.06), 0.09, 0.34, GOLD, rot=(-25, k * 18, 0), sides=5, tex="bone")
    m.ball((0, 0.84, 1.32), (0.6, 0.2, 0.25), MAW, detail=1, tex="glow")
    m.teeth((0, 1.0, 1.47), 0.95, 4, 0.26, bow=0.12)
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Leg" + side, joint=(s * 0.45, 0, 0.75))
        m.ball((s * 0.46, 0, 0.65), (0.34, 0.34, 0.42), c, tex="skin", c2=d, soft="l")
        m.ball((s * 0.52, 0.24, 0.22), (0.4, 0.52, 0.25), d, tex="skin", c2="#5E0B45", soft="l")
    m.piece("Tail", joint=(0, -0.7, 0.95))
    m.tube([(0, -0.5, 0.95), (-0.35, -1.25, 0.7), (-1.0, -1.65, 1.05), (-1.1, -1.65, 1.75)], [0.24, 0.2, 0.17, 0.16], c, tex="skin", c2=d, soft="t")
    blaze(m, (-1.1, -1.65, 1.6), 1.9, 0.5, lean=(-0.1, -0.1))


@S.model(tris=1100)
def Scorchpup(m):
    c, d = "#F2582A", "#A0183F"
    m.piece("Body", joint=(0, 0, 0.9))
    m.ball((0, -0.6, 1.2), (0.78, 1.0, 0.7), c, tex="fur", c2=d, soft="b")
    m.ball((0, 0.2, 1.2), (0.76, 0.55, 0.6), "#FF9A4A", tex="fur", c2=c, soft="b")
    head = (0, 0.7, 2.0)
    m.ball(head, (0.98, 0.85, 0.88), c, tex="fur", c2=d, soft="b")
    m.ball((0, 1.42, 1.78), (0.52, 0.44, 0.34), "#FFE3B5", c2="#FFB46A", tex="fur", soft="b")
    m.ball((0, 1.84, 1.98), (0.22, 0.17, 0.16), "#4A1440", detail=1, tex="glow")
    m.ball((0, 1.5, 1.5), (0.36, 0.3, 0.18), MAW, detail=1, tex="glow")
    m.box((0.05, 1.82, 1.42), (0.3, 0.62, 0.12), "#FF6E9C", rot=(-18, 0, 0), bevel=0.05, smooth=True)
    for s in (-1, 1):
        m.eye((s * 0.43, 1.22, 2.38), 0.38, iris="#FFB31A", lid=c, lid_open=0.75, sad=True)
        m.tooth((s * 0.3, 1.72, 1.55), 0.09, 0.28)
        bend(m, [(s * 0.6, 0.7, 2.55), (s * 0.95, 0.8, 3.15), (s * 1.35, 1.0, 3.0), (s * 1.6, 1.15, 2.6)], [0.3, 0.34, 0.24, 0.04], "#7A2A5E", tex="lava", c2=ORA, sides=5)
    # mane: a sunflower of fire that frames the face from above
    for i in range(9):
        a = math.radians(-35 + 250 * i / 8)
        dr = Vector((math.cos(a), -0.45, math.sin(a)))
        p = Vector((0, 0.25, 1.95)) + Vector((math.cos(a), 0, math.sin(a))) * 0.72
        big = 1.0 if i % 2 == 0 else 0.72
        lick(m, p, dr, 1.5 * big, 0.38, (ORA, RED)[i % 2], tip=(0, -0.1, 0.25), sides=5)
        lick(m, p + Vector((0, 0.2, 0)), dr, 1.05 * big, 0.31, YEL, tip=(0, 0.05, 0.12), sides=4)
    lick(m, (0, -1.35, 1.5), (0, -0.7, 0.8), 1.35, 0.4, ORA, tip=(0.3, 0.15, 0.2))
    lick(m, (0, -1.4, 1.6), (0, -0.5, 0.9), 0.9, 0.32, YEL, tip=(0.2, 0.12, 0.1), sides=5)
    for name, x, y in (("LegL", -0.47, 0.22), ("LegR", 0.47, 0.22), ("LegBL", -0.52, -1.1), ("LegBR", 0.52, -1.1)):
        m.piece(name, joint=(x, y, 1.0))
        m.lathe((x * 1.05, y + 0.08, 0), [(0.36, 0), (0.43, 0.18), (0.34, 0.46), (0.28, 0.6), (0.26, 1.25)], "#7A2A5E", tex="lava", c2=ORA, sides=7)


@S.model(tris=1100)
def ObsidianKnight(m):
    v, w = "#7C4DE0", "#3A1E9E"
    m.piece("Body", joint=(0, 0, 0.9))
    m.lathe((0, 0, 0.75), [(0.5, 0), (0.72, 0.25), (0.98, 0.95), (0.7, 1.25)], v, sides=6, tex="crystal", c2=w, smooth=False)
    m.box((0, 0, 0.98), (1.25, 1.15, 0.26), GOLD, bevel=0.08, tex="metal", c2=GOLD2)
    m.box((0, 0.6, 0.98), (0.4, 0.2, 0.4), RED, bevel=0.08, tex="glow")
    # helmet leans back so the visor looks up at the camera
    m.lathe((0, 0.05, 1.75), [(0.75, 0), (1.12, 0.3), (1.18, 1.0), (0.8, 1.55), (0, 1.8)], v, rot=(14, 0, 0), sides=6, tex="crystal", c2=w, smooth=False)
    m.box((0, 0.86, 2.62), (1.5, 0.5, 0.78), "#2E0B3A", rot=(38, 0, 0), bevel=0.1, tex="glow")
    for s in (-1, 1):
        m.eye((s * 0.37, 1.0, 2.7), 0.33, white="#FFF2A8", iris="#FFC400", size=0.75, slit=True)
        m.box((s * 0.42, 0.72, 3.1), (1.0, 0.36, 0.3), GOLD, rot=(45, s * 14, s * -8), bevel=0.08, tex="metal", c2=GOLD2)
        m.box((s * 0.27, 0.98, 2.13), (0.16, 0.2, 0.42), ORA, rot=(20, 0, 0), bevel=0.04, tex="glow")
        m.crystal((s * 0.85, -0.1, 2.9), 0.26, 1.15, "#B47BFF", c2=v, rot=(0, s * 28, 0), sides=5)
    m.box((0, 0.98, 2.13), (0.16, 0.24, 0.5), ORA, rot=(20, 0, 0), bevel=0.04, tex="glow")
    for i, (h, y, z) in enumerate(((1.2, 0.35, 3.35), (1.45, -0.1, 3.45), (1.2, -0.55, 3.2), (0.95, -0.85, 2.8))):
        lick(m, (0, y, z), (0, -0.55 - 0.25 * i, 1), h, 0.32, (RED, ORA)[i % 2], tip=(0, -0.45, 0))
    m.piece("ArmL", joint=(-0.9, 0, 1.75))
    m.crystal((-1.0, 0, 1.45), 0.42, 0.95, "#B47BFF", c2=v, rot=(0, -30, 0), sides=6)
    m.lathe((-1.12, 0, 1.6), [(0.24, 0), (0.3, 1.08)], v, rot=aim((-0.48, 0.93, -0.26)), sides=6, tex="crystal", c2=w, smooth=False)  # ends inside the shield
    hexa = [(0, -1.05), (0.72, -0.4), (0.78, 0.45), (0, 0.85), (-0.78, 0.45), (-0.72, -0.4)]
    m.plate((-1.6, 0.95, 1.3), hexa, 0.18, GOLD, rot=(24, 0, 14), tex="metal", c2=GOLD2)
    m.plate((-1.62, 1.03, 1.34), [(x * 0.8, z * 0.8) for x, z in hexa], 0.2, "#5B36C0", rot=(24, 0, 14), tex="lava", c2=ORA)
    m.piece("ArmR", joint=(0.9, 0, 1.75))
    m.crystal((1.0, 0, 1.45), 0.42, 0.95, "#B47BFF", c2=v, rot=(0, 30, 0), sides=6)
    m.lathe((1.17, 0, 1.6), [(0.24, 0), (0.31, 0.93)], v, rot=aim((0.12, 0.76, -0.42)), sides=6, tex="crystal", c2=w, smooth=False)
    # lava blade: leans outwards and turns its flat side to the camera, so its whole length shows from above
    hand, up = Vector((1.26, 0.8, 1.14)), Vector((0.6, -0.2, 0.77)).normalized()
    turn = axes(CAM, up)
    wide = up.cross(CAM)
    bend(m, [hand, hand + up * 0.35, hand + up * 1.75, hand + up * 2.45], [0.27, 0.36, 0.4, 0], "#FFC02E", flat=0.42, side=wide, tex="crystal", c2="#FF7A1F", smooth=False)
    bend(m, [hand, hand + up * 1.45, hand + up * 2.1], [0.19, 0.19, 0], "#FFF6A8", flat=1.0, side=wide, tex="glow", smooth=False)
    m.box(hand, (0.95, 0.3, 0.24), GOLD, rot=turn, bevel=0.07, tex="metal", c2=GOLD2)
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.42, 0, 0.9))
        m.lathe((s * 0.45, 0, 0), [(0.42, 0), (0.42, 0.3), (0.3, 0.45), (0.36, 0.95)], v, sides=6, tex="crystal", c2=w, smooth=False)
        m.box((s * 0.45, 0.35, 0.18), (0.62, 0.6, 0.36), "#B47BFF", bevel=0.1, taper=0.8, tex="crystal", c2=v)


@S.model(tris=1100)
def EmberBat(m):
    b, d = "#5470F2", "#3A2DB0"
    m.piece("Body", joint=(0, 0, 2.6))
    c = (0, 0, 2.7)
    m.ball(c, (1.15, 1.02, 1.05), b, tex="fur", c2=d, soft="b")
    m.ball((0, 0.56, 2.12), (0.76, 0.74, 0.54), "#B9CBFF", tex="fur", c2="#7F93FF", soft="b")
    for s in (-1, 1):
        bend(m, [(s * 0.55, -0.1, 3.3), (s * 0.92, -0.12, 3.95), (s * 1.3, -0.1, 4.7)], [0.46, 0.42, 0.0], b, flat=0.45, tex="fur", c2=d, sides=6)
        bend(m, [(s * 0.6, 0.08, 3.45), (s * 0.94, 0.06, 3.95), (s * 1.22, 0.0, 4.45)], [0.24, 0.26, 0.0], "#FF8A5C", flat=0.45, tex="skin", c2="#E0407A", sides=5)
        m.eye((s * 0.49, 0.8, 3.18), 0.49, look=(0, 1, 1.1), iris="#FFA31A", lid="#FF8A5C", lid_open=0.3)
        bend(m, [(s * 0.38, 0.1, 1.95), (s * 0.42, 0.3, 1.55), (s * 0.44, 0.65, 1.45)], [0.18, 0.15, 0.0], "#FFC52E", tex="bone", c2=GOLD2, sides=5)
    maw(m, (0, 1.14, 2.44), (0.62, 0.24, 0.31), MAW, up=30)
    bend(m, [(-0.62, 0.98, 2.5), (-0.3, 1.18, 2.68), (0, 1.22, 2.7), (0.3, 1.18, 2.68), (0.62, 0.98, 2.5)], [0.08, 0.13, 0.13, 0.13, 0.08], "#B9CBFF", tex="fur", c2="#7F93FF")
    for s in (-1, 1):
        m.tooth((s * 0.28, 1.32, 2.48), 0.12, 0.42, rot=(12, 0, 0))
    blaze(m, (0, 0.0, 3.6), 1.1, 0.3, lean=(0, -0.3))
    tilt(m, 0, (0, 0, 1.4), (0, 0, 0), 1.2)
    skin = [(-0.2, 0.0), (0.45, -0.55), (1.2, -0.85), (2.1, -0.7), (2.75, -0.1), (2.1, 0.25), (1.85, 0.8), (1.3, 0.5), (0.9, 1.0), (0.5, 0.55), (0.0, 0.7)]
    rim = [(-0.1, 0.0), (1.8, -0.75), (2.95, -0.35), (3.1, 0.05), (2.5, 0.3), (2.35, 1.0), (1.75, 0.8), (1.4, 1.35), (0.95, 0.95), (0.55, 1.3), (0.2, 0.8), (-0.05, 0.9)]
    fringe = [(0.0, 0.0), (1.9, -0.7), (2.7, -0.75), (3.5, -0.6), (3.05, -0.1), (3.65, 0.45), (2.8, 0.55), (2.85, 1.45), (2.15, 1.05), (1.75, 1.95), (1.25, 1.25), (0.75, 1.85), (0.35, 1.15), (-0.05, 1.3)]
    for s in (-1, 1):
        m.piece("Wing" + ("L" if s < 0 else "R"), joint=(s * 0.95, -0.1, 3.05))
        o, turn = (s * 0.95, -0.15, 3.1), (56, s * -16, 0)
        for outline, thick, col, tex, c2 in ((fringe, 0.08, RED, "glow", None), (rim, 0.14, YEL, "glow", None), (skin, 0.2, "#6A4DF0", "lava", "#FF6A2A")):
            m.plate(o, [(s * x * 0.8, z) for x, z in outline], thick, col, rot=turn, tex=tex, c2=c2, ts=0.6)


@S.model(tris=1100)
def LavaLobber(m):
    g, d = "#FFC42E", "#E8562A"
    m.piece("Body", joint=(0, 0, 0.6))
    m.ball((0, 0.05, 1.05), (1.5, 1.35, 0.95), g, tex="spots", c2=d, soft="b", ts=1.3)
    m.ball((0, 0.72, 0.72), (1.12, 0.72, 0.55), "#FFE28A", c2="#FF9A3D", tex="skin", soft="b")
    maw(m, (0, 1.2, 1.32), (0.98, 0.26, 0.38), MAW, up=30)
    maw(m, (0, 1.36, 1.18), (0.5, 0.16, 0.2), ORA, up=30, sides=9)
    lip = [(-0.93, 0.93, 1.2), (-0.62, 1.32, 1.04), (0, 1.46, 0.94), (0.62, 1.32, 1.04), (0.93, 0.93, 1.2)]
    bend(m, lip, [0.08, 0.17, 0.19, 0.17, 0.08], "#FFE28A", steps=2, c2="#FF9A3D", tex="skin")
    for s in (-1, 1):
        m.ball((s * 0.75, 0.6, 1.95), (0.5, 0.5, 0.48), g, tex="spots", c2=d, soft="b", ts=1.3)
        m.eye((s * 0.78, 0.82, 2.14), 0.46, iris="#8E35E0", slit=True, lid=d, lid_open=0.7)
        m.tooth((s * 0.5, 1.45, 1.22), 0.13, 0.4, down=False, rot=(8, 0, 0))
        m.tube([(s * 1.0, 0.75, 0.9), (s * 1.35, 1.05, 0.55), (s * 1.3, 1.35, 0.15)], [0.34, 0.28, 0.3], g, tex="spots", c2=d, soft="b", ts=1.3)
        m.ball((s * 1.3, 1.45, 0.17), (0.42, 0.5, 0.2), "#E8562A", tex="skin", c2="#A0183F", soft="b")
    # volcano
    m.lathe((0, -0.6, 1.35), [(1.3, 0), (0.92, 0.6), (0.62, 1.25), (0.5, 1.32), (0.4, 1.1)], ROCK, rot=(10, 0, 0), sides=9, tex="lava", c2=ROCK2, ts=0.8)
    top = Vector((0, -0.83, 2.6))
    m.ball(top, (0.48, 0.48, 0.16), YEL, detail=1, tex="glow")
    for a, k in ((35, 1.0), (165, 0.8), (285, 0.9)):
        dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
        bend(m, [top + Vector((dx * 0.3, dy * 0.3, 0.12)), top + Vector((dx * 0.66, dy * 0.66, -0.02)), top + Vector((dx * (0.8 + 0.25 * k), dy * (0.8 + 0.25 * k), -0.55 * k)), top + Vector((dx * (1.0 + 0.25 * k), dy * (1.0 + 0.25 * k), -0.95 * k))], [0.2, 0.2, 0.17, 0.13], ORA, tex="glow", sides=5)
    blaze(m, top - Vector((0, 0, 0.1)), 1.35, 0.34)
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 1.15, -0.4, 0.8))
        m.ball((s * 1.4, -0.45, 0.75), (0.48, 0.78, 0.62), g, tex="spots", c2=d, soft="l", ts=1.3)
        m.ball((s * 1.85, 0.0, 0.16), (0.34, 0.48, 0.17), "#E8562A", tex="skin", c2="#A0183F", soft="l")
        for k in (-1, 0, 1):
            m.ball((s * 1.85 + k * 0.28, 0.42, 0.13), (0.15, 0.24, 0.13), "#E8562A", tex="skin", c2="#A0183F", soft="l")
    floor(m)


@S.model(tris=1100)
def Bombrat(m):
    f, d, pink = "#C3A6E6", "#7B53B8", "#FF9DB5"
    m.piece("Body", joint=(0, 0, 0.8))
    m.ball((0, 0.05, 1.15), (0.78, 0.8, 0.78), f, tex="fur", c2=d, soft="b")
    m.ball((0, 0.9, 1.75), (0.76, 0.68, 0.62), f, tex="fur", c2=d, soft="b")
    m.ball((0, 1.5, 1.6), (0.36, 0.46, 0.3), "#EBDDFB", tex="fur", c2="#C3A6E6", soft="b")
    m.ball((0, 1.92, 1.74), 0.18, "#FF5C8A", detail=1)
    m.box((0, 1.7, 1.27), (0.36, 0.14, 0.42), "#FFF6DC", rot=(-14, 0, 0), bevel=0.05, tex="bone")
    for s in (-1, 1):
        m.ball((s * 0.86, 0.5, 2.36), (0.56, 0.17, 0.56), f, rot=(38, 0, s * -16), tex="fur", c2=d, soft="b")
        m.ball((s * 0.88, 0.6, 2.45), (0.4, 0.12, 0.4), pink, rot=(38, 0, s * -16), detail=1, tex="skin", c2="#E0407A")
        m.eye((s * 0.36, 1.2, 2.12), 0.38, iris="#17B597")
        bend(m, [(s * 0.6, 0.35, 1.35), (s * 0.85, 0.85, 1.05), (s * 0.55, 1.2, 1.1)], [0.2, 0.17, 0.12], f, tex="fur", c2=d, sides=5)
    # the bomb
    bc, br = Vector((0, -0.95, 2.15)), 1.25
    ax = Vector((0, -0.25, 1)).normalized()
    prof = [(br * math.sin(math.radians(a)), -br * math.cos(math.radians(a))) for a in (0, 40, 70, 100, 130, 157)]
    m.lathe(bc, prof, "#5D7FC4", rot=aim(ax), sides=12, tex="metal", c2="#36408F")
    m.torus(bc, br * 0.97, 0.17, "#FFC52E", rot=(0, 90, 0), sides=14, ring=4, tex="cloth", c2=GOLD2)
    m.cyl(bc + ax * br * 1.0, 0.42, 0.4, "#9FB4DE", rot=aim(ax), sides=8, tex="metal", c2="#36408F")
    tip = bc + Vector((-0.55, -0.75, 1.95))
    bend(m, [bc + ax * br, bc + Vector((-0.02, -0.5, 1.85)), tip], [0.13, 0.13, 0.12], "#FFE9B8", tex="cloth", c2="#B07A3A", sides=5)
    for i in range(6):
        a = math.radians(60 * i + 15)
        m.cone(tip + Vector((math.cos(a) * 0.34, 0, math.sin(a) * 0.34)), 0.17, 0.62, (ORA, RED)[i % 2], rot=aim((math.cos(a), 0, math.sin(a))), sides=4, tex="glow")
    m.ball(tip, 0.3, YEL, detail=1, tex="glow")
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.45, 0, 0.8))
        m.ball((s * 0.5, 0, 0.7), (0.36, 0.42, 0.45), f, tex="fur", c2=d, soft="l")
        m.ball((s * 0.52, 0.35, 0.15), (0.27, 0.55, 0.16), pink, tex="skin", c2="#E0407A", soft="l")
    m.piece("Tail", joint=(0, -0.5, 0.75))
    bend(m, [(0, -0.4, 0.8), (-0.3, -1.4, 0.4), (-1.2, -2.0, 0.35), (-1.7, -1.7, 0.95), (-1.5, -1.6, 1.4)], [0.2, 0.17, 0.14, 0.12, 0.0], pink, steps=2, tex="skin", c2="#E0407A", sides=5)


@S.model(tris=1100)
def Candlewick(m):
    wax = dict(tex="goo", c2="#FF8A4A", soft="b", ts=0.8)  # hot orange at the wick, cream at the foot
    m.piece("Body", joint=(0, 0, 0.3))
    m.tube([(0, 0.12, 0.3), (0, 0.1, 0.7), (0, 0.08, 1.1)], [0.95, 0.91, 0.88], "#FFF0BE", **wax)
    m.tube([(0, 0.08, 1.05), (0, 0.0, 1.9), (0, -0.16, 2.6)], [0.88, 0.83, 0.79], "#FF9E3A", **wax)
    # puddle at the foot, wavy edge
    m.lathe((0, 0.05, 0), [(1.24, 0.28), (1.12, 0.46), (0.88, 0.64)], "#FFEFC6", sides=14, tex="goo", c2="#FFB478", ts=0.8)
    for v in m.pieces[m.current]["parts"][-1]["ob"].data.vertices:
        v.co *= 1 + (0.07 * math.sin(3 * math.atan2(v.co.y, v.co.x) + 0.6) if v.co.z < 0.6 else 0)
    # melted wax: one coat poured over the rim, its lower edge runs down in drops with thin necks and fat feet
    hem, cols = 2.66, []  # column = [(degrees round from the front, z, distance off the candle)] from crown to edge
    for at, foot in ((68, 1.5), (134, 1.9), (214, 1.4), (290, 1.35)):
        for off, up in ((-10, 0.2), (0, 0), (10, 0.2)):
            cols.append([(at + off * 1.2, 2.84, 0.16), (at + off * 0.8, foot + 0.5, 0.08), (at + off * 1.35, foot + 0.12 + up * 0.5, 0.22), (at + off * 0.9, foot - 0.14 + up, -0.04)])
        for off in (-17, 17):
            cols.append([(at + off, 2.84, 0.16), (at + off, hem + 0.12, 0.13), (at + off, hem + 0.04, 0.1), (at + off, hem - 0.04, -0.06)])
    for at in (-38, -13, 13, 38):
        cols.append([(at, 2.84, 0.16), (at, hem + 0.12, 0.14), (at, hem + 0.02, 0.1), (at, hem - 0.08, -0.06)])
    cols.sort(key=lambda c: c[0][0] % 360)
    bm, rows = bmesh.new(), []
    for col in cols:
        at = col[0][0]
        row = []
        for a, z, out in [(at, 2.98, -0.12)] + col:
            t = (z - 0.3) / 2.45
            r = 0.95 - 0.15 * t + out
            row.append(bm.verts.new((math.sin(math.radians(a)) * r, 0.12 - 0.32 * t * t + math.cos(math.radians(a)) * r, z)))
        rows.append(row)
    for p, q in zip(rows, rows[1:] + rows[:1]):
        for j in range(5):
            bm.faces.new((p[j], q[j], q[(j + 1) % 5], p[(j + 1) % 5]))
    drip = dict(tex="goo", c2="#FFD089", ts=0.8)
    m._add(bm, (0, 0, 0), (0, 0, 0), "#FFF6D8", **drip)
    for s in (-1, 1):
        m.eye((s * 0.39, 0.66, 2.12), 0.42, iris="#8E35E0")
        bend(m, [(s * 0.08, 0.68, 2.76), (s * 0.32, 0.8, 2.72), (s * 0.62, 0.72, 2.5), (s * 0.92, 0.46, 2.14)], [0.09, 0.19, 0.19, 0], "#FFF6D8", sides=6, **drip)
    m.cyl((0, -0.2, 2.83), 0.7, 0.18, "#FFB43A", sides=10, bevel=0, tex="glow")
    m.ball((0, 0.86, 1.36), (0.42, 0.2, 0.36), MAW, detail=1, tex="glow")
    m.ball((0, 0.96, 1.18), (0.26, 0.14, 0.13), "#FF5C8A", detail=1)
    m.teeth((0, 1.0, 1.58), 0.5, 3, 0.2, color="#FFFFFF")
    blaze(m, (0, -0.22, 2.85), 1.75, 0.52, lean=(0, -0.05))
    m.lathe((0, 0, 0), [(0.95, 0), (1.5, 0.12), (1.66, 0.46), (1.46, 0.46), (1.2, 0.3)], GOLD, sides=12, tex="metal", c2=GOLD2)
    m.torus((-0.65, -1.75, 0.42), 0.34, 0.13, GOLD, rot=(0, 90, -20), sides=7, ring=4, tex="metal", c2=GOLD2)
    for s in (-1, 1):
        m.piece("Arm" + ("L" if s < 0 else "R"), joint=(s * 0.7, 0, 1.55))
        bend(m, [(s * 0.6, 0, 1.55), (s * 1.2, 0.15, 1.25), (s * 1.55, 0.3, 1.4), (s * 1.62, 0.35, 1.9)], [0.25, 0.23, 0.22, 0.24], "#FFBE6A", sides=6, tex="goo", c2="#FF8A4A", ts=0.8)
        m.lathe((s * 1.62, 0.35, 1.77), [(0.2, 0), (0.44, 0.22), (0.3, 0.24)], "#E0304E", sides=7, tex="metal", c2="#8E1545")
        lick(m, (s * 1.62, 0.35, 1.95), (0, 0, 1), 1.0, 0.28, ORA, tip=(s * 0.12, 0, 0))
        lick(m, (s * 1.62, 0.47, 1.93), (0, 0, 1), 0.66, 0.21, YEL, tip=(s * 0.08, 0, 0), sides=5)
    floor(m)


@S.model(tris=1100)
def Ashling(m):
    k, hot = "#5C5474", "#FF8A1F"
    m.piece("Body", joint=(0, 0, 1.7))
    kw = dict(tex="lava", c2=hot, ts=0.75, smooth=False, detail=1)
    m.ball((0, 0, 2.35), (1.2, 1.02, 0.98), k, rot=(10, 0, 20), **kw)
    m.ball((-0.62, 0.05, 2.75), (0.72, 0.78, 0.66), k, rot=(0, 40, 60), **kw)
    m.ball((0.72, -0.15, 2.1), (0.72, 0.8, 0.7), k, rot=(30, 10, 0), **kw)
    blaze(m, (-0.32, -0.3, 3.1), 1.15, 0.36, lean=(0, -0.2))
    m.eye((-0.5, 0.66, 3.05), 0.62, iris="#12B4C9")
    m.eye((0.52, 0.9, 2.68), 0.28, iris="#12B4C9")
    m.ball((0.18, 0.84, 1.74), (0.74, 0.64, 0.34), k, rot=(12, 0, 0), **kw)  # chin
    maw(m, (0.16, 0.9, 2.14), (0.62, 0.3, 0.34), MAW, up=30)
    maw(m, (0.16, 1.07, 2.06), (0.44, 0.19, 0.2), "#F0531C", up=30, sides=10)
    maw(m, (0.16, 1.18, 2.02), (0.26, 0.13, 0.12), YEL, up=30, sides=8)
    for x, h in ((-0.34, 0.34), (0.02, 0.42), (0.38, 0.34)):
        m.tooth((x + 0.14, 1.17 - abs(x) * 0.25, 2.3), 0.15, h, rot=(28, 0, 0))
    ember = dict(tex="goo", c2=RED, sides=5)
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Leg" + side, joint=(s * 0.5, 0, 1.75))
        bend(m, [(s * 0.4, 0, 1.85), (s * 0.98, 0.3, 1.15), (s * 0.78, -0.05, 0.3)], [0.18, 0.17, 0.16], ORA, **ember)
        m.ball((s * 0.98, 0.3, 1.13), 0.24, k, **kw)
        m.box((s * 0.82, 0.15, 0.19), (0.62, 0.85, 0.38), k, bevel=0.12, taper=0.75, tex="lava", c2=hot, ts=0.75)
        m.piece("Arm" + side, joint=(s * 1.0, 0, 2.2))
        bend(m, [(s * 0.95, 0, 2.2), (s * 1.6, 0.05, 1.75), (s * 1.75, 0.55, 2.15)], [0.17, 0.16, 0.15], ORA, **ember)
        m.ball((s * 1.78, 0.68, 2.3), (0.36, 0.36, 0.33), k, rot=(20, 30, 0), **kw)


# ---------------------------------------------------------------------- elites
@S.model(tris=2000)
def MagmaGolem(m):
    core = dict(tex="goo", c2=RED, soft="core", ts=0.8)
    rk, dk, hd = "#6F5A86", "#574670", "#9A82B8"
    m.piece("Body", joint=(0, 0, 2.6))
    m.ball((0, -0.1, 4.4), (1.95, 1.3, 1.6), ORA, **core)
    m.ball((0, 0, 2.7), (1.3, 1.05, 0.95), ORA, **core)
    for s in (-1, 1):
        slab(m, (s * 0.92, 0.95, 4.35), (1.6, 0.8, 1.45), rk, rot=(18, s * 6, s * -14), seed=3 + s, taper=1.1)
        slab(m, (s * 0.62, 1.0, 3.05), (1.0, 0.6, 0.8), dk, rot=(-6, s * 4, s * -16), seed=8 + s)
        # chimneys on the back
        a = (-14, s * 20, 0)
        m.lathe((s * 1.05, -0.95, 5.15), [(0.85, -0.3), (0.62, 0.75), (0.7, 0.95), (0.5, 0.95), (0.4, 0.6)], dk, rot=a, sides=7, tex="lava", c2=ROCK2, smooth=False)
        blaze(m, (s * 1.33, -0.75, 5.85), 1.9, 0.44, lean=(s * 0.25, -0.1), wide=(s, 0), n=2)
    slab(m, (0, -1.0, 4.3), (3.0, 1.1, 2.3), rk, rot=(-8, 0, 0), seed=5, taper=0.8)
    slab(m, (0, 0.35, 2.15), (2.1, 1.9, 0.75), dk, seed=12, taper=1.15)
    m.piece("Head", joint=(0, 0.7, 5.5))
    n = count(m)
    slab(m, (0, 1.2, 5.75), (1.95, 1.7, 1.3), hd, seed=21, taper=0.8, rough=0.05, tex="stone", c2="#5A3F86")
    m.box((0, 1.55, 5.1), (1.5, 1.1, 0.5), "#FFC23A", tex="glow")
    for s in (-1, 1):
        # no pupils: two half-moons of lava under a cracked brow
        m.eye((s * 0.54, 1.86, 6.0), 0.54, look=(0, 1, 0.35), white="#FFD540", glow=True, lid=dk, angry=True, lid_open=0.45)
        slab(m, (s * 0.55, 1.22, 6.6), (1.15, 0.8, 0.42), rk, rot=(0, s * 20, s * -8), seed=30 + s, ts=0.95)
        bend(m, [(s * 0.8, 1.0, 6.0), (s * 1.6, 1.1, 6.25), (s * 2.0, 1.4, 6.95), (s * 1.65, 1.75, 7.6)], [0.42, 0.4, 0.27, 0.0], "#FFE7B0", steps=2, tex="shell", c2="#E0782E", sides=5)
        m.tooth((s * 0.55, 2.06, 5.18), 0.17, 0.5)
    m.teeth((0, 2.1, 5.2), 0.6, 3, 0.3)
    tilt(m, n, (0, 0.7, 5.5), (22, 0, 0))
    m.piece("Jaw", joint=(0, 0.9, 4.9))
    n = count(m)
    slab(m, (0, 1.55, 4.68), (1.95, 1.75, 0.62), hd, seed=40, taper=1.1, rough=0.05, tex="stone", c2="#5A3F86")
    m.box((0, 1.6, 4.95), (1.35, 1.25, 0.2), "#FF7A1F", tex="glow")
    for x, h in ((-0.7, 0.75), (-0.24, 0.35), (0.24, 0.35), (0.7, 0.75)):
        m.tooth((x, 2.22, 5.02 + h * 0.3), 0.13 + h * 0.08, h, down=False)
    tilt(m, n, (0, 0.7, 5.5), (16, 0, 0))
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Arm" + side, joint=(s * 2.0, 0, 5.1))
        m.tube([(s * 1.9, 0, 5.0), (s * 3.0, 0.15, 4.1), (s * 3.2, 0.7, 2.6), (s * 3.2, 1.0, 1.3)], [0.95, 0.75, 0.72, 0.8], ORA, **core)
        slab(m, (s * 2.45, -0.05, 5.55), (2.1, 2.1, 1.3), rk, rot=(0, s * 24, 0), seed=50 + s, taper=0.75)
        slab(m, (s * 3.45, 0.0, 4.35), (1.0, 1.4, 1.0), dk, rot=(0, s * 14, 0), seed=54 + s)
        slab(m, (s * 3.28, 0.65, 2.75), (1.75, 1.75, 1.5), rk, rot=(-14, 0, 0), seed=58 + s, taper=0.82)
        m.cyl((s * 3.2, 0.85, 1.87), 0.62, 0.9, ORA, sides=8, bevel=0, tex="goo", c2=RED, ts=0.8)  # solid wrist
        slab(m, (s * 3.2, 1.05, 1.05), (1.75, 1.7, 1.15), rk, rot=(-8, 0, 0), seed=62 + s)
        for k in (-1, 0, 1):
            slab(m, (s * 3.2 + k * 0.56, 1.95, 0.85), (0.5, 0.6, 0.85), hd, rot=(-12, 0, 0), seed=66 + k, tex="stone", c2="#5A3F86")
        m.piece("Leg" + side, joint=(s * 0.85, 0, 2.4))
        m.lathe((s * 0.95, 0.05, 0), [(0.55, 0.95), (0.76, 1.6), (0.72, 2.15), (0.4, 2.62)], ORA, sides=7, tex="goo", c2=RED, ts=0.8)
        slab(m, (s * 1.0, 0.25, 0.62), (1.55, 1.9, 1.2), rk, seed=70 + s, taper=0.8)
    floor(m)


@S.model(tris=2000)
def Anvilhead(m):
    sk, d = "#5C9BE0", "#3B4BB0"
    st, st2 = "#C3D3EE", "#6C7FB8"
    lea, lea2 = "#C9682C", "#7A2A3E"
    m.piece("Body", joint=(0, 0, 2.4))
    m.ball((0, 0, 4.2), (2.05, 1.45, 1.6), sk, tex="skin", c2=d, soft="b")
    m.ball((0, 0.2, 3.0), (1.8, 1.45, 1.3), sk, tex="skin", c2=d, soft="b")
    m.ball((0, 0.5, 3.4), (1.55, 1.42, 1.65), lea, tex="cloth", c2=lea2, soft="apron")
    m.box((0, 1.25, 1.75), (2.4, 0.3, 1.5), lea, rot=(12, 0, 0), bevel=0.12, taper=0.85, tex="cloth", c2=lea2)
    m.lathe((0, 0.12, 2.28), [(1.72, 0), (1.86, 0.1), (1.86, 0.42), (1.72, 0.5)], "#5B2C6E", sides=10, tex="cloth", c2="#35164F")
    m.box((0, 1.98, 2.55), (0.85, 0.28, 0.72), GOLD, bevel=0.12, tex="metal", c2=GOLD2)
    for s in (-1, 1):
        bend(m, [(s * 1.05, 1.55, 4.1), (s * 1.15, 1.0, 5.25), (s * 1.0, -0.3, 5.75), (s * 0.9, -1.2, 5.0)], [0.2, 0.22, 0.22, 0.2], lea, flat=0.6, tex="cloth", c2=lea2, sides=5)
    m.piece("Head", joint=(0, 0.4, 5.5))
    n = count(m)
    m.box((0, 0.6, 5.95), (1.7, 1.5, 0.9), st2, taper=(1.35, 1.1), bevel=0.15, tex="metal", c2="#3B4BB0")
    m.box((-0.15, 0.6, 6.85), (3.3, 1.9, 1.15), st, bevel=0.16, tex="metal", c2=st2)
    m.box((-1.95, 0.6, 7.05), (0.9, 1.5, 0.7), st, bevel=0.12, tex="metal", c2=st2)
    bend(m, [(1.3, 0.6, 6.8), (2.1, 0.6, 6.9), (2.9, 0.6, 7.1), (3.5, 0.6, 7.45)], [0.8, 0.68, 0.42, 0.0], st, sides=8, side=(0, 1, 0), tex="metal", c2=st2)
    m.eye((0, 1.36, 7.02), 0.78, look=(0, 1, 0.4), iris="#FF8A1F", lid=st2, lid_open=0.55)  # cyclops smith
    m.box((0, 1.38, 5.95), (1.35, 0.3, 0.5), MAW, bevel=0.08, tex="glow")
    m.teeth((0, 1.5, 6.1), 1.15, 5, 0.3)
    # a horseshoe still glowing on the face of the anvil
    shoe = [(0.15 + 0.5 * math.sin(math.radians(a)), 0.25 - 0.48 * math.cos(math.radians(a)), 7.48) for a in (-140, -90, -40, 0, 40, 90, 140)]
    bend(m, shoe, 0.17, "#FF7A1F", sides=5, side=(0, 0, 1), tex="glow")
    tilt(m, n, (0, 0.4, 5.5), (24, 0, 0))
    m.piece("Jaw", joint=(0, 0.5, 5.4))
    n = count(m)
    m.box((0, 0.75, 5.4), (2.3, 1.7, 0.55), st, taper=0.85, bevel=0.14, tex="metal", c2=st2)
    for x in (-0.45, 0.45):
        m.tooth((x, 1.42, 5.8), 0.2, 0.55, down=False)
    for i in range(7):
        t = (i - 3) / 3
        big = 1.0 - 0.35 * abs(t)
        lick(m, (t * 0.95, 1.3 - 0.3 * abs(t), 5.35), (t * 0.55, 0.42, -1), 1.9 * big, 0.36, (ORA, RED)[i % 2], tip=(t * 0.3, 0.35, 0.1), sides=5)
        if i % 2:
            lick(m, (t * 0.95, 1.6 - 0.3 * abs(t), 5.4), (t * 0.5, 0.45, -1), 1.15 * big, 0.28, YEL, tip=(t * 0.2, 0.25, 0.1), sides=5)
    tilt(m, n, (0, 0.4, 5.5), (12, 0, 0))
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Arm" + side, joint=(s * 1.9, 0, 4.9))
        m.ball((s * 2.15, 0, 4.75), (0.95, 0.9, 0.95), sk, tex="skin", c2=d, soft="a")
        m.tube([(s * 2.3, 0, 4.6), (s * 3.0, 0.1, 3.6), (s * 3.0, 0.7, 2.6)], [0.75, 0.72, 0.62], sk, tex="skin", c2=d, soft="a")
        m.cyl((s * 3.0, 0.72, 2.55), 0.82, 0.6, lea, rot=(20, 0, 0), sides=9, tex="cloth", c2=lea2)
        m.box((s * 3.0, 1.0, 1.55), (1.45, 2.3, 1.45), st2, rot=(-8, 0, 0), bevel=0.3, tex="metal", c2="#3B4BB0")
        m.box((s * 3.0, 2.2, 1.38), (1.75, 0.6, 1.75), st, rot=(-8, 0, 0), bevel=0.2, tex="metal", c2=st2)
        m.box((s * 3.0, 2.5, 1.34), (1.45, 0.25, 1.45), "#FF7A1F", rot=(-8, 0, 0), bevel=0.12, tex="lava", c2=YEL, ts=0.9)
        m.box((s * 3.0, -0.15, 1.7), (1.65, 0.45, 1.65), st, rot=(-8, 0, 0), bevel=0.2, tex="metal", c2=st2)
        m.piece("Leg" + side, joint=(s * 0.85, 0, 2.3))
        m.cyl((s * 0.95, 0, 1.5), 0.8, 1.7, "#5B4AA8", top=0.85, sides=7, tex="cloth", c2="#35267A")
        m.box((s * 1.0, 0.3, 0.42), (1.45, 2.0, 0.84), lea, bevel=0.25, taper=0.8, tex="cloth", c2=lea2)
        m.box((s * 1.0, 1.05, 0.4), (1.3, 0.7, 0.75), st, bevel=0.22, taper=0.8, tex="metal", c2=st2)


# ---------------------------------------------------------------------- boss
def shell(m, p, T, B, R, w, color, span=100, n=8, flare=0.8, thick=0.4, point=0.8, **kw):
    """Armour band wrapped round a body: p centre, T towards the head, B towards the back.
    The tail-side edge flares out and ends in a point, so bands overlap like roof tiles."""
    p, T, B = Vector(p), Vector(T).normalized(), Vector(B)
    B = (B - T * B.dot(T)).normalized()
    side = T.cross(B)
    bm, rows = bmesh.new(), []
    for i in range(n + 1):
        a = math.radians(-span + 2 * span * i / n)
        out, k = B * math.cos(a) + side * math.sin(a), math.cos(a * 0.8 * 100 / span)
        th = thick * (0.45 + 0.55 * k)
        lo, hi = -T * (w * 0.5 + point * max(k, 0) ** 2), T * w * 0.5
        rows.append([bm.verts.new(p + v) for v in (out * (R - 0.1) + hi, out * (R + th * 0.5) + hi, out * (R + flare * (0.35 + 0.65 * k) + th) + lo, out * (R + flare * (0.35 + 0.65 * k) - th * 0.3) + lo)])
    for a, b in zip(rows, rows[1:]):
        for j in range(4):
            bm.faces.new((a[j], b[j], b[(j + 1) % 4], a[(j + 1) % 4]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)


def petal(m, pts, radii, side, inner, back, lining, n=5, h=0.9, flat=0.5, sides=8, teeth="#FFF3D2", rows=1, **kw):
    """One jaw blade: rock outside, glowing flesh inside, teeth along both edges leaning inwards."""
    P, x, N = [Vector(p) for p in pts], Vector(side), Vector(inner)
    bend(m, P, radii, back, sides=sides, steps=2, flat=flat, side=side, **kw)
    off = []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        nn = (N - d * N.dot(d)).normalized()
        off.append((p, d, nn, d.cross(nn)))
    bend(m, [p + nn * r * flat * 0.56 for (p, d, nn, w), r in zip(off, radii)], [r * 0.8 for r in radii], lining, sides=6, steps=2, flat=flat * 0.8, side=side, tex="goo", c2=RED)
    for q in range(rows):
        for i in range(n):
            t = (0.3 + 0.66 * i / (n - 1) - 0.09 * q) * (len(P) - 1)
            k, u = min(int(t), len(P) - 2), t - min(int(t), len(P) - 2)
            p, nn, w = (off[k][j].lerp(off[k + 1][j], u) for j in (0, 2, 3))
            r = radii[k] + (radii[k + 1] - radii[k]) * u
            for s in (-1, 1):
                size = h * (0.65 + 0.35 * math.sin(math.pi * (i + 0.5) / n)) * (1 - 0.3 * q)
                d = (nn - w * s * (0.25 + 0.25 * q)).normalized()
                base = p + w * s * r * (0.84 - 0.36 * q) + nn * r * flat * (0.38 + 0.62 * q)
                m.cone(base + d * size * 0.35, size * 0.3, size, teeth, rot=aim(d), sides=5, tex="bone", c2="#E8A85A")


@S.model(tris=5500, res=1024)
def Magmaw(m):
    rk, dk = "#6F5A8A", "#54446E"
    flesh, vein = "#DE2C35", "#FFB52E"
    bone = dict(tex="shell", c2="#E0782E", sides=5)
    path = [(2.0, -0.6, -0.4), (2.7, -1.5, 2.2), (2.0, -2.5, 5.0), (0.4, -2.7, 7.6), (-0.6, -2.0, 9.8), (-0.4, -0.6, 11.6)]
    rad = [2.7, 2.65, 2.5, 2.3, 2.15, 2.1]

    m.piece("Body", joint=(0, 0, 0))
    m.lathe((0, 0, 0), [(6.1, 0), (6.0, 0.45), (3.6, 0.55), (0, 0.6)], "#FF8A1F", sides=16, tex="lava", c2=YEL, ts=1.0)
    rnd = random.Random(9)
    for i in range(12):
        a = math.radians(30 * i + rnd.uniform(-6, 6))
        z = rnd.uniform(0.9, 1.7)
        slab(m, (math.cos(a) * 6.0, math.sin(a) * 6.0, z * 0.42), (rnd.uniform(1.8, 2.3), rnd.uniform(3.2, 3.6), z), (rk, dk)[i % 2], rot=(0, rnd.uniform(-14, 6), math.degrees(a)), seed=i, ts=1.3)
    # trunk: ribbed molten flesh
    P = [Vector(p) for p in path]
    q, R = [], []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for k in range(4):
            t = k / 4
            q.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t**3))
            R.append(rad[i] + (rad[i + 1] - rad[i]) * t)
    q.append(P[-1])
    R.append(rad[-1])
    bend(m, q, [r * (1.0 if i % 2 == 0 else 0.86) for i, r in enumerate(R)], flesh, sides=12, tex="lava", c2=vein, ts=1.5)
    for i in range(1, len(q) - 1, 2):
        T = q[i + 1] - q[i - 1]
        B = Vector((0, -1, 0.35))
        shell(m, q[i], T, B, R[i] * 0.96, 1.7, (rk, dk)[(i // 2) % 2], tex="lava", c2=ROCK2, ts=1.3)
        T = T.normalized()
        B = (B - T * B.dot(T)).normalized()
        W = T.cross(B)
        for a, big in ((0, 1.0), (-48, 0.62), (48, 0.62)):
            o = B * math.cos(math.radians(a)) + W * math.sin(math.radians(a))
            foot = q[i] + o * (R[i] + 0.35) - T * 0.7
            bend(m, [foot, foot + o * 1.0 * big - T * 0.15 * big, foot + o * 2.1 * big - T * 0.9 * big], [0.62 * big, 0.45 * big, 0], "#FFE0A0", **bone)
    # splash where it breaks the surface
    for i in range(9):
        a = math.radians(40 * i)
        dx, dy = math.cos(a), math.sin(a)
        lick(m, (1.9 + dx * 2.5, -0.6 + dy * 2.5, 0.4), (dx * 0.55, dy * 0.55, 1), (1.9, 1.3)[i % 2], 0.6, (ORA, YEL)[i % 2], tip=(dx * 0.5, dy * 0.5, 0), sides=5)
    for x, y, r in ((-2.6, 2.4, 0.75), (-1.2, 3.8, 0.45), (2.6, 3.4, 0.6), (-4.2, 0.6, 0.5)):
        m.ball((x, y, 0.5), (r, r, r * 0.8), YEL, detail=1, tex="glow")

    # head is modelled looking straight ahead, then tipped back towards the camera
    piv, lean, grow = (-0.2, -0.4, 11.4), (28, 0, 0), 1.16

    def J(*p):
        return Vector(piv) + Euler((math.radians(lean[0]), 0, 0)).to_matrix() @ ((Vector(p) - Vector(piv)) * grow)

    m.piece("Head", joint=piv)
    n = count(m)
    m.ball((0, 1.2, 13.0), (2.7, 2.6, 2.35), flesh, tex="lava", c2=vein, ts=1.5)
    m.ball((-0.2, -0.5, 11.9), (2.15, 2.1, 1.9), flesh, tex="lava", c2=vein, ts=1.5)
    m.ball((0, 2.7, 12.8), (1.95, 1.3, 1.75), "#FF7A1F", tex="glow", detail=2)
    m.ball((0, 3.35, 12.75), (1.35, 0.85, 1.2), YEL, tex="glow", detail=1)
    shell(m, (0, 0.2, 12.8), (0, 1, 0.1), (0, 0, 1), 2.55, 2.0, dk, tex="lava", c2=ROCK2, ts=1.3, span=110)
    shell(m, (0, 1.9, 13.1), (0, 1, 0.0), (0, 0, 1), 2.35, 1.9, rk, tex="lava", c2=ROCK2, ts=1.3, span=74)
    petal(m, [(0, 1.6, 14.2), (0, 3.3, 14.7), (0, 4.6, 14.5), (0, 5.5, 13.7)], [2.3, 2.05, 1.45, 0.3], (1, 0, 0), (0, -0.2, -1), "#8A73A8", "#FF5A3C", n=5, h=1.1, tex="stone", c2="#4A3480", ts=1.2)
    for s in (-1, 1):
        m.eye((s * 1.18, 3.2, 15.8), 1.15, look=(s * 0.08, 1, 0.45), iris="#FFB01F", slit=True, lid=dk, angry=True, lid_open=0.8)
        m.eye((s * 2.25, 2.3, 14.7), 0.55, look=(s * 0.45, 1, 0.4), iris="#FFB01F", slit=True)
        bend(m, [(s * 1.7, 0.9, 14.6), (s * 3.4, 0.3, 15.2), (s * 4.4, 0.7, 16.6), (s * 4.0, 1.9, 18.0)], [0.95, 0.85, 0.55, 0], "#FFC93A", steps=2, sides=7, tex="shell", c2=GOLD2, ts=1.6)
    for i, (y, z, h) in enumerate(((2.0, 15.4, 2.3), (0.9, 15.4, 2.9), (-0.3, 15.2, 2.5), (-1.4, 14.6, 1.9))):
        lick(m, (0, y, z), (0, -0.55 - 0.15 * i, 1), h, 0.75, (ORA, RED)[i % 2], tip=(0, -0.7, 0))
        lick(m, (0, y + 0.35, z), (0, -0.5 - 0.15 * i, 1), h * 0.62, 0.6, YEL, tip=(0, -0.3, 0), sides=5)
    tilt(m, n, piv, lean, grow)

    m.piece("Jaw", joint=J(0, 1.6, 11.9))
    n = count(m)
    petal(m, [(0, 1.0, 11.9), (0, 3.0, 10.7), (0, 5.4, 10.4), (0, 7.4, 11.3)], [1.6, 1.75, 1.35, 0.2], (1, 0, 0), (0, 0, 1), "#8A73A8", "#FF5A3C", n=6, h=1.15, rows=2, tex="stone", c2="#4A3480", ts=1.2)
    for x, y, h in ((-1.0, 5.6, 2.0), (0.7, 6.4, 1.4)):
        lick(m, (x, y, 10.75), (0, 0.25, -1), h, 0.36, ORA, tip=(0, 0.3, 0))
    tilt(m, n, piv, lean, grow)
    for s in (-1, 1):
        m.piece("Arm" + ("L" if s < 0 else "R"), joint=J(s * 1.8, 1.5, 12.7))
        n = count(m)
        petal(m, [(s * 1.5, 1.0, 12.7), (s * 3.5, 2.6, 12.2), (s * 4.5, 4.6, 12.2), (s * 3.7, 6.7, 12.8)], [1.4, 1.55, 1.2, 0.2], (s * 0.62, 0, 0.78), (-s * 0.78, 0, 0.62), "#8A73A8", "#FF5A3C", n=5, h=1.1, tex="stone", c2="#4A3480", ts=1.2)
        tilt(m, n, piv, lean, grow)

    m.piece("Tail", joint=(-3.4, -2.6, 0.5))
    tail, tr = [Vector(p) for p in ((-3.0, -2.2, -0.2), (-4.0, -3.0, 1.9), (-5.0, -2.9, 3.9), (-5.4, -1.8, 5.5), (-5.0, -0.6, 6.4))], [1.3, 1.15, 0.9, 0.65, 0.4]
    bend(m, tail, tr, flesh, sides=8, steps=2, tex="lava", c2=vein, ts=1.5)
    for i in (1, 2, 3):
        T = tail[i + 1] - tail[i - 1]
        B = Vector((-0.4, -1, 0.5))
        shell(m, tail[i], T, B, tr[i], 1.5, (rk, dk)[i % 2], n=6, flare=0.45, thick=0.3, point=0.5, tex="lava", c2=ROCK2, ts=1.3)
        B = (B - T * B.dot(T) / T.length_squared).normalized()
        bend(m, [tail[i] + B * tr[i], tail[i] + B * (tr[i] + 1.3) - T.normalized() * 0.5], [0.42, 0], "#FFE0A0", **bone)
    m.crystal((-5.05, -0.75, 6.2), 0.75, 2.6, "#FFC93A", c2="#F0431C", rot=aim((0.35, 1, 0.75)), sides=6)
    floor(m)


S.run()
