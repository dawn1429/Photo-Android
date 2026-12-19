"""Fetch the Lorem Picsum catalog and small preview crops for editorial curation."""
import json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, ".work")
PREV = os.path.join(WORK, "preview")
os.makedirs(PREV, exist_ok=True)
CATALOG = os.path.join(WORK, "picsum-catalog.json")

UA = {"User-Agent": "Mozilla/5.0 (GuanPian prototype curation)"}


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


if not os.path.exists(CATALOG):
    all_items = []
    page = 1
    while True:
        try:
            data = json.loads(get(f"https://picsum.photos/v2/list?page={page}&limit=100"))
        except Exception as e:  # noqa
            print("list stop at page", page, e)
            break
        if not data:
            break
        all_items.extend(data)
        print("page", page, "got", len(data), "total", len(all_items), flush=True)
        page += 1
    json.dump(all_items, open(CATALOG, "w", encoding="utf-8"), ensure_ascii=False)
else:
    all_items = json.load(open(CATALOG, encoding="utf-8"))

print("catalog", len(all_items))


def fetch_one(it):
    out = os.path.join(PREV, f"{int(it['id']):04d}.jpg")
    if os.path.exists(out) and os.path.getsize(out) > 800:
        return True
    try:
        raw = get(f"https://picsum.photos/id/{it['id']}/240/180", 25)
        open(out, "wb").write(raw)
        return True
    except Exception as e:  # noqa
        print("fail", it["id"], e)
        return False


if "--preview" in sys.argv:
    with ThreadPoolExecutor(max_workers=16) as ex:
        results = list(ex.map(fetch_one, all_items))
    print("previews ok", sum(results), "of", len(results))
