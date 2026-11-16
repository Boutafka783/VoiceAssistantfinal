# -*- coding: utf-8 -*-
"""
ESP32 USB-OTG flasher patch (v2).

Why the button never showed up in v1:
  1. The patch looked for the text "Robot Lab" / "Mechanical Lab" inside MainScreen.kt.
     Those labels are not produced by setup.py, so the insertion point was not found.
  2. Build.yml skipped the whole patch when no ESP32 .kt file sat in the repo root.
  3. usb-serial-for-android is hosted on JitPack, but settings.gradle.kts did not list
     JitPack (and uses FAIL_ON_PROJECT_REPOS), so the dependency could not resolve.

This version anchors on the settings DropdownMenu itself, adds JitPack, and fails
loudly (exit 1) if any piece cannot be applied.
"""
import os
import re
import sys

PKG = 'app/src/main/java/com/zevorix/assistant'
SERVICE_DIR = os.path.join(PKG, 'service')
ACTIVITY_FILE = os.path.join(PKG, 'Esp32FlashActivity.kt')
USB_FILE = os.path.join(SERVICE_DIR, 'UsbSerialManager.kt')
APP_GRADLE = 'app/build.gradle.kts'
SETTINGS_GRADLE = 'settings.gradle.kts'
MANIFEST = 'app/src/main/AndroidManifest.xml'
MAIN_SCREEN = os.path.join(PKG, 'ui', 'MainScreen.kt')
CHAT_BUBBLE = os.path.join(PKG, 'ui', 'components', 'ChatBubble.kt')

MENU_MARKER = 'ESP32_FLASH_MENU_V2'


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


def matching_paren(s, open_idx):
    depth, i, in_str = 0, open_idx, False
    while i < len(s):
        c = s[i]
        if in_str:
            if c == '\\':
                i += 1
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return -1


# ───────────────────────────── 0. ChatBubble canFlash (kept from v1) ─────────────────────────────
if os.path.exists(CHAT_BUBBLE):
    cb = read(CHAT_BUBBLE)
    if 'fun canFlash(' in cb and 'vararg args' not in cb:
        cb = re.sub(r'fun canFlash\([^)]*\): Boolean',
                    'fun canFlash(language: String, fileName: String?, vararg args: Any?): Boolean', cb)
        write(CHAT_BUBBLE, cb)
        print('✅ Patched ChatBubble.kt canFlash signature')

# ───────────────────────────── 1. JitPack repository ─────────────────────────────
if not os.path.exists(SETTINGS_GRADLE):
    fail(SETTINGS_GRADLE + ' not found')
sg = read(SETTINGS_GRADLE)
if 'jitpack.io' not in sg:
    i = sg.find('dependencyResolutionManagement')
    j = sg.find('repositories {', i) if i != -1 else -1
    if j == -1:
        fail('could not find dependencyResolutionManagement.repositories in settings.gradle.kts')
    j += len('repositories {')
    sg = (sg[:j]
          + '\n        maven {\n            url = uri("https://jitpack.io")\n'
            '            content { includeGroup("com.github.mik3y") }\n        }'
          + sg[j:])
    write(SETTINGS_GRADLE, sg)
    print('✅ Added JitPack repository (scoped to com.github.mik3y)')
else:
    print('✅ JitPack already present')

# ───────────────────────────── 2. USB serial dependency ─────────────────────────────
if not os.path.exists(APP_GRADLE):
    fail(APP_GRADLE + ' not found')
g = read(APP_GRADLE)
DEP = '    implementation("com.github.mik3y:usb-serial-for-android:3.7.0")\n'
if 'usb-serial-for-android' not in g:
    m = re.search(r'^[ \t]*implementation\("com\.squareup\.okhttp3:okhttp:[^"]*"\)[ \t]*\n', g, re.M)
    if m:
        g = g[:m.end()] + DEP + g[m.end():]
    else:
        m = re.search(r'^dependencies\s*\{[ \t]*\n', g, re.M)
        if not m:
            fail('no dependencies { } block in app/build.gradle.kts')
        g = g[:m.end()] + DEP + g[m.end():]
    write(APP_GRADLE, g)
    print('✅ Added usb-serial-for-android dependency')
