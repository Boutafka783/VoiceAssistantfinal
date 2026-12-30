"""Premium mode: active while the license has credits; otherwise the app is exactly the free one."""
import pathlib, re, sys

ROOT = pathlib.Path("app/src/main/java/com/zevorix/assistant")

# "--assets" runs BEFORE the WebView encryption step: lifts the workshop agent limits for licenses with points.
if "--assets" in sys.argv:
    P = "(!!(window.Android&&Android.isPremium&&Android.isPremium()))"
    edits = {
        "var MAX = cfg.max || 5,": f"var MAX = {P} ? 999 : (cfg.max || 5),",
        "var MAX = 8, LIMIT = 18000,": f"var MAX = {P} ? 999 : 8, LIMIT = {P} ? 180000 : 18000,",
        "var MAX_COMPS = 150, MAX_WIRES = 300;": f"var MAX_COMPS = {P} ? Infinity : 150, MAX_WIRES = {P} ? Infinity : 300;",
        "if (cfg.maxPrompt && prompt.length > cfg.maxPrompt)": f"if (!{P} && cfg.maxPrompt && prompt.length > cfg.maxPrompt)",
    }
    done = dict.fromkeys(edits, 0)
    for f in pathlib.Path("app/src/main/assets").rglob("*"):
        if f.suffix not in (".js", ".html"): continue
        s = f.read_text(encoding="utf-8", errors="surrogateescape"); new = s
        for old, repl in edits.items():
            done[old] += new.count(old); new = new.replace(old, repl)
        if new != s: f.write_text(new, encoding="utf-8", errors="surrogateescape")
    missing = [k for k, n in done.items() if not n]
    if missing: sys.exit(f"premium_mode_patch: asset anchors not found: {missing}")
    bridges = 0
    for f in ROOT.rglob("*Activity.kt"):
        s = f.read_text(encoding="utf-8")
        new, n = re.subn(r"@JavascriptInterface(\s+)fun askAi\(",
            r"@android.webkit.JavascriptInterface\n        fun isPremium(): Boolean = com.zevorix.assistant.data.PremiumMode.active\n\n        @JavascriptInterface\1fun askAi(", s)
        if n: f.write_text(new, encoding="utf-8"); bridges += n
    if not bridges: sys.exit("premium_mode_patch: anchor not found: workshop bridges")
    print(f">> Workshop limits lifted for premium: {done}, bridges: {bridges}")
    sys.exit(0)

