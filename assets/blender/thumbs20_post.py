"""Puts the layers of thumbs20.py on their backgrounds and adds words, arrows and effects.

py -3 assets/blender/thumbs20_post.py <folder with the layers> <folder for the pictures> [--only leap,eyes]
"""

import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2])
ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
W, H = 1920, 1080
FONTS = sorted(Path.home().glob("AppData/Local/Roblox/Versions/*/content/fonts/FredokaOne-Regular.ttf"))[0].parent
ROUND, LOUD, BLACK = str(FONTS / "FredokaOne-Regular.ttf"), str(FONTS / "LuckiestGuy-Regular.ttf"), "C:/Windows/Fonts/ariblk.ttf"
RED, INK, WHITE, GOLD = "#ff1e2d", "#101014", "#ffffff", ("#fff36b", "#ff9d00")
RAINBOW = ("#ff2020", "#ff9a00", "#ffee00", "#2be32b", "#1f8bff", "#b13cff")


def rgb(c):
    return tuple(int(c.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))


def layer(name, size=(W, H)):
    return Image.open(SRC / f"{name}.png").convert("RGBA").resize(size, Image.LANCZOS)


def plain(c, size=(W, H)):
    return Image.new("RGBA", size, rgb(c) + (255,))


def fade(colours, size=(W, H), sideways=False):
    n = size[0] if sideways else size[1]
    c = np.array([rgb(x) for x in colours], float)
    at = np.linspace(0, len(c) - 1, n)
    line = np.stack([np.interp(at, range(len(c)), c[:, i]) for i in range(3)], 1)
    a = np.repeat(line[None] if sideways else line[:, None], size[1] if sideways else size[0], 0 if sideways else 1)
    return Image.fromarray(a.astype("uint8")).convert("RGBA")


def glow(inner, outer, at=(0.5, 0.5), reach=0.75, size=(W, H)):
    y, x = np.mgrid[0 : size[1], 0 : size[0]]
    d = np.hypot(x - at[0] * size[0], y - at[1] * size[1]) / (reach * size[0])
    d = np.clip(d, 0, 1)[..., None]
    return Image.fromarray((np.array(rgb(inner)) * (1 - d) + np.array(rgb(outer)) * d).astype("uint8")).convert("RGBA")


def rays(im, at, colour, alpha=60, n=18, turn=0.0):
    o = Image.new("RGBA", im.size, rgb(colour) + (0,))
    d = ImageDraw.Draw(o)
    for i in range(n):
        a, b = (i / n) * math.tau + turn, ((i + 0.5) / n) * math.tau + turn
        d.polygon([at, (at[0] + 3000 * math.cos(a), at[1] + 3000 * math.sin(a)), (at[0] + 3000 * math.cos(b), at[1] + 3000 * math.sin(b))], fill=rgb(colour) + (alpha,))
    im.alpha_composite(o)


def rim(im, width, colour):
    """an outline round everything that is not clear"""
    a = im.getchannel("A").filter(ImageFilter.GaussianBlur(width / 2)).point(lambda v: min(255, int(v * 6)))
    o = Image.new("RGBA", im.size, rgb(colour) + (0,))
    o.putalpha(a)
    o.alpha_composite(im)
    return o


