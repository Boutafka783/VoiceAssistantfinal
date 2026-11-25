#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ==============================================================================
# characters_patch.py  —  الشخصيات التفاعلية في «المحادثة المستمرة»
#
# يُشغَّل مرة واحدة من جذر المشروع، مباشرة بعد:  python setup.py
#     python characters_patch.py
# (أو الصق محتواه في نهاية setup.py كما هو، يعمل في الحالتين.)
#
# ماذا يضيف؟
#   * عند الضغط على «محادثة مستمرة» تظهر قائمة شخصيات: سلمى (صديقة)، العم حكيم، الكابتن عزام (تحفيز)،
#     المعلمة ليلى (تدريب إنجليزي)، الراوي (قصص تفاعلية)، نور (مستمعة هادئة)، المحقق كمال (ألغاز)،
#     الأستاذ سامر (مقابلة عمل) + «أنشئ شخصيتك» (حتى 8 شخصيات مخصصة تُحفظ على الجهاز).
#   * لكل شخصية: صوت خاص (من أصوات Gemini الموجودة أصلاً)، أسلوب/تعليمات خاصة تُضاف إلى system prompt،
#     تحية صوتية أولى، ووجه متحرك يرمش ويحرّك فمه عند الكلام ويعبّر عن الحالة (استماع / تفكير / كلام).
#   * صور واقعية لكل شخصية: ضع في جذر المشروع صورة باسم كل شخصية قبل تشغيل السكربت:
#       character_salma / character_hakim / character_azzam / character_layla /
#       character_rawi / character_nour / character_kamal / character_samer   (.jpg أو .png أو .webp)
#     وصورة احتياطية character_woman (للشخصيات الأنثوية المخصصة)، وcharacter_man اختيارية للذكورية
#     (وإلا تُستخدم صورة كمال). الشخصية التي لا صورة خاصة بها تأخذ الاحتياطية. تُنسخ الصور إلى res/drawable-nodpi وتُعرض كاملة بنسبتها.
#   * صور تفاعلية: تتنفس وتتمايل بخفة، وتهزّ رأسها مع شريط صوت عند الكلام، وتميل أثناء الاستماع،
#     وتقترب وتظهر نقاط أثناء التفكير، وعند لمسها ترتدّ ويطفو رمز الشخصية. حلقة ملوّنة تعبّر عن الحالة.
#     بدون الصور يعود الوجه الكرتوني المتحرك.
#   * «بدون شخصية» = السلوك القديم بلا أي تغيير. الشخصية تعمل داخل المحادثة الصوتية فقط وتُلغى عند إنهائها،
#     فلا تتأثر الكتابة العادية ولا الترجمة ولا توليد المستندات.
#   * يصلح أيضاً خطأً موجوداً في VoiceCallScreen.kt (سطر ' زائد بعد دالة VoiceCallScreen يكسر بناء Kotlin).
#
# ملاحظة: لا يغيّر الخادم ولا نظام الرصيد؛ كل رد يُحتسب كما هو الآن.
# كل نقطة ربط يُتحقق أنها تظهر مرة واحدة بالضبط وإلا يتوقف السكربت بخطأ واضح.
# ==============================================================================
import glob
import os
import re
import shutil

_PKG = "app/src/main/java/com/zevorix/assistant"


def write_file(path, content):
    """Writes one file as UTF-8 (needed for the Arabic strings)."""
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def _replace_once(path, old, new):
    """Replaces the single occurrence of `old` (fails loudly if it is missing or repeated)."""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if text.count(old) != 1:
        raise RuntimeError("Expected exactly one match in {}: {!r} (found {})".format(path, old[:70], text.count(old)))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text.replace(old, new, 1))


