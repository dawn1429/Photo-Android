# Photo Android APK · 安装与构建（v0.24.0）

版本：`0.24.0`（versionCode `240`） · 包名：`com.xianying.darkroom` · 桌面名：**Photo（安卓版）**

安装包：[`dist/Photo-v0.24.0-android.apk`](../dist/Photo-v0.18.0-android.apk)

- 大小：1,328,214 字节（约 1.27 MB）
- SHA-256：`DF9454A1180433F3FED8A19D45D440ADA2AA3A9D949394EF04EE019B07ADAC5F`
- 校验文件：[`dist/Photo-v0.24.0-android.sha256`](../dist/Photo-v0.18.0-android.sha256)
- 签名：本地发布密钥 RSA 2048，APK Signature Scheme v2 验签通过（证书 SHA-256 `77bcba1341ece454efa3a2d2ae8631eb67ac84a27bb13a88a66979f633d792da`，与旧版相同），`zipalign -c 4` 通过；可覆盖升级并保留数据
- 系统要求：Android 8.0+（minSdk 26，targetSdk 34，compileSdk 35）
- 构建：`powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_android.ps1 -Variant release`（便携 JDK17/Gradle 8.9/Android SDK 35）
- 包内 `assets/www` 32 个资源与当前工作区逐个 SHA-256 一致

## v0.24.0：肤色蒙版全软过渡+两次羽化，消除脸部暗红褐斑块

- 亮度20→55渐入/248→258渐出、红绿轴连续衰减、去除0.02硬阈值；两次3×3盒式羽化；outside改smoothstep区域增益。
- p1027脸部空洞率≈20%→0.00%，深阴影权重0→0.234，色彩指标保持v0.23达标值。
- 20浏览器+5Node测试全过；已覆盖安装vivo v0.24.0（versionCode240，18:02:39）。APK 1,328,214B SHA-256 `DF9454A1180433F3FED8A19D45D440ADA2AA3A9D949394EF04EE019B07ADAC5F`。详见 [`v0.24.0更新说明.md`](v0.24.0更新说明.md)。

---

v0.23.0 历史记录：冷白皮蒙版修复 · 人脸空间先验 · 人像亮度锁±2L · 背景通透/建筑彩度回补

- 肤色检测放宽到Cr138±36/Cb116±36/sat0.58并加中心先验；p1027脸权0.166→0.78、p9780.036→0.53；背景误检抑制。
- 冷参考K最高0.94、局部提亮/去橙真正生效；非肤色背景+12%彩度；自动人像色感再+4%。
- 20浏览器+4Node测试全过；APK 1,327,618B SHA-256 `7F7B91D6FB1F08DD33F22616B167CBB4083E4585389BC46D9A52ECE085133517`；已覆盖安装vivo v0.23.0（versionCode230，17:09:39），启动稳定。详见 [`v0.23.0更新说明.md`](v0.23.0更新说明.md)。

---

v0.22.0 历史记录：肤色专属后处理 · 建筑/背景彩度回补 · 自动强度再校准 · 参考条自动定位

- 冷参考肤色自适应回拉、局部提亮2–3L、去橙黄10–15%，关闭肤色优化时完全隔离；背景/发丝+8–12%；建筑彩度回补至≈15.9。
- 自动强度：人像约60/88、建筑约69/89、雪景约64/93。
- 参考条选靠后卡自动滚动并2秒高亮；20浏览器+3Node测试全过；已覆盖安装vivo v0.22.0（versionCode220）。APK 1,326,754B SHA-256 `9528BA29627D6BC05AE5453EFA41A0A638AA243F19E64BD3009AD833E3CC4A54`。详见 [`v0.22.0更新说明.md`](v0.22.0更新说明.md)。

---

v0.21.0 历史记录：按 Colorby 真机对比优化自然追色 + 自动/肤色/相册参考/JPG-PNG/防误翻页

- 人像自适应影调（肤色×竖幅）、暗部色度收束、低彩原图色罩、输出参考彩度封顶；数值回放显著改善人像压暗与雪景发闷。
- 快捷胶囊并入顶行：自动、肤色、相册、PNG；相册参考只分析不入库，默认PNG可选JPG93%。
- 参考条尽头不再误切调整页。20浏览器脚本+2Node脚本全过。APK 1,325,686B SHA-256 `5B13E8BD90A07D1441221907D8D2D2D86BD838682093662F87B487899945A746`。详见 [`v0.21.0更新说明.md`](v0.21.0更新说明.md)。

---

v0.20.0 历史记录：内存/缓存优化 · 自然追色 · 面板内嵌滚动条 · 片库原生 FLIP 缩放

- 缩略图512px、预览缓存4张、推荐硬上限48、离开释放图片、删除期满回收URL；追色预览约1280px小位图、导出延迟全尺寸解码。
- 追色：抗边缘污染统计、高光胶片软肩、中性/高光色度保护；数值测试PASS4。
- 详情面板自绘内嵌玻璃轨道/滑块；片库原生340ms GPU FLIP只动视口瓦片。
- 19脚本全过；APK 1,322,666B SHA-256 `EFD1EACB0CF5F888ECC26A672399515A3F6B8C7CCD7787D511A56816FCB213C7`。详见 [`v0.20.0更新说明.md`](v0.20.0更新说明.md)。

---

v0.19.2 历史记录：推荐闪退修复 · 直方图零截顶 · 详情滚动 · 面板下滑关闭与顺滑动画

- 原生 WebResourceResponse 中文 reasonPhrase 导致推荐页加载失败图片时崩溃 → ASCII 净化，真机复测稳定。
- 直方图改为真实最大值/0.90 严格线性纵轴，90%峰值留白、绝不截平。
- 详情可上下滑，批注/详情均可下滑关闭；面板仅 GPU 位移、入场后才采样直方图、暂停背景呼吸。
- 全量18脚本通过（含新增 e2e_panel_v0192 PASS4）。APK 1,318,366B SHA-256 `A54FEE8686C58CE712D8F68B65795C38B3EAF30D571FA39DA1531D46BE0E88E4`。详见 [`v0.19.2修复说明.md`](v0.19.2修复说明.md)。

---

