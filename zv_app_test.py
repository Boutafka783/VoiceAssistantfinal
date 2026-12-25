#!/usr/bin/env python3
"""ZV-APPTEST V1: runs inside the user's GitHub Actions emulator.
Installs the APK, launches it, follows zevorix-test.json and writes zv-test/.
The plan is data written by the model: only the step kinds below are executed.
Always exits 0; the verdict is in zv-test/report.json."""
import glob
import json
import os
import re
import shlex
import subprocess
import time
import xml.etree.ElementTree as ET

OUT = "zv-test"


def adb(*args, binary=False):
    r = subprocess.run(["adb", *args], capture_output=True, timeout=180)
    if binary:
        return r.stdout
    return (r.stdout + r.stderr).decode("utf-8", "replace")


def shot(name):
    with open(os.path.join(OUT, name), "wb") as f:
        f.write(adb("exec-out", "screencap", "-p", binary=True))


def screen():
    adb("shell", "rm", "-f", "/sdcard/zv.xml")
    adb("shell", "uiautomator", "dump", "/sdcard/zv.xml")
    try:
        return list(ET.fromstring(adb("exec-out", "cat", "/sdcard/zv.xml", binary=True)).iter("node"))
    except ET.ParseError:
        return []


def find(text):
    want = text.strip().lower()
    nodes = screen()
    for exact in (True, False):
        for n in nodes:
            for value in (n.get("text", ""), n.get("content-desc", "")):
                have = value.strip().lower()
                if have and (have == want if exact else want in have):
                    return n
    return None


def run_step(step):
    """Returns (ok, note)."""
    if not isinstance(step, dict):
        return False, "bad step"
    if "tap" in step:
        node = find(str(step["tap"]))
        if node is None:
            return False, "not on screen"
        x1, y1, x2, y2 = map(int, re.findall(r"-?\d+", node.get("bounds", "")))
        adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
    elif "type" in step:
        text = str(step["type"])[:200]
        if not text.isascii():
            return True, "skipped: the emulator can type ASCII only"
        adb("shell", "input", "text", shlex.quote(text.replace(" ", "%s")))
    elif "expect" in step:
        if find(str(step["expect"])) is None:
            return False, "not on screen"
    elif "back" in step:
        adb("shell", "input", "keyevent", "4")
    elif "wait" in step:
        time.sleep(min(max(float(step["wait"]), 0), 10))
    else:
        return False, "unknown step"
    return True, ""


def crash_of(package):
    log = adb("logcat", "-b", "crash", "-d")
    return log[-4000:] if package in log else ""


def test(report):
    apk = sorted(glob.glob("zv-apk/**/*.apk", recursive=True))[0]
    aapt = sorted(glob.glob(os.environ["ANDROID_HOME"] + "/build-tools/*/aapt"))[-1]
    badging = subprocess.run([aapt, "dump", "badging", apk], capture_output=True, text=True).stdout
    package = re.search(r"package: name='([A-Za-z0-9_.]+)'", badging).group(1)
    report["package"] = package
    installed = adb("install", "-r", "-g", apk)
    if "Success" not in installed:
        report["crash"] = "install failed: " + installed[-1000:]
        return
    adb("logcat", "-c")
    adb("shell", "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1")
    time.sleep(8)
    shot("shot-0.png")
    report["crash"] = crash_of(package)
    if report["crash"] or not adb("shell", "pidof", package).strip():
        report["crash"] = report["crash"] or "the app is not running after launch"
        return

    try:
        with open("zevorix-test.json", encoding="utf-8") as f:
            steps = json.load(f)
        assert isinstance(steps, list)
    except (OSError, ValueError, AssertionError):
        steps = []
        report["note"] = "no valid zevorix-test.json: only the launch was tested"

    for i, step in enumerate(steps[:15], 1):
        try:
            ok, note = run_step(step)
        except (ValueError, TypeError) as e:
            ok, note = False, str(e)[:100]
        time.sleep(1.5)
        report["steps"].append({"step": step, "ok": ok, "note": note})
        report["crash"] = crash_of(package)
        if not ok or report["crash"]:
            shot("shot-%d.png" % i)
            return
    if report["steps"]:
        shot("shot-%d.png" % len(report["steps"]))


def main():
    os.makedirs(OUT, exist_ok=True)
    report = {"ran": True, "passed": False, "steps": [], "crash": ""}
    try:
        test(report)
        report["passed"] = not report["crash"] and all(s["ok"] for s in report["steps"])
    except Exception as e:  # emulator trouble is not an app failure
        report["ran"] = False
        report["note"] = "test could not run: %s" % str(e)[:300]
    with open(os.path.join(OUT, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
