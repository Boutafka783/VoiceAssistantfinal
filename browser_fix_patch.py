#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Desktop site viewport, lighter page loading, blank download tabs, delete old downloads.
Run after browser_builder_patch.py. Safe to run twice."""
import sys
from pathlib import Path

ACT = Path("app/src/main/java/com/zevorix/assistant/BrowserActivity.kt")
MARK = "ZV-BROWSER-FIX V1"


def swap(s, old, new):
    if s.count(old) != 1:
        sys.exit("browser_fix_patch: anchor %r found %d times, expected 1" % (old, s.count(old)))
    return s.replace(old, new)


FUNCS = r'''    /* ZV-BROWSER-FIX V1 */
    private fun showOldFiles() {
        val names = mutableListOf<String>()
        val deleters = mutableListOf<() -> Unit>()
        try {
            if (android.os.Build.VERSION.SDK_INT >= 29) {
                val base = android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI
                contentResolver.query(base, arrayOf("_id", "_display_name"), null, null, "date_added DESC")?.use { c ->
                    while (c.moveToNext()) {
                        val uri = android.content.ContentUris.withAppendedId(base, c.getLong(0))
                        names.add(c.getString(1) ?: uri.toString())
                        deleters.add { contentResolver.delete(uri, null, null) }
                    }
                }
            }
            val dm = getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
            dm.query(DownloadManager.Query()).use { c ->
                while (c.moveToNext()) {
                    val id = c.getLong(c.getColumnIndexOrThrow(DownloadManager.COLUMN_ID))
                    val name = c.getString(c.getColumnIndexOrThrow(DownloadManager.COLUMN_TITLE)) ?: continue
                    if (name !in names) { names.add(name); deleters.add { dm.remove(id) } }
                }
            }
            getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS)?.listFiles()?.forEach { f ->
                if (f.isFile && f.name !in names) { names.add(f.name); deleters.add { f.delete() } }
            }
        } catch (e: Exception) { }
        if (names.isEmpty()) {
            Toast.makeText(this, t("لا توجد ملفات", "No files"), Toast.LENGTH_SHORT).show()
            return
        }
        val picked = BooleanArray(names.size)
        AlertDialog.Builder(this)
            .setTitle(t("اختر الملفات التي تريد حذفها", "Choose files to delete"))
            .setMultiChoiceItems(names.toTypedArray(), picked) { _, i, on -> picked[i] = on }
            .setPositiveButton(t("حذف", "Delete")) { _, _ ->
                var done = 0
                var failed = 0
                for (i in picked.indices) if (picked[i]) {
                    try { deleters[i](); done++ } catch (e: Exception) { failed++ }
                }
                Toast.makeText(this, t("حُذف: $done ، تعذر: $failed", "Deleted: $done, failed: $failed"), Toast.LENGTH_LONG).show()
            }
            .setNegativeButton(t("إلغاء", "Cancel"), null)
            .show()
    }

    private fun setDesktop(tab: Tab, on: Boolean) {
'''


def main():
    s = ACT.read_text(encoding="utf-8")
    if MARK in s:
        return
    # desktop site: the page's own viewport tag keeps the mobile layout, so override it
    s = swap(s, "                tab.title = view.title ?: tab.url\n",
             "                tab.title = view.title ?: tab.url\n"
             "                if (tab.desktop) view.evaluateJavascript(\n"
             "                    \"(function(){var m=document.querySelector('meta[name=viewport]');\" +\n"
             "                    \"if(!m){m=document.createElement('meta');m.name='viewport';document.head.appendChild(m)}\" +\n"
             "                    \"m.content='width=1280, initial-scale='+(screen.width/1280)})()\", null)\n")
    # disk flush on every page stalls the UI; onPause already flushes
    s = swap(s, "                CookieManager.getInstance().flush()\n            }\n\n            override fun onReceivedError",
             "            }\n\n            override fun onReceivedError")
    # a window opened only for a download stays blank: close it
    s = swap(s, "        w.setDownloadListener { dl, ua, cd, mime, _ -> download(dl, ua, cd, mime) }\n",
             "        w.setDownloadListener { dl, ua, cd, mime, _ ->\n"
             "            download(dl, ua, cd, mime)\n"
             "            if (w.copyBackForwardList().size == 0 && tabs.size > 1) w.post {\n"
             "                val i = tabs.indexOfFirst { it.web === w }\n"
             "                if (i >= 0) closeTab(i)\n"
             "            }\n"
             "        }\n"
             "        w.setRendererPriorityPolicy(WebView.RENDERER_PRIORITY_IMPORTANT, true)\n")
    # menu item
    s = swap(s, 't("بناء تطبيق على GitHub", "Build an app on GitHub")\n',
             't("بناء تطبيق على GitHub", "Build an app on GitHub"),\n'
             '            t("حذف الملفات المنزّلة", "Delete downloaded files")\n')
    s = swap(s, "                    3 -> showBookmarks()\n",
             "                    10 -> showOldFiles()\n                    3 -> showBookmarks()\n")
    s = swap(s, "    private fun setDesktop(tab: Tab, on: Boolean) {\n", FUNCS)
    ACT.write_text(s, encoding="utf-8")
    print(">> " + MARK + " applied")


if __name__ == "__main__":
    main()
