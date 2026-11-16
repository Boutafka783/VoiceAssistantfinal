# -*- coding: utf-8 -*-
"""
Code Studio patch (v1).

Adds a "Code Studio" screen to the app: write Arduino C/C++ code -> compile on the server
(POST /api/esp32/compile) -> flash the returned firmware straight to the board over USB OTG,
using the McuFlashManager that esp32_patch.py already installs.

Run it AFTER esp32_patch.py (it needs McuChip / McuFlashManager / McuUf2Writer).
Never deletes or overwrites existing project files. New classes: McuBoard, McuCompileClient,
CodeStudioActivity.

Optional env var:  CODE_STUDIO_SERVER_URL  -> default server URL baked into the screen.
If it is empty, the patch looks for an https://<name>.onrender.com URL inside the app sources.
The user can always change it from the screen's "Server settings" section.
"""
import os
import re
import sys

PKG = 'app/src/main/java/com/zevorix/assistant'
SERVICE_DIR = os.path.join(PKG, 'service')
MANIFEST = 'app/src/main/AndroidManifest.xml'
MAIN_SCREEN = os.path.join(PKG, 'ui', 'MainScreen.kt')
MENU_MARKER = 'CODE_STUDIO_MENU_V1'
MCU_MENU_MARKER = 'MCU_FLASH_MENU_V3'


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


# ───────────────────────── 0. prerequisites ─────────────────────────
for need in (
    os.path.join(SERVICE_DIR, 'McuChip.kt'),
    os.path.join(SERVICE_DIR, 'McuFlashManager.kt'),
    os.path.join(SERVICE_DIR, 'McuUf2Writer.kt'),
):
    if not os.path.exists(need):
        fail(need + ' not found - run esp32_patch.py before code_studio_patch.py')

# ───────────────────────── 1. default server URL ─────────────────────────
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
    for fn in ('app/build.gradle.kts', 'gradle.properties'):
        if os.path.exists(fn):
            m = pat.search(read(fn))
            if m:
                return m.group(0)
    return ''


DEFAULT_URL = detect_server_url()
print('ℹ️ Default server URL: ' + (DEFAULT_URL or '(none - the user types it once in the screen)'))

# ───────────────────────── 2. Kotlin sources ─────────────────────────
MCU_BOARD = r'''package com.zevorix.assistant.service

/**
 * Boards offered by Code Studio. [id] is what the server expects in "board".
 * Several boards share one compile target (the old/new Nano bootloaders produce the same .hex).
 */
enum class McuBoard(
    val id: String,
    val serverId: String,
    val title: String,
    val chip: McuChip,
    val ext: String
) {
    ESP32("esp32", "esp32", "ESP32", McuChip.ESP32, ".bin"),
    ESP32_S2("esp32s2", "esp32s2", "ESP32-S2", McuChip.ESP32_S2, ".bin"),
    ESP32_S3("esp32s3", "esp32s3", "ESP32-S3", McuChip.ESP32_S3, ".bin"),
    ESP32_C3("esp32c3", "esp32c3", "ESP32-C3", McuChip.ESP32_C3, ".bin"),
    UNO("uno", "uno", "Arduino Uno", McuChip.ARDUINO_UNO, ".hex"),
    NANO("nano", "nano", "Arduino Nano (new bootloader)", McuChip.ARDUINO_UNO, ".hex"),
    NANO_OLD("nano_old", "nano", "Arduino Nano (old bootloader)", McuChip.ARDUINO_NANO_OLD, ".hex"),
    ESP8266("esp8266", "esp8266", "ESP8266 NodeMCU", McuChip.ESP8266, ".bin"),
    STM32("stm32", "stm32", "STM32 Blue Pill", McuChip.STM32, ".bin"),
    PICO("pico", "pico", "Raspberry Pi Pico", McuChip.PICO, ".uf2");

    companion object {
        fun fromId(id: String?): McuBoard? = entries.firstOrNull { it.id == id }
    }
}
'''

