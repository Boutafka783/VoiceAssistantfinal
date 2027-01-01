#!/usr/bin/env python3
# ADMIN_TOOLS_V1: 3 taps = signer, 5 taps = dev panel, 7 taps = admin screen.
# Run AFTER zevorix_admin_patch.py. Safe to run twice.
import os, shutil, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
MAIN = os.path.join(ROOT, "app", "src", "main")
PKG = os.path.join(MAIN, "java", "com", "zevorix", "assistant")

def read(p):
    with open(p, encoding="utf-8") as f: return f.read()

def write(p, t):
    with open(p, "w", encoding="utf-8", newline="\n") as f: f.write(t)

def swap(p, old, new, mark):
    t = read(p)
    if mark in t: return
    if t.count(old) != 1: raise SystemExit("ADMIN_TOOLS: anchor not found in %s: %s" % (p, old[:60]))
    write(p, t.replace(old, new))

KOTLIN = r'''package com.zevorix.assistant

import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.util.Base64
import android.view.WindowManager
import android.webkit.*
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

/** ADMIN_TOOLS_V1: the owner's signer (bundled, offline) and the server's /dev/panel. No secrets in the APK. */
class AdminWebActivity : ComponentActivity() {
    private lateinit var web: WebView
    private var chooser: ValueCallback<Array<Uri>>? = null
    private var pending: ByteArray? = null
    private val saves = ArrayDeque<Pair<String, ByteArray>>()

    private val pick = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
        val d = r.data
        val clip = d?.clipData
        val uris = when {
            r.resultCode != Activity.RESULT_OK || d == null -> emptyArray<Uri>()
            clip != null -> Array(clip.itemCount) { clip.getItemAt(it).uri }
            else -> d.data?.let { arrayOf(it) } ?: emptyArray()
        }
        chooser?.onReceiveValue(uris); chooser = null
    }

    private val create = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { r ->
        val uri = r.data?.data
        val bytes = pending
        if (r.resultCode == Activity.RESULT_OK && uri != null && bytes != null) {
            val ok = runCatching { contentResolver.openOutputStream(uri)!!.use { it.write(bytes) } }.isSuccess
            Toast.makeText(this, if (ok) "تم الحفظ" else "تعذّر الحفظ", Toast.LENGTH_SHORT).show()
        }
        pending = null
        saveNext()
    }

    private fun saveNext() {
        if (pending != null) return
        val (name, bytes) = saves.removeFirstOrNull() ?: return
        pending = bytes
        create.launch(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType("application/octet-stream").putExtra(Intent.EXTRA_TITLE, name))
    }

    inner class Saver {
        @JavascriptInterface fun save(name: String, data: String) {
            val bytes = Base64.decode(data, Base64.DEFAULT)
            runOnUiThread { saves.addLast(name to bytes); saveNext() }
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        web = WebView(this)
        web.fitsSystemWindows = true
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.settings.allowFileAccess = false
        web.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(v: WebView, cb: ValueCallback<Array<Uri>>, p: FileChooserParams): Boolean {
                chooser?.onReceiveValue(null)
                chooser = cb
                pick.launch(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                    .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, p.mode == FileChooserParams.MODE_OPEN_MULTIPLE))
                return true
            }
        }
        setContentView(web)
        if (intent.getStringExtra("page") == "signer") openSigner() else openPanel(false)
    }

    private fun openSigner() {
        web.settings.blockNetworkLoads = true
        web.addJavascriptInterface(Saver(), "ZvSave")
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest) = true
        }
        // blob: links cannot be downloaded by a WebView, so keep each Blob and hand it to Saver.
        val hook = "<script>(function(){var m={},make=URL.createObjectURL;" +
            "URL.createObjectURL=function(b){var u=make.call(URL,b);m[u]=b;return u};" +
            "document.addEventListener('click',function(e){var a=e.target;if(!a.download||!m[a.href])return;e.preventDefault();" +
            "var r=new FileReader();r.onload=function(){ZvSave.save(a.download,r.result.split(',')[1]||'')};r.readAsDataURL(m[a.href])})})()</script>"
        val html = assets.open("zv_signer.html").bufferedReader().use { it.readText() }.replaceFirst("<head>", "<head>$hook")
        // https base = secure context, required by crypto.subtle
        web.loadDataWithBaseURL("https://signer.zevorix.invalid/", html, "text/html", "utf-8", null)
    }

    private fun openPanel(change: Boolean) {
        val prefs = getSharedPreferences("admin_stats", MODE_PRIVATE)
        val saved = prefs.getString("dev_base", "").orEmpty()
        if (change || saved.isBlank()) {
            val input = EditText(this)
            input.setText(saved)
            input.hint = "https://..."
            AlertDialog.Builder(this).setTitle("رابط خادم وكيل التطوير").setView(input).setCancelable(false)
                .setPositiveButton("فتح") { _, _ ->
                    var u = input.text.toString().trim().substringBefore("/dev/").trimEnd('/')
                    if (!u.contains("://")) u = "https://$u"
                    if (u.startsWith("https://") && u.length > 8) { prefs.edit().putString("dev_base", u).apply(); openPanel(false) }
                    else openPanel(true)
                }
                .setNegativeButton("إغلاق") { _, _ -> finish() }.show()
            return
        }
        val host = Uri.parse(saved).host
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(v: WebView, r: WebResourceRequest): Boolean {
                if (r.url.scheme == "https" && r.url.host == host) return false
                runCatching { startActivity(Intent(Intent.ACTION_VIEW, r.url)) }
                return true
            }
            override fun onReceivedError(v: WebView, r: WebResourceRequest, e: WebResourceError) {
                if (r.isForMainFrame) openPanel(true)
            }
        }
        web.loadUrl("$saved/dev/panel")
    }

    override fun onDestroy() {
        web.destroy()
        super.onDestroy()
    }
}
'''

