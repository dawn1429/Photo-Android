# -*- coding: utf-8 -*-
"""Photo v0.19.2 验收（桌面 Chrome 手机视口 + native-android + 模拟原生相册桥）：
1) 侧栏 Logo 完整显示（SVG 512×512 方形、圆角容器、object-fit contain）；
2) 片库多选：仅本机照片时「保存到本地」置灰；含网络来源时可用并只保存网络来源；
3) 抽片长按＝保存到本地，不再弹添加分组；本机照片提示无需保存，网络照片写入原生相册；
4) 页面转场、底部图标弹动、卡片/按钮/抽屉内容动效存在，且安卓轻量模式未禁用。
"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9375
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "v0108"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / "e2e-profile-v0108"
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
    def shot(self, name, settle=.2):
        time.sleep(settle)
        data = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})["data"]
        (SHOTS / name).write_bytes(base64.b64decode(data))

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
    stub = """window.__savedGallery=[];window.__incomingPending=[];window.__ackIds=[];Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{
      getServerInfo:function(){return JSON.stringify({apiBase:'http://127.0.0.1:8765',defaultBase:'http://127.0.0.1:8765',version:'0.19.2'});},
      openServerSettings:function(){},getIncomingImages:function(){return JSON.stringify(window.__incomingPending);},ackIncomingImage:function(id){window.__ackIds.push(id);},
      saveImageToGallery:function(name,mime,b64){window.__savedGallery.push({name:name,mime:mime,len:String(b64||'').length,head:String(b64||'').slice(0,12)});return JSON.stringify({ok:true,name:name,bucket:'Pictures/Photo',uri:'content://mock/photo/'+window.__savedGallery.length});}
    }});"""
    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": stub})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && !document.querySelector('#libGrid .tile.pending')", 30, "seed library")
    assert cdp.js("XY.APP_VERSION") == "0.19.2"
    # 注入一张网络来源照片（origin=online）到片单，模拟推荐自动导入后的网络作品。
    cdp.js("""new Promise((resolve,reject)=>{const c=document.createElement('canvas');c.width=640;c.height=480;const x=c.getContext('2d');const g=x.createLinearGradient(0,0,640,480);g.addColorStop(0,'#245c79');g.addColorStop(1,'#c4783f');x.fillStyle=g;x.fillRect(0,0,640,480);x.fillStyle='#fff';x.font='bold 64px sans-serif';x.fillText('WEB',210,270);c.toBlob(blob=>{if(!blob){reject(new Error('no blob'));return}const r=indexedDB.open('xianying-local-v1');r.onerror=()=>reject(r.error);r.onsuccess=()=>{const db=r.result;const tx=db.transaction('items','readwrite');tx.objectStore('items').put({id:'online-save-test',title:'网络保存测试',filename:'web-test.jpg',imageBlob:blob,thumbBlob:blob,displayBlob:blob,origin:'online',provider:'Openverse',author:'测试作者',authorUrl:'',sourceUrl:'https://example.com/work',license:'CC0',note:'',favorite:false,status:'pending',tags:['测试'],groups:[],addedAt:'2026-12-19T12:00:00+08:00',annotatedAt:null,updatedAt:'2026-12-19T12:00:00+08:00',order:1000,demo:false});tx.oncomplete=()=>{db.close();resolve(true)};tx.onerror=()=>reject(tx.error)}}, 'image/jpeg',.9)})""")
    # 首次冷启动后立即 reload：无头 Chrome 偶尔从内存缓存拿到尚未执行 defer 脚本的空壳页，测试里禁用缓存强制重新取资源
    cdp.send("Network.enable"); cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
    cdp.send("Page.reload", {"ignoreCache": True}); cdp.wait("document.querySelectorAll('#libGrid .tile').length===10 && !document.querySelector('#libGrid .tile.pending')", 25, "library with online-origin item")

    # 1) 侧栏 Logo：方形 512×512 SVG、48px 圆角容器、完整显示不裁切。
    # 直接走与手势相同的同步抽屉入口：模拟 grid 上右滑
    cdp.js("""(()=>{const e=document.querySelector('#libGrid');const mk=(t,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:8,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});e.dispatchEvent(mk('pointerdown',260,500,1));e.dispatchEvent(mk('pointermove',560,502,1));e.dispatchEvent(mk('pointermove',900,504,1));e.dispatchEvent(mk('pointerup',900,504,0));return true})()""")
    cdp.wait("!!document.querySelector('#drawer .brand-logo') && document.querySelector('#drawer .brand-logo').complete && document.querySelector('#drawer .brand-logo').naturalWidth>0", 5, "drawer logo loaded")
    logo = cdp.js("(()=>{const img=document.querySelector('#drawer .brand-logo'),orb=document.querySelector('#drawer .brand-orb'),cs=getComputedStyle(img),os=getComputedStyle(orb);return {src:img.getAttribute('src'),nw:img.naturalWidth,nh:img.naturalHeight,w:cs.width,h:cs.height,fit:cs.objectFit,radius:os.borderRadius,brandAnim:getComputedStyle(document.querySelector('.drawer-brand')).animationName}})()")
    assert logo["src"] == "icons/icon.svg?v=0.19.2" and logo["nw"] == logo["nh"] == 512 and logo["w"] == logo["h"] == "48px" and logo["fit"] == "contain" and logo["radius"] == "12px", logo
    assert "uiRiseIn" in logo["brandAnim"], logo
    cdp.shot("v0108-01-drawer-logo.png", .3)
    print("✓ 侧栏 Logo：SVG 固有尺寸 512×512、48px 圆角方标、object-fit:contain 完整显示；抽屉内容带 uiRiseIn 入场", flush=True)
    time.sleep(.4); cdp.js("document.querySelector('.drawer-scrim').click();true"); cdp.wait("!document.querySelector('#drawer')", 3, "close drawer")

    # 2) 片库多选：先选本机照片 → 「保存到本地」置灰；加选网络来源照片 → 可用并只保存网络照片。
    cdp.js("document.querySelector('#libGrid .tile').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true,pointerId:9,pointerType:'touch',isPrimary:true,button:0,buttons:1,clientX:70,clientY:250}));true")
    cdp.wait("!!document.querySelector('.select-bar')", 3, "selection bar")
    cdp.js("document.getElementById('libGrid').dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,pointerId:9,pointerType:'touch',isPrimary:true,button:0,buttons:0,clientX:70,clientY:250}));true")
    acts = cdp.js("[...document.querySelectorAll('.select-bar .select-action')].map(b=>({a:b.dataset.action,disabled:b.disabled,txt:b.innerText}))")
    assert [a["a"] for a in acts] == ["batchAddGroups", "batchRemoveGroups", "batchSaveLocal", "batchDeletePhotos"], acts
    assert next(a for a in acts if a["a"] == "batchSaveLocal")["disabled"] is True
    cdp.shot("v0108-02-library-local-save-disabled.png", .25)
    time.sleep(.4)  # 等长按后的 suppressClick 窗口结束
    cdp.js("[...document.querySelectorAll('#libGrid .tile')].find(e=>e.dataset.title==='网络保存测试').click();true"); time.sleep(.12)
    save_btn = cdp.js("(()=>{const b=document.querySelector('[data-action=batchSaveLocal]');return {disabled:b.disabled,opacity:getComputedStyle(b).opacity,selected:document.querySelectorAll('#libGrid .tile.selected').length}})()")
    assert save_btn["disabled"] is False and save_btn["selected"] == 2, save_btn
    cdp.shot("v0108-03-library-mixed-save-enabled.png", .2)
    cdp.js("document.querySelector('[data-action=batchSaveLocal]').click();true")
    cdp.wait("window.__savedGallery.length===1", 8, "batch save native call")
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('已保存 1 张到手机相册')", 5, "batch save toast")
    saved1 = cdp.js("window.__savedGallery[0]"); toast_batch = cdp.js("document.querySelector('.toast').innerText")
    assert saved1["name"].startswith("Photo_网络保存测试_") and saved1["name"].endswith(".jpg") and saved1["mime"] == "image/jpeg" and saved1["len"] > 1000, saved1
    assert "跳过 1 张相册已有" in toast_batch, toast_batch
    print(f"✓ 片库多选：仅内置/已有照片时「保存到本地」disabled；混选含网络照片后启用，只写入 1 张 {saved1['name']}，跳过 1 张相册已有", flush=True)
    cdp.js("document.querySelector('[data-action=selectCancel]').click();true"); cdp.wait("document.querySelectorAll('#libGrid .tile.selected').length===0", 4, "cancel selection")

    # 3) 抽片长按：本机照片 → 提示无需保存，不弹分组；网络来源 → 调原生保存到相册，不弹分组。
    cdp.js("document.querySelector('#libGrid .tile').click();true")
    cdp.wait("!!document.getElementById('viewerView')", 5, "local viewer")
    key_anim = cdp.js("({view:document.getElementById('viewerView').classList.contains('view-enter'),name:getComputedStyle(document.getElementById('viewerView')).animationName,dur:parseFloat(getComputedStyle(document.getElementById('viewerView')).animationDuration)||0,dockAnim:getComputedStyle(document.querySelector('.dock-btn.active .ic')).animationName,dockButtons:document.querySelectorAll('.dock-btn').length,dockPill:!!document.querySelector('.dock-pill'),pillTransform:document.querySelector('.dock-pill')?.style.transform||''})")
    assert key_anim["view"] and "viewEnterSoft" in key_anim["name"] and key_anim["dur"] >= .3 and key_anim["dockAnim"] in ("none", "") and key_anim["dockButtons"] == 4 and key_anim["dockPill"] and "translate3d" in key_anim["pillTransform"], key_anim
    cdp.js("document.getElementById('viewerStage').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true,pointerId:21,pointerType:'touch',isPrimary:true,button:0,buttons:1,clientX:195,clientY:420}));true")
    time.sleep(.72)
    cdp.js("document.getElementById('viewerStage').dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,pointerId:21,pointerType:'touch',isPrimary:true,button:0,buttons:0,clientX:195,clientY:420}));true")
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('本来就在本机')", 4, "local longpress toast")
    assert cdp.js("!document.querySelector('.classify-sheet') && window.__savedGallery.length===1") is True
    time.sleep(.35)
    cdp.js("document.querySelector('[data-action=viewerBack]').click();true"); cdp.wait("!!document.querySelector('#libraryView')", 5, "back from local viewer")
    time.sleep(.15)
    cdp.js("[...document.querySelectorAll('#libGrid .tile')].find(e=>e.dataset.title==='网络保存测试').click();true")
    cdp.wait("!!document.getElementById('viewerView')", 5, "online viewer")
    cdp.js("document.getElementById('viewerStage').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true,pointerId:22,pointerType:'touch',isPrimary:true,button:0,buttons:1,clientX:195,clientY:420}));true")
    time.sleep(.72)
    cdp.js("document.getElementById('viewerStage').dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,pointerId:22,pointerType:'touch',isPrimary:true,button:0,buttons:0,clientX:195,clientY:420}));true")
    cdp.wait("window.__savedGallery.length===2", 8, "viewer longpress save native call")
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('已保存到手机相册')", 5, "online longpress toast")
    saved2 = cdp.js("window.__savedGallery[1]"); toast_viewer = cdp.js("document.querySelector('.toast').innerText")
    assert saved2["name"].startswith("Photo_网络保存测试_") and saved2["len"] > 1000 and "Pictures/Photo" in toast_viewer and cdp.js("!document.querySelector('.classify-sheet')") is True, (saved2, toast_viewer)
    cdp.shot("v0108-04-viewer-longpress-saved.png", .2)
    print(f"✓ 抽片长按：本机照片仅提示“本来就在本机，无需再次保存”；网络照片直接保存到 {toast_viewer.split(' · ')[0]}，全程不打开添加分组面板", flush=True)

    # 4) 全局动效：按钮/卡片/搜索框有过渡，dock 与页面转场有动画，安卓轻量模式仍保留。
    anim = cdp.js("(()=>{const cs=(s)=>getComputedStyle(document.querySelector(s));const ms=v=>Math.max(...v.split(',').map(x=>parseFloat(x)||0));return {round:ms(cs('.round-btn').transitionDuration),corner:ms(cs('.viewer-corner').transitionDuration),dock:ms(cs('.dock-btn').transitionDuration)}})()")
    assert anim["round"] >= .15 and anim["corner"] >= .15 and anim["dock"] >= .2, anim
    print(f"✓ 全局动效：页面 viewEnterSoft({key_anim['dur']}s) + 底栏四图标与滑动指示器（{key_anim['pillTransform']}，图标不再各自弹跳） + 按钮/卡片/抽屉/弹层过渡均生效（native-android 下：{anim}）", flush=True)
    print("PASS 6 checks · Photo v0.19.2 Logo / 保存到本地 / 全局动效", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE, ignore_errors=True)
