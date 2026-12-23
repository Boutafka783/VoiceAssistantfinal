#!/usr/bin/env python3
"""Voice settings: Whisper + "Ask the AI" move into one dialog, the mic switch sits
under "Record screen", and Whisper is on by default. Run after all other patches."""
import re, sys

PKG = "app/src/main/java/com/zevorix/assistant"
SCREEN = PKG + "/ui/MainScreen.kt"
PREFS = PKG + "/speech/WhisperPrefs.kt"
MARK = "// VOICE-SETTINGS"
ITEM = "DropdownMenuItem("


def fail(msg):
    sys.exit("voice_settings_patch: " + msg)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def find_item(src, title):
    """(start, end) of the whole menu item that shows `title`."""
    if src.count('"%s"' % title) != 1:
        fail("menu title not found exactly once: " + title)
    at = src.index('"%s"' % title)
    start = src.rfind("\n", 0, src.rfind(ITEM, 0, at)) + 1
    depth, i = 0, src.index("(", start)
    while i < len(src):
        depth += {"(": 1, ")": -1}.get(src[i], 0)
        if depth == 0:
            return start, src.index("\n", i) + 1
        i += 1
    fail("unbalanced menu item: " + title)


def take(src, title):
    a, b = find_item(src, title)
    return src[:a] + src[b:], src[a:b]


prefs = read(PREFS)
screen = read(SCREEN)
if MARK in screen:
    print(">> voice settings already applied")
    sys.exit(0)

if prefs.count("const val DEFAULT_ENABLED = false") != 1:
    fail("Whisper default not found")
prefs = prefs.replace("const val DEFAULT_ENABLED = false", "const val DEFAULT_ENABLED = true")

# 1) Microphone switch: directly under "Record screen"
screen, mic = take(screen, "Microphone audio in recording")
_, end = find_item(screen, "Record screen")
screen = screen[:end] + mic + screen[end:]

# 2) Whisper + Ask AI -> one "Voice settings" item
screen, _ = take(screen, "Ask the AI when unsure")
a, b = find_item(screen, "Whisper speech recognition")
entry = '''                                DropdownMenuItem(
                                    text = { Text(state.language.tr("إعدادات الصوت", "Voice settings")) },
                                    leadingIcon = { Icon(Icons.Filled.GraphicEq, contentDescription = null) },
                                    onClick = {
                                        showSettingsMenu = false
                                        // the Live screen chip can change Whisper, so read it again
                                        whisperOn = com.zevorix.assistant.speech.WhisperPrefs.isEnabled(context)
                                        showVoiceSettings = true
                                    }
                                )
'''
screen = screen[:a] + entry + screen[b:]

# 3) The dialog
anchor = re.search(r"\n[ \t]*var recordMic by remember[^\n]*\n", screen)
if not anchor:
    fail("state anchor not found")
dialog = '''        // VOICE-SETTINGS
        var showVoiceSettings by remember { mutableStateOf(false) }
        if (showVoiceSettings) {
            AlertDialog(
                onDismissRequest = { showVoiceSettings = false },
                title = { Text(state.language.tr("إعدادات الصوت", "Voice settings")) },
                text = {
                    Column {
                        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                            Text(
                                state.language.tr("التعرف على الكلام بـ Whisper (يُرسل صوتك إلى الخادم)", "Whisper speech recognition (sends your voice to the server)"),
                                modifier = Modifier.weight(1f)
                            )
                            Switch(
                                checked = whisperOn,
                                onCheckedChange = { on ->
                                    whisperOn = on
                                    com.zevorix.assistant.speech.WhisperPrefs.setEnabled(context, on)
                                }
                            )
                        }
                        Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                            Text(
                                state.language.tr("اسأل الذكاء الاصطناعي عند الحيرة", "Ask the AI when unsure"),
                                modifier = Modifier.weight(1f)
                            )
                            Switch(
                                checked = aiResolve,
                                onCheckedChange = { on ->
                                    aiResolve = on
                                    com.zevorix.assistant.data.AiCommandResolver.setEnabled(context, on)
                                }
                            )
                        }
                    }
                },
                confirmButton = {
                    TextButton(onClick = { showVoiceSettings = false }) {
                        Text(state.language.tr("تم", "Done"))
                    }
                }
            )
        }
'''
screen = screen[:anchor.end()] + dialog + screen[anchor.end():]

write(PREFS, prefs)
write(SCREEN, screen)
print(">> voice settings applied")
