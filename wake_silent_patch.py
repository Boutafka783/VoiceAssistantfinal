# رنة الاستدعاء الصوتي: يبقى مسار الوسائط مكتوماً طوال الانتظار. يُشغَّل بعد كل الـ patches وقبل gradle.
import os

WW = "app/src/main/java/com/zevorix/assistant/service/WakeWordService.kt"
s = open(WW, encoding="utf-8").read()

def rep(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit("wake_silent: found {} times: {!r}".format(s.count(old), old[:70]))
    s = s.replace(old, new)

# 1) لا إعادة للصوت بعد 1.5 ثانية، ولا نكتم رنين المكالمات والإشعارات
rep("""        for (stream in intArrayOf(android.media.AudioManager.STREAM_MUSIC,
                android.media.AudioManager.STREAM_SYSTEM, android.media.AudioManager.STREAM_NOTIFICATION)) {""",
    """        for (stream in intArrayOf(android.media.AudioManager.STREAM_MUSIC)) {""")
rep("""        handler.removeCallbacks(unmuteRunnable)
        handler.postDelayed(unmuteRunnable, 1500L)
""", """        handler.removeCallbacks(unmuteRunnable)
        handler.removeCallbacks(mediaWatch)
        mediaHits = 0
        handler.postDelayed(mediaWatch, 700L)
""")
rep("""        handler.removeCallbacks(unmuteRunnable)
        for (stream in muted) {""", """        handler.removeCallbacks(unmuteRunnable)
        handler.removeCallbacks(mediaWatch)
        for (stream in muted) {""")

# 2) إن شغّل المستخدم وسائط أو جاءت مكالمة: أعد الصوت وتنحَّ
rep("""    /** Music or a call has priority""", """    private var mediaHits = 0
    private val mediaWatch = object : Runnable {
        override fun run() {
            if (muted.isEmpty()) return
            mediaHits = if (audioBusy()) mediaHits + 1 else 0
            if (mediaHits >= 2) {
                handler.removeCallbacks(restartRunnable)
                destroyRecognizer()
                handler.postDelayed(unmuteRunnable, 300L)
                handler.postDelayed(restartRunnable, 3000L)
                return
            }
            handler.postDelayed(this, 700L)
        }
    }

    /** Music or a call has priority""")
# أثناء الكتم قد تُحتسب رنتنا نفسها «وسائط»: يتكفل mediaWatch بالتأكد مرتين
rep("""        if (audioBusy()) {""", """        if (muted.isEmpty() && audioBusy()) {""")

# 3) أعد الصوت بعد انتهاء رنة الإيقاف، لا قبلها
rep("""    private fun releaseAudio() {
        unmuteBeeps()
""", """    private fun releaseAudio() {
        handler.removeCallbacks(mediaWatch)
        handler.postDelayed(unmuteRunnable, 600L)
""")
rep("""        releaseAudio()
        _running.value = false
""", """        releaseAudio()
        unmuteBeeps()
        _running.value = false
""")
# المحادثة الصوتية تحتاج الصوت فوراً
rep("""        pauseListening()
        val s = HandsFreeSession(""", """        pauseListening()
        unmuteBeeps()
        val s = HandsFreeSession(""")

# 4) الانتظار الصامت: كاشف محلي يقرأ الميكروفون مباشرة بدل SpeechRecognizer (لا رنة إطلاقاً)
import shutil
for _name in ("ZvWake.java", "ZvWakeMic.java"):
    shutil.copyfile(_name, os.path.join(os.path.dirname(WW), _name))

start = s.index("    private fun startListening() {\n")
end = s.index("    private fun destroyRecognizer() {\n")
s = s[:start] + """    // ZV-WAKE-LOCAL V1
    private var wakeMic: ZvWakeMic? = null

    private fun startListening() {
        if (destroyed || paused) return
        holdAwake()
        handler.removeCallbacks(restartRunnable)
        // حلقة كل 3 ثوانٍ: تتنحى للمكالمات والوسائط وتجدد قفل المعالج
        handler.postDelayed(restartRunnable, 3000L)
        if (audioBusy()) {
            stopWakeMic()
            com.zevorix.assistant.speech.HeadsetRouter.release(this, this)
            return
        }
        if (wakeMic != null) return
        var created: ZvWakeMic? = null
        created = ZvWakeMic(filesDir, object : ZvWakeMic.Events {
            override fun onEnroll(step: Int) {
                handler.post { if (wakeMic === created) onWakeEnroll(step) }
            }

            override fun onWake() {
                handler.post {
                    if (wakeMic !== created) return@post
                    stopWakeMic()
                    if (!paused && visibleActivities == 0 && !startHandsFree("حدثني")) onWakeWord()
                }
            }
        })
        wakeMic = created
        created?.start()
    }

    private fun stopWakeMic() {
        wakeMic?.stop()
        wakeMic = null
    }

    private fun onWakeEnroll(step: Int) {
        val lang = ProactiveScheduler.language(this)
        val message = when {
            step == -1 -> lang.tr("العينات مختلفة، أعد كلمة واحدة 3 مرات", "The samples differ, say one word 3 times again")
            step == -2 -> lang.tr("تعذر فتح الميكروفون", "Could not open the microphone")
            step >= ZvWakeMic.TOTAL -> lang.tr("تم الحفظ. قل الكلمة التي سجلتها", "Saved. Say the word you recorded")
            step == 0 -> lang.tr("قل «إفتح» أو Open ‏3 مرات (كلمة واحدة)، مع توقف قصير", "Say «إفتح» or Open 3 times (one word), pausing in between")
            else -> lang.tr("سُجلت $step من 3", "Saved $step of 3")
        }
        android.widget.Toast.makeText(this, message, android.widget.Toast.LENGTH_LONG).show()
        if (step > 0) {
            try {
                @Suppress("DEPRECATION")
                getSystemService(android.os.Vibrator::class.java)?.vibrate(60L)
            } catch (_: Exception) { }
        }
        getSystemService(NotificationManager::class.java)?.notify(FOREGROUND_ID, buildActiveNotification())
    }

""" + s[end:]

rep("    private fun destroyRecognizer() {\n", "    private fun destroyRecognizer() {\n        stopWakeMic()\n")
# إيقاف الزر يمسح العينات، فيُعاد التسجيل عند تشغيله
rep("""            _enabled.value = value
""", """            _enabled.value = value
            if (!value) ZvWakeMic.forget(context.filesDir)
""")
a = s.index("            .setContentText(\n", s.index("private fun buildActiveNotification"))
b = s.index("            .setOngoing(true)", a)
s = s[:a] + """            .setContentText(
                if (ZvWakeMic.isEnrolled(filesDir)) lang.tr("قل كلمتك المسجلة", "Say your recorded word")
                else lang.tr("سجّل «إفتح» أو Open ‏3 مرات", "Record «إفتح» or Open 3 times")
            )
""" + s[b:]

open(WW, "w", encoding="utf-8", newline="\n").write(s)
print(">> Wake word is now silent.")

# ZV-CLOSE-WORD: a sentence made only of «أغلق» / close ends the hands-free conversation
def edit(path, old, new):
    t = open(path, encoding="utf-8").read()
    if t.count(old) != 1:
        raise SystemExit("wake_silent: found {} times: {!r}".format(t.count(old), old[:70]))
    open(path, "w", encoding="utf-8", newline="\n").write(t.replace(old, new))

PKG = "app/src/main/java/com/zevorix/assistant/"
edit(PKG + "service/HandsFreeSession.kt", """        val t = WakeWordService.normalize(text)
        if (t.split(' ').size > 4) return false
""", """        val t = WakeWordService.normalize(text)
        val words = t.split(Regex("[^\\\\p{L}]+")).filter { it.isNotEmpty() }
        val close = setOf(WakeWordService.normalize("أغلق"), "close")
        if (words.isNotEmpty() && words.all { it in close }) return true
        if (t.split(' ').size > 4) return false
""")

# ZV-WAKE-AUTO: the switch is on by default; ask for the microphone once when the app opens
edit(PKG + "ui/MainScreen.kt", """        onGranted = { viewModel.toggleWakeWord(true) },
        onDenied = { viewModel.onMicPermissionDenied() }
    )
""", """        onGranted = { viewModel.toggleWakeWord(true) },
        onDenied = { viewModel.onMicPermissionDenied() }
    )
    val zvContext = androidx.compose.ui.platform.LocalContext.current
    androidx.compose.runtime.LaunchedEffect(Unit) {
        if (viewModel.wakeWordEnabled.value &&
            !com.zevorix.assistant.service.WakeWordService.hasMicPermission(zvContext)
        ) requestMicWakeWord()
    }
""")

import zv_update_patch  # signed updates for all workshops; must stay in the last build step (TASK-009)
import zv_voice_lab_patch  # open workshops by voice (TASK-010)

# ── ZV-VOICE-OFF: one switch that turns voice control off (notification button + quick settings tile) ──
def _vo(path, old, new):
    p = "app/src/main/" + path
    s = open(p, encoding="utf-8").read()
    if s.count(old) != 1:
        raise SystemExit("voice_off: found %d times in %s: %r" % (s.count(old), path, old))
    open(p, "w", encoding="utf-8", newline="\n").write(s.replace(old, new))

_pkg = "java/com/zevorix/assistant/"
_svc = _pkg + "service/WakeWordService.kt"

_vo(_svc, "_enabled.value = true // ZV-WAKE-ALWAYS V1",
    "_enabled.value = !prefs(context).getBoolean(\"voice_off\", false) // ZV-WAKE-ALWAYS V1, unless the owner turned voice off")
_vo(_svc, "            prefs(context).edit().putBoolean(KEY_ENABLED, value).apply()\n",
    "            prefs(context).edit().putBoolean(KEY_ENABLED, value).apply()\n"
    "            if (value) prefs(context).edit().putBoolean(\"voice_off\", false).apply()\n")
_vo(_svc, "        fun start(context: Context) {\n",
    "        fun isVoiceOff(context: Context): Boolean = prefs(context).getBoolean(\"voice_off\", false)\n\n"
    "        /** Keeps the recorded wake words (unlike setEnabled(false)). */\n"
    "        fun setVoiceOff(context: Context, off: Boolean) {\n"
    "            prefs(context).edit().putBoolean(\"voice_off\", off).apply()\n"
    "            _enabled.value = !off\n"
    "            if (off) { stop(context); showVoiceOff(context) }\n"
    "            else context.getSystemService(NotificationManager::class.java)?.cancel(7012)\n"
    "        }\n\n"
    "        fun showVoiceOff(context: Context) {\n"
    "            val app = context.applicationContext\n"
    "            val lang = ProactiveScheduler.language(app)\n"
    "            val on = PendingIntent.getForegroundService(\n"
    "                app, 9014, Intent(app, WakeWordService::class.java).setAction(\"zevorix.VOICE_ON\"),\n"
    "                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE\n"
    "            )\n"
    "            val n = NotificationCompat.Builder(app, CHANNEL_ACTIVE)\n"
    "                .setSmallIcon(android.R.drawable.ic_btn_speak_now)\n"
    "                .setContentTitle(lang.tr(\"التحكم الصوتي متوقف (OFF)\", \"Voice is OFF\"))\n"
    "                .setOngoing(true)\n"
    "                .setSilent(true)\n"
    "                .addAction(0, lang.tr(\"تشغيل ON\", \"Turn ON\"), on)\n"
    "                .build()\n"
    "            try { app.getSystemService(NotificationManager::class.java)?.notify(7012, n) } catch (_: Exception) { }\n"
    "        }\n\n"
    "        fun start(context: Context) {\n"
    "            if (isVoiceOff(context)) return\n")
_vo(_svc, "            ServiceCompat.startForeground(this, FOREGROUND_ID, buildActiveNotification(), type)\n"
          "        } catch (e: Exception) {\n            stopSelf()\n            return START_NOT_STICKY\n        }\n",
    "            ServiceCompat.startForeground(this, FOREGROUND_ID, buildActiveNotification(), type)\n"
    "        } catch (e: Exception) {\n            stopSelf()\n            return START_NOT_STICKY\n        }\n"
    "        if (intent?.action == \"zevorix.VOICE_ON\") setVoiceOff(applicationContext, false)\n"
    "        if (intent?.action == \"zevorix.VOICE_OFF\" || isVoiceOff(this)) {\n"
    "            setVoiceOff(applicationContext, true)\n"
    "            stopSelf()\n"
    "            return START_NOT_STICKY\n"
    "        }\n"
    "        getSystemService(NotificationManager::class.java)?.cancel(7012)\n")
_vo(_svc, "            .setContentIntent(openApp)\n            .build()\n    }\n}",
    "            .setContentIntent(openApp)\n"
    "            .addAction(0, lang.tr(\"إيقاف OFF\", \"Turn OFF\"), PendingIntent.getService(\n"
    "                this, 9012, Intent(this, WakeWordService::class.java).setAction(\"zevorix.VOICE_OFF\"),\n"
    "                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE\n"
    "            ))\n"
    "            .build()\n    }\n}")

open("app/src/main/" + _pkg + "service/ZvVoiceTile.kt", "w", encoding="utf-8", newline="\n").write('''package com.zevorix.assistant.service

import android.app.PendingIntent
import android.content.Intent
import android.os.Build
import android.service.quicksettings.Tile
import android.service.quicksettings.TileService
import com.zevorix.assistant.MainActivity

/** Quick settings switch for voice control. */
class ZvVoiceTile : TileService() {
    override fun onStartListening() = show()

    override fun onClick() {
        val turnOn = WakeWordService.isVoiceOff(this)
        WakeWordService.setVoiceOff(applicationContext, !turnOn)
        show()
        if (turnOn) openApp() // Android only lets the microphone service start from a visible screen.
    }

    private fun show() {
        val tile = qsTile ?: return
        tile.state = if (WakeWordService.isVoiceOff(this)) Tile.STATE_INACTIVE else Tile.STATE_ACTIVE
        tile.updateTile()
    }

    @Suppress("DEPRECATION", "StartActivityAndCollapseDeprecated")
    private fun openApp() {
        val intent = Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        if (Build.VERSION.SDK_INT >= 34) {
            startActivityAndCollapse(PendingIntent.getActivity(this, 9013, intent, PendingIntent.FLAG_IMMUTABLE))
        } else {
            startActivityAndCollapse(intent)
        }
    }
}
''')
_vo("AndroidManifest.xml", "</application>",
    '''    <service android:name=".service.ZvVoiceTile" android:exported="true"
            android:label="Zevorix: التحكم الصوتي" android:icon="@drawable/ic_widget_mic"
            android:permission="android.permission.BIND_QUICK_SETTINGS_TILE">
            <intent-filter><action android:name="android.service.quicksettings.action.QS_TILE" /></intent-filter>
        </service>
    </application>''')
_vo(_pkg + "MainActivity.kt", "    override fun onResume() {\n        super.onResume()\n",
    "    override fun onResume() {\n        super.onResume()\n"
    "        com.zevorix.assistant.service.WakeWordService.startIfEnabled(this)\n"
    "        if (com.zevorix.assistant.service.WakeWordService.isVoiceOff(this))\n"
    "            com.zevorix.assistant.service.WakeWordService.showVoiceOff(this)\n")
print("voice_off: ok")
