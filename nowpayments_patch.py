# -*- coding: utf-8 -*-
"""
NOWPayments (crypto) top-up patch (v1): "Top up with crypto" screen for apps that pay through NOWPayments.

Flow: pick a pack -> POST /api/nowpayments/create-invoice -> the invoice page opens in the browser ->
the app polls POST /api/nowpayments/status until the server (IPN) has credited the account -> the license key
is stored and the balance refreshed. An unfinished order is remembered and resumed when the screen reopens.

Respects the remote controls: the screen first reads GET /api/config?package=<applicationId> and only
shows packs when payment is enabled (Remote Config is_payment_enabled) AND this app is listed in
NOWPAYMENTS_PACKAGE_NAMES. Packs come from GET /api/nowpayments/packs (prices live on the server).

Safe by design: if the app ALREADY has its own NOWPayments code, the patch does nothing. Never overwrites
existing files. Shares server URL / license key / device id with Code Studio (SharedPreferences "code_studio").
Optional env var: CODE_STUDIO_SERVER_URL.
"""
import os
import re
import sys

PKG = 'app/src/main/java/com/zevorix/assistant'
MANIFEST = 'app/src/main/AndroidManifest.xml'
MAIN_SCREEN = os.path.join(PKG, 'ui', 'MainScreen.kt')
MENU_MARKER = 'CRYPTO_TOPUP_MENU_V1'
OWN_FILE = os.path.normpath(os.path.join(PKG, 'TopUpCryptoActivity.kt'))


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


for root, _dirs, files in os.walk('app/src/main'):
    for fn in files:
        if not fn.endswith(('.kt', '.java', '.html', '.js', '.json', '.xml', '.txt')):
            continue
        path = os.path.normpath(os.path.join(root, fn))
        if path == OWN_FILE:
            continue
        try:
            txt = read(path).lower()
        except Exception:
            continue
        if 'nowpayments' in txt or 'create-invoice' in txt or 'nowpayments/status' in txt:
            print('ℹ️ The app already has NOWPayments code (' + path + ') - patch skipped, nothing changed.')
            sys.exit(0)


def detect_server_url():
    env = (os.environ.get('CODE_STUDIO_SERVER_URL') or '').strip().rstrip('/')
    if re.match(r'^https?://[A-Za-z0-9._:-]+(/[A-Za-z0-9._~/-]*)?$', env):
        return env
    pat = re.compile(r'https://[A-Za-z0-9-]+\.onrender\.com')
    for root, _dirs, files in os.walk('app/src/main'):
        for fn in files:
            if not fn.endswith(('.kt', '.xml', '.json', '.properties')):
                continue
            try:
                m = pat.search(read(os.path.join(root, fn)))
            except Exception:
                continue
            if m:
                return m.group(0)
    for fn in ('app/build.gradle.kts', 'app/build.gradle', 'gradle.properties'):
        if os.path.exists(fn):
            m = pat.search(read(fn))
            if m:
                return m.group(0)
    return ''


DEFAULT_URL = detect_server_url()
print('ℹ️ Default server URL: ' + (DEFAULT_URL or '(none - taken from Code Studio settings at run time)'))

