#!/usr/bin/env python3
"""ZV-VOICE-AGENTS V1: a microphone beside every agent's text box; chat agents also read
the reply aloud when the question was spoken. Speech is turned into text in the box, and the
user presses send. Runs after browser_builder_patch.py. Safe to run again."""
import re
import sys
from pathlib import Path

PKG = Path("app/src/main/java/com/zevorix/assistant")
MANIFEST = Path("app/src/main/AndroidManifest.xml")
MARK = "ZV-VOICE-AGENTS V1"


def die(m):
    sys.exit("voice_agents_patch: " + m)


HELPER = r'''package com.zevorix.assistant

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.speech.RecognizerIntent
import android.speech.tts.TextToSpeech
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.widget.Toast
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import org.json.JSONObject
import java.util.Locale

/** ZV-VOICE-AGENTS V1: the phone's own speech dialog, so the app needs no extra permission. */
object ZvVoice {
    internal var onHeard: ((String) -> Unit)? = null
    private var tts: TextToSpeech? = null
    private var ready = false
    private val pending = mutableListOf<String>()
    private val watched = java.util.Collections.newSetFromMap(java.util.WeakHashMap<LifecycleOwner, Boolean>())

    fun listen(context: Context, lang: String = "", result: (String) -> Unit) {
        stop()
        onHeard = result
        context.startActivity(Intent(context, ZvVoiceActivity::class.java).putExtra("lang", lang)
            .apply { if (context !is Activity) addFlags(Intent.FLAG_ACTIVITY_NEW_TASK) })
    }

    /** Reads a reply aloud and stops when the screen is left. */
    fun say(context: Context, text: String) {
        val clean = text.replace(Regex("```[\\s\\S]*?```"), " ").replace(Regex("https?://\\S+|[*#`_]"), " ")
            .trim().take(1200)
        if (clean.isEmpty()) return
        val owner = context as? LifecycleOwner
        if (owner != null && watched.add(owner)) owner.lifecycle.addObserver(object : DefaultLifecycleObserver {
            override fun onStop(owner: LifecycleOwner) { stop() }
        })
        // The engine starts slowly the first time: keep the lines until it is ready.
        if (ready) speak(clean) else pending.add(clean)
        if (tts == null) tts = TextToSpeech(context.applicationContext) { status ->
            if (status == TextToSpeech.SUCCESS) {
                ready = true
                pending.forEach { speak(it) }
            } else tts = null
            pending.clear()
        }
    }

    private fun speak(text: String) {
        tts?.language = if (text.any { it in '\u0600'..'\u06FF' }) Locale("ar") else Locale.ENGLISH
        tts?.speak(text, TextToSpeech.QUEUE_ADD, null, "zv-agent")
    }

    fun stop() {
        pending.clear()
        tts?.stop()
    }

    private class Web(private val activity: Activity, private val web: WebView) {
        @JavascriptInterface
        fun listen(lang: String) = activity.runOnUiThread {
            ZvVoice.listen(activity, lang) { text ->
                web.evaluateJavascript("window.__zvHeard&&window.__zvHeard(" + JSONObject.quote(text) + ")", null)
            }
        }

        @JavascriptInterface
        fun say(text: String) = activity.runOnUiThread { ZvVoice.say(activity, text) }
    }

    /** For the app's own lab pages only, never for web sites. Call before the page is loaded. */
    fun attach(activity: Activity, web: WebView) {
        web.addJavascriptInterface(Web(activity, web), "ZvVoice")
        // Repeated because pages reload and build their chat boxes late; the script runs once per page.
        web.postDelayed(object : Runnable {
            override fun run() {
                if (activity.isDestroyed) return
                web.evaluateJavascript(SCRIPT, null)
                web.postDelayed(this, 1500)
            }
        }, 500)
    }

    private const val SCRIPT = """(function(){
      var Q='#zvChatInput,#zvAgentGoal,#aiText,#ai-input,#prompt,#q,#aiq,#wQuestion,#wCommand';
      if(!window.__zvVoice){
        window.__zvVoice={waiting:null};
        window.__zvHeard=function(t){
          var f=window.__zvVoice.waiting; window.__zvVoice.waiting=null;
          if(!f||!t)return;
          f.value=(f.value.trim()?f.value.trim()+' ':'')+t;
          f.dataset.zvSpoken='1';
          f.dispatchEvent(new Event('input',{bubbles:true}));
        };
      }
      document.querySelectorAll(Q).forEach(function(f){
        if(f.dataset.zvMic)return;
        f.dataset.zvMic='1';
        var b=document.createElement('button');
        b.type='button'; b.textContent='🎤'; b.setAttribute('aria-label','voice');
        b.style.cssText='flex:0 0 44px;width:44px;height:44px;margin:0 4px;padding:0;border-radius:10px;border:1px solid #6366f1;background:#312e81;color:#fff;font-size:20px;vertical-align:middle';
        b.onclick=function(e){e.preventDefault();e.stopPropagation();window.__zvVoice.waiting=f;ZvVoice.listen(document.documentElement.lang||'ar');};
        f.insertAdjacentElement('afterend',b);
        var send=b.nextElementSibling;
        if(f.id!=='zvChatInput'||!send)return;
        send.addEventListener('click',function(){
          if(!f.dataset.zvSpoken||!f.value.trim()||send.disabled)return;
          delete f.dataset.zvSpoken;
          var log=f.parentNode.previousElementSibling;
          var timer=setInterval(function(){
            if(send.disabled)return;
            clearInterval(timer);
            var last=log&&log.lastElementChild;
            if(last&&last.firstChild)ZvVoice.say(last.firstChild.textContent);
          },700);
        },true);
      });
    })();"""
}

/** Shows the system speech dialog over the current screen and closes itself. */
class ZvVoiceActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (savedInstanceState != null) return
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
        this.intent.getStringExtra("lang")?.takeIf { it.isNotBlank() }
            ?.let { intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, it) }
        try {
            startActivityForResult(intent, 1)
        } catch (e: android.content.ActivityNotFoundException) {
            Toast.makeText(this, "لا توجد خدمة تعرّف على الصوت في هذا الهاتف", Toast.LENGTH_LONG).show()
            finish()
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val text = data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull()
        if (resultCode == RESULT_OK && !text.isNullOrBlank()) ZvVoice.onHeard?.invoke(text)
        ZvVoice.onHeard = null
        finish()
    }
}

fun zvAppend(old: String, said: String) = if (old.isBlank()) said else old.trimEnd() + " " + said

@Composable
fun ZvMicButton(lang: String = "", onText: (String) -> Unit) {
    val context = LocalContext.current
    IconButton(onClick = { ZvVoice.listen(context, lang, onText) }) { Text("🎤") }
}
'''

