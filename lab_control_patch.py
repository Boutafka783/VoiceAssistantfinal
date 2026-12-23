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
        val find = if (lab == "security") {
            // Read-only scans of this phone and its own network; the model passes device, wifi or network.
            val id = when (goal.trim().lowercase()) { "wifi" -> "wifi-btn"; "network" -> "net-btn"; else -> "scan-btn" }
            "var i={},b=document.getElementById('" + id + "');if(b&&!b.onclick)b=null;"
        } else if (lab == "circuit")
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
    '                if (lab == "code") openCode(ctx, args.optString("goal"), args.optString("board"))\n'
    '                else if (lab == "appbuilder") openBuilder(ctx, args.optString("goal"), args.optString("name"))\n'
    '                else if (lab == "video") openVideo(ctx, args.optString("goal"))\n'
    '                else if (lab == "browser") openBrowser(ctx, args.optString("goal"))\n'
    '                else {\n'
    '                    val opened = openLab(ctx, lab)\n'
    '                    if (JSONObject(opened).optBoolean("ok")) LabStateRegistry.runAgent(lab, args.optString("goal"), labs) else opened\n'
    '                }\n'
    '            }\n')
run = swap(run, '            "generate_image" -> tr(lang, ',
    '            "lab_task" -> tr(lang, "تشغيل الورشة على هذا الهدف؟ قد يستهلك نقاطاً، وفي ورشة الكود يستبدل الكود الحالي.\\n", "Run the lab on this goal? It may use points; Code Studio replaces the current code.\\n") + t.args.optString("goal")\n'
    '            "generate_image" -> tr(lang, ')
run = swap(run, "    private fun openApp(ctx: Context, name: String): String {",
    '''    /** Code Studio is a native screen: it receives the project description and writes + compiles it. */
    private fun openCode(ctx: Context, goal: String, board: String): String {
        for (pkg in packages) {
            val c = try { Class.forName("$pkg.CodeStudioActivity") } catch (e: ClassNotFoundException) { null } ?: continue
            val i = Intent(ctx, c).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra("zv_goal", goal)
            if (board.isNotBlank()) i.putExtra("board", board)
            ctx.startActivity(i)
            return json(true, "Code Studio is writing and compiling the code on screen; not finished yet, nothing flashed")
        }
        return json(false, "Code Studio is not available in this build")
    }

    /** App Builder is a native screen: it receives the description and writes the app files. */
    private fun openBuilder(ctx: Context, goal: String, name: String): String {
        for (pkg in packages) {
            val c = try { Class.forName("$pkg.AppBuilderActivity") } catch (e: ClassNotFoundException) { null } ?: continue
            ctx.startActivity(Intent(ctx, c).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                .putExtra("zv_goal", goal).putExtra("zv_name", name))
            return json(true, "App Builder is writing the app files on screen; not finished yet, no APK built")
        }
        return json(false, "App Builder is not available in this build")
    }

    /** Video Studio opens its AI dialog with the description filled in; the user starts the generation. */
    private fun openVideo(ctx: Context, goal: String): String {
        for (pkg in packages) {
            val c = try { Class.forName("$pkg.VideoStudioActivity") } catch (e: ClassNotFoundException) { null } ?: continue
            ctx.startActivity(Intent(ctx, c).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra("zv_goal", goal))
            return json(true, "Video Studio is open with the description filled in; the user must press generate")
        }
        return json(false, "Video Studio is not available in this build")
    }

    /** The in-app browser opens an address, or searches for the text. The agent cannot read the page. */
    private fun openBrowser(ctx: Context, goal: String): String {
        for (pkg in packages) {
            val c = try { Class.forName("$pkg.BrowserActivity") } catch (e: ClassNotFoundException) { null } ?: continue
            ctx.startActivity(Intent(ctx, c).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK).putExtra("url", goal))
            return json(true, "the in-app browser is open on it; you cannot see the page content")
        }
        return json(false, "the browser is not available in this build")
    }

    private fun openApp(ctx: Context, name: String): String {''')
open(REG, "w", encoding="utf-8", newline="\n").write(reg)
open(RUN, "w", encoding="utf-8", newline="\n").write(run)
print(">> LAB CONTROL V1 applied")
