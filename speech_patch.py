#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
speech_patch.py: خلّي المتحدث ياخذ وقته في المحادثة المستمرة لين يسكت فعلاً.

التشغيل (من نفس مجلد المشروع الذي شغّلت فيه setup.py، بعد setup.py):
    python speech_patch.py

ماذا يفعل:
  - يعيد كتابة app/src/main/java/com/zevorix/assistant/speech/SpeechRecognizerManager.kt
  - مدة الصمت في الـ Intent تصير 4 ثوانٍ (Google قد تتجاهلها، لذلك الحل الأساسي هو التالي)
  - لما يقطع المُتعرِّف الجملة بسبب وقفة قصيرة، لا يُرسل الكلام: يحفظه، يعيد تشغيل الاستماع،
    وينتظر GRACE_MS (2.8 ثانية افتراضياً). لو رجع المتحدث يتكلم يُدمج كلامه مع السابق،
    ولو سكت يُرسل الكلام كله مرة وحدة.
  - النص الجزئي المعروض يشمل الكلام السابق + الجديد.
  - الضغط على الميكروفون أثناء الاستماع يُنهي ويُرسل فوراً (بدون انتظار).
  - لا يحتاج أي تعديل في MainViewModel أو الشاشات (نفس الـ Listener ونفس الدوال).

