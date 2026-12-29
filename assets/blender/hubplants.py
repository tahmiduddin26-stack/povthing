"""What grows on the hub's lawn: grass, flowers, bushes and stones. hubland.py says where.

    py -3 run.py hubplants.py             bakes them
    py -3 run.py hubplants.py --pack      writes out/hubplants.glb
Few triangles each: hundreds of them stand in the hub, and phones draw them too.
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

S = kit.Set("hubplants")
DEEP, MID, FRESH, TIP = "#33883A", "#4CA93C", "#7CCB48", "#BDE868"


def pol(r, a, z=0.0):
    return r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z


def tuft(m, n, tall, wide, seed, thick=0.13):
    """Bent blades that spread from one root, dark ones outside, fresh ones in the middle."""
    rng = random.Random(seed)
    for i in range(n):
        a, out = i * 137.5, math.sqrt((i + 0.4) / n)
        h = tall * (1 - 0.45 * out) * rng.uniform(0.85, 1.12)
        x, y, _ = pol(wide * 0.3 * out, a)
        ex, ey, _ = pol(wide * (0.25 + 0.75 * out) * rng.uniform(0.7, 1), a)
        color = (FRESH, MID, DEEP)[min(2, int(out * 3))]
        m.tube([(x, y, -0.1), (x + (ex - x) * 0.35, y + (ey - y) * 0.35, h * 0.62), (ex, ey, h)], [thick, thick * 0.8, 0.0], color, sides=3, curve=False, tex="leaf", c2=TIP)


@S.model(tris=140, res=256)
def HubGrass(m):
    m.piece("Body")
    tuft(m, 10, 1.15, 0.85, 1)


@S.model(tris=180, res=256)
def HubGrassTall(m):
    m.piece("Body")
    tuft(m, 13, 1.75, 1.05, 2, 0.15)


def flowers(m, petal, petal2, seed):
    rng = random.Random(seed)
    m.piece("Body")
    tuft(m, 6, 0.75, 0.8, seed)
    for i in range(4):
        x, y, _ = pol(0.62 if i else 0.0, i * 120 + 20)
        h = rng.uniform(0.95, 1.4)
        m.tube([(x * 0.4, y * 0.4, 0), (x, y, h)], [0.06, 0.05], MID, sides=3, curve=False, tex="leaf")
        for k in range(5):  # petals: flat little gems, tipped to the camera behind the hero
            px, py, _ = pol(0.24, k * 72 + seed * 20)
            m.lathe((x + px, y + py, h + py * 0.25), [(0, -0.04), (0.22, 0.02), (0, 0.1)], petal, rot=(14, 0, 0), sides=5, c2=petal2)
        m.lathe((x, y, h + 0.04), [(0.16, 0), (0.1, 0.12), (0, 0.15)], "#F2A93B", sides=6)


@S.model(tris=420, res=256)
def HubFlowersWhite(m):
    flowers(m, "#FFF8EC", "#F3D9D0", 3)


@S.model(tris=420, res=256)
def HubFlowersPink(m):
    flowers(m, "#FF9CCB", "#E0609E", 4)


@S.model(tris=420, res=256)
def HubFlowersViolet(m):
    flowers(m, "#BFA2FA", "#8763DA", 5)


BALLS = ((0, 0, 1.0, 1.55), (1.45, 0.15, 0.7, 1.1), (-1.4, -0.1, 0.75, 1.15), (0.5, -0.95, 0.55, 1.0), (-0.3, 0.3, 1.9, 1.05))


def bush(m):
    """Leafy balls: smooth hearts with a coat of short leaves that catch the light."""
    m.piece("Body")
    rng = random.Random(12)
    for x, y, z, r in BALLS:
        m.ball((x, y, z), (r, r, r * 0.88), "#378F35", soft="b", tex="fur", c2="#63B540", ts=0.8)
        for i in range(int(9 * r)):
            up, a = rng.uniform(0.1, 0.95), rng.uniform(0, 360)
            nx, ny, _ = pol(math.sqrt(1 - up * up), a)
            c = [x + nx * r * 0.97, y + ny * r * 0.97, z + up * r * 0.86]
            if any((c[0] - q[0]) ** 2 + (c[1] - q[1]) ** 2 + ((c[2] - q[2]) / 0.88) ** 2 < (q[3] * 0.95) ** 2 for q in BALLS if q != (x, y, z, r)):
                continue
            t = [c[0] + nx * 0.16, c[1] + ny * 0.16, c[2] + 0.2]
            m.tube([c, t], [0.34, 0.0], rng.choice((MID, "#57AC3B", "#69B843")), sides=4, curve=False, tex="plain")


@S.model(tris=460, res=256)
def HubBush(m):
    bush(m)


@S.model(tris=640, res=256)
def HubBushBloom(m):
    bush(m)
    for k, a, lift in ((0, 265, 38), (1, 300, 40), (1, 20, 50), (2, 240, 45), (2, 170, 40), (3, 285, 30), (4, 250, 25), (4, 330, 45), (4, 90, 60)):
        x, y, z, r = BALLS[k]
        u = math.radians(lift)
        dx, dy, _ = pol(math.cos(u) * r, a)
        m.lathe((x + dx, y + dy, z + math.sin(u) * r * 0.88), [(0, -0.1), (0.34, 0.08), (0.12, 0.16), (0, 0.24)], "#FF9CCB", rot=(-math.degrees(math.cos(u)) * dy / r * 0.6, math.degrees(math.cos(u)) * dx / r * 0.6, 0), sides=6, c2="#FFE3F0")


@S.model(tris=260, res=256)
def HubStones(m):
    m.piece("Body")
    rng = random.Random(6)
    for x, y, r, h in ((0, 0, 1.0, 1.05), (1.15, -0.45, 0.62, 0.6), (-0.85, -0.7, 0.45, 0.4)):
        ring = [(r * 0.98, -0.1), (r, h * 0.35), (r * 0.78, h * 0.8), (r * 0.4, h)]
        m.lathe((x, y, 0), ring, "#B9BFC4", rot=(rng.uniform(-6, 6), rng.uniform(-8, 8), rng.uniform(0, 60)), sides=7, tex="stone", c2="#7E8A98", smooth=False)


if __name__ == "__main__":
    S.run()
