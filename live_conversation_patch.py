#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
live_conversation_patch.py: محادثة حيّة حقيقية.

التشغيل من جذر المشروع، بعد setup.py و characters_patch.py و assistant_page_patch.py
و speech_patch.py و clean_live_patch.py و smooth_voice_patch.py:
    python live_conversation_patch.py

ماذا يفعل (في صفحة المحادثة المستمرة فقط، سواء «بدون شخصية» أو مع شخصية):
  1) المقاطعة بالصوت تعمل دائماً أثناء المحادثة الحيّة (حتى لو كانت مطفأة في الإعدادات):
     المستخدم يبدأ الكلام والمساعد يتكلم -> المساعد يسكت فوراً ويستمع للمستخدم من جديد.
  2) الضغط على الكرة أثناء كلام المساعد يفعل نفس الشيء (يسكت ويستمع) بدل أن ينهي المحادثة.
  3) المحادثة الحيّة لا تتوقف بعد 3 مرات صمت: تبقى تستمع ما دامت الصفحة مفتوحة.
  4) بعد أن ينهي المساعد كلامه يفتح الميكروفون بعد 0.4 ثانية بدل ثانية.
  5) كاشف المقاطعة أقل حساسية لصدى صوت المساعد نفسه (12 إطاراً متتالياً وعتبة أعلى)، حتى لا يقطع نفسه.
  6) علامات المراجع مثل [1] تُحذف من النص المعروض ومن الصوت المنطوق.
  7) اللغة: في المحادثة الحيّة الميكروفون لا يلتزم بلغة التطبيق. يبدأ بالعربية ويتبع لغة آخر جملة قلتها
     (مع اللغة الأخرى كإضافية)، والرد يكون بلغة كلامك. فلو التطبيق إنجليزي وتتكلم عربي، يسمعك ويرد بالعربية.
  8) المقاطعة بالصوت لا تعمل في أول ~1.8 ثانية من كلام المساعد (فترة تعلّم صدى صوته؛ كاتم الصدى يحتاج وقتاً
     ليستقر، وكان صدى المساعد يُحسب مقاطعة فيسكت بعد ثانية). الضغط على الكرة يقاطع في أي وقت.
  الاستماع بلا رنة يأتي من clean_live_patch.py (يُكتم عند كل بداية استماع، وهذا يشمل ما بعد المقاطعة).
