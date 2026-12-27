/* Photo v0.23.0 · 宽肤色蒙版 + 中心人脸先验 + 人像负向亮度限制 + 冷参考肤色回拉 */
const fs=require('fs'),vm=require('vm'),assert=require('assert');vm.runInThisContext(fs.readFileSync('js/tinge-engine.js','utf8'));const E=globalThis.TingeEngine;
function image(w,h,fn){const data=new Uint8ClampedArray(w*h*4);for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=(y*w+x)*4,c=fn(x,y,w,h);data[i]=c[0];data[i+1]=c[1];data[i+2]=c[2];data[i+3]=255;}return{data,width:w,height:h};}
function regionMean(mask,w,x0,y0,x1,y1){let s=0,n=0;for(let y=y0;y<y1;y++)for(let x=x0;x<x1;x++){s+=mask[y*w+x];n++;}return s/n;}
// 1) 冷白肤色放宽 + 空间先验：同一冷白肤色，在中心人脸区域应获高权重，角落背景被压到极低。
const pale=[178,170,169];
const centerImg=image(100,100,(x,y)=>{const dx=x-50,dy=y-42;return dx*dx+dy*dy<20*20?pale:[30,35,40];});
const cornerImg=image(100,100,(x,y)=>{const dx=x-5,dy=y-5;return dx*dx+dy*dy<20*20?pale:[30,35,40];});
// 角落patch会被裁掉一部分，直接在中心图把mask移到角落对比纯prior更公平：用相同px分布的全图与mask数组验证prior比值。
const cm=E.skinMask(centerImg.data,100,100), pm=E.analyze(centerImg);
// 把中心patch像素移到角落位置生成同形状图，计算旧位置权重仅用于位置先验对照
let cornerMask=E.skinMask(cornerImg.data,100,100);let cMean=regionMean(cm,100,35,27,65,57),kMean=regionMean(cornerMask,100,0,0,25,25);
assert(cMean>0.4 && kMean<0.05 && cm.reduce((a,b)=>a+b,0)/cm.length<0.2,{cMean,kMean,global:cm.reduce((a,b)=>a+b,0)/cm.length});
console.log('✓ 宽肤色+空间先验：冷白肤色中心脸区均权',cMean.toFixed(2),'（旧蒙版<0.1）；同肤色角落均权',kMean.toFixed(2),'，全图均权<0.2抑制背景误检');
// 2) 人像 portraitScore：竖幅大面积中心肤色获完整权重，横幅同画面仅0.22；且 analyze 肤色阈值与新 mask 同源。
const pVert=E.analyze(image(80,120,(x,y)=>{const dx=x-40,dy=y-55;return dx*dx+dy*dy<28*28?pale:[35,40,45];}));
const pWide=E.analyze(image(120,80,(x,y)=>{const dx=x-60,dy=y-38;return dx*dx+dy*dy<25*25?pale:[35,40,45];}));
assert(pVert.portraitScore>.85 && pWide.portraitScore>.18 && pWide.portraitScore<.26,{v:pVert.portraitScore,w:pWide.portraitScore});
console.log('✓ portraitScore：竖幅冷白肤色',pVert.portraitScore.toFixed(2),'；横幅同类',pWide.portraitScore.toFixed(2));
// 3) 人像负向 shift 更保守且均值锁原图±2L：暗参考不再把人像中间调拖走。
const srcP={meanL:53,stdL:20,portraitScore:1},srcN={meanL:53,stdL:20,portraitScore:0},ref={meanL:45.6,stdL:25};
const tp=E.makeToneMap(srcP,ref),tn=E.makeToneMap(srcN,ref),idx=Math.round(.53*(tp.length-1));
assert(tp[idx]>=51 && tp[idx]<=55 && tp[idx]>tn[idx]+4,{portraitMid:tp[idx],normalMid:tn[idx]});
console.log('✓ 负向亮度限制：人像原图均值53 → 追色后',tp[idx].toFixed(1),'（锁在±2L内）；非人像',tn[idx].toFixed(1),'允许更强风格暗调');
// 4) 冷暗 LUT 下，新肤色蒙版+K/提亮/去橙让脸更接近原肤色。
const N=2,lut=new Float32Array(N*N*N*3);for(let r=0;r<2;r++)for(let g=0;g<2;g++)for(let b=0;b<2;b++){const o=((r*N+g)*N+b)*3;lut[o]=r*.72;lut[o+1]=g*.88;lut[o+2]=Math.min(1,b*1.03);}
const px=new Uint8ClampedArray([...pale,255]),mask=new Float32Array([1]);
const base=Array.from(E.applyImageData(px,1,1,lut,N,{skinMask:mask,skinProtect:.68,portraitScore:0,coldShift:0,skinLift:0,skinDesat:0}));
const adaptive=Array.from(E.applyImageData(px,1,1,lut,N,{skinMask:mask,skinProtect:.68,portraitScore:1,coldShift:1,skinLift:.040*(1-.9),skinDesat:.12}));
const dist=(a,b=px)=>Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2]);
assert(dist(adaptive)<dist(base)-10,{base,adaptive,db:dist(base),da:dist(adaptive)});
console.log('✓ 冷参考肤色自适应：基础冷暗输出',base.slice(0,3),'距原肤色',dist(base).toFixed(1),'→ 自适应',adaptive.slice(0,3),'距离仅',dist(adaptive).toFixed(1));
console.log('PASS 4 checks · TingeEngine v0.23.0 冷白肤色蒙版 / 空间先验 / 人像亮度锁 / 冷调脸回拉');
