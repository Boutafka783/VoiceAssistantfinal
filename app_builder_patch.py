# -*- coding: utf-8 -*-
"""
App Builder patch (phase 1, v3.1).

v3.1: also generates data/repository/AppBuilderRepository.kt (package com.zevorix.assistant.data.repository), which the
workflow checks for; it is the single access point to the phone storage and the server endpoints.

v3 additions: the screen now lives in its own file ui/screens/AppBuilderScreen.kt (package com.zevorix.assistant.ui.screens,
public fun AppBuilderScreen(onClose: () -> Unit = {})), which the CI workflow checks for after the patch. AppBuilderActivity.kt
only hosts it. The shared helpers (AbApp, AbStore, AbWebView, abDeviceId, abLicenseKey, AB_SERVER_URL) stay in
AppBuilderActivity.kt as `internal` declarations and are imported by the screen, so there are no duplicate names.

v2 additions: postJson also sends x-license-key / x-device-id as HTTP headers (they stay in the JSON body too), and
large-HTML / storage / WebView work is guarded against OutOfMemoryError and other Throwables (CancellationException is
always re-thrown), so low-memory devices do not crash.

Adds an "App Builder" screen: the user describes an app, the server builds it (POST /api/appbuilder/build, then polls
GET /api/appbuilder/status/:jobId and fetches GET /api/appbuilder/download/:jobId; GitHub Actions build_app.yml) and writes a
single-file HTML app, and it runs inside a locked-down WebView. Apps are stored on the phone and can be edited
(edit and the free-trial allowance have no server route in index.js: the client reports "editing unavailable" and shows no
allowance instead of calling POST /api/appbuilder/edit or POST /api/appbuilder/status). Usage rules live on the server
(index.js, block APPBUILDER_SERVER_V1):
  - the first app of every user is a FREE TRIAL (plus a couple of free edits),
  - after that the feature costs credits (deductCredits / failJob), without a license the server answers 402.

Run it AFTER code_studio_patch.py (it reuses its server URL and puts the menu item next to it). It also works without
Code Studio: the menu item then goes to the top of the settings menu.

Never deletes existing project files. New files: service/AppBuilderClient.kt, AppBuilderActivity.kt,
ui/screens/AppBuilderScreen.kt, data/repository/AppBuilderRepository.kt (if a previous run of this patch left an older copy, it is refreshed and the old one is
kept next to it as .bak).
Also creates res/xml/appbuilder_file_paths.xml (FileProvider paths).
Edits: AndroidManifest.xml (activity + INTERNET if missing, REQUEST_INSTALL_PACKAGES, FileProvider) and ui/MainScreen.kt (one menu item, marker
APP_BUILDER_MENU_V1). A one-time .bak backup of both is written before the first edit. Running the patch twice is safe.

Server URL order: env var APPBUILDER_SERVER_URL -> DEFAULT_SERVER_URL in CodeStudioActivity.kt -> any *.onrender.com
URL found in the app sources -> built-in default https://voiceassistantfinal-1.onrender.com
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

# Windows consoles often use a legacy code page; make the emoji in the messages below safe to print.
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

PKG = 'app/src/main/java/com/zevorix/assistant'
SERVICE_DIR = os.path.join(PKG, 'service')
SCREENS_DIR = os.path.join(PKG, 'ui', 'screens')
REPO_DIR = os.path.join(PKG, 'data', 'repository')
MANIFEST = 'app/src/main/AndroidManifest.xml'
MAIN_SCREEN = os.path.join(PKG, 'ui', 'MainScreen.kt')
MENU_MARKER = 'APP_BUILDER_MENU_V1'
CS_MENU_MARKER = 'CODE_STUDIO_MENU_V1'
MCU_MENU_MARKER = 'MCU_FLASH_MENU_V3'
DEFAULT_SERVER_URL = 'https://voiceassistantfinal-1.onrender.com'
URL_PATTERN = re.compile(r'^https?://[A-Za-z0-9._:-]+(/[A-Za-z0-9._~/-]*)?$')


def read(path):
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def write(path, text):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def fail(msg):
    print('❌ ERROR: ' + msg)
    sys.exit(1)


def backup_once(path):
    """Keep a one-time copy of a file before this patch edits it."""
    bak = path + '.bak'
    if os.path.exists(path) and not os.path.exists(bak):
        write(bak, read(path))


def write_generated(path, text):
    """Write one of this patch's own source files; keep the previous different version as .bak."""
    if os.path.exists(path):
        old = read(path)
        if old == text:
            return 'unchanged'
        write(path + '.bak', old)
        write(path, text)
        return 'updated'
    write(path, text)
    return 'created'


# ───────────────────────── 1. server URL ─────────────────────────
def clean_url(raw):
    """Turn whatever was found into a plain URL: strips Markdown links, brackets, quotes and trailing slashes."""
    s = (raw or '').strip()
    md = re.match(r'^\[([^\]]*)\]\(([^)]*)\)$', s)
    if md:
        s = (md.group(2) or md.group(1)).strip()
    s = s.strip('<>"\'` \t\r\n')
    s = s.strip('[]()')
    return s.rstrip('/')


def valid_url(url):
    return bool(url) and bool(URL_PATTERN.match(url))


def detect_server_url():
    env = clean_url(os.environ.get('APPBUILDER_SERVER_URL'))
    if valid_url(env):
        return env
    cs = os.path.join(PKG, 'CodeStudioActivity.kt')
    if os.path.exists(cs):
        try:
            m = re.search(r'DEFAULT_SERVER_URL\s*=\s*"([^"]+)"', read(cs))
        except Exception:
            m = None
        if m:
            found = clean_url(m.group(1))
            if valid_url(found):
                return found
    pat = re.compile(r'https://[A-Za-z0-9-]+\.onrender\.com')
    for root, _dirs, files in os.walk('app/src/main'):
        for fn in files:
            if not fn.endswith(('.kt', '.xml', '.json', '.properties')):
                continue
            if fn in ('AppBuilderActivity.kt', 'AppBuilderActivity.kt.bak', 'AppBuilderScreen.kt', 'AppBuilderScreen.kt.bak',
                      'AppBuilderRepository.kt', 'AppBuilderRepository.kt.bak'):
                continue
            try:
                m = pat.search(read(os.path.join(root, fn)))
            except Exception:
                continue
            if m and valid_url(m.group(0)):
                return m.group(0)
    return DEFAULT_SERVER_URL


if not os.path.isdir(PKG):
    fail(PKG + ' not found - run this script from the project root (the folder that contains "app").')

SERVER_URL = detect_server_url()
print('ℹ️ App Builder server URL: ' + SERVER_URL)

