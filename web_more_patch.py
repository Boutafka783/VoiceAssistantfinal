#!/usr/bin/env python3
"""ZV-MORE V1: long/JS pages, ZIP import, library delete, loader address check. Run after web_pdf_patch.py."""
import sys
from pathlib import Path

PKG = Path("app/src/main/java/com/zevorix/assistant")
TEST = Path("app/src/androidTest/java/com/zevorix/assistant/ZvZipTest.kt")

def swap(s, old, new):
    if s.count(old) != 1:
        sys.exit("web_more: anchor not found: " + old[:60])
    return s.replace(old, new)

web, lib = PKG / "ZvWeb.kt", PKG / "ZvLibrary.kt"
w, l = web.read_text(encoding="utf-8"), lib.read_text(encoding="utf-8")
if "ZV-MORE" in w:
    print(">> MORE V1 already applied")
    sys.exit(0)

# 1) long pages: collect more text, answer in parts (#part=N / #find=word)
w = swap(w, r".join('\n').slice(0,1500);", r".join('\n').slice(0,8000);")
w = swap(w, ".trim().slice(0,1200);", ".trim().slice(0,20000);")
w = swap(w, r'else -> "SOURCE: $u\nDATE: ${java.time.LocalDate.now()}\n$text"',
         r'''isUrl -> "SOURCE: ${Uri.parse(u).host}\n" + ZvPdf.select(text, q.substringAfter('#', ""))
                            else -> "SOURCE: $u\nDATE: ${java.time.LocalDate.now()}\n$text"''')
# 2) give JavaScript pages 2 seconds before reading
w = swap(w, "view.evaluateJavascript(if (isUrl) PAGE else SEARCH) { raw ->",
         "/* ZV-MORE */ page.postDelayed({ if (!done) view.evaluateJavascript(if (isUrl) PAGE else SEARCH) { raw ->")
w = swap(w, "                        })\n                    }\n                }\n",
         "                        })\n                    } }, 2000)\n                }\n")
# 3) the loader may only reach public https addresses (runs off the UI thread)
w = swap(w, "                override fun onReceivedError(view: WebView, r: WebResourceRequest",
         '''                override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
                    val s = request.url.toString()
                    if (s.startsWith("data:") || s.startsWith("blob:") ||
                        runCatching { ZvLibrary.safe(java.net.URL(s)) }.getOrDefault(false)) return null
                    return WebResourceResponse("text/plain", "utf-8", java.io.ByteArrayInputStream(ByteArray(0)))
                }
                override fun onReceivedError(view: WebView, r: WebResourceRequest''')
# 4) "lib:manage" opens a delete dialog
w = swap(w, 'if (q == "lib:") return@runOnUiThread reply(id, ZvLibrary.list(activity))',
         '''if (q == "lib:") return@runOnUiThread reply(id, ZvLibrary.list(activity) + "\\n(to delete items: lib:manage)")
                if (q == "lib:manage") return@runOnUiThread ZvLibrary.manage(activity) { reply(id, it) }''')

l = swap(l, "private fun safe(u: URL)", "internal fun safe(u: URL)")
# 5) ZIP: the user picks one supported file, which then goes through the normal checks
start = l.index('                    val name = (Uri.parse(url).lastPathSegment')
end_mark = "page.evaluateJavascript(call) { raw -> save(a, url, name, bytes, raw, cancelled, reply) }\n"
end = l.index(end_mark) + len(end_mark)
l = l[:start] + r'''                    fun check(file: String, data: ByteArray) {
                        val name = file.substringAfterLast('/').replace(Regex("[^A-Za-z0-9._-]"), "_").takeLast(60)
                        val call = PARSE + "(" + JSONObject.quote(name) + ",'" + Base64.encodeToString(data, Base64.NO_WRAP) + "')"
                        page.evaluateJavascript(call) { raw -> save(a, url, name, data, raw, cancelled, reply) }
                    }
                    val file = Uri.parse(url).lastPathSegment ?: "file"
                    if (!file.lowercase().endsWith(".zip")) return@runOnUiThread check(file, bytes)
                    val items = runCatching { unzip(bytes) }.getOrDefault(emptyList())
                    if (items.isEmpty()) return@runOnUiThread stop("no supported file in ZIP")
                    AlertDialog.Builder(a).setTitle("ZIP")
                        .setItems(items.map { it.first }.toTypedArray()) { _, i ->
                            if (cancelled()) stop("cancelled") else check(items[i].first, items[i].second)
                        }
                        .setOnCancelListener { stop("user denied") }.show()
''' + l[end:]

