# agent_vision_patch.py: screenshot with every agent step + tap_point. Run AFTER chat_bubble_patch.py.
import re
import sys

MARK = "ZV-AGENT-VISION V1"
P = "app/src/main/java/com/zevorix/assistant/"
CONTROL = P + "service/ZvControlService.kt"
API = P + "data/AgentService.kt"
RUNNER = P + "data/AgentRunner.kt"
CONFIG = "app/src/main/res/xml/zv_control_config.xml"
SVC = "com.zevorix.assistant.service.ZvControlService"
files = {p: open(p, encoding="utf-8").read() for p in (CONTROL, API, RUNNER, CONFIG)}
if MARK in files[CONTROL]:
    sys.exit(0)


def insert(path, pattern, text, after=False):
    s = files[path]
    found = list(re.finditer(pattern, s, re.M))
    if len(found) != 1:
        sys.exit("%s: %s: %r found %d times" % (MARK, path, pattern, len(found)))
    i = found[0].end() if after else found[0].start()
    files[path] = s[:i] + text + s[i:]


insert(CONTROL, r"^        var stopRequested = false\n", f"""        // {MARK}
        @Volatile var lastShot: String? = null
""", after=True)

insert(CONTROL, r"^    fun run\(name: String", """    private var shotPackage = ""

    private fun hasPassword(n: AccessibilityNodeInfo): Boolean = (n.isVisibleToUser && n.isPassword) ||
        (0 until n.childCount).any { i -> n.getChild(i)?.let { hasPassword(it) } == true }

    /** A small JPEG of the screen (base64), or null: old Android, blocked app or a password field. */
    fun screenshot(done: (String?) -> Unit) {
        lastShot = null
        shotPackage = ""
        val root = rootInActiveWindow
        val pkg = root?.packageName?.toString()
        if (root == null || pkg == null || isBlocked(pkg) || hasPassword(root)) return done(null)
        if (android.os.Build.VERSION.SDK_INT < 30) {
            return ZvShotService.capture { data ->
                if (data != null) shotPackage = pkg
                done(data)
            }
        }
        takeScreenshot(android.view.Display.DEFAULT_DISPLAY, mainExecutor, object : TakeScreenshotCallback {
            override fun onSuccess(result: ScreenshotResult) {
                val full = android.graphics.Bitmap.wrapHardwareBuffer(result.hardwareBuffer, result.colorSpace)
                    ?.copy(android.graphics.Bitmap.Config.ARGB_8888, false)
                result.hardwareBuffer.close()
                if (full == null) return done(null)
                val scale = minOf(1f, 1280f / maxOf(full.width, full.height))
                val small = android.graphics.Bitmap.createScaledBitmap(
                    full, (full.width * scale).toInt(), (full.height * scale).toInt(), true)
                val out = java.io.ByteArrayOutputStream()
                small.compress(android.graphics.Bitmap.CompressFormat.JPEG, 60, out)
                shotPackage = pkg
                done(android.util.Base64.encodeToString(out.toByteArray(), android.util.Base64.NO_WRAP))
            }

            override fun onFailure(errorCode: Int) = done(null)
        })
    }

    /** x and y are 0..1000 across the last screenshot. A red circle shows the target while the user decides. */
    private fun tapPoint(x: Int, y: Int, label: String, done: (String) -> Unit) {
        if (x !in 0..1000 || y !in 0..1000) return done("x and y must be from 0 to 1000.")
        fun samePlace() = shotPackage.isNotEmpty() && rootInActiveWindow?.packageName?.toString() == shotPackage
        if (!samePlace()) return done("The screen changed or can't be seen. Call read_screen again.")
        val size = android.graphics.Point()
        @Suppress("DEPRECATION")
        getSystemService(WindowManager::class.java).defaultDisplay.getRealSize(size)
        val px = x / 1000f * (size.x - 1)
        val py = y / 1000f * (size.y - 1)
        val marker = View(this).apply {
            background = android.graphics.drawable.GradientDrawable().apply {
                shape = android.graphics.drawable.GradientDrawable.OVAL
                setStroke(8, Color.RED)
            }
        }
        val p = WindowManager.LayoutParams(80, 80, WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
            PixelFormat.TRANSLUCENT).apply { gravity = Gravity.TOP or Gravity.LEFT; this.x = px.toInt() - 40; this.y = py.toInt() - 40 }
        val wm = getSystemService(WindowManager::class.java)
        try { wm.addView(marker, p) } catch (_: Exception) { return done("Couldn't show the target. Nothing was done.") }
        val finish = { result: String ->
            try { wm.removeView(marker) } catch (_: Exception) { }
            done(result)
        }
        confirm(t("الضغط داخل الدائرة الحمراء ($label)؟", "Tap inside the red circle ($label)?"), finish) {
            samePlace() && dispatchGesture(android.accessibilityservice.GestureDescription.Builder().addStroke(
                android.accessibilityservice.GestureDescription.StrokeDescription(
                    android.graphics.Path().apply { moveTo(px, py) }, 0L, 80L)).build(), null, null)
        }
    }

""")