v0.19.0 历史记录：安卓独立联网检索 · PS 风格直方图 · 删除电脑服务配置

- 原生异步 HTTP 文本桥 + 手机直连 /api/image；推荐检索不再依赖电脑 server.py。
- 外观/图源页彻底删除「安卓版 · 推荐服务／修改电脑地址」；旧 getServerInfo 不再显示。
- 直方图 1360×560、线性自适应纵轴、RGB/红/绿/蓝/明度五通道切换。
- 新专项 `e2e_standalone_v019.py` PASS5，全量17脚本通过。APK 1,316,794B SHA-256 `3A43908C77990EF8F9993DFE953E4C5E6B6CDF0FBDAB4617E96E83CE5FD01D76`。详见 [`v0.19.0实现说明.md`](v0.19.0实现说明.md)。

---

v0.18.0 历史记录：删除换照片按钮 · 原分辨率无损 PNG 成片（零有损压缩）

- 调色 Shadow DOM 移除换照片按钮及文字/事件；导入后主图右上不再有控件，需返回空状态用左上角×。
- 导出：EXPORT_MAX=Infinity，不再3600最长边限制/降采样；toBlob改image/png无quality参数；文件名/MIME/安卓原生相册保存/浏览器下载全部.png；提示含无损PNG。PNG DEFLATE可逆，非JPEG量化。
- 真机保存实际导出文件 `Photo_1000147020 调色_20261223_174350.png`：PNG签名/IHDR，Pillow format PNG size640×900 RGBA verify通过，278,333字节；测试文件已清理。
- e2e_v0130 PASS11组；其余回归通过（详见v0.18说明）。APK 1,304,986字节，SHA-256 `FFED482DB3E055AA6B55B59FBC7141EA91DED82F2199FFB07FF40DB8CC2C5584`，v2验签/zipalign/versionCode180/0.18.0/32资源一致。已覆盖安装vivo V2309A，lastUpdateTime `2026-12-23 17:42:47`。

## v0.17.0：滑轨初态对齐 · Touch Events纵滑/横拖/点轨设值 · 搜索相关性与数量 · 大裁剪手柄 · 观看净化

- **初态滑轨**：resetPanelUi/重开按state重画`--p`，光感78%轨道填充78.0%、色感76%→76.0%，不再停在CSS默认50%；真机截图搭配正确。
- **滑杆改为Touch Events**：touchstart阻止原生range tap默认；纵向>5px永久锁定滚动，手动滚adj-list，后段摆动不改值；轻点≤10px按落点设值并派发input；横拖≥12px且>纵向1.8倍才连续调；拦截触后兼容mouse/click。真机：轻点光感轨道设17%且填充对齐、纵拖仍17%、横拖48%；调整页从曝光轨道纵拖列表滚动值不变；自动真touch对比度纵46px保持0、横拖+23、轻点1/4设−52且填充24%。
- **搜索严格相关**：360公开图片索引为主、Bing兜底；语言市场按查询文本；显式关键词token/中文二元组过滤；翻译碎片清理+常用词扩充；译文少命中时查原中文合并去重；不再附加photography过窄。真实API小猫22、东京夜景21、海边日落22、红色连衣裙23、汽车29、咖啡24、雪山23、flower15–23、mountain23，乱码查询0；真机flower返回20条花卉相关图。
- **裁剪手柄**：四角58×58、n/s94×54、e/w54×94大命中区，L臂4px×24px、边条4×34px，角优先；真机左上L拖成功640×900→556×802。
- **观看净化**：顶栏按钮/换照片改中性烟灰玻璃，去主题色/彩色辉光/径向高光；照片去入场/缩放/透明度过渡和UI渐变滤镜，面板内部动效保留。真机与桌面确认无颜色晕染。
- **验收/产物**：e2e_v0130 PASS 11组 + 旧回归14个全过=15脚本；APK 1,304,698字节，SHA-256 `3678938995434445F406175534978A267B26FF55213266DE47613E14B54E7884`，v2验签/zipalign/32资源一致；已安装真机vivo V2309A versionCode170/0.17.0。详见 [`v0.17.0实现说明.md`](v0.17.0实现说明.md)。

## v0.16.0：原生竖屏锁 · 滑杆防误触 · 搜索部署修复 · 玻璃复位提示 · 主图放大持久化

- **只能竖屏**：Manifest `screenOrientation=portrait` + `MainActivity.onCreate/onConfigurationChanged` 主动请求 `SCREEN_ORIENTATION_PORTRAIT`。真机系统自动旋转开启且强制 `user_rotation=1/ROTATION_90`，Photo 仍保持 `ROTATION_0` 竖屏。
- **防误触**：所有调色 range 改 `touch-action:pan-y` + 自研触屏轴向判定；纵向先超过6px完全放弃调值让列表滚，横向≥8px且大于纵向1.2倍才开始。真机追色光感纵拖46px仍78%、横拖才到98%；调整页从曝光滑轨纵拖列表滚动且曝光保持0.00EV；自动真实触控验证通过。
- **检索可用**：服务器需监听 `0.0.0.0:8765` 并保持运行，手机默认连接 `192.168.1.126:8765`；已实测手机直连推荐返回Unsplash，关键词mountain返回24张Pexels结果；桌面真实`山`返回24张。`python server.py` 默认即绑定全网卡。
- **玻璃提示**：调色所有复位/重置/保存toast改为多层径向+线性高光、亮边、内反光、流光、blur的液态玻璃胶囊，真机与自动化验证。
- **放大持久化**：新增#photoZoom独立缩放层，支持1–4.5×双指捏合、放大后平移、滚轮；任何渲染/复位/切分类/收起展开/切页不重置，重进调色保持收起大图；×放弃照片才清零。
- **验收**：e2e_v0130 PASS 11组 + 旧回归14个全过=15脚本。APK 1,302,922字节，SHA-256 `4027DF1B2A57E09CFFB85DA07440F2978FFF929A6C9F42B01ED6517EAA3164E2`，v2验签/zipalign/portrait Manifest/32资源一致；已安装真机vivo V2309A versionCode160/0.16.0（2026-12-23 15:58:36）。详见 [`v0.16.0实现说明.md`](v0.16.0实现说明.md)。

