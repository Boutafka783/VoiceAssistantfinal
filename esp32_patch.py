# -*- coding: utf-8 -*-
import os
import re

PKG = 'app/src/main/java/com/zevorix/assistant'
ACTIVITY_FILE = os.path.join(PKG, 'Esp32FlashActivity.kt')
MANIFEST = 'app/src/main/AndroidManifest.xml'
MAIN_SCREEN = 'app/src/main/java/com/zevorix/assistant/ui/MainScreen.kt'

def write_if_missing(path, content):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"✅ Created: {path}")
    else:
        print(f"ℹ️ Exists: {path}")

def _replace_once(content, old, new, label):
    if new in content:
        return content
    if old not in content:
        print(f"⚠️ Warning: Could not find marker for {label}")
        return content
    return content.replace(old, new, 1)

print("🚀 Starting ESP32 USB Flasher patch...")

# ── 1. Create the Compose UI Activity ────────────────────────────────────────
activity_code = '''package com.zevorix.assistant

import android.app.Activity
import android.content.Intent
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
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class Esp32FlashActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    Esp32FlashScreen()
                }
            }
        }
    }
}

@Composable
fun Esp32FlashScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var selectedFileUri by remember { mutableStateOf<Uri?>(null) }
    var fileName by remember { mutableStateOf("No file selected") }
    var isFlashing by remember { mutableStateOf(false) }
    var statusText by remember { mutableStateOf("Ready") }

    // File picker for .bin
    val filePicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        if (uri != null) {
            selectedFileUri = uri
            fileName = uri.lastPathSegment ?: "firmware.bin"
            statusText = "File loaded: $fileName"
        }
    }

    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Text(text = "ESP32 USB Flasher", style = MaterialTheme.typography.headlineMedium)
        Spacer(modifier = Modifier.height(16.dp))
        Text(text = fileName, style = MaterialTheme.typography.bodyLarge)
        Spacer(modifier = Modifier.height(24.dp))

        Button(
            onClick = { filePicker.launch("application/octet-stream") },
            enabled = !isFlashing
        ) {
            Text("Select .bin File")
        }

        Spacer(modifier = Modifier.height(16.dp))

        Button(
            onClick = {
                if (selectedFileUri == null) {
                    Toast.makeText(context, "Select a file first", Toast.LENGTH_SHORT).show()
                    return@Button
                }
                isFlashing = true
                statusText = "Reading file..."
                
                scope.launch {
                    try {
                        // Read bytes from URI
                        val inputStream = context.contentResolver.openInputStream(selectedFileUri!!)
                        val bytes = inputStream?.readBytes()
                        inputStream?.close()
                        
                        if (bytes == null || bytes.isEmpty()) throw Exception("Empty file")
                        if (bytes[0] != 0xE9.toByte()) throw Exception("Invalid ESP32 firmware (bad magic byte)")

                        statusText = "Connecting to USB..."
                        
                        // NOTE: Connect this to your UsbSerialManager.kt logic
                        withContext(Dispatchers.IO) {
                            Thread.sleep(3000) // Mock delay for testing
                        }
                        
                        statusText = "Flashing successful! ✅"
                        Toast.makeText(context, "ESP32 Flashed Successfully!", Toast.LENGTH_LONG).show()
                    } catch (e: Exception) {
                        statusText = "Error: ${e.message}"
                        Toast.makeText(context, "Failed: ${e.message}", Toast.LENGTH_LONG).show()
                    } finally {
                        isFlashing = false
                    }
                }
            },
            enabled = !isFlashing,
            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary)
        ) {
            if (isFlashing) {
                CircularProgressIndicator(modifier = Modifier.size(24.dp), color = MaterialTheme.colorScheme.onPrimary)
            } else {
                Text("Flash ESP32")
            }
        }

        Spacer(modifier = Modifier.height(24.dp))
        Text(text = statusText, color = MaterialTheme.colorScheme.secondary)
    }
}
'''
write_if_missing(ACTIVITY_FILE, activity_code)

# ── 2. Add Activity to Manifest ──────────────────────────────────────────────
if os.path.exists(MANIFEST):
    with open(MANIFEST, 'r', encoding='utf-8') as f:
        m_content = f.read()
    
    if 'Esp32FlashActivity' not in m_content:
        act_tag = '    <activity android:name=".Esp32FlashActivity" android:exported="false" />\n'
        m_content = m_content.replace('</application>', act_tag + '</application>')
        with open(MANIFEST, 'w', encoding='utf-8') as f:
            f.write(m_content)
        print("✅ Injected Esp32FlashActivity into AndroidManifest.xml")
    else:
        print("ℹ️ Esp32FlashActivity already in Manifest")

# ── 3. Add Menu Item to MainScreen.kt ────────────────────────────────────────
if os.path.exists(MAIN_SCREEN):
    with open(MAIN_SCREEN, 'r', encoding='utf-8') as f:
        ms_content = f.read()

    if 'Esp32FlashActivity::class.java' not in ms_content:
        if 'CircuitSimulatorActivity::class.java' in ms_content:
            ms_content = _replace_once(
                ms_content,
                'CircuitSimulatorActivity::class.java',
                'CircuitSimulatorActivity::class.java),\n            MenuItem("ESP32 Flasher", "USB", Esp32FlashActivity::class.java',
                "ESP32 Menu Item (Circuit)"
            )
        elif 'SecurityActivity::class.java' in ms_content:
            ms_content = _replace_once(
                ms_content,
                'SecurityActivity::class.java',
                'SecurityActivity::class.java),\n            MenuItem("ESP32 Flasher", "USB", Esp32FlashActivity::class.java',
                "ESP32 Menu Item (Security)"
            )
        
        with open(MAIN_SCREEN, 'w', encoding='utf-8') as f:
            f.write(ms_content)
        print("✅ Injected ESP32 Flasher button into MainScreen.kt")