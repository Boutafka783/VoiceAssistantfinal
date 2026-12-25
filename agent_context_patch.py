#!/usr/bin/env python3
"""AGENT CONTEXT V1: الوكيل يفتح الورشة/المتصفح/صانع الفيديو حسب سياق المحادثة.
يُشغَّل بعد browser_chat_patch.py. آمن لإعادة التشغيل.
ZV_SKIP_INDEX=1 لا يلمس index.js (في CI)."""
import glob, os, sys

MARK = "ZV-AGENT-CTX V1"
PENDING = {}


def die(m):
    sys.exit("agent_context_patch: " + m)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def one(name):
    h = glob.glob("app/src/main/java/com/zevorix/assistant/**/" + name, recursive=True)
    h = [p for p in h if os.path.dirname(p) != "app/src/main/java/com/zevorix/assistant" or name == "BrowserActivity.kt"]
    if len(h) != 1:
        die("%s: found %d files" % (name, len(h)))
    return h[0]


def swap(s, old, new):
    if s.count(old) != 1:
        die("anchor not found once: " + old.strip()[:80])
    return s.replace(old, new)


# ---------------- server ----------------
TOOL = """    /* ZV-AGENT-CTX V1 */
    guide_web: {
        free: true, confirm: false,
        en: 'Opens a website in the in-app browser with a step-by-step guide panel. Use it when the user wants to do something on a website (publish a site, create an account, get an API key, order parts). url must be a full https address of the official site; goal describes what the user wants to achieve there.',
        args: { url: { type: 'text', required: true, max: 300 }, goal: { type: 'text', required: true, max: 400 } }
    },
"""

RULES = """        /* ZV-AGENT-CTX V1 */
        'Act on the conversation context: when the user says they WANT to make something, open the right place yourself without waiting to be asked.',
        '- electronic device or circuit: lab circuit; if it needs a microcontroller, lab code. Robot: robot. Mechanism: mech. House plan: arch. Drone or plane: flight. Video: video. Android app or website files: appbuilder.',
        '- If the goal is detailed enough use lab_task, otherwise open_lab and then ask what exactly they want to build.',
        '- publishing a website: guide_web with url https://app.netlify.com/signup (or https://app.netlify.com/drop if they already have an account).',
        '- Open only ONE place per request. Do not open anything for a mere question or if the user says not to.',
        '- After opening a website, include its full link in your final text. Never ask for passwords or verification codes.',
"""

if os.environ.get("ZV_SKIP_INDEX") != "1":
    s = read("index.js")
    if MARK not in s:
        s = swap(s, "    open_app: {\n", TOOL + "    open_app: {\n")
        s = swap(s, "        'Rules:',\n", RULES + "        'Rules:',\n")
        PENDING["index.js"] = s

