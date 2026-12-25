package com.xianying.darkroom;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipDescription;
import android.content.ContentValues;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.database.Cursor;
import android.graphics.Color;
import android.media.MediaScannerConnection;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.text.InputType;
import android.util.Log;
import android.util.Base64;
import android.view.DragAndDropPermissions;
import android.view.DragEvent;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.FileOutputStream;
import java.io.File;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Photo Android 安装壳。
 *
 * 网页资源全部打包在 APK assets/www 中，通过 https://xianying.local 安全来源交给 WebView，
 * 因此 IndexedDB、localStorage、File API 与 Service Worker 的安全上下文行为接近 HTTPS PWA。
 * 联网检索与图片下载完全在手机端完成：JS 通过原生异步 HTTP 桥访问公开检索接口/索引，图片经 /api/image 由手机直接抓取。
 */
public class MainActivity extends Activity {
    private static final String TAG = "PhotoNative";
    private static final String APP_HOST = "xianying.local";
    private static final String HOME_URL = "https://" + APP_HOST + "/index.html";
    private static final String VERSION_NAME = BuildConfig.VERSION_NAME;
    private static final String BROWSER_UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36";
    private static final int MAX_TEXT_RESPONSE = 3 * 1024 * 1024;
    private static final int REQ_FILE_CHOOSER = 1001;
    private static final int DARK_BG = Color.rgb(7, 11, 16);
    private static final int MAX_INCOMING_IMAGES = 30;

    private WebView webView;
    private ValueCallback<Uri[]> filePathCallback;
    private long lastBackPress = 0L;
    private boolean backPending = false;
    private boolean pageReady = false;
    private int incomingSeq = 0;
    private final List<IncomingImage> incomingImages = Collections.synchronizedList(new ArrayList<>());
    private final Map<String, DragAndDropPermissions> dragPermissions = new ConcurrentHashMap<>();
    private ClipData activeDragClip;
    private ClipDescription activeDragDescription;
    private static final String GALLERY_ALBUM = "Photo";
    private final ExecutorService networkPool = Executors.newFixedThreadPool(4);

    private static class IncomingImage {
        final String id;
        final Uri uri;
        final String name;
        final String mime;

