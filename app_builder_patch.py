import glob
import os
import re
import sys

ROOT = "."
PKG = "app/src/main/java/com/zevorix/assistant"


def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def write_text(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def find_matching_paren(text: str, open_paren_index: int) -> int:
    depth = 0
    idx = open_paren_index
    in_string = False
    while idx < len(text):
        ch = text[idx]
        if in_string:
            if ch == "\\":
                idx += 2
                continue
            if ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return idx
        idx += 1
    raise RuntimeError("Unbalanced parentheses while patching MainScreen.kt")


def ensure_repository_file() -> None:
    src = os.path.join(ROOT, "AppBuilderRepository.kt")
    dst = os.path.join(PKG, "data/repository/AppBuilderRepository.kt")
    if os.path.exists(src):
        content = read_text(src)
        content = content.replace("com.example.voiceassistant", "com.zevorix.assistant")
        write_text(dst, content)
        print(f"✅ Installed {dst} from {src}")
        return

    code = """package com.zevorix.assistant.data.repository

import android.content.Context
import android.provider.Settings
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL

sealed class BuildStepResult {
    data class Success(
        val step: Int,
        val message: String,
        val projectId: String? = null,
        val downloadUrl: String? = null,
        val freeTrialUsed: Boolean = false
    ) : BuildStepResult()

    data class PaymentRequired402(
        val message: String = "لقد استهلكت التطبيق التجريبي المجاني لهذا الجهاز. يرجى الترقية للمتابعة."
    ) : BuildStepResult()

    data class Error(
        val message: String
    ) : BuildStepResult()
}

class AppBuilderRepository(
    private val context: Context,
    private val baseUrl: String = "https://voiceassistantfinal.onrender.com"
) {
    fun getDeviceId(): String {
        val androidId = Settings.Secure.getString(
            context.contentResolver,
            Settings.Secure.ANDROID_ID
        )
        return if (!androidId.isNullOrBlank()) {
            "zv_dev_$androidId"
        } else {
            val prefs = context.getSharedPreferences("zevorix_builder_prefs", Context.MODE_PRIVATE)
            prefs.getString("fallback_device_id", null) ?: run {
                val generated = "zv_dev_${System.currentTimeMillis()}"
                prefs.edit().putString("fallback_device_id", generated).apply()
                generated
            }
        }
    }

    suspend fun executeBuildStep(
        step: Int,
        platformExt: String,
        appName: String,
        appDescription: String,
        projectId: String? = null
    ): BuildStepResult = withContext(Dispatchers.IO) {
        var connection: HttpURLConnection? = null
        try {
            val endpoint = URL("$baseUrl/api/build/step")
            connection = (endpoint.openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                setRequestProperty("Content-Type", "application/json; charset=UTF-8")
                setRequestProperty("Accept", "application/json")
                setRequestProperty("X-Device-Id", getDeviceId())
                connectTimeout = 25000
                readTimeout = 45000
                doOutput = true
            }

            val payload = JSONObject().apply {
                put("deviceId", getDeviceId())
                put("step", step)
                put("platform", platformExt.uppercase())
                put("appName", appName.trim())
                put("description", appDescription.trim())
                if (!projectId.isNullOrBlank()) {
                    put("projectId", projectId)
                }
            }

            OutputStreamWriter(connection.outputStream, "UTF-8").use { writer ->
                writer.write(payload.toString())
                writer.flush()
            }

            val responseCode = connection.responseCode

            if (responseCode == 402) {
                val errorStream = connection.errorStream
                val errorText = if (errorStream != null) {
                    BufferedReader(InputStreamReader(errorStream, "UTF-8")).use { it.readText() }
                } else ""
                val serverMsg = try {
                    JSONObject(errorText).optString("message").takeIf { it.isNotBlank() }
                } catch (_: Exception) {
                    null
                }
                return@withContext BuildStepResult.PaymentRequired402(
                    message = serverMsg ?: "لقد استهلكت التطبيق التجريبي المجاني لهذا الجهاز. يرجى الترقية للمتابعة."
                )
            }

            val stream = if (responseCode in 200..299) {
                connection.inputStream
            } else {
                connection.errorStream
            }

            val responseText = if (stream != null) {
                BufferedReader(InputStreamReader(stream, "UTF-8")).use { reader ->
                    reader.readText()
                }
            } else ""

            val jsonResponse = try {
                JSONObject(responseText)
            } catch (_: Exception) {
                null
            }

            if (responseCode !in 200..299) {
                val errMsg = jsonResponse?.optString("message")?.takeIf { it.isNotBlank() }
                    ?: jsonResponse?.optString("error")?.takeIf { it.isNotBlank() }
                    ?: "تعذر إتمام الخطوة (رمز الحالة: $responseCode)"
                return@withContext BuildStepResult.Error(errMsg)
            }

            val msg = jsonResponse?.optString("message")?.takeIf { it.isNotBlank() }
                ?: "تم تنفيذ المرحلة $step بنجاح."
            val returnedProjectId = jsonResponse?.optString("projectId")?.takeIf { it.isNotBlank() }
                ?: projectId
            val downloadUrl = jsonResponse?.optString("downloadUrl")?.takeIf { it.isNotBlank() }
            val freeTrialUsed = jsonResponse?.optBoolean("freeTrialUsed", false) ?: false

            BuildStepResult.Success(
                step = step,
                message = msg,
                projectId = returnedProjectId,
                downloadUrl = downloadUrl,
                freeTrialUsed = freeTrialUsed
            )
        } catch (e: Exception) {
            BuildStepResult.Error("خطأ في الاتصال بالخادم: ${e.localizedMessage ?: "تحقق من الشبكة"}")
        } finally {
            connection?.disconnect()
        }
    }
}
"""
    write_text(dst, code.lstrip())
    print(f"✅ Generated {dst}")


def ensure_screen_file() -> None:
    src = os.path.join(ROOT, "AppBuilderScreen.kt")
    dst = os.path.join(PKG, "ui/screens/AppBuilderScreen.kt")
    if os.path.exists(src):
        content = read_text(src)
        content = content.replace("com.example.voiceassistant", "com.zevorix.assistant")
        write_text(dst, content)
        print(f"✅ Installed {dst} from {src}")
        return

    code = """package com.zevorix.assistant.ui.screens

import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.zevorix.assistant.data.repository.AppBuilderRepository
import com.zevorix.assistant.data.repository.BuildStepResult
import kotlinx.coroutines.launch

enum class TargetPlatform(val title: String, val ext: String, val icon: ImageVector) {
    ANDROID("Android", "APK", Icons.Default.Android),
    IOS("iOS", "IPA", Icons.Default.PhoneIphone),
    WINDOWS("Windows", "EXE", Icons.Default.DesktopWindows)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AppBuilderScreen(
    onBackClick: () -> Unit = {},
    onUpgradeClick: () -> Unit = {}
) {
    val context = LocalContext.current
    val repository = remember(context) { AppBuilderRepository(context) }

    val primaryPurple = Color(0xFF4A3AFF)
    val softPurpleBg = Color(0xFFF3F2FF)
    val surfaceBg = Color(0xFFF8F9FA)
    val cardBg = Color.White

    var selectedPlatform by remember { mutableStateOf(TargetPlatform.ANDROID) }
    var appName by remember { mutableStateOf("") }
    var appDescription by remember { mutableStateOf("") }

    var hasUsedFreeTrial by remember { mutableStateOf(false) }
    var showPaymentRequired402 by remember { mutableStateOf(false) }
    var payment402Message by remember {
        mutableStateOf("لقد استهلكت التطبيق التجريبي المجاني لهذا الجهاز. يرجى الترقية للمتابعة.")
    }

    var isBuilding by remember { mutableStateOf(false) }
    var currentStep by remember { mutableIntStateOf(0) }
    var statusMessage by remember { mutableStateOf("") }
    var isErrorState by remember { mutableStateOf(false) }
    var currentProjectId by remember { mutableStateOf<String?>(null) }
    var downloadReadyUrl by remember { mutableStateOf<String?>(null) }

    val coroutineScope = rememberCoroutineScope()
    val scrollState = rememberScrollState()

    CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl) {
        Scaffold(
            topBar = {
                TopAppBar(
                    title = {
                        Column {
                            Text(
                                text = "صانع التطبيقات الذكي",
                                fontWeight = FontWeight.Bold,
                                fontSize = 18.sp
                            )
                            Text(
                                text = "Zevorix App Studio",
                                fontSize = 12.sp,
                                color = Color.Gray
                            )
                        }
                    },
                    navigationIcon = {
                        IconButton(onClick = onBackClick) {
                            Icon(
                                imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                                contentDescription = "رجوع"
                            )
                        }
                    },
                    colors = TopAppBarDefaults.topAppBarColors(
                        containerColor = cardBg
                    )
                )
            },
            containerColor = surfaceBg
        ) { paddingValues ->
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(paddingValues)
                    .verticalScroll(scrollState)
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                Card(
                    shape = RoundedCornerShape(14.dp),
                    colors = CardDefaults.cardColors(
                        containerColor = if (hasUsedFreeTrial) Color(0xFFFFF4E5) else softPurpleBg
                    ),
                    border = BorderStroke(
                        1.dp,
                        if (hasUsedFreeTrial) Color(0xFFFFB74D) else primaryPurple.copy(alpha = 0.3f)
                    ),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Row(
                        modifier = Modifier
                            .padding(14.dp)
                            .fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        Icon(
                            imageVector = if (hasUsedFreeTrial) Icons.Default.Lock else Icons.Default.AutoAwesome,
                            contentDescription = null,
                            tint = if (hasUsedFreeTrial) Color(0xFFE65100) else primaryPurple,
                            modifier = Modifier.size(28.dp)
                        )
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = if (hasUsedFreeTrial)
                                    "تم استهلاك التطبيق التجريبي المجاني"
                                else
                                    "متاح لك بناء تطبيق تجريبي مجاني (1/1)",
                                fontWeight = FontWeight.Bold,
                                fontSize = 14.sp,
                                color = Color(0xFF1E1E2C)
                            )
                            Text(
                                text = if (hasUsedFreeTrial)
                                    "قم بالترقية لإنشاء عدد غير محدود من التطبيقات الاحترافية."
                                else
                                    "مدعوم بنماذج Gemini و OpenRouter لبناء مستقر خطوة بخطوة.",
                                fontSize = 12.sp,
                                color = Color.DarkGray
                            )
                        }
                    }
                }

                Text(
                    text = "1. اختر نظام التشغيل المستهدف",
                    fontWeight = FontWeight.Bold,
                    fontSize = 15.sp,
                    color = Color(0xFF1E1E2C)
                )

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    TargetPlatform.entries.forEach { platform ->
                        val isSelected = selectedPlatform == platform
                        Card(
                            modifier = Modifier
                                .weight(1f)
                                .clip(RoundedCornerShape(12.dp))
                                .clickable(enabled = !isBuilding) {
                                    selectedPlatform = platform
                                },
                            shape = RoundedCornerShape(12.dp),
                            colors = CardDefaults.cardColors(
                                containerColor = if (isSelected) primaryPurple else cardBg
                            ),
                            border = BorderStroke(
                                1.dp,
                                if (isSelected) primaryPurple else Color.LightGray.copy(alpha = 0.6f)
                            )
                        ) {
                            Column(
                                modifier = Modifier
                                    .padding(vertical = 14.dp, horizontal = 8.dp)
                                    .fillMaxWidth(),
                                horizontalAlignment = Alignment.CenterHorizontally,
                                verticalArrangement = Arrangement.spacedBy(6.dp)
                            ) {
                                Icon(
                                    imageVector = platform.icon,
                                    contentDescription = platform.title,
                                    tint = if (isSelected) Color.White else primaryPurple,
                                    modifier = Modifier.size(26.dp)
                                )
                                Text(
                                    text = platform.title,
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 13.sp,
                                    color = if (isSelected) Color.White else Color.Black
                                )
                                Text(
                                    text = platform.ext,
                                    fontSize = 11.sp,
                                    color = if (isSelected) Color.White.copy(alpha = 0.85f) else Color.Gray
                                )
                            }
                        }
                    }
                }

                Text(
                    text = "2. تفاصيل ومواصفات التطبيق",
                    fontWeight = FontWeight.Bold,
                    fontSize = 15.sp,
                    color = Color(0xFF1E1E2C)
                )

                Card(
                    shape = RoundedCornerShape(14.dp),
                    colors = CardDefaults.cardColors(containerColor = cardBg),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(
                        modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        OutlinedTextField(
                            value = appName,
                            onValueChange = { appName = it },
                            label = { Text("اسم التطبيق (مثال: متجري الذكي)") },
                            singleLine = true,
                            enabled = !isBuilding,
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp)
                        )

                        OutlinedTextField(
                            value = appDescription,
                            onValueChange = { appDescription = it },
                            label = { Text("اشرح فكرة التطبيق والشاشات المطلوبة...") },
                            minLines = 4,
                            maxLines = 7,
                            enabled = !isBuilding,
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp)
                        )

                        Text(
                            text = "أفكار سريعة للتجربة:",
                            fontSize = 12.sp,
                            color = Color.Gray
                        )
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            SuggestionChip(
                                onClick = {
                                    appName = "حاسبة الأرباح"
                                    appDescription = "تطبيق لحساب الأرباح والمصاريف اليومية مع سجل عمليات وواجهة بسيطة."
                                },
                                enabled = !isBuilding,
                                label = { Text("حاسبة أرباح", fontSize = 12.sp) }
                            )
                            SuggestionChip(
                                onClick = {
                                    appName = "قائمة مهامي"
                                    appDescription = "تطبيق لإدارة المهام اليومية مع تنبيهات وتصنيف حسب الأولوية."
                                },
                                enabled = !isBuilding,
                                label = { Text("إدارة مهام", fontSize = 12.sp) }
                            )
                        }
                    }
                }

                if (currentStep > 0) {
                    Card(
                        shape = RoundedCornerShape(14.dp),
                        colors = CardDefaults.cardColors(containerColor = cardBg),
                        border = BorderStroke(1.dp, primaryPurple.copy(alpha = 0.25f)),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(10.dp)
                        ) {
                            Text(
                                text = "حالة البناء المرحلي",
                                fontWeight = FontWeight.Bold,
                                fontSize = 15.sp,
                                color = primaryPurple
                            )

                            BuildStepRow(
                                stepNumber = 1,
                                title = "تحليل الفكرة وهيكلة المشروع (Gemini / OpenRouter)",
                                currentStep = currentStep
                            )
                            BuildStepRow(
                                stepNumber = 2,
                                title = "توليد الملفات البرمجية والتحقق من الأخطاء",
                                currentStep = currentStep
                            )
                            BuildStepRow(
                                stepNumber = 3,
                                title = "التجميع السحابي لحزمة ${selectedPlatform.ext}",
                                currentStep = currentStep
                            )

                            if (statusMessage.isNotEmpty()) {
                                Text(
                                    text = statusMessage,
                                    fontSize = 13.sp,
                                    color = when {
                                        isErrorState -> Color(0xFFC62828)
                                        currentStep == 4 -> Color(0xFF2E7D32)
                                        else -> Color.DarkGray
                                    },
                                    fontWeight = FontWeight.Medium
                                )
                            }

                            if (!downloadReadyUrl.isNullOrBlank()) {
                                Button(
                                    onClick = {
                                        val intent = Intent(Intent.ACTION_VIEW, Uri.parse(downloadReadyUrl))
                                        context.startActivity(intent)
                                    },
                                    colors = ButtonDefaults.buttonColors(
                                        containerColor = Color(0xFF2E7D32)
                                    ),
                                    shape = RoundedCornerShape(10.dp),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Icon(Icons.Default.Download, contentDescription = null)
                                    Spacer(Modifier.width(8.dp))
                                    Text("تحميل حزمة ${selectedPlatform.ext} الجاهزة")
                                }
                            }
                        }
                    }
                }

                if (showPaymentRequired402) {
                    Card(
                        shape = RoundedCornerShape(14.dp),
                        colors = CardDefaults.cardColors(containerColor = Color(0xFFFFEBEE)),
                        border = BorderStroke(1.dp, Color(0xFFEF5350)),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Text(
                                text = "مطلوب ترقية الحساب (402)",
                                fontWeight = FontWeight.Bold,
                                color = Color(0xFFC62828),
                                fontSize = 15.sp
                            )
                            Text(
                                text = payment402Message,
                                fontSize = 13.sp,
                                color = Color(0xFF333333)
                            )
                            Button(
                                onClick = onUpgradeClick,
                                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFFC62828)),
                                shape = RoundedCornerShape(10.dp),
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Text("الترقية والدفع الآن", color = Color.White, fontWeight = FontWeight.Bold)
                            }
                        }
                    }
                }

                Button(
                    onClick = {
                        if (hasUsedFreeTrial) {
                            showPaymentRequired402 = true
                            return@Button
                        }

                        if (appName.isBlank() || appDescription.isBlank()) {
                            statusMessage = "يرجى إدخال اسم التطبيق ووصفه أولًا."
                            isErrorState = true
                            currentStep = 1
                            return@Button
                        }

                        coroutineScope.launch {
                            isBuilding = true
                            isErrorState = false
                            downloadReadyUrl = null
                            currentProjectId = null
                            showPaymentRequired402 = false

                            currentStep = 1
                            statusMessage = "جاري تصميم الهيكل البرمجي عبر الخادم..."
                            when (val step1 = repository.executeBuildStep(
                                step = 1,
                                platformExt = selectedPlatform.ext,
                                appName = appName,
                                appDescription = appDescription,
                                projectId = null
                            )) {
                                is BuildStepResult.PaymentRequired402 -> {
                                    hasUsedFreeTrial = true
                                    payment402Message = step1.message
                                    showPaymentRequired402 = true
                                    isBuilding = false
                                    return@launch
                                }
                                is BuildStepResult.Error -> {
                                    statusMessage = step1.message
                                    isErrorState = true
                                    isBuilding = false
                                    return@launch
                                }
                                is BuildStepResult.Success -> {
                                    currentProjectId = step1.projectId
                                    if (step1.freeTrialUsed) hasUsedFreeTrial = true
                                    statusMessage = step1.message
                                }
                            }

                            currentStep = 2
                            statusMessage = "جاري توليد الملفات البرمجية..."
                            when (val step2 = repository.executeBuildStep(
                                step = 2,
                                platformExt = selectedPlatform.ext,
                                appName = appName,
                                appDescription = appDescription,
                                projectId = currentProjectId
                            )) {
                                is BuildStepResult.PaymentRequired402 -> {
                                    hasUsedFreeTrial = true
                                    payment402Message = step2.message
                                    showPaymentRequired402 = true
                                    isBuilding = false
                                    return@launch
                                }
                                is BuildStepResult.Error -> {
                                    statusMessage = step2.message
                                    isErrorState = true
                                    isBuilding = false
                                    return@launch
                                }
                                is BuildStepResult.Success -> {
                                    currentProjectId = step2.projectId ?: currentProjectId
                                    if (step2.freeTrialUsed) hasUsedFreeTrial = true
                                    statusMessage = step2.message
                                }
                            }

                            currentStep = 3
                            statusMessage = "جاري تجميع حزمة ${selectedPlatform.ext}..."
                            when (val step3 = repository.executeBuildStep(
                                step = 3,
                                platformExt = selectedPlatform.ext,
                                appName = appName,
                                appDescription = appDescription,
                                projectId = currentProjectId
                            )) {
                                is BuildStepResult.PaymentRequired402 -> {
                                    hasUsedFreeTrial = true
                                    payment402Message = step3.message
                                    showPaymentRequired402 = true
                                    isBuilding = false
                                    return@launch
                                }
                                is BuildStepResult.Error -> {
                                    statusMessage = step3.message
                                    isErrorState = true
                                    isBuilding = false
                                    return@launch
                                }
                                is BuildStepResult.Success -> {
                                    currentStep = 4
                                    downloadReadyUrl = step3.downloadUrl
                                    if (step3.freeTrialUsed) hasUsedFreeTrial = true
                                    statusMessage = step3.message
                                }
                            }

                            isBuilding = false
                        }
                    },
                    enabled = !isBuilding,
                    colors = ButtonDefaults.buttonColors(containerColor = primaryPurple),
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(52.dp)
                ) {
                    if (isBuilding) {
                        CircularProgressIndicator(
                            color = Color.White,
                            strokeWidth = 2.5.dp,
                            modifier = Modifier.size(22.dp)
                        )
                        Spacer(Modifier.width(10.dp))
                        Text("جاري البناء...", fontSize = 16.sp, fontWeight = FontWeight.Bold)
                    } else {
                        Icon(Icons.Default.RocketLaunch, contentDescription = null)
                        Spacer(Modifier.width(8.dp))
                        Text(
                            text = if (hasUsedFreeTrial) "بناء تطبيق جديد (يتطلب ترقية)" else "ابدأ بناء التطبيق مجانًا",
                            fontSize = 16.sp,
                            fontWeight = FontWeight.Bold
                        )
                    }
                }

                Spacer(modifier = Modifier.height(24.dp))
            }
        }
    }
}

@Composable
private fun BuildStepRow(
    stepNumber: Int,
    title: String,
    currentStep: Int
) {
    val isDone = currentStep > stepNumber
    val isActive = currentStep == stepNumber

    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
        modifier = Modifier.fillMaxWidth()
    ) {
        when {
            isDone -> Icon(
                imageVector = Icons.Default.CheckCircle,
                contentDescription = null,
                tint = Color(0xFF2E7D32),
                modifier = Modifier.size(20.dp)
            )
            isActive -> CircularProgressIndicator(
                strokeWidth = 2.dp,
                color = Color(0xFF4A3AFF),
                modifier = Modifier.size(18.dp)
            )
            else -> Icon(
                imageVector = Icons.Default.RadioButtonUnchecked,
                contentDescription = null,
                tint = Color.LightGray,
                modifier = Modifier.size(20.dp)
            )
        }

        Text(
            text = title,
            fontSize = 13.sp,
            color = when {
                isDone -> Color(0xFF2E7D32)
                isActive -> Color(0xFF1E1E2C)
                else -> Color.Gray
            },
            fontWeight = if (isActive || isDone) FontWeight.SemiBold else FontWeight.Normal
        )
    }
}
"""
    write_text(dst, code.lstrip())
    print(f"✅ Generated {dst}")


def ensure_activity_file() -> None:
    dst = os.path.join(PKG, "AppBuilderActivity.kt")
    code = """package com.zevorix.assistant

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import com.zevorix.assistant.ui.screens.AppBuilderScreen

class AppBuilderActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            AppBuilderScreen(
                onBackClick = { finish() },
                onUpgradeClick = {
                    try {
                        val intent = Intent(
                            Intent.ACTION_VIEW,
                            Uri.parse("https://bejewelled-basbousa-2fa77a.netlify.app/")
                        )
                        startActivity(intent)
                    } catch (_: Exception) {
                    }
                }
            )
        }
    }
}
"""
    write_text(dst, code.lstrip())
    print(f"✅ Generated {dst}")


def patch_manifest() -> None:
    mf = os.path.join(ROOT, "app/src/main/AndroidManifest.xml")
    if not os.path.exists(mf):
        raise RuntimeError("AndroidManifest.xml not found")
    content = read_text(mf)
    if "com.zevorix.assistant.AppBuilderActivity" not in content:
        content = content.replace(
            "</application>",
            '        <activity android:name="com.zevorix.assistant.AppBuilderActivity" android:exported="false" />\n    </application>',
            1,
        )
        write_text(mf, content)
    print("✅ Registered AppBuilderActivity in AndroidManifest.xml")


def patch_main_screen() -> None:
    paths = glob.glob(os.path.join(ROOT, "app/src/main/java/**/MainScreen.kt"), recursive=True)
    if not paths:
        raise RuntimeError("MainScreen.kt not found")
    p = paths[0]
    s = read_text(p)

    if "com.zevorix.assistant.AppBuilderActivity" in s:
        print("✅ App Builder menu item already present in MainScreen.kt")
        return

    if "CodeStudioActivity::class.java" not in s:
        raise RuntimeError("CodeStudioActivity::class.java not found in MainScreen.kt")

    k = s.index("CodeStudioActivity::class.java")
    start = s.rfind("DropdownMenuItem(", 0, k)
    if start < 0:
        raise RuntimeError("DropdownMenuItem for Code Studio not found")

    end = find_matching_paren(s, start + len("DropdownMenuItem"))
    block = s[start : end + 1]

    m = re.search(
        r"Intent\(\s*((?:[^,()]|\([^()]*\))+?)\s*,\s*[\w.]*CodeStudioActivity::class\.java\s*\)",
        block,
    )
    if not m:
        raise RuntimeError("Intent(..., CodeStudioActivity::class.java) pattern not found")

    new_item = block.replace(
        m.group(0),
        m.group(0) + '.setClassName(%s, "com.zevorix.assistant.AppBuilderActivity")' % m.group(1),
    )

    ti = new_item.find("Text(")
    if ti >= 0:
        te = find_matching_paren(new_item, ti + 4)
        new_item = new_item[:ti] + 'Text("App Builder")' + new_item[te + 1 :]

    ls = s.rfind("\n", 0, start) + 1
    indent = s[ls:start]
    s = s[: end + 1] + "\n" + indent + new_item + s[end + 1 :]
    write_text(p, s)
    print(f"✅ Injected App Builder menu item into {p}")


def main() -> None:
    ensure_repository_file()
    ensure_screen_file()
    ensure_activity_file()
    patch_manifest()
    patch_main_screen()
    print("✅ app_builder_patch.py completed successfully")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"❌ ERROR in app_builder_patch.py: {exc}")
        sys.exit(1)