# ---------------- app ----------------
if os.path.isdir("app/src/main/java"):
    p = one("AgentRunner.kt")
    s = read(p)
    if MARK not in s:
        s = swap(s, "suspend fun run(context: Context, goal: String, lang: String, host: AgentHost): String {",
                 "/* ZV-AGENT-CTX V1 */\n    suspend fun run(context: Context, goal: String, lang: String, host: AgentHost, history: List<Pair<String, String>> = emptyList()): String {")
        s = swap(s, 'val msgs = mutableListOf("user" to goal)', 'val msgs = (history + ("user" to goal)).toMutableList()')
        s = swap(s, '            "open_lab" -> openLab(ctx, args.optString("lab"))\n',
                 '            "open_lab" -> openLab(ctx, args.optString("lab"))\n'
                 '            "guide_web" -> guideWeb(ctx, args.optString("url"), args.optString("goal"))\n')
        s = swap(s, "    private fun openApp(ctx: Context, name: String): String {", r'''    private fun guideWeb(ctx: Context, url: String, goal: String): String {
        if (!url.startsWith("https://")) return json(false, "url must start with https://")
        ctx.startActivity(
            Intent(ctx, com.zevorix.assistant.BrowserActivity::class.java)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                .putExtra("url", url)
                .putExtra("zv_guide", goal)
        )
        return json(true, "the in-app browser is open on $url and its guide panel is helping the user there")
    }

    private fun openApp(ctx: Context, name: String): String {''')
        PENDING[p] = s

    p = one("MainViewModel.kt") if False else "app/src/main/java/com/zevorix/assistant/viewmodel/MainViewModel.kt"
    s = read(p)
    if MARK not in s:
        head = "    private suspend fun runAgent(text: String, lang: AppLanguage, speak: Boolean) {\n"
        s = swap(s, head, head + r'''        /* ZV-AGENT-CTX V1: آخر رسائل المحادثة حتى يفهم الوكيل السياق (أدوار متناوبة، تبدأ بالمستخدم). */
        val zvHistory = mutableListOf<Pair<String, String>>()
        repository.messages.value.dropLastWhile { it.isUser }.takeLast(8)
            .dropWhile { !it.isUser }
            .forEach { m ->
                val role = if (m.isUser) "user" else "assistant"
                val body = m.text.take(1200)
                if (body.isBlank()) return@forEach
                if (zvHistory.lastOrNull()?.first == role) {
                    zvHistory[zvHistory.lastIndex] = role to (zvHistory.last().second + "\n" + body)
                } else zvHistory.add(role to body)
            }
        if (zvHistory.lastOrNull()?.first == "user") zvHistory.removeAt(zvHistory.lastIndex)
''')
        s = swap(s, 'if (lang == AppLanguage.ENGLISH) "en" else "ar", host\n            )',
                 'if (lang == AppLanguage.ENGLISH) "en" else "ar", host, zvHistory\n            )')
        PENDING[p] = s

    p = one("BrowserActivity.kt")
    s = read(p)
    if MARK not in s:
        s = swap(s, "        newTab(toUrl(start))\n    }\n",
                 '        newTab(toUrl(start))\n'
                 '        if (savedInstanceState == null) intent?.getStringExtra("zv_guide")?.takeIf { it.isNotBlank() }?.let { startGuide(it) }\n'
                 '    }\n')
        s = swap(s, "    private fun buildAgentPanel() {\n", r'''    /* ZV-AGENT-CTX V1: دليل موجَّه بهدف قادم من الدردشة. */
    private fun startGuide(goal: String) {
        val next = label(t("➡️ الخطوة التالية", "➡️ Next step"), 15f).apply {
            setTextColor(ACCENT)
            setOnClickListener { askNextStep(goal) }
        }
        agentPanel.addView(next, 0, LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(40)))
        fun begin() {
            agentPanel.visibility = View.VISIBLE
            waitThenAsk(goal, 0)
        }
        if (prefs().getBoolean("agent_consent", false)) { begin(); return }
        AlertDialog.Builder(this)
            .setMessage(t("ليرشدك الوكيل يُرسل نص الصفحة المفتوحة إلى خدمة الذكاء الاصطناعي. لا يقرأ ما تكتبه في الحقول.",
                "To guide you, the open page's text is sent to the AI service. What you type in fields is not read."))
            .setPositiveButton(t("موافق", "Agree")) { _, _ ->
                prefs().edit().putBoolean("agent_consent", true).apply()
                begin()
            }
            .setNegativeButton(t("إلغاء", "Cancel"), null)
            .show()
    }

    private fun waitThenAsk(goal: String, tries: Int) {
        agentPanel.postDelayed({
            if (isFinishing) return@postDelayed
            if ((cur()?.web?.progress ?: 0) < 100 && tries < 15) waitThenAsk(goal, tries + 1) else askNextStep(goal)
        }, 1000)
    }

    private fun askNextStep(goal: String) {
        agentInput.setText(t("هدفي: $goal. ما الخطوة التالية في هذه الصفحة؟", "My goal: $goal. What is the next step on this page?"))
        askAgent()
    }

    private fun buildAgentPanel() {
''')
        PENDING[p] = s

for path, text in PENDING.items():
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
print(">> AGENT CONTEXT V1 applied:", len(PENDING), "files")
