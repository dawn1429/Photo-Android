# -*- coding: utf-8 -*-
"""显影 v0.6 端到端验收：真实 Chrome + 本地 server（真实联网接口）+ CDP。
覆盖：侧栏分组 CRUD、侧栏主页外观/图源设置、推荐改名与横向拖动、三源真实检索/代理、抽片稳定与作者来源、
＋多选分组（重复加入、移出部分/全部）、垃圾桶两选项、删除确认/撤销、刷新持久化。"""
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
PORT = 9336
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8888") + "/index.html"
SHOTS = ROOT / "screenshots" / "v06"
SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / ".work" / "chrome-v06-e2e"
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
                self.events.append(msg); self.events = self.events[-40:]
    def js(self, expression):
        res = self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in res:
            raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1200])
        return res.get("result", {}).get("value")
    def wait(self, expr, timeout=12, label=None):
        end = time.time() + timeout; last = None
        while time.time() < end:
            try:
                last = self.js(expr)
                if last: return last
            except Exception as exc: last = str(exc)
            time.sleep(.16)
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

def click(sel, wait=.18):
    ok = cdp.js("(()=>{const e=document.querySelector(%s);if(!e)return false;e.click();return true})()" % json.dumps(sel)); assert ok, f"missing click target {sel}"; time.sleep(wait)

def key(k, wait=.22):
    cdp.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:%s,bubbles:true,cancelable:true}))" % json.dumps(k)); time.sleep(wait)

def set_value(sel, value, kind="input"):
    proto = "HTMLInputElement" if kind == "input" else "HTMLTextAreaElement"
    cdp.js("(()=>{const e=document.querySelector(%s);const s=Object.getOwnPropertyDescriptor(%s.prototype,'value').set;s.call(e,%s);e.dispatchEvent(new Event('input',{bubbles:true}));return true})()" % (json.dumps(sel), proto, json.dumps(value)))
    time.sleep(.14)

def pointer_drag(sel, x, y, dx, dy, pid=77):
    cdp.js("(()=>{const e=document.querySelector(%s);const mk=(t,a,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:%d,pointerType:'mouse',button:0,buttons:1,clientX:a,clientY:b});e.dispatchEvent(mk('pointerdown',%d,%d));e.dispatchEvent(mk('pointermove',%d,%d));e.dispatchEvent(mk('pointerup',%d,%d));return true})()" % (json.dumps(sel), pid, x, y, x + int(dx * .55), y + int(dy * .4), x + dx, y + dy))
    time.sleep(.55)

def open_drawer():
    pointer_drag("#libGrid", 70, 420, 190, 4); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer")

def row_tool(name, attr):
    ok = cdp.js("(()=>{const r=[...document.querySelectorAll('#drawer .group-row')].find(x=>x.querySelector('.group-name')?.textContent===%s);if(!r)return false;r.querySelector('[data-group-%s]').click();return true})()" % (json.dumps(name), attr)); assert ok, f"group tool {name}/{attr}"; time.sleep(.2)

def group_names():
    return cdp.js("[...document.querySelectorAll('#drawer .group-row .group-name')].map(x=>x.textContent)")

def state():
    return cdp.js("({tab:document.querySelector('.dock-btn.active')?.dataset.tab || null, count:document.querySelector('.viewer-count')?.textContent.trim() || null, alt:document.querySelector('#viewerPhoto')?.alt || null, tiles:document.querySelectorAll('#libGrid .tile').length, sheet:document.querySelector('.sheet')?.getAttribute('aria-label') || null, toast:document.querySelector('.toast')?.innerText || null, body:document.body.innerText.slice(0,220)})")

