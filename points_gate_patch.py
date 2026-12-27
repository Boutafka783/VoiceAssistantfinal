#!/usr/bin/env python3
"""ZV-POINTS-GATE V1: قبل كل مهمة ذكاء اصطناعي في الورشات وفي وضع الوكيل تظهر نافذة بعدد النقاط التقريبي
(من /api/estimate) مع "تشغيل / إلغاء". يُشغَّل بعد كل الـ patches وقبل البناء. آمن عند التكرار."""
import re
import sys
from pathlib import Path

PKG = Path("app/src/main/java/com/zevorix/assistant")
MARK = "ZV-POINTS-GATE"


def die(m):
    sys.exit("points_gate_patch: " + m)


GATE = r'''package com.zevorix.assistant.data

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.ContextWrapper
import android.os.Handler
import android.os.Looper
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

/** ZV-POINTS-GATE: asks the user, with the approximate price, before an AI task starts. */
object PointsGate {
    private const val DIALOG_TIMEOUT_MS = 45_000L
    private val TASK = Regex("~t(\\d+)m(\\d+)$")
    private val approved = ConcurrentHashMap.newKeySet<String>()   // one-shot request ids
    private val tasks = ConcurrentHashMap<String, Boolean>()       // agent run -> user's answer
    private val main = Handler(Looper.getMainLooper())
    @Volatile private var showing = false

    private val http: OkHttpClient by lazy {
        OkHttpClient.Builder().addInterceptor(com.zevorix.assistant.ServerFailoverInterceptor())
            .connectTimeout(6, TimeUnit.SECONDS).callTimeout(10, TimeUnit.SECONDS).build()
    }

    /**
     * true: the request may be sent now. false: a dialog is open (or the user refused this run);
     * [retry] is called after approval, [refuse] with a message otherwise.
     * route: "lab" (workshop server routes), "workshop" (lab routes that use paid models in premium mode),
     * "chat" (the app's normal chat client).
     */
    fun pass(context: Context?, id: String, prompt: String, route: String, arabic: Boolean,
             retry: () -> Unit, refuse: (String) -> Unit): Boolean {
        fun t(a: String, e: String) = if (arabic) a else e
        if (approved.remove(id)) return true
        val task = TASK.find(id)
        val run = task?.groupValues?.get(1)
        if (run != null) tasks[run]?.let { ok ->
            if (!ok) refuse(t("تم الإلغاء.", "Cancelled."))
            return ok
        }
        val rounds = task?.groupValues?.get(2)?.toIntOrNull() ?: 1
        val kind = if (task != null) "agent" else if (route == "chat") "chat" else "lab"
        synchronized(this) {
            if (showing) { refuse(t("هناك طلب قيد التنفيذ، انتظر قليلاً.", "A request is already running.")); return false }
            showing = true
        }
        thread {
            val est = estimate(prompt, kind, rounds, route)
            main.post {
                ask(context, message(est, arabic), arabic) { ok ->
                    showing = false
                    if (run != null) tasks[run] = ok
                    if (ok) {
                        if (run == null) approved.add(id)
                        retry()
                    } else refuse(t("تم الإلغاء.", "Cancelled."))
                }
            }
        }
        return false
    }

    /** Text for the app agent: the number of steps is not known in advance, so the price is per step. */
    suspend fun agentStepText(goal: String, arabic: Boolean): String =
        kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) {
            message(estimate(goal, "agent_step", 1, "agent"), arabic, perStep = true)
        }

    private fun message(est: JSONObject?, arabic: Boolean, perStep: Boolean = false): String {
        fun t(a: String, e: String) = if (arabic) a else e
        if (est == null) return t("تعذّر حساب التكلفة الآن. هل تريد المتابعة؟", "The cost could not be estimated. Continue?")
        if (est.optBoolean("free")) return t("هذه المهمة مجانية: 0 نقطة. هل تبدأ؟", "This task is free: 0 points. Start?")
        if (est.optBoolean("paidRequired")) return t("هذا النموذج مدفوع ويحتاج ترخيصاً بنقاط.", "This model is paid and needs a license with points.")
        if (!est.has("low")) return t("لا يتوفر تقدير لهذا النموذج. هل تريد المتابعة؟", "No estimate for this model. Continue?")
        val low = est.optDouble("low")
        val high = est.optDouble("high")
        val balance = est.optInt("balance")
        val range = if (low == high) "$low" else t("من $low إلى $high", "$low to $high")
        val out = StringBuilder(
            if (perStep) t("التكلفة التقريبية لكل خطوة: $range نقطة.\nعدد الخطوات غير معروف مسبقاً.",
                "Approximate cost per step: $range points.\nThe number of steps is not known in advance.")
            else t("التكلفة التقريبية: $range نقطة", "Approximate cost: $range points"))
        val rounds = est.optInt("rounds", 1)
        if (!perStep && rounds > 1) out.append(t(" (حتى $rounds جولات)", " (up to $rounds rounds)"))
        out.append("\n").append(t("رصيدك: $balance", "Your balance: $balance"))
        if (balance < est.optInt("minBalance", 1)) out.append("\n").append(t(
            "⚠ رصيدك أقل من الحد الأدنى لهذا النموذج (${est.optInt("minBalance")}).",
            "⚠ Your balance is below this model's minimum (${est.optInt("minBalance")})."))
        out.append("\n\n").append(t("الرقم تقريبي، ويُخصم حسب الاستهلاك الفعلي.", "An estimate; you are charged for actual usage."))
        return out.toString()
    }

    private fun ask(context: Context?, text: String, arabic: Boolean, done: (Boolean) -> Unit) {
        var c = context
        while (c != null && c !is Activity && c is ContextWrapper) c = c.baseContext
        val activity = c as? Activity
        if (activity == null || activity.isFinishing || activity.isDestroyed) { done(false); return }
        var answered = false
        fun answer(ok: Boolean) { if (!answered) { answered = true; done(ok) } }
        try {
            val dialog = AlertDialog.Builder(activity, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle(if (arabic) "🪙 النقاط التقريبية" else "🪙 Estimated points")
                .setMessage(text)
                .setPositiveButton(if (arabic) "تشغيل" else "Run") { _, _ -> answer(true) }
                .setNegativeButton(if (arabic) "إلغاء" else "Cancel") { _, _ -> answer(false) }
                .create()
            // Also covers Back, a tap outside and a destroyed window.
            dialog.setOnDismissListener { answer(false) }
            dialog.show()
            // The page stops waiting after a while: never approve (and pay for) a reply nobody will read.
            main.postDelayed({ if (!answered) { answer(false); runCatching { dialog.dismiss() } } }, DIALOG_TIMEOUT_MS)
        } catch (e: Exception) {
            answer(false)
        }
    }

    /** Same key, provider and model choice as the request that will follow. null = could not estimate. */
    private fun estimate(prompt: String, kind: String, rounds: Int, route: String): JSONObject? = try {
        val key = LicenseManager.getBackendKey().ifBlank {
            if (!PaymentConfigManager.isPaymentEnabled.value) "FREE_MODE" else "POINTS_MODE"
        }
        val selected = AiSettings.selectedProvider()
        val ordered = if (AiSettings.fallbackEnabled()) listOf(selected) + AiProvider.values().filter { it != selected } else listOf(selected)
        val names = ordered.map { it.name.lowercase() }
        var body = JSONObject()
            .put("licenseKey", key).put("deviceId", CreditsManager.currentDeviceId())
            .put("provider", names.first()).put("providers", JSONArray(names))
            .put("fallback", AiSettings.fallbackEnabled())
        if (route == "chat" || route == "agent") body.put("models", AiSettings.modelsJson())
        if (route == "workshop") body = PremiumMode.workshop(body)
        if (route == "chat") {
            body.put("messages", JSONArray().put(JSONObject().put("role", "user").put("content", prompt)))
            body = JSONObject(PremiumMode.routed(body))
            body.remove("messages")
            body.remove("systemPrompt")
        }
        body.put("chars", prompt.length).put("kind", kind).put("rounds", rounds)
        http.newCall(Request.Builder().url("${PremiumMode.server}/api/estimate")
            .post(body.toString().toRequestBody("application/json; charset=utf-8".toMediaType())).build())
            .execute().use { r -> if (r.isSuccessful) JSONObject(r.body?.string().orEmpty()) else null }
    } catch (e: Exception) {
        null
    }
}
'''

