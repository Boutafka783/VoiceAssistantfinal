#!/usr/bin/env python3
"""AGENT V1: وضع الوكيل لورشة الدوائر. يُشغَّل بعد circuit_patch.py و proteus_patch.py."""
import glob, sys

def one(pattern):
    p = glob.glob(pattern, recursive=True)
    if len(p) != 1: sys.exit("circuit_agent_patch: %s -> %d ملف" % (pattern, len(p)))
    return p[0]

def read(p):
    with open(p, encoding="utf-8") as f: return f.read()

def swap(text, old, new, label):
    if text.count(old) != 1: sys.exit("circuit_agent_patch: لم أجد موضع %s (%d)" % (label, text.count(old)))
    return text.replace(old, new)

JS = r'''<script>
/* AGENT V1 */
(function () {
  var MAX = 8, LIMIT = 18000, running = false, stop = false;
  var ref = document.getElementById("btnCode");
  if (!ref) return;
  var btn = document.createElement("button");
  btn.id = "btnAgent"; btn.className = "code";
  function label() { btn.textContent = running ? t("إيقاف ⏹", "Stop ⏹") : t("وكيل 🤖", "Agent 🤖"); }
  label(); ref.parentNode.insertBefore(btn, ref.nextSibling);
  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  /* قياس لمدة 3 ثوانٍ: أدنى وأعلى تيار لكل عنصر وعدد مرات التشغيل/الإطفاء */
  async function measure() {
    var m = {}, warn = [];
    for (var i = 0; i < 60; i++) {
      recompute();
      if (sim && sim.ok) {
        comps.forEach(function (c) {
          var I = sim.I[c.id], V = sim.V[c.id];
          if (typeof I !== "number") return;
          var r = m[c.id] || (m[c.id] = { Imin: I, Imax: I, V: 0, toggles: 0, on: null });
          r.Imin = Math.min(r.Imin, I); r.Imax = Math.max(r.Imax, I); r.V = +(+V).toFixed(3);
          var on = Math.abs(I) > 0.001;
          if (r.on !== null && on !== r.on) r.toggles++;
          r.on = on;
        });
        warn = (sim.warnings || []).map(function (w) { return w.k; });
      } else warn = [sim ? sim.reason : "nosim"];
      await sleep(50);
    }
    Object.keys(m).forEach(function (k) { var r = m[k]; delete r.on; r.Imin = +r.Imin.toFixed(5); r.Imax = +r.Imax.toFixed(5); });
    return { seconds: 3, parts: m, warnings: warn };
  }
  /* AGENT V2: كتالوج مختار حسب الهدف + تعديلات جزئية */
  var BASE = "battery,ac_source,signal_gen,resistor,potentiometer,ldr,thermistor,capacitor,inductor,diode,zener,led,rgb_led,bulb,buzzer,speaker,motor,switch,relay,fuse,transistor,transistor_pnp,mosfet_n,opamp,timer555,lm386,reg7805,lm317,gate_and,gate_or,gate_not,gate_nand,gate_xor,arduino".split(",");
  var SYN = { "حساس":"sensor","مستشعر":"sensor","حرار":"temp therm lm35 ds18 dht ntc","رطوب":"humid moist dht soil","ترب":"soil","مسافة":"distance ultrasonic hc_sr04","حركة":"pir motion","ضوء":"light ldr photo","إضاءة":"light led ldr","غاز":"gas mq","دخان":"smoke mq","ماء":"water pump","مطر":"rain","شاشة":"lcd oled display","محرك":"motor driver l298 l293","سيرفو":"servo","خطوي":"stepper","بلوتوث":"bluetooth hc05","واي فاي":"wifi esp","إنذار":"buzzer siren","صوت":"audio mic speaker sound","مؤقت":"555 timer","عداد":"counter 4017","منظم":"regulator 78 lm317","شحن":"charger tp4056","شمس":"solar","لمس":"touch ttp223","مغناط":"hall reed a3144","ريموت":"ir tsop remote","ساعة":"rtc ds3231","وزن":"load hx711","تيار":"current acs712","اردوينو":"arduino","أردوينو":"arduino","كاشف":"detector sensor","مروحة":"fan motor" };
  /* CALC V1: حاسبات يصنعها الوكيل. المعادلة تُحلَّل يدوياً ولا تُنفَّذ ككود */
  var CKEY = "zv_calcs_v1", FN = { sqrt: Math.sqrt, ln: Math.log, log10: Math.log10, exp: Math.exp, abs: Math.abs };
  function calcEval(expr, vars) {
    var tk = String(expr).match(/\d+(\.\d+)?([eE][+-]?\d+)?|[A-Za-z_]\w*|\S/g) || [], i = 0;
    function need(x) { if (tk[i++] !== x) throw new Error("syntax"); }
    function sum() { var v = prod(); while (tk[i] === "+" || tk[i] === "-") v = tk[i++] === "+" ? v + prod() : v - prod(); return v; }
    function prod() { var v = unary(); while (tk[i] === "*" || tk[i] === "/") v = tk[i++] === "*" ? v * unary() : v / unary(); return v; }
    function unary() { if (tk[i] === "-") { i++; return -unary(); } var v = atom(); if (tk[i] === "^") { i++; v = Math.pow(v, unary()); } return v; }
    function atom() {
      var x = tk[i++], v;
      if (x === "(") { v = sum(); need(")"); return v; }
      if (/^\d/.test(x || "")) return parseFloat(x);
      if (Object.prototype.hasOwnProperty.call(FN, x)) { need("("); v = sum(); need(")"); return FN[x](v); }
      if (x === "pi") return Math.PI;
      if (Object.prototype.hasOwnProperty.call(vars, x)) return vars[x];
      throw new Error("unknown " + x);
    }
    var r = sum(); if (i < tk.length) throw new Error("syntax"); return r;
  }
  function calcLoad() { try { var a = JSON.parse(localStorage.getItem(CKEY)); return Array.isArray(a) ? a : []; } catch (e) { return []; } }
  function calcStore(a) { try { localStorage.setItem(CKEY, JSON.stringify(a)); return true; } catch (e) { return false; } }
  /* يعيد نص الخطأ، أو فارغاً عند نجاح الحفظ */
  function calcSave(c) {
    try {
      if (!c || !c.name || !Array.isArray(c.inputs) || !Array.isArray(c.outputs) || !c.outputs.length || c.inputs.length > 6 || c.outputs.length > 4) return "calc: bad shape";
      var vars = {};
      c.inputs.forEach(function (n) { if (!/^[A-Za-z_]\w*$/.test(n.id)) throw new Error("bad input id"); vars[n.id] = +n.def || 1; });
      c.outputs.forEach(function (o) { calcEval(o.expr, vars); });
      var all = calcLoad().filter(function (x) { return x.name !== c.name; }); all.unshift(c);
      return calcStore(all.slice(0, 20)) ? "" : "calc: cannot save";
    } catch (e) { return "calc: " + e.message; }
  }
  function calcNode(tag, text, css) { var e = document.createElement(tag); if (text) e.textContent = text; e.style.cssText = css || ""; return e; }
  function openCalcs() {
    var old = document.getElementById("zvCalcPanel"); if (old) old.remove();
    var p = calcNode("div", "", "position:fixed;left:12px;right:12px;top:10%;max-height:75%;overflow:auto;z-index:2147483600;background:#1e293b;color:#e2e8f0;border:1px solid #38bdf8;border-radius:14px;padding:12px");
    p.id = "zvCalcPanel"; p.setAttribute("dir", t("rtl", "ltr"));
    var btnCss = "padding:8px 12px;margin:4px;border:0;border-radius:10px;color:#fff;background:#475569";
    var close = calcNode("button", t("إغلاق", "Close"), btnCss); close.onclick = function () { p.remove(); }; p.appendChild(close);
    var all = calcLoad();
    if (!all.length) p.appendChild(calcNode("div", t("لا توجد حاسبات بعد. اطلب من الوكيل: اصنع حاسبة لتردد 555", "No calculators yet. Ask the agent: make a 555 frequency calculator")));
    all.forEach(function (c) {
      var card = calcNode("div", "", "border-top:1px solid #475569;margin-top:10px;padding-top:8px"), fields = {};
      card.appendChild(calcNode("b", c.name));
      var out = calcNode("div", "", "color:#fbbf24;margin-top:6px;white-space:pre-line");
      function calc() {
        var vars = {}; Object.keys(fields).forEach(function (k) { vars[k] = parseFloat(fields[k].value); });
        out.textContent = c.outputs.map(function (o) { var v = calcEval(o.expr, vars); return o.label + " = " + (isFinite(v) ? +v.toPrecision(5) : "—") + " " + (o.unit || ""); }).join("\n");
      }
      c.inputs.forEach(function (n) {
        var row = calcNode("label", "", "display:block;margin-top:6px");
        row.appendChild(calcNode("span", (n.label || n.id) + (n.unit ? " (" + n.unit + ")" : "")));
        var f = calcNode("input", "", "width:100%;box-sizing:border-box;background:#0f172a;color:#e2e8f0;border:1px solid #475569;border-radius:8px;padding:8px");
        f.type = "number"; f.step = "any"; f.value = n.def; f.oninput = calc; fields[n.id] = f; row.appendChild(f); card.appendChild(row);
      });
      var del = calcNode("button", t("حذف", "Delete"), btnCss);
      del.onclick = function () { calcStore(calcLoad().filter(function (x) { return x.name !== c.name; })); openCalcs(); };
      card.appendChild(out); card.appendChild(del); p.appendChild(card); calc();
    });
    document.body.appendChild(p);
  }
  var calcBtn = document.createElement("button");
  calcBtn.id = "btnCalcs"; calcBtn.className = "code"; calcBtn.textContent = t("حاسبات 🧮", "Calculators 🧮");
  calcBtn.onclick = openCalcs; btn.parentNode.insertBefore(calcBtn, btn.nextSibling);
  var searches = [];
  /* WEB BRIDGE V1: معلومات من الإنترنت كنص فقط */
  function lookup(q) {
    return new Promise(function (done) {
      if (!window.Android || !Android.webLookup) { done(""); return; }
      var id = "w" + Date.now(), timer = setTimeout(function () { done(""); }, 20000);
      window.onZvWeb = function (rid, text) { if (rid === id) { clearTimeout(timer); done(text); } };
      Android.webLookup(id, q);
    });
  }
  function words(text) {
    var out = [], low = String(text).toLowerCase();
    low.split(/[^a-z0-9_]+/).forEach(function (w) { if (w.length >= 3 && !/^(the|and|with|make|build|circuit|when|that|for)$/.test(w)) out.push(w); });
    low.split(/[^\u0621-\u064a]+/).forEach(function (w) { w = w.replace(/^(وال|بال|لل|ال)/, ""); if (w.length >= 3 && !/^(دارة|دائرة|دوائر|عند|على)$/.test(w)) out.push(w); });
    Object.keys(SYN).forEach(function (k) { if (low.indexOf(k) >= 0) out = out.concat(SYN[k].split(" ")); });
    return out;
  }
  function describe(k) {
    var d = TYPES[k], pins = termList({ type: k, id: "_" });
    return k + (d.vals.length ? "(" + d.vals.slice(0, 12).join("/") + ")" : "") + "[" + pins.join(",") + "]";
  }
  /* الأولوية: قطع الدارة الحالية ثم ما طلبه النموذج ثم مطابقات الهدف ثم الأساسيات */
  function catalog(goal, room) {
    var all = Object.keys(TYPES), picked = [], seen = {}, out = [], used = 0;
    function add(k) { if (TYPES.hasOwnProperty(k) && !seen[k]) { seen[k] = 1; picked.push(k); } }
    function match(list, per) {
      list.forEach(function (w) {
        w = String(w).toLowerCase(); if (w.length < 2) return;
        add(w);
        all.filter(function (k) { var d = TYPES[k]; return (k + " " + d.en + " " + d.ar).toLowerCase().indexOf(w) >= 0; })
          .sort(function (a, b) { return a.length - b.length; }).slice(0, per).forEach(add);
      });
    }
    comps.forEach(function (c) { add(c.type); });
    match(searches, 12); match(words(goal), 8); BASE.forEach(add);
    for (var i = 0; i < picked.length; i++) { var s = describe(picked[i]); if (used + s.length > room) break; out.push(s); used += s.length + 3; }
    return out;
  }
  function copy(o) { return JSON.parse(JSON.stringify(o)); }
  function hasOps(o) { return ["add", "set", "remove", "wire", "unwire"].some(function (k) { return Array.isArray(o[k]) && o[k].length; }); }
  /* يطبّق التعديلات كلها أو لا شيء، ويعيد قائمة الأخطاء ليصححها النموذج */
  function applyOps(o) {
    var cs = copy(comps), ws = wires.map(function (w) { return [w.a, w.b]; }), err = [], by = {};
    function list(k) { return Array.isArray(o[k]) ? o[k] : []; }
    cs.forEach(function (c) { by[c.id] = c; });
    list("remove").forEach(function (id) {
      if (!by[id]) { err.push("remove: unknown id " + id); return; }
      delete by[id]; cs = cs.filter(function (c) { return c.id !== id; });
      ws = ws.filter(function (w) { return w[0].indexOf(id + ".") !== 0 && w[1].indexOf(id + ".") !== 0; });
    });
    var low = cs.reduce(function (m, c) { return Math.max(m, c.y || 0); }, 0), n = 0;
    list("add").forEach(function (a) {
      if (!a || !TYPES.hasOwnProperty(a.type)) { err.push("add: unknown type " + (a && a.type)); return; }
      if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,15}$/.test(a.id || "") || by[a.id]) { err.push("add: bad or duplicate id " + a.id); return; }
      var c = copy(a); c.x = n % 2 ? 260 : 100; c.y = (low || -30) + 90 + Math.floor(n / 2) * 90; n++;
      if (c.val === undefined) c.val = TYPES[c.type].def;
      cs.push(c); by[c.id] = c;
    });
    list("set").forEach(function (a) {
      var c = a && by[a.id];
      if (!c) { err.push("set: unknown id " + (a && a.id)); return; }
      ["val", "closed", "freq", "amp", "wave", "pos"].forEach(function (k) { if (a[k] !== undefined) c[k] = a[k]; });
    });
    function key(w) { return w.slice().sort().join("|"); }
    list("unwire").forEach(function (w) {
      var before = ws.length;
      ws = ws.filter(function (x) { return !Array.isArray(w) || key(x) !== key(w); });
      if (ws.length === before) err.push("unwire: no such wire " + JSON.stringify(w));
    });
    function pinOk(p) {
      if (typeof p !== "string") return false;
      var i = p.lastIndexOf("."), c = by[p.slice(0, i)];
      return !!c && termList(c).indexOf(p.slice(i + 1)) >= 0;
    }
    list("wire").forEach(function (w) {
      if (!Array.isArray(w) || !pinOk(w[0]) || !pinOk(w[1]) || w[0] === w[1]) err.push("wire: bad pins " + JSON.stringify(w));
      else ws.push([w[0], w[1]]);
    });
    if (cs.length > MAX_COMPS || ws.length > MAX_WIRES) err.push("too many parts or wires");
    if (!err.length && !loadState({ comps: cs, wires: ws }, false)) err.push("invalid circuit");
    return err.slice(0, 10);
  }
  function show(lines, before) {
    var box = document.getElementById("answerText");
    box.textContent = lines.join("\n");
    if (before !== null) {
      var u = document.createElement("button");
      u.textContent = t("↩ تراجع عن كل ما فعله الوكيل", "↩ Undo everything the agent did");
      u.onclick = function () { if (running) return; snap(); restoreSnap(before); updateUndoBtns(); u.remove(); };
      box.appendChild(document.createElement("br")); box.appendChild(u);
    }
    document.getElementById("answer").className = "show";
  }
  async function run() {
    var goal = document.getElementById("aiText").value.trim();
    if (!goal) { setStatus("warn", t("اكتب الهدف أولاً.", "Write the goal first.")); return; }
    running = true; stop = false; label(); setBusy(true); btn.disabled = false; window.__zvTask = "~t" + Date.now() + "m" + MAX;
    var before = snapStr(), log = [t("الهدف: ", "Goal: ") + goal], readings = null, done = false, errors = [], web = [], looks = 0;
    searches = [];
    try {
      for (var round = 1; round <= MAX && !stop && !done; round++) {
        setStatus("warn", t("الوكيل: الجولة ", "Agent: round ") + round + "/" + MAX);
        var req = { goal: goal, round: round, maxRounds: MAX,
          comps: comps.map(function (c) { var o = { id: c.id, type: c.type, val: c.val }; if (c.type === "switch" || c.type === "ldr") o.closed = c.closed; return o; }),
          wires: wires.map(function (w) { return [w.a, w.b]; }), measurements: readings, errors: errors, web: web };
        req.catalog = catalog(goal, LIMIT - JSON.stringify(req).length);
        var payload = JSON.stringify(req);
        if (payload.length > 20000) throw new Error(t("الدارة أكبر من حد الطلب.", "The circuit is larger than the request limit."));
        var obj = extractJson(await askAi("agent_ops", payload));
        if (stop) break;
        if (!obj) throw new Error(t("رد غير مفهوم.", "Unreadable reply."));
        log.push(round + ") " + String(obj.report || "").slice(0, 300));
        errors = [];
        if (typeof obj.browse === "string" && obj.browse && looks < 3) {
          looks++;
          log.push(t("   🌐 بحث: ", "   🌐 Search: ") + obj.browse.slice(0, 100));
          var found = await lookup(obj.browse.slice(0, 100));
          web = web.concat([{ q: obj.browse.slice(0, 100), text: found.slice(0, 1800) || "no result" }]).slice(-2);
          continue;
        }
        if (obj.calc) {
          var bad = calcSave(obj.calc);
          if (bad) { errors = [bad]; log.push("   ⚠ " + bad); continue; }
          log.push(t("   🧮 حُفظت الحاسبة: ", "   🧮 Calculator saved: ") + obj.calc.name);
          if (!hasOps(obj)) { done = true; openCalcs(); break; }
        }
        if (Array.isArray(obj.find) && obj.find.length) searches = obj.find.slice(0, 8).concat(searches).slice(0, 24);
        /* لا يُقبل "تم" قبل قياسات فعلية ولا مع تحذيرات المحاكي */
        if (obj.done === true && !hasOps(obj) && readings && !(readings.warnings || []).length) { done = true; break; }
        if (hasOps(obj)) { errors = applyOps(obj); if (errors.length) { log.push("   ⚠ " + errors[0]); continue; } }
        else if (obj.find) continue;
        readings = await measure();
      }
      log.push(done ? t("✅ الوكيل يرى أن الهدف تحقق. تأكد من النتيجة بنفسك.", "✅ The agent reports the goal is met. Please verify.")
                    : t("⚠ توقف دون تأكيد تحقق الهدف.", "⚠ Stopped without confirming the goal."));
    } catch (e) { log.push("⚠ " + (e.message || e)); }
    running = false; label(); setBusy(false); recompute(); window.__zvTask = "";
    show(log, before);
  }
  /* لوحة كتابة الهدف: تفتح عند ضغط المستخدم على زر الوكيل */
  var panel = null;
  function openPanel() {
    if (panel) panel.remove();
    var src = document.getElementById("aiText");
    panel = document.createElement("div");
    panel.id = "zvCircuitAgentPanel";
    panel.setAttribute("dir", t("rtl", "ltr"));
    panel.style.cssText = "position:fixed;left:12px;right:12px;top:18%;z-index:2147483600;background:#1e293b;border:1px solid #38bdf8;border-radius:14px;padding:12px;box-shadow:0 10px 30px rgba(0,0,0,.6)";
    var title = document.createElement("div");
    title.textContent = t("وكيل الدارات 🤖", "Circuit agent 🤖");
    title.style.cssText = "color:#e2e8f0;font-weight:700;margin-bottom:8px";
    var box = document.createElement("textarea");
    box.rows = 3; box.maxLength = 300; box.value = src.value;
    box.placeholder = t("اكتب ماذا تريد من الوكيل", "Tell the agent what you want");
    box.style.cssText = "width:100%;box-sizing:border-box;background:#0f172a;color:#e2e8f0;border:1px solid #475569;border-radius:10px;padding:10px;font-size:15px";
    var row = document.createElement("div");
    row.style.cssText = "display:flex;gap:8px;margin-top:8px";
    function make(text, bg) {
      var b = document.createElement("button");
      b.type = "button"; b.textContent = text;
      b.style.cssText = "flex:1;padding:10px;border:0;border-radius:10px;color:#fff;background:" + bg;
      row.appendChild(b); return b;
    }
    make(t("ابدأ", "Start"), "#f97316").onclick = function () {
      var goal = box.value.trim();
      if (!goal) { box.focus(); return; }
      src.value = goal; panel.remove(); panel = null; run();
    };
    make(t("إغلاق", "Close"), "#475569").onclick = function () { panel.remove(); panel = null; };
    panel.appendChild(title); panel.appendChild(box); panel.appendChild(row);
    document.body.appendChild(panel);
  }
  btn.onclick = function (e) {
    if (running) { stop = true; return; }
    /* الضغط الآلي (المساعد يكتب الهدف ثم يضغط) يبقى يعمل مباشرة كما كان */
    if (e && !e.isTrusted && document.getElementById("aiText").value.trim()) { run(); return; }
    openPanel();
  };
})();
</script>
</body>'''

