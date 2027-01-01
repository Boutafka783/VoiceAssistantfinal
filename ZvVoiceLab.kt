package com.zevorix.assistant.service

import android.app.Activity
import android.app.KeyguardManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.view.View
import android.view.ViewGroup
import android.webkit.WebView
import com.zevorix.assistant.viewmodel.AppLanguage
import org.json.JSONObject
import org.json.JSONTokener
import android.provider.Settings
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat

/** Opens workshops by voice and runs commands inside them. Main thread only. */
object ZvVoiceLab {
    const val OPENED = 0
    const val LOCKED = 1
    const val BLOCKED = 2
    private const val CHANNEL = "zv_voice_lab"
    private const val NOTICE_ID = 9021

    private val screens: Map<String, Class<out Activity>> = mapOf(
        "arch" to com.zevorix.assistant.ArchitectureActivity::class.java,
        "mech" to com.zevorix.assistant.MechSimulatorActivity::class.java,
        "flight" to com.zevorix.assistant.FlightSimActivity::class.java,
        "robot" to com.zevorix.assistant.RobotStudioActivity::class.java,
        "circuit" to com.zevorix.assistant.CircuitSimulatorActivity::class.java
    )
    private val visible = LinkedHashSet<Activity>()
    private var unlockReceiver: BroadcastReceiver? = null

    fun started(activity: Activity) { visible.add(activity) }

    fun stopped(activity: Activity) { visible.remove(activity) }

    fun onlyWorkshopsVisible(): Boolean = visible.isNotEmpty() && visible.all { it.javaClass in screens.values }

    /** A workshop command is taken only while the matching workshop is on screen. */
    fun canRun(command: String): Boolean {
        val top = visible.lastOrNull() ?: return false
        if (command == "back" || command == "stopagent" || command.startsWith("ask:") || command.startsWith("agent:")) {
            return top.javaClass in screens.values
        }
        return top is com.zevorix.assistant.CircuitSimulatorActivity
    }

    fun run(command: String) {
        val top = visible.lastOrNull() ?: return
        if (command == "back") top.finish()
        else (top as? com.zevorix.assistant.CircuitSimulatorActivity)?.zvClick(command.removePrefix("click:"))
    }

    /** Hands the request to the agent of the workshop on screen; [say] gets the start notice and then the result. */
    fun agent(command: String, language: AppLanguage, say: (String) -> Unit) {
        val top = visible.lastOrNull() ?: return
        val lab = screens.entries.firstOrNull { it.value == top.javaClass }?.key ?: return
        val web = findWeb(top.window.decorView) ?: return say(language.tr("الورشة لم تُحمّل بعد.", "The workshop is still loading."))
        if (command == "stopagent") {
            web.evaluateJavascript(ZvAgentJs.stop(lab)) { say(language.tr("طلبت من الوكيل التوقف.", "Asked the agent to stop.")) }
            return
        }
        val ask = command.startsWith("ask:")
        val text = JSONObject.quote(command.substringAfter(':'))
        web.evaluateJavascript(ZvAgentJs.start(lab, ask, text)) { result ->
            when (decode(result)) {
                "ok" -> {
                    say(language.tr("أرسلت الطلب إلى الوكيل.", "Sent it to the agent."))
                    watch(top, web, ZvAgentJs.poll(lab, ask), 0, language, say)
                }
                "busy" -> say(language.tr("الوكيل مشغول بطلب آخر.", "The agent is still busy."))
                else -> say(language.tr("هذه الورشة لا توفر هذا الطلب.", "This workshop can't do that."))
            }
        }
    }

