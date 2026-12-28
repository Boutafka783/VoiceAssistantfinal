#!/usr/bin/env python3
"""ZV-SPICE-MODELS V1: .model lines of imported .mod/.lib files become simulated parts in the electronics lab.
Supported: D, NPN, PNP, NMOS (level 1). Run after circuit_agent_patch.py and browser_import_patch.py.
Safe to run twice."""
import sys
from pathlib import Path

PAGE = Path("app/src/main/assets/circuit_sim.html")
MARK = "ZV-SPICE-MODELS V1"
JS = r"""<script>
/* ZV-SPICE-MODELS V1 */
(function () {
  var VT = 0.025852, UNIT = { t: 1e12, g: 1e9, meg: 1e6, k: 1e3, m: 1e-3, u: 1e-6, n: 1e-9, p: 1e-12, f: 1e-15 };
  function t(a, e) { return String(document.documentElement.lang || "ar").indexOf("en") !== 0 ? a : e; }
  function num(s) {
    var m = /^([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)(meg|[tgkmunpf])?/i.exec(s);
    return m ? Number(m[1]) * (m[2] ? UNIT[m[2].toLowerCase()] : 1) : NaN;
  }
  function parse(text) {
    var out = [];
    String(text).replace(/\r/g, "").replace(/\n[ \t]*\+/g, " ").split("\n").forEach(function (line) {
      var m = /^\s*\.(model|subckt)\s+([^\s(]+)\s*([A-Za-z]*)(.*)$/i.exec(line);
      if (!m) return;
      var name = m[2].slice(0, 40), type = m[3].toUpperCase(), v = {}, r, re = /([A-Za-z]+)\s*=\s*([^\s(),]+)/g;
      if (m[1].toLowerCase() === "subckt") return out.push({ name: name, why: t("دارة فرعية (subckt)", "subcircuit") });
      while ((r = re.exec(m[4]))) { var x = num(r[2]); if (isFinite(x)) v[r[1].toLowerCase()] = x; }
      var p = {}, part;
      function set(key, value, lo, hi) { if (isFinite(value)) p[key] = Math.min(hi, Math.max(lo, value)); }
      if (type === "NPN" || type === "PNP") {
        part = type === "NPN" ? "transistor" : "transistor_pnp";
        set("is", v.is, 1e-20, 1e-6); set("bf", v.bf, 1, 1e5); set("br", v.br, 0.01, 1e3); set("n", v.nf, 0.5, 4);
        set("vaf", v.vaf === undefined ? v.va : v.vaf, 1, 1e4);
        set("cje", v.cje, 0, 1e-6); set("cjc", v.cjc, 0, 1e-6); set("tf", v.tf, 0, 1e-3);
      } else if (type === "NMOS") {
        part = "mosfet_n";
        set("vth", v.vto, -10, 20); set("lam", v.lambda, 0, 1);
        set("k", v.kp * (v.w && v.l ? v.w / v.l : 1) / 2, 1e-6, 1e4); /* this solver uses Id = k*Vov^2 */
      } else if (type === "D") {
        part = "diode";
        p.is = Math.min(1e-4, Math.max(1e-20, v.is === undefined ? 1e-14 : v.is));
        p.nvt = VT * Math.min(4, Math.max(0.5, v.n === undefined ? 1 : v.n));
        p.rs = Math.min(1e3, Math.max(1e-3, v.rs || 0));
        p.vf = p.nvt * Math.log(0.01 / p.is + 1) + 0.01 * p.rs; /* drop at 10 mA, used by the simple mode */
      } else return out.push({ name: name, why: type || "?" });
      out.push({ name: name, part: part, kind: type, p: p });
    });
    return out;
  }
  window.zvParseModels = parse;

  var panel = document.createElement("div"), fab = document.createElement("button");
  fab.id = "zvModelsFab"; fab.type = "button"; fab.textContent = t("🧩 نماذجي", "🧩 My models");
  fab.style.cssText = "position:fixed;left:8px;top:40%;z-index:2147482000;padding:8px 10px;border-radius:12px;border:1px solid #38bdf8;background:#075985;color:#fff";
  panel.id = "zvModels";
  panel.style.cssText = "display:none;position:fixed;left:8px;right:8px;bottom:8px;max-height:50%;overflow:auto;z-index:2147483647;background:#0f172a;color:#e2e8f0;border:1px solid #38bdf8;border-radius:12px;padding:8px";
  function line(text) { var d = document.createElement("div"); d.textContent = text; d.style.margin = "5px 0"; panel.appendChild(d); }
  function button(text, run) {
    var e = document.createElement("button");
    e.type = "button"; e.textContent = text; e.onclick = run;
    e.style.cssText = "margin:3px;padding:8px 11px;border:0;border-radius:8px;background:#334155;color:#fff";
    panel.appendChild(e);
  }
  function use(m) {
    var spot = freeSpot();
    snap();
    var c = addComp(m.part, spot.x, spot.y);
    if (!c) return;
    c.zvModel = { name: m.name, kind: m.kind, p: m.p };
    panel.style.display = "none";
    /* transistor parameters only matter to the SPICE DC solver */
    if (m.kind !== "D" && !spiceMode) toggleSimMode(); else recompute(true);
  }
  fab.onclick = function () {
    panel.textContent = ""; panel.style.display = "block";
    var files = [];
    try { files = JSON.parse(window.ZvWeb.libraryModels()); } catch (e) {}
    if (!files.length) line(t("لا توجد نماذج بعد. نزّل ملف ‎.mod‎ أو ‎.lib‎ من المتصفح واختر «أضف إلى ورشة».", "No models yet. Download a .mod or .lib file in the browser and choose Add to a workshop."));
    files.forEach(function (f) {
      var models = parse(f.text), skipped = models.filter(function (m) { return !m.part; });
      line(String(f.name));
      models.filter(function (m) { return m.part; }).slice(0, 60).forEach(function (m) {
        button("+ " + m.name + " (" + m.kind + ")", function () { use(m); });
      });
      if (skipped.length) line(t("غير مدعوم: ", "Not supported: ") + skipped.slice(0, 8).map(function (m) { return m.name + " " + m.why; }).join("، "));
    });
    line(t("المعاملات من الملف كما هي، ولا تُفحص مقابل ورقة البيانات. الترانزستورات تعمل في وضع SPICE DC.", "Parameters come from the file and are not checked against a datasheet. Transistors use SPICE DC mode."));
    button(t("إغلاق", "Close"), function () { panel.style.display = "none"; });
  };
  document.body.appendChild(fab); document.body.appendChild(panel);
})();
</script>
"""
h = PAGE.read_text(encoding="utf-8")
if MARK in h:
    print(">> SPICE MODELS V1 already applied")
    sys.exit(0)


