/* Photo v0.23.0 · 调色（追色 / 调整 / 裁剪）界面与渲染管线 —— Photo 的第四个主界面
 *
 * 产品逻辑：
 *   · 照片 A（待调色照片）由本界面的「导入照片」临时选入，只在内存中处理（导入后不再提供换照片，用左上角×放弃回空状态）：
 *     不写 IndexedDB / localStorage，不进入片库，也不会自动保存成照片。
 *   · 风格库 = Photo 片库里已导入的照片（由 app.js 读 Store 后传入 session.library）。
 *   · 「追色」与「调整」合在同一张面板里：左上角两个文字标签（追色 / 调整），
 *     点标签或左右滑动分页可以切换，标签指示条随手指同步滑动。
 *   · 点击主图可收起 / 展开下方调色面板（查看大图）；上滑画面、点恢复胶囊或再点底栏「调色」都能展开。
 *   · 追色：Lab 统计迁移 → 明度 / 色彩 / 风格 3D LUT → 光感 / 色感混合 → 逐像素查表；
 *     再叠加「调整」里的专业参数（影调 / 色彩 / 效果），支持裁剪构图（比例 + 拖动裁剪框 + 旋转 / 翻转）。
 *   · 保存走 app.js 传入的 onSave（安卓原生相册/浏览器下载），成片不入片库。
 */
