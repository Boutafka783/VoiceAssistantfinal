#!/usr/bin/env python3
"""ZV-PHONE-FILES: الوكيل يحفظ ويستدعي المشاريع والملفات في Download/Zevorix. يُشغَّل بعد labs_state_patch.py."""
import sys
from pathlib import Path

DATA = Path("app/src/main/java/com/zevorix/assistant/data")
MARK = "ZV-PHONE-FILES"

KT = r'''package com.zevorix.assistant.data

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener
import java.io.File

/** ZV-PHONE-FILES: only the app's own folder, so no storage permission is needed. */
object PhoneFiles {
    private val GET = mapOf("circuit" to "serialize()", "mech" to "JSON.stringify(serialize())", "flight" to "window.ZVProject.get()",
        "arch" to "window.ZVProject.get()", "robot" to "window.ZVProject.get()")
    private fun setJs(lab: String, q: String) = when (lab) {
        "circuit" -> "(loadState(JSON.parse($q),false)!==false)&&(recompute(),scheduleSave(),true)"
        "mech" -> "loadScene(JSON.parse($q))!==false"
        else -> "window.ZVProject.set($q)"
    }

    private fun ok(info: String) = JSONObject().put("ok", true).put("info", info).toString()
    private fun fail(why: String) = JSONObject().put("ok", false).put("error", why).toString()
    private fun safe(n: String) = n.replace(Regex("[^\\p{L}\\p{N} ._-]"), "_").trim().take(60).ifBlank { "zevorix" }
    private fun legacy(c: Context) = File(c.getExternalFilesDir(Environment.DIRECTORY_DOCUMENTS), "Zevorix").apply { mkdirs() }

    /** name -> uri, newest first */
    private fun files(c: Context): List<Pair<String, Uri>> {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q)
            return legacy(c).listFiles().orEmpty().sortedByDescending { it.lastModified() }.map { it.name to Uri.fromFile(it) }
        val base = MediaStore.Downloads.EXTERNAL_CONTENT_URI
        val out = ArrayList<Pair<String, Uri>>()
        c.contentResolver.query(base, arrayOf(MediaStore.MediaColumns._ID, MediaStore.MediaColumns.DISPLAY_NAME),
            MediaStore.MediaColumns.RELATIVE_PATH + "=?", arrayOf("Download/Zevorix/"),
            MediaStore.MediaColumns.DATE_ADDED + " DESC")?.use {
            while (it.moveToNext()) out.add(it.getString(1) to Uri.withAppendedPath(base, it.getLong(0).toString()))
        }
        return out
    }

    /** Never overwrites: a repeated name gets a time stamp. */
    private fun write(c: Context, wanted: String, text: String): String {
        val taken = files(c).any { it.first == wanted }
        val name = if (taken) wanted.substringBeforeLast('.') + "_" + System.currentTimeMillis() / 1000 + "." + wanted.substringAfterLast('.') else wanted
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) File(legacy(c), name).writeText(text)
        else {
            val v = ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, name)
                put(MediaStore.MediaColumns.MIME_TYPE, "application/octet-stream")
                put(MediaStore.MediaColumns.RELATIVE_PATH, "Download/Zevorix/")
            }
            val uri = c.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v) ?: error("insert failed")
            c.contentResolver.openOutputStream(uri)!!.use { it.write(text.toByteArray()) }
        }
        return name
    }

    private fun read(c: Context, uri: Uri) = c.contentResolver.openInputStream(uri)!!.use { it.readBytes().toString(Charsets.UTF_8) }

    suspend fun run(c: Context, tool: String, args: JSONObject, labs: Map<String, String>): String {
        val lab = args.optString("lab")
        val name = safe(args.optString("name"))
        return when (tool) {
            "save_project" -> {
                val get = GET[lab] ?: return fail("this lab cannot be saved yet")
                val raw = LabStateRegistry.eval(lab, labs, "(function(){try{return $get}catch(e){return null}})()")
                val state = raw?.let { JSONTokener(it).nextValue() as? String } ?: return fail("open the lab first (open_lab), or there is no design yet")
                ok("saved as " + write(c, "$name.$lab.zvproj", state))
            }
            "open_project" -> {
                if (lab !in GET) return fail("this lab cannot be restored yet")
                val uri = files(c).firstOrNull { it.first == "$name.$lab.zvproj" }?.second ?: return fail("no such project, use list_files")
                val js = "(function(){try{return ${setJs(lab, JSONObject.quote(read(c, uri)))}}catch(e){return false}})()"
                if (LabStateRegistry.eval(lab, labs, js) == "true") ok("project loaded") else fail("could not load, open the lab first (open_lab)")
            }
            "list_files" -> ok(JSONArray(files(c).take(40).map { it.first }).toString())
            "save_file" -> ok("saved as " + write(c, "$name.txt", args.optString("content")))
            "read_file" -> {
                val wanted = args.optString("name")
                val uri = files(c).firstOrNull { it.first == wanted }?.second ?: return fail("no such file, use list_files")
                ok(read(c, uri).take(3500))
            }
            else -> fail("unknown tool")
        }
    }
}
'''

def die(m): sys.exit("phone_files_patch: " + m)

def main():
    runner, reg = DATA / "AgentRunner.kt", DATA / "LabStateRegistry.kt"
    if not reg.is_file(): die("run labs_state_patch.py first")
    r, g = runner.read_text(encoding="utf-8"), reg.read_text(encoding="utf-8")
    if MARK in r: return print("already applied")

    def once(s, old, new):
        if s.count(old) != 1: die("anchor changed: " + old.strip()[:50])
        return s.replace(old, new)

    r = once(r, '            "read_lab" -> ', '            // ' + MARK + '\n'
             '            "save_project", "open_project", "list_files", "save_file", "read_file" -> PhoneFiles.run(ctx, tool, args, labs)\n'
             '            "read_lab" -> ')
    r = once(r, '            "lab_task" -> tr(lang, ', '            "open_project" -> tr(lang, "فتح المشروع يستبدل التصميم الحالي. هل تتابع؟", "Opening the project replaces the current design. Continue?")\n'
             '            "lab_task" -> tr(lang, ')
    head = "    /** [labs] maps the lab name"
    g = once(g, head, '''    /** ZV-PHONE-FILES: runs [js] in an open lab; null if the lab is not open. */
    suspend fun eval(lab: String, labs: Map<String, String>, js: String): String? {
        val cls = labs[lab] ?: return null
        for (attempt in 0 until 20) {
            val wv = open[cls]?.get()?.window?.decorView?.let { findWebView(it) }
            if (wv != null && evalJs(wv, "document.readyState") == "\\"complete\\"") return evalJs(wv, js)
            delay(250)
        }
        return null
    }

''' + head)
    runner.write_text(r, encoding="utf-8")
    reg.write_text(g, encoding="utf-8")
    (DATA / "PhoneFiles.kt").write_text(KT, encoding="utf-8")
    print(">> phone files and projects for the agent")

if __name__ == "__main__":
    main()
