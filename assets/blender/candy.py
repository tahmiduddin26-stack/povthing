"""Candy Chaos: 8 regulars, 2 elites, 1 boss. Loud sweet-shop colours, white icing as the shared accent."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import INK, shade
from mathutils import Euler, Matrix, Vector

S = kit.Set("candy")

PINK, CHERRY, TEAL, CHOCO, GRAPE, LEMON = "#FF3596", "#F0203F", "#17C9B4", "#8E4A22", "#8A3FE8", "#FFD21F"
ICING, ICING2 = "#FFF8F0", "#FFC2DC"
MOUTH = "#4A0D33"
SPRINKLES = [LEMON, "#1FDCC8", "#FFFFFF", CHERRY, "#7D3BEA", "#FF8A1F"]


def frame(loc, rot=(0, 0, 0)):
    """Local space: at(point, rotation) gives world loc and rot, so a tilted face is modelled flat."""
    base = Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4()

    def at(p, r=(0, 0, 0)):
        k = base @ Matrix.Translation(Vector(p)) @ Euler([math.radians(a) for a in r]).to_matrix().to_4x4()
        return tuple(k.translation), tuple(math.degrees(a) for a in k.to_euler())

    return at


def aim(d):
    return tuple(math.degrees(a) for a in Vector(d).to_track_quat("Z", "Y").to_euler())


def capsule(m, p, d, r, h, color, sides=4, **kw):
    """Rounded pill lying along direction d. 4 sides = 16 tris: a sprinkle."""
    e = min(r * 0.8, h * 0.4)
    m.lathe(p, [(0, -h / 2), (r, -h / 2 + e), (r, h / 2 - e), (0, h / 2)], color, rot=aim(d), sides=sides, **kw)


def sprinkle(m, p, n, turn, color, r=0.095, h=0.4):
    """Pill lying flat on a surface with normal n, spun by turn degrees."""
    n = Vector(n).normalized()
    t = n.cross(Vector((0.3, 0.2, 1))).normalized()
    b = n.cross(t)
    a = math.radians(turn)
    capsule(m, Vector(p) + n * r * 0.25, t * math.cos(a) + b * math.sin(a), r, h, color)


def fangs(m, c, width, n, h, d=(0, 0.6, -0.8), r=None, bow=0.0, color="#FFF3D2", vary=0.25):
    """Row of teeth leaning along d so the high camera sees their length, not their base."""
    d = Vector(d).normalized()
    for i in range(n):
        t = 0 if n == 1 else (i / (n - 1)) * 2 - 1
        k = h * (1 - vary * abs(t))
        p = Vector((c[0] + t * width / 2, c[1] - bow * t * t, c[2])) + d * k * 0.36
        m.cone(p, r or width / n * 0.5, k, color, rot=aim(d), sides=5, tex="bone")


def on_ball(c, r, az, el, out=1.0):
    """Point and normal on an ellipsoid; az 90 = front (+Y), el 90 = top."""
    r = (r, r, r) if not hasattr(r, "__len__") else r
    a, e = math.radians(az), math.radians(el)
    d = (math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))
    p = tuple(c[i] + d[i] * r[i] * out for i in range(3))
    return p, tuple(d[i] / r[i] for i in range(3))


def sugar(m, c, r, spots, size=0.19):
    """Sour-sugar cubes stuck on an ellipsoid at (azimuth, elevation) spots."""
    for i, (az, el) in enumerate(spots):
        p, n = on_ball(c, r, az, el, 0.98)
        m.box(p, (size, size, size), "#FFFFFF", rot=tuple(a + b for a, b in zip(aim(n), (0, 0, i * 37))), bevel=0)


@S.model(tris=1100)
def GummyGrub(m):
    g, g2, o, y = "#2FE06E", "#0FA58C", "#FF9A0A", "#FFE01A"
    m.piece("Body", joint=(0, -0.1, 0.8))
    head, hr = (0, 0.75, 2.45), (1.36, 1.24, 1.2)
    m.ball(head, hr, g, tex="goo", c2=g2, soft="b")
    m.ball((0, 0.45, 1.5), (1.24, 1.14, 0.42), g, rot=(20, 0, 0), tex="goo", c2=g2, soft="b")
    m.ball((0, 0.15, 0.88), (1.3, 1.16, 0.46), g, rot=(32, 0, 0), tex="goo", c2=g2, soft="b")
    m.ball((0, -0.5, 0.86), (1.22, 0.5, 0.95), y, tex="goo", c2="#FFB01A", soft="y")
    m.eye((-0.5, 1.3, 3.3), 0.66, look=(-0.25, 1, 1), iris="#E8203A", size=0.5)
    m.eye((0.66, 1.45, 3.0), 0.36, look=(0.35, 1, 0.5), iris="#E8203A", size=0.5)
    grin = []
    for x, z in ((-0.72, 2.68), (-0.45, 2.48), (0, 2.38), (0.45, 2.44), (0.74, 2.6)):  # hugs the head, so no corner sticks out
        grin.append((x, 0.75 + 1.24 * math.sqrt(1 - (x / 1.36) ** 2 - ((z - 2.45) / 1.2) ** 2) - 0.04, z))
    m.tube(grin, [0.06, 0.17, 0.2, 0.17, 0.06], MOUTH, sides=6, curve=False, tex="glow")
    fangs(m, (0.24, 1.98, 2.56), 0, 1, 0.5, r=0.2, color="#FFFFFF")
    sugar(m, head, hr, ((55, 60), (125, 72), (12, 40), (172, 45), (215, 58), (320, 62)))
    m.piece("Tail", joint=(0, -0.7, 0.85))
    seg = (((0.0, -1.12, 0.88), (1.18, 0.46, 0.98), 0), ((0.1, -1.72, 0.96), (1.08, 0.46, 0.9), -20), ((0.24, -2.16, 1.32), (0.96, 0.44, 0.82), -52),
           ((0.36, -2.36, 1.88), (0.84, 0.8, 0.38), -6), ((0.42, -2.3, 2.44), (0.68, 0.66, 0.36), 8), ((0.42, -2.12, 2.98), (0.48, 0.48, 0.46), 0))
    for i, (c, rr, tilt) in enumerate(seg):
        m.ball(c, rr, (o, y)[i % 2], rot=(tilt, 0, 0), tex="goo", c2=("#FF4A1A", "#FFB01A")[i % 2], soft="s%d" % i)
    sugar(m, seg[0][0], seg[0][1], ((60, 60), (150, 52)))
    sugar(m, seg[2][0], (0.96, 0.66, 0.66), ((20, 50), (165, 30)))
    sugar(m, seg[5][0], seg[5][1], ((60, 40), (150, 30)))


@S.model(tris=1200)  # culling drops the buried dough, the finished mesh is under 1100
def Donutty(m):
    d, d2 = "#F2A93E", "#C4581C"
    at = frame((0, 0.05, 2.02), (-62, 0, 0))  # local Z = out of the face, local -Y = up
    ring = lambda a, r, z: at((math.cos(math.radians(a)) * r, -math.sin(math.radians(a)) * r, z))[0]
    m.piece("Body", joint=(0, 0, 0.7))
    p, r = at((0, 0, 0))
    m.torus(p, 1.12, 0.66, d, rot=r, sides=28, ring=12, tex="bone", c2=d2, soft="b")
    p, r = at((0, 0, 0.33))
    m.torus(p, 1.12, 0.48, PINK, rot=r, sides=28, ring=12, tex="goo", c2="#D8127E", soft="i")
    for a, s, l in ((8, 0.27, 0.05), (50, 0.24, 0.3), (130, 0.24, 0.3), (172, 0.27, 0.05), (212, 0.28, 0.2), (250, 0.3, -0.05), (292, 0.28, 0.2), (332, 0.28, 0.0)):
        m.tube([ring(a, 1.3, 0.55), ring(a, 1.62, 0.36), ring(a, 1.74, l)], [s, s, s * 0.95], PINK, sides=10, tex="goo", c2="#D8127E", soft="i")
        m.ball(ring(a, 1.72, l), s * 1.08, PINK, tex="goo", c2="#D8127E", soft="i")
    p, r = at((0, 0, -0.05))
    m.cyl(p, 0.8, 0.3, MOUTH, rot=r, sides=10, bevel=0, tex="glow")
    p, r = at((0, 0.22, 0.16))
    m.ball(p, (0.34, 0.32, 0.16), "#FF6B8F", rot=r, detail=1)
    p, r = at((0, -1.08, 0.5))  # bridge of icing between the eyes
    m.ball(p, (0.5, 0.42, 0.34), PINK, rot=r, detail=1, tex="goo", c2="#D8127E")
    for i in range(9):
        a = 90 + i * 40
        p = ring(a, 0.52, 0.5)
        q = Vector(ring(a, 0.1, 0.6)) - Vector(p)
        m.cone(p, 0.17, 0.5 if i % 2 == 0 else 0.36, "#FFF3D2", rot=aim(q), sides=5, tex="bone")
    for s, k in ((-1, 0.48), (1, 0.42)):
        m.eye(ring(90 - s * 30, 1.22, 0.66), k, look=(0, 1, 0.8), iris="#17B8C9", lid="#B8107A", angry=True)
    for i, a in enumerate((18, 355, 330, 300, 270, 238, 210, 185, 160)):
        rr = 1.12 + (0.22 if i % 2 else -0.05)
        off = at((math.cos(math.radians(a)) * (rr - 1.12), -math.sin(math.radians(a)) * (rr - 1.12), 0.6))[0]
        n = Vector(off) - Vector(at((0, 0, 0))[0])
        sprinkle(m, ring(a, rr, 0.33 + 0.45), n, i * 67, SPRINKLES[i % 4])
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.55, 0, 0.75))
        m.ball((s * 0.66, 0.35, 0.27), (0.44, 0.66, 0.32), CHOCO, tex="skin", c2="#5A2438", soft="l")
        m.ball((s * 0.6, 0.08, 0.72), (0.34, 0.34, 0.5), d, tex="bone", c2=d2, soft="l")


@S.model(tris=1100)
def Jawbreaker(m):
    w, t, t2 = "#FFFFFF", TEAL, "#0C86A8"
    m.piece("Body", joint=(0, 0, 0.9))
    m.ball((0, -0.1, 2.05), 1.3, t, tex="skin", c2=t2, soft="b")
    for a in (-40, 0, 40):  # white candy bands wrapped front to back
        rad = 1.3 * math.cos(math.radians(a)) - 0.02
        m.torus((1.3 * math.sin(math.radians(a)), -0.1, 2.05), rad, 0.15 if a else 0.19, w if a else CHERRY, rot=(0, 90, 0), sides=32, ring=6, tex="skin", c2="#FFB8CE" if a else "#A80F3C", soft="b")
    m.eye((-0.52, 0.9, 2.62), 0.47, iris="#FF7A12", lid=t2, angry=True)
    m.eye((0.52, 0.92, 2.58), 0.42, iris="#FF7A12", lid=t2, angry=True)
    m.ball((0, 1.08, 1.84), (0.95, 0.42, 0.42), MOUTH, detail=1, tex="glow")
    fangs(m, (0, 1.32, 2.08), 1.2, 4, 0.38, bow=0.2)
    m.piece("Jaw", joint=(0, -0.7, 1.35))
    m.lathe((0, 0.3, 0.72), [(0.55, -0.12), (1.15, 0.05), (1.5, 0.45), (1.5, 0.75), (1.25, 0.8), (1.1, 0.5)], CHERRY, sides=14, tex="skin", c2="#A80F3C")
    m.cyl((0, 0.3, 1.2), 1.25, 0.12, MOUTH, sides=10, bevel=0, tex="glow")
    m.ball((0.1, 0.95, 1.3), (0.5, 0.55, 0.16), "#FF6B8F", detail=1)
    for a, h, r in ((90, 0.45, 0.2), (62, 0.6, 0.24), (118, 0.6, 0.24), (32, 0.85, 0.28), (148, 0.85, 0.28), (4, 0.45, 0.2), (176, 0.45, 0.2)):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        m.cone((ca * 1.36, 0.3 + sa * 1.36, 1.42 + h / 2), r, h, "#FFF3D2", rot=(-6 * sa, 6 * ca, 0), sides=5, tex="bone")
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.6, 0, 0.8))
        m.ball((s * 0.72, -0.05, 0.27), (0.46, 0.54, 0.32), LEMON, tex="skin", c2="#FF8A1F", soft="l")
        m.ball((s * 0.6, 0, 0.7), (0.32, 0.32, 0.42), t2, tex="skin", c2="#0A5C8C", soft="l")


@S.model(tris=1100)
def Lollipunk(m):
    y, o = LEMON, PINK
    at = frame((0, 0.1, 2.75), (-58, 0, 0))  # local Z = out of the face, local -Y = up
    m.piece("Body", joint=(0, -0.1, 0.95))
    p, r = at((0, 0, 0))
    m.cyl(p, 1.5, 0.66, y, rot=r, sides=28, bevel=0.22, tex="skin", c2="#FFA81F", soft="b")
    pts = [at((math.cos(math.radians(i * 40)) * (0.05 + 1.2 * i / 27), math.sin(math.radians(i * 40)) * (0.05 + 1.2 * i / 27), -0.35))[0] for i in range(28)]
    m.tube(pts, 0.17, o, curve=False, tex="skin", c2="#D8127E", soft="b")  # back swirl, melted into the disc
    pts = []
    for i in range(19):  # front swirl coils around the eye: 1.5 turns
        a, rr = math.radians(90 + i * 30), 0.72 + 0.48 * i / 18
        pts.append(at((math.cos(a) * rr, -0.06 + math.sin(a) * rr, 0.35))[0])
    m.tube(pts, 0.14, o, sides=5, curve=False, tex="skin", c2="#D8127E")
    for i in range(7):  # mohawk of giant sprinkles
        a = 90 + (i - 3) * 17
        h = 1.3 - 0.1 * abs(i - 3)
        d = Vector(at((math.cos(math.radians(a)), -math.sin(math.radians(a)), 0))[0]) - Vector(at((0, 0, 0))[0])
        c = Vector(at((0, 0, 0))[0]) + d * (1.35 + h * 0.4)
        capsule(m, c, d, 0.23, h, (TEAL, CHERRY, GRAPE)[i % 3], sides=6, tex="skin")
    m.eye(at((0, -0.12, 0.42))[0], 0.66, look=(0, 1, 0.8), iris=TEAL)
    p, r = at((0, 0.95, 0.46), (0, 0, 12))
    m.ball(p, (0.64, 0.31, 0.26), MOUTH, rot=r, detail=1, tex="glow")
    p, r = at((0.08, 1.08, 0.62), (0, 0, 12))
    m.ball(p, (0.3, 0.14, 0.1), "#FF6B8F", rot=r, detail=1)
    for x, h in ((-0.42, 0.28), (-0.15, 0.3), (0.15, 0.52), (0.44, 0.28)):
        q = Vector(at((x, 0.78 + x * 0.2, 0.62))[0])
        d = Vector((0, 0.72, -0.69))
        m.cone(q + d * h * 0.36, 0.12 if h < 0.5 else 0.14, h, "#FFF3D2", rot=aim(d), sides=5, tex="bone")
    m.tube([(0, 0.3, 2.1), (0, 0.05, 1.5), (0, -0.05, 0.85)], 0.2, "#FFFFFF", sides=8, curve=False, tex="bone", c2="#FFC2DC")
    for s in (-1, 1):  # cellophane twist as a bow tie
        m.cone((s * 0.52, 0.42, 1.52), 0.46, 0.85, TEAL, rot=(0, -s * 90, 0), sides=6, tex="crystal", c2="#0C86A8", smooth=False)
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.12, -0.05, 1.0))
        m.tube([(s * 0.1, -0.05, 1.05), (s * 0.5, 0, 0.4)], 0.17, "#FFFFFF", sides=6, curve=False, tex="bone", c2="#FFC2DC")
        m.ball((s * 0.55, 0.22, 0.3), (0.42, 0.66, 0.34), GRAPE, tex="skin", c2="#4B1FB0", soft="l")
        m.ball((s * 0.52, -0.02, 0.55), (0.34, 0.34, 0.3), GRAPE, tex="skin", c2="#4B1FB0", soft="l")


@S.model(tris=1100)
def Cupquake(m):
    g, g2 = "#9A45F5", "#D42BC8"
    m.piece("Body", joint=(0, 0, 0.7))
    m.lathe((0, 0, 0), [(0.75, 0.42), (0.92, 0.46), (1.32, 1.62), (1.1, 1.7)], TEAL, sides=28, tex="skin", c2="#0C86A8", soft="b")
    for i in range(11):
        a = math.radians(i * 360 / 11 + 12)
        c, k = math.cos(a), math.sin(a)
        m.tube([(c * 0.93, k * 0.93, 0.48), (c * 1.33, k * 1.33, 1.62)], 0.1, "#FFFFFF", tex="skin", c2="#A8F0E2", soft="b", curve=False)
    ropes = []
    for start, col, col2 in ((0, g, g2), (180, "#DDB4FF", "#B45CF5")):  # two-tone piped icing hair; starts at the sides, clear of the mouth
        pts, rad = [], []
        for i in range(20):
            t = i / 19
            a = math.radians(start + i * 31)
            rr = 0.98 * (1 - max(0, t - 0.12) / 0.88) ** 0.85
            pts.append((math.cos(a) * rr, math.sin(a) * rr, 1.86 + 1.7 * t))
            rad.append(0.47 - 0.25 * t)
        m.tube(pts, rad, col, tex="goo", c2=col2, soft="i")
        ropes.append((pts, rad))
    m.cone((0, 0, 2.4), 0.85, 1.9, g, sides=16, tex="goo", c2=g2, soft="i")
    m.ball((0, 0, 3.3), (0.46, 0.46, 0.4), g, tex="goo", c2=g2, soft="i")
    m.ball((0.02, 0, 3.78), 0.42, CHERRY, detail=1, tex="skin", c2="#A80F3C")
    m.tube([(0, 0, 4.05), (0.12, -0.1, 4.4), (0.42, -0.15, 4.6)], [0.07, 0.07, 0.09], "#3FA82E", sides=4, curve=False)
    for s, k in ((-1, 0.46), (1, 0.42)):
        m.eye((s * 0.5, 0.92, 2.62), k, look=(0, 1, 0.8), iris="#FF8A12", lid="#6A22C4", angry=True)
    m.ball((0, 1.28, 1.54), (0.68, 0.32, 0.36), MOUTH, detail=1, tex="glow")
    m.ball((0.05, 1.46, 1.36), (0.32, 0.2, 0.12), "#FF6B8F", detail=1)
    fangs(m, (0, 1.46, 1.8), 0.9, 5, 0.38, bow=0.14)
    for i, (w, k) in enumerate(((0, 0.5), (0, 5.4), (0, 7.6), (0, 10.2), (1, 1.2), (1, 3.6), (1, 6.2), (1, 12.6), (0, 14.5))):  # sprinkles sit on the ropes
        pts, rad = ropes[w]
        j, f = int(k), k % 1
        p = Vector(pts[j]).lerp(Vector(pts[j + 1]), f)
        n = Vector((p.x, p.y, 0)).normalized() + Vector((0, 0, 0.55))
        sprinkle(m, p + n.normalized() * rad[j] * 0.93, n, i * 55, (LEMON, "#1FDCC8", "#FFFFFF")[i % 3])
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 0.5, 0, 0.75))
        m.ball((s * 0.58, 0.25, 0.28), (0.42, 0.62, 0.32), CHOCO, tex="skin", c2="#5A2438", soft="l")
        m.ball((s * 0.52, 0, 0.62), (0.32, 0.32, 0.4), CHOCO, tex="skin", c2="#5A2438", soft="l")


@S.model(tris=1100)
def Cottonfang(m):
    b, b2, k, k2 = "#3FB4FF", "#7A6BFF", "#FF4FB0", "#C42BE0"
    m.piece("Body", joint=(0, 0, 0.9))
    for x, y, z, r, c in ((0, -0.35, 1.7, 1.05, 0), (-0.8, -0.1, 1.75, 0.62, 0), (0.8, -0.1, 1.75, 0.62, 0), (-0.62, -0.95, 1.75, 0.66, 1), (0.62, -0.95, 1.7, 0.66, 0), (0, -1.35, 1.95, 0.6, 1),
                          (-0.45, -0.35, 2.5, 0.6, 0), (0.5, -0.5, 2.45, 0.62, 1), (0, 0.1, 2.35, 0.6, 0), (0, 0.35, 1.25, 0.65, 1)):
        m.ball((x, y, z), r, k if c else b, tex="fur", c2=k2 if c else b2, ts=0.7, soft="b")
    m.ball((0, 0.95, 1.85), (0.74, 0.72, 0.72), "#A65A2E", tex="skin", c2="#6E2A3C", soft="f")
    for s in (-1, 1):
        m.ball((s * 0.95, 0.65, 2.0), (0.36, 0.14, 0.2), "#A65A2E", rot=(0, s * 25, 0), tex="skin", c2="#6E2A3C", soft="f")
        m.eye((s * 0.5, 1.2, 2.4), 0.34, iris="#7A2BE8", lid=k2, lid_open=0.28)
        m.tube([(s * 0.5, 0.45, 2.55), (s * 1.0, 0.35, 2.95), (s * 1.45, 0.65, 2.75), (s * 1.42, 1.0, 2.35)], [0.27, 0.24, 0.17, 0.0], LEMON, sides=6, tex="shell", c2="#FF7A12")
    m.ball((0, 1.5, 1.7), (0.74, 0.45, 0.5), "#E0A066", tex="skin", c2="#B8623A", soft="m")
    m.ball((0, 1.84, 1.6), (0.62, 0.32, 0.36), MOUTH, detail=1, tex="glow")
    fangs(m, (0, 1.94, 1.92), 0.7, 2, 0.5, d=(0, 0.5, -0.86), r=0.2, vary=0, color="#FFFFFF")
    for s in (-1, 1):
        for f in (1, -1):
            m.piece("Leg" + ("B" if f < 0 else "") + ("L" if s < 0 else "R"), joint=(s * 0.55, f * 0.61 - 0.49, 1.15))
            m.lathe((s * 0.6, f * 0.61 - 0.49, 0), [(0.2, 0.0), (0.24, 0.05), (0.38, 0.95), (0.34, 1.3), (0.2, 1.5)], "#FFFFFF", sides=8, tex="shell", c2=CHERRY, ts=0.9)


@S.model(tris=1100)
def Licorash(m):
    c, c2, ink = "#F0203F", "#8E0F4A", "#5A2060"
    m.piece("Body", joint=(0, 0, 1.2))
    at = frame((0, -0.75, 1.55), (14, 0, 0))  # the abdomen is a coiled liquorice wheel, flat side up
    p, r = at((0, 0, 0))
    m.cyl(p, 0.98, 0.62, ink, rot=r, sides=24, bevel=0.2, tex="skin", c2="#2E0F45", soft="b")
    for z in (0.3, -0.05):
        pts = [at((math.cos(math.radians(i * 40)) * (0.2 + 0.88 * i / 22), math.sin(math.radians(i * 40)) * (0.2 + 0.88 * i / 22), z))[0] for i in range(23)]
        m.tube(pts, 0.145, c, tex="skin", c2=c2, soft="b")
    p, _ = at((0, 0, 0.42))
    m.ball(p, 0.26, LEMON, detail=1, tex="glow")
    m.ball((0, 0.6, 1.45), (0.82, 0.74, 0.72), c, tex="skin", c2=c2, soft="h")
    for s in (-1, 1):  # six eyes: two real ones and four glowing beads
        m.eye((s * 0.34, 1.1, 1.75), 0.36, look=(0, 1, 0.85), iris="#17C9B4")
        m.ball((s * 0.2, 0.72, 2.15), 0.2, LEMON, detail=1, tex="glow")
        m.ball((s * 0.62, 0.7, 1.95), 0.16, LEMON, detail=1, tex="glow")
    m.ball((0, 1.22, 1.2), (0.52, 0.24, 0.24), MOUTH, detail=1, tex="glow")
    for s in (-1, 1):
        m.cone((s * 0.26, 1.42, 1.18), 0.15, 0.52, "#FFFFFF", rot=(205, 0, 0), sides=5, tex="bone")
    for s in (-1, 1):
        for n, legs in (("", ((26, 1.0), (0, 0.92))), ("B", ((-24, 0.95), (-54, 1.05)))):
            m.piece("Leg" + n + ("L" if s < 0 else "R"), joint=(s * 0.45, 0.05 if not n else -0.35, 1.3))
            for a, k in legs:
                x, y = math.cos(math.radians(a)) * s, math.sin(math.radians(a))
                o = 0.05 if not n else -0.35
                m.tube([(x * 0.45, o + y * 0.3, 1.3), (x * 1.45 * k, o + y * 1.45 * k, 2.15), (x * 2.35 * k, o + y * 2.35 * k, 0.0)], [0.2, 0.21, 0.12], c, sides=5, tex="shell", c2=ink, ts=0.8)


@S.model(tris=1100)
def ChocoChunk(m):
    c, c2, foil, f2 = "#A4582B", "#5E2338", "#E8EEF8", "#8FA8D8"
    m.piece("Body", joint=(0, 0, 1.0))
    at = frame((0, 0, 1.0), (14, 0, 0))  # the bar leans back so its face looks up
    p, r = at((0, -0.1, 0))  # one corner is bitten off
    m.plate(p, [(-1.18, 0), (1.18, 0), (1.18, 2.4), (0.96, 2.46), (0.84, 2.74), (0.58, 2.76), (0.46, 3.08), (0.2, 3.12), (0.08, 3.5), (-1.18, 3.5)], 0.75, "#8C4624", rot=r, bevel=0.06, tex="skin", c2=c2)
    for x, z, w, h in ((-0.58, 3.02, 1.02, 0.84), (-0.58, 2.1, 1.06, 0.9), (0.58, 1.98, 1.06, 0.72), (-0.58, 1.22, 1.06, 1.0), (0.58, 1.22, 1.06, 1.0)):
        p, r = at((x, 0.3, z))
        m.box(p, (w, 0.62, h), c, rot=r, bevel=0.17, tex="skin", c2=c2)
    for x, z, h in ((-0.58, 2.95, 0.9), (-0.58, 2.0, 0.9), (0.58, 1.9, 0.8)):
        p, r = at((x, -0.42, z))
        m.box(p, (1.04, 0.4, h), c, rot=r, bevel=0.16, tex="skin", c2=c2)
    for s, k, z in ((-1, 0.44, 2.16), (1, 0.4, 2.08)):
        p, _ = at((s * 0.5, 0.62, z))
        m.eye(p, k, look=(0, 1, 0.75), iris="#8A3FE8")
        p, r = at((s * 0.52, 0.74, z + 0.54))
        m.box(p, (0.86, 0.5, 0.2), "#FFB52E", rot=(r[0], s * -20, 0), bevel=0, tex="skin", c2="#E0701A")
    p, r = at((0, 0.6, 1.34))
    m.ball(p, (0.84, 0.28, 0.32), MOUTH, rot=r, detail=1, tex="glow")
    fangs(m, at((0, 0.76, 1.6))[0], 1.2, 4, 0.36, bow=0.1)
    p, r = at((0, 0.1, 0.2))
    m.box(p, (2.62, 1.3, 1.1), PINK, rot=r, bevel=0.16, tex="cloth", c2="#B01A9A")
    p, r = at((0, 0.1, 0.12))  # label stripe
    m.box(p, (2.72, 1.4, 0.2), "#FFF1CF", rot=r, bevel=0, tex="cloth", c2="#FFD08A")
    zig = [(-1.34, -0.3), (1.34, -0.3), (1.34, 0.15), (1.0, 0.5), (0.68, 0.1), (0.34, 0.42), (0, 0.08), (-0.34, 0.46), (-0.68, 0.1), (-1.0, 0.44), (-1.34, 0.15)]
    p, r = at((0, -0.55, 0.72))
    m.plate(p, zig, 0.2, foil, rot=(r[0] + 10, 0, 0), tex="crystal", c2=f2)
    for x, yaw, h in ((-1.0, 16, 0.44), (-0.34, -16, 0.52), (0.34, 16, 0.42), (1.0, -16, 0.52)):  # crumpled foil: every torn strip catches the light differently
        p, r = at((x, 0.76, 0.72))
        m.plate(p, [(-0.37, -0.3), (0.37, -0.3), (0.37, 0.12), (0.04, h), (-0.37, 0.1)], 0.2, foil, rot=(r[0] - 10, 0, yaw), tex="crystal", c2=f2)
    for s in (-1, 1):
        p, r = at((s * 1.32, 0.1, 0.72))
        m.plate(p, [(-0.7, -0.3), (0.7, -0.3), (0.7, 0.25), (0.35, 0.6), (0, 0.2), (-0.35, 0.55), (-0.7, 0.25)], 0.2, foil, rot=(r[0], s * 10, 90), tex="crystal", c2=f2)
    for s in (-1, 1):
        n = "L" if s < 0 else "R"
        m.piece("Arm" + n, joint=(s * 1.15, 0.05, 2.5))
        m.box((s * 1.5, 0.2, 2.2), (0.62, 0.62, 1.05), c, rot=(18, s * -28, 0), bevel=0.12, tex="skin", c2=c2)
        m.box((s * 1.8, 0.62, 1.55), (0.85, 0.95, 0.8), c, rot=(10, 0, s * -10), bevel=0.17, tex="skin", c2=c2)
        m.piece("Leg" + n, joint=(s * 0.62, 0, 0.95))
        m.box((s * 0.66, 0.02, 0.68), (0.95, 0.95, 0.8), foil, bevel=0, taper=0.85, tex="crystal", c2=f2)
        m.box((s * 0.68, 0.2, 0.24), (1.0, 1.4, 0.48), c, bevel=0.14, tex="skin", c2=c2)


def gumdrop(m, loc, r, color, d=(0, 0, 1), sides=8, c2=None):
    m.lathe(loc, [(r, -0.1 * r), (r * 0.95, r * 0.45), (r * 0.6, r * 0.95), (0, r * 1.12)], color, rot=aim(d), sides=sides, tex="goo", c2=c2 or shade(color, 0.7), ts=1.3)


def icing(m, pts, r, soft="", sides=5, color=ICING):
    m.tube(pts, r, color, sides=sides, curve=False, tex="skin", c2=ICING2, soft=soft)


@S.model(tris=2000)
def Gingerbrute(m):
    c, c2 = "#E08A35", "#A8431A"
    kw = dict(tex="bone", c2=c2, ts=0.8)
    m.piece("Body", joint=(0, 0, 2.2))
    m.box((0, -0.15, 4.3), (4.7, 2.0, 2.5), c, rot=(-8, 0, 0), bevel=0.8, soft="b", **kw)
    m.box((0, 0, 2.7), (3.1, 1.7, 2.0), c, bevel=0.65, soft="b", **kw)
    m.ball((0, 0.55, 3.5), (1.5, 0.75, 1.3), c, soft="b", **kw)
    zz = [(-1.5, -0.4), (-1.52, 0.3), (-1.3, 0.84), (-0.85, 0.98), (-0.42, 1.12), (0, 1.12), (0.42, 1.12), (0.85, 0.98), (1.3, 0.84), (1.52, 0.3), (1.5, -0.4), (0.9, -0.82), (0, -0.84), (-0.9, -0.82), (-1.5, -0.4)]
    icing(m, [(x, y, 2.35 + (0.24 if i % 2 else -0.1)) for i, (x, y) in enumerate(zz)], 0.16, sides=4)
    gumdrop(m, (0, 1.2, 3.1), 0.36, "#2FD13C", (0, 1, 0.3), c2="#0E9A6A")
    gumdrop(m, (0, 1.12, 4.0), 0.36, CHERRY, (0, 1, 0.45), c2="#A80F6C")
    icing(m, [(0.75, 1.2, 3.2), (1.2, 1.0, 3.85), (1.65, 0.85, 4.5)], 0.13)  # frosting scar
    for x, y, z in ((0.93, 1.18, 3.48), (1.22, 1.06, 3.9), (1.5, 0.96, 4.3)):
        icing(m, [(x - 0.32, y, z + 0.2), (x + 0.32, y - 0.06, z - 0.2)], 0.11)
    m.piece("Head", joint=(0, 0.3, 5.1))
    m.ball((0, 0.7, 6.15), (1.4, 0.95, 1.35), c, rot=(-15, 0, 0), soft="h", **kw)
    m.ball((0, 1.1, 5.5), (1.15, 0.85, 0.7), c, soft="h", **kw)
    for s, k in ((-1, 0.58), (1, 0.5)):
        m.eye((s * 0.56, 1.55, 6.5), k, look=(0, 1, 0.8), iris="#2FB53C")
    icing(m, [(-1.2, 1.05, 7.38), (-0.6, 1.45, 7.16), (0, 1.75, 6.86), (0.6, 1.45, 7.06), (1.2, 1.05, 7.24)], 0.2)
    m.ball((0, 1.78, 5.62), (0.92, 0.3, 0.42), MOUTH, detail=1, tex="glow")
    fangs(m, (0, 1.96, 5.95), 1.35, 5, 0.5, bow=0.16, color="#FFFFFF")
    fangs(m, (0, 1.92, 5.3), 0.9, 2, 0.5, d=(0, -0.2, 1), r=0.2, vary=0, color="#FFFFFF")
    for s in (-1, 1):
        n = "L" if s < 0 else "R"
        m.piece("Arm" + n, joint=(s * 2.0, 0, 5.0))
        m.ball((s * 2.45, 0, 4.85), (0.98, 0.95, 0.98), c, soft="a", **kw)
        m.tube([(s * 2.5, 0, 4.7), (s * 3.15, 0.35, 3.4), (s * 3.05, 0.95, 2.2)], [0.8, 0.72, 0.95], c, soft="a", **kw)
        m.box((s * 3.0, 1.15, 1.55), (1.95, 1.8, 1.8), c, rot=(-15, 0, 0), bevel=0.6, soft="a", **kw)
        ring = [(s * 3.1 + math.cos(a) * 0.86, 0.66 + math.sin(a) * 0.82, 2.8 + 0.38 * math.sin(a) + (0.13 if i % 2 else -0.13)) for i, a in enumerate([math.radians(k * 36) for k in range(11)])]
        icing(m, ring, 0.17, sides=4)
        for k, col in ((-1, "#8A3FE8"), (0, LEMON), (1, PINK)) if s < 0 else ((-1, "#17C9B4"), (0, CHERRY), (1, "#2FD13C")):
            gumdrop(m, (s * 3.0 + k * 0.62, 1.95, 1.72), 0.36, col, (0, 1, 0.55), sides=7)
        m.piece("Leg" + n, joint=(s * 0.8, 0, 2.1))
        m.box((s * 0.95, 0.1, 1.22), (1.45, 1.5, 2.3), c, bevel=0.5, soft="l", **kw)
        m.ball((s * 1.0, 0.4, 0.52), (0.95, 1.2, 0.5), c, soft="l", **kw)


@S.model(tris=2000)
def Popsicrush(m):
    b, b2, w, w2, k, k2 = "#2A86FF", "#6A35F0", "#FFFFFF", "#A8E4FF", "#FF2E4E", "#D0127A"
    m.piece("Body", joint=(0, 0, 2.0))
    m.box((0, 0, 2.62), (3.35, 1.85, 1.85), k, bevel=0.45, tex="goo", c2=k2, soft="k")
    m.box((0, 0, 4.0), (3.6, 2.0, 1.5), w, bevel=0.35, tex="goo", c2=w2, soft="w")
    m.box((-0.75, 0, 5.5), (2.3, 2.1, 2.1), b, bevel=0.4, tex="goo", c2=b2, soft="b")
    m.box((0.9, 0, 4.85), (2.0, 2.1, 1.3), b, bevel=0.35, tex="goo", c2=b2, soft="b")
    m.cyl((-0.75, 0, 6.35), 1.15, 2.1, b, rot=(90, 0, 0), sides=24, bevel=0.45, tex="goo", c2=b2, soft="b")
    m.box((-0.38, 0, 6.6), (1.3, 2.1, 1.86), b, bevel=0.45, tex="goo", c2=b2, soft="b")
    bite = []  # one big bite out of the corner with three tooth marks: pale ice between two thin blue skins
    for i in range(13):
        t = i / 12
        q = 0.34 * math.sin(math.pi * t) + 0.15 * abs(math.sin(3 * math.pi * t))
        bite.append((0.3 + 1.6 * t - 0.76 * q, 7.3 - 1.75 * t - 0.65 * q))
    for y in (-0.98, 0.98):
        m.plate((0, y, 0), [(-0.2, 7.2)] + bite + [(1.9, 5.0), (-0.2, 5.0)], 0.2, b, tex="goo", c2=b2)
    m.plate((0, 0, 0), [(x - 0.06, z - 0.05) for x, z in bite] + [(1.8, 5.0), (-0.4, 5.0), (-0.4, 7.12)], 1.8, "#EAFBFF", tex="goo", c2="#A6E0FF", ts=0.7)
    for x, h in ((-1.25, -0.12), (-0.42, 0)):  # moulded ridges over the dome
        m.tube([(x, 0.95, 6.8), (x, 1.07, 7.08 + h), (x, 0.9, 7.42 + h), (x, 0.5, 7.57 + h), (x, -0.5, 7.57 + h), (x, -0.9, 7.42 + h), (x, -1.07, 7.05 + h), (x, -1.06, 5.0)], 0.15, "#1B5FE0", sides=5, curve=False, tex="goo", c2="#3A2AC8")
    for x, y, z0, z1, r, c, c2_, g in ((-1.4, 0.98, 5.0, 3.9, 0.32, b, b2, "b"), (-0.72, 1.02, 5.0, 4.35, 0.3, b, b2, "b"), (1.3, 1.0, 5.0, 3.65, 0.34, b, b2, "b"), (0.6, 1.02, 5.0, 4.3, 0.3, b, b2, "b"),
                                       (-0.35, 1.02, 3.6, 2.5, 0.32, w, w2, "w"), (0.55, 1.02, 3.6, 2.9, 0.26, w, w2, "w"), (-1.35, 0.9, 3.6, 2.75, 0.28, w, w2, "w"), (1.4, 0.9, 3.6, 2.4, 0.3, w, w2, "w"),
                                       (-1.0, -1.0, 5.0, 3.9, 0.34, b, b2, "b"), (0.8, -1.0, 5.0, 4.2, 0.34, b, b2, "b"), (0, -1.0, 3.6, 2.6, 0.34, w, w2, "w")):
        m.tube([(x, y * 0.86, z0), (x, y, z1)], [r * 0.8, r], c, sides=10, curve=False, tex="goo", c2=c2_, soft=g)
        m.ball((x, y, z1), (r * 1.15, r * 1.1, r * 1.3), c, tex="goo", c2=c2_, soft=g)
    m.eye((-0.78, 1.0, 6.45), 0.68, look=(0, 1, 0.75), iris="#FF7A12", lid=b2, sad=True)
    m.eye((0.58, 1.05, 6.12), 0.52, look=(0, 1, 0.75), iris="#FF7A12", lid=b2, sad=True)
    m.ball((0, 1.05, 5.2), (1.25, 0.34, 0.52), MOUTH, detail=2, tex="glow")
    m.ball((0.15, 1.28, 4.95), (0.62, 0.2, 0.2), "#FF6B8F", detail=1)
    fangs(m, (0, 1.22, 5.62), 1.9, 6, 0.55, bow=0.14, color="#E4FAFF")
    fangs(m, (0, 1.22, 4.78), 1.2, 3, 0.45, d=(0, -0.1, 1), color="#E4FAFF", bow=0.1)
    for s in (-1, 1):
        n = "L" if s < 0 else "R"
        m.piece("Arm" + n, joint=(s * 1.6, 0, 5.3))
        m.tube([(s * 1.55, 0, 5.3), (s * 2.45, 0.2, 4.5), (s * 2.6, 0.95, 3.5)], [0.68, 0.55, 0.6], b, tex="goo", c2=b2, soft="a")
        m.ball((s * 2.6, 1.15, 3.25), (0.85, 0.85, 0.8), b, tex="goo", c2=b2, soft="a")
        m.tube([(s * 2.4, 0.2, 4.5), (s * 2.55, 0.0, 3.6)], [0.4, 0.22], b, tex="goo", c2=b2, soft="a")
        if s > 0:  # its own lolly stick, used as a club
            at = frame((2.75, 1.3, 3.2), (40, 35, 0))
            out = [(-0.46, -1.2), (-0.26, -1.6), (0.26, -1.6), (0.46, -1.2), (0.72, 2.7), (0.5, 3.3), (0, 3.5), (-0.5, 3.3), (-0.72, 2.7)]
            p, r = at((0, 0, 0))
            m.plate(p, out, 0.36, "#F2C078", rot=r, bevel=0.08, tex="wood", c2="#B8702E")
            p, r = at((0, 0, 1.75))
            m.ball(p, (0.98, 0.6, 0.62), k, rot=r, tex="goo", c2=k2, soft="c")
            p, r = at((-0.55, 0.1, 2.3))
            m.ball(p, (0.36, 0.42, 0.55), k, rot=r, tex="goo", c2=k2, soft="c")
        m.piece("Leg" + n, joint=(s * 0.85, 0, 2.1))
        m.tube([(s * 0.85, 0, 2.3), (s * 0.95, 0.05, 1.2), (s * 1.0, 0.1, 0.4)], [0.8, 0.62, 0.8], k, tex="goo", c2=k2, soft="l")
        m.ball((s * 1.05, 0.25, 0.3), (1.15, 1.3, 0.3), k, tex="goo", c2=k2, soft="l")


def twist(m, pts, r, colors, turns, soft, steps=26, tex="skin", c2s=None):
    """Rope of candy strands wound around a path: canes, marshmallow twists. One soft group per strand keeps the stripes crisp."""
    pts = [Vector(p) for p in pts]
    path = []
    for i in range(steps + 1):  # Catmull-Rom resample
        u = i / steps * (len(pts) - 1)
        k = min(int(u), len(pts) - 2)
        t = u - k
        p0, p1, p2, p3 = pts[max(k - 1, 0)], pts[k], pts[k + 1], pts[min(k + 2, len(pts) - 1)]
        path.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
    x = Vector((1, 0.01, 0.02))
    frames = []
    for i in range(steps + 1):
        d = (path[min(i + 1, steps)] - path[max(i - 1, 0)]).normalized()
        x = (x - d * x.dot(d)).normalized()
        frames.append((x.copy(), d.cross(x)))
    for n, c in enumerate(colors):
        line = []
        for i, (q, (x, y)) in enumerate(zip(path, frames)):
            a = 2 * math.pi * (n / len(colors) + turns * i / steps)
            line.append(q + (x * math.cos(a) + y * math.sin(a)) * r * 0.42)
        m.tube(line, r * 0.68, c, sides=10, curve=False, tex=tex, c2=(c2s or [None] * 9)[n], soft=soft + str(n))


def dollop(m, loc, r, color=ICING, d=(0, 0, 1), sides=6, c2=ICING2):
    m.lathe(loc, [(r, -0.1 * r), (r * 1.02, r * 0.35), (r * 0.55, r * 0.9), (0, r * 1.7)], color, rot=aim(d), sides=sides, tex="skin", c2=c2, ts=2)


@S.model(tris=5500, res=1024)
def KingCavity(m):
    def tier(at, r, h, color, c2, key, drips, tex="skin", ts=1.5, icing_c=ICING, icing_2=ICING2, seed=0):
        """Cake drum with its own coat of dripping icing (separate soft group, so the edge stays crisp)."""
        p, rot = at((0, 0, h / 2))
        m.lathe(p, [(r * 0.94, -h / 2), (r, -h / 2 + 0.2), (r, h / 2 - 0.2)], color, rot=rot, sides=28, tex=tex, c2=c2, ts=ts)
        p, rot = at((0, 0, h - 0.05))
        m.cyl(p, r + 0.16, 0.7, icing_c, rot=rot, sides=36, bevel=0.28, tex="skin", c2=icing_2, ts=1.5, soft=key)
        for i in range(drips):
            a = 2 * math.pi * (i + 0.5 * (seed % 2)) / drips
            k = (0.55, 0.25, 0.42, 0.18, 0.5, 0.32, 0.22)[(i * 3 + seed) % 7] * h
            if key == "i2" and math.sin(a) > 0.55:  # short drips above the mouth
                k = 0.14 * h
            w = r * math.pi / drips * 0.62
            c, q = math.cos(a) * (r + 0.05), math.sin(a) * (r + 0.05)
            m.tube([at((c, q, h - 0.2))[0], at((c, q, h - k))[0]], [w * 0.9, w * 0.72], icing_c, sides=10, curve=False, tex="skin", c2=icing_2, ts=1.5, soft=key)
            m.ball(at((c, q, h - k))[0], (w * 0.86, w * 0.86, w * 1.05), icing_c, tex="skin", c2=icing_2, ts=1.5, soft=key)

    # bottom tier: polka-dot chocolate
    m.piece("Body", joint=(0, 0, 2.2))
    at = frame((0, -0.2, 1.7))
    tier(at, 4.2, 3.2, "#9A4E26", LEMON, "i1", 13, tex="spots", ts=2.0, icing_c=TEAL, icing_2="#0C7FC4")
    for i in range(11):
        a = math.radians(140 + i * 26)
        loc = at((math.cos(a) * 3.85, math.sin(a) * 3.85, 3.45))[0]
        if i % 2:
            m.ball(loc, 0.5, CHERRY, detail=1, tex="skin", c2="#A80F3C")
        else:
            dollop(m, loc, 0.62)
    m.cyl((0, 1.85, 5.16), 2.35, 0.4, MOUTH, sides=16, bevel=0, tex="glow")  # throat, seen when the jaw drops
    # middle tier: the mouth
    m.piece("Extra", joint=(0, 0, 5.8))
    at = frame((0, -0.2, 4.8), (-3, 2, 0))
    tier(at, 3.45, 5.1, PINK, "#C21BB0", "i2", 11, seed=1)
    p, rot = at((0, 2.7, 2.35))
    m.ball(p, (2.75, 1.25, 1.75), MOUTH, rot=rot, detail=2, tex="glow")
    cream, rot_brown = "#FFF3D2", "#8A5228"
    for a, w, h, kind, col in ((155, 0.56, 1.25, "c", cream), (124, 0.8, 1.9, "corn", None), (90, 0.72, 1.0, "b", cream), (56, 0.8, 1.9, "corn", None), (25, 0.56, 1.25, "c", cream)):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        d = Vector((ca * 0.35, 0.42, -0.9)).normalized()
        q = Vector(at((ca * 2.75, 0.95 + sa * 3.0, 4.05))[0])
        if kind == "b":
            m.box(q + d * h * 0.42, (w * 1.7, 0.6, h), col, rot=(24, 0, a - 90), bevel=0.14, tex="bone", c2="#8A5A2A")
        elif kind == "c":
            m.cone(q + d * h * 0.4, w, h, col, rot=aim(d), sides=6, tex="bone", c2="#8A5A2A")
        else:
            candy_corn(m, q, d, w, h)
    m.ball(at((0, 3.45, 5.15))[0], 0.7, CHERRY, detail=2, tex="skin", c2="#A80F3C")
    # top tier: eyes and crown
    m.piece("Head", joint=(0, 0, 9.9))
    at = frame((0.1, -0.35, 9.7), (-4, -4, 0))
    tier(at, 2.55, 3.1, "#19BFE0", "#5A4BE8", "i3", 9, seed=2, icing_c="#FF4FA6", icing_2="#D8127E")
    for s, k in ((-1, 1.3), (1, 1.08)):
        m.eye(at((s * 1.2, 2.45, 1.75))[0], k, look=(0, 1, 0.8), iris="#8A3FE8")
    for sgn, z in ((-1, 0.16), (1, 0)):  # chocolate brows, resting on top of the eyes
        m.tube([at((sgn * x, y, h + z))[0] for x, y, h in ((2.35, 1.2, 3.62), (1.4, 2.1, 3.45), (0.14, 2.8, 2.8))], [0.36, 0.48, 0.42], "#8E4A22", sides=7, tex="skin", c2="#5A2438")
    wafer = dict(tex="skin", c2="#F0901E", ts=1.5)
    p, rot = at((0, 0, 3.75))
    m.lathe(p, [(1.95, -0.5), (2.08, 0.5), (1.8, 0.5), (1.6, -0.3)], "#FFC659", rot=rot, sides=18, **wafer)
    p, rot = at((0, 0, 3.5))
    m.lathe(p, [(1.75, 0), (1.6, 0.6), (0.9, 1.0), (0, 1.1)], CHERRY, rot=rot, sides=14, tex="cloth", c2="#A80F6C")
    for i in range(7):
        a = 90 + i * 360 / 7
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        h = 2.5 if i % 7 in (0, 2, 5) else 2.0
        p, rot = at((ca * 1.98, sa * 1.98, 3.9))
        b2 = frame(p, rot)
        p, rot = b2((0, 0, 0), (0, 0, a - 90))
        q = frame(p, rot)
        p, rot = q((0, 0, 0), (-10, 0, 0))
        m.plate(p, [(-0.86, -0.1), (0.86, -0.1), (0.78, 0.75), (0, h), (-0.78, 0.75)], 0.3, "#FFC659", rot=rot, bevel=0.07, **wafer)
        flat = frame(p, rot)
        if i in (0, 1, 6):  # caramel lattice on the three front points
            for lean in (-34, 34):
                q, e = flat((0, 0.17, 0.72), (0, lean, 0))
                m.box(q, (0.16, 0.12, 1.35), "#C8701E", rot=e, bevel=0, tex="skin", c2="#8E3A1A")
        tip = flat((0, 0, h + 0.05))[0]
        m.ball(tip, 0.46, (CHERRY, LEMON, "#2FD13C", GRAPE, PINK, "#FF8A1F", TEAL)[i], detail=1, tex="goo")
    p, rot = at((0, 2.2, 4.25))
    m.ball(p, (0.42, 0.24, 0.5), "#FF2E4E", rot=rot, detail=1, tex="crystal", c2="#A80F6C")
    # jaw: a slab of cake hanging open under the mouth, bearded with whipped cream
    m.piece("Jaw", joint=(0, 0.6, 5.6))
    m.lathe((0, 2.1, 4.45), [(1.5, -0.5), (2.6, 0.0), (3.0, 0.7), (3.0, 1.2), (2.65, 1.3), (2.45, 0.95)], PINK, sides=20, tex="skin", c2="#C21BB0", ts=1.5)
    m.cyl((0, 2.1, 5.35), 2.55, 0.3, MOUTH, sides=16, bevel=0, tex="glow")
    m.ball((0.2, 3.0, 5.5), (1.2, 1.75, 0.45), "#FF5A8C", rot=(6, 0, -6), detail=2, tex="glow")
    for a, w, h, kind, col in ((160, 0.56, 1.1, "c", cream), (124, 0.7, 0.95, "b", cream), (90, 0.66, 1.4, "c", cream), (55, 0.7, 0.85, "b", rot_brown), (20, 0.56, 1.2, "c", cream)):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        d = Vector((-ca * 0.1, -0.18, 1)).normalized()
        q = Vector((ca * 2.78, 2.1 + sa * 2.78, 5.55))
        if kind == "b":
            m.box(q + d * h * 0.42, (w * 1.7, 0.6, h), col, rot=(0, (a - 90) * 0.15, a - 90), bevel=0.14, tex="bone", c2="#8A5A2A")
        elif kind == "c":
            m.cone(q + d * h * 0.4, w, h, col, rot=aim(d), sides=6, tex="bone", c2="#8A5A2A")
        else:
            candy_corn(m, q, d, w, h)
    for a, l, r in ((90, 3.2, 0.72), (68, 2.5, 0.66), (112, 2.6, 0.66), (46, 1.9, 0.6), (134, 1.9, 0.6), (24, 1.2, 0.5), (156, 1.2, 0.5)):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        x, y = ca * 2.75, 2.1 + sa * 2.75
        m.tube([(x, y, 5.15), (x * 1.06, y + 0.35 * sa, 5.1 - l * 0.45), (x * 0.95, y + 0.45 * sa, 5.1 - l * 0.8), (x * 0.95 + (0.35 if ca < 0.02 else -0.35), y + 0.75 * sa, 5.1 - l)], [r, r * 0.95, r * 0.6, 0.12], "#FFFFFF", sides=10, tex="shell", c2="#E8C4F0", ts=2.5, soft="w")
    # left arm: marshmallow twist with a truffle fist
    m.piece("ArmL", joint=(-3.3, 0, 7.8))
    twist(m, [(-3.1, 0, 7.7), (-4.9, 0.5, 7.0), (-5.7, 1.5, 5.4), (-5.7, 2.4, 4.2)], 0.92, [PINK, "#FFFFFF"], 1.6, "a", c2s=["#C21BB0", "#FFC2DC"])
    fist(m, (-5.7, 2.9, 3.5), -1)
    # right arm: the same twist, gripping a candy-cane sceptre
    m.piece("ArmR", joint=(3.3, 0, 7.6))
    twist(m, [(3.1, 0, 7.7), (4.9, 0.3, 7.2), (5.8, 1.2, 6.2), (5.9, 2.2, 5.6)], 0.92, [PINK, "#FFFFFF"], 1.4, "a", c2s=["#C21BB0", "#FFC2DC"])
    fist(m, (5.9, 2.7, 5.3), 1)
    twist(m, [(6.0, 3.4, 1.0), (6.0, 3.1, 4.5), (6.0, 2.8, 8.2), (6.0, 2.6, 10.8), (6.7, 2.7, 12.4), (8.0, 2.9, 12.6), (8.8, 3.1, 11.4), (8.7, 3.2, 10.6)], 0.74, ["#FFFFFF", CHERRY], 4.5, "cane", steps=60, c2s=["#FFC2DC", "#A80F3C"])
    for s in (-1, 1):
        m.piece("Leg" + ("L" if s < 0 else "R"), joint=(s * 1.9, 0, 2.3))
        m.tube([(s * 1.9, -0.1, 2.6), (s * 2.0, 0, 1.0)], [1.25, 1.2], GRAPE, sides=12, curve=False, tex="skin", c2="#D42BC8", soft="l")
        m.ball((s * 2.1, 0.7, 0.86), (1.55, 2.1, 0.84), GRAPE, tex="skin", c2="#D42BC8", soft="l")


def candy_corn(m, q, d, w, h):
    """Tooth made of three stacked candy bands."""
    d = Vector(d).normalized()
    for k0, k1, col in ((-0.1, 0.36, "#FFD21F"), (0.36, 0.7, "#FF7A12"), (0.7, 1.0, "#FFFFFF")):
        r0, r1 = w * (1 - max(k0, 0) * 0.95), w * (1 - k1) * 0.95
        prof = [(r0, 0), (r1 if k1 < 1 else 0, (k1 - k0) * h)]
        m.lathe(Vector(q) + d * k0 * h, prof, col, rot=aim(d), sides=7, tex="skin", c2=shade(col, 0.8))


def fist(m, c, s):
    m.ball(c, (1.35, 1.25, 1.2), CHOCO, tex="skin", c2="#5A2438", soft="f")
    for i, k in enumerate((-0.9, -0.3, 0.3, 0.9)):
        m.ball((c[0] + k * 0.95, c[1] + 0.95, c[2] + 0.1), (0.42, 0.55, 0.6), CHOCO, tex="skin", c2="#5A2438", soft="f")
        gumdrop(m, (c[0] + k * 0.95, c[1] + 1.05, c[2] + 0.6), 0.36, (LEMON, "#2FD13C", TEAL, CHERRY)[i], (0, 0.6, 1), sides=6)
    m.ball((c[0] - s * 1.15, c[1] + 0.55, c[2] - 0.1), (0.5, 0.75, 0.5), CHOCO, tex="skin", c2="#5A2438", soft="f")


S.run()