MCU_COMPILE_CLIENT = r'''package com.zevorix.assistant.service

import android.util.Base64
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

sealed class McuCompileResult {
    class Success(
        val bytes: ByteArray,
        val flashOffset: Long,
        val remaining: Int?,
        val log: String
    ) : McuCompileResult()

    class Failure(
        val code: String,
        val message: String,
        val log: String,
        val refunded: Boolean
    ) : McuCompileResult()
}

/** Calls POST {baseUrl}/api/esp32/compile and decodes the firmware image from the JSON reply. */
object McuCompileClient {

    suspend fun compile(
        baseUrl: String,
        licenseKey: String,
        deviceId: String,
        board: String,
        code: String
    ): McuCompileResult = withContext(Dispatchers.IO) {
        var conn: HttpURLConnection? = null
        try {
            val url = URL(baseUrl.trim().trimEnd('/') + "/api/esp32/compile")
            conn = (url.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 15_000
                readTimeout = 240_000
                doOutput = true
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
                setRequestProperty("Accept", "application/json")
            }
            val body = JSONObject()
                .put("licenseKey", licenseKey)
                .put("deviceId", deviceId)
                .put("board", board)
                .put("code", code)
                .toString()
            conn.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }

            val status = conn.responseCode
            val stream = if (status in 200..299) conn.inputStream else conn.errorStream
            val text = stream?.use { it.readBytes().toString(Charsets.UTF_8) } ?: ""
            val json = try { JSONObject(text) } catch (e: Exception) { JSONObject() }

            if (status in 200..299 && json.optString("status") == "ok") {
                val b64 = json.optString("bin")
                if (b64.isEmpty()) {
                    return@withContext McuCompileResult.Failure("EMPTY_REPLY", "The server sent no firmware", "", false)
                }
                val bytes = Base64.decode(b64, Base64.DEFAULT)
                val expected = json.optString("sha256")
                if (expected.isNotEmpty()) {
                    val actual = MessageDigest.getInstance("SHA-256").digest(bytes)
                        .joinToString("") { "%02x".format(it) }
                    if (!actual.equals(expected, ignoreCase = true)) {
                        return@withContext McuCompileResult.Failure(
                            "BAD_CHECKSUM", "Firmware checksum mismatch - try again", "", false
                        )
                    }
                }
                val remaining = if (json.has("remaining") && !json.isNull("remaining")) json.optInt("remaining") else null
                McuCompileResult.Success(bytes, json.optLong("flashOffset", 0L), remaining, json.optString("log"))
            } else {
                val code = json.optString("error").ifEmpty { "HTTP_$status" }
                McuCompileResult.Failure(
                    code,
                    json.optString("message"),
                    json.optString("log"),
                    json.optBoolean("refunded", false)
                )
            }
        } catch (e: java.net.SocketTimeoutException) {
            McuCompileResult.Failure("NET_TIMEOUT", "The server did not answer in time", "", false)
        } catch (e: java.io.IOException) {
            McuCompileResult.Failure("NET_ERROR", e.message ?: "Network error", "", false)
        } finally {
            try { conn?.disconnect() } catch (ignored: Exception) { }
        }
    }
}
'''