(ROOT / "data/PremiumMode.kt").write_text(r'''package com.zevorix.assistant.data

import android.content.Context
import android.content.SharedPreferences
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.zevorix.assistant.BuildConfig
import kotlinx.coroutines.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject

object PremiumMode {
    var points by mutableStateOf(0); private set
    var plan by mutableStateOf(0); private set
    var active by mutableStateOf(false); private set
    var auto by mutableStateOf(true); private set
    var showDashboard by mutableStateOf(false)

    val paid = listOf(AiProvider.OPENAI, AiProvider.CLAUDE, AiProvider.DEEPSEEK, AiProvider.GEMINI)
    private val paidGemini = listOf("gemini-3.8-flash", "gemini-4-hydrogen", "gemini-4-neon", "gemini-4-carbon", "gemini-4-argon")
    fun modelsFor(p: AiProvider): List<String> =
        if (active && p == AiProvider.GEMINI) paidGemini else AiSettings.modelsFor(p)
    private fun isPaid(p: AiProvider) =
        p in paid && (p != AiProvider.GEMINI || AiSettings.model(p) in paidGemini)
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val http = OkHttpClient()
    private var prefs: SharedPreferences? = null
    val server = BuildConfig.VIDEO_SERVER_URL.trim()
        .ifBlank { "https://voiceassistantfinal.enzonic.dev" }
        .let { if (it.startsWith("http")) it else "https://$it" }
        .replace("/api/generate-video", "").removeSuffix("/api").trimEnd('/')

    fun visibleProviders(): List<AiProvider> = if (active) paid else AiProvider.values().toList()

    fun init(context: Context) {
        if (prefs != null) return
        val p = context.applicationContext.getSharedPreferences("premium_mode", Context.MODE_PRIVATE)
        prefs = p
        auto = p.getBoolean("auto", true)
        plan = p.getInt("plan", 0)
        points = p.getInt("points", 0)
        active = p.getBoolean("active", false)
    }

    fun chooseAuto(on: Boolean) {
        auto = on
        prefs?.edit()?.putBoolean("auto", on)?.apply()
    }

    /** Server balance is the only truth. A network error keeps the last known state. */
    suspend fun refresh() = withContext(Dispatchers.IO) {
        val key = LicenseManager.getBackendKey()
        val did = CreditsManager.currentDeviceId()
        if (did.isEmpty()) return@withContext
        val balance = runCatching {
            val body = JSONObject().put("licenseKey", key).put("deviceId", did).toString()
                .toRequestBody("application/json".toMediaType())
            http.newCall(Request.Builder().url("$server/api/balance").post(body).build())
                .execute().use { r ->
                    when {
                        r.isSuccessful -> JSONObject(r.body?.string().orEmpty()).getInt("credits")
                        r.code in listOf(400, 403, 404) -> 0
                        else -> null
                    }
                }
        }.getOrNull() ?: return@withContext
        withContext(Dispatchers.Main) { apply(balance) }
    }

    private fun apply(balance: Int) {
        val p = prefs ?: return
        // A higher balance means a new top-up: the plan is the smallest pack that holds it.
        if (balance > points || plan == 0) {
            plan = listOf(100, 350, 800, 1800).firstOrNull { it >= balance } ?: balance
        }
        points = balance
        val now = balance > 0
        if (now && !active) {
            p.edit().putString("free_choice", AiSettings.selectedProvider().name)
                .putString("free_gemini", AiSettings.model(AiProvider.GEMINI)).apply()
            if (!isPaid(AiSettings.selectedProvider())) AiSettings.setSelectedProvider(AiProvider.OPENAI)
            showDashboard = true
        } else if (!now && active) {
            val old = runCatching { AiProvider.valueOf(p.getString("free_choice", "")!!) }.getOrDefault(AiProvider.GEMINI)
            AiSettings.setSelectedProvider(old)
            p.getString("free_gemini", null)?.let { AiSettings.setModel(AiProvider.GEMINI, it) }
            showDashboard = false
        }
        active = now
        p.edit().putInt("points", points).putInt("plan", plan).putBoolean("active", active).apply()
    }

    private const val CODE_STYLE = "How to work on code files: " +
        "Read the code you were given before answering, and follow its existing style. " +
        "Find the real cause of a problem, and make the smallest complete change that fixes it, following the file editing rules above. " +
        "Check your change against the places that call or depend on it. " +
        "If you need a part of the project that you were not given, ask for it instead of guessing. " +
        "You cannot run or build code here, so never say that you tested it. " +
        "Reply in the user's language: say briefly what you changed, why, and what still needs checking."

    /** Cheapest model that is still good enough for the task. */
    private fun pick(text: String): Pair<AiProvider, String> {
        val t = text.lowercase()
        fun has(vararg w: String) = w.any { it in t }
        val code = has("```", "code", "bug", "error", "kotlin", "python", "javascript", "كود", "برمج", "خطأ")
        return when {
            (code && t.length > 1500) || t.length > 12000 || has("architecture", "refactor", "معمارية", "إعادة هيكلة") ->
                AiProvider.CLAUDE to "claude-sonnet-5-5"
            code -> AiProvider.OPENAI to "gpt-6.1-terra"
            has("prove", "equation", "calculate", "math", "برهن", "معادلة", "احسب", "رياضيات") ->
                AiProvider.DEEPSEEK to "deepseek-v4-pro"
            has("story", "poem", "email", "article", "قصة", "قصيدة", "رسالة", "مقال") ->
                AiProvider.CLAUDE to "claude-haiku-5-5"
            has("translate", "summar", "ترجم", "لخص", "تلخيص") -> AiProvider.DEEPSEEK to "deepseek-flash"
            else -> AiProvider.OPENAI to "gpt-6-luna"
        }
    }

    /** Workshop agent: paid models only. Auto = Claude Sonnet, manual = the model the user picked. */
    fun workshop(body: JSONObject): JSONObject {
        if (!active) return body
        val selected = AiSettings.selectedProvider().takeIf { isPaid(it) } ?: AiProvider.OPENAI
        val provider = if (auto) AiProvider.CLAUDE else selected
        val model = if (auto) "claude-sonnet-5-5" else AiSettings.model(selected)
        val name = provider.name.lowercase()
        body.put("licenseKey", LicenseManager.getBackendKey())
            .put("provider", name).put("providers", JSONArray(listOf(name)))
            .put("models", JSONObject().put(name, model)).put("model", model).put("fallback", false)
        scope.launch { delay(8000); refresh() }
        return body
    }

    /** Last step before a chat request leaves the app. Free mode: the body is returned untouched. */
    fun routed(body: JSONObject): String {
        if (!active) return body.toString()
        val history = body.optJSONArray("messages")
        val sent = body.optString("systemPrompt") +
            history?.optJSONObject(history.length() - 1)?.optString("content").orEmpty()
        val codeFile = "=== BEGIN FILE:" in sent || "----- end of " in sent
        if (codeFile) body.put("systemPrompt", body.optString("systemPrompt") + "\n\n" + CODE_STYLE)
        if (auto) {
            val messages = body.optJSONArray("messages")
            val last = messages?.optJSONObject(messages.length() - 1)?.optString("content").orEmpty()
            // Pictures and PDFs need a model that can read them (DeepSeek cannot).
            val hasFiles = (body.optJSONArray("attachments")?.length() ?: 0) > 0
            val (provider, model) = if (codeFile) AiProvider.CLAUDE to "claude-sonnet-5-5"
                else if (hasFiles) AiProvider.OPENAI to "gpt-6-luna" else pick(last)
            val name = provider.name.lowercase()
            val models = body.optJSONObject("models") ?: JSONObject()
            body.put("provider", name).put("providers", JSONArray(listOf(name)))
                .put("models", models.put(name, model)).put("model", model)
        }
        scope.launch { delay(8000); refresh() }
        return body.toString()
    }
}
''', encoding="utf-8")

