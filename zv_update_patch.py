# ZV-UPDATE V1: the architecture workshop loads a signed page update when one is installed.
# Imported at the end of webview_encryption_patch.py, so Build.yml needs no edit.
import base64
import re

PKG = "app/src/main/java/com/zevorix/assistant/"
PAGE = "architecture_lab.html"

key = open("zv_update_pub.txt", encoding="ascii").read().strip()
if len(base64.b64decode(key, validate=True)) != 91:
    raise SystemExit("zv_update: bad public key")

path = PKG + "ArchitectureActivity.kt"
s = open(path, encoding="utf-8").read()
if "ZvUpdateClient" not in s:
    update = ('com.zevorix.assistant.ZvUpdateClient.page(java.io.File(filesDir, "zv_update/" + '
              'packageManager.getPackageInfo(packageName, 0).lastUpdateTime), "%s", "%s")' % (PAGE, key))
    encrypted = 'decryptAsset("%s"), "text/html"' % PAGE
    plain = 'webView.loadUrl("file:///android_asset/%s")' % PAGE
    if s.count(encrypted) == 1:
        s = s.replace(encrypted, '%s ?: decryptAsset("%s"), "text/html"' % (update, PAGE))
    elif s.count(plain) == 1:
        s = s.replace(plain, 'val updated = %s\n        if (updated == null) %s\n        else webView.loadDataWithBaseURL('
                      '"file:///android_asset/", updated, "text/html", "UTF-8", null)' % (update, plain))
    else:
        raise SystemExit("zv_update: load line not found")
    open(path, "w", encoding="utf-8", newline="\n").write(s)

for name in ("ZvUpdate.java", "ZvUpdateClient.java"):
    code = open(name, encoding="utf-8").read()
    open(PKG + name, "w", encoding="utf-8", newline="\n").write("package com.zevorix.assistant;\n\n" + code)
print(">> Signed update wired to the architecture workshop.")
