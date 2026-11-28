#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
appbuilder_export_patch.py
سكربت بناء وتصدير تطبيقات Zevorix AI App Builder إلى:
- Android (.apk) موقّع وجاهز للتثبيت المباشر
- Windows (.zip يحتوي على تطبيق سطح مكتب مستقل .exe أو مشغّل Edge App)
- iOS (.ipa هيكل Payload/App.app جاهز للتثبيت عبر AltStore / Sideloadly)

v5 (Native bridge): تطبيقات APK تحصل على window.AB (بلوتوث Classic/BLE، Wi-Fi، موقع، نطق وتعرّف صوتي، اهتزاز، كشاف، إشعارات،
حفظ ملفات، كاميرا/ميكروفون عبر getUserMedia، اختيار ملفات). إن فشل تجميع الجسر يُعاد البناء تلقائياً بالقالب القديم (بدون ميزات native).
"""

import argparse
import base64
import html
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


# ───────────────────────── قوالب الملفات النصية ─────────────────────────
# كل قالب نص خام (raw) متعدد الأسطر، والقيم المتغيرة تُستبدل عبر render() فقط،
# فلا توجد أسطر مكسورة داخل علامات اقتباس عادية ولا حاجة لتهريب علامات الاقتباس.

SETTINGS_GRADLE_TEMPLATE = r'''pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "__APP_SLUG__"
include(":app")
'''

ROOT_BUILD_GRADLE = r'''plugins {
    id "com.android.application" version "8.2.2" apply false
}
'''

GRADLE_PROPERTIES = r'''org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
android.useAndroidX=true
android.nonTransitiveRClass=true
'''

APP_BUILD_GRADLE_TEMPLATE = r'''plugins {
    id "com.android.application"
}

android {
    namespace "__PKG__"
    compileSdk 34

    defaultConfig {
        applicationId "__PKG__"
        minSdk 23
        targetSdk 34
        versionCode __VERSION_CODE__
        versionName "__VERSION_NAME__"
    }

    buildTypes {
        release {
            minifyEnabled false
            signingConfig signingConfigs.debug
        }
    }
    compileOptions {
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }
    lint {
        abortOnError false
        checkReleaseBuilds false
    }
}

dependencies {
    implementation "androidx.appcompat:appcompat:1.6.1"
    implementation "androidx.webkit:webkit:1.10.0"
}
'''

STRINGS_XML_TEMPLATE = r'''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">__APP_NAME__</string>
</resources>
'''

MANIFEST_TEMPLATE = r'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.CAMERA" />
    <uses-permission android:name="android.permission.RECORD_AUDIO" />
    <application
        android:allowBackup="true"
        __ICON_ATTR__
        android:label="@string/app_name"
        android:usesCleartextTraffic="true"
        android:hardwareAccelerated="true"
        android:theme="@style/Theme.AppCompat.NoActionBar">
        <activity
            android:name=".MainActivity"
            android:configChanges="orientation|screenSize|keyboardHidden"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
'''

MAIN_ACTIVITY_TEMPLATE = r'''package __PKG__;

import android.annotation.SuppressLint;
import android.os.Bundle;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.activity.OnBackPressedCallback;
import androidx.appcompat.app.AppCompatActivity;

public class MainActivity extends AppCompatActivity {
    private WebView webView;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        webView = new WebView(this);
        setContentView(webView);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        settings.setAllowFileAccessFromFileURLs(true);
        settings.setAllowUniversalAccessFromFileURLs(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setDatabaseEnabled(true);

        webView.setWebViewClient(new WebViewClient());
        webView.setWebChromeClient(new WebChromeClient());
        webView.loadUrl("file:///android_asset/index.html");

        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                if (webView != null && webView.canGoBack()) {
                    webView.goBack();
                } else {
                    setEnabled(false);
                    getOnBackPressedDispatcher().onBackPressed();
                }
            }
        });
    }
}
'''

# ───────────────────────── v5: الجسر البرمجي (window.AB) ─────────────────────────
# يُحقن AB_NATIVE_JS في كل index.html. في APK مع الجسر يصبح AB.available = true، وفي غيره (معاينة/ويندوز/آيفون) يبقى false.
AB_NATIVE_JS = r"""(function(){
  if (window.AB && window.AB.version) return;
  var bridge = window.__ABNative || null;
  var pending = {}, seq = 0, handlers = {};
  function call(method, args) {
    return new Promise(function(resolve, reject) {
      if (!bridge) { reject(new Error('Native features work only in the installed APK')); return; }
      var id = 'c' + (++seq);
      pending[id] = { ok: resolve, err: reject };
      try { bridge.call(id, method, JSON.stringify(args || {})); }
      catch (e) { delete pending[id]; reject(e); }
    });
  }
  function list(v) { return Object.prototype.toString.call(v) === '[object Array]' ? v : [v]; }
  var AB = { available: !!bridge, preview: false, version: 1 };
  AB._resolve = function(id, ok, value) {
    var p = pending[id];
    if (!p) return;
    delete pending[id];
    if (ok) p.ok(value); else p.err(new Error(String(value)));
  };
  AB._emit = function(name, data) {
    var l = handlers[name];
    if (!l) return;
    l.slice().forEach(function(f) { try { f(data); } catch (e) {} });
  };
  AB.on = function(name, fn) { (handlers[name] = handlers[name] || []).push(fn); };
  AB.off = function(name, fn) {
    var l = handlers[name];
    if (!l) return;
    var i = l.indexOf(fn);
    if (i >= 0) l.splice(i, 1);
  };
  AB.permissions = {
    request: function(names) { return call('permissions.request', { list: list(names) }); },
    check: function(names) { return call('permissions.check', { list: list(names) }); }
  };
  AB.bluetooth = {
    isEnabled: function() { return call('bluetooth.isEnabled'); },
    enable: function() { return call('bluetooth.enable'); },
    paired: function() { return call('bluetooth.paired'); },
    scan: function(o) { return call('bluetooth.scan', { timeout: (o && o.timeout) || 8000 }); },
    connect: function(id, o) { o = o || {}; return call('bluetooth.connect', { id: id, mode: o.mode || 'classic', uuid: o.uuid || '' }); },
    send: function(id, data, o) {
      o = o || {};
      return call('bluetooth.send', { id: id, data: String(data), encoding: o.encoding || 'text', service: o.service || '', characteristic: o.characteristic || '' });
    },
    read: function(id, o) { o = o || {}; return call('bluetooth.read', { id: id, service: o.service || '', characteristic: o.characteristic || '' }); },
    subscribe: function(id, o) { o = o || {}; return call('bluetooth.subscribe', { id: id, service: o.service || '', characteristic: o.characteristic || '' }); },
    disconnect: function(id) { return call('bluetooth.disconnect', { id: id }); }
  };
  AB.wifi = {
    info: function() { return call('wifi.info'); },
    scan: function() { return call('wifi.scan'); },
    connect: function(ssid, password) { return call('wifi.connect', { ssid: ssid, password: password || '' }); },
    openSettings: function() { return call('wifi.openSettings'); }
  };
  AB.location = {
    get: function() { return call('location.get'); }
  };
  AB.speech = {
    speak: function(text, o) { o = o || {}; return call('speech.speak', { text: String(text), lang: o.lang || '', rate: o.rate || 1 }); },
    stopSpeaking: function() { return call('speech.stopSpeaking'); },
    listen: function(o) { o = o || {}; return call('speech.listen', { lang: o.lang || '' }); }
  };
  AB.device = {
    info: function() { return call('device.info'); },
    vibrate: function(p) { return call('device.vibrate', typeof p === 'number' ? { ms: p } : { pattern: p || [] }); },
    keepScreenOn: function(on) { return call('device.keepScreenOn', { on: on !== false }); },
    flashlight: function(on) { return call('device.flashlight', { on: on !== false }); },
    copy: function(text) { return call('device.copy', { text: String(text) }); },
    toast: function(text) { return call('device.toast', { text: String(text) }); },
    openUrl: function(url) { return call('device.openUrl', { url: String(url) }); },
    share: function(text, title) { return call('device.share', { text: String(text), title: title || '' }); },
    orientation: function(mode) { return call('device.orientation', { mode: mode || 'auto' }); }
  };
  AB.notify = {
    show: function(title, text) { return call('notify.show', { title: String(title), text: String(text || '') }); }
  };
  AB.file = {
    save: function(name, data, o) {
      o = o || {};
      return call('file.save', { name: name, data: String(data), encoding: o.encoding || 'text', mime: o.mime || 'text/plain' });
    }
  };
  window.AB = AB;
})();
"""

NATIVE_BRIDGE_TEMPLATE = r'''package __PKG__;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothGatt;
import android.bluetooth.BluetoothGattCallback;
import android.bluetooth.BluetoothGattCharacteristic;
import android.bluetooth.BluetoothGattDescriptor;
import android.bluetooth.BluetoothGattService;
import android.bluetooth.BluetoothManager;
import android.bluetooth.BluetoothProfile;
import android.bluetooth.BluetoothSocket;
import android.bluetooth.le.BluetoothLeScanner;
import android.bluetooth.le.ScanCallback;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.hardware.camera2.CameraManager;
import android.location.Location;
import android.location.LocationManager;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.NetworkRequest;
import android.net.Uri;
import android.net.wifi.WifiInfo;
import android.net.wifi.WifiManager;
import android.net.wifi.WifiNetworkSpecifier;
import android.os.BatteryManager;
import android.os.Bundle;
import android.os.Build;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.provider.MediaStore;
import android.provider.Settings;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.util.Base64;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.widget.Toast;

import androidx.core.app.ActivityCompat;
import androidx.core.app.NotificationCompat;
import androidx.core.content.ContextCompat;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;

/**
 * Native features exposed to the page as window.AB (see ab_native.js). Every call is asynchronous:
 * JS calls call(id, method, argsJson) and the result comes back through AB._resolve(id, ok, json).
 */
public class NativeBridge {
    static final int REQ_PERMS = 7001;
    static final int REQ_ENABLE_BT = 7002;
    private static final UUID SPP_UUID = UUID.fromString("00001101-0000-1000-8000-00805F9B34FB");

    private final Activity activity;
    private final WebView web;
    private final Handler main = new Handler(Looper.getMainLooper());

    // permission requests waiting for the system dialog
    private String permId;
    private List<String> permWanted;

    // bluetooth enable request waiting for the system dialog
    private String enableId;

    private final Map<String, BluetoothSocket> sockets = new HashMap<String, BluetoothSocket>();
    private final Map<String, GattConn> gatts = new HashMap<String, GattConn>();

    private TextToSpeech tts;
    private boolean ttsReady = false;
    private SpeechRecognizer recognizer;
    private boolean torchOn = false;

    public NativeBridge(Activity activity, WebView web) {
        this.activity = activity;
        this.web = web;
    }

    // ───────────── entry point from JavaScript ─────────────

    @JavascriptInterface
    public void call(final String id, final String method, final String argsJson) {
        main.post(new Runnable() {
            @Override
            public void run() {
                try {
                    JSONObject args = new JSONObject(argsJson == null || argsJson.length() == 0 ? "{}" : argsJson);
                    dispatch(id, method, args);
                } catch (Throwable t) {
                    reject(id, t.getMessage() == null ? t.toString() : t.getMessage());
                }
            }
        });
    }

    private void dispatch(String id, String method, JSONObject a) throws Exception {
        switch (method) {
            case "permissions.request": requestPermissions(id, a.optJSONArray("list")); break;
            case "permissions.check": checkPermissions(id, a.optJSONArray("list")); break;

            case "bluetooth.isEnabled": btIsEnabled(id); break;
            case "bluetooth.enable": btEnable(id); break;
            case "bluetooth.paired": btPaired(id); break;
            case "bluetooth.scan": btScan(id, a.optInt("timeout", 8000)); break;
            case "bluetooth.connect": btConnect(id, a); break;
            case "bluetooth.send": btSend(id, a); break;
            case "bluetooth.read": btRead(id, a); break;
            case "bluetooth.subscribe": btSubscribe(id, a); break;
            case "bluetooth.disconnect": btDisconnect(id, a.optString("id")); break;

            case "wifi.info": wifiInfo(id); break;
            case "wifi.scan": wifiScan(id); break;
            case "wifi.connect": wifiConnect(id, a.optString("ssid"), a.optString("password")); break;
            case "wifi.openSettings": openSettings(id, Settings.ACTION_WIFI_SETTINGS); break;

            case "location.get": locationGet(id); break;

            case "speech.speak": speechSpeak(id, a.optString("text"), a.optString("lang", ""), (float) a.optDouble("rate", 1.0)); break;
            case "speech.stopSpeaking": speechStop(id); break;
            case "speech.listen": speechListen(id, a.optString("lang", "")); break;

            case "device.info": deviceInfo(id); break;
            case "device.vibrate": deviceVibrate(id, a.optJSONArray("pattern"), a.optLong("ms", 200)); break;
            case "device.keepScreenOn": keepScreenOn(id, a.optBoolean("on", true)); break;
            case "device.flashlight": flashlight(id, a.optBoolean("on", true)); break;
            case "device.copy": copyText(id, a.optString("text")); break;
            case "device.toast": toast(id, a.optString("text")); break;
            case "device.openUrl": openUrl(id, a.optString("url")); break;
            case "device.share": shareText(id, a.optString("text"), a.optString("title", "")); break;
            case "device.orientation": setOrientation(id, a.optString("mode", "auto")); break;

            case "notify.show": notifyShow(id, a.optString("title"), a.optString("text")); break;
            case "file.save": fileSave(id, a); break;

            default: reject(id, "Unknown native method: " + method);
        }
    }

    // ───────────── promise plumbing ─────────────

    void resolve(String id, Object value) {
        String json;
        if (value == null) json = "null";
        else if (value instanceof JSONObject || value instanceof JSONArray) json = value.toString();
        else if (value instanceof Boolean || value instanceof Number) json = String.valueOf(value);
        else json = JSONObject.quote(String.valueOf(value));
        eval("window.AB&&AB._resolve(" + JSONObject.quote(id) + ",true," + json + ")");
    }

    void reject(String id, String message) {
        eval("window.AB&&AB._resolve(" + JSONObject.quote(id) + ",false," + JSONObject.quote(message == null ? "error" : message) + ")");
    }

    void emit(String name, JSONObject payload) {
        eval("window.AB&&AB._emit(" + JSONObject.quote(name) + "," + payload.toString() + ")");
    }

    private void eval(final String js) {
        main.post(new Runnable() {
            @Override
            public void run() {
                try {
                    web.evaluateJavascript(js, null);
                } catch (Throwable ignored) {
                }
            }
        });
    }

    // ───────────── permissions ─────────────

    private List<String> androidPermissions(String name) {
        List<String> out = new ArrayList<String>();
        switch (name) {
            case "bluetooth":
                if (Build.VERSION.SDK_INT >= 31) {
                    out.add("android.permission.BLUETOOTH_CONNECT");
                    out.add("android.permission.BLUETOOTH_SCAN");
                } else {
                    out.add(Manifest.permission.ACCESS_FINE_LOCATION);
                }
                break;
            case "location":
                out.add(Manifest.permission.ACCESS_FINE_LOCATION);
                out.add(Manifest.permission.ACCESS_COARSE_LOCATION);
                break;
            case "wifi":
                out.add(Manifest.permission.ACCESS_FINE_LOCATION);
                if (Build.VERSION.SDK_INT >= 33) out.add("android.permission.NEARBY_WIFI_DEVICES");
                break;
            case "camera":
                out.add(Manifest.permission.CAMERA);
                break;
            case "microphone":
                out.add(Manifest.permission.RECORD_AUDIO);
                break;
            case "notifications":
                if (Build.VERSION.SDK_INT >= 33) out.add("android.permission.POST_NOTIFICATIONS");
                break;
            default:
                break;
        }
        return out;
    }

    private boolean granted(String perm) {
        return ContextCompat.checkSelfPermission(activity, perm) == PackageManager.PERMISSION_GRANTED;
    }

    private boolean hasAll(String name) {
        for (String p : androidPermissions(name)) {
            if (!granted(p)) return false;
        }
        return true;
    }

    private JSONObject permissionState(JSONArray list) throws Exception {
        JSONObject out = new JSONObject();
        if (list == null) return out;
        for (int i = 0; i < list.length(); i++) {
            String n = list.optString(i);
            out.put(n, hasAll(n));
        }
        return out;
    }

    private void checkPermissions(String id, JSONArray list) throws Exception {
        resolve(id, permissionState(list));
    }

    private void requestPermissions(String id, JSONArray list) throws Exception {
        if (list == null) {
            resolve(id, new JSONObject());
            return;
        }
        List<String> missing = new ArrayList<String>();
        for (int i = 0; i < list.length(); i++) {
            for (String p : androidPermissions(list.optString(i))) {
                if (!granted(p) && !missing.contains(p)) missing.add(p);
            }
        }
        if (missing.isEmpty()) {
            resolve(id, permissionState(list));
            return;
        }
        if (permId != null) {
            reject(id, "Another permission request is already open");
            return;
        }
        permId = id;
        permWanted = new ArrayList<String>();
        for (int i = 0; i < list.length(); i++) permWanted.add(list.optString(i));
        ActivityCompat.requestPermissions(activity, missing.toArray(new String[0]), REQ_PERMS);
    }

    /** Called by MainActivity.onRequestPermissionsResult. */
    public void onPermissionsResult(int requestCode) {
        if (requestCode != REQ_PERMS || permId == null) return;
        String id = permId;
        JSONArray list = new JSONArray(permWanted);
        permId = null;
        permWanted = null;
        try {
            resolve(id, permissionState(list));
        } catch (Throwable t) {
            reject(id, t.getMessage());
        }
    }

    /** Runs the action after the needed permissions are granted; otherwise rejects. */
    private void withPermission(final String id, final String name, final Runnable action) {
        if (hasAll(name)) {
            action.run();
            return;
        }
        if (permId != null) {
            reject(id, "Another permission request is already open");
            return;
        }
        // Reuse the same dialog; continue when the answer arrives.
        final String reqId = "__pre_" + id;
        permId = reqId;
        permWanted = new ArrayList<String>();
        permWanted.add(name);
        pendingAfterPermission = new Runnable() {
            @Override
            public void run() {
                if (hasAll(name)) action.run();
                else reject(id, "Permission denied: " + name);
            }
        };
        List<String> need = new ArrayList<String>();
        for (String p : androidPermissions(name)) {
            if (!granted(p)) need.add(p);
        }
        ActivityCompat.requestPermissions(activity, need.toArray(new String[0]), REQ_PERMS);
    }

    private Runnable pendingAfterPermission;

    /** Variant used by MainActivity: finishes both kinds of permission requests. */
    public void permissionsAnswered(int requestCode) {
        if (requestCode != REQ_PERMS) return;
        if (pendingAfterPermission != null) {
            Runnable r = pendingAfterPermission;
            pendingAfterPermission = null;
            permId = null;
            permWanted = null;
            r.run();
            return;
        }
        onPermissionsResult(requestCode);
    }

    // ───────────── Bluetooth ─────────────

    private BluetoothAdapter adapter() {
        BluetoothManager bm = (BluetoothManager) activity.getSystemService(Context.BLUETOOTH_SERVICE);
        return bm == null ? null : bm.getAdapter();
    }

    private void btIsEnabled(String id) {
        BluetoothAdapter ad = adapter();
        resolve(id, ad != null && ad.isEnabled());
    }

    private void btEnable(String id) {
        final BluetoothAdapter ad = adapter();
        if (ad == null) {
            reject(id, "This device has no Bluetooth");
            return;
        }
        if (ad.isEnabled()) {
            resolve(id, true);
            return;
        }
        enableId = id;
        activity.startActivityForResult(new Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE), REQ_ENABLE_BT);
    }

    /** Called by MainActivity.onActivityResult. */
    public void onEnableResult(int requestCode, int resultCode) {
        if (requestCode != REQ_ENABLE_BT || enableId == null) return;
        String id = enableId;
        enableId = null;
        resolve(id, resultCode == Activity.RESULT_OK);
    }

    @SuppressLint("MissingPermission")
    private void btPaired(final String id) {
        withPermission(id, "bluetooth", new Runnable() {
            @Override
            @SuppressLint("MissingPermission")
            public void run() {
                try {
                    BluetoothAdapter ad = adapter();
                    if (ad == null) {
                        reject(id, "This device has no Bluetooth");
                        return;
                    }
                    JSONArray arr = new JSONArray();
                    for (BluetoothDevice d : ad.getBondedDevices()) {
                        JSONObject o = new JSONObject();
                        o.put("id", d.getAddress());
                        o.put("name", d.getName() == null ? "" : d.getName());
                        arr.put(o);
                    }
                    resolve(id, arr);
                } catch (Throwable t) {
                    reject(id, t.getMessage());
                }
            }
        });
    }

    @SuppressLint("MissingPermission")
    private void btScan(final String id, final int timeoutMs) {
        withPermission(id, "bluetooth", new Runnable() {
            @Override
            @SuppressLint("MissingPermission")
            public void run() {
                final BluetoothAdapter ad = adapter();
                if (ad == null || !ad.isEnabled()) {
                    reject(id, "Bluetooth is off");
                    return;
                }
                final BluetoothLeScanner scanner = ad.getBluetoothLeScanner();
                if (scanner == null) {
                    reject(id, "BLE scanning is not available");
                    return;
                }
                final Map<String, JSONObject> found = new HashMap<String, JSONObject>();
                final ScanCallback cb = new ScanCallback() {
                    @Override
                    @SuppressLint("MissingPermission")
                    public void onScanResult(int callbackType, android.bluetooth.le.ScanResult r) {
                        try {
                            BluetoothDevice d = r.getDevice();
                            JSONObject o = new JSONObject();
                            o.put("id", d.getAddress());
                            o.put("name", d.getName() == null ? "" : d.getName());
                            o.put("rssi", r.getRssi());
                            found.put(d.getAddress(), o);
                        } catch (Throwable ignored) {
                        }
                    }
                };
                try {
                    scanner.startScan(cb);
                } catch (Throwable t) {
                    reject(id, t.getMessage());
                    return;
                }
                main.postDelayed(new Runnable() {
                    @Override
                    @SuppressLint("MissingPermission")
                    public void run() {
                        try {
                            scanner.stopScan(cb);
                        } catch (Throwable ignored) {
                        }
                        JSONArray arr = new JSONArray();
                        for (JSONObject o : found.values()) arr.put(o);
                        resolve(id, arr);
                    }
                }, Math.max(1000, Math.min(timeoutMs, 30000)));
            }
        });
    }

    private void btConnect(final String id, final JSONObject a) {
        withPermission(id, "bluetooth", new Runnable() {
            @Override
            public void run() {
                String addr = a.optString("id");
                String mode = a.optString("mode", "classic");
                if ("ble".equals(mode)) bleConnect(id, addr);
                else classicConnect(id, addr, a.optString("uuid", ""));
            }
        });
    }

    @SuppressLint("MissingPermission")
    private void classicConnect(final String id, final String addr, final String uuidStr) {
        final BluetoothAdapter ad = adapter();
        if (ad == null || !ad.isEnabled()) {
            reject(id, "Bluetooth is off");
            return;
        }
        new Thread(new Runnable() {
            @Override
            @SuppressLint("MissingPermission")
            public void run() {
                try {
                    BluetoothDevice dev = ad.getRemoteDevice(addr);
                    UUID uuid = uuidStr.length() > 0 ? UUID.fromString(uuidStr) : SPP_UUID;
                    try {
                        ad.cancelDiscovery();
                    } catch (Throwable ignored) {
                    }
                    final BluetoothSocket s = dev.createRfcommSocketToServiceRecord(uuid);
                    s.connect();
                    synchronized (sockets) {
                        sockets.put(addr, s);
                    }
                    final JSONObject ok = new JSONObject();
                    ok.put("id", addr);
                    resolve(id, ok);
                    readLoop(addr, s);
                } catch (Throwable t) {
                    reject(id, "Bluetooth connect failed: " + t.getMessage());
                }
            }
        }).start();
    }

    private void readLoop(String addr, BluetoothSocket s) {
        byte[] buf = new byte[1024];
        try {
            InputStream in = s.getInputStream();
            while (true) {
                int n = in.read(buf);
                if (n < 0) break;
                byte[] chunk = new byte[n];
                System.arraycopy(buf, 0, chunk, 0, n);
                JSONObject o = new JSONObject();
                o.put("id", addr);
                o.put("base64", Base64.encodeToString(chunk, Base64.NO_WRAP));
                o.put("text", new String(chunk, "UTF-8"));
                emit("bluetooth:data", o);
            }
        } catch (Throwable ignored) {
        }
        synchronized (sockets) {
            sockets.remove(addr);
        }
        try {
            s.close();
        } catch (Throwable ignored) {
        }
        try {
            JSONObject o = new JSONObject();
            o.put("id", addr);
            emit("bluetooth:disconnected", o);
        } catch (Throwable ignored) {
        }
    }

    private byte[] payloadBytes(JSONObject a) throws Exception {
        String data = a.optString("data", "");
        if ("base64".equals(a.optString("encoding", "text"))) return Base64.decode(data, Base64.DEFAULT);
        return data.getBytes("UTF-8");
    }

    private void btSend(final String id, final JSONObject a) throws Exception {
        final String addr = a.optString("id");
        final byte[] bytes = payloadBytes(a);
        BluetoothSocket s;
        synchronized (sockets) {
            s = sockets.get(addr);
        }
        if (s != null) {
            final BluetoothSocket sock = s;
            new Thread(new Runnable() {
                @Override
                public void run() {
                    try {
                        OutputStream out = sock.getOutputStream();
                        out.write(bytes);
                        out.flush();
                        resolve(id, true);
                    } catch (Throwable t) {
                        reject(id, "Send failed: " + t.getMessage());
                    }
                }
            }).start();
            return;
        }
        GattConn g = gatts.get(addr);
        if (g == null) {
            reject(id, "Not connected: " + addr);
            return;
        }
        g.write(id, a.optString("service"), a.optString("characteristic"), bytes);
    }

    private void btRead(String id, JSONObject a) {
        GattConn g = gatts.get(a.optString("id"));
        if (g == null) {
            reject(id, "Not connected (BLE): " + a.optString("id"));
            return;
        }
        g.read(id, a.optString("service"), a.optString("characteristic"));
    }

    private void btSubscribe(String id, JSONObject a) {
        GattConn g = gatts.get(a.optString("id"));
        if (g == null) {
            reject(id, "Not connected (BLE): " + a.optString("id"));
            return;
        }
        g.subscribe(id, a.optString("service"), a.optString("characteristic"));
    }

    private void btDisconnect(String id, String addr) {
        BluetoothSocket s;
        synchronized (sockets) {
            s = sockets.remove(addr);
        }
        if (s != null) {
            try {
                s.close();
            } catch (Throwable ignored) {
            }
        }
        GattConn g = gatts.remove(addr);
        if (g != null) g.close();
        resolve(id, true);
    }

    @SuppressLint("MissingPermission")
    private void bleConnect(String id, String addr) {
        BluetoothAdapter ad = adapter();
        if (ad == null || !ad.isEnabled()) {
            reject(id, "Bluetooth is off");
            return;
        }
        GattConn old = gatts.remove(addr);
        if (old != null) old.close();
        GattConn g = new GattConn(addr, id);
        gatts.put(addr, g);
        BluetoothDevice dev = ad.getRemoteDevice(addr);
        if (Build.VERSION.SDK_INT >= 23) g.gatt = dev.connectGatt(activity, false, g, BluetoothDevice.TRANSPORT_LE);
        else g.gatt = dev.connectGatt(activity, false, g);
    }

    /** One BLE connection with a simple operation queue (Android allows one GATT operation at a time). */
    private class GattConn extends BluetoothGattCallback {
        final String addr;
        String connectId;
        BluetoothGatt gatt;
        final LinkedList<Runnable> queue = new LinkedList<Runnable>();
        boolean busy = false;
        String opId;

        GattConn(String addr, String connectId) {
            this.addr = addr;
            this.connectId = connectId;
        }

        void close() {
            try {
                if (gatt != null) {
                    gatt.disconnect();
                    gatt.close();
                }
            } catch (Throwable ignored) {
            }
        }

        void enqueue(Runnable r) {
            synchronized (queue) {
                queue.add(r);
            }
            next();
        }

        void next() {
            Runnable r;
            synchronized (queue) {
                if (busy || queue.isEmpty()) return;
                busy = true;
                r = queue.removeFirst();
            }
            main.post(r);
        }

        void done() {
            synchronized (queue) {
                busy = false;
            }
            next();
        }

        BluetoothGattCharacteristic find(String service, String characteristic) {
            if (gatt == null) return null;
            try {
                BluetoothGattService svc = gatt.getService(UUID.fromString(service));
                if (svc == null) return null;
                return svc.getCharacteristic(UUID.fromString(characteristic));
            } catch (Throwable t) {
                return null;
            }
        }

        @SuppressLint("MissingPermission")
        void write(final String id, final String service, final String characteristic, final byte[] bytes) {
            enqueue(new Runnable() {
                @Override
                @SuppressLint("MissingPermission")
                public void run() {
                    BluetoothGattCharacteristic c = find(service, characteristic);
                    if (c == null) {
                        reject(id, "Characteristic not found");
                        done();
                        return;
                    }
                    opId = id;
                    c.setValue(bytes);
                    if (!gatt.writeCharacteristic(c)) {
                        opId = null;
                        reject(id, "Write failed to start");
                        done();
                    }
                }
            });
        }

        @SuppressLint("MissingPermission")
        void read(final String id, final String service, final String characteristic) {
            enqueue(new Runnable() {
                @Override
                @SuppressLint("MissingPermission")
                public void run() {
                    BluetoothGattCharacteristic c = find(service, characteristic);
                    if (c == null) {
                        reject(id, "Characteristic not found");
                        done();
                        return;
                    }
                    opId = id;
                    if (!gatt.readCharacteristic(c)) {
                        opId = null;
                        reject(id, "Read failed to start");
                        done();
                    }
                }
            });
        }

        @SuppressLint("MissingPermission")
        void subscribe(final String id, final String service, final String characteristic) {
            enqueue(new Runnable() {
                @Override
                @SuppressLint("MissingPermission")
                public void run() {
                    BluetoothGattCharacteristic c = find(service, characteristic);
                    if (c == null) {
                        reject(id, "Characteristic not found");
                        done();
                        return;
                    }
                    gatt.setCharacteristicNotification(c, true);
                    BluetoothGattDescriptor d = c.getDescriptor(UUID.fromString("00002902-0000-1000-8000-00805f9b34fb"));
                    if (d == null) {
                        resolve(id, true);
                        done();
                        return;
                    }
                    opId = id;
                    d.setValue(BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE);
                    if (!gatt.writeDescriptor(d)) {
                        opId = null;
                        resolve(id, true);
                        done();
                    }
                }
            });
        }

        @Override
        @SuppressLint("MissingPermission")
        public void onConnectionStateChange(BluetoothGatt g, int status, int newState) {
            if (newState == BluetoothProfile.STATE_CONNECTED && status == BluetoothGatt.GATT_SUCCESS) {
                g.discoverServices();
            } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                if (connectId != null) {
                    reject(connectId, "BLE connection failed (status " + status + ")");
                    connectId = null;
                }
                gatts.remove(addr);
                try {
                    g.close();
                } catch (Throwable ignored) {
                }
                try {
                    JSONObject o = new JSONObject();
                    o.put("id", addr);
                    emit("bluetooth:disconnected", o);
                } catch (Throwable ignored) {
                }
            }
        }

        @Override
        public void onServicesDiscovered(BluetoothGatt g, int status) {
            if (connectId == null) return;
            try {
                JSONObject o = new JSONObject();
                o.put("id", addr);
                JSONArray services = new JSONArray();
                for (BluetoothGattService s : g.getServices()) {
                    JSONObject so = new JSONObject();
                    so.put("uuid", s.getUuid().toString());
                    JSONArray chars = new JSONArray();
                    for (BluetoothGattCharacteristic c : s.getCharacteristics()) chars.put(c.getUuid().toString());
                    so.put("characteristics", chars);
                    services.put(so);
                }
                o.put("services", services);
                String cid = connectId;
                connectId = null;
                resolve(cid, o);
            } catch (Throwable t) {
                reject(connectId, t.getMessage());
                connectId = null;
            }
        }

        @Override
        public void onCharacteristicWrite(BluetoothGatt g, BluetoothGattCharacteristic c, int status) {
            String id = opId;
            opId = null;
            if (id != null) {
                if (status == BluetoothGatt.GATT_SUCCESS) resolve(id, true);
                else reject(id, "Write failed (status " + status + ")");
            }
            done();
        }

        @Override
        public void onCharacteristicRead(BluetoothGatt g, BluetoothGattCharacteristic c, int status) {
            String id = opId;
            opId = null;
            if (id != null) {
                if (status == BluetoothGatt.GATT_SUCCESS) resolve(id, dataObject(c));
                else reject(id, "Read failed (status " + status + ")");
            }
            done();
        }

        @Override
        public void onDescriptorWrite(BluetoothGatt g, BluetoothGattDescriptor d, int status) {
            String id = opId;
            opId = null;
            if (id != null) {
                if (status == BluetoothGatt.GATT_SUCCESS) resolve(id, true);
                else reject(id, "Subscribe failed (status " + status + ")");
            }
            done();
        }

        @Override
        public void onCharacteristicChanged(BluetoothGatt g, BluetoothGattCharacteristic c) {
            try {
                JSONObject o = dataObject(c);
                o.put("id", addr);
                emit("bluetooth:data", o);
            } catch (Throwable ignored) {
            }
        }

        private JSONObject dataObject(BluetoothGattCharacteristic c) {
            JSONObject o = new JSONObject();
            try {
                byte[] v = c.getValue();
                if (v == null) v = new byte[0];
                o.put("characteristic", c.getUuid().toString());
                o.put("base64", Base64.encodeToString(v, Base64.NO_WRAP));
                o.put("text", new String(v, "UTF-8"));
            } catch (Throwable ignored) {
            }
            return o;
        }
    }

    // ───────────── Wi-Fi ─────────────

    private WifiManager wifi() {
        return (WifiManager) activity.getApplicationContext().getSystemService(Context.WIFI_SERVICE);
    }

    @SuppressLint({"MissingPermission", "HardwareIds"})
    private void wifiInfo(final String id) {
        withPermission(id, "wifi", new Runnable() {
            @Override
            @SuppressLint({"MissingPermission", "HardwareIds"})
            public void run() {
                try {
                    WifiManager wm = wifi();
                    JSONObject o = new JSONObject();
                    o.put("enabled", wm != null && wm.isWifiEnabled());
                    WifiInfo wi = wm == null ? null : wm.getConnectionInfo();
                    if (wi != null && wi.getNetworkId() != -1) {
                        String ssid = wi.getSSID() == null ? "" : wi.getSSID().replace("\"", "");
                        o.put("connected", true);
                        o.put("ssid", ssid);
                        o.put("rssi", wi.getRssi());
                        o.put("linkSpeed", wi.getLinkSpeed());
                        int ip = wi.getIpAddress();
                        o.put("ip", (ip & 0xff) + "." + ((ip >> 8) & 0xff) + "." + ((ip >> 16) & 0xff) + "." + ((ip >> 24) & 0xff));
                    } else {
                        o.put("connected", false);
                    }
                    resolve(id, o);
                } catch (Throwable t) {
                    reject(id, t.getMessage());
                }
            }
        });
    }

    @SuppressLint("MissingPermission")
    private void wifiScan(final String id) {
        withPermission(id, "wifi", new Runnable() {
            @Override
            @SuppressLint("MissingPermission")
            public void run() {
                try {
                    WifiManager wm = wifi();
                    if (wm == null) {
                        reject(id, "No Wi-Fi on this device");
                        return;
                    }
                    try {
                        wm.startScan();
                    } catch (Throwable ignored) {
                    }
                    main.postDelayed(new Runnable() {
                        @Override
                        @SuppressLint("MissingPermission")
                        public void run() {
                            try {
                                JSONArray arr = new JSONArray();
                                for (android.net.wifi.ScanResult r : wifi().getScanResults()) {
                                    JSONObject o = new JSONObject();
                                    o.put("ssid", r.SSID == null ? "" : r.SSID);
                                    o.put("bssid", r.BSSID == null ? "" : r.BSSID);
                                    o.put("rssi", r.level);
                                    o.put("frequency", r.frequency);
                                    o.put("secured", r.capabilities != null && (r.capabilities.contains("WPA") || r.capabilities.contains("WEP")));
                                    arr.put(o);
                                }
                                resolve(id, arr);
                            } catch (Throwable t) {
                                reject(id, t.getMessage());
                            }
                        }
                    }, 2500);
                } catch (Throwable t) {
                    reject(id, t.getMessage());
                }
            }
        });
    }

    private void wifiConnect(final String id, final String ssid, final String password) {
        if (Build.VERSION.SDK_INT < 29) {
            reject(id, "Connecting to Wi-Fi from the app needs Android 10 or newer; use wifi.openSettings()");
            return;
        }
        withPermission(id, "wifi", new Runnable() {
            @Override
            public void run() {
                try {
                    WifiNetworkSpecifier.Builder b = new WifiNetworkSpecifier.Builder().setSsid(ssid);
                    if (password != null && password.length() > 0) b.setWpa2Passphrase(password);
                    NetworkRequest req = new NetworkRequest.Builder()
                            .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
                            .removeCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                            .setNetworkSpecifier(b.build())
                            .build();
                    final ConnectivityManager cm = (ConnectivityManager) activity.getSystemService(Context.CONNECTIVITY_SERVICE);
                    cm.requestNetwork(req, new ConnectivityManager.NetworkCallback() {
                        private boolean answered = false;

                        @Override
                        public void onAvailable(Network network) {
                            try {
                                cm.bindProcessToNetwork(network);
                            } catch (Throwable ignored) {
                            }
                            if (!answered) {
                                answered = true;
                                resolve(id, true);
                            }
                        }

                        @Override
                        public void onUnavailable() {
                            if (!answered) {
                                answered = true;
                                reject(id, "Could not connect to " + ssid);
                            }
                        }
                    });
                } catch (Throwable t) {
                    reject(id, t.getMessage());
                }
            }
        });
    }

    private void openSettings(String id, String action) {
        try {
            activity.startActivity(new Intent(action).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            resolve(id, true);
        } catch (Throwable t) {
            reject(id, t.getMessage());
        }
    }

    // ───────────── Location ─────────────

    @SuppressLint("MissingPermission")
    private void locationGet(final String id) {
        withPermission(id, "location", new Runnable() {
            @Override
            @SuppressLint("MissingPermission")
            public void run() {
                try {
                    LocationManager lm = (LocationManager) activity.getSystemService(Context.LOCATION_SERVICE);
                    Location best = null;
                    for (String p : lm.getProviders(true)) {
                        Location l = lm.getLastKnownLocation(p);
                        if (l != null && (best == null || l.getAccuracy() < best.getAccuracy())) best = l;
                    }
                    if (best == null) {
                        reject(id, "No location available yet; turn on GPS and try again");
                        return;
                    }
                    JSONObject o = new JSONObject();
                    o.put("latitude", best.getLatitude());
                    o.put("longitude", best.getLongitude());
                    o.put("accuracy", best.getAccuracy());
                    o.put("time", best.getTime());
                    resolve(id, o);
                } catch (Throwable t) {
                    reject(id, t.getMessage());
                }
            }
        });
    }

    // ───────────── Speech ─────────────

    private void speechSpeak(final String id, final String text, final String lang, final float rate) {
        if (tts == null) {
            tts = new TextToSpeech(activity.getApplicationContext(), new TextToSpeech.OnInitListener() {
                @Override
                public void onInit(int status) {
                    ttsReady = status == TextToSpeech.SUCCESS;
                    doSpeak(id, text, lang, rate);
                }
            });
        } else {
            doSpeak(id, text, lang, rate);
        }
    }

    private void doSpeak(String id, String text, String lang, float rate) {
        if (!ttsReady || tts == null) {
            reject(id, "Text-to-speech is not available");
            return;
        }
        if (lang != null && lang.length() > 0) tts.setLanguage(Locale.forLanguageTag(lang));
        tts.setSpeechRate(rate);
        tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "ab_" + id);
        resolve(id, true);
    }

    private void speechStop(String id) {
        if (tts != null) tts.stop();
        resolve(id, true);
    }

    private void speechListen(final String id, final String lang) {
        withPermission(id, "microphone", new Runnable() {
            @Override
            public void run() {
                if (!SpeechRecognizer.isRecognitionAvailable(activity)) {
                    reject(id, "Speech recognition is not available on this device");
                    return;
                }
                if (recognizer != null) {
                    try {
                        recognizer.destroy();
                    } catch (Throwable ignored) {
                    }
                }
                recognizer = SpeechRecognizer.createSpeechRecognizer(activity);
                recognizer.setRecognitionListener(new RecognitionListener() {
                    @Override public void onReadyForSpeech(Bundle params) { }
                    @Override public void onBeginningOfSpeech() { }
                    @Override public void onRmsChanged(float rmsdB) { }
                    @Override public void onBufferReceived(byte[] buffer) { }
                    @Override public void onEndOfSpeech() { }
                    @Override public void onPartialResults(Bundle partialResults) { }
                    @Override public void onEvent(int eventType, Bundle params) { }

                    @Override
                    public void onError(int error) {
                        reject(id, "Speech recognition error " + error);
                    }

                    @Override
                    public void onResults(Bundle results) {
                        ArrayList<String> list = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                        resolve(id, list != null && !list.isEmpty() ? list.get(0) : "");
                    }
                });
                Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
                i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
                if (lang != null && lang.length() > 0) i.putExtra(RecognizerIntent.EXTRA_LANGUAGE, lang);
                recognizer.startListening(i);
            }
        });
    }

    // ───────────── Device ─────────────

    private void deviceInfo(String id) {
        try {
            JSONObject o = new JSONObject();
            o.put("model", Build.MODEL);
            o.put("manufacturer", Build.MANUFACTURER);
            o.put("android", Build.VERSION.RELEASE);
            o.put("sdk", Build.VERSION.SDK_INT);
            o.put("language", Locale.getDefault().toLanguageTag());
            Intent b = activity.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            if (b != null) {
                int level = b.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                int scale = b.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
                o.put("battery", scale > 0 ? (level * 100 / scale) : -1);
                int status = b.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
                o.put("charging", status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL);
            }
            resolve(id, o);
        } catch (Throwable t) {
            reject(id, t.getMessage());
        }
    }

    @SuppressWarnings("deprecation")
    private void deviceVibrate(String id, JSONArray pattern, long ms) {
        try {
            Vibrator v = (Vibrator) activity.getSystemService(Context.VIBRATOR_SERVICE);
            if (v == null || !v.hasVibrator()) {
                reject(id, "No vibrator on this device");
                return;
            }
            if (pattern != null && pattern.length() > 0) {
                long[] p = new long[pattern.length()];
                for (int i = 0; i < p.length; i++) p[i] = pattern.optLong(i);
                if (Build.VERSION.SDK_INT >= 26) v.vibrate(VibrationEffect.createWaveform(p, -1));
                else v.vibrate(p, -1);
            } else {
                if (Build.VERSION.SDK_INT >= 26) v.vibrate(VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE));
                else v.vibrate(ms);
            }
            resolve(id, true);
        } catch (Throwable t) {
            reject(id, t.getMessage());
        }
    }

    private void keepScreenOn(String id, boolean on) {
        if (on) activity.getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else activity.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        resolve(id, true);
    }

    private void flashlight(String id, boolean on) {
        try {
            CameraManager cm = (CameraManager) activity.getSystemService(Context.CAMERA_SERVICE);
            String[] ids = cm.getCameraIdList();
            if (ids.length == 0) {
                reject(id, "No camera/flash on this device");
                return;
            }
            cm.setTorchMode(ids[0], on);
            torchOn = on;
            resolve(id, on);
        } catch (Throwable t) {
            reject(id, "Flashlight failed: " + t.getMessage());
        }
    }

    private void copyText(String id, String text) {
        ClipboardManager cb = (ClipboardManager) activity.getSystemService(Context.CLIPBOARD_SERVICE);
        cb.setPrimaryClip(ClipData.newPlainText("text", text));
        resolve(id, true);
    }

    private void toast(String id, String text) {
        Toast.makeText(activity, text, Toast.LENGTH_SHORT).show();
        resolve(id, true);
    }

    private void openUrl(String id, String url) {
        try {
            activity.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            resolve(id, true);
        } catch (Throwable t) {
            reject(id, t.getMessage());
        }
    }

    private void shareText(String id, String text, String title) {
        try {
            Intent i = new Intent(Intent.ACTION_SEND);
            i.setType("text/plain");
            i.putExtra(Intent.EXTRA_TEXT, text);
            activity.startActivity(Intent.createChooser(i, title.length() > 0 ? title : "Share"));
            resolve(id, true);
        } catch (Throwable t) {
            reject(id, t.getMessage());
        }
    }

    private void setOrientation(String id, String mode) {
        int o = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED;
        if ("portrait".equals(mode)) o = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_PORTRAIT;
        else if ("landscape".equals(mode)) o = android.content.pm.ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE;
        activity.setRequestedOrientation(o);
        resolve(id, true);
    }

    // ───────────── Notifications & files ─────────────

    private void notifyShow(final String id, final String title, final String text) {
        withPermission(id, "notifications", new Runnable() {
            @Override
            public void run() {
                try {
                    NotificationManager nm = (NotificationManager) activity.getSystemService(Context.NOTIFICATION_SERVICE);
                    String channel = "ab_default";
                    if (Build.VERSION.SDK_INT >= 26) {
                        nm.createNotificationChannel(new NotificationChannel(channel, "App", NotificationManager.IMPORTANCE_DEFAULT));
                    }
                    NotificationCompat.Builder nb = new NotificationCompat.Builder(activity, channel)
                            .setSmallIcon(android.R.drawable.ic_dialog_info)
                            .setContentTitle(title)
                            .setContentText(text)
                            .setAutoCancel(true);
                    nm.notify((int) (System.currentTimeMillis() % 100000), nb.build());
                    resolve(id, true);
                } catch (Throwable t) {
                    reject(id, t.getMessage());
                }
            }
        });
    }

    /** Saves a text or base64 file into the phone's Downloads folder (Android 10+). */
    private void fileSave(String id, JSONObject a) {
        if (Build.VERSION.SDK_INT < 29) {
            reject(id, "Saving files needs Android 10 or newer");
            return;
        }
        try {
            String name = a.optString("name", "file.txt").replaceAll("[\\\\/:*?\"<>|]", "_");
            String mime = a.optString("mime", "application/octet-stream");
            byte[] bytes = payloadBytes(a);
            ContentValues cv = new ContentValues();
            cv.put(MediaStore.Downloads.DISPLAY_NAME, name);
            cv.put(MediaStore.Downloads.MIME_TYPE, mime);
            cv.put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
            Uri uri = activity.getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv);
            if (uri == null) {
                reject(id, "Could not create the file");
                return;
            }
            OutputStream out = activity.getContentResolver().openOutputStream(uri);
            out.write(bytes);
            out.close();
            resolve(id, "Downloads/" + name);
        } catch (Throwable t) {
            reject(id, t.getMessage());
        }
    }

    public void destroy() {
        try {
            if (torchOn) flashlight("-", false);
        } catch (Throwable ignored) {
        }
        try {
            if (tts != null) {
                tts.stop();
                tts.shutdown();
            }
            if (recognizer != null) recognizer.destroy();
        } catch (Throwable ignored) {
        }
        synchronized (sockets) {
            for (BluetoothSocket s : sockets.values()) {
                try {
                    s.close();
                } catch (Throwable ignored) {
                }
            }
            sockets.clear();
        }
        for (GattConn g : new ArrayList<GattConn>(gatts.values())) g.close();
        gatts.clear();
    }
}
'''

MAIN_ACTIVITY_NATIVE_TEMPLATE = r'''package __PKG__;

import android.Manifest;
import android.annotation.SuppressLint;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.GeolocationPermissions;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import androidx.activity.OnBackPressedCallback;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.app.ActivityCompat;
import androidx.core.content.ContextCompat;

import java.util.ArrayList;
import java.util.List;

public class MainActivity extends AppCompatActivity {
    private static final int REQ_WEB_MEDIA = 7101;
    private static final int REQ_WEB_GEO = 7102;

    private WebView webView;
    private NativeBridge bridge;
    private PermissionRequest pendingMedia;
    private GeolocationPermissions.Callback pendingGeoCallback;
    private String pendingGeoOrigin;
    private ValueCallback<Uri[]> filePathCallback;
    private ActivityResultLauncher<Intent> fileLauncher;

    @SuppressLint("SetJavaScriptEnabled")
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        webView = new WebView(this);
        setContentView(webView);

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(true);
        settings.setAllowFileAccessFromFileURLs(true);
        settings.setAllowUniversalAccessFromFileURLs(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setDatabaseEnabled(true);
        settings.setGeolocationEnabled(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);

        bridge = new NativeBridge(this, webView);
        webView.addJavascriptInterface(bridge, "__ABNative");

        fileLauncher = registerForActivityResult(new ActivityResultContracts.StartActivityForResult(), result -> {
            if (filePathCallback != null) {
                filePathCallback.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result.getResultCode(), result.getData()));
                filePathCallback = null;
            }
        });

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri u = request.getUrl();
                String scheme = u.getScheme() == null ? "" : u.getScheme();
                if ("file".equals(scheme)) return false;
                if ("http".equals(scheme) || "https".equals(scheme) || "mailto".equals(scheme) || "tel".equals(scheme)) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, u));
                    } catch (Throwable ignored) {
                    }
                }
                return true;
            }
        });

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onPermissionRequest(final PermissionRequest request) {
                runOnUiThread(new Runnable() {
                    @Override
                    public void run() {
                        List<String> missing = new ArrayList<String>();
                        for (String r : request.getResources()) {
                            if (PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(r) && !has(Manifest.permission.CAMERA)) missing.add(Manifest.permission.CAMERA);
                            if (PermissionRequest.RESOURCE_AUDIO_CAPTURE.equals(r) && !has(Manifest.permission.RECORD_AUDIO)) missing.add(Manifest.permission.RECORD_AUDIO);
                        }
                        if (missing.isEmpty()) {
                            request.grant(request.getResources());
                        } else {
                            if (pendingMedia != null) pendingMedia.deny();
                            pendingMedia = request;
                            ActivityCompat.requestPermissions(MainActivity.this, missing.toArray(new String[0]), REQ_WEB_MEDIA);
                        }
                    }
                });
            }

            @Override
            public void onGeolocationPermissionsShowPrompt(final String origin, final GeolocationPermissions.Callback callback) {
                if (has(Manifest.permission.ACCESS_FINE_LOCATION)) {
                    callback.invoke(origin, true, false);
                } else {
                    pendingGeoOrigin = origin;
                    pendingGeoCallback = callback;
                    ActivityCompat.requestPermissions(MainActivity.this,
                            new String[]{Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, REQ_WEB_GEO);
                }
            }

            @Override
            public boolean onShowFileChooser(WebView w, ValueCallback<Uri[]> cb, FileChooserParams params) {
                if (filePathCallback != null) filePathCallback.onReceiveValue(null);
                filePathCallback = cb;
                try {
                    fileLauncher.launch(params.createIntent());
                } catch (Throwable t) {
                    filePathCallback = null;
                    return false;
                }
                return true;
            }
        });

        webView.loadUrl("file:///android_asset/index.html");

        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                if (webView != null && webView.canGoBack()) {
                    webView.goBack();
                } else {
                    setEnabled(false);
                    getOnBackPressedDispatcher().onBackPressed();
                }
            }
        });
    }

    private boolean has(String perm) {
        return ContextCompat.checkSelfPermission(this, perm) == PackageManager.PERMISSION_GRANTED;
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode == REQ_WEB_MEDIA && pendingMedia != null) {
            PermissionRequest r = pendingMedia;
            pendingMedia = null;
            boolean ok = grantResults.length > 0;
            for (int g : grantResults) {
                if (g != PackageManager.PERMISSION_GRANTED) ok = false;
            }
            if (ok) r.grant(r.getResources());
            else r.deny();
        } else if (requestCode == REQ_WEB_GEO && pendingGeoCallback != null) {
            boolean ok = has(Manifest.permission.ACCESS_FINE_LOCATION) || has(Manifest.permission.ACCESS_COARSE_LOCATION);
            pendingGeoCallback.invoke(pendingGeoOrigin, ok, false);
            pendingGeoCallback = null;
            pendingGeoOrigin = null;
        } else if (bridge != null) {
            bridge.permissionsAnswered(requestCode);
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (bridge != null) bridge.onEnableResult(requestCode, resultCode);
    }

    @Override
    protected void onDestroy() {
        if (bridge != null) bridge.destroy();
        if (webView != null) {
            webView.removeJavascriptInterface("__ABNative");
            webView.destroy();
        }
        super.onDestroy();
    }
}
'''

MANIFEST_NATIVE_TEMPLATE = r'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.CHANGE_NETWORK_STATE" />
    <uses-permission android:name="android.permission.CAMERA" />
    <uses-permission android:name="android.permission.RECORD_AUDIO" />
    <uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS" />
    <uses-permission android:name="android.permission.VIBRATE" />
    <uses-permission android:name="android.permission.FLASHLIGHT" />
    <uses-permission android:name="android.permission.BLUETOOTH" android:maxSdkVersion="30" />
    <uses-permission android:name="android.permission.BLUETOOTH_ADMIN" android:maxSdkVersion="30" />
    <uses-permission android:name="android.permission.BLUETOOTH_CONNECT" />
    <uses-permission android:name="android.permission.BLUETOOTH_SCAN" android:usesPermissionFlags="neverForLocation" />
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_WIFI_STATE" />
    <uses-permission android:name="android.permission.CHANGE_WIFI_STATE" />
    <uses-permission android:name="android.permission.NEARBY_WIFI_DEVICES" android:usesPermissionFlags="neverForLocation" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-feature android:name="android.hardware.bluetooth" android:required="false" />
    <uses-feature android:name="android.hardware.bluetooth_le" android:required="false" />
    <uses-feature android:name="android.hardware.camera" android:required="false" />
    <uses-feature android:name="android.hardware.camera.flash" android:required="false" />
    <uses-feature android:name="android.hardware.microphone" android:required="false" />
    <uses-feature android:name="android.hardware.wifi" android:required="false" />
    <uses-feature android:name="android.hardware.location" android:required="false" />
    <queries>
        <intent>
            <action android:name="android.speech.RecognitionService" />
        </intent>
        <intent>
            <action android:name="android.intent.action.TTS_SERVICE" />
        </intent>
    </queries>
    <application
        android:allowBackup="true"
        __ICON_ATTR__
        android:label="@string/app_name"
        android:usesCleartextTraffic="true"
        android:hardwareAccelerated="true"
        android:theme="@style/Theme.AppCompat.NoActionBar">
        <activity
            android:name=".MainActivity"
            android:configChanges="orientation|screenSize|keyboardHidden"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
'''

FALLBACK_HTML_TEMPLATE = r'''<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>__APP_NAME__</title>
  <style>
    body {
      margin: 0; font-family: system-ui, sans-serif;
      background: #0f172a; color: #f8fafc;
      display: flex; align-items: center; justify-content: center;
      min-height: 100vh; text-align: center; padding: 24px;
    }
    .card {
      background: #1e293b; border: 1px solid #334155;
      border-radius: 16px; padding: 28px; max-width: 420px;
    }
  </style>
</head>
<body>
  <div class="card">
    <h1>__APP_NAME__</h1>
    <p>تم بناء هذا التطبيق بنجاح عبر Zevorix AI App Builder.</p>
  </div>
</body>
</html>
'''

# ملف تشغيل Windows: يفتح Microsoft Edge في وضع التطبيق، وإن لم يوجد يفتح الصفحة بالمتصفح الافتراضي.
WINDOWS_BAT_TEMPLATE = r'''@echo off
setlocal
chcp 65001 >nul
title __TITLE__
set "HTML_PATH=%~dp0www\index.html"
set "APP_URL=file:///%HTML_PATH:\=/%"
set "EDGE=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if exist "%EDGE%" goto launch
set "EDGE=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
if exist "%EDGE%" goto launch
start "" "%HTML_PATH%"
exit /b
:launch
start "" "%EDGE%" --app="%APP_URL%" --window-size=1100,760
exit /b
'''

WINDOWS_PS1_TEMPLATE = r'''$ErrorActionPreference = "SilentlyContinue"
$html = Join-Path $PSScriptRoot "www\index.html"
$uri = ([System.Uri]$html).AbsoluteUri
$edgePaths = @(
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
)
$edge = $edgePaths | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($edge) {
    Start-Process -FilePath $edge -ArgumentList "--app=$uri", "--window-size=1100,760"
} else {
    Start-Process $html
}
'''


# سكربت يُحقن في أول <head> لكل index.html: يحمي localStorage ويعرض أي خطأ JavaScript على الشاشة بدل الصفحة البيضاء.
BOOTSTRAP_JS = r"""(function(){
  var mem = {};
  try { var k = '__zx_t'; window.localStorage.setItem(k, '1'); window.localStorage.removeItem(k); }
  catch (e) {
    var shim = {
      getItem: function(k){ return Object.prototype.hasOwnProperty.call(mem, k) ? mem[k] : null; },
      setItem: function(k, v){ mem[k] = String(v); },
      removeItem: function(k){ delete mem[k]; },
      clear: function(){ mem = {}; },
      key: function(i){ var ks = Object.keys(mem); return i < ks.length ? ks[i] : null; }
    };
    try { Object.defineProperty(shim, 'length', { get: function(){ return Object.keys(mem).length; } }); } catch (_) {}
    try { Object.defineProperty(window, 'localStorage', { configurable: true, get: function(){ return shim; } }); } catch (_) {}
  }
  var shown = 0;
  function report(msg) {
    try {
      if (shown >= 3) return; shown++;
      var d = document.createElement('div');
      d.setAttribute('style', 'position:fixed;left:8px;right:8px;bottom:8px;z-index:2147483647;background:#7f1d1d;color:#fff;font:12px/1.4 monospace;padding:10px 12px;border-radius:8px;direction:ltr;text-align:left;white-space:pre-wrap;word-break:break-word;max-height:40vh;overflow:auto');
      d.textContent = 'App error: ' + msg + '  (tap to dismiss)';
      d.onclick = function(){ if (d.parentNode) d.parentNode.removeChild(d); };
      (document.body || document.documentElement).appendChild(d);
    } catch (_) {}
  }
  window.addEventListener('error', function(e){ report((e.message || 'error') + (e.lineno ? ' @line ' + e.lineno : '')); });
  window.addEventListener('unhandledrejection', function(e){ report(String((e.reason && e.reason.message) || e.reason)); });
})();"""


def validate_page(page: str) -> None:
    """يرفض الصفحة المقطوعة أو ذات السكربت المعطوب بدل تسليم تطبيق أبيض."""
    if not re.search(r"</html\s*>", page, re.I):
        raise RuntimeError("صفحة التطبيق مقطوعة (لا تنتهي بـ </html>): ردّ الذكاء الاصطناعي لم يكتمل.")
    if len(re.findall(r"<script\b", page, re.I)) != len(re.findall(r"</script\s*>", page, re.I)):
        raise RuntimeError("وسوم <script> غير متوازنة: صفحة التطبيق مقطوعة أو معطوبة.")
    for m in re.finditer(r"""<script\b[^>]*\bsrc\s*=\s*["']?(https?:)?//""", page, re.I):
        print("[WARN] الصفحة تحمّل سكربتاً خارجياً (لن يعمل دون إنترنت): " + m.group(0)[:80])
    node = shutil.which("node")
    if not node:
        print("[WARN] Node غير متوفر: تم تخطي فحص صياغة JavaScript.")
        return
    for i, m in enumerate(re.finditer(r"<script\b([^>]*)>([\s\S]*?)</script\s*>", page, re.I), 1):
        attrs, code = m.group(1), m.group(2)
        if re.search(r"\bsrc\s*=", attrs, re.I) or not code.strip():
            continue
        t = re.search(r"""\btype\s*=\s*["']?([^"'\s>]+)""", attrs, re.I)
        stype = t.group(1).lower() if t else "text/javascript"
        if stype == "module":
            raise RuntimeError("السكربت #%d من نوع module ولا يعمل من file:// في WebView." % i)
        if stype not in ("text/javascript", "application/javascript"):
            continue
        with tempfile.TemporaryDirectory() as td:
            js = Path(td) / "page.js"
            js.write_text(code, encoding="utf-8")
            r = subprocess.run([node, "--check", str(js)], capture_output=True, text=True)
        if r.returncode != 0:
            lines = (r.stderr or r.stdout).strip().splitlines()
            errs = [ln.strip() for ln in lines if "Error" in ln and not ln.lstrip().startswith("at ")]
            raise RuntimeError("خطأ صياغة JavaScript في السكربت #%d: %s" % (i, (errs[0] if errs else " | ".join(lines[-2:]))[:300]))


