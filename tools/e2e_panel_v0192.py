# -*- coding: utf-8 -*-
"""Photo v0.20.0 详情/批注面板专项：上下滑动、下滑关闭、安卓顺滑动画。"""
import json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
import websocket
ROOT=Path(__file__).resolve().parent.parent; CHROME=r'C:\Program Files\Google\Chrome\Application\chrome.exe'; PORT=9381; BASE=(sys.argv[1] if len(sys.argv)>1 else 'http://127.0.0.1:8765')+'/index.html'; PROFILE=ROOT/'.work'/'chrome-panel-v0192'; shutil.rmtree(PROFILE,ignore_errors=True); PROFILE.mkdir(parents=True,exist_ok=True)
class CDP:
    def __init__(self,url): self.ws=websocket.create_connection(url,timeout=60,suppress_origin=True); self.i=0
    def send(self,m,p=None):
        self.i+=1; mid=self.i; self.ws.send(json.dumps({'id':mid,'method':m,'params':p or {}}))
        while True:
            x=json.loads(self.ws.recv())
            if x.get('id')==mid:
                if 'error' in x: raise RuntimeError(x['error'])
                return x.get('result',{})
    def js(self,e):
        r=self.send('Runtime.evaluate',{'expression':e,'returnByValue':True,'awaitPromise':True})
        if 'exceptionDetails' in r: raise RuntimeError('JS '+json.dumps(r['exceptionDetails'],ensure_ascii=False)[:1000])
        return r.get('result',{}).get('value')
    def wait(self,e,t=12,label=None):
        end=time.time()+t; last=None
        while time.time()<end:
            try:
                last=self.js(e)
                if last:return last
            except Exception as ex: last=str(ex)
            time.sleep(.08)
        raise RuntimeError('wait timeout '+str(label or e)+' last='+repr(last))
