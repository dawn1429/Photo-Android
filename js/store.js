/* Photo v0.11.3 · 本机持久化。新图片以 Blob（原图 + 缩略图 + 2560px 显示图）存入 IndexedDB，旧 dataURL 记录原样兼容；
   设置/分组/图源偏好写入 localStorage。 */
(function () {
  'use strict';
  const XY = (window.XY = window.XY || {});
  const DB_NAME = 'xianying-local-v1';
  const STORE = 'items';
  const SETTINGS_KEY = 'xianying.settings.v1';
  const SEEDED_KEY = 'xianying.seeded.v1';
  const LS_FALLBACK = 'xianying.items.fallback.v1';
  let db = null;
  let useFallback = false;

  const req = (r) => new Promise((resolve, reject) => {
    r.onsuccess = () => resolve(r.result);
    r.onerror = () => reject(r.error || new Error('IndexedDB request failed'));
  });
  const done = (tx) => new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error || new Error('IndexedDB transaction failed'));
    tx.onabort = () => reject(tx.error || new Error('IndexedDB transaction aborted'));
  });

  // Blob 记录：库里只存二进制字段；运行时 image/fullImage/thumb 是本次会话创建的 blob: URL，不写入数据库。
  function hydrate(item) {
    if (!item || !(item.imageBlob instanceof Blob)) return item;
    // 旧记录可能是无文件名的 Blob；补成 File 以保留 .dng/.cr2 等扩展名，供 RAW 识别使用。
    if (item.filename && typeof File === 'function' && !(item.imageBlob instanceof File)) {
      try { item.imageBlob = new File([item.imageBlob], item.filename, { type: item.imageBlob.type || '' }); } catch (_) { /* 保留 Blob */ }
    }
    if (!item.image || !String(item.image).startsWith('blob:')) item.image = URL.createObjectURL(item.imageBlob);
    item.fullImage = item.image;
    if (item.thumbBlob instanceof Blob && item.thumbBlob.size) {
      if (!item.thumb || !String(item.thumb).startsWith('blob:')) item.thumb = URL.createObjectURL(item.thumbBlob);
    } else {
      item.thumb = item.image;
    }
    if (item.displayBlob instanceof Blob && item.displayBlob.size) {
      if (!item.display || !String(item.display).startsWith('blob:')) item.display = URL.createObjectURL(item.displayBlob);
    } else {
      delete item.displayBlob;
      item.display = item.fullImage;
    }
    return item;
  }

  function persistable(item) {
    if (!item || !(item.imageBlob instanceof Blob)) return item;
    const copy = Object.assign({}, item);
    delete copy.image;
    delete copy.fullImage;
    delete copy.thumb;
    delete copy.display;
    return copy;
  }

  function blobToDataUrl(blob) {
    return new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(String(r.result));
      r.onerror = () => reject(r.error || new Error('读取本机图片失败'));
      r.readAsDataURL(blob);
    });
  }

  function readFallback() {
    try { return JSON.parse(localStorage.getItem(LS_FALLBACK) || '[]'); } catch (_) { return []; }
  }
  function writeFallback(arr) {
    localStorage.setItem(LS_FALLBACK, JSON.stringify(arr));
  }

  async function init(seed) {
    if (!('indexedDB' in window)) { useFallback = true; }
    else {
      try {
        db = await new Promise((resolve, reject) => {
          const open = indexedDB.open(DB_NAME, 1);
          open.onupgradeneeded = () => {
            if (!open.result.objectStoreNames.contains(STORE)) {
              open.result.createObjectStore(STORE, { keyPath: 'id' });
            }
          };
          open.onsuccess = () => resolve(open.result);
          open.onerror = () => reject(open.error);
          open.onblocked = () => reject(new Error('本机数据库被其他标签页占用'));
        });
      } catch (err) {
        console.warn('[Photo] IndexedDB 不可用，使用降级本机存储：', err);
        useFallback = true;
      }
    }
    let items = await all();
    const seeded = localStorage.getItem(SEEDED_KEY) === '1';
    if (!items.length && !seeded) {
      for (const item of seed) await put(item);
      try { localStorage.setItem(SEEDED_KEY, '1'); } catch (_) { /* 忽略隐私模式限制 */ }
      items = await all();
    }
    return items;
  }

  async function all() {
    if (useFallback) return readFallback();
    const tx = db.transaction(STORE, 'readonly');
    const rows = await req(tx.objectStore(STORE).getAll());
    return rows.map(hydrate);
  }

  async function put(item) {
    if (useFallback) {
      let record = item;
      if (item && item.imageBlob instanceof Blob) {
        record = Object.assign({}, persistable(item));
        record.image = await blobToDataUrl(item.imageBlob);
        record.fullImage = record.image;
        record.thumb = item.thumbBlob instanceof Blob ? await blobToDataUrl(item.thumbBlob) : record.image;
        delete record.imageBlob;
        delete record.thumbBlob;
        delete record.displayBlob;
        item.image = record.image;
        item.fullImage = record.image;
        item.thumb = record.thumb;
        item.display = record.image;
      }
      const arr = readFallback();
      const idx = arr.findIndex((x) => x.id === record.id);
      if (idx >= 0) arr[idx] = record; else arr.push(record);
      writeFallback(arr);
      return item;
    }
    const tx = db.transaction(STORE, 'readwrite');
    tx.objectStore(STORE).put(persistable(item));
    await done(tx);
    return item;
  }

  async function remove(id) {
    if (useFallback) {
      writeFallback(readFallback().filter((x) => x.id !== id));
      return;
    }
    const tx = db.transaction(STORE, 'readwrite');
    tx.objectStore(STORE).delete(id);
    await done(tx);
  }

  function getSettings() {
    const base = JSON.parse(JSON.stringify(XY.DEFAULT_SETTINGS));
    try {
      const raw = JSON.parse(localStorage.getItem(SETTINGS_KEY) || '{}');
      if (!raw || typeof raw !== 'object') return base;
      // v0.11.3：四套固定外观合并为一条连续色相条；旧存档按最接近的旧主题色相迁移一次。
      if (raw.hue !== null && raw.hue !== '' && Number.isFinite(+raw.hue)) base.hue = XY.normalizeHue(raw.hue);
      else if (raw.tone in XY.TONE_HUES) base.hue = XY.TONE_HUES[raw.tone];
      base.tone = 'hue';
      if (Number.isFinite(+raw.opacity)) base.opacity = Math.min(100, Math.max(15, +raw.opacity));
      if (Number.isFinite(+raw.highlight)) base.highlight = Math.min(100, Math.max(0, +raw.highlight));
      base.dynamic = raw.dynamic !== false;
      base.hintSeen = raw.hintSeen === true;
      base.hiddenRecs = Array.isArray(raw.hiddenRecs) ? raw.hiddenRecs.filter((x) => typeof x === 'string' && !x.startsWith('rec-')) : [];
      if (Array.isArray(raw.groups)) {
        const seen = new Set();
        base.groups = raw.groups.map((g) => {
          if (!g || typeof g.id !== 'string' || typeof g.name !== 'string') return null;
          const id = g.id.slice(0, 60); const name = g.name.trim().slice(0, 20);
          if (!id || !name || seen.has(id)) return null;
          seen.add(id); return { id, name };
        }).filter(Boolean);
      }
      if (typeof raw.defaultGroupId === 'string') base.defaultGroupId = raw.defaultGroupId;
      if (!base.groups.some((g) => g.id === base.defaultGroupId)) base.defaultGroupId = base.groups.length ? base.groups[0].id : '';
      // v0.10：自定义图源与内置图源一起保存在本机；只接受干净的 id、名称与 http(s) 网址。
      const customSources = [];
      if (Array.isArray(raw.customSources)) {
        const seen = new Set();
        for (const s of raw.customSources) {
          if (!s || typeof s !== 'object') continue;
          const id = String(s.id || '').slice(0, 60);
          const name = String(s.name || '').trim().slice(0, 24);
          const url = String(s.url || '').trim();
          if (!/^custom-[a-z0-9-]{4,54}$/.test(id) || seen.has(id) || !name || !url || url.length > 2048) continue;
          try {
            const probe = url.replace(/\{query\}/g, 'photo').replace(/\{page\}/g, '1');
            const parsed = new URL(probe);
            if (!/^https?:$/.test(parsed.protocol) || !parsed.hostname) continue;
          } catch (_) { continue; }
          seen.add(id);
          customSources.push({ id, name, url });
          if (customSources.length >= 12) break;
        }
      }
      base.customSources = customSources;
      if (Array.isArray(raw.enabledSources)) {
        const known = new Set(XY.SOURCES.map((s) => s.id).concat(customSources.map((s) => s.id)));
        base.enabledSources = raw.enabledSources.filter((id) => typeof id === 'string' && known.has(id));
      }
      return base;
    } catch (_) { return base; }
  }

  function saveSettings(settings) {
    try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings)); } catch (_) { /* 忽略 */ }
    return settings;
  }

  XY.Store = { init, all, put, remove, getSettings, saveSettings, _fallback: () => useFallback };
})();