(ROOT / "ui/components/PremiumSection.kt").write_text(r'''package com.zevorix.assistant.ui.components

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import com.zevorix.assistant.data.AiSettings
import com.zevorix.assistant.data.PremiumMode
import kotlinx.coroutines.delay

val PremiumColors = darkColorScheme(
    primary = Color(0xFFE9B949), onPrimary = Color(0xFF1C1503),
    secondary = Color(0xFF5FD4C4), background = Color(0xFF101433), onBackground = Color(0xFFEEF0FF),
    surface = Color(0xFF161B42), onSurface = Color(0xFFEEF0FF),
    surfaceVariant = Color(0xFF222957),
    surfaceContainerLowest = Color(0xFF0C0F29), surfaceContainerLow = Color(0xFF161B42),
    surfaceContainer = Color(0xFF1B2150), surfaceContainerHigh = Color(0xFF222957),
    surfaceContainerHighest = Color(0xFF2A3268), onSurfaceVariant = Color(0xFFB9BFE6)
)

/** Lives in the theme: keeps the balance fresh and shows the points screen. */
@Composable
fun PremiumHost() {
    val context = androidx.compose.ui.platform.LocalContext.current
    LaunchedEffect(Unit) {
        PremiumMode.init(context)
        while (true) { PremiumMode.refresh(); delay(30_000) }
    }
    if (PremiumMode.active && PremiumMode.showDashboard) {
        Dialog(onDismissRequest = { PremiumMode.showDashboard = false }) {
            Surface(shape = MaterialTheme.shapes.extraLarge) {
                Column(Modifier.padding(24.dp).fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("رصيدك / Your points", style = MaterialTheme.typography.titleMedium)
                    Spacer(Modifier.height(16.dp))
                    Box(contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(
                            progress = { PremiumMode.points.toFloat() / PremiumMode.plan.coerceAtLeast(1) },
                            modifier = Modifier.size(180.dp), strokeWidth = 12.dp,
                            trackColor = MaterialTheme.colorScheme.surfaceVariant
                        )
                        Text("${PremiumMode.points}", fontSize = 48.sp, color = MaterialTheme.colorScheme.primary)
                    }
                    Spacer(Modifier.height(12.dp))
                    Text("الباقة / Plan: ${PremiumMode.plan}")
                    Spacer(Modifier.height(16.dp))
                    Button(onClick = { PremiumMode.showDashboard = false }) { Text("ابدأ / Start") }
                }
            }
        }
    }
}

@Composable
fun PremiumModelSection() {
    val state by AiSettings.state.collectAsState()
    Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)) {
        TextButton(onClick = { PremiumMode.showDashboard = true }) {
            Text("★ ${PremiumMode.points} / ${PremiumMode.plan} نقطة")
        }
        val context = androidx.compose.ui.platform.LocalContext.current
        OutlinedButton(
            onClick = { context.startActivity(android.content.Intent(context, com.zevorix.assistant.CodeAgentActivity::class.java)) },
            modifier = Modifier.fillMaxWidth()
        ) { Text("الوكيل البرمجي / Code agent") }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("اختيار تلقائي / Auto", style = MaterialTheme.typography.titleSmall)
                Text(
                    if (PremiumMode.auto) "أرخص نموذج مناسب لكل مهمة" else "أنت تختار النموذج",
                    style = MaterialTheme.typography.bodySmall
                )
            }
            Switch(checked = PremiumMode.auto, onCheckedChange = { PremiumMode.chooseAuto(it) })
        }
        Text("الصور: Nano Banana 2\nالفيديو: Gemini Omni Flash", style = MaterialTheme.typography.bodySmall)
        Column(Modifier.heightIn(max = 260.dp).verticalScroll(rememberScrollState())) {
            PremiumMode.paid.forEach { provider ->
                Text(provider.title, style = MaterialTheme.typography.labelLarge, modifier = Modifier.padding(top = 8.dp))
                AiSettings.modelsFor(provider).forEach { name ->
                    val choose = { AiSettings.setSelectedProvider(provider); AiSettings.setModel(provider, name) }
                    Row(
                        Modifier.fillMaxWidth().clickable(enabled = !PremiumMode.auto) { choose() },
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        RadioButton(
                            selected = !PremiumMode.auto && state.selected == provider && state.models[provider] == name,
                            enabled = !PremiumMode.auto, onClick = { choose() }
                        )
                        Text(name)
                    }
                }
            }
        }
    }
}
''', encoding="utf-8")

def sub(path, pattern, repl, what):
    s = path.read_text(encoding="utf-8")
    new, n = re.subn(pattern, repl, s)
    if not n: sys.exit(f"premium_mode_patch: anchor not found: {what}")
    path.write_text(new, encoding="utf-8")
    print(f"  {what}: {n}")

C = "com.zevorix.assistant.ui.components."
sub(ROOT / "ui/components/ModelPickerSection.kt", r"(fun ModelPickerSection\([^\n]*\) \{\n)",
    r"\1    if (com.zevorix.assistant.data.PremiumMode.active) { PremiumModelSection(); return }\n", "sidebar")

theme = next(p for p in ROOT.rglob("*.kt") if "fun VoiceAssistantTheme(" in p.read_text(encoding="utf-8"))
sub(theme, r"colorScheme = colorScheme,(\s*typography = Typography,\s*content = )content",
    r"colorScheme = colorScheme,\1{ " + C + r"PremiumHost(); content() }", "theme")

sub(theme, r"(colorScheme = colorScheme\.toAmoled\(\)\n)",
    r"\1    if (com.zevorix.assistant.data.PremiumMode.active) colorScheme = " + C + r"PremiumColors\n", "colors")
sub(theme, r"(isAppearanceLight\w+Bars = )!darkTheme", r"\1!(darkTheme || com.zevorix.assistant.data.PremiumMode.active)", "status bar")

