#!/usr/bin/env python3
"""ZV-BROWSER-IMPORT V1: a component file downloaded in the in-app browser can go to a workshop library.
Run after web_more_patch.py. Safe to run twice."""
import re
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

# 5) agents may ask to open the visible browser; the user approves every address
web = PKG / "ZvWeb.kt"
w = web.read_text(encoding="utf-8")
w = swap(w, '            val isUrl = q.startsWith("https://")\n',
         r"""            if (task !in cancelled && !activity.isFinishing && q.startsWith("open:") && q.length <= 500)
                return@runOnUiThread openBrowser(id, q.removePrefix("open:").trim())
            val isUrl = q.startsWith("https://")
""")
w = swap(w, "        private fun audit(line: String) {", r"""        private fun openBrowser(id: String, target: String) {
            val url = when {
                target.isEmpty() -> null
                target.startsWith("https://") -> target.takeIf { safe(Uri.parse(it)) }
                target.contains("://") -> null
                else -> "https://www.google.com/search?q=" + Uri.encode(target)
            } ?: return reply(id, "ERROR: address not allowed")
            val ar = activity.resources.configuration.locales[0].language == "ar"
            fun deny() { audit("id=$id browser denied"); reply(id, "ERROR: user denied") }
            AlertDialog.Builder(activity)
                .setTitle(if (ar) "يريد الوكيل فتح متصفحك" else "The agent wants to open your browser")
                .setMessage(url)
                .setPositiveButton(if (ar) "افتح" else "Open") { _, _ ->
                    audit("id=$id browser opened ${Uri.parse(url).host}")
                    reply(id, "OPENED: the user now has the browser; stop here")
                    activity.startActivity(android.content.Intent(activity, BrowserActivity::class.java)
                        .addFlags(android.content.Intent.FLAG_ACTIVITY_REORDER_TO_FRONT)
                        .putExtra("url", url))
                }
                .setNegativeButton(if (ar) "رفض" else "Deny") { _, _ -> deny() }
                .setOnCancelListener { deny() }
                .show()
        }

        private fun audit(line: String) {""")

# 6) singleTask would close the open workshop when the browser is brought forward
manifest = Path("app/src/main/AndroidManifest.xml")
m = manifest.read_text(encoding="utf-8")
m, n = re.subn(r'(android:name="\.BrowserActivity"\s+android:launchMode=)"singleTask"', r'\1"singleTop"', m)
if n != 1:
    sys.exit("browser_import: BrowserActivity launchMode not found")
for kt in PKG.rglob("*.kt"):
    src = kt.read_text(encoding="utf-8")
    new = re.sub(r"(Intent\(\w+, (?:com\.zevorix\.assistant\.)?BrowserActivity::class\.java\))(?!\s*\.addFlags\(android\.content\.Intent\.FLAG_ACTIVITY_REORDER)",
                 r"\1.addFlags(android.content.Intent.FLAG_ACTIVITY_REORDER_TO_FRONT)", src)
    if new != src:
        kt.write_text(new, encoding="utf-8", newline="\n")
manifest.write_text(m, encoding="utf-8", newline="\n")
web.write_text(w, encoding="utf-8", newline="\n")

# 7) imported STL files become parts that can be placed in the mechanical workshop
w = swap(w, "        @JavascriptInterface\n        fun cancel(task: String)", """        @JavascriptInterface
        fun libraryParts(): String = ZvLibrary.parts(activity)

        @JavascriptInterface
        fun libraryData(sha: String): String = ZvLibrary.data(activity, sha)

        @JavascriptInterface
        fun libraryModels(): String = ZvLibrary.models(activity)

        @JavascriptInterface
        fun cancel(task: String)""")
