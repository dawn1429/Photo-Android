# -*- coding: utf-8 -*-
"""Photo v0.10.7 RAW 支持验收（桌面 Chrome 手机视口）：
1) 真机 vivo 原片 IMG_20260222_172914.dng（24MB、无内嵌JPEG、未压缩 Bayer）→ 内置显影为 2040×1528 预览；
2) 通用 RAW（CR2/CR3/NEF/ARW/ORF/RAF/RW2 共用）→ 从文件提取相机内嵌 JPEG 预览 → 缩略图/抽片显示；
3) 异步占位、落库 Blob、原 DNG 原样保留。
"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9374
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "raw-v0107"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / "e2e-profile-raw-v0107"
if PROFILE.exists(): shutil.rmtree(PROFILE, ignore_errors=True)
PROFILE.mkdir(parents=True, exist_ok=True)

class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=120, suppress_origin=True); self.i = 0
    def send(self, method, params=None):
        self.i += 1; mid = self.i
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg: raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
    def js(self, expression):
        res = self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in res: raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1800])
        return res.get("result", {}).get("value")
    def wait(self, expr, timeout=40, label=None):
        end = time.time() + timeout; last = None
        while time.time() < end:
            try:
                last = self.js(expr)
                if last: return last
            except Exception as exc: last = str(exc)
            time.sleep(.1)
        raise RuntimeError(f"wait timeout [{label or expr}] last={last!r}")
    def shot(self, name, settle=.25):
        time.sleep(settle)
        data = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})["data"]
        (SHOTS / name).write_bytes(base64.b64decode(data))

ROW_META = """new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const q=db.transaction('items','readonly').objectStore('items').getAll();q.onsuccess=()=>{db.close();res(q.result.map(x=>({id:x.id,title:x.title,filename:x.filename,provider:x.provider,mediaError:x.mediaError||'',blobType:x.imageBlob?.type||'',blobName:x.imageBlob?.name||'',imageBytes:x.imageBlob instanceof Blob?x.imageBlob.size:0,hasThumb:x.thumbBlob instanceof Blob,thumbBytes:x.thumbBlob instanceof Blob?x.thumbBlob.size:0,hasDisplay:x.displayBlob instanceof Blob,displayBytes:x.displayBlob instanceof Blob?x.displayBlob.size:0})))}}})"""

proc = subprocess.Popen([str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
    "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync",
    f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", f"--user-data-dir={PROFILE}",
    "--window-size=390,844", "--force-device-scale-factor=2", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
cdp = None
try:
    page = None
    for _ in range(160):
        try:
            data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1)); page = next((x for x in data if x.get("type") == "page"), None)
            if page: break
        except Exception: time.sleep(.2)
    if not page: raise RuntimeError("Chrome did not start")
    cdp = CDP(page["webSocketDebuggerUrl"]); cdp.send("Page.enable"); cdp.send("Runtime.enable")
    cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844})
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && !document.querySelector('#libGrid .tile.pending')", 30, "seed library")
    assert cdp.js("XY.APP_VERSION") == "0.20.0", cdp.js("XY.APP_VERSION")
    fmts = cdp.js("XY.Media.FORMATS.map(f=>[f.id,!!f.raw,f.exts.join('/')])")
    raw_ids = [f[0] for f in fmts if f[1]]
    assert raw_ids == ["dng", "cr2", "cr3", "nef", "arw", "orf", "raf", "rw2"], raw_ids
    assert cdp.js("XY.Media.formatOf({name:'x.dng',type:''}).id") == 'dng'
    assert cdp.js("XY.Media.formatOf({name:'x.CR3',type:'image/x-canon-cr3'}).raw") is True
    print("✓ 格式登记：JPG/PNG/WebP/GIF/BMP + RAW（DNG/CR2/CR3/NEF/ARW/ORF/RAF/RW2）", flush=True)

    # 1) 真实 vivo DNG：无内嵌 JPEG，走轻量 Bayer 显影。
    cdp.js("""(async()=>{const r=await fetch('tests/fixtures/dng/vivo_IMG_20260222_172914.dng');const b=await r.blob();window.__dngFile=new File([b],'vivo真机样张.dng',{type:'image/x-adobe-dng'});return b.size})()""")
    assert cdp.js("window.__dngFile.size") == 25191896
    cdp.js("""(()=>{const dt=new DataTransfer();dt.items.add(window.__dngFile);const inp=document.getElementById('fileInput');inp.files=dt.files;window.__dngT0=performance.now();inp.dispatchEvent(new Event('change',{bubbles:true}));return true})()""")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===10 && !!document.querySelector('#libGrid .tile.pending')", 4, "DNG placeholder immediate")
    cdp.wait("(()=>{const e=[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='vivo真机样张');if(!e||e.classList.contains('pending'))return false;const i=e.querySelector('img');return i&&i.complete&&i.naturalWidth===512})()", 90, "vivo DNG rendered thumbnail 512")
    t_thumb = cdp.js("Math.round(performance.now()-window.__dngT0)")
    grid_dims = cdp.js("(()=>{const e=[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='vivo真机样张');const i=e.querySelector('img');return {w:i.naturalWidth,h:i.naturalHeight,src:i.src.slice(0,5)}})()")
    assert grid_dims["w"] == 512 and 382 <= grid_dims["h"] <= 384 and grid_dims["src"] == "blob:", grid_dims
    rows = None
    for _ in range(160):
        rows = cdp.js(ROW_META); dng = next((r for r in rows if r["title"] == "vivo真机样张"), None)
        if dng and dng["hasDisplay"]: break
        time.sleep(.15)
    assert dng and dng["imageBytes"] == 25191896 and dng["hasThumb"] and dng["hasDisplay"] and dng["mediaError"] == "", dng
    print(f"✓ 真实 vivo DNG：立即占位；{t_thumb} ms 生成 512×{grid_dims['h']} 轻量缩略图（v0.20 省内存）；原 DNG {dng['imageBytes']}B 原样保留，缩略图 {dng['thumbBytes']}B、显示图 {dng['displayBytes']}B", flush=True)
    cdp.js("[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='vivo真机样张').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && !document.getElementById('viewerPhoto').hidden && viewerPhoto.complete && viewerPhoto.naturalWidth===2040 && viewerPhoto.naturalHeight===1528", 15, "vivo DNG display in viewer")
    assert cdp.js("document.querySelector('.viewer-count').innerText") == "010 / 010"
    cdp.shot("v0107-01-vivo-dng-viewer.png", .25)
    print("✓ vivo DNG 抽片：内置 Bayer 显影预览 2040×1528 正常显示（不再是破图/不支持）", flush=True)
    cdp.js("window.XianyingBack();true"); cdp.wait("!!document.querySelector('#libraryView')", 5, "back to library after DNG")

    # 2) 通用 RAW（CR2/CR3/NEF/ARW/ORF/RAF/RW2）：从容器提取内嵌 JPEG 预览。
    cdp.js("""(async()=>{const jpg=new Uint8Array(await (await fetch('tests/fixtures/formats/sample.jpg')).arrayBuffer());const dummy=new Uint8Array(96);dummy.set([0x49,0x49,0x2a,0x00,0x08,0,0,0]);const raw=new Uint8Array(dummy.length+jpg.length+32);raw.set(dummy,0);raw.set(jpg,dummy.length);window.__cr2File=new File([raw],'通用相机预览.CR2',{type:'image/x-canon-cr2'});return raw.length})()""")
    cdp.js("""(()=>{const dt=new DataTransfer();dt.items.add(window.__cr2File);const inp=document.getElementById('fileInput');inp.files=dt.files;inp.dispatchEvent(new Event('change',{bubbles:true}));return true})()""")
    cdp.wait("(()=>{const e=[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='通用相机预览');if(!e||e.classList.contains('pending'))return false;const i=e.querySelector('img');return i&&i.complete&&i.naturalWidth===512})()", 25, "CR2 embedded JPEG thumbnail 512")
    cr2_grid = cdp.js("(()=>{const e=[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='通用相机预览');const i=e.querySelector('img');return {w:i.naturalWidth,h:i.naturalHeight}})()")
    assert cr2_grid["w"] == 512 and 340 <= cr2_grid["h"] <= 342, cr2_grid
    rows = None
    for _ in range(80):
        rows = cdp.js(ROW_META); cr2 = next((r for r in rows if r["title"] == "通用相机预览"), None)
        if cr2 and cr2["hasDisplay"]: break
        time.sleep(.12)
    assert cr2 and cr2["hasThumb"] and cr2["hasDisplay"] and cr2["mediaError"] == "", cr2
    cdp.js("[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='通用相机预览').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && !document.getElementById('viewerPhoto').hidden && viewerPhoto.complete && viewerPhoto.naturalWidth===1200 && Math.abs(viewerPhoto.naturalHeight-800)<=1", 12, "CR2 preview in viewer")
    cdp.shot("v0107-02-raw-embedded-preview.png", .2)
    print(f"✓ 通用 RAW 内嵌 JPEG：CR2 容器提取 1200×800 相机预览 → 片单轻量缩略图 512×{cr2_grid['h']}、抽片 1200×800 正常显示（CR3/NEF/ARW/ORF/RAF/RW2 共用此路径）", flush=True)
    print("PASS 4 checks · Photo v0.20.0 RAW 支持", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE, ignore_errors=True)
