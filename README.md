# Photo 安卓版（Android）· 专业摄影看图、RAW 显影与批注

> **本仓库是 Photo 的 Android 版 / 安卓版发布仓库。** 包含可直接安装的 Android APK、原生 WebView 壳源码、离线 PWA 前端与本地图片代理服务；同时可在电脑浏览器中运行同一套界面用于开发与验收。

![Photo 安卓版 · 专业摄影直方图真机实拍](screenshots/real-v0110/01-real-histogram-info.png)

## 下载安卓版 APK

| 项目 | 信息 |
|---|---|
| 应用名 / 平台 | **Photo 安卓版** · Android 8.0+（minSdk 26 / targetSdk 34） |
| 最新版本 | **v0.11.3**（versionCode 113） |
| 安装包 | [`dist/Photo-v0.11.3-android.apk`](dist/Photo-v0.11.3-android.apk) · 1,252,727 字节（约 1.19 MB） |
| SHA-256 | `E70BD201C495F14DB29B59762F9B81DC02DA83C4251741D6705FBA418964827D` |
| 签名 / 对齐 | APK Signature Scheme v2 验签通过 · `zipalign -c 4` 通过 |
| 包名 | `com.xianying.darkroom`（应用名 `Photo`） |

离线看图、片库、分组、批注、收藏、保存到相册、专业直方图在 APK 内直接可用。联网推荐与下载需电脑端运行 `python server.py`，手机与电脑在同一 Wi‑Fi；可在「侧栏 → 小房子 → 图源 → 安卓版 · 推荐服务」修改电脑地址。

## 安卓版功能

- **片单 / 抽片 / 推荐** 三界面，连续色相液态玻璃外观，支持 2–5 列缩放与流畅过渡。
- **专业图片格式**：JPG、PNG、WebP、GIF、BMP，以及 DNG、CR2、CR3、NEF、ARW、ORF、RAF、RW2；vivo 原生 16-bit 未压缩 DNG 内置 Bayer 显影（真机 24MB 样张验证）。
- **专业摄影直方图**：最长边 768px 取样、256 档 R/G/B + Rec.709 亮度 L、四通道曲线、暗部/高光溢出警示、平均亮度读数。
- **抽片手势**：左右滑切图、双指放大、双指转约 42° 旋转 90°、上滑详情、下滑批注、长按保存到本地；旋转与缩放可同时保持。
- **保存相册**：网络来源照片长按/多选保存到系统相册 `Pictures/Photo`；本机导入照片实时核对系统相册——原图仍在时置灰，原图被删后自动启用并可把 Photo 副本按原始字节写回相册；保存副本同样登记并可检测再次删除。
- **片库与分组**：右滑呼出侧栏；返回键、点击遮罩或**在侧边栏内明确向左滑**都能关闭侧边栏，轻触/小幅滑动不会误关；长按多选、分组管理、撤销删除。
- **外观**：一条 0–360° 彩虹色相条实时驱动整套界面材质，不再限定四种颜色；旧版本四套主题自动迁移。
- **联网推荐**：Openverse、Wikimedia、自定义公开网页图源；收藏/批注自动导入并去重，下载失败自动回退备用地址。

## 快速开始

### 1. 手机直接安装

1. 下载 [`Photo-v0.11.3-android.apk`](dist/Photo-v0.11.3-android.apk) 到 Android 手机。
2. 允许「安装未知来源应用」，完成系统安装验证即可安装。
3. 打开后即可离线使用片库/抽片/外观/直方图；如需在线推荐，继续下一步。

### 2. 启动电脑端推荐服务

```powershell
git clone https://github.com/dawn1429/Photo-Android.git
cd Photo-Android
python server.py --port 8765 --host 0.0.0.0
```

- 电脑浏览器打开 <http://127.0.0.1:8765/>；手机同一 Wi‑Fi 用 `http://电脑局域网IP:8765/`。
- 不能用 `python -m http.server` 代替，推荐/代理需要 `/api/search`、`/api/image` 端点。
- 在线检索由运行 `server.py` 的电脑发起；访问海外索引需电脑网络可达（可开代理/VPN 后重试）。
- 页面壳缓存为 `photo-shell-v0.11.3`；若浏览器仍显示旧版，刷新一次。

### 3. 从源码构建 Android APK

- 原生工程：[`android/`](android/)；构建脚本：[`tools/build_android.ps1`](tools/build_android.ps1)；完整步骤：[`docs/Android安装与构建.md`](docs/Android安装与构建.md)。
- 构建需要 JDK 17、Android SDK 35、Gradle 8.9。发布签名材料 **不随仓库分发**，请使用自己的 `android/keystore.properties` 与密钥文件；脚本默认的便携工具链路径 `.tools/` 仅为本机验收环境，不在仓库中。

## 仓库内容

| 目录 | 说明 |
|---|---|
| `index.html` `js/` `css/` `icons/` `manifest.webmanifest` `sw.js` | 安卓 WebView 与 PWA 共用的离线前端（重点：`js/media.js` RAW/DNG、`js/app.js` 交互与直方图、`js/providers.js` 联网下载） |
| `android/` | Android 原生 WebView 壳：相册/文件选择器、分享/拖放桥、MediaStore 保存相册、`fullSensor` 横竖屏、资源同步 |
| `server.py` `assets/` | 本地静态服务、推荐检索与图片代理、演示图片 |
| `dist/` | 只保留最新安卓版 APK 与其 `.sha256` |
| `docs/` | 各版本实现与真机验收说明（v0.8–v0.11.1） |
| `tools/` `tests/` | 自动回归脚本、构建与图标生成脚本；大体积 DNG 私有样张不随仓库发布 |
| `screenshots/` | 精选桌面验收与安卓真机截图 |

## 最新更新 v0.11.3

