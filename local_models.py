#!/usr/bin/env python3
# Zevorix Local Models installer: adds a separate on-device model library to the generated Android project.
# Run after `python setup.py`. Safe to run more than once.
from pathlib import Path
import re
import sys

ROOT = Path('.')
PKG = ROOT / 'app/src/main/java/com/zevorix/assistant'
GRADLE = ROOT / 'app/build.gradle.kts'
MANIFEST = ROOT / 'app/src/main/AndroidManifest.xml'
SCREEN = PKG / 'ui/MainScreen.kt'


def fail(message):
    print('ERROR: ' + message, file=sys.stderr)
    raise SystemExit(1)

for required in (GRADLE, MANIFEST, SCREEN):
    if not required.is_file():
        fail(f'Missing generated project file: {required}')

# LiteRT-LM 0.16.1 is pinned for compatibility with this project’s Kotlin 2.2.20 toolchain.
gradle = GRADLE.read_text(encoding='utf-8')
dep = '    implementation("com.google.ai.edge.litertlm:litertlm-android:0.16.1")'
if 'com.google.ai.edge.litertlm:litertlm-android:' not in gradle:
    marker = 'dependencies {\n'
    if marker not in gradle:
        fail('Could not locate dependencies block in app/build.gradle.kts')
    gradle = gradle.replace(marker, marker + dep + '\n', 1)
    GRADLE.write_text(gradle, encoding='utf-8')

manifest = MANIFEST.read_text(encoding='utf-8')
activity = '        <activity android:name=".localmodels.LocalModelsActivity" android:exported="false" />'
if '.localmodels.LocalModelsActivity' not in manifest:
    if '</application>' not in manifest:
        fail('Could not locate </application> in AndroidManifest.xml')
    manifest = manifest.replace('</application>', activity + '\n    </application>', 1)
    MANIFEST.write_text(manifest, encoding='utf-8')

# A single, stable entry in the existing Settings dropdown.
screen = SCREEN.read_text(encoding='utf-8')
menu_anchor = '                                onDismissRequest = { showSettingsMenu = false }\n                            ) {\n'
menu_item = '''                                DropdownMenuItem(
                                    text = { Text(state.language.tr("مكتبة النماذج المحلية", "Local AI Models")) },
                                    onClick = {
                                        showSettingsMenu = false
                                        context.startActivity(android.content.Intent(context, com.zevorix.assistant.localmodels.LocalModelsActivity::class.java))
                                    }
                                )
'''
if 'LocalModelsActivity::class.java' not in screen:
    if menu_anchor not in screen:
        fail('Settings menu insertion point was not found; refusing to modify MainScreen blindly')
    screen = screen.replace(menu_anchor, menu_anchor + menu_item, 1)
    SCREEN.write_text(screen, encoding='utf-8')

