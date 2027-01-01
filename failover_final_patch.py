#!/usr/bin/env python3
"""Final failover pass (Enzonic <-> Render). Runs after EVERY other patch.
1) OkHttp clients added by later patches get ServerFailoverInterceptor (WebSockets included).
2) Every Kotlin openConnection() goes through ServerPick.open(); other hosts pass through unchanged.
3) Both paths share the last server that worked. Safe to run twice."""
import pathlib
import re
import sys

ROOT = pathlib.Path("app/src/main")
NAME = "ServerFailoverInterceptor"
ADD = ".addInterceptor(com.zevorix.assistant." + NAME + "())"

found = list(ROOT.rglob(NAME + ".kt"))
if len(found) != 1:
    sys.exit("❌ failover-final: expected one %s.kt, found %d" % (NAME, len(found)))
interceptor = found[0]
pick = interceptor.parent / "ServerPick.kt"

pick.write_text('''package com.zevorix.assistant

import android.os.Looper
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLConnection

object ServerPick {
    private val HOSTS = listOf("voiceassistantfinal.enzonic.dev", "voiceassistantfinal-1.onrender.com")

    /** Last server that worked; shared with ServerFailoverInterceptor. */
    @Volatile var good: String = HOSTS[0]
    @Volatile private var checkedAt = 0L
    @Volatile private var checkedHost = ""

    fun open(url: URL): URLConnection {
        if (url.host.lowercase() !in HOSTS) return url.openConnection()
        return URL(url.protocol, choose(), url.port, url.file).openConnection()
    }

    fun base(configured: String): String {
        val wanted = configured.trim().trimEnd('/')
        if (HOSTS.none { wanted == "https://$it" }) return wanted
        return "https://" + choose()
    }

    private fun choose(): String {
        val current = good.takeIf { it in HOSTS } ?: HOSTS[0]
        // No network probe on the main thread.
        if (Looper.myLooper() == Looper.getMainLooper()) return current
        val now = System.currentTimeMillis()
        if (current == checkedHost && now - checkedAt < 15_000) return current
        val chosen = (listOf(current) + HOSTS.filter { it != current }).firstOrNull { healthy(it) }
            ?: return current
        good = chosen
        checkedHost = chosen
        checkedAt = now
        return chosen
    }

    private fun healthy(host: String): Boolean = try {
        val c = URL("https://$host/health").openConnection() as HttpURLConnection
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

src = interceptor.read_text(encoding="utf-8")
OLD = "@Volatile private var current = 0"
NEW = ('private var current: Int\n'
       '            get() = HOSTS.indexOf(ServerPick.good).coerceAtLeast(0)\n'
       '            set(v) { ServerPick.good = HOSTS[v] }')
if NEW not in src:
    if src.count(OLD) != 1:
        sys.exit("❌ failover-final: interceptor anchor changed")
    interceptor.write_text(src.replace(OLD, NEW), encoding="utf-8")

builder = re.compile(r"\bOkHttpClient\s*\.\s*Builder\(\)(?!\s*\.addInterceptor\([\w.]*" + NAME + ")")
plain = re.compile(r"\bOkHttpClient\(\)")
conn = re.compile(r"(\??)\.openConnection\(\)")
clients = conns = 0
for f in ROOT.rglob("*.kt"):
    if f.name in (NAME + ".kt", "ServerPick.kt"):
        continue
    src = f.read_text(encoding="utf-8")
    out, a = builder.subn("OkHttpClient.Builder()" + ADD, src)
    out, b = plain.subn("OkHttpClient.Builder()" + ADD + ".build()", out)
    c = 0
    # Code Studio clients loop over the servers themselves: rewriting the host would undo their retry.
    if "ServerFailover.order(" not in out and ("java.net." in out or "HttpURLConnection" in out):
        out, c = conn.subn(r"\1.let { com.zevorix.assistant.ServerPick.open(it) }", out)
    if a + b + c:
        f.write_text(out, encoding="utf-8")
        clients += a + b
        conns += c
        print("  + %s: okhttp=%d urlconnection=%d" % (f.relative_to(ROOT), a + b, c))
print("✅ failover-final: %d OkHttp client(s), %d connection(s)" % (clients, conns))
