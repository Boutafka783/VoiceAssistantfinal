package com.zevorix.assistant.service

import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.hardware.usb.UsbDevice
import android.hardware.usb.UsbManager
import android.os.Build
import android.util.Log
import androidx.core.content.ContextCompat
import com.hoho.android.usbserial.driver.UsbSerialPort
import com.hoho.android.usbserial.driver.UsbSerialProber
import java.util.concurrent.atomic.AtomicBoolean
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.delay
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull

/** Outcome of a flash attempt, with a ready message in both languages (shown as a Toast). */
enum class UsbFlashResult(val ar: String, val en: String) {
    OK(
        "أُرسل الكود إلى ESP32 (مؤقتاً كنص؛ التحويل إلى ملف .bin قادم).",
        "The code was sent to the ESP32 (as plain text for now; .bin conversion is coming)."
    ),
    NO_DEVICE(
        "لم أجد ESP32. وصّله بكابل USB OTG ثم اضغط الزر مرة أخرى.",
        "No ESP32 found. Connect it with a USB OTG cable and tap the button again."
    ),
    PERMISSION_DENIED(
        "لم يُمنح إذن USB.",
        "USB permission was not granted."
    ),
    OPEN_FAILED(
        "تعذّر فتح المنفذ التسلسلي. جرّب إعادة توصيل الكابل.",
        "Couldn't open the serial port. Try reconnecting the cable."
    ),
    RESET_FAILED(
        "تعذّر وضع ESP32 في وضع الاستقبال (Bootloader).",
        "Couldn't put the ESP32 into bootloader mode."
    ),
    SEND_FAILED(
        "فشل إرسال البيانات إلى ESP32.",
        "Sending data to the ESP32 failed."
    ),
    BUSY(
        "عملية حرق أخرى قيد التنفيذ.",
        "Another flash is already running."
    )
}

/**
 * USB serial link to an ESP32 over a USB OTG cable (library: usb-serial-for-android).
 * Every public function catches its own errors: with no ESP32 attached nothing crashes, the caller just gets a result.
 */
object UsbSerialManager {
    const val BAUD_RATE = 115200

    private const val TAG = "UsbSerialManager"
    private const val ACTION_USB_PERMISSION = "com.zevorix.assistant.USB_PERMISSION"
    private const val PERMISSION_TIMEOUT_MS = 30_000L
    private const val WRITE_TIMEOUT_MS = 2_000
    private const val CHUNK_SIZE = 1024

    private val lock = Mutex()
    private val busy = AtomicBoolean(false)

    @Volatile
    private var port: UsbSerialPort? = null

    /** True when the code block is C++ / Arduino (the only languages that get the "Flash to ESP32" button). */
    fun canFlash(language: String, fileName: String?): Boolean {
        val lang = language.trim().lowercase()
        val ext = fileName?.substringAfterLast('.', "")?.lowercase().orEmpty()
        return lang == "cpp" || lang == "c++" || lang == "ino" || lang == "arduino" || ext == "ino" || ext == "cpp"
    }

    /** The first supported USB serial device that is plugged in (null = nothing connected). */
    fun findDevice(context: Context): UsbDevice? = try {
        val usb = context.applicationContext.getSystemService(Context.USB_SERVICE) as? UsbManager
        if (usb == null) null else UsbSerialProber.getDefaultProber().findAllDrivers(usb).firstOrNull()?.device
    } catch (e: Exception) {
        Log.w(TAG, "findDevice failed", e)
        null
    }

    val isConnected: Boolean get() = port != null

