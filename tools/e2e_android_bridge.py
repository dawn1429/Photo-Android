# -*- coding: utf-8 -*-
"""在桌面 Chrome 中模拟 Android WebView 的 JS 桥，仅验证原生专属设置卡与事件接线；真机 WebView 以 APK 静态检查/安装为准。"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9368
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "android"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / ".work" / "chrome-android-bridge"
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
        if "exceptionDetails" in res: raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1000])
        return res.get("result", {}).get("value")
    def wait(self, expr, timeout=12, label=None):
        end = time.time() + timeout; last = None
        while time.time() < end:
            try:
                last = self.js(expr)
                if last: return last
            except Exception as exc: last = str(exc)
            time.sleep(.12)
        raise RuntimeError(f"wait timeout [{label or expr}] last={last!r}")
    def shot(self, name, settle=.3):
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
    # 在页面脚本运行前注入桥，模拟 MainActivity.addJavascriptInterface。
    stub = """Object.defineProperty(window, 'XianyingAndroid', {configurable:true, value:{
      getServerInfo:function(){return JSON.stringify({apiBase:'http://192.168.1.126:8765',defaultBase:'http://192.168.1.126:8765',version:'0.20.0'});},
      openServerSettings:function(){window.__nativeSettingsRequested=(window.__nativeSettingsRequested||0)+1;}
    }});"""
    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": stub})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && [...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 22, "library loaded")
    assert cdp.js("XY.APP_VERSION") == "0.20.0"
    assert cdp.js("document.title") == "Photo · 摄影看图", cdp.js("document.title")
    assert cdp.js("document.querySelector('meta[name=description]').content.startsWith('Photo · ')" )
    # 原生模式必须启用轻量渲染：去掉大面积 backdrop-filter、持续光晕动画与模糊阴影。
    assert cdp.js("document.documentElement.classList.contains('native-android')")
    native_style = cdp.js("(()=>{const s=getComputedStyle(document.querySelector('.search-bar'));const a=getComputedStyle(document.querySelector('.ambient'));return {backdrop:s.backdropFilter||s.webkitBackdropFilter,shadow:s.boxShadow,ambientAnim:a.animationName,ambientFilter:a.filter};})()")
    assert native_style["backdrop"] == "none" and native_style["shadow"] == "none" and native_style["ambientAnim"] == "glowBreath" and native_style["ambientFilter"] == "none", native_style
    assert not cdp.js("!!document.querySelector('.native-server-card')"), "网页普通模式不应显示安卓专属卡"
    # 模拟从片单右滑呼出侧栏，进入小房子 → 图源。
    cdp.js("""(()=>{const e=document.querySelector('#libGrid');const mk=(t,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:7,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});
      e.dispatchEvent(mk('pointerdown',58,420,1));e.dispatchEvent(mk('pointermove',158,422,1));e.dispatchEvent(mk('pointermove',258,424,1));e.dispatchEvent(mk('pointerup',258,424,0));})()""")
    cdp.wait("!!document.querySelector('#drawer')", 4, "drawer")
    assert cdp.js("document.querySelector('.drawer-brand h2').innerText") == "Photo"
    assert cdp.js("document.querySelector('.drawer-brand small').innerText") == "PHOTO · PRISM DARKROOM"
    time.sleep(.5)
    cdp.js("document.querySelector('.home-dot').click()")
    cdp.wait("!!document.querySelector('.home-sheet')", 4, "appearance sheet")
    cdp.js("document.querySelector('[data-home-tab=\"sources\"]').click()")
    cdp.wait("!!document.querySelector('.source-setting-list')", 4, "source settings list")
    no_pc = cdp.js("(()=>{const s=document.querySelector('.home-sheet').innerText;return {card:!!document.querySelector('.native-server-card'),btn:!!document.querySelector('[data-action=\"nativeServer\"]'),hasTitle:s.includes('安卓版 · 推荐服务'),hasEdit:s.includes('修改电脑地址'),hasServer:s.includes('server.py'),hasPc:s.includes('电脑地址'),requested:window.__nativeSettingsRequested||0}})()")
    assert not no_pc["card"] and not no_pc["btn"] and not no_pc["hasTitle"] and not no_pc["hasEdit"] and not no_pc["hasServer"] and not no_pc["hasPc"] and no_pc["requested"] == 0, no_pc
    cdp.shot("android-bridge-no-server-card.png")
    assert cdp.js("!!document.querySelector('.home-sheet')")
    print("PASS 安卓独立检索界面：即使旧壳桥仍暴露 getServerInfo/openServerSettings，图源页已彻底移除推荐服务卡、电脑地址与修改入口", flush=True)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
