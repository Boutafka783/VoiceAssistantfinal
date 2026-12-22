#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# model_notice_patch.py — shows a short on-screen message with the model that really answered.
#   python model_notice_patch.py [project dir]      (run after all other patches; safe to run twice)
import os
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
PKG = os.path.join(ROOT, "app", "src", "main", "java", "com", "zevorix", "assistant")
SERVICE = os.path.join(PKG, "data", "AiChatService.kt")
APP = os.path.join(PKG, "VoiceAssistantApp.kt")
CALL = "com.zevorix.assistant.data.ModelNotice."

KOTLIN = '''package com.zevorix.assistant.data

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.widget.Toast
import org.json.JSONObject

/** MODEL_NOTICE_V1 — "actualModel" is the name OpenRouter returned; without it the server's choice is shown. */
object ModelNotice {
    private var app: Context? = null
    fun init(context: Context) { app = context.applicationContext }

    fun show(info: JSONObject?) {
        val ctx = app ?: return
        if (info == null) return
        val actual = info.optString("actualModel", "")
        val model = actual.ifBlank { info.optString("model", "") }
        if (model.isBlank()) return
        val source = if (actual.isBlank()) "Server" else "OpenRouter"
        val switched = if (info.optBoolean("switched")) " (switched)" else ""
        Handler(Looper.getMainLooper()).post {
            Toast.makeText(ctx, "$source: $model$switched", Toast.LENGTH_LONG).show()
        }
    }
}
'''


def patch(path, rules):
    """rules: (line prefix, code to add, add before the line?, minimum matches)"""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if CALL in text:
        print("   = already applied:", os.path.basename(path))
        return
    lines = text.split("\n")
    for prefix, code, before, minimum in rules:
        out, hits = [], 0
        for line in lines:
            if line.strip().startswith(prefix):
                added = line[:len(line) - len(line.lstrip())] + CALL + code
                out += [added, line] if before else [line, added]
                hits += 1
            else:
                out.append(line)
        if hits < minimum:
            raise SystemExit("MODEL_NOTICE: expected {}+ matches of {!r} in {}, found {}".format(minimum, prefix, path, hits))
        lines = out
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print("   + patched:", os.path.basename(path))


with open(os.path.join(PKG, "data", "ModelNotice.kt"), "w", encoding="utf-8", newline="\n") as f:
    f.write(KOTLIN)
patch(SERVICE, [
    # streaming replies (main chat + live conversation)
    ('val chunk = json.optString("text")', 'show(json.optJSONObject("meta"))', True, 2),
    # non-streaming replies
    ('val full = json.optString("text", "").trim()', "show(json)", False, 1),
])
patch(APP, [("AiSettings.init(this)", "init(this)", False, 1)])
print(">> Model notice added.")


# ---- AGENT_MEMORY_V1: agent mode gets the previous messages of the chat, and the model notice ----
def replace_once(path, old, new):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if text.count(old) != 1:
        raise SystemExit("AGENT_MEMORY: expected one match of {!r} in {}, found {}".format(old, path, text.count(old)))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.replace(old, new))


RUNNER = os.path.join(PKG, "data", "AgentRunner.kt")
AGENT = os.path.join(PKG, "data", "AgentService.kt")
VIEWMODEL = os.path.join(PKG, "viewmodel", "MainViewModel.kt")

with open(SERVICE, "r", encoding="utf-8") as f:
    done = "fun agentHistory()" in f.read()
if done:
    print("   = already applied: agent memory")
else:
    replace_once(SERVICE, "    private fun remember(userText: String, answer: String) {",
                 """    /** Last messages of this chat for agent mode, oldest first. */
    fun agentHistory(): List<Pair<String, String>> = synchronized(lock) {
        history.takeLast(10).map { (if (it.first == "model") "assistant" else "user") to it.second.take(2000) }
    }

    fun rememberAgentTurn(userText: String, answer: String) = remember(userText, answer)

    private fun remember(userText: String, answer: String) {""")
    replace_once(RUNNER, "lang: String, host: AgentHost): String {",
                 "lang: String, host: AgentHost, history: List<Pair<String, String>> = emptyList()): String {")
    replace_once(RUNNER, 'val msgs = mutableListOf("user" to goal)',
                 'val msgs = (history + ("user" to goal)).toMutableList()')
    replace_once(VIEWMODEL, 'if (lang == AppLanguage.ENGLISH) "en" else "ar", host\n',
                 'if (lang == AppLanguage.ENGLISH) "en" else "ar", host, ai.agentHistory()\n')
    replace_once(VIEWMODEL, "            reply(answer, lang, speak = speak)\n        } catch (e: kotlinx.coroutines.CancellationException) {",
                 "            ai.rememberAgentTurn(text, answer)\n            reply(answer, lang, speak = speak)\n        } catch (e: kotlinx.coroutines.CancellationException) {")
    replace_once(AGENT, 'if (json.optString("type") == "tool") {',
                 'ModelNotice.show(json)\n                if (json.optString("type") == "tool") {')
    print(">> Agent mode now remembers the conversation.")


# ---- LARGE_FILES_V1: bigger code files, and agent mode steps aside while a file is open ----
with open(VIEWMODEL, "r", encoding="utf-8") as f:
    done = "premiumMaxWorkingFileBytes = 15_000_000" in f.read()
if done:
    print("   = already applied: large files")
else:
    replace_once(VIEWMODEL, "premiumMaxWorkingFileBytes = 12_000_000", "premiumMaxWorkingFileBytes = 15_000_000")
    replace_once(VIEWMODEL, "if (parsed is ParsedCommand.Unknown && _uiState.value.agentMode) {",
                 "if (parsed is ParsedCommand.Unknown && _uiState.value.agentMode && ai.workingFile == null) {")
    with open(VIEWMODEL, "r", encoding="utf-8") as f:
        t = f.read()
    for old, new in (("12MB", "15MB"), ("12 MB", "15 MB"), ("12 ميجابايت", "15 ميجابايت")):
        t = t.replace(old, new)
    with open(VIEWMODEL, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)
    print(">> Large files enabled (15 MB).")