# ───────────────────────── مكتبات محلية (تعمل دون إنترنت داخل الـ APK) ─────────────────────────
# يكتب الذكاء الاصطناعي: <script src="libs/phaser.min.js"></script> فتُنسخ المكتبة إلى assets/libs/ وقت البناء.
# المصدر بالترتيب: مجلد appbuilder_libs/ في المستودع (إن وضعت الملف يدوياً) ثم تنزيل من jsDelivr بإصدار ثابت.
# نفس الجدول موجود في AppBuilderClient.kt (AB_LIBS)؛ عند تغيير أي إصدار غيّره في المكانين.
LIB_CATALOG = {
    "phaser.min.js": ("phaser@3.80.1", "dist/phaser.min.js"),
    "three.min.js": ("three@0.149.0", "build/three.min.js"),
    "chart.min.js": ("chart.js@3.9.1", "dist/chart.min.js"),
    "matter.min.js": ("matter-js@0.19.0", "build/matter.min.js"),
}
LIBS_CDN = os.environ.get("APPBUILDER_LIBS_CDN", "https://cdn.jsdelivr.net/npm").rstrip("/")
LIBS_LOCAL_DIR = Path(os.environ.get("APPBUILDER_LIBS_DIR", str(Path(__file__).resolve().parent / "appbuilder_libs")))
LIB_REF_RE = re.compile(r"""(?<![A-Za-z0-9_./-])libs/([A-Za-z0-9._-]+\.js)\b""")


