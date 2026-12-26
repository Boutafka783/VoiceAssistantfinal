# live_bargein_patch.py — المقاطعة بالصوت في المحادثة المباشرة.
# السبب: صوت المساعد كان يُشغَّل على مسار الوسائط (USAGE_ASSISTANT) فلا يعرفه ملغي الصدى،
# فيتعلم الكاشف صدى المساعد العالي كـ«ضجيج» ويطلب من المستخدم صوتاً أعلى منه بـ1.7 مرة.
# الحل: أثناء النطق ندخل وضع الاتصال (MODE_IN_COMMUNICATION) على مكبر الصوت، ونخرج منه قبل الاستماع.
# يُشغَّل بعد كل الـ patches وقبل Gradle. آمن عند تكراره.
PKG = "app/src/main/java/com/zevorix/assistant"
ENGINE = PKG + "/speech/LiveVoiceEngine.kt"
PLAYER = PKG + "/speech/HumanVoicePlayer.kt"
DETECT = PKG + "/speech/BargeInDetector.kt"
MANIFEST = "app/src/main/AndroidManifest.xml"
MARK = "ZV-BARGEIN V3"


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def rep(src, old, new, path):
    if src.count(old) != 1:
        raise RuntimeError("%s: anchor found %d times in %s: %r" % (MARK, src.count(old), path, old.strip()[:70]))
    return src.replace(old, new)