# ───────────────────────── 2. Kotlin sources ─────────────────────────
APP_BUILDER_CLIENT = r'''package com.zevorix.assistant.service

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.SocketTimeoutException
import java.net.URL

/** What the server says about the user's allowance: free trial left, free edits left, and the credit prices. */
class AppBuilderStatus(
    val trialAvailable: Boolean,
    val freeEdits: Int,
    val trialEdits: Int,
    val cost: Int,
    val editCost: Int
)

sealed class AppBuilderResult {
    class Success(
        val html: String,
        val title: String,
        val plan: String,
        val remaining: Int?,
        val file: ByteArray? = null,
        val fileName: String = ""
    ) : AppBuilderResult()

    class Failure(
        val code: String,
        val reason: String,
        val message: String,
        val cost: Int,
        val refunded: Boolean,
        val trialKept: Boolean
    ) : AppBuilderResult()
}

/**
 * Calls the server's App Builder routes:
 *   POST {baseUrl}/api/appbuilder/build            -> { ok, jobId }   (starts the GitHub Actions build, build_app.yml)
 *   GET  {baseUrl}/api/appbuilder/status/:jobId    -> { ok, status: queued|building|ok|failed, fileName, error }
 *   GET  {baseUrl}/api/appbuilder/download/:jobId  -> the built file (when status is ok)
 * The status/download requests send x-license-key / x-device-id as headers (the server also accepts them as query values).
 * The build is started once and never repeated automatically (it can cost credits); only the read-only status
 * polling tolerates a few transient errors in a row.
 */
object AppBuilderClient {

    private class Reply(val status: Int, val json: JSONObject)
    private class RawReply(val status: Int, val bytes: ByteArray)

    // A GitHub Actions build (queue + runner start + build + upload) takes minutes, not seconds.
    // The server keeps a finished job for 30 minutes after it was created, so the wait must end before that.
    private const val BUILD_START_TIMEOUT_MS = 60_000          // POST /build only dispatches the workflow
    private const val POLL_INTERVAL_MS = 5_000L                // GET /status/:jobId every 5 seconds
    private const val POLL_REQUEST_TIMEOUT_MS = 30_000         // one status request
    private const val POLL_MAX_ERRORS_IN_A_ROW = 6             // transient network errors tolerated while polling
    private const val BUILD_MAX_WAIT_MS = 25 * 60_000L         // total wait for queued/building (25 minutes)
    private const val DOWNLOAD_TIMEOUT_MS = 5 * 60_000         // GET /download/:jobId (file up to 150 MB)
    private const val AI_HTML_TIMEOUT_MS = 240_000             // POST /api/ai/chat (the AI writes the app page)

    /**
     * Allowance (free trial / free edits / prices): the server has no such route (POST /api/appbuilder/status does not
     * exist in index.js; only GET /status/:jobId, which is the build-job state used by waitForBuild). So nothing is sent
     * and null is returned, and the screen simply shows no allowance line.
     */
    @Suppress("UNUSED_PARAMETER")
    suspend fun status(baseUrl: String, licenseKey: String, deviceId: String): AppBuilderStatus? = null

    /** [mode] is "generate" (new app from [prompt]) or "edit" (change the app in [html] as [prompt] says). */
    suspend fun run(
        baseUrl: String,
        licenseKey: String,
        deviceId: String,
        mode: String,
        prompt: String,
        html: String,
        lang: String,
        appName: String = "",
        platform: String = ""
    ): AppBuilderResult = withContext<AppBuilderResult>(Dispatchers.IO) {
        try {
            if (mode == "edit") {
                // The server has no edit route (POST /api/appbuilder/edit does not exist in index.js):
                // answer with a clear error instead of sending the request into a 404.
                return@withContext AppBuilderResult.Failure("EDIT_NOT_SUPPORTED", "", "", 0, false, false)
            }
            // New app: 1) the AI writes the app page (POST /api/ai/chat), 2) POST /api/appbuilder/build with that page in
            // "files", 3) poll GET /status/:jobId, 4) GET /download/:jobId. The export script packs files/index.html.
            val gen = generateHtml(baseUrl, licenseKey, deviceId, prompt, lang)
            val pageHtml = gen.html ?: return@withContext (gen.failure
                ?: AppBuilderResult.Failure("AI_BAD_REPLY", "", "", 0, false, false))
            val buildBody = buildRequestBody(licenseKey, deviceId, prompt, lang, appName, platform, pageHtml)
            val started = postJson(baseUrl, "/api/appbuilder/build", buildBody, BUILD_START_TIMEOUT_MS)
            waitForBuild(baseUrl, licenseKey, deviceId, started)
        } catch (e: CancellationException) {
            throw e
        } catch (e: SocketTimeoutException) {
            AppBuilderResult.Failure("NET_TIMEOUT", "", "", 0, false, false)
        } catch (e: IOException) {
            AppBuilderResult.Failure("NET_ERROR", "", e.message ?: "", 0, false, false)
        } catch (e: Exception) {
            AppBuilderResult.Failure("CLIENT_ERROR", "", e.message ?: "", 0, false, false)
        } catch (e: OutOfMemoryError) {
            AppBuilderResult.Failure("OUT_OF_MEMORY", "", "", 0, false, false)
        } catch (e: Throwable) {
            AppBuilderResult.Failure("CLIENT_ERROR", "", e.message ?: "", 0, false, false)
        }
    }

    /**
     * Body of POST /api/appbuilder/build. The server requires appName, packageName (a valid Java-style id),
     * platform (apk | ipa | windows), versionName, versionCode and a config (or files) object.
     */
    private fun buildRequestBody(
        licenseKey: String,
        deviceId: String,
        prompt: String,
        lang: String,
        appName: String,
        platform: String,
        pageHtml: String
    ): JSONObject {
        val name = appName.trim().ifEmpty { "App" }.take(80)
        val platformId = when (platform.trim().lowercase()) {
            "ios", "ipa" -> "ipa"
            "windows", "exe" -> "windows"
            else -> "apk"
        }
        val config = JSONObject()
            .put("appName", name)
            .put("platform", platformId)
            .put("description", prompt)
            .put("lang", lang)
        return JSONObject()
            .put("licenseKey", licenseKey)
            .put("deviceId", deviceId)
            .put("appName", name)
            .put("packageName", packageNameFor(name))
            .put("platform", platformId)
            .put("versionName", "1.0.0")
            .put("versionCode", 1)
            .put("config", config)
            .put("files", JSONObject().put("index.html", pageHtml))
    }

    /**
     * com.zevorix.generated.app<name>: every segment starts with a letter and has only letters/digits (server rule).
     * The fixed "app" prefix also keeps the last segment from being a Java keyword (class, new, int ...).
     */
    private fun packageNameFor(name: String): String {
        val slug = name.lowercase().filter { it in 'a'..'z' || it in '0'..'9' }.take(30)
        return "com.zevorix.generated.app" + slug.ifEmpty { System.currentTimeMillis().toString(36) }
    }

    private class GenReply(val html: String?, val failure: AppBuilderResult.Failure?)

    private fun htmlSystemPrompt(lang: String): String =
        "You are an expert front-end developer. Build the app the user describes as ONE complete, self-contained HTML file " +
            "(inline CSS and JavaScript). It runs offline inside an Android WebView that may be OLD, opened from a file:// page. " +
            "STRICT RULES: no CDN, no external fonts, images, scripts or stylesheets, no fetch or XMLHttpRequest, no ES modules " +
            "(no type=module, no import/export) and no libraries - draw any chart yourself with inline SVG or canvas. " +
            "Use only ES2015-level JavaScript: var/let/const, function and arrow functions, template strings; NEVER use optional chaining (?.), " +
            "nullish coalescing (??), top-level await, or other very new syntax, because old WebViews fail on it and show a blank page. " +
            "Save data with localStorage ONLY through two helper functions load(key, fallback) and save(key, value) that wrap every access in try/catch " +
            "and fall back to an in-memory object; never touch localStorage anywhere else. " +
            "Keep the whole file compact (under about 600 lines): short CSS, no comments, no duplicated code, so the reply is never cut off. " +
            "Put one script at the end of the body and start the app by calling a single init() inside try/catch that prints any error into the page. " +
            "The main screen must show real content immediately, even when there is no saved data yet. " +
            "Make it responsive for phones, with every screen the user asked for, working buttons and a clean modern design. " +
            "Use the app name as the page title. Write all visible text in " + (if (lang == "en") "English" else "Arabic (dir=rtl)") + ". " +
            "Return ONLY the HTML code starting with <!DOCTYPE html> and ending with </html> - no markdown fences and no explanations."

    /** Asks the AI chat route for the app page. Same engine/model choice as the rest of the app (selection()). */
    private fun generateHtml(baseUrl: String, licenseKey: String, deviceId: String, prompt: String, lang: String): GenReply {
        val body = JSONObject()
            .put("licenseKey", licenseKey)
            .put("deviceId", deviceId)
            .put("messages", JSONArray().put(JSONObject().put("role", "user").put("content", prompt)))
            .put("systemPrompt", htmlSystemPrompt(lang))
            .put("lang", lang)
        val sel = selection()
        val names = sel.keys()
        while (names.hasNext()) {
            val k = names.next()
            body.put(k, sel.get(k))
        }
        // A reply that was cut off (no </html>) or has unbalanced <script> tags is rejected; one retry is allowed.
        var lastFailure: AppBuilderResult.Failure? = null
        for (attempt in 1..2) {
            val r = postJson(baseUrl, "/api/ai/chat", body, AI_HTML_TIMEOUT_MS)
            val text = r.json.optString("text")
            if (r.json.optString("error").isNotEmpty() || text.isBlank()) {
                return GenReply(null, failureFrom(r, if (r.status in 200..299) "AI_BAD_REPLY" else "HTTP_" + r.status))
            }
            val page = extractHtml(text)
            if (page != null) return GenReply(page, null)
            lastFailure = AppBuilderResult.Failure("AI_BAD_REPLY", "", "", 0, false, false)
        }
        return GenReply(null, lastFailure)
    }

    /** Takes the HTML out of the model's reply (drops markdown fences and any text around the page). */
    private fun extractHtml(text: String): String? {
        var t = text.trim()
        val fence = Regex("```(?:html)?\\s*([\\s\\S]*?)```", RegexOption.IGNORE_CASE).find(t)
        if (fence != null) t = fence.groupValues[1].trim()
        var start = t.indexOf("<!doctype", ignoreCase = true)
        if (start < 0) start = t.indexOf("<html", ignoreCase = true)
        if (start < 0) return null
        val end = t.lastIndexOf("</html>", ignoreCase = true)
        if (end < 0) return null   // cut off before the end: the script is broken and the page would stay blank
        val out = t.substring(start, end + 7)
        val opens = Regex("<script\\b", RegexOption.IGNORE_CASE).findAll(out).count()
        val closes = Regex("</script>", RegexOption.IGNORE_CASE).findAll(out).count()
        if (opens != closes) return null
        return if (out.length > 200) out else null
    }

    private fun failureFrom(r: Reply, fallbackCode: String = "HTTP_" + r.status): AppBuilderResult.Failure =
        AppBuilderResult.Failure(
            r.json.optString("error").ifEmpty { fallbackCode },
            r.json.optString("reason"),
            r.json.optString("message"),
            r.json.optInt("cost", 0),
            r.json.optBoolean("refunded", false),
            r.json.optBoolean("trialKept", false)
        )

    /** After POST /build answered: poll the job until the workflow finishes, then download the built file. */
    private suspend fun waitForBuild(baseUrl: String, licenseKey: String, deviceId: String, started: Reply): AppBuilderResult {
        val jobId = started.json.optString("jobId")
        if (!started.json.optBoolean("ok", false) || jobId.isEmpty() || started.json.optString("error").isNotEmpty()) {
            return failureFrom(started)
        }
        val deadline = System.currentTimeMillis() + BUILD_MAX_WAIT_MS
        var errorsInARow = 0
        // In free mode the server stores the job under the key "FREE_MODE" even when the app sent a real license, so a
        // 404 with the real key is retried once with "FREE_MODE" (status and download then keep using the key that works).
        var ownerKey = licenseKey
        while (System.currentTimeMillis() < deadline) {
            delay(POLL_INTERVAL_MS)
            val s = try {
                getJson(baseUrl, "/api/appbuilder/status/$jobId", ownerKey, deviceId, POLL_REQUEST_TIMEOUT_MS)
            } catch (e: CancellationException) {
                throw e
            } catch (e: IOException) {
                errorsInARow++
                if (errorsInARow >= POLL_MAX_ERRORS_IN_A_ROW) throw e
                continue
            }
            errorsInARow = 0
            if (s.status == 404) {
                if (ownerKey != "FREE_MODE") {
                    ownerKey = "FREE_MODE"
                    continue
                }
                return AppBuilderResult.Failure("JOB_NOT_FOUND", "", "", 0, false, false)
            }
            if (s.status !in 200..299) {
                // 5xx / proxy page while the server wakes up or restarts: keep waiting, count it as a transient error.
                errorsInARow++
                if (errorsInARow >= POLL_MAX_ERRORS_IN_A_ROW) return failureFrom(s)
                continue
            }
            errorsInARow = 0
            when (s.json.optString("status")) {
                "ok" -> {
                    val file = downloadFile(baseUrl, "/api/appbuilder/download/$jobId", ownerKey, deviceId)
                    if (file.status !in 200..299 || file.bytes.isEmpty()) {
                        return AppBuilderResult.Failure("HTTP_" + file.status, "", "", 0, false, false)
                    }
                    return AppBuilderResult.Success(
                        "", s.json.optString("fileName"), s.json.optString("platform"), null,
                        file.bytes, s.json.optString("fileName")
                    )
                }
                "failed" -> return AppBuilderResult.Failure("BUILD_FAILED", "", s.json.optString("error"), 0, false, false)
                // "queued" / "building": keep polling
            }
        }
        return AppBuilderResult.Failure("NET_TIMEOUT", "", "", 0, false, false)
    }

    private fun authedGet(baseUrl: String, path: String, licenseKey: String, deviceId: String, readTimeoutMs: Int, accept: String): HttpURLConnection {
        val url = URL(baseUrl.trim().trimEnd('/') + path)
        val licenseHeader = headerSafe(licenseKey)
        val deviceHeader = headerSafe(deviceId)
        return (url.openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 30_000
            readTimeout = readTimeoutMs
            setRequestProperty("Accept", accept)
            if (licenseHeader.isNotEmpty()) setRequestProperty("x-license-key", licenseHeader)
            if (deviceHeader.isNotEmpty()) setRequestProperty("x-device-id", deviceHeader)
        }
    }

    private fun getJson(baseUrl: String, path: String, licenseKey: String, deviceId: String, readTimeoutMs: Int): Reply {
        var conn: HttpURLConnection? = null
        try {
            conn = authedGet(baseUrl, path, licenseKey, deviceId, readTimeoutMs, "application/json")
            val status = conn.responseCode
            val stream = if (status in 200..299) conn.inputStream else conn.errorStream
            val text = stream?.use { it.readBytes().toString(Charsets.UTF_8) } ?: ""
            val json = try { JSONObject(text.trim()) } catch (e: Exception) { JSONObject() }
            return Reply(status, json)
        } finally {
            try { conn?.disconnect() } catch (ignored: Exception) { }
        }
    }

    private fun downloadFile(baseUrl: String, path: String, licenseKey: String, deviceId: String): RawReply {
        var conn: HttpURLConnection? = null
        try {
            conn = authedGet(baseUrl, path, licenseKey, deviceId, DOWNLOAD_TIMEOUT_MS, "*/*")
            val status = conn.responseCode
            val stream = if (status in 200..299) conn.inputStream else conn.errorStream
            val bytes = stream?.use { it.readBytes() } ?: ByteArray(0)
            return RawReply(status, bytes)
        } finally {
            try { conn?.disconnect() } catch (ignored: Exception) { }
        }
    }

    /** What the user picked in the app: engine, per-engine models, and whether another engine may take over on failure. */
    private fun selection(): JSONObject {
        val out = JSONObject()
        try {
            val selected = com.zevorix.assistant.data.AiSettings.selectedProvider().name.lowercase()
            val fallback = com.zevorix.assistant.data.AiSettings.fallbackEnabled()
            val all = com.zevorix.assistant.data.AiProvider.values().map { it.name.lowercase() }
            val providers = if (fallback) listOf(selected) + all.filter { it != selected } else listOf(selected)
            out.put("provider", selected)
            out.put("providers", JSONArray(providers))
            out.put("models", com.zevorix.assistant.data.AiSettings.modelsJson())
            out.put("fallback", fallback)
        } catch (e: Throwable) {
            // AI settings not available: send nothing, the server uses its default engine.
        }
        return out
    }

    /** HTTP header values must be printable ASCII on one line; anything else is dropped. */
    private fun headerSafe(v: String): String = v.filter { it.code in 0x20..0x7E }.trim()

    private fun postJson(baseUrl: String, path: String, body: JSONObject, readTimeoutMs: Int): Reply {
        var conn: HttpURLConnection? = null
        try {
            val url = URL(baseUrl.trim().trimEnd('/') + path)
            val bytes = body.toString().toByteArray(Charsets.UTF_8)
            // The same two values also travel in the JSON body; the headers serve servers that read them from there.
            val licenseHeader = headerSafe(body.optString("licenseKey"))
            val deviceHeader = headerSafe(body.optString("deviceId"))
            conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 30_000
                readTimeout = readTimeoutMs
                doOutput = true
                setFixedLengthStreamingMode(bytes.size)
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
                setRequestProperty("Accept", "application/json")
                if (licenseHeader.isNotEmpty()) setRequestProperty("x-license-key", licenseHeader)
                if (deviceHeader.isNotEmpty()) setRequestProperty("x-device-id", deviceHeader)
            }
            conn.outputStream.use { it.write(bytes) }
            val status = conn.responseCode
            val stream = if (status in 200..299) conn.inputStream else conn.errorStream
            val text = stream?.use { it.readBytes().toString(Charsets.UTF_8) } ?: ""
            // Blank keep-alive bytes may precede the JSON; a non-JSON reply (proxy error page) becomes an empty object.
            val json = try { JSONObject(text.trim()) } catch (e: Exception) { JSONObject() }
            return Reply(status, json)
        } finally {
            try { conn?.disconnect() } catch (ignored: Exception) { }
        }
    }
}
'''