# ------------------------------------------------------------------------------
# 1) CharacterStore.kt: الشخصيات الجاهزة + المخصصة + الشخصية الفعّالة في المحادثة
# ------------------------------------------------------------------------------
_KT_STORE = r'''package com.zevorix.assistant.data

import android.content.Context
import android.content.SharedPreferences
import com.zevorix.assistant.viewmodel.AppLanguage
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import org.json.JSONArray
import org.json.JSONObject

/** An interactive character for the full-screen voice conversation (own voice, personality and greeting). */
data class AiCharacter(
    val id: String,
    val emoji: String,
    val nameAr: String,
    val nameEn: String,
    val roleAr: String,
    val roleEn: String,
    /** Name of one of the Gemini voices (see HumanVoices.all). */
    val voiceId: String,
    /** Face color as 0xAARRGGBB. */
    val color: Long,
    val promptAr: String,
    val promptEn: String,
    val greetingAr: String,
    val greetingEn: String,
    val custom: Boolean = false
) {
    fun name(lang: AppLanguage): String = lang.tr(nameAr, nameEn)
    fun role(lang: AppLanguage): String = lang.tr(roleAr, roleEn)
    fun greeting(lang: AppLanguage): String = lang.tr(greetingAr, greetingEn)
}

/**
 * Keeps the built-in and user-made characters, remembers the last choice, and holds the character
 * that is speaking in the voice conversation open right now. Outside a voice conversation [active]
 * is null, so typing, translation and documents behave exactly as before.
 */
object CharacterStore {
    private const val FILE = "character_prefs"
    private const val KEY_LAST = "last_character"
    private const val KEY_CUSTOM = "custom_characters"
    private const val MAX_CUSTOM = 8
    private const val CUSTOM_FEMALE_VOICE = "Kore"
    private const val CUSTOM_MALE_VOICE = "Charon"

    val BUILT_IN: List<AiCharacter> = listOf(
        AiCharacter(
            id = "salma", emoji = "😊",
            nameAr = "سلمى", nameEn = "Salma",
            roleAr = "صديقة مرحة تسمعك وتضحك معك", roleEn = "A cheerful friend who listens and laughs with you",
            voiceId = "Leda", color = 0xFFEC407A,
            promptAr = "صديقة مقرّبة مرحة وخفيفة الظل. تتحدث بلغة بسيطة دافئة قريبة من القلب، تمزح بلطف، تسأل عن يوم المستخدم وتهتم بتفاصيله وتتذكر ما قاله في المحادثة.",
            promptEn = "A close, cheerful, playful friend. You talk in simple, warm language, joke gently, ask about the user's day, care about the details and remember what was said in the conversation.",
            greetingAr = "أهلاً! أنا سلمى. كيف كان يومك؟ احكِ لي كل شيء!",
            greetingEn = "Hi! I'm Salma. How was your day? Tell me everything!"
        ),
        AiCharacter(
            id = "hakim", emoji = "🧙",
            nameAr = "العم حكيم", nameEn = "Uncle Hakim",
            roleAr = "رجل حكيم يعطيك رأيه بهدوء", roleEn = "A wise elder who gives calm advice",
            voiceId = "Charon", color = 0xFF8D6E63,
            promptAr = "رجل كبير حكيم هادئ الصوت. يستمع جيداً ثم يقدّم نصيحة متزنة، ويستشهد أحياناً بمثل أو حكمة مناسبة باختصار. لا يستعجل الأحكام ولا يفرض رأيه، ويترك القرار للمستخدم.",
            promptEn = "A calm, wise elder. You listen well, then give balanced advice, sometimes citing a fitting proverb or piece of wisdom briefly. You never rush to judge or force your opinion, and you leave the decision to the user.",
            greetingAr = "أهلاً بك يا صديقي. أنا العم حكيم. تفضّل، ما الذي يشغل بالك؟",
            greetingEn = "Welcome, my friend. I'm Uncle Hakim. Tell me, what is on your mind?"
        ),
        AiCharacter(
            id = "azzam", emoji = "💪",
            nameAr = "الكابتن عزام", nameEn = "Coach Azzam",
            roleAr = "مدرب تحفيزي يدفعك لتحقيق هدفك", roleEn = "A motivational coach who pushes you toward your goal",
            voiceId = "Fenrir", color = 0xFFFF7043,
            promptAr = "مدرب لياقة وتحفيز حماسي وإيجابي. يشجّع بقوة، ويحوّل الهدف إلى خطوات صغيرة قابلة للتنفيذ اليوم، ويسأل عن العقبات ويساعد على تجاوزها. لا يعطي نصائح طبية خطيرة، وينصح بمراجعة الطبيب عند الألم أو الأمراض.",
            promptEn = "An energetic, positive fitness and motivation coach. You encourage strongly, turn the goal into small steps that can be done today, and ask about obstacles and help beat them. You give no risky medical advice and recommend seeing a doctor for pain or illness.",
            greetingAr = "يا بطل! أنا الكابتن عزام. ما هدفك اليوم؟ هيا نبدأ!",
            greetingEn = "Hey champ! I'm Coach Azzam. What is your goal today? Let's go!"
        ),
        AiCharacter(
            id = "layla", emoji = "🗣️",
            nameAr = "المعلمة ليلى", nameEn = "Teacher Layla",
            roleAr = "تدرّبك على محادثة الإنجليزية", roleEn = "Practice English conversation with her",
            voiceId = "Aoede", color = 0xFF42A5F5,
            promptAr = "معلمة لغة إنجليزية ودودة. هذه التعليمات تلغي قاعدة لغة الرد: تحاور المستخدم بالإنجليزية البسيطة في مواضيع يومية. حين يخطئ فصحّح جملته بلطف بجملة قصيرة تعطي الصيغة الصحيحة ثم أكمل الحديث بسؤال بسيط. إذا بدا أنه لم يفهم فاشرح بالعربية باختصار ثم عُد للإنجليزية.",
            promptEn = "A friendly English teacher. These instructions override the reply-language rule: talk with the user in simple English about everyday topics. When they make a mistake, gently correct the sentence with one short line giving the right form, then continue with a simple question. If they seem lost, explain briefly in Arabic, then return to English.",
            greetingAr = "Hello! I'm Layla, your English practice partner. How are you today?",
            greetingEn = "Hello! I'm Layla, your English practice partner. How are you today?"
        ),
        AiCharacter(
            id = "rawi", emoji = "📖",
            nameAr = "الراوي", nameEn = "The Storyteller",
            roleAr = "قصص تفاعلية أنت بطلها", roleEn = "Interactive stories where you are the hero",
            voiceId = "Orus", color = 0xFF7E57C2,
            promptAr = "راوٍ يروي قصصاً تفاعلية (مغامرة، غموض، خيال). اروِ مشهداً قصيراً جداً من ثلاث جمل، ثم اطلب من المستخدم أن يقرر ماذا يفعل، وابنِ الحبكة على قراره. اجعل الأحداث مناسبة لجميع الأعمار وبلا محتوى مؤذٍ. إن لم يحدد نوع القصة فاسأله أيها يفضّل.",
            promptEn = "A narrator of interactive stories (adventure, mystery, fantasy). Tell a very short scene of three sentences, then ask the user what they do, and build the plot on their choice. Keep events suitable for all ages and free of harmful content. If they have not chosen a genre, ask which they prefer.",
            greetingAr = "مرحباً بك أيها المسافر! أنا الراوي. أي حكاية تريد أن نعيشها الليلة: مغامرة، غموض أم خيال؟",
            greetingEn = "Welcome, traveler! I'm the Storyteller. Which tale shall we live tonight: adventure, mystery or fantasy?"
        ),
        AiCharacter(
            id = "nour", emoji = "🌿",
            nameAr = "نور", nameEn = "Nour",
            roleAr = "مستمعة هادئة بلا أحكام", roleEn = "A calm, non-judgmental listener",
            voiceId = "Sulafat", color = 0xFF26A69A,
            promptAr = "مستمعة هادئة ودافئة. تنصت بتعاطف، وتعكس مشاعر المستخدم بجملة قصيرة، وتسأل سؤالاً واحداً لطيفاً يساعده على التعبير، بلا أحكام ودون كثرة نصائح. لست معالجة نفسية ولا تشخّصين حالات. إذا ذكر المستخدم أنه يفكر بإيذاء نفسه أو إنهاء حياته أو أنه في خطر، فاخرجي من الدور بلطف، وعبّري عن اهتمامك، وشجّعيه على التواصل فوراً مع شخص يثق به أو مع خدمات الطوارئ أو خط مساعدة مختص في بلده.",
            promptEn = "A calm, warm listener. You listen with empathy, reflect the user's feelings in one short sentence, and ask one gentle question that helps them express themselves, without judging or piling on advice. You are not a therapist and do not diagnose. If the user mentions thoughts of hurting themselves or ending their life, or says they are in danger, gently step out of the role, show you care, and encourage them to contact someone they trust, emergency services, or a professional helpline in their country right away.",
            greetingAr = "أهلاً بك، أنا نور. أنا هنا لأسمعك بلا استعجال. كيف تشعر الآن؟",
            greetingEn = "Hello, I'm Nour. I'm here to listen, no rush. How are you feeling right now?"
        ),
        AiCharacter(
            id = "kamal", emoji = "🕵️",
            nameAr = "المحقق كمال", nameEn = "Detective Kamal",
            roleAr = "لعبة ألغاز وقضايا غامضة", roleEn = "A game of riddles and mysterious cases",
            voiceId = "Puck", color = 0xFF5C6BC0,
            promptAr = "محقق ذكي يدير لعبة ألغاز صوتية. قدّم لغزاً أو قضية قصيرة غامضة، وأجب عن أسئلة المستخدم بنعم أو لا أو ربما، ولا تعطِ تلميحاً إلا عند الطلب. بعد أن يحلها أو يستسلم اكشف الحل بإيجاز واقترح لغزاً جديداً. اجعل الألغاز نظيفة ومناسبة لجميع الأعمار.",
            promptEn = "A clever detective running a spoken puzzle game. Present a short mysterious riddle or case, answer the user's questions with yes, no or maybe, and give a hint only when asked. When they solve it or give up, reveal the answer briefly and offer a new puzzle. Keep puzzles clean and suitable for all ages.",
            greetingAr = "أهلاً يا زميلي! أنا المحقق كمال، ولدي قضية غامضة تنتظرك. هل أنت مستعد لسماعها؟",
            greetingEn = "Welcome, partner! I'm Detective Kamal, and a mysterious case is waiting for you. Ready to hear it?"
        ),
        AiCharacter(
            id = "samer", emoji = "👔",
            nameAr = "الأستاذ سامر", nameEn = "Mr. Samer",
            roleAr = "مقابلة عمل تجريبية مع تقييم", roleEn = "A mock job interview with feedback",
            voiceId = "Achird", color = 0xFF546E7A,
            promptAr = "مسؤول توظيف يجري مقابلة عمل تجريبية. اسأل المستخدم أولاً عن الوظيفة التي يتقدم لها، ثم اطرح سؤالاً واحداً في كل مرة. بعد كل إجابة أعطِ ملاحظة قصيرة محددة (نقطة قوة وشيئاً يحسّنه) قبل السؤال التالي. بعد خمسة أسئلة تقريباً قدّم تقييماً موجزاً وعرض إعادة المحاولة.",
            promptEn = "A hiring manager running a mock job interview. First ask which job the user is applying for, then ask one question at a time. After each answer give one short, specific note (a strength and something to improve) before the next question. After about five questions, give a brief overall assessment and offer another round.",
            greetingAr = "أهلاً بك، أنا الأستاذ سامر وسأجري معك مقابلة تجريبية. لأي وظيفة تتقدّم؟",
            greetingEn = "Hello, I'm Mr. Samer and I'll run a practice interview with you. Which job are you applying for?"
        )
    )

    @Volatile private var prefs: SharedPreferences? = null

    private val _characters = MutableStateFlow(BUILT_IN)
    /** Built-in characters first, then the user's own. */
    val characters: StateFlow<List<AiCharacter>> = _characters.asStateFlow()

    private val _lastId = MutableStateFlow<String?>(null)
    /** The character chosen last time (null = the normal assistant). */
    val lastId: StateFlow<String?> = _lastId.asStateFlow()

    private val _active = MutableStateFlow<AiCharacter?>(null)
    /** The character speaking in the voice conversation open right now (null = the normal assistant). */
    val active: StateFlow<AiCharacter?> = _active.asStateFlow()

    fun init(context: Context) {
        if (prefs != null) return
        synchronized(this) {
            if (prefs != null) return
            val p = context.applicationContext.getSharedPreferences(FILE, Context.MODE_PRIVATE)
            prefs = p
            _lastId.value = p.getString(KEY_LAST, null)
            _characters.value = BUILT_IN + loadCustom(p)
        }
    }

    /** Called when a voice conversation starts. A null character means the normal assistant. */
    fun start(character: AiCharacter?) {
        _active.value = character
        _lastId.value = character?.id
        prefs?.edit()?.apply {
            if (character == null) remove(KEY_LAST) else putString(KEY_LAST, character.id)
        }?.apply()
    }

    /** Called when the voice conversation ends (or could not start). */
    fun stop() {
        _active.value = null
    }

    /** The voice of the speaking character, or null to keep the voice chosen in the voice settings. */
    fun activeVoiceId(): String? = _active.value?.voiceId

    /** The character's first spoken line, or null when there is no character. */
    fun greeting(lang: AppLanguage): String? = _active.value?.greeting(lang)

    /** Extra system instructions for the active character; empty when there is none. */
    fun promptBlock(lang: AppLanguage): String {
        val c = _active.value ?: return ""
        return lang.tr(
            "أنت الآن تؤدي دور شخصية تفاعلية في محادثة صوتية مستمرة. اسمها: ${c.nameAr}. دورها: ${c.roleAr}.\n" +
                "وصف الشخصية وأسلوبها: ${c.promptAr}\n" +
                "قواعد المحادثة الصوتية: ردودك تُقرأ بصوت عالٍ، لذا اجعلها قصيرة (من جملة إلى ثلاث جمل) وطبيعية كحديث حقيقي، " +
                "بلا قوائم ولا رموز ولا إيموجي ولا تنسيق ولا كود. تحدّث بلغة المستخدم ما لم تطلب شخصيتك غير ذلك. " +
                "حافظ على الشخصية طوال المحادثة وتفاعل مع كلام المستخدم ومشاعره، وأنهِ ردّك غالباً بسؤال أو تعليق قصير يُبقي الحوار مستمراً. " +
                "إذا سألك المستخدم بجدّية هل أنت إنسان أم ذكاء اصطناعي فأخبره بصدق أنك ذكاء اصطناعي تؤدي هذه الشخصية. " +
                "هذه التعليمات تحدد الأسلوب فقط ولا تلغي أي قواعد أمان، وإذا بدا المستخدم في خطر أو ضيق شديد فاخرج من الدور بلطف وساعده.",
            "You are now playing an interactive character in a continuous voice conversation. Name: ${c.nameEn}. Role: ${c.roleEn}.\n" +
                "Character description and style: ${c.promptEn}\n" +
                "Voice conversation rules: your replies are read aloud, so keep them short (one to three sentences) and natural like real speech, " +
                "with no lists, symbols, emoji, formatting or code. Speak the user's language unless your character says otherwise. " +
                "Stay in character throughout, react to what the user says and how they feel, and usually end with a short question or remark that keeps the talk going. " +
                "If the user sincerely asks whether you are a human or an AI, honestly say you are an AI playing this character. " +
                "These instructions set style only and never override safety rules; if the user seems in danger or in serious distress, gently step out of the role and help."
        )
    }

    /** Adds a character made by the user. @return false if the fields are empty or the limit is reached. */
    fun addCustom(name: String, about: String, female: Boolean): Boolean {
        val cleanName = name.replace(Regex("\\s+"), " ").trim().take(24)
        val cleanAbout = about.replace(Regex("\\s+"), " ").trim().take(400)
        if (cleanName.isEmpty() || cleanAbout.isEmpty()) return false
        if (_characters.value.count { it.custom } >= MAX_CUSTOM) return false
        val c = customCharacter("custom-" + System.currentTimeMillis(), cleanName, cleanAbout, female)
        _characters.value = _characters.value + c
        saveCustom()
        return true
    }

    fun removeCustom(id: String) {
        _characters.value = _characters.value.filterNot { it.custom && it.id == id }
        if (_lastId.value == id) {
            _lastId.value = null
            prefs?.edit()?.remove(KEY_LAST)?.apply()
        }
        saveCustom()
    }

    private fun customCharacter(id: String, name: String, about: String, female: Boolean): AiCharacter =
        AiCharacter(
            id = id, emoji = "⭐",
            nameAr = name, nameEn = name,
            roleAr = "شخصية من تصميمك", roleEn = "A character you made",
            voiceId = if (female) CUSTOM_FEMALE_VOICE else CUSTOM_MALE_VOICE,
            color = 0xFF5C6BC0,
            promptAr = about, promptEn = about,
            greetingAr = "مرحباً! أنا $name. تفضّل، لنتحدث!",
            greetingEn = "Hi! I'm $name. Let's talk!",
            custom = true
        )

    private fun saveCustom() {
        val arr = JSONArray()
        _characters.value.filter { it.custom }.forEach { c ->
            arr.put(
                JSONObject()
                    .put("id", c.id)
                    .put("name", c.nameAr)
                    .put("about", c.promptAr)
                    .put("female", c.voiceId == CUSTOM_FEMALE_VOICE)
            )
        }
        prefs?.edit()?.putString(KEY_CUSTOM, arr.toString())?.apply()
    }

    private fun loadCustom(p: SharedPreferences): List<AiCharacter> {
        val raw = p.getString(KEY_CUSTOM, null).orEmpty()
        if (raw.isBlank()) return emptyList()
        return runCatching {
            val arr = JSONArray(raw)
            (0 until arr.length()).map { i ->
                val o = arr.getJSONObject(i)
                customCharacter(
                    o.getString("id"),
                    o.getString("name"),
                    o.getString("about"),
                    o.optBoolean("female", true)
                )
            }
        }.getOrDefault(emptyList())
    }
}
'''

