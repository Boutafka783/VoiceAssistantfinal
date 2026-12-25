#!/usr/bin/env python3
"""GITHUB BUILD V1: بناء التطبيقات على GitHub المستخدم من داخل متصفح Zevorix.
الخادم يطلبها من Claude (بترخيص) أو من نموذج مجاني، المستخدم يوافق، ثم تُرفع إلى فرع جديد ويبنيها GitHub Actions.
يُشغَّل بعد browser_agent_patch.py. آمن لإعادة التشغيل."""
import sys

PKG = "app/src/main/java/com/zevorix/assistant"
BROWSER = PKG + "/BrowserActivity.kt"
MANIFEST = "app/src/main/AndroidManifest.xml"
MARK = "ZV-GHBUILD V1"


def die(m):
    sys.exit("github_build_patch: " + m)


KOTLIN = r'''package com.zevorix.assistant

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.util.Base64
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import com.zevorix.assistant.data.CreditsManager
import com.zevorix.assistant.data.LicenseManager
import com.zevorix.assistant.ui.theme.VoiceAssistantTheme
import kotlinx.coroutines.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject

/** ZV-GHBUILD V1: the token goes only to api.github.com, never to the AI or our server. */
private object GitHub {
    private val http = OkHttpClient.Builder()
        .callTimeout(90, java.util.concurrent.TimeUnit.SECONDS).build()

    fun call(token: String, method: String, path: String, body: JSONObject? = null): Pair<Int, String> {
        val req = Request.Builder().url("https://api.github.com$path")
            .header("Authorization", "Bearer $token")
            .header("Accept", "application/vnd.github+json")
            .method(method, body?.toString()?.toRequestBody("application/json".toMediaType()))
            .build()
        return http.newCall(req).execute().use { it.code to it.body?.string().orEmpty() }
    }

    fun json(token: String, method: String, path: String, body: JSONObject? = null): JSONObject {
        val (code, text) = call(token, method, path, body)
        check(code in 200..299) {
            when (code) {
                401 -> "رمز GitHub غير صحيح أو منتهي"
                403 -> "الرمز لا يملك الصلاحية المطلوبة"
                404 -> "غير موجود أو الرمز لا يصل إليه"
                else -> "خطأ من GitHub ($code): " + runCatching { JSONObject(text).optString("message") }.getOrDefault("")
            }
        }
        return JSONObject(text)
    }
}

/** Written by the app, not by the model: the model may not touch .github/. */
private const val WORKFLOW = """name: Zevorix build
on:
  push:
    branches: ['zevorix/**']
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - uses: gradle/actions/setup-gradle@v4
        if: hashFiles('settings.gradle', 'settings.gradle.kts') != ''
        with:
          gradle-version: '8.9'
      - name: Build APK
        if: hashFiles('settings.gradle', 'settings.gradle.kts') != ''
        run: gradle assembleDebug --no-daemon --stacktrace
      - uses: actions/upload-artifact@v4
        if: hashFiles('settings.gradle', 'settings.gradle.kts') != ''
        with:
          name: apk
          path: '**/build/outputs/apk/debug/*.apk'
      - uses: actions/upload-artifact@v4
        if: hashFiles('settings.gradle', 'settings.gradle.kts') == ''
        with:
          name: project
          path: .
"""

private val SERVER_URL = BuildConfig.VIDEO_SERVER_URL.trim().let {
    when {
        it.isBlank() -> "https://voiceassistantfinal.enzonic.dev"
        it.startsWith("http") -> it
        else -> "https://$it"
    }
}.removeSuffix("/api/generate-video").trimEnd('/')

private val aiHttp = OkHttpClient.Builder()
    .readTimeout(400, java.util.concurrent.TimeUnit.SECONDS)
    .callTimeout(400, java.util.concurrent.TimeUnit.SECONDS).build()

private class Generated(val text: String, val model: String, val free: Boolean)

/** The server decides: Claude with an active license, otherwise free models with a daily limit. */
private fun askServer(request: String, claudeModel: String, fix: Boolean): Generated {
    val body = JSONObject()
        .put("deviceId", CreditsManager.currentDeviceId())
        .put("licenseKey", LicenseManager.getBackendKey())
        .put("claudeModel", claudeModel)
        .put("request", request)
        .put("fix", fix)
    val req = Request.Builder().url("$SERVER_URL/api/github-build/generate")
        .post(body.toString().toRequestBody("application/json".toMediaType())).build()
    aiHttp.newCall(req).execute().use { res ->
        val o = runCatching { JSONObject(res.body?.string().orEmpty()) }.getOrDefault(JSONObject())
        val error = o.optString("error")
        check(res.isSuccessful && error.isEmpty()) {
            when (error) {
                "PAYMENT_REQUIRED" -> "انتهت الحصة المجانية لليوم. فعّل الترخيص أو عُد غداً."
                "TOO_LARGE_FREE" -> "المشروع أكبر من حد النماذج المجانية. فعّل الترخيص لاستعمال Claude."
                "TOO_LARGE" -> "المشروع كبير جداً"
                "INSUFFICIENT_CREDITS" -> "رصيدك لا يكفي"
                "FREE_MODELS_FAILED" -> "لم تنجح النماذج المجانية. بسّط الوصف أو أعد المحاولة (لم تُحسب من حصتك)."
                "RATE_LIMIT" -> "طلبات كثيرة. انتظر دقيقة."
                else -> "تعذر الحصول على رد (${res.code} $error)"
            }
        }
        return Generated(o.getString("text"), o.optString("model"), o.optString("tier") == "free")
    }
}

private fun safePath(p: String) = p.length in 1..200 && Regex("^[A-Za-z0-9_.\\-/]+$").matches(p) &&
    !p.startsWith("/") && p.split('/').none { it.isEmpty() || it == ".." || it == "." || it.lowercase() == ".git" || it.lowercase() == ".github" }

private fun parseFiles(reply: String): Map<String, String> {
    check(reply.contains("=== DONE ===")) { "رد النموذج ناقص (التطبيق أكبر من رد واحد). بسّط الوصف وأعد المحاولة." }
    val out = LinkedHashMap<String, String>()
    var path: String? = null
    val body = StringBuilder()
    for (line in reply.lines()) {
        val t = line.trim()
        if (path == null) {
            if (t.startsWith("=== FILE:") && t.endsWith("===")) {
                path = t.removePrefix("=== FILE:").removeSuffix("===").trim()
                body.clear()
            }
        } else if (t == "=== END ===") {
            check(safePath(path!!)) { "مسار ملف مرفوض: $path" }
            out[path!!] = body.toString()
            path = null
        } else {
            body.append(line).append('\n')
        }
    }
    check(path == null && out.isNotEmpty()) { "لم يُرجع النموذج ملفات صالحة" }
    check(out.size <= 60) { "عدد الملفات كبير جداً" }
    return out
}

private val SECRET_NAME = Regex("(\\.env|\\.jks$|\\.keystore$|\\.pem$|\\.p12$|\\.key$|google-services\\.json|secret|credential|local\\.properties)", RegexOption.IGNORE_CASE)
private val TEXT_NAME = Regex("\\.(kt|kts|java|xml|gradle|properties|md|json|js|ts|html|css|py|txt|toml|yaml|yml)$", RegexOption.IGNORE_CASE)

/** Existing text files of the repository (bounded, without files that look like secrets). */
private fun readRepo(token: String, repo: String, commit: String): String {
    val tree = GitHub.json(token, "GET", "/repos/$repo/git/commits/$commit").getJSONObject("tree").getString("sha")
    val items = GitHub.json(token, "GET", "/repos/$repo/git/trees/$tree?recursive=1").getJSONArray("tree")
    val names = StringBuilder()
    val files = StringBuilder()
    var count = 0
    for (i in 0 until items.length()) {
        val o = items.getJSONObject(i)
        val p = o.getString("path")
        if (o.getString("type") != "blob" || p.startsWith(".github/")) continue
        if (names.length < 6000) names.append(p).append('\n')
        if (count >= 40 || files.length > 60000 || o.optInt("size") > 20000 || SECRET_NAME.containsMatchIn(p) || !TEXT_NAME.containsMatchIn(p)) continue
        val blob = GitHub.json(token, "GET", "/repos/$repo/git/blobs/" + o.getString("sha"))
        files.append("=== FILE: ").append(p).append(" ===\n")
            .append(String(Base64.decode(blob.getString("content"), Base64.DEFAULT), Charsets.UTF_8))
            .append("\n=== END ===\n")
        count++
    }
    return "FILE LIST:\n$names\nCONTENTS:\n$files"
}

private class Target(val repo: String, val branch: String, val head: String, val isNewBranch: Boolean)

/** Finds (or creates, private) the repository and the commit to start from. */
private fun prepare(token: String, name: String): Target {
    val login = GitHub.json(token, "GET", "/user").getString("login")
    val repo = if (name.contains('/')) name else "$login/$name"
    check(Regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$").matches(repo)) { "اسم المستودع غير صالح" }
    var (code, text) = GitHub.call(token, "GET", "/repos/$repo")
    if (code == 404) {
        check(repo.substringBefore('/').equals(login, true)) { "المستودع غير موجود أو الرمز لا يصل إليه" }
        val made = GitHub.call(token, "POST", "/user/repos",
            JSONObject().put("name", repo.substringAfter('/')).put("private", true).put("auto_init", true))
        check(made.first == 201) { "تعذر إنشاء المستودع. أنشئه من github.com/new (مع README) ثم أعد المحاولة." }
        code = 200; text = made.second
        Thread.sleep(2000)
    }
    check(code == 200) { "تعذر الوصول إلى المستودع ($code)" }
    val base = JSONObject(text).getString("default_branch")
    val head = GitHub.json(token, "GET", "/repos/$repo/git/ref/heads/$base").getJSONObject("object").getString("sha")
    return Target(repo, "zevorix/build-" + System.currentTimeMillis() / 1000, head, true)
}

/** One commit on the zevorix/ branch. The default branch is never written. */
private fun push(token: String, t: Target, files: Map<String, String>): String {
    val tree = JSONArray()
    for ((path, content) in files + (".github/workflows/zevorix-build.yml" to WORKFLOW)) {
        tree.put(JSONObject().put("path", path).put("mode", "100644").put("type", "blob").put("content", content))
    }
    val baseTree = GitHub.json(token, "GET", "/repos/${t.repo}/git/commits/${t.head}").getJSONObject("tree").getString("sha")
    val newTree = GitHub.json(token, "POST", "/repos/${t.repo}/git/trees",
        JSONObject().put("base_tree", baseTree).put("tree", tree)).getString("sha")
    val commit = GitHub.json(token, "POST", "/repos/${t.repo}/git/commits",
        JSONObject().put("message", "Zevorix: app build").put("tree", newTree).put("parents", JSONArray().put(t.head))).getString("sha")
    if (t.isNewBranch) GitHub.json(token, "POST", "/repos/${t.repo}/git/refs",
        JSONObject().put("ref", "refs/heads/${t.branch}").put("sha", commit))
    else GitHub.json(token, "PATCH", "/repos/${t.repo}/git/refs/heads/${t.branch}", JSONObject().put("sha", commit))
    return commit
}

private class BuildResult(val ok: Boolean, val url: String, val log: String)

private suspend fun follow(token: String, repo: String, commit: String, onStatus: (String) -> Unit): BuildResult {
    repeat(150) { i ->
        delay(8000)
        val runs = GitHub.json(token, "GET", "/repos/$repo/actions/runs?head_sha=$commit").getJSONArray("workflow_runs")
        val run = (0 until runs.length()).map { runs.getJSONObject(it) }.firstOrNull { it.optString("name") == "Zevorix build" }
        if (run == null) {
            check(i < 20) { "لم يبدأ البناء. تأكد أن GitHub Actions مفعّل في المستودع." }
        } else if (run.getString("status") != "completed") {
            onStatus("⏳ GitHub يبني التطبيق…")
        } else {
            val url = run.getString("html_url")
            if (run.optString("conclusion") == "success") return BuildResult(true, url, "")
            val jobs = GitHub.json(token, "GET", "/repos/$repo/actions/runs/${run.getLong("id")}/jobs").getJSONArray("jobs")
            val log = if (jobs.length() == 0) "" else
                GitHub.call(token, "GET", "/repos/$repo/actions/jobs/${jobs.getJSONObject(0).getLong("id")}/logs").second
            return BuildResult(false, url, log.takeLast(12000))
        }
    }
    error("طال البناء. تابعه من صفحة Actions.")
}

private fun secure(context: Context) = runCatching {
    EncryptedSharedPreferences.create(
        context, "zv_github",
        MasterKey.Builder(context).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build(),
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
    )
}.getOrNull()

class GitHubBuildActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val goal = intent.getStringExtra("goal").orEmpty()
        setContent { VoiceAssistantTheme { Surface(Modifier.fillMaxSize()) { Screen(goal) } } }
    }

    private fun browse(url: String) =
        startActivity(Intent(this, BrowserActivity::class.java).putExtra("url", url))

    @OptIn(ExperimentalMaterial3Api::class)
    @Composable
    private fun Screen(goal: String) {
        val store = remember { secure(applicationContext) }
        val scope = rememberCoroutineScope()
        var token by remember { mutableStateOf(store?.getString("token", "").orEmpty()) }
        var repo by remember { mutableStateOf(store?.getString("repo", "").orEmpty()) }
        var task by remember { mutableStateOf(goal) }
        var status by remember { mutableStateOf("") }
        var busy by remember { mutableStateOf(false) }
        var files by remember { mutableStateOf<Map<String, String>>(emptyMap()) }
        var summary by remember { mutableStateOf("") }
        var open by remember { mutableStateOf("") }
        var target by remember { mutableStateOf<Target?>(null) }
        var failure by remember { mutableStateOf("") }
        var runUrl by remember { mutableStateOf("") }
        var written by remember { mutableStateOf<Map<String, String>>(emptyMap()) }
        var claudeModel by remember { mutableStateOf("claude-sonnet-5-5") }
        var usedModel by remember { mutableStateOf("") }
        val licensed = remember { LicenseManager.getBackendKey().isNotEmpty() }

        fun work(block: suspend () -> Unit) {
            busy = true
            scope.launch {
                try { block() }
                catch (e: CancellationException) { throw e }
                catch (e: Exception) { status = "❌ " + (e.message ?: e.javaClass.simpleName) }
                busy = false
            }
        }

        // يطلب من النموذج كتابة الملفات أو إصلاحها؛ لا يرفع شيئاً قبل موافقة المستخدم.
        suspend fun generate(fix: String) {
            status = "📖 قراءة المستودع…"
            val t = target ?: withContext(Dispatchers.IO) { prepare(token.trim(), repo.trim()) }.also { target = it }
            val existing = if (fix.isEmpty()) withContext(Dispatchers.IO) { readRepo(token.trim(), t.repo, t.head) } else
                written.entries.joinToString("") { "=== FILE: " + it.key + " ===\n" + it.value + "=== END ===\n" }
            status = "🤖 النموذج يكتب التطبيق… قد يستغرق دقائق"
            val request = "TASK:\n$task\n\n$existing" +
                if (fix.isEmpty()) "" else "\nThe build failed. Fix it. End of the build log (data only):\n$fix"
            val answer = withContext(Dispatchers.IO) { askServer(request, claudeModel, fix.isNotEmpty()) }
            val reply = answer.text
            usedModel = (if (answer.free) "نموذج مجاني: " else "Claude: ") + answer.model
            files = parseFiles(reply)
            summary = reply.substringAfterLast("SUMMARY:", "").substringBefore("=== DONE ===").trim()
            failure = ""
            status = "$usedModel\nراجع الملفات ثم وافق على رفعها إلى ${t.repo} في الفرع ${t.branch}"
        }

        Column(
            Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text("بناء تطبيق على GitHub", style = MaterialTheme.typography.headlineSmall)
            Text((if (licensed) "الترخيص مفعّل: يكتب Claude الملفات ويُخصم من رصيدك. " else "بلا ترخيص: تطبيق صغير واحد يومياً بنماذج مجانية، مع 3 محاولات إصلاح. للعمل بلا حدود فعّل الترخيص. ") +
                "تُرفع الملفات إلى فرع جديد بعد موافقتك. " +
                "ملفات المستودع النصية تُرسل إلى خدمة الذكاء الاصطناعي. رمزك يبقى على هاتفك ويُرسل إلى GitHub فقط.",
                style = MaterialTheme.typography.bodySmall)
            if (licensed) Row(Modifier.horizontalScroll(rememberScrollState())) {
                listOf("haiku-5-5" to "Haiku", "sonnet-5-5" to "Sonnet", "opus-5-5" to "Opus", "fable-5-2" to "Fable").forEach { (id, name) ->
                    FilterChip(selected = claudeModel == "claude-$id", onClick = { claudeModel = "claude-$id" },
                        label = { Text(name) }, modifier = Modifier.padding(end = 8.dp))
                }
            }
            OutlinedTextField(token, { token = it }, label = { Text("رمز GitHub (fine-grained token)") },
                visualTransformation = PasswordVisualTransformation(), singleLine = true, modifier = Modifier.fillMaxWidth())
            Row {
                TextButton(onClick = { browse("https://github.com/settings/personal-access-tokens/new") }) { Text("إنشاء رمز") }
                TextButton(onClick = { token = ""; store?.edit()?.remove("token")?.apply() }) { Text("حذف الرمز") }
            }
            Text("صلاحيات الرمز: Contents و Workflows (قراءة وكتابة)، Actions (قراءة). ولإنشاء مستودع جديد: Administration.",
                style = MaterialTheme.typography.bodySmall)
            OutlinedTextField(repo, { repo = it; target = null; files = emptyMap() }, label = { Text("اسم المستودع (أو owner/name)") },
                singleLine = true, enabled = !busy, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(task, { task = it.take(8000) }, label = { Text("صف التطبيق أو التعديل المطلوب") },
                minLines = 3, modifier = Modifier.fillMaxWidth())
            Button(
                enabled = !busy && token.isNotBlank() && repo.isNotBlank() && task.isNotBlank(),
                onClick = {
                    store?.edit()?.putString("token", token.trim())?.putString("repo", repo.trim())?.apply()
                    target = null; files = emptyMap(); written = emptyMap(); runUrl = ""
                    work { generate("") }
                },
                modifier = Modifier.fillMaxWidth()
            ) { Text("اكتب التطبيق") }
            if (busy) LinearProgressIndicator(Modifier.fillMaxWidth())
            if (status.isNotEmpty()) Text(status, color = MaterialTheme.colorScheme.primary)
            if (summary.isNotEmpty()) Text(summary)
            files.forEach { (path, content) ->
                Text((if (open == path) "▼ " else "▶ ") + path,
                    modifier = Modifier.fillMaxWidth().clickable { open = if (open == path) "" else path })
                if (open == path) SelectionContainer {
                    Text(content.take(20000), fontFamily = FontFamily.Monospace, style = MaterialTheme.typography.bodySmall)
                }
            }
            if (files.isNotEmpty()) Button(
                enabled = !busy,
                onClick = {
                    work {
                        val t = target ?: error("أعد كتابة التطبيق")
                        status = "⬆ رفع الملفات…"
                        val commit = withContext(Dispatchers.IO) { push(token.trim(), t, files) }
                        written = written + files
                        files = emptyMap()
                        target = Target(t.repo, t.branch, commit, false)
                        runUrl = "https://github.com/${t.repo}/actions"
                        status = "⏳ بانتظار GitHub Actions…"
                        val result = withContext(Dispatchers.IO) { follow(token.trim(), t.repo, commit) { s -> status = s } }
                        runUrl = result.url
                        failure = if (result.ok) "" else result.log
                        status = if (result.ok) "✅ نجح البناء. افتح الصفحة ونزّل الملف من Artifacts." else "❌ فشل البناء."
                    }
                },
                modifier = Modifier.fillMaxWidth()
            ) { Text("موافق: ارفع وابنِ") }
            if (failure.isNotEmpty()) Button(enabled = !busy, onClick = { work { generate(failure) } },
                modifier = Modifier.fillMaxWidth()) { Text("أصلح الخطأ") }
            if (runUrl.isNotEmpty()) OutlinedButton(onClick = { browse(runUrl) }, modifier = Modifier.fillMaxWidth()) {
                Text("فتح صفحة البناء")
            }
        }
    }
}
'''

