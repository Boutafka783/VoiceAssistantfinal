#!/usr/bin/env python3
"""
Zevorix Video Studio Patch (video_studio_patch.py)  -  v4 (CapCut-style editor + Merge + Translate/Dub)

Injects an AI-powered Video Studio (Media3 Transformer + ExoPlayer + AI Video Generation)
into Zevorix AI (com.zevorix.assistant).

Editor tools (bottom toolbar):  Trim | Speed | Text | Audio | Canvas/Flip | Translate/Dub
Merge:                          dialog (top bar / empty state / toolbar) -> Media3 sequence -> loaded back into the editor
Translate/Dub:                  server endpoint  <base>/api/translate-video  (result pushed via FCM / VideoReadyBus)
Export:                         Media3 Transformer -> Movies/ZevorixStudio, then quick Share.
AI generate / AI edit:          BuildConfig.VIDEO_SERVER_URL (fallback voiceassistantfinal.enzonic.dev, with automatic failover to Render).
"""

import os
import re
import sys

PKG_DIR = "app/src/main/java/com/zevorix/assistant"
UI_SCREENS_DIR = os.path.join(PKG_DIR, "ui", "screens")
MANIFEST_PATH = "app/src/main/AndroidManifest.xml"
GRADLE_PATH = "app/build.gradle.kts"
MAIN_SCREEN_PATH = os.path.join(PKG_DIR, "ui", "MainScreen.kt")


