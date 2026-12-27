/* Photo v0.24.0 · 肤色蒙版软过渡/羽化回归：脸内深阴影不能成硬洞，outside 渐变不再产生锯齿斑块 */
const fs=require('fs'),vm=require('vm'),assert=require('assert');vm.runInThisContext(fs.readFileSync('js/tinge-engine.js','utf8'));const E=globalThis.TingeEngine;
function image(w,h,fn){const data=new Uint8ClampedArray(w*h*4);for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=(y*w+x)*4,c=fn(x,y,w,h);data[i]=c[0];data[i+1]=c[1];data[i+2]=c[2];data[i+3]=255;}return{data,width:w,height:h};}
// 160×200 合成人像：中心脸椭圆浅肤色，脸内鼻侧深阴影 RGB(40,35,30)（Y≈37，旧蒙版因 y<40 直接归零）
const W=160,H=200,face={cx:80,cy:88,rx:50,ry:62};const pale=[202,175,158],shadow=[40,35,30],bg=[22,30,34];
const im=image(W,H,(x,y)=>{const dx=(x-face.cx)/face.rx,dy=(y-face.cy)/face.ry;if(dx*dx+dy*dy>1)return bg;if(x>=58&&x<=73&&y>=70&&y<=122)return shadow;return pale;});
const mask=E.skinMask(im.data,W,H);
let holes=0,total=0,maxJump=0;
for(let y=face.cy-face.ry;y<=face.cy+face.ry;y++)for(let x=face.cx-face.rx;x<=face.cx+face.rx;x++){if(x<0||y<0||x>=W||y>=H)continue;const dx=(x-face.cx)/face.rx,dy=(y-face.cy)/face.ry;if(dx*dx+dy*dy>1)continue;const v=mask[y*W+x];total++;if(x+1<W)maxJump=Math.max(maxJump,Math.abs(v-mask[y*W+x+1]));if(v<.05){let nb=0;for(let yy=-2;yy<=2;yy++)for(let xx=-2;xx<=2;xx++){if(!xx&&!yy)continue;const nx=x+xx,ny=y+yy;if(nx>=0&&nx<W&&ny>=0&&ny<H&&mask[ny*W+nx]>.4)nb++;}if(nb>=5)holes++;}}
const holePct=holes/total*100;
assert(holePct<2,{holePct,holes,total,maxJump});
const shadowCenter=mask[96*W+65];
assert(shadowCenter>.08 && maxJump<.32,{shadowCenter,maxJump});
console.log('✓ 软过渡+羽化：脸内深阴影(Y≈37)权重',shadowCenter.toFixed(3),'（旧蒙版=0硬洞）；脸部空洞率',holePct.toFixed(2)+'% <2%；相邻像素最大跳变',maxJump.toFixed(3),'<0.32');
// 验证软亮度下限：同一肤色 Y=20/30/45/60 时应连续递增，不出现40处阶跃
function weightAt(v){const px=image(60,80,(x,y)=>{const dx=(x-30)/22,dy=(y-34)/28;return dx*dx+dy*dy<1?[v,v-12,v-22]:bg;});const m=E.skinMask(px.data,60,80);return m[34*60+30];}
const w20=weightAt(22),w35=weightAt(35),w55=weightAt(55),w95=weightAt(95);
assert(w20<w35 && w35<w55 && w55>0.2 && w20>=0,{w20,w35,w55,w95});
console.log('✓ 连续亮度门：Y≈22/35/55/95 中心权重',w20.toFixed(3),w35.toFixed(3),w55.toFixed(3),w95.toFixed(3),'连续渐入，无 y<40 的阶跃硬洞');
console.log('PASS 2 checks · TingeEngine v0.24.0 肤色蒙版软过渡 / 羽化无空洞 / 连续亮度门');
