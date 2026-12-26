# live_bubble_patch.py — زر عائم للمحادثة المباشرة + رؤية الشاشة بموافقة المستخدم (بدون أي تحكم فيها).
# يُشغَّل آخر خطوة قبل Gradle (بعد live_gemini_patch.py وبعد Google Play compliance).
import glob

PKG = "app/src/main/java/com/zevorix/assistant"
ENGINE = PKG + "/speech/LiveVoiceEngine.kt"
SESSION = PKG + "/speech/GeminiLiveSession.kt"
SERVICE = PKG + "/service/LiveBackgroundService.kt"
SCREEN = PKG + "/ui/components/LiveVoiceScreen.kt"
BUBBLE = PKG + "/service/ZvLiveBubble.kt"
CONSENT = PKG + "/service/ZvScreenConsentActivity.kt"
MANIFEST = "app/src/main/AndroidManifest.xml"
MARK = "ZV-LIVE-BUBBLE V1"

CONSENT_KT = r'''package com.zevorix.assistant.service

import android.app.Activity
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.os.Bundle
import androidx.core.content.ContextCompat

/** Shows Android's own "share your screen?" dialog, hands the answer to the live service and closes. */
class ZvScreenConsentActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (savedInstanceState != null) return
        val manager = getSystemService(MediaProjectionManager::class.java)
        try {
            startActivityForResult(manager.createScreenCaptureIntent(), 1)
        } catch (e: Exception) {
            finish()
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode == RESULT_OK && data != null && LiveBackground.isOn()) {
            ContextCompat.startForegroundService(this, Intent(this, LiveBackgroundService::class.java)
                .setAction(LiveBackgroundService.ACTION_SCREEN)
                .putExtra("code", resultCode)
                .putExtra("data", data))
        }
        finish()
    }
}
'''

