# ZV-VOICE-LAB V1: open the workshops from the hands-free conversation and command the circuit workshop.
# Imported by the last build step (wake_silent_patch.py), after every other patch.
PKG = "app/src/main/java/com/zevorix/assistant/"
SERVICE = PKG + "service/"


def edit(path, old, new):
    s = open(path, encoding="utf-8").read()
    if new in s:
        return
    if s.count(old) != 1:
        raise SystemExit("zv_voice_lab: %s: found %d times: %r" % (path, s.count(old), old[:70]))
    open(path, "w", encoding="utf-8", newline="\n").write(s.replace(old, new))


for name in ("ZvCommands.java", "ZvAgentJs.java"):
    java = open(name, encoding="utf-8").read()
    open(SERVICE + name, "w", encoding="utf-8", newline="\n").write("package com.zevorix.assistant.service;\n\n" + java)
open(SERVICE + "ZvVoiceLab.kt", "w", encoding="utf-8", newline="\n").write(open("ZvVoiceLab.kt", encoding="utf-8").read())

WAKE = SERVICE + "WakeWordService.kt"
edit(WAKE, """                    visibleActivities++
""", """                    ZvVoiceLab.started(activity)
                    visibleActivities++
""")
edit(WAKE, """                    visibleActivities = maxOf(0, visibleActivities - 1)
""", """                    ZvVoiceLab.stopped(activity)
                    visibleActivities = maxOf(0, visibleActivities - 1)
""")
edit(WAKE, """        if (visibleActivities > 0) {
            session?.cancel() // the app is on screen: it owns the microphone now
""", """        if (visibleActivities > 0 && !(session?.inWorkshop == true && ZvVoiceLab.onlyWorkshopsVisible())) {
            session?.cancel() // the app is on screen: it owns the microphone now
""")

FREE = SERVICE + "HandsFreeSession.kt"
edit(FREE, """    private var finished = false
""", """    private var finished = false

    /** The conversation opened a workshop, so it stays alive while only workshops are on screen. */
    var inWorkshop = false
        private set
""")
edit(FREE, """                resetIdleTimer()
                false
""", """                resetIdleTimer()
                takeCommand(text)
""")
edit(FREE, """    // ------------------------------------------------------------------ stop words
""", """    // ------------------------------------------------------------------ workshop commands

    private fun takeCommand(heard: String): Boolean {
        val command = ZvCommands.parse(heard) ?: return false
        if (!command.startsWith("open:") && !ZvVoiceLab.canRun(command)) return false
        handler.post { runCommand(command, heard) }
        return true
    }

    private fun runCommand(command: String, heard: String) {
        if (finished) return
        if (command.startsWith("ask:") || command.startsWith("agent:") || command == "stopagent") {
            resetIdleTimer()
            ZvVoiceLab.agent(command, AppLanguage.detect(heard)) { reply ->
                if (!finished) {
                    resetIdleTimer()
                    engine.zvSay(reply)
                } else android.widget.Toast.makeText(appContext, reply, android.widget.Toast.LENGTH_LONG).show()
            }
            return
        }
        if (!command.startsWith("open:")) {
            ZvVoiceLab.run(command)
            engine.zvResume()
            return
        }
        val language = AppLanguage.detect(heard)
        if (!command.startsWith("open:")) return
        inWorkshop = true
        when (ZvVoiceLab.open(appContext, command.removePrefix("open:"))) {
            ZvVoiceLab.OPENED -> {
                engine.maxSilentStrikes = 100
                engine.zvSay(language.tr("تمام", "Okay"))
            }
            ZvVoiceLab.LOCKED -> sayAndFinish(language.tr("افتح قفل الهاتف وستُفتح الورشة.", "Unlock the phone and the workshop will open."))
            else -> sayAndFinish(language.tr("اضغط على الإشعار لفتح الورشة.", "Tap the notification to open the workshop."))
        }
    }

    private fun sayAndFinish(text: String) {
        handler.removeCallbacks(idleTimeout)
        handler.postDelayed({ finish() }, GOODBYE_LIMIT_MS)
        engine.sayAndClose(text) { finish() }
    }

    // ------------------------------------------------------------------ stop words
""")

edit(PKG + "speech/LiveVoiceEngine.kt", """    private fun handleUtterance(raw: String) {
""", """    /** After a local command the classic mode must listen again; the instant mode never stopped. */
    fun zvResume() {
        if (live == null) main.postDelayed({ if (active && live == null) startListening() }, 600L)
    }

    /** Drops the model's answer to a local command, says [text], then listens again. */
    fun zvSay(text: String) {
        sayAndClose(text) { if (active) startListening() }
    }

    private fun handleUtterance(raw: String) {
""")

edit(PKG + "CircuitSimulatorActivity.kt", """    override fun onPause() {
        web?.onPause()
""", """    fun zvClick(id: String) {
        if (!id.matches(Regex("btn[A-Za-z]+"))) return
        web?.evaluateJavascript("(function(){var b=document.getElementById('$id');if(b)b.click()})()", null)
    }

    override fun onPause() {
        web?.onPause()
""")
print(">> Voice workshop commands wired.")

import zv_live_labs_patch  # live voice reads the open workshop (TASK-015)
