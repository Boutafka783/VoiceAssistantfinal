# ZV-UPDATE V2: every workshop loads its own signed update (page, .js, .css) when one is installed.
# Imported by the last build step, so Build.yml needs no edit and no later patch sees these lines.
import base64

PKG = "app/src/main/java/com/zevorix/assistant/"

key = open("zv_update_pub.txt", encoding="ascii").read().strip()
if len(base64.b64decode(key, validate=True)) != 91:
    raise SystemExit("zv_update: bad public key")


def call(lab, page, apk):
    return ('com.zevorix.assistant.ZvUpdateClient.page(java.io.File(filesDir, "zv_update/" + '
            'packageManager.getPackageInfo(packageName, 0).lastUpdateTime), "%s", "%s", %s, "%s")' % (lab, page, apk, key))


def asset(page):
    return 'assets.open("%s").bufferedReader().use { it.readText() }' % page


def wire(activity, lab, page, view="", url=""):
    path = PKG + activity + ".kt"
    s = open(path, encoding="utf-8").read()
    if "ZvUpdateClient" in s:
        return
    encrypted = 'decryptAsset("%s"), "text/html"' % page
    robot = 'web.loadDataWithBaseURL("https://appassets.local/", loadHtml(),'
    plain = "%s.loadUrl(%s)" % (view, url)
    if s.count(encrypted) == 1:
        apk = 'decryptAsset("%s")' % page
        s = s.replace(encrypted, '%s.let { apk -> %s ?: apk }, "text/html"' % (apk, call(lab, page, "apk")))
    elif lab == "robot" and s.count(robot) == 1:
        s = s.replace(robot, 'web.loadDataWithBaseURL("https://appassets.local/", loadHtml().let { apk -> %s ?: apk },'
                      % call(lab, page, "apk"))
    elif view and s.count(plain) == 1:
        s = s.replace(plain, 'val zvPage = %s\n        if (zvPage == null) %s\n        else %s.loadDataWithBaseURL(%s, zvPage, '
                      '"text/html", "UTF-8", null)' % (call(lab, page, asset(page)), plain, view, url))
    else:
        raise SystemExit("zv_update: load line not found in " + activity)
    open(path, "w", encoding="utf-8", newline="\n").write(s)


wire("ArchitectureActivity", "arch", "architecture_lab.html", "webView", '"file:///android_asset/architecture_lab.html"')
wire("MechSimulatorActivity", "mech", "mech_sim.html", "wv", '"file:///android_asset/mech_sim.html"')
wire("FlightSimActivity", "flight", "flight_sim.html", "webView", '"file:///android_asset/flight_sim.html"')
wire("RobotStudioActivity", "robot", "robot_studio.html")
wire("CircuitSimulatorActivity", "circuit", "circuit_sim.html", "wv", "PAGE_URL")

for name in ("ZvUpdate.java", "ZvUpdateClient.java"):
    code = open(name, encoding="utf-8").read()
    open(PKG + name, "w", encoding="utf-8", newline="\n").write("package com.zevorix.assistant;\n\n" + code)
print(">> Signed updates wired to all workshops.")
