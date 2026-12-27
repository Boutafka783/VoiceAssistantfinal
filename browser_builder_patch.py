#!/usr/bin/env python3
"""BROWSER BUILDER V1: وكيل المتصفح يصنع المواقع والتطبيقات بالوصف، ينشر المواقع ويبني APK،
ويحفظ المتصفح تبويباته حتى يغلقها المستخدم. يُشغَّل بعد browser_agent_patch.py و github_build_patch.py.
يحل محل ورشة صنع التطبيقات. آمن لإعادة التشغيل."""
import re
import sys
from pathlib import Path

PKG = Path("app/src/main/java/com/zevorix/assistant")
ACT = PKG / "BrowserActivity.kt"
AI = PKG / "data/AiChatService.kt"
RUN = PKG / "data/AgentRunner.kt"
MANIFEST = Path("app/src/main/AndroidManifest.xml")
MARK = "ZV-BROWSER-BUILDER V1"


def die(m):
    sys.exit("browser_builder_patch: " + m)


def swap(s, old, new):
    if s.count(old) != 1:
        die("anchor %r found %d times, expected 1" % (old[:70], s.count(old)))
    return s.replace(old, new)


CLIENT = r'''package com.zevorix.assistant

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.concurrent.TimeUnit

/** ZV-BROWSER-BUILDER V1: publish and APK build calls used by the browser agent. */
object BrowserBuildClient {
    private val base: String = BuildConfig.VIDEO_SERVER_URL.trim()
        .ifBlank { "https://voiceassistantfinal.enzonic.dev" }
        .removeSuffix("/").removeSuffix("/api/generate-video")

    private val client = OkHttpClient.Builder().addInterceptor(ServerFailoverInterceptor())
        .connectTimeout(30, TimeUnit.SECONDS)
        .readTimeout(180, TimeUnit.SECONDS)
        .callTimeout(300, TimeUnit.SECONDS)
        .build()

    private fun run(request: Request): Pair<Int, ByteArray> =
        client.newCall(request).execute().use { it.code to (it.body?.bytes() ?: ByteArray(0)) }

    private fun json(bytes: ByteArray): JSONObject =
        try { JSONObject(String(bytes, Charsets.UTF_8).trim()) } catch (e: Exception) { JSONObject() }

    suspend fun post(path: String, body: JSONObject): Pair<Int, JSONObject> = withContext(Dispatchers.IO) {
        val r = run(Request.Builder().url(base + path)
            .post(body.toString().toRequestBody("application/json; charset=utf-8".toMediaType())).build())
        r.first to json(r.second)
    }

    private fun authed(path: String, key: String, device: String) = Request.Builder().url(base + path)
        .header("x-license-key", key).header("x-device-id", device).get().build()

    suspend fun get(path: String, key: String, device: String): Pair<Int, JSONObject> = withContext(Dispatchers.IO) {
        val r = run(authed(path, key, device))
        r.first to json(r.second)
    }

    suspend fun download(path: String, key: String, device: String): ByteArray? = withContext(Dispatchers.IO) {
        val r = run(authed(path, key, device))
        if (r.first == 200 && r.second.isNotEmpty()) r.second else null
    }
}
'''

# توليد بمهلة طويلة، ومع الترخيص يُستخدم Claude
ASK_BUILD = r'''    /* ZV-BROWSER-BUILDER V1: one long generation call; a licensed user gets Claude. */
    suspend fun askBuild(system: String, user: String): AiResult = withContext(Dispatchers.IO) {
        val isFreeMode = !PaymentConfigManager.isPaymentEnabled.value && !com.zevorix.assistant.data.PremiumMode.active
        val licensed = LicenseManager.getBackendKey().isNotBlank()
        // the real key is sent even in free mode: the server keeps it for paid models
        val key = LicenseManager.getBackendKey().ifBlank { if (isFreeMode) "FREE_MODE" else "POINTS_MODE" }
        val did = CreditsManager.currentDeviceId()
        if (did.isEmpty()) return@withContext AiResult.Error(AiError.NOT_CONFIGURED, "no device id")
        val providers = if (licensed) listOf("claude") else providerOrder().map { it.name.lowercase() }
        val body = JSONObject()
            .put("licenseKey", key)
            .put("deviceId", did)
            .put("provider", providers.first())
            .put("providers", JSONArray(providers))
            .put("models", AiSettings.modelsJson())
            .put("fallback", !licensed && AiSettings.fallbackEnabled())
            .put("keepAlive", true)
            .put("systemPrompt", system)
            .put("messages", JSONArray().put(JSONObject().put("role", "user").put("content", user)))
        fun send(payload: String): Pair<Int, String> {
            val request = Request.Builder()
                .url("$BACKEND_BASE/api/ai/chat")
                .post(payload.toRequestBody("application/json; charset=utf-8".toMediaType()))
                .build()
            return longClient.newCall(request).execute().use { it.code to it.body?.string().orEmpty().trim() }
        }
        try {
            var (code, raw) = send(com.zevorix.assistant.data.PremiumMode.workshop(body).toString())
            // A licence with no points left goes back to the free models (the server is the judge of the balance).
            if (licensed && raw.contains("INSUFFICIENT_CREDITS")) {
                body.remove("model")
                body.put("provider", "gemini")
                    .put("providers", JSONArray(listOf("gemini", "openrouter", "mistral", "cloudflare", "groq")))
                    .put("models", JSONObject().put("gemini", "gemini-3.5-flash"))
                    .put("fallback", true)
                val free = send(body.toString())
                code = free.first
                raw = free.second
            }
            if (code !in 200..299) return@withContext parseErrorResult(code, raw)
            val json = JSONObject(raw)
            val text = json.optString("text", "").trim()
            if (text.isNotEmpty()) AiResult.Success(text)
            else if (json.has("error")) parseErrorResult(json.optInt("status", 500), raw)
            else AiResult.Error(AiError.EMPTY)
        } catch (e: IOException) {
            AiResult.Error(AiError.NETWORK, e.toString().take(160))
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            AiResult.Error(AiError.OTHER, e.toString().take(160))
        }
    }

'''

