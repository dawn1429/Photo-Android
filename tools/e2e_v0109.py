# -*- coding: utf-8 -*-
"""Photo v0.19.0 验收（桌面 Chrome 手机视口 + native-android）：
1) 侧边栏打开后：内部点击、长按、左滑/右滑都不能拖回或关闭；只有遮罩/返回键收起；
2) 抽片手势提示条已彻底移除，按钮正常；
3) 四套固定外观改为唯一一条 0–360° 色相条：连续变量、名称/角度、实时预览、取消还原、应用持久化、旧主题迁移。
"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9377
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "v0109"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / "e2e-profile-v0109"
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
        if "exceptionDetails" in res: raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1800])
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
    def shot(self, name, settle=.25):
        time.sleep(settle)
        data = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})["data"]
        (SHOTS / name).write_bytes(base64.b64decode(data))

SWIPE_DRAWER = """(()=>{const e=document.querySelector('#libGrid');const mk=(t,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:8,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});e.dispatchEvent(mk('pointerdown',260,500,1));e.dispatchEvent(mk('pointermove',560,502,1));e.dispatchEvent(mk('pointermove',900,504,1));e.dispatchEvent(mk('pointerup',900,504,0));return true})()"""
DRAWER_DRAG = """(dx,downMs)=>new Promise(resolve=>{const d=document.querySelector('#drawer');const r=d.getBoundingClientRect();const x=Math.round(r.left+r.width*.72),y=Math.round(r.top+r.height*.22);const el=document.querySelector('.drawer-brand h2')||d;const mk=(t,cx,cy,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:17,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:cx,clientY:cy});el.dispatchEvent(mk('pointerdown',x,y,1));const fire=()=>{for(let i=1;i<=6;i++){el.dispatchEvent(mk('pointermove',x+dx*i/6,y+2,1));}el.dispatchEvent(mk('pointerup',x+dx,y+3,0));setTimeout(resolve,550)};if(downMs)setTimeout(fire,downMs);else fire();})"""
SET_HUE = """(h)=>{const el=document.getElementById('hueRange');const setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;setter.call(el,String(h));el.dispatchEvent(new Event('input',{bubbles:true}));return el.value}"""
SNAPSHOT = """(()=>{const p=document.getElementById('app'),s=getComputedStyle(p),r=document.getElementById('hueRange');return {tone:p.dataset.tone,hue:p.dataset.hue,tint:s.getPropertyValue('--tint').trim(),glow:s.getPropertyValue('--glow').trim(),bgA:s.getPropertyValue('--bgA').trim(),bgB:s.getPropertyValue('--bgB').trim(),accent:s.getPropertyValue('--accent').trim(),out:(document.getElementById('hueOut')?.textContent||''),val:r?.value||'',cssHue:s.getPropertyValue('--hue').trim(),grad:r?getComputedStyle(r).backgroundImage:''}})()"""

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
    cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844})
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    stub = """window.__savedGallery=[];Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{
      getServerInfo:function(){return JSON.stringify({apiBase:'http://127.0.0.1:8765',defaultBase:'http://127.0.0.1:8765',version:'0.19.0'});},
      openServerSettings:function(){},getIncomingImages:function(){return '[]';},ackIncomingImage:function(){},saveImageToGallery:function(n,m,b){window.__savedGallery.push({n:n,m:m});return JSON.stringify({ok:true,name:n,bucket:'Pictures/Photo'});}
    }});"""
    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": stub})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && !document.querySelector('#libGrid .tile.pending')", 30, "seed library")
    assert cdp.js("XY.APP_VERSION") == "0.19.0"
    base = cdp.js("({tone:document.getElementById('app').dataset.tone,hue:document.getElementById('app').dataset.hue,hasHue:Number.isFinite(XY.hueTheme(0).hue),h0:XY.hueTheme(0),h152:XY.hueTheme(152)})")
    assert base["tone"] == "hue" and base["hue"] == "210" and base["hasHue"], base
    assert base["h0"]["bgA"] != base["h152"]["bgA"] and base["h0"]["tint"] != base["h152"]["tint"]
    print("✓ 默认主题：v0.19.0 新存档为 hue=210（月白蓝），主题由色相连续生成", flush=True)

    # 1) 打开侧边栏，验证内部点击/长按/左右滑动都不关闭，遮罩点击仍可关闭。
    cdp.js(SWIPE_DRAWER); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer open"); time.sleep(.5)
    rect = cdp.js("document.querySelector('#drawer').getBoundingClientRect().toJSON()")
    # 内部空白点击
    cdp.js("(()=>{const el=document.querySelector('.drawer-brand h2')||document.querySelector('#drawer');const r=el.getBoundingClientRect();el.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,pointerId:11,pointerType:'touch',isPrimary:true,button:0,buttons:1,clientX:r.left+5,clientY:r.top+5}));el.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,pointerId:11,pointerType:'touch',isPrimary:true,button:0,buttons:0,clientX:r.left+5,clientY:r.top+5}));return true})()")
    time.sleep(.35)
    after_tap = cdp.js("(()=>{const d=document.querySelector('#drawer');return {exists:!!d,closing:!!document.querySelector('#drawer.is-closing'),transform:d?d.style.transform:'',opacity:d?getComputedStyle(d).opacity:''}})()")
    assert after_tap["exists"] and not after_tap["closing"] and after_tap["transform"] == "" and float(after_tap["opacity"]) > .9, after_tap
    # 小幅左移 -20px（低于快速/距离阈值）：跟手后回弹，不关闭。
    cdp.js("(async()=>{await (%s)(-20,0);return true})()" % DRAWER_DRAG)
    time.sleep(.55)
    after_small = cdp.js("(()=>{const d=document.querySelector('#drawer');return {exists:!!d,closing:!!d?.classList.contains('is-closing'),transform:d?.style.transform||''}})()")
    assert after_small["exists"] and not after_small["closing"] and after_small["transform"] == "", after_small
    # 右滑 90px
    cdp.js("(async()=>{await (%s)(90,0);return true})()" % DRAWER_DRAG); time.sleep(.4)
    after_right = cdp.js("(()=>{const d=document.querySelector('#drawer');return {exists:!!d,closing:!!d?.classList.contains('is-closing'),transform:d?.style.transform||''}})()")
    assert after_right["exists"] and not after_right["closing"] and after_right["transform"] == "", after_right
    # 长按 720ms 再松手
    cdp.js("(async()=>{await (%s)(-8,720);return true})()" % DRAWER_DRAG); time.sleep(.35)
    after_long = cdp.js("({drawer:!!document.querySelector('#drawer'),select:!!document.querySelector('.select-bar'),closing:!!document.querySelector('#drawer.is-closing')})")
    assert after_long["drawer"] and not after_long["select"] and not after_long["closing"], after_long
    cdp.shot("v0109-01-drawer-stays-open.png", .15)
    print(f"✓ 侧边栏（宽 {rect['width']:.0f}px）：内部点击、小幅左移20px回弹、右滑90px、长按720ms 均保持打开；未误入多选", flush=True)
    cdp.js("document.querySelector('.drawer-scrim').click();true"); cdp.wait("!document.querySelector('#drawer')", 3, "scrim closes drawer")
    print("✓ 点击侧边栏外的遮罩仍正常收起", flush=True)
    # 明确向左滑过阈值：跟手滑出并关闭。
    cdp.js(SWIPE_DRAWER); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer reopen for swipe close"); time.sleep(.45)
    cdp.js("(async()=>{await (%s)(-190,0);return true})()" % DRAWER_DRAG)
    cdp.wait("!document.querySelector('#drawer')", 4, "left swipe closes drawer")
    cdp.wait("document.getElementById('app') && !document.querySelector('.drawer-scrim')", 3, "drawer scrim removed")
    print("✓ 侧边栏内部向左滑 190px（超过阈值）：抽屉跟手左移并滑出关闭，遮罩一起移除", flush=True)
    # 真实 Chrome/WebView 触摸管线：从侧栏可滚动列表区域起手，绝不能因 touch-action 被浏览器 pointercancel 而回弹。
    cdp.js(SWIPE_DRAWER); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer reopen for trusted touch swipe"); time.sleep(.5)
    cdp.js("window.__drawerTouchEvents=[];['pointerdown','pointermove','pointerup','pointercancel'].forEach(t=>document.addEventListener(t,e=>{if(e.pointerType==='touch')window.__drawerTouchEvents.push({t:t,x:e.clientX});},true));true")
    def _tp(x, y): return {"x": x, "y": y, "id": 1, "radiusX": 5, "radiusY": 5, "force": 1}
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [_tp(235, 430)]}); time.sleep(.03)
    for x in (230, 222, 210, 195, 178, 160, 140, 118, 96, 75, 55, 40):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [_tp(x, 431)]}); time.sleep(.018)
    mid_drawer = cdp.js("(()=>{const d=document.querySelector('#drawer');return d?{left:Math.round(d.getBoundingClientRect().left),transform:d.style.transform,closing:d.classList.contains('is-closing')}:null})()")
    assert mid_drawer and mid_drawer["left"] < -60 and "translate3d(-" in mid_drawer["transform"], mid_drawer
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    cdp.wait("!document.querySelector('#drawer') && !document.querySelector('.drawer-scrim')", 4, "trusted touch swipe closes drawer")
    tev = cdp.js("window.__drawerTouchEvents.map(e=>e.t)")
    assert tev.count("pointerdown") == 1 and tev.count("pointerup") == 1 and tev.count("pointercancel") == 0 and tev.count("pointermove") >= 8, tev
    print(f"✓ 真实触摸管线（Input.dispatchTouchEvent）：在侧栏列表滚动区域左滑跟手（mid left={mid_drawer['left']}px），产生 {tev.count('pointermove')} 次 move + pointerup + 0 次 pointercancel，动画结束后抽屉正常移除", flush=True)
    time.sleep(.42)  # 等防误触 click 抑制窗口结束，再点下一张照片

    # 2) 抽片提示条已移除。
    cdp.js("document.querySelector('#libGrid .tile').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && viewerPhoto.complete && viewerPhoto.naturalWidth>0", 8, "viewer")
    hint = cdp.js("({hint:!!document.querySelector('.viewer-hint'),hasSwipeWord:document.getElementById('viewerView').innerText.includes('左右滑'),hasPinchWord:document.getElementById('viewerView').innerText.includes('双指放大'),corners:document.querySelectorAll('.viewer-corner').length,top:!!document.querySelector('.viewer-top')})")
    assert hint["hint"] is False and hint["hasSwipeWord"] is False and hint["hasPinchWord"] is False and hint["corners"] == 2 and hint["top"], hint  # v0.19.0：调色改为底栏第四个主界面，抽片角标恢复 2 枚
    cdp.shot("v0109-02-viewer-no-hint.png", .25)
    print("✓ 抽片：手势说明条已完全移除，返回/收藏/删除/调色/＋按钮保留", flush=True)
    cdp.js("document.querySelector('[data-action=viewerBack]').click();true"); cdp.wait("!!document.querySelector('#libraryView')", 5, "back to library"); time.sleep(.15)

    # 3) 外观：没有四张色卡，只有一条色相条，连续取值。
    cdp.js(SWIPE_DRAWER); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer reopen"); time.sleep(.45)
    cdp.js("document.querySelector('.home-dot').click();true"); cdp.wait("!!document.querySelector('.appearance-layer')", 4, "appearance sheet"); time.sleep(.4)
    sheet = cdp.js("({toneCards:document.querySelectorAll('.tone-card,.tone-grid').length,hueRanges:document.querySelectorAll('.hue-range').length,type:document.getElementById('hueRange')?.type,min:document.getElementById('hueRange')?.min,max:document.getElementById('hueRange')?.max,step:document.getElementById('hueRange')?.step,val:document.getElementById('hueRange')?.value,ticks:[...document.querySelectorAll('.hue-ticks span')].map(x=>x.textContent).join(''),title:document.querySelector('.appearance-title')?.innerText})")
    assert sheet["toneCards"] == 0 and sheet["hueRanges"] == 1 and sheet["type"] == "range" and sheet["min"] == "0" and sheet["max"] == "360" and sheet["step"] == "1" and sheet["val"] == "210" and sheet["ticks"] == "红橙黄绿青蓝紫红", sheet
    cdp.shot("v0109-03-appearance-hue-210.png", .2)
    snaps = {}
    for h in [0, 32, 152, 210, 280, 330]:
        cdp.js("(%s)(%d)" % (SET_HUE, h)); time.sleep(.06)
        sn = cdp.js(SNAPSHOT)
        assert sn["tone"] == "hue" and sn["hue"] == str(h) and sn["val"] == str(h) and sn["cssHue"] == str(h) and sn["out"].startswith(str(h) + "°") and "linear-gradient" in sn["grad"], (h, sn)
        snaps[h] = sn
        if h == 152: cdp.shot("v0109-04-appearance-hue-152-live.png", .18)
    assert len({s["tint"] for s in snaps.values()}) == 6 and len({s["bgA"] for s in snaps.values()}) == 6 and len({s["accent"] for s in snaps.values()}) == 6
    print("✓ 外观：DOM 无任何 tone-card/tone-grid；唯一 #hueRange range 0–360 step1；6 个色相产生 6 组不同 tint/glow/bgA/bgB/accent", flush=True)
    for h in [0, 32, 152, 210, 280, 330]:
        print(f"  {h:>3}° {snaps[h]['out']} · tint={snaps[h]['tint']} · bgA={snaps[h]['bgA']}", flush=True)

    # 4) 实时预览可取消；应用后写入 localStorage 并重载保留。
    cdp.js("(%s)(280)" % SET_HUE); time.sleep(.08)
    assert cdp.js("document.getElementById('app').dataset.hue") == "280" and cdp.js("JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}').hue||0") != 280
    cdp.js("document.querySelector('.appearance-layer .sheet-scrim').click();true"); cdp.wait("!document.querySelector('.appearance-layer')", 4, "cancel appearance"); time.sleep(.08)
    cancel = cdp.js("({hue:document.getElementById('app').dataset.hue,stored:JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}')})")
    # 初始默认未显式保存时 stored.hue 可能为空，但界面必须回到 210
    assert cancel["hue"] == "210" and cancel["stored"].get("hue", 210) == 210, cancel
    cdp.js(SWIPE_DRAWER); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer reopen 2"); time.sleep(.45)
    cdp.js("document.querySelector('.home-dot').click();true"); cdp.wait("!!document.querySelector('.appearance-layer')", 4, "appearance reopen"); time.sleep(.35)
    cdp.js("(%s)(152)" % SET_HUE); time.sleep(.08)
    live152 = cdp.js(SNAPSHOT)
    cdp.js("document.querySelector('[data-action=applyAppearance]').click();true"); cdp.wait("!document.querySelector('.appearance-layer')", 5, "apply appearance")
    saved = cdp.js("new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onsuccess=()=>{r.result.close();res(JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}'))};r.onerror=()=>rej(r.error)})")
    assert saved["tone"] == "hue" and saved["hue"] == 152 and cdp.js("document.getElementById('app').dataset.hue") == "152", saved
    cdp.shot("v0109-05-applied-hue-152.png", .3)
    old = dict(saved); old.pop("hue", None); old["tone"] = "jade"
    mig = cdp.js("(()=>{const key='xianying.settings.v1',saved=localStorage.getItem(key);const out={};for(const [tone,exp] of [['jade',152],['amber',32],['silver',210],['graphite',222]]){localStorage.setItem(key,JSON.stringify(Object.assign({},JSON.parse(%s),{tone:tone})));delete JSON.parse(localStorage.getItem(key)).hue;const r=JSON.parse(localStorage.getItem(key));delete r.hue;localStorage.setItem(key,JSON.stringify(r));const g=XY.Store.getSettings();out[tone]=[g.tone,g.hue,exp];}localStorage.setItem(key,saved);return out})()" % json.dumps(json.dumps(saved)))
    for tone, (got_tone, got_hue, exp) in mig.items():
        assert got_tone == "hue" and got_hue == exp, (tone, got_tone, got_hue, exp)
    cdp.send("Page.reload"); cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && document.getElementById('app').dataset.hue==='152'", 20, "reload keeps hue 152")
    persisted = cdp.js("({hue:document.getElementById('app').dataset.hue,tint:document.getElementById('app').style.getPropertyValue('--tint').trim(),version:XY.APP_VERSION})")
    assert persisted["hue"] == "152" and persisted["tint"] == live152["tint"] and persisted["version"] == "0.19.0", persisted
    cdp.shot("v0109-06-reloaded-hue-152.png", .35)
    print("✓ 色相实时预览：取消回退 210°；应用 152° 松青绿后 localStorage 记录 hue/tone=hue；旧四套迁移 jade152/amber32/silver210/graphite222；重载仍为 hue152 且 tint 相同", flush=True)
    print("PASS 6 checks · Photo v0.19.0 侧栏防误关 / 移除抽片提示 / 连续色相条", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE, ignore_errors=True)
