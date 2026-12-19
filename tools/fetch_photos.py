"""Download curated Lorem Picsum photos (proportional crop-free sizes) and build local thumbnails."""
import os, sys, json, time, io, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from curated import CURATED

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, ".work")
OUT = os.path.join(ROOT, "assets", "photos")
os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (GuanPian prototype image fetch)"}

cat = {int(x["id"]): x for x in json.load(open(os.path.join(WORK, "picsum-catalog.json"), encoding="utf-8"))}

LONG_L = 1280
LONG_S = 480


def dims(w, h, long_edge):
    if w >= h:
        return long_edge, max(1, round(long_edge * h / w))
    return max(1, round(long_edge * w / h)), long_edge


def fetch(i):
    meta = cat[i]
    ow, oh = int(meta["width"]), int(meta["height"])
    large = os.path.join(OUT, f"p{i}-l.jpg")
    small = os.path.join(OUT, f"p{i}-s.jpg")
    tw, th = dims(ow, oh, LONG_L)
    if not os.path.exists(large) or os.path.getsize(large) < 5000:
        url = f"https://picsum.photos/id/{i}/{tw}/{th}"
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers=UA)
                with urllib.request.urlopen(req, timeout=40) as r:
                    data = r.read()
                im = Image.open(io.BytesIO(data)).convert("RGB")
                im.save(large, "JPEG", quality=84, optimize=True, progressive=True)
                break
            except Exception as e:  # noqa
                print(f"retry {i} #{attempt + 1}: {e}", flush=True)
                time.sleep(1.5)
    if os.path.exists(large) and (not os.path.exists(small) or os.path.getsize(small) < 1000):
        im = Image.open(large).convert("RGB")
        sw, sh = dims(im.width, im.height, LONG_S)
        im.resize((sw, sh), Image.LANCZOS).save(small, "JPEG", quality=78, optimize=True, progressive=True)
    ok = os.path.exists(large) and os.path.exists(small)
    return i, ok, (os.path.getsize(large) if ok else 0), (os.path.getsize(small) if ok else 0)


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=10) as ex:
        res = list(ex.map(fetch, CURATED))
    bad = [r for r in res if not r[1]]
    total = sum(r[2] + r[3] for r in res)
    print(f"done {len(res) - len(bad)}/{len(res)} total {total / 1e6:.1f} MB bad={bad}")