def shade(im, dx=0, dy=18, blur=14, alpha=110):
    a = im.getchannel("A").filter(ImageFilter.GaussianBlur(blur)).point(lambda v: v * alpha // 255)
    o = Image.new("RGBA", im.size, (0, 0, 0, 0))
    o.putalpha(moved(a, dx, dy))
    return o


def moved(im, dx, dy):
    return im.transform(im.size, Image.AFFINE, (1, 0, -dx, 0, 1, -dy))


def silhouette(im, colour):
    o = Image.new("RGBA", im.size, rgb(colour) + (0,))
    o.putalpha(im.getchannel("A"))
    return o


def tint(im, dark, light):
    g = np.asarray(im.convert("L"), float)[..., None] / 255
    a = np.array(rgb(dark)) * (1 - g) + np.array(rgb(light)) * g
    o = Image.fromarray(a.astype("uint8")).convert("RGBA")
    o.putalpha(im.getchannel("A"))
    return o


def words(im, text, at, size, fill=WHITE, edge=INK, wide=None, font=ROUND, tilt=0, anchor="mm", second=None):
    """letters with a thick edge and a soft shadow; fill may be several colours, top to bottom or rainbow"""
    f = ImageFont.truetype(font, size)
    wide = size // 9 if wide is None else wide
    box = f.getbbox(text, stroke_width=wide)
    pad = 40
    w, h = box[2] - box[0] + pad * 2, box[3] - box[1] + pad * 2
    o = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(o)
    pos = (pad - box[0], pad - box[1])
    if second:
        d.text(pos, text, font=f, fill=rgb(second), stroke_width=wide + size // 16, stroke_fill=rgb(second))
    d.text(pos, text, font=f, fill=rgb(edge), stroke_width=wide, stroke_fill=rgb(edge))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).text(pos, text, font=f, fill=255)
    paint = plain(fill, (w, h)) if isinstance(fill, str) else fade(fill, (w, h), sideways=len(fill) > 3)
    o.paste(paint, (0, 0), m)
    if tilt:
        o = o.rotate(tilt, expand=True, resample=Image.BICUBIC)
    x = at[0] - (o.width // 2 if anchor[0] == "m" else 0 if anchor[0] == "l" else o.width)
    y = at[1] - o.height // 2
    full = Image.new("RGBA", im.size, (0, 0, 0, 0))
    full.paste(o, (int(x), int(y)))
    im.alpha_composite(shade(full, 0, 10, 8, 120))
    im.alpha_composite(full)


def arrow(im, a, b, colour=RED, wide=46, bend=0.0, edge=WHITE, rim_=12):
    """from a to b, bent sideways"""
    a, b = np.array(a, float), np.array(b, float)
    side = np.array([-(b - a)[1], (b - a)[0]])
    mid = (a + b) / 2 + side * bend
    t = np.linspace(0, 1, 40)[:, None]
    p = (1 - t) ** 2 * a + 2 * t * (1 - t) * mid + t**2 * b
    tip = p[-1]
    way = p[-1] - p[-4]
    way /= np.linalg.norm(way)
    n = np.array([-way[1], way[0]])
    neck = tip - way * wide * 1.9
    keep = np.array([q for q in p if np.dot(neck - q, way) > 0 or np.linalg.norm(q - tip) > wide * 2.2])
    d1 = np.gradient(keep, axis=0)
    d1 /= np.linalg.norm(d1, axis=1)[:, None]
    nn = np.stack([-d1[:, 1], d1[:, 0]], 1)
    grow = np.linspace(0.55, 1, len(keep))[:, None] * wide / 2
    pts = np.concatenate([keep + nn * grow, [neck + n * wide / 2, neck + n * wide * 1.25, tip, neck - n * wide * 1.25, neck - n * wide / 2], (keep - nn * grow)[::-1]])
    o = Image.new("RGBA", im.size, rgb(colour) + (0,))
    ImageDraw.Draw(o).polygon([tuple(q) for q in pts], fill=rgb(colour) + (255,))
    o = rim(o, rim_, edge)
    im.alpha_composite(shade(o, 0, 10, 8, 120))
    im.alpha_composite(o)


def bubble(im, text, box, tail, size):
    o = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(o)
    d.polygon(tail, fill="white")
    d.rounded_rectangle(box, 50, fill="white")
    im.alpha_composite(rim(o, 14, INK))
    ImageDraw.Draw(im).text(((box[0] + box[2]) / 2, (box[1] + box[3]) / 2), text, font=ImageFont.truetype(BLACK, size), fill=INK, anchor="mm")


def speed(im, at, colour=WHITE, n=46, inner=0.56, seed=1, alpha=190):
    rnd = random.Random(seed)
    o = Image.new("RGBA", im.size, rgb(colour) + (0,))
    d = ImageDraw.Draw(o)
    for i in range(n):
        a = (i + rnd.random()) / n * math.tau
        k = inner * rnd.uniform(0.95, 1.4)
        x, y = at[0] + W * k * math.cos(a), at[1] + H * k * 1.05 * math.sin(a)
        w = rnd.uniform(0.004, 0.011)
        d.polygon([(x, y), (at[0] + 2400 * math.cos(a - w), at[1] + 2400 * math.sin(a - w)), (at[0] + 2400 * math.cos(a + w), at[1] + 2400 * math.sin(a + w))], fill=rgb(colour) + (alpha,))
    im.alpha_composite(o)


def sky(im, seed=1, tones=("#1f8fff", "#8fdcff"), clouds=True, low=0.45):
    im.alpha_composite(fade(tones, im.size))
    if not clouds:
        return
    rnd = random.Random(seed)
    o = Image.new("RGBA", im.size, (255, 255, 255, 0))
    d = ImageDraw.Draw(o)
    for _ in range(4):
        x, y, k = rnd.uniform(0, im.width), rnd.uniform(0.05, low) * im.height, rnd.uniform(50, 100)
        for i in range(5):
            r = k * (1 - abs(i - 2) * 0.22)
            d.ellipse((x + (i - 2) * k * 0.9 - r, y - r, x + (i - 2) * k * 0.9 + r, y + r * 0.7), fill=(255, 255, 255, 235))
    im.alpha_composite(o)


def blot(im, at, r, colour, alpha=255, blur=60):
    o = Image.new("RGBA", im.size, rgb(colour) + (0,))
    ImageDraw.Draw(o).ellipse((at[0] - r[0], at[1] - r[1], at[0] + r[0], at[1] + r[1]), fill=rgb(colour) + (alpha,))
    im.alpha_composite(o.filter(ImageFilter.GaussianBlur(blur)))


def paste(im, top, at):
    full = Image.new("RGBA", im.size, (0, 0, 0, 0))
    full.paste(top, (int(at[0]), int(at[1])))
    im.alpha_composite(full)


def vignette(im, colour="#000000", power=170):
    y, x = np.mgrid[0:H, 0:W]
    d = np.clip(np.hypot((x - W / 2) / (W / 2), (y - H / 2) / (H / 2)) - 0.62, 0, 1) * power
    o = plain(colour)
    o.putalpha(Image.fromarray(np.clip(d, 0, 255).astype("uint8")))
    im.alpha_composite(o)


# ------------------------------------------------------------------ the pictures


def leap():
    im = plain("#12082e")
    im.alpha_composite(layer("leap_crowd").filter(ImageFilter.GaussianBlur(5 * W / 1920)))
    im.alpha_composite(layer("leap_beast"))
    vignette(im, "#0a0420", 230)
    im.alpha_composite(layer("leap_boy"))
    return im


def thousand():
    im = plain("#141b4a")
    im.alpha_composite(layer("thousand"))
    vignette(im, "#0a0a30", 220)
    words(im, "1", (470, 130), 230, GOLD, tilt=4)
    words(im, "VS", (735, 140), 120, WHITE)
    words(im, "1,000", (1230, 130), 230, RED, edge=WHITE, second=INK, tilt=-3)
    return im


def cards():
    im = plain("#ffffff")
    for i, (n, c, c2, name) in enumerate((("a", "#19b5ff", "#0a62d8", "BOOMERANG"), ("b", "#43d92f", "#118a1c", "TURRET"), ("c", "#c04bff", "#6a14c9", "BLACK HOLE"))):
        w, h = 540, 760
        up = i == 2
        card = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
        m = Image.new("L", card.size, 0)
        ImageDraw.Draw(m).rounded_rectangle((40, 40, w + 40, h + 40), 60, fill=255)
        card.paste(fade((c, c2), card.size), (0, 0), m)
        rays_ = Image.new("RGBA", card.size, (0, 0, 0, 0))
        rays(rays_, (310, 390), WHITE, 46, 12)
        rays_.putalpha(ImageChops.multiply(rays_.getchannel("A"), m))
        card.alpha_composite(rays_)
        paste(card, rim(layer(f"cards_{n}", (560, 560)), 12, WHITE), (30, 150))
        words(card, name, (310, 125), 74 if len(name) < 9 else 66, WHITE, edge=INK)
        card = rim(card, 22, "#ffe94a" if up else INK)
        if up:
            card = card.resize((int(card.width * 1.13), int(card.height * 1.13)), Image.LANCZOS)
        card = card.rotate((5, 0, -4)[i], expand=True, resample=Image.BICUBIC)
        full = Image.new("RGBA", im.size, (0, 0, 0, 0))
        full.paste(card, ((50, 655, 1200)[i], (215, 235, 140)[i]))
        im.alpha_composite(shade(full, 0, 22, 22, 120))
        im.alpha_composite(full)
    words(im, "CHOOSE 1", (W // 2 - 60, 115), 170, RED, edge=WHITE, second=INK)
    hand = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(hand)
    x, y = 1560, 730
    for bx in ((x, y, x + 78, y + 290), (x + 70, y + 130, x + 140, y + 300), (x + 132, y + 145, x + 200, y + 300), (x + 192, y + 165, x + 256, y + 300), (x, y + 190, x + 256, y + 350)):
        d.rounded_rectangle(bx, 36, fill="white")
    d.polygon([(x + 10, y + 330), (x - 75, y + 215), (x - 40, y + 180), (x + 20, y + 230)], fill="white")
    hand = rim(hand, 16, INK).rotate(14, center=(x, y), resample=Image.BICUBIC)
    im.alpha_composite(shade(hand, 0, 16, 12, 150))
    im.alpha_composite(hand)
    return im


def levels():
    im = plain("#000000")
    for i, (a, b) in enumerate((("#b9c2cf", "#6c7787"), ("#4fc3ff", "#0f63d6"), ("#ffd83d", "#ff6a00"))):
        p = glow(a, b, (0.5, 0.5), 0.9, (640, H))
        if i:
            rays(p, (320, 560), WHITE, 40 + i * 30, 14)
        pic = layer(f"levels_{i}", (700, 1080))
        if i == 2:
            pic = rim(pic, 14, WHITE)
        p.alpha_composite(pic.crop((30, 0, 670, 1080)))
        im.paste(p, (i * 640, 0))
    d = ImageDraw.Draw(im)
    for x in (640, 1280):
        d.rectangle((x - 7, 0, x + 7, H), fill="white")
    words(im, "LV 1", (320, 115), 150, WHITE)
    words(im, "LV 10", (960, 115), 170, WHITE)
    words(im, "MAX", (1600, 125), 215, RAINBOW)
    for x in (640, 1280):
        arrow(im, (x - 115, 560), (x + 125, 560), RED, 70)
    return im


def shadows():
    im = fade(("#ff5a00", "#ff9c1a", "#ffe08a"))
    blot(im, (1180, 560), (330, 330), "#fff6c8", 255, 8)
    far = silhouette(layer("shadows_far"), "#a33a0c")
    im.alpha_composite(far)
    haze = fade(("#ff9c1a", "#ffd070"))
    haze.putalpha(90)
    im.alpha_composite(haze)
    near = layer("shadows_near")
    im.alpha_composite(silhouette(near, "#1a0608"))
    im.alpha_composite(silhouette(layer("shadows_hero"), "#1a0608"))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 985, W, H), fill="#1a0608")
    x, y = 790, 500
    blot(im, (x + 90, y), (230, 150), "#fff3a0", 230, 50)
    rnd = random.Random(5)
    for r, c in ((230, "#ff3d00"), (170, "#ffb300"), (105, "#fffbe0")):
        pts = []
        for i in range(22):
            a = i / 22 * math.tau
            k = r * (1.0 if i % 2 else 0.45) * rnd.uniform(0.8, 1.1) * (1.5 if abs(a) < 0.5 or a > 5.8 else 0.8)
            pts.append((x + 70 + k * math.cos(a), y + k * 0.75 * math.sin(a)))
        d.polygon(pts, fill=c)
    return im


def biggun():
    im = plain("#e3121d")
    g = layer("biggun")
    im.alpha_composite(shade(g, 26, 40, 26, 120))
    im.alpha_composite(rim(g, 16, WHITE))
    return im


def mouth():
    im = plain("#1f8fff")
    sky(im, 4)
    im.alpha_composite(layer("mouth"))
    vignette(im, "#1a0008", 330)
    return im


def grabbed():
    im = fade(("#050b2e", "#0f3a6e", "#12a7a0"))
    blot(im, (1330, 470), (520, 430), "#29f0d0", 120, 120)
    im.alpha_composite(rim(layer("grabbed_back"), 10, "#38ffe0"))
    haze = fade(("#0a2a5e", "#0e8f96"))
    haze.putalpha(50)
    im.alpha_composite(haze)
    rnd = random.Random(2)
    d = ImageDraw.Draw(im)
    for _ in range(150):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        d.line((x, y, x - 14, y + 62), fill=(190, 240, 255, 255), width=2)
    im.alpha_composite(rim(layer("grabbed_front"), 8, "#d8fff8"))
    vignette(im, "#020618", 230)
    return im


def growth():
    im = plain("#ffffff")
    im.alpha_composite(fade(("#ffffff", "#e8ecf4")))
    f = layer("growth")
    im.alpha_composite(f)
    arrow(im, (480, 560), (900, 500), RED, 74, -0.18)
    words(im, "20 HP", (290, 410), 130, "#35d13a")
    words(im, "100,000 HP", (640, 135), 165, RED, edge=WHITE, second=INK)
    return im


def eyes():
    im = plain("#050308")
    blot(im, (1240, 420), (640, 420), "#3a0a12", 255, 150)
    im.alpha_composite(layer("eyes"))
    pic = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(pic)
    for x, way in ((1150, 1), (1530, -1)):
        d.polygon([(x - 150, 215 + 50 * -way), (x + 150, 215 + 50 * way), (x + 120, 335), (x, 372), (x - 120, 335)], fill="#ffd21a")
        d.ellipse((x - 30 - 60, 232, x + 30 - 60, 345), fill="#1a0004")
    blot(im, (1150, 280), (230, 150), "#ff5a00", 150, 60)
    blot(im, (1530, 280), (230, 150), "#ff5a00", 150, 60)
    im.alpha_composite(pic)
    vignette(im, "#000000", 330)
    words(im, "SHHH...", (1340, 900), 130, WHITE, edge="#000000", tilt=-3)
    return im


def rescue():
    im = plain("#7a2418")
    im.alpha_composite(layer("rescue"))
    vignette(im, "#4a0a00", 220)
    return im


def dummies():
    im = fade(("#cfe4fb", "#ffffff"))
    im.alpha_composite(layer("dummies_white"))
    red = tint(layer("dummies_red"), "#8c0010", "#ff6a6a")
    blue = tint(layer("dummies_blue"), "#0036b8", "#8fd0ff")
    for l in (red, blue):
        im.alpha_composite(shade(l, 14, 26, 18, 90))
        im.alpha_composite(rim(l, 8, WHITE))
    words(im, "YOU", (455, 120), 130, "#1f8bff", edge=WHITE, second=INK)
    arrow(im, (455, 195), (455, 290), "#1f8bff", 40)
    return im


def planet():
    im = glow("#6a2bd9", "#0a0524", (0.5, 0.55), 0.62)
    rnd = random.Random(6)
    d = ImageDraw.Draw(im)
    for _ in range(170):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.choice((1.5, 2, 3, 5))
        d.ellipse((x - r, y - r, x + r, y + r), fill="white")
    im.alpha_composite(rim(layer("planet"), 12, "#7df3ff"))
    return im


def heap():
    im = plain("#a6f01a")
    p = layer("heap")
    im.alpha_composite(silhouette(moved(p, 22, 22), "#5fa800"))
    im.alpha_composite(rim(p, 14, WHITE))
    words(im, "HELP!", (1290, 150), 190, WHITE, tilt=-8, font=LOUD)
    return im


def safe():
    im = plain("#ffffff")
    a = plain("#1f6fe8", (900, H))
    d = ImageDraw.Draw(a)
    for i in range(6):
        for j in range(6):
            if (i + j) % 2:
                d.rectangle((i * 180, j * 180, i * 180 + 180, j * 180 + 180), fill="#ffcf1a")
    a.alpha_composite(rim(layer("safe_a", (900, H)), 10, INK))
    b = plain("#1f8fff", (1100, H))
    sky(b, 7)
    b.alpha_composite(layer("safe_b", (1100, H)))
    im.paste(a, (0, 0))
    im.paste(b.crop((90, 0, 1100, H)), (910, 0))
    ImageDraw.Draw(im).rectangle((900, 0, 914, H), fill="white")
    bubble(im, "it's safe, jump", (60, 40, 850, 200), [(520, 190), (640, 190), (520, 280)], 80)
    return im


LIGHT = ("#5af0e0", "#b48aff", "#ff9a5a", "#ffc24a", "#7ac0ff", "#ff7ab8", "#ffb03a", "#a08aff", "#ff7ad0", "#7aff9a", "#ffe46a")


def grid():
    im = plain("#101014")
    tones = ("#0b6f78", "#3b1a6e", "#8c1a06", "#a34a00", "#0d3f8c", "#5a0f3c", "#7a2a00", "#2c1680", "#7a0f52", "#0f5a2e", "#8a6a00", "#101014")
    order = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 7)
    for i, k in enumerate(order):
        x, y = (i % 4) * 480, (i // 4) * 360
        hidden = i == 11
        t = glow(LIGHT[i] if not hidden else "#ffd21a", tones[i] if not hidden else "#ff7a00", (0.5, 0.45), 0.55, (468, 348))
        pic = layer(f"grid_{k}", (520, 390)).crop((26, 21, 494, 369))
        t.alpha_composite(silhouette(pic, "#000000") if hidden else rim(pic, 8, WHITE))
        im.paste(t, (x + 6, y + 6))
    words(im, "???", (1680, 900), 200, WHITE)
    return im


def fog():
    im = fade(("#6f8796", "#a9bcc4", "#d3dde0"))
    g = layer("fog_giant")
    g = g.filter(ImageFilter.GaussianBlur(3))
    body = silhouette(g, "#3f5563")
    im.alpha_composite(body)
    mist = fade(("#8fa4b0", "#a9bcc4", "#e4ebec"))
    mist.putalpha(Image.fromarray(np.tile(np.linspace(20, 235, H)[:, None], (1, W)).astype("uint8")))
    im.alpha_composite(mist)
    for x in FOG_EYES:
        blot(im, x, (52, 40), "#ff2a00", 255, 26)
        blot(im, x, (17, 12), "#fff2b0", 255, 3)
    im.alpha_composite(tint(layer("fog_hero"), "#0c1216", "#5b6a72"))
    vignette(im, "#1c2930", 200)
    return im


FOG_EYES = ((918, 268), (1002, 268))


def reveal():
    im = layer("reveal")
    vignette(im, "#05030f", 190)
    words(im, "BOSS", (520, 120), 165, WHITE)
    words(im, "???", (980, 120), 190, RAINBOW)
    arrow(im, (850, 215), (1010, 420), WHITE, 58, 0.25, edge=INK)
    return im


def climb():
    im = fade(("#ff7a1a", "#ffc24a", "#fff0b0"))
    rays(im, (960, 130), "#ffffff", 90, 16)
    im.alpha_composite(layer("climb"))
    blot(im, (960, 120), (420, 150), "#fff2a0", 90, 90)
    return im


def face():
    im = plain("#2b2e38")
    im.alpha_composite(glow("#4a4e5e", "#1c1e26", (0.55, 0.45), 0.7))
    im.alpha_composite(layer("face"))
    return im


def hide():
    im = plain("#1f8fff")
    sky(im, 9)
    im.alpha_composite(layer("hide"))
    for x, y, k in HIDE_ASK:
        for dx, dy, s, t in ((0, 0, 1, 0), (-0.62, 0.3, 0.6, 18), (0.62, 0.3, 0.6, -18)):
            words(im, "?", (x + dx * k, y + dy * k), int(k * s), RED, edge=WHITE, tilt=t)
    return im


HIDE_ASK = ((1010, 330, 120), (1310, 235, 170), (1640, 270, 130))


def ring():
    im = glow("#ff9a1a", "#0a0610", (0.5, 0.48), 0.42)
    rays(im, (960, 520), "#ffcf4a", 46, 20)
    im.alpha_composite(layer("ring"))
    vignette(im, "#05030a", 300)
    return im


ALL = (leap, thousand, face, growth, grabbed, levels, cards, reveal, safe, mouth, heap, shadows, biggun, eyes, rescue, dummies, planet, grid, fog, climb, hide, ring)
if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for i, make in enumerate(ALL, 1):
        if not ONLY or make.__name__ in ONLY:
            make().convert("RGB").save(OUT / f"{i:02d}_{make.__name__}.png")
