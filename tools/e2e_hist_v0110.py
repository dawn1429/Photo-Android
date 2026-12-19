# -*- coding: utf-8 -*-
"""Photo v0.11.1 专业直方图验收（桌面 Chrome 手机视口 + native-android）：
- 1360×360 画布、256 档采样、Rec.709 亮度 L + R/G/B 四通道与图例；
- 实际彩色像素分布、平均亮度/暗部溢出/高光溢出统计与无障碍标签；
- 不同照片产生不同均值；纯黑/纯白合成图触发暗部/高光裁切警示；
- 横屏详情坞内的紧凑布局不溢出。
"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9378
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "hist-v0110"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / "e2e-profile-hist-v0110"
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
    def shot(self, name, settle=.25):
        time.sleep(settle)
        data = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})["data"]
        (SHOTS / name).write_bytes(base64.b64decode(data))

SNAP = """(()=>{const c=document.getElementById('viewerHistogram'),card=document.querySelector('.hist-card'),hs=document.querySelector('.hist-shadow');return {version:XY.APP_VERSION,drawn:c.dataset.drawn,bins:c.dataset.bins,samples:+c.dataset.samples||0,mean:+c.dataset.mean||0,clipLow:+c.dataset.clipLow||0,clipHigh:+c.dataset.clipHigh||0,levels:+c.dataset.levels||0,w:c.width,h:c.height,legend:[...document.querySelectorAll('.hist-legend span')].map(x=>x.innerText.trim()),legendColors:[...document.querySelectorAll('.hist-legend span')].map(x=>getComputedStyle(x).color),title:document.querySelector('.hist-title strong')?.textContent,sub:document.querySelector('.hist-title small')?.textContent,axis:[...document.querySelectorAll('.hist-axis span')].map(x=>x.textContent),meanText:document.getElementById('histMean')?.textContent,lowText:document.getElementById('histShadowStat')?.textContent,highText:document.getElementById('histHighlightStat')?.textContent,badgeLowText:document.getElementById('histShadowPct')?.textContent,badgeHighText:document.getElementById('histHighlightPct')?.textContent,badgeLow:document.getElementById('histShadowClip')?.className||'',badgeHigh:document.getElementById('histHighlightClip')?.className||'',aria:c.getAttribute('aria-label')||'',cssHeight:c.getBoundingClientRect().height,card:card?card.getBoundingClientRect().toJSON():null,panel:document.querySelector('.viewer-panel')?.getBoundingClientRect().toJSON()||null}})()"""
INFO_OPEN = """(()=>{window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowUp',bubbles:true,cancelable:true}));return true})()"""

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
    stub = """Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{getServerInfo:function(){return JSON.stringify({apiBase:'http://127.0.0.1:8765',defaultBase:'http://127.0.0.1:8765',version:'0.11.1'});},openServerSettings:function(){},getIncomingImages:function(){return '[]';},ackIncomingImage:function(){},saveImageToGallery:function(n,m,b){return JSON.stringify({ok:true,name:n,bucket:'Pictures/Photo'});}}});"""
    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": stub})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && !document.querySelector('#libGrid .tile.pending')", 30, "seed library")
    assert cdp.js("XY.APP_VERSION") == "0.11.1", cdp.js("XY.APP_VERSION")

    # 1) 第一张演示图：打开详情，检查专业直方图结构与真实绘制。
    cdp.js("document.querySelector('#libGrid .tile').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && viewerPhoto.complete && viewerPhoto.naturalWidth>0", 8, "viewer photo")
    cdp.js(INFO_OPEN)
    cdp.wait("document.querySelector('.viewer-docked .info-sheet') && document.getElementById('viewerHistogram')?.dataset.drawn==='1'", 8, "histogram drawn")
    s1 = cdp.js(SNAP)
    assert s1["drawn"] == "1" and s1["bins"] == "256" and s1["w"] == 1360 and s1["h"] == 360 and s1["samples"] > 50000, s1
    assert s1["legend"] == ["亮度 L", "红 R", "绿 G", "蓝 B"] and len(set(s1["legendColors"])) == 4, (s1["legend"], s1["legendColors"])
    assert s1["title"] == "直方图" and "256 LEVELS" in s1["sub"] and s1["axis"] == ["暗部 0", "64", "128", "192", "高光 255"], (s1["title"], s1["sub"], s1["axis"])
    assert 0 < s1["mean"] < 100 and s1["meanText"].endswith("%") and s1["lowText"] == s1["badgeLowText"] and s1["highText"] == s1["badgeHighText"] and s1["lowText"] != "--" and s1["highText"] != "--", s1
    assert "Rec.709" in s1["aria"] and "平均亮度" in s1["aria"] and s1["cssHeight"] >= 75, (s1["aria"], s1["cssHeight"])
    pix = cdp.js("""(()=>{const c=document.getElementById('viewerHistogram'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;const o={red:0,green:0,blue:0,gray:0,painted:0};for(let i=0;i<d.length;i+=4){const r=d[i],g=d[i+1],b=d[i+2],a=d[i+3];if(a>60){o.painted++;if(r>150&&r>g+25&&r>b+25)o.red++;if(g>140&&g>r+22&&g>b+8)o.green++;if(b>150&&b>r+25&&b>g+12)o.blue++;if(Math.abs(r-g)<15&&Math.abs(g-b)<15&&r>120)o.gray++;}}return o})()""")
    assert pix["painted"] > 100000 and pix["red"] > 400 and pix["green"] > 400 and pix["blue"] > 400 and pix["gray"] > 500, pix
    cdp.shot("v0110-01-sunset-rgb-luma-histogram.png", .3)
    print(f"✓ 专业直方图结构：1360×360 / 256档 / {s1['samples']} 采样；四通道图例；均值 {s1['meanText']}，暗部 {s1['lowText']}，高光 {s1['highText']}；画布彩色像素 {pix}", flush=True)

    # 2) 换几张不同曝光的演示图，均值应真实变化（不是固定假图）。
    means = {s1["mean"]}
    for i in (1, 2, 3):
        cdp.js("window.XianyingBack();true"); cdp.wait("!document.querySelector('.viewer-docked') && !!document.getElementById('viewerPhoto')", 5, "close info sheet")
        cdp.js("window.XianyingBack();true"); cdp.wait("!!document.querySelector('#libraryView')", 5, "back library")
        time.sleep(.12)
        cdp.js("document.querySelectorAll('#libGrid .tile')[%d].click();true" % i)
        cdp.wait("!!document.getElementById('viewerPhoto') && viewerPhoto.complete && viewerPhoto.naturalWidth>0", 8, "next viewer photo")
        cdp.js(INFO_OPEN); cdp.wait("document.getElementById('viewerHistogram')?.dataset.drawn==='1'", 8, "next histogram")
        sn = cdp.js(SNAP); means.add(sn["mean"])
        if i == 1: cdp.shot("v0110-02-portrait-histogram.png", .3)
    assert len(means) >= 3 and max(means) - min(means) > 3, means
    print(f"✓ 真实照片统计：前四张演示图平均亮度集合 {sorted(means)}，随曝光真实变化", flush=True)
    cdp.js("window.XianyingBack();true"); cdp.wait("!document.querySelector('.viewer-docked')", 5, "close last info")
    cdp.js("window.XianyingBack();true"); cdp.wait("!!document.querySelector('#libraryView')", 5, "back library before synthetic")

    # 3) 纯黑左半 + 纯白右半合成图：暗部/高光溢出警示与统计。
    cdp.js("""new Promise((resolve,reject)=>{const c=document.createElement('canvas');c.width=400;c.height=240;const x=c.getContext('2d');x.fillStyle='#000';x.fillRect(0,0,200,240);x.fillStyle='#fff';x.fillRect(200,0,200,240);c.toBlob(blob=>{if(!blob){reject(new Error('no blob'));return}window.__clipFile=new File([blob],'黑白裁切测试.png',{type:'image/png'});const dt=new DataTransfer();dt.items.add(window.__clipFile);const inp=document.getElementById('fileInput');inp.files=dt.files;inp.dispatchEvent(new Event('change',{bubbles:true}));resolve(true)},'image/png')})""")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===10", 12, "clip test imported")
    cdp.wait("(()=>{const e=[...document.querySelectorAll('#libGrid .tile')].find(x=>x.dataset.title==='黑白裁切测试');if(!e)return false;const i=e.querySelector('img');return i&&i.complete&&i.naturalWidth>0})()", 20, "clip test thumbnail")
    cdp.js("[...document.querySelectorAll('#libGrid .tile')].find(e=>e.dataset.title==='黑白裁切测试').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && viewerPhoto.complete && viewerPhoto.naturalWidth>0", 8, "clip viewer")
    cdp.js(INFO_OPEN); cdp.wait("document.getElementById('viewerHistogram')?.dataset.drawn==='1'", 8, "clip histogram")
    clip = cdp.js(SNAP)
    assert 10 < clip["clipLow"] < 70 and 10 < clip["clipHigh"] < 70 and 43 <= clip["mean"] <= 57, clip
    assert "alert" in clip["badgeLow"] and "alert" in clip["badgeHigh"] and clip["badgeLowText"] == clip["lowText"] and clip["badgeHighText"] == clip["highText"], clip
    cdp.shot("v0110-03-clipping-warning.png", .3)
    print(f"✓ 纯黑/纯白合成图的真实裁切：平均亮度 {clip['meanText']}，暗部溢出 {clip['lowText']}（{clip['badgeLow']}），高光溢出 {clip['highText']}（{clip['badgeHigh']}）", flush=True)

    # 4) 横屏详情坞：紧凑直方图卡片保持可见、不超出面板。
    cdp.send("Emulation.setDeviceMetricsOverride", {"width": 844, "height": 390, "deviceScaleFactor": 2, "mobile": True, "screenWidth": 844, "screenHeight": 390})
    cdp.wait("innerWidth===844 && innerHeight===390", 4, "landscape viewport"); time.sleep(.5)
    land = cdp.js(SNAP)
    assert land["panel"] and land["card"] and land["card"]["bottom"] <= land["panel"]["bottom"] + 1 and land["cssHeight"] >= 45 and land["cssHeight"] <= 60, (land["card"], land["panel"], land["cssHeight"])
    cdp.shot("v0110-04-landscape-histogram.png", .3)
    print(f"✓ 横屏 844×390：直方图仍可读（画布高 {land['cssHeight']:.0f}px、卡片不超出详情坞）", flush=True)
    print("PASS 5 checks · Photo v0.11.1 专业摄影直方图", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE, ignore_errors=True)
