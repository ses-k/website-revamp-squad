"""Labelled contact sheet of a folder's images. Usage: python -I tools/contact_sheet.py DIR OUT.jpg [min_side]"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
src, out, m = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 150
ims = []
for f in sorted(src.rglob("*")):
    if f.is_file():
        try: im = Image.open(f); im.load()
        except Exception: continue
        if min(im.size) >= m: ims.append((f.stem[-14:] + f" {im.width}x{im.height}", ImageOps.contain(im.convert("RGB"), (250, 230))))
cols = 6; sheet = Image.new("RGB", (cols * 260, max(1, -(-len(ims) // cols)) * 260), "white"); d = ImageDraw.Draw(sheet)
for i, (n, im) in enumerate(ims):
    x, y = i % cols * 260 + 5, i // cols * 260 + 5; sheet.paste(im, (x, y)); d.text((x, y + 234), n, fill="black")
sheet.save(out, quality=85); print(len(ims), "images ->", out)