CODE_STUDIO_ACTIVITY = r'''package com.zevorix.assistant

import android.content.Context
import android.os.Bundle
import android.provider.Settings
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.zevorix.assistant.service.McuBoard
import com.zevorix.assistant.service.McuChip
import com.zevorix.assistant.service.McuCompileClient
import com.zevorix.assistant.service.McuCompileResult
import com.zevorix.assistant.service.McuFamily
import com.zevorix.assistant.service.McuFlashManager
import com.zevorix.assistant.service.McuUf2Writer
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.util.Locale

private const val DEFAULT_SERVER_URL = "__DEFAULT_SERVER_URL__"
private const val PREFS = "code_studio"

private val BLINK_TEMPLATE = """
#ifndef LED_BUILTIN
#define LED_BUILTIN 2
#endif

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
}

void loop() {
  digitalWrite(LED_BUILTIN, HIGH);
  delay(500);
  digitalWrite(LED_BUILTIN, LOW);
  delay(500);
}
""".trimIndent()

/**
 * Other screens can open Code Studio with code already filled in:
 *   intent.putExtra("code", "...") and intent.putExtra("board", "uno")
 */
class CodeStudioActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        val code = intent.getStringExtra("code")
        val board = intent.getStringExtra("board")
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) { CodeStudioScreen(code, board) }
            }
        }
    }
}

@Composable
fun CodeStudioScreen(initialCode: String?, initialBoard: String?) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val manager = remember { McuFlashManager(context) }
    val prefs = remember { context.getSharedPreferences(PREFS, Context.MODE_PRIVATE) }
    val ar = remember { Locale.getDefault().language == "ar" }
    fun tr(a: String, e: String) = if (ar) a else e

    val defaultDeviceId = remember {
        val androidId = Settings.Secure.getString(context.contentResolver, Settings.Secure.ANDROID_ID) ?: "device"
        ("cs_" + androidId).replace(Regex("[^A-Za-z0-9_-]"), "").take(64).padEnd(8, '0')
    }

    var board by remember {
        mutableStateOf(
            McuBoard.fromId(initialBoard) ?: McuBoard.fromId(prefs.getString("board", null)) ?: McuBoard.ESP32
        )
    }
    var code by remember { mutableStateOf(initialCode ?: prefs.getString("code", null) ?: BLINK_TEMPLATE) }
    var serverUrl by remember {
        mutableStateOf(prefs.getString("server_url", null)?.takeIf { it.isNotBlank() } ?: DEFAULT_SERVER_URL)
    }
    var licenseKey by remember { mutableStateOf(prefs.getString("license_key", null) ?: "FREE_MODE") }
    var deviceId by remember { mutableStateOf(prefs.getString("device_id", null) ?: defaultDeviceId) }
    var showSettings by remember { mutableStateOf(DEFAULT_SERVER_URL.isEmpty() && serverUrl.isEmpty()) }
    var menuOpen by remember { mutableStateOf(false) }

    var busy by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("") }
    var percent by remember { mutableIntStateOf(0) }
    var log by remember { mutableStateOf("") }
    var firmware by remember { mutableStateOf<ByteArray?>(null) }
    var firmwareOffset by remember { mutableLongStateOf(0L) }

    fun save() {
        prefs.edit()
            .putString("board", board.id)
            .putString("code", code)
            .putString("server_url", serverUrl.trim())
            .putString("license_key", licenseKey.trim())
            .putString("device_id", deviceId.trim())
            .apply()
    }

    fun errorText(c: String, refunded: Boolean): String {
        val refundNote = if (refunded) tr(" (تم ردّ الرصيد)", " (credits refunded)") else ""
        return when (c) {
            "COMPILE_FAILED" -> tr("فشلت الترجمة — راجع السجل", "Compile failed - see the log") + refundNote
            "COMPILE_TIMEOUT" -> tr("انتهت مهلة الترجمة", "Compile timed out") + refundNote
            "INVALID_LICENSE" -> tr("الترخيص غير صالح — راجع إعدادات السيرفر", "Invalid license - check server settings")
            "INSUFFICIENT_CREDITS" -> tr("الرصيد غير كافٍ", "Not enough credits")
            "RATE_LIMIT" -> tr("طلبات كثيرة، انتظر قليلاً", "Too many requests, wait a moment")
            "COMPILER_BUSY" -> tr("المترجم مشغول، أعد المحاولة بعد لحظات", "Compiler is busy, try again shortly")
            "COMPILER_NOT_AVAILABLE" -> tr("المترجم غير متوفر على السيرفر", "Compiler is not available on the server")
            "BAD_BOARD" -> tr("هذه اللوحة غير مدعومة على السيرفر بعد", "This board is not supported by the server yet")
            "BAD_CODE" -> tr("الكود غير مقبول (فارغ أو طويل أو يحتوي أمراً ممنوعاً)", "Code rejected (empty, too long, or forbidden directive)")
            "BIN_TOO_LARGE" -> tr("الملف الناتج كبير جداً", "The firmware is too large") + refundNote
            "NET_TIMEOUT" -> tr("السيرفر لم يرد في الوقت المناسب", "The server did not answer in time")
            "NET_ERROR" -> tr("تعذّر الاتصال بالسيرفر", "Could not reach the server")
            "BAD_CHECKSUM" -> tr("الملف وصل تالفاً، أعد الترجمة", "Firmware arrived corrupted, compile again")
            else -> tr("خطأ من السيرفر: ", "Server error: ") + c + refundNote
        }
    }

    val saver = rememberLauncherForActivityResult(
        ActivityResultContracts.CreateDocument("application/octet-stream")
    ) { dest ->
        val fw = firmware
        if (dest == null || fw == null) {
            status = tr("تم الإلغاء", "Cancelled")
        } else {
            scope.launch {
                busy = true
                status = tr("جارٍ النسخ إلى اللوحة...", "Copying to the board...")
                try {
                    withContext(Dispatchers.IO) { McuUf2Writer.write(context, dest, fw) }
                    percent = 100
                    status = tr("تم النسخ ✅ ستعيد اللوحة التشغيل تلقائياً", "Copied ✅ the board reboots by itself")
                } catch (e: Exception) {
                    status = "Error: ${e.message}"
                } finally {
                    busy = false
                }
            }
        }
    }

    fun compile() {
        if (serverUrl.isBlank()) {
            status = tr("أدخل عنوان السيرفر أولاً", "Enter the server URL first")
            showSettings = true
            return
        }
        if (code.isBlank()) {
            status = tr("الكود فارغ", "The code is empty")
            return
        }
        save()
        busy = true
        firmware = null
        log = ""
        percent = 0
        status = tr("جارٍ الترجمة على السيرفر... قد تستغرق دقيقة", "Compiling on the server... this can take a minute")
        scope.launch {
            try {
                val r = McuCompileClient.compile(serverUrl, licenseKey.trim(), deviceId.trim(), board.serverId, code)
                when (r) {
                    is McuCompileResult.Success -> {
                        firmware = r.bytes
                        firmwareOffset = r.flashOffset
                        log = r.log
                        val left = if (r.remaining != null) tr(" — الرصيد المتبقي ", " — credits left ") + r.remaining else ""
                        status = tr("تمت الترجمة ✅ الحجم ", "Compiled ✅ size ") + (r.bytes.size / 1024) + " KB" + left
                    }
                    is McuCompileResult.Failure -> {
                        log = r.log.ifBlank { r.message }
                        status = errorText(r.code, r.refunded)
                    }
                }
            } catch (e: Exception) {
                status = "Error: ${e.message}"
            } finally {
                busy = false
            }
        }
    }

    fun flash() {
        val fw = firmware
        if (fw == null) {
            status = tr("ترجم الكود أولاً", "Compile the code first")
            return
        }
        if (board.chip.family == McuFamily.UF2) {
            status = tr("اختر قرص RPI-RP2 واضغط حفظ", "Pick the RPI-RP2 drive and tap Save")
            saver.launch("firmware.uf2")
            return
        }
        busy = true
        percent = 0
        scope.launch {
            try {
                manager.flash(board.chip, fw, firmwareOffset.toInt()) { msg, pct ->
                    status = msg
                    if (pct >= 0) percent = pct
                }
            } catch (e: Exception) {
                status = "Error: ${e.message}"
            } finally {
                busy = false
            }
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text("💻 " + tr("استوديو الكود", "Code Studio"), style = MaterialTheme.typography.headlineSmall)
        Spacer(Modifier.height(12.dp))

        Box {
            OutlinedButton(onClick = { menuOpen = true }, enabled = !busy) {
                Text(board.title + "  ▾")
            }
            DropdownMenu(expanded = menuOpen, onDismissRequest = { menuOpen = false }) {
                McuBoard.entries.forEach { b ->
                    DropdownMenuItem(
                        text = { Text(b.title) },
                        onClick = {
                            board = b
                            firmware = null
                            menuOpen = false
                        }
                    )
                }
            }
        }
        Spacer(Modifier.height(4.dp))
        Text(tr(board.chip.noteAr, board.chip.noteEn), style = MaterialTheme.typography.bodySmall)

        Spacer(Modifier.height(12.dp))
        CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
            OutlinedTextField(
                value = code,
                onValueChange = { code = it; firmware = null },
                modifier = Modifier.fillMaxWidth(),
                textStyle = TextStyle(
                    fontFamily = FontFamily.Monospace,
                    fontSize = 13.sp,
                    textDirection = TextDirection.Ltr
                ),
                minLines = 12,
                maxLines = 24,
                enabled = !busy,
                label = { Text("sketch.ino (C / C++)") }
            )
        }

        Spacer(Modifier.height(12.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Button(enabled = !busy, onClick = { compile() }) {
                Text(if (busy && firmware == null) tr("جارٍ العمل...", "Working...") else tr("ترجمة", "Compile"))
            }
            Button(enabled = !busy && firmware != null, onClick = { flash() }) {
                Text(if (board.chip.family == McuFamily.UF2) tr("نسخ إلى Pico", "Copy to Pico") else tr("حرق على اللوحة", "Flash"))
            }
        }
        Spacer(Modifier.height(4.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            TextButton(enabled = !busy, onClick = { code = BLINK_TEMPLATE; firmware = null }) {
                Text(tr("مثال Blink", "Blink example"))
            }
            TextButton(onClick = { showSettings = !showSettings }) {
                Text(tr("إعدادات السيرفر", "Server settings"))
            }
        }

        if (showSettings) {
            Spacer(Modifier.height(4.dp))
            OutlinedTextField(
                value = serverUrl,
                onValueChange = { serverUrl = it.trim() },
                label = { Text(tr("عنوان السيرفر", "Server URL")) },
                placeholder = { Text("https://your-app.onrender.com") },
                singleLine = true,
                enabled = !busy,
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(8.dp))
            OutlinedTextField(
                value = licenseKey,
                onValueChange = { licenseKey = it.trim() },
                label = { Text(tr("مفتاح الترخيص", "License key")) },
                singleLine = true,
                enabled = !busy,
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(8.dp))
            OutlinedTextField(
                value = deviceId,
                onValueChange = { deviceId = it.trim() },
                label = { Text(tr("معرّف الجهاز", "Device ID")) },
                singleLine = true,
                enabled = !busy,
                modifier = Modifier.fillMaxWidth()
            )
        }

        Spacer(Modifier.height(16.dp))
        if (busy || percent > 0) {
            LinearProgressIndicator(progress = { percent / 100f }, modifier = Modifier.fillMaxWidth())
            Spacer(Modifier.height(8.dp))
        }
        Text(status)

        if (log.isNotBlank()) {
            Spacer(Modifier.height(12.dp))
            Surface(
                tonalElevation = 2.dp,
                shape = MaterialTheme.shapes.small,
                modifier = Modifier.fillMaxWidth()
            ) {
                CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
                    Text(
                        text = log,
                        style = TextStyle(fontFamily = FontFamily.Monospace, fontSize = 11.sp),
                        modifier = Modifier
                            .padding(8.dp)
                            .horizontalScroll(rememberScrollState())
                    )
                }
            }
        }
    }
}
'''