TOPUP_ACTIVITY = r'''package com.zevorix.assistant

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.Locale

private const val PREFS = "code_studio"            // shared with Code Studio: same server URL, license key and device id
private const val DEFAULT_SERVER_URL = "__DEFAULT_SERVER_URL__"
private const val POLL_MS = 10_000L                // the server allows ~10 requests/min per device
private const val MAX_POLLS = 180                  // stop waiting after ~30 minutes

private class CryptoPack(val id: String, val usd: Double, val credits: Int)

private object CryptoApi {
    suspend fun call(baseUrl: String, path: String, body: JSONObject?): Pair<Int, JSONObject> =
        withContext(Dispatchers.IO) {
            var conn: HttpURLConnection? = null
            try {
                conn = (URL(baseUrl.trim().trimEnd('/') + path).openConnection() as HttpURLConnection).apply {
                    requestMethod = if (body == null) "GET" else "POST"
                    connectTimeout = 15_000
                    readTimeout = 45_000
                    setRequestProperty("Accept", "application/json")
                    if (body != null) {
                        doOutput = true
                        setRequestProperty("Content-Type", "application/json; charset=utf-8")
                    }
                }
                if (body != null) conn.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
                val status = conn.responseCode
                val stream = if (status in 200..299) conn.inputStream else conn.errorStream
                val text = stream?.use { it.readBytes().toString(Charsets.UTF_8) } ?: ""
                Pair(status, try { JSONObject(text) } catch (e: Exception) { JSONObject() })
            } catch (e: Exception) {
                Pair(-1, JSONObject().put("error", e.message ?: "network error"))
            } finally {
                try { conn?.disconnect() } catch (ignored: Exception) {}
            }
        }
}

class TopUpCryptoActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) { TopUpCryptoScreen() }
            }
        }
    }
}

@Composable
fun TopUpCryptoScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val prefs = remember { context.getSharedPreferences(PREFS, Context.MODE_PRIVATE) }
    val ar = remember { Locale.getDefault().language == "ar" }
    fun tr(a: String, e: String) = if (ar) a else e

    val serverUrl = remember { prefs.getString("server_url", null)?.takeIf { it.isNotBlank() } ?: DEFAULT_SERVER_URL }
    val deviceId = remember {
        prefs.getString("device_id", null) ?: run {
            val androidId = Settings.Secure.getString(context.contentResolver, Settings.Secure.ANDROID_ID) ?: "device"
            ("cs_" + androidId).replace(Regex("[^A-Za-z0-9_-]"), "").take(64).padEnd(8, '0')
        }
    }
    var licenseKey by remember { mutableStateOf(prefs.getString("license_key", null) ?: "FREE_MODE") }
    var packs by remember { mutableStateOf<List<CryptoPack>>(emptyList()) }
    var balance by remember { mutableStateOf<Int?>(null) }
    var pendingOrder by remember { mutableStateOf(prefs.getString("pending_order", null)) }
    var busy by remember { mutableStateOf(true) }
    var status by remember { mutableStateOf("") }

    suspend fun refreshBalance() {
        if (licenseKey.isBlank() || licenseKey == "FREE_MODE" || serverUrl.isBlank()) return
        val (code, json) = CryptoApi.call(
            serverUrl, "/api/balance",
            JSONObject().put("licenseKey", licenseKey).put("deviceId", deviceId)
        )
        if (code in 200..299 && json.has("credits")) balance = json.optInt("credits")
    }

    fun clearPending() {
        pendingOrder = null
        prefs.edit().remove("pending_order").apply()
    }

    LaunchedEffect(Unit) {
        if (serverUrl.isBlank()) {
            status = tr("عنوان السيرفر غير مضبوط — افتح استوديو الكود ثم إعدادات السيرفر", "Server URL is not set - open Code Studio > Server settings")
            busy = false
            return@LaunchedEffect
        }
        // Remote control first: respect the payment switch and the provider chosen for this app
        val (cfgCode, cfg) = CryptoApi.call(serverUrl, "/api/config?package=" + context.packageName, null)
        if (cfgCode !in 200..299) {
            status = tr("تعذّر التحقق من حالة الدفع، حاول لاحقاً", "Could not check the payment status, try again later")
            busy = false
            return@LaunchedEffect
        }
        if (!cfg.optBoolean("paymentEnabled", false)) {
            status = tr("الخدمة مجانية حالياً، لا حاجة لشحن رصيد 🎉", "The service is free right now - no need to top up 🎉")
            busy = false
            return@LaunchedEffect
        }
        if (!cfg.optBoolean("nowpayments", true)) {
            status = tr("هذا التطبيق يستخدم طريقة دفع أخرى، استخدم زر الشحن الخاص به", "This app uses another payment method - use its own Top Up button")
            busy = false
            return@LaunchedEffect
        }
        val (pc, pj) = CryptoApi.call(serverUrl, "/api/nowpayments/packs?package=" + context.packageName, null)
        val arr = pj.optJSONArray("packs")
        if (pc in 200..299 && arr != null) {
            packs = (0 until arr.length()).map {
                val o = arr.getJSONObject(it)
                CryptoPack(o.optString("id"), o.optDouble("usd"), o.optInt("credits"))
            }
        }
        if (packs.isEmpty()) status = tr("لا توجد باقات متاحة حالياً", "No packs are available right now")
        refreshBalance()
        busy = false
    }

    // Wait for the payment: the server credits the account when the NOWPayments IPN arrives.
    LaunchedEffect(pendingOrder) {
        val order = pendingOrder ?: return@LaunchedEffect
        var polls = 0
        status = tr("بانتظار تأكيد الدفع... أكمل الدفع في المتصفح ثم عد إلى هنا", "Waiting for the payment... finish paying in the browser, then come back")
        while (polls < MAX_POLLS) {
            delay(POLL_MS)
            polls++
            val (code, json) = CryptoApi.call(
                serverUrl, "/api/nowpayments/status",
                JSONObject().put("deviceId", deviceId).put("orderId", order)
            )
            if (code in 200..299 && json.optString("status") == "paid") {
                val key = json.optString("licenseKey")
                if (key.isNotEmpty()) {
                    licenseKey = key
                    prefs.edit().putString("license_key", key).apply()
                }
                status = tr("تمت إضافة ${json.optInt("credits")} نقطة ✅", "Added ${json.optInt("credits")} credits ✅")
                clearPending()
                refreshBalance()
                return@LaunchedEffect
            }
            if (code == 404) { clearPending(); return@LaunchedEffect }
        }
        status = tr("لم يصل تأكيد الدفع بعد. إن دفعت فسيُضاف الرصيد تلقائياً، أعد فتح هذه الشاشة لاحقاً.",
            "No payment confirmation yet. If you paid, credits are added automatically - reopen this screen later.")
    }

    fun buy(pack: CryptoPack) {
        busy = true
        status = tr("جارٍ إنشاء فاتورة الدفع...", "Creating the payment invoice...")
        scope.launch {
            val body = JSONObject()
                .put("deviceId", deviceId)
                .put("packageName", context.packageName)
                .put("packId", pack.id)
            if (licenseKey.isNotBlank() && licenseKey != "FREE_MODE") body.put("licenseKey", licenseKey)
            val (code, json) = CryptoApi.call(serverUrl, "/api/nowpayments/create-invoice", body)
            val url = json.optString("invoice_url")
            val orderId = json.optString("orderId")
            if (code in 200..299 && url.startsWith("https://") && orderId.isNotEmpty()) {
                prefs.edit().putString("pending_order", orderId).apply()
                pendingOrder = orderId
                try {
                    context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                } catch (e: Exception) {
                    status = tr("تعذّر فتح المتصفح. الرابط: ", "Could not open the browser. Link: ") + url
                }
            } else {
                status = tr("تعذّر إنشاء الفاتورة: ", "Could not create the invoice: ") + json.optString("error", "HTTP $code")
            }
            busy = false
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text("🪙 " + tr("شحن الرصيد بالعملات الرقمية", "Top up with crypto"), style = MaterialTheme.typography.headlineSmall)
        Spacer(Modifier.height(8.dp))
        Text(
            tr("الرصيد الحالي: ", "Current balance: ") + (balance?.toString() ?: "—"),
            style = MaterialTheme.typography.titleMedium
        )
        Spacer(Modifier.height(16.dp))

        packs.forEach { pack ->
            Button(
                onClick = { buy(pack) },
                enabled = !busy && pendingOrder == null,
                modifier = Modifier.fillMaxWidth()
            ) {
                Text("${pack.credits} " + tr("نقطة", "credits") + "  —  $" + String.format(Locale.US, "%.2f", pack.usd))
            }
            Spacer(Modifier.height(8.dp))
        }

        if (busy || pendingOrder != null) {
            Spacer(Modifier.height(8.dp))
            CircularProgressIndicator()
        }
        if (pendingOrder != null) {
            Spacer(Modifier.height(8.dp))
            TextButton(onClick = { clearPending(); status = tr("تم إيقاف الانتظار", "Stopped waiting") }) {
                Text(tr("إيقاف الانتظار", "Stop waiting"))
            }
        }
        Spacer(Modifier.height(12.dp))
        Text(status)
    }
}
'''