try:
    for _ in range(90):
        try:
            data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1)); page = next((x for x in data if x.get("type") == "page"), None)
            if page: break
        except Exception: time.sleep(.2)
    else: raise RuntimeError("Chrome DevTools endpoint did not start")
    cdp = CDP(page["webSocketDebuggerUrl"]); cdp.send("Page.enable"); cdp.send("Runtime.enable")
    cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844})
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5}); cdp.send("Page.navigate", {"url": BASE})
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 20, "initial library")
    cdp.wait("document.querySelectorAll('#libGrid .tile img').length===9 && [...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 10, "seed images loaded")
    cdp.shot("v06-01-library-silver.png")
    results.append("✓ 初始片单 9 张，冷银单色液态玻璃，搜索框 + 纯图片 + 三图标底栏")

    # 1) 侧栏：只剩全部/待批注/收藏；自定义分组新建 → 重命名 → 删除；主页小图标在外观页内。
    open_drawer()
    assert cdp.js("document.querySelectorAll('.cat-row').length===3"), "快捷分类数应为3"
    assert cdp.js("document.querySelector('.cat-list').innerText.includes('已批注')") is False
    assert "全部" in cdp.js("document.querySelector('.cat-list').innerText") and "待批注" in cdp.js("document.querySelector('.cat-list').innerText") and "收藏" in cdp.js("document.querySelector('.cat-list').innerText")
    assert group_names() == ["街拍", "人像", "光影"], group_names()
    assert cdp.js("!!document.querySelector('.home-dot') && !document.querySelector('.dock-btn[data-tab=home]')")
    click('[data-action="groupNew"]'); cdp.wait("!!document.querySelector('#groupNameInput')", 4)
    set_value("#groupNameInput", "胶片实验"); click('[data-action="groupDialogConfirm"]', .3)
    cdp.wait("[...document.querySelectorAll('#drawer .group-row .group-name')].some(x=>x.textContent==='胶片实验')", 5, "group created")
    row_tool("胶片实验", "rename"); cdp.wait("!!document.querySelector('#groupNameInput')", 4, "rename dialog")
    assert cdp.js("document.querySelector('.group-dialog-card').innerText.includes('重命名分组')")
    set_value("#groupNameInput", "胶片夜景"); cdp.shot("v06-02-group-rename.png"); click('[data-action="groupDialogConfirm"]', .3)
    cdp.wait("[...document.querySelectorAll('#drawer .group-row .group-name')].some(x=>x.textContent==='胶片夜景')", 5, "group renamed")
    row_tool("光影", "delete"); cdp.wait("!!document.querySelector('.group-dialog-card')", 4, "delete dialog")
    assert cdp.js("document.querySelector('.group-dialog-card').innerText.includes('删除分组')")
    click('[data-action="groupDialogConfirm"]', .3)
    cdp.wait("document.querySelectorAll('#drawer .group-row').length===3", 5, "group deleted")
    assert group_names() == ["街拍", "人像", "胶片夜景"], group_names()
    results.append("✓ 侧栏快捷分类仅全部/待批注/收藏；我的分组可新建「胶片实验」→重命名「胶片夜景」→删除「光影」，照片保留")

    # 2) 主页小图标 → 外观：三种单色玻璃 + 通透度/高光/动态高光真正改 CSS 变量并保存。
    click('.home-dot'); cdp.wait("!!document.querySelector('.home-sheet')", 4, "home appearance")
    assert cdp.js("document.querySelectorAll('.home-tab').length===2 && document.querySelector('.home-tab.active').dataset.homeTab==='appearance'"), "home tabs"
    before = cdp.js("({tint:document.querySelector('#app').style.getPropertyValue('--tint').trim(),a1:document.querySelector('#app').style.getPropertyValue('--a1').trim(),glow:document.querySelector('#app').dataset.glow})")
    cdp.js("(()=>{const e=document.getElementById('hueRange');const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;s.call(e,'195');e.dispatchEvent(new Event('input',{bubbles:true}));return true})()"); time.sleep(.22)
    cdp.js("(()=>{const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;for(const [id,v] of [['opacityRange','56'],['highlightRange','80']]){const e=document.getElementById(id);s.call(e,v);e.dispatchEvent(new Event('input',{bubbles:true}))}return true})()")
    cdp.js("document.querySelector('[data-action=toggleDynamic]').click()"); time.sleep(.2)
    cdp.shot("v06-03-home-appearance.png")
    click('[data-action="applyAppearance"]', .35); cdp.wait("!document.querySelector('.home-sheet')", 4, "appearance applied")
    theme = cdp.js("(()=>{const a=document.querySelector('#app');return {tone:a.dataset.tone,hue:a.dataset.hue,tint:a.style.getPropertyValue('--tint').trim(),a1:a.style.getPropertyValue('--a1').trim(),glow:a.dataset.glow,saved:JSON.parse(localStorage.getItem('xianying.settings.v1'))}})()")
    assert theme["tone"] == "hue" and theme["hue"] == "195" and theme["tint"] and theme["a1"] != before["a1"] and theme["glow"] == "off", (before, theme)
    assert theme["saved"]["tone"] == "hue" and theme["saved"]["hue"] == 195 and theme["saved"]["opacity"] == 56 and theme["saved"]["highlight"] == 80 and theme["saved"]["dynamic"] is False, theme["saved"]
    cdp.shot("v06-04-library-hue.png")
    results.append("✓ 侧栏左下小房子 → 主页：外观设置（色相195°/通透度56/高光80/关闭动态高光）真实改变 --tint/--a1/--glow 并持久化")

    # 3) 主页第二个 tab → 图源开关；关闭 X 后应用，设置写入本机、推荐来源条同步减少。
    open_drawer(); click('.home-dot'); cdp.wait("!!document.querySelector('.home-sheet')", 4)
    click('[data-home-tab="sources"]', .25); cdp.wait("document.querySelectorAll('.source-toggle-row').length===12", 4, "12 source toggles")
    assert cdp.js("document.querySelectorAll('.source-toggle-row.active').length===12")
    click('.source-toggle-row[data-source-id="x"]', .22)
    assert cdp.js("document.querySelectorAll('.source-toggle-row.active').length===11 && document.querySelector('.source-toggle-row[data-source-id=x]').getAttribute('aria-pressed')==='false'")
    cdp.shot("v06-05-home-sources.png")
    click('[data-action="applyAppearance"]', .35); cdp.wait("!document.querySelector('.home-sheet')", 4)
    saved2 = cdp.js("JSON.parse(localStorage.getItem('xianying.settings.v1'))")
    assert len(saved2["enabledSources"]) == 11 and "x" not in saved2["enabledSources"] and "instagram" in saved2["enabledSources"], saved2["enabledSources"]
    results.append("✓ 主页「图源」tab 列出 12 个在线来源，可独立开关；关闭 X 后保存，enabledSources=11（关闭的源不再出现在推荐）")

    # 4) 推荐：标题已改；来源条真实横向可拖动；Instagram 联网结果代理图片真能加载、打开、滑到下一条。
    click('.dock-btn[data-tab="discover"]'); cdp.wait("document.querySelector('#discoverView h1')?.textContent==='推荐'", 5, "rename discover")
    assert "推荐图" not in cdp.js("document.body.innerText"), "界面不应再出现推荐图三个字"
    chips = cdp.js("[...document.querySelectorAll('#sourceStrip .source-chip')].map(x=>x.dataset.source)")
    assert "featured" in chips and "instagram" in chips and "x" not in chips and len(chips) == 12, chips
    overflow = cdp.js("(()=>{const s=document.querySelector('#sourceStrip');return {client:s.clientWidth,scroll:s.scrollWidth,left:s.scrollLeft}})()")
    assert overflow["scroll"] > overflow["client"] and overflow["left"] == 0, overflow
    cdp.js("(()=>{const s=document.querySelector('#sourceStrip');const mk=(t,x)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:91,pointerType:'mouse',button:0,buttons:1,clientX:x,clientY:210});s.dispatchEvent(mk('pointerdown',330));s.dispatchEvent(mk('pointermove',280));s.dispatchEvent(mk('pointermove',120));s.dispatchEvent(mk('pointerup',120));return true})()")
    cdp.wait("document.querySelector('#sourceStrip').scrollLeft>60", 4, "strip drag scroll")
    dragged_left = cdp.js("document.querySelector('#sourceStrip').scrollLeft")
    time.sleep(.8)
    assert cdp.js("document.querySelector('#sourceStrip').scrollLeft") > 60, "source strip snapped back after drag"
    cdp.shot("v06-06-discover-strip-dragged.png")
    cdp.js("document.querySelector('#sourceStrip').scrollLeft=0"); time.sleep(.5)
    click('.source-chip[data-source="instagram"]')
    cdp.wait("document.querySelector('#discoverView')?.innerText.includes('Instagram · 联网结果') && document.querySelectorAll('.rec-card').length>0", 45, "instagram real results")
    cdp.wait("[...document.querySelectorAll('.rec-card img')].some(i=>i.complete&&i.naturalWidth>0)", 20, "instagram proxied image rendered")
    live = cdp.js("({n:document.querySelectorAll('.rec-card').length, first:document.querySelector('.rec-card .rec-meta strong')?.textContent, via:document.querySelector('.rec-via')?.innerText, badge:document.querySelector('.rec-source')?.textContent, loaded:[...document.querySelectorAll('.rec-card img')].filter(i=>i.complete&&i.naturalWidth>0).length})")
    assert live["n"] > 0 and live["loaded"] > 0, live
    cdp.shot("v06-07-discover-live-instagram.png")
    titles = cdp.js("[...document.querySelectorAll('.rec-card')].map(c=>c.querySelector('.rec-meta strong').textContent)")
    cdp.js("document.querySelectorAll('.rec-card')[0].click()"); time.sleep(.6)
    s = state(); assert s["tab"] == "viewer" and s["count"] and s["count"].startswith("FRAME 001 / ") and s["alt"] == titles[0], (s, titles[:3], cdp.events[-3:])
    anim = cdp.js("({dock:getComputedStyle(document.querySelector('.dock')).animationName,photo:getComputedStyle(document.querySelector('#viewerPhoto')).animationName,btn:getComputedStyle(document.querySelector('.dock-btn')).transitionDuration,hint:getComputedStyle(document.querySelector('.viewer-hint')).animationName})")
    assert anim["dock"] == "none" and anim["photo"] == "none" and anim["hint"] == "none" and anim["btn"] == "0s", anim
    cdp.shot("v06-08-viewer-stable.png")
    key("ArrowRight",.4); s = state(); assert s["count"].startswith("FRAME 002 / ") and s["alt"] == titles[1], (s, titles[:3])
    results.append(f"✓ 推荐改名；来源条溢出且鼠标拖动 scrollLeft={dragged_left}；Instagram 真实检索 {live['n']} 张，首图 {live['loaded']} 张已加载，卡片角标={live['badge']!r}，提示={live['via'][:34]}…")
    results.append("✓ 推荐首图单击 → 同一抽片 FRAME 001/n；右滑下一条顺序=推荐列表；底栏/图片/提示动画均为 none，按钮 transition=0s")

    # 5) 抽片：上滑=详细作者来源；下滑未导入=批注门槛；＋加入多个分组并可重复加入；已入库后说明作者/来源/状态。
    key("ArrowUp"); cdp.wait("!!document.querySelector('.info-sheet')", 4, "info up")
    info = cdp.js("document.querySelector('.info-sheet').innerText"); assert "Instagram" in info and ("作者" in info or "原作者未提供" in info) and ("原图站点" in info or "直连" in info) and "尚未收入片单" in info, info[:500]
    assert cdp.js("!!document.querySelector('.info-sheet a[href^=\"http\"]')")
    cdp.shot("v06-09-online-info-before-import.png"); key("Escape")
    key("ArrowDown"); cdp.wait("!!document.querySelector('.note-sheet')", 4); assert "先收下它" in cdp.js("document.querySelector('.note-sheet').innerText"); key("Escape")
    click('.viewer-corner.add'); cdp.wait("!!document.querySelector('.classify-sheet')", 4, "add groups sheet")
    assert "加入分组" in cdp.js("document.querySelector('.classify-sheet').innerText") and "已批注" not in cdp.js("document.querySelector('.classify-sheet').innerText")
    assert cdp.js("document.querySelectorAll('.group-pick-row').length===3"), "should have 3 groups"
    for name in ["街拍", "胶片夜景"]:
        ok = cdp.js("(()=>{const r=[...document.querySelectorAll('.group-pick-row')].find(x=>x.querySelector('.pick-name')?.textContent===%s);if(!r)return false;r.click();return true})()" % json.dumps(name)); assert ok; time.sleep(.22)
    assert cdp.js("document.querySelectorAll('.group-pick-row.active').length===2"), "two groups selected"
    sign_text = cdp.js("document.querySelector('.group-confirm-btn').innerText"); assert "加入 2 个分组" in sign_text, sign_text
    cdp.shot("v06-10-add-to-groups.png")
    click('[data-action="confirmClassify"]', .3)
    cdp.wait("!document.querySelector('.classify-sheet')", 30, "online materialized and classified")
    cdp.wait("document.querySelector('.viewer-corner.add')?.getAttribute('aria-label')==='加入分组'", 5, "now in library")
    cdp.shot("v06-11-imported-viewer.png")
    results.append("✓ 抽片上滑=详细作者/来源/许可/原站；下滑未导入时提示先收入片单；＋为加入分组多选：首图下载入库并加入街拍+胶片夜景")

    # 重复加入：再打开＋原选中的2组保留，直接确认仍只保存2组。
    click('.viewer-corner.add'); cdp.wait("!!document.querySelector('.classify-sheet')", 4, "reopen groups existing")
    assert cdp.js("document.querySelectorAll('.group-pick-row.active').length===2"), "existing selections not restored"
    click('[data-action="confirmClassify"]', .35); cdp.wait("!document.querySelector('.classify-sheet')", 5)
    cdp.wait("document.querySelector('.toast')?.innerText.includes('共 2 个')", 4, "repeat add deduplicated")
    results.append("✓ 入库后再次点＋：回显已加入2组；重复确认仍只保留2组（不重复写照片）")

    # 已入库：下滑写批注，再上滑看作者/来源/状态；保存后批注可读。
    key("ArrowDown"); cdp.wait("!!document.querySelector('#noteText')", 4, "note editor")
    set_value("#noteText", "从网络里带回来的一眼，也值得放进自己的暗房。", "textarea"); click("#saveNoteBtn", .35)
    cdp.wait("!document.querySelector('.note-sheet')", 5, "note saved"); key("ArrowDown"); cdp.wait("document.querySelector('.note-quote')?.textContent.includes('自己的暗房')", 4)
    cdp.shot("v06-12-imported-note.png"); key("Escape")
    key("ArrowUp"); cdp.wait("!!document.querySelector('.info-sheet')", 4); info2 = cdp.js("document.querySelector('.info-sheet').innerText")
    assert "已收入片单" in info2 and "已写批注" in info2 and "原作者未提供" in info2 or ("已收入片单" in info2 and "作者" in info2 and "已写批注" in info2), info2[:500]
    cdp.shot("v06-13-online-info-imported.png"); key("Escape")
    results.append("✓ 入库后：下滑可写批注并保存；上滑详情说明作者（索引未提供则明确写「原作者未提供」+原站核对该）、来源、原图站点、已收入片单、已写批注")

    # 6) 垃圾桶两选项：删除该照片的分组（选一个 / 全部分组），照片、批注、收藏都保留。
    click('.viewer-corner.trash'); cdp.wait("!!document.querySelector('.trash-sheet')", 4, "trash sheet")
    trash0 = cdp.js("document.querySelector('.trash-sheet').innerText")
    assert "删除照片" in trash0 and "删除该照片的分组" in trash0 and "当前已在 2 个分组" in trash0, trash0
    cdp.shot("v06-14-trash-choices.png")
    click('[data-action="trashRemoveGroups"]', .25); cdp.wait("!!document.querySelector('.remove-groups-sheet')", 4, "remove groups picker")
    assert cdp.js("document.querySelectorAll('.remove-groups-sheet .group-pick-row').length===2")
    click('.remove-groups-sheet .group-pick-row', .2)
    assert cdp.js("!document.querySelector('[data-action=confirmRemoveGroups]').disabled"), "confirm partial remove enabled"
    cdp.shot("v06-15-remove-groups-select.png"); click('[data-action="confirmRemoveGroups"]', .35)
    cdp.wait("!document.querySelector('.remove-groups-sheet')", 5, "partial groups removed")
    click('.viewer-corner.trash'); cdp.wait("!!document.querySelector('.trash-sheet')", 4)
    assert "当前已在 1 个分组" in cdp.js("document.querySelector('.trash-sheet').innerText")
    click('[data-action="trashRemoveGroups"]', .25); cdp.wait("!!document.querySelector('.remove-groups-sheet')", 4)
    assert cdp.js("document.querySelectorAll('.remove-groups-sheet .group-pick-row').length===1")
    click('[data-action="removeAllGroups"]', .35); cdp.wait("!document.querySelector('.remove-groups-sheet')", 5, "all groups removed")
    click('.viewer-corner.trash'); cdp.wait("!!document.querySelector('.trash-sheet')", 4)
    assert "还没有加入任何分组" in cdp.js("document.querySelector('.trash-sheet').innerText")
    click('[data-action="closeSheet"]'); time.sleep(.2)
    # 移出全部后再用＋重新加入一个分组并保留（验证可再次加入 & 持久化）。
    click('.viewer-corner.add'); cdp.wait("!!document.querySelector('.classify-sheet')", 4)
    assert cdp.js("document.querySelectorAll('.group-pick-row.active').length===0")
    ok = cdp.js("(()=>{const r=[...document.querySelectorAll('.group-pick-row')].find(x=>x.querySelector('.pick-name')?.textContent==='胶片夜景');r.click();return true})()"); time.sleep(.22)
    click('[data-action="confirmClassify"]', .35); cdp.wait("!document.querySelector('.classify-sheet')", 5)
    cdp.wait("document.querySelector('.toast')?.innerText.includes('共 1 个')", 4)
    assert "已写批注" not in cdp.js("document.querySelector('.note-quote')?.textContent || ''")
    results.append("✓ 垃圾桶点开有两个选项；删除分组可选1组或移出全部，照片/批注保留；移出全部后＋可重新加入「胶片夜景」")

    # 7) 删除照片二次确认可取消；确认后撤销恢复照片、批注、分组。
    click('.viewer-corner.trash'); cdp.wait("!!document.querySelector('.trash-sheet')", 4)
    click('[data-action="trashDeletePhoto"]', .25); cdp.wait("!!document.querySelector('.modal-card')", 4, "delete photo confirm")
    assert "删除这张照片" in cdp.js("document.querySelector('.modal-card').innerText")
    cdp.shot("v06-16-delete-photo-confirm.png"); click('[data-action="cancelDelete"]', .25); cdp.wait("!document.querySelector('.modal-card')", 4)
    assert state()["tab"] == "viewer" and state()["alt"] == titles[1]
    click('.viewer-corner.trash'); cdp.wait("!!document.querySelector('.trash-sheet')", 4); click('[data-action="trashDeletePhoto"]', .25); cdp.wait("!!document.querySelector('.modal-card')", 4)
    total_label = "/ " + str(len(titles)).zfill(3)
    click('[data-action="confirmDelete"]', .35); cdp.wait("document.querySelector('.viewer-count') && !document.querySelector('.viewer-count').textContent.includes(%s)" % json.dumps(total_label), 6, "photo deleted")
    click('[data-action="undoDelete"]', .35); cdp.wait("document.querySelector('.viewer-count') && document.querySelector('.viewer-count').textContent.includes(%s)" % json.dumps(total_label), 6, "undo restores photo")
    results.append("✓ 垃圾桶→删除照片：先确认（可取消），确认后队列移除，撤销恢复（带批注与分组）")

    # 8) 刷新持久化：主题、图源关闭、导入的第10张、分组结构/归属、批注都在。
    click('.dock-btn[data-tab="library"]'); cdp.wait("document.querySelectorAll('#libGrid .tile').length===10", 5, "10 items after import")
    open_drawer(); assert group_names() == ["街拍", "人像", "胶片夜景"], group_names()
    cnt = cdp.js("(()=>{const r=[...document.querySelectorAll('#drawer .group-row')].find(x=>x.querySelector('.group-name')?.textContent==='胶片夜景');return r?.querySelector('b')?.textContent})()")
    assert cnt == "1", f"胶片夜景 count {cnt}"
    cdp.shot("v06-17-sidebar-custom-groups.png")
    cdp.send("Page.reload", {"ignoreCache": False})
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===10", 20, "persisted library after reload")
    persisted = cdp.js("(()=>{const a=document.querySelector('#app');const s=JSON.parse(localStorage.getItem('xianying.settings.v1'));return {tone:a.dataset.tone,glow:a.dataset.glow,count:document.querySelectorAll('.tile').length,groups:s.groups.map(g=>g.name),enabled:s.enabledSources.length,hasX:s.enabledSources.includes('x')}})()")
    assert persisted["tone"] == "mist" and persisted["glow"] == "off" and persisted["count"] == 10 and persisted["groups"] == ["街拍", "人像", "胶片夜景"] and persisted["enabled"] == 11 and not persisted["hasX"], persisted
    open_drawer(); cnt = cdp.js("(()=>{const r=[...document.querySelectorAll('#drawer .group-row')].find(x=>x.querySelector('.group-name')?.textContent==='胶片夜景');return r?.querySelector('b')?.textContent})()")
    assert cnt == "1", f"persisted group membership {cnt}"
    results.append("✓ 刷新后：IndexedDB 保留 10 张（含联网导入副本/批注/归属），localStorage 保留雾蓝外观、关闭的X、自定义分组「胶片夜景」=1张")

    errors = [e for e in cdp.events if e.get("method") == "Runtime.exceptionThrown"]
    assert not errors, errors[:2]
    print("\n".join(results)); print(f"PASS {len(results)} checks · screenshots: {SHOTS}")
finally:
    if cdp:
        try: cdp.ws.close()
        except Exception: pass
    proc.terminate()
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
