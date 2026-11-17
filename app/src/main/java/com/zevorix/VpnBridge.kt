package com.zevorix.vpn

import android.os.Handler
import android.os.Looper
import android.webkit.JavascriptInterface

class VpnBridge(
    private val onConnect: (String) -> Unit,
    private val onDisconnect: () -> Unit
) {
    private val main = Handler(Looper.getMainLooper())

    @JavascriptInterface
    fun connect(link: String) {
        // دوال الجسر تعمل على خيط خلفي: تحقق من المدخلات
        if (link.length > 8192) return
        if (!link.startsWith("vmess://") && !link.startsWith("vless://")) return
        main.post { onConnect(link) }
    }

    @JavascriptInterface
    fun disconnect() {
        main.post { onDisconnect() }
    }
}