# Images: one paid Gemini image model. Video already sends VIDEO_MODEL (Gemini Omni Flash).
PM = "com.zevorix.assistant.data.PremiumMode.active"
sub(ROOT / "data/AiSettings.kt", r"fun imageModel\(\): String = ", "fun imageModel(): String = if (" + PM + r') "gemini" else ', "image engine")
ai = ROOT / "data/AiChatService.kt"
sub(ai, r'\.apply \{ if \((imageModel|AiSettings\.imageModel\(\)) == "recraft"\) put\("model", "recraft-v4\.1-flash-v2"\) \}',
    r'\g<0>\n            .apply { if (' + PM + r') put("model", "gemini-3.1-flash-image") }', "image model")
sub(ai, r"val isFreeMode = !PaymentConfigManager\.isPaymentEnabled\.value", r"\g<0> && !" + PM, "image license key")

(ROOT / "CodeAgentActivity.kt").write_text(r'''package com.zevorix.assistant

import android.content.Context
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.zevorix.assistant.data.CreditsManager
import com.zevorix.assistant.data.LicenseManager
import com.zevorix.assistant.data.PremiumMode
import com.zevorix.assistant.ui.theme.VoiceAssistantTheme
import kotlinx.coroutines.*
import okhttp3.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import okio.BufferedSink
import okio.source
import org.json.JSONObject

private val http = OkHttpClient.Builder()
    .writeTimeout(120, java.util.concurrent.TimeUnit.SECONDS)
    .readTimeout(120, java.util.concurrent.TimeUnit.SECONDS).build()

private fun url(path: String) = "${PremiumMode.server}/api/code-agent/jobs$path"

private fun owned(path: String) = Request.Builder().url(url(path))
    .header("x-license", LicenseManager.getBackendKey())
    .header("x-device", CreditsManager.currentDeviceId()).build()

private fun displayName(context: Context, uri: Uri): String =
    context.contentResolver.query(uri, arrayOf(android.provider.OpenableColumns.DISPLAY_NAME), null, null, null)
        ?.use { if (it.moveToFirst()) it.getString(0) else null } ?: "file"

// Streams straight from storage, so the file size is not limited by the phone's memory.
private fun fileBody(context: Context, uri: Uri) = object : RequestBody() {
    override fun contentType() = "application/octet-stream".toMediaType()
    override fun writeTo(sink: BufferedSink) {
        context.contentResolver.openInputStream(uri)!!.use { sink.writeAll(it.source()) }
    }
}

private fun start(context: Context, files: List<Uri>, task: String): String {
    val form = MultipartBody.Builder().setType(MultipartBody.FORM)
        .addFormDataPart("licenseKey", LicenseManager.getBackendKey())
        .addFormDataPart("deviceId", CreditsManager.currentDeviceId())
        .addFormDataPart("task", task)
    files.forEach { form.addFormDataPart("project", displayName(context, it), fileBody(context, it)) }
    val body = form.build()
    val request = Request.Builder().url(url("")).post(body)
        .header("x-license", LicenseManager.getBackendKey())
        .header("x-device", CreditsManager.currentDeviceId()).build()
    return http.newCall(request).execute().use { r ->
        val text = r.body?.string().orEmpty()
        check(r.isSuccessful) {
            when (r.code) {
                402 -> "لا توجد نقاط كافية"
                429 -> "لديك مهمة قيد التنفيذ"
                413 -> "الملف أكبر من حد الخادم"
                503 -> "الوكيل غير مفعّل في الخادم"
                else -> "تعذّر بدء المهمة (${r.code})"
            }
        }
        JSONObject(text).getString("id")
    }
}

internal class AgentResult(val report: String, val diff: String, val name: String, val bytes: ByteArray, val canContinue: Boolean)

// The chat screen uses the same agent: upload, follow, download.
internal class AgentGone(message: String) : Exception(message)

internal suspend fun startAgentJob(files: List<Pair<String, ByteArray>>, task: String): String =
    withContext(Dispatchers.IO) {
        val form = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("licenseKey", LicenseManager.getBackendKey())
            .addFormDataPart("deviceId", CreditsManager.currentDeviceId())
            .addFormDataPart("task", task.take(8000))
        files.forEach { (name, bytes) ->
            form.addFormDataPart("project", name, bytes.toRequestBody("application/octet-stream".toMediaType()))
        }
        val request = Request.Builder().url(url("")).post(form.build())
            .header("x-license", LicenseManager.getBackendKey())
            .header("x-device", CreditsManager.currentDeviceId()).build()
        http.newCall(request).execute().use { r ->
            check(r.isSuccessful) {
                when (r.code) {
                    402 -> "لا توجد نقاط كافية"
                    429 -> "لديك مهمة قيد التنفيذ"
                    else -> "تعذّر بدء الوكيل (${r.code})"
                }
            }
            JSONObject(r.body?.string().orEmpty()).getString("id")
        }
    }

// The text of the question asked before the agent spends points.
internal suspend fun codeAgentEstimate(): String = withContext(Dispatchers.IO) {
    runCatching {
        val request = Request.Builder().url("${PremiumMode.server}/api/code-agent/estimate")
            .header("x-license", LicenseManager.getBackendKey())
            .header("x-device", CreditsManager.currentDeviceId()).build()
        http.newCall(request).execute().use { r ->
            check(r.isSuccessful)
            val j = JSONObject(r.body?.string().orEmpty())
            val balance = j.getInt("balance")
            val high = j.getInt("high")
            "رصيدك: $balance نقطة\nالتكلفة التقريبية: من ${j.getInt("low")} إلى $high نقطة (حتى ${j.getInt("steps")} خطوة).\n" +
                (if (balance < high) "⚠ قد لا يكفي رصيدك لإكمال المهمة.\n" else "") +
                "يُخصم حسب الاستهلاك الفعلي، وقد يزيد للمشاريع الضخمة. هل تبدأ؟"
        }
    }.getOrDefault("تعذّر عرض الرصيد والتكلفة الآن. هل تريد المتابعة؟")
}

// A job that stopped at the step limit goes on in the same conversation; follow it again with the same id.
internal suspend fun continueAgentJob(id: String) {
    withContext(Dispatchers.IO) {
        val request = owned("/$id/continue").newBuilder().post(ByteArray(0).toRequestBody(null)).build()
        http.newCall(request).execute().use { r ->
            check(r.isSuccessful) {
                when (r.code) {
                    402 -> "لا توجد نقاط كافية"
                    429 -> "لديك مهمة قيد التنفيذ"
                    404, 409 -> "انتهت صلاحية المهمة، ابدأ مهمة جديدة"
                    else -> "تعذّرت المتابعة (${r.code})"
                }
            }
        }
    }
}

internal suspend fun followAgentJob(id: String, progress: (String) -> Unit): AgentResult {
    var misses = 0
    while (true) {
        delay(3000)
        val reply = withContext(Dispatchers.IO) {
            runCatching { http.newCall(owned("/$id")).execute().use { it.code to it.body?.string().orEmpty() } }.getOrNull()
        }
        val json = reply?.takeIf { it.first == 200 }?.let { runCatching { JSONObject(it.second) }.getOrNull() }
        if (json == null) {
            if (reply?.first == 404) throw AgentGone("انتهت صلاحية المهمة")
            check(++misses < 40) { "انقطع الاتصال. أعد فتح التطبيق لاستعادة النتيجة" }
            continue
        }
        misses = 0
        val spent = json.optInt("spent")
        if (json.optString("status") == "running") {
            val lines = json.optJSONArray("log")
            val last = if (lines == null || lines.length() == 0) "" else lines.getString(lines.length() - 1)
            progress("الوكيل البرمجي يعمل... النقاط: $spent\n$last")
            continue
        }
        if (json.optString("status") != "done") throw AgentGone("توقف الوكيل بسبب خطأ. النقاط المستهلكة: $spent")
        val bytes = withContext(Dispatchers.IO) {
            http.newCall(owned("/$id/result")).execute().use { r ->
                check(r.isSuccessful) { "تعذّر تنزيل النتيجة" }
                r.body!!.bytes()
            }
        }
        val note = when (json.optString("stopped")) {
            "points" -> "توقف لنفاد النقاط، والنتيجة قد تكون ناقصة."
            "steps" -> "بلغ حد الخطوات، والنتيجة قد تكون ناقصة."
            else -> "النقاط المستهلكة: $spent"
        }
        return AgentResult((json.optString("report") + "\n\n" + note).trim(), json.optString("diff"),
            json.optString("name").ifEmpty { "project-updated.zip" }, bytes, json.optBoolean("canContinue"))
    }
}

internal fun saveToDownloads(context: Context, name: String, bytes: ByteArray): String {
    if (android.os.Build.VERSION.SDK_INT >= 29) {
        val values = android.content.ContentValues().apply {
            put(android.provider.MediaStore.MediaColumns.DISPLAY_NAME, name)
            put(android.provider.MediaStore.MediaColumns.MIME_TYPE, "application/octet-stream")
            put(android.provider.MediaStore.MediaColumns.RELATIVE_PATH, "Download/Zevorix")
        }
        val target = context.contentResolver.insert(android.provider.MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)!!
        context.contentResolver.openOutputStream(target)!!.use { it.write(bytes) }
        return "Download/Zevorix/$name"
    }
    val file = java.io.File(context.getExternalFilesDir(null), name)
    file.writeBytes(bytes)
    return file.absolutePath
}

class CodeAgentActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { VoiceAssistantTheme { Surface(Modifier.fillMaxSize()) { CodeAgentScreen() } } }
    }
}

@Composable
private fun CodeAgentScreen() {
    val context = androidx.compose.ui.platform.LocalContext.current
    val prefs = remember { context.getSharedPreferences("code_agent", Context.MODE_PRIVATE) }
    val scope = rememberCoroutineScope()
    var files by remember { mutableStateOf<List<Uri>>(emptyList()) }
    var resultName by remember { mutableStateOf("project-updated.zip") }
    var task by remember { mutableStateOf("") }
    var job by remember { mutableStateOf(prefs.getString("job", "").orEmpty()) }
    var status by remember { mutableStateOf("") }
    var log by remember { mutableStateOf("") }
    var report by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var canContinue by remember { mutableStateOf(false) }
    var round by remember { mutableStateOf(0) }
    var question by remember { mutableStateOf<Pair<String, () -> Unit>?>(null) }
    fun confirmFirst(action: () -> Unit) {
        busy = true
        scope.launch { question = codeAgentEstimate() to action }
    }

    val pick = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { files = it }
    val save = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { target ->
        if (target != null) scope.launch {
            status = runCatching {
                withContext(Dispatchers.IO) {
                    http.newCall(owned("/$job/result")).execute().use { r ->
                        check(r.isSuccessful)
                        context.contentResolver.openOutputStream(target)!!.use { out -> r.body!!.byteStream().copyTo(out) }
                    }
                }
                "حُفظ الملف"
            }.getOrDefault("تعذّر التنزيل")
        }
    }

    // Follow the job; leaving the screen and coming back resumes it.
    LaunchedEffect(job, round) {
        while (job.isNotEmpty()) {
            val reply = withContext(Dispatchers.IO) {
                runCatching { http.newCall(owned("/$job")).execute().use { it.code to it.body?.string().orEmpty() } }.getOrNull()
            }
            if (reply == null) { status = "لا يوجد اتصال، أعيد المحاولة"; delay(5000); continue }
            if (reply.first == 404) { status = "انتهت صلاحية المهمة"; prefs.edit().remove("job").apply(); job = ""; break }
            val json = runCatching { JSONObject(reply.second) }.getOrNull()
            if (json == null) { delay(5000); continue }
            val lines = json.optJSONArray("log")
            log = if (lines == null) "" else (0 until lines.length()).joinToString("\n") { lines.getString(it) }
            report = json.optString("report")
            resultName = json.optString("name").ifEmpty { "project-updated.zip" }
            val state = json.optString("status")
            val spent = json.optInt("spent")
            canContinue = json.optBoolean("canContinue")
            status = when {
                state == "running" -> "يعمل... النقاط المستهلكة: $spent"
                state == "error" -> "توقف بسبب خطأ. النقاط المستهلكة: $spent"
                json.optString("stopped") == "points" -> "توقف لنفاد النقاط"
                json.optString("stopped") == "steps" -> "بلغ حد الخطوات. النقاط: $spent"
                else -> "انتهى. النقاط المستهلكة: $spent"
            }
            if (state != "running") { PremiumMode.refresh(); break }
            delay(3000)
        }
    }

    Column(
        Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        question?.let { (text, action) ->
            val cancel = { question = null; busy = false }
            AlertDialog(
                onDismissRequest = cancel,
                title = { Text("🪙 رصيدك قبل التنفيذ") },
                text = { Text(text) },
                confirmButton = { TextButton(onClick = { question = null; action() }) { Text("تشغيل") } },
                dismissButton = { TextButton(onClick = cancel) { Text("إلغاء") } }
            )
        }
        Text("الوكيل البرمجي", style = MaterialTheme.typography.headlineSmall)
        Text("يُرسل مشروعك إلى خدمات خارجية لتنفيذ المهمة. لا تضع فيه كلمات سر أو مفاتيح.",
            style = MaterialTheme.typography.bodySmall)
        OutlinedButton(onClick = { pick.launch(arrayOf("*/*")) }) {
            Text(if (files.isEmpty()) "اختر ملفات أو مشروع ZIP" else "تم اختيار ${files.size} ✓")
        }
        val names = remember(files) { files.joinToString("\n") { displayName(context, it) } }
        if (names.isNotEmpty()) Text(names, style = MaterialTheme.typography.bodySmall)
        OutlinedTextField(value = task, onValueChange = { task = it.take(8000) },
            label = { Text("ماذا تريد من الوكيل؟") }, minLines = 3, modifier = Modifier.fillMaxWidth())
        Button(
            enabled = !busy && files.isNotEmpty() && task.isNotBlank() && PremiumMode.active,
            onClick = { confirmFirst {
                log = ""; report = ""; status = "جارٍ الرفع..."; canContinue = false
                scope.launch {
                    runCatching { withContext(Dispatchers.IO) { start(context, files, task) } }
                        .onSuccess { prefs.edit().putString("job", it).apply(); job = it }
                        .onFailure { status = it.message ?: "تعذّر بدء المهمة" }
                    busy = false
                }
            } },
            modifier = Modifier.fillMaxWidth()
        ) { Text("ابدأ العمل") }
        if (job.isNotEmpty() && canContinue) {
            Button(
                enabled = !busy,
                onClick = { confirmFirst {
                    scope.launch {
                        runCatching { continueAgentJob(job) }
                            .onSuccess { canContinue = false; status = "يعمل..."; round++ }
                            .onFailure { status = "بلغ حد الخطوات. " + (it.message ?: "تعذّرت المتابعة") }
                        busy = false
                    }
                } },
                modifier = Modifier.fillMaxWidth()
            ) { Text("متابعة") }
        }
        if (status.isNotEmpty()) Text(status, color = MaterialTheme.colorScheme.primary)
        if (log.isNotEmpty()) Text(log, style = MaterialTheme.typography.bodySmall)
        if (report.isNotEmpty()) Text(report)
        if (job.isNotEmpty() && (status.startsWith("انتهى") || status.startsWith("توقف لنفاد") || status.startsWith("بلغ"))) {
            Button(onClick = { save.launch(resultName) }, modifier = Modifier.fillMaxWidth()) {
                Text("تنزيل النتيجة")
            }
        }
    }
}
''', encoding="utf-8")
sub(pathlib.Path("app/src/main/AndroidManifest.xml"), r"</application>",
    '    <activity android:name="com.zevorix.assistant.CodeAgentActivity" android:exported="false" />\n    </application>', "code agent screen")

