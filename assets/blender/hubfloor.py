"""Hub floor: one calm toy lawn, 160 x 128 studs, cut into 5 x 4 tiles.

Everything is painted from src/shared/HubLayout.luau: move a shop there and its place on the floor moves along.
COLOUR RULES  the lawn is quiet: two greens that differ by less than 4% lightness, in patches as big as a shop.
              On it only hand painted grass in the same greens, within 10% lightness: tufts, blades, clover, pale pebbles.
              One pale path, and one plain round base in its own colour under every shop, pad and trampoline. No more.
              The colour of the hub comes from what stands on the lawn. No yellow: that belongs to the PLAY portal.
hubbase.py cuts the tiles from picture(). Rows run from the back rail (-Z) to the front, columns from -X to +X.
"""

import math
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
LAYOUT = os.path.join(HERE, "..", "..", "src", "shared", "HubLayout.luau")
HX, HZ = 80, 64
NUM = r"(-?[\d.]+)"


def rgb(c):
    return np.array([int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)], dtype=np.float32)


# ---------------------------------------------------------------- shapes: distance to the edge in studs, negative inside
def circle(X, Z, x, z, r):
    return np.hypot(X - x, Z - z) - r


def slab(X, Z, x, z, a, b, r, yaw=0.0):
    s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    u, v = np.abs((X - x) * c - (Z - z) * s) - a + r, np.abs((X - x) * s + (Z - z) * c) - b + r
    return np.hypot(np.maximum(u, 0), np.maximum(v, 0)) + np.minimum(np.maximum(u, v), 0) - r


def road(X, Z, points, w):
    d = np.full_like(X, 1e6)
    for (ax, az), (bx, bz) in zip(points, points[1:]):
        ux, uz = bx - ax, bz - az
        t = np.clip(((X - ax) * ux + (Z - az) * uz) / max(ux * ux + uz * uz, 1e-6), 0, 1)
        d = np.minimum(d, np.hypot(X - ax - t * ux, Z - az - t * uz))
    return d - w


def curve(points, steps=16):
    """Catmull-Rom through the points."""
    p = [points[0], *points, points[-1]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for i in range(steps):
            t = i / steps
            out.append(tuple(0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t**2 + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t**3) for k in (0, 1)))
    return [*out, points[-1]]


def melt(a, b, k):
    """Union with a round neck between the two."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


# ---------------------------------------------------------------- the canvas
class Canvas:
    def __init__(self, k, base):
        self.k = k
        self.X, self.Z = np.meshgrid((np.arange(HX * 2 * k) + 0.5) / k - HX, (np.arange(HZ * 2 * k) + 0.5) / k - HZ)
        self.X, self.Z = self.X.astype(np.float32), self.Z.astype(np.float32)
        self.px = np.empty((*self.X.shape, 3), dtype=np.float32)
        self.px[:] = rgb(base)

    def mix(self, m, color):
        color = rgb(color) if isinstance(color, str) else color
        self.px += (color - self.px) * np.clip(m, 0, 1)[..., None]

    def fill(self, d, color):
        self.mix(0.5 - d * self.k, color)

    def grain(self, d, cell, amount, seed):
        """Uneven paint inside a shape: lighter and darker by this share."""
        spots = smooth_noise(np.random.default_rng(seed), self.X, self.Z, cell) * 2 - 1
        self.px *= (1 + amount * spots * np.clip(0.5 - d * self.k, 0, 1))[..., None]

    def stamp(self, x, z, r, color, shape, strength=1.0):
        """A small mark: shape(X, Z) with the mark's place as zero, not further out than r."""
        k = self.k
        box = (slice(max(0, int((z - r + HZ) * k)), int((z + r + HZ) * k) + 1), slice(max(0, int((x - r + HX) * k)), int((x + r + HX) * k) + 1))
        m = np.clip(0.5 - shape(self.X[box] - x, self.Z[box] - z) * k, 0, 1)[..., None] * strength
        self.px[box] += (rgb(color) - self.px[box]) * m


