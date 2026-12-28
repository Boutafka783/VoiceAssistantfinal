#!/usr/bin/env python3
"""ZV-CSP: blocks WebSocket/fetch in lab pages. Run before webview_encryption_patch.py. Safe to run twice.
CircuitSimulator is left out on purpose: it has user-entered gateway connections."""
import re, sys
from pathlib import Path

META = '<meta http-equiv="Content-Security-Policy" content="connect-src data: blob:"><!-- ZV-CSP -->'
ASSETS = Path("app/src/main/assets")
out = {}
for f in [ASSETS / n for n in ("mech_sim.html", "architecture_lab.html", "flight_sim.html")] + [Path("robot_lab.html")]:
    s = f.read_text(encoding="utf-8")
    if "ZV-CSP" in s:
        continue
    s, n = re.subn(r"<head(\s[^>]*)?>", lambda m: m[0] + "\n" + META, s, count=1, flags=re.I)
    if n != 1:
        sys.exit("csp_patch: no <head> in %s" % f)
    out[f] = s
for f, s in out.items():
    f.write_text(s, encoding="utf-8", newline="\n")
print(">> CSP applied")
