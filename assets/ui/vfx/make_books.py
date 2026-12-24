"""Puts the frames of assets/blender/fxbooks.py together: fx_<name>.png, 1024 px, 4 x 4 frames, plus out/fxbooks_sheet.png to look at.
The colour of clear pixels is taken from their neighbours, so no dark fringe appears around the shapes. Needs numpy and Pillow."""
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).parent
OUT = HERE.parent.parent / "blender" / "out"
NAMES = ["goosplat", "boom", "puff", "arc", "frost", "fire", "impact", "swirl"]
TINTS = [(90, 224, 74), (255, 138, 42), (232, 216, 188), (255, 226, 74), (143, 227, 255), (255, 110, 40), (255, 255, 255), (190, 124, 255)]
sheet = Image.new("RGB", (4 * 520, 2 * 520), (44, 42, 70))
for n, name in enumerate(NAMES):
    if not (OUT / "fxbooks" / f"{name}_15.png").exists():
        continue
    book = np.zeros((1024, 1024, 4), np.float32)
    for f in range(16):
        a = np.asarray(Image.open(OUT / "fxbooks" / f"{name}_{f:02d}.png").convert("RGBA"), np.float32)
        a = a.copy()
        a[:4], a[-4:], a[:, :4], a[:, -4:] = 0, 0, 0, 0
        r, c = divmod(f, 4)
        book[r * 256 : r * 256 + 256, c * 256 : c * 256 + 256] = a
    solid = book[..., 3] > 100
    rgb = book[..., :3].copy()
    rgb[~solid] = 0
    known = solid.copy()
    for _ in range(12):  # the edge colour spreads outwards
        total, count = np.zeros_like(rgb), np.zeros(known.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            k = np.roll(known, (dy, dx), (0, 1))
            total += np.roll(rgb, (dy, dx), (0, 1)) * k[..., None]
            count += k
        new = ~known & (count > 0)
        rgb[new] = total[new] / count[new][:, None]
        known |= new
    rgb[~known] = 255
    book[..., :3] = rgb
    img = Image.fromarray(book.round().astype(np.uint8), "RGBA")
    img.save(HERE / f"fx_{name}.png", optimize=True)
    tinted = book.copy()
    tinted[..., :3] *= np.array(TINTS[n]) / 255
    small = Image.fromarray(tinted.astype(np.uint8), "RGBA").resize((512, 512), Image.LANCZOS)
    sheet.paste(small, (n % 4 * 520 + 4, n // 4 * 520 + 4), small)
    print(name, (HERE / f"fx_{name}.png").stat().st_size // 1024, "kB")
sheet.save(OUT / "fxbooks_sheet.png")
