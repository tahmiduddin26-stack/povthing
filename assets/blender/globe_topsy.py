"""Toy planet of Topsy Turvy: wavy coral chequer, houses standing on their roofs, umbrellas, keys, doors, clocks and a twisted chequer ribbon."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from topsy_env import *  # noqa: F403  helpers and colours of the kit
from globekit import *  # noqa: F403  last, so that S is the globe set


def headstand(m, w=5.0, h=8.6, wall=CREAM, wc2=CREAM2, roof=VIO, rc2=VIO2, lean=0.5, back=True):
    """Small house on its head, roof tip sunk in the ground."""
    z = h * 0.36
    flipped(m, 0, 0, -0.8, z, h, w * 0.3, w * 1.25, w * 0.92, w, shift=(lean, 0), wall=wall, wkw=dict(tex="skin", c2=wc2), roof=roof, rkw=dict(tex="scales", c2=rc2, ts=1.4), lip=YEL, lkw=gold_)
    loft(m, [(sq(w * 1.2), h - 0.1), (sq(w * 1.2), h + 0.6)], NAVY, **navy_)
    chequer(m, [(-w * 0.52, -w * 0.52), (w * 0.52, -w * 0.52), (w * 0.52, w * 0.52), (-w * 0.52, w * 0.52)], 3, h + 0.68, CREAM, odd=0, bow=0, **cream_)
    for a in (90, 270) if back else (90,):
        window(m, (lean * 0.5, (1 if a == 90 else -1) * w * 0.49, z + 0.7), a, w * 0.44, h * 0.42, roll=5, sill=False)


def ticker(m, r):
    """Clock without numbers standing on its rim, seen from the front and from above."""
    with moved(m, (0, 0, r * 0.85), (-52, 0, 0)):
        loft(m, [(ngon(10, r * 0.9), -1.2), (ngon(10, r), -0.6), (ngon(10, r), 0.8)], YEL, **gold_)
        loft(m, [(ngon(10, r * 0.8), 0.7), (ngon(10, r * 0.78), 1.0)], CREAM, **cream_)
        sheets(m, [turned(rect(r * 0.18, r * 0.1), 90 * i, *polar(r * 0.64, 90 * i)) for i in range(4)], 1.08, NAVY)
        sheets(m, [turned([(-0.2 * r, -0.08 * r), (0.6 * r, 0), (-0.2 * r, 0.08 * r)], 60)], 1.12, NAVY)
        sheets(m, [turned([(-0.2 * r, -0.1 * r), (0.45 * r, 0), (-0.2 * r, 0.1 * r)], 185)], 1.16, RED)


@S.model(tris=2300, res=1024)
def GlobeTopsy(m):
    g = Globe(m)

    def paint(p):
        p.base("#E06A56", "#C04A48", "plain", 1.6)
        d = p.d
        w = d + 0.075 * np.sin(d[:, [1, 2, 0]] * 9)  # bend the squares
        p.d = w / np.linalg.norm(w, axis=1)[:, None]
        i, k, e = p.grid(6)
        p.d = d
        p.layer(np.where(k == 1, e, -e), "#B8444A", "#98343F", soft=0.3)
        # wound-up floors, the first one is the bare spot for the arena
        for lat, lon, r, hand in ((50, 0, 14, 1), (-22, 28, 12, -1), (6, 150, 13, 1), (-30, -118, 12, -1)):
            x, y = p.flat(lat, lon)
            a = np.hypot(x, y)
            t = np.degrees(np.arctan2(y, x)) + hand * a * 6
            disc = r - a
            p.layer(disc, "#FFF6E4", "#EBCFAE", soft=0.3, rim=YEL, rimw=1.5, up=0.3)
            n = np.floor(a / r * 3.999)
            s = np.sin(np.radians(t * 5)) * np.where(n % 2 == 0, 1, -1)
            p.layer(np.minimum(s * a * 0.2, disc), NAVY, NAVY2, soft=0.15)
            p.layer(r * 0.13 - a, VIO, VIO2, soft=0.3)

    g.ball(paint)
    with g.at(88, 180, sink=0.2) as m:
        headstand(m, 6.4, 8.8, lean=0.7)
    for lat, lon, s, sp, c in ((14, 38, 1, 12, 0), (10, -62, 1.05, -14, 1), (6, 126, 1, 0, 2), (4, -152, 1, 20, 0), (-62, -20, 1, 180, 2)):
        with g.at(lat, lon, s, spin=sp) as m:
            col = ((CREAM, CREAM2, VIO, VIO2), (LIL, LIL2, RED, RED2), (YEL, YEL2, VIO, VIO2))[c]
            headstand(m, 4.8, 8.0, *col, lean=0.5 - 0.5 * c, back=False)
    with g.at(2, -18, spin=10) as m:  # umbrella on its tip
        beam(m, (0, 0, -1), (0, 0, 2), 0.5, 0.4, YEL)
        with moved(m, (0, 0, 1.6), (180, 0, 0)):
            brolly(m, 5.0, 2.6, ((YEL, YEL2), (NAVY, NAVY2)), n=8)
        crook(m, 1.6, 6.6, 0.32, 0.95)
    with g.at(-14, 92, spin=0) as m:  # and one the right way up
        beam(m, (0, 0, -1), (0, 0, 5.4), 0.4, 0.35, NAVY)
        with moved(m, (0, 0, 7.0)):
            brolly(m, 5.0, 2.8, ((VIO, VIO2), (CREAM, CREAM2)), n=6)
    with g.at(28, -92, spin=30, lean=12) as m:
        with moved(m, (0, 0, 5.6)):
            key(m, 6.4, 2.3, 1.1, teeth=0)
    with g.at(-12, -50, spin=-10) as m:
        ticker(m, 3.6)
    for lat, lon, sp, c, c2 in ((-32, 62, 8, RED, RED2), (-28, -88, 0, PINK, PINK2), (42, 92, 0, VIO, VIO2)):
        with g.at(lat, lon, spin=sp) as m:
            door(m, (0, 0, -0.6), 90, 5.0, 7.6, c, c2, roll=6, th=1.6, both=True, knob=False)
    with g.space() as m:  # ribbon with half a twist in every lap
        n = 26
        bmw = [[] for _ in range(n)]
        for i in range(n):
            a, t = 360 * i / n, 180 * i / n * 2
            for h, k in ((-2.3, -0.3), (2.3, -0.3), (2.3, 0.3), (-2.3, 0.3)):
                q = h * math.cos(rad(t)) - k * math.sin(rad(t))
                bmw[i].append((*polar(36.6 + q, a), h * math.sin(rad(t)) + k * math.cos(rad(t))))
        for odd, c, kw in ((0, CREAM, cream_), (1, NAVY, navy_)):
            bm = bmesh.new()
            for i in range(odd, n, 2):
                A, B = [[bm.verts.new(p) for p in bmw[j % n]] for j in (i, i + 1)]
                for j in range(4):
                    bm.faces.new((A[j], B[j], B[(j + 1) % 4], A[(j + 1) % 4]))
                bm.faces.new(A)
                bm.faces.new(B)
            m._add(bm, (0, 0, 0), (-36, 16, 0), c, smooth=False, **kw)
    g.done()


S.run()