files = {}


def load(path):
    if path not in files:
        files[path] = path.read_text(encoding="utf-8")
    return files[path]


def swap(path, old, new):
    s = load(path)
    if s.count(old) != 1:
        die("%s: anchor %r found %d times, expected 1" % (path.name, old.strip()[:60], s.count(old)))
    files[path] = s.replace(old, new)


def after_value(rel, line, button):
    """Adds trailingIcon after the unique 'value = X,' line of a text field."""
    path = PKG / rel
    s = load(path)
    found = re.findall(r"^([ \t]*)%s\n" % re.escape(line), s, re.M)
    if len(found) != 1:
        die("%s: %r found %d times, expected 1" % (rel, line, len(found)))
    pad = found[0]
    swap(path, pad + line + "\n", pad + line + "\n" + pad + "trailingIcon = { " + button + " },\n")


def imports(rel, *names):
    path = PKG / rel
    add = "".join("import com.zevorix.assistant.%s\n" % n for n in names)
    files[path] = re.sub(r"^(package [\w.]+\n)", lambda m: m.group(1) + "\n" + add, load(path), count=1, flags=re.M)


if (PKG / "ZvVoice.kt").exists():
    print("voice_agents_patch: already applied")
    sys.exit(0)

# 1) Compose screens
FIELDS = [
    ("ui/components/LargeFileAgent.kt", "value = state.draft,",
     "ZvMicButton { state.draft = zvAppend(state.draft, it); state.spoken = true }"),
    ("CodeStudioActivity.kt", "value = aiPrompt,", "ZvMicButton { aiPrompt = zvAppend(aiPrompt, it) }"),
    ("ui/screens/VideoStudioScreen.kt", "value = aiPrompt,", "ZvMicButton { aiPrompt = zvAppend(aiPrompt, it) }"),
    ("ui/components/ChatInputBar.kt", "value = videoPrompt,", "ZvMicButton { videoPrompt = zvAppend(videoPrompt, it) }"),
]
for rel, line, button in FIELDS:
    after_value(rel, line, button)
    if rel.startswith("ui/") or rel.startswith("localmodels/"):
        imports(rel, "ZvMicButton", "zvAppend")

