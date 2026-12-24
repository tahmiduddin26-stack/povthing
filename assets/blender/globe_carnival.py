"""Globe of Wild Carnival: the whole planet is a big top, its roof pulled up to a peak, flaps round the hem, a fair all over it."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from globekit import *  # noqa: F403
import carnival_env as car
from carnival_env import BLUE, BULB, CREAM, GOLD, ORANGE, PINK, PLUM, RED, SECOND, gold_, look

HEM = 21.0  # latitude where the tent ends and the carpet begins
G = 16


def wedge_disc(m, r, n, cols, z, ts=1.0):
    for c in dict.fromkeys(cols):
        car.sheet(m, [[(0, 0, z), (*car.polar(r, 360 / n * i), z), (*car.polar(r, 360 / n * (i + 1)), z)] for i in range(n) if cols[i % len(cols)] == c], c, ts=ts)


def tub(m, r, h, cols, n=10, z=0.0):
    car.gores(m, [(r * 0.92, z - 1), (r * 0.82, z + h - 0.7)], cols, n)
    car.gores(m, [(r * 0.8, z + h - 0.9), (r, z + h)], (GOLD,), n, lid=GOLD)


def tent(m, r, h, a, b, n=8):
    car.gores(m, [(r * 0.85, -1.2), (r * 0.85, h * 0.4)], (a, b), n, turn=180 / n)
    car.shell(m, [car.ring3(car.ngon(n, k * r, turn=180 / n), z) for k, z in ((1.12, h * 0.36), (0.6, h * 0.56), (0.12, h))], lambda i, k: (a, b)[i % 2], base=PLUM)
    m.lathe((0, 0, h), [(0, -0.6), (0.75, 0), (0, 0.75)], GOLD, sides=6, **gold_)
    prism = [(0, -0.2, h + 0.4), (0, -0.2, h + 2.4), (2.6, -0.2, h + 1.4)]
    car.prism(m, prism, (0, 0.4, 0), a)


def door(m, y):
    car.patch(m, [(-1.5, y, 0), (1.5, y, 0), (1.5, y, 2), (0, y, 3.2), (-1.5, y, 2)], PLUM, up=(0, 1, 0))


@S.model(tris=2300, res=1024)
def GlobeCarnival(m):
    g = Globe(m)

    def shape(d):
        lat = np.degrees(np.arcsin(np.clip(d[:, 2], -1, 1)))
        up = np.clip((lat - 71) / 19, 0, 1)
        return R + 6.2 * up**1.5

    def paint(p):
        p.base("#A83A5A", "#7E2850", "plain", 1.8)
        # carpet: calm star rings
        for lat, w in ((-22, 1.1), (-40, 0.8), (-60, 1.1)):
            p.layer(w - np.abs(p.lat - lat), "#C75876", "#A8405C", soft=0.4, up=0.1)
        for lat, n, r, o in ((-31, 14, 3.2, 0), (-50, 9, 3.6, 12)):
            f = np.full(p.n, -9.0)
            for i in range(n):
                x, y = p.flat(lat, 360 / n * i + o)
                f = np.maximum(f, star_field(x, y, r))
            p.layer(f, "#E89A50", "#C4705E", soft=0.35, up=0.15)
        # hem of lamps
        p.layer(7.2 - np.abs(p.lat - (HEM - 15.0)), "#3F55E0", "#2A2FA8", soft=0.3, up=0.4, rim="#FFC23A", rimw=1.6)
        lamps = [(HEM - 15.0, 360 / 28 * i, 2.6) for i in range(28)]
        p.layer(p.discs(lamps), "#FFF6A0", "#FFC23A", tex="glow", soft=0.35, up=0.5, rim="#FFA42C", rimw=0.8)
        # big top
        cut = p.lat - HEM + 4
        a = (p.lon + 360) % 360 / 360 * G
        k = np.floor(a).astype(int) % 2
        e = (0.5 - np.abs(a % 1 - 0.5)) * 360 / G * np.cos(np.radians(p.lat))
        p.layer(cut, "#FFF0D0", "#F6CB92", soft=0.3, up=0.5)
        p.layer(np.minimum(np.where(k == 0, e, -e), cut), "#E8402F", "#B71C40", soft=0.3)
        p.layer(np.minimum(0.42 - e, cut), "#FFC23A", "#E8822A", soft=0.25, up=0.25, only=(p.lat < 84))
        p.layer(1.0 - np.abs(p.lat - 46), "#FFC23A", "#E8822A", soft=0.3, up=0.25)

    g.ball(paint, shape)

    with g.space() as m:  # flaps all round
        z = R * math.sin(math.radians(HEM))
        car.valance(m, car.ngon(24, R * math.cos(math.radians(HEM)) + 0.75), z + 0.9, 5.2, (GOLD, RED, CREAM, RED), flare=2.1, th=1.3, wide=0.97)
    with g.at(90, 0) as m:  # peak of the planet
        can(m, 1.5, 1.2, -1.2, 0.5, BLUE)
        m.lathe((0, 0, 1.3), [(0, -1.0), (1.35, -0.3), (1.0, 0.75), (0, 1.1)], GOLD, sides=7, **gold_)
        car.prism(m, [(0.2, -0.25, 1.9), (0.2, -0.25, 3.6), (3.4, -0.25, 2.7)], (0, 0.5, 0), RED)

    with g.at(8, -88, spin=90) as m:  # ferris wheel, seen flat from the front
        r, zc = 3.5, 4.8
        for s in (-1, 1):
            beam(m, (s * 2.6, 0, -1.2), (0, 0.0, zc), 0.6, 0.5, BLUE, sides=4)
        with car.moved(m, (0, 0, zc), (90, 0, 0)):
            car.hoop(m, [(car.ngon(12, r - 0.35), -0.45), (car.ngon(12, r + 0.35), -0.45), (car.ngon(12, r + 0.35), 0.45), (car.ngon(12, r - 0.35), 0.45)], GOLD, **gold_)
            for i in range(3):
                m.box((0, 0, 0), (2 * r, 0.5, 0.5), CREAM, rot=(0, 0, 60 * i), bevel=0)
            can(m, 0.9, 0.9, -0.8, 0.8, RED)
        for i, c in enumerate((RED, BLUE, PINK, ORANGE, RED, BLUE)):
            x, y = car.polar(r, 60 * i + 30)
            car.gores(m, [(0.65, zc + y - 0.95), (1.05, zc + y + 0.4)], (c,), 4, x=x, lid=CREAM, base=c)
    with g.at(4, 86, spin=-90) as m:  # second big top on the other edge
        tent(m, 4.6, 7.2, RED, CREAM)
        door(m, 4.0)
    with g.at(-14, 26) as m:  # carousel
        tub(m, 4.4, 1.6, (BLUE, CREAM))
        for i in range(4):
            x, y = car.polar(3.0, 90 * i + 45)
            beam(m, (x, y, 1.4), (x, y, 5.2), 0.35, 0.35, GOLD, sides=4)
        car.pole(m, 0, 0, 1.5, 5.2, 1.2, 3, (CREAM, PINK), sides=6)
        P = car.canopy(4.9)
        car.shell(m, [car.ring3(P, 4.7), car.ring3(P, 5.5), car.ring3([(a * 0.12, b * 0.12) for a, b in P], 7.9)], lambda i, k: GOLD if k == 0 else (RED, CREAM)[(i // 2) % 2], base=PLUM)
        m.lathe((0, 0, 8.1), [(0, -0.7), (0.8, 0), (0, 0.8)], GOLD, sides=6, **gold_)
    with g.at(-8, -34, spin=8) as m:  # popcorn
        side = [q for t in range(4) for q in car.turned([(-1.9 + 3.8 * i / 5, -1.9) for i in range(5)], 90 * t)]
        car.shell(m, [car.ring3([(a * 0.85, b * 0.85) for a, b in side], -1), car.ring3([(a * 1.25, b * 1.25) for a, b in side], 5)], lambda i, k: (RED, CREAM)[(i % 5) % 2], lid=CREAM)
        for i in range(5):
            x, y = car.polar(1.4 if i < 4 else 0, 90 * i + 45)
            m.lathe((x, y, 5.3 if i < 4 else 6.6), [(0, -1.3), (1.6, -0.3), (1.15, 0.9), (0, 1.4)], "#FFECD2", (15 * (i % 3 - 1), 12, 40 * i), 6, tex="skin", c2="#FFC45A")
    with g.at(-50, -8, lean=-14) as m:  # prize wheel lying towards the viewer
        tub(m, 2.4, 1.6, (RED, CREAM), 8)
        with car.moved(m, (0, 0, 4.7), (62, 0, 0)):
            wedge_disc(m, 3.2, 12, (RED, CREAM, BLUE, GOLD), 0.45)
            car.gores(m, [(3.6, -0.5), (3.7, 0.55), (3.1, 0.55), (3.1, 0.4)], (GOLD,), 12, base=GOLD)
            can(m, 0.9, 0.7, 0.3, 1.1, RED)
    with g.at(-38, 64) as m:  # circus ball
        tub(m, 2.9, 1.7, (BLUE, CREAM), 8)
        car.circus_ball(m, (0, 0, 4.4), 2.9, (RED, CREAM), n=8)
    with g.at(-34, -66) as m:  # stacked podiums
        tub(m, 3.8, 2.6, (RED, CREAM), 8)
        tub(m, 2.8, 2.4, (BLUE, CREAM), 8, z=2.5)
        car.star(m, 0, 0, 4.95, 1.9, RED)
    for lat, lon, cs in ((-15, 58, (RED, GOLD, BLUE)), (-16, -128, (PINK, GOLD, RED))):  # balloons
        with g.at(lat, lon) as m:
            for (x, y, z), c in zip(((0, 0, 7.4), (2.2, 0.8, 5.6), (-1.9, 1.2, 5.2)), cs):
                car.balloon(m, (x, y, z), 1.55, c, sides=6)
                beam(m, (0, 0, -0.6), (x, y, z - 1.8), 0.25, 0.25, CREAM, sides=3)
    with g.at(6, 138, spin=0) as m:  # high striker
        cube(m, 0, 0, -1, 1.6, 4, 3, BLUE)
        cube(m, 0, 0, 1.4, 7.4, 1.9, 1.1, RED)
        for i, c in enumerate((BLUE, PINK, GOLD)):
            cube(m, 0, 0, 2.0 + 1.6 * i, 3.1 + 1.6 * i, 1.1, 1.3, c)
        m.cyl((0, 0, 7.6), 1.5, 1.2, GOLD, rot=(90, 0, 0), sides=9, bevel=0, smooth=False, **gold_)
    with g.at(-20, 178) as m:  # cannon
        tub(m, 3.2, 1.2, (CREAM, RED), 8)
        with car.moved(m, (0, 0, 3.6), (48, 0, 0)):
            car.gores(m, [(1.2, -2.6), (1.8, -1.4), (2.3, 3.7), (1.6, 3.7), (1.4, 2.4)], (BLUE, CREAM), 8, base=GOLD, lid=PLUM)
    with g.at(-52, 150) as m:
        tent(m, 4.2, 6.8, BLUE, CREAM)
    with g.at(-84, 0) as m:  # south pole: tub with a star
        tub(m, 5.6, 2.6, (RED, CREAM), 10)
        tub(m, 3.6, 2.4, (BLUE, CREAM), 8, z=2.5)
        car.star(m, 0, 0, 4.95, 2.4, RED)
    g.done()


if __name__ == "__main__":
    S.run()
