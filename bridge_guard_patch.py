#!/usr/bin/env python3
"""Lab WebViews with app interfaces may only navigate to bundled pages. Run after web_import_patch.py."""
import re, sys
from pathlib import Path
PKG = Path("app/src/main/java/com/zevorix/assistant")
M = '''override fun shouldOverrideUrlLoading(view: android.webkit.WebView, request: android.webkit.WebResourceRequest): Boolean =
                !com.zevorix.assistant.ZvPolicy.appPage(request.url.toString()) /* ZV-GUARD */
            override fun shouldInterceptRequest(view: android.webkit.WebView, request: android.webkit.WebResourceRequest): android.webkit.WebResourceResponse? =
                if (com.zevorix.assistant.ZvPolicy.resource(request.url.toString(), request.isForMainFrame)) null
                else android.webkit.WebResourceResponse("text/plain", "utf-8", 204, "No Content", emptyMap<String, String>(), java.io.ByteArrayInputStream(ByteArray(0)))'''
(PKG / "ZvPolicy.java").write_text("package com.zevorix.assistant;\n" + Path("ZvPolicy.java").read_text(), encoding="utf-8")
for n in ("Security", "FlightSim", "MechSimulator", "Architecture", "RobotStudio"):
    f = next(PKG.rglob(n + "Activity.kt")); s = f.read_text(encoding="utf-8")
    if "ZV-GUARD" in s: continue
    s, c = re.subn(r'(webViewClient = )(?:android\.webkit\.)?WebViewClient\(\)', lambda m: m[1] + "object : android.webkit.WebViewClient() {\n" + M + "\n}", s)
    if not c:
        s, c = re.subn(r'webViewClient = object : (?:android\.webkit\.)?WebViewClient\(\) \{\n', lambda m: m[0] + M + "\n", s)
    if c != 1 or "fun shouldOverrideUrlLoading" not in s: sys.exit("bridge_guard: %s: %d clients" % (n, c))
    f.write_text(s, encoding="utf-8", newline="\n")
f = next(PKG.rglob("CircuitSimulatorActivity.kt")); s = f.read_text(encoding="utf-8")
if "ZV-GUARD" not in s:
    a = "override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {"
    if s.count(a) != 1: sys.exit("bridge_guard: Circuit client not found")
    f.write_text(s.replace(a, M.split("/* ZV-GUARD */")[1].strip() + " /* ZV-GUARD */\n" + a), encoding="utf-8", newline="\n")
g = Path("app/build.gradle.kts"); s = g.read_text(encoding="utf-8")
if "zv-androidtest" not in s:
    s += """
// zv-androidtest
android { defaultConfig { testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner" } }
dependencies {
    androidTestImplementation("androidx.test:core:1.5.0")
    androidTestImplementation("androidx.test:runner:1.5.2")
    androidTestImplementation("androidx.test.ext:junit:1.1.5")
}
"""
    g.write_text(s, encoding="utf-8")
for src, dst in (("ZvBridgeTest.kt", "app/src/androidTest/java/com/zevorix/assistant/ZvBridgeTest.kt"), ("zv_debug_manifest.xml", "app/src/debug/AndroidManifest.xml")):
    d = Path(dst); d.parent.mkdir(parents=True, exist_ok=True); d.write_text(Path(src).read_text(encoding="utf-8"), encoding="utf-8")
print(">> GUARD applied")
