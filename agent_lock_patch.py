#!/usr/bin/env python3
# ZV-AGENT-LOCK V1: closes the gaps left by agent_task_patch.py. Run right after it (last source patch).
P = "app/src/main/java/com/zevorix/assistant/"
APPROVAL = P + "service/ZvApproval.kt"
TASK = P + "service/AgentTaskService.kt"
CONTROL = P + "service/ZvControlService.kt"
RUNNER = P + "data/AgentRunner.kt"
GATE = P + "data/PointsGate.kt"
WEB, PDF, LIB = P + "ZvWeb.kt", P + "ZvPdf.kt", P + "ZvLibrary.kt"
MARK = "ZV-AGENT-LOCK V1"
ZV = "com.zevorix.assistant.service."
files = {}


def load(p):
    if p not in files:
        with open(p, encoding="utf-8") as f:
            files[p] = f.read()
    return files[p]


def swap(p, old, new, count=1):
    s = load(p)
    if s.count(old) != count:
        raise SystemExit("%s: %s: anchor found %d times (expected %d): %r" % (MARK, p, s.count(old), count, old[:80]))
    files[p] = s.replace(old, new)


if MARK in load(APPROVAL):
    raise SystemExit(0)

# 1) one approval for the lab agents too: voice + notification + timeout = refused
swap(APPROVAL, "    fun isSensitive(text: String)", """    // ZV-AGENT-LOCK V1: the same approval for a dialog that is already on screen.
    fun watch(dialog: android.app.AlertDialog, question: String) {
        val cancel = begin(dialog.context, question) { ok ->
            if (dialog.isShowing) dialog.getButton(
                if (ok) android.app.AlertDialog.BUTTON_POSITIVE else android.app.AlertDialog.BUTTON_NEGATIVE
            )?.performClick()
        }
        dialog.window?.decorView?.addOnAttachStateChangeListener(object : android.view.View.OnAttachStateChangeListener {
            override fun onViewAttachedToWindow(v: android.view.View) {}
            override fun onViewDetachedFromWindow(v: android.view.View) { cancel() }
        })
    }

    fun isSensitive(text: String)""")

# the 35 s start again once the question has been spoken
swap(APPROVAL, "{ if (current?.id == r.id) startListening(r) }\n",
     """{
            if (current?.id == r.id) {
                main.removeCallbacks(expire)
                main.postDelayed(expire, TIMEOUT_MS)
                startListening(r)
            }
        }
""")

# more delete / send / pay words (they become touch only)
swap(APPROVAL, '"دفع|شراء|', '"سداد|سدد|إزالة|ازالة|أزل|مسح|فسخ|ابعث|أبعث|حوّل|" +\n        "\\\\b(payer|paiement|acheter|supprimer|effacer|envoyer)|" +\n        "دفع|شراء|')

W = ZV + "ZvApproval.watch(it, "
swap(GATE, "            dialog.show()\n", "            dialog.show()\n            %sdialog, text)\n" % (ZV + "ZvApproval.watch("))

s = load(WEB)
tail = ".setOnCancelListener { deny() }\n                .show()"
parts = s.split(tail)
if len(parts) != 3:
    raise SystemExit("%s: ZvWeb dialogs found %d times (expected 2)" % (MARK, len(parts) - 1))
# order in the file: openBrowser (url), then ask (q)
files[WEB] = (parts[0] + tail + ".also { " + W + '"Browser:\\n" + url) }' +
              parts[1] + tail + ".also { " + W + '"Web:\\n" + q) }' + parts[2])

swap(PDF, '.setOnCancelListener { stop("user denied") }\n            .show()',
     '.setOnCancelListener { stop("user denied") }\n            .show().also { ' + W + '"PDF:\\n" + q) }')
swap(LIB, ".setOnCancelListener { done(false) }.show()",
     ".setOnCancelListener { done(false) }.show().also { " + W + '"$title\\n$msg") }')

# 2) video and music also run from the service (they were "not available in this build")
swap(TASK, "        }\n        chat.addUserMessage(goal)\n", """
            override suspend fun generateVideo(prompt: String, model: String?): String = media { ai, id, key ->
                ai.generateVideoRequest(prompt, id, key)
            }

            override suspend fun generateMusic(prompt: String): String = media { ai, id, key ->
                ai.generateMusicRequest(prompt, id, key)
            }

            private suspend fun media(
                call: suspend (AiChatService, String, String) -> com.zevorix.assistant.data.AiResult
            ): String {
                val id = com.zevorix.assistant.data.CreditsManager.currentDeviceId().ifBlank {
                    Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID).orEmpty()
                }
                val ai = AiChatService(MemoryManager(app as android.app.Application))
                return when (val r = call(ai, id, com.zevorix.assistant.data.LicenseManager.getRequestKey())) {
                    is com.zevorix.assistant.data.AiResult.Success -> {
                        chat.addAssistantMessage(r.text)
                        com.zevorix.assistant.data.CreditsManager.syncWithCloud()
                        "ok: request accepted, it is not finished yet"
                    }
                    is com.zevorix.assistant.data.AiResult.Error -> "error: " + r.kind
                }
            }
        }
        chat.addUserMessage(goal)
""")

# 3) phone control never acts behind the lock screen
swap(TASK, "        /** Waits up to 10 minutes for the user to unlock (or open the app). */\n",
     """        fun isLocked(context: Context) =
            context.getSystemService(KeyguardManager::class.java).isKeyguardLocked

        /** The accessibility service needs no overlay permission, only an unlocked phone. */
        suspend fun waitForUnlock(context: Context): Boolean {
            if (!isLocked(context)) return true
            ZvApproval.announce(context, if (Locale.getDefault().language == "en")
                "Unlock the phone to continue." else "افتح قفل الهاتف لأكمل.")
            return withTimeoutOrNull(10 * 60_000L) {
                while (isLocked(context)) delay(2000L)
                true
            } == true
        }

        /** Waits up to 10 minutes for the user to unlock (or open the app). */
""")
swap(RUNNER, "external && r.tool in PHONE_TOOLS) phone(r.tool, r.args)\n",
     """external && r.tool in PHONE_TOOLS) {
                                if (r.tool == "device_info" || %sAgentTaskService.waitForUnlock(ctx)) phone(r.tool, r.args)
                                else json(false, "phone stayed locked; this step was not done")
                            }
""" % ZV)
swap(CONTROL, '        if (dialog != null) return done("Another action is waiting for the user.")\n',
     '        if (dialog != null) return done("Another action is waiting for the user.")\n'
     '        if (name != "device_info" && AgentTaskService.isLocked(this))\n'
     '            return done("The phone is locked. Nothing was done. Ask the user to unlock it.")\n')
swap(CONTROL, "done(if (allowed || agentOn) result(",
     'done(if (AgentTaskService.isLocked(this)) "The phone is locked. Nothing was done."\n'
     '                    else if (allowed || agentOn) result(')
# ZvApproval owns the timeout; this is only a safety net
swap(CONTROL, "main.postDelayed(expire, 25_000L)", "main.postDelayed(expire, 120_000L)")

# write only after every anchor matched
for p, text in files.items():
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
print(">> %s applied" % MARK)