GATE_CALL = "com.zevorix.assistant.data.PointsGate.pass"

# file -> [(function header regex, gate lines)]
ARABIC_FALLBACK = 'java.util.Locale.getDefault().language != "en"'


def gate(ctx, rid, prompt, route, arabic, refuse, retry):
    return ("            // %s\n"
            "            if (!%s(%s, %s, %s, \"%s\", %s,\n"
            "                    { %s },\n"
            "                    { why -> %s })) return\n") % (MARK, GATE_CALL, ctx, rid, prompt, route, arabic, retry, refuse)


def insert(path, signature, lines):
    s = path.read_text(encoding="utf-8")
    pat = re.compile(r"^[ \t]*(?:@[\w.]+[ \t]+)?fun " + re.escape(signature) + r"[ \t]*\{[ \t]*\n", re.M)
    found = list(pat.finditer(s))
    if len(found) != 1:
        die("%s: expected one 'fun %s', found %d" % (path.name, signature, len(found)))
    end = found[0].end()
    if s[end:].lstrip().startswith("// " + MARK):
        return
    path.write_text(s[:end] + lines + s[end:], encoding="utf-8")
    print("   + gated %s: %s" % (path.name, signature.split("(")[0]))


def swap(path, old, new):
    s = path.read_text(encoding="utf-8")
    if new in s:
        return
    if s.count(old) != 1:
        die("%s: anchor found %d times: %s" % (path.name, s.count(old), old.strip()[:60]))
    path.write_text(s.replace(old, new), encoding="utf-8")