def swap(s, old, new):
    if s.count(old) != 1:
        sys.exit("circuit_models: anchor found %d times: %s" % (s.count(old), old[:60]))
    return s.replace(old, new)


h = swap(h, "function bjtParams(c) { return merge(BJT_DEF, BJT_TBL[nameKey(c, 'q_')]); }",
         "function bjtParams(c) { return merge(merge(BJT_DEF, BJT_TBL[nameKey(c, 'q_')]), c.zvModel && c.zvModel.p); }")
h = swap(h, "function bjtCaps(c) { return merge(BJT_CAP_DEF, BJT_CAP_TBL[nameKey(c, 'q_')]); }",
         "function bjtCaps(c) { return merge(merge(BJT_CAP_DEF, BJT_CAP_TBL[nameKey(c, 'q_')]), c.zvModel && c.zvModel.p); }")
h = swap(h, "function mosParams(c) { return merge(MOS_DEF, MOS_TBL[nameKey(c, 'm_')] || MOS_TBL[String(c.val || '').toLowerCase()]); }",
         "function mosParams(c) { return merge(merge(MOS_DEF, MOS_TBL[nameKey(c, 'm_')] || MOS_TBL[String(c.val || '').toLowerCase()]), c.zvModel && c.zvModel.p); }")
h = swap(h, "rs:isLed?R_LED:0.05,vj:0,i:0,g:0,v:0};\n",
         "rs:isLed?R_LED:0.05,vj:0,i:0,g:0,v:0};\n"
         "    if(c.zvModel&&c.type===\"diode\"){var zm=c.zvModel.p,zd=diodeModels[c.id];zd.Is=zm.is;zd.nvt=zm.nvt;zd.rs=zm.rs;zd.vf=zm.vf;}\n")
h = swap(h, 'function diodeVf(c) { return c.type === "schottky"',
         'function diodeVf(c) { if (c.zvModel) return c.zvModel.p.vf; return c.type === "schottky"')
h = swap(h, 'if (c.type === "diode") return AR ? (c.val === "silicon"',
         'if (c.zvModel) return c.zvModel.name;\n  if (c.type === "diode") return AR ? (c.val === "silicon"')
end = h.rfind("</body>")
if end < 0:
    sys.exit("circuit_models: no </body>")
PAGE.write_text(h[:end] + JS + h[end:], encoding="utf-8", newline="\n")
print(">> SPICE MODELS V1 applied")
