# bluetooth_headset_patch.py — التحدث مع زيفوركس عبر سماعة البلوتوث.
# 1) أثناء المحادثة (المباشرة والعادية) يُوجَّه الميكروفون والصوت إلى السماعة (SCO / BLE)، ثم يُعاد الوضع العادي.
# 2) زر المساعد في السماعة يشغّل المحادثة في الخلفية، وضغطة ثانية توقفها.
# يُشغَّل بعد كل تعديلات المحادثة (live_bargein / live_gemini / live_bubble). آمن عند تكراره.
PKG = "app/src/main/java/com/zevorix/assistant"
ENGINE = PKG + "/speech/LiveVoiceEngine.kt"
ROUTER = PKG + "/speech/HeadsetRouter.kt"
BUTTON = PKG + "/service/HeadsetButtonActivity.kt"
MANIFEST = "app/src/main/AndroidManifest.xml"
MARK = "ZV-BT-HEADSET V1"

ROUTER_KT = '''package com.zevorix.assistant.speech

import android.content.Context
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.os.Build

// ZV-BT-HEADSET V1
/** Sends the microphone and the voice to a Bluetooth headset while at least one conversation needs it. */
object HeadsetRouter {
    private const val TYPE_BLE = 26 // AudioDeviceInfo.TYPE_BLE_HEADSET (API 31)
    private val owners = HashSet<Any>()

    /** True when the headset is in use for [owner]; false = no headset, the caller keeps its usual audio path. */
    @Suppress("DEPRECATION")
    fun connect(context: Context, owner: Any): Boolean {
        val am = context.getSystemService(AudioManager::class.java) ?: return false
        if (am.mode == AudioManager.MODE_IN_CALL) return false // never touch a real phone call
        return try {
            if (Build.VERSION.SDK_INT >= 31) {
                val device = am.availableCommunicationDevices.firstOrNull {
                    it.type == AudioDeviceInfo.TYPE_BLUETOOTH_SCO || it.type == TYPE_BLE
                }
                if (device == null) { release(context, owner); return false }
                am.mode = AudioManager.MODE_IN_COMMUNICATION
                if (am.communicationDevice?.id != device.id && !am.setCommunicationDevice(device)) {
                    am.mode = AudioManager.MODE_NORMAL
                    return false
                }
            } else {
                val present = am.getDevices(AudioManager.GET_DEVICES_OUTPUTS)
                    .any { it.type == AudioDeviceInfo.TYPE_BLUETOOTH_SCO }
                if (!present || !am.isBluetoothScoAvailableOffCall) { release(context, owner); return false }
                am.mode = AudioManager.MODE_IN_COMMUNICATION
                if (owners.isEmpty()) {
                    am.startBluetoothSco()
                    am.isBluetoothScoOn = true
                }
            }
            owners.add(owner)
            true
        } catch (_: Exception) {
            false
        }
    }

    fun holds(owner: Any): Boolean = owner in owners

    @Suppress("DEPRECATION")
    fun release(context: Context, owner: Any) {
        if (!owners.remove(owner) || owners.isNotEmpty()) return
        val am = context.getSystemService(AudioManager::class.java) ?: return
        try {
            if (Build.VERSION.SDK_INT >= 31) {
                am.clearCommunicationDevice()
            } else {
                am.isBluetoothScoOn = false
                am.stopBluetoothSco()
            }
            am.mode = AudioManager.MODE_NORMAL
        } catch (_: Exception) { }
    }
}
'''

BUTTON_KT = '''package com.zevorix.assistant.service

import android.app.Activity
import android.os.Build
import android.os.Bundle
import android.view.WindowManager

// ZV-BT-HEADSET V1
/** Opened by the headset's voice button: starts Live in the background, or stops it if it is already on. */
class HeadsetButtonActivity : Activity() {
    private var done = false

    @Suppress("DEPRECATION")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= 27) setShowWhenLocked(true)
        else window.addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED)
    }

    override fun onResume() {
        super.onResume()
        if (done) return
        done = true
        if (LiveBackground.isOn()) {
            LiveBackground.stop(this)
        } else if (!LiveBackground.start(this)) {
            // No microphone permission yet: open the app so the user can grant it.
            packageManager.getLaunchIntentForPackage(packageName)?.let { startActivity(it) }
        }
        finish()
    }
}
'''

