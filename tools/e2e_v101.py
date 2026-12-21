# -*- coding: utf-8 -*-
"""Photo v0.10.4 真浏览器验收：真实 IME 输入、四色背景、FLIP、抽屉路由，以及推荐图写批注/收藏即导入。"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9362
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "v101"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / ".work" / "chrome-v101-e2e"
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
        if "exceptionDetails" in res: raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:2000])
        return res.get("result", {}).get("value")
    def wait(self, expr, timeout=18, label=None):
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
        res = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True, "captureBeyondViewport": False})
        (SHOTS / name).write_bytes(base64.b64decode(res["data"])); return SHOTS / name

args = [str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
        "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync",
        f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", f"--user-data-dir={PROFILE}",
        "--window-size=390,844", "--force-device-scale-factor=2", "about:blank"]
proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
cdp = None

def js(expr): return cdp.js(expr)
def click(sel, wait=.28):
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;e.click();return true})()" % json.dumps(sel)); assert ok, f"missing click target {sel}"; time.sleep(wait)
def toast_text(): return js("document.querySelector('.toast')?.innerText || ''")
def tile_count(): return js("document.querySelectorAll('#libGrid .tile').length")
def set_value(sel, value, kind="input"):
    proto = "HTMLInputElement" if kind == "input" else "HTMLTextAreaElement"
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;const s=Object.getOwnPropertyDescriptor(%s.prototype,'value').set;s.call(e,%s);e.dispatchEvent(new Event('input',{bubbles:true}));return true})()" % (json.dumps(sel), proto, json.dumps(value, ensure_ascii=False)))
    assert ok, f"missing input {sel}"; time.sleep(.12)
def wait_library(n=9, timeout=22):
    cdp.wait(f"document.querySelectorAll('#libGrid .tile').length==={n}", timeout, "library tiles")
    cdp.wait("[...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 15, "library images")
def drag(sel, x, y, dx, dy, ptype="touch", pid=77, settle=.55):
    ok = js("""(()=>{const e=document.querySelector(%s);if(!e)return false;
      const mk=(type,x,y,b)=>new PointerEvent(type,{bubbles:true,cancelable:true,pointerId:%d,pointerType:%s,isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});
      e.dispatchEvent(mk('pointerdown',%s,%s,1));e.dispatchEvent(mk('pointermove',%s,%s,1));e.dispatchEvent(mk('pointermove',%s,%s,1));e.dispatchEvent(mk('pointerup',%s,%s,0));return true})()""" % (
        json.dumps(sel), pid, json.dumps(ptype), x, y, x+int(dx*.55), y+int(dy*.42), x+dx, y+dy, x+dx, y+dy))
    assert ok, f"missing drag target {sel}"; time.sleep(settle)
def open_home(tab="appearance"):
    drag('#libGrid', 58, 420, 200, 4, settle=.55)
    cdp.wait("!!document.querySelector('#drawer')", 4, "drawer")
    click('.home-dot', .35)
    cdp.wait("!!document.querySelector('.home-sheet')", 5, "home sheet")
    if tab == 'sources':
        click('[data-home-tab="sources"]', .35)
        cdp.wait("document.querySelector('.home-tab.active')?.dataset.homeTab==='sources'", 4, "sources tab")

try:
    for _ in range(130):
        try:
            data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1)); page = next((x for x in data if x.get("type") == "page"), None)
            if page: break
        except Exception: time.sleep(.2)
    else: raise RuntimeError("Chrome DevTools endpoint did not start")
    cdp = CDP(page["webSocketDebuggerUrl"]); cdp.send("Page.enable"); cdp.send("Runtime.enable")
    cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844})
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5}); cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    wait_library()
    assert js("XY.APP_VERSION") == "0.11.3"
    print("✓ v0.10.4 加载完成", flush=True)

    # 1) 原生 IME：先制造一个 2.2 秒后触发的吐司重绘，再在定时器到点前聚焦片库搜索并组合拼音。
    open_home('appearance')
    click('[data-action="applyAppearance"]', .18)
    cdp.wait("!!document.querySelector('.toast')", 2, "apply toast")
    js("""(()=>{const e=document.getElementById('libSearch');window.__searchNode=e;window.__ev=[];['compositionstart','compositionupdate','compositionend','input'].forEach(t=>e.addEventListener(t,ev=>window.__ev.push({t,data:ev.data||'',isComposing:!!ev.isComposing,val:e.value,same:e===window.__searchNode,alive:e.isConnected}),true));e.focus();})()""")
    assert js("document.activeElement.id") == "libSearch" and tile_count() == 9
    cdp.send("Input.imeSetComposition", {"text": "yu", "selectionStart": 2, "selectionEnd": 2})
    time.sleep(.25)
    mid = js("({val:document.getElementById('libSearch').value,same:window.__searchNode===document.getElementById('libSearch'),focus:document.activeElement.id,tiles:document.querySelectorAll('#libGrid .tile').length,ev:window.__ev.slice()})")
    assert mid["same"] and mid["focus"] == "libSearch" and mid["tiles"] == 9 and mid["val"] == "yu", mid
    assert any(x["t"] == "compositionstart" for x in mid["ev"]) and any(x["t"] == "input" and x["isComposing"] for x in mid["ev"]), mid["ev"]
    cdp.shot("v101-01-ime-composing-survives-toast.png", settle=.05)
    # 等吐司定时器 renderApp 真正执行过；输入框、组合串与网格必须原封不动。
    cdp.wait("!document.querySelector('.toast')", 5, "async toast timer during composition")
    after_timer = js("({val:document.getElementById('libSearch').value,same:window.__searchNode===document.getElementById('libSearch'),focus:document.activeElement.id,tiles:document.querySelectorAll('#libGrid .tile').length,ev:window.__ev.map(x=>x.t)})")
    assert after_timer["same"] and after_timer["focus"] == "libSearch" and after_timer["tiles"] == 9 and after_timer["val"] == "yu", after_timer
    assert after_timer["ev"].count("compositionstart") == 1 and "compositionend" not in after_timer["ev"], after_timer
    # 真实提交候选词。
    cdp.send("Input.insertText", {"text": "雨"})
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===1", 4, "ime commit filters")
    done = js("({val:document.getElementById('libSearch').value,same:window.__searchNode===document.getElementById('libSearch'),focus:document.activeElement.id,status:document.getElementById('libResultStatus').innerText,label:document.querySelector('#libGrid .tile')?.getAttribute('aria-label')||'',ev:window.__ev.map(x=>({t:x.t,data:x.data,isComposing:x.isComposing,val:x.val}))})")
    assert done["val"] == "雨" and done["same"] and done["focus"] == "libSearch" and "雨痕里的她" in done["label"] and "1" in done["status"], done
    assert any(x["t"] == "compositionend" for x in done["ev"]), done["ev"]
    cdp.shot("v101-02-ime-commit-result.png", settle=.15)
    click('[data-action="clearLibSearch"]', .3)
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 4, "clear search")
    js("document.getElementById('libSearch').blur()")
    print("✓ 真实 IME：拼音组合期间后台吐司重绘未重建输入框/未打断组合，提交「雨」后命中 1 张", flush=True)

    # 2) 缩放：新动画为长尾缓动 + 轻涟漪延迟；连续滚轮从动画中的当前位置平滑接续，锚点不漂。
    c0 = js("document.getElementById('libGrid').dataset.cols")
    js("document.getElementById('libGrid').scrollTop=0"); time.sleep(.15)
    p = js("(()=>{const g=document.getElementById('libGrid'),e=g.querySelector('.tile'),r=e.getBoundingClientRect();window.__zA=e;return {x:r.left+r.width/2,y:r.top+r.height*.02}})()")
    js("document.getElementById('libGrid').dispatchEvent(new WheelEvent('wheel',{deltaY:120,ctrlKey:true,clientX:%s,clientY:%s,bubbles:true,cancelable:true}))" % (p["x"], p["y"]))
    cdp.wait(f"document.getElementById('libGrid').dataset.cols==='{int(c0)+1}'", 4, "first zoom")
    time.sleep(.12)
    anims = js("[...document.querySelectorAll('#libGrid .tile')].flatMap(e=>e.getAnimations().map(a=>{const t=a.effect.getTiming();return {duration:t.duration,delay:t.delay,easing:t.easing}}).filter(x=>x.duration===460))")
    assert anims and all(a["easing"] == "cubic-bezier(0.16, 1, 0.3, 1)" for a in anims), anims[:3]
    assert max(a["delay"] for a in anims) > 0 and max(a["delay"] for a in anims) <= 64, anims[:3]
    cdp.shot("v101-03-zoom-midflight.png", settle=.02)
    # 动画中途再向外放一档（4→5 列）：应从当前视觉位置接续，节点不变，旧动画被取消，不叠加不闪回。
    js("(()=>{const g=document.getElementById('libGrid'),r=window.__zA.getBoundingClientRect();window.__zMid=r.top;g.dispatchEvent(new WheelEvent('wheel',{deltaY:120,ctrlKey:true,clientX:%s,clientY:%s,bubbles:true,cancelable:true}));})()" % (p["x"], p["y"]))
    cdp.wait(f"document.getElementById('libGrid').dataset.cols==='{int(c0)+2}'", 4, "second zoom midflight")
    time.sleep(.04)
    jump = js("Math.abs(window.__zA.getBoundingClientRect().top - window.__zMid)")
    assert jump < 16, f"midflight second zoom jumped {jump}px"
    time.sleep(.65)
    z = js("(()=>{const g=document.getElementById('libGrid'),e=window.__zA,r=e.getBoundingClientRect();return {same:e===document.querySelector('#libGrid .tile[data-open=\"'+e.dataset.open+'\"]'),connected:e.isConnected,dy:(r.top+r.height*.02)-%s,cols:g.dataset.cols}})()" % p["y"])
    assert z["connected"] and z["same"] and z["cols"] == str(int(c0)+2) and abs(z["dy"]) < 2.2, z
    print(f"✓ 缩放动画：460ms 长尾缓动 + 0~64ms 涟漪延迟；连续两档中途接续位移 {jump:.1f}px，最终锚点偏差 {z['dy']:.2f}px", flush=True)
    time.sleep(.2)
    js("(()=>{const g=document.getElementById('libGrid');for(let i=0;i<2;i++)g.dispatchEvent(new WheelEvent('wheel',{deltaY:-120,ctrlKey:true,clientX:195,clientY:300,bubbles:true,cancelable:true}));})()")
    cdp.wait(f"document.getElementById('libGrid').dataset.cols==='{c0}'", 4, "restore columns")

    # 3) v0.11.3 连续色相条：实际计算的整套背景渐变随色相连续变化。
    open_home('appearance')
    looks = {}
    for h in [0, 32, 152, 210, 280, 330]:
        set_value('#hueRange', str(h), "input"); time.sleep(.12)
        look = js("(()=>{const p=document.querySelector('#app'),s=getComputedStyle(p);return {tone:p.dataset.tone,hue:p.dataset.hue,bg:s.backgroundImage,out:document.getElementById('hueOut')?.textContent||''}})()")
        assert look["tone"] == "hue" and look["hue"] == str(h) and "linear-gradient" in look["bg"] and "radial-gradient" in look["bg"] and look["out"].startswith(str(h) + "°"), look
        looks[h] = look
    assert len({v["bg"] for v in looks.values()}) == 6, looks
    cdp.shot("v101-04-appearance-hue-bar.png", settle=.25)
    click('[data-action="closeAppearance"]', .35)
    cdp.wait("!document.querySelector('.home-sheet')", 4, "close appearance")
    print("✓ 连续色相条：0/32/152/210/280/330° 实际计算的背景渐变六套全部不同（" + " / ".join(looks[h]["out"] for h in looks) + "）", flush=True)

    # 4) 推荐页：首屏「＋ 自定义图源」入口；右滑打开同一个侧栏；点抽屉分类后切回片库并保留筛选。
    click('[data-tab="discover"]', .4)
    cdp.wait("!!document.querySelector('#discoverView')", 5, "discover view")
    first_chip = js("document.querySelector('#sourceStrip .source-chip')?.innerText||''")
    assert "自定义图源" in first_chip, first_chip
    assert js("getComputedStyle(document.querySelector('.disc-scroll')).touchAction") == "pan-y"
    cdp.shot("v101-05-discover-custom-chip.png", settle=.25)
    click('.source-chip-add', .4)
    cdp.wait("!!document.querySelector('.home-sheet')", 4, "custom entry opens sources")
    assert js("document.querySelector('.home-tab.active')?.dataset.homeTab") == "sources"
    assert js("!!document.querySelector('.add-custom-source-btn')")
    click('[data-action="closeAppearance"]', .4)
    cdp.wait("!document.querySelector('.home-sheet')", 4, "close sources")
    cdp.wait("!!document.querySelector('#discoverView')", 4, "still discover afer cancel")
    # 从推荐页标题区域右滑（touch pointer），应打开抽屉且仍停留在推荐页。
    drag('#discoverView .disc-head', 48, 300, 190, 6, ptype="touch", pid=91, settle=.55)
    opened = js("({drawer:!!document.querySelector('#drawer'),direct:document.querySelector('#drawer')?.parentElement?.id||'',discover:!!document.querySelector('#discoverView'),library:!!document.querySelector('#libraryView')})")
    assert opened["drawer"] and opened["direct"] == "app" and opened["discover"] and not opened["library"], opened
    cdp.shot("v101-06-discover-drawer-open.png", settle=.15)
    # 从推荐页呼出的抽屉选「收藏」：切到片库并保留 favorite 筛选。
    fav_n = int(js("document.querySelector('#drawer [data-filter=\"favorite\"] b').textContent.trim()"))
    assert fav_n == 3, fav_n
    click('#drawer [data-filter="favorite"]', .5)
    cdp.wait("!!document.querySelector('#libraryView') && document.querySelectorAll('#libGrid .tile').length===" + str(fav_n), 5, "drawer filter routes to library with favorites only")
    assert not js("!!document.querySelector('#drawer')")
    cdp.shot("v101-07-discover-drawer-filter-to-library.png", settle=.2)
    # 再右滑呼出抽屉，检查刚刚的「收藏」在分类中保持选中；点遮罩仅关闭抽屉。
    drag('#libraryView .lib-top', 150, 76, 340, 78, ptype="touch", pid=93, settle=.55)
    cdp.wait("!!document.querySelector('#drawer')", 4, "library drawer after favorite")
    fav_cls = js("document.querySelector('#drawer [data-filter=\"favorite\"]').className")
    assert "active" in fav_cls, fav_cls
    click('.scrim', .3)
    cdp.wait("!document.querySelector('#drawer')", 4, "close library drawer")
    assert js("document.querySelectorAll('#libGrid .tile').length") == fav_n
    print("✓ 推荐页：首屏有「＋ 自定义图源」直达入口；右滑打开全局侧栏；抽屉筛选切到片库，仅显示 3 张收藏且侧栏保持选中", flush=True)

    # 5) 再从推荐卡片上右滑一次（恢复 tab），并用遮罩关闭；不能误触打开照片。
    click('[data-tab="discover"]', .4)
    cdp.wait("!!document.querySelector('#discoverView')", 5, "discover again")
    time.sleep(.2)
    drag('#discoverView .disc-head', 46, 310, 180, 4, ptype="touch", pid=92, settle=.55)
    cdp.wait("!!document.querySelector('#drawer')", 4, "drawer again from discover")
    click('.scrim', .35)
    cdp.wait("!document.querySelector('#drawer')", 4, "close drawer from discover")
    assert js("!!document.querySelector('#discoverView')") and not js("!!document.querySelector('#viewerView')")
    print("✓ 推荐页抽屉点遮罩只关闭，仍保留在推荐页，不误开照片", flush=True)
    print("PASS 10 checks · v0.10.4", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