APP_BUILDER_ACTIVITY = r'''package com.zevorix.assistant

import android.annotation.SuppressLint
import android.content.Context
import android.os.Bundle
import android.provider.Settings
import android.view.ViewGroup
import android.view.WindowManager
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import com.zevorix.assistant.ui.screens.AppBuilderScreen
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.File
import java.util.Locale

internal const val AB_SERVER_URL = "__SERVER_URL__"

/** Same device id the rest of the app uses (the server wallet and the free trial are keyed by it); local fallback if not ready. */
internal fun abDeviceId(context: Context): String {
    val androidId = Settings.Secure.getString(context.contentResolver, Settings.Secure.ANDROID_ID) ?: "device"
    val fallback = ("ab_" + androidId).replace(Regex("[^A-Za-z0-9_-]"), "").take(64).padEnd(8, '0')
    return try {
        com.zevorix.assistant.data.CreditsManager.currentDeviceId().trim().ifBlank { fallback }
    } catch (e: Throwable) {
        fallback
    }
}

/** The user's real license when there is one (needed to pay with credits), otherwise the free-mode marker (trial only). */
internal fun abLicenseKey(): String = try {
    com.zevorix.assistant.data.LicenseManager.getBackendKey().trim().ifBlank { "FREE_MODE" }
} catch (e: Throwable) {
    "FREE_MODE"
}

internal data class AbApp(val id: String, val title: String, val prompt: String, val updated: Long)

/** Apps live on the phone: filesDir/appbuilder/<id>.html plus index.json. The server keeps nothing. */
internal object AbStore {
    private val ID_PATTERN = Regex("[A-Za-z0-9]{1,32}")

    private fun dir(ctx: Context): File = File(ctx.filesDir, "appbuilder").also { it.mkdirs() }
    private fun indexFile(ctx: Context): File = File(dir(ctx), "index.json")

    /** Write to a temp file first, so a crash in the middle never leaves a half-written app or index. */
    private fun writeAtomic(target: File, text: String) {
        val tmp = File(target.parentFile, target.name + ".tmp")
        try {
            tmp.writeText(text, Charsets.UTF_8)
            if (!tmp.renameTo(target)) {
                target.writeText(text, Charsets.UTF_8)
                tmp.delete()
            }
        } catch (t: Throwable) {
            // Out of memory or disk full: do not leave a half-written temp file behind, let the caller report the failure.
            try { tmp.delete() } catch (ignored: Throwable) { }
            throw t
        }
    }

    fun list(ctx: Context): List<AbApp> {
        val f = indexFile(ctx)
        if (!f.exists()) return emptyList()
        val arr = try {
            JSONArray(f.readText(Charsets.UTF_8))
        } catch (e: Exception) {
            try {
                f.renameTo(File(f.parentFile, "index.corrupt.json"))
            } catch (ignored: Exception) {
                // nothing more to do
            }
            return emptyList()
        } catch (e: Throwable) {
            // Out of memory while reading: show nothing now, but keep the index file untouched.
            return emptyList()
        }
        val out = ArrayList<AbApp>()
        for (i in 0 until arr.length()) {
            try {
                val o = arr.getJSONObject(i)
                val id = o.getString("id")
                if (ID_PATTERN.matches(id) && File(dir(ctx), "$id.html").exists()) {
                    out.add(AbApp(id, o.optString("title").ifBlank { id }, o.optString("prompt"), o.optLong("updated")))
                }
            } catch (e: Exception) {
                // skip one damaged entry, keep the others
            }
        }
        return out.sortedByDescending { it.updated }
    }

    private fun writeIndex(ctx: Context, apps: List<AbApp>) {
        val arr = JSONArray()
        apps.forEach {
            arr.put(JSONObject().put("id", it.id).put("title", it.title).put("prompt", it.prompt).put("updated", it.updated))
        }
        writeAtomic(indexFile(ctx), arr.toString())
    }

    fun load(ctx: Context, id: String): String? {
        if (!ID_PATTERN.matches(id)) return null
        return try {
            File(dir(ctx), "$id.html").readText(Charsets.UTF_8)
        } catch (e: Throwable) {
            null
        }
    }

    fun save(ctx: Context, app: AbApp, html: String) {
        if (!ID_PATTERN.matches(app.id)) throw IllegalArgumentException("bad app id")
        writeAtomic(File(dir(ctx), app.id + ".html"), html)
        val others = list(ctx).filter { it.id != app.id }
        writeIndex(ctx, listOf(app) + others)
    }

    fun delete(ctx: Context, id: String) {
        if (!ID_PATTERN.matches(id)) return
        File(dir(ctx), "$id.html").delete()
        writeIndex(ctx, list(ctx).filter { it.id != id })
    }
}

class AppBuilderActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize().systemBarsPadding()) {
                    AppBuilderScreen(onClose = { finish() })
                }
            }
        }
    }
}

/**
 * Runs a generated app in a locked-down WebView: no JavaScript bridge to the app, no file or content access,
 * every sub-resource request answered with an empty reply (the page also carries a no-network CSP from the server),
 * navigation blocked, and a private origin per app so two apps never share localStorage.
 */
@SuppressLint("SetJavaScriptEnabled")
@Composable
internal fun AbWebView(html: String, appId: String, modifier: Modifier) {
    val context = LocalContext.current
    val webView = remember(html, appId) {
        try {
            WebView(context).apply {
                settings.javaScriptEnabled = true
                settings.domStorageEnabled = true
                settings.allowFileAccess = false
                settings.allowContentAccess = false
                settings.javaScriptCanOpenWindowsAutomatically = false
                settings.setSupportMultipleWindows(false)
                settings.setGeolocationEnabled(false)
                settings.mediaPlaybackRequiresUserGesture = true
                webChromeClient = WebChromeClient()
                webViewClient = object : WebViewClient() {
                    override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean = true

                    override fun shouldInterceptRequest(view: WebView?, request: WebResourceRequest?): WebResourceResponse? {
                        if (request == null || request.isForMainFrame) return null
                        return WebResourceResponse("text/plain", "utf-8", ByteArrayInputStream(ByteArray(0)))
                    }
                }
                loadDataWithBaseURL("https://app-$appId.zevorix.invalid/", html, "text/html", "UTF-8", null)
            }
        } catch (e: Throwable) {
            // No WebView on this device, or not enough memory for this page: show a message instead of crashing.
            null
        }
    }
    DisposableEffect(webView) {
        onDispose {
            try {
                if (webView != null) {
                    (webView.parent as? ViewGroup)?.removeView(webView)
                    webView.stopLoading()
                    webView.destroy()
                }
            } catch (e: Throwable) {
                // already gone
            }
        }
    }
    if (webView != null) {
        AndroidView(factory = { webView }, modifier = modifier)
    } else {
        Box(modifier = modifier, contentAlignment = Alignment.Center) {
            Text(
                if (Locale.getDefault().language == "ar") "تعذّر عرض التطبيق (الذاكرة أو WebView غير متاح)"
                else "Could not display the app (low memory or WebView unavailable)"
            )
        }
    }
}
'''.replace('__SERVER_URL__', SERVER_URL)

