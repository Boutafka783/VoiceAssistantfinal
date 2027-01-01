# live_gemini_patch.py — يربط المحادثة المباشرة بوسيط Gemini Live (‎/api/live) مع رجوع تلقائي للمحرك القديم.
# يُشغَّل بعد live_bargein_patch.py مباشرة (يستعمل enterTalkAudio/leaveTalkAudio منه) وقبل Gradle.
PKG = "app/src/main/java/com/zevorix/assistant"
ENGINE = PKG + "/speech/LiveVoiceEngine.kt"
SESSION = PKG + "/speech/GeminiLiveSession.kt"
MARK = "ZV-GEMINI-LIVE V1"

SESSION_KT = r'''package com.zevorix.assistant.speech

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioAttributes
import android.media.AudioDeviceInfo
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.media.audiofx.NoiseSuppressor
import android.os.Handler
import android.os.Looper
import android.util.Log
import com.zevorix.assistant.BuildConfig
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString
import okio.ByteString.Companion.toByteString
import org.json.JSONObject

/**
 * One full-duplex conversation with the server's Gemini Live relay (/api/live).
 * Microphone: PCM 16 kHz sent all the time; the server detects speech and interruptions.
 * Speaker: PCM 24 kHz played as it arrives, dropped at once on "interrupted".
 * All [Listener] calls arrive on the main thread, and none arrive after [close].
 */
class GeminiLiveSession(context: Context, private val callAudio: Boolean, private val listener: Listener) {

    interface Listener {
        fun onReady()
        fun onUserText(delta: String)
        fun onAssistantText(delta: String)
        fun onSpeaking(speaking: Boolean)
        fun onInterrupted()
        fun onTurnComplete()
        fun onGoAway()
        /** The session is over and already closed. [code] is the server's error code or "network". */
        fun onFailed(code: String, wasReady: Boolean)
    }

    private val app = context.applicationContext
    private val main = Handler(Looper.getMainLooper())
    private val http = OkHttpClient.Builder().addInterceptor(com.zevorix.assistant.ServerFailoverInterceptor())
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(0, TimeUnit.SECONDS)
        .pingInterval(20, TimeUnit.SECONDS)
        .build()

    @Volatile private var closed = false
    @Volatile private var ready = false
    @Volatile private var speaking = false
    @Volatile private var dropping = false
    @Volatile private var generating = false
    @Volatile private var epoch = 0
    private var socket: WebSocket? = null
    private val playQueue = LinkedBlockingQueue<ByteArray>()

    private val connectTimeout = Runnable { fail("connect_timeout") }

    fun connect(licenseKey: String, deviceId: String, voiceId: String, context: String) {
        val raw = BuildConfig.VIDEO_SERVER_URL.trim()
        val base = (if (raw.isBlank()) "https://voiceassistantfinal.enzonic.dev"
            else if (raw.startsWith("http://") || raw.startsWith("https://")) raw else "https://$raw")
            .replace("/api/generate-video", "").removeSuffix("/api").trimEnd('/')
        val start = JSONObject()
            .put("type", "start").put("licenseKey", licenseKey).put("deviceId", deviceId).put("voiceId", voiceId)
        if (context.isNotBlank()) start.put("persona", context)

        main.postDelayed(connectTimeout, 20_000L)
        socket = http.newWebSocket(Request.Builder().url("$base/api/live").build(), object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                webSocket.send(start.toString())
            }

            override fun onMessage(webSocket: WebSocket, bytes: ByteString) {
                generating = true
                if (!closed && !dropping) playQueue.offer(bytes.toByteArray())
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                val m = try { JSONObject(text) } catch (_: Exception) { return }
                when (m.optString("type")) {
                    "ready" -> {
                        ready = true
                        main.removeCallbacks(connectTimeout)
                        startAudio()
                        post { listener.onReady() }
                    }
                    "user_text" -> post { listener.onUserText(m.optString("text")) }
                    "assistant_text" -> post { if (!dropping) listener.onAssistantText(m.optString("text")) }
                    "interrupted" -> {
                        flushPlayback()
                        dropping = false
                        generating = false
                        post { listener.onInterrupted() }
                    }
                    "generation_complete" -> generating = false
                    "turn_complete" -> {
                        generating = false
                        dropping = false
                        post { listener.onTurnComplete() }
                    }
                    "go_away" -> post { listener.onGoAway() }
                    "error" -> fail(m.optString("code", "error"))
                }
            }

            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) { fail("closed") }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                Log.w(TAG, "socket failure: ${t.message}")
                fail("network")
            }
        })
    }

    fun sendText(text: String) {
        socket?.send(JSONObject().put("type", "text").put("text", text).toString())
    }

    /** The microphone button while the assistant talks: silence the rest of this reply. */
    fun skipReply() {
        dropping = generating
        flushPlayback()
    }

    fun close() {
        if (closed) return
        closed = true
        main.removeCallbacksAndMessages(null)
        playQueue.clear()
        try { socket?.send("{\"type\":\"stop\"}") } catch (_: Exception) { }
        try { socket?.close(1000, "bye") } catch (_: Exception) { }
        socket = null
    }

    private fun post(block: () -> Unit) {
        main.post { if (!closed) block() }
    }

    private fun fail(code: String) {
        main.post {
            if (closed) return@post
            val wasReady = ready
            close()
            listener.onFailed(code, wasReady)
        }
    }

    private fun flushPlayback() {
        epoch++
        playQueue.clear()
    }

    private fun setSpeaking(on: Boolean) {
        if (speaking == on) return
        speaking = on
        post { listener.onSpeaking(on) }
    }

    private fun startAudio() {
        Thread({ playLoop() }, "live-play").apply { isDaemon = true }.start()
        Thread({ micLoop() }, "live-mic").apply { isDaemon = true }.start()
    }

    private fun hasHeadset(): Boolean =
        app.getSystemService(AudioManager::class.java)?.getDevices(AudioManager.GET_DEVICES_OUTPUTS)?.any {
            it.type == AudioDeviceInfo.TYPE_WIRED_HEADSET || it.type == AudioDeviceInfo.TYPE_WIRED_HEADPHONES ||
                it.type == AudioDeviceInfo.TYPE_USB_HEADSET || it.type == AudioDeviceInfo.TYPE_BLUETOOTH_SCO ||
                it.type == AudioDeviceInfo.TYPE_BLUETOOTH_A2DP
        } == true

    @SuppressLint("MissingPermission")
    private fun micLoop() {
        var record: AudioRecord? = null
        var echo: AcousticEchoCanceler? = null
        var noise: NoiseSuppressor? = null
        try {
            val min = AudioRecord.getMinBufferSize(16000, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
            record = AudioRecord(MediaRecorder.AudioSource.VOICE_COMMUNICATION, 16000,
                AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, maxOf(min, 6400))
            if (record.state != AudioRecord.STATE_INITIALIZED) { fail("mic"); return }
            if (AcousticEchoCanceler.isAvailable()) {
                echo = AcousticEchoCanceler.create(record.audioSessionId)?.also { it.enabled = true }
            }
            if (NoiseSuppressor.isAvailable()) {
                noise = NoiseSuppressor.create(record.audioSessionId)?.also { it.enabled = true }
            }
            // No echo canceller on a loudspeaker: the assistant would interrupt itself, so send silence while it talks.
            val halfDuplex = echo == null && !hasHeadset()
            record.startRecording()
            val frame = ByteArray(1280) // 40 ms
            while (!closed) {
                val n = record.read(frame, 0, frame.size)
                if (n < 0) { fail("mic"); break }
                if (n == 0) continue
                val ws = socket ?: break
                if (ws.queueSize() > 256 * 1024) continue // slow network: drop instead of lagging behind
                val data = if (halfDuplex && speaking) ByteArray(n) else frame.copyOf(n)
                ws.send(data.toByteString())
            }
        } catch (e: Exception) {
            Log.w(TAG, "microphone: ${e.message}")
            fail("mic")
        } finally {
            try { record?.stop() } catch (_: Exception) { }
            try { echo?.release() } catch (_: Exception) { }
            try { noise?.release() } catch (_: Exception) { }
            try { record?.release() } catch (_: Exception) { }
        }
    }

    private fun playLoop() {
        var track: AudioTrack? = null
        try {
            val min = AudioTrack.getMinBufferSize(24000, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)
            val t = AudioTrack.Builder()
                .setAudioAttributes(AudioAttributes.Builder()
                    .setUsage(if (callAudio) AudioAttributes.USAGE_VOICE_COMMUNICATION else AudioAttributes.USAGE_ASSISTANT)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
                .setAudioFormat(AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(24000)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
                .setBufferSizeInBytes(maxOf(min, 9600))
                .setTransferMode(AudioTrack.MODE_STREAM)
                .build()
            track = t
            t.play()
            var seen = epoch
            var written = 0L
            var idle = 0
            while (!closed) {
                val pcm = playQueue.poll(50, TimeUnit.MILLISECONDS)
                if (seen != epoch) {
                    seen = epoch
                    t.pause(); t.flush(); t.play()
                    written = 0L
                    setSpeaking(false)
                }
                if (pcm == null) {
                    if (speaking) {
                        idle++
                        val head = t.playbackHeadPosition.toLong() and 0xFFFFFFFFL
                        // played everything (or the device never starts such a short tail): back to listening
                        if ((head >= written && idle >= 6) || idle >= 30) setSpeaking(false)
                    }
                    continue
                }
                idle = 0
                setSpeaking(true)
                var offset = 0
                while (offset < pcm.size && !closed && seen == epoch) {
                    val w = t.write(pcm, offset, minOf(960, pcm.size - offset)) // 20 ms: an interruption cuts at once
                    if (w <= 0) break
                    offset += w
                    written += w / 2
                }
            }
        } catch (e: Exception) {
            Log.w(TAG, "playback: ${e.message}")
            fail("playback")
        } finally {
            try { track?.stop() } catch (_: Exception) { }
            try { track?.release() } catch (_: Exception) { }
        }
    }

    private companion object {
        const val TAG = "GeminiLive"
    }
}
'''