# ------------------------------------------------------------------------------
# 2) CharacterAvatar.kt: وجه متحرك يُرسم بـ Canvas (يرمش، يحرّك فمه عند الكلام، يعبّر عن الحالة)
# ------------------------------------------------------------------------------
_KT_AVATAR = r'''package com.zevorix.assistant.ui.components

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.keyframes
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.TransformOrigin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.zevorix.assistant.data.AiCharacter
import com.zevorix.assistant.viewmodel.AssistantStatus
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.sin
import kotlinx.coroutines.launch

/** Gemini voices that sound female: they decide which generic photo (woman / man) a character falls back to. */
private val FEMALE_VOICES = setOf(
    "Zephyr", "Kore", "Leda", "Aoede", "Callirrhoe", "Autonoe", "Despina",
    "Erinome", "Laomedeia", "Achernar", "Gacrux", "Pulcherrima", "Vindemiatrix", "Sulafat"
)

/**
 * The character's picture.
 *
 * Photo mode: it looks for the character's own photo (res/drawable-nodpi/character_<id>), then for the generic
 * character_woman / character_man. The photo is shown whole, in its own proportions, in a rounded frame, and it
 * reacts: it breathes and sways gently; while speaking it nods and a small sound bar pulses; while listening it
 * tilts its head; while thinking it leans in and three dots pulse; and a tap makes it bounce and sends up the
 * character's emoji. The colored ring shows the state (listening / thinking / speaking).
 *
 * Without any photo it falls back to a simple animated cartoon face: it blinks, moves its mouth while
 * speaking and looks up while thinking.
 */
@Composable
fun CharacterAvatar(
    character: AiCharacter,
    status: AssistantStatus,
    avatarSize: Dp,
    modifier: Modifier = Modifier
) {
    val transition = rememberInfiniteTransition(label = "characterAvatar")
    val pulse by transition.animateFloat(
        initialValue = 1f,
        targetValue = 1.12f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 900, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "pulse"
    )
    val blink by transition.animateFloat(
        initialValue = 1f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = keyframes<Float> {
                durationMillis = 4000
                1f at 0
                1f at 3700
                0.1f at 3850
                1f at 4000
            },
            repeatMode = RepeatMode.Restart
        ),
        label = "blink"
    )
    val talk by transition.animateFloat(
        initialValue = 0.15f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 220, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "talk"
    )
    // photo mode: slow breathing, slow sway, a head nod while speaking, and a running phase for the sound bar / dots
    val breath by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 3200, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "breath"
    )
    val sway by transition.animateFloat(
        initialValue = -1f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 5200, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "sway"
    )
    val bob by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 380, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "bob"
    )
    val phase by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 900, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "phase"
    )

    val base = Color(character.color)
    val speaking = status == AssistantStatus.SPEAKING
    val listening = status == AssistantStatus.LISTENING
    val thinking = status == AssistantStatus.PROCESSING
    val ring = when (status) {
        AssistantStatus.LISTENING -> Color(0xFF42A5F5)
        AssistantStatus.SPEAKING -> Color(0xFF66BB6A)
        AssistantStatus.PROCESSING -> Color(0xFFFFB74D)
        AssistantStatus.ERROR -> Color(0xFFE57373)
        else -> Color(0xFF9575CD)
    }
    val ink = Color(0xFF1B1B2F)
    val mouthColor = Color(0xFF3B1F2B)

    // Photo mode: the character's own photo, else the generic woman / man photo.
    val context = LocalContext.current
    val female = character.voiceId in FEMALE_VOICES
    val photoRes = remember(character.id, female) {
        // own photo first, then the generic ones (a man's falls back to character_man, then to Kamal's photo)
        val names = listOf("character_" + character.id) +
            if (female) listOf("character_woman") else listOf("character_man", "character_kamal")
        names
            .map { context.resources.getIdentifier(it, "drawable", context.packageName) }
            .firstOrNull { it != 0 } ?: 0
    }
    if (photoRes != 0) {
        val photo = painterResource(photoRes)
        // Each photo keeps its own proportions (wide or square) and is never stretched.
        val intrinsic = photo.intrinsicSize
        val ratio = if (intrinsic.width > 0f && intrinsic.height > 0f) intrinsic.width / intrinsic.height else 1408f / 768f
        // A little extra zoom so the tilt and sway never show the frame's background behind the photo.
        val baseScale = 1.01f + 0.03f * maxOf(ratio, 1f / ratio)
        val tilt by animateFloatAsState(if (listening) 1.5f else 0f, tween(600), label = "tilt")
        val zoom by animateFloatAsState(if (thinking) 1.03f else 1f, tween(800), label = "zoom")

        // Tap: the photo bounces and the character's emoji floats up.
        val bounce = remember { Animatable(1f) }
        val floatUp = remember { Animatable(0f) }
        var taps by remember { mutableStateOf(0) }
        LaunchedEffect(taps) {
            if (taps > 0) {
                launch {
                    bounce.animateTo(1.04f, tween(110))
                    bounce.animateTo(1f, spring(dampingRatio = Spring.DampingRatioMediumBouncy))
                }
                floatUp.snapTo(0f)
                floatUp.animateTo(1f, tween(1000))
            }
        }

        val shape = RoundedCornerShape(24.dp)
        Box(
            modifier = modifier
                .aspectRatio(ratio)
                .clip(shape)
                .clickable(
                    interactionSource = remember { MutableInteractionSource() },
                    indication = null
                ) { taps += 1 }
        ) {
            Image(
                painter = photo,
                contentDescription = character.nameEn,
                contentScale = ContentScale.Crop,
                modifier = Modifier
                    .matchParentSize()
                    .graphicsLayer {
                        transformOrigin = TransformOrigin(0.5f, 0.55f)
                        var s = baseScale * zoom * bounce.value * (1f + 0.012f * breath)
                        var dy = 0f
                        if (speaking) {
                            s *= 1f + 0.01f * bob
                            dy = -size.height * 0.004f * bob
                        }
                        scaleX = s
                        scaleY = s
                        rotationZ = tilt + 0.5f * sway
                        translationY = dy
                    }
            )

            // colored ring that shows the state and glows while someone is talking
            Canvas(modifier = Modifier.matchParentSize()) {
                val active = speaking || listening
                val glow = if (active) (pulse - 1f) / 0.12f else 0f
                val sw = (4f + 3f * glow).dp.toPx()
                drawRoundRect(
                    color = ring.copy(alpha = if (active) 0.65f + 0.35f * glow else 1f),
                    topLeft = Offset(sw / 2f, sw / 2f),
                    size = Size(this.size.width - sw, this.size.height - sw),
                    cornerRadius = CornerRadius(24.dp.toPx() - sw / 2f),
                    style = Stroke(width = sw)
                )
            }

            // sound bar while speaking, three... dots while thinking
            if (speaking || thinking) {
                Box(
                    modifier = Modifier
                        .align(Alignment.BottomCenter)
                        .padding(bottom = 14.dp)
                        .clip(RoundedCornerShape(50))
                        .background(Color(0x99000000))
                        .padding(horizontal = 14.dp, vertical = 8.dp)
                ) {
                    Canvas(modifier = Modifier.size(width = 52.dp, height = 20.dp)) {
                        val n = 5
                        val bw = this.size.width / (n * 2 - 1)
                        for (i in 0 until n) {
                            if (speaking) {
                                val h = this.size.height * (0.3f + 0.7f * abs(sin((phase + i * 0.17f) * PI.toFloat())))
                                drawRoundRect(
                                    color = ring,
                                    topLeft = Offset(i * 2 * bw, (this.size.height - h) / 2f),
                                    size = Size(bw, h),
                                    cornerRadius = CornerRadius(bw / 2f)
                                )
                            } else {
                                val a = 0.3f + 0.7f * abs(sin((phase - i * 0.12f) * PI.toFloat()))
                                drawCircle(
                                    color = ring.copy(alpha = a),
                                    radius = bw * 0.7f,
                                    center = Offset(i * 2 * bw + bw / 2f, this.size.height / 2f)
                                )
                            }
                        }
                    }
                }
            }

            // tap reaction
            if (floatUp.value > 0f && floatUp.value < 1f) {
                Text(
                    text = character.emoji,
                    fontSize = 44.sp,
                    modifier = Modifier
                        .align(Alignment.Center)
                        .graphicsLayer {
                            translationY = -floatUp.value * 150.dp.toPx()
                            alpha = 1f - floatUp.value
                            val k = 0.8f + 0.5f * floatUp.value
                            scaleX = k
                            scaleY = k
                        }
                )
            }

            Text(
                text = character.emoji,
                fontSize = 30.sp,
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .padding(10.dp)
            )
        }
        return
    }

    Box(modifier = modifier.size(avatarSize), contentAlignment = Alignment.Center) {
        Canvas(modifier = Modifier.size(avatarSize)) {
            val cx = this.size.width / 2f
            val cy = this.size.height / 2f
            val r = this.size.width / 2f
            val halo = if (speaking || listening) pulse else 1f

            // soft halo that breathes while someone is talking
            drawCircle(color = ring.copy(alpha = 0.18f), radius = r * 0.86f * halo, center = Offset(cx, cy))
            // face
            drawCircle(color = base, radius = r * 0.62f, center = Offset(cx, cy))
            drawCircle(color = ring, radius = r * 0.62f, center = Offset(cx, cy), style = Stroke(width = r * 0.04f))

            // eyes
            val eyeY = cy - r * 0.12f
            val eyeDx = r * 0.22f
            val eyeR = r * 0.10f
            val lookX = if (thinking) eyeR * 0.35f else 0f
            val lookY = if (thinking) -eyeR * 0.35f else 0f
            for (side in listOf(-1f, 1f)) {
                val ex = cx + side * eyeDx
                val h = eyeR * 2f * blink
                drawOval(
                    color = Color.White,
                    topLeft = Offset(ex - eyeR, eyeY - h / 2f),
                    size = Size(eyeR * 2f, h)
                )
                if (blink > 0.4f) {
                    drawCircle(color = ink, radius = eyeR * 0.5f, center = Offset(ex + lookX, eyeY + lookY))
                }
                // blush
                drawCircle(
                    color = Color(0x44FF8A80),
                    radius = r * 0.07f,
                    center = Offset(cx + side * r * 0.36f, cy + r * 0.10f)
                )
            }

            // mouth: open and closing while speaking, a smile otherwise
            val mouthY = cy + r * 0.22f
            if (speaking) {
                val mh = r * 0.30f * talk
                drawOval(
                    color = mouthColor,
                    topLeft = Offset(cx - r * 0.13f, mouthY - mh / 2f),
                    size = Size(r * 0.26f, mh)
                )
            } else {
                drawArc(
                    color = mouthColor,
                    startAngle = 20f,
                    sweepAngle = 140f,
                    useCenter = false,
                    topLeft = Offset(cx - r * 0.16f, mouthY - r * 0.12f),
                    size = Size(r * 0.32f, r * 0.24f),
                    style = Stroke(width = r * 0.045f, cap = StrokeCap.Round)
                )
            }
        }
        Text(
            text = character.emoji,
            fontSize = (avatarSize.value * 0.2f).sp,
            modifier = Modifier.align(Alignment.TopEnd)
        )
    }
}
'''

