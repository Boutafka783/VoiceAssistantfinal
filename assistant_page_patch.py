#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ==============================================================================
# assistant_page_patch.py  —  صفحة المساعد العادي بتصميم محادثة مباشرة (Live): كرة كبيرة + ترجمة حيّة + أزرار دائرية
#
# يُشغَّل مرة واحدة من جذر المشروع، بعد:
#     python setup.py
#     python characters_patch.py
#     python assistant_page_patch.py
# (إن كنت شغّلت النسخة السابقة منه فشغّل هذه فوقها: تُحدَّث تلقائياً.)
#
# ماذا يضيف؟
#   * عند اختيار «بدون شخصية» تُفتح مباشرة «صفحة المساعد» بلا أي سؤال:
#     كرة الحالة + سجل الرسائل + حقل كتابة وزر إرسال + ميكروفون.
#   * تتكلم أو تكتب، ويرد المساعد صوتاً وكتابة.
#   * زر في أعلى الصفحة: عند الضغط عليه يتوقف المساعد عن الكلام فوراً ويكتفي بالرد الكتابي
#     (حتى الرد الذي كان قيد التحضير لا يُنطق). الضغط عليه مرة أخرى يعيد الصوت.
#     كل محادثة جديدة تبدأ بالصوت مفعّلاً.
#   * أثناء الكتابة يتوقف الميكروفون تلقائياً حتى لا يتعارض مع لوحة المفاتيح.
#   * الشخصيات التفاعلية لا تتأثر، والكتابة والترجمة والمستندات خارج المحادثة المستمرة كما هي.
#
# ملاحظة: لا يغيّر الخادم ولا نظام الرصيد.
# كل نقطة ربط يُتحقق أنها تظهر مرة واحدة بالضبط وإلا يتوقف السكربت بخطأ واضح.
# ==============================================================================
import os

_PKG = "app/src/main/java/com/zevorix/assistant"


def write_file(path, content):
    """Writes one file as UTF-8 (needed for the Arabic strings)."""
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def _replace_once(path, old, new):
    """Replaces the single occurrence of `old` (fails loudly if it is missing or repeated)."""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if text.count(old) != 1:
        raise RuntimeError("Expected exactly one match in {}: {!r} (found {})".format(path, old[:70], text.count(old)))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.replace(old, new, 1))


# ------------------------------------------------------------------------------
# 1) ReplyModeStore.kt: نمط الرد (كلام وكتابة / كتابة فقط) + هل صفحة المساعد مفتوحة
# ------------------------------------------------------------------------------
_KT_STORE = r'''package com.zevorix.assistant.data

import android.content.Context
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Reply mode of the normal assistant page (no character): replies are read aloud and shown (default),
 * or only shown after the user taps the mute button at the top of the page. Outside that page
 * [shouldSpeak] is always true, so every other flow keeps its old behavior.
 */
object ReplyModeStore {
    private val _speakReplies = MutableStateFlow(true)
    /** true = voice and text, false = text only. */
    val speakReplies: StateFlow<Boolean> = _speakReplies.asStateFlow()

    private val _pageActive = MutableStateFlow(false)
    /** True while the normal-assistant page is open. */
    val pageActive: StateFlow<Boolean> = _pageActive.asStateFlow()

    /** Kept so older builds that call it still compile; nothing is stored any more. */
    @Suppress("UNUSED_PARAMETER")
    fun init(context: Context) = Unit

    /** Called when the assistant page starts. */
    fun begin(speak: Boolean) {
        _speakReplies.value = speak
        _pageActive.value = true
    }

    fun set(speak: Boolean) {
        _speakReplies.value = speak
    }

    /** Called when the page closes (or could not open). */
    fun end() {
        _pageActive.value = false
    }

    /** Should a reply be read aloud right now? */
    fun shouldSpeak(): Boolean = !_pageActive.value || _speakReplies.value
}
'''