html = one("**/assets/circuit_sim.html")
kt = one("**/CircuitSimulatorActivity.kt")
h, k = read(html), read(kt)
if "/* AGENT V1 */" not in h:
    i = h.rfind("</body>")
    if i < 0: sys.exit("circuit_agent_patch: لا يوجد </body>")
    h = h[:i] + JS + h[i + 7:]
if 'mode != "agent_ops"' not in k:
    k = swap(k, 'mode != "arduino_code") {', 'mode != "agent_ops" && mode != "arduino_code" && mode != "agent") {', "Kotlin askAi")
KT_WEB = r'''@JavascriptInterface
        fun webLookup(requestId: String, query: String) {
            runOnUiThread {
                val w = android.webkit.WebView(this@CircuitSimulatorActivity)
                w.settings.javaScriptEnabled = true
                w.settings.allowFileAccess = false
                w.settings.allowContentAccess = false
                var sent = false
                fun finishLookup(text: String) {
                    if (sent) return
                    sent = true
                    web?.evaluateJavascript("window.onZvWeb&&window.onZvWeb(" + JSONObject.quote(requestId) + "," + JSONObject.quote(text) + ")", null)
                    w.post { w.destroy() }
                }
                w.webViewClient = object : android.webkit.WebViewClient() {
                    override fun onPageFinished(view: android.webkit.WebView, url: String) {
                        view.evaluateJavascript("document.body?document.body.innerText.slice(0,1800):''") { r ->
                            finishLookup(try { org.json.JSONTokener(r).nextValue() as? String ?: "" } catch (e: Exception) { "" })
                        }
                    }
                }
                w.loadUrl("https://html.duckduckgo.com/html/?q=" + android.net.Uri.encode(query.take(100)))
                w.postDelayed({ finishLookup("") }, 18000)
            }
        }

        '''
if "fun webLookup(" not in k:
    a = "@JavascriptInterface fun isArabic(): Boolean = arabic"
    k = swap(k, a, KT_WEB + a, "Kotlin webLookup")
for p, v in ((html, h), (kt, k)):
    with open(p, "w", encoding="utf-8", newline="\n") as f: f.write(v)
print(">> AGENT V1 applied")
