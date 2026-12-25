#!/usr/bin/env python3
"""HOME BUTTON V1: زر عائم "⌂ Zevorix" في المتصفح والورشات وكل الشاشات الداخلية.
يُشغَّل بعد agent_context_patch.py. آمن لإعادة التشغيل."""
import sys

PKG = "app/src/main/java/com/zevorix/assistant"
APP = PKG + "/VoiceAssistantApp.kt"
CALL = "ZevorixHomeButton.install(this)"

KOTLIN = r'''package com.zevorix.assistant

import android.annotation.SuppressLint
import android.app.Activity
import android.app.Application
import android.content.Intent
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import android.view.ViewGroup
import android.widget.FrameLayout
import android.widget.TextView
import kotlin.math.abs

/** ZV-HOME V1: floating, draggable button that returns to the main Zevorix screen. */
object ZevorixHomeButton {
    private const val TAG = "zv_home_button"

    /** Screens without the button: the main one, invisible helpers and the security alert. */
    private val SKIP = setOf(
        "MainActivity", "ScreenshotActivity", "ScreenRecordActivity",
        "ShareReceiverActivity", "SecurityAlertActivity"
    )

    fun install(app: Application) {
        app.registerActivityLifecycleCallbacks(object : Application.ActivityLifecycleCallbacks {
            override fun onActivityResumed(activity: Activity) = attach(activity)
            override fun onActivityCreated(activity: Activity, savedInstanceState: Bundle?) {}
            override fun onActivityStarted(activity: Activity) {}
            override fun onActivityPaused(activity: Activity) {}
            override fun onActivityStopped(activity: Activity) {}
            override fun onActivitySaveInstanceState(activity: Activity, outState: Bundle) {}
            override fun onActivityDestroyed(activity: Activity) {}
        })
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun attach(activity: Activity) {
        // Only our own screens (not Google sign-in, billing, etc.).
        if (!activity.javaClass.name.startsWith("com.zevorix.")) return
        if (activity.javaClass.simpleName in SKIP) return
        val root = activity.window.decorView as? ViewGroup ?: return
        if (root.findViewWithTag<View>(TAG) != null) return

        val density = activity.resources.displayMetrics.density
        fun dp(v: Int) = (v * density).toInt()

        val button = TextView(activity).apply {
            tag = TAG
            text = "⌂ Zevorix"
            textSize = 13f
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            setPadding(dp(12), 0, dp(12), 0)
            background = GradientDrawable().apply {
                setColor(0xE61B2333.toInt())
                cornerRadius = dp(20).toFloat()
                setStroke(dp(1), 0xFF4DA3FF.toInt())
            }
            elevation = dp(8).toFloat()
            contentDescription = "العودة إلى Zevorix"
            setOnClickListener {
                // REORDER_TO_FRONT keeps the open lab alive: the system back key returns to it.
                activity.startActivity(
                    Intent(activity, MainActivity::class.java)
                        .addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT or Intent.FLAG_ACTIVITY_SINGLE_TOP)
                )
            }
        }

        // Draggable, so it never permanently covers a tool inside a lab.
        val slop = ViewConfiguration.get(activity).scaledTouchSlop
        var downX = 0f
        var downY = 0f
        var startX = 0f
        var startY = 0f
        var dragging = false
        button.setOnTouchListener { v, e ->
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    downX = e.rawX; downY = e.rawY
                    startX = v.translationX; startY = v.translationY
                    dragging = false
                }
                MotionEvent.ACTION_MOVE -> {
                    val dx = e.rawX - downX
                    val dy = e.rawY - downY
                    if (!dragging && (abs(dx) > slop || abs(dy) > slop)) dragging = true
                    if (dragging) {
                        v.translationX = (startX + dx).coerceIn(-v.left.toFloat(), (root.width - v.right).toFloat())
                        v.translationY = (startY + dy).coerceIn(-v.top.toFloat(), (root.height - v.bottom).toFloat())
                    }
                }
                MotionEvent.ACTION_UP -> if (!dragging) v.performClick()
            }
            true
        }

        root.addView(
            button,
            FrameLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(40), Gravity.BOTTOM or Gravity.LEFT)
                .apply { setMargins(dp(8), 0, 0, dp(140)) }
        )
    }
}
'''

with open(APP, encoding="utf-8") as f:
    s = f.read()
if CALL not in s:
    if s.count("super.onCreate()\n") != 1:
        sys.exit("home_button_patch: anchor not found once in VoiceAssistantApp.kt")
    s = s.replace("super.onCreate()\n", "super.onCreate()\n        // ZV-HOME V1\n        " + CALL + "\n")
    with open(APP, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
with open(PKG + "/ZevorixHomeButton.kt", "w", encoding="utf-8", newline="\n") as f:
    f.write(KOTLIN)
print(">> HOME BUTTON V1 applied")
