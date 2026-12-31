# رنة الاستدعاء الصوتي: يبقى مسار الوسائط مكتوماً طوال الانتظار. يُشغَّل بعد كل الـ patches وقبل gradle.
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

open(WW, "w", encoding="utf-8", newline="\n").write(s)
print(">> Wake word is now silent.")