- **修复侧边栏左滑关闭失败/反复回弹**：真实触摸下，侧栏滚动列表 `.drawer-scroll` 的 `touch-action` 仍为 `auto`，浏览器在第 3 次移动后发出 `pointercancel` 并弹回抽屉。现为 `.drawer .drawer-scroll{touch-action:pan-y}`：竖向继续原生滚动，横向交给 JS 跟手拖动。
- 用 Chrome `Input.dispatchTouchEvent` 真实触摸管线复现并验证：拖动过程 left=-25→-180px 跟手，12 次 pointermove + pointerup + **0 次 pointercancel**，松手后约 0.25s 滑出移除；已写入 `e2e_v0109.py` 防回归。
- 最新安卓版 APK 1,252,727 字节，v2 验签/zipalign/内嵌源码哈希通过；全量 **15 个脚本通过**。当前 ADB 无设备连接，真机待连接后覆盖安装。详见 [`docs/v0.11.3更新说明.md`](docs/v0.11.3更新说明.md)。

### v0.11.2：本地原图删除后可找回保存

- **修复本地导入照片在相册原图被删除后仍提示“本地已有”**：新增原生 MediaStore 实时查询 `getGalleryImageStatus(displayName, size)`，按原始文件名＋字节大小核对，排除待发布与回收站条目；片库多选按钮动态置灰/启用，抽片长按保存前强制重查。
- **真正找回相册**：相册原图缺失时，普通本地图片优先以 `imageBlob` **原始字节**（保持原格式/原画质）写回 `Pictures/Photo`；记录 `galleryBackup`（保存文件名＋大小）到 IndexedDB，下一次查询核对副本，若副本再被删除仍可再次保存。
- 旧壳无查询接口或查询失败时不会误报已有，允许尝试保存；内置演示图保持原置灰行为。
- 新增 `tools/e2e_restore_v0112.py` **PASS 5 checks**，模拟真实「导入→相册有原图置灰→删除原图→启用→写回原始19003B→再置灰→删副本→抽片长按找回→重载持久化」；当前全量 **15 个脚本通过**。
- 最新安卓版 APK 1,252,715 字节，已构建、验签并安装到 vivo；详见 [`docs/v0.11.2更新说明.md`](docs/v0.11.2更新说明.md)。

> 下方保留完整的功能细节、版本实现记录与验收说明，供深入查阅。

## 三界面

底栏只有图标：**网格＝片单，光圈＝抽片，星芒＝推荐**。

### 片单

- 只显示搜索框和照片；默认 3 列，双指捏合/张开或 Ctrl+滚轮在 **2–5 列**缩放，封顶不弹跳。放大到 2 列时瓦片保持正方形，不重叠。
- 新导入照片把**原图 Blob + 720px 缩略图 + 最长边 2560px 显示图**保存；导入时先立即出现占位瓦片并挂原图入库，再在后台按目标尺寸解码生成缩略图/显示图，**不等待整张大图解码，也不阻塞首次显示**。片单只解码缩略图，抽片加载 2560px 显示图；旧版 Base64 大图启动后后台迁移并补生成显示图。
- 搜索在片单内即时过滤，匹配标题、批注、来源、作者、标签与分组名；中文输入法组合期间不打断输入。输入框节点与焦点保持不变，结果网格原位更新，清空后恢复全部照片；没有结果时显示专属空态。
- 双指捏合或 Ctrl+滚轮缩放时，以双指中点或鼠标指针所在的照片为锚点，重新排版时尽量让同一张照片停在原处；缩略图节点不重建，切换带轻量过渡，减少动态效果偏好下直接切换。
- 右滑呼出侧栏：导入照片、分类/个人分组、最下角小房子（外观与图源）。双指缩放不误开侧栏。
- 分类与个人分组同一套行样式；分类只有 **全部、未分组、收藏**。是否分组只看照片有没有加入任何分组：新导入/移出全部分组 → 未分组；加入任一分组 → 离开未分组；写批注不改变分类，批注内容与归属独立保存。
- 分组支持新建、重命名、删除；分组删除只取消归属，不删照片。
- **长按约 0.52 秒进入多选**，再轻点加选/取消，可全选。片单单选/多选都能：添加到分组、移出一个或多个分组/全部组、删除照片（二次确认+撤销）。进出多选保留滚动位置。

### 推荐

- 界面只叫 **推荐**，来源条只剩真实联网来源（Openverse、Wikimedia、Unsplash、Pexels、Pixabay、Flickr、Instagram、X、Behance、500px、PHOTOHITO、GANREF）；不再含演示“精选”来源。Openverse、Wikimedia 为官方 API 直连；Unsplash、Flickr 优先尝试公开检索/Feed，失败时由 Bing 图片索引兜底；其余来源当前按关键词经 Bing Images 检索公开图片，**不是站内抓取**，卡片会标注实际原图域名，结果未必来自标签所示平台。实际能返回多少图由本机网络与各来源可用性决定。
- 右上循环按钮刷新当前来源：带分页/随机参数重新请求；失败或重复页会重试或轮换，点击有并发保护。
- 来源条支持横向滑动/拖动；**来源开关在 侧栏最下角小房子 → 图源**，默认开启常用来源，关闭后不发请求也不显示其标签页。
- 卡片图来自服务端代理返回的真实可用图片；部分平台不可匿名直连时用开放索引补位，角标显示真实原图域名，许可/作者未返回时明确标注未核实。
- 单击卡片进入抽片，**队列就是当前推荐结果顺序**，左右滑紧跟该顺序，不使用片单队列。
- **长按多选**推荐条目，底部“添加到分组·N 项”：未导入的先下载进本机片单再加入所选分组；已导入的直接补分组。
- 卡片/抽片右上心形点收藏：未导入的会**自动下载到片单、标记收藏并加入“默认分组”**，不再弹分组选择；默认分组不存在时自动建，之后可在任意分组面板调整。

### 抽片：连续看图

