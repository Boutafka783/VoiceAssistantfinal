package com.zevorix.vpn

import android.content.Context
import java.io.File

object TunBridge {
    init { System.loadLibrary("hev-socks5-tunnel") }

    // أسماء دوال JNI مرتبطة باسم الحزمة/الكلاس الذي بُنيت به المكتبة.
    // إن استخدمت .so جاهزة (مثل v2rayNG) فيجب أن يطابق الكلاس اسمها الأصلي.
    private external fun TProxyStartService(configPath: String, fd: Int)
    private external fun TProxyStopService()

    fun start(ctx: Context, tunFd: Int) {
        val cfg = File(ctx.filesDir, "hev.yml")
        cfg.writeText(
            """
            tunnel:
              mtu: 1500
              ipv4: 10.10.14.1
            socks5:
              port: ${ConfigParser.SOCKS_PORT}
              address: 127.0.0.1
              udp: 'udp'
            misc:
              task-stack-size: 20480
              tcp-buffer-size: 65536
              log-level: warn
            """.trimIndent()
        )
        TProxyStartService(cfg.absolutePath, tunFd)
    }

    fun stop() = runCatching { TProxyStopService() }
}
