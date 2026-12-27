#!/usr/bin/env python3
"""Adds ServerFailoverInterceptor (Enzonic <-> Render) to every OkHttpClient that lacks it.
Runs LAST, just before Gradle. The interceptor only touches our own hosts, so other APIs pass through unchanged."""
import pathlib
import re
import sys

ROOT = pathlib.Path("app/src/main")
NAME = "ServerFailoverInterceptor"
ADD = ".addInterceptor(com.zevorix.assistant.ServerFailoverInterceptor())"

if not list(ROOT.rglob(NAME + ".kt")):
    sys.exit("❌ ServerFailoverInterceptor.kt not found (run setup.py first)")

builder = re.compile(r"\bOkHttpClient\s*\.\s*Builder\(\)(?!\s*\.addInterceptor\([\w.]*" + NAME + ")")
plain = re.compile(r"\bOkHttpClient\(\)")
total = 0
for f in ROOT.rglob("*.kt"):
    if f.name == NAME + ".kt":
        continue
    src = f.read_text(encoding="utf-8")
    out, a = builder.subn("OkHttpClient.Builder()" + ADD, src)
    out, b = plain.subn("OkHttpClient.Builder()" + ADD + ".build()", out)
    if a + b:
        f.write_text(out, encoding="utf-8")
        total += a + b
        print(f"  + {f.relative_to(ROOT)}: {a + b}")
print(f"✅ failover added to {total} OkHttp client(s)")

# HttpURLConnection calls cannot use an OkHttp interceptor: pick a healthy server before connecting.
# (All these calls already run on background threads.)
pick = next(ROOT.rglob(NAME + ".kt")).parent / "ServerPick.kt"
pick.write_text('''package com.zevorix.assistant

object ServerPick {
    private val SERVERS = listOf(
        "https://voiceassistantfinal.enzonic.dev",
        "https://voiceassistantfinal-1.onrender.com"
    )

    /** Enzonic if it answers /health, otherwise Render. A custom server is returned unchanged. */
    fun base(configured: String): String {
        val wanted = configured.trim().trimEnd('/')
        if (wanted !in SERVERS) return wanted
        return SERVERS.firstOrNull { healthy(it) } ?: wanted
    }

    private fun healthy(server: String): Boolean = try {
        val c = java.net.URL("$server/health").openConnection() as java.net.HttpURLConnection
        c.connectTimeout = 4000
        c.readTimeout = 4000
        val ok = c.responseCode == 200
        c.disconnect()
        ok
    } catch (e: Exception) {
        false
    }
}
''', encoding="utf-8")

WRAP = {
    "InstallTracker.kt": [('URL(base + "/api/track")', 'URL(com.zevorix.assistant.ServerPick.base(base) + "/api/track")')],
    "PaymentConfigManager.kt": [('java.net.URL(serverBase() + ', 'java.net.URL(com.zevorix.assistant.ServerPick.base(serverBase()) + ')],
    "AdminStatsActivity.kt": [("URL(base.trim().trimEnd('/') + ", "URL(com.zevorix.assistant.ServerPick.base(base) + "),
                              ("URL(root + path)", "URL(com.zevorix.assistant.ServerPick.base(root) + path)")],
}
for name, pairs in WRAP.items():
    for f in ROOT.rglob(name):
        src = f.read_text(encoding="utf-8")
        for old, new in pairs:
            if new in src:
                continue
            if old not in src:
                sys.exit(f"❌ server failover: anchor not found in {name}: {old}")
            src = src.replace(old, new)
        f.write_text(src, encoding="utf-8")
print("✅ failover added to HttpURLConnection calls")

# IDEMPOTENCY: every POST carries one X-Request-Id, kept by the failover retry, so a request is charged once.
def edit(name, pairs):
    files = [f for f in ROOT.rglob(name)]
    if not files:
        sys.exit(f"❌ request id: {name} not found")
    for f in files:
        src = f.read_text(encoding="utf-8")
        if "X-Request-Id" in src:
            continue
        for old, new, count in pairs:
            if src.count(old) != count:
                sys.exit(f"❌ request id: {name}: expected {count} x {old!r}, found {src.count(old)}")
            src = src.replace(old, new)
        f.write_text(src, encoding="utf-8")

edit(NAME + ".kt", [(
    "val req = chain.request()",
    'val req = chain.request().let { r ->\n'
    '            if (r.method == "POST" && HOSTS.any { it == r.url.host.lowercase() } && r.header("X-Request-Id") == null)\n'
    '                r.newBuilder().header("X-Request-Id", java.util.UUID.randomUUID().toString()).build()\n'
    '            else r\n'
    '        }', 1)])

edit("McuCompileClient.kt", [
    ("body: String?, readMs: Int): Pair<Int, String> {", "body: String?, readMs: Int, requestId: String? = null): Pair<Int, String> {", 1),
    ('setRequestProperty("Accept", "application/json")', 'setRequestProperty("Accept", "application/json")\n                if (requestId != null) setRequestProperty("X-Request-Id", requestId)', 1),
    ("val cands = ServerFailover.order(base)", "val cands = ServerFailover.order(base)\n        val requestId = java.util.UUID.randomUUID().toString()", 1),
    ('cand + "/api/esp32/compile", body, START_READ_MS)', 'cand + "/api/esp32/compile", body, START_READ_MS, requestId)', 1),
])

mcu = next(ROOT.rglob("McuAiClient.kt"))
src = mcu.read_text(encoding="utf-8")
if "X-Request-Id" not in src:
    head, sep, tail = src.partition("private fun postOnce(")
    call = "prompt, code, log, lang, withSelection)"
    if not sep or head.count(call) != 1 or head.count("val cands = ServerFailover.order(baseUrl)") != 1 \
            or tail.count("withSelection: Boolean") != 1 or tail.count('requestMethod = "POST"') != 1:
        sys.exit("❌ request id: McuAiClient.kt anchors changed")
    head = head.replace(call, "prompt, code, log, lang, withSelection, requestId)")
    head = head.replace("val cands = ServerFailover.order(baseUrl)", "val cands = ServerFailover.order(baseUrl)\n        val requestId = java.util.UUID.randomUUID().toString()")
    tail = tail.replace("withSelection: Boolean", "withSelection: Boolean,\n        requestId: String", 1)
    tail = tail.replace('requestMethod = "POST"', 'requestMethod = "POST"\n                setRequestProperty("X-Request-Id", requestId)')
    mcu.write_text(head + sep + tail, encoding="utf-8")
print("✅ request id added (no double charge on failover)")