l = swap(l, "    private fun index(a: Activity): JSONArray {", r"""    /** STL items of this workshop only. */
    private fun stl(a: Activity): List<JSONObject> = runCatching {
        val all = index(a)
        (0 until all.length()).map { all.getJSONObject(it) }
            .filter { it.getString("workshop") == a.javaClass.simpleName && it.getString("type") == "STL" }
    }.getOrDefault(emptyList())

    fun parts(a: Activity): String = JSONArray(stl(a).map {
        JSONObject().put("name", it.getString("name")).put("sha", it.getString("sha256"))
            .put("size", it.getJSONObject("spec").optJSONArray("size"))
    }).toString()

    fun data(a: Activity, sha: String): String = runCatching {
        if (stl(a).none { it.getString("sha256") == sha }) "" // only listed files can be read
        else Base64.encodeToString(File(a.filesDir, "zv_library/$sha").readBytes(), Base64.NO_WRAP)
    }.getOrDefault("")

    /** Text of this workshop's SPICE files, newest first. */
    fun models(a: Activity): String = runCatching {
        val all = index(a)
        JSONArray((all.length() - 1 downTo 0).map { all.getJSONObject(it) }
            .filter { it.getString("workshop") == a.javaClass.simpleName && it.getString("type") == "SPICE" }
            .take(20)
            .mapNotNull {
                val f = File(a.filesDir, "zv_library/" + it.getString("sha256"))
                if (!f.isFile || f.length() > 200_000) null
                else JSONObject().put("name", it.getString("name")).put("text", f.readText())
            }).toString()
    }.getOrDefault("[]")

    private fun index(a: Activity): JSONArray {""")

