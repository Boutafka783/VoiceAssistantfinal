# chat_bubble_patch.py — زر "🔘 زر عائم" في الدردشة الرئيسية. يُشغَّل بعد live_bubble_patch.py و phone_control_patch.py.
import glob
import re
import sys

MARK = "ZV-CHAT-BUBBLE V1"

found = [p for p in glob.glob("app/src/main/java/**/*.kt", recursive=True)
         if "selected = showLive," in open(p, encoding="utf-8").read()]
if len(found) != 1:
    sys.exit("%s: chat screen found %d times" % (MARK, len(found)))
path = found[0]
s = open(path, encoding="utf-8").read()
if MARK in s:
    print(">> %s already applied" % MARK)
    sys.exit(0)

# ---- الكتابة داخل الزر العائم ----
ENGINE = "app/src/main/java/com/zevorix/assistant/speech/LiveVoiceEngine.kt"
BUBBLE = "app/src/main/java/com/zevorix/assistant/service/ZvLiveBubble.kt"


def swap(text, old, new):
    if text.count(old) != 1:
        sys.exit("%s: anchor found %d times: %r" % (MARK, text.count(old), old.strip()[:60]))
    return text.replace(old, new)


engine = open(ENGINE, encoding="utf-8").read()
engine = swap(engine, "    fun isInstant(): Boolean = live != null\n", """    fun isInstant(): Boolean = live != null

    /** A typed message inside the instant conversation. False = it was not sent. */
    fun sendTyped(text: String): Boolean {
        val session = live ?: return false
        if (_state.value.status == LiveStatus.THINKING) return false // still connecting
        closeTurn()
        turnDone = false
        userChecked = true
        liveUser.setLength(0)
        liveUser.append(text)
        liveReply.setLength(0)
        lastActivity = android.os.SystemClock.elapsedRealtime()
        _state.update { it.copy(userText = text, partial = "", replyText = "") }
        session.sendText(text)
        return true
    }
""")

bubble = open(BUBBLE, encoding="utf-8").read()
bubble = swap(bubble, '        item(t("فتح التطبيق", "Open app")) { openApp() }\n',
              '        item(t("✍️ اكتب", "✍️ Type")) { showChat() }\n'
              '        item(t("فتح التطبيق", "Open app")) { openApp() }\n')
bubble = swap(bubble, "    fun hide() {\n", "    fun hide() {\n        hideChat()\n")
bubble = swap(bubble, "            screenItem.text = ", """            chatLog?.text = engine.state.value.let { s ->
                listOf(s.userText, s.replyText).filter { it.isNotBlank() }.joinToString("\\n\\n")
            }
            screenItem.text = """)
bubble = swap(bubble, "    private fun openApp() {\n", """    private var chat: View? = null
    private var chatLog: TextView? = null

    /** A small focusable window above the other apps: last message, reply and a text field. */
    private fun showChat() {
        if (chat != null) return
        val ui = android.view.ContextThemeWrapper(context, android.R.style.Theme_DeviceDefault)
        val log = TextView(ui).apply { textSize = 14f; setTextColor(Color.WHITE) }
        val scroll = android.widget.ScrollView(ui).apply { addView(log) }
        val input = android.widget.EditText(ui).apply {
            hint = t("اكتب رسالتك", "Type a message")
            setTextColor(Color.WHITE)
            setHintTextColor(Color.LTGRAY)
            maxLines = 3
        }
        val send = android.widget.Button(ui).apply { text = "➤" }
        val close = android.widget.Button(ui).apply { text = "✕" }
        val status = TextView(ui).apply { textSize = 12f; setTextColor(Color.YELLOW) }
        send.setOnClickListener {
            val msg = input.text.toString().trim().take(2000)
            if (msg.isNotEmpty()) {
                val agent = ZvControlService.chatSend
                if (ZvControlService.agentOn && agent != null) {
                    // Typed request -> phone agent. Close first so it reads the app underneath.
                    hideChat()
                    main.postDelayed({
                        if (!agent(msg, null)) Toast.makeText(context,
                            t("الوكيل مشغول، أعد المحاولة.", "The agent is busy, try again."), Toast.LENGTH_LONG).show()
                    }, 600L)
                } else if (!engine.isInstant() || engine.state.value.status == LiveStatus.THINKING) {
                    status.text = t("لا توجد محادثة فورية متصلة. للكتابة مع الوكيل فعّل «تحكم الوكيل بالهاتف» من إعدادات التطبيق.",
                        "No instant conversation. To type to the agent, turn on Agent phone control in the app settings.")
                } else if (ZvControlService.allowed) {
                    hideChat()
                    main.postDelayed({ engine.sendTyped(msg) }, 600L)
                } else if (engine.sendTyped(msg)) {
                    input.setText("")
                    status.text = t("✓ أُرسلت", "✓ Sent")
                } else {
                    status.text = t("لم تُرسل الرسالة.", "The message wasn't sent.")
                }
            }
        }
        close.setOnClickListener { hideChat() }
        val row = LinearLayout(ui).apply {
            addView(input, LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f))
            addView(send, LinearLayout.LayoutParams(dp(52), dp(48)))
            addView(close, LinearLayout.LayoutParams(dp(52), dp(48)))
        }
        val panel = LinearLayout(ui).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(10), dp(8), dp(10), dp(8))
            background = GradientDrawable().apply { setColor(Color.parseColor("#F21B1A3D")); cornerRadius = dp(16).toFloat() }
            addView(scroll, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(130)))
            addView(status)
            addView(row)
        }
        val lp = WindowManager.LayoutParams(
            context.resources.displayMetrics.widthPixels - dp(16), WindowManager.LayoutParams.WRAP_CONTENT,
            params.type, WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL, PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.CENTER_HORIZONTAL
            y = dp(40)
            softInputMode = WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE
        }
        try {
            wm.addView(panel, lp)
            chat = panel
            chatLog = log
        } catch (_: Exception) { }
    }

    private fun hideChat() {
        chat?.let { try { wm.removeView(it) } catch (_: Exception) { } }
        chat = null
        chatLog = null
    }

    private fun openApp() {
""")

