# -*- coding: utf-8 -*-
"""Photo 安卓壳性能基线探针：在 native-android + 4x CPU 降速下观察高频操作是否整页重建。
输出：点选/抽屉操作的 JS 耗时、网格节点删除数、节点是否保留、导入大图耗时与持久化形态。
"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9372
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
PROFILE = ROOT / "perf-profile-probe"
if PROFILE.exists(): shutil.rmtree(PROFILE, ignore_errors=True)
PROFILE.mkdir(parents=True, exist_ok=True)

class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=90, suppress_origin=True); self.i = 0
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
        if "exceptionDetails" in res: raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1400])
        return res.get("result", {}).get("value")
    def wait(self, expr, timeout=25, label=None):
        end = time.time() + timeout; last = None
        while time.time() < end:
            try:
                last = self.js(expr)
                if last: return last
            except Exception as exc: last = str(exc)
            time.sleep(.1)
        raise RuntimeError(f"wait timeout [{label or expr}] last={last!r}")

proc = subprocess.Popen([str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
    "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync",
    f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", f"--user-data-dir={PROFILE}",
    "--window-size=390,844", "--force-device-scale-factor=2", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
cdp = None
try:
    page = None
    for _ in range(130):
        try:
            data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1)); page = next((x for x in data if x.get("type") == "page"), None)
            if page: break
        except Exception: time.sleep(.2)
    if not page: raise RuntimeError("Chrome DevTools did not start")
    cdp = CDP(page["webSocketDebuggerUrl"]); cdp.send("Page.enable"); cdp.send("Runtime.enable"); cdp.send("Performance.enable")
    cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844})
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    stub = """window.__incomingPending=[];window.__ackIds=[];Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{
      getServerInfo:function(){return JSON.stringify({apiBase:'http://127.0.0.1:8765',defaultBase:'http://127.0.0.1:8765',version:window.__probeVersion||''});},
      openServerSettings:function(){},getIncomingImages:function(){return JSON.stringify(window.__incomingPending);},
      ackIncomingImage:function(id){window.__ackIds.push(id);window.__incomingPending=window.__incomingPending.filter(function(x){return x.id!==id;});}
    }});"""
    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": stub})
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length>=9 && [...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 30, "library")
    print("version", cdp.js("XY.APP_VERSION"))
    cdp.js("""(()=>{window.__m={rm:0,add:0};new MutationObserver(ms=>{for(const m of ms){for(const n of m.removedNodes){if(n.nodeType!==1)continue;window.__m.rm+=(n.matches('.tile')?1:n.querySelectorAll('.tile').length)+(n.matches('#libGrid')?9:0)}for(const n of m.addedNodes){if(n.nodeType!==1)continue;window.__m.add+=(n.matches('.tile')?1:n.querySelectorAll('.tile').length)}}}).observe(document.body,{childList:true,subtree:true});})()""")
    def reset(): cdp.js("window.__m.rm=0;window.__m.add=0;true")
    def metrics(): return cdp.js("({rm:window.__m.rm,add:window.__m.add})")

    # 进入多选（长按约 0.52s）
    reset()
    cdp.js("""(()=>{const e=document.querySelector('#libGrid .tile');e.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true,pointerId:9,pointerType:'touch',isPrimary:true,button:0,buttons:1,clientX:70,clientY:250}));})()""")
    cdp.wait("!!document.querySelector('.select-bar')", 3, "selection entered")
    cdp.js("document.getElementById('libGrid').dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,pointerId:9,pointerType:'touch',isPrimary:true,button:0,buttons:0,clientX:70,clientY:250}));true")
    time.sleep(.85)
    enter = metrics()
    cdp.js("window.__keepTile=document.querySelectorAll('#libGrid .tile')[1];true")
    reset()
    ms = cdp.js("(()=>{const t=performance.now();document.querySelectorAll('#libGrid .tile')[1].click();return performance.now()-t})()")
    time.sleep(.1)
    tog = metrics(); same_tile = cdp.js("window.__keepTile===document.querySelectorAll('#libGrid .tile')[1]")
    selected_text = cdp.js("document.querySelector('.select-count strong')?.innerText || ''")
    print(f"select-enter rebuild: tileRemoved={enter['rm']} tileAdded={enter['add']}")
    print(f"select-toggle: ms={ms:.2f} tileRemoved={tog['rm']} tileAdded={tog['add']} gridNodeKept={same_tile} state={selected_text}")
    cdp.js("document.querySelector('[data-action=selectCancel]').click();true"); time.sleep(.2)
    print("after cancel", cdp.js("({sel:!!document.querySelector('.select-bar'),grid:!!document.querySelector('#libGrid'),drawer:!!document.querySelector('#drawer')})"))

    # 呼出/关闭侧栏
    cdp.js("window.__keepGrid=document.querySelector('#libGrid');true"); reset()
    ms = cdp.js("""(()=>{const e=window.__keepGrid,t=performance.now();const mk=(t,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:7,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});e.dispatchEvent(mk('pointerdown',58,420,1));e.dispatchEvent(mk('pointermove',158,422,1));e.dispatchEvent(mk('pointermove',258,424,1));e.dispatchEvent(mk('pointerup',258,424,0));return performance.now()-t})()""")
    time.sleep(.12); op = metrics(); kept_open = cdp.js("window.__keepGrid===document.querySelector('#libGrid')")
    cdp.js("window.__t=performance.now();document.querySelector('.scrim[data-action=closeDrawer]').click();window.__ms=performance.now()-window.__t;true")
    time.sleep(.12); cl = metrics(); kept_close = cdp.js("window.__keepGrid===document.querySelector('#libGrid')"); close_ms = cdp.js("window.__ms")
    print(f"drawer-open: ms={ms:.2f} tileRemoved={op['rm']} gridNodeKept={kept_open}")
    print(f"drawer-close: ms={close_ms:.2f} tileRemoved={cl['rm']} gridNodeKept={kept_close}")

    # 导入一张 3000x2000 的 JPEG，测导入耗时、缩略图和持久化形态。
    cdp.js("""(()=>{const c=document.createElement('canvas');c.width=3000;c.height=2000;const x=c.getContext('2d');const g=x.createLinearGradient(0,0,3000,2000);g.addColorStop(0,'#19364f');g.addColorStop(.5,'#b97638');g.addColorStop(1,'#10222f');x.fillStyle=g;x.fillRect(0,0,3000,2000);for(let i=0;i<1600;i++){x.fillStyle='hsla('+((i*47)%360)+',60%,60%,.18)';x.beginPath();x.arc((i*173)%3000,(i*97)%2000,6+(i%37),0,6.3);x.fill()}window.__t0=performance.now();c.toBlob(b=>{const dt=new DataTransfer();dt.items.add(new File([b],'大图性能测试.jpg',{type:'image/jpeg'}));const inp=document.getElementById('fileInput');inp.files=dt.files;inp.dispatchEvent(new Event('change',{bubbles:true}));},'image/jpeg',.92)})()""")
    # fileInput change handler doesn't pass the event, fine.
    cdp.wait("document.querySelectorAll('#libGrid .tile').length>=10", 25, "large image imported")
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('已添加 1 张')", 8, "import toast")
    time.sleep(.25)
    info = cdp.js("""(()=>{const t=performance.now()-window.__t0;const tile=[...document.querySelectorAll('#libGrid .tile')].find(e=>e.getAttribute('aria-label').includes('大图性能测试'));const img=tile.querySelector('img');return {ms:Math.round(t),gridSrc:img.getAttribute('src').slice(0,30),gridLoaded:img.complete&&img.naturalWidth>0,gridNatural:[img.naturalWidth,img.naturalHeight],rows:null}})()""")
    rows = cdp.js("""new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const q=db.transaction('items','readonly').objectStore('items').getAll();q.onsuccess=()=>{db.close();res(q.result.map(x=>({title:x.title,imageType:typeof x.image,imageLen:x.image?String(x.image).length:0,hasImageBlob:x.imageBlob instanceof Blob,fullBlobBytes:x.imageBlob instanceof Blob?x.imageBlob.size:(x.image?String(x.image).length:0),hasThumb:x.thumbBlob instanceof Blob,thumbBytes:x.thumbBlob instanceof Blob?x.thumbBlob.size:0})))}}})""")
    big = next((r for r in rows if r["title"] == "大图性能测试"), {})
    info["rows"] = big
    print("large-import", json.dumps(info, ensure_ascii=False))
    pm = {m["name"]: m["value"] for m in cdp.send("Performance.getMetrics")["metrics"]}
    print("metrics", {k: round(pm.get(k, 0), 2) for k in ["JSHeapUsedSize", "Nodes", "LayoutCount", "RecalcStyleCount", "TaskDuration"]})
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE, ignore_errors=True)
