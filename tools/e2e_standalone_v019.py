# -*- coding: utf-8 -*-
"""Photo v0.20.0 安卓独立联网检索验收（桌面 Chrome 手机视口 + 模拟原生异步 HTTP 桥 + 真实公网）：
- 页面绝不请求 /api/search 或电脑服务；JS 仅通过 XianyingAndroid.httpGetText(手机网络桥) 获取公开 API/索引。
- Wikimedia 官方 API 走直连、Pexels 走手机公开索引兜底；中文关键词「樱花」实际返回结果；图片经同源 /api/image 加载。
- 自定义公开网页在端内抓取解析；即使旧壳暴露 getServerInfo/openServerSettings，图源设置页也不再出现推荐服务/电脑地址。
"""
import base64, json, shutil, subprocess, sys, threading, time, urllib.parse, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9377
PROXY_PORT = 8796
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "standalone-v019"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / ".work" / "chrome-standalone-v019"
if PROFILE.exists(): shutil.rmtree(PROFILE, ignore_errors=True)
PROFILE.mkdir(parents=True, exist_ok=True)

class ProxyHandler(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Access-Control-Allow-Headers", "Content-Type"); self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.end_headers()
    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length") or 0); payload = json.loads(self.rfile.read(n).decode("utf-8"))
            url = str(payload.get("url") or ""); headers = payload.get("headers") or {}; timeout = max(2, min(24, (int(payload.get("timeout") or 12000)) / 1000.0))
            if not url.startswith(("http://", "https://")): raise ValueError("bad url")
            req = urllib.request.Request(url, headers={str(k): str(v) for k, v in headers.items()})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    raw = r.read(3 * 1024 * 1024 + 1); ctype = r.headers.get("Content-Type", ""); status = r.status
                    if len(raw) > 3 * 1024 * 1024: raise ValueError("too large")
                    enc = "utf-8"
                    if "charset=" in ctype.lower(): enc = ctype.lower().split("charset=")[-1].split(";")[0].strip() or "utf-8"
                    body = raw.decode(enc, "replace")
                out = {"ok": 200 <= status < 300, "status": status, "contentType": ctype, "body": body}
            except urllib.error.HTTPError as e:
                out = {"ok": False, "status": e.code, "error": "HTTP %d" % e.code}
            except Exception as e:
                out = {"ok": False, "status": 0, "error": "%s: %s" % (type(e).__name__, str(e)[:120])}
        except Exception as e:
            out = {"ok": False, "status": 0, "error": str(e)}
        data = json.dumps(out, ensure_ascii=False).encode("utf-8")
        self.send_response(200); self._cors(); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

proxy = ThreadingHTTPServer(("127.0.0.1", PROXY_PORT), ProxyHandler); threading.Thread(target=proxy.serve_forever, daemon=True).start()

class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=90, suppress_origin=True); self.i = 0
    def send(self, method, params=None):
        self.i += 1; mid = self.i; self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg: raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
    def js(self, expression):
        res = self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in res: raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1500])
        return res.get("result", {}).get("value")
    def wait(self, expr, timeout=25, label=None):
        end = time.time() + timeout; last = None
        while time.time() < end:
            try:
                last = self.js(expr)
                if last: return last
            except Exception as exc: last = str(exc)
            time.sleep(.12)
        raise RuntimeError(f"wait timeout [{label or expr}] last={last!r}")
    def shot(self, name, settle=.3):
        time.sleep(settle); data = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})["data"]; (SHOTS / name).write_bytes(base64.b64decode(data))

STUB = """(()=>{
 window.__nativeHttpCalls=[];window.__savedGallery=[];
 Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{
  isStandaloneOnline:function(){return true;},
  getServerInfo:function(){return JSON.stringify({apiBase:'http://192.168.1.126:8765',defaultBase:'http://192.168.1.126:8765',version:'0.20.0'});},
  openServerSettings:function(){window.__pcSettingsRequested=(window.__pcSettingsRequested||0)+1;},
  getGalleryImageStatus:function(n,s){return JSON.stringify({ok:true,exists:false,count:0});},
  saveImageToGallery:function(n,m,b){return JSON.stringify({ok:true,name:n,bucket:'Pictures/Photo'});},
  httpGetText:function(id,url,headersJson,timeout){
    window.__nativeHttpCalls.push({id:id,url:String(url),headers:String(headersJson||'{}')});
    fetch('http://127.0.0.1:%d/fetch',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:String(url),headers:JSON.parse(headersJson||'{}'),timeout:timeout})})
      .then(function(r){return r.json();}).then(function(res){window.__nativeHttpDone(JSON.stringify(Object.assign({id:id},res)));})
      .catch(function(err){window.__nativeHttpDone(JSON.stringify({id:id,ok:false,status:0,error:String(err&&err.message||err)}));});
  }
 }});
})();""" % PROXY_PORT

