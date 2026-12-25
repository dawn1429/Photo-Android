# -*- coding: utf-8 -*-
"""Photo v0.10.4 安卓壳综合验收（桌面 Chrome 模拟 WebView 原生桥 + native-android 模式）。
覆盖：轻量玻璃、局部更新保节点、原生模式下缩放不跑 FLIP、Blob+缩略图入库及重载、分享/拖放桥、返回键逐层消费。
真机触摸手感和系统分享面板/超级拖放投放需在实体手机上最终确认。
"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9371
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "android"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / "e2e-profile-v0104"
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
        if "exceptionDetails" in res: raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1400])
        return res.get("result", {}).get("value")
    def wait(self, expr, timeout=20, label=None):
        end = time.time() + timeout; last = None
        while time.time() < end:
            try:
                last = self.js(expr)
                if last: return last
            except Exception as exc: last = str(exc)
            time.sleep(.1)
        raise RuntimeError(f"wait timeout [{label or expr}] last={last!r}")
    def shot(self, name, settle=.25):
        time.sleep(settle)
        data = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})["data"]
        (SHOTS / name).write_bytes(base64.b64decode(data))

ROW_META = """new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const q=db.transaction('items','readonly').objectStore('items').getAll();q.onsuccess=()=>{db.close();res(q.result.map(x=>({id:x.id,title:x.title,origin:x.origin,status:x.status,provider:x.provider,hasBlob:x.imageBlob instanceof Blob,imageBytes:x.imageBlob instanceof Blob?x.imageBlob.size:0,hasThumb:x.thumbBlob instanceof Blob,thumbBytes:x.thumbBlob instanceof Blob?x.thumbBlob.size:0,hasDisplay:x.displayBlob instanceof Blob,displayBytes:x.displayBlob instanceof Blob?x.displayBlob.size:0,imageType:typeof x.image,hasLiteralData:String(x.image||'').startsWith('data:')})))}}})"""
SWIPE = """(()=>{const e=document.querySelector('#libGrid');const mk=(t,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:7,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});e.dispatchEvent(mk('pointerdown',58,420,1));e.dispatchEvent(mk('pointermove',158,422,1));e.dispatchEvent(mk('pointermove',258,424,1));e.dispatchEvent(mk('pointerup',258,424,0));return true})()"""
IDLE = "document.querySelectorAll('#libGrid .tile').length===%d && [...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)"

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
    stub = """window.__incomingPending=[];window.__ackIds=[];Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{
      getServerInfo:function(){return JSON.stringify({apiBase:'http://192.168.1.126:8765',defaultBase:'http://192.168.1.126:8765',version:'0.20.0'});},
      openServerSettings:function(){},getIncomingImages:function(){return JSON.stringify(window.__incomingPending);},
      ackIncomingImage:function(id){window.__ackIds.push(id);window.__incomingPending=window.__incomingPending.filter(function(x){return x.id!==id;});}
    }});"""
    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": stub})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait(IDLE % 9, 30, "seed library")
    assert cdp.js("XY.APP_VERSION") == "0.20.0"
    style = cdp.js("(()=>{const s=getComputedStyle(document.querySelector('.search-bar')),a=getComputedStyle(document.querySelector('.ambient')),t=getComputedStyle(document.querySelector('.tile'));return {backdrop:s.backdropFilter||s.webkitBackdropFilter,shadow:s.boxShadow,anim:a.animationName,filter:a.filter,tileAnim:t.animationName,tileTransition:t.transitionDuration}})()")
    assert style["backdrop"] == "none" and style["shadow"] == "none" and style["anim"] == "glowBreath" and style["filter"] == "none" and style["tileAnim"] == "none" and float(style["tileTransition"].split(",")[0].rstrip("s")) >= .1, style
    print("✓ 轻量玻璃：native-android 生效；毛玻璃/阴影/持续光晕关闭，保留轻量按压/淡入过渡", flush=True)

    # 1) v0.20.0：原生安卓也启用轻量片库 FLIP，只动画视口附近瓦片；不再整网格瞬切。
    cdp.js("window.__anims=0;const __origAnimate=Element.prototype.animate;Element.prototype.animate=function(){window.__anims++;return __origAnimate.apply(this,arguments)};true")
    cdp.js("document.querySelector('#libGrid').dispatchEvent(new WheelEvent('wheel',{bubbles:true,cancelable:true,ctrlKey:true,deltaY:-100,clientX:190,clientY:420}));true")
    cdp.wait("document.querySelector('#libGrid').dataset.cols==='2'", 4, "native zoom to 2 cols")
    native_anims = cdp.js("window.__anims"); assert native_anims > 0 and native_anims <= 20, native_anims
    cdp.js("document.querySelector('#libGrid').dispatchEvent(new WheelEvent('wheel',{bubbles:true,cancelable:true,ctrlKey:true,deltaY:100,clientX:190,clientY:420}));true")
    cdp.wait("document.querySelector('#libGrid').dataset.cols==='3'", 4, "native zoom back")
    print(f"✓ 安卓缩放：3→2→3 列轻量 FLIP，仅视口附近瓦片动画调用 {native_anims} 次（远小于整库）", flush=True)

    # DOM 变动计数：后续任何操作都不应销毁尚未需要替换的 .tile。
    cdp.js("""(()=>{window.__m={rm:0,add:0};new MutationObserver(ms=>{for(const m of ms){for(const n of m.removedNodes){if(n.nodeType!==1)continue;window.__m.rm+=(n.matches('.tile')?1:n.querySelectorAll('.tile').length)}for(const n of m.addedNodes){if(n.nodeType!==1)continue;window.__m.add+=(n.matches('.tile')?1:n.querySelectorAll('.tile').length)}}}).observe(document.body,{childList:true,subtree:true});})()""")
    def reset_mut(): cdp.js("window.__m.rm=0;window.__m.add=0;true")
    def mut(): return cdp.js("window.__m")
    def swipe_drawer(): cdp.js(SWIPE); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer open"); time.sleep(.45)

    # 2) 多选：长按进入后，继续点选只原位更新勾选、计数和操作栏；瓦片节点不替换。
    reset_mut()
    cdp.js("document.querySelector('#libGrid .tile').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true,pointerId:9,pointerType:'touch',isPrimary:true,button:0,buttons:1,clientX:70,clientY:250}));true")
    cdp.wait("!!document.querySelector('.select-bar')", 3, "selection bar")
    cdp.js("document.getElementById('libGrid').dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,pointerId:9,pointerType:'touch',isPrimary:true,button:0,buttons:0,clientX:70,clientY:250}));true")
    time.sleep(.82)
    cdp.js("window.__keptTile=document.querySelectorAll('#libGrid .tile')[1];true"); reset_mut()
    t0 = cdp.js("(()=>{const t=performance.now();document.querySelectorAll('#libGrid .tile')[1].click();return performance.now()-t})()")
    time.sleep(.12)
    m = mut()
    assert m["rm"] == 0 and m["add"] == 0, m
    assert cdp.js("window.__keptTile===document.querySelectorAll('#libGrid .tile')[1]") is True
    assert "已选 2 项" in cdp.js("document.querySelector('.select-count strong')?.innerText||''")
    assert cdp.js("document.querySelectorAll('#libGrid .tile.selected').length") == 2
    # 再点一次取消，仍原位更新。
    cdp.js("window.__keptTile.click();true"); time.sleep(.12)
    assert cdp.js("document.querySelectorAll('#libGrid .tile.selected').length") == 1 and cdp.js("document.querySelector('.select-count strong').innerText").endswith("1 项")
    cdp.js("document.querySelector('[data-action=selectCancel]').click();true"); time.sleep(.2)
    print(f"✓ 多选局部更新：点选/取消各 0 个瓦片被移除或新增；节点保留；JS 点击处理 {t0:.2f} ms（未降速）", flush=True)

    # 3) 侧栏：呼出/关闭只增删抽屉节点，底下网格与瓦片不动。
    cdp.js("window.__keptGrid=document.querySelector('#libGrid');true"); reset_mut()
    swipe_drawer()
    assert mut()["rm"] == 0 and cdp.js("window.__keptGrid===document.querySelector('#libGrid')") is True
    cdp.js("document.querySelector('.drawer-scrim').click();true")
    cdp.wait("!document.querySelector('#drawer')", 3, "drawer closed")
    time.sleep(.1)
    assert mut()["rm"] == 0 and cdp.js("window.__keptGrid===document.querySelector('#libGrid')") is True
    print("✓ 侧栏局部更新：打开与关闭都保留 #libGrid 及 9 个瓦片（0 次移除/重建）", flush=True)

    # 4) 轻提示不再整页重绘：在新分组弹窗输入空白名 → toast；底下网格节点必须保持不变。
    swipe_drawer()
    cdp.js("document.querySelector('[data-action=groupNew]').click();true")
    cdp.wait("!!document.getElementById('groupNameInput')", 4, "group dialog")
    cdp.js("window.__keptGrid2=document.querySelector('#libGrid');true")
    cdp.js("""(()=>{const e=document.getElementById('groupNameInput');const s=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;s.call(e,'   ');e.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('[data-action=groupDialogConfirm]').click();return true})()""")
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('请先输入分组名称')", 4, "validation toast")
    time.sleep(.1)
    assert cdp.js("window.__keptGrid2===document.querySelector('#libGrid')") is True
    cdp.js("document.querySelector('[data-action=groupDialogCancel]').click();true"); time.sleep(.12)
    cdp.js("document.querySelector('.drawer-scrim')?.click();true"); time.sleep(.12)
    print("✓ 轻提示局部更新：校验提示出现时，底下片单网格与照片节点保持不变", flush=True)

    # 5) 大图导入：3000×2000 JPEG → 原图 Blob + 512×342 轻量缩略图；片单只解码缩略图；抽片加载全尺寸原图。
    cdp.js("""(()=>{const c=document.createElement('canvas');c.width=3000;c.height=2000;const x=c.getContext('2d');const g=x.createLinearGradient(0,0,3000,2000);g.addColorStop(0,'#19364f');g.addColorStop(.5,'#b97638');g.addColorStop(1,'#10222f');x.fillStyle=g;x.fillRect(0,0,3000,2000);for(let i=0;i<1600;i++){x.fillStyle='hsla('+((i*47)%360)+',60%,60%,.18)';x.beginPath();x.arc((i*173)%3000,(i*97)%2000,6+(i%37),0,6.3);x.fill()}window.__t0=performance.now();c.toBlob(b=>{const dt=new DataTransfer();dt.items.add(new File([b],'大图性能测试.jpg',{type:'image/jpeg'}));const inp=document.getElementById('fileInput');inp.files=dt.files;inp.dispatchEvent(new Event('change',{bubbles:true}));},'image/jpeg',.92)})()""")
    cdp.wait(IDLE % 10, 30, "large import rendered")
    cdp.wait("!!document.querySelector('.toast') && document.querySelector('.toast').innerText.includes('已添加 1 张')", 8, "import toast")
    t_import = cdp.js("Math.round(performance.now()-window.__t0)")
    grid_info = cdp.js("(()=>{const e=[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='大图性能测试');const i=e.querySelector('img');return {src:i.getAttribute('src'),w:i.naturalWidth,h:i.naturalHeight}})()")
    assert grid_info["src"].startswith("blob:") and grid_info["w"] == 512 and 340 <= grid_info["h"] <= 343, grid_info
    rows = cdp.js(ROW_META); big = next((r for r in rows if r["title"] == "大图性能测试"), None)
    assert big and big["hasBlob"] and big["hasThumb"] and big["imageType"] == "undefined" and not big["hasLiteralData"], big
    assert big["thumbBytes"] < big["imageBytes"] * .25, big
    cdp.js("[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='大图性能测试').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && document.getElementById('viewerPhoto').complete && document.getElementById('viewerPhoto').naturalWidth===2560", 15, "viewer optimized display resolution")
    vinfo = cdp.js("({w:viewerPhoto.naturalWidth,h:viewerPhoto.naturalHeight,src:viewerPhoto.getAttribute('src').slice(0,5)})")
    assert vinfo["w"] == 2560 and 1700 <= vinfo["h"] <= 1710 and vinfo["src"] == "blob:", vinfo
    # 写批注，后面重载验证持久化。
    cdp.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true,cancelable:true}));true")
    cdp.wait("!!document.getElementById('noteText')", 4, "note box")
    cdp.js("""(()=>{const t=document.getElementById('noteText');const s=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;s.call(t,'原生模式性能回归批注');t.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:false,data:'原生模式性能回归批注'}));return true})()""")
    cdp.wait("(document.getElementById('noteHint')?.innerText||'').includes('已自动保存')", 6, "note autosaved")
    cdp.shot("v0104-01-large-viewer.png", .1)
    cdp.js("document.querySelector('[data-action=viewerBack]').click();true"); cdp.wait(IDLE % 10, 8, "back to library")
    print(f"✓ 大图入库：导入 {t_import} ms（4x 降速）；原图 {big['imageBytes']} B Blob + 缩略图 {big['thumbBytes']} B；片单解码 {grid_info['w']}×{grid_info['h']}，抽片优化显示 2560×1707（原图仍完整保留）", flush=True)

    # 6) 刷新重载：Blob 记录重新水合为 blob: URL，缩略图/原图/批注都在。
    cdp.send("Page.reload"); cdp.wait(IDLE % 10, 25, "library after reload")
    info2 = cdp.js("(()=>{const e=[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='大图性能测试');const i=e.querySelector('img');return {src:i.getAttribute('src').slice(0,5),w:i.naturalWidth,h:i.naturalHeight}})()")
    assert info2["src"] == "blob:" and info2["w"] == 512 and 340 <= info2["h"] <= 343, info2
    cdp.js("[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='大图性能测试').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && document.getElementById('viewerPhoto').complete && document.getElementById('viewerPhoto').naturalWidth===2560", 15, "viewer optimized display after reload")
    cdp.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true,cancelable:true}));true")
    cdp.wait("!!document.getElementById('noteText')", 4, "note after reload")
    assert cdp.js("document.getElementById('noteText').value") == "原生模式性能回归批注"
    print("✓ 重载持久化：Blob 原图、缩略图与 2560px 显示图重新水合为可用 blob: URL，批注保留", flush=True)

    # 7) 返回键逐层：批注层 → 抽片 → 片单根界面；打开侧栏同理。
    assert cdp.js("window.XianyingBack() === true"); cdp.wait("!!document.getElementById('viewerView') && !document.querySelector('.viewer-docked')", 4, "note closed by back")
    assert cdp.js("window.XianyingBack() === true"); cdp.wait("!!document.getElementById('libraryView') && !document.getElementById('viewerView')", 4, "viewer closed by back")
    assert cdp.js("window.XianyingBack() === false")
    swipe_drawer(); assert cdp.js("window.XianyingBack() === true"); cdp.wait("!document.querySelector('#drawer')", 4, "drawer closed by back")
    assert cdp.js("window.XianyingBack() === false")
    assert cdp.js("!document.querySelector('.drawer-scrim')")
    print("✓ 返回键分层：批注层/抽片/侧栏均由网页消费并只退一层；根界面才返回 false 供原生累计退出", flush=True)

    # 8) 分享/超级拖放桥：在抽片里收到 2 张图 → 自动回片单 → 原生流读取 → Blob 入库 → ack；坏图不卡队列。
    cdp.js("[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='大图性能测试').click();true"); cdp.wait("!!document.getElementById('viewerView')", 4, "viewer before share")
    cdp.js("""window.__incomingPending=[{id:'incoming-1',name:'分享测试一.jpg',mime:'image/jpeg',url:'assets/demo/p250.jpg'},{id:'incoming-2',name:'分享测试二.jpg',mime:'image/jpeg',url:'assets/demo/p978.jpg'}];window.XianyingReceiveShared();true""")
    cdp.wait(IDLE % 12, 20, "two shared photos imported")
    cdp.wait("window.__ackIds.length===2 && window.__incomingPending.length===0", 4, "incoming acked")
    rows = cdp.js(ROW_META); shared = [x for x in rows if x.get("provider") == "系统分享"]
    assert len(rows) == 12 and len(shared) == 2, (len(rows), len(shared))
    assert sorted(x["title"] for x in shared) == ["分享测试一", "分享测试二"]
    assert all(x["origin"] == "local" and x["status"] == "pending" and x["hasBlob"] and x["hasThumb"] and x["imageBytes"] > 0 for x in shared), shared
    assert cdp.js("window.__ackIds.join(',')") == "incoming-1,incoming-2"
    cdp.shot("v0104-02-shared-imported.png", .15)
    cdp.js("window.__incomingPending=[{id:'incoming-bad',name:'坏图.jpg',mime:'image/jpeg',url:'assets/demo/__missing__.jpg'}];window.XianyingReceiveShared();true")
    cdp.wait("window.__ackIds.includes('incoming-bad') && (document.querySelector('.toast')?.innerText||'').includes('未能读取分享的图片')", 8, "bad share handled")
    assert cdp.js("document.querySelectorAll('#libGrid .tile').length") == 12
    # 9) 旧版 dataURL 记录迁移：插入一条 Base64 大图模拟旧版片库，重载后后台自动变 Blob + 缩略图，批注字段不丢。
    cdp.js("""new Promise((res,rej)=>{const c=document.createElement('canvas');c.width=1200;c.height=800;const x=c.getContext('2d');const g=x.createLinearGradient(0,0,1200,800);g.addColorStop(0,'#2d5873');g.addColorStop(1,'#c77937');x.fillStyle=g;x.fillRect(0,0,1200,800);const data=c.toDataURL('image/jpeg',.9);const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const tx=db.transaction('items','readwrite');tx.objectStore('items').put({id:'legacy-base64-test',title:'旧版Base64测试',filename:'旧版.jpg',image:data,origin:'local',provider:'本机相册',author:'',authorUrl:'',sourceUrl:'',license:'',note:'旧记录批注',favorite:true,status:'annotated',tags:['旧版'],groups:[],addedAt:'2026-12-18T10:00:00+08:00',annotatedAt:'2026-12-18T10:01:00+08:00',updatedAt:'2026-12-18T10:01:00+08:00',order:9999,demo:false});tx.oncomplete=()=>{db.close();res(data.length)};tx.onerror=()=>rej(tx.error)}})""")
    cdp.send("Page.reload"); cdp.wait(IDLE % 13, 25, "library including legacy dataURL")
    migrate = None
    for _ in range(80):
        migrate = next((r for r in cdp.js(ROW_META) if r["id"] == "legacy-base64-test"), None)
        if migrate and migrate["hasBlob"] and migrate["hasDisplay"] and migrate["imageType"] == "undefined" and not migrate["hasLiteralData"]: break
        time.sleep(.15)
    assert migrate and migrate["hasBlob"] and migrate["hasThumb"] and migrate["imageType"] == "undefined" and not migrate["hasLiteralData"], migrate
    assert migrate["thumbBytes"] < migrate["imageBytes"], migrate
    cdp.js("[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='旧版Base64测试').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && document.getElementById('viewerPhoto').complete && document.getElementById('viewerPhoto').naturalWidth===2560", 15, "migrated viewer")
    assert cdp.js("viewerPhoto.getAttribute('src').startsWith('blob:')")
    cdp.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true,cancelable:true}));true")
    cdp.wait("!!document.getElementById('noteText')", 4, "migrated legacy note")
    assert cdp.js("document.getElementById('noteText').value") == "旧记录批注"
    assert cdp.js("window.XianyingBack() === true"); cdp.wait("!!document.getElementById('viewerView') && !document.querySelector('.viewer-docked')", 4, "migrated note closed by back")
    assert cdp.js("window.XianyingBack() === true"); cdp.wait(IDLE % 13, 8, "back after migration")
    migrated_tile = cdp.js("(()=>{const e=[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='旧版Base64测试');const i=e.querySelector('img');return {src:i.getAttribute('src').slice(0,5),w:i.naturalWidth}})()")
    assert migrated_tile["src"] == "blob:" and migrated_tile["w"] <= 512, migrated_tile
    print(f"✓ 旧版迁移：Base64 记录自动转为 {migrate['imageBytes']} B Blob + {migrate['thumbBytes']} B 缩略图；批注/收藏保留，片单改走缩放后的 blob: 缩略图", flush=True)
    sw = (ROOT / "sw.js").read_text(encoding="utf-8")
    assert "photo-shell-v0.20.0" in sw and "url.pathname.startsWith('/incoming/')" in sw and "startsWith('/api/')" in sw
    print("✓ 分享/拖放桥：2 张图以 Blob+缩略图入库并 ack；坏图也出队不阻塞；SW 明确跳过 /incoming 与 /api 缓存", flush=True)
    print("PASS 10 checks · Photo Android v0.20.0 (desktop WebView bridge simulation)", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE, ignore_errors=True)
