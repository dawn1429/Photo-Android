# -*- coding: utf-8 -*-
"""显影 v0.9 真浏览器验收：实网推荐顺序、彩色直方图、收藏默认组、外观强跨度、极简自动保存批注。"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9360
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "v09"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / ".work" / "chrome-v09-e2e"
if PROFILE.exists(): shutil.rmtree(PROFILE, ignore_errors=True)
PROFILE.mkdir(parents=True, exist_ok=True)

class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=55, suppress_origin=True); self.i = 0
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
    def wait(self, expr, timeout=15, label=None):
        end = time.time() + timeout; last = None
        while time.time() < end:
            try:
                last = self.js(expr)
                if last: return last
            except Exception as exc: last = str(exc)
            time.sleep(.16)
        raise RuntimeError(f"wait timeout [{label or expr}] last={last!r}")
    def shot(self, name, settle=.34):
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
cdp = None; passed = []

def js(expr): return cdp.js(expr)
def click(sel, wait=.24):
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;e.click();return true})()" % json.dumps(sel)); assert ok, f"missing click target {sel}"; time.sleep(wait)
def key(k, wait=.28):
    js("window.dispatchEvent(new KeyboardEvent('keydown',{key:%s,bubbles:true,cancelable:true}))" % json.dumps(k)); time.sleep(wait)
def set_value(sel, value, kind="input"):
    proto = "HTMLInputElement" if kind == "input" else "HTMLTextAreaElement"
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;const s=Object.getOwnPropertyDescriptor(%s.prototype,'value').set;s.call(e,%s);e.dispatchEvent(new Event('input',{bubbles:true}));return true})()" % (json.dumps(sel), proto, json.dumps(value, ensure_ascii=False)))
    assert ok, f"missing input {sel}"; time.sleep(.14)
def drag(sel, x, y, dx, dy, ptype="mouse", pid=77, settle=.55):
    ok = js("""(()=>{const e=document.querySelector(%s);if(!e)return false;
      const mk=(type,x,y,b)=>new PointerEvent(type,{bubbles:true,cancelable:true,pointerId:%d,pointerType:%s,isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});
      e.dispatchEvent(mk('pointerdown',%s,%s,1));e.dispatchEvent(mk('pointermove',%s,%s,1));e.dispatchEvent(mk('pointermove',%s,%s,1));e.dispatchEvent(mk('pointerup',%s,%s,0));return true})()""" % (
        json.dumps(sel), pid, json.dumps(ptype), x, y, x+int(dx*.55), y+int(dy*.42), x+dx, y+dy, x+dx, y+dy))
    assert ok, f"missing drag target {sel}"; time.sleep(settle)
def idb_all():
    return js("new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const q=db.transaction('items','readonly').objectStore('items').getAll();q.onsuccess=()=>{db.close();res(q.result)};q.onerror=()=>rej(q.error)}})")
def toast_text(): return js("document.querySelector('.toast')?.innerText || ''")

try:
    for _ in range(110):
        try:
            data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1)); page = next((x for x in data if x.get("type") == "page"), None)
            if page: break
        except Exception: time.sleep(.2)
    else: raise RuntimeError("Chrome DevTools endpoint did not start")
    cdp = CDP(page["webSocketDebuggerUrl"]); cdp.send("Page.enable"); cdp.send("Runtime.enable")
    cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844})
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5}); cdp.send("Page.navigate", {"url": BASE})
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 22, "library")
    cdp.wait("[...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 15, "seed images")

    # 1) 推荐已去演示精选，只有真实在线来源。
    cfg = js("({v:XY.APP_VERSION,ids:XY.SOURCES.map(s=>s.id),legacy:typeof XY.DEMO_RECS})")
    assert cfg["v"] == "0.19.0" and "featured" not in cfg["ids"] and cfg["legacy"] == "undefined", cfg
    click('[data-tab="discover"]', .45)
    cdp.wait("document.querySelectorAll('.rec-card').length>=6", 55, "real discover results")
    cdp.wait("document.querySelectorAll('.rec-grid .rec-card img').length>=6 && [...document.querySelectorAll('.rec-grid .rec-card img')].slice(0,4).every(i=>i.complete&&i.naturalWidth>0)", 30, "real rec photos")
    disc = js("({title:document.querySelector('.disc-head h1').innerText,strip:!!document.querySelector('#sourceStrip'),cards:document.querySelectorAll('.rec-card').length,via:document.querySelector('.rec-via')?.innerText||'',heading:document.querySelector('.section-row')?.innerText||''})")
    assert disc["title"] == "推荐" and not disc["strip"] and disc["cards"] >= 6 and "全部图源" in disc["heading"] and "已同时检索" in disc["via"], disc
    print(f"✓ 推荐不再选片源：整合全部已开启图源一次搜出 {disc['cards']} 张 · {disc['via'][:46]}…", flush=True)
    cdp.shot("v09-01-discover-real.png")

    # 2) 推荐顺序 = 抽片左右滑顺序，且图片可左右切。
    rec_items = js("[...document.querySelectorAll('.rec-card')].map(e=>({id:e.dataset.open,title:e.querySelector('.rec-meta strong')?.innerText||''}))")
    n = len(rec_items); assert n >= 6
    # 整合后的首个结果可能是黑白作品（如 Wikimedia 的 Adams 风景），无法验证 R/G/B 三条彩色曲线。
    # 从可见缩略图里挑色彩最丰富且后面还有下一张的作品作为第 1 个查看目标，保证直方图测试数据稳定。
    picked = js("""(()=>{const cs=[...document.querySelectorAll('.rec-card')];let best=0,bs=-1;cs.forEach((c,i)=>{if(i>=cs.length-1)return;const img=c.querySelector('img');if(!img||!img.complete||!img.naturalWidth)return;try{const cv=document.createElement('canvas');cv.width=24;cv.height=24;const x=cv.getContext('2d');x.drawImage(img,0,0,24,24);const d=x.getImageData(0,0,24,24).data;let sc=0;for(let k=0;k<d.length;k+=4){const r=d[k],g=d[k+1],b=d[k+2];const mx=Math.max(r,g,b),mn=Math.min(r,g,b);if(mx>40)sc+=mx-mn;}if(sc>bs){bs=sc;best=i;}}catch(e){}});return {best,bs};})()""")
    assert picked["bs"] > 800, picked
    pick = picked["best"]
    js("document.querySelectorAll('.rec-card')[%d].click();true" % pick); time.sleep(.5)
    cdp.wait("!!document.getElementById('viewerPhoto') && document.getElementById('viewerPhoto').complete && document.getElementById('viewerPhoto').naturalWidth>0", 15, "rec viewer")
    assert js("document.querySelector('.dock-btn.active').dataset.tab") == "viewer"
    c0 = js("document.querySelector('.viewer-count').innerText"); a0 = js("document.getElementById('viewerPhoto').innerText||document.getElementById('viewerPhoto').alt")
    assert c0.endswith(f"{pick + 1:03d} / {n:03d}"), c0
    assert rec_items[pick]["title"] in a0 or a0 == rec_items[pick]["title"], (rec_items[pick], a0)
    drag('#viewerStage', 315, 410, -190, 0, settle=.55)
    c1 = js("document.querySelector('.viewer-count').innerText"); a1 = js("document.getElementById('viewerPhoto').alt")
    assert c1.endswith(f"{pick + 2:03d} / {n:03d}") and a1 == rec_items[pick + 1]["title"], (c0, c1, a1, rec_items[pick:pick + 2])
    drag('#viewerStage', 80, 410, 190, 0, settle=.55)
    assert js("document.querySelector('.viewer-count').innerText") == c0
    print(f"✓ 从推荐打开彩色作品 #{pick + 1} 后抽片队列共 {n} 张，左滑到第 {pick + 2} 张、右滑回第 {pick + 1} 张，顺序/标题完全一致", flush=True)
    cdp.shot("v09-02-rec-viewer-order.png")

    # 3) 上滑详情：无标题/文件名/收藏时间/状态；真实 RGB 彩色曲线。
    key("ArrowUp", .5); cdp.wait("!!document.querySelector('.viewer-docked .info-sheet')", 5, "info")
    info = js("(()=>{const d=document.querySelector('.viewer-docked'),t=d.innerText;return {text:t,h2:!!d.querySelector('h2'),legend:[...d.querySelectorAll('.hist-legend span')].map(x=>({t:x.innerText.trim(),c:getComputedStyle(x).color})),hasFile:t.includes('IMG_')||t.includes('.JPG'),hasFav:t.includes('收藏时间'),hasStatus:t.includes('状态')}})()")
    assert not info["h2"] and not info["hasFile"] and not info["hasFav"] and not info["hasStatus"], info
    assert [x["t"] for x in info["legend"]] == ["亮度 L", "红 R", "绿 G", "蓝 B"] and len(set(x["c"] for x in info["legend"])) == 4, info["legend"]
    hist = js("""(()=>{const c=document.getElementById('viewerHistogram'),ctx=c.getContext('2d'),d=ctx.getImageData(0,0,c.width,c.height).data,o={r:0,g:0,b:0};for(let i=0;i<d.length;i+=4){const r=d[i],g=d[i+1],b=d[i+2],a=d[i+3];if(a>90){if(r>140&&r>g+24&&r>b+24)o.r++;if(g>130&&g>r+20&&g>b+10)o.g++;if(b>140&&b>r+24&&b>g+12)o.b++;}}return o})()""")
    assert all(v > 180 for v in hist.values()), hist
    geom = js("""(()=>{const i=document.getElementById('viewerPhoto').getBoundingClientRect(),p=document.querySelector('.viewer-panel').getBoundingClientRect(),st=getComputedStyle(document.getElementById('viewerPhoto'));return {ib:i.bottom,pt:p.top,iw:i.width,ih:i.height,filter:st.filter,opacity:st.opacity}})()""")
    assert geom["iw"] > 250 and geom["ih"] > 140 and geom["ib"] <= geom["pt"] + 1 and "blur" not in geom["filter"] and geom["opacity"] == "1", geom
    cdp.shot("v09-03-info-rgb-histogram.png")
    print(f"✓ 详情无作品标题、无文件名/收藏时间/状态；直方图红/绿/蓝三色阈值像素 {hist}，照片清晰完整可见", flush=True)
    box = js("(()=>{const r=document.querySelector('.viewer-panel').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+92}})()")
    drag('.viewer-panel', box["x"], box["y"], 0, 122, settle=.55)
    cdp.wait("!document.querySelector('.viewer-docked')", 4, "info down close")

    # 4) 推荐图直接点收藏：自动下载导入，并自动加入「默认分组」。
    click('.viewer-top .heart-btn', .25)
    fav_item_id = rec_items[pick]["id"]
    cdp.wait("document.querySelector('.viewer-top .heart-btn')?.classList.contains('fav')", 35, "favorite materialized")
    tt = toast_text() or js("window.__lastToast||''"); 
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('已收藏并导入片单')", 8, "favorite toast")
    ft = toast_text(); assert "默认分组" in ft, ft
    items = idb_all(); got = next((x for x in items if x.get("id") == fav_item_id), None)
    settings = js("JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}')")
    assert got and got.get("favorite") is True and got.get("origin") == "online" and got.get("demo") is False, {k: got.get(k) if got else None for k in ["id","favorite","origin","demo"]}
    assert any(g.get("name") == "默认分组" for g in settings.get("groups", [])) and settings.get("defaultGroupId") == "g-default" and got.get("groups") == ["g-default"], (got.get("groups"), settings.get("defaultGroupId"), settings.get("groups"))
    print(f"✓ 推荐作品点收藏：自动代理下载进片单并★，自动建/加入「默认分组」，无需先弹分组或导入面板", flush=True)
    cdp.shot("v09-04-rec-favorited-default.png")

    # 5) 下滑是极简文本框，点击文字即可编辑，自动保存。
    key("ArrowDown", .48); cdp.wait("!!document.querySelector('.viewer-docked .simple-note') && !!document.getElementById('noteText')", 5, "simple note")
    plain = js("(()=>{const d=document.querySelector('.viewer-docked'),t=document.getElementById('noteText'),p=document.querySelector('.viewer-panel').getBoundingClientRect(),i=document.getElementById('viewerPhoto').getBoundingClientRect(),s=getComputedStyle(document.getElementById('viewerPhoto'));return {text:d.innerText,buttons:d.querySelectorAll('button').length,h2:!!d.querySelector('h2'),ph:p.height,ib:i.bottom,pt:p.top,ih:i.height,filter:s.filter,opacity:s.opacity,placeholder:t.placeholder}})()")
    assert plain["buttons"] == 0 and not plain["h2"] and not any(x in plain["text"] for x in ["我的批注", "修改批注", "写下批注"]), plain
    assert plain["ih"] > 120 and plain["ib"] <= plain["pt"] + 1 and "blur" not in plain["filter"] and plain["opacity"] == "1", plain
    box = js("(()=>{const r=document.getElementById('noteText').getBoundingClientRect();return {x:Math.round(r.left+r.width*.55),y:Math.round(r.top+r.height*.42)}})()")
    js("document.getElementById('noteText').focus()"); time.sleep(.15); assert js("document.activeElement.id") == "noteText"
    first_note = "山脊把暮色切成两半，亮的那一半像还在呼吸。"
    set_value("#noteText", first_note, "textarea"); time.sleep(.15); cdp.shot("v09-05-note-typing.png", settle=.1)
    cdp.wait("(document.getElementById('noteHint')?.innerText||'').includes('已自动保存')", 5, "autosave first")
    got = next(x for x in idb_all() if x.get("id") == fav_item_id)
    assert got.get("note") == first_note and got.get("status") == "annotated" and got.get("annotatedAt"), (got.get("note"), got.get("status"), bool(got.get("annotatedAt")))
    cdp.shot("v09-06-note-autosaved.png")
    updated_note = first_note + "直到最后一秒。"
    set_value("#noteText", updated_note, "textarea")
    cdp.wait("(document.getElementById('noteHint')?.innerText||'').includes('已自动保存')", 5, "autosave edit"); time.sleep(.25)
    got = next(x for x in idb_all() if x.get("id") == fav_item_id)
    assert got.get("note") == updated_note, got.get("note")
    # 从文字框本体起手下滑，应关闭且保留内容。
    drag('#noteText', box["x"], box["y"], 0, 130, ptype="touch", pid=91, settle=.6)
    cdp.wait("!document.querySelector('.viewer-docked')", 4, "note swipe-down close from textarea")
    key("ArrowDown", .5); cdp.wait("!!document.getElementById('noteText')", 5, "note reopen")
    assert js("document.getElementById('noteText').value") == updated_note
    print("✓ 下滑是单一文字框：无按钮/无标题；点字即写，停顿自动入库已写批注，继续修改自动覆盖，触碰下滑可关闭", flush=True)
    # 关闭详情面板：滑文字框也行
    drag('#noteText', box["x"], box["y"], 0, 128, ptype="touch", pid=92, settle=.55)
    cdp.wait("!document.querySelector('.viewer-docked')", 4, "note second close")

    # 6) 外观滑轨强跨度，实时预览（取消可恢复）。
    click('[data-action="viewerBack"]', .5); click('[data-tab="library"]', .5)
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===10", 6, "library 10 after favorite")
    drag('#libGrid', 58, 420, 200, 4, settle=.55); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer")
    click('.home-dot', .35); cdp.wait("!!document.querySelector('.home-sheet')", 4, "appearance live")
    saved_before = js("JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}').opacity")
    js("window.__homeNode=document.querySelector('.home-sheet');window.__phone=document.querySelector('#app')")
    def look(): return js("(()=>{const p=document.querySelector('#app'),s=getComputedStyle(p),h=document.querySelector('.home-sheet')?.getBoundingClientRect();return {a1:p.style.getPropertyValue('--a1'),a2:p.style.getPropertyValue('--a2'),ab:getComputedStyle(p).getPropertyValue('--a1').trim(),hi:p.style.getPropertyValue('--hi'),blur:p.style.getPropertyValue('--blur'),bg1:p.style.getPropertyValue('--bg1'),bg2:p.style.getPropertyValue('--bg2'),aura:p.style.getPropertyValue('--aura'),bg:s.backgroundImage,sheet:!!h,op:document.getElementById('opacityOut').textContent,hiOut:document.getElementById('highlightOut').textContent,same:window.__homeNode===document.querySelector('.home-sheet'),rangeH:document.querySelector('.glass-range').getBoundingClientRect().height}})()")
    base = look(); assert base["same"] and base["rangeH"] >= 23.9, base
    assert js("!document.querySelector('.appearance-sub') && !document.querySelector('.appearance-note')"), "外观页两段说明字样应删除"
    anim = js("(()=>{const app=document.querySelector('#app'),a=document.querySelector('#app .ambient');document.documentElement.classList.add('native-android');const on=getComputedStyle(a).animationName;app.dataset.glow='off';const off=getComputedStyle(a).animationName;app.dataset.glow='on';const again=getComputedStyle(a).animationName;document.documentElement.classList.remove('native-android');return {on:on,off:off,again:again};})()")
    assert anim == {"on": "glowBreath", "off": "none", "again": "glowBreath"}, anim
    set_value('#opacityRange','15'); set_value('#highlightRange','0'); cdp.wait("document.getElementById('opacityOut').textContent==='15%'", 2); time.sleep(.3)
    lo = look(); assert lo["same"] and lo["op"] == "15%" and lo["hiOut"] == "0%" and lo["a1"] != base["a1"] and lo["hi"] != base["hi"], (base, lo)
    assert float(lo["a1"]) >= .52 and float(lo["bg1"]) <= .02 and float(lo["aura"]) <= .05, lo
    cdp.shot("v09-07-appearance-dense-matte.png", settle=.2)
    set_value('#opacityRange','100'); set_value('#highlightRange','100'); cdp.wait("document.getElementById('opacityOut').textContent==='100%'", 2); time.sleep(.3)
    hi = look(); assert hi["same"] and hi["op"] == "100%" and hi["hiOut"] == "100%" and hi["a1"] != lo["a1"] and hi["hi"] != lo["hi"] and hi["blur"] != lo["blur"] and hi["bg"] != lo["bg"], (lo, hi)
    assert float(hi["a1"]) <= .04 and float(hi["bg1"]) >= .6 and float(hi["bg2"]) >= .43 and float(hi["aura"]) >= 1.05, hi
    cdp.shot("v09-08-appearance-clear-bright.png", settle=.2)
    dblur = abs(float(lo["blur"].replace("px","")) - float(hi["blur"].replace("px","")))
    assert dblur >= 30 and abs(float(hi["a1"]) - float(lo["a1"])) > .2, (lo, hi)
    assert abs(float(hi["a1"]) - float(lo["a1"])) >= .45 and abs(float(hi["bg1"]) - float(lo["bg1"])) >= .55, (lo, hi)
    assert js("JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}').opacity") == saved_before, "live preview should not save before apply"
    print(f"✓ 外观实时预览跨度：磨砂厚({lo['blur']},面光{lo['a1']}) ↔ 透亮薄({hi['blur']},面光{hi['a1']})，高光 {lo['hi']}→{hi['hi']}（bg1 {lo['bg1']}→{hi['bg1']}、aura {lo['aura']}→{hi['aura']}），安卓轻量模式下动态高光仍在呼吸；弹层不重建且未确认不写入", flush=True)
    # 应用当前极端外观，验证背景和控件一起持久化；随后可选取消不清持久值。
    click('[data-action="applyAppearance"]', .5); cdp.wait("!document.querySelector('.home-sheet')", 4, "applied")
    saved = js("JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}')")
    assert saved.get("opacity") == 100 and saved.get("highlight") == 100, saved
    cdp.shot("v09-09-library-crystal-bright.png", settle=.35)
    print("✓ 极端外观应用后写入 localStorage，全套界面即时换材质", flush=True)

    # 7) 清除旧版演示推荐副本（用真实 IndexedDB 注入 + 重启）。
    js("""(()=>{const req=indexedDB.open('xianying-local-v1');req.onsuccess=()=>{const db=req.result,tx=db.transaction('items','readwrite');tx.objectStore('items').put({id:'rec-demo-legacy-test',origin:'online',demo:true,title:'旧演示测试',favorite:false,note:'',status:'pending',groups:[],src:''});tx.oncomplete=()=>db.close();};})()""")
    time.sleep(.4); assert any(x.get("id") == "rec-demo-legacy-test" for x in idb_all())
    cdp.send("Page.reload", {"ignoreCache": True}); cdp.wait("document.querySelectorAll('#libGrid .tile').length===10", 20, "reload purge demo")
    items2 = idb_all(); assert not any(x.get("id") == "rec-demo-legacy-test" for x in items2), [x.get("id") for x in items2]
    assert not any(x.get("demo") is True and x.get("origin") == "online" for x in items2)
    assert js("document.querySelector('.dock-btn.active').dataset.tab") == "library"
    assert js("document.querySelector('#app').dataset.tone") == "hue" and js("document.querySelector('#app').dataset.hue") == "210" and js("getComputedStyle(document.querySelector('#app')).getPropertyValue('--hi').trim()") == "1.00"
    cdp.shot("v09-10-reloaded-persisted.png", settle=.45)
    print("✓ 重载后旧线上演示推荐副本已清除；真实收藏/批注和极端外观仍保留", flush=True)
    print("PASS 7 checks", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
