#!/usr/bin/env python3
"""ZV-INTEL V1: شاشة قناة الاستخبارات + عنصر في قائمة الإعدادات. آمن لإعادة التشغيل."""
import re, sys

PKG = "app/src/main/java/com/zevorix/assistant"
SCREEN = PKG + "/ui/MainScreen.kt"
MANIFEST = "app/src/main/AndroidManifest.xml"

KOTLIN = r'''package com.zevorix.assistant

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import java.net.HttpURLConnection
import java.net.URL
import java.util.Locale
import java.util.TimeZone
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

private const val BASE = "https://voiceassistantfinal.enzonic.dev"

class IntelActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val device = Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID).orEmpty()
        val license = getSharedPreferences("license_prefs", MODE_PRIVATE).getString("saved_backend_code", "").orEmpty()
        setContent {
            val prefs = remember { getSharedPreferences("intel_prefs", MODE_PRIVATE) }
            // اختيار المستخدم بالزر أولاً، وإلا لغة الهاتف
            var lang by remember { mutableStateOf(prefs.getString("lang", null) ?: if (Locale.getDefault().language == "ar") "ar" else "en") }
            MaterialTheme(colorScheme = darkColorScheme()) {
                CompositionLocalProvider(LocalLayoutDirection provides if (lang == "ar") LayoutDirection.Rtl else LayoutDirection.Ltr) {
                    Surface(Modifier.fillMaxSize()) {
                        IntelScreen(device, license, lang, {
                            lang = if (lang == "ar") "en" else "ar"
                            prefs.edit().putString("lang", lang).apply()
                        }) { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(it))) }
                    }
                }
            }
        }
    }
}

private suspend fun call(path: String, device: String, body: JSONObject? = null): JSONObject = withContext(Dispatchers.IO) {
    val c = URL(BASE + path).openConnection() as HttpURLConnection
    try {
        c.connectTimeout = 20000; c.readTimeout = 90000
        c.setRequestProperty("x-device-id", device)
        if (body != null) {
            c.requestMethod = "POST"; c.doOutput = true
            c.setRequestProperty("Content-Type", "application/json")
            c.outputStream.use { it.write(body.toString().toByteArray()) }
        }
        val ok = c.responseCode < 400
        val json = JSONObject((if (ok) c.inputStream else c.errorStream).bufferedReader().use { it.readText() })
        if (!ok) error(json.optString("error"))
        json
    } finally { c.disconnect() }
}

private fun JSONArray?.objects() = if (this == null) emptyList() else List(length()) { getJSONObject(it) }

@Composable
private fun IntelScreen(device: String, license: String, lang: String, toggleLang: () -> Unit, open: (String) -> Unit) {
    fun tr(ar: String, en: String) = if (lang == "ar") ar else en
    val context = androidx.compose.ui.platform.LocalContext.current
    val prefs = remember { context.getSharedPreferences("intel_prefs", android.content.Context.MODE_PRIVATE) }
    var savedHour by remember { mutableStateOf(prefs.getInt("hour", -1)) }
    val scope = rememberCoroutineScope()
    var topics by remember { mutableStateOf(listOf<JSONObject>()) }
    var items by remember { mutableStateOf(listOf<JSONObject>()) }
    var filter by remember { mutableStateOf("") }
    var cursor by remember { mutableStateOf("") }
    var note by remember { mutableStateOf("") }
    var editing by remember { mutableStateOf(false) }
    var asked by remember { mutableStateOf<JSONObject?>(null) }

    fun run(block: suspend () -> Unit) = scope.launch {
        note = tr("جارٍ التحميل…", "Loading…")
        try { block(); note = "" } catch (e: kotlinx.coroutines.CancellationException) { throw e }
        catch (e: Exception) { note = tr("تعذّر الطلب: ", "Request failed: ") + e.message }
    }
    fun load(more: Boolean = false) = run {
        val wanted = filter
        val r = call("/api/intel/feed?topic=$wanted&lang=$lang&cursor=${if (more) cursor else ""}", device)
        // بعد إعادة تثبيت التطبيق نستعيد الساعة المحفوظة في الخادم
        if (savedHour < 0 && !r.isNull("digestHour")) {
            savedHour = r.optInt("digestHour", -1)
            prefs.edit().putInt("hour", savedHour).apply()
        }
        if (wanted == filter) {
            topics = r.optJSONArray("topics").objects()
            items = (if (more) items else emptyList()) + r.optJSONArray("items").objects()
            cursor = if (r.isNull("nextCursor")) "" else r.optString("nextCursor")
        }
    }
    var job by remember { mutableStateOf<kotlinx.coroutines.Job?>(null) }
    // إلغاء الطلب السابق حتى لا يعيد رد متأخر اللغة القديمة
    LaunchedEffect(filter, lang) { job?.cancel(); job = load() }

    Column(Modifier.safeDrawingPadding().padding(12.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(tr("قناة الاستخبارات", "Intel Feed"), Modifier.weight(1f), style = MaterialTheme.typography.headlineSmall)
            TextButton(toggleLang) { Text(if (lang == "ar") "English" else "العربية") }
            TextButton({ editing = true }) { Text(tr("مواضيعي", "My topics")) }
        }
        Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(filter == "", { filter = "" }, { Text(tr("الكل", "All")) })
            topics.forEach { t -> FilterChip(filter == t.getString("id"), { filter = t.getString("id") }, { Text(t.getString("name")) }) }
        }
        if (note.isNotEmpty()) Text(note)
        if (note.isEmpty() && items.isEmpty()) Text(if (topics.isEmpty()) tr("أضف موضوعاً من «مواضيعي».", "Add a topic from “My topics”.") else tr("تظهر الأخبار بعد موعد تقريرك اليومي.", "News appears after your daily report time."))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(items, key = { it.getString("id") }) { n ->
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(14.dp)) {
                        Text(n.optString("title"), style = MaterialTheme.typography.titleMedium)
                        Text(n.optString("summary"), Modifier.padding(vertical = 6.dp))
                        TextButton({ open(n.getString("url")) }) { Text(tr("المصدر: ", "Source: ") + n.optString("source")) }
                        OutlinedButton({ asked = n }) { Text(tr("اسأل Zevorix عن الخبر", "Ask Zevorix about this")) }
                    }
                }
            }
            if (cursor.isNotEmpty()) item { TextButton({ load(true) }) { Text(tr("عرض المزيد", "Show more")) } }
        }
    }

    if (editing) {
        var text by remember { mutableStateOf(topics.joinToString("\n") { it.getString("name") }) }
        var hour by remember { mutableStateOf((if (savedHour >= 0) savedHour else 17).toString()) }
        AlertDialog(onDismissRequest = { editing = false },
            title = { Text(tr("مواضيعي", "My topics")) },
            text = {
                Column {
                    OutlinedTextField(text, { text = it }, label = { Text(tr("موضوع في كل سطر (حتى 10)", "One topic per line (up to 10)")) })
                    OutlinedTextField(hour, { hour = it.filter(Char::isDigit).take(2) }, label = { Text(tr("ساعة التقرير (0-23)", "Report hour (0-23)")) })
                }
            },
            confirmButton = {
                TextButton({
                    editing = false
                    run {
                        val list = JSONArray(text.lines().map { it.trim() }.filter { it.length > 1 }.take(10))
                        val chosen = hour.toIntOrNull()?.takeIf { it in 0..23 }
                            ?: error(tr("الساعة يجب أن تكون بين 0 و23", "Hour must be between 0 and 23"))
                        call("/api/intel/topics", device, JSONObject().put("topics", list)
                            .put("digestHour", chosen).put("timezone", TimeZone.getDefault().id))
                        savedHour = chosen
                        prefs.edit().putInt("hour", chosen).apply()
                        filter = ""; load()
                    }
                }) { Text(tr("حفظ", "Save")) }
            })
    }

    asked?.let { n ->
        var question by remember(n) { mutableStateOf("") }
        var answer by remember(n) { mutableStateOf("") }
        fun ask(deep: Boolean) = scope.launch {
            answer = tr("Zevorix يفكّر…", "Zevorix is thinking…")
            answer = try {
                call("/api/intel/ask", device, JSONObject().put("itemId", n.getString("id")).put("question", question)
                    .put("deep", deep).put("licenseKey", license).put("lang", lang)).optString("answer")
            } catch (e: Exception) { tr("تعذّر: ", "Failed: ") + e.message }
        }
        AlertDialog(onDismissRequest = { asked = null },
            title = { Text(tr("اسأل Zevorix", "Ask Zevorix")) },
            text = {
                LazyColumn {
                    item { OutlinedTextField(question, { question = it }, label = { Text(tr("سؤالك (اختياري)", "Your question (optional)")) }) }
                    item { Text(answer, Modifier.padding(top = 8.dp)) }
                }
            },
            confirmButton = { TextButton({ ask(false) }) { Text(tr("اسأل", "Ask")) } },
            dismissButton = { TextButton({ ask(true) }) { Text(tr("تحليل عميق", "Deep analysis")) } })
    }
}
'''

