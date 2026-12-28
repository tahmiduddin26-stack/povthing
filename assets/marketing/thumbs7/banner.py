# 16:9 crop, a slanted banner and big text over a Studio capture.  banner.py capture.jpg out.png crop_top "TEXT" boss|horde
import sys
from PIL import Image, ImageDraw, ImageFont, ImageChops
src, out, top, text, kind = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]
im = Image.open(src).convert("RGB")
h = round(im.width * 9 / 16)
im = im.crop((0, top, im.width, top + h)).resize((1920, 1080), Image.LANCZOS)
if kind == "boss":  # hot sky
    sky = Image.new("RGB", im.size, (210, 40, 20))
    mask = Image.new("L", (1, 1080))
    for y in range(1080):
        mask.putpixel((0, y), max(0, int(205 * (1 - y / 420))))
    im = Image.composite(ImageChops.screen(im, sky), im, mask.resize(im.size))
colour, dark = ((225, 45, 25), (120, 12, 10)) if kind == "boss" else ((255, 160, 20), (190, 90, 0))
d = ImageDraw.Draw(im)
d.polygon([(0, 915), (1920, 835), (1920, 1080), (0, 1080)], fill=dark)
d.polygon([(0, 935), (1920, 855), (1920, 1080), (0, 1080)], fill=colour)
d.line([(0, 915), (1920, 835)], fill=(20, 10, 10), width=9)
font = ImageFont.truetype("C:/Windows/Fonts/impact.ttf", 160)
box = font.getbbox(text, stroke_width=12)
w, th = box[2] - box[0] + 80, box[3] - box[1] + 40
layer = Image.new("RGBA", (w, th), (0, 0, 0, 0))
ld = ImageDraw.Draw(layer)
ld.text((40 - box[0] + 7, 20 - box[1] + 9), text, font=font, fill=(25, 8, 8, 255), stroke_width=12, stroke_fill=(25, 8, 8, 255))
ld.text((40 - box[0], 20 - box[1]), text, font=font, fill="white", stroke_width=10, stroke_fill=(25, 8, 8, 255))
layer = layer.transform((w + 50, th), Image.AFFINE, (1, 0.18, -0.18 * th, 0, 1, 0), Image.BICUBIC)  # lean
layer = layer.rotate(2.4, Image.BICUBIC, expand=True)
im.paste(layer, ((1920 - layer.width) // 2, 965 - layer.height // 2), layer)
im.save(out)