CODE_STUDIO_ACTIVITY = CODE_STUDIO_ACTIVITY.replace('__DEFAULT_SERVER_URL__', DEFAULT_URL)

write(os.path.join(SERVICE_DIR, 'McuBoard.kt'), MCU_BOARD)
write(os.path.join(SERVICE_DIR, 'McuCompileClient.kt'), MCU_COMPILE_CLIENT)
write(os.path.join(PKG, 'CodeStudioActivity.kt'), CODE_STUDIO_ACTIVITY)
print('✅ Wrote McuBoard.kt, McuCompileClient.kt, CodeStudioActivity.kt (no existing file touched)')

# ───────────────────────── 3. AndroidManifest.xml ─────────────────────────
if not os.path.exists(MANIFEST):
    fail(MANIFEST + ' not found')
m = read(MANIFEST)
if 'android.permission.INTERNET' not in m:
    m = m.replace('<application', '<uses-permission android:name="android.permission.INTERNET" />\n\n    <application', 1)
if 'CodeStudioActivity' not in m:
    act = ('        <activity\n'
           '            android:name=".CodeStudioActivity"\n'
           '            android:exported="false"\n'
           '            android:windowSoftInputMode="adjustResize"\n'
           '            android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode"\n'
           '            android:theme="@style/Theme.VoiceAssistant" />\n')
    if '</application>' not in m:
        fail('</application> not found in manifest')
    m = m.replace('</application>', act + '    </application>', 1)
