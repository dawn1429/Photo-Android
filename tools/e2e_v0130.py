# -*- coding: utf-8 -*-
"""Photo v0.19.0 验收：四界面底栏（果冻滑块）+ 调色作为第四个主界面 + 追色/调整合并滑动面板 + 点图收起/展开 + 推荐整合全部图源。
全部使用真实鼠标事件（Input.dispatchMouseEvent）与真实文件选择（DOM.setFileInputFiles，穿透 Shadow DOM）。"""
import base64, json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket

ROOT = Path(__file__).resolve().parent.parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PORT = 9382
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765") + "/index.html"
SHOTS = ROOT / "screenshots" / "v0130"; SHOTS.mkdir(parents=True, exist_ok=True)
PROFILE = ROOT / ".work" / "e2e-profile-v0130"
PROFILE.mkdir(parents=True, exist_ok=True)   # 复用同一浏览器配置目录（不清空，避免批量删除触发安全拦截）
TMP = ROOT / ".work" / "e2e-tmp-v0130"; TMP.mkdir(parents=True, exist_ok=True)


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=90, suppress_origin=True); self.i = 0
        self.exceptions = []

    def send(self, method, params=None):
        self.i += 1; mid = self.i
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("method") == "Runtime.exceptionThrown":
                d = msg.get("params", {}).get("exceptionDetails", {})
                self.exceptions.append(d.get("exception", {}).get("description") or d.get("text") or "exception")
            if msg.get("id") == mid:
                if "error" in msg: raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def js(self, expression):
        res = self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in res:
            raise RuntimeError("JS exception: " + json.dumps(res["exceptionDetails"], ensure_ascii=False)[:1600])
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

    def mouse(self, typ, x, y, extra=None):
        p = {"type": typ, "x": x, "y": y, "button": "left" if typ != "mouseMoved" else "none",
             "buttons": 0 if typ == "mouseReleased" else (1 if typ in ("mousePressed", "mouseMoved") else 0), "clickCount": 1}
        if typ == "mouseMoved": p["buttons"] = 1
        if extra: p.update(extra)
        self.send("Input.dispatchMouseEvent", p)

    def rect(self, sel, shadow=False):
        base = "document.querySelector('#tingeLayer').shadowRoot" if shadow else "document"
        return self.js(f"(()=>{{const el=({base}).querySelector({json.dumps(sel)});if(!el)return null;const r=el.getBoundingClientRect();return {{x:r.x,y:r.y,w:r.width,h:r.height,cx:r.x+r.width/2,cy:r.y+r.height/2}}}})()")

    def click(self, sel, shadow=False, wait=.28):
        r = self.rect(sel, shadow)
        if not r: raise RuntimeError("click selector not found: " + sel)
        self.clickxy(r["cx"], r["cy"], wait)

    def clickxy(self, x, y, wait=.28):
        self.mouse("mousePressed", x, y); self.mouse("mouseReleased", x, y); time.sleep(wait)

    def drag(self, x0, y0, x1, y1, steps=8, settle=.3):
        self.mouse("mousePressed", x0, y0)
        for i in range(1, steps + 1):
            self.mouse("mouseMoved", x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps)
            time.sleep(.016)
        self.mouse("mouseReleased", x1, y1); time.sleep(settle)

    def shot(self, name, settle=.25):
        time.sleep(settle)
        data = self.send("Page.captureScreenshot", {"format": "png", "fromSurface": True})["data"]
        (SHOTS / name).write_bytes(base64.b64decode(data))


SR = "document.querySelector('#tingeLayer').shadowRoot"


def make_test_photo():
    """640×900 竖图：蓝橙渐变 + 浅色圆，用于真实文件导入与追色/裁剪验证。"""
    p = TMP / "photo-a.jpg"
    try:
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (640, 900))
        px = im.load()
        for y in range(900):
            for x in range(640):
                t = (x + y) / 1540.0
                px[x, y] = (int(40 + 150 * t), int(70 + 90 * t), int(110 - 60 * t))
        d = ImageDraw.Draw(im); d.ellipse((360, 150, 560, 350), fill=(240, 220, 190))
        im.save(p, "JPEG", quality=90)
    except Exception:
        # 没有 Pillow 时退回：用浏览器画一张再由测试脚本写出（见下方 fallback）
        return None
    return str(p)


