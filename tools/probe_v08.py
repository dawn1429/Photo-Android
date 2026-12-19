# -*- coding: utf-8 -*-
"""v0.8 diagnostic: what do online recommendation cards actually render?"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket
ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9368
PROFILE = ROOT / ".work" / "chrome-v08-probe"
OUT = ROOT / "screenshots" / "v08"; OUT.mkdir(parents=True, exist_ok=True)
shutil.rmtree(PROFILE, ignore_errors=True); PROFILE.mkdir(parents=True, exist_ok=True)
proc = subprocess.Popen([str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check", "--disable-extensions", f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", f"--user-data-dir={PROFILE}", "--window-size=390,844", "--force-device-scale-factor=2", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
ws = None
try:
    for _ in range(100):
        try:
            data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1)); page = next((x for x in data if x.get("type") == "page"), None)
            if page: break
        except Exception: time.sleep(.2)
    ws = websocket.create_connection(page["webSocketDebuggerUrl"], timeout=40, suppress_origin=True); n = 0
    def send(method, params=None):
        global n
        n += 1; mid = n; ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(ws.recv())
            if msg.get("id") == mid:
                if "error" in msg: raise RuntimeError(msg["error"])
                return msg.get("result", {})
    def js(expr):
        r = send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in r: raise RuntimeError(str(r["exceptionDetails"])[:500])
        return r.get("result", {}).get("value")
    def wait(expr, timeout=20):
        end = time.time() + timeout
        while time.time() < end:
            try:
                v = js(expr)
                if v: return v
            except Exception: pass
            time.sleep(.2)
        raise TimeoutError(expr)
    def shot(name):
        res = send("Page.captureScreenshot", {"format": "png", "fromSurface": True}); (OUT / name).write_bytes(base64.b64decode(res["data"]))
    send("Page.enable"); send("Runtime.enable"); send("Network.enable")
    send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844})
    send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    send("Page.navigate", {"url": "http://127.0.0.1:8765/index.html"})
    wait("document.querySelectorAll('#libGrid .tile').length===9")
    js("document.querySelector('[data-tab=discover]').click()"); time.sleep(.8)
    print("tabs:", js("[...document.querySelectorAll('.dock-btn')].map(x=>x.dataset.tab+':'+x.classList.contains('active')).join(',')"))
    print("featured:", js("[...document.querySelectorAll('.rec-card img')].slice(0,4).map(i=>[i.src.slice(-60),i.complete,i.naturalWidth])")); shot("probe-featured.png")
    for src in ["openverse", "wikimedia", "unsplash", "flickr", "instagram"]:
        js(f"(()=>{{const e=document.querySelector('[data-source=\"{src}\"]'); if(e)e.click();}})()")
        try:
            wait(f"document.querySelector('.rec-source') && [...document.querySelectorAll('.rec-source')].some(e=>e.textContent.includes({json.dumps(src[:4])})) || document.querySelector('.rec-via') || document.querySelector('.notice')", 6)
        except Exception: pass
        try:
            wait("!document.querySelector('.skeleton')", 40)
        except Exception: pass
        time.sleep(1.2)
        info = js("({title:document.querySelector('.disc-head h1')?.innerText,head:document.querySelector('.section-row h2')?.innerText,notice:document.querySelector('.notice')?.innerText,via:document.querySelector('.rec-via')?.innerText,imgs:[...document.querySelectorAll('.rec-card img')].slice(0,8).map(i=>({ok:i.complete&&i.naturalWidth>0,w:i.naturalWidth,h:i.naturalHeight,src:i.getAttribute('src').slice(0,150)})),chip:document.querySelector('.source-chip.active')?.innerText})")
        print("\n=== ", src, " => ", json.dumps(info, ensure_ascii=False)[:2800])
        shot(f"probe-{src}.png")
    print("JS errors:", js("window.__errs||[]"))
finally:
    try:
        if ws: ws.close()
    except Exception: pass
    proc.terminate()
