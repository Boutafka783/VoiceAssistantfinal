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
                    if (!paused && visibleActivities == 0 && !startHandsFree(WAKE_PHRASES[0])) onWakeWord()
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
        val message = when (step) {
            0 -> lang.tr("قل عبارة الاستدعاء 3 مرات، مع توقف قصير", "Say your wake phrase 3 times, pausing in between")
            -1 -> lang.tr("العينات مختلفة، أعد قولها 3 مرات", "The samples differ, say it 3 times again")
            -2 -> lang.tr("تعذر فتح الميكروفون", "Could not open the microphone")
            ZvWake.SAMPLES -> lang.tr("تم حفظ العبارة", "Wake phrase saved")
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
                if (ZvWakeMic.isEnrolled(filesDir)) lang.tr("قل عبارتك لفتح المساعد", "Say your phrase to open the assistant")
                else lang.tr("سجّل عبارتك: قلها 3 مرات", "Record your phrase: say it 3 times")
            )
""" + s[b:]

open(WW, "w", encoding="utf-8", newline="\n").write(s)
print(">> Wake word is now silent.")

import zv_update_patch  # signed updates for all workshops; must stay in the last build step (TASK-009)
