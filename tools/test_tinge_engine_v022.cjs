/* Photo v0.22.0 · 肤色 LUT 后专属处理：冷参考加强回拉、局部提亮、降橙黄彩度；关闭肤色优化时不干预 */
const fs=require('fs'),vm=require('vm'),assert=require('assert');vm.runInThisContext(fs.readFileSync('js/tinge-engine.js','utf8'));const E=globalThis.TingeEngine;
// N=2 的冷暗 LUT（模拟参考把环境拉暗拉蓝），便于观察肤色掩膜上的局部保护差异。
const N=2,lut=new Float32Array(N*N*N*3);for(let r=0;r<2;r++)for(let g=0;g<2;g++)for(let b=0;b<2;b++){const o=((r*N+g)*N+b)*3;lut[o]=Math.min(1,r*.72);lut[o+1]=Math.min(1,g*.88);lut[o+2]=Math.min(1,b*1.03);}
const pixel=new Uint8ClampedArray([200,160,136,255]),mask=new Float32Array([1]);
function run(extra,skin){const out=E.applyImageData(pixel,1,1,lut,N,Object.assign({skinMask:mask},skin));return {rgb:Array.from(out),lab:E.rgbToLab(out[0]/255,out[1]/255,out[2]/255)};}
const base=run({}, {skinProtect:.68,skinLift:0,skinDesat:0,portraitScore:0,coldShift:0});
const adaptive=run({}, {skinProtect:.68,skinLift:.032*(1-.7),skinDesat:.12,portraitScore:1,coldShift:1});
const noDesat=run({}, {skinProtect:.68,skinLift:.032*(1-.7),skinDesat:0,portraitScore:1,coldShift:1});
const off=run({}, {skinProtect:0,skinLift:.032*(1-.7),skinDesat:.12,portraitScore:1,coldShift:1});
const chroma=lab=>Math.hypot(lab[1],lab[2]);
assert(adaptive.lab[0]>base.lab[0]+1.5,{base:base.lab,adaptive:adaptive.lab});
assert(noDesat.lab[0]>base.lab[0]+1.5 && chroma(adaptive.lab)<chroma(noDesat.lab)-1,{base:base.lab,adaptive:adaptive.lab,noDesat:noDesat.lab});
assert(off.lab[0]<base.lab[0]-2 && Math.abs(chroma(off.lab)-chroma(base.lab))>5,{base:base.lab,off:off.lab});
console.log('✓ 冷参考肤色保护：基础回拉 L*',base.lab[0].toFixed(1),'→ 自适应人像 L*',adaptive.lab[0].toFixed(1),'（局部提亮+更接近原肤色）；肤色彩度',chroma(noDesat.lab).toFixed(1),'→ 去橙黄后',chroma(adaptive.lab).toFixed(1));
console.log('✓ 肤色开关：skinProtect=0 时局部提亮/去橙全部不生效，冷暗 LUT 完整施加（L*',off.lab[0].toFixed(1),'< 基础',base.lab[0].toFixed(1),'）');
console.log('PASS 2 checks · TingeEngine v0.22.0 肤色自适应回拉 / 局部提亮 / 去橙黄 / 开关隔离');