STATE = "    var showLive by remember { mutableStateOf(false) }\n"
REQUEST = STATE + """    // ZV-CHAT-BUBBLE V1
    val bubbleContext = androidx.compose.ui.platform.LocalContext.current
    val requestMicBubble = rememberAudioPermissionRequest(
        onGranted = {
            showVoiceCall = false
            showLive = false
            viewModel.setHandsFree(false)
            viewModel.endVoiceCall()
            if (!android.provider.Settings.canDrawOverlays(bubbleContext)) {
                bubbleContext.startActivity(android.content.Intent(
                    android.provider.Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                    android.net.Uri.parse("package:" + bubbleContext.packageName)
                ).addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK))
            } else if (com.zevorix.assistant.service.LiveBackground.start(bubbleContext)) {
                var c: android.content.Context? = bubbleContext
                while (c is android.content.ContextWrapper && c !is android.app.Activity) c = c.baseContext
                (c as? android.app.Activity)?.moveTaskToBack(true)
            }
        },
        onDenied = { viewModel.onMicPermissionDenied() }
    )
"""
if s.count(STATE) != 1:
    sys.exit("%s: state anchor not found" % MARK)
s = s.replace(STATE, REQUEST)

chip = re.compile(r"^([ \t]*)FilterChip\(\n(?=[ \t]*selected = showLive,)", re.M)
if len(chip.findall(s)) != 1:
    sys.exit("%s: chip anchor not found" % MARK)


def add(m):
    i = m.group(1)
    return (i + "FilterChip(\n"
            + i + "    selected = false,\n"
            + i + "    onClick = {\n"
            + i + "        keyboard?.hide()\n"
            + i + "        focusManager.clearFocus()\n"
            + i + "        requestMicBubble()\n"
            + i + "    },\n"
            + i + '    label = { Text(state.language.tr("🔘 زر عائم", "🔘 Floating")) }\n'
            + i + ")\n" + m.group(0))


s = chip.sub(add, s)
open(path, "w", encoding="utf-8").write(s)
open(ENGINE, "w", encoding="utf-8").write(engine)
open(BUBBLE, "w", encoding="utf-8").write(bubble)
print(">> %s applied to %s" % (MARK, path))

# ---- زر "💬" للدردشة الكتابية: يرى الشاشة وينفّذ عبر الوكيل ----
BASE = "app/src/main/java/com/zevorix/assistant/"
CONTROL = BASE + "service/ZvControlService.kt"
VM = BASE + "viewmodel/MainViewModel.kt"
RES = "app/src/main/res/"

