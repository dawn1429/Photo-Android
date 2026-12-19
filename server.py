# -*- coding: utf-8 -*-
"""显影 v0.10 本地服务：静态 PWA + 推荐图源检索 + 自定义网页图源 + 图片下载代理。

用法： python server.py [--port 8765]
这是为本地开发提供的轻量服务，不保存任何用户数据。API 只处理公开网页/公开接口。
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import json
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
HEADERS = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,ja;q=0.7"}
# Wikimedia 的机器人政策要求可识别的客户端标识；不要用手机浏览器 UA 伪装成访客。
WIKIMEDIA_HEADERS = {"User-Agent": "XianyingLocalPhotoApp/0.6 (local photography study; contact: localhost) Python-urllib/3.15"}

SOURCES = {
    "unsplash": ("Unsplash", "https://unsplash.com/s/photos/{}", "Unsplash License"),
    "pexels": ("Pexels", "https://www.pexels.com/search/{}/", "Pexels License"),
    "pixabay": ("Pixabay", "https://pixabay.com/images/search/{}/", "Pixabay Content License"),
    "flickr": ("Flickr", "https://www.flickr.com/search/?text={}", "Flickr 公开作品 · 许可见原站"),
    "openverse": ("Openverse", "https://openverse.org/search/image?q={}", "CC / 公有领域 · 以原作标注为准"),
    "wikimedia": ("Wikimedia Commons", "https://commons.wikimedia.org/w/index.php?search={}", "自由许可 · 以原作标注为准"),
    "instagram": ("Instagram", "https://www.instagram.com/explore/tags/{}/", "原作者授权为准"),
    "x": ("X / Twitter", "https://x.com/search?q={}&f=live", "原作者授权为准"),
    "behance": ("Behance", "https://www.behance.net/search/projects?search={}", "原作者授权为准"),
    "500px": ("500px", "https://500px.com/search?q={}", "原作者授权为准"),
    "photohito": ("PHOTOHITO", "https://photohito.com/photo/search/?q={}", "原作者授权为准"),
    "ganref": ("GANREF", "https://ganref.jp/portraits/search?keyword={}", "原作者授权为准"),
}

# 常见中文摄影检索词 → 英文（让开放索引的结果更贴近意图）
TERMS = {
    "日系": "japanese", "日系胶片": "japanese film", "胶片": "film photography", "雨夜": "rainy night",
    "雨": "rain", "夜晚": "night", "夜景": "night city", "街拍": "street photography", "街头": "street",
    "街头光影": "street light shadow", "光影": "light and shadow", "逆光": "backlight", "人像": "portrait",
    "肖像": "portrait", "胶片人像": "film portrait", "女孩": "woman", "女人": "woman", "男孩": "man",
    "男士": "man", "黑白": "black and white", "建筑": "architecture", "风光": "landscape", "风景": "landscape",
    "风景人像": "landscape portrait", "山": "mountain", "雪山": "snow mountain", "海": "ocean", "海边": "seaside",
    "森林": "forest", "雾": "fog", "猫": "cat", "狗": "dog", "动物": "animal", "旅行": "travel",
    "街头摄影": "street photography", "生活": "lifestyle", "极简": "minimalist", "静物": "still life",
    "花朵": "flower", "夜景人像": "night portrait", "复古": "vintage", "电影感": "cinematic", "暖色": "warm tones",
    "沙漠": "desert", "城市": "city", "倒影": "reflection", "雨天街景": "rainy street", "霓虹": "neon", "京都": "kyoto",
    "东京": "tokyo", "日本": "japan", "夏天": "summer", "秋天": "autumn", "冬天": "winter", "春天": "spring",
}


def translate(q: str) -> str:
    q = (q or "").strip()
    if not q:
        return "fine art photography"
    # 把多个中文意图词组合起来（例如「日系 雨夜」→ japanese rainy night），而不是只取第一个命中的词。
    found: list[str] = []
    rest = q
    for zh, en in sorted(TERMS.items(), key=lambda kv: -len(kv[0])):
        if zh in rest:
            if en not in found:
                found.append(en)
            rest = rest.replace(zh, " ")
    rest = re.sub(r"\s+", " ", rest).strip(" ,，")
    if rest:
        found.append(rest)
    return " ".join(found) if found else q


def get_bytes(url: str, timeout: float = 9.0, extra: dict | None = None, limit: int = 14 * 1024 * 1024) -> tuple[bytes, str]:
    headers = dict(HEADERS)
    if extra:
        headers.update(extra)
    req = urllib.request.Request(url, headers=headers)
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        chunks = []
        total = 0
        while True:
            b = r.read(65536)
            if not b:
                break
            total += len(b)
            if total > limit:
                raise ValueError("response too large")
            chunks.append(b)
        raw = b"".join(chunks)
        enc = (r.headers.get("Content-Encoding") or "").lower()
        if "gzip" in enc:
            raw = gzip.decompress(raw)
        return raw, r.headers.get("Content-Type", "") or ""


def strip_tags(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def short(s: str, n: int = 46) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def proxy_url(u: str) -> str:
    return "/api/image?url=" + urllib.parse.quote(u, safe="")


def make_item(source_id: str, title: str, thumb: str, full: str | None, author: str, source_url: str, license_name: str, description: str = "", site: str = "", direct: bool = True, tags: list | None = None) -> dict:
    name, _, _ = SOURCES.get(source_id, (source_id, "", ""))
    host = site or urllib.parse.urlparse(source_url or full or "").netloc
    title = short(strip_tags(title) or "未命名作品", 42)
    key = source_id + "|" + (full or source_url or title)
    item_id = "web-" + source_id + "-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:14]
    return {
        "id": item_id, "title": title, "image": proxy_url(thumb or full or ""), "fullImage": proxy_url(full or thumb or ""),
        "remoteThumb": thumb or full or "", "remoteFull": full or thumb or "", "author": (author or "").strip()[:60],
        "authorUrl": "", "sourceUrl": source_url or "", "license": license_name, "description": short(strip_tags(description or title), 120),
        "tags": tags or ["联网推荐"], "origin": "online", "providerId": source_id, "provider": name, "originHost": host,
        "direct": bool(direct), "demo": False, "via": "platform" if direct else "index",
    }


def direct_openverse(q: str) -> list[dict]:
    url = "https://api.openverse.org/v1/images/?" + urllib.parse.urlencode({"q": q, "page_size": 18, "mature": "false"})
    raw, _ = get_bytes(url, timeout=6)
    data = json.loads(raw.decode("utf-8", "replace"))
    out = []
    for r in data.get("results", [])[:18]:
        thumb = r.get("thumbnail") or r.get("url")
        full = r.get("url") or thumb
        if not thumb or not full:
            continue
        lic = (r.get("license") or "").upper()
        lic_name = (r.get("license_version") or "")
        label = "CC " + lic + (" " + lic_name if lic_name else "") if lic else "开放许可 · 见原作"
        out.append(make_item("openverse", r.get("title") or r.get("creator") or "Openverse 作品", thumb, full, r.get("creator") or "", r.get("foreign_landing_url") or r.get("detail_url") or "", label, r.get("title") or "", tags=["开放许可"]))
    return out


def direct_wikimedia(q: str) -> list[dict]:
    params = {"action": "query", "format": "json", "origin": "*", "generator": "search", "gsrnamespace": "6", "gsrsearch": q + " filetype:bitmap", "gsrlimit": "24", "prop": "imageinfo", "iiprop": "url|mime|extmetadata", "iiurlwidth": "1280"}
    url = "https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(params)
    # 使用 Wikimedia 规定的描述性 UA，遵守其速率政策；遵守许可并在作品详情页显示署名。
    raw, _ = get_bytes(url, timeout=9, extra=WIKIMEDIA_HEADERS)
    data = json.loads(raw.decode("utf-8", "replace"))
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = []
    for p in pages[:16]:
        infos = p.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]; meta = info.get("extmetadata") or {}
        title = strip_tags((meta.get("ObjectName") or {}).get("value") or p.get("title", ""))
        artist = strip_tags((meta.get("Artist") or {}).get("value") or "")
        lic = strip_tags((meta.get("LicenseShortName") or {}).get("value") or "自由许可 · 见原作")
        # 只接收 API 真正提供了缩略图的位图；没有 thumburl 的条目直接跳过，
        # 不把几十 MB 的原图塞进手机列表，避免代理超时/429 留下空白卡片。
        mime = (info.get("mime") or "").lower()
        thumb = info.get("thumburl")
        if mime not in {"image/jpeg", "image/png", "image/webp"} or not isinstance(thumb, str) or "/thumb/" not in thumb:
            continue
        # 统一走已生成的 1280px 缩略图：既足够手机放大，也避免原图过大/429。
        full = thumb
        # Wikimedia 新版 API 的缩略图可能给到 edge-only 的 thumb.wikimedia.org；
        # 同一路径在 upload.wikimedia.org 可用，转换为兼容主机并去掉跟踪参数。
        if isinstance(thumb, str):
            thumb = thumb.split("?", 1)[0].replace("https://thumb.wikimedia.org/", "https://upload.wikimedia.org/", 1)
        if isinstance(full, str):
            full = full.split("?", 1)[0]
        if not thumb or not full:
            continue
        out.append(make_item("wikimedia", title, thumb, full, artist, info.get("descriptionurl") or "", lic, strip_tags((meta.get("ImageDescription") or {}).get("value") or ""), tags=["Wikimedia"]))
    return out


def direct_unsplash(q: str, page: int) -> list[dict]:
    url = "https://unsplash.com/napi/search/photos?" + urllib.parse.urlencode({"query": q, "per_page": 20, "page": page})
    raw, _ = get_bytes(url, timeout=6, extra={"Referer": "https://unsplash.com/"})
    data = json.loads(raw.decode("utf-8", "replace"))
    out = []
    for r in data.get("results", [])[:20]:
        urls = r.get("urls") or {}; user = r.get("user") or {}
        big = urls.get("regular") or urls.get("full") or urls.get("small"); thumb = urls.get("small") or big
        if not big or not thumb:
            continue
        out.append(make_item("unsplash", r.get("alt_description") or r.get("description") or ("Photo by " + (user.get("name") or "Unsplash")), thumb, big, user.get("name") or "", (r.get("links") or {}).get("html") or ("https://unsplash.com/photos/" + str(r.get("id", ""))), "Unsplash License", r.get("description") or r.get("alt_description") or "", tags=["Unsplash"]))
    return out


def direct_flickr(q: str) -> list[dict]:
    url = "https://www.flickr.com/services/feeds/photos_public.gne?" + urllib.parse.urlencode({"tags": q.replace(" ", ","), "tagmode": "any", "format": "json", "nojsoncallback": "1"})
    raw, _ = get_bytes(url, timeout=6)
    data = json.loads(raw.decode("utf-8", "replace"))
    out = []
    for it in data.get("items", [])[:20]:
        media = (it.get("media") or {}).get("m") or ""
        if not media.startswith("http"):
            continue
        thumb = media.replace("_m.jpg", "_z.jpg"); full = media.replace("_m.jpg", "_b.jpg")
        author = re.sub(r'^.*?\("(.*)"\)$', r"\1", it.get("author") or "").strip() or "Flickr 摄影师"
        link = it.get("link") or ""
        out.append(make_item("flickr", it.get("title") or "Flickr 作品", thumb, full, author, link, "Flickr 公开作品 · 许可见原站", it.get("description") or "", tags=["Flickr"]))
    return out


def bing_images(source_id: str, q: str, page: int) -> list[dict]:
    market = "zh-CN" if source_id in {"instagram", "x", "photohito", "ganref"} else "en-US"
    params = {"q": q, "first": str((page - 1) * 35 + 1), "count": "35", "mmasync": "1", "setlang": "zh-Hans" if market == "zh-CN" else "en", "cc": "CN" if market == "zh-CN" else "US"}
    url = "https://www.bing.com/images/async?" + urllib.parse.urlencode(params)
    raw, _ = get_bytes(url, timeout=9, extra={"Referer": "https://www.bing.com/images/search?q=" + urllib.parse.quote(q)})
    text = raw.decode("utf-8", "replace")
    matches = re.findall(r'<a[^>]+class="iusc"[^>]+m="([^"]+)"', text)
    out, seen = [], set()
    for m in matches:
        try:
            obj = json.loads(html.unescape(m))
        except Exception:
            continue
        murl, turl = obj.get("murl") or "", obj.get("turl") or ""
        purl, title = obj.get("purl") or "", obj.get("t") or ""
        if not murl.startswith("http") or murl in seen:
            continue
        if re.search(r"\.(mp4|webm|gif)(\?|$)", murl, re.I):
            continue
        seen.add(murl)
        host = urllib.parse.urlparse(murl).netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        # Bing 返回的 tsN.mm.bing.net 在部分网络被重置；同仓库的 tseN.mm.bing.net 可正常取到缩略图。
        # 缩略图只用于推荐卡预览；下载入库时仍优先取原图 murl。
        parsed_thumb = urllib.parse.urlparse(turl)
        m_host = re.match(r"^ts(\d+)\.(?:mm|explicit)\.bing\.net$", parsed_thumb.netloc)
        if m_host:
            # mm / explicit 两边的 tsN 在部分网络被重置；统一换成同仓库可取的 tseN.mm。
            parsed_thumb = parsed_thumb._replace(netloc="tse" + m_host.group(1) + ".mm.bing.net")
            turl = urllib.parse.urlunparse(parsed_thumb)
        _, _, lic = SOURCES.get(source_id, (source_id, "", ""))
        out.append(make_item(source_id, title or host or "推荐作品", turl or murl, murl, "", purl or murl, "许可未核实 · 请查看原站", obj.get("desc") or title or "", site=host, direct=False, tags=[host]))
        if len(out) >= 24:
            break
    return out


def search_source(source_id: str, query: str, page: int) -> dict:
    if source_id not in SOURCES:
        raise ValueError("未知来源")
    q = translate(query)
    name, template, _ = SOURCES[source_id]
    original = (query or "").strip()
    direct: list[dict] = []
    direct_error = ""
    adapter = {"openverse": direct_openverse, "wikimedia": direct_wikimedia, "flickr": direct_flickr}.get(source_id)
    if source_id == "unsplash":
        try:
            direct = direct_unsplash(q, page)
        except Exception as e:  # noqa: BLE001
            direct_error = type(e).__name__
    elif adapter:
        try:
            direct = adapter(q)
        except Exception as e:  # noqa: BLE001
            direct_error = type(e).__name__
    if direct:
        return {"ok": True, "items": direct, "via": "direct", "message": "已从 " + name + " 官方公开检索直连获取。" + ("（第 %d 页）" % page if page > 1 else ""), "query": q}

    # 没开放匿名检索、直连失败或被限流：用通用图片索引取回与关键词相关的公开图片。
    # 平台名/账号词搜索容易返回新闻文章缩略图，因此纯账号词改为“摄影 + 关键词”。
    index_q = q + " photography" if (source_id in {"instagram", "x", "behance", "500px", "photohito", "ganref"} or re.search(r"[\u3040-\u30ff\u4e00-\u9fff]", q)) else q
    if source_id in {"instagram", "x"} and original.startswith("@"):
        index_q = original.lstrip("@") + " photography"
    last_err = ""
    for attempt in range(2):
        try:
            found = bing_images(source_id, index_q, page)
            if found:
                note = "该来源本次未能直连，已通过开放图片索引抓取可访问的公开图片；卡片角标显示实际原图站点，点击原文可核对出处。"
                if direct_error:
                    note = name + " 直连受限，已切换开放索引：" + note
                return {"ok": True, "items": found, "via": "index", "message": note, "query": index_q}
        except Exception as e:  # noqa: BLE001
            last_err = type(e).__name__
            time.sleep(.45)
    raise RuntimeError("未取到结果" + (("（直连:" + direct_error + "）") if direct_error else "") + (("（索引:" + last_err + "）") if last_err else ""))


def _usable_image_url(value: str, base: str) -> str:
    """把页面里的相对图片地址变成可代理的 http(s) 地址，并跳过图标与统计像素。"""
    u = html.unescape(str(value or "").strip())
    if not u or u.startswith(("data:", "blob:", "javascript:", "#")):
        return ""
    u = urllib.parse.urljoin(base, u)
    p = urllib.parse.urlparse(u)
    if p.scheme not in {"http", "https"} or not p.netloc:
        return ""
    path = urllib.parse.unquote(p.path).lower()
    if re.search(r"\.(svg|ico|gif)(?:$|;)", path):
        return ""
    if re.search(r"(^|[/_.-])(sprite|spacer|blank|pixel|tracking|1x1)([/_.-]|$)", path):
        return ""
    return urllib.parse.urlunparse(p._replace(fragment=""))


def _pick_srcset(value: str) -> str:
    """srcset 里优先选中等偏大的清晰版本，避免把小缩略图当原图，也避免直接抓超大原片。"""
    parts: list[tuple[float, str]] = []
    for item in str(value or "").split(","):
        bits = item.strip().split()
        if not bits:
            continue
        weight = 0.0
        if len(bits) > 1:
            m = re.match(r"(\d+(?:\.\d+)?)([wx])", bits[1])
            if m:
                weight = float(m.group(1)) * (1000.0 if m.group(2) == "x" else 1.0)
        parts.append((weight, bits[0]))
    if not parts:
        return ""
    mid = [p for p in parts if 600 <= p[0] <= 1800]
    return max(mid or parts)[1]


class _GalleryParser(HTMLParser):
    """轻量解析公开网页里的 <img>、srcset、og:image；不执行脚本。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.base_href = ""
        self.in_title = False
        self.title = ""
        self.metas: dict[str, str] = {}
        self.images: list[tuple[str, str, str]] = []
        self.anchors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        tag = tag.lower()
        if tag == "base" and a.get("href") and not self.base_href:
            self.base_href = a["href"].strip()
            return
        if tag == "title":
            self.in_title = True
            return
        if tag == "meta":
            key = (a.get("property") or a.get("name") or "").lower()
            content = (a.get("content") or "").strip()
            if key in {"og:image", "og:image:url", "og:image:secure_url", "twitter:image", "twitter:image:src", "image"} and content:
                self.metas.setdefault("image", content)
            elif key in {"og:title", "twitter:title"} and content:
                self.metas.setdefault("title", content)
            elif key in {"og:description", "description"} and content:
                self.metas.setdefault("description", content)
            return
        if tag == "a":
            self.anchors.append(a.get("href", ""))
            return
        if tag in {"img", "source"}:
            w = a.get("width", "")
            h = a.get("height", "")
            if tag == "img" and w.isdigit() and h.isdigit() and min(int(w), int(h)) <= 2:
                return
            chosen = ""
            for key in ("data-original", "data-src", "data-lazy-src", "data-lazyload", "data-url"):
                if a.get(key, "").strip():
                    chosen = a[key].strip()
                    break
            if not chosen:
                chosen = _pick_srcset(a.get("srcset", ""))
            if not chosen and tag == "img":
                chosen = a.get("src", "").strip()
            if chosen:
                self.images.append((chosen, a.get("alt") or a.get("title") or "", self.anchors[-1] if self.anchors else ""))
            return
        if tag in {"media:content", "media:thumbnail", "enclosure", "image:url"}:
            u = (a.get("url") or a.get("href") or "").strip()
            if u:
                self.images.append((u, a.get("title") or "", self.anchors[-1] if self.anchors else ""))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self.in_title = False
        elif tag == "a" and self.anchors:
            self.anchors.pop()

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data


