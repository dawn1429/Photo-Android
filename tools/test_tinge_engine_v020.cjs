/* Photo v0.20.0 · 追色引擎质量与内存友好性数值验收（Node，无浏览器依赖） */
const fs = require('fs'), vm = require('vm'), assert = require('assert');
vm.runInThisContext(fs.readFileSync('js/tinge-engine.js', 'utf8'), { filename: 'js/tinge-engine.js' });
const E = globalThis.TingeEngine;
function image(w, h, fn) { const data = new Uint8ClampedArray(w * h * 4); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = (y * w + x) * 4, c = fn(x, y, w, h); data[i] = c[0]; data[i + 1] = c[1]; data[i + 2] = c[2]; data[i + 3] = 255; } return { data, width: w, height: h }; }
function withBorder(base, pad, color) { const W = base.width + pad * 2, H = base.height + pad * 2; return image(W, H, (x, y, w, h) => { const bx = x - pad, by = y - pad; if (bx < 0 || by < 0 || bx >= base.width || by >= base.height) return color; const i = (by * base.width + bx) * 4; return [base.data[i], base.data[i + 1], base.data[i + 2]]; }); }
// 1) 参考统计抗白/黑边污染：加白边或纯黑边后颜色/明度均值不应被拖走。
const base = image(48, 48, (x, y) => [60 + x * 2.7, 85 + y * 1.8, 110 + ((x + y) % 16) * 3]);
const p0 = E.analyze(base), pw = E.analyze(withBorder(base, 20, [255, 255, 255])), pb = E.analyze(withBorder(base, 20, [0, 0, 0]));
assert(Math.abs(pw.meanA - p0.meanA) < 1.0 && Math.abs(pw.meanB - p0.meanB) < 1.0, { p0, pw });
assert(Math.abs(pb.meanA - p0.meanA) < 1.0 && Math.abs(pb.meanB - p0.meanB) < 1.0, { p0, pb });
assert(Math.abs(pw.meanL - p0.meanL) < 1.0 && Math.abs(pb.meanL - p0.meanL) < 1.0, { p0, pw, pb });
console.log('✓ 参考统计抗边缘污染：白边/黑边 meanA change', Math.abs(pw.meanA - p0.meanA).toFixed(3), Math.abs(pb.meanA - p0.meanA).toFixed(3), 'meanL change', Math.abs(pw.meanL - p0.meanL).toFixed(3), Math.abs(pb.meanL - p0.meanL).toFixed(3));
// 2) 高光软肩：90 以下线性，100 映射到 96.3 左右，不能硬裁到 100。
const tm = E.makeToneMap({ meanL: 60, stdL: 20 }, { meanL: 60, stdL: 20 });
const high = tm[tm.length - 1], mid = tm[Math.round(.896 * (tm.length - 1))];
assert(high > 95.8 && high < 97.0, high); assert(Math.abs(mid - 89.6) < .15, mid);
for (let i = 1; i < tm.length; i++) assert(tm[i] >= tm[i - 1] - 1e-6, 'tone map must be monotone');
console.log('✓ 胶片式高光软肩：输入 L=100 →', high.toFixed(3), '（渐近100而非硬裁），L≈89.6 →', mid.toFixed(2), '，全程单调');
// 3) 中性保护：参考是强橙色，中间灰只轻微染色；高彩度暖色仍完整获得风格色偏。
// v0.21 起低彩原图会有意吸收参考色罩，因此这里用高彩原图验证“高彩原图的白灰仍受保护”。
const srcProf = E.analyze(image(32, 32, (x, y) => [40 + x * 5, 80 + ((x * 7 + y * 3) % 120), 190 - y * 3]));
const refProf = E.analyze(image(32, 32, () => [255, 128, 36]));
const cubes = E.buildCubes(srcProf, refProf, E.LUT_SIZE), N = cubes.size;
function labAtCube(cube, ri, gi, bi) { const o = ((ri * N + gi) * N + bi) * 3; return E.rgbToLab(cube[o], cube[o + 1], cube[o + 2]); }
const neutral = labAtCube(cubes.chroma, 8, 8, 8), colored = labAtCube(cubes.chroma, 13, 5, 4);
const neutralChroma = Math.hypot(neutral[1], neutral[2]), coloredInput = E.rgbToLab(13 / 16, 5 / 16, 4 / 16), coloredChroma = Math.hypot(colored[1], colored[2]), inputColoredChroma = Math.hypot(coloredInput[1], coloredInput[2]);
assert(neutralChroma < 6.0, neutralChroma);
assert(coloredChroma > neutralChroma * 2.0 && colored[1] > 30, { neutralChroma, coloredChroma, inputColoredChroma });
console.log('✓ 中性保护：强橙参考下灰点色度仅', neutralChroma.toFixed(2), '（保护前约 >15）；高彩暖色样本 Lab a', colored[1].toFixed(2), '、色度', coloredChroma.toFixed(2), '仍完整接受参考色度迁移（远高于中性区域）');
// 4) 肤色蒙版/三线性应用仍工作，输出尺寸与 alpha 正确。
const skPx = new Uint8ClampedArray(21 * 21 * 4); for (let i = 0; i < skPx.length; i += 4) { skPx[i] = 30; skPx[i + 1] = 60; skPx[i + 2] = 120; skPx[i + 3] = 255; }
for (let y = 8; y <= 12; y++) for (let x = 8; x <= 12; x++) { const i = (y * 21 + x) * 4; skPx[i] = 224; skPx[i + 1] = 172; skPx[i + 2] = 140; }
const sk = E.skinMask(skPx, 21, 21); assert(sk[10 * 21 + 10] > .1 && sk[0] === 0, { center: sk[10 * 21 + 10], corner: sk[0] });
const out = E.applyImageData(new Uint8ClampedArray([128, 128, 128, 255]), 1, 1, cubes.style, N, { luma: .78, chroma: .76, skinMask: sk, skinProtect: .68 });
assert(out.length === 4 && out[3] === 255 && out[0] > 0, Array.from(out));
console.log('PASS 4 checks · TingeEngine v0.20.0 抗污染统计 / 高光软肩 / 中性保护 / 输出完整');
