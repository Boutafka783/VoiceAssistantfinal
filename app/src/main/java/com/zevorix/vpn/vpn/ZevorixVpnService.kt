package com.zevorix.vpn

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Intent
import android.net.VpnService
import android.os.ParcelFileDescriptor
import android.util.Log
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

class ZevorixVpnService : VpnService() {

    companion object {
        const val ACTION_START = "zevorix.START"
        const val ACTION_STOP = "zevorix.STOP"
        const val EXTRA_LINK = "link"
        private val _state = MutableStateFlow(VpnState.DISCONNECTED)
        val state = _state.asStateFlow()
    }

    private var tun: ParcelFileDescriptor? = null
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private var job: Job? = null
    private val core by lazy { XrayCoreController(this) { teardown(VpnState.ERROR) } }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_START -> connect(intent.getStringExtra(EXTRA_LINK).orEmpty())
            ACTION_STOP -> teardown(VpnState.DISCONNECTED)
        }
        return START_NOT_STICKY
    }

    private fun connect(link: String) {
        val s = _state.value
        if (s == VpnState.CONNECTING || s == VpnState.CONNECTED) return

        startForeground(1, buildNotification())     // يجب أولاً بعد startForegroundService
        _state.value = VpnState.CONNECTING

        job = scope.launch {
            val config = ConfigParser.toXrayJson(link)
                ?: return@launch teardown(VpnState.ERROR)
            try {
                val pfd = Builder()
                    .setSession("Zevorix Secure Tunnel")
                    .setMtu(1500)
                    .addAddress("10.10.14.1", 30)
                    .addRoute("0.0.0.0", 0)
                    .addDnsServer("1.1.1.1")
                    .addDisallowedApplication(packageName)
                    .establish() ?: error("VPN permission revoked")
                tun = pfd
                core.start(config, pfd.fd)
                ensureActive()
                _state.value = VpnState.CONNECTED
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.e("ZevorixVpn", "connect failed: ${e.javaClass.simpleName}")  // لا تسجّل الرابط
                teardown(VpnState.ERROR)
            }
        }
    }

    @Synchronized
    private fun teardown(target: VpnState) {
        job?.cancel(); job = null
        runCatching { core.stop() }
        runCatching { tun?.close() }; tun = null
        _state.value = target
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    override fun onRevoke() = teardown(VpnState.DISCONNECTED)  // المستخدم فصل VPN من النظام

    override fun onDestroy() {
        if (_state.value != VpnState.ERROR) teardown(VpnState.DISCONNECTED)
        scope.cancel()
        super.onDestroy()
    }

    private fun buildNotification(): Notification {
        val ch = "zevorix_vpn"
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel(ch, "VPN", NotificationManager.IMPORTANCE_LOW))
        val open = PendingIntent.getActivity(
            this, 0, packageManager.getLaunchIntentForPackage(packageName),
            PendingIntent.FLAG_IMMUTABLE)
        val stop = PendingIntent.getService(
            this, 1, Intent(this, ZevorixVpnService::class.java).setAction(ACTION_STOP),
            PendingIntent.FLAG_IMMUTABLE)
        return NotificationCompat.Builder(this, ch)
            .setContentTitle("Zevorix Tunnel")
            .setContentText("الاتصال الآمن نشط")
            .setSmallIcon(android.R.drawable.ic_lock_lock)
            .setContentIntent(open)
            .addAction(0, "قطع الاتصال", stop)
            .setOngoing(true).build()
    }
}
