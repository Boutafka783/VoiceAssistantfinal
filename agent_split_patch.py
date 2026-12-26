# agent_split_patch.py: the external (phone) agent is separate from the in-app agent. Run AFTER device_info_patch.py.
import sys

P = "app/src/main/java/com/zevorix/assistant/"
CONTROL = P + "service/ZvControlService.kt"
API = P + "data/AgentService.kt"
RUNNER = P + "data/AgentRunner.kt"
VM = P + "viewmodel/MainViewModel.kt"
SVC = "com.zevorix.assistant.service.ZvControlService"
files = {p: open(p, encoding="utf-8").read() for p in (CONTROL, API, RUNNER, VM)}
if "ZV-AGENT-SPLIT V1" in files[CONTROL]:
    sys.exit(0)


def swap(path, old, new, count=1):
    if files[path].count(old) != count:
        sys.exit("agent_split_patch: %s: %r found %d times" % (path, old[:60], files[path].count(old)))
    files[path] = files[path].replace(old, new)


swap(CONTROL, "        var agentOn = false\n", """        var agentOn = false
        // ZV-AGENT-SPLIT V1: true only while a task from the floating chat is running.
        @Volatile var external = false
        /** Turns of the external agent; the in-app agent never reads them. */
        val externalHistory = mutableListOf<Pair<String, String>>()
""")
# phone mode, screenshots and phone tools follow the running task, not the menu switch
swap(API, SVC + ".agentOn", SVC + ".external", 2)
swap(RUNNER, SVC + ".agentOn", SVC + ".external", 2)

swap(VM, """                runAgent(text, lang, false)
                val answer""", """                %s.external = true
                runAgent(text, lang, false)
                val answer""" % SVC)
swap(VM, """            } finally {
                _uiState.update { if (it.status == AssistantStatus.PROCESSING)""", """            } finally {
                %s.external = false
                _uiState.update { if (it.status == AssistantStatus.PROCESSING)""" % SVC)
# the external agent reads the chat history plus its own; it writes only to its own
swap(VM, "        try {\n            val answer = com.zevorix.assistant.data.AgentRunner.run(\n", """        val outside = %(s)s.external
        try {
            val answer = com.zevorix.assistant.data.AgentRunner.run(
""" % {"s": SVC})
swap(VM, "host, ai.agentHistory()\n", "host,\n                ai.agentHistory() + if (outside) %s.externalHistory.toList() else emptyList()\n" % SVC)
swap(VM, "            ai.rememberAgentTurn(text, answer)\n", """            if (outside) {
                val past = %(s)s.externalHistory
                past.add("user" to text)
                past.add("assistant" to answer.take(2000))
                while (past.size > 8) past.removeAt(0)
            } else ai.rememberAgentTurn(text, answer)
""" % {"s": SVC})

# a button in the floating chat that brings Zevorix to the front
CLOSE = '        button(t(\"✕ إغلاق\", \"✕ Close\")) { closePanel() }\n'
swap(CONTROL, CLOSE, """        button(t("📱 فتح Zevorix", "📱 Open Zevorix")) {
            closePanel()
            packageManager.getLaunchIntentForPackage(packageName)?.let {
                startActivity(it.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            }
        }
""" + CLOSE)

# "Busy" fix: a new app screen takes over the floating chat, a closed one lets go of it
start = "            %s.agentOn = true\n" % SVC
end = "            %s.instance?.showChatDot()\n" % SVC
if files[VM].count(start) != 1 or files[VM].count(end) != 1:
    sys.exit("agent_split_patch: floating chat binding not found")
i = files[VM].index(start) + len(start)
j = files[VM].index(end) + len(end)
binding = files[VM][i:j]
files[VM] = files[VM][:i] + "            bindBubble()\n" + files[VM][j:]
swap(VM, "    fun toggleAgentPhone() {\n", """    private fun bindBubble() {
        %s.chatOwner = this
""" % SVC + binding + """    }

    fun toggleAgentPhone() {
""")
swap(VM, "        _uiState.update { it.copy(agentMode = agentPrefs.getBoolean(\"agent_mode\", true)) }\n",
     """        _uiState.update { it.copy(agentMode = agentPrefs.getBoolean("agent_mode", true)) }
        if (%s.agentOn) bindBubble()
""" % SVC)
swap(VM, "override fun onCleared() {\n", """override fun onCleared() {
        if (%(s)s.chatOwner === this) {
            %(s)s.chatOwner = null
            %(s)s.chatSend = null
            %(s)s.chatReply = null
        }
""" % {"s": SVC})
swap(CONTROL, "        @Volatile var external = false\n", """        @Volatile var external = false
        /** The app screen the floating chat is bound to. */
        var chatOwner: Any? = null
""")

for path, text in files.items():
    open(path, "w", encoding="utf-8", newline="\n").write(text)
print(">> agent split applied")
