package com.zevorix.vpn

enum class VpnState { DISCONNECTED, CONNECTING, CONNECTED, ERROR }

interface CoreController {
    fun start(configJson: String, tunFd: Int)
    fun stop()
}