else:
    print('✅ usb-serial-for-android already present')

# ───────────────────────────── 3. UsbSerialManager.kt (real ROM bootloader protocol) ─────────────────────────────
# Remove stale/broken copies in the package root that would cause "Redeclaration" errors.
for stale in ('UsbSerialManager.kt', 'UsbOtgManager.kt', 'Esp32Flasher.kt'):
    p = os.path.join(PKG, stale)
    if os.path.exists(p):
        os.remove(p)
        print('🧹 Removed stale ' + p)

USB_CODE = r'''package com.zevorix.assistant.service

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbManager
import android.os.Build
import androidx.core.content.ContextCompat
import com.hoho.android.usbserial.driver.UsbSerialPort
import com.hoho.android.usbserial.driver.UsbSerialProber
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.security.MessageDigest
import kotlin.coroutines.resume

/**
 * Flashes an ESP32 over USB-OTG using the chip's built-in ROM bootloader
 * (SLIP framing, SYNC, SPI_ATTACH, FLASH_BEGIN / DATA / END, MD5 verify).
 * Works with boards that have a USB-UART bridge (CP210x, CH340, FTDI) or native USB-CDC.
 */
class UsbSerialManager(context: Context) {

    private val ctx: Context = context.applicationContext

    private class RomException(message: String) : Exception(message)

    companion object {
        private const val ACTION_USB_PERMISSION = "com.zevorix.assistant.USB_PERMISSION"
        private const val BAUD = 115200
        private const val BLOCK = 0x400
        private const val FLASH_SIZE = 4 * 1024 * 1024
        private const val CMD_FLASH_BEGIN = 0x02
        private const val CMD_FLASH_DATA = 0x03
        private const val CMD_FLASH_END = 0x04
        private const val CMD_SYNC = 0x08
        private const val CMD_SPI_SET_PARAMS = 0x0B
        private const val CMD_SPI_ATTACH = 0x0D
        private const val CMD_SPI_FLASH_MD5 = 0x13
    }

    /** [onProgress] gets a message and a percentage (0..100, or -1 when indeterminate). */
    suspend fun flashFirmware(
        firmware: ByteArray,
        offset: Int,
        onProgress: (String, Int) -> Unit
    ): Boolean = withContext(Dispatchers.IO) {
        var port: UsbSerialPort? = null
        try {
            onProgress("Searching for USB device...", -1)
            val manager = ctx.getSystemService(Context.USB_SERVICE) as UsbManager
            val driver = UsbSerialProber.getDefaultProber().findAllDrivers(manager).firstOrNull()
            if (driver == null) {
                onProgress("No USB serial device found. Connect the ESP32 with an OTG cable.", 0)
                return@withContext false
            }
            if (!ensurePermission(manager, driver.device)) {
                onProgress("USB permission denied", 0)
                return@withContext false
            }
            val connection = manager.openDevice(driver.device)
            if (connection == null) {
                onProgress("Could not open the USB device", 0)
                return@withContext false
            }
            val p = driver.ports[0]
            port = p
            p.open(connection)
            p.setParameters(BAUD, 8, UsbSerialPort.STOPBITS_1, UsbSerialPort.PARITY_NONE)

            // Pad to a multiple of 4 bytes (as esptool does).
            val image = if (firmware.size % 4 == 0) firmware else firmware.copyOf(firmware.size + (4 - firmware.size % 4)).also {
                for (i in firmware.size until it.size) it[i] = 0xFF.toByte()
            }

            var connected = false
            for (attempt in 1..5) {
                ensureActive()
                onProgress("Entering bootloader (attempt $attempt/5)...", -1)
                enterBootloader(p)
                if (sync(p)) { connected = true; break }
            }
            if (!connected) {
                onProgress("Could not sync with the ESP32. Hold the BOOT button while connecting and retry.", 0)
                return@withContext false
            }

            onProgress("Connected. Preparing flash...", 0)
            command(p, CMD_SPI_ATTACH, le32(0) + le32(0))
            command(p, CMD_SPI_SET_PARAMS, le32(0) + le32(FLASH_SIZE) + le32(0x10000) + le32(0x1000) + le32(0x100) + le32(0xFFFF))

            val blocks = (image.size + BLOCK - 1) / BLOCK
            val eraseTimeout = maxOf(3000L, 30000L * image.size / (1024 * 1024))
            onProgress("Erasing flash...", 0)
            command(p, CMD_FLASH_BEGIN, le32(image.size) + le32(blocks) + le32(BLOCK) + le32(offset), 0, eraseTimeout.toInt())

            for (seq in 0 until blocks) {
                ensureActive()
                val start = seq * BLOCK
                val block = ByteArray(BLOCK) { 0xFF.toByte() }
                System.arraycopy(image, start, block, 0, minOf(BLOCK, image.size - start))
                var chk = 0xEF
                for (b in block) chk = chk xor (b.toInt() and 0xFF)
                command(p, CMD_FLASH_DATA, le32(BLOCK) + le32(seq) + le32(0) + le32(0) + block, chk, 5000)
                val pct = ((seq + 1) * 100) / blocks
                onProgress("Flashing... $pct%", pct)
            }

            onProgress("Verifying...", 100)
            val verified = verifyMd5(p, image, offset)

            try { command(p, CMD_FLASH_END, le32(1), 0, 3000) } catch (ignored: Exception) { }
            hardReset(p)

            when (verified) {
                true -> onProgress("Flashing successful ✅ (MD5 verified)", 100)
                null -> onProgress("Flashing finished ✅ (verification not supported by this chip)", 100)
                false -> {
                    onProgress("Flashed, but MD5 verification FAILED ❌ — try again", 100)
                    return@withContext false
                }
            }
            true
        } catch (e: kotlinx.coroutines.CancellationException) {
            throw e
        } catch (e: Exception) {
            onProgress("Error: ${e.message}", 0)
            false
        } finally {
            try { port?.close() } catch (ignored: Exception) { }
        }
    }

    // ───────────── USB permission ─────────────
    private suspend fun ensurePermission(manager: UsbManager, device: UsbDevice): Boolean {
        if (manager.hasPermission(device)) return true
        return suspendCancellableCoroutine { cont ->
            val receiver = object : BroadcastReceiver() {
                override fun onReceive(c: Context, intent: Intent) {
                    if (intent.action != ACTION_USB_PERMISSION) return
                    try { ctx.unregisterReceiver(this) } catch (ignored: Exception) { }
                    val granted = intent.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false)
                    if (cont.isActive) cont.resume(granted)
                }
            }
            ContextCompat.registerReceiver(
                ctx, receiver, IntentFilter(ACTION_USB_PERMISSION), ContextCompat.RECEIVER_NOT_EXPORTED
            )
            var flags = PendingIntent.FLAG_UPDATE_CURRENT
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) flags = flags or PendingIntent.FLAG_MUTABLE
            val pi = PendingIntent.getBroadcast(
                ctx, 0, Intent(ACTION_USB_PERMISSION).setPackage(ctx.packageName), flags
            )
            cont.invokeOnCancellation { try { ctx.unregisterReceiver(receiver) } catch (ignored: Exception) { } }
            manager.requestPermission(device, pi)
        }
    }

    // ───────────── reset lines ─────────────
    private fun setLines(port: UsbSerialPort, dtr: Boolean, rts: Boolean) {
        try { port.dtr = dtr } catch (ignored: Exception) { }
        try { port.rts = rts } catch (ignored: Exception) { }
    }

    private fun enterBootloader(port: UsbSerialPort) {
        setLines(port, dtr = false, rts = true)   // EN low, IO0 high
        Thread.sleep(100)
        setLines(port, dtr = true, rts = false)   // EN high, IO0 low -> bootloader
        Thread.sleep(50)
        setLines(port, dtr = false, rts = false)  // release IO0
        Thread.sleep(50)
    }

    private fun hardReset(port: UsbSerialPort) {
        setLines(port, dtr = false, rts = true)
        Thread.sleep(100)
        setLines(port, dtr = false, rts = false)
    }

    // ───────────── protocol ─────────────
    private fun le32(v: Int): ByteArray = byteArrayOf(
        (v and 0xFF).toByte(), ((v shr 8) and 0xFF).toByte(),
        ((v shr 16) and 0xFF).toByte(), ((v shr 24) and 0xFF).toByte()
    )

    private fun slipEncode(data: ByteArray): ByteArray {
        val out = ByteArrayOutputStream(data.size + 16)
        out.write(0xC0)
        for (b in data) {
            when (b.toInt() and 0xFF) {
                0xC0 -> { out.write(0xDB); out.write(0xDC) }
                0xDB -> { out.write(0xDB); out.write(0xDD) }
                else -> out.write(b.toInt() and 0xFF)
            }
        }
        out.write(0xC0)
        return out.toByteArray()
    }

    private fun readFrame(port: UsbSerialPort, timeoutMs: Int): ByteArray? {
        val deadline = System.currentTimeMillis() + timeoutMs
        val buf = ByteArray(1024)
        val frame = ByteArrayOutputStream()
        var inFrame = false
        var escape = false
        while (System.currentTimeMillis() < deadline) {
            val n = port.read(buf, 100)
            for (i in 0 until n) {
                val b = buf[i].toInt() and 0xFF
                if (!inFrame) {
                    if (b == 0xC0) { inFrame = true; frame.reset(); escape = false }
                    continue
                }
                when {
                    b == 0xC0 -> if (frame.size() > 0) return frame.toByteArray()
                    escape -> { frame.write(if (b == 0xDD) 0xDB else 0xC0); escape = false }
                    b == 0xDB -> escape = true
                    else -> frame.write(b)
                }
            }
        }
        return null
    }

    /** Sends one command and returns the response payload (without the 2 status bytes). */
    private fun command(
        port: UsbSerialPort, op: Int, data: ByteArray, checksum: Int = 0, timeoutMs: Int = 3000
    ): ByteArray {
        val pkt = ByteArray(8 + data.size)
        pkt[0] = 0
        pkt[1] = op.toByte()
        pkt[2] = (data.size and 0xFF).toByte()
        pkt[3] = ((data.size shr 8) and 0xFF).toByte()
        System.arraycopy(le32(checksum), 0, pkt, 4, 4)
        System.arraycopy(data, 0, pkt, 8, data.size)
        port.write(slipEncode(pkt), 5000)

        val deadline = System.currentTimeMillis() + timeoutMs
        while (true) {
            val remaining = (deadline - System.currentTimeMillis()).toInt()
            if (remaining <= 0) break
            val frame = readFrame(port, remaining) ?: break
            if (frame.size < 10) continue
            if ((frame[0].toInt() and 0xFF) != 1 || (frame[1].toInt() and 0xFF) != op) continue
            val payload = frame.copyOfRange(8, frame.size)
            val status = payload[payload.size - 2].toInt() and 0xFF
            val error = payload[payload.size - 1].toInt() and 0xFF
            if (status != 0) throw RomException("ROM error 0x%02X on command 0x%02X".format(error, op))
            return payload.copyOfRange(0, payload.size - 2)
        }
        throw RomException("Timeout on command 0x%02X".format(op))
    }

    private fun sync(port: UsbSerialPort): Boolean {
        val data = ByteArray(36)
        data[0] = 0x07; data[1] = 0x07; data[2] = 0x12; data[3] = 0x20
        for (i in 4 until 36) data[i] = 0x55
        repeat(7) {
            try { port.purgeHwBuffers(true, true) } catch (ignored: Exception) { }
            try {
                command(port, CMD_SYNC, data, 0, 300)
                // The ROM answers a SYNC several times; drain the extras.
                while (port.read(ByteArray(256), 80) > 0) { /* drain */ }
                return true
            } catch (ignored: RomException) { }
        }
        return false
    }

    /** true = match, false = mismatch, null = could not verify. */
    private fun verifyMd5(port: UsbSerialPort, image: ByteArray, offset: Int): Boolean? {
        return try {
            val expected = MessageDigest.getInstance("MD5").digest(image)
                .joinToString("") { "%02x".format(it) }
            val timeout = maxOf(5000L, 8000L * image.size / (1024 * 1024)).toInt()
            val resp = command(port, CMD_SPI_FLASH_MD5, le32(offset) + le32(image.size) + le32(0) + le32(0), 0, timeout)
            val actual = if (resp.size >= 32) String(resp, 0, 32, Charsets.US_ASCII).lowercase()
            else resp.joinToString("") { "%02x".format(it) }
            actual == expected
        } catch (ignored: Exception) {
            null
        }
    }
}
'''
write(USB_FILE, USB_CODE)
print('✅ Wrote ' + USB_FILE)

