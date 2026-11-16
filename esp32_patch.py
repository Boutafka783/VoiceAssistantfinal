# -*- coding: utf-8 -*-
import os
import re
import sys

PKG_DIR = 'app/src/main/java/com/zevorix/assistant'
ACTIVITY_FILE = os.path.join(PKG_DIR, 'Esp32FlashActivity.kt')
GRADLE_FILE = 'app/build.gradle.kts'
MANIFEST = 'app/src/main/AndroidManifest.xml'
MAIN_SCREEN = 'app/src/main/java/com/zevorix/assistant/ui/MainScreen.kt'
CHAT_BUBBLE = 'app/src/main/java/com/zevorix/assistant/ui/components/ChatBubble.kt'

def _replace_once(content, old, new):
    if new in content: return content
    if old not in content: return content
    return content.replace(old, new, 1)

def matching_paren(s, open_idx):
    depth, i, in_str = 0, open_idx, False
    while i < len(s):
        c = s[i]
        if in_str:
            if c == "\\": i += 1
            elif c == '"': in_str = False
        else:
            if c == '"': in_str = True
            elif c == "(": depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0: return i
        i += 1
    return -1

def find_insert_point(s):
    for marker in ("Robot Lab", "Mechanical Lab"):
        m = s.find(marker)
        if m != -1:
            start = s.rfind("DropdownMenuItem(", 0, m)
            if start != -1:
                end = matching_paren(s, start + len("DropdownMenuItem"))
                if end != -1:
                    return end + 1
    return None

# 1. إصلاح خطأ ChatBubble.kt (canFlash)
if os.path.exists(CHAT_BUBBLE):
    with open(CHAT_BUBBLE, 'r', encoding='utf-8') as f:
        cb = f.read()
    if "vararg args: Any?" not in cb:
        cb = re.sub(r'fun canFlash\(.*?\): Boolean', 'fun canFlash(language: String, fileName: String?, vararg args: Any?): Boolean', cb)
        with open(CHAT_BUBBLE, 'w', encoding='utf-8') as f:
            f.write(cb)
        print("✅ Patched ChatBubble.kt canFlash signature")

# 2. إضافة مكتبة USB للـ Gradle
if os.path.exists(GRADLE_FILE):
    with open(GRADLE_FILE, 'r', encoding='utf-8') as f:
        g = f.read()
    if "usb-serial-for-android" not in g:
        g = _replace_once(
            g,
            'implementation("com.squareup.okhttp3:okhttp:4.12.0")',
            'implementation("com.squareup.okhttp3:okhttp:4.12.0")\n    implementation("com.github.mik3y:usb-serial-for-android:3.7.0")'
        )
        with open(GRADLE_FILE, 'w', encoding='utf-8') as f:
            f.write(g)
        print("✅ Added USB Serial dependency")

# 3. إنشاء Esp32FlashActivity.kt
activity_code = '''package com.zevorix.assistant

import android.net.Uri
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

class Esp32FlashActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) { Esp32Screen() }
            }
        }
    }
}

@Composable
fun Esp32Screen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val usbManager = remember { com.zevorix.assistant.service.UsbSerialManager(context) }
    var fileUri by remember { mutableStateOf<Uri?>(null) }
    var fileName by remember { mutableStateOf("No file selected") }
    var isFlashing by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("Ready") }

    val filePicker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) {
            fileUri = uri
            fileName = uri.lastPathSegment ?: "firmware.bin"
            status = "File loaded"
        }
    }

    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Text("ESP32 USB Flasher", style = MaterialTheme.typography.headlineMedium)
        Spacer(modifier = Modifier.height(16.dp))
        Text(fileName)
        Spacer(modifier = Modifier.height(24.dp))

        Button(onClick = { filePicker.launch("application/octet-stream") }, enabled = !isFlashing) {
            Text("Select .bin File")
        }

        Spacer(modifier = Modifier.height(16.dp))

        Button(
            onClick = {
                if (fileUri == null) {
                    Toast.makeText(context, "Select a file first", Toast.LENGTH_SHORT).show()
                    return@Button
                }
                isFlashing = true
                scope.launch {
                    try {
                        val input = context.contentResolver.openInputStream(fileUri!!)
                        val bytes = input?.readBytes()
                        input?.close()
                        if (bytes == null || bytes.isEmpty()) throw Exception("Empty file")
                        if (bytes[0] != 0xE9.toByte()) throw Exception("Not a valid ESP32 firmware")
                        
                        val success = usbManager.flashFirmware(bytes) { msg -> status = msg }
                        if (success) {
                            status = "Flashing Successful! ✅"
                            Toast.makeText(context, "ESP32 Flashed!", Toast.LENGTH_LONG).show()
                        }
                    } catch (e: Exception) {
                        status = "Error: ${e.message}"
                    } finally {
                        isFlashing = false
                    }
                }
            },
            enabled = !isFlashing
        ) {
            if (isFlashing) CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.onPrimary)
            else Text("Flash ESP32")
        }

        Spacer(modifier = Modifier.height(24.dp))
        Text(status)
    }
}
'''
with open(ACTIVITY_FILE, 'w', encoding='utf-8') as f:
    f.write(activity_code)
print(f"✅ Created {ACTIVITY_FILE}")

# 4. تحديث AndroidManifest.xml
if os.path.exists(MANIFEST):
    with open(MANIFEST, 'r', encoding='utf-8') as f:
        m = f.read()
    if 'android.hardware.usb.host' not in m:
        m = m.replace('<application', '    <uses-feature android:name="android.hardware.usb.host" android:required="false" />\n\n    <application')
    if 'Esp32FlashActivity' not in m:
        act = '        <activity android:name=".Esp32FlashActivity" android:exported="false" />\n'
        m = m.replace('</application>', act + '</application>')
    with open(MANIFEST, 'w', encoding='utf-8') as f:
        f.write(m)
    print("✅ Updated AndroidManifest.xml")

# 5. إضافة الزر للقائمة
if os.path.exists(MAIN_SCREEN):
    with open(MAIN_SCREEN, 'r', encoding='utf-8') as f:
        s = f.read()

    if 'Esp32FlashActivity::class.java' not in s:
        pos = find_insert_point(s)
        if pos is not None:
            item_code = (
                "\n                DropdownMenuItem(\n"
                f'                    text = {{ Text(state.language.tr("حرق ESP32", "ESP32 Flasher")) }},\n'
                f'                    leadingIcon = {{ Text("🔌", style = androidx.compose.ui.text.TextStyle(fontSize = androidx.compose.ui.unit.TextUnit(20f, androidx.compose.ui.unit.TextUnitType.Sp))) }},\n'
                "                    onClick = {\n"
                "                        showSettingsMenu = false\n"
                "                        context.startActivity(android.content.Intent(context, com.zevorix.assistant.Esp32FlashActivity::class.java))\n"
                "                    }\n"
                "                )\n"
            )
            s = s[:pos] + item_code + s[pos:]
            if "val context" not in s:
                s = re.sub(r"(val state by viewModel\.uiState\.collectAsStateWithLifecycle\(\)\n)", r"\1    val context = androidx.compose.ui.platform.LocalContext.current\n", s, count=1)
            with open(MAIN_SCREEN, 'w', encoding='utf-8', newline='\n') as f:
                f.write(s)
            print("✅ Injected ESP32 Flasher menu item!")
        else:
            print("❌ ERROR: Could not find 'Robot Lab' insertion point in MainScreen.kt")
            sys.exit(1)
            
print("🎉 ESP32 Patch fully integrated!")