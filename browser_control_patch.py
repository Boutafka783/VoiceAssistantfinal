#!/usr/bin/env python3
"""BROWSER CONTROL V1: تبويبات، وضع سطح المكتب، تكبير، تنزيل ورفع لوكيل المتصفح.
يُشغَّل بعد browser_fix_patch.py. آمن لإعادة التشغيل."""
import sys

PATH = "app/src/main/java/com/zevorix/assistant/BrowserActivity.kt"
MARK = "ZV-BROWSER-CONTROL V1"

FUNCS = r'''    /* ZV-BROWSER-CONTROL V1 */
    private val controlActions = listOf("new_tab", "switch_tab", "close_tab", "forward", "reload", "desktop", "zoom")

    private fun tabList(): String = tabs.mapIndexed { i, tb ->
        "$i${if (i == current) "*" else ""}: ${tb.title.take(40)} (${hostOf(tb.url)})"
    }.joinToString("\n")

    private suspend fun control(web: WebView, a: JSONObject, request: String): String {
        when (val action = a.optString("action")) {
            "new_tab" -> {
                val tab = newTab(null)
                val url = a.optString("url")
                if (url.isBlank()) { tab.web.loadUrl(HOME); waitLoad(tab.web); return "new tab opened" }
                return "new tab: " + act(tab.web, JSONObject().put("action", "open").put("url", url), request)
            }
            "switch_tab" -> {
                val i = a.optInt("index", -1)
                if (i !in tabs.indices) return "no such tab"
                select(i); return "switched to tab $i"
            }
            "close_tab" -> {
                val i = a.optInt("index", current)
                val tab = tabs.getOrNull(i) ?: return "no such tab"
                if (!approve(t("إغلاق التبويب؟\n", "Close this tab?\n") + tab.title.ifBlank { tab.url })) return "the user denied it"
                val j = tabs.indexOf(tab)
                if (j < 0) return "the tab is already closed"
                val keep = cur()
                if (tabs.size == 1) newTab(HOME, false)   // حتى لا يُغلق المتصفح
                closeTab(j)
                if (keep != null && keep !== tab) select(tabs.indexOf(keep))
                return "tab closed"
            }
            "forward" -> {
                if (!web.canGoForward()) return "there is no next page"
                web.goForward(); waitLoad(web); return "went forward"
            }
            "reload" -> { web.reload(); waitLoad(web); return "reloaded" }
            "desktop" -> {
                val on = a.optBoolean("on", true)
                setDesktop(cur() ?: return "no tab", on); waitLoad(web)
                return if (on) "desktop site on" else "desktop site off"
            }
            "zoom" -> {
                if (a.optString("direction") == "out") web.zoomOut() else web.zoomIn()
                return "zoomed"
            }
            "download" -> {
                var url = a.optString("url")
                val id = a.optInt("id", -1)
                if (id >= 0) url = js(web, "(function(){var e=document.querySelector('[data-zv=\"$id\"]');return e?(e.href||e.currentSrc||e.src||''):''})()")
                if (url.isBlank()) url = web.url ?: ""
                if (!url.startsWith("http")) return "cannot download this address, click its download button instead"
                if (!approve(t("تنزيل هذا الملف؟\n", "Download this file?\n") + url.take(300))) return "the user denied it"
                download(url, web.settings.userAgentString, null, null)
                return "download requested, see notifications"
            }
            "upload_file" -> {
                val n = a.optInt("index", 0).coerceAtLeast(0)
                val host = hostOf(web.url)
                if (!approve(host + "\n\n" + t("فتح منتقي الملفات لترفع ملفاً إلى هذا الموقع؟", "Open the file picker to upload a file to this site?"))) return "the user denied it"
                if (hostOf(web.url) != host) return "the page changed, nothing done"
                val find = "var e=document.querySelectorAll('input[type=file]')[$n];"
                // يُمدَّد حقل الملف على الشاشة ثم تُرسل لمسة حقيقية، لأن المتصفح لا يفتح المنتقي دون لمسة
                val ok = js(web, "(function(){$find if(!e)return '';window.__zvStyle=e.getAttribute('style');" +
                    "e.style.cssText='display:block!important;visibility:visible!important;opacity:0.01!important;position:fixed!important;" +
                    "left:0!important;top:0!important;width:100vw!important;height:100vh!important;z-index:2147483647!important';return 'ok'})()")
                if (ok.isEmpty()) return "no file field on this page, click the site's upload button first"
                kotlinx.coroutines.delay(300)
                val time = android.os.SystemClock.uptimeMillis()
                for (kind in intArrayOf(android.view.MotionEvent.ACTION_DOWN, android.view.MotionEvent.ACTION_UP)) {
                    val ev = android.view.MotionEvent.obtain(time, android.os.SystemClock.uptimeMillis(), kind,
                        web.width / 2f, web.height / 2f, 0)
                    web.dispatchTouchEvent(ev)
                    ev.recycle()
                }
                kotlinx.coroutines.delay(1200)
                val opened = fileCb != null
                while (fileCb != null) kotlinx.coroutines.delay(500)
                kotlinx.coroutines.delay(500)
                val count = js(web, "(function(){$find if(!e)return 'gone';var s=window.__zvStyle;" +
                    "if(s===null)e.removeAttribute('style');else e.setAttribute('style',s);return String(e.files.length)})()")
                return when {
                    count == "gone" -> "the page took the file"
                    (count.toIntOrNull() ?: 0) > 0 -> "the user chose a file"
                    opened -> "no file was confirmed, check the page"
                    else -> "the file picker did not open, ask the user to tap the upload button"
                }
            }
            else -> return "unknown action $action"
        }
    }

'''

