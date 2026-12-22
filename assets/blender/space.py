"""Three seamless space skies for Roblox:  py -3 space.py [blue violet teal] [--size 1024]

Writes out/sky/<name>_<ft|bk|lf|rt|up|dn>.png and out/sky/<name>_sheet.png. Every pixel's colour is a function of its
3D direction only, so neighbouring faces agree along their edges by construction (check() measures it).

HOW THE FACES MAP (Roblox: X right, Y up, a camera without rotation looks along -Z)
Seen from inside, head up. d = direction of a pixel; u goes 0..1 left to right, v 0..1 top to bottom; a = 2u - 1, b = 1 - 2v:
    SkyboxFt  looks along -Z    d = ( a,  b, -1)     its right edge meets Lf
    SkyboxLf  looks along +X    d = ( 1,  b,  a)     its right edge meets Bk     (yes: Lf is on the right hand of Ft)
    SkyboxBk  looks along +Z    d = (-a,  b,  1)     its right edge meets Rt
    SkyboxRt  looks along -X    d = (-1,  b, -a)     its right edge meets Ft
    SkyboxUp  looks along +Y    right edge touches Ft, top Lf, left Bk, bottom Rt
    SkyboxDn  looks along -Y    right edge touches Ft, top Rt, left Bk, bottom Lf
Which edges touch was measured on Roblox's own default sky (sky512_*.tex in the Studio folder, seams match within 2 of
255). That Ft is the -Z side is an assumption; if wrong, the whole sky is only turned, without seams.
Inside this script faces have plain names (rt = +X, lf = -X, up / dn unturned); NAMES and TURN convert on saving.
"""

import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "sky")
FACES = ("ft", "rt", "bk", "lf", "up", "dn")
NAMES = {"ft": "ft", "rt": "lf", "bk": "bk", "lf": "rt", "up": "up", "dn": "dn"}
TURN = {"up": 1, "dn": 3}  # quarter turns counter-clockwise, applied to the plain cross layout (bottom of up / top of dn touch ft)


