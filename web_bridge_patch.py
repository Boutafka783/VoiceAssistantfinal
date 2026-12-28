#!/usr/bin/env python3
"""WEB BRIDGE V1: يربط وكلاء ورش الميكانيكا والعمارة والطيران والروبوت ببحث داخلي مخفي (قراءة فقط).
(ورشة الدوائر لها جسرها الخاص: webLookup في circuit_agent_patch.py).
يُشغَّل آخراً بعد voice_agents_patch.py. آمن لإعادة التشغيل."""
import re, sys
from pathlib import Path

PKG = Path("app/src/main/java/com/zevorix/assistant")

HELPER = r'''package com.zevorix.assistant

import android.app.Activity
import android.app.AlertDialog
import android.net.Uri
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONObject
import org.json.JSONTokener

/** ZV-WEB-BRIDGE V1: read-only web search for the app's own lab pages. */
object ZvWeb {
    private const val READ = """(function(){return Array.from(document.querySelectorAll('.result')).slice(0,5).map(function(r){
        function t(q){var e=r.querySelector(q);return e?e.innerText.trim():''}
        return t('.result__title')+' | '+t('.result__url')+' | '+t('.result__snippet')}).join('\n').slice(0,1500)})()"""

    private class Bridge(private val activity: Activity, private val page: WebView) {
        private val allowed = mutableSetOf<String>()

        @JavascriptInterface
        fun search(task: String, id: String, query: String) = activity.runOnUiThread {
            val q = query.trim().take(100)
            if (activity.isFinishing || q.isEmpty()) return@runOnUiThread reply(id, "")
            if (task in allowed) return@runOnUiThread load(id, q)
            val ar = activity.resources.configuration.locales[0].language == "ar"
            AlertDialog.Builder(activity)
                .setTitle(if (ar) "السماح للوكيل بالبحث في الويب؟" else "Let the agent search the web?")
                .setMessage(q)
                .setPositiveButton(if (ar) "سماح" else "Allow") { _, _ -> allowed.add(task); load(id, q) }
                .setNegativeButton(if (ar) "رفض" else "Deny") { _, _ -> reply(id, "") }
                .setOnCancelListener { reply(id, "") }
                .show()
        }

        private fun reply(id: String, text: String) {
            if (activity.isDestroyed) return
            page.evaluateJavascript("window.onZvWebBridge&&window.onZvWebBridge(" +
                JSONObject.quote(id) + "," + JSONObject.quote(text) + ")", null)
        }

        private fun load(id: String, q: String) {
            val w = WebView(activity)
            w.settings.javaScriptEnabled = true
            w.settings.allowFileAccess = false
            w.settings.allowContentAccess = false
            var sent = false
            fun finish(text: String) {
                if (sent) return
                sent = true
                reply(id, text)
                page.post { w.destroy() }
            }
            w.webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean =
                    request.url.scheme != "https"

                override fun onPageFinished(view: WebView, url: String) {
                    if (sent) return
                    view.evaluateJavascript(READ) { raw ->
                        finish(try { JSONTokener(raw).nextValue() as? String ?: "" } catch (e: Exception) { "" })
                    }
                }
            }
            w.loadUrl("https://html.duckduckgo.com/html/?q=" + Uri.encode(q))
            page.postDelayed({ finish("") }, 18000)
        }
    }

    /** For the app's own lab pages only, never for web sites. Call before the page is loaded. */
    fun attach(activity: Activity, web: WebView) {
        web.addJavascriptInterface(Bridge(activity, web), "ZvWeb")
    }
}
'''

out = {}
for name in ("FlightSim", "MechSimulator", "Architecture", "RobotStudio"):
    path = PKG / (name + "Activity.kt")
    s = path.read_text(encoding="utf-8")
    if "ZvWeb.attach" in s:
        continue
    found = list(re.finditer(r'^([ \t]*)(\w+)\.addJavascriptInterface\(.*"Android"\)$', s, re.M))
    if len(found) != 1:
        sys.exit("web_bridge_patch: %sActivity: lab bridge found %d times" % (name, len(found)))
    m = found[0]
    line = "%scom.zevorix.assistant.ZvWeb.attach(this@%sActivity, %s)\n" % (m.group(1), name, m.group(2))
    out[path] = s[:m.start()] + line + s[m.start():]
for path, s in out.items():
    path.write_text(s, encoding="utf-8", newline="\n")
(PKG / "ZvWeb.kt").write_text(HELPER, encoding="utf-8", newline="\n")
print(">> WEB BRIDGE V1 applied")