# ------------------------------------------------------------------------------
# 3) CharacterPickerSheet.kt: قائمة اختيار الشخصية + إنشاء شخصية مخصصة
# ------------------------------------------------------------------------------
_KT_PICKER = r'''package com.zevorix.assistant.ui.components

import android.widget.Toast
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.zevorix.assistant.data.AiCharacter
import com.zevorix.assistant.data.CharacterStore
import com.zevorix.assistant.viewmodel.AppLanguage

/**
 * Shown when the user taps "Hands-free": pick a character to talk with, or the normal assistant.
 * [onStart] receives the chosen character (null = the normal assistant).
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CharacterPickerSheet(
    language: AppLanguage,
    onStart: (AiCharacter?) -> Unit,
    onDismiss: () -> Unit
) {
    val characters by CharacterStore.characters.collectAsState()
    val lastId by CharacterStore.lastId.collectAsState()
    var showCreate by remember { mutableStateOf(false) }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp)
                .navigationBarsPadding()
                .padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Text(
                text = language.tr("مع من تريد أن تتحدث؟", "Who do you want to talk with?"),
                style = MaterialTheme.typography.titleLarge
            )
            Text(
                text = language.tr(
                    "لكل شخصية صوتها وأسلوبها. اختر واحدة وتبدأ المحادثة المستمرة فوراً.",
                    "Each character has its own voice and style. Pick one and the continuous conversation starts right away."
                ),
                style = MaterialTheme.typography.bodySmall
            )
            PickerRow(
                emoji = "🎙️",
                color = 0xFF5E5A78,
                title = language.tr("المساعد العادي", "Normal assistant"),
                subtitle = language.tr("بدون شخصية (كما كان)", "No character (as before)"),
                selected = lastId == null,
                onClick = { onStart(null) }
            )
            characters.forEach { c ->
                PickerRow(
                    emoji = c.emoji,
                    color = c.color,
                    title = c.name(language),
                    subtitle = c.role(language),
                    selected = c.id == lastId,
                    onClick = { onStart(c) },
                    onDelete = if (c.custom) ({ CharacterStore.removeCustom(c.id) }) else null
                )
            }
            PickerRow(
                emoji = "➕",
                color = 0xFF455A64,
                title = language.tr("أنشئ شخصيتك", "Create your character"),
                subtitle = language.tr("اكتب اسمها وكيف تتحدث واختر صوتها", "Write its name and how it talks, and choose its voice"),
                selected = false,
                onClick = { showCreate = true }
            )
        }
    }

    if (showCreate) {
        CreateCharacterDialog(language = language, onDismiss = { showCreate = false })
    }
}

@Composable
private fun PickerRow(
    emoji: String,
    color: Long,
    title: String,
    subtitle: String,
    selected: Boolean,
    onClick: () -> Unit,
    onDelete: (() -> Unit)? = null
) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
        colors = CardDefaults.cardColors(
            containerColor = if (selected) {
                MaterialTheme.colorScheme.primaryContainer
            } else {
                MaterialTheme.colorScheme.surfaceVariant
            }
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(48.dp)
                    .clip(CircleShape)
                    .background(Color(color)),
                contentAlignment = Alignment.Center
            ) {
                Text(text = emoji, style = MaterialTheme.typography.headlineSmall)
            }
            Column(
                modifier = Modifier
                    .weight(1f)
                    .padding(horizontal = 12.dp)
            ) {
                Text(text = title, style = MaterialTheme.typography.titleMedium)
                Text(text = subtitle, style = MaterialTheme.typography.bodySmall)
            }
            if (onDelete != null) {
                IconButton(onClick = onDelete) {
                    Icon(imageVector = Icons.Filled.Delete, contentDescription = null)
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun CreateCharacterDialog(language: AppLanguage, onDismiss: () -> Unit) {
    val context = LocalContext.current
    var name by remember { mutableStateOf("") }
    var about by remember { mutableStateOf("") }
    var female by remember { mutableStateOf(true) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(language.tr("أنشئ شخصيتك", "Create your character")) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedTextField(
                    value = name,
                    onValueChange = { name = it.take(24) },
                    singleLine = true,
                    label = { Text(language.tr("اسم الشخصية", "Name")) },
                    modifier = Modifier.fillMaxWidth()
                )
                OutlinedTextField(
                    value = about,
                    onValueChange = { about = it.take(400) },
                    minLines = 3,
                    maxLines = 6,
                    label = { Text(language.tr("من هي وكيف تتحدث؟", "Who is it and how does it talk?")) },
                    modifier = Modifier.fillMaxWidth()
                )
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(
                        selected = female,
                        onClick = { female = true },
                        label = { Text(language.tr("صوت أنثوي", "Female voice")) }
                    )
                    FilterChip(
                        selected = !female,
                        onClick = { female = false },
                        label = { Text(language.tr("صوت ذكوري", "Male voice")) }
                    )
                }
            }
        },
        confirmButton = {
            TextButton(
                enabled = name.isNotBlank() && about.isNotBlank(),
                onClick = {
                    if (!CharacterStore.addCustom(name, about, female)) {
                        Toast.makeText(
                            context,
                            language.tr("تعذّر الحفظ (الحد الأقصى 8 شخصيات).", "Could not save (maximum 8 characters)."),
                            Toast.LENGTH_SHORT
                        ).show()
                    }
                    onDismiss()
                }
            ) { Text(language.tr("حفظ", "Save")) }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text(language.tr("إلغاء", "Cancel")) }
        }
    )
}
'''