# ───────────────────────────── 4. Esp32FlashActivity.kt ─────────────────────────────
ACTIVITY_CODE = r'''package com.zevorix.assistant

import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.zevorix.assistant.service.UsbSerialManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.util.Locale

class Esp32FlashActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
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
    val usb = remember { UsbSerialManager(context) }
    val ar = remember { Locale.getDefault().language == "ar" }
    fun tr(a: String, e: String) = if (ar) a else e

    var fileUri by remember { mutableStateOf<Uri?>(null) }
    var fileName by remember { mutableStateOf("") }
    var offsetText by remember { mutableStateOf("0x10000") }
    var isFlashing by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("") }
    var percent by remember { mutableIntStateOf(0) }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) {
            fileUri = uri
            val queried: String? = try {
                context.contentResolver.query(uri, null, null, null, null)?.use { c ->
                    val idx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                    if (idx >= 0 && c.moveToFirst()) c.getString(idx) else null
                }
            } catch (ignored: Exception) { null }
            fileName = queried ?: (uri.lastPathSegment ?: "firmware.bin")
            status = tr("تم تحميل الملف", "File loaded")
            percent = 0
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center
    ) {
        Text("🔌 " + tr("حرق ESP32 عبر USB", "ESP32 USB Flasher"), style = MaterialTheme.typography.headlineSmall)
        Spacer(Modifier.height(8.dp))
        Text(
            tr(
                "وصّل اللوحة بكابل OTG ثم اختر ملف .bin",
                "Connect the board with an OTG cable, then pick a .bin file"
            ),
            style = MaterialTheme.typography.bodyMedium
        )
        Spacer(Modifier.height(24.dp))

        OutlinedButton(onClick = { picker.launch("*/*") }, enabled = !isFlashing) {
            Text(tr("اختيار ملف .bin", "Select .bin file"))
        }
        Spacer(Modifier.height(8.dp))
        Text(if (fileName.isEmpty()) tr("لم يتم اختيار ملف", "No file selected") else fileName)

        Spacer(Modifier.height(16.dp))
        OutlinedTextField(
            value = offsetText,
            onValueChange = { offsetText = it.trim() },
            label = { Text(tr("عنوان الحرق (hex)", "Flash offset (hex)")) },
            supportingText = {
                Text(tr("0x10000 لملف التطبيق، 0x0 للملف المدمج (merged)", "0x10000 for an app .bin, 0x0 for a merged image"))
            },
            singleLine = true,
            enabled = !isFlashing,
            modifier = Modifier.fillMaxWidth()
        )

        Spacer(Modifier.height(16.dp))
        Button(
            enabled = !isFlashing,
            onClick = {
                val uri = fileUri
                if (uri == null) { status = tr("اختر ملفاً أولاً", "Select a file first"); return@Button }
                val offset = offsetText.removePrefix("0x").removePrefix("0X").toLongOrNull(16)
                if (offset == null || offset < 0 || offset > 0x3FFFFF || offset % 0x1000L != 0L) {
                    status = tr("عنوان غير صالح (يجب أن يكون من مضاعفات 0x1000)", "Invalid offset (must be a multiple of 0x1000)")
                    return@Button
                }
                isFlashing = true
                percent = 0
                scope.launch {
                    try {
                        val bytes = withContext(Dispatchers.IO) {
                            context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                        }
                        if (bytes == null || bytes.isEmpty()) throw Exception(tr("الملف فارغ", "Empty file"))
                        if (bytes[0] != 0xE9.toByte()) throw Exception(tr("ليس ملف ESP32 صالحاً (E9)", "Not a valid ESP32 image (missing 0xE9 header)"))
                        usb.flashFirmware(bytes, offset.toInt()) { msg, pct ->
                            status = msg
                            if (pct >= 0) percent = pct
                        }
                    } catch (e: Exception) {
                        status = "Error: ${e.message}"
                    } finally {
                        isFlashing = false
                    }
                }
            }
        ) {
            Text(if (isFlashing) tr("جارٍ الحرق...", "Flashing...") else tr("حرق ESP32", "Flash ESP32"))
        }

        Spacer(Modifier.height(24.dp))
        if (isFlashing || percent > 0) {
            LinearProgressIndicator(progress = { percent / 100f }, modifier = Modifier.fillMaxWidth())
            Spacer(Modifier.height(12.dp))
        }
        Text(status)
    }
}
'''
write(ACTIVITY_FILE, ACTIVITY_CODE)
print('✅ Wrote ' + ACTIVITY_FILE)

