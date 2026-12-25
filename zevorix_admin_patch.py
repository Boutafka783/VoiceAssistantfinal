#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ==============================================================================
# zevorix_admin_patch.py — شاشة إحصاءات المشرف داخل تطبيق Zevorix
#
#   python zevorix_admin_patch.py [مجلد المشروع]
#
# ماذا يضيف:
#   1) AdminStatsActivity.kt : شاشة تعرض عدد المستخدمين (Zevorix: التثبيتات، Gradiometer: المستخدمون)
#      من الخادم: GET /api/admin/stats  (يلزم نشر index.js المحدَّث + ADMIN_TOKEN في Render)
#   2) AndroidManifest.xml   : تسجيل الشاشة (غير مصدَّرة)
#   3) MainScreen.kt : ربط الإيماءة بعنوان "Zevorix AI" في الشريط العلوي
#      الدخول مخفي: اضغط 7 مرات خلال 5 ثوانٍ على عنوان "Zevorix AI" في أعلى الشاشة، ثم أدخل رمز المشرف.
# بدون ADMIN_TOKEN الصحيح لا يرى أحد أي رقم (الخادم يرفض). آمن للتكرار.
# ==============================================================================
import os
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
PKG_DIR = os.path.join(ROOT, "app", "src", "main", "java", "com", "zevorix", "assistant")
MANIFEST = os.path.join(ROOT, "app", "src", "main", "AndroidManifest.xml")


def _read(p):
    with open(p, "r", encoding="utf-8") as f:
        return f.read()


def _write(p, t):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)


def replace_once(path, old, new, marker):
    if not os.path.exists(path):
        raise SystemExit("ADMIN: file not found: {}".format(path))
    text = _read(path)
    if marker in text:
        print("   = already applied: {}".format(os.path.relpath(path, ROOT)))
        return
    n = text.count(old)
    if n != 1:
        raise SystemExit("ADMIN: expected exactly one match in {}: {!r} (found {})".format(path, old[:70], n))
    _write(path, text.replace(old, new, 1))
    print("   + patched: {}".format(os.path.relpath(path, ROOT)))


