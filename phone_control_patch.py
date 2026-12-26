# phone_control_patch.py — التحكم بالهاتف من المحادثة المباشرة بإذن المستخدم (خدمة إمكانية الوصول).
# يُشغَّل بعد live_bubble_patch.py مباشرة وقبل Gradle.
import os

PKG = "app/src/main/java/com/zevorix/assistant"
SESSION = PKG + "/speech/GeminiLiveSession.kt"
BUBBLE = PKG + "/service/ZvLiveBubble.kt"
CONTROL = PKG + "/service/ZvControlService.kt"
MANIFEST = "app/src/main/AndroidManifest.xml"
RES = "app/src/main/res"
MARK = "ZV-PHONE-CONTROL V1"

CONTROL_KT = r'''package com.zevorix.assistant.service

// ZV-PHONE-CONTROL V1
import android.accessibilityservice.AccessibilityService
import android.content.Intent
import android.graphics.Color
import android.graphics.PixelFormat
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject

/** Acts on the screen only while [allowed] is on; taps, typing and opening apps are confirmed one by one. */
class ZvControlService : AccessibilityService() {

    companion object {
        var instance: ZvControlService? = null
            private set
        /** Switched on by the user from the floating button, for the current conversation only. */
        var allowed = false

        fun handle(msg: JSONObject, reply: (String) -> Unit) {
            val id = msg.optString("id")
            val name = msg.optString("name")
            val send = { result: String ->
                reply(JSONObject().put("type", "tool_response").put("id", id).put("name", name)
                    .put("result", result).toString())
            }
            val service = instance
            if (service == null || !allowed) {
                send("Phone control is off. Ask the user to turn it on from the floating button.")
            } else {
                service.run(name, msg.optJSONObject("args") ?: JSONObject(), send)
            }
        }

        fun cancelPending() { instance?.dismiss() }
    }

    private val main = Handler(Looper.getMainLooper())
    private var nodes: List<Pair<AccessibilityNodeInfo, String>> = emptyList()
    private var dialog: View? = null

    private val blocked = setOf("com.android.settings", "com.android.packageinstaller",
        "com.google.android.packageinstaller", "com.android.permissioncontroller",
        "com.google.android.permissioncontroller")

    override fun onServiceConnected() { instance = this }
    override fun onAccessibilityEvent(event: AccessibilityEvent?) {} // nothing is watched or recorded
    override fun onInterrupt() {}

    override fun onDestroy() {
        dismiss()
        instance = null
        allowed = false
        super.onDestroy()
    }

    private fun t(ar: String, en: String) =
        if (resources.configuration.locales[0].language == "ar") ar else en

    private fun isBlocked(pkg: String) = pkg == packageName || pkg in blocked

    fun run(name: String, args: JSONObject, done: (String) -> Unit) {
        if (dialog != null) return done("Another action is waiting for the user.")
        when (name) {
            "read_screen" -> done(readScreen())
            "go_back" -> done(result(performGlobalAction(GLOBAL_ACTION_BACK)))
            "go_home" -> done(result(performGlobalAction(GLOBAL_ACTION_HOME)))
            "scroll" -> done(scroll(args.optString("direction") != "up"))
            "tap" -> onElement(args.optInt("element", -1), done) { node, label ->
                confirm(t("الضغط على «$label»؟", "Tap \"$label\"?"), done) {
                    var n: AccessibilityNodeInfo? = node
                    while (n != null && !n.isClickable) n = n.parent
                    stillSame(node, label) && n?.performAction(AccessibilityNodeInfo.ACTION_CLICK) == true
                }
            }
            "type_text" -> onElement(args.optInt("element", -1), done) { node, label ->
                val text = args.optString("text").take(500)
                if (!node.isEditable) done("That element is not a text field.")
                else confirm(t("كتابة «$text» في «$label»؟", "Type \"$text\" into \"$label\"?"), done) {
                    val b = Bundle().apply {
                        putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text)
                    }
                    node.refresh() && !node.isPassword && node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, b)
                }
            }
            "open_app" -> openApp(args.optString("name"), done)
            else -> done("Unknown action.")
        }
    }

    private fun result(ok: Boolean) = if (ok) "Done. Read the screen to check the result."
        else "Failed. Read the screen again."

    private fun labelOf(n: AccessibilityNodeInfo): String {
        val own = (n.text ?: n.contentDescription ?: n.hintText)?.toString().orEmpty()
        if (own.isNotBlank() || !n.isClickable) return own.take(80)
        return (0 until n.childCount).mapNotNull { n.getChild(it) }
            .mapNotNull { (it.text ?: it.contentDescription)?.toString() }.joinToString(" ").take(80)
    }

    private fun readScreen(): String {
        val root = rootInActiveWindow ?: return "The screen can't be read."
        val pkg = root.packageName?.toString().orEmpty()
        nodes = emptyList()
        if (isBlocked(pkg)) return "This screen ($pkg) is off limits."
        val found = mutableListOf<Pair<AccessibilityNodeInfo, String>>()
        val list = JSONArray()
        fun walk(n: AccessibilityNodeInfo) {
            if (found.size >= 60 || !n.isVisibleToUser || n.isPassword) return
            val label = labelOf(n)
            if (label.isNotBlank() || n.isEditable) {
                list.put(JSONObject().put("element", found.size).put("label", label)
                    .put("tappable", n.isClickable).put("field", n.isEditable))
                found.add(n to label)
            }
            for (i in 0 until n.childCount) n.getChild(i)?.let { walk(it) }
        }
        walk(root)
        nodes = found
        return JSONObject().put("app", pkg).put("elements", list).toString()
    }

    private fun stillSame(n: AccessibilityNodeInfo, label: String) =
        n.refresh() && labelOf(n) == label && !isBlocked(n.packageName?.toString().orEmpty())

    private fun onElement(index: Int, done: (String) -> Unit, action: (AccessibilityNodeInfo, String) -> Unit) {
        val item = nodes.getOrNull(index)
        if (item == null || !stillSame(item.first, item.second)) done("The screen changed. Call read_screen again.")
        else action(item.first, item.second)
    }

    private fun scroll(down: Boolean): String {
        val root = rootInActiveWindow ?: return result(false)
        if (isBlocked(root.packageName?.toString().orEmpty())) return "This screen is off limits."
        fun find(n: AccessibilityNodeInfo): AccessibilityNodeInfo? = if (n.isScrollable) n
            else (0 until n.childCount).firstNotNullOfOrNull { i -> n.getChild(i)?.let { find(it) } }
        val action = if (down) AccessibilityNodeInfo.ACTION_SCROLL_FORWARD
            else AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD
        return result(find(root)?.performAction(action) == true)
    }

    private fun openApp(name: String, done: (String) -> Unit) {
        val apps = packageManager.queryIntentActivities(
            Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0)
            .map { it.loadLabel(packageManager).toString() to it.activityInfo.packageName }
        val app = apps.firstOrNull { it.first.equals(name, true) }
            ?: apps.firstOrNull { name.length > 2 && it.first.contains(name, true) }
        if (app == null || isBlocked(app.second)) return done("App not found or not allowed.")
        confirm(t("فتح تطبيق «${app.first}»؟", "Open ${app.first}?"), done) {
            val intent = packageManager.getLaunchIntentForPackage(app.second)
            if (intent != null) startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            intent != null
        }
    }

    private var pending: ((String) -> Unit)? = null
    private val expire = Runnable { answer("The user did not answer. Nothing was done.") }

    private fun answer(text: String) {
        val done = pending
        dismiss()
        done?.invoke(text)
    }

    fun dismiss() {
        main.removeCallbacks(expire)
        pending = null
        dialog?.let { try { getSystemService(WindowManager::class.java).removeView(it) } catch (_: Exception) { } }
        dialog = null
    }

    private fun confirm(question: String, done: (String) -> Unit, action: () -> Boolean) {
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.parseColor("#F21B1A3D"))
            setPadding(40, 40, 40, 40)
        }
        box.addView(TextView(this).apply { text = question; textSize = 17f; setTextColor(Color.WHITE) })
        fun button(label: String, onTap: () -> Unit) = box.addView(Button(this).apply {
            text = label
            filterTouchesWhenObscured = true
            setOnClickListener { onTap() }
        })
        button(t("✅ سماح", "✅ Allow")) {
            dismiss() // remove the dialog first so it isn't the active window
            main.postDelayed({
                done(if (allowed) result(try { action() } catch (_: Exception) { false }) else "Phone control is off.")
            }, 250L)
        }
        button(t("❌ رفض", "❌ Deny")) { answer("The user refused. Do not retry.") }
        button(t("⛔ إيقاف التحكم", "⛔ Stop control")) { allowed = false; answer("The user stopped phone control.") }
        pending = done
        dialog = box
        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT
        ).apply { gravity = Gravity.BOTTOM }
        try {
            getSystemService(WindowManager::class.java).addView(box, params)
            main.postDelayed(expire, 25_000L)
        } catch (_: Exception) {
            answer("Couldn't ask the user. Nothing was done.")
        }
    }
}
'''