        IncomingImage(String id, Uri uri, String name, String mime) {
            this.id = id;
            this.uri = uri;
            this.name = name;
            this.mime = mime;
        }
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        // 无论系统是否开启自动旋转/方向锁定，Photo 始终只以竖屏运行。
        setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT);
        getWindow().setStatusBarColor(DARK_BG);
        getWindow().setNavigationBarColor(DARK_BG);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            getWindow().setNavigationBarContrastEnforced(false);
        }

        webView = new WebView(this);
        webView.setBackgroundColor(DARK_BG);
        // 去掉系统过度滚动光效；不强制额外离屏层，避免中端 GPU 上多层大纹理合成。
        webView.setOverScrollMode(View.OVER_SCROLL_NEVER);
        webView.setVerticalScrollBarEnabled(false);
        webView.setHorizontalScrollBarEnabled(false);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(true);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        settings.setTextZoom(100);
        settings.setUserAgentString(settings.getUserAgentString() + " XianyingAndroid/" + VERSION_NAME);

        boolean debuggable = (getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0;
        WebView.setWebContentsDebuggingEnabled(debuggable);

        webView.addJavascriptInterface(new NativeBridge(), "XianyingAndroid");
        webView.setWebViewClient(new LocalContentClient());
        webView.setWebChromeClient(new LocalChromeClient());
        // 根容器与 WebView 都接收标准跨应用拖放；根容器先消费，避免 Chromium 内部拖拽处理吞掉 vivo 超级拖放。
        FrameLayout dragRoot = new FrameLayout(this);
        dragRoot.setBackgroundColor(DARK_BG);
        dragRoot.addView(webView, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        dragRoot.setOnDragListener((view, event) -> handleDragEvent(event));
        webView.setOnDragListener((view, event) -> handleDragEvent(event));
        setContentView(dragRoot);

        handleIncomingIntent(getIntent());
        if (savedInstanceState != null) webView.restoreState(savedInstanceState);
        else webView.loadUrl(HOME_URL);
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleIncomingIntent(intent);
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        if (webView != null) webView.saveState(outState);
        super.onSaveInstanceState(outState);
    }

    @Override
    public void onConfigurationChanged(Configuration newConfig) {
        super.onConfigurationChanged(newConfig);
        // 固定竖屏；若分屏/折叠屏等系统路径短暂给出横屏配置，立即重新声明竖屏请求。
        if (newConfig.orientation != Configuration.ORIENTATION_PORTRAIT) {
            setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_PORTRAIT);
        }
        if (webView != null) {
            webView.requestLayout();
            webView.invalidate();
        }
    }

    @Override
    protected void onPause() {
        if (webView != null) {
            // 退到后台时暂停 WebView 的计时器/动画，避免持续占用 CPU。
            webView.onPause();
            webView.pauseTimers();
        }
        super.onPause();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null) {
            webView.resumeTimers();
            webView.onResume();
        }
    }

    @Override
    protected void onDestroy() {
        for (DragAndDropPermissions permission : dragPermissions.values()) {
            try { permission.release(); } catch (Exception ignored) { /* already released */ }
        }
        dragPermissions.clear();
        try { networkPool.shutdownNow(); } catch (Exception ignored) { /* noop */ }
        synchronized (incomingImages) { incomingImages.clear(); }
        if (filePathCallback != null) {
            filePathCallback.onReceiveValue(null);
            filePathCallback = null;
        }
        if (webView != null) {
            webView.removeJavascriptInterface("XianyingAndroid");
            webView.stopLoading();
            webView.setWebChromeClient(null);
            webView.setWebViewClient(new WebViewClient());
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }

    /**
     * 安卓返回键 / 全面屏侧滑返回：先让网页处理一层“取消或返回”，只有网页明确返回 false（已经在片单/推荐根界面）
     * 才开始“再返回一次退出”的计时。关闭弹层、退出抽片、取消选择、关侧栏都不会累计退出次数。
     */
    @Override
    public void onBackPressed() {
        if (backPending) return;
        if (webView == null) { finish(); return; }
        backPending = true;
        webView.evaluateJavascript(
            "(function(){try{return !!(window.XianyingBack && window.XianyingBack()===true);}catch(e){return false;}})()",
            value -> {
                backPending = false;
                if ("true".equals(value)) {
                    lastBackPress = 0L;
                    return;
                }
                long now = System.currentTimeMillis();
                if (now - lastBackPress < 2000L) {
                    lastBackPress = 0L;
                    finish();
                    return;
                }
                lastBackPress = now;
                Toast.makeText(this, "再滑一次返回退出 Photo", Toast.LENGTH_SHORT).show();
            }
        );
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode == REQ_FILE_CHOOSER) {
            if (filePathCallback != null) {
                Uri[] results = null;
                if (resultCode == RESULT_OK && data != null) {
                    if (data.getClipData() != null) {
                        int count = data.getClipData().getItemCount();
                        if (count > 0) {
                            results = new Uri[count];
                            for (int i = 0; i < count; i++) results[i] = data.getClipData().getItemAt(i).getUri();
                        }
                    } else if (data.getData() != null) {
                        results = new Uri[]{data.getData()};
                    }
                }
                filePathCallback.onReceiveValue(results);
                filePathCallback = null;
            }
            return;
        }
        super.onActivityResult(requestCode, resultCode, data);
    }

    /* ───────── 系统分享 / 超级拖放：原生接收，交给网页导入同一份本机片单 ───────── */

    /* ───────── 保存到本地相册：MediaStore 写入 Pictures/Photo，不覆盖原文件、不需要存储权限（Android 10+） ───────── */
    private String safeGalleryName(String rawName, String mime) {
        String name = rawName == null ? "Photo.jpg" : rawName.replaceAll("[\\\\/:*?\"<>|\\x00-\\x1f]", "_").trim();
        if (name.isEmpty()) name = "Photo";
        if (name.length() > 96) name = name.substring(0, 96);
        String lower = name.toLowerCase(Locale.ROOT);
        if (!(lower.endsWith(".jpg") || lower.endsWith(".jpeg") || lower.endsWith(".png") || lower.endsWith(".webp") || lower.endsWith(".gif") || lower.endsWith(".bmp"))) {
            String ext = "jpg";
            if ("image/png".equals(mime)) ext = "png";
            else if ("image/webp".equals(mime)) ext = "webp";
            else if ("image/gif".equals(mime)) ext = "gif";
            else if ("image/bmp".equals(mime) || "image/x-ms-bmp".equals(mime)) ext = "bmp";
            name = name + "." + ext;
        }
        return name;
    }

    /* 判断某个文件当前是否真的还在系统相册：优先按显示名 + 原始字节大小精确匹配，排除待发布与回收站条目。 */
    private String galleryImageStatusInternal(String rawName, long size) {
        JSONObject result = new JSONObject();
        try {
            String name = rawName == null ? "" : rawName.trim();
            if (name.isEmpty()) {
                result.put("ok", false);
                result.put("error", "empty_name");
                return result.toString();
            }
            if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) {
                result.put("ok", false);
                result.put("reason", "legacy_storage_requires_permission");
                return result.toString();
            }
            String selection = MediaStore.Images.Media.DISPLAY_NAME + " = ?";
            ArrayList<String> args = new ArrayList<>();
            args.add(name);
            if (size > 0) {
                selection += " AND " + MediaStore.Images.Media.SIZE + " = ?";
                args.add(String.valueOf(size));
            }
            selection += " AND " + MediaStore.Images.Media.IS_PENDING + " = 0";
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                selection += " AND " + MediaStore.Images.Media.IS_TRASHED + " = 0";
            }
            int count = 0;
            try (Cursor cursor = getContentResolver().query(
                    MediaStore.Images.Media.EXTERNAL_CONTENT_URI,
                    new String[]{MediaStore.Images.Media._ID},
                    selection,
                    args.toArray(new String[0]),
                    null)) {
                if (cursor != null) count = cursor.getCount();
            }
            result.put("ok", true);
            result.put("exists", count > 0);
            result.put("count", count);
            return result.toString();
        } catch (Exception e) {
            try {
                result.put("ok", false);
                result.put("error", e.getMessage() == null ? "gallery_query_failed" : e.getMessage());
            } catch (Exception ignored) { /* noop */ }
            return result.toString();
        }
    }

    private String saveImageToGalleryInternal(String rawName, String rawMime, String base64) {
        JSONObject result = new JSONObject();
        try {
            if (base64 == null || base64.isEmpty()) throw new IOException("图片内容为空");
            String payload = base64;
            int comma = payload.indexOf(',');
            if (comma >= 0 && payload.startsWith("data:")) payload = payload.substring(comma + 1);
            byte[] bytes = Base64.decode(payload, Base64.DEFAULT);
            if (bytes == null || bytes.length == 0) throw new IOException("图片内容为空");
            String mime = rawMime == null ? "" : rawMime.trim().toLowerCase(Locale.ROOT);
            if (!mime.startsWith("image/")) mime = "image/jpeg";
            String name = safeGalleryName(rawName, mime);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                ContentValues values = new ContentValues();
                values.put(MediaStore.Images.Media.DISPLAY_NAME, name);
                values.put(MediaStore.Images.Media.MIME_TYPE, mime);
                values.put(MediaStore.Images.Media.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/" + GALLERY_ALBUM);
                values.put(MediaStore.Images.Media.IS_PENDING, 1);
                Uri collection = MediaStore.Images.Media.EXTERNAL_CONTENT_URI;
                Uri uri = getContentResolver().insert(collection, values);
                if (uri == null) throw new IOException("无法在相册创建文件");
                try (OutputStream out = getContentResolver().openOutputStream(uri)) {
                    if (out == null) throw new IOException("无法打开相册输出流");
                    out.write(bytes);
                    out.flush();
                }
                ContentValues done = new ContentValues();
                done.put(MediaStore.Images.Media.IS_PENDING, 0);
                getContentResolver().update(uri, done, null, null);
                result.put("ok", true);
                result.put("uri", uri.toString());
                result.put("name", name);
                result.put("bucket", "Pictures/" + GALLERY_ALBUM);
                return result.toString();
            }
            if (checkSelfPermission(android.Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED) {
                result.put("ok", false);
                result.put("error", "permission_denied");
                return result.toString();
            }
            File dir = new File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_PICTURES), GALLERY_ALBUM);
            if (!dir.exists() && !dir.mkdirs()) throw new IOException("无法创建相册目录");
            File outFile = new File(dir, name);
            int suffix = 1;
            String stem = name.replaceFirst("\\.[^.]+$", "");
            String ext = name.contains(".") ? name.substring(name.lastIndexOf('.')) : ".jpg";
            while (outFile.exists()) outFile = new File(dir, stem + "_" + (suffix++) + ext);
            try (FileOutputStream out = new FileOutputStream(outFile)) { out.write(bytes); out.flush(); }
            MediaScannerConnection.scanFile(this, new String[]{outFile.getAbsolutePath()}, new String[]{mime}, null);
            result.put("ok", true);
            result.put("uri", Uri.fromFile(outFile).toString());
            result.put("name", outFile.getName());
            result.put("bucket", "Pictures/" + GALLERY_ALBUM);
            return result.toString();
        } catch (Exception e) {
            try {
                result.put("ok", false);
                result.put("error", e.getMessage() == null ? "保存失败" : e.getMessage());
            } catch (Exception ignored) { /* noop */ }
            return result.toString();
        }
    }

    private void handleIncomingIntent(Intent intent) {
        if (intent == null) return;
        String action = intent.getAction();
        boolean isSend = Intent.ACTION_SEND.equals(action) || Intent.ACTION_SEND_MULTIPLE.equals(action);
        if (!isSend && !Intent.ACTION_VIEW.equals(action)) return;
        LinkedHashSet<Uri> uris = new LinkedHashSet<>();
        collectIntentUris(intent, uris);
        List<String> added = queueIncomingUris(uris, intent.getType(), null);
        // 消费掉这次 Intent，避免进程重建/配置恢复时把同一批照片重复导入。
        try {
            intent.setAction(Intent.ACTION_MAIN);
            intent.removeExtra(Intent.EXTRA_STREAM);
            intent.setClipData(null);
            intent.setData(null);
        } catch (Exception ignored) { /* 某些定制 ROM 的只读 Intent */ }
        if (!added.isEmpty()) {
            Toast.makeText(this, "已接收 " + added.size() + " 张图片，正在导入 Photo…", Toast.LENGTH_SHORT).show();
            notifyWebIncoming();
        }
    }

    @SuppressWarnings("deprecation")
    private void collectIntentUris(Intent intent, Set<Uri> uris) {
        if (intent == null || uris == null) return;
        try { if (intent.getData() != null) uris.add(intent.getData()); } catch (Exception ignored) { /* bad uri */ }
        try { collectClipUris(intent.getClipData(), uris); } catch (Exception ignored) { /* bad clip */ }
        collectStreamExtras(intent, uris);
    }

    @SuppressWarnings("deprecation")
    private void collectStreamExtras(Intent intent, Set<Uri> uris) {
        if (intent == null || uris == null) return;
        try {
            Uri single = intent.getParcelableExtra(Intent.EXTRA_STREAM);
            if (single != null) uris.add(single);
        } catch (Exception ignored) { /* EXTRA_STREAM may hold an ArrayList instead */ }
        try {
            ArrayList<Uri> many = intent.getParcelableArrayListExtra(Intent.EXTRA_STREAM);
            if (many != null) for (Uri uri : many) if (uri != null) uris.add(uri);
        } catch (Exception ignored) { /* not an ArrayList */ }
    }

    @SuppressWarnings("deprecation")
    private void collectClipUris(ClipData clip, Set<Uri> uris) {
        if (clip == null || uris == null) return;
        for (int i = 0; i < clip.getItemCount(); i++) {
            ClipData.Item item = clip.getItemAt(i);
            if (item == null) continue;
            try { if (item.getUri() != null) uris.add(item.getUri()); } catch (Exception ignored) { /* no uri */ }
            try {
                CharSequence text = item.getText();
                if (text != null) {
                    // 部分拖放来源用 text/uri-list 或换行拼接的 content:// 地址。
                    for (String line : text.toString().split("[\\r\\n\\s]+")) {
                        String s = line.trim();
                        if (s.startsWith("content://") || s.startsWith("file://")) {
                            try { uris.add(Uri.parse(s)); } catch (Exception ignored) { /* bad line */ }
                        } else if (s.startsWith("/")) {
                            // 个别文件管理器/拖放源用裸绝对路径放在 text/uri-list 中。
                            try { uris.add(Uri.fromFile(new File(s))); } catch (Exception ignored) { /* bad path */ }
                        }
                    }
                }
            } catch (Exception ignored) { /* no text */ }
            try {
                Intent inner = item.getIntent();
                if (inner != null) {
                    if (inner.getData() != null) uris.add(inner.getData());
                    collectClipUris(inner.getClipData(), uris);
                    collectStreamExtras(inner, uris);
                }
            } catch (Exception ignored) { /* no intent payload */ }
            try {
                CharSequence html = item.getHtmlText();
                if (html != null) collectUrisFromText(html.toString(), uris);
            } catch (Exception ignored) { /* no html payload */ }
        }
    }

    private void collectUrisFromText(String raw, Set<Uri> uris) {
        if (raw == null || uris == null) return;
        for (String token : raw.split("[\\r\\n\\s\"'<>]+")) {
            String s = token.trim();
            if (s.startsWith("content://") || s.startsWith("file://")) {
                try { uris.add(Uri.parse(s)); } catch (Exception ignored) { /* bad uri token */ }
            } else if (s.startsWith("/storage/") || s.startsWith("/mnt/")) {
                try { uris.add(Uri.fromFile(new File(s))); } catch (Exception ignored) { /* bad path token */ }
            }
        }
    }

    /** 部分定制 ROM 的拖放 Provider 不返回 MIME 或返回 application/octet-stream：直接读文件头识别 5 种支持格式。 */
    private String sniffImageMime(Uri uri) {
        InputStream in = null;
        try {
            in = getContentResolver().openInputStream(uri);
            if (in == null) return null;
            byte[] h = new byte[16];
            int n = 0;
            while (n < h.length) {
                int r = in.read(h, n, h.length - n);
                if (r < 0) break;
                n += r;
            }
            if (n >= 3 && (h[0] & 0xFF) == 0xFF && (h[1] & 0xFF) == 0xD8 && (h[2] & 0xFF) == 0xFF) return "image/jpeg";
            if (n >= 8 && (h[0] & 0xFF) == 0x89 && h[1] == 'P' && h[2] == 'N' && h[3] == 'G') return "image/png";
            if (n >= 6 && h[0] == 'G' && h[1] == 'I' && h[2] == 'F' && h[3] == '8') return "image/gif";
            if (n >= 2 && h[0] == 'B' && h[1] == 'M') return "image/bmp";
            if (n >= 12 && h[0] == 'R' && h[1] == 'I' && h[2] == 'F' && h[3] == 'F' && h[8] == 'W' && h[9] == 'E' && h[10] == 'B' && h[11] == 'P') return "image/webp";
            if (n >= 4 && ((h[0] == 'I' && h[1] == 'I' && h[2] == 0x2A && h[3] == 0) || (h[0] == 'M' && h[1] == 'M' && h[2] == 0 && h[3] == 0x2A))) return "image/x-adobe-dng";
            if (n >= 12 && h[4] == 'f' && h[5] == 't' && h[6] == 'y' && h[7] == 'p' && h[8] == 'c' && h[9] == 'r' && h[10] == 'x') return "image/x-canon-cr3";
        } catch (Exception ignored) { /* provider may not grant read yet */ } finally {
            if (in != null) { try { in.close(); } catch (Exception ignored) { /* noop */ } }
        }
        return null;
    }

    private boolean isImageUri(Uri uri) {
        if (uri == null) return false;
        String scheme = uri.getScheme();
        if (!"content".equals(scheme) && !"file".equals(scheme)) return false;
        String mime = null;
        try { mime = getContentResolver().getType(uri); } catch (Exception ignored) { /* provider unavailable */ }
        if (mime != null && mime.toLowerCase(Locale.ROOT).startsWith("image/")) return true;
        String byName = guessMimeFromName(uri);
        return byName != null && byName.startsWith("image/");
    }

    private boolean hasImageDrag(DragEvent event) {
        try {
            ClipDescription description = event.getClipDescription();
            boolean acceptsAnyMime = false;
            if (description != null) {
                for (int i = 0; i < description.getMimeTypeCount(); i++) {
                    String mime = description.getMimeType(i);
                    if (mime == null) continue;
                    String lower = mime.toLowerCase(Locale.ROOT);
                    if (lower.startsWith("image/")) return true;
                    if ("*/*".equals(lower) || lower.isEmpty()) acceptsAnyMime = true;
                }
            }
            ClipData clip = event.getClipData();
            if (clip != null) {
                for (int i = 0; i < clip.getItemCount(); i++) {
                    ClipData.Item item = clip.getItemAt(i);
                    if (item == null) continue;
                    Uri uri = item.getUri();
                    // 某些 OriginOS 超级拖放在 ACTION_DRAG_STARTED 时还没授予读取权限，getType 可能暂时失败：
                    // 只要剪贴板确实带了 content/file URI 或 uri-list，就先接收拖拽，ACTION_DROP 时再严格校验图片。
                    if (uri != null) {
                        if (isImageUri(uri)) return true;
                        String scheme = uri.getScheme();
                        if ("content".equals(scheme) || "file".equals(scheme)) return true;
                    }
                    try {
                        CharSequence text = item.getText();
                        if (text != null) {
                            String raw = text.toString();
                            if (raw.contains("content://") || raw.contains("file://") || raw.contains("/storage/")) return true;
                        }
                    } catch (Exception ignored) { /* no text payload */ }
                    try {
                        Intent inner = item.getIntent();
                        if (inner != null && (inner.getData() != null || inner.getClipData() != null)) return true;
                    } catch (Exception ignored) { /* no inner intent */ }
                }
            }
            if (acceptsAnyMime && clip != null) {
                try {
                    ClipDescription desc = event.getClipDescription();
                    if (desc != null && desc.hasMimeType(ClipDescription.MIMETYPE_TEXT_URILIST)) return true;
                } catch (Exception ignored) { /* malformed description */ }
            }
        } catch (Exception ignored) { /* ignore malformed drag payload */ }
        return false;
    }

    /** 接收相册分享、其他 App 的图片拖放（含 OriginOS 超级拖放的标准 content:// 图片）。 */
    private boolean handleDragEvent(DragEvent event) {
        if (event == null) return false;
        if (event.getAction() == DragEvent.ACTION_DRAG_STARTED) {
            activeDragClip = event.getClipData();
            activeDragDescription = event.getClipDescription();
            boolean accepted = hasImageDrag(event);
            int items = activeDragClip == null ? 0 : activeDragClip.getItemCount();
            Log.i(TAG, "drag started accepted=" + accepted + " items=" + items + " mime=" + (activeDragDescription == null ? "null" : activeDragDescription));
            return accepted;
        }
        if (event.getAction() == DragEvent.ACTION_DRAG_ENTERED) Log.i(TAG, "drag entered Photo window");
        switch (event.getAction()) {
            case DragEvent.ACTION_DRAG_ENTERED:
            case DragEvent.ACTION_DRAG_LOCATION:
                return true;
            case DragEvent.ACTION_DROP: {
                LinkedHashSet<Uri> uris = new LinkedHashSet<>();
                ClipData clip = event.getClipData() != null ? event.getClipData() : activeDragClip;
                try { collectClipUris(clip, uris); } catch (Exception ignored) { /* bad clip */ }
                DragAndDropPermissions permission = null;
                try { permission = requestDragAndDropPermissions(event); } catch (Exception ignored) { /* temporary grant may already be enough */ }
                Log.i(TAG, "drop uris=" + uris.size() + " dragPermission=" + (permission != null));
                if (uris.isEmpty()) {
                    if (permission != null) { try { permission.release(); } catch (Exception ignored) { /* noop */ } }
                    return false;
                }
                String hint = null;
                try {
                    ClipDescription desc = event.getClipDescription() != null ? event.getClipDescription() : activeDragDescription;
                    if (desc != null && desc.getMimeTypeCount() > 0) hint = desc.getMimeType(0);
                } catch (Exception ignored) { /* no hint */ }
                List<String> added = queueIncomingUris(uris, hint, permission);
                if (added.isEmpty()) {
                    if (permission != null) { try { permission.release(); } catch (Exception ignored) { /* noop */ } }
                    Log.i(TAG, "drop rejected: no supported image uri");
                    return false;
                }
                Log.i(TAG, "drop queued=" + added.size());
                Toast.makeText(this, "已拖入 " + added.size() + " 张图片，正在导入 Photo…", Toast.LENGTH_SHORT).show();
                notifyWebIncoming();
                return true;
            }
            case DragEvent.ACTION_DRAG_ENDED:
                activeDragClip = null;
                activeDragDescription = null;
                return true;
            default:
                return false;
        }
    }

    private void tryPersistPermission(Uri uri) {
        if (!"content".equals(uri.getScheme())) return;
        try { getContentResolver().takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION); } catch (Exception ignored) { /* provider grants temporary access only */ }
    }

    private String guessMimeFromName(Uri uri) {
        try {
            String last = uri.getLastPathSegment();
            if (last == null) return null;
            int dot = last.lastIndexOf('.');
            if (dot < 0 || dot == last.length() - 1) return null;
            String ext = last.substring(dot + 1).toLowerCase(Locale.ROOT);
            String mime = android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext);
            if (mime != null) return mime;
            if (ext.equals("dng")) return "image/x-adobe-dng";
            if (ext.equals("cr2")) return "image/x-canon-cr2";
            if (ext.equals("cr3")) return "image/x-canon-cr3";
            if (ext.equals("nef") || ext.equals("nrw")) return "image/x-nikon-nef";
            if (ext.equals("arw")) return "image/x-sony-arw";
            if (ext.equals("orf")) return "image/x-olympus-orf";
            if (ext.equals("raf")) return "image/x-fujifilm-raf";
            if (ext.equals("rw2")) return "image/x-panasonic-rw2";
            if (ext.equals("heic")) return "image/heic";
            if (ext.equals("heif")) return "image/heif";
            if (ext.equals("avif")) return "image/avif";
        } catch (Exception ignored) { /* no extension */ }
        return null;
    }

    private static String extensionForMime(String mime) {
        String m = mime == null ? "" : mime.toLowerCase(Locale.ROOT);
        if (m.contains("png")) return "png";
        if (m.contains("webp")) return "webp";
        if (m.contains("gif")) return "gif";
        if (m.contains("dng")) return "dng";
        if (m.contains("cr2")) return "cr2";
        if (m.contains("cr3")) return "cr3";
        if (m.contains("nef") || m.contains("nrw")) return "nef";
        if (m.contains("arw")) return "arw";
        if (m.contains("orf")) return "orf";
        if (m.contains("raf")) return "raf";
        if (m.contains("rw2")) return "rw2";
        if (m.contains("heic")) return "heic";
        if (m.contains("heif")) return "heif";
        if (m.contains("avif")) return "avif";
        if (m.contains("bmp")) return "bmp";
        return "jpg";
    }

    private static boolean hasImageExtension(String name) {
        return name != null && name.matches("(?i).*\\.(jpe?g|png|webp|gif|bmp|dng|cr2|cr3|nef|nrw|arw|orf|raf|rw2|heic|heif|avif)$");
    }

    private static String sanitizeName(String name) {
        String cleaned = name == null ? "" : name.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "_").trim();
        if (cleaned.length() > 80) {
            int dot = cleaned.lastIndexOf('.');
            String ext = dot > 0 && cleaned.length() - dot <= 6 ? cleaned.substring(dot) : "";
            cleaned = cleaned.substring(0, Math.max(1, 80 - ext.length())).trim() + ext;
        }
        return cleaned.isEmpty() ? "分享照片" : cleaned;
    }

    private String queryDisplayName(Uri uri) {
        if (!"content".equals(uri.getScheme())) return null;
        Cursor cursor = null;
        try {
            cursor = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null);
            if (cursor != null && cursor.moveToFirst()) {
                int index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME);
                if (index >= 0) return cursor.getString(index);
            }
        } catch (Exception ignored) { /* provider doesn't expose display name */ } finally {
            if (cursor != null) { try { cursor.close(); } catch (Exception ignored) { /* noop */ } }
        }
        return null;
    }

    private List<String> queueIncomingUris(Collection<Uri> uris, String hint, DragAndDropPermissions dragPermission) {
        List<String> added = new ArrayList<>();
        if (uris == null || uris.isEmpty()) return added;
        synchronized (incomingImages) {
            for (Uri uri : uris) {
                if (uri == null || incomingImages.size() >= MAX_INCOMING_IMAGES) break;
                String scheme = uri.getScheme();
                if (!"content".equals(scheme) && !"file".equals(scheme)) continue;
                boolean duplicate = false;
                for (IncomingImage existing : incomingImages) { if (existing.uri.equals(uri)) { duplicate = true; break; } }
                if (duplicate) continue;
                String mime = null;
                try { mime = getContentResolver().getType(uri); } catch (Exception ignored) { /* fall through */ }
                if (mime == null || mime.trim().isEmpty() || "application/octet-stream".equalsIgnoreCase(mime)) {
                    String byName = guessMimeFromName(uri);
                    if (byName != null) mime = byName;
                }
                String currentLower = mime == null ? "" : mime.toLowerCase(Locale.ROOT);
                if (!currentLower.startsWith("image/") || "image/*".equals(currentLower)) {
                    String sniffed = sniffImageMime(uri);
                    if (sniffed != null) mime = sniffed;
                }
                if (mime == null || mime.endsWith("/*")) {
                    if (hint != null && hint.toLowerCase(Locale.ROOT).startsWith("image/") && !hint.endsWith("/*")) mime = hint;
                }
                String lower = mime == null ? "" : mime.toLowerCase(Locale.ROOT);
                if (!lower.startsWith("image/")) {
                    if (hint != null && hint.toLowerCase(Locale.ROOT).startsWith("image/")) mime = "image/jpeg";
                    else continue;
                }
                if (mime.endsWith("/*")) mime = "image/jpeg";
                tryPersistPermission(uri);
                String name = queryDisplayName(uri);
                if (name == null || name.trim().isEmpty()) {
                    name = "分享照片-" + (incomingImages.size() + 1);
                    String seg = uri.getLastPathSegment();
                    if (seg != null && seg.matches("(?i).*\\.(jpe?g|png|webp|gif|bmp|heic|heif|avif)$")) name = seg;
                }
                name = sanitizeName(name);
                if (!hasImageExtension(name)) name = name + "." + extensionForMime(mime);
                String id = "incoming-" + (++incomingSeq);
                incomingImages.add(new IncomingImage(id, uri, name, mime));
                if (dragPermission != null) dragPermissions.put(id, dragPermission);
                added.add(id);
            }
        }
        return added;
    }

    private String incomingImagesJson() {
        JSONArray array = new JSONArray();
        synchronized (incomingImages) {
            for (IncomingImage image : incomingImages) {
                try {
                    JSONObject o = new JSONObject();
                    o.put("id", image.id);
                    o.put("name", image.name);
                    o.put("mime", image.mime);
                    o.put("url", "https://" + APP_HOST + "/incoming/" + image.id);
                    array.put(o);
                } catch (Exception ignored) { /* skip malformed entry */ }
            }
        }
        return array.toString();
    }

    private void ackIncomingImage(String id) {
        if (id == null) return;
        synchronized (incomingImages) {
            for (int i = 0; i < incomingImages.size(); i++) {
                if (id.equals(incomingImages.get(i).id)) { incomingImages.remove(i); break; }
            }
        }
        DragAndDropPermissions permission = dragPermissions.remove(id);
        if (permission != null && !dragPermissions.containsValue(permission)) {
            runOnUiThread(() -> { try { permission.release(); } catch (Exception ignored) { /* already released */ } });
        }
    }

    private void notifyWebIncoming() {
        runOnUiThread(() -> {
            if (pageReady && webView != null) {
                webView.evaluateJavascript("(function(){if(window.XianyingReceiveShared)window.XianyingReceiveShared();})()", null);
            }
        });
    }

    /** 提供给网页的少量原生能力；不暴露文件系统、任意 Intent 或任意 URL 请求。 */
    private class NativeBridge {
        @JavascriptInterface
        public boolean isStandaloneOnline() {
            return true;
        }

        @JavascriptInterface
        public void httpGetText(String requestId, String url, String headersJson, int timeoutMs) {
            if (requestId == null || requestId.isEmpty() || url == null) return;
            final int timeout = Math.max(3000, Math.min(30000, timeoutMs <= 0 ? 12000 : timeoutMs));
            networkPool.execute(() -> {
                String result = nativeHttpGetText(requestId, url, headersJson, timeout);
                runOnUiThread(() -> {
                    if (webView == null) return;
                    try {
                        webView.evaluateJavascript("window.__nativeHttpDone&&window.__nativeHttpDone(" + JSONObject.quote(result) + ")", null);
                    } catch (Exception ignored) { /* page closed */ }
                });
            });
        }

        @JavascriptInterface
        public String getIncomingImages() {
            return incomingImagesJson();
        }

        @JavascriptInterface
        public void ackIncomingImage(String id) {
            MainActivity.this.ackIncomingImage(id);
        }

        @JavascriptInterface
        public String saveImageToGallery(String name, String mime, String base64) {
            return saveImageToGalleryInternal(name, mime, base64);
        }

        @JavascriptInterface
        public String getGalleryImageStatus(String name, long size) {
            return galleryImageStatusInternal(name, size);
        }
    }

    private class LocalChromeClient extends WebChromeClient {
        @Override
        public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) {
            if (filePathCallback != null) filePathCallback.onReceiveValue(null);
            filePathCallback = callback;
            try {
                Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("image/*");
                intent.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{
                    "image/jpeg", "image/png", "image/webp", "image/gif", "image/bmp", "image/x-ms-bmp",
                    "image/x-adobe-dng", "image/dng", "image/x-canon-cr2", "image/x-canon-cr3", "image/x-nikon-nef",
                    "image/x-sony-arw", "image/x-olympus-orf", "image/x-fujifilm-raf", "image/x-panasonic-rw2"
                });
                intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                startActivityForResult(Intent.createChooser(intent, "选择照片（常见图片与 RAW）"), REQ_FILE_CHOOSER);
                return true;
            } catch (Exception e) {
                filePathCallback = null;
                Toast.makeText(MainActivity.this, "没有可用的相册选择器", Toast.LENGTH_SHORT).show();
                return false;
            }
        }
    }

    private class LocalContentClient extends WebViewClient {
        @Override
        public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
            pageReady = false;
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            pageReady = true;
            if (!incomingImages.isEmpty()) {
                view.postDelayed(MainActivity.this::notifyWebIncoming, 160);
            }
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            // 所有内容都在本地壳中；外部链接不接管当前界面。
            return true;
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            return intercept(request.getUrl());
        }

        @SuppressWarnings("deprecation")
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, String url) {
            return intercept(Uri.parse(url));
        }
    }

    private WebResourceResponse intercept(Uri uri) {
        if (uri == null || !"https".equals(uri.getScheme()) || !APP_HOST.equals(uri.getHost())) return null;
        String path = uri.getPath();
        if (path == null) path = "/";
        if (path.startsWith("/incoming/")) return serveIncoming(path);
        if (path.startsWith("/api/")) return proxyApi(uri, path);
        return serveAsset(path);
    }

    /** 仅允许读取原生队列里已登记的分享/拖放图片；URL 里的 id 不能访问任意路径或任意文件。 */
    private WebResourceResponse serveIncoming(String path) {
        String id = path.substring("/incoming/".length());
        IncomingImage target = null;
        synchronized (incomingImages) {
            for (IncomingImage image : incomingImages) { if (image.id.equals(id)) { target = image; break; } }
        }
        if (target == null) return plainError(404, "Not Found");
        try {
            InputStream stream = getContentResolver().openInputStream(target.uri);
            if (stream == null) return plainError(404, "Not Found");
            return new WebResourceResponse(target.mime, null, 200, "OK", noStoreHeaders(), stream);
        } catch (Exception e) {
            return plainError(404, "Not Found");
        }
    }

    private WebResourceResponse serveAsset(String path) {
        if ("/".equals(path) || path.isEmpty()) path = "/index.html";
        if (path.contains("..") || path.contains("\\") || path.indexOf('\0') >= 0) return plainError(400, "Bad Request");
        String assetPath = "www" + path;
        String mime = mimeOf(path);
        try {
            InputStream stream = getAssets().open(assetPath);
            String encoding = isTextMime(mime) ? "utf-8" : null;
            return new WebResourceResponse(mime, encoding, stream);
        } catch (IOException e) {
            return plainError(404, "Not Found");
        }
    }

    private static boolean isTextMime(String mime) {
        return mime.startsWith("text/") || mime.equals("application/javascript") || mime.equals("application/json")
            || mime.equals("application/manifest+json") || mime.equals("image/svg+xml");
    }

    private static String mimeOf(String path) {
        String p = path.toLowerCase(Locale.ROOT);
        if (p.endsWith(".html") || p.endsWith(".htm")) return "text/html";
        if (p.endsWith(".css")) return "text/css";
        if (p.endsWith(".js") || p.endsWith(".mjs")) return "application/javascript";
        if (p.endsWith(".json")) return "application/json";
        if (p.endsWith(".webmanifest")) return "application/manifest+json";
        if (p.endsWith(".svg")) return "image/svg+xml";
        if (p.endsWith(".png")) return "image/png";
        if (p.endsWith(".jpg") || p.endsWith(".jpeg")) return "image/jpeg";
        if (p.endsWith(".webp")) return "image/webp";
        if (p.endsWith(".gif")) return "image/gif";
        if (p.endsWith(".ico")) return "image/x-icon";
        if (p.endsWith(".woff2")) return "font/woff2";
        if (p.endsWith(".woff")) return "font/woff";
        if (p.endsWith(".ttf")) return "font/ttf";
        return "application/octet-stream";
    }

    /** Android WebResourceResponse 的 reasonPhrase 只接受可见 ASCII；本地中文错误说明放响应体，状态短语必须净化，否则会抛 IllegalArgumentException 使应用崩溃。 */
    private static String asciiReason(String raw, int code) {
        String fallback = code >= 400 ? "Error" : "OK";
        if (raw == null) return fallback;
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < raw.length() && out.length() < 80; i++) {
            char c = raw.charAt(i);
            if (c >= 32 && c <= 126) out.append(c);
        }
        String s = out.toString().trim();
        return s.isEmpty() ? fallback : s;
    }

    private static WebResourceResponse plainError(int code, String reason) {
        byte[] bytes = reason.getBytes(StandardCharsets.UTF_8);
        return new WebResourceResponse("text/plain", "utf-8", code, asciiReason(reason, code), noStoreHeaders(), new ByteArrayInputStream(bytes));
    }

    private static Map<String, String> noStoreHeaders() {
        Map<String, String> headers = new HashMap<>();
        headers.put("Cache-Control", "no-store");
        return headers;
    }

    private static String jsonError(String message) {
        String safe = message == null ? "未知错误" : message.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", " ").replace("\r", " ");
        return "{\"ok\":false,\"error\":\"" + safe + "\"}";
    }

    private static URL checkedHttpUrl(String raw) throws IOException {
        String s = raw == null ? "" : raw.trim();
        if (s.startsWith("//")) s = "https:" + s;
        URL url = new URL(s);
        String protocol = url.getProtocol() == null ? "" : url.getProtocol().toLowerCase(Locale.ROOT);
        if (!protocol.equals("http") && !protocol.equals("https")) throw new IOException("仅支持 http/https 地址");
        if (url.getHost() == null || url.getHost().isEmpty()) throw new IOException("网址缺少主机名");
        return url;
    }

    private static URL normalizeRemoteImageUrl(String raw) throws IOException {
        URL url = checkedHttpUrl(raw);
        String host = url.getHost() == null ? "" : url.getHost().toLowerCase(Locale.ROOT);
        Matcher m = Pattern.compile("^ts(\\d+)\\.(?:mm|explicit)\\.bing\\.net$").matcher(host);
        if (m.matches()) {
            String mapped = url.getProtocol() + "://tse" + m.group(1) + ".mm.bing.net" + (url.getFile() == null ? "" : url.getFile());
            return checkedHttpUrl(mapped);
        }
        return url;
    }

    /** 在手机自己的网络连接上读取小型文本响应（JSON/HTML），结果通过 window.__nativeHttpDone 回调页面。 */
    private String nativeHttpGetText(String requestId, String rawUrl, String headersJson, int timeoutMs) {
        JSONObject result = new JSONObject();
        HttpURLConnection connection = null;
        InputStream input = null;
        try {
            result.put("id", requestId);
            URL url = checkedHttpUrl(rawUrl);
            Map<String, String> headers = new HashMap<>();
            if (headersJson != null && !headersJson.trim().isEmpty()) {
                JSONObject custom = new JSONObject(headersJson);
                java.util.Iterator<String> keys = custom.keys();
                while (keys.hasNext()) {
                    String key = keys.next();
                    if (key == null || key.isEmpty() || key.equalsIgnoreCase("Host") || key.equalsIgnoreCase("Connection") || key.equalsIgnoreCase("Content-Length")) continue;
                    headers.put(key, custom.optString(key, ""));
                }
            }
            if (!headers.containsKey("User-Agent")) headers.put("User-Agent", BROWSER_UA + " XianyingAndroid/" + VERSION_NAME);
            if (!headers.containsKey("Accept-Language")) headers.put("Accept-Language", "zh-CN,zh;q=0.9,en;q=0.8,ja;q=0.7");
            if (!headers.containsKey("Accept")) headers.put("Accept", "*/*");
            for (int redirect = 0; redirect < 6; redirect++) {
                connection = (HttpURLConnection) url.openConnection();
                connection.setRequestMethod("GET");
                connection.setInstanceFollowRedirects(false);
                connection.setConnectTimeout(Math.min(timeoutMs, 8000));
                connection.setReadTimeout(timeoutMs);
                for (Map.Entry<String, String> entry : headers.entrySet()) connection.setRequestProperty(entry.getKey(), entry.getValue());
                int code = connection.getResponseCode();
                if (code == 301 || code == 302 || code == 303 || code == 307 || code == 308) {
                    String location = connection.getHeaderField("Location");
                    connection.disconnect(); connection = null;
                    if (location == null || location.isEmpty()) throw new IOException("重定向缺少地址");
                    url = checkedHttpUrl(new URL(url, location).toString());
                    continue;
                }
                result.put("status", code);
                String ctype = connection.getContentType();
                if (ctype == null) ctype = "";
                result.put("contentType", ctype);
                boolean ok = code >= 200 && code < 300;
                result.put("ok", ok);
                input = code >= 400 ? connection.getErrorStream() : connection.getInputStream();
                if (input == null) input = new ByteArrayInputStream(new byte[0]);
                if (!ok) {
                    result.put("error", "HTTP " + code);
                    result.put("body", "");
                    return result.toString();
                }
                ByteArrayOutputStream buffer = new ByteArrayOutputStream();
                byte[] chunk = new byte[16384];
                int total = 0, read;
                while ((read = input.read(chunk)) != -1) {
                    total += read;
                    if (total > MAX_TEXT_RESPONSE) throw new IOException("检索响应过大");
                    buffer.write(chunk, 0, read);
                }
                Charset charset = StandardCharsets.UTF_8;
                Matcher cm = Pattern.compile("(?i)charset=([a-zA-Z0-9_\\-]+)").matcher(ctype);
                if (cm.find()) {
                    try { charset = Charset.forName(cm.group(1)); } catch (Exception ignored) { /* fallback utf-8 */ }
                }
                result.put("body", new String(buffer.toByteArray(), charset));
                return result.toString();
            }
            throw new IOException("重定向次数过多");
        } catch (Exception e) {
            try {
                if (!result.has("id")) result.put("id", requestId == null ? "" : requestId);
                result.put("ok", false);
                String message = e.getMessage();
                if (message == null || message.isEmpty()) message = e.getClass().getSimpleName();
                result.put("error", message.length() > 180 ? message.substring(0, 180) : message);
            } catch (Exception ignored) { /* noop */ }
            return result.toString();
        } finally {
            try { if (input != null) input.close(); } catch (Exception ignored) { /* noop */ }
            try { if (connection != null) connection.disconnect(); } catch (Exception ignored) { /* noop */ }
        }
    }

    /**
     * 手机端独立联网图片代理：只允许公开 http/https 图片地址，由手机自己的网络直接获取，带目标站点 Referer 与移动浏览器 UA。
     * 页面里的同源 /api/image?url=... 由这里流式回给 WebView；不再依赖电脑上的 server.py。
     */
    private WebResourceResponse proxyApi(Uri uri, String path) {
        if (!"/api/image".equals(path)) {
            byte[] bytes = jsonError("当前版本使用手机端独立检索，无需电脑服务").getBytes(StandardCharsets.UTF_8);
            return new WebResourceResponse("application/json", "utf-8", 410, "Gone", noStoreHeaders(), new ByteArrayInputStream(bytes));
        }
        HttpURLConnection connection = null;
        try {
            String raw = uri.getQueryParameter("url");
            if (raw == null || raw.trim().isEmpty()) return plainError(400, "缺少图片地址");
            URL url = normalizeRemoteImageUrl(raw);
            for (int redirect = 0; redirect < 6; redirect++) {
                connection = (HttpURLConnection) url.openConnection();
                connection.setRequestMethod("GET");
                connection.setInstanceFollowRedirects(false);
                connection.setConnectTimeout(8000);
                connection.setReadTimeout(30000);
                connection.setRequestProperty("User-Agent", BROWSER_UA + " XianyingAndroid/" + VERSION_NAME);
                connection.setRequestProperty("Accept", "image/avif,image/webp,image/apng,image/*,*/*;q=0.8");
                connection.setRequestProperty("Accept-Language", "zh-CN,zh;q=0.9,en;q=0.8");
                connection.setRequestProperty("Referer", url.getProtocol() + "://" + url.getHost() + "/");
                int code = connection.getResponseCode();
                if (code == 301 || code == 302 || code == 303 || code == 307 || code == 308) {
                    String location = connection.getHeaderField("Location");
                    connection.disconnect(); connection = null;
                    if (location == null || location.isEmpty()) return plainError(502, "远端图片重定向无效");
                    url = normalizeRemoteImageUrl(new URL(url, location).toString());
                    continue;
                }
                if (code < 200 || code >= 300) {
                    connection.disconnect(); connection = null;
                    return plainError(code >= 400 ? code : 502, "远端图片不可用");
                }
                InputStream rawStream = connection.getInputStream();
                if (rawStream == null) { connection.disconnect(); return plainError(502, "远端图片为空"); }
                final HttpURLConnection toClose = connection;
                InputStream wrapped = new FilterInputStream(rawStream) {
                    @Override public void close() throws IOException { try { super.close(); } finally { toClose.disconnect(); } }
                };
                String contentType = connection.getContentType();
                if (contentType == null || contentType.trim().isEmpty()) contentType = "image/jpeg";
                String mime = contentType, charset = null;
                String[] parts = contentType.split(";");
                if (parts.length > 0) mime = parts[0].trim();
                for (int i = 1; i < parts.length; i++) {
                    String part = parts[i].trim();
                    if (part.toLowerCase(Locale.ROOT).startsWith("charset=")) charset = part.substring(8).trim();
                }
                String reason = connection.getResponseMessage();
                if (reason == null || reason.isEmpty()) reason = "OK";
                return new WebResourceResponse(mime, charset, code, asciiReason(reason, code), noStoreHeaders(), wrapped);
            }
            return plainError(502, "远端图片重定向次数过多");
        } catch (Exception e) {
            try { if (connection != null) connection.disconnect(); } catch (Exception ignored) { /* noop */ }
            return plainError(502, "手机网络无法加载这张图片");
        }
    }
}