control = open(CONTROL, encoding="utf-8").read()
control = swap(control, "        var stopRequested = false\n", """        var stopRequested = false
        /** Set by the chat screen: sends a message (with an optional screenshot); false = busy. */
        var chatSend: ((String, ByteArray?) -> Boolean)? = null
        var chatReply: (() -> String)? = null
""")
control = swap(control, "    fun showStop() {\n", """    private var chatDot: View? = null
    private var chatPanel: View? = null
    private var chatLog: TextView? = null

    private val chatTick: Runnable = object : Runnable {
        override fun run() {
            if (!agentOn) { hideChat(); return }
            chatLog?.text = chatReply?.invoke().orEmpty()
            main.postDelayed(this, 500L)
        }
    }

    private fun window(width: Int, flags: Int, g: Int) = WindowManager.LayoutParams(
        width, WindowManager.LayoutParams.WRAP_CONTENT,
        WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY, flags, PixelFormat.TRANSLUCENT
    ).apply { gravity = g }

    private fun add(v: View, p: WindowManager.LayoutParams) =
        try { getSystemService(WindowManager::class.java).addView(v, p); true } catch (_: Exception) { false }

    private fun remove(v: View?) {
        if (v != null) try { getSystemService(WindowManager::class.java).removeView(v) } catch (_: Exception) { }
    }

    fun showChatDot() {
        if (chatDot != null) return
        val b = Button(this).apply { text = "💬"; textSize = 20f; setOnClickListener { openPanel() } }
        val p = window(WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
            Gravity.END or Gravity.CENTER_VERTICAL)
        if (add(b, p)) { chatDot = b; main.post(chatTick) }
    }

    fun hideChat() {
        main.removeCallbacks(chatTick)
        closePanel()
        remove(chatDot)
        chatDot = null
    }

    private fun closePanel() {
        remove(chatPanel)
        chatPanel = null
        chatLog = null
    }

    private fun openPanel() {
        if (chatPanel != null) return closePanel()
        val log = TextView(this).apply { textSize = 14f; setTextColor(Color.WHITE); text = chatReply?.invoke().orEmpty() }
        val input = android.widget.EditText(this).apply {
            hint = t("اكتب طلبك", "Type your request")
            setTextColor(Color.WHITE)
            setHintTextColor(Color.LTGRAY)
            maxLines = 3
        }
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(24, 24, 24, 24)
            setBackgroundColor(Color.parseColor("#F21B1A3D"))
            addView(android.widget.ScrollView(context).apply { addView(log) },
                LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                    (150 * resources.displayMetrics.density).toInt()))
            addView(input)
        }
        fun button(label: String, onTap: () -> Unit) =
            box.addView(Button(this).apply { text = label; setOnClickListener { onTap() } })
        button(t("▶ نفّذ", "▶ Do it")) { submit(input.text.toString().trim(), false) }
        if (android.os.Build.VERSION.SDK_INT >= 30) {
            button(t("👁 اسأل عن صورة الشاشة", "👁 Ask about a screenshot")) { submit(input.text.toString().trim(), true) }
        }
        button(t("✕ إغلاق", "✕ Close")) { closePanel() }
        val p = window(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
            Gravity.TOP)
        if (add(box, p)) { chatPanel = box; chatLog = log }
    }

    private fun toast(text: String) =
        android.widget.Toast.makeText(this, text, android.widget.Toast.LENGTH_LONG).show()

    private fun deliver(text: String, shot: ByteArray?) {
        if (chatSend?.invoke(text, shot) != true) toast(t("المساعد مشغول أو التطبيق أُغلق.", "Busy, or the app was closed."))
    }

    /** The panel closes first, so the app underneath is the active window when the agent reads it. */
    private fun submit(text: String, withShot: Boolean) {
        if (text.isEmpty()) return
        closePanel()
        chatDot?.visibility = View.INVISIBLE
        main.postDelayed({
            if (withShot && android.os.Build.VERSION.SDK_INT >= 30) capture(text)
            else { chatDot?.visibility = View.VISIBLE; deliver(text, null) }
        }, 500L)
    }

    @androidx.annotation.RequiresApi(30)
    private fun capture(text: String) {
        fun fail() { chatDot?.visibility = View.VISIBLE; toast(t("تعذر تصوير الشاشة.", "Couldn't capture the screen.")) }
        val pkg = rootInActiveWindow?.packageName?.toString()
        if (pkg == null || isBlocked(pkg)) return fail()
        takeScreenshot(android.view.Display.DEFAULT_DISPLAY, mainExecutor, object : TakeScreenshotCallback {
            override fun onSuccess(result: ScreenshotResult) {
                val bitmap = android.graphics.Bitmap.wrapHardwareBuffer(result.hardwareBuffer, result.colorSpace)
                    ?.copy(android.graphics.Bitmap.Config.ARGB_8888, false)
                result.hardwareBuffer.close()
                if (bitmap == null) return fail()
                val out = java.io.ByteArrayOutputStream()
                bitmap.compress(android.graphics.Bitmap.CompressFormat.JPEG, 70, out)
                chatDot?.visibility = View.VISIBLE
                deliver(text, out.toByteArray())
            }

            override fun onFailure(errorCode: Int) = fail()
        })
    }

    fun showStop() {
""")
control = swap(control, "        dismiss()\n        hideStop()\n", "        dismiss()\n        hideStop()\n        hideChat()\n")