BUBBLE_KT = r'''package com.zevorix.assistant.service

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import com.zevorix.assistant.speech.LiveStatus
import com.zevorix.assistant.speech.LiveVoiceEngine
import java.io.ByteArrayOutputStream
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min

/** The small side button of a background live conversation: open the app, share the screen, end. */
class ZvLiveBubble(private val context: Context, private val engine: LiveVoiceEngine, private val onEnd: () -> Unit) {

    private val wm = context.getSystemService(WindowManager::class.java)
    private val main = Handler(Looper.getMainLooper())
    private val density = context.resources.displayMetrics.density
    private var root: LinearLayout? = null
    private lateinit var dot: TextView
    private lateinit var menu: LinearLayout
    private lateinit var screenItem: TextView
    private lateinit var params: WindowManager.LayoutParams
    private var screen: ScreenShare? = null

    private fun dp(v: Int) = (v * density).toInt()

    private fun t(ar: String, en: String) =
        if (context.resources.configuration.locales[0].language == "ar") ar else en

    fun show() {
        if (root != null || !Settings.canDrawOverlays(context)) return
        val box = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL; gravity = Gravity.END }
        dot = TextView(context).apply { gravity = Gravity.CENTER; textSize = 22f; text = "🎙️" }
        menu = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL; visibility = View.GONE }
        item(t("فتح التطبيق", "Open app")) { openApp() }
        screenItem = item("") { toggleScreen() }
        item(t("إنهاء المحادثة", "End conversation")) { onEnd() }
        box.addView(dot, LinearLayout.LayoutParams(dp(54), dp(54)))
        box.addView(menu)
        params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT,
            if (Build.VERSION.SDK_INT >= 26) WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
            else @Suppress("DEPRECATION") WindowManager.LayoutParams.TYPE_PHONE,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT
        ).apply { gravity = Gravity.TOP or Gravity.END; x = dp(6); y = dp(180) }
        dragAndTap(dot)
        try {
            wm.addView(box, params)
            root = box
            refresh.run()
        } catch (_: Exception) { }
    }

    fun hide() {
        main.removeCallbacksAndMessages(null)
        stopScreen()
        root?.let { try { wm.removeView(it) } catch (_: Exception) { } }
        root = null
    }

    private fun item(label: String, action: () -> Unit): TextView {
        val v = TextView(context).apply {
            text = label
            textSize = 14f
            setTextColor(Color.WHITE)
            setPadding(dp(14), dp(10), dp(14), dp(10))
            background = GradientDrawable().apply { setColor(Color.parseColor("#EE1B1A3D")); cornerRadius = dp(14).toFloat() }
            setOnClickListener { menu.visibility = View.GONE; action() }
        }
        menu.addView(v, LinearLayout.LayoutParams(dp(170), LinearLayout.LayoutParams.WRAP_CONTENT).apply { topMargin = dp(4) })
        return v
    }

    @Suppress("ClickableViewAccessibility")
    private fun dragAndTap(view: View) {
        var downX = 0f
        var downY = 0f
        var startX = 0
        var startY = 0
        var moved = false
        view.setOnTouchListener { _, e ->
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    downX = e.rawX; downY = e.rawY; startX = params.x; startY = params.y; moved = false
                }
                MotionEvent.ACTION_MOVE -> {
                    val dx = e.rawX - downX
                    val dy = e.rawY - downY
                    if (abs(dx) > dp(8) || abs(dy) > dp(8)) moved = true
                    if (moved) {
                        params.x = startX - dx.toInt() // gravity END: x grows towards the left
                        params.y = startY + dy.toInt()
                        root?.let { wm.updateViewLayout(it, params) }
                    }
                }
                MotionEvent.ACTION_UP -> if (!moved) {
                    menu.visibility = if (menu.visibility == View.VISIBLE) View.GONE else View.VISIBLE
                }
            }
            true
        }
    }

    /** Colour = state; the eye means the screen is being shared. */
    private val refresh: Runnable = object : Runnable {
        override fun run() {
            val color = when (engine.state.value.status) {
                LiveStatus.LISTENING -> "#42A5F5"
                LiveStatus.SPEAKING -> "#66BB6A"
                LiveStatus.THINKING -> "#FFB74D"
                LiveStatus.IDLE -> "#9575CD"
            }
            dot.text = if (screen != null) "👁" else "🎙️"
            dot.background = GradientDrawable().apply {
                shape = GradientDrawable.OVAL
                setColor(Color.parseColor(color))
                if (screen != null) setStroke(dp(3), Color.RED)
            }
            screenItem.text = if (screen != null) t("إيقاف رؤية الشاشة", "Stop seeing my screen")
                else t("👁 انظر إلى شاشتي", "👁 See my screen")
            main.postDelayed(this, 400L)
        }
    }

    private fun openApp() {
        context.packageManager.getLaunchIntentForPackage(context.packageName)
            ?.let { context.startActivity(it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
    }

    private fun toggleScreen() {
        if (screen != null) {
            stopScreen()
            return
        }
        if (!engine.isInstant()) {
            Toast.makeText(context, t("رؤية الشاشة تحتاج المحادثة الفورية.", "Screen view needs the instant conversation."),
                Toast.LENGTH_LONG).show()
            return
        }
        context.startActivity(Intent(context, ZvScreenConsentActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    /** Called by the service after the user accepted Android's dialog and the service type was raised. */
    fun startScreen(code: Int, data: Intent) {
        stopScreen()
        screen = try {
            ScreenShare(code, data)
        } catch (e: Exception) {
            Toast.makeText(context, t("تعذرت رؤية الشاشة.", "Couldn't see the screen."), Toast.LENGTH_LONG).show()
            null
        }
    }

    private fun stopScreen() {
        screen?.stop()
        screen = null
    }

    /** Sends at most one small JPEG per second, and only when the picture changed (or every 6 s). */
    private inner class ScreenShare(code: Int, data: Intent) {
        private var projection: MediaProjection? = null
        private var display: VirtualDisplay? = null
        private var reader: ImageReader? = null
        private var latest: Bitmap? = null
        private var lastHash = 0
        private var lastSent = 0L
        private var stopped = false

        private val tick: Runnable = object : Runnable {
            override fun run() {
                if (stopped) return
                try { grabAndSend() } catch (_: Exception) { }
                main.postDelayed(this, 1000L)
            }
        }

        init {
            val mp = context.getSystemService(MediaProjectionManager::class.java).getMediaProjection(code, data)!!
            projection = mp
            mp.registerCallback(object : MediaProjection.Callback() {
                override fun onStop() {
                    main.post { if (screen === this@ScreenShare) stopScreen() }
                }
            }, main)
            val m = context.resources.displayMetrics
            val scale = min(1f, 1024f / max(m.widthPixels, m.heightPixels))
            val w = max(2, (m.widthPixels * scale).toInt() / 2 * 2)
            val h = max(2, (m.heightPixels * scale).toInt() / 2 * 2)
            val r = ImageReader.newInstance(w, h, PixelFormat.RGBA_8888, 2)
            reader = r
            display = mp.createVirtualDisplay("zv-live-screen", w, h, m.densityDpi,
                DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, r.surface, null, main)
            main.postDelayed(tick, 500L)
        }

        private fun grabAndSend() {
            // A still screen produces no new frame: the last one is kept and re-sent now and then.
            reader?.acquireLatestImage()?.use { image ->
                val plane = image.planes[0]
                val padded = plane.rowStride / plane.pixelStride
                val full = Bitmap.createBitmap(padded, image.height, Bitmap.Config.ARGB_8888)
                full.copyPixelsFromBuffer(plane.buffer)
                latest = Bitmap.createBitmap(full, 0, 0, image.width, image.height)
            }
            val bitmap = latest ?: return
            var quality = 55
            var bytes: ByteArray
            do {
                val out = ByteArrayOutputStream()
                bitmap.compress(Bitmap.CompressFormat.JPEG, quality, out)
                bytes = out.toByteArray()
                quality -= 15
            } while (bytes.size > 150_000 && quality >= 10)
            val hash = bytes.contentHashCode()
            val now = android.os.SystemClock.elapsedRealtime()
            if (bytes.size > 150_000 || (hash == lastHash && now - lastSent < 6000L)) return
            lastHash = hash
            lastSent = now
            engine.sendScreenFrame(bytes)
        }

        fun stop() {
            if (stopped) return
            stopped = true
            main.removeCallbacks(tick)
            try { display?.release() } catch (_: Exception) { }
            try { reader?.close() } catch (_: Exception) { }
            try { projection?.stop() } catch (_: Exception) { }
        }
    }
}
'''

