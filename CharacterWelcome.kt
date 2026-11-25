package com.zevorix.assistant.ui.components

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.zevorix.assistant.R
import com.zevorix.assistant.viewmodel.AppLanguage
import com.zevorix.assistant.speech.VoiceSettings

/** Interactive semi-realistic assistant characters; voice gender follows selected character. */
@Composable
fun CharacterWelcome(language: AppLanguage, speaking: Boolean, listening: Boolean, modifier: Modifier = Modifier) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val prefs = remember(context) { context.getSharedPreferences("virtual_character", android.content.Context.MODE_PRIVATE) }
    var userIsMale by rememberSaveable {
        mutableStateOf(prefs.getBoolean("user_is_male", true))
    }
    // Opposite-gender avatar default: male user -> female assistant; female user -> male assistant.
    var female by rememberSaveable {
        mutableStateOf(prefs.getBoolean("female_selected", prefs.getBoolean("user_is_male", true)))
    }
    val transition = rememberInfiniteTransition(label = "avatar-motion")
    val breathe by transition.animateFloat(
        initialValue = 0.992f,
        targetValue = if (speaking) 1.025f else if (listening) 1.012f else 1.006f,
        animationSpec = infiniteRepeatable(tween(if (speaking) 850 else 2200), RepeatMode.Reverse),
        label = "avatar-breathe"
    )
    val pulse by transition.animateFloat(
        initialValue = 0.88f, targetValue = if (speaking) 1.2f else if (listening) 1.08f else 1f,
        animationSpec = infiniteRepeatable(tween(700), RepeatMode.Reverse), label = "status-pulse"
    )
    val statusText = when {
        speaking -> language.tr("الشخصية تتحدث…", "Character is speaking…")
        listening -> language.tr("أنا أسمعك…", "I'm listening…")
        else -> language.tr("اختر شخصية وابدأ الحديث", "Choose a character and start talking")
    }
    fun selectCharacter(isFemale: Boolean) {
        female = isFemale
        prefs.edit().putBoolean("female_selected", isFemale).apply()
        // The assistant voice matches the opposite-gender avatar selected for the user.
        VoiceSettings.setVoice(if (isFemale) "Kore" else "Puck")
    }
    fun setUserGender(isMale: Boolean) {
        userIsMale = isMale
        prefs.edit().putBoolean("user_is_male", isMale).apply()
        // Automatically show the opposite-gender assistant and match its voice.
        selectCharacter(isMale)
    }
    Column(modifier, horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
        Surface(
            shape = RoundedCornerShape(26.dp), color = Color(0xFF171D2B),
            modifier = Modifier.fillMaxWidth(), shadowElevation = 12.dp
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Box(Modifier.fillMaxWidth().height(310.dp).clip(RoundedCornerShape(topStart = 26.dp, topEnd = 26.dp))) {
                    Image(
                        painter = painterResource(if (female) R.drawable.avatar_female else R.drawable.avatar_male),
                        contentDescription = if (female) language.tr("المساعدة الافتراضية", "Female virtual assistant") else language.tr("المساعد الافتراضي", "Male virtual assistant"),
                        contentScale = ContentScale.Crop,
                        modifier = Modifier.fillMaxSize().scale(breathe)
                    )
                    Box(Modifier.fillMaxWidth().height(100.dp).align(Alignment.BottomCenter).background(
                        Brush.verticalGradient(listOf(Color.Transparent, Color(0xDD111827)))))
                    Surface(
                        color = Color(0xCC15233D), shape = RoundedCornerShape(50.dp),
                        modifier = Modifier.align(Alignment.TopCenter).padding(top = 14.dp)
                    ) {
                        Row(Modifier.padding(horizontal = 14.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                            val indicator = if (speaking) Color(0xFF9B7CFF) else if (listening) Color(0xFF43D7A0) else Color(0xFF62A6FF)
                            Box(Modifier.size(9.dp).scale(pulse).clip(RoundedCornerShape(50)).background(indicator))
                            Spacer(Modifier.width(8.dp))
                            Text(statusText, color = Color.White, fontWeight = FontWeight.SemiBold, fontSize = 13.sp)
                        }
                    }
                }
                Text(language.tr("حدد جنسك لعرض شخصية من الجنس الآخر", "Choose your gender to show the opposite-gender assistant"),
                    color = Color.White, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 10.dp), textAlign = TextAlign.Center)
                Row(Modifier.fillMaxWidth().padding(horizontal = 10.dp, vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = userIsMale, onClick = { setUserGender(true) },
                        label = { Text(language.tr("أنا ذكر", "I'm male")) }, modifier = Modifier.weight(1f))
                    FilterChip(selected = !userIsMale, onClick = { setUserGender(false) },
                        label = { Text(language.tr("أنا أنثى", "I'm female")) }, modifier = Modifier.weight(1f))
                }
                Row(Modifier.fillMaxWidth().padding(10.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    CharacterChoiceCard(
                        selected = female, image = R.drawable.avatar_female,
                        label = language.tr("مساعدة أنثى • صوت أنثوي", "Female assistant • Female voice"),
                        onClick = { selectCharacter(true) }, modifier = Modifier.weight(1f)
                    )
                    CharacterChoiceCard(
                        selected = !female, image = R.drawable.avatar_male,
                        label = language.tr("مساعد ذكر • صوت ذكوري", "Male assistant • Male voice"),
                        onClick = { selectCharacter(false) }, modifier = Modifier.weight(1f)
                    )
                }
            }
        }
        Text(language.tr("الشخصية والصوت تلقائياً من الجنس الآخر، ويمكنك تغيير الشخصية يدوياً", "Opposite-gender character and voice are selected automatically; you can override manually"),
            color = MaterialTheme.colorScheme.onSurfaceVariant, fontSize = 13.sp, textAlign = TextAlign.Center,
            modifier = Modifier.padding(top = 10.dp))
    }
}

@Composable
private fun CharacterChoiceCard(selected: Boolean, image: Int, label: String, onClick: () -> Unit, modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier.clickable(onClick = onClick),
        shape = RoundedCornerShape(16.dp),
        color = if (selected) Color(0xFF263B61) else Color(0xFF242B39),
        border = androidx.compose.foundation.BorderStroke(2.dp, if (selected) Color(0xFF60A5FA) else Color(0xFF414B60))
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Image(painterResource(image), contentDescription = label, contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxWidth().height(90.dp).clip(RoundedCornerShape(topStart = 14.dp, topEnd = 14.dp)))
            Text(label, color = Color.White, fontSize = 11.sp, textAlign = TextAlign.Center,
                fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal,
                modifier = Modifier.padding(horizontal = 5.dp, vertical = 8.dp))
        }
    }
}
