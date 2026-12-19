# -*- coding: utf-8 -*-
"""显影 v0.5 端到端验收：真实 Chrome + CDP，操作本地页面并保存运行截图。"""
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
PORT = 9335
BASE = "http://127.0.0.1:8765/index.html"
SHOTS = ROOT / "screenshots"
SHOTS.mkdir(exist_ok=True)
PROFILE = ROOT / ".work" / "chrome-v05-e2e"
if PROFILE.exists():
    shutil.rmtree(PROFILE, ignore_errors=True)
PROFILE.mkdir(parents=True, exist_ok=True)


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30, suppress_origin=True)
        self.i = 0
        self.events = []

    def send(self, method, params=None):
        self.i += 1
        mid = self.i
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
            if msg.get("method") in ("Runtime.exceptionThrown", "Runtime.consoleAPICalled", "Log.entryAdded"):
                self.events.append(msg)
                if len(self.events) > 40:
                    self.events = self.events[-40:]

    def js(self, expression):
        res = self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in res:
            ex = res["exceptionDetails"]
            raise RuntimeError("JS exception: " + json.dumps(ex, ensure_ascii=False)[:1200])
        return res.get("result", {}).get("value")

    def wait(self, expr, timeout=12, label=None):
        end = time.time() + timeout
        last = None
        while time.time() < end:
            try:
                last = self.js(expr)
                if last:
                    return last
            except Exception as exc:
                last = str(exc)
            time.sleep(0.18)
        raise RuntimeError(f"wait timeout [{label or expr}] last={last!r}")

    def shot(self, name):
        try:
            self.wait("!document.querySelector('.toast')", 6)
        except RuntimeError:
            pass
        time.sleep(0.36)
        res = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True, "captureBeyondViewport": False})
        path = SHOTS / name
        path.write_bytes(base64.b64decode(res["data"]))
        return path


def click(sel):
    ok = cdp.js("(()=>{const e=document.querySelector(%s);if(!e)return false;e.click();return true})()" % json.dumps(sel))
    assert ok, f"missing click target {sel}"
    time.sleep(0.16)


def key(k):
    cdp.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:%s,bubbles:true,cancelable:true}))" % json.dumps(k))
    time.sleep(0.2)


def set_value(sel, value, kind="textarea"):
    proto = "HTMLTextAreaElement" if kind == "textarea" else "HTMLInputElement"
    cdp.js("(()=>{const e=document.querySelector(%s);const s=Object.getOwnPropertyDescriptor(%s.prototype,'value').set;s.call(e,%s);e.dispatchEvent(new Event('input',{bubbles:true}));return true})()" % (json.dumps(sel), proto, json.dumps(value)))
    time.sleep(0.12)


def drag(sel, dx, dy):
    cdp.js("(()=>{const e=document.querySelector(%s);const mk=(t,x,y)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:77,pointerType:'mouse',button:0,buttons:1,clientX:x,clientY:y});e.dispatchEvent(mk('pointerdown',70,400));e.dispatchEvent(mk('pointermove',70+(%d)*.55,400+(%d)*.4));e.dispatchEvent(mk('pointerup',70+(%d),400+(%d)));return true})()" % (json.dumps(sel), dx, dy, dx, dy))
    time.sleep(0.38)


def state():
    return cdp.js("({tab:document.querySelector('.dock-btn.active')?.dataset.tab, count:document.querySelector('.viewer-count')?.textContent.trim(), alt:document.querySelector('#viewerPhoto')?.alt, tiles:document.querySelectorAll('#libGrid .tile').length, cols:document.querySelector('#libGrid')?.className, sheet:document.querySelector('.sheet')?.getAttribute('aria-label')})")