def expect_design():
    """Design requests of the architecture, flight and robot labs carry expectJson=true, so that the server
    does not charge for a reply that is not a readable design."""
    chat = PKG / "data" / "AiChatService.kt"
    swap(chat, "suspend fun ask(text: String, lang: AppLanguage): AiResult",
         "suspend fun ask(text: String, lang: AppLanguage, expectJson: Boolean = false): AiResult")
    swap(chat, "        callChat(text, lang, attachments = emptyList())\n    }\n\n    suspend fun askStream",
         "        callChat(text, lang, attachments = emptyList(), expectJson = expectJson)\n    }\n\n    suspend fun askStream")
    swap(chat, "        requestPrefix: String = \"\"\n    ): AiResult {\n",
         "        requestPrefix: String = \"\",\n        expectJson: Boolean = false\n    ): AiResult {\n")
    swap(chat, "        if (attachments.isNotEmpty()) {\n            body.put(\"attachments\"",
         "        if (expectJson) body.put(\"expectJson\", true)\n        if (attachments.isNotEmpty()) {\n            body.put(\"attachments\"")
    swap(chat, "        402 -> AiResult.Error(AiError.INSUFFICIENT_CREDITS, raw.take(160))\n",
         "        402 -> AiResult.Error(AiError.INSUFFICIENT_CREDITS, raw.take(160))\n"
         "        422 -> AiResult.Error(AiError.OTHER, \"لم ينتج الذكاء الاصطناعي تصميماً صالحاً، ولم تُخصم نقاط. / No usable design; you were not charged.\")\n")

    # "~t" = a round of a lab agent; the fixed ids are the design buttons
    for name, design_id in (("ArchitectureActivity.kt", "architecture_gen"), ("FlightSimActivity.kt", "flight_engineer")):
        swap(PKG / name, "aiService.ask(prompt, lang)",
             'aiService.ask(prompt, lang, expectJson = id == "%s" || "~t" in id)' % design_id)

    swap(PKG / "RobotStudioActivity.kt", '.put("cost", 1)\n',
         '.put("cost", 1)\n                        .put("expectJson", tutor == "robot_workshop_control" || "~t" in id)\n')

    server = PKG / "LabServerAi.kt"
    swap(server, "fun ask(lab: String, mode: String, payload: String, lang: String): Pair<Boolean, String> {",
         "fun ask(lab: String, mode: String, payload: String, lang: String, expectJson: Boolean = false): Pair<Boolean, String> {")
    swap(server, '.put("lang", if (ar) "ar" else "en")\n',
         '.put("lang", if (ar) "ar" else "en")\n                .put("expectJson", expectJson)\n')
    swap(PKG / "RobotStudioActivity.kt", "LabServerAi.ask(lab, mode, payload, lang)",
         'LabServerAi.ask(lab, mode, payload, lang, mode == "robot_workshop_control" || "~t" in requestId)')
    print("   + design requests marked (architecture, flight, robot)")