proc=subprocess.Popen([CHROME,'--headless=new','--disable-gpu','--hide-scrollbars','--no-first-run','--disable-extensions','--disable-background-networking','--disable-component-update',f'--remote-debugging-port={PORT}','--remote-allow-origins=*',f'--user-data-dir={PROFILE}','--window-size=390,844','--force-device-scale-factor=2','about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); cdp=None

def drag(selector,start_y,steps,pid=77):
    ys=json.dumps(steps)
    r=cdp.js("""(()=>{const t=document.querySelector(%s);if(!t)return false;const mk=(type,y,b)=>new PointerEvent(type,{bubbles:true,cancelable:true,pointerId:%d,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:195,clientY:y});t.dispatchEvent(mk('pointerdown',%s,1));for(const d of %s){t.dispatchEvent(mk('pointermove',%s+d,1));}t.dispatchEvent(mk('pointerup',%s+%s,0));return true})()""" % (json.dumps(selector),pid,start_y,ys,start_y,start_y,steps[-1]))
    assert r, 'missing drag target '+selector
    time.sleep(.12)
try:
    page=None
    for _ in range(130):
        try:
            ps=json.load(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json',timeout=1)); page=next((x for x in ps if x.get('type')=='page'),None)
            if page:break
        except Exception: time.sleep(.2)
    cdp=CDP(page['webSocketDebuggerUrl']); cdp.send('Page.enable'); cdp.send('Runtime.enable'); cdp.send('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':2,'mobile':True,'screenWidth':390,'screenHeight':844}); cdp.send('Emulation.setTouchEmulationEnabled',{'enabled':True,'maxTouchPoints':5})
    cdp.send('Page.addScriptToEvaluateOnNewDocument',{'source':"Object.defineProperty(window,'XianyingAndroid',{configurable:true,value:{getServerInfo:function(){return JSON.stringify({apiBase:'http://192.168.1.126:8765',version:'0.20.0'});},openServerSettings:function(){},getGalleryImageStatus:function(){return JSON.stringify({ok:true,exists:false});},httpGetText:function(){}}});"}); cdp.send('Page.navigate',{'url':BASE}); cdp.send('Page.bringToFront')
    cdp.wait("document.querySelectorAll('#libGrid .tile').length===9 && !document.querySelector('#libGrid .tile.pending')",25,'library'); assert cdp.js('XY.APP_VERSION')=='0.20.0'
    cdp.js("document.querySelector('#libGrid .tile').click();true"); cdp.wait("!!document.getElementById('viewerPhoto') && viewerPhoto.complete",8,'viewer')
    # 打开详情并检查 GPU 动画样式
    cdp.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowUp',bubbles:true}));true"); cdp.wait("!!document.querySelector('.viewer-docked .info-sheet')",5,'info open')
    style=cdp.js("(()=>{const p=document.querySelector('.viewer-docked .viewer-panel'),s=getComputedStyle(p),a=getComputedStyle(document.querySelector('.ambient'));return {anim:s.animationName,dur:s.animationDuration,will:s.willChange,stageAnim:getComputedStyle(document.getElementById('viewerStage')).animationName,ambient:a.animationName,overlay:document.getElementById('app').classList.contains('viewer-panel-open'),transform:s.transform}})()")
    assert style['anim']=='viewerPanelUpSoft' and float(style['dur'].rstrip('s'))<=.31 and style['stageAnim']=='none' and style['ambient']=='none' and style['overlay'], style
    print(f"✓ 详情入场顺滑：面板仅 {style['anim']} {style['dur']}（只做 translate3d），照片不做布局属性逐帧动画，入场时背景呼吸已暂停", flush=True)
    time.sleep(.45)
    # 先向下拖一点（<34）：应回弹保持打开
    drag('.viewer-panel .hist-axis',380,[8,18,26],71); time.sleep(.35)
    keep=cdp.js("(()=>{const p=document.querySelector('.viewer-panel');return p?{transform:p.style.transform,scroll:p.scrollTop,sh:p.scrollHeight,ch:p.clientHeight}:null})()")
    assert keep and keep['transform']=='' and keep['scroll']==0 and keep['sh']>keep['ch'], keep
    # 上滑浏览内容
    drag('.viewer-panel .hist-axis',400,[-20,-55,-95,-135,-155],72); time.sleep(.2)
    up=cdp.js("(()=>{const p=document.querySelector('.viewer-panel');return {scroll:p.scrollTop,max:p.scrollHeight-p.clientHeight,transform:p.style.transform}})()")
    assert up['scroll']>60 and up['transform']=='' and up['scroll']>=up['max']-2, up
    # 滚下去后先下滑回顶（不足/刚好回顶不应立即关闭）
    drag('.viewer-panel .info-card',300,[10,25,45,65,85],73); time.sleep(.2)
    back=cdp.js("(()=>{const p=document.querySelector('.viewer-panel');return p?{scroll:p.scrollTop,exists:!!p}:null})()")
    assert back and back['exists'] and 0 < back['scroll'] < up['max'] and cdp.js("!!document.querySelector('.viewer-docked')"), back
    # 已回顶后，再下滑超过阈值 → 从手指位置滑出关闭
    cdp.js("(()=>{const t=document.querySelector('.viewer-panel');const mk=(type,y,b)=>new PointerEvent(type,{bubbles:true,cancelable:true,pointerId:74,pointerType:'touch',isPrimary:true,button:0,buttons:b,clientX:195,clientY:y});t.dispatchEvent(mk('pointerdown',300,1));t.dispatchEvent(mk('pointermove',320,1));t.dispatchEvent(mk('pointermove',370,1));t.dispatchEvent(mk('pointermove',425,1));window.__pd=document.querySelector('.viewer-docked');window.__mid={transform:window.__pd.style.transform,closing:document.querySelector('#viewerView').classList.contains('panel-closing')};t.dispatchEvent(mk('pointerup',425,0));return true})()")
    mid=cdp.js("window.__mid"); time.sleep(.03)
    closing=cdp.js("(()=>{const r=document.getElementById('viewerView'),d=r.querySelector('.viewer-docked'),p=r.querySelector('.viewer-panel');return {closing:r.classList.contains('panel-closing'),dragClass:r.classList.contains('panel-dragging-close'),transition:d?d.style.transition:'',panelAnim:p?getComputedStyle(p).animationName:''}})()")
    assert mid['closing'] is False and ('translate3d(0px, ' in mid['transform'] or 'translate3d(0, ' in mid['transform']) and 'px' in mid['transform'], mid
    assert closing['closing'] and closing['dragClass'] and 'transform' in closing['transition'] and closing['panelAnim']=='none', closing
    cdp.wait("!document.querySelector('.viewer-docked')",4,'info down closed')
    amb=cdp.js("getComputedStyle(document.querySelector('.ambient')).animationName"); assert amb=='glowBreath', amb
    print(f"✓ 详情上下滑：上滑 scrollTop={up['scroll']}/{up['max']} 浏览底部；下滑先滚动内容不误关（余 scrollTop={back['scroll']}）；回到顶部继续下拉跟手 {mid['transform']} 并关闭，父层从当前位移继续滑出、子面板 CSS 动画已禁用", flush=True)
    # 批注面板：打开→检查动画→下滑关闭
    cdp.js("window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true}));true"); cdp.wait("!!document.querySelector('.viewer-docked .note-sheet')",5,'note open')
    nstyle=cdp.js("(()=>{const p=document.querySelector('.viewer-docked .viewer-panel'),s=getComputedStyle(p);return {anim:s.animationName,dur:s.animationDuration,stageAnim:getComputedStyle(document.getElementById('viewerStage')).animationName,ambient:getComputedStyle(document.querySelector('.ambient')).animationName}})()")
    assert nstyle['anim']=='viewerPanelUpSoft' and nstyle['stageAnim']=='none' and nstyle['ambient']=='none', nstyle
    time.sleep(.45)
    drag('.viewer-docked .note-sheet .sheet-handle',260,[18,44,80,125],75); time.sleep(.08)
    nclose=cdp.js("(()=>{const r=document.getElementById('viewerView'),d=r.querySelector('.viewer-docked'),p=r.querySelector('.viewer-panel');return {closing:r.classList.contains('panel-closing'),dragClass:r.classList.contains('panel-dragging-close'),transition:d?d.style.transition:'',panelAnim:p?getComputedStyle(p).animationName:'',stageAnim:getComputedStyle(document.getElementById('viewerStage')).animationName}})()")
    assert nclose['closing'] and nclose['dragClass'] and 'transform' in nclose['transition'] and nclose['panelAnim']=='none' and nclose['stageAnim']=='none', nclose
    cdp.wait("!document.querySelector('.viewer-docked')",4,'note down closed')
    print("✓ 批注面板：同样使用 viewerPanelUpSoft 位移入场/暂停背景呼吸，从面板任意非按钮区域下拉 125px 即跟手关闭", flush=True)
    print("PASS 4 checks · Photo v0.20.0 详情与批注面板滑动/顺滑动画", flush=True)
finally:
    try:
        if cdp: cdp.send('Browser.close')
    except Exception: pass
    try: proc.wait(timeout=5)
    except Exception: proc.kill()
    shutil.rmtree(PROFILE,ignore_errors=True)
