package com.zevorix.vpn

import android.content.Context
import libv2ray.CoreCallbackHandler
import libv2ray.Libv2ray
import libv2ray.CoreController as NativeCore

/**
 * تنبيه: أسماء واجهات libv2ray.aar (initCoreEnv, newCoreController, startLoop،
 * وتوقيع CoreCallbackHandler) تتغير بين الإصدارات. طابقها مع الـ AAR الذي تستخدمه
 * (راجع V2RayServiceManager في v2rayNG).
 */
class XrayCoreController(
    private val ctx: Context,
    private val onDied: () -> Unit
) : CoreController {

    @Volatile private var native: NativeCore? = null
    @Volatile private var stopping = false

    private val handler = object : CoreCallbackHandler {
        override fun startup(): Long = 0
        override fun shutdown(): Long {
            if (!stopping) onDied()   // توقفت النواة من تلقاء نفسها
            return 0
        }
        override fun onEmitStatus(code: Long, msg: String?): Long = 0
    }

    @Synchronized
    override fun start(configJson: String, tunFd: Int) {
        stopping = false
        Libv2ray.initCoreEnv(ctx.filesDir.absolutePath, "")
        val core = Libv2ray.newCoreController(handler)
        native = core
        core.startLoop(configJson, 0)          // 1) شغّل Xray (SOCKS على 127.0.0.1)
        check(core.isRunning) { "Xray failed to start" }
        TunBridge.start(ctx, tunFd)            // 2) مرّر حزم TUN إلى SOCKS
    }

    @Synchronized
    override fun stop() {
        stopping = true
        TunBridge.stop()
        runCatching { native?.stopLoop() }
        native = null
    }
}
