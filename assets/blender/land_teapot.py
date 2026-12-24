"""Landmark of Teapot Terrace: a giant teapot pouring into a cup, with two ways up to the flat knob on its lid.
Left: the three plates of a gold cake stand. Right: sugar cubes, a cup turned over, a tower of cups."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *

WHITE, COB, ROSE, GOLD = "#F8FBFF", "#2F5FD0", "#FF9BB5", "#FFC93C"
china = dict(tex="plain", c2="#C9D8F6")
cobalt = dict(tex="plain", c2="#1E3A9C")
rose_ = dict(tex="skin", c2="#F0608E", ts=4)
gold_ = dict(tex="metal", c2="#D98A1E", ts=2)
tea_ = dict(tex="goo", c2="#8A3F14", ts=3)
TEA, LEMON, BERRY = "#D07A2A", "#FFE45E", "#E8386E"
lemon_ = dict(tex="skin", c2="#F5B92E", ts=4)
berry_ = dict(tex="goo", c2="#A01050", ts=4)


def scallop(n, r, depth, x=0.0, y=0.0, per=3):
    return [polar(r * (1 - depth * (1 - math.sin(math.pi * (i % per) / per)) ** 1.5), 360 * i / (n * per), x, y) for i in range(n * per)]


def scaled(poly, k, x=0.0, y=0.0):
    return [(x + (a - x) * k, y + (b - y) * k) for a, b in poly]


def band(m, outer, inner, z, color, **kw):
    bm = bmesh.new()
    a, b = [[bm.verts.new((*p, z)) for p in q] for q in (inner, outer)]
    n = len(a)
    for i in range(n):
        bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    return face_up(m)


def leaf(r0, r1, w, a, x=0.0, y=0.0):
    mid = r0 + (r1 - r0) * 0.6
    return turned([(r0, 0), (mid, -w / 2), (r1, 0), (mid, w / 2)], a, x, y)


def bloom(m, x, y, z, r, c=ROSE, leaves=True):
    if leaves:
        for a in (126, 246, 6):
            decal(m, leaf(r * 0.4, r * 1.6, r * 0.62, a, x, y), z, COB, **cobalt)
    pts = [polar(r * k, 90 + 72 * (i + d), x, y) for i in range(5) for d, k in ((-0.5, 0.52), (-0.24, 0.98), (0.24, 0.98))]
    decal(m, pts, z + 0.03, c, tex="plain", c2="#F0608E")
    decal(m, ngon(6, r * 0.3, x, y), z + 0.06, GOLD, tex="plain")


def plate(m, x, y, z, r, foot, n=10, th=1.4, ring=COB):
    """Scalloped plate with its flat top at z."""
    o = scallop(n, r, 0.075, x, y)
    loft(m, [(scaled(o, foot / r, x, y), z - th), (o, z - 0.35), (scaled(o, 0.98, x, y), z)], WHITE, **china)
    band(m, scaled(o, 0.975, x, y), scaled(o, 0.91, x, y), z + 0.03, GOLD, tex="plain", c2="#F0A828")
    band(m, ngon(16, r * 0.62, x, y), ngon(16, r * 0.55, x, y), z + 0.03, ring, tex="plain")
    for i in range(n):
        decal(m, leaf(r * 0.67, r * 0.87, r * 0.17, 360 * (i + 0.5) / n, x, y), z + 0.03, ring, tex="plain")


def cup(m, x, y, z, h, r, color, col, a, side=1, n=14):
    """Closed cup body; side = -1 stands on its rim. a = direction of the handle."""
    prof = [(0.55, 0), (0.62, 0.08), (0.86, 0.36), (0.97, 0.75), (1, 1)]
    P = [(r * q, h * t) for q, t in prof] if side > 0 else [(r * q, h * (1 - t)) for q, t in prof[::-1]]
    m.lathe((x, y, z), P, color, sides=n, **col)
    H = [(0.84, 0.3), (1.25, 0.32), (1.42, 0.58), (1.25, 0.84), (0.95, 0.8)]
    m.tube([(*polar(r * q, a, x, y), z + h * (t if side > 0 else 1 - t)) for q, t in H], r * 0.105, GOLD, sides=6, curve=False, **gold_)


def around(m, x, y, prof, n, w, color, turn=0.0, lift=0.1, **kw):
    """Painted leaves standing on a round body: prof = three (radius, z) from low to high."""
    for i in range(n):
        a = turn + 360 * i / n
        (r0, z0), (r1, z1), (r2, z2) = prof
        d = math.degrees(w / 2 / r1)
        patch(m, [(*polar(r0 + lift, a, x, y), z0), (*polar(r1 + lift, a + d, x, y), z1), (*polar(r2 + lift, a, x, y), z2), (*polar(r1 + lift, a - d, x, y), z1)],
              color[i % len(color)] if isinstance(color, tuple) else color, up=(*polar(1, a), 0.2), tex="plain", **kw)


@landmark
def LandmarkTeapot(m):
    # lace doily under everything
    o = [polar(r, 7.5 * i + 3.75) for i, r in enumerate([20.6, 21.7, 21.7, 20.6] * 12)]
    loft(m, [(o, 0), (scaled(o, 0.985), 0.5)], WHITE, **china)
    decal(m, ngon(32, 19.0), 0.53, "#8FB2F2", tex="cloth", c2="#7299E6", ts=4)
    band(m, ngon(32, 19.2), ngon(32, 18.6), 0.56, COB, **cobalt)
    for i in range(24):
        decal(m, leaf(19.5, 20.7, 0.9, 15 * i + 7.5 + 7.5), 0.53, (COB, ROSE)[i % 2], tex="plain")

    # ---------------- the teapot
    px, py = 1.6, -7.6
    N = 20
    body = [(5.6, 0.4), (6.2, 1.2), (5.8, 1.8), (8.4, 4.0), (9.5, 7.2), (9.2, 10.2), (7.6, 13.2), (5.6, 15.2)]
    m.lathe((px, py, 0), body[:3], GOLD, sides=N, **gold_)
    m.lathe((px, py, 0), body[2:], WHITE, sides=N, **china)
    m.lathe((px, py, 0), [(9.2, 6.4), (9.75, 6.6), (9.8, 8.0), (9.3, 8.3)], COB, sides=N, smooth=False, **cobalt)
    around(m, px, py, ((9.75, 6.75), (9.8, 7.3), (9.75, 7.85)), 20, 1.3, GOLD, turn=9)
    around(m, px, py, ((9.35, 8.7), (9.2, 10.4), (7.7, 12.9)), 10, 2.6, (COB, ROSE), lift=0.16)
    around(m, px, py, ((9.3, 6.0), (8.7, 4.8), (7.2, 3.0)), 10, 2.0, (ROSE, COB), lift=0.16)
    m.lathe((px, py, 0), [(5.3, 14.6), (6.1, 15.0), (6.1, 15.6), (5.4, 15.9)], GOLD, sides=N, smooth=False, **gold_)
    m.lathe((px, py, 0), [(5.6, 15.6), (5.3, 16.8), (4.0, 18.2), (2.4, 19.0)], COB, sides=N, **cobalt)
    around(m, px, py, ((5.35, 16.5), (4.9, 17.2), (3.9, 18.1)), 8, 1.5, WHITE, lift=0.14)
    m.lathe((px, py, 0), [(2.6, 18.7), (2.2, 19.4), (2.6, 20.0)], GOLD, sides=12, **gold_)
    # flat knob = the summit
    plate(m, px, py, 21.6, 5.4, 2.6, n=10, th=1.9, ring=ROSE)
    bloom(m, px, py, 21.63, 1.7)
    step(m, px, py, 21.6, 3.6)
    # handle to the back left, spout to the back right
    def at(a, r, z):
        return (*polar(r, a, px, py), z)
    A = 158
    m.tube([at(A, 7.6, 12.8), at(A, 10.6, 14.6), at(A, 13.4, 13.6), at(A, 14.4, 10.2), at(A, 13.0, 6.6), at(A, 9.0, 4.8)], [0.9, 1.05, 1.1, 1.1, 1.05, 0.9], COB, sides=7, **cobalt)
    B = -28
    m.tube([at(B, 8.0, 5.2), at(B, 11.6, 6.6), at(B, 13.6, 10.0), at(B, 14.9, 13.6)], [2.9, 2.3, 1.7, 1.45], WHITE, sides=9, **china)
    m.tube([at(B, 14.6, 12.9), at(B, 15.2, 14.3)], [1.75, 1.95], GOLD, sides=9, curve=False, **gold_)
    e = at(B, 15.0, 14.36)
    decal(m, ngon(8, 1.35, e[0], e[1]), 14.62, TEA, **tea_)
    # the tea falls into a waiting cup
    qx, qy = polar(17.6, B, px, py)
    m.tube([at(B, 15.0, 14.3), at(B, 16.6, 14.7), at(B, 17.5, 12.4), (qx, qy, 4.0)], [0.95, 0.85, 0.75, 0.85], TEA, sides=6, **tea_)
    m.lathe((qx, qy, 0), [(2.2, 0.4), (3.2, 1.0), (2.4, 1.2)], WHITE, sides=12, **china)
    m.lathe((qx, qy, 0), [(1.6, 1.0), (2.6, 2.4), (3.0, 4.4), (2.6, 4.4), (2.45, 3.9)], ROSE, sides=12, **rose_)
    decal(m, ngon(12, 2.5, qx, qy), 3.95, TEA, **tea_)

    # ---------------- left way up: cake stand with three plates round a gold pole
    sx, sy = -11.5, 9.5
    m.lathe((sx, sy, 0), [(3.6, 0.4), (3.4, 1.1), (1.3, 2.0), (0.7, 3.2)], COB, sides=12, **cobalt)
    m.tube([(sx, sy, 2.4), (sx, sy, 23.0)], 0.6, GOLD, sides=7, curve=False, **gold_)
    m.torus((sx, sy, 24.3), 1.35, 0.36, GOLD, rot=(90, 0, 35), sides=12, ring=5, **gold_)
    for x, y, z, ring in ((-17.4, 8.6, 7.6, COB), (-8.7, 14.4, 12.6, ROSE), (-8.2, 4.5, 17.4, COB)):
        plate(m, x, y, z, 5.55, 2.2, n=9, th=1.3, ring=ring)
        bloom(m, x, y, z + 0.03, 1.4, c=ROSE if ring == COB else LEMON)
        step(m, x, y, z, 3.5)
        d = Vector((x - sx, y - sy))
        mid = Vector((sx, sy)) + d * 0.5
        m.tube([(sx, sy, z - 5.0), (mid.x, mid.y, z - 4.4), (sx + d.x * 0.92, sy + d.y * 0.92, z - 1.1)], [0.42, 0.5, 0.5], GOLD, sides=5, **gold_)
        m.lathe((sx, sy, z - 5.0), [(0.65, -0.6), (1.05, 0), (0.65, 0.6)], ROSE, sides=8, **rose_)

    # ---------------- right way up: sugar, cup turned over, tower of cups
    x, y = 4.6, 14.6
    chunk(m, turned(rect(8.0, 8.0), 0, x, y), 0.4, 4.2, WHITE, ch=0.3, drop=0.3, tex="bone", c2="#CFDCF4", ts=5)
    bloom(m, x, y, 4.23, 1.7, leaves=False)
    step(m, x, y, 4.2, 3.6)
    B1 = ("#E9B46C", dict(tex="bone", c2="#C07A34", ts=5))
    chunk(m, turned(rect(3.6, 3.6), 24, -1.6, 16.6), 0.4, 4.0, B1[0], ch=0.25, drop=0.25, **B1[1])
    chunk(m, turned(rect(3.2, 3.2), -18, 1.4, 20.0 - 1.4), 0.4, 3.4, WHITE, ch=0.25, drop=0.25, tex="bone", c2="#CFDCF4", ts=5)

    x, y = 15.4, 10.6
    m.lathe((x, y, 0), [(5.0, 0.4), (5.9, 1.1), (5.0, 1.5)], WHITE, sides=16, **china)
    cup(m, x, y, 1.3, 7.0, 5.1, ROSE, rose_, 75, side=-1, n=16)
    around(m, x, y, ((5.02, 2.0), (4.85, 3.6), (4.45, 5.4)), 8, 1.7, WHITE, lift=0.14)
    plate(m, x, y, 9.2, 5.6, 2.9, n=9, th=1.0)
    bloom(m, x, y, 9.23, 1.4)
    step(m, x, y, 9.2, 3.5)

    x, y = 15.5, -1.0
    m.lathe((x, y, 0), [(3.4, 0.4), (4.9, 1.2), (2.8, 1.6)], WHITE, sides=14, **china)
    cup(m, x, y, 1.4, 4.0, 4.2, COB, cobalt, 20)
    around(m, x, y, ((3.75, 2.9), (4.0, 3.9), (4.15, 4.9)), 8, 1.4, WHITE, lift=0.12)
    m.lathe((x, y, 0), [(3.9, 5.2), (4.9, 5.9), (2.8, 6.3)], WHITE, sides=14, **china)
    cup(m, x, y, 6.1, 4.0, 4.2, LEMON, lemon_, -60)
    around(m, x, y, ((3.75, 7.6), (4.0, 8.6), (4.15, 9.6)), 8, 1.4, ROSE, lift=0.12)
    m.lathe((x, y, 0), [(3.9, 9.9), (4.9, 10.6), (2.8, 11.0)], WHITE, sides=14, **china)
    m.lathe((x, y, 0), [(2.6, 10.8), (3.6, 12.2), (4.0, 14.2)], ROSE, sides=14, **rose_)
    plate(m, x, y, 15.4, 5.6, 3.8, n=9, th=1.3)
    bloom(m, x, y, 15.43, 1.4)
    step(m, x, y, 15.4, 3.5)

    # ---------------- left on the cloth: a teaspoon, macarons, berries
    with moved(m, (-3.4, 7.6, 0.55), (0, 0, 28)):
        m.tube([(-4.6, 0, 0.35), (-3.6, 0, 0.35), (1.6, 0, 0.45), (3.0, 0, 0.45)], [0.75, 0.6, 0.35, 0.5], GOLD, sides=6, curve=False, **gold_)
        with moved(m, (4.6, 0, 0.5), scale=(2.2, 1.45, 0.75)):
            m.lathe((0, 0, 0), [(0.75, -0.7), (1, 0.6), (0.85, 0.75), (0.6, 0.0)], GOLD, sides=12, **gold_)
    for x, y, r, c, k in ((-17.0, -5.4, 2.7, ROSE, rose_), (-14.6, -10.6, 2.5, LEMON, lemon_), (11.0, 17.6, 1.9, LEMON, lemon_)):
        m.lathe((x, y, 0.4), [(r * 0.86, 0), (r, r * 0.2), (r * 0.98, r * 0.45)], c, sides=12, **k)
        m.lathe((x, y, 0.4), [(r * 0.86, r * 0.42), (r * 0.86, r * 0.72)], WHITE, sides=12, tex="plain")
        m.lathe((x, y, 0.4), [(r * 0.98, r * 0.68), (r, r * 0.95), (r * 0.7, r * 1.25), (0, r * 1.35)], c, sides=12, **k)
    for x, y, r in ((-18.6, -0.4, 1.4), (-5.2, 19.0, 1.2), (8.6, 7.4, 1.3)):
        m.lathe((x, y, 0.4), [(r * 0.75, 0), (r, r * 0.5), (r * 0.6, r * 1.4), (0, r * 1.8)], BERRY, sides=9, **berry_)


S.run()
