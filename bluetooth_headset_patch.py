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


main()
wake()
