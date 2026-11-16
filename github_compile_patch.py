# -*- coding: utf-8 -*-
import os
import sys

PKG = 'app/src/main/java/com/zevorix/assistant'
SERVICE_DIR = os.path.join(PKG, 'service')

# ⚠️ ضع بيانات مستودعك هنا
GITHUB_USER = "YOUR_GITHUB_USERNAME"  # <--- غير هذا
GITHUB_REPO = "YOUR_REPO_NAME"        # <--- غير هذا

if GITHUB_USER == "YOUR_GITHUB_USERNAME":
    print("❌ ERROR: Please edit github_compile_patch.py and set your GITHUB_USER and GITHUB_REPO.")
    sys.exit(1)

NEW_CLIENT = r'''package com.zevorix.assistant.service

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

sealed class McuCompileResult {
    class Success(val bytes: ByteArray, val flashOffset: Long, val remaining: Int?, val log: String) : McuCompileResult()
    class Failure(val code: String, val message: String, val log: String, val refunded: Boolean) : McuCompileResult()
}

object McuCompileClient {
    private const val OWNER = "__GITHUB_USER__"
    private const val REPO = "__GITHUB_REPO__"
    
    suspend fun compile(
        baseUrl: String, // غير مستخدم مع GitHub
        licenseKey: String, // هنا نضع GitHub Token
        deviceId: String,
        board: String,
        code: String
    ): McuCompileResult = withContext(Dispatchers.IO) {
        try {
            val token = licenseKey.trim()
            if (token.isEmpty() || token == "FREE_MODE") {
                return@withContext McuCompileResult.Failure("INVALID_LICENSE", "Please enter your GitHub Token in settings.", "", false)
            }

            val dispatchUrl = URL("https://api.github.com/repos/$OWNER/$REPO/actions/workflows/compile.yml/dispatches")
            val conn = (dispatchUrl.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                setRequestProperty("Authorization", "Bearer $token")
                setRequestProperty("Accept", "application/vnd.github+json")
                setRequestProperty("User-Agent", "Zevorix-App")
                doOutput = true
            }
            
            val payload = JSONObject()
                .put("ref", "main")
                .put("inputs", JSONObject().put("code", code).put("board", board))
                .toString()
            
            conn.outputStream.use { it.write(payload.toByteArray(Charsets.UTF_8)) }
            
            if (conn.responseCode !in 200..299) {
                val err = conn.errorStream?.bufferedReader()?.readText() ?: ""
                return@withContext McuCompileResult.Failure("GITHUB_ERROR", "GitHub rejected the request.", err, false)
            }

            var runId: Long = -1
            var downloadUrl = ""
            
            for (i in 0 until 100) {
                delay(3000)
                val runsUrl = URL("https://api.github.com/repos/$OWNER/$REPO/actions/workflows/compile.yml/runs")
                val runsConn = (runsUrl.openConnection() as HttpURLConnection).apply {
                    setRequestProperty("Authorization", "Bearer $token")
                    setRequestProperty("Accept", "application/vnd.github+json")
                    setRequestProperty("User-Agent", "Zevorix-App")
                }
                
                if (runsConn.responseCode == 200) {
                    val runsJson = JSONObject(runsConn.inputStream.bufferedReader().readText())
                    val runs = runsJson.getJSONArray("workflow_runs")
                    if (runs.length() > 0) {
                        val latest = runs.getJSONObject(0)
                        runId = latest.getLong("id")
                        val status = latest.getString("status")
                        
                        if (status == "completed") {
                            val conclusion = latest.optString("conclusion")
                            if (conclusion == "success") {
                                val releaseUrl = URL("https://api.github.com/repos/$OWNER/$REPO/releases/tags/build-$runId")
                                val relConn = (releaseUrl.openConnection() as HttpURLConnection).apply {
                                    setRequestProperty("Authorization", "Bearer $token")
                                    setRequestProperty("Accept", "application/vnd.github+json")
                                    setRequestProperty("User-Agent", "Zevorix-App")
                                }
                                if (relConn.responseCode == 200) {
                                    val relJson = JSONObject(relConn.inputStream.bufferedReader().readText())
                                    val assets = relJson.getJSONArray("assets")
                                    for (j in 0 until assets.length()) {
                                        val asset = assets.getJSONObject(j)
                                        if (asset.getString("name").endsWith(".bin") || asset.getString("name").endsWith(".hex")) {
                                            downloadUrl = asset.getString("browser_download_url")
                                            break
                                        }
                                    }
                                }
                                break
                            } else {
                                return@withContext McuCompileResult.Failure("COMPILE_FAILED", "Compilation failed on GitHub.", "", false)
                            }
                        }
                    }
                }
            }
            
            if (downloadUrl.isEmpty()) return@withContext McuCompileResult.Failure("TIMEOUT", "GitHub took too long.", "", false)

            val binConn = (URL(downloadUrl).openConnection() as HttpURLConnection).apply {
                setRequestProperty("Authorization", "Bearer $token")
                setRequestProperty("User-Agent", "Zevorix-App")
            }
            val bytes = binConn.inputStream.use { it.readBytes() }
            val offset = if (board.startsWith("esp")) 0x10000L else 0L
            
            return@withContext McuCompileResult.Success(bytes, offset, null, "Compiled on GitHub!")
            
        } catch (e: Exception) {
            return@withContext McuCompileResult.Failure("NET_ERROR", e.message ?: "Network error", "", false)
        }
    }
}
'''
NEW_CLIENT = NEW_CLIENT.replace("__GITHUB_USER__", GITHUB_USER).replace("__GITHUB_REPO__", GITHUB_REPO)

with open(os.path.join(SERVICE_DIR, 'McuCompileClient.kt'), 'w', encoding='utf-8') as f:
    f.write(NEW_CLIENT)
print("✅ Updated McuCompileClient.kt to use GitHub API")

ACTIVITY_FILE = os.path.join(PKG, 'CodeStudioActivity.kt')
if os.path.exists(ACTIVITY_FILE):
    with open(ACTIVITY_FILE, 'r', encoding='utf-8') as f:
        act = f.read()

    act = act.replace('label = { Text(tr("عنوان السيرفر", "Server URL")) }', 'label = { Text(tr("GitHub Token", "GitHub Token")) }')
    act = act.replace('label = { Text(tr("مفتاح الترخيص", "License key")) }', 'label = { Text(tr("GitHub Token", "GitHub Token")) }')
    act = act.replace('mutableStateOf(prefs.getString("license_key", null) ?: "FREE_MODE")', 'mutableStateOf(prefs.getString("license_key", null) ?: "")')
    
    # إخفاء حقل Device ID
    act = act.replace('''OutlinedTextField(
                value = deviceId,''', '''/* OutlinedTextField(
                value = deviceId,''')
    act = act.replace('''modifier = Modifier.fillMaxWidth()
            )
        }

        Spacer(modifier = Modifier.height(16.dp))
        if (busy || percent > 0) {''', '''modifier = Modifier.fillMaxWidth()
            ) */
        }

        Spacer(modifier = Modifier.height(16.dp))
        if (busy || percent > 0) {''')

    with open(ACTIVITY_FILE, 'w', encoding='utf-8') as f:
        f.write(act)
    print("✅ Updated CodeStudioActivity.kt UI texts")

print("🎉 GitHub Compiler Patch applied successfully!")