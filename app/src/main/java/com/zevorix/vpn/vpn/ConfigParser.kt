package com.zevorix.vpn

import android.net.Uri
import android.util.Base64
import org.json.JSONArray
import org.json.JSONObject

object ConfigParser {
    const val SOCKS_PORT = 10808

    fun toXrayJson(link: String): String? = runCatching {
        val outbound = when {
            link.startsWith("vmess://") -> vmess(link)
            link.startsWith("vless://") -> vless(link)
            else -> return null
        }
        JSONObject().apply {
            put("log", JSONObject().put("loglevel", "warning"))
            put("inbounds", JSONArray().put(JSONObject().apply {
                put("tag", "socks-in")
                put("listen", "127.0.0.1")
                put("port", SOCKS_PORT)
                put("protocol", "socks")
                put("settings", JSONObject().put("udp", true).put("auth", "noauth"))
                put("sniffing", JSONObject()
                    .put("enabled", true)
                    .put("destOverride", JSONArray(listOf("http", "tls"))))
            }))
            put("outbounds", JSONArray()
                .put(outbound.put("tag", "proxy"))
                .put(JSONObject().put("protocol", "freedom").put("tag", "direct")))
            put("dns", JSONObject().put("servers", JSONArray(listOf("1.1.1.1", "8.8.8.8"))))
        }.toString()
    }.getOrNull()

    private fun vmess(link: String): JSONObject {
        val j = JSONObject(String(Base64.decode(link.removePrefix("vmess://").trim(), Base64.DEFAULT)))
        val net = j.optString("net", "tcp")
        val tls = j.optString("tls")
        return JSONObject().apply {
            put("protocol", "vmess")
            put("settings", JSONObject().put("vnext", JSONArray().put(JSONObject().apply {
                put("address", j.getString("add"))
                put("port", j.getString("port").toInt())
                put("users", JSONArray().put(JSONObject()
                    .put("id", j.getString("id"))
                    .put("alterId", j.optString("aid", "0").toInt())
                    .put("security", j.optString("scy", "auto"))))
            })))
            put("streamSettings", stream(
                net = net, security = if (tls == "tls") "tls" else "none",
                sni = j.optString("sni").ifEmpty { j.optString("host") },
                host = j.optString("host"), path = j.optString("path"),
                fp = j.optString("fp"), alpn = j.optString("alpn")
            ))
        }
    }

    private fun vless(link: String): JSONObject {
        val u = Uri.parse(link)
        fun q(k: String) = u.getQueryParameter(k).orEmpty()
        return JSONObject().apply {
            put("protocol", "vless")
            put("settings", JSONObject().put("vnext", JSONArray().put(JSONObject().apply {
                put("address", u.host ?: error("no host"))
                put("port", u.port.takeIf { it > 0 } ?: error("no port"))
                put("users", JSONArray().put(JSONObject()
                    .put("id", u.userInfo ?: error("no id"))
                    .put("encryption", q("encryption").ifEmpty { "none" })
                    .apply { if (q("flow").isNotEmpty()) put("flow", q("flow")) }))
            })))
            put("streamSettings", stream(
                net = q("type").ifEmpty { "tcp" },
                security = q("security").ifEmpty { "none" },
                sni = q("sni"), host = q("host"), path = q("path"),
                fp = q("fp"), alpn = q("alpn"),
                pbk = q("pbk"), sid = q("sid"), spx = q("spx"),
                serviceName = q("serviceName")
            ))
        }
    }

    private fun stream(
        net: String, security: String, sni: String = "", host: String = "",
        path: String = "", fp: String = "", alpn: String = "",
        pbk: String = "", sid: String = "", spx: String = "", serviceName: String = ""
    ) = JSONObject().apply {
        put("network", net)
        put("security", security)
        when (security) {
            "tls" -> put("tlsSettings", JSONObject().apply {
                if (sni.isNotEmpty()) put("serverName", sni)
                if (fp.isNotEmpty()) put("fingerprint", fp)
                if (alpn.isNotEmpty()) put("alpn", JSONArray(alpn.split(",")))
            })
            "reality" -> put("realitySettings", JSONObject().apply {
                put("serverName", sni); put("fingerprint", fp.ifEmpty { "chrome" })
                put("publicKey", pbk); put("shortId", sid); put("spiderX", spx)
            })
        }
        when (net) {
            "ws" -> put("wsSettings", JSONObject().apply {
                put("path", path.ifEmpty { "/" })
                if (host.isNotEmpty()) put("headers", JSONObject().put("Host", host))
            })
            "grpc" -> put("grpcSettings", JSONObject().put("serviceName", serviceName.ifEmpty { path }))
        }
    }
}
