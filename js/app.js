/* Photo v0.20.0 · 四界面（片库 / 抽片 / 推荐 / 调色）液态玻璃 / 自定义图源 / 原位搜索与缩放 / 推荐图自动导入 / 安卓性能模式、邻图预加载、丝滑弹层、不支持格式降级与分享拖放（原生 JS） */
(function () {
  'use strict';
  const XY = window.XY;
  const { Store, Providers } = XY;
  const $app = document.getElementById('app');
  const $file = document.getElementById('fileInput');
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const safeHref = (u) => { try { const x = new URL(String(u), location.href); return /^https?:$/.test(x.protocol) ? x.href : ''; } catch (_) { return ''; } };
  const pad = (n, l = 2) => String(n).padStart(l, '0');
  const uid = (p) => p + '-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8);

  const ICONS = {
    grid: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.8"/>',
    aperture: '<circle cx="12" cy="12" r="10"/><path d="m14.31 8 5.74 9.94"/><path d="M9.69 8h11.48"/><path d="m7.38 12 5.74-9.94"/><path d="M9.69 16 3.95 6.06"/><path d="M14.31 16H2.83"/><path d="m16.62 12-5.74 9.94"/>',
    sparkles: '<path d="M11 3.5l1.6 4.6 4.6 1.6-4.6 1.6L11 16l-1.6-4.7L4.8 9.7l4.6-1.6z"/><path d="M18.2 14.2l.8 2.2 2.3.8-2.3.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z"/><path d="M5 16.6l.45 1.25 1.3.45-1.3.45L5 20l-.45-1.25-1.3-.45 1.3-.45z"/>',
    search: '<circle cx="10.8" cy="10.8" r="6.6"/><path d="m16 16 4.2 4.2"/>',
    x: '<path d="m6 6 12 12M18 6 6 18"/>',
    heart: '<path d="M20.3 5.9c-1.6-1.5-4.1-1.4-5.7.2L12 8.7l-2.6-2.6C7.8 4.5 5.3 4.4 3.7 5.9c-1.7 1.6-1.7 4.2 0 5.8L12 20.1l8.3-8.4c1.7-1.6 1.7-4.2 0-5.8z"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    trash: '<path d="M4 7h16M9 3.5h6L16 7H8zM6.3 7l.9 12.1a2 2 0 0 0 2 1.9h5.6a2 2 0 0 0 2-1.9L17.7 7M10 11v6M14 11v6"/>',
    'arrow-left': '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    'arrow-up-right': '<path d="M7 17 17 7M8 7h9v9"/>',
    'arrow-up': '<path d="M12 19V5M6 11l6-6 6 6"/>',
    'arrow-down': '<path d="M12 5v14M6 13l6 6 6-6"/>',
    refresh: '<path d="M20 7v5h-5M4 17v-5h5"/><path d="M6.1 8.1a7 7 0 0 1 11.4-1L20 12M4 12l2.5 4.9a7 7 0 0 0 11.4-1"/>',
    check: '<path d="m4.5 12.5 5 5 10-11"/>',
    'check-circle': '<circle cx="12" cy="12" r="9"/><path d="m7.5 12.3 3 3 6-6.4"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
    lock: '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5M12 14.5v2.5"/>',
    image: '<rect x="3.5" y="4.5" width="17" height="15" rx="3"/><circle cx="8.5" cy="9.5" r="1.5"/><path d="m4 17 5-5 4 4 3-2.5 4.5 4"/>',
    home: '<path d="m3.5 10.8 8.5-7 8.5 7M5.5 9.5V20h13V9.5M9.8 20v-6.4h4.4V20"/>',
    sliders: '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2.2"/><circle cx="9" cy="17" r="2.2"/>',
    external: '<path d="M13 5h6v6M19 5l-8 8M18 13.5V19H5V6h5.5"/>',
    folder: '<path d="M3.5 7.5a2 2 0 0 1 2-2h4l2 2.2h7a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
    pen: '<path d="m4 20 1-4.2L16.6 4.2a1.6 1.6 0 0 1 2.2 0l1 1a1.6 1.6 0 0 1 0 2.2L8.2 19zM14.8 6l3.2 3.2"/>',
    download: '<path d="M12 3.5V15M7 10.5l5 5 5-5M4.5 19.5h15"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.4v.4"/>',
    'chevron-right': '<path d="m9 5.5 6.5 6.5L9 18.5"/>',
    palette: '<path d="M12 3.2a8.8 8.8 0 1 0 0 17.6c1.4 0 2-.9 2-1.9 0-.5-.2-.9-.5-1.3-.3-.4-.5-.8-.5-1.2 0-1 .8-1.8 1.9-1.8h1.5a4.4 4.4 0 0 0 4.4-4.4c0-4.1-3.9-7-8.8-7z"/><circle cx="7.6" cy="11.6" r="1.2" fill="currentColor" stroke="none"/><circle cx="10.4" cy="7.6" r="1.2" fill="currentColor" stroke="none"/><circle cx="15.2" cy="8" r="1.2" fill="currentColor" stroke="none"/>',
  };
  const icon = (name) => '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (ICONS[name] || '') + '</svg>';

  const S = {
    items: new Map(), nextOrder: 0, settings: null,
    ui: {
      tab: 'library', returnTab: 'library', filter: 'all', libQuery: '', zoom: 3,
      drawer: false, appearanceDraft: null, customSourceDraft: null, homeTab: 'appearance', modal: null, classify: null, groupDialog: null, toast: null, undo: null,
      discover: { query: '', results: [], loading: false, loaded: false, error: '', message: '', via: '', turn: 0, page: 1, used: [], failed: [] },
      viewer: { queue: [], index: 0, source: null, sheet: null, noteEditing: false, noteDraft: '', rotation: 0 },
      select: { active: false, source: null, ids: [] }, batch: null,
    },
  };
  let suppressClick = false;
  let toastTimer = 0;
  let libComposing = false;
  let libRenderPending = false;
  let libTileAnims = [];
  let libZoomSettleTimer = 0;
  const libPointers = new Map();
  let pinchStart = 0, pinchArmed = false;
  let libSwipe = null, handleDrag = null;
  let itemPress = null, itemPressTimer = 0, panelDrag = null;
  let noteDirty = false, noteDirtyId = '', noteTimer = 0, favBusy = false, noteComposing = false;
  const autoImportJobs = new Map();
  const failedNoteDrafts = new Map();
  let appReady = false;
  let sharedImportBusy = false;
  let sharedImportRequested = false;
  let toastSeq = 0;
  // 媒体后台队列：导入先出占位并立即落库，缩略图/显示图依次生成，不阻塞主线程。
  const thumbQueue = [], displayQueue = [];
  const thumbQueued = new Set(), displayQueued = new Set();
  let thumbBusy = false, displayBusy = false;
  // 抽片邻图预览缓存：当前/下一张/前一张/下下张最多 4 张；返回的推荐图先压到 2560px Blob URL 再解码预热。
  const viewerPreviews = new Map();
  const VIEWER_PREVIEW_LIMIT = 4;
  let viewerWarming = 0;
  let closingTimer = 0;
  let viewerSwapAnim = null;
  let drawerCloseTimer = 0;
  let saveLocalBusy = false;
  let lastRenderedTab = '';
  let undoReleaseTimer = 0;
  const DISCOVER_MAX = 48;
  function autoLibraryZoom() { return (window.innerWidth > window.innerHeight && window.innerHeight <= 520) ? 5 : 3; }
  let autoZoomBase = autoLibraryZoom();
  function syncOrientationLayout() {
    const next = autoLibraryZoom(), prev = autoZoomBase; autoZoomBase = next;
    const grid = document.getElementById('libGrid');
    if (S.ui.tab === 'library' && grid && prev !== next && S.ui.zoom === prev) {
      S.ui.zoom = next;
      for (let n = 2; n <= 5; n++) grid.classList.toggle('cols-' + n, n === next);
      grid.dataset.cols = String(next);
    }
    if (S.ui.tab === 'viewer') {
      requestAnimationFrame(() => applyViewerZoom(false));
      setTimeout(() => { if (S.ui.tab === 'viewer') applyViewerZoom(false); }, 140);
    }
  }

  function allLibrary() {
    return Array.from(S.items.values()).sort((a, b) => (a.order ?? 0) - (b.order ?? 0));
  }
  function getItem(id) {
    return S.items.get(id) || ((S.ui.discover && S.ui.discover.results) || []).find((x) => x.id === id) || null;
  }
  function filteredLibrary() {
    const q = S.ui.libQuery.trim().toLowerCase();
    return allLibrary().filter((it) => {
      // 分类只按是否加入任何分组判断，不再以“是否写过批注”划分。
      if ((S.ui.filter === 'ungrouped' || S.ui.filter === 'pending') && Array.isArray(it.groups) && it.groups.length > 0) return false;
      if (S.ui.filter === 'favorite' && !it.favorite) return false;
      if (S.ui.filter.startsWith('group:') && !(it.groups || []).includes(S.ui.filter.slice(6))) return false;
      if (!q) return true;
      return [it.title, it.note, it.provider, it.author, (it.tags || []).join(' '), (it.groups || []).map((gid) => groupName(gid)).join(' ')].join(' ').toLowerCase().includes(q);
    });
  }
  function groupName(id) { const g = (S.settings.groups || []).find((x) => x.id === id); return g ? g.name : ''; }
  function customSources() { return Array.isArray(S.settings && S.settings.customSources) ? S.settings.customSources : []; }
  function allSources() {
    return XY.SOURCES.concat(customSources().map((s) => ({ id: s.id, name: s.name, kind: 'custom', url: s.url })));
  }
  function sourceById(id) { return allSources().find((x) => x.id === id) || null; }
  function hostOfUrl(u) {
    try { return new URL(String(u || '').replace(/\{query\}/g, 'photo').replace(/\{page\}/g, '1')).hostname.replace(/^www\./, ''); }
    catch (_) { return ''; }
  }
  function normalizeCustomSourceUrl(raw) {
    let s = String(raw || '').trim();
    if (!s) return { error: '请填写网页网址' };
    if (!/^[a-z][a-z0-9+.-]*:/i.test(s)) s = 'https://' + s;
    if (s.length > 2048) return { error: '网址太长（最多 2048 个字符）' };
    try {
      const u = new URL(s.replace(/\{query\}/g, 'photo').replace(/\{page\}/g, '1'));
      if (!/^https?:$/.test(u.protocol) || !u.hostname) throw new Error('bad');
    } catch (_) { return { error: '请输入有效的 http 或 https 网址' }; }
    return { url: s };
  }
  function counts() {
    const arr = allLibrary();
    const out = { all: arr.length, ungrouped: arr.filter((x) => !Array.isArray(x.groups) || x.groups.length === 0).length, favorite: arr.filter((x) => x.favorite).length };
    for (const g of S.settings.groups || []) out['group:' + g.id] = arr.filter((x) => (x.groups || []).includes(g.id)).length;
    return out;
  }
  function currentItem() {
    const v = S.ui.viewer;
    if (!v.queue.length || v.index < 0 || v.index >= v.queue.length) return null;
    return getItem(v.queue[v.index]);
  }
  function fmtDate(iso) {
    if (!iso) return '—';
    const d = new Date(iso); if (Number.isNaN(+d)) return '—';
    return d.getFullYear() + '年' + pad(d.getMonth() + 1) + '月' + pad(d.getDate()) + '日 ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
  }
  function shortFileName(item) { return String(item.filename || item.title || 'image').replace(/\.[^.]+$/, '').slice(0, 22).toUpperCase().replace(/\s+/g, '_') + '.JPG'; }
  function proxySrc(u) { return String(u || '').replace(/^\/api\//, 'api/'); }

  /* ───────── 主题 ───────── */
  function applyTheme() {
    const t = S.ui.appearanceDraft || S.settings || XY.DEFAULT_SETTINGS;
    const hue = XY.normalizeHue(t.hue);
    const tone = XY.hueTheme(hue);
    // v0.9：把两条滑轨做成真正有跨度的连续材质参数。
    // 通透度越低 → 玻璃越厚、越乳白、背景越模糊；越高 → 越接近无染色的清澈薄片。
    const clarity = Math.min(1, Math.max(0, ((+t.opacity || 62) - 15) / 85));
    const dense = 1 - clarity;
    const h = Math.min(100, Math.max(0, +t.highlight ?? 65)) / 100;
    $app.dataset.tone = 'hue';
    $app.dataset.hue = String(hue);
    $app.style.setProperty('--hue', String(hue));
    $app.dataset.glow = t.dynamic ? 'on' : 'off';
    $app.style.setProperty('--tint', tone.tint);
    $app.style.setProperty('--glow', tone.glow);
    $app.style.setProperty('--bgA', tone.bgA);
    $app.style.setProperty('--bgB', tone.bgB);
    $app.style.setProperty('--panel', 'rgb(' + tone.panel + ')');
    $app.style.setProperty('--panel-deep', 'rgb(' + tone.panelDeep + ')');
    $app.style.setProperty('--panel-rgb', tone.panel);
    $app.style.setProperty('--panel-deep-rgb', tone.panelDeep);
    $app.style.setProperty('--accent', tone.accent);
    $app.style.setProperty('--accent-ink', tone.accentInk);
    // 通透度：15% 近乎乳白厚磨砂 ↔ 100% 清澈薄片。安卓轻量模式无背景模糊，主要靠玻璃奶白不透明度拉开巨大跨度。
    $app.style.setProperty('--a1', (.018 + dense * .78).toFixed(3));
    $app.style.setProperty('--a2', (.006 + dense * .50).toFixed(3));
    $app.style.setProperty('--a3', (.002 + dense * .30).toFixed(3));
    $app.style.setProperty('--line', (.08 + dense * .62 + h * .24).toFixed(3));
    $app.style.setProperty('--blur', (.5 + dense * 52).toFixed(1) + 'px');
    $app.style.setProperty('--hi', h.toFixed(2));
    // 高光强度：0% 沉静近乎无面光 ↔ 100% 大面积强银辉/液面高光；--aura 驱动环境光斑可见度
    $app.style.setProperty('--bg1', (.006 + h * .82).toFixed(3));
    $app.style.setProperty('--bg2', (.003 + h * .62).toFixed(3));
    $app.style.setProperty('--bg3', (.001 + h * .44).toFixed(3));
    $app.style.setProperty('--aura', (.02 + h * 1.38).toFixed(2));
  }

  /* 专业摄影直方图（v0.19，Photoshop 风格）：768px 采样，R/G/B/亮度各 256 档；线性自适应纵轴 + 峰值留白，不再用幂函数把整幅曲线顶满。
     可切换 RGB 复合 / 单通道 R / G / B / 明度 L；单通道独立缩放，便于看清各通道分布。 */
  let histData = null;
  let histMode = 'rgb';
  let histDrawTimer = 0;
  const HIST_MODE_TITLES = { rgb: 'RGB COMPOSITE · 256 LEVELS', r: 'RED CHANNEL · 256 LEVELS', g: 'GREEN CHANNEL · 256 LEVELS', b: 'BLUE CHANNEL · 256 LEVELS', l: 'LUMA · 256 LEVELS' };
  function sampleHistogramData(img, key) {
    const nw = img.naturalWidth, nh = img.naturalHeight;
    const sampleScale = Math.min(1, 768 / Math.max(1, Math.max(nw, nh)));
    const sw = Math.max(1, Math.round(nw * sampleScale)), sh = Math.max(1, Math.round(nh * sampleScale));
    const off = document.createElement('canvas'); off.width = sw; off.height = sh;
    const ox = off.getContext('2d', { willReadFrequently: true });
    ox.imageSmoothingEnabled = true; ox.imageSmoothingQuality = 'medium';
    ox.drawImage(img, 0, 0, sw, sh);
    const pixels = ox.getImageData(0, 0, sw, sh).data;
    const BINS = 256;
    const raw = [new Float32Array(BINS), new Float32Array(BINS), new Float32Array(BINS), new Float32Array(BINS)];
    let samples = 0, sumLuma = 0, clipLow = 0, clipHigh = 0, minLuma = 255, maxLuma = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      if (pixels[i + 3] < 16) continue;
      const r = pixels[i], g = pixels[i + 1], b = pixels[i + 2];
      const luma = Math.round(.2126 * r + .7152 * g + .0722 * b);
      raw[0][r] += 1; raw[1][g] += 1; raw[2][b] += 1; raw[3][luma] += 1;
      samples += 1; sumLuma += luma;
      if (luma < minLuma) minLuma = luma; if (luma > maxLuma) maxLuma = luma;
      if (luma <= 2) clipLow += 1;
      if (r >= 253 || g >= 253 || b >= 253) clipHigh += 1;
    }
    if (!samples) throw new Error('empty');
    // 1-2-1 轻微平滑仅作用于中间 1..254，保留纯黑/纯白端点尖峰用于裁切判断。
    const channels = raw.map((arr) => {
      const out = new Float32Array(BINS); out[0] = arr[0]; out[BINS - 1] = arr[BINS - 1];
      for (let i = 1; i < BINS - 1; i++) out[i] = (arr[i - 1] + arr[i] * 2 + arr[i + 1]) / 4;
      return out;
    });
    return { key: key, bins: BINS, channels: channels, samples: samples,
      stats: { meanPct: sumLuma / samples / 255 * 100, lowPct: clipLow / samples * 100, highPct: clipHigh / samples * 100, levels: maxLuma - minLuma } };
  }
  // PS/ACR 式纵轴：严格线性且绝不截顶。以全部显示曲线的实际最大频数为峰，除以 0.90 得到纵轴上限：
  // 最高峰恰好落在画布 90% 高度，顶部保留 10% 留白；任何频档都不会被 Math.min 截平，分布形状完整保留。
  function histogramAxisScale(series) {
    let peak = 0;
    for (const arr of series) for (let i = 0; i < arr.length; i++) if (arr[i] > peak) peak = arr[i];
    if (!(peak > 0)) return { displayMax: 1, topShare: 0, peakShare: 0 };
    const displayMax = peak / .90, eps = 1e-9;
    let top = 0, total = 0;
    for (const arr of series) for (let i = 0; i < arr.length; i++) { total++; if (arr[i] >= displayMax * .995 - eps) top++; }
    return { displayMax: displayMax, topShare: Math.max(0, top - series.length * 0) / Math.max(1, total) * 100, peakShare: peak / displayMax * 100 };
  }
  function renderHistogramPlot() {
    const canvas = document.getElementById('viewerHistogram');
    if (!canvas || !histData) return;
    const ctx = canvas.getContext('2d'), w = canvas.width || 1360, h = canvas.height || 560, BINS = histData.bins;
    const ch = histData.channels, st = histData.stats;
    const mode = HIST_MODE_TITLES[histMode] ? histMode : 'rgb'; histMode = mode;
    ctx.clearRect(0, 0, w, h); ctx.save();
    const L = 14, R = w - 14, T = 12, B = h - 12, pw = R - L, ph = B - T;
    // 暗/中/亮影调底；单通道模式叠加对应色的极淡色域，便于一眼识别当前通道。
    const bg = ctx.createLinearGradient(L, 0, R, 0);
    bg.addColorStop(0, 'rgba(0,0,0,.26)'); bg.addColorStop(.5, 'rgba(128,128,128,.022)'); bg.addColorStop(1, 'rgba(255,255,255,.065)');
    ctx.fillStyle = bg; ctx.fillRect(L, T, pw, ph);
    if (mode !== 'rgb') {
      const tint = { r: 'rgba(255,72,105,.065)', g: 'rgba(40,224,142,.055)', b: 'rgba(68,154,255,.07)', l: 'rgba(220,235,248,.055)' }[mode];
      ctx.fillStyle = tint; ctx.fillRect(L, T, pw, ph);
    }
    // 四分位竖网格 + 四等分水平参考线（纵轴用满整个高度）。
    ctx.lineWidth = 1; ctx.strokeStyle = 'rgba(207,229,246,.10)';
    for (let i = 1; i < 4; i++) { const x = Math.round(L + pw * i / 4) + .5; ctx.beginPath(); ctx.moveTo(x, T); ctx.lineTo(x, B); ctx.stroke(); }
    for (let i = 1; i < 4; i++) { const y = Math.round(T + ph * i / 4) + .5; ctx.beginPath(); ctx.moveTo(L, y); ctx.lineTo(R, y); ctx.stroke(); }
    ctx.strokeStyle = 'rgba(207,229,246,.17)'; ctx.beginPath(); ctx.moveTo(L + pw * .5, T); ctx.lineTo(L + pw * .5, B); ctx.stroke();
    ctx.strokeStyle = 'rgba(207,229,246,.20)'; ctx.beginPath(); ctx.moveTo(L, B + .5); ctx.lineTo(R, B + .5); ctx.stroke();
    let series, displayMax, topShare;
    if (mode === 'rgb') {
      // 亮度轮廓也参与上限计算，保证灰阶线与 RGB 共用同一线性刻度时同样永不触顶。
      series = [ch[0], ch[1], ch[2], ch[3]];
      const sc = histogramAxisScale(series); displayMax = sc.displayMax; topShare = sc.topShare;
      const point = (arr, i) => [L + (i / (BINS - 1)) * pw, B - Math.min(1, arr[i] / displayMax) * ph];
      const curve = (arr, style, width, fillStyle) => {
        ctx.beginPath();
        for (let i = 0; i < BINS; i++) { const p = point(arr, i); if (i === 0) ctx.moveTo(p[0], p[1]); else ctx.lineTo(p[0], p[1]); }
        if (fillStyle) { ctx.save(); ctx.lineTo(R, B); ctx.lineTo(L, B); ctx.closePath(); ctx.fillStyle = fillStyle; ctx.fill(); ctx.restore(); }
        if (style) { ctx.beginPath(); for (let i = 0; i < BINS; i++) { const p = point(arr, i); if (i === 0) ctx.moveTo(p[0], p[1]); else ctx.lineTo(p[0], p[1]); } ctx.strokeStyle = style; ctx.lineWidth = width; ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.stroke(); }
      };
      // Photoshop RGB 复合：亮度灰阶轮廓铺底，R/G/B 彩色色域叠加；线性缩放各颜色使用同一纵轴，保留通道相对强度。
      curve(ch[3], 'rgba(235,244,252,.46)', 2.0, 'rgba(214,232,246,.085)');
      curve(ch[0], '#ff607a', 3.1, 'rgba(255,78,108,.16)');
      curve(ch[1], '#35e196', 3.1, 'rgba(48,222,143,.135)');
      curve(ch[2], '#55abff', 3.1, 'rgba(70,160,255,.16)');
    } else {
      const idx = { r: 0, g: 1, b: 2, l: 3 }[mode]; const arr = ch[idx];
      const sc = histogramAxisScale([arr]); displayMax = sc.displayMax; topShare = sc.topShare;
      const cfg = { r: { stroke: '#ff637e', top: 'rgba(255,82,112,.68)', bot: 'rgba(255,82,112,.07)' }, g: { stroke: '#38e39b', top: 'rgba(52,224,148,.60)', bot: 'rgba(52,224,148,.06)' }, b: { stroke: '#5aadff', top: 'rgba(75,164,255,.66)', bot: 'rgba(75,164,255,.07)' }, l: { stroke: '#eff6fd', top: 'rgba(232,242,252,.58)', bot: 'rgba(232,242,252,.07)' } }[mode];
      const pt = (i) => [L + (i / (BINS - 1)) * pw, B - Math.min(1, arr[i] / displayMax) * ph];
      ctx.beginPath(); ctx.moveTo(L, B); for (let i = 0; i < BINS; i++) { const p = pt(i); ctx.lineTo(p[0], p[1]); } ctx.lineTo(R, B); ctx.closePath();
      const grad = ctx.createLinearGradient(0, T, 0, B); grad.addColorStop(0, cfg.top); grad.addColorStop(1, cfg.bot); ctx.fillStyle = grad; ctx.fill();
      ctx.beginPath(); for (let i = 0; i < BINS; i++) { const p = pt(i); if (i === 0) ctx.moveTo(p[0], p[1]); else ctx.lineTo(p[0], p[1]); }
      ctx.strokeStyle = cfg.stroke; ctx.lineWidth = 3.4; ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.stroke();
    }
    ctx.restore();
    // 更新读写文字、选中状态与可测试数据。
    const setText = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
    const fmtPct = (v) => v <= 0 ? '0.0%' : (v < .05 ? '<0.1%' : v.toFixed(1) + '%');
    const lowText = fmtPct(st.lowPct), highText = fmtPct(st.highPct);
    setText('histMean', st.meanPct.toFixed(1) + '%'); setText('histShadowStat', lowText); setText('histHighlightStat', highText);
    setText('histShadowPct', lowText); setText('histHighlightPct', highText);
    const sub = document.querySelector('.hist-card .hist-title small'); if (sub) sub.textContent = HIST_MODE_TITLES[mode];
    document.querySelectorAll('.hist-tab[data-hist-channel]').forEach((tab) => { const on = tab.dataset.histChannel === mode; tab.classList.toggle('active', on); tab.setAttribute('aria-selected', on ? 'true' : 'false'); });
    const shadowBadge = document.getElementById('histShadowClip'), highlightBadge = document.getElementById('histHighlightClip');
    if (shadowBadge) { shadowBadge.classList.toggle('warn', st.lowPct >= .05 && st.lowPct < 1); shadowBadge.classList.toggle('alert', st.lowPct >= 1); }
    if (highlightBadge) { highlightBadge.classList.toggle('warn', st.highPct >= .05 && st.highPct < 1); highlightBadge.classList.toggle('alert', st.highPct >= 1); }
    canvas.dataset.drawn = '1'; canvas.dataset.bins = String(BINS); canvas.dataset.samples = String(histData.samples);
    canvas.dataset.mean = st.meanPct.toFixed(2); canvas.dataset.clipLow = st.lowPct.toFixed(3); canvas.dataset.clipHigh = st.highPct.toFixed(3); canvas.dataset.levels = String(st.levels);
    canvas.dataset.mode = mode; canvas.dataset.displayMax = displayMax.toFixed(3); canvas.dataset.topShare = topShare.toFixed(2); canvas.dataset.peakShare = (90).toFixed(1);
    const modeName = { rgb: 'RGB 复合', r: '红色通道', g: '绿色通道', b: '蓝色通道', l: '明度通道' }[mode];
    canvas.setAttribute('aria-label', '256 级摄影直方图 · ' + modeName + '（严格线性纵轴，最高峰留白至90%，绝不截顶）。平均亮度 ' + st.meanPct.toFixed(1) + '%，暗部溢出 ' + lowText + '，高光溢出 ' + highText + '。');
  }
  function drawHistogram(mode) {
    const canvas = document.getElementById('viewerHistogram');
    const img = document.getElementById('viewerPhoto');
    if (!canvas || !img) return;
    if (mode && HIST_MODE_TITLES[mode]) histMode = mode;
    if (!img.complete || !img.naturalWidth) {
      img.addEventListener('load', () => requestAnimationFrame(() => drawHistogram()), { once: true });
      return;
    }
    try {
      const key = String(img.currentSrc || img.src || '') + '|' + img.naturalWidth + 'x' + img.naturalHeight;
      if (!histData || histData.key !== key) histData = sampleHistogramData(img, key);
      renderHistogramPlot();
    } catch (err) {
      canvas.dataset.drawn = 'error';
      ['histMean', 'histShadowStat', 'histHighlightStat', 'histShadowPct', 'histHighlightPct'].forEach((id) => { const el = document.getElementById(id); if (el) el.textContent = '--'; });
    }
  }

  /* ───────── 模板 ───────── */
  function searchIcon(name) { return icon(name); }
  function itemFormat(item) {
    if (!item) return null;
    return XY.Media.formatOf(item.imageBlob) || XY.Media.formatOf({ name: item.filename || item.title || '', type: (item.imageBlob && item.imageBlob.type) || '' });
  }
  function isUnsupportedItem(item) {
    if (!item) return true;
    if (item.mediaError === 'unsupported') return true;
    // 已有缩略图的旧记录可继续显示；无法识别/无预览且不支持解析的记录明确标成不支持而不是永久占位。
    return XY.Media.isBlobBacked(item) && !(item.thumbBlob instanceof Blob) && !itemFormat(item);
  }
  function mediaExtLabel(item) {
    const m = /\.([a-z0-9]{1,6})$/i.exec(String((item && (item.filename || item.title)) || ''));
    return m ? m[1].toUpperCase() : '未知';
  }
  function unsupportedTileInner(item) {
    const fmt = itemFormat(item);
    const title = fmt && fmt.raw ? '无法预览' : '不支持';
    return '<span class="tile-unsupported">' + icon('image') + '<b>' + title + '</b><small>' + esc(mediaExtLabel(item)) + '</small></span>';
  }
  function unsupportedViewerHTML(item) {
    const fmt = itemFormat(item); const ext = mediaExtLabel(item);
    const reason = fmt && fmt.raw
      ? '这个 ' + ext + ' RAW 文件没有可用的内嵌 JPEG 预览，且不是本应用可解析的未压缩 DNG。'
      : ext + ' 不在支持范围内。';
    return '<div class="viewer-unsupported"><div class="viewer-unsupported-ic">' + icon('image') + '</div><strong>这台设备无法显示这种图片</strong><p>' + esc(reason) + '<br>支持 JPG、PNG、WebP、GIF、BMP 及常见 RAW（DNG、CR2/CR3、NEF、ARW、ORF、RAF、RW2）。<br>可点左下角垃圾桶删除这条旧记录。</p></div>';
  }
  function libraryGridHTML(list, extraClass) {
    const emptyAll = allLibrary().length === 0;
    const empty = emptyAll
      ? '<div class="lib-empty"><div class="empty-orb">' + icon('image') + '</div><strong>片单还是空的</strong><span>右滑打开侧栏，点「导入照片」<br>把想反复看的照片放进暗房。</span></div>'
      : '<div class="lib-empty"><div class="empty-orb">' + icon('search') + '</div><strong>没有找到对应的照片</strong><span>换个关键词，或在侧栏切换分类。</span></div>';
    if (!list.length) return '<div id="libGrid" class="photo-grid ' + (extraClass || '') + '"><div class="lib-empty-wrap">' + empty + '</div></div>';
    const selecting = S.ui.select.active && S.ui.select.source === 'library';
    const selected = new Set(selecting ? S.ui.select.ids : []);
    const tiles = list.map((it) => {
      const gsrc = XY.Media ? XY.Media.gridSrc(it) : (it.thumb || it.image);
      const bad = isUnsupportedItem(it);
      const imgTag = bad
        ? unsupportedTileInner(it)
        : (gsrc
        ? '<img src="' + esc(gsrc) + '" alt="' + esc(it.title) + '" loading="lazy" decoding="async" draggable="false">'
        : '<img class="thumb-pending" alt="' + esc(it.title) + '" decoding="async" draggable="false">');
      return '<button type="button" class="tile ' + (bad ? 'unsupported ' : (!gsrc ? 'pending ' : '')) + (selecting ? 'selectable ' : '') + (selected.has(it.id) ? 'selected' : '') + '" data-open="' + esc(it.id) + '" data-title="' + esc(it.title) + '" aria-pressed="' + (selecting ? selected.has(it.id) : 'false') + '" aria-label="' + (selecting ? (selected.has(it.id) ? '取消选择 ' : '选择 ') : (bad ? '查看不支持的图片 ' : '打开 ')) + esc(it.title) + '">' + imgTag + (selecting ? '<span class="select-badge">' + (selected.has(it.id) ? icon('check') : '') + '</span>' : '') + '</button>';
    }).join('');
    return '<div class="photo-grid cols-' + S.ui.zoom + ' ' + (extraClass || '') + '" id="libGrid" data-cols="' + S.ui.zoom + '">' + tiles + '</div>';
  }

  function renderLibrary() {
    const list = filteredLibrary();
    const selecting = S.ui.select.active && S.ui.select.source === 'library';
    const selectedCount = selecting ? S.ui.select.ids.length : 0;
    const resultText = S.ui.libQuery.trim() ? '找到 ' + list.length + ' 张照片' : '共 ' + list.length + ' 张照片';
    const top = selecting
      ? renderSelectionTop('library', selectedCount, list.length)
      : '<div class="lib-top"><label class="search-bar">' + icon('search') + '<input id="libSearch" type="text" inputmode="search" enterkeyhint="search" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="搜索照片或批注" aria-label="搜索片单" aria-describedby="libResultStatus" value="' + esc(S.ui.libQuery) + '"><button type="button" class="clear-btn" data-action="clearLibSearch" aria-label="清空搜索"' + (S.ui.libQuery ? '' : ' hidden') + '>' + icon('x') + '</button></label><span id="libResultStatus" class="sr-only" role="status" aria-live="polite">' + esc(resultText) + '</span></div>';
    return '<section class="view library-view ' + (selecting ? 'selecting' : '') + '" id="libraryView" aria-label="片单">' + top + libraryGridHTML(list) + '</section>';
  }

  // v0.10：输入时只原位换网格与清空按钮，不重建输入框、不丢焦点、不闪键盘。
  function applyLibrarySearch(value) {
    S.ui.libQuery = String(value == null ? '' : value);
    const grid = document.getElementById('libGrid');
    if (!grid) return;
    const list = filteredLibrary();
    const scrollTop = grid.scrollTop;
    grid.outerHTML = libraryGridHTML(list, 'lib-swapped');
    const fresh = document.getElementById('libGrid');
    if (fresh && scrollTop) fresh.scrollTop = scrollTop;
    const clear = document.querySelector('#libraryView .clear-btn'); if (clear) clear.hidden = !S.ui.libQuery;
    const status = document.getElementById('libResultStatus');
    if (status) status.textContent = S.ui.libQuery.trim() ? '找到 ' + list.length + ' 张照片' : '共 ' + list.length + ' 张照片';
  }

  function renderSelectionTop(source, selectedCount, total) {
    const allSelected = total > 0 && selectedCount >= total;
    return '<div class="select-top"><button type="button" class="select-pill" data-action="selectCancel">取消</button><div class="select-count"><strong>已选 ' + selectedCount + ' 项</strong><small>' + (total ? '轻点图片继续多选' : '当前没有可选图片') + '</small></div><button type="button" class="select-pill" data-action="selectAll"' + (total ? '' : ' disabled') + '>' + (allSelected ? '取消全选' : '全选') + '</button></div>';
  }

  function renderSelectionBar() {
    if (!S.ui.select.active) return renderDock();
    const n = S.ui.select.ids.length;
    if (S.ui.select.source === 'discover') {
      return '<nav class="select-bar single" aria-label="多选操作"><button type="button" class="select-action primary" data-action="batchRecAdd"' + (n ? '' : ' disabled') + '>' + icon('folder') + '添加到分组 · ' + n + ' 项</button></nav>';
    }
    const chosen = n ? S.ui.select.ids.map((id) => S.items.get(id)).filter(Boolean) : [];
    // 网络来源可保存；本机导入只有在系统相册查询确认原图已不存在（或旧壳无法查询）时才启用保存。
    const canSave = chosen.some((it) => it && (it.origin === 'online' || (it.origin === 'local' && !it.demo && galleryStatusCache.get(it.id)?.exists === false)));
    return '<nav class="select-bar" aria-label="多选操作">' +
      '<button type="button" class="select-action" data-action="batchAddGroups"' + (n ? '' : ' disabled') + '>' + icon('folder') + '添加到分组</button>' +
      '<button type="button" class="select-action" data-action="batchRemoveGroups"' + (n ? '' : ' disabled') + '>' + icon('check') + '移出分组</button>' +
      '<button type="button" class="select-action" data-action="batchSaveLocal"' + (canSave ? '' : ' disabled') + ' aria-disabled="' + (!canSave) + '">' + icon('download') + '保存到本地</button>' +
      '<button type="button" class="select-action danger" data-action="batchDeletePhotos"' + (n ? '' : ' disabled') + '>' + icon('trash') + '删除照片</button></nav>';
  }

  function renderDrawer() {
    const c = counts();
    const rows = [['all', '全部', 'grid'], ['ungrouped', '未分组', 'image'], ['favorite', '收藏', 'heart']]
      .map(([id, label, ic]) => '<button type="button" class="cat-row ' + (S.ui.filter === id ? 'active' : '') + '" data-filter="' + id + '">' + icon(ic) + '<span>' + label + '</span><b>' + c[id] + '</b></button>').join('');
    const groups = (S.settings.groups || []).map((g) => {
      const active = S.ui.filter === 'group:' + g.id;
      return '<div class="group-row ' + (active ? 'active' : '') + '">' +
        '<button type="button" class="group-main" data-filter="group:' + esc(g.id) + '" aria-label="筛选分组 ' + esc(g.name) + '"><span class="group-ic">' + icon('folder') + '</span><span class="group-name">' + esc(g.name) + '</span><b>' + (c['group:' + g.id] || 0) + '</b></button>' +
        '<button type="button" class="group-tool" data-group-rename="' + esc(g.id) + '" aria-label="重命名分组 ' + esc(g.name) + '">' + icon('pen') + '</button>' +
        '<button type="button" class="group-tool" data-group-delete="' + esc(g.id) + '" aria-label="删除分组 ' + esc(g.name) + '">' + icon('trash') + '</button></div>';
    }).join('');
    return '<div class="scrim drawer-scrim" data-action="closeDrawer"></div><aside class="drawer" id="drawer" aria-label="侧边栏">' +
      '<div class="drawer-brand"><div class="brand-orb"><img class="brand-logo" src="icons/icon.svg?v=0.20.0" alt="Photo 标志"></div><div><h2>Photo</h2><small>PHOTO · PRISM DARKROOM</small></div></div>' +
      '<button type="button" class="solid-btn import-primary" data-action="import">' + icon('plus') + '导入照片</button>' +
      '<p class="drawer-privacy">' + icon('lock') + '只读取你选中的照片 · 仅保存在本机</p>' +
      '<div class="drawer-rule"></div><nav class="cat-list drawer-scroll collection-list"><div class="collection-head"><span class="drawer-label">分类与分组</span><button type="button" class="group-new-btn" data-action="groupNew">' + icon('plus') + '新建分组</button></div>' + rows +
      (groups || '<p class="group-empty">还没有自定义分组，点「新建分组」创建一个。</p>') + '</nav>' +
      '<div class="drawer-bottom"><button type="button" class="home-dot" data-action="openAppearance" aria-label="主页：外观与图源设置" title="主页 · 外观与图源设置">' + icon('home') + '</button>' +
      '<div class="drawer-foot"><span>' + icon('lock') + '照片与批注只保存在这台设备</span><span>v0.10</span></div></div></aside>';
  }

  // 呼出/收起侧栏只增删抽屉与遮罩两层；收起先播完滑出动画，底下片单/推荐节点始终原样保留。
  function syncDrawerDom(open, immediate) {
    if (open) {
      clearTimeout(drawerCloseTimer); S.ui.drawer = true;
      const existing = document.getElementById('drawer');
      if (existing) {
        existing.classList.remove('is-closing');
        existing.style.removeProperty('--drawer-dx'); existing.style.transform = ''; existing.style.animation = ''; existing.style.transition = ''; existing.style.willChange = '';
        const sc = existing.previousElementSibling; if (sc && sc.classList.contains('drawer-scrim')) { sc.classList.remove('is-closing'); sc.style.opacity = ''; sc.style.transition = ''; }
      } else {
        $app.insertAdjacentHTML('beforeend', renderDrawer());
      }
      return;
    }
    const drawer = document.getElementById('drawer');
    S.ui.drawer = false;
    if (!drawer) return;
    const scrim = drawer.previousElementSibling;
    const finish = () => { if (drawer.isConnected) drawer.remove(); if (scrim && scrim.isConnected) scrim.remove(); };
    if (immediate || (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) { clearTimeout(drawerCloseTimer); finish(); return; }
    if (drawer.classList.contains('is-closing')) return;
    drawer.style.transform = ''; drawer.style.transition = ''; drawer.style.animation = ''; drawer.style.willChange = '';
    if (scrim && scrim.classList.contains('drawer-scrim')) { scrim.style.opacity = ''; scrim.style.transition = ''; }
    drawer.classList.add('is-closing');
    if (scrim && scrim.classList.contains('drawer-scrim')) scrim.classList.add('is-closing');
    clearTimeout(drawerCloseTimer);
    drawerCloseTimer = setTimeout(finish, 280);
  }
  function animateLayerClose(selector, finalize, ms) {
    const layer = document.querySelector(selector);
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!layer || reduce || layer.classList.contains('is-closing')) {
      if (layer && layer.classList.contains('is-closing')) return;
      finalize(); return;
    }
    layer.classList.add('is-closing');
    setTimeout(finalize, ms || 230);
  }

  /* 推荐：不再选片源，默认同时检索主页「图源」里已开启的全部来源（默认全部开启），结果交错整合、按原图去重 */
  function discoverSummary(d) {
    const used = d.used || [], failed = d.failed || [];
    if (!used.length) return '';
    let s = '已同时检索 ' + used.length + ' 个图源：' + used.join('、');
    if (failed.length) s += '；另有 ' + failed.length + ' 个本次没取到结果';
    s += '。可在侧栏「主页 → 图源」里增删来源。';
    return s;
  }
  function renderDiscover() {
    const d = S.ui.discover;
    const enabledSet = new Set(S.settings.enabledSources || []);
    const available = allSources().filter((s) => enabledSet.has(s.id));
    const selecting = S.ui.select.active && S.ui.select.source === 'discover';
    const selected = new Set(selecting ? S.ui.select.ids : []);
    let body = '';
    if (!available.length) {
      body = '<div class="notice"><div class="empty-orb">' + icon('sliders') + '</div><strong>还没有开启推荐图源</strong><p>去侧栏最下角的小房子，在「图源」里打开至少一个来源；打开后这里会自动同时检索全部已开启的图源。</p><button type="button" class="solid-btn" data-action="openSources">' + icon('sliders') + '去开启图源</button></div>';
    } else if (d.loading && !d.results.length) {
      body = '<div class="section-row"><h2>正在联网检索 · 全部 ' + available.length + ' 个图源</h2><span>请稍等</span></div><div class="skeleton-grid">' + '<div class="skeleton"></div>'.repeat(8) + '</div>';
    } else if (d.error && !d.results.length) {
      body = '<div class="notice"><div class="empty-orb">' + icon('info') + '</div><strong>没能完成检索</strong><p>' + esc(d.error) + '</p><button type="button" class="solid-btn" data-action="recRefresh">' + icon('refresh') + '再试一次</button></div>';
    } else if (!d.results.length) {
      body = '<div class="rec-empty"><div class="empty-orb">' + icon('search') + '</div><strong style="display:block;color:#f1f8fd;font-size:18px;margin-bottom:6px">' + (d.query ? '没有搜到匹配的灵感' : '这里还没有推荐') + '</strong><p>' + (d.query ? '试试更短的词、换个说法或英文关键词；搜索会同时查你已开启的全部图源，也可以在侧栏「主页 → 图源」里增减来源。' : '点右上角刷新，或在上方输入关键词；搜索会同时查你已开启的全部图源。') + '</p>' + (d.query ? '<button type="button" class="soft-btn" data-action="recClearQuery">清空关键词</button>' : '') + '</div>';
    } else {
      const cards = d.results.map((it, idx) => {
        const imported = S.items.has(it.id);
        const line = it.origin === 'online' ? (it.author || '原作者未提供') + ' · ' + String(it.license || '许可未知').replace(/ · .*/, '') : (it.provider || '');
        return '<button type="button" class="rec-card ' + (selecting ? 'selectable ' : '') + (selected.has(it.id) ? 'selected ' : '') + '" data-open="' + esc(it.id) + '" data-title="' + esc(it.title) + '" data-open-from="discover" aria-pressed="' + (selecting ? selected.has(it.id) : 'false') + '" aria-label="' + (selecting ? (selected.has(it.id) ? '取消选择 ' : '选择 ') : '打开推荐 ') + esc(it.title) + '"><img src="' + esc(proxySrc(it.image)) + '" data-fallback="' + esc(proxySrc(it.fullImage || it.image)) + '" alt="' + esc(it.title) + '" loading="' + (idx < 6 ? 'eager' : 'lazy') + '" decoding="async" referrerpolicy="no-referrer" draggable="false">' +
          '<span class="rec-source">' + esc(it.origin === 'online' && it.via === 'index' ? (it.originHost || it.provider) : it.provider) + '</span>' + (imported ? '<span class="rec-imported" aria-label="已导入">' + icon('check') + '</span>' : '') + (selecting ? '<span class="select-badge">' + (selected.has(it.id) ? icon('check') : '') + '</span>' : '') +
          '<span class="rec-meta"><strong>' + esc(it.title) + '</strong><small>' + esc(line) + '</small></span></button>';
      }).join('');
      const summary = discoverSummary(d);
      body = (summary ? '<div class="rec-via">' + icon('info') + '<span>' + esc(summary) + '</span></div>' : '') + '<div class="section-row"><h2>全部图源 · 联网结果</h2><span>' + d.results.length + ' 张灵感 · 点开即看</span></div><div class="rec-grid">' + cards + '</div>';
    }
    const top = selecting
      ? renderSelectionTop('discover', selected.size, d.results.length)
      : '<header class="disc-head"><div><h1>推荐</h1></div><button type="button" class="round-btn ' + (d.loading ? 'spinning' : '') + '" data-action="recRefresh" aria-label="刷新当前推荐" title="刷新当前推荐">' + icon('refresh') + '</button></header>' +
        '<form class="search-bar disc-search" id="recForm" autocomplete="off" role="search">' + icon('search') + '<input id="recQuery" type="search" placeholder="搜摄影师、风格或画面…" aria-label="搜索推荐" value="' + esc(d.query) + '"><button type="submit" class="search-go" aria-label="开始搜索">' + icon('arrow-up-right') + '</button></form>';
    return '<section class="view discover-view" id="discoverView" aria-label="推荐"><div class="disc-scroll ' + (selecting ? 'selecting' : '') + '">' + top + body + '</div></section>';
  }

  function renderViewer() {
    const v = S.ui.viewer; const item = currentItem();
    if (!item) {
      return '<section class="view viewer-view" aria-label="抽片"><div class="viewer-empty"><div class="empty-orb">' + icon('aperture') + '</div><strong>这里暂时没有照片</strong><p>去片单挑一张，或从推荐里带一张回来。</p><button type="button" class="soft-btn" data-tab="library">' + icon('grid') + '去片单</button></div></section>';
    }
    const inLib = S.items.has(item.id);
    const fav = inLib && !!item.favorite;
    const bad = isUnsupportedItem(item);
    const imageUrl = bad ? '' : viewerDisplaySource(item);
    const fallbackUrl = XY.Media.hasLocal(item) ? (item.image || imageUrl) : proxySrc(item.fullImage || item.image || imageUrl);
    const initialRot = normalizeRotation(v.rotation || item.rotation || 0);
    const plusLabel = !inLib && item.origin === 'online' ? '导入并加入分组' : '加入分组';
    const hasPanel = v.sheet === 'info' || v.sheet === 'note';
    const panelClass = !hasPanel ? '' : (v.sheet === 'info' ? ' panel-info' : (inLib && item.note && !v.noteEditing ? ' panel-note-view' : ' panel-note-edit'));
    return '<section class="view viewer-view ' + (hasPanel ? 'has-panel' : '') + panelClass + '" id="viewerView" data-viewer-source="' + esc(v.source || 'library') + '" aria-label="抽片">' +
      (bad ? '<div class="viewer-bg"></div>' : '<div class="viewer-bg" style="background-image:url(&quot;' + esc(XY.Media.gridSrc(item) || item.thumb || item.image) + '&quot;)"></div>') +
      '<div class="viewer-stage" id="viewerStage">' + (bad
        ? '<img id="viewerPhoto" alt="" hidden>' + unsupportedViewerHTML(item)
        : '<img id="viewerPhoto" src="' + esc(imageUrl) + '" data-fallback="' + esc(fallbackUrl) + '" alt="' + esc(item.title) + '" decoding="async" draggable="false" style="transform:rotate(' + initialRot + 'deg)">') + '</div>' +
      '<header class="viewer-top"><button type="button" class="round-btn" data-action="viewerBack" aria-label="返回">' + icon('arrow-left') + '</button><div class="viewer-count">' + pad(v.index + 1, 3) + ' / ' + pad(v.queue.length, 3) + '</div><button type="button" class="round-btn heart-btn ' + (fav ? 'fav' : '') + '" data-action="toggleFav" aria-label="' + (fav ? '取消收藏' : '收藏') + '">' + icon('heart') + '</button></header>' +
      '<button type="button" class="viewer-corner trash" data-action="viewerTrash" aria-label="删除照片或移出分组">' + icon('trash') + '</button>' +
      '<button type="button" class="viewer-corner add" data-action="viewerPlus" aria-label="' + plusLabel + '">' + icon('plus') + '</button>' +
      (v.sheet === 'info' ? renderInfoSheet(item, inLib) : '') + (v.sheet === 'note' ? renderNoteSheet(item, inLib) : '') + (v.sheet === 'trash' ? renderTrashSheet(item, inLib) : '') + '</section>';
  }

  function renderInfoSheet(item, inLib) {
    const online = item.origin === 'online';
    const indexed = online && (item.via === 'index' || item.direct === false);
    let rows = '';
    const sourceName = online ? (item.provider || '在线推荐') + (indexed ? ' · 开放索引' : ' · 直连') : '本机相册';
    rows += '<div class="info-row"><span class="info-key">来源</span><div class="info-val">' + esc(sourceName) + '<small>' + (online ? (inLib ? '已收入片单' : '来自推荐 · 尚未收入片单') + (indexed && item.originHost ? ' · 原图站点 ' + esc(item.originHost) : '') : '从这台设备选择导入') + '</small>' + (item.sourceUrl && safeHref(item.sourceUrl) ? '<small><a href="' + esc(safeHref(item.sourceUrl)) + '" target="_blank" rel="noopener noreferrer">查看原作与出处 ' + icon('external') + '</a></small>' : '') + '</div></div>';
    if (online) rows += '<div class="info-row"><span class="info-key">作者</span><div class="info-val">' + esc(item.author || (item.demo ? '演示作者' : '原作者未提供')) + (item.demo ? '<small>演示作者 · 仅用于界面预览</small>' : (item.author ? '<small>作品版权归原作者所有</small>' : '<small>索引结果未返回作者名，可点上方出处到原站确认</small>')) + '</div></div>';
    if (online) rows += '<div class="info-row"><span class="info-key">许可</span><div class="info-val">' + esc(item.license || '许可未知') + '</div></div>';
    if (indexed) rows += '<div class="info-row"><span class="info-key">抓取方式</span><div class="info-val" style="font-weight:420;font-size:12.5px;line-height:1.7">该来源未开放匿名直连，通过开放图片索引取回；卡片显示实际原图域名，不等同于平台站内原帖。</div></div>';
    if (inLib) {
      const names = (item.groups || []).map((gid) => groupName(gid)).filter(Boolean);
      rows += '<div class="info-row"><span class="info-key">分组</span><div class="info-val"><div class="info-tags">' + (names.length ? names.map((name) => '<span class="info-tag">' + esc(name) + '</span>').join('') : '<span class="info-tag">未分组</span>') + '</div></div></div>';
    }
    if ((item.tags || []).length) rows += '<div class="info-row"><span class="info-key">标签</span><div class="info-val"><div class="info-tags">' + item.tags.map((t) => '<span class="info-tag">' + esc(t) + '</span>').join('') + '</div></div></div>';
    const tip = online && !inLib ? '<div class="info-tip">' + icon('download') + '<span>这是推荐里的一条线上灵感。写下批注或点 <b>♡</b> 收藏，就会把图片下载到本机片单并保存；点右下角 <b>＋</b> 也可以选择分组导入。</span></div>' : '';
    const hist = '<div class="hist-card" role="group" aria-label="摄影直方图"><div class="hist-head"><div class="hist-title"><strong>直方图</strong><small>RGB COMPOSITE · 256 LEVELS</small></div><div class="hist-legend" aria-label="亮度与红绿蓝曲线图例"><span class="lum"><i></i>亮度 L</span><span class="r"><i></i>红 R</span><span class="g"><i></i>绿 G</span><span class="b"><i></i>蓝 B</span></div></div>' +
      '<div class="hist-tabs" role="tablist" aria-label="直方图通道"><button type="button" role="tab" class="hist-tab active" data-hist-channel="rgb" aria-selected="true">RGB</button><button type="button" role="tab" class="hist-tab" data-hist-channel="r" aria-selected="false">红 R</button><button type="button" role="tab" class="hist-tab" data-hist-channel="g" aria-selected="false">绿 G</button><button type="button" role="tab" class="hist-tab" data-hist-channel="b" aria-selected="false">蓝 B</button><button type="button" role="tab" class="hist-tab" data-hist-channel="l" aria-selected="false">明度 L</button></div>' +
      '<div class="hist-plot"><canvas id="viewerHistogram" width="1360" height="560" role="img" aria-label="256 级摄影直方图：RGB 复合，纵向线性自适应"></canvas>' +
      '<div class="hist-clip shadow" id="histShadowClip" title="暗部溢出：亮度 ≤ 2/255 的像素占比"><i class="clip-tri" aria-hidden="true"></i><span id="histShadowPct">--</span></div>' +
      '<div class="hist-clip highlight" id="histHighlightClip" title="高光溢出：任一通道 ≥ 253/255 的像素占比"><span id="histHighlightPct">--</span><i class="clip-tri" aria-hidden="true"></i></div></div>' +
      '<div class="hist-axis"><span>暗部 0</span><span>64</span><span>128</span><span>192</span><span>高光 255</span></div>' +
      '<div class="hist-stats"><span><i class="hs-dot lum"></i>平均亮度 <b id="histMean">--</b></span><span><i class="hs-dot low"></i>暗部溢出 <b id="histShadowStat">--</b></span><span><i class="hs-dot high"></i>高光溢出 <b id="histHighlightStat">--</b></span></div></div>';
    return '<div class="viewer-docked" data-dock="info"><section class="sheet viewer-panel info-sheet" role="region" aria-label="详细信息"><div class="sheet-handle"></div>' +
      '<div class="sheet-head info-head"><div style="min-width:0"><div class="eyebrow">DETAILS · 详细信息</div></div><button type="button" class="sheet-close" data-action="closeSheet" aria-label="关闭详情">' + icon('x') + '</button></div>' +
      hist + '<div class="info-card">' + rows + '</div>' + tip + '<div class="sheet-gesture-tip">' + icon('arrow-down') + '<span>下滑或点右上角收起</span></div></section>' +
      '<div class="panel-scroll-rail" id="panelScrollRail" aria-hidden="true"><i id="panelScrollThumb"></i></div></div>';
  }

  function renderNoteSheet(item, inLib) {
    const draft = S.ui.viewer.noteDraft || '';
    const hint = item.note ? '点击文字即可修改 · 自动保存' : (inLib ? '点击文字即可批注 · 自动保存' : '写下批注即自动导入片单 · 仅保存在本机');
    return '<div class="viewer-docked" data-dock="note"><section class="sheet viewer-panel note-sheet simple-note" role="region" aria-label="批注"><div class="sheet-handle"></div>' +
      '<textarea id="noteText" class="simple-note-input" maxlength="300" placeholder="点击这里，写下你看见的…" aria-label="批注内容，' + (inLib ? '点击即可书写或修改，自动保存' : '写完后自动保存并导入片单') + '" spellcheck="false">' + esc(draft) + '</textarea>' +
      '<div class="simple-note-foot"><span id="noteHint">' + hint + '</span><span id="noteCount">' + draft.length + ' / 300</span></div></section></div>';
  }

  function renderClassify() {
    const c = S.ui.classify; if (!c) return '';
    const item = getItem(c.id); if (!item) return '';
    const existing = !!c.existing;
    const selected = new Set(c.selected || []);
    const groups = S.settings.groups || [];
    const rows = groups.map((g) => '<button type="button" class="group-pick-row ' + (selected.has(g.id) ? 'active' : '') + '" data-action="toggleClassifyGroup" data-gid="' + esc(g.id) + '" aria-pressed="' + (selected.has(g.id) ? 'true' : 'false') + '"><span class="pick-box">' + (selected.has(g.id) ? icon('check') : '') + '</span><span class="pick-ic">' + icon('folder') + '</span><span class="pick-name">' + esc(g.name) + '</span></button>').join('');
    const authorLine = item.origin === 'online' ? (item.provider || '在线推荐') + ' · ' + (item.author || item.originHost || '原作者未提供') : '本机相册 · 已收入片单';
    const actionLabel = existing ? ('保存分组' + (selected.size ? ' · 已选 ' + selected.size : '')) : ('确认导入' + (selected.size ? ' · 加入 ' + selected.size + ' 个分组' : ' · 暂不分组'));
    return '<div class="sheet-layer"><div class="sheet-scrim" data-action="cancelClassify"></div><section class="sheet classify-sheet" role="dialog" aria-label="' + (existing ? '加入分组' : '导入并加入分组') + '" aria-modal="true"><div class="sheet-handle"></div>' +
      '<div class="sheet-head"><div><div class="eyebrow">' + (existing ? 'ADD TO GROUPS · 可重复加入' : 'SAVE & GROUPS · 收入片库并分组') + '</div><h2>' + (existing ? '加入分组' : '导入并加入分组') + '</h2></div><button type="button" class="sheet-close" data-action="cancelClassify" aria-label="关闭分组面板">' + icon('x') + '</button></div>' +
      '<div class="classify-preview"><img src="' + esc(item.thumb || item.image) + '" alt=""><div style="min-width:0;flex:1"><strong>' + esc(item.title) + '</strong><small>' + esc(authorLine) + '</small></div></div>' +
      '<p class="group-pick-tip">一张照片可以同时加入多个分组；已加入的也可以再次勾选确认，不会重复保存照片。</p>' +
      '<div class="group-pick-list">' + (rows || '<div class="group-pick-empty">' + icon('folder') + '<span>还没有分组。先回侧栏点「＋ 新建」，再回来加入。</span></div>') + '</div>' +
      (!existing && item.origin === 'online' ? '<p class="group-import-note">' + icon('download') + '<span>确认后会先把图片下载到本机片单（来源与作者一并记录），再写入你勾选的分组。</span></p>' : '') +
      '<button type="button" class="solid-btn group-confirm-btn" data-action="confirmClassify">' + icon(existing ? 'check' : 'download') + '<span class="btn-label">' + esc(actionLabel) + '</span></button>' +
      '<p class="classify-foot">' + (existing ? '只调整这张照片的分组 · 原图、批注与收藏不会丢失' : '未勾选分组也会导入片单 · 本机保存的是下载后的副本') + '</p></section></div>';
  }

  function renderAppearance() {
    const d = S.ui.appearanceDraft; if (!d) return '';
    const tab = S.ui.homeTab === 'sources' ? 'sources' : 'appearance';
    const tabs = '<div class="home-tabs" role="tablist" aria-label="主页设置"><button type="button" role="tab" aria-selected="' + (tab === 'appearance') + '" class="home-tab ' + (tab === 'appearance' ? 'active' : '') + '" data-home-tab="appearance">' + icon('aperture') + '外观</button><button type="button" role="tab" aria-selected="' + (tab === 'sources') + '" class="home-tab ' + (tab === 'sources' ? 'active' : '') + '" data-home-tab="sources">' + icon('sliders') + '图源</button></div>';
    let inner = '';
    if (tab === 'sources') {
      const enabled = new Set(d.enabledSources || []);
      const rows = XY.SOURCES.map((s) => {
        const on = enabled.has(s.id);
        return '<button type="button" class="source-toggle-row ' + (on ? 'active' : '') + '" data-action="toggleSourceSetting" data-source-id="' + esc(s.id) + '" aria-pressed="' + on + '"><span class="source-monogram">' + esc(s.name.replace(/[^A-Za-z0-9]/g, '').slice(0, 2).toUpperCase() || '•') + '</span><span class="source-toggle-text"><strong>' + esc(s.name) + '</strong><small>' + esc(XY.SOURCE_NOTES[s.id] || '公开检索，直连失败时使用开放索引兜底。') + '</small></span><span class="switch ' + (on ? 'on' : '') + '"><i></i></span></button>';
      }).join('');
      const customs = Array.isArray(d.customSources) ? d.customSources : [];
      const customRows = customs.map((s) => {
        const on = enabled.has(s.id);
        return '<div class="custom-source-row"><button type="button" class="source-toggle-row custom-source-main ' + (on ? 'active' : '') + '" data-action="toggleSourceSetting" data-source-id="' + esc(s.id) + '" aria-pressed="' + on + '"><span class="source-monogram custom">' + icon('external') + '</span><span class="source-toggle-text"><strong>' + esc(s.name) + '</strong><small>' + esc(hostOfUrl(s.url) || '自定义网页') + ' · 读取该网页中的图片</small></span><span class="switch ' + (on ? 'on' : '') + '"><i></i></span></button><button type="button" class="custom-source-remove" data-action="removeCustomSource" data-source-id="' + esc(s.id) + '" aria-label="删除自定义图源 ' + esc(s.name) + '" title="删除自定义图源">' + icon('trash') + '</button></div>';
      }).join('');
      const c = S.ui.customSourceDraft;
      const form = c
        ? '<form class="custom-source-form" id="customSourceForm" autocomplete="off" novalidate><div class="custom-source-form-head"><strong>添加自定义图源</strong><button type="button" class="mini-x" data-action="cancelCustomSource" aria-label="取消添加">' + icon('x') + '</button></div>' +
          '<label for="customSourceName">图源名称</label><input id="customSourceName" type="text" maxlength="24" placeholder="例如：我的灵感收藏夹" value="' + esc(c.name || '') + '">' +
          '<label for="customSourceUrl">网页网址</label><input id="customSourceUrl" type="url" inputmode="url" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="2048" placeholder="https://example.com/photos" value="' + esc(c.url || '') + '">' +
          '<p class="custom-source-help">读取这个公开网页里的图片。想让关键词参与检索，可在网址里写 <code>{query}</code>（关键词）和 <code>{page}</code>（页码）。</p>' +
          '<div class="custom-source-form-actions"><button type="button" class="soft-btn" data-action="cancelCustomSource">取消</button><button type="submit" class="solid-btn">' + icon('plus') + '添加来源</button></div></form>'
        : (customs.length >= 12 ? '<p class="custom-source-limit">已添加 12 个自定义图源（本机上限）</p>' : '<button type="button" class="add-custom-source-btn" data-action="showCustomSourceForm">' + icon('plus') + '添加自定义图源</button>');
      inner = '<p class="appearance-sub">选择「推荐」里要出现和参与检索的来源。安卓版直接使用这台手机的移动网络/Wi‑Fi 联网检索与下载，不需要电脑或其他服务；关闭的来源不会发出请求。</p>' +
        (customRows ? '<div class="custom-source-heading"><span>自定义图源</span><small>' + customs.length + ' / 12</small></div><div class="custom-source-list">' + customRows + '</div>' : '') + form +
        '<div class="custom-source-heading builtin-source-heading"><span>内置图源</span><small>' + XY.SOURCES.length + ' 个</small></div>' +
        '<div class="source-setting-list">' + rows + '</div>' +
        '<div class="appearance-note">' + icon('info') + '<span>公开图库/索引与自定义网页都由手机自己访问，导入时保存到自己的片单。公开索引的图片版权归原作者，卡片会标注实际来源站点；需要登录或由脚本动态加载的网页可能读不到图片。</span></div>' +
        '<button type="button" class="solid-btn" data-action="applyAppearance">' + icon('check') + '应用图源设置</button>';
    } else {
      const hue = XY.normalizeHue(d.hue);
      const hueTheme = XY.hueTheme(hue);
      inner = '<div class="hue-picker"><div class="field-label hue-head"><span class="hue-current"><i class="hue-chip" aria-hidden="true"></i><span>界面主色</span></span><output id="hueOut" for="hueRange">' + hue + '° · ' + esc(hueTheme.name) + '</output></div>' +
        '<div class="hue-track"><input class="hue-range" id="hueRange" type="range" min="0" max="360" step="1" value="' + hue + '" aria-label="界面主色（色相）" aria-valuetext="' + hue + ' 度 ' + esc(hueTheme.name) + '"></div>' +
        '<div class="hue-ticks" aria-hidden="true"><span>红</span><span>橙</span><span>黄</span><span>绿</span><span>青</span><span>蓝</span><span>紫</span><span>红</span></div></div>' +
        '<div class="field-label"><span>玻璃通透度</span><output id="opacityOut">' + d.opacity + '%</output></div><input class="glass-range range-clarity" id="opacityRange" type="range" min="15" max="100" step="1" value="' + d.opacity + '" aria-label="玻璃通透度" aria-valuetext="' + d.opacity + '%"><div class="range-ends"><span>乳白磨砂 · 厚</span><span>透明薄片 · 清</span></div>' +
        '<div class="field-label"><span>高光强度</span><output id="highlightOut">' + d.highlight + '%</output></div><input class="glass-range range-highlight" id="highlightRange" type="range" min="0" max="100" step="1" value="' + d.highlight + '" aria-label="高光强度" aria-valuetext="' + d.highlight + '%"><div class="range-ends"><span>沉静无光</span><span>耀眼银辉</span></div>' +
        '<button type="button" class="toggle-row" data-action="toggleDynamic"><div><strong>动态高光</strong><small>背景光晕缓慢呼吸；照片本身始终保持原色</small></div><span class="switch ' + (d.dynamic ? 'on' : '') + '"><i></i></span></button>' +
        '<button type="button" class="solid-btn" data-action="applyAppearance">' + icon('check') + '应用这套外观</button>';
    }
    return '<div class="appearance-layer"><div class="sheet-scrim" data-action="closeAppearance"></div><section class="sheet appearance-sheet home-sheet" role="dialog" aria-label="主页 · 外观与图源设置" aria-modal="true"><div class="sheet-handle"></div>' +
      '<div class="sheet-head"><div><div class="eyebrow">HOME · LIQUID LAB</div><h2 class="appearance-title">' + (tab === 'sources' ? '管理推荐图源。' : '给暗房，换一种颜色。') + '</h2></div><button type="button" class="sheet-close" data-action="closeAppearance" aria-label="关闭主页设置">' + icon('x') + '</button></div>' + tabs + inner + '</section></div>';
  }

  function renderTrashSheet(item, inLib) {
    const names = (item.groups || []).map((gid) => groupName(gid)).filter(Boolean);
    const groupHint = !inLib ? '先点右下角 ＋ 导入，才会加入分组' : (names.length ? '当前已在 ' + names.length + ' 个分组：' + names.join('、') : '这张照片还没有加入任何分组');
    return '<div class="sheet-layer"><div class="sheet-scrim" data-action="closeSheet"></div><section class="sheet trash-sheet" role="dialog" aria-label="删除与管理" aria-modal="true"><div class="sheet-handle"></div>' +
      '<div class="sheet-head"><div><div class="eyebrow">MANAGE · 删除与管理</div><h2>要处理什么？</h2></div><button type="button" class="sheet-close" data-action="closeSheet" aria-label="关闭">' + icon('x') + '</button></div>' +
      '<div class="trash-preview"><img src="' + esc(item.thumb || item.image) + '" alt=""><div><strong>' + esc(item.title) + '</strong><small>' + esc(inLib ? '已在本机片单' : '仅来自推荐，尚未收入片单') + '</small></div></div>' +
      '<div class="trash-choices">' +
      '<button type="button" class="trash-choice danger" data-action="trashDeletePhoto"><span class="trash-choice-ic">' + icon('trash') + '</span><span class="trash-choice-text"><strong>删除照片</strong><small>' + (inLib ? '从 Photo 片单移除这张照片及其批注、收藏、分组记录' : '从推荐列表隐藏这条线上灵感，可撤销') + '</small></span>' + icon('chevron-right') + '</button>' +
      '<button type="button" class="trash-choice ' + (inLib && names.length ? '' : 'is-empty') + '" data-action="trashRemoveGroups"><span class="trash-choice-ic">' + icon('folder') + '</span><span class="trash-choice-text"><strong>删除该照片的分组</strong><small>' + esc(groupHint) + '</small></span>' + icon('chevron-right') + '</button>' +
      '</div><p class="classify-foot">删除分组只会让照片退出分组，照片、批注和收藏都保留。</p></section></div>';
  }

  function renderDeleteModal() {
    const m = S.ui.modal; if (!m) return '';
    if (m.type === 'removeGroups') {
      const item = getItem(m.id); if (!item) return '';
      const ids = (item.groups || []).filter((gid) => groupName(gid));
      const chosen = new Set(m.selected || []);
      const rows = ids.map((gid) => '<button type="button" class="group-pick-row ' + (chosen.has(gid) ? 'active' : '') + '" data-action="toggleRemoveGroup" data-gid="' + esc(gid) + '" aria-pressed="' + chosen.has(gid) + '"><span class="pick-box">' + (chosen.has(gid) ? icon('check') : '') + '</span><span class="pick-ic">' + icon('folder') + '</span><span class="pick-name">' + esc(groupName(gid)) + '</span></button>').join('');
      return '<div class="sheet-layer"><div class="sheet-scrim" data-action="cancelRemoveGroups"></div><section class="sheet remove-groups-sheet" role="dialog" aria-label="删除该照片的分组" aria-modal="true"><div class="sheet-handle"></div>' +
        '<div class="sheet-head"><div><div class="eyebrow">REMOVE FROM GROUPS · 仅移出分组</div><h2>删除哪些分组？</h2></div><button type="button" class="sheet-close" data-action="cancelRemoveGroups" aria-label="关闭">' + icon('x') + '</button></div>' +
        '<div class="classify-preview"><img src="' + esc(item.thumb || item.image) + '" alt=""><div style="min-width:0;flex:1"><strong>' + esc(item.title) + '</strong><small>只让这张照片退出所选分组 · 不删除照片本身</small></div></div>' +
        '<div class="group-pick-list">' + rows + '</div>' +
        '<div class="remove-group-actions"><button type="button" class="soft-btn" data-action="removeAllGroups">移出全部分组</button><button type="button" class="solid-btn" data-action="confirmRemoveGroups" ' + (chosen.size ? '' : 'disabled') + '>' + icon('check') + '<span class="btn-label">移除所选' + (chosen.size ? ' · ' + chosen.size : '') + '</span></button></div></section></div>';
    }
    if (m.type === 'batchDelete') {
      const n = (m.ids || []).length;
      return '<div class="modal-layer"><div class="modal-card" role="alertdialog" aria-modal="true" aria-label="移除照片"><div class="modal-icon">' + icon('trash') + '</div><h3>删除这 ' + n + ' 张照片？</h3><p>它们会从 Photo 的片单中移除。<br>手机相册里的原图不受影响。<br>已写批注、收藏标记和分组记录也会一起清除。</p><div class="modal-actions"><button type="button" class="soft-btn" data-action="cancelDelete">取消</button><button type="button" class="solid-btn" data-action="confirmBatchDelete">删除 ' + n + ' 张</button></div></div></div>';
    }
    if (m.type !== 'delete') return '';
    const item = getItem(m.id); if (!item) return '';
    return '<div class="modal-layer"><div class="modal-card" role="alertdialog" aria-modal="true" aria-label="移除照片"><div class="modal-icon">' + icon('trash') + '</div><h3>删除这张照片？</h3><p>它会从 Photo 的片单中移除。<br>手机相册里的原图不受影响。<br>已写批注、收藏标记和分组记录也会一起清除。</p><div class="modal-actions"><button type="button" class="soft-btn" data-action="cancelDelete">取消</button><button type="button" class="solid-btn" data-action="confirmDelete">删除</button></div></div></div>';
  }

  function renderGroupDialog() {
    const g = S.ui.groupDialog; if (!g) return '';
    const target = g.id ? (S.settings.groups || []).find((x) => x.id === g.id) : null;
    if (g.mode !== 'new' && !target) return '';
    const del = g.mode === 'delete';
    const editing = g.mode === 'rename';
    const title = del ? '删除分组' : editing ? '重命名分组' : '新建分组';
    const desc = del ? '删除分组「' + esc(target.name) + '」？' : editing ? '给这个分组换一个更容易记住的名字。' : '按你的观看主题建立分组，例如「雨夜」「胶片人像」。';
    const body = del ? '' : '<input id="groupNameInput" class="group-name-input" type="text" maxlength="20" autocomplete="off" placeholder="输入分组名称（最多 20 字）" aria-label="分组名称" value="' + esc(g.name || '') + '">';
    return '<div class="modal-layer group-dialog-layer"><div class="modal-card glass-card group-dialog-card" role="dialog" aria-modal="true" aria-label="' + title + '"><div class="modal-icon">' + icon(del ? 'trash' : 'folder') + '</div><h3>' + title + '</h3><p>' + desc + '<br><small>' + (del ? '照片不会被删除，只会移出这个分组。' : editing ? '重命名不会影响照片和已有分组关系。' : '保存后会立刻出现在侧栏「我的分组」。') + '</small></p>' + body + '<div class="modal-actions"><button type="button" class="soft-btn" data-action="groupDialogCancel">取消</button><button type="button" class="solid-btn ' + (del ? 'danger-solid' : '') + '" data-action="groupDialogConfirm">' + (del ? '删除分组' : editing ? '保存名称' : '创建分组') + '</button></div></div></div>';
  }

  function renderBatchSheet() {
    const b = S.ui.batch; if (!b) return '';
    const groups = S.settings.groups || [];
    const chosen = new Set(b.selectedGroups || []);
    const n = (b.ids || []).length;
    const adding = b.kind === 'add' || b.kind === 'addRec';
    const fromRec = b.kind === 'addRec';
    const info = counts();
    const rows = groups.map((g) => {
      const active = chosen.has(g.id);
      const total = info['group:' + g.id] || 0;
      const membership = fromRec && !adding ? '' : '<span class="group-pick-total">' + total + ' 张</span>';
      return '<button type="button" class="group-pick-row ' + (active ? 'active' : '') + '" data-action="batchPickGroup" data-gid="' + esc(g.id) + '" aria-pressed="' + active + '"><span class="pick-box">' + (active ? icon('check') : '') + '</span><span class="pick-ic">' + icon('folder') + '</span><span class="pick-name">' + esc(g.name) + '</span>' + membership + '</button>';
    }).join('');
    const title = adding ? '添加到分组' : '移出分组';
    const eyebrow = adding ? (fromRec ? 'IMPORT & ADD · 导入并加入分组' : 'ADD TO GROUPS · 批量添加') : 'REMOVE FROM GROUPS · 批量移出';
    const sub = adding
      ? (fromRec ? '已选 ' + n + ' 张灵感，选一个分组一起加入。还没下载的会先保存到本机片单，再写入这个分组。' : '把已选的 ' + n + ' 张照片加入下面同一个分组，照片原来所在的其他分组会保留。')
      : '从已选的 ' + n + ' 张照片中移出下面勾选的一个或多个分组；照片、批注和收藏都会保留。';
    const picked = groups.filter((g) => chosen.has(g.id));
    const actionText = adding
      ? (picked.length ? (fromRec ? '导入并加入「' + picked[0].name + '」' : '加入「' + picked[0].name + '」') : (fromRec ? '先选一个要加入的分组' : '先选一个分组'))
      : (picked.length ? '移出所选 ' + picked.length + ' 个分组' : '先勾选要移出的分组');
    return '<div class="sheet-layer"><div class="sheet-scrim" data-action="closeBatch"></div><section class="sheet batch-sheet" role="dialog" aria-label="' + title + '" aria-modal="true"><div class="sheet-handle"></div>' +
      '<div class="sheet-head"><div><div class="eyebrow">' + eyebrow + '</div><h2>' + title + '</h2></div><button type="button" class="sheet-close" data-action="closeBatch" aria-label="关闭分组面板">' + icon('x') + '</button></div>' +
      '<p class="batch-sub">' + sub + '</p>' +
      '<div class="group-pick-list">' + (rows || '<div class="group-pick-empty">' + icon('folder') + '<span>还没有自定义分组。可以先建一个，再回来批量加入。</span></div>') + '<button type="button" class="group-new-btn batch-create-btn" data-action="groupNew" style="align-self:flex-start">' + icon('plus') + '新建分组</button></div>' +
      (adding ? '' : '<div class="batch-remove-all"><button type="button" data-action="batchRemoveAll">' + icon('trash') + '移出已选照片的全部分组</button></div>') +
      '<button type="button" class="solid-btn group-confirm-btn" data-action="confirmBatchGroups"' + (chosen.size ? '' : ' disabled') + '>' + icon(adding ? (fromRec ? 'download' : 'check') : 'x') + '<span class="btn-label">' + esc(actionText) + '</span></button>' +
      '<p class="classify-foot">' + (adding ? (fromRec ? '下载到本机片单后，来源、作者与许可会一并保留。' : '一个照片可以同时在多个分组里，可重复添加，不会复制照片。') : '这里只改变分组关系，不会删除分组本身，也不会删除照片。') + '</p></section></div>';
  }

  const DOCK_ITEMS = [['library', 'grid', '片库'], ['viewer', 'aperture', '抽片'], ['discover', 'sparkles', '推荐'], ['tinge', 'palette', '调色']];
  function renderDock() {
    const tab = S.ui.tab;
    const idx = Math.max(0, DOCK_ITEMS.findIndex((x) => x[0] === tab));
    const btns = DOCK_ITEMS.map(([id, ic, label]) => '<button type="button" class="dock-btn ' + (tab === id ? 'active' : '') + '" data-tab="' + id + '" aria-label="' + label + '"' + (tab === id ? ' aria-current="page"' : '') + '>' + icon(ic) + '</button>').join('');
    return '<nav class="dock" data-active="' + idx + '" aria-label="主导航"><span class="dock-pill" aria-hidden="true"></span>' + btns + '</nav>';
  }
  /* 底栏滑块：切界面时从旧位置「果冻」滑到新位置（中段拉长、末段轻压回弹），不再每个图标各自弹一下 */
  let prevDockIndex = null;
  function animateDockPill() {
    const dockEl = $app.querySelector('.dock');
    if (!dockEl) return;
    const idx = +dockEl.dataset.active || 0;
    const pill = dockEl.querySelector('.dock-pill');
    if (!pill) { prevDockIndex = idx; return; }
    const btns = Array.from(dockEl.querySelectorAll('.dock-btn'));
    const cs = getComputedStyle(dockEl);
    const bw = parseFloat(cs.getPropertyValue('--dock-btn-w')) || (btns[0] ? btns[0].offsetWidth : 48);
    const gap = parseFloat(cs.getPropertyValue('--dock-gap')) || 5;
    const step = bw + gap;
    const to = idx * step;
    pill.style.transform = 'translate3d(' + to.toFixed(1) + 'px,0,0)';
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (prevDockIndex !== null && prevDockIndex !== idx && !reduce && typeof pill.animate === 'function') {
      const from = prevDockIndex * step, dir = Math.sign(to - from), dist = Math.abs(to - from);
      try {
        pill.animate([
          { transform: 'translate3d(' + from.toFixed(1) + 'px,0,0) scaleX(1)', offset: 0 },
          { transform: 'translate3d(' + (from + dir * dist * 0.6).toFixed(1) + 'px,0,0) scaleX(1.2)', offset: 0.46 },
          { transform: 'translate3d(' + (to - dir * Math.min(9, dist * 0.08)).toFixed(1) + 'px,0,0) scaleX(.94)', offset: 0.82 },
          { transform: 'translate3d(' + to.toFixed(1) + 'px,0,0) scaleX(1)', offset: 1 },
        ], { duration: 540, easing: 'cubic-bezier(.3,.72,.28,1)' });
      } catch (_) { /* noop */ }
    }
    prevDockIndex = idx;
  }

  // 片库只改网格列数，不重建节点；用 FLIP 让每张缩略图从旧位置平滑滑到新位置，并以双指中点/指针位置为锚。
  function setLibraryZoom(next, clientPoint) {
    next = Math.min(5, Math.max(2, parseInt(next, 10) || 3));
    if (next === S.ui.zoom) return false;
    const grid = document.getElementById('libGrid');
    if (!grid) { S.ui.zoom = next; return true; }
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const apply = () => {
      S.ui.zoom = next;
      for (let n = 2; n <= 5; n++) grid.classList.toggle('cols-' + n, n === next);
      grid.dataset.cols = String(next);
    };
    if (reduce) { apply(); return true; }
    const gr = grid.getBoundingClientRect();
    const ax = clientPoint ? clientPoint.x : gr.left + gr.width / 2;
    const ay = clientPoint ? clientPoint.y : gr.top + Math.min(gr.height * .4, 260);
    // FLIP 只采集视口附近（含一屏缓冲）的瓦片；远端瓦片在屏外直接落到新布局，不白白创建几十个 WAAPI 动画/合成层。
    const first = [];
    grid.querySelectorAll('.tile').forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.bottom < gr.top - 120 || r.top > gr.bottom + 120) return;
      first.push({ el, r });
    });
    let anchor = null, best = Infinity;
    first.forEach((f) => {
      if (f.r.right < gr.left || f.r.left > gr.right || f.r.bottom < gr.top || f.r.top > gr.bottom) return;
      const nx = Math.max(f.r.left, Math.min(ax, f.r.right)), ny = Math.max(f.r.top, Math.min(ay, f.r.bottom));
      const dist = (nx - ax) * (nx - ax) + (ny - ay) * (ny - ay);
      if (dist < best) { best = dist; anchor = f; }
    });
    const anchorInfo = anchor ? {
      fx: Math.max(0, Math.min(1, (ax - anchor.r.left) / Math.max(1, anchor.r.width))),
      fy: Math.max(0, Math.min(1, (ay - anchor.r.top) / Math.max(1, anchor.r.height))),
    } : null;
    // 连续拨动滚轮/双指时，上面已拿到动画中的当前视觉位置；先停掉旧动画再改列数，
    // 这样新动画从眼前的位置接着走，而不是从旧动画终点或中间值跳过去。
    libTileAnims.forEach((a) => { try { a.cancel(); } catch (_) { /* noop */ } });
    libTileAnims = [];
    grid.classList.add('zooming');
    if (libZoomSettleTimer) clearTimeout(libZoomSettleTimer);
    apply();
    const afterRects = new Map();
    first.forEach((f) => {
      if (!f.el.isConnected) return;
      const r = f.el.getBoundingClientRect();
      afterRects.set(f.el, { left: r.left, top: r.top, width: r.width, height: r.height });
    });
    if (anchor && anchorInfo && anchor.el.isConnected && afterRects.has(anchor.el)) {
      const nr = afterRects.get(anchor.el);
      const targetTop = ay - nr.height * anchorInfo.fy;
      const wantedDelta = nr.top - targetTop;
      const oldScroll = grid.scrollTop;
      grid.scrollTop = Math.max(0, Math.min(Math.max(0, grid.scrollHeight - grid.clientHeight), oldScroll + wantedDelta));
      const actualDelta = grid.scrollTop - oldScroll;
      if (Math.abs(actualDelta) > .5) afterRects.forEach((r) => { r.top -= actualDelta; });
    }
    first.forEach((f, i) => {
      const nr = afterRects.get(f.el);
      if (!f.el.isConnected || !nr) return;
      const dx = f.r.left - nr.left, dy = f.r.top - nr.top;
      const sx = f.r.width / Math.max(1, nr.width), sy = f.r.height / Math.max(1, nr.height);
      if (Math.abs(dx) < .5 && Math.abs(dy) < .5 && Math.abs(sx - 1) < .015 && Math.abs(sy - 1) < .015) return;
      // 离手指越近的缩略图先动，形成很轻的涟漪；只动 transform（GPU），不逐卡做 opacity/圆角/阴影重栅格化。
      const cx = f.r.left + f.r.width / 2, cy = f.r.top + f.r.height / 2;
      const delay = Math.min(42, Math.round(Math.hypot(cx - ax, cy - ay) / 8 + (i % 3) * 4));
      const anim = f.el.animate([
        { transform: 'translate3d(' + dx.toFixed(1) + 'px,' + dy.toFixed(1) + 'px,0) scale(' + sx.toFixed(3) + ',' + sy.toFixed(3) + ')' },
        { transform: 'translate3d(0,0,0) scale(1,1)' },
      ], { duration: 340, delay, easing: 'cubic-bezier(.2,.86,.24,1)', fill: 'backwards' });
      libTileAnims.push(anim);
      anim.finished.then(() => { const at = libTileAnims.indexOf(anim); if (at >= 0) libTileAnims.splice(at, 1); }).catch(() => { /* cancelled by next pinch */ });
    });
    libZoomSettleTimer = setTimeout(() => { grid.classList.remove('zooming'); libZoomSettleTimer = 0; }, 420);
    S.ui.zoom = next;
    return true;
  }

  function syncPanelScrollbar() {
    const panel = document.querySelector('.viewer-panel.info-sheet');
    const rail = document.getElementById('panelScrollRail');
    const thumb = document.getElementById('panelScrollThumb');
    if (!panel || !rail || !thumb) return;
    const max = panel.scrollHeight - panel.clientHeight;
    if (max <= 2 || panel.clientHeight <= 0) { rail.classList.remove('show'); thumb.style.height = '0px'; return; }
    const trackH = rail.clientHeight;
    const h = Math.max(26, Math.min(trackH, trackH * panel.clientHeight / panel.scrollHeight));
    const y = (trackH - h) * Math.max(0, Math.min(1, panel.scrollTop / max));
    rail.classList.add('show');
    rail.classList.toggle('at-end', panel.scrollTop >= max - 1);
    thumb.style.height = h.toFixed(1) + 'px';
    thumb.style.transform = 'translate3d(0,' + y.toFixed(1) + 'px,0)';
  }
  function renderApp(preserveFocus) {
    // 中文输入法拼写、候选窗与片库搜索框共用同一节点：输入框聚焦期间任何异步重绘都先挂起，
    // 否则推荐加载完成/吐司定时器一到点就会把正在组合的拼音整段销毁。失焦后再补画。
    const active = document.activeElement;
    if (S.ui.tab === 'library' && (libComposing || (active && active.id === 'libSearch' && $app.contains(active)))) {
      libRenderPending = true;
      return;
    }
    libRenderPending = false;
    let focusId = null, selStart = null, selEnd = null;
    // 原位重绘前记住列表滚动位置：长按多选、勾选、推荐源切换或 toast 重绘都不能把用户弹回顶部。
    const scrollState = {
      libGrid: document.getElementById('libGrid'),
      discScroll: document.querySelector('.disc-scroll'),
      sourceStrip: document.getElementById('sourceStrip'),
      sheet: document.querySelector('.appearance-sheet'),
    };
    const savedScroll = {};
    Object.keys(scrollState).forEach((key) => {
      const node = scrollState[key];
      if (node) savedScroll[key] = { top: node.scrollTop, left: node.scrollLeft };
    });
    if (preserveFocus && document.activeElement && $app.contains(document.activeElement) && document.activeElement.id) {
      focusId = document.activeElement.id; try { selStart = document.activeElement.selectionStart; selEnd = document.activeElement.selectionEnd; } catch (_) { /* number input */ }
    }
    let main = '';
    if (S.ui.tab === 'library') main = renderLibrary(); else if (S.ui.tab === 'discover') main = renderDiscover();
    else if (S.ui.tab === 'tinge') main = '<section class="view tinge-view" id="tingeView" aria-label="调色"></section>';
    else main = renderViewer();
    let extra = '';
    if (S.ui.classify) extra += renderClassify();
    if (S.ui.batch) extra += renderBatchSheet();
    if (S.ui.modal) extra += renderDeleteModal();
    if (S.ui.appearanceDraft) extra += renderAppearance();
    if (S.ui.groupDialog) extra += renderGroupDialog();
    if (S.ui.drawer && !S.ui.select.active && !S.ui.appearanceDraft && !S.ui.modal && !S.ui.groupDialog && !S.ui.classify && !S.ui.batch) extra += renderDrawer();
    if (S.ui.toast) extra += toastHTML(S.ui.toast);
    $app.innerHTML = '<div class="ambient"></div>' + main + (S.ui.select.active ? renderSelectionBar() : renderDock()) + extra;
    animateDockPill();
    $app.classList.toggle('overlay-open', !!(S.ui.classify || S.ui.batch || S.ui.modal || S.ui.appearanceDraft || S.ui.groupDialog || (S.ui.tab === 'viewer' && S.ui.viewer.sheet)));
    $app.classList.toggle('viewer-panel-open', !!(S.ui.tab === 'viewer' && S.ui.viewer.sheet));
    const renderedView = $app.querySelector('.view');
    if (renderedView && S.ui.tab !== lastRenderedTab) {
      const changed = !!lastRenderedTab;
      lastRenderedTab = S.ui.tab;
      if (changed) renderedView.classList.add('view-enter');
    }
    applyTheme();
    Object.keys(savedScroll).forEach((key) => {
      const node = key === 'libGrid' ? document.getElementById('libGrid') : key === 'discScroll' ? document.querySelector('.disc-scroll') : key === 'sheet' ? document.querySelector('.appearance-sheet') : document.getElementById('sourceStrip');
      if (node) { node.scrollTop = savedScroll[key].top; node.scrollLeft = savedScroll[key].left; }
    });
    if (S.ui.tab === 'viewer') {
      const vimg = document.getElementById('viewerPhoto');
      if (vimg) {
        applyViewerZoom(false);
        if (!vimg.complete || !vimg.naturalWidth) vimg.addEventListener('load', () => { if (S.ui.tab === 'viewer') applyViewerZoom(false); }, { once: true });
      }
      if (S.ui.viewer.sheet === 'info') {
        // 等详情面板入场动画完成后再做 768px 采样与 256 档重绘，避免在首帧同时做重计算导致卡顿。
        clearTimeout(histDrawTimer);
        histDrawTimer = setTimeout(() => { if (S.ui.tab === 'viewer' && S.ui.viewer.sheet === 'info') drawHistogram(); }, 340);
        requestAnimationFrame(syncPanelScrollbar);
      }
    }
    if (S.ui.select.active && S.ui.select.source === 'library') scheduleGalleryProbe();
    // 保持“下滑批注”之后的滚动位置在底部面板
    if (preserveFocus && focusId) {
      const el = document.getElementById(focusId);
      if (el) { el.focus({ preventScroll: true }); if (selStart != null) { try { el.setSelectionRange(selStart, selEnd); } catch (_) { /* noop */ } } }
    }
  }

  function toastHTML(t) {
    return '<div class="toast" role="status">' + esc(t.msg) + (t.action ? '<button type="button" data-action="' + esc(t.action) + '">' + esc(t.label) + '</button>' : '') + '</div>';
  }
  // 轻提示只替换 .toast 自身，不重绘主界面、不重建正在输入的搜索框/批注框、不重新解码照片。
  function paintToast() {
    const old = $app.querySelector('.toast');
    if (old) old.remove();
    if (S.ui.toast) $app.insertAdjacentHTML('beforeend', toastHTML(S.ui.toast));
  }
  function toast(msg, label, action, ms) {
    clearTimeout(toastTimer);
    S.ui.toast = { msg, label: label || '', action: action || '' };
    const seq = ++toastSeq;
    paintToast();
    toastTimer = setTimeout(() => { if (seq !== toastSeq) return; S.ui.toast = null; paintToast(); }, ms || (action ? 4800 : 2500));
  }

  /* ───────── 交互：视图切换 ───────── */
  /* ───────── 调色（第四个主界面）：把片库照片作为风格库传入调色层；照片 A 由调色界面里「导入照片」临时选入 ───────── */
  function enterTinge() {
    if (!window.Tinge || typeof window.Tinge.enter !== 'function') { toast('调色组件尚未加载，请稍后再试', '', '', 2300); return; }
    if (window.Tinge.isActive && window.Tinge.isActive()) return;
    const urls = [];
    const blobUrl = (blob) => { const u = URL.createObjectURL(blob); urls.push(u); return u; };
    // 风格库 = 片库里原本导入的全部照片；缩略图 720px 足够卡片预览和 220px 分析
    const lib = allLibrary().map((x) => {
      let src = '';
      if (x.thumbBlob instanceof Blob && x.thumbBlob.size) src = blobUrl(x.thumbBlob);
      else if (x.displayBlob instanceof Blob && x.displayBlob.size) src = blobUrl(x.displayBlob);
      else if (x.imageBlob instanceof Blob && x.imageBlob.size) src = blobUrl(x.imageBlob);
      else src = XY.Media.viewerSrc(x) || x.thumb || x.image || '';
      const nm = String(x.title || x.filename || '照片').replace(/\.[^.]+$/, '').trim() || '照片';
      return { id: x.id, name: nm.slice(0, 14), fav: !!x.favorite, src };
    });
    try {
      window.Tinge.enter({
        library: lib,
        // 成片保存：安卓走原生相册（MediaStore），浏览器走下载；不写回 IndexedDB 片库
        onSave: async (blob, meta) => {
          const base = String((meta && meta.name) || '调色').replace(/\.[^.]+$/, '') || '调色';
          return await saveBlobLocally(blob, { title: base + ' 调色', filename: base + ' 调色.png', origin: 'local' });
        },
        onGoLibrary: () => switchTab('library'),
        onLeave: () => { urls.forEach((u) => { try { URL.revokeObjectURL(u); } catch (_) { /* noop */ } }); },
      });
    } catch (err) {
      console.warn('[Photo] 进入调色失败', err);
      urls.forEach((u) => { try { URL.revokeObjectURL(u); } catch (_) { /* noop */ } });
      toast('进入调色失败：' + (err && err.message ? err.message : '未知错误'), '', '', 2800);
    }
  }

  function releaseMediaImages(selector) {
    document.querySelectorAll(selector).forEach((img) => {
      try { img.removeAttribute('data-fallback'); img.removeAttribute('src'); img.removeAttribute('srcset'); } catch (_) { /* noop */ }
    });
  }
  function releaseDiscoverMedia() { releaseMediaImages('#discoverView .rec-card img'); }
  function releaseGridMedia() { releaseMediaImages('#libGrid .tile img'); }
  function initViewerFromLibrary() {
    const ids = filteredLibrary().map((x) => x.id);
    let idx = 0;
    try { const last = localStorage.getItem('xianying.lastViewed.v1'); const i = ids.indexOf(last); if (i >= 0) idx = i; } catch (_) { /* noop */ }
    S.ui.viewer = { queue: ids, index: idx, source: 'library', sheet: null, noteEditing: false, noteDraft: '', rotation: 0 };
    S.ui.returnTab = 'library';
  }
  function switchTab(tab) {
    // 已在调色页时再点底栏「调色」：把收起的调色面板重新展开（查看大图 → 回到编辑）
    if (tab === 'tinge' && S.ui.tab === 'tinge') { if (window.Tinge && typeof window.Tinge.expand === 'function') window.Tinge.expand(); return; }
    const prev = S.ui.tab;
    // 离开大图网格前释放旧卡片上的解码位图；返回时从本地 Blob URL 快速重绘，不增加持久数据。
    if (prev === 'discover' && tab !== 'discover') releaseDiscoverMedia();
    if (prev === 'library' && tab !== 'library') releaseGridMedia();
    if (S.ui.tab === 'viewer' && S.ui.viewer.sheet === 'note') { commitNoteDraft(); const ae = document.activeElement; if (ae && typeof ae.blur === 'function') ae.blur(); }
    if (S.ui.tab === 'viewer' && tab !== 'viewer') clearViewerPreviews();
    S.ui.drawer = false; S.ui.classify = null; S.ui.modal = null;
    if (S.ui.select.active) clearSelection(false);
    S.ui.batch = null;
    if (tab === 'viewer') {
      if (S.ui.tab !== 'viewer' && !S.ui.viewer.queue.length) initViewerFromLibrary();
      if (S.ui.tab === 'viewer') S.ui.viewer.sheet = null;
    }
    if (tab === 'library') S.ui.returnTab = 'library';
    if (tab === 'discover') S.ui.returnTab = 'discover';
    if (tab === 'tinge') S.ui.returnTab = 'tinge';
    S.ui.tab = tab;
    if (prev === 'tinge' && tab !== 'tinge' && window.Tinge && window.Tinge.isActive && window.Tinge.isActive()) window.Tinge.leave();
    renderApp();
    if (tab === 'viewer') preloadViewerAround();
    if (tab === 'tinge') enterTinge();
    // 推荐改为首次打开再联网：不在片库/抽片/调色启动时抢占本机服务的连接，也不让用户没看推荐就先等网络。
    if (tab === 'discover' && !S.ui.discover.loaded && allSources().some((s) => (S.settings.enabledSources || []).includes(s.id))) loadDiscover();
  }
  function openFrom(id, source) {
    commitNoteDraft();
    if (source === 'library') releaseGridMedia();
    if (S.ui.select.active) clearSelection(false);
    clearViewerPreviews();
    // 推荐里看到的顺序就是抽片里左右滑动的顺序；加载状态/网络提示不能把队列清空。
    const queue = source === 'discover' ? S.ui.discover.results.map((x) => x.id) : filteredLibrary().map((x) => x.id);
    let idx = queue.indexOf(id);
    if (idx < 0) { queue.splice(0, queue.length, id); idx = 0; }
    S.ui.viewer = { queue, index: idx, source, sheet: null, noteEditing: false, noteDraft: '', rotation: normalizeRotation((getItem(id) || {}).rotation || 0) };
    S.ui.returnTab = source === 'discover' ? 'discover' : 'library';
    S.ui.tab = 'viewer';
    try { localStorage.setItem('xianying.lastViewed.v1', id); } catch (_) { /* noop */ }
    renderApp();
    preloadViewerAround();
  }
  function goBack() { commitNoteDraft(); const ae = document.activeElement; if (ae && typeof ae.blur === 'function') ae.blur(); clearViewerPreviews(); S.ui.tab = S.ui.returnTab || 'library'; S.ui.viewer.sheet = null; renderApp(); }
  function animateViewerSwap(direction) {
    const img = document.getElementById('viewerPhoto');
    if (!img || img.hidden || typeof img.animate !== 'function' || (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) return;
    if (viewerSwapAnim) { try { viewerSwapAnim.cancel(); } catch (_) { /* noop */ } }
    const fromX = direction >= 0 ? 34 : -34;
    try {
      viewerSwapAnim = img.animate(
        [{ opacity: .45, transform: 'translate3d(' + fromX + 'px,0,0) scale(.986)' }, { opacity: 1, transform: 'none' }],
        { duration: 240, easing: 'cubic-bezier(.22,.82,.24,1)' }
      );
    } catch (_) { viewerSwapAnim = null; }
  }
  // 左右滑切换时原位换照片与计数：保留按钮节点，不重建工具栏和底栏，避免液态玻璃重新合成造成“闪一下”。
  function paintViewerCurrent() {
    const v = S.ui.viewer, item = currentItem(), root = document.getElementById('viewerView');
    if (!item || !root) return false;
    const inLib = S.items.has(item.id), fav = inLib && !!item.favorite;
    const bad = isUnsupportedItem(item);
    const src = bad ? '' : viewerDisplaySource(item);
    const fallback = XY.Media.hasLocal(item) ? (item.thumb || item.image || src) : proxySrc(item.fullImage || item.image || src);
    v.rotation = normalizeRotation(item.rotation || 0);
    resetViewerZoom();
    root.className = 'view viewer-view';
    const stage = root.querySelector('#viewerStage');
    const bg = root.querySelector('.viewer-bg');
    const img = document.getElementById('viewerPhoto');
    const empty = root.querySelector('.viewer-unsupported');
    if (bad) {
      if (bg) bg.style.backgroundImage = '';
      if (img) { img.hidden = true; img.removeAttribute('src'); img.removeAttribute('data-fallback'); img.alt = ''; }
      if (empty) empty.outerHTML = unsupportedViewerHTML(item); else if (stage) stage.insertAdjacentHTML('beforeend', unsupportedViewerHTML(item));
    } else {
      if (empty) empty.remove();
      if (bg) bg.style.backgroundImage = 'url("' + String(XY.Media.gridSrc(item) || item.thumb || item.image || '').replace(/"/g, '%22') + '")';
      if (img) {
        img.hidden = false;
        img.dataset.fallback = fallback || '';
        delete img.dataset.fallbackTried;
        img.classList.remove('broken');
        if (src && img.getAttribute('src') !== src) img.src = src;
        img.alt = item.title || '';
        applyViewerZoom(false);
        if (!img.complete || !img.naturalWidth) {
          img.addEventListener('load', () => { const now = currentItem(); if (now && now.id === item.id) applyViewerZoom(false); }, { once: true });
        }
      }
    }
    const count = root.querySelector('.viewer-count'); if (count) count.textContent = pad(v.index + 1, 3) + ' / ' + pad(v.queue.length, 3);
    const heart = root.querySelector('[data-action="toggleFav"]');
    if (heart) { heart.classList.toggle('fav', fav); heart.setAttribute('aria-label', fav ? '取消收藏' : '收藏'); }
    const old = root.querySelector('.viewer-docked'); if (old) old.remove();
    const add = root.querySelector('.viewer-corner.add'); if (add) add.setAttribute('aria-label', !inLib && item.origin === 'online' ? '导入并加入分组' : '加入分组');
    applyTheme();
    return true;
  }
  function navigateViewer(delta) {
    const v = S.ui.viewer; if (!v.queue.length) return;
    const next = Math.min(v.queue.length - 1, Math.max(0, v.index + delta));
    if (next === v.index) return;
    commitNoteDraft();
    v.index = next; v.sheet = null; v.noteEditing = false; v.noteDraft = '';
    const id = v.queue[next]; try { localStorage.setItem('xianying.lastViewed.v1', id); } catch (_) { /* noop */ }
    if (!paintViewerCurrent()) renderApp();
    animateViewerSwap(delta);
    preloadViewerAround();
  }
  function openSheet(kind) {
    const v = S.ui.viewer; if (!v.queue.length) return;
    if (v.sheet === kind) return;
    const item = currentItem(); if (!item) return;
    commitNoteDraft();
    const fresh = currentItem();
    noteComposing = false;
    const initialNote = kind === 'note' && fresh ? (S.items.has(fresh.id) ? (fresh.note || '') : (failedNoteDrafts.get(fresh.id) || '')) : '';
    v.sheet = kind; v.noteEditing = false; v.noteDraft = initialNote; v.zoom = 1; v.panX = 0; v.panY = 0;
    if (kind === 'info') histData = null;
    renderApp();
  }
  function finishCloseSheet() {
    if (S.ui.tab !== 'viewer' || !S.ui.viewer.sheet) return;
    S.ui.viewer.sheet = null; S.ui.viewer.noteEditing = false; S.ui.viewer.noteDraft = '';
    renderApp();
  }
  function closeSheet(immediate) {
    const v = S.ui.viewer, root = document.getElementById('viewerView');
    if (!v.sheet) return;
    commitNoteDraft();
    const ae = document.activeElement; if (ae && typeof ae.blur === 'function') ae.blur();
    const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (v.sheet === 'trash' && !immediate && !reduce) { animateLayerClose('.sheet-layer', finishCloseSheet, 225); return; }
    if (immediate || reduce || !root || !root.classList.contains('has-panel')) { finishCloseSheet(); return; }
    if (root.classList.contains('panel-closing')) return;
    root.classList.add('panel-closing');
    setTimeout(() => { if (S.ui.tab !== 'viewer' || !S.ui.viewer.sheet) return; finishCloseSheet(); }, 250);
  }

  /* v0.10.2：推荐里的图也可以直接写批注；第一次保存时先把图片下载进本机片单，再连同批注、来源一起落库。 */
  function setNoteHint(text) { const hint = document.getElementById('noteHint'); if (hint) hint.textContent = text; }
  function noteContext(id) { const v = S.ui.viewer; return !!(v && v.queue.length && v.queue[v.index] === id); }
  async function importForAutoSave(item) {
    if (S.items.has(item.id)) return S.items.get(item.id);
    let job = autoImportJobs.get(item.id);
    if (!job) {
      job = Providers.materialize(item).then((got) => {
        const g = ensureDefaultGroup();
        const now = new Date().toISOString();
        return Object.assign({}, got, { id: item.id, origin: 'online', note: '', status: 'pending', favorite: false, groups: [g.id], addedAt: now, importedAt: now, annotatedAt: null, updatedAt: now, order: ++S.nextOrder, demo: false });
      });
      autoImportJobs.set(item.id, job);
      job.finally(() => { if (autoImportJobs.get(item.id) === job) autoImportJobs.delete(item.id); }).catch(() => { /* 由具体交互的 catch 提示失败 */ });
    }
    // 同一个作品被「自动保存批注」与「收藏」同时触发时只下载一次，两边拿到同一份本机对象。
    const base = await job;
    if (!S.items.has(item.id)) S.items.set(item.id, base);
    failedNoteDrafts.delete(item.id);
    return S.items.get(item.id);
  }
  function commitNoteDraft() {
    clearTimeout(noteTimer); noteTimer = 0;
    if (!noteDirty) return Promise.resolve(false);
    const v = S.ui.viewer, id = noteDirtyId;
    if (!id || !v.queue.length || v.queue[v.index] !== id) { noteDirty = false; return Promise.resolve(false); }
    noteDirty = false;
    const raw = String(v.noteDraft || '').slice(0, 300);
    const text = raw.trim();
    const source = getItem(id);
    if (!source) return Promise.resolve(false);
    if (source.note === text) return Promise.resolve(false);
    if (!text) { setNoteHint(source.note ? '留空不会改动已保存的批注' : '写点什么，就会自动保存'); return Promise.resolve(false); }
    const now = new Date().toISOString();
    if (S.items.has(id)) {
      const item = S.items.get(id);
      const first = !item.note;
      if (first) item.annotatedAt = now;
      item.note = text; item.status = 'annotated'; item.updatedAt = now;
      return Store.put(item).then(() => {
        if (noteContext(id) && String(v.noteDraft || '').trim() === text) setNoteHint(first ? '已保存 · 仅保存在本机' : '已自动保存 · 仅保存在本机');
        return true;
      }).catch(() => {
        if (!noteDirty) { noteDirty = true; noteDirtyId = id; }
        if (noteContext(id)) setNoteHint('保存失败，请再输入一次');
        return false;
      });
    }
    if (source.origin !== 'online') return Promise.resolve(false);
    setNoteHint('正在导入片单并保存批注…');
    let adopted = null;
    return importForAutoSave(source).then(async (item) => {
      adopted = item;
      if (item.note === text) return true;
      const first = !item.note;
      if (first) item.annotatedAt = now;
      item.note = text; item.status = 'annotated'; item.updatedAt = now;
      await Store.put(item);
      scheduleMediaEnhance(item);
      failedNoteDrafts.delete(id);
      if (noteContext(id) && S.ui.viewer.sheet === 'note' && String(S.ui.viewer.noteDraft || '').trim() === text) setNoteHint((first ? '已导入片单并保存批注' : '已自动保存') + ' · 仅保存在本机');
      // 正在敲字时绝不重建输入框；若已经离开批注或切到后台下载，则补一次界面刷新，让片单/推荐角标立刻出现。
      const ae = document.activeElement;
      if (!(ae && ae.id === 'noteText')) renderApp();
      return true;
    }).catch((err) => {
      failedNoteDrafts.set(id, text);
      if (adopted && S.items.get(id) === adopted && !adopted.favorite) S.items.delete(id);
      if (noteContext(id)) {
        if (!noteDirty) { noteDirty = true; noteDirtyId = id; }
        setNoteHint('导入保存失败：' + (err && err.message ? err.message : '网络不可用') + ' · 再输入或离开时重试');
      }
      return false;
    });
  }
  function scheduleNoteAutosave() {
    clearTimeout(noteTimer); noteDirty = true; noteDirtyId = currentItem() ? currentItem().id : '';
    setNoteHint('正在保存…');
    noteTimer = setTimeout(() => { commitNoteDraft().then((ok) => {
      const hint = document.getElementById('noteHint');
      if (ok && hint && /^已保存/.test(hint.textContent)) hint.textContent = '已自动保存 · 仅保存在本机';
    }); }, 520);
  }

  /* ───────── 交互：长按多选与批量操作 ───────── */
  function clearSelection(shouldRender) { S.ui.select = { active: false, source: null, ids: [] }; if (shouldRender !== false) renderApp(); }
  // 多选期间只原位切换勾选标记、计数和底栏按钮；瓦片与图片节点保留，不重播入场动画。
  function syncSelectionDom() {
    const sel = S.ui.select; if (!sel.active) return;
    const root = document.getElementById(sel.source === 'discover' ? 'discoverView' : 'libraryView');
    if (!root) return;
    const chosen = new Set(sel.ids || []);
    root.querySelectorAll('[data-open]').forEach((el) => {
      const on = chosen.has(el.dataset.open);
      el.classList.toggle('selected', on);
      el.setAttribute('aria-pressed', on ? 'true' : 'false');
      el.setAttribute('aria-label', (on ? '取消选择 ' : '选择 ') + (el.dataset.title || ''));
      const badge = el.querySelector('.select-badge');
      if (badge) badge.innerHTML = on ? icon('check') : '';
    });
    const total = sel.source === 'discover' ? S.ui.discover.results.length : filteredLibrary().length;
    const top = root.querySelector('.select-top');
    if (top) top.outerHTML = renderSelectionTop(sel.source, chosen.size, total);
    const bar = $app.querySelector('.select-bar');
    if (bar) bar.outerHTML = renderSelectionBar();
    scheduleGalleryProbe();
  }
  function enterSelect(source, id) {
    if (source !== 'library' && source !== 'discover') return;
    S.ui.drawer = false;
    S.ui.select = { active: true, source, ids: id ? [id] : [] };
    renderApp();
    try { if (navigator.vibrate) navigator.vibrate(12); } catch (_) { /* noop */ }
  }
  function toggleSelect(id) {
    const sel = S.ui.select; if (!sel.active || !id) return;
    const i = sel.ids.indexOf(id);
    if (i >= 0) sel.ids.splice(i, 1); else sel.ids.push(id);
    syncSelectionDom();
  }
  function selectAllCurrent() {
    const sel = S.ui.select; if (!sel.active) return;
    const all = sel.source === 'discover' ? S.ui.discover.results.map((x) => x.id) : filteredLibrary().map((x) => x.id);
    sel.ids = all.length && all.every((id) => sel.ids.includes(id)) ? [] : all.slice();
    syncSelectionDom();
  }
  function openBatch(kind) {
    const sel = S.ui.select; if (!sel.active || !sel.ids.length) return;
    if (kind === 'remove') {
      const withGroups = sel.ids.filter((id) => { const it = S.items.get(id); return it && (it.groups || []).length; });
      if (!withGroups.length) { toast('已选的这些照片还没有加入任何分组'); return; }
    }
    S.ui.batch = { kind, ids: sel.ids.slice(), selectedGroups: [] };
    renderApp();
  }
  function batchPickGroup(gid) {
    const b = S.ui.batch; if (!b || !groupName(gid)) return;
    const adding = b.kind === 'add' || b.kind === 'addRec';
    const cur = b.selectedGroups || [];
    b.selectedGroups = adding ? (cur.includes(gid) ? [] : [gid]) : (cur.includes(gid) ? cur.filter((x) => x !== gid) : cur.concat([gid]));
    // 原位更新勾选态与确认按钮，弹层不重建、不重播入场动画。
    $app.querySelectorAll('.batch-sheet .group-pick-row').forEach((row) => {
      const on = b.selectedGroups.includes(row.dataset.gid);
      row.classList.toggle('active', on); row.setAttribute('aria-pressed', String(on));
      const box = row.querySelector('.pick-box'); if (box) box.innerHTML = on ? icon('check') : '';
    });
    const picked = (S.settings.groups || []).filter((g) => b.selectedGroups.includes(g.id));
    const btn = $app.querySelector('.batch-sheet [data-action="confirmBatchGroups"]');
    if (btn) {
      btn.disabled = !picked.length;
      const label = btn.querySelector('.btn-label');
      if (label) {
        label.textContent = adding
          ? (picked.length ? (b.kind === 'addRec' ? '导入并加入「' + picked[0].name + '」' : '加入「' + picked[0].name + '」') : (b.kind === 'addRec' ? '先选一个要加入的分组' : '先选一个分组'))
          : (picked.length ? '移出所选 ' + picked.length + ' 个分组' : '先勾选要移出的分组');
      }
    }
  }
  function setBatchBusy(busy, text) {
    const btn = $app.querySelector('.batch-sheet [data-action="confirmBatchGroups"]');
    if (!btn) return;
    btn.disabled = busy; btn.classList.toggle('is-loading', !!busy);
    const label = btn.querySelector('.btn-label'); if (label && text) label.textContent = text;
  }
  async function confirmBatchGroups(allGroups) {
    const b = S.ui.batch; if (!b) return;
    const ids = (b.ids || []).slice(); const adding = b.kind === 'add' || b.kind === 'addRec';
    const chosen = adding ? (b.selectedGroups || []).slice(0, 1) : (allGroups ? (S.settings.groups || []).map((g) => g.id) : (b.selectedGroups || []).slice());
    const gids = chosen.filter((gid) => groupName(gid));
    if (!gids.length) return;
    const now = new Date().toISOString();
    if (b.kind === 'add') {
      for (const id of ids) {
        const it = S.items.get(id); if (!it) continue;
        it.groups = Array.from(new Set((it.groups || []).concat(gids)));
        it.updatedAt = now; await Store.put(it);
      }
      S.ui.batch = null; clearSelection(false); renderApp();
      toast('已把 ' + ids.length + ' 张照片加入「' + groupName(gids[0]) + '」', '', '', 2600);
      return;
    }
    if (b.kind === 'remove') {
      for (const id of ids) {
        const it = S.items.get(id); if (!it) continue;
        it.groups = (it.groups || []).filter((gid) => !gids.includes(gid));
        it.updatedAt = now; await Store.put(it);
      }
      S.ui.batch = null; clearSelection(false); renderApp();
      toast(allGroups ? '已把 ' + ids.length + ' 张照片移出全部分组 · 照片与批注保留' : '已从 ' + ids.length + ' 张照片移出 ' + gids.length + ' 个分组 · 照片与批注保留', '', '', 2800);
      return;
    }
    // addRec：已导入的只补分组；未导入的先真实下载到本机片单，再写入所选分组。
    const target = gids[0]; let ok = 0, failed = 0;
    for (let i = 0; i < ids.length; i++) {
      const id = ids[i]; const gidName = groupName(target);
      setBatchBusy(true, '正在导入 ' + (i + 1) + ' / ' + ids.length + ' · ' + gidName);
      try {
        if (S.items.has(id)) {
          const ex = S.items.get(id); ex.groups = Array.from(new Set((ex.groups || []).concat(target))); ex.updatedAt = now;
          await Store.put(ex);
        } else {
          const src = getItem(id); if (!src) throw new Error('作品不存在');
          const got = await Providers.materialize(src);
          const item = Object.assign({}, got, { origin: 'online', status: 'pending', favorite: false, note: '', groups: [target], addedAt: now, importedAt: now, annotatedAt: null, updatedAt: now, order: ++S.nextOrder });
          await Store.put(item); S.items.set(item.id, item); scheduleMediaEnhance(item);
        }
        ok++;
      } catch (err) { failed++; console.warn('批量导入失败', id, err); }
    }
    S.ui.batch = null; clearSelection(false); renderApp();
    if (ok) toast('已导入 ' + ok + ' 张并加入「' + groupName(target) + '」' + (failed ? ' · ' + failed + ' 张失败' : ''), '', '', 3200);
    else toast('导入失败：' + (failed ? '网络或图片不可用，请重试' : '没有可导入的作品'), '', '', 3200);
  }

  /* ───────── 交互：在线推荐（同时检索全部已开启图源，交错整合 + 去重，先返回的先上屏） ───────── */
  let searchAbort = null;
  function withTimeout(promise, ms) {
    return new Promise((resolve) => {
      let done = false;
      const timer = setTimeout(() => { if (!done) { done = true; resolve({ ok: false, error: 'timeout' }); } }, ms);
      promise.then((res) => { if (!done) { done = true; clearTimeout(timer); resolve({ ok: true, res }); } },
                   (err) => { if (!done) { done = true; clearTimeout(timer); resolve({ ok: false, error: err }); } });
    });
  }
  /* 去重键：图片都经 /api/image?url=… 代理，先还原成真实原图地址再比较，避免把不同图当成同一张 */
  function discoverKey(it) {
    let u = String(it.fullImage || it.image || '');
    const m = u.match(/^\/api\/image\?(?:.*&)?url=([^&]+)/);
    if (m) { try { u = decodeURIComponent(m[1]); } catch (_) { /* 保留原串 */ } }
    if (/^https?:\/\//i.test(u)) u = u.split('?')[0];
    return u || String(it.id || it.title || '');
  }
  function mergeDiscover(enabled, buckets) {
    const lists = enabled.map((s) => buckets.get(s.id)).filter((a) => a && a.length);
    const out = [], seen = new Set();
    for (let i = 0; out.length < DISCOVER_MAX; i++) {
      let any = false;
      for (const list of lists) {
        if (i < list.length) {
          any = true;
          const it = list[i];
          const key = discoverKey(it);
          if (seen.has(key)) continue;
          seen.add(key); out.push(it);
          if (out.length >= DISCOVER_MAX) break;
        }
      }
      if (!any) break;
    }
    return out;
  }
  async function loadDiscover(opts) {
    const d = S.ui.discover;
    releaseDiscoverMedia();
    const refresh = !!(opts && opts.refresh);
    const prevKey = d.results.map((x) => x.id).join('|');
    if (S.ui.select.active) clearSelection(false);
    if (S.ui.batch && S.ui.batch.kind === 'addRec') S.ui.batch = null;
    if (opts && opts.clearQuery) { d.query = ''; const inp = document.getElementById('recQuery'); if (inp) inp.value = ''; }
    if (searchAbort) { try { searchAbort.abort(); } catch (_) { /* noop */ } searchAbort = null; }
    d.page = refresh ? Math.max(1, d.page || 1) + 1 : 1;
    d.error = ''; d.results = []; d.message = ''; d.via = ''; d.used = []; d.failed = []; d.loaded = true;
    const enabledSet = new Set(S.settings.enabledSources || []);
    const enabled = allSources().filter((s) => enabledSet.has(s.id));
    if (!enabled.length) { d.loading = false; renderApp(); return; }
    const ctrl = new AbortController(); searchAbort = ctrl;
    const buckets = new Map(), finished = new Set();
    let done = 0, partialShown = false;
    d.loading = true; renderApp();
    const commit = (final) => {
      if (ctrl !== searchAbort) return;
      let res = mergeDiscover(enabled, buckets);
      // 刷新时若与上一屏完全相同（部分直连不支持翻页），轮换首尾让用户看到新画面
      if (final && refresh && res.length > 1 && res.map((x) => x.id).join('|') === prevKey) res = res.slice(1).concat(res.slice(0, 1));
      d.results = res;
      d.used = enabled.filter((s) => (buckets.get(s.id) || []).length).map((s) => s.name);
      d.failed = enabled.filter((s) => finished.has(s.id) && !(buckets.get(s.id) || []).length).map((s) => s.name);
      d.loading = !final;
      if (final && !res.length) d.error = '已开启的 ' + enabled.length + ' 个图源这次都没有取到结果。可以换个更具体的关键词，或检查网络后点右上角刷新重试。';
      // 用户已切到别的界面（抽片 / 调色…）时只更新数据，不打断当前界面
      if (S.ui.tab === 'discover' && !S.ui.appearanceDraft) renderApp();
    };
    enabled.forEach((s) => {
      const custom = s.kind === 'custom';
      const p = Providers.search(custom ? 'custom' : s.id, d.query, ctrl.signal, d.page, custom ? { url: s.url, name: s.name } : null);
      // 多来源真实检索时部分公开索引/直连会较慢；给足 28 秒，先返回的来源仍立即上屏。
      withTimeout(p, 28000).then((r) => {
        if (ctrl !== searchAbort) return;
        done++; finished.add(s.id);
        if (r.ok && r.res && Array.isArray(r.res.items) && r.res.items.length) buckets.set(s.id, r.res.items);
        if (done >= enabled.length) commit(true);
        else if (!partialShown && buckets.size) { partialShown = true; commit(false); }
      });
    });
  }
  function refreshDiscover() {
    const d = S.ui.discover;
    if (d.loading) return;
    if (S.ui.select.active) clearSelection(false);
    loadDiscover({ refresh: true });
  }

  /* ───────── 媒体后台队列：先即时入库出占位，再后台生成缩略图与 2560px 显示图 ───────── */
  function tileNodeFor(id) {
    return Array.from(document.querySelectorAll('#libGrid .tile')).find((el) => el.dataset.open === id) || null;
  }
  function paintItemThumb(item) {
    const tile = tileNodeFor(item.id); if (!tile) return;
    if (isUnsupportedItem(item)) {
      tile.classList.remove('pending'); tile.classList.add('unsupported');
      const badge = tile.querySelector('.select-badge');
      tile.innerHTML = unsupportedTileInner(item) + (badge ? badge.outerHTML : '');
      return;
    }
    tile.classList.remove('unsupported');
    const img = tile.querySelector('img'); const src = XY.Media.gridSrc(item);
    if (!img || !src) return;
    tile.classList.remove('pending');
    img.classList.remove('thumb-pending', 'broken');
    img.src = src;
  }
  async function pumpDisplayQueue() {
    if (displayBusy) return;
    displayBusy = true;
    try {
      while (displayQueue.length) {
        const job = displayQueue.shift(); const item = job && job.item;
        if (!item) continue;
        try {
          if (S.items.get(item.id) !== item || !XY.Media.isBlobBacked(item)) continue;
          if (item.displayBlob instanceof Blob) continue;
          const info = job.info || (item.thumbWidth && item.thumbHeight ? { width: item.thumbWidth, height: item.thumbHeight } : null);
          const got = await XY.Media.makeDisplayBlob(item.imageBlob, info);
          if (S.items.get(item.id) !== item) continue;
          if (got) {
            XY.Media.attachDisplay(item, got);
            await Store.put(item);
            refreshLocalPreviewEntry(item);
          }
        } catch (err) {
          console.warn('[Photo] 显示图后台优化失败', item.id, err);
        } finally {
          displayQueued.delete(item.id);
        }
        await new Promise((resolve) => setTimeout(resolve, 0));
      }
    } finally { displayBusy = false; }
  }
  function enqueueDisplay(item, info) {
    if (!item || !XY.Media.isBlobBacked(item) || item.displayBlob instanceof Blob || displayQueued.has(item.id)) return;
    displayQueued.add(item.id); displayQueue.push({ item, info: info || null }); pumpDisplayQueue();
  }
  async function pumpThumbQueue() {
    if (thumbBusy) return;
    thumbBusy = true;
    try {
      while (thumbQueue.length) {
        const item = thumbQueue.shift();
        if (!item) continue;
        let info = null;
        try {
          if (S.items.get(item.id) !== item || !XY.Media.isBlobBacked(item)) continue;
          if (!(item.thumbBlob instanceof Blob)) {
            const got = await XY.Media.makeThumbnail(item.imageBlob);
            if (S.items.get(item.id) !== item) continue;
            if (got) {
              delete item.mediaError;
              XY.Media.attachThumb(item, got);
              info = { width: got.width, height: got.height };
              await Store.put(item);
              paintItemThumb(item);
              refreshLocalPreviewEntry(item);
            } else {
              // 旧版允许 image/* 导入，DNG 等本设备无法解码的旧记录：持久标记，片单/抽片给出明确降级提示并可删除，不再永久转圈。
              item.mediaError = 'unsupported';
              await Store.put(item);
              paintItemThumb(item);
              continue;
            }
          } else if (item.thumbWidth && item.thumbHeight) {
            info = { width: item.thumbWidth, height: item.thumbHeight };
          }
          if (!(item.displayBlob instanceof Blob)) {
            const fmt = XY.Media.formatOf(item.imageBlob);
            if (!fmt || fmt.id !== 'gif') enqueueDisplay(item, info);
          }
        } catch (err) {
          console.warn('[Photo] 缩略图后台生成失败', item && item.id, err);
        } finally {
          if (item) thumbQueued.delete(item.id);
        }
        await new Promise((resolve) => setTimeout(resolve, 0));
      }
    } finally { thumbBusy = false; }
  }
  function scheduleMediaEnhance(item) {
    if (!item || !XY.Media.isBlobBacked(item)) return;
    if (item.mediaError === 'unsupported') return;
    const fmt = XY.Media.formatOf(item.imageBlob);
    const needThumb = !(item.thumbBlob instanceof Blob);
    const needDisplay = !(item.displayBlob instanceof Blob) && (!fmt || fmt.id !== 'gif');
    if (needThumb) {
      if (!thumbQueued.has(item.id)) { thumbQueued.add(item.id); thumbQueue.push(item); pumpThumbQueue(); }
    } else if (needDisplay) enqueueDisplay(item, item.thumbWidth && item.thumbHeight ? { width: item.thumbWidth, height: item.thumbHeight } : null);
  }
  function enhanceMissingMedia() {
    for (const item of S.items.values()) {
      if (!item || !XY.Media.isBlobBacked(item)) continue;
      const fmt = itemFormat(item);
      // v0.10.6 曾把旧 DNG 标为 unsupported；升级到支持 RAW 的版本后给它们一次重新提取/显影的机会。
      if (item.mediaError === 'unsupported' && fmt && fmt.raw && !(item.thumbBlob instanceof Blob)) {
        delete item.mediaError; Store.put(item).catch(() => { /* 下次启动再试 */ });
      }
      if (item.mediaError === 'unsupported') continue;
      if (!(item.thumbBlob instanceof Blob) || (!(item.displayBlob instanceof Blob) && (!fmt || fmt.id !== 'gif'))) scheduleMediaEnhance(item);
    }
  }

  /* ───────── 抽片预览缓存：优先当前图，随后预取顺序前后各两张 ───────── */
  function viewerDisplaySource(item) {
    if (!item) return '';
    if (isUnsupportedItem(item)) return '';
    const entry = viewerPreviews.get(item.id);
    if (entry && entry.url) return entry.url;
    if (XY.Media.hasLocal(item)) return XY.Media.viewerSrc(item);
    // 推荐原图未预取完成前先显示已有缩略图，随后无感升级为 2560px 完整预览。
    return proxySrc(item.image || item.fullImage || '');
  }
  function refreshCurrentViewerImage(id) {
    const item = currentItem(); const img = document.getElementById('viewerPhoto');
    if (!item || item.id !== id || !img || isUnsupportedItem(item)) return;
    const src = viewerDisplaySource(item); if (!src) return;
    if (img.getAttribute('src') === src) return;
    img.dataset.fallback = XY.Media.hasLocal(item) ? (item.image || src) : proxySrc(item.fullImage || item.image || src);
    delete img.dataset.fallbackTried;
    img.classList.remove('broken');
    img.src = src;
    applyViewerZoom(false);
    img.addEventListener('load', () => { const now = currentItem(); if (now && now.id === id) applyViewerZoom(false); }, { once: true });
  }
  function warmPreviewEntry(entry, src) {
    if (!entry || !src) return Promise.resolve();
    if (entry.img && entry.src === src) return entry.decodePromise || Promise.resolve();
    const img = new Image(); img.decoding = 'async'; img.src = src;
    entry.img = img; entry.src = src;
    entry.decodePromise = (typeof img.decode === 'function' ? img.decode() : Promise.resolve()).catch(() => { /* 加载失败由可见 <img> 兜底 */ });
    return entry.decodePromise;
  }
  function refreshLocalPreviewEntry(item) {
    const entry = viewerPreviews.get(item.id);
    if (entry && entry.local) {
      const next = XY.Media.viewerSrc(item);
      if (next && next !== entry.url) { entry.url = next; warmPreviewEntry(entry, next); }
    }
    refreshCurrentViewerImage(item.id);
  }
  function touchViewerPreview(id) {
    const entry = viewerPreviews.get(id);
    if (entry) { viewerPreviews.delete(id); viewerPreviews.set(id, entry); }
  }
  function releasePreviewEntry(entry) {
    if (!entry) return;
    entry.cancelled = true;
    if (entry.img) { try { entry.img.src = ''; } catch (_) { /* noop */ } entry.img = null; entry.decodePromise = null; }
    if (!entry.local && entry.url) { try { URL.revokeObjectURL(entry.url); } catch (_) { /* noop */ } entry.url = ''; }
  }
  function dropViewerPreview(id) {
    const entry = viewerPreviews.get(id); if (!entry) return;
    releasePreviewEntry(entry);
    viewerPreviews.delete(id);
  }
  async function ensureViewerPreview(item) {
    if (!item) return null;
    if (isUnsupportedItem(item)) return Promise.resolve();
    const existing = viewerPreviews.get(item.id);
    if (existing) { touchViewerPreview(item.id); return existing.decodePromise || existing.promise || Promise.resolve(); }
    const entry = { id: item.id, local: XY.Media.hasLocal(item), url: '', img: null, src: '', decodePromise: null, promise: null, cancelled: false };
    viewerPreviews.set(item.id, entry);
    if (entry.local) {
      entry.url = XY.Media.viewerSrc(item);
      entry.promise = warmPreviewEntry(entry, entry.url);
      return entry.promise;
    }
    entry.promise = (async () => {
      try {
        const blob = await Providers.previewDisplayBlob(item);
        if (!blob || entry.cancelled || viewerPreviews.get(item.id) !== entry) return;
        const url = URL.createObjectURL(blob);
        if (entry.cancelled || viewerPreviews.get(item.id) !== entry) { try { URL.revokeObjectURL(url); } catch (_) { /* noop */ } return; }
        entry.url = url;
        touchViewerPreview(item.id);
        entry.promise = warmPreviewEntry(entry, url);
        refreshCurrentViewerImage(item.id);
        await entry.promise;
      } catch (err) {
        if (viewerPreviews.get(item.id) === entry) viewerPreviews.delete(item.id);
        console.warn('[Photo] 推荐邻图预加载失败', item && item.id, err && err.message);
      }
    })();
    return entry.promise;
  }
  function trimViewerPreviews() {
    const v = S.ui.viewer; const keep = new Set();
    for (let d = -1; d <= 2; d++) { const idx = v.index + d; if (idx >= 0 && idx < v.queue.length) keep.add(v.queue[idx]); }
    for (const [id, entry] of Array.from(viewerPreviews.entries())) {
      if (!keep.has(id)) { releasePreviewEntry(entry); viewerPreviews.delete(id); }
    }
    let guard = 0;
    while (viewerPreviews.size > VIEWER_PREVIEW_LIMIT && guard++ < 30) {
      const oldest = viewerPreviews.keys().next().value;
      if (oldest == null) break;
      if (oldest === v.queue[v.index]) { touchViewerPreview(oldest); if (viewerPreviews.size <= VIEWER_PREVIEW_LIMIT) break; const next = Array.from(viewerPreviews.keys()).find((id) => id !== oldest); if (next == null) break; dropViewerPreview(next); continue; }
      dropViewerPreview(oldest);
    }
  }
  function clearViewerPreviews() {
    viewerWarming++;
    for (const entry of viewerPreviews.values()) releasePreviewEntry(entry);
    viewerPreviews.clear();
  }
  function preloadViewerAround() {
    if (S.ui.tab !== 'viewer') return;
    const v = S.ui.viewer; if (!v.queue.length) return;
    const token = ++viewerWarming;
    const cur = currentItem();
    const at = (delta) => { const idx = v.index + delta; return idx >= 0 && idx < v.queue.length ? getItem(v.queue[idx]) : null; };
    const currentItemNow = cur || at(0);
    const nextItem = at(1);
    // 当前图与下一张优先（最多两路并发）；其余前后邻图等当前图完成后按顺序预热，避免同时下载 5 张大图拖慢当前图。
    const firstWave = [];
    if (currentItemNow) { touchViewerPreview(currentItemNow.id); firstWave.push(ensureViewerPreview(currentItemNow)); }
    if (nextItem) { touchViewerPreview(nextItem.id); firstWave.push(ensureViewerPreview(nextItem)); }
    Promise.allSettled(firstWave).then(async () => {
      if (token !== viewerWarming || S.ui.tab !== 'viewer') return;
      for (const d of [1, -1, 2]) {
        if (token !== viewerWarming || S.ui.tab !== 'viewer') return;
        const item = at(d); if (!item) continue;
        const now = currentItem(); if (now) touchViewerPreview(now.id);
        trimViewerPreviews();
        if (d === 1 && nextItem) { /* 下一张已在第一波 */ }
        else await ensureViewerPreview(item);
        await new Promise((resolve) => setTimeout(resolve, 30));
      }
    }).catch(() => { /* 邻图失败不影响当前查看 */ });
    trimViewerPreviews();
  }

  /* ───────── 保存到本地：安卓走原生 MediaStore 写入系统相册 Pictures/Photo；浏览器降级为下载 ───────── */
  const galleryStatusCache = new Map();
  let galleryProbeToken = 0;
  function galleryBridgeReady() { return !!(window.XianyingAndroid && typeof window.XianyingAndroid.getGalleryImageStatus === 'function'); }
  function galleryCandidates(item) {
    const list = [];
    const add = (name, size) => {
      name = String(name || '').trim(); if (!name) return;
      size = Math.max(0, Number(size) || 0);
      if (!list.some((c) => c.name === name && c.size === size)) list.push({ name: name, size: size });
    };
    if (item.galleryBackup && item.galleryBackup.name) add(item.galleryBackup.name, item.galleryBackup.size);
    if (item.origin === 'local' && !item.demo && item.filename) add(item.filename, item.imageBlob instanceof Blob ? item.imageBlob.size : 0);
    return list;
  }
  function galleryCandidateSig(item) { return galleryCandidates(item).map((c) => c.name + ':' + c.size).join('|'); }
  function queryNativeGallery(name, size) {
    try {
      const raw = window.XianyingAndroid.getGalleryImageStatus(String(name), Number(size) || 0);
      const res = JSON.parse(raw || '{}');
      return res && typeof res === 'object' ? res : { ok: false };
    } catch (err) { return { ok: false, error: String(err && err.message || err) }; }
  }
  // 本机导入副本不能假设原图还在系统相册：向原生 MediaStore 按“原始文件名 + 字节大小”核对；保存过副本则先核对副本名。
  async function checkGalleryAvailability(item, opts) {
    opts = opts || {};
    if (!item) return { exists: true, known: false };
    if (item.demo) return { exists: true, known: true };
    if (item.origin !== 'local') return { exists: false, known: true };
    const candidates = galleryCandidates(item), sig = galleryCandidateSig(item);
    const cached = galleryStatusCache.get(item.id);
    if (!opts.fresh && cached && cached.sig === sig && Date.now() - cached.checkedAt < 1500) return cached;
    if (!candidates.length || !galleryBridgeReady()) {
      const unknown = { exists: false, known: false, checkedAt: Date.now(), sig: sig };
      galleryStatusCache.set(item.id, unknown); return unknown;
    }
    let okAny = false, found = false;
    for (const c of candidates) {
      const r = queryNativeGallery(c.name, c.size);
      if (r.ok) { okAny = true; if (r.exists) { found = true; break; } }
    }
    const status = { exists: found, known: okAny, checkedAt: Date.now(), sig: sig };
    galleryStatusCache.set(item.id, status); return status;
  }
  function rememberGalleryBackup(item, blob, res) {
    if (!item || !res || !res.native || item.origin !== 'local' || item.demo) return;
    item.galleryBackup = { name: res.name || '', size: blob && blob.size || 0 };
    galleryStatusCache.set(item.id, { exists: true, known: true, checkedAt: Date.now(), sig: galleryCandidateSig(item) });
    if (S.items.has(item.id)) Store.put(item).catch(() => { /* 下次查询仍以 MediaStore 为准 */ });
  }
  function scheduleGalleryProbe() {
    if (!S.ui.select.active || S.ui.select.source !== 'library') return;
    const sel = S.ui.select;
    const items = (sel.ids || []).map((id) => S.items.get(id)).filter((it) => it && it.origin === 'local' && !it.demo);
    if (!items.length) return;
    const token = ++galleryProbeToken;
    Promise.all(items.map((it) => checkGalleryAvailability(it, { fresh: true }))).then(() => {
      if (token !== galleryProbeToken) return;
      if (!S.ui.select.active || S.ui.select.source !== 'library') return;
      const bar = $app.querySelector('.select-bar'); if (bar) bar.outerHTML = renderSelectionBar();
    }).catch(() => { /* 查询失败保持可操作；真正保存前还会复核 */ });
  }
  function blobToBase64(blob) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => { const s = String(reader.result || ''); const i = s.indexOf(','); resolve(i >= 0 ? s.slice(i + 1) : s); };
      reader.onerror = () => reject(reader.error || new Error('读取图片失败'));
      reader.readAsDataURL(blob);
    });
  }
  function saveFileName(item, blob) {
    const fmt = XY.Media.formatOf(blob) || XY.Media.formatOf({ name: (item && (item.filename || item.title)) || '', type: (blob && blob.type) || '' });
    let ext = (fmt && fmt.ext) || 'jpg'; if (ext === 'jpeg' || ext === 'jpe' || ext === 'jfif') ext = 'jpg';
    const base = String((item && item.title) || 'Photo').replace(/[\\/:*?"<>|\x00-\x1f]/g, '_').replace(/\.[^.]+$/, '').trim().slice(0, 36) || 'Photo';
    const d = new Date(), p = (n) => String(n).padStart(2, '0');
    const stamp = d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + '_' + p(d.getHours()) + p(d.getMinutes()) + p(d.getSeconds());
    return 'Photo_' + base + '_' + stamp + '.' + ext;
  }
  function triggerBrowserDownload(blob, name) {
    const url = URL.createObjectURL(blob); const a = document.createElement('a');
    a.href = url; a.download = name; a.style.display = 'none'; document.body.appendChild(a); a.click();
    setTimeout(() => { try { a.remove(); URL.revokeObjectURL(url); } catch (_) { /* noop */ } }, 30000);
  }
  function saveBlobLocally(blob, item) {
    const name = saveFileName(item, blob);
    const fmt = XY.Media.formatOf(blob) || XY.Media.formatOf({ name, type: blob.type || '' });
    const mime = fmt ? fmt.mime : (blob.type || 'image/jpeg');
    if (window.XianyingAndroid) {
      if (typeof window.XianyingAndroid.saveImageToGallery !== 'function') return Promise.reject(new Error('当前安装包不支持保存到相册，请升级 Photo'));
      return blobToBase64(blob).then((b64) => {
        let raw = '';
        try { raw = window.XianyingAndroid.saveImageToGallery(name, mime, b64); } catch (err) { throw new Error('原生保存调用失败：' + (err && err.message ? err.message : '未知错误')); }
        let res = {}; try { res = JSON.parse(raw || '{}'); } catch (_) { res = {}; }
        if (!res.ok) {
          const msg = res.error === 'permission_denied' ? '系统需要存储权限，可改用系统分享保存' : (res.error || '相册写入失败');
          throw new Error(msg);
        }
        return { name: res.name || name, where: '手机相册 ' + (res.bucket || 'Pictures/Photo'), native: true };
      });
    }
    triggerBrowserDownload(blob, name);
    return Promise.resolve({ name: name, where: '浏览器下载', native: false });
  }
  async function pickSaveBlob(item) {
    if (!item) throw new Error('照片不存在');
    // 本机导入的原图若仍在应用副本里：普通图片优先写回原始字节（保持原格式/原画质）；大体积 RAW 才退回显影后的 JPEG。
    if (item.origin === 'local' && !item.demo && item.imageBlob instanceof Blob && item.imageBlob.size) {
      const originalFmt = XY.Media.formatOf(item.imageBlob) || XY.Media.formatOf({ name: item.filename || item.title || '', type: item.imageBlob.type || '' });
      if (!(originalFmt && originalFmt.raw)) return item.imageBlob;
    }
    if (item.displayBlob instanceof Blob && item.displayBlob.size) return item.displayBlob;
    if (item.imageBlob instanceof Blob && item.imageBlob.size) return item.imageBlob;
    if (item.thumbBlob instanceof Blob && item.thumbBlob.size) return item.thumbBlob;
    if (/^data:image\//i.test(String(item.image || '')) || /^blob:/i.test(String(item.image || ''))) {
      const r = await fetch(item.image); if (!r.ok) throw new Error('读取图片失败'); const b = await r.blob(); if (!b.size) throw new Error('图片为空'); return b;
    }
    throw new Error('没有可保存的图片');
  }
  async function saveCurrentToLocal() {
    const item = currentItem(); if (!item) return;
    if (saveLocalBusy) { toast('正在保存，请稍候…', '', '', 1600); return; }
    saveLocalBusy = true;
    try {
      if (item.origin !== 'online') {
        const status = await checkGalleryAvailability(item, { fresh: true });
        if (status.exists) { toast('这张照片本来就在本机，无需再次保存', '', '', 2300); return; }
        toast('检测到相册原图已删除，正在从 Photo 副本重新保存…', '', '', 2400);
      } else {
        toast('正在保存到手机相册…', '', '', 1800);
      }
      let blob = null;
      if (S.items.has(item.id)) {
        blob = await pickSaveBlob(item);
      } else {
        try { blob = await Providers.previewDisplayBlob(item); } catch (_) { /* 回退原始下载 */ }
        if (!blob) blob = await Providers.downloadBestBlob(item);
      }
      const res = await saveBlobLocally(blob, item);
      rememberGalleryBackup(item, blob, res);
      toast('已保存到' + res.where + ' · ' + res.name, '', '', 3200);
    } catch (err) {
      toast('保存失败：' + (err && err.message ? err.message : '无法写入相册'), '', '', 3400);
    } finally { saveLocalBusy = false; }
  }
  async function saveSelectionToLocal() {
    const sel = S.ui.select; if (!sel.active || sel.source !== 'library') return;
    const items = (sel.ids || []).map((id) => S.items.get(id)).filter(Boolean);
    if (saveLocalBusy) { toast('正在保存，请稍候…', '', '', 1600); return; }
    saveLocalBusy = true;
    let ok = 0, failed = 0, skipped = 0;
    try {
      const checked = await Promise.all(items.map(async (it) => {
        if (it.origin === 'online') return { it: it, eligible: true };
        if (it.origin === 'local' && !it.demo) { const st = await checkGalleryAvailability(it, { fresh: true }); return { it: it, eligible: !st.exists }; }
        return { it: it, eligible: false };
      }));
      const eligible = checked.filter((x) => x.eligible).map((x) => x.it);
      skipped = items.length - eligible.length;
      if (!eligible.length) { toast('所选照片都在本机相册里，无需再次保存', '', '', 2400); return; }
      for (let i = 0; i < eligible.length; i++) {
        toast('正在保存 ' + (i + 1) + ' / ' + eligible.length + ' 到手机相册…', '', '', 1800);
        let blob = null;
        try { blob = await pickSaveBlob(eligible[i]); const res = await saveBlobLocally(blob, eligible[i]); rememberGalleryBackup(eligible[i], blob, res); ok++; }
        catch (err) { failed++; console.warn('[Photo] 保存到本地失败', eligible[i] && eligible[i].id, err); }
      }
      toast('已保存 ' + ok + ' 张到手机相册' + (skipped ? ' · 跳过 ' + skipped + ' 张相册已有' : '') + (failed ? ' · ' + failed + ' 张失败' : ''), '', '', 3400);
    } finally { saveLocalBusy = false; scheduleGalleryProbe(); }
  }

  /* ───────── 交互：文件导入 ───────── */
  function pickFiles() { if ($file) { $file.value = ''; $file.click(); } }
  async function importFiles(fileList, providerName) {
    const all = Array.from(fileList || []);
    const files = all.filter((f) => XY.Media.isSupportedFile(f));
    const skipped = all.length - files.length;
    if (!files.length) { toast('不支持这种图片格式 · 请选择 ' + XY.Media.formatLabelList(), '', '', 3200); return 0; }
    const batch = files.slice(0, 30);
    toast('正在添加 ' + batch.length + ' 张照片…', '', '', 1800);
    const added = [];
    let failed = 0;
    for (const f of batch) {
      let item = null;
      try {
        const now = new Date().toISOString();
        const base = { id: uid('local'), title: String(f.name || '未命名').replace(/\.[^.]+$/, '').slice(0, 60) || '未命名', filename: f.name || '', origin: 'local', provider: providerName || '本机相册', author: '', authorUrl: '', sourceUrl: '', license: '', note: '', favorite: false, status: 'pending', tags: ['本机导入'], groups: [], addedAt: now, annotatedAt: null, updatedAt: now, order: ++S.nextOrder };
        // 关键：先挂原图 Blob 并在片单显示占位（毫秒级），再写库；缩略图/2560px 显示图交给后台队列。
        item = XY.Media.attachBlob(base, f);
        const v0 = S.ui.viewer;
        if (S.ui.tab === 'viewer' && v0.source === 'library') v0.queue.push(item.id);
        S.items.set(item.id, item);
        if (added.length === 0) renderApp();
        await Store.put(item);
        added.push(item);
        scheduleMediaEnhance(item);
      } catch (err) {
        failed++;
        console.warn('导入文件失败', f.name, err);
        if (item) {
          S.items.delete(item.id);
          const vq = S.ui.viewer; const qi = vq.queue.indexOf(item.id); if (qi >= 0) vq.queue.splice(qi, 1);
        }
      }
    }
    if (!added.length) { renderApp(); toast('导入失败：无法读取所选图片，请重试或换一张', '', '', 3200); return 0; }
    if (added.length > 1) renderApp();
    const extra = (skipped > 0 ? ' · 已略过 ' + skipped + ' 张不支持的文件' : '') + (failed > 0 ? ' · ' + failed + ' 张读取失败' : '');
    toast('已添加 ' + added.length + ' 张到片单 · 未分组' + (S.ui.tab === 'viewer' && S.ui.viewer.source === 'library' ? ' · 可在抽片继续右滑查看' : '') + extra, '', '', 3200);
    return added.length;
  }

  /* ───────── 安卓原生：系统分享（相册 → 分享 → Photo）与超级拖放接收 ─────────
     原生层只负责把收到的 content:// 图片登记到待导入队列，并通过同源 /incoming/<id> 流式交给页面；
     读取、存 IndexedDB、去重与 toast 都复用上面的 importFiles，图片不会上传到网络。 */
  async function drainAndroidIncoming() {
    const bridge = window.XianyingAndroid;
    if (!bridge || typeof bridge.getIncomingImages !== 'function' || !appReady || sharedImportBusy) return;
    sharedImportBusy = true;
    try {
      let incoming = [];
      try { incoming = JSON.parse(bridge.getIncomingImages() || '[]'); } catch (_) { incoming = []; }
      if (!Array.isArray(incoming) || !incoming.length) return;
      const files = [];
      const ids = [];
      let failed = 0;
      for (const entry of incoming.slice(0, 30)) {
        try {
          const r = await fetch(entry.url, { cache: 'no-store' });
          if (!r.ok) throw new Error('HTTP ' + r.status);
          const blob = await r.blob();
          if (!blob.size) throw new Error('空图片');
          const type = entry.mime && !/\/\*$/.test(entry.mime) ? entry.mime : (blob.type && !/\/\*$/.test(blob.type) ? blob.type : 'image/jpeg');
          const name = String(entry.name || ('分享照片-' + (files.length + 1) + '.jpg')).replace(/[\\/:*?"<>|]/g, '_');
          files.push(new File([blob], name, { type }));
          ids.push(entry.id);
        } catch (err) {
          failed++;
          ids.push(entry && entry.id);
          console.warn('读取安卓分享图片失败', entry && entry.name, err);
        }
      }
      // 已读入 Blob/File 的条目即可释放原生 URI 权限；失败条目也确认，避免坏文件在队列中无限重试。
      ids.forEach((id) => { try { if (id) bridge.ackIncomingImage(String(id)); } catch (_) { /* 非安卓或桥已销毁 */ } });
      if (files.length) {
        if (S.ui.tab !== 'library') switchTab('library');
        const imported = await importFiles(files, '系统分享');
        if (failed > 0 || imported < files.length) toast('已导入 ' + imported + ' 张；另有 ' + (files.length - imported + failed) + ' 张无法读取（可能是不支持的格式）', '', '', 3600);
      } else if (failed > 0) {
        toast('未能读取分享的图片，请重试或改用侧栏「导入照片」', '', '', 3600);
      }
    } finally {
      sharedImportBusy = false;
      if (sharedImportRequested) { sharedImportRequested = false; setTimeout(drainAndroidIncoming, 40); }
    }
  }
  window.XianyingReceiveShared = function () {
    sharedImportRequested = true;
    if (appReady && !sharedImportBusy) setTimeout(drainAndroidIncoming, 0);
  };

  // 旧版本导入的照片曾整张存成 data:image/... Base64。启动后先快速转成原图 Blob（不再等缩图），
  // 缩略图/显示图交给后台队列；不覆盖同时发生的批注/收藏/删除，失败则下次启动再试。
  async function migrateLegacyLibraryMedia() {
    if (!XY.Media) return;
    for (const item of Array.from(S.items.values())) {
      if (!item || item.imageBlob instanceof Blob || !/^data:image\//i.test(String(item.image || ''))) continue;
      try {
        const response = await fetch(item.image);
        const blob = await response.blob();
        if (!(blob instanceof Blob) || !blob.size) continue;
        if (S.items.get(item.id) !== item) continue;
        const attached = XY.Media.attachBlob({}, blob);
        item.imageBlob = attached.imageBlob;
        item.displayBlob = null;
        item.thumbBlob = null;
        item.image = attached.image;
        item.fullImage = attached.image;
        item.display = attached.image;
        item.thumb = attached.image;
        item.thumbWidth = 0; item.thumbHeight = 0;
        await Store.put(item);
        scheduleMediaEnhance(item);
      } catch (err) {
        console.warn('[Photo] 旧图片转存失败，下次启动重试', item.id, err);
      }
      await new Promise((resolve) => setTimeout(resolve, 0));
    }
  }

  /* ───────── 交互：批注、收藏、分类 ───────── */
  function ensureDefaultGroup() {
    let groups = S.settings.groups || (S.settings.groups = []);
    let g = groups.find((x) => x.id === 'g-default' || x.name === '默认分组');
    if (!g) { g = { id: 'g-default', name: '默认分组' }; groups.unshift(g); }
    if (S.settings.defaultGroupId !== g.id) { S.settings.defaultGroupId = g.id; Store.saveSettings(S.settings); }
    return g;
  }
  async function toggleFav() {
    if (favBusy) return;
    favBusy = true;
    try {
      const before = currentItem(); if (!before) return;
      const wasInLib = S.items.has(before.id);
      // 先冲刷刚刚写下的批注；若它是推荐图，commitNoteDraft 会完成导入，下面只是给同一张图点亮收藏。
      await commitNoteDraft();
      const item = currentItem(); if (!item) return;
      if (!wasInLib) {
        if (item.origin !== 'online') return;
        let saved;
        if (S.items.has(item.id)) saved = S.items.get(item.id);
        else { toast('正在下载并收藏…', '', '', 1800); saved = await importForAutoSave(item); }
        saved.favorite = true; saved.updatedAt = new Date().toISOString();
        await Store.put(saved);
        scheduleMediaEnhance(saved);
        renderApp();
        const gname = groupName((saved.groups || [])[0]) || '默认分组';
        toast('已收藏并导入片单 · 已加入「' + gname + '」', '', '', 2600);
        if (noteDirty && noteContext(saved.id)) scheduleNoteAutosave();
        return;
      }
      item.favorite = !item.favorite; item.updatedAt = new Date().toISOString();
      await Store.put(item); renderApp();
      toast(item.favorite ? '已收藏' : '已取消收藏', '', '', 1500);
    } catch (err) {
      toast('收藏失败：' + (err && err.message ? err.message : '网络不可用') + '，请重试', '', '', 3200);
    } finally { favBusy = false; }
  }
  function openNoteEdit() { /* v0.9：文字框本身可直接编辑，无需进入另一个编辑模式。 */ }
  async function saveNote() { await commitNoteDraft(); }
  async function openClassify() {
    const before = currentItem(); if (!before) return;
    await commitNoteDraft();
    const pending = autoImportJobs.get(before.id);
    if (pending) { try { await pending; } catch (_) { /* 仍可在错误提示后重试 */ } }
    const item = currentItem(); if (!item) return;
    if (!S.items.has(item.id) && failedNoteDrafts.has(item.id)) {
      toast('批注导入保存失败：请检查网络后，再输入文字或离开画面以重试', '', '', 3200);
      return;
    }
    const existing = S.items.has(item.id);
    S.ui.classify = { id: item.id, existing, selected: existing ? (item.groups || []).slice() : [] };
    S.ui.viewer.sheet = null; renderApp();
  }
  async function confirmClassify() {
    const c = S.ui.classify; if (!c) return; const src = getItem(c.id); if (!src) return;
    const now = new Date().toISOString(); const chosen = (c.selected || []).filter((gid) => groupName(gid));
    if (c.existing && S.items.has(c.id)) {
      const old = S.items.get(c.id);
      old.groups = chosen; old.updatedAt = now;
      await Store.put(old); S.ui.classify = null; renderApp();
      toast(chosen.length ? '已保存分组 · 共 ' + chosen.length + ' 个' : '已保存 · 未加入任何分组', '', '', 2200);
      return;
    }
    if (src.origin === 'online' && !S.items.has(src.id)) {
      // 下载期间先保留面板；失败时提示并允许重试，不把半成品写进片库。
      const btn = document.querySelector('[data-action="confirmClassify"]'); if (btn) { btn.disabled = true; btn.classList.add('is-loading'); }
      try {
        const got = await Providers.materialize(src);
        const item = Object.assign({}, got, { origin: 'online', status: 'pending', favorite: false, note: '', groups: chosen, addedAt: now, importedAt: now, annotatedAt: null, updatedAt: now, order: ++S.nextOrder });
        await Store.put(item); S.items.set(item.id, item); scheduleMediaEnhance(item); S.ui.classify = null; renderApp();
        toast('已下载收入片单 · ' + (chosen.length ? '加入 ' + chosen.length + ' 个分组' : '暂未分组') + ' · 可下滑写批注', '', '', 3200);
      } catch (err) {
        if (btn) { btn.disabled = false; btn.classList.remove('is-loading'); }
        toast('下载失败：' + (err && err.message ? err.message : '网络不可用') + '，请重试', '', '', 3500);
      }
      return;
    }
    S.ui.classify = null; renderApp(); toast('这张照片已不在片单里', '', '', 2200);
  }

  /* ───────── 交互：移除与撤销 ───────── */
  function hideRecPermanently(id) { /* 联网结果在下次刷新时自然更新，不再维护演示推荐黑名单。 */ }
  function refindRecInViewer() { /* v0.9：推荐只来自实时联网结果。 */ }
  function removeFromQueue(id) {
    clearTimeout(noteTimer); noteDirty = false; noteDirtyId = '';
    const v = S.ui.viewer; const i = v.queue.indexOf(id);
    if (i >= 0) { v.queue.splice(i, 1); if (v.index >= v.queue.length) v.index = Math.max(0, v.queue.length - 1); }
    v.sheet = null; v.noteEditing = false; v.noteDraft = '';
  }
  async function viewerTrash() {
    const item = currentItem(); if (!item) return;
    openSheet('trash');
  }
  async function trashDeletePhoto() {
    const item = currentItem(); if (!item) return;
    if (S.items.has(item.id)) { S.ui.viewer.sheet = null; S.ui.modal = { type: 'delete', id: item.id }; renderApp(); return; }
    S.ui.undo = { hiddenId: item.id, queueSource: S.ui.viewer.source, queueIndex: Math.max(0, S.ui.viewer.queue.indexOf(item.id)) };
    hideRecPermanently(item.id); removeFromQueue(item.id); refindRecInViewer(); renderApp();
    toast('已从推荐隐藏这条灵感', '撤销', 'undoDelete');
  }
  async function trashRemoveGroups() {
    const item = currentItem(); if (!item) return;
    if (!S.items.has(item.id)) { toast('这张图还在推荐里，先点右下角 ＋ 导入'); return; }
    if (!(item.groups || []).length) { toast('这张照片还没有加入任何分组'); return; }
    S.ui.viewer.sheet = null; S.ui.modal = { type: 'removeGroups', id: item.id, selected: [] }; renderApp();
  }
  async function confirmRemoveGroups(all) {
    const m = S.ui.modal; if (!m || m.type !== 'removeGroups') return; const item = S.items.get(m.id); if (!item) { S.ui.modal = null; renderApp(); return; }
    const drop = new Set(all ? (item.groups || []) : (m.selected || []));
    const before = (item.groups || []).length;
    item.groups = (item.groups || []).filter((gid) => !drop.has(gid)); item.updatedAt = new Date().toISOString();
    await Store.put(item); S.ui.modal = null; renderApp();
    toast((all ? '已移出全部分组' : '已移出 ' + Math.max(0, before - item.groups.length) + ' 个分组') + ' · 照片、批注与收藏保留', '', '', 2600);
  }
  function releaseUndoSnapshot(u) {
    if (!u) return;
    const list = Array.isArray(u.items) ? u.items : (u.item ? [u.item] : []);
    for (const it of list) { if (XY.Media && typeof XY.Media.releaseItemUrls === 'function') XY.Media.releaseItemUrls(it); }
  }
  function cancelUndoRelease() { if (undoReleaseTimer) { clearTimeout(undoReleaseTimer); undoReleaseTimer = 0; } }
  function scheduleUndoRelease(u, ms) {
    cancelUndoRelease();
    undoReleaseTimer = setTimeout(() => {
      undoReleaseTimer = 0;
      if (S.ui.undo !== u) return;
      S.ui.undo = null; releaseUndoSnapshot(u);
    }, ms || 12000);
  }
  async function confirmDelete() {
    const m = S.ui.modal; if (!m) return; const item = getItem(m.id); S.ui.modal = null; if (!item) { renderApp(); return; }
    cancelUndoRelease(); if (S.ui.undo) releaseUndoSnapshot(S.ui.undo);
    S.ui.undo = { item: Object.assign({}, item), queueSource: S.ui.viewer.source, queueIndex: Math.max(0, S.ui.viewer.queue.indexOf(item.id)) };
    if (S.items.has(item.id)) {
      await Store.remove(item.id); S.items.delete(item.id);
      if (item.origin === 'online') hideRecPermanently(item.id);
    } else {
      S.ui.undo = { hiddenId: item.id, queueSource: S.ui.viewer.source, queueIndex: Math.max(0, S.ui.viewer.queue.indexOf(item.id)) }; hideRecPermanently(item.id);
    }
    dropViewerPreview(item.id);
    removeFromQueue(item.id); refindRecInViewer(); renderApp(); toast('已移出片单 · 原图未受影响', '撤销', 'undoDelete');
    scheduleUndoRelease(S.ui.undo, 12000);
  }
  async function confirmBatchDelete() {
    const m = S.ui.modal; if (!m || m.type !== 'batchDelete') return;
    const ids = (m.ids || []).slice(); S.ui.modal = null;
    cancelUndoRelease(); if (S.ui.undo) releaseUndoSnapshot(S.ui.undo);
    const removed = [];
    for (const id of ids) {
      const it = S.items.get(id); if (!it) continue;
      removed.push(Object.assign({}, it));
      await Store.remove(id); S.items.delete(id); dropViewerPreview(id);
      if (it.origin === 'online') hideRecPermanently(id);
    }
    const v = S.ui.viewer;
    S.ui.undo = { items: removed, queueSnapshot: v.queue.slice(), queueIndex: v.index };
    v.queue = v.queue.filter((id) => !ids.includes(id));
    if (v.index >= v.queue.length) v.index = Math.max(0, v.queue.length - 1);
    clearSelection(false); refindRecInViewer(); renderApp();
    if (removed.length) toast('已删除 ' + removed.length + ' 张照片 · 原图未受影响', '撤销', 'undoDelete', 5200); else toast('所选照片已不在片单里');
    if (removed.length) scheduleUndoRelease(S.ui.undo, 12000);
  }
  async function undoDelete() {
    const u = S.ui.undo; if (!u) return; S.ui.undo = null; cancelUndoRelease();
    const restoreQueue = (id) => {
      const v = S.ui.viewer;
      if (!u.queueSource || v.source !== u.queueSource || v.queue.includes(id)) return;
      const at = Math.max(0, Math.min(u.queueIndex == null ? v.queue.length : u.queueIndex, v.queue.length));
      v.queue.splice(at, 0, id);
      if (S.ui.tab === 'viewer' && S.ui.returnTab === u.queueSource) v.index = at;
    };
    if (Array.isArray(u.items)) {
      for (const it of u.items) {
        await Store.put(it); S.items.set(it.id, it); scheduleMediaEnhance(it);
        if (it.origin === 'online') S.settings.hiddenRecs = S.settings.hiddenRecs.filter((x) => x !== it.id);
      }
      Store.saveSettings(S.settings);
      const v = S.ui.viewer;
      if (Array.isArray(u.queueSnapshot)) { v.queue = u.queueSnapshot.slice(); v.index = Math.max(0, Math.min(u.queueIndex || 0, Math.max(0, v.queue.length - 1))); }
      refindRecInViewer(); renderApp(); toast('已恢复 ' + u.items.length + ' 张照片');
      return;
    }
    if (u.item) {
      await Store.put(u.item); S.items.set(u.item.id, u.item); scheduleMediaEnhance(u.item);
      restoreQueue(u.item.id);
      if (u.item.origin === 'online') { S.settings.hiddenRecs = S.settings.hiddenRecs.filter((x) => x !== u.item.id); Store.saveSettings(S.settings); refindRecInViewer(); }
    } else if (u.hiddenId) {
      S.settings.hiddenRecs = S.settings.hiddenRecs.filter((x) => x !== u.hiddenId); Store.saveSettings(S.settings); restoreQueue(u.hiddenId); refindRecInViewer();
    }
    renderApp(); toast('已恢复');
  }

  /* ───────── 交互：外观草稿 ───────── */
  function openAppearance(tab) {
    S.ui.drawer = false; S.ui.homeTab = tab === 'sources' ? 'sources' : 'appearance'; S.ui.customSourceDraft = null;
    S.ui.appearanceDraft = Object.assign({}, S.settings, {
      hiddenRecs: (S.settings.hiddenRecs || []).slice(),
      groups: (S.settings.groups || []).map((g) => ({ id: g.id, name: g.name })),
      enabledSources: (S.settings.enabledSources || []).slice(),
      customSources: customSources().map((s) => ({ id: s.id, name: s.name, url: s.url })),
    });
    renderApp();
  }
  function closeAppearance(immediate) {
    if (!S.ui.appearanceDraft) return;
    const finalize = () => { S.ui.appearanceDraft = null; S.ui.customSourceDraft = null; renderApp(); };
    if (immediate) { finalize(); return; }
    animateLayerClose('.appearance-layer', finalize, 240);
  }
  function addCustomSourceFromDraft() {
    const d = S.ui.appearanceDraft, c = S.ui.customSourceDraft; if (!d || !c) return;
    const norm = normalizeCustomSourceUrl(c.url);
    if (norm.error) { toast(norm.error); return; }
    const url = norm.url;
    const name = String(c.name || '').trim().slice(0, 24) || hostOfUrl(url).slice(0, 24) || '自定义图源';
    if (!Array.isArray(d.customSources)) d.customSources = [];
    if (d.customSources.length >= 12) { toast('自定义图源最多 12 个'); return; }
    if (d.customSources.some((s) => s.url === url)) { toast('这个网页已经添加过了'); return; }
    const id = 'custom-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 6);
    d.customSources.push({ id, name, url });
    d.enabledSources = Array.from(new Set((d.enabledSources || []).concat(id)));
    S.ui.customSourceDraft = null;
    renderApp();
    toast('已添加「' + name + '」· 点「应用图源设置」后生效', '', '', 2800);
  }
  function removeCustomSourceFromDraft(id) {
    const d = S.ui.appearanceDraft; if (!d) return;
    const s = (d.customSources || []).find((x) => x.id === id); if (!s) return;
    d.customSources = (d.customSources || []).filter((x) => x.id !== id);
    d.enabledSources = (d.enabledSources || []).filter((x) => x !== id);
    renderApp();
    toast('已移除「' + s.name + '」· 点应用图源设置后生效', '', '', 2400);
  }
  // 实时预览：只改 CSS 变量与控件状态，不重建弹层、不等「应用」。
  function syncAppearanceDom() {
    const d = S.ui.appearanceDraft; if (!d) return;
    applyTheme();
    const hue = XY.normalizeHue(d.hue);
    const hueOut = document.getElementById('hueOut'); if (hueOut) hueOut.textContent = hue + '° · ' + XY.hueName(hue);
    const hueR = document.getElementById('hueRange'); if (hueR) { if (+hueR.value !== hue) hueR.value = hue; hueR.setAttribute('aria-valuetext', hue + ' 度 ' + XY.hueName(hue)); }
    const op = document.getElementById('opacityOut'); if (op) op.textContent = d.opacity + '%';
    const hi = document.getElementById('highlightOut'); if (hi) hi.textContent = d.highlight + '%';
    const opR = document.getElementById('opacityRange'); if (opR && +opR.value !== +d.opacity) opR.value = d.opacity;
    const hiR = document.getElementById('highlightRange'); if (hiR && +hiR.value !== +d.highlight) hiR.value = d.highlight;
    const dyn = $app.querySelector('[data-action="toggleDynamic"] .switch'); if (dyn) dyn.classList.toggle('on', !!d.dynamic);
  }
  function applyAppearance() {
    const d = S.ui.appearanceDraft; if (!d) return;
    const draftCustoms = (d.customSources || []).map((s) => ({ id: s.id, name: s.name, url: s.url }));
    const known = new Set(XY.SOURCES.map((s) => s.id).concat(draftCustoms.map((s) => s.id)));
    const prevSources = JSON.stringify([S.settings.enabledSources || [], customSources().map((x) => x.id)]);
    S.settings = Object.assign({}, S.settings, { tone: 'hue', hue: XY.normalizeHue(d.hue), opacity: +d.opacity, highlight: +d.highlight, dynamic: !!d.dynamic, enabledSources: (d.enabledSources || []).filter((id) => known.has(id)), customSources: draftCustoms });
    Store.saveSettings(S.settings); S.ui.appearanceDraft = null; S.ui.customSourceDraft = null; renderApp(); toast(S.ui.homeTab === 'sources' ? '图源设置已应用' : '外观已应用 · 液态玻璃', '', '', 2200);
    const nextSources = JSON.stringify([S.settings.enabledSources || [], draftCustoms.map((x) => x.id)]);
    if (prevSources !== nextSources) {
      const disc = S.ui.discover;
      if (!allSources().some((s) => (S.settings.enabledSources || []).includes(s.id))) {
        disc.results = []; disc.error = ''; disc.message = ''; disc.loading = false; disc.loaded = false; disc.used = []; disc.failed = []; renderApp();
        toast('设置已保存 · 当前没有开启的推荐图源', '', '', 2400);
      } else if (S.ui.tab !== 'discover') {
        // 在其他主界面改了图源：清掉旧推荐并标记未加载，等用户真正打开推荐时再整合检索。
        disc.results = []; disc.error = ''; disc.message = ''; disc.loading = false; disc.loaded = false; disc.used = []; disc.failed = []; disc.page = 1;
      } else {
        // 图源有变化：推荐页按新的来源集合重新整合检索
        loadDiscover();
      }
    }
  }
  $app.addEventListener('input', (e) => {
    const d = S.ui.appearanceDraft; if (!d) return;
    if (e.target.id === 'hueRange') { d.hue = XY.normalizeHue(e.target.value); syncAppearanceDom(); }
    else if (e.target.id === 'opacityRange') { d.opacity = Math.min(100, Math.max(15, +e.target.value)); syncAppearanceDom(); }
    else if (e.target.id === 'highlightRange') { d.highlight = Math.min(100, Math.max(0, +e.target.value)); syncAppearanceDom(); }
  });

  /* ───────── 交互：自定义分组（新建 / 重命名 / 删除） ───────── */
  function openGroupDialog(mode, id) {
    const target = id ? (S.settings.groups || []).find((g) => g.id === id) : null;
    if (id && !target) return;
    S.ui.groupDialog = { mode, id: id || '', name: mode === 'rename' ? target.name : '' };
    renderApp();
    if (mode !== 'delete') { const el = document.getElementById('groupNameInput'); if (el) { el.focus({ preventScroll: true }); if (mode === 'rename') el.select(); } }
  }
  function closeGroupDialog(immediate) {
    if (!S.ui.groupDialog) return;
    const finalize = () => { S.ui.groupDialog = null; renderApp(); };
    if (immediate) { finalize(); return; }
    animateLayerClose('.group-dialog-layer', finalize, 210);
  }
  function closeClassify(immediate) {
    if (!S.ui.classify) return;
    const finalize = () => { S.ui.classify = null; renderApp(); };
    if (immediate) { finalize(); return; }
    animateLayerClose('.sheet-layer', finalize, 225);
  }
  function closeBatch(immediate) {
    if (!S.ui.batch) return;
    const finalize = () => { S.ui.batch = null; renderApp(); };
    if (immediate) { finalize(); return; }
    animateLayerClose('.sheet-layer', finalize, 225);
  }
  function closeModal(immediate) {
    if (!S.ui.modal) return;
    const finalize = () => { S.ui.modal = null; renderApp(); };
    if (immediate) { finalize(); return; }
    animateLayerClose('.modal-layer:not(.group-dialog-layer)', finalize, 200);
  }
  async function confirmGroupDialog() {
    const g = S.ui.groupDialog; if (!g) return;
    const target = g.id ? (S.settings.groups || []).find((x) => x.id === g.id) : null;
    if (g.mode !== 'new' && !target) { S.ui.groupDialog = null; renderApp(); return; }
    if (g.mode === 'delete') {
      const id = target.id, name = target.name;
      S.settings.groups = (S.settings.groups || []).filter((x) => x.id !== id);
      Store.saveSettings(S.settings);
      const changed = [];
      for (const it of S.items.values()) {
        if ((it.groups || []).includes(id)) { it.groups = it.groups.filter((x) => x !== id); it.updatedAt = new Date().toISOString(); await Store.put(it); changed.push(it); }
      }
      if (S.ui.filter === 'group:' + id) S.ui.filter = 'all';
      S.ui.groupDialog = null; renderApp(); toast('已删除分组「' + name + '」· 照片仍保留在片单', '', '', 2800);
      return;
    }
    const name = String(g.name || '').trim();
    if (!name) { toast('请先输入分组名称'); return; }
    if (name.length > 20) { toast('分组名称最多 20 个字'); return; }
    if ((S.settings.groups || []).some((x) => x.id !== g.id && x.name.toLowerCase() === name.toLowerCase())) { toast('已经有同名分组了'); return; }
    if (g.mode === 'new') {
      S.settings.groups = (S.settings.groups || []).concat([{ id: uid('g'), name }]);
      Store.saveSettings(S.settings); S.ui.groupDialog = null; renderApp(); toast('已新建分组「' + name + '」', '', '', 2200);
    } else {
      target.name = name; Store.saveSettings(S.settings); S.ui.groupDialog = null; renderApp(); toast('已重命名为「' + name + '」', '', '', 2200);
    }
  }

  /* ───────── 指针手势 ───────── */
  let drag = null;
  let longPressTimer = null;
  let sourceDrag = null;
  const viewerPointers = new Map();
  let viewerPinch = null;
  const vZoom = () => S.ui.viewer.zoom || 1;
  function normalizeRotation(deg) {
    const x = Math.round((+deg || 0) / 90) * 90;
    return ((x % 360) + 360) % 360;
  }
  function applyViewerZoom(animate) {
    const v = S.ui.viewer, stage = document.getElementById('viewerStage'), img = document.getElementById('viewerPhoto');
    if (!stage || !img) return;
    v.zoom = Math.min(5, Math.max(1, +v.zoom || 1));
    v.panX = +v.panX || 0; v.panY = +v.panY || 0;
    if (v.zoom <= 1.015) { v.zoom = 1; v.panX = 0; v.panY = 0; }
    // 以 object-fit:contain 的真实成像尺寸计算旋转后的视觉尺寸与可平移边界，避免放大/旋转后把照片拖出视野。
    const cw = img.clientWidth || 390, ch = img.clientHeight || 650;
    const nw = img.naturalWidth || cw, nh = img.naturalHeight || ch;
    const fit = Math.min(cw / nw, ch / nh), dw = nw * fit, dh = nh * fit;
    const rot = Number.isFinite(+v.rotation) ? +v.rotation : 0;
    const normalized = normalizeRotation(rot);
    const quarter = normalized === 90 || normalized === 270;
    // 横竖互换后原来的 contain 画布会留下空白：对 90°/270° 乘一个“旋转后重新适配画框”的基准倍率。
    const rotScale = quarter ? Math.max(1, Math.min(cw / Math.max(1, dh), ch / Math.max(1, dw))) : 1;
    const vdw = (quarter ? dh : dw) * rotScale, vdh = (quarter ? dw : dh) * rotScale;
    const maxX = Math.max(0, (vdw * v.zoom - cw) / 2), maxY = Math.max(0, (vdh * v.zoom - ch) / 2);
    v.panX = Math.min(maxX, Math.max(-maxX, v.panX));
    v.panY = Math.min(maxY, Math.max(-maxY, v.panY));
    img.style.transition = animate ? 'transform .28s cubic-bezier(.16,1,.3,1)' : 'none';
    img.style.transform = 'translate3d(' + v.panX.toFixed(1) + 'px,' + v.panY.toFixed(1) + 'px,0) rotate(' + rot.toFixed(1) + 'deg) scale(' + (v.zoom * rotScale).toFixed(4) + ')';
    img.style.transformOrigin = '50% 50%';
    stage.classList.toggle('zoomed', v.zoom > 1.015 || quarter);
  }
  function resetViewerZoom() {
    const v = S.ui.viewer; v.zoom = 1; v.panX = 0; v.panY = 0;
    viewerPointers.clear(); viewerPinch = null;
    if (viewerSwapAnim) { try { viewerSwapAnim.cancel(); } catch (_) { /* noop */ } viewerSwapAnim = null; }
    const stage = document.getElementById('viewerStage'), img = document.getElementById('viewerPhoto');
    if (stage) stage.classList.remove('zoomed');
    if (img) { img.style.transition = 'none'; img.style.transform = 'rotate(' + normalizeRotation(v.rotation || 0) + 'deg)'; applyViewerZoom(false); }
  }
  // 双指转动约 45°：每次手势只转一次 90°，可连续两次手势转 180°；旋转结果按照片持久化（0/90/180/270）。
  function rotateViewerBy(delta) {
    const v = S.ui.viewer, item = currentItem(); if (!item || isUnsupportedItem(item)) return;
    v.rotation = (+v.rotation || 0) + delta;
    v.zoom = 1; v.panX = 0; v.panY = 0;
    item.rotation = normalizeRotation(v.rotation);
    if (S.items.has(item.id)) Store.put(item).catch(() => { /* 旋转仍保留在当前会话 */ });
    applyViewerZoom(true);
    toast(delta > 0 ? '图片已顺时针旋转 90°' : '图片已逆时针旋转 90°', '', '', 1600);
  }
  $app.addEventListener('pointerdown', (e) => {
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    // 片单 / 推荐：按住图片约半秒进入多选（单选也可直接操作）。
    const pressable = e.target.closest('#libGrid .tile[data-open], .rec-grid .rec-card[data-open]');
    if (pressable && !S.ui.select.active && !S.ui.drawer && !S.ui.appearanceDraft && !S.ui.modal && !S.ui.groupDialog && !S.ui.batch &&
        ((S.ui.tab === 'library' && pressable.classList.contains('tile')) || (S.ui.tab === 'discover' && pressable.classList.contains('rec-card')))) {
      clearTimeout(itemPressTimer);
      itemPress = { id: pressable.dataset.open, source: S.ui.tab, pointerId: e.pointerId, x: e.clientX, y: e.clientY };
      itemPressTimer = setTimeout(() => {
        if (itemPress && itemPress.pointerId === e.pointerId) {
          const p = itemPress; itemPress = null;
          suppressClick = true; setTimeout(() => { suppressClick = false; }, 680);
          enterSelect(p.source, p.id);
        }
      }, 520);
    }
    const strip = e.target.closest('#sourceStrip');
    if (strip && S.ui.tab === 'discover') {
      sourceDrag = { id: e.pointerId, node: strip, x: e.clientX, y: e.clientY, scrollLeft: strip.scrollLeft, moved: false };
      return;
    }
    const stage = e.target.closest('#viewerStage');
    if (S.ui.tab === 'viewer' && (S.ui.viewer.sheet === 'info' || S.ui.viewer.sheet === 'note') && !S.ui.modal && !S.ui.classify) {
      const panel = e.target.closest('.viewer-panel');
      // 移动端：点按文字框仍聚焦输入；从文字框上起手向下滑也能收起弹层。桌面鼠标保留拖选文字。
      const field = e.target.closest('input,textarea');
      const canDragFromField = !!field && e.pointerType !== 'mouse';
      if ((panel || (stage && e.target.closest('button,a,input,textarea') === null)) && e.target.closest('button,a') === null && (!field || canDragFromField)) {
        const node = document.querySelector('.viewer-docked');
        if (node) {
          const scrollEl = panel || node.querySelector('.viewer-panel');
          panelDrag = { id: e.pointerId, node, panel: scrollEl, y: e.clientY, lastY: e.clientY, startScrollTop: scrollEl ? scrollEl.scrollTop : 0, pulling: false, pullBase: e.clientY, t: performance.now(), moved: false };
          try { $app.setPointerCapture(e.pointerId); } catch (_) { /* noop */ }
          return;
        }
      }
    }
    if (stage && S.ui.tab === 'viewer' && !S.ui.viewer.sheet && !S.ui.modal && !S.ui.classify && !S.ui.appearanceDraft) {
      try { stage.setPointerCapture(e.pointerId); } catch (_) { /* noop */ }
      viewerPointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (viewerPointers.size >= 2) {
        const pts = Array.from(viewerPointers.values()); const v = S.ui.viewer;
        clearTimeout(longPressTimer); longPressTimer = null; drag = null;
        stage.style.transition = 'none'; stage.style.transform = '';
        viewerPinch = {
          dist: Math.max(1, Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y)),
          angle: Math.atan2(pts[1].y - pts[0].y, pts[1].x - pts[0].x),
          rotated: false, moved: new Set(), zoom: vZoom(), panX: v.panX || 0, panY: v.panY || 0,
        };
        return;
      }
      if (vZoom() > 1.015) {
        const v = S.ui.viewer;
        drag = { id: e.pointerId, x: e.clientX, y: e.clientY, t: performance.now(), moved: false, mode: 'pan', panX: v.panX || 0, panY: v.panY || 0 };
        return;
      }
      const now = performance.now();
      drag = { id: e.pointerId, x: e.clientX, y: e.clientY, t: now, lastX: e.clientX, lastY: e.clientY, lastT: now, vx: 0, vy: 0, moved: false, mode: 'swipe' };
      clearTimeout(longPressTimer);
      longPressTimer = setTimeout(() => {
        if (drag && drag.id === e.pointerId && !drag.moved) {
          // 面板会立即重绘接管后续点击；不使用 suppressClick，避免吞掉用户对面板的第一下点击。
          drag = null; saveCurrentToLocal();
        }
      }, 560);
      return;
    }
    const view = e.target.closest('#libraryView, #discoverView');
    if (view && !S.ui.drawer && !S.ui.appearanceDraft && !S.ui.modal && !S.ui.classify && !S.ui.batch && !S.ui.groupDialog) {
      const isLibrary = view.id === 'libraryView';
      if (isLibrary) {
        if (e.target.closest('#drawer') === null) libSwipe = { id: e.pointerId, x: e.clientX, y: e.clientY, t: performance.now(), from: 'library' };
      } else if (!e.target.closest('input, textarea, a, #sourceStrip')) {
        // 推荐页也支持从右边缘（或照片卡片上）右滑呼出同一个侧栏。
        libSwipe = { id: e.pointerId, x: e.clientX, y: e.clientY, t: performance.now(), from: 'discover' };
      }
      if (isLibrary && e.target.closest('#libGrid')) {
        libPointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (libPointers.size === 2) {
          // 两指缩放属于片单本身，取消侧栏右滑判定，避免双指张开时误呼出抽屉。
          libSwipe = null;
          const pts = Array.from(libPointers.values()); pinchStart = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y); pinchArmed = true;
        }
      }
      return;
    }
    // 抽屉内轻触/长按/右滑/竖向滚动都不关闭；只有明确向左滑动（见 pointermove 阈值）才跟手收起，避免一碰就滑回去。
    const swipeDrawer = e.target.closest('#drawer');
    if (swipeDrawer && S.ui.drawer && !swipeDrawer.classList.contains('is-closing')) {
      const now = performance.now();
      handleDrag = { id: e.pointerId, x0: e.clientX, y0: e.clientY, lastX: e.clientX, lastY: e.clientY, lastT: now, t: now, vx: 0, active: false, width: Math.max(1, swipeDrawer.getBoundingClientRect().width || 292) };
    }
  });
  $app.addEventListener('pointermove', (e) => {
    if (itemPress && itemPress.pointerId === e.pointerId) {
      if (Math.abs(e.clientX - itemPress.x) > 8 || Math.abs(e.clientY - itemPress.y) > 8) { clearTimeout(itemPressTimer); itemPressTimer = 0; itemPress = null; }
    }
    if (handleDrag && handleDrag.id === e.pointerId) {
      const h = handleDrag, now = performance.now(), dt = Math.max(1, now - h.lastT);
      if (e.clientX !== h.lastX) h.vx = (e.clientX - h.lastX) / dt;
      h.lastX = e.clientX; h.lastY = e.clientY; h.lastT = now;
      const dx = e.clientX - h.x0, dy = e.clientY - h.y0;
      if (!h.active) {
        // 先判定主轴：竖向移动超过14px且不横向，交还给原生滚动；向右滑不拖抽屉。
        if (Math.abs(dy) > 14 && Math.abs(dy) > Math.abs(dx) * 1.05) { handleDrag = null; return; }
        if (dx > 12 && Math.abs(dx) > Math.abs(dy) * 1.2) { handleDrag = null; return; }
        if (dx < -12 && Math.abs(dx) > Math.abs(dy) * 1.25) {
          h.active = true; suppressClick = true;
          h.dx = dx; h.startT = now;
          const drawer = document.getElementById('drawer');
          if (drawer) { drawer.style.animation = 'none'; drawer.style.transition = 'none'; drawer.style.willChange = 'transform'; }
        } else return;
      }
      const drawer = document.getElementById('drawer');
      if (!drawer) { handleDrag = null; return; }
      h.dx = dx; h.active = true;
      const offset = Math.max(-h.width, Math.min(0, dx));
      drawer.style.transform = 'translate3d(' + offset.toFixed(1) + 'px,0,0)';
      const scrim = drawer.previousElementSibling;
      if (scrim && scrim.classList.contains('drawer-scrim')) scrim.style.opacity = String(Math.max(.22, 1 - Math.min(1, -dx / h.width) * .78));
      if (e.cancelable) e.preventDefault();
      return;
    }
    if (panelDrag && panelDrag.id === e.pointerId) {
      const pd = panelDrag, panel = pd.panel, step = e.clientY - pd.lastY; pd.lastY = e.clientY;
      if (panel) {
        if (!pd.pulling) {
          if (step < 0) {
            // 手指上滑：向下浏览详情（scrollTop 增加），面板本身不移动。
            pd.moved = true; panel.scrollTop = Math.min(panel.scrollHeight, panel.scrollTop - step); syncPanelScrollbar();
            pd.node.style.transition = ''; pd.node.style.transform = '';
            if (e.cancelable) e.preventDefault(); return;
          }
          if (step > 0 && panel.scrollTop > 0) {
            // 手指下滑时先把已经滚下去的内容滚回顶部，不立即拖走面板。
            pd.moved = true; panel.scrollTop = Math.max(0, panel.scrollTop - step); syncPanelScrollbar();
            if (e.cancelable) e.preventDefault(); return;
          }
          if (step <= 0) return;
          // 已经位于内容顶部仍继续下拉：进入下拉关闭。
          // 基准取本次移动之前的位置，保留已经发生的下拉步长（兼容一次事件就滑出阈值的手势）。
          pd.pulling = true; pd.pullBase = e.clientY - step;
        }
        const pull = e.clientY - pd.pullBase;
        if (pull <= 0) { pd.pulling = false; pd.pullBase = e.clientY; pd.node.style.transition = 'none'; pd.node.style.transform = ''; return; }
        if (pull > 4) pd.moved = true;
        if (pull > 0) {
          pd.node.style.transition = 'none';
          pd.node.style.transform = 'translate3d(0,' + (pull * .96) + 'px,0)';
        }
      }
      if (e.cancelable) e.preventDefault();
      return;
    }
    if (sourceDrag && sourceDrag.id === e.pointerId) {
      const dx = e.clientX - sourceDrag.x, dy = e.clientY - sourceDrag.y;
      if (!sourceDrag.moved && Math.abs(dx) > 4 && Math.abs(dx) > Math.abs(dy)) { sourceDrag.moved = true; sourceDrag.node.classList.add('dragging'); }
      if (sourceDrag.moved) { e.preventDefault(); sourceDrag.node.scrollLeft = sourceDrag.scrollLeft - dx; }
      return;
    }
    if (libSwipe && libSwipe.id === e.pointerId) {
      const sdx = e.clientX - libSwipe.x, sdy = e.clientY - libSwipe.y;
      if (Math.abs(sdy) > 16 && Math.abs(sdy) > Math.abs(sdx) * 1.2) libSwipe = null;
    }
    if (viewerPointers.has(e.pointerId)) {
      viewerPointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (viewerPinch && viewerPointers.size >= 2) {
        const pts = Array.from(viewerPointers.values());
        const dist = Math.max(1, Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y));
        const v = S.ui.viewer;
        if (!viewerPinch.rotated) {
          // 等两个手指都至少更新过一次再计算夹角，避免两指事件先后到达时把“手指领先几毫秒”误判成反向旋转。
          viewerPinch.moved.add(e.pointerId);
          if (viewerPinch.moved.size >= 2) {
            viewerPinch.moved.clear();
            const angle = Math.atan2(pts[1].y - pts[0].y, pts[1].x - pts[0].x);
            let diff = angle - viewerPinch.angle;
            while (diff > Math.PI) diff -= Math.PI * 2;
            while (diff < -Math.PI) diff += Math.PI * 2;
            if (Math.abs(diff) > (Math.PI * 42) / 180) {
              viewerPinch.rotated = true;
              rotateViewerBy(diff > 0 ? 90 : -90);
              e.preventDefault();
              return;
            }
          }
        } else {
          // 本次双指手势已经触发旋转：保持静止直到松手，避免旋转与缩放同时抖动。
          e.preventDefault();
          return;
        }
        v.zoom = Math.min(5, Math.max(1, viewerPinch.zoom * dist / viewerPinch.dist));
        applyViewerZoom(false);
        e.preventDefault();
        return;
      }
      if (drag && drag.id === e.pointerId && drag.mode === 'pan') {
        const v = S.ui.viewer;
        v.zoom = vZoom(); v.panX = drag.panX + e.clientX - drag.x; v.panY = drag.panY + e.clientY - drag.y;
        if (Math.abs(e.clientX - drag.x) > 4 || Math.abs(e.clientY - drag.y) > 4) drag.moved = true;
        applyViewerZoom(false);
        e.preventDefault();
        return;
      }
    }
    if (libPointers.has(e.pointerId)) {
      libPointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (libPointers.size === 2 && pinchArmed) {
        const pts = Array.from(libPointers.values()); const d = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
        if (pinchStart > 0) {
          const ratio = d / pinchStart;
          if (ratio > 1.22 || ratio < .82) {
            const nextZoom = ratio > 1 ? Math.max(2, S.ui.zoom - 1) : Math.min(5, S.ui.zoom + 1);
            pinchArmed = false; libPointers.clear(); libSwipe = null; suppressClick = true; setTimeout(() => { suppressClick = false; }, 450);
            setLibraryZoom(nextZoom, { x: (pts[0].x + pts[1].x) / 2, y: (pts[0].y + pts[1].y) / 2 });
            return;
          }
        }
      }
    }
    if (drag && drag.id === e.pointerId) {
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      const nowT = performance.now(), stepT = Math.max(1, nowT - drag.lastT), stepX = e.clientX - drag.lastX, stepY = e.clientY - drag.lastY;
      drag.vx = drag.vx * .35 + (stepX / stepT) * .65;
      drag.vy = drag.vy * .35 + (stepY / stepT) * .65;
      drag.lastX = e.clientX; drag.lastY = e.clientY; drag.lastT = nowT;
      if (Math.max(Math.abs(dx), Math.abs(dy)) > 8) { drag.moved = true; clearTimeout(longPressTimer); longPressTimer = null; }
      const stage = document.getElementById('viewerStage');
      if (stage) {
        const v = S.ui.viewer;
        if (Math.abs(dx) > Math.abs(dy)) {
          const hasNeighbor = (dx < 0 && v.index < v.queue.length - 1) || (dx > 0 && v.index > 0);
          const follow = hasNeighbor ? dx * .86 : dx * .22; // 跟手；到头才阻尼
          stage.style.transform = 'translate3d(' + follow.toFixed(1) + 'px,0,0) scale(' + Math.max(.978, 1 - Math.min(16, Math.abs(follow)) * .00045).toFixed(4) + ')';
        } else {
          stage.style.transform = 'translate3d(0,' + (dy * .55).toFixed(1) + 'px,0) scale(' + Math.max(.972, 1 - Math.min(14, Math.abs(dy)) * .0006).toFixed(4) + ')';
        }
      }
      return;
    }
  });
  function endPointer(e) {
    if (itemPress && itemPress.pointerId === e.pointerId) { clearTimeout(itemPressTimer); itemPressTimer = 0; itemPress = null; }
    if (handleDrag && handleDrag.id === e.pointerId) {
      const h = handleDrag; handleDrag = null;
      if (h.active) {
        const drawer = document.getElementById('drawer');
        const scrim = drawer ? drawer.previousElementSibling : null;
        const dx = e.clientX - h.x0, elapsed = Math.max(1, performance.now() - h.startT);
        const fastLeft = h.vx < -.45 && dx <= -24;
        const farLeft = dx <= -Math.min(72, h.width * .28);
        const shouldClose = e.type !== 'pointercancel' && (fastLeft || farLeft);
        if (drawer) {
          if (shouldClose) {
            drawer.style.setProperty('--drawer-dx', Math.max(-h.width, Math.min(0, dx)).toFixed(1) + 'px');
            syncDrawerDom(false);
          } else {
            // 未达关闭阈值：带缓动回弹到完全打开，不触发底下按钮的点击。
            drawer.style.transition = 'transform .27s cubic-bezier(.16,1,.3,1)';
            drawer.style.transform = 'translate3d(0,0,0)';
            if (scrim && scrim.classList.contains('drawer-scrim')) { scrim.style.transition = 'opacity .2s ease'; scrim.style.opacity = ''; }
            setTimeout(() => {
              if (!drawer.isConnected || !S.ui.drawer) return;
              drawer.style.transition = ''; drawer.style.transform = ''; drawer.style.animation = ''; drawer.style.willChange = '';
              if (scrim && scrim.classList.contains('drawer-scrim')) scrim.style.transition = '';
            }, 300);
          }
        }
        setTimeout(() => { suppressClick = false; }, 360);
      }
      return;
    }
    if (viewerPointers.has(e.pointerId)) {
      viewerPointers.delete(e.pointerId);
      if (viewerPointers.size < 2) viewerPinch = null;
      if (drag && drag.id === e.pointerId) {
        if (drag.mode === 'pan') {
          drag = null;
          if (viewerPointers.size === 0) applyViewerZoom(true);
          return;
        }
        // mode === 'swipe'：继续交给下方原有的横向/纵向手势判定。
      } else {
        if (viewerPointers.size === 0) {
          const v = S.ui.viewer;
          if (vZoom() < 1.08) { v.zoom = 1; v.panX = 0; v.panY = 0; }
          applyViewerZoom(true);
        }
        clearTimeout(longPressTimer); longPressTimer = null;
        return;
      }
    }
    if (panelDrag && panelDrag.id === e.pointerId) {
      const pd = panelDrag; panelDrag = null;
      const pull = pd.pulling ? e.clientY - pd.pullBase : 0;
      if (pull > 34) {
        // 下滑关闭：面板顺着手指滑出，同时照片平滑回到全屏，再落地状态。
        const root = document.getElementById('viewerView');
        commitNoteDraft();
        const ae = document.activeElement; if (ae && typeof ae.blur === 'function') ae.blur();
        // 拖拽关闭：父层从手指当前位置继续滑出；专用类禁用子面板的 CSS 关闭动画，避免两套动画互相抢 transform。
        if (root) root.classList.add('panel-closing', 'panel-dragging-close');
        pd.node.style.transition = 'transform .22s cubic-bezier(.32,.72,.24,1),opacity .2s ease';
        pd.node.style.transform = 'translate3d(0,106%,0)'; pd.node.style.opacity = '.12';
        suppressClick = true; setTimeout(() => { suppressClick = false; }, 340);
        setTimeout(() => { finishCloseSheet(); }, 230);
      } else if (pd.pulling) {
        pd.node.style.transition = 'transform .3s cubic-bezier(.16,1,.3,1)';
        pd.node.style.transform = '';
        setTimeout(() => { if (pd.node.isConnected) pd.node.style.transition = ''; }, 310);
      }
      return;
    }
    if (sourceDrag && sourceDrag.id === e.pointerId) {
      const sd = sourceDrag; sourceDrag = null; sd.node.classList.remove('dragging');
      if (sd.moved) { suppressClick = true; setTimeout(() => { suppressClick = false; }, 360); }
      return;
    }
    if (libPointers.has(e.pointerId)) libPointers.delete(e.pointerId);
    if (libPointers.size < 2) { pinchArmed = false; pinchStart = 0; }
    if (drag && drag.id === e.pointerId) {
      clearTimeout(longPressTimer); longPressTimer = null;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y, dt = Math.max(1, performance.now() - drag.t);
      const vx = drag.vx, vy = drag.vy;
      drag = null; const stage = document.getElementById('viewerStage');
      if (stage) { stage.style.transition = 'transform .24s cubic-bezier(.2,.8,.2,1)'; stage.style.transform = ''; }
      const fastX = Math.abs(vx) > .42 && Math.abs(dx) > 18;
      const swipeX = (Math.abs(dx) > 38 || fastX) && Math.abs(dx) > Math.abs(dy) * 1.08;
      if (swipeX) {
        navigateViewer(dx < 0 ? 1 : -1); return;
      }
      const fastY = Math.abs(vy) > .42 && Math.abs(dy) > 18;
      const needY = e.pointerType === 'mouse' ? 46 : 32;
      if ((Math.abs(dy) > needY || fastY) && Math.abs(dy) > Math.abs(dx) * 1.08) {
        openSheet(dy < 0 ? 'info' : 'note'); return;
      }
      return;
    }
    if (libSwipe && libSwipe.id === e.pointerId) {
      const dx = e.clientX - libSwipe.x, dy = e.clientY - libSwipe.y; libSwipe = null;
      if (dx > 58 && Math.abs(dx) > Math.abs(dy) * 1.4) { suppressClick = true; setTimeout(() => { suppressClick = false; }, 360); syncDrawerDom(true); }
      return;
    }
  }
  $app.addEventListener('pointerup', endPointer);
  $app.addEventListener('pointercancel', endPointer);
  $app.addEventListener('scroll', (e) => { if (e.target && e.target.classList && e.target.classList.contains('info-sheet')) syncPanelScrollbar(); }, true);
  $app.addEventListener('wheel', (e) => { if (S.ui.tab === 'library' && e.ctrlKey) { e.preventDefault(); setLibraryZoom(S.ui.zoom + (e.deltaY < 0 ? -1 : 1), { x: e.clientX, y: e.clientY }); } }, { passive: false });
  $app.addEventListener('error', (e) => {
    if (!e.target || e.target.tagName !== 'IMG') return;
    const fb = e.target.dataset && e.target.dataset.fallback;
    if (fb && !e.target.dataset.fallbackTried && fb !== e.target.getAttribute('src')) { e.target.dataset.fallbackTried = '1'; e.target.src = fb; return; }
    e.target.classList.add('broken');
  }, true);

  /* ───────── 输入与点击 ───────── */
  $app.addEventListener('compositionstart', (e) => {
    if (e.target.id === 'libSearch') libComposing = true;
    else if (e.target.id === 'noteText') noteComposing = true;
  });
  $app.addEventListener('compositionend', (e) => {
    if (e.target.id === 'libSearch') { libComposing = false; applyLibrarySearch(e.target.value); return; }
    if (e.target.id === 'noteText') {
      noteComposing = false;
      S.ui.viewer.noteDraft = e.target.value;
      const c = document.getElementById('noteCount'); if (c) c.textContent = e.target.value.length + ' / 300';
      scheduleNoteAutosave();
    }
  });
  $app.addEventListener('focusout', (e) => {
    if (!e.target || e.target.id !== 'libSearch') return;
    setTimeout(() => {
      const ae = document.activeElement;
      if (libRenderPending && !libComposing && !(ae && ae.id === 'libSearch' && $app.contains(ae))) renderApp(true);
    }, 0);
  });
  $app.addEventListener('input', (e) => {
    const t = e.target;
    if (t.id === 'libSearch') {
      S.ui.libQuery = t.value;
      if (e.isComposing) { libComposing = true; return; }
      if (libComposing) return;
      applyLibrarySearch(t.value);
      return;
    }
    if (t.id === 'customSourceName' && S.ui.customSourceDraft) { S.ui.customSourceDraft.name = t.value; return; }
    if (t.id === 'customSourceUrl' && S.ui.customSourceDraft) { S.ui.customSourceDraft.url = t.value; return; }
    if (t.id === 'recQuery') { S.ui.discover.query = t.value; return; }
    if (t.id === 'noteText') {
      S.ui.viewer.noteDraft = t.value;
      const c = document.getElementById('noteCount'); if (c) c.textContent = t.value.length + ' / 300';
      if (!noteComposing && !e.isComposing) scheduleNoteAutosave();
      return;
    }
    if (t.id === 'groupNameInput') { if (S.ui.groupDialog) S.ui.groupDialog.name = t.value; return; }
    if (t.id === 'opacityRange' || t.id === 'highlightRange') {
      const d = S.ui.appearanceDraft; if (!d) return;
      if (t.id === 'opacityRange') { d.opacity = Math.min(100, Math.max(15, +t.value)); const o = document.getElementById('opacityOut'); if (o) o.textContent = d.opacity + '%'; }
      else { d.highlight = Math.min(100, Math.max(0, +t.value)); const o = document.getElementById('highlightOut'); if (o) o.textContent = d.highlight + '%'; }
      applyTheme();
    }
  });
  $app.addEventListener('submit', (e) => {
    if (e.target.id === 'customSourceForm') { e.preventDefault(); addCustomSourceFromDraft(); return; }
    if (e.target.id === 'recForm') {
      e.preventDefault(); const inp = document.getElementById('recQuery'); if (inp) S.ui.discover.query = inp.value.trim();
      const d = S.ui.discover;
      if (!allSources().some((s) => (S.settings.enabledSources || []).includes(s.id))) { toast('还没有开启任何联网图源，请到侧栏主页 → 图源里开启'); return; }
      d.turn = 0; loadDiscover();
    }
  });
  $file.addEventListener('change', () => { importFiles($file.files); });

  $app.addEventListener('click', async (e) => {
    if (suppressClick) { suppressClick = false; return; }
    const histTab = e.target.closest('.hist-tab[data-hist-channel]');
    if (histTab) { histMode = histTab.dataset.histChannel; if (histData) renderHistogramPlot(); return; }
    const tile = e.target.closest('[data-open]');
    if (tile) {
      const from = tile.dataset.openFrom || (S.ui.tab === 'discover' ? 'discover' : 'library');
      if (S.ui.select.active && S.ui.select.source === from) toggleSelect(tile.dataset.open);
      else openFrom(tile.dataset.open, from);
      return;
    }
    const tabBtn = e.target.closest('[data-tab]'); if (tabBtn) { switchTab(tabBtn.dataset.tab); return; }
    const homeTabBtn = e.target.closest('[data-home-tab]'); if (homeTabBtn && S.ui.appearanceDraft) { S.ui.homeTab = homeTabBtn.dataset.homeTab; renderApp(); return; }
    const filterBtn = e.target.closest('[data-filter]'); if (filterBtn) {
      S.ui.filter = filterBtn.dataset.filter; S.ui.drawer = false;
      if (S.ui.tab !== 'library') switchTab('library'); else renderApp();
      return;
    }
    const renameBtn = e.target.closest('[data-group-rename]'); if (renameBtn) { openGroupDialog('rename', renameBtn.dataset.groupRename); return; }
    const deleteBtn = e.target.closest('[data-group-delete]'); if (deleteBtn) { openGroupDialog('delete', deleteBtn.dataset.groupDelete); return; }
    const toneBtn = e.target.closest('.tone-card[data-tone]'); if (toneBtn && S.ui.appearanceDraft) { S.ui.appearanceDraft.tone = toneBtn.dataset.tone; syncAppearanceDom(); return; }
    const act = e.target.closest('[data-action]'); if (!act) return;
    const a = act.dataset.action;
    switch (a) {
      case 'closeDrawer': syncDrawerDom(false); break;
      case 'import': pickFiles(); break;
      case 'openAppearance': openAppearance(); break;
      case 'openSources': openAppearance('sources'); break;
      case 'closeAppearance': closeAppearance(); break;
      case 'applyAppearance': applyAppearance(); break;
      case 'showCustomSourceForm': if (S.ui.appearanceDraft) { S.ui.customSourceDraft = { name: '', url: '' }; renderApp(); { const el = document.getElementById('customSourceName'); if (el) el.focus({ preventScroll: true }); } } break;
      case 'cancelCustomSource': S.ui.customSourceDraft = null; renderApp(); break;
      case 'removeCustomSource': removeCustomSourceFromDraft(act.dataset.sourceId); break;
      case 'toggleDynamic': if (S.ui.appearanceDraft) { S.ui.appearanceDraft.dynamic = !S.ui.appearanceDraft.dynamic; syncAppearanceDom(); } break;
      case 'toggleSourceSetting': if (S.ui.appearanceDraft) {
        const sid = act.dataset.sourceId; const cur = S.ui.appearanceDraft.enabledSources || []; const next = cur.includes(sid) ? cur.filter((x) => x !== sid) : cur.concat(sid); S.ui.appearanceDraft.enabledSources = next;
        act.classList.toggle('active', next.includes(sid)); act.setAttribute('aria-pressed', String(next.includes(sid))); const sw = act.querySelector('.switch'); if (sw) sw.classList.toggle('on', next.includes(sid));
      } break;
      case 'clearLibSearch': { const el = document.getElementById('libSearch'); if (el) el.value = ''; applyLibrarySearch(''); if (el) el.focus(); } break;
      case 'viewerBack': goBack(); break;
      case 'toggleFav': await toggleFav(); break;
      case 'viewerTrash': await viewerTrash(); break;
      case 'viewerPlus': await openClassify(); break;
      case 'closeSheet': closeSheet(); break;
      case 'editNote': openNoteEdit(); break;
      case 'cancelEdit': S.ui.viewer.noteEditing = false; S.ui.viewer.noteDraft = ''; renderApp(); break;
      case 'saveNote': await saveNote(); break;
      case 'cancelDelete': case 'cancelBatchDelete': closeModal(); break;
      case 'confirmDelete': await confirmDelete(); break;
      case 'confirmBatchDelete': await confirmBatchDelete(); break;
      case 'undoDelete': await undoDelete(); break;
      case 'recRefresh': refreshDiscover(); break;
      case 'recClearQuery': loadDiscover({ clearQuery: true }); break;
      case 'toggleClassifyGroup': if (S.ui.classify) { const gid = act.dataset.gid; const cur = S.ui.classify.selected || []; S.ui.classify.selected = cur.includes(gid) ? cur.filter((x) => x !== gid) : cur.concat([gid]); const on = S.ui.classify.selected.includes(gid); act.classList.toggle('active', on); act.setAttribute('aria-pressed', String(on)); const box = act.querySelector('.pick-box'); if (box) box.innerHTML = on ? icon('check') : ''; } break;
      case 'cancelClassify': closeClassify(); break;
      case 'confirmClassify': await confirmClassify(); break;
      case 'trashDeletePhoto': await trashDeletePhoto(); break;
      case 'trashRemoveGroups': await trashRemoveGroups(); break;
      case 'toggleRemoveGroup': if (S.ui.modal && S.ui.modal.type === 'removeGroups') { const gid = act.dataset.gid; const cur = S.ui.modal.selected || []; S.ui.modal.selected = cur.includes(gid) ? cur.filter((x) => x !== gid) : cur.concat([gid]); const on = S.ui.modal.selected.includes(gid); act.classList.toggle('active', on); act.setAttribute('aria-pressed', String(on)); const box = act.querySelector('.pick-box'); if (box) box.innerHTML = on ? icon('check') : ''; const btn = $app.querySelector('[data-action="confirmRemoveGroups"]'); if (btn) { btn.disabled = !S.ui.modal.selected.length; const label = btn.querySelector('.btn-label'); if (label) label.textContent = '移除所选' + (S.ui.modal.selected.length ? ' · ' + S.ui.modal.selected.length : ''); } } break;
      case 'confirmRemoveGroups': await confirmRemoveGroups(false); break;
      case 'removeAllGroups': await confirmRemoveGroups(true); break;
      case 'cancelRemoveGroups': closeModal(); break;
      case 'groupNew': openGroupDialog('new'); break;
      case 'groupDialogCancel': closeGroupDialog(); break;
      case 'groupDialogConfirm': await confirmGroupDialog(); break;
      case 'selectCancel': clearSelection(); break;
      case 'selectAll': selectAllCurrent(); break;
      case 'batchAddGroups': openBatch('add'); break;
      case 'batchRemoveGroups': openBatch('remove'); break;
      case 'batchDeletePhotos': if (S.ui.select.active && S.ui.select.ids.length) { S.ui.modal = { type: 'batchDelete', ids: S.ui.select.ids.slice() }; renderApp(); } break;
      case 'batchSaveLocal': await saveSelectionToLocal(); break;
      case 'batchRecAdd': openBatch('addRec'); break;
      case 'batchPickGroup': batchPickGroup(act.dataset.gid); break;
      case 'confirmBatchGroups': await confirmBatchGroups(false); break;
      case 'batchRemoveAll': await confirmBatchGroups(true); break;
      case 'closeBatch': closeBatch(); break;
      default: break;
    }
  });

  // 安卓返回键/全面屏侧滑返回：只关闭当前一层的取消或返回。返回 true 表示网页已消费，原生层不再累计退出手势。
  window.XianyingBack = function () {
    // 调色页：先消费页内的临时层（全部片库弹层 / 对比原图 / 收起的面板）；都没有时与其他主界面一致，交还给系统
    if (S.ui.tab === 'tinge') return !!(window.Tinge && typeof window.Tinge.back === 'function' && window.Tinge.back());
    if (document.querySelector('#drawer.is-closing')) return true;
    if (S.ui.customSourceDraft) { S.ui.customSourceDraft = null; renderApp(); return true; }
    if (S.ui.groupDialog) { closeGroupDialog(); return true; }
    if (S.ui.appearanceDraft) { closeAppearance(); return true; }
    if (S.ui.classify) { closeClassify(); return true; }
    if (S.ui.modal) { closeModal(); return true; }
    if (S.ui.batch) { closeBatch(); return true; }
    if (S.ui.tab === 'viewer' && S.ui.viewer.sheet) { closeSheet(); return true; }
    if (S.ui.drawer) { syncDrawerDom(false); return true; }
    if (S.ui.select.active) { clearSelection(); return true; }
    if (S.ui.tab === 'viewer') { goBack(); return true; }
    return false;
  };

  window.addEventListener('keydown', (e) => {
    if (S.ui.tab === 'tinge') return; // 调色页的键盘（Esc 收层）由调色层自己处理
    const tag = (e.target && e.target.tagName) || '';
    if (/^(INPUT|TEXTAREA)$/.test(tag)) {
      if (e.key === 'Escape') { e.preventDefault(); if (S.ui.customSourceDraft) { S.ui.customSourceDraft = null; renderApp(); } else if (S.ui.groupDialog) closeGroupDialog(); else if (S.ui.appearanceDraft) closeAppearance(); else if (S.ui.classify) closeClassify(); else if (S.ui.modal) closeModal(); else if (S.ui.drawer) syncDrawerDom(false); else if (S.ui.tab === 'viewer' && S.ui.viewer.sheet) closeSheet(); }
      return;
    }
    if (e.key === 'Escape') {
      if (S.ui.customSourceDraft) { S.ui.customSourceDraft = null; renderApp(); } else if (S.ui.groupDialog) closeGroupDialog(); else if (S.ui.appearanceDraft) closeAppearance(); else if (S.ui.classify) closeClassify(); else if (S.ui.modal) closeModal(); else if (S.ui.drawer) syncDrawerDom(false); else if (S.ui.tab === 'viewer' && S.ui.viewer.sheet) closeSheet(); else if (S.ui.tab === 'viewer') goBack();
      return;
    }
    if (S.ui.tab === 'viewer' && !S.ui.appearanceDraft && !S.ui.classify && !S.ui.modal && !S.ui.groupDialog && !S.ui.viewer.sheet) {
      if (e.key === 'ArrowRight') { e.preventDefault(); navigateViewer(1); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); navigateViewer(-1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); openSheet('info'); }
      else if (e.key === 'ArrowDown') { e.preventDefault(); openSheet('note'); }
      else if (e.key === 'c' || e.key === 'C') { e.preventDefault(); openClassify(); }
    }
  });
  window.addEventListener('pagehide', () => { if (noteDirty) commitNoteDraft(); });
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden' && noteDirty) commitNoteDraft(); });

  /* ───────── 启动 ───────── */
  window.addEventListener('resize', syncOrientationLayout);
  window.addEventListener('orientationchange', () => setTimeout(syncOrientationLayout, 120));
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) return;
    galleryStatusCache.clear();
    if (S.ui.select.active && S.ui.select.source === 'library') scheduleGalleryProbe();
  });

  async function init() {
    S.settings = Store.getSettings();
    autoZoomBase = autoLibraryZoom();
    S.ui.zoom = autoZoomBase;
    try {
      const loaded = await Store.init(XY.DEMO_LIBRARY);
      // v0.9：清掉旧版「精选」演示推荐，以及曾经从演示推荐导入本机的测试副本。
      const legacyDemoIds = new Set(loaded.filter((it) => it.origin === 'online' && it.demo === true).map((it) => it.id));
      for (const id of legacyDemoIds) { try { await Store.remove(id); } catch (_) { /* noop */ } }
      const ordered = loaded.filter((it) => !legacyDemoIds.has(it.id)).sort((a, b) => new Date(a.addedAt || 0) - new Date(b.addedAt || 0));
      let changed = false; let maxOrder = 0;
      ordered.forEach((it, i) => { if (!Number.isFinite(it.order)) { it.order = i; changed = true; } else maxOrder = Math.max(maxOrder, it.order); });
      // 新导入的图片保留自己的顺序，种子数据缺失 order 时补上。
      S.items = new Map(ordered.map((it) => { if (it.order > maxOrder) maxOrder = it.order; return [it.id, it]; }));
      S.nextOrder = maxOrder;
      if (changed) for (const it of ordered) { if (it.demo && it.order <= ordered.length) await Store.put(it); }
      // v0.5 → v0.6 迁移：旧片库没有 groups 时补上；移除已不存在的分组 id。
      const validGroups = new Set((S.settings.groups || []).map((g) => g.id));
      const defaults = new Map(XY.DEMO_LIBRARY.map((it) => [it.id, it.groups || []]));
      for (const it of S.items.values()) {
        let touched = false;
        if (!Array.isArray(it.groups)) { it.groups = (defaults.get(it.id) || []).slice(); touched = true; }
        else { const next = it.groups.filter((gid) => validGroups.has(gid)); if (next.length !== it.groups.length) { it.groups = next; touched = true; } }
        if (touched) await Store.put(it);
      }
      if (S.ui.filter.startsWith('group:') && !validGroups.has(S.ui.filter.slice(6))) S.ui.filter = 'all';
      const d = S.ui.discover;
      d.query = ''; d.results = []; d.loaded = false; d.error = ''; d.loading = false; d.message = ''; d.via = ''; d.turn = 0; d.page = 1; d.used = []; d.failed = [];
      renderApp();
      appReady = true;
      sharedImportRequested = false;
      setTimeout(drainAndroidIncoming, 0);
      setTimeout(async () => { enhanceMissingMedia(); await migrateLegacyLibraryMedia(); }, 650);
    } catch (err) {
      console.error('Photo 启动失败', err);
      $app.innerHTML = '<div class="viewer-empty" style="position:absolute;inset:0"><div class="empty-orb">' + icon('info') + '</div><strong>本机片库没有打开</strong><p>' + esc(err && err.message ? err.message : '未知错误') + '<br>请刷新页面再试，或检查浏览器是否禁用了本机存储。</p></div>';
    }
    if ('serviceWorker' in navigator && /^https?:$/.test(location.protocol)) {
    window.addEventListener('load', () => navigator.serviceWorker.register('./sw.js?v=0.20.0').catch(() => { /* 本地开发可无 SW */ }));
    }
  }
  init();
})();
