#!/usr/bin/env python3
# viewer_agent_patch.py — AI agent inside the large-file viewer: discuss the file, get suggestions, approve edits.
#   python viewer_agent_patch.py [project dir]     (run after file_agent_patch.py; safe to run twice)
import os
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
APP = os.path.join(ROOT, "app/src/main/java/com/zevorix/assistant")
SERVICE = os.path.join(APP, "data/AiChatService.kt")
DIFF = os.path.join(APP, "data/LineDiff.kt")
VIEWER = os.path.join(APP, "ui/components/LargeFileViewer.kt")
AGENT = os.path.join(APP, "ui/components/LargeFileAgent.kt")

DIFF_KT = r'''package com.zevorix.assistant.data

/** One changed region: lines [removed] starting at 0-based [oldStart] become [added] (at [newStart]). */
data class DiffHunk(val oldStart: Int, val newStart: Int, val removed: List<String>, val added: List<String>)

/** Small line diff used to show the user what an edit changes before it is applied. */
object LineDiff {
    private const val MAX_CELLS = 4_000_000L

    fun hunks(old: List<String>, new: List<String>): List<DiffHunk> {
        var head = 0
        while (head < old.size && head < new.size && old[head] == new[head]) head++
        var tail = 0
        while (tail < old.size - head && tail < new.size - head && old[old.size - 1 - tail] == new[new.size - 1 - tail]) tail++
        val a = old.subList(head, old.size - tail)
        val b = new.subList(head, new.size - tail)
        if (a.isEmpty() && b.isEmpty()) return emptyList()
        // Edits very far apart: show one region instead of building a huge table.
        if (a.size.toLong() * b.size.toLong() > MAX_CELLS) return listOf(DiffHunk(head, head, a.toList(), b.toList()))

        val w = b.size + 1
        val lcs = IntArray((a.size + 1) * w)
        for (i in a.size - 1 downTo 0) {
            for (j in b.size - 1 downTo 0) {
                lcs[i * w + j] = if (a[i] == b[j]) lcs[(i + 1) * w + j + 1] + 1
                else maxOf(lcs[(i + 1) * w + j], lcs[i * w + j + 1])
            }
        }
        val out = ArrayList<DiffHunk>()
        var i = 0
        var j = 0
        while (i < a.size || j < b.size) {
            if (i < a.size && j < b.size && a[i] == b[j]) {
                i++
                j++
                continue
            }
            val si = i
            val sj = j
            while (i < a.size || j < b.size) {
                if (i < a.size && j < b.size && a[i] == b[j]) break
                if (j >= b.size || (i < a.size && lcs[(i + 1) * w + j] >= lcs[i * w + j + 1])) i++ else j++
            }
            out.add(DiffHunk(head + si, head + sj, a.subList(si, i).toList(), b.subList(sj, j).toList()))
        }
        return out
    }
}
'''