write(MANIFEST, m)
print('✅ Updated AndroidManifest.xml')

# ───────────────────────── 4. Menu item ─────────────────────────
if not os.path.exists(MAIN_SCREEN):
    fail(MAIN_SCREEN + ' not found')
s = read(MAIN_SCREEN)

ITEM = (
    '                                // ' + MENU_MARKER + '\n'
    '                                val csCtx = androidx.compose.ui.platform.LocalContext.current\n'
    '                                DropdownMenuItem(\n'
    '                                    text = { Text(state.language.tr("استوديو الكود (C/C++)", "Code Studio (C/C++)")) },\n'
    '                                    leadingIcon = { Text("💻") },\n'
    '                                    onClick = {\n'
    '                                        showSettingsMenu = false\n'
    '                                        csCtx.startActivity(\n'
    '                                            android.content.Intent(csCtx, com.zevorix.assistant.CodeStudioActivity::class.java)\n'
    '                                        )\n'
    '                                    }\n'
    '                                )\n'
)

if MENU_MARKER in s or 'CodeStudioActivity::class.java' in s:
    print('✅ Code Studio menu item already present')
else:
    k = s.find('// ' + MCU_MENU_MARKER)
    if k != -1:
        line_start = s.rfind('\n', 0, k) + 1
        s = s[:line_start] + ITEM + s[line_start:]
        how = 'above the MCU Flasher item'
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
    print('✅ Injected Code Studio menu item (' + how + ')')

print('🎉 Code Studio patch v1 integrated!')
