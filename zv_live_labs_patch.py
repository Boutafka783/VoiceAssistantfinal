# ZV-LIVE-LABS V1: the live voice conversation can read the open workshop (read-only).
# Imported by zv_voice_lab_patch.py, after every other patch. Safe to run twice.
PKG = "app/src/main/java/com/zevorix/assistant/"
# LabStateRegistry.eval already exists (phone_files_patch.py).
SESSION = PKG + "speech/GeminiLiveSession.kt"


def edit(path, old, new):
    s = open(path, encoding="utf-8").read()
    if new in s:
        return
    if s.count(old) != 1:
        raise SystemExit("zv_live_labs: %s: found %d times: %r" % (path, s.count(old), old[:70]))
    open(path, "w", encoding="utf-8", newline="\n").write(s.replace(old, new))


open(PKG + "service/ZvLiveLab.kt", "w", encoding="utf-8", newline="\n").write(open("ZvLiveLab.kt", encoding="utf-8").read())

edit(SESSION, '        start.put("control", true)\n', '        start.put("control", true)\n        start.put("labs", true) // ZV-LIVE-LABS V1\n')
edit(SESSION,
     "if (!com.zevorix.assistant.service.AgentTaskService.handle(app, m) { socket?.send(it) })\n",
     "if (!com.zevorix.assistant.service.ZvLiveLab.handle(m) { socket?.send(it) } &&\n"
     "                            !com.zevorix.assistant.service.AgentTaskService.handle(app, m) { socket?.send(it) })\n")
# ZV-LAB-REPORT V1: ask before building a circuit by voice, then speak progress and results.
open(PKG + "service/ZvLabWatch.kt", "w", encoding="utf-8", newline="\n").write(open("ZvLabWatch.kt", encoding="utf-8").read())
TASK = PKG + "service/AgentTaskService.kt"
edit(TASK, "    private suspend fun openCircuit(goal: String) {\n",
     "    private suspend fun openCircuit(goal: String) {\n"
     "        // ZV-LAB-REPORT V1: no answer or \"no\" = nothing starts.\n"
     "        val question = t(\"سأبدأ بناء هذه الدارة، وقد يستهلك نقاطاً: \", \"I will build this circuit; it may use points: \") + goal.take(300)\n"
     "        if (!ZvApproval.ask(applicationContext, question, touchOnly = false)) {\n"
     "            report(t(\"لم تتم الموافقة، لم أبدأ المهمة.\", \"Not approved. I did not start the task.\"))\n"
     "            return\n"
     "        }\n")
edit(TASK, '            .putExtra("zv_goal", goal))\n',
     '            .putExtra("zv_goal", goal))\n'
     '        ZvLabWatch.watch(this, "circuit", finalToo = false) // zvDone speaks the result\n')
edit(PKG + "data/AgentRunner.kt",
     'LabStateRegistry.runAgent(lab, args.optString("goal"), labs) else opened',
     'LabStateRegistry.runAgent(lab, args.optString("goal"), labs).also {\n'
     '                        if (JSONObject(it).optBoolean("ok")) com.zevorix.assistant.service.ZvLabWatch.watch(ctx, lab)\n'
     '                    } else opened')
print(">> Live voice can read the open workshop and reports its agent.")
