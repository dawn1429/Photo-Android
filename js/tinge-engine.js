/* tinge-engine.js · 追色调色引擎（纯计算、无 DOM 依赖，后续可原样搬进 Photo）
 *
 * 流程：
 *   1. analyze() 统计参考图 / 原图的明度分布与色度均值、方差；
 *   2. buildCubes() 在 CIE Lab 里生成三张 3D LUT：
 *        luma   = 只做明度迁移（按 L 的分位数直方图匹配，保留原色度）
 *        chroma = 只做色彩迁移（a/b 通道均值方差映射，保留原明度）
 *        style  = 两者同时生效
 *   3. blendLut() 按「光感强度 L」「色感强度 C」做凸组合：
 *        out = L*[(1-C)*luma + C*style] + (1-L)*[(1-C)*standard + C*chroma]
 *   4. applyImageData() 逐像素三线性查表，再叠加曝光/对比/色彩等微调；
 *      人像区域按肤色权重把结果往原图拉回，避免肤色被整体染偏。
 */
(function (global) {
  'use strict';

  const LUT_SIZE = 17;
  const LAB_BINS = 2048;
  const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);

  /* ───────── sRGB ↔ CIE Lab (D65) ───────── */
  function srgbToLinear(c) {
    return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
  }
  function linearToSrgb(c) {
    return c <= 0.0031308 ? c * 12.92 : 1.055 * Math.pow(c, 1 / 2.4) - 0.055;
  }
  function rgbToLab(r, g, b) {
    const R = srgbToLinear(r), G = srgbToLinear(g), B = srgbToLinear(b);
    const X = (0.4124564 * R + 0.3575761 * G + 0.1804375 * B) / 0.95047;
    const Y = (0.2126729 * R + 0.7151522 * G + 0.0721750 * B);
    const Z = (0.0193339 * R + 0.1191920 * G + 0.9503041 * B) / 1.08883;
    const f = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
    const fx = f(X), fy = f(Y), fz = f(Z);
    return [116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)];
  }
  function labToRgb(L, a, b) {
    const fy = (L + 16) / 116, fx = fy + a / 500, fz = fy - b / 200;
    const inv = (t) => (t * t * t > 0.008856 ? t * t * t : (t - 16 / 116) / 7.787);
    const X = inv(fx) * 0.95047, Y = inv(fy), Z = inv(fz) * 1.08883;
    const R = 3.2404542 * X - 1.5371385 * Y - 0.4985314 * Z;
    const G = -0.9692660 * X + 1.8760108 * Y + 0.0415560 * Z;
    const B = 0.0556434 * X - 0.2040259 * Y + 1.0557559 * Z;
    return [
      clamp(linearToSrgb(R), 0, 1),
      clamp(linearToSrgb(G), 0, 1),
      clamp(linearToSrgb(B), 0, 1),
    ];
  }

  /* ───────── 统计画面特征（传入缩放后的小图 ImageData） ───────── */
  function analyze(imageData) {
    const data = imageData.data, n = data.length / 4;
    const hist = new Float64Array(LAB_BINS);
    let sumA = 0, sumB = 0, sumA2 = 0, sumB2 = 0, sumChroma = 0, cntC = 0;
    let sumL = 0, sumL2 = 0, cntT = 0, cnt = 0;
    let skinSum = 0;
    const step = Math.max(1, Math.floor(n / 24000));
    for (let p = 0; p < n; p += step) {
      const i = p * 4;
      const lab = rgbToLab(data[i] / 255, data[i + 1] / 255, data[i + 2] / 255);
      let bin = Math.floor(lab[0] / 100 * (LAB_BINS - 1));
      if (bin < 0) bin = 0; else if (bin >= LAB_BINS) bin = LAB_BINS - 1;
      hist[bin]++;
      cnt++;
      // 明度统计剔除接触纯黑/纯白的边缘；色度统计再排除近黑白（此区域 a/b 噪声大），避免白墙、黑边、裁切水印劫持参考风格。
      if (lab[0] >= 2 && lab[0] <= 98) { sumL += lab[0]; sumL2 += lab[0] * lab[0]; cntT++; }
      if (lab[0] >= 5 && lab[0] <= 95) {
        sumA += lab[1]; sumB += lab[2]; sumA2 += lab[1] * lab[1]; sumB2 += lab[2] * lab[2];
        sumChroma += Math.hypot(lab[1], lab[2]); cntC++;
      }
      // 复用与 skinMask 一致的 YCbCr 软权重统计肤色面积，供人像保守影调与自动强度使用。
      const yr = data[i], yg = data[i + 1], yb = data[i + 2];
      const yy = .299 * yr + .587 * yg + .114 * yb;
      const yGateA = clamp((yy - 20) / 35, 0, 1) * (1 - clamp((yy - 248) / 10, 0, 1));
      const rgGateA = clamp((yr - yg + 8) / 12, 0, 1);
      if (yGateA > 0 && rgGateA > 0) {
        const cb = 128 - .168736 * yr - .331264 * yg + .5 * yb;
        const cr = 128 + .5 * yr - .418688 * yg - .081312 * yb;
        const wc = (1 - clamp(Math.abs(cr - 138) / 36, 0, 1)) * (1 - clamp(Math.abs(cb - 116) / 36, 0, 1));
        if (wc > 0) {
          const mx = Math.max(yr, yg, yb), mn = Math.min(yr, yg, yb), sat = (mx - mn) / (mx + 1e-3);
          let prior = 1;
          if (imageData.width && imageData.height) {
            const nx = (p % imageData.width) / Math.max(1, imageData.width - 1) - .5;
            const ny = Math.floor(p / imageData.width) / Math.max(1, imageData.height - 1) - .42;
            prior = Math.exp(-((nx / .28) * (nx / .28) + (ny / .25) * (ny / .25)));
          }
          skinSum += clamp(wc * yGateA * rgGateA * (1 - clamp((sat - .58) / .28, 0, 1)), 0, 1) * prior;
        }
      }
    }
    const cdf = new Float32Array(LAB_BINS);
    let acc = 0;
    for (let i = 0; i < LAB_BINS; i++) { acc += hist[i]; cdf[i] = acc / cnt; }
    const cc = cntC || cnt, ct = cntT || cnt;
    if (!cntC) { // 极端纯黑/纯白图：退回全图统计
      sumA = 0; sumB = 0; sumA2 = 0; sumB2 = 0; sumChroma = 0;
      for (let p = 0; p < n; p += step) { const i = p * 4; const l = rgbToLab(data[i] / 255, data[i + 1] / 255, data[i + 2] / 255); sumA += l[1]; sumB += l[2]; sumA2 += l[1] * l[1]; sumB2 += l[2] * l[2]; }
    }
    if (!cntT) { sumL = 0; sumL2 = 0; for (let p = 0; p < n; p += step) { const i = p * 4; const l = rgbToLab(data[i] / 255, data[i + 1] / 255, data[i + 2] / 255); sumL += l[0]; sumL2 += l[0] * l[0]; } }
    const meanA = sumA / cc, meanB = sumB / cc, meanL = sumL / ct;
    const skinRatio = skinSum / Math.max(1, cnt);
    // 竖幅人像给足权重；横幅暖色建筑即使像素颜色像肤色，也只获得 0.22 的弱人像权重，避免把建筑误判人像。
    const portraitAspect = imageData.width && imageData.height ? (imageData.height >= imageData.width ? 1 : .22) : 1;
    const portraitScore = clamp((skinRatio * 100 - 1.5) / 2.6, 0, 1) * portraitAspect;
    return {
      cdf,
      meanA, stdA: Math.sqrt(Math.max(0, sumA2 / cc - meanA * meanA)),
      meanB, stdB: Math.sqrt(Math.max(0, sumB2 / cc - meanB * meanB)),
      meanL, stdL: Math.sqrt(Math.max(0, sumL2 / ct - meanL * meanL)),
      meanChroma: cntC ? sumChroma / cntC : Math.hypot(meanA, meanB),
      skinRatio, portraitScore,
      sampled: cnt, toneSamples: ct, chromaSamples: cc,
    };
  }

  function quantileOfCdf(cdf, q) {
    let lo = 0, hi = cdf.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (cdf[mid] < q) lo = mid + 1; else hi = mid;
    }
    return (lo + 0.5) / cdf.length * 100;
  }

  /* 明度迁移表：源 L → 参考 L
   * 用「均值 + 方差」的感知映射（Reinhard 思路）而不是分位数直方图硬匹配：
   * 不同内容的照片直方图差异很大（例：参考图是“暗街+亮天空”的双峰分布），
   * 硬匹配会把中间调拉成断崖；均值/方差映射平滑，再对反差倍率与整体明暗偏移做限幅。 */
  function makeToneMap(src, ref) {
    const MN = 1024, map = new Float32Array(MN + 1);
    const portrait = clamp(src.portraitScore || 0, 0, 1);
    // 人像保守：参考的高反差/暗调不强行压到脸上；风景保持原来的强风格空间。
    const k = clamp(ref.stdL / Math.max(4, src.stdL), 0.72, 1.50 - .48 * portrait);
    let shift = clamp(ref.meanL - src.meanL, -14, 14);
    if (shift < 0) shift *= 1 - .80 * portrait;
    shift *= 1 - .12 * portrait;
    // 人像均值亮度锁定在原图 ±2 L 内：Colorby 的人像均值紧贴原图，环境可风格化但脸/整体曝光不被暗参考拖走。
    if (portrait > .5) shift = Math.max(-2, Math.min(2, shift));
    const mean = src.meanL + shift;
    for (let i = 0; i <= MN; i++) {
      const L = i / MN * 100;
      let y = mean + (L - src.meanL) * k;
      y = clamp(y, 0, 112);
      // 柔和的高光肩部：90 以下保持线性，90 以上以连续斜率 1 平滑滚降并渐近 100，避免高光断崖式硬裁切。
      if (y > 90) y = 90 + 10 * (1 - Math.exp(-(y - 90) / 10));
      map[i] = clamp(y, 0, 100);
    }
    return map;
  }
  function sampleToneMap(map, L) {
    const MN = map.length - 1;
    let pos = L / 100 * MN;
    if (pos < 0) pos = 0; else if (pos > MN) pos = MN;
    const i = Math.floor(pos), f = pos - i;
    return i >= MN ? map[MN] : map[i] + (map[i + 1] - map[i]) * f;
  }

  /* 生成明度 / 色彩 / 风格三张 LUT（标准立方体不存，混合时由格点坐标直接得出） */
  function buildCubes(src, ref, size) {
    const N = size || LUT_SIZE, total = N * N * N * 3;
    const luma = new Float32Array(total);
    const chroma = new Float32Array(total);
    const style = new Float32Array(total);
    const lMap = makeToneMap(src, ref);
    // 色度：向参考图均值/方差靠拢，方差比限幅，整体偏色幅度限 ±14，防止过饱和或整图染色过猛
    const kA = clamp(ref.stdA / Math.max(1.4, src.stdA), 0.55, 1.65);
    const kB = clamp(ref.stdB / Math.max(1.4, src.stdB), 0.55, 1.65);
    const shiftA = clamp(ref.meanA - src.meanA, -16, 16);
    const shiftB = clamp(ref.meanB - src.meanB, -16, 16);
    const srcC = src.meanChroma == null ? Math.hypot(src.meanA, src.meanB) : src.meanChroma;
    const refC = ref.meanChroma == null ? Math.hypot(ref.meanA, ref.meanB) : ref.meanChroma;
    // 低彩原图（雨雾/雪/浅灰）允许参考的整体色罩以约60-80%施加，不再被逐像素中性门压制到发闷；
    // 高彩原图仍保留较强中性保护，避免白墙整体染色。
    const lowColor = 1 - clamp((srcC - 3) / 9, 0, 1);
    const baseNeutral = Math.min(1, .16 + .88 * lowColor);
    const chromaCeiling = Math.max(10, refC * 1.05);
    for (let ri = 0; ri < N; ri++) {
      const r = ri / (N - 1);
      for (let gi = 0; gi < N; gi++) {
        const g = gi / (N - 1);
        for (let bi = 0; bi < N; bi++) {
          const b = bi / (N - 1);
          const lab = rgbToLab(r, g, b);
          const L = lab[0], a = lab[1], bb = lab[2];
          const Lm = sampleToneMap(lMap, L);
          // 色度迁移的“中性保护”：白、灰、低彩度区域只接受很轻的风格染色，彩色区域才完整获得参考的色偏/饱和度。
          // 高光（L>72）逐步收一点色度，模拟胶片高光染料变淡，避免亮部出现不自然的浓艳色块。
          const chromaMag = Math.hypot(a, bb);
          const neutralGain = baseNeutral + (1 - baseNeutral) * clamp((chromaMag - 2) / 14, 0, 1);
          const highRoll = 1 - 0.12 * clamp((L - 72) / 28, 0, 1);
          // 暗部收束主要保护人像黑发/暗肤；风景/建筑只保留轻量收束，避免夜景、紫调建筑被压得“暗而不艳”。
          const lowRoll = 1 - 0.18 * (0.28 + 0.72 * clamp(src.portraitScore || 0, 0, 1)) * clamp((25 - L) / 25, 0, 1);
          // 放开高彩背景/发丝约26%（低彩场景不加成，避免雨雪发艳）；白灰仍由 neutralGain 保护，肤色随后在 applyImageData 单独回拉与去橙。
          const colorLift = 1 + 1.20 * clamp((chromaMag - 2) / 10, 0, 1) * Math.max(clamp(src.portraitScore || 0, 0, 1), 1 - lowColor);
          const gain = neutralGain * highRoll * lowRoll * colorLift;
          let am = clamp(a + gain * (shiftA + (a - src.meanA) * (kA - 1)), -95, 95);
          let bm = clamp(bb + gain * (shiftB + (bb - src.meanB) * (kB - 1)), -95, 95);
          // 输出彩度封顶跟随参考平均彩度×1.05，避免强暖参考把黑发/暗部推成超过参考的橙红。
          const magOut = Math.hypot(am, bm);
          if (magOut > chromaCeiling) { const cs = chromaCeiling / magOut; am *= cs; bm *= cs; }
          const o = ((ri * N + gi) * N + bi) * 3;
          let c = labToRgb(Lm, a, bb);
          luma[o] = c[0]; luma[o + 1] = c[1]; luma[o + 2] = c[2];
          c = labToRgb(L, am, bm);
          chroma[o] = c[0]; chroma[o + 1] = c[1]; chroma[o + 2] = c[2];
          c = labToRgb(Lm, am, bm);
          style[o] = c[0]; style[o + 1] = c[1]; style[o + 2] = c[2];
        }
      }
    }
    return { size: N, luma, chroma, style };
  }

  /* 按光感 / 色感强度混合成最终查表用的 LUT */
  function blendLut(cubes, lumaStrength, chromaStrength) {
    const N = cubes.size, L = clamp(lumaStrength, 0, 1), C = clamp(chromaStrength, 0, 1);
    const wL = L, wS = 1 - L, wC = C, wD = 1 - C;
    const A = wL * wD, B = wL * wC, D = wS * wD, E = wS * wC;
    const total = N * N * N * 3, out = new Float32Array(total);
    const luma = cubes.luma, chroma = cubes.chroma, style = cubes.style;
    let o = 0;
    for (let ri = 0; ri < N; ri++) {
      const r = ri / (N - 1);
      for (let gi = 0; gi < N; gi++) {
        const g = gi / (N - 1);
        for (let bi = 0; bi < N; bi++) {
          const b = bi / (N - 1);
          out[o] = A * luma[o] + B * style[o] + D * r + E * chroma[o];
          out[o + 1] = A * luma[o + 1] + B * style[o + 1] + D * g + E * chroma[o + 1];
          out[o + 2] = A * luma[o + 2] + B * style[o + 2] + D * b + E * chroma[o + 2];
          o += 3;
        }
      }
    }
    return out;
  }

  /* 肤色权重：YCbCr 肤色范围 + 饱和度/通道约束，做软权重（0..1） */
  function softMaskBlur(mask, w, h, passes) {
    const tmp = new Float32Array(mask.length);
    for (let pass = 0; pass < passes; pass++) {
      for (let y = 0; y < h; y++) {
        const row = y * w;
        for (let x = 0; x < w; x++) {
          const l = row + (x > 0 ? x - 1 : 0), c = row + x, r = row + (x + 1 < w ? x + 1 : w - 1);
          tmp[c] = (mask[l] + mask[c] + mask[r]) / 3;
        }
      }
      for (let x = 0; x < w; x++) {
        for (let y = 0; y < h; y++) {
          const u = (y > 0 ? y - 1 : 0) * w + x, c = y * w + x, d = (y + 1 < h ? y + 1 : h - 1) * w + x;
          mask[c] = (tmp[u] + tmp[c] + tmp[d]) / 3;
        }
      }
    }
    return mask;
  }
  function skinMask(rgba, w, h) {
    const n = w * h, mask = new Float32Array(n), data = rgba;
    for (let p = 0, i = 0; p < n; p++, i += 4) {
      const r = data[i], g = data[i + 1], b = data[i + 2];
      const y = 0.299 * r + 0.587 * g + 0.114 * b;
      // v0.23 斑块回归修复：亮度20→55连续渐入、248→258渐出；不再通过if直接清零脸内阴影。
      const yGate = clamp((y - 20) / 35, 0, 1) * (1 - clamp((y - 248) / 10, 0, 1));
      if (yGate <= 0) continue;
      const cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b;
      const cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b;
      // v0.23：旧 Cr152±24 / Cb106±24 对冷、白皮几乎不给权重；按实测脸部YCrCb分布校准为 Cr138±36 / Cb116±36，饱和0.58起衰减。
      const wCr = 1 - clamp(Math.abs(cr - 138) / 36, 0, 1);
      const wCb = 1 - clamp(Math.abs(cb - 116) / 36, 0, 1);
      const chromaGate = wCr * wCb;
      if (chromaGate > 0) {
        const mx = Math.max(r, g, b), mn = Math.min(r, g, b);
        const sat = (mx - mn) / (mx + 1e-3);
        const wSat = 1 - clamp((sat - 0.58) / 0.28, 0, 1);
        // 红绿轴改为连续衰减：r-g<-8为0，+4以上为1，中间平滑过渡，不再硬切出边界。
        const rgGate = clamp((r - g + 8) / 12, 0, 1);
        // 中心偏上的人像空间先验：压低背景/建筑/边缘误检，同时保留脸部高权重（σx.28/σy.25，实测p1027≈0.78、p978≈0.54）。
        const x = p % w, y = (p / w) | 0;
        const nx = x / Math.max(1, w - 1) - .5, ny = y / Math.max(1, h - 1) - .42;
        const prior = Math.exp(-((nx / .28) * (nx / .28) + (ny / .25) * (ny / .25)));
        mask[p] = clamp(chromaGate * yGate * rgGate * wSat * prior, 0, 1);
      }
    }
    // 两次3×3盒式羽化（共享一份临时数组，避免全尺寸导出额外多份大缓冲），抹平蒙版硬边/锯齿。
    return softMaskBlur(mask, w, h, 2);
  }

  /* 亮度盒式模糊（两次滑动窗口 O(n)），给清晰度 / 锐化做局部反差基底 */
  function boxBlurLuma(src, w, h, radius) {
    const n = w * h;
    let cur = new Float32Array(n), tmp = new Float32Array(n);
    for (let i = 0, p = 0; i < n; i++, p += 4) cur[i] = (0.2126 * src[p] + 0.7152 * src[p + 1] + 0.0722 * src[p + 2]) / 255;
    const r = Math.max(1, radius | 0), win = r * 2 + 1;
    for (let y = 0; y < h; y++) {
      const row = y * w;
      let sum = 0;
      for (let x = -r; x <= r; x++) sum += cur[row + Math.min(w - 1, Math.max(0, x))];
      for (let x = 0; x < w; x++) {
        tmp[row + x] = sum / win;
        sum += cur[row + Math.min(w - 1, x + r + 1)] - cur[row + Math.max(0, x - r)];
      }
    }
    for (let x = 0; x < w; x++) {
      let sum = 0;
      for (let y = -r; y <= r; y++) sum += tmp[Math.min(h - 1, Math.max(0, y)) * w + x];
      for (let y = 0; y < h; y++) {
        cur[y * w + x] = sum / win;
        sum += tmp[Math.min(h - 1, y + r + 1) * w + x] - tmp[Math.max(0, y - r) * w + x];
      }
    }
    return cur;
  }

  /* 逐像素应用：三线性查 LUT → 肤色回拉 → 各项微调 */
  function applyImageData(srcRGBA, w, h, lut, N, params) {
    const p = params || {};
    const out = new Uint8ClampedArray(w * h * 4);
    const posTab = new Int32Array(256), fracTab = new Float32Array(256);
    for (let v = 0; v < 256; v++) {
      const pos = v / 255 * (N - 1);
      let i0 = Math.floor(pos);
      if (i0 >= N - 1) i0 = N - 2;
      posTab[v] = i0; fracTab[v] = pos - i0;
    }
    const NN = N * N, strideG = N * 3, strideR = NN * 3;
    const skin = p.skinMask || null, baseSkinK = p.skinProtect == null ? 0.62 : p.skinProtect;
    const portraitSkin = clamp(p.portraitScore || 0, 0, 1), coldShift = clamp(p.coldShift || 0, 0, 1);
    const skinK = baseSkinK > 0 ? Math.min(.94, baseSkinK + (0.12 + 0.20 * coldShift) * portraitSkin * (baseSkinK / .68)) : 0;
    const skinLift = p.skinLift == null ? 0 : clamp(p.skinLift, 0, .06);
    const skinDesat = p.skinDesat == null ? 0 : clamp(p.skinDesat, 0, .35);

    const expo = Math.pow(2, p.exposure || 0); // 专业曝光：EV 制，+1 EV = 亮一倍
    const bright = (p.brightness || 0) * 0.32;
    const contrastF = 1 + (p.contrast || 0) * 0.85;
    const hl = p.highlights || 0, sh = p.shadows || 0;
    const blacks = p.blacks || 0, whites = p.whites || 0;
    const sat = p.saturation || 0, vib = p.vibrance || 0;
    const temp = p.temp || 0, tint = p.tint || 0;
    const clarity = p.clarity || 0, dehaze = p.dehaze || 0, sharpen = p.sharpen || 0;
    const fade = p.fade || 0, vig = p.vignette || 0, grain = p.grain || 0;
    const doSkin = !!skin && skinK > 0;
    const doTone = hl !== 0 || sh !== 0;
    const doSat = sat !== 0 || vib !== 0;
    const doTemp = temp !== 0 || tint !== 0;
    const doVig = vig !== 0;
    const rT = 1 + temp * 0.18, bT = 1 - temp * 0.18, gT = 1 + temp * 0.02;
    const gTn = 1 - tint * 0.16, rbTn = 1 + tint * 0.04;
    let colD = null;
    if (doVig) {
      colD = new Float32Array(w);
      for (let x = 0; x < w; x++) { const dx = (x / (w - 1) - 0.5) * 2; colD[x] = dx * dx; }
    }
    // 清晰度 / 锐化需要预先算好的局部均值（只在参数非 0 时计算）
    let blurClarity = null, blurSharpen = null;
    if (clarity !== 0) blurClarity = boxBlurLuma(srcRGBA, w, h, Math.max(2, Math.round(Math.min(w, h) / 42)));
    if (sharpen !== 0) blurSharpen = boxBlurLuma(srcRGBA, w, h, 1);
    const doDetail = clarity !== 0 || sharpen !== 0;

    let q = 0, i = 0;
    for (let y = 0; y < h; y++) {
      const dy = (y / (h - 1) - 0.5) * 2, rowD2 = dy * dy;
      for (let x = 0; x < w; x++, q++, i += 4) {
        const rr = srcRGBA[i], gg = srcRGBA[i + 1], bb = srcRGBA[i + 2];
        /* — 三线性查 LUT — */
        const r0 = posTab[rr], g0 = posTab[gg], b0 = posTab[bb];
        const fr = fracTab[rr], fg = fracTab[gg], fb = fracTab[bb];
        const o000 = r0 * strideR + g0 * strideG + b0 * 3;
        const o001 = o000 + 3, o010 = o000 + strideG, o011 = o010 + 3;
        const o100 = o000 + strideR, o101 = o100 + 3, o110 = o100 + strideG, o111 = o110 + 3;
        const c000 = lut[o000], c001 = lut[o001], c010 = lut[o010], c011 = lut[o011];
        const c100 = lut[o100], c101 = lut[o101], c110 = lut[o110], c111 = lut[o111];
        const x0 = (c000 + (c001 - c000) * fb) * (1 - fg) + (c010 + (c011 - c010) * fb) * fg;
        const x1 = (c100 + (c101 - c100) * fb) * (1 - fg) + (c110 + (c111 - c110) * fb) * fg;
        let r = x0 + (x1 - x0) * fr;
        const g000 = lut[o000 + 1], g001 = lut[o001 + 1], g010 = lut[o010 + 1], g011 = lut[o011 + 1];
        const g100 = lut[o100 + 1], g101 = lut[o101 + 1], g110 = lut[o110 + 1], g111 = lut[o111 + 1];
        const y0 = (g000 + (g001 - g000) * fb) * (1 - fg) + (g010 + (g011 - g010) * fb) * fg;
        const y1 = (g100 + (g101 - g100) * fb) * (1 - fg) + (g110 + (g111 - g110) * fb) * fg;
        let g = y0 + (y1 - y0) * fr;
        const b000 = lut[o000 + 2], b001 = lut[o001 + 2], b010 = lut[o010 + 2], b011 = lut[o011 + 2];
        const b100 = lut[o100 + 2], b101 = lut[o101 + 2], b110 = lut[o110 + 2], b111 = lut[o111 + 2];
        const z0 = (b000 + (b001 - b000) * fb) * (1 - fg) + (b010 + (b011 - b010) * fb) * fg;
        const z1 = (b100 + (b101 - b100) * fb) * (1 - fg) + (b110 + (b111 - b110) * fb) * fg;
        let b = z0 + (z1 - z0) * fr;

        /* — 肤色保护：往原像素方向拉回一部分 — */
        if (doSkin) {
          const m = skin[q];
          if (m > 0.001) {
            // 高置信人像对蒙版做温和非线性放大（1.35×），让浅肤色0.6–0.9权重更接近“脸保持”，非人像仅1.08×不抢建筑风格。
            const mEff = Math.min(1, m * (1 + 0.80 * portraitSkin));
            const k = mEff * skinK;
            r += (rr / 255 - r) * k;
            g += (gg / 255 - g) * k;
            b += (bb / 255 - b) * k;
            // 人像肤色专属后处理：压低橙黄彩度10–15%，再轻提亮2–3L；环境仍吃满参考风格，脸保持干净中性微暖。
            if (skinDesat > 0) {
              const lumSkin = .2126 * r + .7152 * g + .0722 * b, sf = 1 - mEff * skinDesat;
              r = lumSkin + (r - lumSkin) * sf; g = lumSkin + (g - lumSkin) * sf; b = lumSkin + (b - lumSkin) * sf;
            }
            if (skinLift > 0) { const lf = mEff * skinLift; r += lf; g += lf; b += lf; }
          }
          // 人像背景/发丝（非肤色区）在肤色保护后额外获得约12%彩度，脸保持或略降，避免“脸干净但环境发闷”。
          if (portraitSkin > 0.05) {
            const mEffOut = Math.min(1, m * (1 + 0.80 * portraitSkin));
            // 用 smoothstep(0.35→0.08) 代替逐像素 1-m：脸内阴影与皮肤之间连续渐变，不再出现±1像素锯齿斑块。
            const ot = clamp((.35 - mEffOut) / (.35 - .08), 0, 1), outside = ot * ot * (3 - 2 * ot);
            if (outside > 0.05) {
              const f = 1 + 0.12 * portraitSkin * outside, lumOut = .2126 * r + .7152 * g + .0722 * b;
              r = lumOut + (r - lumOut) * f; g = lumOut + (g - lumOut) * f; b = lumOut + (b - lumOut) * f;
            }
          }
        }

        /* — 微调 — */
        if (fade !== 0) {
          r = r * (1 - fade * 0.22) + fade * 0.055;
          g = g * (1 - fade * 0.22) + fade * 0.055;
          b = b * (1 - fade * 0.22) + fade * 0.055;
        }
        if (expo !== 1) { r *= expo; g *= expo; b *= expo; }
        if (blacks !== 0) {
          // 黑色：只作用于暗部（<0.5），正值抬黑、负值压黑，亮部不受影响
          const k = blacks * 0.24;
          if (r < 0.5) { const t = (0.5 - r) * 2; r += k * t * t; }
          if (g < 0.5) { const t = (0.5 - g) * 2; g += k * t * t; }
          if (b < 0.5) { const t = (0.5 - b) * 2; b += k * t * t; }
        }
        if (whites !== 0) {
          // 白色：只作用于亮部（>0.45），正值提白、负值压白，暗部不受影响
          const k = whites * 0.24;
          if (r > 0.45) { const t = (r - 0.45) / 0.55; r += k * t * t; }
          if (g > 0.45) { const t = (g - 0.45) / 0.55; g += k * t * t; }
          if (b > 0.45) { const t = (b - 0.45) / 0.55; b += k * t * t; }
        }
        if (bright !== 0) { r += bright; g += bright; b += bright; }
        if (contrastF !== 1) { r = (r - 0.5) * contrastF + 0.5; g = (g - 0.5) * contrastF + 0.5; b = (b - 0.5) * contrastF + 0.5; }
        if (doTone) {
          const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
          let f = 1;
          if (sh !== 0 && lum < 0.5) { const t = (0.5 - lum) * 2; f += sh * 0.55 * t; }
          if (hl !== 0 && lum > 0.5) { const t = (lum - 0.5) * 2; f += hl * 0.55 * t; }
          if (f !== 1) { r *= f; g *= f; b *= f; }
        }
        if (doTemp) {
          if (temp !== 0) { r *= rT; g *= gT; b *= bT; }
          if (tint !== 0) { g *= gTn; r *= rbTn; b *= rbTn; }
        }
        if (doSat) {
          const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
          if (sat !== 0) { const f = 1 + sat * 0.85; r = lum + (r - lum) * f; g = lum + (g - lum) * f; b = lum + (b - lum) * f; }
          if (vib !== 0) {
            const mx = Math.max(r, g, b), mn = Math.min(r, g, b);
            const f = 1 + vib * 1.1 * (1 - Math.min(1, (mx - mn) * 1.35));
            r = lum + (r - lum) * f; g = lum + (g - lum) * f; b = lum + (b - lum) * f;
          }
        }
        if (dehaze !== 0) {
          // 去朦胧：中间调对比 + 轻微提饱和 + 轻微压黑点；负值则加灰雾
          const f = 1 + dehaze * 0.32;
          r = (r - 0.46) * f + 0.46 - dehaze * 0.03;
          g = (g - 0.46) * f + 0.46 - dehaze * 0.03;
          b = (b - 0.46) * f + 0.46 - dehaze * 0.03;
          const lumD = 0.2126 * r + 0.7152 * g + 0.0722 * b;
          const sf = 1 + dehaze * 0.16;
          r = lumD + (r - lumD) * sf; g = lumD + (g - lumD) * sf; b = lumD + (b - lumD) * sf;
        }
        if (doDetail) {
          const l0 = (0.2126 * rr + 0.7152 * gg + 0.0722 * bb) / 255;
          let add = 0;
          if (blurClarity) {
            const lumS = 0.2126 * r + 0.7152 * g + 0.0722 * b;
            const mid = 1 - Math.min(1, Math.abs(lumS * 2 - 1) * 1.1) * 0.55; // 高光/阴影端减弱，保护影调
            add += (l0 - blurClarity[q]) * clarity * 2.1 * mid;
          }
          if (blurSharpen) add += (l0 - blurSharpen[q]) * sharpen * 2.6;
          r += add; g += add; b += add;
        }
        if (doVig) {
          const d2 = (colD[x] + rowD2) * 0.5;
          const f = 1 - vig * 0.62 * d2 * d2;
          r *= f; g *= f; b *= f;
        }
        if (grain !== 0) {
          let n = (x * 374761393 + y * 668265263) | 0;
          n = Math.imul(n ^ (n >>> 13), 1274126177); n = (n ^ (n >>> 16)) & 0xffff;
          const amp = (n / 65535 - 0.5) * grain * 0.16;
          r += amp; g += amp; b += amp;
        }

        r = r < 0 ? 0 : r > 1 ? 1 : r;
        g = g < 0 ? 0 : g > 1 ? 1 : g;
        b = b < 0 ? 0 : b > 1 ? 1 : b;
        out[i] = (r * 255 + 0.5) | 0;
        out[i + 1] = (g * 255 + 0.5) | 0;
        out[i + 2] = (b * 255 + 0.5) | 0;
        out[i + 3] = 255;
      }
    }
    return out;
  }

  global.TingeEngine = {
    LUT_SIZE,
    rgbToLab, labToRgb,
    analyze, makeToneMap, buildCubes, blendLut,
    skinMask, boxBlurLuma, applyImageData,
  };
})(typeof window !== 'undefined' ? window : globalThis);