| 操作 | 行为 |
|---|---|
| 从片单/推荐单击 | 队列等于来源列表当前顺序；左右滑或键盘 ← → 切换，到头停住 |
| 预加载邻图 | 打开推荐/片单抽片后，当前图与下一张优先，随后按顺序预取前一张、后两张、前两张（当前 ±2）；推荐图压到最长边 2560px 的 Blob URL 并预热解码，最多缓存 7 张、离开抽片即释放 |
| 左右滑切图 | 跟手位移；横向 **>38px** 或快速轻扫（速度 >0.42px/ms 且 >18px）即可切到下一张，旧版需 >110px；下一张优先用已预热的显示图并带 240ms 缓入，不再等松手后才下载 |
| 双指捏合/张开 | 1×–5× 真实缩放；>1× 时单指拖动照片看细节、不误翻页；回 1× 恢复切图/上下手势；切图自动复位 |
| 上滑 / ↑ | **详细信息玻璃坞**：照片完整清晰显示在面板上方，无暗幕、不模糊；彩色红/绿/蓝直方图（真实按像素计算、支持跨域图自动回退采样）、来源/作者/原站链接、许可/获取方式、分组/标签等。**不显示作品标题、照片文件名、收藏时间、状态** |
| 下滑 / ↓ | **极简批注文字框**：没有“我的批注/写下批注”标题，没有修改/保存/取消按钮。点文字即聚焦编辑；输入停顿约 0.5 秒自动保存，状态仅在角落小字提示；继续改自动覆盖；最多 300 字；在线推荐图可直接写，首次保存会自动下载进片单并加入默认分组、保存批注，不自动收藏 |
| 关闭上下玻璃坞 | 两种面板都可下滑/向下拖关闭，也可点右上 × 或 Esc。鼠标在文本框内拖选文字不误关；触摸从文字框向下滑可关 |
| 左下垃圾桶 | 两项：删除照片（确认+撤销）；删除该照片的分组（选一个/多个或全部组移出，不删照片/批注）。组勾选原位更新，不重播弹窗缩放 |
| 右下 ＋ | 加入分组，可多选，也可重复确认已加入的组，不复制照片；未入库在线图先自动下载，已入库只写入归属 |
| 长按图片 | 打开加入分组面板的快捷方式 |

### 侧栏主页：外观与图源

- **外观**：月白（冰银清透）、玄墨（炭黑铜光）、松青（墨绿幽静）、琥珀（暖橙浓郁）四套液态玻璃。背景、面光、玻璃色调与控件强调色一起变化；滑杆涵盖 **玻璃通透度 15–100%、高光强度 0–100%、动态高光开关**，应用到背景、玻璃、按钮、底栏和阴影，不给照片加滤镜。
- **实时预览**：点色系/拖滑杆立即更新整页草案；关闭或取消恢复已保存设置；只有点“应用这套外观”才写入 localStorage，跨刷新保留。不改变照片本身。
- **自定义图源**：在“图源”页顶部点“添加自定义图源”，填写名称与公开网页网址。表单先存草稿，点“应用图源设置”后才写入本机并自动启用；添加后“推荐”会出现同名来源标签，可单独开关或删除。网址支持 `{query}`（关键词）与 `{page}`（页码）占位符。
- **读取边界**：自定义图源由本机 `server.py` 读取你填写的公开网页，提取已有图片（常见 `img`/懒加载属性/`srcset`/og:image、图片直链、部分 JSON 与带图片扩展名的链接），单页最多 30 张、不执行页面脚本；需要登录、只靠 JavaScript 动态加载或使用特殊图片格式的页面可能读不到。网址不含 `{query}` 时读取的是固定页面，搜索关键词不会改变它。
- 主页底部不再有旧推荐/统计首页，只保留外观与图源实用功能。

## 数据与边界

- 照片副本、720px 缩略图、最长边 2560px 显示图（均为 Blob）、作者/来源、批注、收藏、分组归属存 IndexedDB `xianying-local-v1/items`；旧 dataURL 记录原样兼容并在后台迁移；外观、分组定义、启用的来源存 localStorage `xianying.settings.v1`。
- 启动迁移自动清除旧版测试用推荐副本（`origin==='online' && demo===true`），不删除用户导入/真实收藏/批注。
- 浏览器原型不上传本机照片；联网搜索/下载经本机 `server.py` 代理。
- 公开 API 可限流或变化；Instagram/X 等不开放匿名站内检索，当前**不登录、不读取站内帖子或私信**，仅通过 Bing 图片索引检索公开图片，结果可能来自其他网站，不能保证是 Instagram/X 作品。卡片实际原图域名与来源说明如实显示。VPN 只影响网络可达性。
- 安卓 APK 已注册系统图片分享/打开方式，并接收标准跨应用拖放；只读取系统临时授权的所选图片 URI，不申请相册或存储权限。`/incoming/*` 本地图片流不进 Service Worker 缓存，读完即确认出队。v0.10.5 把拖放监听同时挂到根容器与 WebView，并补充 `text/uri-list`/HTML/嵌套 ClipData、文件头嗅探与日志；超级拖放的真机日志仍待复现。

### v0.10.5：导入首屏可见、抽片预加载、丝滑动效、未分组与银蓝光圈图标