insert(CONTROL, r'^            "open_app" -> openApp', """            "tap_point" -> tapPoint(args.optString("x").toIntOrNull() ?: -1,
                args.optString("y").toIntOrNull() ?: -1, args.optString("label").take(60), done)
""")

insert(API, r'^ *\.put\("step", stepNo\)\n', f"""            .put("screenshot", if ({SVC}.agentOn) {SVC}.lastShot.orEmpty() else "")
""", after=True)

insert(RUNNER, r'^ *when \(val r = AgentService\.step\(', f"""            if ({SVC}.agentOn) withContext(Dispatchers.Main) {{
                val service = {SVC}.instance
                if (service != null) kotlinx.coroutines.suspendCancellableCoroutine<Unit> {{ c ->
                    service.screenshot {{ {SVC}.lastShot = it; if (c.isActive) c.resumeWith(Result.success(Unit)) }}
                }}
            }}
""")

insert(RUNNER, r'private val PHONE_TOOLS = setOf\(', '"tap_point", ', after=True)
insert(CONFIG, r'android:canRetrieveWindowContent="true"\n', '    android:canPerformGestures="true"\n', after=True)

# ---- Android 10 and older: screenshots through MediaProjection (with the system's consent dialog) ----
SHOT = P + "service/ZvShot.kt"
MANIFEST = "app/src/main/AndroidManifest.xml"
SHOT_KT = '''package com.zevorix.assistant.service

import android.app.*
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.graphics.Point
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.view.WindowManager

class ZvShotConsentActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (savedInstanceState == null) {
            val manager = getSystemService(MediaProjectionManager::class.java)
            @Suppress("DEPRECATION")
            startActivityForResult(manager.createScreenCaptureIntent(), 7)
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        @Suppress("DEPRECATION")
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode == RESULT_OK && data != null && ZvControlService.agentOn) {
            val i = Intent(this, ZvShotService::class.java).putExtra("code", resultCode).putExtra("data", data)
            if (Build.VERSION.SDK_INT >= 26) startForegroundService(i) else startService(i)
        }
        finish()
    }
}

class ZvShotService : Service() {
    companion object {
        private var running: ZvShotService? = null

        fun request(context: Context) {
            if (running == null) context.startActivity(
                Intent(context, ZvShotConsentActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        }

        fun stop(context: Context) { context.stopService(Intent(context, ZvShotService::class.java)) }

        fun capture(done: (String?) -> Unit) { running?.grab(done) ?: done(null) }
    }

    private val main = Handler(Looper.getMainLooper())
    private var projection: MediaProjection? = null
    private var display: VirtualDisplay? = null
    private var width = 0
    private var height = 0

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (Build.VERSION.SDK_INT >= 26) getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel("zv_shot", "Zevorix agent", NotificationManager.IMPORTANCE_LOW))
        @Suppress("DEPRECATION")
        val builder = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, "zv_shot") else Notification.Builder(this)
        val note = builder.setSmallIcon(android.R.drawable.ic_menu_view)
            .setContentTitle("Zevorix agent can see the screen").build()
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                startForeground(4711, note, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
            } else startForeground(4711, note)
            @Suppress("DEPRECATION")
            val data = intent?.getParcelableExtra<Intent>("data")
            if (data == null || projection != null) {
                if (projection == null) stopSelf()
                return START_NOT_STICKY
            }
            val mp = getSystemService(MediaProjectionManager::class.java)
                .getMediaProjection(intent!!.getIntExtra("code", 0), data)!!
            projection = mp
            mp.registerCallback(object : MediaProjection.Callback() {
                override fun onStop() { stopSelf() }
            }, main)
            val size = Point()
            @Suppress("DEPRECATION")
            getSystemService(WindowManager::class.java).defaultDisplay.getRealSize(size)
            val scale = minOf(1f, 1280f / maxOf(size.x, size.y))
            width = (size.x * scale).toInt() / 2 * 2
            height = (size.y * scale).toInt() / 2 * 2
            display = mp.createVirtualDisplay("zv-agent-screen", width, height, resources.displayMetrics.densityDpi,
                DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, null, null, main)
            running = this
        } catch (_: Exception) { stopSelf() }
        return START_NOT_STICKY
    }

    /** A fresh surface for each picture, so an old queued frame is never returned. */
    private fun grab(done: (String?) -> Unit) {
        val screen = display ?: return done(null)
        val reader = ImageReader.newInstance(width, height, PixelFormat.RGBA_8888, 2)
        var finished = false
        fun finish(result: String?) {
            if (finished) return
            finished = true
            reader.setOnImageAvailableListener(null, null)
            try { screen.surface = null } catch (_: Exception) { }
            reader.close()
            done(result)
        }
        reader.setOnImageAvailableListener({ r ->
            if (!finished) try {
                r.acquireLatestImage()?.let { image ->
                    val plane = image.planes[0]
                    val full = Bitmap.createBitmap(plane.rowStride / plane.pixelStride, image.height, Bitmap.Config.ARGB_8888)
                    full.copyPixelsFromBuffer(plane.buffer)
                    image.close()
                    val out = java.io.ByteArrayOutputStream()
                    Bitmap.createBitmap(full, 0, 0, width, height).compress(Bitmap.CompressFormat.JPEG, 60, out)
                    finish(android.util.Base64.encodeToString(out.toByteArray(), android.util.Base64.NO_WRAP))
                }
            } catch (_: Exception) { finish(null) }
        }, main)
        main.postDelayed({ finish(null) }, 2000L)
        try { screen.surface = reader.surface } catch (_: Exception) { finish(null) }
    }

    override fun onDestroy() {
        running = null
        display?.release()
        display = null
        projection?.stop()
        projection = null
        super.onDestroy()
    }
}
'''