## v0.15.0：搜索修复 · 子页签果冻滑块 · 液态玻璃按钮 · ×清空 · 长按原图 · 裁剪重排 · 面板无缝 · 外观再加强

- 真实关键词搜索：直连/索引超时和重试收紧，索引并发6，前端等待28s；`xiao`实测7个来源有结果、总耗时约6.8s。
- 追色(片库/收藏)与调整(影调/色彩/效果/裁剪)按钮共用银色果冻指示器：540ms位移、中段拉长、末段轻压回弹，文字颜色渐变跟随。
- 「换照片」「上滑展开面板」多层镜面高光+奶透渐变+亮边+内反光+折射模糊，安卓轻量模式也保留两枚小玻璃的backdrop模糊。
- 删除裁剪提示浮条；裁剪分类时pager收紧190px、四个工具钮居中直径44间距22，输出条自然收底，无大空洞；其他页恢复240px。
- 顶部左上 ×：清空内存中的照片、画布、LUT、裁剪/调整参数回空状态；不动片库/本地存储；空状态隐藏header。
- 长按主图约360ms显示原图与原图角标，松手恢复，不误触点击/手势；裁剪中仍以裁剪拖动优先。
- 删除导入成功toast「已导入…不进片库」；清空时同步清理旧toast文本。
- `.sheet`由顶部有色玻璃向底部平滑透明收尾，透出整页色相背景与Dock，消除圆润面板底缘生硬分割线。
- 外观力度再加码：通透度 `a1 .798→.018`、`a2 .506→.006`、`blur52.5→0.5px`；高光 `bg1 .006→.826`、`bg2 .003→.623`、`aura .02→1.40`；动态高光呼吸幅度更大。
- 验收：e2e_v0130 PASS 9组；旧回归14个全部通过，共15脚本。APK 1,299,270字节，SHA-256 `99DC07C64F9C7C7AEBDA806D578589A61557B8C2E1765EC33AA68444DE8DFC4E`，v2验签/zipalign/包内32资源哈希一致。构建时手机已断开ADB，v0.15.0尚未装到真机（上次真机为v0.14.0）。详见 [`v0.15.0实现说明.md`](v0.15.0实现说明.md)。

## v0.14.0：调色主题统一 · 可缩放裁剪框 · 全界面上下滑 · 无关键词随机推荐 · 外观力度增强 · 删除多余字样

- 调色 Shadow DOM 去掉自带蓝黑底与硬编码藏青面板，直接透出 Photo 当前色相的背景；面板/弹层/空状态/按钮/胶囊统一由 `--panel-rgb / --panel-deep-rgb` 着色（红主题暖酒红、琥珀暖棕、青蓝冷蓝）；收起面板后与底栏背景连续无断层。
- 裁剪：自由/原始/1:1 等所有模式均可用四角 L 形手柄与四边短条手柄拖动缩放；自由任意比例，原始锁原图宽高比，固定比例锁目标比例；框内拖动移位；输出尺寸实时更新。
- 手势：整页上滑展开（照片、周围留白、胶囊均可），展开时照片/留白/面板顶部横条下滑收起；裁剪中仍优先移动/缩放框。
- 推荐：无关键词自动为每个已开启来源随机轮换通用摄影主题并逐一兜底重试（并发限制4），12个内置来源可同时返回；首次打开推荐才发起联网，启动更轻。
- 外观：通透度/高光/动态高光的 CSS 变量与原生模式可见样式力度全面放大；安卓轻量模式恢复 `glowBreath` 呼吸动画并跟随高光强度。
- 删除字样：`拖动色条…保持原色。`、`液态玻璃只改变…染色。`、`COLOR GRADE`、`PHOTO · DISCOVER`、`搜一张好照片…全部图源。`、抽片 `FRAME`、调色主图左下参考/光感浮条、参考卡文件名、调整面板底部提示与重复复位按钮；右上「重置」改名「本组全部复位」，并重新配平布局。
- 验收：`tools/e2e_v0130.py` PASS 8 组（已扩展裁剪缩放/全界面手势/无关键词推荐/删除字样）；14 个旧回归全部通过，共 15 个脚本；`server.py` 真实空白关键词一轮 12/12 来源返回推荐图。APK 1,296,222 字节，SHA-256 `6C790B62525CF48606D1C7126B8A71B723BE4281A2847521AD4421B076BF2C08`，v2验签/zipalign/包内资源哈希一致，已安装 vivo V2309A（versionCode 140 / 0.14.0，lastUpdateTime 2026-12-23 02:05:18）。真机触摸已实测主题统一、自由边拖800×600→800×459、1:1角拖→474×474、下滑收起、照片外背景上滑展开、高光4%↔99%背景明暗/金辉明显变化及动态呼吸。详见 [`v0.14.0实现说明.md`](v0.14.0实现说明.md)。

## v0.13.0：四界面底栏 · 调色成为第四主界面 · 追色/调整合并滑动 · 推荐整合检索

- 底栏四格「片库 / 抽片 / 推荐 / 调色」，选中态由一枚液态玻璃滑块从旧格滑到新格（拉长→轻压→回弹），不再整栏重播或图标各自弹跳。
- 调色为独立主界面：先导入照片 A（仅内存、不进片库、不写本地存储），从片库选参考图追色；追色与调整合并为同一面板的「追色 / 调整」文字标签，点标签或左右滑切换；点图收起下方全部面板看大图，上滑/点恢复胶囊/再点底栏调色展开；裁剪与收起联动。
- 推荐页删除片源条，只留默认搜索：同时检索主页「图源」中所有已开启来源，交错整合、按原图去重、先返回先上屏，失败来源如实提示；来源开关与自定义源增删仍在侧栏小房子 → 图源。
- 验收：新增 `e2e_v0130.py` PASS 8 组；旧回归 14 个脚本全部通过（共 15 个脚本）。截图：`screenshots/v0130/`。
- 真机状态：APK 已验签/对齐/包内资源哈希一致；**已覆盖安装到 vivo V2309A**（versionCode 130 / versionName 0.13.0，lastUpdateTime 2026-12-23 00:51，原片库数据保留）。真机 ADB 触摸验收通过：底栏四格切抽片/调色、调色空状态→系统 Photo Picker 导入（仅内存）、换参考图实时重渲染、调整页真实拖动曝光 `+0.65 EV` 画面提亮、标签右滑回追色、点图收起成全屏大图并上滑展开。详见 [`v0.13.0实现说明.md`](v0.13.0实现说明.md)。

