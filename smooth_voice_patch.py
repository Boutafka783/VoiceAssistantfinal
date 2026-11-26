#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
smooth_voice_patch.py: صوت المتحدث بلا تقطيع.

التشغيل من جذر المشروع، بعد setup.py (وبعد voice_patch.py لو استعملته):
    python smooth_voice_patch.py

HumanVoicePlayer.kt:
  1) ملء مسبق: أول مقطع يُكتب كله في AudioTrack قبل play()، فلا يبدأ الصوت على بافر فارغ.
  2) بافر ثانيتين بدل ثانية، وخيط التشغيل بأولوية الصوت (URGENT_AUDIO).
  3) كل مقطع يُقصّ منه الصمت الطويل بالأطراف ويُطبَّق عليه تلاشٍ قصير (8 ms) في البداية والنهاية:
     يزول الطقطقة بين الجمل، والوقفات الطويلة بين المقاطع.
  4) جلب مسبق لـ 3 مقاطع بدل 2، فيقل الانتظار لو الخادم بطيء.

AppearancePrefs.kt:
  5) «المقاطعة بالصوت» تصير مطفأة افتراضياً (تبقى في الإعدادات). السبب: عند تشغيلها يفتح التطبيق الميكروفون
     (VOICE_COMMUNICATION) أثناء كلام المساعد، فيتغير توجيه الصوت في كثير من الهواتف، وصدى صوته قد
     يُعتبر مقاطعة فيُقطع الكلام في المنتصف. في صفحة المحادثة تقدر تقاطع بالضغط على الكرة.
     من كان حافظاً للإعداد قبل (غيّره بنفسه) لا يتأثر.
