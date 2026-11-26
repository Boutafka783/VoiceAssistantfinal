#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
live_voice_patch.py: المحادثة الصوتية المباشرة (Gemini Live عبر خادم Render الوسيط) في صفحة المحادثة المستمرة.

التشغيل من جذر المشروع، بعد live_conversation_patch.py (يحتاج isLiveCall):
    python live_voice_patch.py

ماذا يفعل:
  1) يكتب speech/LiveVoiceClient.kt: اتصال WebSocket بالخادم (/api/live)، ميكروفون مستمر (16kHz) مع كاتم صدى،
     تشغيل صوت المساعد (24kHz) بلا تقطيع، وقطعه فوراً عند المقاطعة. لا يوجد SpeechRecognizer ولا رنة.
  2) يربطه بـ MainViewModel: الصفحة تعرض نص كلامك ونص ردّ المساعد مباشرة، والكرة تقاطع المساعد.
  3) يضيف صلاحية MODIFY_AUDIO_SETTINGS (عادية، لوضع المكالمة وبلوتوث/سماعة).
  4) احتياطي: لو الخادم لا يدعم /api/live أو فشل الاتصال قبل أن يجهز، يرجع تلقائياً للمحادثة القديمة
     (SpeechRecognizer) لبقية المكالمة، فلا ينكسر شيء.

