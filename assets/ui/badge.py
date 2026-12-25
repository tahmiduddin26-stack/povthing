"""Puts rendered models on the round, coloured plate of a Roblox badge, 512 px. py -3 badge.py <png> <hex colour> [text]..."""
import math, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
S = 1024
p, col = sys.argv[1:3]
text = sys.argv[3] if len(sys.argv) > 3 else ""
c = tuple(int(col[i:i + 2], 16) for i in (0, 2, 4))
mix = lambda a, b, t: tuple(round(x + (y - x) * t) for x, y in zip(a, b))
INK = (12, 14, 34)
im = Image.new("RGBA", (S, S), INK + (255,))
d = ImageDraw.Draw(im)
box = lambda r: (S / 2 - r, S / 2 - r, S / 2 + r, S / 2 + r)
d.ellipse(box(506), fill=INK)
d.ellipse(box(486), fill=(255, 255, 255))
d.ellipse(box(452), fill=INK)
d.ellipse(box(436), fill=c)
rays = Image.new("RGBA", (S, S))
r = ImageDraw.Draw(rays)
for i in range(12):
    r.pieslice(box(436), i * 30, i * 30 + 15, fill=mix(c, (255, 255, 255), 0.35) + (255,))
im.alpha_composite(rays)
m = Image.open(p).convert("RGBA")
m = m.crop(m.getchannel("A").getbbox())
most = 660 if text else 720
k = most / max(m.size)
m = m.resize((int(m.width * k), int(m.height * k)), Image.LANCZOS)
layer = Image.new("RGBA", (S, S))
layer.paste(m, ((S - m.width) // 2, (S - m.height) // 2 - (60 if text else 0)))
edge = layer.getchannel("A").filter(ImageFilter.MaxFilter(23)).filter(ImageFilter.GaussianBlur(2))
dark = Image.new("RGBA", (S, S), INK + (0,))
dark.putalpha(edge)
im.alpha_composite(dark)
im.alpha_composite(layer)
if text:
    f = ImageFont.truetype("C:/Windows/Fonts/ariblk.ttf", 150)
    d.text((S / 2, 800), text, font=f, fill=(255, 210, 63), stroke_width=22, stroke_fill=INK, anchor="mm")
im.convert("RGB").resize((512, 512), Image.LANCZOS).save(p)
