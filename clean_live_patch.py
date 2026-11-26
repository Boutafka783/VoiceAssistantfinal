#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
clean_live_patch.py: واجهة المحادثة المستمرة أنظف + إلغاء رنة الاستماع.

التشغيل من جذر المشروع، بعد setup.py و speech_patch.py و assistant_page_patch.py:
    python clean_live_patch.py

1) SpeechRecognizerManager.kt: يكتم أصوات النظام (MUSIC / NOTIFICATION / SYSTEM) لحظات حول بداية
   الاستماع ونهايته، فتختفي رنة Google. يرجّع الصوت لحاله بعد ~0.35 ثانية من جاهزية الميكروفون،
   وفيه مؤقت أمان (1.5 ثانية) حتى لا يبقى الصوت مكتوماً أبداً. لا يلمس صوت كان مكتوماً من المستخدم.
2) AssistantCallPage.kt: واجهة مبسطة: زر كتم صغير بالركن، الكرة والنص، سطر حالة خفيف،
   وأزرار سفلية أقل (حذفنا زر الميكروفون المكرر لأن الكرة هي الميكروفون).
"""
import os
import sys

_PKG = "app/src/main/java/com/zevorix/assistant"
SPEECH = _PKG + "/speech/SpeechRecognizerManager.kt"
PAGE = _PKG + "/ui/components/AssistantCallPage.kt"


def read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def replace_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        sys.exit("تعذّر التعديل (%s): وُجدت %d مطابقة بدل 1. لم يتغير شيء." % (label, n))
    return text.replace(old, new, 1)


# ----------------------------------------------------------------------------- speech

EARCON_CODE = '''    var listener: Listener? = null

    // ---- silence the recognizer's start / end "beep" ----
    private val earconStreams = intArrayOf(
        AudioManager.STREAM_MUSIC,
        AudioManager.STREAM_NOTIFICATION,
        AudioManager.STREAM_SYSTEM
    )
    private val mutedByUs = mutableListOf<Int>()
    private val unmuteRunnable = Runnable { unmuteEarcon() }

    /** Mutes the system sounds that carry the beep. A safety timer always restores them. */
    private fun muteEarcon() {
        try {
            val am = appContext.getSystemService(AudioManager::class.java) ?: return
            for (stream in earconStreams) {
                if (mutedByUs.contains(stream)) continue
                try {
                    if (am.isStreamMute(stream)) continue // the user muted it: leave it alone
                    am.adjustStreamVolume(stream, AudioManager.ADJUST_MUTE, 0)
                    mutedByUs.add(stream)
                } catch (e: Exception) {
                    // Some streams can be refused (Do Not Disturb): ignore.
                }
            }
        } catch (e: Exception) {
            // Optional.
        }
        mainHandler.removeCallbacks(unmuteRunnable)
        mainHandler.postDelayed(unmuteRunnable, EARCON_MUTE_MAX_MS)
    }

    /** Restores the sounds after [delayMs] (the beep plays right around "ready"). */
    private fun unmuteEarconSoon(delayMs: Long) {
        mainHandler.removeCallbacks(unmuteRunnable)
        mainHandler.postDelayed(unmuteRunnable, delayMs)
    }

    private fun unmuteEarcon() {
        mainHandler.removeCallbacks(unmuteRunnable)
        if (mutedByUs.isEmpty()) return
        try {
            val am = appContext.getSystemService(AudioManager::class.java)
            for (stream in mutedByUs) {
                try {
                    am?.adjustStreamVolume(stream, AudioManager.ADJUST_UNMUTE, 0)
                } catch (e: Exception) {
                    // Optional.
                }
            }
        } catch (e: Exception) {
            // Optional.
        }
        mutedByUs.clear()
    }
'''


def patch_speech():
    if not os.path.exists(SPEECH):
        sys.exit("لم أجد " + SPEECH)
    t = read(SPEECH)
    if "muteEarcon" in t:
        print(">> EARCON: مطبّق من قبل.")
        return
    if "GRACE_MS" not in t:
        sys.exit("شغّل speech_patch.py أولاً (SpeechRecognizerManager.kt ليس بالنسخة المتوقعة).")
    write(SPEECH + ".bak2", t)

    t = replace_once(t, "        private const val MAX_BUSY_RETRIES = 2\n",
                     "        private const val MAX_BUSY_RETRIES = 2\n\n"
                     "        /** Safety: the sounds are never kept muted longer than this. */\n"
                     "        private const val EARCON_MUTE_MAX_MS = 1500L\n\n"
                     "        /** How long after the microphone is ready the sounds stay muted (the beep plays around then). */\n"
                     "        private const val EARCON_AFTER_READY_MS = 350L\n", "constants")
    t = replace_once(t, "    var listener: Listener? = null\n", EARCON_CODE, "earcon code")
    t = replace_once(t, "        releaseRecognizer()\n        lastDetectedLanguage = null\n",
                     "        releaseRecognizer()\n        muteEarcon()\n        lastDetectedLanguage = null\n", "begin")
    t = replace_once(t, "                listener?.onReady()\n",
                     "                unmuteEarconSoon(EARCON_AFTER_READY_MS)\n                listener?.onReady()\n", "onReady")
    t = replace_once(t, "                // Not forwarded: the turn only ends after the grace window (see deliverTurn).\n",
                     "                // Not forwarded: the turn only ends after the grace window (see deliverTurn).\n"
                     "                // The recognizer plays its \"end\" beep here: keep the sounds muted until the next start.\n"
                     "                muteEarcon()\n", "onEndOfSpeech")
    t = replace_once(t, "        abandonFocus()\n        listener?.onEnd()\n        listener?.onResult(text)\n",
                     "        unmuteEarcon()\n        abandonFocus()\n        listener?.onEnd()\n        listener?.onResult(text)\n", "deliverTurn")
    t = replace_once(t, "        recognizer?.cancel()\n        abandonFocus()\n    }\n\n    fun destroy() {",
                     "        recognizer?.cancel()\n        unmuteEarcon()\n        abandonFocus()\n    }\n\n    fun destroy() {", "cancel")
    t = replace_once(t, "        stopRequested = false\n        releaseRecognizer()\n    }\n",
                     "        stopRequested = false\n        unmuteEarcon()\n        releaseRecognizer()\n    }\n", "destroy")
    t = replace_once(t, "                stopRequested = false\n                abandonFocus()\n                listener?.onError(error)\n",
                     "                stopRequested = false\n                unmuteEarcon()\n                abandonFocus()\n                listener?.onError(error)\n", "final error")
    write(SPEECH, t)
    print(">> EARCON applied: رنة الاستماع مكتومة (نسخة احتياطية: %s.bak2)" % SPEECH)


# ----------------------------------------------------------------------------- page

TOP_BAR = '''                // ---- Top bar: only the mute button, in the corner ----
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                    RoundButton(
                        icon = if (speakReplies) Icons.Filled.VolumeUp else Icons.Filled.VolumeOff,
                        description = if (speakReplies) {
                            language.tr("إيقاف الصوت (كتابة فقط)", "Mute (text only)")
                        } else {
                            language.tr("تشغيل الصوت", "Unmute")
                        },
                        active = !speakReplies,
                        activeColor = Color(0xFFE53935).copy(alpha = 0.85f),
                        onClick = onToggleSpeak
                    )
                }

'''


def patch_page():
    if not os.path.exists(PAGE):
        sys.exit("لم أجد " + PAGE + " (شغّل assistant_page_patch.py أولاً)")
    t = read(PAGE)
    if "// ---- Top bar" in t:
        print(">> CLEAN PAGE: مطبّق من قبل.")
        return
    write(PAGE + ".bak2", t)

    # 1) top: replace title + status + mute pill by one small icon button
    a = t.find("                // ---- Top: title, state, mute pill ----\n")
    b = t.find("                // ---- Middle: orb + live caption (or the full history) ----\n")
    if a < 0 or b < 0 or b < a:
        sys.exit("تعذّر إيجاد قسم الأعلى في AssistantCallPage.kt. لم يتغير شيء.")
    t = t[:a] + TOP_BAR + t[b:]

    t = replace_once(t, "import androidx.compose.material.icons.filled.Mic\n",
                     "import androidx.compose.material.icons.filled.Mic\n"
                     "import androidx.compose.material.icons.filled.VolumeOff\n"
                     "import androidx.compose.material.icons.filled.VolumeUp\n", "imports")

    # 2) light status line under the orb
    t = replace_once(
        t, "                            LiveOrb(status = status, onClick = onMicClick)\n",
        "                            LiveOrb(status = status, onClick = onMicClick)\n"
        "                            Text(\n"
        "                                text = label,\n"
        "                                color = Color.White.copy(alpha = 0.45f),\n"
        "                                fontSize = 13.sp,\n"
        "                                textAlign = TextAlign.Center,\n"
        "                                modifier = Modifier.padding(top = 6.dp)\n"
        "                            )\n", "status line")

    # 3) remove the placeholder hint when there is no caption
    a = t.find("                                } else {\n                                    Text(\n                                        text = language.tr(\n"
               "                                            \"تحدّث معي مباشرة")
    if a < 0:
        sys.exit("تعذّر إيجاد نص التلميح. لم يتغير شيء.")
    end_marker = "                                }\n                            }\n                        }\n                    }\n                }\n"
    e = t.find(end_marker, a)
    if e < 0:
        sys.exit("تعذّر إيجاد نهاية نص التلميح. لم يتغير شيء.")
    t = t[:a] + "                                }\n" + t[e + len("                                }\n"):]

    # 4) bottom row: drop the duplicate mic button (the orb is the mic)
    mic = ("                    RoundButton(\n"
           "                        icon = Icons.Filled.Mic,\n"
           "                        description = language.tr(\"الميكروفون\", \"Microphone\"),\n"
           "                        active = status == AssistantStatus.LISTENING,\n"
           "                        activeColor = Color(0xFF2F72B3),\n"
           "                        onClick = onMicClick\n"
           "                    )\n")
    t = replace_once(t, mic, "", "mic button")

    write(PAGE, t)
    print(">> CLEAN PAGE applied: واجهة مبسطة (نسخة احتياطية: %s.bak2)" % PAGE)


if __name__ == "__main__":
    patch_speech()
    patch_page()