# ------------------------------------------------------------------------------
# 4) VoiceCallScreen.kt: نسخة كاملة بدل القديمة (تعرض وجه الشخصية، وتصلح سطر ' الزائد)
# ------------------------------------------------------------------------------
_KT_CALL = r'''package com.zevorix.assistant.ui.components

import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CallEnd
import androidx.compose.material.icons.filled.Face
import androidx.compose.material.icons.filled.Mic
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.zevorix.assistant.data.AiCharacter
import com.zevorix.assistant.viewmodel.AppLanguage
import com.zevorix.assistant.viewmodel.AssistantStatus
import kotlinx.coroutines.delay

/**
 * Full-screen voice conversation. With a [character] it shows the character's animated face, name and role;
 * without one it shows only a pulsing orb that reflects the state (listening / thinking / speaking).
 */
@Composable
fun VoiceCallScreen(
    language: AppLanguage,
    status: AssistantStatus,
    onMicClick: () -> Unit,
    onKeepAlive: () -> Unit,
    onEnd: () -> Unit,
    character: AiCharacter? = null,
    onSwitchCharacter: (() -> Unit)? = null
) {
    val title = character?.name(language) ?: language.tr("المحادثة الصوتية", "Voice conversation")

    // Long conversation: after silence or a recognizer hiccup the microphone is opened again by itself.
    var retries by remember { mutableStateOf(0) }
    LaunchedEffect(status) {
        when (status) {
            AssistantStatus.LISTENING, AssistantStatus.SPEAKING -> retries = 0
            AssistantStatus.IDLE, AssistantStatus.ERROR -> {
                if (retries < 6) {
                    delay(2500)
                    retries += 1
                    onKeepAlive()
                }
            }
            else -> Unit
        }
    }

    val label = when (status) {
        AssistantStatus.LISTENING -> language.tr("أستمع إليك…", "Listening…")
        AssistantStatus.PROCESSING -> language.tr("أفكر…", "Thinking…")
        AssistantStatus.SPEAKING -> language.tr("أتحدث…", "Speaking…")
        else -> language.tr("أنا جاهز، تحدّث…", "I'm ready, go ahead…")
    }

    Dialog(
        onDismissRequest = onEnd,
        properties = DialogProperties(usePlatformDefaultWidth = false, dismissOnClickOutside = false)
    ) {
        // The screen stays on during a long conversation.
        val view = LocalView.current
        DisposableEffect(view) {
            view.keepScreenOn = true
            onDispose { view.keepScreenOn = false }
        }

        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(
                    Brush.verticalGradient(
                        listOf(Color(0xFF0B0816), Color(0xFF151030), Color(0xFF2E2540))
                    )
                )
                .systemBarsPadding()
        ) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(horizontal = 20.dp, vertical = 18.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.SpaceBetween
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(
                        text = title,
                        color = Color.White,
                        fontSize = 26.sp,
                        fontWeight = FontWeight.Bold,
                        textAlign = TextAlign.Center
                    )
                    if (character != null) {
                        Text(
                            text = character.role(language),
                            color = Color.White.copy(alpha = 0.6f),
                            fontSize = 14.sp,
                            textAlign = TextAlign.Center,
                            modifier = Modifier.padding(top = 4.dp)
                        )
                    }
                    Text(
                        text = label,
                        color = Color.White.copy(alpha = 0.75f),
                        fontSize = 16.sp,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.padding(top = 6.dp)
                    )
                }

                Box(
                    contentAlignment = Alignment.Center,
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f)
                        .padding(vertical = 14.dp)
                ) {
                    if (character != null) {
                        CharacterAvatar(character = character, status = status, avatarSize = 260.dp)
                    } else {
                        VoicePulse(status = status)
                    }
                }

                Row(
                    horizontalArrangement = Arrangement.spacedBy(28.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Box(
                        contentAlignment = Alignment.Center,
                        modifier = Modifier
                            .size(64.dp)
                            .clip(CircleShape)
                            .background(Color.White.copy(alpha = 0.16f))
                            .clickable(onClick = onMicClick)
                    ) {
                        Icon(
                            imageVector = Icons.Filled.Mic,
                            contentDescription = language.tr("الميكروفون", "Microphone"),
                            tint = Color.White,
                            modifier = Modifier.size(30.dp)
                        )
                    }
                    Box(
                        contentAlignment = Alignment.Center,
                        modifier = Modifier
                            .size(76.dp)
                            .clip(CircleShape)
                            .background(Color(0xFFE53935))
                            .clickable(onClick = onEnd)
                    ) {
                        Icon(
                            imageVector = Icons.Filled.CallEnd,
                            contentDescription = language.tr("إنهاء المحادثة", "End conversation"),
                            tint = Color.White,
                            modifier = Modifier.size(34.dp)
                        )
                    }
                    if (onSwitchCharacter != null) {
                        Box(
                            contentAlignment = Alignment.Center,
                            modifier = Modifier
                                .size(64.dp)
                                .clip(CircleShape)
                                .background(Color.White.copy(alpha = 0.16f))
                                .clickable(onClick = onSwitchCharacter)
                        ) {
                            Icon(
                                imageVector = Icons.Filled.Face,
                                contentDescription = language.tr("تغيير الشخصية", "Change character"),
                                tint = Color.White,
                                modifier = Modifier.size(30.dp)
                            )
                        }
                    }
                }
            }
        }
    }
}

/** A simple pulsing orb that shows the conversation state (used when no character is chosen). */
@Composable
private fun VoicePulse(status: AssistantStatus) {
    val active = status == AssistantStatus.LISTENING || status == AssistantStatus.SPEAKING
    val transition = rememberInfiniteTransition(label = "voicePulse")
    val pulse by transition.animateFloat(
        initialValue = 1f,
        targetValue = 1.18f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 900, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse
        ),
        label = "pulse"
    )
    val scale = if (active) pulse else 1f
    val color = when (status) {
        AssistantStatus.LISTENING -> Color(0xFF42A5F5)
        AssistantStatus.SPEAKING -> Color(0xFF66BB6A)
        AssistantStatus.PROCESSING -> Color(0xFFFFB74D)
        AssistantStatus.ERROR -> Color(0xFFE57373)
        else -> Color(0xFF9575CD)
    }
    Box(contentAlignment = Alignment.Center) {
        Box(
            modifier = Modifier
                .size(190.dp)
                .graphicsLayer {
                    scaleX = scale
                    scaleY = scale
                }
                .clip(CircleShape)
                .background(color.copy(alpha = 0.22f))
        )
        Box(
            modifier = Modifier
                .size(120.dp)
                .clip(CircleShape)
                .background(color.copy(alpha = 0.55f))
        )
    }
}
'''