ACTIVITY_XML = '''        <activity android:name=".service.HeadsetButtonActivity" android:exported="true" android:excludeFromRecents="true" android:taskAffinity="" android:theme="@android:style/Theme.Translucent.NoTitleBar">
            <intent-filter>
                <action android:name="android.intent.action.VOICE_COMMAND" />
                <category android:name="android.intent.category.DEFAULT" />
            </intent-filter>
            <intent-filter>
                <action android:name="android.speech.action.VOICE_SEARCH_HANDS_FREE" />
                <category android:name="android.intent.category.DEFAULT" />
            </intent-filter>
        </activity>
'''


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def rep(src, old, new):
    if src.count(old) != 1:
        raise RuntimeError("%s: anchor found %d times: %r" % (MARK, src.count(old), old.strip()[:70]))
    return src.replace(old, new)


def main():
    s = read(ENGINE)
    if MARK in s:
        print(">> %s already applied" % MARK)
        return
    # فتح السماعة قبل المحادثة المباشرة
    s = rep(s, "        val am = audio ?: return\n        if (talkAudio) return\n",
            "        val am = audio ?: return\n"
            "        // " + MARK + "\n"
            "        if (HeadsetRouter.connect(app, this)) { talkAudio = true; return }\n"
            "        if (talkAudio) return\n")
    # لا تُغلق السماعة بين الاستماع والنطق
    s = rep(s, "        if (!talkAudio) return\n        talkAudio = false\n",
            "        if (!talkAudio || HeadsetRouter.holds(this)) return\n        talkAudio = false\n")
    # الوضع العادي (التعرف على الكلام)
    s = rep(s, "        leaveTalkAudio()\n        muteEarcons()\n",
            "        leaveTalkAudio()\n"
            "        if (HeadsetRouter.connect(app, this)) talkAudio = true\n"
            "        muteEarcons()\n")
    # إغلاق السماعة عند إنهاء المحادثة أو توقفها
    s = rep(s, "        stopSpeaking()\n        leaveTalkAudio()\n        recognizer.cancel()\n",
            "        stopSpeaking()\n        HeadsetRouter.release(app, this)\n"
            "        leaveTalkAudio()\n        recognizer.cancel()\n")
    s = rep(s, "    private fun rest() {\n",
            "    private fun rest() {\n"
            "        HeadsetRouter.release(app, this)\n"
            "        leaveTalkAudio()\n")

    m = read(MANIFEST)
    if "HeadsetButtonActivity" not in m:
        m = rep(m, "    </application>", ACTIVITY_XML + "    </application>")

    # لا نكتب شيئاً إلا بعد نجاح كل المطابقات
    write(ROUTER, ROUTER_KT)
    write(BUTTON, BUTTON_KT)
    write(MANIFEST, m)
    write(ENGINE, s)
    print(">> %s applied: headset mic + audio, headset voice button" % MARK)


# ---------------- ZV-WAKE-SILENT V1: استدعاء صوتي تلقائي صامت، حتى والهاتف مقفل ----------------
WAKE = PKG + "/service/WakeWordService.kt"
HF = PKG + "/service/HandsFreeSession.kt"
MAIN_ACT = PKG + "/MainActivity.kt"