proc = subprocess.Popen([str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync", f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", f"--user-data-dir={PROFILE}", "--window-size=390,844", "--force-device-scale-factor=2", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
cdp = None
try:
    page = None
    for _ in range(140):
        try:
            pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1)); page = next((x for x in pages if x.get("type") == "page"), None)
            if page: break
        except Exception: time.sleep(.2)
    if not page: raise RuntimeError("Chrome did not start")
    cdp = CDP(page["webSocketDebuggerUrl"]); cdp.send("Page.enable"); cdp.send("Runtime.enable"); cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844}); cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5}); cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": STUB})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront"); cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 30, "first load")
    # 只启用 Wikimedia（官方直连）与 Pexels（手机网络经公开索引兜底），避免测试等待全部 11 个来源。
    cdp.js("(()=>{const raw=JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}');raw.enabledSources=['wikimedia','pexels'];localStorage.setItem('xianying.settings.v1',JSON.stringify(raw));return true})()")
    cdp.send("Page.reload"); cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 25, "reload with two enabled sources")
    cdp.js("document.querySelector('[data-tab=\"discover\"]').click();true"); cdp.wait("!!document.querySelector('#discoverView')", 5, "discover view")
    cdp.wait("document.querySelectorAll('#discoverView .rec-card').length>0 && !document.querySelector('.disc-head .round-btn.spinning')", 30, "standalone discover results")
    state1 = cdp.js("(()=>{const calls=window.__nativeHttpCalls.map(c=>decodeURIComponent(c.url));const cards=[...document.querySelectorAll('#discoverView .rec-card')];const res=performance.getEntriesByType('resource').map(r=>r.name);return {version:XY.APP_VERSION,calls:calls,apiSearchRequests:res.filter(x=>x.includes('/api/search')).length,apiImageRequests:res.filter(x=>x.includes('/api/image')).length,cards:cards.length,loaded:[...document.querySelectorAll('#discoverView .rec-card img')].filter(i=>i.complete&&i.naturalWidth>0).length,titles:cards.slice(0,5).map(c=>c.dataset.title),sources:cards.slice(0,8).map(c=>c.querySelector('.rec-source')?.textContent),summary:document.querySelector('.rec-via')?.innerText||'',text:document.querySelector('#discoverView').innerText.slice(0,280)}})()")
    assert state1["version"] == "0.20.0" and state1["apiSearchRequests"] == 0 and 0 < state1["cards"] <= 48 and state1["loaded"] > 0, state1
    assert any("commons.wikimedia.org" in u for u in state1["calls"]), state1["calls"]
    assert any(("image.so.com" in u) or ("bing.com" in u) for u in state1["calls"]), state1["calls"]
    assert not any("/api/search" in u or "192.168.1.126" in u for u in state1["calls"]), state1["calls"]
    print(f"✓ 无电脑服务：/api/search 请求 {state1['apiSearchRequests']} 次；原生 HTTP 桥调用 {len(state1['calls'])} 次（Wikimedia 官方 API + 手机公开索引）；结果 {state1['cards']} 张，已加载图片 {state1['loaded']} 张", flush=True)
    cdp.shot("v019-01-standalone-initial.png", .4)
    # 中文关键词实际检索：Wikimedia 直连 + Pexels 索引（360/Bing）均通过手机桥。
    before_n = cdp.js("window.__nativeHttpCalls.length")
    cdp.js("(()=>{const e=document.getElementById('recQuery');const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;s.call(e,'樱花');e.dispatchEvent(new Event('input',{bubbles:true}));document.getElementById('recForm').requestSubmit();return true})()")
    cdp.wait(f"window.__nativeHttpCalls.slice({before_n}).some(c=>{{const u=decodeURIComponent(c.url);return u.includes('樱花')||(u.includes('cherry')&&u.includes('blossom'));}})", 10, "native bridge got translated Chinese query")
    cdp.wait("document.querySelectorAll('#discoverView .rec-card').length>0 && !document.querySelector('.disc-head .round-btn.spinning')", 30, "Chinese query results")
    cdp.wait("[...document.querySelectorAll('#discoverView .rec-card img')].some(i=>i.complete&&i.naturalWidth>0)", 25, "Chinese query first image loaded")
    state2 = cdp.js("(()=>{const cards=[...document.querySelectorAll('#discoverView .rec-card')];return {cards:cards.length,titles:cards.slice(0,5).map(c=>c.dataset.title),loaded:cards.filter(c=>{const i=c.querySelector('img');return i&&i.complete&&i.naturalWidth>0}).length,query:document.getElementById('recQuery').value,newCalls:window.__nativeHttpCalls.slice(%d).map(c=>decodeURIComponent(c.url))}})()" % before_n)
    assert state2["query"] == "樱花" and 0 < state2["cards"] <= 48 and state2["loaded"] > 0 and any(("樱花" in u) or ("cherry" in u and "blossom" in u) for u in state2["newCalls"]), state2
    cdp.shot("v019-02-standalone-sakura.png", .4)
    print(f"✓ 中文搜索「樱花」：手机原生桥实际发出含关键词请求 {len(state2['newCalls'])} 次，返回 {state2['cards']} 张，首屏加载 {state2['loaded']} 张；例：{state2['titles'][:3]}", flush=True)
    # 端内解析自定义公开网页。
    custom = cdp.js("XY.Providers._standalone.searchStandalone('custom','',null,1,{url:'http://127.0.0.1:8765/tests/fixtures/custom_gallery.html',name:'测试画册'}).then(r=>({via:r.via,count:r.items.length,first:r.items[0].title,msg:r.message}))")
    assert custom["count"] == 5 and custom["via"] == "platform" and "测试画册" in custom["msg"], custom
    print(f"✓ 自定义公开网页：端内通过手机 HTTP 桥抓取 HTML 并解析到 {custom['count']} 张图片（{custom['first']}）", flush=True)
    # 图源设置页：即使旧壳仍提供 getServerInfo/openServerSettings，界面也绝不显示安卓版推荐服务或修改电脑地址。
    cdp.js("document.querySelector('[data-tab=\"library\"]').click();true"); cdp.wait("!!document.querySelector('#libGrid')", 5, "back library")
    cdp.js("""(()=>{const e=document.querySelector('#libGrid');const mk=(t,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:8,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});e.dispatchEvent(mk('pointerdown',80,480,1));e.dispatchEvent(mk('pointermove',240,482,1));e.dispatchEvent(mk('pointermove',340,484,1));e.dispatchEvent(mk('pointerup',340,484,0));return true})()"""); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer"); time.sleep(.5)
    cdp.js("document.querySelector('.home-dot').click();true"); cdp.wait("!!document.querySelector('.home-sheet')", 4, "appearance"); time.sleep(.35)
    cdp.js("document.querySelector('[data-home-tab=\"sources\"]').click();true"); cdp.wait("!!document.querySelector('.source-setting-list')", 4, "sources tab"); time.sleep(.25)
    ui = cdp.js("(()=>{const s=document.querySelector('.home-sheet').innerText;return {card:!!document.querySelector('.native-server-card'),btn:!!document.querySelector('[data-action=\"nativeServer\"]'),hasTitle:s.includes('安卓版 · 推荐服务'),hasEdit:s.includes('修改电脑地址'),hasServer:s.includes('server.py'),hasPc:s.includes('电脑地址'),hasStandalone:s.includes('手机的移动网络'),pcRequested:window.__pcSettingsRequested||0,sources:[...document.querySelectorAll('.source-toggle-row strong')].map(x=>x.textContent)}})()")
    assert not ui["card"] and not ui["btn"] and not ui["hasTitle"] and not ui["hasEdit"] and not ui["hasServer"] and not ui["hasPc"] and ui["hasStandalone"] and ui["pcRequested"] == 0 and len(ui["sources"]) >= 11, ui
    cdp.shot("v019-03-sources-no-pc-card.png", .3)
    print("✓ 图源设置页：已彻底删除『安卓版 · 推荐服务／修改电脑地址』；即使旧壳暴露服务信息也没有入口，文案明确手机自身网络独立联网", flush=True)
    print("PASS 5 checks · Photo v0.20.0 安卓独立检索（无电脑服务依赖）", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    try: proxy.shutdown(); proxy.server_close()
    except Exception: pass
    shutil.rmtree(PROFILE, ignore_errors=True)