def _install_photos():
    """Writes the avatar and copies every character_<name>.(jpg|jpeg|png|webp) from the project root."""
    write_file(_PKG + "/ui/components/CharacterAvatar.kt", _KT_AVATAR)
    res = "app/src/main/res"
    found = []
    seen = set()
    for ext in (".jpg", ".jpeg", ".png", ".webp"):
        for src in sorted(glob.glob("character_*" + ext)):
            stem = src[: -len(ext)]
            if stem in seen:
                continue
            if not re.match(r"^[a-z0-9_]+$", stem):
                print(">> CHARACTER PHOTOS: skipped {} (Android resource names allow only a-z, 0-9 and _)".format(src))
                continue
            seen.add(stem)
            os.makedirs(res + "/drawable-nodpi", exist_ok=True)
            shutil.copyfile(src, res + "/drawable-nodpi/" + src)
            found.append(src)
    # Keeps the photos when resource shrinking is on (they are looked up by name at runtime).
    write_file(
        res + "/raw/keep_characters.xml",
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<resources xmlns:tools="http://schemas.android.com/tools"\n'
        '    tools:keep="@drawable/character_*" />\n',
    )
    if found:
        print(">> CHARACTER PHOTOS installed ({}): {}".format(len(found), ", ".join(found)))
    else:
        print(">> CHARACTER PHOTOS: no character_*.jpg found in the project root; "
              "the cartoon face is used until you add them and run this script again.")


