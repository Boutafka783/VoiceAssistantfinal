import os
import re

PKG_DIR = "app/src/main/java/com/zevorix/assistant"
MANIFEST = "app/src/main/AndroidManifest.xml"

def replace_once(file_path, old, new, silent_if_exists=False, required=True):
    """Replace exactly one occurrence of `old`. Fails loudly instead of silently skipping.

    - silent_if_exists: if `new` is already in the file, do nothing (idempotent re-runs).
    - required: raise if the anchor is missing; with required=False a missing anchor returns False.
    - An anchor that appears more than once always raises (ambiguous).
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()
    if silent_if_exists and new in content:
        return True
    count = content.count(old)
    if count == 0:
        if required:
            raise RuntimeError(f"Anchor not found in {file_path}: {old!r}")
        return False
    if count > 1:
        raise RuntimeError(f"Anchor appears {count} times in {file_path}: {old!r}")
    content = content.replace(old, new, 1)
    with open(file_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    return True


def register_activity(name):
    """Register .<name> in AndroidManifest.xml (skips if already declared; raises if </application> is missing/ambiguous)."""
    with open(MANIFEST, "r", encoding="utf-8") as f:
        manifest = f.read()
    if re.search(r'android:name\s*=\s*"(?:com\.zevorix\.assistant)?\.?' + re.escape(name) + r'"', manifest):
        print(f">> {name} already declared in manifest - skipping")
        return
    block = (
        f'    <!-- {name} -->\n'
        f'    <activity\n'
        f'        android:name=".{name}"\n'
        f'        android:exported="false"\n'
        f'        android:hardwareAccelerated="true"\n'
        f'        android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode"\n'
        f'        android:theme="@style/Theme.VoiceAssistant" />\n\n'
        f'</application>'
    )
    replace_once(MANIFEST, "</application>", block, silent_if_exists=True, required=True)
    print(f">> Registered {name} in AndroidManifest.xml")

print(">> Applying Flight Lab v4 patch (adds Rotor-man: standing man + single overhead rotor, VTOL, stand/lie buttons)...")

# ---------------------------------------------------------------------------
# 1) flight_sim.html  (v2)
#    - 11 component categories (frame, wing, tail, battery, motor, prop, ESC,
#      servos, flight controller, radio link, camera)
#    - live engineering checks (TWR, wing loading, stall speed, ESC/battery limits...)
#    - bill of materials with weight + cost
#    - offline build guide generated from the chosen parts (+ AI guide on top)
#    - real throttle control, lift/drag/stall physics, quadcopter mode, crash + failsafe
# ---------------------------------------------------------------------------
html_content = r'''<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<title>مختبر هندسة الطيران</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<style>
:root{--bg:#0a0f18;--panel:rgba(13,21,34,.95);--border:rgba(53,208,255,.4);--text:#e8edf5;--accent:#35d0ff;--orange:#ff9f1c;--warn:#ff5555;--good:#00ff88}
*{box-sizing:border-box}
body,html{margin:0;height:100%;background:var(--bg);color:var(--text);font-family:system-ui,sans-serif;overflow:hidden;-webkit-user-select:none;user-select:none}
#canvas-container{position:absolute;inset:0;z-index:1}
.panel{background:var(--panel);border:1px solid var(--border);border-radius:8px}
#hud{position:absolute;top:84px;right:8px;z-index:2;padding:6px 10px;font-family:monospace;font-size:.78rem;text-align:right;pointer-events:none;line-height:1.35;max-width:46vw}
#hud .val{color:var(--accent);font-weight:bold}.warn{color:var(--warn);font-weight:bold}.good{color:var(--good);font-weight:bold}
#hud hr{border:0;border-top:1px solid #333;margin:4px 0}
#toolbar{position:absolute;top:6px;left:6px;right:6px;z-index:3;display:flex;gap:6px;justify-content:center}
.tbtn{padding:7px 10px;background:var(--panel);border:1px solid var(--border);color:var(--text);border-radius:8px;font-size:.8rem;cursor:pointer}
#builder-panel{position:fixed;top:88px;left:0;z-index:6;padding:10px;display:flex;flex-direction:column;gap:6px;width:min(250px,78vw);max-height:calc(100% - 190px);overflow-y:auto;border-radius:0 12px 12px 0;border-left:0;transform:translateX(-104%);transition:transform .25s ease;visibility:hidden}
body.drawer-open #builder-panel{transform:translateX(0);visibility:visible}
#side-btn{position:fixed;top:94px;left:0;z-index:7;width:42px;height:58px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;background:var(--panel);border:1px solid var(--border);border-left:0;border-radius:0 12px 12px 0;color:var(--text);font-size:1.25rem;cursor:pointer;transition:left .25s ease;touch-action:manipulation}
#side-btn small{font-size:.6rem;color:var(--accent)}
body.drawer-open #side-btn{left:min(250px,78vw)}
.row{display:flex;flex-direction:column;gap:2px}
.row label{font-size:.72rem;color:#9fb0c5}
.row select{padding:4px;border-radius:4px;border:1px solid var(--border);background:#060a12;color:#fff;font-size:.75rem}
.row select:disabled{opacity:.35}
#part-info{font-size:.72rem;line-height:1.4;color:#cfe;background:#0c1a28;border-radius:6px;padding:6px;display:none}
#checks{position:absolute;bottom:92px;right:8px;z-index:2;max-width:52vw;font-size:.7rem;line-height:1.35;padding:6px 8px;max-height:30vh;overflow-y:auto}
#checks div{margin-bottom:3px}
#ai-panel{position:absolute;bottom:92px;left:8px;z-index:2;width:210px;display:flex;flex-direction:column;gap:5px}
#ai-input{width:100%;padding:7px;border-radius:6px;border:1px solid var(--border);background:var(--panel);color:var(--text);font-size:.8rem;outline:none}
#ai-btn{padding:7px;background:var(--accent);color:#000;border:0;border-radius:6px;font-weight:bold;cursor:pointer;font-size:.82rem}
#ai-result{font-size:.72rem;color:var(--orange);background:var(--panel);padding:5px;border-radius:6px;display:none;border:1px solid var(--orange)}
#msg{position:absolute;top:38%;left:0;right:0;text-align:center;z-index:5;font-size:1.3rem;font-weight:bold;color:var(--warn);text-shadow:0 0 8px #000;pointer-events:none;display:none}
.modal{position:absolute;inset:0;background:rgba(0,0,0,.82);z-index:100;display:none;justify-content:center;align-items:center;padding:14px;backdrop-filter:blur(4px)}
.modal-box{background:var(--panel);border:2px solid var(--accent);border-radius:12px;padding:16px;max-width:560px;width:100%;max-height:86vh;overflow-y:auto}
.modal-box h2{margin:0 0 8px;color:var(--accent);text-align:center;border-bottom:1px solid #333;padding-bottom:8px;font-size:1.1rem}
.modal-box h3{color:var(--orange);font-size:.95rem;margin:14px 0 6px}
.modal-box p,.modal-box li{line-height:1.7;font-size:.88rem;color:#d5deea}
.modal-box ol,.modal-box ul{padding-right:20px;margin:0}
.modal-box li{margin-bottom:6px;border-bottom:1px dashed #2a3442;padding-bottom:6px}
table{width:100%;border-collapse:collapse;font-size:.8rem}
td,th{padding:4px 6px;border-bottom:1px solid #2a3442;text-align:right}
th{color:var(--accent)}
.closebtn{width:100%;padding:11px;background:var(--accent);color:#000;border:0;border-radius:8px;font-weight:bold;font-size:1rem;margin-top:14px;cursor:pointer}
#controls{position:absolute;bottom:12px;left:12px;right:12px;z-index:2;display:flex;justify-content:space-between;align-items:flex-end;pointer-events:none}
.cg{display:flex;gap:8px;pointer-events:auto;align-items:flex-end}
.bc{width:50px;height:50px;border-radius:50%;border:2px solid var(--border);background:var(--panel);color:var(--text);font-size:1.15rem;display:flex;justify-content:center;align-items:center;cursor:pointer;touch-action:none}
#thr-wrap{display:flex;flex-direction:column;align-items:center;gap:4px}
#throttle-bar{width:26px;height:90px;background:var(--panel);border:2px solid var(--border);border-radius:8px;position:relative;overflow:hidden;touch-action:none}
#throttle-fill{position:absolute;bottom:0;left:0;right:0;background:var(--accent);height:0}
#throttle-text{font-family:monospace;font-size:.85rem}

#canvas-container{touch-action:none}
#toolbar{flex-direction:column;align-items:center;gap:4px}
#stepper,#tools{display:flex;gap:6px;justify-content:center}
#tools{flex-wrap:wrap}
#tools .tbtn{padding:4px 9px;font-size:.72rem}
.hbtn{display:none}
body.human.stage-fly .hbtn{display:block}
.hbtn.on{background:var(--warn);color:#000;font-weight:bold}
body.human.stage-fly #checks{display:none}
body.human.stage-fly #hud{background:rgba(13,21,34,.55);font-size:.68rem}
.st.on{background:var(--accent);color:#000;font-weight:bold}
#banner{display:none;position:absolute;top:84px;left:8px;right:8px;z-index:4;padding:8px 10px;font-size:.8rem;line-height:1.5;border-color:var(--orange);pointer-events:none}
#tray{display:none;position:absolute;bottom:10px;left:8px;right:8px;z-index:4;padding:8px}
body.stage-build #banner,body.stage-build #tray{display:block}
body.stage-build #hud,body.stage-build #checks,body.stage-build #ai-panel,body.stage-build #side-btn,body.stage-build #controls,body.stage-select #controls,body.stage-fly #ai-panel,body.stage-fly #side-btn{display:none}
#chips{display:flex;gap:6px;overflow-x:auto;padding-bottom:6px}
.chip{flex:0 0 auto;min-width:78px;padding:5px 8px;border:1px solid var(--border);border-radius:8px;background:#0c1a28;text-align:center;font-size:.72rem;cursor:pointer}
.chip small{color:#9fb0c5}
.chip.sel{border-color:var(--good);background:#0b3a2a}.chip.done{opacity:.35}.chip.hint{border-color:var(--orange);background:#3a2a0b}
#tray-actions{display:flex;gap:8px;align-items:center}
.abtn{padding:7px 10px;border:0;border-radius:6px;background:var(--accent);color:#000;font-weight:bold;font-size:.8rem;cursor:pointer}
#prog{margin-right:auto;font-family:monospace;color:var(--accent)}
.hvb{width:64px;padding:6px 2px;text-align:center;font-size:.7rem;background:var(--panel);border:1px solid var(--border);border-radius:10px;cursor:pointer;touch-action:manipulation;line-height:1.25}
.hvb span{display:block;font-size:1.25rem}
.hvb.on{background:var(--accent);color:#000;font-weight:bold}
#hv-bar{display:none;position:absolute;left:8px;bottom:84px;z-index:3;flex-direction:column;gap:6px}
body.hover.stage-fly #hv-bar{display:flex}
body.hover #t-launch,body.hover #t-vtol{display:none!important}
</style>
</head>
<body>
<div id="canvas-container"></div>
<div id="toolbar">
  <div id="stepper">
    <div class="tbtn st" id="st-select">① اختيار القطع</div>
    <div class="tbtn st" id="st-build">② التركيب</div>
    <div class="tbtn st" id="st-fly">③ الاختبار</div>
  </div>
  <div id="tools">
    <button class="tbtn" id="zx-lang" type="button" data-zx-skip onclick="zxToggle()">🌐 EN</button>
    <div class="tbtn" id="t-guide">📘 الدليل</div>
    <div class="tbtn" id="t-bom">📋 القائمة</div>
    <div class="tbtn" id="t-reset">↺ إعادة</div>
    <div class="tbtn hbtn" id="t-launch">🏃 ركض</div>
    <div class="tbtn hbtn" id="t-chute">🪂 مظلة</div>
    <div class="tbtn hbtn" id="t-fail">⛔ تعطل المحرك</div>
    <div class="tbtn hbtn" id="t-cam">🎥 كاميرا</div>
    <div class="tbtn hbtn" id="t-vtol">🚁 رفع: تشغيل</div>
  </div>
</div>
<div id="hv-bar">
  <div class="hvb" id="t-stand"><span>🧍</span>وقوف</div>
  <div class="hvb" id="t-lie"><span>🛌</span>استلقاء</div>
  <div class="hvb" id="t-hold"><span>⚓</span><b id="hold-lbl">تحويم آلي</b></div>
  <div class="hvb" id="t-land"><span>🛬</span>هبوط</div>
</div>
<div id="banner" class="panel"></div>
<div id="tray" class="panel">
  <div id="chips"></div>
  <div id="tray-actions"><button class="abtn" id="auto-btn">🤖 تركيب آلي</button><button class="abtn" id="build-reset" style="background:#9fb0c5">↺ فك الكل</button><span id="prog"></span></div>
</div>

<div id="side-btn" title="القطع"><span id="side-ico">🧩</span><small>القطع</small></div>

<div id="hud" class="panel">
  السرعة: <span class="val" id="hud-speed">0</span> km/h<br>
  الارتفاع: <span class="val" id="hud-alt">0</span> m<br>
  البعد: <span class="val" id="hud-dist">0</span> m<br>
  <hr>
  الوزن: <span class="val" id="hud-weight">0</span> <span id="u-w">g</span><br>
  الدفع: <span class="val" id="hud-thrust">0</span> <span id="u-t">g</span><br>
  TWR: <span id="hud-twr">0</span><br>
  <span id="row-wl">تحميل الجناح: <span class="val" id="hud-wl">0</span> g/dm²<br>
  سرعة الانهيار: <span class="val" id="hud-stall">0</span> km/h<br></span>
  <span id="row-h" style="display:none">باع الجناح: <span class="val" id="hud-span">0</span> m<br>
  انزلاق L/D: <span class="val" id="hud-ld">0</span><br>
  قدرة الذروة: <span class="val" id="hud-pw">0</span> kW<br>
  معدل الصعود: <span class="val" id="hud-roc">0</span> m/s<br>
  <span id="row-v">دفع الرفع: <span class="val" id="hud-vt">0</span> kgf<br>
  زمن التحويم: <span class="val" id="hud-hv">0</span> د<br></span></span>
  <span id="row-hv" style="display:none">قطر الدوار: <span class="val" id="hud-rd">0</span> m<br>
  قدرة التحويم: <span class="val" id="hud-hp">0</span> kW<br>
  ثروتل التحويم: <span class="val" id="hud-ht">0</span>%<br>
  الوضعية: <span class="val" id="hud-pose">وقوف</span><br>
  الارتفاع المستهدف: <span class="val" id="hud-hold">—</span><br></span>
  البطارية: <span class="val" id="hud-bat">100</span>%<br>
  زمن الطيران: <span class="val" id="hud-time">0</span> د<br>
  المدى: <span class="val" id="hud-range">0</span> كم<br>
  التكلفة: <span class="val" id="hud-cost">0</span>$
</div>

<div id="builder-panel" class="panel"></div>
<div id="checks" class="panel"></div>

<div id="ai-panel">
  <input type="text" id="ai-input" placeholder="مثال: طائرة للمبتدئين تطير 15 دقيقة">
  <button id="ai-btn">✨ مهندس الطيران AI</button>
  <div id="ai-result"></div>
</div>

<div id="msg"></div>

<div id="guide-modal" class="modal"><div class="modal-box">
  <h2>📘 دليل تصنيع الطائرة</h2>
  <div id="guide-body"></div>
  <button class="closebtn" onclick="document.getElementById('guide-modal').style.display='none'">فهمت!</button>
</div></div>

<div id="bom-modal" class="modal"><div class="modal-box">
  <h2>📋 قائمة القطع والتكلفة</h2>
  <div id="bom-body"></div>
  <button class="closebtn" onclick="document.getElementById('bom-modal').style.display='none'">إغلاق</button>
</div></div>

<div id="controls">
  <div class="cg"><div class="bc" id="btn-pitch-down">⬇️</div><div class="bc" id="btn-pitch-up">⬆️</div></div>
  <div class="cg" id="thr-wrap">
    <div class="bc" id="btn-thr-up" style="width:40px;height:40px">＋</div>
    <div id="throttle-bar"><div id="throttle-fill"></div></div>
    <div id="throttle-text">0%</div>
    <div class="bc" id="btn-thr-down" style="width:40px;height:40px">－</div>
  </div>
  <div class="cg"><div class="bc" id="btn-roll-left">⬅️</div><div class="bc" id="btn-roll-right">➡️</div></div>
</div>

<script>
const $ = id => document.getElementById(id);

/* ======================= كتالوج القطع ======================= */
// w = الوزن بالغرام، c = السعر التقريبي بالدولار
const PARTS = {
  frame: {
    plane: {n:'طائرة تدريب', w:350, c:35, type:'plane', cd:.035, d:'هيكل من الفوم أو البلسا. أسهل نوع للمبتدئين: مستقرة وتسامح الأخطاء.'},
    wing:  {n:'جناح طائر (Flying Wing)', w:250, c:30, type:'wing', cd:.03, d:'بدون ذيل؛ التحكم بالـ Elevons (سيرفوهان على الجناح). سريعة وقليلة السحب لكن تحتاج متحكم طيران أو خبرة.'},
    cargo: {n:'طائرة شحن ثقيلة', w:900, c:90, type:'plane', cd:.05, d:'هيكل كبير يحمل أوزاناً أكثر. تحتاج محركاً قوياً وجناحاً كبيراً.'},
    quad:  {n:'كوادكوبتر (درون)', w:300, c:40, type:'quad', cd:.08, d:'4 محركات ومراوح، بلا جناح ولا ذيل. تحلق وتحوم في مكانها لكنها تحتاج متحكم طيران إلزامياً في الواقع.'},
    human: {n:'إنسان بجناح على الظهر (Wingpack)', w:3500, c:180, type:'human', cd:.03, d:'طيار بشري يطير مستلقياً: جناح قابل للطي داخل حقيبة الظهر مع محرك ومروحة خلفية وبطارية داخل الحقيبة. اختر وزنك من القائمة وسيُحسب باع الجناح ومساحته من وزنك الكلي. للمحاكاة والتعلم فقط.'},
    hover: {n:'رجل واقف بمروحة علوية (Rotor-man)', w:4200, c:260, type:'hover', cd:.03, d:'رجل شبه واقعي يقف تحت دوار واحد فوق رأسه على عمود مفصلي بحقيبة الظهر: يقلع ويحوم ويهبط عمودياً، ثم يستلقي أفقياً بزر لينطلق للأمام بسرعة أكبر. اختر وزنك من القائمة.'}
  },
  wing: {
    trainer:{n:'جناح تدريب مستوٍ', w:120, c:20, S:.28, clmax:1.4, k:.06, d:'مقطع Clark-Y مسطح من الأسفل: رفع عالي وسرعة انهيار منخفضة. مثالي للتعلم.'},
    glider: {n:'جناح شراعي طويل', w:160, c:30, S:.30, clmax:1.3, k:.03, d:'نسبة باع/وتر عالية = سحب مستحث قليل = طيران طويل بطاقة أقل، لكنه هش.'},
    sport:  {n:'جناح رياضي صغير', w:110, c:22, S:.18, clmax:1.1, k:.07, d:'مساحة صغيرة = سرعة عالية لكن سرعة الانهيار عالية والهبوط أصعب.'},
    big:    {n:'جناح كبير للشحن', w:350, c:55, S:.60, clmax:1.4, k:.05, d:'مساحة كبيرة تحمل وزناً أكبر. يحتاج عارضة كربون (spar) لتقويته.'}
  },
  tail: {
    conv: {n:'ذيل تقليدي', w:40, c:8, stab:1, d:'مثبت أفقي + زعنفة عمودية: أفضل ثبات في الاتجاه والميلان.'},
    vtail:{n:'ذيل V', w:35, c:10, stab:.85, d:'سطحان مائلان يعملان كمصعد ودفة معاً: أخف وسحب أقل لكن خلط الإشارات (mixing) مطلوب.'},
    none: {n:'بدون ذيل', w:0, c:0, stab:0, d:'مناسب للجناح الطائر فقط. مع هيكل عادي ستكون الطائرة غير مستقرة.'}
  },
  battery: {
    '1s':    {n:'1S 500mAh LiPo',        w:14,   c:5,   mah:500,   cmax:20, s:1, chem:'LiPo',   d:'3.7V: للطائرات والدرونات الصغيرة جداً (Micro) مع المحركات الصغيرة.'},
    '2s':    {n:'2S 1000mAh LiPo',       w:70,   c:10,  mah:1000,  cmax:20, s:2, chem:'LiPo',   d:'7.4V: خفيفة للطائرات الصغيرة.'},
    '2s22':  {n:'2S 2200mAh LiPo',       w:120,  c:14,  mah:2200,  cmax:25, s:2, chem:'LiPo',   d:'7.4V: سعة أكبر لزمن طيران أطول مع محركات صغيرة.'},
    '3s':    {n:'3S 1500mAh LiPo',       w:130,  c:18,  mah:1500,  cmax:25, s:3, chem:'LiPo',   d:'11.1V: التوازن الأفضل للمبتدئين.'},
    '3s22':  {n:'3S 2200mAh LiPo',       w:185,  c:24,  mah:2200,  cmax:30, s:3, chem:'LiPo',   d:'11.1V: اختيار شائع للطائرات المتوسطة.'},
    '3s30':  {n:'3S 3000mAh LiPo',       w:250,  c:32,  mah:3000,  cmax:25, s:3, chem:'LiPo',   d:'11.1V: سعة كبيرة لزمن طيران جيد.'},
    '3sli':  {n:'3S 3000mAh Li-ion',     w:150,  c:22,  mah:3000,  cmax:3,  s:3, chem:'Li-ion', vmin:3.0, d:'خلايا 18650 خفيفة وطويلة المدى، لكنها لا تعطي تياراً عالياً (حد ~9A). للطائرات الشراعية والمستكشفة.'},
    '4s':    {n:'4S 2200mAh LiPo',       w:250,  c:32,  mah:2200,  cmax:30, s:4, chem:'LiPo',   d:'14.8V: قدرة أعلى وزمن أطول، وزنها أكبر.'},
    '4s15r': {n:'4S 1500mAh سباق (75C)', w:175,  c:22,  mah:1500,  cmax:75, s:4, chem:'LiPo',   d:'تفريغ عالٍ جداً للدرونات السريعة؛ سعتها صغيرة فزمن الطيران قصير.'},
    '4s33':  {n:'4S 3300mAh LiPo',       w:340,  c:42,  mah:3300,  cmax:30, s:4, chem:'LiPo',   d:'14.8V: للطائرات الأثقل أو الدرونات التي تحمل كاميرا.'},
    '4s50':  {n:'4S 5000mAh LiPo',       w:520,  c:65,  mah:5000,  cmax:25, s:4, chem:'LiPo',   d:'سعة كبيرة للمدى الطويل مع وزن كبير.'},
    '4sli':  {n:'4S 6000mAh Li-ion',     w:400,  c:50,  mah:6000,  cmax:5,  s:4, chem:'Li-ion', vmin:3.0, d:'أطول زمن طيران لكل غرام، بتيار محدود (~30A). مثالية للطيران الطويل بطاقة منخفضة.'},
    '6s':    {n:'6S 5000mAh LiPo',       w:650,  c:80,  mah:5000,  cmax:25, s:6, chem:'LiPo',   d:'22.2V: للطائرات الثقيلة والمحركات الكبيرة.'},
    '6s80':  {n:'6S 8000mAh LiPo',       w:1050, c:130, mah:8000,  cmax:20, s:6, chem:'LiPo',   d:'للشحن الثقيل والرحلات الطويلة؛ ثقيلة جداً على الهياكل الصغيرة.'},
    '3s13r': {n:'3S 1300mAh سباق (75C)', w:115,  c:16,  mah:1300,  cmax:75, s:3, chem:'LiPo',   d:'11.1V بتفريغ عالٍ (~97A): خفيفة للدرونات الصغيرة مع محركات 3S.'},
    '4s13r': {n:'4S 1300mAh سباق (100C)', w:160, c:24,  mah:1300,  cmax:100, s:4, chem:'LiPo',  d:'14.8V بتفريغ عالٍ جداً (~130A): للكوادكوبتر الخفيف السريع. زمن الطيران قصير.'},
    '4s22r': {n:'4S 2200mAh LiPo (50C)', w:250,  c:34,  mah:2200,  cmax:50, s:4, chem:'LiPo',   d:'14.8V: توازن جيد بين التيار (~110A) وزمن الطيران للكوادكوبتر.'},
    '4s40':  {n:'4S 4000mAh LiPo (40C)', w:420,  c:50,  mah:4000,  cmax:40, s:4, chem:'LiPo',   d:'14.8V: زمن طيران أطول للدرونات ذات الكاميرا، تتحمل ~160A.'},
    '6s13r': {n:'6S 1300mAh سباق (100C)', w:230, c:36,  mah:1300,  cmax:100, s:6, chem:'LiPo',  d:'22.2V بتفريغ عالٍ: للدرونات السريعة بمحركات 6S.'},
    '6s30':  {n:'6S 3000mAh LiPo (50C)', w:450,  c:70,  mah:3000,  cmax:50, s:6, chem:'LiPo',   d:'22.2V: للكوادكوبتر القوي والثقيل، تتحمل ~150A.'},
    '6s10k': {n:'6S 10000mAh LiPo (25C)', w:1350, c:160, mah:10000, cmax:25, s:6, chem:'LiPo',  d:'للكوادكوبتر الثقيل الحامل للأوزان وللطيران الطويل؛ ثقيلة جداً (~250A).'},
    '4s80':  {n:'4S 8000mAh LiPo (30C)',  w:800,  c:95,  mah:8000,  cmax:30, s:4, chem:'LiPo',   d:'14.8V: سعة كبيرة (~118Wh) لزمن طيران طويل جداً للطائرات والدرونات المتوسطة (~240A).'},
    '6s16k': {n:'6S 16000mAh LiPo (30C)', w:2000, c:240, mah:16000, cmax:30, s:6, chem:'LiPo',   d:'22.2V: ~355Wh؛ أطول زمن طيران للدرونات الثقيلة والشحن، بوزن كبير (~480A).'},
    '6s22k': {n:'6S 22000mAh LiPo (40C)', w:2800, c:340, mah:22000, cmax:40, s:6, chem:'LiPo',   d:'22.2V: ~490Wh وتفريغ عالٍ (~880A): أقوى بطارية للدرونات والشحن الثقيل جداً.'}
  },
  motor: {
    micro:  {n:'محرك مايكرو (100g)',    w:12,  c:7,   t:100,  a:6,  cells:[1,2], d:'Brushless صغير جداً (1103-1306). للطائرات والدرونات الصغيرة حتى ~150g.'},
    small:  {n:'محرك صغير (200g)',      w:30,  c:10,  t:200,  a:10, cells:[2,3], d:'Brushless outrunner صغير. مناسب لطائرات حتى ~400g.'},
    sport:  {n:'محرك رياضي (450g)',     w:38,  c:14,  t:450,  a:18, cells:[3,4], d:'قدرة جيدة بوزن خفيف. للطائرات الرياضية 500-900g والدرونات الصغيرة.'},
    medium: {n:'محرك متوسط (800g)',     w:60,  c:22,  t:800,  a:25, cells:[3,4], d:'الخيار العام: يرفع طائرات ~1.2-1.6kg.'},
    high:   {n:'محرك قوي (1200g)',      w:85,  c:30,  t:1200, a:35, cells:[3,5], d:'يرفع طائرات ~2kg أو درونات متوسطة بهامش جيد.'},
    large:  {n:'محرك كبير (2000g)',     w:120, c:45,  t:2000, a:50, cells:[4,6], d:'قدرة كبيرة للشحن أو الكوادكوبتر الثقيل. يستهلك تياراً عالياً.'},
    xl:     {n:'محرك ضخم (3200g)',      w:190, c:70,  t:3200, a:70, cells:[5,6], d:'للطائرات الثقيلة جداً. يحتاج بطارية 5-6S وESC قوياً.'},
    xxl:    {n:'محرك صناعي (5000g)',    w:320, c:110, t:5000, a:95, cells:[6,6], d:'أقوى المحركات المتاحة: للشحن الثقيل جداً. يتطلب بطارية 6S كبيرة وESC بحد 100A.'},
    q1806:  {n:'محرك درون 1806 (600g)',  w:22,  c:11,  t:600,  a:14, cells:[3,4], d:'محرك خفيف للدرونات الصغيرة (3-4 إنش). مثالي مع بطارية 3S-4S وESC 20A.'},
    q2205:  {n:'محرك درون 2205 (900g)',  w:28,  c:14,  t:900,  a:22, cells:[3,4], d:'الخيار الأمثل لكوادكوبتر 5 إنش: دفع جيد وتيار معتدل. ESC 30A كافٍ.'},
    q2306:  {n:'محرك درون 2306 (1200g)', w:34,  c:18,  t:1200, a:28, cells:[4,6], d:'قوة أكبر للدرون السريع أو الحامل لكاميرا HD. يحتاج ESC 40A.'},
    q2810:  {n:'محرك درون 2810 (1800g)', w:55,  c:28,  t:1800, a:30, cells:[4,6], d:'للدرونات القوية بحمولة إضافية. يحتاج ESC 40A وبطارية 6S عالية التفريغ (مثل 6S 3000mAh).'},
    q4108:  {n:'محرك رفع ثقيل 4108 (3500g)', w:140, c:60, t:3500, a:45, cells:[4,6], d:'للدرونات الكبيرة الحاملة للأوزان. يحتاج ESC 60A وبطارية 6S كبيرة (مثل 6S 10000mAh) مع مروحة متوسطة.'}
  },
  prop: {
    small: {n:'مروحة صغيرة',      w:10, c:3,  tm:.8,  am:.7,  d:'تيار أقل وسرعة أعلى، دفع ثابت أقل.'},
    medium:{n:'مروحة متوسطة',     w:15, c:4,  tm:1.0, am:1.0, d:'توازن بين الدفع والتيار.'},
    large: {n:'مروحة كبيرة',      w:25, c:6,  tm:1.2, am:1.3, d:'دفع أعلى عند الإقلاع، تستهلك تياراً أكبر.'},
    xl:    {n:'مروحة ضخمة (كفاءة)', w:45, c:12, tm:1.45, am:1.7, d:'أعلى دفع عند الإقلاع للشحن الثقيل، لكنها تستهلك أعلى تيار.'},
    q5:    {n:'مروحة درون 5 إنش',  w:5,  c:4,  tm:1.1, am:1.1, d:'خفيفة جداً ومناسبة للكوادكوبتر: دفع جيد وتيار معتدل.'},
    q7:    {n:'مروحة درون 7 إنش',  w:9,  c:7,  tm:1.3, am:1.4, d:'دفع أكبر وكفاءة أعلى لزمن طيران أطول، تحتاج محركاً أقوى.'},
    q10:   {n:'مروحة درون 10 إنش', w:18, c:12, tm:1.6, am:2.0, d:'للرفع الثقيل: أعلى دفع للكوادكوبتر لكن بتيار كبير.'}
  },
  esc: {
    e6:  {n:'ESC 6A',   w:4,  c:5,  a:6,   d:'للمحركات المايكرو فقط.'},
    e10: {n:'ESC 12A',  w:8,  c:8,  a:12,  d:'متحكم السرعة: يحول البطارية إلى 3 أطوار للمحرك. اختره دائماً أكبر من تيار المحرك بـ 20% على الأقل.'},
    e20: {n:'ESC 20A',  w:15, c:11, a:20,  d:'للمحركات الصغيرة والرياضية.'},
    e30: {n:'ESC 30A',  w:25, c:15, a:30,  d:'مناسب للمحرك المتوسط.'},
    e40: {n:'ESC 40A',  w:32, c:19, a:40,  d:'للمحركات القوية (1200g).'},
    e60: {n:'ESC 60A',  w:45, c:28, a:60,  d:'للمحركات الكبيرة. يفضل تبريده بتيار الهواء.'},
    e80: {n:'ESC 80A',  w:70, c:38, a:80,  d:'للمحركات الضخمة. يحتاج تبريداً جيداً.'},
    e100:{n:'ESC 100A', w:95, c:55, a:100, d:'للمحركات الضخمة جداً. يحتاج تبريداً قوياً وأسلاكاً سميكة.'},
    e120:{n:'ESC 120A', w:120, c:75, a:120, d:'للمحرك الصناعي (5000g). يحتاج تبريداً قوياً وأسلاكاً سميكة.'},
    e35: {n:'ESC 35A خفيف',  w:8,  c:12, a:35, d:'ESC خفيف بنمط BLHeli للدرونات؛ يكفي لمحركات 2205/2306 الخفيفة.'},
    e50: {n:'ESC 50A خفيف',  w:14, c:20, a:50, d:'ESC خفيف للدرونات القوية (2810)؛ أخف بكثير من ESC 60A العادي.'}
  },
  servo: {
    s9: {n:'سيرفو 9g بلاستيك', w:9,  c:4,  d:'يحرك الأسطح المتحركة. يكفي للطائرات الخفيفة.'},
    s17:{n:'سيرفو 17g معدني',  w:17, c:10, d:'تروس معدنية: أقوى وأدق للطائرات الأثقل والأسرع.'}
  },
  fc: {
    none:{n:'بدون متحكم طيران', w:0,  c:0,  stabil:0,  d:'تحكم مباشر من اليد فقط. للخبراء.'},
    gyro:{n:'متحكم طيران + جيروسكوب', w:10, c:25, stabil:.6, d:'يثبّت الطائرة تلقائياً ويخفف الاهتزاز. يوصى به كثيراً للمبتدئين.'},
    gps: {n:'متحكم طيران + GPS',   w:25, c:60, stabil:.75, gps:1, d:'يضيف العودة التلقائية للمنزل (RTH) والتحويم في المكان.'}
  },
  rc: {
    r24:{n:'راديو 2.4GHz', w:15, c:30, km:1,   d:'جهاز تحكم ومستقبل قياسي. المدى العملي ~1كم.'},
    r58:{n:'راديو 5.8GHz / طويل المدى', w:20, c:60, km:3, d:'مدى أطول مع هوائيات أفضل.'},
    r4g:{n:'4G / WiFi', w:40, c:90, km:999, d:'مدى مفتوح، لكن يعتمد على تغطية الشبكة وله تأخير زمني.'}
  },
  cam: {
    none:{n:'بدون كاميرا', w:0,  c:0,  d:''},
    fpv: {n:'كاميرا FPV', w:25, c:25, d:'بث مباشر لرؤية الطيار.'},
    hd:  {n:'كاميرا HD', w:80, c:90, d:'تصوير عالي الجودة، وزن إضافي يؤثر على التوازن.'}
  },
  chute: {
    none:{n:'—', w:0, c:0, d:''}
  },
  vtol: {
    none:{n:'—', w:0, c:0, d:''}
  }
};

/* ===== كتالوج الإنسان بجناح الحقيبة (الأوزان بالغرام، التكلفة بالدولار) =====
   wing: b = الباع (م)، S = المساحة (م²)، clmax، fold = طول الجناح مطوياً داخل الحقيبة (م)
   motor: P = القدرة الكهربائية القصوى (kW)، cells = عدد خلايا البطارية المسموح
   prop: D = القطر (م)  |  esc: a = التيار (A)  |  battery: s خلايا، mah، cmax = معدل التفريغ C
   chute: open = زمن الانفتاح (ث)، minAlt = أقل ارتفاع آمن للفتح (م) */
const PARTS_H = {
  wing: {
    auto:{n:'جناح تلقائي حسب وزنك', auto:1, clmax:1.3, w:0, c:0, d:'يحسب البرنامج مساحة الجناح وباعه من وزنك الكلي (جسمك + المعدات) لسرعة انهيار مستهدفة 12 م/ث (~43 كم/س): S = 2·M·g / (ρ·V²·CLmax)، والباع b = √(AR·S) مع AR = 6. يتغيّر الحجم تلقائياً عند تغيير وزنك أو أي قطعة.'},
    flap:{n:'جناح مرفرف حسب وزنك (Ornithopter)', auto:1, flap:1, clmax:1.2, w:0, c:0, d:'نفس حساب الجناح التلقائي، لكن بمفصل عند الكتف وذراعي رفرفة تحرّكهما علبة تروس من المحرك. الرفع الأساسي يأتي من تقدّم الجسم في الهواء، والرفرفة تضيف حركة ودفعاً بسيطاً وتستهلك ~8% طاقة زائدة. الميكانيزم أثقل (≈ +35% من وزن الجناح +1.5 كغ) ومعقّد، وكفاءته أقل من الجناح الثابت.'},
    hw3: {n:'جناح قصير 3.0 م (سريع)',  b:3.0, S:2.7,  clmax:1.0,  fold:.85, w:3200,  c:520,  d:'مساحة صغيرة: سرعة انهيار عالية جداً (أكثر من 20 م/ث لشخص عادي). للمحترفين مع إقلاع من ارتفاع.'},
    hw4: {n:'جناح 4.0 م',               b:4.0, S:4.4,  clmax:1.1,  fold:.95, w:4800,  c:780,  d:'مناسب للأوزان الخفيفة (50-60 كغ) مع سرعة طيران عالية نسبياً.'},
    hw5: {n:'جناح 5.0 م',               b:5.0, S:6.0,  clmax:1.2,  fold:1.0, w:6200,  c:1050, d:'جناح متوسط للأوزان 55-70 كغ، سرعة انهيار ~15 م/ث.'},
    hw6: {n:'جناح 6.0 م',               b:6.0, S:7.8,  clmax:1.25, fold:1.05, w:7800, c:1400, d:'جناح متوازن للأوزان 65-85 كغ، يحتاج عارضة كربون مزدوجة.'},
    hw8: {n:'جناح كبير 8.0 م (انزلاق)', b:8.0, S:12.0, clmax:1.3,  fold:1.2, w:11600, c:2100, d:'سرعة انهيار منخفضة وانزلاق جيد، للأوزان الكبيرة (90-120 كغ) لكن الحقيبة طويلة وثقيلة.'}
  },
  motor: {
    hm6:  {n:'محرك 6 kW',  w:1900, c:320,  P:6,  cells:[8,12],  d:'محرك صغير لأشخاص خفاف مع جناح كبير. دفع محدود.'},
    hm12: {n:'محرك 12 kW', w:3300, c:650,  P:12, cells:[12,14], d:'الخيار العام: دفع ~50 كغ مع مروحة 1.2 م. يعمل مع بطارية 12S-14S.'},
    hm20: {n:'محرك 20 kW', w:5200, c:1100, P:20, cells:[12,16], d:'قدرة أعلى للأوزان الكبيرة أو الصعود السريع. يحتاج ESC 500A مع 12S أو بطارية 14S.'},
    hm30: {n:'محرك 30 kW', w:7800, c:1900, P:30, cells:[14,18], d:'أقوى محرك: دفع كبير مع استهلاك عالٍ. يحتاج بطارية 18S وESC 500A.'}
  },
  prop: {
    hp08:{n:'مروحة 0.8 م', D:.8,  w:600,  c:140, d:'قرص صغير: دفع أقل لنفس القدرة وضجيج أعلى.'},
    hp10:{n:'مروحة 1.0 م', D:1.0, w:900,  c:220, d:'توازن بين الحجم والكفاءة.'},
    hp12:{n:'مروحة 1.2 م', D:1.2, w:1400, c:360, d:'كفاءة جيدة: دفع أكبر لنفس القدرة (T ∝ (P·√A)^(2/3)).'},
    hp15:{n:'مروحة 1.5 م', D:1.5, w:2200, c:620, d:'أعلى كفاءة وأقل استهلاكاً، لكنها كبيرة وتحتاج عمود تثبيت أطول.'}
  },
  esc: {
    he150:{n:'ESC 150A', w:330,  c:280,  a:150, d:'للمحركات الصغيرة (6 kW).'},
    he200:{n:'ESC 200A', w:450,  c:380,  a:200, d:'يكفي محرك 6-9 kW.'},
    he300:{n:'ESC 300A', w:700,  c:600,  a:300, d:'للمحرك 12 kW مع 14S.'},
    he400:{n:'ESC 400A', w:900,  c:800,  a:400, d:'للمحرك 12 kW مع 12S (تيار ~280A).'},
    he500:{n:'ESC 500A', w:1200, c:1100, a:500, d:'للمحركات 20-30 kW. يحتاج تبريداً قوياً.'}
  },
  battery: {
    hb1:{n:'12S 10Ah LiPo (25C)',  w:2500, c:380,  s:12, mah:10000, cmax:25, chem:'LiPo',   d:'444Wh: خفيفة، زمن طيران قصير.'},
    hb2:{n:'12S 16Ah LiPo (25C)',  w:4000, c:600,  s:12, mah:16000, cmax:25, chem:'LiPo',   d:'710Wh: الخيار العام مع محرك 12 kW.'},
    hb3:{n:'14S 16Ah LiPo (25C)',  w:4700, c:700,  s:14, mah:16000, cmax:25, chem:'LiPo',   d:'829Wh بجهد أعلى = تيار أقل لنفس القدرة.'},
    hb4:{n:'14S 22Ah LiPo (20C)',  w:6400, c:980,  s:14, mah:22000, cmax:20, chem:'LiPo',   d:'1140Wh: زمن طيران أطول بوزن أكبر.'},
    hb5:{n:'18S 16Ah LiPo (25C)',  w:6000, c:950,  s:18, mah:16000, cmax:25, chem:'LiPo',   d:'1066Wh بجهد عالٍ للمحركات 30 kW.'},
    hb6:{n:'12S 30Ah Li-ion (5C)', w:5200, c:900,  s:12, mah:30000, cmax:5,  chem:'Li-ion', vmin:3.0, d:'1332Wh بوزن منخفض، لكن التيار محدود (~150A): للمحركات الصغيرة أو الطيران الطويل.'},
    hb7:{n:'18S 22Ah LiPo (20C)',  w:8000, c:1300, s:18, mah:22000, cmax:20, chem:'LiPo',   d:'1465Wh: أكبر طاقة، ثقيلة جداً.'},
    hb8:{n:'14S 16Ah تفريغ عالٍ (60C)', w:5600, c:1250, s:14, mah:16000, cmax:60, chem:'LiPo', d:'829Wh وتيار حتى ~960A: مخصصة للإقلاع العمودي بمراوح الرفع.'},
    hb9:{n:'18S 22Ah تفريغ عالٍ (40C)', w:8800, c:1900, s:18, mah:22000, cmax:40, chem:'LiPo', d:'1465Wh وتيار حتى ~880A: للرفع العمودي الثقيل مع محرك 30 kW.'},
    hb10:{n:'14S 30Ah تفريغ عالٍ (40C)', w:10500, c:2300, s:14, mah:30000, cmax:40, chem:'LiPo', d:'1554Wh وتيار حتى ~1200A: ضعف زمن تحويم hb8 تقريباً. ثقيلة، تحتاج حزاماً وحامل هبوط قوياً.'},
    hb11:{n:'18S 30Ah تفريغ عالٍ (40C)', w:13500, c:3000, s:18, mah:30000, cmax:40, chem:'LiPo', d:'1998Wh وتيار حتى ~1200A: أطول زمن طيران لمحرك 30 kW. وزنها كبير جداً.'}
  },
  chute: {
    none:     {n:'بدون مظلة (خطر!)',         w:0,    c:0,    open:0,  minAlt:0,   d:'⚠️ لا وسيلة نجاة عند تعطل المحرك أو الجناح. غير مقبول للتصميم الآمن.'},
    basic:    {n:'مظلة احتياطية يدوية',      w:2500, c:450,  open:2.2, minAlt:100, d:'مظلة طوارئ مطوية في الحقيبة، تُفتح بمقبض. تحتاج ~100 م ارتفاع على الأقل لتنفتح بالكامل.'},
    ballistic:{n:'مظلة صاروخية (Ballistic)', w:3800, c:1100, open:.8,  minAlt:50,  d:'تُطلق بشحنة صغيرة فتنفتح خلال أقل من ثانية: ارتفاع آمن أقل (~50 م).'}
  },
  // مجموعة رفع عمودي: n مراوح رفع أفقية على أذرع تنطوي في الحقيبة. P = القدرة الكلية القصوى (kW)، D = قطر المروحة الواحدة (م)
  vtol: {
    none:{n:'بدون رفع عمودي (إقلاع بالركض/منحدر)', w:0, c:0, d:'الإقلاع بالركض حتى 9 م/ث أو من منحدر.'},
    vt0: {n:'رفع عمودي خفيف 4×0.7م (18 kW)', n_:4, D:.7,  P:18, cells:[12,14], w:7500,  c:2300, d:'دفع رفع ~79 كغ: لا يكفي إلا للأوزان الخفيفة جداً (الكلية أقل من ~70 كغ).'},
    vt1: {n:'رفع عمودي 4×0.9م (24 kW)', n_:4, D:.9,  P:24, cells:[12,16], w:9500,  c:3200, d:'دفع رفع ~113 كغ: للوزن الكلي حتى ~95 كغ.'},
    vt2: {n:'رفع عمودي 4×1.1م (32 kW)', n_:4, D:1.1, P:32, cells:[14,18], w:12000, c:4600, d:'دفع رفع ~157 كغ: للوزن الكلي حتى ~130 كغ. يحتاج بطارية 14S بتفريغ عالٍ (60C).'}
  }
};
// كتالوج خاص بالرجل ذي المروحة العلوية: دوارات كبيرة (القطر 1.8-3.0 م) لأن حمل القرص المنخفض = تحويم أرخص طاقةً
const PARTS_HV = {
  prop: {
    hr18:{n:'دوار 1.8 م (3 شفرات)', D:1.8, w:2300, c:420,  d:'قرص صغير نسبياً: حمل القرص عالٍ وهواء هابط قوي واستهلاك أكبر. مناسب للأوزان الخفيفة مع محرك قوي.'},
    hr24:{n:'دوار 2.4 م (3 شفرات)', D:2.4, w:3400, c:780,  d:'الخيار المتوازن: مع محرك 20 kW يحمل ~95 كغ بهامش جيد، وحمل قرص معقول.'},
    hr30:{n:'دوار 3.0 م (3 شفرات)', D:3.0, w:5200, c:1250, d:'أعلى كفاءة وأقل استهلاكاً في التحويم، لكنه كبير وثقيل ويحتاج عموداً أقوى ومساحة واسعة.'}
  }
};
const SLOTS = [['frame','الهيكل'],['wing','الجناح'],['tail','الذيل'],['battery','البطارية'],['motor','المحرك'],
  ['prop','المروحة'],['esc','متحكم السرعة ESC'],['servo','السيرفو'],['fc','متحكم الطيران'],['rc','التحكم عن بعد'],['cam','الكاميرا'],['chute','المظلة الاحتياطية'],['vtol','رفع عمودي (VTOL)']];

/* ======================= واجهة البناء ======================= */
const bp = $('builder-panel');
const STD_DEFAULT = {battery:'3s', motor:'medium', esc:'e30', prop:'small', wing:'trainer', fc:'gyro'};
const HUMAN_DEFAULT = {wing:'auto', motor:'hm12', prop:'hp12', esc:'he400', battery:'hb8', servo:'s17', fc:'gyro', rc:'r24', cam:'none', chute:'basic', vtol:'vt2'};
const HOVER_DEFAULT = {wing:'auto', motor:'hm20', prop:'hr24', esc:'he500', battery:'hb8', servo:'s17', fc:'gyro', rc:'r24', cam:'none', chute:'basic', vtol:'none'};
let curMode = 'std';
const saved = {std:{}, human:{}, hover:{}};
// في وضع الإنسان تُستبدل كتالوجات الجناح والمحرك والمروحة والـ ESC والبطارية والمظلة بكتالوجات خاصة
const partsFor = k => curMode === 'hover' ? (PARTS_HV[k] || PARTS_H[k] || PARTS[k]) : ((curMode === 'human' && PARTS_H[k]) ? PARTS_H[k] : PARTS[k]);
function wlab(w){ return w >= 1000 ? (w / 1000).toFixed(1) + 'kg' : w + 'g'; }
function fillSel(k){
  const sel = $('sel-' + k); if (!sel) return;
  const cat = partsFor(k); sel.innerHTML = '';
  Object.keys(cat).forEach(key => {
    const p = cat[key], o = document.createElement('option');
    o.value = key; o.textContent = p.n + (p.w ? ' (' + wlab(p.w) + ' · $' + p.c + ')' : '');
    sel.appendChild(o);
  });
  const want = saved[curMode][k] || (curMode === 'hover' ? HOVER_DEFAULT : curMode === 'human' ? HUMAN_DEFAULT : STD_DEFAULT)[k];
  if (want && cat[want]) sel.value = want;
}
SLOTS.forEach(([k,label]) => {
  const row = document.createElement('div'); row.className = 'row'; row.id = 'row-' + k;
  const lab = document.createElement('label'); lab.textContent = label;
  const sel = document.createElement('select'); sel.id = 'sel-' + k;
  sel.addEventListener('change', () => { saved[curMode][k] = sel.value; updatePlane(k); });
  row.appendChild(lab); row.appendChild(sel); bp.appendChild(row);
  if (k === 'frame'){
    const br = document.createElement('div'); br.className = 'row'; br.id = 'row-body'; br.style.display = 'none';
    const bl = document.createElement('label'); bl.textContent = 'وزن الشخص (كغ)';
    const bs = document.createElement('select'); bs.id = 'sel-body';
    [45,50,55,60,65,70,75,80,85,90,95,100,110,120,130].forEach(v => { const o = document.createElement('option'); o.value = v; o.textContent = v + ' كغ'; bs.appendChild(o); });
    bs.value = '75'; bs.addEventListener('change', () => updatePlane('body'));
    br.appendChild(bl); br.appendChild(bs); bp.appendChild(br);
  }
});
SLOTS.forEach(([k]) => fillSel(k));
function syncMode(){
  const ft = PARTS.frame[$('sel-frame').value].type;
  const m = ft === 'human' ? 'human' : (ft === 'hover' ? 'hover' : 'std');
  if (m !== curMode){ curMode = m; SLOTS.forEach(([k]) => { if (k !== 'frame') fillSel(k); }); }
  const nonStd = curMode !== 'std', hv = curMode === 'hover';
  document.body.classList.toggle('human', nonStd);
  document.body.classList.toggle('hover', hv);
  $('row-body').style.display = nonStd ? '' : 'none';
  $('row-chute').style.display = nonStd ? '' : 'none';
  $('row-vtol').style.display = curMode === 'human' ? '' : 'none';
  $('row-wing').style.display = hv ? 'none' : '';
  $('row-tail').style.display = hv ? 'none' : '';
}
const info = document.createElement('div'); info.id = 'part-info'; bp.appendChild(info);
function setDrawer(open){
  document.body.classList.toggle('drawer-open', open);
  const ico = $('side-ico'); if (ico) ico.textContent = open ? '✕' : '🧩';
}
function toggleDrawer(){ setDrawer(!document.body.classList.contains('drawer-open')); }
$('side-btn').addEventListener('click', toggleDrawer);
$('canvas-container').addEventListener('pointerdown', () => setDrawer(false));
setDrawer(false);
syncMode();

function showInfo(slot){
  const cat = partsFor(slot), p = cat && cat[$('sel-' + slot).value];
  if (p && p.d){ info.style.display = 'block'; info.textContent = 'ℹ️ ' + p.d; } else info.style.display = 'none';
}

/* ======================= حسابات التصميم ======================= */
let cfg = null;
function compute(){
  const sel = {}; SLOTS.forEach(([k]) => sel[k] = partsFor(k)[$('sel-' + k).value]);
  const fr = sel.frame, type = fr.type, isQuad = type === 'quad';
  if (type === 'human') return computeHuman(sel, fr);
  if (type === 'hover') return computeHover(sel, fr);
  const nMot = isQuad ? 4 : 1, nServo = isQuad ? 0 : (type === 'wing' ? 2 : 4);
  const bom = [];
  const add = (cat, p, qty) => { if (qty > 0 && (p.w || p.c)) bom.push({cat, n:p.n, qty, w:p.w * qty, c:p.c * qty}); };
  add('الهيكل', fr, 1);
  if (!isQuad) add('الجناح', sel.wing, 1);
  if (type === 'plane') add('الذيل', sel.tail, 1);
  add('البطارية', sel.battery, 1);
  add('المحرك', sel.motor, nMot);
  add('المروحة', sel.prop, nMot);
  add('متحكم السرعة', sel.esc, nMot);
  add('السيرفو', sel.servo, nServo);
  add('متحكم الطيران', sel.fc, 1);
  add('التحكم عن بعد', sel.rc, 1);
  add('الكاميرا', sel.cam, 1);
  bom.push({cat:'أسلاك ومواصلات وغراء', n:'أسلاك، XT60، ارتباطات، غراء', qty:1, w:40, c:10});
  const mass = bom.reduce((s, b) => s + b.w, 0), cost = bom.reduce((s, b) => s + b.c, 0);
  const cellsN = sel.battery.s, [cLo, cHi] = sel.motor.cells;
  const vFactor = cellsN < cLo ? Math.max(.5, cellsN / cLo) : 1;
  const thrust = sel.motor.t * sel.prop.tm * nMot * vFactor;
  const ampsMotor = sel.motor.a * sel.prop.am;
  const amps = ampsMotor * nMot;
  const twr = thrust / mass;
  const S = isQuad ? 0 : sel.wing.S;
  const g = 9.81, rho = 1.225;
  const stall = isQuad ? 0 : Math.sqrt(2 * (mass / 1000) * g / (rho * S * sel.wing.clmax));
  const wl = isQuad ? 0 : mass / (S * 100);
  const cruiseThr = isQuad ? Math.min(1, Math.max(.15, 1 / twr)) : .45;
  const timeMin = (sel.battery.mah / 1000 * .8) / (amps * cruiseThr) * 60;
  const cruiseSpeed = isQuad ? 10 : Math.max(stall * 1.6, 8);
  const rcKm = sel.rc.km;
  const range = Math.min(cruiseSpeed * timeMin * 60 / 1000 / (isQuad ? 1 : 1), rcKm * 2);
  const warnings = [];
  const bad = t => warnings.push({k:'bad', t}), ok = t => warnings.push({k:'ok', t}), meh = t => warnings.push({k:'meh', t});
  if (isQuad){ twr < 1.2 ? bad('TWR أقل من 1.2: الكوادكوبتر لن ترتفع بثبات.') : (twr < 2 ? meh('TWR مقبول للتحويم لكن بلا هامش مناورة.') : ok('TWR ممتاز للتحويم والمناورة.')); }
  else { twr < .35 ? bad('الدفع ضعيف جداً: لن تقلع.') : (twr < .5 ? meh('الدفع ضعيف: إقلاع صعب وصعود بطيء.') : ok('دفع كافٍ للإقلاع والصعود.')); }
  if (!isQuad){
    wl > 90 ? bad('تحميل الجناح عالٍ جداً (' + wl.toFixed(0) + ' g/dm²): هبوط خطير وسرعة انهيار عالية.') :
    (wl > 60 ? meh('تحميل الجناح مرتفع للمبتدئ.') : ok('تحميل الجناح مناسب.'));
    if (type === 'plane' && sel.tail.stab === 0 && sel.fc.stabil === 0) bad('طائرة بلا ذيل ولا متحكم طيران: ستكون غير مستقرة.');
    else if (type === 'plane' && sel.tail.stab === 0) meh('بلا ذيل: يعتمد الثبات كلياً على متحكم الطيران.');
    if (type === 'wing' && sel.fc.stabil === 0) meh('الجناح الطائر أسهل بكثير مع جيروسكوب.');
  }
  if (cellsN > cHi) bad('جهد البطارية (' + cellsN + 'S) أعلى من الحد الآمن للمحرك (' + cHi + 'S): سيحترق المحرك.');
  else if (cellsN < cLo) meh('بطارية ' + cellsN + 'S أقل من المطلوب للمحرك (' + cLo + 'S على الأقل): الدفع سينقص كثيراً.');
  else ok('جهد البطارية (' + cellsN + 'S) مناسب للمحرك.');
  if (sel.esc.a < ampsMotor * 1.2) bad('الـ ESC (' + sel.esc.a + 'A) أصغر من اللازم لتيار المحرك (' + ampsMotor.toFixed(0) + 'A): سيحترق.');
  else ok('الـ ESC مناسب لتيار المحرك.');
  const maxA = sel.battery.mah / 1000 * sel.battery.cmax;
  if (amps > maxA) bad('البطارية لا تتحمل التيار (' + amps.toFixed(0) + 'A مطلوب، حدها ~' + maxA.toFixed(0) + 'A): ستسخن وتنتفخ.');
  const batShare = sel.battery.w / mass;
  if (batShare > .45) meh('البطارية تشكل ' + (batShare * 100).toFixed(0) + '% من الوزن.');
  if (timeMin < 4) meh('زمن الطيران قصير (' + timeMin.toFixed(1) + ' د).');
  if (sel.cam.w >= 80 && mass < 500) meh('كاميرا HD ثقيلة على طائرة صغيرة: انتبه لمركز الثقل.');
  return {sel, fr, type, isQuad, nMot, nServo, bom, mass, cost, thrust, ampsMotor, amps, twr, S, stall, wl, cruiseThr, timeMin, cruiseSpeed, rcKm, range, warnings, clmax: isQuad ? 0 : sel.wing.clmax, k: isQuad ? 0 : sel.wing.k, cd: fr.cd};
}

/* ======================= حسابات الإنسان بجناح الحقيبة ======================= */
const RHO = 1.225, GRAV = 9.81;
const ETA_S = .62;                 // معامل الجودة الكلي للمروحة+المحرك+ESC عند الثبات
const ETA_P = .72, ETA_M = .88;    // كفاءة المروحة أثناء الطيران وكفاءة المحرك+ESC
const AUTO_STALL = 12, AUTO_AR = 6, E_OSW = .85;   // سرعة الانهيار المستهدفة (م/ث)، نسبة الباع/الوتر، معامل أوزوالد
const BAT_SCALE = 1;               // استهلاك البطارية بالزمن الحقيقي (كان مسرّعاً 3× للإنسان و10× للطائرات الصغيرة)
// وزن جناح كربون/فوم قابل للطي ≈ 0.9 كغ/م² + 0.8 كغ للمفصلات؛ الجناح المرفرف +35% و+1.5 كغ للميكانيزم
const wingMassKg = (S, flap) => flap ? (.9 * S + .8) * 1.35 + 1.5 : .9 * S + .8;
function recWing(M, clmax){
  clmax = clmax || 1.3;
  const S = Math.max(2.5, Math.min(16, 2 * M * GRAV / (RHO * clmax * AUTO_STALL * AUTO_STALL)));
  return {S, b: Math.sqrt(AUTO_AR * S)};
}
// القدرة الكهربائية اللازمة لدفع T (نيوتن) عند سرعة v (م/ث) بمروحة مساحة قرصها A (م²)
function powerElec(T, v, A){
  if (T <= 0) return 0;
  const vh = Math.sqrt(T / (2 * RHO * A));
  const Ps = Math.pow(T, 1.5) / (Math.sqrt(2 * RHO * A) * ETA_S);   // نظرية الزخم عند الثبات
  const Pd = T * v / (ETA_P * ETA_M);                              // قدرة الدفع أثناء الطيران
  return Math.max(Pd, Ps * (1 - .5 * Math.min(1, v / (3 * vh + .01))));
}
function computeHuman(sel, fr){
  const bodyKg = +$('sel-body').value || 75, nServo = 2;
  const W = sel.wing, mot = sel.motor, prop = sel.prop, esc = sel.esc, bat = sel.battery, chute = sel.chute;
  const A = Math.PI * prop.D * prop.D / 4;
  const fixedKg = (fr.w + mot.w + prop.w + esc.w + bat.w + sel.servo.w * nServo + sel.fc.w + sel.rc.w + sel.cam.w + chute.w + sel.vtol.w + 600) / 1000;
  let S, b, wKg, clmax = W.clmax;
  if (W.auto){
    wKg = 6;
    for (let i = 0; i < 8; i++){ const r = recWing(bodyKg + fixedKg + wKg, clmax); S = r.S; b = r.b; wKg = wingMassKg(S, W.flap); }
  } else { S = W.S; b = W.b; wKg = W.w / 1000; }
  const wingPart = W.auto ? {n:W.n + ' (باع ' + b.toFixed(1) + ' م · ' + S.toFixed(1) + ' م²)', w:Math.round(wKg * 1000), c:Math.round((W.flap ? 1200 + 160 * S : 400 + 120 * S))} : W;
  const fold = W.auto ? Math.max(.8, b / 6.5) : W.fold;

  const bom = [];
  const add = (cat, p, qty) => { if (qty > 0 && (p.w || p.c)) bom.push({cat, n:p.n, qty, w:p.w * qty, c:p.c * qty}); };
  bom.push({cat:'الطيار', n:'وزن الجسم (' + bodyKg + ' كغ)', qty:1, w:bodyKg * 1000, c:0});
  add('الحقيبة والحزام', fr, 1);
  add('الجناح المطوي', wingPart, 1);
  add('المحرك', mot, 1);
  add('المروحة', prop, 1);
  add('متحكم السرعة', esc, 1);
  add('البطارية (داخل الحقيبة)', bat, 1);
  add('السيرفو', sel.servo, nServo);
  add('متحكم الطيران', sel.fc, 1);
  add('التحكم باليد', sel.rc, 1);
  add('الكاميرا', sel.cam, 1);
  add('المظلة الاحتياطية', chute, 1);
  add('مجموعة الرفع العمودي (VTOL)', sel.vtol, 1);
  bom.push({cat:'أسلاك وفيوز ومفتاح طوارئ', n:'موصلات QS8/XT90 وفيوز وحبل قطع الطوارئ', qty:1, w:600, c:80});
  const mass = bom.reduce((s, x) => s + x.w, 0), cost = bom.reduce((s, x) => s + x.c, 0);
  const M = mass / 1000, Wn = M * GRAV, gearKg = M - bodyKg;

  // الكهرباء والدفع (نظرية الزخم): T = (η·P·√(2ρA))^(2/3)
  const cellsN = bat.s, cLo = mot.cells[0], cHi = mot.cells[1];
  const vF = cellsN < cLo ? Math.pow(cellsN / cLo, 2) : 1;
  const Pmax = mot.P * 1000 * vF;
  const Tn = Math.pow(ETA_S * Pmax * Math.sqrt(2 * RHO * A), 2 / 3);
  const Imax = Pmax / (cellsN * 3.6);
  const twr = Tn / Wn;

  // مجموعة الرفع العمودي: n_ مراوح أفقية بمساحة قرص كلية Ak؛ نفس نظرية الزخم: T = (η·P·√(2ρA))^(2/3)
  const kit = sel.vtol, hasVt = !!kit.P;
  const vFk = hasVt ? (cellsN < kit.cells[0] ? Math.pow(cellsN / kit.cells[0], 2) : 1) : 0;
  const Ak = hasVt ? kit.n_ * Math.PI * kit.D * kit.D / 4 : 0;
  const Pk = hasVt ? kit.P * 1000 * vFk : 0;
  const Tk = hasVt ? Math.pow(ETA_S * Pk * Math.sqrt(2 * RHO * Ak), 2 / 3) : 0;
  const Ik = hasVt ? Pk / (cellsN * 3.6) : 0;
  const twrV = hasVt ? Tk / Wn : 0;
  const Ph = hasVt ? powerElec(Wn, 0, Ak) : 0;          // قدرة التحويم (T = W)
  const hoverMin = hasVt ? (bat.s * 3.7 * bat.mah / 1000 * .8) / Math.max(Ph, 1) * 60 : 0;

  // الأيروديناميكا: سحب مستحث k = 1/(π·e·AR)
  const AR = b * b / S, k = 1 / (Math.PI * E_OSW * AR);
  const CdA = .17 + .012 * S, cd = CdA / S;
  const stall = Math.sqrt(2 * Wn / (RHO * S * clmax));
  const vc = Math.max(1.3 * stall, 10);
  const qc = .5 * RHO * vc * vc, CLc = Wn / (qc * S);
  const Dc = qc * S * (cd + k * CLc * CLc);
  const ld = 1 / (2 * Math.sqrt(cd * k));
  const roc = Math.max(0, (Tn - Dc) * vc / Wn);
  const Pc = powerElec(Dc, vc, A);
  const whNom = cellsN * 3.7 * bat.mah / 1000, whUse = whNom * .8;
  const timeMin = whUse / Math.max(Pc, 1) * 60;
  const range = vc * timeMin * 60 / 1000;
  const rec = recWing(M, clmax);

  const warnings = [];
  const bad = t => warnings.push({k:'bad', t}), ok = t => warnings.push({k:'ok', t}), meh = t => warnings.push({k:'meh', t});
  ok('وزنك ' + bodyKg + ' كغ + المعدات ' + gearKg.toFixed(0) + ' كغ = ' + M.toFixed(0) + ' كغ. الجناح الموصى به لوزنك: باع ~' + rec.b.toFixed(1) + ' م ومساحة ~' + rec.S.toFixed(1) + ' م².');
  if (!chute.w) bad('لا توجد مظلة احتياطية: أي تعطل للمحرك أو الجناح قاتل. أضف مظلة قبل الاختبار.');
  else ok('المظلة الاحتياطية موجودة (أقل ارتفاع آمن للفتح ' + chute.minAlt + ' م).');
  twr < .2 ? bad('الدفع/الوزن ' + twr.toFixed(2) + ': ضعيف جداً للإقلاع والصعود.') :
    (twr < .35 ? meh('الدفع/الوزن ' + twr.toFixed(2) + ': صعود بطيء وهامش أمان صغير.') : ok('دفع كافٍ (' + (Tn / GRAV).toFixed(0) + ' كغ دفع، نسبة ' + twr.toFixed(2) + ' من الوزن).'));
  roc < .5 ? bad('معدل الصعود شبه معدوم (' + roc.toFixed(1) + ' م/ث): لن تحافظ على الارتفاع.') :
    (roc < 2 ? meh('معدل الصعود ضعيف (' + roc.toFixed(1) + ' م/ث).') : ok('معدل الصعود ~' + roc.toFixed(1) + ' م/ث.'));
  stall > 17 ? bad('سرعة الانهيار ' + stall.toFixed(0) + ' م/ث (' + (stall * 3.6).toFixed(0) + ' كم/س): الهبوط على القدمين خطير. كبّر الجناح.') :
    (stall > 13 ? meh('سرعة انهيار عالية (' + (stall * 3.6).toFixed(0) + ' كم/س): هبوط صعب ويحتاج مضمار طويلاً.') : ok('سرعة الانهيار ' + (stall * 3.6).toFixed(0) + ' كم/س مقبولة.'));
  if (stall > 9 && !hasVt) meh('أسرع من سرعة الركض (~9 م/ث): الإقلاع يتم من منحدر أو بمساعدة (زر ⛰️ داخل الاختبار) أو أضف مجموعة رفع عمودي.');
  if (cellsN > cHi) bad('جهد البطارية (' + cellsN + 'S) أعلى من الحد الآمن للمحرك (' + cHi + 'S): سيحترق.');
  else if (cellsN < cLo) meh('بطارية ' + cellsN + 'S أقل من المطلوب (' + cLo + 'S): تقل القدرة والدفع كثيراً.');
  else ok('جهد البطارية (' + cellsN + 'S) مناسب للمحرك.');
  if (esc.a < Imax * 1.15) bad('الـ ESC (' + esc.a + 'A) أصغر من التيار الأقصى (' + Imax.toFixed(0) + 'A): سيحترق.');
  else ok('الـ ESC مناسب (التيار الأقصى ~' + Imax.toFixed(0) + 'A).');
  const maxA = bat.mah / 1000 * bat.cmax;
  if (Imax > maxA) bad('البطارية لا تتحمل التيار (' + Imax.toFixed(0) + 'A مطلوب، حدها ~' + maxA.toFixed(0) + 'A): ستسخن وتنتفخ.');
  if (hasVt){
    if (cellsN > kit.cells[1]) bad('جهد البطارية (' + cellsN + 'S) أعلى من الحد الآمن لمراوح الرفع (' + kit.cells[1] + 'S).');
    else if (cellsN < kit.cells[0]) meh('بطارية ' + cellsN + 'S أقل من المطلوب لمراوح الرفع (' + kit.cells[0] + 'S): ينقص دفع الرفع كثيراً.');
    twrV < 1 ? bad('دفع الرفع ' + (Tk / GRAV).toFixed(0) + ' كغ أقل من وزنك الكلي ' + M.toFixed(0) + ' كغ: لن تقلع عمودياً. اختر مجموعة أقوى أو خفّف الوزن.') :
      (twrV < 1.15 ? meh('الإقلاع العمودي ممكن لكن الهامش صغير (دفع الرفع/الوزن = ' + twrV.toFixed(2) + '): صعود بطيء.') : ok('إقلاع عمودي: دفع الرفع ' + (Tk / GRAV).toFixed(0) + ' كغ (' + twrV.toFixed(2) + ' من الوزن).'));
    if (Ik > maxA) bad('البطارية لا تتحمل تيار مراوح الرفع (' + Ik.toFixed(0) + 'A مطلوب، حدها ~' + maxA.toFixed(0) + 'A): استخدم بطارية تفريغ عالٍ (60C).');
    hoverMin < 1 ? meh('زمن التحويم قصير (' + hoverMin.toFixed(1) + ' د): قدرة التحويم ~' + (Ph / 1000).toFixed(0) + ' kW.') : ok('زمن التحويم ~' + hoverMin.toFixed(1) + ' د بقدرة ~' + (Ph / 1000).toFixed(0) + ' kW.');
  }
  const gBad = hasVt ? 55 : 35, gMeh = hasVt ? 40 : 28;
  gearKg > gBad ? bad('الحقيبة ثقيلة جداً (' + gearKg.toFixed(0) + ' كغ): خطر إصابة العمود الفقري.') :
    (gearKg > gMeh ? meh('الحقيبة ثقيلة (' + gearKg.toFixed(0) + ' كغ)' + (hasVt ? ': يلزم هيكل داعم أو عربة إقلاع لحملها على الأرض.' : '.')) : ok('وزن المعدات ' + gearKg.toFixed(0) + ' كغ مقبول.'));
  if (fold > 1.15) meh('الجناح مطوياً طوله ' + fold.toFixed(2) + ' م: الحقيبة تتجاوز ارتفاع الظهر.');
  if (b > 7.5) meh('باع كبير (' + b.toFixed(1) + ' م): يحتاج عارضة كربون مضاعفة ومفاصل مقواة.');
  if (timeMin < 6) meh('زمن الطيران قصير (' + timeMin.toFixed(1) + ' د).');
  if (!sel.fc.stabil) meh('بلا متحكم طيران: التحكم بميل الجسم متعب وغير مستقر.');
  if (W.flap) meh('جناح مرفرف: ميكانيزم إضافي ثقيل ومعقد؛ الرفع الأساسي من التقدم والرفرفة تزيد الاستهلاك ~8% فقط.');
  return {flap:!!W.flap, sel, fr, type:'human', isHuman:true, isQuad:false, nMot:1, nServo, bom, mass, cost, thrust:Tn / GRAV * 1000,
    ampsMotor:Imax, amps:Imax, twr, S, stall, wl:mass / (S * 100), cruiseThr:Math.min(1, Dc / Tn), timeMin, cruiseSpeed:vc,
    rcKm:999, range, warnings, clmax, k, cd, bodyKg, b, AR, ld, kw:Pmax / 1000, roc, whNom, whUse, vc, Dc, Pc, A, D:prop.D, fold,
    gearKg, wingKg:wKg, Tn, Wn, M, CLc, CdA, chuteOpen:chute.open, rec, mot, prop,
    vt:hasVt ? {Tn:Tk, A:Ak, n:kit.n_, D:kit.D, kw:Pk / 1000, name:kit.n} : null, twrV, hoverMin, Ik, Ph};
}

/* ======================= حسابات الرجل ذي المروحة العلوية (Rotor-man) ======================= */
function computeHover(sel, fr){
  const bodyKg = +$('sel-body').value || 75, nServo = 3;
  const mot = sel.motor, prop = sel.prop, esc = sel.esc, bat = sel.battery, chute = sel.chute;
  const A = Math.PI * prop.D * prop.D / 4;
  const bom = [];
  const add = (cat, p, qty) => { if (qty > 0 && (p.w || p.c)) bom.push({cat, n:p.n, qty, w:p.w * qty, c:p.c * qty}); };
  bom.push({cat:'الطيار', n:'وزن الجسم (' + bodyKg + ' كغ)', qty:1, w:bodyKg * 1000, c:0});
  add('الحزام والعمود المفصلي وحامل الهبوط', fr, 1);
  add('المحرك (عند محور الدوار)', mot, 1);
  add('الدوار (المروحة العلوية)', prop, 1);
  add('متحكم السرعة', esc, 1);
  add('البطارية (داخل الحقيبة)', bat, 1);
  add('سيرفو السواشبليت (ميل الدوار)', sel.servo, nServo);
  add('متحكم الطيران', sel.fc, 1);
  add('التحكم باليد', sel.rc, 1);
  add('الكاميرا', sel.cam, 1);
  add('المظلة الاحتياطية', chute, 1);
  bom.push({cat:'أسلاك وفيوز ومفتاح طوارئ', n:'موصلات QS8/XT90 وفيوز وحبل قطع الطوارئ', qty:1, w:600, c:80});
  const mass = bom.reduce((s, x) => s + x.w, 0), cost = bom.reduce((s, x) => s + x.c, 0);
  const M = mass / 1000, Wn = M * GRAV, gearKg = M - bodyKg;

  // نظرية الزخم لدوار واحد: T = (η·P·√(2ρA))^(2/3)، وقدرة التحويم P = W^1.5 / (η·√(2ρA))
  const cellsN = bat.s, cLo = mot.cells[0], cHi = mot.cells[1];
  const vF = cellsN < cLo ? Math.pow(cellsN / cLo, 2) : 1;
  const Pmax = mot.P * 1000 * vF;
  const Tn = Math.pow(ETA_S * Pmax * Math.sqrt(2 * RHO * A), 2 / 3);
  const Imax = Pmax / (cellsN * 3.6);
  const twr = Tn / Wn;
  const Ph = powerElec(Wn, 0, A);
  const whNom = cellsN * 3.7 * bat.mah / 1000, whUse = whNom * .8;
  const timeMin = whUse / Math.max(Ph, 1) * 60;
  const dl = Wn / A, vi = Math.sqrt(Wn / (2 * RHO * A));
  const roc = Math.max(0, (Pmax - Ph) * ETA_P * ETA_M / Wn);
  const hoverThr = Math.min(1, 1 / twr);
  const maxA = bat.mah / 1000 * bat.cmax;

  const warnings = [];
  const bad = t => warnings.push({k:'bad', t}), ok = t => warnings.push({k:'ok', t}), meh = t => warnings.push({k:'meh', t});
  ok('وزنك ' + bodyKg + ' كغ + المعدات ' + gearKg.toFixed(0) + ' كغ = ' + M.toFixed(0) + ' كغ. الدوار ' + prop.D + ' م: حمل القرص ' + dl.toFixed(0) + ' نيوتن/م² وسرعة الهواء الهابط ~' + vi.toFixed(1) + ' م/ث.');
  if (!chute.w) bad('لا توجد مظلة احتياطية: تعطل المحرك من ارتفاع قاتل. أضف مظلة قبل الاختبار.');
  else ok('المظلة الاحتياطية موجودة (أقل ارتفاع آمن للفتح ' + chute.minAlt + ' م).');
  twr < 1 ? bad('دفع الدوار ' + (Tn / GRAV).toFixed(0) + ' كغ أقل من وزنك الكلي ' + M.toFixed(0) + ' كغ: لن ترتفع. اختر محركاً أقوى أو دواراً أكبر أو خفّف الوزن.') :
    (twr < 1.15 ? meh('الإقلاع العمودي ممكن لكن الهامش صغير (الدفع/الوزن = ' + twr.toFixed(2) + '): صعود بطيء وبلا قدرة مناورة.') :
    ok('إقلاع عمودي: الدفع ' + (Tn / GRAV).toFixed(0) + ' كغ (' + twr.toFixed(2) + ' من الوزن)، والتحويم عند ~' + (hoverThr * 100).toFixed(0) + '% من القدرة.'));
  dl > 140 ? meh('حمل القرص مرتفع (' + dl.toFixed(0) + ' نيوتن/م²): هواء هابط عنيف واستهلاك أعلى. كبّر الدوار.') : ok('حمل القرص مقبول (' + dl.toFixed(0) + ' نيوتن/م²).');
  if (cellsN > cHi) bad('جهد البطارية (' + cellsN + 'S) أعلى من الحد الآمن للمحرك (' + cHi + 'S): سيحترق.');
  else if (cellsN < cLo) meh('بطارية ' + cellsN + 'S أقل من المطلوب (' + cLo + 'S): تقل القدرة والدفع كثيراً.');
  else ok('جهد البطارية (' + cellsN + 'S) مناسب للمحرك.');
  if (esc.a < Imax * 1.15) bad('الـ ESC (' + esc.a + 'A) أصغر من التيار الأقصى (' + Imax.toFixed(0) + 'A): سيحترق.');
  else ok('الـ ESC مناسب (التيار الأقصى ~' + Imax.toFixed(0) + 'A).');
  if (Imax > maxA) bad('البطارية لا تتحمل التيار (' + Imax.toFixed(0) + 'A مطلوب، حدها ~' + maxA.toFixed(0) + 'A): استخدم بطارية تفريغ عالٍ.');
  timeMin < 4 ? meh('زمن التحويم قصير (' + timeMin.toFixed(1) + ' د): قدرة التحويم ~' + (Ph / 1000).toFixed(0) + ' kW.') : ok('زمن التحويم ~' + timeMin.toFixed(1) + ' د بقدرة ~' + (Ph / 1000).toFixed(0) + ' kW.');
  gearKg > 45 ? bad('المعدات ثقيلة جداً (' + gearKg.toFixed(0) + ' كغ) على الحزام: خطر على العمود الفقري.') : (gearKg > 30 ? meh('المعدات ثقيلة (' + gearKg.toFixed(0) + ' كغ): يلزم حزام ساقين وحامل هبوط قوي.') : ok('وزن المعدات ' + gearKg.toFixed(0) + ' كغ مقبول.'));
  if (!sel.fc.stabil) bad('بلا متحكم طيران: دوار واحد فوق الرأس غير مستقر ذاتياً، والتحويم اليدوي شبه مستحيل.');
  ok('الاستلقاء: يميل الجسم تحت الدوار حتى يصبح أفقياً فتقل مقاومة الهواء وتزيد سرعة التقدم القصوى، وتُفرد حوامل هبوط عند الاستلقاء.');
  return {isHover:true, isHuman:false, isQuad:false, type:'hover', flap:false, nMot:1, nServo, sel, fr, bom, mass, cost, thrust:Tn / GRAV * 1000,
    ampsMotor:Imax, amps:Imax, twr, S:0, stall:0, wl:0, cruiseThr:hoverThr, timeMin, cruiseSpeed:9, rcKm:999, range:10 * timeMin * 60 / 1000 * .7,
    warnings, clmax:0, k:0, cd:.03, bodyKg, b:prop.D, D:prop.D, A, kw:Pmax / 1000, roc, whNom, whUse, Tn, Wn, M, gearKg, mot, prop,
    chuteOpen:chute.open, vt:null, twrV:0, hoverMin:timeMin, Ph, ld:0, hoverThr, dl, vi, Imax};
}

/* ======================= المشهد ثلاثي الأبعاد ======================= */
const container = $('canvas-container');
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x87CEEB);
scene.fog = new THREE.Fog(0x87CEEB, 150, 1200);
const camera = new THREE.PerspectiveCamera(70, innerWidth / innerHeight, .1, 3000);
const renderer = new THREE.WebGLRenderer({antialias:true});
renderer.setSize(innerWidth, innerHeight);
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
container.appendChild(renderer.domElement);
scene.add(new THREE.AmbientLight(0xffffff, .65));
const sun = new THREE.DirectionalLight(0xffffff, .8); sun.position.set(100, 200, 50); scene.add(sun);
const ground = new THREE.Mesh(new THREE.PlaneGeometry(6000, 6000), new THREE.MeshStandardMaterial({color:0x3d7a3a}));
ground.rotation.x = -Math.PI / 2; ground.position.y = -.01; scene.add(ground);
const runway = new THREE.Mesh(new THREE.PlaneGeometry(12, 500), new THREE.MeshStandardMaterial({color:0x444a52}));
runway.rotation.x = -Math.PI / 2; runway.position.set(0, 0, 200); scene.add(runway);
for (let i = 0; i < 90; i++){
  const t = new THREE.Mesh(new THREE.ConeGeometry(2, 8, 6), new THREE.MeshStandardMaterial({color:0x1f5a2a}));
  const a = Math.random() * 6.283, r = 60 + Math.random() * 900;
  t.position.set(Math.cos(a) * r, 4, Math.sin(a) * r); scene.add(t);
}
const planeGroup = new THREE.Group(); planeGroup.rotation.order = 'YXZ'; scene.add(planeGroup);
let spinners = [];

function M(col){ return new THREE.MeshStandardMaterial({color:col}); }
function box(w, h, d, col, x, y, z){ const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), M(col)); m.position.set(x || 0, y || 0, z || 0); planeGroup.add(m); return m; }

/* ======================= نموذج القطع القابل للتركيب ======================= */
let stage = 'select', built = false, held = null, autoRun = false;
let MP = [], fuseMat = null;
const orb = {yaw:.8, pitch:.35, dist:11};
const LBL = {wing:'الجناح', tail:'الذيل', servo:'السيرفو', motor:'المحرك', esc:'متحكم السرعة ESC', battery:'البطارية', fc:'متحكم الطيران', rc:'جهاز الاستقبال', cam:'الكاميرا', prop:'المروحة', chute:'المظلة الاحتياطية', vtol:'مروحة رفع'};
const MT = {
  wing:'يُثبَّت فوق الهيكل بزاوية سقوط موجبة ~2° مع تماثل تام بين الجهتين.',
  tail:'في مؤخرة الهيكل: المثبت الأفقي مستوٍ وعمودي على الزعنفة ليعطي ثباتاً.',
  servo:'يحرك الأسطح المتحركة (الجنيحات/المصعد/الدفة) عبر قضبان دفع قصيرة.',
  motor:'في مقدمة الهيكل مع زاوية دفع ~2° لأسفل ولليمين لمقاومة عزم الدوران.',
  esc:'داخل الهيكل في مجرى هواء للتبريد؛ يربط البطارية بأسلاك المحرك الثلاثة.',
  battery:'تحت الهيكل على منزلق: حرّكها أماماً أو خلفاً لضبط مركز الثقل.',
  fc:'قرب مركز الثقل وبعيداً عن المحرك والـ ESC، والسهم نحو الأمام.',
  rc:'داخل الهيكل بعيداً عن الكربون والمعادن، والهوائيات بزاوية 90° بينهما.',
  cam:'في المقدمة، ثابتة ومعزولة عن الاهتزاز.',
  prop:'تُركَّب أخيراً بعد التأكد من اتجاه المحرك؛ الجهة المنحنية للأمام.',
  chute:'في أعلى الحقيبة بمقبض سهل الوصول، مطوية بإتقان وبمنع التشابك مع الجناح.'
};
const V = (x, y, z) => new THREE.Vector3(x, y, z);
function bx(g, w, h, d, col, x, y, z){ const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), M(col)); m.position.set(x || 0, y || 0, z || 0); g.add(m); return m; }

function buildModel(c){
  while (planeGroup.children.length) planeGroup.remove(planeGroup.children[0]);
  spinners = []; MP = []; fuseMat = null; HV = null;
  const S = c.sel, hasFc = !!(S.fc.w || S.fc.c), big = S.prop.tm >= 1.2;
  function mk(o, fill){
    const par = o.par || planeGroup, g = new THREE.Group(); par.add(g); fill(g);
    const gh = new THREE.Mesh(new THREE.SphereGeometry(.2, 12, 10), new THREE.MeshBasicMaterial({color:0xff9f1c, transparent:true, opacity:.4, depthTest:false}));
    gh.position.copy(o.pos); gh.renderOrder = 10; gh.visible = false; par.add(gh);
    const i = o.i || 0, cnt = o.cnt || 1;
    const m = {slot:o.slot, id:o.slot + i, label:LBL[o.slot] + (cnt > 1 ? ' ' + (i + 1) : ''), part:S[o.slot], g, ghost:gh, out:o.out || V(0, 3, 0), needs:o.needs || [], hint:o.hint || MT[o.slot], mounted:true, anim:1};
    g.traverse(x => { if (x.isMesh) x.userData.mp = m; }); gh.userData.mp = m;
    MP.push(m); return m;
  }
  if (c.isQuad){
    const fr = new THREE.Group(); planeGroup.add(fr);
    bx(fr, 1.2, .4, 1.2, 0x333333);
    [Math.PI / 4, -Math.PI / 4].forEach(a => { bx(fr, 5.2, .14, .28, 0x666666).rotation.y = a; });
    const P = [[1.85,1.85],[-1.85,1.85],[1.85,-1.85],[-1.85,-1.85]];
    P.forEach(([x, z], i) => mk({slot:'motor', i, cnt:4, pos:V(x, .2, z), hint:'على طرف كل ذراع؛ اثنان CW واثنان CCW بالتبادل القطري.'}, g => {
      const mo = new THREE.Mesh(new THREE.CylinderGeometry(.22, .22, .3, 10), M(0x222222)); mo.position.set(x, .2, z); g.add(mo); }));
    P.forEach(([x, z], i) => mk({slot:'esc', i, cnt:4, pos:V(x * .55, .18, z * .55), needs:['motor' + i]}, g => bx(g, .3, .1, .3, 0xcc3333, x * .55, .15, z * .55)));
    mk({slot:'battery', pos:V(0, -.3, 0), out:V(0, -3, 0), needs:['esc0','esc1','esc2','esc3']}, g => bx(g, .7, .25, .5, 0xffcc00, 0, -.3, 0));
    if (hasFc) mk({slot:'fc', pos:V(0, .28, 0), needs:['battery0']}, g => bx(g, .4, .08, .4, 0x22aa55, 0, .28, 0));
    mk({slot:'rc', pos:V(-.35, .28, -.35), needs:[hasFc ? 'fc0' : 'battery0']}, g => bx(g, .2, .1, .3, 0x333355, -.35, .28, -.35));
    if (S.cam.w) mk({slot:'cam', pos:V(0, -.1, .7), out:V(0, -3, 0)}, g => bx(g, .25, .25, .25, 0x111111, 0, -.1, .7));
    P.forEach(([x, z], i) => mk({slot:'prop', i, cnt:4, pos:V(x, .75, z), needs:['motor' + i, 'esc' + i]}, g => {
      const pr = bx(g, 1.5, .03, .12, i % 2 ? 0xff5533 : 0x35d0ff, x, .4, z); spinners.push({m:pr, axis:'y', dir:i % 2 ? 1 : -1}); }));
    return;
  }
  if (c.isHover){ buildHover(c, mk, S); return; }
  if (c.isHuman){
    // طيار مستلقٍ: الرأس نحو +z، الظهر نحو +y، الجناح يخرج من حقيبة الظهر، والمروحة خلف القدمين على عمود
    const sc = Math.cbrt(c.bodyKg / 75), wb = c.b, ch = c.S / c.b, zc = .08 * sc;
    const fr = new THREE.Group(); planeGroup.add(fr);
    bx(fr, .42 * sc, .24 * sc, .7 * sc, 0xff4d1a, 0, 0, .1 * sc);
    const hd = new THREE.Mesh(new THREE.SphereGeometry(.14 * sc, 12, 10), M(0xe0b090)); hd.position.set(0, .03, .62 * sc); fr.add(hd);
    const hm = new THREE.Mesh(new THREE.SphereGeometry(.165 * sc, 12, 10), M(0xffd400)); hm.position.set(0, .07 * sc, .6 * sc); fr.add(hm);
    [-1, 1].forEach(sx => {
      bx(fr, .13 * sc, .13 * sc, .85 * sc, 0x1c3a6b, sx * .1 * sc, -.02, -.72 * sc);
      bx(fr, .1 * sc, .1 * sc, .62 * sc, 0xff4d1a, sx * .3 * sc, 0, .5 * sc);
    });
    fuseMat = M(0x444a55);
    const pack = new THREE.Mesh(new THREE.BoxGeometry(.5 * sc, .22, .75 * sc), fuseMat); pack.position.set(0, .2 * sc + .05, zc); fr.add(pack);
    const yP = Math.max(.45, c.D / 2 + .15), zM = -1.35 * sc, zP = zM - .23;
    bx(fr, .07, .07, -zM - .25, 0x555555, 0, yP, (zM - .25) / 2);
    bx(fr, .07, yP - .25, .07, 0x555555, 0, (yP + .25) / 2, -.3 * sc);
    const yi = .26 * sc;
    const whalf = wb / 2, WN = 6, wseg = whalf / WN, WDIH = .12;
    const chAt = x => ch * (1.3 - .8 * Math.abs(x) / whalf), yAt = x => .46 + Math.abs(x) * WDIH, zAt = x => .05 - Math.abs(x) * .12;
    // الجناح يكون مطوياً (ضيقاً) داخل الحقيبة أثناء التركيب ثم ينفرد عند تركيبه. كل نصف جناح مجموعة بمفصل عند الكتف ليمكنه الرفرفة
    let wingHalves = null;
    const wingM = mk({slot:'wing', pos:V(0, .5, .05), out:V(0, 0, 0), hint:'ينفرد من الحقيبة ويُقفل في المنتصف فوق الكتفين؛ باعه ' + wb.toFixed(1) + ' م وطوله مطوياً ~' + c.fold.toFixed(1) + ' م. الجهتان متماثلتان تماماً.' + (c.flap ? ' ذراعا الرفرفة تتصلان بعلبة تروس من المحرك.' : '')}, g => {
      wingHalves = [];
      [-1, 1].forEach(sx => {
        const hg = new THREE.Group(); hg.position.set(0, .46, .05); g.add(hg); wingHalves.push(hg);
        for (let i = 0; i < WN; i++){
          const xc = sx * (i + .5) * wseg;
          const sg = bx(hg, wseg * 1.04, .045, chAt(xc), i % 2 ? 0xe8dcc8 : 0xf4ecda, xc, yAt(xc) - .46, zAt(xc) - .05);
          sg.rotation.z = sx * Math.atan(WDIH);
        }
        for (let j = 0; j < 5; j++){
          const fe = bx(hg, .45, .025, .11, j % 2 ? 0x5a4632 : 0x7a6244, sx * (whalf + .2), yAt(whalf) + .05 + j * .015 - .46, zAt(whalf) + (j - 2) * .11 - .05);
          fe.rotation.y = sx * (j - 2) * .14; fe.rotation.z = sx * .28;
        }
      });
      bx(g, .5, .07, ch * 1.3, 0xc9bda4, 0, .47, .05);
    });
    wingM.flap = wingHalves;
    [-1, 1].forEach((sx, i) => mk({slot:'servo', i, cnt:2, pos:V(sx * wb * .3, yAt(wb * .3) + .05, zAt(wb * .3) - chAt(wb * .3) / 2 + .1), needs:['wing0'], hint:'في الحافة الخلفية للجناح لتحريك الجنيحات (Flaperons) للتحكم بالميلان والارتفاع.'},
      g => bx(g, .16, .08, .2, 0x2a6fd6, sx * wb * .3, yAt(wb * .3) + .05, zAt(wb * .3) - chAt(wb * .3) / 2 + .1)));
    mk({slot:'motor', pos:V(0, yP, zM), out:V(0, 0, -4), needs:['wing0'], hint:'على عمود خلف القدمين وبمحاذاة مركز الثقل قدر الإمكان؛ يدفع للأمام وبعيداً عن الجسم.'}, g => {
      const n = new THREE.Mesh(new THREE.CylinderGeometry(.14, .14, .3, 12), M(0xaaaaaa)); n.rotation.x = Math.PI / 2; n.position.set(0, yP, zM); g.add(n); });
    mk({slot:'esc', pos:V(0, yi, zc - .25 * sc), needs:['motor0'], hint:'داخل الحقيبة قرب المحرك مع تبريد وسلك ثلاثي سميك إلى العمود.'}, g => bx(g, .2, .1, .14, 0xcc3333, 0, yi, zc - .25 * sc));
    if (S.fc.w || S.fc.c) mk({slot:'fc', pos:V(0, yi, zc - .08 * sc), needs:['battery0'], hint:'قرب مركز الثقل، بعيداً عن الـ ESC والمحرك، والسهم نحو الأمام.'}, g => bx(g, .14, .06, .14, 0x22aa55, 0, yi, zc - .08 * sc));
    if (S.chute.w) mk({slot:'chute', pos:V(0, yi, zc + .08 * sc), out:V(0, 3, 0), needs:['battery0']}, g => bx(g, .26, .1, .18, 0xff5533, 0, yi, zc + .08 * sc));
    mk({slot:'battery', pos:V(0, yi, zc + .26 * sc), out:V(0, 3, 0), needs:['esc0'], hint:'في الجيب العلوي للحقيبة مع فيوز رئيسي ومفتاح قطع طوارئ بحبل بمتناول اليد، ومعزولة حرارياً عن ظهرك.'}, g => bx(g, .3, .12, .2, 0xffcc00, 0, yi, zc + .26 * sc));
    if (S.cam.w) mk({slot:'cam', pos:V(0, .2, .78 * sc), out:V(0, 3, 0)}, g => bx(g, .1, .1, .12, 0x111111, 0, .2, .78 * sc));
    mk({slot:'prop', pos:V(0, yP, zP), out:V(0, 0, -5), needs:['motor0', 'esc0']}, g => {
      const pr = bx(g, c.D, .05, .12, 0x222222, 0, yP, zP); spinners.push({m:pr, axis:'z', dir:1}); });
    if (c.vt){
      // 4 وحدات رفع (ذراع + محرك + مروحة أفقية) تنفرد من جانبي الحقيبة تحت مستوى الجسم
      const vr = c.vt.D / 2, vx = .35 + vr + .12, vy = -.2;
      let vi = 0;
      [.62 * sc, -.7 * sc].forEach(vz => [-1, 1].forEach(sx => {
        const i = vi++, x = sx * vx, len = vx - .22;
        mk({slot:'vtol', i, cnt:4, pos:V(x, vy + .2, vz), out:V(sx * 2, 0, 0), hint:'ذراع كربون ينفرد من جانب الحقيبة بمحرك ومروحة رفع أفقية. اثنان يدوران CW واثنان CCW بالتبادل القطري.'}, g => {
          bx(g, len, .06, .06, 0x555555, sx * (.22 + len / 2), vy, vz);
          bx(g, .06, .06, Math.abs(vz - zc), 0x555555, sx * .22, vy, (vz + zc) / 2);
          const mo = new THREE.Mesh(new THREE.CylinderGeometry(.1, .1, .2, 10), M(0x333333)); mo.position.set(x, vy + .12, vz); g.add(mo);
          const pr = bx(g, c.vt.D, .03, .1, (i % 2) ? 0xff5533 : 0x35d0ff, x, vy + .26, vz); spinners.push({m:pr, axis:'y', dir:(i % 2) ? 1 : -1, lift:1});
        });
      }));
    }
    return;
  }
  const isWing = c.type === 'wing', cargo = c.fr === PARTS.frame.cargo;
  const L = isWing ? 2.4 : (cargo ? 7 : 5.2), R = cargo ? .8 : (isWing ? .35 : .4);
  const fr = new THREE.Group(); planeGroup.add(fr);
  fuseMat = M(isWing ? 0xdddddd : (cargo ? 0x7a7a7a : 0xd0d4dc));
  const fus = new THREE.Mesh(new THREE.CylinderGeometry(R, R * .6, L, 10), fuseMat); fus.rotation.x = Math.PI / 2; fr.add(fus);
  const span = Math.max(3, c.S * 18), chord = isWing ? 1.9 : 1.1, wz = isWing ? -.3 : .4, tz = -L / 2 + .3;
  mk({slot:'wing', pos:V(0, .45, wz), out:V(0, 4, 0)}, g => {
    bx(g, span, .12, chord, isWing ? 0xe8e8ee : 0xeeeeee, 0, .05, wz);
    if (isWing){ bx(g, .1, .8, .8, 0xff9f1c, span / 2 - .1, .4, -.9); bx(g, .1, .8, .8, 0xff9f1c, -span / 2 + .1, .4, -.9); }
  });
  let tl = null;
  if (c.type === 'plane' && (S.tail.w || S.tail.c)) tl = mk({slot:'tail', pos:V(0, .65, tz), out:V(0, 0, -4)}, g => {
    if (S.tail === PARTS.tail.conv){ bx(g, span * .38, .1, .7, 0xeeeeee, 0, .1, tz); bx(g, .1, 1.1, .8, 0xff9f1c, 0, .6, tz); }
    else { bx(g, .1, 1.3, .7, 0xff9f1c, .55, .55, tz).rotation.z = -.6; bx(g, .1, 1.3, .7, 0xff9f1c, -.55, .55, tz).rotation.z = .6; }
  });
  const sv = (i, x, y, z, needs) => mk({slot:'servo', i, cnt:c.nServo, pos:V(x, y, z), needs}, g => bx(g, .22, .16, .3, 0x2a6fd6, x, y, z));
  if (c.nServo === 2){ sv(0, span * .3, .2, wz - .2, ['wing0']); sv(1, -span * .3, .2, wz - .2, ['wing0']); }
  else if (c.nServo === 4){
    sv(0, span * .3, .2, wz + .2, ['wing0']); sv(1, -span * .3, .2, wz + .2, ['wing0']);
    sv(2, .3, .25, tz + .6, tl ? ['tail0'] : []); sv(3, -.3, .25, tz + .6, tl ? ['tail0'] : []);
  }
  mk({slot:'motor', pos:V(0, 0, L / 2 + .1), out:V(0, 0, 4)}, g => {
    const n = new THREE.Mesh(new THREE.CylinderGeometry(.2, .2, .45, 10), M(0xaaaaaa)); n.rotation.x = Math.PI / 2; n.position.set(0, 0, L / 2 + .1); g.add(n); });
  mk({slot:'esc', pos:V(0, 0, -L * .08), needs:['motor0']}, g => bx(g, .3, .15, .5, 0xcc3333, 0, 0, -L * .08));
  mk({slot:'battery', pos:V(0, -R - .12, .2), out:V(0, -3, 0), needs:['esc0']}, g => bx(g, .5, .25, 1, 0xffcc00, 0, -R - .12, .2));
  if (hasFc) mk({slot:'fc', pos:V(0, .05, L * .06), needs:['battery0']}, g => bx(g, .3, .08, .3, 0x22aa55, 0, .05, L * .06));
  mk({slot:'rc', pos:V(0, .08, -L * .2), needs:[hasFc ? 'fc0' : 'battery0']}, g => bx(g, .2, .1, .3, 0x333355, 0, .08, -L * .2));
  if (S.cam.w) mk({slot:'cam', pos:V(0, -R - .1, L / 2 - .6), out:V(0, -3, 0)}, g => bx(g, .25, .25, .3, 0x111111, 0, -R - .1, L / 2 - .6));
  mk({slot:'prop', pos:V(0, 0, L / 2 + .7), out:V(0, 0, 5), needs:['motor0', 'esc0']}, g => {
    const pr = bx(g, big ? 2.4 : 1.7, .08, .14, 0x222222, 0, 0, L / 2 + .4); spinners.push({m:pr, axis:'z', dir:1}); });
}

/* ======================= نموذج الرجل ذي المروحة العلوية ======================= */
// الهرم: planeGroup (الموضع والاتجاه) ← root (ارتفاع المفصل + ميل الدوار) ← rig (العمود + الدوار + المحرك) و hinge (المفصل الدوّار) ← fig (الجسم)
// الجسم معلّق من مفصل أفقي أسفل العمود فيدور من الوقوف إلى الاستلقاء تحت الدوار الذي يبقى أفقياً فوقه.
let HV = null;
function buildHover(c, mk, S){
  const sc = Math.cbrt(c.bodyKg / 75), Lm = 1.05 * sc, R = c.D / 2;
  const SKIN = 0xe0b08c, SUIT = 0xff5a1f, PANT = 0x1c3a6b, DARK = 0x222831, HELM = 0xffd400;
  const root = new THREE.Group(); planeGroup.add(root);
  const rig = new THREE.Group(); root.add(rig);
  const hinge = new THREE.Group(); root.add(hinge);
  const fig = new THREE.Group(); fig.scale.setScalar(sc); fig.position.set(0, 0, .17 * sc); hinge.add(fig);
  const ell = (par, rx, ry, rz, col, x, y, z) => { const m = new THREE.Mesh(new THREE.SphereGeometry(1, 18, 14), M(col)); m.scale.set(rx, ry, rz); m.position.set(x, y, z); par.add(m); return m; };
  const cyl = (par, r1, r2, h, col, x, y, z) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(r1, r2, h, 14), M(col)); m.position.set(x, y, z); par.add(m); return m; };
  // طرف يبدأ من المفصل ويمتد نحو -y (يُدار حول x ليتحرك للأمام/الخلف)
  const limb = (par, x, y, z, len, r1, r2, col, jr) => {
    const g = new THREE.Group(); g.position.set(x, y, z); par.add(g);
    cyl(g, r1, r2, len, col, 0, -len / 2, 0); ell(g, jr || r1, jr || r1, jr || r1, col, 0, 0, 0); return g;
  };

  // ---- الجسم (شبه واقعي): صدر وخصر وحوض وعنق ورأس بخوذة وزجاج وذراعان وساقان وحذاءان ----
  ell(fig, .20, .26, .115, SUIT, 0, -.08, .10);
  cyl(fig, .15, .13, .22, SUIT, 0, -.36, .10).scale.z = .75;
  ell(fig, .175, .11, .115, PANT, 0, -.47, .095);
  cyl(fig, .165, .165, .05, DARK, 0, -.43, .095).scale.z = .8;
  cyl(fig, .045, .05, .10, SKIN, 0, .20, .07);
  const head = new THREE.Group(); head.position.set(0, .32, .075); fig.add(head);
  ell(head, .092, .11, .10, SKIN, 0, 0, 0);
  ell(head, .014, .02, .02, SKIN, 0, -.012, .098);
  [-1, 1].forEach(sx => { ell(head, .012, .03, .02, SKIN, sx * .09, 0, 0); bx(head, .012, .09, .012, DARK, sx * .088, -.06, .03); });
  const hs = new THREE.Mesh(new THREE.SphereGeometry(.125, 18, 12, 0, Math.PI * 2, 0, Math.PI * .58), M(HELM)); hs.position.set(0, .012, -.004); head.add(hs);
  bx(head, .15, .045, .014, 0x10161f, 0, .038, .121);
  [-1, 1].forEach(sx => {
    ell(fig, .065, .065, .065, SUIT, sx * .215, .11, .10);
    bx(fig, .045, .42, .012, DARK, sx * .10, -.07, .212).rotation.z = -sx * .08;           // حزام الصدر
  });
  bx(fig, .24, .03, .012, DARK, 0, -.02, .213);
  const arms = [-1, 1].map(sx => {
    const ua = limb(fig, sx * .22, .11, .10, .29, .052, .044, SUIT, .055);
    const fa = limb(ua, 0, -.29, 0, .26, .043, .035, SUIT, .045);
    ell(fa, .042, .05, .042, DARK, 0, -.29, 0);
    return {ua, fa, sx};
  });
  const legs = [-1, 1].map(sx => {
    const th = limb(fig, sx * .09, -.46, .09, .42, .075, .058, PANT, .078);
    const sh = limb(th, 0, -.42, 0, .40, .056, .04, PANT, .058);
    bx(sh, .085, .06, .26, DARK, 0, -.405, .06);
    return {th, sh, sx};
  });
  // ---- الحقيبة والمفصل والعمود ----
  fuseMat = M(0x4a5260);
  const pack = new THREE.Mesh(new THREE.BoxGeometry(.36, .50, .17), fuseMat); pack.position.set(0, -.20, -.085); fig.add(pack);
  const pin = cyl(fig, .03, .03, .30, 0xbfc5cc, 0, 0, -.17); pin.rotation.z = Math.PI / 2;
  cyl(rig, .036, .036, Lm * .55, 0x777777, 0, Lm * .275, 0);
  cyl(rig, .026, .026, Lm, 0x999999, 0, Lm * .5, 0);
  bx(rig, .14, .06, .10, 0x666666, 0, .02, 0);
  cyl(rig, .13, .13, .015, 0x555555, 0, Lm - .26, 0);   // قرص السواشبليت

  // ---- القطع القابلة للتركيب ----
  mk({slot:'motor', par:rig, pos:V(0, Lm, 0), out:V(0, 3, 0), hint:'عند محور الدوار فوق الرأس مباشرة (محرك مباشر بلا علبة تروس) وعلى عمود كربون بتثبيت اهتزازي.'}, g => {
    cyl(g, .13, .13, .22, 0xaaaaaa, 0, Lm, 0); });
  mk({slot:'esc', par:rig, pos:V(0, Lm * .5, .07), out:V(0, 0, 3), needs:['motor0'], hint:'على العمود في مجرى الهواء الهابط من الدوار ليتبرد، وبأقصر سلك ثلاثي ممكن إلى المحرك.'}, g => {
    bx(g, .12, .20, .07, 0xcc3333, 0, Lm * .5, .07); });
  for (let i = 0; i < 3; i++){
    const a = i * 2.0944 + 1.5708, x = Math.cos(a) * .10, z = Math.sin(a) * .10;
    mk({slot:'servo', i, cnt:3, par:rig, pos:V(x, Lm - .26, z), needs:['motor0'], hint:'ثلاثة سيرفوهات بزاوية 120° تحرّك قرص السواشبليت: صعود/هبوط جماعي، وميل أمامي وجانبي (Cyclic) للتحكم بالاتجاه.'}, g => {
      bx(g, .07, .12, .05, 0x2a6fd6, x, Lm - .26, z); });
  }
  if (S.fc.w || S.fc.c) mk({slot:'fc', par:rig, pos:V(0, .14, .07), needs:['esc0'], hint:'عند قاعدة العمود قرب المفصل (أقل اهتزازاً)، والسهم نحو الأمام. هو الذي يثبّت الدوار ويمنع انقلابه.'}, g => {
    bx(g, .10, .03, .08, 0x22aa55, 0, .14, .07); });
  mk({slot:'prop', par:rig, pos:V(0, Lm + .18, 0), out:V(0, 4, 0), needs:['motor0', 'esc0'], hint:'يُركَّب أخيراً: 3 شفرات بقطر ' + c.D + ' م مع التأكد من اتجاه الدوران ومن عدم وجود أي جسم داخل دائرة الدوار.'}, g => {
    const bl = new THREE.Group(); bl.position.set(0, Lm + .18, 0); g.add(bl);
    for (let k = 0; k < 3; k++){
      const arm = new THREE.Group(); arm.rotation.y = k * 2.0944; bl.add(arm);
      bx(arm, R, .018, .13, 0x1b1f26, R / 2, 0, 0).rotation.x = .05;
      bx(arm, .14, .02, .135, 0xff5533, R - .07, 0, 0);
    }
    cyl(bl, .07, .07, .07, 0x888888, 0, 0, 0);
    spinners.push({m:bl, axis:'y', dir:1}); });
  mk({slot:'battery', par:fig, pos:V(0, -.27, -.09), out:V(0, 0, -3), needs:['esc0'], hint:'داخل الحقيبة خلف الظهر بعيداً عن الحرارة، مع فيوز رئيسي ومفتاح قطع طوارئ بحبل بمتناول اليد.'}, g => {
    bx(g, .26, .22, .09, 0xffcc00, 0, -.27, -.09); });
  mk({slot:'rc', par:fig, pos:V(-.13, .05, .225), out:V(0, 0, 3), needs:[(S.fc.w || S.fc.c) ? 'fc0' : 'esc0'], hint:'وحدة تحكم صغيرة على الصدر وقبضتان بيديك: اليمنى للميل والاتجاه، واليسرى للارتفاع.'}, g => {
    bx(g, .07, .10, .03, 0x333355, -.13, .05, .225); });
  if (S.chute.w) mk({slot:'chute', par:fig, pos:V(0, -.03, -.09), out:V(0, 3, 0), needs:['battery0'], hint:'في أعلى الحقيبة تحت العمود بمقبض سهل الوصول، مطوية بعيداً عن الدوار.'}, g => {
    bx(g, .28, .12, .10, 0xff5533, 0, -.03, -.09); });
  if (S.cam.w) mk({slot:'cam', par:fig, pos:V(0, .455, .12), out:V(0, 3, 0)}, g => {
    bx(g, .05, .04, .06, 0x111111, 0, .455, .12); });

  // قرص الدوار الشفاف (يظهر عند الدوران) وحامل الهبوط (يُفرد عند الاستلقاء)
  const disc = new THREE.Mesh(new THREE.CircleGeometry(R, 40), new THREE.MeshBasicMaterial({color:0x9fdcff, transparent:true, opacity:0, side:THREE.DoubleSide, depthWrite:false}));
  disc.rotation.x = -Math.PI / 2; disc.position.set(0, Lm + .18, 0); rig.add(disc);
  const skid = new THREE.Group(); planeGroup.add(skid); skid.visible = false;
  const struts = new THREE.Group(); skid.add(struts);
  [-1, 1].forEach(sx => { bx(skid, .04, .04, 1.9 * sc, 0x444444, sx * .36 * sc, .03, 0); bx(struts, .035, 1, .035, 0x444444, sx * .36 * sc, .5, 0); });
  const skidTop = bx(skid, .76 * sc, .035, .035, 0x444444, 0, 1, 0);
  HV = {root, rig, hinge, fig, head, arms, legs, disc, skid, struts, skidTop, sc, H0:1.315 * sc, H1:.65 * sc};
  applyHoverPose(0, IDLE);
}
// p = تقدّم الوضعية (0 وقوف … 1 استلقاء) و st = الحالة (للميل)
function applyHoverPose(p, st){
  if (!HV) return;
  const e = p * p * (3 - 2 * p), sc = HV.sc;
  HV.root.position.y = HV.H0 + (HV.H1 - HV.H0) * e;
  HV.root.rotation.x = st.pitch * Math.PI / 180; HV.root.rotation.z = st.roll * Math.PI / 180;
  HV.hinge.rotation.x = e * Math.PI / 2;
  HV.fig.position.y = e * .45 * sc;
  HV.head.rotation.x = -e * 1.1;
  HV.arms.forEach(a => { a.ua.rotation.x = -.45 - 2.15 * e; a.ua.rotation.z = a.sx * (.12 - .04 * e); a.fa.rotation.x = -1.25 + .9 * e; });
  HV.legs.forEach(l => { l.th.rotation.z = l.sx * (.03 + .05 * e); l.sh.rotation.x = .25 * e; });
  HV.skid.visible = e > .04;
  HV.struts.scale.y = Math.max(.01, HV.root.position.y);
  HV.skidTop.position.y = HV.root.position.y;
}

/* ======================= ورشة التركيب ======================= */
const byId = id => MP.find(x => x.id === id);
const ready = m => m.needs.every(id => { const o = byId(id); return !o || o.mounted; });
const nextMP = () => MP.find(m => !m.mounted && ready(m));
function setXray(on){ if (fuseMat){ fuseMat.transparent = on; fuseMat.opacity = on ? .3 : 1; fuseMat.depthWrite = !on; fuseMat.needsUpdate = true; } }
function fitCam(){ orb.dist = cfg.isHover ? 6.5 + cfg.D * 1.3 : cfg.isHuman ? 8 + cfg.b * .9 : (cfg.fr === PARTS.frame.cargo ? 15 : (cfg.isQuad ? 9 : 11)); }
function say(t){ $('banner').textContent = t; clearTimeout(say.t); say.t = setTimeout(refreshBuildUI, 5000); }

function refreshBuildUI(){
  const ch = $('chips'); ch.innerHTML = ''; const G = {};
  MP.forEach(m => { const g = G[m.slot] = G[m.slot] || {m, left:0}; if (!m.mounted) g.left++; });
  Object.keys(G).forEach(k => {
    const g = G[k], d = document.createElement('div');
    d.className = 'chip' + (held === k ? ' sel' : '') + (g.left ? '' : ' done'); d.id = 'chip-' + k;
    const s = document.createElement('small'); s.textContent = LBL[k];
    const b = document.createElement('b'); b.textContent = (g.left ? '' : '✓ ') + g.m.part.n + (g.left > 1 ? ' ×' + g.left : '');
    d.appendChild(s); d.appendChild(document.createElement('br')); d.appendChild(b);
    d.addEventListener('click', () => pickChip(k)); ch.appendChild(d);
  });
  const done = MP.filter(m => m.mounted).length; $('prog').textContent = done + '/' + MP.length;
  const nx = nextMP();
  $('banner').textContent = stage !== 'build' ? '' : (!nx
    ? '✅ اكتمل التركيب! اضغط «③ الاختبار» لتجربة الطيران.'
    : 'الخطوة ' + (done + 1) + '/' + MP.length + ': اختر «' + nx.part.n + '» من الصندوق ثم المس مكانها المتوهج على الطائرة. ' + nx.hint);
}
function pickChip(k){
  if (autoRun) return;
  held = held === k ? null : k;
  const m = MP.find(x => x.slot === k); refreshBuildUI();
  if (held) say('🧩 ' + m.part.n + ': ' + m.part.d + ' — ' + m.hint);
}
function mount(m){
  m.mounted = true;
  if (!MP.some(x => x.slot === m.slot && !x.mounted) && held === m.slot) held = null;
  if (MP.every(x => x.mounted)){ built = true; flash('✅ اكتمل التركيب! انتقل إلى ③ الاختبار', 2600); }
  refreshBuildUI();
}
function tryMount(m){
  if (held !== m.slot){
    say('⚠️ هذا مكان «' + m.label + '». اختر القطعة الصحيحة من الصندوق بالأسفل.');
    const c = $('chip-' + m.slot); if (c){ c.classList.add('hint'); setTimeout(() => c.classList.remove('hint'), 1500); }
    return;
  }
  const miss = m.needs.map(byId).filter(o => o && !o.mounted)[0];
  if (miss){ say('⛔ لا يمكن تركيب «' + m.label + '» الآن؛ ركّب أولاً: ' + miss.label); return; }
  mount(m);
}
function tryUnmount(m){
  if (held){ say('هذا المكان مشغول. المس القطعة بدون اختيار شيء من الصندوق لفكّها.'); return; }
  const dep = MP.find(x => x.mounted && x.needs.includes(m.id));
  if (dep){ say('⛔ فكّ «' + dep.label + '» أولاً قبل فكّ «' + m.label + '».'); return; }
  m.mounted = false; built = false; refreshBuildUI(); say('تم فك «' + m.label + '».');
}
const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
function tapAt(x, y){
  if (autoRun) return;
  ndc.set(x / innerWidth * 2 - 1, -(y / innerHeight) * 2 + 1); ray.setFromCamera(ndc, camera);
  const objs = [];
  MP.forEach(m => { if (m.ghost.visible) objs.push(m.ghost); if (m.mounted) m.g.traverse(o => { if (o.isMesh) objs.push(o); }); });
  const hs = ray.intersectObjects(objs, false);
  const h = hs.find(q => !q.object.userData.mp.mounted) || hs[0]; if (!h) return;
  const m = h.object.userData.mp; m.mounted ? tryUnmount(m) : tryMount(m);
}
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function autoBuild(){
  if (autoRun){ autoRun = false; return; }
  autoRun = true; held = null; $('auto-btn').textContent = '⏹ إيقاف';
  while (autoRun && stage === 'build'){
    const m = nextMP(); if (!m) break;
    held = m.slot; refreshBuildUI();
    $('banner').textContent = '🤖 الآلة تُركّب «' + m.part.n + '» في «' + m.label + '». ' + m.hint;
    await sleep(600); if (!autoRun || stage !== 'build') break;
    mount(m); await sleep(1000);
  }
  autoRun = false; held = null; $('auto-btn').textContent = '🤖 تركيب آلي'; refreshBuildUI();
}
function setStage(s){
  autoRun = false; $('auto-btn').textContent = '🤖 تركيب آلي';
  if (s === 'fly' && !built){ flash('🔧 ركّب الطائرة أولاً: يدوياً أو بالتركيب الآلي', 2800); s = 'build'; }
  stage = s; held = null;
  ['select', 'build', 'fly'].forEach(k => { document.body.classList.toggle('stage-' + k, k === s); $('st-' + k).classList.toggle('on', k === s); });
  if (s !== 'select') setDrawer(false);
  if (s === 'build') built = false;
  MP.forEach(m => { m.mounted = s !== 'build'; m.anim = m.mounted ? 1 : 0; });
  setXray(s === 'build');
  if (s === 'fly') resetState();
  if (s === 'fly' && cfg.isHover) flash('🚁 اضغط ＋ للإقلاع عمودياً (+3 م لكل ضغطة)، 🛬 للهبوط، 🛌 للاستلقاء', 4200);
  if (s === 'build' && cfg.warnings.some(w => w.k === 'bad')) flash('⚠️ في تصميمك أخطاء هندسية (راجع الفحوصات في ①): يمكنك التركيب لكن الاختبار قد يفشل', 3500);
  refreshBuildUI();
}
function animMounts(dt){
  const tm = performance.now() / 1000;
  MP.forEach(m => {
    const to = m.mounted ? 1 : 0; m.anim += Math.sign(to - m.anim) * Math.min(Math.abs(to - m.anim), dt * 1.8);
    const e = m.anim * m.anim * (3 - 2 * m.anim);
    m.g.position.copy(m.out).multiplyScalar(1 - e);
    const folded = cfg.isHuman && m.slot === 'wing';           // جناح الإنسان يبقى ظاهراً مطوياً ثم ينفرد
    m.g.visible = folded || m.anim > .01;
    if (folded) m.g.scale.x = .1 + .9 * e;
    const sg = stage === 'build' && !m.mounted; m.ghost.visible = sg;
    if (sg){
      const hit = held === m.slot && ready(m), ok = ready(m), p = Math.sin(tm * 6);
      m.ghost.material.color.setHex(hit ? 0x00ff88 : (ok ? 0xff9f1c : 0x555555));
      m.ghost.material.opacity = hit ? .55 + .3 * p : (ok ? .4 : .18); m.ghost.scale.setScalar(hit ? 1.2 + .25 * p : 1);
    }
  });
  // رفرفة الجناح (للجناح المرفرف فقط): التردد والسعة يتبعان الثروتل، وتهدأ عند تعطل المحرك أو فتح المظلة
  const wm = cfg.isHuman && MP.find(x => x.slot === 'wing');
  if (wm && wm.flap){
    let amp = 0, pw = 0;
    if (cfg.flap && wm.mounted){
      if (stage === 'fly'){
        pw = (state.battery > 0 && !state.engineOut && !state.chute) ? state.throttle : 0;
        amp = (state.engineOut || state.battery <= 0 || state.chute) ? .05 : .12 + .3 * pw;
      } else amp = .22;
    }
    flapPh += dt * 6.283 * (.9 + 2.4 * pw);
    const an = amp * Math.sin(flapPh);
    wm.flap[0].rotation.z = -an; wm.flap[1].rotation.z = an;
  }
}
function orbitCam(){
  const d = orb.dist, cp = Math.cos(orb.pitch);
  camera.position.lerp(V(Math.sin(orb.yaw) * cp * d, .5 + Math.sin(orb.pitch) * d, Math.cos(orb.yaw) * cp * d), .2);
  camera.lookAt(0, cfg.isHover ? 1.3 : .6, 0);
}
const ptrs = new Map(); let moved = 0, pinch0 = 0;
const pdist = () => { const a = [...ptrs.values()]; return Math.hypot(a[0].x - a[1].x, a[0].y - a[1].y); };
const cv = $('canvas-container');
cv.addEventListener('pointerdown', e => { ptrs.set(e.pointerId, {x:e.clientX, y:e.clientY}); if (ptrs.size === 1) moved = 0; if (ptrs.size === 2) pinch0 = pdist(); });
cv.addEventListener('pointermove', e => {
  const p = ptrs.get(e.pointerId); if (!p || stage === 'fly') return;
  const dx = e.clientX - p.x, dy = e.clientY - p.y; p.x = e.clientX; p.y = e.clientY; moved += Math.abs(dx) + Math.abs(dy);
  if (ptrs.size === 2){ const d = pdist(); if (pinch0) orb.dist = Math.max(5, Math.min(26, orb.dist * pinch0 / d)); pinch0 = d; }
  else { orb.yaw -= dx * .008; orb.pitch = Math.max(.05, Math.min(1.4, orb.pitch + dy * .008)); }
});
cv.addEventListener('pointerup', e => { const had = ptrs.delete(e.pointerId); if (had && ptrs.size === 0 && moved < 8 && stage === 'build') tapAt(e.clientX, e.clientY); });
cv.addEventListener('pointercancel', e => ptrs.delete(e.pointerId));
cv.addEventListener('wheel', e => { if (stage !== 'fly') orb.dist = Math.max(5, Math.min(26, orb.dist + e.deltaY * .01)); }, {passive:true});
$('st-select').addEventListener('click', () => { setStage('select'); setDrawer(true); });
$('st-build').addEventListener('click', () => setStage('build'));
$('st-fly').addEventListener('click', () => setStage('fly'));
$('auto-btn').addEventListener('click', autoBuild);
$('build-reset').addEventListener('click', () => setStage('build'));

/* ======================= الحالة والتحكم ======================= */
let state = {};
let launchMode = 'ground';
let flapPh = 0, camView = 0;
const IDLE = {x:0, z:0, alt:0, heading:0, pitch:0, roll:0};   // وضعية النموذج خارج الاختبار (في المركز دائماً)
const CAM_NAMES = ['خلفية بعيدة', 'قريبة', 'أمامية'];
const canopy = new THREE.Mesh(new THREE.SphereGeometry(3.4, 18, 10, 0, Math.PI * 2, 0, Math.PI / 2), new THREE.MeshStandardMaterial({color:0xff5533, side:THREE.DoubleSide}));
canopy.scale.y = .55; canopy.visible = false; scene.add(canopy);
function setLaunch(m){
  launchMode = m;
  $('t-launch').textContent = m === 'slope' ? '⛰️ منحدر 25م' : '🏃 ركض';
}
function resetState(){
  state = {speed:0, vz:0, alt:0, x:0, z:0, heading:0, throttle:0, pitch:0, roll:0, pitchIn:0, rollIn:0, battery:100, crashed:0, t:0, drift:0, chute:0, chuteT:0, engineOut:0, vtol:(cfg && cfg.vt) ? 1 : 0, liftF:0, pose:0, poseP:0, hold:(cfg && cfg.isHover && cfg.sel.fc.stabil) ? 1 : 0, holdAlt:0, arWarn:0};
  if (cfg && cfg.isHuman && launchMode === 'slope'){ state.alt = 25; state.speed = Math.max(cfg.stall * 1.25, 8); state.throttle = .55; state.vtol = 0; }
  $('t-vtol').textContent = state.vtol ? '🚁 رفع: تشغيل' : '🚁 رفع: إيقاف';
  planeGroup.position.set(0, .5, 0);
  $('t-fail').classList.remove('on');
  updateThrottleUI(); syncHoverUI();
}
function updateThrottleUI(){
  $('throttle-fill').style.height = Math.round(state.throttle * 100) + '%';
  $('throttle-text').textContent = Math.round(state.throttle * 100) + '%';
}
function setThrottle(v){ state.throttle = Math.max(0, Math.min(1, v)); updateThrottleUI(); }

$('btn-pitch-up').addEventListener('pointerdown', () => state.pitchIn = 1);
$('btn-pitch-down').addEventListener('pointerdown', () => state.pitchIn = -1);
$('btn-roll-left').addEventListener('pointerdown', () => state.rollIn = -1);
$('btn-roll-right').addEventListener('pointerdown', () => state.rollIn = 1);
addEventListener('pointerup', () => { state.pitchIn = 0; state.rollIn = 0; });
$('btn-thr-up').addEventListener('pointerdown', () => thrStep(.1));
$('btn-thr-down').addEventListener('pointerdown', () => thrStep(-.1));
function barSet(e){ if (cfg.isHover && state.hold){ state.hold = 0; syncHoverUI(); } const r = $('throttle-bar').getBoundingClientRect(); setThrottle(1 - (e.clientY - r.top) / r.height); }
$('throttle-bar').addEventListener('pointerdown', barSet);
$('throttle-bar').addEventListener('pointermove', e => { if (e.buttons) barSet(e); });
addEventListener('keydown', e => {
  const k = e.key;
  if (k === 'ArrowUp') state.pitchIn = 1; else if (k === 'ArrowDown') state.pitchIn = -1;
  else if (k === 'ArrowLeft') state.rollIn = -1; else if (k === 'ArrowRight') state.rollIn = 1;
  else if (k === 'w' || k === 'W') thrStep(.1); else if (k === 's' || k === 'S') thrStep(-.1);
  else if (k === 'r' || k === 'R') resetState();
});
addEventListener('keyup', () => { state.pitchIn = 0; state.rollIn = 0; });

function flash(text, ms){ const m = $('msg'); m.textContent = text; m.style.display = 'block'; clearTimeout(flash.t); flash.t = setTimeout(() => m.style.display = 'none', ms || 2000); }

/* ======================= الفيزياء ======================= */
function step(dt){
  const c = cfg, g = 9.81, rho = 1.225, m = c.mass / 1000, W = m * g, s = state;
  s.t += dt;
  if (s.crashed){ s.crashed -= dt; if (s.crashed <= 0) resetState(); return; }
  if (s.battery <= 0 && s.throttle > 0){ setThrottle(0); flash('🔋 نفدت البطارية', 2500); }
  if (c.isHover) hoverHold(dt);
  const dist = Math.hypot(s.x, s.z);
  const linked = dist / 1000 <= c.rcKm;
  if (!linked && !s.linkWarn){ s.linkWarn = 1; flash('📡 فقدان الاتصال!', 2500); }
  if (linked) s.linkWarn = 0;
  const thr = (linked && !s.engineOut && !s.chute) ? s.throttle : 0;
  const T = c.thrust * thr * g / 1000 * (.8 + .2 * s.battery / 100);
  const stabil = c.sel.fc.stabil;
  if (c.isHover) return stepHover(dt, T, thr, stabil);
  // الرفع العمودي: مراوح الرفع الأفقية تتلاشى تدريجياً مع اكتساب السرعة (من 0.5 إلى 1.1 من سرعة الانهيار) ويتسلم الجناح،
  // والمروحة الخلفية تعمل حسب خفض الأنف أو بعد اكتساب السرعة
  let Tm = T, Tl = 0, blend = 0;
  if (c.isHuman && c.vt && s.vtol){
    blend = Math.max(0, Math.min(1, 1 - (s.speed - .5 * c.stall) / (.6 * c.stall)));
    Tl = c.vt.Tn * thr * blend * (.8 + .2 * s.battery / 100);
    Tm = T * Math.max(Math.max(0, Math.min(1, -s.pitch / 10)), Math.max(0, Math.min(1, (s.speed - .5 * c.stall) / (.4 * c.stall))));
  }
  s.liftF = (c.vt && s.vtol) ? thr * blend : 0;

  if (c.isHuman && s.chute){
    // المظلة: انفتاح تدريجي ثم هبوط ثابت ~5.5 م/ث؛ الفتح من ارتفاع منخفض يعني اصطداماً بسرعة عالية
    s.chuteT += dt;
    const f = Math.min(1, s.chuteT / Math.max(.1, c.chuteOpen));
    s.vz += (-g * (1 - f) + ((s.chuteVT || -5.5) - s.vz) * 3 * f) * dt;
    s.speed *= Math.exp(-.8 * dt);
    s.pitch += (85 - s.pitch) * 1.5 * dt; s.roll *= Math.exp(-2 * dt);
    const impactC = s.vz;
    s.alt += s.vz * dt;
    if (s.alt <= 0){
      s.alt = 0; s.vz = 0;
      if (impactC < -8){ s.crashed = 2.2; flash('💥 فُتحت المظلة متأخراً: الارتفاع غير كافٍ!', 2400); }
      else flash('🪂 هبوط ناجح بالمظلة', 2200);
      s.chute = 0; s.speed = 0; s.pitch = 3; s.roll = 0;
    }
    s.x += Math.sin(s.heading) * s.speed * dt; s.z += Math.cos(s.heading) * s.speed * dt;
    return;
  }

  if (c.isQuad){
    s.pitch += 60 * s.pitchIn * dt; s.roll += 60 * s.rollIn * dt;
    if (!s.pitchIn) s.pitch *= Math.exp(-(2 + 4 * stabil) * dt);
    if (!s.rollIn) s.roll *= Math.exp(-(2 + 4 * stabil) * dt);
    s.pitch = Math.max(-30, Math.min(30, s.pitch)); s.roll = Math.max(-30, Math.min(30, s.roll));
    const tilt = Math.cos(s.pitch * Math.PI / 180) * Math.cos(s.roll * Math.PI / 180);
    const az = (T * tilt - W) / m;
    s.vz += az * dt; s.vz *= Math.exp(-1.5 * dt);
    const target = (s.pitch / 30) * 14;
    s.speed += (target - s.speed) * 2 * dt;
    s.heading -= s.rollIn * 1.1 * dt;
    if (s.alt <= 0 && s.vz < 0) s.vz = 0;
    s.alt += s.vz * dt; if (s.alt < 0) s.alt = 0;
    if (s.alt <= 0 && thr < .05){ s.speed *= .9; }
  } else {
    const grounded = s.alt <= .01;
    s.pitch += 40 * s.pitchIn * dt; s.roll += 90 * s.rollIn * dt;
    if (!s.pitchIn) s.pitch += ((s.vtol ? 3 * Math.max(0, Math.min(1, (s.speed - .5 * c.stall) / (.5 * c.stall))) : 3) - s.pitch) * (1.2 + 3 * stabil) * dt;
    if (!s.rollIn) s.roll *= Math.exp(-(1 + 4 * stabil) * dt);
    const instab = (c.type === 'plane' && c.sel.tail.stab === 0 ? 1 : 0) * (1 - stabil) + (c.type === 'wing' ? .35 * (1 - stabil) : 0) + (c.isHuman ? .15 * (1 - stabil) : 0);
    if (!grounded && instab > 0){ s.drift += (Math.random() - .5) * 200 * instab * dt; s.drift *= .96; s.pitch += s.drift * dt; s.roll += s.drift * .6 * dt; }
    s.pitch = Math.max(-30, Math.min(30, s.pitch)); s.roll = Math.max(-60, Math.min(60, s.roll));
    if (grounded){ s.roll = 0; if (s.pitch < 0) s.pitch = 0; }
    const q = .5 * rho * s.speed * s.speed;
    const clRaw = .35 + .09 * s.pitch;
    let CL = Math.max(0, Math.min(c.clmax, clRaw));
    const stalled = clRaw > c.clmax && s.speed > 3 && !grounded;
    if (stalled) CL = c.clmax * .5;
    if (stalled && !s.stallWarn){ s.stallWarn = 1; flash('⚠️ انهيار الجناح (Stall)! اخفض الأنف وزد الدفع', 1800); }
    if (!stalled) s.stallWarn = 0;
    const L = q * c.S * CL;
    const D = q * c.S * (c.cd + c.k * CL * CL) + (grounded ? .04 * W : 0);
    const gamma = s.vz / Math.max(s.speed, 1);
    s.speed += ((Tm - D - Tl * Math.sin(s.pitch * Math.PI / 180)) / m - g * gamma * .3) * dt; if (s.speed < 0) s.speed = 0;
    if (blend > 0) s.speed *= Math.exp(-.3 * blend * dt);   // سحب أمامي لمراوح الرفع والجسم عند السرعات المنخفضة
    if (c.isHuman && grounded && launchMode !== 'slope' && s.speed > 9) s.speed = 9;   // أقصى سرعة ركض
    const az = (L * Math.cos(s.roll * Math.PI / 180) - W + (c.isHuman ? Tm * Math.sin(s.pitch * Math.PI / 180) + Tl * Math.cos(s.pitch * Math.PI / 180) : 0)) / m;
    if (grounded && az < 0) s.vz = 0; else { s.vz += az * dt; }
    s.vz *= Math.exp(-.8 * dt);
    const impact = s.vz;
    s.alt += s.vz * dt;
    if (s.alt < 0){
      if (impact < (c.isHuman ? -3.5 : -4) || (s.speed > c.stall * 2.2 && impact < -2.5)){ s.crashed = 2.2; flash(c.isHuman ? '💥 سقوط خطير! ← اهبط بنعومة (أقل من 3 م/ث رأسياً) أو افتح المظلة مبكراً' : '💥 تحطمت الطائرة! ← اهبط بنعومة وبسرعة منخفضة', 2200); }
      s.alt = 0; s.vz = 0;
    }
    if (s.alt > .5) s.heading -= g * Math.tan(s.roll * Math.PI / 180) / Math.max(s.speed, 5) * dt;
  }
  s.x += Math.sin(s.heading) * s.speed * dt; s.z += Math.cos(s.heading) * s.speed * dt;
  if (thr > 0){
    if (c.isHuman){
      // القدرة الفعلية من نظرية الزخم (تتناسب مع T^1.5 عند الثبات)
      const Pw = powerElec(Tm, s.speed, c.A) * (c.flap ? 1.08 : 1) + (Tl > 0 ? powerElec(Tl, s.speed, c.vt.A) : 0);
      s.battery = Math.max(0, s.battery - (Pw * dt / 3600) / c.whUse * 100 * BAT_SCALE);
    } else {
      const used = c.amps * thr * dt / 3600 * 1000;
      s.battery = Math.max(0, s.battery - used / c.sel.battery.mah * 100 * BAT_SCALE);
    }
  }
}

/* ======================= فيزياء الرجل ذي المروحة العلوية ======================= */
// تحويم آلي: يحافظ على ارتفاع هدف (＋/－ تغيّر الهدف ±3 م) بحلقة تحكم على السرعة العمودية، وعند الهدف 0 يهبط بنعومة ويوقف الدوار
function hoverHold(dt){
  const c = cfg, s = state;
  if (s.crashed || s.chute || !s.hold || s.engineOut || s.battery <= 0) return;
  const tilt = Math.max(.5, Math.cos(s.pitch * Math.PI / 180) * Math.cos(s.roll * Math.PI / 180));
  const Tmax = c.thrust * GRAV / 1000 * (.8 + .2 * s.battery / 100);
  const thrHover = c.Wn / (Tmax * tilt);
  let vzT = Math.max(-3.5, Math.min(4, (s.holdAlt - s.alt) * .8));
  if (s.holdAlt <= .05 && s.alt < 4) vzT = Math.max(vzT, -(.3 + .3 * s.alt));
  let u = thrHover + (vzT - s.vz) * .18 / Math.max(1, c.twr);
  if (s.holdAlt <= .05 && s.alt < .15) u = Math.min(u, thrHover * .6);
  if (s.holdAlt <= .05 && s.alt < .03 && Math.abs(s.vz) < .3) u = 0;
  setThrottle(Math.max(0, Math.min(1, u)));
}
function stepHover(dt, T, thr, stabil){
  const c = cfg, s = state, g = GRAV, m = c.mass / 1000, W = m * g;
  const prevP = s.poseP;
  s.poseP += Math.sign(s.pose - s.poseP) * Math.min(Math.abs(s.pose - s.poseP), dt * .7);
  const P = s.poseP, grounded = s.alt <= .02;
  if (s.chute){
    s.chuteT += dt;
    const f = Math.min(1, s.chuteT / Math.max(.1, c.chuteOpen));
    s.vz += (-g * (1 - f) + ((s.chuteVT || -5.5) - s.vz) * 3 * f) * dt;
    s.speed *= Math.exp(-.8 * dt); s.pitch *= Math.exp(-2 * dt); s.roll *= Math.exp(-2 * dt);
    const imp = s.vz; s.alt += s.vz * dt;
    if (s.alt <= 0){
      s.alt = 0; s.vz = 0;
      if (imp < -8){ s.crashed = 2.2; flash('💥 فُتحت المظلة متأخراً: الارتفاع غير كافٍ!', 2400); }
      else flash('🪂 هبوط ناجح بالمظلة', 2200);
      s.chute = 0; s.speed = 0;
    }
    s.x += Math.sin(s.heading) * s.speed * dt; s.z += Math.cos(s.heading) * s.speed * dt;
    return;
  }
  const lim = 22 + 13 * P, vmax = 9 + 14 * P;
  s.pitch += 55 * s.pitchIn * dt; s.roll += 55 * s.rollIn * dt;
  const kd = 1.5 + 4 * stabil;
  if (!s.pitchIn) s.pitch *= Math.exp(-kd * dt);
  if (!s.rollIn) s.roll *= Math.exp(-kd * dt);
  if (!grounded && stabil < .3){ s.drift += (Math.random() - .5) * 160 * dt; s.drift *= .96; s.pitch += s.drift * dt; s.roll += s.drift * .7 * dt; }
  s.pitch -= (P - prevP) * 14 * (1 - .8 * stabil);          // انتقال الكتلة أثناء تغيير الوضعية يهزّ الدوار قليلاً
  s.pitch = Math.max(-lim, Math.min(lim, s.pitch)); s.roll = Math.max(-lim, Math.min(lim, s.roll));
  if (grounded){ s.pitch *= Math.exp(-6 * dt); s.roll *= Math.exp(-6 * dt); }
  const tilt = Math.cos(s.pitch * Math.PI / 180) * Math.cos(s.roll * Math.PI / 180);
  const noThrust = T <= 0;
  const az = noThrust ? -g : (T * tilt - W) / m;
  s.vz += az * dt;
  if (noThrust){
    s.vz = Math.max(s.vz, -7.5);                            // دوران حر (Autorotation) يحدّ السقوط لكنه لا يكفي للهبوط الآمن
    if (s.alt > 3 && !s.arWarn){ s.arWarn = 1; flash('⚠️ لا دفع! دوران حر ~7 م/ث: افتح المظلة 🪂', 2400); }
  } else { s.vz *= Math.exp(-dt); s.arWarn = 0; }
  if (grounded && az < 0 && s.vz <= 0) s.vz = 0;
  const target = s.pitch >= 0 ? (s.pitch / lim) * vmax : (s.pitch / lim) * 4;
  s.speed += (target - s.speed) * 1.4 * dt;
  if (grounded && az < 0) s.speed *= Math.exp(-4 * dt);
  if (!grounded) s.heading -= (s.roll / lim) * dt * (.5 + Math.min(1, Math.abs(s.speed) / 4));
  const impact = s.vz;
  s.alt += s.vz * dt;
  if (s.alt < 0){
    const td = Math.max(Math.abs(s.pitch), Math.abs(s.roll));
    if (impact < -3.5 || (impact < -1.2 && td > 28) || (impact < -.8 && Math.abs(s.speed) > 7 + 8 * P)){
      s.crashed = 2.2;
      flash(impact < -3.5 ? '💥 سقوط خطير! اهبط بنعومة (أقل من 3 م/ث) بزر 🛬 أو افتح المظلة مبكراً' : '💥 لمس الأرض مائلاً أو بسرعة أفقية عالية! ثبّت التحويم قبل الهبوط', 2600);
    }
    s.alt = 0; s.vz = 0;
  }
  s.x += Math.sin(s.heading) * s.speed * dt; s.z += Math.cos(s.heading) * s.speed * dt;
  if (T > 0) s.battery = Math.max(0, s.battery - (powerElec(T, 0, c.A) * dt / 3600) / c.whUse * 100 * BAT_SCALE);
}
function thrStep(d){
  if (cfg.isHover && state.hold){ state.holdAlt = Math.max(0, Math.min(150, state.holdAlt + d * 30)); syncHoverUI(); }
  else setThrottle(state.throttle + d);
}
function syncHoverUI(){
  if (!cfg || !cfg.isHover) return;
  $('t-stand').classList.toggle('on', !state.pose); $('t-lie').classList.toggle('on', !!state.pose);
  $('t-hold').classList.toggle('on', !!state.hold);
  $('hold-lbl').textContent = state.hold ? 'هدف ' + Math.round(state.holdAlt) + ' م' : 'تحويم يدوي';
}
function setPose(v){
  if (!cfg.isHover || stage !== 'fly' || state.crashed || state.chute || state.pose === v) return;
  state.pose = v; syncHoverUI();
  flash(v ? (state.alt > 1 ? '🛌 استلقاء: وضع التقدم الأفقي (ميل أكبر وسرعة أعلى)' : '🛌 استلقاء على الأرض: فُرد حامل الهبوط') : '🧍 وقوف: وضع الصعود والهبوط العمودي', 2200);
}
$('t-stand').addEventListener('click', () => setPose(0));
$('t-lie').addEventListener('click', () => setPose(1));
$('t-hold').addEventListener('click', () => {
  if (!cfg.isHover || stage !== 'fly') return;
  state.hold = state.hold ? 0 : 1; if (state.hold) state.holdAlt = Math.max(0, Math.round(state.alt)); syncHoverUI();
  flash(state.hold ? '⚓ تحويم آلي: ＋/－ تغيّر الارتفاع المستهدف ±3 م' : '🎚️ تحكم يدوي: الثروتل بيدك (التحويم عند ~' + Math.round(cfg.hoverThr * 100) + '%)', 2200);
});
$('t-land').addEventListener('click', () => {
  if (!cfg.isHover || stage !== 'fly' || state.crashed) return;
  state.hold = 1; state.holdAlt = 0; syncHoverUI();
  flash('🛬 هبوط آلي... وبعد اللمس اضغط 🛌 للاستلقاء', 2600);
});

function render(dt){
  const s = state, p = stage === 'fly' ? s : IDLE;
  planeGroup.position.set(p.x, p.alt + (cfg.isHover ? 0 : .5), p.z);
  animMounts(dt);
  planeGroup.rotation.y = p.heading;
  planeGroup.rotation.x = cfg.isHover ? 0 : (cfg.isQuad ? p.pitch * Math.PI / 180 : -p.pitch * Math.PI / 180);
  planeGroup.rotation.z = cfg.isHover ? 0 : p.roll * Math.PI / 180;
  if (cfg.isHover){ applyHoverPose(p.poseP || 0, p); if (HV) HV.disc.material.opacity = (stage === 'fly' && s.battery > 0 && !s.engineOut && !s.chute) ? Math.min(.2, s.throttle * .25) : 0; }
  canopy.visible = !!s.chute && stage === 'fly'; canopy.position.set(s.x, s.alt + (cfg.isHover ? 6.4 : 5.2), s.z);
  const spin = (s.battery > 0 && !s.engineOut && !s.chute ? s.throttle : 0) * 60 * dt;
  const spinL = (s.battery > 0 && !s.engineOut && !s.chute ? (s.liftF || 0) : 0) * 60 * dt;
  spinners.forEach(p => { if (p.axis === 'z') p.m.rotation.z += spin; else p.m.rotation.y += (p.lift ? spinL : spin) * p.dir; });
  if (stage === 'fly'){
    const sh = Math.sin(s.heading), ch = Math.cos(s.heading);
    if (cfg.isHover){
      const R = cfg.D / 2, V3 = [[6 + R * 2.2, 2.4 + R * .5, 1.8, 1.8], [4.6 + R, 1.8, 1.0, 1.4], [-(4.5 + R * 1.4), 2.0, 1.2, 1.4]][camView];
      const target = new THREE.Vector3(s.x - sh * V3[0], s.alt + V3[1], s.z - ch * V3[0]);
      camera.position.lerp(target, .12);
      camera.lookAt(s.x - ch * V3[2], s.alt + V3[3], s.z + sh * V3[2]);
    } else if (cfg.isHuman){
      // كاميرا الإنسان: بعيدة لترى الجناح كاملاً، أو قريبة للجسم، أو أمامية؛ ويُزاح الطيار لليسار بعيداً عن لوح المعلومات
      const bb = cfg.b, V3 = [[7 + bb * 1.3, 2.5 + bb * .4, 2.4, 2.2], [4.5, 1.6, 1.2, 1.0], [-(5 + bb * .8), 2.2, 1.6, 1.0]][camView];
      const target = new THREE.Vector3(s.x - sh * V3[0], s.alt + V3[1], s.z - ch * V3[0]);
      camera.position.lerp(target, .12);
      camera.lookAt(s.x - ch * V3[2], s.alt + V3[3], s.z + sh * V3[2]);
    } else {
      const target = new THREE.Vector3(s.x - sh * 11, s.alt + 4.5, s.z - ch * 11);
      camera.position.lerp(target, .12);
      camera.lookAt(s.x, s.alt + 1, s.z);
    }
  } else orbitCam();
  renderer.render(scene, camera);
  $('hud-speed').textContent = Math.round(s.speed * 3.6);
  $('hud-alt').textContent = Math.round(s.alt);
  $('hud-dist').textContent = Math.round(Math.hypot(s.x, s.z));
  $('hud-bat').textContent = Math.round(s.battery);
  $('hud-bat').className = s.battery < 20 ? 'warn' : 'val';
  if (cfg.isHover){
    $('hud-pose').textContent = (p.poseP || 0) > .5 ? 'استلقاء' : 'وقوف';
    $('hud-hold').textContent = s.hold ? Math.round(s.holdAlt) + ' م' : 'يدوي';
  }
}

/* ======================= الإحصاءات والفحوصات ======================= */
function renderStats(){
  const c = cfg;
  const hu = !!c.isHuman;
  $('hud-weight').textContent = hu ? (c.mass / 1000).toFixed(0) : Math.round(c.mass); $('u-w').textContent = hu ? 'kg' : 'g';
  $('hud-thrust').textContent = hu ? (c.thrust / 1000).toFixed(0) : Math.round(c.thrust); $('u-t').textContent = hu ? 'kgf' : 'g';
  const t = $('hud-twr'); t.textContent = c.twr.toFixed(2);
  t.className = c.twr < (c.isQuad ? 1.2 : .35) ? 'warn' : (c.twr > 2 ? 'good' : 'val');
  $('row-wl').style.display = (c.isQuad || c.isHover) ? 'none' : 'inline';
  $('row-hv').style.display = c.isHover ? 'inline' : 'none';
  $('t-launch').style.display = c.isHover ? 'none' : '';
  if (c.isHover){ $('hud-rd').textContent = c.D.toFixed(1); $('hud-hp').textContent = (c.Ph / 1000).toFixed(1); $('hud-ht').textContent = Math.round(c.hoverThr * 100); }
  $('row-h').style.display = hu ? 'inline' : 'none';
  if (hu){
    $('hud-span').textContent = c.b.toFixed(1); $('hud-ld').textContent = c.ld.toFixed(1);
    $('hud-pw').textContent = c.kw.toFixed(0); $('hud-roc').textContent = c.roc.toFixed(1);
    $('row-v').style.display = c.vt ? 'inline' : 'none';
    if (c.vt){ $('hud-vt').textContent = (c.vt.Tn / GRAV).toFixed(0); $('hud-hv').textContent = c.hoverMin.toFixed(1); }
  }
  $('t-vtol').style.display = (hu && c.vt) ? '' : 'none';
  $('hud-wl').textContent = c.wl.toFixed(0); $('hud-stall').textContent = Math.round(c.stall * 3.6);
  $('hud-time').textContent = c.timeMin.toFixed(1);
  $('hud-range').textContent = (c.rcKm >= 999 && !hu) ? c.range.toFixed(1) + '+' : c.range.toFixed(1);
  $('hud-cost').textContent = Math.round(c.cost);
  const box = $('checks'); box.innerHTML = '';
  c.warnings.forEach(w => {
    const d = document.createElement('div');
    d.className = w.k === 'bad' ? 'warn' : (w.k === 'ok' ? 'good' : '');
    d.style.color = w.k === 'meh' ? '#ffcc66' : '';
    d.textContent = (w.k === 'bad' ? '⛔ ' : w.k === 'ok' ? '✅ ' : '⚠️ ') + w.t;
    box.appendChild(d);
  });
}

function updatePlane(changed){
  syncMode();
  const q = PARTS.frame[$('sel-frame').value].type;
  $('sel-wing').disabled = q === 'quad'; $('sel-servo').disabled = q === 'quad';
  $('sel-tail').disabled = q !== 'plane';
  cfg = compute();
  if (cfg.isHuman) setLaunch((cfg.vt || cfg.stall <= 9) ? 'ground' : 'slope');
  buildModel(cfg); built = false; fitCam(); setStage('select'); resetState(); renderStats();
  if (changed) showInfo(changed);
}

/* ======================= قائمة القطع ======================= */
function showBom(){
  const c = cfg; let h = '<table><tr><th>القطعة</th><th>العدد</th><th>الوزن</th><th>السعر</th></tr>';
  c.bom.forEach(b => { h += '<tr><td>' + b.cat + '<br><small style="color:#889">' + b.n + '</small></td><td>' + b.qty + '</td><td>' + wlab(b.w) + '</td><td>$' + b.c + '</td></tr>'; });
  h += '<tr><th>الإجمالي</th><th></th><th>' + wlab(Math.round(c.mass)) + '</th><th>$' + Math.round(c.cost) + '</th></tr></table>';
  h += '<p style="font-size:.75rem;color:#889">الأسعار تقريبية وتختلف حسب المتجر والبلد. أضف أدوات التصنيع وشاحن LiPo إن لم تكن تملكهما.</p>';
  $('bom-body').innerHTML = h; $('bom-modal').style.display = 'flex';
}

/* ======================= دليل التصنيع (محلي) ======================= */
function humanGuide(c){
  const S = c.sel, f1 = x => x.toFixed(1), f0 = x => x.toFixed(0);
  const explain = 'طيار بوزن ' + c.bodyKg + ' كغ يطير مستلقياً بجناح قابل للطي داخل حقيبة الظهر، ومحرك ومروحة خلفية وبطارية داخل الحقيبة. الوزن الكلي ' + f0(c.M) + ' كغ، باع الجناح ' + f1(c.b) + ' م ومساحته ' + f1(c.S) + ' م²، وسرعة الانهيار ' + f0(c.stall * 3.6) + ' كم/س، وزمن الطيران المقدّر ~' + f1(c.timeMin) + ' دقيقة. هذا نموذج تعليمي للمحاكاة: الطيران الحقيقي بمثل هذه المعدات يتطلب مدرباً وتراخيص وسنوات تدريب.';
  const math = [
    'الوزن الكلي: M = جسم ' + c.bodyKg + ' + معدات ' + f1(c.gearKg) + ' = ' + f1(c.M) + ' كغ، ومنه الوزن W = M·g = ' + f0(c.Wn) + ' نيوتن.',
    'مساحة الجناح من سرعة الانهيار: S = 2W / (ρ·V²·CLmax) = 2×' + f0(c.Wn) + ' / (1.225×' + AUTO_STALL + '²×' + c.clmax + ') ≈ ' + f1(c.rec.S) + ' م²، والباع b = √(AR·S) = √(' + AUTO_AR + '×' + f1(c.rec.S) + ') ≈ ' + f1(c.rec.b) + ' م.',
    'جناحك الحالي: S = ' + f1(c.S) + ' م²، b = ' + f1(c.b) + ' م، AR = b²/S = ' + f1(c.AR) + '، تحميل الجناح = M/S = ' + f1(c.M / c.S) + ' كغ/م².',
    'سرعة الانهيار: Vs = √(2W / (ρ·S·CLmax)) = ' + f1(c.stall) + ' م/ث (' + f0(c.stall * 3.6) + ' كم/س). سرعة الطيران المريحة = 1.3×Vs = ' + f1(c.vc) + ' م/ث.',
    'السحب: D = ½ρV²·S·(CD0 + k·CL²) مع k = 1/(π·e·AR) = ' + c.k.toFixed(3) + ' و CD0·S = CdA = ' + c.CdA.toFixed(2) + ' م² (جسم + حقيبة + جناح). عند ' + f1(c.vc) + ' م/ث: CL = ' + c.CLc.toFixed(2) + ' والسحب D ≈ ' + f0(c.Dc) + ' نيوتن.',
    'أفضل نسبة انزلاق: L/D = 1/(2√(CD0·k)) = ' + f1(c.ld) + '. عند توقف المحرك من ارتفاع 100 م تنزلق ≈ ' + f0(c.ld * 100) + ' م أفقياً.',
    'الدفع الأقصى (نظرية الزخم): T = (η·P·√(2ρA))^(2/3) = ' + f0(c.Tn) + ' نيوتن (' + f0(c.Tn / GRAV) + ' كغ دفع) لقدرة ' + f0(c.kw) + ' kW ومروحة قطرها ' + c.D + ' م (A = ' + c.A.toFixed(2) + ' م²). نسبة الدفع/الوزن = ' + c.twr.toFixed(2) + '.',
    'قدرة الطيران الأفقي: P = D·V/(ηp·ηm) = ' + f0(c.Dc) + '×' + f1(c.vc) + '/0.63 ≈ ' + f1(c.Pc / 1000) + ' kW.',
    'الطاقة: E = ' + S.battery.s + 'S × 3.7 فولت × ' + (S.battery.mah / 1000) + ' أمبير·ساعة = ' + f0(c.whNom) + ' واط·ساعة (المستخدم 80% = ' + f0(c.whUse) + '). زمن الطيران = E/P ≈ ' + f1(c.timeMin) + ' دقيقة، والمدى ≈ ' + f1(c.range) + ' كم.',
    'معدل الصعود = (T − D)·V / W = (' + f0(c.Tn) + ' − ' + f0(c.Dc) + ')×' + f1(c.vc) + ' / ' + f0(c.Wn) + ' ≈ ' + f1(c.roc) + ' م/ث. التيار الأقصى = P/V = ' + f0(c.amps) + ' أمبير.'
  ];
  if (c.vt){
    math.push('الرفع العمودي: ' + c.vt.n + ' مراوح بقطر ' + c.vt.D + ' م (مساحة القرص الكلية ' + c.vt.A.toFixed(2) + ' م²). الدفع الأقصى T = (η·P·√(2ρA))^(2/3) = ' + f0(c.vt.Tn) + ' نيوتن (' + f0(c.vt.Tn / GRAV) + ' كغ) مقابل وزنك ' + f0(c.Wn) + ' نيوتن: نسبة ' + c.twrV.toFixed(2) + ' (يلزم > 1.15 لصعود مريح).');
    math.push('قدرة التحويم: P = W^1.5 / (η·√(2ρA)) = ' + f1(c.Ph / 1000) + ' kW، والتيار عند الذروة ' + f0(c.Ik) + ' أمبير، وزمن التحويم ≈ ' + f1(c.hoverMin) + ' دقيقة من البطارية الكاملة (80% مستخدمة). لذلك الرفع العمودي للإقلاع والهبوط فقط، ثم تنتقل للطيران بالجناح الذي يستهلك ~' + f1(c.Pc / 1000) + ' kW.');
    math.push('الانتقال: تتلاشى مراوح الرفع تدريجياً من 0.5 إلى 1.1 من سرعة الانهيار (' + f1(c.stall * .5) + ' → ' + f1(c.stall * 1.1) + ' م/ث) بينما يرتفع رفع الجناح L = ½ρV²·S·CL، وتتسلم المروحة الخلفية الدفع الأفقي.');
  }
  const table = [];
  const gearNoWing = c.gearKg - c.wingKg;
  [50, 60, 70, 80, 90, 100, 120].forEach(bk => {
    let wk = 6, r = null, M = 0;
    for (let i = 0; i < 8; i++){ M = bk + gearNoWing + wk; r = recWing(M, 1.3); wk = wingMassKg(r.S); }
    table.push(bk + ' كغ ← كتلة كلية ' + f0(M) + ' كغ ← باع ' + f1(r.b) + ' م ومساحة ' + f1(r.S) + ' م² (سرعة انهيار ' + AUTO_STALL + ' م/ث)');
  });
  const steps = [
    'التحضير: اطبع مخطط الحقيبة والجناح بالمقاس الحقيقي، وزّن كل قطعة وقارنها بالقائمة. اختبر المحرك والـ ESC والبطارية على طاولة اختبار مثبّتة بدون مروحة.',
    'الحقيبة والحزام: هيكل كربون/ألمنيوم خفيف بمبطّن ظهر وحزام صدر وخصر وساقين (Harness) مصمم لتحمل أحمال أكبر من 6 أضعاف وزنك. ضع الأثقال قرب مركز الثقل.',
    'الجناح (' + f1(c.b) + ' م): هيكل عارضة كربون مزدوجة مع أضلاع فوم وغلاف خفيف، ينقسم لنصفين يُطويان داخل الحقيبة (طول مطوي ~' + c.fold.toFixed(1) + ' م). اضبط زاوية سقوط ~3° وارتفاع نهايات الجناحين (Dihedral) ~3° للثبات، ثم قفل مركزي مزدوج.',
    (S.wing.flap ? 'ميكانيزم الرفرفة: ثبّت مفصلاً عند كل كتف وذراع رفرفة (كرنك) متصلاً بعلبة تروس بنسبة ~1:25 يحركها المحرك أو محرك مساعد، بتردد 1-3 هرتز وسعة ±20°. افحص التوازن الديناميكي واهتزاز الحقيبة قبل أي طيران، وأضف حداً ميكانيكياً لمنع تجاوز زاوية الرفرفة.' : 'قفل الجناح: استخدم قفلاً مركزياً مزدوجاً بمقبض طوارئ لفكّ الجناح بسرعة عند الحاجة.'),
    'الجنيحات: ركّب ' + 2 + ' سيرفو عالي العزم (' + S.servo.n + ') على الحافة الخلفية للتحكم بالميلان والارتفاع (Flaperons).',
    'المحرك والمروحة: ثبّت المحرك على عمود كربون خلف القدمين بحيث يكون محور الدفع قريباً من مركز الثقل. بين المروحة والقدمين مسافة آمنة (>0.3 م) ومروحة محاطة بحلقة حماية إن أمكن.',
    'الكهرباء: وصّل البطارية (' + S.battery.n + ') بالـ ESC عبر فيوز رئيسي وموصل QS8/XT90 ومفتاح قطع طوارئ بحبل يُسحب بالقبضة. ثبّت البطارية في جيب معزول حرارياً بعيداً عن ظهرك.',
    'متحكم الطيران: ثبّته قرب مركز الثقل والسهم نحو الأمام، عاير الجيروسكوب، وفعّل وضع الثبات (Angle) وعتبة أمان للقدرة المنخفضة.',
    'المظلة الاحتياطية: اطوِ المظلة في جيبها العلوي مع مقبض سهل المنال. اختبر آلية الفتح على الأرض مراراً قبل أي طيران.',
    'مركز الثقل: اضبط توزيع الأحمال بحيث تكون الحقيبة متوازنة عند التعليق من الحزام (انزلاق البطارية أماماً/خلفاً).',
    'الاختبارات: أرضية بدون مروحة، ثم اختبار دفع مربوط بحبل مع قياس التيار، ثم انزلاق بدون محرك من تل منخفض مع مدرب، ثم القدرة تدريجياً.'
  ];
  if (c.vt) steps.splice(6, 0, 'مجموعة الرفع العمودي (' + c.vt.name + '): ركّب أربعة أذرع كربون قابلة للطي على جانبي الحقيبة، في كل ذراع محرك ومروحة أفقية (اثنان CW واثنان CCW بالتبادل القطري). اجعل الأذرع متماثلة تماماً حول مركز الثقل واختبر كل محرك واتجاهه بدون مراوح، ثم وصّل الـ ESC الأربعة بلوحة توزيع قدرة بأسلاك سميكة وبمتحكم الطيران لمعايرة وضع التحويم (Angle/Alt-hold).');
  const tools = ['مكواة لحام قوية ولاحم بالقصدير للأسلاك السميكة', 'كمّاشة ضغط موصلات وقاطع أسلاك ثقيل', 'ميزان رقمي ومقياس دفع (Thrust stand)', 'ملتيميتر وأمبيرمتر بكماشة (Clamp meter)', 'مفاتيح سداسية ولوكتايت', 'ماكينة خياطة صناعية لتصنيع الحزام والجيوب', 'شاحن بطاريات بالتوازن + حقيبة LiPo مقاومة للنار', 'طفاية حريق مناسبة للبطاريات بجوار منطقة الشحن'];
  const safety = [
    'هذا تصميم تعليمي ومحاكاة. لا تبنِ ولا تطر بمعدات حقيقية دون مدرب مرخّص وتدريب كافٍ وتصاريح الطيران المحلية.',
    'المظلة الاحتياطية إلزامية: ارتفاع الفتح الآمن ' + (S.chute.minAlt || 100) + ' م على الأقل. تدرّب على فتحها قبل الطيران.',
    'مفتاح قطع الطوارئ بمتناول اليد دائماً، وحماية للمروحة حتى لا تقترب منها الأطراف أو الأحزمة.',
    'بطاريات ' + S.battery.chem + ' عالية السعة خطرة: اشحنها داخل كيس/صندوق مقاوم للنار ولا تتركها دون مراقبة، ولا تنزل عن ' + (S.battery.vmin || 3.5).toFixed(1) + ' فولت لكل خلية (' + (S.battery.s * (S.battery.vmin || 3.5)).toFixed(0) + ' فولت للحزمة).',
    'ارتدِ خوذة ودرعاً للظهر وملابس واقية، وتدرّب فوق أرض عشبية أو ماء بوجود فريق إنقاذ.'
  ];
  const tests = [
    'وزن المعدات النهائي يطابق القائمة (±5%) والحقيبة متزنة عند التعليق.',
    'اتجاه دوران المروحة صحيح والدفع باتجاه الأمام، واختبار مفتاح القطع.',
    'اختبار الدفع المربوط: الدفع ≥ ' + f0(c.Tn / GRAV * .9) + ' كغ والتيار ≤ ' + f0(c.amps) + ' أمبير.',
    'اختبار انفتاح المظلة وآلية فك الجناح بسهولة عند الطوارئ.',
    'أول طيران بالمحاكاة: ركض أو منحدر، ثم ثروتل 60-70% وارفع الأنف تدريجياً، وتدرب على تعطل المحرك وفتح المظلة.'
  ];
  if (c.vt) tests.push('اختبار التحويم المربوط بحبال على ارتفاع أقل من متر مع فريق مساعد: أبقِ الثروتل عند ~' + f0(100 / c.twrV) + '% للتحويم، وتحقق من عدم ميل الجسم أو اهتزاز الأذرع، ثم افصل الاتصال تدريجياً.');
  return {explain, steps, tools, safety, tests, math, table};
}
function hoverGuide(c){
  const S = c.sel, f1 = x => x.toFixed(1), f0 = x => x.toFixed(0);
  const explain = 'رجل بوزن ' + c.bodyKg + ' كغ يقف أسفل دوار واحد (' + c.D + ' م) على عمود مفصلي مثبّت بحقيبة الظهر. الدوار يرفعه عمودياً ويحوم به، ويميل عبر سواشبليت للتحكم بالاتجاه، وعند الضغط على «استلقاء» يدور الجسم حول المفصل حتى يصبح أفقياً تحت الدوار الذي يبقى أفقياً فوقه. الوزن الكلي ' + f0(c.M) + ' كغ والدفع الأقصى ' + f0(c.Tn / GRAV) + ' كغ وزمن التحويم ~' + f1(c.timeMin) + ' د.';
  const math = [
    'الوزن الكلي: M = جسم ' + c.bodyKg + ' + معدات ' + f1(c.gearKg) + ' = ' + f1(c.M) + ' كغ، ومنه W = M·g = ' + f0(c.Wn) + ' نيوتن.',
    'مساحة قرص الدوار: A = π·D²/4 = π×' + c.D + '²/4 = ' + c.A.toFixed(2) + ' م². حمل القرص = W/A = ' + f0(c.dl) + ' نيوتن/م².',
    'سرعة الهواء الهابط عند التحويم (نظرية الزخم): vi = √(W / (2ρA)) = ' + f1(c.vi) + ' م/ث، وهي سبب العصف تحتك وضرورة الابتعاد عن الأشخاص.',
    'قدرة التحويم: P = W^1.5 / (η·√(2ρA)) = ' + f1(c.Ph / 1000) + ' kW (η = ' + ETA_S + '). كلما كبر القطر انخفضت القدرة اللازمة: P ∝ 1/D.',
    'الدفع الأقصى: T = (η·P·√(2ρA))^(2/3) = ' + f0(c.Tn) + ' نيوتن (' + f0(c.Tn / GRAV) + ' كغ دفع) لقدرة ' + f0(c.kw) + ' kW. نسبة الدفع/الوزن = ' + c.twr.toFixed(2) + '.',
    'الثروتل عند التحويم ≈ W/Tmax = ' + f0(c.hoverThr * 100) + '%. معدل الصعود التقريبي = (Pmax − Pتحويم)·ηp·ηm / W = ' + f1(c.roc) + ' م/ث.',
    'الطاقة: E = ' + S.battery.s + 'S × 3.7 × ' + (S.battery.mah / 1000) + ' Ah = ' + f0(c.whNom) + ' Wh (المستخدم 80% = ' + f0(c.whUse) + '). زمن التحويم = E/P ≈ ' + f1(c.timeMin) + ' دقيقة. التيار الأقصى = P/V ≈ ' + f0(c.Imax) + ' أمبير.',
    'التقدم للأمام: بميل الدوار زاوية θ تصبح تسارع أفقي a ≈ g·tanθ، والدفع المطلوب T = W/cosθ، فيزيد الاستهلاك مع الميل. مقاومة جسم واقف CdA ≈ 0.9 م² مقابل ≈ 0.25 م² مستلقياً، لذلك يصل في المحاكاة إلى ~9 م/ث واقفاً و~23 م/ث مستلقياً.'
  ];
  const steps = [
    'الحزام: حزام صدر وخصر وساقين (Harness) من نوع المظلات بحمل أكبر من 6 أضعاف وزنك، متصل بصفيحة ظهر صلبة.',
    'المفصل: محور أفقي بقطر ≥ 16 مم عند أعلى الحقيبة بين الكتفين، يسمح بدوران الجسم 90° للأمام مع بقاء العمود عمودياً، مع قفل ميكانيكي في وضعي الوقوف والاستلقاء ومحرك خطي أو يدوي لتغيير الوضعية على الأرض.',
    'العمود: أنبوب كربون تلسكوبي بطول ' + f1(1.05 * Math.cbrt(c.bodyKg / 75)) + ' م فوق المفصل، بحيث يبقى الدوار أعلى من رأسك بما لا يقل عن 0.5 م حتى مع الميل.',
    'الدوار والمحرك: ثبّت المحرك (' + S.motor.n + ') على رأس العمود بمحور رأسي مباشر، وركّب دواراً بقطر ' + c.D + ' م (' + S.prop.n + ') بثلاث شفرات متوازنة ديناميكياً. وازن الشفرات على ميزان قبل التركيب.',
    'السواشبليت: ركّب ثلاثة سيرفو عالية العزم (' + S.servo.n + ') بزاوية 120° حول العمود لتحريك قرص الميل (جماعي + دوري).',
    'الكهرباء: وصّل البطارية (' + S.battery.n + ') داخل الحقيبة بالـ ESC عبر فيوز رئيسي وموصل QS8/XT90 ومفتاح قطع طوارئ بحبل بمتناول اليد.',
    'متحكم الطيران: ثبّته عند قاعدة العمود والسهم نحو الأمام، عاير الجيروسكوب والمسرّع، فعّل وضع الثبات وحفظ الارتفاع.',
    'المظلة: اطوِ المظلة في أعلى الحقيبة بعيداً عن مسار الدوار مع مقبض سهل المنال. المظلة إلزامية لأن تعطل الدوار لا يوفر هبوطاً آمناً.',
    'حامل الهبوط: مزلقان كربونيان يُفردان عند الاستلقاء ليحملا الجسم على بعد ~25 سم من الأرض.',
    'الاختبارات: أرضية بدون دوار، ثم دفع مربوط بحبال وقياس التيار، ثم تحويم مربوط على ارتفاع أقل من متر بفريق مساعد، وبعدها فقط ارتفاعات أعلى.'
  ];
  const tools = ['مكواة لحام قوية ولاحم للأسلاك السميكة', 'ميزان رقمي ومقياس دفع (Thrust stand)', 'ملتيميتر وأمبيرمتر بكماشة', 'مفاتيح سداس وعزم (Torque) وغراء قفل الأسنان', 'ميزان موازنة للشفرات'];
  const safety = [
    'هذا تصميم تعليمي ومحاكاة. لا تبنِ ولا تطر بمعدات حقيقية دون مدرب مرخّص وتدريب كافٍ وتصاريح الطيران المحلية.',
    'الدوار فوق رأسك قاتل عند الاصطدام: لا تقترب من أشياء أو أشخاص داخل دائرة بقطر ' + (c.D + 2).toFixed(1) + ' م، وركّب حلقة حماية للأطراف إن أمكن.',
    'المظلة الاحتياطية إلزامية: ارتفاع الفتح الآمن ' + (S.chute.minAlt || 100) + ' م على الأقل، وتدرب على فتحها قبل الطيران.',
    'بطاريات ' + S.battery.chem + ' عالية السعة خطرة: اشحنها داخل كيس/صندوق مقاوم للنار ولا تتركها دون مراقبة.',
    'ارتدِ خوذة ودرعاً للظهر وملابس واقية، وتدرّب فوق أرض عشبية بوجود فريق إنقاذ.'
  ];
  const tests = [
    'وزن المعدات النهائي يطابق القائمة (±5%) والجسم متزن عند التعليق من المفصل.',
    'اتجاه دوران الدوار صحيح وكل سيرفو يتحرك في الاتجاه الصحيح، واختبار مفتاح القطع.',
    'اختبار الدفع المربوط: الدفع ≥ ' + f0(c.Tn / GRAV * .9) + ' كغ والتيار ≤ ' + f0(c.Imax) + ' أمبير.',
    'اختبار قفل المفصل في وضعي الوقوف والاستلقاء وانفتاح حامل الهبوط، وانفتاح المظلة.',
    'أول طيران بالمحاكاة: اضغط ＋ للإقلاع العمودي، ثبّت التحويم، ثم 🛬 للهبوط و🛌 للاستلقاء، وتدرّب على تعطل المحرك وفتح المظلة.'
  ];
  return {explain, steps, tools, safety, tests, math, table:null};
}
function localGuide(c){
  if (c.isHover) return hoverGuide(c);
  if (c.isHuman) return humanGuide(c);
  const t = c.type, S = c.sel, quad = c.isQuad;
  const cells = c.sel.battery.s, vmin = c.sel.battery.vmin || 3.5, chem = c.sel.battery.chem;
  const explain = quad
    ? 'كوادكوبتر بأربع محركات: ترتفع بقوة الدفع فقط (TWR = ' + c.twr.toFixed(2) + ') ويتولى متحكم الطيران الثبات. الوزن ' + Math.round(c.mass) + 'g وزمن الطيران المقدر ~' + c.timeMin.toFixed(0) + ' دقيقة.'
    : (t === 'wing' ? 'جناح طائر بلا ذيل: التحكم بسيرفوهين (Elevons). ' : 'طائرة بجناح وذيل: ') + 'الوزن ' + Math.round(c.mass) + 'g، سرعة الانهيار ~' + Math.round(c.stall * 3.6) + ' km/h، وزمن الطيران ~' + c.timeMin.toFixed(0) + ' دقيقة.';
  const tools = ['مكواة لحام + قصدير + فلكس', 'مسدس غراء حراري وغراء سيانو (CA) ومنشط', 'سكين هوايات (X-Acto) وقاعدة قص', 'مفكات سداسية وفيليبس', 'ملتيميتر لفحص التوصيلات', 'ميزان رقمي دقيق (0.1g)', 'شاحن LiPo متوازن + كيس أمان للبطاريات', 'أنبوب انكماش حراري وأربطة كيبل', 'شريط لاصق قوي (تيسا/فيلامنت) للمفصلات'];
  const steps = [];
  steps.push('التحضير: اطبع/ارسم المخطط بالمقاس الحقيقي، ووزّن كل قطعة وسجّل الأوزان وقارنها بالقائمة. اختبر المحرك والـ ESC والمستقبل على الطاولة قبل أي تركيب.');
  if (quad){
    steps.push('الإطار: اربط الأذرع الأربعة بالصفيحة المركزية بمسامير مع Loctite أزرق. تأكد أن المسافة بين المحركات متساوية والإطار مستوٍ بلا التواء.');
    steps.push('المحركات: ثبّت 4 محركات على أطراف الأذرع بمسامير قصيرة (لا تلمس اللفائف الداخلية). حدد اتجاه الدوران: اثنان CW واثنان CCW بالتبادل القطري.');
    steps.push('اللحام: لحّم أسلاك كل محرك بالـ ESC (3 أسلاك، ويمكن تبديل أي سلكين لعكس الاتجاه). لحّم مدخل البطارية XT60 بلوحة التوزيع. غلّف كل وصلة بأنبوب انكماش.');
    steps.push('متحكم الطيران: ثبّته في مركز الإطار على وسائد اهتزاز (foam) والسهم نحو الأمام. وصّل إشارات الـ ESC الأربعة بالترتيب الصحيح حسب مخطط البرنامج (Betaflight/ArduPilot).');
  } else {
    steps.push(t === 'wing'
      ? 'الهيكل والجناح: قص الجناح من الفوم (EPP أو EPS) بالمقطع المطلوب وقوّه بعارضة كربون طولية بقطر 6مم داخل الجناح، ثم الصق الهيكل المركزي. الجناح الطائر يحتاج انحناء/تواء خفيف (washout) عند الأطراف للثبات.'
      : 'الهيكل: قص الأجزاء من الفوم أو البلسا ثم اغراء أجزاء الهيكل. اترك مكاناً للبطارية في المقدمة لضبط التوازن، وغطّ الحواف بشريط لتقوية الصدمات.');
    steps.push('الجناح: ثبّته بزاوية سقوط (incidence) موجبة ~2° وزاوية ميل للأعلى (dihedral) ~2-3° لثبات الميلان. للجناح الكبير ركّب عارضة كربون (spar) طولية وأعد التحقق من التماثل بين الجهتين.');
    if (t === 'plane') steps.push('الذيل: ثبّت المثبت الأفقي (Stabilizer) مستوياً وعمودياً على الزعنفة. اربط المصعد والدفة بمفصلات شريط لاصق على الجهة العليا والسفلى ثم تحقق من الحركة الحرة بلا احتكاك.');
    steps.push('المحرك: ثبّت الحامل (motor mount) على مقدمة الهيكل مع زاوية دفع لأسفل ~2° ولليمين ~2° لمقاومة عزم الدوران. استخدم Loctite وراقب أن لا تلمس البراغي لفائف المحرك.');
    steps.push('الـ ESC والبطارية: لحّم موصلات bullet 3.5mm بين المحرك والـ ESC، وXT60 بين الـ ESC والبطارية. ثبّت الـ ESC في مجرى هواء للتبريد. صل سلك BEC/الإشارة بقناة الثروتل في المستقبل.');
    steps.push('السيرفو: ركّب ' + c.nServo + ' سيرفو ووصّل كل منها بسطح التحكم بقضيب (pushrod) مع clevis. اجعل الذراع عند الحياد 90° والسطح مستوياً، ثم اضبط التقييد (end points) وعكس الاتجاه في جهاز التحكم.');
  }
  if (S.fc.stabil > 0) steps.push('متحكم الطيران (' + S.fc.n + '): ثبّته بعيداً عن المحرك والـ ESC (مصدر ضجيج)، السهم نحو الأمام. أجرِ معايرة الجيروسكوب على سطح مستوٍ، واضبط أوضاع الطيران (Stabilize/Angle)' + (S.fc.gps ? '، وفعّل RTH بعد انتظار تثبيت أقمار GPS 8+.' : '.'));
  steps.push('المستقبل والتحكم: اربط (Bind) المستقبل بالجهاز، واضبط الـ Failsafe بحيث يقطع الثروتل أو يعيد للمنزل عند فقدان الإشارة. ثبّت الهوائيات بعيداً عن الكربون والمعادن وبزاوية 90° بينهما.' + (S.cam.w ? ' ثبّت الكاميرا في المقدمة وتأكد أنها لا تغيّر التوازن.' : ''));
  if (!quad) steps.push('مركز الثقل (CG): اضبط البطارية أمامية/خلفية حتى تتوازن الطائرة بإصبعين على ~25-33% من وتر الجناح (قياس من الحافة الأمامية). الطائرة المائلة للأنف قليلاً أسلم من الذيلية الثقل.');
  steps.push('المراوح: وازن المروحة (Prop balancer) وركّبها في الآخر فقط، بعد اختبار الدوران. تأكد أن الجهة المنحنية متجهة للأمام ومحكمة الشد.');
  steps.push('الاختبارات الأرضية (انظر القائمة بالأسفل) ثم أول طيران في طقس هادئ.');
  const safety = [
    'لا توصّل البطارية والمروحة مركّبة أثناء التجارب على الطاولة.',
    'بطاريات ' + chem + ': اشحنها داخل كيس أمان، لا تتركها تُشحن دون مراقبة، ولا تفرغها أقل من ' + vmin.toFixed(1) + 'V لكل خلية (' + cells + 'S: لا تنزل عن ~' + (cells * vmin).toFixed(1) + 'V).',
    'ارتدِ نظارات واقية عند اللحام واختبار المحرك، وابعد الأيدي عن مستوى المروحة.',
    'تحقق من قوانين الطيران المحلية ومتطلبات التسجيل، وطِر بعيداً عن المطارات والتجمعات والمباني.'
  ];
  const tests = [
    'وزن الطائرة النهائي يطابق الحساب (±5%) ومركز الثقل في موضعه.',
    'اتجاه كل سطح تحكم صحيح (ميل العصا يميناً = الجناح الأيمن لأسفل).',
    'المحرك يدور بالاتجاه الصحيح وبلا اهتزاز.',
    'اختبار المدى: سر 30 خطوة والهوائي منخفض والإشارة ثابتة.',
    'اختبار الـ Failsafe: أطفئ جهاز التحكم وتأكد من استجابة الطائرة كما تم ضبطها.',
    'أول طيران: ' + (quad ? 'تحويم على ارتفاع 1م لدقيقة، ثم زد تدريجياً.' : 'إقلاع بالتوجه عكس الريح، ثروتل 70%، صعود تدريجي، واضبط الـ trim ثم اهبط بعد 2-3 دقائق.')
  ];
  return {explain, steps, tools, safety, tests};
}

function listHtml(tag, arr){ return '<' + tag + '>' + arr.map(x => '<li></li>').join('') + '</' + tag + '>'; }
function fillList(tag, arr){
  const el = document.createElement(tag);
  arr.forEach(x => { const li = document.createElement('li'); li.textContent = x; el.appendChild(li); });
  return el;
}
function showGuide(ai){
  const local = localGuide(cfg), body = $('guide-body'); body.innerHTML = '';
  const add = (title, node) => { const h = document.createElement('h3'); h.textContent = title; body.appendChild(h); body.appendChild(node); };
  const p = document.createElement('p'); p.textContent = (ai && ai.explanation) ? ai.explanation : local.explain; body.appendChild(p);
  if (ai && ai.explanation){ const p2 = document.createElement('p'); p2.textContent = local.explain; body.appendChild(p2); }
  add('🔧 خطوات التصنيع', fillList('ol', (ai && Array.isArray(ai.steps) && ai.steps.length) ? ai.steps.map(String) : local.steps));
  if (local.math) add('📐 الحسابات الرياضية', fillList('ul', local.math));
  if (local.table) add('📏 باع الجناح الموصى به حسب الوزن', fillList('ul', local.table));
  if (ai && Array.isArray(ai.tips) && ai.tips.length) add('💡 نصائح المهندس', fillList('ul', ai.tips.map(String)));
  add('🧰 الأدوات المطلوبة', fillList('ul', local.tools));
  add('🦺 السلامة', fillList('ul', local.safety));
  add('✅ قائمة الفحص قبل الطيران', fillList('ul', local.tests));
  $('guide-modal').style.display = 'flex';
}

/* ======================= شريط الأدوات ======================= */
$('t-guide').addEventListener('click', () => showGuide(null));
$('t-bom').addEventListener('click', showBom);
$('t-reset').addEventListener('click', resetState);
$('t-launch').addEventListener('click', () => {
  setLaunch(launchMode === 'slope' ? 'ground' : 'slope'); resetState();
  flash(launchMode === 'slope' ? '⛰️ إقلاع من منحدر ارتفاعه 25 م' : '🏃 إقلاع بالركض (حتى 9 م/ث)', 1800);
});
$('t-chute').addEventListener('click', () => {
  if ((!cfg.isHuman && !cfg.isHover) || stage !== 'fly' || state.chute || state.crashed) return;
  if (!cfg.sel.chute.w){ flash('⛔ لا توجد مظلة احتياطية في تصميمك!', 2200); return; }
  if (state.alt < 3){ flash('أنت على الأرض بالفعل', 1200); return; }
  state.chute = 1; state.chuteT = 0; state.hold = 0; setThrottle(0); syncHoverUI();
  const lo = cfg.sel.chute.minAlt;
  // الفتح تحت الارتفاع الآمن: المظلة لا تنفتح بالكامل فيزداد معدل الهبوط (5.5 م/ث عادةً)
  state.chuteVT = -5.5 - 6 * Math.max(0, 1 - state.alt / lo);
  flash(state.alt < lo ? '⚠️ ارتفاع منخفض: الحد الآمن لفتح هذه المظلة ' + lo + ' م، قد لا تنفتح بالكامل' : '🪂 فُتحت المظلة', 2200);
});
$('t-vtol').addEventListener('click', () => {
  if (!cfg.isHuman || !cfg.vt || stage !== 'fly') return;
  state.vtol = state.vtol ? 0 : 1;
  $('t-vtol').textContent = state.vtol ? '🚁 رفع: تشغيل' : '🚁 رفع: إيقاف';
  flash(state.vtol ? '🚁 مراوح الرفع تعمل: الثروتل = الرفع العمودي، واخفض الأنف للتقدم' : 'مراوح الرفع متوقفة: طيران بالجناح والمروحة الخلفية فقط', 2400);
});
$('t-cam').addEventListener('click', () => {
  camView = (camView + 1) % 3; flash('🎥 كاميرا ' + CAM_NAMES[camView], 1200);
});
$('t-fail').addEventListener('click', () => {
  if ((!cfg.isHuman && !cfg.isHover) || stage !== 'fly') return;
  state.engineOut = state.engineOut ? 0 : 1;
  $('t-fail').classList.toggle('on', !!state.engineOut);
  flash(state.engineOut ? '⛔ تعطل المحرك! انزلق نحو منطقة هبوط أو افتح المظلة' : '✅ عاد المحرك للعمل', 2200);
});

/* ======================= مهندس الطيران AI ======================= */
const aiBtn = $('ai-btn'), aiResult = $('ai-result');
aiBtn.addEventListener('click', () => {
  const q = $('ai-input').value.trim(); if (!q) return;
  aiResult.style.display = 'block';
  if (!(window.Android && window.Android.askAi)){ aiResult.textContent = 'خاصية AI تعمل داخل التطبيق فقط. يمكنك استخدام زر الدليل المحلي.'; return; }
  aiResult.textContent = 'جاري التصميم وكتابة دليل التصنيع...';
  const prompt = 'أنت مهندس طيران ومعلم للمبتدئين. المستخدم يطلب: "' + q + '". اختر أفضل قطع للطائرة، واشرح لماذا، واكتب خطوات تصنيع واقعية ونصائح.\n' +
    'الخيارات المتاحة (استخدم المفاتيح الإنجليزية فقط):\n' +
    '- frame: plane, wing, cargo, quad, human, hover (رجل واقف بمروحة علوية واحدة وطيران عمودي ثم استلقاء: لا يستخدم wing/tail/vtol؛ المروحة prop من hr18,hr24,hr30 والمحرك والـ ESC والبطارية والمظلة من مفاتيح الإنسان؛ أضف حقل body)\n- wing: trainer, glider, sport, big (تُهمل للكوادكوبتر)\n- tail: conv, vtail, none\n' +
    '- battery (عدد الخلايا S بين قوسين): 1s(1), 2s(2), 2s22(2), 3s(3), 3s22(3), 3s30(3), 3sli(3 Li-ion تيار ضعيف), 4s(4), 4s15r(4 سباق), 4s33(4), 4s50(4), 4sli(4 Li-ion تيار ضعيف), 6s(6), 6s80(6), 3s13r(3 سباق), 4s13r(4 سباق 100C), 4s22r(4), 4s40(4), 6s13r(6 سباق), 6s30(6), 6s10k(6 ثقيلة), 4s80(4 سعة كبيرة), 6s16k(6 سعة كبيرة), 6s22k(6 سعة كبيرة وتفريغ عالٍ)\n- motor (الخلايا المسموحة): micro(1-2), small(2-3), sport(3-4), medium(3-4), high(3-5), large(4-6), xl(5-6), xxl(6), q1806(3-4), q2205(3-4), q2306(4-6), q2810(4-6), q4108(4-6) [الأخيرة 5 مخصصة للدرونات]\n- prop: small, medium, large, xl, q5, q7, q10\n- esc: e6, e10, e20, e30, e35, e40, e50, e60, e80, e100, e120\n- servo: s9, s17\n' +
    '- fc: none, gyro, gps\n- rc: r24, r58, r4g\n- cam: none, fpv, hd\n' +
    '- لو اخترت frame=human (إنسان بجناح بالحقيبة) استخدم هذه المفاتيح بدل القوائم السابقة للجناح والمحرك والمروحة وESC والبطارية، وأضف حقل body على مستوى JSON بوزن الشخص بالكغ كرقم: wing: auto (ثابت),flap (مرفرف, أثقل وأقل كفاءة),hw3,hw4,hw5,hw6,hw8 | motor: hm6,hm12,hm20,hm30 | prop: hp08,hp10,hp12,hp15 | esc: he150,he200,he300,he400,he500 | battery: hb1,hb2,hb3,hb4,hb5,hb6,hb7,hb8 (تفريغ عالٍ للرفع العمودي),hb9,hb10 (14S 30Ah سعة كبيرة),hb11 (18S 30Ah) | chute: basic,ballistic (إلزامية) | vtol: none,vt0,vt1,vt2 (رفع عمودي: vt2 لوزن كلي حتى ~130 كغ مع hb8) | servo,fc,rc,cam كما هي. يجب أن تكون سرعة الانهيار أقل من 13 م/ث، والدفع أكبر من 0.35 من الوزن الكلي، والـ ESC أكبر من التيار الأقصى بـ 15%.\n' +
    'قواعد: ESC أكبر من تيار المحرك بـ20%، والبطارية تتحمل التيار، وعدد خلايا البطارية ضمن المسموح للمحرك، وTWR للطائرة ≥ 0.5 وللكوادكوبتر ≥ 1.5.\n' +
    'أعد JSON فقط بدون markdown أو أي كلام إضافي بهذا الشكل:\n' +
    '{"parts":{"frame":"plane","wing":"trainer","tail":"conv","battery":"3s","motor":"medium","prop":"small","esc":"e30","servo":"s9","fc":"gyro","rc":"r24","cam":"none"},' +
    '"explanation":"شرح بسيط لسطرين","steps":["الخطوة 1...","الخطوة 2..."],"tips":["نصيحة 1","نصيحة 2"]}';
  window.Android.askAi('flight_engineer', zxPrompt(prompt));
});

window.onAiResult = function(id, ok, text){
  if (id !== 'flight_engineer') return;
  if (!ok){ aiResult.textContent = 'خطأ: ' + text; return; }
  let data = null;
  try {
    const a = text.indexOf('{'), b = text.lastIndexOf('}');
    data = JSON.parse(text.slice(a, b + 1));
  } catch (e) { data = null; }
  if (data && data.parts){
    const fv = data.parts.frame;
    if (fv && PARTS.frame[fv]) $('sel-frame').value = fv;
    syncMode();
    const bd = +(data.body || data.parts.body);
    if (bd >= 40 && bd <= 150){
      const bs = $('sel-body'); let best = bs.options[0].value, dmin = 1e9;
      Array.from(bs.options).forEach(o => { const d = Math.abs(+o.value - bd); if (d < dmin){ dmin = d; best = o.value; } });
      bs.value = best;
    }
    SLOTS.forEach(([k]) => {
      const v = data.parts[k], cat = partsFor(k);
      if (k !== 'frame' && v && cat[v]){ $('sel-' + k).value = v; saved[curMode][k] = v; }
    });
    updatePlane();
    aiResult.textContent = 'تم تجهيز الطائرة ودليل التصنيع!';
    showGuide(data);
  } else {
    aiResult.textContent = 'تعذّر فهم رد AI، عرضنا الدليل المحلي.';
    showGuide(null);
  }
};

/* ======================= الحلقة الرئيسية ======================= */
updatePlane('frame');
info.style.display = 'none';
let last = performance.now();
function loop(){
  requestAnimationFrame(loop);
  let dt = (performance.now() - last) / 1000; last = performance.now();
  if (dt > .05) dt = .05;
  if (stage === 'fly') step(dt); render(dt);
}
addEventListener('resize', () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); });
loop();
</script>
<script>
/* ===================== زر الترجمة: العربية ⇄ English ===================== */
(function () {
  "use strict";
  var DICT = {
"طائرة تدريب":"Trainer plane",
"هيكل من الفوم أو البلسا. أسهل نوع للمبتدئين: مستقرة وتسامح الأخطاء.":"Foam or balsa airframe. The easiest type for beginners: stable and forgiving.",
"جناح طائر (Flying Wing)":"Flying wing",
"بدون ذيل؛ التحكم بالـ Elevons (سيرفوهان على الجناح). سريعة وقليلة السحب لكن تحتاج متحكم طيران أو خبرة.":"No tail; controlled with elevons (two wing servos). Fast and low drag, but needs a flight controller or experience.",
"طائرة شحن ثقيلة":"Heavy cargo plane",
"هيكل كبير يحمل أوزاناً أكثر. تحتاج محركاً قوياً وجناحاً كبيراً.":"Large airframe that carries more weight. Needs a strong motor and a big wing.",
"كوادكوبتر (درون)":"Quadcopter (drone)",
"4 محركات ومراوح، بلا جناح ولا ذيل. تحلق وتحوم في مكانها لكنها تحتاج متحكم طيران إلزامياً في الواقع.":"4 motors and props, no wing or tail. Flies and hovers in place, but in reality a flight controller is mandatory.",
"إنسان بجناح على الظهر (Wingpack)":"Human with a back-mounted wing (Wingpack)",
"طيار بشري يطير مستلقياً: جناح قابل للطي داخل حقيبة الظهر مع محرك ومروحة خلفية وبطارية داخل الحقيبة. اختر وزنك من القائمة وسيُحسب باع الجناح ومساحته من وزنك الكلي. للمحاكاة والتعلم فقط.":"A human pilot flying prone: a folding wing in a backpack with a motor, rear prop and battery inside the pack. Pick your weight from the list; wingspan and area are calculated from your total weight. For simulation and learning only.",
"رجل واقف بمروحة علوية (Rotor-man)":"Standing man with overhead rotor (Rotor-man)",
"رجل شبه واقعي يقف تحت دوار واحد فوق رأسه على عمود مفصلي بحقيبة الظهر: يقلع ويحوم ويهبط عمودياً، ثم يستلقي أفقياً بزر لينطلق للأمام بسرعة أكبر. اختر وزنك من القائمة.":"A semi-realistic man standing under a single overhead rotor on a hinged mast mounted to a backpack: takes off, hovers and lands vertically, then goes prone at the press of a button to fly forward faster. Pick your weight from the list.",
"جناح تدريب مستوٍ":"Flat trainer wing",
"مقطع Clark-Y مسطح من الأسفل: رفع عالي وسرعة انهيار منخفضة. مثالي للتعلم.":"Flat-bottomed Clark-Y airfoil: high lift and low stall speed. Ideal for learning.",
"جناح شراعي طويل":"Long glider wing",
"نسبة باع/وتر عالية = سحب مستحث قليل = طيران طويل بطاقة أقل، لكنه هش.":"High aspect ratio = low induced drag = long flights on less power, but fragile.",
"جناح رياضي صغير":"Small sport wing",
"مساحة صغيرة = سرعة عالية لكن سرعة الانهيار عالية والهبوط أصعب.":"Small area = high speed, but high stall speed and harder landing.",
"جناح كبير للشحن":"Large cargo wing",
"مساحة كبيرة تحمل وزناً أكبر. يحتاج عارضة كربون (spar) لتقويته.":"Large area carries more weight. Needs a carbon spar for strength.",
"ذيل تقليدي":"Conventional tail",
"مثبت أفقي + زعنفة عمودية: أفضل ثبات في الاتجاه والميلان.":"Horizontal stabilizer + vertical fin: best directional and pitch stability.",
"ذيل V":"V-tail",
"سطحان مائلان يعملان كمصعد ودفة معاً: أخف وسحب أقل لكن خلط الإشارات (mixing) مطلوب.":"Two angled surfaces acting as both elevator and rudder: lighter with less drag, but signal mixing is required.",
"بدون ذيل":"No tail",
"مناسب للجناح الطائر فقط. مع هيكل عادي ستكون الطائرة غير مستقرة.":"Suitable for flying wings only. With a normal airframe the plane will be unstable.",
"3.7V: للطائرات والدرونات الصغيرة جداً (Micro) مع المحركات الصغيرة.":"3.7V: for very small (micro) planes and drones with small motors.",
"7.4V: خفيفة للطائرات الصغيرة.":"7.4V: light, for small planes.",
"7.4V: سعة أكبر لزمن طيران أطول مع محركات صغيرة.":"7.4V: more capacity for longer flights with small motors.",
"11.1V: التوازن الأفضل للمبتدئين.":"11.1V: the best balance for beginners.",
"11.1V: اختيار شائع للطائرات المتوسطة.":"11.1V: a popular choice for medium planes.",
"11.1V: سعة كبيرة لزمن طيران جيد.":"11.1V: large capacity for good flight time.",
"خلايا 18650 خفيفة وطويلة المدى، لكنها لا تعطي تياراً عالياً (حد ~9A). للطائرات الشراعية والمستكشفة.":"Light, long-range 18650 cells, but they cannot deliver high current (~9A limit). For gliders and explorers.",
"14.8V: قدرة أعلى وزمن أطول، وزنها أكبر.":"14.8V: more power and longer time, but heavier.",
"4S 1500mAh سباق (75C)":"4S 1500mAh racing (75C)",
"تفريغ عالٍ جداً للدرونات السريعة؛ سعتها صغيرة فزمن الطيران قصير.":"Very high discharge for fast drones; small capacity so flight time is short.",
"14.8V: للطائرات الأثقل أو الدرونات التي تحمل كاميرا.":"14.8V: for heavier planes or camera drones.",
"سعة كبيرة للمدى الطويل مع وزن كبير.":"Large capacity for long range, with high weight.",
"أطول زمن طيران لكل غرام، بتيار محدود (~30A). مثالية للطيران الطويل بطاقة منخفضة.":"Longest flight time per gram, with limited current (~30A). Ideal for long low-power flights.",
"22.2V: للطائرات الثقيلة والمحركات الكبيرة.":"22.2V: for heavy planes and large motors.",
"للشحن الثقيل والرحلات الطويلة؛ ثقيلة جداً على الهياكل الصغيرة.":"For heavy cargo and long trips; very heavy for small airframes.",
"3S 1300mAh سباق (75C)":"3S 1300mAh racing (75C)",
"11.1V بتفريغ عالٍ (~97A): خفيفة للدرونات الصغيرة مع محركات 3S.":"11.1V high discharge (~97A): light, for small drones with 3S motors.",
"4S 1300mAh سباق (100C)":"4S 1300mAh racing (100C)",
"14.8V بتفريغ عالٍ جداً (~130A): للكوادكوبتر الخفيف السريع. زمن الطيران قصير.":"14.8V very high discharge (~130A): for light fast quadcopters. Short flight time.",
"14.8V: توازن جيد بين التيار (~110A) وزمن الطيران للكوادكوبتر.":"14.8V: good balance between current (~110A) and flight time for quadcopters.",
"14.8V: زمن طيران أطول للدرونات ذات الكاميرا، تتحمل ~160A.":"14.8V: longer flight time for camera drones, handles ~160A.",
"6S 1300mAh سباق (100C)":"6S 1300mAh racing (100C)",
"22.2V بتفريغ عالٍ: للدرونات السريعة بمحركات 6S.":"22.2V high discharge: for fast drones with 6S motors.",
"22.2V: للكوادكوبتر القوي والثقيل، تتحمل ~150A.":"22.2V: for powerful heavy quadcopters, handles ~150A.",
"للكوادكوبتر الثقيل الحامل للأوزان وللطيران الطويل؛ ثقيلة جداً (~250A).":"For heavy-lift quadcopters and long flights; very heavy (~250A).",
"14.8V: سعة كبيرة (~118Wh) لزمن طيران طويل جداً للطائرات والدرونات المتوسطة (~240A).":"14.8V: large capacity (~118Wh) for very long flights of medium planes and drones (~240A).",
"22.2V: ~355Wh؛ أطول زمن طيران للدرونات الثقيلة والشحن، بوزن كبير (~480A).":"22.2V: ~355Wh; longest flight time for heavy and cargo drones, with high weight (~480A).",
"22.2V: ~490Wh وتفريغ عالٍ (~880A): أقوى بطارية للدرونات والشحن الثقيل جداً.":"22.2V: ~490Wh and high discharge (~880A): the strongest battery for drones and very heavy cargo.",
"محرك مايكرو (100g)":"Micro motor (100g)",
"Brushless صغير جداً (1103-1306). للطائرات والدرونات الصغيرة حتى ~150g.":"Very small brushless (1103-1306). For small planes and drones up to ~150g.",
"محرك صغير (200g)":"Small motor (200g)",
"Brushless outrunner صغير. مناسب لطائرات حتى ~400g.":"Small brushless outrunner. Suitable for planes up to ~400g.",
"محرك رياضي (450g)":"Sport motor (450g)",
"قدرة جيدة بوزن خفيف. للطائرات الرياضية 500-900g والدرونات الصغيرة.":"Good power at light weight. For 500-900g sport planes and small drones.",
"محرك متوسط (800g)":"Medium motor (800g)",
"الخيار العام: يرفع طائرات ~1.2-1.6kg.":"The general choice: lifts ~1.2-1.6kg planes.",
"محرك قوي (1200g)":"Powerful motor (1200g)",
"يرفع طائرات ~2kg أو درونات متوسطة بهامش جيد.":"Lifts ~2kg planes or medium drones with good margin.",
"محرك كبير (2000g)":"Large motor (2000g)",
"قدرة كبيرة للشحن أو الكوادكوبتر الثقيل. يستهلك تياراً عالياً.":"High power for cargo or heavy quadcopters. Draws high current.",
"محرك ضخم (3200g)":"Huge motor (3200g)",
"للطائرات الثقيلة جداً. يحتاج بطارية 5-6S وESC قوياً.":"For very heavy planes. Needs a 5-6S battery and a strong ESC.",
"محرك صناعي (5000g)":"Industrial motor (5000g)",
"أقوى المحركات المتاحة: للشحن الثقيل جداً. يتطلب بطارية 6S كبيرة وESC بحد 100A.":"The most powerful motors available: for very heavy cargo. Requires a large 6S battery and a 100A ESC.",
"محرك درون 1806 (600g)":"1806 drone motor (600g)",
"محرك خفيف للدرونات الصغيرة (3-4 إنش). مثالي مع بطارية 3S-4S وESC 20A.":"Light motor for small drones (3-4 inch). Ideal with a 3S-4S battery and a 20A ESC.",
"محرك درون 2205 (900g)":"2205 drone motor (900g)",
"الخيار الأمثل لكوادكوبتر 5 إنش: دفع جيد وتيار معتدل. ESC 30A كافٍ.":"The best choice for a 5-inch quadcopter: good thrust and moderate current. A 30A ESC is enough.",
"محرك درون 2306 (1200g)":"2306 drone motor (1200g)",
"قوة أكبر للدرون السريع أو الحامل لكاميرا HD. يحتاج ESC 40A.":"More power for fast drones or HD camera carriers. Needs a 40A ESC.",
"محرك درون 2810 (1800g)":"2810 drone motor (1800g)",
"للدرونات القوية بحمولة إضافية. يحتاج ESC 40A وبطارية 6S عالية التفريغ (مثل 6S 3000mAh).":"For powerful drones with extra payload. Needs a 40A ESC and a high-discharge 6S battery (e.g. 6S 3000mAh).",
"محرك رفع ثقيل 4108 (3500g)":"4108 heavy-lift motor (3500g)",
"للدرونات الكبيرة الحاملة للأوزان. يحتاج ESC 60A وبطارية 6S كبيرة (مثل 6S 10000mAh) مع مروحة متوسطة.":"For large load-carrying drones. Needs a 60A ESC and a large 6S battery (e.g. 6S 10000mAh) with a medium prop.",
"مروحة صغيرة":"Small prop",
"تيار أقل وسرعة أعلى، دفع ثابت أقل.":"Less current and higher speed, lower static thrust.",
"مروحة متوسطة":"Medium prop",
"توازن بين الدفع والتيار.":"Balance between thrust and current.",
"مروحة كبيرة":"Large prop",
"دفع أعلى عند الإقلاع، تستهلك تياراً أكبر.":"More takeoff thrust, draws more current.",
"مروحة ضخمة (كفاءة)":"Huge prop (efficiency)",
"أعلى دفع عند الإقلاع للشحن الثقيل، لكنها تستهلك أعلى تيار.":"Highest takeoff thrust for heavy cargo, but draws the most current.",
"مروحة درون 5 إنش":"5-inch drone prop",
"خفيفة جداً ومناسبة للكوادكوبتر: دفع جيد وتيار معتدل.":"Very light and suited to quadcopters: good thrust and moderate current.",
"مروحة درون 7 إنش":"7-inch drone prop",
"دفع أكبر وكفاءة أعلى لزمن طيران أطول، تحتاج محركاً أقوى.":"More thrust and higher efficiency for longer flights; needs a stronger motor.",
"مروحة درون 10 إنش":"10-inch drone prop",
"للرفع الثقيل: أعلى دفع للكوادكوبتر لكن بتيار كبير.":"For heavy lifting: highest quadcopter thrust but at high current.",
"للمحركات المايكرو فقط.":"For micro motors only.",
"متحكم السرعة: يحول البطارية إلى 3 أطوار للمحرك. اختره دائماً أكبر من تيار المحرك بـ 20% على الأقل.":"Speed controller: converts battery power into 3 phases for the motor. Always choose at least 20% above motor current.",
"للمحركات الصغيرة والرياضية.":"For small and sport motors.",
"مناسب للمحرك المتوسط.":"Suited to the medium motor.",
"للمحركات القوية (1200g).":"For powerful motors (1200g).",
"للمحركات الكبيرة. يفضل تبريده بتيار الهواء.":"For large motors. Preferably cooled by airflow.",
"للمحركات الضخمة. يحتاج تبريداً جيداً.":"For huge motors. Needs good cooling.",
"للمحركات الضخمة جداً. يحتاج تبريداً قوياً وأسلاكاً سميكة.":"For very large motors. Needs strong cooling and thick wires.",
"للمحرك الصناعي (5000g). يحتاج تبريداً قوياً وأسلاكاً سميكة.":"For the industrial motor (5000g). Needs strong cooling and thick wires.",
"ESC 35A خفيف":"Light 35A ESC",
"ESC خفيف بنمط BLHeli للدرونات؛ يكفي لمحركات 2205/2306 الخفيفة.":"Light BLHeli-style ESC for drones; enough for light 2205/2306 motors.",
"ESC 50A خفيف":"Light 50A ESC",
"ESC خفيف للدرونات القوية (2810)؛ أخف بكثير من ESC 60A العادي.":"Light ESC for powerful drones (2810); much lighter than a normal 60A ESC.",
"سيرفو 9g بلاستيك":"9g plastic servo",
"يحرك الأسطح المتحركة. يكفي للطائرات الخفيفة.":"Moves the control surfaces. Enough for light planes.",
"سيرفو 17g معدني":"17g metal servo",
"تروس معدنية: أقوى وأدق للطائرات الأثقل والأسرع.":"Metal gears: stronger and more precise for heavier, faster planes.",
"بدون متحكم طيران":"No flight controller",
"تحكم مباشر من اليد فقط. للخبراء.":"Direct manual control only. For experts.",
"متحكم طيران + جيروسكوب":"Flight controller + gyro",
"يثبّت الطائرة تلقائياً ويخفف الاهتزاز. يوصى به كثيراً للمبتدئين.":"Stabilizes the plane automatically and reduces wobble. Highly recommended for beginners.",
"متحكم طيران + GPS":"Flight controller + GPS",
"يضيف العودة التلقائية للمنزل (RTH) والتحويم في المكان.":"Adds automatic return to home (RTH) and position hold.",
"راديو 2.4GHz":"2.4GHz radio",
"جهاز تحكم ومستقبل قياسي. المدى العملي ~1كم.":"Standard transmitter and receiver. Practical range ~1 km.",
"راديو 5.8GHz / طويل المدى":"5.8GHz / long-range radio",
"مدى أطول مع هوائيات أفضل.":"Longer range with better antennas.",
"مدى مفتوح، لكن يعتمد على تغطية الشبكة وله تأخير زمني.":"Unlimited range, but depends on network coverage and has latency.",
"بدون كاميرا":"No camera",
"كاميرا FPV":"FPV camera",
"بث مباشر لرؤية الطيار.":"Live video for the pilot’s view.",
"كاميرا HD":"HD camera",
"تصوير عالي الجودة، وزن إضافي يؤثر على التوازن.":"High quality recording; the extra weight affects balance.",
"جناح تلقائي حسب وزنك":"Auto wing for your weight",
"يحسب البرنامج مساحة الجناح وباعه من وزنك الكلي (جسمك + المعدات) لسرعة انهيار مستهدفة 12 م/ث (~43 كم/س): S = 2·M·g / (ρ·V²·CLmax)، والباع b = √(AR·S) مع AR = 6. يتغيّر الحجم تلقائياً عند تغيير وزنك أو أي قطعة.":"The program calculates wing area and span from your total weight (body + gear) for a target stall speed of 12 m/s (~43 km/h): S = 2·M·g / (ρ·V²·CLmax), span b = √(AR·S) with AR = 6. The size changes automatically when you change your weight or any part.",
"جناح مرفرف حسب وزنك (Ornithopter)":"Flapping wing for your weight (Ornithopter)",
"نفس حساب الجناح التلقائي، لكن بمفصل عند الكتف وذراعي رفرفة تحرّكهما علبة تروس من المحرك. الرفع الأساسي يأتي من تقدّم الجسم في الهواء، والرفرفة تضيف حركة ودفعاً بسيطاً وتستهلك ~8% طاقة زائدة. الميكانيزم أثقل (≈ +35% من وزن الجناح +1.5 كغ) ومعقّد، وكفاءته أقل من الجناح الثابت.":"Same calculation as the auto wing, but with a shoulder hinge and two flapping arms driven by a gearbox from the motor. Main lift comes from forward motion; flapping adds movement and slight thrust and uses ~8% extra power. The mechanism is heavier (≈ +35% of wing weight +1.5 kg), complex, and less efficient than a fixed wing.",
"جناح قصير 3.0 م (سريع)":"3.0 m short wing (fast)",
"مساحة صغيرة: سرعة انهيار عالية جداً (أكثر من 20 م/ث لشخص عادي). للمحترفين مع إقلاع من ارتفاع.":"Small area: very high stall speed (over 20 m/s for an average person). For professionals launching from height.",
"جناح 4.0 م":"4.0 m wing",
"مناسب للأوزان الخفيفة (50-60 كغ) مع سرعة طيران عالية نسبياً.":"Suitable for light weights (50-60 kg) with fairly high flight speed.",
"جناح 5.0 م":"5.0 m wing",
"جناح متوسط للأوزان 55-70 كغ، سرعة انهيار ~15 م/ث.":"Medium wing for 55-70 kg, stall speed ~15 m/s.",
"جناح 6.0 م":"6.0 m wing",
"جناح متوازن للأوزان 65-85 كغ، يحتاج عارضة كربون مزدوجة.":"Balanced wing for 65-85 kg, needs a double carbon spar.",
"جناح كبير 8.0 م (انزلاق)":"8.0 m large wing (glide)",
"سرعة انهيار منخفضة وانزلاق جيد، للأوزان الكبيرة (90-120 كغ) لكن الحقيبة طويلة وثقيلة.":"Low stall speed and good glide, for heavy weights (90-120 kg), but the pack is long and heavy.",
"محرك 6 kW":"6 kW motor",
"محرك صغير لأشخاص خفاف مع جناح كبير. دفع محدود.":"Small motor for light people with a large wing. Limited thrust.",
"محرك 12 kW":"12 kW motor",
"الخيار العام: دفع ~50 كغ مع مروحة 1.2 م. يعمل مع بطارية 12S-14S.":"The general choice: ~50 kg thrust with a 1.2 m prop. Works with a 12S-14S battery.",
"محرك 20 kW":"20 kW motor",
"قدرة أعلى للأوزان الكبيرة أو الصعود السريع. يحتاج ESC 500A مع 12S أو بطارية 14S.":"More power for heavy weights or fast climb. Needs a 500A ESC with 12S, or a 14S battery.",
"محرك 30 kW":"30 kW motor",
"أقوى محرك: دفع كبير مع استهلاك عالٍ. يحتاج بطارية 18S وESC 500A.":"Strongest motor: high thrust and high consumption. Needs an 18S battery and a 500A ESC.",
"مروحة 0.8 م":"0.8 m prop",
"قرص صغير: دفع أقل لنفس القدرة وضجيج أعلى.":"Small disc: less thrust for the same power and more noise.",
"مروحة 1.0 م":"1.0 m prop",
"توازن بين الحجم والكفاءة.":"Balance between size and efficiency.",
"مروحة 1.2 م":"1.2 m prop",
"كفاءة جيدة: دفع أكبر لنفس القدرة (T ∝ (P·√A)^(2/3)).":"Good efficiency: more thrust for the same power (T ∝ (P·√A)^(2/3)).",
"مروحة 1.5 م":"1.5 m prop",
"أعلى كفاءة وأقل استهلاكاً، لكنها كبيرة وتحتاج عمود تثبيت أطول.":"Highest efficiency and lowest consumption, but large and needs a longer mast.",
"للمحركات الصغيرة (6 kW).":"For small motors (6 kW).",
"يكفي محرك 6-9 kW.":"A 6-9 kW motor is enough.",
"للمحرك 12 kW مع 14S.":"For the 12 kW motor with 14S.",
"للمحرك 12 kW مع 12S (تيار ~280A).":"For the 12 kW motor with 12S (current ~280A).",
"للمحركات 20-30 kW. يحتاج تبريداً قوياً.":"For 20-30 kW motors. Needs strong cooling.",
"444Wh: خفيفة، زمن طيران قصير.":"444Wh: light, short flight time.",
"710Wh: الخيار العام مع محرك 12 kW.":"710Wh: the general choice with a 12 kW motor.",
"829Wh بجهد أعلى = تيار أقل لنفس القدرة.":"829Wh at higher voltage = less current for the same power.",
"1140Wh: زمن طيران أطول بوزن أكبر.":"1140Wh: longer flight time with more weight.",
"1066Wh بجهد عالٍ للمحركات 30 kW.":"1066Wh at high voltage for 30 kW motors.",
"1332Wh بوزن منخفض، لكن التيار محدود (~150A): للمحركات الصغيرة أو الطيران الطويل.":"1332Wh at low weight, but current is limited (~150A): for small motors or long flights.",
"1465Wh: أكبر طاقة، ثقيلة جداً.":"1465Wh: the most energy, very heavy.",
"14S 16Ah تفريغ عالٍ (60C)":"14S 16Ah high discharge (60C)",
"829Wh وتيار حتى ~960A: مخصصة للإقلاع العمودي بمراوح الرفع.":"829Wh and up to ~960A: intended for vertical takeoff with lift rotors.",
"18S 22Ah تفريغ عالٍ (40C)":"18S 22Ah high discharge (40C)",
"1465Wh وتيار حتى ~880A: للرفع العمودي الثقيل مع محرك 30 kW.":"1465Wh and up to ~880A: for heavy vertical lift with a 30 kW motor.",
"14S 30Ah تفريغ عالٍ (40C)":"14S 30Ah high discharge (40C)",
"1554Wh وتيار حتى ~1200A: ضعف زمن تحويم hb8 تقريباً. ثقيلة، تحتاج حزاماً وحامل هبوط قوياً.":"1554Wh and up to ~1200A: about double the hover time of hb8. Heavy; needs a strong harness and landing support.",
"18S 30Ah تفريغ عالٍ (40C)":"18S 30Ah high discharge (40C)",
"1998Wh وتيار حتى ~1200A: أطول زمن طيران لمحرك 30 kW. وزنها كبير جداً.":"1998Wh and up to ~1200A: longest flight time for the 30 kW motor. Very heavy.",
"بدون مظلة (خطر!)":"No parachute (danger!)",
"⚠️ لا وسيلة نجاة عند تعطل المحرك أو الجناح. غير مقبول للتصميم الآمن.":"⚠️ No means of survival if the motor or wing fails. Unacceptable for a safe design.",
"مظلة احتياطية يدوية":"Manual reserve parachute",
"مظلة طوارئ مطوية في الحقيبة، تُفتح بمقبض. تحتاج ~100 م ارتفاع على الأقل لتنفتح بالكامل.":"Emergency parachute folded in the pack, opened by a handle. Needs at least ~100 m altitude to open fully.",
"مظلة صاروخية (Ballistic)":"Ballistic parachute",
"تُطلق بشحنة صغيرة فتنفتح خلال أقل من ثانية: ارتفاع آمن أقل (~50 م).":"Deployed by a small charge and opens in under a second: lower safe altitude (~50 m).",
"بدون رفع عمودي (إقلاع بالركض/منحدر)":"No vertical lift (running/slope takeoff)",
"الإقلاع بالركض حتى 9 م/ث أو من منحدر.":"Takeoff by running up to 9 m/s or from a slope.",
"رفع عمودي خفيف 4×0.7م (18 kW)":"Light vertical lift 4×0.7 m (18 kW)",
"دفع رفع ~79 كغ: لا يكفي إلا للأوزان الخفيفة جداً (الكلية أقل من ~70 كغ).":"Lift thrust ~79 kg: only enough for very light weights (total under ~70 kg).",
"رفع عمودي 4×0.9م (24 kW)":"Vertical lift 4×0.9 m (24 kW)",
"دفع رفع ~113 كغ: للوزن الكلي حتى ~95 كغ.":"Lift thrust ~113 kg: for total weight up to ~95 kg.",
"رفع عمودي 4×1.1م (32 kW)":"Vertical lift 4×1.1 m (32 kW)",
"دفع رفع ~157 كغ: للوزن الكلي حتى ~130 كغ. يحتاج بطارية 14S بتفريغ عالٍ (60C).":"Lift thrust ~157 kg: for total weight up to ~130 kg. Needs a high-discharge 14S battery (60C).",
"دوار 1.8 م (3 شفرات)":"1.8 m rotor (3 blades)",
"قرص صغير نسبياً: حمل القرص عالٍ وهواء هابط قوي واستهلاك أكبر. مناسب للأوزان الخفيفة مع محرك قوي.":"Relatively small disc: high disc loading, strong downwash and more consumption. Suited to light weights with a strong motor.",
"دوار 2.4 م (3 شفرات)":"2.4 m rotor (3 blades)",
"الخيار المتوازن: مع محرك 20 kW يحمل ~95 كغ بهامش جيد، وحمل قرص معقول.":"The balanced choice: with a 20 kW motor it carries ~95 kg with good margin and reasonable disc loading.",
"دوار 3.0 م (3 شفرات)":"3.0 m rotor (3 blades)",
"أعلى كفاءة وأقل استهلاكاً في التحويم، لكنه كبير وثقيل ويحتاج عموداً أقوى ومساحة واسعة.":"Highest efficiency and lowest hover consumption, but large and heavy; needs a stronger mast and wide space.",
"الهيكل":"Airframe",
"الجناح":"Wing",
"الذيل":"Tail",
"البطارية":"Battery",
"المحرك":"Motor",
"المروحة":"Prop",
"متحكم السرعة ESC":"ESC speed controller",
"السيرفو":"Servo",
"متحكم الطيران":"Flight controller",
"التحكم عن بعد":"Remote control",
"الكاميرا":"Camera",
"المظلة الاحتياطية":"Reserve parachute",
"رفع عمودي (VTOL)":"Vertical lift (VTOL)",
"وزن الشخص (كغ)":"Pilot weight (kg)",
"كغ":"kg",
"متحكم السرعة":"Speed controller",
"أسلاك ومواصلات وغراء":"Wires, connectors and glue",
"أسلاك، XT60، ارتباطات، غراء":"Wires, XT60, linkages, glue",
"TWR أقل من 1.2: الكوادكوبتر لن ترتفع بثبات.":"TWR below 1.2: the quadcopter will not lift stably.",
"TWR مقبول للتحويم لكن بلا هامش مناورة.":"TWR acceptable for hover but no maneuvering margin.",
"TWR ممتاز للتحويم والمناورة.":"Excellent TWR for hover and maneuvering.",
"الدفع ضعيف جداً: لن تقلع.":"Thrust is far too weak: it will not take off.",
"الدفع ضعيف: إقلاع صعب وصعود بطيء.":"Weak thrust: hard takeoff and slow climb.",
"دفع كافٍ للإقلاع والصعود.":"Enough thrust for takeoff and climb.",
"تحميل الجناح عالٍ جداً (":"Wing loading is far too high (",
"g/dm²): هبوط خطير وسرعة انهيار عالية.":"g/dm²): dangerous landing and high stall speed.",
"تحميل الجناح مرتفع للمبتدئ.":"Wing loading is high for a beginner.",
"تحميل الجناح مناسب.":"Wing loading is suitable.",
"طائرة بلا ذيل ولا متحكم طيران: ستكون غير مستقرة.":"Tailless plane without a flight controller: it will be unstable.",
"بلا ذيل: يعتمد الثبات كلياً على متحكم الطيران.":"No tail: stability depends entirely on the flight controller.",
"الجناح الطائر أسهل بكثير مع جيروسكوب.":"A flying wing is much easier with a gyro.",
"جهد البطارية (":"Battery voltage (",
"S) أعلى من الحد الآمن للمحرك (":"S) is above the motor’s safe limit (",
"S): سيحترق المحرك.":"S): the motor will burn.",
"بطارية":"Battery",
"S أقل من المطلوب للمحرك (":"S is below the motor requirement (",
"S على الأقل): الدفع سينقص كثيراً.":"S minimum): thrust will drop a lot.",
"S) مناسب للمحرك.":"S) suits the motor.",
"الـ ESC (":"The ESC (",
"A) أصغر من اللازم لتيار المحرك (":"A) is too small for the motor current (",
"A): سيحترق.":"A): it will burn.",
"الـ ESC مناسب لتيار المحرك.":"The ESC suits the motor current.",
"البطارية لا تتحمل التيار (":"The battery cannot handle the current (",
"A مطلوب، حدها ~":"A required, its limit ~",
"A): ستسخن وتنتفخ.":"A): it will heat up and swell.",
"البطارية تشكل":"The battery makes up",
"% من الوزن.":"% of the weight.",
"زمن الطيران قصير (":"Short flight time (",
"د).":"min).",
"كاميرا HD ثقيلة على طائرة صغيرة: انتبه لمركز الثقل.":"Heavy HD camera on a small plane: watch the center of gravity.",
"(باع":"(span",
"م ·":"m ·",
"م²)":"m²)",
"الطيار":"Pilot",
"وزن الجسم (":"Body weight (",
"كغ)":"kg)",
"الحقيبة والحزام":"Backpack and harness",
"الجناح المطوي":"Folded wing",
"البطارية (داخل الحقيبة)":"Battery (inside pack)",
"التحكم باليد":"Hand controls",
"مجموعة الرفع العمودي (VTOL)":"Vertical lift assembly (VTOL)",
"أسلاك وفيوز ومفتاح طوارئ":"Wires, fuse and emergency switch",
"موصلات QS8/XT90 وفيوز وحبل قطع الطوارئ":"QS8/XT90 connectors, fuse and emergency cut-off cord",
"وزنك":"Your weight",
"كغ + المعدات":"kg + gear",
"كغ =":"kg =",
"كغ. الجناح الموصى به لوزنك: باع ~":"kg. Recommended wing for your weight: span ~",
"م ومساحة ~":"m and area ~",
"م².":"m².",
"لا توجد مظلة احتياطية: أي تعطل للمحرك أو الجناح قاتل. أضف مظلة قبل الاختبار.":"No reserve parachute: any motor or wing failure is fatal. Add a parachute before testing.",
"المظلة الاحتياطية موجودة (أقل ارتفاع آمن للفتح":"Reserve parachute fitted (minimum safe opening altitude",
"م).":"m).",
"الدفع/الوزن":"Thrust/weight",
": ضعيف جداً للإقلاع والصعود.":": far too weak for takeoff and climb.",
": صعود بطيء وهامش أمان صغير.":": slow climb and small safety margin.",
"دفع كافٍ (":"Enough thrust (",
"كغ دفع، نسبة":"kg thrust, ratio",
"من الوزن).":"of weight).",
"معدل الصعود شبه معدوم (":"Almost no climb rate (",
"م/ث): لن تحافظ على الارتفاع.":"m/s): you will not hold altitude.",
"معدل الصعود ضعيف (":"Weak climb rate (",
"م/ث).":"m/s).",
"معدل الصعود ~":"Climb rate ~",
"م/ث.":"m/s.",
"سرعة الانهيار":"Stall speed",
"م/ث (":"m/s (",
"كم/س): الهبوط على القدمين خطير. كبّر الجناح.":"km/h): landing on foot is dangerous. Enlarge the wing.",
"سرعة انهيار عالية (":"High stall speed (",
"كم/س): هبوط صعب ويحتاج مضمار طويلاً.":"km/h): hard landing that needs a long runway.",
"كم/س مقبولة.":"km/h is acceptable.",
"أسرع من سرعة الركض (~9 م/ث): الإقلاع يتم من منحدر أو بمساعدة (زر ⛰️ داخل الاختبار) أو أضف مجموعة رفع عمودي.":"Faster than running speed (~9 m/s): take off from a slope or with assistance (⛰️ button in the test), or add a vertical lift assembly.",
"S): سيحترق.":"S): it will burn.",
"S أقل من المطلوب (":"S is below the requirement (",
"S): تقل القدرة والدفع كثيراً.":"S): power and thrust drop a lot.",
"A) أصغر من التيار الأقصى (":"A) is smaller than the maximum current (",
"الـ ESC مناسب (التيار الأقصى ~":"The ESC is suitable (maximum current ~",
"S) أعلى من الحد الآمن لمراوح الرفع (":"S) is above the safe limit of the lift rotors (",
"S أقل من المطلوب لمراوح الرفع (":"S is below the lift rotor requirement (",
"S): ينقص دفع الرفع كثيراً.":"S): lift thrust drops a lot.",
"دفع الرفع":"Lift thrust",
"كغ أقل من وزنك الكلي":"kg is less than your total weight of",
"كغ: لن تقلع عمودياً. اختر مجموعة أقوى أو خفّف الوزن.":"kg: no vertical takeoff. Choose a stronger assembly or reduce weight.",
"الإقلاع العمودي ممكن لكن الهامش صغير (دفع الرفع/الوزن =":"Vertical takeoff is possible but the margin is small (lift thrust/weight =",
"): صعود بطيء.":"): slow climb.",
"إقلاع عمودي: دفع الرفع":"Vertical takeoff: lift thrust",
"كغ (":"kg (",
"البطارية لا تتحمل تيار مراوح الرفع (":"The battery cannot handle the lift rotor current (",
"A): استخدم بطارية تفريغ عالٍ (60C).":"A): use a high-discharge battery (60C).",
"زمن التحويم قصير (":"Short hover time (",
"د): قدرة التحويم ~":"min): hover power ~",
"زمن التحويم ~":"Hover time ~",
"د بقدرة ~":"min at ~",
"الحقيبة ثقيلة جداً (":"The pack is far too heavy (",
"كغ): خطر إصابة العمود الفقري.":"kg): risk of spinal injury.",
"الحقيبة ثقيلة (":"The pack is heavy (",
": يلزم هيكل داعم أو عربة إقلاع لحملها على الأرض.":": a support frame or takeoff cart is needed to carry it on the ground.",
"وزن المعدات":"Gear weight",
"كغ مقبول.":"kg is acceptable.",
"الجناح مطوياً طوله":"Folded wing length",
"م: الحقيبة تتجاوز ارتفاع الظهر.":"m: the pack extends above back height.",
"باع كبير (":"Large span (",
"م): يحتاج عارضة كربون مضاعفة ومفاصل مقواة.":"m): needs a double carbon spar and reinforced joints.",
"بلا متحكم طيران: التحكم بميل الجسم متعب وغير مستقر.":"No flight controller: control by body lean is tiring and unstable.",
"جناح مرفرف: ميكانيزم إضافي ثقيل ومعقد؛ الرفع الأساسي من التقدم والرفرفة تزيد الاستهلاك ~8% فقط.":"Flapping wing: a heavy, complex extra mechanism; main lift comes from forward motion and flapping raises consumption only ~8%.",
"الحزام والعمود المفصلي وحامل الهبوط":"Harness, hinged mast and landing support",
"المحرك (عند محور الدوار)":"Motor (at the rotor hub)",
"الدوار (المروحة العلوية)":"Rotor (overhead prop)",
"سيرفو السواشبليت (ميل الدوار)":"Swashplate servos (rotor tilt)",
"كغ. الدوار":"kg. Rotor",
"م: حمل القرص":"m: disc loading",
"نيوتن/م² وسرعة الهواء الهابط ~":"N/m² and downwash speed ~",
"لا توجد مظلة احتياطية: تعطل المحرك من ارتفاع قاتل. أضف مظلة قبل الاختبار.":"No reserve parachute: motor failure at altitude is fatal. Add a parachute before testing.",
"دفع الدوار":"Rotor thrust",
"كغ: لن ترتفع. اختر محركاً أقوى أو دواراً أكبر أو خفّف الوزن.":"kg: you will not lift off. Choose a stronger motor or bigger rotor, or reduce weight.",
"الإقلاع العمودي ممكن لكن الهامش صغير (الدفع/الوزن =":"Vertical takeoff is possible but the margin is small (thrust/weight =",
"): صعود بطيء وبلا قدرة مناورة.":"): slow climb with no maneuvering ability.",
"إقلاع عمودي: الدفع":"Vertical takeoff: thrust",
"من الوزن)، والتحويم عند ~":"of weight), hovering at ~",
"% من القدرة.":"% of power.",
"حمل القرص مرتفع (":"High disc loading (",
"نيوتن/م²): هواء هابط عنيف واستهلاك أعلى. كبّر الدوار.":"N/m²): violent downwash and higher consumption. Enlarge the rotor.",
"حمل القرص مقبول (":"Disc loading is acceptable (",
"نيوتن/م²).":"N/m²).",
"A): استخدم بطارية تفريغ عالٍ.":"A): use a high-discharge battery.",
"المعدات ثقيلة جداً (":"The gear is far too heavy (",
"كغ) على الحزام: خطر على العمود الفقري.":"kg) on the harness: danger to the spine.",
"المعدات ثقيلة (":"Heavy gear (",
"كغ): يلزم حزام ساقين وحامل هبوط قوي.":"kg): leg straps and strong landing support are needed.",
"بلا متحكم طيران: دوار واحد فوق الرأس غير مستقر ذاتياً، والتحويم اليدوي شبه مستحيل.":"No flight controller: a single overhead rotor is not self-stable, and manual hover is nearly impossible.",
"الاستلقاء: يميل الجسم تحت الدوار حتى يصبح أفقياً فتقل مقاومة الهواء وتزيد سرعة التقدم القصوى، وتُفرد حوامل هبوط عند الاستلقاء.":"Going prone: the body tilts under the rotor until horizontal, reducing drag and raising top forward speed; landing supports deploy when prone.",
"جهاز الاستقبال":"Receiver",
"مروحة رفع":"Lift rotor",
"يُثبَّت فوق الهيكل بزاوية سقوط موجبة ~2° مع تماثل تام بين الجهتين.":"Mount on top of the airframe at ~2° positive incidence, perfectly symmetrical on both sides.",
"في مؤخرة الهيكل: المثبت الأفقي مستوٍ وعمودي على الزعنفة ليعطي ثباتاً.":"At the rear of the airframe: the horizontal stabilizer is level and perpendicular to the fin for stability.",
"يحرك الأسطح المتحركة (الجنيحات/المصعد/الدفة) عبر قضبان دفع قصيرة.":"Moves the control surfaces (ailerons/elevator/rudder) through short pushrods.",
"في مقدمة الهيكل مع زاوية دفع ~2° لأسفل ولليمين لمقاومة عزم الدوران.":"At the nose with ~2° down and right thrust angle to counter torque.",
"داخل الهيكل في مجرى هواء للتبريد؛ يربط البطارية بأسلاك المحرك الثلاثة.":"Inside the airframe in a cooling airflow; connects the battery to the motor’s three wires.",
"تحت الهيكل على منزلق: حرّكها أماماً أو خلفاً لضبط مركز الثقل.":"Under the airframe on a slider: move it forward or back to set the center of gravity.",
"قرب مركز الثقل وبعيداً عن المحرك والـ ESC، والسهم نحو الأمام.":"Near the center of gravity, away from the motor and ESC, arrow pointing forward.",
"داخل الهيكل بعيداً عن الكربون والمعادن، والهوائيات بزاوية 90° بينهما.":"Inside the airframe away from carbon and metal, antennas at 90° to each other.",
"في المقدمة، ثابتة ومعزولة عن الاهتزاز.":"At the nose, fixed and vibration-isolated.",
"تُركَّب أخيراً بعد التأكد من اتجاه المحرك؛ الجهة المنحنية للأمام.":"Fit last, after checking motor direction; curved side faces forward.",
"في أعلى الحقيبة بمقبض سهل الوصول، مطوية بإتقان وبمنع التشابك مع الجناح.":"At the top of the pack with an easy-reach handle, carefully folded and kept from tangling with the wing.",
"على طرف كل ذراع؛ اثنان CW واثنان CCW بالتبادل القطري.":"At the end of each arm; two CW and two CCW, diagonally alternating.",
"ينفرد من الحقيبة ويُقفل في المنتصف فوق الكتفين؛ باعه":"Unfolds from the pack and locks in the middle above the shoulders; span",
"م وطوله مطوياً ~":"m, folded length ~",
"م. الجهتان متماثلتان تماماً.":"m. Both sides are exactly symmetrical.",
"ذراعا الرفرفة تتصلان بعلبة تروس من المحرك.":"The two flapping arms connect to a gearbox from the motor.",
"في الحافة الخلفية للجناح لتحريك الجنيحات (Flaperons) للتحكم بالميلان والارتفاع.":"At the wing trailing edge to move the flaperons for roll and altitude control.",
"على عمود خلف القدمين وبمحاذاة مركز الثقل قدر الإمكان؛ يدفع للأمام وبعيداً عن الجسم.":"On a boom behind the feet, as close to the center-of-gravity line as possible; pushes forward and away from the body.",
"داخل الحقيبة قرب المحرك مع تبريد وسلك ثلاثي سميك إلى العمود.":"Inside the pack near the motor with cooling and a thick three-wire cable to the boom.",
"قرب مركز الثقل، بعيداً عن الـ ESC والمحرك، والسهم نحو الأمام.":"Near the center of gravity, away from the ESC and motor, arrow pointing forward.",
"في الجيب العلوي للحقيبة مع فيوز رئيسي ومفتاح قطع طوارئ بحبل بمتناول اليد، ومعزولة حرارياً عن ظهرك.":"In the top pocket of the pack with a main fuse and an emergency cut-off cord within reach, thermally insulated from your back.",
"ذراع كربون ينفرد من جانب الحقيبة بمحرك ومروحة رفع أفقية. اثنان يدوران CW واثنان CCW بالتبادل القطري.":"Carbon arm unfolding from the pack side with a horizontal lift motor and prop. Two spin CW and two CCW, diagonally alternating.",
"عند محور الدوار فوق الرأس مباشرة (محرك مباشر بلا علبة تروس) وعلى عمود كربون بتثبيت اهتزازي.":"At the rotor hub directly overhead (direct drive, no gearbox) on a carbon mast with vibration mounting.",
"على العمود في مجرى الهواء الهابط من الدوار ليتبرد، وبأقصر سلك ثلاثي ممكن إلى المحرك.":"On the mast in the rotor downwash for cooling, with the shortest possible three-wire cable to the motor.",
"ثلاثة سيرفوهات بزاوية 120° تحرّك قرص السواشبليت: صعود/هبوط جماعي، وميل أمامي وجانبي (Cyclic) للتحكم بالاتجاه.":"Three servos at 120° move the swashplate: collective up/down, and cyclic forward and side tilt for direction control.",
"عند قاعدة العمود قرب المفصل (أقل اهتزازاً)، والسهم نحو الأمام. هو الذي يثبّت الدوار ويمنع انقلابه.":"At the mast base near the joint (least vibration), arrow pointing forward. It stabilizes the rotor and prevents flipping.",
"يُركَّب أخيراً: 3 شفرات بقطر":"Fit last: 3 blades with diameter",
"م مع التأكد من اتجاه الدوران ومن عدم وجود أي جسم داخل دائرة الدوار.":"m, checking rotation direction and that nothing is inside the rotor circle.",
"داخل الحقيبة خلف الظهر بعيداً عن الحرارة، مع فيوز رئيسي ومفتاح قطع طوارئ بحبل بمتناول اليد.":"Inside the pack behind the back away from heat, with a main fuse and an emergency cut-off cord within reach.",
"وحدة تحكم صغيرة على الصدر وقبضتان بيديك: اليمنى للميل والاتجاه، واليسرى للارتفاع.":"A small control unit on the chest and two hand grips: right for tilt and direction, left for altitude.",
"في أعلى الحقيبة تحت العمود بمقبض سهل الوصول، مطوية بعيداً عن الدوار.":"At the top of the pack under the mast with an easy-reach handle, folded away from the rotor.",
"✅ اكتمل التركيب! اضغط «③ الاختبار» لتجربة الطيران.":"✅ Assembly complete! Tap “③ Test” to try flying.",
"الخطوة":"Step",
": اختر «":": pick “",
"» من الصندوق ثم المس مكانها المتوهج على الطائرة.":"” from the tray, then tap its glowing spot on the aircraft.",
"✅ اكتمل التركيب! انتقل إلى ③ الاختبار":"✅ Assembly complete! Go to ③ Test",
"⚠️ هذا مكان «":"⚠️ This is the spot for “",
"». اختر القطعة الصحيحة من الصندوق بالأسفل.":"”. Pick the correct part from the tray below.",
"⛔ لا يمكن تركيب «":"⛔ Cannot install “",
"» الآن؛ ركّب أولاً:":"” yet; install first:",
"هذا المكان مشغول. المس القطعة بدون اختيار شيء من الصندوق لفكّها.":"This spot is occupied. Tap the part with nothing selected in the tray to remove it.",
"⛔ فكّ «":"⛔ Remove “",
"» أولاً قبل فكّ «":"” first before removing “",
"تم فك «":"Removed “",
"⏹ إيقاف":"⏹ Stop",
"🤖 الآلة تُركّب «":"🤖 The machine is installing “",
"» في «":"” in “",
"🤖 تركيب آلي":"🤖 Auto assemble",
"🔧 ركّب الطائرة أولاً: يدوياً أو بالتركيب الآلي":"🔧 Assemble the aircraft first: manually or with auto assembly",
"🚁 اضغط ＋ للإقلاع عمودياً (+3 م لكل ضغطة)، 🛬 للهبوط، 🛌 للاستلقاء":"🚁 Press ＋ to take off vertically (+3 m per press), 🛬 to land, 🛌 to go prone",
"⚠️ في تصميمك أخطاء هندسية (راجع الفحوصات في ①): يمكنك التركيب لكن الاختبار قد يفشل":"⚠️ Your design has engineering errors (see checks in ①): you can assemble, but the test may fail",
"خلفية بعيدة":"Far chase",
"قريبة":"Near",
"أمامية":"Front",
"⛰️ منحدر 25م":"⛰️ 25 m slope",
"🏃 ركض":"🏃 Run",
"🚁 رفع: تشغيل":"🚁 Lift: on",
"🚁 رفع: إيقاف":"🚁 Lift: off",
"🔋 نفدت البطارية":"🔋 Battery empty",
"📡 فقدان الاتصال!":"📡 Signal lost!",
"💥 فُتحت المظلة متأخراً: الارتفاع غير كافٍ!":"💥 Parachute opened too late: not enough altitude!",
"🪂 هبوط ناجح بالمظلة":"🪂 Successful parachute landing",
"⚠️ انهيار الجناح (Stall)! اخفض الأنف وزد الدفع":"⚠️ Wing stall! Lower the nose and add power",
"💥 سقوط خطير! ← اهبط بنعومة (أقل من 3 م/ث رأسياً) أو افتح المظلة مبكراً":"💥 Dangerous fall! ← Land gently (under 3 m/s vertical) or open the parachute early",
"💥 تحطمت الطائرة! ← اهبط بنعومة وبسرعة منخفضة":"💥 The aircraft crashed! ← Land gently at low speed",
"⚠️ لا دفع! دوران حر ~7 م/ث: افتح المظلة 🪂":"⚠️ No thrust! Autorotation ~7 m/s: open the parachute 🪂",
"💥 سقوط خطير! اهبط بنعومة (أقل من 3 م/ث) بزر 🛬 أو افتح المظلة مبكراً":"💥 Dangerous fall! Land gently (under 3 m/s) with 🛬 or open the parachute early",
"💥 لمس الأرض مائلاً أو بسرعة أفقية عالية! ثبّت التحويم قبل الهبوط":"💥 Touched down tilted or with high horizontal speed! Stabilize the hover before landing",
"هدف":"Target",
"م":"m",
"تحويم يدوي":"Manual hover",
"🛌 استلقاء: وضع التقدم الأفقي (ميل أكبر وسرعة أعلى)":"🛌 Prone: forward flight mode (more tilt and higher speed)",
"🛌 استلقاء على الأرض: فُرد حامل الهبوط":"🛌 Prone on the ground: landing support deployed",
"🧍 وقوف: وضع الصعود والهبوط العمودي":"🧍 Upright: vertical takeoff and landing mode",
"⚓ تحويم آلي: ＋/－ تغيّر الارتفاع المستهدف ±3 م":"⚓ Auto hover: ＋/－ change target altitude by ±3 m",
"🎚️ تحكم يدوي: الثروتل بيدك (التحويم عند ~":"🎚️ Manual control: throttle is yours (hover at ~",
"🛬 هبوط آلي... وبعد اللمس اضغط 🛌 للاستلقاء":"🛬 Auto landing... after touchdown press 🛌 to go prone",
"استلقاء":"Prone",
"وقوف":"Upright",
"يدوي":"Manual",
"القطعة":"Part",
"العدد":"Qty",
"الوزن":"Weight",
"السعر":"Price",
"الإجمالي":"Total",
"الأسعار تقريبية وتختلف حسب المتجر والبلد. أضف أدوات التصنيع وشاحن LiPo إن لم تكن تملكهما.":"Prices are approximate and vary by store and country. Add building tools and a LiPo charger if you do not own them.",
"طيار بوزن":"A pilot weighing",
"كغ يطير مستلقياً بجناح قابل للطي داخل حقيبة الظهر، ومحرك ومروحة خلفية وبطارية داخل الحقيبة. الوزن الكلي":"kg flies prone with a folding wing in a backpack, with a motor, rear prop and battery inside the pack. Total weight",
"كغ، باع الجناح":"kg, wingspan",
"م ومساحته":"m and area",
"م²، وسرعة الانهيار":"m², stall speed",
"كم/س، وزمن الطيران المقدّر ~":"km/h, and estimated flight time ~",
"دقيقة. هذا نموذج تعليمي للمحاكاة: الطيران الحقيقي بمثل هذه المعدات يتطلب مدرباً وتراخيص وسنوات تدريب.":"minutes. This is an educational simulation model: real flight with such gear requires an instructor, licences and years of training.",
"الوزن الكلي: M = جسم":"Total weight: M = body",
"+ معدات":"+ gear",
"كغ، ومنه الوزن W = M·g =":"kg, so weight W = M·g =",
"نيوتن.":"N.",
"مساحة الجناح من سرعة الانهيار: S = 2W / (ρ·V²·CLmax) = 2×":"Wing area from stall speed: S = 2W / (ρ·V²·CLmax) = 2×",
"م²، والباع b = √(AR·S) = √(":"m², span b = √(AR·S) = √(",
"م.":"m.",
"جناحك الحالي: S =":"Your current wing: S =",
"م²، b =":"m², b =",
"م، AR = b²/S =":"m, AR = b²/S =",
"، تحميل الجناح = M/S =":", wing loading = M/S =",
"كغ/م².":"kg/m².",
"سرعة الانهيار: Vs = √(2W / (ρ·S·CLmax)) =":"Stall speed: Vs = √(2W / (ρ·S·CLmax)) =",
"كم/س). سرعة الطيران المريحة = 1.3×Vs =":"km/h). Comfortable flight speed = 1.3×Vs =",
"السحب: D = ½ρV²·S·(CD0 + k·CL²) مع k = 1/(π·e·AR) =":"Drag: D = ½ρV²·S·(CD0 + k·CL²) with k = 1/(π·e·AR) =",
"و CD0·S = CdA =":"and CD0·S = CdA =",
"م² (جسم + حقيبة + جناح). عند":"m² (body + pack + wing). At",
"م/ث: CL =":"m/s: CL =",
"والسحب D ≈":"and drag D ≈",
"أفضل نسبة انزلاق: L/D = 1/(2√(CD0·k)) =":"Best glide ratio: L/D = 1/(2√(CD0·k)) =",
". عند توقف المحرك من ارتفاع 100 م تنزلق ≈":". If the motor stops at 100 m altitude you glide ≈",
"م أفقياً.":"m horizontally.",
"الدفع الأقصى (نظرية الزخم): T = (η·P·√(2ρA))^(2/3) =":"Maximum thrust (momentum theory): T = (η·P·√(2ρA))^(2/3) =",
"نيوتن (":"N (",
"كغ دفع) لقدرة":"kg thrust) for power",
"kW ومروحة قطرها":"kW and a prop of diameter",
"م (A =":"m (A =",
"م²). نسبة الدفع/الوزن =":"m²). Thrust/weight ratio =",
"قدرة الطيران الأفقي: P = D·V/(ηp·ηm) =":"Level flight power: P = D·V/(ηp·ηm) =",
"الطاقة: E =":"Energy: E =",
"S × 3.7 فولت ×":"S × 3.7 V ×",
"أمبير·ساعة =":"Ah =",
"واط·ساعة (المستخدم 80% =":"Wh (80% used =",
"). زمن الطيران = E/P ≈":"). Flight time = E/P ≈",
"دقيقة، والمدى ≈":"minutes, range ≈",
"كم.":"km.",
"معدل الصعود = (T − D)·V / W = (":"Climb rate = (T − D)·V / W = (",
"م/ث. التيار الأقصى = P/V =":"m/s. Maximum current = P/V =",
"أمبير.":"A.",
"الرفع العمودي:":"Vertical lift:",
"مراوح بقطر":"rotors of diameter",
"م (مساحة القرص الكلية":"m (total disc area",
"م²). الدفع الأقصى T = (η·P·√(2ρA))^(2/3) =":"m²). Maximum thrust T = (η·P·√(2ρA))^(2/3) =",
"كغ) مقابل وزنك":"kg) versus your weight",
"نيوتن: نسبة":"N: ratio",
"(يلزم > 1.15 لصعود مريح).":"(needs > 1.15 for comfortable climb).",
"قدرة التحويم: P = W^1.5 / (η·√(2ρA)) =":"Hover power: P = W^1.5 / (η·√(2ρA)) =",
"kW، والتيار عند الذروة":"kW, peak current",
"أمبير، وزمن التحويم ≈":"A, and hover time ≈",
"دقيقة من البطارية الكاملة (80% مستخدمة). لذلك الرفع العمودي للإقلاع والهبوط فقط، ثم تنتقل للطيران بالجناح الذي يستهلك ~":"minutes from a full battery (80% used). So vertical lift is only for takeoff and landing, then you switch to wing flight which draws ~",
"الانتقال: تتلاشى مراوح الرفع تدريجياً من 0.5 إلى 1.1 من سرعة الانهيار (":"Transition: the lift rotors fade out gradually from 0.5 to 1.1 of stall speed (",
"م/ث) بينما يرتفع رفع الجناح L = ½ρV²·S·CL، وتتسلم المروحة الخلفية الدفع الأفقي.":"m/s) while wing lift L = ½ρV²·S·CL rises, and the rear prop takes over forward thrust.",
"كغ ← كتلة كلية":"kg ← total mass",
"كغ ← باع":"kg ← span",
"م ومساحة":"m and area",
"م² (سرعة انهيار":"m² (stall speed",
"م/ث)":"m/s)",
"التحضير: اطبع مخطط الحقيبة والجناح بالمقاس الحقيقي، وزّن كل قطعة وقارنها بالقائمة. اختبر المحرك والـ ESC والبطارية على طاولة اختبار مثبّتة بدون مروحة.":"Preparation: print the pack and wing plan at full size, weigh every part and compare with the list. Test the motor, ESC and battery on a fixed test bench without the prop.",
"الحقيبة والحزام: هيكل كربون/ألمنيوم خفيف بمبطّن ظهر وحزام صدر وخصر وساقين (Harness) مصمم لتحمل أحمال أكبر من 6 أضعاف وزنك. ضع الأثقال قرب مركز الثقل.":"Backpack and harness: a light carbon/aluminum frame with back padding and chest, waist and leg straps (harness) designed for loads above 6 times your weight. Place heavy items near the center of gravity.",
"الجناح (":"Wing (",
"م): هيكل عارضة كربون مزدوجة مع أضلاع فوم وغلاف خفيف، ينقسم لنصفين يُطويان داخل الحقيبة (طول مطوي ~":"m): double carbon spar structure with foam ribs and a light skin, split into two halves that fold into the pack (folded length ~",
"م). اضبط زاوية سقوط ~3° وارتفاع نهايات الجناحين (Dihedral) ~3° للثبات، ثم قفل مركزي مزدوج.":"m). Set ~3° incidence and ~3° dihedral for stability, then a double central lock.",
"ميكانيزم الرفرفة: ثبّت مفصلاً عند كل كتف وذراع رفرفة (كرنك) متصلاً بعلبة تروس بنسبة ~1:25 يحركها المحرك أو محرك مساعد، بتردد 1-3 هرتز وسعة ±20°. افحص التوازن الديناميكي واهتزاز الحقيبة قبل أي طيران، وأضف حداً ميكانيكياً لمنع تجاوز زاوية الرفرفة.":"Flapping mechanism: fit a hinge at each shoulder and a flapping arm (crank) connected to a ~1:25 gearbox driven by the motor or an auxiliary motor, at 1-3 Hz and ±20° amplitude. Check dynamic balance and pack vibration before any flight, and add a mechanical stop to limit the flapping angle.",
"قفل الجناح: استخدم قفلاً مركزياً مزدوجاً بمقبض طوارئ لفكّ الجناح بسرعة عند الحاجة.":"Wing lock: use a double central lock with an emergency handle to release the wing quickly when needed.",
"الجنيحات: ركّب":"Ailerons: fit",
"سيرفو عالي العزم (":"high-torque servos (",
") على الحافة الخلفية للتحكم بالميلان والارتفاع (Flaperons).":") on the trailing edge for roll and altitude control (flaperons).",
"المحرك والمروحة: ثبّت المحرك على عمود كربون خلف القدمين بحيث يكون محور الدفع قريباً من مركز الثقل. بين المروحة والقدمين مسافة آمنة (>0.3 م) ومروحة محاطة بحلقة حماية إن أمكن.":"Motor and prop: mount the motor on a carbon boom behind the feet so the thrust axis is close to the center of gravity. Keep a safe distance (>0.3 m) between prop and feet, with a prop guard ring if possible.",
"الكهرباء: وصّل البطارية (":"Electrics: connect the battery (",
") بالـ ESC عبر فيوز رئيسي وموصل QS8/XT90 ومفتاح قطع طوارئ بحبل يُسحب بالقبضة. ثبّت البطارية في جيب معزول حرارياً بعيداً عن ظهرك.":") to the ESC through a main fuse, a QS8/XT90 connector and an emergency cut-off switch with a cord pulled from the hand grip. Secure the battery in a thermally insulated pocket away from your back.",
"متحكم الطيران: ثبّته قرب مركز الثقل والسهم نحو الأمام، عاير الجيروسكوب، وفعّل وضع الثبات (Angle) وعتبة أمان للقدرة المنخفضة.":"Flight controller: mount it near the center of gravity with the arrow forward, calibrate the gyro, and enable angle mode and a low-power safety threshold.",
"المظلة الاحتياطية: اطوِ المظلة في جيبها العلوي مع مقبض سهل المنال. اختبر آلية الفتح على الأرض مراراً قبل أي طيران.":"Reserve parachute: fold it into its top pocket with an easy-reach handle. Test the opening mechanism on the ground repeatedly before any flight.",
"مركز الثقل: اضبط توزيع الأحمال بحيث تكون الحقيبة متوازنة عند التعليق من الحزام (انزلاق البطارية أماماً/خلفاً).":"Center of gravity: distribute loads so the pack hangs balanced from the harness (slide the battery forward/back).",
"الاختبارات: أرضية بدون مروحة، ثم اختبار دفع مربوط بحبل مع قياس التيار، ثم انزلاق بدون محرك من تل منخفض مع مدرب، ثم القدرة تدريجياً.":"Tests: ground test without the prop, then a tethered thrust test measuring current, then unpowered gliding from a low hill with an instructor, then power gradually.",
"مجموعة الرفع العمودي (":"Vertical lift assembly (",
"): ركّب أربعة أذرع كربون قابلة للطي على جانبي الحقيبة، في كل ذراع محرك ومروحة أفقية (اثنان CW واثنان CCW بالتبادل القطري). اجعل الأذرع متماثلة تماماً حول مركز الثقل واختبر كل محرك واتجاهه بدون مراوح، ثم وصّل الـ ESC الأربعة بلوحة توزيع قدرة بأسلاك سميكة وبمتحكم الطيران لمعايرة وضع التحويم (Angle/Alt-hold).":"): fit four folding carbon arms on the pack sides, each with a motor and a horizontal prop (two CW and two CCW, diagonally alternating). Keep the arms perfectly symmetrical about the center of gravity and test each motor and its direction without props, then wire the four ESCs to a power distribution board with thick cables and to the flight controller to calibrate hover mode (Angle/Alt-hold).",
"مكواة لحام قوية ولاحم بالقصدير للأسلاك السميكة":"Powerful soldering iron and solder for thick wires",
"كمّاشة ضغط موصلات وقاطع أسلاك ثقيل":"Connector crimping pliers and heavy wire cutter",
"ميزان رقمي ومقياس دفع (Thrust stand)":"Digital scale and thrust stand",
"ملتيميتر وأمبيرمتر بكماشة (Clamp meter)":"Multimeter and clamp meter",
"مفاتيح سداسية ولوكتايت":"Hex keys and Loctite",
"ماكينة خياطة صناعية لتصنيع الحزام والجيوب":"Industrial sewing machine for the harness and pockets",
"شاحن بطاريات بالتوازن + حقيبة LiPo مقاومة للنار":"Balance battery charger + fireproof LiPo bag",
"طفاية حريق مناسبة للبطاريات بجوار منطقة الشحن":"Battery-rated fire extinguisher next to the charging area",
"هذا تصميم تعليمي ومحاكاة. لا تبنِ ولا تطر بمعدات حقيقية دون مدرب مرخّص وتدريب كافٍ وتصاريح الطيران المحلية.":"This is an educational design and simulation. Do not build or fly real gear without a licensed instructor, adequate training and local flight permits.",
"المظلة الاحتياطية إلزامية: ارتفاع الفتح الآمن":"The reserve parachute is mandatory: safe opening altitude is at least",
"م على الأقل. تدرّب على فتحها قبل الطيران.":"m. Practice opening it before flying.",
"مفتاح قطع الطوارئ بمتناول اليد دائماً، وحماية للمروحة حتى لا تقترب منها الأطراف أو الأحزمة.":"Emergency cut-off switch always within reach, and prop protection so limbs or straps cannot get near it.",
"بطاريات":"High-capacity",
"عالية السعة خطرة: اشحنها داخل كيس/صندوق مقاوم للنار ولا تتركها دون مراقبة، ولا تنزل عن":"batteries are dangerous: charge them in a fireproof bag/box, never leave them unattended, and do not go below",
"فولت لكل خلية (":"V per cell (",
"فولت للحزمة).":"V for the pack).",
"ارتدِ خوذة ودرعاً للظهر وملابس واقية، وتدرّب فوق أرض عشبية أو ماء بوجود فريق إنقاذ.":"Wear a helmet, back protector and protective clothing, and train over grass or water with a rescue team present.",
"وزن المعدات النهائي يطابق القائمة (±5%) والحقيبة متزنة عند التعليق.":"Final gear weight matches the list (±5%) and the pack hangs balanced.",
"اتجاه دوران المروحة صحيح والدفع باتجاه الأمام، واختبار مفتاح القطع.":"Prop rotation direction is correct with thrust forward, and the cut-off switch is tested.",
"اختبار الدفع المربوط: الدفع ≥":"Tethered thrust test: thrust ≥",
"كغ والتيار ≤":"kg and current ≤",
"اختبار انفتاح المظلة وآلية فك الجناح بسهولة عند الطوارئ.":"Test parachute opening and easy wing release in emergencies.",
"أول طيران بالمحاكاة: ركض أو منحدر، ثم ثروتل 60-70% وارفع الأنف تدريجياً، وتدرب على تعطل المحرك وفتح المظلة.":"First simulated flight: run or slope, then 60-70% throttle and raise the nose gradually; practice motor failure and parachute opening.",
"اختبار التحويم المربوط بحبال على ارتفاع أقل من متر مع فريق مساعد: أبقِ الثروتل عند ~":"Tethered hover test with ropes below one meter with a helper team: keep throttle at ~",
"% للتحويم، وتحقق من عدم ميل الجسم أو اهتزاز الأذرع، ثم افصل الاتصال تدريجياً.":"% for hover, check that the body does not tilt and the arms do not vibrate, then release the tether gradually.",
"رجل بوزن":"A man weighing",
"كغ يقف أسفل دوار واحد (":"kg stands under a single rotor (",
"م) على عمود مفصلي مثبّت بحقيبة الظهر. الدوار يرفعه عمودياً ويحوم به، ويميل عبر سواشبليت للتحكم بالاتجاه، وعند الضغط على «استلقاء» يدور الجسم حول المفصل حتى يصبح أفقياً تحت الدوار الذي يبقى أفقياً فوقه. الوزن الكلي":"m) on a hinged mast fixed to a backpack. The rotor lifts and hovers him vertically and tilts via a swashplate for direction control; pressing “Prone” rotates the body about the hinge until horizontal under the rotor, which stays level above. Total weight",
"كغ والدفع الأقصى":"kg, maximum thrust",
"كغ وزمن التحويم ~":"kg and hover time ~",
"د.":"min.",
"كغ، ومنه W = M·g =":"kg, so W = M·g =",
"مساحة قرص الدوار: A = π·D²/4 = π×":"Rotor disc area: A = π·D²/4 = π×",
"م². حمل القرص = W/A =":"m². Disc loading = W/A =",
"نيوتن/م².":"N/m².",
"سرعة الهواء الهابط عند التحويم (نظرية الزخم): vi = √(W / (2ρA)) =":"Downwash speed in hover (momentum theory): vi = √(W / (2ρA)) =",
"م/ث، وهي سبب العصف تحتك وضرورة الابتعاد عن الأشخاص.":"m/s; this causes the blast below you, so keep away from people.",
"). كلما كبر القطر انخفضت القدرة اللازمة: P ∝ 1/D.":"). The larger the diameter, the less power is needed: P ∝ 1/D.",
"الدفع الأقصى: T = (η·P·√(2ρA))^(2/3) =":"Maximum thrust: T = (η·P·√(2ρA))^(2/3) =",
"kW. نسبة الدفع/الوزن =":"kW. Thrust/weight ratio =",
"الثروتل عند التحويم ≈ W/Tmax =":"Hover throttle ≈ W/Tmax =",
"%. معدل الصعود التقريبي = (Pmax − Pتحويم)·ηp·ηm / W =":"%. Approximate climb rate = (Pmax − Phover)·ηp·ηm / W =",
"Wh (المستخدم 80% =":"Wh (80% used =",
"). زمن التحويم = E/P ≈":"). Hover time = E/P ≈",
"دقيقة. التيار الأقصى = P/V ≈":"minutes. Maximum current = P/V ≈",
"التقدم للأمام: بميل الدوار زاوية θ تصبح تسارع أفقي a ≈ g·tanθ، والدفع المطلوب T = W/cosθ، فيزيد الاستهلاك مع الميل. مقاومة جسم واقف CdA ≈ 0.9 م² مقابل ≈ 0.25 م² مستلقياً، لذلك يصل في المحاكاة إلى ~9 م/ث واقفاً و~23 م/ث مستلقياً.":"Forward flight: tilting the rotor by angle θ gives horizontal acceleration a ≈ g·tanθ with required thrust T = W/cosθ, so consumption rises with tilt. Upright body drag CdA ≈ 0.9 m² versus ≈ 0.25 m² prone, so in the simulation it reaches ~9 m/s upright and ~23 m/s prone.",
"الحزام: حزام صدر وخصر وساقين (Harness) من نوع المظلات بحمل أكبر من 6 أضعاف وزنك، متصل بصفيحة ظهر صلبة.":"Harness: parachute-style chest, waist and leg harness rated above 6 times your weight, attached to a rigid back plate.",
"المفصل: محور أفقي بقطر ≥ 16 مم عند أعلى الحقيبة بين الكتفين، يسمح بدوران الجسم 90° للأمام مع بقاء العمود عمودياً، مع قفل ميكانيكي في وضعي الوقوف والاستلقاء ومحرك خطي أو يدوي لتغيير الوضعية على الأرض.":"Hinge: a horizontal shaft ≥ 16 mm at the top of the pack between the shoulders, letting the body rotate 90° forward while the mast stays vertical, with a mechanical lock in upright and prone positions and a linear or manual drive to change posture on the ground.",
"العمود: أنبوب كربون تلسكوبي بطول":"Mast: telescopic carbon tube of length",
"م فوق المفصل، بحيث يبقى الدوار أعلى من رأسك بما لا يقل عن 0.5 م حتى مع الميل.":"m above the hinge, so the rotor stays at least 0.5 m above your head even when tilted.",
"الدوار والمحرك: ثبّت المحرك (":"Rotor and motor: mount the motor (",
") على رأس العمود بمحور رأسي مباشر، وركّب دواراً بقطر":") at the mast top on a direct vertical axis, and fit a rotor of diameter",
"م (":"m (",
") بثلاث شفرات متوازنة ديناميكياً. وازن الشفرات على ميزان قبل التركيب.":") with three dynamically balanced blades. Balance the blades on a balancer before fitting.",
"السواشبليت: ركّب ثلاثة سيرفو عالية العزم (":"Swashplate: fit three high-torque servos (",
") بزاوية 120° حول العمود لتحريك قرص الميل (جماعي + دوري).":") at 120° around the mast to move the swashplate (collective + cyclic).",
") داخل الحقيبة بالـ ESC عبر فيوز رئيسي وموصل QS8/XT90 ومفتاح قطع طوارئ بحبل بمتناول اليد.":") inside the pack to the ESC through a main fuse, a QS8/XT90 connector and an emergency cut-off cord within reach.",
"متحكم الطيران: ثبّته عند قاعدة العمود والسهم نحو الأمام، عاير الجيروسكوب والمسرّع، فعّل وضع الثبات وحفظ الارتفاع.":"Flight controller: mount it at the mast base with the arrow forward, calibrate the gyro and accelerometer, and enable angle mode and altitude hold.",
"المظلة: اطوِ المظلة في أعلى الحقيبة بعيداً عن مسار الدوار مع مقبض سهل المنال. المظلة إلزامية لأن تعطل الدوار لا يوفر هبوطاً آمناً.":"Parachute: fold it at the top of the pack away from the rotor path with an easy-reach handle. The parachute is mandatory because rotor failure offers no safe landing.",
"حامل الهبوط: مزلقان كربونيان يُفردان عند الاستلقاء ليحملا الجسم على بعد ~25 سم من الأرض.":"Landing support: two carbon skids that deploy when prone to hold the body ~25 cm off the ground.",
"الاختبارات: أرضية بدون دوار، ثم دفع مربوط بحبال وقياس التيار، ثم تحويم مربوط على ارتفاع أقل من متر بفريق مساعد، وبعدها فقط ارتفاعات أعلى.":"Tests: ground test without the rotor, then tethered thrust with current measurement, then tethered hover below one meter with a helper team, and only then higher altitudes.",
"مكواة لحام قوية ولاحم للأسلاك السميكة":"Powerful soldering iron and solder for thick wires",
"ملتيميتر وأمبيرمتر بكماشة":"Multimeter and clamp meter",
"مفاتيح سداس وعزم (Torque) وغراء قفل الأسنان":"Hex and torque wrenches and thread locker",
"ميزان موازنة للشفرات":"Blade balancer",
"الدوار فوق رأسك قاتل عند الاصطدام: لا تقترب من أشياء أو أشخاص داخل دائرة بقطر":"The rotor above your head is lethal on contact: stay away from objects or people within a circle of diameter",
"م، وركّب حلقة حماية للأطراف إن أمكن.":"m, and fit a tip guard ring if possible.",
"م على الأقل، وتدرب على فتحها قبل الطيران.":"m at least, and practice opening it before flying.",
"عالية السعة خطرة: اشحنها داخل كيس/صندوق مقاوم للنار ولا تتركها دون مراقبة.":"high-capacity batteries are dangerous: charge them in a fireproof bag/box and never leave them unattended.",
"ارتدِ خوذة ودرعاً للظهر وملابس واقية، وتدرّب فوق أرض عشبية بوجود فريق إنقاذ.":"Wear a helmet, back protector and protective clothing, and train over grass with a rescue team present.",
"وزن المعدات النهائي يطابق القائمة (±5%) والجسم متزن عند التعليق من المفصل.":"Final gear weight matches the list (±5%) and the body hangs balanced from the hinge.",
"اتجاه دوران الدوار صحيح وكل سيرفو يتحرك في الاتجاه الصحيح، واختبار مفتاح القطع.":"Rotor rotation direction is correct, every servo moves the right way, and the cut-off switch is tested.",
"اختبار قفل المفصل في وضعي الوقوف والاستلقاء وانفتاح حامل الهبوط، وانفتاح المظلة.":"Test hinge lock in upright and prone positions, landing support deployment and parachute opening.",
"أول طيران بالمحاكاة: اضغط ＋ للإقلاع العمودي، ثبّت التحويم، ثم 🛬 للهبوط و🛌 للاستلقاء، وتدرّب على تعطل المحرك وفتح المظلة.":"First simulated flight: press ＋ for vertical takeoff, stabilize the hover, then 🛬 to land and 🛌 to go prone; practice motor failure and parachute opening.",
"كوادكوبتر بأربع محركات: ترتفع بقوة الدفع فقط (TWR =":"Four-motor quadcopter: lifts by thrust alone (TWR =",
") ويتولى متحكم الطيران الثبات. الوزن":") and the flight controller handles stability. Weight",
"g وزمن الطيران المقدر ~":"g and estimated flight time ~",
"دقيقة.":"minutes.",
"جناح طائر بلا ذيل: التحكم بسيرفوهين (Elevons).":"Tailless flying wing: controlled by two servos (elevons).",
"طائرة بجناح وذيل:":"Plane with wing and tail:",
"g، سرعة الانهيار ~":"g, stall speed ~",
"km/h، وزمن الطيران ~":"km/h, flight time ~",
"مكواة لحام + قصدير + فلكس":"Soldering iron + solder + flux",
"مسدس غراء حراري وغراء سيانو (CA) ومنشط":"Hot glue gun, CA glue and activator",
"سكين هوايات (X-Acto) وقاعدة قص":"Hobby knife (X-Acto) and cutting mat",
"مفكات سداسية وفيليبس":"Hex and Phillips screwdrivers",
"ملتيميتر لفحص التوصيلات":"Multimeter to check connections",
"ميزان رقمي دقيق (0.1g)":"Precise digital scale (0.1 g)",
"شاحن LiPo متوازن + كيس أمان للبطاريات":"LiPo balance charger + battery safety bag",
"أنبوب انكماش حراري وأربطة كيبل":"Heat-shrink tubing and cable ties",
"شريط لاصق قوي (تيسا/فيلامنت) للمفصلات":"Strong tape (filament) for hinges",
"التحضير: اطبع/ارسم المخطط بالمقاس الحقيقي، ووزّن كل قطعة وسجّل الأوزان وقارنها بالقائمة. اختبر المحرك والـ ESC والمستقبل على الطاولة قبل أي تركيب.":"Preparation: print/draw the plan at full size, weigh every part, record the weights and compare with the list. Test motor, ESC and receiver on the bench before any installation.",
"الإطار: اربط الأذرع الأربعة بالصفيحة المركزية بمسامير مع Loctite أزرق. تأكد أن المسافة بين المحركات متساوية والإطار مستوٍ بلا التواء.":"Frame: screw the four arms to the center plate with blue Loctite. Make sure motor spacing is equal and the frame is flat without twist.",
"المحركات: ثبّت 4 محركات على أطراف الأذرع بمسامير قصيرة (لا تلمس اللفائف الداخلية). حدد اتجاه الدوران: اثنان CW واثنان CCW بالتبادل القطري.":"Motors: mount 4 motors at the arm ends with short screws (not touching the inner windings). Set rotation direction: two CW and two CCW, diagonally alternating.",
"اللحام: لحّم أسلاك كل محرك بالـ ESC (3 أسلاك، ويمكن تبديل أي سلكين لعكس الاتجاه). لحّم مدخل البطارية XT60 بلوحة التوزيع. غلّف كل وصلة بأنبوب انكماش.":"Soldering: solder each motor’s wires to its ESC (3 wires; swap any two to reverse direction). Solder the XT60 battery lead to the distribution board. Cover every joint with heat shrink.",
"متحكم الطيران: ثبّته في مركز الإطار على وسائد اهتزاز (foam) والسهم نحو الأمام. وصّل إشارات الـ ESC الأربعة بالترتيب الصحيح حسب مخطط البرنامج (Betaflight/ArduPilot).":"Flight controller: mount it at the frame center on foam vibration pads with the arrow forward. Connect the four ESC signals in the correct order per the software diagram (Betaflight/ArduPilot).",
"الهيكل والجناح: قص الجناح من الفوم (EPP أو EPS) بالمقطع المطلوب وقوّه بعارضة كربون طولية بقطر 6مم داخل الجناح، ثم الصق الهيكل المركزي. الجناح الطائر يحتاج انحناء/تواء خفيف (washout) عند الأطراف للثبات.":"Airframe and wing: cut the wing from foam (EPP or EPS) to the required airfoil and reinforce it with a 6 mm carbon spar, then glue the center body. A flying wing needs slight washout at the tips for stability.",
"الهيكل: قص الأجزاء من الفوم أو البلسا ثم اغراء أجزاء الهيكل. اترك مكاناً للبطارية في المقدمة لضبط التوازن، وغطّ الحواف بشريط لتقوية الصدمات.":"Airframe: cut the parts from foam or balsa and glue the fuselage. Leave room for the battery at the nose for balance, and tape the edges to resist impacts.",
"الجناح: ثبّته بزاوية سقوط (incidence) موجبة ~2° وزاوية ميل للأعلى (dihedral) ~2-3° لثبات الميلان. للجناح الكبير ركّب عارضة كربون (spar) طولية وأعد التحقق من التماثل بين الجهتين.":"Wing: fit it with ~2° positive incidence and ~2-3° dihedral for roll stability. For a large wing add a carbon spar and recheck symmetry on both sides.",
"الذيل: ثبّت المثبت الأفقي (Stabilizer) مستوياً وعمودياً على الزعنفة. اربط المصعد والدفة بمفصلات شريط لاصق على الجهة العليا والسفلى ثم تحقق من الحركة الحرة بلا احتكاك.":"Tail: fit the stabilizer level and perpendicular to the fin. Hinge the elevator and rudder with tape on top and bottom, then check free movement without friction.",
"المحرك: ثبّت الحامل (motor mount) على مقدمة الهيكل مع زاوية دفع لأسفل ~2° ولليمين ~2° لمقاومة عزم الدوران. استخدم Loctite وراقب أن لا تلمس البراغي لفائف المحرك.":"Motor: fix the motor mount to the nose with ~2° down and ~2° right thrust to counter torque. Use Loctite and make sure screws do not touch the windings.",
"الـ ESC والبطارية: لحّم موصلات bullet 3.5mm بين المحرك والـ ESC، وXT60 بين الـ ESC والبطارية. ثبّت الـ ESC في مجرى هواء للتبريد. صل سلك BEC/الإشارة بقناة الثروتل في المستقبل.":"ESC and battery: solder 3.5 mm bullet connectors between motor and ESC, and XT60 between ESC and battery. Mount the ESC in a cooling airflow. Connect the BEC/signal lead to the receiver throttle channel.",
"السيرفو: ركّب":"Servos: fit",
"سيرفو ووصّل كل منها بسطح التحكم بقضيب (pushrod) مع clevis. اجعل الذراع عند الحياد 90° والسطح مستوياً، ثم اضبط التقييد (end points) وعكس الاتجاه في جهاز التحكم.":"servos and link each to its control surface with a pushrod and clevis. Center the arm at 90° with the surface level, then set end points and reversing on the transmitter.",
"متحكم الطيران (":"Flight controller (",
"): ثبّته بعيداً عن المحرك والـ ESC (مصدر ضجيج)، السهم نحو الأمام. أجرِ معايرة الجيروسكوب على سطح مستوٍ، واضبط أوضاع الطيران (Stabilize/Angle)":"): mount it away from the motor and ESC (noise sources), arrow forward. Calibrate the gyro on a level surface and set flight modes (Stabilize/Angle)",
"، وفعّل RTH بعد انتظار تثبيت أقمار GPS 8+.":", and enable RTH after waiting for a lock on 8+ GPS satellites.",
"المستقبل والتحكم: اربط (Bind) المستقبل بالجهاز، واضبط الـ Failsafe بحيث يقطع الثروتل أو يعيد للمنزل عند فقدان الإشارة. ثبّت الهوائيات بعيداً عن الكربون والمعادن وبزاوية 90° بينهما.":"Receiver and control: bind the receiver to the transmitter and set the failsafe to cut throttle or return home on signal loss. Keep antennas away from carbon and metal, at 90° to each other.",
"ثبّت الكاميرا في المقدمة وتأكد أنها لا تغيّر التوازن.":"Mount the camera at the nose and make sure it does not change the balance.",
"مركز الثقل (CG): اضبط البطارية أمامية/خلفية حتى تتوازن الطائرة بإصبعين على ~25-33% من وتر الجناح (قياس من الحافة الأمامية). الطائرة المائلة للأنف قليلاً أسلم من الذيلية الثقل.":"Center of gravity (CG): move the battery forward/back until the plane balances on two fingers at ~25-33% of wing chord (from the leading edge). Slightly nose-heavy is safer than tail-heavy.",
"المراوح: وازن المروحة (Prop balancer) وركّبها في الآخر فقط، بعد اختبار الدوران. تأكد أن الجهة المنحنية متجهة للأمام ومحكمة الشد.":"Props: balance the prop and fit it last, only after the spin test. Make sure the curved side faces forward and it is tight.",
"الاختبارات الأرضية (انظر القائمة بالأسفل) ثم أول طيران في طقس هادئ.":"Ground tests (see the list below), then the first flight in calm weather.",
"لا توصّل البطارية والمروحة مركّبة أثناء التجارب على الطاولة.":"Do not connect the battery with the prop fitted during bench tests.",
": اشحنها داخل كيس أمان، لا تتركها تُشحن دون مراقبة، ولا تفرغها أقل من":": charge them in a safety bag, never charge unattended, and do not discharge below",
"V لكل خلية (":"V per cell (",
"S: لا تنزل عن ~":"S: do not go below ~",
"ارتدِ نظارات واقية عند اللحام واختبار المحرك، وابعد الأيدي عن مستوى المروحة.":"Wear safety glasses when soldering and testing the motor, and keep hands out of the prop plane.",
"تحقق من قوانين الطيران المحلية ومتطلبات التسجيل، وطِر بعيداً عن المطارات والتجمعات والمباني.":"Check local flight laws and registration requirements, and fly away from airports, crowds and buildings.",
"وزن الطائرة النهائي يطابق الحساب (±5%) ومركز الثقل في موضعه.":"Final aircraft weight matches the calculation (±5%) and the center of gravity is in place.",
"اتجاه كل سطح تحكم صحيح (ميل العصا يميناً = الجناح الأيمن لأسفل).":"Every control surface moves the right way (stick right = right aileron down).",
"المحرك يدور بالاتجاه الصحيح وبلا اهتزاز.":"Motor spins the right way without vibration.",
"اختبار المدى: سر 30 خطوة والهوائي منخفض والإشارة ثابتة.":"Range test: walk 30 paces with the antenna low and a steady signal.",
"اختبار الـ Failsafe: أطفئ جهاز التحكم وتأكد من استجابة الطائرة كما تم ضبطها.":"Failsafe test: switch off the transmitter and confirm the plane responds as configured.",
"أول طيران:":"First flight:",
"تحويم على ارتفاع 1م لدقيقة، ثم زد تدريجياً.":"hover at 1 m for a minute, then increase gradually.",
"إقلاع بالتوجه عكس الريح، ثروتل 70%، صعود تدريجي، واضبط الـ trim ثم اهبط بعد 2-3 دقائق.":"take off into the wind at 70% throttle, climb gradually, adjust trim, then land after 2-3 minutes.",
"🔧 خطوات التصنيع":"🔧 Build steps",
"📐 الحسابات الرياضية":"📐 Calculations",
"📏 باع الجناح الموصى به حسب الوزن":"📏 Recommended wingspan by weight",
"💡 نصائح المهندس":"💡 Engineer’s tips",
"🧰 الأدوات المطلوبة":"🧰 Required tools",
"🦺 السلامة":"🦺 Safety",
"✅ قائمة الفحص قبل الطيران":"✅ Pre-flight checklist",
"⛰️ إقلاع من منحدر ارتفاعه 25 م":"⛰️ Takeoff from a 25 m slope",
"🏃 إقلاع بالركض (حتى 9 م/ث)":"🏃 Running takeoff (up to 9 m/s)",
"⛔ لا توجد مظلة احتياطية في تصميمك!":"⛔ Your design has no reserve parachute!",
"أنت على الأرض بالفعل":"You are already on the ground",
"⚠️ ارتفاع منخفض: الحد الآمن لفتح هذه المظلة":"⚠️ Low altitude: the safe limit for this parachute is",
"م، قد لا تنفتح بالكامل":"m, it may not open fully",
"🪂 فُتحت المظلة":"🪂 Parachute opened",
"🚁 مراوح الرفع تعمل: الثروتل = الرفع العمودي، واخفض الأنف للتقدم":"🚁 Lift rotors on: throttle = vertical lift; lower the nose to move forward",
"مراوح الرفع متوقفة: طيران بالجناح والمروحة الخلفية فقط":"Lift rotors off: flying on wing and rear prop only",
"🎥 كاميرا":"🎥 Camera",
"⛔ تعطل المحرك! انزلق نحو منطقة هبوط أو افتح المظلة":"⛔ Motor failure! Glide to a landing area or open the parachute",
"✅ عاد المحرك للعمل":"✅ Motor is running again",
"خاصية AI تعمل داخل التطبيق فقط. يمكنك استخدام زر الدليل المحلي.":"AI only works inside the app. You can use the local guide button.",
"جاري التصميم وكتابة دليل التصنيع...":"Designing and writing the build guide...",
"أنت مهندس طيران ومعلم للمبتدئين. المستخدم يطلب: \"":"You are a flight engineer and a teacher for beginners. The user asks: \"",
"\". اختر أفضل قطع للطائرة، واشرح لماذا، واكتب خطوات تصنيع واقعية ونصائح.":"\". Choose the best aircraft parts, explain why, and write realistic build steps and tips. Answer in English.",
"الخيارات المتاحة (استخدم المفاتيح الإنجليزية فقط):":"Available options (use the English keys only):",
"- frame: plane, wing, cargo, quad, human, hover (رجل واقف بمروحة علوية واحدة وطيران عمودي ثم استلقاء: لا يستخدم wing/tail/vtol؛ المروحة prop من hr18,hr24,hr30 والمحرك والـ ESC والبطارية والمظلة من مفاتيح الإنسان؛ أضف حقل body)":"- frame: plane, wing, cargo, quad, human, hover (standing man with a single overhead rotor, vertical flight then prone: does not use wing/tail/vtol; prop from hr18,hr24,hr30, and motor, ESC, battery and parachute from the human keys; add a body field)",
"- wing: trainer, glider, sport, big (تُهمل للكوادكوبتر)":"- wing: trainer, glider, sport, big (ignored for quadcopter)",
"- battery (عدد الخلايا S بين قوسين): 1s(1), 2s(2), 2s22(2), 3s(3), 3s22(3), 3s30(3), 3sli(3 Li-ion تيار ضعيف), 4s(4), 4s15r(4 سباق), 4s33(4), 4s50(4), 4sli(4 Li-ion تيار ضعيف), 6s(6), 6s80(6), 3s13r(3 سباق), 4s13r(4 سباق 100C), 4s22r(4), 4s40(4), 6s13r(6 سباق), 6s30(6), 6s10k(6 ثقيلة), 4s80(4 سعة كبيرة), 6s16k(6 سعة كبيرة), 6s22k(6 سعة كبيرة وتفريغ عالٍ)":"- battery (cell count S in parentheses): 1s(1), 2s(2), 2s22(2), 3s(3), 3s22(3), 3s30(3), 3sli(3 Li-ion low current), 4s(4), 4s15r(4 racing), 4s33(4), 4s50(4), 4sli(4 Li-ion low current), 6s(6), 6s80(6), 3s13r(3 racing), 4s13r(4 racing 100C), 4s22r(4), 4s40(4), 6s13r(6 racing), 6s30(6), 6s10k(6 heavy), 4s80(4 large capacity), 6s16k(6 large capacity), 6s22k(6 large capacity and high discharge)",
"- motor (الخلايا المسموحة): micro(1-2), small(2-3), sport(3-4), medium(3-4), high(3-5), large(4-6), xl(5-6), xxl(6), q1806(3-4), q2205(3-4), q2306(4-6), q2810(4-6), q4108(4-6) [الأخيرة 5 مخصصة للدرونات]":"- motor (allowed cells): micro(1-2), small(2-3), sport(3-4), medium(3-4), high(3-5), large(4-6), xl(5-6), xxl(6), q1806(3-4), q2205(3-4), q2306(4-6), q2810(4-6), q4108(4-6) [the last 5 are for drones]",
"- لو اخترت frame=human (إنسان بجناح بالحقيبة) استخدم هذه المفاتيح بدل القوائم السابقة للجناح والمحرك والمروحة وESC والبطارية، وأضف حقل body على مستوى JSON بوزن الشخص بالكغ كرقم: wing: auto (ثابت),flap (مرفرف, أثقل وأقل كفاءة),hw3,hw4,hw5,hw6,hw8 | motor: hm6,hm12,hm20,hm30 | prop: hp08,hp10,hp12,hp15 | esc: he150,he200,he300,he400,he500 | battery: hb1,hb2,hb3,hb4,hb5,hb6,hb7,hb8 (تفريغ عالٍ للرفع العمودي),hb9,hb10 (14S 30Ah سعة كبيرة),hb11 (18S 30Ah) | chute: basic,ballistic (إلزامية) | vtol: none,vt0,vt1,vt2 (رفع عمودي: vt2 لوزن كلي حتى ~130 كغ مع hb8) | servo,fc,rc,cam كما هي. يجب أن تكون سرعة الانهيار أقل من 13 م/ث، والدفع أكبر من 0.35 من الوزن الكلي، والـ ESC أكبر من التيار الأقصى بـ 15%.":"- If you choose frame=human (human with backpack wing) use these keys instead of the wing, motor, prop, ESC and battery lists above, and add a top-level JSON field body with the person’s weight in kg as a number: wing: auto (fixed),flap (flapping, heavier and less efficient),hw3,hw4,hw5,hw6,hw8 | motor: hm6,hm12,hm20,hm30 | prop: hp08,hp10,hp12,hp15 | esc: he150,he200,he300,he400,he500 | battery: hb1,hb2,hb3,hb4,hb5,hb6,hb7,hb8 (high discharge for vertical lift),hb9,hb10 (14S 30Ah large capacity),hb11 (18S 30Ah) | chute: basic,ballistic (mandatory) | vtol: none,vt0,vt1,vt2 (vertical lift: vt2 for total weight up to ~130 kg with hb8) | servo,fc,rc,cam unchanged. Stall speed must be below 13 m/s, thrust above 0.35 of total weight, and ESC 15% above maximum current.",
"قواعد: ESC أكبر من تيار المحرك بـ20%، والبطارية تتحمل التيار، وعدد خلايا البطارية ضمن المسموح للمحرك، وTWR للطائرة ≥ 0.5 وللكوادكوبتر ≥ 1.5.":"Rules: ESC 20% above motor current, battery must handle the current, battery cell count within the motor’s allowed range, and TWR ≥ 0.5 for planes and ≥ 1.5 for quadcopters.",
"أعد JSON فقط بدون markdown أو أي كلام إضافي بهذا الشكل:":"Return JSON only, without markdown or any extra text, in this shape:",
"\"explanation\":\"شرح بسيط لسطرين\",\"steps\":[\"الخطوة 1...\",\"الخطوة 2...\"],\"tips\":[\"نصيحة 1\",\"نصيحة 2\"]}":"\"explanation\":\"simple two-line explanation\",\"steps\":[\"Step 1...\",\"Step 2...\"],\"tips\":[\"Tip 1\",\"Tip 2\"]}",
"خطأ:":"Error:",
"تم تجهيز الطائرة ودليل التصنيع!":"The aircraft and build guide are ready!",
"تعذّر فهم رد AI، عرضنا الدليل المحلي.":"Could not understand the AI reply; showing the local guide.",
"مختبر هندسة الطيران":"Flight Engineering Lab",
"① اختيار القطع":"① Pick parts",
"② التركيب":"② Assemble",
"③ الاختبار":"③ Test",
"📘 الدليل":"📘 Guide",
"📋 القائمة":"📋 List",
"↺ إعادة":"↺ Reset",
"🪂 مظلة":"🪂 Chute",
"⛔ تعطل المحرك":"⛔ Motor fail",
"تحويم آلي":"Auto hover",
"هبوط":"Land",
"↺ فك الكل":"↺ Remove all",
"القطع":"Parts",
"السرعة:":"Speed:",
"الارتفاع:":"Altitude:",
"البعد:":"Distance:",
"الوزن:":"Weight:",
"الدفع:":"Thrust:",
"تحميل الجناح:":"Wing loading:",
"سرعة الانهيار:":"Stall speed:",
"باع الجناح:":"Wingspan:",
"انزلاق L/D:":"Glide L/D:",
"قدرة الذروة:":"Peak power:",
"معدل الصعود:":"Climb rate:",
"دفع الرفع:":"Lift thrust:",
"زمن التحويم:":"Hover time:",
"د":"min",
"قطر الدوار:":"Rotor dia.:",
"قدرة التحويم:":"Hover power:",
"ثروتل التحويم:":"Hover throttle:",
"الوضعية:":"Posture:",
"الارتفاع المستهدف:":"Target altitude:",
"البطارية:":"Battery:",
"زمن الطيران:":"Flight time:",
"المدى:":"Range:",
"كم":"km",
"التكلفة:":"Cost:",
"✨ مهندس الطيران AI":"✨ AI Flight Engineer",
"📘 دليل تصنيع الطائرة":"📘 Aircraft build guide",
"فهمت!":"Got it!",
"📋 قائمة القطع والتكلفة":"📋 Parts list and cost",
"إغلاق":"Close",
"مثال: طائرة للمبتدئين تطير 15 دقيقة":"e.g. a beginner plane that flies 15 minutes"
};
  var AR_ANY = /[ء-يٱ-ۓ،؛؟]/;
  var AR_LETTER = /[ء-يٱ-ۓ]/;
  var AR_WORD = /[ء-ٟٱ-ۓ]/;
  var ATTRS = ["title", "placeholder", "aria-label"];
  var english = false, index = {}, reverse = {}, cache = new Map();

  Object.keys(DICT).forEach(function (k) {
    var head = k.slice(0, 2);
    (index["$" + head] || (index["$" + head] = [])).push(k);
    reverse[DICT[k]] = k;
  });

  function countLetters(s) { var n = 0; for (var i = 0; i < s.length; i++) if (AR_LETTER.test(s.charAt(i))) n++; return n; }

  // يطابق أطول العبارات أولاً دون قص الكلمات العربية. النص الحر (رد الذكاء الاصطناعي مثلاً) يبقى كما هو.
  function translate(s, force) {
    if (!AR_ANY.test(s)) return s;
    var key = (force ? "1" : "0") + s;
    if (cache.has(key)) return cache.get(key);
    var found = [], i, j;
    for (i = 0; i < s.length; i++) {
      var lists = [index["$" + s.substr(i, 2)], index["$" + s.charAt(i)]];
      for (var l = 0; l < 2; l++) {
        var list = lists[l];
        if (!list || (l === 1 && i === s.length - 1)) continue;
        for (j = 0; j < list.length; j++) {
          var k = list[j], end = i + k.length;
          if (!s.startsWith(k, i)) continue;
          if (AR_WORD.test(k.charAt(0)) && i > 0 && AR_WORD.test(s.charAt(i - 1))) continue;
          if (AR_WORD.test(k.charAt(k.length - 1)) && end < s.length && AR_WORD.test(s.charAt(end))) continue;
          found.push([i, k]);
        }
      }
    }
    found.sort(function (a, b) { return b[1].length - a[1].length || a[0] - b[0]; });
    var used = new Uint8Array(s.length), picked = [], covered = 0;
    found.forEach(function (f) {
      var from = f[0], to = from + f[1].length;
      for (var p = from; p < to; p++) if (used[p]) return;
      used.fill(1, from, to);
      picked.push(f);
      covered += countLetters(f[1]);
    });
    var result = s;
    if (force || covered >= countLetters(s) * 0.6) {
      picked.sort(function (a, b) { return a[0] - b[0]; });
      var out = "", last = 0;
      picked.forEach(function (f) { out += s.slice(last, f[0]) + DICT[f[1]]; last = f[0] + f[1].length; });
      result = (out + s.slice(last)).replace(/،/g, ",").replace(/؛/g, ";").replace(/؟/g, "?").replace(/«/g, "“").replace(/»/g, "”");
    }
    if (cache.size > 6000) cache.clear();
    cache.set(key, result);
    return result;
  }

  function doText(node) {
    var rec = node.__zx, v = node.nodeValue;
    if (english) {
      if (rec && v === rec.t) return;
      var tr = translate(v);
      if (tr !== v) { node.__zx = { o: v, t: tr }; node.nodeValue = tr; }
    } else if (rec && v === rec.t) {
      node.__zx = null; node.nodeValue = rec.o;
    }
  }

  function doAttr(el, name) {
    var v = el.getAttribute(name);
    if (v === null) return;
    var store = el.__zxa || (el.__zxa = {}), rec = store[name];
    if (english) {
      if (rec && v === rec.t) return;
      var tr = translate(v);
      if (tr !== v) { store[name] = { o: v, t: tr }; el.setAttribute(name, tr); }
    } else if (rec && v === rec.t) {
      store[name] = null; el.setAttribute(name, rec.o);
    }
  }

  function walk(node) {
    if (node.nodeType === 3) {
      var p = node.parentNode;
      if (p && /^(SCRIPT|STYLE|TEXTAREA)$/i.test(p.nodeName)) return;
      if (p && p.closest && p.closest("[data-zx-skip]")) return;
      // نحافظ على قيمة الخيار الأصلية حتى لا يتغير منطق البرنامج
      if (english && p && p.nodeName === "OPTION" && !p.hasAttribute("value")) p.setAttribute("value", p.value);
      doText(node);
      return;
    }
    if (node.nodeType !== 1 || /^(SCRIPT|STYLE)$/i.test(node.nodeName) || node.hasAttribute("data-zx-skip")) return;
    ATTRS.forEach(function (a) { doAttr(node, a); });
    for (var c = node.firstChild; c; c = c.nextSibling) walk(c);
  }

  new MutationObserver(function (changes) {
    changes.forEach(function (m) {
      if (m.type === "childList") m.addedNodes.forEach(walk);
      else if (m.type === "characterData") walk(m.target);
      else if (!m.target.hasAttribute("data-zx-skip")) doAttr(m.target, m.attributeName);
    });
  }).observe(document.documentElement, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });

  // النصوص المرسومة على الـ canvas ونوافذ التنبيه
  if (window.CanvasRenderingContext2D) {
    ["fillText", "strokeText", "measureText"].forEach(function (fn) {
      var original = CanvasRenderingContext2D.prototype[fn];
      CanvasRenderingContext2D.prototype[fn] = function () {
        if (english && typeof arguments[0] === "string") arguments[0] = translate(arguments[0]);
        return original.apply(this, arguments);
      };
    });
  }
  ["alert", "confirm", "prompt"].forEach(function (fn) {
    var original = window[fn];
    window[fn] = function () {
      if (english && typeof arguments[0] === "string") arguments[0] = translate(arguments[0]);
      return original.apply(window, arguments);
    };
  });

  var style = document.createElement("style");
  style.textContent = "html[dir=ltr] td,html[dir=ltr] th{text-align:left}html[dir=ltr] .modal-box ol,html[dir=ltr] .modal-box ul{padding-right:0;padding-left:20px}";
  document.head.appendChild(style);

  window.zxTr = function (s) { return english ? translate(String(s)) : s; };
  window.zxUntr = function (s) { return reverse[s] || s; };
  window.zxSvg = function (svg) {
    return english ? svg.replace(/>([^<>]+)</g, function (m, text) { return ">" + translate(text) + "<"; }) : svg;
  };
  // في الوضع الإنكليزي نرسل طلب الذكاء الاصطناعي بالإنكليزية مع إبقاء ما كتبه المستخدم كما هو
  window.zxPrompt = function (prompt) {
    if (!english) return prompt;
    var typed = [], text = String(prompt);
    document.querySelectorAll("input[type=text], input:not([type]), textarea").forEach(function (el) {
      var v = el.value.trim();
      if (v.length > 1 && text.indexOf(v) >= 0) { text = text.split(v).join("\u0001" + typed.length + "\u0001"); typed.push(v); }
    });
    text = text.split("\n").map(function (line) { return translate(line, true); }).join("\n");
    text = text.replace(/\u0001(\d+)\u0001/g, function (m, n) { return typed[+n]; });
    return text + "\n\nIMPORTANT: Write all human-readable text in your reply in English.";
  };

  window.zxToggle = function () {
    english = !english;
    var root = document.documentElement;
    root.lang = english ? "en" : "ar";
    root.dir = english ? "ltr" : "rtl";
    walk(root);
    // النصوص الجاهزة داخل خانات الكتابة (النماذج السريعة)
    document.querySelectorAll("input[type=text], input:not([type]), textarea").forEach(function (el) {
      var map = english ? DICT : reverse;
      if (Object.prototype.hasOwnProperty.call(map, el.value)) el.value = map[el.value];
    });
    var button = document.getElementById("zx-lang");
    if (button) button.textContent = english ? "🌐 عربي" : "🌐 EN";
    try { if (window.Android && window.Android.setArabic) window.Android.setArabic(!english); } catch (e) {}
    window.dispatchEvent(new Event("resize"));
  };
})();
</script>
</body>
</html>'''

os.makedirs("app/src/main/assets", exist_ok=True)
with open("app/src/main/assets/flight_sim.html", "w", encoding="utf-8") as f:
    f.write(html_content)

# ---------------------------------------------------------------------------
# 2) FlightSimActivity.kt
#    - JSONObject.quote for safe JS escaping (quotes, newlines, unicode separators)
#    - coroutine scope cancelled in onDestroy
#    - back button goes back inside the WebView first
# ---------------------------------------------------------------------------
activity_content = r'''package com.zevorix.assistant

import android.annotation.SuppressLint
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.material3.Surface
import androidx.compose.material3.MaterialTheme
import com.zevorix.assistant.data.AiChatService
import com.zevorix.assistant.data.AiResult
import com.zevorix.assistant.ui.theme.VoiceAssistantTheme
import kotlinx.coroutines.*
import org.json.JSONObject

class FlightSimActivity : ComponentActivity() {
    private val aiService = AiChatService()
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            VoiceAssistantTheme {
                Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                    AndroidView(
                        modifier = Modifier.fillMaxSize(),
                        factory = { context ->
                            WebView(context).apply {
                                settings.javaScriptEnabled = true
                                settings.domStorageEnabled = true
                                settings.allowFileAccess = true
                                webViewClient = WebViewClient()
                                addJavascriptInterface(Bridge(this, aiService, scope), "Android")
                                loadUrl("file:///android_asset/flight_sim.html")
                            }
                        }
                    )
                }
            }
        }
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    class Bridge(
        private val webView: WebView,
        private val aiService: AiChatService,
        private val scope: CoroutineScope
    ) {
        @JavascriptInterface
        fun askAi(id: String, prompt: String) {
            scope.launch {
                val lang = if (prompt.any { it in '\u0600'..'\u06FF' })
                    com.zevorix.assistant.viewmodel.AppLanguage.ARABIC
                else com.zevorix.assistant.viewmodel.AppLanguage.ENGLISH
                val result = aiService.ask(prompt, lang)
                withContext(Dispatchers.Main) {
                    val idJs = JSONObject.quote(id)
                    when (result) {
                        is AiResult.Success -> {
                            webView.evaluateJavascript(
                                "window.onAiResult($idJs, true, ${JSONObject.quote(result.text)});", null)
                        }
                        is AiResult.Error -> {
                            val msg = "Error: ${result.kind} ${result.detail}"
                            webView.evaluateJavascript(
                                "window.onAiResult($idJs, false, ${JSONObject.quote(msg)});", null)
                        }
                    }
                }
            }
        }
    }
}
'''

with open(PKG_DIR + "/FlightSimActivity.kt", "w", encoding="utf-8") as f:
    f.write(activity_content)

# 3) تسجيل النشاط في AndroidManifest.xml
register_activity("FlightSimActivity")

# 4) القائمة الجانبية: لا يتم تعديل MainScreen.kt هنا.
#    menu_items_patch.py هو المصدر الوحيد لإدراج عنصر القائمة.

print(">> Flight Lab v2 + side drawer + extended parts + human wingpack applied (activity + html + manifest). Menu item: menu_items_patch.py")
