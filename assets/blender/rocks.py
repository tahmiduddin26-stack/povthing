"""Big rocks heroes climb: neutral, almost white. The game multiplies Body (the stone) and Extra (the grown-over top) with colours
of the planet, see ArenaView. Each is a box that gets stretched a little: its sides stay within 0.7 studs of that box, the top is
flat at up 10, so the invisible collider fits."""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *

import kit

S = kit.Set("rocks")
STONE, STONE2 = "#EDE6DA", "#B9AE9F"
PALE, PALE2 = "#FBF7EE", "#D8CFC0"
DARK, DARK2 = "#A79B8C", "#7D7266"
TOP, TOP2 = "#F6F8EE", "#C6D3B8"
SHADE = "#AFC49A"
MIDS = "#D6CBBB"
BLADE, BLADE2 = "#FFFFFF", "#DDE8CF"
HIGH = 10.0


def outline(rnd, hx, hy, cut, seg):
    """Rounded-off rectangle with a point every `seg` studs, counter-clockwise, and the way out at every point."""
    pts = []
    corners = [((hx - cut, -hy), (hx, -hy + cut)), ((hx, hy - cut), (hx - cut, hy)), ((-hx + cut, hy), (-hx, hy - cut)), ((-hx, -hy + cut), (-hx + cut, -hy))]
    for i in range(4):
        (a, b), (c, _) = corners[i], corners[(i + 1) % 4]
        pts.append(a)
        pts.append(b)
        n = max(round(math.dist(b, c) / seg), 1)
        for k in range(1, n):
            t = (k + rnd.uniform(-0.22, 0.22)) / n
            pts.append((b[0] + (c[0] - b[0]) * t, b[1] + (c[1] - b[1]) * t))
    return pts


def boulder(m, seed, hx, hy, ledge):
    """ledge = heights of the crack lines between the layers of stone"""
    rnd = random.Random(seed)
    base = outline(rnd, hx, hy, 1.3, 5.2)
    n = len(base)
    # every column of stone stands out or back by its own amount, all the way up
    deep = [rnd.choice((0.05, 0.1, 0.75, 1.0)) for _ in range(n)]

    def ring(extra, wob=0.18):
        d = [max(deep[i] * 0.8 + extra + rnd.uniform(-wob, wob), -0.35) for i in range(n)]
        return inset(base, d)

    m.piece("Body")
    core = inset(base, 1.3)
    loft(m, [(core, -0.6), (core, HIGH - 0.6)], DARK, tex="stone", c2=DARK2, ts=1.2)
    # layers of big blocks like a stacked cliff, every one stands out by its own amount
    cuts = [-0.6] + ledge + [HIGH - 0.9]
    for k in range(len(cuts) - 1):
        lo, hi = cuts[k], cuts[k + 1]
        for side in range(4):
            along, off = (hx, hy) if side % 2 == 0 else (hy, hx)
            many = max(round(along * 2 / rnd.uniform(6.0, 7.5)), 2)
            marks = [-along] + [-along + along * 2 * (i + rnd.uniform(-0.24, 0.24) + (0.25 if k % 2 else 0)) / many for i in range(1, many)] + [along]
            for i in range(many):
                if marks[i + 1] - marks[i] < 1.5:
                    continue
                w, h = marks[i + 1] - marks[i] - 0.22, hi - lo - 0.18 + rnd.uniform(-0.25, 0.1)
                out = rnd.choice((0.0, 0.25, 0.8)) + 0.1 * k  # how far it stands back
                mid = (marks[i] + marks[i + 1]) / 2
                deep = 3.0
                y = -(off - out - deep / 2)
                ang = side * 90
                x0, y0 = turned([(mid, y)], ang)[0]
                c, c2 = rnd.choice(((STONE, STONE2), (STONE, STONE2), (PALE, PALE2), (MIDS, STONE2)))
                m.box((x0, y0, lo + h / 2), (w, deep, h), c, rot=(0, 0, ang), bevel=0.55, taper=(0.96, 0.92), tex="stone", c2=c2, ts=1.5)

    # the grown-over top hangs over the edge in tongues
    m.piece("Extra", joint=(0, 0, HIGH - 1))
    edge = inset(base, [-0.25] * n)
    skirt = []
    for i in range(n):
        skirt.append(HIGH - rnd.choice((0.9, 1.2, 2.1, 2.7)))
    bm = bmesh.new()
    under = [bm.verts.new((x, y, z)) for (x, y), z in zip(inset(base, -0.18), skirt)]
    rimv = [bm.verts.new((x, y, HIGH - 0.45)) for x, y in edge]
    top = [bm.verts.new((x, y, HIGH)) for x, y in inset(base, 0.5)]
    back = [bm.verts.new((x, y, HIGH - 0.8)) for x, y in inset(base, 1.6)]
    for a, b in ((back, under), (under, rimv), (rimv, top)):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(top)
    bm.faces.new(back[::-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), TOP, tex="skin", c2=TOP2, ts=0.7, smooth=False)
    # painted patches, flat so nobody trips, and tufts along the rim
    for i in range(int(hx * hy / 22)):
        r = rnd.uniform(1.6, 4.2)
        x, y = rnd.uniform(-hx + r + 2.4, hx - r - 2.4), rnd.uniform(-hy + r + 1.6, hy - r - 1.6)
        decal(m, pool(rnd.randrange(999), 9, r, 0.2, x, y, 1.25, 0.8), HIGH + 0.03 + i * 0.004, rnd.choice((TOP2, SHADE, BLADE)), tex="skin", c2=BLADE2, ts=1.0)
    for _ in range(int((hx + hy) / 4)):
        side = rnd.randrange(4)
        t = rnd.uniform(-0.9, 0.9)
        x, y = [(hx - 1.3, t * hy), (-hx + 1.3, t * hy), (t * hx, hy - 1.3), (t * hx, -hy + 1.3)][side]
        for q in range(3):
            tongue(m, (x + (q - 1) * 0.55, y + rnd.uniform(-0.3, 0.3), HIGH - 0.1), rnd.uniform(0.9, 1.6), 0.36, SHADE if q % 2 else TOP2, tip=((q - 1) * 0.5, 0), sides=4, tex="skin")


@S.model(tris=2600, res=1024)
def RockBlock(m):
    boulder(m, 11, 15, 13, [4.4])


@S.model(tris=2600, res=1024)
def RockWide(m):
    boulder(m, 23, 24, 14, [3.6])


@S.model(tris=3000, res=1024)
def RockRidge(m):
    boulder(m, 37, 34, 11, [4.6])


S.run()
