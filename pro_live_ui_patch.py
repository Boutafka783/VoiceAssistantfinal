#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pro_live_ui_patch.py: صفحة المحادثة الحية بمظهر احترافي أكثر (AssistantCallPage.kt).

التشغيل من جذر المشروع، بعد assistant_page_patch.py و clean_live_patch.py و live_conversation_patch.py:
    python pro_live_ui_patch.py

ماذا يصلح:
  1) النص تحت الكرة: لا يبقى آخر جواب (مثل جملة الترحيب) معروضاً إلى الأبد. يظهر كلامك أثناء الكلام،
     وكلام المساعد أثناء ردّه، ثم يختفي بعد ~4.5 ثانية من الهدوء.
  2) اللغة: كانت الحالة بالإنجليزية ("Listening…") والمحادثة بالعربية. الآن نصوص الصفحة تتبع لغة المحادثة
     (إن كانت آخر رسالة عربية تظهر النصوص بالعربية).
  3) ترويسة: عنوان صغير + عدّاد مدة المكالمة في الأعلى، وزر الصوت في الزاوية.
  4) سطر الحالة تحت الكرة أوضح (أكبر وأقل خفوتاً) ونصوصه أقصر.
"""
import os
import sys

PAGE = "app/src/main/java/com/zevorix/assistant/ui/components/AssistantCallPage.kt"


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


LABEL_OLD = '''    val label = when (status) {
        AssistantStatus.LISTENING -> language.tr("أستمع إليك…", "Listening…")
        AssistantStatus.PROCESSING -> language.tr("أفكر…", "Thinking…")
        AssistantStatus.SPEAKING -> language.tr("أتحدث… اضغط على الكرة لمقاطعتي", "Speaking… tap the orb to interrupt")
        else -> language.tr("اضغط على الكرة وتحدّث", "Tap the orb and speak")
    }
'''

LABEL_NEW = '''    // pro_live_ui_patch: UI texts follow the language of the conversation (not only the app language).
    val lastMessage = remember(messages) { messages.lastOrNull { it.text.isNotBlank() } }
    val arabicConversation = lastMessage?.text?.any { it in '\\u0600'..'\\u06FF' } == true
    fun pick(ar: String, en: String): String = if (arabicConversation) ar else language.tr(ar, en)

    var callSeconds by remember { mutableStateOf(0) }
    LaunchedEffect(Unit) {
        while (true) {
            delay(1000)
            callSeconds += 1
        }
    }
    val timerText = String.format(java.util.Locale.US, "%02d:%02d", callSeconds / 60, callSeconds % 60)

    val label = when (status) {
        AssistantStatus.LISTENING -> pick("أستمع إليك…", "Listening…")
        AssistantStatus.PROCESSING -> pick("أفكر…", "Thinking…")
        AssistantStatus.SPEAKING -> pick("أتحدث · اضغط للمقاطعة", "Speaking · tap to interrupt")
        else -> pick("اضغط للتحدّث", "Tap to talk")
    }
'''

CAPTION_OLD = '''    // Live caption: what you are saying right now, otherwise the last message of the conversation.
    val lastMessage = remember(messages) { messages.lastOrNull { it.text.isNotBlank() } }
    val captionText: String
    val captionIsUser: Boolean
    if (status == AssistantStatus.LISTENING && partialText.isNotBlank()) {
        captionText = partialText
        captionIsUser = true
    } else {
        captionText = lastMessage?.text ?: ""
        captionIsUser = lastMessage?.isUser == true
    }
'''

CAPTION_NEW = '''    // Live caption (pro_live_ui_patch): only fresh text. What you say now, the assistant's words while it answers;
    // an old message fades away a few seconds after the conversation goes quiet.
    var captionFresh by remember { mutableStateOf(true) }
    LaunchedEffect(status, lastMessage?.text) {
        captionFresh = true
        if (status == AssistantStatus.LISTENING || status == AssistantStatus.IDLE) {
            delay(4500)
            captionFresh = false
        }
    }
    val captionText: String
    val captionIsUser: Boolean
    if (status == AssistantStatus.LISTENING && partialText.isNotBlank()) {
        captionText = partialText
        captionIsUser = true
    } else if (captionFresh) {
        captionText = lastMessage?.text ?: ""
        captionIsUser = lastMessage?.isUser == true
    } else {
        captionText = ""
        captionIsUser = false
    }
'''

HEADER_OLD = '''                // ---- Top bar: only the mute button, in the corner ----
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
'''

HEADER_NEW = '''                // ---- Header (pro_live_ui_patch): title + call timer, mute button in the corner ----
                Box(modifier = Modifier.fillMaxWidth()) {
                    Column(
                        modifier = Modifier.align(Alignment.Center),
                        horizontalAlignment = Alignment.CenterHorizontally
                    ) {
                        Text(
                            text = pick("المساعد", "Assistant"),
                            color = Color.White,
                            fontSize = 18.sp,
                            fontWeight = FontWeight.SemiBold
                        )
                        Text(
                            text = timerText,
                            color = Color.White.copy(alpha = 0.55f),
                            fontSize = 13.sp,
                            modifier = Modifier.padding(top = 2.dp)
                        )
                    }
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
'''

HEADER_END_OLD = '''                        onClick = onToggleSpeak
                    )
                }
'''
HEADER_END_NEW = '''                        onClick = onToggleSpeak
                    )
                }
                }
'''

STATUS_OLD = '''                                text = label,
                                color = Color.White.copy(alpha = 0.45f),
                                fontSize = 13.sp,
'''
STATUS_NEW = '''                                text = label,
                                color = Color.White.copy(alpha = 0.7f),
                                fontSize = 14.sp,
'''


def main():
    if not os.path.exists(PAGE):
        sys.exit("لم أجد " + PAGE)
    t = read(PAGE)
    if "captionFresh" in t:
        print(">> PRO LIVE UI: مطبّق من قبل.")
        return
    if "// ---- Top bar: only the mute button" not in t:
        sys.exit("شغّل clean_live_patch.py أولاً (AssistantCallPage.kt ليس بالنسخة المتوقعة).")
    write(PAGE + ".bak6", t)
    t = once(t, LABEL_OLD, LABEL_NEW, "label")
    t = once(t, CAPTION_OLD, CAPTION_NEW, "caption")
    t = once(t, HEADER_OLD, HEADER_NEW, "header start")
    t = once(t, HEADER_END_OLD, HEADER_END_NEW, "header end")
    t = once(t, STATUS_OLD, STATUS_NEW, "status line")
    write(PAGE, t)
    print(">> PRO LIVE UI: نص حديث فقط + لغة المحادثة + ترويسة وعدّاد (نسخة احتياطية: %s.bak6)" % PAGE)


if __name__ == "__main__":
    main()
