# -*- coding: utf-8 -*-
"""显影 v0.10 真浏览器验收：四款外观、片单原位搜索、双指/滚轮缩放锚点、自定义推荐图源。"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9361
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
FIXTURE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/tests/fixtures/custom_gallery.html?q={query}"
SHOTS = ROOT / "screenshots" / "v10"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / ".work" / "chrome-v10-e2e"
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
            time.sleep(.14)
        raise RuntimeError(f"wait timeout [{label or expr}] last={last!r}")
    def shot(self, name, settle=.32, wait_toast=True):
        if wait_toast:
            try: self.wait("!document.querySelector('.toast')", 7)
            except RuntimeError: pass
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
def click(sel, wait=.25):
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;e.click();return true})()" % json.dumps(sel)); assert ok, f"missing click target {sel}"; time.sleep(wait)
def set_value(sel, value, kind="input"):
    proto = "HTMLInputElement" if kind == "input" else "HTMLTextAreaElement"
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;const s=Object.getOwnPropertyDescriptor(%s.prototype,'value').set;s.call(e,%s);e.dispatchEvent(new Event('input',{bubbles:true}));return true})()" % (json.dumps(sel), proto, json.dumps(value, ensure_ascii=False)))
    assert ok, f"missing input {sel}"; time.sleep(.16)
def drag(sel, x, y, dx, dy, ptype="mouse", pid=77, settle=.55):
    ok = js("""(()=>{const e=document.querySelector(%s);if(!e)return false;
      const mk=(type,x,y,b)=>new PointerEvent(type,{bubbles:true,cancelable:true,pointerId:%d,pointerType:%s,isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});
      e.dispatchEvent(mk('pointerdown',%s,%s,1));e.dispatchEvent(mk('pointermove',%s,%s,1));e.dispatchEvent(mk('pointermove',%s,%s,1));e.dispatchEvent(mk('pointerup',%s,%s,0));return true})()""" % (
        json.dumps(sel), pid, json.dumps(ptype), x, y, x+int(dx*.55), y+int(dy*.42), x+dx, y+dy, x+dx, y+dy))
    assert ok, f"missing drag target {sel}"; time.sleep(settle)
def toast_text(): return js("document.querySelector('.toast')?.innerText || ''")
def settings(): return js("JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}')")
def tile_count(): return js("document.querySelectorAll('#libGrid .tile').length")
def wait_library(n=9, timeout=22):
    cdp.wait(f"document.querySelectorAll('#libGrid .tile').length==={n}", timeout, "library tiles")
    cdp.wait("[...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 15, "library images")
def open_home(tab="appearance"):
    drag('#libGrid', 58, 420, 200, 4, settle=.55)
    cdp.wait("!!document.querySelector('#drawer')", 4, "drawer")
    click('.home-dot', .35)
    cdp.wait("!!document.querySelector('.home-sheet')", 5, "home sheet")
    if tab == 'sources':
        click('[data-home-tab="sources"]', .35)
        cdp.wait("document.querySelector('.home-tab.active')?.dataset.homeTab==='sources'", 4, "sources tab")
        addRect = js("(()=>{const e=document.querySelector('.add-custom-source-btn'),r=e.getBoundingClientRect();return {top:r.top,bottom:r.bottom}})()")
        assert addRect["top"] >= 0 and addRect["bottom"] <= 844, f"自定义图源添加入口应在首屏可见：{addRect}"

try:
    passed = []
    for _ in range(130):
        try:
            data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1)); page = next((x for x in data if x.get("type") == "page"), None)
            if page: break
        except Exception: time.sleep(.2)
    else: raise RuntimeError("Chrome DevTools endpoint did not start")
    cdp = CDP(page["webSocketDebuggerUrl"]); cdp.send("Page.enable"); cdp.send("Runtime.enable")
    cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844})
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5}); cdp.send("Page.navigate", {"url": BASE})
    wait_library()
    cfg = js("({v:XY.APP_VERSION,hue:document.querySelector('#app').dataset.hue,tone:document.querySelector('#app').dataset.tone})")
    assert cfg["v"] == "0.20.0" and cfg["tone"] == "hue" and cfg["hue"] == "210", cfg
    assert js("getComputedStyle(document.querySelector('.lib-top .clear-btn')).display") == "none", "未搜索时清空按钮不应占位"
    print("✓ v0.20.0 加载完成：默认月白蓝 hue=210，连续色相条取代固定四套外观", flush=True)
    cdp.shot("v10-01-library-hue210.png")

    # 1) 片单搜索：中文输入法组合期间不重建；提交/清除保持同一输入节点与焦点。
    js("(()=>{const e=document.getElementById('libSearch');window.__searchNode=e;e.focus();e.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true,data:''}));})()")
    set_value('#libSearch', '雨')
    time.sleep(.18); assert tile_count() == 9, "composition 中不应过滤"
    js("document.getElementById('libSearch').dispatchEvent(new CompositionEvent('compositionend',{bubbles:true,data:'雨'}))")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===1", 4, "search 1 tile")
    s1 = js("({same:window.__searchNode===document.getElementById('libSearch'),focus:document.activeElement.id,text:document.querySelector('#libGrid .tile')?.getAttribute('aria-label')||'',status:document.getElementById('libResultStatus').innerText,clearHidden:document.querySelector('[data-action=\"clearLibSearch\"]').hidden,clearDisplay:getComputedStyle(document.querySelector('[data-action=\"clearLibSearch\"]')).display,swapped:document.getElementById('libGrid').classList.contains('lib-swapped')})")
    assert s1["same"] and s1["focus"] == "libSearch" and "雨痕里的她" in s1["text"] and "1" in s1["status"] and not s1["clearHidden"] and s1["clearDisplay"] != "none", s1
    cdp.shot("v10-02-search-hit.png", wait_toast=False)
    print(f"✓ 片单搜索：中文组合输入结束后命中 {s1['text'].splitlines()[0]}，输入节点与焦点保留，结果计数「{s1['status']}」", flush=True)
    set_value('#libSearch', '绝不存在的关键词xyz')
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===0", 4, "search zero")
    zero = js("({empty:document.querySelector('.lib-empty')?.innerText||'',same:window.__searchNode===document.getElementById('libSearch'),clear:!document.querySelector('[data-action=\"clearLibSearch\"]').hidden})")
    assert "找到" in zero["empty"] or "搜" in zero["empty"] or "没有" in zero["empty"], zero
    cdp.shot("v10-03-search-empty.png", wait_toast=False)
    click('[data-action="clearLibSearch"]', .35)
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 4, "search clear")
    sc = js("({val:document.getElementById('libSearch').value,same:window.__searchNode===document.getElementById('libSearch'),focus:document.activeElement.id,hidden:document.querySelector('[data-action=\"clearLibSearch\"]').hidden,display:getComputedStyle(document.querySelector('[data-action=\"clearLibSearch\"]')).display})")
    assert sc["val"] == "" and sc["same"] and sc["focus"] == "libSearch" and sc["hidden"] and sc["display"] == "none", sc
    js("document.getElementById('libSearch').blur()")
    print("✓ 搜索无结果有专属空态；清除后恢复 9 张并保留输入框节点", flush=True)

    # 2) 片单缩放：FLIP 不重建缩略图节点，锚点缩略图留在手指/指针所在处。
    c0 = js("document.getElementById('libGrid').dataset.cols")
    js("document.getElementById('libGrid').scrollTop=0")
    time.sleep(.12)
    picked = js("""(()=>{const g=document.getElementById('libGrid'),e=g.querySelector('.tile'),r=e.getBoundingClientRect();window.__zAnchor=e;return {x:r.left+r.width/2,y:r.top+r.height*.02,id:e.dataset.open||'',top:g.scrollTop}})()""")
    assert picked and 82 < picked["y"] < 650, picked
    js("document.getElementById('libGrid').dispatchEvent(new WheelEvent('wheel',{deltaY:-120,ctrlKey:true,clientX:%s,clientY:%s,bubbles:true,cancelable:true}))" % (picked["x"], picked["y"]))
    cdp.wait(f"document.getElementById('libGrid').dataset.cols==='{int(c0)-1}'", 4, "zoom in cols")
    time.sleep(.5)
    zin = js("(()=>{const e=window.__zAnchor,r=e.getBoundingClientRect();return {same:e===document.querySelector('#libGrid .tile[data-open=\"'+e.dataset.open+'\"]'),connected:e.isConnected,dx:Math.round(((r.left+r.width/2)-%s)*10)/10,dy:Math.round(((r.top+r.height*.02)-%s)*10)/10,cols:document.getElementById('libGrid').dataset.cols,top:document.getElementById('libGrid').scrollTop}})()" % (picked["x"], picked["y"]))
    assert zin["connected"] and zin["same"] and zin["cols"] == str(int(c0)-1) and abs(zin["dy"]) < 2, (picked, zin)
    # 在放大后的网格里再选一个视口中心附近的图，向上滚回 3 列。
    time.sleep(.12)
    p2 = js("""(()=>{const g=document.getElementById('libGrid'),e=g.querySelector('.tile'),r=e.getBoundingClientRect();window.__zAnchor2=e;return {x:r.left+r.width/2,y:r.top+r.height*.02}})()""")
    js("document.getElementById('libGrid').dispatchEvent(new WheelEvent('wheel',{deltaY:120,ctrlKey:true,clientX:%s,clientY:%s,bubbles:true,cancelable:true}))" % (p2["x"], p2["y"]))
    cdp.wait(f"document.getElementById('libGrid').dataset.cols==='{c0}'", 4, "zoom out cols")
    time.sleep(.5)
    zout = js("(()=>{const e=window.__zAnchor2,r=e.getBoundingClientRect();return {connected:e.isConnected,dx:Math.round(((r.left+r.width/2)-%s)*10)/10,dy:Math.round(((r.top+r.height*.02)-%s)*10)/10,cols:document.getElementById('libGrid').dataset.cols}})()" % (p2["x"], p2["y"]))
    if not (zout["connected"] and zout["cols"] == c0 and abs(zout["dy"]) < 2):
        print("DEBUG zout", p2, zout, js("(()=>{const g=document.getElementById('libGrid'),gr=g.getBoundingClientRect(),e=window.__zAnchor2,r=e.getBoundingClientRect(),s=getComputedStyle(e);return {id:e.dataset.open,idx:[...g.children].indexOf(e),scrollTop:g.scrollTop,scrollHeight:g.scrollHeight,clientHeight:g.clientHeight,gr:{top:gr.top,left:gr.left},rect:{top:r.top,left:r.left,width:r.width,height:r.height},transform:s.transform,animations:e.getAnimations().map(a=>({state:a.playState,time:a.currentTime}))}})()"), flush=True)
    assert zout["connected"] and zout["cols"] == c0 and abs(zout["dy"]) < 2, (p2, zout)
    print(f"✓ 滚轮/双指缩放锚点：{c0}→{int(c0)-1} 列纵向锚点偏差 {zin['dy']}px，缩回 {c0} 列偏差 {zout['dy']}px，缩略图节点未重建", flush=True)
    js("document.getElementById('libGrid').scrollTop=0")

    # 3) v0.20.0 连续色相条：无固定色卡，拖动/输入任意色相实时改变整套暗房；应用后持久化。
    open_home('appearance')
    assert js("document.querySelectorAll('.tone-card,.tone-grid').length") == 0
    assert js("document.getElementById('hueRange').type==='range' && document.getElementById('hueRange').min==='0' && document.getElementById('hueRange').max==='360' && document.getElementById('hueRange').step==='1'"), "hue range 0..360"
    cdp.shot("v10-04-appearance-hue-bar.png", wait_toast=False)
    js("window.__hueSheet=document.querySelector('.home-sheet')")
    looks = {}
    for h in [0, 32, 152, 210, 280, 330]:
        set_value('#hueRange', str(h), "input"); time.sleep(.08)
        look = js("""(()=>{const p=document.querySelector('#app'),s=getComputedStyle(p),t=s.getPropertyValue('--tint').trim(),c=s.getPropertyValue('--accent').trim();return {tone:p.dataset.tone,hue:p.dataset.hue,val:document.getElementById('hueRange').value,out:document.getElementById('hueOut').textContent,bg1:s.getPropertyValue('--bg1').trim(),bg2:s.getPropertyValue('--bg2').trim(),tint:t,accent:c,bg:s.backgroundImage,same:window.__hueSheet===document.querySelector('.home-sheet')}})()""")
        # 后台推荐结果可能在拖动期间恰好返回并触发整页重绘；这里验证色相实时生效且外观弹层仍打开，不把旧 DOM 引用当必条件。
        assert look["tone"] == "hue" and look["hue"] == str(h) and look["val"] == str(h) and look["out"].startswith(str(h) + "°") and js("!!document.querySelector('.home-sheet')"), look
        assert "linear-gradient" in look["bg"] and "radial-gradient" in look["bg"], look
        looks[h] = look
        if h in (0, 32, 152, 280): cdp.shot("v10-hue-%s-preview.png" % h, settle=.22, wait_toast=False)
    assert len({(v["bg1"], v["bg2"], v["tint"], v["accent"]) for v in looks.values()}) == 6, looks
    print("✓ 连续色相条实时预览：0/32/152/210/280/330° 六组背景、面光、玻璃色调、强调色全部不同，外观弹层保持打开", flush=True)
    for i, h in enumerate([152, 330]):
        if js("document.querySelector('#app').dataset.hue") != str(h):
            set_value('#hueRange', str(h), "input"); time.sleep(.25)
        assert js("document.querySelector('#app').dataset.hue") == str(h)
        click('[data-action="applyAppearance"]', .35)
        cdp.wait("!document.querySelector('.home-sheet')", 4, "hue applied")
        st = settings(); assert st.get("tone") == "hue" and st.get("hue") == h and js("document.querySelector('#app').dataset.hue") == str(h), (h, st.get("hue"))
        cdp.wait("!document.querySelector('.toast')", 6)
        time.sleep(.22)
        cdp.shot("v10-05-library-hue-%s.png" % h, settle=.25)
        if i == 0: open_home('appearance')
    cdp.send("Page.reload", {"ignoreCache": True})
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 22, "reload hue330 library")
    assert js("document.querySelector('#app').dataset.hue") == "330" and settings().get("hue") == 330 and settings().get("tone") == "hue"
    print("✓ 松青绿 152° / 紫藤粉 330° 依次应用并写入本机；刷新后 hue=330 外观保留", flush=True)

    # 4) 自定义图源：本页表单 → 仅草稿 → 应用 → 刷新保留 → 检索固定页面/关键词模板 → 图片代理可显示 → 删除。
    open_home('sources')
    cdp.shot("v10-06-sources-before.png", wait_toast=False)
    click('[data-action="showCustomSourceForm"]', .32)
    cdp.wait("!!document.querySelector('#customSourceForm')", 4, "custom form")
    assert js("document.activeElement.id") == "customSourceName"
    set_value('#customSourceName', '我的测试画册')
    set_value('#customSourceUrl', 'javascript:alert(1)')
    js("document.getElementById('customSourceForm').requestSubmit()")
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('http')", 4, "invalid url toast")
    bad = toast_text(); assert "有效的" in bad, bad
    cdp.wait("!!document.querySelector('#customSourceForm')", 4, "form kept after invalid")
    cdp.wait("!document.querySelector('.toast')", 7)
    assert js("document.getElementById('customSourceName').value") == "我的测试画册"
    set_value('#customSourceUrl', FIXTURE)
    cdp.shot("v10-07-custom-source-form.png", wait_toast=False)
    js("document.getElementById('customSourceForm').requestSubmit()")
    cdp.wait("!!document.querySelector('.custom-source-row')", 4, "custom row added")
    row = js("({text:document.querySelector('.custom-source-row').innerText,on:document.querySelector('.custom-source-row .source-toggle-row').classList.contains('active'),editing:!!document.querySelector('#customSourceForm')})")
    assert "我的测试画册" in row["text"] and "127.0.0.1" in row["text"] and row["on"] and not row["editing"], row
    assert len(settings().get("customSources") or []) == 0, "未点应用前不应写入本机设置"
    cdp.shot("v10-08-custom-source-added-draft.png")
    click('[data-action="applyAppearance"]', .35)
    cdp.wait("!document.querySelector('.home-sheet')", 4, "sources applied")
    st = settings(); cs = st.get("customSources") or []; assert len(cs) == 1 and cs[0]["name"] == "我的测试画册" and cs[0]["url"] == FIXTURE and cs[0]["id"] in (st.get("enabledSources") or []), cs
    custom_id = cs[0]["id"]
    cdp.wait("!document.querySelector('.toast')", 6)
    print("✓ 自定义图源表单：非法协议被拒且保留输入；合法网页先存草稿，应用后写入本机并自动启用", flush=True)

    cdp.send("Page.reload", {"ignoreCache": True})
    wait_library()
    assert any(s.get("id") == custom_id for s in (settings().get("customSources") or [])), "刷新后自定义图源丢失"
    click('[data-tab="discover"]', .35)
    # v0.20.0：推荐页不再有片源条；默认同时检索主页「图源」里已开启的全部来源（12 个内置 + 刚添加并自动启用的自定义图源）
    cdp.wait("!document.querySelector('#sourceStrip') && !document.querySelector('.source-chip') && !!document.querySelector('#recForm')", 6, "discover has no source strip")
    cdp.wait("!document.querySelector('.round-btn.spinning')", 45, "integrated search settle")
    cdp.wait("document.querySelectorAll('.rec-card').length>0", 20, "integrated results")
    disc = js("({sources:[...document.querySelectorAll('.rec-card .rec-source')].map(e=>e.innerText.trim()),notice:document.querySelector('.rec-via')?.innerText||'',heading:document.querySelector('.section-row')?.innerText||'',cards:document.querySelectorAll('.rec-card').length})")
    mine = [x for x in disc["sources"] if x == "我的测试画册"]
    assert len(mine) == 6 and "我的测试画册" in disc["notice"] and "全部图源" in disc["heading"] and disc["cards"] == len(disc["sources"]), disc
    # 整合后最多 72 张灵感卡；首屏外图片按 loading="lazy" 延迟加载。逐张滚到视口内，验证 6 张自定义图都能经代理真实读出。
    def _custom_cards_expr():
        return "[...document.querySelectorAll('.rec-card')].filter(c=>c.querySelector('.rec-source')?.innerText.trim()==='我的测试画册')"
    assert js(f"({_custom_cards_expr()}).length") == 6
    for k in range(6):
        js(f"(()=>{{const c=({_custom_cards_expr()})[{k}];if(!c)return false;c.scrollIntoView({{block:'center'}});return true}})()")
        time.sleep(.15)
        cdp.wait(f"(()=>{{const i=({_custom_cards_expr()})[{k}]?.querySelector('img');return !!i&&i.complete&&i.naturalWidth>0}})()", 20, f"custom proxied image {k + 1}/6")
    js("(()=>{const s=document.querySelector('.disc-scroll');if(s)s.scrollTop=0;return true})()")
    # 整合检索会同时加载数十张图，浏览器 Resource Timing 缓冲区（约 250 条）会被挤满；改在调用层记录一次实际传给 Providers.search 的参数。
    js("(()=>{window.__v10searched=[];const orig=XY.Providers.search;XY.Providers.search=function(sourceId,query,signal,page,custom){window.__v10searched.push({sourceId:sourceId,query:query,page:page,custom:custom||null});return orig.apply(this,arguments);};return true})()")
    set_value('#recQuery', '雨夜')
    js("document.getElementById('recForm').requestSubmit()")
    cdp.wait("window.__v10searched.some(x=>x.sourceId==='custom' && x.query==='雨夜' && x.custom && String(x.custom.url).includes('custom_gallery'))", 8, "custom query template applied")
    cdp.wait("!document.querySelector('.round-btn.spinning')", 45, "custom query settle")
    cdp.wait("document.querySelectorAll('.rec-card').length>0", 10, "custom query results")
    n2 = js("[...document.querySelectorAll('.rec-card .rec-source')].filter(e=>e.innerText.trim()==='我的测试画册').length"); assert n2 == 6, n2
    cdp.shot("v10-09-integrated-discover.png", settle=.4)
    js("[...document.querySelectorAll('.rec-card')].find(c=>c.querySelector('.rec-source')?.innerText.trim()==='我的测试画册').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && document.getElementById('viewerPhoto').complete && document.getElementById('viewerPhoto').naturalWidth>0", 12, "custom viewer image")
    cnt = js("document.querySelector('.viewer-count').innerText"); assert "/ " in cnt and cnt == cnt.strip() and cnt[0].isdigit() and cnt.startswith("0"), cnt
    cdp.shot("v10-10-custom-viewer.png", settle=.35)
    click('[data-action="viewerBack"]', .38)
    cdp.wait("document.querySelectorAll('.rec-card').length>0", 5, "back to integrated results")
    # 回片单，删除自定义图源不触发额外联网加载。
    click('[data-tab="library"]', .4)
    wait_library()
    open_home('sources')
    assert js("!!document.querySelector('.custom-source-row')")
    click('.custom-source-remove', .3)
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('已移除')", 4, "custom removed draft toast")
    assert js("!document.querySelector('.custom-source-row')") and len(settings().get("customSources") or []) == 1, "删除应先作用于草稿"
    cdp.wait("!document.querySelector('.toast')", 7)
    click('[data-action="applyAppearance"]', .35)
    cdp.wait("!document.querySelector('.home-sheet')", 4, "removal applied")
    st = settings(); assert not (st.get("customSources") or []) and custom_id not in (st.get("enabledSources") or []), st
    cdp.wait("!document.querySelector('.toast')", 6)
    click('[data-tab="discover"]', .35)
    cdp.wait("!document.querySelector('#sourceStrip')", 5, "no source strip after removal")
    cdp.wait("![...document.querySelectorAll('.rec-card .rec-source')].some(e=>e.innerText.includes('我的测试画册'))", 45, "custom results gone after removal")
    via_after = js("document.querySelector('.rec-via')?.innerText||''")
    if via_after: assert "我的测试画册" not in via_after, via_after
    print("✓ 自定义图源刷新后保留并自动参与整合检索：代理读取 6 张真实图像、{query} 注入生效、点开抽片正常；删除先草稿后应用，本机设置与整合结果里都清除", flush=True)
    cdp.shot("v10-11-discover-after-removal.png", settle=.35, wait_toast=False)
    print("PASS 8 checks · v0.10", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