def js_reply(web, rid):
    return ('val js = "window.onAiResult(" + org.json.JSONObject.quote(%s) + ",false," + org.json.JSONObject.quote(why) + ")"\n'
            '                        runOnUiThread { %s?.evaluateJavascript(js, null) }') % (rid, web)


def main():
    if not PKG.is_dir():
        die("app sources not found (run setup.py and the other patches first)")
    (PKG / "data" / "PointsGate.kt").write_text(GATE, encoding="utf-8")

    p = PKG / "CircuitSimulatorActivity.kt"
    insert(p, "askAi(requestId: String, mode: String, payload: String)",
           gate("this@CircuitSimulatorActivity", "requestId", "payload", "workshop", "arabic",
                "deliver(requestId, false, why)", "askAi(requestId, mode, payload)"))

    p = PKG / "MechSimulatorActivity.kt"
    insert(p, "askAi(id: String, mode: String, payload: String)",
           gate("this@MechSimulatorActivity", "id", "payload", "workshop", ARABIC_FALLBACK,
                "deliver(id, false, why)", "askAi(id, mode, payload)"))

    # Buttons routed through the lab server (LabServerAi) in the mech and robot pages.
    for name, web in (("MechSimulatorActivity.kt", "web"), ("RobotStudioActivity.kt", "web")):
        p = PKG / name
        if "fun askLab(" in p.read_text(encoding="utf-8"):
            insert(p, "askLab(requestId: String, lab: String, mode: String, payload: String, lang: String)",
                   gate("this@" + name[:-3], "requestId", "payload", "lab", 'lang != "en"',
                        js_reply(web, "requestId"), "askLab(requestId, lab, mode, payload, lang)"))

    p = PKG / "RobotStudioActivity.kt"
    insert(p, "askAi(id: String, tutor: String, prompt: String)",
           gate("this@RobotStudioActivity", "id", "prompt", "lab", 'appLanguage != "en"',
                "reply(id, false, \"\")", "askAi(id, tutor, prompt)"))

    for name, signature, call, web in (
            ("ArchitectureActivity.kt", "askAi(id: String, type: String, prompt: String)", "askAi(id, type, prompt)", "webView"),
            ("FlightSimActivity.kt", "askAi(id: String, prompt: String)", "askAi(id, prompt)", "webView")):
        p = PKG / name
        refuse = ('webView.post { webView.evaluateJavascript("window.onAiResult(" + JSONObject.quote(id) + ",false," + '
                  'JSONObject.quote(why) + ")", null) }')
        insert(p, signature, gate("webView.context", "id", "prompt", "chat", ARABIC_FALLBACK, refuse, call))

    # App agent: the same question in its own confirmation dialog, before the first step.
    p = PKG / "viewmodel" / "MainViewModel.kt"
    s = p.read_text(encoding="utf-8")
    if MARK not in s:
        old = ("        try {\n"
               "            val answer = com.zevorix.assistant.data.AgentRunner.run(\n")
        if s.count(old) != 1:
            die("MainViewModel.kt: agent run anchor found %d times" % s.count(old))
        new = ("        try {\n"
               "            // " + MARK + " (skipped for phone control from outside the app: no screen to ask on)\n"
               "            if (!outside && !host.confirm(com.zevorix.assistant.data.PointsGate.agentStepText(text, lang != AppLanguage.ENGLISH))) {\n"
               "                reply(lang.tr(\"تم الإلغاء.\", \"Cancelled.\"), lang, speak = speak)\n"
               "                return\n"
               "            }\n"
               "            val answer = com.zevorix.assistant.data.AgentRunner.run(\n")
        p.write_text(s.replace(old, new), encoding="utf-8")
        print("   + gated MainViewModel.kt: runAgent")
    expect_design()
    print(">> Points estimate before every workshop / agent task")


if __name__ == "__main__":
    main()
