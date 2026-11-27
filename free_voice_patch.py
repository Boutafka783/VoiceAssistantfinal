#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
free_voice_patch.py: الصوت البشري المجاني (Edge TTS) داخل التطبيق.

المشكلة: الخادم (index.js) يجرّب Edge TTS المجاني أولاً ويرجع MP3 (audio/mpeg)، لكن HumanVoicePlayer
يكتب أي رد كأنه PCM خام 24kHz، فيصدر ضجيجاً أو يفشل، ثم يرجع التطبيق إلى صوت الهاتف.

الحل: إذا كان Content-Type للرد mp3 يُفكّ ترميزه إلى PCM (24kHz، أحادي) بـ MediaExtractor + MediaCodec
قبل تشغيله. وإذا لم يكن mp3 (احتياطي Gemini) يبقى كما كان.

التشغيل من جذر المشروع بعد setup.py وبعد كل الباتشات التي تعدّل HumanVoicePlayer.kt:
    python free_voice_patch.py
"""
import sys

FILE = "app/src/main/java/com/zevorix/assistant/speech/HumanVoicePlayer.kt"
MARK = "FREE_VOICE_MP3_V1"

ANCHOR = "                val bytes = response.body?.bytes() ?: return null\n"
REPLACEMENT = (
    "                val raw = response.body?.bytes() ?: return null\n"
    "                val ctype = response.header(\"Content-Type\").orEmpty().lowercase()\n"
    "                val bytes = if (ctype.contains(\"mpeg\") || ctype.contains(\"mp3\")) {\n"
    "                    mp3ToPcm(raw) ?: run { Log.w(\"HumanVoice\", \"mp3 decode failed (${raw.size} bytes)\"); return null }\n"
    "                } else raw\n"
)

HELPER = r'''
    // FREE_VOICE_MP3_V1
    /** Edge TTS answers MP3 (24 kHz mono); AudioTrack needs raw 16-bit PCM. Returns 24 kHz mono PCM, or null on failure. */
    private fun mp3ToPcm(mp3: ByteArray): ByteArray? {
        val extractor = android.media.MediaExtractor()
        var codec: android.media.MediaCodec? = null
        try {
            extractor.setDataSource(object : android.media.MediaDataSource() {
                override fun readAt(position: Long, buffer: ByteArray, offset: Int, size: Int): Int {
                    if (position >= mp3.size) return -1
                    val n = minOf(size, mp3.size - position.toInt())
                    System.arraycopy(mp3, position.toInt(), buffer, offset, n)
                    return n
                }
                override fun getSize(): Long = mp3.size.toLong()
                override fun close() {}
            })
            var trackIndex = -1
            for (i in 0 until extractor.trackCount) {
                val mime = extractor.getTrackFormat(i).getString(android.media.MediaFormat.KEY_MIME) ?: continue
                if (mime.startsWith("audio/")) { trackIndex = i; break }
            }
            if (trackIndex < 0) return null
            extractor.selectTrack(trackIndex)
            val format = extractor.getTrackFormat(trackIndex)
            val mime = format.getString(android.media.MediaFormat.KEY_MIME) ?: return null
            var rate = if (format.containsKey(android.media.MediaFormat.KEY_SAMPLE_RATE)) format.getInteger(android.media.MediaFormat.KEY_SAMPLE_RATE) else 24000
            var channels = if (format.containsKey(android.media.MediaFormat.KEY_CHANNEL_COUNT)) format.getInteger(android.media.MediaFormat.KEY_CHANNEL_COUNT) else 1
            val dec = android.media.MediaCodec.createDecoderByType(mime)
            codec = dec
            dec.configure(format, null, null, 0)
            dec.start()
            val out = java.io.ByteArrayOutputStream()
            val info = android.media.MediaCodec.BufferInfo()
            var inputDone = false
            var outputDone = false
            val deadline = System.currentTimeMillis() + 15_000
            while (!outputDone && System.currentTimeMillis() < deadline) {
                if (!inputDone) {
                    val inIdx = dec.dequeueInputBuffer(10_000)
                    if (inIdx >= 0) {
                        val buf = dec.getInputBuffer(inIdx) ?: return null
                        val n = extractor.readSampleData(buf, 0)
                        if (n < 0) {
                            dec.queueInputBuffer(inIdx, 0, 0, 0, android.media.MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                            inputDone = true
                        } else {
                            dec.queueInputBuffer(inIdx, 0, n, extractor.sampleTime, 0)
                            extractor.advance()
                        }
                    }
                }
                val outIdx = dec.dequeueOutputBuffer(info, 10_000)
                if (outIdx >= 0) {
                    val ob = dec.getOutputBuffer(outIdx)
                    if (ob != null && info.size > 0) {
                        val chunk = ByteArray(info.size)
                        ob.position(info.offset)
                        ob.get(chunk)
                        out.write(chunk)
                    }
                    dec.releaseOutputBuffer(outIdx, false)
                    if (info.flags and android.media.MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) outputDone = true
                } else if (outIdx == android.media.MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    val of = dec.outputFormat
                    if (of.containsKey(android.media.MediaFormat.KEY_SAMPLE_RATE)) rate = of.getInteger(android.media.MediaFormat.KEY_SAMPLE_RATE)
                    if (of.containsKey(android.media.MediaFormat.KEY_CHANNEL_COUNT)) channels = of.getInteger(android.media.MediaFormat.KEY_CHANNEL_COUNT)
                }
            }
            var pcm = out.toByteArray()
            if (pcm.size < 400) return null
            // stereo -> mono
            if (channels == 2) {
                val frames = pcm.size / 4
                val mono = ByteArray(frames * 2)
                for (i in 0 until frames) {
                    val l = (pcm[i * 4].toInt() and 0xFF) or (pcm[i * 4 + 1].toInt() shl 8)
                    val r = (pcm[i * 4 + 2].toInt() and 0xFF) or (pcm[i * 4 + 3].toInt() shl 8)
                    val m = (l + r) / 2
                    mono[i * 2] = (m and 0xFF).toByte()
                    mono[i * 2 + 1] = ((m shr 8) and 0xFF).toByte()
                }
                pcm = mono
            }
            // other sample rate -> 24 kHz (linear interpolation)
            if (rate != 24000 && rate > 0) {
                val inSamples = pcm.size / 2
                val outSamples = (inSamples.toLong() * 24000L / rate).toInt()
                val res = ByteArray(outSamples * 2)
                for (i in 0 until outSamples) {
                    val pos = i.toDouble() * rate / 24000.0
                    val i0 = pos.toInt().coerceAtMost(inSamples - 1)
                    val i1 = (i0 + 1).coerceAtMost(inSamples - 1)
                    val frac = pos - i0
                    val s0 = ((pcm[i0 * 2].toInt() and 0xFF) or (pcm[i0 * 2 + 1].toInt() shl 8)).toShort().toInt()
                    val s1 = ((pcm[i1 * 2].toInt() and 0xFF) or (pcm[i1 * 2 + 1].toInt() shl 8)).toShort().toInt()
                    val v = (s0 + (s1 - s0) * frac).toInt()
                    res[i * 2] = (v and 0xFF).toByte()
                    res[i * 2 + 1] = ((v shr 8) and 0xFF).toByte()
                }
                pcm = res
            }
            return pcm
        } catch (e: Exception) {
            Log.w("HumanVoice", "mp3ToPcm: ${e.message}")
            return null
        } finally {
            try { codec?.stop() } catch (_: Exception) { }
            try { codec?.release() } catch (_: Exception) { }
            try { extractor.release() } catch (_: Exception) { }
        }
    }
'''

SECOND_ANCHOR = "    private fun createTrack(alarm: Boolean): AudioTrack {"


def main():
    try:
        with open(FILE, "r", encoding="utf-8") as f:
            t = f.read()
    except FileNotFoundError:
        sys.exit("ERROR: %s not found. Run setup.py first." % FILE)
    if MARK in t:
        print(">> FREE VOICE: already applied.")
        return
    if t.count(ANCHOR) != 1:
        sys.exit("ERROR: fetchPcm anchor found %d times (expected 1) in HumanVoicePlayer.kt" % t.count(ANCHOR))
    if t.count(SECOND_ANCHOR) != 1:
        sys.exit("ERROR: createTrack anchor found %d times (expected 1) in HumanVoicePlayer.kt" % t.count(SECOND_ANCHOR))
    t = t.replace(ANCHOR, REPLACEMENT, 1)
    t = t.replace(SECOND_ANCHOR, HELPER.lstrip("\n") + "\n" + SECOND_ANCHOR, 1)
    with open(FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)
    print(">> FREE VOICE applied: HumanVoicePlayer decodes Edge TTS MP3 to PCM.")


main()
