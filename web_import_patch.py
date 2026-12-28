#!/usr/bin/env python3
"""ZV-IMPORT V1: component import into an app-private library. Run after web_bridge_v2_patch.py. Safe to run twice."""
import sys
from pathlib import Path

PKG = Path("app/src/main/java/com/zevorix/assistant")
JS = (Path(__file__).parent / "zv_parsers.js").read_text(encoding="utf-8")
assert "$" not in JS and '"""' not in JS

LIB = r'''package com.zevorix.assistant

import android.app.Activity
import android.app.AlertDialog
import android.net.Uri
import android.util.Base64
import android.webkit.WebView
import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener
import java.io.File
import java.net.HttpURLConnection
import java.net.InetAddress
import java.net.URL
import java.security.MessageDigest

/** ZV-IMPORT V1: files are stored as data only, never executed. */
object ZvLibrary {
    private const val MAX = 2 * 1024 * 1024
    private const val PARSE = """''' + "__JS__" + r'''"""

    private fun safe(u: URL): Boolean = u.protocol == "https" && u.userInfo == null &&
        InetAddress.getAllByName(u.host).none { it.isLoopbackAddress || it.isSiteLocalAddress || it.isLinkLocalAddress || it.isAnyLocalAddress }

    private fun fetch(start: String): ByteArray {
        var url = URL(start)
        repeat(4) {
            require(safe(url)) { "address not allowed" }
            val c = url.openConnection() as HttpURLConnection
            c.instanceFollowRedirects = false
            c.connectTimeout = 15000
            c.readTimeout = 15000
            try {
                if (c.responseCode in 300..399) url = URL(url, c.getHeaderField("Location"))
                else {
                    require(c.responseCode == 200) { "HTTP " + c.responseCode }
                    val out = java.io.ByteArrayOutputStream()
                    val buf = ByteArray(8192)
                    c.inputStream.use { s ->
                        while (true) {
                            val n = s.read(buf)
                            if (n < 0) break
                            require(out.size() + n <= MAX) { "file larger than 2 MB" }
                            out.write(buf, 0, n)
                        }
                    }
                    return out.toByteArray()
                }
            } finally { c.disconnect() }
        }
        error("too many redirects")
    }

    private fun index(a: Activity): JSONArray {
        val f = File(a.filesDir, "zv_library/index.json")
        return if (f.exists()) JSONArray(f.readText()) else JSONArray()
    }

    /** Only items approved for this workshop. */
    fun list(a: Activity): String {
        val all = index(a)
        val mine = (0 until all.length()).map { all.getJSONObject(it) }
            .filter { it.getString("workshop") == a.javaClass.simpleName }
        return if (mine.isEmpty()) "LIBRARY: empty" else
            "LIBRARY (untrusted data):\n" + mine.takeLast(8).joinToString("\n")
    }

    private fun confirm(a: Activity, title: String, msg: String, done: (Boolean) -> Unit) {
        AlertDialog.Builder(a).setTitle(title).setMessage(msg)
            .setPositiveButton(android.R.string.ok) { _, _ -> done(true) }
            .setNegativeButton(android.R.string.cancel) { _, _ -> done(false) }
            .setOnCancelListener { done(false) }.show()
    }

    fun import(a: Activity, page: WebView, url: String, cancelled: () -> Boolean, reply: (String) -> Unit) {
        val ar = a.resources.configuration.locales[0].language == "ar"
        fun stop(why: String) = reply("ERROR: $why")
        confirm(a, if (ar) "تنزيل ملف مكوّن للفحص؟" else "Download component file for checking?", url) { yes ->
            if (!yes || cancelled()) return@confirm stop("user denied or cancelled")
            Thread {
                val result = runCatching { fetch(url) }
                a.runOnUiThread {
                    val bytes = result.getOrNull()
                    if (a.isFinishing || cancelled()) return@runOnUiThread stop("cancelled")
                    if (bytes == null) return@runOnUiThread stop(result.exceptionOrNull()?.message ?: "download failed")
                    val name = (Uri.parse(url).lastPathSegment ?: "file").replace(Regex("[^A-Za-z0-9._-]"), "_").takeLast(60)
                    val call = PARSE + "(" + JSONObject.quote(name) + ",'" + Base64.encodeToString(bytes, Base64.NO_WRAP) + "')"
                    page.evaluateJavascript(call) { raw -> save(a, url, name, bytes, raw, cancelled, reply) }
                }
            }.start()
        }
    }

    private fun save(a: Activity, url: String, name: String, bytes: ByteArray, raw: String,
                     cancelled: () -> Boolean, reply: (String) -> Unit) {
        val ar = a.resources.configuration.locales[0].language == "ar"
        val info = runCatching { JSONObject(JSONTokener(raw).nextValue() as String) }.getOrNull()
        if (info == null || info.has("error")) return reply("ERROR: rejected: " + (info?.optString("error") ?: "unreadable"))
        val sha = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
        val ws = a.javaClass.simpleName
        val all = index(a)
        val same = (0 until all.length()).map { all.getJSONObject(it) }.filter { it.getString("workshop") == ws }
        same.firstOrNull { it.getString("sha256") == sha }?.let { return reply("ALREADY IN LIBRARY: $it") }
        val item = JSONObject().put("name", name).put("workshop", ws).put("type", info.getString("type"))
            .put("spec", info.getJSONObject("spec")).put("source", url).put("date", java.time.LocalDate.now().toString())
            .put("license", "unknown, check source").put("sha256", sha)
            .put("version", same.count { it.getString("name") == name } + 1)
        val shown = name + "\n" + url + "\n" + item.getJSONObject("spec").toString(1).take(700) +
            if (ar) "\nالرخصة غير معروفة: راجع المصدر." else "\nLicense unknown: check the source."
        confirm(a, if (ar) "إضافة إلى مكتبة هذه الورشة؟" else "Add to this workshop's library?", shown) { yes ->
            if (!yes || cancelled()) reply("ERROR: user denied or cancelled") else reply(runCatching {
                val dir = File(a.filesDir, "zv_library").apply { mkdirs() }
                File(dir, sha).writeBytes(bytes)
                val fresh = index(a).put(item)
                File(dir, "index.tmp").writeText(fresh.toString())
                check(File(dir, "index.tmp").renameTo(File(dir, "index.json")))
                "IMPORTED (untrusted data): $item"
            }.getOrElse { "ERROR: could not save" })
        }
    }
}
'''.replace("__JS__", JS)

web = PKG / "ZvWeb.kt"
s = web.read_text(encoding="utf-8")
if "ZvLibrary." not in s:
    anchor = "            val isUrl = q.startsWith(\"https://\")\n"
    if s.count(anchor) != 1:
        sys.exit("web_import: ZvWeb.kt V2 anchor not found")
    hook = '''            if (task !in cancelled && !activity.isFinishing) {
                if (q == "lib:") return@runOnUiThread reply(id, ZvLibrary.list(activity))
                if (q.startsWith("import:https://") && q.length <= 500)
                    return@runOnUiThread ZvLibrary.import(activity, page, q.removePrefix("import:"), { task in cancelled }) { reply(id, it) }
            }
'''
    (PKG / "ZvLibrary.kt").write_text(LIB, encoding="utf-8", newline="\n")
    web.write_text(s.replace(anchor, hook + anchor), encoding="utf-8", newline="\n")
print(">> IMPORT V1 applied")
