# 显影 Android 壳不启用代码压缩；保留规则供以后开启 minify 时使用。
-keep class com.xianying.darkroom.** { *; }
-keepclassmembers class com.xianying.darkroom.MainActivity$NativeBridge {
    @android.webkit.JavascriptInterface <methods>;
}