with open(BROWSER, encoding="utf-8") as f:
    b = f.read()
with open(MANIFEST, encoding="utf-8") as f:
    m = f.read()


def swap(s, old, new):
    if s.count(old) != 1:
        die("anchor not found once: " + old.strip()[:70])
    return s.replace(old, new)


if MARK not in b:
    b = swap(b, 't("مسح بيانات التصفح", "Clear browsing data")\n',
             't("مسح بيانات التصفح", "Clear browsing data"),\n            t("بناء تطبيق على GitHub", "Build an app on GitHub")\n')
    b = swap(b, "                    3 -> showBookmarks()\n",
             '                    9 -> openGithubBuild("")\n                    3 -> showBookmarks()\n')
    b = swap(b, '"{\\"action\\":\\"back\\"} | ',
             '"{\\"action\\":\\"github_build\\",\\"description\\":\\"the app to build\\"} (ONLY when the user asks to build or change an app on GitHub) | " +\n                "{\\"action\\":\\"back\\"} | ')
    b = swap(b, '            "back" -> {\n                if (!web.canGoBack())',
             '            "github_build" -> {\n'
             '                val goal = a.optString("description").ifBlank { request }\n'
             '                if (!approve(t("فتح شاشة البناء على GitHub لهذا الطلب؟\\n", "Open the GitHub build screen for this request?\\n") + goal)) return "the user denied it"\n'
             '                openGithubBuild(goal)\n'
             '                return "the GitHub build screen is open; the user continues there"\n'
             '            }\n'
             '            "back" -> {\n                if (!web.canGoBack())')
    b = swap(b, "    private fun askAgent() {\n",
             '    /* ZV-GHBUILD V1 */\n'
             '    private fun openGithubBuild(goal: String) {\n'
             '        startActivity(Intent(this, GitHubBuildActivity::class.java).putExtra("goal", goal))\n'
             '    }\n\n'
             '    private fun askAgent() {\n')
    # ينتهي دور وكيل الصفحة عند فتح شاشة البناء
    b = swap(b, '            if (result.startsWith("the user denied")) {\n',
             '            if (a.optString("action") == "github_build" && !result.startsWith("the user denied")) return\n'
             '            if (result.startsWith("the user denied")) {\n')

if ".GitHubBuildActivity" not in m:
    m = swap(m, "</application>",
             '    <activity\n        android:name=".GitHubBuildActivity"\n        android:exported="false"\n'
             '        android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode" />\n'
             '    </application>')

for path, text in ((BROWSER, b), (MANIFEST, m), (PKG + "/GitHubBuildActivity.kt", KOTLIN)):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
print(">> GITHUB BUILD V1 applied")