WAKE_HELPERS = '''    // ZV-WAKE-SILENT V1
    private val audioManager by lazy { getSystemService(android.media.AudioManager::class.java) }
    private val muted = ArrayList<Int>()
    private val unmuteRunnable = Runnable { unmuteBeeps() }
    private var wakeLock: android.os.PowerManager.WakeLock? = null

    /** Hides the recognizer's start / stop beeps for a moment. */
    private fun muteBeeps() {
        val am = audioManager ?: return
        for (stream in intArrayOf(android.media.AudioManager.STREAM_MUSIC,
                android.media.AudioManager.STREAM_SYSTEM, android.media.AudioManager.STREAM_NOTIFICATION)) {
            try {
                if (stream !in muted && !am.isStreamMute(stream)) {
                    am.adjustStreamVolume(stream, android.media.AudioManager.ADJUST_MUTE, 0)
                    muted.add(stream)
                }
            } catch (_: Exception) { }
        }
        handler.removeCallbacks(unmuteRunnable)
        handler.postDelayed(unmuteRunnable, 1500L)
    }

    private fun unmuteBeeps() {
        handler.removeCallbacks(unmuteRunnable)
        for (stream in muted) {
            try { audioManager?.adjustStreamVolume(stream, android.media.AudioManager.ADJUST_UNMUTE, 0) } catch (_: Exception) { }
        }
        muted.clear()
    }

    /** Music or a call has priority: give back the headset and wait. */
    private fun audioBusy(): Boolean {
        val am = audioManager ?: return false
        return am.isMusicActive || am.mode == android.media.AudioManager.MODE_IN_CALL ||
            am.mode == android.media.AudioManager.MODE_RINGTONE
    }

    /** Keeps the processor awake so listening continues with the screen locked. */
    private fun holdAwake() {
        try {
            val lock = wakeLock ?: getSystemService(android.os.PowerManager::class.java)
                ?.newWakeLock(android.os.PowerManager.PARTIAL_WAKE_LOCK, "zevorix:wake")
                ?.also { it.setReferenceCounted(false); wakeLock = it }
            lock?.acquire(60_000L)
        } catch (_: Exception) { }
    }

    private fun releaseAudio() {
        unmuteBeeps()
        com.zevorix.assistant.speech.HeadsetRouter.release(this, this)
        try { wakeLock?.takeIf { it.isHeld }?.release() } catch (_: Exception) { }
    }

    private fun startListening() {
        if (destroyed || paused) return
        holdAwake()
        if (audioBusy()) {
            com.zevorix.assistant.speech.HeadsetRouter.release(this, this)
            handler.postDelayed(restartRunnable, 3000L)
            return
        }
        com.zevorix.assistant.speech.HeadsetRouter.connect(this, this)
        muteBeeps()
'''


def wake():
    w = read(WAKE)
    if "ZV-WAKE-SILENT V1" in w:
        print(">> ZV-WAKE-SILENT V1 already applied")
        return
    w = rep(w, "    private fun startListening() {\n        if (destroyed || paused) return\n", WAKE_HELPERS)
    w = rep(w, "override fun onEndOfSpeech() {}", "override fun onEndOfSpeech() { muteBeeps() }")
    w = rep(w, "        override fun onResults(results: Bundle?) {\n",
            "        override fun onResults(results: Bundle?) {\n            muteBeeps()\n")
    w = rep(w, "        override fun onError(error: Int) {\n",
            "        override fun onError(error: Int) {\n            muteBeeps()\n")
    w = rep(w, "        paused = true\n        handler.removeCallbacks(restartRunnable)\n        destroyRecognizer()\n",
            "        paused = true\n        handler.removeCallbacks(restartRunnable)\n        destroyRecognizer()\n        releaseAudio()\n")
    w = rep(w, "        destroyRecognizer()\n        _running.value = false\n",
            "        destroyRecognizer()\n        releaseAudio()\n        _running.value = false\n")
    w = rep(w, '"يا زيفوريكس")', '"يا زيفوريكس", "talk to me")')
    # كل عبارة استدعاء تبدأ المحادثة في الخلفية (تعمل والشاشة مقفلة)
    w = rep(w, "val firstQuery = HandsFreeSession.queryAfterKeyword(heard) ?: return false",
            'val firstQuery = HandsFreeSession.queryAfterKeyword(heard) ?: ""')
    # تشغيل تلقائي بعد منح إذن الميكروفون
    w = rep(w, "override fun onActivityResumed(activity: Activity) {}",
            "override fun onActivityResumed(activity: Activity) { startIfEnabled(activity.applicationContext) }")

    h = read(HF)
    h = rep(h, 'Regex("(?<![\\\\p{L}])حد[ثت]ني(?![\\\\p{L}])")',
            'Regex("(?<![\\\\p{L}])(?:حد[ثت]ني|talk to me|(?:يا|هيا) ?مساعد|hey assistant|(?:hey )?zevorix|(?:يا )?زيفوري?كس)(?![\\\\p{L}])")')
    h = rep(h, "    private fun beep() {\n", "    private fun beep() {\n        if (true) return // ZV-WAKE-SILENT V1: no sounds\n")

    a = read(MAIN_ACT)
    a = rep(a, "        super.onCreate(savedInstanceState)\n",
            "        super.onCreate(savedInstanceState)\n"
            "        // ZV-WAKE-SILENT V1: the wake word is on by default, so ask for the microphone at first launch\n"
            "        if (savedInstanceState == null && !WakeWordServiceAccess.hasMic(this)) {\n"
            "            requestPermissions(arrayOf(android.Manifest.permission.RECORD_AUDIO), 4711)\n"
            "        }\n")
    a = a.replace("!WakeWordServiceAccess.hasMic(this)",
                  "!com.zevorix.assistant.service.WakeWordService.hasMicPermission(this)")

    write(WAKE, w)
    write(HF, h)
    write(MAIN_ACT, a)
    print(">> ZV-WAKE-SILENT V1 applied: silent automatic wake word")


