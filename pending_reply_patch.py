#!/usr/bin/env python3
"""ZV-PENDING-REPLY: استرجاع رد الورشة بعد الخروج + تنبيه قبل المغادرة. يُشغَّل بعد points_gate_patch.py."""
import re, sys
from pathlib import Path

PKG = Path("app/src/main/java/com/zevorix/assistant")
MARK = "ZV-PENDING-REPLY"

KT = r'''package com.zevorix.assistant.data

import android.app.Activity
import android.app.AlertDialog
import android.app.Application
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response
import okio.Buffer
import org.json.JSONObject
import java.lang.ref.WeakReference
import java.util.UUID
import java.util.WeakHashMap
import java.util.concurrent.ConcurrentHashMap
import kotlin.concurrent.thread

/** ZV-PENDING-REPLY */
object PendingReplies {
    private val LABS = setOf("CircuitSimulatorActivity", "MechSimulatorActivity",
        "ArchitectureActivity", "FlightSimActivity", "RobotStudioActivity")
    private val PATHS = setOf("/api/ai/circuit", "/api/ai/lab", "/api/ai/chat")
    private val inflight = ConcurrentHashMap<String, String>()   // request id -> lab
    private val hooked = WeakHashMap<Activity, Boolean>()
    @Volatile private var front = WeakReference<Activity>(null)
    private var app: Application? = null
    private val showing = HashSet<String>()
    private val http by lazy {
        OkHttpClient.Builder().addInterceptor(com.zevorix.assistant.ServerFailoverInterceptor()).build()
    }

    private fun store() = app!!.getSharedPreferences("zv_pending", Context.MODE_PRIVATE)
    private fun ar() = java.util.Locale.getDefault().language != "en"
    private fun t(a: String, e: String) = if (ar()) a else e

    fun install(a: Application) {
        app = a
        a.registerActivityLifecycleCallbacks(object : Application.ActivityLifecycleCallbacks {
            override fun onActivityResumed(x: Activity) {
                front = WeakReference(x)
                val lab = x.javaClass.simpleName
                if (lab !in LABS) return
                hookBack(x)
                check(x, lab)
            }
            override fun onActivityPaused(x: Activity) {}
            override fun onActivityCreated(x: Activity, s: Bundle?) {}
            override fun onActivityStarted(x: Activity) {}
            override fun onActivityStopped(x: Activity) {}
            override fun onActivitySaveInstanceState(x: Activity, s: Bundle) {}
            override fun onActivityDestroyed(x: Activity) {}
        })
    }

    /** Saves the request id BEFORE the request leaves; forgets it once the reply reaches a live page. */
    fun track(chain: Interceptor.Chain, send: (Interceptor.Chain) -> Response): Response {
        val original = chain.request()
        val screen = front.get()
        val lab = screen?.javaClass?.simpleName
        val path = original.url.encodedPath
        if (app == null || screen == null || lab !in LABS || original.method != "POST" || path !in PATHS) return send(chain)
        val rid = original.header("X-Request-Id") ?: UUID.randomUUID().toString()
        val device = try {
            val b = Buffer()
            original.body?.writeTo(b)
            JSONObject(b.readUtf8()).optString("deviceId")
        } catch (e: Exception) { "" }
        if (device.isEmpty()) return send(chain)
        val request = original.newBuilder().header("X-Request-Id", rid).build()
        store().edit().putString(rid, JSONObject().put("lab", lab).put("path", path).put("device", device)
            .put("url", request.url.newBuilder().encodedPath("/api/result").query(null).build().toString())
            .put("at", System.currentTimeMillis()).toString()).commit()
        inflight[rid] = lab!!
        try {
            val response = send(object : Interceptor.Chain by chain { override fun request() = request })
            response.peekBody(12L * 1024 * 1024)   // fails here (record kept) if the body cannot be read
            val alive = !screen.isFinishing && !screen.isDestroyed
            // 409 = still running, 502..524 = the server may still finish it
            if (alive && response.code != 409 && response.code < 502) store().edit().remove(rid).apply()
            return response
        } finally {
            inflight.remove(rid)
        }
    }

    /** Runs [leave] at once, or after a warning when a task of this lab is still running. */
    fun exit(x: Activity, leave: () -> Unit) {
        if (!inflight.containsValue(x.javaClass.simpleName)) return leave()
        AlertDialog.Builder(x)
            .setTitle(t("المهمة قيد التنفيذ", "Task still running"))
            .setMessage(t("قد تُخصم نقاطها. إن خرجت، افتح الورشة خلال ساعة لاسترجاع الرد.",
                "Points may be charged. If you leave, reopen this lab within an hour to get the reply."))
            .setPositiveButton(t("خروج", "Leave")) { _, _ -> leave() }
            .setNegativeButton(t("البقاء", "Stay"), null)
            .show()
    }

    private fun hookBack(x: Activity) {
        val a = x as? ComponentActivity ?: return
        if (hooked.put(x, true) != null) return
        // Added after the lab's own callback, so it runs first.
        a.onBackPressedDispatcher.addCallback(a, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                val self = this
                exit(a) {
                    self.isEnabled = false
                    a.onBackPressedDispatcher.onBackPressed()
                    self.isEnabled = true
                }
            }
        })
    }

    private fun check(x: Activity, lab: String) {
        for ((rid, raw) in store().all) {
            val o = try { JSONObject(raw as String) } catch (e: Exception) { continue }
            if (o.optString("lab") != lab || inflight.containsKey(rid) || rid in showing) continue
            if (System.currentTimeMillis() - o.optLong("at") > 60 * 60_000) { store().edit().remove(rid).apply(); continue }
            showing.add(rid)
            thread {
                val res = try {
                    val body = JSONObject().put("requestId", rid).put("path", o.getString("path")).put("deviceId", o.getString("device"))
                    http.newCall(Request.Builder().url(o.getString("url"))
                        .post(body.toString().toRequestBody("application/json".toMediaType())).build())
                        .execute().use { r -> if (r.isSuccessful) JSONObject(r.body!!.string()) else null }
                } catch (e: Exception) { null }
                x.runOnUiThread { show(x, rid, res) }
            }
        }
    }

    private fun show(x: Activity, rid: String, res: JSONObject?) {
        showing.remove(rid)
        if (res == null || x.isFinishing || x.isDestroyed) return
        when (res.optString("state")) {
            "pending" -> Toast.makeText(x, t("مهمتك السابقة ما زالت تعمل، أعد فتح الورشة بعد قليل.",
                "Your last task is still running, reopen the lab shortly."), Toast.LENGTH_LONG).show()
            "done" -> {
                val text = res.optString("text")
                showing.add(rid)
                AlertDialog.Builder(x)
                    .setTitle(t("رد مهمتك السابقة جاهز", "Your last reply is ready"))
                    .setMessage(text)
                    .setCancelable(false)
                    .setPositiveButton(t("نسخ", "Copy")) { _, _ ->
                        (x.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager)
                            .setPrimaryClip(ClipData.newPlainText("Zevorix", text))
                        store().edit().remove(rid).apply(); showing.remove(rid)
                    }
                    .setNegativeButton(t("حذف", "Discard")) { _, _ -> store().edit().remove(rid).apply(); showing.remove(rid) }
                    .setNeutralButton(t("لاحقاً", "Later")) { _, _ -> showing.remove(rid) }
                    .show()
            }
            else -> {
                store().edit().remove(rid).apply()
                Toast.makeText(x, t("لا يوجد رد محفوظ لمهمتك السابقة، تحقق من رصيدك قبل الإعادة.",
                    "No saved reply for your last task. Check your balance before retrying."), Toast.LENGTH_LONG).show()
            }
        }
    }
}
'''