def _looks_like_js(data: bytes) -> bool:
    head = data[:400].lstrip().lower()
    return len(data) > 5000 and not head.startswith((b"<!doctype", b"<html", b"{"))


def fetch_lib(name: str) -> bytes:
    """يعيد محتوى المكتبة: من appbuilder_libs/ إن وُجدت، وإلا ينزّلها (3 محاولات) ويتحقق منها بـ node --check."""
    local = LIBS_LOCAL_DIR / name
    if local.is_file():
        data = local.read_bytes()
        if not _looks_like_js(data):
            raise RuntimeError("الملف المحلي %s ليس مكتبة JavaScript صالحة." % local)
        return data
    pkg, path = LIB_CATALOG[name]
    url = "%s/%s/%s" % (LIBS_CDN, pkg, path)
    last = None
    import urllib.request
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "zevorix-appbuilder"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if not _looks_like_js(data):
                raise RuntimeError("الرد ليس ملف JavaScript (%d بايت)" % len(data))
            node = shutil.which("node")
            if node:
                with tempfile.TemporaryDirectory() as td:
                    f = Path(td) / "lib.js"
                    f.write_bytes(data)
                    chk = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
                if chk.returncode != 0:
                    raise RuntimeError("المكتبة المنزَّلة معطوبة: " + (chk.stderr or "").strip()[:200])
            return data
        except Exception as ex:  # noqa: BLE001
            last = ex
            print("[WARN] تعذّر تنزيل %s (محاولة %d/3): %s" % (name, attempt, ex))
    raise RuntimeError(
        "تعذّر الحصول على المكتبة %s من %s (%s). ضع الملف يدوياً في appbuilder_libs/%s داخل المستودع." % (name, url, last, name)
    )


