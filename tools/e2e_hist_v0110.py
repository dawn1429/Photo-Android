# -*- coding: utf-8 -*-
"""Photo v0.20.0 专业直方图验收（桌面 Chrome 手机视口 + native-android）：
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

SNAP = """(()=>{const c=document.getElementById('viewerHistogram'),card=document.querySelector('.hist-card');return {version:XY.APP_VERSION,drawn:c.dataset.drawn,bins:c.dataset.bins,samples:+c.dataset.samples||0,mean:+c.dataset.mean||0,clipLow:+c.dataset.clipLow||0,clipHigh:+c.dataset.clipHigh||0,levels:+c.dataset.levels||0,w:c.width,h:c.height,mode:c.dataset.mode||'',topShare:+c.dataset.topShare||0,displayMax:+c.dataset.displayMax||0,tabs:[...document.querySelectorAll('.hist-tab')].map(x=>x.innerText.trim()),activeTab:document.querySelector('.hist-tab.active')?.dataset.histChannel||'',legend:[...document.querySelectorAll('.hist-legend span')].map(x=>x.innerText.trim()),legendColors:[...document.querySelectorAll('.hist-legend span')].map(x=>getComputedStyle(x).color),title:document.querySelector('.hist-title strong')?.textContent,sub:document.querySelector('.hist-title small')?.textContent,axis:[...document.querySelectorAll('.hist-axis span')].map(x=>x.textContent),meanText:document.getElementById('histMean')?.textContent,lowText:document.getElementById('histShadowStat')?.textContent,highText:document.getElementById('histHighlightStat')?.textContent,badgeLowText:document.getElementById('histShadowPct')?.textContent,badgeHighText:document.getElementById('histHighlightPct')?.textContent,badgeLow:document.getElementById('histShadowClip')?.className||'',badgeHigh:document.getElementById('histHighlightClip')?.className||'',aria:c.getAttribute('aria-label')||'',cssHeight:c.getBoundingClientRect().height,card:card?card.getBoundingClientRect().toJSON():null,panel:document.querySelector('.viewer-panel')?.getBoundingClientRect().toJSON()||null}})()"""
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
    stub = """Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{getServerInfo:function(){return JSON.stringify({apiBase:'http://127.0.0.1:8765',defaultBase:'http://127.0.0.1:8765',version:'0.20.0'});},openServerSettings:function(){},getIncomingImages:function(){return '[]';},ackIncomingImage:function(){},saveImageToGallery:function(n,m,b){return JSON.stringify({ok:true,name:n,bucket:'Pictures/Photo'});}}});"""
    cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": stub})
    cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && !document.querySelector('#libGrid .tile.pending')", 30, "seed library")
    assert cdp.js("XY.APP_VERSION") == "0.20.0", cdp.js("XY.APP_VERSION")

    # 1) 第一张演示图：打开详情，检查专业直方图结构与真实绘制。
    cdp.js("document.querySelector('#libGrid .tile').click();true")
    cdp.wait("!!document.getElementById('viewerPhoto') && viewerPhoto.complete && viewerPhoto.naturalWidth>0", 8, "viewer photo")
    cdp.js(INFO_OPEN)
    cdp.wait("document.querySelector('.viewer-docked .info-sheet') && document.getElementById('viewerHistogram')?.dataset.drawn==='1'", 8, "histogram drawn")
    s1 = cdp.js(SNAP)
    assert s1["drawn"] == "1" and s1["bins"] == "256" and s1["w"] == 1360 and s1["h"] == 560 and s1["samples"] > 50000, s1
    assert s1["mode"] == "rgb" and s1["displayMax"] > 100 and 0 <= s1["topShare"] < 8 and s1["tabs"] == ["RGB", "红 R", "绿 G", "蓝 B", "明度 L"] and s1["activeTab"] == "rgb", s1
    assert s1["legend"] == ["亮度 L", "红 R", "绿 G", "蓝 B"] and len(set(s1["legendColors"])) == 4, (s1["legend"], s1["legendColors"])
    assert s1["title"] == "直方图" and "256 LEVELS" in s1["sub"] and s1["axis"] == ["暗部 0", "64", "128", "192", "高光 255"], (s1["title"], s1["sub"], s1["axis"])
    assert 0 < s1["mean"] < 100 and s1["meanText"].endswith("%") and s1["lowText"] == s1["badgeLowText"] and s1["highText"] == s1["badgeHighText"] and s1["lowText"] != "--" and s1["highText"] != "--", s1
    assert "RGB 复合" in s1["aria"] and "严格线性" in s1["aria"] and "绝不截顶" in s1["aria"] and s1["cssHeight"] >= 118, (s1["aria"], s1["cssHeight"])
    pix = cdp.js("""(()=>{const c=document.getElementById('viewerHistogram'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;const o={red:0,green:0,blue:0,gray:0,painted:0};for(let i=0;i<d.length;i+=4){const r=d[i],g=d[i+1],b=d[i+2],a=d[i+3];if(a>60){o.painted++;if(r>150&&r>g+25&&r>b+25)o.red++;if(g>140&&g>r+22&&g>b+8)o.green++;if(b>150&&b>r+25&&b>g+12)o.blue++;if(Math.abs(r-g)<15&&Math.abs(g-b)<15&&r>120)o.gray++;}}return o})()""")
    assert pix["painted"] > 60000 and pix["red"] > 400 and pix["green"] > 400 and pix["blue"] > 400 and pix["gray"] > 300, pix
    cdp.shot("v0110-01-sunset-rgb-luma-histogram.png", .3)

    # Photoshop 风格通道切换：R/G/B/L 单通道独立纵轴；R 模式只应绘制红色系，不混入绿蓝曲线。
    channel_shots = {}
    for ch, label in [("r", "RED CHANNEL"), ("g", "GREEN CHANNEL"), ("b", "BLUE CHANNEL"), ("l", "LUMA")]:
        cdp.js("document.querySelector('.hist-tab[data-hist-channel=\"%s\"]').click();true" % ch); time.sleep(.12)
        sm = cdp.js(SNAP)
        assert sm["mode"] == ch and sm["activeTab"] == ch and label in sm["sub"] and sm["displayMax"] > 100, sm
        channel_shots[ch] = cdp.js("""(()=>{const c=document.getElementById('viewerHistogram'),d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let r=0,g=0,b=0,w=0;for(let i=0;i<d.length;i+=4){const R=d[i],G=d[i+1],B=d[i+2],A=d[i+3];if(A>60&&R>140&&R>G+24&&R>B+24)r++;if(A>60&&G>130&&G>R+20&&G>B+10)g++;if(A>60&&B>140&&B>R+24&&B>G+12)b++;if(A>60&&R>140&&Math.abs(R-G)<24&&Math.abs(G-B)<24)w++;}return {r:r,g:g,b:b,w:w,top:+c.dataset.topShare||0}})()""")
        if ch == "r":
            assert channel_shots[ch]["r"] > 8000 and channel_shots[ch]["g"] < 120 and channel_shots[ch]["b"] < 120, channel_shots[ch]
            cdp.shot("v0110-05-red-channel-fullheight.png", .25)
        elif ch == "g":
            assert channel_shots[ch]["g"] > 8000 and channel_shots[ch]["r"] < 120 and channel_shots[ch]["b"] < 120, channel_shots[ch]
        elif ch == "b":
            assert channel_shots[ch]["b"] > 8000 and channel_shots[ch]["r"] < 120 and channel_shots[ch]["g"] < 120, channel_shots[ch]
        else:
            assert channel_shots[ch]["w"] > 8000 and channel_shots[ch]["r"] < 120 and channel_shots[ch]["g"] < 120 and channel_shots[ch]["b"] < 120, channel_shots[ch]
        assert channel_shots[ch]["top"] < 8, channel_shots[ch]
    cdp.js("document.querySelector('.hist-tab[data-hist-channel=\"rgb\"]').click();true"); time.sleep(.15)
    assert cdp.js("viewerHistogram.dataset.mode") == "rgb"
    # 详情坞可上下滑动：直方图变大后下面信息仍可完整查看。
    sinfo = cdp.js("(()=>{const p=document.querySelector('.viewer-panel');return {sh:p.scrollHeight,ch:p.clientHeight,top:p.scrollTop}})()")
    assert sinfo["sh"] > sinfo["ch"] + 20 and sinfo["top"] == 0, sinfo
    rail0 = cdp.js("(()=>{const r=document.getElementById('panelScrollRail'),t=document.getElementById('panelScrollThumb'),d=document.querySelector('.viewer-docked'),p=document.querySelector('.viewer-panel'),rr=r.getBoundingClientRect(),dr=d.getBoundingClientRect();return {show:r.classList.contains('show'),inside:rr.left>=dr.left&&rr.right<=dr.right-6&&rr.top>=dr.top&&rr.bottom<=dr.bottom-6,rightGap:dr.right-rr.right,railW:rr.width,thumbH:t.getBoundingClientRect().height,transform:t.style.transform,nativeHidden:getComputedStyle(p).scrollbarWidth==='none'}})()")
    assert rail0["show"] and rail0["inside"] and rail0["nativeHidden"] and rail0["railW"] <= 5 and rail0["thumbH"] >= 24, rail0
    cdp.js("""(()=>{const t=document.querySelector('.hist-axis');const mk=(type,y,b)=>new PointerEvent(type,{bubbles:true,cancelable:true,pointerId:77,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:195,clientY:y});t.dispatchEvent(mk('pointerdown',390,1));t.dispatchEvent(mk('pointermove',330,1));t.dispatchEvent(mk('pointermove',250,1));t.dispatchEvent(mk('pointermove',170,1));t.dispatchEvent(mk('pointerup',170,0));return true})()""")
    time.sleep(.18)
    sdown = cdp.js("(()=>{const p=document.querySelector('.viewer-panel');return {top:p.scrollTop,max:p.scrollHeight-p.clientHeight,transform:p.style.transform,exists:!!p,sbar:getComputedStyle(p).overflowY}})()")
    assert sdown["exists"] and sdown["top"] > 60 and sdown["transform"] == "" and sdown["sbar"] in ("auto", "scroll"), sdown
    cdp.js("(()=>{const p=document.querySelector('.viewer-panel');p.scrollTop=p.scrollHeight;return true})()"); time.sleep(.1)
    bottom = cdp.js("(()=>{const p=document.querySelector('.viewer-panel'),note=document.querySelector('.sheet-gesture-tip'),pr=p.getBoundingClientRect(),nr=note?note.getBoundingClientRect():pr,rail=document.getElementById('panelScrollRail'),thumb=document.getElementById('panelScrollThumb'),rr=rail.getBoundingClientRect(),tr=thumb.getBoundingClientRect();return {top:p.scrollTop,max:p.scrollHeight-p.clientHeight,noteTop:nr.top,panelTop:pr.top,panelBottom:pr.bottom,noteVisible:!!note&&nr.top>=pr.top&&nr.bottom<=pr.bottom+1,atEnd:rail.classList.contains('at-end'),thumbBottom:tr.bottom,railBottom:rr.bottom,thumbInTrack:tr.bottom<=rr.bottom+.6&&tr.top>=rr.top-.6}})()")
    assert bottom["noteVisible"] and bottom["top"] >= bottom["max"] - 1 and bottom["atEnd"] and bottom["thumbInTrack"], bottom
    cdp.shot("v0110-06-details-scrolled-bottom.png", .25)
    cdp.js("document.querySelector('.viewer-panel').scrollTop=0;true"); time.sleep(.08)
    print(f"✓ 详情滚动：内容高 {sinfo['sh']}px／可视 {sinfo['ch']}px；上滑后 scrollTop={sdown['top']}（max {sdown['max']}），面板 transform 为空；滚到底部时来源/分组卡与收起提示完整进入可视区。自绘轨道宽 {rail0['railW']}px、距面板右侧 {rail0['rightGap']:.1f}px 完全在内，系统滚动条已隐藏；滑块 {rail0['thumbH']:.0f}px 到底部到达轨道末端", flush=True)
    print(f"✓ 通道切换：RGB复合/红/绿/蓝/明度五模式；单通道独立纵轴，R模式仅红色像素 {channel_shots['r']['r']}、G模式仅绿色 {channel_shots['g']['g']}、B模式仅蓝色 {channel_shots['b']['b']}、L模式灰阶 {channel_shots['l']['w']}；顶满频档占比均 <8%", flush=True)
    print(f"✓ 专业直方图结构：1360×560 / 256档 / {s1['samples']} 采样；四通道图例；均值 {s1['meanText']}，暗部 {s1['lowText']}，高光 {s1['highText']}；画布彩色像素 {pix}", flush=True)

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
    assert land["panel"] and land["card"] and land["card"]["bottom"] <= land["panel"]["bottom"] + 1 and land["cssHeight"] >= 60 and land["cssHeight"] <= 70, (land["card"], land["panel"], land["cssHeight"])
    cdp.shot("v0110-04-landscape-histogram.png", .3)
    print(f"✓ 横屏 844×390：直方图仍可读（画布高 {land['cssHeight']:.0f}px、卡片不超出详情坞）", flush=True)
    print("PASS 6 checks · Photo v0.20.0 专业摄影直方图（PS 风格线性纵轴 + 五通道模式）", flush=True)
except Exception:
    import traceback; traceback.print_exc(); sys.exit(1)
finally:
    try:
        if cdp: cdp.send("Browser.close")
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE, ignore_errors=True)