- **首次导入慢/不显示**：旧逻辑 `createImageBitmap(blob)` 先按原图整张解码再生成缩略图，而且等所有步骤完成才 `renderApp()`；手机大图解码占内存且慢。现在 `importFiles()` 在 `dispatch` 同步阶段就挂原图 Blob、插入带轻扫光的占位瓦片并显示“正在添加 N 张照片…”，随后立即 `Store.put()`；后台缩略图队列用 `createImageBitmap(blob,{resizeWidth:720})` 直接申请缩放解码，显示图队列按横竖方向 `resizeWidth/Height:2560`，生成后原位换图并写库。GIF 保留原图动效，不转静帧。
- **图片格式**：显式支持 5 类 **JPG/JPEG、PNG、WebP、GIF、BMP**（`XY.Media.FORMATS`，file input `accept`、原生选择器 `EXTRA_MIME_TYPES`、导入过滤四处一致）；SVG/TIFF/HEIC/AVIF 会提示“不支持这种图片格式 · 请选择 …”，不会写入空壳记录。
- **推荐抽片预加载**：`Providers.previewDisplayBlob()` 与收藏/批注导入共用同一原始下载（single-flight），避免两张请求抢带宽；`preloadViewerAround()` 先并发当前图+下一张，再依次前一张、后两张、前两张，每次手势/切图重排窗口并取消过期方向任务；LRU 上限 7，返回列表/离开抽片撤销所有远端 Blob URL。
- **弹层动效**：`css/v105.css` 统一 0.36–0.4s 长尾入场（抽屉、底部面板、居中弹窗、抽片详情/批注坞、照片让位），关闭先加 `.is-closing`/`.panel-closing` 播完 0.22–0.28s 退出动画再改状态/移除节点；安卓轻量材质只去掉模糊/阴影/滤镜/持续光晕，不再禁用这些位移动画。支持系统“减少动态效果”。
- **未分组**：侧栏分类由“待批注”改为“未分组”，筛选/计数只看 `item.groups.length === 0`；写批注不再影响分类，添加分组自动离开未分组，移出某个/全部分组且无所属组时自动回来。
- **Photo 新图标**：重做为深蓝渐变圆角底 + 冷光镜头内盘 + 粗而干净的银白光圈环与六道精确叶片切线（Lucide aperture 几何）；生成 PWA 192/512/maskable PNG、Android 5 个密度方/圆 PNG 及 API 26+ 自适应矢量前后景，登录器/侧栏品牌标志统一。生成脚本：[`tools/make_logo.py`](tools/make_logo.py)，预览：[`screenshots/logo/logo-preview.png`](screenshots/logo/logo-preview.png)。

### v0.10.4：安卓流畅度、侧滑返回与系统分享／超级拖放

- **卡顿优化**：安卓原生壳启用轻量静态玻璃材质（关闭高成本背景模糊、阴影、持续光晕；v0.10.5 起恢复位移/淡入淡出弹层动效）；高频操作改为局部更新——多选切换不再重建整张网格，呼出/收起侧栏只增删抽屉本身，toast 只替换提示条；安卓模式的 2–5 列缩放不跑整网格 FLIP；退后台暂停 WebView 计时器。
- **图片存储优化**：原图以 Blob 入库，另存 720px JPEG 缩略图；v0.10.5 又新增最长边 2560px 显示图，片单解码缩略图、抽片解码显示图，原图 Blob 仍保留。旧版 Base64 记录启动后自动迁移。
- **侧滑返回不再层层触发退出**：原生 `onBackPressed()` 先调用网页的 `XianyingBack()` 逐层消费——自定义图源表单 → 分组弹窗 → 外观/图源弹层 → 分类/批量/确认框 → 批注或详情/管理弹层 → 侧栏 → 多选 → 抽片 → 最后才回到片单/推荐根界面。只有根界面返回 `false` 时原生才累计 2 秒内再次返回退出；关闭任一中间层都会清零退出计时，不弹“再滑一次返回退出”。
- **系统分享识别**：APK 清单注册 `ACTION_SEND` / `ACTION_SEND_MULTIPLE`（`image/*` 及 `text/uri-list`）与 `ACTION_VIEW`（`content://` / `file://` 图片），桌面显示「Photo」，系统分享目标显示「导入到 Photo」。相册分享/打开方式进入后立即接收原图 URI，网页通过同源本地流读入并存入片单（未分组），坏图也出队并提示，不卡住后续分享。
- **超级拖放**：WebView 注册 `OnDragListener`，支持单张/多张、`ClipData` 的 URI、`text/uri-list`、嵌套 Intent、裸文件路径及 `*/*` 描述；在 `ACTION_DROP` 申请临时 `DragAndDropPermissions`，导入完成后释放；只接受图片 MIME 或可解析的图片扩展名。OriginOS 分屏/小窗下将相册图片拖到 Photo 走标准 Android 跨应用拖放。

### v0.11.3：修复真实触摸下侧栏左滑被 pointercancel 弹回

- 复现：CDP 真实 touchStart/move/end 在侧栏列表区 `(235,430)` 左滑；修复前第3次移动后 `pointercancel`，抽屉回弹。
- 根因：滚动容器 `.drawer-scroll` 的 `touch-action:auto` 优先参与手势仲裁；修复：`css/v105.css` 增加 `.drawer .drawer-scroll{touch-action:pan-y}`。
- 验证：修复后拖动中 left=-25→-180px、12 moves、0 cancel、pointerup 后 from `--drawer-dx` 滑出并移除；v0109 PASS 6，全量15脚本通过。APK 1,252,727B，SHA-256 `E70BD201C495F14DB29B59762F9B81DC02DA83C4251741D6705FBA418964827D`。

### v0.11.2：本地副本在原图删除后仍可重新保存

- 根因：保存门禁只用 `origin === 'local'` 判断，误以为导入时复制到应用的副本永远仍在相册，未核对 MediaStore 当前状态。
- 修复：`MainActivity.galleryImageStatusInternal` 以 `DISPLAY_NAME + SIZE` 查询可见且非回收站的 MediaStore 图片；`checkGalleryAvailability` 先核对 `galleryBackup` 再核对原文件名/大小；`scheduleGalleryProbe` 在多选/返回前台时刷新按钮；保存前 `{fresh:true}` 重查；`pickSaveBlob` 对本地普通图片写回原始 `imageBlob`；保存成功 `rememberGalleryBackup` 持久化副本并再次置灰。
- 验收：`e2e_restore_v0112.py` PASS 5；全量15脚本通过；真机 vivo 已安装 v0.11.2（versionCode 112，lastUpdateTime 2026-12-21 16:30:05）并正常启动。

### v0.11.1：侧边栏左滑关闭

- 侧栏打开后，除返回键、点击遮罩外，**在侧栏范围内明确向左滑**也可关闭：位移达 `min(72px, 28%抽屉宽)` 或快速左甩（速度<-0.45px/ms且位移≤-24px）即跟手滑出，遮罩同步淡出；小幅左移/轻触/长按/右滑/竖向滚动不误关，低于阈值用 `.27s` 缓动回弹。
- `drawerSlideOut` 从当前 `--drawer-dx` 平滑滑到 -103%；点击抑制窗口避免拖动结束误触按钮；重新打开清理内联状态。
- `e2e_v0109.py` 更新后 PASS 6；当前全量 14 个脚本通过。v0.11.1 APK 1,250,511 字节，SHA-256 `F1F5B4E9E21F1680A2B72DB374A757FFF1BA6211DF78495271B079F312C3B234`，v2验签/zipalign通过。详细说明见 [`docs/v0.11.1更新说明.md`](docs/v0.11.1更新说明.md)。

