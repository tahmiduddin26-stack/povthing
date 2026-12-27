"""The big climbing blocks of planets that are not made of stone: cake, ice and built things. Same boxes, pieces and rules as rocks.py:
Body and Extra are almost white and get the planet's colours in the game, the sides stay within 0.7 studs of the box, the top is flat at up 10."""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *

import kit

S = kit.Set("rocks2")
HIGH = 10.0
WHITE, PALE, SOFT, MID, DARK, DEEP = "#FFFFFF", "#F4F0E8", "#DCD6CC", "#BDB5AA", "#938A80", "#6E665E"
SIZES = {"Block": (15, 13), "Wide": (24, 14), "Ridge": (34, 11)}


def frame(hx, hy, cut, seg, rnd=None):
    """rectangle with cut corners and a point about every `seg` studs, counter-clockwise"""
    c = [(hx - cut, -hy), (hx, -hy + cut), (hx, hy - cut), (hx - cut, hy), (-hx + cut, hy), (-hx, hy - cut), (-hx, -hy + cut), (-hx + cut, -hy)]
    pts = []
    for i in range(8):
        a, b = c[i], c[(i + 1) % 8]
        pts.append(a)
        n = max(round(math.dist(a, b) / seg), 1)
        for k in range(1, n):
            t = (k + (rnd.uniform(-0.2, 0.2) if rnd else 0)) / n
            pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return pts


