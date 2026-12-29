"""LICENSE_RESTORE_V1: auto-restore after reinstall + browser pairing code + optional Google account. Run after premium_mode_patch.py."""
import os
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

    /** GOOGLE_ACCOUNT_V1: keep or bring back the license with a signed-in account. */
    fun google(token: String, delete: Boolean, done: (ar: String, en: String) -> Unit) {
        val main = Handler(Looper.getMainLooper())
        thread {
            val result = runCatching {
                val key = savedKey()
                when {
                    delete -> if (post("account-delete", JSONObject(), token).first == 200)
                        "حُذف الحساب. الترخيص باقٍ على هذا الهاتف." to "Account deleted. The license stays on this phone."
                    else "تعذر حذف الحساب" to "Could not delete the account"
                    key.isNotEmpty() -> when (post("link", JSONObject().put("licenseKey", key), token).first) {
                        200 -> "رُبط الترخيص بحسابك ✅" to "License linked to your account ✅"
                        409 -> "الترخيص مربوط بحساب آخر" to "This license belongs to another account"
                        else -> "تعذر ربط الترخيص" to "Could not link the license"
                    }
                    else -> post("account-restore", JSONObject(), token).let { response ->
                        when {
                            apply(response) -> "استُعيد الترخيص ✅" to "License restored ✅"
                            response.first == 404 -> "لا يوجد ترخيص في هذا الحساب" to "No license on this account"
                            response.first == 429 -> "نُقل الترخيص مؤخراً. أعد المحاولة بعد 24 ساعة." to "Moved recently. Try again in 24 hours."
                            else -> "تعذرت استعادة الترخيص" to "Could not restore the license"
                        }
                    }
                }
            }.getOrDefault("تعذر الاتصال" to "Connection failed")
            main.post { done(result.first, result.second) }
        }
    }

    private fun savedKey(): String = LicenseManager.getBackendKey()

    private fun apply(response: Pair<Int, JSONObject>): Boolean =
        response.first == 200 && LicenseManager.grantLifetime(response.second.optString("licenseKey"))

    private fun post(path: String, body: JSONObject, token: String = ""): Pair<Int, JSONObject> {
        val server = URL(BuildConfig.VIDEO_SERVER_URL)
        body.put("deviceId", CreditsManager.currentDeviceId())
        val request = Request.Builder()
            .url(URL(server.protocol, server.host, server.port, "/api/license/$path"))
            .post(body.toString().toRequestBody("application/json".toMediaType()))
        if (token.isNotEmpty()) request.header("Authorization", "Bearer $token")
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
# GOOGLE_ACCOUNT_V1: optional Google sign-in in the account dialog.
UI = r'''package com.zevorix.assistant.ui

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.platform.LocalContext
import com.google.android.gms.auth.api.signin.GoogleSignIn
import com.google.android.gms.auth.api.signin.GoogleSignInOptions
import com.google.android.gms.common.api.ApiException
import com.google.firebase.auth.FirebaseAuth
import com.google.firebase.auth.GoogleAuthProvider
import com.zevorix.assistant.data.LicenseRestore
import kotlinx.coroutines.launch
import kotlinx.coroutines.tasks.await

@Composable
fun GoogleAccountButtons(tr: (String, String) -> String) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var message by remember { mutableStateOf("") }
    var deleting by rememberSaveable { mutableStateOf(false) }
    var confirm by rememberSaveable { mutableStateOf(false) }

    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        val attempt = runCatching { GoogleSignIn.getSignedInAccountFromIntent(result.data).getResult(ApiException::class.java).idToken }
        val google = attempt.getOrNull()
        if (google == null) {
            val code = (attempt.exceptionOrNull() as? ApiException)?.statusCode
            message = tr("لم يكتمل تسجيل الدخول", "Sign-in was not completed") + (code?.let { " ($it)" } ?: "")
        } else scope.launch {
            val token = runCatching {
                val user = FirebaseAuth.getInstance().signInWithCredential(GoogleAuthProvider.getCredential(google, null)).await().user
                user?.getIdToken(false)?.await()?.token
            }.getOrNull()
            if (token == null) message = tr("تعذر تسجيل الدخول", "Sign-in failed")
            else LicenseRestore.google(token, deleting) { ar, en ->
                message = tr(ar, en)
                if (deleting) FirebaseAuth.getInstance().signOut()
            }
        }
    }

    fun start(delete: Boolean) {
        val res = ctx.resources.getIdentifier("default_web_client_id", "string", ctx.packageName)
        if (res == 0) {
            message = tr("تسجيل الدخول غير مهيأ في هذه النسخة", "Sign-in is not set up in this build")
            return
        }
        deleting = delete
        val options = GoogleSignInOptions.Builder(GoogleSignInOptions.DEFAULT_SIGN_IN).requestIdToken(ctx.getString(res)).build()
        val client = GoogleSignIn.getClient(ctx, options)
        client.signOut().addOnCompleteListener { launcher.launch(client.signInIntent) }
    }

    OutlinedButton(onClick = { start(false) }) { Text(tr("حفظ/استعادة الترخيص بحساب جوجل", "Save/restore license with Google")) }
    TextButton(onClick = { confirm = true }) { Text(tr("حذف الحساب", "Delete account")) }
    if (message.isNotEmpty()) Text(message)
    if (confirm) AlertDialog(
        onDismissRequest = { confirm = false },
        title = { Text(tr("حذف الحساب؟", "Delete account?")) },
        text = { Text(tr("يُفصل حساب جوجل والمتصفحات المربوطة. الترخيص يبقى على هذا الهاتف.", "Your Google account and linked browsers are removed. The license stays on this phone.")) },
        confirmButton = { TextButton(onClick = { confirm = false; start(true) }) { Text(tr("حذف", "Delete")) } },
        dismissButton = { TextButton(onClick = { confirm = false }) { Text(tr("إلغاء", "Cancel")) } }
    )
}
'''
open(f"{A}/ui/GoogleAccount.kt", "w", encoding="utf-8").write(UI)
sub(D, "                if (restoreMessage.isNotEmpty()) Text(restoreMessage)\n",
    "                if (restoreMessage.isNotEmpty()) Text(restoreMessage)\n                GoogleAccountButtons(tr)\n")
# The dialog is now taller than small screens.
sub(D, "            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {\n",
    "            Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {\n")
sub(D, "import androidx.compose.ui.unit.dp\n",
    "import androidx.compose.ui.unit.dp\nimport androidx.compose.ui.Modifier\nimport androidx.compose.foundation.rememberScrollState\nimport androidx.compose.foundation.verticalScroll\n")
G = "app/build.gradle.kts"
C = '    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.7.3")\n'
sub(G, C, C + '    implementation("com.google.firebase:firebase-auth:23.1.0")\n'
    '    implementation("com.google.android.gms:play-services-auth:21.2.0")\n'
    '    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-play-services:1.7.3")\n')
os.makedirs("app/src/main/res/raw", exist_ok=True)
open("app/src/main/res/raw/keep_google.xml", "w", encoding="utf-8").write(
    '<resources xmlns:tools="http://schemas.android.com/tools" tools:keep="@string/default_web_client_id" />\n')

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