### v0.11.0：专业摄影直方图

- **采样与分档**：抽片详情直方图从 256×128 采样/64档 RGB 升级为最长边 768px 采样（实测 393,216 样本）、**R/G/B 各 256 档 + Rec.709 亮度 L 独立 256 档**；端点保留原始尖峰，中间档 1-2-1 轻微平滑。
- **专业绘制**：1360×360 逻辑画布，暗/中/亮影调底、四分位竖网格＋水平曝光网格；亮度灰白轮廓铺底，R/G/B 透明填充与独立粗描边叠加；图例为 **亮度 L｜红 R｜绿 G｜蓝 B**，横轴标注 `暗部 0 / 64 / 128 / 192 / 高光 255`，标题下标注 `LUMA · RGB · 256 LEVELS`。
- **曝光与裁切读数**：左上暗部溢出角标、右上高光溢出角标（亮度≤2/255；任一通道≥253/255），按占比灰→琥珀 `.warn`→红粉 `.alert` 警示；底部显示平均亮度、暗部溢出、高光溢出。Canvas `dataset` 写入 bins/samples/mean/clipLow/clipHigh/levels，`aria-label` 同步读数。
- **实测**：日落街景均值 26.1%、高光溢出 3.0%；前四张演示图均值 26.06/29.93/31.03/53.73 随曝光变化；纯黑/纯白合成图均值 50.0%、两端裁切各 49.9% 并触发双 alert；横屏844×390画布52px、卡片不溢出。`e2e_hist_v0110.py` PASS 5 checks；当前全量 **14 个脚本全部通过**。**vivo 真机 v0.11.0 实拍**：竖版公路晚霞 `FRAME 012 / 017` 的直方图显示平均亮度 27.6%、暗部溢出 `<0.1%`、高光溢出 `0.0%`，四通道曲线/裁切角标/详情坞布局均正常（`screenshots/real-v0110/01-real-histogram-info.png`）。
- 截图：[日落街景专业直方图](screenshots/hist-v0110/v0110-01-sunset-rgb-luma-histogram.png)｜[纯黑纯白裁切警示](screenshots/hist-v0110/v0110-03-clipping-warning.png)｜[横屏紧凑布局](screenshots/hist-v0110/v0110-04-landscape-histogram.png)。详见 [`docs/v0.11.0实现说明.md`](docs/v0.11.0实现说明.md)。

### v0.10.9：侧栏防误关、删除抽片说明条、四色外观合并为连续色相条、全量回归

- **侧栏防误关**：移除抽屉内部 `handleDrag` 的拖动与 `dx<-52` 自动关闭逻辑。侧边栏打开后，在其范围内点击、长按、左右滑动都只留在抽屉内，不改变 `transform`、不收起；点击外侧遮罩、返回键或会跳转的入口照常收起。`e2e_v0109.py` 以 292px 侧栏验证内部点击/左滑190px/右滑90px/长按720ms 均保持打开。
- **删除抽片说明**：完全移除按钮上方的「左右滑 · 双指放大/转90° …」`.viewer-hint` 文字，顶部按钮/角按钮/底栏及所有手势保持不变。
- **一条连续色相条取代四套颜色**：外观页删除 `.tone-grid/.tone-card`；唯一 `#hueRange`（range 0–360°）彩色光谱条＋随色相变色的圆滑块，实时显示 `角度 · 颜色名`。`XY.hueTheme(h)` 用 HSL 连续生成 `--tint/--glow/--bgA/--bgB/--panel/--panel-deep/--accent/--accent-ink`，拖动即时改整套界面但照片不加滤镜；取消恢复，点应用才写入 `tone:'hue', hue:h`。旧存档自动迁移：silver→210、graphite→222、jade→152、amber→32。真机启动截图确认旧绿色主题迁移为 `149° · 碧玉青`，可见唯一彩虹色条；具体数值与六组色相数据见 [`docs/v0.10.9实现说明.md`](docs/v0.10.9实现说明.md)。
- **全量回归与顺带修复**：`js/providers.js` 远端下载改为每个候选 URL 独立 `AbortController`＋32 秒超时，原图超时/失败继续尝试备用缩略图，不再一次超时直接放弃；修复 `e2e_v102.py` 真实推荐自动导入偶发超时。当前 **13 个 v0.10.x 脚本全部通过**：`e2e_v0109`6、`e2e_v0108`6、`e2e_orientation_v0108`6、`e2e_raw_v0107`4、`e2e_v0105`7、`e2e_android_v0104`10、`e2e_android_v0103`6、`e2e_android_bridge`、`e2e_v10`8、`e2e_v101`10、`e2e_v102`6、`e2e_v09`7、`e2e_v08`5项。v05–v07 为历史版本脚本，仍断言早已移除的「待批注」分类/旧四色卡等，不作为当前验收。
- **v0.10.9 APK**：1,246,879 字节，SHA-256 `7651DC085C7E234FAA58EA61950158370BEAAF67E8D1F8B94238D820F017985A`，v2 验签/zipalign/版本 109 核对通过；已覆盖安装到 vivo（lastUpdateTime 2026-12-19 23:36:28）。

### v0.10.8：修复侧栏 Logo、长按保存到系统相册、全局动效、横屏跟随与双指 90° 旋转

