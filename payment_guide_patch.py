#!/usr/bin/env python3
"""NOWPayments: بطاقة إرشاد + مساعد دفع، وإزالة Google Play Billing.
شغّله آخر سكربت (بعد points_gate_patch.py). آمن لإعادة التشغيل."""
import re, sys
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
PKG = ROOT / "app/src/main/java/com/zevorix/assistant"


def die(msg):
    sys.exit("payment_guide_patch: " + msg)


def edit(path, fn):
    text = path.read_text(encoding="utf-8")
    path.write_text(fn(text), encoding="utf-8")


def drop_lines(path, pattern):
    edit(path, lambda t: "".join(l for l in t.splitlines(True) if not re.search(pattern, l)))


def insert_before(path, anchor, block, marker):
    def fn(t):
        if marker in t:
            return t
        if t.count(anchor) != 1:
            die(f"anchor not found in {path.name}: {anchor.strip()[:50]}")
        return t.replace(anchor, block + anchor)
    edit(path, fn)


# ---------- 1) إزالة Google Play Billing ----------
drop_lines(ROOT / "app/build.gradle.kts",
           r"billingclient|BILLING_(LIFETIME|MONTHLY)_SKU|// Google Play Billing")
drop_lines(PKG / "ui/MainScreen.kt",
           r"^import com\.zevorix\.assistant\.billing\.(BillingManager|BillingState|DebugPurchaseSimulator)\s*$")
for name in ("MainActivity.kt", "VoiceAssistantApp.kt"):
    drop_lines(PKG / name, r"BillingManager|// Google Play Billing")
for name in ("BillingManager.kt", "DebugPurchaseSimulator.kt"):
    (PKG / "billing" / name).unlink(missing_ok=True)

# ---------- 2) فحص الطلب يدوياً ----------
CHECK = r'''    /** فحص يدوي لآخر طلب (يستعمله مساعد الدفع). النتيجة تعود على الخيط الرئيسي. */
    fun checkLastOrder(context: Context, onResult: (String) -> Unit) {
        val app = context.applicationContext
        val orderId = LicenseManager.pendingNowPaymentsOrder()
        val deviceId = CreditsManager.currentDeviceId()
        if (orderId.isBlank()) {
            onResult("لا يوجد طلب دفع معلّق على هذا الجهاز. إن أُضيفت نقاطك فقد اكتمل الطلب.")
            return
        }
        Thread {
            val message = try {
                val body = JSONObject().put("deviceId", deviceId).put("orderId", orderId)
                    .toString().toRequestBody("application/json; charset=utf-8".toMediaType())
                val request = Request.Builder().url(SERVER_BASE + STATUS_PATH).post(body).build()
                http.newCall(request).execute().use { response ->
                    if (response.code == 429) "محاولات كثيرة، انتظر دقيقة ثم أعد الفحص."
                    else if (!response.isSuccessful) "تعذّر الفحص (رمز ${response.code}). رقم الطلب: $orderId"
                    else {
                        val json = JSONObject(response.body?.string().orEmpty())
                        when (json.optString("status")) {
                            "paid" -> if (LicenseManager.grantLifetime(json.optString("licenseKey"))) {
                                LicenseManager.clearPendingNowPaymentsOrder()
                                CreditsManager.refresh()
                                "تم تأكيد الدفع وشحن رصيدك."
                            } else "الدفع مؤكد لكن التفعيل فشل. أرسل للدعم رقم الطلب: $orderId"
                            "mismatch" -> "المبلغ لا يطابق الطلب. أرسل للدعم رقم الطلب: $orderId"
                            else -> "لم يتأكد الدفع بعد. إن كنت أرسلت المبلغ فانتظر تأكيد الشبكة ثم أعد الفحص. رقم الطلب: $orderId"
                        }
                    }
                }
            } catch (_: Exception) {
                "لا يوجد اتصال بالخادم. تحقق من الإنترنت وأعد المحاولة."
            }
            main.post { onResult(message) }
        }.start()
    }

'''
insert_before(PKG / "billing/NowPaymentsCheckout.kt",
              "    private fun createInvoice(", CHECK, "fun checkLastOrder(")

