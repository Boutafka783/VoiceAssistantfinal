#!/usr/bin/env python3
"""Top-bar button that switches a licensed user between paid and free mode. Runs after all other patches.
Free mode reuses PremiumMode.testFree: the app sends no license, so the server applies the free limits."""
import pathlib
import sys

ROOT = pathlib.Path("app/src/main/java/com/zevorix/assistant")


def edit(rel, marker, pairs):
    f = ROOT / rel
    src = f.read_text(encoding="utf-8")
    if marker in src:
        return
    for old, new in pairs:
        if src.count(old) != 1:
            sys.exit(f"❌ free toggle: {rel}: expected 1 x {old!r}, found {src.count(old)}")
        src = src.replace(old, new)
    f.write_text(src, encoding="utf-8")


edit("data/LicenseManager.kt", "fun savedKey()", [
    ("    fun init(context: Context) {\n", "    fun init(context: Context) {\n        PremiumMode.init(context)\n"),
    ("        return hasLifetime() || subscriptionActive()\n",
     "        if (PremiumMode.testFree) return false\n        return hasLifetime() || subscriptionActive()\n"),
    ("    fun getBackendKey(): String {\n",
     "    /** The stored license even in free mode: top-ups and restore must keep using it. */\n"
     "    fun savedKey(): String = prefs?.getString(KEY_BACKEND_CODE, \"\") ?: \"\"\n\n"
     "    fun getBackendKey(): String {\n"),
])
edit("data/PremiumMode.kt", "fun toggle(", [
    ("    val paid = listOf(",
     "    fun toggle(context: Context, onNoPoints: () -> Unit) {\n"
     "        init(context)\n"
     "        if (active) { chooseTestFree(context, true); return }\n"
     "        testFree = false\n"
     "        prefs?.edit()?.putBoolean(\"test_free\", false)?.apply()\n"
     "        scope.launch {\n"
     "            refresh()\n"
     "            withContext(Dispatchers.Main) { if (!active) onNoPoints() }\n"
     "        }\n"
     "    }\n\n"
     "    val paid = listOf("),
    # switching modes must not look like a new top-up
    ("if (balance > points || plan == 0) {", "if (balance > p.getInt(\"last_points\", points) || plan == 0) {"),
    ("        points = balance\n",
     "        points = balance\n        if (!testFree) p.edit().putInt(\"last_points\", balance).apply()\n"),
])
edit("billing/NowPaymentsCheckout.kt", "LicenseManager.savedKey()", [
    ("LicenseManager.getBackendKey().takeIf", "LicenseManager.savedKey().takeIf")])
edit("data/AiChatService.kt", "LicenseManager.savedKey()", [
    ('LicenseManager.getBackendKey().takeIf { it.isNotBlank() }?.let { payload.put("licenseKey", it) }',
     'LicenseManager.savedKey().takeIf { it.isNotBlank() }?.let { payload.put("licenseKey", it) }')])
edit("data/LicenseRestore.kt", "LicenseManager.savedKey()", [
    ("private fun savedKey(): String = LicenseManager.getBackendKey()",
     "private fun savedKey(): String = LicenseManager.savedKey()")])
edit("ui/MainScreen.kt", "premium.toggle(", [(
    "                        if (isConfigLoaded && isPaymentEnabled) {\n                        TextButton(onClick = viewModel::openPaywall) {",
    '''                        if (com.zevorix.assistant.data.LicenseManager.savedKey().isNotBlank()) {
                            val premium = com.zevorix.assistant.data.PremiumMode
                            TextButton(onClick = {
                                premium.toggle(context) {
                                    android.widget.Toast.makeText(context, state.language.tr("لا توجد نقاط، اشحن رصيدك", "No points left, please top up"), android.widget.Toast.LENGTH_LONG).show()
                                }
                            }) {
                                Text(
                                    text = if (premium.active) "⚡ ${premium.points}" else state.language.tr("🆓 مجاني", "🆓 Free"),
                                    maxLines = 1
                                )
                            }
                        }
                        if (isConfigLoaded && isPaymentEnabled) {
                        TextButton(onClick = viewModel::openPaywall) {''')])
print("✅ paid/free toggle added")