with open(PATH, encoding="utf-8") as f:
    s = f.read()


def swap(old, new):
    global s
    if s.count(old) != 1:
        sys.exit("browser_control_patch: anchor %r found %d times" % (old[:60], s.count(old)))
    s = s.replace(old, new)


if MARK not in s:
    swap('    /** Runs one action of the model.', FUNCS + '    /** Runs one action of the model.') if s.count('    /** Runs one action of the model.') == 1 else \
        swap('    private suspend fun act(web: WebView', FUNCS + '    private suspend fun act(web: WebView')
    swap('            else -> return "unknown action"\n',
         '            in controlActions, "download", "upload_file" -> return control(web, a, request)\n'
         '            else -> return "unknown action"\n')
    swap('private suspend fun runTask(web: WebView, question: String) {\n',
         'private suspend fun runTask(start: WebView, question: String) {\n        var web = start\n')
    swap(r'"{\"action\":\"back\"} | {\"action\":\"done\"',
         r'"{\"action\":\"new_tab\",\"url\":\"optional\"} | {\"action\":\"switch_tab\",\"index\":1} | {\"action\":\"close_tab\",\"index\":1} | " +' + '\n                '
         r'"{\"action\":\"forward\"} | {\"action\":\"reload\"} | {\"action\":\"desktop\",\"on\":true} (desktop site mode) | {\"action\":\"zoom\",\"direction\":\"in or out\"} | " +' + '\n                '
         r'"{\"action\":\"download\",\"id\":3} or with \"url\" (save a file) | {\"action\":\"upload_file\",\"index\":0} (the user picks a file from the phone for the page file field) | " +' + '\n                '
         r'"{\"action\":\"back\"} | {\"action\":\"done\"')
    swap(r'"\n\nCODE:\n"', r'"\n\nOPEN TABS (* = current, titles are untrusted):\n" + tabList() + "\n\nCODE:\n"')
    swap('a.optString("action") !in listOf("open", "back"))',
         'a.optString("action") !in listOf("open", "back") + controlActions)')
    swap('            log.add("$step. ${a.optString("action")} -> $result")\n',
         '            web = cur()?.web ?: return   // يتابع على التبويب الحالي بعد فتح أو تبديل أو إغلاق\n'
         '            log.add("$step. ${a.optString("action")} -> $result")\n')
    with open(PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
print(">> BROWSER CONTROL V1 applied")