out = PKG / 'localmodels/LocalModelsActivity.kt'
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(r'''package com.zevorix.assistant.localmodels

import android.app.DownloadManager
import android.content.Context
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.lifecycleScope
import com.google.ai.edge.litertlm.Backend
import com.google.ai.edge.litertlm.Engine
import com.google.ai.edge.litertlm.EngineConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.collect
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONArray
import java.io.File
import java.util.concurrent.TimeUnit

/**
 * Model catalogue is deliberately restricted to published LiteRT-LM artifacts (.litertlm).
 * Arbitrary GGUF/GGML/Safetensors files are not interchangeable runtime formats.
 */
class LocalModelsActivity : ComponentActivity() {
    private val http by lazy { OkHttpClient.Builder().callTimeout(45, TimeUnit.SECONDS).build() }
    private val downloads by lazy { getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager }
    private val modelDir by lazy {
        File(getExternalFilesDir(Environment.DIRECTORY_DOCUMENTS), "ZevorixModels").apply { mkdirs() }
    }

    data class Model(val repo: String, val name: String, val file: String, val downloads: Long) {
        val id: String get() = "$repo/$file"
        companion object {
            fun safeName(value: String) = value.substringAfterLast('/').replace(Regex("[^A-Za-z0-9._-]"), "_")
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { LibraryScreen() }
    }

    @OptIn(ExperimentalMaterial3Api::class)
    @Composable
    private fun LibraryScreen() {
        var models by remember { mutableStateOf<List<Model>>(emptyList()) }
        var loading by remember { mutableStateOf(false) }
        var error by remember { mutableStateOf<String?>(null) }
        var query by remember { mutableStateOf("") }
        var activeDownload by remember { mutableStateOf<Long?>(null) }
        var downloadProgress by remember { mutableStateOf(0) }
        var chatModel by remember { mutableStateOf<File?>(null) }
        var prompt by remember { mutableStateOf("") }
        var answer by remember { mutableStateOf("") }
        var busy by remember { mutableStateOf(false) }

        fun refresh() {
            loading = true; error = null
            lifecycleScope.launch {
                try {
                    val found = withContext(Dispatchers.IO) { fetchModels() }
                    models = found
                    if (found.isEmpty()) error = "لم يعثر على ملفات .litertlm عامة في فهرس LiteRT Community."
                } catch (e: Exception) { error = e.message ?: "تعذر تحميل الفهرس" }
                loading = false
            }
        }

        LaunchedEffect(Unit) { refresh() }
        LaunchedEffect(activeDownload) {
            val id = activeDownload ?: return@LaunchedEffect
            while (true) {
                val state = downloadState(id)
                downloadProgress = state.second
                if (state.first == DownloadManager.STATUS_SUCCESSFUL) {
                    activeDownload = null
                    Toast.makeText(this@LocalModelsActivity, "اكتمل تنزيل النموذج", Toast.LENGTH_LONG).show()
                    break
                }
                if (state.first == DownloadManager.STATUS_FAILED) {
                    activeDownload = null
                    error = "فشل التنزيل. تحقق من الاتصال والمساحة المتاحة ثم أعد المحاولة."
                    break
                }
                delay(700)
            }
        }

        MaterialTheme {
            Scaffold(topBar = { TopAppBar(title = { Text("مكتبة النماذج المحلية") }) }) { padding ->
                Column(Modifier.fillMaxSize().padding(padding).padding(16.dp)) {
                    Text("نماذج LiteRT-LM المتوافقة", style = MaterialTheme.typography.titleMedium)
                    Text("يعرض هذا القسم الملفات المنشورة بصيغة .litertlm فقط. تنزيل النموذج لا يعني أن كل نموذج من Hugging Face متوافق تلقائياً.", style = MaterialTheme.typography.bodySmall)
                    Spacer(Modifier.height(10.dp))
                    OutlinedTextField(query, { query = it }, Modifier.fillMaxWidth(), label = { Text("بحث في النماذج") }, singleLine = true)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(onClick = { refresh() }, enabled = !loading) { Text(if (loading) "جارٍ التحديث…" else "تحديث المكتبة") }
                        OutlinedButton(onClick = { chatModel = null; answer = "" }) { Text("إدارة المحادثة") }
                    }
                    if (activeDownload != null) {
                        LinearProgressIndicator(progress = { downloadProgress / 100f }, Modifier.fillMaxWidth())
                        Text("التنزيل: $downloadProgress%")
                    }
                    error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                    LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.weight(1f)) {
                        items(models.filter { it.name.contains(query, true) || it.repo.contains(query, true) }) { model ->
                            val local = File(modelDir, Model.safeName(model.file))
                            Card(Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(12.dp)) {
                                    Text(model.name, style = MaterialTheme.typography.titleMedium)
                                    Text(model.repo, style = MaterialTheme.typography.bodySmall)
                                    Text("ملف: ${model.file} • تنزيلات المستودع: ${model.downloads}", style = MaterialTheme.typography.bodySmall)
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        if (local.exists() && local.length() > 0L) {
                                            Button(onClick = { chatModel = local; answer = "" }) { Text("تشغيل محلياً") }
                                            OutlinedButton(onClick = { local.delete() }) { Text("حذف") }
                                        } else {
                                            Button(enabled = activeDownload == null, onClick = { activeDownload = enqueue(model) }) { Text("تنزيل") }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    chatModel?.let { file ->
                        HorizontalDivider()
                        Text("محادثة محلية: ${file.name}", style = MaterialTheme.typography.titleMedium)
                        OutlinedTextField(prompt, { prompt = it }, Modifier.fillMaxWidth(), label = { Text("اكتب سؤالك") })
                        Button(enabled = !busy && prompt.isNotBlank(), onClick = {
                            val input = prompt; prompt = ""; busy = true; answer = ""
                            lifecycleScope.launch {
                                try { answer = runLocalModel(file, input) }
                                catch (e: Exception) { answer = "تعذر تشغيل النموذج: ${e.message}" }
                                busy = false
                            }
                        }) { Text(if (busy) "يفكر…" else "إرسال دون إنترنت") }
                        Text(answer)
                    }
                }
            }
        }
    }

    private fun fetchModels(): List<Model> {
        val request = Request.Builder()
            .url("https://huggingface.co/api/models?author=litert-community&limit=100&sort=downloads&direction=-1&full=true")
            .header("User-Agent", "Zevorix-LocalModelLibrary/1.0").build()
        http.newCall(request).execute().use { response ->
            if (!response.isSuccessful) error("Hugging Face HTTP ${response.code}")
            val array = JSONArray(response.body?.string() ?: "[]")
            val result = mutableListOf<Model>()
            for (i in 0 until array.length()) {
                val item = array.getJSONObject(i)
                val repo = item.optString("id")
                val siblings = item.optJSONArray("siblings") ?: JSONArray()
                for (j in 0 until siblings.length()) {
                    val file = siblings.getJSONObject(j).optString("rfilename")
                    if (file.endsWith(".litertlm", true)) {
                        result += Model(repo, repo.substringAfter('/'), file, item.optLong("downloads"))
                    }
                }
            }
            return result
        }
    }

    private fun enqueue(model: Model): Long {
        val url = "https://huggingface.co/${model.repo}/resolve/main/${Uri.encode(model.file, "/")}?download=true"
        val request = DownloadManager.Request(Uri.parse(url))
            .setTitle("Zevorix • ${model.name}")
            .setDescription("تنزيل نموذج ذكاء اصطناعي محلي")
            .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
            .setAllowedOverMetered(true).setAllowedOverRoaming(false)
            .setDestinationUri(Uri.fromFile(File(modelDir, Model.safeName(model.file))))
        return downloads.enqueue(request)
    }

    private fun downloadState(id: Long): Pair<Int, Int> {
        val cursor = downloads.query(DownloadManager.Query().setFilterById(id))
        cursor.use {
            if (it == null || !it.moveToFirst()) return DownloadManager.STATUS_FAILED to 0
            val status = it.getInt(it.getColumnIndexOrThrow(DownloadManager.COLUMN_STATUS))
            val total = it.getLong(it.getColumnIndexOrThrow(DownloadManager.COLUMN_TOTAL_SIZE_BYTES))
            val done = it.getLong(it.getColumnIndexOrThrow(DownloadManager.COLUMN_BYTES_DOWNLOADED_SO_FAR))
            val percent = if (total > 0) ((done * 100) / total).toInt().coerceIn(0, 100) else 0
            return status to percent
        }
    }

    private suspend fun runLocalModel(file: File, prompt: String): String = withContext(Dispatchers.IO) {
        Engine(EngineConfig(modelPath = file.absolutePath, backend = Backend.CPU())).use { engine ->
            engine.initialize()
            engine.createConversation().use { conversation ->
                val output = StringBuilder()
                conversation.sendMessageAsync(prompt).collect { chunk -> output.append(chunk.toString()) }
                output.toString()
            }
        }
    }
}
''', encoding='utf-8')

print('Zevorix Local Models installed: LiteRT-LM runtime, Hugging Face LiteRT Community catalogue, downloads, local model management and on-device chat.')
