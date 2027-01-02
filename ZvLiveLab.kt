package com.zevorix.assistant.service

import com.zevorix.assistant.data.AgentRunner
import com.zevorix.assistant.data.LabStateRegistry
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import org.json.JSONObject
import org.json.JSONTokener

/** ZV-LIVE-LABS V1: answers the live voice tool read_lab. Read-only. */
object ZvLiveLab {
    private val LABS = setOf("circuit", "mech", "arch", "flight", "robot")
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    fun handle(msg: JSONObject, reply: (String) -> Unit): Boolean {
        if (msg.optString("name") != "read_lab") return false
        val lab = msg.optJSONObject("args")?.optString("lab").orEmpty()
        scope.launch {
            val result = try {
                withTimeoutOrNull(9_000L) { read(lab) } ?: "The workshop did not answer in time."
            } catch (e: Exception) {
                "The workshop could not be read."
            }
            reply(JSONObject().put("type", "tool_response").put("id", msg.optString("id")).put("name", "read_lab")
                .put("result", result).toString())
        }
        return true
    }

    private suspend fun read(lab: String): String {
        if (lab !in LABS) return "Unknown workshop."
        val out = JSONObject(LabStateRegistry.read(lab, AgentRunner.labs))
        if (!out.optBoolean("ok")) return "The workshop is not open or not ready. Ask the user to open it."
        // Same script the voice commands use: empty while the agent works, otherwise its last report.
        val raw = LabStateRegistry.eval(lab, AgentRunner.labs, ZvAgentJs.poll(lab, false))
        val report = try { JSONTokener(raw ?: "null").nextValue() as? String } catch (_: Exception) { null }
        if (report != null) {
            out.put("agent_running", report.isEmpty())
            if (report.isNotBlank()) out.put("agent_last_report", report.takeLast(600))
        }
        if (report == "") {
            val line = LabStateRegistry.eval(lab, AgentRunner.labs,
                "(function(){var e=document.getElementById('status')||document.getElementById('zvAgentLog');" +
                    "return e?e.textContent.slice(-300):''})()")
            val now = try { JSONTokener(line ?: "null").nextValue() as? String } catch (_: Exception) { null }
            if (!now.isNullOrBlank()) out.put("agent_now", now)
        }
        return out.toString()
    }
}
