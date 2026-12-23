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

    val paid = listOf(AiProvider.OPENAI, AiProvider.CLAUDE, AiProvider.DEEPSEEK)
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val http = OkHttpClient()
    private var prefs: SharedPreferences? = null
    private val server = BuildConfig.VIDEO_SERVER_URL.trim()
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
            p.edit().putString("free_choice", AiSettings.selectedProvider().name).apply()
            if (AiSettings.selectedProvider() !in paid) AiSettings.setSelectedProvider(AiProvider.OPENAI)
            showDashboard = true
        } else if (!now && active) {
            val old = runCatching { AiProvider.valueOf(p.getString("free_choice", "")!!) }.getOrDefault(AiProvider.GEMINI)
            AiSettings.setSelectedProvider(old)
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
        val selected = AiSettings.selectedProvider().takeIf { it in paid } ?: AiProvider.OPENAI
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
    r'\g<0>\n            .apply { if (' + PM + r') put("model", IMAGE_MODEL) }', "image model")
sub(ai, r"val isFreeMode = !PaymentConfigManager\.isPaymentEnabled\.value", r"\g<0> && !" + PM, "image license key")

total = 0
for p in ROOT.rglob("*.kt"):
    s = p.read_text(encoding="utf-8")
    new, n = re.subn(r'(\.url\("\$BACKEND_BASE/api/ai/chat(?:/stream)?"\)\s*\.post\()body\.toString\(\)',
                     r"\1com.zevorix.assistant.data.PremiumMode.routed(body)", s)
    if "/ui/" in p.as_posix():   # other model lists hide the free engines too
        new = new.replace("AiProvider.values().forEach { provider ->",
                          "com.zevorix.assistant.data.PremiumMode.visibleProviders().forEach { provider ->")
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
sub(ROOT / "service/AppBuilderClient.kt", r"(private fun postJson\(baseUrl: String, path: String, body: JSONObject, readTimeoutMs: Int\): Reply \{\n)",
    r'\1        if (path == "/api/ai/chat") ' + W + "(body)\n", "app builder")
print(f">> Premium mode added ({total} chat request sites).")
