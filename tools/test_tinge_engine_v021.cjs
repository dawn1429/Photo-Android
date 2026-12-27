/* Photo v0.24.0 · 追色自适应：人像保守影调 / 低彩原图色罩 / 暗部收束与参考彩度上限 */
const fs=require('fs'),vm=require('vm'),assert=require('assert');vm.runInThisContext(fs.readFileSync('js/tinge-engine.js','utf8'));const E=globalThis.TingeEngine;
function image(w,h,fn){const data=new Uint8ClampedArray(w*h*4);for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=(y*w+x)*4,c=fn(x,y,w,h);data[i]=c[0];data[i+1]=c[1];data[i+2]=c[2];data[i+3]=255;}return{data,width:w,height:h};}
function cubeLab(cube,ri,gi,bi,N){const o=((ri*N+gi)*N+bi)*3;return E.rgbToLab(cube[o],cube[o+1],cube[o+2]);}
// 1) 人像识别：同肤色画面，竖幅获得完整人像权重、横幅暖色场景只有0.22，避免建筑误判人像。
const skinFn=(x,y)=>[218+((x+y)%14),166+((x*3+y)%12),138+((x+y*2)%10)];
const pVert=E.analyze(image(48,64,skinFn)), pWide=E.analyze(image(64,48,skinFn));
assert(pVert.skinRatio>0.05 && pVert.portraitScore>.9, {skin:pVert.skinRatio,score:pVert.portraitScore});assert(pWide.portraitScore>.12 && pWide.portraitScore<.3, pWide.portraitScore);
console.log('✓ 人像权重：竖幅肤色 portraitScore',pVert.portraitScore.toFixed(2),'；横幅同类暖色仅',pWide.portraitScore.toFixed(2),'（避免暖色建筑被当人像）');
// 2) 人像保守影调：相同统计下，人像负亮度偏移收窄、反差倍率受限，非人像仍可强风格化。
const srcP={meanL:50,stdL:15,portraitScore:1},srcN={meanL:50,stdL:15,portraitScore:0},refT={meanL:30,stdL:36};
const tp=E.makeToneMap(srcP,refT),tn=E.makeToneMap(srcN,refT),mid=Math.round(.5*(tp.length-1)),lo40=Math.round(.3*(tp.length-1)),hi40=Math.round(.7*(tp.length-1));
const pSpan=tp[hi40]-tp[lo40],nSpan=tn[hi40]-tn[lo40];
assert(tp[mid]>tn[mid]+4 && pSpan<nSpan*.8,{portraitMid:tp[mid],normalMid:tn[mid],pSpan,nSpan});
console.log('✓ 人像保守影调：中间调',tp[mid].toFixed(1),'vs 非人像',tn[mid].toFixed(1),'（更接近原图50，不压暗）；中段反差跨度',pSpan.toFixed(1),'vs',nSpan.toFixed(1));
// 3) 低彩原图色罩 vs 高彩原图中性保护，以及输出彩度上限跟随参考1.05×。
const lowSrc=image(32,32,(x,y)=>{const v=110+(x-16)*.8;return[v,v+1.5,v+3];}),hiSrc=image(32,32,(x,y)=>[40+x*5,80+((x*7+y*3)%120),190-y*3]),ref=image(32,32,()=>[245,130,48]);
const lowP=E.analyze(lowSrc),hiP=E.analyze(hiSrc),rp=E.analyze(ref),N=E.LUT_SIZE;assert(lowP.meanChroma<5 && hiP.meanChroma>20,{low:lowP.meanChroma,hi:hiP.meanChroma});
const lowC=E.buildCubes(lowP,rp,N),hiC=E.buildCubes(hiP,rp,N);const loLab=cubeLab(lowC.chroma,8,8,8,N),hiLab=cubeLab(hiC.chroma,8,8,8,N);const loChroma=Math.hypot(loLab[1],loLab[2]),hiChroma=Math.hypot(hiLab[1],hiLab[2]);
assert(loChroma>hiChroma*1.8 && loChroma<rp.meanChroma*1.05, {loChroma,hiChroma,refC:rp.meanChroma});
console.log('✓ 相对中性策略：低彩原图灰点吸收参考色罩后色度',loChroma.toFixed(2),'，高彩原图灰点仍受保护仅',hiChroma.toFixed(2),'；参考平均彩度',rp.meanChroma.toFixed(1));
let maxC=0;for(let r=0;r<N;r++)for(let g=0;g<N;g++)for(let b=0;b<N;b++){const l=cubeLab(lowC.chroma,r,g,b,N);maxC=Math.max(maxC,Math.hypot(l[1],l[2]));}
const ceiling=Math.max(10,rp.meanChroma*1.05);assert(maxC<=ceiling+3.5,{maxC,ceiling});
console.log('✓ 彩度封顶：全部 17³ 格点最大输出彩度',maxC.toFixed(2),'，参考封顶',ceiling.toFixed(2),'（+色域往返误差内）');
// 4) 暗部色度收束：同参考下暗部（L<25）增益低于中间调，黑发不会比参考更橙红。
const dark=cubeLab(lowC.chroma,2,2,2,N),midc=cubeLab(lowC.chroma,8,8,8,N);assert(Math.hypot(dark[1],dark[2])<Math.hypot(midc[1],midc[2]));console.log('✓ 暗部色度收束：暗格点色度',Math.hypot(dark[1],dark[2]).toFixed(2),'< 中间调',Math.hypot(midc[1],midc[2]).toFixed(2));
console.log('PASS 4 checks · TingeEngine v0.24.0 人像自适应 / 低彩色罩 / 彩度封顶 / 暗部收束');
