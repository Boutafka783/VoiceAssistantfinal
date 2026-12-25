#!/usr/bin/env python3
"""BROWSER CHAT V1: فتح المتصفح الداخلي من الدردشة ومن الوكيل.
يُشغَّل بعد agent_ui_patch.py و browser_patch.py. آمن لإعادة التشغيل."""
import sys

PKG = "app/src/main/java/com/zevorix/assistant/"
VM = PKG + "viewmodel/MainViewModel.kt"
RUN = PKG + "data/AgentRunner.kt"
MARK = "ZV-BROWSER-CHAT V1"


def swap(text, old, new):
    if text.count(old) != 1:
        sys.exit("browser_chat_patch: anchor not found once: " + old.strip())
    return text.replace(old, new)


FUN = r'''    /* ZV-BROWSER-CHAT V1: "افتح المتصفح" يفتح المتصفح الداخلي، بوضع الوكيل أو بدونه ودون استهلاك نقاط. */
    private fun handleInAppBrowser(text: String, lang: AppLanguage, speak: Boolean): Boolean {
        val t = text.replace(Regex("[\u064B-\u0652\u0640]"), "").trim().trimEnd('.', '!', '?', '؟').trim()
        val open = Regex(
            """(?:(?:من فضلك|please)\s+)?(?:افتح|إفتح|أفتح|شغل|open|launch)(?:\s+لي)?\s+(?:the\s+)?(?:(internal|external|in-app)\s+)?(?:المتصفح|متصفح|browser)(?:\s+(الداخلي|الخارجي|داخل التطبيق|خارج التطبيق))?(?:\s+(?:(?:and\s+)?search(?:\s+for)?|(?:و\s*)?(?:ابحث|إبحث|دور)(?:\s+(?:عن|على))?)\s+(.+)|\s+(?:على|on|at)\s+(\S+))?""",
            RegexOption.IGNORE_CASE
        )
        val search = Regex(
            """(?:(?:ابحث|إبحث|دور)(?:\s+(?:عن|على))?|search(?:\s+for)?)\s+(.+?)\s+(?:(?:في|ب)\s*المتصفح(?:\s+(الداخلي|الخارجي))?|(?:in|with)\s+(?:the\s+)?(?:(internal|external|in-app)\s+)?browser)""",
            RegexOption.IGNORE_CASE
        )
        val o = open.matchEntire(t)
        val s = if (o == null) search.matchEntire(t) ?: return false else null
        val goal: String
        val kind: String
        if (o != null) {
            kind = o.groupValues[1] + o.groupValues[2]
            goal = o.groupValues[3].ifBlank { o.groupValues[4] }.trim()
        } else {
            goal = s!!.groupValues[1].trim()
            kind = s.groupValues[2] + s.groupValues[3]
        }
        val external = kind.equals("external", ignoreCase = true) || kind == "الخارجي" || kind == "خارج التطبيق"
        val app = getApplication<Application>()
        try {
            val i = if (external) {
                val url = when {
                    goal.isEmpty() -> "https://www.google.com"
                    goal.startsWith("http://") || goal.startsWith("https://") -> goal
                    !goal.contains(' ') && goal.contains('.') -> "https://$goal"
                    else -> "https://www.google.com/search?q=" + android.net.Uri.encode(goal)
                }
                android.content.Intent(android.content.Intent.ACTION_VIEW, android.net.Uri.parse(url))
            } else {
                android.content.Intent(app, com.zevorix.assistant.BrowserActivity::class.java)
                    .also { if (goal.isNotEmpty()) it.putExtra("url", goal) }
            }
            app.startActivity(i.addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK))
            reply(
                if (external) lang.tr("فتحت المتصفح الخارجي.", "External browser opened.")
                else lang.tr("فتحت المتصفح الداخلي.", "In-app browser opened."),
                lang, speak = speak
            )
        } catch (e: Exception) {
            reply(lang.tr("تعذر فتح المتصفح.", "Could not open the browser."), lang, speak = speak)
        }
        return true
    }

'''

vm = open(VM, encoding="utf-8").read()
run = open(RUN, encoding="utf-8").read()
if MARK in vm:
    sys.exit(0)

vm = swap(vm, "    private fun process(text: String, speak: Boolean = true) {\n",
          FUN + "    private fun process(text: String, speak: Boolean = true) {\n")
vm = swap(vm, "            if (handleFollowUps(text, lang, speak)) return@launch\n",
          "            if (!_translatorMode.value && handleInAppBrowser(text, lang, speak)) return@launch\n"
          "            if (handleFollowUps(text, lang, speak)) return@launch\n")
# رسالة تفعيل وضع الوكيل: ذكر المتصفح بجانب الورشات
vm = swap(vm, "(الورشات، فتح التطبيقات", "(الورشات، المتصفح، فتح التطبيقات")
vm = swap(vm, "(labs, open apps", "(labs, browser, open apps")

# بحث الوكيل يفتح المتصفح الداخلي بدل المتصفح الخارجي
run = swap(run,
    'ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://www.google.com/search?q=" + Uri.encode(q))).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))\n'
    '                json(true, "search opened")\n',
    'openBrowser(ctx, "https://www.google.com/search?q=" + Uri.encode(q))\n')

open(VM, "w", encoding="utf-8", newline="\n").write(vm)
open(RUN, "w", encoding="utf-8", newline="\n").write(run)
print(">> BROWSER CHAT V1 applied")