# ---------------- ZV-WAKE-ALWAYS V1: مفعّل دائماً، بلا زر في الإعدادات ----------------
def always_on():
    screen = PKG + "/ui/MainScreen.kt"
    guide = PKG + "/ui/GuideContent.kt"
    s = read(screen)
    w = read(WAKE)
    if "ZV-WAKE-ALWAYS V1" in w:
        print(">> ZV-WAKE-ALWAYS V1 already applied")
        return
    # حذف عنصر «الاستدعاء الصوتي» من قائمة الإعدادات
    label = s.index('tr("الاستدعاء الصوتي", "Wake word")')
    start = s.rfind("DropdownMenuItem(", 0, label)
    start = s.rfind("\n", 0, start) + 1
    end = s.index("HorizontalDivider()", label)
    end = s.rfind("\n", 0, end) + 1
    if s[start:end].count("DropdownMenuItem(") != 1:
        raise RuntimeError("ZV-WAKE-ALWAYS V1: unexpected menu layout")
    s = s[:start] + s[end:]
    s = rep(s, "if (securityEnabled || wakeWordEnabled) {", "if (securityEnabled) {")
    # تجاهل أي إيقاف محفوظ سابقاً
    w = rep(w, "_enabled.value = prefs(context).getBoolean(KEY_ENABLED, true)",
            "_enabled.value = true // ZV-WAKE-ALWAYS V1")
    g = read(guide)
    g = g.replace("أو فعّل «الاستدعاء الصوتي» من الإعدادات وقل «يا مساعد»", "أو قل «حدثني» والتطبيق في الخلفية")
    g = g.replace("or turn on 'Wake word' in Settings and say 'hey assistant'", "or say 'talk to me' while the app is in the background")
    write(screen, s)
    write(WAKE, w)
    write(guide, g)
    print(">> ZV-WAKE-ALWAYS V1 applied: wake word always on, menu switch removed")



