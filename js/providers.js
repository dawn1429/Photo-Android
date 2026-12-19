/* Photo v0.10.5 · 推荐检索适配层（由本地 server.py 的 /api/search 与 /api/image 提供）。
   - 导入：下载原图 Blob 立即返回，缩略图/显示图由页面后台队列生成
   - 抽片预览：下载当前与相邻推荐图并压到最长边 2560px，供邻图预加载缓存使用 */
(function () {
  'use strict';
  const XY = window.XY;

  async function search(sourceId, query, signal, page, custom) {
    let url = 'api/search?source=' + encodeURIComponent(sourceId) + '&q=' + encodeURIComponent(query || '') + '&page=' + Math.max(1, parseInt(page, 10) || 1);
    if (sourceId === 'custom' && custom && custom.url) {
      url += '&url=' + encodeURIComponent(custom.url) + '&name=' + encodeURIComponent(custom.name || '自定义图源');
    }
    let r;
    try { r = await fetch(url, { signal, cache: 'no-store', headers: { 'Accept': 'application/json' } }); }
    catch (err) { if (err && err.name === 'AbortError') throw err; throw new Error('连不上本地检索服务，请用 python server.py 启动'); }
    let data = null;
    try { data = await r.json(); } catch (_) { /* 静态服务器可能返回 HTML 404 */ }
    if (!data) throw new Error('本地检索接口不可用：请用 python server.py 启动应用，而不是普通静态服务器');
    if (!r.ok || !data.ok) throw new Error((data && data.error) || ('HTTP ' + r.status));
    return { items: Array.isArray(data.items) ? data.items : [], via: data.via || 'index', message: data.message || '', query: data.query || query || '' };
  }

  /* 把一张在线推荐图经本地图片代理下载为 Blob。 */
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
    const abortedError = () => { const err = new Error('已取消'); err.name = 'AbortError'; return err; };
    if (externalSignal && externalSignal.aborted) throw abortedError();
    let lastError = null, lastTimedOut = false;
    // v0.10.9：每个候选地址独立超时。原图 CDN 卡住/代理上游重试过慢时中止这一条并继续尝试缩略图备用地址，不再一次超时拖垮整次导入。
    for (let i = 0; i < candidates.length; i++) {
      if (externalSignal && externalSignal.aborted) throw abortedError();
      const controller = new AbortController();
      const onAbort = () => { try { controller.abort(); } catch (_) { /* noop */ } };
      if (externalSignal) externalSignal.addEventListener('abort', onAbort, { once: true });
      let timedOut = false;
      const timer = setTimeout(() => { timedOut = true; onAbort(); }, 32000);
      try {
        return await downloadIntoLibrary(candidates[i], controller.signal);
      } catch (err) {
        lastError = timedOut ? new Error('下载超时') : err; lastTimedOut = timedOut;
        if (externalSignal && externalSignal.aborted) throw abortedError();
        // 非超时的 4xx/非图片响应也继续尝试下一候选；没有下一候选时循环结束抛出最后错误。
      } finally {
        clearTimeout(timer);
        if (externalSignal) { try { externalSignal.removeEventListener('abort', onAbort); } catch (_) { /* noop */ } }
      }
    }
    if (lastTimedOut) throw new Error('下载超时，请检查网络/VPN后重试');
    throw lastError || new Error('图片下载失败');
  }

  function downloadBestBlob(item, externalSignal) {
    if (!item) return Promise.reject(new Error('作品不存在'));
    if (externalSignal) return doDownloadBestBlob(item, externalSignal);
    const key = String(item.id || '') + '|' + String(item.fullImage || '') + '|' + String(item.image || '');
    const old = rawInflight.get(key);
    if (old) return old;
    const job = doDownloadBestBlob(item, null);
    rawInflight.set(key, job);
    job.finally(() => { if (rawInflight.get(key) === job) rawInflight.delete(key); }).catch(() => { /* 调用方处理错误 */ });
    return job;
  }

  /** 收藏/批注导入：只下载原图 Blob 并立即挂载，不等待缩略图/显示图生成。 */
  async function materialize(item) {
    if (!item) throw new Error('作品不存在');
    if (!window.XY.Media) throw new Error('图片存储组件未加载，请刷新页面重试');
    if (window.XY.Media.hasLocal(item)) return item;
    const blob = await downloadBestBlob(item);
    const prepared = window.XY.Media.attachBlob(item, blob);
    prepared.downloadedAt = new Date().toISOString();
    return prepared;
  }

  /** 推荐抽片邻图预加载：下载并生成不超过 2560px 的显示 Blob，适合缓存多张而不爆内存。 */
  async function previewDisplayBlob(item, signal) {
    if (!item) return null;
    if (window.XY.Media && window.XY.Media.hasLocal(item)) {
      if (item.displayBlob instanceof Blob) return item.displayBlob;
      if (item.imageBlob instanceof Blob) return item.imageBlob;
      return null;
    }
    const blob = await downloadBestBlob(item, signal);
    return window.XY.Media.optimizeForPreview(blob);
  }

  XY.Providers = { search, materialize, previewDisplayBlob, downloadBestBlob };
})();
