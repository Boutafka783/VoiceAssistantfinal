#!/usr/bin/env python3
# ZV-VOICE-OK V1: answer phone-control confirmations by voice ("موافق" / "لا أوافق").
# Run after phone_control, agent_split and bluetooth_headset patches. Safe to run twice.
PKG = "app/src/main/java/com/zevorix/assistant"
CONTROL = PKG + "/service/ZvControlService.kt"
SESSION = PKG + "/speech/GeminiLiveSession.kt"
MARK = "ZV-VOICE-OK V1"

def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()

def rep(s, old, new):
    if s.count(old) != 1:
        raise SystemExit("%s: anchor found %d times: %r" % (MARK, s.count(old), old[:70]))
    return s.replace(old, new)

HELPERS = '''    // ZV-VOICE-OK V1
    private var onYes: (() -> Unit)? = null
    private val heard = StringBuilder()
    private var askedAt = 0L
    private var voice: android.speech.tts.TextToSpeech? = null
    private val approve = Runnable { onYes?.invoke() }
    private val risky = Regex("دفع|ادفع|شراء|اشتر|حذف|احذف|إرسال|أرسل|تحويل|pay|buy|purchase|delete|send|transfer",
        RegexOption.IGNORE_CASE)

    private fun say(text: String) {
        voice?.shutdown()
        voice = android.speech.tts.TextToSpeech(this) { status ->
            if (status == android.speech.tts.TextToSpeech.SUCCESS) {
                voice?.speak(text, android.speech.tts.TextToSpeech.QUEUE_FLUSH, null, "zv-ok")
            }
        }
    }

    /** Only a whole short answer counts, so ordinary talk never approves anything. */
    fun onSpeech(fragment: String) = main.post {
        if (pending == null || android.os.SystemClock.elapsedRealtime() - askedAt < 1200L) return@post
        heard.append(fragment)
        main.removeCallbacks(approve)
        val said = heard.toString().replace(Regex("[^\\\\p{L} ]"), "").trim().lowercase()
        if (said in setOf("لا", "لا أوافق", "لا اوافق", "ما موافقش", "رفض", "no")) {
            answer("The user refused. Do not retry.")
        } else if (said in setOf("موافق", "أوافق", "اوافق", "نعم موافق", "واخا", "approve", "i approve")) {
            main.postDelayed(approve, 900L) // wait in case the sentence continues
        } else if (said.length > 20) heard.clear()
    }

'''

c = read(CONTROL)
if MARK in c:
    raise SystemExit(0)
s = read(SESSION)
c = rep(c, "    private var pending: ((String) -> Unit)? = null\n",
        "    private var pending: ((String) -> Unit)? = null\n" + HELPERS)
c = rep(c, "        pending = null\n        dialog?.let",
        "        pending = null\n        onYes = null\n        main.removeCallbacks(approve)\n"
        "        voice?.stop()\n        dialog?.let")
c = rep(c, '        button(t("✅ سماح", "✅ Allow")) {\n',
        '        val allow: () -> Unit = {\n')
c = rep(c, '        button(t("❌ رفض", "❌ Deny"))',
        '        button(t("✅ سماح", "✅ Allow"), allow)\n        button(t("❌ رفض", "❌ Deny"))')
c = rep(c, "        pending = done\n        dialog = box\n",
        "        pending = done\n        dialog = box\n"
        "        heard.clear()\n        askedAt = android.os.SystemClock.elapsedRealtime()\n"
        "        onYes = if (risky.containsMatchIn(question)) null else allow // money / delete / send: touch only\n"
        "        say(question)\n")
s = rep(s, '"user_text" -> post { listener.onUserText(m.optString("text")) }',
        '"user_text" -> post {\n'
        '                        com.zevorix.assistant.service.ZvControlService.instance?.onSpeech(m.optString("text"))\n'
        '                        listener.onUserText(m.optString("text"))\n'
        '                    }')
for p, t in ((CONTROL, c), (SESSION, s)):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)
print(">> %s applied" % MARK)
