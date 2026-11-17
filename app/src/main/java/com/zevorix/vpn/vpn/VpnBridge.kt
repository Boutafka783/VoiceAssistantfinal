package com.zevorix.vpn

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.webkit.JavascriptInterface
import org.json.JSONArray
import org.json.JSONObject

class VpnBridge(
    private val ctx: Context,
    private val onConnect: (String) -> Unit,
    private val onDisconnect: () -> Unit
) {
    private val main = Handler(Looper.getMainLooper())

    /** قائمة السيرفرات للعرض فقط: بدون الروابط. */
    @JavascriptInterface
    fun getServers(): String {
        val arr = JSONArray()
        ServerRepository.load(ctx).forEach {
            arr.put(
                JSONObject()
                    .put("id", it.id).put("name", it.name)
                    .put("country", it.country).put("flag", it.flag)
            )
        }
        return arr.toString()
    }

    /** الواجهة ترسل معرّف السيرفر فقط، والرابط يُستخرج هنا. */
    @JavascriptInterface
    fun connect(serverId: String) {
        if (serverId.length > 64) return
        val server = ServerRepository.load(ctx).firstOrNull { it.id == serverId } ?: return
        main.post { onConnect(server.link) }
    }

    @JavascriptInterface
    fun disconnect() {
        main.post { onDisconnect() }
    }
}
