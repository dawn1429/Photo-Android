# -*- coding: utf-8 -*-
"""v0.8 真浏览器验收：片库多指缩放/多选保位、抽片双指放大与还原、真实在线图源。"""
import base64
import json
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9358
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "v08"
SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / ".work" / "chrome-v08-e2e"
if PROFILE.exists(): shutil.rmtree(PROFILE, ignore_errors=True)
PROFILE.mkdir(parents=True, exist_ok=True)


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=45, suppress_origin=True); self.i = 0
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
    def wait(self, expr, timeout=12, label=None):
        end = time.time() + timeout; last = None
        while time.time() < end:
            try:
                last = self.js(expr)
                if last: return last
            except Exception as exc: last = str(exc)
            time.sleep(.14)
        raise RuntimeError(f"wait timeout [{label or expr}] last={last!r}")
    def shot(self, name, settle=.35):
        time.sleep(settle)
        res = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True, "captureBeyondViewport": False})
        (SHOTS / name).write_bytes(base64.b64decode(res["data"]))


args = [str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync", f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", f"--user-data-dir={PROFILE}", "--window-size=390,844", "--force-device-scale-factor=2", "about:blank"]
proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
cdp = None


def js(expr): return cdp.js(expr)
def click(sel, wait=.25):
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;e.click();return true})()" % json.dumps(sel)); assert ok, f"missing click target {sel}"; time.sleep(wait)


def pinch(selector, cx, cy, d0, d1, steps=5, pid=(101, 102)):
    """在元素上派发两指 PointerEvent，真实走应用的指针手势处理。"""
    expr = """(()=>{const el=document.querySelector(%s); if(!el)return 'missing';
      const mk=(type,id,x,y)=>new PointerEvent(type,{bubbles:true,cancelable:true,pointerId:id,pointerType:'touch',isPrimary:id===%d,button:0,buttons:type==='pointerup'?0:1,clientX:x,clientY:y});
      const cx=%s, cy=%s;
      el.dispatchEvent(mk('pointerdown',%d,cx-%s/2,cy)); el.dispatchEvent(mk('pointerdown',%d,cx+%s/2,cy));
      for(let i=1;i<=%d;i++){const d=%s+(%s-%s)*i/%d; const a=cx-d/2, b=cx+d/2;
        el.dispatchEvent(mk('pointermove',%d,a,cy)); el.dispatchEvent(mk('pointermove',%d,b,cy));}
      el.dispatchEvent(mk('pointerup',%d,cx-%s/2,cy)); el.dispatchEvent(mk('pointerup',%d,cx+%s/2,cy));
      return el.className;})()""" % (json.dumps(selector), pid[0], cx, cy, pid[0], d0, pid[1], d0, steps, d0, d1, d0, steps, pid[0], pid[1], pid[0], d1, pid[1], d1)
    return js(expr)


def longpress(sel, pid=88):
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;e.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true,pointerId:%d,pointerType:'touch',isPrimary:true,button:0,buttons:1,clientX:70,clientY:320}));return true})()" % (json.dumps(sel), pid))
    assert ok, f"missing longpress target {sel}"; time.sleep(.72)
    js("document.querySelector('#app').dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,pointerId:%d,pointerType:'touch',isPrimary:true,button:0,buttons:0,clientX:70,clientY:320}))" % pid); time.sleep(.75)


def cols(): return js("document.querySelector('#libGrid').className")
def pointer_swipe(sel, x0, y0, x1, y1, pid=301):
    js("""(()=>{const el=document.querySelector(%s); const mk=(t,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:%d,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:y}); el.dispatchEvent(mk('pointerdown',%s,%s,1)); elapsed=performance.now(); for(let i=1;i<=6;i++){el.dispatchEvent(mk('pointermove',%s+(%s-%s)*i/6,%s+(%s-%s)*i/6,1));} el.dispatchEvent(mk('pointerup',%s,%s,0));})()""" % (json.dumps(sel), pid, x0, y0, x0, x1, x0, y0, y1, y0, x1, y1)); time.sleep(.7)