MEMBERS = r'''    /* ZV-BROWSER-BUILDER V1 */
    private var apkPolling = false

    private fun projectFile(id: String) = java.io.File(java.io.File(filesDir, "zv_projects").apply { mkdirs() }, "$id.html")

    private fun savedProject(key: String): JSONObject? =
        try { prefs().getString(key, null)?.let { JSONObject(it) } } catch (e: Exception) { null }

    /** The project of the preview tab on screen, else the last one made. */
    private fun activeProject(): JSONObject? {
        val url = cur()?.url.orEmpty()
        val id = if (url.startsWith(PREVIEW)) url.removePrefix(PREVIEW).substringBefore('?').substringBefore('#') else ""
        return (if (id.isNotEmpty()) savedProject("project_$id") else null) ?: savedProject("project_last")
    }

    private fun storeProject(p: JSONObject) {
        prefs().edit().putString("project_" + p.getString("id"), p.toString())
            .putString("project_last", p.toString()).apply()
    }

    /** Serves generated projects to preview tabs, so they survive reload and restart. */
    private fun previewResponse(uri: Uri): android.webkit.WebResourceResponse? {
        if (uri.host != Uri.parse(PREVIEW).host) return null
        val id = uri.lastPathSegment.orEmpty()
        val f = if (Regex("[A-Za-z0-9]{3,30}").matches(id)) projectFile(id) else null
        // Preview only: the saved and published file stays untouched.
        val probe = "<script>window.__zvErr=[];(function(){function a(m){if(__zvErr.length<8)__zvErr.push(String(m).slice(0,200))}" +
            "addEventListener('error',function(e){a(e.message+' (line '+e.lineno+')')});" +
            "addEventListener('unhandledrejection',function(e){a(e.reason)});" +
            "var c=console.error;console.error=function(){a([].join.call(arguments,' '));c.apply(console,arguments)}})()</script>"
        val bytes = if (f != null && f.exists()) {
            val page = f.readText()
            val head = Regex("<head[^>]*>", RegexOption.IGNORE_CASE).find(page)
            (if (head != null) page.substring(0, head.range.last + 1) + probe + page.substring(head.range.last + 1)
                else probe + page).toByteArray()
        } else ByteArray(0)
        return android.webkit.WebResourceResponse("text/html", "utf-8", java.io.ByteArrayInputStream(bytes))
    }

    private fun serverMessage(status: Int, j: JSONObject): String {
        val message = j.optString("message")
        return when (j.optString("error")) {
            "PAYMENT_REQUIRED" -> message.ifBlank { t("بلغت الحد المجاني اليوم.", "Today's free limit is used up.") }
            "INVALID_LICENSE", "LICENSE_REQUIRED" -> t("هذه العملية تحتاج ترخيصاً صالحاً.", "This needs a valid license.")
            "INSUFFICIENT_CREDITS", "NO_CREDITS" -> t("رصيدك غير كافٍ.", "Not enough credits.")
            "RATE_LIMIT", "BUILDER_BUSY" -> t("الخادم مشغول، حاول بعد دقيقة.", "The server is busy, try again in a minute.")
            "DAILY_LIMIT" -> t("بلغت حد النشر اليومي.", "Daily publish limit reached.")
            else -> t("تعذّر التنفيذ: ", "Failed: ") + message.ifBlank { j.optString("error").ifBlank { "HTTP $status" } }
        }
    }

    /** Unlimited files with a licensed points balance, 5 for free users. */
    private fun maxFiles(): Int = if (com.zevorix.assistant.data.PremiumMode.active) Int.MAX_VALUE else 5

    private val partTag = Regex("<(style|script) data-zv=\"([^\"]+)\">\\n([\\s\\S]*?)\\n</\\1>")

    /** A saved page back into its files; index.html keeps a normal reference to each one. */
    private fun splitFiles(page: String): LinkedHashMap<String, String> {
        val files = LinkedHashMap<String, String>()
        files["index.html"] = ""
        files["index.html"] = partTag.replace(page) { m ->
            val path = m.groupValues[2]
            files[path] = m.groupValues[3]
            if (path.endsWith(".css")) "<link rel=\"stylesheet\" href=\"$path\">" else "<script src=\"$path\"></script>"
        }
        return files
    }

    /** One self-contained page, so preview, publishing and the APK build work as before. */
    private fun joinFiles(files: Map<String, String>): String {
        var page = files["index.html"].orEmpty()
        for ((path, code) in files) {
            if (path == "index.html") continue
            val css = path.endsWith(".css")
            val name = Regex.escape(path)
            val ref = Regex(if (css) "<link[^>]*href=[\"'](\\./)?$name[\"'][^>]*>" else "<script[^>]*src=[\"'](\\./)?$name[\"'][^>]*>\\s*</script>", RegexOption.IGNORE_CASE)
            val tag = if (css) "style" else "script"
            val block = "<$tag data-zv=\"$path\">\n" + code.replace("</$tag", "<\\/$tag") + "\n</$tag>"
            val found = ref.find(page)
            page = if (found != null) page.replaceRange(found.range, block) else {
                val at = page.lastIndexOf(if (css) "</head>" else "</body>", ignoreCase = true)
                if (at >= 0) page.substring(0, at) + block + "\n" + page.substring(at) else page + "\n" + block
            }
        }
        return page
    }

    private suspend fun ask(system: String, user: String): String? = when (val r = AiChatService().askBuild(system, user)) {
        is AiResult.Success -> r.text
        is AiResult.Error -> {
            agentSay(t("تعذّر التوليد: ", "Generation failed: ") + r.kind.name + " " + r.detail.take(120))
            null
        }
    }

    /** Paths from the planning reply: index.html or lowercase .css / .js files only. */
    private fun planPaths(reply: String): List<String> = try {
        val a = JSONArray(reply.substring(reply.indexOf('['), reply.lastIndexOf(']') + 1))
        (0 until a.length()).map { a.getString(it).trim().removePrefix("./") }
            .filter { it == "index.html" || Regex("[a-z0-9_\\-/]{1,60}\\.(css|js)").matches(it) }.distinct()
    } catch (e: Exception) { emptyList() }

    /** The model plans the files, then writes them one call at a time (each call is billed by its usage). */
    private suspend fun generatePage(type: String, name: String, description: String, old: String?): String? {
        val kind = if (type == "app") "an Android app that runs offline inside a WebView from a local file (no network requests)"
            else "a public website (add title and meta description; several pages become sections with in-page navigation; never use password fields)"
        val rules = "You are an expert front-end developer building $kind. " +
            "No CDN, no external scripts, styles, fonts or images, no ES modules, no optional chaining. Responsive for phones, every button works, " +
            "wrap localStorage in try/catch. Write visible text in the language of the description. " +
            "index.html links each css file in head and each js file with a plain script tag at the end of body. "
        val max = maxFiles()
        val files = if (old == null) LinkedHashMap<String, String>() else splitFiles(old)
        val request = "Name: $name\n\n$description"
        val limit = if (max == Int.MAX_VALUE) "Use as many files as the project needs." else "Use at most $max files in total."
        val task = if (old == null) "List the files to create, index.html first."
            else "Existing files: ${files.keys.joinToString()}. List only the files to change or add."
        val plan = ask(rules + limit + " " + task + " Reply with ONLY a JSON array of file paths.", request) ?: return null
        var paths = planPaths(plan)
        if (old == null) paths = (listOf("index.html") + paths).distinct()
        var room = max - files.size
        paths = paths.filter { it in files || room-- > 0 }
        if (paths.isEmpty()) {
            agentSay(t("لم تصل خطة واضحة. حاول مرة أخرى.", "No clear plan came back. Try again."))
            return null
        }
        val allNames = (files.keys + paths).distinct().joinToString()
        for ((i, path) in paths.withIndex()) {
            agentSay(t("📄 أكتب الملف ", "📄 Writing file ") + "${i + 1}/${paths.size}: $path")
            val context = files.entries.joinToString("\n\n") { "=== ${it.key} ===\n${it.value}" }
            val end = if (path.endsWith(".html")) "</html>" else "/*ZV-END*/"
            val reply = ask(rules + "Project files: $allNames. Write ONLY the complete file $path, without markdown fences. " +
                "Keep it under about 600 lines and end it with $end", request + "\n\nFILES SO FAR:\n" + context) ?: return null
            val body = reply.trim().removePrefix("```html").removePrefix("```css").removePrefix("```javascript")
                .removePrefix("```js").removePrefix("```").removeSuffix("```").trim()
            val to = body.lastIndexOf(end, ignoreCase = true)
            if (to < 0) {
                agentSay(t("الرد غير مكتمل. بسّط الوصف وحاول مرة أخرى.", "The reply was cut off. Simplify the description and try again."))
                return null
            }
            files[path] = if (path.endsWith(".html")) body.substring(0, to + end.length) else body.substring(0, to).trim()
        }
        return joinFiles(files)
    }

    private suspend fun previewErrors(): List<String> {
        kotlinx.coroutines.delay(4000)
        val web = cur()?.web ?: return emptyList()
        return kotlinx.coroutines.suspendCancellableCoroutine { c ->
            web.evaluateJavascript("window.__zvErr || []") { raw ->
                val found = try {
                    val a = JSONArray(raw)
                    (0 until a.length()).map { a.getString(it) }
                } catch (e: org.json.JSONException) { emptyList<String>() }
                if (c.isActive) c.resumeWith(Result.success(found))
            }
        }
    }

    /** Runs the preview, and with the user's approval asks the model to repair it, twice at most. */
    private suspend fun testAndRepair(id: String, type: String, name: String, description: String) {
        for (attempt in 1..2) {
            val errors = previewErrors()
            if (errors.isEmpty() || cur()?.url != PREVIEW + id) return
            val list = errors.joinToString("\n")
            agentSay(t("⚠️ ظهرت أخطاء عند التشغيل:\n", "⚠️ Errors while running:\n") + list)
            if (!approve(t("هل أصلحها؟ يُخصم من رصيدك.\n\n", "Fix them? This uses your credits.\n\n") + list.take(600))) return
            val old = projectFile(id).readText()
            val fixed = generatePage(type, name, description + "\nFix these errors without changing features:\n" + list, old) ?: return
            projectFile(id).writeText(fixed)
            cur()?.web?.reload()
        }
        if (previewErrors().isNotEmpty()) agentSay(t("ما زالت هناك أخطاء بعد محاولتين.", "Errors remain after two attempts."))
    }

    private suspend fun buildAction(a: JSONObject, request: String) {
        val action = a.optString("action")
        var project = activeProject()
        if (action != "publish") {
            val editing = action == "edit"
            if (action == "create" && com.zevorix.assistant.data.LicenseManager.getBackendKey().isNotBlank()) {
                val plan = a.optString("plan").ifBlank { a.optString("description") }
                agentSay("🧭 " + plan)
                if (!approve(t("هل أبدأ التنفيذ حسب الخطة المعروضة في المحادثة؟\n\n", "Start building with the plan shown in the chat?\n\n") + plan.take(900))) {
                    agentSay(t("لم أبدأ. اكتب ما تريد تغييره في الخطة.", "I have not started. Tell me what to change in the plan."))
                    return
                }
            }
            if (editing && project == null) { agentSay(t("لا يوجد مشروع لتعديله.", "There is no project to edit.")); return }
            val type = if (editing) project!!.getString("type") else if (a.optString("type") == "app") "app" else "website"
            val name = (if (editing) project!!.getString("name") else a.optString("name")).ifBlank { request }.take(40)
            val old = if (editing) projectFile(project!!.getString("id")).takeIf { it.exists() }?.readText() else null
            val description = request + "\n" + a.optString("description")
            agentSay(t("⏳ جارٍ كتابة المشروع، قد يستغرق دقائق...", "⏳ Writing the project, this can take minutes..."))
            val html = generatePage(type, name, description, old) ?: return
            val id = if (editing) project!!.getString("id") else "zv" + System.currentTimeMillis().toString(36)
            projectFile(id).writeText(html)
            project = JSONObject().put("id", id).put("type", type).put("name", name).put("description", description.take(500))
            storeProject(project)
            val preview = tabs.indexOfFirst { it.url == PREVIEW + id }
            if (preview >= 0) { select(preview); tabs[preview].web.reload() } else newTab(PREVIEW + id)
            agentSay(t("✅ جاهز للمعاينة: ", "✅ Ready to preview: ") + name)
            testAndRepair(id, type, name, description.take(500))
        }
        val p = project ?: run { agentSay(t("لا يوجد مشروع لنشره.", "There is no project to publish.")); return }
        deliver(p)
    }

    private suspend fun deliver(p: JSONObject) {
        val app = p.getString("type") == "app"
        val name = p.getString("name")
        if (openRecommended(p)) return
        val options = if (app) listOf(t("ابنِ APK الآن (المجاني: مرة يومياً)", "Build the APK now (free: once a day)"),
                t("على حسابي في GitHub", "On my GitHub account"))
            else listOf(t("رابط عام فوري من زيفوركس (المجاني: مرة يومياً)", "Instant public link from Zevorix (free: once a day)"),
                t("على حسابي في Netlify", "On my Netlify account"),
                t("على Cloudflare (يبدأ دون حساب)", "On Cloudflare (no account needed to start)"))
        val choice = choose(t("أين تريد «$name»؟", "Where should “$name” go?"), options)
        if (choice < 0) {
            agentSay(t("لم يُنشر. اكتب «انشر» متى أردت.", "Not published. Say “publish” when you want."))
            return
        }
        if (choice > 0) {
            if (app) {
                agentSay(t("تفتح الآن شاشة GitHub، وتكتب المشروع في مستودعك من الوصف. ليس لديك حساب؟ اكتب: افتح حساب جيتهاب",
                    "The GitHub screen writes the project into your repository from the description. No account? Say: create a GitHub account"))
                openGithubBuild(name + ": " + p.optString("description"))
            } else publishOnOwnAccount(p, if (choice == 1) "netlify" else "cloudflare")
            return
        }
        val file = projectFile(p.getString("id"))
        if (!file.exists()) { agentSay(t("ملف المشروع مفقود.", "The project file is missing.")); return }
        val device = com.zevorix.assistant.data.CreditsManager.currentDeviceId()
        val key = com.zevorix.assistant.data.LicenseManager.getBackendKey().ifEmpty { "FREE_MODE" }
        val body = JSONObject().put("licenseKey", key).put("deviceId", device)
            .put("files", JSONObject().put("index.html", file.readText()))
        if (app) {
            if (apkPolling || prefs().contains("pending_build")) { agentSay(t("هناك بناء جارٍ.", "A build is already running.")); resumeBuild(); return }
            body.put("appName", name).put("packageName", "com.zevorix.generated.app" + p.getString("id"))
                .put("platform", "apk").put("versionName", "1.0.0").put("versionCode", 1)
            val (status, j) = BrowserBuildClient.post("/api/appbuilder/build", body)
            val job = j.optString("jobId")
            if (job.isEmpty()) { agentSay(serverMessage(status, j)); return }
            prefs().edit().putString("pending_build", JSONObject().put("job", job).put("name", name).toString()).apply()
            agentSay(t("🔨 بدأ البناء. سأحفظ الملف في التنزيلات عند انتهائه.", "🔨 Building. The file will be saved to Downloads."))
            resumeBuild()
        } else {
            body.put("provider", "auto").put("appId", p.getString("id")).put("title", name)
            val (status, j) = BrowserBuildClient.post("/api/site/deploy", body)
            val url = j.optString("url")
            if (!url.startsWith("https://")) { agentSay(serverMessage(status, j)); return }
            storeProject(p.put("url", url))
            agentSay(t("🌐 نُشر الموقع: ", "🌐 Published: ") + url)
            newTab(url)
        }
    }

    private suspend fun choose(title: String, options: List<String>): Int =
        kotlinx.coroutines.suspendCancellableCoroutine { c ->
            fun answer(v: Int) { if (c.isActive) c.resumeWith(Result.success(v)) }
            val dialog = AlertDialog.Builder(this)
                .setTitle(title)
                .setItems(options.toTypedArray()) { _, i -> answer(i) }
                .setNegativeButton(t("إلغاء", "Cancel")) { _, _ -> answer(-1) }
                .setOnCancelListener { answer(-1) }
                .show()
            c.invokeOnCancellation { runOnUiThread { dialog.dismiss() } }
        }

    /** Picks the service the project needs and opens it after one approval. Deny shows the other options. */
    private suspend fun openRecommended(p: JSONObject): Boolean {
        val app = p.getString("type") == "app"
        val netlify = !app && listOf("netlify", "نتلفي", "نتليفاي").any { p.optString("description").contains(it, ignoreCase = true) }
        val service = if (app) "GitHub" else if (netlify) "Netlify" else "Cloudflare"
        val question = if (app) t("مشروعك تطبيق. أفتح لك GitHub لبنائه على حسابك؟", "Your project is an app. Open GitHub to build it on your account?")
            else t("مشروعك موقع. أفتح لك $service لنشره؟", "Your project is a website. Open $service to publish it?")
        if (!approve(question + "\n\n" + t("«رفض» يعرض خيارات أخرى.", "“Deny” shows other options."))) return false
        if (!app) {
            publishOnOwnAccount(p, service.lowercase())
            return true
        }
        val hasToken = !secure(applicationContext)?.getString("token", "").isNullOrEmpty()
        // أول مرة: الحساب أولاً. بعدها شاشة البناء، وفيها زر إنشاء الرمز
        if (!hasToken && !prefs().getBoolean("github_guided", false)) {
            prefs().edit().putBoolean("github_guided", true).apply()
            newTab("https://github.com/login")
            agentSay(t("سجّل الدخول، أو اضغط Create an account إن لم يكن لديك حساب (استخدم البريد). بعدها اكتب: انشر",
                "Sign in, or tap Create an account if you have none (use email). Then say: publish"))
        } else {
            openGithubBuild(p.getString("name") + ": " + p.optString("description"))
        }
        return true
    }

    private fun zipPage(html: java.io.File): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        java.util.zip.ZipOutputStream(out).use {
            it.putNextEntry(java.util.zip.ZipEntry("index.html"))
            it.write(html.readBytes())
            it.closeEntry()
        }
        return out.toByteArray()
    }

    /** Hands the project file to the page's upload area. Only on these sites, and only after approval. */
    private suspend fun uploadProject(web: WebView): String {
        val address = web.url.orEmpty()
        val uri = Uri.parse(address)
        val host = uri.host.orEmpty()
        if (uri.scheme != "https" || host !in listOf("github.com", "app.netlify.com", "www.cloudflare.com", "dash.cloudflare.com"))
            return "refused: upload works only on GitHub, Netlify and Cloudflare"
        val p = activeProject() ?: return "there is no project to upload"
        val html = projectFile(p.getString("id"))
        if (!html.exists()) return "the project file is missing"
        val github = host == "github.com"
        val file = if (github) "index.html" else "site.zip"
        if (!approve(host + "\n\n" + t("رفع ملف $file لمشروع «", "Upload $file of “") + p.getString("name") + t("»؟", "”?")))
            return "the user denied: upload"
        if (web.url != address) return "the page changed before the upload, nothing done"
        val data = android.util.Base64.encodeToString(if (github) html.readBytes() else zipPage(html), android.util.Base64.NO_WRAP)
        val mime = if (github) "text/html" else "application/zip"
        val code = "(function(){var b=atob('$data'),a=new Uint8Array(b.length);for(var i=0;i<b.length;i++)a[i]=b.charCodeAt(i);" +
            "var d=new DataTransfer();d.items.add(new File([a],'$file',{type:'$mime'}));" +
            "var f=Array.from(document.querySelectorAll('input[type=file]')).find(function(x){return !x.webkitdirectory});" +
            "if(f){f.files=d.files;f.dispatchEvent(new Event('input',{bubbles:true}));f.dispatchEvent(new Event('change',{bubbles:true}));return 'file given to the page, check the result'}" +
            "var z=document.querySelector('[class*=drop i],[data-testid*=drop i]');" +
            "if(z){['dragenter','dragover','drop'].forEach(function(n){z.dispatchEvent(new DragEvent(n,{bubbles:true,cancelable:true,dataTransfer:d}))});return 'file dropped, check the result'}" +
            "return 'no upload area on this page'})()"
        val done = js(web, code)
        waitLoad(web)
        return "upload: " + done.ifEmpty { "failed" }
    }

    /** Fixed steps: they stay readable on password pages, which the agent never reads. */
    private fun openAccount(service: String) {
        val (url, steps) = when (service) {
            "github" -> "https://github.com/signup" to t(
                "فتح حساب GitHub:\n1) أدخل بريدك وكلمة مرور واسم مستخدم.\n2) حل اختبار التحقق.\n3) أدخل الرمز الذي يصل إلى بريدك ثم سجّل الدخول.\n4) بعدها اطلب: ابنِ تطبيقي على جيتهاب.",
                "Create a GitHub account:\n1) Enter email, password and username.\n2) Solve the check.\n3) Enter the emailed code and sign in.\n4) Then ask: build my app on GitHub.")
            "netlify" -> "https://app.netlify.com/signup" to t(
                "فتح حساب Netlify:\n1) اختر التسجيل بالبريد أو GitHub.\n2) فعّل بريدك من رسالة التأكيد.\n3) بعدها اطلب: انشر.",
                "Create a Netlify account:\n1) Sign up with email or GitHub.\n2) Confirm your email.\n3) Then say: publish.")
            "cloudflare" -> "https://dash.cloudflare.com/sign-up" to t(
                "فتح حساب Cloudflare:\n1) أدخل بريدك وكلمة مرور.\n2) حل اختبار التحقق.\n3) فعّل بريدك من رسالة التأكيد.",
                "Create a Cloudflare account:\n1) Enter email and password.\n2) Solve the check.\n3) Confirm your email.")
            "supabase" -> "https://supabase.com/dashboard/sign-up" to t(
                "فتح حساب Supabase:\n1) سجّل بالبريد أو GitHub.\n2) فعّل بريدك.\n3) أنشئ مشروعاً جديداً.\n4) فعّل RLS على كل جدول قبل ربطه بالموقع.",
                "Create a Supabase account:\n1) Sign up with email or GitHub.\n2) Confirm your email.\n3) Create a project.\n4) Enable RLS on every table before linking the site.")
            "firebase" -> "https://console.firebase.google.com/" to t(
                "Firebase:\n1) سجّل بحساب Google.\n2) أنشئ مشروعاً.\n3) أضف تطبيق ويب.\n4) اضبط قواعد الأمان قبل الاستعمال.",
                "Firebase:\n1) Sign in with Google.\n2) Create a project.\n3) Add a web app.\n4) Set the security rules before use.")
            "google" -> "https://search.google.com/search-console" to t(
                "إظهار موقعك في Google:\n1) سجّل بحساب Google.\n2) أضف رابط موقعك (URL prefix).\n3) أثبت الملكية.\n4) اطلب الفهرسة من URL Inspection.",
                "Get your site on Google:\n1) Sign in with Google.\n2) Add your site URL (URL prefix).\n3) Verify ownership.\n4) Request indexing in URL Inspection.")
            "bing" -> "https://www.bing.com/webmasters" to t(
                "إظهار موقعك في Bing:\n1) سجّل الدخول.\n2) أضف رابط موقعك أو استورده من Search Console.\n3) أثبت الملكية.\n4) أرسل الرابط من URL Submission.",
                "Get your site on Bing:\n1) Sign in.\n2) Add your site or import it from Search Console.\n3) Verify ownership.\n4) Send the link in URL Submission.")
            else -> { agentSay(t("أعرف GitHub وNetlify وCloudflare وSupabase وFirebase وGoogle وBing.", "I know GitHub, Netlify, Cloudflare, Supabase, Firebase, Google and Bing.")); return }
        }
        if (service == "firebase" || service == "google") {
            try { startActivity(android.content.Intent(android.content.Intent.ACTION_VIEW, Uri.parse(url))) }
            catch (e: Exception) { newTab(url) }
            agentSay(steps)
            return
        }
        newTab(url)
        agentSay(steps + "\n" + t("اكتب كلمة المرور والرمز بنفسك. زر «Google» لا يعمل داخل المتصفح، فاستخدم البريد.",
            "Type the password and code yourself. The Google button doesn't work in this browser, so use email."))
    }

    /** Puts the site in Downloads as a ZIP and opens the provider's drag-and-drop page. */
    private fun publishOnOwnAccount(p: JSONObject, service: String) {
        val html = projectFile(p.getString("id"))
        if (!html.exists()) { agentSay(t("ملف المشروع مفقود.", "The project file is missing.")); return }
        val where = saveDownload(p.getString("name"), "zip", "application/zip", zipPage(html))
        newTab(if (service == "netlify") "https://app.netlify.com/drop" else "https://www.cloudflare.com/drop/")
        agentSay(t("📁 حفظت الموقع هنا: ", "📁 Saved the site to: ") + where + "\n" +
            if (service == "netlify") t("1) سجّل الدخول. 2) اضغط منطقة الرفع واختر ملف ZIP. 3) انسخ الرابط. ليس لديك حساب؟ اكتب: افتح حساب نتلفي",
                "1) Sign in. 2) Tap the upload area and pick the ZIP. 3) Copy the link. No account? Say: create a Netlify account")
            else t("1) ارفع ملف ZIP. 2) الرابط مؤقت لساعة واحدة. 3) اضغط Claim وسجّل الدخول أو أنشئ حساباً ليبقى.",
                "1) Upload the ZIP. 2) The link lasts one hour. 3) Tap Claim and sign in or sign up to keep it."))
        // الوكيل يتابع بنفسه بعد تحميل الصفحة
        waitThenAsk(t("ارفع مشروعي في هذه الصفحة بأمر upload ثم أعطني الرابط. إن طُلب تسجيل الدخول فاطلب مني ذلك.",
            "Upload my project on this page with the upload action, then give me the link. If sign-in is needed, ask me."), 0)
    }

    /** Waits for a started APK build; survives leaving the browser because the job id is stored. */
    private fun resumeBuild() {
        val pending = savedProject("pending_build") ?: return
        if (apkPolling) return
        apkPolling = true
        lifecycleScope.launch {
            try {
                val job = pending.getString("job")
                val device = com.zevorix.assistant.data.CreditsManager.currentDeviceId()
                val key = com.zevorix.assistant.data.LicenseManager.getBackendKey().ifEmpty { "FREE_MODE" }
                for (i in 1..240) {
                    val r = try { BrowserBuildClient.get("/api/appbuilder/status/$job", key, device) }
                        catch (e: java.io.IOException) { null }
                    if (r != null) {
                        val state = r.second.optString("status")
                        if (r.first == 404 || state == "failed") {
                            prefs().edit().remove("pending_build").apply()
                            agentSay(t("❌ فشل البناء: ", "❌ Build failed: ") + r.second.optString("error").takeLast(300))
                            return@launch
                        }
                        if (state == "ok") {
                            val bytes = try { BrowserBuildClient.download("/api/appbuilder/download/$job", key, device) }
                                catch (e: java.io.IOException) { null }
                            if (bytes != null) {
                                val where = saveDownload(pending.getString("name"), "apk", "application/vnd.android.package-archive", bytes)
                                prefs().edit().remove("pending_build").apply()
                                agentSay(t("📦 حُفظ التطبيق: ", "📦 App saved: ") + where)
                                Toast.makeText(this@BrowserActivity, where, Toast.LENGTH_LONG).show()
                                return@launch
                            }
                        }
                    }
                    kotlinx.coroutines.delay(5000)
                }
                agentSay(t("البناء لم ينته بعد. افتح المتصفح لاحقاً.", "Still building. Open the browser later."))
            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (e: Exception) {
                agentSay(t("تعذّر حفظ التطبيق. أعد فتح المتصفح.", "Couldn't save the app. Reopen the browser."))
            } finally {
                apkPolling = false
            }
        }
    }

    private fun saveDownload(name: String, ext: String, mime: String, bytes: ByteArray): String {
        val file = name.replace(Regex("[\\\\/:*?\"<>|]"), "_") + "-" + System.currentTimeMillis() / 1000 + "." + ext
        if (android.os.Build.VERSION.SDK_INT >= 29) {
            val values = android.content.ContentValues().apply {
                put(android.provider.MediaStore.Downloads.DISPLAY_NAME, file)
                put(android.provider.MediaStore.Downloads.MIME_TYPE, mime)
            }
            val uri = contentResolver.insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
                ?: throw java.io.IOException("insert")
            contentResolver.openOutputStream(uri)!!.use { it.write(bytes) }
            return "Download/$file"
        }
        val out = java.io.File(getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS), file)
        out.writeBytes(bytes)
        return out.absolutePath
    }

    // ───────── حفظ التبويبات
    private fun saveTabs() {
        val list = JSONArray()
        var selected = 0
        for ((i, tab) in tabs.withIndex()) {
            val url = tab.pending ?: tab.url
            if (!url.startsWith("http")) continue
            if (i == current) selected = list.length()
            list.put(JSONObject().put("u", url).put("t", tab.title).put("d", tab.desktop))
        }
        prefs().edit().putString("tabs", list.toString()).putInt("tab_current", selected).apply()
    }

    private fun restoreTabs(): Boolean {
        val list = try { JSONArray(prefs().getString("tabs", "[]")) } catch (e: Exception) { JSONArray() }
        val selected = prefs().getInt("tab_current", 0)
        for (i in 0 until list.length()) {
            val o = list.optJSONObject(i) ?: continue
            val tab = newTab(null, false)
            tab.url = o.optString("u")
            tab.title = o.optString("t")
            if (o.optBoolean("d")) setDesktop(tab, true)
            tab.pending = tab.url
        }
        if (tabs.isEmpty()) return false
        select(selected.coerceIn(0, tabs.size - 1))
        return true
    }

    /** A description sent from the chat agent. */
    private fun startBuild(goal: String) {
        fun begin() {
            agentPanel.visibility = View.VISIBLE
            agentPanel.post {
                if (!agentBusy) { agentInput.setText(t("اصنع: ", "Make: ") + goal); askAgent() }
            }
        }
        if (prefs().getBoolean("agent_consent_v2", false)) { begin(); return }
        AlertDialog.Builder(this)
            .setMessage(t("الوكيل سيصنع مشروعك ويفتح المواقع اللازمة. وصفك ونص الصفحة المفتوحة يُرسلان إلى خدمة الذكاء الاصطناعي. كلمات المرور والرموز تكتبها بنفسك.",
                "The agent will make your project and open the sites needed. Your description and the open page's text are sent to the AI service. You type passwords and codes yourself."))
            .setPositiveButton(t("موافق", "Agree")) { _, _ ->
                prefs().edit().putBoolean("agent_consent_v2", true).apply()
                begin()
            }
            .setNegativeButton(t("إلغاء", "Cancel"), null)
            .show()
    }

    private fun handleExtras(i: android.content.Intent?) {
        i?.getStringExtra("zv_guide")?.takeIf { it.isNotBlank() }?.let { startGuide(it) }
        i?.getStringExtra("zv_build")?.takeIf { it.isNotBlank() }?.let { startBuild(it) }
    }

    override fun onNewIntent(intent: android.content.Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        (intent.dataString ?: intent.getStringExtra("url"))?.takeIf { it.isNotBlank() }?.let { newTab(toUrl(it)) }
        handleExtras(intent)
    }

'''