AGENT_KT = r'''package com.zevorix.assistant.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.zevorix.assistant.data.AiChatService
import com.zevorix.assistant.data.AiError
import com.zevorix.assistant.data.AiResult
import com.zevorix.assistant.data.DiffHunk
import com.zevorix.assistant.data.LicenseManager
import com.zevorix.assistant.data.LineDiff
import com.zevorix.assistant.data.WorkingFile
import com.zevorix.assistant.viewmodel.AppLanguage
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

// Same limits as a file sent from the chat.
private const val LFA_FREE_BYTES = 300_000
private const val LFA_PREMIUM_BYTES = 15_000_000
private const val LFA_PREVIEW_LINES = 40

internal class LfaMessage(val fromUser: Boolean, val text: String)

/** An edit waiting for the user's approval. [base] is the file it was made for. */
internal class LfaProposal(val base: List<String>, val updated: List<String>, val hunks: List<DiffHunk>)

/** Conversation and pending edit for one open file. Kept while the panel is hidden. */
internal class LfaState {
    val ai = AiChatService().also { it.fileAgent = true }
    val messages = mutableStateListOf<LfaMessage>()
    var open by mutableStateOf(false)
    var busy by mutableStateOf(false)
    var draft by mutableStateOf("")
    var proposal by mutableStateOf<LfaProposal?>(null)
    var undo by mutableStateOf<Pair<List<String>, List<String>>?>(null) // before, after
    var job: Job? = null
    var note = "" // told to the model with the next question
}

private fun lfaSplit(content: String, endsNl: Boolean): List<String> {
    val parts = content.replace("\r\n", "\n").split("\n")
    return if (endsNl && parts.size > 1 && parts.last().isEmpty()) parts.dropLast(1) else parts
}

private fun lfaErrorText(error: AiResult.Error, language: AppLanguage): String = when (error.kind) {
    AiError.NETWORK -> language.tr("تعذّر الاتصال بالخادم، حاول مرة أخرى.", "Couldn't reach the server, try again.")
    AiError.INSUFFICIENT_CREDITS -> language.tr("رصيدك لا يكفي، راجع صفحة الاشتراك.", "Not enough credits, check the subscription page.")
    else -> language.tr("تعذّر الحصول على رد.", "Couldn't get an answer.") +
        if (error.detail.isBlank()) "" else "\n[${error.detail}]"
}

/** Sends [question] about the current [lines]. An edit in the answer becomes a proposal, never a direct change. */
internal fun lfaAsk(
    state: LfaState,
    scope: CoroutineScope,
    question: String,
    name: String,
    lines: List<String>,
    crlf: Boolean,
    endsNl: Boolean,
    language: AppLanguage
) {
    val asked = question.trim()
    if (asked.isEmpty() || state.busy) return
    val base = lines.toList()
    state.messages.add(LfaMessage(true, asked))
    state.draft = ""
    state.proposal = null
    state.busy = true
    state.job = scope.launch {
        try {
            val nl = if (crlf) "\r\n" else "\n"
            val content = withContext(Dispatchers.Default) { base.joinToString(nl) + if (endsNl) nl else "" }
            val premium = LicenseManager.isUnlocked()
            val size = withContext(Dispatchers.Default) { content.toByteArray(Charsets.UTF_8).size }
            if (size > if (premium) LFA_PREMIUM_BYTES else LFA_FREE_BYTES) {
                state.messages.add(LfaMessage(false, if (premium) {
                    language.tr("الملف أكبر من حد الوكيل (15 ميجابايت).", "The file is over the agent's limit (15 MB).")
                } else {
                    language.tr("هذا الملف أكبر من حد النسخة المجانية (300KB). رقِّ حسابك ليقرأ الوكيل ملفات حتى 15 ميجابايت.", "This file is over the free limit (300KB). Upgrade so the agent can read files up to 15MB.")
                }))
                return@launch
            }
            state.ai.workingFile = WorkingFile(name, null, content)
            val note = state.note
            state.note = ""
            when (val result = state.ai.askFileAgent(note + asked, language)) {
                is AiResult.Error -> {
                    state.note = note
                    state.messages.add(LfaMessage(false, lfaErrorText(result, language)))
                }
                is AiResult.Success -> {
                    val answer = StringBuilder(result.display ?: if (result.code.any { it.isEdit }) "" else result.text)
                    var failed = false
                    for (block in result.code) {
                        if (block.fileName == "not-applied.txt") failed = true
                        else if (!block.isEdit) answer.append("\n\n").append(block.content)
                    }
                    val edited = state.ai.workingFile?.content
                    if (edited != null && edited != content) {
                        val updated = withContext(Dispatchers.Default) { lfaSplit(edited, endsNl) }
                        val hunks = withContext(Dispatchers.Default) { LineDiff.hunks(base, updated) }
                        if (hunks.isNotEmpty()) state.proposal = LfaProposal(base, updated, hunks)
                    }
                    if (failed) {
                        answer.append("\n\n").append(language.tr(
                            "لم أستطع تجهيز التعديل بدقة ولم يتغير ملفك. اطلب مني المحاولة مرة أخرى.",
                            "I couldn't prepare the edit exactly; your file is unchanged. Ask me to try again."
                        ))
                    }
                    if (answer.isBlank()) answer.append(language.tr("جهّزت التعديل، راجعه ثم اضغط «تطبيق».", "The edit is ready. Review it, then press Apply."))
                    state.messages.add(LfaMessage(false, answer.toString().trim()))
                }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: OutOfMemoryError) {
            state.messages.add(LfaMessage(false, language.tr("الملف أكبر من ذاكرة الهاتف المتاحة.", "The file is too big for this phone's memory.")))
        } finally {
            state.busy = false
        }
    }
}

@Composable
internal fun LfaPanel(
    state: LfaState,
    language: AppLanguage,
    canEdit: Boolean,
    onAsk: (String) -> Unit,
    onApply: (LfaProposal) -> Unit,
    onUndo: () -> Unit,
    onShowLine: (Int) -> Unit,
    modifier: Modifier = Modifier
) {
    val foreground = MaterialTheme.colorScheme.inverseOnSurface
    val direction = if (language == AppLanguage.ARABIC) LayoutDirection.Rtl else LayoutDirection.Ltr
    CompositionLocalProvider(LocalLayoutDirection provides direction) {
        Column(modifier = modifier.fillMaxWidth().padding(horizontal = 8.dp)) {
            HorizontalDivider(color = foreground.copy(alpha = 0.4f))
            val list = rememberLazyListState()
            val proposal = state.proposal
            LaunchedEffect(state.messages.size, proposal) {
                val last = state.messages.size + (if (proposal != null) 1 else 0)
                if (last > 0) list.animateScrollToItem(last - 1)
            }
            LazyColumn(state = list, modifier = Modifier.weight(1f).fillMaxWidth()) {
                if (state.messages.isEmpty()) {
                    item {
                        Text(
                            language.tr(
                                "اسألني عن الملف، أو اطلب اقتراحات وتعديلات. عند السؤال يُرسل الملف (أو أجزاء منه) إلى الذكاء الاصطناعي.",
                                "Ask about the file, or for suggestions and edits. When you ask, the file (or parts of it) is sent to the AI."
                            ),
                            style = MaterialTheme.typography.bodySmall,
                            modifier = Modifier.padding(vertical = 8.dp)
                        )
                    }
                }
                items(state.messages.size) { i ->
                    val message = state.messages[i]
                    SelectionContainer {
                        Text(
                            text = message.text,
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.fillMaxWidth()
                                .padding(vertical = 3.dp)
                                .background(foreground.copy(alpha = if (message.fromUser) 0.16f else 0.06f))
                                .padding(8.dp)
                        )
                    }
                }
                if (proposal != null) {
                    item { LfaProposalCard(proposal, language, canEdit, onApply, { state.proposal = null; state.note = language.tr("(رفضتُ تعديلك السابق ولم يُطبَّق) ", "(I rejected your last edit; it was not applied) ") }, onShowLine) }
                }
            }
            Row(modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())) {
                if (state.undo != null) TextButton(enabled = !state.busy, onClick = onUndo) { Text(language.tr("↩ تراجع", "↩ Undo")) }
                val quick = listOf(
                    language.tr("راجع الملف", "Review") to language.tr("راجع هذا الملف واذكر أهم المشاكل، دون تعديل الآن.", "Review this file and list the main problems, without editing yet."),
                    language.tr("اقترح تعديلات", "Suggest") to language.tr("اقترح تحسينات على هذا الملف في قائمة مرقمة، وانتظر اختياري قبل التعديل.", "Suggest improvements as a numbered list and wait for my choice before editing."),
                    language.tr("اشرح الملف", "Explain") to language.tr("اشرح باختصار ماذا يفعل هذا الملف وأقسامه.", "Briefly explain what this file does and its sections.")
                )
                for ((label, prompt) in quick) {
                    TextButton(enabled = !state.busy, onClick = { onAsk(prompt) }) { Text(label) }
                }
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    value = state.draft,
                    onValueChange = { state.draft = it },
                    modifier = Modifier.weight(1f),
                    maxLines = 3,
                    placeholder = { Text(language.tr("اكتب للوكيل…", "Message the agent…")) },
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedTextColor = foreground,
                        unfocusedTextColor = foreground,
                        cursorColor = foreground,
                        focusedBorderColor = foreground,
                        unfocusedBorderColor = foreground.copy(alpha = 0.5f),
                        focusedPlaceholderColor = foreground.copy(alpha = 0.6f),
                        unfocusedPlaceholderColor = foreground.copy(alpha = 0.6f)
                    )
                )
                if (state.busy) {
                    CircularProgressIndicator(modifier = Modifier.padding(8.dp))
                    TextButton(onClick = { state.job?.cancel(); state.busy = false }) { Text(language.tr("إيقاف", "Stop")) }
                } else {
                    TextButton(enabled = state.draft.isNotBlank(), onClick = { onAsk(state.draft) }) { Text(language.tr("إرسال", "Send")) }
                }
            }
        }
    }
}

@Composable
private fun LfaProposalCard(
    proposal: LfaProposal,
    language: AppLanguage,
    canEdit: Boolean,
    onApply: (LfaProposal) -> Unit,
    onReject: () -> Unit,
    onShowLine: (Int) -> Unit
) {
    val foreground = MaterialTheme.colorScheme.inverseOnSurface
    Column(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp).background(foreground.copy(alpha = 0.08f)).padding(8.dp)) {
        val removed = proposal.hunks.sumOf { it.removed.size }
        val added = proposal.hunks.sumOf { it.added.size }
        Text(
            language.tr("تعديل مقترح: ${proposal.hunks.size} موضع (-$removed / +$added سطر)", "Proposed edit: ${proposal.hunks.size} place(s) (-$removed / +$added lines)"),
            style = MaterialTheme.typography.titleSmall
        )
        var left = LFA_PREVIEW_LINES * 3
        for (hunk in proposal.hunks) {
            if (left <= 0) break
            TextButton(onClick = { onShowLine(hunk.oldStart) }) {
                Text(language.tr("السطر ${hunk.oldStart + 1} (اضغط لعرضه)", "Line ${hunk.oldStart + 1} (tap to show)"))
            }
            val shown = hunk.removed.take(LFA_PREVIEW_LINES).map { false to it } + hunk.added.take(LFA_PREVIEW_LINES).map { true to it }
            left -= shown.size
            CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
                Column(modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())) {
                    for ((isNew, line) in shown) {
                        Text(
                            text = (if (isNew) "+ " else "- ") + line.take(300),
                            fontFamily = FontFamily.Monospace,
                            fontSize = 11.sp,
                            softWrap = false,
                            modifier = Modifier.background(if (isNew) Color(0x3300C853) else Color(0x33FF1744))
                        )
                    }
                    if (hunk.removed.size > LFA_PREVIEW_LINES || hunk.added.size > LFA_PREVIEW_LINES) Text("…")
                }
            }
        }
        if (left <= 0) Text(language.tr("… توجد مواضع أخرى", "… more places not shown"))
        Row {
            TextButton(enabled = canEdit, onClick = { onApply(proposal) }) { Text(language.tr("✅ تطبيق", "✅ Apply")) }
            TextButton(onClick = onReject) { Text(language.tr("❌ رفض", "❌ Reject")) }
        }
        if (!canEdit) {
            Text(language.tr("هذا الملف عُرض بشكل غير كامل، لذلك لا يمكن تعديله حتى لا تضيع بيانات.", "This file is not fully loaded, so it can't be edited without losing data."))
        }
    }
}
'''

