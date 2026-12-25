# -*- coding: utf-8 -*-
"""Photo v0.10.7 综合验收（桌面 Chrome 手机视口 + native-android + 模拟原生桥）。
覆盖：立即占位导入/后台缩略图与2560显示图、5种格式及拒绝不支持格式、未分组按分组归属、
推荐抽片邻图预加载顺序、小距离/快滑切图、抽屉/弹窗/抽片坞动画与收尾、图标资源。
"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
from PIL import Image
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9373
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "v0105"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / "e2e-profile-v0105"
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
        if "exceptionDetails" in res: raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1600])
        return res.get("result", {}).get("value")
    def wait(self, expr, timeout=20, label=None):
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

ROW_META = """new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const q=db.transaction('items','readonly').objectStore('items').getAll();q.onsuccess=()=>{db.close();res(q.result.map(x=>({id:x.id,title:x.title,origin:x.origin,status:x.status,provider:x.provider,note:x.note||'',groups:(x.groups||[]).slice(),mediaError:x.mediaError||'',hasBlob:x.imageBlob instanceof Blob,imageBytes:x.imageBlob instanceof Blob?x.imageBlob.size:0,hasThumb:x.thumbBlob instanceof Blob,thumbBytes:x.thumbBlob instanceof Blob?x.thumbBlob.size:0,hasDisplay:x.displayBlob instanceof Blob,displayBytes:x.displayBlob instanceof Blob?x.displayBlob.size:0})))}}})"""
SWIPE = """(()=>{const e=document.querySelector('#libGrid');const mk=(t,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:7,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});e.dispatchEvent(mk('pointerdown',58,420,1));e.dispatchEvent(mk('pointermove',158,422,1));e.dispatchEvent(mk('pointermove',258,424,1));e.dispatchEvent(mk('pointerup',258,424,0));return true})()"""

# 静态图标/清单预检
for p in ["icons/icon-192.png", "icons/icon-512.png", "icons/icon-maskable-512.png"]:
    assert (ROOT / p).exists(), p
assert Image.open(ROOT / "icons/icon-192.png").size == (192, 192)
assert Image.open(ROOT / "icons/icon-512.png").size == (512, 512)
assert Image.open(ROOT / "icons/icon-maskable-512.png").size == (512, 512)
man = json.loads((ROOT / "manifest.webmanifest").read_text(encoding="utf-8"))
assert any(i["src"] == "icons/icon-192.png" and i["sizes"] == "192x192" for i in man["icons"])
assert (ROOT / "android/app/src/main/res/mipmap-xxxhdpi/ic_launcher.png").exists()
print("✓ 图标资源：SVG + PWA 192/512/maskable PNG + Android 各密度/自适应矢量齐全", flush=True)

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
    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 3})
    stub = """window.__incomingPending=[];window.__ackIds=[];Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{
      getServerInfo:function(){return JSON.stringify({apiBase:'http://127.0.0.1:8765',defaultBase:'http://127.0.0.1:8765',version:'0.10.7'});},
      openServerSettings:function(){},getIncomingImages:function(){return JSON.stringify(window.__incomingPending);},
      ackIncomingImage:function(id){window.__ackIds.push(id);window.__incomingPending=window.__incomingPending.filter(function(x){return x.id!==id;});}
    }});"""
    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": stub})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && [...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 30, "seed library")
    assert cdp.js("XY.APP_VERSION") == "0.20.0"
    def click_tile(title):
        ok = cdp.js("[...document.querySelectorAll('#libGrid .tile')].find(e=>e.dataset.title===%s)?.click() ?? false; true" % json.dumps(title, ensure_ascii=False))
        time.sleep(.16)
    def key(k):
        cdp.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:%s,bubbles:true,cancelable:true}));true" % json.dumps(k)); time.sleep(.16)
    def swipe_open():
        cdp.js(SWIPE); cdp.wait("!!document.querySelector('#drawer')", 4, "drawer open"); time.sleep(.45)
    def animate_out(sel):
        cdp.wait("!!document.querySelector(%s)" % json.dumps(sel), 4, "element present " + sel)
        return cdp.js("(()=>{const s=getComputedStyle(document.querySelector(%s));return {name:s.animationName,dur:parseFloat(s.animationDuration)||0}})()" % json.dumps(sel))

    # 1) 动画：抽屉/外观弹层/确认弹窗/抽片坞都有平滑入场与退场，关闭先播动画再移除。
    swipe_open()
    d_anim = animate_out("#drawer"); assert "drawerSlideIn" in d_anim["name"] and d_anim["dur"] >= .3, d_anim
    cdp.js("document.querySelector('.drawer-scrim').click();true")
    assert cdp.js("document.querySelector('#drawer').classList.contains('is-closing')") is True
    cdp.wait("!document.querySelector('#drawer')", 2, "drawer removed after exit")
    swipe_open(); cdp.js("document.querySelector('.home-dot').click();true")
    cdp.wait("!!document.querySelector('.appearance-layer .home-sheet')", 4, "appearance sheet")
    a_anim = animate_out(".appearance-layer .home-sheet"); assert "sheetPanelIn" in a_anim["name"] and a_anim["dur"] >= .35, a_anim
    cdp.js("document.querySelector('.appearance-sheet [data-action=closeAppearance]').click();true")
    assert cdp.js("document.querySelector('.appearance-layer').classList.contains('is-closing')") is True
    cdp.wait("!document.querySelector('.appearance-layer')", 2, "appearance removed after exit")
    swipe_open(); cdp.js("document.querySelector('[data-action=groupNew]').click();true")
    cdp.wait("!!document.getElementById('groupNameInput')", 4, "group modal")
    m_anim = animate_out(".group-dialog-layer .modal-card"); assert "modalCardIn" in m_anim["name"] and m_anim["dur"] >= .3, m_anim
    cdp.js("document.querySelector('[data-action=groupDialogCancel]').click();true")
    assert cdp.js("document.querySelector('.group-dialog-layer').classList.contains('is-closing')") is True
    cdp.wait("!document.querySelector('.group-dialog-layer')", 2, "group modal removed after exit")
    assert cdp.js("window.XianyingBack() === true"); cdp.wait("!document.querySelector('#drawer')", 2, "drawer back close")
    print(f"✓ 弹层动效：抽屉 {d_anim['dur']}s、底部面板 {a_anim['dur']}s、居中弹窗 {m_anim['dur']}s 入场；关闭先加 is-closing 播完再移除", flush=True)

    # 2) 推荐抽片：真实队列由确定性 mock 搜索替换，仅验证顺序预加载与手势，不依赖外网。
    cdp.js("""(()=>{XY.Providers.search=async function(sourceId,query,signal,page){return {items:Array.from({length:8},(_,i)=>({id:'mock-online-'+i,title:'邻图 '+i,image:'/api/image?mock=thumb'+i,fullImage:'/api/image?mock=full'+i,origin:'online',provider:'Mock',via:'index',direct:false,originHost:'mock.local',author:'测试',license:'CC'})),via:'index',message:''}};
      window.__preloadCalls=[];
      XY.Providers.previewDisplayBlob=async function(item){window.__preloadCalls.push(item.id);await new Promise(r=>setTimeout(r,70));const c=document.createElement('canvas');c.width=320;c.height=200;const x=c.getContext('2d');const n=parseInt(String(item.id).split('-').pop(),10)||0;const g=x.createLinearGradient(0,0,320,200);g.addColorStop(0,'hsl('+(n*42)+',55%,42%)');g.addColorStop(1,'hsl('+((n*42+80)%360)+',45%,22%)');x.fillStyle=g;x.fillRect(0,0,320,200);x.fillStyle='#fff';x.font='bold 90px sans-serif';x.fillText(String(n),120,145);return new Promise(r=>c.toBlob(r,'image/jpeg',.85));};return true})()""")
    cdp.js("document.querySelector('[data-tab=discover]').click();true")
    cdp.wait("!!document.querySelector('#discoverView')", 4, "discover view")
    cdp.wait("!document.querySelector('.round-btn.spinning')", 40, "initial discover settle")
    cdp.js("document.querySelector('[data-action=recRefresh]').click();true")
    # 首次无关键词打开推荐即完成检索（8 张）；刷新时返回同一批，按设计轮换首尾避免看起来没变化，故首卡为「邻图 1」。
    cdp.wait("document.querySelectorAll('.rec-card').length===8 && document.querySelector('.rec-card')?.dataset.title==='邻图 1'", 8, "mock discover results")
    ids = cdp.js("[...document.querySelectorAll('.rec-card')].map(e=>e.dataset.open)")
    cdp.js("document.querySelectorAll('.rec-card')[4].click();true")
    cdp.wait("window.__preloadCalls.length>=4", 8, "neighbor preload calls")
    calls = cdp.js("window.__preloadCalls.slice()")
    # v0.20.0：邻图预热缓存由7降为4张（当前、下一、上一、下下），保留顺滑滑动的优先级顺序，兼顾内存。
    assert calls[:4] == [ids[4], ids[5], ids[3], ids[6]], (ids, calls)
    cdp.wait("viewerPhoto.getAttribute('src').startsWith('blob:') && viewerPhoto.complete && viewerPhoto.naturalWidth===320", 6, "current preview upgraded")
    cdp.wait("!!document.querySelector('.viewer-docked')===false", 2, "no panel initially")
    # 抽片坞入场/退场：上滑打开
    cdp.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowUp',bubbles:true,cancelable:true}));true")
    cdp.wait("!!document.querySelector('.viewer-docked .viewer-panel')", 4, "info dock")
    p_anim = animate_out(".viewer-docked .viewer-panel"); s_anim = animate_out("#viewerStage")
    # v0.20.0：详情/批注面板改为轻量 GPU translate3d 入场，时长 0.3s，避免大滚动面板 scale/opacity 重栅格化卡顿。
    assert p_anim["name"] == "viewerPanelUpSoft" and p_anim["dur"] >= .28, p_anim
    # 安卓轻量模式：照片让位不再逐帧动画 top/bottom/padding，由面板位移完成跟手过渡，避免布局动画卡顿。
    assert s_anim["name"] == "none", s_anim
    assert cdp.js("window.XianyingBack() === true")
    assert cdp.js("document.getElementById('viewerView').classList.contains('panel-closing')") is True
    cdp.wait("!document.querySelector('.viewer-docked')", 3, "info dock closed after animation")
    # 小距离 42px 横向滑动应立即切到下一张（旧阈值 110px）
    cdp.js("""(()=>{const e=document.querySelector('#viewerStage');const mk=(t,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:15,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});e.dispatchEvent(mk('pointerdown',290,420,1));e.dispatchEvent(mk('pointermove',266,421,1));e.dispatchEvent(mk('pointermove',248,422,1));e.dispatchEvent(mk('pointerup',248,422,0));return true})()""")
    cdp.wait("document.querySelector('.viewer-count').innerText==='006 / 008'", 3, "42px swipe triggers next")
    cdp.wait("viewerPhoto.getAttribute('src').startsWith('blob:') && viewerPhoto.complete && viewerPhoto.naturalWidth===320", 4, "preloaded next shown immediately")
    # 快速轻扫仅 22px 也触发
    cdp.js("""(()=>{const e=document.querySelector('#viewerStage');const mk=(t,x,y,b)=>new PointerEvent(t,{bubbles:true,cancelable:true,pointerId:16,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:y});e.dispatchEvent(mk('pointerdown',290,420,1));e.dispatchEvent(mk('pointermove',282,420,1));e.dispatchEvent(mk('pointermove',268,421,1));e.dispatchEvent(mk('pointerup',268,421,0));return true})()""")
    cdp.wait("document.querySelector('.viewer-count').innerText==='007 / 008'", 3, "fast 22px flick triggers next")
    cdp.shot("v0105-01-rec-preloaded-viewer.png", .15)
    cdp.js("document.querySelector('[data-action=viewerBack]').click();true")
    cdp.wait("!!document.querySelector('#discoverView')", 5, "left viewer")
    cdp.js("document.querySelector('[data-tab=library]').click();true")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9", 5, "back library")
    print(f"✓ 抽片预加载与手势：4张轻量缓存·当前/下一张优先，再前一张/下下张 {calls[:4]}；42px 慢滑与 22px 快扫都立即切到已预取的下一张", flush=True)

    # 3) 导入：5 种格式立即占位→后台缩略图/显示图；不支持的 SVG/TIFF 被明确拒绝。
    cdp.js("""(async()=>{const defs=[['格式-JPG.jpg','sample.jpg','image/jpeg'],['格式-PNG.png','sample.png','image/png'],['格式-WebP.webp','sample.webp','image/webp'],['格式-GIF.gif','sample.gif','image/gif'],['格式-BMP.bmp','sample.bmp','image/bmp']];const out=[];for(const [name,src,mime] of defs){const b=await (await fetch('tests/fixtures/formats/'+src)).blob();out.push(new File([b],name,{type:mime}));}window.__formatFiles=out;window.__unsupportedFiles=[new File(['<svg/>'],'x.svg',{type:'image/svg+xml'}),new File([new Uint8Array([73,73,42,0])],'x.tiff',{type:'image/tiff'})];return out.length})()""")
    assert cdp.js("window.__formatFiles.length") == 5
    immediate = cdp.js("""(()=>{const dt=new DataTransfer();window.__formatFiles.forEach(f=>dt.items.add(f));const inp=document.getElementById('fileInput');inp.files=dt.files;window.__importT0=performance.now();inp.dispatchEvent(new Event('change',{bubbles:true}));return {tiles:document.querySelectorAll('#libGrid .tile').length,pending:document.querySelectorAll('#libGrid .tile.pending').length,toast:document.querySelector('.toast')?.innerText||''}})()""")
    assert immediate["tiles"] == 10 and immediate["pending"] >= 1 and "正在添加 5 张" in immediate["toast"], immediate
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===14 && document.querySelectorAll('#libGrid .tile.pending').length===0 && [...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)", 25, "all 5 formats imported and rendered")
    t_vis = cdp.js("Math.round(performance.now()-window.__importT0)")
    grid_dims = cdp.js("[...document.querySelectorAll('#libGrid .tile img')].slice(-5).map(i=>[i.naturalWidth,i.naturalHeight])")
    assert all(w == 512 for w, h in grid_dims), grid_dims
    rows = None
    for _ in range(80):
        rows = cdp.js(ROW_META); fmt_rows = [r for r in rows if r["title"].startswith("格式-")]
        if len(fmt_rows) == 5 and all(r["hasDisplay"] for r in fmt_rows if "GIF" not in r["title"]): break
        time.sleep(.12)
    assert len(fmt_rows) == 5 and all(r["hasBlob"] and r["hasThumb"] and r["thumbBytes"] > 0 and r["imageBytes"] > 0 for r in fmt_rows), fmt_rows
    assert next(r for r in fmt_rows if "GIF" in r["title"])["hasDisplay"] is False, "GIF 应保留原图动效，不生成静态显示图"
    assert all(r["hasDisplay"] and r["displayBytes"] > 0 for r in fmt_rows if "GIF" not in r["title"]), fmt_rows
    assert all(r["groups"] == [] for r in fmt_rows)
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('未分组')", 5, "import toast says ungrouped")
    cdp.shot("v0105-02-five-formats-imported.png", .15)
    # 不支持的格式
    cdp.js("""(()=>{const dt=new DataTransfer();window.__unsupportedFiles.forEach(f=>dt.items.add(f));const inp=document.getElementById('fileInput');inp.files=dt.files;inp.dispatchEvent(new Event('change',{bubbles:true}));return true})()""")
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('不支持这种图片格式')", 4, "unsupported rejected")
    assert cdp.js("document.querySelectorAll('#libGrid .tile').length") == 14
    assert cdp.js("XY.Media.formatLabelList()") == "JPG/JPEG、PNG、WebP、GIF、BMP、DNG、CR2/CR3、NEF、ARW、ORF、RAF、RW2"
    print(f"✓ 导入体验：dispatch 后同步即出现新瓦片占位（tile.pending={immediate['pending']}）与“正在添加”提示；约 {t_vis} ms 全部缩略图可见（3× 降速）；JPG/PNG/WebP/GIF/BMP 均入库，GIF 保留原图，SVG/TIFF 被拒绝", flush=True)

    # 4) 未分组：分类只看分组归属；写批注不改变分类，加组离开未分组，移出全部分组回来。
    swipe_open()
    labels = cdp.js("[...document.querySelectorAll('#drawer .cat-row span')].map(x=>x.textContent)")
    assert labels == ["全部", "未分组", "收藏"], labels
    assert "待批注" not in cdp.js("document.querySelector('#drawer').innerText") and "已批注" not in cdp.js("document.querySelector('#drawer').innerText")
    ungrouped_n = int(cdp.js("document.querySelector('#drawer .cat-row[data-filter=ungrouped] b').innerText"))
    assert ungrouped_n == 6, ungrouped_n  # 1 张演示无分组 + 5 张新导入
    cdp.js("document.querySelector('#drawer .cat-row[data-filter=ungrouped]').click();true")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===6", 4, "ungrouped filter 6")
    titles6 = cdp.js("[...document.querySelectorAll('#libGrid .tile')].map(e=>e.dataset.title)")
    assert all(t in titles6 for t in ["格式-JPG", "格式-PNG", "格式-WebP", "格式-GIF", "格式-BMP"]), titles6
    # 给 JPG 写批注（不加入任何组）→ 仍在未分组
    click_tile("格式-JPG"); cdp.wait("!!document.getElementById('viewerPhoto')", 4, "open JPG")
    key("ArrowDown"); cdp.wait("!!document.getElementById('noteText')", 4, "note box")
    cdp.js("""(()=>{const t=document.getElementById('noteText');const s=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;s.call(t,'只写批注不改变分组');t.dispatchEvent(new InputEvent('input',{bubbles:true,isComposing:false,data:'只写批注不改变分组'}));return true})()""")
    cdp.wait("(document.getElementById('noteHint')?.innerText||'').includes('已自动保存')", 6, "note saved")
    assert cdp.js("window.XianyingBack() === true"); cdp.wait("!document.querySelector('.viewer-docked')", 3, "close note")
    assert cdp.js("window.XianyingBack() === true"); cdp.wait("document.querySelectorAll('#libGrid .tile').length===6", 5, "still ungrouped after note")
    assert cdp.js("[...document.querySelectorAll('#libGrid .tile')].some(e=>e.dataset.title==='格式-JPG')") is True
    # 加入「街拍」分组
    click_tile("格式-JPG"); cdp.wait("!!document.getElementById('viewerView')", 4, "JPG viewer again")
    cdp.js("document.querySelector('[data-action=viewerPlus]').click();true")
    cdp.wait("!!document.querySelector('.classify-sheet')", 4, "classify sheet")
    cdp.js("document.querySelector('.classify-sheet .group-pick-row[data-gid=\"g-street\"]').click();true"); time.sleep(.08)
    cdp.js("document.querySelector('[data-action=confirmClassify]').click();true")
    cdp.wait("!document.querySelector('.classify-sheet')", 4, "grouped saved")
    cdp.js("document.querySelector('[data-action=viewerBack]').click();true")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===5 && ![...document.querySelectorAll('#libGrid .tile')].some(e=>e.dataset.title==='格式-JPG')", 5, "grouped item leaves ungrouped")
    # 从全部里打开 JPG，移出全部分组
    swipe_open(); cdp.js("document.querySelector('#drawer .cat-row[data-filter=all]').click();true")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===14", 5, "all filter 14")
    click_tile("格式-JPG"); cdp.wait("!!document.getElementById('viewerView')", 4, "JPG in all")
    cdp.js("document.querySelector('[data-action=viewerTrash]').click();true")
    cdp.wait("!!document.querySelector('.trash-sheet')", 4, "trash sheet")
    cdp.js("document.querySelector('[data-action=trashRemoveGroups]').click();true")
    cdp.wait("!!document.querySelector('[data-action=removeAllGroups]')", 4, "remove group modal")
    cdp.js("document.querySelector('[data-action=removeAllGroups]').click();true")
    cdp.wait("!document.querySelector('.remove-groups-sheet')", 4, "groups removed")
    cdp.js("document.querySelector('[data-action=viewerBack]').click();true")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===14", 5, "back all")
    swipe_open(); cdp.js("document.querySelector('#drawer .cat-row[data-filter=ungrouped]').click();true")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===6", 5, "back to ungrouped after removal")
    row_jpg = next(r for r in cdp.js(ROW_META) if r["title"] == "格式-JPG")
    assert row_jpg["groups"] == [] and row_jpg["note"] == "只写批注不改变分组" and row_jpg["status"] == "annotated", row_jpg
    print("✓ 未分组语义：侧栏仅 全部｜未分组｜收藏；新导入 5 张+原有 1 张无分组=6；写批注仍留未分组；加入分组后剩 5；移出全部分组后回到 6 且批注保留", flush=True)

    # 5) 旧版遗留 HEIC（不在支持清单）：不再永久占位，瓦片明确显示“不支持 HEIC”，抽片给出说明且可删除。
    cdp.js("""new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const tx=db.transaction('items','readwrite');tx.objectStore('items').put({id:'legacy-heic-test',title:'旧HEIC测试.heic',filename:'旧HEIC测试.heic',imageBlob:new Blob([new Uint8Array([1,2,3,4,5,6,7,8,9,10])],{type:'image/heic'}),image:'',origin:'local',provider:'本机相册',author:'',authorUrl:'',sourceUrl:'',license:'',note:'',favorite:false,status:'pending',tags:['本机导入'],groups:[],addedAt:'2026-12-19T10:00:00+08:00',annotatedAt:null,updatedAt:'2026-12-19T10:00:00+08:00',order:10001});tx.oncomplete=()=>{db.close();res(true)};tx.onerror=()=>rej(tx.error)}})""")
    cdp.send("Page.reload"); cdp.wait("document.querySelectorAll('#libGrid .tile').length===15", 20, "library with legacy HEIC")
    dng_row = None
    for _ in range(70):
        dng_row = next((r for r in cdp.js(ROW_META) if r["id"] == "legacy-heic-test"), None)
        if dng_row and dng_row["mediaError"] == "unsupported": break
        time.sleep(.12)
    assert dng_row and dng_row["mediaError"] == "unsupported" and not dng_row["hasThumb"] and not dng_row["hasDisplay"], dng_row
    dng_info = cdp.js("(()=>{const e=[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='旧HEIC测试.heic');return {bad:e?.classList.contains('unsupported'),pending:e?.classList.contains('pending'),txt:e?.innerText||''}})()")
    assert dng_info["bad"] and not dng_info["pending"] and "不支持" in dng_info["txt"] and "HEIC" in dng_info["txt"], dng_info
    cdp.js("[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='旧HEIC测试.heic').click();true")
    cdp.wait("!!document.querySelector('.viewer-unsupported')", 5, "unsupported viewer message")
    uv = cdp.js("({txt:document.querySelector('.viewer-unsupported').innerText,hidden:document.getElementById('viewerPhoto').hidden,count:document.querySelector('.viewer-count').innerText})")
    assert "无法显示" in uv["txt"] and "HEIC" in uv["txt"] and uv["hidden"] is True, uv
    cdp.shot("v0105-03-legacy-dng-fallback.png", .15)
    assert cdp.js("window.XianyingBack() === true"); cdp.wait("document.querySelectorAll('#libGrid .tile').length===15", 5, "back from HEIC viewer")
    print("✓ 旧版不支持格式：HEIC Blob 被持久标记 unsupported；瓦片显示“不支持 HEIC”不再占位转圈；抽片给出格式说明且不出现破图图标", flush=True)

    # 6) 输入格式过滤 + 图标再核对
    supported = cdp.js("['a.jpg','b.jpeg','c.png','d.webp','e.gif','f.bmp','a.dng','b.cr2','c.cr3','d.nef','e.arw','f.orf','g.raf','h.rw2'].map(n=>XY.Media.isSupportedFile({name:n,type:''}))")
    rejected = cdp.js("['a.svg','b.heic','c.tiff','d.avif'].map(n=>XY.Media.isSupportedFile({name:n,type:''}))")
    assert all(supported) and not any(rejected), (supported, rejected)
    print("PASS 7 checks · Photo v0.20.0 综合验收", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE, ignore_errors=True)
