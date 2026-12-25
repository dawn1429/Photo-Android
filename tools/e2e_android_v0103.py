# -*- coding: utf-8 -*-
"""Photo v0.10.4 安卓桥接验收（桌面 Chrome 模拟 WebView 原生桥）：
1) 返回键按层级消费——关闭侧栏/外观/批注层/退出抽片均真正处理，根界面才返回 false；
2) 分享/超级拖放接收队列经原生 URL 读取后复用相册导入，存 IndexedDB、确认出队、坏图提示；
3) 安卓模式确实加载轻量化 CSS。原生 Java 的 Intent/DragEvent 由 aapt2 清单检查与编译保障，无真机时不等同实机验证。
"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9369
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "android"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / ".work" / "chrome-android-v0103"
if PROFILE.exists(): shutil.rmtree(PROFILE, ignore_errors=True)
PROFILE.mkdir(parents=True, exist_ok=True)

class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=60, suppress_origin=True); self.i = 0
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
        if "exceptionDetails" in res: raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1200])
        return res.get("result", {}).get("value")
    def wait(self, expr, timeout=15, label=None):
        end = time.time() + timeout; last = None
        while time.time() < end:
            try:
                last = self.js(expr)
                if last: return last
            except Exception as exc: last = str(exc)
            time.sleep(.12)
        raise RuntimeError(f"wait timeout [{label or expr}] last={last!r}")
    def shot(self, name, settle=.25):
        time.sleep(settle)
        data = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})["data"]
        (SHOTS / name).write_bytes(base64.b64decode(data))

proc = subprocess.Popen([str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
    "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync",
    f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", f"--user-data-dir={PROFILE}",
    "--window-size=390,844", "--force-device-scale-factor=2", "about:blank"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
cdp = None
try:
    for _ in range(120):
        try:
            pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1))
            page = next((x for x in pages if x.get("type") == "page"), None)
            if page: break
        except Exception: time.sleep(.2)
    else: raise RuntimeError("Chrome did not start")
    cdp = CDP(page["webSocketDebuggerUrl"]); cdp.send("Page.enable"); cdp.send("Runtime.enable")
    cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844})
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    stub = """window.__incomingPending=[];window.__ackIds=[];
    Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{
      getServerInfo:function(){return JSON.stringify({apiBase:'http://192.168.1.126:8765',defaultBase:'http://192.168.1.126:8765',version:'0.20.0'});},
      openServerSettings:function(){},getIncomingImages:function(){return JSON.stringify(window.__incomingPending);},
      ackIncomingImage:function(id){window.__ackIds.push(id);window.__incomingPending=window.__incomingPending.filter(function(x){return x.id!==id;});}
    }});"""
    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": stub})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && [...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 22, "library loaded")
    assert cdp.js("XY.APP_VERSION") == "0.20.0"
    assert cdp.js("document.documentElement.classList.contains('native-android')")
    style = cdp.js("(()=>{const s=getComputedStyle(document.querySelector('.search-bar'));const a=getComputedStyle(document.querySelector('.ambient'));return {backdrop:s.backdropFilter||s.webkitBackdropFilter,shadow:s.boxShadow,anim:a.animationName};})()")
    assert style["backdrop"] == "none" and style["shadow"] == "none" and style["anim"] == "glowBreath", style
    print("✓ 安卓模式：native-android 生效，搜索栏无模糊/阴影，背景光晕无动画", flush=True)

    def swipe_drawer():
        cdp.js("""(()=>{const e=document.querySelector('#libGrid');const mk=(t,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:7,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});
          e.dispatchEvent(mk('pointerdown',58,420,1));e.dispatchEvent(mk('pointermove',158,422,1));e.dispatchEvent(mk('pointermove',258,424,1));e.dispatchEvent(mk('pointerup',258,424,0));})()""")
        cdp.wait("!!document.querySelector('#drawer')", 4, "drawer open")
        time.sleep(.45)

    # 1) 根界面返回 false：原生层只有在 false 时才开始“再返回一次退出”的计时。
    assert cdp.js("window.XianyingBack() === false")
    # 2) 侧栏是网页层：返回 true 且真正关闭，不切换页面。
    swipe_drawer(); assert cdp.js("window.XianyingBack() === true"); cdp.wait("!document.querySelector('#drawer')", 4, "drawer closed by back")
    assert cdp.js("!!document.querySelector('#libraryView')") and cdp.js("window.XianyingBack() === false")
    # 3) 外观/图源底部弹层：返回 true 关闭。
    swipe_drawer(); cdp.js("document.querySelector('.home-dot').click()"); cdp.wait("!!document.querySelector('.home-sheet')", 4, "sheet open")
    assert cdp.js("window.XianyingBack() === true"); cdp.wait("!document.querySelector('.home-sheet')", 4, "sheet closed by back")
    assert cdp.js("window.XianyingBack() === false")
    # 4) 抽片批注层 → 抽片 → 根界面，逐层返回，不直接退出。
    cdp.js("document.querySelector('#libGrid .tile').click()"); cdp.wait("!!document.querySelector('#viewerView')", 4, "viewer")
    cdp.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true}))")
    cdp.wait("!!document.querySelector('.viewer-docked')", 4, "note sheet")
    assert cdp.js("window.XianyingBack() === true")
    cdp.wait("!!document.querySelector('#viewerView') && !document.querySelector('.viewer-docked')", 4, "note sheet closed only")
    assert cdp.js("window.XianyingBack() === true")
    cdp.wait("!!document.querySelector('#libraryView') && !document.querySelector('#viewerView')", 4, "viewer closed to library")
    assert cdp.js("window.XianyingBack() === false")
    print("✓ 返回键分层：根界面 false；侧栏/外观弹层/批注层/抽片均返回 true 并只退一层", flush=True)

    # 5) 正在抽片时收到“相册分享”两张图：通知网页 → 自动回片单 → 读取原生 URL → Store → 确认出队。
    cdp.js("document.querySelector('#libGrid .tile').click()"); cdp.wait("!!document.querySelector('#viewerView')", 4, "viewer before share")
    cdp.js("""window.__incomingPending=[{id:'incoming-1',name:'分享测试一.jpg',mime:'image/jpeg',url:'assets/demo/p250.jpg'},{id:'incoming-2',name:'分享测试二.jpg',mime:'image/jpeg',url:'assets/demo/p978.jpg'}];window.XianyingReceiveShared();true""")
    cdp.wait("!!document.querySelector('#libraryView') && document.querySelectorAll('#libGrid .tile').length===11", 20, "two shared photos imported")
    cdp.wait("window.__ackIds.length===2 && window.__incomingPending.length===0", 4, "incoming acked")
    cdp.wait("document.querySelectorAll('#libGrid .tile.pending').length===0", 10, "shared photos thumbnails ready")
    rows = cdp.js("new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const q=db.transaction('items','readonly').objectStore('items').getAll();q.onsuccess=()=>{db.close();res(q.result.map(x=>({id:x.id,title:x.title,origin:x.origin,status:x.status,provider:x.provider,hasBlob:x.imageBlob instanceof Blob,imageBytes:x.imageBlob instanceof Blob?x.imageBlob.size:0,hasThumb:x.thumbBlob instanceof Blob,thumbBytes:x.thumbBlob instanceof Blob?x.thumbBlob.size:0,imageType:typeof x.image})))}}})")
    shared = [x for x in rows if x.get("provider") == "系统分享"]
    assert len(rows) == 11 and len(shared) == 2, (len(rows), len(shared))
    assert sorted(x["title"] for x in shared) == ["分享测试一", "分享测试二"], [x["title"] for x in shared]
    assert all(x["origin"] == "local" and x["status"] == "pending" and x["hasBlob"] and x["imageBytes"] > 0 and x["hasThumb"] and x["thumbBytes"] > 0 and x["imageType"] == "undefined" for x in shared)
    assert cdp.js("window.__ackIds.join(',')") == "incoming-1,incoming-2"
    assert "已添加 2 张到片单" in cdp.js("document.querySelector('.toast')?.innerText||''")
    cdp.shot("android-v0103-shared-imported.png")
    print("✓ 分享/拖放桥：抽片中收到 2 张图→回片单；IndexedDB 两条「系统分享」记录；原生队列已 ack 出队", flush=True)

    # 6) 坏图/不支持的格式：不卡死队列，ack 出队并提示；已有片单不受影响。
    cdp.js("""window.__incomingPending=[{id:'incoming-bad',name:'坏图.jpg',mime:'image/jpeg',url:'assets/demo/__missing__.jpg'}];window.XianyingReceiveShared();true""")
    cdp.wait("window.__ackIds.includes('incoming-bad') && (document.querySelector('.toast')?.innerText||'').includes('未能读取分享的图片')", 8, "bad share handled")
    assert cdp.js("document.querySelectorAll('#libGrid .tile').length") == 11
    print("✓ 坏分享图：读取失败也确认出队并提示，不破坏已有片单", flush=True)
    print("PASS 6 checks · Photo Android bridge v0.20.0 (desktop stub)", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
