#!/usr/bin/env python3
"""ZV-FLIGHT-PARTS V1: imported STL files can be placed on the aircraft in 3D.
Run BEFORE webview_encryption_patch.py (flight_sim.html is encrypted there). Safe to run twice.
The data comes from ZvWeb.libraryParts()/libraryData(), added later by browser_import_patch.py."""
import sys
from pathlib import Path

PAGE = Path("app/src/main/assets/flight_sim.html")
JS = r"""<script>
/* ZV-FLIGHT-PARTS V1 */
(function () {
  var planeGroup = window.zvPlaneGroup; /* the page declares it inside a block */
  if (typeof THREE === "undefined" || !planeGroup) return;
  var KEY = "zv_flight_parts", ar = String(document.documentElement.lang || "ar").indexOf("en") !== 0;
  var group = new THREE.Group(), items = [], selected = null;
  function t(a, e) { return ar ? a : e; }
  function vertices(b64) {
    var bin = atob(b64), n = bin.length, u = new Uint8Array(n), out = [], i, j;
    for (i = 0; i < n; i++) u[i] = bin.charCodeAt(i);
    var d = new DataView(u.buffer);
    if (n >= 84 && 84 + 50 * d.getUint32(80, true) === n) {
      for (var o = 84; o < n; o += 50)
        for (j = 0; j < 9; j++) out.push(d.getFloat32(o + 12 + 4 * j, true));
    } else {
      (bin.match(/vertex\s+\S+\s+\S+\s+\S+/g) || []).forEach(function (l) {
        l.split(/\s+/).slice(1).forEach(function (v) { out.push(Number(v)); });
      });
    }
    return out.slice(0, out.length - out.length % 9);
  }
  /* centred, longest side = 1 unit, Z-up (usual in STL) turned to Y-up */
  function geometry(sha) {
    var v = vertices(window.ZvWeb.libraryData(sha));
    if (!v.length) return null;
    var lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity], i, k;
    for (i = 0; i < v.length; i++) { k = i % 3; if (v[i] < lo[k]) lo[k] = v[i]; if (v[i] > hi[k]) hi[k] = v[i]; }
    var big = Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]);
    if (!(big > 0)) return null;
    var a = new Float32Array(v.length);
    for (i = 0; i < v.length; i += 3) {
      a[i] = (v[i] - (lo[0] + hi[0]) / 2) / big;
      a[i + 1] = (v[i + 2] - (lo[2] + hi[2]) / 2) / big;
      a[i + 2] = -(v[i + 1] - (lo[1] + hi[1]) / 2) / big;
    }
    var g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(a, 3));
    g.computeVertexNormals();
    return g;
  }
  function place(it) {
    var o = it.mesh;
    o.position.set(it.x, it.y, it.z); o.rotation.set(it.rx, it.ry, 0); o.scale.set(it.s, it.s, it.s);
  }
  function add(data) {
    var g = null;
    try { g = geometry(data.sha); } catch (e) {}
    if (!g) return null;
    var it = { sha: data.sha, name: String(data.name), x: +data.x || 0, y: data.y === undefined ? 1 : +data.y,
      z: +data.z || 0, rx: +data.rx || 0, ry: +data.ry || 0, s: +data.s || 1 };
    it.mesh = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: 0xc0c7d1, side: THREE.DoubleSide }));
    group.add(it.mesh); items.push(it); place(it);
    return it;
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(items.map(function (i) { return { sha: i.sha, name: i.name, x: i.x, y: i.y, z: i.z, rx: i.rx, ry: i.ry, s: i.s }; }))); } catch (e) {}
  }
  /* buildModel() empties planeGroup on every rebuild, so put our group back */
  (function keep() { if (group.parent !== planeGroup) planeGroup.add(group); requestAnimationFrame(keep); })();

  var fab = document.createElement("button"), panel = document.createElement("div");
  fab.id = "zvPartsFab"; fab.type = "button"; fab.textContent = t("🧩 قطعي", "🧩 My parts");
  fab.style.cssText = "position:fixed;left:8px;top:38%;z-index:2147482000;padding:8px 10px;border-radius:12px;border:1px solid #38bdf8;background:#075985;color:#fff";
  panel.id = "zvParts";
  panel.style.cssText = "display:none;position:fixed;left:8px;right:8px;bottom:8px;max-height:45%;overflow:auto;z-index:2147483647;background:rgba(15,23,42,.94);color:#e2e8f0;border:1px solid #38bdf8;border-radius:12px;padding:8px";
  function button(row, text, run) {
    var e = document.createElement("button");
    e.type = "button"; e.textContent = text; e.onclick = run;
    e.style.cssText = "margin:3px;padding:8px 11px;border:0;border-radius:8px;background:#334155;color:#fff";
    row.appendChild(e);
  }
  function line(text) { var d = document.createElement("div"); if (text) d.textContent = text; panel.appendChild(d); return d; }
  function change(f) { return function () { if (!selected) return; f(selected); place(selected); save(); }; }
  function show() {
    panel.textContent = ""; panel.style.display = "block";
    var list = [];
    try { list = JSON.parse(window.ZvWeb.libraryParts()); } catch (e) {}
    var lib = line(list.length ? t("إضافة من مكتبتي:", "Add from my library:") : t("لا توجد قطع STL بعد. نزّل ملفًا من المتصفح واختر «أضف إلى ورشة».", "No STL parts yet. Download one in the browser and choose Add to a workshop."));
    list.forEach(function (p) {
      button(lib, "+ " + p.name, function () { var it = add({ sha: p.sha, name: p.name }); if (it) { selected = it; save(); show(); } });
    });
    if (items.length) {
      var placed = line(t("على الطائرة:", "On the aircraft:"));
      items.forEach(function (i) { button(placed, (i === selected ? "✅ " : "") + i.name, function () { selected = i; show(); }); });
    }
    if (selected) {
      var move = line("");
      [["⬅", "x", -.2], ["➡", "x", .2], ["⬆", "y", .2], ["⬇", "y", -.2], [t("أمام", "Fwd"), "z", .2], [t("خلف", "Back"), "z", -.2]].forEach(function (m) {
        button(move, m[0], change(function (i) { i[m[1]] += m[2]; }));
      });
      var shape = line("");
      button(shape, "⟳", change(function (i) { i.ry += Math.PI / 12; }));
      button(shape, "⤵", change(function (i) { i.rx += Math.PI / 12; }));
      button(shape, t("أكبر", "Bigger"), change(function (i) { i.s = Math.min(8, i.s * 1.15); }));
      button(shape, t("أصغر", "Smaller"), change(function (i) { i.s = Math.max(.05, i.s / 1.15); }));
      button(shape, "🗑", function () { group.remove(selected.mesh); selected.mesh.geometry.dispose(); items.splice(items.indexOf(selected), 1); selected = null; save(); show(); });
    }
    button(line(""), t("إغلاق", "Close"), function () { panel.style.display = "none"; });
  }
  fab.onclick = show;
  document.body.appendChild(fab); document.body.appendChild(panel);
  /* restore the last session; a part deleted from the library is skipped */
  try { JSON.parse(localStorage.getItem(KEY) || "[]").slice(0, 20).forEach(add); } catch (e) {}
})();
</script>
"""
h = PAGE.read_text(encoding="utf-8")
if "ZV-FLIGHT-PARTS V1" in h:
    print(">> FLIGHT PARTS V1 already applied")
    sys.exit(0)
end = h.rfind("</body>")
ANCHOR = "const planeGroup = new THREE.Group(); planeGroup.rotation.order = 'YXZ'; scene.add(planeGroup);"
if h.startswith("ENC:") or end < 0 or h.count(ANCHOR) != 1:
    sys.exit("flight_parts: flight_sim.html not as expected (run before encryption)")
h = h[:end] + JS + h[end:]
PAGE.write_text(h.replace(ANCHOR, ANCHOR + " window.zvPlaneGroup = planeGroup;"), encoding="utf-8", newline="\n")
print(">> FLIGHT PARTS V1 applied")
