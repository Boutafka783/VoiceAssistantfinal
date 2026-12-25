#!/usr/bin/env python3
"""ZV-APKINSTALL V1: after an app is built, offer to install and open it (with the user's approval),
and let the browser agent open the Downloads screen. Runs after `setup.py --play-final`.

The install permission is added only when ENABLE_APK_INSTALL=true, because Google Play restricts it.
Without it the same code opens Downloads and the user taps the file."""
import os
import sys
from pathlib import Path

PKG = Path("app/src/main/java/com/zevorix/assistant")
MANIFEST = Path("app/src/main/AndroidManifest.xml")
PERM = '<uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />'


def die(m):
    sys.exit("apk_install_patch: " + m)


HELPER = r'''package com.zevorix.assistant

import android.app.Activity
import android.app.AlertDialog
import android.app.DownloadManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageInstaller
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.widget.Toast
import androidx.core.content.ContextCompat
import java.io.File
import kotlin.concurrent.thread

/** ZV-APKINSTALL V1: the last app the agent saved, and how to install it. */
object ZvApk {
    private const val PERMISSION = "android.permission.REQUEST_INSTALL_PACKAGES"
    private fun prefs(context: Context) = context.getSharedPreferences("zv_apk", Context.MODE_PRIVATE)

    fun remember(context: Context, uri: Uri) = prefs(context).edit().putString("last", uri.toString()).apply()
    fun last(context: Context): Uri? = prefs(context).getString("last", null)?.let { Uri.parse(it) }

    /** False in the Google Play build, which does not declare the permission. */
    fun canInstall(context: Context): Boolean =
        context.packageManager.getPackageInfo(context.packageName, PackageManager.GET_PERMISSIONS)
            .requestedPermissions?.contains(PERMISSION) == true

    fun openDownloads(context: Context): Boolean = runCatching {
        context.startActivity(Intent(DownloadManager.ACTION_VIEW_DOWNLOADS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }.isSuccess

    /** Starts the install screen for the last saved app. Nothing is installed without approval there. */
    fun offer(context: Context): String {
        if (last(context) == null) return "there is no built app yet"
        if (!canInstall(context)) {
            openDownloads(context)
            return "this version cannot install apps: Downloads is open, the user taps the APK"
        }
        context.startActivity(Intent(context, ZvInstallActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        return "the install screen is open; the user approves there and the app opens"
    }
}

/** Asks, installs through the system installer (which asks again), then opens the app. */
class ZvInstallActivity : Activity() {
    private val action get() = "$packageName.ZV_INSTALL"
    private var receiver: BroadcastReceiver? = null
    private var target = ""
    private val copy get() = File(cacheDir, "zv-install.apk")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val uri = ZvApk.last(this) ?: return done("لا يوجد تطبيق جاهز")
        thread {
            val ok = runCatching {
                contentResolver.openInputStream(uri)!!.use { input -> copy.outputStream().use { input.copyTo(it) } }
            }.isSuccess
            runOnUiThread {
                if (isFinishing || isDestroyed) return@runOnUiThread
                if (ok) ask() else done("الملف لم يعد موجوداً في التنزيلات")
            }
        }
    }

    private fun ask() {
        val info = packageManager.getPackageArchiveInfo(copy.path, PackageManager.GET_PERMISSIONS)
            ?: return done("ملف APK غير صالح")
        target = info.packageName
        if (target == packageName) return done("لا يمكن استبدال Zevorix بهذه الطريقة")
        info.applicationInfo?.sourceDir = copy.path
        info.applicationInfo?.publicSourceDir = copy.path
        val name = info.applicationInfo?.loadLabel(packageManager) ?: target
        val permissions = info.requestedPermissions?.joinToString("\n") { "• " + it.substringAfterLast('.') }
        AlertDialog.Builder(this, android.R.style.Theme_DeviceDefault_Dialog_Alert)
            .setTitle("تثبيت «$name» وفتحه؟")
            .setMessage("$target\n\nالصلاحيات المطلوبة:\n" + (permissions ?: "لا شيء"))
            .setPositiveButton("موافق") { _, _ -> allowThenInstall() }
            .setNegativeButton("إلغاء") { _, _ -> finish() }
            .setOnCancelListener { finish() }
            .show()
    }

    /** The first time, Android asks the user to allow Zevorix as an install source. */
    private fun allowThenInstall() {
        if (packageManager.canRequestPackageInstalls()) return install()
        Toast.makeText(this, "فعّل «السماح من هذا المصدر» ثم ارجع", Toast.LENGTH_LONG).show()
        startActivityForResult(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName")), 1)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != 1) return
        if (packageManager.canRequestPackageInstalls()) install() else done("لم يُسمح بالتثبيت")
    }

    private fun install() {
        val listener = object : BroadcastReceiver() {
            override fun onReceive(context: Context, intent: Intent) = onStatus(intent)
        }
        ContextCompat.registerReceiver(this, listener, IntentFilter(action), ContextCompat.RECEIVER_NOT_EXPORTED)
        receiver = listener
        thread {
            val error = runCatching {
                val installer = packageManager.packageInstaller
                val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
                params.setAppPackageName(target)
                val id = installer.createSession(params)
                installer.openSession(id).use { session ->
                    session.openWrite("app.apk", 0, copy.length()).use { out ->
                        copy.inputStream().use { it.copyTo(out) }
                        session.fsync(out)
                    }
                    // Mutable, because the system adds the status; explicit to this app.
                    val flags = PendingIntent.FLAG_UPDATE_CURRENT or
                        (if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0)
                    session.commit(PendingIntent.getBroadcast(this, id, Intent(action).setPackage(packageName), flags).intentSender)
                }
            }.exceptionOrNull()
            if (error != null) runOnUiThread { done("تعذر التثبيت: " + error.message) }
        }
    }

    @Suppress("DEPRECATION")
    private fun onStatus(intent: Intent) {
        when (intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)) {
            PackageInstaller.STATUS_PENDING_USER_ACTION ->
                intent.getParcelableExtra<Intent>(Intent.EXTRA_INTENT)?.let { startActivity(it) }
            PackageInstaller.STATUS_SUCCESS -> {
                packageManager.getLaunchIntentForPackage(target)?.let { startActivity(it) }
                done("✅ ثُبّت التطبيق")
            }
            PackageInstaller.STATUS_FAILURE_ABORTED -> done("أُلغي التثبيت")
            PackageInstaller.STATUS_FAILURE_CONFLICT, PackageInstaller.STATUS_FAILURE_INCOMPATIBLE -> {
                // A rebuilt debug app has a new signature: the old copy has to go first.
                runCatching { startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$target"))) }
                done("احذف النسخة القديمة ثم اطلب التثبيت من جديد")
            }
            else -> done("تعذر التثبيت: " + intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE))
        }
    }

    private fun done(message: String) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show()
        finish()
    }

    override fun onDestroy() {
        receiver?.let { unregisterReceiver(it) }
        super.onDestroy()
    }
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


if not (PKG / "ZvApk.kt").exists():
    gh = PKG / "GitHubBuildActivity.kt"
    swap(gh, "                    return target.absolutePath\n",
         "                    ZvApk.remember(context, android.net.Uri.fromFile(target))\n"
         "                    return target.absolutePath\n")
    swap(gh, '                return "Download/$file"\n',
         '                ZvApk.remember(context, uri)\n                return "Download/$file"\n')
    swap(gh, "if (test && apk.isNotEmpty()) checkTest(t.repo, result.runId)\n",
         "if (test && apk.isNotEmpty()) checkTest(t.repo, result.runId)\n"
         "                            // A failed test is shown first; the install button stays.\n"
         "                            if (apk.isNotEmpty() && failure.isEmpty()) ZvApk.offer(this@GitHubBuildActivity)\n")
    swap(gh, "            if (apk.isNotEmpty()) Button(\n",
         '            if (apk.isNotEmpty()) Button(onClick = { ZvApk.offer(this@GitHubBuildActivity) },\n'
         '                modifier = Modifier.fillMaxWidth()) { Text("تثبيت التطبيق وفتحه") }\n'
         "            if (apk.isNotEmpty()) Button(\n")
    swap(gh, 'Text("فتح التنزيلات للتثبيت")', 'Text("فتح التنزيلات")')

    br = PKG / "BrowserActivity.kt"
    swap(br, '            contentResolver.openOutputStream(uri)!!.use { it.write(bytes) }\n            return "Download/$file"\n',
         '            contentResolver.openOutputStream(uri)!!.use { it.write(bytes) }\n'
         '            if (ext == "apk") ZvApk.remember(this, uri)\n            return "Download/$file"\n')
    swap(br, "        out.writeBytes(bytes)\n        return out.absolutePath\n",
         '        out.writeBytes(bytes)\n        if (ext == "apk") ZvApk.remember(this, android.net.Uri.fromFile(out))\n'
         "        return out.absolutePath\n")
    swap(br, "                                Toast.makeText(this@BrowserActivity, where, Toast.LENGTH_LONG).show()\n",
         "                                Toast.makeText(this@BrowserActivity, where, Toast.LENGTH_LONG).show()\n"
         "                                ZvApk.offer(this@BrowserActivity)\n")
    swap(br, '"{\\"action\\":\\"back\\"} | ',
         '"{\\"action\\":\\"install_app\\"} (install and open the app that was built) | '
         '{\\"action\\":\\"open_downloads\\"} (show the phone Downloads screen) | " +\n'
         '                "{\\"action\\":\\"back\\"} | ')
    swap(br, '            "back" -> {\n                if (!web.canGoBack())',
         '            "install_app" -> return ZvApk.offer(this)\n'
         '            "open_downloads" -> {\n'
         '                if (!approve(t("فتح مجلد التنزيلات؟", "Open Downloads?"))) return "the user denied it"\n'
         '                return if (ZvApk.openDownloads(this)) "Downloads is open" else "no Downloads app"\n'
         "            }\n"
         '            "back" -> {\n                if (!web.canGoBack())')
    # these leave the browser, so the agent's turn ends there
    swap(br, 'if (a.optString("action") == "github_build" && !result.startsWith("the user denied")) return\n',
         'if (a.optString("action") in listOf("github_build", "install_app", "open_downloads") &&\n'
         '                !result.startsWith("the user denied")) return\n')

    swap(MANIFEST, "</application>",
         '    <activity\n        android:name=".ZvInstallActivity"\n        android:exported="false"\n'
         '        android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode"\n'
         '        android:theme="@android:style/Theme.Translucent.NoTitleBar" />\n    </application>')

if os.environ.get("ENABLE_APK_INSTALL", "").strip().lower() == "true" and PERM not in load(MANIFEST):
    swap(MANIFEST, "<application", PERM + "\n\n    <application")

# Written only after every anchor matched.
for path, text in files.items():
    path.write_text(text, encoding="utf-8", newline="\n")
if not (PKG / "ZvApk.kt").exists():
    (PKG / "ZvApk.kt").write_text(HELPER, encoding="utf-8", newline="\n")
print("apk_install_patch: applied, direct install " +
      ("ON" if PERM in MANIFEST.read_text(encoding="utf-8") else "OFF (opens Downloads)"))
