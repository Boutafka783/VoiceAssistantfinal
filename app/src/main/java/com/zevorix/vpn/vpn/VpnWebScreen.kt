package com.zevorix.vpn

import android.app.Activity
import android.content.Intent
import android.net.VpnService
import android.webkit.WebResourceRequest
import android.webkit.WebView
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import androidx.webkit.WebViewAssetLoader
import androidx.webkit.WebViewClientCompat

@Composable
fun VpnWebScreen() {
    val ctx = LocalContext.current
    var webView by remember { mutableStateOf<WebView?>(null) }
    var pendingLink by remember { mutableStateOf<String?>(null) }
    val state by ZevorixVpnService.state.collectAsState()

    fun startVpn(link: String) {
        ctx.startForegroundService(
            Intent(ctx, ZevorixVpnService::class.java)
                .setAction(ZevorixVpnService.ACTION_START)
                .putExtra(ZevorixVpnService.EXTRA_LINK, link)
        )
    }

    val permLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) {
        if (it.resultCode == Activity.RESULT_OK) pendingLink?.let(::startVpn)
        pendingLink = null
    }

    LaunchedEffect(state, webView) {
        webView?.evaluateJavascript("window.onVpnState && window.onVpnState('${state.name}')", null)
    }

    // اجلب أحدث قائمة سيرفرات من Firebase وحدّث الصفحة
    LaunchedEffect(webView) {
        if (webView != null) {
            ServerRepository.refresh(ctx) {
                webView?.evaluateJavascript(
                    "window.onServersChanged && window.onServersChanged()", null
                )
            }
        }
    }

    val assetLoader = remember {
        WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(ctx))
            .build()
    }

    AndroidView(
        modifier = Modifier.fillMaxSize(),
        factory = { c ->
            WebView(c).apply {
                settings.javaScriptEnabled = true
                settings.allowFileAccess = false
                settings.allowContentAccess = false
                settings.domStorageEnabled = false

                addJavascriptInterface(
                    VpnBridge(
                        ctx = c,
                        onConnect = { link ->
                            val intent = VpnService.prepare(c)
                            if (intent != null) {
                                pendingLink = link
                                permLauncher.launch(intent)
                            } else startVpn(link)
                        },
                        onDisconnect = {
                            c.startService(
                                Intent(c, ZevorixVpnService::class.java)
                                    .setAction(ZevorixVpnService.ACTION_STOP)
                            )
                        }
                    ), "Android"
                )

                webViewClient = object : WebViewClientCompat() {
                    override fun shouldInterceptRequest(
                        view: WebView, request: WebResourceRequest
                    ) = assetLoader.shouldInterceptRequest(request.url)

                    override fun shouldOverrideUrlLoading(
                        view: WebView, request: WebResourceRequest
                    ) = request.url.host != "appassets.androidplatform.net"

                    override fun onPageFinished(view: WebView, url: String?) {
                        view.evaluateJavascript(
                            "window.onVpnState && window.onVpnState('${ZevorixVpnService.state.value.name}')",
                            null
                        )
                    }
                }
                loadUrl("https://appassets.androidplatform.net/assets/vpn.html")
                webView = this
            }
        },
        onRelease = { it.destroy() }
    )
}