files = {}


def load(path):
    if path not in files:
        with open(path, encoding="utf-8") as f:
            files[path] = f.read()
    return files[path]


def swap(path, old, new):
    s = load(path)
    if s.count(old) != 1:
        raise RuntimeError("%s: %s: anchor found %d times: %r" % (MARK, path, s.count(old), old.strip()[:70]))
    files[path] = s.replace(old, new)


def main():
    if MARK in load(ENGINE):
        print(">> %s already applied" % MARK)
        return

    swap(ENGINE, "    /** The round microphone button. */\n",
         "    // " + MARK + "\n"
         "    fun isInstant(): Boolean = live != null\n\n"
         "    fun sendScreenFrame(jpeg: ByteArray) { live?.sendImage(jpeg) }\n\n"
         "    /** The round microphone button. */\n")

    swap(SESSION, "    /** The microphone button while the assistant talks",
         '''    /** One picture of the shared screen; skipped on a slow network. */
    fun sendImage(jpeg: ByteArray) {
        val ws = socket ?: return
        if (!ready || ws.queueSize() > 64 * 1024) return
        ws.send(JSONObject().put("type", "image")
            .put("data", android.util.Base64.encodeToString(jpeg, android.util.Base64.NO_WRAP)).toString())
    }

    /** The microphone button while the assistant talks''')

    swap(SERVICE, '        const val ACTION_STOP = "com.zevorix.assistant.LIVE_BACKGROUND_STOP"\n',
         '        const val ACTION_STOP = "com.zevorix.assistant.LIVE_BACKGROUND_STOP"\n'
         '        const val ACTION_SCREEN = "com.zevorix.assistant.LIVE_BACKGROUND_SCREEN"\n')
    swap(SERVICE, "    private var engine: LiveVoiceEngine? = null\n",
         "    private var engine: LiveVoiceEngine? = null\n"
         "    private var bubble: ZvLiveBubble? = null\n")
    swap(SERVICE, "        if (!WakeWordService.hasMicPermission(this)) {\n",
         '''        if (intent != null && intent.action == ACTION_SCREEN) {
            @Suppress("DEPRECATION")
            val data = intent.getParcelableExtra<Intent>("data")
            if (engine == null) {
                stopSelf()
            } else if (data != null) {
                try {
                    // Android requires the mediaProjection service type before the projection is created.
                    val types = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                        ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE or ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION
                    } else 0
                    ServiceCompat.startForeground(this, NOTIFICATION_ID, buildNotification(), types)
                    bubble?.startScreen(intent.getIntExtra("code", 0), data)
                } catch (_: Exception) { }
            }
            return START_NOT_STICKY
        }
        if (!WakeWordService.hasMicPermission(this)) {
''')
    swap(SERVICE, "        LiveBackground.attach(e)\n",
         "        LiveBackground.attach(e)\n"
         "        bubble = ZvLiveBubble(this, e) { stopSelf() }.also { it.show() }\n")
    swap(SERVICE, "        handler.removeCallbacksAndMessages(null)\n        val e = engine\n",
         "        handler.removeCallbacksAndMessages(null)\n        bubble?.hide()\n        bubble = null\n        val e = engine\n")

    # الزر: يطلب إذن الظهور فوق التطبيقات، ثم يبدأ ويصغّر التطبيق إلى الزر العائم
    swap(SCREEN, "onClick = { if (bgOn) LiveBackground.stop(context) else LiveBackground.start(context) }",
         '''onClick = {
                            if (bgOn) {
                                LiveBackground.stop(context)
                            } else if (!android.provider.Settings.canDrawOverlays(context)) {
                                context.startActivity(android.content.Intent(
                                    android.provider.Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                                    android.net.Uri.parse("package:" + context.packageName)
                                ).addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK))
                            } else if (LiveBackground.start(context)) {
                                onEnd()
                                var c: android.content.Context? = context
                                while (c is android.content.ContextWrapper && c !is android.app.Activity) c = c.baseContext
                                (c as? android.app.Activity)?.moveTaskToBack(true)
                            }
                        }''')
    swap(SCREEN, '"🔒 يعمل بالخلفية", "🔒 Keep running in background"', '"🔘 زر عائم", "🔘 Floating button"')

    swap(MANIFEST, 'android:name=".service.LiveBackgroundService" android:exported="false" android:foregroundServiceType="microphone"',
         'android:name=".service.LiveBackgroundService" android:exported="false" android:foregroundServiceType="microphone|mediaProjection"')
    swap(MANIFEST, "</application>",
         '    <activity android:name=".service.ZvScreenConsentActivity" android:exported="false"\n'
         '        android:excludeFromRecents="true" android:taskAffinity=""\n'
         '        android:theme="@android:style/Theme.Translucent.NoTitleBar" />\n    </application>')
    for perm in ("SYSTEM_ALERT_WINDOW", "FOREGROUND_SERVICE_MEDIA_PROJECTION"):
        full = 'android:name="android.permission.%s"' % perm
        m = load(MANIFEST)
        # سطر فعّال بلا tools:node="remove"
        if not any(full in line and "remove" not in line for line in m.splitlines()):
            if full in m:
                raise RuntimeError("%s: %s is marked for removal in the manifest" % (MARK, perm))
            swap(MANIFEST, "<application", '<uses-permission %s />\n\n    <application' % full)

    files[BUBBLE] = BUBBLE_KT
    files[CONSENT] = CONSENT_KT
    for path, text in files.items():   # لا نكتب شيئاً إلا بعد نجاح كل المطابقات
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print(">> %s applied: floating button + screen view with consent" % MARK)


main()
