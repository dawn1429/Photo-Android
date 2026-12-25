/* Photo v0.19.0 · 推荐检索适配层
   - Android：完全使用手机自己的网络。原生异步 HTTP 文本桥访问公开图库 API / 图片索引 / 自定义网页；图片走原生直连 /api/image。
   - 浏览器开发模式：仍可使用 server.py 的 /api/search 与 /api/image（不影响 APK 独立运行）。
   - 导入：下载原图 Blob 立即返回，缩略图/显示图由页面后台队列生成；抽片预览缓存最长边 2560px。 */
(function () {
  'use strict';
  const XY = window.XY;
  const SOURCE_NAMES = { openverse: 'Openverse', wikimedia: 'Wikimedia', unsplash: 'Unsplash', pexels: 'Pexels', pixabay: 'Pixabay', flickr: 'Flickr', instagram: 'Instagram', x: 'X', behance: 'Behance', '500px': '500px', photohito: 'PHOTOHITO', ganref: 'GANREF' };
  const DIRECT_SOURCES = new Set(['openverse', 'wikimedia', 'unsplash', 'flickr']);
  const BROWSE_TOPICS = {
    unsplash: ['city life photography', 'photojournalism', 'city lights photography', 'coffee photography'],
    pexels: ['fine art photography', 'architecture photography', 'cherry blossom photography', 'forest photography'],
    pixabay: ['vintage photography', 'ocean photography', 'street photography', 'wildlife photography'],
    flickr: ['architecture photography', 'fine art photography', 'cherry blossom photography', 'vintage photography'],
    openverse: ['vintage photography', 'photojournalism', 'architecture photography', 'fine art photography'],
    wikimedia: ['national parks', 'wildlife photography', 'landscapes', 'featured pictures'],
    instagram: ['coffee photography', 'cherry blossom photography', 'city life photography', 'street style photography'],
    x: ['landscape photography', 'japanese landscape photography', 'city lights photography', 'fine art photography'],
    behance: ['editorial photography', 'minimal photography', 'fashion photography', 'cherry blossom photography'],
    '500px': ['wildlife photography', 'night photography', 'ocean photography', 'city life photography'],
    photohito: ['cherry blossom photography', 'coffee photography', 'city life photography', 'japanese landscape photography'],
    ganref: ['japanese landscape photography', 'travel photography', 'city lights photography', 'flower photography'],
  };
  const BROWSE_FALLBACKS = ['city life photography', 'coffee photography', 'cherry blossom photography', 'fine art photography', 'vintage photography', 'forest photography', 'ocean photography', 'photojournalism', 'architecture photography'];
  // 中文摄影意图 → 英文公开索引查询词（与桌面 server.py 的轻量词典一致）。
  const TERMS = {
    '日系': 'japanese', '日系胶片': 'japanese film', '胶片': 'film photography', '雨夜': 'rainy night', '雨': 'rain', '夜晚': 'night', '夜景': 'night city', '街拍': 'street photography', '街头': 'street', '街头光影': 'street light shadow', '光影': 'light and shadow', '逆光': 'backlight', '人像': 'portrait', '肖像': 'portrait', '胶片人像': 'film portrait', '女孩': 'woman', '女人': 'woman', '男孩': 'man', '男士': 'man', '黑白': 'black and white', '建筑': 'architecture', '风光': 'landscape', '风景': 'landscape', '风景人像': 'landscape portrait', '山': 'mountain', '雪山': 'snow mountain', '海': 'ocean', '海边': 'seaside', '森林': 'forest', '雾': 'fog', '猫': 'cat', '狗': 'dog', '动物': 'animal', '旅行': 'travel', '街头摄影': 'street photography', '生活': 'lifestyle', '极简': 'minimalist', '静物': 'still life', '花朵': 'flower', '夜景人像': 'night portrait', '复古': 'vintage', '电影感': 'cinematic', '暖色': 'warm tones', '沙漠': 'desert', '城市': 'city', '倒影': 'reflection', '雨天街景': 'rainy street', '霓虹': 'neon', '京都': 'kyoto', '东京': 'tokyo', '日本': 'japan', '夏天': 'summer', '秋天': 'autumn', '冬天': 'winter', '春天': 'spring', '红色': 'red', '蓝色': 'blue', '绿色': 'green', '黄色': 'yellow', '粉色': 'pink', '紫色': 'purple', '白色': 'white', '黑色': 'black', '连衣裙': 'dress', '裙子': 'skirt', '汽车': 'car', '跑车': 'sports car', '飞机': 'airplane', '火车': 'train', '咖啡': 'coffee', '咖啡厅': 'cafe', '食物': 'food', '美食': 'food', '蛋糕': 'cake', '樱花': 'cherry blossom', '海豚': 'dolphin', '鸟': 'bird', '山脉': 'mountains', '日出': 'sunrise', '日落': 'sunset', '夕阳': 'sunset', '海滩': 'beach', '沙滩': 'beach', '海浪': 'ocean waves', '城市夜景': 'city night view', '星空': 'starry sky', '银河': 'milky way', '月亮': 'moon', '太阳': 'sun', '云': 'clouds', '雨伞': 'umbrella', '街道': 'street', '小巷': 'alley', '建筑摄影': 'architecture photography', '室内': 'interior', '家居': 'home interior', '宠物': 'pet', '小狗': 'puppy', '幼猫': 'kitten', '小猫': 'cat', '孩子': 'child', '情侣': 'couple', '婚礼': 'wedding', '时尚': 'fashion', '运动': 'sports', '篮球': 'basketball', '足球': 'football', '风景照': 'landscape photo', '大自然': 'nature', '花海': 'flower field', '荷花': 'lotus', '古建筑': 'ancient architecture', '寺庙': 'temple', '桥梁': 'bridge', '夜色': 'night view', '清晨': 'morning', '黄昏': 'dusk', '春天花': 'spring flowers', '秋叶': 'autumn leaves', '雪景': 'snow scene', '人物': 'people', '女生': 'girl', '男生': 'boy', '儿童': 'children',
  };
  const TERM_KEYS = Object.keys(TERMS).sort((a, b) => b.length - a.length);
  const STOP = new Set(['photography', 'photo', 'photos', 'image', 'images', 'picture', 'pictures', 'pic', 'pics', 'wallpaper', 'wallpapers', 'free', 'stock', 'hd', '4k', 'high', 'quality', 'background', 'download', 'the', 'and', 'for', 'with', 'from', 'of', 'in', 'on', 'to', 'a', 'an', 'at', 'by']);

  function translate(q) {
    q = String(q || '').trim();
    if (!q) return 'fine art photography';
    let rest = q; const found = [];
    for (const zh of TERM_KEYS) {
      const en = TERMS[zh];
      if (rest.includes(zh)) { if (!found.includes(en)) found.push(en); rest = rest.split(zh).join(' '); }
    }
    rest = rest.replace(/[\u3000-\u303f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af，。！？、；："'（）()【】\[\]·]+/g, ' ').replace(/\s+/g, ' ').trim();
    if (rest) { rest = rest.replace(/[^a-zA-Z0-9 ._\-]/g, ' ').replace(/\s+/g, ' ').trim(); if (rest) found.push(rest); }
    return found.length ? found.join(' ') : q;
  }
  function browseCandidates(sourceId, page) {
    const pool = (BROWSE_TOPICS[sourceId] || ['fine art photography', 'landscape photography', 'street photography', 'portrait photography']).slice();
    const start = (Math.max(1, +page || 1) - 1 + Math.floor(Math.random() * pool.length)) % pool.length;
    const out = pool.slice(start).concat(pool.slice(0, start));
    const off = Math.abs(hashInt(sourceId)) % BROWSE_FALLBACKS.length;
    for (let i = 0; i < BROWSE_FALLBACKS.length; i++) { const q = BROWSE_FALLBACKS[(off + i) % BROWSE_FALLBACKS.length]; if (!out.includes(q)) out.push(q); }
    return out;
  }
  function hashInt(s) { let h = 2166136261 >>> 0; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
  function stableId(sourceId, key) {
    const a = hashInt(key + '|seed-a').toString(16).padStart(8, '0');
    let h = 0x9e3779b9 ^ sourceId.length; for (let i = 0; i < key.length; i++) { h ^= key.charCodeAt(i); h = Math.imul(h, 0x85ebca6b); h ^= h >>> 13; }
    return 'web-' + sourceId + '-' + (a + (h >>> 0).toString(16).padStart(8, '0')).slice(0, 14);
  }
  function decodeHtml(s) {
    return String(s || '').replace(/&quot;/g, '"').replace(/&#0*34;|&#x0*22;/gi, '"').replace(/&#0*39;|&#x0*27;|&apos;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&nbsp;/g, ' ').replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n)).replace(/&#x([0-9a-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16))).replace(/&amp;/g, '&');
  }
  function stripTags(s) { return decodeHtml(String(s || '').replace(/<[^>]*>/g, ' ')).replace(/\s+/g, ' ').trim(); }
  function short(s, n) { s = String(s || '').replace(/\s+/g, ' ').trim(); return s.length <= n ? s : s.slice(0, n - 1) + '…'; }
  function hostOf(u) { try { return new URL(String(u || ''), 'https://local.invalid/').hostname.replace(/^www\./i, ''); } catch (_) { return ''; } }
  function proxyUrl(u) { return '/api/image?url=' + encodeURIComponent(u); }
  function makeItem(sourceId, title, thumb, full, author, sourceUrl, license, description, site, direct, tags, providerName) {
    const name = sourceId === 'custom' ? (providerName || '自定义图源') : (SOURCE_NAMES[sourceId] || sourceId);
    const host = site || hostOf(sourceUrl) || hostOf(full);
    title = short(stripTags(title) || '未命名作品', 42);
    full = String(full || thumb || ''); thumb = String(thumb || full);
    const key = sourceId + '|' + (full || sourceUrl || title);
    return { id: stableId(sourceId, key), title: title, image: proxyUrl(thumb), fullImage: proxyUrl(full), remoteThumb: thumb, remoteFull: full,
      author: String(author || '').trim().slice(0, 60), authorUrl: '', sourceUrl: sourceUrl || '', license: license || '许可见原站',
      description: short(stripTags(description || title), 120), tags: tags || ['联网推荐'], origin: 'online', providerId: sourceId,
      provider: name, originHost: host, direct: !!direct, demo: false, via: direct ? 'platform' : 'index' };
  }

  /* ───────── Android 原生异步 HTTP 文本桥 ───────── */
  const pendingHttp = new Map();
  let httpSeq = 0;
  function nativeHttpReady() { return !!(window.XianyingAndroid && typeof window.XianyingAndroid.httpGetText === 'function'); }
  window.__nativeHttpDone = function (raw) {
    let res; try { res = JSON.parse(raw); } catch (_) { return; }
    const pending = pendingHttp.get(res && res.id); if (!pending) return;
    pendingHttp.delete(res.id);
    if (res.ok) pending.resolve(res); else pending.reject(new Error(res.error || ('HTTP ' + (res.status || '网络错误'))));
  };
  function abortError() { const e = new Error('已取消'); e.name = 'AbortError'; return e; }
  function nativeText(url, opts) {
    opts = opts || {};
    if (!nativeHttpReady()) return Promise.reject(new Error('当前安卓壳不支持端内检索，请升级 Photo'));
    if (opts.signal && opts.signal.aborted) return Promise.reject(abortError());
    return new Promise((resolve, reject) => {
      const id = 'h' + (++httpSeq).toString(36) + Date.now().toString(36) + Math.floor(Math.random() * 1e6).toString(36);
      const timeout = Math.max(3000, Math.min(30000, opts.timeout || 12000));
      let timer = setTimeout(() => { if (pendingHttp.delete(id)) { cleanup(); reject(new Error('请求超时')); } }, timeout + 1600);
      const onAbort = () => { if (pendingHttp.delete(id)) { clearTimeout(timer); cleanup(); reject(abortError()); } };
      const cleanup = () => { if (opts.signal) { try { opts.signal.removeEventListener('abort', onAbort); } catch (_) { /* noop */ } } };
      if (opts.signal) opts.signal.addEventListener('abort', onAbort, { once: true });
      pendingHttp.set(id, { resolve: (r) => { clearTimeout(timer); cleanup(); resolve(r); }, reject: (e) => { clearTimeout(timer); cleanup(); reject(e); } });
      try { window.XianyingAndroid.httpGetText(id, String(url), JSON.stringify(opts.headers || {}), timeout); }
      catch (err) { if (pendingHttp.delete(id)) { clearTimeout(timer); cleanup(); reject(err); } }
    });
  }
  async function nativeJson(url, opts) {
    const r = await nativeText(url, opts); let text = String(r.body || '').replace(/^\uFEFF/, '');
    try { return JSON.parse(text); } catch (_) { throw new Error('返回内容不是有效 JSON'); }
  }

  /* ───────── 公开图库官方/公开接口直连（手机网络） ───────── */
  async function directOpenverse(q, page, signal) {
    const u = 'https://api.openverse.org/v1/images/?' + new URLSearchParams({ q: q, page_size: '18', mature: 'false', page: String(Math.max(1, page || 1)) });
    const data = await nativeJson(u, { signal: signal, timeout: 7000, headers: { Accept: 'application/json' } });
    const out = [];
    for (const r of (data.results || []).slice(0, 18)) {
      const thumb = r.thumbnail || r.url, full = r.url || thumb; if (!thumb || !full) continue;
      const lic = String(r.license || '').toUpperCase(); const ver = r.license_version || '';
      const label = lic ? 'CC ' + lic + (ver ? ' ' + ver : '') : '开放许可 · 见原作';
      out.push(makeItem('openverse', r.title || r.creator || 'Openverse 作品', thumb, full, r.creator || '', r.foreign_landing_url || r.detail_url || '', label, r.title || '', '', true, ['开放许可']));
    }
    return out;
  }
  async function directWikimedia(q, signal) {
    const params = new URLSearchParams({ action: 'query', format: 'json', origin: '*', generator: 'search', gsrnamespace: '6', gsrsearch: q + ' filetype:bitmap', gsrlimit: '24', prop: 'imageinfo', iiprop: 'url|mime|extmetadata', iiurlwidth: '1280' });
    const u = 'https://commons.wikimedia.org/w/api.php?' + params;
    const data = await nativeJson(u, { signal: signal, timeout: 14000, headers: { 'User-Agent': 'XianyingLocalPhotoApp/0.19 (standalone Android photography study)', Accept: 'application/json' } });
    const pages = Object.values((data.query || {}).pages || {}).sort((a, b) => (a.index || 0) - (b.index || 0));
    const out = [];
    for (const p of pages.slice(0, 16)) {
      const info = (p.imageinfo || [])[0]; if (!info) continue;
      const meta = info.extmetadata || {}; const mime = String(info.mime || '').toLowerCase(); let thumb = info.thumburl;
      if (!['image/jpeg', 'image/png', 'image/webp'].includes(mime) || typeof thumb !== 'string' || !thumb.includes('/thumb/')) continue;
      thumb = thumb.split('?')[0].replace('https://thumb.wikimedia.org/', 'https://upload.wikimedia.org/');
      // 卡片封面仅需手机 2x 网格宽度：用 640px 版本，打开抽片仍用 1280px 版本，封面解码位图内存降为约 1/4。
      const cardThumb = thumb.includes('/1280px-') ? thumb.replace('/1280px-', '/640px-') : thumb;
      const title = stripTags((meta.ObjectName || {}).value || p.title || ''); const artist = stripTags((meta.Artist || {}).value || ''); const lic = stripTags((meta.LicenseShortName || {}).value || '自由许可 · 见原作');
      out.push(makeItem('wikimedia', title, cardThumb, thumb, artist, info.descriptionurl || '', lic, stripTags((meta.ImageDescription || {}).value || ''), '', true, ['Wikimedia']));
    }
    return out;
  }
  async function directUnsplash(q, page, signal) {
    const u = 'https://unsplash.com/napi/search/photos?' + new URLSearchParams({ query: q, per_page: '20', page: String(Math.max(1, page || 1)) });
    const data = await nativeJson(u, { signal: signal, timeout: 9000, headers: { Accept: 'application/json', Referer: 'https://unsplash.com/' } });
    const out = [];
    for (const r of (data.results || []).slice(0, 20)) {
      const urls = r.urls || {}, user = r.user || {}; const big = urls.regular || urls.full || urls.small; const thumb = urls.small || big; if (!big || !thumb) continue;
      out.push(makeItem('unsplash', r.alt_description || r.description || ('Photo by ' + (user.name || 'Unsplash')), thumb, big, user.name || '', (r.links || {}).html || ('https://unsplash.com/photos/' + (r.id || '')), 'Unsplash License', r.description || r.alt_description || '', '', true, ['Unsplash']));
    }
    return out;
  }
  async function directFlickr(q, signal) {
    const u = 'https://www.flickr.com/services/feeds/photos_public.gne?' + new URLSearchParams({ tags: q.replace(/\s+/g, ','), tagmode: 'any', format: 'json', nojsoncallback: '1' });
    const data = await nativeJson(u, { signal: signal, timeout: 7000, headers: { Accept: 'application/json' } });
    const out = [];
    for (const it of (data.items || []).slice(0, 20)) {
      const media = (it.media || {}).m || ''; if (!media.startsWith('http')) continue;
      const thumb = media.replace('_m.jpg', '_z.jpg'), full = media.replace('_m.jpg', '_b.jpg');
      const author = String(it.author || '').replace(/^.*?\("(.*)"\)$/, '$1').trim() || 'Flickr 摄影师';
      out.push(makeItem('flickr', it.title || 'Flickr 作品', thumb, full, author, it.link || '', 'Flickr 公开作品 · 许可见原站', it.description || '', '', true, ['Flickr']));
    }
    return out;
  }

  /* ───────── 手机直连公开图片索引兜底：360 图片 / Bing 图片 ───────── */
  async function indexSo(sourceId, q, page, signal) {
    const offset = String(Math.max(0, ((page || 1) - 1) * 30));
    const u = 'https://image.so.com/j?' + new URLSearchParams({ q: q, src: 'srp', stat: '0', sn: offset, pn: offset, rn: '24' });
    const data = await nativeJson(u, { signal: signal, timeout: 10000, headers: { Referer: 'https://image.so.com/i?q=' + encodeURIComponent(q), Accept: 'application/json,text/plain,*/*' } });
    const out = [], seen = new Set();
    for (const r of (data.list || []).slice(0, 32)) {
      let thumb = r.thumb || r.img || '', full = r.img || r.downurl || thumb;
      if (thumb.startsWith('//')) thumb = 'https:' + thumb; if (full.startsWith('//')) full = 'https:' + full;
      if (!/^https?:\/\//i.test(thumb) || !/^https?:\/\//i.test(full) || seen.has(full)) continue;
      seen.add(full); const link = r.link || r.dspurl || full; const host = hostOf(link) || r.site || hostOf(full);
      out.push(makeItem(sourceId, r.title || r.litetitle || '推荐摄影图片', thumb, full, r.site || host || '360图片', link, '公开图片索引 · 许可见原站', r.title || r.litetitle || '', host, false, [host, '360图片']));
      if (out.length >= 18) break;
    }
    return out;
  }
  async function indexBing(sourceId, q, page, signal) {
    const cjk = /[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]/.test(q || '');
    const params = new URLSearchParams({ q: q, first: String(((page || 1) - 1) * 35 + 1), count: '35', mmasync: '1', mkt: cjk ? 'zh-CN' : 'en-US', setlang: cjk ? 'zh-hans' : 'en', cc: cjk ? 'CN' : 'US' });
    const u = 'https://www.bing.com/images/async?' + params;
    const res = await nativeText(u, { signal: signal, timeout: 11000, headers: { Referer: 'https://www.bing.com/images/search?q=' + encodeURIComponent(q), Accept: 'text/html,application/xhtml+xml,*/*;q=0.8' } });
    const text = String(res.body || ''), out = [], seen = new Set();
    const re = /<a[^>]+class="iusc"[^>]+m="([^"]+)"/g; let m;
    while ((m = re.exec(text)) && out.length < 18) {
      let obj; try { obj = JSON.parse(decodeHtml(m[1])); } catch (_) { continue; }
      const murl = obj.murl || ''; let turl = obj.turl || ''; const purl = obj.purl || '', title = obj.t || '';
      if (!/^https?:\/\//i.test(murl) || seen.has(murl)) continue; if (/\.(mp4|webm|gif)(\?|$)/i.test(murl)) continue;
      seen.add(murl);
      if (/^http:\/\//i.test(murl) && /^https:\/\//i.test(purl)) { /* keep original murl; native proxy follows redirects */ }
      const host = hostOf(murl) || hostOf(purl);
      const mm = /^https?:\/\/ts(\d+)\.(?:mm|explicit)\.bing\.net(\/.*)?$/i.exec(turl);
      if (mm) turl = 'https://tse' + mm[1] + '.mm.bing.net' + (mm[2] || '/');
      out.push(makeItem(sourceId, title || host || '推荐作品', turl || murl, murl, '', purl || murl, '许可未核实 · 请查看原站', obj.desc || title || '', host, false, [host]));
    }
    return out;
  }
  function relevantItems(items, query) {
    const q = String(query || '').trim(); if (!q || !items.length) return items;
    const ascii = [], seenA = new Set(); for (const tok of (q.toLowerCase().match(/[a-z0-9]{2,}/g) || [])) { if (STOP.has(tok)) continue; const root = tok.length > 3 && tok.endsWith('s') ? tok.slice(0, -1) : tok; if (!STOP.has(root) && !seenA.has(root)) { seenA.add(root); ascii.push(root); } }
    const cjk = []; for (const run of (q.match(/[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]+/g) || [])) { if (run.length === 1) { if (!cjk.includes(run)) cjk.push(run); } else for (let i = 0; i < run.length - 1; i++) { const bg = run.slice(i, i + 2); if (!cjk.includes(bg)) cjk.push(bg); } }
    if (!ascii.length && !cjk.length) return items;
    const needA = ascii.length ? Math.max(1, Math.ceil(ascii.length * .55)) : 0, needC = cjk.length ? Math.max(1, Math.ceil(cjk.length * .45)) : 0;
    const out = []; for (const it of items) {
      let hay = [it.title, it.description, it.sourceUrl, it.originHost, (it.tags || []).join(' ')].join(' ').toLowerCase(); try { hay = decodeURIComponent(hay); } catch (_) { /* noop */ }
      let ha = 0, hc = 0; for (const tok of ascii) if (new RegExp('(^|[^a-z0-9])' + tok.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(s|es)?([^a-z0-9]|$)').test(hay)) ha++; for (const bg of cjk) if (hay.includes(bg)) hc++;
      if ((!ascii.length || ha >= needA) && (!cjk.length || hc >= needC)) out.push(it);
    }
    return out;
  }
  function mergeUnique(a, b) { const seen = new Set(a.map((x) => x.id)); for (const x of b) if (seen.add(x.id)) a.push(x); return a; }
  async function searchStandalone(sourceId, query, signal, page, custom) {
    page = Math.max(1, parseInt(page, 10) || 1);
    if (sourceId === 'custom') return searchCustom(custom, query, page, signal);
    if (!SOURCE_NAMES[sourceId]) throw new Error('未知来源');
    const name = SOURCE_NAMES[sourceId], original = String(query || '').trim();
    const candidates = original ? [translate(original)] : browseCandidates(sourceId, page);
    let q = candidates[0], direct = [], directError = '';
    try {
      if (sourceId === 'openverse') direct = await directOpenverse(q, page, signal);
      else if (sourceId === 'wikimedia') direct = await directWikimedia(q, signal);
      else if (sourceId === 'unsplash') direct = await directUnsplash(q, page, signal);
      else if (sourceId === 'flickr') direct = await directFlickr(q, signal);
    } catch (err) { if (err && err.name === 'AbortError') throw err; directError = err && err.message ? err.message : '直连失败'; }
    if (direct.length) return { items: direct, via: 'direct', message: '已通过手机网络直连 ' + name + ' 获取。' + (page > 1 ? '（第 ' + page + ' 页）' : ''), query: q };
    const trials = original ? (q.toLowerCase() !== original.toLowerCase() ? [[q, 0], [original, 1]] : [[q, 0]]) : candidates.slice(0, 3).map((c, i) => [c, i]);
    const collected = []; let lastErr = '', usedQ = q;
    for (let idx = 0; idx < trials.length; idx++) {
      if (signal && signal.aborted) throw abortError();
      const qc = trials[idx][0];
      let found = [], errText = '';
      try { found = await indexSo(sourceId, qc, page, signal); } catch (err) { if (err && err.name === 'AbortError') throw err; errText = err.message || '索引失败'; }
      if ((!found.length || found.length < 6) && !(signal && signal.aborted)) {
        try { const bing = await indexBing(sourceId, qc, page, signal); found = mergeUnique(found, bing); } catch (err) { if (err && err.name === 'AbortError') throw err; if (!errText) errText = err.message || '索引失败'; }
      }
      if (original && found.length) { const rel = relevantItems(found, qc); if (rel.length) found = rel; }
      if (found.length) {
        mergeUnique(collected, found); usedQ = qc;
        if (!original || collected.length >= 8 || q.toLowerCase() === original.toLowerCase() || idx === trials.length - 1) break;
      } else lastErr = errText;
    }
    if (collected.length) {
      const note = DIRECT_SOURCES.has(sourceId)
        ? name + ' 直连本次受限，已用手机网络通过公开图片索引取回公开图片；卡片角标显示实际原图站点，点开可核对出处。' + (!original ? ' 本次未填关键词，已随机选用主题：「' + q + '」。' : '')
        : '该来源没有开放匿名直连，已用手机网络通过公开图片索引推荐公开图片；卡片角标显示实际原图站点，点开可核对出处。' + (!original ? ' 本次未填关键词，已随机选用主题：「' + q + '」。' : '');
      return { items: collected.slice(0, 48), via: 'index', message: note, query: usedQ };
    }
    throw new Error('手机网络本次没有取到 ' + name + ' 结果' + (directError ? '（直连：' + short(directError, 40) + '）' : '') + (lastErr ? '（索引：' + short(lastErr, 40) + '）' : '') + '，请检查移动网络/Wi‑Fi 后重试。');
  }

  /* ───────── 自定义公开网页：手机端直接抓取并解析（HTML / JSON / 图片直链） ───────── */
  function usableImageUrl(value, base) {
    let u = decodeHtml(String(value || '').trim()); if (!u || /^(data:|blob:|javascript:|#)/i.test(u)) return '';
    try { u = new URL(u, base).href; } catch (_) { return ''; }
    if (!/^https?:\/\//i.test(u)) return '';
    let path = ''; try { path = decodeURIComponent(new URL(u).pathname).toLowerCase(); } catch (_) { return ''; }
    if (/\.(svg|ico|gif)$/.test(path)) return '';
    if (/(^|[/_.-])(sprite|spacer|blank|pixel|tracking|1x1)([/_.-]|$)/.test(path)) return '';
    try { const x = new URL(u); x.hash = ''; return x.href; } catch (_) { return u; }
  }
  function pickSrcset(v, base) {
    const parts = String(v || '').split(',').map((x) => x.trim()).filter(Boolean); if (!parts.length) return '';
    let best = '', bw = -1; for (const p of parts) { const bits = p.split(/\s+/); const w = bits[1] ? (parseFloat(bits[1]) || 0) * (/x$/i.test(bits[1]) ? 1000 : 1) : 1; if (w >= bw) { bw = w; best = bits[0]; } }
    return usableImageUrl(best, base);
  }
  async function searchCustom(custom, query, page, signal) {
    const template = String(custom && custom.url || '').trim(); if (!/^https?:\/\//i.test(template) || template.length > 2048) throw new Error('请填写有效的图源网址（最多 2048 个字符）');
    const display = short(decodeHtml(custom && custom.name || hostOf(template) || '自定义图源'), 24);
    const hasQuery = template.includes('{query}'), q = String(query || '').trim();
    const url = template.replace(/\{query\}/g, encodeURIComponent(q).replace(/%20/g, '+')).replace(/\{page\}/g, String(Math.max(1, page || 1)));
    let res;
    try { res = await nativeText(url, { signal: signal, timeout: 15000, headers: { Accept: 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8' } }); }
    catch (err) { if (err && err.name === 'AbortError') throw err; throw new Error('手机网络无法打开这个网址，请检查地址是否正确、页面能否公开访问'); }
    const ctype = String(res.contentType || '').toLowerCase(), body = String(res.body || ''), host = hostOf(url), out = [], seen = new Set();
    const add = (u, title, sourceLink, description, rawAlready) => {
      if (!u || seen.has(u) || out.length >= 30) return; seen.add(u);
      let link = sourceLink ? usableLink(sourceLink, url) : url; if (!link) link = url;
      const item = makeItem('custom', stripTags(title) || pageTitle || display + ' 的作品', u, u, '', link, '版权归原作者 · 仅作看图练习', stripTags(description || title) || display + ' 的作品', host, true, [display, host], display);
      item.provider = display; item.providerId = 'custom'; out.push(item);
    };
    const pageTitleMatch = body.match(/<title[^>]*>([\s\S]*?)<\/title>/i); const pageTitle = pageTitleMatch ? stripTags(pageTitleMatch[1]) : '';
    if (ctype.startsWith('image/')) { add(url, hostOf(url) || display, url, display, true); }
    else if (ctype.includes('json') || /^\s*[\[{]/.test(body)) {
      let data; try { data = JSON.parse(body); } catch (_) { throw new Error('这个网址返回的 JSON 无法解析'); }
      const IMG_KEYS = new Set(['image', 'images', 'thumbnail', 'thumb', 'large', 'medium', 'original', 'picture', 'photo', 'contenturl', 'src', 'url']);
      const walk = (obj, key) => {
        if (Array.isArray(obj)) { for (const v of obj) walk(v, key); }
        else if (obj && typeof obj === 'object') { for (const k of Object.keys(obj)) walk(obj[k], k); }
        else if (typeof obj === 'string' && IMG_KEYS.has(String(key || '').toLowerCase())) {
          const u = usableImageUrl(obj, url); if (!u) return; const k = String(key).toLowerCase();
          if ((k === 'url' || k === 'src') && !/\.(jpe?g|png|webp|avif)(\?|$)/i.test(hostPath(u))) return;
          let title = hostPath(u).split('/').pop().replace(/\.[^.]+$/, ''); add(u, title || pageTitle || display, url, display, true);
        }
      };
      walk(data, '');
    } else {
      const baseMatch = body.match(/<base\b[^>]*href\s*=\s*["']([^"']+)["']/i); let base = url;
      if (baseMatch) { try { base = new URL(decodeHtml(baseMatch[1]), url).href; } catch (_) { base = url; } }
      let desc = ''; const md = body.match(/<meta\b[^>]*(?:name|property)\s*=\s*["'](?:og:)?description["'][^>]*content\s*=\s*["']([^"']*)["']/i) || body.match(/<meta\b[^>]*content\s*=\s*["']([^"']*)["'][^>]*(?:name|property)\s*=\s*["'](?:og:)?description["']/i); if (md) desc = decodeHtml(md[1]);
      const og = body.match(/<meta\b[^>]*(?:property|name)\s*=\s*["']og:image["'][^>]*content\s*=\s*["']([^"']+)["']/i) || body.match(/<meta\b[^>]*content\s*=\s*["']([^"']+)["'][^>]*(?:property|name)\s*=\s*["']og:image["']/i);
      if (og) add(usableImageUrl(og[1], base), pageTitle || display, url, desc, true);
      const imgRe = /<img\b[^>]*>/gi; let tag;
      while ((tag = imgRe.exec(body)) && out.length < 30) {
        const attrs = {}; const ar = /([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))/g; let am;
        while ((am = ar.exec(tag[0]))) attrs[am[1].toLowerCase()] = am[2] !== undefined ? am[2] : (am[3] !== undefined ? am[3] : am[4]);
        let candidate = attrs.src || attrs['data-src'] || attrs['data-original'] || attrs['data-lazy-src'] || attrs['data-url'] || '';
        if (attrs.srcset) { const ss = pickSrcset(decodeHtml(attrs.srcset), base); if (ss) candidate = ss; }
        if (!candidate && attrs['data-srcset']) candidate = pickSrcset(decodeHtml(attrs['data-srcset']), base);
        const u = usableImageUrl(candidate, base); if (!u) continue;
        const before = body.slice(Math.max(0, tag.index - 500), tag.index); const am2 = /<a\b[^>]*href\s*=\s*["']([^"']+)["'][^>]*>(?:(?!<\/a>)[\s\S])*$/i.exec(before);
        add(u, attrs.alt || pageTitle || display, am2 ? am2[1] : url, desc, true);
      }
      if (out.length < 30) {
        const loose = decodeHtml(body.replace(/\\\//g, '/')); const re2 = /(?:https?:)?\/\/[^\s"'<>\\]+?\.(?:jpe?g|png|webp|avif)(?:\?[^\s"'<>\\]*)?/gi; let lm;
        while ((lm = re2.exec(loose)) && out.length < 30) { const u = usableImageUrl(lm[0], base); if (u) add(u, pageTitle || display, url, desc, true); }
      }
    }
    if (!out.length) throw new Error('这个页面里没有找到可用图片。它可能需要登录、由脚本动态加载，或图片不是常见的 jpg / png / webp / avif。');
    let note = '从自定义源「' + display + '」的页面读取到 ' + out.length + ' 张图片。';
    if (hasQuery) note += ' 关键词：' + (q || '（未填写）') + '。'; else if (q) note += ' 网址里没有 {query}，本次读取的是固定页面。';
    if (template.includes('{page}') && page > 1) note += ' 第 ' + page + ' 页。';
    return { items: out, via: 'platform', message: note, query: q };
  }
  function hostPath(u) { try { return new URL(u).pathname.toLowerCase(); } catch (_) { return ''; } }
  function usableLink(value, base) { try { const u = new URL(decodeHtml(String(value || '').trim()), base); return /^https?:$/.test(u.protocol) ? u.href : ''; } catch (_) { return ''; } }

  /* ───────── 公共 search：安卓端内直连；浏览器保留 server.py /api/search 兼容 ───────── */
  async function search(sourceId, query, signal, page, custom) {
    if (nativeHttpReady()) return searchStandalone(sourceId, query, signal, page, custom);
    let url = 'api/search?source=' + encodeURIComponent(sourceId) + '&q=' + encodeURIComponent(query || '') + '&page=' + Math.max(1, parseInt(page, 10) || 1);
    if (sourceId === 'custom' && custom && custom.url) url += '&url=' + encodeURIComponent(custom.url) + '&name=' + encodeURIComponent(custom.name || '自定义图源');
    let r;
    try { r = await fetch(url, { signal: signal, cache: 'no-store', headers: { Accept: 'application/json' } }); }
    catch (err) { if (err && err.name === 'AbortError') throw err; throw new Error('浏览器开发模式需运行 python server.py；安卓 APK 内置独立联网检索'); }
    let data = null; try { data = await r.json(); } catch (_) { /* maybe 404 HTML */ }
    if (!data) throw new Error('检索服务不可用：请用 python server.py 启动，或安装安卓 APK 使用独立检索');
    if (!r.ok || !data.ok) throw new Error((data && data.error) || ('HTTP ' + r.status));
    return { items: Array.isArray(data.items) ? data.items : [], via: data.via || 'index', message: data.message || '', query: data.query || query || '' };
  }

  /* 把一张在线推荐图经同源 /api/image 下载为 Blob（浏览器由 server.py 代理，安卓由原生手机直连）。 */
  async function downloadIntoLibrary(url, signal) {
    const r = await fetch(url, { signal, cache: 'no-store' });
    if (!r.ok) throw new Error('图片下载失败 HTTP ' + r.status);
    const ctype = r.headers.get('content-type') || '';
    const blob = await r.blob();
    if (!blob.size) throw new Error('图片为空');
    if (!/^image\//i.test(ctype) && !/^image\//i.test(blob.type || '')) throw new Error('返回内容不是图片');
    return blob;
  }

  // 同一张推荐图可能同时被“抽片预加载”和“收藏/批注自动导入”请求；共用一次原始下载，避免抢占带宽与超时。
  const rawInflight = new Map();
  async function doDownloadBestBlob(item, externalSignal) {
    if (!item) throw new Error('作品不存在');
    const candidates = [...new Set([item.fullImage, item.image].filter(Boolean))];
    if (!candidates.length) throw new Error('没有图片地址');
    const abortErr = () => { const err = new Error('已取消'); err.name = 'AbortError'; return err; };
    if (externalSignal && externalSignal.aborted) throw abortErr();
    let lastError = null, lastTimedOut = false;
    for (let i = 0; i < candidates.length; i++) {
      if (externalSignal && externalSignal.aborted) throw abortErr();
      const controller = new AbortController(); const onAbort = () => { try { controller.abort(); } catch (_) { /* noop */ } };
      if (externalSignal) externalSignal.addEventListener('abort', onAbort, { once: true });
      let timedOut = false; const timer = setTimeout(() => { timedOut = true; onAbort(); }, 32000);
      try { return await downloadIntoLibrary(candidates[i], controller.signal); }
      catch (err) { lastError = timedOut ? new Error('下载超时') : err; lastTimedOut = timedOut; if (externalSignal && externalSignal.aborted) throw abortErr(); }
      finally { clearTimeout(timer); if (externalSignal) { try { externalSignal.removeEventListener('abort', onAbort); } catch (_) { /* noop */ } } }
    }
    if (lastTimedOut) throw new Error('下载超时，请检查网络/VPN后重试');
    throw lastError || new Error('图片下载失败');
  }
  function downloadBestBlob(item, externalSignal) {
    if (!item) return Promise.reject(new Error('作品不存在'));
    if (externalSignal) return doDownloadBestBlob(item, externalSignal);
    const key = String(item.id || '') + '|' + String(item.fullImage || '') + '|' + String(item.image || '');
    const old = rawInflight.get(key); if (old) return old;
    const job = doDownloadBestBlob(item, null); rawInflight.set(key, job);
    job.finally(() => { if (rawInflight.get(key) === job) rawInflight.delete(key); }).catch(() => { /* caller handles */ });
    return job;
  }
  async function materialize(item) {
    if (!item) throw new Error('作品不存在'); if (!window.XY.Media) throw new Error('图片存储组件未加载，请刷新页面重试');
    if (window.XY.Media.hasLocal(item)) return item;
    const blob = await downloadBestBlob(item); const prepared = window.XY.Media.attachBlob(item, blob);
    prepared.downloadedAt = new Date().toISOString(); return prepared;
  }
  async function previewDisplayBlob(item, signal) {
    if (!item) return null;
    if (window.XY.Media && window.XY.Media.hasLocal(item)) { if (item.displayBlob instanceof Blob) return item.displayBlob; if (item.imageBlob instanceof Blob) return item.imageBlob; return null; }
    const blob = await downloadBestBlob(item, signal); return window.XY.Media.optimizeForPreview(blob);
  }
  XY.Providers = { search, materialize, previewDisplayBlob, downloadBestBlob, _standalone: { nativeHttpReady: nativeHttpReady, nativeText: nativeText, translate: translate, searchStandalone: searchStandalone, directOpenverse: directOpenverse, directWikimedia: directWikimedia, indexSo: indexSo, indexBing: indexBing, searchCustom: searchCustom, makeItem: makeItem } };
})();
