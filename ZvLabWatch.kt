package com.zevorix.assistant.service

import android.content.Context
import com.zevorix.assistant.data.AgentRunner
import com.zevorix.assistant.data.LabStateRegistry
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONTokener
import java.util.Locale

/** ZV-LAB-REPORT V1: speaks a workshop agent's progress and final report. Only reads the page. */
object ZvLabWatch {
    private val LABS = setOf("circuit", "mech", "arch", "flight", "robot")
    private const val STEP_MS = 4_000L
    private const val PROGRESS_MS = 45_000L
    private const val MAX_MS = 20 * 60_000L
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val jobs = HashMap<String, Job>()

    /** '' while the agent works, then its report. The arch agent panel works like the mech one. */
    fun pollScript(lab: String): String = ZvAgentJs.poll(if (lab == "arch") "mech" else lab, false)

    /** The line the agent shows while it works, or null. */
    suspend fun statusLine(lab: String): String? = text(LabStateRegistry.eval(lab, AgentRunner.labs,
        "(function(){var e=document.getElementById('status')||document.getElementById('zvAgentLog');" +
            "return e?e.textContent.slice(-300):''})()"))?.trim()?.takeIf { it.isNotEmpty() }

    private fun text(raw: String?): String? =
        try { JSONTokener(raw ?: "null").nextValue() as? String } catch (_: Exception) { null }

    /** [finalToo] = false when the caller already announces the result: then only progress is spoken. */
    fun watch(context: Context, lab: String, finalToo: Boolean = true) {
        if (lab !in LABS) return
        val app = context.applicationContext
        val en = Locale.getDefault().language == "en"
        fun t(ar: String, english: String) = if (en) english else ar
        scope.launch {
            jobs.remove(lab)?.cancel()
            jobs[lab] = coroutineContext[Job]!!
            AgentTaskService.hold(app) // keeps the process alive while the agent works
            try {
                var waited = 0L
                var spokenAt = 0L
                var spoken = ""
                var seenRunning = false
                var misses = 0
                while (waited < MAX_MS) {
                    delay(STEP_MS)
                    waited += STEP_MS
                    val report = text(LabStateRegistry.eval(lab, AgentRunner.labs, pollScript(lab)))
                    if (report == null) {
                        if (++misses < 5) continue
                        if (finalToo) ZvApproval.announce(app, t("لم أعد أستطيع متابعة الورشة، افتحها لترى النتيجة.",
                            "I can no longer follow the workshop. Open it to see the result."))
                        return@launch
                    }
                    misses = 0
                    if (report.isEmpty()) {
                        seenRunning = true
                        val line = statusLine(lab) ?: continue
                        // Never talk over an approval question.
                        if (line != spoken && waited - spokenAt >= PROGRESS_MS && !ZvApproval.muteMic) {
                            spoken = line
                            spokenAt = waited
                            ZvApproval.announce(app, t("الوكيل ما زال يعمل: ", "The agent is still working: ") + line)
                        }
                        continue
                    }
                    // Not seen running yet: give a slow page time to start before trusting the text.
                    if (!seenRunning && waited < (if (finalToo) 24_000L else 60_000L)) continue
                    if (finalToo) ZvApproval.announce(app, if (report.isBlank())
                        t("انتهى الوكيل، راجع الورشة.", "The agent finished; check the workshop.")
                    else t("تقرير الوكيل: ", "Agent report: ") + report.trim().takeLast(600))
                    return@launch
                }
                if (finalToo) ZvApproval.announce(app,
                    t("الوكيل لم ينته بعد، راجع الورشة.", "The agent is still working; check the workshop."))
            } finally {
                AgentTaskService.release()
            }
        }
    }
}