## v0.12.0：调色（追色 / 调整 / 裁剪）接入

- 1,283,362 字节，SHA-256 `E29371834A6D3B5E3CA8136EAA146F35E498767F2F8DCB1152987B8D1345C1A3`，v2 验签 / zipalign 通过。
- 抽片右下新增调色入口；照片 A 只在内存处理，不入片库；风格库=片库里已有照片；保存到原生相册 `Pictures/Photo` 也不入片库。
- 安装：已覆盖安装到 vivo V2309A（`adb install -r` 成功，versionCode 120 / versionName 0.12.0）；真机 ADB 触摸验证通过（调色入口、参考切换、曝光拖动 +0.60 EV、1:1 裁剪框拖动、保存入 `Pictures/Photo/`、返回抽片）。详见 [`v0.12.0实现说明.md`](v0.12.0实现说明.md)。

## v0.11.3：真实触摸下侧栏左滑关闭修复

- 修复 `.drawer-scroll` 的 `touch-action:auto` 导致浏览器 `pointercancel` 回弹：增加 `.drawer .drawer-scroll{touch-action:pan-y}`。
- 真实 CDP 触摸管线复现前：第3次移动 pointercancel 回弹；修复后：12 moves/0 cancel、跟手至-180px、松手滑出 0.25s 移除。`e2e_v0109.py` PASS 6；全量15脚本通过。
- APK 已构建验签；本轮 ADB 设备列表为空未连接真机，连接到电脑后可直接安装最新 APK。详见 [`v0.11.3更新说明.md`](v0.11.3更新说明.md)。

---

v0.11.2 及更早记录如下。

## v0.11.2：本地导入副本在原图删除后可重新保存

- 新增原生 `getGalleryImageStatus(displayName,size)` 查询 MediaStore；本机导入照片多选动态判定，原图删除后启用保存，抽片长按也会从 app 副本按原始字节找回相册；保存副本登记 `galleryBackup` 并可检测再次删除。
- 新专项 `e2e_restore_v0112.py` PASS 5；当前全量15脚本通过。APK 已验签并安装到 vivo V2309A（versionCode 112，lastUpdateTime 2026-12-21 16:30:05），启动正常。详见 [`v0.11.2更新说明.md`](v0.11.2更新说明.md)。

---

v0.11.1 及更早记录如下。

## v0.11.1：侧边栏左滑关闭

- 抽屉内明确向左滑（≥min(72px,28%宽度) 或快速左甩）跟手滑出并关闭；轻触/长按/右滑/小幅左移20px回弹不关闭；遮罩/返回键照常关闭。
- `e2e_v0109.py` 更新通过；当前全量14个脚本通过。最新 APK 已构建验签；真机 v0.11.1 安装因设备锁屏未授权，已安装真机为 v0.11.0。详见 [`v0.11.1更新说明.md`](v0.11.1更新说明.md)。

---

v0.11.0 历史记录如下。

## v0.11.0：专业摄影直方图

- 抽片详情直方图升级为最长边768px采样、R/G/B各256档＋Rec.709亮度L独立256档；1360×360逻辑画布，四通道图例，四分位网格，暗部/高光裁切三角角标与百分比，平均亮度统计；桌面与横屏自动适配。
- `e2e_hist_v0110.py` PASS 5 checks；当前全量14个脚本通过。**真机已安装 v0.11.0（versionCode 110，lastUpdateTime 2026-12-19 23:56:33）并实拍验证**：打开竖版公路晚霞 `FRAME 012 / 017` 上滑详情，四通道直方图、平均亮度 27.6%、暗部溢出 `<0.1%`、高光溢出 `0.0%` 均正常（`screenshots/real-v0110/01-real-histogram-info.png`）。详见 [`v0.11.0实现说明.md`](v0.11.0实现说明.md)。
- 截图：`screenshots/hist-v0110/`。

---

v0.10.9 及更早记录如下。

## v0.10.9：侧栏防误关、删除抽片说明条、连续色相条、全量回归

- 真机已覆盖安装 v0.10.9（versionCode 109，lastUpdateTime 2026-12-19 23:36:28），片库/主题/通透度设置保留。
- 侧栏打开后，内部点击/长按/左右滑动不再拖回或关闭，仅遮罩/返回/跳转入口收起；抽片说明条 `.viewer-hint` 已移除。
- 外观四色卡合并为唯一 `#hueRange` 0–360° 连续光谱色条，HSL 生成同色系整套材质；实时预览、取消恢复、应用持久化；旧 silver/graphite/jade/amber 自动迁移到 210/222/152/32。真机启动后旧绿色主题显示 `149° · 碧玉青` 的连续色条界面，截图 `screenshots/real-v0109/01-library-migrated.png`。
- 远端候选下载逐 URL 独立超时并继续回退；当前 v0.10.x 全量 13 个回归脚本全部通过，旧 v05–v07 为历史 UI 脚本不在当前验收。

详见 [`v0.10.9实现说明.md`](v0.10.9实现说明.md)。

---

以下为 v0.10.8 历史记录。

## v0.10.8：保存到系统相册、Logo 修正、全局动效、横屏跟随与双指旋转

真机已安装 v0.10.8（versionCode 108，lastUpdateTime 2026-12-19 22:51:31），覆盖原 v0.10.7，片库与主题保留。