APP_BUILDER_SCREEN = r'''package com.zevorix.assistant.ui.screens

import android.content.ActivityNotFoundException
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.provider.Settings
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import com.zevorix.assistant.AB_SERVER_URL
import com.zevorix.assistant.AbApp
import com.zevorix.assistant.AbStore
import com.zevorix.assistant.AbWebView
import com.zevorix.assistant.abDeviceId
import com.zevorix.assistant.abLicenseKey
import com.zevorix.assistant.service.AppBuilderClient
import com.zevorix.assistant.service.AppBuilderResult
import com.zevorix.assistant.service.AppBuilderStatus
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.util.Locale

/** A saved build: [where] is shown to the user, [uri] opens it (null if no safe Uri could be made), [mime] is its type. */
private class AbSavedFile(val where: String, val uri: Uri?, val mime: String)

/**
 * Opens a saved file. APK: asks for the "install unknown apps" permission first when it is missing (returns 1), then
 * starts the installer. Other files open with a matching app. Returns 0 = opened, 1 = permission screen shown,
 * 2 = no app can open this file, 3 = could not open it. Never throws.
 */
private fun abOpenSavedFile(context: Context, saved: AbSavedFile): Int {
    val uri = saved.uri ?: return 3
    return try {
        val isApk = saved.mime == "application/vnd.android.package-archive"
        if (isApk && Build.VERSION.SDK_INT >= 26 && !context.packageManager.canRequestPackageInstalls()) {
            val settings = Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + context.packageName))
            settings.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(settings)
            1
        } else {
            val view = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(uri, saved.mime)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            context.startActivity(view)
            0
        }
    } catch (e: ActivityNotFoundException) {
        2
    } catch (e: Throwable) {
        3
    }
}

/** Saves the built file (APK / IPA / zip) in the public Downloads folder; returns where it went. Call from Dispatchers.IO. */
private fun abSaveBuiltFile(context: Context, fileName: String, bytes: ByteArray): AbSavedFile {
    val safe = fileName.replace(Regex("[^A-Za-z0-9._-]"), "_").ifBlank { "app.bin" }
    val mime = when {
        safe.endsWith(".apk", ignoreCase = true) -> "application/vnd.android.package-archive"
        safe.endsWith(".zip", ignoreCase = true) -> "application/zip"
        else -> "application/octet-stream"
    }
    if (Build.VERSION.SDK_INT >= 29) {
        val values = ContentValues().apply {
            put(MediaStore.Downloads.DISPLAY_NAME, safe)
            put(MediaStore.Downloads.MIME_TYPE, mime)
            put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
        }
        val uri = context.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
            ?: throw IllegalStateException("could not create the download entry")
        val out = context.contentResolver.openOutputStream(uri)
            ?: throw IllegalStateException("could not open the download entry")
        out.use { it.write(bytes) }
        // Android 10+: the entry we just created in Downloads; our own Uri, opened with a read grant.
        return AbSavedFile(Environment.DIRECTORY_DOWNLOADS + "/" + safe, uri, mime)
    }
    val dir = context.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS) ?: context.filesDir
    dir.mkdirs()
    val target = File(dir, safe)
    target.writeBytes(bytes)
    // Older Android: the file is in the app's own Downloads folder, shared through the FileProvider declared in the manifest.
    val shared = try {
        FileProvider.getUriForFile(context, context.packageName + ".appbuilder.fileprovider", target)
    } catch (e: Throwable) {
        null
    }
    return AbSavedFile(target.absolutePath, shared, mime)
}

/**
 * The App Builder screen: describe an app, build it through the server (/api/appbuilder/build), run it in AbWebView,
 * edit it (/api/appbuilder/edit), and show the allowance (/api/appbuilder/status). Apps are stored on the phone (AbStore).
 * Hosted by com.zevorix.assistant.AppBuilderActivity.
 */
@Composable
fun AppBuilderScreen(onClose: () -> Unit = {}) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val ar = remember { Locale.getDefault().language == "ar" }
    val lang = if (ar) "ar" else "en"
    fun tr(a: String, e: String) = if (ar) a else e

    val deviceId = remember { abDeviceId(context) }
    val licenseKey = remember { abLicenseKey() }

    val apps = remember { mutableStateListOf<AbApp>() }
    var appName by remember { mutableStateOf("") }
    var selectedPlatform by remember { mutableStateOf("Android") }
    var prompt by remember { mutableStateOf("") }
    var editText by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("") }
    var info by remember { mutableStateOf<AppBuilderStatus?>(null) }
    var openApp by remember { mutableStateOf<AbApp?>(null) }
    var openHtml by remember { mutableStateOf("") }
    var showEdit by remember { mutableStateOf(false) }
    var confirmDelete by remember { mutableStateOf<AbApp?>(null) }
    var savedFile by remember { mutableStateOf<AbSavedFile?>(null) }

    fun errorText(f: AppBuilderResult.Failure): String {
        val note = when {
            f.refunded -> tr(" (تم ردّ الرصيد)", " (credits refunded)")
            f.trialKept -> tr(" (لم تُستهلك تجربتك المجانية)", " (your free trial was not used)")
            else -> ""
        }
        val c = f.code
        val text = when {
            c == "PAYMENT_REQUIRED" && f.reason == "trial_used" ->
                tr("انتهت تجربتك المجانية. التطبيق الجديد يكلّف ${f.cost} نقاط — اشحن رصيدك ثم أعد المحاولة",
                    "Your free trial is over. A new app costs ${f.cost} credits - top up and try again")
            c == "PAYMENT_REQUIRED" && f.reason == "paid_model" ->
                tr("النموذج المختار مدفوع؛ اختر نموذجاً مجانياً أو اشحن رصيدك",
                    "The selected model is paid - pick a free model or top up your credits")
            c == "PAYMENT_REQUIRED" ->
                tr("انتهت التعديلات المجانية. كل تعديل يكلّف ${f.cost} نقطة — اشحن رصيدك",
                    "Free edits are over. Each edit costs ${f.cost} credits - top up")
            c == "BAD_APP_NAME" -> tr("اسم التطبيق غير صالح", "Invalid app name")
            c == "BAD_PACKAGE_NAME" -> tr("معرّف الحزمة غير صالح", "Invalid package name")
            c == "BAD_PLATFORM" -> tr("نظام التشغيل غير صالح", "Invalid target platform")
            c == "BAD_PROJECT" -> tr("بيانات المشروع غير صالحة", "Invalid project data")
            c == "APPBUILDER_NOT_AVAILABLE" ->
                tr("خدمة البناء غير متاحة على الخادم حالياً", "The build service is unavailable on the server")
            c == "BUILDER_BUSY" ->
                tr("تعذّر البدء: خادم البناء مشغول، أعد المحاولة بعد قليل", "Could not start: the build server is busy, try again shortly")
            c == "DISPATCH_FAILED" ->
                tr("تعذّر بدء البناء على GitHub، أعد المحاولة", "Could not start the build on GitHub, try again")
            c == "JOB_NOT_FOUND" ->
                tr("تعذّر العثور على عملية البناء (ربما أُعيد تشغيل الخادم)", "Could not find the build job (the server may have restarted)")
            c == "BUILD_FAILED" ->
                tr("تعذّر بناء التطبيق: ", "Could not build the app: ") + f.message.trim().takeLast(300)
            c == "INSUFFICIENT_CREDITS" -> tr("الرصيد غير كافٍ", "Not enough credits")
            c == "INVALID_LICENSE" -> tr("الترخيص غير صالح", "Invalid license")
            c == "LICENSE_BOUND" -> tr("هذا الترخيص مرتبط بجهاز آخر", "This license is bound to another device")
            c == "RATE_LIMIT" -> tr("طلبات كثيرة، انتظر قليلاً", "Too many requests, wait a moment")
            c == "BAD_PROMPT" -> tr("الوصف فارغ أو طويل جداً", "The description is empty or too long")
            c == "BAD_APP" -> tr("ملف التطبيق غير صالح للتعديل", "The app file cannot be edited")
            c == "EDIT_NOT_SUPPORTED" -> tr("تعديل التطبيق غير متاح على الخادم حالياً", "Editing is unavailable on the server right now")
            c == "AI_BAD_REPLY" -> tr("لم ينتج الذكاء الاصطناعي تطبيقاً صالحاً، أعد المحاولة", "The AI did not produce a valid app, try again")
            c.startsWith("AI_FAILED") || c == "AI_ERROR" -> tr("تعذّر على الذكاء الاصطناعي الرد الآن، أعد المحاولة", "The AI could not answer right now, try again")
            c == "NET_TIMEOUT" -> tr("السيرفر لم يرد في الوقت المناسب", "The server did not answer in time")
            c == "NET_ERROR" -> tr("تعذّر الاتصال بالسيرفر", "Could not reach the server")
            c == "OUT_OF_MEMORY" -> tr("ذاكرة الجهاز غير كافية لهذا الطلب، أغلق التطبيقات الأخرى وأعد المحاولة", "Not enough device memory for this request, close other apps and try again")
            c == "CLIENT_ERROR" -> tr("حدث خطأ غير متوقع في التطبيق، أعد المحاولة", "Unexpected error in the app, try again")
            c.startsWith("HTTP_") ->
                tr("السيرفر غير متاح الآن (" + c.removePrefix("HTTP_") + ")، أعد المحاولة بعد قليل",
                    "The server is unavailable right now (" + c.removePrefix("HTTP_") + "), try again shortly")
            else -> tr("خطأ من السيرفر: ", "Server error: ") + c
        }
        return text + note
    }

    fun refreshInfo() {
        if (AB_SERVER_URL.isBlank()) return
        scope.launch {
            val fresh = AppBuilderClient.status(AB_SERVER_URL, licenseKey, deviceId)
            if (fresh != null) info = fresh
        }
    }

    LaunchedEffect(Unit) {
        val stored = withContext(Dispatchers.IO) { AbStore.list(context) }
        apps.clear()
        apps.addAll(stored)
        refreshInfo()
    }

    fun openExisting(app: AbApp) {
        scope.launch {
            val html = withContext(Dispatchers.IO) { AbStore.load(context, app.id) }
            if (html == null) {
                status = tr("تعذّر فتح التطبيق", "Could not open the app")
            } else {
                openHtml = html
                openApp = app
                showEdit = false
                editText = ""
                status = ""
            }
        }
    }

    fun generate() {
        if (busy) return
        if (AB_SERVER_URL.isBlank()) {
            status = tr("عنوان السيرفر غير مضبوط", "The server URL is not configured")
            return
        }
        val description = prompt.trim()
        if (appName.trim().isEmpty()) {
            status = tr("اكتب اسم التطبيق أولاً", "Enter the app name first")
            return
        }
        if (description.isEmpty()) {
            status = tr("اكتب وصف التطبيق أولاً", "Describe the app first")
            return
        }
        val text = tr("اسم التطبيق: ", "App name: ") + appName.trim() +
            "\n" + tr("النظام المستهدف: ", "Target platform: ") + selectedPlatform +
            "\n" + tr("وصف التطبيق: ", "App description: ") + description
        busy = true
        savedFile = null
        status = tr("الذكاء الاصطناعي يبني تطبيقك... قد يستغرق عدة دقائق", "The AI is building your app... this can take several minutes")
        scope.launch {
            try {
                val r = AppBuilderClient.run(
                    AB_SERVER_URL, licenseKey, deviceId, "generate", text, "", lang,
                    appName = appName.trim(), platform = selectedPlatform
                )
                when (r) {
                    is AppBuilderResult.Success -> if (r.file != null) {
                        // The server built a real app file (APK / IPA / zip): save it to Downloads instead of opening it.
                        val fileBytes: ByteArray = r.file ?: ByteArray(0)
                        val saveName = r.fileName.ifBlank { appName.trim().ifBlank { "app" } }
                        val where = withContext(Dispatchers.IO) {
                            try {
                                abSaveBuiltFile(context, saveName, fileBytes)
                            } catch (e: CancellationException) {
                                throw e
                            } catch (e: Throwable) {
                                null
                            }
                        }
                        savedFile = where
                        status = if (where != null) tr("تم حفظ الملف في: ", "File saved to: ") + where.where
                        else tr("تعذّر حفظ الملف على الجهاز (المساحة ممتلئة؟)", "Could not save the file on this device (storage full?)")
                    } else {
                        val now = System.currentTimeMillis()
                        val app = AbApp(now.toString(36), r.title.ifBlank { text.take(40) }, text, now)
                        val saved = withContext(Dispatchers.IO) {
                            try {
                                AbStore.save(context, app, r.html)
                                true
                            } catch (e: CancellationException) {
                                throw e
                            } catch (e: Throwable) {
                                false
                            }
                        }
                        if (saved) {
                            apps.removeAll { it.id == app.id }
                            apps.add(0, app)
                        }
                        prompt = ""
                        openHtml = r.html
                        openApp = app
                        showEdit = false
                        status = if (saved) "" else tr("تعذّر حفظ التطبيق على الجهاز (المساحة ممتلئة؟)", "Could not save the app on this device (storage full?)")
                    }
                    is AppBuilderResult.Failure -> status = errorText(r)
                }
                refreshInfo()
            } catch (e: CancellationException) {
                throw e
            } catch (e: OutOfMemoryError) {
                status = tr("ذاكرة الجهاز غير كافية لهذا الطلب، أغلق التطبيقات الأخرى وأعد المحاولة", "Not enough device memory for this request, close other apps and try again")
            } catch (e: Throwable) {
                status = tr("حدث خطأ: ", "Error: ") + (e.message ?: e.javaClass.simpleName)
            } finally {
                busy = false
            }
        }
    }

    fun applyEdit() {
        if (busy) return
        val current = openApp ?: return
        val text = editText.trim()
        if (text.isEmpty()) {
            status = tr("اكتب ما تريد تغييره", "Write what should change")
            return
        }
        busy = true
        status = tr("جارٍ تعديل التطبيق...", "Updating the app...")
        scope.launch {
            try {
                val r = AppBuilderClient.run(AB_SERVER_URL, licenseKey, deviceId, "edit", text, openHtml, lang)
                when (r) {
                    is AppBuilderResult.Success -> {
                        val updatedApp = current.copy(
                            title = if (r.title.isNotBlank()) r.title else current.title,
                            updated = System.currentTimeMillis()
                        )
                        val saved = withContext(Dispatchers.IO) {
                            try {
                                AbStore.save(context, updatedApp, r.html)
                                true
                            } catch (e: CancellationException) {
                                throw e
                            } catch (e: Throwable) {
                                false
                            }
                        }
                        if (saved) {
                            apps.removeAll { it.id == updatedApp.id }
                            apps.add(0, updatedApp)
                        }
                        openApp = updatedApp
                        openHtml = r.html
                        editText = ""
                        showEdit = false
                        status = if (saved) "" else tr("تم التعديل لكن تعذّر حفظه على الجهاز", "The change was applied but could not be saved on this device")
                    }
                    is AppBuilderResult.Failure -> status = errorText(r)
                }
                refreshInfo()
            } catch (e: CancellationException) {
                throw e
            } catch (e: OutOfMemoryError) {
                status = tr("ذاكرة الجهاز غير كافية لهذا الطلب، أغلق التطبيقات الأخرى وأعد المحاولة", "Not enough device memory for this request, close other apps and try again")
            } catch (e: Throwable) {
                status = tr("حدث خطأ: ", "Error: ") + (e.message ?: e.javaClass.simpleName)
            } finally {
                busy = false
            }
        }
    }

    BackHandler(enabled = openApp != null) {
        openApp = null
        showEdit = false
        status = ""
    }
    // Leaving while a request is running would lose a result that may already be paid for: keep the user here.
    BackHandler(enabled = busy) {
        status = tr("انتظر حتى ينتهي الطلب الحالي", "Please wait until the current request finishes")
    }

    val cur = openApp
    if (cur != null) {
        Column(modifier = Modifier.fillMaxSize()) {
            Row(
                modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 4.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                TextButton(enabled = !busy, onClick = {
                    openApp = null
                    showEdit = false
                    status = ""
                }) { Text(tr("رجوع", "Back")) }
                Text(cur.title, modifier = Modifier.weight(1f), maxLines = 1,
                    overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.titleMedium)
                OutlinedButton(enabled = !busy, onClick = { showEdit = !showEdit }) {
                    Text("✏️ " + tr("تعديل", "Edit"))
                }
            }
            if (showEdit) {
                Column(modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp)) {
                    OutlinedTextField(
                        value = editText, onValueChange = { editText = it },
                        modifier = Modifier.fillMaxWidth(), minLines = 2, maxLines = 4,
                        enabled = !busy,
                        label = { Text(tr("ماذا تريد أن تغيّر؟", "What should change?")) }
                    )
                    Spacer(Modifier.height(6.dp))
                    Button(enabled = !busy, onClick = { applyEdit() }) {
                        Text(tr("طبّق التعديل", "Apply change"))
                    }
                    val i = info
                    if (i != null) Text(
                        if (i.freeEdits > 0) tr("تعديلات مجانية متبقية: ${i.freeEdits}", "Free edits left: ${i.freeEdits}")
                        else tr("كل تعديل يكلّف ${i.editCost} نقطة", "Each edit costs ${i.editCost} credits"),
                        style = MaterialTheme.typography.bodySmall
                    )
                    Spacer(Modifier.height(6.dp))
                }
            }
            if (status.isNotBlank()) Text(
                status,
                color = if (status.contains("خطأ") || status.contains("تعذّر") || status.contains("غير كافٍ") ||
                    status.contains("انتهت") || status.contains("الرصيد") || status.contains("الترخيص") ||
                    status.contains("ترخيص") || status.contains("طلبات كثيرة") || status.contains("فارغ") ||
                    status.contains("غير صالح") || status.contains("غير متاح") || status.contains("Error") ||
                    status.contains("Could not") || status.contains("Not enough") || status.contains("Invalid") ||
                    status.contains("unavailable") || status.contains("credits") || status.contains("license") ||
                    status.contains("too many") || status.contains("empty") || status.contains("cannot be")
                ) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp)
            )
            if (busy) LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
            AbWebView(openHtml, cur.id, Modifier.fillMaxWidth().weight(1f))
        }
    } else {
        Column(
            modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            Row(modifier = Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(tr("صانع التطبيقات الذكي", "Smart App Builder"), style = MaterialTheme.typography.headlineSmall)
                    Text("Zevorix App Studio", style = MaterialTheme.typography.bodyLarge,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                TextButton(enabled = !busy, onClick = onClose) { Text("➜  " + tr("رجوع", "Back")) }
            }

            val i = info
            if (i != null) {
                val line = if (i.trialAvailable) {
                    tr("🎁 تجربة مجانية: تطبيق واحد + ${i.trialEdits} تعديلات مجانية",
                        "🎁 Free trial: one app + ${i.trialEdits} free edits")
                } else {
                    val base = tr("التطبيق الجديد ${i.cost} نقاط · التعديل ${i.editCost}",
                        "New app ${i.cost} credits · edit ${i.editCost}")
                    if (i.freeEdits > 0) base + tr(" · تعديلات مجانية متبقية: ${i.freeEdits}",
                        " · free edits left: ${i.freeEdits}") else base
                }
                Text(line, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }

            Text(tr("1. اختر نظام التشغيل المستهدف", "1. Choose the target operating system"),
                style = MaterialTheme.typography.titleMedium)
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                val platforms = listOf(
                    Triple("Android", "APK", "☄"),
                    Triple("iOS", "IPA", "▯"),
                    Triple("Windows", "ZIP", "▰")
                )
                platforms.forEach { (platform, extension, symbol) ->
                    val selected = selectedPlatform == platform
                    Card(
                        modifier = Modifier.weight(1f).clickable(enabled = !busy) { selectedPlatform = platform },
                        colors = CardDefaults.cardColors(
                            containerColor = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surface
                        )
                    ) {
                        Column(
                            modifier = Modifier.fillMaxWidth().padding(vertical = 16.dp, horizontal = 4.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(5.dp)
                        ) {
                            Text(symbol, style = MaterialTheme.typography.headlineMedium,
                                color = if (selected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.primary)
                            Text(platform, style = MaterialTheme.typography.titleMedium,
                                color = if (selected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface)
                            Text(extension, style = MaterialTheme.typography.bodyMedium,
                                color = if (selected) MaterialTheme.colorScheme.onPrimary.copy(alpha = 0.8f)
                                    else MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
            }

            if (selectedPlatform == "iOS") Text(
                tr("تنبيه: ملف IPA الناتج هيكل تجريبي غير قابل للتشغيل على الآيفون حالياً.",
                    "Note: the generated IPA is an experimental package and cannot run on an iPhone yet."),
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(tr("2. تفاصيل ومواصفات التطبيق", "2. App details and specifications"),
                style = MaterialTheme.typography.titleMedium)
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    OutlinedTextField(
                        value = appName, onValueChange = { appName = it },
                        modifier = Modifier.fillMaxWidth(), singleLine = true, enabled = !busy,
                        label = { Text(tr("اسم التطبيق", "App name")) },
                        placeholder = { Text(tr("مثال: متجري الذكي", "e.g. My Smart Store")) }
                    )
                    OutlinedTextField(
                        value = prompt, onValueChange = { prompt = it },
                        modifier = Modifier.fillMaxWidth(), minLines = 4, maxLines = 7, enabled = !busy,
                        label = { Text(tr("شرح فكرة التطبيق والشاشات المطلوبة...", "Describe the app idea and required screens...")) },
                        placeholder = { Text(tr("اكتب ما الذي يفعله التطبيق وما الشاشات التي تحتاجها",
                            "Describe what the app does and which screens you need")) }
                    )
                    Text(tr("أفكار سريعة للتجربة:", "Quick ideas to try:"),
                        style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(enabled = !busy, modifier = Modifier.weight(1f), onClick = {
                            appName = tr("آلة حاسبة متطورة", "Advanced Calculator")
                            prompt = tr(
                                "آلة حاسبة علمية متطورة تقوم بمعظم الحسابات. الشاشة الأساسية: حاسبة عادية بأزرار كبيرة (الأرقام والعمليات الأربع والنسبة المئوية والأقواس والنقطة العشرية وزر مسح وحذف رقم) مع عرض العملية والنتيجة. وضع علمي: الدوال المثلثية وعكسها والزائدية، اللوغاريتمات (log وln)، الجذور والأسس، المضروب، القيمة المطلقة، الثوابت π و e، التبديل بين الدرجات والراديان والغراد، والتعامل مع الأقواس المتداخلة. حاسبة بيانية لرسم الدوال. شاشات إضافية: حل المعادلات من الدرجة الأولى والثانية والثالثة وأنظمة المعادلات، المصفوفات (الجمع والضرب والمحدد والمعكوس)، الإحصاء (المتوسط والوسيط والانحراف المعياري)، التحويل بين الأنظمة العددية (ثنائي وثماني وعشري وسداسي عشري)، تحويل الوحدات (الطول والوزن والحرارة والمساحة والحجم والسرعة والزمن والبيانات والعملات)، حاسبة التاريخ والعمر، حاسبة النسب والخصومات والضريبة والفوائد والقروض، وحاسبة الأرباح. أزرار الذاكرة (M+ وM- وMR وMC)، سجل للعمليات السابقة قابل للمسح، نسخ النتيجة، ووضع ليلي ونهاري. يعمل بدون إنترنت وبتصميم حديث يدعم العربية.",
                                "An advanced scientific calculator that handles most calculations. Main screen: a standard calculator with large buttons (digits, the four operations, percent, parentheses, decimal point, clear and backspace) showing both the expression and the result. Scientific mode: trigonometric, inverse and hyperbolic functions, logarithms (log and ln), roots and powers, factorial, absolute value, the constants pi and e, switching between degrees, radians and gradians, and nested parentheses. A graphing calculator to plot functions. Extra screens: solving linear, quadratic and cubic equations and systems of equations, matrices (add, multiply, determinant, inverse), statistics (mean, median, standard deviation), number base conversion (binary, octal, decimal, hexadecimal), unit conversion (length, weight, temperature, area, volume, speed, time, data and currencies), a date and age calculator, percentage, discount, tax, interest and loan calculators, and a profit calculator. Memory keys (M+, M-, MR, MC), a clearable history of previous calculations, copy the result, and light and dark modes. Works offline with a modern design."
                            )
                        }) { Text(tr("آلة حاسبة", "Calculator")) }
                        OutlinedButton(enabled = !busy, modifier = Modifier.weight(1f), onClick = {
                            appName = tr("إدارة مهام", "Task Manager")
                            prompt = tr(
                                "تطبيق لإضافة المهام وتحديد مواعيدها وأولوياتها، مع شاشة للمهام اليومية وشاشة للمهام المكتملة وإمكانية تعديل المهمة أو حذفها.",
                                "A task manager to add tasks, set due dates and priorities, view daily and completed tasks, and edit or delete tasks."
                            )
                        }) { Text(tr("إدارة مهام", "Task Manager")) }
                    }
                    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(enabled = !busy, modifier = Modifier.weight(1f), onClick = {
                            appName = tr("متتبع العادات", "Habit Tracker")
                            prompt = tr(
                                "تطبيق لتتبع العادات اليومية بتصميم جميل وعصري يدعم العربية والوضع الليلي. شاشة رئيسية تعرض عادات اليوم كبطاقات ملونة مع أيقونة لكل عادة وزر إنجاز بحركة سلسة وشريط تقدم لليوم. إضافة عادة جديدة مع اختيار الاسم والأيقونة واللون والأيام المطلوبة وتذكير اختياري، وتعديل العادة أو حذفها. عرض سلسلة الالتزام المتواصل لكل عادة وأفضل سلسلة. شاشة تقويم شهري ملوّن يوضح أيام الإنجاز. شاشة إحصاءات برسوم بيانية أسبوعية وشهرية ونسبة الالتزام لكل عادة. رسائل تشجيعية عند إكمال عادات اليوم أو الوصول إلى سلسلة جديدة. حفظ كل البيانات على الجهاز ويعمل بدون إنترنت.",
                                "A beautiful modern habit tracker with Arabic support and a dark mode. A home screen showing today's habits as colorful cards, each with an icon, a smooth-animated complete button and a daily progress bar. Add a new habit with a name, icon, color, required days and an optional reminder, and edit or delete habits. Show each habit's current streak and best streak. A colorful monthly calendar screen showing completed days. A statistics screen with weekly and monthly charts and the completion rate per habit. Encouraging messages when all of today's habits are done or a new streak is reached. All data is saved on the device and it works offline."
                            )
                        }) { Text(tr("متتبع العادات", "Habit Tracker")) }
                    }
                }
            }

            Button(enabled = !busy, onClick = { generate() },
                modifier = Modifier.fillMaxWidth().heightIn(min = 58.dp)) {
                Text(if (busy) tr("جارٍ بناء التطبيق...", "Building your app...")
                    else "🚀  " + tr("ابدأ بناء التطبيق", "Start building your app"),
                    style = MaterialTheme.typography.titleMedium)
            }
            if (busy) LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
            if (status.isNotBlank()) Text(
                status,
                color = if (status.contains("خطأ") || status.contains("تعذّر") || status.contains("غير كافٍ") ||
                    status.contains("انتهت") || status.contains("الرصيد") || status.contains("الترخيص") ||
                    status.contains("ترخيص") || status.contains("طلبات كثيرة") || status.contains("فارغ") ||
                    status.contains("غير صالح") || status.contains("غير متاح") || status.contains("Error") ||
                    status.contains("Could not") || status.contains("Not enough") || status.contains("Invalid") ||
                    status.contains("unavailable") || status.contains("credits") || status.contains("license") ||
                    status.contains("too many") || status.contains("empty") || status.contains("cannot be")
                ) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant
            )

            val saved = savedFile
            if (saved != null && saved.uri != null) {
                OutlinedButton(
                    enabled = !busy,
                    modifier = Modifier.fillMaxWidth(),
                    onClick = {
                        status = when (abOpenSavedFile(context, saved)) {
                            0 -> ""
                            1 -> tr("اسمح للتطبيق بتثبيت التطبيقات من هذا المصدر ثم اضغط «فتح / تثبيت» مرة أخرى",
                                "Allow installing apps from this source, then tap Open / Install again")
                            2 -> tr("تعذّر العثور على تطبيق يفتح هذا الملف، ستجده في التنزيلات",
                                "Could not find an app to open this file; it is in Downloads")
                            else -> tr("تعذّر فتح الملف", "Could not open the file")
                        }
                    }
                ) { Text("📂  " + tr("فتح / تثبيت", "Open / Install")) }
            }

            if (apps.isNotEmpty()) {
                Spacer(Modifier.height(4.dp))
                Text(tr("تطبيقاتي", "My apps"), style = MaterialTheme.typography.titleMedium)
                apps.forEach { app ->
                    key(app.id) {
                        Card(modifier = Modifier.fillMaxWidth().clickable(enabled = !busy) { openExisting(app) }) {
                            Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(app.title, style = MaterialTheme.typography.titleSmall,
                                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    Text(app.prompt, style = MaterialTheme.typography.bodySmall,
                                        maxLines = 2, overflow = TextOverflow.Ellipsis)
                                }
                                TextButton(enabled = !busy, onClick = { confirmDelete = app }) { Text("🗑") }
                            }
                        }
                    }
                }
            }
        }
    }

    val toDelete = confirmDelete
    if (toDelete != null) {
        AlertDialog(
            onDismissRequest = { confirmDelete = null },
            title = { Text(toDelete.title) },
            text = { Text(tr("حذف هذا التطبيق من جهازك؟", "Delete this app from your device?")) },
            confirmButton = {
                TextButton(onClick = {
                    val id = toDelete.id
                    confirmDelete = null
                    scope.launch {
                        val ok = withContext(Dispatchers.IO) {
                            try {
                                AbStore.delete(context, id)
                                true
                            } catch (e: CancellationException) {
                                throw e
                            } catch (e: Throwable) {
                                false
                            }
                        }
                        if (ok) {
                            apps.removeAll { it.id == id }
                        } else {
                            status = tr("تعذّر حذف التطبيق", "Could not delete the app")
                        }
                    }
                }) { Text(tr("حذف", "Delete")) }
            },
            dismissButton = {
                TextButton(onClick = { confirmDelete = null }) { Text(tr("إلغاء", "Cancel")) }
            }
        )
    }
}
'''