def die(m): sys.exit("pending_reply_patch: " + m)

def main():
    inter = [p for p in PKG.rglob("*.kt") if "class ServerFailoverInterceptor" in p.read_text(encoding="utf-8")]
    apps = list(PKG.rglob("VoiceAssistantApp.kt"))
    if len(inter) != 1 or len(apps) != 1: die("run setup.py and the failover patches first")
    s = inter[0].read_text(encoding="utf-8")
    a = apps[0].read_text(encoding="utf-8")
    head = "override fun intercept(chain: Interceptor.Chain): Response {"
    anchor = "        WakeWordService.trackForeground(this)\n"
    if MARK not in s:
        if s.count(head) != 1: die("interceptor anchor changed")
        s = s.replace(head, "// " + MARK + "\n    override fun intercept(chain: Interceptor.Chain): Response =\n"
                      "        com.zevorix.assistant.data.PendingReplies.track(chain) { route(it) }\n\n"
                      "    private fun route(chain: Interceptor.Chain): Response {")
    if MARK not in a:
        if a.count(anchor) != 1: die("application anchor changed")
        a = a.replace(anchor, anchor + "        // " + MARK + "\n        com.zevorix.assistant.data.PendingReplies.install(this)\n")
    (PKG / "data" / "PendingReplies.kt").write_text(KT, encoding="utf-8")
    inter[0].write_text(s, encoding="utf-8")
    apps[0].write_text(a, encoding="utf-8")
    # the page's own close button also warns
    for name in ("CircuitSimulator", "MechSimulator", "ArchitectureActivity", "FlightSim", "RobotStudio"):
        p = PKG / (name.replace("Activity", "") + "Activity.kt")
        if not p.is_file(): continue
        k = p.read_text(encoding="utf-8")
        k, n = re.subn(r"(fun close\(\) \{ )runOnUiThread \{ finish\(\) \}",
                       r"\1runOnUiThread { com.zevorix.assistant.data.PendingReplies.exit(this@%s) { finish() } }" % p.stem, k)
        p.write_text(k, encoding="utf-8")
        print("   %s close button: %s" % (p.stem, "warns" if n else "unchanged"))
    print(">> Pending replies + exit warning")

if __name__ == "__main__":
    main()
