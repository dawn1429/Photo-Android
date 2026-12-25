/* Photo v0.6 · 静态演示数据、分组与在线图源登记表 */
(function () {
  'use strict';
  const XY = (window.XY = window.XY || {});

  const L = (id, title, image, note, favorite, tags, addedAt) => ({
    id, title, image: 'assets/demo/' + image, origin: 'local', provider: '本机相册',
    author: '', authorUrl: '', sourceUrl: '', license: '', note, favorite,
    status: note ? 'annotated' : 'pending', tags, addedAt, annotatedAt: note ? addedAt : null,
    updatedAt: addedAt, demo: true,
  });

  /* 首次启动的本地演示片单。所有图片都是演示占位，不代表用户作品。 */
  XY.DEMO_LIBRARY = [
    L('local-p320', '逆光长街', 'p320.jpg', '', false, ['街拍', '逆光', '城市'], '2026-12-14T12:10:00+08:00'),
    L('local-p1027', '侧脸微光', 'p1027.jpg', '', false, ['人像', '光影'], '2026-12-15T09:20:00+08:00'),
    L('local-p743', '仰角的秩序', 'p743.jpg', '仰起一点，斜线把天空分成两半。暖色的石头接住光，轮廓格外硬朗。', false, ['建筑', '几何', '暖色'], '2026-12-15T21:56:00+08:00'),
    L('local-p250', '旧相机的银边', 'p250.jpg', '旧相机的银边接住光，整架钢琴都安静下来。', true, ['静物', '相机', '质感'], '2026-12-16T10:05:00+08:00'),
    L('local-p978', '雨痕里的她', 'p978.jpg', '雨痕把轮廓揉开，眼神反而更近了。', true, ['人像', '雨天', '情绪'], '2026-12-16T21:30:00+08:00'),
    L('local-p29', '雪线', 'p29.jpg', '深蓝压住远峰，雪线把层层山脊分成明与暗。冷色里也有光在流动。', false, ['风光', '山', '冷色'], '2026-12-17T08:15:00+08:00'),
    L('local-p669', '雾里的姜黄', 'p669.jpg', '雾白退得很远，姜黄色成了唯一的声音。原来留白不是空，是把主角让出来。', true, ['人像', '留白', '色彩'], '2026-12-17T18:40:00+08:00'),
    L('local-p257', '紫夜运河', 'p257.jpg', '水把整条街对折，紫色是夜晚先醒来的部分。', false, ['街景', '夜景', '倒影'], '2026-12-18T20:12:00+08:00'),
    L('local-p433', '林间的目光', 'p433.jpg', '它没有表情，只是安静地看着你。距离，成了最温柔的礼貌。', false, ['动物', '凝视', '自然'], '2026-12-18T21:10:00+08:00'),
  ];

  /* v0.9：删除全部测试精选。推荐里只保留真实联网来源，由本地 server.py 检索。 */
  XY.SOURCES = [
    { id: 'openverse', name: 'Openverse', kind: 'live' },
    { id: 'wikimedia', name: 'Wikimedia', kind: 'live' },
    { id: 'unsplash', name: 'Unsplash', kind: 'live' },
    { id: 'pexels', name: 'Pexels', kind: 'live' },
    { id: 'pixabay', name: 'Pixabay', kind: 'live' },
    { id: 'flickr', name: 'Flickr', kind: 'live' },
    { id: 'instagram', name: 'Instagram', kind: 'live' },
    { id: 'x', name: 'X', kind: 'live' },
    { id: 'behance', name: 'Behance', kind: 'live' },
    { id: '500px', name: '500px', kind: 'live' },
    { id: 'photohito', name: 'PHOTOHITO', kind: 'live' },
    { id: 'ganref', name: 'GANREF', kind: 'live' },
  ];

  /* 侧栏主页里的图源说明（v0.19 起安卓端全部由手机自身网络访问，无需电脑服务）：公开 API 直连优先、图片索引兜底。 */
  XY.SOURCE_NOTES = {
    openverse: '开放许可图库 · 手机直接访问官方 API，保留作者与 CC 许可；直连受限时由手机网络经公开图片索引兜底。',
    wikimedia: '自由许可图库 · 手机直接访问官方 API，保留作者与许可。',
    unsplash: '优先用手机网络直连其公开检索；受限时经公开图片索引兜底，卡片显示实际原图域名。',
    pexels: '没有开放匿名直连；手机网络按关键词经 360 与 Bing 图片索引检索公开图片，卡片标注实际原图站点。',
    pixabay: '没有开放匿名直连；手机网络按关键词经公开图片索引检索，卡片标注实际原图站点。',
    flickr: '手机网络优先读取公开图片 Feed；不足或失败时由公开图片索引兜底。',
    instagram: '不登录 Instagram，也不抓取站内页面；手机网络经 360 与 Bing 图片索引检索相关公开图片，结果可能来自其他网站，不能保证是 Instagram 帖子。',
    x: '不登录 X，不读取站内帖子或私信；手机网络经 360 与 Bing 图片索引检索相关公开图片，结果可能来自其他网站，不能保证是 X 作品。',
    behance: '手机网络经 360 与 Bing 图片索引检索相关公开图片；结果未必是 Behance 站内作品，卡片显示实际原图域名。',
    '500px': '手机网络经公开图片索引检索相关公开图片；不绕过登录或付费墙，卡片标注实际来源。',
    photohito: '手机网络经公开图片索引检索相关公开图片；结果未必来自 PHOTOHITO，卡片显示实际原图域名。',
    ganref: '手机网络经公开图片索引检索相关公开图片；结果未必来自 GANREF，卡片显示实际原图域名。',
  };

  XY.onlineDefaults = {
    openverse: 'japanese street photography rain night',
    wikimedia: 'street photography night',
  };

  /* v0.10 旧版四套外观仅保留为旧存档的色相迁移表；v0.10.9 起界面由一条 0–360° 色相条连续驱动。 */
  XY.tones = {
    silver: { name: '月白', sub: '冰蓝 · 清透', tint: '232, 241, 250', glow: '150, 192, 232', bgA: '#07101a', bgB: '#1b3148', panel: '30, 47, 67', panelDeep: '9, 17, 28', accent: '#e1effb', accentInk: '#0b1b2b' },
    graphite: { name: '玄墨', sub: '炭黑 · 银灰', tint: '226, 224, 220', glow: '188, 184, 178', bgA: '#0c0d10', bgB: '#23252b', panel: '42, 43, 48', panelDeep: '16, 17, 20', accent: '#ece9e2', accentInk: '#1e1f22' },
    jade: { name: '松青', sub: '墨绿 · 幽静', tint: '134, 235, 198', glow: '36, 214, 160', bgA: '#03120e', bgB: '#0b3a30', panel: '17, 55, 48', panelDeep: '4, 21, 18', accent: '#b7f5de', accentInk: '#05231b' },
    amber: { name: '琥珀', sub: '暖橙 · 浓郁', tint: '255, 197, 128', glow: '255, 138, 55', bgA: '#170a04', bgB: '#45200c', panel: '69, 39, 21', panelDeep: '26, 14, 8', accent: '#ffd7a1', accentInk: '#341605' },
  };
  XY.TONE_HUES = { silver: 210, graphite: 222, jade: 152, amber: 32 };
  XY.normalizeHue = function (value) {
    const n = +value;
    if (!Number.isFinite(n)) return 210;
    return Math.round(((n % 360) + 360) % 360);
  };
  (function defineHueTheme() {
    function hslToRgb(h, s, l) {
      const sat = Math.min(100, Math.max(0, s)) / 100, lig = Math.min(100, Math.max(0, l)) / 100;
      const c = (1 - Math.abs(2 * lig - 1)) * sat, hp = (((h % 360) + 360) % 360) / 60;
      const x = c * (1 - Math.abs((hp % 2) - 1));
      let r = 0, g = 0, b = 0;
      if (hp < 1) { r = c; g = x; } else if (hp < 2) { r = x; g = c; } else if (hp < 3) { g = c; b = x; }
      else if (hp < 4) { g = x; b = c; } else if (hp < 5) { r = x; b = c; } else { r = c; b = x; }
      const m = lig - c / 2;
      return [Math.round((r + m) * 255), Math.round((g + m) * 255), Math.round((b + m) * 255)];
    }
    const rgb = (h, s, l) => hslToRgb(h, s, l).join(', ');
    const hex = (h, s, l) => '#' + hslToRgb(h, s, l).map((v) => v.toString(16).padStart(2, '0')).join('');
    const HUE_NAMES = [[15, '胭脂红'], [42, '琥珀橙'], [72, '暖金黄'], [102, '嫩芽绿'], [138, '松青绿'], [165, '碧玉青'], [193, '松石青'], [220, '月白蓝'], [247, '晴空蓝'], [272, '靛青蓝'], [300, '紫罗兰'], [332, '紫藤粉'], [361, '莓果红']];
    XY.hueName = function (value) {
      const h = XY.normalizeHue(value);
      for (const [end, name] of HUE_NAMES) if (h < end) return name;
      return '胭脂红';
    };
    // 同一色相驱动整块暗房：浅色 tint 供玻璃与文字染色，glow 供光斑，bgA/bgB 供暗房底色，accent 供高亮按钮。
    XY.hueTheme = function (value) {
      const h = XY.normalizeHue(value);
      return {
        hue: h,
        name: XY.hueName(h),
        sub: '色相 ' + h + '° · 连续可调',
        tint: rgb(h, 64, 84),
        glow: rgb(h, 78, 62),
        bgA: hex(h, 56, 5),
        bgB: hex(h, 48, 20),
        panel: rgb(h, 27, 24),
        panelDeep: rgb(h, 32, 7),
        accent: hex(h, 82, 86),
        accentInk: hex(h, 56, 8),
      };
    };
  })();

  /* v0.6：分类变为可增删改的用户分组。旧版固定的「已批注」分类移除。 */
  XY.DEFAULT_GROUPS = [
    { id: 'g-street', name: '街拍' },
    { id: 'g-portrait', name: '人像' },
    { id: 'g-light', name: '光影' },
  ];
  const GROUP_TAGS = {
    'g-street': ['街拍', '街景', '城市', '夜景'],
    'g-portrait': ['人像', '留白'],
    'g-light': ['光影', '逆光', '暖色', '静物', '相机', '质感', '冷色'],
  };
  for (const item of XY.DEMO_LIBRARY) {
    item.groups = Object.keys(GROUP_TAGS).filter((gid) => item.tags.some((t) => GROUP_TAGS[gid].includes(t)));
  }

  XY.APP_VERSION = '0.20.0';
  XY.DEFAULT_SETTINGS = {
    tone: 'hue', hue: 210, opacity: 62, highlight: 65, dynamic: true, hintSeen: false, hiddenRecs: [], defaultGroupId: 'g-default',
    groups: XY.DEFAULT_GROUPS.map((g) => ({ id: g.id, name: g.name })),
    enabledSources: XY.SOURCES.map((s) => s.id),
    customSources: [],
  };
})();