ITEM = '''
                                DropdownMenuItem(
                                    text = { Text(if (java.util.Locale.getDefault().language == "ar") "قناة الاستخبارات" else "Intel Feed") },
                                    onClick = {
                                        showSettingsMenu = false
                                        context.startActivity(android.content.Intent(context, com.zevorix.assistant.IntelActivity::class.java))
                                    }
                                )
'''

def read(p): return open(p, encoding="utf-8").read()
def write(p, s): open(p, "w", encoding="utf-8", newline="\n").write(s)

screen, manifest = read(SCREEN), read(MANIFEST)
if "IntelActivity::class.java" not in screen:
    m = re.search(r"onDismissRequest\s*=\s*\{\s*showSettingsMenu\s*=\s*false\s*\}\s*\)\s*\{", screen)
    if not m: sys.exit("ERROR: settings menu anchor not found")
    screen = screen[:m.end()] + ITEM + screen[m.end():]
    if not re.search(r"\bval\s+context\b", screen):
        screen, n = re.subn(r"(val state by viewModel\.uiState\.collectAsStateWithLifecycle\(\)\n)",
                            r"\1    val context = androidx.compose.ui.platform.LocalContext.current\n", screen, count=1)
        if not n: sys.exit("ERROR: context anchor not found")
if ".IntelActivity" not in manifest:
    if "</application>" not in manifest: sys.exit("ERROR: </application> not found")
    manifest = manifest.replace("</application>", '    <activity android:name=".IntelActivity" android:exported="false" />\n    </application>', 1)
write(PKG + "/IntelActivity.kt", KOTLIN)
write(SCREEN, screen)
write(MANIFEST, manifest)
print("ZV-INTEL V1 applied")