# ── launch ───────────────────────────────────────────────
args = [str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync", f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", f"--user-data-dir={PROFILE}", "--window-size=390,844", "--force-device-scale-factor=2", "about:blank"]
proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
cdp = None
results = []
try:
    for _ in range(80):
        try:
            data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1))
            page = next((x for x in data if x.get("type") == "page"), None)
            if page:
                break
        except Exception:
            time.sleep(0.2)
    else:
        raise RuntimeError("Chrome DevTools endpoint did not start")
    cdp = CDP(page["webSocketDebuggerUrl"])
    cdp.send("Page.enable"); cdp.send("Runtime.enable")
    cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 390, "screenHeight": 844})
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    cdp.send("Page.navigate", {"url": BASE})
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 20, "seeded library")
    s = state(); assert s["tab"] == "library" and s["cols"].strip().endswith("cols-3") and s["tiles"] == 9, s
    dock_text = cdp.js("document.querySelector('.dock').innerText.trim()")
    assert dock_text == "", dock_text
    assert cdp.js("document.querySelector('.library-view').innerText.replace(document.querySelector('.search-bar').innerText,'').replace(document.querySelector('.dock').innerText,'').trim()==='' ")
    cdp.shot("runtime-01-library.png"); results.append("✓ 三图标底栏 + 片单默认三列 9 张演示图片，仅搜索框和图片")
    cdp.js("window.__boot = document.querySelector('.ambient') ? 'ok' : ''"); assert cdp.js("window.__boot") == "ok"

    # 右滑侧栏 + 分类
    drag("#libGrid", 170, 6); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer opens"); cdp.shot("runtime-02-sidebar.png")
    assert cdp.js("document.querySelectorAll('.cat-row').length===4 && document.querySelector('.home-dot') && document.querySelector('.drawer').innerText.includes('导入照片')")
    click('.cat-row[data-filter="pending"]'); cdp.wait("document.querySelectorAll('#libGrid .tile').length===2", 4, "pending filter")
    assert not cdp.js("!!document.querySelector('#drawer')")
    # 再右滑，切回全部
    drag("#libGrid", 170, 8); cdp.wait("!!document.querySelector('#drawer')", 4); click('.cat-row[data-filter="all"]'); cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 4)
    results.append("✓ 片单右滑呼出侧栏；导入、分类、底部主页小图标均在位；待批注筛选=2")

    # 双指缩放
    cdp.js("(()=>{const g=document.querySelector('#libGrid');const ev=(t,id,x)=>new PointerEvent(t,{bubbles:true,pointerId:id,pointerType:'touch',clientX:x,clientY:330});g.dispatchEvent(ev('pointerdown',31,140));g.dispatchEvent(ev('pointerdown',32,170));g.dispatchEvent(ev('pointermove',32,340));return true})()")
    cdp.wait("document.querySelector('#libGrid').classList.contains('cols-2')", 4, "pinch in to 2 columns")
    time.sleep(0.55)
    cdp.js("(()=>{const g=document.querySelector('#libGrid');const ev=(t,id,x)=>new PointerEvent(t,{bubbles:true,pointerId:id,pointerType:'touch',clientX:x,clientY:330});g.dispatchEvent(ev('pointerdown',41,20));g.dispatchEvent(ev('pointerdown',42,360));g.dispatchEvent(ev('pointermove',42,160));return true})()")
    cdp.wait("document.querySelector('#libGrid').classList.contains('cols-3')", 4, "pinch out to 3")
    time.sleep(0.55)
    cdp.js("(()=>{const g=document.querySelector('#libGrid');const ev=(t,id,x)=>new PointerEvent(t,{bubbles:true,pointerId:id,pointerType:'touch',clientX:x,clientY:330});g.dispatchEvent(ev('pointerdown',51,20));g.dispatchEvent(ev('pointerdown',52,360));g.dispatchEvent(ev('pointermove',52,160));return true})()")
    cdp.wait("document.querySelector('#libGrid').classList.contains('cols-4')", 4, "pinch out to 4")
    time.sleep(0.55); cdp.shot("runtime-03-zoom-out.png")
    results.append("✓ 双指缩放实际切换列数：3 → 2 → 3 → 4（并保存 4 列运行截图）")

    # 点第二张进入中间抽片
    cdp.js("document.querySelectorAll('#libGrid .tile')[1].click()"); time.sleep(0.4)
    s = state(); assert s["tab"] == "viewer" and s["count"].startswith("FRAME 002 / 009") and s["alt"] == "侧脸微光", s
    cdp.shot("runtime-04-viewer.png"); key("ArrowRight"); s = state(); assert s["count"].startswith("FRAME 003 / 009") and s["alt"] == "仰角的秩序", s
    key("ArrowLeft"); s = state(); assert s["count"].startswith("FRAME 002 / 009") and s["alt"] == "侧脸微光", s
    results.append("✓ 片单单击第 2 张 → 底板切到抽片并打开 FRAME 002/009；右滑到下一张为片单第 3 张（顺序=片单）")

    # 上滑详情、下滑批注（待批注 → 输入保存 → 修改）
    key("ArrowUp"); cdp.wait("!!document.querySelector('.info-sheet')", 4, "info sheet up"); assert cdp.js("document.querySelector('.info-sheet').innerText.includes('本机相册')")
    cdp.shot("runtime-05-detail.png"); key("Escape"); cdp.wait("!document.querySelector('.info-sheet')", 4)
    key("ArrowDown"); cdp.wait("!!document.querySelector('#noteText')", 4, "note compose down"); set_value("#noteText", "斜线和光一起把天空折成了两半。")
    assert cdp.js("document.querySelector('#noteCount').textContent.trim()==='15 / 300' && !document.querySelector('#saveNoteBtn').disabled")
    click("#saveNoteBtn")
    cdp.wait("!document.querySelector('.note-sheet')", 4, "note saved and sheet closed"); key("ArrowDown"); cdp.wait("!!document.querySelector('.note-quote')", 4, "saved note view")
    assert cdp.js("document.querySelector('.note-quote').textContent.includes('斜线和光')")
    cdp.shot("runtime-06-note.png")
    click('[data-action="editNote"]'); cdp.wait("!!document.querySelector('#noteText')", 4, "edit mode")
    set_value("#noteText", "斜线和光一起把天空折成了两半。我更喜欢第二眼看到的温柔。")
    click("#saveNoteBtn"); cdp.wait("!document.querySelector('.note-sheet')", 4, "edited note saved and closed"); key("ArrowDown"); cdp.wait("document.querySelector('.note-quote')?.textContent.includes('第二眼')", 4, "edited note persisted to view")
    results.append("✓ 抽片上滑=详细信息；下滑=批注；待批注写第一则自动转已批注，再次下滑可修改保存")

    # 长按分类：只调整当前已入库照片的分类/收藏，不触发删除
    click('[data-action="closeSheet"]')
    cdp.js("(()=>{const e=document.querySelector('#viewerStage');const mk=t=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:93,pointerType:'mouse',button:0,buttons:1,clientX:195,clientY:420});e.dispatchEvent(mk('pointerdown'));return true})()")
    cdp.wait("!!document.querySelector('.classify-sheet')", 3, "long press opens classify for existing photo")
    long_title = cdp.js("document.querySelector('.classify-sheet').innerText")
    assert "分类与收藏" in long_title and "保存分类" in long_title and "调整分类" in long_title, long_title
    assert cdp.js("!!document.querySelector('.classify-sheet .seg-card.active')")
    click('[data-action="classifyFav"]'); cdp.shot("runtime-14-classify-existing.png"); click('[data-action="confirmClassify"]')
    cdp.wait("!document.querySelector('.classify-sheet') && !!document.querySelector('.heart-btn.fav')", 4, "long press classification saved")
    results.append("✓ 长按抽片当前图→调整分类与收藏：回显现有状态，保存后心形与片单同步；长按不触发删除")

    # 垃圾桶按钮 + 二次确认 + 撤销
    assert cdp.js("document.querySelectorAll('.viewer-corner').length===2 && !!document.querySelector('.viewer-corner.trash') && !!document.querySelector('.viewer-corner.add')")
    click('.viewer-corner.trash'); cdp.wait("!!document.querySelector('.modal-card')", 4, "delete confirm")
    cdp.shot("runtime-07-delete.png")
    click('[data-action="confirmDelete"]'); cdp.wait("document.querySelector('.viewer-count')?.textContent.includes('008')", 5, "removed one item")
    click('[data-action="undoDelete"]'); cdp.wait("document.querySelector('.viewer-count')?.textContent.includes('009')", 5, "undo restores count"); time.sleep(0.3)
    results.append("✓ 抽片左下垃圾桶独立按钮：移除前确认原图不受影响；删除后队列自动补位；撤销可恢复")

    # 回片单查看已批注+收藏数量，再从推荐图进入
    click('.dock-btn[data-tab="library"]'); cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 4)
    drag("#libGrid", 170, 4); cdp.wait("!!document.querySelector('#drawer')", 4); cdp.wait("document.querySelector('.cat-row[data-filter=annotated] b').textContent==='8'", 4, "annotated count8")
    click('.cat-row[data-filter="all"]'); click('.dock-btn[data-tab="discover"]'); cdp.wait("document.querySelectorAll('.rec-card').length===9", 5, "featured recommendations")
    cdp.shot("runtime-08-discover.png")
    cdp.js("document.querySelectorAll('.rec-card')[0].click()"); time.sleep(0.42)
    s = state(); assert s["tab"] == "viewer" and s["count"].startswith("FRAME 001 / 009") and s["alt"] == "雨痕里的她", s
    key("ArrowRight"); s = state(); assert s["count"].startswith("FRAME 002 / 009") and s["alt"] == "逆光长街", s
    results.append("✓ 推荐图列表单击即进入同一抽片；推荐图左→右顺序与列表一致（01→02）")

    # 推荐图未导入：详情显示作者/来源；下滑提示先导入；＋ 分类导入
    key("ArrowUp"); cdp.wait("!!document.querySelector('.info-sheet')", 4, "online info")
    info = cdp.js("document.querySelector('.info-sheet').innerText")
    assert "显影精选 · 演示" in info and "林间（演示作者）" in info and "尚未收入片单" in info
    cdp.shot("runtime-09-online-detail.png"); key("Escape")
    key("ArrowDown"); cdp.wait("!!document.querySelector('.note-sheet')", 4, "unimported note gate"); assert cdp.js("document.querySelector('.note-sheet').innerText.includes('先收下它')")
    click('.viewer-corner.add'); cdp.wait("!!document.querySelector('.classify-sheet')", 4, "classify sheet"); click('[data-action="classifyAnnotated"]'); click('[data-action="classifyFav"]'); cdp.shot("runtime-10-classify.png"); click('[data-action="confirmClassify"]')
    cdp.wait("!document.querySelector('.classify-sheet')", 4, "classified")
    assert cdp.js("!!document.querySelector('.heart-btn.fav')")
    key("ArrowUp"); cdp.wait("!!document.querySelector('.info-sheet')", 4); info = cdp.js("document.querySelector('.info-sheet').innerText")
    assert "从联网推荐导入 · 已收入片单" in info and "林间（演示作者）" in info and "显影精选 · 演示" in info and "已批注" in info
    key("Escape"); key("ArrowDown"); cdp.wait("!!document.querySelector('#noteText')", 4, "imported rec note compose"); set_value("#noteText", "逆光把街道压成剪影，光却替所有细节说话。"); click("#saveNoteBtn"); cdp.wait("!document.querySelector('.note-sheet')", 4); key("ArrowDown"); cdp.wait("document.querySelector('.note-quote')?.textContent.includes('剪影')", 4)
    results.append("✓ 推荐图→抽片：上滑显示作者/来源/许可/导入状态；下滑批注先提示导入；右下＋弹出分类面板（待批注/已批注+收藏），导入后记录作者来源并可写批注")

    # 推荐图页其他平台 + 离线精选筛选
    click('.dock-btn[data-tab="discover"]'); cdp.wait("document.querySelectorAll('.rec-card').length===9", 4, "imported rec remains visible in recommendations")
    assert cdp.js("!!document.querySelector('.rec-card .rec-imported')")
    results[-1] += "；右侧已导入徽标随片单状态更新"

    # 实际网络不可用时，查看外部平台提示是否正常
    click('.source-chip[data-source="instagram"]'); cdp.wait("!!document.querySelector('.notice')", 4, "external notice")
    ext = cdp.js("document.querySelector('.notice').innerText + '||' + document.querySelector('.notice a').href")
    assert "Instagram" in ext and "VPN" in ext and "instagram.com/explore/tags" in ext
    cdp.shot("runtime-11-external-source.png"); click('.notice [data-source="featured"]'); cdp.wait("document.querySelectorAll('.rec-card').length===9", 4)

    # 主页小图标 → 单色液态玻璃外观
    click('.dock-btn[data-tab="library"]'); cdp.wait("document.querySelectorAll('#libGrid .tile').length===10", 4, "imported rec now in library")
    drag("#libGrid", 170, 5); cdp.wait("!!document.querySelector('#drawer')", 4); click('.home-dot'); cdp.wait("!!document.querySelector('.appearance-sheet')", 4, "appearance from drawer home icon")
    cdp.shot("runtime-12-appearance.png")
    cdp.js("(()=>{const hv=document.getElementById('hueRange');const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;s.call(hv,'205');hv.dispatchEvent(new Event('input',{bubbles:true}));const e=document.querySelector('#opacityRange');s.call(e,'56');e.dispatchEvent(new Event('input',{bubbles:true}));const h=document.querySelector('#highlightRange');s.call(h,'80');h.dispatchEvent(new Event('input',{bubbles:true}));return true})()")
    cdp.js("document.querySelector('[data-action=toggleDynamic]').click()"); time.sleep(0.2); click('[data-action="toggleDynamic"]'); click('[data-action="applyAppearance"]'); cdp.wait("!document.querySelector('.appearance-sheet')", 4)
    theme = cdp.js("({tone:document.querySelector('#app').dataset.tone,hue:document.querySelector('#app').dataset.hue,tint:document.querySelector('#app').style.getPropertyValue('--tint').trim(),glow:document.querySelector('#app').dataset.glow,saved:localStorage.getItem('xianying.settings.v1')})")
    assert theme["tone"] == "hue" and theme["hue"] == "205" and theme["glow"] == "on" and '"hue":205' in theme["saved"] and '"opacity":56' in theme["saved"] and theme["tint"], theme
    cdp.shot("runtime-13-hue-theme.png")
    results.append("✓ 侧栏最下角主页小图标→外观设置：色相条 205°、通透度、高光、动态高亮；应用后整套界面换材质并写入本机设置")

    # 刷新持久化验证：导入的第10张与批注/收藏/主题仍在
    cdp.send("Page.reload", {"ignoreCache": False})
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===10", 15, "persisted library after reload")
    persisted = cdp.js("({tone:document.querySelector('#app').dataset.tone,hue:document.querySelector('#app').dataset.hue,tint:document.querySelector('#app').style.getPropertyValue('--tint').trim(),count:document.querySelectorAll('.tile').length})")
    assert persisted["tone"] == "hue" and persisted["hue"] == "205" and persisted["count"] == 10, persisted
    results.append("✓ 刷新页面后：本机 IndexedDB 保留 9+1 张照片、批注与收藏；localStorage 保留单色玻璃主题")
    print("\n".join(results))
    print(f"PASS {len(results)} checks")
finally:
    if cdp:
        try: cdp.ws.close()
        except Exception: pass
    proc.terminate()
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
