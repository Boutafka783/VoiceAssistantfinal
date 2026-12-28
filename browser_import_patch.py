#!/usr/bin/env python3
"""ZV-BROWSER-IMPORT V1: a component file downloaded in the in-app browser can go to a workshop library.
Run after web_more_patch.py. Safe to run twice."""
import sys
from pathlib import Path

PKG = Path("app/src/main/java/com/zevorix/assistant")
MARK = "ZV-BROWSER-IMPORT V1"


def swap(s, old, new, count=1):
    if s.count(old) != count:
        sys.exit("browser_import: anchor found %d times: %s" % (s.count(old), old.strip()[:60]))
    return s.replace(old, new)


lib, browser = PKG / "ZvLibrary.kt", PKG / "BrowserActivity.kt"
l, b = lib.read_text(encoding="utf-8"), browser.read_text(encoding="utf-8")
if MARK in l:
    print(">> BROWSER IMPORT V1 already applied")
    sys.exit(0)

# 1) fetch can send the browser's cookies, chosen again for every redirect hop
l = swap(l, "internal fun fetch(start: String, max: Int = MAX): ByteArray {",
         "internal fun fetch(start: String, max: Int = MAX, headers: (String) -> Map<String, String> = { emptyMap() }): ByteArray {")
l = swap(l, "            c.instanceFollowRedirects = false\n",
         "            c.instanceFollowRedirects = false\n"
         "            headers(url.toString()).forEach { (k, v) -> c.setRequestProperty(k, v) }\n")

# 2) save() takes the target workshop instead of always using the current screen
l = swap(l, "raw: String,\n                     cancelled: () -> Boolean, reply: (String) -> Unit) {",
         "raw: String,\n                     cancelled: () -> Boolean, reply: (String) -> Unit,\n"
         "                     ws: String = a.javaClass.simpleName) {")
l = swap(l, "        val ws = a.javaClass.simpleName\n        val all = index(a)\n", "        val all = index(a)\n")

# 3) entry point for the browser
l = swap(l, "    private fun index(a: Activity): JSONArray {", r'''    /* ZV-BROWSER-IMPORT V1 */
    fun extension(name: String) = name.substringAfterLast('.', "").lowercase()

    fun accepts(name: String) = extension(name) == "zip" || extension(name) in TYPES

    /** The user picks the workshop, then the file passes the same checks as an agent import.
     *  Parsing runs in a blank WebView of our own, never inside the web site. */
    fun fromBrowser(a: Activity, url: String, name: String, ua: String?, done: (String) -> Unit) {
        val ar = a.resources.configuration.locales[0].language == "ar"
        val ids = arrayOf("CircuitSimulatorActivity", "MechSimulatorActivity", "ArchitectureActivity",
            "FlightSimActivity", "RobotStudioActivity")
        val labels = if (ar) arrayOf("الإلكترونيات", "الميكانيك", "العمارة", "الطيران", "الروبوت")
            else arrayOf("Electronics", "Mechanical", "Architecture", "Flight", "Robot")
        val source = url.substringBefore('?').substringBefore('#') // links may carry private tokens
        AlertDialog.Builder(a).setTitle(if (ar) "أضف إلى أي ورشة؟" else "Add to which workshop?")
            .setItems(labels) { _, i ->
                done(if (ar) "جارٍ تنزيل الملف وفحصه…" else "Downloading and checking the file…")
                Thread {
                    val result = runCatching {
                        fetch(url) { hop ->
                            val h = mutableMapOf<String, String>()
                            android.webkit.CookieManager.getInstance().getCookie(hop)?.let { h["Cookie"] = it }
                            if (!ua.isNullOrBlank()) h["User-Agent"] = ua
                            h
                        }
                    }
                    a.runOnUiThread {
                        if (a.isFinishing || a.isDestroyed) return@runOnUiThread
                        val bytes = result.getOrNull()
                        if (bytes == null) done("ERROR: " + (result.exceptionOrNull()?.message ?: "download failed"))
                        else if (extension(name) != "zip") parse(a, source, name, bytes, ids[i], done)
                        else {
                            val items = runCatching { unzip(bytes) }.getOrDefault(emptyList())
                            if (items.isEmpty()) done("ERROR: no supported file in ZIP")
                            else AlertDialog.Builder(a).setTitle("ZIP")
                                .setItems(items.map { it.first }.toTypedArray()) { _, j ->
                                    parse(a, source, items[j].first, items[j].second, ids[i], done)
                                }.show()
                        }
                    }
                }.start()
            }
            .setNegativeButton(android.R.string.cancel, null).show()
    }

    private fun parse(a: Activity, source: String, file: String, data: ByteArray, ws: String, done: (String) -> Unit) {
        val name = file.substringAfterLast('/').replace(Regex("[^A-Za-z0-9._-]"), "_").takeLast(60)
        val call = PARSE + "(" + JSONObject.quote(name) + ",'" + Base64.encodeToString(data, Base64.NO_WRAP) + "')"
        val w = WebView(a)
        w.settings.javaScriptEnabled = true
        w.settings.allowFileAccess = false
        w.settings.allowContentAccess = false
        w.settings.blockNetworkLoads = true
        w.webViewClient = object : android.webkit.WebViewClient() {
            private var ran = false
            override fun onPageFinished(view: WebView, url: String) {
                if (ran) return
                ran = true
                view.evaluateJavascript(call) { raw ->
                    view.post { view.destroy() }
                    if (!a.isFinishing && !a.isDestroyed) save(a, source, name, data, raw, { false }, done, ws)
                }
            }
        }
        w.loadUrl("about:blank")
    }

    private fun index(a: Activity): JSONArray {''')

# 4) the browser offers it for supported files; "download" keeps the old behaviour
b = swap(b, "    private fun download(url: String, ua: String?, cd: String?, mime: String?) {\n",
         r'''    /* ZV-BROWSER-IMPORT V1 */
    private fun download(url: String, ua: String?, cd: String?, mime: String?) {
        val guessed = URLUtil.guessFileName(url, cd, mime)
        val fromPath = Uri.parse(url).lastPathSegment ?: ""
        val name = listOf(guessed, fromPath).firstOrNull { com.zevorix.assistant.ZvLibrary.accepts(it) }
        if (name == null || !url.startsWith("https://")) return systemDownload(url, ua, cd, mime)
        AlertDialog.Builder(this)
            .setTitle(name)
            .setPositiveButton(t("أضف إلى ورشة", "Add to a workshop")) { _, _ ->
                com.zevorix.assistant.ZvLibrary.fromBrowser(this, url, name, ua) {
                    val msg = when {
                        it.startsWith("IMPORTED") -> t("أضيف الملف إلى مكتبة الورشة", "Added to the workshop library")
                        it.startsWith("ALREADY") -> t("الملف موجود في المكتبة", "Already in the library")
                        else -> it.take(200)
                    }
                    Toast.makeText(this, msg, Toast.LENGTH_LONG).show()
                }
            }
            .setNeutralButton(t("تنزيل فقط", "Download only")) { _, _ -> systemDownload(url, ua, cd, mime) }
            .setNegativeButton(t("إلغاء", "Cancel"), null)
            .show()
    }

    private fun systemDownload(url: String, ua: String?, cd: String?, mime: String?) {
''')

lib.write_text(l, encoding="utf-8", newline="\n")
browser.write_text(b, encoding="utf-8", newline="\n")
print(">> BROWSER IMPORT V1 applied")