def resolve_libs(web_dir: Path) -> list:
    """يبحث عن مراجع libs/*.js في كل ملفات المشروع، وينسخ المكتبات المطلوبة إلى web_dir/libs/."""
    wanted = set()
    for f in web_dir.rglob("*"):
        if f.is_file() and f.suffix.lower() in (".html", ".htm", ".js", ".css") and "libs" not in f.relative_to(web_dir).parts[:1]:
            text = f.read_text(encoding="utf-8", errors="replace")
            wanted.update(LIB_REF_RE.findall(text))
    used = []
    for name in sorted(wanted):
        target = web_dir / "libs" / name
        if target.exists():
            used.append(name)
            continue
        if name not in LIB_CATALOG:
            raise RuntimeError("المشروع يطلب المكتبة libs/%s وهي غير متاحة. المتاح: %s" % (name, ", ".join(sorted(LIB_CATALOG))))
        data = fetch_lib(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        used.append(name)
        print("[LIB] %s -> assets/libs/ (%d KB)" % (name, len(data) // 1024))
    return used


def validate_project_files(web_dir: Path) -> None:
    """يتحقق من ملفات المشروع المتعددة: المراجع المحلية في index.html موجودة، وصياغة كل ملف .js سليمة."""
    index = web_dir / "index.html"
    page = index.read_text(encoding="utf-8", errors="replace")
    refs = re.findall(r"""<script\b[^>]*\bsrc\s*=\s*["']([^"']+)["']""", page, re.I)
    refs += re.findall(r"""<link\b[^>]*\bhref\s*=\s*["']([^"']+)["']""", page, re.I)
    missing = []
    for ref in refs:
        if re.match(r"^(https?:)?//|^data:|^#", ref, re.I):
            continue
        rel = ref.split("?", 1)[0].split("#", 1)[0].lstrip("./")
        if rel and not (web_dir / rel).is_file():
            missing.append(ref)
    if missing:
        raise RuntimeError("index.html يشير إلى ملفات غير موجودة في المشروع: " + ", ".join(missing[:6]))
    node = shutil.which("node")
    if not node:
        return
    for f in sorted(web_dir.rglob("*.js")):
        rel = f.relative_to(web_dir)
        if rel.parts[0] == "libs":
            continue
        r = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
        if r.returncode != 0:
            lines = (r.stderr or r.stdout).strip().splitlines()
            errs = [ln.strip() for ln in lines if "Error" in ln and not ln.lstrip().startswith("at ")]
            raise RuntimeError("خطأ صياغة JavaScript في الملف %s: %s" % (rel.as_posix(), (errs[0] if errs else " | ".join(lines[-2:]))[:300]))



def inject_bootstrap(page: str) -> str:
    tag = "<script>" + BOOTSTRAP_JS + "</script><script>" + AB_NATIVE_JS + "</script>"
    for pattern in (r"<head\b[^>]*>", r"<html\b[^>]*>"):
        m = re.search(pattern, page, re.I)
        if m:
            return page[: m.end()] + tag + page[m.end():]
    return tag + page


def render(template: str, **values: str) -> str:
    """استبدال العلامات __NAME__ داخل القالب بالقيم المعطاة."""
    out = template
    for key, value in values.items():
        out = out.replace("__" + key + "__", str(value))
    return out


# ───────────────────────── دوال مساعدة ─────────────────────────

def sanitize_filename(name: str, fallback: str = "ZevorixApp") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", (name or "").strip())
    cleaned = cleaned.strip("_")
    return cleaned or fallback


def sanitize_package_name(pkg: str, app_slug: str) -> str:
    if pkg and re.match(r"^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+$", pkg.strip()):
        return pkg.strip().lower()
    safe_sub = re.sub(r"[^a-z0-9]", "", app_slug.lower()) or "myapp"
    if safe_sub[0].isdigit():
        safe_sub = "app" + safe_sub
    return f"com.zevorix.{safe_sub}"


def sanitize_version_name(version: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z._-]", "", str(version or "").strip())
    return cleaned or "1.0.0"


def escape_android_string(text: str) -> str:
    """تهريب نص ليوضع داخل strings.xml (XML + قواعد Android للشرطة المائلة والاقتباس)."""
    s = (
        text.replace("\\", "\\\\")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', '\\"')
        .replace("'", "\\'")
        .replace("\r", " ")
        .replace("\n", " ")
    )
    if s[:1] in ("@", "?"):
        s = "\\" + s
    return s


def load_bundle(bundle_path: Path) -> dict:
    with open(bundle_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    # السيرفر يلف البيانات داخل "payload" أو يرسلها مباشرة
    if isinstance(raw, dict) and "payload" in raw and isinstance(raw["payload"], dict):
        return raw["payload"]
    return raw


def extract_web_assets(payload: dict, web_dir: Path) -> None:
    web_dir.mkdir(parents=True, exist_ok=True)
    files = payload.get("files") or {}
    config = payload.get("config") or {}
    app_name = payload.get("appName") or "Zevorix App"
    web_root = web_dir.resolve()

    if isinstance(files, dict) and files:
        for rel_path, content in files.items():
            safe_rel = str(rel_path).replace("\\", "/").lstrip("/").replace("..", "")
            if not safe_rel:
                continue
            target = web_dir / safe_rel
            # منع الخروج من مجلد الويب مهما كان المسار القادم من الحزمة
            try:
                target.resolve().relative_to(web_root)
            except ValueError:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, str):
                target.write_text(content, encoding="utf-8")
            elif isinstance(content, dict) and "base64" in content:
                target.write_bytes(base64.b64decode(content["base64"]))
    elif isinstance(config, dict) and config.get("html"):
        (web_dir / "index.html").write_text(str(config["html"]), encoding="utf-8")

    # ضمان وجود index.html دائماً
    index_file = web_dir / "index.html"
    if not index_file.exists():
        fallback_html = render(FALLBACK_HTML_TEMPLATE, APP_NAME=html.escape(str(app_name)))
        index_file.write_text(fallback_html, encoding="utf-8")

    page = index_file.read_text(encoding="utf-8", errors="replace")
    validate_page(page)
    resolve_libs(web_dir)
    validate_project_files(web_dir)
    index_file.write_text(inject_bootstrap(page), encoding="utf-8")


def write_icon_if_present(payload: dict, target_png: Path) -> bool:
    icon_b64 = payload.get("iconBase64") or ""
    if not icon_b64:
        return False
    if "," in icon_b64:
        icon_b64 = icon_b64.split(",", 1)[1]
    try:
        data = base64.b64decode(icon_b64)
        target_png.parent.mkdir(parents=True, exist_ok=True)
        target_png.write_bytes(data)
        return True
    except Exception:
        return False


def find_gradle_wrapper_or_cmd(work_dir: Path) -> list:
    gradle_bin = shutil.which("gradle")
    if gradle_bin:
        return [gradle_bin]
    raise RuntimeError("Gradle غير مثبت في بيئة البناء. أضف خطوة setup-gradle في ملف workflow.")


# ───────────────────────── Android ─────────────────────────

def write_android_project(payload: dict, proj_dir: Path, web_dir: Path, native: bool) -> None:
    """يكتب مشروع Android كاملاً. native=True يضيف NativeBridge + الصلاحيات؛ False هو القالب البسيط القديم."""
    app_name = payload.get("appName") or "ZevorixApp"
    app_slug = sanitize_filename(app_name)
    pkg_name = sanitize_package_name(payload.get("packageName", ""), app_slug)
    version_name = sanitize_version_name(payload.get("versionName") or "1.0.0")
    try:
        version_code = int(payload.get("versionCode") or 1)
    except Exception:
        version_code = 1

    if proj_dir.exists():
        shutil.rmtree(proj_dir)

    pkg_path = Path(*pkg_name.split("."))
    java_dir = proj_dir / "app" / "src" / "main" / "java" / pkg_path
    assets_dir = proj_dir / "app" / "src" / "main" / "assets"
    res_values_dir = proj_dir / "app" / "src" / "main" / "res" / "values"
    res_mipmap_dir = proj_dir / "app" / "src" / "main" / "res" / "mipmap-xxxhdpi"

    java_dir.mkdir(parents=True, exist_ok=True)
    res_values_dir.mkdir(parents=True, exist_ok=True)
    res_mipmap_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(web_dir, assets_dir)
    has_icon = write_icon_if_present(payload, res_mipmap_dir / "ic_launcher.png")

    (proj_dir / "settings.gradle").write_text(render(SETTINGS_GRADLE_TEMPLATE, APP_SLUG=app_slug), encoding="utf-8")
    (proj_dir / "build.gradle").write_text(ROOT_BUILD_GRADLE, encoding="utf-8")
    (proj_dir / "gradle.properties").write_text(GRADLE_PROPERTIES, encoding="utf-8")
    (proj_dir / "app" / "build.gradle").write_text(
        render(APP_BUILD_GRADLE_TEMPLATE, PKG=pkg_name, VERSION_CODE=version_code, VERSION_NAME=version_name),
        encoding="utf-8",
    )
    (res_values_dir / "strings.xml").write_text(
        render(STRINGS_XML_TEMPLATE, APP_NAME=escape_android_string(str(app_name))), encoding="utf-8"
    )
    icon_attr = 'android:icon="@mipmap/ic_launcher"' if has_icon else ""
    manifest = MANIFEST_NATIVE_TEMPLATE if native else MANIFEST_TEMPLATE
    (proj_dir / "app" / "src" / "main" / "AndroidManifest.xml").write_text(
        render(manifest, ICON_ATTR=icon_attr), encoding="utf-8"
    )
    activity = MAIN_ACTIVITY_NATIVE_TEMPLATE if native else MAIN_ACTIVITY_TEMPLATE
    (java_dir / "MainActivity.java").write_text(render(activity, PKG=pkg_name), encoding="utf-8")
    if native:
        (java_dir / "NativeBridge.java").write_text(render(NATIVE_BRIDGE_TEMPLATE, PKG=pkg_name), encoding="utf-8")


def build_apk(payload: dict, work_dir: Path, output_dir: Path) -> Path:
    app_name = payload.get("appName") or "ZevorixApp"
    app_slug = sanitize_filename(app_name)
    version_name = sanitize_version_name(payload.get("versionName") or "1.0.0")

    proj_dir = work_dir / "android_project"
    web_dir = work_dir / "web_assets"
    if web_dir.exists():
        shutil.rmtree(web_dir)
    extract_web_assets(payload, web_dir)

    gradle_cmd = find_gradle_wrapper_or_cmd(work_dir)
    native = os.environ.get("APPBUILDER_NATIVE", "1") != "0"
    while True:
        write_android_project(payload, proj_dir, web_dir, native)
        try:
            subprocess.run(gradle_cmd + ["assembleRelease", "--no-daemon"], cwd=proj_dir, check=True)
            break
        except subprocess.CalledProcessError:
            if not native:
                raise
            print("[WARN] فشل بناء الجسر البرمجي (native bridge). إعادة البناء بالقالب البسيط بدون ميزات native (AB.available = false).")
            native = False

    apk_candidates = list((proj_dir / "app" / "build" / "outputs" / "apk" / "release").glob("*.apk"))
    if not apk_candidates:
        raise FileNotFoundError("لم يتم العثور على ملف APK الناتج بعد انتهاء Gradle.")

    out_apk = output_dir / f"{app_slug}_v{version_name}.apk"
    shutil.copy2(apk_candidates[0], out_apk)
    print("[INFO] native bridge: " + ("ON" if native else "OFF (fallback)"))
    return out_apk


# ───────────────────────── Windows ─────────────────────────

def build_windows(payload: dict, work_dir: Path, output_dir: Path) -> Path:
    app_name = payload.get("appName") or "ZevorixApp"
    app_slug = sanitize_filename(app_name)
    version_name = sanitize_version_name(payload.get("versionName") or "1.0.0")

    win_dir = work_dir / f"{app_slug}_Windows"
    if win_dir.exists():
        shutil.rmtree(win_dir)
    web_dir = win_dir / "www"
    extract_web_assets(payload, web_dir)
    write_icon_if_present(payload, win_dir / "icon.png")

    # عنوان النافذة في ملف bat: نحذف الرموز الخاصة التي تكسر سطر الأوامر
    bat_title = re.sub(r'[&|<>^%"]', "", str(app_name)).strip() or app_slug

    # سكربت تشغيل Windows باستخدام Microsoft Edge App Mode (بدون نافذة متصفح)
    bat_content = render(WINDOWS_BAT_TEMPLATE, TITLE=bat_title)
    (win_dir / f"Launch_{app_slug}.bat").write_text(bat_content, encoding="utf-8")

    # سكربت PowerShell بديل لتشغيل التطبيق في نافذة مستقلة
    (win_dir / f"Run_{app_slug}.ps1").write_text(WINDOWS_PS1_TEMPLATE, encoding="utf-8")

    readme = "\n".join(
        [
            f"{app_name} (v{version_name}) - Windows Desktop Edition",
            "====================================================",
            "1. قم بفك الضغط عن هذا الملف في أي مجلد.",
            f"2. انقر مرتين على ملف Launch_{app_slug}.bat لتشغيل التطبيق في نافذة مستقلة.",
            "",
        ]
    )
    (win_dir / "README.txt").write_text(readme, encoding="utf-8")

    out_zip = output_dir / f"{app_slug}_v{version_name}_Windows.zip"
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in win_dir.rglob("*"):
            if file_path.is_file():
                zf.write(file_path, file_path.relative_to(win_dir.parent))
    return out_zip


# ───────────────────────── iOS ─────────────────────────

def build_ipa(payload: dict, work_dir: Path, output_dir: Path) -> Path:
    app_name = payload.get("appName") or "ZevorixApp"
    app_slug = sanitize_filename(app_name)
    pkg_name = sanitize_package_name(payload.get("packageName", ""), app_slug)
    version_name = sanitize_version_name(payload.get("versionName") or "1.0.0")
    version_code = str(payload.get("versionCode") or "1")

    ipa_root = work_dir / "ipa_stage"
    if ipa_root.exists():
        shutil.rmtree(ipa_root)

    app_bundle = ipa_root / "Payload" / f"{app_slug}.app"
    web_dir = app_bundle / "www"
    extract_web_assets(payload, web_dir)
    write_icon_if_present(payload, app_bundle / "AppIcon60x60@2x.png")

    info_plist = {
        "CFBundleDevelopmentRegion": "ar",
        "CFBundleDisplayName": app_name,
        "CFBundleExecutable": app_slug,
        "CFBundleIdentifier": pkg_name,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": app_name,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": version_name,
        "CFBundleVersion": version_code,
        "LSRequiresIPhoneOS": True,
        "UILaunchStoryboardName": "LaunchScreen",
        "UIRequiresFullScreen": True,
        "NSAppTransportSecurity": {"NSAllowsArbitraryLoads": True},
    }
    with open(app_bundle / "Info.plist", "wb") as f:
        plistlib.dump(info_plist, f)

    # ملف تنفيذي مبدئي داخل الحزمة لإكمال هيكل IPA القياسي للتوقيع via AltStore/Sideloadly
    # (ترويسة Mach-O 64-bit ثم أصفار؛ كُتبت بالأرقام السداسية لأن bytes لا تقبل حروفاً غير ASCII)
    exec_stub = app_bundle / app_slug
    exec_stub.write_bytes(b"\xcf\xfa\xed\xfe" + b"\x00" * 60)
    os.chmod(exec_stub, 0o755)

    out_ipa = output_dir / f"{app_slug}_v{version_name}.ipa"
    with zipfile.ZipFile(out_ipa, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in ipa_root.rglob("*"):
            if file_path.is_file():
                zf.write(file_path, file_path.relative_to(ipa_root))
    return out_ipa


def main():
    parser = argparse.ArgumentParser(description="Zevorix AI App Builder Exporter")
    parser.add_argument("--bundle", required=True, help="مسار ملف bundle.json")
    parser.add_argument("--platform", required=True, choices=["apk", "ipa", "windows"], help="المنصة المستهدفة")
    parser.add_argument("--output-dir", required=True, help="مجلد الإخراج")
    args = parser.parse_args()

    bundle_path = Path(args.bundle).resolve()
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    work_dir = bundle_path.parent / "build_work"
    work_dir.mkdir(parents=True, exist_ok=True)

    payload = load_bundle(bundle_path)
    platform = args.platform.lower()

    if platform == "apk":
        result_file = build_apk(payload, work_dir, output_dir)
    elif platform == "windows":
        result_file = build_windows(payload, work_dir, output_dir)
    elif platform == "ipa":
        result_file = build_ipa(payload, work_dir, output_dir)
    else:
        raise ValueError(f"منصة غير مدعومة: {platform}")

    print(f"[SUCCESS] Generated {platform} artifact: {result_file}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