(function () {
  'use strict';
  const E = window.TingeEngine;
  /* Shadow DOM 宿主：挂在 body 下，不随 #app.innerHTML 重绘被销毁；宿主由 Photo 对齐到主框（底栏以上的区域），
     样式与 Photo 完全隔离，主题变量从 #app 复制，随界面主色实时一致。 */
  const host = document.createElement('div');
  host.id = 'tingeLayer'; host.hidden = true; host.setAttribute('aria-hidden', 'true');
  document.body.appendChild(host);
  const root = host.attachShadow({ mode: 'open' });
  const styleLink = document.createElement('link');
  styleLink.rel = 'stylesheet'; styleLink.href = 'css/tinge.css?v=0.23.0';
  root.appendChild(styleLink);
  const mount = document.createElement('div');
  mount.innerHTML = window.TINGE_SHELL || '';
  while (mount.firstChild) root.appendChild(mount.firstChild);
  const $ = (s, r) => (r || root).querySelector(s);
  const $$ = (s, r) => Array.from((r || root).querySelectorAll(s));
  let cssReady = new Promise((resolve) => {
    if (styleLink.sheet) return resolve();
    let done = false;
    const fin = () => { if (!done) { done = true; resolve(); } };
    styleLink.addEventListener('load', fin, { once: true });
    styleLink.addEventListener('error', fin, { once: true });
    setTimeout(fin, 500);
  });

  const PREVIEW_MAX = 960;       // 预览渲染用的最长边
  const PREVIEW_DECODE_MAX = 1280; // 大图实时预览只解码到约1280px；原图保留 Blob，导出时才按原始分辨率解码
  // 成片不做任何分辨率压缩：保持来源图的原始像素尺寸（旋转只交换宽高，裁剪按原像素取矩形），
  // 无损 PNG 输出，避免 JPEG 有损量化或 maxEdge 降采样造成画质损失。
  const EXPORT_MAX = Infinity;
  const ANALYSIS_MAX = 220;      // 统计直方图用的缩略图最长边
  const SKIN_PROTECT = 0.68;     // 肤色回拉强度
  const N = E.LUT_SIZE;
  const DEF_LUMA = 0.78, DEF_CHROMA = 0.76; // 追色强度默认值（复位目标）
  const DEF_ADJUST = {
    exposure: 0, contrast: 0, highlights: 0, shadows: 0, whites: 0, blacks: 0,
    temp: 0, tint: 0, vibrance: 0, saturation: 0,
    clarity: 0, dehaze: 0, sharpen: 0, vignette: 0, grain: 0,
  };

  const PHONE = $('#phone'), STAGE = $('#stage'), WRAP = $('#photoWrap'), ZOOM = $('#photoZoom');
  const VIEW = $('#viewCanvas'), ORIG = $('#origCanvas');
  const SHEET = $('.sheet'), PAGER = $('#pager'), TRACK = $('#pagerTrack'), PTABS = $('#ptabs'), INK = $('#ptabInk');
  const SUBTABS = $('.subtabs'), CAT_ROW = $('#catRow');

  /* ───────── 状态 ───────── */
  const state = {
    lib: [], refId: null, sub: 'all',
    luma: DEF_LUMA, chroma: DEF_CHROMA,
    skinProtect: true, exportFormat: 'png', autoStrength: false,
    adjust: Object.assign({}, DEF_ADJUST),
    tab: 'style',                 // 面板页：'style' 追色 | 'edit' 调整
    cat: '影调',
    ratio: '自由', rotate: 0, flipH: false, flipV: false,
    cropRect: null,              // 归一化裁剪矩形 {x,y,w,h}（相对当前方向变换后的整张图）；null = 按当前比例居中取最大
    collapsed: false,             // 面板是否收起（查看大图）
    zoom: 1, zoomX: 0, zoomY: 0,  // 主图独立放大倍率与平移（px）：与调色/复位/换类别/开合面板解耦，动作不重置
  };
  const FAV = {};
  function syncFav() { Object.keys(FAV).forEach((k) => delete FAV[k]); state.lib.forEach((x) => { if (x.fav) FAV[x.id] = true; }); }

  let photo = null;          // { uid, name, img, src, isBlobUrl, profile }
  let photoUid = 0;
  let orientedCache = null;  // { key, canvas }：裁剪拖动时复用方向变换后的预览底图
  let cubes = null, lut = null, refProfile = null;
  const refCache = {};       // id -> { img, profile } | Promise
  const extraRefs = [];      // 本次会话相册临时参考（只分析不入库；最多保留3张）
  let tempRefSeq = 0;
  function findRefItem(id) { return extraRefs.find((x) => x.id === id) || state.lib.find((x) => x.id === id) || null; }
  let prevSrc = null;        // { data: Uint8ClampedArray, w, h }
  let prevMask = null, prevW = 0, prevH = 0;
  let exportDims = null;
  let sheetH = 0;            // 展开时面板高度（px），用于给舞台留出底部空间

  /* ───────── 小工具 ───────── */
  const clamp01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);
  const reducedMotion = () => !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  function loadImage(src) {
    return new Promise((res, rej) => {
      const img = new Image();
      img.decoding = 'async';
      img.onload = () => res(img);
      img.onerror = () => rej(new Error('图片加载失败'));
      img.src = src;
    });
  }
  function closePhotoBitmap(p) {
    if (!p) return;
    if (p.isBitmap && p.img && typeof p.img.close === 'function') { try { p.img.close(); } catch (_) { /* noop */ } }
  }
  function releaseFullImage(p) {
    if (!p) return;
    if (p.fullImg) { try { p.fullImg.src = ''; } catch (_) { /* noop */ } p.fullImg = null; }
    if (p.fullUrl) { try { URL.revokeObjectURL(p.fullUrl); } catch (_) { /* noop */ } p.fullUrl = ''; }
  }
  function disposePhoto(p) {
    if (!p) return;
    closePhotoBitmap(p);
    if (p.isBlobUrl && p.src) { try { URL.revokeObjectURL(p.src); } catch (_) { /* noop */ } }
    releaseFullImage(p);
  }
  // 仅读图片头判断真实像素尺寸（不依赖文件体积猜尺寸：简单渐变 3000×2000 JPEG 也可能只有190KB）。
  async function inspectImageSize(blob) {
    try {
      const head = new Uint8Array(await blob.slice(0, Math.min(blob.size, 1024 * 1024)).arrayBuffer());
      const be16 = (o) => (head[o] << 8) | head[o + 1], be32 = (o) => ((head[o] << 24) | (head[o + 1] << 16) | (head[o + 2] << 8) | head[o + 3]) >>> 0;
      if (head.length >= 24 && head[0] === 0x89 && head[1] === 0x50 && head[2] === 0x4e && head[3] === 0x47) return { width: be32(16), height: be32(20) };
      if (head.length >= 26 && head[0] === 0x42 && head[1] === 0x4d) { const dv = new DataView(head.buffer); return { width: Math.abs(dv.getInt32(18, true)), height: Math.abs(dv.getInt32(22, true)) }; }
      if (head.length >= 4 && head[0] === 0xff && head[1] === 0xd8) {
        let i = 2;
        while (i + 9 < head.length) {
          if (head[i] !== 0xff) { i++; continue; }
          const m = head[i + 1];
          if (m === 0xff) { i++; continue; }
          if (m === 0xd8 || m === 0xd9 || (m >= 0xd0 && m <= 0xd7)) { i += 2; continue; }
          const len = be16(i + 2); if (len < 2) break;
          if ((m >= 0xc0 && m <= 0xc3) || (m >= 0xc5 && m <= 0xc7) || (m >= 0xc9 && m <= 0xcb) || (m >= 0xcd && m <= 0xcf)) { const h = be16(i + 5), w = be16(i + 7); return w > 0 && h > 0 ? { width: w, height: h } : null; }
          i += 2 + len;
        }
      }
    } catch (_) { /* 头读取失败按小图处理 */ }
    return null;
  }
  async function decodePreviewImage(src, sourceBlob) {
    if (sourceBlob && typeof createImageBitmap === 'function') {
      try {
        const dims = await inspectImageSize(sourceBlob);
        if (dims && Math.max(dims.width, dims.height) > PREVIEW_DECODE_MAX) {
          const options = dims.width >= dims.height ? { resizeWidth: PREVIEW_DECODE_MAX, resizeQuality: 'high' } : { resizeHeight: PREVIEW_DECODE_MAX, resizeQuality: 'high' };
          const bmp = await createImageBitmap(sourceBlob, options);
          return { img: bmp, bitmap: true };
        }
      } catch (_) { /* RAW/特殊格式退回原图 <img> 解码 */ }
    }
    return { img: await loadImage(src), bitmap: false };
  }
  let toastTimer = 0;
  function toast(msg, ms) {
    const t = $('#toast'); t.textContent = msg; t.classList.add('show');
    clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), ms || 2200);
  }
  function paintRange(input) {
    const min = +input.min, max = +input.max, v = +input.value;
    input.style.setProperty('--p', ((v - min) / (max - min) * 100).toFixed(1) + '%');
  }
  /* ───────── 触屏滑杆（Touch Events）：纵向滑动只看不动值；轻点轨道按落点设值；仅明确横向拖动才连续调 ─────────
     Chromium 的原生 range 会在 touchstart/默认动作里直接跳值；这里在 touchstart 阻止默认，改用手势判定：
     · 落指先冻结原值，不给原生控件任何改值机会；
     · 纵向位移一超过 5px 就永久锁定为滚动：手动滚 .adj-list（带惯性），整次手势无论后面怎么摆都不调值；
     · 横向需 ≥12px 且 >纵向×1.8 才进入拖动；
     · 基本没动的轻点（≤10px）在 touchend 按落点直接设值并派发 input，轨道填充与数值同步。
     鼠标不经过此路径，保持原生 range 点击/拖动。 */
  (function bindPreciseRangeTouch() {
    let td = null;
    let compatMouseGuard = 0;
    const swallowCompatMouse = (e) => {
      if (performance.now() < compatMouseGuard && e.target.closest && e.target.closest('input.range')) {
        e.preventDefault(); e.stopImmediatePropagation();
      }
    };
    ['mousedown', 'mouseup', 'click'].forEach((type) => PHONE.addEventListener(type, swallowCompatMouse, true));
    function findTouch(list, id) {
      if (!list) return null;
      for (let i = 0; i < list.length; i++) if (list[i].identifier === id) return list[i];
      return null;
    }
    function setRangeFromTouchX(d, clientX) {
      const input = d.input;
      const usable = Math.max(1, d.rect.width - d.inset * 2);
      const ratio = Math.max(0, Math.min(1, (clientX - d.rect.left - d.inset) / usable));
      const raw = d.min + (d.max - d.min) * ratio;
      const dec = ((String(d.step).split('.')[1]) || '').length;
      let val = d.min + Math.round((raw - d.min) / d.step) * d.step;
      val = +Math.max(d.min, Math.min(d.max, val)).toFixed(dec);
      if (+input.value !== val) {
        input.value = String(val);
        input.dispatchEvent(new Event('input', { bubbles: true }));
      }
    }
    PHONE.addEventListener('touchstart', (e) => {
      if (td || !photo || e.touches.length !== 1) return;
      const input = e.target.closest && e.target.closest('input.range');
      if (!input) return;
      cancelAnimationFrame(glideRaf);
      const t = e.changedTouches[0];
      td = {
        id: t.identifier, input, sx: t.clientX, sy: t.clientY, lastY: t.clientY, lastT: performance.now(), vel: 0,
        rect: input.getBoundingClientRect(), min: +input.min, max: +input.max, step: +input.step || 1,
        inset: input.closest('.adj-row') ? 7.5 : 9, mode: 'pending', t: performance.now(), scrollEl: null, scrollStart: 0,
      };
      compatMouseGuard = performance.now() + 700;
      if (e.cancelable) e.preventDefault();
      e.stopPropagation();
    }, { capture: true, passive: false });
    window.addEventListener('touchmove', (e) => {
      if (!td) return;
      const t = findTouch(e.changedTouches, td.id) || findTouch(e.touches, td.id);
      if (!t) return;
      const now = performance.now(), dx = t.clientX - td.sx, dy = t.clientY - td.sy, ax = Math.abs(dx), ay = Math.abs(dy);
      if (td.mode === 'pending') {
        if (ay > 5 && ay >= ax * .55) {
          td.mode = 'scroll'; td.scrollEl = td.input.closest('.adj-list');
          td.scrollStart = td.scrollEl ? td.scrollEl.scrollTop : 0;
        } else if (ax >= 12 && ax > ay * 1.8) {
          td.mode = 'drag';
        } else {
          if (e.cancelable) e.preventDefault();
          e.stopPropagation();
          return;
        }
      }
      if (td.mode === 'scroll') {
        // 手指上滑 → dy<0 → scrollTop 增大（内容向上走），与原生列表方向一致；追色页无滚动容器则只保证不改数值。
        if (td.scrollEl) {
          const dt = Math.max(1, now - td.lastT);
          td.vel = (t.clientY - td.lastY) / dt;
          td.scrollEl.scrollTop = td.scrollStart - dy;
        }
      } else {
        setRangeFromTouchX(td, t.clientX);
      }
      td.lastY = t.clientY; td.lastT = now;
      if (e.cancelable) e.preventDefault();
      e.stopPropagation();
    }, { capture: true, passive: false });
    const endTouch = (e) => {
      if (!td) return;
      const t = findTouch(e.changedTouches, td.id);
      if (!t) return;
      const d = td; td = null;
      if (d.mode === 'pending' && e.type === 'touchend') {
        const moved = Math.hypot(t.clientX - d.sx, t.clientY - d.sy);
        if (moved <= 10 && performance.now() - d.t < 650) setRangeFromTouchX(d, t.clientX);
      }
      if (e.cancelable) e.preventDefault();
      e.stopPropagation();
    };
    window.addEventListener('touchend', endTouch, { capture: true, passive: false });
    window.addEventListener('touchcancel', endTouch, { capture: true, passive: false });
  })();
  function fmtParam(p, v) {
    const n = +v || 0;
    if (p.unit === 'EV') return (n > 0 ? '+' : n < 0 ? '−' : '') + Math.abs(n).toFixed(2) + ' EV';
    const r = Math.round(n);
    return (r > 0 ? '+' : r < 0 ? '−' : '') + Math.abs(r);
  }

  /* ───────── 专业调整参数表 ───────── */
  const CAT_ICON = {
    影调: '<svg class="ic" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor" stroke="none" opacity=".55"/><path d="M12 3.5v17"/></svg>',
    色彩: '<svg class="ic" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 3.5l6 8.5-6 8.5z" fill="currentColor" stroke="none" opacity=".4"/></svg>',
    效果: '<svg class="ic" viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="4"/><path d="M4 15l16-9" stroke-opacity=".6"/></svg>',
    裁剪: '<svg class="ic" viewBox="0 0 24 24"><path d="M6.5 3v14.5H21"/><path d="M3 6.5h14.5V21"/></svg>',
  };
  const ADJ = {
    影调: [
      { key: 'exposure', name: '曝光', min: -2, max: 2, step: 0.05, unit: 'EV' },
      { key: 'contrast', name: '对比度', min: -100, max: 100, step: 1 },
      { key: 'highlights', name: '高光', min: -100, max: 100, step: 1 },
      { key: 'shadows', name: '阴影', min: -100, max: 100, step: 1 },
      { key: 'whites', name: '白色', min: -100, max: 100, step: 1 },
      { key: 'blacks', name: '黑色', min: -100, max: 100, step: 1 },
    ],
    色彩: [
      { key: 'temp', name: '色温', min: -100, max: 100, step: 1 },
      { key: 'tint', name: '色调', min: -100, max: 100, step: 1 },
      { key: 'vibrance', name: '自然饱和度', min: -100, max: 100, step: 1 },
      { key: 'saturation', name: '饱和度', min: -100, max: 100, step: 1 },
    ],
    效果: [
      { key: 'clarity', name: '清晰度', min: -100, max: 100, step: 1 },
      { key: 'dehaze', name: '去朦胧', min: -100, max: 100, step: 1 },
      { key: 'sharpen', name: '锐化', min: -100, max: 100, step: 1 },
      { key: 'vignette', name: '暗角', min: -100, max: 100, step: 1 },
      { key: 'grain', name: '颗粒', min: -100, max: 100, step: 1 },
    ],
    裁剪: [],
  };
  const PARAM_BY_KEY = {};
  Object.keys(ADJ).forEach((c) => ADJ[c].forEach((p) => { PARAM_BY_KEY[p.key] = p; }));
  const RATIOS = ['自由', '原始', '1:1', '4:5', '5:4', '3:4', '4:3'];
  const TOOLS = [
    { key: 'rotate', name: '旋转', icon: '<svg class="ic" viewBox="0 0 24 24"><path d="M20 12a8 8 0 1 1-2.6-5.9L20 8.5"/><path d="M20 4v4.5h-4.5"/></svg>' },
    { key: 'flipH', name: '翻转', icon: '<svg class="ic" viewBox="0 0 24 24"><path d="M12 4v16"/><path d="M9.5 7L4.5 12l5 5z"/><path d="M14.5 7l5 5-5 5z" stroke-dasharray="2.4 2"/></svg>' },
    { key: 'flipV', name: '镜像', icon: '<svg class="ic" viewBox="0 0 24 24"><path d="M4 12h16"/><path d="M7 9.5L12 4.5l5 5z"/><path d="M7 14.5L12 19.5l5-5z" stroke-dasharray="2.4 2"/></svg>' },
    { key: 'reset', name: '重置', icon: '<svg class="ic" viewBox="0 0 24 24"><path d="M4 12a8 8 0 1 0 2.6-5.9L4 8.5"/><path d="M4 4v4.5h4.5"/></svg>' },
  ];

  /* 界面参数 → 引擎参数（引擎里除曝光 EV 外均为 -1..1 归一化） */
  function engineParams(mask) {
    const a = state.adjust;
    const portrait = photo && photo.profile ? Math.max(0, Math.min(1, photo.profile.portraitScore || 0)) : 0;
    let coldShift = 0;
    if (photo && refProfile && photo.profile) coldShift = Math.max(0, Math.min(1, (-(refProfile.meanB - photo.profile.meanB) - 2) / 8));
    return {
      exposure: a.exposure,
      contrast: a.contrast / 100,
      highlights: a.highlights / 100,
      shadows: a.shadows / 100,
      whites: a.whites / 100,
      blacks: a.blacks / 100,
      temp: a.temp / 100,
      tint: a.tint / 100,
      vibrance: a.vibrance / 100,
      saturation: a.saturation / 100,
      clarity: a.clarity / 100,
      dehaze: a.dehaze / 100,
      sharpen: a.sharpen / 100,
      vignette: a.vignette / 100,
      grain: a.grain / 100,
      skinMask: mask,
      skinProtect: state.skinProtect ? SKIN_PROTECT : 0,
      portraitScore: portrait,
      coldShift: coldShift,
      skinLift: 0.040 * portrait * (1 - 0.9 * coldShift),
      skinDesat: 0.12 * portrait,
    };
  }

  /* ───────── 图片分析（片库参考图 & 待调色照片共用） ───────── */
  function analyzeImage(img) {
    const iw = img.naturalWidth || img.width, ih = img.naturalHeight || img.height;
    const s = Math.min(1, ANALYSIS_MAX / Math.max(iw, ih));
    const w = Math.max(8, Math.round(iw * s)), h = Math.max(8, Math.round(ih * s));
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    const ctx = c.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(img, 0, 0, w, h);
    return E.analyze(ctx.getImageData(0, 0, w, h));
  }
  function getRef(id) {
    if (refCache[id]) return Promise.resolve(refCache[id]);
    const item = findRefItem(id);
    if (!item) return Promise.reject(new Error('未找到参考图'));
    if (item.temp && item.profile) {
      const entry = { profile: item.profile }; refCache[id] = entry; return Promise.resolve(entry);
    }
    const p = loadImage(item.src).then((img) => {
      const profile = analyzeImage(img);
      // 参考图只用于统计画像；统计后立刻丢弃整张解码位图，样式条再滚动也不会常驻多张大图。
      try { img.src = ''; } catch (_) { /* noop */ }
      const entry = { profile };
      refCache[id] = entry; return entry;
    }).catch((err) => { delete refCache[id]; throw err; });
    refCache[id] = p; return p;
  }

  /* ───────── 几何：旋转 / 翻转 / 裁剪比例 / 裁剪窗位置 ───────── */
  function cropFrac(orientedW, orientedH, ratio) {
    if (ratio === '自由' || ratio === '原始') return { w: 1, h: 1 };
    const parts = ratio.split(':'), target = parts[0] / parts[1], ar = orientedW / orientedH;
    if (ar > target) return { w: target / ar, h: 1 };
    return { w: 1, h: ar / target };
  }
  /* 自由 / 原始 / 固定比例都从整图内可缩放的真实矩形出发：
     自由 = 任意宽高；原始 = 锁定原图宽高比；固定比例 = 锁定目标宽高比。 */
  const MIN_CROP = 0.12; // 归一化最小边（约 76×108 像素 @640×900）
  function centeredCrop(orientedW, orientedH, ratio) {
    if (ratio === '自由' || ratio === '原始') return { x: 0, y: 0, w: 1, h: 1 };
    const f = cropFrac(orientedW, orientedH, ratio);
    return { x: (1 - f.w) / 2, y: (1 - f.h) / 2, w: f.w, h: f.h };
  }
  function ensureCropRect() {
    if (!photo) return { x: 0, y: 0, w: 1, h: 1 };
    if (!state.cropRect) {
      const od = orientedDims(photo.img, state.rotate);
      state.cropRect = centeredCrop(od[0], od[1], state.ratio);
    }
    return state.cropRect;
  }
  // 锁定比例在归一化空间的宽高比 k = w/h；自由模式返回 null。原始比例对应 k=1（归一化后长宽同比例变化）。
  function lockRatioK(orientedW, orientedH, ratio) {
    if (ratio === '自由') return null;
    if (ratio === '原始') return 1;
    const parts = ratio.split(':');
    return (parts[0] / parts[1]) * (orientedH / orientedW);
  }
  const clampCropVal = (v, lo, hi) => Math.min(Math.max(v, lo), Math.max(lo, hi));
  /* 以旧矩形 orig 为基准，按手柄方向（n/s/e/w 组合）与指针增量 ddx/ddy（归一化）计算新矩形。
     固定比例时锁 k，对角手柄锚定对角，左右边手柄保持垂直中心，上下边手柄保持水平中心。 */
  function resizeCropRect(orig, handle, ddx, ddy, k) {
    const sx = handle.includes('e') ? 1 : handle.includes('w') ? -1 : 0;
    const sy = handle.includes('s') ? 1 : handle.includes('n') ? -1 : 0;
    const anchorX = sx > 0 ? orig.x : sx < 0 ? orig.x + orig.w : orig.x;
    const anchorY = sy > 0 ? orig.y : sy < 0 ? orig.y + orig.h : orig.y;
    const maxWbound = sx > 0 ? 1 - anchorX : sx < 0 ? anchorX : orig.w;
    const maxHbound = sy > 0 ? 1 - anchorY : sy < 0 ? anchorY : orig.h;
    if (k == null) {
      const w = sx ? clampCropVal(orig.w + sx * ddx, MIN_CROP, maxWbound) : orig.w;
      const h = sy ? clampCropVal(orig.h + sy * ddy, MIN_CROP, maxHbound) : orig.h;
      return { x: sx > 0 ? anchorX : sx < 0 ? anchorX - w : orig.x, y: sy > 0 ? anchorY : sy < 0 ? anchorY - h : orig.y, w, h };
    }
    if (sx && sy) {
      const rawW = orig.w + sx * ddx, rawH = orig.h + sy * ddy;
      const maxW = Math.max(0.02, Math.min(maxWbound, maxHbound * k));
      const minW = Math.min(maxW, Math.max(MIN_CROP, MIN_CROP * k));
      // 指针的斜向拖动：以位移更大的轴为主，另一轴按锁定比例联动（只横向或只纵向拖也能自然缩放）
      const wantW = Math.abs(ddx) >= Math.abs(ddy) ? rawW : rawH * k;
      const w = clampCropVal(wantW, minW, maxW), h = w / k;
      return { x: sx > 0 ? anchorX : anchorX - w, y: sy > 0 ? anchorY : anchorY - h, w, h };
    }
    if (sx) { // e / w 边：固定对侧竖边，水平中心不变
      const cy = orig.y + orig.h / 2;
      const maxW = Math.max(0.02, Math.min(maxWbound, 2 * Math.min(cy, 1 - cy) * k));
      const minW = Math.min(maxW, Math.max(MIN_CROP, MIN_CROP * k));
      const w = clampCropVal(orig.w + sx * ddx, minW, maxW), h = w / k;
      return { x: sx > 0 ? anchorX : anchorX - w, y: cy - h / 2, w, h };
    }
    // n / s 边：固定对侧横边，垂直中心不变
    const cx = orig.x + orig.w / 2;
    const maxH = Math.max(0.02, Math.min(maxHbound, 2 * Math.min(cx, 1 - cx) / k));
    const minH = Math.min(maxH, Math.max(MIN_CROP, MIN_CROP / k));
    const h = clampCropVal(orig.h + sy * ddy, minH, maxH), w = h * k;
    return { x: cx - w / 2, y: sy > 0 ? anchorY : anchorY - h, w, h };
  }
  function orientedDims(img, rotate) {
    const iw = img.naturalWidth || img.width, ih = img.naturalHeight || img.height;
    return rotate % 180 === 0 ? [iw, ih] : [ih, iw];
  }
  function drawOriented(img, rotate, flipH, flipV, maxEdge) {
    const od = orientedDims(img, rotate), ow = od[0], oh = od[1];
    const s = Math.min(1, maxEdge / Math.max(ow, oh));
    const w = Math.max(1, Math.round(ow * s)), h = Math.max(1, Math.round(oh * s));
    const c = document.createElement('canvas'); c.width = w; c.height = h;
    const ctx = c.getContext('2d');
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = 'high';
    ctx.translate(w / 2, h / 2);
    if (rotate) ctx.rotate(rotate * Math.PI / 180);
    ctx.scale(flipH ? -1 : 1, flipV ? -1 : 1);
    const iw = img.naturalWidth || img.width, ih = img.naturalHeight || img.height;
    ctx.drawImage(img, -iw * s / 2, -ih * s / 2, iw * s, ih * s);
    return c;
  }
  function cropCanvas(oriented, rect) {
    const sx = Math.round(rect.x * oriented.width), sy = Math.round(rect.y * oriented.height);
    const sw = Math.max(1, Math.min(oriented.width - sx, Math.round(rect.w * oriented.width)));
    const sh = Math.max(1, Math.min(oriented.height - sy, Math.round(rect.h * oriented.height)));
    const c = document.createElement('canvas'); c.width = sw; c.height = sh;
    c.getContext('2d').drawImage(oriented, sx, sy, sw, sh, 0, 0, sw, sh);
    return c;
  }

  /* ───────── 预览源 / 肤色蒙版 / 画布尺寸 ───────── */
  function getOrientedPreview() {
    const key = photo.uid + '|' + state.rotate + '|' + (state.flipH ? 1 : 0) + (state.flipV ? 1 : 0);
    if (!orientedCache || orientedCache.key !== key) {
      orientedCache = { key, canvas: drawOriented(photo.img, state.rotate, state.flipH, state.flipV, PREVIEW_MAX) };
    }
    return orientedCache.canvas;
  }
  function isCropping() {
    return state.tab === 'edit' && state.cat === '裁剪';
  }
  /* 裁剪框：直接使用 state.cropRect（归一化 x/y/w/h），显示为相对整图的百分比 */
  function updateCropOverlay() {
    const fr = $('#cropFrame');
    if (!fr || !photo) return;
    const r = ensureCropRect();
    fr.style.left = (r.x * 100).toFixed(3) + '%';
    fr.style.top = (r.y * 100).toFixed(3) + '%';
    fr.style.width = (r.w * 100).toFixed(3) + '%';
    fr.style.height = (r.h * 100).toFixed(3) + '%';
  }
  function buildPreviewSource() {
    if (!photo) return;
    const oriented = getOrientedPreview();
    // 裁剪模式下主图显示整张图（框出裁剪范围，可拖动）；其余模式显示裁剪后的成片预览
    const cropping = isCropping() && !state.collapsed;
    const rect = cropping ? { x: 0, y: 0, w: 1, h: 1 } : ensureCropRect();
    const cropped = cropCanvas(oriented, rect);
    const w = cropped.width, h = cropped.height;
    const data = cropped.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, w, h).data;
    prevSrc = { data, w, h }; prevW = w; prevH = h;
    prevMask = E.skinMask(data, w, h);
    VIEW.width = w; VIEW.height = h; ORIG.width = w; ORIG.height = h;
    ORIG.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(data), w, h), 0, 0);
    updateCropSize();
    updateCropOverlay();
  }
  /* ───────── 主图独立放大镜：倍率/平移属于查看状态，不参与 LUT、参数复位、分页、开合面板的重建 ───────── */
  const ZOOM_MAX = 4.5;
  let zoomSmoothTimer = 0;
  function zoomWrapSize() {
    return { w: Math.max(1, parseFloat(WRAP.style.width) || WRAP.clientWidth || 1), h: Math.max(1, parseFloat(WRAP.style.height) || WRAP.clientHeight || 1) };
  }
  function clampZoomState() {
    state.zoom = Math.max(1, Math.min(ZOOM_MAX, +state.zoom || 1));
    if (state.zoom <= 1.001) { state.zoom = 1; state.zoomX = 0; state.zoomY = 0; return; }
    const { w, h } = zoomWrapSize();
    const mx = w * (state.zoom - 1) / 2, my = h * (state.zoom - 1) / 2;
    state.zoomX = Math.max(-mx, Math.min(mx, +state.zoomX || 0));
    state.zoomY = Math.max(-my, Math.min(my, +state.zoomY || 0));
  }
  function applyPhotoZoom(animate) {
    if (!ZOOM) return;
    const cropView = !!photo && isCropping() && !state.collapsed;
    if (!photo || cropView) {
      // 裁剪手柄必须对应原始整图坐标：仅暂时隐藏查看倍率，不改写 state；离开裁剪立即恢复。
      ZOOM.style.transform = 'translate3d(0px,0px,0) scale(1)';
      ZOOM.classList.remove('smooth');
      PHONE.classList.remove('view-zoomed');
      return;
    }
    clampZoomState();
    const on = state.zoom > 1.001;
    ZOOM.style.transform = 'translate3d(' + state.zoomX.toFixed(2) + 'px,' + state.zoomY.toFixed(2) + 'px,0) scale(' + state.zoom.toFixed(4) + ')';
    ZOOM.classList.toggle('smooth', !!animate);
    clearTimeout(zoomSmoothTimer);
    if (animate) zoomSmoothTimer = setTimeout(() => ZOOM.classList.remove('smooth'), 260);
    PHONE.classList.toggle('view-zoomed', on);
  }
  function zoomAroundPoint(nextZoom, clientX, clientY, animate) {
    if (!photo || (isCropping() && !state.collapsed)) return;
    const z = Math.max(1, Math.min(ZOOM_MAX, +nextZoom || 1));
    const r = WRAP.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    const offX = clientX - (r.left + r.width / 2), offY = clientY - (r.top + r.height / 2);
    const prevZoom = Math.max(1, +state.zoom || 1);
    const localX = (offX - state.zoomX) / prevZoom, localY = (offY - state.zoomY) / prevZoom;
    state.zoom = z;
    state.zoomX = z <= 1.001 ? 0 : offX - localX * z;
    state.zoomY = z <= 1.001 ? 0 : offY - localY * z;
    applyPhotoZoom(!!animate);
  }
  function panZoomBy(dx, dy) {
    if (state.zoom <= 1.001) return;
    state.zoomX += dx; state.zoomY += dy;
    applyPhotoZoom(false);
  }
  /* 主图舞台：绝对铺满主框，底部 padding 留出展开的面板（--sheet-h）；按内容区算等比尺寸，收起面板时照片随之放大 */
  function layoutPhoto() {
    if (!prevW) return;
    const box = STAGE.getBoundingClientRect();
    const cs = getComputedStyle(STAGE);
    // 底部留白按目标值算（展开：面板高度 + 12；收起：0），避免 padding 过渡动画期间读到中间值把照片算小
    const padT = parseFloat(cs.paddingTop) || 0;
    const padB = (state.collapsed ? 0 : (sheetH || 0)) + 12;
    const availW = Math.max(120, box.width);
    const availH = Math.max(120, box.height - padT - padB - 2);
    const s = Math.min(availW / prevW, availH / prevH);
    WRAP.style.width = Math.round(prevW * s) + 'px';
    WRAP.style.height = Math.round(prevH * s) + 'px';
    // 布局改变（展开/收起、旋转、换类别）只重新夹取平移边界，不把用户放大倍率重置回 1。
    applyPhotoZoom(false);
  }
  function updateCropSize() {
    const el = $('#cropSize');
    if (!photo) { el.textContent = '—'; exportDims = null; return; }
    const od = orientedDims(photo.img, state.rotate);
    const s = Math.min(1, EXPORT_MAX / Math.max(od[0], od[1]));
    const r = ensureCropRect();
    const w = Math.max(1, Math.round(od[0] * s * r.w)), h = Math.max(1, Math.round(od[1] * s * r.h));
    exportDims = { w, h };
    el.textContent = w + ' × ' + h;
  }
  /* 量面板高度同步给舞台（--sheet-h）；空状态 / 收起时面板不占位 */
  function measureSheet() {
    if (!photo || PHONE.classList.contains('empty')) return;
    const h = SHEET.offsetHeight;
    if (h > 60 && h !== sheetH) sheetH = h;
  }
  function applySheetSpace() {
    PHONE.style.setProperty('--sheet-h', state.collapsed ? '0px' : (sheetH || 0) + 'px');
  }
  if (typeof ResizeObserver === 'function') {
    try {
      new ResizeObserver(() => {
        if (!active || !photo) return;
        const before = sheetH; measureSheet();
        if (!state.collapsed && sheetH !== before) { applySheetSpace(); layoutPhoto(); }
      }).observe(SHEET);
    } catch (_) { /* noop */ }
  }

  /* ───────── 渲染 ───────── */
  let rafPending = false;
  function scheduleRender() {
    if (rafPending) return;
    rafPending = true;
    requestAnimationFrame(() => { rafPending = false; renderNow(); });
  }
  function renderNow() {
    if (!lut || !prevSrc) return;
    const out = E.applyImageData(prevSrc.data, prevW, prevH, lut, N, engineParams(prevMask));
    VIEW.getContext('2d').putImageData(new ImageData(out, prevW, prevH), 0, 0);
  }
  let IDENTITY = null;
  function identityLut() {
    if (!IDENTITY) {
      const z = new Float32Array(N * N * N * 3);
      IDENTITY = E.blendLut({ size: N, luma: z, chroma: z, style: z }, 0, 0);
    }
    return IDENTITY;
  }
  function rebuildLut() {
    if (!cubes) { lut = identityLut(); return; }
    lut = E.blendLut(cubes, state.luma, state.chroma);
  }
  function updateLookChip() {
    const lo = $('#lumaOut'), co = $('#chromaOut');
    lo.textContent = Math.round(state.luma * 100) + '%';
    co.textContent = Math.round(state.chroma * 100) + '%';
    lo.classList.toggle('nonzero', Math.abs(state.luma - DEF_LUMA) > 1e-6);
    co.classList.toggle('nonzero', Math.abs(state.chroma - DEF_CHROMA) > 1e-6);
  }

  /* ───────── 纵向拖滑（鼠标按住参数名/空白上下拖滚动调整列表；触摸原生、滚轮照常） ───────── */
  function enableDragScrollY(el) {
    if (!el) return;
    let st = null;
    el.addEventListener('pointerdown', (e) => {
      if (e.pointerType === 'touch' || e.button !== 0) return;
      if (e.target.closest('input, button, a, select, textarea')) return;
      if (el.scrollHeight <= el.clientHeight + 1) return;
      st = { id: e.pointerId, y: e.clientY, top: el.scrollTop, moved: false };
    });
    window.addEventListener('pointermove', (e) => {
      if (!st || e.pointerId !== st.id) return;
      const dy = e.clientY - st.y;
      if (!st.moved && Math.abs(dy) > 5) { st.moved = true; el.classList.add('dragging'); }
      if (st.moved) { el.scrollTop = st.top - dy; e.preventDefault(); }
    });
    const end = (e) => {
      if (!st || (e && e.pointerId !== st.id)) return;
      if (st.moved) {
        el.dataset.justDragged = '1';
        setTimeout(() => { delete el.dataset.justDragged; }, 80);
      }
      st = null; el.classList.remove('dragging');
    };
    window.addEventListener('pointerup', end);
    window.addEventListener('pointercancel', end);
    el.addEventListener('click', (e) => {
      if (el.dataset.justDragged) { e.preventDefault(); e.stopImmediatePropagation(); }
    }, true);
  }
  // 横向列表的滚轮横滚（鼠标滚轮在参考卡 / 分类 / 比例条上横向滚动）
  ['#styleStrip', '#catRow', '#ratioRow'].forEach((sel) => {
    const el = $(sel); if (!el) return;
    el.addEventListener('wheel', (e) => {
      if (el.scrollWidth <= el.clientWidth + 1) return;
      if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) { el.scrollLeft += e.deltaY; e.preventDefault(); }
    }, { passive: false });
  });

  /* ───────── 片库参考图选择 ───────── */
  let refFlashTimer = 0;
  function revealActiveRef() {
    const strip = $('#styleStrip'); if (!strip) return;
    const card = strip.querySelector('.style-card.on'); if (!card) return;
    const sr = strip.getBoundingClientRect(), cr = card.getBoundingClientRect();
    if (cr.left < sr.left + 2 || cr.right > sr.right - 2) {
      const target = Math.max(0, Math.min(strip.scrollWidth - strip.clientWidth, strip.scrollLeft + (cr.left - sr.left) - (sr.width - cr.width) / 2));
      try { strip.scrollTo({ left: target, behavior: reducedMotion() ? 'auto' : 'smooth' }); } catch (_) { strip.scrollLeft = target; }
    }
    strip.querySelectorAll('.style-card.just-picked').forEach((c) => c.classList.remove('just-picked'));
    card.classList.add('just-picked');
    clearTimeout(refFlashTimer);
    refFlashTimer = setTimeout(() => { if (card.isConnected) card.classList.remove('just-picked'); }, 2000);
  }
  async function chooseRef(id, opts) {
    const chosen = id ? findRefItem(id) : null;
    if (!chosen) return;
    state.refId = id;
    renderStrip(); renderLibGrid(); updateLookChip();
    requestAnimationFrame(revealActiveRef);
    try {
      const entry = await getRef(id);
      if (state.refId !== id) return;
      if (!photo) return;
      refProfile = entry.profile;
      cubes = E.buildCubes(photo.profile, entry.profile, N);
      rebuildLut();
      renderNow();
      if (state.autoStrength) applyAutoStrength(false);
      if (opts && opts.toast) toast('已用' + (chosen.temp ? '相册临时参考' : '片库照片') + '「' + chosen.name + '」追色');
    } catch (err) {
      console.error(err); toast('参考图读取失败');
    }
  }
  function renderStrip() {
    const strip = $('#styleStrip');
    const list = (state.sub === 'all' ? extraRefs : []).concat(state.lib.filter((x) => state.sub === 'all' || FAV[x.id]));
    if (!list.length) {
      strip.innerHTML = '<div class="skeleton-label">' + (state.lib.length ? '还没有收藏照片' : '片库还没有照片，先去片库导入几张，才能选参考') + '</div>';
      return;
    }
    strip.innerHTML = list.map((x) =>
      `<button type="button" class="style-card${x.id === state.refId ? ' on' : ''}" data-ref="${x.id}" aria-label="参考风格：${x.name}">` +
        `<img src="${x.src}" alt="" draggable="false">` +
        (x.temp ? '<span class="temp-badge">相册</span>' : '') +
        (FAV[x.id] ? '<span class="fav"><svg class="ic" viewBox="0 0 24 24"><path d="M12 20s-7-4.3-7-9.3A4 4 0 0 1 12 8a4 4 0 0 1 7 2.7c0 5-7 9.3-7 9.3z"/></svg></span>' : '') +
        '<span class="pick"><svg class="ic" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></span>' +
      '</button>'
    ).join('');
  }
  function renderLibGrid() {
    $('#libGrid').innerHTML = extraRefs.concat(state.lib).map((x) =>
      `<button type="button" class="lib-card${x.id === state.refId ? ' on' : ''}" data-ref="${x.id}" aria-label="参考风格：${x.name}">` +
        `<img src="${x.src}" alt="" draggable="false">` +
        (x.temp ? '<span class="temp-badge">相册</span>' : '') +
        '<span class="pick"><svg class="ic" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></span>' +
      '</button>'
    ).join('');
  }
  function updateCounts() {
    $('#cntAll').textContent = state.lib.length;
    $('#cntFav').textContent = state.lib.filter((x) => FAV[x.id]).length;
    syncTabInk(SUBTABS, false);
  }

  /* ───────── 追色来源胶囊 / 调整分类胶囊：共享的一枚果冻滑块 ─────────
     与底栏指示器同一套语言：从旧按钮位置滑到新按钮，中段拉长、末段轻压回弹；切换时不再瞬间变色跳变。 */
  function ensureTabInk(container) {
    let ink = null;
    for (const c of container.children) if (c.classList && c.classList.contains('tab-ink')) { ink = c; break; }
    if (!ink) {
      ink = document.createElement('span'); ink.className = 'tab-ink'; ink.setAttribute('aria-hidden', 'true');
      container.insertBefore(ink, container.firstChild);
    }
    return ink;
  }
  function syncTabInk(container, animate) {
    if (!container) return;
    const active = container.querySelector('.active');
    if (!active) return;
    const ink = ensureTabInk(container);
    const x = active.offsetLeft, w = active.offsetWidth;
    const prev = ink._pos;
    ink.style.width = w + 'px';
    ink.style.transform = 'translate3d(' + x + 'px,0,0)';
    ink.style.opacity = '1';
    ink._pos = { x, w };
    if (!animate || !prev || reducedMotion() || typeof ink.animate !== 'function') return;
    const dx = x - prev.x;
    if (Math.abs(dx) < .5 && Math.abs(w - prev.w) < .5) return;
    const grow = dx === 0 ? .10 : .17;
    const w1 = (prev.w + (w - prev.w) * .55) * (1 + grow);
    ink.animate([
      { transform: 'translate3d(' + prev.x + 'px,0,0)', width: prev.w + 'px', offset: 0 },
      { transform: 'translate3d(' + (prev.x + dx * .56) + 'px,0,0)', width: w1 + 'px', offset: .48 },
      { transform: 'translate3d(' + (x + dx * .065) + 'px,0,0)', width: (w * .93) + 'px', offset: .82 },
      { transform: 'translate3d(' + x + 'px,0,0)', width: w + 'px', offset: 1 },
    ], { duration: 540, easing: 'cubic-bezier(.28,.72,.22,1)' });
  }
  function updateEmptyHint() {
    const go = $('#goLibBtn'); if (go) go.hidden = state.lib.length > 0;
  }

  $('#styleStrip').addEventListener('click', (e) => {
    const b = e.target.closest('[data-ref]');
    if (b) chooseRef(b.dataset.ref);
  });
  $$('.rtab').forEach((t) => t.addEventListener('click', () => {
    state.sub = t.dataset.sub;
    $$('.rtab').forEach((x) => x.classList.toggle('active', x === t));
    renderStrip();
    syncTabInk(SUBTABS, true);
  }));
  $('#openLibBtn').addEventListener('click', () => { renderLibGrid(); $('#libLayer').hidden = false; });
  $('#libClose').addEventListener('click', () => { $('#libLayer').hidden = true; });
  $('#libScrim').addEventListener('click', () => { $('#libLayer').hidden = true; });
  $('#libGrid').addEventListener('click', (e) => {
    const b = e.target.closest('[data-ref]');
    if (!b) return;
    $('#libLayer').hidden = true;
    chooseRef(b.dataset.ref);
  });
  enableDragScrollY($('#adjList'));

  /* ───────── 光感 / 色感滑杆 ───────── */
  if (!$('.auto-actions')) {
    const autoHtml =
    '<div class="auto-actions" role="group" aria-label="追色快捷">' +
      '<button type="button" id="autoStrengthBtn" class="auto-pill" aria-label="自动匹配强度" title="自动匹配强度" aria-pressed="false">自动</button>' +
      '<button type="button" id="skinToggleBtn" class="auto-pill on" aria-label="肤色优化" title="肤色优化" aria-pressed="true">肤色</button>' +
      '<button type="button" id="pickRefBtn" class="auto-pill" aria-label="从相册临时选参考" title="从相册临时选参考">相册</button>' +
      '<button type="button" id="formatBtn" class="auto-pill" aria-label="导出格式" title="点击切换 PNG / JPG">PNG</button>' +
    '</div>';
    const openLibBtn = $('#openLibBtn');
    if (openLibBtn) openLibBtn.insertAdjacentHTML('beforebegin', autoHtml);
    else { const subtabs = $('.subtabs'); if (subtabs) subtabs.insertAdjacentHTML('beforeend', autoHtml); }
  }
  const refInput = document.createElement('input');
  refInput.type = 'file'; refInput.accept = 'image/*'; refInput.id = 'refInput'; refInput.hidden = true;
  root.appendChild(refInput);
  const lumaRange = $('#lumaRange'), chromaRange = $('#chromaRange');
  function syncAutoActions() {
    const au = $('#autoStrengthBtn'), sk = $('#skinToggleBtn'), fm = $('#formatBtn');
    if (au) { au.classList.toggle('on', !!state.autoStrength); au.setAttribute('aria-pressed', state.autoStrength ? 'true' : 'false'); }
    if (sk) { sk.classList.toggle('on', !!state.skinProtect); sk.setAttribute('aria-pressed', state.skinProtect ? 'true' : 'false'); }
    if (fm) fm.textContent = state.exportFormat === 'jpeg' ? 'JPG' : 'PNG';
  }
  function autoStrengthValues() {
    if (!photo) return { luma: DEF_LUMA, chroma: DEF_CHROMA, portrait: 0 };
    const p = Math.max(0, Math.min(1, (photo.profile && photo.profile.portraitScore) || 0));
    const srcC = photo.profile && photo.profile.meanChroma != null ? photo.profile.meanChroma : Math.hypot((photo.profile && photo.profile.meanA) || 0, (photo.profile && photo.profile.meanB) || 0);
    const lowColor = 1 - Math.max(0, Math.min(1, (srcC - 3) / 9));
    const luma = Math.max(.55, Math.min(.82, .72 - .12 * p));
    // v0.23：仅高置信人像的色感档额外+4%（88→92、93→96），建筑/风景维持89%不推过参考彩度。
    const portraitBoost = .04 * Math.max(0, Math.min(1, (p - .35) / .65));
    const chroma = Math.max(.72, Math.min(1, .90 - .06 * p + .07 * lowColor + portraitBoost));
    return { luma: Math.round(luma * 100) / 100, chroma: Math.round(chroma * 100) / 100, portrait: p, lowColor: lowColor };
  }
  function applyAutoStrength(showToast) {
    if (!photo || !cubes) { if (showToast !== false) toast('先导入一张照片，并选一张参考图再自动匹配'); return false; }
    const rec = autoStrengthValues();
    state.luma = rec.luma; state.chroma = rec.chroma; state.autoStrength = true;
    lumaRange.value = String(Math.round(state.luma * 100)); chromaRange.value = String(Math.round(state.chroma * 100));
    paintRange(lumaRange); paintRange(chromaRange);
    updateLookChip(); rebuildLut(); scheduleRender(); syncAutoActions();
    if (showToast !== false) toast('自动匹配：光感 ' + Math.round(state.luma * 100) + '% · 色感 ' + Math.round(state.chroma * 100) + '% · ' + (rec.portrait > .35 ? '人像保守' : '风格优先'));
    return true;
  }
  function applyStrength(which, value, silent) {
    if (which === 'luma') { state.luma = value; lumaRange.value = Math.round(value * 100); paintRange(lumaRange); }
    else { state.chroma = value; chromaRange.value = Math.round(value * 100); paintRange(chromaRange); }
    updateLookChip(); rebuildLut(); scheduleRender();
    if (!silent) toast((which === 'luma' ? '光感' : '色感') + '已复位到默认 ' + Math.round(value * 100) + '%');
  }
  lumaRange.addEventListener('input', () => {
    state.autoStrength = false; syncAutoActions();
    state.luma = +lumaRange.value / 100;
    paintRange(lumaRange); updateLookChip(); rebuildLut(); scheduleRender();
  });
  chromaRange.addEventListener('input', () => {
    state.autoStrength = false; syncAutoActions();
    state.chroma = +chromaRange.value / 100;
    paintRange(chromaRange); updateLookChip(); rebuildLut(); scheduleRender();
  });
  $('#lumaOut').addEventListener('click', () => applyStrength('luma', DEF_LUMA));
  $('#chromaOut').addEventListener('click', () => applyStrength('chroma', DEF_CHROMA));
  $('#autoStrengthBtn').addEventListener('click', () => applyAutoStrength(true));
  $('#skinToggleBtn').addEventListener('click', () => {
    state.skinProtect = !state.skinProtect; syncAutoActions();
    scheduleRender();
    toast(state.skinProtect ? '肤色优化已开启 · 暖调参考下保护肤色' : '肤色优化已关闭 · 肤色完整参与追色');
  });
  $('#formatBtn').addEventListener('click', () => {
    state.exportFormat = state.exportFormat === 'jpeg' ? 'png' : 'jpeg'; syncAutoActions();
    toast('导出格式：' + (state.exportFormat === 'jpeg' ? 'JPEG 93% · 体积更小' : '无损 PNG · 原尺寸'));
  });
  $('#pickRefBtn').addEventListener('click', () => refInput.click());
  refInput.addEventListener('change', async (e) => {
    const file = e.target.files && e.target.files[0]; e.target.value = '';
    if (!file) return;
    const url = URL.createObjectURL(file); let img = null;
    try {
      img = await loadImage(url);
      const profile = analyzeImage(img);
      const id = 'temp-ref-' + Date.now().toString(36) + '-' + (++tempRefSeq);
      const name = String(file.name || '相册参考').replace(/\.[^.]+$/, '').slice(0, 18) || '相册参考';
      extraRefs.unshift({ id, name, src: url, temp: true, profile });
      while (extraRefs.length > 3) {
        const old = extraRefs.pop();
        if (state.refId === old.id) state.refId = null;
        try { URL.revokeObjectURL(old.src); } catch (_) { /* noop */ }
        delete refCache[old.id];
      }
      state.sub = 'all'; $$('.rtab').forEach((t) => t.classList.toggle('active', t.dataset.sub === 'all'));
      syncTabInk(SUBTABS, false);
      await chooseRef(id);
      toast('已临时使用相册参考「' + name + '」· 只分析不入片库');
    } catch (err) {
      try { URL.revokeObjectURL(url); } catch (_) { /* noop */ }
      toast('相册参考读取失败，请换一张图片');
    } finally { if (img) { try { img.src = ''; } catch (_) { /* noop */ } } }
  });

  /* ───────── 调整面板（专业逐项滑杆） ───────── */
  function renderCats() {
    CAT_ROW.innerHTML = Object.keys(ADJ).map((c) =>
      `<button type="button" class="cat${c === state.cat ? ' active' : ''}" data-cat="${c}">${CAT_ICON[c]}${c}</button>`
    ).join('');
    syncTabInk(CAT_ROW, false);
  }
  function updateRow(row) {
    const key = row.dataset.key, p = PARAM_BY_KEY[key];
    const input = $('.range', row), val = $('.adj-val', row), v = +input.value;
    paintRange(input);
    val.textContent = fmtParam(p, v);
    val.classList.toggle('nonzero', Math.abs(v) > 1e-6);
    input.setAttribute('aria-valuetext', fmtParam(p, v));
  }
  function renderAdjList() {
    const list = ADJ[state.cat];
    const box = $('#adjList');
    if (!list || !list.length) { box.innerHTML = ''; return; }
    box.innerHTML = list.map((p) => {
      const v = state.adjust[p.key] || 0;
      return `<div class="adj-row" data-key="${p.key}">` +
        `<div class="adj-head"><span class="adj-name">${p.name}</span>` +
        `<button type="button" class="adj-val" data-reset="${p.key}" title="点击复位${p.name}" aria-label="复位${p.name}">${fmtParam(p, v)}</button></div>` +
        `<input class="range" type="range" data-key="${p.key}" min="${p.min}" max="${p.max}" step="${p.step}" value="${v}" aria-label="${p.name}">` +
      '</div>';
    }).join('');
    $$('.adj-row', box).forEach(updateRow);
    box.scrollTop = 0;
  }
  $('#adjList').addEventListener('input', (e) => {
    const input = e.target.closest('.range'); if (!input) return;
    const key = input.dataset.key;
    state.adjust[key] = +input.value;
    updateRow(input.closest('.adj-row'));
    scheduleRender();
  });
  $('#adjList').addEventListener('click', (e) => {
    const b = e.target.closest('.adj-val'); if (!b) return;
    const key = b.dataset.reset, row = b.closest('.adj-row'), input = $('.range', row), p = PARAM_BY_KEY[key];
    if (+input.value === 0) return;
    state.adjust[key] = 0; input.value = 0; updateRow(row); scheduleRender();
    toast((p ? p.name : '') + ' 已复位');
  });
  function resetCurrentCat() {
    if (state.cat === '裁剪') { resetCrop(); return; }
    const list = ADJ[state.cat] || [];
    list.forEach((p) => { state.adjust[p.key] = 0; });
    renderAdjList(); renderNow();
    toast('已重置' + state.cat + '调整');
  }
  $('#resetEdit').addEventListener('click', resetCurrentCat);

  function updateCropHint() {
    const t = $('#cropHintText');
    if (t) t.textContent = '拖动边角缩放 · 按住框内移动构图';
  }
  function syncEditView() {
    const isCrop = state.cat === '裁剪';
    const wasCropping = PHONE.classList.contains('cropping');
    $$('.edit-view').forEach((v) => v.classList.toggle('active', v.dataset.view === (isCrop ? 'crop' : 'params')));
    const nowCropping = state.tab === 'edit' && isCrop && !state.collapsed;
    PHONE.classList.toggle('crop-cat', nowCropping);
    PHONE.classList.toggle('cropping', nowCropping);
    applyPhotoZoom(false);
    updateCropHint();
    if (wasCropping !== nowCropping) geometryChanged(); // 进入裁剪看整图，离开裁剪看裁好的成片
    else updateCropOverlay();
  }
  function selectCat(cat) {
    if (!cat || !ADJ[cat]) return;
    state.cat = cat;
    // 只切换已有按钮的选中态，保留同一枚指示器做果冻滑动；不重建按钮节点。
    $$('.cat', CAT_ROW).forEach((b) => b.classList.toggle('active', b.dataset.cat === cat));
    syncTabInk(CAT_ROW, true);
    if (cat !== '裁剪') renderAdjList();
    syncEditView();
    if (cat === '裁剪') updateCropSize();
  }
  $('#catRow').addEventListener('click', (e) => {
    const b = e.target.closest('[data-cat]'); if (b) selectCat(b.dataset.cat);
  });

  /* 裁剪视图 */
  function renderRatios() {
    $('#ratioRow').innerHTML = RATIOS.map((r) =>
      `<button type="button" class="ratio${r === state.ratio ? ' active' : ''}" data-ratio="${r}">${r}</button>`
    ).join('');
  }
  function renderTools() {
    $('#toolRow').innerHTML = TOOLS.map((t) =>
      `<button type="button" class="tool" data-tool="${t.key}" aria-label="${t.name}"><span class="t-ico">${t.icon}</span><em>${t.name}</em></button>`
    ).join('');
  }
  function geometryChanged() {
    if (!photo) return;
    buildPreviewSource();
    layoutPhoto();
    renderNow();
  }
  function resetCrop() {
    state.ratio = '自由'; state.rotate = 0; state.flipH = false; state.flipV = false; state.cropRect = null;
    renderRatios(); updateCropHint(); geometryChanged(); toast('已重置裁剪');
  }
  $('#ratioRow').addEventListener('click', (e) => {
    const b = e.target.closest('[data-ratio]'); if (!b) return;
    state.ratio = b.dataset.ratio; state.cropRect = null;
    renderRatios(); updateCropHint(); geometryChanged();
  });
  $('#toolRow').addEventListener('click', (e) => {
    const b = e.target.closest('[data-tool]'); if (!b) return;
    const k = b.dataset.tool;
    if (k === 'rotate') { state.rotate = (state.rotate + 90) % 360; state.cropRect = null; geometryChanged(); }
    else if (k === 'flipH') {
      state.flipH = !state.flipH;
      if (state.cropRect) { const r = state.cropRect; state.cropRect = { x: 1 - (r.x + r.w), y: r.y, w: r.w, h: r.h }; }
      geometryChanged();
    } else if (k === 'flipV') {
      state.flipV = !state.flipV;
      if (state.cropRect) { const r = state.cropRect; state.cropRect = { x: r.x, y: 1 - (r.y + r.h), w: r.w, h: r.h }; }
      geometryChanged();
    }
    else if (k === 'reset') { resetCrop(); return; }
    b.classList.add('done'); setTimeout(() => b.classList.remove('done'), 220);
  });

  /* ───────── 追色 / 调整 分页：标签 + 左右滑动（标签指示条跟手，松手按距离 / 速度吸附） ───────── */
  const tabIndex = () => (state.tab === 'edit' ? 1 : 0);
  const pagerW = () => Math.max(1, PAGER.clientWidth);
  let inkReady = false;
  function setInk(progress, animate) {
    const a = $('.ptab[data-ptab="style"]', PTABS), b = $('.ptab[data-ptab="edit"]', PTABS);
    if (!a || !b) return;
    const p = clamp01(progress);
    INK.classList.toggle('anim', !!animate);
    INK.style.width = (a.offsetWidth + (b.offsetWidth - a.offsetWidth) * p).toFixed(2) + 'px';
    INK.style.transform = 'translate3d(' + (a.offsetLeft + (b.offsetLeft - a.offsetLeft) * p).toFixed(2) + 'px,0,0)';
    if (!inkReady) { inkReady = true; INK.style.opacity = '1'; }
  }
  function applyPageTab(tab) {
    state.tab = tab; PHONE.dataset.tab = tab;
    $$('.ptab', PTABS).forEach((b) => { const on = b.dataset.ptab === tab; b.classList.toggle('active', on); b.setAttribute('aria-selected', on ? 'true' : 'false'); });
    syncEditView();
  }
  function snapPager() {
    const W = pagerW();
    TRACK.classList.remove('dragging');
    TRACK.classList.add('no-anim');
    TRACK.style.transform = 'translate3d(' + (-tabIndex() * W) + 'px,0,0)';
    setInk(tabIndex(), false);
    requestAnimationFrame(() => { if (!pg || !pg.active) TRACK.classList.remove('no-anim'); });
  }
  function setPage(tab, opts) {
    if (tab !== 'style' && tab !== 'edit') return;
    if (state.tab !== tab) applyPageTab(tab);
    const W = pagerW();
    TRACK.classList.remove('dragging');
    if (opts && opts.animate === false || reducedMotion()) {
      snapPager();
      return;
    }
    TRACK.style.transform = 'translate3d(' + (-tabIndex() * W) + 'px,0,0)';
    setInk(tabIndex(), true);
  }
  $$('.ptab', PTABS).forEach((b) => b.addEventListener('click', () => setPage(b.dataset.ptab, { animate: true })));

  /* 手势：横向列表（参考卡 / 分类 / 比例）拖动滚动；拖到尽头继续拖或在其外拖动 → 分页跟手切换 */
  let pg = null, pgClickGuard = 0, glideRaf = 0;
  function glideScroll(el, v, max) {
    cancelAnimationFrame(glideRaf);
    let last = performance.now();
    const step = (now) => {
      const dt = Math.min(32, now - last); last = now;
      const next = Math.max(0, Math.min(max, el.scrollLeft + v * dt));
      el.scrollLeft = next;
      v *= Math.pow(0.94, dt / 16);
      if (Math.abs(v) > 0.03 && next > 0 && next < max) glideRaf = requestAnimationFrame(step);
    };
    glideRaf = requestAnimationFrame(step);
  }
  const clampOffset = (off, W) => (off < 0 ? off * 0.3 : off > W ? W + (off - W) * 0.3 : off);
  function beginPagerDrag(g, e) {
    g.active = true; g.moved = true; g.base = tabIndex() * pagerW();
    TRACK.classList.remove('no-anim');
    TRACK.classList.add('dragging');
    PHONE.classList.add('swiping');
    setInk(g.base / pagerW(), false);
    try { PAGER.setPointerCapture(e.pointerId); } catch (_) { /* noop */ }
  }
  function paintPagerDrag(g) {
    const W = pagerW();
    const dx = g.cx - g.sx;
    // 手指向左拖（dx<0）→ 轨道向左移 → offset 增大，露出右侧的下一页
    g.offset = clampOffset(g.base - dx, W);
    TRACK.style.transform = 'translate3d(' + (-g.offset) + 'px,0,0)';
    setInk(g.offset / W, false);
  }
  function onPagerPointerDown(e) {
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    if (e.target.closest('input')) return;              // 滑杆自己的拖动
    if (state.collapsed) return;
    const scroller = e.target.closest('#styleStrip, #catRow, #ratioRow');
    const inList = !!e.target.closest('#adjList');
    const now = performance.now();
    pg = {
      id: e.pointerId, sx: e.clientX, sy: e.clientY, cx: e.clientX,
      t: now, lastX: e.clientX, lastT: now, vx: 0,
      base: tabIndex() * pagerW(), offset: tabIndex() * pagerW(),
      mode: scroller ? 'scroll' : (inList ? 'list' : 'pager'),
      scroller: scroller || null, scrollStart: scroller ? scroller.scrollLeft : 0,
      maxScroll: scroller ? Math.max(0, scroller.scrollWidth - scroller.clientWidth) : 0,
      moved: false, active: false,
    };
  }
  PAGER.addEventListener('pointerdown', onPagerPointerDown);
  // 面板头左上角的文字标签同样可作为左右滑动的起点（点在「重置」上除外）；
  // 真机上调整页几乎被滑杆铺满，从标签起滑能稳定回到追色而不碰到任何滑杆。
  $('.panel-head').addEventListener('pointerdown', (e) => { if (e.target.closest('#resetEdit')) return; onPagerPointerDown(e); });
  window.addEventListener('pointermove', (e) => {
    const g = pg; if (!g || e.pointerId !== g.id) return;
    const now = performance.now(), dt = now - g.lastT;
    if (dt > 6) { g.vx = (e.clientX - g.lastX) / dt; g.lastX = e.clientX; g.lastT = now; }
    g.cx = e.clientX;
    const dx = e.clientX - g.sx, dy = e.clientY - g.sy;
    if (g.mode === 'scroll') {
      const want = g.scrollStart - dx;
      const clamped = Math.max(0, Math.min(g.maxScroll, want));
      g.scroller.scrollLeft = clamped;
      if (!g.moved && Math.abs(dx) > 5) { g.moved = true; g.scroller.classList.add('dragging'); }
      // v0.23.0：参考/分类/比例条到尽头只做有边界的横向滚动，绝不再把手势移交给整页翻页。
      // 避免滑到参考条末端继续左拖就误切到「调整」页；整页切换仍可在面板空白/标题或文字标签上左右滑。
      if (g.moved && e.cancelable) e.preventDefault();
      return;
    }
    if (g.mode === 'list') {
      if (Math.abs(dy) > 9 && Math.abs(dy) > Math.abs(dx) * 1.1) { pg = null; return; }   // 竖向交给列表原生滚动
      if (Math.abs(dx) > 10 && Math.abs(dx) > Math.abs(dy) * 1.3) { g.sx = e.clientX; g.sy = e.clientY; g.mode = 'pager'; beginPagerDrag(g, e); paintPagerDrag(g); }
      return;
    }
    if (!g.active) {
      if (Math.abs(dx) > 8 && Math.abs(dx) > Math.abs(dy) * 1.15) beginPagerDrag(g, e);
      else return;
    }
    paintPagerDrag(g);
    if (e.cancelable) e.preventDefault();
  });
  function endPager(e) {
    const g = pg; if (!g || (e && e.pointerId !== g.id)) return;
    pg = null;
    if (g.scroller && g.mode === 'scroll') {
      g.scroller.classList.remove('dragging');
      if (g.moved) {
        g.scroller.dataset.justDragged = '1';
        setTimeout(() => { delete g.scroller.dataset.justDragged; }, 60);
        const v = Math.max(-3.2, Math.min(3.2, -g.vx));
        if (Math.abs(v) > 0.06) glideScroll(g.scroller, v, g.maxScroll);
      }
      return;
    }
    if (!g.active) return;
    TRACK.classList.remove('dragging');
    PHONE.classList.remove('swiping');
    pgClickGuard = performance.now() + 120;
    const W = pagerW(), idx = tabIndex();
    const cancelled = !!(e && e.type === 'pointercancel');
    let target = idx;
    if (!cancelled) {
      // 向左拖 / 快速左甩 → 下一页（调整）；向右拖 / 快速右甩 → 上一页（追色）
      if (g.offset > g.base + W * 0.26 || (g.vx < -0.32 && g.offset > g.base + 10)) target = Math.min(1, idx + 1);
      else if (g.offset < g.base - W * 0.26 || (g.vx > 0.32 && g.offset < g.base - 10)) target = Math.max(0, idx - 1);
    }
    const tab = target === 1 ? 'edit' : 'style';
    if (tab !== state.tab) applyPageTab(tab);
    if (reducedMotion()) snapPager();
    else {
      TRACK.style.transform = 'translate3d(' + (-target * W) + 'px,0,0)';
      setInk(target, true);
    }
  }
  window.addEventListener('pointerup', endPager);
  window.addEventListener('pointercancel', endPager);
  PAGER.addEventListener('click', (e) => {
    if (pgClickGuard && performance.now() < pgClickGuard) { e.preventDefault(); e.stopPropagation(); }
  }, true);

  /* ───────── 裁剪框缩放手柄：四角 L 形 + 四边中点短条（命中区比可见线条大，触屏好点） ───────── */
  const CROP_FRAME = $('#cropFrame');
  ['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w'].forEach((k) => {
    const h = document.createElement('span');
    h.className = 'crop-handle ch-' + k; h.dataset.handle = k; h.setAttribute('aria-hidden', 'true');
    h.innerHTML = '<i></i>';
    CROP_FRAME.appendChild(h);
  });

  /* ───────── 全界面手势：裁剪移动/缩放 · 轻点图片收起展开 · 收起时任意非控件区域上滑展开 · 展开时下滑收起 ───────── */
  let wrapGesture = null, pinchZoom = null;
  const zoomPointers = new Map();
  PHONE.addEventListener('pointerdown', (e) => {
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    if (wrapGesture) return;
    const tgt = e.target;
    if (tgt.closest('input')) return;
    const inWrap = !!tgt.closest('#photoWrap');
    const handle = tgt.closest('.crop-handle');
    const isPill = !!tgt.closest('#expandPill');
    const isCropHandle = !!handle && inWrap;
    // 展开的面板内是滑杆/分页/列表自身的手势区；只额外允许面板顶部小横条下滑收起
    if (tgt.closest('.sheet') && !tgt.closest('.sheet-handle')) return;
    if (tgt.closest('.grade-top button')) return;
    if (tgt.closest('button') && !isPill && !isCropHandle) return;
    if (tgt.closest('#libLayer')) return;
    const cropping = !!photo && isCropping() && !state.collapsed;
    const zoomed = state.zoom > 1.001 && inWrap && !cropping;
    let action = zoomed ? 'panZoom' : 'swipe';
    if (cropping && isCropHandle) action = 'resize';
    else if (cropping && inWrap) action = 'cropMove';
    const r = WRAP.getBoundingClientRect();
    wrapGesture = {
      id: e.pointerId, sx: e.clientX, sy: e.clientY, t: performance.now(), moved: false, handled: false,
      action, handle: handle ? handle.dataset.handle : null, rect: state.cropRect ? Object.assign({}, state.cropRect) : null,
      inWrap, bw: Math.max(1, r.width), bh: Math.max(1, r.height),
      lastX: e.clientX, lastY: e.clientY,
    };
    if (action === 'resize' || action === 'cropMove') { try { WRAP.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ } }
    if (action !== 'swipe') e.preventDefault();
    // 长按主图 ≈ 按住「对比原图」：约 360ms 未移动即显示原图，松手恢复调色结果；不把长按误判成轻点收起。
    if ((action === 'swipe' || action === 'panZoom') && inWrap && !cropping) {
      const g = wrapGesture;
      g.lpTimer = setTimeout(() => {
        g.lpTimer = null;
        if (wrapGesture !== g || g.moved || g.handled || !photo) return;
        g.longPress = true; g.handled = true;
        setCompare(true);
      }, 360);
    }
  });
  window.addEventListener('pointermove', (e) => {
    const g = wrapGesture; if (!g || e.pointerId !== g.id) return;
    const dx = e.clientX - g.sx, dy = e.clientY - g.sy;
    if (!g.moved && (Math.abs(dx) > 3 || Math.abs(dy) > 3)) {
      g.moved = true;
      if (g.lpTimer) { clearTimeout(g.lpTimer); g.lpTimer = null; }
      if (g.action === 'resize' || g.action === 'cropMove') { PHONE.classList.add('dragging-crop'); updateCropHint(); }
    }
    if (g.action === 'resize' && g.moved) {
      const od = orientedDims(photo.img, state.rotate);
      state.cropRect = resizeCropRect(g.rect, g.handle, dx / g.bw, dy / g.bh, lockRatioK(od[0], od[1], state.ratio));
      updateCropOverlay(); updateCropSize();
      if (e.cancelable) e.preventDefault();
      return;
    }
    if (g.action === 'cropMove' && g.moved) {
      const r = g.rect;
      state.cropRect = {
        x: clampCropVal(r.x + dx / g.bw, 0, 1 - r.w), y: clampCropVal(r.y + dy / g.bh, 0, 1 - r.h), w: r.w, h: r.h,
      };
      updateCropOverlay(); updateCropSize();
      if (e.cancelable) e.preventDefault();
      return;
    }
    if (g.action === 'panZoom') {
      if (g.moved) {
        panZoomBy(e.clientX - g.lastX, e.clientY - g.lastY);
        g.lastX = e.clientX; g.lastY = e.clientY;
      }
      if (e.cancelable) e.preventDefault();
      return;
    }
    if (g.action === 'swipe' && !g.handled) {
      // 收起看大图时：整页（照片、周围留白、恢复胶囊）向上滑都能展开
      if (state.collapsed && dy < -26 && Math.abs(dy) > Math.abs(dx) * 1.1) {
        g.handled = true; g.moved = true; setCollapsed(false);
        if (e.cancelable) e.preventDefault();
        return;
      }
      // 展开时：照片/周围舞台背景/面板顶部小横条向下滑 → 收起面板
      if (!state.collapsed && dy > 28 && Math.abs(dy) > Math.abs(dx) * 1.15) {
        g.handled = true; g.moved = true; setCollapsed(true);
        if (e.cancelable) e.preventDefault();
      }
    }
  });
  const endWrap = (e) => {
    const g = wrapGesture; if (!g || (e && e.pointerId !== g.id)) return;
    wrapGesture = null;
    if (g.lpTimer) { clearTimeout(g.lpTimer); g.lpTimer = null; }
    if (g.longPress) { g.longPress = false; setCompare(false); }
    if (g.action === 'resize' || g.action === 'cropMove') { PHONE.classList.remove('dragging-crop'); updateCropHint(); }
    // 轻点主图（未拖动/未触发滑动手势）：收起或展开下方调色面板
    if (!g.moved && !g.handled && g.inWrap && performance.now() - g.t < 450) setCollapsed(!state.collapsed);
  };
  window.addEventListener('pointerup', endWrap);
  window.addEventListener('pointercancel', endWrap);

  /* ───────── 主图双指捏合缩放 + 放大后单指平移 + 桌面滚轮缩放 ─────────
     捕获阶段跟踪触点，第二指落下时取消尚未成形的单指轻点/长按/滑动；倍率与平移保存在 state，任何调色动作都不重置。 */
  PHONE.addEventListener('pointerdown', (e) => {
    if (e.pointerType === 'mouse') return;
    if (!photo || (isCropping() && !state.collapsed)) return;
    const tgt = e.target;
    if (!tgt.closest('#photoWrap') || tgt.closest('button')) return;
    zoomPointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (zoomPointers.size === 2) {
      if (wrapGesture) {
        if (wrapGesture.lpTimer) { clearTimeout(wrapGesture.lpTimer); wrapGesture.lpTimer = null; }
        if (wrapGesture.longPress) setCompare(false);
        wrapGesture = null;
      }
      PHONE.classList.remove('comparing', 'dragging-crop');
      const pts = Array.from(zoomPointers.values());
      const r = WRAP.getBoundingClientRect();
      pinchZoom = {
        dist: Math.max(1, Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y)),
        mx: (pts[0].x + pts[1].x) / 2, my: (pts[0].y + pts[1].y) / 2,
        scale: Math.max(1, state.zoom || 1), panX: state.zoomX || 0, panY: state.zoomY || 0,
        rect: { left: r.left, top: r.top, width: r.width, height: r.height },
      };
      if (e.cancelable) e.preventDefault();
      e.stopPropagation();
    }
  }, true);
  window.addEventListener('pointermove', (e) => {
    const ptr = zoomPointers.get(e.pointerId);
    if (!ptr) return;
    ptr.x = e.clientX; ptr.y = e.clientY;
    if (!pinchZoom || zoomPointers.size < 2) return;
    const pts = Array.from(zoomPointers.values());
    const dist = Math.max(1, Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y));
    const mx = (pts[0].x + pts[1].x) / 2, my = (pts[0].y + pts[1].y) / 2;
    const z0 = Math.max(1, pinchZoom.scale);
    const z = Math.max(1, Math.min(ZOOM_MAX, z0 * dist / pinchZoom.dist));
    const cx = pinchZoom.rect.left + pinchZoom.rect.width / 2, cy = pinchZoom.rect.top + pinchZoom.rect.height / 2;
    // 从双指开始时的画面局部坐标锚定：捏合中心移动时同时平移，缩放点始终黏在手指中点下。
    const localX = (pinchZoom.mx - cx - pinchZoom.panX) / z0;
    const localY = (pinchZoom.my - cy - pinchZoom.panY) / z0;
    state.zoom = z;
    state.zoomX = mx - cx - localX * z;
    state.zoomY = my - cy - localY * z;
    applyPhotoZoom(false);
    if (e.cancelable) e.preventDefault();
    e.stopPropagation();
  }, true);
  const endZoomPointer = (e) => {
    if (!zoomPointers.has(e.pointerId)) return;
    const wasPinch = !!pinchZoom;
    zoomPointers.delete(e.pointerId);
    if (!wasPinch) return;
    if (zoomPointers.size < 2) {
      pinchZoom = null;
      if (state.zoom <= 1.06) { state.zoom = 1; state.zoomX = 0; state.zoomY = 0; }
      applyPhotoZoom(false);
    }
    // 双指结束后剩余手指只负责收尾，绝不当成轻点去开合面板。
    if (e.cancelable) e.preventDefault();
    e.stopPropagation();
  };
  window.addEventListener('pointerup', endZoomPointer, true);
  window.addEventListener('pointercancel', endZoomPointer, true);
  WRAP.addEventListener('wheel', (e) => {
    if (!photo || (isCropping() && !state.collapsed) || !e.deltaY) return;
    e.preventDefault();
    zoomAroundPoint(state.zoom * Math.exp(-e.deltaY * .0022), e.clientX, e.clientY, false);
  }, { passive: false });

  /* 面板收起 / 展开：面板滑出，主图平滑放大；恢复胶囊浮现 */
  function setCollapsed(on) {
    on = !!on && !!photo;
    if (state.collapsed === on) return;
    state.collapsed = on;
    PHONE.classList.toggle('collapsed', on);
    applySheetSpace();
    syncEditView();                 // 收起时退出裁剪画面（整图/成片预览按需重建）
    layoutPhoto();
    if (!on) setTimeout(() => { if (!state.collapsed) layoutPhoto(); }, 480);
  }

  /* ───────── 待调色照片 A：只入内存，不写片库 / 存储 ───────── */
  async function setPhoto(src, name, isBlobUrl, sourceBlob) {
    PHONE.classList.add('busy');
    try {
      const decoded = await decodePreviewImage(src, sourceBlob || null);
      let img = decoded.img, keptSrc = src, keptBlobUrl = !!isBlobUrl;
      if (decoded.bitmap && keptBlobUrl && keptSrc) { try { URL.revokeObjectURL(keptSrc); } catch (_) { /* noop */ } keptSrc = ''; keptBlobUrl = false; }
      if (photo) disposePhoto(photo);
      photo = { uid: ++photoUid, name: name || '照片', img, src: keptSrc, isBlobUrl: keptBlobUrl, isBitmap: decoded.bitmap, sourceBlob: sourceBlob || null, fullImg: null, fullUrl: '', profile: analyzeImage(img) };
      orientedCache = null;
      state.ratio = '自由'; state.rotate = 0; state.flipH = false; state.flipV = false; state.cropRect = null;
      state.zoom = 1; state.zoomX = 0; state.zoomY = 0;
      state.collapsed = false; PHONE.classList.remove('collapsed');
      renderRatios(); updateCropHint();
      PHONE.classList.remove('empty');
      buildPreviewSource();
      measureSheet(); applySheetSpace(); layoutPhoto();
      // 首次从空状态导入时 sheet 才从 display:none 显示出来，此刻量真实宽度并落位两枚果冻滑块。
      syncTabInk(SUBTABS, false); syncTabInk(CAT_ROW, false);
      // 入场照片轻微淡入（换照片时也重播一次）
      WRAP.style.animation = 'none'; void WRAP.offsetWidth; WRAP.style.animation = '';
      const rid = state.refId;
      if (rid) {
        try { const entry = await getRef(rid); if (photo && state.refId === rid) { refProfile = entry.profile; cubes = E.buildCubes(photo.profile, entry.profile, N); } }
        catch (_) { cubes = null; refProfile = null; }
      } else { cubes = null; refProfile = null; }
      rebuildLut();
      updateCropSize();
      updateLookChip();
      syncEditView();
      renderNow();
      if (state.autoStrength) applyAutoStrength(false);
    } catch (err) {
      console.error(err); toast('无法读取这张图片：' + (err && err.message ? err.message : err));
    } finally {
      PHONE.classList.remove('busy');
    }
  }
  // 调色界面不再提供「换照片」：只在空状态导入；已导入照片用左上角 × 放弃后重新进入空状态。
  const pickPhotoBtn = $('#pickPhotoBtn');
  if (pickPhotoBtn) pickPhotoBtn.addEventListener('click', () => $('#photoInput').click());
  $('#emptyImportBtn').addEventListener('click', () => $('#photoInput').click());
  /* 顶部左上角 ×：放弃本次导入与全部临时调色，回到「还没导入照片」的空状态；片库/本地存储完全不碰。 */
  function clearTuningPhoto() {
    if (!photo || exporting) return;
    disposePhoto(photo);
    photo = null; orientedCache = null; cubes = null; lut = null; refProfile = null; prevSrc = null; prevMask = null; prevW = 0; prevH = 0; exportDims = null; sheetH = 0;
    state.sub = 'all'; state.luma = DEF_LUMA; state.chroma = DEF_CHROMA; state.adjust = Object.assign({}, DEF_ADJUST);
    state.autoStrength = false;
    state.tab = 'style'; state.cat = '影调'; state.ratio = '自由'; state.rotate = 0; state.flipH = false; state.flipV = false; state.cropRect = null; state.collapsed = false;
    state.zoom = 1; state.zoomX = 0; state.zoomY = 0;
    const fav = state.lib.find((x) => FAV[x.id]); state.refId = (fav || state.lib[0] || {}).id || null;
    try { VIEW.width = 0; VIEW.height = 0; ORIG.width = 0; ORIG.height = 0; } catch (_) { /* noop */ }
    WRAP.style.width = ''; WRAP.style.height = ''; WRAP.style.animation = '';
    PHONE.classList.remove('busy', 'comparing', 'cropping', 'dragging-crop', 'swiping', 'collapsed', 'crop-cat');
    PHONE.classList.add('empty'); PHONE.dataset.tab = 'style';
    wrapGesture = null; pg = null; pinchZoom = null; zoomPointers.clear();
    applySheetSpace();
    resetPanelUi();
    const tEl = $('#toast'); if (tEl) { tEl.textContent = ''; tEl.classList.remove('show'); }
    $('#saveLabel').textContent = '保存';
  }
  $('#closePhotoBtn').addEventListener('click', clearTuningPhoto);
  $('#goLibBtn').addEventListener('click', () => { if (activeSession && typeof activeSession.onGoLibrary === 'function') activeSession.onGoLibrary(); });
  $('#photoInput').addEventListener('change', async (e) => {
    const file = e.target.files && e.target.files[0];
    e.target.value = '';
    if (!file) return;
    if (file.type && !/^image\//.test(file.type)) { toast('请选择图片文件'); return; }
    const url = URL.createObjectURL(file);
    await setPhoto(url, file.name, true, file);
  });

  /* ───────── 顶部操作：恢复胶囊 / 对比原图 / 保存 ───────── */
  $('#expandPill').addEventListener('click', () => setCollapsed(false));
  const compareBtn = $('#compareBtn');
  const setCompare = (on) => PHONE.classList.toggle('comparing', on);
  compareBtn.addEventListener('pointerdown', (e) => { e.preventDefault(); setCompare(true); });
  ['pointerup', 'pointerleave', 'pointercancel'].forEach((ev) => compareBtn.addEventListener(ev, () => setCompare(false)));
  compareBtn.addEventListener('keydown', (e) => { if (e.key === ' ' || e.key === 'Enter') setCompare(true); });
  compareBtn.addEventListener('keyup', () => setCompare(false));
  window.addEventListener('blur', () => setCompare(false));

  let exporting = false;
  async function fullResolutionSource(p) {
    if (!p || !p.sourceBlob || !p.isBitmap) return p ? p.img : null;
    if (p.fullImg && (p.fullImg.naturalWidth || p.fullImg.width)) return p.fullImg;
    const url = URL.createObjectURL(p.sourceBlob);
    try {
      const img = await loadImage(url);
      p.fullUrl = url; p.fullImg = img;
      return img;
    } catch (err) { try { URL.revokeObjectURL(url); } catch (_) { /* noop */ } throw err; }
  }
  async function exportImage() {
    if (!photo || !lut || exporting) return;
    exporting = true;
    const sess = activeSession;
    PHONE.classList.add('busy'); $('#saveLabel').textContent = '导出中';
    toast('正在生成成片…', 4000);
    await new Promise((r) => setTimeout(r, 30));
    try {
      // 原图只在导出瞬间按原始分辨率解码；画到方向/裁剪画布后立即释放整张全尺寸位图，实时预览期间不常驻它。
      const pRef = photo;
      const full = await fullResolutionSource(pRef);
      let oriented = drawOriented(full, state.rotate, state.flipH, state.flipV, EXPORT_MAX);
      releaseFullImage(pRef);
      const rect = ensureCropRect();
      let cropped = cropCanvas(oriented, rect);
      oriented.width = 1; oriented.height = 1; oriented = null;
      const w = cropped.width, h = cropped.height;
      let data = cropped.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, w, h).data;
      let mask = E.skinMask(data, w, h);
      let out = E.applyImageData(data, w, h, lut, N, engineParams(mask));
      let outCanvas = document.createElement('canvas'); outCanvas.width = w; outCanvas.height = h;
      outCanvas.getContext('2d').putImageData(new ImageData(out, w, h), 0, 0);
      // putImageData 已复制像素；在 PNG 编码前释放大数组/输入画布引用，降低峰值内存。
      cropped.width = 1; cropped.height = 1; cropped = null; data = null; mask = null; out = null;
      // 默认仍为原尺寸无损 PNG；用户主动切到 JPG 时使用 q93 轻量导出（体积约小4倍，适合直接分享）。
      const jpeg = state.exportFormat === 'jpeg';
      const mime = jpeg ? 'image/jpeg' : 'image/png', ext = jpeg ? 'jpg' : 'png';
      const formatLabel = jpeg ? 'JPEG 93%' : '无损 PNG';
      const blob = await new Promise((res, rej) => outCanvas.toBlob((b) => (b ? res(b) : rej(new Error('生成成片失败'))), mime, jpeg ? .93 : undefined));
      outCanvas.width = 1; outCanvas.height = 1; outCanvas = null;
      const base = (photo.name || 'photo').replace(/\.[^.]+$/, '');
      if (sess && typeof sess.onSave === 'function') {
        const res = await sess.onSave(blob, { name: base + '.' + ext, width: w, height: h });
        const native = !!(res && res.native);
        // 提示保持短句，窄屏一行内完整显示（不用省略号截断）
        toast((native ? '已保存到相册 · ' : '已下载成片 · ') + w + ' × ' + h + ' · ' + formatLabel + ' · 未写入片库', 3000);
      } else {
        const a = document.createElement('a');
        const url = URL.createObjectURL(blob);
        a.href = url; a.download = '调色_' + base + '.' + ext;
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 5000);
        toast('已下载成片 · ' + w + ' × ' + h + ' · ' + formatLabel + ' · 未写入片库', 2800);
      }
    } catch (err) {
      console.error(err); toast('导出失败：' + (err && err.message ? err.message : err), 3200);
    } finally {
      releaseFullImage(photo);
      exporting = false; PHONE.classList.remove('busy'); $('#saveLabel').textContent = '保存';
    }
  }
  $('#saveBtn').addEventListener('click', exportImage);

  /* ───────── 生命周期：进入 / 离开调色页（作为第四个主界面，保留本次导入与调整状态） ───────── */
  let active = false, activeSession = null;

  function applyHostVars() {
    const app = document.getElementById('app'); if (!app) return;
    const cs = getComputedStyle(app);
    const keys = ['--tint', '--glow', '--bgA', '--bgB', '--a1', '--a2', '--a3', '--line', '--blur', '--hi', '--panel', '--panel-deep', '--panel-rgb', '--panel-deep-rgb', '--accent', '--accent-ink'];
    keys.forEach((k) => {
      const v = app.style.getPropertyValue(k) || cs.getPropertyValue(k);
      if (v) host.style.setProperty(k, v);
    });
  }
  /* 宿主对齐到 Photo 主框（#app），底部让出主底栏：底栏始终可见、可点，和其余三个主界面一致 */
  function syncHostRect() {
    const app = document.getElementById('app'); if (!app) return;
    const r = app.getBoundingClientRect();
    const dock = app.querySelector('.dock');
    const dockSpace = dock ? Math.max(0, Math.round(r.bottom - dock.getBoundingClientRect().top + 8)) : 84;
    host.style.left = r.left + 'px'; host.style.top = r.top + 'px';
    host.style.width = r.width + 'px'; host.style.height = Math.max(120, r.height - dockSpace) + 'px';
    const br = getComputedStyle(app).borderTopLeftRadius;
    host.style.borderRadius = br && br !== '0px' ? br : '0px';
  }

  function setLibrary(lib) {
    state.lib = (lib || []).map((x) => Object.assign({}, x));
    const ids = new Set(state.lib.map((x) => x.id).concat(extraRefs.map((x) => x.id)));
    Object.keys(refCache).forEach((k) => { if (!ids.has(k)) delete refCache[k]; });
    syncFav();
    if (!findRefItem(state.refId)) {
      const fav = state.lib.find((x) => FAV[x.id]);
      state.refId = (fav || state.lib[0] || {}).id || null;
    }
    renderStrip(); renderLibGrid(); updateCounts(); updateLookChip(); updateEmptyHint();
    if (photo) refreshCubes();
  }
  /* 片库变化后：用当前参考重建追色 LUT（没有参考时退回原图的单位 LUT，仅调整参数生效） */
  function refreshCubes() {
    if (!photo) return;
    const rid = state.refId;
    if (!rid) { cubes = null; refProfile = null; rebuildLut(); scheduleRender(); return; }
    getRef(rid).then((entry) => {
      if (!photo || state.refId !== rid) return;
      refProfile = entry.profile;
      cubes = E.buildCubes(photo.profile, entry.profile, N);
      rebuildLut(); updateLookChip(); scheduleRender();
    }).catch(() => { cubes = null; refProfile = null; rebuildLut(); scheduleRender(); });
  }

  function resetPanelUi() {
    state.cat = '影调'; state.sub = 'all';
    $$('.edit-view').forEach((v) => v.classList.toggle('active', v.dataset.view === 'params'));
    $$('.rtab').forEach((t) => t.classList.toggle('active', t.dataset.sub === 'all'));
    $('#libLayer').hidden = true;
    $('#toast').classList.remove('show'); clearTimeout(toastTimer);
    $('#saveLabel').textContent = '保存';
    renderCats(); renderAdjList(); renderRatios(); renderTools();
    renderStrip(); updateCounts(); updateLookChip(); syncEditView();
    // 首次打开/复位/清空后必须按真实 state 重画光感/色感滑轨填充：否则轨道仍停留在 CSS 默认 --p:50%，
    // 而滑块已停在 78%/76%，出现拇指与已填充颜色对不上。值变化时会即时 paintRange。
    lumaRange.value = String(Math.round(state.luma * 100)); chromaRange.value = String(Math.round(state.chroma * 100));
    paintRange(lumaRange); paintRange(chromaRange);
    syncAutoActions();
  }
  let uiInited = false;

  async function enter(session) {
    activeSession = session || {};
    await cssReady;
    applyHostVars();
    syncHostRect();
    active = true;
    if (document.documentElement.classList.contains('native-android')) PHONE.classList.add('tinge-lite'); else PHONE.classList.remove('tinge-lite');
    PHONE.classList.remove('comparing', 'dragging-crop', 'swiping');
    // 面板页、查看倍率与收起的大图状态都保留：切去片库/推荐再回来不把用户已放大的画面缩回去。
    PHONE.classList.toggle('collapsed', !!state.collapsed);
    PHONE.dataset.tab = state.tab;
    $$('.ptab', PTABS).forEach((b) => { const on = b.dataset.ptab === state.tab; b.classList.toggle('active', on); b.setAttribute('aria-selected', on ? 'true' : 'false'); });
    if (!uiInited) { uiInited = true; resetPanelUi(); }
    setLibrary(activeSession.library || []);
    PHONE.classList.toggle('empty', !photo);
    host.hidden = false; host.setAttribute('aria-hidden', 'false');
    if (photo) {
      await new Promise((r) => requestAnimationFrame(r));
      PHONE.classList.add('booting');
      measureSheet(); applySheetSpace();
      snapPager(); layoutPhoto(); updateCropOverlay();
      requestAnimationFrame(() => requestAnimationFrame(() => { PHONE.classList.remove('booting'); layoutPhoto(); }));
    }
    requestAnimationFrame(() => {
      host.classList.add('ready');
      // 宿主从 hidden 变可见后再校准一次子页签滑块（此前 offsetWidth 为 0）。
      syncTabInk(SUBTABS, false); syncTabInk(CAT_ROW, false);
    });
  }

  function leave() {
    if (!active) return;
    active = false;
    host.classList.remove('ready'); host.hidden = true; host.setAttribute('aria-hidden', 'true');
    $('#libLayer').hidden = true;
    PHONE.classList.remove('comparing', 'dragging-crop', 'swiping');
    wrapGesture = null; pg = null; pinchZoom = null; zoomPointers.clear();
    const s = activeSession; activeSession = null;
    if (s && typeof s.onLeave === 'function') { try { s.onLeave(); } catch (err) { console.warn('[Photo] tinge leave', err); } }
  }
  window.Tinge = {
    enter,
    leave,
    isActive: () => active,
    /* 底栏再次点「调色」时：面板收起状态 → 展开 */
    expand() { if (active && state.collapsed) { setCollapsed(false); return true; } return false; },
    /* 返回键：只消费调色页内部的临时层（全部片库弹层 / 对比 / 收起面板）；否则交还给主界面逻辑 */
    back() {
      if (!active) return false;
      if (!$('#libLayer').hidden) { $('#libLayer').hidden = true; return true; }
      if (PHONE.classList.contains('comparing')) { PHONE.classList.remove('comparing'); return true; }
      if (state.collapsed) { setCollapsed(false); return true; }
      return false;
    },
    /* 窗口尺寸 / 旋转变化时重新对齐宿主与主图 */
    sync() {
      if (!active) return;
      syncHostRect();
      if (!photo) return;
      measureSheet(); applySheetSpace(); snapPager(); layoutPhoto(); updateCropOverlay();
    },
  };

  window.addEventListener('resize', () => { if (active) window.Tinge.sync(); });
  window.addEventListener('pagehide', () => { extraRefs.forEach((x) => { try { URL.revokeObjectURL(x.src); } catch (_) { /* noop */ } }); });
  window.addEventListener('keydown', (e) => {
    if (!active) return;
    if (e.key === 'Escape') { if (window.Tinge.back()) e.preventDefault(); }
  });
})();