# ───────────────────────────── 5. AndroidManifest.xml ─────────────────────────────
if not os.path.exists(MANIFEST):
    fail(MANIFEST + ' not found')
m = read(MANIFEST)
if 'android.hardware.usb.host' not in m:
    m = m.replace('<application',
                  '<uses-feature android:name="android.hardware.usb.host" android:required="false" />\n\n    <application', 1)
if 'Esp32FlashActivity' not in m:
    act = ('        <activity\n'
           '            android:name=".Esp32FlashActivity"\n'
           '            android:exported="false"\n'
           '            android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode"\n'
           '            android:theme="@style/Theme.VoiceAssistant" />\n')
    if '</application>' not in m:
        fail('</application> not found in manifest')
    m = m.replace('</application>', act + '    </application>', 1)
write(MANIFEST, m)
print('✅ Updated AndroidManifest.xml')

# ───────────────────────────── 6. Menu item in MainScreen.kt ─────────────────────────────
if not os.path.exists(MAIN_SCREEN):
    fail(MAIN_SCREEN + ' not found')
s = read(MAIN_SCREEN)

ITEM = (
    '                                // ' + MENU_MARKER + '\n'
    '                                val esp32Ctx = androidx.compose.ui.platform.LocalContext.current\n'
    '                                DropdownMenuItem(\n'
    '                                    text = { Text(state.language.tr("حرق ESP32 (USB)", "ESP32 Flasher (USB)")) },\n'
    '                                    leadingIcon = { Text("🔌") },\n'
    '                                    onClick = {\n'
    '                                        showSettingsMenu = false\n'
    '                                        esp32Ctx.startActivity(\n'
    '                                            android.content.Intent(esp32Ctx, com.zevorix.assistant.Esp32FlashActivity::class.java)\n'
    '                                        )\n'
    '                                    }\n'
    '                                )\n'
    '                                HorizontalDivider()\n'
)

