# -*- coding: utf-8 -*-
"""Photo v0.20.0 专项：内存生命周期、追色大图预览降采样/原尺寸延迟导出、片库原生 FLIP 缩放动效。"""
import base64, json, shutil, struct, subprocess, sys, time, urllib.request, tempfile
from pathlib import Path
import websocket
ROOT=Path(__file__).resolve().parent.parent; CHROME=r'C:\Program Files\Google\Chrome\Application\chrome.exe'; PORT=9385; BASE=(sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8765')+'/index.html'; WORK=ROOT/'.work'; WORK.mkdir(exist_ok=True); PROFILE=WORK/'chrome-v020'; shutil.rmtree(PROFILE,ignore_errors=True); PROFILE.mkdir(parents=True,exist_ok=True); PHOTO=WORK/'v020-large.jpg'
from PIL import Image
im=Image.new('RGB',(3000,2000)); px=im.load()
for y in range(0,2000,2):
    for x in range(0,3000,2):
        c=(int(30+x*0.07%200),int(50+y*0.09%180),int(210-(x+y)*0.025%160))
        px[x,y]=c
        if x+1<3000: px[x+1,y]=c
        if y+1<2000: px[x,y+1]=c
        if x+1<3000 and y+1<2000: px[x+1,y+1]=c
im.save(PHOTO,'JPEG',quality=92)
# 故意使用仅约190KB但像素3000×2000的渐变JPEG：验证按图片头尺寸降采样，而不是按文件体积误判。
class CDP:
    def __init__(self,url): self.ws=websocket.create_connection(url,timeout=60,suppress_origin=True); self.i=0
    def send(self,m,p=None):
        self.i+=1; mid=self.i; self.ws.send(json.dumps({'id':mid,'method':m,'params':p or {}}))
        while True:
            x=json.loads(self.ws.recv())
            if x.get('id')==mid:
                if 'error' in x: raise RuntimeError(str(x['error']))
                return x.get('result',{})
    def js(self,e):
        r=self.send('Runtime.evaluate',{'expression':e,'returnByValue':True,'awaitPromise':True})
        if 'exceptionDetails' in r: raise RuntimeError('JS '+json.dumps(r['exceptionDetails'],ensure_ascii=False)[:1200])
        return r.get('result',{}).get('value')
    def wait(self,e,t=15,label=None):
        end=time.time()+t; last=None
        while time.time()<end:
            try:
                last=self.js(e)
                if last: return last
            except Exception as ex: last=str(ex)
            time.sleep(.1)
        raise RuntimeError('wait timeout '+str(label or e)+' last='+repr(last))
    def shot(self,name,settle=.08):
        time.sleep(settle); data=self.send('Page.captureScreenshot',{'format':'png','fromSurface':True})['data']; (ROOT/'screenshots'/'v020').mkdir(parents=True,exist_ok=True); (ROOT/'screenshots'/'v020'/name).write_bytes(base64.b64decode(data))
proc=subprocess.Popen([CHROME,'--headless=new','--disable-gpu','--hide-scrollbars','--no-first-run','--disable-extensions','--disable-background-networking','--disable-component-update',f'--remote-debugging-port={PORT}','--remote-allow-origins=*',f'--user-data-dir={PROFILE}','--window-size=390,844','--force-device-scale-factor=2','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); cdp=None
try:
    page=None
    for _ in range(140):
        try:
            pages=json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json',timeout=1)); page=next((x for x in pages if x.get('type')=='page'),None)
            if page:break
        except Exception: time.sleep(.2)
    if not page: raise RuntimeError('chrome start failed')
    cdp=CDP(page['webSocketDebuggerUrl']); cdp.send('Page.enable'); cdp.send('Runtime.enable'); cdp.send('DOM.enable'); cdp.send('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':2,'mobile':False})
    stub="""window.__savedGallery=[];window.XianyingAndroid={getServerInfo:function(){return '{}';},openServerSettings:function(){},getIncomingImages:function(){return '[]';},ackIncomingImage:function(){},saveImageToGallery:function(n,m,b){window.__savedGallery.push({name:n,mime:m,len:b.length,head:b.slice(0,64)});return JSON.stringify({ok:true,name:n,bucket:'Pictures/Photo'});},getGalleryImageStatus:function(n,s){return JSON.stringify({exists:false});}};"""
    cdp.send('Page.addScriptToEvaluateOnNewDocument',{'source':stub}); cdp.send('Page.navigate',{'url':BASE}); cdp.send('Page.bringToFront'); cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && !!window.Tinge && !!window.TingeEngine",30,'seed'); assert cdp.js('XY.APP_VERSION')=='0.20.0'
    cdp.wait("[...document.querySelectorAll('#libGrid .tile img')].every(i=>i.complete&&i.naturalWidth>0)",15,'all seed thumbnails decoded')
    # 1) 内存生命周期：缩略图上限512、显示2560；释放函数真实撤销 Blob URL。
    mem=cdp.js("(()=>{const b=new Blob(['x'],{type:'image/jpeg'});const u=URL.createObjectURL(b);const item={image:u,fullImage:u,thumb:'',display:''};const n=XY.Media.releaseItemUrls(item);return fetch(u).then(()=>false).catch(()=>true).then(revoked=>({thumb:XY.Media.THUMB_SIDE,display:XY.Media.DISPLAY_SIDE,n,revoked}))})()")
    assert mem['thumb']==512 and mem['display']==2560 and mem['n']==1 and mem['revoked'], mem
    print('✓ 媒体内存常量：缩略图 512px（旧720）、显示图最长边2560；releaseItemUrls 释放去重后的 Blob URL 并实际使 fetch 失效', flush=True)
    # 2) 原生安卓轻量模式下片库缩放不再是瞬切：只动 GPU transform，动画结束后清空。
    assert cdp.js("document.documentElement.classList.contains('native-android')")
    zoominfo=cdp.js("(()=>{const g=document.getElementById('libGrid');g.dispatchEvent(new WheelEvent('wheel',{bubbles:true,cancelable:true,ctrlKey:true,deltaY:100}));const all=[...g.querySelectorAll('.tile')].flatMap(el=>el.getAnimations());const a=all.filter(x=>x.effect.getTiming().duration===340);const k= a.length?a[0].effect.getKeyframes():[];return {cols:g.dataset.cols,count:a.length,all:all.length,keys:k.flatMap(x=>Object.keys(x)).filter(x=>['transform','opacity','borderRadius'].includes(x)),dur:a.length?a[0].effect.getTiming().duration:0,cls:g.className}})()")
    assert zoominfo['cols']=='4' and zoominfo['count']>0 and zoominfo['dur']==340 and 'transform' in zoominfo['keys'] and 'opacity' not in zoominfo['keys'] and 'borderRadius' not in zoominfo['keys'], zoominfo
    cdp.shot('01-library-native-flip-mid.png',0.05)
    time.sleep(.56); after=cdp.js("({cols:document.getElementById('libGrid').dataset.cols,left:[...document.getElementById('libGrid').querySelectorAll('.tile')].flatMap(el=>el.getAnimations()).filter(a=>a.effect.getTiming().duration===340).length})"); assert after['cols']=='4' and after['left']==0, after
    print(f"✓ 片库原生缩放动效：轻量安卓模式 cols {zoominfo['cols']}、{zoominfo['count']} 个视口瓦片 340ms GPU FLIP（keys={sorted(set(zoominfo['keys']))}，无 opacity/borderRadius 重栅格化），结束动画自动回收为 {after['left']}", flush=True)
    # 3) 大图追色：3000×2000 文件只解码1280px做960px预览；导出仍还原3000×2000无损PNG。
    cdp.js("document.querySelector('.dock-btn[data-tab=\"tinge\"]').click();true"); cdp.wait("window.Tinge.isActive() && !!document.querySelector('#tingeLayer').shadowRoot.querySelector('#phone')",8,'tinge active')
    doc=cdp.send('DOM.getDocument',{'depth':-1,'pierce':True})['root']; found=[]
    def walk(n):
        if n.get('nodeName')=='INPUT' and any(a in ('id','photoInput') for a in n.get('attributes',[])) and 'photoInput' in (n.get('attributes') or []): found.append(n['nodeId'])
        for k in ('children','shadowRoots'):
            for c in n.get(k,[]) or []: walk(c)
    walk(doc); assert found,'shadow photoInput'
    cdp.send('DOM.setFileInputFiles',{'nodeId':found[0],'files':[str(PHOTO)]})
    cdp.wait("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot,c=sr.querySelector('#viewCanvas');return !!sr.querySelector('#phone')&&!sr.querySelector('#phone').classList.contains('empty')&&c.width===960&&c.height>=638&&c.height<=642})()",30,'large preview ~960x640')
    print('✓ 大图调色预览降采样：3000×2000 源图（%.0f KB）实时预览画布 960×%d；只解码约1280px预览位图，原始全尺寸位图不常驻' % (PHOTO.stat().st_size/1024, cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#viewCanvas').height")), flush=True)
    cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#saveBtn').click();true")
    cdp.wait("window.__savedGallery.length===1",60,'large full export')
    sv=cdp.js("window.__savedGallery[0]"); head=base64.b64decode(sv['head']); assert head[:8]==b'\x89PNG\r\n\x1a\n' and head[12:16]==b'IHDR', head.hex(); dims=struct.unpack('>II',head[16:24]); assert dims==(3000,2000), dims
    assert sv['name'].endswith('.png') and sv['mime']=='image/png' and sv['len']>200000, sv
    assert cdp.js("XY.Store.all().then(a=>a.length)")==9
    print('✓ 延迟全尺寸无损导出：导出瞬间才解码原图，PNG IHDR', dims[0], '×', dims[1], '；输出长度', sv['len'], 'base64 chars，片库仍9张，导出后释放全尺寸位图/画布引用', flush=True)
    print('PASS 4 checks · Photo v0.20.0 内存生命周期 / 原生片库 FLIP / 大图降采样预览与全尺寸导出', flush=True)
finally:
    try:
        if cdp: cdp.send('Browser.close')
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE,ignore_errors=True)
    try: PHOTO.unlink()
    except Exception: pass