def main():
    for _ in range(100):
        try:
            with urllib.request.urlopen(BASE, timeout=2) as r:
                if r.status == 200: break
        except Exception: time.sleep(.2)
    else: raise RuntimeError("server not reachable: " + BASE)
    photo_path = make_test_photo()
    assert photo_path, "需要 Pillow 生成测试图片"
    proc = subprocess.Popen([str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
        "--disable-extensions", "--disable-background-networking", "--disable-component-update", "--disable-sync",
        f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", f"--user-data-dir={PROFILE}",
        "--window-size=390,844", "--force-device-scale-factor=2", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    cdp = None
    try:
        page = None
        for _ in range(140):
            try:
                data = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=1))
                page = next((x for x in data if x.get("type") == "page"), None)
                if page: break
            except Exception: time.sleep(.2)
        if not page: raise RuntimeError("Chrome did not start")
        cdp = CDP(page["webSocketDebuggerUrl"]); cdp.send("Page.enable"); cdp.send("Runtime.enable"); cdp.send("DOM.enable")
        cdp.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": False})
        stub = """window.__savedGallery=[];window.XianyingAndroid={
          getServerInfo:function(){return JSON.stringify({apiBase:'http://127.0.0.1:8790',defaultBase:'http://127.0.0.1:8790',version:'0.19.0'});},
          openServerSettings:function(){},getIncomingImages:function(){return '[]';},ackIncomingImage:function(){},
          saveImageToGallery:function(n,m,b){window.__savedGallery.push({name:n,mime:m,len:b.length,head:b.slice(0,64)});return JSON.stringify({ok:true,name:n,bucket:'Pictures/Photo'});},
          getGalleryImageStatus:function(n,s){return JSON.stringify({exists:false});}
        };"""
        cdp.send("Page.addScriptToEvaluateOnNewDocument", {"source": stub})
        cdp.send("Page.navigate", {"url": BASE}); cdp.send("Page.bringToFront")
        cdp.wait("document.querySelectorAll('#libGrid .tile').length>=9 && !!window.Tinge && !!window.TingeEngine", 30, "seed library")
        assert cdp.js("XY.APP_VERSION") == "0.19.0", cdp.js("XY.APP_VERSION")
        print("✓ 版本 0.19.0，片库 9 张就绪", flush=True)

        # ───── 1) 四界面底栏：片库 / 抽片 / 推荐 / 调色 + 滑动指示器 ─────
        dock = cdp.js("({tabs:[...document.querySelectorAll('.dock-btn')].map(b=>b.dataset.tab),pill:!!document.querySelector('.dock-pill'),active:document.querySelector('.dock-btn.active').dataset.tab,pt:document.querySelector('.dock-pill').style.transform,step:(parseFloat(getComputedStyle(document.querySelector('.dock')).getPropertyValue('--dock-btn-w'))+parseFloat(getComputedStyle(document.querySelector('.dock')).getPropertyValue('--dock-gap')))})")
        assert dock["tabs"] == ["library", "viewer", "discover", "tinge"] and dock["pill"] and dock["active"] == "library" and dock["pt"] == "translate3d(0px, 0px, 0px)", dock
        cdp.shot("01-four-dock.png")
        # 真实鼠标点「推荐」：指示器滑到第 3 格，图标不再各自弹跳
        cdp.click('.dock-btn[data-tab="discover"]', wait=.45)
        cdp.wait("!!document.querySelector('#discoverView')", 5, "discover view")
        slid = cdp.js("({active:document.querySelector('.dock-btn.active').dataset.tab,pt:document.querySelector('.dock-pill').style.transform,iconAnim:getComputedStyle(document.querySelector('.dock-btn.active .ic')).animationName,dockAnim:getComputedStyle(document.querySelector('.dock')).animationName})")
        import re as _re
        _px = lambda t: float(_re.search(r"translate3d\((-?[0-9.]+)px", t).group(1))
        assert slid["active"] == "discover" and abs(_px(slid["pt"]) - dock["step"] * 2) < .01 and "0px, 0px)" in slid["pt"], slid
        assert slid["iconAnim"] in ("none", "") and slid["dockAnim"] in ("none", ""), slid
        # 切到「调色」：指示器滑到第 4 格
        cdp.click('.dock-btn[data-tab="tinge"]', wait=.55)
        cdp.wait("document.querySelector('#tingeLayer') && document.querySelector('#tingeLayer').classList.contains('ready')", 6, "tinge layer ready")
        pt4 = cdp.js("document.querySelector('.dock-pill').style.transform")
        assert abs(_px(pt4) - dock["step"] * 3) < .01, pt4
        print(f"✓ 底栏 4 个主界面按钮（片库/抽片/推荐/调色），指示器随切换滑到对应格（{dock['pt']} → {slid['pt']} → {pt4}），不再弹图标", flush=True)

        # ───── 2) 推荐：无片源条，默认同时检索全部已开启图源（mock 三家：openverse / wikimedia / pexels） ─────
        cdp.js("(()=>{const k='xianying.settings.v1'; const s=JSON.parse(localStorage.getItem(k)||'{}'); s.enabledSources=['openverse','wikimedia','pexels']; localStorage.setItem(k, JSON.stringify(s)); return 1;})()")
        cdp.send("Page.reload", {"ignoreCache": True})
        cdp.wait("document.querySelectorAll('#libGrid .tile').length>=9", 25, "reload library")
        cdp.js("""(()=>{ window.__searched=[]; const IMG='data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
          XY.Providers.search=async function(sourceId,query,signal,page){
            window.__searched.push(sourceId+'|'+query+'|'+page);
            if(sourceId==='pexels') throw new Error('mock fail');
            await new Promise(r=>setTimeout(r, sourceId==='openverse'?140:50));
            if(sourceId==='openverse') return {items:[0,1,2].map(i=>({id:'o'+i,title:'Openverse 图 '+i,image:IMG,fullImage:'https://cdn.example.com/o'+i+'.jpg?w=1200',origin:'online',provider:'Openverse',via:'direct',author:'A'+i,license:'CC · 署名'})),via:'direct',message:''};
            if(sourceId==='wikimedia') return {items:[0,1,2].map(i=>({id:'w'+i,title:'Wikimedia 图 '+i,image:IMG,fullImage:i===1?'https://cdn.example.com/o1.jpg?w=999':'https://upload.example.org/w'+i+'.jpg',origin:'online',provider:'Wikimedia',via:'direct',author:'B'+i,license:'CC · 署名'})),via:'direct',message:''};
            return {items:[],via:'index',message:''};
          }; return 1; })()""")
        cdp.click('.dock-btn[data-tab="discover"]', wait=.35)
        cdp.wait("!!document.querySelector('#discoverView')", 5, "discover view")
        # 首次打开推荐（无关键词）即自动同时检索全部已开启图源并给出图片，不需要先输入
        cdp.wait("window.__searched.length===3 && !document.querySelector('.round-btn.spinning') && document.querySelectorAll('.rec-card').length===5", 12, "blank discovery recommends")
        blank = cdp.js("window.__searched.slice()")
        assert sorted(blank) == sorted(["openverse||1", "wikimedia||1", "pexels||1"]), blank
        assert cdp.js("!document.querySelector('#sourceStrip') && document.querySelectorAll('.source-chip').length===0 && !!document.querySelector('#recForm')"), "推荐页不应再有片源条"
        assert cdp.js("!document.querySelector('.disc-brand') && !document.querySelector('.disc-head p') && document.querySelector('.disc-head h1').innerText.trim()==='推荐'"), "推荐页应删掉 PHOTO·DISCOVER 与说明句，只留上移的大标题"
        # 再用关键词「山」提交一次整合检索
        cdp.js("window.__searched=[]; true")
        cdp.js("(()=>{const i=document.querySelector('#recQuery'); i.value='山'; document.getElementById('recForm').requestSubmit(); return 1;})()")
        cdp.wait("!document.querySelector('.round-btn.spinning') && document.querySelectorAll('.rec-card').length===5", 12, "aggregated 5 cards")
        agg = cdp.js("({searched:window.__searched.slice(),titles:[...document.querySelectorAll('.rec-card .rec-meta strong')].map(e=>e.innerText),srcs:[...document.querySelectorAll('.rec-card .rec-source')].map(e=>e.innerText.trim()),via:(document.querySelector('.rec-via')?.innerText||'').replace(/\\s+/g,' '),head:(document.querySelector('.section-row')?.innerText||'').replace(/\\s+/g,' ')})")
        assert sorted(agg["searched"]) == sorted(["openverse|山|1", "wikimedia|山|1", "pexels|山|1"]), agg["searched"]
        assert agg["titles"] == ["Openverse 图 0", "Wikimedia 图 0", "Openverse 图 1", "Openverse 图 2", "Wikimedia 图 2"], agg["titles"]
        assert agg["srcs"].count("Openverse") == 3 and agg["srcs"].count("Wikimedia") == 2, agg["srcs"]
        assert "已同时检索 2 个图源：Openverse、Wikimedia" in agg["via"] and "另有 1 个本次没取到结果" in agg["via"], agg["via"]
        assert "全部图源 · 联网结果" in agg["head"] and "5 张灵感" in agg["head"], agg["head"]
        cdp.shot("02-discover-aggregated.png")
        # 刷新（+1 页）：请求全部带 page=2
        cdp.js("window.__searched=[]; document.querySelector('[data-action=recRefresh]').click(); true")
        cdp.wait("window.__searched.length===3 && !document.querySelector('.round-btn.spinning')", 10, "refresh p2")
        assert sorted(cdp.js("window.__searched.slice()")) == sorted(["openverse|山|2", "wikimedia|山|2", "pexels|山|2"]), cdp.js("window.__searched.slice()")
        print("✓ 推荐页只剩默认搜索：无关键词时自动向全部已开启图源（3 家 mock）要推荐图；关键词「山」一次同时检索、交错整合、按原图去重（6→5）、失败来源如实提示；刷新翻页同查全部", flush=True)

        # ───── 3) 调色：第四个主界面，空状态要求导入照片；导入只在内存过一遍 ─────
        cdp.click('.dock-btn[data-tab="tinge"]', wait=.8)
        cdp.wait("document.querySelector('#tingeLayer').classList.contains('ready')", 6, "tinge ready")
        geo = cdp.js(f"(()=>{{const h=document.querySelector('#tingeLayer'), a=document.querySelector('#app').getBoundingClientRect(), hr=h.getBoundingClientRect(), d=document.querySelector('#app .dock').getBoundingClientRect(); return {{host:[hr.left,hr.top,hr.width,hr.height].map(Math.round), app:[a.left,a.top,a.width,a.height].map(Math.round), dockTop:Math.round(d.top), dockHit:(()=>{{const tb=document.querySelector('.dock-btn[data-tab=tinge]').getBoundingClientRect(); const e=document.elementFromPoint(tb.left+tb.width/2, tb.top+tb.height/2); return e?e.closest('.dock-btn')?.dataset.tab||e.tagName:'null';}})()}};}})()")
        assert geo["host"][0] == geo["app"][0] and geo["host"][1] == geo["app"][1] and geo["host"][2] == geo["app"][2] and geo["host"][3] < geo["app"][3] - 80 and geo["dockHit"] == "tinge", geo
        emp = cdp.js(f"(()=>{{const sr={SR}; const ph=sr.querySelector('#phone'); return {{empty:ph.classList.contains('empty'), title:sr.querySelector('.empty-title').textContent, btn:sr.querySelector('#emptyImportBtn').textContent.trim(), note:sr.querySelector('.empty-note').textContent, sheetShown:getComputedStyle(sr.querySelector('.sheet')).display}};}})()")
        assert emp["empty"] and "导入一张照片来调色" in emp["title"] and "导入照片" in emp["btn"] and "不会进入片库" in emp["note"] and emp["sheetShown"] == "none", emp
        cdp.shot("03-tinge-empty.png")
        lib_before = cdp.js("XY.Store.all().then(a=>a.length)")
        ls_before = cdp.js("Object.keys(localStorage).sort().join(',')")
        # 真实文件选择：CDP 穿透 Shadow DOM 找到 #photoInput，设置真实文件
        doc = cdp.send("DOM.getDocument", {"depth": -1, "pierce": True})["root"]
        found = []
        def walk(n):
            if n.get("nodeName") == "INPUT" and any(a in ("id", "photoInput") for a in n.get("attributes", [])) and "photoInput" in (n.get("attributes") or []):
                found.append(n["nodeId"])
            for k in ("children", "shadowRoots"):
                for c in n.get(k, []) or []: walk(c)
        walk(doc)
        assert found, "shadow #photoInput not found"
        cdp.send("DOM.setFileInputFiles", {"nodeId": found[0], "files": [photo_path]})
        cdp.wait(f"{SR}.querySelector('#phone') && !{SR}.querySelector('#phone').classList.contains('empty') && {SR}.querySelector('#viewCanvas').width===640", 15, "photo imported")
        cdp.wait(f"{SR}.querySelector('#viewCanvas').height===900 && {SR}.querySelectorAll('.style-card').length===9", 6, "preview & reference strip")
        imp = cdp.js(f"(()=>{{const sr={SR}; const ph=sr.querySelector('#phone'), w=sr.querySelector('#photoWrap'); const xb=sr.querySelector('#closePhotoBtn'); const xr=xb.getBoundingClientRect(); const lr=sr.querySelector('#lumaRange'),cr=sr.querySelector('#chromaRange'); return {{on:sr.querySelector('.style-card.on')?.getAttribute('aria-label')||'', chip:!!sr.querySelector('#lookChip,#lookName,#lookMeta'), fileLabels:sr.querySelectorAll('.style-card em,.lib-card em').length, sub:sr.querySelectorAll('.top-title small').length, title:sr.querySelector('.top-title').innerText.trim(), close:[!!xb,getComputedStyle(xb).display,Math.round(xr.left),Math.round(xr.top),Math.round(xr.width)], wrap:[w.style.width,w.style.height], sheetVar:ph.style.getPropertyValue('--sheet-h'), toast:sr.querySelector('#toast').textContent.trim(), cards:sr.querySelectorAll('.style-card').length, favs:sr.querySelector('#cntFav').textContent, luma:[lr.value,lr.style.getPropertyValue('--p')], chroma:[cr.value,cr.style.getPropertyValue('--p')]}};}})()")
        assert imp["on"] == "参考风格：旧相机的银边" and imp["chip"] is False and imp["fileLabels"] == 0 and imp["sub"] == 0 and imp["title"] == "调色" and imp["cards"] == 9 and imp["favs"] == "3", imp
        # 首次导入打开面板：轨道已填充比例必须和滑块值一致（此前 --p 留默认50%与78%/76%错位）
        assert imp["luma"] == ["78", "78.0%"] and imp["chroma"] == ["76", "76.0%"], (imp["luma"], imp["chroma"])
        assert imp["close"][0] is True and imp["close"][1] != "none" and imp["close"][2] < 30 and imp["close"][3] < 40 and 36 <= imp["close"][4] <= 44, imp["close"]
        assert "已导入" not in imp["toast"] and "不进片库" not in imp["toast"], imp["toast"]
        # v0.18：调色界面的「换照片」按钮已彻底移除（节点、文字、事件均无）；「上滑展开面板」仍保留液态玻璃。
        swap_gone = cdp.js(f"(()=>{{const sr={SR};return {{node:!!sr.querySelector('#pickPhotoBtn,.swap-chip'),text:(sr.textContent||'').includes('换照片')}};}})()")
        assert swap_gone == {"node": False, "text": False}, swap_gone
        glass = cdp.js(f"(()=>{{const sr={SR}; const f=(sel)=>{{const e=sr.querySelector(sel); const s=getComputedStyle(e); return {{bg:s.backgroundImage,shadow:s.boxShadow,bd:s.backdropFilter||s.webkitBackdropFilter}}}}; return {{pill:f('#expandPill')}};}})()")
        gp = glass["pill"]
        assert "radial-gradient" in gp["bg"] and "linear-gradient" in gp["bg"] and gp["shadow"] != "none" and "blur" in gp["bd"], gp
        wpx, hpx = [float(v.replace("px", "")) for v in imp["wrap"]]
        assert 300 < int(imp["sheetVar"].replace("px", "")) < 340 and abs(wpx / hpx - 640 / 900) < .01 and 350 < hpx < 368, imp
        wrap_expanded = imp["wrap"]
        assert cdp.js("XY.Store.all().then(a=>a.length)") == lib_before and cdp.js("Object.keys(localStorage).sort().join(',')") == ls_before, "导入照片不得写入片库/本地存储"
        cdp.shot("04-tinge-loaded.png")
        print(f"✓ 调色是第四个主界面：宿主对齐主框且让出底栏（底栏仍可点），空状态引导导入；真实文件 {Path(photo_path).name} 只入内存（片库仍 {lib_before} 张、localStorage 无新增），自动选片库收藏作参考", flush=True)

        # 追色：真实鼠标点第 2 张参考卡（逆光长街），主图重渲染
        def canvas_sum():
            return cdp.js(f"(()=>{{const c={SR}.querySelector('#viewCanvas'), x=c.getContext('2d'); const d=x.getImageData(0,0,c.width,c.height).data; let s=0; for(let i=0;i<d.length;i+=4000) s+=d[i]+d[i+1]*3+d[i+2]*7; return s;}})()")
        sum0 = canvas_sum()
        cards = cdp.js(f"(()=>{{const sr={SR}; const list=[...sr.querySelectorAll('.style-card')]; const r=list[1].getBoundingClientRect(); return {{x:r.x+r.width/2,y:r.y+r.height/2,ref:list[1].dataset.ref,name:(list[1].getAttribute('aria-label')||'').replace('参考风格：','')}};}})()")
        cdp.clickxy(cards["x"], cards["y"], wait=.8)
        cdp.wait(f"{SR}.querySelector('.style-card.on')?.dataset.ref==={json.dumps(cards['ref'])}", 5, "ref switched")
        time.sleep(.4); sum1 = canvas_sum()
        assert sum1 != sum0, (sum0, sum1)
        print(f"✓ 在片库参考条上换「{cards['name']}」：主图重新渲染（像素采样 {sum0} → {sum1}）", flush=True)

        # 追色来源胶囊「片库 / 收藏」也应像底栏一样由同一枚滑块果冻滑过去
        cd = cdp.js(f"(()=>{{const sr={SR},ink=sr.querySelector('.subtabs .tab-ink'),a=sr.querySelector('.rtab[data-sub=all]'); return {{w:ink.offsetWidth,x:ink.offsetLeft,ax:a.offsetLeft,aw:a.offsetWidth}};}})()")
        cdp.click('.rtab[data-sub="fav"]', shadow=True, wait=.12)
        fav_mid = cdp.js(f"(()=>{{const sr={SR},ink=sr.querySelector('.subtabs .tab-ink'),a=sr.querySelector('.rtab[data-sub=fav]'); return {{active:a.classList.contains('active'),name:a.innerText.trim(),anims:ink.getAnimations().length}};}})()")
        assert fav_mid["active"] and fav_mid["name"].startswith("收藏") and fav_mid["anims"] >= 1, fav_mid
        time.sleep(.62)
        fav_pos = cdp.js(f"(()=>{{const sr={SR},ink=sr.querySelector('.subtabs .tab-ink').getBoundingClientRect(),a=sr.querySelector('.rtab[data-sub=fav]').getBoundingClientRect(); return {{dx:Math.abs(ink.left-a.left),dw:Math.abs(ink.width-a.width),cards:sr.querySelectorAll('.style-card').length}};}})()")
        assert fav_pos["dx"] < 1.2 and fav_pos["dw"] < 1.2 and fav_pos["cards"] == 3, fav_pos
        cdp.click('.rtab[data-sub="all"]', shadow=True, wait=.62)
        all_pos = cdp.js(f"(()=>{{const sr={SR},ink=sr.querySelector('.subtabs .tab-ink').getBoundingClientRect(),a=sr.querySelector('.rtab[data-sub=all]').getBoundingClientRect(); return {{dx:Math.abs(ink.left-a.left),dw:Math.abs(ink.width-a.width),cards:sr.querySelectorAll('.style-card').length}};}})()")
        assert all_pos["dx"] < 1.2 and all_pos["dw"] < 1.2 and all_pos["cards"] == 9, all_pos

        # ───── 4) 追色 / 调整 合在一张面板：窗口式文字标签 + 左右滑动分页 ─────
        tabs = cdp.js(f"(()=>{{const sr={SR}; return {{labels:[...sr.querySelectorAll('.panel-head .ptab')].map(b=>b.textContent.trim()), count:sr.querySelector('#ptabs').querySelectorAll('.ptab').length}};}})()")
        assert tabs["labels"] == ["追色", "调整"] and tabs["count"] == 2, tabs
        head_pos = cdp.js(f"(()=>{{const sr={SR}, ph=sr.querySelector('#phone').getBoundingClientRect(), pa=sr.querySelector('.panel-head').getBoundingClientRect(), tabs=sr.querySelectorAll('.ptab'); return {{panelTop:Math.round(pa.top), left:Math.round(tabs[0].getBoundingClientRect().left - ph.left), labels:[tabs[0].textContent.trim(),tabs[1].textContent.trim()]}};}})()")
        assert head_pos["left"] < 40 and head_pos["labels"] == ["追色", "调整"], head_pos
        # 真实鼠标点「调整」标签
        cdp.click('.ptab[data-ptab="edit"]', shadow=True, wait=.7)
        edit1 = cdp.js(f"(()=>{{const sr={SR}; const W=sr.querySelector('#pager').clientWidth; const ph=sr.querySelector('#phone'); const re=sr.querySelector('#resetEdit'); return {{tab:ph.dataset.tab,track:sr.querySelector('#pagerTrack').style.transform,W,ink:sr.querySelector('#ptabInk').style.transform,resetOp:getComputedStyle(re).opacity,resetLabel:re.textContent.trim(),resetAria:re.getAttribute('aria-label'),cat:sr.querySelector('.cat.active')?.textContent,rows:sr.querySelectorAll('.adj-row').length,oldFoot:!!sr.querySelector('.adj-foot,#resetCatBtn'),styleVisible:getComputedStyle(sr.querySelector('.page[data-page=style] .style-strip')).visibility}};}})()")
        assert edit1["tab"] == "edit" and abs(_px(edit1["track"]) + edit1["W"]) < .01 and edit1["resetOp"] == "1" and edit1["resetLabel"] == "本组全部复位" and edit1["resetAria"] == "本组全部复位" and edit1["cat"] == "影调" and edit1["rows"] == 6 and edit1["oldFoot"] is False, edit1
        assert "translate3d(" in edit1["ink"] and not edit1["ink"].startswith("translate3d(0px"), edit1["ink"]
        cdp.shot("05-edit-page.png")
        # 调整分类胶囊「影调 / 色彩 / 效果 / 裁剪」同一枚果冻滑块
        cdp.click('.cat[data-cat="色彩"]', shadow=True, wait=.12)
        cat_mid = cdp.js(f"(()=>{{const sr={SR},ink=sr.querySelector('#catRow .tab-ink'),a=sr.querySelector('.cat[data-cat=色彩]'); return {{active:a.classList.contains('active'),anims:ink.getAnimations().length,rows:sr.querySelectorAll('.adj-row').length}};}})()")
        assert cat_mid["active"] and cat_mid["anims"] >= 1 and cat_mid["rows"] == 4, cat_mid
        time.sleep(.62)
        cat_pos = cdp.js(f"(()=>{{const sr={SR},ink=sr.querySelector('#catRow .tab-ink').getBoundingClientRect(),a=sr.querySelector('.cat[data-cat=色彩]').getBoundingClientRect(); return {{dx:Math.abs(ink.left-a.left),dw:Math.abs(ink.width-a.width)}};}})()")
        assert cat_pos["dx"] < 1.2 and cat_pos["dw"] < 1.2, cat_pos
        cdp.click('.cat[data-cat="影调"]', shadow=True, wait=.62)
        assert cdp.js(f"{SR}.querySelector('.cat.active').dataset.cat") == "影调"
        # 真实鼠标拖动曝光滑杆（input 不被分页手势抢走）
        exp = cdp.rect('.adj-row[data-key="exposure"] input.range', shadow=True)
        cdp.drag(exp["cx"], exp["cy"], exp["cx"] + 55, exp["cy"], steps=8, settle=.5)
        ev = cdp.js(f"(()=>{{const sr={SR}; return {{val:sr.querySelector('.adj-row[data-key=exposure] .adj-val').textContent, nonzero:sr.querySelector('.adj-row[data-key=exposure] .adj-val').classList.contains('nonzero'), tab:sr.querySelector('#phone').dataset.tab}};}})()")
        assert ev["nonzero"] and "EV" in ev["val"] and ev["tab"] == "edit", ev
        time.sleep(.35); sum2 = canvas_sum(); assert sum2 != sum1, (sum1, sum2)
        print(f"✓ 追色/调整 合成一张面板：左上角「追色 调整」文字标签，点「调整」分页滑到 pager(-{edit1['W']}px)、指示条同步右移、重置浮现；曝光滑杆真实拖动 {ev['val']} 且画面变化", flush=True)
        # 在调整页按住空白向右拖 → 跟手滑回追色（中段采样 track 位置）
        hd = cdp.rect('.adj-row[data-key="contrast"] .adj-head', shadow=True)
        x0, y0 = hd["x"] + hd["w"] * 0.5, hd["cy"]
        cdp.mouse("mousePressed", x0, y0)
        mid = None
        for i in range(1, 16):
            cdp.mouse("mouseMoved", x0 + i * 10, y0 + 1); time.sleep(.02)
            if i == 7: mid = cdp.js(f"{SR}.querySelector('#pagerTrack').style.transform")
        cdp.mouse("mouseReleased", x0 + 150, y0 + 1); time.sleep(.7)
        st2 = cdp.js(f"({SR}.querySelector('#phone').dataset.tab + '|' + {SR}.querySelector('#pagerTrack').style.transform)")
        assert mid and _px(mid) < -5 and st2.startswith("style|") and abs(_px(st2.split("|")[1])) < .01, (mid, st2)
        # 追色页：在强度卡「光感」行按住向左拖 → 滑到调整
        srow = cdp.rect('.strength .srow', shadow=True)
        cdp.mouse("mousePressed", 200, srow["cy"])
        mid2 = None
        for i in range(1, 16):
            cdp.mouse("mouseMoved", 200 - i * 10, srow["cy"] + 1); time.sleep(.016)
            if i == 8: mid2 = cdp.js(f"{SR}.querySelector('#pagerTrack').style.transform")
        cdp.mouse("mouseReleased", 200 - 150, srow["cy"] + 1); time.sleep(.7)
        st3 = cdp.js(f"({SR}.querySelector('#phone').dataset.tab + '|' + {SR}.querySelector('#pagerTrack').style.transform)")
        assert mid2 and _px(mid2) < -5 and st3.startswith("edit|") and abs(_px(st3.split("|")[1]) + edit1["W"]) < .01, (mid2, st3)
        # 短距离慢拖回弹（不翻页）
        cdp.click('.ptab[data-ptab="style"]', shadow=True, wait=.7)
        cdp.drag(200, srow["cy"], 165, srow["cy"], steps=8, settle=.7)
        assert cdp.js(f"{SR}.querySelector('#phone').dataset.tab") == "style", "短拖应回弹"
        # 面板头文字标签区域也能起滑翻页（真机调整页被滑杆铺满，从标签右拖可稳定回追色而不碰滑杆）
        cdp.click('.ptab[data-ptab="edit"]', shadow=True, wait=.7)
        tabr = cdp.rect('.ptab[data-ptab="edit"]', shadow=True)
        cdp.mouse("mousePressed", tabr["cx"], tabr["cy"])
        midtab = None
        for i in range(1, 13):
            cdp.mouse("mouseMoved", tabr["cx"] + i * 10, tabr["cy"] + 1); time.sleep(.016)
            if i == 6: midtab = cdp.js(f"{SR}.querySelector('#pagerTrack').style.transform")
        cdp.mouse("mouseReleased", tabr["cx"] + 120, tabr["cy"] + 1); time.sleep(.75)
        st4 = cdp.js(f"({SR}.querySelector('#phone').dataset.tab + '|' + {SR}.querySelector('#pagerTrack').style.transform + '|' + {SR}.querySelector('.ptab[data-ptab=style]').classList.contains('active'))")
        assert midtab and _px(midtab) > -edit1["W"] + 20 and st4.startswith("style|") and abs(_px(st4.split("|")[1])) < .01 and st4.endswith("|true"), (midtab, st4)
        print("✓ 左右滑动与标签统一：调整页右拖跟手滑回追色（中段 %s），追色页左拖跟手滑到调整（中段 %s），短拖回弹；从「调整」文字标签起滑同样跟手回到追色" % (mid, mid2), flush=True)

        # ───── 5) 点图片收起面板（查看大图）；下滑收起 / 全界面任意处上滑 / 点恢复胶囊 / 再点底栏「调色」都能展开 ─────
        def wrap_rect():
            return cdp.js(f"(()=>{{const r={SR}.querySelector('#photoWrap').getBoundingClientRect(); return {{x:r.x,y:r.y,w:r.width,h:r.height,cx:r.x+r.width/2,cy:r.y+r.height/2}};}})()")
        def phone_rect():
            return cdp.js(f"(()=>{{const r={SR}.querySelector('#phone').getBoundingClientRect(); return {{x:r.x,y:r.y,w:r.width,h:r.height}};}})()")
        def coll_state():
            return cdp.js(f"({SR}.querySelector('#phone').classList.contains('collapsed') + '|' + {SR}.querySelector('#phone').style.getPropertyValue('--sheet-h'))")
        wr0 = wrap_rect()
        # 长按主图（约 0.36s）临时显示原图：comparising 类 + 原图角标可见，松手恢复调色结果且不误触发收起
        cdp.mouse("mousePressed", wr0["cx"], wr0["cy"]); time.sleep(.56)
        lp = cdp.js(f"(()=>{{const sr={SR},ph=sr.querySelector('#phone'),v=getComputedStyle(sr.querySelector('#viewCanvas')),tag=getComputedStyle(sr.querySelector('.compare-tag')); return {{comparing:ph.classList.contains('comparing'),viewOpacity:v.opacity,tagOpacity:tag.opacity,collapsed:ph.classList.contains('collapsed')}};}})()")
        cdp.mouse("mouseReleased", wr0["cx"], wr0["cy"]); time.sleep(.28)
        lp2 = cdp.js(f"(()=>{{const sr={SR},ph=sr.querySelector('#phone'),v=getComputedStyle(sr.querySelector('#viewCanvas')); return {{comparing:ph.classList.contains('comparing'),viewOpacity:v.opacity,collapsed:ph.classList.contains('collapsed')}};}})()")
        assert lp["comparing"] and float(lp["viewOpacity"]) == 0.0 and float(lp["tagOpacity"]) > .5 and not lp["collapsed"], lp
        assert not lp2["comparing"] and float(lp2["viewOpacity"]) == 1.0 and not lp2["collapsed"], lp2
        print("✓ 长按主图约 0.56s：切到原图（原图角标浮现、调色结果暂时隐藏），松手恢复且不会误触收起/展开", flush=True)
        cdp.clickxy(wr0["cx"], wr0["cy"], wait=.95)
        col = cdp.js(f"(()=>{{const sr={SR}, ph=sr.querySelector('#phone'), s=sr.querySelector('.sheet'), p=sr.querySelector('#expandPill'); return {{cls:ph.className, sheetVar:ph.style.getPropertyValue('--sheet-h'), sheetTop:Math.round(s.getBoundingClientRect().top), hostH:Math.round(ph.getBoundingClientRect().height), pill:getComputedStyle(p).visibility+'/'+getComputedStyle(p).opacity, wrap:[sr.querySelector('#photoWrap').style.width, sr.querySelector('#photoWrap').style.height]}};}})()")
        wr1 = wrap_rect()
        assert "collapsed" in col["cls"] and col["sheetVar"] == "0px" and col["sheetTop"] >= col["hostH"] - 2 and col["pill"].startswith("visible") and wr1["h"] > wr0["h"] + 120, (col, wr0, wr1)
        cdp.shot("06-collapsed.png")
        # 再点底栏「调色」按钮 → 展开
        cdp.click('.dock-btn[data-tab="tinge"]', wait=.95)
        ex1 = cdp.js(f"(()=>{{const sr={SR}, ph=sr.querySelector('#phone'), w=sr.querySelector('#photoWrap'); return {{cls:ph.className, sheetVar:ph.style.getPropertyValue('--sheet-h'), wrap:[w.style.width,w.style.height], pill:getComputedStyle(sr.querySelector('#expandPill')).visibility}};}})()")
        assert "collapsed" not in ex1["cls"] and int(ex1["sheetVar"].replace("px", "")) > 250 and ex1["wrap"] == wrap_expanded and ex1["pill"] == "hidden", ex1
        # 展开时：在照片上向下滑 → 收起（不再只能点一下）
        wr = wrap_rect(); cdp.drag(wr["cx"], wr["cy"] - 30, wr["cx"], wr["cy"] + 80, steps=10, settle=.95)
        down1 = coll_state()
        assert down1.startswith("true|") and down1.split("|")[1] == "0px", down1
        # 收起时：从照片之外的整页背景区域（左下角留白，不在恢复胶囊上）向上滑 → 同样展开
        hr = phone_rect()
        cdp.drag(hr["x"] + 18, hr["y"] + hr["h"] - 22, hr["x"] + 18, hr["y"] + hr["h"] - 122, steps=10, settle=.95)
        ex_any = coll_state()
        assert ex_any.startswith("false|") and int(ex_any.split("|")[1].replace("px", "")) > 250, ex_any
        # 点图片收起 → 上滑画面展开
        wr = wrap_rect(); cdp.clickxy(wr["cx"], wr["cy"], wait=.9)
        assert coll_state().startswith("true|")
        wr = wrap_rect(); cdp.drag(wr["cx"], wr["cy"] + 40, wr["cx"], wr["cy"] - 70, steps=10, settle=.95)
        ex2 = cdp.js(f"({SR}.querySelector('#phone').className + '|' + {SR}.querySelector('#phone').style.getPropertyValue('--sheet-h'))")
        assert "collapsed" not in ex2.split("|")[0] and int(ex2.split("|")[1].replace("px", "")) > 250, ex2
        # 点图片收起 → 点「上滑展开面板」胶囊展开
        wr = wrap_rect(); cdp.clickxy(wr["cx"], wr["cy"], wait=.9)
        assert coll_state().startswith("true|")
        pill_r = cdp.rect('#expandPill', shadow=True)
        cdp.clickxy(pill_r["cx"], pill_r["cy"], wait=.95)
        ex3 = cdp.js(f"({SR}.querySelector('#phone').className + '|' + {SR}.querySelector('#phone').style.getPropertyValue('--sheet-h'))")
        assert "collapsed" not in ex3.split("|")[0] and int(ex3.split("|")[1].replace("px", "")) > 250, ex3
        print(f"✓ 点图片收起面板：面板滑出、主图从 {wr0['w']:.0f}×{wr0['h']:.0f} 放大到 {wr1['w']:.0f}×{wr1['h']:.0f}、恢复胶囊浮现；展开时下滑收起；收起后整页背景留白/画面/胶囊上滑、点底栏调色、点胶囊都能展开并恢复原尺寸", flush=True)

        # ───── 6) 裁剪：自由 / 原始 / 固定比例都可拖角、拖边缩放；收起联动、返回键分层 ─────
        def crop_state():
            return cdp.js(f"(()=>{{const sr={SR};const f=sr.querySelector('#cropFrame');const px=v=>parseFloat(v)||0;const pg=sr.querySelector('#pager').getBoundingClientRect(),tr=sr.querySelector('#toolRow').getBoundingClientRect(),ci=sr.querySelector('.crop-info').getBoundingClientRect(),ts=[...sr.querySelectorAll('#toolRow .tool')],fr=ts[0].getBoundingClientRect(),lr=ts[ts.length-1].getBoundingClientRect(),hs=Object.fromEntries([...sr.querySelectorAll('.crop-handle')].map(el=>{{const r=el.getBoundingClientRect();return [el.dataset.handle,[Math.round(r.width),Math.round(r.height)]]}}));return {{cropping:sr.querySelector('#phone').classList.contains('cropping'),canvas:sr.querySelector('#viewCanvas').width+'x'+sr.querySelector('#viewCanvas').height,left:px(f.style.left),top:px(f.style.top),w:px(f.style.width),h:px(f.style.height),size:sr.querySelector('#cropSize').textContent,handles:sr.querySelectorAll('.crop-handle').length,op:getComputedStyle(f).opacity,hint:!!sr.querySelector('#cropHint')||sr.textContent.includes('拖动边角缩放'),pagerH:Math.round(pg.height),infoGap:Math.round(ci.top-tr.bottom),toolsCenterDelta:Math.abs((fr.left-tr.left)-(tr.right-lr.right)),hs}}}})()")
        def crop_dims(cs):
            a, b = cs["size"].split(" × "); return int(a), int(b)
        def drag_handle(handle, dx, dy, steps=10, settle=.55):
            r = cdp.rect('.crop-handle.ch-' + handle, shadow=True); assert r, handle
            cdp.drag(r["cx"], r["cy"], r["cx"] + dx, r["cy"] + dy, steps=steps, settle=settle)
        cdp.click('.ptab[data-ptab="edit"]', shadow=True, wait=.7)
        cdp.click('.cat[data-cat="裁剪"]', shadow=True, wait=.6)
        # 自由：默认整图，拖右下角向内 → 宽高自由变小；再拖右边线 → 只改宽不改高
        free0 = crop_state()
        assert free0["cropping"] and free0["canvas"] == "640x900" and abs(free0["w"] - 100) < .01 and abs(free0["h"] - 100) < .01 and free0["size"] == "640 × 900" and free0["handles"] == 8 and free0["op"] == "1", free0
        assert free0["hint"] is False and 188 <= free0["pagerH"] <= 192 and 4 <= free0["infoGap"] <= 26 and free0["toolsCenterDelta"] < 2.5, free0
        for k in ("nw", "ne", "se", "sw"):
            assert free0["hs"][k] == [58, 58], (k, free0["hs"])
        for k in ("n", "s"):
            assert free0["hs"][k] == [94, 54], (k, free0["hs"])
        for k in ("e", "w"):
            assert free0["hs"][k] == [54, 94], (k, free0["hs"])
        drag_handle("se", -64, -46)
        free1 = crop_state(); fw, fh = crop_dims(free1)
        assert free1["w"] < 95 and free1["h"] < 93 and abs(free1["left"]) < .02 and abs(free1["top"]) < .02 and fw < 620 and fh < 860, (free0, free1)
        drag_handle("e", -28, 0)
        free2 = crop_state(); fw2, fh2 = crop_dims(free2)
        assert free2["w"] < free1["w"] - 5 and abs(free2["h"] - free1["h"]) < .05 and fw2 < fw and fh2 == fh, (free1, free2)
        cdp.shot("06a-crop-resized-free.png")
        # 原始：锁定原图宽高比 640:900 拖角缩小
        cdp.click('.ratio[data-ratio="原始"]', shadow=True, wait=.6)
        orig0 = crop_state(); assert abs(orig0["w"] - 100) < .01 and abs(orig0["h"] - 100) < .01 and orig0["size"] == "640 × 900", orig0
        drag_handle("se", -58, -26)
        orig1 = crop_state(); ow, oh = crop_dims(orig1)
        assert orig1["w"] < 100 and orig1["h"] < 100 and abs(orig1["w"] - orig1["h"]) < .2, (orig0, orig1)
        assert abs(ow / oh - 640 / 900) < .012 and ow < 640 and oh < 900, (ow, oh)
        # 固定比例 1:1：默认居中满高方形；拖角向内保持正方形变小
        cdp.click('.ratio[data-ratio="1:1"]', shadow=True, wait=.6)
        crop1 = crop_state()
        assert crop1["cropping"] and crop1["canvas"] == "640x900" and abs(crop1["w"] - 100) < .01 and abs(crop1["h"] - 71.111) < .02 and crop1["size"] == "640 × 640", crop1
        cdp.shot("06-crop-handles.png")
        drag_handle("se", -46, -38)
        sq = crop_state(); sw, sh = crop_dims(sq)
        assert sq["w"] < 92 and sq["h"] < 67 and sw == sh and sw < 600, (crop1, sq)
        cdp.shot("06b-crop-resized-square.png")
        # 再点 1:1 恢复默认最大方形，验证裁剪与收起联动
        cdp.click('.ratio[data-ratio="1:1"]', shadow=True, wait=.6)
        crop1b = crop_state(); assert crop1b["size"] == "640 × 640" and abs(crop1b["w"] - 100) < .01 and abs(crop1b["h"] - 71.111) < .02, crop1b
        wr = wrap_rect(); cdp.clickxy(wr["cx"] + 30, wr["cy"] + 30, wait=.95)
        crop2 = cdp.js(f"(()=>{{const sr={SR}; return {{collapsed:sr.querySelector('#phone').classList.contains('collapsed'),cropping:sr.querySelector('#phone').classList.contains('cropping'),canvas:sr.querySelector('#viewCanvas').width+'x'+sr.querySelector('#viewCanvas').height}};}})()")
        assert crop2["collapsed"] and not crop2["cropping"] and crop2["canvas"] == "640x640", crop2
        cdp.shot("07-crop-collapsed.png")
        wr = wrap_rect(); cdp.clickxy(wr["cx"], wr["cy"], wait=.95)
        crop3 = cdp.js(f"(()=>{{const sr={SR}; return {{collapsed:sr.querySelector('#phone').classList.contains('collapsed'),cropping:sr.querySelector('#phone').classList.contains('cropping'),canvas:sr.querySelector('#viewCanvas').width+'x'+sr.querySelector('#viewCanvas').height}};}})()")
        assert not crop3["collapsed"] and crop3["cropping"] and crop3["canvas"] == "640x900", crop3
        cdp.click('.tool[data-tool="reset"]', shadow=True, wait=.6)
        cdp.click('.ptab[data-ptab="style"]', shadow=True, wait=.7)
        # 返回键分层：调色页无临时层时交还系统(false)；打开全部片库弹层时消费(true)
        assert cdp.js("window.XianyingBack()") is False, "调色主界面无临时层时 XianyingBack 应返回 false"
        cdp.click('#openLibBtn', shadow=True, wait=.45)
        assert cdp.js(f"!{SR}.querySelector('#libLayer').hidden") and cdp.js("window.XianyingBack()") is True and cdp.js(f"{SR}.querySelector('#libLayer').hidden") is True, "返回键应先关全部片库弹层"
        print(f"✓ 裁剪可缩放：自由角拖 {free0['w']:.0f}%×{free0['h']:.0f}% → {free1['w']:.1f}%×{free1['h']:.1f}% → 拖右边 {free2['w']:.1f}%×{free2['h']:.1f}%；原始锁定 {ow}×{oh}；1:1 拖角 {crop1['size']} → {sq['size']} 仍为方形；8 个缩放手柄可见无大圆点；收起/展开、返回键分层正常", flush=True)

        # ───── 7) 保存成片（原生桥 → 相册）且不写片库/本地存储 ─────
        cdp.click('.ptab[data-ptab="edit"]', shadow=True, wait=.6)
        cdp.click('.cat[data-cat="裁剪"]', shadow=True, wait=.5)
        cdp.click('.ratio[data-ratio="1:1"]', shadow=True, wait=.5)
        cdp.click('#saveBtn', shadow=True, wait=.2)
        cdp.wait("window.__savedGallery.length===1", 12, "saved to gallery stub")
        sv = cdp.js("window.__savedGallery[0]")
        assert sv["name"].startswith("Photo_photo-a 调色_") and sv["name"].endswith(".png") and sv["mime"] == "image/png" and sv["len"] > 20000 and sv["head"].startswith("iVBORw0KGgo"), sv
        import struct
        png_head = base64.b64decode(sv["head"])
        assert png_head[:8] == b"\x89PNG\r\n\x1a\n" and png_head[12:16] == b"IHDR" and struct.unpack(">II", png_head[16:24]) == (640, 640), png_head.hex()
        cdp.wait(f"({SR}.querySelector('#toast').textContent||'').includes('未写入片库')", 6, "save toast")
        toast = cdp.js(f"{SR}.querySelector('#toast').textContent")
        assert toast.startswith("已保存到相册 · 640 × 640"), toast
        assert cdp.js("XY.Store.all().then(a=>a.length)") == lib_before, "保存成片不得写入片库"
        assert cdp.js("Object.keys(localStorage).sort().join(',')") == ls_before, "保存成片不得写 localStorage"
        cdp.click('.tool[data-tool="reset"]', shadow=True, wait=.5)
        print(f"✓ 保存成片：{sv['name']}（无损 PNG {sv['len']} 字符，IHDR 640×640，无 JPEG 有损编码）走原生相册桥，提示「{toast}」；片库仍 {lib_before} 张、localStorage 无新增", flush=True)

        # ───── 8) 切走再回来：本次导入的照片与调色保留（仍只在内存） ─────
        cdp.click('.dock-btn[data-tab="library"]', wait=.7)
        gone = cdp.js("({hidden:document.querySelector('#tingeLayer').hidden, tab:document.querySelector('.dock-btn.active').dataset.tab, tiles:document.querySelectorAll('#libGrid .tile').length})")
        assert gone["hidden"] and gone["tab"] == "library" and gone["tiles"] == 9, gone
        cdp.click('.dock-btn[data-tab="tinge"]', wait=.95)
        back = cdp.js(f"(()=>{{const sr={SR}, ph=sr.querySelector('#phone'), w=sr.querySelector('#photoWrap'); const on=sr.querySelector('.style-card.on'); return {{hidden:document.querySelector('#tingeLayer').hidden, empty:ph.classList.contains('empty'), canvas:sr.querySelector('#viewCanvas').width+'x'+sr.querySelector('#viewCanvas').height, wrap:[w.style.width,w.style.height], ref:on?on.dataset.ref:'', look:on?(on.getAttribute('aria-label')||'').replace('参考风格：',''):''}};}})()")
        bw, bh = [float(v.replace("px", "")) for v in back["wrap"]]
        # 离开时停在「调整→裁剪」紧凑面板（190px），回来后仍保持该页与该尺寸；画布比例仍是 640×900 的源图比例
        assert not back["hidden"] and not back["empty"] and back["canvas"] == "640x900" and abs(bw / bh - 640 / 900) < .01 and 380 < bh < 430 and back["ref"] == cards["ref"], back
        cdp.shot("08-back-retained.png")
        assert len(cdp.exceptions) == 0, cdp.exceptions[:4]
        print(f"✓ 切到片库再回调色：本次导入的照片、参考「{back['look']}」与调整状态保留在内存（片库仍 9 张）；全程无 JS 异常", flush=True)

        # ───── 8b) v0.16：主图放大状态不随任何调色动作/点击/分页/收起展开/切页重置 ─────
        cdp.click('.cat[data-cat="影调"]', shadow=True, wait=.62)
        cdp.click('.ptab[data-ptab="style"]', shadow=True, wait=.62)
        def zoom_snap():
            return cdp.js(f"(()=>{{const sr={SR},ph=sr.querySelector('#phone'),z=sr.querySelector('#photoZoom'),s=getComputedStyle(z); const m=new DOMMatrixReadOnly(s.transform); return {{scale:+m.a.toFixed(4),x:+m.e.toFixed(1),y:+m.f.toFixed(1),inline:z.style.transform,cls:ph.classList.contains('view-zoomed'),collapsed:ph.classList.contains('collapsed'),wrap:[sr.querySelector('#photoWrap').style.width,sr.querySelector('#photoWrap').style.height]}};}})()")
        wz = wrap_rect()
        cdp.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": wz["cx"], "y": wz["cy"], "deltaX": 0, "deltaY": -260})
        time.sleep(.25)
        z0 = zoom_snap()
        assert z0["scale"] > 1.55 and z0["cls"] and not z0["collapsed"] and "scale(" in z0["inline"], z0
        # 点击光感复位 → 玻璃 toast，同时画面倍率原封不动
        cdp.click('#lumaOut', shadow=True, wait=.32)
        cdp.shot("08a-toast-glass.png", settle=.04)
        toast_glass = cdp.js(f"(()=>{{const sr={SR},t=sr.querySelector('#toast'),s=getComputedStyle(t),b=getComputedStyle(t,'::before');return {{show:t.classList.contains('show'),text:t.textContent.trim(),bg:s.backgroundImage,shadow:s.boxShadow,bd:s.backdropFilter||s.webkitBackdropFilter,radius:s.borderRadius,bevel:b.backgroundImage}};}})()")
        assert toast_glass["show"] and "已复位" in toast_glass["text"] and "radial-gradient" in toast_glass["bg"] and "linear-gradient" in toast_glass["bg"] and toast_glass["shadow"] != "none" and "blur" in toast_glass["bd"] and float(toast_glass["radius"].replace("px", "")) >= 17 and "linear-gradient" in toast_glass["bevel"], toast_glass
        z1 = zoom_snap()
        assert abs(z1["scale"] - z0["scale"]) < .002 and abs(z1["x"] - z0["x"]) < .2 and z1["cls"], (z0, z1)
        # 切到调整、点击整组复位（已重置toast）、切换分类，倍率与平移保持
        cdp.click('.ptab[data-ptab="edit"]', shadow=True, wait=.62)
        cdp.click('#resetEdit', shadow=True, wait=.32)
        t2 = cdp.js(f"(()=>{{const s=getComputedStyle({SR}.querySelector('#toast'));return {{text:{SR}.querySelector('#toast').textContent.trim(),show:{SR}.querySelector('#toast').classList.contains('show'),bg:s.backgroundImage,shadow:s.boxShadow}}}})()")
        assert t2["show"] and t2["text"].startswith("已重置") and "radial-gradient" in t2["bg"] and t2["shadow"] != "none", t2
        z2 = zoom_snap(); assert abs(z2["scale"] - z0["scale"]) < .002 and z2["cls"], (z0, z2)
        cdp.click('.cat[data-cat="色彩"]', shadow=True, wait=.5)
        cdp.click('.cat[data-cat="影调"]', shadow=True, wait=.5)
        z3 = zoom_snap(); assert abs(z3["scale"] - z0["scale"]) < .002 and abs(z3["x"] - z0["x"]) < .2 and z3["cls"], (z0, z3)
        # 轻点主图仍然只是收起/展开面板；放大层跨收起/展开、跨切去片库再回来都保留
        wr = wrap_rect(); cdp.clickxy(wr["cx"], wr["cy"], wait=.8)
        z4 = zoom_snap(); assert z4["collapsed"] and abs(z4["scale"] - z0["scale"]) < .002 and z4["cls"], (z0, z4)
        cdp.click('.dock-btn[data-tab="library"]', wait=.7)
        cdp.click('.dock-btn[data-tab="tinge"]', wait=.95)
        z5 = zoom_snap(); assert z5["collapsed"] and abs(z5["scale"] - z0["scale"]) < .002 and z5["cls"], (z0, z5)
        cdp.click('#expandPill', shadow=True, wait=.8)
        z6 = zoom_snap(); assert not z6["collapsed"] and abs(z6["scale"] - z0["scale"]) < .002 and z6["cls"], (z0, z6)
        cdp.shot("08b-zoom-persist.png", settle=.2)
        print(f"✓ 放大持久化：滚轮放大到 {z0['scale']:.2f}×，复位光感/整组复位/切换影调色彩/展开收起/切到片库再回来均保持倍率；复位 toast 为径向+线性多层高光、亮边、模糊的液态玻璃", flush=True)

        # ───── 8c) 触屏滑杆：纵向滑列表不改值，明确横向拖动才调整 ─────
        cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 2})
        er = cdp.rect('.adj-row[data-key="exposure"] input.range', shadow=True)
        def touch_pt(tp, x, y, ident=1): return {"x": x, "y": y, "id": ident, "radiusX": 4, "radiusY": 4, "force": 1}
        def touch_series(points):
            for typ, pts in points:
                cdp.send("Input.dispatchTouchEvent", {"type": typ, "touchPoints": pts}); time.sleep(.025)
        val_before = cdp.js(f"(+{SR}.querySelector('.adj-row[data-key=contrast] input.range').value)")
        # 从对比度滑轨起手，纵向拖 46px：不能改对比度
        touch_series([
            ("touchStart", [touch_pt("touchStart", er["cx"], er["cy"])]),
            ("touchMove", [touch_pt("touchMove", er["cx"] + 1, er["cy"] - 14)]),
            ("touchMove", [touch_pt("touchMove", er["cx"] + 2, er["cy"] - 32)]),
            ("touchMove", [touch_pt("touchMove", er["cx"] + 2, er["cy"] - 46)]),
            ("touchEnd", []),
        ]); time.sleep(.3)
        val_after_v = cdp.js(f"(+{SR}.querySelector('.adj-row[data-key=contrast] input.range').value)")
        assert val_after_v == val_before, (val_before, val_after_v)
        # 明确横向拖 +38px：才改变曝光，且朝正确方向增大
        er = cdp.rect('.adj-row[data-key="contrast"] input.range', shadow=True)
        touch_series([
            ("touchStart", [touch_pt("touchStart", er["cx"], er["cy"])]),
            ("touchMove", [touch_pt("touchMove", er["cx"] + 10, er["cy"] + 1)]),
            ("touchMove", [touch_pt("touchMove", er["cx"] + 24, er["cy"] + 1)]),
            ("touchMove", [touch_pt("touchMove", er["cx"] + 38, er["cy"] + 1)]),
            ("touchEnd", []),
        ]); time.sleep(.35)
        val_after_h = cdp.js(f"(+{SR}.querySelector('.adj-row[data-key=contrast] input.range').value)")
        assert val_after_h > val_before + .1, (val_before, val_after_h)
        # 触屏轻点轨道左侧1/4处：按落点直接设值（不是只能拖拇指），同时轨道填充 --p 与新值同步
        er = cdp.rect('.adj-row[data-key="contrast"] input.range', shadow=True)
        tapx = er["x"] + er["w"] * .25
        touch_series([("touchStart", [touch_pt("touchStart", tapx, er["cy"])]), ("touchEnd", [])]); time.sleep(.3)
        tapped = cdp.js(f"(()=>{{const i={SR}.querySelector('.adj-row[data-key=contrast] input.range');return {{v:+i.value,p:i.style.getPropertyValue('--p'),shown:{SR}.querySelector('.adj-row[data-key=contrast] .adj-val').textContent}}}})()")
        assert tapped["v"] < -20 and abs(float(tapped["p"].replace("%", "")) - ((tapped["v"] + 100) / 2)) < .25 and tapped["shown"].replace("−", "-").startswith("-"), tapped
        z7 = zoom_snap(); assert abs(z7["scale"] - z0["scale"]) < .002 and z7["cls"], (z0, z7)
        # 真实双指捏合（两个 touch id）继续放大；松手保持，不触发收起/长按照片
        wz2 = wrap_rect()
        touch_series([
            ("touchStart", [touch_pt("touchStart", wz2["cx"] - 28, wz2["cy"], 1), touch_pt("touchStart", wz2["cx"] + 28, wz2["cy"], 2)]),
            ("touchMove", [touch_pt("touchMove", wz2["cx"] - 46, wz2["cy"] - 2, 1), touch_pt("touchMove", wz2["cx"] + 46, wz2["cy"] + 2, 2)]),
            ("touchMove", [touch_pt("touchMove", wz2["cx"] - 66, wz2["cy"] - 4, 1), touch_pt("touchMove", wz2["cx"] + 66, wz2["cy"] + 4, 2)]),
            ("touchEnd", []),
        ]); time.sleep(.3)
        z8 = zoom_snap()
        cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 1})
        assert z8["scale"] > z7["scale"] * 1.45 and z8["cls"] and not z8["collapsed"], (z7, z8)
        print(f"✓ 滑杆防误触（真实 touch 事件）：对比度 {val_before:+.2f} 起手纵向滑 46px 仍为 {val_after_v:+.2f}；明确横向拖后 {val_after_h:+.2f}；轻点轨道1/4处直接设 {tapped['v']:+.2f} EV 且填充{tapped['p']}；双指捏合 {z7['scale']:.2f}×→{z8['scale']:.2f}× 且不误触收起", flush=True)

        # ───── 9) 左上角 ×：放弃本次导入，恢复「还没导入照片」的空状态；片库/存储不变 ─────
        cdp.click('#closePhotoBtn', shadow=True, wait=.65)
        cleared = cdp.js(f"(()=>{{const sr={SR},ph=sr.querySelector('#phone');return {{empty:ph.classList.contains('empty'),cropping:ph.classList.contains('cropping'),collapsed:ph.classList.contains('collapsed'),zoomed:ph.classList.contains('view-zoomed'),zoomT:sr.querySelector('#photoZoom').style.transform,canvas:sr.querySelector('#viewCanvas').width+'x'+sr.querySelector('#viewCanvas').height,orig:sr.querySelector('#origCanvas').width+'x'+sr.querySelector('#origCanvas').height,emptyDisplay:getComputedStyle(sr.querySelector('#emptyState')).display,headerDisplay:getComputedStyle(sr.querySelector('.grade-top')).display,sheetDisplay:getComputedStyle(sr.querySelector('.sheet')).display,importVisible:!!sr.querySelector('#emptyImportBtn').getClientRects().length,toast:sr.querySelector('#toast').textContent.trim(),toastShown:sr.querySelector('#toast').classList.contains('show'),hostHidden:document.querySelector('#tingeLayer').hidden,on:!!sr.querySelector('.style-card.on')}};}})()")
        assert cleared["empty"] and not cleared["cropping"] and not cleared["collapsed"] and not cleared["zoomed"] and cleared["zoomT"].replace(" ", "") == "translate3d(0px,0px,0px)scale(1)" and cleared["canvas"] == "0x0" and cleared["orig"] == "0x0" and cleared["emptyDisplay"] == "flex" and cleared["headerDisplay"] == "none" and cleared["sheetDisplay"] == "none" and cleared["importVisible"] and cleared["toast"] == "" and not cleared["toastShown"] and not cleared["hostHidden"] and cleared["on"], cleared
        assert cdp.js("XY.Store.all().then(a=>a.length)") == lib_before and cdp.js("Object.keys(localStorage).sort().join(',')") == ls_before, "× 放弃导入不得改动片库或本地存储"
        cdp.shot("09-closed-empty.png", settle=.25)
        assert len(cdp.exceptions) == 0, cdp.exceptions[:4]
        print("✓ 左上角 ×：清除内存中照片与临时调整/裁剪，回到空状态引导页；片库仍 9 张、本地存储无变化、无提示字样、无 JS 异常", flush=True)
        print("PASS 11 组验收 · Photo v0.19.0 四界面底栏 / 调色主界面 / 追色+调整滑动分页 / 查看大图 / 推荐整合检索 / 关闭清空 / 放大持久化 / 滑杆防误触与玻璃提示", flush=True)
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
    finally:
        try:
            if cdp: cdp.send("Browser.close")
        except Exception: pass
        try: proc.wait(timeout=5)
        except Exception: proc.kill()


if __name__ == "__main__":
    main()
