"""Hub floor: one calm toy lawn, 160 x 128 studs, cut into 5 x 4 tiles.

Everything is painted from src/shared/HubLayout.luau: move a shop there and its place on the floor moves along.
COLOUR RULES  the lawn has five greens in soft-edged patches, sunny on the hills and deep at their feet and round everything
              that stands. Hand painted blades, clover, tiny flowers and pebbles on it, never louder than a shop.
              One pale path with a turf edge, and one plain round base in its own colour under every shop, pad and trampoline.
              No strong yellow: that belongs to the PLAY portal.
HILLS         low round caps of real ground (hubland.py builds them, the game walks on them as parts of big balls).
hubland.py cuts the tiles from picture(). Rows run from the back rail (-Z) to the front, columns from -X to +X.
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
    """X and Z are a regular picture (rows along Z), so the rows can be blended before the columns: ten times faster."""
    w, h = int(HX * 2 / cell) + 3, int(HZ * 2 / cell) + 3
    grid = rng.random((h, w), dtype=np.float32)
    x, z = (X[0] + HX) / cell, (Z[:, 0] + HZ) / cell
    i, j = x.astype(int), z.astype(int)
    u, v = x - i, (z - j)[:, None]
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    rows = grid[j] * (1 - v) + grid[j + 1] * v
    return rows[:, i] * (1 - u) + rows[:, i + 1] * u


def patches(seed, X, Z, cell):
    """Big soft islands without straight edges, 0 to 1. Worked out coarsely, then blown up."""
    big, n = 256, 128
    f = np.fft.fft2(np.random.default_rng(seed).normal(size=(big, big)))
    k = np.hypot(*np.meshgrid(np.fft.fftfreq(big) * big, np.fft.fftfreq(big) * big))
    v = np.real(np.fft.ifft2(f * np.exp(-((k * cell / (HX * 2 * 1.1)) ** 2))))
    order = np.empty(big * big, dtype=np.float32)
    order[np.argsort(v, axis=None)] = np.linspace(0, 1, big * big)
    grid = order.reshape(big, big)
    x, z = (X[0] + HX) / (HX * 2) * (big - 2), (Z[:, 0] + HZ) / (HX * 2) * (big - 2)
    i, j = x.astype(int), z.astype(int)
    u, v = x - i, (z - j)[:, None]
    rows = grid[j] * (1 - v) + grid[j + 1] * v
    return rows[:, i] * (1 - u) + rows[:, i + 1] * u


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


# ---------------------------------------------------------------- hills
# x, z, radius, height. Overlapping ones melt into one long hill. hubland.py refuses any that touches something you use
HILLS = [
    (18, 31, 4.6, 0.9), (-15, 34, 4.2, 0.8),  # beside the way to the portal
    (24, 5, 7, 1.5), (31, 2, 5.2, 1.1), (-23, 6.5, 7.5, 1.6), (-31, 9, 5.5, 1.1),  # between the portal and the shops
    (45, 54.5, 7.8, 1.9), (57.5, 51.5, 8.4, 2.3), (62, 55, 5, 1.2), (-42, 53, 8, 1.8), (-52, 50, 9, 2.4), (-61, 53, 6.5, 1.5),  # in front
    (4, 54.5, 5.5, 1.0), (11, 53, 5, 0.8),
    (0, -57, 7, 1.8), (-8, -56, 5, 1.1), (8, -56, 5, 1.1),  # at the back
    (-53, -53, 8, 2.4), (54, -52, 7, 2.1), (38, -37, 5, 1.0), (-40, -38, 5, 1.1),
    (15, -33, 4.5, 0.8), (-18, -35, 4.4, 0.8),
]


def ball(r, h):
    """Radius of the ball whose cap is r wide and h high."""
    return (r * r + h * h) / (2 * h)


def height(X, Z):
    """The ground in studs, 0 on the flat."""
    top = np.zeros(np.broadcast(X, Z).shape, dtype=np.float32)
    for x, z, r, h in HILLS:
        big = ball(r, h)
        d2 = (X - x) ** 2 + (Z - z) ** 2
        top = np.maximum(top, np.where(d2 < r * r, np.sqrt(np.maximum(big * big - d2, 0)) - (big - h), 0))
    return top


# ---------------------------------------------------------------- the picture
# the game's light lifts everything towards white, so the picture is painted darker and stronger than it shall look
LAWN = "#36902E"  # the ground
SHADY, COOL, WARM, SUNNY = "#2A7A33", "#2F8A48", "#5BA032", "#74B53C"  # its patches
DEEP, FRESH, STONE = "#1F6A25", "#83C750", "#A9C3A0"  # grass strokes, pebbles
TURF = "#1C5A22"  # the cut edge of the lawn along the path and the bases
PETALS = ("#FFF6E8", "#F5B6DC", "#C9B2F7")
PATH, PATH_EDGE, SLAB = "#CDA05C", "#9C7038", "#E2BE82"
PLAY, PADS, BOUNCE = "#FFB400", "#F07CBE", "#62B8F0"
SHOPS = {"Weapons": "#E0581C", "Heroes": "#9560DC", "Perks": "#1FB4BE", "Pass": "#3F6CDC", "Store": "#D83E4A", "Index": "#7A4620", "Rewards": "#F58A70"}


def path(X, Z, at):
    """From the spawn to the portal, and round past the pads and every shop."""
    x, z = at.spawn
    way = [(x, z), (-20, 41.5), (-36, 42), (-54, 37), (-65, 24)] + [at.front(m, 13) for m in ("Index", "Heroes", "Weapons")] + [(0, -5.5)]
    way += [at.front(m, 13) for m in ("Perks", "Pass", "Store", "Rewards")] + [(20, 41), (x, z)]
    if X.shape[0] <= HZ * 16:
        return melt(road(X, Z, curve(way), 1.8), road(X, Z, [(x, z), at.portal], 3.4), 3)
    k = 8  # distances are smooth: worked out on a coarse picture and blown up
    cx, cz = (np.arange(HX * 2 * k + 1) / k - HX).astype(np.float32), (np.arange(HZ * 2 * k + 1) / k - HZ).astype(np.float32)
    grid = path(*np.meshgrid(cx, cz[: HZ * 16]), at)
    grid = np.vstack([grid, grid[-1:]])
    u, v = (X[0] + HX) * k, (Z[:, 0] + HZ) * k
    i, j = u.astype(int), v.astype(int)
    u, v = u - i, (v - j)[:, None]
    rows = grid[j] * (1 - v) + grid[j + 1] * v
    return rows[:, i] * (1 - u) + rows[:, i + 1] * u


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


def grass(c, quiet):
    """Everything stands upright for the game's camera, which never turns. `quiet`(x, z) = nothing grows here."""
    rng = np.random.default_rng(31)
    lush = smooth_noise(np.random.default_rng(77), c.X, c.Z, 15)

    def thick(x, z):
        i, j = int((z + HZ) * c.k), int((x + HX) * c.k)
        return lush[min(max(i, 0), lush.shape[0] - 1), min(max(j, 0), lush.shape[1] - 1)]

    for x, z in scatter(rng, 0.95):  # single strokes, in drifts: thick here, bare there
        if rng.random() > thick(x, z) * 1.5 - 0.2:
            continue
        color = (DEEP, SHADY, FRESH, SUNNY)[rng.integers(4)]
        c.stamp(x, z, 1.5, color, blade(0, rng.uniform(-0.35, 0.35), rng.uniform(0.5, 1.1), rng.uniform(0.08, 0.14)), rng.uniform(0.35, 0.8))
    for x, z in scatter(rng, 4.2):  # tufts: a dark fan with a fresh one in front
        if thick(x, z) < 0.42:
            continue
        size = rng.uniform(0.7, 1.25)
        for color, n, long, spread in ((DEEP, 5, 1.25, 1.0), (FRESH, 3, 0.85, 0.6)):
            for i in range(n):
                side = (i / (n - 1) * 2 - 1) * spread
                c.stamp(x, z, 2, color, blade(side * 0.34 * size, side * 0.55 * size, long * size * (1 - 0.35 * abs(side)) * rng.uniform(0.85, 1.1), 0.12 * size), 0.85)
    for i, (x, z) in enumerate(scatter(rng, 9)):  # clover, pebbles and little families of flowers take turns
        if i % 3 == 0:
            for _ in range(5):
                ox, oz = rng.normal(0, 0.9, 2)
                for a in (90, 210, 330):
                    dx, dz = ox + 0.24 * math.cos(math.radians(a)), oz - 0.24 * math.sin(math.radians(a))
                    c.stamp(x + dx, z + dz, 0.5, DEEP, lambda X, Z: np.hypot(X, Z) - 0.23)
                    c.stamp(x + dx, z + dz - 0.03, 0.5, WARM, lambda X, Z: np.hypot(X, Z) - 0.15)
        elif i % 3 == 1:
            for _ in range(rng.integers(3, 6)):
                ox, oz, r = *rng.normal(0, 0.7, 2), rng.uniform(0.14, 0.34)
                c.stamp(x + ox, z + oz + 0.1, 0.7, TURF, lambda X, Z, r=r: slab(X, Z, 0, 0, r * 1.3, r, r * 0.9), 0.8)
                c.stamp(x + ox, z + oz, 0.7, STONE, lambda X, Z, r=r: slab(X, Z, 0, 0, r * 1.2, r * 0.85, r * 0.8))
        else:
            petal = PETALS[rng.integers(3)]
            for _ in range(rng.integers(4, 8)):
                ox, oz = rng.normal(0, 1.1, 2)
                if quiet(x + ox, z + oz):
                    continue
                c.stamp(x + ox, z + oz + 0.12, 0.5, DEEP, lambda X, Z: np.hypot(X, Z) - 0.26, 0.7)
                for a in range(5):
                    dx, dz = 0.15 * math.cos(a * 1.2566), 0.15 * math.sin(a * 1.2566)
                    c.stamp(x + ox + dx, z + oz + dz, 0.4, petal, lambda X, Z: np.hypot(X, Z) - 0.12)
                c.stamp(x + ox, z + oz, 0.3, "#F0A63C", lambda X, Z: np.hypot(X, Z) - 0.09)