- **侧栏 Logo 根因修复**：旧 SVG（`icons/icon.svg`）缺 `width/height` 导致 `<img>` 按错误固有比例放大裁切；另银白描边默认 `objectBoundingBox` 渐变，两条纯水平切线包围盒高度为 0 被浏览器丢弃，SVG 只剩“W”。现 SVG 显式 `512×512`、银白渐变改 `userSpaceOnUse`，侧栏改 48px 圆角方标（`object-fit:contain`、`?v=0.10.8` 防旧缓存）。Chrome 直读与真机侧栏实拍均为完整六叶银蓝光圈。
- **保存到本地（安卓原生 MediaStore）**：`MainActivity.NativeBridge.saveImageToGallery()` 把 JS 传入的 JPEG/GIF 字节写入 `Pictures/Photo`（Android 10+ 分区存储，无需存储权限；旧版 Android 8–9 仅声明 `WRITE_EXTERNAL_STORAGE(maxSdk28)`，当前未做运行时授权，会返回明确失败）。真机实测从推荐抽片长按保存得到 `/sdcard/Pictures/Photo/Photo_Fine Art Photography - technique pho_20261219_225326.jpg`，**417,961 字节，JPEG 2560×1707**，MediaStore `relative_path=Pictures/Photo/`。
- **长按语义**：抽片长按不再打开添加分组，改为保存到本地：`origin==='local'` 的本机照片提示“本来就在本机，无需再次保存”；网络来源直接保存（未入库推荐先优化下载 2560px，已入库用 `displayBlob`/GIF 原图），`＋` 按钮仍专门负责添加分组，键盘 `C` 快捷分组仍保留。
- **片库多选**：底栏四项 **添加到分组｜移出分组｜保存到本地｜删除照片**。仅选本机照片时“保存到本地”置灰禁用；混选含网络来源照片时可点，只保存网络来源、跳过本机照片并提示数量；真机截图确认置灰与四项布局。
- **全局动效**：新增 `viewEnterSoft .36s` 页面转场、`dockIconPop .4s` 底部激活图标弹动、按钮/角标/色卡/滑轨按压缩放回弹、卡片按压与缩略图淡入、搜索框聚焦渐变、抽屉品牌/导入/分类/底部错峰上浮、弹层面板与弹窗子项错峰、复选框/开关过渡。安卓轻量模式不再禁用这些轻量 GPU 动画，仅移除模糊/阴影/持续光晕。支持 `prefers-reduced-motion`。
- **横屏跟随**：`MainActivity` 声明 `android:screenOrientation="fullSensor"` 并在 `onConfigurationChanged()` 请求 WebView 重排；横屏媒体查询取消 430px 居中手机框，应用铺满 `100vw×100dvh`，抽片/详情/批注坞/抽屉/弹层适配矮屏；片库横屏自动基准 5 列、竖屏 3 列（用户手动缩放值不覆盖）。
- **双指 90° 旋转**：抽片双指夹角累计变化 >42° 触发一次顺/逆时针 90°（每次手势一次，支持 0→90→180→270），等待两指都更新后判定方向避免事件先后误判；旋转与 1×–5× 缩放/平移合成同一 transform，90°/270° 自动重算适配倍率与平移边界；旋转结果写入 `item.rotation` 持久化，重开/刷新保留，旋转不误切图。
- **验收**：`tools/e2e_v0108.py` **PASS 6 checks**（Logo/保存本地/动效）；`tools/e2e_orientation_v0108.py` **PASS 6 checks**（横屏铺满/5列/旋转/缩放/持久化/回竖屏）；RAW 4、综合 7、安卓桥接 10、旧桥接 6、推荐自动导入 6、IME 10、外观 8、v09 7、v08 5 全部通过。截图：`screenshots/v0108/`、`screenshots/real-v0108/`。

### v0.10.7：支持 vivo DNG 与常见 RAW

- **格式扩展**：在 JPG/JPEG、PNG、WebP、GIF、BMP 基础上，新增 **DNG、CR2/CR3、NEF、ARW、ORF、RAF、RW2** 常见 RAW；网页 `accept`、导入过滤、原生选择器 MIME 与拖放嗅探同步扩展。
- **常见 RAW 预览**：从 RAW 容器扫描并结构校验最大的内嵌 JPEG 预览（SOF 宽高、EOI、SOS 熵编码处理），生成 720px 缩略图与显示图；不开发原始传感器数据，只显示相机写入文件的预览。若某 RAW 完全无 JPEG 预览，会明确提示“无法预览该 RAW”，可删除，不再永久转圈。
- **vivo DNG 内置显影**：真机原片 `IMG_20260222_172914.dng` 实测为 4096×3072、16-bit、未压缩 RGGB Bayer，**没有任何内嵌 JPEG**（24 MB）。`js/media.js` 新增 TIFF/DNG 标签解析、DefaultCrop、Bayer 2×2 降采样、反 BlackLevel、DNG ColorMatrix1 求逆、D50→D65 Bradford 适配、sRGB gamma LUT 与自动曝光，直接渲染 2040×1528 JPEG 预览；原 DNG Blob 25,191,896 字节原样保留。真机样张在桌面 Chrome 手机视口实测 **392 ms** 生成 720×540 缩略图，抽片显示 2040×1528 正常蓝天、灰白砖墙与人物（远快于手机实时处理需求）。
- **旧 DNG 记录**：v0.10.5 启动时旧 DNG 会被自动提取/显影，3 个旧空白瓦片变为真实缩略图；v0.10.6 曾写入的 `mediaError:'unsupported'` 对 RAW 会清除并重试；压缩/非 Bayer 且无预览的 DNG 仍降级为“无法预览 DNG”说明。
- **验证**：`tools/e2e_raw_v0107.py` **PASS 4 checks**（真机 DNG 显影、RAW 嵌入 JPEG 提取、落库 Blob、原文件保留）；`e2e_v0105.py` PASS 7、`e2e_android_v0104.py` PASS 10。预览：[vivo DNG 显影后的抽片](screenshots/raw-v0107/v0107-01-vivo-dng-viewer.png)、[RAW 内嵌预览](screenshots/raw-v0107/v0107-02-raw-embedded-preview.png)。
- v0.10.7 APK 1,236,111 字节，SHA-256 `17E636147C00504C38D9E085F852FE96A354980132B8AF9C36E7CF412A3E4B3A`，v2 验签/zipalign 通过，包内资源与当前源码哈希一致；**待你在手机上解锁并完成 vivo 授权安装后做真机最终确认**。