# ---------- 3) بطاقة الإرشاد + مساعد الدفع (بلا ذكاء اصطناعي: يعمل ولو كان الرصيد صفراً) ----------
(PKG / "ui/components/PaymentHelp.kt").write_text(r'''package com.zevorix.assistant.ui.components

import android.content.Intent
import android.net.Uri
import android.widget.Toast
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.zevorix.assistant.billing.NowPaymentsCheckout
import com.zevorix.assistant.data.LicenseManager

private val SUPPORT_EMAILS = arrayOf("tijara6@gmail.com", "rzeigi5@gmail.com")

private val STEPS = listOf(
    "اختر الباقة، فتُفتح صفحة NOWPayments في المتصفح.",
    "اختر العملة والشبكة. يجب أن تطابق الشبكةُ في محفظتك الشبكةَ الظاهرة في الصفحة.",
    "أرسل المبلغ المعروض كاملاً إلى العنوان المعروض قبل انتهاء مهلة الفاتورة.",
    "ارجع إلى التطبيق. تُضاف النقاط بعد تأكيد الشبكة."
)

private val ANSWERS = listOf(
    "ليس لدي عملات رقمية" to "تحتاج محفظة أو منصة تداول تشتري منها العملة ثم ترسلها. بعض العملات قد تُشترى بالبطاقة من صفحة الدفع إن ظهر الخيار وكان متاحاً في بلدك. تأكد أولاً أن ذلك مسموح في بلدك.",
    "دفعت ولم تصل النقاط" to "تأكيد الشبكة قد يتأخر. اضغط «تحقق من دفعتي». لا تدفع مرة ثانية قبل التأكد من الطلب الأول.",
    "أرسلت مبلغاً أقل" to "الدفع الناقص لا يُفعَّل تلقائياً. تواصل مع الدعم برقم الطلب ومعرّف المعاملة (TXID).",
    "أرسلت على شبكة خاطئة" to "قد لا يمكن استرجاع المبلغ. تواصل مع الدعم فوراً برقم الطلب و TXID.",
    "هل الدفع آمن؟" to "الدفع يتم في صفحة NOWPayments. لا أحد يحتاج كلمات الاسترداد أو المفتاح الخاص لمحفظتك، فلا تشاركها."
)

@Composable
fun PaymentHelpSection() {
    val context = LocalContext.current
    var showGuide by rememberSaveable { mutableStateOf(false) }
    var showAgent by rememberSaveable { mutableStateOf(false) }
    var answer by rememberSaveable { mutableStateOf("") }
    var checking by rememberSaveable { mutableStateOf(false) }

    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            TextButton(onClick = { showGuide = !showGuide }) { Text("كيف أدفع؟") }
            if (showGuide) STEPS.forEachIndexed { i, step -> Text("${i + 1}. $step") }

            TextButton(onClick = { showAgent = !showAgent }) { Text("مساعد الدفع") }
            if (showAgent) {
                ANSWERS.forEach { (question, reply) ->
                    OutlinedButton(onClick = { answer = reply }, modifier = Modifier.fillMaxWidth()) {
                        Text(question)
                    }
                }
                Button(
                    enabled = !checking,
                    modifier = Modifier.fillMaxWidth(),
                    onClick = {
                        checking = true
                        answer = "جارٍ الفحص…"
                        NowPaymentsCheckout.checkLastOrder(context) { answer = it; checking = false }
                    }
                ) { Text("تحقق من دفعتي") }
                if (answer.isNotEmpty()) Text(answer, style = MaterialTheme.typography.bodyMedium)

                OutlinedButton(
                    modifier = Modifier.fillMaxWidth(),
                    onClick = {
                        val order = LicenseManager.pendingNowPaymentsOrder().ifBlank { "غير معروف" }
                        val mail = Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:"))
                            .putExtra(Intent.EXTRA_EMAIL, SUPPORT_EMAILS)
                            .putExtra(Intent.EXTRA_SUBJECT, "Zevorix - مشكلة دفع")
                            .putExtra(Intent.EXTRA_TEXT, "رقم الطلب: $order\nمعرّف المعاملة (TXID): \nوصف المشكلة: ")
                        try {
                            context.startActivity(mail)
                        } catch (_: Exception) {
                            Toast.makeText(context, "لا يوجد تطبيق بريد. انسخ العنوان أدناه.", Toast.LENGTH_LONG).show()
                        }
                    }
                ) { Text("راسل الدعم") }
                SelectionContainer { Text(SUPPORT_EMAILS.joinToString("\n")) }
            }
        }
    }
}
''', encoding="utf-8")

insert_before(PKG / "ui/components/PaywallSheet.kt",
              "            NowPaymentsCheckout.packs.forEachIndexed",
              "            PaymentHelpSection()\n", "PaymentHelpSection()")

# ---------- 4) تحقق نهائي ----------
left = [str(p) for p in [ROOT / "app/build.gradle.kts", *PKG.rglob("*.kt")]
        if re.search(r"billingclient|BillingManager\.|BillingState|DebugPurchaseSimulator\.",
                     p.read_text(encoding="utf-8"))]
if left:
    die("Google Play references remain: " + ", ".join(left))
print(">> Payment guide + agent added; Google Play Billing removed.")
