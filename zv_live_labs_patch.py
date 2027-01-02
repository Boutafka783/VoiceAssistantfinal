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
print(">> Live voice can read the open workshop.")