def cover(m, base, skirt, color, c2, tex, bulge=0.25):
    """a lid with a flat top at HIGH whose rim hangs down by skirt[i]"""
    n = len(base)
    bm = bmesh.new()
    back = [bm.verts.new((x, y, HIGH - 0.8)) for x, y in inset(base, 1.6)]
    under = [bm.verts.new((x, y, HIGH - s)) for (x, y), s in zip(inset(base, -bulge * 0.6), skirt)]
    rim = [bm.verts.new((x, y, HIGH - 0.5)) for x, y in inset(base, -bulge)]
    top = [bm.verts.new((x, y, HIGH)) for x, y in inset(base, 0.45)]
    for a, b in ((back, under), (under, rim), (rim, top)):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(top)
    bm.faces.new(back[::-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, tex=tex, c2=c2, ts=0.7, smooth=False)


def sides(hx, hy):
    """(along, off, angle) of the four sides"""
    return [(hx, hy, 0), (hy, hx, 90), (hx, hy, 180), (hy, hx, 270)]


def on_side(u, out, z, off, ang):
    x, y = turned([(u, -(off - out))], ang)[0]
    return (x, y, z)


def cake(m, seed, hx, hy):
    """sponge, cream, sponge, and icing that runs down the edge"""
    rnd = random.Random(seed)
    m.piece("Body")
    layers = [(-0.6, 3.5, SOFT, MID, 0.5), (3.5, 4.7, WHITE, PALE, 0.1), (4.7, 8.2, SOFT, MID, 0.45), (8.2, HIGH - 0.6, WHITE, PALE, 0.2)]
    for lo, hi, c, c2, back in layers:
        a = inset(frame(hx, hy, 2.2, 99), back)
        b = inset(frame(hx, hy, 2.2, 99), back + 0.25)
        loft(m, [(b, lo), (a, lo + 0.3), (a, hi - 0.3), (b, hi)], c, tex="skin" if back < 0.3 else "spots", c2=c2, ts=1.4)
    for along, off, ang in sides(hx, hy):  # berries in the cream
        n = max(int(along * 2 / 7), 2)
        for i in range(n):
            u = -along + (i + 0.5) * along * 2 / n + rnd.uniform(-0.6, 0.6)
            m.ball(on_side(u, 0.35, 4.1, off, ang), (0.75, 0.75, 0.65), DARK, detail=1, tex="skin", c2=DEEP)
    m.piece("Extra", joint=(0, 0, HIGH - 1))
    base = frame(hx, hy, 2.2, 0.95)
    skirt = []
    while len(skirt) < len(base):  # round drops of different length and width, side by side
        wide, long = rnd.choice((3, 4, 4, 5)), rnd.uniform(0.5, 3.0)
        skirt += [0.9 + long * math.sqrt(math.sin(math.pi * (i + 0.5) / wide)) if i < wide else 0.9 for i in range(wide + 1)]
    skirt = skirt[: len(base)]
    cover(m, base, skirt, WHITE, PALE, "goo", 0.35)
    for i in range(int(hx * hy / 7)):  # sprinkles, flat
        x, y, a = rnd.uniform(-hx + 2, hx - 2), rnd.uniform(-hy + 2, hy - 2), rnd.uniform(0, math.pi)
        dx, dy = math.cos(a) * 0.75, math.sin(a) * 0.75
        w = 0.26
        decal(m, [(x - dx - dy * w, y - dy + dx * w), (x + dx - dy * w, y + dy + dx * w), (x + dx + dy * w, y + dy - dx * w), (x - dx + dy * w, y - dy - dx * w)], HIGH + 0.04, rnd.choice((SOFT, MID, DARK)), tex="plain")


def ice(m, seed, hx, hy):
    """upright splinters of ice shoulder to shoulder under a cap of snow"""
    rnd = random.Random(seed)
    m.piece("Body")
    core = inset(frame(hx, hy, 1.6, 99), 1.5)
    loft(m, [(core, -0.6), (core, HIGH - 0.6)], MID, tex="crystal", c2=DARK, ts=1.4)
    for along, off, ang in sides(hx, hy):
        u = -along + 0.5
        while u < along - 1:
            w = min(rnd.uniform(3.0, 5.6), along - 0.4 - u)
            if w > 1.2:
                tall, out = HIGH - 0.9 - rnd.choice((0, 0, 1.4, 3.2)), rnd.choice((0.0, 0.35, 0.8))
                deep = 3.0
                c, c2 = rnd.choice(((WHITE, SOFT), (PALE, MID), (SOFT, DARK)))
                m.box(on_side(u + w / 2, out + deep / 2, tall / 2 - 0.3, off, ang), (w - 0.12, deep, tall + 0.6), c, rot=(0, 0, ang), bevel=0.5, taper=(rnd.uniform(0.78, 0.95), 0.86), tex="crystal", c2=c2, ts=1.6)
            u += w
    m.piece("Extra", joint=(0, 0, HIGH - 1))
    base = frame(hx, hy, 1.6, 2.4, rnd)
    cover(m, base, [rnd.choice((0.9, 1.1, 1.5, 2.3)) for _ in base], WHITE, PALE, "skin", 0.3)
    for i in range(int(hx * hy / 26)):
        r = rnd.uniform(1.4, 3.6)
        x, y = rnd.uniform(-hx + r + 2, hx - r - 2), rnd.uniform(-hy + r + 1.4, hy - r - 1.4)
        decal(m, pool(rnd.randrange(999), 7, r, 0.25, x, y, 1.3, 0.7), HIGH + 0.03 + i * 0.004, rnd.choice((SOFT, PALE, MID)), tex="crystal", c2=WHITE, ts=1.4)


def built(m, seed, hx, hy):
    """plates between posts, a dark band with lamps, and a deck with a raised edge"""
    rnd = random.Random(seed)
    m.piece("Body")
    core = inset(frame(hx, hy, 0.8, 99), 1.0)
    loft(m, [(core, -0.6), (core, HIGH - 0.7)], DARK, tex="metal", c2=DEEP, ts=1.2)
    for along, off, ang in sides(hx, hy):
        n = max(round(along * 2 / 7.5), 2)
        step = along * 2 / n
        for i in range(n):
            u = -along + (i + 0.5) * step
            for lo, hi, c, c2 in ((0.0, 4.2, PALE, SOFT), (6.0, HIGH - 1.0, SOFT, MID)):
                m.box(on_side(u, 1.0, (lo + hi) / 2, off, ang), (step - 1.5, 1.2, hi - lo), c, rot=(0, 0, ang), bevel=0.22, tex="metal", c2=c2, ts=1.6)
            m.box(on_side(u, 1.0, 5.1, off, ang), (step - 3.2, 0.7, 0.8), WHITE if (i + seed) % 2 else SOFT, rot=(0, 0, ang), bevel=0.2, tex="plain")
        for i in range(n + 1):
            u = max(min(-along + i * step, along - 0.7), -along + 0.7)
            m.box(on_side(u, 0.65, HIGH / 2 - 0.6, off, ang), (1.3, 1.3, HIGH - 0.6), MID, rot=(0, 0, ang), bevel=0.25, tex="metal", c2=DARK, ts=1.4)
    m.piece("Extra", joint=(0, 0, HIGH - 1))
    base = frame(hx, hy, 0.8, 99)
    cover(m, base, [1.3] * len(base), WHITE, SOFT, "metal", 0.2)
    nx, ny = max(round(hx * 2 / 7), 2), max(round(hy * 2 / 7), 2)
    for i in range(nx):
        for k in range(ny):
            w, d = (hx - 1.4) * 2 / nx, (hy - 1.4) * 2 / ny
            x, y = -hx + 1.4 + (i + 0.5) * w, -hy + 1.4 + (k + 0.5) * d
            c = PALE if (i + k) % 2 else SOFT
            decal(m, [(x - w / 2 + 0.16, y - d / 2 + 0.16), (x + w / 2 - 0.16, y - d / 2 + 0.16), (x + w / 2 - 0.16, y + d / 2 - 0.16), (x - w / 2 + 0.16, y + d / 2 - 0.16)], HIGH + 0.03, c, tex="metal", c2=MID if rnd.random() < 0.3 else c, ts=1.2)


for number, (kind, draw) in enumerate((("Cake", cake), ("Ice", ice), ("Built", built))):
    for place, (shape, (hx, hy)) in enumerate(SIZES.items()):

        def build(m, draw=draw, seed=number * 10 + place + 3, hx=hx, hy=hy):
            draw(m, seed, hx, hy)

        build.__name__ = kind + shape
        S.model(tris=3000, res=1024)(build)

S.run()