SERVICE_ADD = '''    /** FILE-AGENT: true for the chat inside the large-file viewer (edits are proposals the user approves). */
    @Volatile var fileAgent = false

    private val fileAgentRules = """
        You are the file agent inside the app's file viewer. Your answer is read on screen, so rule 2's limit does not apply: be clear and as detailed as needed, and use a numbered list for suggestions.
        Discuss the file and suggest improvements with line numbers when you know them. Do not edit until the user asks for a change or picks a suggestion.
        When you send an edit block, the app shows the difference and applies it only if the user approves, so call it a proposed edit, not a done one.
    """.trimIndent()

    /** Always keeps code blocks, so an edit is never dropped because the wording did not mention code. */
    suspend fun askFileAgent(text: String, lang: AppLanguage): AiResult = withContext(Dispatchers.IO) {
        codeAllowed = true
        fileQuery = text
        callChat(text, lang, attachments = emptyList(), longCall = true)
    }

    suspend fun ask(text: String, lang: AppLanguage): AiResult = withContext(Dispatchers.IO) {
'''


def read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit("VIEWER_AGENT: expected one match of {!r}, found {}".format(old, text.count(old)))
    return text.replace(old, new)


service = read(SERVICE)
viewer = read(VIEWER)
if "askFileAgent" in service and "LfaPanel(" in viewer:
    print("   = already applied: viewer agent")
    sys.exit(0)