def rgb(c):
    return np.array([int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)


# deep = the dark ground, clouds = (colour, noise scale, seed, threshold, strength), stars tint
SKIES = {
    "blue": dict(low="#070C2E", high="#122A66", seed=11, clouds=(("#1E5AC8", 1.3, 1, 0.05, 0.75), ("#5A48D8", 1.7, 5, 0.18, 0.60), ("#28B4E8", 2.3, 9, 0.30, 0.55)), tints=("#FFFFFF", "#A8DCFF", "#FFE9A0")),
    "violet": dict(low="#140A34", high="#34186C", seed=23, clouds=(("#7A2EC8", 1.3, 2, 0.05, 0.75), ("#D83AA8", 1.7, 6, 0.20, 0.55), ("#4A52E8", 2.2, 12, 0.24, 0.55)), tints=("#FFFFFF", "#FFC0F0", "#FFE9A0")),
    "teal": dict(low="#04182E", high="#0C3C56", seed=37, clouds=(("#0E8C94", 1.3, 3, 0.05, 0.75), ("#28C89A", 1.7, 7, 0.22, 0.50), ("#2A5CC8", 2.1, 14, 0.20, 0.60)), tints=("#FFFFFF", "#A8FFE8", "#FFE9A0")),
}


# ------------------------------------------------------------------ directions
def directions(face, n, edge=False):
    """Unit direction of every pixel. edge = put the outer pixels exactly on the cube's edges (Roblox clamps there)."""
    t = np.linspace(0, 1, n) if edge else (np.arange(n) + 0.5) / n
    a, b = np.meshgrid(2 * t - 1, 1 - 2 * t)
    o = np.ones_like(a)
    d = {
        "ft": (a, b, -o),
        "rt": (o, b, a),
        "bk": (-a, b, o),
        "lf": (-o, b, -a),
        "up": (a, o, b),  # bottom edge (b = -1) touches ft
        "dn": (a, -o, -b),  # top edge (b = 1) touches ft
    }[face]
    d = np.stack(d, -1)
    return (d / np.linalg.norm(d, axis=-1, keepdims=True)).astype(np.float32)


# ------------------------------------------------------------------ noise on the sphere
def smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def gnoise(p, seed):
    """Gradient noise in 3D, about -1..1."""
    i = np.floor(p).astype(np.int64)
    f = (p - i).astype(np.float32)
    w = f * f * f * (f * (f * 6 - 15) + 10)
    grad = np.random.default_rng(99).normal(size=(256, 3)).astype(np.float32)
    grad /= np.linalg.norm(grad, axis=1)[:, None]
    total = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                h = ((i[..., 0] + dx) * 374761393 + (i[..., 1] + dy) * 668265263 + (i[..., 2] + dz) * 1440662683 + seed * 974634777) & 0xFFFFFFFF
                h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
                g = grad[(h ^ (h >> 16)) & 255]
                dot = g[..., 0] * (f[..., 0] - dx) + g[..., 1] * (f[..., 1] - dy) + g[..., 2] * (f[..., 2] - dz)
                k = (w[..., 0] if dx else 1 - w[..., 0]) * (w[..., 1] if dy else 1 - w[..., 1]) * (w[..., 2] if dz else 1 - w[..., 2])
                total = total + dot * k
    return total * 1.6


def fbm(p, seed, octaves):
    return sum(gnoise(p * 2**o + 3.7 * o, seed + 31 * o) / 2**o for o in range(octaves)) / 1.5


# ------------------------------------------------------------------ the picture
def points(n, seed):
    v = np.random.default_rng(seed).normal(size=(n, 3))
    return (v / np.linalg.norm(v, axis=1)[:, None]).astype(np.float32)


def sky(d, s, px):
    """Colour for directions d (h, w, 3). px = size of one pixel in radians."""
    seed = s["seed"]
    warp = np.stack([fbm(d * 1.6, seed + 200 + k, 2) for k in range(3)], -1)
    q = d + 0.45 * warp
    base = smooth(fbm(q * 1.1, seed + 50, 2), -0.5, 0.6)[..., None]
    col = rgb(s["low"]) * (1 - base) + rgb(s["high"]) * base
    for c, scale, sd, cut, power in s["clouds"]:
        n = fbm(q * scale, seed + sd * 13, 4)
        # two soft steps on top of a wide glow: painted cloud shapes instead of smoke
        glow = smooth(n, cut - 0.35, cut + 0.5)
        step = 0.5 * smooth(n, cut, cut + 0.05) + 0.5 * smooth(n, cut + 0.17, cut + 0.22)
        a = (power * (0.55 * glow + 0.30 * step))[..., None]
        col = col * (1 - a) + rgb(c) * a
    return col


def add_stars(col, d, s, px):
    """Dust, small round stars and a few big four-pointed ones. Drawn by direction, so they cross face edges cleanly."""
    h, w, _ = d.shape
    flat = d.reshape(-1, 3)
    out = col.reshape(-1, 3).copy()
    tints = [rgb(c) for c in s["tints"]]
    rng = np.random.default_rng(s["seed"])
    axis = flat[np.argmin(np.abs(flat - d[h // 2, w // 2]).sum(1))]
    lim = np.cos(np.radians(60))

    def paint(centres, sizes, kind):
        for i, (c, r) in enumerate(zip(centres, sizes)):
            if c @ axis < lim - 0.3:
                continue
            reach = np.cos(min(1.2, r * (9 if kind == "big" else 3.5)))
            # bounding box on the face keeps this quick
            hit = np.nonzero(flat @ c > reach)[0]
            if not len(hit):
                continue
            up = np.array((0, 1, 0), np.float32) if abs(c[1]) < 0.9 else np.array((1, 0, 0), np.float32)
            x = np.cross(up, c)
            x /= np.linalg.norm(x)
            y = np.cross(c, x)
            v = flat[hit]
            u, t = v @ x, v @ y
            q = np.hypot(u, t)
            tint = tints[i % 3 if kind == "big" else (0 if i % 5 < 3 else 1 + i % 2)]
            if kind == "big":
                a, b = np.abs(u), np.abs(t)
                star = (np.sqrt(a) + np.sqrt(b)) ** 2 / (4.2 * r)  # astroid with four long points
                body = smooth(star, 1.0 + px / r, 1.0 - px / r)
                core = smooth(q, r * 0.95 + px, r * 0.95 - px)
                glow = 0.42 * np.exp(-((q / (3.0 * r)) ** 2)) * smooth(q, 8.6 * r, 5 * r)
                m = np.maximum(body, core)[:, None]
                out[hit] += (tint - out[hit]) * glow[:, None]
                out[hit] += (tint * 0.35 + 0.65 - out[hit]) * m
            else:
                m = smooth(q, r + px * 0.8, r - px * 0.8)
                glow = 0.25 * np.exp(-((q / (1.5 * r)) ** 2)) * smooth(q, 3.4 * r, 2 * r)
                k = np.maximum(m, glow) * (0.6 + 0.4 * ((i * 7) % 5) / 4)
                out[hit] += (tint - out[hit]) * k[:, None]

    paint(points(1100, s["seed"] + 1), 0.0016 + 0.0012 * rng.random(1100), "small")
    paint(points(230, s["seed"] + 2), 0.0034 + 0.0026 * rng.random(230), "small")
    paint(points(26, s["seed"] + 3), 0.008 + 0.008 * rng.random(26) ** 2, "big")
    return out.reshape(h, w, 3)


def render(name, n):
    s = SKIES[name]
    px = 2.0 / n
    faces = {}
    for f in FACES:
        d = directions(f, n, edge=True)
        c = add_stars(sky(d, s, px), d, s, px)
        # fine fixed grain hides banding in the dark gradients (depends on direction too, so edges still match)
        g = np.sin(d @ np.array((1270.1, 3110.7, 2690.5), np.float32)) * 0.7 / 255
        faces[f] = (np.clip(c + g[..., None], 0, 1) * 255 + 0.5).astype(np.uint8)
    return faces


def check(faces):
    """Largest colour step (0..255) between touching edge pixels, in the plain layout."""
    f = faces
    pairs = {
        "ft|rt": (f["ft"][:, -1], f["rt"][:, 0]), "rt|bk": (f["rt"][:, -1], f["bk"][:, 0]), "bk|lf": (f["bk"][:, -1], f["lf"][:, 0]), "lf|ft": (f["lf"][:, -1], f["ft"][:, 0]),
        "ft|up": (f["ft"][0], f["up"][-1]), "bk|up": (f["bk"][0], f["up"][0][::-1]), "rt|up": (f["rt"][0], f["up"][:, -1][::-1]), "lf|up": (f["lf"][0], f["up"][:, 0]),
        "ft|dn": (f["ft"][-1], f["dn"][0]), "bk|dn": (f["bk"][-1], f["dn"][-1][::-1]), "rt|dn": (f["rt"][-1], f["dn"][:, -1]), "lf|dn": (f["lf"][-1], f["dn"][:, 0][::-1]),
    }
    return {k: int(np.abs(a.astype(int) - b.astype(int)).max()) for k, (a, b) in pairs.items()}


def main():
    args = sys.argv[1:]
    n = int(args[args.index("--size") + 1]) if "--size" in args else 1024
    os.makedirs(OUT, exist_ok=True)
    for name in [a for a in args if a in SKIES] or list(SKIES):
        faces = render(name, n)
        print(name, "worst edge step", max(check(faces).values()), "mean brightness %.2f" % (np.mean([f.mean() for f in faces.values()]) / 255))
        for f, im in faces.items():
            Image.fromarray(np.rot90(im, TURN.get(f, 0))).save(os.path.join(OUT, f"{name}_{NAMES[f]}.png"))
        k = 480  # sheet: the plain cross, so every seam that touches can be judged by eye
        sheet = Image.new("RGB", (4 * k, 3 * k), (90, 90, 90))
        for f, (x, y) in {"lf": (0, 1), "ft": (1, 1), "rt": (2, 1), "bk": (3, 1), "up": (1, 0), "dn": (1, 2)}.items():
            sheet.paste(Image.fromarray(faces[f]).resize((k, k), Image.LANCZOS), (x * k, y * k))
        sheet.save(os.path.join(OUT, f"{name}_sheet.png"))


if __name__ == "__main__":
    main()