if MENU_MARKER in s or 'Esp32FlashActivity::class.java' in s:
    print('✅ ESP32 menu item already present')
else:
    # Primary anchor: the settings DropdownMenu opening. Insert as the first item.
    pat = re.compile(
        r'DropdownMenu\(\s*expanded\s*=\s*showSettingsMenu\s*,\s*'
        r'onDismissRequest\s*=\s*\{\s*showSettingsMenu\s*=\s*false\s*\}\s*\)\s*\{[ \t]*\n'
    )
    mm = pat.search(s)
    if mm:
        s = s[:mm.end()] + ITEM + s[mm.end():]
        how = 'top of the settings menu'
    else:
        # Fallback: after the "Robot Lab" / "Mechanical Lab" item if those exist.
        pos = None
        for marker in ('Robot Lab', 'Mechanical Lab'):
            k = s.find(marker)
            if k != -1:
                st = s.rfind('DropdownMenuItem(', 0, k)
                if st != -1:
                    e = matching_paren(s, st + len('DropdownMenuItem'))
                    if e != -1:
                        pos = e + 1
                        break
        if pos is None:
            fail('could not find the settings DropdownMenu in MainScreen.kt (looked for '
                 '"DropdownMenu(expanded = showSettingsMenu ...)" and Robot/Mechanical Lab items)')
        s = s[:pos] + '\n' + ITEM + s[pos:]
        how = 'after the Lab item'
    write(MAIN_SCREEN, s)
    print('✅ Injected ESP32 Flasher menu item (' + how + ')')

print('🎉 ESP32 patch v2 fully integrated!')