vm = open(VM, encoding="utf-8").read()
vm = swap(vm, "            com.zevorix.assistant.service.ZvControlService.agentOn = true\n", """            com.zevorix.assistant.service.ZvControlService.agentOn = true
            com.zevorix.assistant.service.ZvControlService.chatSend = { text, shot ->
                if (_uiState.value.status == AssistantStatus.PROCESSING) false else {
                    sendTyped(text, shot?.let {
                        com.zevorix.assistant.data.AttachmentData("screen.jpg", "image/jpeg", it)
                    })
                    true
                }
            }
            com.zevorix.assistant.service.ZvControlService.chatReply = {
                _uiState.value.messages.lastOrNull { !it.isUser }?.text.orEmpty()
            }
            com.zevorix.assistant.service.ZvControlService.instance?.showChatDot()
""")

config = open(RES + "xml/zv_control_config.xml", encoding="utf-8").read()
config = swap(config, 'android:canRetrieveWindowContent="true"\n',
              'android:canRetrieveWindowContent="true"\n    android:canTakeScreenshot="true"\n')
open(CONTROL, "w", encoding="utf-8").write(control)
open(VM, "w", encoding="utf-8").write(vm)
open(RES + "xml/zv_control_config.xml", "w", encoding="utf-8").write(config)
for folder, extra in (("values", " It can also send a screenshot when you ask from the chat bubble."),
                      ("values-ar", " ويمكنه إرسال صورة للشاشة عندما تطلب ذلك من زر الدردشة العائم.")):
    p = RES + folder + "/zv_control_strings.xml"
    x = open(p, encoding="utf-8").read()
    open(p, "w", encoding="utf-8").write(swap(x, "</string>", extra + "</string>"))
print(">> %s text-chat bubble applied" % MARK)

# ---- الاستماع: بلا مانع ضجيج ثانٍ فوق معالجة VOICE_COMMUNICATION ----
SESSION = BASE + "speech/GeminiLiveSession.kt"
session = open(SESSION, encoding="utf-8").read()
session = swap(session, """            if (NoiseSuppressor.isAvailable()) {
                noise = NoiseSuppressor.create(record.audioSessionId)?.also { it.enabled = true }
            }
""", "")
open(SESSION, "w", encoding="utf-8").write(session)
print(">> %s microphone fix applied" % MARK)

# ---- "▶ نفّذ" يذهب إلى الوكيل مباشرة، وتظهر النتيجة فوق أي تطبيق ----
vm = open(VM, encoding="utf-8").read()
vm = swap(vm, """                if (_uiState.value.status == AssistantStatus.PROCESSING) false else {
                    sendTyped(""", """                if (_uiState.value.status == AssistantStatus.PROCESSING) false
                else if (shot == null) { runBubbleTask(text); true }
                else {
                    sendTyped(""")
vm = swap(vm, "    fun toggleAgentPhone() {\n", """    /** A task typed in the floating chat: the whole sentence goes to the agent, not to the quick command parser. */
    private fun runBubbleTask(text: String) {
        val lang = AppLanguage.detect(text)
        _uiState.update { it.copy(status = AssistantStatus.PROCESSING, partialText = "") }
        viewModelScope.launch {
            try {
                repository.addUserMessage(text)
                runAgent(text, lang, false)
                val answer = _uiState.value.messages.lastOrNull { !it.isUser }?.text.orEmpty()
                if (answer.isNotBlank()) android.widget.Toast.makeText(
                    getApplication<Application>(), answer.take(200), android.widget.Toast.LENGTH_LONG).show()
            } finally {
                _uiState.update { if (it.status == AssistantStatus.PROCESSING) it.copy(status = AssistantStatus.IDLE) else it }
            }
        }
    }

    fun toggleAgentPhone() {
""")
open(VM, "w", encoding="utf-8").write(vm)
print(">> %s bubble tasks go to the agent" % MARK)
