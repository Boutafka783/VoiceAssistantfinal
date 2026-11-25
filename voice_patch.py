#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# voice_patch.py — يُشغَّل من جذر المشروع بعد setup.py (والباتشات الأخرى):  python voice_patch.py
# يجعل أعطال الصوت البشري ظاهرة في Logcat (بدل الرجوع الصامت إلى صوت الهاتف):
#   HumanVoice: voice asked=Leda got=Leda model=gemini-2.5-flash-preview-tts
#   HumanVoice: TTS HTTP 502 voice=Leda body=...
# مطلوب مع index.js الجديد (يرسل X-Voice و X-Model ويجرّب موديلات TTS أحدث عند فشل القديمة).
import os
_FILE = "app/src/main/java/com/zevorix/assistant/speech/HumanVoicePlayer.kt"

with open(_FILE, "r", encoding="utf-8") as f:
    text = f.read()
if "voice asked=" in text:
    print(">> VOICE LOG: already applied.")
    raise SystemExit(0)

OLD1 = (
    "                if (!response.isSuccessful) {\n"
    "                    Log.w(\"HumanVoice\", \"TTS HTTP ${response.code}\")\n"
    "                    return null\n"
    "                }\n"
    "                val bytes = response.body?.bytes() ?: return null\n"
)
NEW1 = (
    "                if (!response.isSuccessful) {\n"
    "                    val errBody = try { response.body?.string().orEmpty().take(160) } catch (_: Exception) { \"\" }\n"
    "                    Log.w(\"HumanVoice\", \"TTS HTTP ${response.code} voice=$voiceId body=$errBody\")\n"
    "                    return null\n"
    "                }\n"
    "                Log.d(\"HumanVoice\", \"voice asked=$voiceId got=${response.header(\"X-Voice\")} model=${response.header(\"X-Model\")}\")\n"
    "                val bytes = response.body?.bytes() ?: return null\n"
)
if text.count(OLD1) != 1:
    raise RuntimeError("HumanVoicePlayer.kt: expected exactly one fetchPcm block (found {}). Run setup.py first.".format(text.count(OLD1)))
with open(_FILE, "w", encoding="utf-8", newline="\n") as f:
    f.write(text.replace(OLD1, NEW1, 1))
print(">> VOICE LOG applied: HumanVoicePlayer now logs the requested/returned voice and the server error body.")