def main():
    if MARK in read(ENGINE):
        print(">> %s already applied" % MARK)
        return
    out = {}

    s = read(ENGINE)
    s = rep(s, "    private var system: TextToSpeech? = null\n",
            "    private var system: TextToSpeech? = null\n"
            "    // " + MARK + "\n"
            "    private var talkAudio = false\n", ENGINE)
    # دوال توجيه الصوت
    s = rep(s, "    private fun stopSpeaking() {\n",
            '''    /** Call-style audio while speaking, so the echo canceller can remove the assistant's voice from the microphone. */
    private fun enterTalkAudio() {
        val am = audio ?: return
        if (talkAudio) return
        // Headphones or Bluetooth connected: keep the normal media path (always audible there, and little echo).
        val external = am.getDevices(AudioManager.GET_DEVICES_OUTPUTS).any {
            it.type == android.media.AudioDeviceInfo.TYPE_WIRED_HEADSET ||
                it.type == android.media.AudioDeviceInfo.TYPE_WIRED_HEADPHONES ||
                it.type == android.media.AudioDeviceInfo.TYPE_USB_HEADSET ||
                it.type == android.media.AudioDeviceInfo.TYPE_BLUETOOTH_A2DP ||
                it.type == android.media.AudioDeviceInfo.TYPE_BLUETOOTH_SCO
        }
        if (external) return
        talkAudio = true
        try {
            am.mode = AudioManager.MODE_IN_COMMUNICATION
            if (android.os.Build.VERSION.SDK_INT >= 31) {
                am.availableCommunicationDevices
                    .firstOrNull { it.type == android.media.AudioDeviceInfo.TYPE_BUILTIN_SPEAKER }
                    ?.let { am.setCommunicationDevice(it) }
            } else {
                @Suppress("DEPRECATION")
                am.isSpeakerphoneOn = true
            }
        } catch (_: Exception) { }
    }

    /** Back to normal audio before the speech recognizer listens. */
    private fun leaveTalkAudio() {
        val am = audio ?: return
        if (!talkAudio) return
        talkAudio = false
        try {
            if (android.os.Build.VERSION.SDK_INT >= 31) {
                am.clearCommunicationDevice()
            } else {
                @Suppress("DEPRECATION")
                am.isSpeakerphoneOn = false
            }
            am.mode = AudioManager.MODE_NORMAL
        } catch (_: Exception) { }
    }

    private fun stopSpeaking() {
''', ENGINE)
    # الدخول قبل النطق
    s = rep(s, '        speaking = true\n        _state.update { it.copy(status = LiveStatus.SPEAKING) }\n',
            '        speaking = true\n        _state.update { it.copy(status = LiveStatus.SPEAKING) }\n'
            '        enterTalkAudio()\n', ENGINE)
    # الخروج: قبل الاستماع، نهاية الدور، نهاية الجلسة، خطأ الرد
    s = rep(s, "        stopSpeaking()\n        muteEarcons()\n",
            "        stopSpeaking()\n        leaveTalkAudio()\n        muteEarcons()\n", ENGINE)
    s = rep(s, "        speaking = false\n        bargeIn.stop()\n",
            "        speaking = false\n        bargeIn.stop()\n        leaveTalkAudio()\n", ENGINE)
    s = rep(s, "        stopSpeaking()\n        recognizer.cancel()\n        recognizer.destroy()\n",
            "        stopSpeaking()\n        leaveTalkAudio()\n        recognizer.cancel()\n        recognizer.destroy()\n", ENGINE)
    s = rep(s, "                    stopSpeaking()\n                    _state.update { it.copy(status = LiveStatus.IDLE) }\n",
            "                    stopSpeaking()\n                    leaveTalkAudio()\n"
            "                    _state.update { it.copy(status = LiveStatus.IDLE) }\n", ENGINE)
    # الصوت البشري وصوت الهاتف على مسار الاتصال
    s = rep(s, "            human.speak(text, _state.value.voiceId, false,\n",
            "            human.voiceCall = talkAudio\n"
            "            human.speak(text, _state.value.voiceId, false,\n", ENGINE)
    s = rep(s, "        tts.setLanguage(AppLanguage.detect(text).locale)\n",
            "        tts.setLanguage(AppLanguage.detect(text).locale)\n"
            "        tts.setAudioAttributes(\n"
            "            android.media.AudioAttributes.Builder()\n"
            "                .setUsage(if (talkAudio) android.media.AudioAttributes.USAGE_VOICE_COMMUNICATION else android.media.AudioAttributes.USAGE_ASSISTANT)\n"
            "                .setContentType(android.media.AudioAttributes.CONTENT_TYPE_SPEECH)\n"
            "                .build()\n"
            "        )\n", ENGINE)
    out[ENGINE] = s

    s = read(PLAYER)
    s = rep(s, "    var sharedReplyId: String? = null\n",
            "    var sharedReplyId: String? = null\n\n"
            "    /** Play on the voice-call path (live conversation only). */\n"
            "    var voiceCall = false\n", PLAYER)
    s = rep(s, ".setUsage(if (alarm) AudioAttributes.USAGE_ALARM else AudioAttributes.USAGE_ASSISTANT)",
            ".setUsage(if (alarm) AudioAttributes.USAGE_ALARM else if (voiceCall) AudioAttributes.USAGE_VOICE_COMMUNICATION else AudioAttributes.USAGE_ASSISTANT)",
            PLAYER)
    out[PLAYER] = s

    # مع إلغاء صدى فعّال يبقى القليل من الصدى: عتبة أقل حساسية للذروة القديمة
    s = read(DETECT)
    for old, new in (("MIN_RMS = 900.0", "MIN_RMS = 800.0"),
                     ("ECHO_FACTOR = 1.7", "ECHO_FACTOR = 1.5"),
                     ("ECHO_DECAY = 0.998", "ECHO_DECAY = 0.995")):
        s = rep(s, old, new, DETECT)
    out[DETECT] = s

    s = read(MANIFEST)
    if "android.permission.MODIFY_AUDIO_SETTINGS" not in s:
        anchor = '<uses-permission android:name="android.permission.RECORD_AUDIO" />'
        s = rep(s, anchor, anchor + '\n    <uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS" />', MANIFEST)
        out[MANIFEST] = s

    for path, text in out.items():   # لا نكتب شيئاً إلا إذا نجحت كل المطابقات
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print(">> %s applied: call-audio path while speaking (echo cancellation), new thresholds" % MARK)


main()