    /** Asks the user for USB permission (if needed). Returns false when refused or when the dialog was ignored for 30 s. */
    private suspend fun ensurePermission(app: Context, usb: UsbManager, device: UsbDevice): Boolean {
        if (usb.hasPermission(device)) return true
        val answer = CompletableDeferred<Boolean>()
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(c: Context?, intent: Intent?) {
                val i = intent ?: return
                if (i.action != ACTION_USB_PERMISSION) return
                answer.complete(i.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false))
            }
        }
        ContextCompat.registerReceiver(
            app, receiver, IntentFilter(ACTION_USB_PERMISSION), ContextCompat.RECEIVER_NOT_EXPORTED
        )
        try {
            // The system fills in the result, so the PendingIntent must be mutable; setPackage keeps it explicit (Android 14+).
            val flags = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) PendingIntent.FLAG_MUTABLE else 0
            val pending = PendingIntent.getBroadcast(
                app, 0, Intent(ACTION_USB_PERMISSION).setPackage(app.packageName), flags
            )
            usb.requestPermission(device, pending)
            return withTimeoutOrNull(PERMISSION_TIMEOUT_MS) { answer.await() } ?: false
        } finally {
            runCatching { app.unregisterReceiver(receiver) }
        }
    }

    /** Finds the board, asks for permission, opens the serial port at 115200 8N1. */
    suspend fun connect(context: Context): UsbFlashResult {
        val app = context.applicationContext
        return try {
            val usb = app.getSystemService(Context.USB_SERVICE) as? UsbManager
                ?: return UsbFlashResult.NO_DEVICE
            val driver = UsbSerialProber.getDefaultProber().findAllDrivers(usb).firstOrNull()
                ?: return UsbFlashResult.NO_DEVICE
            if (!ensurePermission(app, usb, driver.device)) return UsbFlashResult.PERMISSION_DENIED
            lock.withLock {
                closeLocked()
                withContext(Dispatchers.IO) {
                    val connection = usb.openDevice(driver.device)
                        ?: return@withContext UsbFlashResult.PERMISSION_DENIED
                    val serial = driver.ports.firstOrNull()
                    if (serial == null) {
                        runCatching { connection.close() }
                        return@withContext UsbFlashResult.OPEN_FAILED
                    }
                    try {
                        serial.open(connection)
                        serial.setParameters(BAUD_RATE, 8, UsbSerialPort.STOPBITS_1, UsbSerialPort.PARITY_NONE)
                        port = serial
                        UsbFlashResult.OK
                    } catch (e: Exception) {
                        Log.w(TAG, "open failed", e)
                        runCatching { serial.close() }
                        runCatching { connection.close() }
                        UsbFlashResult.OPEN_FAILED
                    }
                }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            Log.w(TAG, "connect failed", e)
            UsbFlashResult.OPEN_FAILED
        }
    }

    /**
     * Classic esptool reset into the ROM bootloader using the DTR / RTS lines:
     * DTR -> GPIO0, RTS -> EN (reset). Needs a board whose USB chip wires DTR/RTS (CP210x, CH340, most dev boards).
     */
    suspend fun resetToBootloader(): Boolean = lock.withLock {
        val serial = port ?: return@withLock false
        withContext(Dispatchers.IO) {
            try {
                serial.setDTR(false)   // GPIO0 high
                serial.setRTS(true)    // EN low: chip held in reset
                delay(100)
                serial.setDTR(true)    // GPIO0 low
                serial.setRTS(false)   // EN high: chip boots with GPIO0 low = download mode
                delay(100)
                serial.setDTR(false)   // release GPIO0
                true
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w(TAG, "reset failed", e)
                false
            }
        }
    }

    /** Writes raw bytes to the open port (in small chunks). */
    suspend fun sendBinaryData(bytes: ByteArray): Boolean = lock.withLock {
        val serial = port ?: return@withLock false
        withContext(Dispatchers.IO) {
            try {
                var offset = 0
                while (offset < bytes.size) {
                    val end = minOf(offset + CHUNK_SIZE, bytes.size)
                    serial.write(bytes.copyOfRange(offset, end), WRITE_TIMEOUT_MS)
                    offset = end
                }
                true
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w(TAG, "write failed", e)
                false
            }
        }
    }

    /** Temporary: sends the source code as UTF-8 text (real flashing needs a compiled .bin, coming later). */
    suspend fun sendText(text: String): Boolean = sendBinaryData(text.toByteArray(Charsets.UTF_8))

    suspend fun close() = lock.withLock { closeLocked() }

    private fun closeLocked() {
        runCatching { port?.close() }
        port = null
    }

    /** The whole button flow: connect -> reset to bootloader -> send. Never throws. */
    suspend fun flashSource(context: Context, source: String): UsbFlashResult {
        if (!busy.compareAndSet(false, true)) return UsbFlashResult.BUSY
        try {
            val connected = connect(context)
            if (connected != UsbFlashResult.OK) return connected
            if (!resetToBootloader()) return UsbFlashResult.RESET_FAILED
            if (!sendText(source)) return UsbFlashResult.SEND_FAILED
            return UsbFlashResult.OK
        } finally {
            withContext(NonCancellable) { close() }
            busy.set(false)
        }
    }
}
