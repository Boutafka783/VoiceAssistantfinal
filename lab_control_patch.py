#!/usr/bin/env python3
"""LAB CONTROL V1: the app agent opens a design lab and starts its agent on a goal.
Run after agent_core_patch.py and labs_state_patch.py. Safe to run twice."""
import glob, sys

def one(name):
    p = [x for x in glob.glob("**/com/zevorix/assistant/data/" + name, recursive=True) if "src" in x]
    if len(p) != 1: sys.exit("lab_control_patch: %s -> %d files" % (name, len(p)))
    return p[0]

def swap(text, old, new):
    if text.count(old) != 1: sys.exit("lab_control_patch: anchor not found once: " + old.strip())
    return text.replace(old, new)

REG, RUN = one("LabStateRegistry.kt"), one("AgentRunner.kt")
reg = open(REG, encoding="utf-8").read()
run = open(RUN, encoding="utf-8").read()
if "fun runAgent(" in reg:
    sys.exit(0)

FUN = '''    /** Types [goal] into the freshly opened lab and presses its agent button. */
    suspend fun runAgent(lab: String, goal: String, labs: Map<String, String>): String {
        val cls = labs[lab] ?: return err("unknown lab")
        // circuit has its own agent button; mech, arch, flight and robot share the zvAgentBox panel.
        val find = if (lab == "circuit")
            "var i=document.getElementById('aiText'),b=document.getElementById('btnAgent');"
        else
            "var x=document.getElementById('zvAgentBox'),i=document.getElementById('zvAgentGoal')," +
                "b=x&&x.querySelector('button');if(x)x.style.display='block';"
        val js = "(function(){" + find + "if(!i||!b||b.disabled)return 'wait';i.value=" +
            JSONObject.quote(goal) + ";b.click();return 'started';})()"
        delay(1200)   // let the new Activity replace an older one in [open]
        for (attempt in 0 until 30) {
            val wv = open[cls]?.get()?.window?.decorView?.let { findWebView(it) }
            if (wv != null && evalJs(wv, js)?.contains("started") == true) {
                return JSONObject().put("ok", true)
                    .put("info", "the lab agent started and is working on screen; it is not finished yet").toString()
            }
            delay(300)
        }
        return err("the lab agent did not start")
    }

'''
reg = swap(reg, "    /** [labs] maps the lab name", FUN + "    /** [labs] maps the lab name")

run = swap(run, '            "read_lab" -> LabStateRegistry.read(args.optString("lab"), labs)\n',
    '            "read_lab" -> LabStateRegistry.read(args.optString("lab"), labs)\n'
    '            "lab_task" -> {\n'
    '                val lab = args.optString("lab")\n'
    '                val opened = openLab(ctx, lab)\n'
    '                if (JSONObject(opened).optBoolean("ok")) LabStateRegistry.runAgent(lab, args.optString("goal"), labs) else opened\n'
    '            }\n')
run = swap(run, '            "generate_image" -> tr(lang, ',
    '            "lab_task" -> tr(lang, "تشغيل وكيل الورشة على هذا الهدف؟ يستهلك نقاطاً.\\n", "Run the lab agent on this goal? It uses points.\\n") + t.args.optString("goal")\n'
    '            "generate_image" -> tr(lang, ')
open(REG, "w", encoding="utf-8", newline="\n").write(reg)
open(RUN, "w", encoding="utf-8", newline="\n").write(run)
print(">> LAB CONTROL V1 applied")