TOPUP_ACTIVITY = TOPUP_ACTIVITY.replace('__DEFAULT_SERVER_URL__', DEFAULT_URL)
write(OWN_FILE, TOPUP_ACTIVITY)
print('✅ Wrote TopUpCryptoActivity.kt (no existing file touched)')

if not os.path.exists(MANIFEST):
    fail(MANIFEST + ' not found')
m = read(MANIFEST)
if 'android.permission.INTERNET' not in m:
    m = m.replace('<application', '<uses-permission android:name="android.permission.INTERNET" />\n\n    <application', 1)
if 'TopUpCryptoActivity' not in m:
    act = ('        <activity\n'
           '            android:name=".TopUpCryptoActivity"\n'
           '            android:exported="false"\n'
           '            android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode"\n'
           '            android:theme="@style/Theme.VoiceAssistant" />\n')
    if '</application>' not in m:
        fail('</application> not found in manifest')
    m = m.replace('</application>', act + '    </application>', 1)
write(MANIFEST, m)
print('✅ Updated AndroidManifest.xml')

if not os.path.exists(MAIN_SCREEN):
    fail(MAIN_SCREEN + ' not found')
s = read(MAIN_SCREEN)
ITEM = (
    '                                // ' + MENU_MARKER + '\n'
    '                                val cryptoCtx = androidx.compose.ui.platform.LocalContext.current\n'
    '                                DropdownMenuItem(\n'
    '                                    text = { Text(state.language.tr("شحن الرصيد (عملات رقمية)", "Top up (crypto)")) },\n'
    '                                    leadingIcon = { Text("🪙") },\n'
    '                                    onClick = {\n'
    '                                        showSettingsMenu = false\n'
    '                                        cryptoCtx.startActivity(\n'
    '                                            android.content.Intent(cryptoCtx, com.zevorix.assistant.TopUpCryptoActivity::class.java)\n'
    '                                        )\n'
    '                                    }\n'
    '                                )\n'
)
if MENU_MARKER in s or 'TopUpCryptoActivity::class.java' in s:
    print('✅ Top-up menu item already present')
else:
    anchor = -1
    for marker in ('// BUY_CREDITS_MENU_V1', '// CODE_STUDIO_MENU_V1', '// MCU_FLASH_MENU_V3'):
        anchor = s.find(marker)
        if anchor != -1:
            break
    if anchor != -1:
        line_start = s.rfind('\n', 0, anchor) + 1
        s = s[:line_start] + ITEM + s[line_start:]
        how = 'above the first known menu item'
    else:
        pat = re.compile(
            r'DropdownMenu\(\s*expanded\s*=\s*showSettingsMenu\s*,\s*'
            r'onDismissRequest\s*=\s*\{\s*showSettingsMenu\s*=\s*false\s*\}\s*\)\s*\{[ \t]*\n'
        )
        mm = pat.search(s)
        if not mm:
            fail('could not find the settings DropdownMenu in MainScreen.kt')
        s = s[:mm.end()] + ITEM + '                                HorizontalDivider()\n' + s[mm.end():]
        how = 'top of the settings menu'
    write(MAIN_SCREEN, s)
    print('✅ Injected Top-up menu item (' + how + ')')

print('🎉 NOWPayments top-up patch integrated!')