local = PKG / "localmodels/LocalModelsActivity.kt"
swap(local, 'label = { Text(tr("اكتب سؤالك", "Type your question")) })',
     'label = { Text(tr("اكتب سؤالك", "Type your question")) }, trailingIcon = { ZvMicButton { prompt = zvAppend(prompt, it) } })')
imports("localmodels/LocalModelsActivity.kt", "ZvMicButton", "zvAppend")

swap(PKG / "GitHubBuildActivity.kt", "OutlinedTextField(task, { task = it.take(8000) }, ",
     "OutlinedTextField(task, { task = it.take(8000) }, trailingIcon = { ZvMicButton { task = zvAppend(task, it).take(8000) } }, ")

# file agent: read the reply to a spoken question
lfa = PKG / "ui/components/LargeFileAgent.kt"
swap(lfa, "    var draft by mutableStateOf(\"\")\n",
     "    var draft by mutableStateOf(\"\")\n    var spoken = false\n")
swap(lfa, "            LaunchedEffect(state.messages.size, proposal) {\n",
     "            val voiceContext = androidx.compose.ui.platform.LocalContext.current\n"
     "            LaunchedEffect(state.messages.size, state.busy) {\n"
     "                val reply = state.messages.lastOrNull()\n"
     "                if (state.spoken && !state.busy && reply != null && !reply.fromUser) {\n"
     "                    state.spoken = false\n"
     "                    com.zevorix.assistant.ZvVoice.say(voiceContext, reply.text)\n"
     "                }\n"
     "            }\n"
     "            LaunchedEffect(state.messages.size, proposal) {\n")

# 2) Browser agent (native views)
browser = PKG / "BrowserActivity.kt"
swap(browser, "        row.addView(agentSend, LinearLayout.LayoutParams(dp(64), dp(48)))\n",
     "        val mic = label(\"🎤\", 20f).apply {\n"
     "            contentDescription = t(\"تحدث إلى الوكيل\", \"Talk to the agent\")\n"
     "            setOnClickListener {\n"
     "                ZvVoice.listen(this@BrowserActivity, t(\"ar\", \"en\")) { said ->\n"
     "                    agentInput.setText(zvAppend(agentInput.text.toString(), said))\n"
     "                    agentInput.setSelection(agentInput.text.length)\n"
     "                    voicePending = true\n"
     "                }\n"
     "            }\n"
     "        }\n"
     "        row.addView(mic, LinearLayout.LayoutParams(dp(48), dp(48)))\n"
     "        row.addView(agentSend, LinearLayout.LayoutParams(dp(64), dp(48)))\n")
swap(browser, "    private fun agentSay(line: String) {\n",
     "    /* ZV-VOICE-AGENTS V1 */\n"
     "    private var voicePending = false\n"
     "    private var voiceReply = false\n\n"
     "    private fun agentSay(line: String) {\n"
     "        if (voiceReply && !line.startsWith(\"⏳\") && !line.startsWith(\"👤\")) ZvVoice.say(this, line)\n")
swap(browser, "        agentBusy = true\n        agentSend.text = t(\"إيقاف\", \"Stop\")\n",
     "        voiceReply = voicePending\n        voicePending = false\n"
     "        agentBusy = true\n        agentSend.text = t(\"إيقاف\", \"Stop\")\n")

# 3) Lab pages (WebView)
for name in ("CircuitSimulator", "FlightSim", "MechSimulator", "Architecture", "RobotStudio"):
    path = PKG / (name + "Activity.kt")
    s = load(path)
    found = re.findall(r'^([ \t]*)(\w+)(\.addJavascriptInterface\(.*"Android"\))$', s, re.M)
    if len(found) != 1:
        die("%sActivity: lab bridge found %d times, expected 1" % (name, len(found)))
    pad, view, rest = found[0]
    line = pad + view + rest
    swap(path, line, "%scom.zevorix.assistant.ZvVoice.attach(this@%sActivity, %s)\n%s" % (pad, name, view, line))

manifest = load(MANIFEST)
if ".ZvVoiceActivity" not in manifest:
    swap(MANIFEST, "</application>",
         '    <activity\n        android:name=".ZvVoiceActivity"\n        android:exported="false"\n'
         '        android:theme="@android:style/Theme.Translucent.NoTitleBar" />\n    </application>')

# Written only after every anchor matched.
for path, text in files.items():
    path.write_text(text, encoding="utf-8", newline="\n")
(PKG / "ZvVoice.kt").write_text(HELPER, encoding="utf-8", newline="\n")
print("voice_agents_patch: " + MARK + " applied")
