# -*- coding: utf-8 -*-
import os
import re
import sys

PKG_DIR = 'app/src/main/java/com/zevorix/assistant'
IDE_ACTIVITY_FILE = os.path.join(PKG_DIR, 'Esp32IdeActivity.kt')
MANIFEST = 'app/src/main/AndroidManifest.xml'
MAIN_SCREEN = 'app/src/main/java/com/zevorix/assistant/ui/MainScreen.kt'

# ⚠️ ضع رابط سيرفر Render الخاص بك هنا بدون / في النهاية
RENDER_URL = "https://YOUR_RENDER_URL.onrender.com"

# ── 1. إنشاء Esp32IdeActivity.kt (محرر الأكواد والمترجم) ───────────────────────
ide_code = '''package com.zevorix.assistant

import android.os.Bundle
import android.widget.Toast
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
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import com.zevorix.assistant.data.AiSettings
import com.zevorix.assistant.data.LicenseManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.concurrent.TimeUnit

class Esp32IdeActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    Esp32IdeScreen()
                }
            }
        }
    }
}

@Composable
fun Esp32IdeScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val usbManager = remember { UsbSerialManager(context) }

    var code by remember {
        mutableStateOf(
            "void setup() {\\n" +
            "  pinMode(2, OUTPUT);\\n" +
            "}\\n\\n" +
            "void loop() {\\n" +
            "  digitalWrite(2, HIGH);\\n" +
            "  delay(1000);\\n" +
            "  digitalWrite(2, LOW);\\n" +
            "  delay(1000);\\n" +
            "}"
        )
    }
    var status by remember { mutableStateOf("جاهز") }
    var isWorking by remember { mutableStateOf(false) }

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp)
    ) {
        Text("محرر أكواد ESP32 (C++)", style = MaterialTheme.typography.titleLarge)
        Spacer(modifier = Modifier.height(8.dp))

        OutlinedTextField(
            value = code,
            onValueChange = { code = it },
            modifier = Modifier.weight(1f).fillMaxWidth(),
            textStyle = LocalTextStyle.current.copy(fontFamily = FontFamily.Monospace),
            label = { Text("اكتب كود Arduino هنا") }
        )

        Spacer(modifier = Modifier.height(12.dp))
        Text(text = "الحالة: $status", color = MaterialTheme.colorScheme.secondary)
        Spacer(modifier = Modifier.height(12.dp))

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            Button(
                onClick = {
                    isWorking = true
                    status = "جاري الترجمة على السيرفر..."
                    scope.launch {
                        try {
                            val binBytes = compileOnServer(code)
                            status = "تمت الترجمة بنجاح! حجم الملف: ${binBytes.size} بايت"
                            Toast.makeText(context, "بدء الحرق...", Toast.LENGTH_SHORT).show()
                            
                            val success = usbManager.flashFirmware(binBytes) { msg -> status = msg }
                            if (success) status = "تم الحرق بنجاح! ✅"
                        } catch (e: Exception) {
                            status = "فشل: ${e.message}"
                        } finally {
                            isWorking = false
                        }
                    }
                },
                enabled = !isWorking,
                modifier = Modifier.weight(1f)
            ) {
                if (isWorking) CircularProgressIndicator(modifier = Modifier.size(20.dp), color = MaterialTheme.colorScheme.onPrimary)
                else Text("ترجمة وحرق 🚀")
            }
        }
    }
}

suspend fun compileOnServer(code: String): ByteArray = withContext(Dispatchers.IO) {
    val client = OkHttpClient.Builder()
        .connectTimeout(30, TimeUnit.SECONDS)
        .readTimeout(180, TimeUnit.SECONDS)
        .build()

    val license = LicenseManager.getLicenseKey() ?: throw Exception("لا يوجد ترخيص")
    val deviceId = AiSettings.getDeviceId()

    val json = JSONObject()
        .put("code", code)
        .put("licenseKey", license)
        .put("deviceId", deviceId)
        .toString()

    val request = Request.Builder()
        .url("${RENDER_URL}/api/esp32/compile")
        .post(json.toRequestBody("application/json".toMediaType()))
        .build()

    val response = client.newCall(request).execute()
    val body = response.body?.string() ?: ""

    if (!response.isSuccessful) {
        throw Exception("فشل السيرفر: $body")
    }

    try {
        val jsonResponse = JSONObject(body)
        val base64 = jsonResponse.optString("binary", "")
        if (base64.isNotEmpty()) {
            return@withContext android.util.Base64.decode(base64, android.util.Base64.DEFAULT)
        }
    } catch (e: Exception) {
    }

    return@withContext response.body?.bytes() ?: throw Exception("استجابة فارغة")
}
'''

if not os.path.exists(IDE_ACTIVITY_FILE):
    with open(IDE_ACTIVITY_FILE, 'w', encoding='utf-8') as f:
        f.write(ide_code)
    print(f"✅ Created {IDE_ACTIVITY_FILE}")

# ── 2. تحديث AndroidManifest.xml ──────────────────────────────────────────────
if os.path.exists(MANIFEST):
    with open(MANIFEST, 'r', encoding='utf-8') as f:
        m = f.read()
    if 'Esp32IdeActivity' not in m:
        act = '        <activity android:name=".Esp32IdeActivity" android:exported="false" />\n'
        m = m.replace('</application>', act + '</application>')
        with open(MANIFEST, 'w', encoding='utf-8') as f:
            f.write(m)
        print("✅ Updated AndroidManifest.xml")

# ── 3. إضافة الزر للقائمة الجانبية ───────────────────────────────────────────────
if os.path.exists(MAIN_SCREEN):
    with open(MAIN_SCREEN, 'r', encoding='utf-8') as f:
        s = f.read()

    if 'Esp32IdeActivity::class.java' not in s:
        m = re.search(r"onDismissRequest\s*=\s*\{\s*showSettingsMenu\s*=\s*false\s*\}\s*\)\s*\{", s)
        
        if m:
            pos = m.end()
            item_code = (
                "\n                DropdownMenuItem(\n"
                f'                    text = {{ Text(state.language.tr("برمجة ESP32", "ESP32 IDE")) }},\n'
                f'                    leadingIcon = {{ Text("💻", style = androidx.compose.ui.text.TextStyle(fontSize = androidx.compose.ui.unit.TextUnit(20f, androidx.compose.ui.unit.TextUnitType.Sp))) }},\n'
                "                    onClick = {\n"
                "                        showSettingsMenu = false\n"
                "                        context.startActivity(android.content.Intent(context, com.zevorix.assistant.Esp32IdeActivity::class.java))\n"
                "                    }\n"
                "                )\n"
            )
            s = s[:pos] + item_code + s[pos:]
            
            if "val context" not in s:
                s = re.sub(r"(val state by viewModel\.uiState\.collectAsStateWithLifecycle\(\)\n)",
                            r"\1    val context = androidx.compose.ui.platform.LocalContext.current\n", s, count=1)

            with open(MAIN_SCREEN, 'w', encoding='utf-8', newline='\n') as f:
                f.write(s)
            print("✅ Injected ESP32 IDE menu item into MainScreen.kt")
        else:
            print("❌ ERROR: Could not find insertion point in MainScreen.kt.")
            sys.exit(1)

print("🎉 ESP32 IDE Patch fully integrated!")