### v0.10.6：真机实测后的旧 DNG 占位修复（已被 v0.10.7 RAW 支持取代）

- v0.10.5 真机启动后 18 张旧照片中 15 张正常生成/显示缩略图，3 张长时间空白。点开其中一张抽片显示文件名 `IMG_20260222_172914.dng`，确认是旧版 `image/*` 导入的 DNG RAW，WebView 无法解码；旧逻辑在后台失败后没有落地错误状态，导致占位扫光永久循环。
- v0.10.6：`pumpThumbQueue` 生成失败时持久写入 `mediaError:'unsupported'`，`isUnsupportedItem` 把旧 DNG 等不支持记录改为静态虚线卡片，显示图标＋“不支持”＋格式（如 DNG），不再转圈；`enhanceMissingMedia` 不再无限重试。
- 抽片遇到这类旧记录显示“这台设备无法显示这种图片 / DNG 不在支持范围内 / 支持 JPG、PNG、WebP、GIF、BMP / 可点左下角垃圾桶删除”，不再出现浏览器破图图标；左右滑可继续到下一张，删除仍走原有确认流程。
- v0.10.6 当时只接受 5 种普通格式；随后按你的要求，v0.10.7 已正式加入 DNG 与常见 RAW 支持，并用 HEIC 作为“不支持格式”的降级测试对象。

### v0.10.2：推荐图＝写批注或收藏即导入

- **收藏推荐图**：无论从卡片还是抽片心形点击，自动下载到本机片单、标记收藏并加入默认分组；成功提示会说明已导入并加入分组。即使下载失败，也不会先留下一张空壳记录。
- **给推荐图写批注**：推荐图抽片的文字框可直接编辑。输入停顿约 0.5 秒后自动下载并保存批注，照片转为“已写批注”留在片单，默认加入“默认分组”，**不会自动收藏**。中文输入法拼音组合期间不会提前触发导入。
- **批注后立刻点收藏**：等待同一笔自动导入，收藏与批注合并写入同一条记录，不会产生重复照片或两份下载。
- 首次导入失败会保留你的草稿并允许重试；在成功导入前，分组操作不会把未保存的批注丢掉。
- 推荐来源说明已在图源面板中改为如实描述：X/Instagram 等标签目前是 Bing 图片索引的检索渠道，不是其站内接口，也没有登录抓取。

## 验证

```powershell
python tools\e2e_hist_v0110.py        # 256档 RGB+亮度直方图/裁切警示/横屏：PASS 5 checks
python tools\e2e_v0109.py             # 侧栏防误关/删除抽片提示/连续色相条/旧主题迁移：PASS 6 checks
python tools\e2e_v0108.py             # 侧栏Logo/片库&抽片保存到本地/本机置灰/全局动效：PASS 6 checks
python tools\e2e_orientation_v0108.py # 横屏铺满/自动列数/双指±90°旋转/持久化/旋转后缩放：PASS 6 checks
python tools\e2e_raw_v0107.py         # 真实 vivo DNG 内置显影 + 通用 RAW 内嵌 JPEG 预览：PASS 4 checks
python tools\e2e_v0105.py             # 邻图预加载/42px滑与22px快扫/五格式异步导入/未分组/HEIC降级：PASS 7 checks
python tools\e2e_android_v0104.py  # 安卓桥接/性能局部更新/Blob+缩略图/2560px显示图/重载/旧版迁移/返回键/分享流：PASS 10 checks
python tools\e2e_android_v0103.py  # 上一版安卓桥接回归：PASS 6 checks
python tools\e2e_android_bridge.py # 安卓推荐服务设置卡桥接：PASS
python tools\bench_android_perf.py # 4× CPU 降速对比探针：多选/抽屉 0 瓦片重建，大图走缩略图与原图 Blob
python tools\e2e_v10.py            # 四主题/搜索/缩放/自定义图源：PASS 8 checks
python tools\e2e_v101.py           # 中文 IME、缩放锚点、四主题、推荐页侧栏：PASS 10 checks
python tools\e2e_v102.py           # 推荐图写批注/收藏自动导入与并发合并：PASS 6 checks（真实推荐图偶发慢时重跑通过）
python tools\e2e_v09.py            # 直方图/推荐顺序/自动批注/极端外观/重载：PASS 7 checks
python tools\e2e_v08.py            # 2–5 列缩放、抽片放大与平移、列表多选保位：5 项通过
python tools\e2e_v07.py            # v0.7 历史批次/分组基线（界面文案随版本变化，以当前回归为准）
```

- v0.10 截图：`screenshots/v10/v10-*.png`（片单搜索命中/空态、四款外观与预览、四个色调应用、自定义图源表单/草稿/读取/删除）。
- v0.10.1 截图：`screenshots/v101/v101-*.png`；v0.10.2 截图：`screenshots/v102/v102-*.png`（推荐图收藏导入、直接批注自动导入、并发合并）。
- 安卓桥接（桌面模拟）：`python tools\e2e_android_bridge.py`；截图 `screenshots/android/android-bridge-server-card.png`。
- v0.10 自动验收使用本机 `server.py` 与 Chrome 手机视口，并通过本地固定图库页面 `tests/fixtures/custom_gallery.html` 验证自定义图源的网页解析、关键词模板与图片代理；v0.10.4 安卓壳验收使用桌面 Chrome 模拟原生 JS 桥，APK 的清单、字节码、签名、对齐与内置资源另行静态核验。
- v0.10.4 截图：`screenshots/android/v0104-01-large-viewer.png`、`screenshots/android/v0104-02-shared-imported.png`（桌面模拟的安卓桥接）。
- v0.9 截图：`screenshots/v09/v09-01…10-*.png`（真实推荐、推荐顺序抽片、三色直方图、收藏入默认组、极简批注、极端外观、重载持久化）。
- v0.8 缩放/滚动截图：`screenshots/v08/e2e-01…05-*.png`。
- **真机实测进度**：v0.10.5→v0.10.7→v0.10.8→v0.10.9 均已在 vivo V2309A 覆盖安装成功（v0.10.9 versionCode 109，lastUpdateTime 2026-12-19 23:36:28）。真机数据保留、旧 DNG 已显影、v0.10.8 侧栏 Logo/保存到相册/多选置灰实拍通过；v0.10.9 启动后旧主题迁移为连续色相 `149° · 碧玉青`，真机实拍外观页仅一条彩虹色条且旧通透度偏好保留（`screenshots/real-v0109/01-library-migrated.png`）。v0.10.9 真机拖动色条时设备自动锁屏进入6位密码，未完成拖动全程实拍；自动 input 事件全流程通过。

