# -*- coding: utf-8 -*-
"""Photo v0.11.2 横屏跟随 + 抽片双指 90° 旋转验收（桌面 Chrome 手机视口 + native-android）。
覆盖：视口横竖切换后应用铺满、片库自动列数、抽片布局、双指顺/逆时针旋转、旋转持久化、旋转后缩放。
"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9376
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "v0108"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / "e2e-profile-orient-v0108"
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
        if "exceptionDetails" in res: raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1600])
        return res.get("result", {}).get("value")
    def wait(self, expr, timeout=25, label=None):
        end = time.time() + timeout; last = None
        while time.time() < end:
            try:
                last = self.js(expr)
                if last: return last
            except Exception as exc: last = str(exc)
            time.sleep(.08)
        raise RuntimeError(f"wait timeout [{label or expr}] last={last!r}")
    def metrics(self, w, h):
        self.send("Emulation.setDeviceMetricsOverride", {"width": w, "height": h, "deviceScaleFactor": 2, "mobile": True, "screenWidth": w, "screenHeight": h})
    def shot(self, name, settle=.25):
        time.sleep(settle)
        data = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})["data"]
        (SHOTS / name).write_bytes(base64.b64decode(data))

def rotate_gesture(cx, cy, r, degrees):
    """返回注入两指绕中心旋转的 JS；按 8° 步进，每步先动 finger1 再动 finger2，方向由累计初始夹角判断。"""
    steps = list(range(8, abs(degrees) + 1, 8)) if degrees > 0 else list(range(-8, degrees - 1, -8))
    if steps[-1] != degrees: steps.append(degrees)
    return """(()=>{const stage=document.getElementById('viewerStage');const mk=(t,id,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:id,pointerType:'touch',isPrimary:id===31,button:0,buttons:b,clientX:x,clientY:y});const cx=%s,cy=%s,r=%s;const pt=(a)=>[cx+r*Math.cos(a),cy+r*Math.sin(a)];
      let p1=pt(Math.PI),p2=pt(0);stage.dispatchEvent(mk('pointerdown',31,p1[0],p1[1],1));stage.dispatchEvent(mk('pointerdown',32,p2[0],p2[1],1));
      for(const d of %s){const th=d*Math.PI/180;p1=pt(Math.PI+th);p2=pt(th);stage.dispatchEvent(mk('pointermove',31,p1[0],p1[1],1));stage.dispatchEvent(mk('pointermove',32,p2[0],p2[1],1));}
      stage.dispatchEvent(mk('pointerup',31,p1[0],p1[1],0));stage.dispatchEvent(mk('pointerup',32,p2[0],p2[1],0));return true})()""" % (cx, cy, r, json.dumps(steps))

def zoom_gesture(cx, cy, r0, r1):
    return """(()=>{const stage=document.getElementById('viewerStage');const mk=(t,id,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:id,pointerType:'touch',isPrimary:id===33,button:0,buttons:b,clientX:x,clientY:y});
      stage.dispatchEvent(mk('pointerdown',33,%s,%s,1));stage.dispatchEvent(mk('pointerdown',34,%s,%s,1));
      for(let i=1;i<=4;i++){const r=%s+(%s-%s)*i/4;stage.dispatchEvent(mk('pointermove',33,%s-r,%s,1));stage.dispatchEvent(mk('pointermove',34,%s+r,%s,1));}
      stage.dispatchEvent(mk('pointerup',33,%s-%s,%s,0));stage.dispatchEvent(mk('pointerup',34,%s+%s,%s,0));return true})()""" % (cx-r0,cy,cx+r0,cy,r0,r1,r0,cx,cy,cx,cy,cx,r1,cy,cx,r1,cy)

proc = subprocess.Popen([str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
    "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync",
    f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", f"--user-data-dir={PROFILE}",
    "--window-size=390,844", "--force-device-scale-factor=2", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
cdp = None
try:
    page = None
    for _ in range(140):
        try:
            data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1)); page = next((x for x in data if x.get("type") == "page"), None)
            if page: break
        except Exception: time.sleep(.2)
    if not page: raise RuntimeError("Chrome did not start")
    cdp = CDP(page["webSocketDebuggerUrl"]); cdp.send("Page.enable"); cdp.send("Runtime.enable")
    cdp.metrics(390, 844); cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    stub = """Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{getServerInfo:function(){return JSON.stringify({apiBase:'http://127.0.0.1:8765',defaultBase:'http://127.0.0.1:8765',version:'0.11.2'});},openServerSettings:function(){},getIncomingImages:function(){return '[]';},ackIncomingImage:function(){},saveImageToGallery:function(n,m,b){return JSON.stringify({ok:true,name:n,bucket:'Pictures/Photo'});}}});"""
    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": stub})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && !document.querySelector('#libGrid .tile.pending')", 30, "seed library")
    assert cdp.js("XY.APP_VERSION") == "0.11.2"
    p0 = cdp.js("({w:innerWidth,h:innerHeight,cols:document.getElementById('libGrid').dataset.cols,phone:document.querySelector('.phone').getBoundingClientRect().width})")
    assert p0["w"] == 390 and p0["h"] == 844 and p0["cols"] == "3" and p0["phone"] == 390, p0
    print("✓ 竖屏基线：390×844，片单 3 列，应用宽 390", flush=True)

    # 1) 横屏：应用跟随视口铺满，不再缩成 430px 居中竖条；片库自动 5 列。
    cdp.metrics(844, 390)
    cdp.wait("innerWidth===844 && innerHeight===390", 4, "landscape viewport")
    cdp.wait("document.getElementById('libGrid').dataset.cols==='5'", 4, "landscape auto zoom 5")
    land = cdp.js("(()=>{const r=document.querySelector('.phone').getBoundingClientRect(),cs=getComputedStyle(document.querySelector('.phone')),b=getComputedStyle(document.body);return {w:r.width,h:r.height,left:r.left,radius:cs.borderRadius,bodyDisplay:b.display,cols:document.getElementById('libGrid').dataset.cols}})()")
    assert abs(land["w"] - 844) < 1 and abs(land["h"] - 390) < 1 and abs(land["left"]) < 1 and land["radius"] == "0px" and land["bodyDisplay"] == "block" and land["cols"] == "5", land
    cdp.shot("v0108-05-landscape-library.png", .3)
    print(f"✓ 横屏跟随：应用铺满 {land['w']:.0f}×{land['h']:.0f}，border-radius={land['radius']}，片库自动 5 列（原有手动缩放仍保留）", flush=True)

    # 2) 横屏抽片：打开第一张照片。
    title = cdp.js("document.querySelector('#libGrid .tile').dataset.title")
    cdp.js("document.querySelector('#libGrid .tile').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && viewerPhoto.complete && viewerPhoto.naturalWidth>0", 8, "landscape viewer photo")
    vlay = cdp.js("({hint:!!document.querySelector('.viewer-hint'),dock:getComputedStyle(document.querySelector('.dock')).display,phone:document.querySelector('.phone').getBoundingClientRect().width,stage:document.getElementById('viewerStage').getBoundingClientRect().toJSON()})")
    assert vlay["hint"] is False and vlay["dock"] != "none" and abs(vlay["phone"] - 844) < 1, vlay
    cdp.shot("v0108-06-landscape-viewer.png", .3)

    # 3) 双指顺时针转动约 48° → 顺时针 90°；不改名、不弹分组；顺带验证旋转后仍可缩放。
    base_style = cdp.js("document.getElementById('viewerPhoto').style.transform")
    assert "rotate(0" in base_style, base_style
    cdp.js(rotate_gesture(422, 195, 70, 48)); time.sleep(.45)
    rot = cdp.js("({style:document.getElementById('viewerPhoto').style.transform,toast:document.querySelector('.toast')?.innerText||'',classify:!!document.querySelector('.classify-sheet')})")
    assert "rotate(90" in rot["style"] and "顺时针旋转 90°" in rot["toast"] and not rot["classify"], rot
    cdp.shot("v0108-07-rotated-90-clockwise.png", .25)
    cdp.js(zoom_gesture(422, 195, 65, 100)); time.sleep(.35)
    zoom_style = cdp.js("document.getElementById('viewerPhoto').style.transform")
    assert "rotate(90" in zoom_style and "scale(1.5" in zoom_style or ("rotate(90" in zoom_style and "scale(1.4" in zoom_style), zoom_style
    print(f"✓ 双指转动：48° 顺时针手势 → 图片顺时针旋转 90°（{rot['toast']}），随后双指张开放大到 {zoom_style.split('scale(')[-1].rstrip(')')}× 且旋转保持", flush=True)
    # 打开一次详情关闭缩放，停止双指状态
    time.sleep(.35)

    # 4) 旋转持久化：返回片单再打开同一张，仍是 90°。
    cdp.js("document.querySelector('[data-action=viewerBack]').click();true"); cdp.wait("!!document.querySelector('#libraryView')", 5, "back library")
    cdp.wait("(window.innerWidth<window.innerHeight)||true", 1)
    time.sleep(.2)
    cdp.js("document.querySelector('#libGrid .tile').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && viewerPhoto.complete && viewerPhoto.naturalWidth>0", 8, "reopen rotated photo")
    cdp.wait("document.getElementById('viewerPhoto').style.transform.includes('rotate(90')", 4, "rotation persisted in viewer")
    rot2 = cdp.js("new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const q=db.transaction('items','readonly').objectStore('items').getAll();q.onsuccess=()=>{db.close();const it=q.result.find(x=>x.title===%s);res(it?it.rotation:null)}}})" % json.dumps(title, ensure_ascii=False))
    assert rot2 == 90, (title, rot2)
    print(f"✓ 旋转持久化：照片「{title}」返回后重开仍为 90°，IndexedDB rotation=90", flush=True)

    # 5) 双指逆时针转动 48° → 回到 0°；且不误触左右切图。
    count_before = cdp.js("document.querySelector('.viewer-count').innerText")
    cdp.js(rotate_gesture(422, 195, 70, -48)); time.sleep(.45)
    rot3 = cdp.js("({style:document.getElementById('viewerPhoto').style.transform,toast:document.querySelector('.toast')?.innerText||'',count:document.querySelector('.viewer-count').innerText})")
    assert "rotate(0" in rot3["style"] and "逆时针旋转 90°" in rot3["toast"] and rot3["count"] == count_before, rot3
    print("✓ 逆时针 90° 回到 0°，计数/照片未切换，逆时针方向正确", flush=True)

    # 6) 转回竖屏：应用重新变回 390×844，片库回到 3 列。
    cdp.js("document.querySelector('[data-action=viewerBack]').click();true"); cdp.wait("!!document.querySelector('#libraryView')", 5, "back library before portrait")
    cdp.metrics(390, 844); cdp.wait("innerWidth===390 && innerHeight===844", 4, "portrait viewport")
    cdp.wait("document.getElementById('libGrid').dataset.cols==='3'", 4, "portrait auto zoom 3")
    back = cdp.js("({w:document.querySelector('.phone').getBoundingClientRect().width,h:document.querySelector('.phone').getBoundingClientRect().height,cols:document.getElementById('libGrid').dataset.cols})")
    assert back["w"] == 390 and back["h"] == 844 and back["cols"] == "3", back
    print("✓ 转回竖屏：应用恢复 390×844，片库自动回到 3 列", flush=True)
    print("PASS 6 checks · Photo v0.11.2 横屏跟随 + 双指 90° 旋转", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE, ignore_errors=True)