def smooth_noise(rng, X, Z, cell):
    w, h = int(HX * 2 / cell) + 3, int(HZ * 2 / cell) + 3
    grid = rng.random((h, w), dtype=np.float32)
    x, z = (X + HX) / cell, (Z + HZ) / cell
    i, j = x.astype(int), z.astype(int)
    u, v = x - i, z - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    return (grid[j, i] * (1 - u) + grid[j, i + 1] * u) * (1 - v) + (grid[j + 1, i] * (1 - u) + grid[j + 1, i + 1] * u) * v


# ---------------------------------------------------------------- what stands where
class Place:
    def __init__(self):
        text = open(LAYOUT, encoding="utf-8").read()

        def block(name):
            i = text.index(f"HubLayout.{name} = ")
            return text[i : text.index("\n\n", i)]

        def pairs(name):
            return [(float(x), float(z)) for x, z in re.findall(r"\{ x = %s, z = %s \}" % (NUM, NUM), block(name))]

        self.pads, self.tramps = pairs("pads"), pairs("trampolines")
        self.shops = {m: tuple(map(float, v)) for m, *v in re.findall(r'menu = "(\w+)", model = "\w+", x = %s, z = %s, yaw = %s' % (NUM, NUM, NUM), block("shops"))}
        self.portal = tuple(float(re.search(r"\b%s = %s" % (k, NUM), block("portal")).group(1)) for k in "xz")
        self.spawn = tuple(float(re.search(r"\b%s = %s" % (k, NUM), block("spawn")).group(1)) for k in "xz")

    def front(self, menu, far):
        x, z, yaw = self.shops[menu]
        return x + far * math.sin(math.radians(yaw)), z + far * math.cos(math.radians(yaw))

    def bases(self, X, Z):
        """One plain base under everything you can use, with its colour."""
        yield slab(X, Z, *self.portal, 13.2, 8.4, 3.4), PLAY
        for x, z in self.pads:
            yield circle(X, Z, x, z, 10.1), PADS
        for x, z in self.tramps:
            yield circle(X, Z, x, z, 6.5), BOUNCE
        for menu, (x, z, _) in self.shops.items():
            yield circle(X, Z, x, z, 10.9), SHOPS[menu]


# ---------------------------------------------------------------- the picture
# the game's light lifts everything towards white, so the picture is painted darker and stronger than it shall look
LAWN, MOWN = "#348A2C", "#3D9334"  # the ground and its lighter patches
DEEP, FRESH, STONE = "#1E6B1C", "#5BB24C", "#6CAE5E"  # grass strokes, pebbles
PATH, PATH_EDGE = "#C79A55", "#A87C40"
PLAY, PADS, BOUNCE = "#FFB400", "#F07CBE", "#62B8F0"
SHOPS = {"Weapons": "#E0581C", "Heroes": "#9560DC", "Perks": "#1FB4BE", "Pass": "#3F6CDC", "Store": "#D83E4A", "Index": "#7A4620", "Rewards": "#F58A70"}


def path(X, Z, at):
    """From the spawn to the portal, and round past the pads and every shop."""
    x, z = at.spawn
    way = [(x, z), (-20, 41.5), (-36, 42), (-54, 37), (-65, 24)] + [at.front(m, 13) for m in ("Index", "Heroes", "Weapons")] + [(0, -5.5)]
    way += [at.front(m, 13) for m in ("Perks", "Pass", "Store", "Rewards")] + [(20, 41), (x, z)]
    return melt(road(X, Z, curve(way), 1.8), road(X, Z, [(x, z), at.portal], 3.4), 3)


def scatter(rng, step):
    """Evenly spread places: one in every square of a grid, somewhere inside it."""
    for z in np.arange(-HZ, HZ, step):
        for x in np.arange(-HX, HX, step):
            yield x + rng.uniform(0.08, 0.92) * step, z + rng.uniform(0.08, 0.92) * step


