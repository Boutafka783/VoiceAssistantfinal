#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hands_free_patch.py  —  شغّله بعد  python setup.py  (من جذر المشروع):   python hands_free_patch.py
ويصلح أيضاً إن ألصقته في آخر setup.py (يستعمل دوال setup.py إن وُجدت).
"""
import os
import sys

if "write_file" not in globals():
    def write_file(path, content):
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)

if "_replace_once" not in globals():
    def _replace_once(path, old, new):
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        if text.count(old) != 1:
            raise RuntimeError("Expected exactly one match in {}: {!r} (found {})".format(path, old[:70], text.count(old)))
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text.replace(old, new, 1))

# ==============================================================================
# المحادثة الصوتية الحيّة (Hands-free): قل «حدثني» والشاشة مقفلة أو التطبيق في الخلفية
#  - WakeWordService (الخدمة الأمامية الموجودة أصلاً) يلتقط الكلمة «حدثني» بحدود كلمة صارمة (لا يلتقط «تحدثني»)
#  - بدل فتح MainActivity: تبدأ HandsFreeSession حلقة: استماع ← AiChatService.ask ← نطق TTS ← استماع...
#  - تنتهي بالصمت مرتين، أو بقول «توقف / شكراً / bye»، أو بفتح التطبيق، أو بعد 10 دقائق بلا كلام
#  - إن قيلت «حدثني عن X» في جملة واحدة يُرسل «عن X» فوراً كأول سؤال
#  - الكلمتان القديمتان («يا مساعد» / zevorix) تبقيان على سلوكهما القديم (فتح التطبيق)
# أضِف هذا المقطع في آخر setup.py (بعد آخر _replace_once) ولا يلزم تعديل الـ Manifest.
# ==============================================================================
_HF_PKG = "app/src/main/java/com/zevorix/assistant"
_HF_WW = _HF_PKG + "/service/WakeWordService.kt"

write_file(_HF_PKG + "/service/HandsFreeSession.kt", r'''package com.zevorix.assistant.service

import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.ToneGenerator
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import com.zevorix.assistant.data.AiChatService
import com.zevorix.assistant.data.AiError
import com.zevorix.assistant.data.AiResult
import com.zevorix.assistant.data.MemoryManager
import com.zevorix.assistant.speech.OfflineSpeech
import com.zevorix.assistant.speech.TextToSpeechManager
import com.zevorix.assistant.viewmodel.AppLanguage
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull

/**
 * Headless voice conversation, owned by [WakeWordService]: listen -> ask the AI -> speak -> listen again.
 * No Activity is shown, so it works with the screen off. Everything runs on the main thread.
 */
class HandsFreeSession(
    context: Context,
    private val firstQuery: String,
    private val onFinished: () -> Unit
) {

    companion object {
        private const val PREFS = "hands_free"
        private const val KEY_ENABLED = "enabled"
        private const val MAX_SILENCES = 2
        private const val IDLE_LIMIT_MS = 10 * 60_000L
        private const val MAX_SPOKEN_CHARS = 1200

        private val STOP_WORDS = listOf("توقف", "كفى", "شكرا", "الى اللقاء", "مع السلامة", "وداعا", "stop", "bye", "goodbye", "thank you")

        // «حدثني» as a WHOLE word (so «تحدثني» does not match). Used on text already passed through normalize().
        private val keywordRegex = Regex("(?<![\\p{L}])حد[ثت]ني(?![\\p{L}])")

        @Volatile
        private var sharedAi: AiChatService? = null

        /** One AI service for the whole process, so the conversation keeps its context between wake-ups. */
        private fun ai(context: Context): AiChatService =
            sharedAi ?: synchronized(this) {
                sharedAi ?: AiChatService(MemoryManager(context.applicationContext)).also { sharedAi = it }
            }

        fun isEnabled(context: Context): Boolean =
            context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getBoolean(KEY_ENABLED, true)

        fun setEnabled(context: Context, value: Boolean) {
            context.applicationContext.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit().putBoolean(KEY_ENABLED, value).apply()
        }

        /** null = the text does not contain the keyword; otherwise whatever was said after it (may be empty). */
        fun queryAfterKeyword(heard: String): String? {
            val t = WakeWordService.normalize(heard)
            val m = keywordRegex.find(t) ?: return null
            return t.substring(m.range.last + 1).trim(' ', ',', '.', '،', '؟', '?', '!')
        }

        /** Removes what sounds wrong when read aloud: code blocks, links, markdown symbols. */
        fun cleanForSpeech(text: String): String {
            var t = text
            t = t.replace(Regex("```[\\s\\S]*?```"), " ")
            t = t.replace(Regex("`([^`]*)`"), "\$1")
            t = t.replace(Regex("!?\\[([^\\]]*)\\]\\([^)]*\\)"), "\$1")
            t = t.replace(Regex("https?://\\S+"), " ")
            t = t.replace(Regex("(?m)^\\s{0,3}(#{1,6}|>|[-*+]|\\d+[.)])\\s+"), "")
            t = t.replace(Regex("[*_#>|~]+"), " ")
            return t.replace(Regex("\\s+"), " ").trim()
        }
    }

    private val appContext = context.applicationContext
    private val handler = Handler(Looper.getMainLooper())
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private val lang: AppLanguage = ProactiveScheduler.language(appContext)
    private val audio = appContext.getSystemService(AudioManager::class.java)

    private var recognizer: SpeechRecognizer? = null
    private var tts: TextToSpeechManager? = null
    private var aiJob: Job? = null
    private var focusRequest: AudioFocusRequest? = null
    private var wakeLock: PowerManager.WakeLock? = null
    private var finished = false
    private var silences = 0
    private var offlineUntil = 0L
    private var ttsStarted = false
    private var afterSpeech: (() -> Unit)? = null

    private val idleTimeout = Runnable { finish() }
    private val speechWatchdog = Runnable { speechDone() }

    // ------------------------------------------------------------------ lifecycle

    fun start() {
        acquireWakeLock()
        requestFocus()
        tts = TextToSpeechManager(appContext).also { m ->
            m.onSpeakingChanged = { speaking -> handler.post { onTtsState(speaking) } }
        }
        beep()
        resetIdleTimer()
        if (firstQuery.isNotBlank()) ask(firstQuery) else handler.postDelayed({ listen() }, 350L)
    }

    /** Stops quietly (the app came to the screen, or the service is being destroyed). Does not call onFinished. */
    fun cancel() {
        if (!finished) shutdown()
    }

    private fun finish() {
        if (finished) return
        shutdown()
        onFinished()
    }

    private fun shutdown() {
        finished = true
        handler.removeCallbacksAndMessages(null)
        aiJob?.cancel()
        scope.cancel()
        destroyRecognizer()
        tts?.shutdown()
        tts = null
        abandonFocus()
        try { wakeLock?.takeIf { it.isHeld }?.release() } catch (_: Exception) { }
        wakeLock = null
    }

    private fun resetIdleTimer() {
        handler.removeCallbacks(idleTimeout)
        handler.postDelayed(idleTimeout, IDLE_LIMIT_MS)
    }

    // ------------------------------------------------------------------ listening

    private val listener = object : RecognitionListener {
        override fun onReadyForSpeech(params: Bundle?) {}
        override fun onBeginningOfSpeech() {}
        override fun onRmsChanged(rmsdB: Float) {}
        override fun onBufferReceived(buffer: ByteArray?) {}
        override fun onEndOfSpeech() {}
        override fun onPartialResults(partialResults: Bundle?) {}
        override fun onEvent(eventType: Int, params: Bundle?) {}

        override fun onResults(results: Bundle?) {
            if (finished) return
            val text = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull().orEmpty().trim()
            if (text.isEmpty()) onSilence() else onUtterance(text)
        }

        override fun onError(error: Int) {
            if (finished) return
            when {
                error == SpeechRecognizer.ERROR_NO_MATCH || error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> onSilence()
                error == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS -> finish()
                OfflineSpeech.isNetworkError(error) -> {
                    offlineUntil = System.currentTimeMillis() + 60_000L
                    onSilence()
                }
                else -> handler.postDelayed({ listen() }, 400L)
            }
        }
    }

    private fun listen() {
        if (finished) return
        destroyRecognizer()
        try {
            val offline = System.currentTimeMillis() < offlineUntil || !OfflineSpeech.isOnline(appContext)
            val r = OfflineSpeech.createRecognizer(appContext, offline)
            r.setRecognitionListener(listener)
            recognizer = r
            r.startListening(
                Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE, lang.tag)
                    putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false)
                    putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
                    putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, appContext.packageName)
                    putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, offline)
                    putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 1500L)
                }
            )
        } catch (e: Exception) {
            finish()
        }
    }

    private fun destroyRecognizer() {
        recognizer?.let {
            try { it.cancel(); it.destroy() } catch (_: Exception) { }
        }
        recognizer = null
    }

    private fun onSilence() {
        silences++
        if (silences >= MAX_SILENCES) {
            beep()
            finish()
        } else {
            handler.postDelayed({ listen() }, 200L)
        }
    }

    private fun onUtterance(text: String) {
        silences = 0
        resetIdleTimer()
        if (isStop(text)) {
            speak(lang.tr("حسناً، إلى اللقاء.", "Okay, goodbye.")) { finish() }
        } else {
            ask(text)
        }
    }

    private fun isStop(text: String): Boolean {
        val t = WakeWordService.normalize(text)
        if (t.split(' ').size > 4) return false
        return STOP_WORDS.any { t.contains(WakeWordService.normalize(it)) }
    }

    // ------------------------------------------------------------------ AI

    private fun ask(text: String) {
        destroyRecognizer()
        aiJob?.cancel()
        aiJob = scope.launch {
            val result = withTimeoutOrNull(45_000L) { ai(appContext).ask(text, lang) }
            if (finished) return@launch
            val spoken = when (result) {
                is AiResult.Success -> prepareSpeech(result)
                is AiResult.Error -> if (result.kind == AiError.NETWORK) {
                    lang.tr("لا يوجد اتصال بالإنترنت.", "There is no internet connection.")
                } else {
                    lang.tr("لم أستطع الإجابة الآن، حاول مرة أخرى.", "I couldn't answer right now, please try again.")
                }
                null -> lang.tr("استغرق الأمر وقتاً طويلاً، حاول مرة أخرى.", "That took too long, please try again.")
            }
            speak(spoken) { listen() }
        }
    }

    private fun prepareSpeech(result: AiResult.Success): String {
        var spoken = cleanForSpeech(result.text)
        if (spoken.length > MAX_SPOKEN_CHARS) {
            val cut = spoken.substring(0, MAX_SPOKEN_CHARS)
            val end = maxOf(cut.lastIndexOf('.'), cut.lastIndexOf('؟'), cut.lastIndexOf('?'), cut.lastIndexOf('!'))
            spoken = (if (end > 200) cut.substring(0, end + 1) else cut) + " " +
                lang.tr("وبقية الإجابة في التطبيق.", "The rest is in the app.")
        }
        if (result.code.isNotEmpty()) {
            spoken = (spoken + " " + lang.tr("كتبت لك الكود، افتح التطبيق لتراه.", "I wrote the code, open the app to see it.")).trim()
        }
        return spoken.ifBlank { lang.tr("تم.", "Done.") }
    }

    // ------------------------------------------------------------------ speaking

    private fun speak(text: String, then: () -> Unit) {
        afterSpeech = then
        ttsStarted = false
        handler.removeCallbacks(speechWatchdog)
        // If TTS never reports back (unsupported language, engine error) the watchdog moves on.
        handler.postDelayed(speechWatchdog, 6_000L + text.length * 90L)
        tts?.speakWhenReady(text, lang.locale)
    }

    private fun onTtsState(speaking: Boolean) {
        if (finished) return
        if (speaking) {
            ttsStarted = true
        } else if (ttsStarted) {
            ttsStarted = false
            speechDone()
        }
    }

    private fun speechDone() {
        handler.removeCallbacks(speechWatchdog)
        val next = afterSpeech ?: return
        afterSpeech = null
        if (!finished) handler.postDelayed({ next() }, 250L) // let the speaker go quiet before the microphone opens
    }

    // ------------------------------------------------------------------ system helpers

    private fun beep() {
        try {
            val tone = ToneGenerator(AudioManager.STREAM_MUSIC, 70)
            tone.startTone(ToneGenerator.TONE_PROP_ACK, 120)
            handler.postDelayed({ try { tone.release() } catch (_: Exception) { } }, 400L)
        } catch (_: Exception) { }
    }

    private fun acquireWakeLock() {
        try {
            val pm = appContext.getSystemService(PowerManager::class.java)
            wakeLock = pm?.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "zevorix:handsfree")?.apply {
                setReferenceCounted(false)
                acquire(IDLE_LIMIT_MS + 30_000L)
            }
        } catch (_: Exception) { }
    }

    private fun requestFocus() {
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                val req = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT)
                    .setAudioAttributes(
                        AudioAttributes.Builder()
                            .setUsage(AudioAttributes.USAGE_ASSISTANT)
                            .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                            .build()
                    )
                    .build()
                focusRequest = req
                audio?.requestAudioFocus(req)
            } else {
                @Suppress("DEPRECATION")
                audio?.requestAudioFocus(null, AudioManager.STREAM_MUSIC, AudioManager.AUDIOFOCUS_GAIN_TRANSIENT)
            }
        } catch (_: Exception) { }
    }

    private fun abandonFocus() {
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                focusRequest?.let { audio?.abandonAudioFocusRequest(it) }
            } else {
                @Suppress("DEPRECATION")
                audio?.abandonAudioFocus(null)
            }
        } catch (_: Exception) { }
        focusRequest = null
    }
}
''')

# ---- 1) الكلمة «حدثني» (بحدود كلمة، وتقبل حدتني) ضمن مطابقات الاستدعاء ----
_replace_once(
    _HF_WW,
    '            Regex("ز[يا]?[فڤ]و?ر[ي]?[كق]س")\n',
    '            Regex("ز[يا]?[فڤ]و?ر[ي]?[كق]س"),\n'
    '            Regex("(?<![\\\\p{L}])حد[ثت]ني(?![\\\\p{L}])")\n',
)

# ---- 2) عند سماع «حدثني» ابدأ الجلسة الصوتية بدل فتح الواجهة ----
_replace_once(
    _HF_WW,
    '        if (texts.none { containsWakeWord(it) }) return false\n'
    '        onWakeWord()\n'
    '        return true\n',
    '        val heard = texts.firstOrNull { containsWakeWord(it) } ?: return false\n'
    '        if (!startHandsFree(heard)) onWakeWord()\n'
    '        return true\n',
)
_replace_once(
    _HF_WW,
    '    private fun onWakeWord() {\n',
    '    private var session: HandsFreeSession? = null\n'
    '\n'
    '    /** @return true when the keyword was «حدثني» and a hands-free conversation started (no Activity is opened). */\n'
    '    private fun startHandsFree(heard: String): Boolean {\n'
    '        if (session != null || !HandsFreeSession.isEnabled(this)) return false\n'
    '        val firstQuery = HandsFreeSession.queryAfterKeyword(heard) ?: return false\n'
    '        pauseListening()\n'
    '        val s = HandsFreeSession(this, firstQuery) {\n'
    '            session = null\n'
    '            resumeListening()\n'
    '        }\n'
    '        session = s\n'
    '        s.start()\n'
    '        return true\n'
    '    }\n'
    '\n'
    '    private fun onWakeWord() {\n',
)

# ---- 3) لا تتصادم الجلسة مع حلقة انتظار الكلمة ----
_replace_once(
    _HF_WW,
    '        if (destroyed || visibleActivities > 0 || micBusy) return\n',
    '        if (destroyed || visibleActivities > 0 || micBusy || session != null) return\n',
)
_replace_once(
    _HF_WW,
    '        if (visibleActivities > 0 || micBusy) pauseListening() else resumeListening()\n',
    '        if (visibleActivities > 0) {\n'
    '            session?.cancel() // the app is on screen: it owns the microphone now\n'
    '            session = null\n'
    '        }\n'
    '        if (visibleActivities > 0 || micBusy) pauseListening() else resumeListening()\n',
)
_replace_once(
    _HF_WW,
    '    override fun onDestroy() {\n        destroyed = true\n',
    '    override fun onDestroy() {\n        session?.cancel()\n        session = null\n        destroyed = true\n',
)

if not (
    os.path.exists(_HF_PKG + "/service/HandsFreeSession.kt")
    and "startHandsFree(heard)" in open(_HF_WW, encoding="utf-8").read()
    and "session != null) return" in open(_HF_WW, encoding="utf-8").read()
):
    raise RuntimeError("HANDS-FREE: wiring is incomplete.")

print(">> HANDS-FREE applied: say «حدثني» with the screen off -> listen / AI / speak loop inside WakeWordService "
      "(HandsFreeSession.kt); stop with «توقف / شكراً» or two silences.")