# ──────────────────────────────────────────────────────────────────────────────
# 1) Gradle: Media3 dependencies (only the light modules, no FFmpeg)
# ──────────────────────────────────────────────────────────────────────────────
def inject_gradle_dependencies():
    if not os.path.exists(GRADLE_PATH):
        sys.exit(f"❌ {GRADLE_PATH} not found")
    with open(GRADLE_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    if "media3-transformer" in content:
        print("✅ Media3 dependencies already present in build.gradle.kts")
        return

    media3_deps = """    // Zevorix Video Studio (Media3)
    val media3Version = "1.4.1"
    implementation("androidx.media3:media3-exoplayer:$media3Version")
    implementation("androidx.media3:media3-ui:$media3Version")
    implementation("androidx.media3:media3-transformer:$media3Version")
    implementation("androidx.media3:media3-effect:$media3Version")
    implementation("androidx.media3:media3-common:$media3Version")
"""
    content, count = re.subn(
        r"^dependencies\s*\{\s*\n",
        lambda m: m.group(0) + media3_deps,
        content,
        count=1,
        flags=re.M,
    )
    if count == 0:
        sys.exit("❌ dependencies block not found in app/build.gradle.kts")

    with open(GRADLE_PATH, "w", encoding="utf-8") as f:
        f.write(content)
    print("✅ Injected Media3 dependencies into app/build.gradle.kts")


# ──────────────────────────────────────────────────────────────────────────────
# 2) Kotlin sources: VideoStudioActivity.kt + VideoStudioScreen.kt
# ──────────────────────────────────────────────────────────────────────────────
ACTIVITY_CODE = r"""package com.zevorix.assistant

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.darkColorScheme
import com.zevorix.assistant.ui.screens.VideoStudioScreen

class VideoStudioActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme(colorScheme = darkColorScheme()) {
                Surface {
                    VideoStudioScreen(
                        onBack = { finish() },
                        initialPrompt = if (savedInstanceState == null) intent.getStringExtra("zv_goal") else null
                    )
                }
            }
        }
    }
}
"""

SCREEN_CODE = r"""@file:kotlin.OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class)

package com.zevorix.assistant.ui.screens

import android.content.ContentValues
import com.zevorix.assistant.service.MusicReadyBus
import android.content.Context
import android.content.Intent
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.provider.OpenableColumns
import android.text.SpannableString
import android.text.Spanned
import android.text.style.AbsoluteSizeSpan
import android.text.style.ForegroundColorSpan
import android.text.style.StyleSpan
import android.graphics.Typeface
import android.widget.Toast
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.annotation.OptIn
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.detectDragGesturesAfterLongPress
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.media3.common.Effect
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackParameters
import androidx.media3.common.Player
import androidx.media3.common.audio.AudioProcessor
import androidx.media3.common.audio.ChannelMixingAudioProcessor
import androidx.media3.common.audio.ChannelMixingMatrix
import androidx.media3.common.audio.SonicAudioProcessor
import androidx.media3.common.util.UnstableApi
import androidx.media3.effect.OverlayEffect
import androidx.media3.effect.OverlaySettings
import androidx.media3.effect.Presentation
import androidx.media3.effect.ScaleAndRotateTransformation
import androidx.media3.effect.SpeedChangeEffect
import androidx.media3.effect.TextOverlay
import androidx.media3.effect.TextureOverlay
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.transformer.Composition
import androidx.media3.transformer.EditedMediaItem
import androidx.media3.transformer.EditedMediaItemSequence
import androidx.media3.transformer.Effects
import androidx.media3.transformer.ExportException
import androidx.media3.transformer.ExportResult
import androidx.media3.transformer.Transformer
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.media3.ui.PlayerView
import com.google.common.collect.ImmutableList
import com.zevorix.assistant.BuildConfig
import com.zevorix.assistant.data.CreditsManager
import com.zevorix.assistant.data.LicenseManager
import com.zevorix.assistant.service.VideoReadyBus
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.conflate
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.TimeUnit

// ─────────────────────────────────────────────────────────────────────────────
// Editor model
// ─────────────────────────────────────────────────────────────────────────────
private enum class StudioTool { TRIM, SPEED, TEXT, AUDIO, CANVAS, TRANSLATE }

private enum class TextPos { TOP, MIDDLE, BOTTOM }

private class TextColorOption(val label: String, val argb: Int)

private val TEXT_COLORS = listOf(
    TextColorOption("أبيض", 0xFFFFFFFF.toInt()),
    TextColorOption("أصفر", 0xFFFFEB3B.toInt()),
    TextColorOption("سماوي", 0xFF00E5FF.toInt()),
    TextColorOption("أحمر", 0xFFFF1744.toInt())
)

private val SPEED_OPTIONS = listOf(0.5f, 1.0f, 1.5f, 2.0f)

// ── Merge model ──
private class MergeClip(val uri: Uri, val name: String, val durationMs: Long,
    val startMs: Long = 0L, val endMs: Long = androidx.media3.common.C.TIME_END_OF_SOURCE) {
    var caption = ""
}

/** Fade-through-black between storyboard shots. Lengths stay unchanged, so the voice-over keeps its timing. */
private var filmFade by mutableStateOf(false)
private var videoTier by mutableStateOf("") // "", "fast" or "high"
private var beatCut by mutableStateOf(false)
private var directorWatches by mutableStateOf(true)
private var directorListens by mutableStateOf(false) // needs a server that forwards audio
private var squareFollow by mutableStateOf(false)

private class Fade(private val durationUs: Long) : androidx.media3.effect.RgbMatrix {
    private var firstUs = Long.MIN_VALUE

    override fun getMatrix(presentationTimeUs: Long, useHdr: Boolean): FloatArray {
        if (firstUs == Long.MIN_VALUE) firstUs = presentationTimeUs
        val t = presentationTimeUs - firstUs
        val edge = minOf(350_000L, durationUs / 3).coerceAtLeast(1L)
        val k = (minOf(t, durationUs - t).toFloat() / edge).coerceIn(0f, 1f)
        return floatArrayOf(k, 0f, 0f, 0f, 0f, k, 0f, 0f, 0f, 0f, k, 0f, 0f, 0f, 0f, 1f)
    }
}

/** Opening title: slides up while fading in, then fades out, within the first 3 seconds of the film. */
private class IntroTitle(private val text: android.text.SpannableString, private val durationUs: Long, private val baseY: Float = -0.45f) : TextOverlay() {
    private var firstUs = Long.MIN_VALUE

    override fun getText(presentationTimeUs: Long) = text

    override fun getOverlaySettings(presentationTimeUs: Long): OverlaySettings {
        if (firstUs == Long.MIN_VALUE) firstUs = presentationTimeUs
        val t = presentationTimeUs - firstUs
        val alpha = (minOf(t, durationUs - t) / 500_000f).coerceIn(0f, 1f)
        val rise = 1f - (t / 500_000f).coerceIn(0f, 1f)
        return OverlaySettings.Builder().setAlphaScale(alpha).setBackgroundFrameAnchor(0f, baseY - 0.15f * rise).build()
    }
}

/** Logo in the top right corner of every shot, and the title on the first one. Null when there is neither. */
private fun brandEffect(logo: android.graphics.Bitmap?, title: String, w: Int, h: Int, clipMs: Long, caption: String = ""): Effect? {
    val overlays = mutableListOf<TextureOverlay>()
    if (logo != null) {
        val k = minOf(w * 0.18f / logo.width, h * 0.12f / logo.height)
        val small = android.graphics.Bitmap.createScaledBitmap(logo,
            maxOf(1, (logo.width * k).toInt()), maxOf(1, (logo.height * k).toInt()), true)
        overlays.add(androidx.media3.effect.BitmapOverlay.createStaticBitmapOverlay(small,
            OverlaySettings.Builder().setBackgroundFrameAnchor(0.92f, 0.92f).setOverlayFrameAnchor(1f, 1f).build()))
    }
    if (title.isNotBlank()) {
        val text = android.text.SpannableString(" " + title.trim() + " ")
        val size = minOf(minOf(w, h) * 0.07f, w * 1.5f / text.length).toInt()
        val all = android.text.Spanned.SPAN_INCLUSIVE_INCLUSIVE
        text.setSpan(android.text.style.AbsoluteSizeSpan(size), 0, text.length, all)
        text.setSpan(android.text.style.ForegroundColorSpan(android.graphics.Color.WHITE), 0, text.length, all)
        text.setSpan(android.text.style.BackgroundColorSpan(0x99000000.toInt()), 0, text.length, all)
        overlays.add(IntroTitle(text, minOf(3_000_000L, maxOf(1_000_000L, clipMs * 1000))))
    }
    if (caption.isNotBlank()) {
        val text = android.text.SpannableString(" " + caption.trim() + " ")
        val size = minOf(minOf(w, h) * 0.05f, w * 1.5f / text.length).toInt()
        val all = android.text.Spanned.SPAN_INCLUSIVE_INCLUSIVE
        text.setSpan(android.text.style.AbsoluteSizeSpan(size), 0, text.length, all)
        text.setSpan(android.text.style.ForegroundColorSpan(android.graphics.Color.WHITE), 0, text.length, all)
        text.setSpan(android.text.style.BackgroundColorSpan(0x99000000.toInt()), 0, text.length, all)
        overlays.add(IntroTitle(text, if (clipMs > 0) clipMs * 1000 else 3_000_000L, -0.75f))
    }
    return if (overlays.isEmpty()) null else OverlayEffect(ImmutableList.copyOf(overlays))
}

private val MERGE_SIZES = listOf("16:9", "9:16", "1:1")

// ── Translate / Dub model ──
private class LangOption(val code: String, val label: String)

private val TARGET_LANGS = listOf(
    LangOption("ar", "العربية"),
    LangOption("en", "English"),
    LangOption("fr", "Français"),
    LangOption("es", "Español"),
    LangOption("de", "Deutsch"),
    LangOption("tr", "Türkçe"),
    LangOption("ru", "Русский"),
    LangOption("pt", "Português"),
    LangOption("it", "Italiano"),
    LangOption("hi", "हिन्दी"),
    LangOption("ur", "اردو"),
    LangOption("id", "Indonesia"),
    LangOption("zh", "中文"),
    LangOption("ja", "日本語"),
    LangOption("ko", "한국어")
)

private class ExportOptions(
    val sourceUri: Uri,
    val startMs: Long,
    val endMs: Long,
    val speed: Float,
    val text: String,
    val textColor: Int,
    val textPos: TextPos,
    val removeOriginalAudio: Boolean,
    val extraAudioUri: Uri?,
    val extraAudioVolume: Float,
    val flipHorizontal: Boolean,
    val aspect: String,
    val cropToFill: Boolean
)

private fun aspectValue(aspect: String): Float? = when (aspect) {
    "9:16" -> 9f / 16f
    "16:9" -> 16f / 9f
    "1:1" -> 1f
    else -> null
}

private fun formatMs(ms: Long): String {
    val safe = if (ms < 0L) 0L else ms
    val totalSec = safe / 1000
    val tenths = (safe % 1000) / 100
    return (totalSec / 60).toString() + ":" + (totalSec % 60).toString().padStart(2, '0') + "." + tenths
}

private fun displayName(context: Context, uri: Uri): String {
    return try {
        context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) c.getString(0) else null
        } ?: "audio"
    } catch (e: Exception) {
        "audio"
    }
}

private fun mediaDurationMs(context: Context, uri: Uri): Long {
    val retriever = MediaMetadataRetriever()
    return try {
        retriever.setDataSource(context, uri)
        retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L
    } catch (e: Exception) {
        0L
    } finally {
        try {
            retriever.release()
        } catch (e: Exception) {
        }
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Screen
// ─────────────────────────────────────────────────────────────────────────────
@OptIn(UnstableApi::class)
@Composable
fun VideoStudioScreen(
    initialVideoUri: Uri? = null,
    onBack: () -> Unit = {},
    initialPrompt: String? = null
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    // Source + playback
    var selectedVideoUri by remember { mutableStateOf(initialVideoUri) }
    var videoDurationMs by remember { mutableLongStateOf(0L) }
    var positionMs by remember { mutableLongStateOf(0L) }
    var isPlaying by remember { mutableStateOf(false) }

    // Edit state
    var activeTool by remember { mutableStateOf(StudioTool.TRIM) }
    var trimRange by remember { mutableStateOf(0f..1f) }
    var playbackSpeed by remember { mutableFloatStateOf(1.0f) }
    var overlayText by remember { mutableStateOf("") }
    var textColor by remember { mutableIntStateOf(TEXT_COLORS[0].argb) }
    var textPos by remember { mutableStateOf(TextPos.BOTTOM) }
    var removeOriginalAudio by remember { mutableStateOf(false) }
    var extraAudioUri by remember { mutableStateOf<Uri?>(null) }
    var extraAudioName by remember { mutableStateOf("") }
    var extraAudioVolume by remember { mutableFloatStateOf(0.8f) }
    var flipHorizontal by remember { mutableStateOf(false) }
    var aspect by remember { mutableStateOf("original") }
    var cropToFill by remember { mutableStateOf(false) }

    var showCreate by remember { mutableStateOf(false) }
    var showStoryboard by remember { mutableStateOf(initialVideoUri == null && initialPrompt.isNullOrBlank()) }
    var story by remember { mutableStateOf(loadStory(context)) }
    LaunchedEffect(story) {
        val shown = story
        val id = currentProject(context)
        snapshotFlow { storyJson(shown) }.conflate().collect { json -> withContext(Dispatchers.IO) { saveStory(context, id, json) } }
    }

    // Merge state
    val mergeClips = remember { mutableStateListOf<MergeClip>() }
    var showMergeDialog by remember { mutableStateOf(false) }
    var mergeSize by remember { mutableStateOf("16:9") }
    var isMerging by remember { mutableStateOf(false) }

    // Translate / dub state
    var trMode by remember { mutableStateOf("both") }          // subtitles | dub | both
    var trLang by remember { mutableStateOf("ar") }
    var trVoice by remember { mutableStateOf("female") }       // female | male
    var trOriginalVolume by remember { mutableFloatStateOf(0.15f) }
    var isTranslating by remember { mutableStateOf(false) }

    // Export state
    var isExporting by remember { mutableStateOf(false) }
    var statusMessage by remember { mutableStateOf("") }
    var lastSavedUri by remember { mutableStateOf<Uri?>(null) }

    // AI generation / AI edit dialog state
    var showAiDialog by remember { mutableStateOf(false) }
    var aiPrompt by remember { mutableStateOf("") }
    var aiMode by remember { mutableStateOf("generate") }
    var aiQuality by remember { mutableStateOf("720p") }
    var aiAspect by remember { mutableStateOf("9:16") }
    var aiSeconds by remember { mutableFloatStateOf(6f) }
    var aiQuote by remember { mutableStateOf<Int?>(null) }
    var isGeneratingAi by remember { mutableStateOf(false) }

    val videoPicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        if (uri != null) {
            selectedVideoUri = uri
            trimRange = 0f..1f
            playbackSpeed = 1.0f
            lastSavedUri = null
            statusMessage = ""
        }
    }

    val audioPicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        if (uri != null) {
            extraAudioUri = uri
            extraAudioName = displayName(context, uri)
        }
    }

    val mergePicker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.GetMultipleContents()
    ) { uris: List<Uri> ->
        uris.forEach { u ->
            mergeClips.add(MergeClip(u, displayName(context, u), mediaDurationMs(context, u)))
        }
        if (uris.isNotEmpty()) showMergeDialog = true
    }

    val exoPlayer = remember { ExoPlayer.Builder(context).build() }
    val audioPlayer = remember { ExoPlayer.Builder(context).build() }

    LaunchedEffect(selectedVideoUri) {
        selectedVideoUri?.let { uri ->
            exoPlayer.setMediaItem(MediaItem.fromUri(uri))
            exoPlayer.prepare()
            exoPlayer.playWhenReady = true
        }
    }

    LaunchedEffect(playbackSpeed) {
        exoPlayer.playbackParameters = PlaybackParameters(playbackSpeed)
        if (extraAudioUri != null) {
            val s = (trimRange.start * videoDurationMs).toLong()
            audioPlayer.seekTo(((exoPlayer.currentPosition - s) / playbackSpeed).toLong().coerceAtLeast(0L))
        }
    }

    LaunchedEffect(removeOriginalAudio) {
        exoPlayer.volume = if (removeOriginalAudio) 0f else 1f
    }

    LaunchedEffect(extraAudioUri) {
        val uri = extraAudioUri
        if (uri != null) {
            audioPlayer.setMediaItem(MediaItem.fromUri(uri))
            audioPlayer.prepare()
            audioPlayer.playWhenReady = exoPlayer.isPlaying
        } else {
            audioPlayer.stop()
            audioPlayer.clearMediaItems()
        }
    }

    LaunchedEffect(extraAudioVolume) {
        audioPlayer.volume = extraAudioVolume
    }

    DisposableEffect(exoPlayer) {
        val listener = object : Player.Listener {
            override fun onPlaybackStateChanged(playbackState: Int) {
                if (playbackState == Player.STATE_READY) {
                    val dur = exoPlayer.duration
                    if (dur > 0) videoDurationMs = dur
                }
                if (playbackState == Player.STATE_ENDED) {
                    exoPlayer.seekTo((trimRange.start * videoDurationMs).toLong())
                    exoPlayer.pause()
                }
            }

            override fun onIsPlayingChanged(playing: Boolean) {
                isPlaying = playing
                if (extraAudioUri != null) {
                    if (playing) {
                        val s = (trimRange.start * videoDurationMs).toLong()
                        // Music runs at 1x in the export, so its position is measured in output time
                        audioPlayer.seekTo(((exoPlayer.currentPosition - s) / playbackSpeed).toLong().coerceAtLeast(0L))
                        audioPlayer.play()
                    } else {
                        audioPlayer.pause()
                    }
                }
            }
        }
        exoPlayer.addListener(listener)
        onDispose {
            exoPlayer.removeListener(listener)
            exoPlayer.release()
            audioPlayer.release()
        }
    }

    // Position ticker + loop inside the trimmed range
    LaunchedEffect(exoPlayer) {
        while (true) {
            delay(100)
            positionMs = exoPlayer.currentPosition
            if (videoDurationMs > 0 && exoPlayer.isPlaying) {
                val endNow = (trimRange.endInclusive * videoDurationMs).toLong()
                if (exoPlayer.currentPosition >= endNow) {
                    exoPlayer.seekTo((trimRange.start * videoDurationMs).toLong())
                    if (extraAudioUri != null) audioPlayer.seekTo(0L)
                }
            }
        }
    }

    // AI price quote (debounced)
    // ZV-LAB CONTROL: the app agent sent a video description. The user still picks quality and presses generate.
    androidx.compose.runtime.LaunchedEffect(Unit) {
        if (!initialPrompt.isNullOrBlank()) {
            aiPrompt = initialPrompt.take(500)
            showAiDialog = true
        }
    }
    LaunchedEffect(showAiDialog, aiQuality, aiSeconds, aiMode) {
        if (showAiDialog) {
            delay(350)
            aiQuote = null
            aiQuote = fetchVideoQuote(aiQuality, aiSeconds.toInt(), aiMode)
        }
    }

    val startMs = (trimRange.start * videoDurationMs).toLong()
    val endMs = (trimRange.endInclusive * videoDurationMs).toLong()
    val selectedMs = (endMs - startMs).coerceAtLeast(0L)
    val outputMs = if (playbackSpeed > 0f) (selectedMs / playbackSpeed).toLong() else selectedMs

    // ── AI dialog ────────────────────────────────────────────────────────────
    if (showAiDialog) {
        AlertDialog(
            onDismissRequest = { if (!isGeneratingAi) showAiDialog = false },
            title = {
                Text(
                    if (aiMode == "edit") "تعديل الفيديو بالذكاء الاصطناعي" else "توليد فيديو بالذكاء الاصطناعي",
                    fontWeight = FontWeight.Bold
                )
            },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    OutlinedTextField(
                        value = aiPrompt,
                        onValueChange = { aiPrompt = it },
                        label = { Text("صف المشهد الذي تريد إنشاءه...") },
                        minLines = 3,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        FilterChip(
                            selected = aiMode == "generate",
                            onClick = { aiMode = "generate" },
                            label = { Text("توليد جديد") }
                        )
                        FilterChip(
                            selected = aiMode == "edit",
                            enabled = selectedVideoUri != null,
                            onClick = { aiMode = "edit" },
                            label = { Text("تعديل الفيديو الحالي") }
                        )
                    }
                    Row(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text("الجودة:")
                        listOf("360p", "720p", "1080p").forEach { q ->
                            FilterChip(
                                selected = aiQuality == q,
                                onClick = { aiQuality = q },
                                label = { Text(q) }
                            )
                        }
                    }
                    if (aiMode != "edit") Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text("المقاس:")
                        listOf("9:16", "16:9").forEach { a ->
                            FilterChip(selected = aiAspect == a, onClick = { aiAspect = a }, label = { Text(a) })
                        }
                    }
                    if (aiMode != "edit") ModelChips(!isGeneratingAi)
                    if (aiMode == "edit") Text("التعديل يُحسب بسعر ثابت (15 ثانية) مهما كان طول المقطع", style = MaterialTheme.typography.bodySmall)
                    else Text("المدة: " + aiSeconds.toInt() + " ثانية", style = MaterialTheme.typography.bodySmall)
                    if (aiMode != "edit") Slider(
                        value = aiSeconds,
                        onValueChange = { aiSeconds = it },
                        valueRange = 2f..15f,
                        steps = 17
                    )
                    Text(
                        if (aiQuote != null) "التكلفة: " + aiQuote + " رصيد" else "التكلفة: ...",
                        style = MaterialTheme.typography.bodySmall
                    )
                    if (isGeneratingAi) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp)
                            Spacer(Modifier.width(10.dp))
                            Text("جاري المعالجة على الخادم، قد يستغرق عدة دقائق...", style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }
            },
            confirmButton = {
                Button(
                    enabled = aiPrompt.isNotBlank() && !isGeneratingAi && (aiMode != "edit" || selectedVideoUri != null),
                    onClick = {
                        isGeneratingAi = true
                        statusMessage = ""
                        scope.launch {
                            val source = if (aiMode == "edit") selectedVideoUri else null
                            val result = requestAiVideo(
                                context = context,
                                prompt = aiPrompt.trim(),
                                quality = aiQuality,
                                seconds = aiSeconds.toInt(),
                                sourceUri = source,
                                aspect = if (source == null) aiAspect else ""
                            )
                            isGeneratingAi = false
                            when (result) {
                                is AiVideoResult.Ready -> {
                                    selectedVideoUri = result.uri
                                    trimRange = 0f..1f
                                    playbackSpeed = 1.0f
                                    lastSavedUri = null
                                    showAiDialog = false
                                    statusMessage = "تم إنشاء المقطع بنجاح! يمكنك الآن قصه وتعديله."
                                }
                                is AiVideoResult.Failed -> {
                                    Toast.makeText(context, result.message, Toast.LENGTH_LONG).show()
                                }
                            }
                        }
                    }
                ) {
                    Text("توليد الآن")
                }
            },
            dismissButton = {
                TextButton(
                    enabled = !isGeneratingAi,
                    onClick = { showAiDialog = false }
                ) {
                    Text("إلغاء")
                }
            }
        )
    }

    // ── Merge dialog ─────────────────────────────────────────────────────────
    if (showMergeDialog) {
        AlertDialog(
            onDismissRequest = { if (!isMerging) showMergeDialog = false },
            title = { Text("دمج مقاطع الفيديو", fontWeight = FontWeight.Bold) },
            text = {
                Column(
                    modifier = Modifier.verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(
                            enabled = !isMerging,
                            onClick = { mergePicker.launch("video/*") },
                            modifier = Modifier.weight(1f)
                        ) {
                            Icon(Icons.Default.Add, contentDescription = null)
                            Spacer(Modifier.width(4.dp))
                            Text("إضافة مقاطع")
                        }
                        val current = selectedVideoUri
                        if (current != null) {
                            OutlinedButton(
                                enabled = !isMerging,
                                onClick = {
                                    mergeClips.add(MergeClip(current, "الفيديو الحالي", videoDurationMs))
                                }
                            ) {
                                Text("+ الحالي")
                            }
                        }
                    }
                    if (mergeClips.size < 2) {
                        Text(
                            "أضف مقطعين على الأقل. يتم الدمج بحسب الترتيب أدناه.",
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                    mergeClips.forEachIndexed { index, clip ->
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                (index + 1).toString() + ". " + clip.name + " (" + formatMs(clip.durationMs) + ")",
                                modifier = Modifier.weight(1f),
                                maxLines = 1,
                                style = MaterialTheme.typography.bodyMedium
                            )
                            IconButton(
                                enabled = !isMerging && index > 0,
                                onClick = {
                                    val c = mergeClips.removeAt(index)
                                    mergeClips.add(index - 1, c)
                                }
                            ) { Icon(Icons.Default.KeyboardArrowUp, contentDescription = "أعلى") }
                            IconButton(
                                enabled = !isMerging && index < mergeClips.size - 1,
                                onClick = {
                                    val c = mergeClips.removeAt(index)
                                    mergeClips.add(index + 1, c)
                                }
                            ) { Icon(Icons.Default.KeyboardArrowDown, contentDescription = "أسفل") }
                            IconButton(
                                enabled = !isMerging,
                                onClick = { mergeClips.removeAt(index) }
                            ) { Icon(Icons.Default.Delete, contentDescription = "حذف") }
                        }
                    }
                    Text("أبعاد الناتج", style = MaterialTheme.typography.bodySmall)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        MERGE_SIZES.forEach { sz ->
                            FilterChip(
                                selected = mergeSize == sz,
                                enabled = !isMerging,
                                onClick = { mergeSize = sz },
                                label = { Text(sz) }
                            )
                        }
                    }
                    Text(
                        "المدة الإجمالية: " + formatMs(mergeClips.sumOf { it.durationMs }),
                        style = MaterialTheme.typography.bodySmall
                    )
                    if (isMerging) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp)
                            Spacer(Modifier.width(10.dp))
                            Text("جاري دمج المقاطع...", style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }
            },
            confirmButton = {
                Button(
                    enabled = mergeClips.size >= 2 && !isMerging,
                    onClick = {
                        isMerging = true
                        statusMessage = ""
                        exoPlayer.pause()
                        mergeVideos(
                            context = context,
                            clips = mergeClips.toList(),
                            size = mergeSize,
                            onSuccess = { file ->
                                isMerging = false
                                selectedVideoUri = Uri.fromFile(file)
                                trimRange = 0f..1f
                                playbackSpeed = 1.0f
                                lastSavedUri = null
                                mergeClips.clear()
                                showMergeDialog = false
                                statusMessage = "تم دمج المقاطع! يمكنك الآن تعديل الفيديو الناتج وتصديره."
                            },
                            onError = { err ->
                                isMerging = false
                                statusMessage = "خطأ أثناء الدمج: " + err
                            }
                        )
                    }
                ) {
                    Text("دمج الآن")
                }
            },
            dismissButton = {
                TextButton(
                    enabled = !isMerging,
                    onClick = { showMergeDialog = false }
                ) {
                    Text("إغلاق")
                }
            }
        )
    }

    if (showStoryboard) {
        key(story) { StoryboardDialog(
            onSwitch = { id -> selectProject(context, id); story = loadStory(context) },
            story = story,
            quality = aiQuality,
            seconds = aiSeconds.toInt(),
            onDismiss = { showStoryboard = false },
            onMerge = { done ->
                mergeClips.clear()
                done.forEachIndexed { i, shot -> mergeClips.add(shotClip(context, shot, i + 1)) }
                mergeSize = story.aspect
                showStoryboard = false
                showMergeDialog = true
            },
            onFilm = { done, music ->
                showStoryboard = false
                statusMessage = "أدمج الفيلم..."
                isMerging = true
                scope.launch {
                val whole = done.mapIndexed { i, shot -> shotClip(context, shot, i + 1) }
                val clips = if (beatCut && music != null) cutOnBeats(context, music, done, whole) else whole
                val spots = if (squareFollow) findSubjects(context, clips) else emptyList()
                val synced = whole.indices.count { whole[it].durationMs != clips[it].durationMs }
                mergeVideos(
                    context = context,
                    clips = clips,
                    size = if (squareFollow) "1:1" else story.aspect,
                    follow = spots,
                    voice = if (story.voiceOver) voiceTrack(context, done, clips) else null,
                    fade = filmFade,
                    logo = story.logo,
                    title = story.title,
                    captions = done.map { it.caption },
                    onSuccess = { file ->
                        isMerging = false
                        selectedVideoUri = Uri.fromFile(file)
                        trimRange = 0f..1f
                        playbackSpeed = 1.0f
                        lastSavedUri = null
                        if (music != null) {
                            extraAudioUri = music
                            extraAudioName = "موسيقى AI"
                            extraAudioVolume = 0.25f
                        }
                        statusMessage = "الفيلم جاهز. راجعه ثم صدّره." +
                            (if (beatCut && music != null) " قطعات على الإيقاع: " + synced else "") +
                            (if (spots.isNotEmpty()) " مشاهد جرى تتبعها: " + spots.count { it.isNotEmpty() } + " من " + spots.size else "")
                    },
                    onError = { err ->
                        isMerging = false
                        statusMessage = "خطأ أثناء الدمج: " + err
                    }
                )
                }
            }
        ) }
    }

    if (showCreate) {
        AiCreateDialog(
            onStoryboard = { showCreate = false; showStoryboard = true },
            onDismiss = { showCreate = false },
            onVideo = { uri ->
                selectedVideoUri = uri
                trimRange = 0f..1f
                playbackSpeed = 1.0f
                lastSavedUri = null
                statusMessage = "تم إنشاء الفيديو من الصورة والصوت."
            },
            onMusic = { uri ->
                extraAudioUri = uri
                extraAudioName = "موسيقى AI"
                statusMessage = "الموسيقى جاهزة وأضيفت كمسار صوت؛ صدّر الفيديو لدمجها."
            }
        )
    }

    // ── Main layout ──────────────────────────────────────────────────────────
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Zevorix Video Studio", fontWeight = FontWeight.Bold) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "رجوع")
                    }
                },
                actions = {
                    TextButton(onClick = { showMergeDialog = true }) {
                        Icon(Icons.Default.MergeType, contentDescription = null)
                        Spacer(Modifier.width(4.dp))
                        Text("دمج")
                    }
                    TextButton(onClick = { showCreate = true }) { Text("إبداع") }
                    TextButton(onClick = { showAiDialog = true }) {
                        Icon(Icons.Default.AutoAwesome, contentDescription = null)
                        Spacer(Modifier.width(4.dp))
                        Text("توليد AI")
                    }
                }
            )
        },
        bottomBar = {
            if (selectedVideoUri != null) {
                Surface(tonalElevation = 3.dp) {
                    Column(modifier = Modifier.fillMaxWidth()) {
                        if (isExporting) {
                            LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                        }
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = 12.dp, vertical = 8.dp),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Button(
                                onClick = {
                                    val uri = selectedVideoUri ?: return@Button
                                    isExporting = true
                                    lastSavedUri = null
                                    statusMessage = "جاري معالجة وتصدير الفيديو..."
                                    exoPlayer.pause()
                                    exportEditedVideo(
                                        context = context,
                                        o = ExportOptions(
                                            sourceUri = uri,
                                            startMs = startMs,
                                            endMs = if (videoDurationMs > 0) endMs else 0L,
                                            speed = playbackSpeed,
                                            text = overlayText.trim(),
                                            textColor = textColor,
                                            textPos = textPos,
                                            removeOriginalAudio = removeOriginalAudio,
                                            extraAudioUri = extraAudioUri,
                                            extraAudioVolume = extraAudioVolume,
                                            flipHorizontal = flipHorizontal,
                                            aspect = aspect,
                                            cropToFill = cropToFill
                                        ),
                                        onSuccess = { savedPath, savedUri ->
                                            isExporting = false
                                            lastSavedUri = savedUri
                                            statusMessage = "تم الحفظ بنجاح في: " + savedPath
                                        },
                                        onError = { err ->
                                            isExporting = false
                                            statusMessage = "خطأ أثناء التصدير: " + err
                                        }
                                    )
                                },
                                enabled = !isExporting,
                                modifier = Modifier
                                    .weight(1f)
                                    .height(48.dp),
                                shape = RoundedCornerShape(14.dp)
                            ) {
                                if (isExporting) {
                                    CircularProgressIndicator(
                                        modifier = Modifier.size(20.dp),
                                        color = MaterialTheme.colorScheme.onPrimary,
                                        strokeWidth = 2.dp
                                    )
                                    Spacer(Modifier.width(8.dp))
                                    Text("جاري التصدير...")
                                } else {
                                    Icon(Icons.Default.DownloadDone, contentDescription = null)
                                    Spacer(Modifier.width(8.dp))
                                    Text("تصدير MP4", fontWeight = FontWeight.Bold)
                                }
                            }
                            if (lastSavedUri != null) {
                                OutlinedButton(
                                    onClick = {
                                        val u = lastSavedUri
                                        if (u != null) shareVideo(context, u)
                                    },
                                    modifier = Modifier.height(48.dp),
                                    shape = RoundedCornerShape(14.dp)
                                ) {
                                    Icon(Icons.Default.Share, contentDescription = null)
                                    Spacer(Modifier.width(6.dp))
                                    Text("مشاركة")
                                }
                            }
                        }
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(bottom = 6.dp),
                            horizontalArrangement = Arrangement.SpaceEvenly
                        ) {
                            ToolButton("قص", Icons.Default.ContentCut, activeTool == StudioTool.TRIM) {
                                activeTool = StudioTool.TRIM
                            }
                            ToolButton("سرعة", Icons.Default.Speed, activeTool == StudioTool.SPEED) {
                                activeTool = StudioTool.SPEED
                            }
                            ToolButton("نص", Icons.Default.TextFields, activeTool == StudioTool.TEXT) {
                                activeTool = StudioTool.TEXT
                            }
                            ToolButton("صوت", Icons.Default.MusicNote, activeTool == StudioTool.AUDIO) {
                                activeTool = StudioTool.AUDIO
                            }
                            ToolButton("أبعاد", Icons.Default.Crop, activeTool == StudioTool.CANVAS) {
                                activeTool = StudioTool.CANVAS
                            }
                            ToolButton("ترجمة", Icons.Default.Translate, activeTool == StudioTool.TRANSLATE) {
                                activeTool = StudioTool.TRANSLATE
                            }
                            ToolButton("دمج", Icons.Default.MergeType, false) {
                                showMergeDialog = true
                            }
                        }
                    }
                }
            }
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(horizontal = 16.dp, vertical = 12.dp)
                .verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            if (selectedVideoUri == null) {
                // Empty state
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(230.dp)
                        .clip(RoundedCornerShape(16.dp))
                        .background(MaterialTheme.colorScheme.surfaceVariant),
                    contentAlignment = Alignment.Center
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Icon(
                            Icons.Default.VideoLibrary,
                            contentDescription = null,
                            modifier = Modifier.size(48.dp),
                            tint = MaterialTheme.colorScheme.primary
                        )
                        Spacer(Modifier.height(8.dp))
                        Text("اختر فيديو من هاتفك أو ولّد مقطعاً بالذكاء الاصطناعي")
                    }
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Button(
                        onClick = { videoPicker.launch("video/*") },
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Icon(Icons.Default.FolderOpen, contentDescription = null)
                        Spacer(Modifier.width(6.dp))
                        Text("اختيار فيديو")
                    }
                    OutlinedButton(
                        onClick = { showAiDialog = true },
                        modifier = Modifier.weight(1f),
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Icon(Icons.Default.MovieFilter, contentDescription = null)
                        Spacer(Modifier.width(6.dp))
                        Text("مقطع AI جديد")
                    }
                }
                OutlinedButton(
                    onClick = { mergePicker.launch("video/*") },
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Icon(Icons.Default.MergeType, contentDescription = null)
                    Spacer(Modifier.width(6.dp))
                    Text("دمج عدة مقاطع فيديو")
                }
            } else {
                // 1) Live preview (trim loop, speed, flip, canvas, text overlay, mute)
                val ratio = aspectValue(aspect)
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(300.dp)
                        .clip(RoundedCornerShape(16.dp))
                        .background(Color.Black)
                        .clickable {
                            if (exoPlayer.isPlaying) exoPlayer.pause() else exoPlayer.play()
                        },
                    contentAlignment = Alignment.Center
                ) {
                    Box(
                        modifier = (if (ratio != null) Modifier.aspectRatio(ratio) else Modifier.fillMaxSize())
                            .background(Color.Black)
                    ) {
                        AndroidView(
                            factory = { ctx ->
                                PlayerView(ctx).apply {
                                    player = exoPlayer
                                    useController = false
                                }
                            },
                            update = { view ->
                                view.resizeMode =
                                    if (cropToFill && ratio != null) AspectRatioFrameLayout.RESIZE_MODE_ZOOM
                                    else AspectRatioFrameLayout.RESIZE_MODE_FIT
                            },
                            modifier = Modifier
                                .fillMaxSize()
                                .graphicsLayer { scaleX = if (flipHorizontal) -1f else 1f }
                        )
                        if (overlayText.isNotBlank()) {
                            Text(
                                text = overlayText,
                                color = Color(textColor),
                                fontSize = 22.sp,
                                fontWeight = FontWeight.Bold,
                                modifier = Modifier
                                    .align(
                                        when (textPos) {
                                            TextPos.TOP -> Alignment.TopCenter
                                            TextPos.MIDDLE -> Alignment.Center
                                            TextPos.BOTTOM -> Alignment.BottomCenter
                                        }
                                    )
                                    .padding(16.dp)
                            )
                        }
                    }
                }

                // 2) Transport row
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    IconButton(onClick = {
                        if (exoPlayer.isPlaying) exoPlayer.pause() else exoPlayer.play()
                    }) {
                        Icon(
                            if (isPlaying) Icons.Default.Pause else Icons.Default.PlayArrow,
                            contentDescription = "تشغيل / إيقاف"
                        )
                    }
                    Text(
                        formatMs(positionMs - startMs) + " / " + formatMs(selectedMs),
                        style = MaterialTheme.typography.bodyMedium
                    )
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        IconButton(onClick = { videoPicker.launch("video/*") }) {
                            Icon(Icons.Default.FolderOpen, contentDescription = "اختيار فيديو آخر")
                        }
                        IconButton(onClick = { showAiDialog = true }) {
                            Icon(Icons.Default.MovieFilter, contentDescription = "مقطع AI")
                        }
                    }
                }

                // 3) Active tool panel
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(14.dp)
                ) {
                    Column(
                        modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        when (activeTool) {
                            StudioTool.TRIM -> {
                                Text("قص الفيديو (Trim)", fontWeight = FontWeight.SemiBold)
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Text("البداية " + formatMs(startMs), style = MaterialTheme.typography.bodySmall)
                                    Text("المدة " + formatMs(selectedMs), style = MaterialTheme.typography.bodySmall)
                                    Text("النهاية " + formatMs(endMs), style = MaterialTheme.typography.bodySmall)
                                }
                                RangeSlider(
                                    value = trimRange,
                                    onValueChange = { range ->
                                        if (range.endInclusive - range.start >= 0.02f) {
                                            val movedStart =
                                                Math.abs(range.start - trimRange.start) >=
                                                    Math.abs(range.endInclusive - trimRange.endInclusive)
                                            trimRange = range
                                            if (videoDurationMs > 0) {
                                                val target = if (movedStart) range.start else range.endInclusive
                                                exoPlayer.seekTo((target * videoDurationMs).toLong())
                                            }
                                        }
                                    },
                                    valueRange = 0f..1f
                                )
                            }

                            StudioTool.SPEED -> {
                                Text("السرعة: " + playbackSpeed + "x", fontWeight = FontWeight.SemiBold)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    SPEED_OPTIONS.forEach { speed ->
                                        FilterChip(
                                            selected = playbackSpeed == speed,
                                            onClick = { playbackSpeed = speed },
                                            label = { Text(speed.toString() + "x") }
                                        )
                                    }
                                }
                                Text(
                                    "مدة الناتج بعد السرعة: " + formatMs(outputMs),
                                    style = MaterialTheme.typography.bodySmall
                                )
                            }

                            StudioTool.TEXT -> {
                                Text("نص على الفيديو", fontWeight = FontWeight.SemiBold)
                                OutlinedTextField(
                                    value = overlayText,
                                    onValueChange = { overlayText = it },
                                    label = { Text("اكتب النص (اختياري)") },
                                    leadingIcon = { Icon(Icons.Default.Title, contentDescription = null) },
                                    modifier = Modifier.fillMaxWidth(),
                                    singleLine = true,
                                    shape = RoundedCornerShape(12.dp)
                                )
                                Text("اللون", style = MaterialTheme.typography.bodySmall)
                                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                    TEXT_COLORS.forEach { option ->
                                        Box(
                                            modifier = Modifier
                                                .size(36.dp)
                                                .clip(CircleShape)
                                                .background(Color(option.argb))
                                                .border(
                                                    width = if (textColor == option.argb) 3.dp else 1.dp,
                                                    color = if (textColor == option.argb) MaterialTheme.colorScheme.primary
                                                    else MaterialTheme.colorScheme.outline,
                                                    shape = CircleShape
                                                )
                                                .clickable { textColor = option.argb }
                                        )
                                    }
                                }
                                Text("الموضع", style = MaterialTheme.typography.bodySmall)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    FilterChip(
                                        selected = textPos == TextPos.TOP,
                                        onClick = { textPos = TextPos.TOP },
                                        label = { Text("أعلى") }
                                    )
                                    FilterChip(
                                        selected = textPos == TextPos.MIDDLE,
                                        onClick = { textPos = TextPos.MIDDLE },
                                        label = { Text("وسط") }
                                    )
                                    FilterChip(
                                        selected = textPos == TextPos.BOTTOM,
                                        onClick = { textPos = TextPos.BOTTOM },
                                        label = { Text("أسفل") }
                                    )
                                }
                            }

                            StudioTool.AUDIO -> {
                                Text("الصوت", fontWeight = FontWeight.SemiBold)
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Text("كتم الصوت الأصلي للفيديو")
                                    Switch(
                                        checked = removeOriginalAudio,
                                        onCheckedChange = { removeOriginalAudio = it }
                                    )
                                }
                                if (extraAudioUri == null) {
                                    OutlinedButton(
                                        onClick = { audioPicker.launch("audio/*") },
                                        modifier = Modifier.fillMaxWidth(),
                                        shape = RoundedCornerShape(12.dp)
                                    ) {
                                        Icon(Icons.Default.MusicNote, contentDescription = null)
                                        Spacer(Modifier.width(6.dp))
                                        Text("إضافة ملف صوتي (Add Audio)")
                                    }
                                } else {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.SpaceBetween
                                    ) {
                                        Text(
                                            extraAudioName,
                                            modifier = Modifier.weight(1f),
                                            maxLines = 1,
                                            style = MaterialTheme.typography.bodyMedium
                                        )
                                        TextButton(onClick = {
                                            extraAudioUri = null
                                            extraAudioName = ""
                                        }) {
                                            Text("إزالة")
                                        }
                                    }
                                    Text(
                                        "مستوى الصوت المضاف: " + (extraAudioVolume * 100).toInt() + "%",
                                        style = MaterialTheme.typography.bodySmall
                                    )
                                    Slider(
                                        value = extraAudioVolume,
                                        onValueChange = { extraAudioVolume = it },
                                        valueRange = 0f..1f
                                    )
                                }
                            }

                            StudioTool.CANVAS -> {
                                Text("الأبعاد والقلب (Canvas & Flip)", fontWeight = FontWeight.SemiBold)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    FilterChip(
                                        selected = aspect == "original",
                                        onClick = { aspect = "original" },
                                        label = { Text("الأصلي") }
                                    )
                                    FilterChip(
                                        selected = aspect == "1:1",
                                        onClick = { aspect = "1:1" },
                                        label = { Text("1:1") }
                                    )
                                    FilterChip(
                                        selected = aspect == "9:16",
                                        onClick = { aspect = "9:16" },
                                        label = { Text("9:16") }
                                    )
                                    FilterChip(
                                        selected = aspect == "16:9",
                                        onClick = { aspect = "16:9" },
                                        label = { Text("16:9") }
                                    )
                                }
                                if (aspect != "original") {
                                    Row(
                                        modifier = Modifier.fillMaxWidth(),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.SpaceBetween
                                    ) {
                                        Text("ملء الإطار (قص الأطراف)")
                                        Switch(checked = cropToFill, onCheckedChange = { cropToFill = it })
                                    }
                                }
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        Icon(Icons.Default.Flip, contentDescription = null)
                                        Spacer(Modifier.width(8.dp))
                                        Text("قلب أفقي (Flip)")
                                    }
                                    Switch(checked = flipHorizontal, onCheckedChange = { flipHorizontal = it })
                                }
                            }

                            StudioTool.TRANSLATE -> {
                                Text("الترجمة والدبلجة بالذكاء الاصطناعي", fontWeight = FontWeight.SemiBold)
                                Text("نوع المخرجات", style = MaterialTheme.typography.bodySmall)
                                Row(
                                    modifier = Modifier.horizontalScroll(rememberScrollState()),
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    FilterChip(
                                        selected = trMode == "subtitles",
                                        onClick = { trMode = "subtitles" },
                                        label = { Text("ترجمة نصية") }
                                    )
                                    FilterChip(
                                        selected = trMode == "dub",
                                        onClick = { trMode = "dub" },
                                        label = { Text("دبلجة صوتية") }
                                    )
                                    FilterChip(
                                        selected = trMode == "both",
                                        onClick = { trMode = "both" },
                                        label = { Text("الاثنان معاً") }
                                    )
                                }
                                Text("اللغة المستهدفة", style = MaterialTheme.typography.bodySmall)
                                Row(
                                    modifier = Modifier.horizontalScroll(rememberScrollState()),
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    TARGET_LANGS.forEach { lang ->
                                        FilterChip(
                                            selected = trLang == lang.code,
                                            onClick = { trLang = lang.code },
                                            label = { Text(lang.label) }
                                        )
                                    }
                                }
                                if (trMode != "subtitles") {
                                    Text("صوت المعلّق", style = MaterialTheme.typography.bodySmall)
                                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                        FilterChip(
                                            selected = trVoice == "female",
                                            onClick = { trVoice = "female" },
                                            label = { Text("صوت أنثوي") }
                                        )
                                        FilterChip(
                                            selected = trVoice == "male",
                                            onClick = { trVoice = "male" },
                                            label = { Text("صوت ذكوري") }
                                        )
                                    }
                                    Text(
                                        "مستوى الصوت الأصلي في الخلفية: " + (trOriginalVolume * 100).toInt() + "%",
                                        style = MaterialTheme.typography.bodySmall
                                    )
                                    Slider(
                                        value = trOriginalVolume,
                                        onValueChange = { trOriginalVolume = it },
                                        valueRange = 0f..1f
                                    )
                                }
                                Text(
                                    "تتم المعالجة على الخادم للفيديو كاملاً (حتى 100MB) وقد تستهلك رصيداً. بعد الانتهاء يُفتح الناتج هنا لتكمل عليه القص والتصدير.",
                                    style = MaterialTheme.typography.bodySmall
                                )
                                if (isTranslating) {
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp)
                                        Spacer(Modifier.width(10.dp))
                                        Text("جاري الترجمة، قد يستغرق عدة دقائق...", style = MaterialTheme.typography.bodySmall)
                                    }
                                }
                                Button(
                                    enabled = !isTranslating && !isExporting,
                                    modifier = Modifier.fillMaxWidth(),
                                    shape = RoundedCornerShape(12.dp),
                                    onClick = {
                                        val src = selectedVideoUri ?: return@Button
                                        isTranslating = true
                                        statusMessage = ""
                                        exoPlayer.pause()
                                        scope.launch {
                                            val result = requestTranslatedVideo(
                                                context = context,
                                                sourceUri = src,
                                                mode = trMode,
                                                targetLang = trLang,
                                                voice = trVoice,
                                                originalVolume = trOriginalVolume
                                            )
                                            isTranslating = false
                                            when (result) {
                                                is AiVideoResult.Ready -> {
                                                    selectedVideoUri = result.uri
                                                    trimRange = 0f..1f
                                                    playbackSpeed = 1.0f
                                                    lastSavedUri = null
                                                    statusMessage = "تمت الترجمة بنجاح! راجع النتيجة ثم صدّرها."
                                                }
                                                is AiVideoResult.Failed -> {
                                                    statusMessage = "خطأ أثناء الترجمة: " + result.message
                                                    Toast.makeText(context, result.message, Toast.LENGTH_LONG).show()
                                                }
                                            }
                                        }
                                    }
                                ) {
                                    Icon(Icons.Default.Translate, contentDescription = null)
                                    Spacer(Modifier.width(8.dp))
                                    Text("ابدأ الترجمة / الدبلجة", fontWeight = FontWeight.Bold)
                                }
                            }
                        }
                    }
                }
            }

            if (statusMessage.isNotEmpty()) {
                Text(
                    text = statusMessage,
                    color = if (statusMessage.contains("خطأ")) MaterialTheme.colorScheme.error
                    else MaterialTheme.colorScheme.primary,
                    style = MaterialTheme.typography.bodyMedium
                )
            }
        }
    }
}

private class Shot(startImage: Uri? = null) {
    var prompt by mutableStateOf("")
    var image by mutableStateOf(startImage)
    var video by mutableStateOf<Uri?>(null)
    var trimStart by mutableFloatStateOf(0f)
    var trimEnd by mutableFloatStateOf(1f)
    var camera by mutableStateOf("")
    var caption by mutableStateOf("")
    var jobId by mutableStateOf("")
    val takes = mutableStateListOf<Uri>()

    /** A new video never overwrites a paid one: the old one becomes a previous take. */
    fun accept(uri: Uri) {
        video?.let { takes.add(it) }
        video = uri
        trimStart = 0f
        trimEnd = 1f
        jobId = ""
    }
    var narration by mutableStateOf("")
    var voice by mutableStateOf<Uri?>(null)
    var endImage by mutableStateOf<Uri?>(null)
    var continuation by mutableStateOf(false) // start image is the previous shot's last frame
}

/** A saved character, place or product, shared by all projects and called as @name. */
private data class Ingredient(val name: String, val note: String, val file: String)

private fun ingredientDir(context: Context) = File(context.filesDir, "ingredients").apply { mkdirs() }

private fun loadIngredients(context: Context): List<Ingredient> = try {
    val a = org.json.JSONArray(File(ingredientDir(context), "list.json").readText())
    (0 until a.length()).map { a.getJSONObject(it) }
        .map { Ingredient(it.getString("name"), it.optString("note"), it.getString("file")) }
} catch (e: Exception) { emptyList() }

private fun saveIngredients(context: Context, items: List<Ingredient>) {
    val a = org.json.JSONArray()
    items.forEach { a.put(JSONObject().put("name", it.name).put("note", it.note).put("file", it.file)) }
    File(ingredientDir(context), "list.json").writeText(a.toString())
}

private fun mentioned(prompt: String, items: List<Ingredient>) = items.filter {
    Regex("@" + Regex.escape(it.name) + "(?![\\p{L}\\p{N}_])").containsMatchIn(prompt)
}

@Composable
private fun IngredientLibrary(enabled: Boolean, items: androidx.compose.runtime.snapshots.SnapshotStateList<Ingredient>) {
    val context = androidx.compose.ui.platform.LocalContext.current
    var name by remember { mutableStateOf("") }
    var note by remember { mutableStateOf("") }
    val pick = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        val clean = name.trim()
        if (uri != null && clean.isNotEmpty() && items.none { it.name == clean }) {
            val file = "ing_" + System.currentTimeMillis() + ".jpg"
            try {
                context.contentResolver.openInputStream(uri)!!.use { i ->
                    File(ingredientDir(context), file).outputStream().use { i.copyTo(it) }
                }
                items.add(Ingredient(clean, note.trim(), file))
                saveIngredients(context, items)
                name = ""; note = ""
            } catch (e: java.io.IOException) {
                android.util.Log.w("Storyboard", "ingredient not saved", e)
            }
        }
    }
    Text("مكتبة المكوّنات (اكتب @الاسم في وصف المشهد، حتى 3)", fontWeight = FontWeight.SemiBold)
    items.toList().forEach { item ->
        TextButton(enabled = enabled, onClick = {
            items.remove(item); saveIngredients(context, items); File(ingredientDir(context), item.file).delete()
        }) { Text("@" + item.name + "  ✕") }
    }
    OutlinedTextField(value = name, onValueChange = { name = it.filter { c -> c.isLetterOrDigit() || c == '_' }.take(20) },
        enabled = enabled, label = { Text("اسم المكوّن") }, modifier = Modifier.fillMaxWidth())
    OutlinedTextField(value = note, onValueChange = { note = it.take(60) },
        enabled = enabled, label = { Text("وصف قصير") }, modifier = Modifier.fillMaxWidth())
    TextButton(enabled = enabled && name.isNotBlank() && items.none { it.name == name }, onClick = { pick.launch("image/*") }) {
        Text("اختر صورة وأضف")
    }
}

private class Story {
    var idea by mutableStateOf("")
    val refs = mutableStateListOf<Uri>()
    var aspect by mutableStateOf("9:16")
    var heroLook by mutableStateOf("")
    var music by mutableStateOf("")
    var voiceOver by mutableStateOf(true)
    var logo by mutableStateOf<Uri?>(null)
    var title by mutableStateOf("") // animated opening title of the film
    val chat = mutableStateListOf<Pair<Boolean, String>>() // talk with the director; true = the user
    var asked by mutableStateOf<List<Shot>>(emptyList()) // shots the director proposes to generate, not saved
    var mergeAsked by mutableStateOf(false) // the director proposes to merge the film, not saved
    var style by mutableStateOf("")
    var musicFile by mutableStateOf<Uri?>(null)
    val shots = mutableStateListOf(Shot())
    val removed = mutableStateListOf<Uri>() // videos of shots deleted by a plan edit; kept in the media library
}

// ── Project persistence: media lives in filesDir (cacheDir can be wiped), text in project.json ──
// ── Projects: the first one lives in the root folder (where older saves are), others in subfolders ──
private fun storyRoot(context: Context) = File(context.filesDir, "storyboard").apply { mkdirs() }

private fun currentProject(context: Context): String =
    context.getSharedPreferences("storyboard", Context.MODE_PRIVATE).getString("current", "").orEmpty()

private fun selectProject(context: Context, id: String) {
    context.getSharedPreferences("storyboard", Context.MODE_PRIVATE).edit().putString("current", id).apply()
}

private fun projectDir(context: Context, id: String) =
    (if (id.isEmpty()) storyRoot(context) else File(storyRoot(context), id)).apply { mkdirs() }

private fun storyDir(context: Context) = projectDir(context, currentProject(context))

private fun listProjects(context: Context): List<Pair<String, String>> {
    val ids = listOf("") + storyRoot(context).listFiles().orEmpty().filter { it.isDirectory }.map { it.name }.sorted()
    return ids.mapIndexed { i, id ->
        val idea = try {
            JSONObject(File(projectDir(context, id), "project.json").readText()).optString("idea")
        } catch (e: java.io.IOException) {
            ""
        } catch (e: org.json.JSONException) {
            ""
        }
        id to (idea.take(30).ifBlank { "مشروع " + (i + 1) })
    }
}

/** Removes only the files of this project; the root folder also holds the other projects. */
private fun deleteProject(context: Context, id: String) {
    projectDir(context, id).listFiles()?.filter { it.isFile }?.forEach { it.delete() }
    if (id.isNotEmpty()) File(storyRoot(context), id).delete()
}

/** Moves our own cache files (fast), copies picked content. Returns the original uri if that fails. */
private fun keep(context: Context, uri: Uri): Uri = try {
    val dir = storyDir(context)
    val ext = android.webkit.MimeTypeMap.getSingleton().getExtensionFromMimeType(context.contentResolver.getType(uri))
        ?: uri.lastPathSegment.orEmpty().substringAfterLast('.', "bin")
    val out = File(dir, java.util.UUID.randomUUID().toString() + "." + ext)
    val own = if (uri.scheme == "file") File(uri.path!!) else null
    if (own?.parentFile == dir) uri
    else if (own != null && own.parentFile == context.cacheDir && own.renameTo(out)) Uri.fromFile(out)
    else {
        context.contentResolver.openInputStream(uri)!!.use { i -> out.outputStream().use { i.copyTo(it) } }
        Uri.fromFile(out)
    }
} catch (e: Exception) {
    uri
}

private fun storyJson(story: Story): String {
    fun name(uri: Uri?) = uri?.lastPathSegment.orEmpty()
    val shots = org.json.JSONArray()
    story.shots.forEach {
        shots.put(JSONObject().put("prompt", it.prompt).put("camera", it.camera).put("caption", it.caption).put("cont", it.continuation).put("job", it.jobId).put("narration", it.narration).put("voice", name(it.voice))
            .put("takes", org.json.JSONArray(it.takes.map { t -> name(t) }))
            .put("image", name(it.image)).put("end", name(it.endImage)).put("video", name(it.video))
            .put("in", it.trimStart.toDouble()).put("out", it.trimEnd.toDouble()))
    }
    return JSONObject().put("idea", story.idea).put("look", story.heroLook)
        .put("music", story.music).put("logo", name(story.logo)).put("title", story.title).put("chat", org.json.JSONArray(story.chat.map { JSONObject().put("u", it.first).put("t", it.second) })).put("voiceOver", story.voiceOver).put("style", story.style).put("musicFile", name(story.musicFile)).put("aspect", story.aspect)
        .put("refs", org.json.JSONArray(story.refs.map { name(it) })).put("shots", shots)
        .put("removed", org.json.JSONArray(story.removed.map { name(it) })).toString()
}

private fun saveStory(context: Context, project: String, json: String) {
    try {
        val tmp = File(projectDir(context, project), "project.tmp")
        tmp.writeText(json)
        tmp.renameTo(File(projectDir(context, project), "project.json"))
    } catch (e: java.io.IOException) {
        android.util.Log.w("Storyboard", "save failed", e)
    }
}

private fun loadStory(context: Context): Story {
    val story = Story()
    val dir = storyDir(context)
    val saved = File(dir, "project.json")
    if (!saved.exists()) return story
    try {
        val json = JSONObject(saved.readText())
        fun uri(name: String) = File(dir, name).takeIf { name.isNotEmpty() && it.isFile }?.let { Uri.fromFile(it) }
        story.idea = json.optString("idea")
        story.heroLook = json.optString("look")
        story.music = json.optString("music")
        story.voiceOver = json.optBoolean("voiceOver", true)
        story.logo = uri(json.optString("logo"))
        story.title = json.optString("title")
        json.optJSONArray("chat")?.let { old ->
            for (i in 0 until old.length()) old.getJSONObject(i).let { story.chat.add(it.optBoolean("u") to it.optString("t")) }
        }
        story.style = json.optString("style")
        story.musicFile = uri(json.optString("musicFile"))
        story.aspect = json.optString("aspect", "9:16")
        val refs = json.getJSONArray("refs")
        for (i in 0 until refs.length()) uri(refs.getString(i))?.let { story.refs.add(it) }
        json.optJSONArray("removed")?.let { old -> for (i in 0 until old.length()) uri(old.getString(i))?.let { story.removed.add(it) } }
        val shots = json.getJSONArray("shots")
        if (shots.length() > 0) story.shots.clear()
        for (i in 0 until shots.length()) {
            val s = shots.getJSONObject(i)
            story.shots.add(Shot(uri(s.optString("image"))).apply {
                prompt = s.optString("prompt")
                camera = s.optString("camera")
                caption = s.optString("caption")
                jobId = s.optString("job")
                narration = s.optString("narration")
                voice = uri(s.optString("voice"))
                s.optJSONArray("takes")?.let { list -> for (t in 0 until list.length()) uri(list.getString(t))?.let { takes.add(it) } }
                endImage = uri(s.optString("end"))
                video = uri(s.optString("video"))
                continuation = s.optBoolean("cont")
                trimStart = s.optDouble("in", 0.0).toFloat()
                trimEnd = s.optDouble("out", 1.0).toFloat()
            })
        }
        // Remove media that the project no longer uses.
        val used = (listOfNotNull(story.musicFile) + story.refs + story.shots.flatMap { listOfNotNull(it.image, it.endImage, it.video, it.voice) + it.takes })
            .mapNotNull { it.lastPathSegment }.toSet()
        dir.listFiles()?.filter { it.isFile && it.name != "project.json" && it.name !in used }?.forEach { it.delete() }
    } catch (e: org.json.JSONException) {
        saved.renameTo(File(dir, "project.broken"))
    }
    return story
}

private fun readPicture(context: Context, uri: Uri): android.graphics.Bitmap? = try {
    val bounds = android.graphics.BitmapFactory.Options().apply { inJustDecodeBounds = true }
    context.contentResolver.openInputStream(uri)!!.use { android.graphics.BitmapFactory.decodeStream(it, null, bounds) }
    var sample = 1
    while (maxOf(bounds.outWidth, bounds.outHeight) / sample > 1600) sample *= 2
    val opts = android.graphics.BitmapFactory.Options().apply { inSampleSize = sample }
    context.contentResolver.openInputStream(uri)!!.use { android.graphics.BitmapFactory.decodeStream(it, null, opts) }
} catch (e: Exception) { null }

/** Sends the picture to the image editor, then keeps only the selected box from the answer. */
private suspend fun editPicture(context: Context, source: android.graphics.Bitmap, order: String,
    box: android.graphics.RectF?): Pair<Uri?, String> = withContext(Dispatchers.IO) {
    try {
        val bytes = java.io.ByteArrayOutputStream()
        source.compress(android.graphics.Bitmap.CompressFormat.JPEG, 92, bytes)
        val area = if (box == null) "" else ". Change only the area from " + (box.left * 100).toInt() + "% to " +
            (box.right * 100).toInt() + "% of the width and from " + (box.top * 100).toInt() + "% to " +
            (box.bottom * 100).toInt() + "% of the height. Keep framing and everything else identical."
        val body = JSONObject().put("deviceId", studioDeviceId(context))
            .put("licenseKey", studioLicenseKey().ifBlank { "FREE_MODE" })
            .put("prompt", order + area).put("mime", "image/jpeg")
            .put("image", android.util.Base64.encodeToString(bytes.toByteArray(), android.util.Base64.NO_WRAP))
            .toString().toRequestBody("application/json; charset=utf-8".toMediaType())
        studioHttp.newCall(Request.Builder().url(videoApiUrl("ai/image-edit")).post(body).build()).execute().use { resp ->
            if (!resp.isSuccessful) return@use null to httpErrorMessage(resp.code)
            val raw = android.util.Base64.decode(JSONObject(resp.body?.string().orEmpty()).getString("image"), android.util.Base64.DEFAULT)
            val answer = android.graphics.BitmapFactory.decodeByteArray(raw, 0, raw.size)
                ?: return@use null to "الصورة المستلمة تالفة"
            val out = source.copy(android.graphics.Bitmap.Config.ARGB_8888, true)
            val w = out.width; val h = out.height
            val full = android.graphics.Bitmap.createScaledBitmap(answer, w, h, true)
            val part = if (box == null) android.graphics.Rect(0, 0, w, h) else android.graphics.Rect(
                (box.left * w).toInt(), (box.top * h).toInt(), (box.right * w).toInt(), (box.bottom * h).toInt())
            android.graphics.Canvas(out).drawBitmap(full, part, part, null)
            val file = File(storyDir(context), java.util.UUID.randomUUID().toString() + ".jpg")
            file.outputStream().use { out.compress(android.graphics.Bitmap.CompressFormat.JPEG, 94, it) }
            Uri.fromFile(file) to ""
        }
    } catch (e: java.io.IOException) {
        null to "تعذر الاتصال بالخادم"
    } catch (e: org.json.JSONException) {
        null to "لم تصل الصورة المعدلة"
    } catch (e: IllegalArgumentException) {
        null to "تعذر تعديل الصورة"
    }
}

@Composable
private fun PictureEditor(shot: Shot, onDismiss: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val history = remember { mutableStateListOf<Uri>() }
    var order by remember { mutableStateOf("") }
    var box by remember { mutableStateOf<android.graphics.RectF?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf("") }
    val picture = remember(shot.image) { shot.image?.let { readPicture(context, it) } } ?: return
    val ratio = picture.width.toFloat() / picture.height
    AlertDialog(
        onDismissRequest = { if (!busy) onDismiss() },
        title = { Text("محرر الصورة: اسحب لتحديد منطقة") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                Box(Modifier.heightIn(max = 320.dp).aspectRatio(ratio, ratio < 1f)) {
                    androidx.compose.foundation.Image(picture.asImageBitmap(), null, Modifier.matchParentSize())
                    androidx.compose.foundation.Canvas(Modifier.matchParentSize().pointerInput(Unit) {
                        var x = 0f
                        var y = 0f
                        var from = androidx.compose.ui.geometry.Offset.Zero
                        detectDragGestures(onDragStart = { from = it; x = it.x; y = it.y }) { change, drag ->
                            change.consume()
                            x += drag.x; y += drag.y
                            val w = size.width.toFloat(); val h = size.height.toFloat()
                            box = android.graphics.RectF(
                                (minOf(from.x, x) / w).coerceIn(0f, 1f), (minOf(from.y, y) / h).coerceIn(0f, 1f),
                                (maxOf(from.x, x) / w).coerceIn(0f, 1f), (maxOf(from.y, y) / h).coerceIn(0f, 1f))
                        }
                    }) {
                        box?.let { b ->
                            drawRect(androidx.compose.ui.graphics.Color.Yellow,
                                androidx.compose.ui.geometry.Offset(b.left * size.width, b.top * size.height),
                                androidx.compose.ui.geometry.Size(b.width() * size.width, b.height() * size.height),
                                style = androidx.compose.ui.graphics.drawscope.Stroke(3.dp.toPx()))
                        }
                    }
                }
                OutlinedTextField(value = order, onValueChange = { order = it.take(500) }, enabled = !busy,
                    label = { Text("مثل: أزل هذا الرجل") })
                Row {
                    TextButton(enabled = !busy && box != null, onClick = { box = null }) { Text("كل الصورة") }
                    TextButton(enabled = !busy && history.isNotEmpty(), onClick = {
                        shot.image = history.removeAt(history.lastIndex)
                    }) { Text("تراجع") }
                }
                if (busy) LinearProgressIndicator()
                if (error.isNotEmpty()) Text(error, color = MaterialTheme.colorScheme.error)
            }
        },
        confirmButton = {
            TextButton(enabled = !busy && order.trim().length >= 3, onClick = {
                busy = true; error = ""
                val before = shot.image
                scope.launch {
                    val (uri, message) = editPicture(context, picture, order.trim(), box)
                    if (uri != null) {
                        before?.let { history.add(it) }
                        shot.image = uri; shot.continuation = false; box = null
                    } else error = message
                    busy = false
                }
            }) { Text("عدّل (نقطتان)") }
        },
        dismissButton = { TextButton(enabled = !busy, onClick = onDismiss) { Text("تم") } }
    )
}

private data class Media(val file: File, val video: Boolean, val text: String)

/** Flat JSON of name to value, kept outside the project folders. */
private fun readMap(context: Context, name: String): Map<String, String> = try {
    val o = JSONObject(File(context.filesDir, name).readText())
    o.keys().asSequence().associateWith { o.getString(it) }
} catch (e: Exception) { emptyMap() }

private fun writeMap(context: Context, name: String, map: Map<String, String>) {
    File(context.filesDir, name).writeText(JSONObject(map).toString())
}

private fun allMedia(context: Context): List<Media> = listProjects(context).flatMap { (id, title) ->
    val dir = projectDir(context, id)
    try {
        val json = JSONObject(File(dir, "project.json").readText())
        val shots = json.getJSONArray("shots")
        val removed = json.optJSONArray("removed")
        val deleted = (0 until (removed?.length() ?: 0)).map { File(dir, removed!!.getString(it)) }
            .filter { it.isFile }.map { Media(it, true, title) }
        deleted + (0 until shots.length()).flatMap { i ->
            val shot = shots.getJSONObject(i)
            val takes = shot.optJSONArray("takes")
            val videos = listOf(shot.optString("video")) +
                (0 until (takes?.length() ?: 0)).map { takes!!.getString(it) }
            val text = title + " · " + shot.optString("prompt")
            (videos.map { it to true } + (shot.optString("image") to false))
                .filter { it.first.isNotEmpty() && File(dir, it.first).isFile }
                .map { Media(File(dir, it.first), it.second, text) }
        }
    } catch (e: Exception) { emptyList<Media>() }
}

@Composable
private fun MediaLibrary(onUse: (Media) -> Unit, onDismiss: () -> Unit) {
    val context = LocalContext.current
    val media = remember { allMedia(context) }
    var groups by remember { mutableStateOf(readMap(context, "collections.json")) }
    var search by remember { mutableStateOf("") }
    var group by remember { mutableStateOf("") }
    val shown = media.filter {
        (group.isEmpty() || groups[it.file.name] == group) &&
            (it.text + " " + groups[it.file.name].orEmpty()).contains(search.trim(), ignoreCase = true)
    }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("مكتبة الوسائط") },
        text = {
            Column {
                OutlinedTextField(value = search, onValueChange = { search = it }, label = { Text("بحث") })
                Row(Modifier.horizontalScroll(rememberScrollState())) {
                    groups.values.distinct().forEach { g ->
                        FilterChip(selected = group == g, onClick = { group = if (group == g) "" else g }, label = { Text(g) })
                    }
                }
                androidx.compose.foundation.lazy.LazyColumn(Modifier.heightIn(max = 320.dp)) {
                    items(shown.size) { index ->
                        val item = shown[index]
                        val uri = Uri.fromFile(item.file)
                        var name by remember(item.file) { mutableStateOf(groups[item.file.name].orEmpty()) }
                        if (item.video) Thumbnail(uri, false, "فيديو") { onUse(item) }
                        else remember(item.file) { readPicture(context, uri) }?.let {
                            androidx.compose.foundation.Image(it.asImageBitmap(), null, Modifier.size(96.dp))
                        }
                        Text(item.text, maxLines = 2)
                        OutlinedTextField(value = name, onValueChange = { name = it.take(30) }, label = { Text("المجموعة") })
                        Row {
                            TextButton(onClick = {
                                groups = if (name.isBlank()) groups - item.file.name else groups + (item.file.name to name.trim())
                                writeMap(context, "collections.json", groups)
                            }) { Text("حفظ المجموعة") }
                            TextButton(onClick = { onUse(item) }) { Text("أضف للمشروع") }
                        }
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("إغلاق") } }
    )
}

/** A custom tool is a saved instruction that the director applies to any idea. */
@Composable
private fun ToolsDialog(idea: String, onRun: (String) -> Unit, onDismiss: () -> Unit) {
    val context = LocalContext.current
    var tools by remember { mutableStateOf(readMap(context, "tools.json")) }
    var name by remember { mutableStateOf("") }
    var rule by remember { mutableStateOf("") }
    fun save(next: Map<String, String>) { tools = next; writeMap(context, "tools.json", next) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("أدواتي") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                if (idea.isBlank()) Text("اكتب فكرة الفيديو أولاً لتشغيل أداة.")
                tools.forEach { (title, saved) ->
                    Row {
                        TextButton(enabled = idea.isNotBlank(), onClick = { onRun(saved) }) { Text("▶ " + title) }
                        TextButton(onClick = { name = title; rule = saved }) { Text("تعديل") }
                        TextButton(onClick = { save(tools - title) }) { Text("✕") }
                    }
                }
                OutlinedTextField(value = name, onValueChange = { name = it.take(30) }, label = { Text("اسم الأداة") })
                OutlinedTextField(value = rule, onValueChange = { rule = it.take(600) },
                    label = { Text("ماذا تفعل؟ مثل: إعلان منتج ينتهي بلقطة قريبة") })
                TextButton(enabled = name.isNotBlank() && rule.isNotBlank(), onClick = {
                    save(tools + (name.trim() to rule.trim())); name = ""; rule = ""
                }) { Text("احفظ الأداة") }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("إغلاق") } }
    )
}

/** Camera moves are words added to the prompt: label to text. */
private val CAMERA_MOVES = listOf(
    "تقريب" to "camera slowly zooms in", "إبعاد" to "camera slowly zooms out",
    "دوران" to "camera orbits around the subject", "يمين" to "camera pans right",
    "يسار" to "camera pans left", "ثابتة" to "static camera"
)

/** One visual style for the whole project: label to the words added to every prompt. */
private val STYLES = listOf(
    "بلا" to "", "أنمي" to "2D anime style, cel shading, clean line art",
    "ثلاثي الأبعاد" to "3D animated film style", "كرتون" to "flat 2D cartoon style",
    "واقعي" to "photorealistic, cinematic lighting"
)

private fun shotPrompt(story: Story, shot: Shot, used: List<Ingredient>): String {
    val look = story.heroLook.trim()
    val extra = ((used.joinToString("") { ". " + it.name + ": " + it.note } + if (look.isEmpty()) "" else ". Main character: " + look) +
        (if (shot.camera.isEmpty()) "" else ". " + shot.camera) +
        (if (story.style.isEmpty()) "" else ". " + story.style)).take(300)
    return shot.prompt.trim().replace("@", "").take(440 - extra.length) + extra
}

/** Pictures the director should see: ingredients named in the idea first, then project references, at most 3. */
private fun directorImages(context: Context, story: Story): List<Pair<String, Uri>> =
    (mentioned(story.idea, loadIngredients(context)).map { ("@" + it.name) to Uri.fromFile(File(ingredientDir(context), it.file)) } +
        story.refs.map { "reference" to it }).take(3)

/** Shrinks each picture to 1024 px JPEG; unreadable ones are skipped. Returns the attachments and their labels. */
private fun directorAttachments(context: Context, images: List<Pair<String, Uri>>): Pair<org.json.JSONArray, String> {
    val files = org.json.JSONArray()
    val labels = mutableListOf<String>()
    for ((label, uri) in images) {
        val picture = readPicture(context, uri) ?: continue
        val scale = minOf(1f, 1024f / maxOf(picture.width, picture.height))
        val small = android.graphics.Bitmap.createScaledBitmap(picture,
            maxOf(1, (picture.width * scale).toInt()), maxOf(1, (picture.height * scale).toInt()), true)
        val bytes = java.io.ByteArrayOutputStream()
        small.compress(android.graphics.Bitmap.CompressFormat.JPEG, 80, bytes)
        labels.add("image " + (files.length() + 1) + " = " + label)
        files.put(JSONObject().put("name", "ref" + files.length() + ".jpg").put("mime", "image/jpeg")
            .put("data", android.util.Base64.encodeToString(bytes.toByteArray(), android.util.Base64.NO_WRAP)))
    }
    val note = if (labels.isEmpty()) "" else " Attached pictures: " + labels.joinToString(", ") +
        ". Base characters, products and places on what they show. When a shot uses a picture labelled @name, write that @name in the shot text."
    return files to note
}

/** The director: asks the chat model to cut an idea into shot descriptions. */
private suspend fun planShots(context: Context, idea: String, count: Int,
    images: List<Pair<String, Uri>>): Pair<List<String>, String> {
    val device = studioDeviceId(context)
    return try {
        withContext(Dispatchers.IO) {
            val (files, note) = directorAttachments(context, images)
            val system = "You are a film director. Cut the user's idea into exactly " + count +
                " consecutive video shots. Reply with only a JSON array of strings, each under 250 characters, " +
                "in the user's language, describing what is seen."
            val json = JSONObject()
                .put("deviceId", device)
                .put("licenseKey", studioLicenseKey().ifBlank { "FREE_MODE" })
                .put("systemPrompt", system + note).put("attachments", files)
                .put("messages", org.json.JSONArray().put(JSONObject().put("role", "user").put("content", idea)))
            val body = json.toString().toRequestBody("application/json; charset=utf-8".toMediaType())
            studioHttp.newCall(Request.Builder().url(videoApiUrl("ai/chat")).post(body).build()).execute().use { resp ->
                if (!resp.isSuccessful) return@use emptyList<String>() to httpErrorMessage(resp.code)
                val text = JSONObject(resp.body?.string().orEmpty()).optString("text")
                val array = org.json.JSONArray(text.substring(text.indexOf('['), text.lastIndexOf(']') + 1))
                (0 until minOf(array.length(), count)).map { array.getString(it) } to ""
            }
        }
    } catch (e: java.io.IOException) {
        emptyList<String>() to "تعذر الاتصال بالخادم"
    } catch (e: org.json.JSONException) {
        emptyList<String>() to "رد المخرج غير مفهوم، أعد المحاولة"
    } catch (e: IndexOutOfBoundsException) {
        emptyList<String>() to "رد المخرج غير مفهوم، أعد المحاولة"
    }
}

/** The last picture of a finished shot, used as the first picture of the next one. */
private suspend fun lastFrame(context: Context, video: Uri): Uri? = withContext(Dispatchers.IO) {
    val retriever = MediaMetadataRetriever()
    try {
        retriever.setDataSource(context, video)
        val ms = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L
        val frame = retriever.getFrameAtTime(maxOf(0L, ms - 50) * 1000, MediaMetadataRetriever.OPTION_CLOSEST)
            ?: return@withContext null
        val out = File(context.cacheDir, "frame_" + System.currentTimeMillis() + ".jpg")
        out.outputStream().use { frame.compress(android.graphics.Bitmap.CompressFormat.JPEG, 92, it) }
        Uri.fromFile(out)
    } catch (e: Exception) {
        null
    } finally {
        retriever.release()
    }
}

private fun clipped(uri: Uri, startMs: Long, endMs: Long): MediaItem = MediaItem.Builder().setUri(uri)
    .setClippingConfiguration(MediaItem.ClippingConfiguration.Builder()
        .setStartPositionMs(startMs).setEndPositionMs(endMs).build())
    .build()

/** A clip with its trim applied; an untouched or unreadable clip is used whole. */
private fun shotClip(context: Context, shot: Shot, number: Int): MergeClip {
    val uri = shot.video!!
    val total = mediaDurationMs(context, uri)
    val start = (total * shot.trimStart).toLong()
    val end = if (shot.trimEnd >= 1f || total <= 0L) androidx.media3.common.C.TIME_END_OF_SOURCE else (total * shot.trimEnd).toLong()
    val length = (if (end == androidx.media3.common.C.TIME_END_OF_SOURCE) total else end) - start
    return MergeClip(uri, "مشهد " + number, length, start, end).also { it.caption = shot.caption }
}

@Composable
private fun Thumbnail(video: Uri, selected: Boolean, label: String, onClick: () -> Unit) {
    val context = LocalContext.current
    val picture by produceState<android.graphics.Bitmap?>(null, video) {
        value = withContext(Dispatchers.IO) {
            val r = MediaMetadataRetriever()
            try {
                r.setDataSource(context, video)
                r.getFrameAtTime(0)?.let { android.graphics.Bitmap.createScaledBitmap(it, 160, 160 * it.height / it.width, true) }
            } catch (e: Exception) {
                null
            } finally {
                r.release()
            }
        }
    }
    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.clickable(onClick = onClick)) {
        Box(Modifier.size(72.dp).clip(RoundedCornerShape(8.dp)).background(Color.DarkGray)
            .border(2.dp, if (selected) MaterialTheme.colorScheme.primary else Color.Transparent, RoundedCornerShape(8.dp))) {
            picture?.let {
                androidx.compose.foundation.Image(it.asImageBitmap(), label, Modifier.fillMaxSize(),
                    contentScale = androidx.compose.ui.layout.ContentScale.Crop)
            }
        }
        Text(label, style = MaterialTheme.typography.labelSmall)
    }
}

@OptIn(UnstableApi::class)
@Composable
private fun ClipEditor(shot: Shot) {
    val context = LocalContext.current
    val video = shot.video ?: return
    val total = remember(video) { mediaDurationMs(context, video) }
    val player = remember(video) { ExoPlayer.Builder(context).build().apply { repeatMode = Player.REPEAT_MODE_ONE } }
    var range by remember(shot, video) { mutableStateOf(shot.trimStart..shot.trimEnd) }
    DisposableEffect(player) { onDispose { player.release() } }
    LaunchedEffect(player, shot.trimStart, shot.trimEnd) {
        if (total > 0L) {
            player.setMediaItem(clipped(video, (total * shot.trimStart).toLong(), (total * shot.trimEnd).toLong()))
            player.prepare()
        }
    }
    key(player) {
        AndroidView(factory = { PlayerView(it).apply { this.player = player } }, modifier = Modifier.fillMaxWidth().height(220.dp))
    }
    RangeSlider(
        value = range,
        onValueChange = { range = it },
        onValueChangeFinished = {
            // Keep at least half a second.
            if ((range.endInclusive - range.start) * total >= 500f) {
                shot.trimStart = range.start
                shot.trimEnd = range.endInclusive
            } else range = shot.trimStart..shot.trimEnd
        }
    )
    Text(formatMs((total * range.start).toLong()) + " - " + formatMs((total * range.endInclusive).toLong()))
}

// ── Agent: one idea becomes a character, shots and music ──
private suspend fun planFilm(context: Context, story: Story, count: Int, seconds: Int): String {
    val device = studioDeviceId(context)
    val idea = story.idea.trim()
    val images = directorImages(context, story)
    return try {
        val plan = withContext(Dispatchers.IO) {
            val (files, note) = directorAttachments(context, images)
            val system = "You are a film director. Plan the user's idea as exactly " + count + " consecutive shots. " +
                "Reply with only a JSON object: {\"character\": fixed look of the main character (under 140 characters, empty if none), " +
                "\"music\": background music description in English (under 200 characters), " +
                "\"shots\": array of strings, each under 250 characters, in the user's language, with action and camera movement, " +
                "\"narration\": array of " + count + " narrator lines in the user's language, one per shot, each at most " + (seconds * 2) + " words}."
            val body = JSONObject().put("deviceId", device).put("licenseKey", studioLicenseKey().ifBlank { "FREE_MODE" })
                .put("systemPrompt", system + note).put("attachments", files)
                .put("messages", org.json.JSONArray().put(JSONObject().put("role", "user").put("content", idea)))
                .toString().toRequestBody("application/json; charset=utf-8".toMediaType())
            studioHttp.newCall(Request.Builder().url(videoApiUrl("ai/chat")).post(body).build()).execute().use { resp ->
                if (!resp.isSuccessful) throw java.io.IOException(httpErrorMessage(resp.code))
                val text = JSONObject(resp.body?.string().orEmpty()).optString("text")
                JSONObject(text.substring(text.indexOf('{'), text.lastIndexOf('}') + 1))
            }
        }
        val texts = plan.getJSONArray("shots")
        if (texts.length() == 0) return "لم تصل أي لقطات"
        story.heroLook = plan.optString("character").take(150)
        story.music = plan.optString("music").take(300)
        story.shots.clear()
        val lines = plan.optJSONArray("narration")
        for (i in 0 until minOf(texts.length(), count)) story.shots.add(Shot().apply {
            prompt = texts.getString(i).take(500)
            narration = lines?.optString(i).orEmpty().take(300)
        })
        ""
    } catch (e: java.io.IOException) {
        e.message ?: "تعذر الاتصال بالخادم"
    } catch (e: org.json.JSONException) {
        "رد المخرج غير مفهوم، أعد المحاولة"
    } catch (e: IndexOutOfBoundsException) {
        "رد المخرج غير مفهوم، أعد المحاولة"
    }
}

/** A reference picture of the main character, saved with the project. */
private suspend fun characterImage(context: Context, look: String,
    prefix: String = "Character reference, full body, plain background: "): Pair<Uri?, String> {
    val device = studioDeviceId(context)
    return try {
        withContext(Dispatchers.IO) {
            val body = JSONObject().put("deviceId", device).put("licenseKey", studioLicenseKey().ifBlank { "FREE_MODE" })
                .put("prompt", (prefix + look).take(1000))
                .toString().toRequestBody("application/json; charset=utf-8".toMediaType())
            studioHttp.newCall(Request.Builder().url(videoApiUrl("ai/image")).post(body).build()).execute().use { resp ->
                if (!resp.isSuccessful) return@use null to httpErrorMessage(resp.code)
                val json = JSONObject(resp.body?.string().orEmpty())
                val bytes = android.util.Base64.decode(json.getString("image"), android.util.Base64.DEFAULT)
                val ext = if (json.optString("mime").contains("png")) ".png" else ".jpg"
                val out = File(storyDir(context), java.util.UUID.randomUUID().toString() + ext)
                out.writeBytes(bytes)
                Uri.fromFile(out) to ""
            }
        }
    } catch (e: java.io.IOException) {
        null to "تعذر الاتصال بالخادم"
    } catch (e: org.json.JSONException) {
        null to "لم تصل صورة الشخصية"
    } catch (e: IllegalArgumentException) {
        null to "صورة الشخصية تالفة"
    }
}

// ── Voice-over: one PCM file per shot, assembled into a single track timed to the trimmed film ──
private const val VOICE_BYTES_PER_MS = 192 // 48 kHz, stereo, 16 bit

/** The server answers with 24 kHz mono PCM. Each call costs one credit. */
private suspend fun speak(context: Context, text: String): Pair<Uri?, String> {
    val device = studioDeviceId(context)
    return try {
        withContext(Dispatchers.IO) {
            val body = JSONObject().put("deviceId", device).put("licenseKey", studioLicenseKey().ifBlank { "FREE_MODE" })
                .put("text", text).toString().toRequestBody("application/json; charset=utf-8".toMediaType())
            studioHttp.newCall(Request.Builder().url(videoApiUrl("ai/tts")).post(body).build()).execute().use { resp ->
                if (!resp.isSuccessful) return@use null to httpErrorMessage(resp.code)
                val bytes = resp.body?.bytes() ?: ByteArray(0)
                if (bytes.size < 2) return@use null to "لم يصل الصوت"
                val out = File(storyDir(context), java.util.UUID.randomUUID().toString() + ".pcm")
                out.writeBytes(bytes)
                Uri.fromFile(out) to ""
            }
        }
    } catch (e: java.io.IOException) {
        null to "تعذر الاتصال بخادم الصوت"
    }
}

/** Speech longer than its shot is cut; shorter speech is followed by silence. Null when there is no speech. */
private suspend fun voiceTrack(context: Context, shots: List<Shot>, clips: List<MergeClip>): Uri? = withContext(Dispatchers.IO) {
    if (shots.none { it.voice != null }) return@withContext null
    try {
        val parts = shots.zip(clips).map { (shot, clip) ->
            val part = ByteArray((clip.durationMs.coerceAtLeast(0L) * VOICE_BYTES_PER_MS).toInt())
            val pcm = shot.voice?.path?.let { File(it).readBytes() } ?: ByteArray(0)
            // 24 kHz mono to 48 kHz stereo: every sample is written four times.
            var at = 0
            var i = 0
            while (i + 1 < pcm.size && at + 8 <= part.size) {
                repeat(4) { part[at++] = pcm[i]; part[at++] = pcm[i + 1] }
                i += 2
            }
            part
        }
        val size = parts.sumOf { it.size }
        val header = java.nio.ByteBuffer.allocate(44).order(java.nio.ByteOrder.LITTLE_ENDIAN)
        header.put("RIFF".toByteArray()).putInt(36 + size).put("WAVEfmt ".toByteArray()).putInt(16)
            .putShort(1).putShort(2).putInt(48000).putInt(48000 * 4).putShort(4).putShort(16)
            .put("data".toByteArray()).putInt(size)
        val out = File(context.cacheDir, "voice_" + System.currentTimeMillis() + ".wav")
        out.outputStream().use { o -> o.write(header.array()); parts.forEach { o.write(it) } }
        Uri.fromFile(out)
    } catch (e: java.io.IOException) {
        android.util.Log.w("Storyboard", "voice track failed", e)
        null
    }
}

/** Loudness of the music in 20 ms steps, for its first [limitMs]. Empty when it cannot be decoded. */
private fun loudness(context: Context, music: Uri, limitMs: Long): List<Float> {
    val levels = mutableListOf<Float>()
    val extractor = android.media.MediaExtractor()
    var codec: android.media.MediaCodec? = null
    try {
        extractor.setDataSource(context, music, null)
        val track = (0 until extractor.trackCount).firstOrNull {
            extractor.getTrackFormat(it).getString(android.media.MediaFormat.KEY_MIME).orEmpty().startsWith("audio/")
        } ?: return levels
        extractor.selectTrack(track)
        val format = extractor.getTrackFormat(track)
        val decoder = android.media.MediaCodec.createDecoderByType(format.getString(android.media.MediaFormat.KEY_MIME)!!)
        codec = decoder
        decoder.configure(format, null, null, 0)
        decoder.start()
        val info = android.media.MediaCodec.BufferInfo()
        var inputDone = false
        var sum = 0.0
        var samples = 0
        var idle = 0
        while (levels.size * 20L < limitMs && idle < 200) {
            if (!inputDone) {
                val slot = decoder.dequeueInputBuffer(10_000)
                if (slot >= 0) {
                    val size = extractor.readSampleData(decoder.getInputBuffer(slot)!!, 0)
                    if (size < 0) {
                        decoder.queueInputBuffer(slot, 0, 0, 0, android.media.MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                        inputDone = true
                    } else {
                        decoder.queueInputBuffer(slot, 0, size, extractor.sampleTime, 0)
                        extractor.advance()
                    }
                }
            }
            val out = decoder.dequeueOutputBuffer(info, 10_000)
            if (out < 0) { idle++; continue }
            idle = 0
            val real = decoder.outputFormat
            val window = real.getInteger(android.media.MediaFormat.KEY_SAMPLE_RATE) *
                real.getInteger(android.media.MediaFormat.KEY_CHANNEL_COUNT) / 50
            val buffer = decoder.getOutputBuffer(out)!!
            buffer.position(info.offset)
            buffer.limit(info.offset + info.size)
            val pcm = buffer.order(java.nio.ByteOrder.nativeOrder()).asShortBuffer()
            while (pcm.hasRemaining()) {
                val v = pcm.get().toDouble()
                sum += v * v
                if (++samples >= window) {
                    levels.add(kotlin.math.sqrt(sum / samples).toFloat())
                    sum = 0.0
                    samples = 0
                }
            }
            decoder.releaseOutputBuffer(out, false)
            if (info.flags and android.media.MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) break
        }
    } catch (e: Exception) {
        android.util.Log.w("Storyboard", "beat detection failed", e)
        levels.clear()
    } finally {
        codec?.release()
        extractor.release()
    }
    return levels
}

/**
 * Shortens shots by up to 0.7 s so that each cut lands on a strong rise in the music.
 * A shot never gets shorter than 1 s or than its narration; without a clear beat it is left as it is.
 */
private suspend fun cutOnBeats(context: Context, music: Uri, shots: List<Shot>,
    clips: List<MergeClip>): List<MergeClip> = withContext(Dispatchers.IO) {
    val levels = loudness(context, music, clips.sumOf { it.durationMs.coerceAtLeast(0L) })
    if (levels.size < 2) return@withContext clips
    val rise = FloatArray(levels.size) { if (it == 0) 0f else maxOf(0f, levels[it] - levels[it - 1]) }
    val mean = rise.average()
    val strong = mean + 1.5 * kotlin.math.sqrt(rise.map { (it - mean) * (it - mean) }.average())
    var start = 0L
    clips.mapIndexed { i, clip ->
        val voiceMs = shots[i].voice?.path?.let { File(it).length() / 48 } ?: 0L // 24 kHz mono PCM
        val end = start + clip.durationMs
        val earliest = maxOf(end - 700, start + maxOf(1000L, voiceMs + 100))
        val beat = if (i == clips.lastIndex) null else (earliest / 20..end / 20).map { it.toInt() }
            .filter { it in rise.indices && rise[it] > strong }.maxByOrNull { rise[it] }
        val length = if (beat == null) clip.durationMs else beat * 20L - start
        start += length
        if (beat == null || length <= 0L) clip
        else MergeClip(clip.uri, clip.name, length, clip.startMs, clip.startMs + length)
    }
}

// Plays the shots back to back with their trims, nothing is exported.
@OptIn(UnstableApi::class)
@Composable
private fun FilmPreview(shots: List<Shot>, music: Uri?, voiceOver: Boolean, onDismiss: () -> Unit) {
    val context = LocalContext.current
    val clips = remember { shots.mapIndexed { i, shot -> shotClip(context, shot, i + 1) } }
    val film = remember {
        ExoPlayer.Builder(context).build().apply {
            setMediaItems(clips.map { clipped(it.uri, it.startMs, it.endMs) })
            prepare()
            playWhenReady = true
        }
    }
    val tracks = remember { mutableListOf<ExoPlayer>() }
    // Put a sound track where the film is, also after skipping between shots.
    fun follow(track: ExoPlayer) {
        if (film.isPlaying) {
            track.seekTo(clips.take(film.currentMediaItemIndex).sumOf { it.durationMs } + film.currentPosition)
            track.play()
        } else track.pause()
    }
    fun add(uri: Uri, level: Float) {
        val track = ExoPlayer.Builder(context).build()
        track.setMediaItem(MediaItem.fromUri(uri))
        track.volume = level
        track.prepare()
        tracks.add(track)
        follow(track)
    }
    LaunchedEffect(Unit) {
        music?.let { add(it, 0.25f) }
        val voice = if (voiceOver) voiceTrack(context, shots, clips) else null
        if (voice != null) {
            film.volume = 0.35f
            add(voice, 1f)
        }
    }
    DisposableEffect(Unit) {
        val listener = object : Player.Listener {
            override fun onIsPlayingChanged(isPlaying: Boolean) {
                tracks.forEach { follow(it) }
            }
        }
        film.addListener(listener)
        onDispose {
            film.removeListener(listener)
            film.release()
            tracks.forEach { it.release() }
        }
    }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("معاينة الفيلم") },
        text = {
            AndroidView(factory = { PlayerView(it).apply { player = film } }, modifier = Modifier.fillMaxWidth().height(420.dp))
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("إغلاق") } }
    )
}

/** Remembers the plan as it is now; the returned function brings it back without losing videos made since. */
private fun snapshotPlan(story: Story): () -> Unit {
    val order = story.shots.toList()
    val removed = story.removed.toList()
    val title = story.title
    val music = story.music
    val musicFile = story.musicFile
    val logo = story.logo
    val voiceOver = story.voiceOver
    val restore = order.map { shot ->
        val prompt = shot.prompt
        val narration = shot.narration
        val voice = shot.voice
        val video = shot.video
        val takes = shot.takes.toList()
        val back: () -> Unit = {
            val extra = (listOfNotNull(shot.video) + shot.takes).filter { it != video && it !in takes }
            shot.prompt = prompt
            shot.narration = narration
            shot.voice = voice
            shot.video = video
            shot.takes.clear()
            shot.takes.addAll(takes + extra)
        }
        back
    }
    return {
        restore.forEach { it() }
        story.title = title
        story.music = music
        story.musicFile = musicFile
        story.logo = logo
        story.voiceOver = voiceOver
        // Shots added since then stay only if they hold a video or a running job.
        val added = story.shots.filter { it !in order && (it.video != null || it.jobId.isNotEmpty()) }
        story.shots.clear()
        story.shots.addAll(order + added)
        story.removed.clear()
        story.removed.addAll(removed)
    }
}

/** One picture per generated shot: its start, middle and end frames side by side. Returns attachments and a note. */
private fun shotFrames(context: Context, videos: List<Pair<Int, Uri>>): Pair<org.json.JSONArray, String> {
    val files = org.json.JSONArray()
    val labels = mutableListOf<String>()
    for ((id, video) in videos.take(12)) {
        val retriever = MediaMetadataRetriever()
        try {
            retriever.setDataSource(context, video)
            val ms = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L
            val frames = listOf(0.1, 0.5, 0.9).mapNotNull { at ->
                retriever.getFrameAtTime((ms * at).toLong() * 1000, MediaMetadataRetriever.OPTION_CLOSEST)?.let {
                    val k = minOf(1f, 384f / maxOf(it.width, it.height))
                    android.graphics.Bitmap.createScaledBitmap(it, maxOf(1, (it.width * k).toInt()), maxOf(1, (it.height * k).toInt()), true)
                }
            }
            if (frames.isEmpty()) continue
            val sheet = android.graphics.Bitmap.createBitmap(frames.sumOf { it.width }, frames.maxOf { it.height },
                android.graphics.Bitmap.Config.ARGB_8888)
            val canvas = android.graphics.Canvas(sheet)
            var x = 0f
            frames.forEach { canvas.drawBitmap(it, x, 0f, null); x += it.width }
            val bytes = java.io.ByteArrayOutputStream()
            sheet.compress(android.graphics.Bitmap.CompressFormat.JPEG, 75, bytes)
            labels.add("image " + (files.length() + 1) + " = shot id " + id)
            files.put(JSONObject().put("name", "shot" + id + ".jpg").put("mime", "image/jpeg")
                .put("data", android.util.Base64.encodeToString(bytes.toByteArray(), android.util.Base64.NO_WRAP)))
        } catch (e: RuntimeException) {
            android.util.Log.w("Storyboard", "cannot read frames", e)
        } finally {
            retriever.release()
        }
    }
    val note = if (labels.isEmpty()) "" else "\nAttached: " + labels.joinToString(", ") + " (start, middle and end frames)."
    return files to note
}

/** Puts a WAV header on the 24 kHz mono PCM of a narration. */
private fun wav(pcm: ByteArray): ByteArray {
    val header = java.nio.ByteBuffer.allocate(44).order(java.nio.ByteOrder.LITTLE_ENDIAN)
    header.put("RIFF".toByteArray()).putInt(36 + pcm.size).put("WAVEfmt ".toByteArray()).putInt(16)
        .putShort(1).putShort(1).putInt(24000).putInt(48000).putShort(2).putShort(16)
        .put("data".toByteArray()).putInt(pcm.size)
    return header.array() + pcm
}

/** The AAC sound of a video as an .aac stream, or null when it has none. */
private fun soundOf(context: Context, video: Uri): ByteArray? {
    val extractor = android.media.MediaExtractor()
    return try {
        extractor.setDataSource(context, video, null)
        val track = (0 until extractor.trackCount).firstOrNull {
            extractor.getTrackFormat(it).getString(android.media.MediaFormat.KEY_MIME) == "audio/mp4a-latm"
        } ?: return null
        extractor.selectTrack(track)
        val config = extractor.getTrackFormat(track).getByteBuffer("csd-0") ?: return null
        val first = config.get(0).toInt() and 0xFF
        val second = config.get(1).toInt() and 0xFF
        val type = (first shr 3).let { if (it in 1..4) it else 2 }
        val rate = ((first and 7) shl 1) or (second shr 7)
        val channels = (second shr 3) and 15
        val out = java.io.ByteArrayOutputStream()
        val buffer = java.nio.ByteBuffer.allocate(64 * 1024)
        while (out.size() < 1_000_000) {
            val size = extractor.readSampleData(buffer, 0)
            if (size < 0) break
            val length = size + 7
            out.write(byteArrayOf(0xFF.toByte(), 0xF1.toByte(),
                (((type - 1) shl 6) or (rate shl 2) or (channels shr 2)).toByte(),
                (((channels and 3) shl 6) or (length shr 11)).toByte(),
                ((length shr 3) and 0xFF).toByte(), (((length and 7) shl 5) or 0x1F).toByte(), 0xFC.toByte()))
            out.write(buffer.array(), 0, size)
            extractor.advance()
        }
        out.toByteArray().takeIf { it.isNotEmpty() }
    } catch (e: Exception) {
        android.util.Log.w("Storyboard", "cannot read sound", e)
        null
    } finally {
        extractor.release()
    }
}

private class Heard(val id: Int, val video: Uri?, val voice: Uri?)

/** Adds the music, narrations and scene sounds to [files], up to 9 MB in all. Returns the note that names them. */
private fun addSounds(context: Context, files: org.json.JSONArray, shots: List<Heard>, music: Uri?): String {
    val labels = mutableListOf<String>()
    var total = 0
    fun add(label: String, mime: String, bytes: ByteArray?) {
        if (bytes == null || total + bytes.size > 9_000_000) return
        total += bytes.size
        labels.add("audio " + (labels.size + 1) + " = " + label)
        files.put(JSONObject().put("name", "sound" + labels.size).put("mime", mime)
            .put("data", android.util.Base64.encodeToString(bytes, android.util.Base64.NO_WRAP)))
    }
    fun read(uri: Uri?): ByteArray? = uri?.path?.let { File(it) }?.takeIf { it.isFile && it.length() < 6_000_000 }?.readBytes()
    read(music)?.let { bytes ->
        val start = String(bytes.copyOf(12), Charsets.ISO_8859_1)
        val mime = when {
            start.startsWith("RIFF") -> "audio/wav"
            start.startsWith("OggS") -> "audio/ogg"
            start.substring(4).startsWith("ftyp") -> "audio/mp4"
            else -> "audio/mpeg"
        }
        add("background music", mime, bytes)
    }
    shots.forEach { shot -> read(shot.voice)?.let { add("narration of shot id " + shot.id, "audio/wav", wav(it)) } }
    shots.forEach { shot -> shot.video?.let { add("sound of the video of shot id " + shot.id, "audio/aac", soundOf(context, it)) } }
    return if (labels.isEmpty()) "" else "\nAttached: " + labels.joinToString(", ") + "."
}

/** Where the main subject is: x and y from 0 to 1 (top left is 0, 0) at a time of the source video. */
private class Spot(val ms: Long, val x: Float, val y: Float)

/** Asks the chat model for the subject's place in three frames of every clip. A clip without an answer stays centred. */
private suspend fun findSubjects(context: Context, clips: List<MergeClip>): List<List<Spot>> = withContext(Dispatchers.IO) {
    val none = clips.map { emptyList<Spot>() }
    try {
        val (files, note) = shotFrames(context, clips.mapIndexed { i, clip -> (i + 1) to clip.uri })
        if (files.length() == 0) return@withContext none
        val system = "Each picture shows three frames of one shot side by side. For every frame give the centre of the main " +
            "subject inside that frame as x and y from 0 to 1 (top left is 0, 0). Reply with only a JSON object: " +
            "{\"shots\": [{\"id\": 1, \"points\": [[x, y], [x, y], [x, y]]}]}"
        val body = JSONObject().put("deviceId", studioDeviceId(context))
            .put("licenseKey", studioLicenseKey().ifBlank { "FREE_MODE" })
            .put("systemPrompt", system).put("attachments", files)
            .put("messages", org.json.JSONArray().put(JSONObject().put("role", "user").put("content", note)))
            .toString().toRequestBody("application/json; charset=utf-8".toMediaType())
        studioHttp.newCall(Request.Builder().url(videoApiUrl("ai/chat")).post(body).build()).execute().use { resp ->
            if (!resp.isSuccessful) return@use none
            val text = JSONObject(resp.body?.string().orEmpty()).optString("text")
            val answer = JSONObject(text.substring(text.indexOf('{'), text.lastIndexOf('}') + 1)).getJSONArray("shots")
            val found = (0 until answer.length()).map { answer.getJSONObject(it) }.associateBy { it.optInt("id") }
            clips.mapIndexed { i, clip ->
                val points = found[i + 1]?.optJSONArray("points")
                val total = mediaDurationMs(context, clip.uri)
                listOf(0.1, 0.5, 0.9).mapIndexedNotNull { k, at ->
                    points?.optJSONArray(k)?.let {
                        val x = it.optDouble(0, 0.5).toFloat()
                        val y = it.optDouble(1, 0.5).toFloat()
                        Spot((total * at).toLong(), x.coerceIn(0f, 1f), y.coerceIn(0f, 1f))
                    }
                }
            }
        }
    } catch (e: java.io.IOException) {
        none
    } catch (e: org.json.JSONException) {
        none
    } catch (e: IndexOutOfBoundsException) {
        none
    }
}

/** Slides the picture so that the square crop that follows keeps the subject, moving smoothly between spots. */
private class Follow(private val spots: List<Spot>, private val startMs: Long) : androidx.media3.effect.MatrixTransformation {
    private var firstUs = Long.MIN_VALUE
    private var aspect = 1f

    override fun configure(inputWidth: Int, inputHeight: Int): androidx.media3.common.util.Size {
        aspect = inputWidth.toFloat() / inputHeight
        return androidx.media3.common.util.Size(inputWidth, inputHeight)
    }

    override fun getMatrix(presentationTimeUs: Long): android.graphics.Matrix {
        if (firstUs == Long.MIN_VALUE) firstUs = presentationTimeUs
        val ms = startMs + (presentationTimeUs - firstUs) / 1000
        val next = spots.indexOfFirst { it.ms >= ms }
        val b = spots[if (next < 0) spots.lastIndex else next]
        val a = spots[if (next <= 0) (if (next == 0) 0 else spots.lastIndex) else next - 1]
        val k = if (b.ms > a.ms) ((ms - a.ms).toFloat() / (b.ms - a.ms)).coerceIn(0f, 1f) else 0f
        val x = a.x + (b.x - a.x) * k
        val y = a.y + (b.y - a.y) * k
        // Frame coordinates run from -1 to 1 with y pointing up. Never shift further than the crop can hide.
        val limitX = maxOf(0f, 1f - 1f / aspect)
        val limitY = maxOf(0f, 1f - aspect)
        val shiftX = -(2f * x - 1f).coerceIn(-limitX, limitX)
        val shiftY = -(1f - 2f * y).coerceIn(-limitY, limitY)
        return android.graphics.Matrix().apply { postTranslate(shiftX, shiftY) }
    }
}

// Changes the plan from a plain request. A changed shot keeps its old video as a previous take.
private suspend fun reviseStory(context: Context, story: Story, request: String): String {
    val device = studioDeviceId(context)
    val current = org.json.JSONArray()
    story.shots.forEachIndexed { i, shot -> current.put(JSONObject().put("id", i + 1).put("prompt", shot.prompt).put("narration", shot.narration)) }
    story.asked = emptyList()
    story.mergeAsked = false
    val heard = if (!directorListens) emptyList() else
        story.shots.mapIndexed { i, shot -> Heard(i + 1, shot.video, shot.voice) }
    val music = if (directorListens) story.musicFile else null
    val settings = "Current settings: title=" + JSONObject.quote(story.title) + ", music=" + JSONObject.quote(story.music) +
        ", voiceOver=" + story.voiceOver + ", logo=" + (story.logo != null) + ". "
    val videos = if (!directorWatches) emptyList() else
        story.shots.mapIndexedNotNull { i, shot -> shot.video?.let { (i + 1) to it } }
    return try {
        val answer = withContext(Dispatchers.IO) {
            val (files, seen) = shotFrames(context, videos)
            val sounds = addSounds(context, files, heard, music)
            val system = "You are the director of a film and keep talking with the user about its storyboard. " +
                "Film idea: " + story.idea.take(1000) + "\n" +
                "The last message holds the current shots as JSON, then the user's request. Reply with only a JSON object " +
                "{\"reply\": short answer in the user's language, \"shots\": the full array in final order, or null when " +
                "nothing has to change, for example for a question or advice}. Keys of a shot: id, prompt, narration. " +
                "Keep the id of every shot you keep. A new shot has id 0. Omit deleted shots. Leave unaffected shots exactly as they are. " +
                "A third key \"generate\" lists the positions (from 1, in the final order) of the shots the user asked to " +
                "generate or regenerate, otherwise []. The app asks the user to confirm the cost first, so never say a video is already made. " +
                "Attached pictures are frames of the generated shots. Judge only what they show: you cannot see full motion, " +
                "and you have not seen a shot that has no picture. " +
                (if (sounds.isEmpty()) "You have no audio, so never judge sound. " else "Judge only the audio that is attached. ") +
                settings + "Optional keys, only when the user asks for the change: \"title\" (opening title, at most 40 characters, " +
                "empty to remove), \"music\" (new music description in English, empty to remove), \"voiceOver\" (true or false), " +
                "\"removeLogo\" (true). You cannot add a logo; the user picks it with the button. \"merge\": true when the user asks " +
                "to merge or assemble the film. The app asks the user to confirm it."
            val messages = org.json.JSONArray()
            story.chat.forEach { (user, said) ->
                messages.put(JSONObject().put("role", if (user) "user" else "assistant")
                    .put("content", if (user) said else JSONObject().put("reply", said).toString()))
            }
            messages.put(JSONObject().put("role", "user").put("content", current.toString() + seen + sounds + "\nRequest: " + request))
            val body = JSONObject().put("deviceId", device).put("licenseKey", studioLicenseKey().ifBlank { "FREE_MODE" })
                .put("systemPrompt", system)
                .put("messages", messages).put("attachments", files)
                .toString().toRequestBody("application/json; charset=utf-8".toMediaType())
            studioHttp.newCall(Request.Builder().url(videoApiUrl("ai/chat")).post(body).build()).execute().use { resp ->
                if (!resp.isSuccessful) throw java.io.IOException(httpErrorMessage(resp.code))
                val text = JSONObject(resp.body?.string().orEmpty()).optString("text")
                JSONObject(text.substring(text.indexOf('{'), text.lastIndexOf('}') + 1))
            }
        }
        val reply = answer.optString("reply").take(600).ifBlank { "تم." }
        // Only the last six exchanges are kept and sent.
        fun remember() {
            story.chat.add(true to request)
            story.chat.add(false to reply)
            while (story.chat.size > 12) story.chat.removeAt(0)
        }
        val list = answer.optJSONArray("shots")
        fun propose() {
            if (answer.has("title") && !answer.isNull("title")) story.title = answer.optString("title").take(40)
            if (answer.has("music") && !answer.isNull("music")) {
                val wanted = answer.optString("music").take(300)
                if (wanted != story.music) { story.music = wanted; story.musicFile = null }
            }
            if (answer.has("voiceOver") && !answer.isNull("voiceOver")) story.voiceOver = answer.optBoolean("voiceOver", story.voiceOver)
            if (answer.optBoolean("removeLogo")) story.logo = null
            story.mergeAsked = answer.optBoolean("merge")
            val wanted = answer.optJSONArray("generate") ?: return
            story.asked = (0 until wanted.length()).mapNotNull { story.shots.getOrNull(wanted.optInt(it) - 1) }
                .distinct().filter { it.prompt.isNotBlank() }
        }
        if (list == null) {
            remember()
            propose()
            return ""
        }
        val changes = (0 until list.length()).map { list.getJSONObject(it) }
        val old = story.shots.toList()
        val ids = changes.map { it.optInt("id") }
        val kept = ids.filter { it != 0 }
        if (kept.isEmpty() || kept.any { it !in 1..old.size } || kept.size != kept.toSet().size ||
            changes.size > maxOf(12, old.size) || changes.any { it.optInt("id") == 0 && it.optString("prompt").isBlank() })
            return "لم يُطبَّق التعديل، أعد صياغته"
        val dropped = old.filterIndexed { i, _ -> (i + 1) !in kept }
        if (dropped.any { it.jobId.isNotEmpty() }) return "لا يمكن حذف مشهد ما زال قيد التوليد"
        val next = changes.map { change ->
            val id = change.optInt("id")
            val shot = if (id == 0) Shot() else old[id - 1]
            val prompt = change.optString("prompt").take(500)
            val narration = change.optString("narration", shot.narration).take(300)
            if (narration != shot.narration) { shot.narration = narration; shot.voice = null }
            if (prompt.isNotBlank() && prompt != shot.prompt) {
                shot.prompt = prompt
                shot.video?.let { shot.takes.add(it) }
                shot.video = null
            }
            shot
        }
        dropped.forEach { shot -> story.removed.addAll(listOfNotNull(shot.video) + shot.takes) }
        story.shots.clear()
        story.shots.addAll(next)
        remember()
        propose()
        ""
    } catch (e: java.io.IOException) {
        e.message ?: "تعذر الاتصال بالخادم"
    } catch (e: org.json.JSONException) {
        "رد المخرج غير مفهوم، أعد المحاولة"
    } catch (e: IndexOutOfBoundsException) {
        "رد المخرج غير مفهوم، أعد المحاولة"
    }
}

@Composable
private fun StoryboardDialog(
    story: Story,
    quality: String,
    seconds: Int,
    onDismiss: () -> Unit,
    onMerge: (List<Shot>) -> Unit,
    onFilm: (List<Shot>, Uri?) -> Unit,
    onSwitch: (String) -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var busy by remember { mutableStateOf<Shot?>(null) }
    var error by remember { mutableStateOf("") }
    val shots = story.shots
    var picking by remember { mutableStateOf<Shot?>(null) }
    val library = remember { androidx.compose.runtime.mutableStateListOf<Ingredient>().apply { addAll(loadIngredients(context)) } }
    var working by remember { mutableStateOf(false) }
    var stop by remember { mutableStateOf(false) }
    var count by remember { mutableIntStateOf(4) }
    var estimate by remember { mutableStateOf<String?>(null) }
    val pickImage = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        val shot = picking
        if (uri != null && shot != null) scope.launch { shot.image = withContext(Dispatchers.IO) { keep(context, uri) }; shot.continuation = false }
    }
    val pickRefs = rememberLauncherForActivityResult(ActivityResultContracts.GetMultipleContents()) { uris ->
        if (uris.isNotEmpty()) { scope.launch {
            val kept = withContext(Dispatchers.IO) { uris.take(3).map { keep(context, it) } }
            story.refs.clear(); story.refs.addAll(kept)
        } }
    }
    val pickEnd = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        val shot = picking
        if (uri != null && shot != null) scope.launch { shot.endImage = withContext(Dispatchers.IO) { keep(context, uri) } }
    }
    val idle = busy == null && !working
    val missing = shots.filter { it.video == null }

    suspend fun make(shot: Shot): Boolean {
        busy = shot
        error = ""
        val used = mentioned(shot.prompt, library).take(3)
        var prompt = shotPrompt(story, shot, used)
        var refs = (used.map { Uri.fromFile(File(ingredientDir(context), it.file)) } + story.refs).take(3)
        var start = shot.image
        val first = start
        if (first != null && shot.continuation && shot.endImage == null && refs.isNotEmpty()) {
            // Providers refuse a start frame together with references: send the frame as the first reference.
            refs = listOf(first) + refs.take(2)
            start = null
            prompt = "Begin exactly from the first reference image. " + prompt
        } else if (first != null) refs = emptyList()
        val onJob: (String) -> Unit = { shot.jobId = it }
        if (shot.jobId.isNotEmpty()) {
            try {
                val (uri, message) = awaitJob(context, shot.jobId, onJob)
                if (uri != null) shot.accept(keep(context, uri))
                else error = message
            } catch (e: java.io.IOException) {
                error = "تعذر تنزيل الفيديو، أعد المحاولة"
            }
        } else if (shot.endImage != null && start == null) {
            error = "أضف صورة البداية مع صورة النهاية"
        } else if (start != null || refs.isNotEmpty()) {
            val (uri, message) = createFromRefs(context, prompt, start, null, quality, seconds, story.aspect, refs, shot.endImage, onJob)
            if (uri != null) shot.accept(keep(context, uri)) else error = message
        } else {
            when (val result = requestAiVideo(context, prompt, quality, seconds, null, story.aspect, onJob = onJob)) {
                is AiVideoResult.Ready -> shot.accept(keep(context, result.uri))
                is AiVideoResult.Failed -> error = result.message
            }
        }
        busy = null
        return error.isEmpty()
    }

    fun generate(shot: Shot) {
        scope.launch { make(shot) }
    }

    var editing by remember { mutableStateOf<Shot?>(null) }
    var instruction by remember { mutableStateOf("") }
    var batch by remember { mutableStateOf<Pair<Shot, String>?>(null) }
    var copies by remember { mutableIntStateOf(2) }
    var painting by remember { mutableStateOf<Shot?>(null) }
    painting?.let { PictureEditor(it) { painting = null } }
    var browsing by remember { mutableStateOf(false) }
    var tooling by remember { mutableStateOf(false) }

    /** Edits the current take; the old one stays in takes, so edits can be chained or undone. */
    fun edit(shot: Shot, order: String) {
        val source = shot.video ?: return
        working = true
        busy = shot
        error = ""
        scope.launch {
            when (val r = requestAiVideo(context, order, quality, seconds, source, story.aspect) { shot.jobId = it }) {
                is AiVideoResult.Ready -> shot.accept(keep(context, r.uri))
                is AiVideoResult.Failed -> error = r.message
            }
            busy = null
            working = false
        }
    }

    var extending by remember { mutableStateOf<Shot?>(null) }
    var nextAction by remember { mutableStateOf("") }
    var addSeconds by remember { mutableIntStateOf(5) }

    /** Continues the clip itself, so motion and sound carry on. */
    fun extendShot(shot: Shot, order: String) {
        val source = shot.video ?: return
        val added = addSeconds
        working = true
        busy = shot
        error = ""
        scope.launch {
            when (val r = requestAiVideo(context, order, quality, seconds, source, story.aspect, added) { shot.jobId = it }) {
                is AiVideoResult.Ready -> {
                    val result = keep(context, r.uri)
                    // The provider may return the whole longer clip, or only the new part.
                    if (mediaDurationMs(context, result) >= mediaDurationMs(context, source) + 2000L) shot.accept(result)
                    else {
                        shot.jobId = ""
                        shots.add(shots.indexOf(shot) + 1, Shot().apply { prompt = order; video = result })
                    }
                }
                is AiVideoResult.Failed -> error = r.message
            }
            busy = null
            working = false
        }
    }

    extending?.let { shot ->
        var price by remember(shot) { mutableStateOf<Int?>(null) }
        LaunchedEffect(shot, addSeconds) { price = fetchVideoQuote(quality, addSeconds, "generate") }
        AlertDialog(
            onDismissRequest = { extending = null },
            title = { Text("مدّد المشهد") },
            text = {
                Column {
                    OutlinedTextField(value = nextAction, onValueChange = { nextAction = it.take(500) },
                        label = { Text("ماذا يحدث بعدها؟") })
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf(3, 5, 8, 10).forEach { n ->
                            FilterChip(selected = addSeconds == n, onClick = { addSeconds = n }, label = { Text("$n ث") })
                        }
                    }
                    Text(if (price != null) "يُحجز نحو " + price + " نقطة" else "سيُخصم من رصيدك")
                    Text("يبدأ التمديد من نهاية الفيديو الأصلية، لا من نهاية القص.")
                    TextButton(onClick = {
                        extending = null
                        scope.launch {
                            val frame = lastFrame(context, shot.video!!)
                            if (frame != null) shots.add(shots.indexOf(shot) + 1, Shot(keep(context, frame)).apply { continuation = true })
                            else error = "تعذر أخذ آخر إطار"
                        }
                    }) { Text("بدلاً من ذلك: مشهد جديد من آخر إطار") }
                }
            },
            confirmButton = {
                TextButton(enabled = nextAction.trim().length >= 3, onClick = {
                    extending = null; extendShot(shot, nextAction.trim())
                }) { Text("مدّد") }
            },
            dismissButton = { TextButton(onClick = { extending = null }) { Text("إلغاء") } }
        )
    }

    fun askCopies(shot: Shot) {
        working = true
        scope.launch {
            val one = fetchVideoQuote(quality, seconds, "generate")
            batch = shot to (if (one != null) "عدد النسخ: " + copies + "، التكلفة نحو " + (one * copies) + " نقطة."
                else "تعذر حساب التكلفة، وسيُخصم كل توليد من رصيدك.")
            working = false
        }
    }

    fun makeCopies(shot: Shot) {
        working = true
        stop = false
        scope.launch {
            var left = copies
            while (left > 0 && !stop && make(shot)) left--
            working = false
        }
    }

    editing?.let { shot ->
        var price by remember(shot) { mutableStateOf<Int?>(null) }
        LaunchedEffect(shot) { price = fetchVideoQuote(quality, seconds, "edit") }
        AlertDialog(
            onDismissRequest = { editing = null },
            title = { Text("عدّل المشهد") },
            text = {
                Column {
                    OutlinedTextField(value = instruction, onValueChange = { instruction = it.take(500) },
                        label = { Text("مثل: احذف السيارة، أضف مطراً") })
                    Text(if (price != null) "التكلفة نحو " + price + " نقطة" else "سيُخصم التعديل من رصيدك")
                }
            },
            confirmButton = {
                TextButton(enabled = instruction.trim().length >= 3, onClick = {
                    editing = null; edit(shot, instruction.trim())
                }) { Text("نفّذ") }
            },
            dismissButton = { TextButton(onClick = { editing = null }) { Text("إلغاء") } }
        )
    }

    batch?.let { (shot, text) ->
        AlertDialog(
            onDismissRequest = { batch = null },
            title = { Text("توليد عدة نسخ") },
            text = { Text(text) },
            confirmButton = { TextButton(onClick = { batch = null; makeCopies(shot) }) { Text("موافق") } },
            dismissButton = { TextButton(onClick = { batch = null }) { Text("إلغاء") } }
        )
    }

    fun direct(rule: String = "") {
        working = true
        error = ""
        scope.launch {
            val (plan, message) = planShots(context, (rule + "\n" + story.idea).trim(), count, directorImages(context, story))
            if (plan.isEmpty()) error = message.ifEmpty { "لم تصل أي لقطات" }
            else {
                shots.removeAll { it.video == null }
                plan.forEach { text -> shots.add(Shot().apply { prompt = text.take(500) }) }
            }
            working = false
        }
    }

    if (browsing) MediaLibrary(onUse = { item ->
        browsing = false
        scope.launch {
            val uri = withContext(Dispatchers.IO) { keep(context, Uri.fromFile(item.file)) }
            shots.add(Shot(if (item.video) null else uri).apply { if (item.video) video = uri })
        }
    }, onDismiss = { browsing = false })
    if (tooling) ToolsDialog(story.idea, onRun = { tooling = false; direct(it) }, onDismiss = { tooling = false })

    fun generateAll() {
        working = true
        stop = false
        scope.launch {
            var ok = true
            for (shot in shots.filter { it.video == null }) {
                if (stop || !make(shot)) { ok = false; break }
            }
            working = false
            val done = shots.filter { it.video != null }
            if (ok && done.size >= 2) onFilm(done, story.musicFile)
        }
    }

    // Collect videos that finished while the app was closed.
    LaunchedEffect(Unit) {
        val pending = shots.filter { it.jobId.isNotEmpty() }
        if (pending.isNotEmpty()) {
            working = true
            for (shot in pending) make(shot)
            working = false
        }
    }

    var agentEstimate by remember { mutableStateOf<String?>(null) }
    var agentStep by remember { mutableStateOf("") }

    /** Plans only when nothing is written yet, so a stopped run resumes without paying twice. */
    fun prepareAgent() {
        working = true
        error = ""
        scope.launch {
            if (shots.all { it.prompt.isBlank() && it.video == null }) {
                agentStep = "أخطط للمشاهد..."
                error = planFilm(context, story, count, seconds)
            }
            if (error.isEmpty()) {
                val left = shots.count { it.video == null }
                val one = fetchVideoQuote(quality, seconds, "generate")
                agentEstimate = "المشاهد المتبقية: " + left + "\n" +
                    (if (one != null) "الفيديو: نحو " + (one * left) + " نقطة، إضافة إلى صورة الشخصية والموسيقى" + (if (story.voiceOver) "، ونقطة للتعليق في كل مشهد." else ".")
                     else "تعذر حساب التكلفة، وسيُخصم كل طلب من رصيدك.") +
                    "\nيمكنك الإلغاء ومراجعة الأوصاف أولاً."
            }
            agentStep = ""
            working = false
        }
    }

    fun runAgent() {
        working = true
        stop = false
        error = ""
        scope.launch {
            if (story.refs.isEmpty() && story.heroLook.isNotBlank() && shots.any { it.video == null }) {
                agentStep = "أرسم الشخصية..."
                val (uri, message) = characterImage(context, story.heroLook,
                    story.style + ". Character reference, full body, plain background: ")
                if (uri != null) story.refs.add(uri) else error = message
            }
            if (error.isEmpty()) for ((i, shot) in shots.toList().withIndex()) {
                if (stop) break
                if (shot.video != null) continue
                agentStep = "أولّد المشهد " + (i + 1) + " من " + shots.size
                if (!make(shot)) break
            }
            val complete = !stop && error.isEmpty() && shots.all { it.video != null }
            if (complete && story.voiceOver) {
                for (shot in shots.toList()) {
                    if (stop || error.isNotEmpty()) break
                    if (shot.voice != null || shot.narration.isBlank()) continue
                    agentStep = "أسجّل التعليق..."
                    val (uri, message) = speak(context, shot.narration)
                    if (uri != null) shot.voice = uri else error = message
                }
            }
            if (complete && !stop && error.isEmpty() && story.music != "" && story.musicFile == null) {
                agentStep = "أصنع الموسيقى..."
                val (uri, message) = createMusic(context, story.music.take(500))
                if (uri != null) story.musicFile = keep(context, uri) else error = message
            }
            agentStep = ""
            working = false
            if (complete && !stop && error.isEmpty()) onFilm(shots.toList(), story.musicFile)
        }
    }

    agentEstimate?.let { text ->
        AlertDialog(
            onDismissRequest = { agentEstimate = null },
            title = { Text("خطة الوكيل") },
            text = { Text(text) },
            confirmButton = { TextButton(onClick = { agentEstimate = null; runAgent() }) { Text("ابدأ") } },
            dismissButton = { TextButton(onClick = { agentEstimate = null }) { Text("إلغاء") } }
        )
    }

    estimate?.let { text ->
        AlertDialog(
            onDismissRequest = { estimate = null },
            title = { Text("تأكيد التوليد") },
            text = { Text(text) },
            confirmButton = { TextButton(onClick = { estimate = null; generateAll() }) { Text("موافق، ولّد") } },
            dismissButton = { TextButton(onClick = { estimate = null }) { Text("إلغاء") } }
        )
    }

    androidx.compose.ui.window.Dialog(
        onDismissRequest = { if (idle) onDismiss() },
        properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(Modifier.fillMaxSize()) {
        Scaffold(
            topBar = {
                TopAppBar(
                    title = { Text("لوحة المشاهد") },
                    navigationIcon = {
                        TextButton(enabled = idle, onClick = onDismiss) { Text("المحرر") }
                    },
                    actions = {
                        var open by remember { mutableStateOf(false) }
                        var confirmDelete by remember { mutableStateOf(false) }
                        Box {
                            TextButton(enabled = idle, onClick = { open = true; confirmDelete = false }) { Text("المشاريع") }
                            DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
                                val current = currentProject(context)
                                val projects = remember(open) { listProjects(context) }
                                projects.forEach { (id, name) ->
                                    DropdownMenuItem(
                                        text = { Text(if (id == current) "✓ " + name else name) },
                                        onClick = { open = false; if (id != current) onSwitch(id) }
                                    )
                                }
                                DropdownMenuItem(
                                    text = { Text("+ مشروع جديد") },
                                    onClick = { open = false; onSwitch("p" + System.currentTimeMillis()) }
                                )
                                DropdownMenuItem(
                                    text = { Text(if (confirmDelete) "اضغط للتأكيد: حذف نهائي" else "حذف المشروع الحالي") },
                                    onClick = {
                                        if (!confirmDelete) confirmDelete = true else {
                                            open = false
                                            deleteProject(context, current)
                                            onSwitch(if (current.isEmpty()) "p" + System.currentTimeMillis() else "")
                                        }
                                    }
                                )
                            }
                        }
                    }
                )
            },
            bottomBar = {
                val done = shots.filter { it.video != null }
                if (done.size >= 2) Button(
                    enabled = idle, onClick = { onFilm(done, story.musicFile) },
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)
                ) { Text("دمج المشاهد (" + done.size + ")") }
            }
        ) { padding ->
            Column(
                modifier = Modifier.fillMaxSize().padding(padding)
                    .verticalScroll(rememberScrollState()).padding(horizontal = 16.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                var tab by remember { mutableIntStateOf(0) }
                var more by remember { mutableStateOf(false) }
                var request by remember { mutableStateOf("") }
                var undo by remember(story) { mutableStateOf<(() -> Unit)?>(null) }
                val pickLogo = androidx.activity.compose.rememberLauncherForActivityResult(
                    androidx.activity.result.contract.ActivityResultContracts.GetContent()
                ) { picked ->
                    if (picked != null) scope.launch { story.logo = withContext(Dispatchers.IO) { keep(context, picked) } }
                }
                if (agentStep.isNotEmpty()) {
                    Text(agentStep)
                    LinearProgressIndicator(Modifier.fillMaxWidth())
                }
                if (working && busy != null) {
                    TextButton(enabled = !stop, onClick = { stop = true }) { Text("أوقف بعد هذا المشهد") }
                }
                if (error.isNotEmpty()) Text(error, color = MaterialTheme.colorScheme.error)
                TabRow(selectedTabIndex = tab) {
                    listOf("المخرج", "المشاهد (" + shots.size + ")", "الإعدادات").forEachIndexed { i, name ->
                        Tab(selected = tab == i, onClick = { tab = i }, text = { Text(name) })
                    }
                }
                if (tab == 0) {
                OutlinedTextField(
                    value = story.idea, onValueChange = { story.idea = it.take(1000) }, enabled = idle,
                    label = { Text("فكرة الفيديو (للمخرج)") }, modifier = Modifier.fillMaxWidth()
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf(3, 4, 6).forEach { n ->
                        FilterChip(selected = count == n, enabled = idle, onClick = { count = n }, label = { Text("$n") })
                    }
                    TextButton(enabled = idle && story.idea.trim().length >= 3, onClick = { direct() }) { Text("قسّم") }
                }
                TextButton(enabled = idle, onClick = { tooling = true }) { Text("أدواتي") }
                Button(
                    enabled = idle && (story.idea.trim().length >= 3 || shots.any { it.prompt.isNotBlank() }),
                    onClick = { prepareAgent() }
                ) { Text("✨ الوكيل: اصنع الفيلم") }
                if (shots.none { it.prompt.isNotBlank() }) Text("اكتب فكرتك ثم اضغط «قسّم» أو «الوكيل»، وبعدها تظهر المحادثة.",
                    style = MaterialTheme.typography.bodySmall)
                if (shots.any { it.prompt.isNotBlank() }) {
                    Text("المحادثة مع المخرج", fontWeight = FontWeight.SemiBold)
                    story.chat.forEach { (user, said) ->
                        Text((if (user) "أنت: " else "المخرج: ") + said, style = MaterialTheme.typography.bodySmall)
                    }
                    if (story.chat.isNotEmpty()) TextButton(enabled = idle, onClick = { story.chat.clear(); story.asked = emptyList(); story.mergeAsked = false }) { Text("محادثة جديدة") }
                    OutlinedTextField(value = request, onValueChange = { request = it.take(500) }, enabled = idle,
                        label = { Text("كلّم المخرج: اسأله أو اطلب تعديلاً") }, modifier = Modifier.fillMaxWidth())
                    undo?.let { back -> TextButton(enabled = idle, onClick = {
                        back()
                        undo = null
                        story.asked = emptyList()
                        story.mergeAsked = false
                        // Tell the director too, so later answers do not assume the change is still there.
                        story.chat.lastOrNull()?.let { story.chat[story.chat.lastIndex] = false to (it.second + " (تراجع المستخدم عن هذا التعديل)") }
                    }) { Text("تراجع عن تعديل الخطة") } }
                    TextButton(enabled = idle && request.trim().length >= 3, onClick = {
                        working = true
                        error = ""
                        scope.launch {
                            val back = snapshotPlan(story)
                            fun state() = listOf(story.title, story.music, story.logo, story.voiceOver,
                                story.shots.map { Triple(it, it.prompt, it.narration) })
                            val before = state()
                            error = reviseStory(context, story, request.trim())
                            if (error.isEmpty()) {
                                request = ""
                                if (before != state()) undo = back
                            }
                            working = false
                        }
                    }) { Text("أرسل") }
                    val proposed = story.asked.filter { it in shots }
                    if (proposed.isNotEmpty()) {
                        var price by remember(story.asked, quality, seconds) { mutableStateOf<Int?>(null) }
                        LaunchedEffect(story.asked, quality, seconds) { price = fetchVideoQuote(quality, seconds, "generate") }
                        Text("المشاهد المقترحة للتوليد: " + proposed.joinToString("، ") { (shots.indexOf(it) + 1).toString() })
                        Button(enabled = idle, onClick = {
                            story.asked = emptyList()
                            working = true
                            stop = false
                            scope.launch {
                                var made = 0
                                for (shot in proposed) {
                                    if (stop || shot !in shots || !make(shot)) break
                                    made++
                                }
                                story.chat.lastOrNull()?.let {
                                    story.chat[story.chat.lastIndex] = false to (it.second + " (وُلّد " + made + " من " + proposed.size + ")")
                                }
                                working = false
                            }
                        }) { Text("ولّد الآن" + (price?.let { " (نحو " + it * proposed.size + " نقطة)" } ?: " (يُخصم من رصيدك)")) }
                        TextButton(enabled = idle, onClick = { story.asked = emptyList() }) { Text("ليس الآن") }
                    }
                    val filmed = shots.filter { it.video != null }
                    if (story.mergeAsked && proposed.isEmpty() && filmed.size >= 2) {
                        val missing = shots.size - filmed.size
                        if (missing > 0) Text("مشاهد بلا فيديو لن تدخل الفيلم: " + missing)
                        Button(enabled = idle, onClick = {
                            story.mergeAsked = false
                            working = true
                            stop = false
                            error = ""
                            scope.launch {
                                // Make the narration and music that are missing or were changed, then merge.
                                if (story.voiceOver) for (shot in filmed) {
                                    if (stop || error.isNotEmpty()) break
                                    if (shot.voice != null || shot.narration.isBlank()) continue
                                    val (uri, message) = speak(context, shot.narration)
                                    if (uri != null) shot.voice = uri else error = message
                                }
                                if (!stop && error.isEmpty() && story.music.isNotBlank() && story.musicFile == null) {
                                    val (uri, message) = createMusic(context, story.music.take(500))
                                    if (uri != null) story.musicFile = keep(context, uri) else error = message
                                }
                                working = false
                                if (!stop && error.isEmpty()) onFilm(filmed, story.musicFile)
                            }
                        }) { Text("ادمج الفيلم (قد يُخصم للتعليق والموسيقى الناقصين)") }
                    }
                }
                Text("كل توليد قد يُخصم من رصيدك.", style = MaterialTheme.typography.bodySmall)
                }
                if (tab == 1) {
                TextButton(enabled = idle, onClick = { browsing = true }) { Text("مكتبة الوسائط") }
                var selected by remember { mutableStateOf<Shot?>(null) }
                var previewing by remember { mutableStateOf(false) }
                val ready = shots.filter { it.video != null }
                if (previewing) FilmPreview(ready, story.musicFile, story.voiceOver) { previewing = false }
                if (shots.isNotEmpty()) {
                    Text("الخط الزمني (اضغط مطولاً واسحب لإعادة الترتيب)", fontWeight = FontWeight.SemiBold)
                    OutlinedButton(enabled = idle && ready.isNotEmpty(), onClick = { selected = null; previewing = true }) { Text("▶ معاينة الفيلم") }
                    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        val rtl = androidx.compose.ui.platform.LocalLayoutDirection.current == androidx.compose.ui.unit.LayoutDirection.Rtl
                        shots.toList().forEach { s ->
                            key(s) {
                                var moved by remember { mutableFloatStateOf(0f) }
                                var wide by remember { mutableIntStateOf(1) }
                                Box(Modifier.onSizeChanged { wide = maxOf(1, it.width) }.pointerInput(s, idle, rtl) {
                                    if (idle) detectDragGesturesAfterLongPress(onDragStart = { moved = 0f }) { change, drag ->
                                        change.consume()
                                        moved += if (rtl) -drag.x else drag.x
                                        if (kotlin.math.abs(moved) > wide * 0.7f) {
                                            val other = shots.getOrNull(shots.indexOf(s) + if (moved > 0) 1 else -1)
                                            if (other != null) {
                                                val from = shots.indexOf(s)
                                                val to = shots.indexOf(other)
                                                shots.add(to, shots.removeAt(from))
                                            }
                                            moved = 0f
                                        }
                                    }
                                }) {
                                    val clip = s.video
                                    val label = "مشهد " + (shots.indexOf(s) + 1)
                                    val tap = { selected = if (selected === s) null else s }
                                    if (clip != null) Thumbnail(clip, selected === s, label, tap)
                                    else Surface(onClick = tap, shape = RoundedCornerShape(8.dp),
                                        color = if (selected === s) MaterialTheme.colorScheme.primaryContainer
                                                else MaterialTheme.colorScheme.surfaceVariant) {
                                        Text(label + "\nلم يولّد", Modifier.padding(16.dp), style = MaterialTheme.typography.bodySmall)
                                    }
                                }
                            }
                        }
                    }
                    selected?.takeIf { it.video != null && it in shots }?.let { s ->
                        ClipEditor(s)
                        var change by remember(s) { mutableStateOf("") }
                        var sure by remember(s) { mutableStateOf(false) }
                        OutlinedTextField(value = change, onValueChange = { change = it.take(500); sure = false }, enabled = idle,
                            label = { Text("عدّل الفيديو: أضف، احذف، غيّر الكاميرا") }, modifier = Modifier.fillMaxWidth())
                        TextButton(enabled = idle && change.trim().length >= 3 && s.jobId.isEmpty(), onClick = {
                            if (!sure) sure = true else {
                                sure = false
                                working = true
                                error = ""
                                scope.launch {
                                    when (val result = requestAiVideo(context, change.trim(), quality, seconds, s.video, onJob = { s.jobId = it })) {
                                        is AiVideoResult.Ready -> s.accept(keep(context, result.uri))
                                        is AiVideoResult.Failed -> error = result.message
                                    }
                                    working = false
                                }
                            }
                        }) { Text(if (sure) "أكّد: يُحسب كمقطع 15 ثانية" else "طبّق التعديل") }
                        Row {
                            val at = shots.indexOf(s)
                            TextButton(enabled = idle && at > 0, onClick = { shots.add(at - 1, shots.removeAt(at)) }) { Text("قدّم") }
                            TextButton(enabled = idle && at < shots.size - 1, onClick = { shots.add(at + 1, shots.removeAt(at)) }) { Text("أخّر") }
                        }
                    }
                }
                ModelChips(idle)
                // A tapped shot shows alone; otherwise all shots are listed
                val only = selected?.takeIf { it in shots }
                if (only != null) TextButton(onClick = { selected = null }) { Text("عرض كل المشاهد") }
                shots.withIndex().filter { only == null || it.value === only }.forEach { (index, shot) ->
                    Text("مشهد " + (index + 1) + if (shot.video != null) " ✓" else "", fontWeight = FontWeight.SemiBold)
                    OutlinedTextField(
                        value = shot.prompt, onValueChange = { shot.prompt = it.take(500) }, enabled = idle,
                        label = { Text("وصف المشهد") }, modifier = Modifier.fillMaxWidth()
                    )
                    OutlinedTextField(
                        value = shot.caption, onValueChange = { shot.caption = it.take(60) }, enabled = idle,
                        label = { Text("نص متحرك على المشهد (مجاني)") }, modifier = Modifier.fillMaxWidth()
                    )
                    if (story.voiceOver) {
                        OutlinedTextField(
                            value = shot.narration, onValueChange = { shot.narration = it.take(300); shot.voice = null },
                            enabled = idle, label = { Text("نص الراوي") }, modifier = Modifier.fillMaxWidth()
                        )
                        TextButton(enabled = idle && shot.narration.isNotBlank() && shot.voice == null, onClick = {
                            working = true
                            error = ""
                            scope.launch {
                                val (uri, message) = speak(context, shot.narration)
                                if (uri != null) shot.voice = uri else error = message
                                working = false
                            }
                        }) { Text(if (shot.voice == null) "سجّل الصوت (نقطة)" else "الصوت ✓") }
                    }
                    Row(Modifier.horizontalScroll(rememberScrollState())) {
                        library.forEach { item ->
                            TextButton(enabled = idle, onClick = { shot.prompt = (shot.prompt + " @" + item.name).trim().take(500) }) { Text("@" + item.name) }
                        }
                    }
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        CAMERA_MOVES.forEach { (label, move) ->
                            FilterChip(
                                selected = shot.camera == move, enabled = idle,
                                onClick = { shot.camera = if (shot.camera == move) "" else move },
                                label = { Text(label) }
                            )
                        }
                    }
                    Row(modifier = Modifier.horizontalScroll(rememberScrollState())) {
                        TextButton(enabled = idle, onClick = { picking = shot; pickImage.launch("image/*") }) {
                            Text(if (shot.image == null) "البداية" else "البداية ✓")
                        }
                        TextButton(enabled = idle, onClick = { picking = shot; pickEnd.launch("image/*") }) {
                            Text(if (shot.endImage == null) "النهاية" else "النهاية ✓")
                        }
                        TextButton(enabled = idle && shot.prompt.trim().length >= 3, onClick = { generate(shot) }) {
                            Text(if (shot.video == null) "ولّد" else "أعد التوليد")
                        }
                        TextButton(enabled = idle && shot.video != null, onClick = { nextAction = ""; extending = shot }) { Text("مدّد") }
                        TextButton(enabled = idle && index > 0, onClick = { shots.add(index - 1, shots.removeAt(index)) }) {
                            Text("↑")
                        }
                        TextButton(enabled = idle && shots.size > 1, onClick = { shots.removeAt(index) }) { Text("حذف") }
                    }
                    Row(modifier = Modifier.horizontalScroll(rememberScrollState())) {
                        TextButton(enabled = idle && shot.prompt.trim().length >= 3, onClick = {
                            working = true
                            error = ""
                            scope.launch {
                                val (uri, message) = characterImage(context, shot.prompt,
                                    story.style + ". Film still, " + story.aspect + " composition. " + story.heroLook + ". ")
                                if (uri != null) { shot.image = uri; shot.continuation = false } else error = message
                                working = false
                            }
                        }) { Text("ارسم البداية (نقطتان)") }
                        if (shot.image != null) TextButton(enabled = idle, onClick = { painting = shot }) { Text("عدّل الصورة") }
                        if (shot.video != null) TextButton(enabled = idle, onClick = { instruction = ""; editing = shot }) { Text("عدّل") }
                        TextButton(enabled = idle && shot.prompt.trim().length >= 3, onClick = { askCopies(shot) }) { Text("ولّد " + copies + " نسخ") }
                        TextButton(enabled = idle, onClick = { copies = if (copies == 4) 2 else copies + 1 }) { Text("العدد: " + copies) }
                        if (shot.takes.isNotEmpty()) TextButton(enabled = idle, onClick = {
                            val previous = shot.takes.removeAt(0)
                            shot.video?.let { shot.takes.add(it) }
                            shot.video = previous
                            shot.trimStart = 0f
                            shot.trimEnd = 1f
                        }) { Text("نسخة أخرى (" + shot.takes.size + ")") }
                    }
                    if (busy === shot) LinearProgressIndicator(Modifier.fillMaxWidth())
                }
                OutlinedButton(enabled = idle, onClick = { shots.add(Shot()) }) { Text("+ مشهد") }
                Button(
                    enabled = idle && missing.isNotEmpty() && missing.all { it.prompt.trim().length >= 3 },
                    onClick = {
                        scope.launch {
                            val one = fetchVideoQuote(quality, seconds, "generate")
                            estimate = "سيتم توليد " + missing.size + " مشهد. " +
                                if (one != null) "التكلفة التقريبية: " + (one * missing.size) + " نقطة."
                                else "تعذر حساب التكلفة، وسيُخصم كل مشهد من رصيدك."
                        }
                    }
                ) { Text("ولّد الكل وادمج") }
                }
                if (tab == 2) {
                Text("الأسلوب")
                Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    STYLES.forEach { (label, words) ->
                        FilterChip(selected = story.style == words, enabled = idle, onClick = { story.style = words }, label = { Text(label) })
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("9:16", "16:9").forEach { a ->
                        FilterChip(selected = story.aspect == a, enabled = idle, onClick = { story.aspect = a }, label = { Text(a) })
                    }
                }
                Row {
                    TextButton(enabled = idle, onClick = { pickRefs.launch("image/*") }) {
                        Text("صور مرجعية (" + story.refs.size + "/3)")
                    }
                    if (story.refs.isNotEmpty()) TextButton(enabled = idle, onClick = { story.refs.clear() }) { Text("مسح") }
                }
                IngredientLibrary(idle, library)
                OutlinedTextField(
                    value = story.heroLook, onValueChange = { story.heroLook = it.take(150) }, enabled = idle,
                    label = { Text("وصف الشخصية (ثابت)") }, modifier = Modifier.fillMaxWidth()
                )
                FilterChip(selected = story.voiceOver, enabled = idle, onClick = { story.voiceOver = !story.voiceOver },
                    label = { Text("تعليق صوتي") })
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(enabled = idle, onClick = { pickLogo.launch("image/*") }) {
                        Text(if (story.logo == null) "أضف شعاراً" else "غيّر الشعار")
                    }
                    if (story.logo != null) TextButton(enabled = idle, onClick = { story.logo = null }) { Text("أزل الشعار") }
                }
                OutlinedTextField(value = story.title, onValueChange = { story.title = it.take(40) }, enabled = idle,
                    label = { Text("عنوان افتتاحي (اختياري)") }, singleLine = true, modifier = Modifier.fillMaxWidth())
                TextButton(onClick = { more = !more }) { Text(if (more) "خيارات متقدمة ▲" else "خيارات متقدمة ▼") }
                if (more) {
                FilterChip(selected = filmFade, enabled = idle, onClick = { filmFade = !filmFade }, label = { Text("انتقال تلاشي") })
                FilterChip(selected = beatCut, enabled = idle, onClick = { beatCut = !beatCut }, label = { Text("قطع على إيقاع الموسيقى") })
                FilterChip(selected = squareFollow, enabled = idle, onClick = { squareFollow = !squareFollow },
                    label = { Text("فيلم 1:1 يتتبع الشخصية") })
                    FilterChip(selected = directorWatches, enabled = idle, onClick = { directorWatches = !directorWatches },
                        label = { Text("المخرج يشاهد المشاهد المولّدة") })
                    FilterChip(selected = directorListens, enabled = idle, onClick = { directorListens = !directorListens },
                        label = { Text("المخرج يسمع الصوت") })
                }
                }
            }
        }
        }
    }
}

@Composable
private fun AiCreateDialog(onStoryboard: () -> Unit, onDismiss: () -> Unit, onVideo: (Uri) -> Unit, onMusic: (Uri) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var prompt by remember { mutableStateOf("") }
    var image by remember { mutableStateOf<Uri?>(null) }
    var audio by remember { mutableStateOf<Uri?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf("") }
    val pickImage = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { image = it }
    val pickAudio = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { audio = it }
    val ready = !busy && prompt.trim().length >= 3

    fun launchJob(job: suspend () -> Pair<Uri?, String>, done: (Uri) -> Unit) {
        busy = true
        error = ""
        scope.launch {
            val (uri, message) = job()
            busy = false
            if (uri != null) { done(uri); onDismiss() } else error = message
        }
    }

    AlertDialog(
        onDismissRequest = { if (!busy) onDismiss() },
        title = { Text("إبداع بالذكاء الاصطناعي") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(enabled = !busy, onClick = onStoryboard) { Text("🎬 لوحة المشاهد") }
                OutlinedTextField(
                    value = prompt, onValueChange = { prompt = it.take(500) }, enabled = !busy,
                    label = { Text("الوصف") }, modifier = Modifier.fillMaxWidth()
                )
                OutlinedButton(enabled = !busy, onClick = { pickImage.launch("image/*") }) {
                    Text(if (image == null) "اختر صورة" else "تم اختيار الصورة ✓")
                }
                OutlinedButton(enabled = !busy, onClick = { pickAudio.launch("audio/*") }) {
                    Text(if (audio == null) "اختر صوتاً" else "تم اختيار الصوت ✓")
                }
                Button(
                    enabled = ready && (image != null || audio != null),
                    onClick = { launchJob({ createFromRefs(context, prompt.trim(), image, audio) }, onVideo) }
                ) { Text("اصنع الفيديو") }
                Button(
                    enabled = ready,
                    onClick = { launchJob({ createMusic(context, prompt.trim()) }, onMusic) }
                ) { Text("اصنع موسيقى") }
                Text("قد يُخصم من رصيدك.", style = MaterialTheme.typography.bodySmall)
                if (busy) LinearProgressIndicator(Modifier.fillMaxWidth())
                if (error.isNotEmpty()) Text(error, color = MaterialTheme.colorScheme.error)
            }
        },
        confirmButton = {},
        dismissButton = { TextButton(enabled = !busy, onClick = onDismiss) { Text("إغلاق") } }
    )
}

/** Sends the request; returns null when the job started, otherwise an error message. */
private fun startJob(request: Request, onJob: (String) -> Unit = {}): String? =
    studioHttp.newCall(request).execute().use { resp ->
        if (!resp.isSuccessful) return@use httpErrorMessage(resp.code)
        // Free jobs have no id; they can only arrive as a notification.
        val json = try { JSONObject(resp.body?.string().orEmpty()) } catch (e: org.json.JSONException) { JSONObject() }
        if (!json.isNull("jobId")) onJob(json.optString("jobId"))
        null
    }

/** Waits for a paid job. onJob("") forgets it once the server says it can never deliver. */
private suspend fun awaitJob(context: Context, jobId: String, onJob: (String) -> Unit): Pair<Uri?, String> = withContext(Dispatchers.IO) {
    val url = videoApiUrl("video-job") + "?jobId=" + jobId + "&deviceId=" + Uri.encode(studioDeviceId(context))
    repeat(60) {
        try {
            val answer = studioHttp.newCall(Request.Builder().url(url).build()).execute().use { resp ->
                if (resp.code == 404) JSONObject().put("status", "failed")
                else if (resp.isSuccessful) JSONObject(resp.body?.string().orEmpty()) else JSONObject()
            }
            when (answer.optString("status")) {
                "completed" -> return@withContext download(context, answer.getString("url"), ".mp4") to ""
                "failed" -> {
                    onJob("")
                    return@withContext null to "فشل توليد هذا المشهد"
                }
            }
        } catch (e: java.io.IOException) {
            android.util.Log.w("Storyboard", "job check failed", e)
        } catch (e: org.json.JSONException) {
            android.util.Log.w("Storyboard", "bad job answer", e)
        }
        delay(10_000L)
    }
    null to "الفيديو ما زال قيد التوليد. اضغط «ولّد» لاحقاً لاستلامه دون دفع جديد."
}

private fun download(context: Context, url: String, suffix: String): Uri {
    val out = File(context.cacheDir, "ai_" + System.currentTimeMillis() + suffix)
    URL(url).openStream().use { input -> out.outputStream().use { input.copyTo(it) } }
    return Uri.fromFile(out)
}

private suspend fun createFromRefs(context: Context, prompt: String, image: Uri?, audio: Uri?, quality: String = "", seconds: Int = 0,
    aspect: String = "", refs: List<Uri> = emptyList(), lastFrame: Uri? = null,
    onJob: (String) -> Unit = {}): Pair<Uri?, String> {
    val seen = VideoReadyBus.events.replayCache.map { it.url }.toSet()
    val device = studioDeviceId(context)
    var job = ""
    return try {
        withContext(Dispatchers.IO) {
            val temps = mutableListOf<File>()
            try {
                val form = MultipartBody.Builder().setType(MultipartBody.FORM)
                    .addFormDataPart("tier", videoTier)
                    .addFormDataPart("prompt", prompt)
                    .addFormDataPart("deviceId", device)
                    .addFormDataPart("licenseKey", studioLicenseKey())
                if (quality.isNotEmpty()) form.addFormDataPart("quality", quality)
                if (seconds > 0) form.addFormDataPart("duration", seconds.toString())
                fun attach(field: String, uri: Uri?, fallback: String) {
                    if (uri == null) return
                    val file = File.createTempFile("ref_", null, context.cacheDir).also { temps.add(it) }
                    context.contentResolver.openInputStream(uri)!!.use { i -> file.outputStream().use { i.copyTo(it) } }
                    val mime = context.contentResolver.getType(uri)
                        ?: android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(uri.lastPathSegment.orEmpty().substringAfterLast('.'))
                        ?: fallback
                    form.addFormDataPart(field, field, file.asRequestBody(mime.toMediaType()))
                }
                attach("image", image, "image/jpeg")
                attach("audio", audio, "audio/mpeg")
                attach("lastFrame", lastFrame, "image/jpeg")
                refs.forEach { attach("ref", it, "image/jpeg") }
                if (aspect.isNotEmpty()) form.addFormDataPart("aspectRatio", aspect)
                val failed = startJob(Request.Builder().url(videoApiUrl("generate-video-ref")).post(form.build()).build()) { job = it; onJob(it) }
                if (failed != null) return@withContext null to failed
            } finally {
                temps.forEach { it.delete() }
            }
            if (job.isNotEmpty()) return@withContext awaitJob(context, job, onJob)
            val event = withTimeoutOrNull(600_000L) { VideoReadyBus.events.first { it.url !in seen } }
                ?: return@withContext null to "انتهت مهلة الانتظار. سيصلك إشعار إن نجح الطلب."
            download(context, event.url, ".mp4") to ""
        }
    } catch (e: java.io.IOException) {
        null to ("تعذر الاتصال أو قراءة الملف: " + (e.message ?: ""))
    }
}

private suspend fun createMusic(context: Context, prompt: String): Pair<Uri?, String> {
    val seen = MusicReadyBus.events.replayCache.map { it.url }.toSet()
    val device = studioDeviceId(context)
    return try {
        withContext(Dispatchers.IO) {
            val json = JSONObject().put("prompt", prompt).put("deviceId", device).put("licenseKey", studioLicenseKey())
            val body = json.toString().toRequestBody("application/json; charset=utf-8".toMediaType())
            val failed = startJob(Request.Builder().url(videoApiUrl("generate-music")).post(body).build())
            if (failed != null) return@withContext null to failed
            val event = withTimeoutOrNull(600_000L) { MusicReadyBus.events.first { it.url !in seen } }
                ?: return@withContext null to "انتهت مهلة الانتظار. سيصلك إشعار إن نجح الطلب."
            download(context, event.url, ".audio") to ""
        }
    } catch (e: java.io.IOException) {
        null to ("تعذر الاتصال بالخادم: " + (e.message ?: ""))
    }
}

@Composable
private fun ModelChips(enabled: Boolean) {
    Text("نموذج التوليد (الخصم حسب الاستهلاك الفعلي، والسعر المعروض تقديري)", style = MaterialTheme.typography.bodySmall)
    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        listOf("" to "تلقائي", "fast" to "سريع (Veo Lite)", "high" to "جودة عالية (Seedance)").forEach { (id, label) ->
            FilterChip(selected = videoTier == id, enabled = enabled, onClick = { videoTier = id }, label = { Text(label) })
        }
    }
}

@Composable
private fun ToolButton(
    label: String,
    icon: ImageVector,
    selected: Boolean,
    onClick: () -> Unit
) {
    val tint = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
    Column(
        modifier = Modifier
            .clip(RoundedCornerShape(12.dp))
            .clickable(onClick = onClick)
            .padding(horizontal = 6.dp, vertical = 6.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Icon(icon, contentDescription = label, tint = tint)
        Text(label, color = tint, style = MaterialTheme.typography.labelSmall)
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// AI video: generate-video / edit-video / video-pricing on the Zevorix server
// ─────────────────────────────────────────────────────────────────────────────
private sealed class AiVideoResult {
    class Ready(val uri: Uri) : AiVideoResult()
    class Failed(val message: String) : AiVideoResult()
}

private val studioHttp: OkHttpClient by lazy {
    // Failover: Enzonic first, then Render (ServerFailoverInterceptor is generated by setup.py).
    OkHttpClient.Builder().addInterceptor(com.zevorix.assistant.ServerFailoverInterceptor())
        .connectTimeout(60, TimeUnit.SECONDS)
        .readTimeout(240, TimeUnit.SECONDS)
        .writeTimeout(300, TimeUnit.SECONDS)
        .build()
}

/** BuildConfig.VIDEO_SERVER_URL (fallback below) points at generate-video; the sibling endpoints share its base. */
private fun videoApiUrl(endpoint: String): String {
    val base = BuildConfig.VIDEO_SERVER_URL.ifBlank {
        "https://voiceassistantfinal.enzonic.dev/generate-video"
    }
    val url = if (base.contains("generate-video")) base.replace("generate-video", endpoint)
    else base.trimEnd('/') + "/" + endpoint
    // The Render server mounts every route under /api/.
    return if (url.contains("/api/")) url else url.replace("/" + endpoint, "/api/" + endpoint)
}

private suspend fun studioDeviceId(context: Context): String =
    CreditsManager.currentDeviceId().ifBlank {
        withContext(Dispatchers.IO) {
            android.provider.Settings.Secure.getString(
                context.contentResolver,
                android.provider.Settings.Secure.ANDROID_ID
            ).orEmpty()
        }
    }

private fun studioLicenseKey(): String = LicenseManager.getBackendKey()

private fun httpErrorMessage(code: Int): String = when (code) {
    402 -> "الرصيد غير كافٍ أو الميزة تتطلب اشتراكاً"
    401, 403 -> "الترخيص غير صالح أو مرتبط بجهاز آخر"
    400 -> "طلب غير صالح (الوصف من 3 إلى 500 حرف)"
    413 -> "حجم الفيديو كبير (الحد الأقصى 100MB)"
    503 -> "الخدمة غير مهيأة على الخادم"
    else -> "خطأ من الخادم ($code)"
}

private suspend fun fetchVideoQuote(quality: String, seconds: Int, mode: String): Int? = withContext(Dispatchers.IO) {
    try {
        val request = Request.Builder()
            .url(videoApiUrl("video-pricing") + "?quality=" + quality + "&duration=" + seconds + "&mode=" + mode)
            .get()
            .build()
        // newBuilder() keeps the failover interceptor; shorter timeouts for this small request.
        val quoteHttp = studioHttp.newBuilder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .build()
        quoteHttp.newCall(request).execute().use { resp ->
            if (!resp.isSuccessful) return@withContext null
            val json = JSONObject(resp.body?.string().orEmpty())
            json.optJSONObject("quote")?.optInt("cost", -1)?.takeIf { it > 0 }
        }
    } catch (e: Exception) {
        null
    }
}

/** Starts the job on the server. Returns null when it started, otherwise an error message. */
private suspend fun startAiVideoJob(
    context: Context,
    prompt: String,
    quality: String,
    seconds: Int,
    sourceUri: Uri?,
    aspect: String = "",
    extendSeconds: Int = 0,
    onJob: (String) -> Unit = {}
): String? {
    val deviceId = studioDeviceId(context)
    val license = studioLicenseKey()
    var tmp: File? = null
    return try {
        val request = if (sourceUri == null) {
            val json = JSONObject()
                .put("prompt", prompt)
                .put("deviceId", deviceId)
                .put("licenseKey", license)
                .put("quality", quality)
                .put("duration", seconds)
                .put("aspectRatio", aspect)
                .put("tier", videoTier)
            Request.Builder()
                .url(videoApiUrl("generate-video"))
                .post(json.toString().toRequestBody("application/json; charset=utf-8".toMediaType()))
                .build()
        } else {
            val src = File(context.cacheDir, "edit_src_" + System.currentTimeMillis() + ".mp4")
            tmp = src
            val input = context.contentResolver.openInputStream(sourceUri)
                ?: return "تعذر قراءة الفيديو المحدد"
            input.use { i -> src.outputStream().use { o -> i.copyTo(o) } }
            val form = MultipartBody.Builder().setType(MultipartBody.FORM)
                .addFormDataPart("prompt", prompt)
                .addFormDataPart("deviceId", deviceId)
                .addFormDataPart("licenseKey", license)
                .addFormDataPart("quality", quality)
                .addFormDataPart("duration", (if (extendSeconds > 0) extendSeconds else seconds).toString())
                .addFormDataPart("sourceSeconds", ((mediaDurationMs(context, sourceUri) + 999) / 1000).toString())
                .apply { if (extendSeconds > 0) addFormDataPart("task", "extend") }
                .addFormDataPart("video", "video.mp4", src.asRequestBody("video/mp4".toMediaType()))
                .build()
            Request.Builder().url(videoApiUrl("edit-video")).post(form).build()
        }
        startJob(request, onJob)
    } catch (e: Exception) {
        "تعذر الاتصال بالخادم: " + (e.message ?: "")
    } finally {
        tmp?.delete()
    }
}

/**
 * The server answers at once ("started") and pushes the finished video through FCM,
 * which ZevorixFirebaseMessagingService forwards to VideoReadyBus. We wait for that event here.
 */
private suspend fun requestAiVideo(
    context: Context,
    prompt: String,
    quality: String,
    seconds: Int,
    sourceUri: Uri?,
    aspect: String = "",
    extendSeconds: Int = 0,
    onJob: (String) -> Unit = {}
): AiVideoResult {
    val seen = VideoReadyBus.events.replayCache.map { it.url }.toSet()
    var job = ""
    val error = withContext(Dispatchers.IO) {
        startAiVideoJob(context, prompt.take(500), quality, seconds, sourceUri, aspect, extendSeconds) { job = it; onJob(it) }
    }
    if (error != null) return AiVideoResult.Failed(error)
    if (job.isNotEmpty()) {
        return try {
            val (uri, message) = awaitJob(context, job, onJob)
            if (uri != null) AiVideoResult.Ready(uri) else AiVideoResult.Failed(message)
        } catch (e: java.io.IOException) {
            AiVideoResult.Failed("تعذر تنزيل الفيديو")
        }
    }

    val event = withTimeoutOrNull(600_000L) {
        VideoReadyBus.events.first { it.url !in seen }
    } ?: return AiVideoResult.Failed("انتهت مهلة الانتظار. إن نجح التوليد سيصلك إشعار ويظهر الفيديو في المحادثة.")

    return withContext(Dispatchers.IO) {
        try {
            val outFile = File(context.cacheDir, "ai_video_" + System.currentTimeMillis() + ".mp4")
            URL(event.url).openStream().use { input ->
                outFile.outputStream().use { output -> input.copyTo(output) }
            }
            AiVideoResult.Ready(Uri.fromFile(outFile))
        } catch (e: Exception) {
            AiVideoResult.Failed("تعذر تنزيل الفيديو الجاهز: " + (e.message ?: ""))
        }
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Export (Media3 Transformer)
// ─────────────────────────────────────────────────────────────────────────────
// ─────────────────────────────────────────────────────────────────────────────
// Merge (Media3 Transformer): clips -> one sequence -> cache file, loaded back into the editor
// ─────────────────────────────────────────────────────────────────────────────
@OptIn(UnstableApi::class)
private fun quieter(volume: Float) = ChannelMixingAudioProcessor().apply {
    putChannelMixingMatrix(ChannelMixingMatrix.create(1, 1).scaleBy(volume))
    putChannelMixingMatrix(ChannelMixingMatrix.create(2, 2).scaleBy(volume))
}

/** Smaller side of the video in pixels (rotation does not change it), or 0 when it cannot be read. */
private fun shortSide(context: Context, uri: Uri): Int {
    val retriever = MediaMetadataRetriever()
    return try {
        retriever.setDataSource(context, uri)
        val w = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH)?.toIntOrNull() ?: 0
        val h = retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT)?.toIntOrNull() ?: 0
        minOf(w, h)
    } catch (e: RuntimeException) {
        0
    } finally {
        retriever.release()
    }
}

/** Text height for export: 72 px at a 1080 px short side, scaled to the real output frame. */
private fun textSizePx(context: Context, uri: Uri, ratio: Float?, crop: Boolean): Int {
    val retriever = MediaMetadataRetriever()
    return try {
        retriever.setDataSource(context, uri)
        fun read(key: Int) = retriever.extractMetadata(key)?.toIntOrNull() ?: 0
        var w = read(MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH).toFloat()
        var h = read(MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT).toFloat()
        if (read(MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION) % 180 != 0) w = h.also { h = w }
        if (w <= 0f || h <= 0f) return 72
        if (ratio != null) {
            // Fit widens the short direction, crop cuts the long one
            if ((ratio > w / h) != crop) w = h * ratio else h = w / ratio
        }
        (minOf(w, h) * 72f / 1080f).toInt().coerceAtLeast(12)
    } catch (e: RuntimeException) {
        72
    } finally {
        retriever.release()
    }
}

private fun mergeVideos(
    context: Context,
    clips: List<MergeClip>,
    size: String,
    voice: Uri? = null,
    fade: Boolean = false,
    logo: Uri? = null,
    title: String = "",
    captions: List<String> = emptyList(),
    follow: List<List<Spot>> = emptyList(),
    onSuccess: (File) -> Unit,
    onError: (String) -> Unit
) {
    val outFile = File(context.cacheDir, "zevorix_merge_" + System.currentTimeMillis() + ".mp4")
    // 1080p output when any source clip is 1080p or larger, so paid HD shots are not scaled down to 720p.
    val fullHd = clips.any { shortSide(context, it.uri) >= 1080 }
    val long = if (fullHd) 1920 else 1280
    val short = if (fullHd) 1080 else 720
    val w: Int
    val h: Int
    when (size) {
        "9:16" -> { w = short; h = long }
        "1:1" -> { w = 1080; h = 1080 }
        else -> { w = long; h = short }
    }

    // Every clip is scaled to the same canvas so clips of different sizes/orientations can be joined.
    val mark = logo?.let { readPicture(context, it) }
    val items = clips.mapIndexed { index, clip ->
        val fit = Presentation.createForWidthAndHeight(w, h,
            if (follow.isEmpty()) Presentation.LAYOUT_SCALE_TO_FIT else Presentation.LAYOUT_SCALE_TO_FIT_WITH_CROP)
        val track = follow.getOrNull(index).orEmpty().takeIf { it.isNotEmpty() }?.let { Follow(it, clip.startMs) }
        EditedMediaItem.Builder(clipped(clip.uri, clip.startMs, clip.endMs))
            .setEffects(Effects(if (voice != null) listOf<AudioProcessor>(quieter(0.35f)) else emptyList(), listOfNotNull<Effect>(track, fit, if (fade && clips.size > 1 && clip.durationMs > 0) Fade(clip.durationMs * 1000) else null,
                brandEffect(mark, if (index == 0) title else "", w, h, clip.durationMs, captions.getOrNull(index) ?: clip.caption))))
            .build()
    }
    val sequences = mutableListOf(EditedMediaItemSequence(items))
    if (voice != null) sequences.add(EditedMediaItemSequence(listOf(EditedMediaItem.Builder(MediaItem.fromUri(voice)).build())))
    val composition = Composition.Builder(sequences).build()

    val transformer = Transformer.Builder(context)
        .addListener(object : Transformer.Listener {
            override fun onCompleted(composition: Composition, exportResult: ExportResult) {
                onSuccess(outFile)
            }

            override fun onError(
                composition: Composition,
                exportResult: ExportResult,
                exportException: ExportException
            ) {
                outFile.delete()
                onError(exportException.localizedMessage ?: "فشل الدمج")
            }
        })
        .build()

    transformer.start(composition, outFile.absolutePath)
}

// ─────────────────────────────────────────────────────────────────────────────
// Translate / Dub: POST <base>/api/translate-video, result is pushed via FCM -> VideoReadyBus
// ─────────────────────────────────────────────────────────────────────────────
private fun translateErrorMessage(code: Int): String = when (code) {
    404, 501 -> "ميزة الترجمة والدبلجة غير مفعّلة على الخادم بعد"
    422 -> "لم يتم العثور على كلام واضح في الفيديو (أُعيد رصيدك)"
    413 -> "الفيديو كبير أو طويل جداً للترجمة (الحد الأقصى 3 دقائق)"
    429 -> "الخادم مشغول بمعالجة فيديو آخر، حاول بعد دقيقة"
    502 -> "تعذر تفريغ الكلام من الفيديو (أُعيد رصيدك)"
    else -> httpErrorMessage(code)
}

/** Starts the translate job on the server. Returns null when it started, otherwise an error message. */
private suspend fun startTranslateJob(
    context: Context,
    sourceUri: Uri,
    mode: String,
    targetLang: String,
    voice: String,
    originalVolume: Float
): String? {
    val deviceId = studioDeviceId(context)
    val license = studioLicenseKey()
    val src = File(context.cacheDir, "translate_src_" + System.currentTimeMillis() + ".mp4")
    return try {
        val input = context.contentResolver.openInputStream(sourceUri)
            ?: return "تعذر قراءة الفيديو المحدد"
        input.use { i -> src.outputStream().use { o -> i.copyTo(o) } }
        val form = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("deviceId", deviceId)
            .addFormDataPart("licenseKey", license)
            .addFormDataPart("mode", mode)
            .addFormDataPart("sourceLang", "auto")
            .addFormDataPart("targetLang", targetLang)
            .addFormDataPart("voice", voice)
            .addFormDataPart("originalVolume", originalVolume.toString())
            .addFormDataPart("video", "video.mp4", src.asRequestBody("video/mp4".toMediaType()))
            .build()
        val request = Request.Builder().url(videoApiUrl("translate-video")).post(form).build()
        studioHttp.newCall(request).execute().use { resp ->
            if (resp.isSuccessful) null else translateErrorMessage(resp.code)
        }
    } catch (e: Exception) {
        "تعذر الاتصال بالخادم: " + (e.message ?: "")
    } finally {
        src.delete()
    }
}

private suspend fun requestTranslatedVideo(
    context: Context,
    sourceUri: Uri,
    mode: String,
    targetLang: String,
    voice: String,
    originalVolume: Float
): AiVideoResult {
    val seen = VideoReadyBus.events.replayCache.map { it.url }.toSet()
    val error = withContext(Dispatchers.IO) {
        startTranslateJob(context, sourceUri, mode, targetLang, voice, originalVolume)
    }
    if (error != null) return AiVideoResult.Failed(error)

    val event = withTimeoutOrNull(900_000L) {
        VideoReadyBus.events.first { it.url !in seen }
    } ?: return AiVideoResult.Failed("انتهت مهلة الانتظار. إن نجحت المعالجة سيصلك إشعار بالفيديو الجاهز.")

    return withContext(Dispatchers.IO) {
        try {
            val outFile = File(context.cacheDir, "translated_video_" + System.currentTimeMillis() + ".mp4")
            URL(event.url).openStream().use { input ->
                outFile.outputStream().use { output -> input.copyTo(output) }
            }
            AiVideoResult.Ready(Uri.fromFile(outFile))
        } catch (e: Exception) {
            AiVideoResult.Failed("تعذر تنزيل الفيديو المترجم: " + (e.message ?: ""))
        }
    }
}

@OptIn(UnstableApi::class)
private fun exportEditedVideo(
    context: Context,
    o: ExportOptions,
    onSuccess: (String, Uri) -> Unit,
    onError: (String) -> Unit
) {
    val tempFile = File(context.cacheDir, "zevorix_edit_" + System.currentTimeMillis() + ".mp4")

    // Trim
    val mediaItemBuilder = MediaItem.Builder().setUri(o.sourceUri)
    val hasClip = o.endMs > o.startMs && o.endMs > 0L
    if (hasClip) {
        mediaItemBuilder.setClippingConfiguration(
            MediaItem.ClippingConfiguration.Builder()
                .setStartPositionMs(o.startMs)
                .setEndPositionMs(o.endMs)
                .build()
        )
    }

    // Video effects: flip -> canvas -> speed -> text
    val videoEffects = mutableListOf<Effect>()
    if (o.flipHorizontal) {
        videoEffects.add(
            ScaleAndRotateTransformation.Builder().setScale(-1f, 1f).build()
        )
    }
    val ratio = aspectValue(o.aspect)
    if (ratio != null) {
        videoEffects.add(
            Presentation.createForAspectRatio(
                ratio,
                if (o.cropToFill) Presentation.LAYOUT_SCALE_TO_FIT_WITH_CROP
                else Presentation.LAYOUT_SCALE_TO_FIT
            )
        )
    }
    if (o.speed != 1.0f) {
        videoEffects.add(SpeedChangeEffect(o.speed))
    }
    if (o.text.isNotEmpty()) {
        val spannable = SpannableString(o.text).apply {
            setSpan(ForegroundColorSpan(o.textColor), 0, o.text.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            setSpan(AbsoluteSizeSpan(textSizePx(context, o.sourceUri, ratio, o.cropToFill)), 0, o.text.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            setSpan(StyleSpan(Typeface.BOLD), 0, o.text.length, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        }
        val anchorY = when (o.textPos) {
            TextPos.TOP -> 0.75f
            TextPos.MIDDLE -> 0f
            TextPos.BOTTOM -> -0.75f
        }
        val settings = OverlaySettings.Builder()
            .setBackgroundFrameAnchor(0f, anchorY)
            .build()
        val textOverlay = TextOverlay.createStaticTextOverlay(spannable, settings)
        val overlays = ImmutableList.of<TextureOverlay>(textOverlay)
        videoEffects.add(OverlayEffect(overlays))
    }

    // Audio of the main clip: keep pitch while speeding up / slowing down
    val mainAudio = mutableListOf<AudioProcessor>()
    if (o.speed != 1.0f && !o.removeOriginalAudio) {
        val sonic = SonicAudioProcessor()
        sonic.setSpeed(o.speed)
        mainAudio.add(sonic)
    }

    val mainItem = EditedMediaItem.Builder(mediaItemBuilder.build())
        .setRemoveAudio(o.removeOriginalAudio)
        .setEffects(Effects(mainAudio, videoEffects))
        .build()

    val sequences = mutableListOf(EditedMediaItemSequence(listOf(mainItem)))

    // Extra audio track (music / voice-over), cut to the output length, with its own volume
    val extraAudio = o.extraAudioUri
    if (extraAudio != null) {
        val outputMs = if (hasClip) (((o.endMs - o.startMs) / o.speed).toLong()) else 0L
        val audioBuilder = MediaItem.Builder().setUri(extraAudio)
        if (outputMs > 0L) {
            val audioDur = mediaDurationMs(context, extraAudio)
            val audioEnd = if (audioDur > 0L && audioDur < outputMs) audioDur else outputMs
            audioBuilder.setClippingConfiguration(
                MediaItem.ClippingConfiguration.Builder()
                    .setStartPositionMs(0L)
                    .setEndPositionMs(audioEnd)
                    .build()
            )
        }
        val audioProcessors = mutableListOf<AudioProcessor>()
        if (o.extraAudioVolume < 0.99f) {
            val mixer = ChannelMixingAudioProcessor()
            mixer.putChannelMixingMatrix(ChannelMixingMatrix.create(1, 1).scaleBy(o.extraAudioVolume))
            mixer.putChannelMixingMatrix(ChannelMixingMatrix.create(2, 2).scaleBy(o.extraAudioVolume))
            audioProcessors.add(mixer)
        }
        val audioItem = EditedMediaItem.Builder(audioBuilder.build())
            .setEffects(Effects(audioProcessors, emptyList()))
            .build()
        sequences.add(EditedMediaItemSequence(listOf(audioItem)))
    }

    val composition = Composition.Builder(sequences)
        // Keeps the added music when the video itself has no audio (muted or silent source)
        .experimentalSetForceAudioTrack(extraAudio != null)
        .build()

    val transformer = Transformer.Builder(context)
        .addListener(object : Transformer.Listener {
            override fun onCompleted(composition: Composition, exportResult: ExportResult) {
                // Copy to the gallery off the UI thread, then report back on it
                Thread {
                    val saved = saveTempFileToGallery(context, tempFile)
                    tempFile.delete()
                    android.os.Handler(android.os.Looper.getMainLooper()).post {
                        if (saved != null) onSuccess(saved.first, saved.second) else onError("تعذر حفظ الملف في المعرض")
                    }
                }.start()
            }

            override fun onError(
                composition: Composition,
                exportResult: ExportResult,
                exportException: ExportException
            ) {
                tempFile.delete()
                onError(exportException.localizedMessage ?: "فشل التصدير")
            }
        })
        .build()

    transformer.start(composition, tempFile.absolutePath)
}

/** Saves into Movies/ZevorixStudio. Returns (display path, content Uri) or null on failure. */
private fun saveTempFileToGallery(context: Context, tempFile: File): Pair<String, Uri>? {
    val fileName = "Zevorix_" + System.currentTimeMillis() + ".mp4"
    val values = ContentValues().apply {
        put(MediaStore.Video.Media.DISPLAY_NAME, fileName)
        put(MediaStore.Video.Media.MIME_TYPE, "video/mp4")
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/ZevorixStudio")
            put(MediaStore.Video.Media.IS_PENDING, 1)
        }
    }

    val resolver = context.contentResolver
    val uri = resolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, values) ?: return null
    return try {
        val out = resolver.openOutputStream(uri) ?: throw java.io.IOException("no output stream")
        out.use { stream ->
            tempFile.inputStream().use { input -> input.copyTo(stream) }
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val done = ContentValues().apply { put(MediaStore.Video.Media.IS_PENDING, 0) }
            resolver.update(uri, done, null, null)
        }
        Pair("Movies/ZevorixStudio/" + fileName, uri)
    } catch (e: Exception) {
        try {
            resolver.delete(uri, null, null)
        } catch (ignored: Exception) {
        }
        null
    }
}

/** Quick share of the exported video (Intent.ACTION_SEND). */
private fun shareVideo(context: Context, uri: Uri) {
    val send = Intent(Intent.ACTION_SEND).apply {
        type = "video/mp4"
        putExtra(Intent.EXTRA_STREAM, uri)
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }
    val chooser = Intent.createChooser(send, "مشاركة الفيديو").apply {
        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    }
    try {
        context.startActivity(chooser)
    } catch (e: Exception) {
        Toast.makeText(context, "تعذر فتح قائمة المشاركة", Toast.LENGTH_SHORT).show()
    }
}
"""


def write_video_studio_files():
    os.makedirs(UI_SCREENS_DIR, exist_ok=True)

    with open(os.path.join(PKG_DIR, "VideoStudioActivity.kt"), "w", encoding="utf-8") as f:
        f.write(ACTIVITY_CODE)
    print("✅ Created VideoStudioActivity.kt")

    with open(os.path.join(UI_SCREENS_DIR, "VideoStudioScreen.kt"), "w", encoding="utf-8") as f:
        f.write(SCREEN_CODE)
    print("✅ Created VideoStudioScreen.kt")


# ──────────────────────────────────────────────────────────────────────────────
# 3) AndroidManifest.xml
# ──────────────────────────────────────────────────────────────────────────────
def inject_manifest():
    if not os.path.exists(MANIFEST_PATH):
        sys.exit(f"❌ {MANIFEST_PATH} not found")
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    if "VideoStudioActivity" not in content:
        activity_tag = (
            '        <activity android:name=".VideoStudioActivity" '
            'android:exported="false" '
            'android:configChanges="orientation|screenSize|screenLayout|keyboardHidden" />\n'
        )
        content = content.replace("</application>", activity_tag + "    </application>", 1)
        with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
            f.write(content)
        print("✅ Registered VideoStudioActivity in AndroidManifest.xml")
    else:
        print("✅ VideoStudioActivity already in AndroidManifest.xml")


# ──────────────────────────────────────────────────────────────────────────────
# 4) MainScreen.kt: side-menu entry (cloned from the Code Studio / App Builder item)
# ──────────────────────────────────────────────────────────────────────────────
def inject_main_screen_menu():
    if not os.path.exists(MAIN_SCREEN_PATH):
        sys.exit(f"❌ {MAIN_SCREEN_PATH} not found")
    with open(MAIN_SCREEN_PATH, "r", encoding="utf-8") as f:
        s = f.read()

    if "VideoStudioActivity" in s:
        print("✅ Video Studio menu item already present in MainScreen.kt")
        return

    def match_parens(t, i):
        depth, j, instr = 0, i, False
        while j < len(t):
            ch = t[j]
            if instr:
                if ch == "\\":
                    j += 2
                    continue
                if ch == '"':
                    instr = False
            else:
                if ch == '"':
                    instr = True
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        return j
            j += 1
        sys.exit("❌ Unbalanced parentheses while patching MainScreen.kt")

    anchor = "CodeStudioActivity::class.java"
    if anchor not in s:
        anchor = "AppBuilderActivity::class.java"
    if anchor not in s:
        sys.exit("❌ Could not find anchor menu item in MainScreen.kt")

    k = s.index(anchor)
    start = s.rfind("DropdownMenuItem(", 0, k)
    if start < 0:
        sys.exit("❌ DropdownMenuItem block not found in MainScreen.kt")

    end = match_parens(s, start + len("DropdownMenuItem"))
    block = s[start : end + 1]

    new_block = block.replace("CodeStudioActivity::class.java", "VideoStudioActivity::class.java")
    new_block = new_block.replace("AppBuilderActivity::class.java", "VideoStudioActivity::class.java")

    ti = new_block.find("Text(")
    if ti >= 0:
        te = match_parens(new_block, ti + 4)
        new_block = new_block[:ti] + 'Text("🎬 Video Studio")' + new_block[te + 1 :]

    ls = s.rfind("\n", 0, start) + 1
    indent = s[ls:start]
    s = s[: end + 1] + "\n" + indent + new_block + s[end + 1 :]

    with open(MAIN_SCREEN_PATH, "w", encoding="utf-8") as f:
        f.write(s)
    print("✅ Injected Video Studio menu item into MainScreen.kt")


if __name__ == "__main__":
    inject_gradle_dependencies()
    write_video_studio_files()
    inject_manifest()
    inject_main_screen_menu()
    print("🎉 Zevorix Video Studio patch completed successfully!")
