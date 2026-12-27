"""LICENSE_RESTORE_V1: auto-restore after reinstall + browser pairing code (no sign-in). Run after premium_mode_patch.py."""
import sys

A = "app/src/main/java/com/zevorix/assistant"


def sub(path, old, new):
    s = open(path, encoding="utf-8").read()
    if new in s:
        return
    if s.count(old) != 1:
        sys.exit(f"LICENSE_RESTORE: anchor not found once in {path}: {old!r}")
    open(path, "w", encoding="utf-8").write(s.replace(old, new))


KOTLIN = r'''package com.zevorix.assistant.data

import android.os.Handler
import android.os.Looper
import com.zevorix.assistant.BuildConfig
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.net.URL
import kotlin.concurrent.thread

object LicenseRestore {
    private val client = OkHttpClient()

    /** Every launch, in the background. Never throws. */
    fun auto() {
        thread {
            runCatching {
                if (savedKey().isEmpty()) apply(post("restore", JSONObject()))
            }
        }
    }

    fun createPairCode(done: (ar: String, en: String) -> Unit) {
        val main = Handler(Looper.getMainLooper())
        thread {
            val code = runCatching { post("pair/create", JSONObject().put("licenseKey", savedKey())).second.optString("code") }.getOrDefault("")
            main.post {
                if (code.isEmpty()) done("تعذر إنشاء الرمز. تأكد من تفعيل الترخيص.", "Could not create a code. Check your license.")
                else done("رمز الربط: $code (صالح 10 دقائق)", "Pairing code: $code (valid 10 minutes)")
            }
        }
    }

    private fun savedKey(): String = LicenseManager.getBackendKey()

    private fun apply(response: Pair<Int, JSONObject>): Boolean =
        response.first == 200 && LicenseManager.grantLifetime(response.second.optString("licenseKey"))

    private fun post(path: String, body: JSONObject): Pair<Int, JSONObject> {
        val server = URL(BuildConfig.VIDEO_SERVER_URL)
        body.put("deviceId", CreditsManager.currentDeviceId())
        val request = Request.Builder()
            .url(URL(server.protocol, server.host, server.port, "/api/license/$path"))
            .post(body.toString().toRequestBody("application/json".toMediaType()))
        client.newCall(request.build()).execute().use {
            return it.code to runCatching { JSONObject(it.body?.string().orEmpty()) }.getOrDefault(JSONObject())
        }
    }
}
'''
open(f"{A}/data/LicenseRestore.kt", "w", encoding="utf-8").write(KOTLIN)

sub(f"{A}/VoiceAssistantApp.kt",
    "        CreditsManager.init(this)\n",
    "        CreditsManager.init(this)\n        com.zevorix.assistant.data.LicenseRestore.auto()\n")

D = f"{A}/ui/AccountDialog.kt"
sub(D, "    AlertDialog(\n        onDismissRequest = onDismiss,\n",
    '''    var restoreMessage by remember { mutableStateOf("") }

    AlertDialog(
        onDismissRequest = onDismiss,
''')
sub(D, '                AccountInfoRow(tr("الترخيص", "License"), license)\n',
    '''                AccountInfoRow(tr("الترخيص", "License"), license)
                TextButton(onClick = {
                    com.zevorix.assistant.data.LicenseRestore.createPairCode { ar, en -> restoreMessage = tr(ar, en) }
                }) { Text(tr("ربط متصفح برمز", "Pair a browser with a code")) }
                if (restoreMessage.isNotEmpty()) Text(restoreMessage)
''')
# TEST_FREE_V1: admin switch that behaves like a free user (no key sent, balance shown as 0) without touching the server.
P = f"{A}/data/PremiumMode.kt"
sub(P, "    var showDashboard by mutableStateOf(false)\n",
    """    var showDashboard by mutableStateOf(false)
    var testFree by mutableStateOf(false); private set

    fun chooseTestFree(context: Context, on: Boolean) {
        init(context)
        testFree = on
        prefs?.edit()?.putBoolean("test_free", on)?.apply()
        if (on) apply(0) else scope.launch { refresh() }
    }
""")
sub(P, '        auto = p.getBoolean("auto", true)\n',
    '        auto = p.getBoolean("auto", true)\n        testFree = p.getBoolean("test_free", false)\n')
sub(P, "withContext(Dispatchers.Main) { apply(balance) }",
    "withContext(Dispatchers.Main) { apply(if (testFree) 0 else balance) }")
sub(f"{A}/data/LicenseManager.kt", "    fun getBackendKey(): String {\n",
    '    fun getBackendKey(): String {\n        if (PremiumMode.testFree) return ""\n')
# The "remember token" checkbox is the owner's paid/free switch: checked = owner license, unchecked = free.
ADMIN = f"{A}/AdminStatsActivity.kt"
sub(ADMIN, "var keepToken by remember { mutableStateOf(prefs.contains(\"token\")) }",
    "var keepToken by remember { mutableStateOf(prefs.contains(\"token\") && !com.zevorix.assistant.data.PremiumMode.testFree) }")
sub(ADMIN, """            Checkbox(checked = keepToken, onCheckedChange = { keepToken = it })
            Text("تذكّر الرمز على هذا الجهاز")
""", """            Checkbox(checked = keepToken, enabled = !licBusy && (keepToken || token.isNotBlank()), onCheckedChange = { on ->
                if (!on) {
                    keepToken = false
                    prefs.edit().remove("token").apply()
                    com.zevorix.assistant.data.PremiumMode.chooseTestFree(ctx, true)
                    licMsg = "أنت الآن على النسخة المجانية"
                } else {
                    licBusy = true
                    licMsg = null
                    fetchOwnerLicense(base, token, com.zevorix.assistant.data.CreditsManager.currentDeviceId()) { res ->
                        licBusy = false
                        res.onSuccess { key ->
                            if (com.zevorix.assistant.data.LicenseManager.grantLifetime(key)) {
                                keepToken = true
                                prefs.edit().putString("base", base.trim()).putString("token", token.trim()).apply()
                                com.zevorix.assistant.data.PremiumMode.chooseTestFree(ctx, false)
                                licMsg = "أنت الآن على النسخة المدفوعة ✅"
                            } else licMsg = "الكود رُفض: تحقق من مفتاح الخادم"
                        }.onFailure { e -> licMsg = e.message ?: "تعذّر الاتصال بالخادم" }
                    }
                }
            })
            Text("تذكّر الرمز (النسخة المدفوعة)")
""")
s = open(ADMIN, encoding="utf-8").read()
if "activateOwnerLicense() }, enabled" in s:
    start = s.index("        OutlinedButton(onClick = { activateOwnerLicense() }")
    end = s.index("        licMsg?.let", start)
    open(ADMIN, "w", encoding="utf-8").write(s[:start] + s[end:])
print(">> LICENSE_RESTORE_V1 + TEST_FREE_V1 applied")
