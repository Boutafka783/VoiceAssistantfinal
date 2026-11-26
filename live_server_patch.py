#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
live_server_patch.py: يربط live_relay.js بـ index.js (الخادم) ليشتغل مسار /api/live الذي يتصل به التطبيق.

التشغيل (في مجلد الخادم الذي فيه index.js و live_relay.js):
    python live_server_patch.py
    npm i ws
ثم ارفع index.js و live_relay.js و package.json إلى Render.
"""
import sys

PATH = "index.js"
OLD = "attachLiveVoice(httpServer);"
NEW = r"""// Live voice: relay used by the app (/api/live). Replaces the old attachLiveVoice (/api/ai/live).
try {
    const { attachLiveRelay } = require('./live_relay');
    attachLiveRelay(httpServer, {
        getGeminiKey: () => getNextGeminiKey(),
        authorize: async ({ licenseKey, deviceId }) => {
            if (!isValidDeviceId(deviceId)) return { ok: false, reason: 'invalid_device' };
            if (!isAcceptedKey(licenseKey)) return { ok: false, reason: 'invalid_license' };
            if (GEMINI_API_KEYS.length === 0) return { ok: false, reason: 'not_configured' };
            const rl = limitCheck(liveStartLimiter, licenseKey, deviceId, deviceId);
            if (!rl.allowed) return { ok: false, reason: 'rate_limit' };
            return { ok: true, ctx: { licenseKey, deviceId } };
        }
    });
} catch (e) {
    console.error('[live] relay not started:', e && e.message);
}"""

text = open(PATH, "r", encoding="utf-8").read()
if "attachLiveRelay(" in text:
    print("already patched"); sys.exit(0)
if text.count(OLD) != 1:
    sys.exit("Expected exactly one match for %r, found %d" % (OLD, text.count(OLD)))
open(PATH, "w", encoding="utf-8", newline="\n").write(text.replace(OLD, NEW, 1))
print("OK: index.js now uses live_relay.js at /api/live")