l = swap(l, "    private fun index(a: Activity): JSONArray {", r'''    private val TYPES = setOf("stl", "urdf", "lib", "mod", "sub", "cir", "sp", "kicad_mod", "ifc")

    /** Read into memory only, so entry paths are never written to disk. */
    internal fun unzip(bytes: ByteArray): List<Pair<String, ByteArray>> {
        val found = mutableListOf<Pair<String, ByteArray>>()
        var seen = 0
        var total = 0
        java.util.zip.ZipInputStream(bytes.inputStream()).use { zip ->
            val buf = ByteArray(8192)
            while (found.size < 30 && seen++ < 200) {
                val entry = zip.nextEntry ?: break
                val out = java.io.ByteArrayOutputStream()
                while (true) {
                    val n = zip.read(buf)
                    if (n < 0) break
                    total += n
                    require(total <= 5 * MAX) { "ZIP too large" }
                    if (out.size() <= MAX) out.write(buf, 0, n)
                }
                if (!entry.isDirectory && out.size() <= MAX && entry.name.substringAfterLast('.').lowercase() in TYPES)
                    found.add(entry.name to out.toByteArray())
            }
        }
        return found
    }

    fun manage(a: Activity, reply: (String) -> Unit) {
        val ar = a.resources.configuration.locales[0].language == "ar"
        val all = index(a)
        val mine = (0 until all.length()).filter { all.getJSONObject(it).getString("workshop") == a.javaClass.simpleName }
        if (mine.isEmpty()) return reply("LIBRARY: empty")
        val names = mine.map { all.getJSONObject(it).run { getString("name") + " v" + optInt("version", 1) } }
        AlertDialog.Builder(a).setTitle(if (ar) "اختر مكوّنًا لحذفه" else "Choose a component to delete")
            .setItems(names.toTypedArray()) { _, i ->
                confirm(a, if (ar) "حذف؟" else "Delete?", names[i]) { yes ->
                    if (!yes) reply("ERROR: user cancelled") else reply(runCatching {
                        val fresh = index(a)
                        val sha = fresh.getJSONObject(mine[i]).getString("sha256")
                        fresh.remove(mine[i])
                        val dir = File(a.filesDir, "zv_library")
                        File(dir, "index.tmp").writeText(fresh.toString())
                        check(File(dir, "index.tmp").renameTo(File(dir, "index.json")))
                        if ((0 until fresh.length()).none { fresh.getJSONObject(it).getString("sha256") == sha }) File(dir, sha).delete()
                        "DELETED: " + names[i]
                    }.getOrElse { "ERROR: could not delete" })
                }
            }
            .setOnCancelListener { reply("ERROR: user cancelled") }.show()
    }

    private fun index(a: Activity): JSONArray {''')

lib.write_text(l, encoding="utf-8", newline="\n")
web.write_text(w, encoding="utf-8", newline="\n")
TEST.parent.mkdir(parents=True, exist_ok=True)
TEST.write_text('''package com.zevorix.assistant

import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

@RunWith(AndroidJUnit4::class)
class ZvZipTest {
    @Test fun keepsOnlySupportedFiles() {
        val out = java.io.ByteArrayOutputStream()
        ZipOutputStream(out).use { z ->
            for (n in listOf("a/part.mod", "run.sh", "readme.txt")) {
                z.putNextEntry(ZipEntry(n)); z.write("x".toByteArray()); z.closeEntry()
            }
        }
        assertEquals(listOf("a/part.mod"), ZvLibrary.unzip(out.toByteArray()).map { it.first })
    }
}
''', encoding="utf-8", newline="\n")
print(">> MORE V1 applied")