if "FileTools.call(" not in service:
    raise SystemExit("VIEWER_AGENT: run file_agent_patch.py first")

service = replace_once(service,
    "    suspend fun ask(text: String, lang: AppLanguage): AiResult = withContext(Dispatchers.IO) {\n", SERVICE_ADD)
service = replace_once(service,
    "editingRules() + (if (FileTools.isBig",
    'editingRules() + (if (fileAgent) "\\n\\n" + fileAgentRules else "") + (if (FileTools.isBig')

# ---- viewer: state ----
viewer = replace_once(viewer,
    "    var notFound by remember { mutableStateOf(false) }\n",
    "    var notFound by remember { mutableStateOf(false) }\n"
    "    val agent = remember(file) { LfaState() }\n"
    "    val askAgent: (String) -> Unit = { question ->\n"
    "        applyEdit()\n"
    "        lfaAsk(agent, scope, question, file.name.ifBlank { \"file.txt\" }, lines, file.crlf, file.endsNl, language)\n"
    "    }\n"
    "    fun replaceLines(content: List<String>) {\n"
    "        editing = -1\n"
    "        lines.clear()\n"
    "        lines.addAll(content)\n"
    "        dirty.value = true\n"
    "        hit = -1\n"
    "    }\n")

# ---- viewer: toggle button above the search row ----
viewer = replace_once(viewer,
    "        Row(\n"
    "            modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp),\n"
    "            verticalAlignment = Alignment.CenterVertically\n"
    "        ) {\n"
    "            OutlinedTextField(\n",
    "        TextButton(onClick = { agent.open = !agent.open }, modifier = Modifier.align(Alignment.CenterHorizontally)) {\n"
    "            Text(if (agent.open) language.tr(\"▼ إخفاء الوكيل\", \"▼ Hide agent\") else language.tr(\"🤖 ناقش الملف مع الوكيل\", \"🤖 Discuss with the agent\"))\n"
    "        }\n"
    "        Row(\n"
    "            modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp),\n"
    "            verticalAlignment = Alignment.CenterVertically\n"
    "        ) {\n"
    "            OutlinedTextField(\n")