APP_BUILDER_REPOSITORY = r'''package com.zevorix.assistant.data.repository

import android.content.Context
import com.zevorix.assistant.AB_SERVER_URL
import com.zevorix.assistant.AbApp
import com.zevorix.assistant.AbStore
import com.zevorix.assistant.abDeviceId
import com.zevorix.assistant.abLicenseKey
import com.zevorix.assistant.service.AppBuilderClient
import com.zevorix.assistant.service.AppBuilderResult
import com.zevorix.assistant.service.AppBuilderStatus

/**
 * One place for everything App Builder talks to: the phone storage (AbStore) and the server
 * (/api/appbuilder/build, /status/:jobId, /download/:jobId, /edit through AppBuilderClient).
 * The storage functions touch the disk: call them from Dispatchers.IO. The server functions are suspend functions
 * that already switch to Dispatchers.IO themselves, and they re-throw CancellationException.
 */
internal object AppBuilderRepository {

    val serverUrl: String get() = AB_SERVER_URL

    fun deviceId(context: Context): String = abDeviceId(context)

    fun licenseKey(): String = abLicenseKey()

    fun listApps(context: Context): List<AbApp> = AbStore.list(context)

    fun loadHtml(context: Context, id: String): String? = AbStore.load(context, id)

    fun saveApp(context: Context, app: AbApp, html: String) = AbStore.save(context, app, html)

    fun deleteApp(context: Context, id: String) = AbStore.delete(context, id)

    suspend fun status(licenseKey: String, deviceId: String): AppBuilderStatus? =
        AppBuilderClient.status(AB_SERVER_URL, licenseKey, deviceId)

    suspend fun generate(licenseKey: String, deviceId: String, prompt: String, lang: String): AppBuilderResult =
        AppBuilderClient.run(AB_SERVER_URL, licenseKey, deviceId, "generate", prompt, "", lang)

    suspend fun edit(licenseKey: String, deviceId: String, prompt: String, html: String, lang: String): AppBuilderResult =
        AppBuilderClient.run(AB_SERVER_URL, licenseKey, deviceId, "edit", prompt, html, lang)
}
'''