def blade(x, lean, long, wide):
    """A pointed brush stroke that stands at x and grows up the screen (-Z), bent to the side."""

    def shape(X, Z):
        t = np.clip(-Z / long, 0, 1)
        side = np.abs(X - x - lean * t * t) - wide * (1 - t) ** 0.7
        return np.maximum(side, np.maximum(Z, -Z - long))

    return shape


def grass(c):
    """Everything stands upright for the game's camera, which never turns."""
    rng = np.random.default_rng(31)
    for x, z in scatter(rng, 1.7):  # single strokes
        color = DEEP if rng.random() < 0.5 else FRESH
        c.stamp(x, z, 1.3, color, blade(0, rng.uniform(-0.3, 0.3), rng.uniform(0.5, 0.9), rng.uniform(0.07, 0.11)), rng.uniform(0.5, 0.9))
    for x, z in scatter(rng, 4.6):  # tufts: a dark fan with a fresh one in front
        size = rng.uniform(0.8, 1.2)
        for color, n, long, spread in ((DEEP, 5, 1.25, 1.0), (FRESH, 3, 0.85, 0.6)):
            for i in range(n):
                side = (i / (n - 1) * 2 - 1) * spread
                c.stamp(x, z, 2, color, blade(side * 0.34 * size, side * 0.55 * size, long * size * (1 - 0.35 * abs(side)) * rng.uniform(0.85, 1.1), 0.12 * size))
    for i, (x, z) in enumerate(scatter(rng, 11)):  # clover and pebbles take turns
        if i % 3 == 0:
            for a in (90, 210, 330):
                dx, dz = 0.27 * math.cos(math.radians(a)), -0.27 * math.sin(math.radians(a))
                c.stamp(x + dx, z + dz, 0.5, DEEP, lambda X, Z: np.hypot(X, Z) - 0.25)
                c.stamp(x + dx, z + dz - 0.03, 0.5, FRESH, lambda X, Z: np.hypot(X, Z) - 0.14)
        else:
            for dx, dz, r in ((0, 0, rng.uniform(0.24, 0.32)), (rng.uniform(0.5, 0.7), 0.12, 0.17)):
                c.stamp(x + dx, z + dz + 0.07, 0.6, DEEP, lambda X, Z, r=r: slab(X, Z, 0, 0, r * 1.25, r, r * 0.9))
                c.stamp(x + dx, z + dz, 0.6, STONE, lambda X, Z, r=r: slab(X, Z, 0, 0, r * 1.15, r * 0.85, r * 0.8))


def paint(k):
    """The whole floor with k pixels per stud."""
    c, at = Canvas(k, LAWN), Place()
    X, Z = c.X, c.Z
    patches = smooth_noise(np.random.default_rng(11), X, Z, 26)
    c.mix((patches - 0.5) * 9 + 0.5, MOWN)
    everywhere = np.full_like(X, -1)
    c.grain(everywhere, 5, 0.025, 5)
    c.grain(everywhere, 1.3, 0.02, 6)
    grass(c)
    d = path(X, Z, at)
    c.fill(d, PATH_EDGE)
    c.mix(np.clip(-d / 0.8, 0, 1), PATH)
    c.grain(d, 1.8, 0.03, 7)
    c.grain(d, 0.22, 0.045, 8)
    for d, color in at.bases(X, Z):
        c.fill(d, color)
        c.grain(d, 2.4, 0.02, 9)
        c.grain(d, 0.3, 0.03, 10)
    return np.clip(c.px, 0, 1)


def picture(k=32):
    """paint(k), kept in out/ until this file or the layout changes: every tile is cut from it."""
    path = os.path.join(HERE, "out", f"hubfloor_{k}.npy")
    if not os.path.exists(path) or os.path.getmtime(path) < max(os.path.getmtime(p) for p in (__file__, LAYOUT)):
        np.save(path, (paint(k) * 255 + 0.5).astype(np.uint8))
    return np.load(path, mmap_mode="r")