BUTTONS = '''        listOf("panel" to "وكيل التطوير (5 نقرات)", "signer" to "توقيع التحديثات (3 نقرات)").forEach { (page, label) ->
            Button(onClick = { runCatching { ctx.startActivity(Intent(ctx, AdminWebActivity::class.java).putExtra("page", page)) } },
                modifier = Modifier.fillMaxWidth()) { Text(label) }
        }
'''

admin = os.path.join(PKG, "AdminStatsActivity.kt")
os.makedirs(os.path.join(MAIN, "assets"), exist_ok=True)
shutil.copyfile(os.path.join(ROOT, "zv_signer.html"), os.path.join(MAIN, "assets", "zv_signer.html"))
write(os.path.join(PKG, "AdminWebActivity.kt"), KOTLIN)
swap(os.path.join(MAIN, "AndroidManifest.xml"), "    </application>",
     '        <activity android:name=".AdminWebActivity" android:exported="false" android:windowSoftInputMode="adjustResize"\n'
     '            android:configChanges="orientation|screenSize|screenLayout|smallestScreenSize|keyboardHidden|uiMode" />\n    </application>',
     "AdminWebActivity")

# gesture: act only after a short pause, so that 3 and 5 are not swallowed on the way to 7
swap(admin, "    val ctx = LocalContext.current\n    return Modifier.pointerInput(Unit) {",
     "    val ctx = LocalContext.current\n    val scope = androidx.compose.runtime.rememberCoroutineScope()\n    return Modifier.pointerInput(Unit) {", "rememberCoroutineScope")
t = read(admin)
if "ADMIN_TAPS" not in t:
    a = t.index("        var count = 0\n        var first = 0L")
    b = t.index("private data class AdminSection")
    t = t[:a] + '''        var count = 0 // ADMIN_TAPS
        var last = 0L
        var job: kotlinx.coroutines.Job? = null
        awaitPointerEventScope {
            while (true) {
                val ev = awaitPointerEvent(PointerEventPass.Initial)
                val ch = ev.changes.firstOrNull() ?: continue
                if (ev.type == PointerEventType.Press && ch.position.y <= limit) {
                    val now = System.currentTimeMillis()
                    count = if (now - last > 700L) 1 else count + 1
                    last = now
                    job?.cancel()
                    val taps = count
                    job = scope.launch {
                        kotlinx.coroutines.delay(750L)
                        val next = when (taps) {
                            3 -> Intent(ctx, AdminWebActivity::class.java).putExtra("page", "signer")
                            5 -> Intent(ctx, AdminWebActivity::class.java).putExtra("page", "panel")
                            7 -> Intent(ctx, AdminStatsActivity::class.java)
                            else -> null
                        }
                        next?.let { runCatching { ctx.startActivity(it) } }
                    }
                }
            }
        }
    }
}

''' + t[b:]
    if "import kotlinx.coroutines.launch" not in t:
        t = t.replace("import org.json.JSONArray\n", "import kotlinx.coroutines.launch\nimport org.json.JSONArray\n", 1)
    write(admin, t)
swap(admin, "        licMsg?.let { Text(it) }\n", "        licMsg?.let { Text(it) }\n" + BUTTONS, "AdminWebActivity::class.java).putExtra(\"page\", page)")
print(">> Admin tools added: 3 taps signer, 5 taps dev panel, 7 taps admin.")