# ---------------- ZV-BT-TAP V1: لمستان على السماعة = «حدثني» (اللايف، حتى والهاتف مقفل) ----------------
TAP_HELPERS = '''    // ZV-BT-TAP V1
    private var mediaSession: android.media.session.MediaSession? = null
    private var silence: android.media.AudioTrack? = null
    private var lastTap = 0L

    /** Android sends headset taps to the last app that played audio, so play a short silence. */
    private fun claimHeadsetButtons() {
        try {
            silence?.release()
            val track = android.media.AudioTrack(
                android.media.AudioAttributes.Builder()
                    .setUsage(android.media.AudioAttributes.USAGE_MEDIA).build(),
                android.media.AudioFormat.Builder()
                    .setEncoding(android.media.AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(8000)
                    .setChannelMask(android.media.AudioFormat.CHANNEL_OUT_MONO).build(),
                8000, android.media.AudioTrack.MODE_STATIC, android.media.AudioManager.AUDIO_SESSION_ID_GENERATE)
            track.write(ByteArray(8000), 0, 8000)
            track.play()
            silence = track
        } catch (_: Exception) { }
    }

    private fun startHeadsetTaps() {
        try {
            val media = android.media.session.MediaSession(this, "zevorix-taps")
            media.setCallback(object : android.media.session.MediaSession.Callback() {
                override fun onMediaButtonEvent(mediaButtonIntent: Intent): Boolean {
                    @Suppress("DEPRECATION")
                    val key = mediaButtonIntent.getParcelableExtra<android.view.KeyEvent>(Intent.EXTRA_KEY_EVENT)
                        ?: return false
                    if (key.action != android.view.KeyEvent.ACTION_DOWN || key.repeatCount > 0) return true
                    when (key.keyCode) {
                        // most earbuds send "next" for a double tap
                        android.view.KeyEvent.KEYCODE_MEDIA_NEXT -> onDoubleTap()
                        // others send two single clicks
                        android.view.KeyEvent.KEYCODE_HEADSETHOOK,
                        android.view.KeyEvent.KEYCODE_MEDIA_PLAY,
                        android.view.KeyEvent.KEYCODE_MEDIA_PAUSE,
                        android.view.KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE -> {
                            val now = android.os.SystemClock.elapsedRealtime()
                            if (now - lastTap < 700L) { lastTap = 0L; onDoubleTap() } else lastTap = now
                        }
                        else -> return false
                    }
                    return true
                }
            }, handler)
            media.setPlaybackState(android.media.session.PlaybackState.Builder()
                .setActions(android.media.session.PlaybackState.ACTION_PLAY or
                    android.media.session.PlaybackState.ACTION_PAUSE or
                    android.media.session.PlaybackState.ACTION_PLAY_PAUSE or
                    android.media.session.PlaybackState.ACTION_SKIP_TO_NEXT)
                .setState(android.media.session.PlaybackState.STATE_PLAYING, 0L, 1f)
                .build())
            media.isActive = true
            mediaSession = media
            claimHeadsetButtons()
        } catch (_: Exception) { }
    }

    private fun stopHeadsetTaps() {
        try { mediaSession?.release() } catch (_: Exception) { }
        try { silence?.release() } catch (_: Exception) { }
        mediaSession = null
        silence = null
    }

    /** Starts the Live conversation like «حدثني»; a second double tap ends it. */
    private fun onDoubleTap() {
        val running = session
        if (running != null) {
            running.cancel()
            session = null
            claimHeadsetButtons()
            resumeListening()
        } else if (visibleActivities == 0 && !micBusy) {
            startHandsFree("حدثني")
        }
    }

'''


def taps():
    w = read(WAKE)
    if "ZV-BT-TAP V1" in w:
        print(">> ZV-BT-TAP V1 already applied")
        return
    w = rep(w, "    private var session: HandsFreeSession? = null\n",
            TAP_HELPERS + "    private var session: HandsFreeSession? = null\n")
    w = rep(w, "        instance = this\n        _running.value = true\n",
            "        instance = this\n        _running.value = true\n        startHeadsetTaps()\n")
    w = rep(w, "        destroyed = true\n        instance = null\n",
            "        destroyed = true\n        instance = null\n        stopHeadsetTaps()\n")
    w = rep(w, "            session = null\n            resumeListening()\n        }\n        session = s\n",
            "            session = null\n            claimHeadsetButtons()\n            resumeListening()\n        }\n        session = s\n")
    # لا نُبقي قناة المكالمة مفتوحة أثناء الانتظار: عندها لا تصل لمسات السماعة
    w = rep(w, "        com.zevorix.assistant.speech.HeadsetRouter.connect(this, this)\n        muteBeeps()\n",
            "        muteBeeps()\n")
    write(WAKE, w)
    print(">> ZV-BT-TAP V1 applied: headset double tap starts / stops Live")