"""
import os
import sys

_PKG = "app/src/main/java/com/zevorix/assistant"
VM = _PKG + "/viewmodel/MainViewModel.kt"
BARGE = _PKG + "/speech/BargeInDetector.kt"
PAGE = _PKG + "/ui/components/AssistantCallPage.kt"
PLAYER = _PKG + "/speech/HumanVoicePlayer.kt"


def read(p):
    with open(p, "r", encoding="utf-8") as f:
        return f.read()


def write(p, t):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)


def need(p):
    if not os.path.exists(p):
        sys.exit("لم أجد الملف: " + p)


def once(t, old, new, label):
    n = t.count(old)
    if n != 1:
        sys.exit("تعذّر التعديل (%s): وُجدت %d مطابقة بدل 1. لم يتغير شيء في هذا الملف." % (label, n))
    return t.replace(old, new, 1)


def patch_vm():
    need(VM)
    t = read(VM)
    if "fun isLiveCall()" in t:
        print(">> LIVE (ViewModel): مطبّق من قبل.")
        return
    write(VM + ".bak4", t)

    # helper: is the live conversation page (assistant page or a character call) open?
    t = once(
        t,
        "    /** The user started talking over the assistant: cut its voice at once and listen to them. */\n"
        "    private fun onBargeIn() {\n",
        "    /** True while the live conversation page is open (normal assistant page or a character call). */\n"
        "    private fun isLiveCall(): Boolean =\n"
        "        com.zevorix.assistant.data.ReplyModeStore.pageActive.value ||\n"
        "            com.zevorix.assistant.data.CharacterStore.active.value != null\n"
        "\n"
        "    /** The user started talking over the assistant: cut its voice at once and listen to them. */\n"
        "    private fun onBargeIn() {\n",
        "helper")

    # 1) barge-in is always on during the live conversation
    t = once(
        t,
        "            if (speaking && isForeground && com.zevorix.assistant.ui.theme.AppearancePrefs.bargeIn) {\n",
        "            if (speaking && isForeground &&\n"
        "                (com.zevorix.assistant.ui.theme.AppearancePrefs.bargeIn || isLiveCall())\n"
        "            ) {\n",
        "barge-in condition")

    # 2) tapping the orb while the assistant talks = stop and listen again (in the live page)
    t = once(
        t,
        "            AssistantStatus.SPEAKING -> {\n"
        "                // Tapping while the assistant talks interrupts it and ends the hands-free loop.\n"
        "                conversationActive = false\n"
        "                restartJob?.cancel()\n"
        "                tts.stop()\n"
        "                _uiState.update { it.copy(status = AssistantStatus.IDLE) }\n"
        "            }\n",
        "            AssistantStatus.SPEAKING -> {\n"
        "                if (isLiveCall()) {\n"
        "                    // Live conversation: the assistant goes quiet and listens to the user again.\n"
        "                    onBargeIn()\n"
        "                } else {\n"
        "                    // Tapping while the assistant talks interrupts it and ends the hands-free loop.\n"
        "                    conversationActive = false\n"
        "                    restartJob?.cancel()\n"
        "                    tts.stop()\n"
        "                    _uiState.update { it.copy(status = AssistantStatus.IDLE) }\n"
        "                }\n"
        "            }\n",
        "toggleListening")

    # 3) the live conversation never gives up after a few silences
    t = once(t, "            if (silentStrikes < MAX_SILENT_STRIKES) {\n",
             "            if (silentStrikes < MAX_SILENT_STRIKES || isLiveCall()) {\n", "silent strikes")

    # 4) faster reopening of the microphone
    t = once(t, "        const val RESTART_DELAY_MS = 1000L\n", "        const val RESTART_DELAY_MS = 400L\n", "restart delay")
    write(VM, t)
    print(">> LIVE (ViewModel): مقاطعة دائمة + الكرة تقاطع وتستمع + لا توقف بعد الصمت + إعادة الاستماع بعد 0.4s (نسخة احتياطية: %s.bak4)" % VM)


def patch_language():
    need(VM)
    t = read(VM)
    if "_translatorMode.value || isLiveCall()" in t:
        print(">> LIVE (language): مطبّق من قبل.")
        return
    # recognizer: primary = last spoken language, the other one as extra (same logic the translator mode uses)
    t = once(t, "        if (_translatorMode.value) {\n            val primary = translatorPrimary\n",
             "        if (_translatorMode.value || isLiveCall()) {\n            val primary = translatorPrimary\n", "listen language")
    # learn the spoken language after every sentence
    t = once(t, "                if (_translatorMode.value && text.isNotBlank()) updateTranslatorPrimary(text)\n",
             "                if ((_translatorMode.value || isLiveCall()) && text.isNotBlank()) updateTranslatorPrimary(text)\n", "learn language")
    # tapping the orb must not reset the listening language to the app language during a live call
    t = once(t, "                translatorPrimary = _uiState.value.language\n                startListening()\n",
             "                if (!isLiveCall()) translatorPrimary = _uiState.value.language\n                startListening()\n", "tap language")
    write(VM, t)
    print(">> LIVE (language): الميكروفون يتبع لغة كلامك (عربي/إنجليزي) والرد بنفس لغتك.")


def patch_barge():
    need(BARGE)
    t = read(BARGE)
    if "const val LEARN_MS = 1800L" in t:
        print(">> LIVE (BargeIn): مطبّق من قبل.")
        return
    t = once(t, "        const val LEARN_MS = 600L\n", "        const val LEARN_MS = 1800L\n", "LEARN_MS")
    t = once(t, "        const val MIN_RMS = 1500.0\n", "        const val MIN_RMS = 2200.0\n", "MIN_RMS")
    t = once(t, "        const val ECHO_FACTOR = 1.8\n", "        const val ECHO_FACTOR = 2.4\n", "ECHO_FACTOR")
    t = once(t, "        const val NEED_FRAMES = 10\n", "        const val NEED_FRAMES = 12\n", "NEED_FRAMES")
    write(BARGE, t)
    print(">> LIVE (BargeIn): كاشف المقاطعة أقل حساسية لصدى صوت المساعد.")


CITE_CAPTION = 'text = captionText.replace(Regex("\\\\s*\\\\[\\\\d+(?:\\\\s*,\\\\s*\\\\d+)*\\\\]"), ""),\n'
CITE_SPEECH = '        t = t.replace(Regex("\\\\[\\\\d+(?:\\\\s*,\\\\s*\\\\d+)*\\\\]"), " ")\n'


def patch_citations():
    need(PAGE)
    need(PLAYER)
    p = read(PAGE)
    if "captionText.replace(Regex" not in p:
        p = once(p, "                                        text = captionText,\n",
                 "                                        " + CITE_CAPTION, "caption")
        write(PAGE, p)
    s = read(PLAYER)
    if "\\\\[\\\\d+(?:" not in s:
        s = once(s, '        t = t.replace(Regex("https?://\\\\S+"), " ")\n',
                 CITE_SPEECH + '        t = t.replace(Regex("https?://\\\\S+"), " ")\n', "speech citations")
        write(PLAYER, s)
    print(">> LIVE (citations): علامات [1] تُحذف من النص المعروض ومن الصوت.")


if __name__ == "__main__":
    patch_vm()
    patch_language()
    patch_barge()
    patch_citations()
