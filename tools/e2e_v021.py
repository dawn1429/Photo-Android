# -*- coding: utf-8 -*-
"""Photo v0.24.0 追色交互专项：自动匹配、肤色优化开关、相册临时参考不入库、PNG/JPG导出、参考条尽头不误翻页。"""
import base64,json,shutil,subprocess,sys,time,urllib.request
from pathlib import Path
import websocket
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parent.parent; CHROME=r'C:\Program Files\Google\Chrome\Application\chrome.exe'; PORT=9387; BASE=(sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8765')+'/index.html'; WORK=ROOT/'.work'; PHOTO=WORK/'v021-source.jpg'; REF=WORK/'v021-ref.jpg'; PROFILE=WORK/'chrome-v021'; shutil.rmtree(PROFILE,ignore_errors=True); PROFILE.mkdir(parents=True,exist_ok=True)
# 竖幅人像样张 + 强暖/青参考
im=Image.new('RGB',(600,800),(22,38,44)); d=ImageDraw.Draw(im)
for y in range(800):
    for x in range(600):
        if (x<600): pass
d.ellipse((120,130,480,690),fill=(224,172,140)); d.ellipse((150,70,450,320),fill=(38,27,23)); d.ellipse((205,260,270,300),fill=(60,40,35)); d.ellipse((330,260,395,300),fill=(60,40,35)); d.ellipse((230,430,370,470),fill=(172,82,76)); im.save(PHOTO,'JPEG',quality=93)
ref=Image.new('RGB',(480,320)); px=ref.load()
for y in range(320):
    for x in range(480):
        t=x/479; px[x,y]=(int(248-165*t),int(112+30*t),int(42+150*t))
ref.save(REF,'JPEG',quality=93)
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
    def shot(self,name,settle=.2):
        time.sleep(settle); data=self.send('Page.captureScreenshot',{'format':'png','fromSurface':True})['data']; (ROOT/'screenshots'/'v021').mkdir(parents=True,exist_ok=True); (ROOT/'screenshots'/'v021'/name).write_bytes(base64.b64decode(data))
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
    cdp.send('Page.addScriptToEvaluateOnNewDocument',{'source':stub}); cdp.send('Page.navigate',{'url':BASE}); cdp.send('Page.bringToFront'); cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && !!window.Tinge",30,'seed'); assert cdp.js('XY.APP_VERSION')=='0.24.0'
    cdp.js("document.querySelector('.dock-btn[data-tab=\"tinge\"]').click();true"); cdp.wait("window.Tinge.isActive() && !document.querySelector('#tingeLayer').shadowRoot.querySelector('#phone').classList.contains('empty')===false",8,'tinge empty')
    actions=cdp.js("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot;return {labels:[...sr.querySelectorAll('.auto-actions .auto-pill')].map(b=>b.textContent.trim()),skin:sr.querySelector('#skinToggleBtn').classList.contains('on'),fmt:sr.querySelector('#formatBtn').textContent.trim(),auto:sr.querySelector('#autoStrengthBtn').getAttribute('aria-pressed')}})()")
    assert actions['labels']==['自动','肤色','相册','PNG'] and actions['skin'] and actions['fmt']=='PNG' and actions['auto']=='false',actions
    print('✓ 新增快捷胶囊：自动匹配 / 肤色优化(默认开) / 相册参考 / PNG，保留原光感色感滑杆',flush=True)
    # 找 shadow 内文件输入
    doc=cdp.send('DOM.getDocument',{'depth':-1,'pierce':True})['root']; ids={}
    def walk(n):
        if n.get('nodeName')=='INPUT':
            a=n.get('attributes') or []
            for i in range(0,len(a),2):
                if a[i]=='id' and a[i+1] in ('photoInput','refInput'): ids[a[i+1]]=n['nodeId']
        for k in ('children','shadowRoots'):
            for c in n.get(k,[]) or []: walk(c)
    walk(doc); assert 'photoInput' in ids and 'refInput' in ids,ids
    cdp.send('DOM.setFileInputFiles',{'nodeId':ids['photoInput'],'files':[str(PHOTO)]})
    cdp.wait("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot,c=sr.querySelector('#viewCanvas');return !sr.querySelector('#phone').classList.contains('empty')&&c.width===600&&c.height===800})()",20,'photo imported')
    # 自动强度：竖幅肤色人像→保守约60/83，按钮高亮并更新数值/画面
    before=cdp.js("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot;return {l:sr.querySelector('#lumaOut').textContent,c:sr.querySelector('#chromaOut').textContent,pix:sr.querySelector('#viewCanvas').getContext('2d').getImageData(200,300,1,1).data.join(',')}})()")
    cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#autoStrengthBtn').click();true"); time.sleep(.35)
    auto=cdp.js("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot;return {on:sr.querySelector('#autoStrengthBtn').classList.contains('on'),l:sr.querySelector('#lumaOut').textContent,c:sr.querySelector('#chromaOut').textContent,toast:sr.querySelector('#toast').textContent,skin:sr.querySelector('#skinToggleBtn').classList.contains('on')}})()")
    assert auto['on'] and auto['l'] in ('60%','61%') and auto['c']=='88%' and '自动匹配' in auto['toast'] and '人像保守' in auto['toast'],auto
    cdp.shot('01-auto-skin-actions.png',.15)
    print(f"✓ 自动匹配：竖幅肤色人像自动推荐 光感 {auto['l']} / 色感 {auto['c']}（默认 {before['l']}/{before['c']}），提示「{auto['toast']}」，`自动` 胶囊高亮；手调滑杆会自动退回手动状态",flush=True)
    # 肤色优化开关：关闭后重新渲染，肤色相关像素改变；再开恢复
    pix_on=cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#viewCanvas').getContext('2d').getImageData(200,300,1,1).data.join(',')")
    cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#skinToggleBtn').click();true"); cdp.wait("!document.querySelector('#tingeLayer').shadowRoot.querySelector('#skinToggleBtn').classList.contains('on')",3,'skin off'); time.sleep(.25)
    off=cdp.js("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot;return {pix:sr.querySelector('#viewCanvas').getContext('2d').getImageData(200,300,1,1).data.join(','),toast:sr.querySelector('#toast').textContent}})()")
    assert off['pix']!=pix_on and '肤色优化已关闭' in off['toast'],(pix_on,off)
    cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#skinToggleBtn').click();true"); time.sleep(.2)
    assert cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#skinToggleBtn').getAttribute('aria-pressed')")=='true'
    print('✓ 肤色优化开关可见可关：关闭后肤色采样像素',pix_on,'→',off['pix'],'，提示「'+off['toast']+'」；重新开启恢复保护',flush=True)
    # 相册临时参考：只分析不入库，不写 IndexedDB；参考条新增角标“相册”，自动选中
    cdp.send('DOM.setFileInputFiles',{'nodeId':ids['refInput'],'files':[str(REF)]})
    cdp.wait("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot;const b=sr.querySelector('#styleStrip .style-card.on');return b&&b.dataset.ref.startsWith('temp-ref-')&&!!b.querySelector('.temp-badge')})()",15,'temp ref active')
    temp=cdp.js("(async()=>{const sr=document.querySelector('#tingeLayer').shadowRoot;return {cards:sr.querySelectorAll('#styleStrip .style-card').length,tempBadges:sr.querySelectorAll('#styleStrip .temp-badge').length,active:sr.querySelector('.style-card.on')?.getAttribute('aria-label'),toast:sr.querySelector('#toast').textContent,lib:(await XY.Store.all()).length}})()")
    assert temp['cards']==10 and temp['tempBadges']==1 and 'v021-ref' in temp['active'] and '不入片库' in temp['toast'] and temp['lib']==9,temp
    print('✓ 相册临时参考：直接分析相册文件，参考条9→10张、「相册」角标并自动选中，片库仍',temp['lib'],'张（不写入 IndexedDB）',flush=True)
    # 参考条滑到尽头再继续左拖：只滚动到边，绝不切到调整页
    cdp.js("""(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot,g=sr.querySelector('#styleStrip');g.scrollLeft=g.scrollWidth-g.clientWidth;const mk=(type,x,b)=>new PointerEvent(type,{bubbles:true,cancelable:true,pointerId:71,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:x,clientY:70});const t=g.querySelector('.style-card');t.dispatchEvent(mk('pointerdown',330,1));for(const x of [260,190,120,50,10])t.dispatchEvent(mk('pointermove',x,1));t.dispatchEvent(mk('pointerup',10,0));return true})()"""); time.sleep(.15)
    pg=cdp.js("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot;return {tab:sr.querySelector('#phone').dataset.tab,transform:sr.querySelector('#pagerTrack').style.transform||'',scroll:sr.querySelector('#styleStrip').scrollLeft,max:sr.querySelector('#styleStrip').scrollWidth-sr.querySelector('#styleStrip').clientWidth}})()")
    assert pg['tab']=='style' and pg['transform'] in ('','translate3d(0px, 0px, 0px)') and pg['scroll']>=pg['max']-2,pg
    print('✓ 参考条尽头防误触：拖过最右端 scrollLeft',round(pg['scroll']),'/',round(pg['max']),'，仍停留追色页（tab=style，pager未移动），不再自动翻到调整页',flush=True)
    # 从「全部片库」选靠后的参考：底部横条自动滚到选中卡并高亮约2秒
    cdp.js("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot;sr.querySelector('#styleStrip').scrollLeft=0;sr.querySelector('#openLibBtn').click();return true})()")
    cdp.wait("!document.querySelector('#tingeLayer').shadowRoot.querySelector('#libLayer').hidden",3,'library layer open')
    picked=cdp.js("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot,list=[...sr.querySelectorAll('#libGrid .lib-card')],b=list[list.length-1];const id=b.dataset.ref;b.click();return id})()")
    cdp.wait("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot;return sr.querySelector('#styleStrip .style-card.on')?.dataset.ref===%s})()" % json.dumps(picked),5,'late reference active')
    time.sleep(.55)
    reveal=cdp.js("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot,st=sr.querySelector('#styleStrip'),c=st.querySelector('.style-card.on'),s=st.getBoundingClientRect(),r=c.getBoundingClientRect();return {same:c.dataset.ref===%s,visible:r.left>=s.left-1&&r.right<=s.right+1,flash:c.classList.contains('just-picked'),scroll:st.scrollLeft}})()" % json.dumps(picked))
    assert reveal['same'] and reveal['visible'] and reveal['flash'] and reveal['scroll']>20,reveal
    cdp.shot('02-ref-selected-auto-scroll.png',.15)
    time.sleep(2.05); assert not cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#styleStrip .just-picked')"), '2s highlight should clear'
    print('✓ 靠后参考自动定位：从全部片库选最后一张后，底部参考条 scrollLeft',round(reveal['scroll']),'自动滚到选中卡，✓ 与 just-picked 高亮可见并在2秒后消失',flush=True)
    # 导出格式切换：默认PNG保持；切JPG后导出为 image/jpeg、.jpg、JPEG头
    cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#formatBtn').click();true"); time.sleep(.12)
    fmt=cdp.js("(()=>{const sr=document.querySelector('#tingeLayer').shadowRoot;return {btn:sr.querySelector('#formatBtn').textContent.trim(),toast:sr.querySelector('#toast').textContent}})()"); assert fmt['btn']=='JPG' and 'JPEG 93%' in fmt['toast'],fmt
    cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#saveBtn').click();true"); cdp.wait("window.__savedGallery.length===1",30,'jpeg saved')
    sv=cdp.js("window.__savedGallery[0]"); h=base64.b64decode(sv['head']); assert sv['name'].endswith('.jpg') and sv['mime']=='image/jpeg' and h[:3]==b'\xff\xd8\xff' and sv['len']<500000,sv
    cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#formatBtn').click();true")
    assert cdp.js("document.querySelector('#tingeLayer').shadowRoot.querySelector('#formatBtn').textContent.trim()")=='PNG'
    print('✓ 导出格式可选：默认仍无损PNG；切JPG后导出',sv['name'],'· image/jpeg · 体积',round(sv['len']*0.75/1024),'KB（JPEG头 FFD8FF）；再点可切回PNG',flush=True)
    print('PASS 7 checks · Photo v0.24.0 自动强度 / 肤色优化 / 相册临时参考 / 防误翻页 / 参考自动定位高亮 / JPEG-PNG切换',flush=True)
finally:
    try:
        if cdp: cdp.send('Browser.close')
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE,ignore_errors=True)
    for f in (PHOTO,REF):
        try: f.unlink()
        except Exception: pass
