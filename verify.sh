#!/usr/bin/env bash
# Full verification with the real libraries. Needs python3, node, java and network access for pip.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
tmp="$(mktemp -d)"
python3 -m venv "$tmp/venv"
. "$tmp/venv/bin/activate"
pip install -q -r requirements-verify.txt
python assemble_test.py
node --test billing_core.test.js code_agent.test.js license_restore.test.js site_deploy.test.js zv_parsers.test.js dev_budget.test.js request_log.test.js dev_agent.test.js dev_server.test.js dev_pipeline.test.js zv_update.test.js zv_signer.test.js zv_client.test.js zv_browser.test.js zv_browser_routes.test.js zv_live_labs.test.js
python assemble.py --out "$tmp/a"
python assemble.py --out "$tmp/b"
python - "$tmp" <<'PY'
import json, sys
a, b = (json.load(open(f"{sys.argv[1]}/{n}/report.json"))["app_files"] for n in "ab")
diff = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
print(f"files: {len(a)}, differing: {diff}")
sys.exit(1 if diff else 0)
PY
(cat ZvCommandsTest.java; sed '/^import/d;s/^public final class ZvCommands /final class ZvCommands /' ZvCommands.java) > /tmp/ZvCmd.body
(grep '^import' ZvCommands.java; sed 's/^public final class ZvCommandsTest /final class ZvCommandsTest /' /tmp/ZvCmd.body) > /tmp/ZvCmdRun.java
java /tmp/ZvCmdRun.java