## 文件地图

| 路径 | 内容 |
|---|---|
| `index.html` | 页面壳；加载 `app/v07/v08/v09/v10/v105/android-lite.css` 与 `js/config/store/media/providers/app.js?v=0.11.0` |
| `css/app.css` `v07.css` `v08.css` `v09.css` `v10.css` `v105.css` | 液态玻璃基础、批量/分组/历史、缩放/保位、强外观跨度/RGB图例/极简批注、v0.10 四色外观与搜索/自定义图源、v0.10.5 丝滑弹层/占位扫光/渐入样式 |
| `js/config.js` | 片单演示素材、四色外观、分组默认值与来源登记 |
| `js/store.js` | IndexedDB/localStorage、Blob 记录水合与持久化、旧 dataURL 兼容、旧测试在线副本迁移 |
| `js/media.js` | 5 种普通图片＋8 类 RAW（含 DNG/CR2/CR3/NEF/ARW/ORF/RAF/RW2）登记、内嵌 JPEG 预览提取、vivo 未压缩 Bayer DNG 轻量显影、Blob 挂载、缩略图/显示图与 GIF 保留 |
| `js/providers.js` | 搜索（含自定义来源）、图片代理、单飞共享下载、物化原图 Blob、推荐预览优化 |
| `js/app.js` | 三界面、抽片队列、缩放与搜索、多选/侧栏/toast 局部更新、分组、推荐刷新、收藏默认组、四色外观实时预览、自定义图源表单、信息/批注面板、旧图后台迁移、安卓桥接与返回分层 |
| `server.py` | 静态服务 + 多源搜索 + 自定义公开网页图片提取 + 图片代理 |
| `sw.js` `manifest.webmanifest` `icons/` `tools/make_logo.py` | PWA 壳缓存 `photo-shell-v0.11.0`，`/api/*` 与 `/incoming/*` 不缓存；修正水平切线的光圈 SVG 与 192/512/maskable PNG |
| `tools/e2e_v10.py` | v0.10 新需求自动验收 |
| `tools/e2e_v102.py` | v0.10.2 推荐图自动导入与并发合并验收 |
| `tools/e2e_android_v0104.py` | 安卓壳综合验收：轻量材质、局部更新保节点、Blob+缩略图、重载、迁移、返回键、分享桥 |
| `tools/bench_android_perf.py` | 安卓 4× CPU 降速性能对比探针（输出重构前后日志于 `.work/perf-*.log`） |
| `android/` | 原生 Android WebView 安装壳工程（Java/Gradle），构建时自动同步根目录网页资源 |
| `tools/build_android.ps1` | 使用便携 JDK/Gradle/Android SDK 编译并复制 APK 到 `dist/` |
| `tools/e2e_v0105.py` | 综合验收：动画、邻图预取顺序、小距离滑动、异步导入/五格式、未分组语义、图标资源、旧 HEIC 降级 |
| `tools/e2e_hist_v0110.py` | v0.11.0 验收：256档四通道直方图、真实曝光均值、纯黑纯白裁切警示、横屏布局 |
| `tools/e2e_v0109.py` | v0.10.9 验收：侧栏范围内点击/滑动/长按不收起、移除抽片提示、唯一连续色相条、实时预览/取消/应用/旧主题迁移 |
| `tools/e2e_v0108.py` | v0.10.8 验收：侧栏 Logo、片库/抽片保存到本地、本机置灰、原生桥调用、全局动效 |
| `tools/e2e_orientation_v0108.py` | 横屏跟随、自动列数、双指顺/逆时针旋转、持久化与旋转后缩放 |
| `tools/e2e_raw_v0107.py` | RAW 验收：真实 vivo DNG 内置 Bayer 显影、CR2 内嵌 JPEG 预览、原始 DNG Blob 保留 |
| `dist/Photo-v0.11.0-android.apk` | 可安装的 Android 发布签名 APK（桌面名 Photo；SHA-256 见 `.sha256` 文件） |
| `docs/Android安装与构建.md` | APK 安装、后台地址配置、签名与已验证/未验证范围 |
| `docs/v0.11.0实现说明.md` | 专业摄影直方图：768px采样、256档RGB+亮度、裁切警示、统计、横屏与实测 |
| `docs/v0.10.9实现说明.md` | 侧栏防误关、删除抽片提示、连续色相条算法/迁移、全量回归与下载回退修复 |
| `docs/v0.10.8实现说明.md` | 侧栏 Logo 双根因、MediaStore 保存本地、全局动效、横屏跟随与双指 90° 旋转实现/实测 |
| `docs/v0.10.7 RAW支持说明.md` | vivo DNG 轻量显影、常见 RAW 内嵌预览、真实样张验收与安装状态 |
| `docs/v0.10.6修复说明.md` | v0.10.6 旧 DNG 占位降级的中间版本记录（已被 v0.10.7 取代） |
| `docs/v0.10.5实现说明.md` | v0.10.5 导入/预加载/手势/动效/格式/未分组/图标实现记录 |
| `docs/v0.10.4实现说明.md` | 上一轮卡顿/返回/分享拖放实现与历史数据 |
| `docs/v0.10实现说明.md` | v0.10 逐条实现、验证与边界 |
| `screenshots/v10/` | 本轮真实运行截图 |
| `design/` `docs/v0.1…v0.8` | 历史设计稿与说明 |