PARTS_JS = r"""<script>
/* ZV-PARTS V1: imported STL files drawn as their real outline (top view of the two largest sides). */
(function () {
  var cache = {};
  var ar = String(document.documentElement.lang || "ar").indexOf("en") !== 0;
  function triangles(b64) {
    var bin = atob(b64), n = bin.length, u = new Uint8Array(n), out = [], i, j;
    for (i = 0; i < n; i++) u[i] = bin.charCodeAt(i);
    var d = new DataView(u.buffer);
    if (n >= 84 && 84 + 50 * d.getUint32(80, true) === n) {
      for (var o = 84; o < n; o += 50) {
        var t = [];
        for (j = 0; j < 3; j++) { var q = o + 12 + 12 * j; t.push([d.getFloat32(q, true), d.getFloat32(q + 4, true), d.getFloat32(q + 8, true)]); }
        out.push(t);
      }
    } else {
      var m = bin.match(/vertex\s+\S+\s+\S+\s+\S+/g) || [];
      for (i = 0; i + 2 < m.length; i += 3) out.push([m[i], m[i + 1], m[i + 2]].map(function (l) { return l.split(/\s+/).slice(1).map(Number); }));
    }
    return out;
  }
  function sprite(sha) {
    if (cache.hasOwnProperty(sha)) return cache[sha];
    cache[sha] = null;
    try {
      var tri = triangles(window.ZvWeb.libraryData(sha));
      if (!tri.length) return null;
      var lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
      tri.forEach(function (t) { t.forEach(function (p) { for (var k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], p[k]); hi[k] = Math.max(hi[k], p[k]); } }); });
      var ext = [0, 1, 2].map(function (k) { return hi[k] - lo[k]; });
      var drop = ext.indexOf(Math.min.apply(null, ext));
      var ax = [0, 1, 2].filter(function (k) { return k !== drop; }), a = ax[0], b = ax[1];
      var big = Math.max(ext[a], ext[b]);
      if (!(big > 0)) return null;
      var c = document.createElement("canvas"); c.width = c.height = 256;
      var g = c.getContext("2d"), s = 252 / big;
      g.fillStyle = "#94a3b8"; g.strokeStyle = "#94a3b8"; g.lineWidth = 1;
      tri.forEach(function (t) {
        g.beginPath();
        t.forEach(function (p, i) {
          var x = 128 + (p[a] - (lo[a] + hi[a]) / 2) * s, y = 128 - (p[b] - (lo[b] + hi[b]) / 2) * s;
          if (i) g.lineTo(x, y); else g.moveTo(x, y);
        });
        g.closePath(); g.fill(); g.stroke();
      });
      cache[sha] = c;
    } catch (e) {}
    return cache[sha];
  }
  window.zvPartDraw = function (g, b) {
    var img = sprite(b.part);
    if (!img) return false;
    g.translate(b.x, b.y); g.rotate(b.angle || 0);
    g.drawImage(img, -b.size, -b.size, b.size * 2, b.size * 2);
    return true;
  };
  var fab = document.createElement("button"), panel = document.createElement("div");
  fab.id = "zvPartsFab"; fab.type = "button"; fab.textContent = ar ? "🧩 قطعي" : "🧩 My parts";
  fab.style.cssText = "position:fixed;left:10px;bottom:calc(env(safe-area-inset-bottom,0px) + 132px);z-index:2147482000;padding:8px 10px;border-radius:12px;border:1px solid #38bdf8;background:#075985;color:#fff";
  panel.id = "zvParts";
  panel.style.cssText = "display:none;position:fixed;left:10px;right:10px;top:15%;max-height:60%;overflow:auto;z-index:2147483647;background:#0f172a;color:#e2e8f0;border:1px solid #38bdf8;border-radius:12px;padding:10px";
  function button(text, run) {
    var e = document.createElement("button");
    e.type = "button"; e.textContent = text; e.onclick = run;
    e.style.cssText = "display:block;width:100%;margin:5px 0;padding:10px;border:0;border-radius:8px;background:#334155;color:#fff";
    panel.appendChild(e);
  }
  fab.onclick = function () {
    panel.textContent = "";
    var list = [];
    try { list = JSON.parse(window.ZvWeb.libraryParts()); } catch (e) {}
    if (!list.length) panel.appendChild(document.createTextNode(ar ? "لا توجد قطع STL بعد. نزّل ملفًا من المتصفح واختر «أضف إلى ورشة»." : "No STL parts yet. Download one in the browser and choose Add to a workshop."));
    list.forEach(function (p) {
      button(p.name + (p.size ? "  (" + p.size.join(" × ") + ")" : ""), function () {
        addBody("weight");
        var b = bodies[bodies.length - 1];
        b.part = p.sha; b.name = p.name; b.size = 30;
        delete cache[p.sha];
        panel.style.display = "none";
      });
    });
    button(ar ? "إغلاق" : "Close", function () { panel.style.display = "none"; });
    panel.style.display = "block";
  };
  document.body.appendChild(fab); document.body.appendChild(panel);
})();
</script>
"""
sim = Path("app/src/main/assets/mech_sim.html")
h = sim.read_text(encoding="utf-8")
h = swap(h, 'if (b.type === "ball") {\n      ctx.translate(b.x, b.y); ctx.rotate(b.angle);',
         'if (b.part && window.zvPartDraw && window.zvPartDraw(ctx, b)) {\n    } else if (b.type === "ball") {\n      ctx.translate(b.x, b.y); ctx.rotate(b.angle);')
h = swap(h, "name: b.name, side: b.side, robotBaseIndex: undefined };",
         "name: b.name, side: b.side, part: b.part, robotBaseIndex: undefined };")
h = swap(h, "b = mk(t, num(it.x, W / 2, 0, W), num(it.y, H / 2, 0, H), o);",
         "b = mk(t, num(it.x, W / 2, 0, W), num(it.y, H / 2, 0, H), o);\n"
         "    if (typeof it.part === \"string\" && /^[0-9a-f]{64}$/.test(it.part)) b.part = it.part;")
end = h.rfind("</body>")
if end < 0:
    sys.exit("browser_import: mech_sim.html has no </body>")
sim.write_text(h[:end] + PARTS_JS + h[end:], encoding="utf-8", newline="\n")

web.write_text(w, encoding="utf-8", newline="\n")
lib.write_text(l, encoding="utf-8", newline="\n")
browser.write_text(b, encoding="utf-8", newline="\n")
print(">> BROWSER IMPORT V1 applied")
