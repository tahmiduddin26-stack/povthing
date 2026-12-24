"""Toy planet of GOO LAB: the planet itself is a round flask, half full of bubbling goo, with a stopper on the north pole
and a clamp ring round its belly. The arena lands on the bare glass behind the neck (about lat 50, lon 180)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from globekit import *

GREEN, VIO, AMB, SKY, WHITE, NAVY, YEL = "#8EF03A", "#7A4DFF", "#FFB92E", "#4FB4FF", "#F4F7FF", "#2E2A62", "#FFD02E"
STEEL, GLASS = "#C3CBEA", "#CFEBFF"


def tube(m, h, fill, color, c2):
    """Test tube stuck in the ground, goo up to fill."""
    can(m, 1.7, 1.7, -1, fill, color, sides=8, smooth=True, tex="goo", c2=c2)
    can(m, 1.72, 1.72, fill, h, GLASS, sides=8, smooth=True, c2="#8CC4F6")
    can(m, 2.4, 2.4, h, h + 1.1, WHITE, sides=8, c2="#A8B0D8")


def cone_flask(m, color, c2):
    m.lathe((0, 0, 0), [(3.9, -0.8), (3.9, 0.4), (2.9, 2.6)], color, sides=8, tex="goo", c2=c2)
    m.lathe((0, 0, 0), [(2.9, 2.6), (1.4, 5.8), (1.4, 6.8)], GLASS, sides=8, c2="#8CC4F6")
    can(m, 2.1, 2.1, 6.7, 7.6, WHITE, sides=8, c2="#A8B0D8")
    bead(m, 0, 0, 8.0, 1.4, color, tex="goo", c2=c2)


def tesla(m):
    can(m, 3.2, 2.6, -1, 1.2, WHITE, sides=8, c2="#A8B0D8")
    m.lathe((0, 0, 0), [(1.5, 1), (2.0, 2.2), (1.2, 3.2), (1.8, 4.2), (1.0, 5.4)], VIO, sides=7, smooth=False, c2="#4A22CC")
    m.torus((0, 0, 6.0), 2.4, 0.95, STEEL, sides=8, ring=4, tex="metal", c2="#7C84B8")
    bead(m, 0, 0, 7.6, 1.6, AMB, sides=7)


def microscope(m):
    cube(m, 0, 0.4, -1, 1.2, 5, 6.4, VIO, c2="#4A22CC")
    m.plate((0, 0, 0), [(-3.0, 0.6), (-1.0, 0.6), (-1.4, 3.4), (0.4, 5.2), (0, 7.2), (-3.0, 5.6), (-3.6, 3)], 1.8, WHITE, rot=(0, 0, 90), c2="#A8B0D8")
    cube(m, 0, 1.0, 2.6, 3.4, 4.2, 4, NAVY)
    beam(m, (0, 1.4, 4.0), (0, -1.0, 9.4), 1.25, 1.25, WHITE, sides=7, c2="#A8B0D8", smooth=False)
    beam(m, (0, 0.5, 6.0), (0, 0.05, 7.0), 1.6, 1.6, YEL, sides=7, smooth=False)
    beam(m, (0, 1.8, 3.2), (0, 1.3, 4.4), 0.6, 0.8, GREEN)


def molecule(m):
    B = (((0, 0, 3.2), 2.4, VIO), ((3.6, 0.6, 5.6), 1.7, AMB), ((-3.4, 1.0, 5.2), 1.8, GREEN), ((0.2, -2.6, 7.2), 1.5, SKY))
    for p, r, c in B:
        bead(m, *p, r, c, sides=7, tex="goo", c2=shade(c, 0.6))
    for p, _, _ in B[1:]:
        beam(m, B[0][0], p, 0.6, 0.6, WHITE, sides=4)


def petri(m, c):
    can(m, 4.6, 5.0, -1.2, 1.5, WHITE, sides=11, c2="#A8B0D8")
    can(m, 4.2, 4.2, 1.4, 1.75, "#F3FFC9", sides=11)
    for x, y, r in ((-1.4, 0.6, 1.7), (1.8, 1.3, 1.2), (1.2, -1.8, 1.5)):
        can(m, r, r * 0.7, 1.6, 2.4, c if x < 1.5 else AMB, x, y, 6, tex="goo")


@S.model(tris=2300, res=1024)
def GlobeLab(m):
    g = Globe(m)

    def paint(p):
        p.base("#D6EEFF", "#9CCBF6", "crystal", 1.2)
        # clean lab tiles shine through the glass
        i, k, e = p.grid(7)
        p.layer(0.5 - e, "#A9C4EE", soft=0.3)
        p.layer(np.where(k == 1, e - 0.4, -9), "#C3DCFA", "#93B8EE", soft=0.3)
        # window glints
        for lat, lon, sp in ((42, -34, 16), (36, 150, -14)):
            x, y = p.flat(lat, lon, sp)
            for cx, w in ((-4.5, 3.4), (2.2, 1.5)):
                p.layer(np.minimum(w - np.abs(x - cx), 9 - np.abs(y)), "#FFFFFF", "#FFFFFF", "plain", soft=0.4)
        level = 17 + 4.5 * np.sin(np.radians(p.lon * 4 + 20)) + 2 * np.sin(np.radians(p.lon * 7))
        f = level - p.lat
        p.layer(f, "#8EF03A", "#1FB35A", "goo", 1.5, up=0.8, soft=0.5, rim="#E6FFB4", rimw=2.2)
        p.layer(-26 - p.lat + p.noise(2.2, 5) * 9, "#4FCB3A", "#128A56", "goo", 1.5, soft=2.5)
        r = np.random.default_rng(4)
        pts = scattered(150, 9)
        q = np.degrees(np.arccos(np.clip(p.d @ pts.T, -1, 1)))
        size = r.choice([1.3, 2.0, 3.0, 4.3], 150, p=[0.4, 0.3, 0.2, 0.1])
        b = (size - q).max(1)
        ok = np.where(f > 5, b, -9)
        p.layer(ok, "#C8FF7A", "#7ADB3A", "plain", soft=0.35, up=0.4)
        inner = np.where(f > 5, (size - 0.9 - q).max(1), -9)
        p.layer(inner, "#9CF548", "#4FCB3A", "goo", soft=0.35)
        for a, lon in ((30, 26), (24, 27), (18, 26), (12, 27), (6, 26), (0, 27)):  # measuring marks
            w = 7 if a % 12 == 6 else 4.2
            x, y = p.flat(a, lon)
            p.layer(np.minimum(w - np.abs(x), 0.75 - np.abs(y)), "#4A2FC0", "#4A2FC0", "plain", soft=0.25)

    g.ball(paint)
    with g.at(90, 0, sink=1.4) as m:  # neck and stopper
        can(m, 6.4, 5.6, -0.5, 6.0, GLASS, sides=12, smooth=True, c2="#8CC4F6")
        can(m, 7.2, 7.2, 4.9, 6.7, WHITE, sides=12, c2="#A8B0D8")
        m.lathe((0, 0, 0), [(5.4, 6.4), (6.3, 9.2), (5.8, 9.8)], AMB, sides=12, smooth=False, c2="#F0701E")
        for a, L in ((100, 4.6), (60, 3.2), (215, 4.2), (330, 3.6)):
            x, y = 7.2 * math.cos(math.radians(a)), 7.2 * math.sin(math.radians(a))
            m.plate((x, y, 6.4), [(-1.2, 0), (1.2, 0), (1.1, -L * 0.7), (0, -L), (-1.1, -L * 0.7)], 1.2, GREEN, rot=(0, 0, a - 90), tex="goo", c2="#1FB35A")
    with g.space() as m:  # clamp ring of the lab stand
        bar_ring(m, 28.6, 33.2, 3.2, VIO, tilt=(9, 7, 0), n=20, z=-9, c2="#4A22CC")
    for lat, lon, s, sp in ((6, -52, 1.05, 20), (-36, 150, 1, 200)):
        with g.at(lat, lon, s, spin=sp) as m:
            microscope(m)
    for lat, lon, s in ((10, 62, 1), (4, -146, 1)):
        with g.at(lat, lon, s) as m:
            tesla(m)
    for lat, lon, s, c, c2 in ((8, 104, 1, VIO, "#4A22CC"), (-44, 14, 1, AMB, "#F0701E"), (-40, -98, 1, SKY, "#2A62E0")):
        with g.at(lat, lon, s) as m:
            cone_flask(m, c, c2)
    for lat, lon, sp in ((6, -100, 0), (-40, 92, 40)):
        with g.at(lat, lon, spin=sp) as m:
            molecule(m)
    for lat, lon, h, f, c, c2 in ((8, 144, 7.5, 4.5, AMB, "#F0701E"), (-3, 156, 6.2, 2.4, VIO, "#4A22CC"), (-46, -150, 7.5, 4, SKY, "#2A62E0")):
        with g.at(lat, lon) as m:
            tube(m, h, f, c, c2)
    with g.at(9, -6) as m:
        petri(m, VIO)
    with g.at(-88, 0) as m:
        can(m, 5.6, 4.6, -1.2, 2.4, WHITE, sides=10, c2="#A8B0D8")
        can(m, 3.6, 3.2, 2.3, 3.6, VIO, sides=8)
    g.done()


S.run()
