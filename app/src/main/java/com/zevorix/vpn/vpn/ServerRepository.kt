package com.zevorix.vpn

import android.content.Context
import com.google.firebase.remoteconfig.FirebaseRemoteConfig
import com.google.firebase.remoteconfig.FirebaseRemoteConfigSettings
import org.json.JSONObject

data class Server(
    val id: String,
    val name: String,
    val country: String,
    val flag: String,
    val link: String   // لا يُرسَل أبداً إلى الواجهة
)

/**
 * مصدر السيرفرات بالترتيب:
 * 1) Firebase Remote Config (المفتاح vpn_servers) بعد آخر جلب ناجح
 * 2) القائمة المدمجة في التطبيق assets/servers.json (احتياطي)
 */
object ServerRepository {
    private const val KEY = "vpn_servers"
    @Volatile private var cache: List<Server>? = null
    @Volatile private var configured = false

    fun load(ctx: Context): List<Server> = cache ?: synchronized(this) {
        cache ?: compute(ctx).also { cache = it }
    }

    /** يجلب أحدث قائمة من Firebase ثم يستدعي onUpdated على الخيط الرئيسي. */
    fun refresh(ctx: Context, onUpdated: () -> Unit) {
        val rc = remoteConfig() ?: return
        rc.fetchAndActivate().addOnCompleteListener { task ->
            if (task.isSuccessful) {
                synchronized(this) { cache = null }
                onUpdated()
            }
        }
    }

    private fun remoteConfig(): FirebaseRemoteConfig? = runCatching {
        val rc = FirebaseRemoteConfig.getInstance()
        if (!configured) synchronized(this) {
            if (!configured) {
                rc.setConfigSettingsAsync(
                    FirebaseRemoteConfigSettings.Builder()
                        .setMinimumFetchIntervalInSeconds(600)
                        .build()
                )
                configured = true
            }
        }
        rc
    }.getOrNull()

    private fun compute(ctx: Context): List<Server> {
        val remote = runCatching { remoteConfig()?.getString(KEY).orEmpty() }.getOrDefault("")
        val fromRemote = parse(remote)
        return if (fromRemote.isNotEmpty()) fromRemote else parse(bundled(ctx))
    }

    private fun bundled(ctx: Context): String = runCatching {
        ctx.assets.open("servers.json").bufferedReader().use { it.readText() }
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
