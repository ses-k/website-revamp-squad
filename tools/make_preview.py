"""Preview PDF for the owner. Usage: python -I tools/make_preview.py OUT.pdf "Label=image.png" ...
Tall images are split into several pages."""
import sys
from PIL import Image, ImageDraw, ImageFont
W, H, M = 1600, 1131, 60; pages = []
try: font = ImageFont.truetype("segoeui.ttf", 30)
except OSError: font = ImageFont.load_default(30)
for arg in sys.argv[2:]:
    label, path = arg.split("=", 1); im = Image.open(path).convert("RGB"); room = H - 2 * M - 50
    if im.width < 600:  # phone: consecutive slices side by side
        h = im.width * 2; tiles = [im.crop((0, y, im.width, min(y + h, im.height))) for y in range(0, im.height - h // 3, h)][:3]
        sheet = Image.new("RGB", (len(tiles) * (im.width + 50) - 50, h), "white"); [sheet.paste(t, (i * (im.width + 50), 0)) for i, t in enumerate(tiles)]; parts = [sheet]
    else:
        im = im.resize((W - 2 * M, round(im.height * (W - 2 * M) / im.width)), Image.LANCZOS); parts = [im.crop((0, y, im.width, min(y + room, im.height))) for y in range(0, im.height, room)]
    for i, p in enumerate(parts):
        p.thumbnail((W - 2 * M, room), Image.LANCZOS); pg = Image.new("RGB", (W, H), "white")
        ImageDraw.Draw(pg).text((M, 36), label + (f" ({i+1}/{len(parts)})" if len(parts) > 1 else ""), fill="#231417", font=font); pg.paste(p, ((W - p.width) // 2, M + 50)); pages.append(pg)
pages[0].save(sys.argv[1], save_all=True, append_images=pages[1:], quality=85, resolution=140); print(len(pages), "pages")