# Licensed chat: code edits and big / multiple files go to the code agent, and the result is shown in the chat.
ROUTE = r'''    private val agentVerbs = Regex(
        "(^|\\s|و)(عدل|اصلح|أصلح|صلح|اضف|أضف|ضيف|غير|حسن|طور|احذف|امسح|استبدل|اجعل|خلي|خله|اكتب|انشئ|أنشئ|حدث)" +
            "|\\b(fix|edit|add|change|update|refactor|remove|delete|implement|improve|make|rewrite)\\b",
        RegexOption.IGNORE_CASE
    )

    private fun agentRoute(clean: String, attachments: List<com.zevorix.assistant.data.AttachmentData>, lang: AppLanguage): Boolean {
        if (!com.zevorix.assistant.data.PremiumMode.active) return false
        val stopped = agentPrefs().getString("continue_id", null)
        if (stopped != null && attachments.isEmpty() &&
            clean.trim().trimEnd('.', '!') in setOf("متابعة", "تابع", "أكمل", "اكمل", "continue")) {
            continueAgent(stopped, clean)
            return true
        }
        val wantsEdit = agentVerbs.containsMatchIn(clean.replace(Regex("[\\u064B-\\u0652]"), ""))
        val media = attachments.any {
            it.mime.startsWith("image/") || it.mime.startsWith("video/") || it.mime.startsWith("audio/") || it.mime == "application/pdf"
        }
        if (media) return false
        val working = ai.workingFile
        val files: List<Pair<String, ByteArray>>
        var uri: String? = null
        if (attachments.isNotEmpty()) {
            val zip = attachments.any { it.name.endsWith(".zip", true) }
            if (!zip && attachments.any { decodeUtf8(it.bytes) == null }) return false
            if (!zip && !wantsEdit && attachments.size == 1 && attachments[0].bytes.size <= 100_000) return false
            files = attachments.map { it.name to it.bytes }
            if (attachments.size == 1) uri = attachments[0].uri
        } else {
            if (working == null || !wantsEdit) return false
            files = listOf(working.name to working.content.toByteArray(Charsets.UTF_8))
            uri = working.uri
        }
        val names = files.joinToString("، ") { it.first }
        repository.addUserMessage((if (attachments.isEmpty()) "" else "📎 $names\n") + clean)
        repository.addAssistantPlaceholder("يُرسل الملف إلى الوكيل البرمجي (خدمة تنفيذ خارجية)...")
        _uiState.update { it.copy(status = AssistantStatus.PROCESSING, partialText = "") }
        viewModelScope.launch {
            try {
                if (!confirmCodeAgent()) {
                    repository.updateLastMessage("تم الإلغاء. لم يُخصم شيء.")
                    _uiState.update { it.copy(status = AssistantStatus.IDLE, partialText = "") }
                    return@launch
                }
                val task = clean.ifEmpty { "اقرأ الملفات واشرح ما تفعله ومشاكلها الواضحة دون تعديل." }
                val id = com.zevorix.assistant.startAgentJob(files, task)
                // Saved so the result can be picked up if the app is closed before the agent finishes.
                val single = files.singleOrNull()
                withContext(Dispatchers.IO) {
                    if (single != null) agentOriginal().writeBytes(single.second)
                    agentPrefs().edit().remove("continue_id").putString("id", id).putString("name", single?.first).putString("uri", uri).apply()
                }
                finishAgent(id, single, uri)
            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (e: Exception) {
                repository.updateLastMessage(e.message ?: "تعذّر تشغيل الوكيل")
            }
            com.zevorix.assistant.data.PremiumMode.refresh()
            _uiState.update { it.copy(status = AssistantStatus.IDLE, partialText = "") }
        }
        return true
    }

    // Same confirmation dialog as the app agent, with the balance and the estimate.
    private suspend fun confirmCodeAgent(): Boolean {
        val text = com.zevorix.assistant.codeAgentEstimate()
        val answer = kotlinx.coroutines.CompletableDeferred<Boolean>()
        agentConfirmDeferred = answer
        _uiState.update { it.copy(agentConfirm = text) }
        return answer.await()
    }

    private fun agentPrefs() = getApplication<Application>().getSharedPreferences("chat_agent", 0)
    private fun agentOriginal() = File(getApplication<Application>().filesDir, "chat_agent_original")

    private fun clearAgentJob() {
        agentPrefs().edit().clear().apply()
        agentOriginal().delete()
    }

    private suspend fun finishAgent(id: String, single: Pair<String, ByteArray>?, uri: String?) {
        val result = try {
            com.zevorix.assistant.followAgentJob(id) { repository.updateLastMessage(it) }
        } catch (e: com.zevorix.assistant.AgentGone) {
            clearAgentJob()
            throw e
        }
        val app = getApplication<Application>()
        val changed = single == null || !result.bytes.contentEquals(single.second)
        var text = result.report
        val blocks = ArrayList<CodeBlock>()
        if (result.diff.isNotBlank()) blocks.add(CodeBlock("diff", result.diff))
        if (changed) {
            val saved = withContext(Dispatchers.IO) {
                if (single != null) com.zevorix.assistant.saveToDownloads(app, single.first + ".bak", single.second)
                com.zevorix.assistant.saveToDownloads(app, result.name, result.bytes)
            }
            text += "\n\nحُفظت النتيجة في: $saved"
            val content = if (single != null && result.name == single.first) decodeUtf8(result.bytes) else null
            if (content != null) {
                ai.workingFile = com.zevorix.assistant.data.WorkingFile(result.name, uri, content)
                _uiState.update { it.copy(workingFileName = result.name) }
                if (result.bytes.size <= 100_000) blocks.add(CodeBlock("", content.trimEnd(), true, result.name, uri))
            }
        }
        clearAgentJob()
        if (result.canContinue) {
            text += "\n\nاكتب «متابعة» لإكمال المهمة."
            val keep = single != null && result.name == single.first
            withContext(Dispatchers.IO) { if (keep) agentOriginal().writeBytes(result.bytes) }
            agentPrefs().edit().putString("continue_id", id)
                .putString("continue_name", if (keep) result.name else null).putString("continue_uri", uri).apply()
        }
        repository.updateLastMessage(text, blocks)
    }

    private fun continueAgent(id: String, typed: String) {
        repository.addUserMessage(typed)
        repository.addAssistantPlaceholder("الوكيل البرمجي يتابع المهمة...")
        _uiState.update { it.copy(status = AssistantStatus.PROCESSING, partialText = "") }
        viewModelScope.launch {
            try {
                val name = agentPrefs().getString("continue_name", null)
                val uri = agentPrefs().getString("continue_uri", null)
                val single = if (name != null && agentOriginal().exists()) {
                    name to withContext(Dispatchers.IO) { agentOriginal().readBytes() }
                } else {
                    null
                }
                if (!confirmCodeAgent()) {
                    repository.updateLastMessage("تم الإلغاء. لم يُخصم شيء.")
                    _uiState.update { it.copy(status = AssistantStatus.IDLE, partialText = "") }
                    return@launch
                }
                com.zevorix.assistant.continueAgentJob(id)
                // Same keys as a new job, so closing the app during the run can still recover the result.
                agentPrefs().edit().remove("continue_id").putString("id", id).putString("name", name).putString("uri", uri).apply()
                finishAgent(id, single, uri)
            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (e: Exception) {
                repository.updateLastMessage(e.message ?: "تعذّرت المتابعة")
            }
            com.zevorix.assistant.data.PremiumMode.refresh()
            _uiState.update { it.copy(status = AssistantStatus.IDLE, partialText = "") }
        }
    }

    // Picks up a chat agent job that was still running when the app was closed.
    init {
        viewModelScope.launch {
            kotlinx.coroutines.delay(3000)
            val id = agentPrefs().getString("id", null) ?: return@launch
            var waited = 0
            while (!com.zevorix.assistant.data.PremiumMode.active && waited++ < 30) kotlinx.coroutines.delay(1000)
            if (!com.zevorix.assistant.data.PremiumMode.active || _uiState.value.status == AssistantStatus.PROCESSING) return@launch
            _uiState.update { it.copy(status = AssistantStatus.PROCESSING, partialText = "") }
            repository.addAssistantPlaceholder("أستعيد نتيجة الوكيل البرمجي...")
            try {
                val name = agentPrefs().getString("name", null)
                val single = if (name != null && agentOriginal().exists()) {
                    name to withContext(Dispatchers.IO) { agentOriginal().readBytes() }
                } else {
                    null
                }
                finishAgent(id, single, agentPrefs().getString("uri", null))
            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (e: Exception) {
                repository.updateLastMessage(e.message ?: "تعذّر استعادة المهمة")
            }
            _uiState.update { it.copy(status = AssistantStatus.IDLE, partialText = "") }
        }
    }

'''
VM = ROOT / "viewmodel/MainViewModel.kt"
for name, files in (("sendTyped", "listOfNotNull(attachment)"), ("sendTypedMulti", "attachments")):
    sub(VM, r"(fun " + name + r"\([\s\S]*?AppLanguage\.detect\(clean\)\n)",
        r"\1        if (agentRoute(clean, " + files + r", lang)) return\n", "agent route " + name)
