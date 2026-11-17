package com.zevorix.vpn

import android.content.Context
import org.json.JSONObject

data class Server(
    val id: String,
    val name: String,
    val country: String,
    val flag: String,
    val link: String   // لا يُرسَل أبداً إلى الواجهة
)

object ServerRepository {
    @Volatile private var cache: List<Server>? = null

    fun load(ctx: Context): List<Server> = cache ?: synchronized(this) {
        cache ?: read(ctx).also { cache = it }
    }

    private fun read(ctx: Context): List<Server> = runCatching {
        val txt = ctx.assets.open("servers.json").bufferedReader().use { it.readText() }
        val arr = JSONObject(txt).getJSONArray("servers")
        (0 until arr.length()).mapNotNull { i ->
            val o = arr.getJSONObject(i)
            val link = o.optString("link").trim()
            val id = o.optString("id").trim()
            if (id.isEmpty() || !(link.startsWith("vmess://") || link.startsWith("vless://"))) null
            else Server(
                id = id,
                name = o.optString("name", id),
                country = o.optString("country", ""),
                flag = flagOf(o.optString("cc")),
                link = link
            )
        }
    }.getOrDefault(emptyList())

    private fun flagOf(cc: String): String =
        if (cc.length == 2 && cc.all { it.isLetter() })
            cc.uppercase().map { String(Character.toChars(0x1F1E6 + (it - 'A'))) }.joinToString("")
        else "🌐"
}
