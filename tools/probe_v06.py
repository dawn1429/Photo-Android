# -*- coding: utf-8 -*-
"""显影 v0.6 联网能力探针：逐源检查检索结果与图片代理是否真实可用。仅诊断，不写入用户片库。"""
from __future__ import annotations
import concurrent.futures as cf
import json
import sys
import time
import urllib.parse
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765").rstrip("/")
QUERY = sys.argv[2] if len(sys.argv) > 2 else "日系 雨夜"
SOURCES = ["unsplash", "openverse", "wikimedia", "flickr", "pexels", "pixabay", "instagram", "x", "behance", "500px", "photohito", "ganref"]


def probe(source: str) -> dict:
    started = time.time()
    url = BASE + "/api/search?" + urllib.parse.urlencode({"source": source, "q": QUERY, "page": 1})
    try:
        with urllib.request.urlopen(url, timeout=32) as r:
            data = json.load(r)
        items = data.get("items") or []
        image_ok, image_status = False, 0
        if items:
            image = items[0]["image"]
            try:
                with urllib.request.urlopen(BASE + image, timeout=20) as r:
                    head = r.read(64)
                    image_status = r.status
                    image_ok = image_status == 200 and (r.headers.get("Content-Type", "").startswith("image/")) and len(head) > 10
            except Exception as e:  # noqa: BLE001
                image_status = type(e).__name__
        return {"source": source, "ok": bool(data.get("ok")), "count": len(items), "via": data.get("via", "-"), "image_ok": image_ok, "image_status": image_status,
                "first": (items[0].get("title", "")[:20] + " / " + items[0].get("originHost", "")) if items else data.get("error", "-"), "ms": int((time.time() - started) * 1000)}
    except Exception as e:  # noqa: BLE001
        return {"source": source, "ok": False, "count": 0, "via": "-", "image_ok": False, "image_status": "-", "first": type(e).__name__ + ": " + str(e)[:100], "ms": int((time.time() - started) * 1000)}


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        rows = list(pool.map(probe, SOURCES))
    for r in rows:
        print(f"{r['source']:<11} ok={str(r['ok']):<5} {r['via']:<7} n={r['count']:<2} img={str(r['image_ok']):<5} {r['ms']:>5}ms  {r['first']}")
    print("SUMMARY", sum(1 for r in rows if r["ok"]), "search OK /", sum(1 for r in rows if r["image_ok"]), "image OK of", len(rows))