res = write_generated(os.path.join(SERVICE_DIR, 'AppBuilderClient.kt'), APP_BUILDER_CLIENT)
print('✅ AppBuilderClient.kt ' + res)
res = write_generated(os.path.join(PKG, 'AppBuilderActivity.kt'), APP_BUILDER_ACTIVITY)
print('✅ AppBuilderActivity.kt ' + res)
res = write_generated(os.path.join(SCREENS_DIR, 'AppBuilderScreen.kt'), APP_BUILDER_SCREEN)
print('✅ ui/screens/AppBuilderScreen.kt ' + res)
res = write_generated(os.path.join(REPO_DIR, 'AppBuilderRepository.kt'), APP_BUILDER_REPOSITORY)
print('✅ data/repository/AppBuilderRepository.kt ' + res)

# FileProvider paths: only the app's own Downloads folder (getExternalFilesDir(DIRECTORY_DOWNLOADS)) and appbuilder/ in filesDir.
APP_BUILDER_FILE_PATHS = r'''<?xml version="1.0" encoding="utf-8"?>
<paths>
    <external-files-path name="appbuilder_downloads" path="Download/" />
    <files-path name="appbuilder_files" path="appbuilder/" />
</paths>
'''
res = write_generated('app/src/main/res/xml/appbuilder_file_paths.xml', APP_BUILDER_FILE_PATHS)
print('✅ res/xml/appbuilder_file_paths.xml ' + res)
for _f in (os.path.join(PKG, 'AppBuilderActivity.kt'),
           os.path.join(SCREENS_DIR, 'AppBuilderScreen.kt'),
           os.path.join(REPO_DIR, 'AppBuilderRepository.kt')):
    if not os.path.exists(_f):
        fail(_f + ' was not created')