    private fun watch(owner: Activity, web: WebView, script: String, tries: Int, language: AppLanguage, say: (String) -> Unit) {
        Handler(Looper.getMainLooper()).postDelayed({
            // The page is gone or hidden: stop watching (never touch a destroyed WebView).
            if (owner !in visible || owner.isDestroyed) return@postDelayed
            web.evaluateJavascript(script) { result ->
                val reply = decode(result)
                when {
                    reply.isNotEmpty() -> say(reply.trim().take(600).ifEmpty { language.tr("انتهى الوكيل، راجع الورشة.", "The agent finished; check the workshop.") })
                    tries >= 300 -> say(language.tr("الوكيل لم ينته بعد، راجع الورشة.", "The agent is still working; check the workshop."))
                    else -> watch(owner, web, script, tries + 1, language, say)
                }
            }
        }, 3_000L)
    }

    private fun decode(result: String?): String =
        try { JSONTokener(result ?: "null").nextValue() as? String ?: "" } catch (_: Exception) { "" }

    private fun findWeb(view: View): WebView? {
        if (view is WebView) return view
        if (view is ViewGroup) for (i in 0 until view.childCount) findWeb(view.getChildAt(i))?.let { return it }
        return null
    }

    fun open(context: Context, lab: String): Int {
        val app = context.applicationContext
        val screen = screens[lab] ?: return BLOCKED
        val locked = app.getSystemService(KeyguardManager::class.java)?.isKeyguardLocked == true
        val off = app.getSystemService(PowerManager::class.java)?.isInteractive == false
        if (locked || off) {
            notifyTap(app, screen)
            waitForUnlock(app, lab)
            return LOCKED
        }
        // Android blocks background starts unless the app may draw over others or has its accessibility service.
        if (visible.isEmpty() && !Settings.canDrawOverlays(app) && ZvControlService.instance == null) {
            notifyTap(app, screen)
            return BLOCKED
        }
        return try {
            app.startActivity(intent(app, screen))
            app.getSystemService(NotificationManager::class.java)?.cancel(NOTICE_ID)
            OPENED
        } catch (e: Exception) {
            notifyTap(app, screen)
            BLOCKED
        }
    }

    private fun intent(app: Context, screen: Class<out Activity>) = Intent(app, screen)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)

    /** Opens the workshop by itself if the phone is unlocked within two minutes. */
    private fun waitForUnlock(app: Context, lab: String) {
        forget(app)
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(c: Context, i: Intent) {
                if (app.getSystemService(KeyguardManager::class.java)?.isKeyguardLocked == true) return
                forget(app)
                open(app, lab)
            }
        }
        unlockReceiver = receiver
        val filter = IntentFilter(Intent.ACTION_USER_PRESENT).apply { addAction(Intent.ACTION_SCREEN_ON) }
        ContextCompat.registerReceiver(app, receiver, filter, ContextCompat.RECEIVER_NOT_EXPORTED)
        Handler(Looper.getMainLooper()).postDelayed({ if (unlockReceiver === receiver) forget(app) }, 120_000L)
    }

    private fun forget(app: Context) {
        unlockReceiver?.let { try { app.unregisterReceiver(it) } catch (_: Exception) { } }
        unlockReceiver = null
    }

    private fun notifyTap(app: Context, screen: Class<out Activity>) {
        try {
            val manager = app.getSystemService(NotificationManager::class.java) ?: return
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                manager.createNotificationChannel(NotificationChannel(CHANNEL, "Voice workshops", NotificationManager.IMPORTANCE_HIGH))
            }
            val tap = PendingIntent.getActivity(app, screen.name.hashCode(), intent(app, screen),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
            val language = ProactiveScheduler.language(app)
            manager.notify(NOTICE_ID, NotificationCompat.Builder(app, CHANNEL)
                .setSmallIcon(android.R.drawable.ic_btn_speak_now)
                .setContentTitle(language.tr("الورشة جاهزة", "Workshop ready"))
                .setContentText(language.tr("اضغط لفتحها", "Tap to open it"))
                .setContentIntent(tap)
                .setAutoCancel(true)
                .setTimeoutAfter(120_000L)
                .build())
        } catch (_: Exception) { }
    }
}