# ------------------------------------------------------------------------------
# 3) AssistantCallPage.kt: صفحة المساعد العادي (كلام + كتابة)
# ------------------------------------------------------------------------------
_KT_PAGE = r'''package com.zevorix.assistant.ui.components

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.CallEnd
import androidx.compose.material.icons.filled.ChatBubbleOutline
import androidx.compose.material.icons.filled.Face
import androidx.compose.material.icons.filled.Keyboard
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.zevorix.assistant.data.models.Message
import com.zevorix.assistant.viewmodel.AppLanguage
import com.zevorix.assistant.viewmodel.AssistantStatus
import kotlinx.coroutines.delay

/**
 * Live conversation page (like the live/voice mode of the big AI apps): a big animated orb in the middle,
 * live captions under it (what you are saying, then the assistant's answer), and a few round buttons.
 * Typing and the full message history are hidden until you ask for them. Tap the orb = same as the mic button.
 */
@Composable
fun AssistantCallPage(
    language: AppLanguage,
    status: AssistantStatus,
    messages: List<Message>,
    partialText: String,
    speakReplies: Boolean,
    onSendText: (String) -> Unit,
    /** The user started typing: the microphone must stop so it does not fight with the keyboard. */
    onTypingStarted: () -> Unit,
    onMicClick: () -> Unit,
    onKeepAlive: () -> Unit,
    onToggleSpeak: () -> Unit,
    onSwitchCharacter: () -> Unit,
    onEnd: () -> Unit
) {
    var input by remember { mutableStateOf("") }
    var focused by remember { mutableStateOf(false) }
    var showKeyboard by remember { mutableStateOf(false) }
    var showLog by remember { mutableStateOf(false) }
    val typing = focused || input.isNotBlank()
    val focusManager = LocalFocusManager.current
    val focusRequester = remember { FocusRequester() }

    // Long conversation: after silence the microphone is opened again by itself, but never while the user is typing.
    var retries by remember { mutableStateOf(0) }
    LaunchedEffect(status, typing) {
        when (status) {
            AssistantStatus.LISTENING, AssistantStatus.SPEAKING -> retries = 0
            AssistantStatus.IDLE, AssistantStatus.ERROR -> {
                if (!typing && retries < 6) {
                    delay(2500)
                    retries += 1
                    onKeepAlive()
                }
            }
            else -> Unit
        }
    }

    LaunchedEffect(showKeyboard) {
        if (showKeyboard) {
            delay(150)
            try { focusRequester.requestFocus() } catch (_: Exception) { }
        } else {
            focusManager.clearFocus()
        }
    }

    val label = when (status) {
        AssistantStatus.LISTENING -> language.tr("أستمع إليك…", "Listening…")
        AssistantStatus.PROCESSING -> language.tr("أفكر…", "Thinking…")
        AssistantStatus.SPEAKING -> language.tr("أتحدث… اضغط على الكرة لمقاطعتي", "Speaking… tap the orb to interrupt")
        else -> language.tr("اضغط على الكرة وتحدّث", "Tap the orb and speak")
    }

    fun send() {
        val text = input.trim()
        if (text.isEmpty()) return
        onSendText(text)
        input = ""
        showKeyboard = false
    }

    // Live caption: what you are saying right now, otherwise the last message of the conversation.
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

    Dialog(
        onDismissRequest = onEnd,
        properties = DialogProperties(usePlatformDefaultWidth = false, dismissOnClickOutside = false)
    ) {
        val view = LocalView.current
        DisposableEffect(view) {
            view.keepScreenOn = true
            onDispose { view.keepScreenOn = false }
        }

        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(
                    Brush.verticalGradient(
                        listOf(Color(0xFF05040C), Color(0xFF0E0B22), Color(0xFF1A1533))
                    )
                )
        ) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .systemBarsPadding()
                    .imePadding()
                    .padding(horizontal = 16.dp, vertical = 12.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                // ---- Top: title, state, mute pill ----
                Text(
                    text = language.tr("المساعد", "Assistant"),
                    color = Color.White,
                    fontSize = 22.sp,
                    fontWeight = FontWeight.Bold,
                    textAlign = TextAlign.Center
                )
                Text(
                    text = label,
                    color = Color.White.copy(alpha = 0.65f),
                    fontSize = 13.sp,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 2.dp)
                )
                Box(
                    modifier = Modifier
                        .padding(top = 8.dp)
                        .clip(RoundedCornerShape(50))
                        .background(
                            if (speakReplies) Color.White.copy(alpha = 0.12f) else Color(0xFFE53935).copy(alpha = 0.85f)
                        )
                        .clickable(onClick = onToggleSpeak)
                        .padding(horizontal = 14.dp, vertical = 6.dp)
                ) {
                    Text(
                        text = if (speakReplies) {
                            "🔊 " + language.tr("إيقاف الصوت (كتابة فقط)", "Mute (text only)")
                        } else {
                            "🔇 " + language.tr("الرد كتابة فقط · اضغط لتشغيل الصوت", "Text only · tap to unmute")
                        },
                        color = Color.White,
                        fontSize = 12.sp
                    )
                }

                // ---- Middle: orb + live caption (or the full history) ----
                Box(modifier = Modifier.weight(1f).fillMaxWidth()) {
                    if (showLog) {
                        val shown = remember(messages) { messages.takeLast(40) }
                        val listState = rememberLazyListState()
                        LaunchedEffect(shown.size, shown.lastOrNull()?.text) {
                            if (shown.isNotEmpty()) listState.animateScrollToItem(shown.lastIndex)
                        }
                        LazyColumn(
                            state = listState,
                            modifier = Modifier.fillMaxSize(),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                            contentPadding = PaddingValues(vertical = 8.dp)
                        ) {
                            items(shown) { m ->
                                val text = m.text.ifBlank { if (m.imagePath != null) "🖼️" else "" }
                                if (text.isNotBlank()) {
                                    Box(
                                        modifier = Modifier.fillMaxWidth(),
                                        contentAlignment = if (m.isUser) Alignment.CenterEnd else Alignment.CenterStart
                                    ) {
                                        Text(
                                            text = text,
                                            color = Color.White.copy(alpha = if (m.isPlaceholder) 0.6f else 1f),
                                            fontSize = 15.sp,
                                            modifier = Modifier
                                                .widthIn(max = 310.dp)
                                                .clip(RoundedCornerShape(16.dp))
                                                .background(
                                                    if (m.isUser) Color(0xFF2F72B3).copy(alpha = 0.9f)
                                                    else Color.White.copy(alpha = 0.14f)
                                                )
                                                .padding(horizontal = 12.dp, vertical = 8.dp)
                                        )
                                    }
                                }
                            }
                        }
                    } else {
                        Column(
                            modifier = Modifier.fillMaxSize(),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.Center
                        ) {
                            LiveOrb(status = status, onClick = onMicClick)

                            val captionScroll = rememberScrollState()
                            LaunchedEffect(captionText) {
                                captionScroll.animateScrollTo(captionScroll.maxValue)
                            }
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .heightIn(min = 72.dp, max = 170.dp)
                                    .padding(top = 12.dp)
                                    .verticalScroll(captionScroll),
                                contentAlignment = Alignment.Center
                            ) {
                                if (captionText.isNotBlank()) {
                                    Text(
                                        text = captionText,
                                        color = Color.White.copy(alpha = if (captionIsUser) 0.6f else 0.95f),
                                        fontSize = if (captionIsUser) 16.sp else 19.sp,
                                        lineHeight = if (captionIsUser) 24.sp else 29.sp,
                                        textAlign = TextAlign.Center,
                                        modifier = Modifier.padding(horizontal = 12.dp)
                                    )
                                } else {
                                    Text(
                                        text = language.tr(
                                            "تحدّث معي مباشرة، أو اضغط على لوحة المفاتيح للكتابة.",
                                            "Talk to me live, or tap the keyboard to type."
                                        ),
                                        color = Color.White.copy(alpha = 0.5f),
                                        fontSize = 14.sp,
                                        textAlign = TextAlign.Center,
                                        modifier = Modifier.padding(horizontal = 24.dp)
                                    )
                                }
                            }
                        }
                    }
                }

                // ---- Typing row (only when the keyboard button was pressed) ----
                AnimatedVisibility(visible = showKeyboard) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        modifier = Modifier.fillMaxWidth().padding(bottom = 10.dp)
                    ) {
                        OutlinedTextField(
                            value = input,
                            onValueChange = { input = it },
                            modifier = Modifier
                                .weight(1f)
                                .focusRequester(focusRequester)
                                .onFocusChanged {
                                    focused = it.isFocused
                                    if (it.isFocused) onTypingStarted()
                                },
                            placeholder = { Text(language.tr("اكتب رسالتك…", "Type your message…")) },
                            maxLines = 3,
                            shape = RoundedCornerShape(24.dp),
                            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                            keyboardActions = KeyboardActions(onSend = { send() }),
                            colors = OutlinedTextFieldDefaults.colors(
                                focusedTextColor = Color.White,
                                unfocusedTextColor = Color.White,
                                cursorColor = Color.White,
                                focusedBorderColor = Color(0xFF64B5F6),
                                unfocusedBorderColor = Color.White.copy(alpha = 0.3f),
                                focusedPlaceholderColor = Color.White.copy(alpha = 0.5f),
                                unfocusedPlaceholderColor = Color.White.copy(alpha = 0.5f),
                                focusedContainerColor = Color.White.copy(alpha = 0.08f),
                                unfocusedContainerColor = Color.White.copy(alpha = 0.08f)
                            )
                        )
                        val canSend = input.isNotBlank() && status != AssistantStatus.PROCESSING
                        Box(
                            contentAlignment = Alignment.Center,
                            modifier = Modifier
                                .size(52.dp)
                                .clip(CircleShape)
                                .background(if (canSend) Color(0xFF2F72B3) else Color.White.copy(alpha = 0.14f))
                                .clickable(enabled = canSend, onClick = { send() })
                        ) {
                            Icon(
                                imageVector = Icons.AutoMirrored.Filled.Send,
                                contentDescription = language.tr("إرسال", "Send"),
                                tint = Color.White.copy(alpha = if (canSend) 1f else 0.5f),
                                modifier = Modifier.size(24.dp)
                            )
                        }
                    }
                }

                // ---- Bottom: round buttons ----
                Row(
                    horizontalArrangement = Arrangement.spacedBy(14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.padding(top = 4.dp, bottom = 4.dp)
                ) {
                    RoundButton(
                        icon = Icons.Filled.Keyboard,
                        description = language.tr("كتابة", "Type"),
                        active = showKeyboard,
                        onClick = { showKeyboard = !showKeyboard }
                    )
                    RoundButton(
                        icon = Icons.Filled.ChatBubbleOutline,
                        description = language.tr("سجل المحادثة", "Chat history"),
                        active = showLog,
                        onClick = { showLog = !showLog }
                    )
                    Box(
                        contentAlignment = Alignment.Center,
                        modifier = Modifier
                            .size(68.dp)
                            .clip(CircleShape)
                            .background(Color(0xFFE53935))
                            .clickable(onClick = onEnd)
                    ) {
                        Icon(
                            imageVector = Icons.Filled.CallEnd,
                            contentDescription = language.tr("إنهاء المحادثة", "End conversation"),
                            tint = Color.White,
                            modifier = Modifier.size(32.dp)
                        )
                    }
                    RoundButton(
                        icon = Icons.Filled.Mic,
                        description = language.tr("الميكروفون", "Microphone"),
                        active = status == AssistantStatus.LISTENING,
                        activeColor = Color(0xFF2F72B3),
                        onClick = onMicClick
                    )
                    RoundButton(
                        icon = Icons.Filled.Face,
                        description = language.tr("تغيير الشخصية", "Change character"),
                        active = false,
                        onClick = onSwitchCharacter
                    )
                }
            }
        }
    }
}

@Composable
private fun RoundButton(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    description: String,
    active: Boolean,
    onClick: () -> Unit,
    activeColor: Color = Color.White.copy(alpha = 0.32f)
) {
    Box(
        contentAlignment = Alignment.Center,
        modifier = Modifier
            .size(52.dp)
            .clip(CircleShape)
            .background(if (active) activeColor else Color.White.copy(alpha = 0.14f))
            .clickable(onClick = onClick)
    ) {
        Icon(
            imageVector = icon,
            contentDescription = description,
            tint = Color.White,
            modifier = Modifier.size(25.dp)
        )
    }
}

/** The big live orb: ripples while listening / speaking, breathes while thinking. Tap it to talk or interrupt. */
@Composable
private fun LiveOrb(status: AssistantStatus, onClick: () -> Unit, modifier: Modifier = Modifier) {
    val active = status == AssistantStatus.LISTENING || status == AssistantStatus.SPEAKING
    val transition = rememberInfiniteTransition(label = "liveOrb")
    val progress by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 2400, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "rings"
    )
    val breathe by transition.animateFloat(
        initialValue = 0.94f,
        targetValue = 1.07f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 1100, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "breathe"
    )
    val color = when (status) {
        AssistantStatus.LISTENING -> Color(0xFF42A5F5)
        AssistantStatus.SPEAKING -> Color(0xFF66BB6A)
        AssistantStatus.PROCESSING -> Color(0xFFFFB74D)
        AssistantStatus.ERROR -> Color(0xFFE57373)
        else -> Color(0xFF9575CD)
    }
    val coreScale = if (active || status == AssistantStatus.PROCESSING) breathe else 1f

    Box(
        contentAlignment = Alignment.Center,
        modifier = modifier
            .size(250.dp)
            .clip(CircleShape)
            .clickable(onClick = onClick)
    ) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            if (active) {
                for (i in 0..2) {
                    val phase = (progress + i / 3f) % 1f
                    val radius = size.minDimension / 2f * (0.5f + 0.5f * phase)
                    drawCircle(color = color.copy(alpha = 0.30f * (1f - phase)), radius = radius)
                }
            }
        }
        Box(
            modifier = Modifier
                .size(130.dp)
                .graphicsLayer {
                    scaleX = coreScale
                    scaleY = coreScale
                }
                .clip(CircleShape)
                .background(
                    Brush.radialGradient(listOf(color.copy(alpha = 0.95f), color.copy(alpha = 0.45f)))
                )
        )
    }
}
'''