try:
    for _ in range(100):
        try:
            data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1)); page = next((x for x in data if x.get("type") == "page"), None)
            if page: break
        except Exception: time.sleep(.2)
    else: raise RuntimeError("Chrome DevTools endpoint did not start")
    cdp = CDP(page["webSocketDebuggerUrl"]); cdp.send("Page.enable"); cdp.send("Runtime.enable")
    cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844})
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5}); cdp.send("Page.navigate", {"url": BASE})
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 20, "library")
    cdp.wait("[...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 12, "seed images")
    assert 'cols-3' in cols()
    time.sleep(.8)
    js("window.__tileRef=document.querySelector('#libGrid .tile'); window.__sheetRef=document.querySelector('.sheet-shell'); window.__muts=[]; new MutationObserver(ms=>window.__muts.push(...ms.map(m=>m.type+':'+(m.target.id||m.target.className||m.target.tagName)+':'+m.addedNodes.length))).observe(document.querySelector('#app'),{childList:true,subtree:true})")
    # 片库：双指放大一次进入 2 列，再继续放大保持 2；节点不被重建。
    pinch('#libGrid', 195, 430, 70, 150)
    assert 'cols-2' in cols(), cols()
    pinch('#libGrid', 195, 430, 60, 220)
    assert 'cols-2' in cols(), cols()
    dbg = js("({tile:window.__tileRef===document.querySelector('#libGrid .tile'),sheet0:!!window.__sheetRef,sheet1:!!document.querySelector('.sheet-shell'),muts:window.__muts.slice(0,12)})")
    assert dbg["tile"] and dbg["sheet0"]==dbg["sheet1"] and dbg["muts"]==[], dbg
    time.sleep(.35)
    cdp.shot('e2e-01-library-2col.png')
    # 双指缩小逐级到 5 列，再继续缩保持 5；全程无重建动画。
    for _ in range(5):
        pinch('#libGrid', 195, 430, 170, 60, steps=4)
    assert 'cols-5' in cols(), cols()
    dbg = js("({tile:window.__tileRef===document.querySelector('#libGrid .tile'),muts:window.__muts.slice(0,12)})")
    assert dbg["tile"] and dbg["muts"]==[], dbg
    cdp.shot('e2e-02-library-5col.png')
    print('✓ 片库双指缩放真实生效：3→2（上限保持2）→逐级到5（下限保持5），9张图 DOM 与玻璃层零重建')

    # 回到 2 列（内容可滚动），长按第一张进入多选：滚动位置不移、画面不回顶。
    for _ in range(3):
        pinch('#libGrid', 195, 430, 70, 160, steps=4); time.sleep(.22)
    assert 'cols-2' in cols()
    dims = js("(()=>{const g=document.querySelector('#libGrid'); g.scrollTop=190; return {top:g.scrollTop,sh:g.scrollHeight,ch:g.clientHeight,ov:getComputedStyle(g).overflowY,cls:g.className}})()"); time.sleep(.15)
    top0 = js("document.querySelector('#libGrid').scrollTop"); assert top0 > 100, dims
    longpress('#libGrid .tile')
    assert js("!!document.querySelector('.select-top') && document.querySelectorAll('#libGrid .tile.selectable').length===9"), js("window.__muts.length")
    top1 = js("document.querySelector('#libGrid').scrollTop"); assert abs(top1-top0) < 3, (top0, top1)
    click('#libGrid .tile:not(.selected)')
    assert js("document.querySelectorAll('#libGrid .tile.selected').length") == 2
    top2 = js("document.querySelector('#libGrid').scrollTop"); assert abs(top2-top0) < 3, (top0, top2)
    cdp.shot('e2e-03-multiselect-kept-scroll.png')
    click('[data-action="selectCancel"]')
    top3 = js("document.querySelector('#libGrid').scrollTop"); assert abs(top3-top0) < 3, (top0, top3)
    print(f'✓ 片库长按多选、再点选至2项、取消选择：滚动位置始终保持在 {int(top0)}px，不跳回顶部')

    # 打开抽片，双指放大→放大后留在中间清晰可见，按钮仍在原位，单指拖动为查看图像。
    js("document.querySelector('#libGrid .tile').click()"); cdp.wait("!!document.querySelector('#viewerPhoto') && document.querySelector('#viewerPhoto').complete && document.querySelector('#viewerPhoto').naturalWidth>0", 8, 'viewer')
    time.sleep(.5)
    btn0 = js("JSON.stringify([...document.querySelectorAll('.viewer-top,.viewer-hint,.viewer-corner,.tabbar')].map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)]}))")
    pinch('#viewerStage', 195, 360, 70, 170, pid=(201, 202))
    time.sleep(.4)
    scale = js("(()=>{const t=getComputedStyle(document.querySelector('#viewerPhoto')).transform; return t==='none'?1:new DOMMatrix(t).a})()")
    assert scale > 1.8 and js("document.querySelector('#viewerStage').classList.contains('zoomed')"), scale
    btn1 = js("JSON.stringify([...document.querySelectorAll('.viewer-top,.viewer-hint,.viewer-corner,.tabbar')].map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)]}))")
    assert btn0 == btn1, (btn0, btn1)
    cdp.shot('e2e-04-viewer-zoomed.png')
    # 放大后单指拖动 = 平移照片，不切到下一张。
    counter0 = js("document.querySelector('.viewer-count').innerText")
    before = js("getComputedStyle(document.querySelector('#viewerPhoto')).transform")
    pointer_swipe('#viewerStage', 220, 420, 160, 380)
    after = js("getComputedStyle(document.querySelector('#viewerPhoto')).transform")
    assert js("document.querySelector('.viewer-count').innerText") == counter0 and before != after, (before, after)
    assert btn0 == js("JSON.stringify([...document.querySelectorAll('.viewer-top,.viewer-hint,.viewer-corner,.tabbar')].map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.x),Math.round(r.y),Math.round(r.width),Math.round(r.height)]}))")
    print(f'✓ 抽片双指放大到 {scale:.2f}×，画质清晰、按钮位置未变化；放大态单指拖动只平移照片，不误翻页')
    # 双指捏合回到 1×，再返回；详情与批注验证复用 v0.7 回归。
    pinch('#viewerStage', 195, 360, 180, 55, steps=5, pid=(211, 212)); time.sleep(.35)
    scale2 = js("(()=>{const t=getComputedStyle(document.querySelector('#viewerPhoto')).transform; return t==='none'?1:new DOMMatrix(t).a})()")
    assert abs(scale2-1) < .08, scale2
    print('✓ 抽片捏合还原到 1×')
    click('[data-action="viewerBack"]', wait=.55)
    click('[data-tab="discover"]', wait=.8)
    cdp.wait("document.querySelectorAll('.rec-card').length>=9 && !!document.querySelector('.disc-scroll')", 10, 'discover list')
    dtop0 = js("(()=>{const g=document.querySelector('.disc-scroll');g.scrollTop=210;return g.scrollTop})()"); time.sleep(.2)
    assert dtop0 > 100, dtop0
    longpress('.rec-card', pid=91)
    assert js("!!document.querySelector('.select-top') && document.querySelectorAll('.rec-card.selectable').length>=9")
    dtop1 = js("document.querySelector('.disc-scroll').scrollTop"); assert abs(dtop1-dtop0) < 3, (dtop0,dtop1)
    click('.rec-card:not(.selected)')
    assert js("document.querySelectorAll('.rec-card.selected').length") == 2
    dtop2 = js("document.querySelector('.disc-scroll').scrollTop"); assert abs(dtop2-dtop0) < 3, (dtop0,dtop2)
    cdp.shot('e2e-05-discover-multiselect-kept-scroll.png')
    click('[data-action="selectCancel"]')
    dtop3 = js("document.querySelector('.disc-scroll').scrollTop"); assert abs(dtop3-dtop0) < 3, (dtop0,dtop3)
    print(f'✓ 推荐列表长按多选、再选至2项、取消选择：滚动位置始终保持在 {int(dtop0)}px，不跳回顶部')
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