# ───────────────────────── 3. AndroidManifest.xml ─────────────────────────
if not os.path.exists(MANIFEST):
    fail(MANIFEST + ' not found')
m = read(MANIFEST)
m_original = m

if 'android.permission.INTERNET' not in m:
    m, n = re.subn(
        r'<application\b',
        '<uses-permission android:name="android.permission.INTERNET" />\n\n    <application',
        m,
        count=1
    )
    if n == 0:
        fail('<application> not found in manifest')

if 'AppBuilderActivity' not in m:
    if '</application>' not in m:
        fail('</application> not found in manifest')
    # Reuse the theme of the application tag; fall back to Theme.VoiceAssistant only if it really exists.
    theme = None
    app_tag = re.search(r'<application\b[^>]*>', m, re.S)
    if app_tag:
        tm = re.search(r'android:theme\s*=\s*"([^"]+)"', app_tag.group(0))
        if tm:
            theme = tm.group(1)
    if theme is None and os.path.isdir('app/src/main/res'):
        for root, _dirs, files in os.walk('app/src/main/res'):
            for fn in files:
                if fn.endswith('.xml') and root.replace('\\', '/').split('/')[-1].startswith('values'):
                    try:
                        if 'name="Theme.VoiceAssistant"' in read(os.path.join(root, fn)):
                            theme = '@style/Theme.VoiceAssistant'
                    except Exception:
                        pass
    act = ('        <activity\n'
           '            android:name=".AppBuilderActivity"\n'
           '            android:exported="false"\n'
           '            android:windowSoftInputMode="adjustResize"\n'
           '            android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode"')
    if theme:
        act += '\n            android:theme="' + theme + '"'
    act += ' />\n'
    m = m.replace('</application>', act + '    </application>', 1)

