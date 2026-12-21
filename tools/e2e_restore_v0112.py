# -*- coding: utf-8 -*-
"""Photo v0.11.3 验收：本地导入副本在原图被删后仍可重新保存（native-android + 模拟 MediaStore 真实增删）。
场景：
1) 导入相册已有本地 JPG（模拟 MediaStore 同样文件名+大小）→多选“保存到本地”置灰；
2) 从模拟本地相册删除原图 → 重新多选，探测到不存在后按钮启用；保存写回原始字节；保存后按钮再次置灰并持久化 galleryBackup；
3) 片库副本在相册仍在时抽片长按提示已有；删除已保存副本后再长按，能从 app 副本再次写回相册；
4) 重载后片库/galleryBackup/模拟相册存在性仍匹配；旧壳无法查询时不误报“已存在”，允许尝试保存。
"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9379
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "restore-v0112"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / "e2e-profile-restore-v0112"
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

STUB = """(()=>{
  window.__gallery=JSON.parse(localStorage.getItem('__mockGalleryV0112')||'[]');
  window.__savedGallery=[];
  window.__persistGallery=function(){localStorage.setItem('__mockGalleryV0112',JSON.stringify(window.__gallery));};
  window.__addMockGallery=function(name,size){name=String(name);size=Number(size)||0;if(!window.__gallery.some(x=>x.name===name&&x.size===size))window.__gallery.push({name:name,size:size});window.__persistGallery();};
  window.__removeMockGallery=function(name){window.__gallery=window.__gallery.filter(x=>x.name!==name);window.__persistGallery();};
  window.__galleryNames=function(){return window.__gallery.map(x=>x.name+'|'+x.size);};
  Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{
    getServerInfo:function(){return JSON.stringify({apiBase:'http://127.0.0.1:8765',defaultBase:'http://127.0.0.1:8765',version:'0.11.3'});},
    openServerSettings:function(){},getIncomingImages:function(){return '[]';},ackIncomingImage:function(){},
    getGalleryImageStatus:function(name,size){name=String(name||'');size=Number(size)||0;const exists=window.__gallery.some(x=>x.name===name&&(size<=0||x.size===size));return JSON.stringify({ok:true,exists:exists,count:exists?1:0});},
    saveImageToGallery:function(name,mime,b64){const bytes=atob(String(b64||''));window.__savedGallery.push({name:name,mime:mime,len:String(b64||'').length,size:bytes.length,head:String(b64||'').slice(0,12)});window.__gallery.push({name:name,size:bytes.length});window.__persistGallery();return JSON.stringify({ok:true,name:name,bucket:'Pictures/Photo',uri:'content://mock/photo/'+window.__savedGallery.length});}
  }});
})();"""

TILE = "document.querySelectorAll('#libGrid .tile').length===9 && !document.querySelector('#libGrid .tile.pending')"
IMPORTED_TILE = "[...document.querySelectorAll('#libGrid .tile')].find(e=>e.dataset.title==='相册恢复测试')"
IDB_ITEM = """new Promise((res,rej)=>{const r=indexedDB.open('xianying-local-v1');r.onerror=()=>rej(r.error);r.onsuccess=()=>{const db=r.result;const q=db.transaction('items','readonly').objectStore('items').getAll();q.onsuccess=()=>{db.close();const it=q.result.find(x=>x.title==='相册恢复测试');res(it?{id:it.id,origin:it.origin,filename:it.filename,blobSize:it.imageBlob instanceof Blob?it.imageBlob.size:0,galleryBackup:it.galleryBackup||null}:null)}}})"""

def longpress_tile(cdp, pid):
    cdp.js("(()=>{const e=%s;const r=e.getBoundingClientRect();e.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true,pointerId:%d,pointerType:'touch',isPrimary:true,button:0,buttons:1,clientX:r.left+r.width/2,clientY:r.top+r.height/2}));return true})()" % (IMPORTED_TILE, pid))
    time.sleep(.63)
    cdp.js("(()=>{const e=%s;const r=e.getBoundingClientRect();e.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,pointerId:%d,pointerType:'touch',isPrimary:true,button:0,buttons:0,clientX:r.left+r.width/2,clientY:r.top+r.height/2}));return true})()" % (IMPORTED_TILE, pid))
    cdp.wait("!!document.querySelector('.select-bar')", 4, "selection bar after longpress")

def longpress_viewer(cdp, pid):
    cdp.js("(()=>{const e=document.getElementById('viewerStage');e.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true,pointerId:%d,pointerType:'touch',isPrimary:true,button:0,buttons:1,clientX:195,clientY:420}));return true})()" % pid)
    time.sleep(.68)
    cdp.js("(()=>{const e=document.getElementById('viewerStage');e.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,pointerId:%d,pointerType:'touch',isPrimary:true,button:0,buttons:0,clientX:195,clientY:420}));return true})()" % pid)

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
    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": STUB})
    if not cdp.js("!!window.__gallery"): pass
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait(TILE, 30, "seed library")
    cdp.js("localStorage.removeItem('__mockGalleryV0112');window.__gallery=[];true")
    assert cdp.js("XY.APP_VERSION") == "0.11.3", cdp.js("XY.APP_VERSION")

    # 生成一张真实本地 JPEG，模拟它当前在系统相册中（同名同字节数），再通过 file input 导入 Photo。
    info = cdp.js("""new Promise((resolve,reject)=>{const c=document.createElement('canvas');c.width=720;c.height=480;const x=c.getContext('2d');const g=x.createLinearGradient(0,0,720,480);g.addColorStop(0,'#1b6b8f');g.addColorStop(.55,'#edb56b');g.addColorStop(1,'#6d305a');x.fillStyle=g;x.fillRect(0,0,720,480);x.fillStyle='rgba(255,255,255,.92)';x.font='bold 72px sans-serif';x.fillText('RESTORE',210,270);c.toBlob(blob=>{if(!blob){reject(new Error('no blob'));return}window.__mockPhotoBytes=blob;window.__localRestoreFile=new File([blob],'相册恢复测试.jpg',{type:'image/jpeg'});window.__addMockGallery('相册恢复测试.jpg',blob.size);resolve({size:blob.size,type:blob.type,name:window.__localRestoreFile.name});},'image/jpeg',.9)})""")
    file_size = info["size"]
    assert info["name"] == "相册恢复测试.jpg" and file_size > 5000 and "相册恢复测试.jpg|%d" % file_size in cdp.js("window.__galleryNames()")
    cdp.js("(()=>{const dt=new DataTransfer();dt.items.add(window.__localRestoreFile);const inp=document.getElementById('fileInput');inp.files=dt.files;inp.dispatchEvent(new Event('change',{bubbles:true}));return true})()")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===10 && !!%s" % IMPORTED_TILE, 15, "local photo imported")
    cdp.wait("(()=>{const e=%s;if(!e||e.classList.contains('pending'))return false;const i=e.querySelector('img');return i&&i.complete&&i.naturalWidth>0})()" % IMPORTED_TILE, 20, "imported thumb ready")
    rec0 = cdp.js(IDB_ITEM)
    assert rec0["origin"] == "local" and rec0["filename"] == "相册恢复测试.jpg" and rec0["blobSize"] == file_size and rec0["galleryBackup"] is None, rec0
    print(f"✓ 本地 JPEG 已导入为独立副本：{file_size}B，origin=local；模拟相册原图同名同大小仍存在", flush=True)

    # 1) 原图仍在相册：多选该本机导入照片，保存到本地应置灰。
    longpress_tile(cdp, 91); time.sleep(.35)
    btn = cdp.js("(()=>{const b=document.querySelector('[data-action=batchSaveLocal]');return {disabled:b.disabled,opacity:getComputedStyle(b).opacity}})()")
    assert btn["disabled"] is True, btn
    cdp.shot("v0112-01-local-original-exists-disabled.png", .2)
    print("✓ 原图仍在系统相册：片库多选「保存到本地」保持置灰（MediaStore 查询命中原始文件名+大小）", flush=True)
    cdp.js("document.querySelector('[data-action=selectCancel]').click();true"); cdp.wait("!document.querySelector('.select-bar')", 4, "cancel selection 1"); time.sleep(.4)

    # 2) 用户在系统相册删掉原图：重新进入多选，动态探测后按钮启用。
    cdp.js("window.__removeMockGallery('相册恢复测试.jpg');true")
    assert "相册恢复测试.jpg" not in " ".join(cdp.js("window.__galleryNames()"))
    longpress_tile(cdp, 92)
    cdp.wait("(()=>{const b=document.querySelector('[data-action=batchSaveLocal]');return b&&!b.disabled})()", 5, "save enabled after original deleted")
    btn2 = cdp.js("(()=>{const b=document.querySelector('[data-action=batchSaveLocal]');return {disabled:b.disabled,opacity:getComputedStyle(b).opacity,txt:b.innerText}})()")
    assert btn2["disabled"] is False and btn2["opacity"] == "1", btn2
    cdp.shot("v0112-02-original-deleted-save-enabled.png", .25)
    print("✓ 本地原图被删除后：重新进入多选，MediaStore 查无原图 →「保存到本地」自动启用（不再误判已有）", flush=True)

    # 保存：应写回原始 JPEG 字节，而非缩略图/降质显示图；成功后记录 galleryBackup 并再次置灰。
    cdp.js("document.querySelector('[data-action=batchSaveLocal]').click();true")
    cdp.wait("window.__savedGallery.length===1", 10, "batch restore save native call")
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('已保存 1 张到手机相册')", 5, "batch restore toast")
    saved1 = cdp.js("window.__savedGallery[0]"); toast1 = cdp.js("document.querySelector('.toast').innerText")
    assert saved1["name"].startswith("Photo_相册恢复测试_") and saved1["name"].endswith(".jpg") and saved1["mime"] == "image/jpeg" and saved1["size"] == file_size and saved1["head"].startswith("/9j/"), saved1
    cdp.wait("(()=>{const b=document.querySelector('[data-action=batchSaveLocal]');return b&&b.disabled})()", 6, "disabled again after backup saved")
    rec1 = cdp.js(IDB_ITEM)
    assert rec1["galleryBackup"] and rec1["galleryBackup"]["name"] == saved1["name"] and rec1["galleryBackup"]["size"] == file_size, rec1
    cdp.shot("v0112-03-restored-and-disabled-again.png", .25)
    print(f"✓ 补存成功：{saved1['name']} 写回原始 {file_size}B JPEG（/9j/ 头）；保存后该副本登记 galleryBackup，按钮再次置灰", flush=True)
    cdp.js("document.querySelector('[data-action=selectCancel]').click();true"); cdp.wait("!document.querySelector('.select-bar')", 4, "cancel selection 2"); time.sleep(.35)

    # 3) 抽片长按：相册已存在刚保存副本 → 提示无需再存；把该副本也从相册删除后，再长按 → 从 app 副本重新保存成功。
    cdp.js("%s.click();true" % IMPORTED_TILE)
    cdp.wait("!!document.getElementById('viewerPhoto') && viewerPhoto.complete && viewerPhoto.naturalWidth>0", 8, "viewer local imported")
    longpress_viewer(cdp, 101)
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('本来就在本机')", 5, "longpress existing backup toast")
    assert cdp.js("window.__savedGallery.length===1") is True
    cdp.js("window.__removeMockGallery(%s);true" % json.dumps(saved1["name"]))
    time.sleep(.15)
    longpress_viewer(cdp, 102)
    cdp.wait("window.__savedGallery.length===2", 10, "viewer restore save second")
    cdp.wait("(document.querySelector('.toast')?.innerText||'').includes('已保存到手机相册')", 5, "viewer restore toast")
    saved2 = cdp.js("window.__savedGallery[1]"); toast2 = cdp.js("document.querySelector('.toast').innerText")
    assert saved2["size"] == file_size and saved2["name"] != saved1["name"] and saved2["name"].endswith(".jpg") and "Pictures/Photo" in toast2 and cdp.js("!document.querySelector('.classify-sheet')") is True, (saved2, toast2)
    rec2 = cdp.js(IDB_ITEM)
    assert rec2["galleryBackup"]["name"] == saved2["name"] and rec2["galleryBackup"]["size"] == file_size, rec2
    cdp.shot("v0112-04-viewer-restored-second-backup.png", .25)
    print(f"✓ 抽片长按：相册有副本时提示“本来就在本机”；删除该副本后再长按 → 自动从 app 副本重新保存 {saved2['name']}（原字节 {saved2['size']}B）", flush=True)

    # 4) 重载后：galleryBackup 持久化，探测到相册中已有最新副本 → 按钮置灰；查询不可用时允许尝试保存而不误报。
    cdp.send("Page.reload"); cdp.wait(TILE.replace("length===9", "length===10"), 20, "reload library with imported photo")
    cdp.wait("(()=>{const e=%s;if(!e||e.classList.contains('pending'))return false;const i=e.querySelector('img');return i&&i.complete&&i.naturalWidth>0})()" % IMPORTED_TILE, 20, "reloaded imported thumb")
    rec3 = cdp.js(IDB_ITEM)
    assert rec3["galleryBackup"]["name"] == saved2["name"] and rec3["galleryBackup"]["size"] == file_size, rec3
    time.sleep(.35)
    longpress_tile(cdp, 111); time.sleep(.4)
    btn3 = cdp.js("(()=>{const b=document.querySelector('[data-action=batchSaveLocal]');return {disabled:b.disabled}})()")
    assert btn3["disabled"] is True, btn3
    time.sleep(.5)
    cdp.js("document.querySelector('[data-action=selectCancel]').click();true"); cdp.wait("!document.querySelector('.select-bar')", 4, "cancel selection reload"); time.sleep(.35)
    # 模拟旧版安卓壳没有存在性查询 / 查询失败：不得误报“本地已有”，应允许用户尝试保存。
    cdp.js("window.XianyingAndroid.getGalleryImageStatus=function(){return JSON.stringify({ok:false,reason:'legacy_shell'});};true")
    longpress_tile(cdp, 112)
    cdp.wait("(()=>{const b=document.querySelector('[data-action=batchSaveLocal]');return b&&!b.disabled})()", 5, "unknown gallery status enables save")
    print("✓ 重载后：galleryBackup 仍保留并匹配模拟相册最新副本，按钮正确置灰；旧壳无法查询相册时不会误报已有，按钮可点以尝试保存", flush=True)
    print("PASS 5 checks · Photo v0.11.3 本地副本找回相册保存", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE, ignore_errors=True)