ENGINE_METHODS = r'''    // ------------------------------------------------------------------ Gemini Live (natural full-duplex conversation)

    /** True when the Live relay is being used; false = the caller continues with the classic engine. */
    private fun startLive(firstQuery: String): Boolean {
        if (liveDisabled) return false
        if (live != null) return true
        if (androidx.core.content.ContextCompat.checkSelfPermission(app, android.Manifest.permission.RECORD_AUDIO)
            != android.content.pm.PackageManager.PERMISSION_GRANTED) return false
        val key = com.zevorix.assistant.data.LicenseManager.getRequestKey()
        val device = com.zevorix.assistant.data.CreditsManager.currentDeviceId()
        if (key.isBlank() || device.isBlank()) return false

        recognizer.cancel()
        stopSpeaking()
        unmuteEarcons()
        enterTalkAudio()
        turnDone = true
        _state.update { it.copy(status = LiveStatus.THINKING, partial = "", humanOk = true,
            notice = language.tr("جارٍ الاتصال…", "Connecting…")) }

        var pendingFirst = firstQuery
        var session: GeminiLiveSession? = null
        fun current() = active && session != null && session === live
        val created = GeminiLiveSession(app, talkAudio, object : GeminiLiveSession.Listener {
            override fun onReady() {
                if (!current()) return
                lastActivity = android.os.SystemClock.elapsedRealtime()
                _state.update { it.copy(status = LiveStatus.LISTENING, notice = "") }
                if (pendingFirst.isNotBlank()) {
                    liveUser.setLength(0); liveUser.append(pendingFirst)
                    liveReply.setLength(0)
                    turnDone = false
                    userChecked = true
                    session?.sendText(pendingFirst)
                    pendingFirst = ""
                }
                main.removeCallbacks(liveIdle)
                main.postDelayed(liveIdle, 5_000L)
            }

            override fun onUserText(delta: String) {
                if (!current()) return
                newTurnIfNeeded()
                lastActivity = android.os.SystemClock.elapsedRealtime()
                liveUser.append(delta)
                val said = liveUser.toString().trim()
                _state.update { it.copy(userText = said, partial = said) }
            }

            override fun onAssistantText(delta: String) {
                if (!current() || checkUser()) return
                newTurnIfNeeded()
                liveReply.append(delta)
                _state.update { it.copy(replyText = tidy(liveReply.toString()), partial = "") }
            }

            override fun onSpeaking(speaking: Boolean) {
                if (!current() || (speaking && checkUser())) return
                lastActivity = android.os.SystemClock.elapsedRealtime()
                _state.update { it.copy(status = if (speaking) LiveStatus.SPEAKING else LiveStatus.LISTENING) }
            }

            override fun onInterrupted() {
                if (!current()) return
                closeTurn()
                _state.update { it.copy(status = LiveStatus.LISTENING) }
            }

            override fun onTurnComplete() {
                if (!current() || checkUser()) return
                liveRetries = 0
                closeTurn()
                if (renewAfterTurn) {
                    renewAfterTurn = false
                    stopLive()
                    main.postDelayed({ if (active && live == null) startListening() }, 1_500L)
                }
            }

            override fun onGoAway() { renewAfterTurn = true }

            override fun onFailed(code: String, wasReady: Boolean) {
                if (!current()) return
                stopLive()
                if (code == "max_duration" && !persistent) {
                    rest()
                } else if (wasReady && liveRetries < 2 && code != "out_of_credits") {
                    liveRetries++
                    _state.update { it.copy(status = LiveStatus.THINKING) }
                    main.postDelayed({ if (active && live == null) startListening() }, 800L)
                } else {
                    // Not available (server, licence, network, microphone): the classic engine takes over.
                    liveDisabled = true
                    if (pendingFirst.isNotBlank()) handleUtterance(pendingFirst) else startListening()
                    notice(language.tr("المحادثة الفورية غير متاحة الآن ($code)، تحوّلت للوضع العادي.",
                        "Instant conversation isn't available ($code); using the classic mode."))
                }
            }
        })
        session = created
        live = created
        val past = history.takeLast(8).joinToString("\n") { (role, text) -> "$role: ${text.take(300)}" }
        created.connect(key, device, _state.value.voiceId,
            if (past.isBlank()) "" else "Earlier in this conversation (context only):\n$past")
        return true
    }

    private fun newTurnIfNeeded() {
        if (!turnDone) return
        turnDone = false
        userChecked = false
        liveUser.setLength(0)
        liveReply.setLength(0)
        _state.update { it.copy(replyText = "") }
    }

    /** Lets the owner consume what was said (for example «stop»). True = the session was taken over. */
    private fun checkUser(): Boolean {
        if (userChecked) return false
        val said = liveUser.toString().trim()
        if (said.isEmpty()) return false
        // Captions arrive in pieces: keep checking until the whole command is there.
        userChecked = interceptUtterance?.invoke(said) == true
        return userChecked
    }

    private fun closeTurn() {
        if (turnDone) return
        turnDone = true
        val said = liveUser.toString().trim()
        val reply = tidy(liveReply.toString())
        if (said.isNotEmpty()) history.add("user" to said)
        if (reply.isNotEmpty()) history.add("model" to reply)
        while (history.size > 16) history.removeAt(0)
    }

    private fun stopLive() {
        main.removeCallbacks(liveIdle)
        val session = live ?: return
        closeTurn()
        live = null
        session.close()
        leaveTalkAudio()
    }

    private fun rest() {
        _state.update { it.copy(status = LiveStatus.IDLE, partial = "") }
        val owner = onRest
        if (owner != null) owner() else notice(language.tr("اضغط الميكروفون لنكمل الحديث.", "Tap the microphone to continue."))
    }

'''


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def rep(src, old, new):
    if src.count(old) != 1:
        raise RuntimeError("%s: anchor found %d times: %r" % (MARK, src.count(old), old.strip()[:70]))
    return src.replace(old, new)


