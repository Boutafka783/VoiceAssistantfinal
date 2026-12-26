# app_site_route_patch.py: "make me an app / website" in chat opens the in-app browser with its agent as guide.
# Run AFTER browser_chat_patch.py.
import sys

VM = "app/src/main/java/com/zevorix/assistant/viewmodel/MainViewModel.kt"
MARK = "ZV-APP-SITE-ROUTE V1"
with open(VM, encoding="utf-8") as f:
    s = f.read()
if MARK in s:
    sys.exit(0)


def swap(old, new):
    global s
    if s.count(old) != 1:
        sys.exit("%s: anchor %r found %d times" % (MARK, old.strip()[:60], s.count(old)))
    s = s.replace(old, new)


KT = r'''    /* ZV-APP-SITE-ROUTE V1 */
    private fun handleAppOrSiteRequest(text: String, lang: AppLanguage, speak: Boolean): Boolean {
        val t = text.replace(Regex("[\u064B-\u0652\u0640]"), "").trim()
        val request = Regex(
            """^(?:(?:من فضلك|أريد|اريد|نحب|أبغى|ابغى|ممكن|هل يمكنك|please|i want to|i need to|can you)\s+)?(?:(?:أن|ان)\s+)?""" +
                """(?:اصنع|أصنع|إصنع|تصنع|صنع|أنشئ|انشئ|أنشي|تنشئ|إنشاء|انشاء|اعمل|إعمل|اعملي|نعمل|صمم|تصمم|تصميم|ابني|ابن|بناء|برمج|make|create|build|design)""" +
                """(?:\s+(?:لي|me))?(?:\s+(?:a|an))?(?:\s+\S+){0,2}?\s+(?:ال)?(تطبيق|موقع|app\b|application\b|website\b|web site\b)""",
            RegexOption.IGNORE_CASE
        ).find(t) ?: return false
        val site = request.groupValues[1].lowercase().let { it == "موقع" || it.startsWith("web") }
        val url = if (t.contains("netlify", true) || t.contains("نتليفاي")) "https://app.netlify.com/"
            else "https://github.com/new"
        val plan = if (site) lang.tr(
            "وجهني لصنع موقع: ملفاته في مستودع GitHub ثم نشره على Netlify. الطلب: ",
            "Guide me to make a website: files in a GitHub repository, then publish on Netlify. Request: ")
        else lang.tr(
            "وجهني لصنع تطبيق عبر GitHub: المستودع ثم الملفات ثم البناء بـ Actions. الطلب: ",
            "Guide me to make an app on GitHub: repository, files, then build with Actions. Request: ")
        val app = getApplication<Application>()
        try {
            app.startActivity(android.content.Intent(app, com.zevorix.assistant.BrowserActivity::class.java)
                .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK)
                .putExtra("url", url)
                .putExtra("zv_guide", (plan + text).take(400)))
            reply(lang.tr("فتحت المتصفح، وسيوجهك الوكيل خطوة بخطوة. سجّل الدخول بنفسك.",
                "Browser opened; the agent will guide you step by step. Sign in yourself."), lang, speak = speak)
        } catch (e: Exception) {
            reply(lang.tr("تعذر فتح المتصفح.", "Could not open the browser."), lang, speak = speak)
        }
        return true
    }

'''
swap("    private fun process(text: String, speak: Boolean = true) {\n",
     KT + "    private fun process(text: String, speak: Boolean = true) {\n")
swap("            if (!_translatorMode.value && handleInAppBrowser(text, lang, speak)) return@launch\n",
     "            if (!_translatorMode.value && handleAppOrSiteRequest(text, lang, speak)) return@launch\n"
     "            if (!_translatorMode.value && handleInAppBrowser(text, lang, speak)) return@launch\n")
with open(VM, "w", encoding="utf-8", newline="\n") as f:
    f.write(s)
print(">> %s applied" % MARK)