للتحكم بالمدة غيّر GRACE_MS (كل ما زاد صار الرد أبطأ) و MAX_SESSION_MS (أقصى مدة كلام متواصل).
"""
import os
import sys

PATH = "app/src/main/java/com/zevorix/assistant/speech/SpeechRecognizerManager.kt"

KOTLIN = r'''package com.zevorix.assistant.speech

import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.os.Bundle
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer

/**
 * Thin wrapper around [SpeechRecognizer]. Must be used from the main thread.
 * A fresh recognizer is created for every segment, which is the most robust approach.
 *
 * Take-your-time listening:
 *  - the recognizer often ends a segment after a short pause; instead of sending the words right away,
 *    they are kept, listening restarts, and the sentence is only delivered after [GRACE_MS] of real silence;
 *  - if the speaker continues within that window, the new words are appended to the old ones;
 *  - tapping the mic while listening (see [stop]) delivers everything immediately.
 *
 * Other listening helpers:
 *  - up to 5 alternatives are requested and [candidatePicker] can choose the one that is a real command;
 *  - vocabulary hints (command phrases + installed app names, Android 13+);
 *  - when the recognizer fails after hearing words, the last partial text is used instead of losing the sentence;
 *  - automatic retry when the recognizer is busy or the offline language pack is missing;
 *  - other apps' sound is lowered while listening.
 */
class SpeechRecognizerManager(context: Context) {

    interface Listener {
        fun onReady()
        fun onPartial(text: String)
        fun onResult(text: String)
        fun onError(code: Int)
        fun onEnd()
    }

    companion object {
        /** SpeechRecognizer.ERROR_LANGUAGE_NOT_SUPPORTED / ERROR_LANGUAGE_UNAVAILABLE (Android 12+). */
        private const val ERROR_LANGUAGE_NOT_SUPPORTED = 12
        private const val ERROR_LANGUAGE_UNAVAILABLE = 13

        private const val MAX_ALTERNATIVES = 5

        // Asked from the recognizer (some engines ignore them, which is why GRACE_MS exists).
        private const val COMPLETE_SILENCE_MS = 4000L
        private const val POSSIBLY_COMPLETE_SILENCE_MS = 4000L

        /** How long to wait for the speaker to continue after the recognizer ended a segment. */
        private const val GRACE_MS = 2800L

        /** Safety cap: after this much talking in one turn the sentence is delivered anyway. */
        private const val MAX_SESSION_MS = 90_000L

        private const val MAX_BUSY_RETRIES = 2
        private const val BUSY_RETRY_DELAY_MS = 350L
    }

    private val appContext = context.applicationContext
    private var recognizer: SpeechRecognizer? = null

    // After a network error, on-device recognition is preferred for a minute (then online is tried again).
    @Volatile
    private var offlineUntil = 0L
    private val mainHandler = android.os.Handler(android.os.Looper.getMainLooper())

    // Changes whenever a session is started / cancelled / delivered, so a delayed callback of an old session is ignored.
    private var sessionId = 0
    private var busyRetries = 0
    private var lastPartial = ""
    private var audioFocus: AudioFocusRequest? = null

    // Words of the finished segments of the current turn, and the waiting state between segments.
    private var accumulated = ""
    private var graceRunnable: Runnable? = null
    private var stopRequested = false
    private var turnStartedAt = 0L
    private var currentLanguage = "ar-SA"
    private var currentExtraLanguage: String? = null

    var listener: Listener? = null

    /**
     * Receives the recognizer's alternatives (best first) and returns the one to use, or null to keep the first.
     * Used to prefer an alternative that is a real command ("افتح الكاميرا") over a misheard first guess.
     */
    var candidatePicker: ((List<String>) -> String?)? = null

    /** Language the recognizer says it heard in the last result (Android 13+ with language detection), e.g. "en-US". */
    @Volatile
    var lastDetectedLanguage: String? = null
        private set

    /** Confidence of the last result (0..1), or -1 when the recognizer gave none. */
    @Volatile
    var lastConfidence: Float = -1f
        private set

    init {
        VoiceVocabulary.warmUp(appContext)
    }

    fun isAvailable(): Boolean = OfflineSpeech.isAvailable(appContext)

    fun start(languageTag: String, extraLanguageTag: String? = null) {
        sessionId++
        busyRetries = 0
        lastPartial = ""
        accumulated = ""
        stopRequested = false
        cancelGrace()
        turnStartedAt = System.currentTimeMillis()
        currentLanguage = languageTag
        currentExtraLanguage = extraLanguageTag
        begin(languageTag, extraLanguageTag)
    }

    private fun join(a: String, b: String): String {
        val x = a.trim()
        val y = b.trim()
        return when {
            x.isEmpty() -> y
            y.isEmpty() -> x
            else -> "$x $y"
        }
    }

    private fun retry(languageTag: String, extraLanguageTag: String?, delayMs: Long) {
        val id = sessionId
        mainHandler.postDelayed({
            if (id == sessionId) begin(languageTag, extraLanguageTag)
        }, delayMs)
    }

    // ------------------------------------------------------------------ take-your-time logic

    private fun cancelGrace() {
        graceRunnable?.let { mainHandler.removeCallbacks(it) }
        graceRunnable = null
    }

    /** Starts the "wait for the speaker to continue" timer; when it runs out the whole turn is delivered. */
    private fun armGrace() {
        cancelGrace()
        val id = sessionId
        val r = Runnable {
            graceRunnable = null
            if (id == sessionId) deliverTurn()
        }
        graceRunnable = r
        mainHandler.postDelayed(r, GRACE_MS)
    }

    /**
     * A segment finished (recognizer result, or an error after words were heard).
     * Keep the words and listen again, unless the user stopped it, nothing was heard, or the turn is too long.
     */
    private fun onSegmentDone(text: String) {
        val clean = text.trim()
        if (clean.isNotEmpty()) accumulated = join(accumulated, clean)
        val tooLong = System.currentTimeMillis() - turnStartedAt > MAX_SESSION_MS
        if (stopRequested || clean.isEmpty() || tooLong) {
            deliverTurn()
            return
        }
        lastPartial = ""
        armGrace()
        val id = sessionId
        // Posted: the old recognizer is destroyed outside its own callback.
        mainHandler.post {
            if (id == sessionId) begin(currentLanguage, currentExtraLanguage)
        }
    }

    /** Sends everything the speaker said in this turn to the listener, exactly once. */
    private fun deliverTurn() {
        cancelGrace()
        sessionId++ // anything still pending from this turn is ignored
        val text = accumulated.trim()
        accumulated = ""
        lastPartial = ""
        stopRequested = false
        try {
            recognizer?.cancel()
        } catch (e: Exception) {
            // Optional.
        }
        abandonFocus()
        listener?.onEnd()
        listener?.onResult(text)
    }

    // ------------------------------------------------------------------ recognizer

    private fun begin(languageTag: String, extraLanguageTag: String?) {
        releaseRecognizer()
        lastDetectedLanguage = null
        lastConfidence = -1f
        val offline = System.currentTimeMillis() < offlineUntil || !OfflineSpeech.isOnline(appContext)
        val created = try {
            OfflineSpeech.createRecognizer(appContext, offline)
        } catch (e: Exception) {
            if (accumulated.isNotBlank()) deliverTurn() else listener?.onError(SpeechRecognizer.ERROR_AUDIO)
            return
        }
        created.setRecognitionListener(object : RecognitionListener {
            override fun onReadyForSpeech(params: Bundle?) {
                listener?.onReady()
            }

            override fun onBeginningOfSpeech() {
                // The speaker is talking again: stop the waiting timer.
                cancelGrace()
            }

            override fun onRmsChanged(rmsdB: Float) {}

            override fun onBufferReceived(buffer: ByteArray?) {}

            override fun onEndOfSpeech() {
                // Not forwarded: the turn only ends after the grace window (see deliverTurn).
            }

            override fun onError(error: Int) {
                // Connection lost or no internet: retry right away with on-device recognition.
                if (OfflineSpeech.isNetworkError(error) && !offline) {
                    offlineUntil = System.currentTimeMillis() + 60_000L
                    retry(languageTag, extraLanguageTag, 0L)
                    return
                }
                // The offline language pack is missing but there is internet: go back to the online recognizer once.
                if ((error == ERROR_LANGUAGE_NOT_SUPPORTED || error == ERROR_LANGUAGE_UNAVAILABLE) &&
                    offline && OfflineSpeech.isOnline(appContext)
                ) {
                    offlineUntil = 0L
                    retry(languageTag, extraLanguageTag, 0L)
                    return
                }
                // The recognizer is still busy with the previous session: recreate it shortly (twice at most).
                if (error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY && busyRetries < MAX_BUSY_RETRIES) {
                    busyRetries++
                    retry(languageTag, extraLanguageTag, BUSY_RETRY_DELAY_MS)
                    return
                }
                val noSpeech = error == SpeechRecognizer.ERROR_NO_MATCH ||
                    error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT
                if (noSpeech) {
                    val heard = lastPartial
                    lastPartial = ""
                    // It heard words but could not finish the sentence: keep what it had instead of losing it.
                    if (heard.isNotBlank()) {
                        onSegmentDone(heard)
                        return
                    }
                    // Silence after earlier words: the speaker is done.
                    if (accumulated.isNotBlank()) {
                        deliverTurn()
                        return
                    }
                }
                // Real error (or nothing was heard at all): report it as before.
                cancelGrace()
                accumulated = ""
                stopRequested = false
                abandonFocus()
                listener?.onError(error)
            }

            override fun onResults(results: Bundle?) {
                val alternatives = results
                    ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    .orEmpty()
                val scores = results?.getFloatArray(SpeechRecognizer.CONFIDENCE_SCORES)
                lastDetectedLanguage =
                    if (android.os.Build.VERSION.SDK_INT >= 33) results?.getString("detected_language") else null

                var text = alternatives.firstOrNull().orEmpty()
                if (alternatives.size > 1) {
                    val picked = try {
                        candidatePicker?.invoke(alternatives)
                    } catch (e: Exception) {
                        null
                    }
                    if (!picked.isNullOrBlank()) text = picked
                }
                val index = alternatives.indexOf(text)
                lastConfidence = if (index >= 0) scores?.getOrNull(index) ?: -1f else -1f
                lastPartial = ""
                onSegmentDone(text)
            }

            override fun onPartialResults(partialResults: Bundle?) {
                val text = partialResults
                    ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    ?.firstOrNull()
                    .orEmpty()
                if (text.isNotBlank()) {
                    cancelGrace()
                    lastPartial = text
                    listener?.onPartial(join(accumulated, text))
                }
            }

            override fun onEvent(eventType: Int, params: Bundle?) {}
        })
        recognizer = created

        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(
                RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM
            )
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, languageTag)
            if (extraLanguageTag != null) {
                putExtra("android.speech.extra.EXTRA_ADDITIONAL_LANGUAGES", arrayOf(extraLanguageTag))
                val bothLanguages = arrayListOf(languageTag, extraLanguageTag)
                if (android.os.Build.VERSION.SDK_INT >= 33) {
                    putExtra(RecognizerIntent.EXTRA_ENABLE_LANGUAGE_DETECTION, true)
                    putStringArrayListExtra(RecognizerIntent.EXTRA_LANGUAGE_DETECTION_ALLOWED_LANGUAGES, bothLanguages)
                }
                if (android.os.Build.VERSION.SDK_INT >= 34) {
                    putExtra(RecognizerIntent.EXTRA_ENABLE_LANGUAGE_SWITCH, RecognizerIntent.LANGUAGE_SWITCH_BALANCED)
                    putStringArrayListExtra(RecognizerIntent.EXTRA_LANGUAGE_SWITCH_ALLOWED_LANGUAGES, bothLanguages)
                }
            }
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, MAX_ALTERNATIVES)
            putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, appContext.packageName)
            putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, offline)
            // A pause in the middle of a sentence must not end it.
            putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, COMPLETE_SILENCE_MS)
            putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, POSSIBLY_COMPLETE_SILENCE_MS)
            if (android.os.Build.VERSION.SDK_INT >= 33) {
                putStringArrayListExtra(RecognizerIntent.EXTRA_BIASING_STRINGS, VoiceVocabulary.biasing(languageTag))
            }
        }
        requestFocus()
        created.startListening(intent)
    }

    /**
     * The user tapped the mic while listening: finish now and deliver everything said so far
     * (no waiting for the silence window).
     */
    fun stop() {
        stopRequested = true
        if (graceRunnable != null) {
            // Between two segments: everything is already in [accumulated].
            deliverTurn()
            return
        }
        recognizer?.stopListening()
    }

    /** Aborts the current session without delivering results. */
    fun cancel() {
        sessionId++
        cancelGrace()
        accumulated = ""
        lastPartial = ""
        stopRequested = false
        recognizer?.cancel()
        abandonFocus()
    }

    fun destroy() {
        sessionId++
        cancelGrace()
        accumulated = ""
        lastPartial = ""
        stopRequested = false
        releaseRecognizer()
    }

    private fun releaseRecognizer() {
        abandonFocus()
        recognizer?.destroy()
        recognizer = null
    }

    /** Lowers music / videos of other apps while the microphone is listening (better recognition). */
    private fun requestFocus() {
        try {
            if (audioFocus != null) return
            val manager = appContext.getSystemService(AudioManager::class.java) ?: return
            val request = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
                .setAudioAttributes(
                    AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_ASSISTANT)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                        .build()
                )
                .setOnAudioFocusChangeListener { }
                .build()
            if (manager.requestAudioFocus(request) == AudioManager.AUDIOFOCUS_REQUEST_GRANTED) {
                audioFocus = request
            }
        } catch (e: Exception) {
            // Optional.
        }
    }

    private fun abandonFocus() {
        try {
            val request = audioFocus ?: return
            audioFocus = null
            appContext.getSystemService(AudioManager::class.java)?.abandonAudioFocusRequest(request)
        } catch (e: Exception) {
            // Optional.
        }
    }
}
'''


def main():
    if not os.path.exists(PATH):
        sys.exit("لم أجد الملف: %s\nشغّل setup.py أولاً ثم شغّل هذا الملف من نفس المجلد." % PATH)
    with open(PATH, encoding="utf-8") as f:
        old = f.read()
    # لازم يكون آخر إصدار (فيه candidatePicker و EXTRA_BIASING_STRINGS من تحديث الأوامر الصوتية v2)
    if "var candidatePicker" not in old or "EXTRA_BIASING_STRINGS" not in old:
        sys.exit("SpeechRecognizerManager.kt ليس بالنسخة المتوقعة (تحديث الأوامر الصوتية v2). لم يتم تعديل شيء.")
    if "GRACE_MS" in old:
        print(">> التعديل مطبّق من قبل، لا شيء لعمله.")
        return
    with open(PATH + ".bak", "w", encoding="utf-8", newline="\n") as f:
        f.write(old)
    with open(PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(KOTLIN)
    print(">> SPEECH PATCH applied: المتحدث ياخذ وقته؛ لا يُرسل الكلام إلا بعد 2.8 ثانية صمت (GRACE_MS)، والضغط على الميكروفون يُرسل فوراً.")
    print(">> نسخة احتياطية: " + PATH + ".bak")


if __name__ == "__main__":
    main()