KOTLIN = r'''package com.zevorix.assistant

import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.PointerEventType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/**
 * ADMIN_STATS_V1 — owner-only statistics screen.
 * Hidden entry: tap 7 times within 5 seconds (see adminSecretTapModifier). Nothing is shown without the
 * server's ADMIN_TOKEN: the app only calls GET /api/admin/stats with "Authorization: Bearer <token>".
 * The token is kept in memory unless "remember on this device" is ticked (then in private app storage).
 */
class AdminStatsActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme(colorScheme = if (isSystemInDarkTheme()) darkColorScheme() else lightColorScheme()) {
                Surface(Modifier.fillMaxSize()) {
                    AdminStatsScreen(onClose = { finish() })
                }
            }
        }
    }
}

/** Hidden gesture: 7 presses within 5 s (optionally only in the top [topOnlyDp] of the element) open the admin screen. */
@Composable
fun adminSecretTapModifier(topOnlyDp: Int = 0): Modifier {
    val ctx = LocalContext.current
    return Modifier.pointerInput(Unit) {
        val limit = if (topOnlyDp > 0) topOnlyDp.dp.toPx() else Float.MAX_VALUE
        var count = 0
        var first = 0L
        awaitPointerEventScope {
            while (true) {
                val ev = awaitPointerEvent(PointerEventPass.Initial)
                val ch = ev.changes.firstOrNull() ?: continue
                if (ev.type == PointerEventType.Press && ch.position.y <= limit) {
                    val now = System.currentTimeMillis()
                    if (count == 0 || now - first > 5000L) { count = 0; first = now }
                    count++
                    if (count >= 7) {
                        count = 0
                        runCatching { ctx.startActivity(Intent(ctx, AdminStatsActivity::class.java)) }
                    }
                }
            }
        }
    }
}

private data class AdminSection(val title: String, val error: String?, val numbers: List<Pair<String, Int>>, val daily: List<Pair<String, Int>>)

private fun parseAdminSection(title: String, o: JSONObject?): AdminSection {
    if (o == null) return AdminSection(title, "لا توجد بيانات", emptyList(), emptyList())
    if (o.has("error")) return AdminSection(title, o.optString("error"), emptyList(), emptyList())
    val nums = ArrayList<Pair<String, Int>>()
    nums.add("الإجمالي" to o.optInt("total"))
    nums.add("آخر 24 ساعة" to o.optInt("last24h"))
    nums.add("آخر 7 أيام" to o.optInt("last7d"))
    nums.add("آخر 30 يوماً" to o.optInt("last30d"))
    if (o.has("active24h")) {
        nums.add("نشطون خلال 24 ساعة" to o.optInt("active24h"))
        nums.add("نشطون خلال 7 أيام" to o.optInt("active7d"))
        nums.add("نشطون خلال 30 يوماً" to o.optInt("active30d"))
    }
    val daily = ArrayList<Pair<String, Int>>()
    val arr = o.optJSONArray("daily")
    if (arr != null) for (i in 0 until arr.length()) {
        val d = arr.getJSONObject(i)
        daily.add(d.optString("date") to d.optInt("count"))
    }
    return AdminSection(title, null, nums, daily)
}

private fun fetchAdminStats(base: String, token: String, onDone: (Result<List<AdminSection>>) -> Unit) {
    Thread {
        val r = runCatching {
            val conn = URL(base.trim().trimEnd('/') + "/api/admin/stats").openConnection() as HttpURLConnection
            conn.connectTimeout = 20000
            conn.readTimeout = 70000 // Render free instances can need ~1 minute to wake up
            conn.setRequestProperty("Authorization", "Bearer " + token.trim())
            val code = conn.responseCode
            val body = (if (code in 200..299) conn.inputStream else conn.errorStream)?.bufferedReader()?.readText().orEmpty()
            conn.disconnect()
            if (code == 401) error("رمز المشرف غير صحيح")
            if (code == 429) error("محاولات كثيرة، انتظر دقيقة ثم أعد المحاولة")
            if (code == 503) error("ADMIN_TOKEN غير مضبوط في الخادم (Render > Environment)")
            if (code == 404) error("المسار غير موجود: انشر index.js المحدَّث على الخادم")
            if (code !in 200..299) error("خطأ من الخادم ($code)")
            val j = JSONObject(body)
            listOf(
                parseAdminSection("Zevorix — تثبيتات التطبيق", j.optJSONObject("zevorix")),
                parseAdminSection("Gradiometer — المستخدمون", j.optJSONObject("gradiometer"))
            )
        }
        Handler(Looper.getMainLooper()).post { onDone(r) }
    }.start()
}

private fun fetchOwnerLicense(base: String, token: String, deviceId: String, onDone: (Result<String>) -> Unit) {
    Thread {
        val r = runCatching {
            val conn = URL(base.trim().trimEnd('/') + "/api/admin/owner-license").openConnection() as HttpURLConnection
            conn.requestMethod = "POST"
            conn.connectTimeout = 20000
            conn.readTimeout = 70000
            conn.doOutput = true
            conn.setRequestProperty("Authorization", "Bearer " + token.trim())
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
            conn.outputStream.use { it.write(JSONObject().put("deviceId", deviceId).toString().toByteArray(Charsets.UTF_8)) }
            val code = conn.responseCode
            val body = (if (code in 200..299) conn.inputStream else conn.errorStream)?.bufferedReader()?.readText().orEmpty()
            conn.disconnect()
            if (code == 401) error("رمز المشرف غير صحيح")
            if (code == 429) error("محاولات كثيرة، انتظر دقيقة ثم أعد المحاولة")
            if (code == 503) error("ADMIN_TOKEN غير مضبوط في الخادم")
            if (code == 404) error("المسار غير موجود: انشر index.js المحدَّث على الخادم")
            if (code == 400) error("معرّف الجهاز غير جاهز بعد")
            if (code !in 200..299) error("خطأ من الخادم ($code)")
            JSONObject(body).optString("key").ifBlank { error("لم يرجع الخادم كوداً") }
        }
        Handler(Looper.getMainLooper()).post { onDone(r) }
    }.start()
}

private fun fetchOpenRouterCredits(base: String, token: String, onDone: (Result<String>) -> Unit) {
    Thread {
        val r = runCatching {
            val conn = URL(base.trim().trimEnd('/') + "/api/admin/openrouter-credits").openConnection() as HttpURLConnection
            conn.connectTimeout = 20000
            conn.readTimeout = 70000
            conn.setRequestProperty("Authorization", "Bearer " + token.trim())
            val code = conn.responseCode
            val body = (if (code in 200..299) conn.inputStream else conn.errorStream)?.bufferedReader()?.readText().orEmpty()
            conn.disconnect()
            if (code == 401) error("رمز المشرف غير صحيح")
            if (code == 429) error("محاولات كثيرة، انتظر دقيقة ثم أعد المحاولة")
            if (code == 503) error("ADMIN_TOKEN غير مضبوط في الخادم")
            if (code == 404) error("المسار غير موجود: انشر index.js المحدَّث على الخادم")
            if (code !in 200..299) error("خطأ من الخادم ($code)")
            val j = JSONObject(body)
            if (!j.optBoolean("ok")) when (val e = j.optString("error")) {
                "no_key" -> error("لا يوجد مفتاح OpenRouter في الخادم")
                "key_rejected" -> error("المفتاح مرفوض: أضف OPENROUTER_MANAGEMENT_KEY في الخادم")
                else -> error("تعذّر جلب الرصيد ($e)")
            }
            String.format(java.util.Locale.US, "المتبقي: $%.2f\nالمشحون: $%.2f\nالمستهلك: $%.2f",
                j.getDouble("remaining"), j.getDouble("total"), j.getDouble("used"))
        }
        Handler(Looper.getMainLooper()).post { onDone(r) }
    }.start()
}

private fun fetchNowPaymentsBalance(base: String, token: String, onDone: (Result<String>) -> Unit) {
    Thread {
        val r = runCatching {
            val conn = URL(base.trim().trimEnd('/') + "/api/admin/nowpayments-balance").openConnection() as HttpURLConnection
            conn.connectTimeout = 20000
            conn.readTimeout = 70000
            conn.setRequestProperty("Authorization", "Bearer " + token.trim())
            val code = conn.responseCode
            val body = (if (code in 200..299) conn.inputStream else conn.errorStream)?.bufferedReader()?.readText().orEmpty()
            conn.disconnect()
            if (code == 401) error("رمز المشرف غير صحيح")
            if (code == 429) error("محاولات كثيرة، انتظر دقيقة ثم أعد المحاولة")
            if (code == 503) error("ADMIN_TOKEN غير مضبوط في الخادم")
            if (code == 404) error("المسار غير موجود: انشر index.js المحدَّث على الخادم")
            if (code !in 200..299) error("خطأ من الخادم ($code)")
            val j = JSONObject(body)
            if (!j.optBoolean("ok")) when (val e = j.optString("error")) {
                "no_key" -> error("لا يوجد NOWPAYMENTS_API_KEY في الخادم")
                "key_rejected" -> error("مفتاح NOWPayments مرفوض")
                else -> error("تعذّر جلب الرصيد ($e)")
            }
            val arr = j.getJSONArray("balances")
            fun num(v: Double) = java.math.BigDecimal.valueOf(v).stripTrailingZeros().toPlainString()
            if (arr.length() == 0) "الرصيد: 0" else (0 until arr.length()).joinToString("\n") { i ->
                val b = arr.getJSONObject(i)
                val pending = b.getDouble("pending")
                b.getString("currency").uppercase(java.util.Locale.US) + ": " + num(b.getDouble("amount")) +
                    (if (pending != 0.0) " (معلّق: " + num(pending) + ")" else "")
            }
        }
        Handler(Looper.getMainLooper()).post { onDone(r) }
    }.start()
}

private fun formatBybitAccount(title: String, o: JSONObject): String {
    val e = o.optString("error")
    if (e.isNotEmpty()) return title + ": " + when (e) {
        "http_403" -> "Bybit رفض الطلب (غالباً بسبب منطقة الخادم أو تقييد IP)"
        "bybit_10003", "bybit_10004" -> "المفتاح أو السر غير صحيح"
        "bybit_10005" -> "صلاحيات المفتاح لا تكفي"
        "bybit_10010" -> "عنوان IP للخادم غير مسموح في المفتاح"
        "bybit_33004" -> "انتهت صلاحية المفتاح"
        else -> "تعذّر الجلب ($e)"
    }
    val out = StringBuilder(title)
    if (o.has("totalUsd")) out.append("\nالإجمالي التقريبي: ").append(o.getString("totalUsd")).append(" USD")
    val arr = o.getJSONArray("coins")
    if (arr.length() == 0) out.append("\nلا توجد عملات")
    for (i in 0 until arr.length()) {
        val c = arr.getJSONObject(i)
        out.append("\n").append(c.getString("coin")).append(": ").append(c.getString("amount"))
    }
    return out.toString()
}

private fun fetchBybitBalance(base: String, token: String, onDone: (Result<String>) -> Unit) {
    Thread {
        val r = runCatching {
            val conn = URL(base.trim().trimEnd('/') + "/api/admin/bybit-balance").openConnection() as HttpURLConnection
            conn.connectTimeout = 20000
            conn.readTimeout = 70000
            conn.setRequestProperty("Authorization", "Bearer " + token.trim())
            val code = conn.responseCode
            val body = (if (code in 200..299) conn.inputStream else conn.errorStream)?.bufferedReader()?.readText().orEmpty()
            conn.disconnect()
            if (code == 401) error("رمز المشرف غير صحيح")
            if (code == 429) error("محاولات كثيرة، انتظر دقيقة ثم أعد المحاولة")
            if (code == 503) error("ADMIN_TOKEN غير مضبوط في الخادم")
            if (code == 404) error("المسار غير موجود: انشر index.js المحدَّث على الخادم")
            if (code !in 200..299) error("خطأ من الخادم ($code)")
            val j = JSONObject(body)
            if (!j.optBoolean("ok")) {
                if (j.optString("error") == "no_key") error("أضف BYBIT_API_KEY و BYBIT_API_SECRET في الخادم")
                error("تعذّر جلب الرصيد")
            }
            formatBybitAccount("حساب التمويل (Funding)", j.getJSONObject("funding")) + "\n\n" +
                formatBybitAccount("الحساب الموحد (Unified)", j.getJSONObject("unified"))
        }
        Handler(Looper.getMainLooper()).post { onDone(r) }
    }.start()
}

@Composable
private fun AdminStatsScreen(onClose: () -> Unit) {
    val ctx = LocalContext.current
    val prefs = remember { ctx.getSharedPreferences("admin_stats", android.content.Context.MODE_PRIVATE) }
    var base by remember { mutableStateOf(prefs.getString("base", null) ?: (BuildConfig.VIDEO_SERVER_URL.ifBlank { "https://voiceassistantfinal-1.onrender.com/api/generate-video" }.replace("/api/generate-video", "").trimEnd('/'))) }
    var token by remember { mutableStateOf(prefs.getString("token", "") ?: "") }
    var keepToken by remember { mutableStateOf(prefs.contains("token")) }
    var loading by remember { mutableStateOf(false) }
    var errMsg by remember { mutableStateOf<String?>(null) }
    var sections by remember { mutableStateOf<List<AdminSection>>(emptyList()) }
    var licMsg by remember { mutableStateOf<String?>(null) }
    var licBusy by remember { mutableStateOf(false) }

    // Owner license: the server (ADMIN_TOKEN-protected) signs a key; the app verifies it (Ed25519) and stores it on this device only.
    fun activateOwnerLicense() {
        if (token.isBlank() || licBusy) return
        licBusy = true
        licMsg = null
        fetchOwnerLicense(base, token, com.zevorix.assistant.data.CreditsManager.currentDeviceId()) { res ->
            licBusy = false
            res.onSuccess { key ->
                val ok = com.zevorix.assistant.data.LicenseManager.grantLifetime(key)
                licMsg = if (ok) "تم تفعيل الترخيص الدائم على هذا الجهاز ✅" else "الكود رُفض: تحقق أن مفتاح الخادم يطابق المفتاح العام في التطبيق"
            }.onFailure { e -> licMsg = e.message ?: "تعذّر الاتصال بالخادم" }
        }
    }

    var orMsg by remember { mutableStateOf<String?>(null) }
    var orBusy by remember { mutableStateOf(false) }

    fun loadOpenRouter() {
        if (token.isBlank() || orBusy) return
        orBusy = true
        orMsg = null
        fetchOpenRouterCredits(base, token) { res ->
            orBusy = false
            res.onSuccess { orMsg = it }.onFailure { e -> orMsg = e.message ?: "تعذّر الاتصال بالخادم" }
        }
    }

    var npMsg by remember { mutableStateOf<String?>(null) }
    var npBusy by remember { mutableStateOf(false) }

    fun loadNowPayments() {
        if (token.isBlank() || npBusy) return
        npBusy = true
        npMsg = null
        fetchNowPaymentsBalance(base, token) { res ->
            npBusy = false
            res.onSuccess { npMsg = it }.onFailure { e -> npMsg = e.message ?: "تعذّر الاتصال بالخادم" }
        }
    }

    var bbMsg by remember { mutableStateOf<String?>(null) }
    var bbBusy by remember { mutableStateOf(false) }

    fun loadBybit() {
        if (token.isBlank() || bbBusy) return
        bbBusy = true
        bbMsg = null
        fetchBybitBalance(base, token) { res ->
            bbBusy = false
            res.onSuccess { bbMsg = it }.onFailure { e -> bbMsg = e.message ?: "تعذّر الاتصال بالخادم" }
        }
    }

    fun load() {
        if (token.isBlank() || loading) return
        loading = true
        errMsg = null
        fetchAdminStats(base, token) { res ->
            loading = false
            res.onSuccess { list ->
                sections = list
                prefs.edit().putString("base", base.trim()).apply()
                if (keepToken) prefs.edit().putString("token", token.trim()).apply() else prefs.edit().remove("token").apply()
            }.onFailure { e -> errMsg = e.message ?: "تعذّر الاتصال بالخادم" }
        }
    }
    LaunchedEffect(Unit) { if (token.isNotBlank()) load() }

    Column(
        Modifier.fillMaxSize().statusBarsPadding().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text("إحصاءات المشرف", style = MaterialTheme.typography.headlineSmall)
        OutlinedTextField(
            value = base, onValueChange = { base = it }, singleLine = true,
            label = { Text("عنوان الخادم") }, modifier = Modifier.fillMaxWidth()
        )
        OutlinedTextField(
            value = token, onValueChange = { token = it }, singleLine = true,
            label = { Text("رمز المشرف (ADMIN_TOKEN)") }, visualTransformation = PasswordVisualTransformation(),
            modifier = Modifier.fillMaxWidth()
        )
        Row(verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = keepToken, onCheckedChange = { keepToken = it })
            Text("تذكّر الرمز على هذا الجهاز")
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = { load() }, enabled = token.isNotBlank() && !loading) {
                Text(if (loading) "جارٍ التحميل…" else "عرض الإحصاءات")
            }
            OutlinedButton(onClick = onClose) { Text("إغلاق") }
        }
        OutlinedButton(onClick = { activateOwnerLicense() }, enabled = token.isNotBlank() && !licBusy, modifier = Modifier.fillMaxWidth()) {
            Text(if (licBusy) "جارٍ التفعيل…" else "تفعيل ترخيص المالك على هذا الجهاز")
        }
        licMsg?.let { Text(it) }
        Button(
            onClick = {
                prefs.edit().putString("base", base.trim()).apply()
                runCatching { ctx.startActivity(Intent(ctx, RepoAgentActivity::class.java)) }
            },
            modifier = Modifier.fillMaxWidth()
        ) { Text("وكيل المستودع (Claude يقرأ الكود)") }
        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("رصيد OpenRouter", style = MaterialTheme.typography.titleMedium)
                orMsg?.let { Text(it) }
                Button(onClick = { loadOpenRouter() }, enabled = token.isNotBlank() && !orBusy, modifier = Modifier.fillMaxWidth()) {
                    Text(if (orBusy) "جارٍ التحميل…" else "عرض الرصيد")
                }
                OutlinedButton(
                    onClick = {
                        runCatching { ctx.startActivity(Intent(Intent.ACTION_VIEW, android.net.Uri.parse("https://openrouter.ai/settings/credits"))) }
                    },
                    modifier = Modifier.fillMaxWidth()
                ) { Text("إضافة رصيد (موقع OpenRouter)") }
            }
        }
        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("رصيد NOWPayments", style = MaterialTheme.typography.titleMedium)
                npMsg?.let { Text(it) }
                Button(onClick = { loadNowPayments() }, enabled = token.isNotBlank() && !npBusy, modifier = Modifier.fillMaxWidth()) {
                    Text(if (npBusy) "جارٍ التحميل…" else "عرض الرصيد")
                }
            }
        }
        Card(Modifier.fillMaxWidth()) {
            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("رصيد Bybit", style = MaterialTheme.typography.titleMedium)
                bbMsg?.let { Text(it) }
                Button(onClick = { loadBybit() }, enabled = token.isNotBlank() && !bbBusy, modifier = Modifier.fillMaxWidth()) {
                    Text(if (bbBusy) "جارٍ التحميل…" else "عرض الرصيد")
                }
            }
        }
        errMsg?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        sections.forEach { sec ->
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(sec.title, style = MaterialTheme.typography.titleMedium)
                    if (sec.error != null) {
                        Text(sec.error, color = MaterialTheme.colorScheme.error)
                    } else {
                        sec.numbers.forEachIndexed { i, (label, v) ->
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text(label, fontSize = if (i == 0) 16.sp else 14.sp)
                                Text(v.toString(), style = if (i == 0) MaterialTheme.typography.titleLarge else MaterialTheme.typography.bodyLarge)
                            }
                        }
                        Text("آخر 14 يوماً (UTC)", style = MaterialTheme.typography.labelMedium)
                        val max = (sec.daily.maxOfOrNull { it.second } ?: 0).coerceAtLeast(1)
                        sec.daily.forEach { (d, c) ->
                            Row(Modifier.fillMaxWidth().padding(vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                                Text(d.takeLast(5), fontSize = 12.sp, modifier = Modifier.width(48.dp))
                                Box(Modifier.weight(1f)) {
                                    Box(Modifier.fillMaxWidth(c.toFloat() / max).height(10.dp).background(MaterialTheme.colorScheme.primary))
                                }
                                Text(c.toString(), fontSize = 12.sp, textAlign = TextAlign.End, modifier = Modifier.width(36.dp))
                            }
                        }
                    }
                }
            }
        }
    }
}

/**
 * REPO_AGENT_UI_V1 — owner screen for the server's repository agent.
 * Calls GET /api/repo-agent/status and POST /api/repo-agent/stream with "Authorization: Bearer <REPO_AGENT_TOKEN>".
 */
class RepoAgentActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme(colorScheme = if (isSystemInDarkTheme()) darkColorScheme() else lightColorScheme()) {
                Surface(Modifier.fillMaxSize()) {
                    RepoAgentScreen(onClose = { finish() })
                }
            }
        }
    }
}

private class RepoCall {
    @Volatile var cancelled = false
    @Volatile var conn: HttpURLConnection? = null
    fun cancel() {
        cancelled = true
        Thread { runCatching { conn?.disconnect() } }.start()
    }
}

private fun openRepoAgent(base: String, path: String, token: String): HttpURLConnection {
    val root = base.trim().trimEnd('/')
    if (!root.startsWith("https://")) error("عنوان الخادم يجب أن يبدأ بـ https://")
    val conn = URL(root + path).openConnection() as HttpURLConnection
    conn.connectTimeout = 20000
    conn.setRequestProperty("Authorization", "Bearer " + token.trim())
    return conn
}

private fun repoHttpError(code: Int, body: String): String {
    val j = runCatching { JSONObject(body) }.getOrNull()
    val e = j?.optString("error").orEmpty()
    return when {
        code == 401 -> "رمز الوكيل غير صحيح (REPO_AGENT_TOKEN)"
        e == "daily token cap reached" -> "بلغت الحد اليومي للوكيل"
        code == 429 -> "طلبات كثيرة، انتظر دقيقة ثم أعد المحاولة"
        code == 404 -> "الوكيل غير مفعّل على الخادم: تحقق من REPO_AGENT_TOKEN و REPO_AGENT_GH_REPO و OPENROUTER_PAID_API_KEY ثم أعد النشر"
        else -> "خطأ من الخادم ($code) " + (j?.optString("message").orEmpty().ifBlank { e })
    }
}

private fun fetchRepoStatus(base: String, token: String, repo: String, onDone: (Result<Pair<String, List<String>>>) -> Unit) {
    Thread {
        val r = runCatching {
            val query = if (repo.isBlank()) "" else "?repo=" + java.net.URLEncoder.encode(repo, "UTF-8")
            val conn = openRepoAgent(base, "/api/repo-agent/status" + query, token)
            conn.readTimeout = 90000
            val code = conn.responseCode
            val body = (if (code in 200..299) conn.inputStream else conn.errorStream)?.bufferedReader()?.readText().orEmpty()
            conn.disconnect()
            if (code !in 200..299) error(repoHttpError(code, body))
            val j = JSONObject(body)
            val arr = j.optJSONArray("repos")
            val repos = if (arr == null) emptyList<String>() else List(arr.length()) { arr.getString(it) }
            val text = "متصل ✅\nالمستودع: ${j.optString("name")}\nالملفات: ${j.optInt("files")}\nالنموذج: ${j.optString("model")}\nاستهلاك اليوم: ${j.optLong("dailyTokensUsed")} / ${j.optLong("dailyCap")}"
            text to repos
        }
        Handler(Looper.getMainLooper()).post { onDone(r) }
    }.start()
}

private fun streamRepoAgent(
    base: String, token: String, repo: String, history: List<Pair<String, String>>, call: RepoCall,
    allowEdits: Boolean, branch: String, onChange: (JSONObject) -> Unit,
    onProgress: (String) -> Unit, onDone: (Result<String>) -> Unit
) {
    val main = Handler(Looper.getMainLooper())
    Thread {
        val r = runCatching {
            val msgs = JSONArray()
            history.takeLast(19).forEach { (role, content) -> msgs.put(JSONObject().put("role", role).put("content", content)) }
            val conn = openRepoAgent(base, "/api/repo-agent/stream", token)
            call.conn = conn
            conn.readTimeout = 320000
            conn.requestMethod = "POST"
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json")
            conn.setRequestProperty("Accept", "text/event-stream")
            conn.outputStream.use { it.write(JSONObject().put("messages", msgs).put("repo", repo).put("allow_edits", allowEdits).put("branch", branch).toString().toByteArray(Charsets.UTF_8)) }
            val code = conn.responseCode
            if (code !in 200..299) error(repoHttpError(code, conn.errorStream?.bufferedReader()?.readText().orEmpty()))
            var event = ""
            var answer: String? = null
            conn.inputStream.bufferedReader().use { reader ->
                while (answer == null && !call.cancelled) {
                    val line = reader.readLine() ?: break
                    if (line.startsWith("event: ")) event = line.substring(7).trim()
                    if (!line.startsWith("data: ")) continue
                    val j = JSONObject(line.substring(6))
                    when (event) {
                        "round" -> main.post { onProgress("يفكّر… (الجولة ${j.optInt("round")})") }
                        "tool" -> {
                            val input = j.optJSONObject("input")
                            val what = listOf("path", "query", "pattern").map { input?.optString(it).orEmpty() }.firstOrNull { it.isNotBlank() }.orEmpty()
                            main.post { onProgress("يقرأ المستودع: ${j.optString("name")} $what") }
                        }
                        "error" -> error(j.optString("message").ifBlank { j.optString("error") })
                        "done" -> {
                            j.optJSONObject("change")?.let { c -> main.post { onChange(c) } }
                            answer = j.optString("text").ifBlank { "(لم يُرجع الوكيل نصاً)" }
                        }
                    }
                }
            }
            conn.disconnect()
            answer ?: error("انقطع الاتصال قبل وصول الجواب")
        }
        main.post { onDone(r) }
    }.start()
}

private fun mergeRepoChange(base: String, token: String, repo: String, change: JSONObject, onDone: (Result<Unit>) -> Unit) {
    Thread {
        val r = runCatching {
            val conn = openRepoAgent(base, "/api/repo-agent/merge", token)
            conn.readTimeout = 90000
            conn.requestMethod = "POST"
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json")
            val req = JSONObject().put("repo", repo).put("branch", change.optString("branch")).put("sha", change.optString("sha"))
            conn.outputStream.use { it.write(req.toString().toByteArray(Charsets.UTF_8)) }
            val code = conn.responseCode
            if (code !in 200..299) error(repoHttpError(code, conn.errorStream?.bufferedReader()?.readText().orEmpty()))
            conn.disconnect()
        }
        Handler(Looper.getMainLooper()).post { onDone(r) }
    }.start()
}

@Composable
private fun RepoAgentScreen(onClose: () -> Unit) {
    val ctx = LocalContext.current
    val prefs = remember { ctx.getSharedPreferences("admin_stats", android.content.Context.MODE_PRIVATE) }
    val base = remember { prefs.getString("base", null) ?: (BuildConfig.VIDEO_SERVER_URL.ifBlank { "https://voiceassistantfinal-1.onrender.com/api/generate-video" }.replace("/api/generate-video", "").trimEnd('/')) }
    var token by remember { mutableStateOf(prefs.getString("repo_token", "") ?: "") }
    var keepToken by remember { mutableStateOf(prefs.contains("repo_token")) }
    var question by remember { mutableStateOf("") }
    var history by remember { mutableStateOf<List<Pair<String, String>>>(emptyList()) }
    var call by remember { mutableStateOf<RepoCall?>(null) }
    var progress by remember { mutableStateOf("") }
    var status by remember { mutableStateOf<String?>(null) }
    var errMsg by remember { mutableStateOf<String?>(null) }
    var repos by remember { mutableStateOf<List<String>>(emptyList()) }
    var repo by remember { mutableStateOf(prefs.getString("repo_name", "") ?: "") }   // blank = the server's first
    var allowEdits by remember { mutableStateOf(false) }
    var change by remember { mutableStateOf<JSONObject?>(null) }
    var confirmMerge by remember { mutableStateOf(false) }
    var merging by remember { mutableStateOf(false) }
    val scroll = rememberScrollState()
    DisposableEffect(Unit) { onDispose { call?.cancel() } }
    LaunchedEffect(history.size, progress, errMsg) { scroll.animateScrollTo(scroll.maxValue) }

    fun saveToken() {
        if (keepToken) prefs.edit().putString("repo_token", token.trim()).apply() else prefs.edit().remove("repo_token").apply()
    }

    fun checkStatus() {
        if (token.isBlank()) return
        saveToken()
        status = "جارٍ الفحص…"
        val wanted = repo
        fetchRepoStatus(base, token, wanted) { res ->
            if (wanted != repo) return@fetchRepoStatus
            res.onSuccess { (text, list) -> status = text; repos = list }.onFailure { e ->
                status = e.message ?: "تعذّر الاتصال بالخادم"
                // A saved repository that the server no longer lists: go back to the default.
                if (wanted.isNotBlank() && status?.contains("unknown repo") == true) { repo = ""; prefs.edit().remove("repo_name").apply() }
            }
        }
    }
    LaunchedEffect(Unit) { checkStatus() }

    fun send() {
        val q = question.trim()
        if (q.isEmpty() || token.isBlank() || call != null) return
        saveToken()
        val current = RepoCall()
        call = current
        question = ""
        errMsg = null
        progress = "جارٍ الإرسال…"
        history = history + ("user" to q)
        streamRepoAgent(base, token, repo, history, current,
            allowEdits, change?.optString("branch").orEmpty(),
            { if (call === current) { change = it; confirmMerge = false } },
            { if (call === current) progress = it }) { res ->
            if (call === current) {
                call = null
                res.onSuccess { history = history + ("assistant" to it) }.onFailure { e ->
                    history = history.dropLast(1)
                    question = q
                    errMsg = e.message ?: "تعذّر الاتصال بالخادم"
                }
            }
        }
    }

    Column(
        Modifier.fillMaxSize().statusBarsPadding().navigationBarsPadding().imePadding().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Text("وكيل المستودع", style = MaterialTheme.typography.headlineSmall)
        Text(base, style = MaterialTheme.typography.labelSmall)
        Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(scroll), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(
                value = token, onValueChange = { token = it }, singleLine = true,
                label = { Text("رمز الوكيل (REPO_AGENT_TOKEN)") }, visualTransformation = PasswordVisualTransformation(),
                modifier = Modifier.fillMaxWidth()
            )
            Row(verticalAlignment = Alignment.CenterVertically) {
                Checkbox(checked = keepToken, onCheckedChange = { keepToken = it; saveToken() })
                Text("تذكّر الرمز على هذا الجهاز")
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = { checkStatus() }, enabled = token.isNotBlank()) { Text("فحص الاتصال") }
                OutlinedButton(onClick = { history = emptyList(); errMsg = null; change = null }, enabled = call == null && history.isNotEmpty()) { Text("محادثة جديدة") }
                OutlinedButton(onClick = onClose) { Text("إغلاق") }
            }
            status?.let { Text(it) }
            if (repos.size > 1) repos.forEachIndexed { index, name ->
                val selected = if (repo.isBlank()) index == 0 else name == repo
                OutlinedButton(
                    onClick = {
                        repo = name
                        prefs.edit().putString("repo_name", name).apply()
                        history = emptyList(); errMsg = null; change = null   // a conversation belongs to one repository
                        checkStatus()
                    },
                    enabled = call == null && !selected,
                    modifier = Modifier.fillMaxWidth()
                ) { Text(if (selected) "✓ " + name else name) }
            }
            history.forEach { (role, content) ->
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(12.dp)) {
                        Text(if (role == "user") "أنت" else "Claude", style = MaterialTheme.typography.labelMedium)
                        SelectionContainer { Text(content) }
                    }
                }
            }
            change?.let { c ->
                Card(Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("تعديلات بانتظار موافقتك: " + c.optString("branch"), style = MaterialTheme.typography.labelMedium)
                        SelectionContainer { Text(c.optString("diff").ifBlank { c.optString("url") }, style = MaterialTheme.typography.bodySmall) }
                        OutlinedButton(onClick = {
                            runCatching { ctx.startActivity(android.content.Intent(android.content.Intent.ACTION_VIEW, android.net.Uri.parse(c.optString("url")))) }
                        }) { Text("فتح على GitHub") }
                        Button(
                            enabled = call == null && !merging,
                            onClick = {
                                if (!confirmMerge) confirmMerge = true
                                else {
                                    merging = true
                                    mergeRepoChange(base, token, repo, c) { res ->
                                        merging = false
                                        confirmMerge = false
                                        res.onSuccess { change = null; errMsg = null; status = "تم الدمج ✅" }
                                            .onFailure { errMsg = it.message ?: "تعذّر الدمج" }
                                    }
                                }
                            }
                        ) { Text(if (confirmMerge) "تأكيد الدمج في " + c.optString("base") else "دمج") }
                    }
                }
            }
            if (call != null) Text(progress, color = MaterialTheme.colorScheme.primary)
            errMsg?.let { Text(it, color = MaterialTheme.colorScheme.error) }
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = allowEdits, onCheckedChange = { allowEdits = it }, enabled = call == null)
            Text("السماح لـ Claude بتعديل الملفات")
        }
        OutlinedTextField(
            value = question, onValueChange = { question = it }, maxLines = 5,
            label = { Text("اسأل عن الكود") }, modifier = Modifier.fillMaxWidth()
        )
        if (call == null) {
            Button(onClick = { send() }, enabled = token.isNotBlank() && question.isNotBlank(), modifier = Modifier.fillMaxWidth()) { Text("إرسال") }
        } else {
            OutlinedButton(
                onClick = {
                    call?.cancel()
                    call = null
                    question = history.lastOrNull()?.second.orEmpty()
                    history = history.dropLast(1)
                },
                modifier = Modifier.fillMaxWidth()
            ) { Text("إيقاف") }
        }
    }
}
'''

