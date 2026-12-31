#!/usr/bin/env python3
# ZV-VOICE-CIRCUIT V1: the Live conversation can ask the circuit agent to build a circuit and hear the result.
# Run after voice_approval_patch.py. Safe to run twice.
import glob
MARK = "ZV-VOICE-CIRCUIT V1"

def one(pat, needle):
    hits = [p for p in glob.glob(pat, recursive=True) if needle in open(p, encoding="utf-8").read()]
    if len(hits) != 1:
        raise SystemExit("%s: %r found in %d files" % (MARK, needle[:50], len(hits)))
    return hits[0]

def edit(path, old, new):
    s = open(path, encoding="utf-8").read()
    if MARK in s and new in s:
        return
    if s.count(old) != 1:
        raise SystemExit("%s: %s: anchor %r found %d times" % (MARK, path, old[:50], s.count(old)))
    open(path, "w", encoding="utf-8", newline="\n").write(s.replace(old, new))

# server: declare the tool (redeploy index.js after this)
a = "const PHONE_TOOLS = [\n"
edit("index.js", a, a + "  // " + MARK + "\n  fn('build_circuit', 'Open the electronics workshop and let its agent build a circuit. Takes minutes; tell the user you started, then report the result.', { goal: { type: 'STRING' } }),\n")

page = one("**/assets/circuit_sim.html", "async function run()")
a = "    show(log, before);\n  }\n"
edit(page, a, '    show(log, before);\n    window.__zvReport = log.slice(-4).join("\\n"); /* ' + MARK + ' */\n  }\n')

act = one("app/src/main/java/**/*.kt", "class CircuitSimulatorActivity")
edit(act, "wv.loadUrl(PAGE_URL)", '''wv.loadUrl(PAGE_URL)
        // ''' + MARK + '''
        intent.getStringExtra("zv_goal")?.let { goal ->
            val js = "(function(){var a=document.getElementById('aiText');if(!a||!window.Android)return 0;" +
                "var b=[].slice.call(document.querySelectorAll('button')).filter(function(x){return /وكيل|Agent/.test(x.textContent)})[0];" +
                "if(!b)return 0;window.__zvReport='';a.value=" + org.json.JSONObject.quote(goal) + ";b.click();" +
                "var s=document.querySelector('#zvCircuitAgentPanel button');if(!s)return 0;s.click();return 1})()"
            var tries = 0
            var started = false
            fun poll() {
                if (++tries > 180) { zvDone?.invoke("The workshop did not finish in time."); zvDone = null; return }
                wv.evaluateJavascript(if (started) "window.__zvReport||''" else js) { r ->
                    val v = org.json.JSONTokener(r).nextValue().toString()
                    if (!started) started = v == "1"
                    if (started && tries > 1 && v.length > 1) { zvDone?.invoke(v); zvDone = null }
                    else wv.postDelayed({ poll() }, 5000L)
                }
            }
            wv.postDelayed({ poll() }, 3000L)
        }''')
edit(act, "class CircuitSimulatorActivity : ComponentActivity() {\n",
     "class CircuitSimulatorActivity : ComponentActivity() {\n    companion object { @Volatile var zvDone: ((String) -> Unit)? = null }\n") if "companion object {\n        private const val PAGE_PREFIX" not in open(act, encoding="utf-8").read() else edit(act,
     "        private const val PAGE_PREFIX", "        @Volatile var zvDone: ((String) -> Unit)? = null\n        private const val PAGE_PREFIX")

pkg = [l for l in open(act, encoding="utf-8").read().split("\n") if l.startswith("package ")][0].split()[1]
control = one("app/src/main/java/**/ZvControlService.kt", "fun handle(msg: JSONObject")
a = "            } else {\n                service.run(name,"
edit(control, a, '''            } else if (name == "build_circuit") { // ''' + MARK + '''
                val screen = ''' + pkg + '''.CircuitSimulatorActivity::class.java
                ''' + pkg + '''.CircuitSimulatorActivity.zvDone = send
                service.startActivity(Intent(service, screen).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
                    .putExtra("zv_goal", msg.optJSONObject("args")?.optString("goal").orEmpty().take(300)))
            } else {
                service.run(name,''')
print(">> %s applied" % MARK)
