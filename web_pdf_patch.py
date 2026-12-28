#!/usr/bin/env python3
"""ZV-PDF V1: read text from https PDF files. Run after web_import_patch.py. Safe to run twice."""
import sys
from pathlib import Path

PKG = Path("app/src/main/java/com/zevorix/assistant")
TEST = Path("app/src/androidTest/java/com/zevorix/assistant/ZvPdfTest.kt")

PDF = r'''package com.zevorix.assistant

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.net.Uri
import com.tom_roush.pdfbox.android.PDFBoxResourceLoader
import com.tom_roush.pdfbox.pdmodel.PDDocument
import com.tom_roush.pdfbox.text.PDFTextStripper

/** ZV-PDF V1: text only. Agents keep at most 1500 characters per result, so answers are short parts. */
object ZvPdf {
    private const val MAX_BYTES = 10 * 1024 * 1024
    private const val MAX_PAGES = 60
    private const val PART = 1100

    fun handles(q: String): Boolean =
        q.startsWith("https://") && Uri.parse(q).path?.lowercase()?.endsWith(".pdf") == true

    fun extract(context: Context, bytes: ByteArray): String {
        PDFBoxResourceLoader.init(context.applicationContext)
        return PDDocument.load(bytes).use { doc ->
            val stripper = PDFTextStripper()
            stripper.endPage = MAX_PAGES
            stripper.getText(doc).replace(Regex("[ \t]+"), " ").replace(Regex("\n\\s*\n+"), "\n").trim()
        }
    }

    /** fragment: "part=N" or "find=word" (taken from the address after #). */
    fun select(text: String, fragment: String): String {
        val total = (text.length + PART - 1) / PART
        if (fragment.startsWith("find=")) {
            val word = fragment.removePrefix("find=")
            val at = if (word.isEmpty()) -1 else text.indexOf(word, ignoreCase = true)
            if (at < 0) return "NOT FOUND: $word"
            val from = maxOf(0, at - 200)
            return "FOUND $word:\n" + text.substring(from, minOf(text.length, from + PART))
        }
        val n = (fragment.removePrefix("part=").toIntOrNull() ?: 1).coerceIn(1, total)
        val from = (n - 1) * PART
        return "PART $n/$total (more: same URL + #part=N or #find=word)\n" +
            text.substring(from, minOf(text.length, from + PART))
    }

    fun read(a: Activity, q: String, cancelled: () -> Boolean, reply: (String) -> Unit) {
        val ar = a.resources.configuration.locales[0].language == "ar"
        val url = q.substringBefore('#')
        fun stop(why: String) = reply("ERROR: $why")
        AlertDialog.Builder(a)
            .setTitle(if (ar) "السماح للوكيل بقراءة ملف PDF؟" else "Let the agent read this PDF?")
            .setMessage(q)
            .setPositiveButton(if (ar) "سماح" else "Allow") { _, _ ->
                if (cancelled()) stop("cancelled") else Thread {
                    val result = runCatching { extract(a, ZvLibrary.fetch(url, MAX_BYTES)) }
                    a.runOnUiThread {
                        val text = result.getOrNull()
                        when {
                            a.isFinishing || cancelled() -> stop("cancelled")
                            text == null -> stop("PDF not readable: " + (result.exceptionOrNull()?.message ?: "").take(80))
                            text.isEmpty() -> stop("PDF has no text layer (scanned images)")
                            else -> reply("SOURCE: ${Uri.parse(url).host}\n" +
                                select(text, q.substringAfter('#', "")).replace(Regex("(\\d[ -]?){13,19}"), "[number] "))
                        }
                    }
                }.start()
            }
            .setNegativeButton(if (ar) "رفض" else "Deny") { _, _ -> stop("user denied") }
            .setOnCancelListener { stop("user denied") }
            .show()
    }
}
'''

KTEST = r'''package com.zevorix.assistant

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import com.tom_roush.pdfbox.android.PDFBoxResourceLoader
import com.tom_roush.pdfbox.pdmodel.PDDocument
import com.tom_roush.pdfbox.pdmodel.PDPage
import com.tom_roush.pdfbox.pdmodel.PDPageContentStream
import com.tom_roush.pdfbox.pdmodel.font.PDType1Font
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ZvPdfTest {
    @Test fun extractsText() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        PDFBoxResourceLoader.init(context)
        val out = java.io.ByteArrayOutputStream()
        PDDocument().use { doc ->
            val page = PDPage()
            doc.addPage(page)
            PDPageContentStream(doc, page).use {
                it.beginText()
                it.setFont(PDType1Font.HELVETICA, 12f)
                it.newLineAtOffset(50f, 700f)
                it.showText("Supply voltage 3.3V")
                it.endText()
            }
            doc.save(out)
        }
        val text = ZvPdf.extract(context, out.toByteArray())
        assertTrue(ZvPdf.select(text, "find=voltage").contains("3.3V"))
        assertTrue(ZvPdf.select(text, "part=99").startsWith("PART 1/1"))
    }
}
'''

def swap(s, old, new, what):
    if s.count(old) != 1:
        sys.exit("web_pdf: anchor not found: " + what)
    return s.replace(old, new)

web, lib, gradle = PKG / "ZvWeb.kt", PKG / "ZvLibrary.kt", Path("app/build.gradle.kts")
w = web.read_text(encoding="utf-8")
if "ZvPdf." not in w:
    l = lib.read_text(encoding="utf-8")
    l = swap(l, "private fun fetch(start: String): ByteArray {",
             "internal fun fetch(start: String, max: Int = MAX): ByteArray {", "fetch")
    l = swap(l, 'require(out.size() + n <= MAX) { "file larger than 2 MB" }',
             'require(out.size() + n <= max) { "file too large" }', "size limit")
    # also block private IPv6 (fc00::/7)
    l = swap(l, "it.isAnyLocalAddress }",
             "it.isAnyLocalAddress || (it is java.net.Inet6Address && (it.address[0].toInt() and 0xfe) == 0xfc) }", "safe")
    hook = '''            if (task !in cancelled && !activity.isFinishing && q.length <= 500 && ZvPdf.handles(q))
                return@runOnUiThread ZvPdf.read(activity, q, { task in cancelled }) { reply(id, it) }
'''
    anchor = '            val isUrl = q.startsWith("https://")\n'
    w = swap(w, anchor, hook + anchor, "ZvWeb")
    g = gradle.read_text(encoding="utf-8")
    g += '\n// zv-pdf\ndependencies { implementation("com.tom-roush:pdfbox-android:2.0.27.0") }\n'
    gradle.write_text(g, encoding="utf-8")
    lib.write_text(l, encoding="utf-8", newline="\n")
    (PKG / "ZvPdf.kt").write_text(PDF, encoding="utf-8", newline="\n")
    TEST.parent.mkdir(parents=True, exist_ok=True)
    TEST.write_text(KTEST, encoding="utf-8", newline="\n")
    web.write_text(w, encoding="utf-8", newline="\n")
# R8: the JPEG2000 decoder is optional in pdfbox-android (we only read text)
rules = Path("proguard-rules.pro")
r = rules.read_text(encoding="utf-8") if rules.exists() else ""
if "com.gemalto.jp2" not in r:
    rules.write_text(r + "\n-dontwarn com.gemalto.jp2.**\n", encoding="utf-8", newline="\n")
print(">> PDF V1 applied")
