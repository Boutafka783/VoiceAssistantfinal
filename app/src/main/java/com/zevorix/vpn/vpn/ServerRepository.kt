package com.zevorix.vpn

import android.content.Context
import android.os.Handler
import android.os.Looper
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import kotlin.concurrent.thread

data class Server(
    val id: String,
    val name: String,
    val country: String,
    val flag: String,
    val link: String   // لا يُرسَل أبداً إلى الواجهة
)

/**
 * مصدر السيرفرات:
 * 1) آخر قائمة جُلبت بنجاح من الخادم (GET /api/vpn/servers) ومحفوظة محلياً
 * 2) القائمة المدمجة وقت البناء assets/servers.json (احتياطي)
 * عنوان الخادم ومفتاح الوصول يأتيان من assets/vpn_api.json (يكتبه الـ workflow).
 */
object ServerRepository {
    private const val PREFS = "zevorix_vpn"
    private const val PREF_KEY = "servers_json"
    @Volatile private var cache: List<Server>? = null

    fun load(ctx: Context): List<Server> = cache ?: synchronized(this) {
        cache ?: compute(ctx).also { cache = it }
    }

    /** يجلب أحدث قائمة من الخادم في خيط خلفي ثم يستدعي onUpdated على الخيط الرئيسي. */
    fun refresh(ctx: Context, onUpdated: () -> Unit) {
        val app = ctx.applicationContext
        thread(name = "vpn-servers") {
            val raw = runCatching { fetch(app) }.getOrNull() ?: return@thread
            if (parse(raw).isEmpty()) return@thread   // لا تستبدل قائمة صالحة بقائمة فارغة
            app.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(PREF_KEY, raw).apply()
            synchronized(this) { cache = null }
            Handler(Looper.getMainLooper()).post(onUpdated)
        }
    }

    private fun fetch(ctx: Context): String? {
        val cfg = JSONObject(readAsset(ctx, "vpn_api.json").ifBlank { "{}" })
        val url = cfg.optString("url").trim()
        if (!url.startsWith("https://")) return null
        val conn = URL(url).openConnection() as HttpURLConnection
        try {
            conn.connectTimeout = 8000
            conn.readTimeout = 8000
            val key = cfg.optString("key")
            if (key.isNotEmpty()) conn.setRequestProperty("x-vpn-key", key)
            if (conn.responseCode != 200) return null
            val text = conn.inputStream.bufferedReader().use { it.readText() }
            return if (text.length <= 262144) text else null
        } finally {
            conn.disconnect()
        }
    }

    private fun compute(ctx: Context): List<Server> {
        val saved = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(PREF_KEY, "").orEmpty()
        val fromRemote = parse(saved)
        return if (fromRemote.isNotEmpty()) fromRemote else parse(readAsset(ctx, "servers.json"))
    }

    private fun readAsset(ctx: Context, name: String): String = runCatching {
        ctx.assets.open(name).bufferedReader().use { it.readText() }
    }.getOrDefault("")

    private fun parse(txt: String): List<Server> = runCatching {
        if (txt.isBlank()) return emptyList()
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