CONFIG = '''<?xml version="1.0" encoding="utf-8"?>
<accessibility-service xmlns:android="http://schemas.android.com/apk/res/android"
    android:accessibilityEventTypes="typeWindowStateChanged"
    android:accessibilityFeedbackType="feedbackGeneric"
    android:canRetrieveWindowContent="true"
    android:description="@string/zv_control_desc" />
'''
STRINGS = '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <string name="zv_control_desc">%s</string>\n</resources>\n'
DESC_EN = ("Lets the Zevorix voice assistant read the screen and, after you approve, tap, type and open apps. "
           "Screen text is sent to the AI service. It works only when you turn it on from the floating button.")
DESC_AR = ("يتيح لمساعد Zevorix الصوتي قراءة الشاشة، وبعد موافقتك: الضغط والكتابة وفتح التطبيقات. "
           "يُرسل نص الشاشة إلى خدمة الذكاء الاصطناعي. لا يعمل إلا عندما تشغّله من الزر العائم.")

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
    if os.path.exists(CONTROL):
        print(">> %s already applied" % MARK)
        return

    a = 'if (context.isNotBlank()) start.put("persona", context)\n'
    swap(SESSION, a, a + '        start.put("control", true)\n')
    a = '                    "go_away" -> post { listener.onGoAway() }\n'
    swap(SESSION, a,
         '                    "tool_call" -> post {\n'
         '                        com.zevorix.assistant.service.ZvControlService.handle(m) { socket?.send(it) }\n'
         '                    }\n'
         '                    "tool_cancel" -> post { com.zevorix.assistant.service.ZvControlService.cancelPending() }\n' + a)

    a = '        item(t("إنهاء المحادثة", "End conversation")) { onEnd() }\n'
    swap(BUBBLE, a, '        controlItem = item("") { toggleControl() }\n' + a)
    a = '    private lateinit var screenItem: TextView\n'
    swap(BUBBLE, a, a + '    private lateinit var controlItem: TextView\n')
    a = '    fun hide() {\n'
    swap(BUBBLE, a, a + '        ZvControlService.allowed = false\n        ZvControlService.cancelPending()\n')
    a = '            screenItem.text = if (screen != null)'
    swap(BUBBLE, a,
         '            controlItem.text = if (ZvControlService.allowed) t("⛔ إيقاف التحكم", "⛔ Stop control")\n'
         '                else t("🖐 تحكم بالهاتف", "🖐 Control my phone")\n' + a)
    a = '    private fun openApp() {\n'
    swap(BUBBLE, a, '''    private fun toggleControl() {
        if (ZvControlService.allowed) {
            ZvControlService.allowed = false
            ZvControlService.cancelPending()
        } else if (ZvControlService.instance == null) {
            Toast.makeText(context, t("فعّل خدمة Zevorix للتحكم، ثم اضغط الزر مرة أخرى.",
                "Enable the Zevorix control service, then tap again."), Toast.LENGTH_LONG).show()
            context.startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } else if (!engine.isInstant()) {
            Toast.makeText(context, t("التحكم يحتاج المحادثة الفورية.", "Control needs the instant conversation."),
                Toast.LENGTH_LONG).show()
        } else {
            ZvControlService.allowed = true
        }
    }

''' + a)

    swap(MANIFEST, "</application>",
         '    <service android:name=".service.ZvControlService" android:exported="false"\n'
         '        android:label="Zevorix Control"\n'
         '        android:permission="android.permission.BIND_ACCESSIBILITY_SERVICE">\n'
         '        <intent-filter><action android:name="android.accessibilityservice.AccessibilityService" /></intent-filter>\n'
         '        <meta-data android:name="android.accessibilityservice" android:resource="@xml/zv_control_config" />\n'
         '    </service>\n    </application>')
    swap(MANIFEST, "<application",
         '<queries><intent><action android:name="android.intent.action.MAIN" />\n'
         '        <category android:name="android.intent.category.LAUNCHER" /></intent></queries>\n\n    <application')

    files[RES + "/xml/zv_control_config.xml"] = CONFIG
    files[RES + "/values/zv_control_strings.xml"] = STRINGS % DESC_EN
    files[RES + "/values-ar/zv_control_strings.xml"] = STRINGS % DESC_AR
    files[CONTROL] = CONTROL_KT
    for path, text in files.items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print(">> %s applied" % MARK)


main()
