#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
call_ui_patch.py: صفحة المحادثة المستمرة بلا نص "أستمع إليك…" وبلا مؤقت، ومقاطعة أقل تأثراً بصدى المساعد.

التشغيل من جذر المشروع بعد live_tune_patch.py late (بعد pro_live_ui_patch):
    python call_ui_patch.py

1) AssistantCallPage.kt:
   - حالة LISTENING لا تعرض أي نص تحت الكرة (كان يومض كل بضع ثوانٍ مع إعادة تشغيل الميكروفون).
   - يُحذف عدّاد مدة المكالمة من الترويسة (والحلقة التي تحدّثه كل ثانية). يبقى عنوان "المساعد".
2) BargeInDetector.kt: عتبات أعلى حتى لا يقطع المساعد نفسه بصدى صوته من السماعة، مع بقاء المقاطعة
   بصوتك الواضح (أو بالضغط على الكرة). القيم في آخر الملف ويمكن ضبطها.
"""
import re
import sys

PKG = "app/src/main/java/com/zevorix/assistant"
PAGE = PKG + "/ui/components/AssistantCallPage.kt"
BARGE = PKG + "/speech/BargeInDetector.kt"
MARK = "CALL_UI_PATCH_V1"


def read(p):
    with open(p, "r", encoding="utf-8") as f:
        return f.read()


def write(p, t):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)


def patch_page():
    t = read(PAGE)
    if MARK in t:
        print(">> CALL UI: page already patched.")
        return

    # 1) no "listening" text
    t, n = re.subn(
        r'AssistantStatus\.LISTENING -> (?:pick|language\.tr)\("أستمع إليك…", "Listening…"\)',
        'AssistantStatus.LISTENING -> "" // ' + MARK,
        t,
    )
    if n != 1:
        sys.exit("ERROR: listening label found %d times in AssistantCallPage.kt (expected 1)" % n)

    # 2) no call timer (ticker + text)
    ticker = (
        "    var callSeconds by remember { mutableStateOf(0) }\n"
        "    LaunchedEffect(Unit) {\n"
        "        while (true) {\n"
        "            delay(1000)\n"
        "            callSeconds += 1\n"
        "        }\n"
        "    }\n"
        "    val timerText = String.format(java.util.Locale.US, \"%02d:%02d\", callSeconds / 60, callSeconds % 60)\n"
    )
    if t.count(ticker) != 1:
        sys.exit("ERROR: call timer ticker not found exactly once (run pro_live_ui_patch first)")
    t = t.replace(ticker, "", 1)

    text_block = (
        "                        Text(\n"
        "                            text = timerText,\n"
        "                            color = Color.White.copy(alpha = 0.55f),\n"
        "                            fontSize = 13.sp,\n"
        "                            modifier = Modifier.padding(top = 2.dp)\n"
        "                        )\n"
    )
    if t.count(text_block) != 1:
        sys.exit("ERROR: timer Text not found exactly once in AssistantCallPage.kt")
    t = t.replace(text_block, "", 1)
    if "timerText" in t or "callSeconds" in t:
        sys.exit("ERROR: timer references remain in AssistantCallPage.kt")
    write(PAGE, t)
    print(">> CALL UI: removed the listening text and the call timer.")


def patch_barge():
    t = read(BARGE)
    if MARK in t:
        print(">> CALL UI: barge-in already tuned.")
        return
    for pat, new in (
        (r"const val MIN_RMS = [0-9.]+", "const val MIN_RMS = 2600.0"),
        (r"const val ECHO_FACTOR = [0-9.]+", "const val ECHO_FACTOR = 3.0"),
        (r"const val NEED_FRAMES = [0-9]+", "const val NEED_FRAMES = 15"),
    ):
        t, n = re.subn(pat, new, t)
        if n != 1:
            sys.exit("ERROR: BargeInDetector constant %r found %d times" % (pat, n))
    t = t.rstrip("\n") + "\n// " + MARK + " (MIN_RMS 2600, ECHO_FACTOR 3.0, NEED_FRAMES 15: less sensitive to the assistant's own echo)\n"
    write(BARGE, t)
    print(">> CALL UI: barge-in made less sensitive to the assistant's own voice.")


patch_page()
patch_barge()
