"""Finishes the Studio screenshots: crop to 16:9, strong blue sky, colour, words and arrows.

py -3 assets/studio_thumbs/post.py <folder with NN.jpg> <output folder> [numbers...]
"""
import math, random, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
ONLY = [int(a) for a in sys.argv[3:]]
W, H = 1920, 1080
K = W / 1744  # screenshot pixels -> picture pixels
TOP = (1080 - 1744 * 9 / 16) / 2
FONT = str(sorted(Path.home().glob("AppData/Local/Roblox/Versions/*/content/fonts/FredokaOne-Regular.ttf"))[0])
RED, INK, WHITE, GREEN, GOLD = "#ff1e2d", "#101014", "#ffffff", "#2fe02f", "#ffd21a"
RAINBOW = ("#ff2020", "#ff9a00", "#ffee00", "#2be32b", "#1f8bff", "#b13cff")


def rgb(c):
    return tuple(int(c[i : i + 2], 16) for i in (1, 3, 5))


# screenshot row where the ground starts (right side); below it nothing counts as sky. 9999 = sky everywhere
GROUND = {2: 382, 3: 443, 4: 626, 5: 617, 6: 454, 7: 394, 8: 661, 9: 310, 10: 550, 11: 504, 12: 458, 13: 624, 14: 643,
          15: 410, 16: 487, 17: 9999, 18: 519, 19: 9999, 20: 572, 21: 467, 22: 0, 23: 720, 24: 478, 25: 582}
SEED = {10: (700, 250)}
EXTRA = {19: (1600, 790)}


def flood(ok, seeds):
    m = Image.fromarray((ok * 255).astype("uint8")).copy()
    for x, y in seeds:
        if m.getpixel((x, y)) == 255:
            ImageDraw.floodfill(m, (x, y), 128)
    return np.asarray(m) == 128


def base(n):
    im = Image.open(SRC / f"{n:02d}.jpg").convert("RGB").crop((0, round(TOP), 1744, round(1080 - TOP)))
    a = np.asarray(im).astype(float)
    h, w = a.shape[:2]
    ground = min(h, max(0, GROUND[n] - round(TOP)))
    if ground:
        stop = min(h, ground + 34)
        yy, xx = np.mgrid[0:h, 0:w]
        x, y = xx / w - 0.5, yy / max(1, ground)
        terms = np.stack([x**i * y**k for i in (0, 1, 2) for k in range(6)], -1)
        seeds = [SEED[n]] if n in SEED else [(q, 1) for q in range(3, w, 40)]
        bluish = (a[..., 2] > a[..., 0] - 1) & (a[..., 2] >= a[..., 1] - 1) & (yy < ground)
        first = np.array(im)[seeds[0][1], seeds[0][0]].astype(float) if n in SEED else np.median(a[1], 0)
        # start from the top and fit the smooth sky colour, then keep only what matches it
        row, last = np.zeros((h, 3)), first
        for r in range(h):
            q = a[r][bluish[r] & (np.abs(a[r] - last).max(1) < 14)]
            if len(q) > 40:
                last = np.median(q, 0)
            row[r] = last
        sky = flood(bluish & (np.abs(a - row[:, None]).max(2) < 22), seeds)
        for tol in (16, 10, 8):
            pick = np.argwhere(sky)
            pick = pick[np.random.default_rng(1).integers(0, len(pick), 30000)]
            fit = np.linalg.lstsq(terms[pick[:, 0], pick[:, 1]], a[pick[:, 0], pick[:, 1]], rcond=None)[0]
            off = np.abs(a - terms @ fit).max(2)
            sky = flood((off < tol) & (yy < stop), seeds)
        # closed-in pockets of sky: large and very smooth
        rest = (off < (15 if ground == h else 6)) & ~sky & (yy < ground)
        m = Image.fromarray((rest * 255).astype("uint8")).filter(ImageFilter.MinFilter(3)).copy()
        for r in range(4, ground, 9):
            for c in range(4, w, 9):
                if m.getpixel((c, r)) == 255:
                    ImageDraw.floodfill(m, (c, r), 100)
                    got = np.asarray(m) == 100
                    if got.sum() > 260 and off[got].mean() < (9 if ground == h else 3):
                        grown = np.asarray(Image.fromarray((got * 255).astype("uint8")).filter(ImageFilter.MaxFilter(5))) > 0
                        sky = sky | (grown & (off < 18))
                    m = m.point(lambda v: 0 if v == 100 else v)
        if n in EXTRA:  # a gap the smooth fit cannot reach
            f = im.copy()
            ImageDraw.floodfill(f, EXTRA[n], (255, 0, 255), thresh=34)
            sky = sky | (np.abs(np.asarray(f).astype(int) - [255, 0, 255]).max(2) == 0)
        t = np.clip(np.arange(h) / ground, 0, 1)[:, None] ** 1.15
        g = np.array([18, 122, 255.0]) + (np.array([170, 228, 255.0]) - np.array([18, 122, 255.0])) * t
        new = np.repeat(g[:, None], w, 1)
        if ground < h:  # one side of the ground ends a little lower: level it
            band = a[ground + 3 : ground + 40][~sky[ground + 3 : ground + 40]]
            side = a[stop + 4 : stop + 14, :40].reshape(-1, 3)
            new[ground:] = np.median(side, 0) if len(side) else np.median(band, 0)
        soft = np.asarray(Image.fromarray((sky * 255).astype("uint8")).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.8))).astype(float)[..., None] / 255
        a = a * (1 - soft) + new * soft
    im = Image.fromarray(a.clip(0, 255).astype("uint8")).resize((W, H), Image.LANCZOS)
    im = ImageEnhance.Color(im).enhance(1.16)
    im = ImageEnhance.Contrast(im).enhance(1.09)
    return im.filter(ImageFilter.UnsharpMask(2, 60, 2)).convert("RGBA")