"""
import os
import sys

_PKG = "app/src/main/java/com/zevorix/assistant"
PLAYER = _PKG + "/speech/HumanVoicePlayer.kt"
PREFS = _PKG + "/ui/theme/AppearancePrefs.kt"


def read(p):
    with open(p, "r", encoding="utf-8") as f:
        return f.read()


def write(p, t):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)


def once(t, old, new, label):
    n = t.count(old)
    if n != 1:
        sys.exit("تعذّر التعديل (%s): وُجدت %d مطابقة بدل 1. لم يتغير شيء." % (label, n))
    return t.replace(old, new, 1)


SMOOTH_FUN = '''
    /**
     * Cuts long silence at both ends of a piece and fades the edges (8 ms), so pieces join without clicks
     * and without the long pauses the TTS adds at the end of every piece. 16-bit mono little-endian, 24 kHz.
     */
    private fun smooth(pcm: ByteArray): ByteArray {
        val n = pcm.size / 2
        if (n < 2400) return pcm
        fun sample(i: Int): Int = (pcm[2 * i].toInt() and 0xFF) or (pcm[2 * i + 1].toInt() shl 8)
        val quiet = 350
        var first = 0
        while (first < n && Math.abs(sample(first)) < quiet) first++
        var last = n - 1
        while (last > first && Math.abs(sample(last)) < quiet) last--
        if (last - first < 1200) return pcm // nearly silent: leave it alone
        val keepBefore = 24000 * 40 / 1000   // keep 40 ms of the quiet lead-in
        val keepAfter = 24000 * 120 / 1000   // keep 120 ms of the tail so the sentence does not sound chopped
        val from = maxOf(0, first - keepBefore)
        val to = minOf(n, last + keepAfter)
        val out = ByteArray((to - from) * 2)
        System.arraycopy(pcm, from * 2, out, 0, out.size)
        val count = to - from
        val fade = minOf(24000 * 8 / 1000, count / 2)
        for (i in 0 until fade) {
            val gain = i.toFloat() / fade
            for (k in intArrayOf(i, count - 1 - i)) {
                val v = ((out[2 * k].toInt() and 0xFF) or (out[2 * k + 1].toInt() shl 8)).toShort().toInt()
                val s = (v * gain).toInt()
                out[2 * k] = (s and 0xFF).toByte()
                out[2 * k + 1] = ((s shr 8) and 0xFF).toByte()
            }
        }
        return out
    }
'''


def patch_player():
    if not os.path.exists(PLAYER):
        sys.exit("لم أجد " + PLAYER)
    t = read(PLAYER)
    if "private fun smooth(" in t:
        print(">> SMOOTH VOICE: مطبّق من قبل.")
        return
    if "PREFETCH" not in t or "createTrack(alarm)" not in t:
        sys.exit("HumanVoicePlayer.kt ليس بالنسخة المتوقعة (شغّل setup.py كاملاً أولاً).")
    write(PLAYER + ".bak3", t)

    # high priority audio thread
    t = once(t, "        Thread {\n            val pool = java.util.concurrent.Executors.newFixedThreadPool(PREFETCH)\n",
             "        Thread {\n"
             "            try { android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_URGENT_AUDIO) } catch (_: Exception) { }\n"
             "            val pool = java.util.concurrent.Executors.newFixedThreadPool(PREFETCH)\n", "thread priority")

    # pre-fill the first piece, then play (instead of play() on an empty buffer)
    t = once(
        t,
        "                    var t = track\n"
        "                    if (t == null) {\n"
        "                        t = createTrack(alarm)\n"
        "                        track = t\n"
        "                        currentTrack = t\n"
        "                        t.play()\n"
        "                        main.post { if (gen == generation) onStarted() }\n"
        "                    }\n"
        "                    var offset = 0\n",
        "                    var t = track\n"
        "                    var offset = 0\n"
        "                    if (t == null) {\n"
        "                        t = createTrack(alarm)\n"
        "                        track = t\n"
        "                        currentTrack = t\n"
        "                        // Pre-fill: the first part of the first piece goes into the buffer BEFORE play(),\n"
        "                        // so playback never starts on an empty buffer.\n"
        "                        val prefill = minOf(pcm.size, PREFILL_BYTES)\n"
        "                        while (offset < prefill && gen == generation) {\n"
        "                            val w = t.write(pcm, offset, prefill - offset)\n"
        "                            if (w <= 0) break\n"
        "                            offset += w\n"
        "                        }\n"
        "                        t.play()\n"
        "                        main.post { if (gen == generation) onStarted() }\n"
        "                    }\n", "prefill")

    # bigger blocks per write
    t = once(t, "                        val chunk = minOf(4800, pcm.size - offset)\n",
             "                        val chunk = minOf(9600, pcm.size - offset)\n", "write block")

    # 2 seconds buffer
    t = once(t, "            .setBufferSizeInBytes(maxOf(minBuf, 24000 * 2))\n",
             "            .setBufferSizeInBytes(maxOf(minBuf, 24000 * 2 * 2))\n", "buffer")

    # smooth every fetched piece (before caching)
    t = once(t, "                if (bytes.isEmpty()) return null\n                cache.put(cacheKey, bytes)\n                bytes\n",
             "                if (bytes.isEmpty()) return null\n                val clean = smooth(bytes)\n                cache.put(cacheKey, clean)\n                clean\n", "smooth call")

    t = once(t, "    private fun createTrack(alarm: Boolean): AudioTrack {\n",
             SMOOTH_FUN + "\n    private fun createTrack(alarm: Boolean): AudioTrack {\n", "smooth fun")

    t = once(t, "private const val PREFETCH = 2\n",
             "private const val PREFETCH = 3\n\n/** 0.5 s of audio (24 kHz, 16-bit mono) is written before play() starts. */\nprivate const val PREFILL_BYTES = 24000\n", "constants")
    write(PLAYER, t)
    print(">> SMOOTH VOICE applied: ملء مسبق + بافر 2 ثانية + قصّ الصمت وتلاشٍ بين المقاطع + جلب مسبق 3 (نسخة احتياطية: %s.bak3)" % PLAYER)


def patch_prefs():
    if not os.path.exists(PREFS):
        print(">> (تخطّي) لم أجد " + PREFS)
        return
    t = read(PREFS)
    old = "bargeIn = p.getBoolean(KEY_BARGE_IN, true)"
    if old not in t:
        print(">> BARGE-IN: الافتراضي معدّل من قبل.")
        return
    t = once(t, old, "bargeIn = p.getBoolean(KEY_BARGE_IN, false)", "bargeIn default")
    t = once(t, "    var bargeIn: Boolean by mutableStateOf(true)\n", "    var bargeIn: Boolean by mutableStateOf(false)\n", "bargeIn init")
    write(PREFS, t)
    print(">> BARGE-IN: المقاطعة بالصوت مطفأة افتراضياً (تُفعَّل من الإعدادات > المظهر).")


if __name__ == "__main__":
    patch_player()
    patch_prefs()
