#!/usr/bin/env python3
"""ZV-FLIGHT-COAX: دواران متعاكسان للطيار + حفظ تلقائي للتصميم. يُشغَّل قبل csp_patch.py. آمن عند التكرار."""
import sys
from pathlib import Path

PAGE = Path(sys.argv[1] if len(sys.argv) > 1 else "app/src/main/assets/flight_sim.html")
MARK = "ZV-FLIGHT-COAX"

AUTOSAVE = """
/* ZV-FLIGHT-COAX: autosave of the design and the assembly progress */
(function () {
  var KEY = 'zv_flight_design_v1';
  function snapshot() {
    var v = {};
    SLOTS.forEach(function (s) { v[s[0]] = $('sel-' + s[0]).value; });
    return JSON.stringify({ values: v, body: $('sel-body').value, saved: saved, stage: stage, built: built,
      mounted: MP.filter(function (m) { return m.mounted; }).map(function (m) { return m.id; }) });
  }
  function restore(d) {
    ['std', 'human', 'hover'].forEach(function (m) { Object.assign(saved[m], (d.saved || {})[m]); });
    function set(k) { var e = $('sel-' + k), v = d.values[k]; if (e && Array.prototype.some.call(e.options, function (o) { return o.value === v; })) e.value = v; }
    set('frame'); syncMode();
    SLOTS.forEach(function (s) { set(s[0]); });
    $('sel-body').value = d.body;
    updatePlane();
    if (d.built) { built = true; if (d.stage !== 'select') setStage('build'); }
    else if (d.stage === 'build') setStage('build');
    if (stage === 'build') {
      MP.forEach(function (m) { m.mounted = !!d.built || d.mounted.indexOf(m.id) >= 0; m.anim = m.mounted ? 1 : 0; });
      built = MP.every(function (m) { return m.mounted; });
      refreshBuildUI();
    }
  }
  window.ZVProject = { get: snapshot, set: function (s) { restore(JSON.parse(s)); return true; } };
  var last = '';
  try { var raw = localStorage.getItem(KEY); if (raw) restore(JSON.parse(raw)); } catch (e) { console.warn('restore', e); }
  function save() {
    try { var s = snapshot(); if (s !== last) { localStorage.setItem(KEY, s); last = s; } } catch (e) {}
  }
  setInterval(save, 1000);
  addEventListener('pagehide', save);
  document.addEventListener('visibilitychange', save);
})();
"""

def die(m): sys.exit("flight_coax_autosave_patch: " + m)

def main():
    s = PAGE.read_text(encoding="utf-8")
    if MARK in s: return print("already applied")

    def once(old, new):
        nonlocal s
        if s.count(old) != 1: die("anchor found %d times: %s" % (s.count(old), old[:60]))
        s = s.replace(old, new)

    once("add('الدوار (المروحة العلوية)', prop, 1);",
         "add('الدوار (المروحة العلوية)', prop, 1);\n  add('الدوار السفلي (يدور عكس العلوي)', prop, 1);")
    once("    spinners.push({m:bl, axis:'y', dir:1}); });\n  mk({slot:'battery', par:fig",
         """    spinners.push({m:bl, axis:'y', dir:1});
    // ZV-FLIGHT-COAX: lower rotor, opposite direction, so the two torques cancel
    const low = new THREE.Group(); low.position.set(0, Lm - .17, 0); g.add(low);
    for (let k = 0; k < 3; k++){
      const arm = new THREE.Group(); arm.rotation.y = k * 2.0944 + 1.0472; low.add(arm);
      bx(arm, R, .018, .13, 0x1b1f26, R / 2, 0, 0).rotation.x = -.05;
      bx(arm, .14, .02, .135, 0x35d0ff, R - .07, 0, 0);
    }
    cyl(low, .07, .07, .06, 0x888888, 0, 0, 0);
    spinners.push({m:low, axis:'y', dir:-1}); });
  mk({slot:'battery', par:fig""")
    s = s.replace("دوار واحد فوق الرأس غير مستقر", "الدوار فوق الرأس غير مستقر")
    # inside the page's main block: its variables are not visible to a separate <script>
    once("info.style.display = 'none';\nlet last = performance.now();",
         "info.style.display = 'none';" + AUTOSAVE + "let last = performance.now();")
    PAGE.write_text(s, encoding="utf-8")
    print(">> coaxial rotors + design autosave:", PAGE)

if __name__ == "__main__":
    main()
