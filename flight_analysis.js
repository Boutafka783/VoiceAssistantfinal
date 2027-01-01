/* Flight Lab - Analysis Suite v1: refined physics + analysis charts + save/export.
   Educational estimates only. Not wind-tunnel/CFD data, not flight clearance. */
(function (root) {
'use strict';
const G = 9.80665, R = 287.053, PI = Math.PI;
const FOILS = {
  symmetrical: {n: 'متماثل', a0: 0, tc: .12, clmd: 0},
  cambered:    {n: 'مقوّس', a0: -2, tc: .12, clmd: .2},
  high_lift:   {n: 'رفع عالٍ', a0: -3.5, tc: .12, clmd: .35},
  reflexed:    {n: 'معكوس', a0: -.8, tc: .10, clmd: .05}
};

/* ---------- ISA 0-20 km (with Sutherland viscosity) ---------- */
function isa(h) {
  h = Math.max(0, Math.min(20000, h));
  let T, p;
  if (h <= 11000) { T = 288.15 - .0065 * h; p = 101325 * Math.pow(T / 288.15, 5.25588); }
  else { T = 216.65; p = 22632.06 * Math.exp(-G * (h - 11000) / (R * T)); }
  const rho = p / (R * T);
  return {T, p, rho, a: Math.sqrt(1.4 * R * T), mu: 1.458e-6 * Math.pow(T, 1.5) / (T + 110.4), sigma: rho / 1.225};
}

/* ---------- wing aerodynamics ---------- */
const oswald = AR => Math.min(.95, Math.max(.6, 1.78 * (1 - .045 * Math.pow(AR, .68)) - .64));
const eOf = P => P.e > 0 ? P.e : oswald(P.AR);
const wingK = P => 1 / (PI * eOf(P) * P.AR);
// flat-plate skin friction: laminar below Re 5e5, turbulent with transition correction above
const cf = Re => { Re = Math.max(Re, 2e4); return Re < 5e5 ? 1.328 / Math.sqrt(Re) : .455 / Math.pow(Math.log10(Re), 2.58) - 1700 / Re; };
function cd0(P, Re, M) {
  const f = FOILS[P.foil] || FOILS.cambered, ff = 1 + 2 * f.tc + 60 * Math.pow(f.tc, 4);
  let c = cf(Re) * ff * 2 * (1 + .2 * f.tc) + P.cd0o;
  if (M > .7) c += 20 * Math.pow(M - .7, 4);            // Lock wave-drag estimate
  return c;
}
// finite-wing lift slope per rad: thin airfoil 2*pi, Prandtl-Glauert, lifting-line correction
function slope(P, M) {
  const b = Math.sqrt(1 - Math.pow(Math.min(M, .75), 2)), a0 = 2 * PI / b;
  return a0 / (1 + a0 / (PI * eOf(P) * P.AR));
}
const smin = (x, m, s) => Math.min(x, m) - s * Math.log1p(Math.exp(-Math.abs(x - m) / s));
// full-range CL/CD: linear -> soft stall -> flat-plate post-stall
function coeffs(P, deg, at, V) {
  const f = FOILS[P.foil] || FOILS.cambered, M = V / at.a, c = Math.sqrt(P.S / P.AR), Re = at.rho * V * c / at.mu;
  const a = slope(P, M), al = deg * PI / 180, rel = al - f.a0 * PI / 180, cm = P.clmax, s = .06 * cm;
  const cl = rel >= 0 ? smin(a * rel, cm * 1.1, s) : -smin(-a * rel, .99 * cm, s);   // knee offset so the curve peaks near CLmax
  const ars = cm / a + .06, w = .03;   // post-stall blend starts just after the lift peak
  const sg = Math.max(1 / (1 + Math.exp(-(rel - ars) / w)), 1 / (1 + Math.exp(-(-rel - .9 * ars) / w)));
  const sa = Math.sin(al), base = cd0(P, Re, M);
  const att = base + wingK(P) * Math.pow(cl - f.clmd, 2), fp = base + 1.9 * sa * sa;
  return {CL: (1 - sg) * cl + sg * Math.sin(2 * al), CD: Math.max(.002, (1 - sg) * att + sg * fp), Re, M, stalled: sg > .5};
}

/* ---------- level-flight performance ---------- */
const stallV = (P, at) => Math.sqrt(2 * P.m * G / (at.rho * P.S * P.clmax));
function level(P, at, V) {
  const W = P.m * G, q = .5 * at.rho * V * V, CL = W / (q * P.S);
  if (CL > P.clmax) return null;
  const M = V / at.a, Re = at.rho * V * Math.sqrt(P.S / P.AR) / at.mu, f = FOILS[P.foil] || FOILS.cambered;
  const CD = cd0(P, Re, M) + wingK(P) * Math.pow(CL - f.clmd, 2);
  return {V, CL, CD, D: q * P.S * CD, LD: CL / CD, alpha: f.a0 + CL / slope(P, M) * 180 / PI};
}
// thrust available: static-thrust cap and constant-power limit; fixed-pitch prop, both scale with density
const thrustAv = (P, at, V) => Math.min(P.T0 * at.sigma, P.eta * P.Pel * at.sigma / Math.max(V, 1));
function perf(P, h) {
  const at = isa(h), W = P.m * G, Vs = stallV(P, at), Vmax = Math.min(250, Math.max(60, Vs * 5)), n = 160, pts = [];
  for (let i = 0; i <= n; i++) {
    const l = level(P, at, Vs * 1.001 + (Vmax - Vs) * i / n);
    if (!l) continue;
    l.Ta = thrustAv(P, at, l.V); l.Preq = l.D * l.V; l.Pav = l.Ta * l.V;
    l.roc = (l.Ta - l.D) * l.V / W; l.sink = l.D * l.V / W;
    l.Pel = l.Preq / P.eta + P.hot;
    l.endMin = l.Ta >= l.D ? P.Wh * .8 * 60 / l.Pel : NaN;
    l.rangeKm = l.Ta >= l.D ? l.V * l.endMin * 60 / 1000 : NaN;
    pts.push(l);
  }
  const best = (arr, f) => arr.reduce((b, p) => (b === null || f(p) > f(b)) ? p : b, null);
  const ok = pts.filter(p => p.Ta >= p.D);
  return {at, W, Vs, pts, bestLD: best(pts, p => p.LD), minSink: best(pts, p => -p.sink),
          maxROC: best(pts, p => p.roc), vmax: ok.length ? ok[ok.length - 1] : null,
          maxEnd: best(ok, p => p.endMin), maxRange: best(ok, p => p.rangeKm)};
}
function ceilings(P) {
  let svc = null, abs = null;
  for (let h = 0; h <= 20000; h += 250) {
    const r = perf(P, h).maxROC, roc = r ? r.roc : -1;
    if (roc >= .5) svc = h; if (roc >= 0) abs = h; else break;
  }
  return {svc, abs};
}
function summary(P) {
  const p = perf(P, P.h), c = ceilings(P), g = p.bestLD;
  return {
    atmosphere: {h_m: P.h, rho: +p.at.rho.toFixed(4), T_K: +p.at.T.toFixed(2), a_mps: +p.at.a.toFixed(1)},
    stall_mps: +p.Vs.toFixed(2),
    best_LD: g ? +g.LD.toFixed(2) : null, best_LD_speed_mps: g ? +g.V.toFixed(1) : null,
    min_sink_mps: p.minSink ? +p.minSink.sink.toFixed(2) : null,
    min_sink_speed_mps: p.minSink ? +p.minSink.V.toFixed(1) : null,
    vmax_mps: p.vmax ? +p.vmax.V.toFixed(1) : null,
    max_roc_mps: p.maxROC ? +p.maxROC.roc.toFixed(2) : null,
    service_ceiling_m: c.svc, absolute_ceiling_m: c.abs,
    max_endurance_min: p.maxEnd ? +p.maxEnd.endMin.toFixed(1) : null,
    max_endurance_speed_mps: p.maxEnd ? +p.maxEnd.V.toFixed(1) : null,
    max_range_km: p.maxRange ? +p.maxRange.rangeKm.toFixed(2) : null,
    max_range_speed_mps: p.maxRange ? +p.maxRange.V.toFixed(1) : null,
    glide_range_from_100m_m: g ? +(g.LD * 100).toFixed(0) : null
  };
}
const DEFAULTS = {m: 3, S: .8, AR: 7, e: 0, clmax: 1.3, foil: 'cambered', cd0o: .015, h: 0, V: 20,
                  T0: 25, Pel: 400, eta: .55, Wh: 74, hot: 3};

const FA = {isa, coeffs, level, perf, ceilings, summary, stallV, oswald, FOILS, DEFAULTS, G};
root.FlightAnalysis = FA;
if (typeof module !== 'undefined' && module.exports) module.exports = FA;
if (typeof document === 'undefined') return;

/* =========================== UI =========================== */
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const fx = (n, d = 1) => Number.isFinite(n) ? n.toLocaleString('en-US', {maximumFractionDigits: d}) : '—';
const KEY = 'flightlab.designs.v1', DISC = 'تقديرات تحليلية تعليمية فقط، وليست قياسات نفق رياح أو CFD ولا اعتماداً للطيران. راجع أي تصميم هندسياً واختبره فعلياً. لا تستخدم النتائج لتحديد حدود تشغيل بشرية أو إصدار تصريح طيران.';
const FIELDS = [['m', 'الكتلة (kg)', .01], ['S', 'مساحة الجناح (m²)', .01], ['AR', 'الاستطالة AR', .1], ['e', 'أوزوالد e (0=تلقائي)', .01],
  ['clmax', 'CLmax', .01], ['cd0o', 'سحب طفيلي إضافي', .001], ['h', 'الارتفاع (m)', 100], ['V', 'سرعة التحليل (m/s)', .5],
  ['T0', 'الدفع الساكن (N)', .5], ['Pel', 'القدرة الكهربائية (W)', 10], ['eta', 'كفاءة المنظومة', .01], ['Wh', 'طاقة البطارية (Wh)', 1], ['hot', 'حمل ثابت (W)', 1]];
let tab = 'curves', store = null, cur = 'cl_a';

const css = `#fa-launch{position:fixed;right:12px;top:94px;z-index:18;border:1px solid #ff9f1c;background:linear-gradient(145deg,#2b1c08,#150e04);color:#fff2dc;border-radius:14px;padding:10px 13px;font-weight:800;cursor:pointer;box-shadow:0 5px 24px #0009}
body.flight-pro-open #fa-launch,body.drawer-open #fa-launch,body.fa-open #fa-launch{display:none!important}
#fa-panel{display:none;position:fixed;inset:46px 8px 8px 8px;z-index:30;background:rgba(13,21,34,.97);border:1px solid #ff9f1c66;border-radius:16px;color:#e8edf5;overflow:auto;padding:10px;font:14px/1.6 system-ui,sans-serif;direction:rtl}
body.fa-open #fa-panel{display:block}
#fa-panel button,#fa-panel select,#fa-panel input,#fa-panel textarea{font:inherit;color:#e8edf5;background:#0e1a2a;border:1px solid #35d0ff55;border-radius:9px;padding:6px 9px}
#fa-panel button{cursor:pointer}#fa-panel button.on{background:#ff9f1c;color:#111;font-weight:800}
.fa-g{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:6px;margin:8px 0}.fa-g label{font-size:12px;color:#9fb3cc;display:flex;flex-direction:column;gap:2px}
.fa-t{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0}.fa-cv{width:100%;height:220px;display:block;background:#08111d;border-radius:10px;margin:6px 0}
.fa-k{display:grid;grid-template-columns:1fr 1fr;gap:4px 10px;font-size:13px}.fa-k b{color:#35d0ff}
.fa-d{font-size:11px;color:#ffb27a;margin-top:8px}.fa-row{display:flex;gap:6px;align-items:center;margin:4px 0;flex-wrap:wrap}.fa-row span{flex:1}
#fa-out{width:100%;height:120px;direction:ltr;font:11px monospace}`;

function nice(lo, hi, n = 5) {
  if (!(hi > lo)) { hi = lo + 1; }
  const raw = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
  const st = (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p;
  return {lo: Math.floor(lo / st) * st, hi: Math.ceil(hi / st) * st, st};
}
function plot(cv, ser, o) {
  const dpr = root.devicePixelRatio || 1, W = cv.clientWidth || 320, H = cv.clientHeight || 220;
  cv.width = W * dpr; cv.height = H * dpr;
  const x = cv.getContext('2d'); x.scale(dpr, dpr); x.clearRect(0, 0, W, H);
  const xs = ser.flatMap(s => s.x).filter(Number.isFinite), ys = ser.flatMap(s => s.y).filter(Number.isFinite);
  if (!xs.length || !ys.length) { x.fillStyle = '#9fb3cc'; x.fillText('لا توجد نقاط صالحة (تحت سرعة الانهيار؟)', 12, 24); return; }
  const X = nice(Math.min(...xs), Math.max(...xs)), Y = nice(Math.min(...ys, o.y0 === 0 ? 0 : Infinity), Math.max(...ys));
  const L = 44, Rr = 10, T = 18, B = 34, px = v => L + (v - X.lo) / (X.hi - X.lo) * (W - L - Rr), py = v => H - B - (v - Y.lo) / (Y.hi - Y.lo) * (H - T - B);
  x.font = '10px sans-serif'; x.strokeStyle = '#ffffff14'; x.fillStyle = '#9fb3cc';
  for (let v = X.lo; v <= X.hi + 1e-9; v += X.st) { x.beginPath(); x.moveTo(px(v), T); x.lineTo(px(v), H - B); x.stroke(); x.fillText(+v.toFixed(3), px(v) - 8, H - B + 12); }
  for (let v = Y.lo; v <= Y.hi + 1e-9; v += Y.st) { x.beginPath(); x.moveTo(L, py(v)); x.lineTo(W - Rr, py(v)); x.stroke(); x.fillText(+v.toFixed(3), 4, py(v) + 3); }
  x.fillStyle = '#cfe3ff'; x.fillText(o.xl, W / 2 - 30, H - 6); x.fillText(o.yl, 4, 11);
  ser.forEach((s, i) => {
    x.strokeStyle = s.c; x.lineWidth = 2; x.beginPath(); let pen = false;
    s.x.forEach((v, k) => { if (!Number.isFinite(s.y[k])) { pen = false; return; } pen ? x.lineTo(px(v), py(s.y[k])) : x.moveTo(px(v), py(s.y[k])); pen = true; });
    x.stroke(); x.fillStyle = s.c; if (s.n) x.fillText(s.n, W - 110, T + 12 * i);
  });
  (o.marks || []).forEach(m => { if (!m) return; x.fillStyle = '#00ff88'; x.beginPath(); x.arc(px(m.x), py(m.y), 4, 0, 7); x.fill(); x.fillText(m.t, px(m.x) + 6, py(m.y) - 6); });
}

function readP() {
  const P = {foil: $('fa-foil').value};
  FIELDS.forEach(([k]) => { const v = parseFloat($('fa-' + k).value); P[k] = Number.isFinite(v) ? v : DEFAULTS[k]; });
  P.m = Math.min(5000, Math.max(.01, P.m)); P.S = Math.min(500, Math.max(.01, P.S));
  P.AR = Math.min(30, Math.max(1, P.AR)); P.e = P.e <= 0 ? 0 : Math.min(1.2, Math.max(.4, P.e));
  P.clmax = Math.min(3, Math.max(.4, P.clmax)); P.cd0o = Math.min(2, Math.max(0, P.cd0o));
  P.h = Math.min(20000, Math.max(0, P.h)); P.V = Math.min(250, Math.max(1, P.V));
  P.eta = Math.min(1, Math.max(.05, P.eta)); P.Pel = Math.min(1000000, Math.max(1, P.Pel));
  P.T0 = Math.min(100000, Math.max(.1, P.T0)); P.Wh = Math.min(100000, Math.max(0, P.Wh));
  P.hot = Math.min(100000, Math.max(0, P.hot));
  return P;
}
function setP(P) { FIELDS.forEach(([k]) => { if (P[k] != null) $('fa-' + k).value = +(+P[k]).toFixed(4); }); if (P.foil && FOILS[P.foil]) $('fa-foil').value = P.foil; }
function fromDesign() {
  try {
    const d = root.compute(), P = {};
    const kg = d.type === 'human' || d.type === 'hover' ? d.M : d.mass / 1000;
    if (kg > 0) P.m = kg; if (d.S > 0) P.S = d.S; if (d.clmax > 0) P.clmax = d.clmax;
    if (d.sel && d.sel.battery && d.type !== 'human' && d.type !== 'hover') {
      const b = d.sel.battery, V = b.s * 3.7;
      if (d.thrust > 0) P.T0 = d.thrust / 1000 * G; if (d.amps > 0) P.Pel = d.amps * V;
      if (b.mah > 0) P.Wh = b.mah / 1000 * V;
    }
    setP(P); return true;
  } catch (e) { return false; }
}

function kv(rows) { return '<div class="fa-k">' + rows.map(r => `<div>${r[0]}</div><b>${r[1]}</b>`).join('') + '</div>'; }
function render() {
  const P = readP(), body = $('fa-body');
  document.querySelectorAll('[data-fa]').forEach(b => b.classList.toggle('on', b.dataset.fa === tab));
  const at = isa(P.h), V = P.V;
  if (tab === 'curves') {
    const opts = [['cl_a', 'CL – α'], ['polar', 'القطب CL – CD'], ['ld', 'L/D – α'], ['cd_a', 'CD – α']];
    body.innerHTML = '<div class="fa-t">' + opts.map(o => `<button data-ch="${o[0]}" class="${cur === o[0] ? 'on' : ''}">${o[1]}</button>`).join('') + '</div><canvas id="fa-c1" class="fa-cv"></canvas><div id="fa-i"></div>';
    document.querySelectorAll('[data-ch]').forEach(b => b.onclick = () => { cur = b.dataset.ch; render(); });
    const a = [], cl = [], cd = [], ld = []; let bi = 0;
    for (let d = -8; d <= 25; d += .5) { const c = coeffs(P, d, at, V); a.push(d); cl.push(c.CL); cd.push(c.CD); ld.push(c.CL / c.CD); }
    ld.forEach((v, i) => { if (v > ld[bi]) bi = i; });
    const m = {x: a[bi], y: ld[bi], t: 'L/D=' + fx(ld[bi], 1)};
    const cfg = {cl_a: [[{x: a, y: cl, c: '#35d0ff'}], {xl: 'α (deg)', yl: 'CL'}], cd_a: [[{x: a, y: cd, c: '#ff9f1c'}], {xl: 'α (deg)', yl: 'CD', y0: 0}],
      ld: [[{x: a, y: ld, c: '#00ff88'}], {xl: 'α (deg)', yl: 'L/D', marks: [m]}],
      polar: [[{x: cd, y: cl, c: '#35d0ff'}], {xl: 'CD', yl: 'CL', marks: [{x: cd[bi], y: cl[bi], t: 'L/D max'}]}]}[cur];
    plot($('fa-c1'), cfg[0], cfg[1]);
    const c0 = coeffs(P, 0, at, V);
    $('fa-i').innerHTML = kv([['رينولدز', fx(c0.Re, 0)], ['ماخ', fx(c0.M, 3)], ['أفضل L/D', fx(ld[bi], 1) + ' عند ' + a[bi] + '°'], ['e المستخدم', fx(eOf(P), 2)]]);
  } else if (tab === 'perf') {
    const p = perf(P, P.h), c = ceilings(P), v = p.pts.map(q => q.V);
    body.innerHTML = '<canvas id="fa-c1" class="fa-cv"></canvas><canvas id="fa-c2" class="fa-cv"></canvas><div id="fa-i"></div>';
    plot($('fa-c1'), [{x: v, y: p.pts.map(q => q.Preq), c: '#ff5555', n: 'مطلوبة'}, {x: v, y: p.pts.map(q => q.Pav), c: '#00ff88', n: 'متاحة'}], {xl: 'V (m/s)', yl: 'القدرة (W)', y0: 0});
    plot($('fa-c2'), [{x: v, y: p.pts.map(q => q.roc), c: '#35d0ff', n: 'معدل الصعود'}, {x: v, y: p.pts.map(q => -q.sink), c: '#ff9f1c', n: 'معدل الهبوط (انزلاق)'}], {xl: 'V (m/s)', yl: 'm/s', marks: [p.maxROC && {x: p.maxROC.V, y: p.maxROC.roc, t: 'ROC max'}]});
    $('fa-i').innerHTML = kv([['سرعة الانهيار', fx(p.Vs, 1) + ' m/s'], ['أفضل انزلاق', p.bestLD ? fx(p.bestLD.LD, 1) + ' @ ' + fx(p.bestLD.V, 1) : '—'],
      ['أقل هبوط', p.minSink ? fx(p.minSink.sink, 2) + ' m/s @ ' + fx(p.minSink.V, 1) : '—'], ['أقصى سرعة أفقية', p.vmax ? fx(p.vmax.V, 1) + ' m/s' : 'لا تحلّق أفقياً'],
      ['أقصى صعود', p.maxROC ? fx(p.maxROC.roc, 2) + ' m/s' : '—'], ['السقف العملي / المطلق', fx(c.svc, 0) + ' / ' + fx(c.abs, 0) + ' m'],
      ['مدى الانزلاق من 100م', p.bestLD ? fx(p.bestLD.LD * 100, 0) + ' m' : '—']]);
  } else if (tab === 'endur') {
    const p = perf(P, P.h), ok = p.pts.filter(q => q.Ta >= q.D), v = ok.map(q => q.V);
    body.innerHTML = '<canvas id="fa-c1" class="fa-cv"></canvas><canvas id="fa-c2" class="fa-cv"></canvas><div id="fa-i"></div>';
    plot($('fa-c1'), [{x: v, y: ok.map(q => q.endMin), c: '#35d0ff'}], {xl: 'V (m/s)', yl: 'التحمل (دقيقة)', y0: 0, marks: [p.maxEnd && {x: p.maxEnd.V, y: p.maxEnd.endMin, t: 'أطول تحمل'}]});
    plot($('fa-c2'), [{x: v, y: ok.map(q => q.rangeKm), c: '#00ff88'}], {xl: 'V (m/s)', yl: 'المدى (km)', y0: 0, marks: [p.maxRange && {x: p.maxRange.V, y: p.maxRange.rangeKm, t: 'أبعد مدى'}]});
    $('fa-i').innerHTML = kv([['أطول تحمل', p.maxEnd ? fx(p.maxEnd.endMin, 1) + ' د @ ' + fx(p.maxEnd.V, 1) + ' m/s' : '—'], ['أبعد مدى', p.maxRange ? fx(p.maxRange.rangeKm, 2) + ' km @ ' + fx(p.maxRange.V, 1) + ' m/s' : '—'], ['طاقة قابلة للاستخدام', fx(P.Wh * .8, 1) + ' Wh (80%)']]);
  } else {
    const list = loadAll();
    body.innerHTML = `<div class="fa-row"><input id="fa-name" placeholder="اسم التصميم" style="flex:1"><button id="fa-save">💾 حفظ</button></div>
      <div id="fa-list">${list.length ? list.map((d, i) => `<div class="fa-row"><span>${esc(d.name)}<br><small>${esc((d.date || '').slice(0, 16))}</small></span><button data-ld="${i}">فتح</button><button data-dl="${i}">حذف</button></div>`).join('') : '<small>لا توجد تصاميم محفوظة.</small>'}</div>
      <div class="fa-t"><button id="fa-ej">تصدير JSON</button><button id="fa-ec">تصدير CSV</button><button id="fa-er">تقرير للطباعة</button><button id="fa-im">استيراد JSON</button></div>
      <textarea id="fa-out" placeholder="يظهر هنا المحتوى المُصدَّر (للنسخ اليدوي). للاستيراد: الصق JSON هنا ثم اضغط استيراد."></textarea><div id="fa-msg" class="fa-d"></div>`;
    $('fa-save').onclick = () => { saveCur($('fa-name').value.trim() || 'تصميم ' + new Date().toLocaleString('en-GB')); };
    document.querySelectorAll('[data-ld]').forEach(b => b.onclick = () => restore(list[+b.dataset.ld]));
    document.querySelectorAll('[data-dl]').forEach(b => b.onclick = () => { list.splice(+b.dataset.dl, 1); persist(list); render(); });
    $('fa-ej').onclick = () => deliver('flight_design.json', 'application/json', JSON.stringify(snapshot('export'), null, 1));
    $('fa-ec').onclick = () => deliver('flight_analysis.csv', 'text/csv', toCSV());
    $('fa-er').onclick = () => deliver('flight_report.html', 'text/html', toReport());
    $('fa-im').onclick = () => { try { restore(JSON.parse($('fa-out').value)); msg('تم الاستيراد.'); } catch (e) { msg('JSON غير صالح.'); } };
  }
}

/* ---------- save / restore / export ---------- */
function loadAll() { try { if (store) return store; return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch (e) { return store || []; } }
function persist(list) { store = list; try { localStorage.setItem(KEY, JSON.stringify(list)); store = null; } catch (e) { msg('تعذّر الحفظ الدائم؛ الحفظ مؤقت لهذه الجلسة.'); } }
function msg(t) { const m = $('fa-msg'); if (m) m.textContent = t; }
function snapshot(name) {
  const parts = {}; try { SLOTS.forEach(([k]) => { const e = $('sel-' + k); if (e) parts[k] = e.value; }); } catch (e) {}
  const P = readP();
  return {schema: 'FlightLab.Design.v1', name, date: new Date().toISOString(), parts, params: P, results: summary(P), disclaimer: DISC};
}
function saveCur(name) { const l = loadAll().slice(); l.unshift(snapshot(name)); persist(l.slice(0, 50)); render(); msg('تم الحفظ.'); }
function restore(d) {
  if (!d || d.schema !== 'FlightLab.Design.v1') { msg('ملف غير متوافق.'); return; }
  try { SLOTS.forEach(([k]) => { const e = $('sel-' + k); if (e && d.parts && d.parts[k] != null) { e.value = d.parts[k]; e.dispatchEvent(new Event('change', {bubbles: true})); } }); } catch (e) {}
  setP(d.params || {}); render(); msg('تم فتح التصميم: ' + d.name);
}
function toCSV() {
  const P = readP(), at = isa(P.h), p = perf(P, P.h), s = summary(P), q = v => '"' + String(v).replace(/"/g, '""') + '"', o = [];
  o.push('# ' + DISC); o.push('section,key,value');
  Object.entries(P).forEach(([k, v]) => o.push(`params,${k},${q(v)}`));
  Object.entries(s).forEach(([k, v]) => o.push(`results,${k},${q(typeof v === 'object' ? JSON.stringify(v) : v)}`));
  o.push(''); o.push('polar: alpha_deg,CL,CD,LD,Re,Mach');
  for (let d = -8; d <= 25; d += 1) { const c = coeffs(P, d, at, P.V); o.push([d, c.CL.toFixed(4), c.CD.toFixed(5), (c.CL / c.CD).toFixed(2), c.Re.toFixed(0), c.M.toFixed(3)].join(',')); }
  o.push(''); o.push('sweep: V_mps,CL,CD,LD,drag_N,thrust_av_N,P_req_W,roc_mps,endurance_min,range_km');
  p.pts.forEach((x, i) => { if (i % 4 === 0) o.push([x.V, x.CL, x.CD, x.LD, x.D, x.Ta, x.Preq, x.roc, x.endMin, x.rangeKm].map(v => Number.isFinite(v) ? (+v).toFixed(4) : '').join(',')); });
  try { const d = root.compute(); if (d.bom) { o.push(''); o.push('bom: category,name,qty,weight_g,cost'); d.bom.forEach(b => o.push([q(b.cat), q(b.n), b.qty, b.w, b.c].join(','))); } } catch (e) {}
  return '\ufeff' + o.join('\n');
}
function toReport() {
  const s = summary(readP()), P = readP(), t = o => '<table>' + Object.entries(o).map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(typeof v === 'object' ? JSON.stringify(v) : v)}</td></tr>`).join('') + '</table>';
  return `<!DOCTYPE html><html lang="ar" dir="rtl"><meta charset="utf-8"><title>تقرير التصميم</title><style>body{font:14px system-ui;margin:24px}table{border-collapse:collapse;margin:8px 0}td{border:1px solid #bbb;padding:3px 10px}.w{color:#a33;font-size:12px}</style><h2>تقرير مختبر الطيران</h2><p class="w">${DISC}</p><h3>المدخلات</h3>${t(P)}<h3>النتائج</h3>${t(s)}<p>${new Date().toLocaleString('en-GB')}</p></html>`;
}
async function deliver(name, mime, text) {
  const out = $('fa-out'); if (out) out.value = text;
  try { const f = new File([text], name, {type: mime}); if (navigator.canShare && navigator.canShare({files: [f]})) { await navigator.share({files: [f], title: name}); msg('تمت المشاركة.'); return; } } catch (e) {}
  let copied = false; try { await navigator.clipboard.writeText(text); copied = true; } catch (e) {}
  try { const u = URL.createObjectURL(new Blob([text], {type: mime})), a = document.createElement('a'); a.href = u; a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 4000); } catch (e) {}
  msg((copied ? 'نُسخ المحتوى إلى الحافظة. ' : '') + 'إن لم يبدأ التنزيل فانسخ النص من الصندوق أعلاه.');
}

/* ---------- mount ---------- */
function mount() {
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const b = document.createElement('button'); b.id = 'fa-launch'; b.type = 'button'; b.innerHTML = '📊 <b>مختبر التحليل</b>'; document.body.appendChild(b);
  const p = document.createElement('section'); p.id = 'fa-panel';
  p.innerHTML = `<div class="fa-row"><b style="flex:1;color:#ff9f1c">FLIGHT ANALYSIS LAB</b><button id="fa-sync">⟳ من التصميم</button><button id="fa-close">✕</button></div>
  <details><summary>المعاملات</summary><div class="fa-g">${FIELDS.map(f => `<label>${f[1]}<input id="fa-${f[0]}" type="number" step="${f[2]}" value="${DEFAULTS[f[0]]}"></label>`).join('')}
  <label>شكل المقطع<select id="fa-foil">${Object.entries(FOILS).map(([k, v]) => `<option value="${k}">${v.n}</option>`).join('')}</select></label></div></details>
  <nav class="fa-t"><button data-fa="curves">📈 المنحنيات</button><button data-fa="perf">🛫 الأداء</button><button data-fa="endur">🔋 التحمل والمدى</button><button data-fa="save">💾 حفظ وتصدير</button></nav>
  <div id="fa-body"></div><div class="fa-d">${DISC}</div>`;
  document.body.appendChild(p);
  b.onclick = () => { fromDesign(); document.body.classList.add('fa-open'); render(); };
  $('fa-close').onclick = () => document.body.classList.remove('fa-open');
  $('fa-sync').onclick = () => { fromDesign(); render(); };
  p.querySelectorAll('[data-fa]').forEach(x => x.onclick = () => { tab = x.dataset.fa; render(); });
  p.addEventListener('change', e => { if (e.target.id && e.target.id.startsWith('fa-') && tab !== 'save') render(); });
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount); else mount();
})(typeof window !== 'undefined' ? window : globalThis);

;setTimeout(function(){var d=document.createElement("div");d.textContent="اختبار الطيران";d.style.cssText="position:fixed;top:0;left:0;z-index:2147483647;background:#ffd54f;color:#000;padding:4px 8px;pointer-events:none";document.body.appendChild(d)},500);
