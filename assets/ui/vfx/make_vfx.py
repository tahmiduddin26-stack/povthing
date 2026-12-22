"""Draws the textures of the big effects: pure white, the shape is in the alpha, so one upload can be any colour.
py -3 make_vfx.py   writes the PNGs next to this file. Needs numpy and Pillow."""
from pathlib import Path
import numpy as np
from PIL import Image

N = 1024
OUT = Path(__file__).parent
axis = (np.arange(N) + 0.5) / N * 2 - 1
X, Y = np.meshgrid(axis, axis)
R, A = np.hypot(X, Y), np.arctan2(Y, X)
rng = np.random.default_rng(7)


def smooth(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def save(name, alpha):
    img = np.full((N, N, 4), 255, np.uint8)
    img[..., 3] = (np.clip(alpha, 0, 1) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(img).save(OUT / f"{name}.png", optimize=True)
    print(name)


def gap(center):
    """angle between every pixel and `center`"""
    return np.abs((A - center + np.pi) % (2 * np.pi) - np.pi)


def needles(count, wide, lengths):
    """long pointed triangles from the middle"""
    out = np.zeros((N, N))
    for i in range(count):
        long = lengths[i % len(lengths)]
        off = gap(i / count * 2 * np.pi - np.pi)
        edge = wide * np.clip(1 - R / long, 0, 1)
        out = np.maximum(out, (1 - smooth(edge - 0.012, edge + 0.004, off * R + 1e-6)) * (R < long))
    return out


def goo_ring():
    # a thick wobbly ring: round lobes outside, thin film inside, drops torn off
    lobes = 0.80 + 0.045 * np.sin(A * 9) + 0.03 * np.sin(A * 14 + 1.7) + 0.02 * np.sin(A * 23 + 0.6)
    ring = smooth(0.60, 0.70, R + 0.02 * np.sin(A * 11)) * (1 - smooth(lobes - 0.012, lobes + 0.004, R))
    film = smooth(0.25, 0.68, R) ** 2 * 0.35 * (R < lobes)
    out = np.maximum(ring, film)
    for i in range(16):
        a, r, s = i / 16 * 2 * np.pi + rng.uniform(-0.12, 0.12), rng.uniform(0.89, 0.94), rng.uniform(0.014, 0.034)
        d = np.hypot(X - r * np.cos(a), Y - r * np.sin(a))
        out = np.maximum(out, 1 - smooth(s - 0.008, s, d))
    return out


def frost_star():
    # six big needles with side branches, like a snow crystal
    out = np.zeros((N, N))

    def line(x0, y0, x1, y1, w):
        nonlocal out
        dx, dy = x1 - x0, y1 - y0
        t = np.clip(((X - x0) * dx + (Y - y0) * dy) / (dx * dx + dy * dy), 0, 1)
        d = np.hypot(X - x0 - t * dx, Y - y0 - t * dy)
        half = w * (1 - 0.85 * t)
        out = np.maximum(out, 1 - smooth(half - 0.004, half + 0.004, d))

    for i in range(12):
        a, long = i / 12 * 2 * np.pi, 0.96 if i % 2 == 0 else 0.56
        c, s = np.cos(a), np.sin(a)
        line(0, 0, c * long, s * long, 0.032 if i % 2 == 0 else 0.02)
        for k, at in enumerate((0.36, 0.56, 0.74) if i % 2 == 0 else (0.38,)):
            for sign in (-1, 1):
                b, n = a + sign * 0.85, 0.24 - 0.055 * k
                line(c * at, s * at, c * at + np.cos(b) * n, s * at + np.sin(b) * n, 0.016)
    haze = np.clip(1 - R, 0, 1) ** 1.6 * 0.4
    return np.maximum(out, haze) * (1 - smooth(0.96, 1.0, R))


def sun_spikes():
    # a few long needles and many short ones round a ring
    out = needles(8, 0.085, [0.98, 0.78])
    out = np.maximum(out, needles(40, 0.05, [0.62, 0.45, 0.7, 0.5, 0.56]) * 0.85)
    ring = np.exp(-(((R - 0.4) / 0.018) ** 2))
    return np.maximum(out, ring) * smooth(0.05, 0.22, R)


def soft_dark():
    # flat in the middle, soft at the edge: the floor in shadow
    return 1 - smooth(0.55, 0.98, R)


save("goo_ring", goo_ring())
save("frost_star", frost_star())
save("sun_spikes", sun_spikes())
save("soft_dark", soft_dark())
