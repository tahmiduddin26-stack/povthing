"""Landmark of Topsy Turvy: a crooked mansion standing on its roof, real stairs winding round it from one odd perch to the next."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from topsy_env import *  # noqa: F403  helpers and colours of the kit
from landkit import *  # noqa: F403  last, so that S is the landmark set

big_ = dict(tex="skin", c2=CREAM2, ts=3)


def tread(m, x, y, w, d, z0, z1, i):
    """One stair block, solid from z0 up."""
    c, kw = ((LIL, dict(tex="skin", c2=LIL2, ts=2)), (VIO, vio_))[i % 2]
    m.box((x, y, (z0 + z1 - 0.5) / 2), (w, d, z1 - z0 - 0.5), c, bevel=0, **kw)
    chunk(m, rect(w + 0.3, d + 0.3, x, y), z1 - 0.55, z1, CREAM if i % 2 else NAVY, ch=0.1, drop=0.15, **(cream_ if i % 2 else navy_))


def framed(m, x, y, z, q, n=5, wide=1.1, turn=0):
    """Chequer floor in a golden frame at height z."""
    with moved(m, (x, y, 0), (0, 0, turn)):
        i = picture(m, q, z, wide=wide, deep=1.2, lite=True)
        loft(m, [(inset(ccw(q), 0.9), z - 2.0), (inset(i, -0.2), z - 1.0)], VIO, **vio_)
        loft(m, [(inset(i, -0.1), z - 1.3), (inset(i, -0.05), z)], CREAM, **cream_)
        chequer(m, i, n, z + 0.04)


@landmark
def LandmarkTopsy(m):
    # ground plate: a round piece of whirled floor
    chunk(m, ngon(20, 21.6), 0, 0.7, "#D9604F", ch=0.5, tex="skin", c2="#C04A48", ts=4)
    whirl(m, 0, 0, 0.74, (8, 13, 17.4, 20.6), 16, 11, color="#B8474A", tex="skin", c2="#A23C48")

    # ---- the mansion: roof tip in the ground, walls leaning, its floor is the highest place to stand
    X, Y = 0.0, -3.0
    loft(m, [(sq(9.5, X, Y), 0.5), (sq(9.5, X, Y), 1.3), (sq(8.3, X, Y), 1.7)], NAVY, **navy_)
    loft(m, [(sq(7.2, X, Y), 1.0), (sq(15.6, X, Y), 9.2)], "#C79AFF", tex="scales", c2=VIO2, ts=1.6)
    loft(m, [(sq(15.8, X, Y), 9.0), (sq(16.6, X, Y), 9.5), (sq(16.4, X, Y), 10.1), (sq(15.0, X, Y), 10.4)], YEL, **gold_)
    walls = [(sq(12.6, X, Y), 10.2), (sq(12.6, X + 0.5, Y), 13.2), (sq(13.0, X - 0.45, Y), 16.6), (sq(13.0, X, Y), 19.6)]
    loft(m, walls, CREAM, **big_)
    for z, w, sx in ((13.0, 13.1, 0.5), (16.4, 13.5, -0.4)):  # timber belts
        loft(m, [(sq(w, X + sx, Y), z), (sq(w, X + sx, Y), z + 0.55)], VIO, **vio_)
    for a in range(4):  # dormers in the roof, round end down
        with moved(m, (*polar(4.0, 90 * a + 90, X, Y), 1.9), (-27, 0, 90 * a)):
            m.plate((0, 0, 0), archway(4.6, 5.2, 5, True), 2.6, CREAM, **cream_)
            front(m, shrink(archway(4.6, 5.2, 5, True), 0.65), 1.34, YEL, tex="glow")
            front(m, rect(0.4, 3.9, 0, 2.6), 1.38, NAVY)
            front(m, rect(3.2, 0.4, 0, 3.0), 1.38, NAVY)
            m.box((0, 0.3, 5.3), (5.6, 3.2, 0.5), RED, bevel=0, tex="skin", c2=RED2)
    # front: the great door hangs from the floor above, a clock without numbers beside it
    door(m, (X - 2.6, Y + 6.5, 13.6), 90, 4.2, 6.0, RED, RED2, flip=True, roll=4, th=0.9)
    with moved(m, (X + 3.3, Y + 6.45, 15.4), (90, 0, 180)):
        loft(m, [(ngon(12, 2.9), 0), (ngon(12, 2.9), 0.5), (ngon(12, 2.6), 0.8)], YEL, **gold_)
        loft(m, [(ngon(12, 2.35), 0.4), (ngon(12, 2.3), 0.95)], CREAM, **cream_)
        for i in range(12):
            patch(m, [(*p, 1.0) for p in turned(rect(0.5 if i % 3 == 0 else 0.3, 0.28 if i % 3 == 0 else 0.17), 30 * i, *polar(1.9, 30 * i))], NAVY)
        patch(m, [(*p, 1.04) for p in turned([(-0.5, -0.15), (1.2, -0.22), (1.8, 0), (1.2, 0.22), (-0.5, 0.15)], 200)], NAVY)
        patch(m, [(*p, 1.08) for p in turned([(-0.4, -0.18), (0.7, -0.3), (1.3, 0), (0.7, 0.3), (-0.4, 0.18)], 320)], RED)
    window(m, (X - 2.9, Y + 6.35, 10.7), 90, 1.9, 2.0, roll=-5)
    window(m, (X + 3.0, Y - 6.5, 14.2), 270, 3.0, 4.2, roll=5, box=RED)
    window(m, (X - 3.0, Y - 6.5, 13.8), 270, 3.0, 4.6, roll=-4)
    window(m, (X + 6.6, Y + 2.6, 14.2), 0, 2.8, 4.2, roll=-5, box=RED)
    window(m, (X - 6.6, Y + 2.6, 14.0), 180, 2.8, 4.4, roll=5, box=RED)
    window(m, (X + 6.6, Y - 3.0, 11.0), 0, 2.2, 3.0, roll=5)
    # chimneys hang out of the roof, pots just off the ground
    for x, y, z in ((-6.0, 3.0, 1.6), (6.0, -9.0, 1.6), (-6.0, -9.0, 2.6)):
        with moved(m, (X + x, y, 0), (0, 0, 9)):
            loft(m, [(rect(2.3, 2.3), z + 1.5), (rect(2.3, 2.3), 9.2)], RED, tex="brick", c2=RED2, ts=2.4)
            loft(m, [(rect(2.9, 2.9), z + 1.0), (rect(2.9, 2.9), z + 1.8)], CREAM, **cream_)
            m.lathe((0, 0, z - 0.9), [(1.25, 0), (1.25, 0.5), (0.85, 0.7), (0.95, 2.0)], YEL, sides=6, smooth=False, tex="skin", c2=YEL2)
    framed(m, X, Y, 21.0, [(-7.4, -6.9), (6.9, -7.5), (7.5, 6.9), (-6.9, 7.3)], n=6, wide=1.3)
    step(m, X, Y, 21.0, 4.7)
    # umbrella planted on the top corner, and a floor lamp
    with moved(m, (6.0, -9.2, 0), (5, 5, 0)):
        m.tube([(0, 0, 20.6), (0, 0, 24.6)], [0.22, 0.22], NAVY, sides=5, curve=False, **navy_)
        with moved(m, (0, 0, 25.4)):
            brolly(m, 2.7, 1.4, ((RED, RED2), (CREAM, CREAM2)), n=6)
            m.lathe((0, 0, -0.1), [(0.2, 0), (0, 0.8)], YEL, sides=5, smooth=False, **gold_)

    # ---- 1: alarm clock lying on its back (front right)
    x, y, z = 12.4, 12.6, 4.0
    loft(m, [(ngon(16, 5.0, x, y), 0.5), (ngon(16, 5.8, x, y), 1.3), (ngon(16, 5.8, x, y), 3.2)], VIO, **vio_)
    hoop(m, [(ngon(16, 5.4, x, y), 2.8), (ngon(16, 6.1, x, y), 2.9), (ngon(16, 6.1, x, y), 3.75), (ngon(16, 5.8, x, y), 4.0), (ngon(16, 5.1, x, y), 4.0), (ngon(16, 5.0, x, y), 3.4)], YEL, **gold_)
    loft(m, [(ngon(16, 5.25, x, y), 3.2), (ngon(16, 5.2, x, y), 4.0)], CREAM, **cream_)
    spiral(m, 3.5, 4.03, LIL, 0.6, x, y, turns=2.5, n=20)
    sheets(m, [turned(rect(1.0 if i % 3 == 0 else 0.6, 0.5 if i % 3 == 0 else 0.3), 30 * i, *polar(4.4, 30 * i, x, y)) for i in range(12)], 4.05, NAVY)
    sheets(m, [turned([(-0.9, -0.28), (2.5, -0.42), (3.8, 0), (2.5, 0.42), (-0.9, 0.28)], 110, x, y)], 4.08, NAVY)
    sheets(m, [turned([(-0.7, -0.34), (1.4, -0.55), (2.6, 0), (1.4, 0.55), (-0.7, 0.34)], 215, x, y)], 4.11, RED)
    sheets(m, [ngon(8, 0.6, x, y)], 4.14, YEL, **gold_)
    for a in (22, 68):
        d = Vector(polar(1, a)).to_3d()
        e = tuple(math.degrees(q) for q in d.to_track_quat("Z", "Y").to_euler())
        m.lathe((*polar(6.1, a, x, y), 2.1), [(1.7, 0), (1.55, 0.6), (0.9, 1.2), (0, 1.35)], YEL, rot=e, sides=9, smooth=False, **gold_)
    step(m, x, y, z, 3.6)
    for i, (sx, h) in enumerate(((5.6, 5.4), (3.9, 6.8))):  # stairs on to 2
        tread(m, sx - 0.2, 14.4, 1.7, 5.4, 0.5, h, i)

    # ---- 2: small house on its head (front left)
    x, y, z = -2.2, 14.6, 8.4
    loft(m, [(sq(5.4, x, y), 0.5), (sq(5.4, x, y), 1.0)], NAVY, **navy_)
    flipped(m, x, y, 0.8, 3.6, 7.6, 4.4, 8.0, 6.6, 6.9, shift=(0.3, -0.2), rkw=dict(tex="scales", c2=VIO2, ts=1), roof="#C79AFF", lip=RED, lkw=dict(tex="skin", c2=RED2))
    door(m, (x - 1.4, y + 3.35, 4.0), 90, 2.2, 3.1, YEL, YEL2, flip=True, roll=4, th=0.7)
    window(m, (x + 1.6, y + 3.35, 4.1), 90, 1.7, 2.6, roll=-5)
    window(m, (x - 3.2, y, 4.1), 180, 2.0, 2.7, roll=4)
    framed(m, x, y, z, [(-4.9, -4.5), (4.5, -4.9), (4.9, 4.5), (-4.5, 4.8)], n=4, wide=0.95)
    step(m, x, y, z, 3.6)
    for i, (sx, h) in enumerate(((-8.0, 9.7), (-9.7, 11.0))):  # on to 3
        tread(m, sx + 0.1, 12.0, 1.7, 5.4, 0.5, h, i)

    # ---- 3: tower of two crooked storeys (left)
    x, y, z = -15.0, 9.4, 12.4
    loft(m, [(sq(5.2, x, y), 0.5), (sq(5.2, x, y), 1.0)], NAVY, **navy_)
    flipped(m, x, y, 0.8, 2.8, 6.4, 4.2, 7.0, 5.6, 6.0, turn=5, shift=(-0.3, 0.2), wall=LIL, wkw=dict(tex="skin", c2=LIL2, ts=3), lip=YEL, lkw=gold_)
    flipped(m, x, y, 6.2, 8.2, 11.4, 5.4, 7.8, 6.2, 6.6, turn=-4, shift=(0.3, 0), roof=RED, rkw=dict(tex="scales", c2=RED2, ts=0.9), lip=YEL, lkw=gold_)
    for h, k in ((3.1, 0), (8.4, 1)):
        window(m, (x + 0.2, y + 3.0 + 0.2 * k, h), 90, 1.8, 2.6, roll=(5, -4)[k])
        window(m, (x - 3.05 - 0.05 * k, y, h), 180, 1.8, 2.6, roll=(-5, 4)[k], box=RED)
    framed(m, x, y, z, [(-4.6, -4.9), (4.9, -4.5), (4.5, 4.8), (-4.8, 4.5)], n=4, wide=0.95)
    step(m, x, y, z, 3.6)
    for i, (sy, h) in enumerate(((3.6, 13.6), (1.9, 14.9))):  # on to 4
        tread(m, -15.4, sy - 0.1, 5.4, 1.7, 0.5, h, i)

    # ---- 4: fat chimney with a flared pot (left, behind)
    x, y, z = -15.4, -4.7, 16.2
    loft(m, [(sq(7.6, x, y, 6), 0.5), (sq(7.6, x, y, 6), 1.6)], CREAM, **cream_)
    loft(m, [(sq(6.2, x, y, 6), 1.4), (sq(5.8, x + 0.4, y, 3), 6), (sq(5.8, x - 0.2, y, -2), 11.4)], RED, tex="brick", c2=RED2, ts=2.6)
    loft(m, [(sq(7.2, x, y, -2), 11.0), (sq(7.2, x, y, -2), 12.0)], CREAM, **cream_)
    loft(m, [(ngon(14, 3.0, x, y), 11.8), (ngon(14, 3.3, x, y), 13.4), (ngon(14, 4.9, x, y), 14.6), (ngon(14, 5.4, x, y), 14.8), (ngon(14, 5.4, x, y), 15.9), (ngon(14, 5.15, x, y), 16.2)], YEL, tex="skin", c2=YEL2, ts=2)
    whirl(m, x, y, z + 0.06, (0, 1.6, 3.2, 4.9), 10, 18, color=CREAM, **cream_)
    whirl(m, x, y, z + 0.06, (0, 1.6, 3.2, 4.9), 10, 18, start=36)
    step(m, x, y, z, 3.55)
    window(m, (x + 0.2, y + 2.95, 5.0), 90, 2.0, 3.0, roll=5)
    window(m, (x - 2.75, y, 6.0), 180, 2.0, 3.0, roll=-5)
    for i, (sx, h) in enumerate(((-9.4, 17.8),)):  # last treads grow out of the wall
        m.box((sx + 0.9, -4.2, h - 1.1), (4.2, 3.4, 1.0), VIO, bevel=0, **vio_)
        chunk(m, rect(2.4, 4.8, sx, -4.2), h - 0.65, h, NAVY, ch=0.1, drop=0.15, **navy_)
        chunk(m, rect(2.2, 4.8, sx + 2.0, -4.2), h + 0.6, h + 1.4, CREAM, ch=0.1, drop=0.15, **cream_)

    # ---- 5: trunk of keys and doors: giant keyhole chest (right)
    x, y, z = 14.8, 0.6, 9.2
    chunk(m, sq(8.4, x, y, -3), 0.5, 1.3, NAVY, ch=0.2, **navy_)
    loft(m, [(sq(7.0, x, y, -3), 1.2), (sq(7.8, x + 0.2, y, 2), 4.6), (sq(7.2, x, y, 0), 8.0)], VIO, tex="wood", c2=VIO2, ts=3)
    for zz, w in ((2.2, 7.7), (6.4, 8.0)):
        loft(m, [(sq(w, x + 0.1, y, 0), zz), (sq(w, x + 0.1, y, 0), zz + 0.8)], YEL, **gold_)
    for az, out in ((0, 3.95), (90, 3.9)):
        with moved(m, (*polar(out, az, x + 0.1, y), 4.7), (0, 4, az - 90)):
            m.plate((0, 0, 0), [(a, b * 1.25) for a, b in ngon(10, 1.9)], 0.7, YEL, **gold_)
            front(m, keyhole(1.55), 0.4, NAVY)
    framed(m, x, y, z, [(-4.7, -4.8), (4.9, -4.5), (4.6, 4.8), (-4.8, 4.5)], n=4, wide=0.95, turn=-3)
    step(m, x, y, z, 3.5)
    tread(m, 14.6, 6.1, 5.4, 1.5, 0.5, 7.0, 1)  # from 1 up to 5
    for i, (sy, h) in enumerate(((-5.0, 10.8), (-6.7, 12.4))):  # on to 6
        tread(m, 14.8, sy - 0.1, 5.2, 1.7, 0.5, h, i)

    # ---- 6: wound-up column with a whirl floor (right, behind)
    x, y, z = 14.0, -12.8, 14.6
    loft(m, [(ngon(12, 4.0, x, y), 0.5), (ngon(12, 4.0, x, y), 1.4)], NAVY, **navy_)
    for k, (c, kw) in enumerate(((LIL, dict(tex="skin", c2=LIL2, ts=2)), (VIO, vio_))):  # two strands
        rings = []
        for i in range(9):
            t = 52 * i + 180 * k
            c0 = polar(1.15, t, x, y)
            rings.append([(*polar(2.05, t + 60 * j, *c0), 1.0 + 1.5 * i) for j in range(6)])
        sweep(m, rings, c, **kw)
    loft(m, [(ngon(14, 2.9, x, y), 12.0), (ngon(14, 5.2, x, y), 13.3), (ngon(14, 5.4, x, y), 13.5), (ngon(14, 5.4, x, y), 14.3), (ngon(14, 5.1, x, y), 14.6)], YEL, **gold_)
    whirl(m, x, y, z + 0.06, (0, 1.6, 3.2, 4.8), 10, -18, color=CREAM, **cream_)
    whirl(m, x, y, z + 0.06, (0, 1.6, 3.2, 4.8), 10, -18, start=36)
    step(m, x, y, z, 3.5)
    m.box((8.0, -9.4, 15.4), (3.2, 2.6, 1.0), VIO, bevel=0, **vio_)
    chunk(m, rect(2.6, 4.6, 8.4, -9.2), 15.8, 16.5, NAVY, ch=0.1, drop=0.15, **navy_)
    chunk(m, rect(2.0, 4.6, 7.4, -9.2), 17.6, 18.5, CREAM, ch=0.1, drop=0.15, **cream_)

    # ---- odds and ends: a key in the ground, an umbrella on its tip, a door that leads nowhere
    with moved(m, (6.4, 18.0, 4.7), (22, 10, 20)):
        key(m, 5.2, 1.7, 0.8, teeth=0)
    with moved(m, (-10.4, 17.0, 0.6), (-7, -8, 20)):
        m.lathe((0, 0, 0), [(0.3, 0), (0.45, 0.8), (0.2, 1.6)], YEL, sides=6, smooth=False, **gold_)
        with moved(m, (0, 0, 1.5), (0, 180, 0)):
            brolly(m, 3.0, 1.6, ((YEL, YEL2), (NAVY, NAVY2)), n=6)
        crook(m, 1.5, 5.2, 0.18, 0.6)
    door(m, (-3.6, -17.8, 0.5), 255, 3.6, 6.4, PINK, PINK2, roll=6, th=1.0, both=True)
    chunk(m, turned(rect(5.2, 3.0), -15, -3.6, -17.8), 0.5, 1.2, VIO, ch=0.15, **vio_)


S.run()