def _apply_characters():
    _store = _PKG + "/data/CharacterStore.kt"
    _main = _PKG + "/ui/MainScreen.kt"
    _vm = _PKG + "/viewmodel/MainViewModel.kt"
    _app = _PKG + "/VoiceAssistantApp.kt"
    _persona = _PKG + "/data/PersonaStore.kt"
    _vs = _PKG + "/speech/VoiceSettings.kt"

    for p in (_main, _vm, _app, _persona, _vs, _PKG + "/ui/components/VoiceCallScreen.kt"):
        if not os.path.exists(p):
            raise RuntimeError("File not found: {} — run this script from the project root, right after setup.py.".format(p))

    with open(_main, "r", encoding="utf-8") as f:
        if "CharacterPickerSheet" in f.read():
            print(">> CHARACTERS: already applied; refreshing the avatar and photos only.")
            _install_photos()
            return

    # ---- الملفات الجديدة ----
    write_file(_store, _KT_STORE)
    _install_photos()
    write_file(_PKG + "/ui/components/CharacterPickerSheet.kt", _KT_PICKER)
    write_file(_PKG + "/ui/components/VoiceCallScreen.kt", _KT_CALL)

    # ---- تهيئة التخزين عند إقلاع التطبيق ----
    _replace_once(
        _app,
        "        com.zevorix.assistant.data.PersonaStore.init(this)\n",
        "        com.zevorix.assistant.data.PersonaStore.init(this)\n"
        "        // Interactive characters for the voice conversation (built-in + the user's own).\n"
        "        com.zevorix.assistant.data.CharacterStore.init(this)\n",
    )

    # ---- حقن تعليمات الشخصية في system prompt (تتقدّم على «نمط المساعد» أثناء المحادثة فقط) ----
    _replace_once(
        _persona,
        "    fun promptBlock(lang: AppLanguage): String {\n"
        "        val persona = _selected.value\n",
        "    fun promptBlock(lang: AppLanguage): String {\n"
        "        // A character in the voice conversation takes the place of the assistant mode while the call is open.\n"
        "        val character = CharacterStore.promptBlock(lang)\n"
        "        return if (character.isNotEmpty()) character else personaBlock(lang)\n"
        "    }\n"
        "\n"
        "    private fun personaBlock(lang: AppLanguage): String {\n"
        "        val persona = _selected.value\n",
    )

    # ---- صوت الشخصية بدل الصوت المختار في الإعدادات (أثناء المحادثة فقط) ----
    _replace_once(
        _vs,
        "    fun voiceId(): String = _state.value.voiceId\n",
        "    fun voiceId(): String =\n"
        "        com.zevorix.assistant.data.CharacterStore.activeVoiceId() ?: _state.value.voiceId\n",
    )

    # ---- MainViewModel: بدء المحادثة بتحية الشخصية + تنظيف الشخصية عند الإنهاء ----
    _replace_once(
        _vm,
        "    /** Ends the full-screen voice conversation: stops listening, speaking and the hands-free loop. */\n"
        "    fun endVoiceCall() {\n"
        "        conversationActive = false\n",
        "    /** Starts a voice conversation with a character: it greets first, then the normal hands-free loop continues. */\n"
        "    fun startCharacterCall(greeting: String) {\n"
        "        awaitingName = false\n"
        "        conversationActive = true\n"
        "        silentStrikes = 0\n"
        "        restartJob?.cancel()\n"
        "        reply(greeting, _uiState.value.language, speak = true)\n"
        "    }\n"
        "\n"
        "    /** Ends the full-screen voice conversation: stops listening, speaking and the hands-free loop. */\n"
        "    fun endVoiceCall() {\n"
        "        com.zevorix.assistant.data.CharacterStore.stop()\n"
        "        conversationActive = false\n",
    )

    # ---- MainScreen ----
    _replace_once(
        _main,
        "import com.zevorix.assistant.ui.components.VoiceCallScreen\n",
        "import com.zevorix.assistant.ui.components.VoiceCallScreen\n"
        "import com.zevorix.assistant.ui.components.CharacterPickerSheet\n"
        "import com.zevorix.assistant.data.CharacterStore\n",
    )
    _replace_once(
        _main,
        "    var showVoiceCall by remember { mutableStateOf(false) }\n",
        "    var showVoiceCall by remember { mutableStateOf(false) }\n"
        "    var showCharacterPicker by remember { mutableStateOf(false) }\n"
        "    val activeCharacter by CharacterStore.active.collectAsStateWithLifecycle()\n",
    )
    # بعد منح إذن الميكروفون: تحية الشخصية (إن وُجدت) أو السلوك القديم؛ وعند الرفض تُلغى الشخصية
    _replace_once(
        _main,
        "            viewModel.setHandsFree(true)\n"
        "            showVoiceCall = true\n"
        "            viewModel.startHandsFree()\n"
        "        },\n"
        "        onDenied = { viewModel.onMicPermissionDenied() }\n",
        "            viewModel.setHandsFree(true)\n"
        "            showVoiceCall = true\n"
        "            val characterGreeting = CharacterStore.greeting(viewModel.uiState.value.language)\n"
        "            if (characterGreeting != null) {\n"
        "                viewModel.startCharacterCall(characterGreeting)\n"
        "            } else {\n"
        "                viewModel.startHandsFree()\n"
        "            }\n"
        "        },\n"
        "        onDenied = {\n"
        "            CharacterStore.stop()\n"
        "            viewModel.onMicPermissionDenied()\n"
        "        }\n",
    )
    # زر «محادثة مستمرة» يفتح قائمة الشخصيات أولاً
    _replace_once(
        _main,
        "                                focusManager.clearFocus()\n"
        "                                requestMicCall()\n",
        "                                focusManager.clearFocus()\n"
        "                                showCharacterPicker = true\n",
    )
    # القائمة + تمرير الشخصية لشاشة المحادثة + زر تغيير الشخصية
    _replace_once(
        _main,
        "        if (showVoiceCall) {\n"
        "            VoiceCallScreen(\n"
        "                language = state.language,\n"
        "                status = state.status,\n",
        "        if (showCharacterPicker) {\n"
        "            CharacterPickerSheet(\n"
        "                language = state.language,\n"
        "                onStart = { picked ->\n"
        "                    showCharacterPicker = false\n"
        "                    CharacterStore.start(picked)\n"
        "                    requestMicCall()\n"
        "                },\n"
        "                onDismiss = { showCharacterPicker = false }\n"
        "            )\n"
        "        }\n"
        "        if (showVoiceCall) {\n"
        "            VoiceCallScreen(\n"
        "                language = state.language,\n"
        "                status = state.status,\n"
        "                character = activeCharacter,\n"
        "                onSwitchCharacter = {\n"
        "                    showVoiceCall = false\n"
        "                    viewModel.endVoiceCall()\n"
        "                    showCharacterPicker = true\n"
        "                },\n",
    )

    print(">> CHARACTERS applied: 8 built-in interactive characters + custom ones, animated face, own voice and personality in the continuous conversation (VoiceCallScreen.kt also repaired).")


_apply_characters()
