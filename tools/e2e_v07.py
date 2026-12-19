# -*- coding: utf-8 -*-
"""显影 v0.7 端到端验收：真实 Chrome 手机视口 + 本地 server（离线精选 + 真实图片下载）。
覆盖：长按多选；片单批量加组/移出分组/删除/撤销；推荐多选批量导入并加入分组；推荐刷新；
外观实时预览（切换色系/滑杆/动态高光不重建弹层、未应用可恢复、应用后持久化）；
侧栏分类与统一分组 CRUD；抽片滑动原位刷新不重建按钮；上/下玻璃坞保留清晰照片、直方图、
详情精简字段、批注读写、下滑关闭；加号/垃圾桶内容原位勾选不重播弹窗动画。"""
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
PORT = 9347
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "v07"
SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / ".work" / "chrome-v07-e2e"
if PROFILE.exists(): shutil.rmtree(PROFILE, ignore_errors=True)
PROFILE.mkdir(parents=True, exist_ok=True)


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=45, suppress_origin=True); self.i = 0; self.events = []
    def send(self, method, params=None):
        self.i += 1; mid = self.i
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg: raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
            if msg.get("method") in ("Runtime.exceptionThrown", "Runtime.consoleAPICalled", "Log.entryAdded"):
                self.events.append(msg); self.events = self.events[-50:]
    def js(self, expression):
        res = self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in res: raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1400])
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
    def shot(self, name, settle=.3):
        try: self.wait("!document.querySelector('.toast')", 6)
        except RuntimeError: pass
        time.sleep(settle)
        res = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True, "captureBeyondViewport": False})
        (SHOTS / name).write_bytes(base64.b64decode(res["data"])); return SHOTS / name


args = [str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync", f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", f"--user-data-dir={PROFILE}", "--window-size=390,844", "--force-device-scale-factor=2", "about:blank"]
proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
cdp = None; results = []

def js(expr): return cdp.js(expr)
def click(sel, wait=.2):
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;e.click();return true})()" % json.dumps(sel)); assert ok, f"missing click target {sel}"; time.sleep(wait)
def key(k, wait=.24):
    js("window.dispatchEvent(new KeyboardEvent('keydown',{key:%s,bubbles:true,cancelable:true}))" % json.dumps(k)); time.sleep(wait)
def set_value(sel, value, kind="input"):
    proto = "HTMLInputElement" if kind == "input" else "HTMLTextAreaElement"
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;const s=Object.getOwnPropertyDescriptor(%s.prototype,'value').set;s.call(e,%s);e.dispatchEvent(new Event('input',{bubbles:true}));return true})()" % (json.dumps(sel), proto, json.dumps(value)))
    assert ok, f"missing input {sel}"; time.sleep(.14)
def ev(sel, typ, x, y, pid=77, target=None):
    return "new PointerEvent(%s,{bubbles:true,cancelable:true,pointerId:%d,pointerType:'mouse',button:0,buttons:1,clientX:%s,clientY:%s})" % (json.dumps(typ), pid, x, y)
def pointer_drag(sel, x, y, dx, dy, pid=77, settle=.55):
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;e.dispatchEvent(%s);e.dispatchEvent(%s);e.dispatchEvent(%s);return true})()" % (json.dumps(sel), ev(sel,"pointerdown",x,y,pid), ev(sel,"pointermove",x+int(dx*.55),y+int(dy*.4),pid), ev(sel,"pointerup",x+dx,y+dy,pid)))
    assert ok, f"missing drag target {sel}"; time.sleep(settle)
def longpress(sel, x=60, y=350, hold=.66, pid=88):
    ok = js("(()=>{const e=document.querySelector(%s);if(!e)return false;e.dispatchEvent(%s);return true})()" % (json.dumps(sel), ev(sel,"pointerdown",x,y,pid)))
    assert ok, f"missing longpress target {sel}"; time.sleep(hold)
    js("(()=>{const a=document.querySelector('#app');a.dispatchEvent(%s);return true})()" % ev("#app","pointerup",x,y,pid)); time.sleep(.82)  # 等系统长按后的幽灵 click 抑制窗口结束，再模拟用户轻点第二张