# hide the search row while the agent is open (more room on a phone)
start = viewer.index("        Row(\n            modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp),\n            verticalAlignment")
end = viewer.index("        Box(modifier = Modifier.weight(1f).fillMaxWidth().horizontalScroll(hScroll))")
viewer = viewer[:start] + "        if (!agent.open) {\n" + viewer[start:end] + "        }\n" + viewer[end:]

# ---- viewer: panel under the file ----
viewer = replace_once(viewer,
    "        if (total > 1) {\n            Slider(\n",
    "        if (agent.open) {\n"
    "            LfaPanel(\n"
    "                state = agent,\n"
    "                language = language,\n"
    "                canEdit = !file.lossy,\n"
    "                onAsk = askAgent,\n"
    "                onApply = { proposal ->\n"
    "                    applyEdit()\n"
    "                    if (lines.toList() != proposal.base) {\n"
    "                        agent.proposal = null\n"
    "                        toast(\"تغيّر الملف بعد الاقتراح، اطلب التعديل من جديد\", \"The file changed since this proposal, ask again\")\n"
    "                    } else {\n"
    "                        replaceLines(proposal.updated)\n"
    "                        agent.undo = proposal.base to proposal.updated\n"
    "                        agent.proposal = null\n"
    "                        val first = proposal.hunks.first().newStart.coerceIn(0, maxOf(lines.size - 1, 0))\n"
    "                        hit = first\n"
    "                        scope.launch { listState.scrollToItem(first) }\n"
    "                        toast(\"تم التطبيق، اضغط «حفظ» لكتابة الملف\", \"Applied. Press Save to write the file\")\n"
    "                    }\n"
    "                },\n"
    "                onUndo = {\n"
    "                    applyEdit()\n"
    "                    val last = agent.undo\n"
    "                    if (last != null && lines.toList() == last.second) {\n"
    "                        replaceLines(last.first)\n"
    "                        agent.note = language.tr(\"(تراجعتُ عن تعديلك السابق) \", \"(I undid your last edit) \")\n"
    "                    } else {\n"
    "                        toast(\"لا يمكن التراجع لأن الملف تغيّر بعده\", \"Can't undo, the file changed afterwards\")\n"
    "                    }\n"
    "                    agent.undo = null\n"
    "                },\n"
    "                onShowLine = { line ->\n"
    "                    val index = line.coerceIn(0, maxOf(lines.size - 1, 0))\n"
    "                    hit = index\n"
    "                    scope.launch { listState.scrollToItem(index) }\n"
    "                },\n"
    "                modifier = Modifier.weight(1.6f)\n"
    "            )\n"
    "        }\n"
    "        if (total > 1 && !agent.open) {\n            Slider(\n")

write(DIFF, DIFF_KT)
write(AGENT, AGENT_KT)
write(SERVICE, service)
write(VIEWER, viewer)
print(">> Viewer agent added (discuss, suggest and apply edits inside the large-file viewer).")
