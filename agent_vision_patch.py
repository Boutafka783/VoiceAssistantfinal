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
        if (android.os.Build.VERSION.SDK_INT < 30 || root == null || pkg == null || isBlocked(pkg) || hasPassword(root)) {
            return done(null)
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

for path, text in files.items():
    open(path, "w", encoding="utf-8").write(text)
print(">> %s applied" % MARK)
