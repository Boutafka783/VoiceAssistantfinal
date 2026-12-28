package com.zevorix.assistant

import android.app.Activity
import android.view.View
import android.view.ViewGroup
import android.webkit.WebView
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import java.net.ServerSocket
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import kotlin.concurrent.thread

/** Real lab activities, real WebView, real local server that counts what reaches it. */
@RunWith(AndroidJUnit4::class)
class ZvBridgeTest {
    private val hits = AtomicInteger()
    private val server = ServerSocket(0).also { s ->
        thread(isDaemon = true) {
            while (true) s.accept().use {
                hits.incrementAndGet()
                it.getInputStream().read(ByteArray(2048))
                it.getOutputStream().write("HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok".toByteArray())
            }
        }
    }
    private val url get() = "http://127.0.0.1:${server.localPort}/x"

    private fun find(v: View): WebView? =
        v as? WebView ?: (v as? ViewGroup)?.let { g -> (0 until g.childCount).firstNotNullOfOrNull { find(g.getChildAt(it)) } }

    private fun js(s: ActivityScenario<out Activity>, code: String): String {
        var out = ""
        val done = CountDownLatch(1)
        s.onActivity { a -> find(a.window.decorView)!!.evaluateJavascript(code) { out = it; done.countDown() } }
        assertTrue("JavaScript timed out", done.await(10, TimeUnit.SECONDS))
        return out
    }

    private fun attacks() = listOf(
        "var f=document.createElement('iframe');f.src='$url';document.body.appendChild(f)",
        "new Image().src='$url'",
        "fetch('$url',{mode:'no-cors'})",
        "var m=document.createElement('form');m.method='POST';m.action='$url';document.body.appendChild(m);m.submit()",
        "window.open('$url')",
        "location.href='$url'",
        "location.href='data:text/html,x'"
    )

    private fun check(c: Class<out Activity>, csp: Boolean = true) {
        ActivityScenario.launch(c).use { s ->
            Thread.sleep(5000)
            assertEquals("bridge missing", "\"object\"", js(s, "typeof ZvWeb"))
            val page = js(s, "location.href")
            val ws = "new WebSocket('ws://127.0.0.1:${server.localPort}/x')"
            for (a in attacks() + if (csp) listOf(ws) else emptyList()) { js(s, a); Thread.sleep(1500) }
            assertEquals("external content was requested", 0, hits.get())
            assertEquals("left the app page", page, js(s, "location.href"))
        }
    }

    @Test fun serverControl() {
        // Proves an unguarded WebView can reach the server, so zero hits above means something.
        ActivityScenario.launch(MechSimulatorActivity::class.java).use { s ->
            s.onActivity { a -> WebView(a).loadUrl(url) }
            Thread.sleep(4000)
            assertTrue("control request never arrived", hits.get() > 0)
        }
    }

    @Test fun mechanical() = check(MechSimulatorActivity::class.java)
    @Test fun architecture() = check(ArchitectureActivity::class.java)
    @Test fun flight() = check(FlightSimActivity::class.java)
    @Test fun circuit() = check(CircuitSimulatorActivity::class.java, csp = false)
    @Test fun robot() = check(RobotStudioActivity::class.java)
}