def at(x, y):
    return x * K, (y - TOP) * K


def shadow(layer):
    s = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    al = layer.getchannel("A").filter(ImageFilter.GaussianBlur(7)).point(lambda v: v // 2)
    s.putalpha(al.transform(al.size, Image.AFFINE, (1, 0, 0, 0, 1, -9)))
    return s


def words(im, text, pos, size, fill=WHITE, tilt=0, edge=INK):
    f = ImageFont.truetype(FONT, size)
    w = size // 8
    x0, y0, x1, y1 = f.getbbox(text, stroke_width=w)
    o = Image.new("RGBA", (x1 - x0 + 60, y1 - y0 + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(o)
    p = (30 - x0, 30 - y0)
    d.text(p, text, font=f, fill=edge, stroke_width=w, stroke_fill=edge)
    if isinstance(fill, str):
        d.text(p, text, font=f, fill=fill)
    else:
        m = Image.new("L", o.size, 0)
        ImageDraw.Draw(m).text(p, text, font=f, fill=255)
        t = np.linspace(0, len(fill) - 1, o.width)
        c = np.stack([np.interp(t, range(len(fill)), [rgb(q)[i] for q in fill]) for i in range(3)], 1)
        o.paste(Image.fromarray(np.repeat(c[None], o.height, 0).astype("uint8")).convert("RGBA"), (0, 0), m)
    o = o.rotate(tilt, expand=True, resample=Image.BICUBIC)
    full = Image.new("RGBA", im.size, (0, 0, 0, 0))
    full.paste(o, (int(pos[0] - o.width / 2), int(pos[1] - o.height / 2)))
    im.alpha_composite(shadow(full))
    im.alpha_composite(full)


def outlined(im, draw, rim=11, edge=(255, 255, 255)):
    big = Image.new("L", im.size, 0)
    o = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw(ImageDraw.Draw(o))
    big = o.getchannel("A").filter(ImageFilter.GaussianBlur(rim / 2)).point(lambda v: min(255, v * 7))
    e = Image.new("RGBA", im.size, edge + (0,))
    e.putalpha(big)
    e.alpha_composite(o)
    im.alpha_composite(shadow(e))
    im.alpha_composite(e)


def arrow(im, a, b, bend=0.25, wide=54, colour=RED):
    a, b = np.array(a, float), np.array(b, float)
    mid = (a + b) / 2 + np.array([-(b - a)[1], (b - a)[0]]) * bend
    t = np.linspace(0, 1, 50)[:, None]
    p = (1 - t) ** 2 * a + 2 * t * (1 - t) * mid + t**2 * b
    d = (b - mid) / np.linalg.norm(b - mid)
    n = np.array([-d[1], d[0]])
    neck = b - d * wide * 1.7
    keep = p[np.linalg.norm(p - b, axis=1) > wide * 1.7]
    g = np.gradient(keep, axis=0)
    g /= np.linalg.norm(g, axis=1)[:, None]
    s = np.stack([-g[:, 1], g[:, 0]], 1) * np.linspace(0.5, 1, len(keep))[:, None] * wide / 2
    pts = np.concatenate([keep + s, [neck + n * wide * 1.2, b, neck - n * wide * 1.2], (keep - s)[::-1]])
    outlined(im, lambda q: q.polygon([tuple(v) for v in pts], fill=rgb(colour) + (255,)))


def bangs(im, pos, size=190, n=2, tilt=10):
    words(im, "!" * n, pos, size, RED, tilt, WHITE)


def burst(im, c, r):
    rnd = random.Random(3)
    for k, col in ((1, "#ff5a00"), (0.72, "#ffb400"), (0.45, "#fff6b0")):
        pts = []
        for i in range(28):
            q = r * k * (rnd.uniform(0.9, 1.15) if i % 2 == 0 else 0.55)
            pts.append((c[0] + q * math.cos(i / 28 * math.tau), c[1] + q * math.sin(i / 28 * math.tau)))
        if k == 1:
            outlined(im, lambda d: d.polygon(pts, fill=rgb(col) + (255,)), 10, (120, 20, 0))
        else:
            ImageDraw.Draw(im).polygon(pts, fill=col)


def bubble(im, text, box, tail, size):
    def draw(d):
        d.polygon(tail, fill=(255, 255, 255, 255))
        d.rounded_rectangle(box, 46, fill=(255, 255, 255, 255))
    outlined(im, draw, 12, (16, 16, 20))
    ImageDraw.Draw(im).text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, font=ImageFont.truetype(FONT, size), fill=INK, anchor="mm")


def p02(im):
    words(im, "1", (600, 150), 210, GOLD, 4); words(im, "VS", (800, 160), 120); words(im, "1,000", (1160, 150), 210, RED, -3, WHITE)
def p03(im): bangs(im, (560, 300), 210)
def p04(im):
    words(im, "20 HP", (215, 745), 110, "#12b812", 4, WHITE); words(im, "100,000 HP", (650, 120), 150, RED, 3, WHITE); arrow(im, (700, 230), (1120, 340), -0.25)
def p05(im): bangs(im, (290, 200), 170)
def p06(im):
    words(im, "LV 1", at(465, 455), 100); words(im, "LV 10", at(850, 370), 110, "#59c8ff"); words(im, "MAX", at(1300, 118), 130, RAINBOW)
    arrow(im, at(590, 640), at(682, 745), -0.35, 38); arrow(im, at(985, 590), at(1102, 700), -0.35, 38)
def p07(im):
    words(im, "CHOOSE 1", (960, 130), 180, RED, 0, WHITE)
def p08(im): words(im, "BOSS", (330, 180), 180); words(im, "???", (740, 180), 200, RAINBOW); arrow(im, (820, 300), (1060, 420), 0.3)
def p09(im):
    bubble(im, "it's safe, jump!", (650, 60, 1290, 200), [(690, 70), (690, 150), (478, 125)], 84)
def p10(im): pass
def p11(im): words(im, "HELP!", (1360, 170), 190, WHITE, -8)
def p12(im): burst(im, at(935, 600), 190)
def p13(im): bangs(im, (330, 170), 190, 2, 12)
def p14(im): words(im, "BEHIND YOU!", (480, 150), 130, RED, 3, WHITE)
def p15(im): words(im, "DON'T LET GO!", (480, 150), 125, WHITE, 3)
def p16(im): words(im, "YOU", at(560, 420), 150, "#2f8bff", 6, WHITE); arrow(im, at(560, 500), at(690, 590), 0.2, 40, "#2f8bff")
def p17(im): pass
def p18(im): words(im, "???", at(1440, 575), 120, RAINBOW)
def p19(im): bangs(im, at(335, 440), 170)
def p20(im): arrow(im, at(850, 140), at(1135, 285), -0.25, 50)
def p21(im):
    for x, y, s in ((1060, 330, 150), (1330, 520, 120), (1420, 280, 160)):
        words(im, "?", at(x, y), s, RED, random.Random(x).uniform(-14, 14), WHITE)
    words(im, "SHHH!", at(330, 180), 130)
def p22(im): bangs(im, at(1000, 235), 120)


def p23(im):
    bubble(im, "WAIT FOR ME!!", (1300, 330, 1870, 470), [(1340, 450), (1450, 450), (1270, 575)], 74)
def p24(im): words(im, "BRING IT ON!", (960, 160), 185, GOLD, -2)
def p25(im):
    bubble(im, "best day ever :)", (50, 90, 640, 230), [(300, 220), (400, 220), (640, 640)], 70)


OUT.mkdir(parents=True, exist_ok=True)
NAMES = dict(zip(range(2, 26), "1_vs_1000 face_to_face hp grabbed levels choose_1 boss_unknown its_safe in_the_mouth help_pile rocket first_person behind_you dont_let_go you_vs_red tiny_planet monster_wall giant treasure hiding surrounded wait_for_me bring_it_on best_day".split()))
for n in ONLY or NAMES:
    im = base(n)
    globals()[f"p{n:02d}"](im)
    im.convert("RGB").save(OUT / f"{n:02d}_{NAMES[n]}.png")
    print(n, end=" ", flush=True)
