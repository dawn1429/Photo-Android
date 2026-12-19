"""Build labeled contact sheets from the preview crops for visual curation."""
import os, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, ".work")
PREV = os.path.join(WORK, "preview")
OUT = os.path.join(WORK, "sheets")
os.makedirs(OUT, exist_ok=True)

cols, rows = 8, 6
cw, ch = 190, 156
IDs = sorted(int(f[:-4]) for f in os.listdir(PREV) if f.endswith(".jpg"))
only = sys.argv[1] if len(sys.argv) > 1 else None
if only == "landscape":
    # ids from catalog that are landscape
    import json
    cat = json.load(open(os.path.join(WORK, "picsum-catalog.json"), encoding="utf-8"))
    land = {int(x["id"]) for x in cat if int(x["width"]) > int(x["height"])}
    IDs = [i for i in IDs if i in land]

try:
    font = ImageFont.truetype("arialbd.ttf", 18)
except Exception:
    font = ImageFont.load_default()

per = cols * rows
for s in range((len(IDs) + per - 1) // per):
    sheet = Image.new("RGB", (cols * cw, rows * ch), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for k, i in enumerate(IDs[s * per:(s + 1) * per]):
        x = (k % cols) * cw
        y = (k // cols) * ch
        try:
            im = Image.open(os.path.join(PREV, f"{i:04d}.jpg")).convert("RGB")
            im.thumbnail((cw - 8, ch - 30))
            sheet.paste(im, (x + (cw - im.width) // 2, y + 4))
        except Exception as e:  # noqa
            print("bad", i, e)
        d.text((x + 6, y + ch - 26), f"#{i}", fill=(255, 220, 80), font=font)
    name = os.path.join(OUT, f"sheet-{s+1:02d}.jpg")
    sheet.save(name, quality=82)
    print("wrote", name, "ids", IDs[s * per], "-", IDs[min((s + 1) * per - 1, len(IDs) - 1)])
print("total ids", len(IDs), "sheets", (len(IDs) + per - 1) // per)
