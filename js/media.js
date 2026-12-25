/* Photo v0.10.7 · 本机图片媒体层
   - 支持 JPG/JPEG、PNG、WebP、GIF、BMP，以及常见 RAW：DNG、CR2/CR3、NEF、ARW、ORF、RAF、RW2
   - RAW 预览：优先提取相机内嵌 JPEG 预览；无内嵌预览的未压缩 Bayer DNG（如 vivo）用内置轻量解码器渲染
   - 导入立即挂原图 Blob 并出占位；缩略图/显示图后台按目标尺寸生成，原图 Blob 始终保留 */
(function () {
  'use strict';
  const XY = (window.XY = window.XY || {});
  // v0.20.0：手机网格最多约 170 CSS px × 3x DPR ≈ 510px，512px 已足够清晰；旧 720px 属于过度采样，解码内存多一倍。
  const THUMB_SIDE = 512;
  const DISPLAY_SIDE = 2560;
  const THUMB_SKIP_BYTES = 150 * 1024;
  const DISPLAY_SKIP_BYTES = 900 * 1024;

  const FORMATS = [
    { id: 'jpeg', label: 'JPG', mimes: ['image/jpeg', 'image/jpg', 'image/pjpeg'], exts: ['jpg', 'jpeg', 'jpe', 'jfif'] },
    { id: 'png', label: 'PNG', mimes: ['image/png'], exts: ['png'] },
    { id: 'webp', label: 'WebP', mimes: ['image/webp'], exts: ['webp'] },
    { id: 'gif', label: 'GIF', mimes: ['image/gif'], exts: ['gif'] },
    { id: 'bmp', label: 'BMP', mimes: ['image/bmp', 'image/x-ms-bmp', 'image/x-bmp'], exts: ['bmp', 'dib'] },
    { id: 'dng', label: 'DNG', raw: true, mimes: ['image/x-adobe-dng', 'image/dng', 'image/x-dng', 'image/vnd.adobe.dng'], exts: ['dng'] },
    { id: 'cr2', label: 'CR2', raw: true, mimes: ['image/x-canon-cr2'], exts: ['cr2'] },
    { id: 'cr3', label: 'CR3', raw: true, mimes: ['image/x-canon-cr3'], exts: ['cr3'] },
    { id: 'nef', label: 'NEF', raw: true, mimes: ['image/x-nikon-nef', 'image/x-nikon-nrw'], exts: ['nef', 'nrw'] },
    { id: 'arw', label: 'ARW', raw: true, mimes: ['image/x-sony-arw'], exts: ['arw'] },
    { id: 'orf', label: 'ORF', raw: true, mimes: ['image/x-olympus-orf', 'image/x-olympus-raw'], exts: ['orf'] },
    { id: 'raf', label: 'RAF', raw: true, mimes: ['image/x-fujifilm-raf'], exts: ['raf'] },
    { id: 'rw2', label: 'RW2', raw: true, mimes: ['image/x-panasonic-rw2', 'image/x-panasonic-raw2'], exts: ['rw2'] },
  ];
  const SUPPORTED_MIMES = Array.from(new Set(FORMATS.flatMap((f) => f.mimes)));

  function extOf(name) {
    const s = String(name || '').split(/[?#]/)[0];
    const m = /\.([a-z0-9]+)$/i.exec(s);
    return m ? m[1].toLowerCase() : '';
  }

  /** 按 MIME 或扩展名识别支持格式；两者冲突时优先可信的具体 MIME。 */
  function formatOf(file) {
    const mime = String((file && file.type) || '').toLowerCase().split(';')[0].trim();
    const ext = extOf(file && (file.name || file.filename || ''));
    let f = FORMATS.find((x) => x.mimes.includes(mime));
    if (!f) f = FORMATS.find((x) => x.exts.includes(ext));
    if (!f) return null;
    return { id: f.id, label: f.label, mime: f.mimes[0], ext: f.exts[0], raw: !!f.raw };
  }
  function isSupportedFile(file) { return !!formatOf(file); }
  function formatLabelList() { return 'JPG/JPEG、PNG、WebP、GIF、BMP、DNG、CR2/CR3、NEF、ARW、ORF、RAF、RW2'; }

  /* ───────── RAW 支持：内嵌 JPEG 提取 + vivo 未压缩 Bayer DNG 轻量显影 ───────── */
  const RAW_PREVIEW_CACHE = new WeakMap();
  const RAW_PREVIEW_MAX = 2048;
  const TIFF_TYPE_SIZE = { 1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8 };
  const XYZ_TO_SRGB = [3.2404542, -1.5371385, -0.4985314, -0.969266, 1.8760108, 0.041556, 0.0556434, -0.2040259, 1.0572252];
  // DNG ColorMatrix 的 PCS 是 D50 XYZ；Bradford 适配到 D65 后再进 sRGB。
  const BRADFORD_D50_D65 = [0.9555766, -0.0230393, 0.0631636, -0.0282895, 1.0099416, 0.0210077, 0.0122982, -0.0204830, 1.3299098];
  const IDENTITY3 = [1, 0, 0, 0, 1, 0, 0, 0, 1];
  let srgbLut = null;

  function getSrgbLut() {
    if (srgbLut) return srgbLut;
    srgbLut = new Uint8Array(4097);
    for (let i = 0; i <= 4096; i++) {
      const x = i / 4096;
      const y = x <= 0.0031308 ? x * 12.92 : 1.055 * Math.pow(x, 1 / 2.4) - 0.055;
      srgbLut[i] = Math.max(0, Math.min(255, Math.round(y * 255)));
    }
    return srgbLut;
  }

  function mul3(a, b) {
    const out = new Array(9);
    for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) {
      out[r * 3 + c] = a[r * 3] * b[c] + a[r * 3 + 1] * b[3 + c] + a[r * 3 + 2] * b[6 + c];
    }
    return out;
  }
  function invert3(m) {
    const a = m[0], b = m[1], c = m[2], d = m[3], e = m[4], f = m[5], g = m[6], h = m[7], i = m[8];
    const A = e * i - f * h, B = -(d * i - f * g), C = d * h - e * g;
    const det = a * A + b * B + c * C;
    if (!Number.isFinite(det) || Math.abs(det) < 1e-12) return null;
    const inv = 1 / det;
    return [A * inv, (c * h - b * i) * inv, (b * f - c * e) * inv,
      B * inv, (a * i - c * g) * inv, (c * d - a * f) * inv,
      C * inv, (b * g - a * h) * inv, (a * e - b * d) * inv];
  }

  function parseTiffIfd(bytes, dv, little, ifdOffset) {
    const tags = new Map(); const len = bytes.length;
    if (ifdOffset < 0 || ifdOffset + 2 > len) return tags;
    const count = dv.getUint16(ifdOffset, little);
    if (count > 4096) return tags;
    for (let i = 0; i < count; i++) {
      const pos = ifdOffset + 2 + i * 12;
      if (pos + 12 > len) break;
      const tag = dv.getUint16(pos, little), type = dv.getUint16(pos + 2, little), num = dv.getUint32(pos + 4, little);
      const unit = TIFF_TYPE_SIZE[type]; if (!unit || num > 200000) continue;
      const total = unit * num;
      const dataPos = total <= 4 ? pos + 8 : dv.getUint32(pos + 8, little);
      if (dataPos < 0 || dataPos + total > len) continue;
      if (type === 2) {
        let str = ''; for (let j = 0; j < num && bytes[dataPos + j]; j++) str += String.fromCharCode(bytes[dataPos + j]);
        tags.set(tag, { type, count: num, string: str }); continue;
      }
      const values = [];
      for (let j = 0; j < num; j++) {
        const p = dataPos + j * unit;
        if (type === 1 || type === 6 || type === 7) values.push(bytes[p]);
        else if (type === 3) values.push(dv.getUint16(p, little));
        else if (type === 8) values.push(dv.getInt16(p, little));
        else if (type === 4) values.push(dv.getUint32(p, little));
        else if (type === 9) values.push(dv.getInt32(p, little));
        else if (type === 5) { const den = dv.getUint32(p + 4, little); values.push(den ? dv.getUint32(p, little) / den : 0); }
        else if (type === 10) { const den = dv.getInt32(p + 4, little); values.push(den ? dv.getInt32(p, little) / den : 0); }
        else if (type === 11) values.push(dv.getFloat32(p, little));
        else if (type === 12) values.push(dv.getFloat64(p, little));
        else values.push(0);
      }
      tags.set(tag, { type, count: num, values });
    }
    return tags;
  }

  /** 不依赖解码器检查一段数据是否是完整 JPEG，并读出 SOF 宽高；用于从 RAW 中筛出真实内嵌预览。 */
  function inspectJpeg(bytes, start, eoiPos) {
    if (bytes[start] !== 0xFF || bytes[start + 1] !== 0xD8) return null;
    let i = start + 2, width = 0, height = 0, guard = 0;
    while (i < eoiPos && guard++ < 20000) {
      if (bytes[i] !== 0xFF) return null;
      while (i < eoiPos && bytes[i] === 0xFF) i++;
      if (i >= eoiPos) return null;
      const m = bytes[i++];
      if (m === 0xD9) break;
      if (m === 0x01 || m === 0xD8 || (m >= 0xD0 && m <= 0xD7)) continue;
      if (i + 2 > eoiPos) return null;
      const segLen = (bytes[i] << 8) | bytes[i + 1];
      if (segLen < 2 || i + segLen > eoiPos + 1) return null;
      const isSof = (m >= 0xC0 && m <= 0xC3) || (m >= 0xC5 && m <= 0xC7) || (m >= 0xC9 && m <= 0xCB) || (m >= 0xCD && m <= 0xCF);
      if (isSof && segLen >= 7) {
        height = (bytes[i + 3] << 8) | bytes[i + 4];
        width = (bytes[i + 5] << 8) | bytes[i + 6];
      }
      i += segLen;
      if (m === 0xDA) {
        // 熵编码数据内 FF00 / RSTn 是填充/重启标记，其余 marker 才是下一段。
        while (i < eoiPos) {
          if (bytes[i] !== 0xFF) { i++; continue; }
          const b = bytes[i + 1];
          if (b === 0x00 || b === 0xFF || (b >= 0xD0 && b <= 0xD7)) { i += b === 0xFF ? 1 : 2; continue; }
          break;
        }
      }
    }
    return width > 0 && height > 0 && width <= 30000 && height <= 30000 ? { width, height } : null;
  }

  function extractLargestEmbeddedJpeg(bytes) {
    const len = bytes.length; let best = null; let from = 0, checked = 0;
    while (from + 3 < len && checked < 512) {
      const soi = bytes.indexOf(0xFF, from); if (soi < 0 || soi + 3 >= len) break;
      if (bytes[soi + 1] !== 0xD8 || bytes[soi + 2] !== 0xFF) { from = soi + 1; continue; }
      checked++;
      let p = soi + 3, eoi = -1;
      while (p + 1 < len) {
        p = bytes.indexOf(0xFF, p); if (p < 0 || p + 1 >= len) break;
        if (bytes[p + 1] === 0xD9) { eoi = p; break; }
        p++;
      }
      if (eoi > soi + 512) {
        const size = eoi + 2 - soi;
        if (!best || size > best.size) {
          const info = inspectJpeg(bytes, soi, eoi);
          if (info && info.width >= 64 && info.height >= 64) best = { start: soi, end: eoi + 2, size, width: info.width, height: info.height };
        }
      }
      from = soi + 2;
    }
    return best;
  }

  /** 针对 vivo 等“未压缩 16-bit Bayer、无内嵌 JPEG”的 DNG 做轻量显影，返回最长边约 2040px 的 JPEG 预览。 */
  async function renderUncompressedDng(bytes, sourceName) {
    const len = bytes.length; if (len < 64) return null;
    const little = bytes[0] === 0x49 && bytes[1] === 0x49;
    const big = bytes[0] === 0x4D && bytes[1] === 0x4D; if (!little && !big) return null;
    const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    if (dv.getUint16(2, little) !== 42) return null;
    const tags = parseTiffIfd(bytes, dv, little, dv.getUint32(4, little));
    const vals = (tag) => { const t = tags.get(tag); return t && t.values ? t.values : null; };
    const first = (tag, def) => { const v = vals(tag); return v && v.length ? v[0] : def; };
    const width = first(0x100, 0), height = first(0x101, 0), bits = first(0x102, 16);
    if (!width || !height || (bits !== 16 && bits !== 8)) return null;
    const compression = first(0x103, 1), photometric = first(0x106, 0), samples = first(0x115, 1), planar = first(0x11C, 1);
    if (compression !== 1 || samples !== 1 || planar !== 1 || (photometric !== 32803 && photometric !== 34892)) return null;
    let cfa = vals(0x828E) || [0, 1, 1, 2]; if (cfa.length !== 4) cfa = [0, 1, 1, 2];
    const isRggb = cfa[0] === 0 && cfa[1] === 1 && cfa[2] === 1 && cfa[3] === 2;
    const stripOffsets = vals(0x111), stripCounts = vals(0x117);
    if (!stripOffsets || !stripOffsets.length) return null;
    const bytesPer = bits / 8, rowsPerStrip = Math.max(1, first(0x116, height));
    const rowBase = new Uint32Array(height);
    for (let y = 0; y < height; y++) {
      const strip = Math.min(stripOffsets.length - 1, Math.floor(y / rowsPerStrip));
      rowBase[y] = stripOffsets[strip] + (y - strip * rowsPerStrip) * width * bytesPer;
      if (rowBase[y] + width * bytesPer > len) return null;
    }
    // 裁剪到 DefaultCropOrigin / DefaultCropSize（有些相机裁掉光学黑边），保持偶数相位。
    const origin = vals(0xC61F), crop = vals(0xC620);
    let cropX = Math.max(0, Math.round(origin && origin.length >= 2 ? origin[0] : 0));
    let cropY = Math.max(0, Math.round(origin && origin.length >= 2 ? origin[1] : 0));
    let cropW = Math.min(width - cropX, Math.round(crop && crop.length >= 2 ? crop[0] : width));
    let cropH = Math.min(height - cropY, Math.round(crop && crop.length >= 2 ? crop[1] : height));
    cropX -= cropX % 2; cropY -= cropY % 2; cropW -= cropW % 2; cropH -= cropH % 2;
    if (cropW < 4 || cropH < 4) { cropX = 0; cropY = 0; cropW = width - (width % 2); cropH = height - (height % 2); }
    const cellW = Math.floor(cropW / 2), cellH = Math.floor(cropH / 2);
    const scale = Math.min(1, RAW_PREVIEW_MAX / Math.max(cellW, cellH));
    const outW = Math.max(1, Math.round(cellW * scale)), outH = Math.max(1, Math.round(cellH * scale));

    const raw16 = little && bits === 16 && (bytes.byteOffset % 2 === 0) ? new Uint16Array(bytes.buffer, bytes.byteOffset, Math.floor(bytes.byteLength / 2)) : null;
    const blackVals = vals(0xC61A) || [0];
    const black = blackVals[0] || 0; const white = first(0xC61D, (1 << bits) - 1); const range = Math.max(1, white - black);
    // vivo 的 DNG 原始数据已经做了传感器白平衡；其它无预览 DNG 才按 AsShotNeutral 做反增益。
    const makerTag = tags.get(0x10F); const maker = String((makerTag && makerTag.string) || '').toLowerCase();
    const neutral = vals(0xC628); let gains = [1, 1, 1];
    if (!maker.includes('vivo') && neutral && neutral.length === 3 && neutral.every((x) => x > 0.0001 && x < 1e5)) {
      gains = [1 / neutral[0], 1 / neutral[1], 1 / neutral[2]]; const g = gains[1] || 1; gains = gains.map((x) => Math.min(16, Math.max(0.0625, x / g)));
    }
    const cm = (vals(0xC621) && vals(0xC621).length >= 9 ? vals(0xC621) : (vals(0xC622) && vals(0xC622).length >= 9 ? vals(0xC622) : IDENTITY3)).slice(0, 9);
    const inv = invert3(cm) || IDENTITY3;
    const mat = mul3(XYZ_TO_SRGB, mul3(BRADFORD_D50_D65, inv));
    const m0 = mat[0], m1 = mat[1], m2 = mat[2], m3 = mat[3], m4 = mat[4], m5 = mat[5], m6 = mat[6], m7 = mat[7], m8 = mat[8];
    const kr = gains[0] / range, kg = gains[1] / range, kb = gains[2] / range;
    const mapR = [], mapG = [], mapB = [];
    for (let k = 0; k < 4; k++) { mapR.push(cfa[k] === 0); mapG.push(cfa[k] === 1); mapB.push(cfa[k] === 2); }

    function linearAt(ox, oy) {
      const sx = Math.min(cellW - 1, Math.floor(ox * cellW / outW));
      const sy = Math.min(cellH - 1, Math.floor(oy * cellH / outH));
      const rx = cropX + sx * 2, ry = cropY + sy * 2;
      const o0 = rowBase[ry], o1 = rowBase[ry + 1]; let r, g, b;
      if (isRggb && raw16) {
        const a = o0 >> 1, c = o1 >> 1;
        r = raw16[a + rx]; g = (raw16[a + rx + 1] + raw16[c + rx]) * 0.5; b = raw16[c + rx + 1];
      } else if (isRggb) {
        if (bits === 16) { r = dv.getUint16(o0 + rx * 2, little); g = (dv.getUint16(o0 + rx * 2 + 2, little) + dv.getUint16(o1 + rx * 2, little)) * 0.5; b = dv.getUint16(o1 + rx * 2 + 2, little); }
        else { r = bytes[o0 + rx]; g = (bytes[o0 + rx + 1] + bytes[o1 + rx]) * 0.5; b = bytes[o1 + rx + 1]; }
      } else {
        const v = [bytes[bits === 16 ? 0 : 0]]; const p = [];
        const get = (off, x) => bits === 16 ? (raw16 ? raw16[(off >> 1) + x] : dv.getUint16(off + x * 2, little)) : bytes[off + x];
        p[0] = get(o0, rx); p[1] = get(o0, rx + 1); p[2] = get(o1, rx); p[3] = get(o1, rx + 1);
        r = 0; g = 0; b = 0; let gc = 0;
        for (let k = 0; k < 4; k++) { if (mapR[k]) r = p[k]; else if (mapG[k]) { g += p[k]; gc++; } else if (mapB[k]) b = p[k]; }
        if (gc) g /= gc;
      }
      const rn = (r - black) * kr, gn = (g - black) * kg, bn = (b - black) * kb;
      const lr = m0 * rn + m1 * gn + m2 * bn, lg = m3 * rn + m4 * gn + m5 * bn, lb = m6 * rn + m7 * gn + m8 * bn;
      return 0.2126 * lr + 0.7152 * lg + 0.0722 * lb;
    }

    // 自动曝光：取画面约 2 万个采样点的 99.5 百分位映射到 0.85 线性亮度。
    const step = Math.max(1, Math.floor(Math.sqrt(outW * outH / 20000)));
    const lumSamples = [];
    for (let y = step >> 1; y < outH; y += step) for (let x = step >> 1; x < outW; x += step) lumSamples.push(linearAt(x, y));
    lumSamples.sort((a, b) => a - b);
    const ref = lumSamples.length ? lumSamples[Math.min(lumSamples.length - 1, Math.floor(lumSamples.length * 0.995))] : 0.5;
    const exposure = Math.min(64, Math.max(0.01, 0.85 / Math.max(1e-5, ref)));
    const e0 = m0 * exposure, e1 = m1 * exposure, e2 = m2 * exposure, e3 = m3 * exposure, e4 = m4 * exposure, e5 = m5 * exposure, e6 = m6 * exposure, e7 = m7 * exposure, e8 = m8 * exposure;
    const lut = getSrgbLut(); const data = new Uint8ClampedArray(outW * outH * 4); let di = 0;
    for (let oy = 0; oy < outH; oy++) {
      const sy = Math.min(cellH - 1, Math.floor(oy * cellH / outH)), ry = cropY + sy * 2, o0 = rowBase[ry], o1 = rowBase[ry + 1];
      for (let ox = 0; ox < outW; ox++) {
        const sx = Math.min(cellW - 1, Math.floor(ox * cellW / outW)), rx = cropX + sx * 2; let r, g, b;
        if (isRggb && raw16) {
          const a = o0 >> 1, c = o1 >> 1;
          r = raw16[a + rx]; g = (raw16[a + rx + 1] + raw16[c + rx]) * 0.5; b = raw16[c + rx + 1];
        } else if (isRggb) {
          if (bits === 16) { r = dv.getUint16(o0 + rx * 2, little); g = (dv.getUint16(o0 + rx * 2 + 2, little) + dv.getUint16(o1 + rx * 2, little)) * 0.5; b = dv.getUint16(o1 + rx * 2 + 2, little); }
          else { r = bytes[o0 + rx]; g = (bytes[o0 + rx + 1] + bytes[o1 + rx]) * 0.5; b = bytes[o1 + rx + 1]; }
        } else {
          const get = (off, x) => bits === 16 ? (raw16 ? raw16[(off >> 1) + x] : dv.getUint16(off + x * 2, little)) : bytes[off + x];
          const p0 = get(o0, rx), p1 = get(o0, rx + 1), p2 = get(o1, rx), p3 = get(o1, rx + 1); r = 0; g = 0; b = 0; let gc = 0;
          if (mapR[0]) r = p0; else if (mapG[0]) { g += p0; gc++; } else if (mapB[0]) b = p0;
          if (mapR[1]) r = p1; else if (mapG[1]) { g += p1; gc++; } else if (mapB[1]) b = p1;
          if (mapR[2]) r = p2; else if (mapG[2]) { g += p2; gc++; } else if (mapB[2]) b = p2;
          if (mapR[3]) r = p3; else if (mapG[3]) { g += p3; gc++; } else if (mapB[3]) b = p3;
          if (gc) g /= gc;
        }
        const rn = (r - black) * kr, gn = (g - black) * kg, bn = (b - black) * kb;
        let lr = e0 * rn + e1 * gn + e2 * bn, lg = e3 * rn + e4 * gn + e5 * bn, lb = e6 * rn + e7 * gn + e8 * bn;
        lr = lr <= 0 ? 0 : (lr >= 1 ? 1 : lr); lg = lg <= 0 ? 0 : (lg >= 1 ? 1 : lg); lb = lb <= 0 ? 0 : (lb >= 1 ? 1 : lb);
        data[di++] = lut[(lr * 4096 + 0.5) | 0]; data[di++] = lut[(lg * 4096 + 0.5) | 0]; data[di++] = lut[(lb * 4096 + 0.5) | 0]; data[di++] = 255;
      }
    }
    const canvas = document.createElement('canvas'); canvas.width = outW; canvas.height = outH;
    const ctx = canvas.getContext('2d'); if (!ctx) return null;
    ctx.putImageData(new ImageData(data, outW, outH), 0, 0);
    const blob = await encodeCanvas(canvas, 0.9);
    if (!blob || !blob.size) return null;
    console.info('[Photo] DNG 轻量显影完成', sourceName || '', outW + 'x' + outH, maker || 'unknown');
    return { blob, width: outW, height: outH, kind: 'dng-raw' };
  }

  /** 取 RAW 的可显示预览：有内嵌 JPEG 用相机预览；无预览 DNG 尝试未压缩 Bayer 显影；同一 Blob 只处理一次。 */
  function getRawPreview(blob) {
    if (RAW_PREVIEW_CACHE.has(blob)) return RAW_PREVIEW_CACHE.get(blob);
    const job = (async () => {
      try {
        const buf = await blob.arrayBuffer(); const bytes = new Uint8Array(buf);
        const jpeg = extractLargestEmbeddedJpeg(bytes);
        if (jpeg) {
          const preview = new Blob([bytes.slice(jpeg.start, jpeg.end)], { type: 'image/jpeg' });
          return { blob: preview, width: jpeg.width, height: jpeg.height, kind: 'embedded-jpeg' };
        }
        const fmt = formatOf(blob);
        if (fmt && fmt.id === 'dng') {
          const rendered = await renderUncompressedDng(bytes, (blob && blob.name) || '');
          if (rendered) return rendered;
        }
        console.warn('[Photo] RAW 未找到内嵌 JPEG 预览，且不是可解析的未压缩 DNG', blob && blob.name, blob && blob.type);
        return null;
      } catch (err) {
        console.warn('[Photo] RAW 预览提取失败', blob && blob.name, err);
        return null;
      }
    })();
    RAW_PREVIEW_CACHE.set(blob, job);
    return job;
  }

  function withTimeout(promise, ms, label) {
    let timer = 0;
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error((label || '图片解码') + '超时')), ms);
    });
    return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
  }

  function loadWithImageElement(url) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.decoding = 'async';
      img.onload = () => resolve(img);
      img.onerror = () => reject(new Error('无法解码图片'));
      img.src = url;
    });
  }

  /** 以目标尺寸向系统申请解码，避免手机大图按原始像素（可达数千万像素）整张展开。 */
  async function decodeResized(blob, resizeOptions, timeoutMs) {
    if (typeof createImageBitmap === 'function') {
      try {
        const bitmap = await withTimeout(createImageBitmap(blob, resizeOptions), timeoutMs || 9000, '图片解码');
        return {
          width: bitmap.width, height: bitmap.height,
          draw(ctx, w, h) { ctx.drawImage(bitmap, 0, 0, w, h); },
          close() { try { bitmap.close(); } catch (_) { /* noop */ } },
        };
      } catch (err) {
        // 有些 WebView 不支持 resize 选项；继续用 <img> 回退，但记录原因便于真机排查。
        console.warn('[Photo] createImageBitmap(resize) 失败，尝试回退解码', err && err.message);
      }
    }
    const url = URL.createObjectURL(blob);
    try {
      const img = await withTimeout(loadWithImageElement(url), timeoutMs || 9000, '图片加载');
      return {
        width: img.naturalWidth, height: img.naturalHeight,
        draw(ctx, w, h) { ctx.drawImage(img, 0, 0, w, h); },
        close() { URL.revokeObjectURL(url); },
      };
    } catch (err) {
      URL.revokeObjectURL(url);
      throw err;
    }
  }

  function encodeCanvas(canvas, quality) {
    return new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', quality));
  }

  /** 最长边 512px 的 JPEG 缩略图；返回 { blob, width, height }。 */
  async function makeThumbnail(blob) {
    if (!(blob instanceof Blob) || !blob.size) return null;
    let sourceBlob = blob;
    const fmtIn = formatOf(blob);
    if (fmtIn && fmtIn.raw) {
      const preview = await getRawPreview(blob);
      if (!preview || !preview.blob) return null;
      sourceBlob = preview.blob;
    }
    let source = null;
    try {
      source = await decodeResized(sourceBlob, { resizeWidth: THUMB_SIDE, resizeQuality: 'high' }, 9000);
      const w = source.width, h = source.height;
      if (!w || !h) return null;
      const scale = Math.min(1, THUMB_SIDE / Math.max(w, h));
      const tw = Math.max(1, Math.round(w * scale)), th = Math.max(1, Math.round(h * scale));
      // 解码结果两个方向都严格小于 720 才说明原图本来更小；恰好 720 可能是从大图缩下来的，需重编码成真正的小缩略图。
      if (w < THUMB_SIDE && h < THUMB_SIDE && sourceBlob.size <= THUMB_SKIP_BYTES) return { blob: sourceBlob, width: w, height: h };
      const canvas = document.createElement('canvas');
      canvas.width = tw; canvas.height = th;
      const ctx = canvas.getContext('2d');
      if (!ctx) return null;
      ctx.fillStyle = '#080f16'; ctx.fillRect(0, 0, tw, th);
      if ('imageSmoothingQuality' in ctx) ctx.imageSmoothingQuality = 'high';
      source.draw(ctx, tw, th);
      const thumb = await encodeCanvas(canvas, 0.82);
      return thumb && thumb.size ? { blob: thumb, width: tw, height: th } : null;
    } catch (err) {
      console.warn('[Photo] 缩略图生成失败，保留原图', err);
      return null;
    } finally { if (source) source.close(); }
  }

  /**
   * 最长边 2560px 的 JPEG 显示图（保留原图 Blob）；竖图按缩略图方向用 resizeHeight，
   * 横图用 resizeWidth，让解码器直接输出小得多的位图。
   */
  async function makeDisplayBlob(blob, info) {
    if (!(blob instanceof Blob) || !blob.size) return null;
    if (formatOf(blob) && formatOf(blob).id === 'gif') return null; // 保留 GIF 动图，不转静帧
    let sourceBlob = blob;
    const fmtIn = formatOf(blob);
    if (fmtIn && fmtIn.raw) {
      const preview = await getRawPreview(blob);
      if (!preview || !preview.blob) return null;
      // 内嵌预览或 DNG 轻量显影结果本身已经不超过 2560px 且有合适体积时直接作为显示图，不再放大重编码。
      if (Math.max(preview.width, preview.height) <= DISPLAY_SIDE && preview.blob.size <= 2 * 1024 * 1024) return preview.blob;
      sourceBlob = preview.blob;
    }
    let dims = info && info.width && info.height ? info : null;
    if (!dims) {
      // 旧记录可能只有缩略图没有尺寸：用极小探测解码判断横竖，避免竖图按 width=2560 产出超高画布。
      let probe = null;
      try { probe = await decodeResized(sourceBlob, { resizeWidth: 64 }, 6000); dims = { width: probe.width, height: probe.height }; }
      catch (_) { /* 探测失败按横图处理 */ }
      finally { if (probe) probe.close(); }
    }
    const landscape = !dims || dims.width >= dims.height;
    let source = null;
    try {
      const options = landscape
        ? { resizeWidth: DISPLAY_SIDE, resizeQuality: 'high' }
        : { resizeHeight: DISPLAY_SIDE, resizeQuality: 'high' };
      source = await decodeResized(sourceBlob, options, 14000);
      const w = source.width, h = source.height;
      if (!w || !h) return null;
      const scale = Math.min(1, DISPLAY_SIDE / Math.max(w, h));
      const dw = Math.max(1, Math.round(w * scale)), dh = Math.max(1, Math.round(h * scale));
      // 只有解码结果小于目标边长才说明原图本来就在目标范围内（createImageBitmap 不会放大）；刚好等于 2560 可能是从更大原图缩下来的，必须重新编码。
      const originallySmaller = landscape ? w < DISPLAY_SIDE : h < DISPLAY_SIDE;
      if (originallySmaller && sourceBlob.size <= DISPLAY_SKIP_BYTES) return sourceBlob;
      const canvas = document.createElement('canvas');
      canvas.width = dw; canvas.height = dh;
      const ctx = canvas.getContext('2d');
      if (!ctx) return null;
      ctx.fillStyle = '#080f16'; ctx.fillRect(0, 0, dw, dh);
      if ('imageSmoothingQuality' in ctx) ctx.imageSmoothingQuality = 'high';
      source.draw(ctx, dw, dh);
      const out = await encodeCanvas(canvas, 0.9);
      return out && out.size ? out : null;
    } catch (err) {
      console.warn('[Photo] 显示图生成失败，将使用原图/缩略图', err);
      return null;
    } finally { if (source) source.close(); }
  }

  /** 立即可用：原图 Blob 入库并生成 blob: URL，不等待任何缩略图/解码。 */
  function attachBlob(item, blob) {
    const fullUrl = URL.createObjectURL(blob);
    return Object.assign({}, item, {
      imageBlob: blob,
      displayBlob: null,
      thumbBlob: null,
      image: fullUrl,
      fullImage: fullUrl,
      display: fullUrl,
      thumb: fullUrl,
      thumbWidth: 0,
      thumbHeight: 0,
    });
  }

  function attachThumb(item, result) {
    if (!item || !result || !(result.blob instanceof Blob) || !result.blob.size) return item;
    item.thumbBlob = result.blob;
    item.thumb = URL.createObjectURL(result.blob);
    item.thumbWidth = result.width || 0;
    item.thumbHeight = result.height || 0;
    return item;
  }

  function attachDisplay(item, displayBlob) {
    if (!item || !(displayBlob instanceof Blob) || !displayBlob.size) return item;
    item.displayBlob = displayBlob;
    item.display = URL.createObjectURL(displayBlob);
    return item;
  }

  /** 永久丢弃片库项时释放其 Blob URL；调用前必须确认撤销快照/查看路径不再使用，底层 Blob 仍由持久化记录持有。 */
  function releaseItemUrls(item) {
    if (!item) return 0;
    const urls = new Set();
    for (const key of ['image', 'fullImage', 'thumb', 'display']) {
      const u = item[key];
      if (typeof u === 'string' && u.startsWith('blob:')) urls.add(u);
    }
    let n = 0;
    for (const u of urls) { try { URL.revokeObjectURL(u); n++; } catch (_) { /* noop */ } }
    return n;
  }

  /** 兼容旧调用：把 Blob 生成缩略图与显示图后返回照片对象（主导入流程已改为后台分步生成）。 */
  async function prepare(item, blob) {
    const out = attachBlob(item, blob);
    const th = await makeThumbnail(blob);
    if (th) attachThumb(out, th);
    const disp = await makeDisplayBlob(blob, th ? { width: th.width, height: th.height } : null);
    if (disp) attachDisplay(out, disp);
    return out;
  }

  /** 在线推荐预览用：把下载的 Blob 压到最长边 2560px（GIF 原样保留），不生成落库记录。 */
  async function optimizeForPreview(blob) {
    if (!(blob instanceof Blob) || !blob.size) return blob;
    if (formatOf(blob) && formatOf(blob).id === 'gif') return blob;
    const th = await makeThumbnail(blob);
    const disp = await makeDisplayBlob(blob, th ? { width: th.width, height: th.height } : null);
    return disp || blob;
  }

  function hasLocal(item) {
    if (!item) return false;
    if (item.imageBlob instanceof Blob || item.displayBlob instanceof Blob) return true;
    return /^(data:image\/|assets\/|blob:)/i.test(String(item.image || ''));
  }
  function isBlobBacked(item) { return !!(item && item.imageBlob instanceof Blob); }
  function gridSrc(item) {
    if (!item) return '';
    if (item.thumbBlob instanceof Blob) return item.thumb || '';
    if (item.imageBlob instanceof Blob) return ''; // 缩略图生成中：先显示占位，不把整张原图塞进瓦片
    return item.image || '';
  }
  function viewerSrc(item) {
    if (!item) return '';
    if (item.displayBlob instanceof Blob && item.display) return item.display;
    if (item.thumbBlob instanceof Blob && item.thumb) return item.thumb; // 显示图生成前先用 720px 预览，完成后原位升级
    return item.fullImage || item.image || '';
  }
  function displayUrl(item, preferThumb) { return preferThumb ? gridSrc(item) : viewerSrc(item); }

  XY.Media = {
    THUMB_SIDE, DISPLAY_SIDE, FORMATS, SUPPORTED_MIMES,
    formatOf, isSupportedFile, formatLabelList, extOf,
    makeThumbnail, makeDisplayBlob, optimizeForPreview, prepare, getRawPreview,
    attachBlob, attachThumb, attachDisplay, releaseItemUrls,
    hasLocal, isBlobBacked, gridSrc, viewerSrc, displayUrl,
  };
})();