- **侧栏 Logo**：修复 SVG 缺 width/height 导致 cover 放大裁切，以及默认 objectBoundingBox 渐变使纯水平切线消失的问题；改 `userSpaceOnUse` + 显式 512×512 + 48px 圆角方标。真机实拍 `/screenshots/real-v0108/drawer-logo-fixed.png` 为完整光圈。
- **保存到本地**：`NativeBridge.saveImageToGallery(name,mime,base64)` 同步写入 MediaStore `Pictures/Photo`（Android 10+ 分区存储，无需权限）。真机在推荐抽片长按保存出 `Photo_Fine Art Photography - technique pho_20261219_225326.jpg`（417,961 字节、2560×1707 JPEG），`content query` 确认 `relative_path=Pictures/Photo/`。抽片长按本机照片只提示无需保存；片库多选新增第四项“保存到本地”，仅本机照片时置灰，混合选择只保存网络来源。真机截图 `/screenshots/real-v0108/local-multiselect-disabled.png`。
- **全局动效**：页面淡入上浮、dock 图标弹动、按钮/卡片按压、缩略图淡入、搜索聚焦渐变、抽屉内容与弹层子项错峰；安卓轻量模式仅去模糊/阴影/持续光晕，保留 transform/opacity 动画。
- **横屏跟随**：`android:screenOrientation="fullSensor"` + `onConfigurationChanged` 重排 WebView；横屏媒体查询取消 430px 手机框，应用铺满 844×390，抽片/抽屉/面板适配，片库横屏自动 5 列竖屏 3 列。自动验收 PASS。
- **双指 90° 旋转**：累计夹角 >42° 且两指均更新后触发，支持顺/逆时针，每次手势一次；旋转持久化到 `item.rotation`，旋转后保持缩放/平移并重新适配边界。自动验收顺时针→缩放 1.5385×→重开仍 90°→逆时针回 0°→转回竖屏 3 列 PASS。
- **验证**：`e2e_v0108.py` PASS 6、`e2e_orientation_v0108.py` PASS 6、`e2e_raw_v0107.py` PASS 4、`e2e_v0105.py` PASS 7、`e2e_android_v0104.py` PASS 10、`e2e_android_v0103.py` PASS 6、`e2e_v102.py` PASS 6、`e2e_v101.py` PASS 10、`e2e_v10.py` PASS 8、`e2e_v09.py` PASS 7、`e2e_v08.py` 5 项。
- 实体机倾斜与真实双指旋转尚无法由 ADB 自动注入（需真实传感器/多指），代码/清单/视口自动验收已完成，待你实机体感确认。

详见 [`v0.10.8实现说明.md`](v0.10.8实现说明.md)。

---

以下为 v0.10.7 的 RAW 支持记录（仍适用）。

## v0.10.7：DNG 与常见 RAW 正式支持

你要求“DNG 还是支持一下，毕竟 vivo 默认格式”，并追加“常见的几种 RAW 也支持一下”。v0.10.7 在 v0.10.5 真机版基础上直接加入：

- **常规图片**：JPG/JPEG、PNG、WebP、GIF、BMP。
- **RAW**：DNG、CR2、CR3、NEF/NRW、ARW、ORF、RAF、RW2。
- 原生选择器 `EXTRA_MIME_TYPES`、扩展名识别、`sniffImageMime` 与网页 `accept` 同步加入 RAW；旧版 `dataURL → Blob` 与 Blob 记录水合会补 File 名以保留 `.dng` 等扩展名。
- **真实 vivo DNG**：从手机 `/sdcard/DCIM/Camera/IMG_20260222_172914.dng` 拉取 25,191,896 字节样本分析：4096×3072、16-bit、未压缩 RGGB Bayer、无任何内嵌 JPEG。`js/media.js` 新增 TIFF/DNG 解析与轻量显影（BlackLevel/WhiteLevel、DefaultCrop、Bayer 2×2、逆 ColorMatrix1、D50→D65、sRGB LUT、自动曝光），输出 2040×1528 JPEG 显示预览与 720×540 缩略图，原 DNG Blob 不变。桌面 Chrome 手机视口实测 **392ms** 生成缩略图。
- **通用 RAW**：扫描并结构校验最大内嵌 JPEG 预览（SOF 宽高、SOS 熵编码、EOI），作为缩略图/显示图来源；不进行完整 RAW 显影。若某 RAW 没有 JPEG 预览（部分压缩 DNG/CR3 变体）则明确显示“无法预览”卡片与说明，可删除。
- 修复 v0.10.6 的旧错误记录：对 RAW 曾写入的 `mediaError:'unsupported'` 在启动时清除并重试；HEIC/TIFF 等仍不支持并保持明确降级。
- 自动验收：`python tools/e2e_raw_v0107.py` **PASS 4 checks**（真实 vivo DNG 显影 2040×1528、CR2 容器内嵌 1200×800 JPEG 预览、Blob 入库、原文件保留）；`e2e_v0105.py` PASS 7、`e2e_android_v0104.py` PASS 10。
- **真机安装状态**：手机当前仍是 v0.10.5。v0.10.7 正式包已推过多次 `adb install -r`，但手机处于锁屏休眠，安装器返回 `User rejected permissions`（未完成授权）；请在解锁并唤醒屏幕后点开 APK 或重跑安装命令，在手机上完成 vivo 账号验证。安装后启动，原 3 个旧 DNG 空白会自动变成真实缩略图与 2040×1528 抽片预览。

完整技术说明见 [`v0.10.7 RAW支持说明.md`](v0.10.7%20RAW支持说明.md)。

---

以下为 v0.10.6 的历史记录（已被 v0.10.7 的 RAW 支持取代）。

## v0.10.6：v0.10.5 真机实测与旧 DNG 占位修复

v0.10.5 已通过手机端 vivo 账号授权完成覆盖安装（versionCode 105，lastUpdateTime 2026-12-19 21:30:18，firstInstallTime 仍为 20:35:56），并做了以下真机验证：

- 原片库 18 张保留，启动加载成功，无崩溃；15 张正常显示缩略图，3 张长时间空白。
- 点开空白项进入抽片，显示 `IMG_20260222_172914.dng` 与破图图标，确认是旧版 `image/*` 导入的 DNG RAW；WebView 158 无法解码。旧版后台生成失败后没有落盘错误状态，导致新版本永久占位。
- 真机侧栏：新银蓝光圈 Logo 清晰，分类「全部 18／未分组 15／收藏 0」，用户分组「你好 3」，没有“待批注/已批注”。[真机侧栏截图](../screenshots/real-v0105/v0105-07-drawer-open.png)
- 根界面左侧边缘内滑（被系统识别为返回）：仅 Toast「再滑一次返回退出 Photo」，不清数据也不误退。
- 真机抽片：点未分组中一张已支持照片，`FRAME 001 / 015`；用 ADB 160px 物理横滑（约 49 CSS px）后 450ms 截图已是下一张完整照片 `FRAME 002 / 015`。[滑动前](../screenshots/real-v0105/v0105-09-viewer-before-swipe.png) ｜ [滑动后](../screenshots/real-v0105/v0105-10-viewer-after-swipe.png)
- 真机上滑详情：照片完整显示在上方，下方 RGB 三色直方图、来源、分组「未分组」正常；无模糊暗幕。[真机详情坞](../screenshots/real-v0105/v0105-11-info-dock-real.png)