act = os.path.join(PKG_DIR, "AdminStatsActivity.kt")
if os.path.exists(act):
    print("   = already exists: AdminStatsActivity.kt")
else:
    if not os.path.isdir(PKG_DIR):
        raise SystemExit("ADMIN: package folder not found: {}".format(PKG_DIR))
    _write(act, KOTLIN)
    print("   + created: AdminStatsActivity.kt")

replace_once(
    MANIFEST,
    "    </application>",
    '        <activity android:name=".AdminStatsActivity" android:exported="false" />\n    </application>',
    "AdminStatsActivity",
)

replace_once(
    os.path.join(PKG_DIR, "ui", "MainScreen.kt"),
    '                            text = state.language.tr("Zevorix AI", "Zevorix AI"),\n'
    '                            style = MaterialTheme.typography.titleLarge\n',
    '                            text = state.language.tr("Zevorix AI", "Zevorix AI"),\n'
    '                            modifier = com.zevorix.assistant.adminSecretTapModifier(),\n'
    '                            style = MaterialTheme.typography.titleLarge\n',
    "adminSecretTapModifier",
)
replace_once(
    MANIFEST,
    "    </application>",
    '        <activity android:name=".RepoAgentActivity" android:exported="false" android:windowSoftInputMode="adjustResize"\n'
    '            android:configChanges="orientation|screenSize|screenLayout|smallestScreenSize|keyboardHidden|uiMode" />\n    </application>',
    "RepoAgentActivity",
)

print(">> Zevorix admin stats screen added. افتحها بـ 7 ضغطات على عنوان Zevorix AI.")