الخادم: ارفع live_relay.js وركّبه في index.js (انظر التعليق في أول الملف) و npm i ws.
"""
import os
import re
import sys

_PKG = "app/src/main/java/com/zevorix/assistant"
VM = _PKG + "/viewmodel/MainViewModel.kt"
CLIENT = _PKG + "/speech/LiveVoiceClient.kt"
MANIFEST = "app/src/main/AndroidManifest.xml"


def read(p):
    with open(p, "r", encoding="utf-8") as f:
        return f.read()


def write(p, t):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)


def once(t, old, new, label):
    n = t.count(old)
    if n != 1:
        sys.exit("تعذّر التعديل (%s): وُجدت %d مطابقة بدل 1. لم يتغير شيء في هذا الملف." % (label, n))
    return t.replace(old, new, 1)


KOTLIN_CLIENT = r'''package com.zevorix.assistant.speech

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.media.AudioAttributes
import android.media.AudioDeviceInfo
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.media.audiofx.AcousticEchoCanceler
import android.media.audiofx.AutomaticGainControl
import android.media.audiofx.NoiseSuppressor
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.Process
import android.os.SystemClock
import android.util.Log
import androidx.core.content.ContextCompat
import com.zevorix.assistant.BuildConfig
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import kotlin.math.max
import kotlin.math.sqrt
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString
import okio.ByteString.Companion.toByteString
import org.json.JSONObject

/**
 * Live voice conversation (Gemini Live) through the Render relay (/api/live).
 *
 *  - the microphone is streamed all the time (16 kHz PCM, hardware echo canceller + noise suppressor);
 *  - the assistant's voice arrives as 24 kHz PCM and is played right away;
 *  - the server decides when you finished talking and when you interrupt: on interruption the playback is flushed at once;
 *  - while the assistant talks, the microphone is "gated" so its own echo is not sent as if it was you
 *    (you still can interrupt by talking clearly, or by tapping the orb).
 *
 * All listener callbacks run on the main thread.
 */
class LiveVoiceClient(context: Context) {

    interface Listener {
        fun onReady()
        fun onSpeaking(speaking: Boolean)
        fun onUserText(chunk: String)
        fun onAssistantText(chunk: String)
        fun onTurnComplete()
        fun onError(code: String, beforeReady: Boolean)
    }

    var listener: Listener? = null

    private val appContext = context.applicationContext
    private val main = Handler(Looper.getMainLooper())
    private val audioManager = appContext.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    private val http = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(0, TimeUnit.MILLISECONDS)
        .pingInterval(20, TimeUnit.SECONDS)
        .build()

    @Volatile private var running = false
    @Volatile private var ready = false
    @Volatile private var speaking = false
    @Volatile private var outputMuted = false
    @Volatile private var discardAudio = false
    @Volatile private var playGeneration = 0
    /** The microphone is gated until this time: audio is queued / playing (+ a short tail for the echo). */
    @Volatile private var gateUntil = 0L
    @Volatile private var currentTrack: AudioTrack? = null
    @Volatile private var socket: WebSocket? = null
    private var micThread: Thread? = null
    private var playThread: Thread? = null
    private val playQueue = LinkedBlockingQueue<ByteArray>()

    private var savedMode = AudioManager.MODE_NORMAL
    private var savedSpeaker = false
    private var audioRouted = false

    val isActive: Boolean get() = running

    // ------------------------------------------------------------------ public API

    fun start(voiceId: String, persona: String?) {
        if (running) return
        if (ContextCompat.checkSelfPermission(appContext, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            main.post { listener?.onError("no_mic", true) }
            return
        }
        running = true
        ready = false
        speaking = false
        discardAudio = false
        playQueue.clear()
        routeAudio()

        val isFree = !com.zevorix.assistant.data.PaymentConfigManager.isPaymentEnabled.value
        val key = if (isFree) "FREE_MODE" else com.zevorix.assistant.data.LicenseManager.getBackendKey()
        val deviceId = com.zevorix.assistant.data.CreditsManager.currentDeviceId()
        val url = backendBase()
            .replaceFirst("https://", "wss://")
            .replaceFirst("http://", "ws://") + "/api/live"

        socket = http.newWebSocket(Request.Builder().url(url).build(), object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                val start = JSONObject()
                    .put("type", "start")
                    .put("licenseKey", key)
                    .put("deviceId", deviceId)
                    .put("voiceId", voiceId)
                if (!persona.isNullOrBlank()) start.put("persona", persona)
                webSocket.send(start.toString())
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                handleJson(text)
            }

            override fun onMessage(webSocket: WebSocket, bytes: ByteString) {
                if (outputMuted || discardAudio || !ready) return
                playQueue.offer(bytes.toByteArray())
            }

            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
                webSocket.close(1000, null)
                if (running) fail(if (reason.isNotBlank()) reason else "closed")
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                Log.w(TAG, "socket failure: ${t.message}")
                if (running) fail("network")
            }
        })
    }

    /** Ends the session (idempotent). No listener callback. */
    fun stop() {
        if (!running) return
        running = false
        ready = false
        try { socket?.send("""{"type":"stop"}""") } catch (_: Exception) { }
        try { socket?.close(1000, "bye") } catch (_: Exception) { }
        socket = null
        playGeneration++
        playQueue.clear()
        flushTrack()
        micThread?.interrupt()
        playThread?.interrupt()
        micThread = null
        playThread = null
        if (speaking) { speaking = false }
        restoreAudio()
    }

    /** The user tapped the orb while the assistant talks: silence it now (the rest of this answer is dropped). */
    fun interruptLocal() {
        discardAudio = true
        flushPlayback()
    }

    /** Text typed by the user: the assistant answers it by voice. */
    fun sendText(text: String) {
        try { socket?.send(JSONObject().put("type", "text").put("text", text).toString()) } catch (_: Exception) { }
    }

    /** True = the voice is muted (the transcript still arrives). */
    fun setOutputMuted(muted: Boolean) {
        outputMuted = muted
        if (muted) flushPlayback()
    }

    // ------------------------------------------------------------------ messages

    private fun handleJson(text: String) {
        val m = try { JSONObject(text) } catch (_: Exception) { return }
        when (m.optString("type")) {
            "ready" -> {
                ready = true
                startMic()
                startPlayback()
                main.post { listener?.onReady() }
            }
            "user_text" -> {
                val t = m.optString("text")
                if (t.isNotEmpty()) main.post { listener?.onUserText(t) }
            }
            "assistant_text" -> {
                val t = m.optString("text")
                if (t.isNotEmpty()) main.post { listener?.onAssistantText(t) }
            }
            "interrupted" -> {
                Log.d(TAG, "server interrupted the answer")
                discardAudio = false
                flushPlayback()
            }
            "turn_complete" -> {
                discardAudio = false
                main.post { listener?.onTurnComplete() }
            }
            "error" -> fail(m.optString("code", "error"))
        }
    }

    private fun fail(code: String) {
        if (!running) return
        val before = !ready
        stop()
        main.post { listener?.onError(code, before) }
    }

    private fun setSpeaking(value: Boolean) {
        if (speaking == value) return
        speaking = value
        main.post { if (running || !value) listener?.onSpeaking(value) }
    }

    // ------------------------------------------------------------------ microphone

    private fun startMic() {
        if (micThread != null) return
        micThread = Thread({ micLoop() }, "live-mic").apply { isDaemon = true; start() }
    }

    private fun micLoop() {
        Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO)
        val rate = 16000
        val frameSamples = 640 // 40 ms
        val minBuf = AudioRecord.getMinBufferSize(rate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
        if (minBuf <= 0) { fail("audio"); return }
        var record: AudioRecord? = null
        var aec: AcousticEchoCanceler? = null
        var ns: NoiseSuppressor? = null
        var agc: AutomaticGainControl? = null
        try {
            record = AudioRecord(
                MediaRecorder.AudioSource.VOICE_COMMUNICATION, rate,
                AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT,
                max(minBuf, frameSamples * 2 * 4)
            )
            if (record.state != AudioRecord.STATE_INITIALIZED) { fail("audio"); return }
            try { if (AcousticEchoCanceler.isAvailable()) aec = AcousticEchoCanceler.create(record.audioSessionId)?.also { it.enabled = true } } catch (_: Exception) { }
            try { if (NoiseSuppressor.isAvailable()) ns = NoiseSuppressor.create(record.audioSessionId)?.also { it.enabled = true } } catch (_: Exception) { }
            try { if (AutomaticGainControl.isAvailable()) agc = AutomaticGainControl.create(record.audioSessionId)?.also { it.enabled = true } } catch (_: Exception) { }
            record.startRecording()

            val frame = ShortArray(frameSamples)
            val bytes = ByteArray(frameSamples * 2)
            var gated = false
            var learnUntil = 0L
            var echoPeak = 0.0
            while (running) {
                val n = record.read(frame, 0, frame.size)
                if (n < 0) break
                if (n == 0) continue
                var sum = 0.0
                for (i in 0 until n) sum += frame[i].toDouble() * frame[i]
                val rms = sqrt(sum / n)

                var send = true
                if (ECHO_GATE && SystemClock.elapsedRealtime() < gateUntil) {
                    val now = SystemClock.elapsedRealtime()
                    if (!gated) { gated = true; learnUntil = now + GATE_LEARN_MS; echoPeak = 0.0 }
                    if (now < learnUntil) {
                        // learning how loud the assistant's own echo is: nothing is sent yet
                        echoPeak = max(rms, echoPeak * 0.995)
                        send = false
                    } else if (rms > max(GATE_MIN_RMS, echoPeak * GATE_FACTOR)) {
                        send = true // clearly louder than the echo: the user is talking over the assistant
                    } else {
                        echoPeak = max(rms, echoPeak * 0.998)
                        send = false
                    }
                } else {
                    gated = false
                }

                val ws = socket ?: break
                if (ws.queueSize() > MAX_QUEUE_BYTES) continue // network is slow: drop instead of piling up
                if (send) {
                    for (i in 0 until n) {
                        val s = frame[i].toInt()
                        bytes[2 * i] = (s and 0xFF).toByte()
                        bytes[2 * i + 1] = ((s shr 8) and 0xFF).toByte()
                    }
                } else {
                    java.util.Arrays.fill(bytes, 0.toByte())
                }
                ws.send(bytes.toByteString(0, n * 2))
            }
        } catch (e: Exception) {
            Log.w(TAG, "mic loop: ${e.message}")
            if (running) fail("audio")
        } finally {
            try { record?.stop() } catch (_: Exception) { }
            try { aec?.release() } catch (_: Exception) { }
            try { ns?.release() } catch (_: Exception) { }
            try { agc?.release() } catch (_: Exception) { }
            try { record?.release() } catch (_: Exception) { }
        }
    }

    // ------------------------------------------------------------------ playback

    private fun startPlayback() {
        if (playThread != null) return
        playThread = Thread({ playLoop() }, "live-play").apply { isDaemon = true; start() }
    }

    private fun createTrack(): AudioTrack {
        val minBuf = AudioTrack.getMinBufferSize(OUT_RATE, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_16BIT)
        val track = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_VOICE_COMMUNICATION)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                    .build()
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(OUT_RATE)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .build()
            )
            .setBufferSizeInBytes(max(minBuf, OUT_RATE * 2 * 2))
            .setTransferMode(AudioTrack.MODE_STREAM)
            .build()
        currentTrack = track
        return track
    }

    private fun playLoop() {
        Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO)
        var track: AudioTrack? = null
        var gen = playGeneration
        var written = 0L // frames written to the current track
        var lastWrite = 0L
        try {
            while (running) {
                if (gen != playGeneration) {
                    // interrupted: throw the old track away, a fresh one starts with the next sound
                    try { track?.release() } catch (_: Exception) { }
                    track = null
                    currentTrack = null
                    written = 0L
                    gen = playGeneration
                }
                val chunk = try { playQueue.poll(80, TimeUnit.MILLISECONDS) } catch (_: InterruptedException) { break }
                val t0 = track
                if (chunk == null) {
                    if (t0 != null) {
                        // small sound that never reached the pre-buffer: start it now
                        if (t0.playState != AudioTrack.PLAYSTATE_PLAYING && written > 0) {
                            try { t0.play() } catch (_: Exception) { }
                        }
                        if (speaking) {
                            val head = try { t0.playbackHeadPosition.toLong() and 0xFFFFFFFFL } catch (_: Exception) { written }
                            if (head >= written && SystemClock.elapsedRealtime() - lastWrite > SPEAK_END_GAP_MS) setSpeaking(false)
                        }
                    }
                    continue
                }
                if (chunk.isEmpty()) continue
                var t = t0
                if (t == null) {
                    t = createTrack()
                    track = t
                }
                if (!speaking) setSpeaking(true)
                var offset = 0
                while (offset < chunk.size && running && gen == playGeneration) {
                    val w = t.write(chunk, offset, chunk.size - offset)
                    if (w <= 0) break
                    offset += w
                }
                written += (offset / 2).toLong()
                lastWrite = SystemClock.elapsedRealtime()
                try {
                    val head = t.playbackHeadPosition.toLong() and 0xFFFFFFFFL
                    val remainMs = max(0L, written - head) * 1000L / OUT_RATE
                    gateUntil = lastWrite + remainMs + GATE_TAIL_MS
                } catch (_: Exception) {
                    gateUntil = lastWrite + GATE_TAIL_MS
                }
                if (t.playState != AudioTrack.PLAYSTATE_PLAYING && written * 1000L / OUT_RATE >= PREBUFFER_MS) {
                    try { t.play() } catch (_: Exception) { }
                }
            }
        } catch (e: Exception) {
            Log.w(TAG, "play loop: ${e.message}")
        } finally {
            try { track?.stop() } catch (_: Exception) { }
            try { track?.release() } catch (_: Exception) { }
            currentTrack = null
        }
    }

    /** Stops what is being played right now and drops what is waiting. */
    private fun flushPlayback() {
        gateUntil = 0L
        playGeneration++
        playQueue.clear()
        flushTrack()
        setSpeaking(false)
    }

    private fun flushTrack() {
        val t = currentTrack ?: return
        try { t.pause() } catch (_: Exception) { }
        try { t.flush() } catch (_: Exception) { }
    }

    // ------------------------------------------------------------------ audio routing

    private fun routeAudio() {
        try {
            savedMode = audioManager.mode
            @Suppress("DEPRECATION")
            savedSpeaker = audioManager.isSpeakerphoneOn
            audioManager.mode = AudioManager.MODE_IN_COMMUNICATION
            val outputs = audioManager.getDevices(AudioManager.GET_DEVICES_OUTPUTS)
            val headset = outputs.any { it.type in HEADSET_TYPES }
            if (!headset) {
                var done = false
                if (Build.VERSION.SDK_INT >= 31) {
                    val speaker = audioManager.availableCommunicationDevices
                        .firstOrNull { it.type == AudioDeviceInfo.TYPE_BUILTIN_SPEAKER }
                    if (speaker != null) done = audioManager.setCommunicationDevice(speaker)
                }
                if (!done) {
                    @Suppress("DEPRECATION")
                    audioManager.isSpeakerphoneOn = true
                }
            }
            audioRouted = true
        } catch (e: Exception) {
            Log.w(TAG, "route audio: ${e.message}")
        }
    }

    private fun restoreAudio() {
        if (!audioRouted) return
        audioRouted = false
        try {
            if (Build.VERSION.SDK_INT >= 31) audioManager.clearCommunicationDevice()
            @Suppress("DEPRECATION")
            audioManager.isSpeakerphoneOn = savedSpeaker
            audioManager.mode = savedMode
        } catch (e: Exception) {
            Log.w(TAG, "restore audio: ${e.message}")
        }
    }

    // ------------------------------------------------------------------ server address (same rule as HumanVoicePlayer)

    private fun backendBase(): String {
        val rawUrl = BuildConfig.VIDEO_SERVER_URL.trim()
        return (if (rawUrl.isBlank()) "https://voiceassistantfinal-1.onrender.com/api/generate-video"
        else if (rawUrl.startsWith("http://") || rawUrl.startsWith("https://")) rawUrl
        else "https://$rawUrl")
            .replace("/api/generate-video", "")
            .removeSuffix("/api")
            .trimEnd('/')
    }

    private companion object {
        const val TAG = "LiveVoice"
        const val OUT_RATE = 24000
        const val PREBUFFER_MS = 200L
        const val SPEAK_END_GAP_MS = 900L
        const val GATE_TAIL_MS = 600L
        const val MAX_QUEUE_BYTES = 512 * 1024L

        // Echo gate: while the assistant talks, the first moments only learn how loud its own echo is.
        const val ECHO_GATE = true
        const val GATE_LEARN_MS = 1500L
        const val GATE_MIN_RMS = 2200.0
        const val GATE_FACTOR = 2.4

        // wired headset, wired headphones, bluetooth SCO, bluetooth A2DP, USB headset, BLE headset
        val HEADSET_TYPES = setOf(3, 4, 7, 8, 22, 26)
    }
}
'''

VM_BLOCK = '''    // ------------------------------------------------------------------ live voice (Gemini Live through the Render relay)

    private var live: com.zevorix.assistant.speech.LiveVoiceClient? = null
    private var liveReady = false
    private var liveFailures = 0
    /** After repeated failures the classic listening loop is used until the call ends. */
    private var liveBlocked = false
    /** 0 = no bubble being filled, 1 = the user's bubble, 2 = the assistant's bubble. */
    private var liveBubble = 0
    private val liveUserText = StringBuilder()
    private val liveAssistantText = StringBuilder()
    private var liveReadyTimeout: Job? = null

    private fun liveAvailable(): Boolean = isLiveCall() && !liveBlocked

    /** The active character's personality (null on the plain assistant page). */
    private fun livePersona(): String? = try { __PERSONA_EXPR__ } catch (_: Exception) { null }

    private fun startLive() {
        if (live != null || !isForeground) return
        restartJob?.cancel()
        speech.cancel()
        tts.stop()
        bargeIn.stop()
        liveReady = false
        liveBubble = 0
        liveUserText.setLength(0)
        liveAssistantText.setLength(0)
        val client = com.zevorix.assistant.speech.LiveVoiceClient(getApplication())
        client.listener = object : com.zevorix.assistant.speech.LiveVoiceClient.Listener {
            override fun onReady() {
                if (live !== client) return
                liveReady = true
                liveFailures = 0
                liveReadyTimeout?.cancel()
                _uiState.update { it.copy(status = AssistantStatus.LISTENING, partialText = "", errorMessage = null) }
            }

            override fun onSpeaking(speaking: Boolean) {
                if (live !== client) return
                _uiState.update {
                    when {
                        speaking -> it.copy(status = AssistantStatus.SPEAKING)
                        it.status == AssistantStatus.SPEAKING -> it.copy(status = AssistantStatus.LISTENING)
                        else -> it
                    }
                }
            }

            override fun onUserText(chunk: String) {
                if (live !== client) return
                if (liveBubble != 1) {
                    if (chunk.isBlank()) return
                    liveUserText.setLength(0)
                    liveUserText.append(chunk.trimStart())
                    repository.addUserMessage(liveUserText.toString())
                    liveBubble = 1
                } else {
                    liveUserText.append(chunk)
                    repository.updateLastMessage(liveUserText.toString())
                }
            }

            override fun onAssistantText(chunk: String) {
                if (live !== client) return
                if (liveBubble != 2) {
                    if (chunk.isBlank()) return
                    liveAssistantText.setLength(0)
                    liveAssistantText.append(chunk.trimStart())
                    repository.addAssistantMessage(liveAssistantText.toString())
                    liveBubble = 2
                } else {
                    liveAssistantText.append(chunk)
                    repository.updateLastMessage(liveAssistantText.toString())
                }
            }

            override fun onTurnComplete() {
                if (live !== client) return
                liveBubble = 0
            }

            override fun onError(code: String, beforeReady: Boolean) {
                if (live !== client) return
                onLiveFailed(code, beforeReady)
            }
        }
        live = client
        _uiState.update { it.copy(status = AssistantStatus.PROCESSING, partialText = "", errorMessage = null) }
        client.setOutputMuted(!com.zevorix.assistant.data.ReplyModeStore.shouldSpeak())
        client.start(com.zevorix.assistant.speech.VoiceSettings.voiceId(), livePersona())
        liveReadyTimeout = viewModelScope.launch {
            delay(20_000)
            if (live === client && !liveReady) onLiveFailed("timeout", true)
        }
    }

    /** Stops the live session (call ended, app in the background...). */
    private fun stopLive() {
        liveReadyTimeout?.cancel()
        val client = live ?: return
        live = null
        client.listener = null
        client.stop()
        liveBubble = 0
        _uiState.update {
            if (it.status == AssistantStatus.LISTENING || it.status == AssistantStatus.SPEAKING ||
                it.status == AssistantStatus.PROCESSING
            ) it.copy(status = AssistantStatus.IDLE, partialText = "") else it
        }
    }

    private fun onLiveFailed(code: String, beforeReady: Boolean) {
        val lang = _uiState.value.language
        stopLive()
        liveFailures++
        android.util.Log.w("LiveVoice", "live failed: $code beforeReady=$beforeReady failures=$liveFailures")
        if (code == "out_of_credits" || code == "max_duration") {
            conversationActive = false
            liveBlocked = true
            setError(
                if (code == "out_of_credits") lang.tr("انتهى رصيدك، اشحن لتكمل المحادثة.", "You're out of credits.")
                else lang.tr("انتهت مدة المحادثة المباشرة، ابدأ محادثة جديدة.", "The live conversation time limit was reached.")
            )
            return
        }
        if (beforeReady && liveFailures < 2 && code in setOf(\"timeout\", \"network\", \"closed\", \"upstream_closed\", \"upstream_error\")) {
            // the server may just be waking up: try once more before giving up
            viewModelScope.launch {
                delay(1000)
                if (liveAvailable() && live == null && isForeground) startLive()
            }
            return
        }
        if (beforeReady || liveFailures >= 3) {
            // the server has no live voice (or it is not reachable): the classic loop keeps the call working
            liveBlocked = true
            if (isLiveCall() && isForeground) {
                conversationActive = true
                startListening()
                val notice = lang.tr(\"المحادثة المباشرة غير متاحة الآن ($code)، استُعمل الوضع العادي.\", \"Live voice is unavailable ($code), using the classic mode.\")
                viewModelScope.launch {
                    delay(500)
                    _uiState.update { it.copy(errorMessage = notice) }
                }
            }
            return
        }
        // dropped in the middle of the call: reconnect once more
        viewModelScope.launch {
            delay(600)
            if (liveAvailable() && live == null && isForeground) startLive()
        }
    }

'''


PERSONA_NAMES = ["persona", "systemprompt", "prompt", "instruction", "system", "personality", "description", "bio"]


def detect_persona_expr():
    """Finds the String field of the active character that holds its personality (reads the generated CharacterStore.kt)."""
    store = _PKG + "/data/CharacterStore.kt"
    if not os.path.exists(store):
        print(">> تحذير: CharacterStore.kt غير موجود، الشخصية لن تُرسل للمحادثة المباشرة.")
        return "null"
    st = read(store)
    m = re.search(r'val\s+active\s*:\s*StateFlow<\s*(\w+)\s*\?\s*>', st) or re.search(r'MutableStateFlow<\s*(\w+)\s*\?\s*>', st)
    if not m:
        print(">> تحذير: لم أجد نوع الشخصية النشطة في CharacterStore.kt.")
        return "null"
    cls = m.group(1)
    body = None
    for root, _dirs, files in os.walk(_PKG):
        for fn in files:
            if not fn.endswith(".kt"):
                continue
            txt = read(os.path.join(root, fn))
            cm = re.search(r'class\s+' + cls + r'\s*\(', txt)
            if cm:
                i, depth = cm.end() - 1, 0
                for j in range(i, len(txt)):
                    depth += (txt[j] == "(") - (txt[j] == ")")
                    if depth == 0:
                        body = txt[i:j + 1]
                        break
                break
        if body:
            break
    if not body:
        print(">> تحذير: لم أجد تعريف الكلاس %s." % cls)
        return "null"
    fields = re.findall(r'val\s+(\w+)\s*:\s*String\b', body)
    for key in PERSONA_NAMES:
        for f in fields:
            if key in f.lower():
                print(">> LIVE VOICE: الشخصية تُقرأ من %s.%s" % (cls, f))
                return "com.zevorix.assistant.data.CharacterStore.active.value?.%s" % f
    print(">> تحذير: لم أجد حقل الشخصية بين %s. الحقول النصية: %s" % (cls, fields))
    return "null"


def patch_vm():
    if not os.path.exists(VM):
        sys.exit("لم أجد " + VM)
    t = read(VM)
    if "private fun startLive()" in t:
        print(">> LIVE VOICE (ViewModel): مطبّق من قبل.")
        return
    if "fun isLiveCall()" not in t:
        sys.exit("شغّل live_conversation_patch.py أولاً (isLiveCall غير موجودة).")
    write(VM + ".bak5", t)
    block = VM_BLOCK.replace("__PERSONA_EXPR__", detect_persona_expr())

    t = once(t, "    private fun startListening() {\n        restartJob?.cancel()\n",
             block + "    private fun startListening() {\n"
             "        if (liveAvailable()) {\n            startLive()\n            return\n        }\n"
             "        restartJob?.cancel()\n", "startListening")

    # orb tap while the assistant talks: silence it locally
    t = once(t, "    private fun onBargeIn() {\n",
             "    private fun onBargeIn() {\n"
             "        live?.let {\n            it.interruptLocal()\n            return\n        }\n", "onBargeIn")

    # no classic microphone work while a live session runs
    t = once(t, "    fun pauseListeningForTyping() {\n",
             "    fun pauseListeningForTyping() {\n        if (live != null) return\n", "typing")

    t = once(t, "    fun sendTypedInCall(text: String) {\n        val clean = text.trim()\n",
             "    fun sendTypedInCall(text: String) {\n        val clean = text.trim()\n"
             "        live?.let {\n"
             "            if (clean.isNotEmpty()) {\n"
             "                repository.addUserMessage(clean)\n"
             "                liveBubble = 0\n"
             "                it.sendText(clean)\n"
             "            }\n"
             "            return\n"
             "        }\n", "typed text")

    t = once(t, "        com.zevorix.assistant.data.ReplyModeStore.set(speak)\n        if (!speak) {\n",
             "        com.zevorix.assistant.data.ReplyModeStore.set(speak)\n        live?.setOutputMuted(!speak)\n        if (!speak) {\n", "mute")

    t = once(t, "    fun endVoiceCall() {\n",
             "    fun endVoiceCall() {\n        stopLive()\n        liveBlocked = false\n        liveFailures = 0\n", "endVoiceCall")

    t = once(t, "            bargeIn.stop()\n            restartJob?.cancel()\n            // Android blocks microphone capture",
             "            bargeIn.stop()\n            stopLive()\n            restartJob?.cancel()\n            // Android blocks microphone capture", "background")

    t = once(t, "    override fun onCleared() {\n        conversationActive = false\n",
             "    override fun onCleared() {\n        stopLive()\n        conversationActive = false\n", "onCleared")
    write(VM, t)
    print(">> LIVE VOICE (ViewModel): الصفحة تستعمل المحادثة المباشرة مع رجوع تلقائي للقديمة عند الفشل (نسخة احتياطية: %s.bak5)" % VM)


def patch_manifest():
    if not os.path.exists(MANIFEST):
        sys.exit("لم أجد " + MANIFEST)
    t = read(MANIFEST)
    if "MODIFY_AUDIO_SETTINGS" in t:
        print(">> LIVE VOICE (manifest): الصلاحية موجودة.")
        return
    m = re.search(r'([ \t]*)<uses-permission[^>]*android\.permission\.RECORD_AUDIO"[^>]*/>\n', t)
    if not m:
        sys.exit("RECORD_AUDIO غير موجودة في AndroidManifest.xml.")
    perm = m.group(1) + '<uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS" />\n'
    t = t[:m.end()] + perm + t[m.end():]
    write(MANIFEST, t)
    print(">> LIVE VOICE (manifest): أضيفت MODIFY_AUDIO_SETTINGS.")


def main():
    os.makedirs(os.path.dirname(CLIENT), exist_ok=True)
    write(CLIENT, KOTLIN_CLIENT)
    print(">> LIVE VOICE: كُتب %s" % CLIENT)
    patch_vm()
    patch_manifest()


if __name__ == "__main__":
    main()