据此 v0.10.6 修复：

- `pumpThumbQueue` 生成失败时持久标记 `mediaError:'unsupported'`；`enhanceMissingMedia` 不再对失败项无限重试。
- 片单旧不支持记录渲染为静态虚线卡片「不支持 + 扩展名（如 DNG）」，不再占位扫光；新导入仍只接受 JPG/PNG/WebP/GIF/BMP。
- 抽片遇到这类旧记录显示说明卡“不支持 DNG，可点垃圾桶删除”，隐藏破图 `<img>`；切到下一张支持照片时原位恢复图片。删除旧记录走原有确认逻辑。
- 自动验收 `e2e_v0105.py` 注入旧 DNG Blob，验证 `mediaError=unsupported`、无 thumb/display、瓦片文案和抽片说明；现 **PASS 7 checks**。

v0.10.6 正式 APK 已构建、验签并推送到手机；vivo 安装器再次要求手机端 vivo 账号密码授权，当前等待你在手机上确认。v0.10.6 真机安装后的最终截图/拖放日志待补。

---

以下为 v0.10.5 的安装与实现记录（仍适用）。

## 安装升级与 vivo 账号授权说明

### v0.10.5 当时的安装受阻记录（历史；后来你已完成授权，v0.10.6 又进入同一验证页）

已成功连接并授权一台 vivo 设备：

- 序列号：`10ADC639SD002E5`，型号 `V2309A`（系统属性 `vivo / PD2309`），Android `17`，Funtouch `17.0`，屏幕 1260×2800
- System WebView：`com.google.android.webview` `158.0.8127.92`
- 安装前 Photo 版本：`0.10.4`（versionCode 104，安装时间 2026-12-19 20:35:56）
- 已完成 ADB 调试授权、`adb shell`、日志读取、截图和安装包推送

**v0.10.5 尚未在真机上安装完成。** 调试版与正式版的 `adb install -r` 均成功把 APK 交给手机，但 vivo 的包安装器弹出「超级守护提示您 / 外部来源应用程序」，点击「授权本次安装」后进入 `com.bbk.account/.activity.AccountVerifyActivity`，要求输入该手机登录的 **vivo 账号密码**。自动化没有代填密码，也不能绕过系统账号校验；当前验证页仍保留在手机上，安装进程等待你在手机上输入密码并确认。验证通过后安装会自动继续；若已取消，请重新点按下面任一方式安装。

- 已确认：新图标在 vivo 安装器预览中正常显示（银蓝光圈，不再发散）
- 尚未确认：v0.10.5 真机首次导入速度、实际滑动跟手感、动画帧率、拖放日志/是否接收、覆盖升级后的数据保留。请在手机完成授权后告知，即可继续真机复测。

### 方式一：USB 安装（需手机端授权一次）

```powershell
$adb = '.tools\android-sdk\platform-tools\adb.exe'
& $adb devices -l
& $adb install -r 'dist\Photo-v0.10.6-android.apk'
```

出现 vivo 安装器页面时，在**手机屏幕上**点「授权本次安装」，输入手机的 vivo 账号密码（不要发到聊天里），再确认安装。已装 v0.10.4 且签名相同，覆盖升级不会清除片单、批注、分组或外观。

### 方式二：把 APK 传到手机手动安装

把 `dist\Photo-v0.10.6-android.apk` 发到手机（数据线、聊天工具、网盘均可），点开文件，允许「安装未知应用」并完成 vivo 安装器/账号验证。若系统提示已有旧版，选择「更新／覆盖安装」而不是卸载。

## 它是什么

Android 原生安装壳 + 打包在 APK 内的 Photo 网页资源：

- 离线使用片单、收藏、批注、分组、四款液态外观、搜索与抽片；数据存本机 WebView 的 IndexedDB / localStorage，不上传。
- 仅申请 `INTERNET` 与 `ACCESS_NETWORK_STATE`；图片选择走系统文档选择器，不申请相册/存储权限。
- 推荐、自定义图源、在线图片下载需要一台运行 `server.py` 的电脑；APK 不内置 Python 服务。
- 联网推荐需在 Photo「侧栏 → 小房子 → 图源 → 安卓版 · 推荐服务」填电脑局域网地址（默认 `http://192.168.1.126:8765`）。电脑启动：

```powershell
cd D:\deepseek\看图软件
python server.py --port 8765 --host 0.0.0.0
```

手机与电脑同一 Wi‑Fi，Windows 防火墙允许 Python 入站；电脑端需能访问对应图片站点（可开代理/VPN）。

## v0.10.5 主要改动

### 1. 导入：首次就出现，不等待整张大图解码

旧流程的瓶颈是 `createImageBitmap(blob)` 先按原始像素整张解码，再生成缩略图，而且所有文件处理完才刷新界面。现在：

1. 用户选完照片、`<input type=file>` 触发 `change` 后，同步阶段立刻挂上原图 `Blob`、在片单插入 `.tile.pending` 占位瓦片（静态玻璃底 + 一道轻扫光），并显示“正在添加 N 张照片…”。
2. 立刻 `Store.put()` 写入原图 Blob；不再等缩略图/显示图。
3. 后台单线程队列依次生成 **720px JPEG 缩略图**：`createImageBitmap(blob, {resizeWidth:720, resizeQuality:'high'})` 直接向解码器申请小尺寸输出，不再展开数千万像素的全尺寸位图；完成一张原位替换一张瓦片的 `src` 并持久化。
4. 随后后台队列按方向生成 **最长边 2560px JPEG 显示图**（横图 `resizeWidth:2560`，竖图 `resizeHeight:2560`），并持久化 `displayBlob`。抽片先用 720px 缩略图秒显，完成后原位升级到 2560px；原图 `imageBlob` 始终保留不丢。
5. GIF 保留原图动效，不生成静态显示图（只生成缩略图给片单）。
6. 后台队列遇超时/失败只 `console.warn`，不删除已显示的照片；下次启动 `enhanceMissingMedia()` 会补齐缺失缩略图/显示图。
7. 旧版 dataURL 大图迁移也改为“先快速转原图 Blob，再交给后台队列”，不再卡住启动。