insert(CONTROL, r"^    fun showChatDot\(\) \{\n",
       "        if (android.os.Build.VERSION.SDK_INT < 30) ZvShotService.request(this)\n", after=True)
insert(CONTROL, r"^    fun hideChat\(\) \{\n", "        ZvShotService.stop(this)\n", after=True)

manifest = open(MANIFEST, encoding="utf-8").read()
for perm in ("FOREGROUND_SERVICE", "FOREGROUND_SERVICE_MEDIA_PROJECTION"):
    if 'android.permission.%s"' % perm not in manifest:
        manifest = manifest.replace("<application", '<uses-permission android:name="android.permission.%s" />\n    <application' % perm, 1)
if manifest.count("</application>") != 1:
    sys.exit("%s: manifest anchor not found" % MARK)
files[MANIFEST] = manifest.replace("</application>",
    '    <activity android:name=".service.ZvShotConsentActivity" android:exported="false" android:excludeFromRecents="true" android:taskAffinity="" android:theme="@android:style/Theme.Translucent.NoTitleBar" />\n'
    '        <service android:name=".service.ZvShotService" android:exported="false" android:foregroundServiceType="mediaProjection" />\n'
    '    </application>')
files[SHOT] = SHOT_KT

for path, text in files.items():
    open(path, "w", encoding="utf-8").write(text)
print(">> %s applied" % MARK)