s = VM.read_text(encoding="utf-8")
if s.count("    fun sendTyped(") != 1: sys.exit("premium_mode_patch: anchor not found: sendTyped")
VM.write_text(s.replace("    fun sendTyped(", ROUTE + "    fun sendTyped("), encoding="utf-8")

total = 0
for p in ROOT.rglob("*.kt"):
    s = p.read_text(encoding="utf-8")
    new, n = re.subn(r'(\.url\("\$BACKEND_BASE/api/ai/chat(?:/stream)?"\)\s*\.post\()body\.toString\(\)',
                     r"\1com.zevorix.assistant.data.PremiumMode.routed(body)", s)
    if "/ui/" in p.as_posix():   # other model lists hide the free engines too
        new = new.replace("AiProvider.values().forEach { provider ->",
                          "com.zevorix.assistant.data.PremiumMode.visibleProviders().forEach { provider ->")
        new = new.replace("AiSettings.modelsFor(provider)", "com.zevorix.assistant.data.PremiumMode.modelsFor(provider)")
    total += n
    if new != s: p.write_text(new, encoding="utf-8")
if not total: sys.exit("premium_mode_patch: anchor not found: chat requests")
sites = 0
for p in ROOT.rglob("*.kt"):
    s = p.read_text(encoding="utf-8")
    new, n = re.subn(r'post\(base \+ "(/api/ai/(?:circuit|chat))", (dedicated|buildChatRequest\(\))\)',
                     r'post(base + "\1", com.zevorix.assistant.data.PremiumMode.workshop(\2))', s)
    if n: p.write_text(new, encoding="utf-8"); sites += n
if not sites: sys.exit("premium_mode_patch: anchor not found: workshop agent")
print(f"  workshop agent: {sites}")
W = "com.zevorix.assistant.data.PremiumMode.workshop"
sub(ROOT / "MechSimulatorActivity.kt", r'(\.url\("\$base/api/ai/circuit"\)\s*\.post\()body\.toString\(\)',
    r"\1" + W + "(body).toString()", "mech workshop")
if (ROOT / "service/AppBuilderClient.kt").exists():
    sub(ROOT / "service/AppBuilderClient.kt", r"(private fun postJson\(baseUrl: String, path: String, body: JSONObject, readTimeoutMs: Int\): Reply \{\n)",
        r'\1        if (path == "/api/ai/chat") ' + W + "(body)\n", "app builder")
print(f">> Premium mode added ({total} chat request sites).")