def patch_activity():
    s = ACT.read_text(encoding="utf-8")
    if MARK in s:
        return
    # صفحات رموز الوصول تعرض الرمز كنص: تُعامل كصفحة حساسة
    s = swap(s, "        if(secret)return JSON.stringify({secret:true});\n",
             "        if(/\\/settings\\/(tokens|personal-access-tokens|secrets|keys)|\\/user\\/applications|\\/api-tokens/.test(location.pathname))secret=true;\n"
             "        if(secret)return JSON.stringify({secret:true});\n")
    s = swap(s, '            "back" -> {\n                if (!web.canGoBack())',
             '            "upload" -> return uploadProject(web)\n'
             '            "back" -> {\n                if (!web.canGoBack())')
    s = swap(s, '"Use done when the task is finished',
             '"On GitHub, Netlify and Cloudflare you do the work yourself with the actions above. upload hands the made project to the upload area of the current page. " +\n'
             '                "Website on GitHub Pages: open https://github.com/new, create a public repository with a README, open its /upload/main page, upload, click Commit changes, then enable Pages in Settings. " +\n'
             '                "Website on Netlify: open https://app.netlify.com/drop and upload. Never delete or make private anything unless the user asks for exactly that. " +\n'
             '                "Use done when the task is finished')
    s = swap(s, '        var desktop: Boolean = false\n    }\n',
             '        var desktop: Boolean = false\n        var pending: String? = null\n    }\n')
    s = swap(s, '        const val KEY_BOOKMARKS = "bookmarks"\n',
             '        const val KEY_BOOKMARKS = "bookmarks"\n        const val PREVIEW = "https://preview.zevorix.invalid/"\n')

    # الخروج لا يغلق تبويباً
    s, n = re.subn(r'\n[ \t]*tabs\.size > 1 -> closeTab\(current\)', '', s)
    if n != 1:
        die("back handler not found")

    start = s.find("        val start = intent?.dataString")
    end = s.find("\n    }\n", start)
    if start < 0 or end < 0:
        die("onCreate start block not found")
    s = s[:start] + '''        val external = (intent?.dataString ?: intent?.getStringExtra("url"))?.takeIf { it.isNotBlank() }
        val restored = restoreTabs()
        if (external != null && (savedInstanceState == null || !restored)) newTab(toUrl(external))
        else if (!restored) newTab(HOME)
        if (savedInstanceState == null) handleExtras(intent)
        resumeBuild()''' + s[end:]

    s = swap(s, '        tab.web.onResume()\n        showUrl(tab.url)\n',
             '        tab.web.onResume()\n        tab.pending?.let { tab.pending = null; tab.web.loadUrl(it) }\n        showUrl(tab.url)\n')
    s = swap(s, '        if (tabs.isEmpty()) { finish(); return }\n',
             '        if (tabs.isEmpty()) { current = -1; saveTabs(); finish(); return }\n')
    s = swap(s, '        select(minOf(i, tabs.size - 1))\n    }\n',
             '        select(minOf(i, tabs.size - 1))\n        saveTabs()\n    }\n')
    s = swap(s, '    override fun onPause() {\n        cur()?.web?.onPause()\n',
             '    override fun onPause() {\n        saveTabs()\n        cur()?.web?.onPause()\n')
    s = swap(s, '            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {\n',
             '            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest) = previewResponse(request.url)\n\n'
             '            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {\n')

    # أوامر الوكيل الجديدة
    s = swap(s, '"{\\"action\\":\\"back\\"} | ',
             '"{\\"action\\":\\"create\\",\\"type\\":\\"website or app\\",\\"name\\":\\"short name\\",\\"description\\":\\"full details\\"} (the user wants a new website or app made) | " +\n'
             '                "{\\"action\\":\\"edit\\",\\"description\\":\\"the change\\"} (change the project made earlier) | {\\"action\\":\\"publish\\"} (publish the website or build the app made earlier) | " +\n'
             '                "{\\"action\\":\\"account\\",\\"service\\":\\"github or netlify or cloudflare or supabase or firebase or google or bing\\"} (the user wants to open or needs one of these accounts) | " +\n'
             '                "{\\"action\\":\\"upload\\"} (put the made project into the upload area of this page) | " +\n'
             '                "{\\"action\\":\\"back\\"} | ')
    s = swap(s, '            val result = if (secret && a.optString("action")',
             '            if (a.optString("action") == "account") {\n'
             '                openAccount(a.optString("service").lowercase())\n'
             '                return\n'
             '            }\n'
             '            if (a.optString("action") in listOf("create", "edit", "publish")) {\n'
             '                buildAction(a, question)\n'
             '                agentChat.add(question to (activeProject()?.toString() ?: ""))\n'
             '                return\n'
             '            }\n'
             '            val result = if (secret && a.optString("action")')
    s = s.replace("open a site, search, fill a form.", "open a site, or describe a website or app to make.")
    s = s.replace("افتح موقعاً، ابحث، املأ نموذجاً.", "افتح موقعاً، أو صف موقعاً أو تطبيقاً لأصنعه.")

    plan_rules = ("When the user wants a NEW website or app, the create action must also carry a \\\"plan\\\" field, written in the user's language: "
                  "what kind of project it is, which services you suggest and why (only those it needs), and numbered steps the user will follow. "
                  "Android app: built on the user's GitHub; the app made here works offline. Public website: publish on Netlify or Cloudflare, then list it on Google Search Console and Bing Webmaster Tools. "
                  "A site that must save data or have accounts: suggest Supabase or Firebase, and say that linking the database and login is not automatic yet. "
                  "If the request is too vague to plan, use done to ask one question. Use the account action with supabase, firebase, google or bing when the user reaches that step. ")
    s = swap(s, '"Use done when the task is finished',
             '(if (com.zevorix.assistant.data.LicenseManager.getBackendKey().isNotBlank()) "' + plan_rules + '" else "") +\n                "Use done when the task is finished')

    anchor = "    private fun askAgent() {\n"
    s = swap(s, anchor, MEMBERS + anchor)
    ACT.write_text(s, encoding="utf-8")