# Installing the built APK: permission to ask for the install + a FileProvider that shares only the paths above.
if 'android.permission.REQUEST_INSTALL_PACKAGES' not in m:
    m, n = re.subn(
        r'<application\b',
        '<uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />\n\n    <application',
        m,
        count=1
    )
    if n == 0:
        fail('<application> not found in manifest')

if 'appbuilder.fileprovider' not in m:
    if '</application>' not in m:
        fail('</application> not found in manifest')
    provider = ('        <provider\n'
                '            android:name="androidx.core.content.FileProvider"\n'
                '            android:authorities="${applicationId}.appbuilder.fileprovider"\n'
                '            android:exported="false"\n'
                '            android:grantUriPermissions="true">\n'
                '            <meta-data\n'
                '                android:name="android.support.FILE_PROVIDER_PATHS"\n'
                '                android:resource="@xml/appbuilder_file_paths" />\n'
                '        </provider>\n')
    m = m.replace('</application>', provider + '    </application>', 1)

if m != m_original:
    try:
        ET.fromstring(m.encode('utf-8'))
    except ET.ParseError as ex:
        fail('the manifest would be invalid after patching (' + str(ex) + '); nothing was written')
    backup_once(MANIFEST)
    write(MANIFEST, m)
    print('✅ Updated AndroidManifest.xml')
else:
    print('✅ AndroidManifest.xml already up to date')

# ───────────────────────── 4. Menu item ─────────────────────────
if not os.path.exists(MAIN_SCREEN):
    fail(MAIN_SCREEN + ' not found')
s = read(MAIN_SCREEN)

ITEM = (
    '                                // ' + MENU_MARKER + '\n'
    '                                val abCtx = androidx.compose.ui.platform.LocalContext.current\n'
    '                                DropdownMenuItem(\n'
    '                                    text = { Text(state.language.tr("صانع التطبيقات", "App Builder")) },\n'
    '                                    leadingIcon = { Text("🧩") },\n'
    '                                    onClick = {\n'
    '                                        showSettingsMenu = false\n'
    '                                        try {\n'
    '                                            abCtx.startActivity(\n'
    '                                                android.content.Intent(abCtx, com.zevorix.assistant.AppBuilderActivity::class.java)\n'
    '                                            )\n'
    '                                        } catch (e: Exception) {\n'
    '                                            android.widget.Toast.makeText(abCtx, "App Builder unavailable", android.widget.Toast.LENGTH_SHORT).show()\n'
    '                                        }\n'
    '                                    }\n'
    '                                )\n'
)

# The divider composable depends on the Material3 version used by the project.
if 'HorizontalDivider(' in s:
    DIVIDER = '                                HorizontalDivider()\n'
elif 'Divider(' in s:
    DIVIDER = '                                Divider()\n'
else:
    DIVIDER = ''

if MENU_MARKER in s or 'AppBuilderActivity::class.java' in s:
    print('✅ App Builder menu item already present')
else:
    anchor = None
    for mk in (CS_MENU_MARKER, MCU_MENU_MARKER):
        k = s.find('// ' + mk)
        if k != -1:
            anchor = (k, mk)
            break
    if anchor:
        line_start = s.rfind('\n', 0, anchor[0]) + 1
        s = s[:line_start] + ITEM + s[line_start:]
        how = 'above the ' + anchor[1] + ' item'
    else:
        pat = re.compile(
            r'DropdownMenu\(\s*expanded\s*=\s*showSettingsMenu\s*,\s*'
            r'onDismissRequest\s*=\s*\{\s*showSettingsMenu\s*=\s*false\s*\}\s*\)\s*\{[ \t]*\n'
        )
        mm = pat.search(s)
        if not mm:
            fail('could not find the settings DropdownMenu in MainScreen.kt')
        s = s[:mm.end()] + ITEM + DIVIDER + s[mm.end():]
        how = 'top of the settings menu'
    backup_once(MAIN_SCREEN)
    write(MAIN_SCREEN, s)
    print('✅ Injected App Builder menu item (' + how + ')')

print('🎉 App Builder patch v3.1 integrated!')