def soft(d, wide):
    """1 at an edge and inside it, fading out over `wide` studs."""
    return np.clip(1 - d / wide, 0, 1) ** 2


def paint(k):
    """The whole floor with k pixels per stud."""
    c, at = Canvas(k, LAWN), Place()
    X, Z = c.X, c.Z
    frayed = (smooth_noise(np.random.default_rng(3), X, Z, 1.1) - 0.5) * 0.10 + (smooth_noise(np.random.default_rng(4), X, Z, 0.35) - 0.5) * 0.05
    for color, cell, seed, over, much in ((COOL, 24, 11, 0.68, 0.75), (WARM, 20, 12, 0.66, 0.8), (SHADY, 15, 13, 0.74, 0.7), (SUNNY, 13, 14, 0.85, 0.5)):
        c.mix(np.clip((patches(seed, X, Z, cell) + frayed * 1.4 - over) * 11 + 0.5, 0, 1) * much, color)
    # hills: sunny crowns, light on the side to the back, shade on the side to the camera and at the foot
    top = height(X, Z)
    step = max(1, k // 4)
    slope = (np.roll(top, -step, 0) - np.roll(top, step, 0)) * k / (2 * step)
    c.mix(np.clip(top / 2.2, 0, 1) * 0.55 + np.clip(frayed * 4, -0.2, 0.2) * (top > 0.1), SUNNY)
    c.mix(np.clip(-slope * 0.9, 0, 0.45), SHADY)
    c.mix(np.clip(slope * 0.7, 0, 0.35), FRESH)
    foot = np.full_like(X, 1e6)
    for x, z, r, _ in HILLS:
        foot = np.minimum(foot, np.hypot(X - x, Z - z - 0.5) - r)
    c.mix(soft(np.abs(foot), 1.7) * 0.4 * (top < 0.5), SHADY)
    everywhere = np.full_like(X, -1)
    c.grain(everywhere, 5, 0.04, 5)
    c.grain(everywhere, 1.3, 0.035, 6)
    way, bases = path(X, Z, at), list(at.bases(X, Z))
    used = way
    for d, _ in bases:
        used = np.minimum(used, d)

    def quiet(x, z):
        i, j = int((z + HZ) * k), int((x + HX) * k)
        return not (0 <= i < used.shape[0] and 0 <= j < used.shape[1]) or used[i, j] < 0.5

    # everything that stands on the lawn presses a soft shade into it
    c.mix(soft(used, 3.2) * 0.4, SHADY)
    grass(c, quiet)
    # the path: worn in, with a bitten edge, a dark turf wall on its far side and flat stones in the sand
    bite = (smooth_noise(np.random.default_rng(21), X, Z, 1.6) - 0.5) * 0.9 + (smooth_noise(np.random.default_rng(22), X, Z, 0.5) - 0.5) * 0.35
    d = way + bite
    c.fill(d - 0.28, TURF)
    c.fill(d, PATH_EDGE)
    far = np.roll(d, int(0.55 * k), 0)  # what is just behind: shade falls from the turf onto the sand
    c.mix(np.clip(-np.maximum(d, far) / 0.25, 0, 1), PATH)
    worn = smooth_noise(np.random.default_rng(23), X, Z, 3.4)
    c.mix(np.clip(-d - 0.5, 0, 1) * np.clip((worn - 0.5) * 5, 0, 1) * 0.5, SLAB)
    c.grain(d, 1.8, 0.04, 7)
    c.grain(d, 0.22, 0.05, 8)
    rng = np.random.default_rng(41)
    for x, z in scatter(rng, 1.5):
        i, j = int((z + HZ) * k), int((x + HX) * k)
        if d[min(i, d.shape[0] - 1), min(j, d.shape[1] - 1)] > -0.75 or rng.random() < 0.55:
            continue
        r = rng.uniform(0.16, 0.42)
        c.stamp(x, z + 0.09, 0.9, PATH_EDGE, lambda X, Z, r=r: slab(X, Z, 0, 0, r * 1.45, r, r * 0.85), 0.75)
        c.stamp(x, z, 0.9, SLAB, lambda X, Z, r=r: slab(X, Z, 0, 0, r * 1.35, r * 0.9, r * 0.8), 0.9)
    for d, color in bases:
        c.fill(d - 0.3, TURF)
        c.fill(d, color)
        c.mix(np.clip(1 - np.abs(d + 0.45) / 0.3, 0, 1) * 0.35, "#FFFFFF")
        c.grain(d, 2.4, 0.02, 9)
        c.grain(d, 0.3, 0.03, 10)
    return np.clip(c.px, 0, 1)


def picture(k=32):
    """paint(k), kept in out/ until this file or the layout changes: every tile is cut from it."""
    path = os.path.join(HERE, "out", f"hubfloor_{k}.npy")
    if not os.path.exists(path) or os.path.getmtime(path) < max(os.path.getmtime(p) for p in (__file__, LAYOUT)):
        np.save(path, (paint(k) * 255 + 0.5).astype(np.uint8))
    return np.load(path, mmap_mode="r")