def _has(path, text):
    with open(path, "r", encoding="utf-8") as f:
        return text in f.read()


_OLD_DIALOG_BLOCK = (
    "        if (replyDialogMode != 0) {\n"
    "            ReplyModeDialog(\n"
    "                language = state.language,\n"
    "                current = speakReplies,\n"
    "                onChoose = { speak ->\n"
    "                    val before = replyDialogMode\n"
    "                    replyDialogMode = 0\n"
    "                    if (before == 1) {\n"
    "                        ReplyModeStore.begin(speak)\n"
    "                        requestMicCall()\n"
    "                    } else {\n"
    "                        ReplyModeStore.set(speak)\n"
    "                    }\n"
    "                },\n"
    "                onDismiss = {\n"
    "                    val before = replyDialogMode\n"
    "                    replyDialogMode = 0\n"
    "                    if (before == 1) CharacterStore.stop()\n"
    "                }\n"
    "            )\n"
    "        }\n"
)


def _apply():
    _main = _PKG + "/ui/MainScreen.kt"
    _vm = _PKG + "/viewmodel/MainViewModel.kt"

    for p in (_main, _vm, _PKG + "/data/CharacterStore.kt", _PKG + "/ui/components/CharacterPickerSheet.kt"):
        if not os.path.exists(p):
            raise RuntimeError(
                "File not found: {} — run setup.py then characters_patch.py first, from the project root.".format(p)
            )

    # always (re)write the new files, so running this script again refreshes them
    write_file(_PKG + "/data/ReplyModeStore.kt", _KT_STORE)
    write_file(_PKG + "/ui/components/AssistantCallPage.kt", _KT_PAGE)
    old_dialog = _PKG + "/ui/components/ReplyModeDialog.kt"
    if os.path.exists(old_dialog):
        os.remove(old_dialog)  # the question before the call is gone

    # ---------------- MainViewModel ----------------
    if _has(_vm, "        // The user spoke -> the assistant answers out loud.\n        process(clean, speak = true)\n"):
        # the user's spoken message: the reply follows the page's mode
        _replace_once(
            _vm,
            "        // The user spoke -> the assistant answers out loud.\n"
            "        process(clean, speak = true)\n",
            "        // The user spoke -> the assistant answers out loud (or only in writing, if the assistant page is muted).\n"
            "        process(clean, speak = com.zevorix.assistant.data.ReplyModeStore.shouldSpeak())\n",
        )
    if not _has(_vm, "fun sendTypedInCall("):
        _replace_once(
            _vm,
            "    /** Ends the full-screen voice conversation: stops listening, speaking and the hands-free loop. */\n"
            "    fun endVoiceCall() {\n"
            "        com.zevorix.assistant.data.CharacterStore.stop()\n",
            "    /** The user wants to type in the assistant page: stop the microphone so it does not fight with the keyboard. */\n"
            "    fun pauseListeningForTyping() {\n"
            "        restartJob?.cancel()\n"
            "        if (_uiState.value.status == AssistantStatus.LISTENING) {\n"
            "            speech.cancel()\n"
            "            _uiState.update { it.copy(status = AssistantStatus.IDLE, partialText = \"\") }\n"
            "        }\n"
            "    }\n"
            "\n"
            "    /** A message typed in the assistant page; the reply is read aloud or only shown, by the chosen reply mode. */\n"
            "    fun sendTypedInCall(text: String) {\n"
            "        val clean = text.trim()\n"
            "        if (clean.isEmpty() || _uiState.value.status == AssistantStatus.PROCESSING) return\n"
            "        restartJob?.cancel()\n"
            "        if (_uiState.value.status == AssistantStatus.LISTENING) speech.cancel()\n"
            "        tts.stop()\n"
            "        conversationActive = true\n"
            "        silentStrikes = 0\n"
            "        repository.addUserMessage(clean)\n"
            "        process(clean, speak = com.zevorix.assistant.data.ReplyModeStore.shouldSpeak())\n"
            "    }\n"
            "\n"
            "    /** Ends the full-screen voice conversation: stops listening, speaking and the hands-free loop. */\n"
            "    fun endVoiceCall() {\n"
            "        com.zevorix.assistant.data.ReplyModeStore.end()\n"
            "        com.zevorix.assistant.data.CharacterStore.stop()\n",
        )
    if not _has(_vm, "fun toggleReplySpeech("):
        # the mute button: stops the voice now and keeps the replies in writing only (tap again for voice)
        _replace_once(
            _vm,
            "    /** A message typed in the assistant page; the reply is read aloud or only shown, by the chosen reply mode. */\n",
            "    /** The button at the top of the assistant page: mute the voice (text-only replies) or unmute it. */\n"
            "    fun toggleReplySpeech() {\n"
            "        val speak = !com.zevorix.assistant.data.ReplyModeStore.speakReplies.value\n"
            "        com.zevorix.assistant.data.ReplyModeStore.set(speak)\n"
            "        if (!speak) {\n"
            "            tts.stop()\n"
            "            _uiState.update { if (it.status == AssistantStatus.SPEAKING) it.copy(status = AssistantStatus.IDLE) else it }\n"
            "        }\n"
            "    }\n"
            "\n"
            "    /** A message typed in the assistant page; the reply is read aloud or only shown, by the chosen reply mode. */\n",
        )
    if not _has(_vm, "speak && com.zevorix.assistant.data.ReplyModeStore.shouldSpeak() && tts.speak("):
        # a reply that was already on its way when the user pressed mute must not be spoken either
        _replace_once(
            _vm,
            "        val speaking = speak && tts.speak(message, lang.locale)\n",
            "        val speaking = speak && com.zevorix.assistant.data.ReplyModeStore.shouldSpeak() && tts.speak(message, lang.locale)\n",
        )

    # ---------------- MainScreen ----------------
    if _has(_main, "onToggleSpeak"):
        print(">> ASSISTANT PAGE: already up to date; refreshed ReplyModeStore and AssistantCallPage.")
        return

    if _has(_main, "replyDialogMode"):
        # upgrade from the earlier version (which asked a question before the call): remove that question
        _replace_once(_main, "import com.zevorix.assistant.ui.components.ReplyModeDialog\n", "")
        _replace_once(
            _main,
            "    // 0 = closed, 1 = asking before the assistant page opens, 2 = changing the mode inside the page\n"
            "    var replyDialogMode by remember { mutableStateOf(0) }\n",
            "",
        )
        _replace_once(
            _main,
            "                    if (picked == null) {\n"
            "                        replyDialogMode = 1\n"
            "                    } else {\n",
            "                    if (picked == null) {\n"
            "                        ReplyModeStore.begin(true)\n"
            "                        requestMicCall()\n"
            "                    } else {\n",
        )
        _replace_once(_main, _OLD_DIALOG_BLOCK, "")
        _replace_once(
            _main,
            "                onChangeMode = { replyDialogMode = 2 },\n",
            "                onToggleSpeak = viewModel::toggleReplySpeech,\n",
        )
        print(">> ASSISTANT PAGE upgraded: no question before the call; a mute button at the top of the page instead.")
        return

    # fresh install
    _replace_once(
        _main,
        "import com.zevorix.assistant.data.CharacterStore\n",
        "import com.zevorix.assistant.data.CharacterStore\n"
        "import com.zevorix.assistant.data.ReplyModeStore\n"
        "import com.zevorix.assistant.ui.components.AssistantCallPage\n",
    )
    _replace_once(
        _main,
        "    val activeCharacter by CharacterStore.active.collectAsStateWithLifecycle()\n",
        "    val activeCharacter by CharacterStore.active.collectAsStateWithLifecycle()\n"
        "    val speakReplies by ReplyModeStore.speakReplies.collectAsStateWithLifecycle()\n",
    )
    _replace_once(
        _main,
        "            CharacterStore.stop()\n"
        "            viewModel.onMicPermissionDenied()\n",
        "            CharacterStore.stop()\n"
        "            ReplyModeStore.end()\n"
        "            viewModel.onMicPermissionDenied()\n",
    )
    # «بدون شخصية» => صفحة المساعد مباشرة (بالصوت مفعّلاً)؛ الشخصيات تتكلم بصوتها كما هي
    _replace_once(
        _main,
        "                    showCharacterPicker = false\n"
        "                    CharacterStore.start(picked)\n"
        "                    requestMicCall()\n",
        "                    showCharacterPicker = false\n"
        "                    CharacterStore.start(picked)\n"
        "                    if (picked == null) {\n"
        "                        ReplyModeStore.begin(true)\n"
        "                    } else {\n"
        "                        ReplyModeStore.end()\n"
        "                    }\n"
        "                    requestMicCall()\n",
    )
    _replace_once(
        _main,
        "        if (showVoiceCall) {\n"
        "            VoiceCallScreen(\n",
        "        if (showVoiceCall && activeCharacter == null) {\n"
        "            AssistantCallPage(\n"
        "                language = state.language,\n"
        "                status = state.status,\n"
        "                messages = state.messages,\n"
        "                partialText = state.partialText,\n"
        "                speakReplies = speakReplies,\n"
        "                onSendText = viewModel::sendTypedInCall,\n"
        "                onTypingStarted = viewModel::pauseListeningForTyping,\n"
        "                onMicClick = viewModel::toggleListening,\n"
        "                onKeepAlive = viewModel::startHandsFree,\n"
        "                onToggleSpeak = viewModel::toggleReplySpeech,\n"
        "                onSwitchCharacter = {\n"
        "                    showVoiceCall = false\n"
        "                    viewModel.endVoiceCall()\n"
        "                    showCharacterPicker = true\n"
        "                },\n"
        "                onEnd = {\n"
        "                    showVoiceCall = false\n"
        "                    viewModel.endVoiceCall()\n"
        "                }\n"
        "            )\n"
        "        }\n"
        "        if (showVoiceCall && activeCharacter != null) {\n"
        "            VoiceCallScreen(\n",
    )

    print(">> ASSISTANT PAGE applied: «بدون شخصية» opens a page for speaking and typing; the button at the top mutes the voice (text-only replies).")


_apply()