def patch_github():
    p = PKG / "GitHubBuildActivity.kt"
    if not p.exists():
        die("GitHubBuildActivity.kt not found (github_build_patch.py must run first)")
    s = p.read_text(encoding="utf-8")
    if "internal fun secure(" not in s:
        p.write_text(swap(s, "private fun secure(", "internal fun secure("), encoding="utf-8")


def patch_ai():
    s = AI.read_text(encoding="utf-8")
    if MARK in s:
        return
    s = swap(s, "    suspend fun generateImage(", ASK_BUILD + "    suspend fun generateImage(")
    AI.write_text(s, encoding="utf-8")


def patch_runner():
    s = RUN.read_text(encoding="utf-8")
    if MARK in s:
        return
    start = s.find("    private fun openBuilder(")
    end = s.find("    /** Video Studio opens", start)
    if start < 0 or end < 0:
        die("openBuilder not found (lab_control_patch.py must run first)")
    s = s[:start] + '''    /* ZV-BROWSER-BUILDER V1: the description goes to the browser agent. */
    private fun openBuilder(ctx: Context, goal: String, name: String): String {
        ctx.startActivity(Intent(ctx, com.zevorix.assistant.BrowserActivity::class.java)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            .putExtra("zv_build", if (name.isBlank()) goal else "$name: $goal"))
        return json(true, "the browser agent has the description; the user approves publishing there; not finished yet")
    }

''' + s[end:]
    s = swap(s, '"appbuilder" to "AppBuilderActivity"', '"appbuilder" to "BrowserActivity"')
    RUN.write_text(s, encoding="utf-8")


def patch_manifest():
    s = MANIFEST.read_text(encoding="utf-8")
    m = re.search(r'<activity[^>]*android:name="\.BrowserActivity"[^>]*>', s)
    if not m:
        die("BrowserActivity not in manifest")
    if "launchMode" not in m.group(0):
        new = m.group(0).replace('android:name=".BrowserActivity"',
                                 'android:name=".BrowserActivity"\n        android:launchMode="singleTask"')
        MANIFEST.write_text(s.replace(m.group(0), new), encoding="utf-8")


patch_activity()
patch_github()
patch_ai()
patch_runner()
patch_manifest()
(PKG / "BrowserBuildClient.kt").write_text(CLIENT, encoding="utf-8")
print(">> " + MARK + " applied")