# ---------------- ZV-LIVE-CHAT V1: اللايف ودردشة التطبيق محادثة واحدة ----------------
BRIDGE_KT = '''package com.zevorix.assistant.data

import android.content.Context
import com.zevorix.assistant.data.models.Message

// ZV-LIVE-CHAT V1
/** Shares one conversation between Live and the chat. Called on the main thread. */
object LiveChatBridge {
    /** Set while the chat's ViewModel is alive: it owns the conversation then. */
    var onTurn: ((String, String) -> Unit)? = null
    var currentChat: (() -> List<Message>)? = null

    private fun newest(history: ChatHistoryManager) = history.getAllSessions().maxByOrNull { it.timestamp }

    /** The last messages as (role, text), alternating and starting with the user. */
    fun recent(context: Context): List<Pair<String, String>> {
        var messages = currentChat?.invoke().orEmpty()
        if (messages.isEmpty() && currentChat == null) {
            val history = ChatHistoryManager(context)
            messages = newest(history)?.let { history.loadMessages(it.id) }.orEmpty()
        }
        val out = ArrayList<Pair<String, String>>()
        for (m in messages.filter { !it.isPlaceholder && it.text.isNotBlank() }.takeLast(8)) {
            val role = if (m.isUser) "user" else "model"
            val text = m.text.take(600)
            if (out.isEmpty() && role != "user") continue
            if (out.isNotEmpty() && out.last().first == role) {
                out[out.lastIndex] = role to (out.last().second + "\\n" + text)
            } else out.add(role to text)
        }
        return out
    }

    fun record(context: Context, user: String, reply: String) {
        if (user.isBlank() && reply.isBlank()) return
        onTurn?.let { it(user, reply); return }
        // No chat screen in this process: append to the newest saved chat.
        try {
            val history = ChatHistoryManager(context)
            val last = newest(history)
            val messages = ArrayList(last?.let { history.loadMessages(it.id) }.orEmpty())
            var id = (messages.maxOfOrNull { it.id } ?: 0L) + 1
            if (user.isNotBlank()) messages.add(Message(id = id++, text = user, isUser = true))
            if (reply.isNotBlank()) messages.add(Message(id = id, text = reply, isUser = false))
            history.saveSession(last?.title ?: user.ifBlank { reply }.take(40), messages, last?.id)
        } catch (_: Exception) { }
    }
}
'''

VM_LINK = '''    // ZV-LIVE-CHAT V1
    init {
        com.zevorix.assistant.data.LiveChatBridge.currentChat = { repository.messages.value }
        com.zevorix.assistant.data.LiveChatBridge.onTurn = { user, reply -> addLiveTurn(user, reply) }
    }

    /** Waits while a typed answer is still streaming, so the two never overwrite each other. */
    private fun addLiveTurn(user: String, reply: String) {
        viewModelScope.launch {
            while (_uiState.value.status == AssistantStatus.PROCESSING) kotlinx.coroutines.delay(500L)
            if (user.isNotBlank()) repository.addUserMessage(user)
            if (reply.isNotBlank()) repository.addAssistantMessage(reply)
            ai.restoreHistory(
                repository.messages.value.filter { !it.isPlaceholder && it.text.isNotBlank() }
                    .map { (if (it.isUser) "user" else "model") to it.text }
            )
            saveCurrentSession()
        }
    }

    override fun onCleared() {
        com.zevorix.assistant.data.LiveChatBridge.currentChat = null
        com.zevorix.assistant.data.LiveChatBridge.onTurn = null
'''


def chat_link():
    vm_path = PKG + "/viewmodel/MainViewModel.kt"
    e = read(ENGINE)
    if "ZV-LIVE-CHAT V1" in e:
        print(">> ZV-LIVE-CHAT V1 already applied")
        return
    record = "com.zevorix.assistant.data.LiveChatBridge.record(app, %s, %s)"
    # اللايف يبدأ من حيث توقفت الدردشة
    e = rep(e, "        if (startLive(firstQuery)) return\n",
            "        // ZV-LIVE-CHAT V1\n"
            "        history.clear()\n"
            "        history.addAll(com.zevorix.assistant.data.LiveChatBridge.recent(app))\n"
            "        if (startLive(firstQuery)) return\n")
    # حفظ كل سؤال ورد: الوضع العادي، المقاطعة، المحادثة الفورية
    e = rep(e, "                    history.add(\"model\" to tidy(result.text))\n",
            "                    history.add(\"model\" to tidy(result.text))\n"
            "                    " + record % ("text", "tidy(result.text)") + "\n")
    e = rep(e, "            history.add(\"model\" to (if (said.isBlank()) \"...\" else said))\n",
            "            history.add(\"model\" to (if (said.isBlank()) \"...\" else said))\n"
            "            " + record % ("lastUser", "said") + "\n")
    e = rep(e, "        if (reply.isNotEmpty()) history.add(\"model\" to reply)\n",
            "        if (reply.isNotEmpty()) history.add(\"model\" to reply)\n"
            "        " + record % ("said", "reply") + "\n")
    v = read(vm_path)
    v = rep(v, "    override fun onCleared() {\n", VM_LINK)
    write(PKG + "/data/LiveChatBridge.kt", BRIDGE_KT)
    write(vm_path, v)
    write(ENGINE, e)
    print(">> ZV-LIVE-CHAT V1 applied: Live and chat share one conversation")


main()
wake()
always_on()
taps()
chat_link()