### 2. 图片格式（显式 5 类）

| 格式 | 扩展名 | MIME | 说明 |
|---|---|---|---|
| JPG/JPEG | jpg, jpeg, jpe, jfif | image/jpeg, image/jpg, image/pjpeg | 手机照片主格式 |
| PNG | png | image/png | 支持透明 PNG，缩略/显示图深色底 |
| WebP | webp | image/webp | 支持静态 WebP |
| GIF | gif | image/gif | 抽片保留动图，片单用首帧缩略图 |
| BMP | bmp, dib | image/bmp, image/x-ms-bmp | 位图 |

- `js/media.js` 的 `FORMATS`、网页 `<input accept>`、Android `EXTRA_MIME_TYPES`、`importFiles` 过滤四处统一。
- SVG、TIFF、HEIC、AVIF 等会明确提示“不支持这种图片格式 · 请选择 JPG/JPEG、PNG、WebP、GIF、BMP”，不写入空壳记录。HEIC 暂不在支持清单内。

### 3. 抽片滑动与推荐邻图预加载

- **预加载顺序**：打开抽片后，当前图与下一张优先（最多两路并发），随后按“前一张 → 后两张 → 前两张”顺序预热其余邻图；每次切图/手势重排窗口、取消过期方向任务，避免同时下载 5 张大图拖慢当前图。
- **推荐预览**：`Providers.previewDisplayBlob()` 下载推荐原图后压到最长边 2560px 的 Blob，再由 `new Image().src=blobURL; img.decode()` 预热解码；缓存 `viewerPreviews` LRU 上限 7 张（实际保留当前 ±2 共 5 张），离开抽片/返回列表撤销全部远端 `blob:` URL。
- **共享下载**：`Providers.downloadBestBlob()` 对收藏/批注自动导入与抽片预加载做 single-flight，同一张图只下载一次原始 Blob，两边复用，避免互相抢带宽。
- **更跟手的手势**：
  - 横向拖动照片按手指位移的 0.86 倍跟手（到头才强阻尼）。
  - 横向触发阈值从旧的 **>110px** 降为 **>38px**，或快速轻扫（速度 >0.42px/ms 且位移 >18px）。
  - 面板上/下同样支持 32px 慢拖或快速轻扫触发。
  - 切到已预取的下一张时直接用缓存 Blob URL，并播放 240ms 由方向侧 34px 滑入 + 轻微缩放的缓动；不再等松手后重新下载。
  - 左右滑切图不再设置 320ms 的 `suppressClick`，快速滑动后立刻点返回不会被吞。
- 仍保留 1×–5× 双指缩放、放大后单指平移、到头停住、切图复位。

### 4. 丝滑的弹层/抽片坞动画

新增 `css/v105.css`，安卓轻量材质（`android-lite.css`）从“所有动画/过渡强制关闭”改为只去模糊/阴影/滤镜/持续光晕，**保留并加强以下位移动画**：

| 元素 | 入场 | 退场 |
|---|---|---|
| 侧栏抽屉 | 0.38s `drawerSlideIn`，长尾缓出 | 0.28s `drawerSlideOut`，先加 `.is-closing` 再移除节点 |
| 底部面板（分类/批量/外观/图源/删除管理） | 0.36–0.40s `sheetPanelIn`，上托+轻微缩放淡入 | 0.24s `sheetPanelOut`，滑出 + 淡出 |
| 居中确认/分组弹窗 | 0.36s `modalCardIn` + 遮罩淡入 | 0.20s `modalCardOut` + 遮罩淡出 |
| 抽片上滑详情/下滑批注坞 | 0.40s `viewerPanelUp`；照片区 0.38s `viewerStageDock` 平滑让位 | 先加 `.panel-closing`，0.25s 面板下滑淡出，同时照片区 0.28s 平滑回到全屏，再落状态 |
| 遮罩 | 0.24–0.28s 淡入 | 0.20–0.22s 淡出 |
| 导入占位 | 1.15s `tileSweep` GPU 位移扫光循环 | 缩略图就绪后移除占位 |

- 关闭动作（×、遮罩、取消、侧滑返回、下滑手势）均先播退出动画再 `renderApp()` 改变状态；连按两次不会重复触发。
- 支持 `prefers-reduced-motion`：系统开启减少动效时动画缩到 0.01ms 并直接切换。
- 抽片内批注先冲刷草稿再关闭，退出动画期间批注输入已失焦避免键盘跳动。

### 5. 「未分组」替代「待批注」

- 侧栏分类固定为 **全部｜未分组｜收藏**，不再显示“待批注/已批注”。
- 筛选规则：`未分组 = item.groups.length === 0`；与 `item.status`（内部仍记录是否写过批注）完全无关。
- 计数同步按是否加入分组计算；新导入默认 `groups: []` → 出现在未分组，提示“已添加 N 张到片单 · 未分组”。
- 写批注/修改批注不改变分组归属；加入任一分组（＋按钮或长按/批量）立即离开未分组；移出该照片的某个/全部分组后，若已无所属组则重新出现在未分组；删除分组同样只解除归属。
- 收藏仍为独立维度，未分组照片也可收藏。

### 6. Photo 新图标与品牌标志