def main():
    s = read(ENGINE)
    if MARK in s:
        print(">> %s already applied" % MARK)
        return
    if "ZV-BARGEIN V3" not in s:
        raise RuntimeError(MARK + ": run live_bargein_patch.py first")

    s = rep(s, "    private var talkAudio = false\n",
            "    private var talkAudio = false\n"
            "    // " + MARK + "\n"
            "    private var live: GeminiLiveSession? = null\n"
            "    private var liveDisabled = false\n"
            "    private var liveRetries = 0\n"
            "    private var renewAfterTurn = false\n"
            "    private var turnDone = true\n"
            "    private var userChecked = false\n"
            "    private var lastActivity = 0L\n"
            "    private val liveUser = StringBuilder()\n"
            "    private val liveReply = StringBuilder()\n"
            "    /** Closes a silent session so it does not stay connected (and billed to the server) for nothing. */\n"
            "    private val liveIdle: Runnable = object : Runnable {\n"
            "        override fun run() {\n"
            "            if (live == null) return\n"
            "            val limit = if (onRest != null) 30_000L else 90_000L\n"
            "            val quiet = android.os.SystemClock.elapsedRealtime() - lastActivity\n"
            "            if (!persistent && _state.value.status != LiveStatus.SPEAKING && quiet > limit) {\n"
            "                stopLive()\n"
            "                rest()\n"
            "            } else {\n"
            "                main.postDelayed(this, 5_000L)\n"
            "            }\n"
            "        }\n"
            "    }\n")

    s = rep(s, "    private fun stopSpeaking() {\n", ENGINE_METHODS + "    private fun stopSpeaking() {\n")
    # start(): السؤال الأول («حدثني عن…») يذهب إلى الجلسة المباشرة
    s = rep(s, '        if (firstQuery.isNotBlank()) handleUtterance(firstQuery) else startListening()\n',
            '        if (startLive(firstQuery)) return\n'
            '        if (firstQuery.isNotBlank()) handleUtterance(firstQuery) else startListening()\n')
    # كل عودة للاستماع تمر من هنا
    s = rep(s, "    private fun startListening() {\n        if (!active) return\n",
            "    private fun startListening() {\n        if (!active) return\n        if (startLive(\"\")) return\n")
    s = rep(s, "    fun onMicTap() {\n",
            "    fun onMicTap() {\n"
            "        live?.let {\n"
            "            if (_state.value.status == LiveStatus.SPEAKING) it.skipReply()\n"
            "            return\n"
            "        }\n")
    s = rep(s, "        _state.update { it.copy(voiceId = id) }\n        previewVoice()\n",
            "        _state.update { it.copy(voiceId = id) }\n"
            "        if (live != null) {\n"
            "            stopLive()\n"
            "            startListening()\n"
            "        } else {\n"
            "            previewVoice()\n"
            "        }\n")
    s = rep(s, "        turn++\n        chatJob?.cancel()\n        recognizer.cancel()\n        unmuteEarcons()\n"
               "        pending.setLength(0)\n        streamDone = true\n        replySaved = true\n        closing = then\n",
            "        stopLive()\n"
            "        turn++\n        chatJob?.cancel()\n        recognizer.cancel()\n        unmuteEarcons()\n"
            "        pending.setLength(0)\n        streamDone = true\n        replySaved = true\n        closing = then\n")
    s = rep(s, "        active = false\n        turn++\n", "        active = false\n        stopLive()\n        turn++\n")

    with open(SESSION, "w", encoding="utf-8", newline="\n") as f:
        f.write(SESSION_KT)
    with open(ENGINE, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
    print(">> %s applied: live conversation uses the /api/live relay, classic engine as fallback" % MARK)


main()