def _decode_page(raw: bytes, ctype: str) -> str:
    m = re.search(r"charset\s*=\s*[\"']?([\w-]+)", ctype, re.I)
    if not m:
        m = re.search(rb"<meta[^>]+charset\s*=\s*[\"']?\s*([\w-]+)", raw[:8192], re.I)
    charset = m.group(1) if m else "utf-8"
    if isinstance(charset, bytes):
        charset = charset.decode("ascii", "ignore")
    if charset.lower() in {"gb2312", "gbk"}:
        charset = "gbk"
    try:
        return raw.decode(charset, "replace")
    except (LookupError, TypeError):
        return raw.decode("utf-8", "replace")


def custom_search(url_template: str, query: str, page: int, display_name: str) -> dict:
    """自定义图源：读取用户填写的一个公开网页/图片直链，只提取页面里已有的图片，不执行 JS。"""
    template = (url_template or "").strip()
    if not template or len(template) > 2048:
        raise ValueError("请填写有效的图源网址（最多 2048 个字符）")
    probe = template.replace("{query}", "photo").replace("{page}", "1")
    parsed = urllib.parse.urlparse(probe)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("图源网址需要以 http:// 或 https:// 开头")
    display = re.sub(r"\s+", " ", display_name or "").strip()[:24] or parsed.netloc[:24]
    has_query = "{query}" in template
    url = template.replace("{query}", urllib.parse.quote_plus((query or "").strip())).replace("{page}", str(max(1, page)))
    try:
        raw, ctype = get_bytes(url, timeout=11, extra={"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"}, limit=3 * 1024 * 1024)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"网页返回 HTTP {exc.code}，可能需要登录或不允许读取") from exc
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("无法打开这个网址，请检查网址是否正确、页面能否公开访问") from exc
    if not raw:
        raise RuntimeError("网页内容为空")
    low = ctype.lower()
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    out: list[dict] = []
    seen: set[str] = set()

    def add(u: str, title: str, source_link: str, description: str = "") -> None:
        if not u or u in seen or len(out) >= 30:
            return
        seen.add(u)
        link = urllib.parse.urljoin(url, source_link) if source_link else url
        if urllib.parse.urlparse(link).scheme not in {"http", "https"}:
            link = url
        title_text = strip_tags(title) or f"{display} 的作品"
        it = make_item("custom", title_text, u, u, "", link, "版权归原作者 · 仅作看图练习", description or title_text, site=host, direct=True, tags=[display, host])
        it["provider"] = display
        it["providerId"] = "custom"
        out.append(it)

    if low.startswith("image/"):
        fname = Path(urllib.parse.urlparse(url).path).name or "image"
        add(url, Path(fname).stem, url)
    elif "json" in low:
        try:
            data = json.loads(raw.decode("utf-8", "replace"))
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("这个网址返回的 JSON 无法解析") from exc
        image_keys = {"image", "images", "thumbnail", "thumb", "large", "medium", "original", "picture", "photo", "contenturl", "src", "url"}

        def walk(obj: object, key: str = "") -> None:
            if isinstance(obj, dict):
                for k, v in obj.items():
                    walk(v, str(k))
            elif isinstance(obj, list):
                for v in obj:
                    walk(v, key)
            elif isinstance(obj, str) and key.lower() in image_keys:
                u = _usable_image_url(obj, url)
                if not u:
                    return
                k = key.lower()
                if k in {"url", "src"} and not re.search(r"\.(jpe?g|png|webp|avif)(\?|$)", urllib.parse.urlparse(u).path, re.I):
                    return
                add(u, Path(urllib.parse.unquote(urllib.parse.urlparse(u).path)).stem, url)

        walk(data)
    else:
        text = _decode_page(raw, ctype)
        parser = _GalleryParser()
        try:
            parser.feed(text)
            parser.close()
        except Exception:  # noqa: BLE001
            pass
        base = urllib.parse.urljoin(url, parser.base_href) if parser.base_href else url
        page_title = strip_tags(parser.metas.get("title") or parser.title) or f"{display} 的作品"
        description = parser.metas.get("description") or ""
        og = _usable_image_url(parser.metas.get("image", ""), base)
        if og:
            add(og, page_title, url, description)
        for candidate, alt, anchor in parser.images:
            u = _usable_image_url(candidate, base)
            if u:
                add(u, strip_tags(alt) or page_title, anchor, description)
        # RSS/JSON-LD 或背景图里的直链常藏在文本节点里；正则兜底只接受明确图片扩展名。
        if len(out) < 30:
            loose = html.unescape(text.replace("\\/", "/"))
            for m in re.finditer(r"(?:https?:)?//[^\s\"'<>\\]+?\.(?:jpe?g|png|webp|avif)(?:\?[^\s\"'<>\\]*)?", loose, re.I):
                u = _usable_image_url(m.group(0), base)
                if u:
                    add(u, page_title, url, description)
                    if len(out) >= 30:
                        break
    if not out:
        raise RuntimeError("这个页面里没有找到可用图片。它可能需要登录、由脚本动态加载，或图片不是常见的 jpg / png / webp / avif。")
    note = f"从自定义源「{display}」的页面读取到 {len(out)} 张图片。"
    if has_query:
        note += f" 关键词：{query.strip() or '（未填写）'}。"
    elif query.strip():
        note += " 网址里没有 {query}，本次读取的是固定页面。"
    if "{page}" in template and page > 1:
        note += f" 第 {page} 页。"
    return {"ok": True, "items": out, "via": "platform", "message": note, "query": query.strip()}


