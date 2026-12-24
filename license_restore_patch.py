"""LICENSE_RESTORE_V1: auto-restore after reinstall + Google account restore. Run after premium_mode_patch.py."""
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

import android.content.Context
import android.content.Intent
import android.os.Handler
import android.os.Looper
import com.google.android.gms.auth.api.signin.GoogleSignIn
import com.google.android.gms.auth.api.signin.GoogleSignInOptions
import com.google.android.gms.common.api.ApiException
import com.google.firebase.auth.FirebaseAuth
import com.google.firebase.auth.GoogleAuthProvider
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
                val user = FirebaseAuth.getInstance().currentUser
                if (savedKey().isEmpty()) {
                    apply(post("restore", JSONObject(), null))
                } else if (user != null) {
                    user.getIdToken(false).addOnSuccessListener { t ->
                        thread { runCatching { link(t.token.orEmpty()) } }
                    }
                }
            }
        }
    }

    /** null when google-services.json has no web OAuth client. */
    fun signInIntent(context: Context): Intent? {
        val id = context.resources.getIdentifier("default_web_client_id", "string", context.packageName)
        if (id == 0) return null
        val options = GoogleSignInOptions.Builder(GoogleSignInOptions.DEFAULT_SIGN_IN)
            .requestIdToken(context.getString(id)).requestEmail().build()
        return GoogleSignIn.getClient(context, options).signInIntent
    }

    fun finishSignIn(data: Intent?, done: (ar: String, en: String) -> Unit) {
        val main = Handler(Looper.getMainLooper())
        fun report(ar: String, en: String) { main.post { done(ar, en) } }
        fun failed() = report("تعذر تسجيل الدخول أو الاتصال. حاول مرة أخرى.", "Sign-in or connection failed. Try again.")
        runCatching {
            val google = GoogleSignIn.getSignedInAccountFromIntent(data).getResult(ApiException::class.java)
            FirebaseAuth.getInstance()
                .signInWithCredential(GoogleAuthProvider.getCredential(google.idToken, null))
                .addOnFailureListener { failed() }
                .addOnSuccessListener { result ->
                    result.user?.getIdToken(true)?.addOnFailureListener { failed() }?.addOnSuccessListener { t ->
                        thread {
                            runCatching {
                                val token = t.token.orEmpty()
                                if (savedKey().isNotEmpty()) link(token)
                                val (code, body) = post("account-restore", JSONObject(), token)
                                when {
                                    apply(code to body) -> report("تم ربط ترخيصك بحسابك ✅", "Your license is linked to your account ✅")
                                    code == 404 -> report("لا يوجد ترخيص مرتبط بهذا الحساب.", "No license on this account.")
                                    code == 429 -> report("نُقل الترخيص مؤخراً. حاول بعد 24 ساعة.", "Moved recently. Try again in 24 hours.")
                                    else -> failed()
                                }
                            }.onFailure { failed() }
                        }
                    }
                }
        }.onFailure { failed() }
    }

    private fun savedKey(): String = LicenseManager.getBackendKey()

    private fun link(token: String) {
        post("link", JSONObject().put("licenseKey", savedKey()), token)
    }

    private fun apply(response: Pair<Int, JSONObject>): Boolean =
        response.first == 200 && LicenseManager.grantLifetime(response.second.optString("licenseKey"))

    private fun post(path: String, body: JSONObject, token: String?): Pair<Int, JSONObject> {
        val server = URL(BuildConfig.VIDEO_SERVER_URL)
        body.put("deviceId", CreditsManager.currentDeviceId())
        val request = Request.Builder()
            .url(URL(server.protocol, server.host, server.port, "/api/license/$path"))
            .post(body.toString().toRequestBody("application/json".toMediaType()))
        if (token != null) request.header("Authorization", "Bearer $token")
        client.newCall(request.build()).execute().use {
            return it.code to runCatching { JSONObject(it.body?.string().orEmpty()) }.getOrDefault(JSONObject())
        }
    }
}
'''
open(f"{A}/data/LicenseRestore.kt", "w", encoding="utf-8").write(KOTLIN)

sub("app/build.gradle.kts",
    '    implementation("com.google.firebase:firebase-config-ktx:22.1.2")\n',
    '    implementation("com.google.firebase:firebase-config-ktx:22.1.2")\n'
    '    implementation("com.google.firebase:firebase-auth-ktx:23.1.0")\n'
    '    implementation("com.google.android.gms:play-services-auth:21.2.0")\n')

sub(f"{A}/VoiceAssistantApp.kt",
    "        CreditsManager.init(this)\n",
    "        CreditsManager.init(this)\n        com.zevorix.assistant.data.LicenseRestore.auto()\n")

D = f"{A}/ui/AccountDialog.kt"
sub(D, "    AlertDialog(\n        onDismissRequest = onDismiss,\n",
    '''    val context = androidx.compose.ui.platform.LocalContext.current
    var restoreMessage by remember { mutableStateOf("") }
    val signIn = androidx.activity.compose.rememberLauncherForActivityResult(
        androidx.activity.result.contract.ActivityResultContracts.StartActivityForResult()
    ) { result ->
        com.zevorix.assistant.data.LicenseRestore.finishSignIn(result.data) { ar, en -> restoreMessage = tr(ar, en) }
    }

    AlertDialog(
        onDismissRequest = onDismiss,
''')
sub(D, '                AccountInfoRow(tr("الترخيص", "License"), license)\n',
    '''                AccountInfoRow(tr("الترخيص", "License"), license)
                TextButton(onClick = {
                    val intent = com.zevorix.assistant.data.LicenseRestore.signInIntent(context)
                    if (intent == null) restoreMessage = tr("تسجيل الدخول غير مُعدّ في هذا الإصدار.", "Sign-in is not configured in this build.")
                    else signIn.launch(intent)
                }) { Text(tr("ربط / استعادة الترخيص بحساب Google", "Link / restore license with Google")) }
                if (restoreMessage.isNotEmpty()) Text(restoreMessage)
''')
print(">> LICENSE_RESTORE_V1 applied")
