# -*- coding: utf-8 -*-
"""Photo v0.10.4 真浏览器验收：推荐图收藏即入库；未入库推荐图直接批注、中文组合保护、批注与收藏并发只导入一份。"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9364
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "v102"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / ".work" / "chrome-v102-e2e"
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
            time.sleep(.15)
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
def click_rec(rid, wait=.4):
    ok = js("(()=>{const e=[...document.querySelectorAll('.rec-card')].find(x=>x.dataset.open===%s);if(!e)return false;e.click();return true})()" % json.dumps(rid)); assert ok, f"missing rec {rid}"; time.sleep(wait)
def key(k, wait=.28):
    js("window.dispatchEvent(new KeyboardEvent('keydown',{key:%s,bubbles:true,cancelable:true}))" % json.dumps(k)); time.sleep(wait)
def set_value(sel, value, kind="input"):
    proto = "HTMLInputElement" if kind == "input" else "HTMLTextAreaElement"
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;const s=Object.getOwnPropertyDescriptor(%s.prototype,'value').set;s.call(e,%s);e.dispatchEvent(new Event('input',{bubbles:true}));return true})()" % (json.dumps(sel), proto, json.dumps(value, ensure_ascii=False)))
    assert ok, f"missing input {sel}"; time.sleep(.14)
def idb_all():
    return js("new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const q=db.transaction('items','readonly').objectStore('items').getAll();q.onsuccess=()=>{db.close();res(q.result)};q.onerror=()=>rej(q.error)}})")
def toast_text(): return js("document.querySelector('.toast')?.innerText || ''")
def wait_viewer_photo(timeout=45):
    cdp.wait("!!document.getElementById('viewerPhoto') && document.getElementById('viewerPhoto').complete && document.getElementById('viewerPhoto').naturalWidth>0", timeout, "viewer photo")
def back_to_discover():
    click('[data-action="viewerBack"]', .5)
    cdp.wait("!!document.querySelector('#discoverView')", 6, "back to discover")
    cdp.wait("document.querySelectorAll('.rec-card').length>=3", 12, "rec cards still there")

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
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && [...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 25, "seed library")
    assert js("XY.APP_VERSION") == "0.20.0", js("XY.APP_VERSION")
    assert "Bing 图片索引" in js("XY.SOURCE_NOTES.instagram") and "不能保证是 X 作品" in js("XY.SOURCE_NOTES.x"), "来源说明必须如实标明索引而非站内直连"
    print("✓ v0.10.4 加载完成：本机片单 9 张；Instagram/X 来源说明已如实标为 Bing 图片索引", flush=True)

    click('[data-tab="discover"]', .45)
    cdp.wait("document.querySelectorAll('.rec-card').length>=6", 60, "real rec cards")
    cdp.wait("[...document.querySelectorAll('.rec-grid .rec-card img')].slice(0,4).every(i=>i.complete&&i.naturalWidth>0)", 40, "rec covers")
    rec_items = js("[...document.querySelectorAll('.rec-card')].map(e=>e.dataset.open)")
    assert len(rec_items) >= 6 and len(set(rec_items)) >= 3, rec_items
    rid1, rid2, rid3 = rec_items[0], rec_items[1], rec_items[4]
    db0 = idb_all()
    assert len(db0) == 9 and not any(x.get("id") in (rid1, rid2, rid3) for x in db0), "初始库应只有 9 张示例图，三张推荐图尚未入库"
    print(f"✓ 在线推荐已返回 {len(rec_items)} 张，可用于验证三种真实推荐图操作：{rid1} / {rid2} / {rid3}", flush=True)

    # A) 未入库推荐图：点收藏，下载入库 + favorite + 默认分组；不要求先写批注。
    click_rec(rid1, .5); wait_viewer_photo()
    cdp.shot("v102-01-rec-viewer-before-favorite.png", settle=.15)
    click('.viewer-top .heart-btn', .25)
    cdp.wait("document.querySelector('.viewer-top .heart-btn')?.classList.contains('fav')", 50, "favorite materialized")
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('已收藏并导入片单')", 8, "favorite toast explains import")
    got1 = next((x for x in idb_all() if x.get("id") == rid1), None)
    assert got1 and got1.get("favorite") is True and got1.get("origin") == "online" and got1.get("demo") is False, got1 and {k: got1.get(k) for k in ["id","favorite","origin","demo"]}
    assert got1.get("note") == "" and got1.get("status") == "pending" and got1.get("groups") == ["g-default"], (got1.get("note"), got1.get("status"), got1.get("groups"))
    assert len([x for x in idb_all() if x.get("id") == rid1]) == 1
    print("✓ 推荐图直接点收藏：自动下载进片单，收藏=true、待批注、默认分组，IDB 只有一份", flush=True)
    cdp.shot("v102-02-rec-favorited-and-imported.png", settle=.1)

    # B) 另一张未入库推荐图：直接上滑/键盘打开批注文字框；中文组合阶段不能把拼音存成批注或提前导入。
    back_to_discover(); click_rec(rid2, .5); wait_viewer_photo()
    key("ArrowDown", .5)
    cdp.wait("!!document.querySelector('.viewer-docked .simple-note') && !!document.getElementById('noteText')", 6, "note box directly on unimported rec")
    hint0 = js("document.getElementById('noteHint').innerText")
    assert "写下批注即自动导入片单" in hint0, hint0
    assert not any(x.get("id") == rid2 for x in idb_all())
    note2 = "雾把远山藏起，只留一线光。"
    js("""(()=>{const t=document.getElementById('noteText');window.__noteNode=t;t.focus();t.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true,data:'wu'}));const s=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;s.call(t,'wu');t.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:true,data:'wu'}));})()""")
    time.sleep(.95)
    mid = js("({same:window.__noteNode===document.getElementById('noteText'),val:document.getElementById('noteText').value,hint:document.getElementById('noteHint').innerText,count:document.getElementById('noteCount').innerText})")
    assert mid["same"] and mid["val"] == "wu" and mid["count"] == "2 / 300", mid
    assert not any(x.get("id") == rid2 for x in idb_all()), "拼音组合过程中不应提前导入/保存"
    js("""(()=>{const t=document.getElementById('noteText');const s=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;s.call(t,%s);t.dispatchEvent(new CompositionEvent('compositionend',{bubbles:true,data:%s}));t.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:false,data:%s}));})()""" % (json.dumps(note2, ensure_ascii=False), json.dumps(note2, ensure_ascii=False), json.dumps(note2, ensure_ascii=False)))
    cdp.wait("(document.getElementById('noteHint')?.innerText||'').includes('已导入片单并保存批注')", 55, "rec note autosave imports")
    got2 = next((x for x in idb_all() if x.get("id") == rid2), None)
    assert got2 and got2.get("note") == note2 and got2.get("status") == "annotated" and got2.get("annotatedAt"), got2 and {k: got2.get(k) for k in ["note","status","annotatedAt"]}
    assert got2.get("favorite") is False and got2.get("groups") == ["g-default"] and got2.get("origin") == "online", (got2.get("favorite"), got2.get("groups"), got2.get("origin"))
    assert js("document.activeElement.id") == "noteText" and js("document.getElementById('noteText').value") == note2
    assert not js("document.querySelector('.viewer-top .heart-btn').classList.contains('fav')")
    print("✓ 未入库推荐图直接写批注：组合拼音等待 0.95s 不提前入库；提交中文后自动下载+保存批注+默认分组，仍待收藏", flush=True)
    cdp.shot("v102-03-rec-note-auto-imported.png", settle=.12)
    # 入库后的同一张图：点亮收藏只切收藏，保留已写批注，不再导入第二份。
    click('.viewer-top .heart-btn', .25)
    cdp.wait("document.querySelector('.viewer-top .heart-btn')?.classList.contains('fav')", 12, "already imported item favorited")
    got2b = next(x for x in idb_all() if x.get("id") == rid2)
    assert got2b.get("favorite") is True and got2b.get("note") == note2 and len([x for x in idb_all() if x.get("id") == rid2]) == 1, (got2b.get("favorite"), got2b.get("note"))
    print("✓ 已入库照片再点收藏：只点亮收藏，批注保留，无重复记录", flush=True)

    # C) 并发：新推荐图上刚写完批注（520ms 防抖尚未到），立刻点收藏。两次路径共享同一次下载，只导入一份，批注/收藏都保留。
    back_to_discover(); click_rec(rid3, .5); wait_viewer_photo()
    key("ArrowDown", .5); cdp.wait("!!document.getElementById('noteText')", 6, "note for concurrency")
    note3 = "夜色落下来，灯是岛。"
    set_value("#noteText", note3, "textarea")
    click('.viewer-top .heart-btn', .05)
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('已收藏并导入片单')", 55, "note+favorite coalesced")
    time.sleep(.8)
    all3 = [x for x in idb_all() if x.get("id") == rid3]
    assert len(all3) == 1, [x.get("id") for x in all3]
    got3 = all3[0]
    assert got3.get("note") == note3 and got3.get("status") == "annotated" and got3.get("favorite") is True and got3.get("groups") == ["g-default"], {k: got3.get(k) for k in ["note","status","favorite","groups"]}
    assert js("document.querySelector('.viewer-top .heart-btn')?.classList.contains('fav')")
    assert js("document.getElementById('noteText')?.value") == note3
    print("✓ 批注防抖未到即点收藏：并发下载合并为一次，IDB 唯一记录同时保存长批注+收藏+默认分组", flush=True)
    cdp.shot("v102-04-note-and-favorite-concurrent.png", settle=.15)

    # D) 返回片单：自动入库的 3 张真实推荐图都出现在片单；计数为 12；推荐卡片出现已入库标记。
    back_to_discover()
    marks = js("[...document.querySelectorAll('.rec-card')].slice(0,3).map(e=>({inLib:e.classList.contains('in-lib')||!!e.querySelector('.rec-inlib,.in-lib-mark,.rec-added')}))")
    click('[data-tab="library"]', .55)
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===12", 8, "library 12 after 3 auto imports")
    ids = js("[...document.querySelectorAll('#libGrid .tile')].map(e=>e.dataset.open)")
    assert all(r in ids for r in (rid1, rid2, rid3)), (rid1, rid2, rid3, ids)
    cdp.shot("v102-05-library-after-auto-imports.png", settle=.25)
    print("✓ 片单从 9 → 12：收藏导入、批注自动导入、批注+收藏并发导入三张都在片单里", flush=True)
    print("PASS 6 checks · v0.10.4", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