IMAGE_CACHE: dict[str, tuple[bytes, str, float]] = {}
IMAGE_LOCK = threading.Lock()


def fetch_image(url: str) -> tuple[bytes, str]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("bad image URL")
    now = time.time()
    with IMAGE_LOCK:
        hit = IMAGE_CACHE.get(url)
        if hit and now - hit[2] < 1800:
            return hit[0], hit[1]
        if len(IMAGE_CACHE) > 96:
            for k in sorted(IMAGE_CACHE, key=lambda k: IMAGE_CACHE[k][2])[:24]:
                IMAGE_CACHE.pop(k, None)
    origin = parsed.scheme + "://" + parsed.netloc + "/"
    candidates = [url]
    bing_host = re.match(r"^ts(\d+)\.(?:mm|explicit)\.bing\.net$", parsed.netloc)
    if bing_host:
        alt = parsed._replace(netloc="tse" + bing_host.group(1) + ".mm.bing.net").geturl()
        if alt not in candidates:
            candidates.append(alt)
    raw = ctype = None
    last_exc = None
    for candidate in candidates:
        try:
            raw, ctype = get_bytes(candidate, timeout=10, extra={"Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8", "Referer": origin}, limit=16 * 1024 * 1024)
            if raw and len(raw) >= 16:
                break
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            raw = ctype = None
    # CDN 偶尔短暂超时或限流；对首个候选重试一次，避免把偶发失败变成空白卡片。
    if raw is None and candidates:
        time.sleep(0.35)
        try:
            raw, ctype = get_bytes(candidates[0], timeout=12, extra={"Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8", "Referer": origin}, limit=16 * 1024 * 1024)
            if not raw or len(raw) < 16:
                raw = ctype = None
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            raw = ctype = None
    if raw is None and last_exc is not None:
        raise last_exc
    if not raw or len(raw) < 16:
        raise ValueError("empty image")
    # 有些 CDN 返回 application/octet-stream，用文件头判断常见图片格式。
    sig = raw[:16]
    if not ctype.lower().startswith("image/"):
        if sig.startswith(b"\xff\xd8\xff"):
            ctype = "image/jpeg"
        elif sig.startswith(b"\x89PNG"):
            ctype = "image/png"
        elif raw.startswith(b"GIF8"):
            ctype = "image/gif"
        elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            ctype = "image/webp"
        else:
            raise ValueError("not an image: " + ctype[:50])
    with IMAGE_LOCK:
        IMAGE_CACHE[url] = (raw, ctype, now)
    return raw, ctype