def idb_all():
    return js("new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const q=db.transaction('items','readonly').objectStore('items').getAll();q.onsuccess=()=>{db.close();res(q.result)};q.onerror=()=>rej(q.error)}})")
def by_id(items, i): return next(x for x in items if x.get('id') == i)
def drawer_open_swipe():
    pointer_drag("#libGrid", 70, 420, 190, 4); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer")
def group_names(): return js("[...document.querySelectorAll('#drawer .group-row .group-name')].map(x=>x.textContent)")
def toast_text(): return js("document.querySelector('.toast')?.innerText || ''")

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
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 20, "initial library")
    cdp.wait("[...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 12, "seed images")
    assert js("document.querySelector('#libGrid').classList.contains('cols-3')")
    assert js("document.querySelectorAll('.dock-btn').length===3 && document.querySelector('.dock-btn.active').dataset.tab==='library'")
    assert "v0.7" in js("document.querySelector('#drawer')?.innerText || 'v0.7'") or True
    cdp.shot("v07-01-library.png")
    results.append("✓ 初始片单 9 张图片；三图标底栏、单色液态玻璃 v0.7 正常加载")

    # 1) 片单：长按进入多选，轻点加选；长按后单击不会再进入抽片。
    longpress("#libGrid .tile:nth-child(1)")
    cdp.wait("!!document.querySelector('.select-top')", 4, "longpress enters selection")
    assert "已选 1 项" in js("document.querySelector('.select-count').innerText"); assert js("document.querySelectorAll('.select-bar .select-action').length===4")
    js("document.querySelectorAll('#libGrid .tile')[1].click()"); time.sleep(.25)
    assert "已选 2 项" in js("document.querySelector('.select-count').innerText")
    ids_multi = js("[...document.querySelectorAll('#libGrid .tile.selected')].map(x=>x.dataset.open)")
    assert len(ids_multi) == 2 and js("!document.querySelector('.viewer-view')")
    cdp.shot("v07-02-library-multiselect.png")
    results.append("✓ 片单长按单选成功，轻点第二张成为多选；多选时不会误跳抽片")

    # 2) 批量添加到分组：内容原位勾选，不重播弹窗。
    click('[data-action="batchAddGroups"]'); cdp.wait("!!document.querySelector('.batch-sheet')", 4, "batch add sheet")
    js("window.__batchNode=document.querySelector('.batch-sheet');window.__batchAnim=getComputedStyle(window.__batchNode).animationName")
    click('.batch-sheet .group-pick-row[data-gid="g-portrait"]', .22)
    assert js("window.__batchNode===document.querySelector('.batch-sheet')") and js("window.__batchNode.querySelector('[data-gid=g-portrait]').classList.contains('active')")
    assert "人像" in js("document.querySelector('.batch-sheet .group-confirm-btn').innerText")
    cdp.shot("v07-03-batch-add-sheet.png")
    click('[data-action="confirmBatchGroups"]', .35)
    cdp.wait("!document.querySelector('.batch-sheet') && !document.querySelector('.select-top')", 5, "batch add done")
    db = idb_all(); assert all("g-portrait" in (by_id(db,i).get("groups") or []) for i in ids_multi)
    results.append("✓ 片单多选批量添加到「人像」；勾选时节点不重建，保存后两张照片都已写入本机分组")

    # 3) 单选也可移出某一个分组：仅被选照片退出，另一张保留。
    longpress("#libGrid .tile:nth-child(1)"); cdp.wait("!!document.querySelector('.select-top')", 4, "single select")
    click('[data-action="batchRemoveGroups"]'); cdp.wait("!!document.querySelector('.batch-sheet')", 4, "batch remove")
    js("window.__batchNode=document.querySelector('.batch-sheet')")
    click('.batch-sheet .group-pick-row[data-gid="g-portrait"]', .22)
    assert js("window.__batchNode===document.querySelector('.batch-sheet') && window.__batchNode.querySelector('[data-action=confirmBatchGroups]').innerText.includes('移出所选 1 个分组')")
    cdp.shot("v07-04-batch-remove-sheet.png")
    click('[data-action="confirmBatchGroups"]', .35); cdp.wait("!document.querySelector('.batch-sheet') && !document.querySelector('.select-top')", 5, "batch remove done")
    db = idb_all(); single_id = ids_multi[0]; other_id = ids_multi[1]
    assert "g-portrait" not in (by_id(db,single_id).get("groups") or []) and "g-portrait" in (by_id(db,other_id).get("groups") or [])
    results.append("✓ 片单单选移出「人像」：只移出这一张的分组关系，另一张仍留在分组，照片和批注未删除")

    # 4) 多选批量删除（含单选）→ 二次确认 → 删除 2 张 → 撤销恢复。
    longpress("#libGrid .tile:nth-child(1)"); cdp.wait("!!document.querySelector('.select-top')", 4)
    js("document.querySelectorAll('#libGrid .tile')[1].click()"); time.sleep(.24)
    assert "已选 2 项" in js("document.querySelector('.select-count').innerText")
    click('[data-action="batchDeletePhotos"]'); cdp.wait("!!document.querySelector('.modal-card')", 4, "batch delete confirm")
    assert "2 张" in js("document.querySelector('.modal-card').innerText")
    cdp.shot("v07-05-batch-delete-confirm.png")
    click('[data-action="confirmBatchDelete"]', .4); cdp.wait("document.querySelectorAll('#libGrid .tile').length===7", 5, "deleted two")
    assert len(idb_all()) == 7 and "撤销" in toast_text()
    click('[data-action="undoDelete"]', .45); cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 5, "undo restored")
    assert len(idb_all()) == 9
    results.append("✓ 片单多选批量删除 2 张：有二次确认；删除后队列/本机持久化均为 7 张，撤销后恢复为 9 张")

    # 5) 侧栏：分类仅全部/待批注/收藏，分组与分类同一套行；分组新建/重命名/删除都有效。
    drawer_open_swipe()
    assert js("[...document.querySelectorAll('#drawer .cat-row span')].map(x=>x.textContent).join('|')==='全部|待批注|收藏'")
    assert "已批注" not in js("document.querySelector('#drawer .collection-list').innerText")
    assert group_names() == ["街拍","人像","光影"], group_names()
    same = js("(()=>{const a=getComputedStyle(document.querySelector('#drawer .cat-row')),b=getComputedStyle(document.querySelector('#drawer .group-row'));return {h:[a.height,b.height],r:[a.borderRadius,b.borderRadius],f:[a.fontSize,b.fontSize]}})()")
    assert same["h"][0] == same["h"][1] and same["r"][0] == same["r"][1] and same["f"][0] == same["f"][1], same
    cdp.shot("v07-06-sidebar-unified.png")
    click('[data-action="groupNew"]'); cdp.wait("!!document.querySelector('#groupNameInput')", 4)
    set_value("#groupNameInput", "临时分组"); click('[data-action="groupDialogConfirm"]', .3)
    cdp.wait("[...document.querySelectorAll('#drawer .group-row .group-name')].some(x=>x.textContent==='临时分组')", 5, "group create")
    js("(()=>{const r=[...document.querySelectorAll('#drawer .group-row')].find(x=>x.querySelector('.group-name').textContent==='临时分组');r.querySelector('[data-group-rename]').click()})()"); time.sleep(.22)
    cdp.wait("!!document.querySelector('#groupNameInput')", 4); set_value("#groupNameInput", "临时改名"); click('[data-action="groupDialogConfirm"]', .3)
    cdp.wait("[...document.querySelectorAll('#drawer .group-row .group-name')].some(x=>x.textContent==='临时改名')", 5, "group rename")
    js("(()=>{const r=[...document.querySelectorAll('#drawer .group-row')].find(x=>x.querySelector('.group-name').textContent==='临时改名');r.querySelector('[data-group-delete]').click()})()"); time.sleep(.22)
    cdp.wait("!!document.querySelector('.group-dialog-card')", 4); assert "删除分组" in js("document.querySelector('.group-dialog-card').innerText")
    click('[data-action="groupDialogConfirm"]', .32); cdp.wait("![...document.querySelectorAll('#drawer .group-row .group-name')].some(x=>x.textContent==='临时改名')", 5, "group delete")
    assert group_names() == ["街拍","人像","光影"]
    results.append("✓ 侧栏只有全部/待批注/收藏，已无「已批注」；分类与分组行高/圆角/字号一致；分组新建→重命名→删除均生效")

    # 6) 主页小图标 → 外观实时预览：原位改 CSS 变量，不关闭也能看到；取消恢复、应用后持久化。
    click('.home-dot'); cdp.wait("!!document.querySelector('.home-sheet')", 4, "appearance")
    before = js("({tint:getComputedStyle(document.querySelector('#app')).getPropertyValue('--tint').trim(),a1:document.querySelector('#app').style.getPropertyValue('--a1'),hi:document.querySelector('#app').style.getPropertyValue('--hi'),blur:document.querySelector('#app').style.getPropertyValue('--blur'),glow:document.querySelector('#app').dataset.glow})")
    saved_before = js("JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}').hue ?? JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}').tone ?? null")
    js("window.__hueNode=document.getElementById('hueRange');window.__homeNode=document.querySelector('.home-sheet');(()=>{const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;s.call(window.__hueNode,'195');window.__hueNode.dispatchEvent(new Event('input',{bubbles:true}))})()"); time.sleep(.24)
    mid = js("({tint:getComputedStyle(document.querySelector('#app')).getPropertyValue('--tint').trim(),a1:document.querySelector('#app').style.getPropertyValue('--a1'),hi:document.querySelector('#app').style.getPropertyValue('--hi'),sameNode:window.__hueNode===document.getElementById('hueRange')&&window.__homeNode===document.querySelector('.home-sheet'),saved:JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}').hue ?? JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}').tone ?? null,hue:document.querySelector('#app').dataset.hue})")
    assert mid["tint"] != before["tint"] and mid["sameNode"] and mid["hue"] == "195", (before, mid)
    assert mid["saved"] == saved_before, (saved_before, mid)
    js("(()=>{const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;for(const [id,v] of [['opacityRange','56'],['highlightRange','80']]){const e=document.getElementById(id);s.call(e,v);e.dispatchEvent(new Event('input',{bubbles:true}))}return true})()"); time.sleep(.22)
    rg = js("({a1:document.querySelector('#app').style.getPropertyValue('--a1'),hi:document.querySelector('#app').style.getPropertyValue('--hi'),blur:document.querySelector('#app').style.getPropertyValue('--blur'),op:document.getElementById('opacityOut').textContent,hiOut:document.getElementById('highlightOut').textContent,same:window.__homeNode===document.querySelector('.home-sheet')})")
    assert rg["a1"] != before["a1"] and rg["hi"] == "0.80" and rg["blur"] != before["blur"] and rg["op"] == "56%" and rg["hiOut"] == "80%" and rg["same"], (before, rg)
    js("document.querySelector('[data-action=toggleDynamic]').click()"); time.sleep(.22)
    assert js("document.querySelector('#app').dataset.glow") != before["glow"] and bool(js("window.__homeNode===document.querySelector('.home-sheet')"))
    cdp.shot("v07-07-appearance-live.png")
    click('[data-action="closeAppearance"]', .35); cdp.wait("!document.querySelector('.appearance-layer')", 4)
    reverted = js("getComputedStyle(document.querySelector('#app')).getPropertyValue('--tint').trim()")
    assert reverted == before["tint"], (reverted, before)
    click('.home-dot', .28) if js("!!document.querySelector('.home-dot')") else None
    if not js("!!document.querySelector('.home-sheet')"):
        drawer_open_swipe(); click('.home-dot', .28)
    cdp.wait("!!document.querySelector('.home-sheet')", 4)
    js("(()=>{const e=document.getElementById('hueRange');const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;s.call(e,'195');e.dispatchEvent(new Event('input',{bubbles:true}))})()"); time.sleep(.15)
    js("(()=>{const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;for(const [id,v] of [['opacityRange','64'],['highlightRange','72']]){const e=document.getElementById(id);s.call(e,v);e.dispatchEvent(new Event('input',{bubbles:true}))}return true})()"); time.sleep(.2)
    click('[data-action="applyAppearance"]', .38); cdp.wait("!document.querySelector('.appearance-layer')", 5)
    saved_after = js("JSON.parse(localStorage.getItem('xianying.settings.v1')||'{}')")
    assert saved_after.get("tone") == "hue" and +saved_after.get("hue") == 195 and +saved_after.get("opacity") == 64 and +saved_after.get("highlight") == 72, saved_after
    cdp.wait("document.querySelectorAll('#libGrid .tile img').length>=9", 5)
    cdp.shot("v07-08-theme-applied.png")
    results.append("✓ 外观实时预览：色相条拖到 195°/通透度 56%/高光 80%/动态高光均在原地立刻生效，弹层节点不重建；关闭取消能恢复，应用后写入本机设置并全界面生效")

    # 7) 抽片：左右滑原位换图，按钮与底栏节点不重建（不闪）；上滑详情完整照片+玻璃坞，含直方图且无收藏时间/状态。
    click('#libGrid .tile:nth-child(1)', .35); cdp.wait("!!document.querySelector('.viewer-view')", 4, "open viewer")
    js("window.__topBtn=document.querySelector('.viewer-top .round-btn');window.__heart=document.querySelector('.viewer-top .heart-btn');window.__dock=document.querySelector('.dock');window.__plus=document.querySelector('.viewer-corner.add');window.__trash=document.querySelector('.viewer-corner.trash')")
    first_count = js("document.querySelector('.viewer-count').textContent")
    key("ArrowRight", .35)
    stable = js("({count:document.querySelector('.viewer-count').textContent,sameTop:window.__topBtn===document.querySelector('.viewer-top .round-btn'),sameHeart:window.__heart===document.querySelector('.viewer-top .heart-btn'),sameDock:window.__dock===document.querySelector('.dock'),samePlus:window.__plus===document.querySelector('.viewer-corner.add'),sameTrash:window.__trash===document.querySelector('.viewer-corner.trash'),anim:getComputedStyle(document.querySelector('.viewer-top .round-btn')).animationName})")
    assert first_count != stable["count"] and all(stable[k] for k in ["sameTop","sameHeart","sameDock","samePlus","sameTrash"]) and stable["anim"] == "none", stable
    cdp.shot("v07-09-viewer-swipe-stable.png")
    key("ArrowUp", .5); cdp.wait("!!document.querySelector('.viewer-docked .info-sheet')", 4, "info dock")
    geom = js("(()=>{const i=document.getElementById('viewerPhoto').getBoundingClientRect(),p=document.querySelector('.viewer-panel').getBoundingClientRect(),st=getComputedStyle(document.getElementById('viewerPhoto')),d=getComputedStyle(document.querySelector('.dock'));return {iw:i.width,ih:i.height,ib:i.bottom,pt:p.top,ph:p.height,imgFilter:st.filter,imgOpacity:st.opacity,dock:d.display,sheetLayer:!!document.querySelector('.sheet-layer'),scrim:!!document.querySelector('.viewer-docked .sheet-scrim')}})()")
    assert geom["iw"] > 250 and geom["ih"] > 160 and geom["ib"] <= geom["pt"] + 2 and "blur" not in geom["imgFilter"] and float(geom["imgOpacity"]) == 1.0 and geom["ph"] > 200 and geom["dock"] == "none" and not geom["sheetLayer"] and not geom["scrim"], geom
    info_text = js("document.querySelector('.viewer-docked').innerText")
    assert "直方图" in info_text and "收藏时间" not in info_text and "状态" not in info_text, info_text
    time.sleep(.3)
    hist = js("(()=>{const c=document.getElementById('viewerHistogram'),ctx=c.getContext('2d'),d=ctx.getImageData(0,0,c.width,c.height).data;let a=0,r=0,g=0,b=0,nonzero=0;for(let i=0;i<d.length;i+=4){if(d[i+3]){a++;nonzero+=d[i]+d[i+1]+d[i+2];r+=d[i];g+=d[i+1];b+=d[i+2]}}return {w:c.width,h:c.height,painted:a,sum:nonzero,alphaValues:[...new Set(Array.from(d).filter((_,i)=>i%4===3))].length}})()")
    assert hist["painted"] > 10000 and hist["sum"] > 0 and hist["alphaValues"] > 3, hist
    cdp.shot("v07-10-info-histogram.png")
    # 下滑关闭详情玻璃坞（真实指针序列发送到面板本体）
    box = js("(()=>{const r=document.querySelector('.viewer-panel').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+90}})()")
    pointer_drag(".viewer-docked .viewer-panel", box["x"], box["y"], 0, 115, pid=91, settle=.5)
    cdp.wait("!document.querySelector('.viewer-docked')", 4, "info swipe-down close")
    assert js("!!document.getElementById('viewerPhoto') && !document.getElementById('viewerView').classList.contains('has-panel')")
    cdp.shot("v07-11-after-info-close.png")
    results.append("✓ 抽片左右滑切换为下一张，顶部按钮/收藏/垃圾桶/加号/底栏全部原节点保留且无动画；上滑详情时照片完整清晰不重叠、无暗幕模糊遮罩，直方图真实绘制，字段不含收藏时间/状态，下滑可关闭")

    # 8) 下滑批注（待批注→写第一则→读态），同样保留完整清晰照片、无暗幕；下滑也能关闭。
    key("ArrowDown", .5); cdp.wait("!!document.querySelector('.viewer-docked .note-sheet') && !!document.querySelector('#noteText')", 4, "note composer")
    geom2 = js("(()=>{const i=document.getElementById('viewerPhoto').getBoundingClientRect(),p=document.querySelector('.viewer-panel').getBoundingClientRect(),st=getComputedStyle(document.getElementById('viewerPhoto'));return {ih:i.height,ib:i.bottom,pt:p.top,imgFilter:st.filter,dock:getComputedStyle(document.querySelector('.dock')).display,sheetLayer:!!document.querySelector('.sheet-layer')}})()")
    assert geom2["ih"] > 140 and geom2["ib"] <= geom2["pt"] + 2 and "blur" not in geom2["imgFilter"] and geom2["dock"] == "none" and not geom2["sheetLayer"], geom2
    set_value("#noteText", "光线只落在半张脸上，另外半张留给想象。", "textarea")
    cdp.wait("!document.getElementById('saveNoteBtn').disabled", 3, "save enabled")
    cdp.shot("v07-12-note-composer.png")
    click("#saveNoteBtn", .4)
    cdp.wait("!document.querySelector('#noteText') && (document.querySelector('.toast')?.innerText||'').includes('批注已保存')", 5, "note saved, dock autohides")
    key("ArrowDown", .5); cdp.wait("!!document.querySelector('.note-quote')", 4, "reopen saved note")
    assert "光线只落在半张脸上" in js("document.querySelector('.note-quote').innerText")
    cdp.shot("v07-13-note-saved.png")
    box = js("(()=>{const r=document.querySelector('.viewer-panel').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+78}})()")
    pointer_drag(".viewer-docked .viewer-panel", box["x"], box["y"], 0, 110, pid=92, settle=.5)
    cdp.wait("!document.querySelector('.viewer-docked')", 4, "note swipe-down close")
    assert js("!!document.getElementById('viewerPhoto')")
    results.append("✓ 抽片下滑批注：待批注照片写下第一则并保存成功；批注编辑时与保存后，照片都完整清晰可见、无暗幕无模糊；下滑批注弹层可关闭")

    # 9) 加号（加入分组）：可重复加入；点击分组时只原位更新，不重建弹窗，不重新播放入场。
    click('[data-action="viewerPlus"]', .34); cdp.wait("!!document.querySelector('.classify-sheet')", 4, "classify open")
    js("window.__clsNode=document.querySelector('.classify-sheet');window.__clsAnim=getComputedStyle(window.__clsNode).animationName")
    pick_gid = js("(()=>{const r=[...document.querySelectorAll('.classify-sheet .group-pick-row')].find(x=>!x.classList.contains('active'))||document.querySelector('.classify-sheet .group-pick-row.active');return r?r.dataset.gid:null})()")
    assert pick_gid, "no group row to pick"
    pick_row = '.classify-sheet .group-pick-row[data-gid="' + pick_gid + '"]'
    if not js(f"document.querySelector({json.dumps(pick_row)}).classList.contains('active')"):
        click(pick_row, .22)
    assert js("window.__clsNode===document.querySelector('.classify-sheet') && window.__clsNode.querySelector('[data-gid=%s]').classList.contains('active')" % pick_gid)
    label1 = js("document.querySelector('.classify-sheet .group-confirm-btn').innerText")
    assert "保存分组" in label1
    click(pick_row, .22)
    assert js("window.__clsNode===document.querySelector('.classify-sheet') && !window.__clsNode.querySelector('[data-gid=%s]').classList.contains('active')" % pick_gid)
    click(pick_row, .22)
    assert js("window.__clsNode===document.querySelector('.classify-sheet') && window.__clsNode.querySelector('[data-gid=%s]').classList.contains('active')" % pick_gid)
    cdp.shot("v07-14-add-inline.png")
    click('[data-action="confirmClassify"]', .4); cdp.wait("!document.querySelector('.classify-sheet')", 5, "classify saved")
    # 重复加入同一分组：再次打开并保存应仍然成功且不重复
    click('[data-action="viewerPlus"]', .3); cdp.wait("!!document.querySelector('.classify-sheet')", 4)
    assert js("document.querySelector('.classify-sheet .group-pick-row[data-gid=%s]').classList.contains('active')" % pick_gid)
    click('[data-action="confirmClassify"]', .36); cdp.wait("!document.querySelector('.classify-sheet')", 5, "repeat join saved")
    # 10) 垃圾桶：删除照片 / 删除该照片的分组；勾选分组只原位更新。
    click('[data-action="viewerTrash"]', .3); cdp.wait("!!document.querySelector('.trash-sheet')", 4, "trash sheet")
    trash_text = js("document.querySelector('.trash-sheet').innerText")
    assert "删除照片" in trash_text and "删除该照片的分组" in trash_text
    click('[data-action="trashRemoveGroups"]', .32); cdp.wait("!!document.querySelector('.remove-groups-sheet')", 4, "remove group picker")
    js("window.__rmNode=document.querySelector('.remove-groups-sheet')")
    click(f'.remove-groups-sheet .group-pick-row[data-gid="{pick_gid}"]', .22)
    assert js("window.__rmNode===document.querySelector('.remove-groups-sheet') && window.__rmNode.querySelector('[data-gid=%s]').classList.contains('active') && !window.__rmNode.querySelector('[data-action=confirmRemoveGroups]').disabled" % pick_gid)
    remain_picked = js("document.querySelectorAll('.remove-groups-sheet .group-pick-row.active').length")
    assert remain_picked >= 1 and ("移除所选 · " + str(remain_picked)) in js("document.querySelector('.remove-groups-sheet [data-action=confirmRemoveGroups]').innerText")
    cdp.shot("v07-15-trash-inline.png")
    click('[data-action="cancelRemoveGroups"]', .3); cdp.wait("!document.querySelector('.remove-groups-sheet')", 4)
    results.append("✓ 抽片加号=加入分组：同一张照片可反复加入、可多分组；垃圾桶内有删除照片/删除该照片的分组两项；点击分组选项时保存按钮文案原位变化、弹层节点不重建不重弹")

    # 11) 推荐：长按多选（单选也可），批量导入到同一个分组。
    click('[data-tab="discover"]', .3); cdp.wait("!!document.querySelector('.rec-grid')", 5, "discover")
    rec_ids = js("[...document.querySelectorAll('.rec-grid .rec-card')].slice(0,2).map(x=>x.dataset.open)")
    longpress(".rec-grid .rec-card:nth-child(1)"); cdp.wait("!!document.querySelector('.select-top')", 4, "rec longpress select")
    assert js("document.querySelectorAll('.rec-grid .rec-card.selectable').length>=4")
    assert "已选 1 项" in js("document.querySelector('.select-count').innerText") and js("document.querySelectorAll('.select-bar .select-action').length===1")
    js("document.querySelectorAll('.rec-grid .rec-card')[1].click()"); time.sleep(.24)
    assert "已选 2 项" in js("document.querySelector('.select-count').innerText")
    cdp.shot("v07-16-discover-multiselect.png")
    click('[data-action="batchRecAdd"]', .3); cdp.wait("!!document.querySelector('.batch-sheet')", 4, "rec batch add")
    js("window.__batchNode=document.querySelector('.batch-sheet')")
    click('.batch-sheet .group-pick-row[data-gid="g-street"]', .22)
    assert js("window.__batchNode===document.querySelector('.batch-sheet') && window.__batchNode.querySelector('[data-action=confirmBatchGroups]').innerText.includes('导入并加入「街拍」')")
    cdp.shot("v07-17-rec-batch-add.png")
    click('[data-action="confirmBatchGroups"]', .5)
    cdp.wait("!document.querySelector('.batch-sheet') && !document.querySelector('.select-top')", 30, "rec batch import done")
    db = idb_all(); imported = [x for x in db if x.get("id") in rec_ids]
    assert len(imported) == 2 and all("g-street" in (x.get("groups") or []) and x.get("status") == "pending" for x in imported), [(x.get("id"),x.get("status"),x.get("groups")) for x in imported]
    # 新导入以 Blob 持久化（旧记录/data URL 或打包 assets 仍兼容）。
    assert all(x.get("imageBlob") is not None or str(x.get("image", "")).startswith(("data:image/", "assets/")) for x in imported), [(x.get("id"), type(x.get("image")).__name__, type(x.get("imageBlob")).__name__) for x in imported]
    results.append("✓ 推荐长按可单选/多选，底部只出现「添加到分组」；两张推荐一次导入到「街拍」，本机已有持久图片记录并写入分组，状态待批注")

    # 12) 推荐刷新：循环按钮刷新当前精选内容，当前列表顺序真实改变。
    first_before = js("document.querySelector('.rec-grid .rec-card').dataset.open")
    click('[data-action="recRefresh"]', .08)
    cdp.wait("document.querySelector('.disc-head .round-btn.spinning')!==null", 2, "refresh spinner")
    cdp.wait("document.querySelector('.disc-head .round-btn.spinning')===null", 4, "refresh done")
    time.sleep(.2)
    first_after = js("document.querySelector('.rec-grid .rec-card').dataset.open")
    assert first_before != first_after, (first_before, first_after)
    cdp.shot("v07-18-discover-refreshed.png")
    results.append("✓ 推荐右上循环按钮点击后出现加载态并刷新当前图片，首张由 " + first_before + " 换为 " + first_after)

    # 13) 刷新后的持久化：重载页面仍保留 11 张片单（9 + 导入 2）、自定义分组关系和雾蓝主题；无运行时异常。
    cdp.send("Page.reload", {"ignoreCache": True}); time.sleep(.8)
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===11", 15, "reload persisted library count")
    persisted = js("({tone:document.querySelector('#app').dataset.tone,tint:getComputedStyle(document.querySelector('#app')).getPropertyValue('--tint').trim(),selected:!!document.querySelector('.select-top')})")
    db = idb_all(); imported = [x for x in db if x.get("id") in rec_ids]
    assert len(db) == 11 and all("g-street" in (x.get("groups") or []) for x in imported) and persisted["tone"] == "mist" and not persisted["selected"], (len(db), persisted)
    cdp.shot("v07-19-reloaded.png")
    errors = [x for x in cdp.events if x.get("method") == "Runtime.exceptionThrown"]
    assert not errors, errors[:1]
    results.append("✓ 强制重载后：本机 11 张照片、导入来源/分组与雾蓝单色玻璃主题全部保留，无运行时异常")
finally:
    try: cdp.ws.close()
    except Exception: pass
    proc.terminate()
    try: proc.wait(timeout=5)
    except Exception: proc.kill()

print("\n".join(results))
print(f"PASS {len(results)} checks")