- 旧图标是细线手写光圈：坐标不精确、线太细，小尺寸下显乱。
- 新标志为 **深蓝渐变圆角底 + 冷光镜头内盘 + 粗圆头银白光圈环与六叶切线**，采用 Lucide aperture v1.94.0 的精确几何统一缩放；外轮廓保持完整圆形，切线端点收在外环内，不再出现凸点或交叉错位。
- 生成：[`tools/make_logo.py`](../tools/make_logo.py)
  - `icons/icon.svg`、`icon-192.png`、`icon-512.png`、`icon-maskable-512.png`；`manifest.webmanifest` 使用 PNG 192/512 与 maskable 512。
  - Android 旧式位图：`mipmap-mdpi/hdpi/xhdpi/xxhdpi/xxxhdpi` 的方/圆 `ic_launcher(_round).png`（48/72/96/144/192）。
  - Android 自适应矢量：`drawable/ic_launcher_background.xml`（深蓝渐变+冷光）、`drawable/ic_launcher_foreground.xml`（108dp，圆心54，外圆半径28.5，描边3.2，在66dp安全区内）；`mipmap-anydpi-v26/ic_launcher(_round).xml` 引用新前后景。
  - 侧栏 `.brand-orb` 改用同一枚 `icons/icon.svg`；导航/空态的光圈线图标也换成正确 Lucide 路径。
- 预览：[`screenshots/logo/logo-preview.png`](../screenshots/logo/logo-preview.png)（512 大图 + 128/96/64/48/32 小尺寸、圆形与圆角遮罩效果）。
- 真机安装器预览已确认新图标显示为清晰银蓝光圈；安装完成后桌面图标替换仍需最后一步确认。

### 7. vivo 超级拖放：v0.10.5 补强与判断

v0.10.5 在原生层进一步做了：

1. `FrameLayout` 根容器 + WebView 都挂 `OnDragListener`，避免 Chromium WebView 内部拖拽处理先吞事件。
2. `ACTION_DRAG_STARTED` 缓存 `ClipData`/`ClipDescription`；即使 `ACTION_DROP` 没带 ClipData 也回退使用缓存。
3. `collectClipUris()` 递归读取 `ClipData.Item.getIntent()` 的 `data`、`EXTRA_STREAM`、`ClipData`，并解析 `getHtmlText()` 与裸 `/storage/...` 路径。
4. `queueIncomingUris()` 对 MIME 缺失/`application/octet-stream`/`image/*` 的 URI 直接读文件头（JPEG/PNG/GIF/BMP/WebP）嗅探真实格式。
5. 所有拖拽事件与拒绝原因写 `Log.i("PhotoNative", ...)`（`drag started accepted=…`、`drag entered Photo window`、`drop uris=… dragPermission=…`、`drop queued=…`/`drop rejected…`），真机可用 `adb logcat -s PhotoNative` 立即判断系统有没有把 DragEvent 送进 Photo。

**为什么仍不能保证可用**：截至写文档时 v0.10.5 还没能在真机安装，无法抓到 OriginOS 7 上超级拖放是否把事件送到 `PhotoNative`。公开信息显示 OriginOS 的“超级拖放”有自身目标应用开关/系统识别逻辑，且 X300 系列在 OriginOS 7 上出现过“超级拖放用不了、很多应用都这样”的社区反馈；若日志完全没有 `PhotoNative` 记录，说明事件根本没到应用，属于系统未投放，第三方 App 无法强制接管；若出现 `drag started accepted=false` 或 `drop rejected`，则可按日志继续改。照片的**系统分享目标**（ACTION_SEND）与 **打开方式** 不依赖超级拖放，是独立入口；如果真机确认超级拖放始终不送达 Photo，按你的意思可以不再为它投入。

## 从源码重新构建

工作区便携工具链：JDK 17 `.tools\jdk17\jdk-17.0.2`、Gradle 8.9 `.tools\gradle\gradle-8.9`、Android SDK `.tools\android-sdk`（API 35 平台、Build-Tools 34/35）。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_android.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File tools\build_android.ps1 -Variant debug
```

脚本设置 `JAVA_HOME/ANDROID_HOME/GRADLE_USER_HOME/TEMP`，`syncWebAssets` 自动同步 `index.html`、`manifest.webmanifest`、`sw.js`、`css/`、`js/`、`assets/demo/`、`icons/` 到 APK。输出 `android/app/build/outputs/apk/release/app-release.apk` 并复制为 `dist/Photo-v0.10.5-android.apk`。图标改动后先运行 `python tools\make_logo.py`。`android/keystore/` 为本地自用发布签名，必须保留同一 keystore 才能覆盖升级；不适合作为应用商店生产密钥。

## 本机已验证（v0.10.5）

- Gradle `assembleRelease` / `assembleDebug`：`BUILD SUCCESSFUL`（含 `lintVitalRelease`；唯一提示是用户目录 `.android/analytics.settings` 指标目录不可写，不影响产物）。
- `apksigner verify --verbose --print-certs`：`Verifies`；APK Signature Scheme v2=true；单个 RSA 2048 signer；证书 SHA-256 `77bcba1341ece454efa3a2d2ae8631eb67ac84a27bb13a88a66979f633d792da`。
- `zipalign -c 4`：exit 0；APK 1,227,791 字节；versionCode 105 / versionName 0.10.5 / label Photo。
- 包内 `assets/www/js/{app,media,store,providers,config}.js`、`sw.js`、`css/v105.css`、`android-lite.css`、`icons/icon.svg`、`manifest.webmanifest` 与当前源文件 SHA-256 全部一致。
- `tools/e2e_v0105.py`：**PASS 6 checks**（详见 v0.10.5 实现说明）。
- 回归：`e2e_android_v0104.py` PASS 10、`e2e_android_v0103.py` PASS 6、`e2e_android_bridge.py` PASS、`e2e_v10.py` PASS 8、`e2e_v101.py` PASS 10、`e2e_v102.py` PASS 6、`e2e_v09.py` PASS 7、`e2e_v08.py` 5 项通过。
- 真实设备：`adb devices -l` 已识别 `10ADC639SD002E5 device`；`dumpsys package` 读到旧版 0.10.4；`dumpsys webviewupdate` 读到 WebView 158.0.8127.92；`screencap`/`uiautomator dump` 可用；debug/release 安装均遇到 vivo 账号验证（未代填）。

详细逐项说明、日志与后续真机步骤见 [`v0.10.5实现说明.md`](v0.10.5实现说明.md)。