class Handler(SimpleHTTPRequestHandler):
    server_version = "XianyingLocal/0.10"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, fmt, *args):  # noqa: A002
        if "/api/" not in (args[0] if args else ""):
            super().log_message(fmt, *args)

    def end_headers(self):
        if self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-store")
        else:
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def send_json(self, obj: dict, status: int = 200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/search":
            qs = urllib.parse.parse_qs(parsed.query)
            sid = (qs.get("source") or [""])[0]
            q = (qs.get("q") or [""])[0][:100]
            try:
                page = max(1, min(8, int((qs.get("page") or ["1"])[0])))
            except ValueError:
                page = 1
            try:
                if sid == "custom":
                    custom_url = (qs.get("url") or [""])[0]
                    custom_name = (qs.get("name") or ["自定义图源"])[0]
                    try:
                        data = custom_search(custom_url, q, page, custom_name)
                    except ValueError as e:
                        self.send_json({"ok": False, "error": str(e)}, 400)
                        return
                    except Exception as e:  # noqa: BLE001
                        self.send_json({"ok": False, "error": str(e)[:260]}, 502)
                        return
                else:
                    data = search_source(sid, q, page)
                self.send_json(data)
            except ValueError as e:
                self.send_json({"ok": False, "error": str(e)}, 400)
            except Exception as e:  # noqa: BLE001
                self.send_json({"ok": False, "error": type(e).__name__ + ": " + str(e)[:160]}, 502)
            return
        if parsed.path == "/api/image":
            qs = urllib.parse.parse_qs(parsed.query)
            url = (qs.get("url") or [""])[0]
            try:
                raw, ctype = fetch_image(url)
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(raw)
            except Exception as e:  # noqa: BLE001
                self.send_json({"ok": False, "error": "image fetch failed: " + type(e).__name__}, 502)
            return
        return super().do_GET()


def main():
    ap = argparse.ArgumentParser(description="显影 v0.10 本地服务")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="0.0.0.0")
    args = ap.parse_args()
    ThreadingHTTPServer.allow_reuse_address = True
    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"显影 v0.10 running: http://127.0.0.1:{args.port}/index.html  (LAN: http://<your-ip>:{args.port}/index.html)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
