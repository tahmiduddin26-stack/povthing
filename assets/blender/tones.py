"""More shades for the ball of every little planet: whatever globes.py or a globe_<id>.py painted, widen() cuts it into
patches of deeper, sunlit and neighbouring tones, like client/Game/GroundTones does with the ground of the arenas.
Shapes, coast lines and chequers stay where they are, only their shades change from place to place.
"""

import zlib

import numpy as np

COOL, WARM = 0.66, 0.13  # shade leans to blue, sunlight to yellow
SAND = 0.12  # oranges and sand turn golden at most, never lime


def _to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c < 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def _to_linear(c):
    return np.where(c < 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def _hsv(c):
    v, low = c.max(1), c.min(1)
    d = v - low
    k = np.where(d < 1e-6, 1, d)
    r, g, b = c.T
    h = np.where(v == r, (g - b) / k % 6, np.where(v == g, (b - r) / k + 2, (r - g) / k + 4)) / 6
    return h, np.where(v > 0, d / np.maximum(v, 1e-6), 0), v


def _rgb(h, s, v):
    k = (np.array((5, 3, 1))[None] + h[:, None] * 6) % 6
    return v[:, None] * (1 - s[:, None] * np.clip(np.minimum(k, 4 - k), 0, 1))


def _lean(h, to, most):
    return np.clip((to - h + 0.5) % 1 - 0.5, -most, most)


def widen(p, name):
    """p = a Paint that is finished, name = the globe's (each gets its own patches)."""
    seed = zlib.crc32(name.encode()) % 900

    def patch(field, share, soft=0.012):
        """1 on the highest `share` of the ball, with a crisp edge."""
        t = np.clip((field - np.quantile(field, 1 - share)) / soft + 0.5, 0, 1)
        return t * t * (3 - 2 * t)

    hills, sides = p.noise(1.7, seed), p.noise(2.1, seed + 40)
    deep, deeper = patch(hills, 0.34), patch(hills, 0.14)
    light, lighter = patch(-hills, 0.32), patch(-hills, 0.12)
    one, other = patch(sides, 0.3), patch(-sides, 0.26)
    for key in ("col", "col2"):
        h, s, v = _hsv(_to_srgb(getattr(p, key)))
        full = np.clip(s / 0.3, 0, 1)  # snow, cream and metal only get a tint, no dirty grey
        turn = _lean(h, COOL, 0.03) * (deep + deeper) + _lean(h, WARM, 0.03) * (light + lighter) + 0.035 * one - 0.03 * other
        fiery = (h < 0.17) | (h > 0.95)
        turn = np.where(fiery & (turn < 0), turn * 0.35, turn)  # orange in the shade is brown, not red
        h1 = h + turn * full
        h1 = np.where((h < SAND) & (h1 > SAND), SAND, h1)
        h1 = np.where(full < 0.5, np.where(deep > 0.5, 0.6, h1), h1)
        s1 = s * (1 + 0.1 * deep + 0.08 * lighter - 0.1 * other) + (1 - full) * (0.07 * deep + 0.06 * deeper)
        dim = 0.35 + 0.65 * full
        v1 = v * (1 - 0.2 * deep * dim) * (1 - 0.2 * deeper * dim) * (1 + 0.14 * light) * (1 + 0.13 * lighter) + 0.03 * light
        setattr(p, key, _to_linear(_rgb(h1 % 1, np.clip(s1, 0, 1), np.clip(v1, 0, 1))))
