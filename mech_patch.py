import os
import re

ROOT = os.environ.get("PROJECT_DIR", ".")
PKG_DIR = os.path.join(ROOT, "app", "src", "main", "java", "com", "zevorix", "assistant")
ASSETS_DIR = os.path.join(ROOT, "app", "src", "main", "assets")
MAIN_SCREEN = os.path.join(PKG_DIR, "ui", "MainScreen.kt")
MANIFEST = os.path.join(ROOT, "app", "src", "main", "AndroidManifest.xml")
MECH_HTML_PATH = os.path.join(ASSETS_DIR, "mech_sim.html")
MECH_ACTIVITY_PATH = os.path.join(PKG_DIR, "MechSimulatorActivity.kt")

# ==============================================================================
# 1. mech_sim.html  (واجهة المختبر الميكانيكي)
# ==============================================================================
MECH_HTML = r'''<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<title>Mechanical Lab</title>
<link rel="stylesheet" href="mech_style.css">
</head>
<body>
<header>
  <h1>المختبر الميكانيكي ⚙️</h1>
  <label>g <input id="gs" type="range" min="0" max="20" step="0.1" value="9.8" oninput="setG(this.value)"><span id="gv">9.8</span></label>
  <button id="btnPause" onclick="togglePause()">⏸</button>
  <button class="" id="zx-lang" type="button" data-zx-skip onclick="zxToggle()">🌐 EN</button>
  <button id="btnClose" onclick="if(window.Android&&Android.close){Android.close();}else{history.back();}">✕</button>
</header>

<!-- حاوية الأدوات الجديدة -->
<div class="toolbar-container">
  <div class="toolbar" id="tools">
    <button onclick="addBody('motor')">+ محرك</button>
    <button onclick="addBody('dc_motor')">+ محرك DC</button>
    <button onclick="addBody('gear')">+ ترس</button>
    <button onclick="addBody('worm')">+ ترس دودي</button>
    <button onclick="addBody('bevel')">+ ترس مخروطي</button>
    <button onclick="addBody('flywheel')">+ حدافة</button>
    <button onclick="addBody('pulley')">+ بكرة</button>
    <button onclick="addBody('spring')">+ نابض</button>
    <button onclick="addBody('ball')">+ كرة</button>
    <button onclick="addBody('weight')">+ ثقل</button>
    <button onclick="addBody('pendulum')">+ بندول</button>
    <button onclick="addBody('wheel')">+ عجلة</button>
    <button onclick="addBody('rod')">+ ذراع</button>
    <button onclick="addBody('rack')">+ جريدة</button>
    <button onclick="addBody('belt')">+ حزام</button>
    <button onclick="addBody('chain')">+ سلسلة</button>
    <button onclick="addBody('pump')">+ مضخة</button>
    <button onclick="addBody('piston')">+ مكبس</button>
    <button onclick="addBody('valve')">+ صمام</button>
    <button onclick="addBody('reservoir')">+ خزان</button>
    <button onclick="addBody('actuator')">+ مشغل خطي</button>
    <button onclick="addBody('cam')">+ كامة</button>
    <button onclick="addBody('crank')">+ عمود مرفق</button>
    <button onclick="addBody('slider')">+ منزلق</button>
    <button onclick="addBody('anchor')">+ مسمار تثبيت</button>
    <button onclick="addBody('beam')">+ عارضة</button>
    <button onclick="addBody('limit_switch')">+ مفتاح حدي</button>
    <button class="danger" onclick="delSel()">حذف المحدد</button>
    <button class="danger" onclick="clearAll()">مسح</button>
  </div>
  
  <div class="toolbar" id="tools3">
    <button onclick="addBody('gripper')">+ قابض</button>
    <button onclick="addBody('conveyor')">+ سير ناقل</button>
    <button onclick="addBody('lead_screw')">+ مسمار حركة</button>
    <button onclick="addBody('differential')">+ ترس تفاضلي</button>
    <button onclick="addBody('shock_absorber')">+ ممتص صدمات</button>
    <button onclick="addBody('steering')">+ توجيه</button>
    <button onclick="addBody('universal_joint')">+ مفصل عام</button>
    <button onclick="addBody('clutch')">+ قابض احتكاكي</button>
    <button onclick="addBody('ratchet')">+ سقاطة</button>
    <button onclick="addBody('pawl')">+ لسان سقاطة</button>
    <button onclick="addBody('geneva')">+ آلية جنيف</button>
    <button onclick="addBody('escapement')">+ ميزان ساعة</button>
    <button onclick="addBody('flyball_governor')">+ منظم طرد مركزي</button>
    <button onclick="addBody('propeller')">+ مروحة</button>
    <button onclick="addBody('turbine')">+ توربين</button>
    <button onclick="addBody('windmill')">+ طاحونة</button>
    <button onclick="addBody('encoder')">+ مشفّر</button>
    <button onclick="addBody('pressure_gauge')">+ مقياس ضغط</button>
    <button onclick="addBody('dynamometer')">+ مقياس قوة</button>
  </div>

  <div class="toolbar" id="tools4">
    <button onclick="addBody('bearing')">+ محمل كروي</button>
    <button onclick="addBody('bearing_block')">+ بيت محمل</button>
    <button onclick="addBody('shaft')">+ عمود دوران</button>
    <button onclick="addBody('coupling')">+ وصلة عمود</button>
    <button onclick="addBody('brake')">+ فرامل</button>
    <button onclick="addBody('disc_brake')">+ قرص فرامل</button>
    <button onclick="addBody('gearbox')">+ علبة تروس</button>
    <button onclick="addBody('planetary_gear')">+ ترس كوكبي</button>
    <button onclick="addBody('chain_sprocket')">+ عجلة جنزير</button>
    <button onclick="addBody('idler')">+ ترس وسيط</button>
    <button onclick="addBody('tensioner')">+ شداد حزام</button>
    <button onclick="addBody('belt_tensioner')">+ بكرة شداد</button>
    <button onclick="addBody('hydraulic_cylinder')">+ أسطوانة هيدروليكية</button>
    <button onclick="addBody('hydraulic_motor')">+ محرك هيدروليكي</button>
    <button onclick="addBody('filter')">+ مرشح زيت</button>
    <button onclick="addBody('oil_cooler')">+ مبرد زيت</button>
    <button onclick="addBody('heat_exchanger')">+ مبادل حراري</button>
    <button onclick="addBody('fan')">+ مروحة تبريد</button>
    <button onclick="addBody('radiator')">+ مشعاع</button>
    <button onclick="addBody('compressor')">+ ضاغط هواء</button>
    <button onclick="addBody('air_tank')">+ خزان هواء</button>
    <button onclick="addBody('regulator')">+ منظم ضغط</button>
    <button onclick="addBody('lubricator')">+ مزيت</button>
    <button onclick="addBody('flow_meter')">+ مقياس تدفق</button>
    <button onclick="addBody('thermometer')">+ مقياس حرارة</button>
    <button onclick="addBody('spring_damper')">+ مخمّد نابضي</button>
    <button onclick="addBody('torsion_spring')">+ نابض لوي</button>
    <button onclick="addBody('counterweight')">+ ثقل موازن</button>
    <button onclick="addBody('hinge')">+ مفصلة</button>
    <button onclick="addBody('linear_rail')">+ سكة خطية</button>
    <button onclick="addBody('linear_bearing')">+ محمل خطي</button>
    <button onclick="addBody('shaft_support')">+ دعامة عمود</button>
    <button onclick="addBody('mechanical_seal')">+ مانع تسرب</button>
    <button onclick="addBody('gasket')">+ حشية</button>
    <button onclick="addBody('filter_screen')">+ شبكة ترشيح</button>
    <button onclick="addBody('exhaust')">+ مخرج عادم</button>
    <button onclick="addBody('intake')">+ مدخل هواء</button>
    <button onclick="addBody('combustion_chamber')">+ غرفة احتراق</button>
    <button onclick="addBody('cam_follower')">+ تابع كامة</button>
    <button onclick="addBody('eccentric')">+ لامركزي</button>
    <button onclick="addBody('vibration_motor')">+ محرك اهتزاز</button>
    <button onclick="addBody('load_cell')">+ خلية وزن</button>
    <button onclick="addBody('clamp')">+ ملزمة تثبيت</button>
    <button onclick="addBody('vise')">+ منجلة</button>
    <button onclick="addBody('drill')">+ مثقاب</button>
    <button onclick="addBody('saw')">+ منشار</button>
    <button onclick="addBody('lathe')">+ مخرطة</button>
    <button onclick="addBody('gear_sensor')">+ حساس ترس</button>
  </div>

  <div class="toolbar" id="tools5">
    <button onclick="addBody('servo_motor')">+ محرك سيرفو</button>
    <button onclick="addBody('stepper_motor')">+ محرك خطوي</button>
    <button onclick="addBody('generator')">+ مولد كهربائي</button>
    <button onclick="addBody('alternator')">+ مولد تيار متناوب</button>
    <button onclick="addBody('starter_motor')">+ محرك بادئ</button>
    <button onclick="addBody('solenoid')">+ ملف لولبي</button>
    <button onclick="addBody('electromagnet')">+ مغناطيس كهربائي</button>
    <button onclick="addBody('linear_actuator')">+ مشغل خطي كهربائي</button>
    <button onclick="addBody('ball_screw')">+ لولب كروي</button>
    <button onclick="addBody('telescopic_rail')">+ سكة تلسكوبية</button>
    <button onclick="addBody('guide_rail')">+ دليل خطي</button>
    <button onclick="addBody('linear_encoder')">+ مشفّر خطي</button>
    <button onclick="addBody('proximity_sensor')">+ حساس اقتراب</button>
    <button onclick="addBody('photo_sensor')">+ حساس ضوئي</button>
    <button onclick="addBody('temperature_sensor')">+ حساس حرارة</button>
    <button onclick="addBody('flow_control')">+ منظم تدفق</button>
    <button onclick="addBody('check_valve')">+ صمام عدم رجوع</button>
    <button onclick="addBody('relief_valve')">+ صمام تنفيس</button>
    <button onclick="addBody('directional_valve')">+ صمام اتجاهي</button>
    <button onclick="addBody('hydraulic_filter')">+ مرشح هيدروليكي</button>
    <button onclick="addBody('hydraulic_accumulator')">+ مراكم هيدروليكي</button>
    <button onclick="addBody('hydraulic_manifold')">+ مجمع هيدروليكي</button>
    <button onclick="addBody('pneumatic_cylinder')">+ أسطوانة هوائية</button>
    <button onclick="addBody('pneumatic_valve')">+ صمام هوائي</button>
    <button onclick="addBody('vacuum_pump')">+ مضخة تفريغ</button>
    <button onclick="addBody('silencer')">+ كاتم صوت</button>
    <button onclick="addBody('nozzle')">+ فوهة</button>
    <button onclick="addBody('spray_nozzle')">+ فوهة رش</button>
    <button onclick="addBody('sprocket')">+ مسنن سلسلة</button>
    <button onclick="addBody('gear_rack')">+ ترس وجريدة</button>
    <button onclick="addBody('helical_gear')">+ ترس حلزوني</button>
    <button onclick="addBody('internal_gear')">+ ترس داخلي</button>
    <button onclick="addBody('friction_wheel')">+ عجلة احتكاك</button>
    <button onclick="addBody('brake_caliper')">+ كاليبر فرامل</button>
    <button onclick="addBody('disc_coupling')">+ وصلة قرصية</button>
    <button onclick="addBody('flexible_coupling')">+ وصلة مرنة</button>
    <button onclick="addBody('flywheel_clutch')">+ قابض حدافة</button>
    <button onclick="addBody('oil_pump')">+ مضخة زيت</button>
    <button onclick="addBody('water_pump')">+ مضخة ماء</button>
    <button onclick="addBody('lubrication_unit')">+ وحدة تزييت</button>
    <button onclick="addBody('filter_dryer')">+ مجفف ومرشح هواء</button>
    <button onclick="addBody('pneumatic_regulator')">+ منظم هواء</button>
    <button onclick="addBody('pressure_switch')">+ مفتاح ضغط</button>
    <button onclick="addBody('flow_switch')">+ مفتاح تدفق</button>
    <button onclick="addBody('thermostat')">+ منظم حرارة</button>
    <button onclick="addBody('cooling_coil')">+ ملف تبريد</button>
    <button onclick="addBody('condenser')">+ مكثف</button>
    <button onclick="addBody('evaporator')">+ مبخر</button>
    <button onclick="addBody('combustion_engine')">+ محرك احتراق</button>
    <button onclick="addBody('crankshaft')">+ عمود مرفق</button>
    <button onclick="addBody('camshaft')">+ عمود كامات</button>
    <button onclick="addBody('connecting_rod')">+ ذراع توصيل</button>
    <button onclick="addBody('cylinder_head')">+ رأس أسطوانة</button>
    <button onclick="addBody('piston_ring')">+ حلقة مكبس</button>
    <button onclick="addBody('fuel_injector')">+ حاقن وقود</button>
    <button onclick="addBody('air_filter')">+ مرشح هواء</button>
    <button onclick="addBody('muffler')">+ كاتم عادم</button>
    <button onclick="addBody('exhaust_manifold')">+ مجمع عادم</button>
    <button onclick="addBody('differential_lock')">+ قفل تفاضلي</button>
    <button onclick="addBody('cv_joint')">+ مفصل سرعة ثابتة</button>
    <button onclick="addBody('torsion_bar')">+ قضيب التواء</button>
    <button onclick="addBody('leaf_spring')">+ نابض ورقي</button>
    <button onclick="addBody('coilover')">+ ممتص صدمات لولبي</button>
    <button onclick="addBody('rubber_mount')">+ قاعدة مطاطية</button>
    <button onclick="addBody('vibration_isolator')">+ عازل اهتزاز</button>
    <button onclick="addBody('load_hook')">+ خطاف حمولة</button>
    <button onclick="addBody('chain_block')">+ رافعة سلسلة</button>
    <button onclick="addBody('winch')">+ ونش</button>
    <button onclick="addBody('hoist')">+ رافعة</button>
    <button onclick="addBody('scissor_lift')">+ رافعة مقصية</button>
    <button onclick="addBody('hydraulic_jack')">+ رافعة هيدروليكية</button>
    <button onclick="addBody('clamp_cylinder')">+ أسطوانة تثبيت</button>
    <button onclick="addBody('linear_gripper')">+ قابض خطي</button>
    <button onclick="addBody('rotary_table')">+ منضدة دوارة</button>
    <button onclick="addBody('indexing_table')">+ منضدة تقسيم</button>
    <button onclick="addBody('turntable_bearing')">+ محمل منضدة دوارة</button>
    <button onclick="addBody('workpiece')">+ قطعة تشغيل</button>
    <button onclick="addBody('tool_holder')">+ حامل أداة</button>
    <button onclick="addBody('milling_cutter')">+ قاطع تفريز</button>
    <button onclick="addBody('grinding_wheel')">+ قرص تجليخ</button>
    <button onclick="addBody('drill_chuck')">+ ظرف مثقاب</button>
    <button onclick="addBody('gear_hob')">+ قاطع تروس</button>
    <button onclick="addBody('welding_torch')">+ شعلة لحام</button>
    <button onclick="addBody('cnc_spindle')">+ مغزل CNC</button>
    <button onclick="addBody('coolant_tank')">+ خزان سائل تبريد</button>
    <button onclick="addBody('chip_conveyor')">+ ناقل رايش</button>
    <button onclick="addBody('machine_guard')">+ حاجز آلة</button>
    <button onclick="addBody('safety_interlock')">+ قفل أمان</button>
    <button onclick="addBody('emergency_stop')">+ إيقاف طوارئ</button>
    <button onclick="addBody('control_panel')">+ لوحة تحكم</button>
  </div>



  <div class="toolbar" id="tools7">
    <!-- حزمة ميكانيكية إضافية: مثبتات ومحامل ونقل حركة وهيدروليك وتصنيع وروبوتات -->
    <button onclick="addBody('hex_bolt')">+ مسمار سداسي الرأس</button>
    <button onclick="addBody('socket_head_bolt')">+ مسمار ألن</button>
    <button onclick="addBody('countersunk_screw')">+ مسمار غاطس</button>
    <button onclick="addBody('set_screw')">+ مسمار تثبيت</button>
    <button onclick="addBody('shoulder_bolt')">+ مسمار كتف</button>
    <button onclick="addBody('eye_bolt')">+ مسمار حلقي</button>
    <button onclick="addBody('wing_nut')">+ صامولة فراشة</button>
    <button onclick="addBody('lock_nut')">+ صامولة قفل</button>
    <button onclick="addBody('castle_nut')">+ صامولة تاجية</button>
    <button onclick="addBody('rivet')">+ برشام</button>
    <button onclick="addBody('blind_rivet')">+ برشام أعمى</button>
    <button onclick="addBody('dowel_pin')">+ دبوس توجيه</button>
    <button onclick="addBody('taper_pin')">+ دبوس مخروطي</button>
    <button onclick="addBody('roll_pin')">+ دبوس زنبركي</button>
    <button onclick="addBody('clevis_pin')">+ دبوس شوكة</button>
    <button onclick="addBody('shim_plate')">+ صفيحة معايرة</button>
    <button onclick="addBody('wear_plate')">+ صفيحة مقاومة تآكل</button>
    <button onclick="addBody('gusset_plate')">+ صفيحة تقوية</button>
    <button onclick="addBody('stiffener')">+ دعامة تقوية</button>
    <button onclick="addBody('support_column')">+ عمود دعم</button>
    <button onclick="addBody('i_beam')">+ عارضة I</button>
    <button onclick="addBody('t_slot_extrusion')">+ قطاع ألمنيوم T</button>
    <button onclick="addBody('profile_connector')">+ وصلة قطاعات</button>
    <button onclick="addBody('corner_connector')">+ وصلة زاوية</button>
    <button onclick="addBody('anti_vibration_mount')">+ قاعدة مانعة للاهتزاز</button>
    <button onclick="addBody('shock_mount')">+ حامل صدمات</button>
    <button onclick="addBody('angular_contact_bearing')">+ محمل تماس زاوي</button>
    <button onclick="addBody('tapered_roller_bearing')">+ محمل مخروطي</button>
    <button onclick="addBody('crossed_roller_bearing')">+ محمل بكرات متصالبة</button>
    <button onclick="addBody('linear_guide_carriage')">+ عربة سكة خطية</button>
    <button onclick="addBody('linear_guide_block')">+ كتلة توجيه خطية</button>
    <button onclick="addBody('bearing_housing')">+ مبيت محمل</button>
    <button onclick="addBody('split_bearing_housing')">+ مبيت محمل مشطور</button>
    <button onclick="addBody('bearing_locknut')">+ صامولة قفل محمل</button>
    <button onclick="addBody('oil_seal')">+ مانع تسرب زيتي</button>
    <button onclick="addBody('labyrinth_seal')">+ مانع تسرب متاهة</button>
    <button onclick="addBody('o_ring')">+ حلقة O</button>
    <button onclick="addBody('quad_ring')">+ حلقة رباعية</button>
    <button onclick="addBody('packing_gland')">+ حشوة عمود</button>
    <button onclick="addBody('flange_gasket')">+ حشية شفة</button>
    <button onclick="addBody('hollow_shaft')">+ عمود مجوف</button>
    <button onclick="addBody('stepped_shaft')">+ عمود متدرج</button>
    <button onclick="addBody('eccentric_shaft')">+ عمود لا مركزي</button>
    <button onclick="addBody('splined_hub')">+ محور مسنن داخلي</button>
    <button onclick="addBody('taper_lock_bush')">+ جلبة تثبيت مخروطية</button>
    <button onclick="addBody('shaft_adapter')">+ مهايئ عمود</button>
    <button onclick="addBody('jaw_coupling')">+ قارنة فكّية</button>
    <button onclick="addBody('grid_coupling')">+ قارنة شبكية</button>
    <button onclick="addBody('oldham_coupling')">+ قارنة أولدهام</button>
    <button onclick="addBody('bellows_coupling')">+ قارنة منفاخية</button>
    <button onclick="addBody('disc_pack_coupling')">+ قارنة صفائح</button>
    <button onclick="addBody('chain_coupling')">+ قارنة سلسلة</button>
    <button onclick="addBody('gear_coupling')">+ قارنة تروس</button>
    <button onclick="addBody('fluid_coupling')">+ قارنة مائعة</button>
    <button onclick="addBody('drive_shaft')">+ عمود نقل الحركة</button>
    <button onclick="addBody('propeller_shaft')">+ عمود كردان</button>
    <button onclick="addBody('half_shaft')">+ نصف عمود</button>
    <button onclick="addBody('brake_disc')">+ قرص فرامل</button>
    <button onclick="addBody('brake_master_cylinder')">+ أسطوانة فرامل رئيسية</button>
    <button onclick="addBody('brake_pedal')">+ دواسة فرامل</button>
    <button onclick="addBody('parking_brake')">+ فرامل يد</button>
    <button onclick="addBody('clutch_fork')">+ شوكة قابض</button>
    <button onclick="addBody('gearbox_housing')">+ غلاف علبة تروس</button>
    <button onclick="addBody('transfer_case')">+ علبة تحويل الحركة</button>
    <button onclick="addBody('reduction_gearbox')">+ علبة تخفيض</button>
    <button onclick="addBody('speed_increaser')">+ علبة زيادة سرعة</button>
    <button onclick="addBody('cycloidal_reducer')">+ مخفض سيكلويدي</button>
    <button onclick="addBody('harmonic_drive')">+ ناقل توافقي</button>
    <button onclick="addBody('idler_gear')">+ ترس وسيط</button>
    <button onclick="addBody('gear_segment')">+ قطاع ترس</button>
    <button onclick="addBody('gear_housing')">+ مبيت تروس</button>
    <button onclick="addBody('roller_chain')">+ سلسلة بكرات</button>
    <button onclick="addBody('leaf_chain')">+ سلسلة صفائحية</button>
    <button onclick="addBody('silent_chain')">+ سلسلة صامتة</button>
    <button onclick="addBody('chain_master_link')">+ وصلة سلسلة رئيسية</button>
    <button onclick="addBody('v_belt')">+ حزام V</button>
    <button onclick="addBody('timing_pulley')">+ بكرة توقيت</button>
    <button onclick="addBody('rope_pulley')">+ بكرة حبل</button>
    <button onclick="addBody('snatch_block')">+ بكرة رفع جانبية</button>
    <button onclick="addBody('cable_sheave')">+ بكرة كابل</button>
    <button onclick="addBody('belt_scraper')">+ كاشط حزام</button>
    <button onclick="addBody('conveyor_roller')">+ أسطوانة ناقل</button>
    <button onclick="addBody('conveyor_drive_drum')">+ أسطوانة قيادة ناقل</button>
    <button onclick="addBody('conveyor_tail_drum')">+ أسطوانة نهاية ناقل</button>
    <button onclick="addBody('screw_conveyor')">+ ناقل لولبي</button>
    <button onclick="addBody('bucket_elevator')">+ رافعة دلاء</button>
    <button onclick="addBody('vibratory_feeder')">+ مغذي اهتزازي</button>
    <button onclick="addBody('rotary_feeder')">+ مغذي دوار</button>
    <button onclick="addBody('ball_transfer_unit')">+ وحدة كرات نقل</button>
    <button onclick="addBody('rotary_indexer')">+ مقسم دوار</button>
    <button onclick="addBody('barrel_cam')">+ كامة أسطوانية</button>
    <button onclick="addBody('face_cam')">+ كامة وجهية</button>
    <button onclick="addBody('valve_seat')">+ مقعد صمام</button>
    <button onclick="addBody('valve_guide')">+ دليل صمام</button>
    <button onclick="addBody('engine_crankcase')">+ علبة عمود المرفق</button>
    <button onclick="addBody('oil_pickup_tube')">+ أنبوب سحب الزيت</button>
    <button onclick="addBody('piston_pin')">+ بنز مكبس</button>
    <button onclick="addBody('connecting_rod_bearing')">+ محمل ذراع التوصيل</button>
    <button onclick="addBody('harmonic_balancer')">+ موازن اهتزاز المحرك</button>
    <button onclick="addBody('turbocharger_turbine')">+ توربين شاحن توربيني</button>
    <button onclick="addBody('turbocharger_compressor')">+ ضاغط شاحن توربيني</button>
    <button onclick="addBody('wastegate')">+ صمام تنفيس توربو</button>
    <button onclick="addBody('intercooler')">+ مبرد هواء الشحن</button>
    <button onclick="addBody('exhaust_flex_pipe')">+ أنبوب عادم مرن</button>
    <button onclick="addBody('radiator_core')">+ قلب المشعاع</button>
    <button onclick="addBody('expansion_tank')">+ خزان تمدد</button>
    <button onclick="addBody('hydraulic_piston_accumulator')">+ مراكم مكبسي</button>
    <button onclick="addBody('bladder_accumulator')">+ مراكم غشائي</button>
    <button onclick="addBody('hydraulic_circuit_block')">+ كتلة دائرة هيدروليكية</button>
    <button onclick="addBody('hydraulic_quick_disconnect')">+ وصلة فصل هيدروليكية سريعة</button>
    <button onclick="addBody('counterbalance_valve')">+ صمام موازنة حمل</button>
    <button onclick="addBody('load_holding_valve')">+ صمام تثبيت حمل</button>
    <button onclick="addBody('telescopic_hydraulic_cylinder')">+ أسطوانة هيدروليكية تلسكوبية</button>
    <button onclick="addBody('double_rod_cylinder')">+ أسطوانة مزدوجة القضيب</button>
    <button onclick="addBody('rodless_cylinder')">+ أسطوانة بلا قضيب</button>
    <button onclick="addBody('air_motor')">+ محرك هوائي</button>
    <button onclick="addBody('vane_air_motor')">+ محرك هوائي بريش</button>
    <button onclick="addBody('vacuum_generator')">+ مولد تفريغ</button>
    <button onclick="addBody('vacuum_cup_mount')">+ حامل كأس شفط</button>
    <button onclick="addBody('air_bearing')">+ محمل هوائي</button>
    <button onclick="addBody('hydrostatic_bearing')">+ محمل هيدروستاتيكي</button>
    <button onclick="addBody('magnetic_bearing')">+ محمل مغناطيسي</button>
    <button onclick="addBody('tilting_pad_bearing')">+ محمل وسادات مائلة</button>
    <button onclick="addBody('bearing_oil_ring')">+ حلقة تشحيم محمل</button>
    <button onclick="addBody('shaft_grounding_ring')">+ حلقة تأريض عمود</button>
    <button onclick="addBody('keyless_locking_assembly')">+ مجموعة قفل بلا مفتاح</button>
    <button onclick="addBody('shrink_disc')">+ قرص تثبيت انكماشي</button>
    <button onclick="addBody('hydraulic_mounting_nut')">+ صامولة تركيب هيدروليكية</button>
    <button onclick="addBody('blind_flange')">+ شفة عمياء</button>
    <button onclick="addBody('weld_neck_flange')">+ شفة عنق لحام</button>
    <button onclick="addBody('orifice_flange')">+ شفة فتحة قياس</button>
    <button onclick="addBody('spectacle_blind')">+ شريحة عزل نظارية</button>
    <button onclick="addBody('grooved_coupling')">+ قارنة أخدودية</button>
    <button onclick="addBody('pipe_dismantling_joint')">+ وصلة فك أنابيب</button>
    <button onclick="addBody('pipe_repair_clamp')">+ مشبك إصلاح أنبوب</button>
    <button onclick="addBody('expansion_loop')">+ حلقة تمدد أنابيب</button>
    <button onclick="addBody('spring_hanger')">+ علاقة زنبركية</button>
    <button onclick="addBody('constant_load_hanger')">+ علاقة حمل ثابت</button>
    <button onclick="addBody('water_hammer_arrestor')">+ مانع طرق مائي</button>
    <button onclick="addBody('pipe_rack')">+ جسر حوامل أنابيب</button>
    <button onclick="addBody('machine_door')">+ باب آلة</button>
    <button onclick="addBody('telescopic_guard')">+ غطاء تلسكوبي</button>
    <button onclick="addBody('chip_tray')">+ صينية رايش</button>
    <button onclick="addBody('coolant_nozzle')">+ فوهة تبريد آلة</button>
    <button onclick="addBody('machine_leveling_wedge')">+ إسفين تسوية آلة</button>
    <button onclick="addBody('foundation_bolt')">+ مسمار أساس</button>
    <button onclick="addBody('lathe_chuck_jaw')">+ فك ظرف مخرطة</button>
    <button onclick="addBody('three_jaw_chuck')">+ ظرف ثلاثي الفكوك</button>
    <button onclick="addBody('four_jaw_chuck')">+ ظرف رباعي الفكوك</button>
    <button onclick="addBody('tool_post')">+ حامل أداة مخرطة</button>
    <button onclick="addBody('tailstock_quill')">+ كم غراب متحرك</button>
    <button onclick="addBody('milling_spindle')">+ عمود دوران آلة تفريز</button>
    <button onclick="addBody('tool_changer_arm')">+ ذراع مبدل أدوات</button>
    <button onclick="addBody('tool_magazine')">+ مخزن أدوات CNC</button>
    <button onclick="addBody('dovetail_slide')">+ منزلق ذيل حمامة</button>
    <button onclick="addBody('cable_carrier')">+ سلسلة حمل كابلات</button>
    <button onclick="addBody('slip_ring')">+ حلقة انزلاق</button>
    <button onclick="addBody('mechanical_limit_stop')">+ محدد نهاية ميكانيكي</button>
    <button onclick="addBody('overtravel_stop')">+ مصد تجاوز الحركة</button>
    <button onclick="addBody('safety_edge')">+ حافة أمان حساسة</button>
    <button onclick="addBody('overspeed_trip')">+ قاطع زيادة سرعة</button>
    <button onclick="addBody('mechanical_timer')">+ مؤقت ميكانيكي</button>
    <button onclick="addBody('roller_limit_switch')">+ مفتاح حدي ببكرة</button>
    <button onclick="addBody('lifting_spreader')">+ عارضة توزيع رفع</button>
    <button onclick="addBody('chain_sling')">+ حمالة سلسلة</button>
    <button onclick="addBody('turnbuckle')">+ شداد لولبي</button>
    <button onclick="addBody('hand_winch')">+ ونش يدوي</button>
    <button onclick="addBody('electric_hoist')">+ رافعة كهربائية</button>
    <button onclick="addBody('lever_hoist')">+ رافعة ذراع</button>
    <button onclick="addBody('scissor_platform')">+ منصة رفع مقصية</button>
    <button onclick="addBody('hydraulic_lift_table')">+ طاولة رفع هيدروليكية</button>
    <button onclick="addBody('forklift_fork')">+ شوكة رافعة شوكية</button>
    <button onclick="addBody('marine_rudder')">+ دفة سفينة</button>
    <button onclick="addBody('anchor_windlass')">+ ونش مرساة</button>
    <button onclick="addBody('pto_shaft')">+ عمود مأخذ قدرة</button>
    <button onclick="addBody('plow_share')">+ سكين محراث</button>
    <button onclick="addBody('seed_drill_meter')">+ وحدة توزيع بذور</button>
    <button onclick="addBody('solar_tracker_drive')">+ محرك تتبع شمسي</button>
    <button onclick="addBody('wind_turbine_blade')">+ شفرة توربين رياح</button>
    <button onclick="addBody('electromagnetic_brake')">+ فرامل كهرومغناطيسية</button>
    <button onclick="addBody('eddy_current_brake')">+ فرامل تيارات دوامية</button>
    <button onclick="addBody('mechanical_odometer')">+ عداد مسافة ميكانيكي</button>
    <button onclick="addBody('torque_wrench')">+ مفتاح عزم</button>
    <button onclick="addBody('bearing_puller')">+ ساحب محمل</button>
    <button onclick="addBody('arbor_press')">+ مكبس عمودي يدوي</button>
    <button onclick="addBody('hydraulic_press_frame')">+ هيكل مكبس هيدروليكي</button>
    <button onclick="addBody('die_set')">+ مجموعة قالب</button>
    <button onclick="addBody('extruder_screw')">+ لولب بثق</button>
    <button onclick="addBody('rolling_mill_roll')">+ أسطوانة درفلة</button>
    <button onclick="addBody('wire_straightener')">+ مقوم أسلاك</button>
    <button onclick="addBody('welding_positioner')">+ منصة تدوير لحام</button>
    <button onclick="addBody('welding_fixture')">+ عدة تثبيت لحام</button>
    <button onclick="addBody('modular_fixture_block')">+ كتلة تثبيت معيارية</button>
    <button onclick="addBody('machine_probe')">+ مسبار قياس آلة</button>
    <button onclick="addBody('tool_length_probe')">+ مسبار طول أداة</button>
    <button onclick="addBody('face_mill')">+ قاطع تسوية</button>
    <button onclick="addBody('end_mill')">+ قاطع طرفي</button>
    <button onclick="addBody('thread_mill')">+ قاطع قلاوظ</button>
    <button onclick="addBody('grinding_dresser')">+ مقوم حجر جلخ</button>
    <button onclick="addBody('bandsaw_wheel')">+ عجلة منشار شريطي</button>
    <button onclick="addBody('dust_extraction_hood')">+ غطاء شفط غبار</button>
    <button onclick="addBody('cyclone_separator')">+ فاصل إعصاري</button>
    <button onclick="addBody('centrifugal_compressor')">+ ضاغط طرد مركزي</button>
    <button onclick="addBody('screw_compressor')">+ ضاغط لولبي</button>
    <button onclick="addBody('roots_blower')">+ منفاخ روتس</button>
    <button onclick="addBody('submersible_pump')">+ مضخة غاطسة</button>
    <button onclick="addBody('mechanical_agitator')">+ خلاط ميكانيكي</button>
    <button onclick="addBody('agitator_impeller')">+ ريشة خلاط</button>
    <button onclick="addBody('filter_press_plate')">+ لوح مكبس ترشيح</button>
    <button onclick="addBody('vibrating_screen')">+ غربال اهتزازي</button>
    <button onclick="addBody('rotary_airlock')">+ قفل هوائي دوار</button>
    <button onclick="addBody('conveyor_belt_cleaner')">+ منظف حزام ناقل</button>
    <button onclick="addBody('conveyor_scale')">+ ميزان ناقل</button>
    <button onclick="addBody('industrial_wheel')">+ عجلة صناعية</button>
    <button onclick="addBody('polyurethane_roller')">+ بكرة بولي يوريثان</button>
    <button onclick="addBody('hydraulic_tensioner')">+ شداد هيدروليكي</button>
    <button onclick="addBody('pneumatic_clutch')">+ قابض هوائي</button>
    <button onclick="addBody('mechanical_speed_limiter')">+ محدد سرعة ميكانيكي</button>
    <button onclick="addBody('safety_rope_pull_switch')">+ مفتاح حبل طوارئ</button>
    <button onclick="addBody('grease_gun')">+ مسدس شحم</button>
    <button onclick="addBody('automatic_grease_pump')">+ مضخة شحم آلية</button>
    <button onclick="addBody('bearing_temperature_sensor')">+ حساس حرارة محمل</button>
    <button onclick="addBody('dial_indicator')">+ ساعة قياس</button>
    <button onclick="addBody('vernier_caliper')">+ قدمة ورنية</button>
    <button onclick="addBody('micrometer')">+ ميكرومتر</button>
    <button onclick="addBody('surface_plate')">+ لوح قياس سطحي</button>
    <button onclick="addBody('machine_vise')">+ ملزمة آلة</button>
    <button onclick="addBody('toe_clamp')">+ مشبك قدم</button>
    <button onclick="addBody('t_slot_nut')">+ صامولة مجرى T</button>
    <button onclick="addBody('locating_pin')">+ دبوس تحديد</button>
    <button onclick="addBody('adjustable_support')">+ دعامة قابلة للضبط</button>
    <button onclick="addBody('welding_table')">+ طاولة لحام</button>
    <button onclick="addBody('gas_regulator')">+ منظم غاز</button>
    <button onclick="addBody('hose_reel')">+ بكرة خرطوم</button>
    <button onclick="addBody('tool_balancer')">+ موازن أداة</button>
    <button onclick="addBody('articulated_support_arm')">+ ذراع دعم مفصلية</button>
    <button onclick="addBody('folding_support_leg')">+ رجل دعم قابلة للطي</button>
    <button onclick="addBody('friction_hinge')">+ مفصلة احتكاكية</button>
    <button onclick="addBody('door_closer')">+ غالق باب</button>
    <button onclick="addBody('sliding_door_track')">+ سكة باب منزلق</button>
    <button onclick="addBody('window_regulator')">+ آلية رفع نافذة</button>
    <button onclick="addBody('seat_adjuster')">+ آلية ضبط مقعد</button>
    <button onclick="addBody('magnetic_catch')">+ قفل مغناطيسي</button>
    <button onclick="addBody('toggle_clamp_handle')">+ مقبض مشبك ركبة</button>
    <button onclick="addBody('pipe_wrench')">+ مفتاح أنابيب</button>
    <button onclick="addBody('torque_multiplier')">+ مضاعف عزم</button>
    <button onclick="addBody('induction_bearing_heater')">+ سخان محمل حثي</button>
    <button onclick="addBody('shaft_alignment_tool')">+ أداة محاذاة عمود</button>
    <button onclick="addBody('pulley_alignment_tool')">+ أداة محاذاة بكرات</button>
    <button onclick="addBody('machine_foundation')">+ أساس آلة</button>
    <button onclick="addBody('chemical_anchor')">+ مرساة كيميائية</button>
    <button onclick="addBody('leveling_screw')">+ مسمار تسوية</button>
    <button onclick="addBody('thermal_expansion_slide')">+ منزلق تمدد حراري</button>
    <button onclick="addBody('pipe_spring_support')">+ دعم نابضي لأنبوب</button>
    <button onclick="addBody('hydraulic_adapter')">+ مهايئ هيدروليكي</button>
    <button onclick="addBody('pneumatic_push_in_fitting')">+ وصلة هواء سريعة</button>
    <button onclick="addBody('camlock_coupling')">+ قارنة كاملوك</button>
    <button onclick="addBody('three_way_valve')">+ صمام ثلاثي الاتجاه</button>
    <button onclick="addBody('proportional_valve')">+ صمام تناسبي</button>
    <button onclick="addBody('pneumatic_guided_cylinder')">+ أسطوانة هوائية موجهة</button>
    <button onclick="addBody('pneumatic_rodless_cylinder')">+ أسطوانة هوائية بلا قضيب</button>
    <button onclick="addBody('vacuum_filter')">+ مرشح تفريغ</button>
    <button onclick="addBody('journal_bearing')">+ محمل عمود انزلاقي</button>
    <button onclick="addBody('thrust_pad_bearing')">+ محمل وسادات دفع</button>
    <button onclick="addBody('bearing_cooling_jacket')">+ غلاف تبريد محمل</button>
    <button onclick="addBody('shaft_locking_key')">+ مفتاح قفل عمود</button>
    <button onclick="addBody('withdrawal_sleeve')">+ جلبة سحب</button>
    <button onclick="addBody('threaded_flange')">+ شفة ملولبة</button>
    <button onclick="addBody('pipe_reducer')">+ مخفض قطر أنبوب</button>
    <button onclick="addBody('pipe_hanger')">+ علاقة أنابيب</button>
    <button onclick="addBody('pipe_seismic_brace')">+ دعامة زلزالية أنبوب</button>
    <button onclick="addBody('pipe_insulation_shield')">+ درع عزل أنبوب</button>
    <button onclick="addBody('pipe_manifold')">+ مجمع أنابيب</button>
    <button onclick="addBody('pipe_header')">+ رأس توزيع أنابيب</button>
    <button onclick="addBody('machine_scraper')">+ كاشط مجاري آلة</button>
    <button onclick="addBody('quick_change_toolpost')">+ حامل أداة سريع التبديل</button>
    <button onclick="addBody('ballscrew_nut')">+ صامولة مسمار كروي</button>
    <button onclick="addBody('waterjet_impeller')">+ دافع نفاث مائي</button>
    <button onclick="addBody('tractor_three_point_hitch')">+ وصلة جر ثلاثية</button>
    <button onclick="addBody('irrigation_sprinkler')">+ مرش ري دوار</button>
    <button onclick="addBody('mechanical_tachometer')">+ مقياس سرعة ميكانيكي</button>
    <button onclick="addBody('hydraulic_pullers')">+ ساحب هيدروليكي</button>
    <button onclick="addBody('press_brake_punch')">+ سن مكبس ثني</button>
    <button onclick="addBody('tube_bender_die')">+ قالب ثني أنابيب</button>
    <button onclick="addBody('weld_fume_extractor')">+ شفاط أبخرة لحام</button>
    <button onclick="addBody('air_blow_gun')">+ مسدس نفخ هواء</button>
    <button onclick="addBody('mechanical_float')">+ عوامة ميكانيكية</button>
    <button onclick="addBody('bourdon_tube_gauge')">+ مقياس أنبوب بوردون</button>
    <button onclick="addBody('height_gauge')">+ مقياس ارتفاع</button>
    <button onclick="addBody('gauge_block')">+ كتلة قياس معيارية</button>
    <button onclick="addBody('support_jack')">+ رافعة إسناد</button>
    <button onclick="addBody('pneumatic_toggle_clamp')">+ مشبك ركبة هوائي</button>
    <button onclick="addBody('bearing_separator')">+ فاصل محمل</button>
    <button onclick="addBody('laser_alignment_bracket')">+ حامل محاذاة ليزر</button>
    <button onclick="addBody('pipe_expansion_joint')">+ وصلة تمدد أنبوب</button>
    <button onclick="addBody('hydraulic_rotary_union')">+ وصلة دوارة هيدروليكية</button>
    <button onclick="addBody('pneumatic_logic_valve')">+ صمام منطق هوائي</button>
    <button onclick="addBody('foil_air_bearing')">+ محمل هوائي رقائقي</button>
    <button onclick="addBody('keyless_locking_device')">+ جهاز قفل بلا مفتاح</button>
    <button onclick="addBody('flange_adapter')">+ مهايئ شفة</button>
    <button onclick="addBody('pipe_saddle')">+ سرج أنبوب</button>
    <button onclick="addBody('machine_way_cover')">+ غطاء مجرى آلة</button>
    <button onclick="addBody('tool_changer_carousel')">+ قرص مبدل أدوات</button>
    <button onclick="addBody('rotary_table_drive')">+ محرك طاولة دوارة</button>
    <button onclick="addBody('hydraulic_power_unit')">+ وحدة قدرة هيدروليكية</button>
    <button onclick="addBody('pneumatic_power_unit')">+ وحدة قدرة هوائية</button>
    <button onclick="addBody('centrifugal_separator')">+ فاصل طرد مركزي</button>
    <button onclick="addBody('air_receiver_drain')">+ مصرف خزان هواء</button>
    <button onclick="addBody('pressure_vessel_shell')">+ جسم وعاء ضغط</button>
    <button onclick="addBody('spring_safety_valve')">+ صمام أمان زنبركي</button>
    <button onclick="addBody('pump_baseplate')">+ قاعدة مضخة</button>
    <button onclick="addBody('pump_wear_ring')">+ حلقة تآكل مضخة</button>
    <button onclick="addBody('compressor_aftercooler')">+ مبرد لاحق للضاغط</button>
    <button onclick="addBody('mixing_paddle')">+ مجداف خلط</button>
    <button onclick="addBody('screen_mesh')">+ شبكة غربال</button>
    <button onclick="addBody('silo_slide_gate')">+ بوابة منزلقة للصومعة</button>
    <button onclick="addBody('conveyor_impact_bed')">+ سرير امتصاص صدمات ناقل</button>
    <button onclick="addBody('idler_stand')">+ حامل بكرات وسيطة</button>
    <button onclick="addBody('automatic_chain_tensioner')">+ شداد سلسلة آلي</button>
    <button onclick="addBody('overspeed_governor')">+ منظم زيادة سرعة</button>
    <button onclick="addBody('emergency_pull_cord')">+ حبل إيقاف طوارئ</button>
    <button onclick="addBody('oil_sampling_valve')">+ صمام أخذ عينة زيت</button>
    <button onclick="addBody('mechanical_level_switch')">+ مفتاح مستوى ميكانيكي</button>
    <button onclick="addBody('differential_pressure_gauge')">+ مقياس فرق ضغط</button>
    <button onclick="addBody('spring_scale')">+ ميزان زنبركي</button>
    <button onclick="addBody('height_micrometer')">+ ميكرومتر ارتفاع</button>
    <button onclick="addBody('rotary_vise')">+ ملزمة دوارة</button>
    <button onclick="addBody('diamond_pin')">+ دبوس ماسي</button>
    <button onclick="addBody('fixture_tower')">+ برج تثبيت</button>
    <button onclick="addBody('welding_rotator')">+ مدور لحام</button>
    <button onclick="addBody('flashback_arrestor')">+ مانع رجوع اللهب</button>
    <button onclick="addBody('balancer_reel')">+ بكرة موازنة أدوات</button>
    <button onclick="addBody('torque_hinge')">+ مفصلة عزم</button>
    <button onclick="addBody('sliding_door_roller')">+ بكرة باب منزلق</button>
    <button onclick="addBody('seat_rail')">+ سكة مقعد</button>
    <button onclick="addBody('quarter_turn_latch')">+ قفل ربع دورة</button>
    <button onclick="addBody('chain_wrench')">+ مفتاح سلسلة</button>
    <button onclick="addBody('bearing_heater')">+ سخان محمل</button>
    <button onclick="addBody('vibration_isolator_spring')">+ نابض عزل اهتزاز</button>
    <button onclick="addBody('expansion_anchor')">+ مرساة تمددية</button>
    <button onclick="addBody('pneumatic_elbow_fitting')">+ كوع هواء</button>
    <button onclick="addBody('dry_break_coupling')">+ قارنة فصل جاف</button>
    <button onclick="addBody('four_way_valve')">+ صمام رباعي الاتجاه</button>
    <button onclick="addBody('guided_cylinder')">+ أسطوانة موجهة</button>
    <button onclick="addBody('vacuum_reservoir')">+ خزان تفريغ</button>
    <button onclick="addBody('adapter_sleeve')">+ جلبة محول</button>
    <button onclick="addBody('slip_on_flange')">+ شفة منزلقة</button>
    <button onclick="addBody('pipe_drain_point')">+ نقطة تصريف أنبوب</button>
    <button onclick="addBody('tailstock_center')">+ سن غراب متحرك</button>
    <button onclick="addBody('linear_scale')">+ مسطرة قياس خطية</button>
    <button onclick="addBody('marine_steering_linkage')">+ وصلة توجيه بحرية</button>
    <button onclick="addBody('agricultural_coulter')">+ قرص فتح تربة</button>
    <button onclick="addBody('wind_vane')">+ ريشة اتجاه الرياح</button>
    <button onclick="addBody('mechanical_force_gauge')">+ مقياس قوة ميكانيكي</button>
    <button onclick="addBody('arbor_press_frame')">+ هيكل مكبس عمودي</button>
    <button onclick="addBody('wire_drawing_die')">+ قالب سحب أسلاك</button>
    <button onclick="addBody('welding_rotator_roller')">+ بكرة مدور لحام</button>
    <button onclick="addBody('vacuum_workholding')">+ قاعدة تثبيت بالتفريغ</button>
    <button onclick="addBody('tool_break_sensor')">+ حساس كسر أداة</button>
    <button onclick="addBody('industrial_fan')">+ مروحة صناعية</button>
    <button onclick="addBody('screw_pump')">+ مضخة لولبية</button>
    <button onclick="addBody('static_mixer')">+ خلاط ساكن</button>
    <button onclick="addBody('bucket_wheel')">+ عجلة دلاء</button>
    <button onclick="addBody('conveyor_hopper')">+ قادوس ناقل</button>
    <button onclick="addBody('rubber_roller')">+ بكرة مطاطية</button>
    <button onclick="addBody('spring_loaded_idler')">+ بكرة وسيطة زنبركية</button>
    <button onclick="addBody('mechanical_pressure_switch')">+ مفتاح ضغط ميكانيكي</button>
    <button onclick="addBody('mechanical_thermometer')">+ ميزان حرارة ميكانيكي</button>
    <button onclick="addBody('thread_pitch_gauge')">+ مقياس خطوة قلاوظ</button>
    <button onclick="addBody('modular_vise')">+ ملزمة معيارية</button>
    <button onclick="addBody('workholding_v_block')">+ كتلة V تثبيت</button>
    <button onclick="addBody('agricultural_tine')">+ سن عزاقة</button>
    <button onclick="addBody('anemometer_cup')">+ كؤوس مقياس الرياح</button>
    <button onclick="addBody('mechanical_power_takeoff')">+ مأخذ قدرة ميكانيكي</button>
    <button onclick="addBody('hydraulic_hand_pump')">+ مضخة يدوية هيدروليكية</button>
    <button onclick="addBody('rotary_lobe_pump')">+ مضخة فصوص دوارة</button>
    <button onclick="addBody('mechanical_agitator_shaft')">+ عمود خلاط ميكانيكي</button>
    <button onclick="addBody('filter_bag_housing')">+ بيت كيس ترشيح</button>
    <button onclick="addBody('rotary_screen')">+ غربال دوار</button>
    <button onclick="addBody('conveyor_skirt')">+ حاجز جانبي للناقل</button>
    <button onclick="addBody('nip_roller')">+ بكرة ضغط</button>
    <button onclick="addBody('electromagnetic_clutch')">+ قابض كهرومغناطيسي</button>
    <button onclick="addBody('mechanical_door_interlock')">+ قفل باب ميكانيكي</button>
    <button onclick="addBody('lubrication_metering_valve')">+ صمام قياس تشحيم</button>
    <button onclick="addBody('float_level_gauge')">+ مقياس مستوى عوامة</button>
    <button onclick="addBody('vernier_height_gauge')">+ مقياس ارتفاع ورني</button>
    <button onclick="addBody('adjustable_vise')">+ ملزمة قابلة للضبط</button>
    <button onclick="addBody('fixture_locator')">+ محدد موضع قطعة</button>
    <button onclick="addBody('gas_cylinder_cart')">+ عربة أسطوانة غاز</button>
    <button onclick="addBody('overhead_tool_rail')">+ سكة أدوات علوية</button>
    <button onclick="addBody('piano_hinge')">+ مفصلة بيانو</button>
    <button onclick="addBody('window_lifter_motor')">+ محرك رافع نافذة</button>
    <button onclick="addBody('compression_latch')">+ قفل ضغط</button>
    <button onclick="addBody('impact_socket')">+ لقمة صدمات</button>
    <button onclick="addBody('soft_foot_shim')">+ صفيحة تصحيح قدم</button>
    <button onclick="addBody('pipe_anchor_support')">+ مرتكز تثبيت أنبوب</button>
    <button onclick="addBody('hydraulic_elbow')">+ كوع هيدروليكي</button>
    <button onclick="addBody('servo_hydraulic_valve')">+ صمام سيرفو هيدروليكي</button>
    <button onclick="addBody('pneumatic_mini_cylinder')">+ أسطوانة هوائية صغيرة</button>
    <button onclick="addBody('vacuum_regulator')">+ منظم تفريغ</button>
    <button onclick="addBody('hydraulic_swivel')">+ مفصل دوار هيدروليكي</button>
    <button onclick="addBody('pipe_wall_sleeve')">+ جلبة عبور جدار</button>
    <button onclick="addBody('machine_bed_extension')">+ امتداد قاعدة آلة</button>
    <button onclick="addBody('pto_guard')">+ غطاء مأخذ قدرة</button>
    <button onclick="addBody('wind_turbine_hub')">+ محور توربين رياح</button>
    <button onclick="addBody('torque_meter')">+ مقياس عزم</button>
    <button onclick="addBody('gear_puller')">+ ساحب ترس</button>
    <button onclick="addBody('stamping_die')">+ قالب كبس</button>
    <button onclick="addBody('tube_expander')">+ موسع أنابيب</button>
    <button onclick="addBody('mechanical_depth_stop')">+ محدد عمق ميكانيكي</button>
    <button onclick="addBody('centrifugal_fan')">+ مروحة طرد مركزي</button>
    <button onclick="addBody('progressive_cavity_pump')">+ مضخة تجويف متقدم</button>
    <button onclick="addBody('agitator_shaft')">+ عمود خلاط</button>
    <button onclick="addBody('filter_cartridge')">+ خرطوشة ترشيح</button>
    <button onclick="addBody('rotary_airlock_valve')">+ صمام قفل هوائي دوار</button>
    <button onclick="addBody('conveyor_plow')">+ محراث تحويل ناقل</button>
    <button onclick="addBody('feed_roll')">+ أسطوانة تغذية</button>
    <button onclick="addBody('centrifugal_governor_weight')">+ ثقل منظم طرد مركزي</button>
    <button onclick="addBody('safety_light_curtain_mount')">+ حامل ستارة ضوئية</button>
    <button onclick="addBody('automatic_lubricator')">+ مشحم آلي</button>
    <button onclick="addBody('sight_level_column')">+ عمود بيان مستوى</button>
    <button onclick="addBody('venturi_meter')">+ مقياس فنتوري</button>
    <button onclick="addBody('feeler_gauge')">+ مقياس خلوص</button>
    <button onclick="addBody('step_block')">+ كتلة درجات</button>
    <button onclick="addBody('fixture_base')">+ قاعدة عدة تثبيت</button>
    <button onclick="addBody('gas_hose_reel')">+ بكرة خرطوم غاز</button>
    <button onclick="addBody('tool_cable_retractor')">+ ساحب كابل أداة</button>
    <button onclick="addBody('lift_off_hinge')">+ مفصلة قابلة للفك</button>
    <button onclick="addBody('window_regulator_gear')">+ ترس آلية رفع نافذة</button>
    <button onclick="addBody('slam_latch')">+ مزلاج إغلاق تلقائي</button>
    <button onclick="addBody('breaker_bar')">+ ذراع فك براغي</button>
    <button onclick="addBody('bearing_mounting_tool')">+ أداة تركيب محمل</button>
    <button onclick="addBody('pipe_variable_support')">+ دعم متغير الحمل لأنبوب</button>
    <button onclick="addBody('pneumatic_tee_fitting')">+ وصلة T هواء</button>
    <button onclick="addBody('compact_cylinder')">+ أسطوانة مدمجة</button>
    <button onclick="addBody('vacuum_breaker')">+ قاطع تفريغ</button>
    <button onclick="addBody('fluid_film_bearing')">+ محمل غشاء مائع</button>
    <button onclick="addBody('pipe_roller_support')">+ حامل بكرات أنبوب</button>
    <button onclick="addBody('machine_tool_changer')">+ مبدل أدوات آلة</button>
    <button onclick="addBody('tractor_drawbar')">+ قضيب جر جرار</button>
    <button onclick="addBody('irrigation_valve')">+ صمام ري</button>
    <button onclick="addBody('press_ram')">+ مكبس ضاغط</button>
    <button onclick="addBody('metal_shear_blade')">+ شفرة قص معادن</button>
    <button onclick="addBody('welding_positioner_chuck')">+ ظرف منصة لحام</button>
    <button onclick="addBody('fixture_clamp_arm')">+ ذراع مشبك تثبيت</button>
    <button onclick="addBody('machine_work_light_mount')">+ حامل مصباح آلة</button>
    <button onclick="addBody('rotary_damper')">+ مخمّد دوراني</button>
    <button onclick="addBody('hydraulic_pump_drive')">+ وصلة قيادة مضخة هيدروليكية</button>
    <button onclick="addBody('pneumatic_air_prep')">+ وحدة تجهيز هواء</button>
    <button onclick="addBody('pipe_spring_hanger')">+ علاقة زنبركية لأنبوب</button>
    <button onclick="addBody('pipe_support_shoe')">+ حذاء دعم أنبوب</button>
    <button onclick="addBody('gearbox_mount')">+ حامل علبة تروس</button>
    <button onclick="addBody('engine_mount_bracket')">+ حامل تثبيت المحرك</button>
    <button onclick="addBody('gearbox_oil_pump')">+ مضخة زيت علبة تروس</button>
    <button onclick="addBody('marine_propeller')">+ مروحة سفينة</button>
    <button onclick="addBody('tractor_pto_clutch')">+ قابض مأخذ قدرة جرار</button>
    <button onclick="addBody('wind_turbine_nacelle')">+ حاضنة توربين رياح</button>
    <button onclick="addBody('hydraulic_press_ram')">+ مكبس هيدروليكي</button>
    <button onclick="addBody('extruder_barrel')">+ أسطوانة بثق</button>
    <button onclick="addBody('welding_table_clamp')">+ مشبك طاولة لحام</button>
    <button onclick="addBody('pneumatic_tool_balancer')">+ موازن أداة هوائي</button>
    <button onclick="addBody('sliding_window_track')">+ سكة نافذة منزلقة</button>
    <button onclick="addBody('seat_recliner')">+ آلية إمالة مقعد</button>
    <button onclick="addBody('overcenter_latch')">+ مزلاج تجاوز المركز</button>
    <button onclick="addBody('ratchet_extension')">+ امتداد سقاطة</button>
    <button onclick="addBody('rotor_balance_weight')">+ ثقل موازنة دوار</button>
    <button onclick="addBody('pipe_snubber')">+ مخمّد أنبوب</button>
    <button onclick="addBody('hydraulic_bulkhead_fitting')">+ وصلة جدار هيدروليكية</button>
    <button onclick="addBody('pneumatic_rotary_actuator')">+ مشغل دوار هوائي</button>
    <button onclick="addBody('pneumatic_cushion_cylinder')">+ أسطوانة هوائية مخمدة</button>
    <button onclick="addBody('bearing_oil_bath')">+ حوض زيت محمل</button>
    <button onclick="addBody('shaft_locking_device')">+ جهاز قفل عمود</button>
    <button onclick="addBody('lap_joint_flange')">+ شفة وصلة حرة</button>
    <button onclick="addBody('pipe_trunnion')">+ محور ارتكاز أنبوب</button>
    <button onclick="addBody('machine_chip_breaker')">+ كاسر رايش</button>
    <button onclick="addBody('agricultural_roller')">+ أسطوانة زراعية</button>
    <button onclick="addBody('mechanical_load_indicator')">+ مؤشر حمل ميكانيكي</button>
    <button onclick="addBody('hydraulic_test_point')">+ نقطة اختبار هيدروليكية</button>
    <button onclick="addBody('screw_jack_gearbox')">+ علبة تروس رافعة لولبية</button>
    <button onclick="addBody('welding_cable_hanger')">+ حامل كابل لحام</button>
    <button onclick="addBody('marine_shaft_seal')">+ مانع تسرب عمود بحري</button>
    <button onclick="addBody('seed_meter_drive')">+ نظام قيادة موزع بذور</button>
    <button onclick="addBody('hydraulic_hand_valve')">+ صمام يدوي هيدروليكي</button>
    <button onclick="addBody('pneumatic_muffler')">+ كاتم هواء</button>
    <button onclick="addBody('bearing_end_cover')">+ غطاء نهاية محمل</button>
    <button onclick="addBody('orifice_plate')">+ صفيحة فتحة معايرة</button>
    <button onclick="addBody('pipe_guide_support')">+ مرشد أنبوب</button>
    <button onclick="addBody('machine_way_bellows')">+ منفاخ حماية مجرى آلة</button>
    <button onclick="addBody('cnc_tool_pot')">+ حامل أداة CNC</button>
    <button onclick="addBody('agricultural_disc_harrow')">+ قرص محراث مسنن</button>
    <button onclick="addBody('hydraulic_power_pack')">+ حزمة قدرة هيدروليكية</button>
    <button onclick="addBody('press_brake_die')">+ قالب مكبس ثني</button>
    <button onclick="addBody('welding_torch_holder')">+ حامل شعلة لحام</button>
    <button onclick="addBody('air_receiver')">+ خزان هواء مضغوط</button>
    <button onclick="addBody('mechanical_float_valve')">+ صمام عوامة ميكانيكي</button>
    <button onclick="addBody('flow_orifice_meter')">+ مقياس تدفق بفتحة</button>
    <button onclick="addBody('parallel_block')">+ كتلة توازٍ</button>
    <button onclick="addBody('pipe_expansion_bellows')">+ منفاخ تمدد أنبوب</button>
    <button onclick="addBody('rotary_union')">+ وصلة دوارة</button>
    <button onclick="addBody('wind_turbine_pitch_bearing')">+ محمل ضبط ريش توربين</button>
    <button onclick="addBody('mechanical_spring_scale')">+ ميزان زنبركي ميكانيكي</button>
    <button onclick="addBody('hydraulic_cylinder_mount')">+ حامل أسطوانة هيدروليكية</button>
    <button onclick="addBody('machine_fixture_plate')">+ لوحة تثبيت آلة</button>
    <button onclick="addBody('marine_thrust_bearing')">+ محمل دفع بحري</button>
    <button onclick="addBody('agricultural_pto_shaft')">+ عمود قدرة زراعي</button>
  </div>

  <div class="toolbar" id="tools6">
    <!-- مكونات ميكانيكية إضافية موسعة -->
    <button onclick="addBody('frame')">+ هيكل ميكانيكي</button>
    <button onclick="addBody('base_plate')">+ لوحة قاعدة</button>
    <button onclick="addBody('mounting_bracket')">+ حامل تثبيت</button>
    <button onclick="addBody('angle_bracket')">+ زاوية تثبيت</button>
    <button onclick="addBody('flange')">+ شفة ربط</button>
    <button onclick="addBody('spacer')">+ فاصل ميكانيكي</button>
    <button onclick="addBody('washer')">+ وردة معدنية</button>
    <button onclick="addBody('bolt')">+ مسمار ربط</button>
    <button onclick="addBody('nut')">+ صامولة</button>
    <button onclick="addBody('stud')">+ قضيب ملولب</button>
    <button onclick="addBody('threaded_rod')">+ قضيب قلاوظ</button>
    <button onclick="addBody('keyway')">+ مجرى مفتاح</button>
    <button onclick="addBody('shaft_key')">+ مفتاح عمود</button>
    <button onclick="addBody('circlip')">+ حلقة تثبيت</button>
    <button onclick="addBody('retaining_ring')">+ حلقة حجز</button>
    <button onclick="addBody('bushing')">+ جلبة</button>
    <button onclick="addBody('sleeve_bearing')">+ محمل انزلاقي</button>
    <button onclick="addBody('thrust_bearing')">+ محمل دفع</button>
    <button onclick="addBody('pillow_block')">+ بيت محمل قائم</button>
    <button onclick="addBody('shaft_collar')">+ طوق عمود</button>
    <button onclick="addBody('splined_shaft')">+ عمود مسنن طولي</button>
    <button onclick="addBody('flexible_shaft')">+ عمود مرن</button>
    <button onclick="addBody('chain_guide')">+ دليل سلسلة</button>
    <button onclick="addBody('belt_guide')">+ دليل حزام</button>
    <button onclick="addBody('belt_guard')">+ غطاء حزام</button>
    <button onclick="addBody('gear_guard')">+ غطاء تروس</button>
    <button onclick="addBody('shaft_guard')">+ غطاء عمود</button>
    <button onclick="addBody('mechanical_stop')">+ محدد حركة</button>
    <button onclick="addBody('buffer_stop')">+ مصد نهاية</button>
    <button onclick="addBody('torsion_hinge')">+ مفصلة زنبركية</button>
    <button onclick="addBody('gas_spring')">+ نابض غازي</button>
    <button onclick="addBody('extension_spring')">+ نابض شد</button>
    <button onclick="addBody('compression_spring')">+ نابض ضغط</button>
    <button onclick="addBody('disc_spring')">+ نابض قرصي</button>
    <button onclick="addBody('wave_spring')">+ نابض متموج</button>
    <button onclick="addBody('rubber_bumper')">+ مصد مطاطي</button>
    <button onclick="addBody('vibration_mount')">+ قاعدة عزل اهتزاز</button>
    <button onclick="addBody('leveling_foot')">+ قدم ضبط</button>
    <button onclick="addBody('caster_wheel')">+ عجلة دوارة حرة</button>
    <button onclick="addBody('track_roller')">+ بكرة مسار</button>
    <button onclick="addBody('idler_roller')">+ أسطوانة حرة</button>
    <button onclick="addBody('guide_roller')">+ أسطوانة توجيه</button>
    <button onclick="addBody('linear_stop')">+ محدد خطي</button>
    <button onclick="addBody('drawer_slide')">+ سكة انزلاق</button>
    <button onclick="addBody('telescopic_shaft')">+ عمود تلسكوبي</button>
    <button onclick="addBody('universal_bellows')">+ غطاء منفاخ</button>
    <button onclick="addBody('bellows')">+ منفاخ مرن</button>
    <button onclick="addBody('pipe_elbow')">+ كوع أنبوب</button>
    <button onclick="addBody('pipe_tee')">+ وصلة أنبوب T</button>
    <button onclick="addBody('pipe_union')">+ وصلة فك وتركيب</button>
    <button onclick="addBody('hose')">+ خرطوم مرن</button>
    <button onclick="addBody('quick_coupler')">+ وصلة سريعة</button>
    <button onclick="addBody('pipe_clamp')">+ مشبك أنبوب</button>
    <button onclick="addBody('sight_glass')">+ نافذة فحص</button>
    <button onclick="addBody('oil_sump')">+ حوض زيت</button>
    <button onclick="addBody('grease_nipple')">+ بلف تشحيم</button>
    <button onclick="addBody('lubrication_line')">+ خط تزييت</button>
    <button onclick="addBody('mechanical_counter')">+ عداد ميكانيكي</button>
    <button onclick="addBody('torque_limiter')">+ محدد عزم</button>
    <button onclick="addBody('overrunning_clutch')">+ قابض حر</button>
    <button onclick="addBody('centrifugal_clutch')">+ قابض طرد مركزي</button>
    <button onclick="addBody('brake_drum')">+ طبلة فرامل</button>
    <button onclick="addBody('brake_shoe')">+ حذاء فرامل</button>
    <button onclick="addBody('brake_band')">+ شريط فرامل</button>
    <button onclick="addBody('flyweight')">+ ثقل طرد مركزي</button>
    <button onclick="addBody('balance_weight')">+ ثقل موازنة</button>
    <button onclick="addBody('vibration_damper')">+ مخمّد اهتزاز</button>
    <button onclick="addBody('torsional_damper')">+ مخمّد التواء</button>
    <button onclick="addBody('pendulum_governor')">+ منظم بندولي</button>
    <button onclick="addBody('ratchet_wheel')">+ عجلة سقاطة</button>
    <button onclick="addBody('index_pin')">+ دبوس تقسيم</button>
    <button onclick="addBody('detent')">+ قفل تعشيق</button>
    <button onclick="addBody('toggle_clamp')">+ مشبك قلاب</button>
    <button onclick="addBody('quick_release_pin')">+ دبوس تحرير سريع</button>
    <button onclick="addBody('linear_actuator_mount')">+ حامل مشغل خطي</button>
    <button onclick="addBody('hydraulic_hose')">+ خرطوم هيدروليكي</button>
    <button onclick="addBody('pneumatic_hose')">+ خرطوم هوائي</button>
    <button onclick="addBody('hydraulic_reservoir')">+ خزان هيدروليكي</button>
    <button onclick="addBody('pneumatic_filter')">+ مرشح هوائي</button>
    <button onclick="addBody('pneumatic_lubricator')">+ مزيت هوائي</button>
    <button onclick="addBody('air_dryer')">+ مجفف هواء</button>
    <button onclick="addBody('vacuum_ejector')">+ قاذف تفريغ</button>
    <button onclick="addBody('hydraulic_orbit_motor')">+ محرك مداري هيدروليكي</button>
    <button onclick="addBody('flow_divider')">+ مقسم تدفق</button>
    <button onclick="addBody('pressure_reducing_valve')">+ صمام تخفيض ضغط</button>
    <button onclick="addBody('sequence_valve')">+ صمام تسلسلي</button>
    <button onclick="addBody('shuttle_valve')">+ صمام تحويل</button>
    <button onclick="addBody('needle_valve')">+ صمام إبرة</button>
    <button onclick="addBody('butterfly_valve')">+ صمام فراشة</button>
    <button onclick="addBody('ball_valve')">+ صمام كروي</button>
    <button onclick="addBody('gate_valve')">+ صمام بوابة</button>
    <button onclick="addBody('pneumatic_gripper')">+ قابض هوائي</button>
    <button onclick="addBody('rotary_actuator')">+ مشغل دوار</button>
    <button onclick="addBody('linear_slide')">+ منزلق خطي</button>
    <button onclick="addBody('cross_slide')">+ منزلق عرضي</button>
    <button onclick="addBody('machine_table')">+ طاولة آلة</button>
    <button onclick="addBody('machine_column')">+ عمود آلة</button>
    <button onclick="addBody('machine_bed')">+ سرير مخرطة</button>
    <button onclick="addBody('tailstock')">+ غراب متحرك</button>
    <button onclick="addBody('chuck')">+ ظرف تثبيت</button>
    <button onclick="addBody('collet')">+ قميط تثبيت</button>
    <button onclick="addBody('vise_jaw')">+ فك منجلة</button>
    <button onclick="addBody('angle_plate')">+ لوح زاوية</button>
    <button onclick="addBody('fixture_plate')">+ لوح تجهيز</button>
    <button onclick="addBody('drill_press')">+ مثقاب عمودي</button>
    <button onclick="addBody('bandsaw')">+ منشار شريطي</button>
    <button onclick="addBody('grinder')">+ آلة تجليخ</button>
    <button onclick="addBody('milling_table')">+ طاولة تفريز</button>
    <button onclick="addBody('cnc_axis')">+ محور CNC</button>
    <button onclick="addBody('linear_motor')">+ محرك خطي</button>
    <button onclick="addBody('rotary_encoder')">+ مشفّر دوار</button>
    <button onclick="addBody('limit_bumper')">+ مصد مفتاح حدي</button>
    <button onclick="addBody('safety_cover')">+ غطاء حماية</button>
    <button onclick="addBody('guard_door')">+ باب حماية</button>
    <button onclick="addBody('interlock_switch')">+ مفتاح تعشيق أمان</button>
    <button onclick="addBody('mechanical_fuse')">+ وصلة قص أمان</button>
    <button onclick="addBody('shear_pin')">+ مسمار قص</button>
    <button onclick="addBody('lifting_eye')">+ حلقة رفع</button>
    <button onclick="addBody('shackle')">+ قيد رفع</button>
    <button onclick="addBody('pulley_block')">+ مجموعة بكرات</button>
    <button onclick="addBody('cable_drum')">+ أسطوانة كابل</button>
    <button onclick="addBody('wire_rope')">+ حبل سلكي</button>
    <button onclick="addBody('cable_tensioner')">+ شداد كابل</button>
    <button onclick="addBody('screw_jack')">+ رافعة لولبية</button>
    <button onclick="addBody('worm_jack')">+ رافعة دودية</button>
    <button onclick="addBody('chain_tensioner')">+ شداد سلسلة</button>
    <button onclick="addBody('track_link')">+ وصلة جنزير</button>
    <button onclick="addBody('track_sprocket')">+ مسنن جنزير</button>
    <button onclick="addBody('rubber_track')">+ جنزير مطاطي</button>
    <button onclick="addBody('wheel_hub')">+ صرة عجلة</button>
    <button onclick="addBody('axle')">+ محور عجلات</button>
    <button onclick="addBody('stub_axle')">+ محور قصير</button>
    <button onclick="addBody('kingpin')">+ مسمار محور توجيه</button>
    <button onclick="addBody('tie_rod')">+ ذراع توجيه</button>
    <button onclick="addBody('steering_rack')">+ جريدة توجيه</button>
    <button onclick="addBody('steering_pinion')">+ ترس توجيه</button>
    <button onclick="addBody('suspension_arm')">+ ذراع تعليق</button>
    <button onclick="addBody('control_arm')">+ ذراع تحكم</button>
    <button onclick="addBody('ball_joint')">+ مفصل كروي</button>
    <button onclick="addBody('rod_end_bearing')">+ محمل طرف قضيب</button>
    <button onclick="addBody('rubber_bush')">+ جلبة مطاطية</button>
    <button onclick="addBody('stabilizer_bar')">+ قضيب اتزان</button>
    <button onclick="addBody('suspension_spring')">+ نابض تعليق</button>
    <button onclick="addBody('damper_mount')">+ حامل ممتص صدمات</button>
    <button onclick="addBody('engine_mount')">+ حامل محرك</button>
    <button onclick="addBody('gear_selector')">+ ذراع اختيار تروس</button>
    <button onclick="addBody('shift_fork')">+ شوكة تعشيق</button>
    <button onclick="addBody('synchromesh')">+ مزامن تروس</button>
    <button onclick="addBody('planet_carrier')">+ حامل تروس كوكبية</button>
    <button onclick="addBody('sun_gear')">+ ترس شمسي</button>
    <button onclick="addBody('ring_gear')">+ ترس حلقي</button>
    <button onclick="addBody('planet_gear')">+ ترس كوكبي صغير</button>
    <button onclick="addBody('bevel_pinion')">+ ترس مخروطي صغير</button>
    <button onclick="addBody('crown_gear')">+ ترس تاجي</button>
    <button onclick="addBody('hypoid_gear')">+ ترس هايبود</button>
    <button onclick="addBody('spur_gear')">+ ترس مستقيم</button>
    <button onclick="addBody('double_helical_gear')">+ ترس حلزوني مزدوج</button>
    <button onclick="addBody('gear_train')">+ مجموعة تروس</button>
    <button onclick="addBody('gear_pinion')">+ ترس قائد صغير</button>
    <button onclick="addBody('friction_disc')">+ قرص احتكاك</button>
    <button onclick="addBody('clutch_plate')">+ صفيحة قابض</button>
    <button onclick="addBody('pressure_plate')">+ صفيحة ضغط</button>
    <button onclick="addBody('release_bearing')">+ محمل تحرير قابض</button>
    <button onclick="addBody('one_way_bearing')">+ محمل اتجاه واحد</button>
    <button onclick="addBody('needle_bearing')">+ محمل إبر</button>
    <button onclick="addBody('roller_bearing')">+ محمل أسطواني</button>
    <button onclick="addBody('spherical_bearing')">+ محمل كروي ذاتي المحاذاة</button>
    <button onclick="addBody('bearing_seal')">+ مانع غبار المحمل</button>
    <button onclick="addBody('shaft_encoder')">+ مشفّر عمود</button>
    <button onclick="addBody('torque_sensor')">+ حساس عزم</button>
    <button onclick="addBody('force_sensor')">+ حساس قوة</button>
    <button onclick="addBody('vibration_sensor')">+ حساس اهتزاز</button>
    <button onclick="addBody('rpm_sensor')">+ حساس سرعة دوران</button>
    <button onclick="addBody('pressure_transducer')">+ مرسل ضغط</button>
    <button onclick="addBody('flow_sensor')">+ حساس تدفق</button>
    <button onclick="addBody('oil_level_sensor')">+ حساس مستوى زيت</button>
    <button onclick="addBody('temperature_probe')">+ مسبار حرارة</button>
    <button onclick="addBody('mechanical_thermostat')">+ ثرموستات ميكانيكي</button>
    <button onclick="addBody('centrifugal_pump')">+ مضخة طرد مركزي</button>
    <button onclick="addBody('gear_pump')">+ مضخة تروس</button>
    <button onclick="addBody('piston_pump')">+ مضخة مكبسية</button>
    <button onclick="addBody('diaphragm_pump')">+ مضخة غشائية</button>
    <button onclick="addBody('peristaltic_pump')">+ مضخة تمعجية</button>
    <button onclick="addBody('hydraulic_filter_housing')">+ بيت مرشح هيدروليكي</button>
    <button onclick="addBody('oil_separator')">+ فاصل زيت</button>
    <button onclick="addBody('air_oil_separator')">+ فاصل زيت وهواء</button>
    <button onclick="addBody('cooling_fan_shroud')">+ غطاء مروحة تبريد</button>
    <button onclick="addBody('impeller')">+ دافع مضخة</button>
    <button onclick="addBody('volute_casing')">+ غلاف حلزوني</button>
    <button onclick="addBody('diffuser')">+ ناشر تدفق</button>
    <button onclick="addBody('water_turbine_runner')">+ دوار توربين مائي</button>
    <button onclick="addBody('steam_turbine_stage')">+ مرحلة توربين بخاري</button>
    <button onclick="addBody('gas_turbine_compressor')">+ ضاغط توربين غازي</button>
    <button onclick="addBody('exhaust_pipe')">+ أنبوب عادم</button>
    <button onclick="addBody('intake_manifold')">+ مجمع سحب</button>
    <button onclick="addBody('throttle_body')">+ بوابة خانق</button>
    <button onclick="addBody('flywheel_ring_gear')">+ ترس حدافة</button>
    <button onclick="addBody('timing_belt')">+ حزام توقيت</button>
    <button onclick="addBody('timing_chain')">+ سلسلة توقيت</button>
    <button onclick="addBody('valve_spring')">+ نابض صمام</button>
    <button onclick="addBody('rocker_arm')">+ ذراع هزاز</button>
    <button onclick="addBody('pushrod')">+ قضيب دفع</button>
    <button onclick="addBody('tappet')">+ رافع صمام</button>
    <button onclick="addBody('engine_block')">+ كتلة محرك</button>
    <button onclick="addBody('oil_filter')">+ مرشح زيت محرك</button>
    <button onclick="addBody('fuel_pump')">+ مضخة وقود</button>
    <button onclick="addBody('water_jacket')">+ قميص تبريد</button>
    <button onclick="addBody('radiator_fan')">+ مروحة مشعاع</button>
    <button onclick="addBody('thermostatic_valve')">+ صمام حراري</button>
    <button onclick="addBody('heat_sink')">+ مشتت حراري</button>
  </div>

  <div class="toolbar" id="tools2">
    <select id="slot"><option value="1">خانة 1</option><option value="2">خانة 2</option><option value="3">خانة 3</option></select>
    <button onclick="saveScene()">💾 حفظ</button>
    <button onclick="loadSaved()">📂 تحميل</button>
    <button onclick="exportImage()">🖼 صورة</button>
    <button onclick="undo()">↩ تراجع</button>
  </div>

</div> <!-- نهاية حاوية الأدوات -->

<div id="stage">
  <canvas id="cv"></canvas>
  <div id="props"><div class="ph"><b id="pTitle"></b><button onclick="hideProps()">إغلاق</button></div><div id="pFields"></div></div>
  <div id="out" onclick="this.style.display='none'"></div>
</div>
<div id="ai">
  <button id="btnMic" onclick="toggleVoice()" title="تحدث">🎤</button>
  <input id="aiText" placeholder="مثال: صمم نظام تروس مع محرك وجريدة">
  <button id="btnGen" class="primary" onclick="askGenerate()">ارسم</button>
  <button id="btnExp" onclick="askExplain()">اشرح</button>
  <button id="btnFix" onclick="askFix()">أصلح</button>
</div>
<script src="robot_parts.js"></script>
<script src="robot_physics.js"></script>
<script>
var W = 300, H = 300, dpr = window.devicePixelRatio || 1;
var PX_PER_M = 100;            // 100 بكسل = 1 متر
var G = 9.8 * PX_PER_M;        // الجاذبية بالبكسل/ث²
var bodies = [], paused = false, sel = null, drag = null, uid = 1;
var busy = false, busyTimer = null, last = 0, acc = 0;
var GROUND = 10, E_BALL = 0.6, E_WHEEL = 0.3, BOB_R = 12, MESH_GAP = 14;
var MU = 0.8, ROLL_RES = 0.5;                 // احتكاك الأرض ومقاومة التدحرج
var PITCH = 2 * Math.PI * 3.3;                // خطوة الأسنان (تتوافق مع عدد أسنان الترس)

function resize() {
  var r = cv.getBoundingClientRect();
  W = Math.max(50, r.width); H = Math.max(50, r.height);
  cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}
window.addEventListener("resize", resize);

function setG(v) {
  v = num(v, 9.8, 0, 20);
  G = v * PX_PER_M;
  document.getElementById("gv").textContent = v.toFixed(1);
}
function togglePause() {
  paused = !paused;
  document.getElementById("btnPause").textContent = paused ? "▶" : "⏸";
}

function mk(type, x, y, o) {
  var b = { id: uid++, type: type, x: x, y: y, vx: 0, vy: 0, angle: 0, w: 0, rpm: 0, size: 30,
            k: 60, rest: 90, bx: x, by: y, bvx: 0, bvy: 0, len: 120, th: 0, om: 0, seen: false,
            fixed: (type === "ball" || type === "wheel" || type === "rod" || type === "weight") ? false : true,
            ex: x, ey: y, ox: x, oy: y, eox: x, eoy: y, at: null, bt: null,
            state: true, val: 0, ecc: 12, spd: 1, ori: 0, ph: -Math.PI / 2,
            volt: 12, deg: 0, fw: 0, hit: false };
  if (type === "motor") { b.size = 28; b.rpm = 30; }
  else if (type === "dc_motor") { b.size = 28; b.rpm = 30; b.volt = 12; }
  else if (type === "gear") { b.size = 40; }
  else if (type === "worm") { b.size = 20; }
  else if (type === "bevel") { b.size = 30; }
  else if (type === "flywheel") { b.size = 45; }
  else if (type === "pulley") { b.size = 34; }
  else if (type === "ball") { b.size = 18; }
  else if (type === "wheel") { b.size = 22; }
  else if (type === "weight") { b.size = 18; }
  else if (type === "anchor") { b.size = 8; }
  else if (type === "beam") { b.len = 150; b.size = 14; }
  else if (type === "pendulum") { b.th = 0.9; }
  else if (type === "rack") { b.len = 160; }
  else if (type === "pump") { b.size = 24; b.rpm = 30; }
  else if (type === "piston") { b.len = 60; }
  else if (type === "valve") { b.size = 16; }
  else if (type === "reservoir") { b.size = 60; b.len = 90; b.val = 0.6; }
  else if (type === "cam") { b.size = 26; b.ecc = 12; b.rpm = 30; }
  else if (type === "crank") { b.size = 10; b.len = 45; b.rpm = 30; }
  else if (type === "actuator") { b.rest = 50; b.len = 110; b.deg = 0; }
  else if (type === "slider") { b.size = 16; b.len = 140; b.k = 40; }
  else if (type === "limit_switch") { b.size = 14; }
  else if (type === "hydraulic_cylinder") { b.len = 110; b.size = 22; b.spd = 1; b.val = 0.15; }
  else if (type === "hydraulic_motor") { b.size = 24; b.rpm = 0; }
  else if (type === "air_tank") { b.len = 90; b.size = 55; b.pressure = 4; }
  else if (type === "compressor") { b.size = 26; b.rpm = 0; b.pressure = 0; }
  else if (type === "spring_damper") { b.len = 100; b.size = 20; b.k = 80; b.damp = 3; }
  else if (type === "torsion_spring") { b.size = 28; b.k = 45; }
  else if (type === "brake") { b.size = 24; b.state = true; }
  else if (type === "clutch") { b.size = 24; b.state = true; }
  else if (type === "robot_base") { b.size = 34; b.len = 92; b.fixed = false; b.cmdV = 0; b.cmdW = 0; b.heading = 0; b.battery = 100; b.autonomy = false; }
  else if (type === "robot_joint") { b.size = 14; b.angle = 0; b.minAngle = -90; b.maxAngle = 90; b.fixed = true; }
  else if (type === "robot_wheel") { b.size = 18; b.rpm = 0; b.fixed = true; }
  else if (type === "robot_servo") { b.size = 19; b.deg = 0; b.minAngle = -90; b.maxAngle = 90; }
  else if (type === "robot_battery") { b.size = 20; b.volt = 12; b.capacity = 2200; b.charge = 100; }
  else if (type === "robot_controller") { b.size = 23; b.state = true; }
  else if (type === "motor_driver") { b.size = 22; b.volt = 12; b.state = true; }
  else if (type === "lidar" || type === "ultrasonic" || type === "robot_camera" || type === "imu" || type === "line_sensor") { b.size = 15; b.range = type === "lidar" ? 150 : 90; }
  else if (type === "robot_leg" || type === "arm_link") { b.size = 12; b.len = 58; b.deg = 0; }
  else if (type === "robot_track") { b.size = 20; b.len = 95; }
  else if (type === "drone_rotor") { b.size = 20; b.rpm = 0; }
  else if (TYPES.indexOf(type) >= 0) { b.size = 24; b.len = 90; b.rpm = 0; }
  o = o || {};
  for (var key in o) { if (o.hasOwnProperty(key)) b[key] = o[key]; }
  if (type === "spring") { b.bx = b.x; b.by = b.y + b.rest * 1.3; }
  if (isLinkT(type)) { b.ex = b.x + b.len; b.ey = b.y; b.ox = b.x; b.oy = b.y; b.eox = b.ex; b.eoy = b.ey; }
  return b;
}

function addBody(t) {
  var x = clamp(W / 2 + (Math.random() - 0.5) * 80, 40, W - 40), y;
  if (t === "ball") y = 50;
  else if (t === "wheel") y = 60;
  else if (t === "weight") y = 50;
  else if (t === "spring" || t === "pendulum") y = 40;
  else if (t === "anchor") y = H * 0.3;
  else if (isLinkT(t)) { y = H * 0.3; x = clamp(W / 2 - 60, 10, Math.max(10, W - 140)); }
  else if (t === "rack") y = H * 0.7;
  else if (t === "pump") { x = clamp(W * 0.2, 40, W - 40); y = H * 0.65; }
  else if (t === "valve") { x = clamp(W * 0.4, 40, W - 40); y = H * 0.65; }
  else if (t === "piston") { x = clamp(W * 0.62, 60, Math.max(60, W - 60)); y = H * 0.65; }
  else if (t === "reservoir") { x = clamp(W * 0.5, 60, W - 60); y = H * 0.75; }
  else if (t === "cam") { x = clamp(W * 0.5, 50, W - 50); y = H * 0.7; }
  else if (t === "crank") { x = clamp(W * 0.5, 60, W - 60); y = H * 0.5; }
  else if (t === "actuator") { x = clamp(W * 0.2, 30, W - 30); y = H * 0.6; }
  else if (t === "slider") { x = clamp(W * 0.6, 60, Math.max(60, W - 60)); y = H * 0.6; }
  else if (t === "beam") { x = clamp(W * 0.5, 80, Math.max(80, W - 80)); y = H * 0.8; }
  else if (t === "limit_switch") { x = clamp(W * 0.8, 30, W - 30); y = H - GROUND - 14; }
  else y = H * 0.45;
  var b = mk(t, x, y, {});
  bodies.push(b); sel = b;
}
var activeRobotBase = null;
function robotPart(type, x, y, extra) {
  var b = mk(type, clamp(x, 18, W-18), clamp(y, 18, H-24), extra || {});
  if (type === "robot_base") activeRobotBase = b;
  else if (activeRobotBase) { b.robotBaseId = activeRobotBase.id; b.localX = b.x - activeRobotBase.x; b.localY = b.y - activeRobotBase.y; }
  bodies.push(b); return b;
}
function delSel() {
  if (!sel) return;
  var i = bodies.indexOf(sel);
  if (i >= 0) bodies.splice(i, 1);
  sel = null; hideProps();
}
function clearAll() { if (bodies.length) pushUndo(); bodies = []; sel = null; hideProps(); document.getElementById("out").style.display = "none"; }

// ---------------------------------------------------------------- الفيزياء

function gearPath(r, n) {
  var ri = r - 3, ro = r + 8, s = 2 * Math.PI / n;
  ctx.beginPath();
  for (var i = 0; i < n; i++) {
    var a0 = i * s;
    var pts = [[ri, a0], [ro, a0 + s * 0.15], [ro, a0 + s * 0.45], [ri, a0 + s * 0.6]];
    for (var k = 0; k < pts.length; k++) {
      var px = Math.cos(pts[k][1]) * pts[k][0], py = Math.sin(pts[k][1]) * pts[k][0];
      if (i === 0 && k === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }
  }
  ctx.closePath();
}

function drawSpring(x1, y1, x2, y2) {
  var dx = x2 - x1, dy = y2 - y1, L = Math.sqrt(dx * dx + dy * dy) || 1;
  var ux = dx / L, uy = dy / L, px = -uy, py = ux;
  var lead = Math.min(14, L * 0.2), n = 10, coil = L - 2 * lead;
  ctx.beginPath(); ctx.moveTo(x1, y1);
  ctx.lineTo(x1 + ux * lead, y1 + uy * lead);
  for (var i = 1; i <= n; i++) {
    var t = lead + coil * (i - 0.5) / n, s = (i % 2 === 0) ? -9 : 9;
    ctx.lineTo(x1 + ux * t + px * s, y1 + uy * t + py * s);
  }
  ctx.lineTo(x2 - ux * lead, y2 - uy * lead);
  ctx.lineTo(x2, y2);
  ctx.stroke();
}

function ring(x, y, r) {
  ctx.save();
  ctx.setLineDash([4, 4]); ctx.strokeStyle = "#e2e8f0"; ctx.lineWidth = 1;
  ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.stroke();
  ctx.restore();
}
function rectRing(x, y, hw, hh) {
  ctx.save();
  ctx.setLineDash([4, 4]); ctx.strokeStyle = "#e2e8f0"; ctx.lineWidth = 1;
  ctx.strokeRect(x - hw, y - hh, hw * 2, hh * 2);
  ctx.restore();
}

function draw() {
  ctx.clearRect(0, 0, W, H);
  ctx.fillStyle = "#334155"; ctx.fillRect(0, H - GROUND, W, GROUND);
  ctx.font = "11px system-ui"; ctx.textAlign = "center";

  for (var hi = 0; hi < bodies.length; hi++) {          // خراطيم المضخة → المكبس
    var hb = bodies[hi];
    if (hb.type !== "piston") continue;
    var hl = pistonLink(hb);
    if (!hl.p) continue;
    ctx.save();
    ctx.lineWidth = 3; ctx.strokeStyle = hl.blocked ? "#ef4444" : "#38bdf8";
    ctx.setLineDash([8, 6]); ctx.lineDashOffset = hl.blocked ? 0 : -(performance.now() / 50) % 14;
    ctx.beginPath(); ctx.moveTo(hl.p.x, hl.p.y); ctx.lineTo(hb.x, hb.y); ctx.stroke();
    ctx.restore();
  }

  for (var i = 0; i < bodies.length; i++) {
    var b = bodies[i];
    ctx.save();
    if (b.type === "ball") {
      ctx.translate(b.x, b.y); ctx.rotate(b.angle);
      ctx.fillStyle = "#f87171"; ctx.beginPath(); ctx.arc(0, 0, b.size, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = "rgba(127,29,29,.8)"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(b.size, 0); ctx.stroke();
      ctx.fillStyle = "rgba(255,255,255,.35)"; ctx.beginPath(); ctx.arc(-b.size * 0.3, -b.size * 0.3, b.size * 0.25, 0, Math.PI * 2); ctx.fill();
    } else if (b.type === "wheel") {
      ctx.translate(b.x, b.y); ctx.rotate(b.angle);
      ctx.fillStyle = "#0a0a0a"; ctx.strokeStyle = "#94a3b8"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(0, 0, b.size, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.lineWidth = 1.5; ctx.strokeStyle = "#64748b";
      ctx.beginPath(); ctx.arc(0, 0, b.size * 0.55, 0, Math.PI * 2); ctx.stroke();
      for (var sp = 0; sp < 4; sp++) {
        var sa = sp * Math.PI / 2;
        ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(sa) * b.size * 0.55, Math.sin(sa) * b.size * 0.55); ctx.stroke();
      }
      ctx.fillStyle = "#94a3b8"; ctx.beginPath(); ctx.arc(0, 0, 3, 0, Math.PI * 2); ctx.fill();
    } else if (b.type === "motor") {
      ctx.translate(b.x, b.y);
      ctx.fillStyle = "#0c4a6e"; ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(0, 0, b.size, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.rotate(b.angle);
      ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(b.size - 4, 0); ctx.stroke();
      ctx.rotate(-b.angle);
      ctx.fillStyle = "#e2e8f0"; ctx.fillText("M " + Math.round(b.rpm) + "rpm", 0, b.size + 16);
    } else if (b.type === "dc_motor") {
      ctx.translate(b.x, b.y);
      ctx.fillStyle = "#431407"; ctx.strokeStyle = "#f97316"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(0, 0, b.size, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.rotate(b.angle);
      ctx.lineWidth = 4; ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(b.size - 4, 0); ctx.stroke();
      ctx.rotate(-b.angle);
      // نقطتا التوصيل (+) و (−) للربط الكهربائي لاحقاً
      ctx.fillStyle = "#ef4444"; ctx.beginPath(); ctx.arc(-b.size * 0.45, -b.size - 5, 4, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#1e293b"; ctx.strokeStyle = "#94a3b8"; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(b.size * 0.45, -b.size - 5, 4, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#e2e8f0"; ctx.fillText("DC " + Math.round(b.volt) + "V " + Math.round(b.rpm) + "rpm", 0, b.size + 16);
    } else if (b.type === "gear") {
      ctx.translate(b.x, b.y); ctx.rotate(b.angle);
      gearPath(b.size, teethOf(b.size));
      ctx.fillStyle = "rgba(251,191,36,.25)"; ctx.strokeStyle = "#fbbf24"; ctx.lineWidth = 2;
      ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.arc(0, 0, 5, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(b.size * 0.6, 0); ctx.stroke();
    } else if (b.type === "bevel") {
      ctx.translate(b.x, b.y); ctx.rotate(b.angle);
      gearPath(b.size, teethOf(b.size));
      ctx.fillStyle = "rgba(52,211,153,.22)"; ctx.strokeStyle = "#34d399"; ctx.lineWidth = 2;
      ctx.fill(); ctx.stroke();
      ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(0, 0, b.size * 0.62, 0, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.arc(0, 0, b.size * 0.25, 0, Math.PI * 2); ctx.stroke();
      for (var bv = 0; bv < 8; bv++) {
        var bva = bv * Math.PI / 4;
        ctx.beginPath(); ctx.moveTo(Math.cos(bva) * b.size * 0.25, Math.sin(bva) * b.size * 0.25);
        ctx.lineTo(Math.cos(bva) * b.size * 0.9, Math.sin(bva) * b.size * 0.9); ctx.stroke();
      }
    } else if (b.type === "worm") {
      var wl = b.size, wh = b.size * 0.55, wph = ((b.angle * 2.5) % 8 + 8) % 8;
      ctx.translate(b.x, b.y);
      ctx.fillStyle = "rgba(244,114,182,.18)"; ctx.fillRect(-wl, -wh, wl * 2, wh * 2);
      ctx.save();
      ctx.beginPath(); ctx.rect(-wl, -wh, wl * 2, wh * 2); ctx.clip();
      ctx.strokeStyle = "#f472b6"; ctx.lineWidth = 2;
      for (var wx = -wl - 16 + wph; wx < wl + 8; wx += 8) {      // خطوط حلزونية تتحرك مع الدوران
        ctx.beginPath(); ctx.moveTo(wx, wh); ctx.lineTo(wx + wh * 0.9, -wh); ctx.stroke();
      }
      ctx.restore();
      ctx.strokeStyle = "#f472b6"; ctx.lineWidth = 2.5;
      ctx.strokeRect(-wl, -wh, wl * 2, wh * 2);
      ctx.beginPath(); ctx.moveTo(-wl - 8, 0); ctx.lineTo(-wl, 0); ctx.moveTo(wl, 0); ctx.lineTo(wl + 8, 0); ctx.stroke();
    } else if (b.type === "flywheel") {
      ctx.translate(b.x, b.y); ctx.rotate(b.angle);
      ctx.fillStyle = "#1e293b"; ctx.strokeStyle = "#94a3b8"; ctx.lineWidth = 7;
      ctx.beginPath(); ctx.arc(0, 0, b.size - 3, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.lineWidth = 3; ctx.strokeStyle = "#64748b";
      for (var fs = 0; fs < 6; fs++) {
        var fa = fs * Math.PI / 3;
        ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(fa) * (b.size - 8), Math.sin(fa) * (b.size - 8)); ctx.stroke();
      }
      ctx.fillStyle = "#94a3b8"; ctx.beginPath(); ctx.arc(0, 0, b.size * 0.18, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#fbbf24"; ctx.beginPath(); ctx.arc(b.size - 3, 0, 4, 0, Math.PI * 2); ctx.fill();
    } else if (b.type === "pulley") {
      ctx.translate(b.x, b.y); ctx.rotate(b.angle);
      ctx.strokeStyle = "#c084fc"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(0, 0, b.size, 0, Math.PI * 2); ctx.stroke();
      ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, b.size - 6, 0, Math.PI * 2); ctx.stroke();
      for (var s = 0; s < 3; s++) {
        var a = s * Math.PI * 2 / 3;
        ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(a) * (b.size - 6), Math.sin(a) * (b.size - 6)); ctx.stroke();
      }
    } else if (b.type === "spring") {
      ctx.strokeStyle = "#4ade80"; ctx.lineWidth = 2.5; ctx.lineJoin = "round";
      drawSpring(b.x, b.y, b.bx, b.by);
      ctx.fillStyle = "#94a3b8"; ctx.fillRect(b.x - 8, b.y - 6, 16, 6);
      ctx.fillStyle = "#4ade80"; ctx.beginPath(); ctx.arc(b.bx, b.by, BOB_R, 0, Math.PI * 2); ctx.fill();
    } else if (b.type === "pendulum") {
      var tx = b.x + Math.sin(b.th) * b.len, ty = b.y + Math.cos(b.th) * b.len;
      ctx.strokeStyle = "#a855f7"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(b.x, b.y); ctx.lineTo(tx, ty); ctx.stroke();
      ctx.fillStyle = "#94a3b8"; ctx.beginPath(); ctx.arc(b.x, b.y, 4, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#a855f7"; ctx.beginPath(); ctx.arc(tx, ty, 15, 0, Math.PI * 2); ctx.fill();
    } else if (b.type === "weight") {
      var ws = b.size;
      ctx.translate(b.x, b.y);
      ctx.fillStyle = "#64748b"; ctx.strokeStyle = "#e2e8f0"; ctx.lineWidth = 2.5;
      ctx.fillRect(-ws, -ws, ws * 2, ws * 2); ctx.strokeRect(-ws, -ws, ws * 2, ws * 2);
      ctx.strokeStyle = "#cbd5e1"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(0, -ws - 4, 4, 0, Math.PI * 2); ctx.stroke();
      ctx.fillStyle = "#e2e8f0"; ctx.fillText("W", 0, 4);
    } else if (b.type === "anchor") {
      ctx.translate(b.x, b.y);
      ctx.fillStyle = "#fbbf24"; ctx.strokeStyle = "#78350f"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(0, 0, b.size, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-b.size * 0.5, -b.size * 0.5); ctx.lineTo(b.size * 0.5, b.size * 0.5);
      ctx.moveTo(b.size * 0.5, -b.size * 0.5); ctx.lineTo(-b.size * 0.5, b.size * 0.5); ctx.stroke();
    } else if (b.type === "beam") {
      var bhw = b.len / 2, bhh = b.size / 2;
      ctx.translate(b.x, b.y);
      ctx.fillStyle = "#475569"; ctx.fillRect(-bhw, -bhh, b.len, b.size);
      ctx.save();
      ctx.beginPath(); ctx.rect(-bhw, -bhh, b.len, b.size); ctx.clip();
      ctx.strokeStyle = "#64748b"; ctx.lineWidth = 1.5;
      for (var bx2 = -bhw - b.size; bx2 < bhw; bx2 += 12) {
        ctx.beginPath(); ctx.moveTo(bx2, bhh); ctx.lineTo(bx2 + b.size, -bhh); ctx.stroke();
      }
      ctx.restore();
      ctx.strokeStyle = "#94a3b8"; ctx.lineWidth = 2; ctx.strokeRect(-bhw, -bhh, b.len, b.size);
    } else if (b.type === "rod") {
      var rl = dist(b.x, b.y, b.ex, b.ey), ra = Math.atan2(b.ey - b.y, b.ex - b.x);
      ctx.translate(b.x, b.y); ctx.rotate(ra);
      ctx.fillStyle = "#64748b"; ctx.strokeStyle = "#cbd5e1"; ctx.lineWidth = 1.5;
      ctx.fillRect(-6, -5, rl + 12, 10); ctx.strokeRect(-6, -5, rl + 12, 10);
      ctx.fillStyle = "#0f172a"; ctx.strokeStyle = b.at ? "#fbbf24" : "#cbd5e1";
      ctx.beginPath(); ctx.arc(0, 0, 3.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = b.bt ? "#fbbf24" : "#cbd5e1";
      ctx.beginPath(); ctx.arc(rl, 0, 3.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    } else if (isBelt(b)) {
      var chn = (b.type === "chain");
      var bA = b.at ? findBody(b.at.id) : null, bB = b.bt ? findBody(b.bt.id) : null;
      ctx.lineWidth = chn ? 5 : 3; ctx.strokeStyle = chn ? "#fbbf24" : "#d4d4d8"; ctx.lineJoin = "round";
      if (bA && bB && bA !== bB) {
        var r1 = beltR(bA), r2 = beltR(bB), dd = dist(bA.x, bA.y, bB.x, bB.y);
        if (dd > Math.abs(r1 - r2) + 1) {
          var ph = Math.atan2(bB.y - bA.y, bB.x - bA.x), al = Math.acos((r1 - r2) / dd);
          if (chn) { ctx.setLineDash([7, 4]); ctx.lineDashOffset = -(bA.angle * r1); }
          ctx.beginPath();
          ctx.moveTo(bA.x + r1 * Math.cos(ph + al), bA.y + r1 * Math.sin(ph + al));
          ctx.lineTo(bB.x + r2 * Math.cos(ph + al), bB.y + r2 * Math.sin(ph + al));
          ctx.arc(bB.x, bB.y, r2, ph + al, ph - al, true);
          ctx.lineTo(bA.x + r1 * Math.cos(ph - al), bA.y + r1 * Math.sin(ph - al));
          ctx.arc(bA.x, bA.y, r1, ph - al, ph + al, true);
          ctx.closePath(); ctx.stroke();
        }
      } else {
        ctx.setLineDash([6, 4]);
        ctx.beginPath(); ctx.moveTo(b.x, b.y); ctx.lineTo(b.ex, b.ey); ctx.stroke();
      }
      ctx.setLineDash([]);
      ctx.fillStyle = "#0f172a"; ctx.lineWidth = 2;
      ctx.strokeStyle = b.at ? "#fbbf24" : (chn ? "#fcd34d" : "#d4d4d8");
      ctx.beginPath(); ctx.arc(b.x, b.y, 5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.strokeStyle = b.bt ? "#fbbf24" : (chn ? "#fcd34d" : "#d4d4d8");
      ctx.beginPath(); ctx.arc(b.ex, b.ey, 5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    } else if (b.type === "rack") {
      ctx.translate(b.x, b.y);
      var hw = b.len / 2;
      ctx.fillStyle = "#9a3412"; ctx.strokeStyle = "#fb923c"; ctx.lineWidth = 2;
      ctx.fillRect(-hw, -7, b.len, 14); ctx.strokeRect(-hw, -7, b.len, 14);
      var n = Math.floor(b.len / PITCH), x0 = -n * PITCH / 2;
      ctx.fillStyle = "#c2410c";
      for (var t = 0; t < n; t++) {
        var tx0 = x0 + t * PITCH;
        ctx.beginPath();
        ctx.moveTo(tx0 + PITCH * 0.1, -7); ctx.lineTo(tx0 + PITCH * 0.3, -15);
        ctx.lineTo(tx0 + PITCH * 0.7, -15); ctx.lineTo(tx0 + PITCH * 0.9, -7);
        ctx.closePath(); ctx.fill(); ctx.stroke();
      }
    } else if (b.type === "pump") {
      ctx.translate(b.x, b.y);
      ctx.fillStyle = "rgba(37,99,235,.35)"; ctx.strokeStyle = "#60a5fa"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(0, 0, b.size, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.rotate(b.angle);
      var pr = b.size * 0.6;
      ctx.strokeStyle = "#93c5fd"; ctx.fillStyle = "#93c5fd"; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.moveTo(-pr, 0); ctx.lineTo(pr, 0); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(pr, 0); ctx.lineTo(pr - 7, -5); ctx.lineTo(pr - 7, 5); ctx.closePath(); ctx.fill();
      ctx.rotate(-b.angle);
      ctx.fillStyle = "#e2e8f0"; ctx.fillText("P " + Math.round(b.rpm) + "rpm", 0, b.size + 16);
    } else if (b.type === "piston") {
      var pv = clamp(b.val, 0, 1), pl = b.len, pyH = 14;
      ctx.translate(b.x, b.y); ctx.rotate(b.ori >= 0.5 ? -Math.PI / 2 : 0);
      var hx = -pl / 2 + 6 + (pl - 12) * pv;
      ctx.fillStyle = "rgba(56,189,248,.28)"; ctx.fillRect(-pl / 2, -pyH, hx + pl / 2, pyH * 2);
      ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 2.5; ctx.strokeRect(-pl / 2, -pyH, pl, pyH * 2);
      ctx.strokeStyle = "#cbd5e1"; ctx.lineWidth = 5;
      ctx.beginPath(); ctx.moveTo(hx, 0); ctx.lineTo(hx + pl, 0); ctx.stroke();
      ctx.fillStyle = "#94a3b8"; ctx.fillRect(hx - 3, -pyH + 2, 6, pyH * 2 - 4);
    } else if (b.type === "valve") {
      var vs = b.size, vOpen = !!b.state;
      ctx.translate(b.x, b.y);
      ctx.fillStyle = vOpen ? "rgba(34,197,94,.35)" : "rgba(239,68,68,.35)";
      ctx.strokeStyle = vOpen ? "#22c55e" : "#ef4444"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(0, -vs); ctx.lineTo(vs, 0); ctx.lineTo(0, vs); ctx.lineTo(-vs, 0); ctx.closePath(); ctx.fill(); ctx.stroke();
      ctx.beginPath();
      if (vOpen) { ctx.moveTo(-vs * 0.6, 0); ctx.lineTo(vs * 0.6, 0); } else { ctx.moveTo(0, -vs * 0.6); ctx.lineTo(0, vs * 0.6); }
      ctx.stroke();
      ctx.fillStyle = "#e2e8f0"; ctx.fillText(vOpen ? "مفتوح" : "مغلق", 0, vs + 14);
    } else if (b.type === "reservoir") {
      var rw = b.len, rh = b.size, lvl = clamp(b.val, 0, 1);
      ctx.translate(b.x, b.y);
      ctx.fillStyle = "rgba(56,189,248,.4)"; ctx.fillRect(-rw / 2, rh / 2 - rh * lvl, rw, rh * lvl);
      ctx.strokeStyle = "#94a3b8"; ctx.lineWidth = 3; ctx.lineJoin = "round";
      ctx.beginPath(); ctx.moveTo(-rw / 2, -rh / 2); ctx.lineTo(-rw / 2, rh / 2); ctx.lineTo(rw / 2, rh / 2); ctx.lineTo(rw / 2, -rh / 2); ctx.stroke();
      ctx.fillStyle = "#e2e8f0"; ctx.fillText("خزان", 0, rh / 2 + 14);
    } else if (b.type === "cam") {
      var cma = b.size + b.ecc, cmb = b.size;
      ctx.translate(b.x, b.y); ctx.rotate(b.angle);
      ctx.fillStyle = "rgba(45,212,191,.25)"; ctx.strokeStyle = "#2dd4bf"; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.ellipse(0, 0, cma, cmb, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(cma * 0.8, 0); ctx.stroke();
      ctx.fillStyle = "#2dd4bf"; ctx.beginPath(); ctx.arc(0, 0, 4, 0, Math.PI * 2); ctx.fill();
    } else if (b.type === "crank") {
      var kl = b.len, kx = Math.cos(b.angle) * kl, ky = Math.sin(b.angle) * kl;
      ctx.translate(b.x, b.y);
      ctx.save();
      ctx.setLineDash([3, 4]); ctx.strokeStyle = "#475569"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(-kl - 8, 0); ctx.lineTo(kl + 8, 0); ctx.stroke();
      ctx.restore();
      ctx.strokeStyle = "#f472b6"; ctx.lineWidth = 5; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(kx, ky); ctx.stroke();
      ctx.fillStyle = "#0f172a"; ctx.lineWidth = 2.5;
      ctx.beginPath(); ctx.arc(0, 0, b.size * 0.6, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.beginPath(); ctx.arc(kx, ky, 6, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = "#f472b6"; ctx.fillRect(kx - 5, -5, 10, 10);
    } else if (b.type === "actuator") {
      var aL = actLen(b), aHous = b.rest * 0.85;
      ctx.translate(b.x, b.y); ctx.rotate(b.deg * Math.PI / 180);
      ctx.strokeStyle = "#cbd5e1"; ctx.lineWidth = 5; ctx.lineCap = "round";   // القضيب: خط متغير الطول
      ctx.beginPath(); ctx.moveTo(aHous, 0); ctx.lineTo(aL, 0); ctx.stroke();
      ctx.fillStyle = "rgba(251,146,60,.35)"; ctx.strokeStyle = "#fb923c"; ctx.lineWidth = 2.5;
      ctx.fillRect(-8, -8, aHous + 8, 16); ctx.strokeRect(-8, -8, aHous + 8, 16);
      ctx.fillStyle = "#0f172a"; ctx.beginPath(); ctx.arc(0, 0, 4, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.fillStyle = b.state ? "#fbbf24" : "#64748b";
      ctx.beginPath(); ctx.arc(aL, 0, 5, 0, Math.PI * 2); ctx.fill();
    } else if (b.type === "slider") {
      ctx.strokeStyle = "#64748b"; ctx.lineWidth = 4; ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(b.bx - b.len / 2, b.y); ctx.lineTo(b.bx + b.len / 2, b.y); ctx.stroke();
      ctx.lineWidth = 2; ctx.strokeStyle = "#94a3b8";
      ctx.beginPath();
      ctx.moveTo(b.bx - b.len / 2, b.y - 8); ctx.lineTo(b.bx - b.len / 2, b.y + 8);
      ctx.moveTo(b.bx + b.len / 2, b.y - 8); ctx.lineTo(b.bx + b.len / 2, b.y + 8);
      ctx.stroke();
      ctx.fillStyle = "#0e7490"; ctx.strokeStyle = "#22d3ee"; ctx.lineWidth = 2.5;
      ctx.fillRect(b.x - b.size, b.y - 11, b.size * 2, 22); ctx.strokeRect(b.x - b.size, b.y - 11, b.size * 2, 22);
      ctx.fillStyle = "#0f172a"; ctx.beginPath(); ctx.arc(b.x, b.y, 3, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    } else if (b.type === "limit_switch") {
      var lh = !!b.hit;
      ctx.translate(b.x, b.y);
      if (lh) { ctx.shadowColor = "#ef4444"; ctx.shadowBlur = 16; }
      ctx.fillStyle = lh ? "rgba(239,68,68,.6)" : "rgba(51,65,85,.9)"; ctx.strokeStyle = lh ? "#ef4444" : "#64748b"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(0, 0, b.size, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
      ctx.shadowBlur = 0;
      ctx.fillStyle = lh ? "#fecaca" : "#22c55e";
      ctx.beginPath(); ctx.arc(0, 0, b.size * 0.4, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#e2e8f0"; ctx.fillText(lh ? "ON" : "LS", 0, b.size + 14);
    } else if (b.type === "robot_base") {
      ctx.translate(b.x,b.y); ctx.rotate(b.heading || 0);
      ctx.fillStyle="#164e63";ctx.strokeStyle="#67e8f9";ctx.lineWidth=2.5;
      ctx.beginPath();ctx.roundRect(-b.len/2,-b.size/2,b.len,b.size,10);ctx.fill();ctx.stroke();
      ctx.fillStyle="#e0f2fe";ctx.font="bold 11px system-ui";ctx.fillText("ROBOT",0,4);
      ctx.fillStyle="#fbbf24";ctx.beginPath();ctx.arc(b.len*.28,0,4,0,Math.PI*2);ctx.fill();
      ctx.strokeStyle="#a5f3fc";ctx.beginPath();ctx.moveTo(0,-b.size/2);ctx.lineTo(0,-b.size/2-12);ctx.stroke();
    } else if (b.type === "robot_joint" || b.type === "robot_servo") {
      ctx.translate(b.x,b.y);ctx.rotate((b.deg||0)*Math.PI/180);
      ctx.fillStyle="#7c3aed";ctx.strokeStyle="#c4b5fd";ctx.lineWidth=2;ctx.beginPath();ctx.arc(0,0,b.size,0,Math.PI*2);ctx.fill();ctx.stroke();
      ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(b.size+8,0);ctx.stroke();ctx.fillStyle="#fff";ctx.font="9px system-ui";ctx.fillText("J",0,3);
    } else if (b.type === "robot_wheel" || b.type === "drone_rotor") {
      ctx.translate(b.x,b.y);ctx.rotate(b.angle||0);ctx.fillStyle="#111827";ctx.strokeStyle="#94a3b8";ctx.lineWidth=3;ctx.beginPath();ctx.arc(0,0,b.size,0,Math.PI*2);ctx.fill();ctx.stroke();
      for(var rw=0;rw<4;rw++){ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(Math.cos(rw*Math.PI/2)*b.size*.85,Math.sin(rw*Math.PI/2)*b.size*.85);ctx.stroke();}
    } else if (b.type === "lidar" || b.type === "ultrasonic" || b.type === "robot_camera" || b.type === "imu" || b.type === "line_sensor") {
      ctx.translate(b.x,b.y);ctx.fillStyle=b.type==="robot_camera"?"#1d4ed8":"#0f766e";ctx.strokeStyle="#99f6e4";ctx.lineWidth=2;ctx.beginPath();ctx.arc(0,0,b.size,0,Math.PI*2);ctx.fill();ctx.stroke();
      ctx.fillStyle="#f8fafc";ctx.font="9px system-ui";ctx.fillText(b.type==="lidar"?"L":b.type==="ultrasonic"?"US":b.type==="robot_camera"?"CAM":b.type==="imu"?"IMU":"IR",0,3);
      if(b.type==="lidar"||b.type==="ultrasonic"||b.type==="robot_camera"){ctx.globalAlpha=.16;ctx.fillStyle="#38bdf8";ctx.beginPath();ctx.moveTo(0,0);ctx.arc(0,0,b.range||90,-.55,.55);ctx.closePath();ctx.fill();}
    } else if (b.type === "robot_battery" || b.type === "robot_controller" || b.type === "motor_driver") {
      ctx.translate(b.x,b.y);ctx.fillStyle=b.type==="robot_battery"?"#854d0e":"#1e40af";ctx.strokeStyle="#fde68a";ctx.lineWidth=2;ctx.beginPath();ctx.roundRect(-b.size,-b.size*.65,b.size*2,b.size*1.3,5);ctx.fill();ctx.stroke();ctx.fillStyle="#fff";ctx.font="9px system-ui";ctx.fillText(b.type==="robot_battery"?"BAT":b.type==="motor_driver"?"DRV":"CPU",0,3);
    } else if (b.type === "arm_link" || b.type === "robot_leg" || b.type === "robot_track") {
      ctx.translate(b.x,b.y);ctx.rotate((b.deg||0)*Math.PI/180);ctx.fillStyle=b.type==="robot_leg"?"#475569":"#334155";ctx.strokeStyle="#cbd5e1";ctx.lineWidth=2;ctx.beginPath();ctx.roundRect(-b.len/2,-b.size/2,b.len,b.size,5);ctx.fill();ctx.stroke();
    } else {
      // رسم رمزي للمكونات الميكانيكية الموسعة
      ctx.translate(b.x, b.y);
      var label = NAMES[b.type] || b.type, radius = clamp(b.size || 24, 10, 60);
      var palette = ["#38bdf8","#34d399","#f59e0b","#c084fc","#fb7185"];
      var ci = Math.abs(b.type.length * 7 + b.type.charCodeAt(0)) % palette.length;
      ctx.strokeStyle = palette[ci]; ctx.fillStyle = "rgba(30,41,59,.92)"; ctx.lineWidth = 2.5;
      if (["shaft","linear_rail","hydraulic_cylinder","compressor","radiator","air_tank","gearbox","heat_exchanger","oil_cooler","lathe","drill","saw","servo_motor","stepper_motor","generator","alternator","starter_motor","solenoid","electromagnet","linear_actuator","ball_screw","pneumatic_cylinder","vacuum_pump","hydraulic_accumulator","hydraulic_manifold","combustion_engine","crankshaft","camshaft","cylinder_head","winch","hoist","hydraulic_jack","scissor_lift","control_panel","coolant_tank","chip_conveyor"].indexOf(b.type) >= 0) {
        ctx.beginPath(); ctx.rect(-radius*1.45,-radius*.55,radius*2.9,radius*1.1); ctx.fill(); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(-radius,-radius*.25); ctx.lineTo(radius,radius*.25); ctx.stroke();
      } else if (["hinge","bearing","bearing_block","linear_bearing","shaft_support","coupling","idler","chain_sprocket","planetary_gear","disc_brake","fan","vibration_motor","sprocket","helical_gear","internal_gear","friction_wheel","brake_caliper","disc_coupling","flexible_coupling","rotary_table","indexing_table","turntable_bearing","grinding_wheel","drill_chuck","cnc_spindle","milling_cutter","gear_hob","robot_wrist"].indexOf(b.type) >= 0) {
        ctx.beginPath(); ctx.arc(0,0,radius,0,Math.PI*2); ctx.fill(); ctx.stroke();
        ctx.beginPath(); ctx.arc(0,0,radius*.38,0,Math.PI*2); ctx.stroke();
        for (var gi=0;gi<4;gi++){var ga=gi*Math.PI/2;ctx.beginPath();ctx.moveTo(Math.cos(ga)*radius*.4,Math.sin(ga)*radius*.4);ctx.lineTo(Math.cos(ga)*radius*.9,Math.sin(ga)*radius*.9);ctx.stroke();}
      } else if (["proximity_sensor","photo_sensor","temperature_sensor","pressure_switch","flow_switch","thermostat","safety_interlock","emergency_stop","check_valve","relief_valve","directional_valve","pneumatic_valve","flow_control","nozzle","spray_nozzle","fuel_injector"].indexOf(b.type) >= 0) {
        ctx.beginPath(); ctx.moveTo(0,-radius); ctx.lineTo(radius,radius*.75); ctx.lineTo(-radius,radius*.75); ctx.closePath(); ctx.fill(); ctx.stroke();
        ctx.beginPath(); ctx.arc(0,0,radius*.22,0,Math.PI*2); ctx.stroke();
      } else {
        ctx.beginPath(); ctx.rect(-radius,-radius*.7,radius*2,radius*1.4); ctx.fill(); ctx.stroke();
        ctx.beginPath(); ctx.moveTo(-radius*.6,0); ctx.lineTo(radius*.6,0); ctx.stroke();
      }
      ctx.fillStyle = "#e2e8f0"; ctx.font = "10px system-ui"; ctx.textAlign = "center";
      ctx.fillText(label, 0, radius + 14);
    }
    ctx.restore();
  }

  if (sel && bodies.indexOf(sel) >= 0) {
    if (sel.type === "spring") ring(sel.bx, sel.by, BOB_R + 5);
    else if (sel.type === "pendulum") ring(sel.x + Math.sin(sel.th) * sel.len, sel.y + Math.cos(sel.th) * sel.len, 20);
    else if (isLink(sel)) { ring(sel.x, sel.y, 12); ring(sel.ex, sel.ey, 12); }
    else if (sel.type === "rack") {
      ctx.save(); ctx.setLineDash([4, 4]); ctx.strokeStyle = "#e2e8f0"; ctx.lineWidth = 1;
      ctx.strokeRect(sel.x - sel.len / 2 - 4, sel.y - 19, sel.len + 8, 34); ctx.restore();
    }
    else if (sel.type === "piston") ring(sel.x, sel.y, sel.len / 2 + 14);
    else if (sel.type === "reservoir") {
      ctx.save(); ctx.setLineDash([4, 4]); ctx.strokeStyle = "#e2e8f0"; ctx.lineWidth = 1;
      ctx.strokeRect(sel.x - sel.len / 2 - 6, sel.y - sel.size / 2 - 6, sel.len + 12, sel.size + 12); ctx.restore();
    }
    else if (sel.type === "cam") ring(sel.x, sel.y, sel.size + sel.ecc + 6);
    else if (sel.type === "crank") ring(sel.x, sel.y, sel.len + 10);
    else if (sel.type === "actuator") { var stp = actTip(sel); ring(sel.x, sel.y, 12); ring(stp.x, stp.y, 12); }
    else if (sel.type === "slider") rectRing(sel.x, sel.y, sel.size + 5, 16);
    else if (sel.type === "beam") rectRing(sel.x, sel.y, sel.len / 2 + 5, sel.size / 2 + 5);
    else if (sel.type === "weight") rectRing(sel.x, sel.y, sel.size + 5, sel.size + 5);
    else ring(sel.x, sel.y, (isRot(sel) ? sel.size + 12 : sel.size + 6));
    if (sel.fixed && hasFixed(sel)) {
      ctx.fillStyle = "#fbbf24"; ctx.textAlign = "left";
      ctx.fillText("📌", sel.x - 6, sel.y - 14 - ((isCircBody(sel) || sel.type === "weight") ? sel.size : 0));
      ctx.textAlign = "center";
    }
  }
  ctx.fillStyle = "#64748b"; ctx.textAlign = "left";
  ctx.fillText("g = " + (G / PX_PER_M).toFixed(1) + " m/s²", 8, 14);
}

function loop(t) {
  var dt = Math.min(0.05, ((t - last) / 1000) || 0);
  last = t;
  if (!paused) {
    acc += dt;
    var n = 0;
    while (acc >= 1 / 120 && n < 10) { step(1 / 120); acc -= 1 / 120; n++; }
  }
  draw();
  requestAnimationFrame(loop);
}

// ---------------------------------------------------------------- لوحة الخصائص
function hideProps() { props.style.display = "none"; }
function hasFixed(b) { return b.type !== "spring" && b.type !== "pendulum" && !isBelt(b) && NEW_TYPES.indexOf(b.type) < 0; }
function fieldsFor(b) {
  var f = [];
  if (isCircBody(b)) f.push({ k: "size", l: "نصف القطر", min: 8, max: 120, step: 1 });
  if (isMotor(b)) f.push({ k: "rpm", l: "السرعة rpm", min: -300, max: 300, step: 1 });
  if (TYPES.indexOf(b.type) >= 0 && !isCircBody(b) && !isLink(b) &&
      ["spring","pendulum","rod","rack","beam","weight","pump","piston","valve","reservoir","cam","crank","actuator","slider","limit_switch"].indexOf(b.type) < 0) {
    f.push({ k: "size", l: "الحجم", min: 8, max: 80, step: 1 });
    f.push({ k: "len", l: "الطول", min: 20, max: 300, step: 1 });
    if (["shaft","fan","compressor","hydraulic_motor","vibration_motor","drill","lathe"].indexOf(b.type) >= 0)
      f.push({ k: "rpm", l: "السرعة rpm", min: -500, max: 500, step: 1 });
  }

  if (b.type === "dc_motor") f.push({ k: "volt", l: "الجهد V", min: 1, max: 48, step: 1 });
  if (b.type === "flywheel") f.push({ k: "rpm", l: "سرعة ابتدائية rpm", min: -300, max: 300, step: 1 });
  if (b.type === "weight") f.push({ k: "size", l: "نصف الضلع", min: 8, max: 60, step: 1 });
  if (b.type === "beam") {
    f.push({ k: "len", l: "الطول", min: 40, max: 400, step: 1 });
    f.push({ k: "size", l: "السماكة", min: 6, max: 40, step: 1 });
  }
  if (b.type === "spring") {
    f.push({ k: "k", l: "ثابت النابض k", min: 5, max: 400, step: 1 });
    f.push({ k: "rest", l: "الطول الطبيعي", min: 30, max: 300, step: 1 });
  }
  if (b.type === "pendulum") f.push({ k: "len", l: "الطول", min: 40, max: 300, step: 1 });
  if (b.type === "rod") f.push({ k: "len", l: "الطول", min: 20, max: 300, step: 1 });
  if (b.type === "rack") f.push({ k: "len", l: "الطول", min: 60, max: 400, step: 1 });
  if (b.type === "pump") {
    f.push({ k: "size", l: "نصف القطر", min: 12, max: 60, step: 1 });
    f.push({ k: "rpm", l: "سرعة الضخ rpm", min: 0, max: 300, step: 1 });
  }
  if (b.type === "piston") {
    f.push({ k: "len", l: "الطول", min: 40, max: 200, step: 1 });
    f.push({ k: "spd", l: "السرعة", min: 0.1, max: 5, step: 0.1 });
    f.push({ k: "ori", l: "الاتجاه (0 أفقي، 1 رأسي)", min: 0, max: 1, step: 1 });
  }
  if (b.type === "valve") f.push({ k: "size", l: "الحجم", min: 10, max: 40, step: 1 });
  if (b.type === "reservoir") {
    f.push({ k: "len", l: "العرض", min: 40, max: 250, step: 1 });
    f.push({ k: "size", l: "الارتفاع", min: 30, max: 120, step: 1 });
    f.push({ k: "val", l: "مستوى السائل (0-1)", min: 0, max: 1, step: 0.05 });
  }
  if (b.type === "cam") {
    f.push({ k: "size", l: "نصف القطر", min: 10, max: 80, step: 1 });
    f.push({ k: "ecc", l: "الانحراف", min: 0, max: 40, step: 1 });
    f.push({ k: "rpm", l: "السرعة rpm", min: -300, max: 300, step: 1 });
  }
  if (b.type === "crank") {
    f.push({ k: "len", l: "طول الذراع", min: 15, max: 120, step: 1 });
    f.push({ k: "rpm", l: "السرعة rpm", min: -300, max: 300, step: 1 });
  }
  if (b.type === "actuator") {
    f.push({ k: "len", l: "أقصى طول", min: 40, max: 300, step: 1 });
    f.push({ k: "rest", l: "أدنى طول", min: 20, max: 250, step: 1 });
    f.push({ k: "deg", l: "الزاوية (0 يمين، 90 أسفل)", min: -180, max: 180, step: 1 });
    f.push({ k: "spd", l: "السرعة", min: 0.1, max: 5, step: 0.1 });
  }
  if (b.type === "slider") {
    f.push({ k: "len", l: "طول السكة", min: 60, max: 400, step: 1 });
    f.push({ k: "size", l: "نصف عرض الكتلة", min: 8, max: 60, step: 1 });
    f.push({ k: "k", l: "ثابت الإرجاع (0 = حر)", min: 0, max: 400, step: 1 });
  }
  if (b.type === "limit_switch") f.push({ k: "size", l: "الحجم", min: 8, max: 40, step: 1 });
  if (b.type === "hydraulic_cylinder") {
    f.push({ k: "len", l: "طول الأسطوانة", min: 50, max: 220, step: 1 });
    f.push({ k: "spd", l: "معامل السرعة", min: 0.1, max: 4, step: 0.1 });
  }
  if (b.type === "hydraulic_motor") f.push({ k: "spd", l: "معامل السرعة", min: 0.1, max: 4, step: 0.1 });
  if (b.type === "compressor") f.push({ k: "pressure", l: "الضغط المتراكم bar", min: 0, max: 10, step: 0.1 });
  if (b.type === "air_tank") f.push({ k: "pressure", l: "ضغط الخزان bar", min: 0, max: 10, step: 0.1 });
  if (b.type === "spring_damper") {
    f.push({ k: "k", l: "صلابة النابض k", min: 5, max: 500, step: 1 });
    f.push({ k: "damp", l: "التخميد", min: 0, max: 20, step: 0.1 });
  }
  if (b.type === "torsion_spring") f.push({ k: "k", l: "ثابت الالتواء", min: 5, max: 300, step: 1 });
  return f;
}
function applyProp(b, f, raw) {
  var v = parseFloat(raw);
  if (!isFinite(v)) return;
  v = clamp(v, f.min, f.max);
  if (f.k === "len" && b.type === "rod") setRodLen(b, v);
  else b[f.k] = v;
  if (b.type === "rack") { var hw = Math.min(b.len / 2, W / 2); b.x = clamp(b.x, hw, W - hw); }
  if (b.type === "actuator" && b.rest > b.len - 5) b.rest = b.len - 5;
  if (b.type === "flywheel" && f.k === "rpm") { b.w = b.rpm * 2 * Math.PI / 60; b.fw = b.w; }
  if ((isCircBody(b) || b.type === "weight") && b.y + b.size > H - GROUND && !b.fixed) b.y = H - GROUND - b.size;
}
function showProps(b) {
  document.getElementById("out").style.display = "none";
  document.getElementById("pTitle").textContent = NAMES[b.type] || b.type;
  pFields.innerHTML = "";
  var defs = fieldsFor(b);
  defs.forEach(function (f) {
    var lab = document.createElement("label");
    lab.appendChild(document.createTextNode(f.l));
    var inp = document.createElement("input");
    inp.type = "number"; inp.min = f.min; inp.max = f.max; inp.step = f.step;
    inp.value = Math.round(b[f.k] * 100) / 100;
    inp.addEventListener("input", function () { applyProp(b, f, inp.value); });
    inp.addEventListener("change", function () { applyProp(b, f, inp.value); inp.value = Math.round(b[f.k] * 100) / 100; });
    lab.appendChild(inp); pFields.appendChild(lab);
  });
  if (hasFixed(b)) {
    var fb = document.createElement("button");
    var paintFix = function () {
      fb.textContent = b.fixed ? "📌 إلغاء التثبيت" : "📌 تثبيت";
      fb.className = b.fixed ? "primary" : "";
    };
    fb.addEventListener("click", function () {
      b.fixed = !b.fixed;
      if (b.fixed) { b.vx = 0; b.vy = 0; b.ox = b.x; b.oy = b.y; b.eox = b.ex; b.eoy = b.ey; }
      paintFix();
    });
    paintFix();
    pFields.appendChild(fb);
  }
  if (b.type === "brake" || b.type === "clutch") {
    var mb = document.createElement("button");
    var paintM = function () {
      mb.textContent = b.type === "brake" ? (b.state ? "🟢 الفرامل محررة" : "🔴 تفعيل الفرامل") : (b.state ? "🟢 القابض موصول" : "🔴 القابض مفصول");
      mb.className = b.state ? "primary" : "danger";
    };
    mb.addEventListener("click", function () { b.state = !b.state; paintM(); });
    paintM(); pFields.appendChild(mb);
  }
  if (b.type === "valve") {
    var vb = document.createElement("button");
    var paintV = function () {
      vb.textContent = b.state ? "🟢 مفتوح (اضغط للإغلاق)" : "🔴 مغلق (اضغط للفتح)";
      vb.className = b.state ? "primary" : "danger";
    };
    vb.addEventListener("click", function () { b.state = !b.state; paintV(); });
    paintV();
    pFields.appendChild(vb);
  }
  if (b.type === "actuator") {
    var ab = document.createElement("button");
    var paintA = function () {
      ab.textContent = b.state ? "⏸ إيقاف المشغل" : "▶ تشغيل المشغل";
      ab.className = b.state ? "primary" : "";
    };
    ab.addEventListener("click", function () { b.state = !b.state; paintA(); });
    paintA();
    pFields.appendChild(ab);
  }
  if (["flow_meter","thermometer","air_tank","compressor","hydraulic_cylinder","hydraulic_motor"].indexOf(b.type) >= 0) {
    var meter = document.createElement("span"); meter.style.fontSize = "12px";
    if (b.type === "flow_meter") meter.textContent = "القراءة الحالية: " + (b.reading || 0).toFixed(2) + " وحدة تدفق";
    else if (b.type === "thermometer") meter.textContent = "الحرارة التقديرية: " + (b.reading || 20).toFixed(1) + " °C";
    else if (b.type === "air_tank" || b.type === "compressor") meter.textContent = "الضغط الحالي: " + (b.pressure || 0).toFixed(2) + " bar";
    else if (b.type === "hydraulic_cylinder") meter.textContent = "التدفق: " + (b.flow || 0).toFixed(2) + " دورة/ث";
    else meter.textContent = "سرعة المحرك الهيدروليكي: " + ((b.w || 0) * 60 / (2 * Math.PI)).toFixed(1) + " rpm";
    pFields.appendChild(meter);
  }
  if (b.type === "robot_base") {
    var drive = document.createElement("div"); drive.style.display="flex"; drive.style.flexWrap="wrap"; drive.style.gap="6px";
    function cmd(label,v,w){var bt=document.createElement("button");bt.textContent=label;bt.onclick=function(){b.autonomy=false;b.cmdV=v;b.cmdW=w;};drive.appendChild(bt);}
    cmd("⬆ أمام",45,0);cmd("⬇ خلف",-35,0);cmd("↶ يسار",0,-1.2);cmd("↷ يمين",0,1.2);
    var stop=document.createElement("button");stop.textContent="⏹ توقف";stop.className="danger";stop.onclick=function(){b.cmdV=0;b.cmdW=0;b.autonomy=false;};drive.appendChild(stop);
    var auto=document.createElement("button");auto.textContent=b.autonomy?"إيقاف الذاتي":"تشغيل تجوال ذاتي";auto.onclick=function(){b.autonomy=!b.autonomy;b.cmdV=0;b.cmdW=0;showProps(b);};drive.appendChild(auto);
    pFields.appendChild(drive);
    f.push({k:"cmdV",l:"السرعة",min:-100,max:100,step:1},{k:"cmdW",l:"الدوران",min:-2.5,max:2.5,step:0.1},{k:"battery",l:"شحن البطارية %",min:0,max:100,step:1});
  }
  if (b.type === "robot_joint" || b.type === "robot_servo") f.push({k:"deg",l:"زاوية المفصل °",min:-180,max:180,step:1},{k:"minAngle",l:"الحد الأدنى °",min:-180,max:0,step:1},{k:"maxAngle",l:"الحد الأعلى °",min:0,max:180,step:1});
  if (b.type === "robot_battery") f.push({k:"volt",l:"الجهد V",min:3,max:48,step:1},{k:"capacity",l:"السعة mAh",min:500,max:20000,step:100},{k:"charge",l:"الشحن %",min:0,max:100,step:1});
  if (b.type === "lidar" || b.type === "ultrasonic") f.push({k:"range",l:"مدى الاستشعار px",min:20,max:250,step:5});
  if (b.type === "arm_link" || b.type === "robot_leg" || b.type === "robot_track") f.push({k:"len",l:"الطول",min:20,max:180,step:1},{k:"deg",l:"زاوية الوصلة °",min:-180,max:180,step:1});
  if (HINTS[b.type] || TYPES.indexOf(b.type) >= 0) {
    var hint = document.createElement("span");
    hint.style.fontSize = "12px";
    hint.textContent = HINTS[b.type] || "عنصر ميكانيكي إضافي للتركيب والتوضيح البصري. يمكن تغيير موضعه وحجمه وخصائصه؛ لا تمثل وظيفته محاكاة هندسية كاملة.";
    pFields.appendChild(hint);
  }
  if (isLink(b) && (b.at || b.bt)) {
    var ub = document.createElement("button");
    ub.textContent = "فك الربط";
    ub.addEventListener("click", function () { b.at = null; b.bt = null; ub.style.display = "none"; });
    pFields.appendChild(ub);
  }
  props.style.display = "block";
}

// ---------------------------------------------------------------- السحب والإفلات
function pt(e) { var r = cv.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }

function segDist(px, py, x1, y1, x2, y2) {
  var dx = x2 - x1, dy = y2 - y1, l2 = dx * dx + dy * dy;
  var t = l2 ? clamp(((px - x1) * dx + (py - y1) * dy) / l2, 0, 1) : 0;
  return dist(px, py, x1 + t * dx, y1 + t * dy);
}

function pick(p) {
  var best = null, bd = 1e9;
  function test(b, part, d, r) {
    if (d <= r && d < bd) { bd = d; best = { b: b, part: part }; }
  }
  for (var i = bodies.length - 1; i >= 0; i--) {
    var b = bodies[i];
    if (b.type === "spring") {
      test(b, "bob", dist(p.x, p.y, b.bx, b.by), 24); test(b, "main", dist(p.x, p.y, b.x, b.y), 22);
    } else if (b.type === "pendulum") {
      test(b, "bob", dist(p.x, p.y, b.x + Math.sin(b.th) * b.len, b.y + Math.cos(b.th) * b.len), 26);
      test(b, "main", dist(p.x, p.y, b.x, b.y), 22);
    } else if (isLink(b)) {
      if (!isBelt(b) || !b.at) test(b, "a", dist(p.x, p.y, b.x, b.y), 22);
      if (!isBelt(b) || !b.bt) test(b, "b", dist(p.x, p.y, b.ex, b.ey), 22);
      test(b, "mid", segDist(p.x, p.y, b.x, b.y, b.ex, b.ey) + 6, 20);
    } else if (b.type === "rack") {
      if (Math.abs(p.x - b.x) <= b.len / 2 + 6 && p.y >= b.y - 20 && p.y <= b.y + 12) test(b, "main", 5, 6);
    } else if (b.type === "piston") {
      test(b, "main", dist(p.x, p.y, b.x, b.y), Math.max(26, b.len / 2 + 8));
    } else if (b.type === "reservoir") {
      if (Math.abs(p.x - b.x) <= b.len / 2 + 6 && Math.abs(p.y - b.y) <= b.size / 2 + 6) test(b, "main", dist(p.x, p.y, b.x, b.y), 1e9);
    } else if (b.type === "cam") {
      test(b, "main", dist(p.x, p.y, b.x, b.y), b.size + b.ecc + 10);
    } else if (b.type === "crank") {
      test(b, "main", dist(p.x, p.y, b.x, b.y), Math.max(b.len, 16) + 12);
    } else if (b.type === "actuator") {
      var pt2 = actTip(b);
      test(b, "main", Math.min(dist(p.x, p.y, b.x, b.y), segDist(p.x, p.y, b.x, b.y, pt2.x, pt2.y)), 22);
    } else if (b.type === "slider") {
      if (Math.abs(p.x - b.x) <= b.size + 8 && Math.abs(p.y - b.y) <= 20) test(b, "main", dist(p.x, p.y, b.x, b.y), 1e9);
    } else if (b.type === "beam") {
      if (Math.abs(p.x - b.x) <= b.len / 2 + 6 && Math.abs(p.y - b.y) <= b.size / 2 + 8) test(b, "main", dist(p.x, p.y, b.x, b.y), 1e9);
    } else if (b.type === "weight") {
      if (Math.abs(p.x - b.x) <= b.size + 8 && Math.abs(p.y - b.y) <= b.size + 8) test(b, "main", dist(p.x, p.y, b.x, b.y), 1e9);
    } else {
      test(b, "main", dist(p.x, p.y, b.x, b.y), isRot(b) ? b.size + 12 : b.size + 10);
    }
  }
  return best;
}

cv.addEventListener("pointerdown", function (e) {
  var p = pt(e);
  drag = pick(p);
  if (drag) {
    sel = drag.b;
    drag.sx = p.x; drag.sy = p.y; drag.lx = p.x; drag.ly = p.y; drag.lt = performance.now(); drag.moved = false;
    try { cv.setPointerCapture(e.pointerId); } catch (err) {}
  } else { sel = null; hideProps(); }
});
cv.addEventListener("pointermove", function (e) {
  if (!drag) return;
  var p = pt(e), b = drag.b;
  if (!drag.moved) {
    if (dist(p.x, p.y, drag.sx, drag.sy) < 6) return;
    drag.moved = true;
  }
  var x = clamp(p.x, 0, W), y = clamp(p.y, 0, H - GROUND);
  if (drag.part === "bob") {
    if (b.type === "spring") { b.bx = x; b.by = y; b.bvx = 0; b.bvy = 0; }
    else { b.th = Math.atan2(x - b.x, y - b.y); b.om = 0; }
  } else if (drag.part === "a") {
    b.at = null; b.x = x; b.y = y;
  } else if (drag.part === "b") {
    b.bt = null; b.ex = x; b.ey = y;
  } else if (drag.part === "mid") {
    if (isBelt(b) && (b.at || b.bt)) return;   // الحزام/السلسلة المربوطة لا تتحرك بالسحب (استخدم فك الربط)
    var mx = x - drag.lx, my = y - drag.ly;
    b.at = null; b.bt = null;
    b.x += mx; b.y += my; b.ex += mx; b.ey += my;
    drag.lx = x; drag.ly = y;
  } else if (b.type === "slider") {
    // سحب المنزلق ينقل السكة ونقطة الإرجاع معه
    var sdx = clamp(b.x + (x - drag.lx), 20, W - 20) - b.x;
    var sdy = clamp(b.y + (y - drag.ly), 10, H - GROUND - 10) - b.y;
    b.x += sdx; b.bx += sdx; b.ox += sdx; b.y += sdy;
    drag.lx = x; drag.ly = y;
  } else {
    var now = performance.now(), dtt = Math.max(1, now - drag.lt) / 1000;
    if (isRoll(b)) {
      b.vx = clamp((x - drag.lx) / dtt, -1500, 1500);
      b.vy = clamp((y - drag.ly) / dtt, -1500, 1500);
    }
    b.x = x; b.y = y;
    drag.lx = x; drag.ly = y; drag.lt = now;
  }
});
function endDrag() {
  if (drag) {
    var b = drag.b;
    if (b.type === "valve" && !drag.moved) b.state = !b.state;      // نقرة = فتح/غلق
    if (isLink(b) && drag.moved && (drag.part === "a" || drag.part === "b")) { tryAttach(b, drag.part); refreshLen(b); }
    if (!drag.moved || props.style.display === "block") showProps(b);
  }
  drag = null;
}
cv.addEventListener("pointerup", endDrag);
cv.addEventListener("pointercancel", function () { drag = null; });

// ---------------------------------------------------------------- حفظ / تحميل / تصدير / تراجع
var undoSnap = null;
function serialize() {
  var idx = {};
  bodies.forEach(function (b, i) { idx[b.id] = i; });
  return { v: 5, g: +(G / PX_PER_M).toFixed(2), bodies: bodies.map(function (b) {
    var o = { type: b.type, x: b.x, y: b.y, size: b.size, rpm: b.rpm, k: b.k, rest: b.rest,
              len: b.len, th: b.th, fixed: !!b.fixed,
              state: !!b.state, ecc: b.ecc, spd: b.spd, ori: b.ori, level: b.val,
              volt: b.volt, deg: b.deg, cmdV: b.cmdV, cmdW: b.cmdW, heading: b.heading,
              autonomy: b.autonomy, battery: b.battery, capacity: b.capacity, charge: b.charge,
              range: b.range, minAngle: b.minAngle, maxAngle: b.maxAngle, name: b.name, side: b.side, robotBaseIndex: undefined };
    if (b.robotBaseId !== undefined && idx[b.robotBaseId] !== undefined) { o.robotBaseIndex = idx[b.robotBaseId]; o.localX = b.localX; o.localY = b.localY; }
    if (b.type === "slider") { o.rx = b.bx; o.ro = b.ox; }
    if (isLink(b)) {
      o.ex = b.ex; o.ey = b.ey;
      if (b.at && idx[b.at.id] !== undefined) o.at = { i: idx[b.at.id], d: b.at.d, a: b.at.a };
      if (b.bt && idx[b.bt.id] !== undefined) o.bt = { i: idx[b.bt.id], d: b.bt.d, a: b.bt.a };
    }
    return o;
  }) };
}
function pushUndo() { try { undoSnap = JSON.stringify(serialize()); } catch (e) { undoSnap = null; } }
function loadScene(s) {
  if (!s || !s.bodies || !s.bodies.length) return false;
  var nb = [], i, it, b, o, t;
  for (i = 0; i < s.bodies.length && i < 300; i++) {
    it = s.bodies[i]; t = it ? String(it.type) : "";
    if (TYPES.indexOf(t) < 0) { nb.push(null); continue; }
    o = { size: num(it.size, 30, 8, 120), rpm: num(it.rpm, 0, -300, 300), k: num(it.k, 60, 0, 400),
          rest: num(it.rest, 90, 10, 300), len: num(it.len, 120, 20, 500), th: num(it.th, 0, -3.2, 3.2), fixed: !!it.fixed,
          state: it.state === undefined ? true : !!it.state, ecc: num(it.ecc, 12, 0, 40),
          spd: num(it.spd, 1, 0.1, 5), ori: num(it.ori, 0, 0, 1),
          volt: num(it.volt, 12, 1, 48), deg: num(it.deg, 0, -180, 180),
          cmdV: num(it.cmdV, 0, -100, 100), cmdW: num(it.cmdW, 0, -2.5, 2.5),
          heading: num(it.heading, 0, -100000, 100000), autonomy: !!it.autonomy,
          battery: num(it.battery, 100, 0, 100), capacity: num(it.capacity, 2200, 500, 20000),
          charge: num(it.charge, 100, 0, 100), range: num(it.range, 90, 20, 250),
          minAngle: num(it.minAngle, -90, -180, 0), maxAngle: num(it.maxAngle, 90, 0, 180),
          name: it.name, side: it.side };
    if (t === "reservoir") o.val = num(it.level, 0.6, 0, 1);
    b = mk(t, num(it.x, W / 2, 0, W), num(it.y, H / 2, 0, H), o);
    if (t === "slider") { b.bx = num(it.rx, b.x, 0, W); b.ox = num(it.ro, b.x, 0, W); }
    if (isLinkT(t)) {
      b.ex = num(it.ex, b.x + b.len, 0, W); b.ey = num(it.ey, b.y, 0, H); b.eox = b.ex; b.eoy = b.ey;
    }
    if (it.robotBaseIndex !== undefined) { b._robotBaseIndex = it.robotBaseIndex; b.localX = num(it.localX,0,-1000,1000); b.localY = num(it.localY,0,-1000,1000); }
    nb.push(b);
  }
  for (i = 0; i < nb.length; i++) {
    it = s.bodies[i]; b = nb[i];
    if (!b || !isLink(b)) continue;
    if (it.at && nb[it.at.i]) b.at = { id: nb[it.at.i].id, d: num(it.at.d, 0, 0, 500), a: num(it.at.a, 0, -1e6, 1e6) };
    if (it.bt && nb[it.bt.i]) b.bt = { id: nb[it.bt.i].id, d: num(it.bt.d, 0, 0, 500), a: num(it.bt.a, 0, -1e6, 1e6) };
  }
  bodies = nb.filter(function (x) { return !!x; });
  sel = null; hideProps();
  if (isFinite(parseFloat(s.g))) { var gv = num(s.g, 9.8, 0, 20); document.getElementById("gs").value = gv; setG(gv); }
  return bodies.length > 0;
}
function slotKey() { return "mech_lab_slot_" + document.getElementById("slot").value; }
function saveScene() {
  if (!bodies.length) { showOut("لا يوجد شيء لحفظه."); return; }
  try {
    localStorage.setItem(slotKey(), JSON.stringify(serialize()));
    showOut("تم الحفظ في الخانة " + document.getElementById("slot").value + " ✔");
  } catch (e) { showOut("تعذّر الحفظ على هذا الجهاز."); }
}
function loadSaved() {
  var raw = null;
  try { raw = localStorage.getItem(slotKey()); } catch (e) { showOut("تعذّر الوصول إلى التخزين."); return; }
  if (!raw) { showOut("الخانة فارغة."); return; }
  var s = null;
  try { s = JSON.parse(raw); } catch (e2) { s = null; }
  pushUndo();
  if (loadScene(s)) showOut("تم التحميل ✔"); else showOut("بيانات الحفظ غير صالحة.");
}
function undo() {
  if (!undoSnap) { showOut("لا يوجد ما يمكن التراجع عنه."); return; }
  var s = null;
  try { s = JSON.parse(undoSnap); } catch (e) { s = null; }
  undoSnap = null;
  if (!s) return;
  if (!s.bodies || !s.bodies.length) { bodies = []; sel = null; hideProps(); }
  else loadScene(s);
  showOut("تم التراجع ✔");
}
function exportImage() {
  if (!bodies.length) { showOut("لا يوجد شيء لتصديره."); return; }
  draw();
  var oc = document.createElement("canvas");
  oc.width = cv.width; oc.height = cv.height;
  var c2 = oc.getContext("2d");
  c2.fillStyle = "#0b1220"; c2.fillRect(0, 0, oc.width, oc.height);
  c2.drawImage(cv, 0, 0);
  var url = oc.toDataURL("image/png"), name = "mech_lab_" + Date.now();
  if (window.Android && Android.saveImage) { Android.saveImage(url, name); return; }
  var a = document.createElement("a");
  a.href = url; a.download = name + ".png";
  document.body.appendChild(a); a.click(); document.body.removeChild(a);
  showOut("تم تصدير الصورة.");
}
window.onImageSaved = function (ok, msg) {
  showOut(ok ? "تم حفظ الصورة في المعرض ✔\n" + msg : "تعذّر حفظ الصورة: " + msg);
};

// ---------------------------------------------------------------- الذكاء الاصطناعي
// المشهد بنفس صيغة التوليد (للإصلاح بالذكاء الاصطناعي)
function aiScene() {
  return bodies.map(function (b) {
    var o = { type: b.type, x: Math.round(b.x), y: Math.round(b.y) };
    if (isCircBody(b)) o.size = b.size;
    if (isMotor(b)) o.rpm = b.rpm;
    if (b.type === "dc_motor") o.volt = b.volt;
    if (b.type === "spring") { o.k = b.k; o.len = Math.round(b.rest); }
    if (b.type === "pendulum" || b.type === "rack") o.len = Math.round(b.len);
    if (isLink(b)) { o.x2 = Math.round(b.ex); o.y2 = Math.round(b.ey); }
    if (b.type === "pump" || b.type === "cam" || b.type === "crank") o.rpm = b.rpm;
    if (b.type === "pump" || b.type === "cam" || b.type === "valve" || b.type === "reservoir" ||
        b.type === "weight" || b.type === "limit_switch" || b.type === "beam" || b.type === "slider") o.size = b.size;
    if (b.type === "cam") o.ecc = b.ecc;
    if (b.type === "piston") { o.len = Math.round(b.len); o.spd = b.spd; }
    if (b.type === "crank") o.len = Math.round(b.len);
    if (b.type === "reservoir") { o.len = Math.round(b.len); o.level = b.val; }
    if (b.type === "valve") o.state = !!b.state;
    if (b.type === "actuator") { o.len = Math.round(b.len); o.minlen = Math.round(b.rest); o.deg = b.deg; o.spd = b.spd; }
    if (b.type === "slider") { o.len = Math.round(b.len); o.k = b.k; }
    if (b.type === "beam") o.len = Math.round(b.len);
    if (hasFixed(b)) o.fixed = !!b.fixed;
    return o;
  });
}
function askFix() {
  if (!bodies.length) { showOut("أضف عناصر أولاً ثم اطلب الإصلاح."); return; }
  var txt = document.getElementById("aiText").value.trim();
  var p = "أصلح التصميم الميكانيكي التالي ليعمل بشكل صحيح: تعشيق التروس بمسافة مركزين ≈ مجموع نصفي القطر + 8، " +
    "ووضع الجريدة تحت ترس (y الجريدة ≈ y الترس + نصف قطر الترس + 11)، وربط الأذرع والأحزمة والسلاسل بمراكز العناصر الدوّارة، " +
    "وتثبيت المحرك والتروس، وتجنب التداخل والخروج من اللوحة. اللوحة " + Math.round(W) + "x" + Math.round(H) + " بكسل والإحداثيات بالبكسل. " +
    "أعد JSON فقط بنفس الصيغة {\"bodies\":[...],\"note\":\"ما الذي أصلحته\"} بدون markdown. " +
    (txt ? "ملاحظات المستخدم: " + txt + ". " : "") +
    "التصميم الحالي: " + JSON.stringify({ bodies: aiScene() });
  sendAI("mech_fix", "fix_mechanical", p);
}
function setBusy(v) {
  busy = v;
  document.getElementById("btnGen").disabled = v;
  document.getElementById("btnExp").disabled = v;
  document.getElementById("btnFix").disabled = v;
  if (busyTimer) { clearTimeout(busyTimer); busyTimer = null; }
  if (v) busyTimer = setTimeout(function () { busy = false; setBusy(false); }, 80000);
}
function showOut(t) {
  hideProps();
  var o = document.getElementById("out");
  o.textContent = t; o.style.display = "block";
}
function sendAI(id, mode, prompt) {
  if (!(window.Android && Android.askAi)) { showOut("الذكاء الاصطناعي يعمل داخل التطبيق فقط."); return; }
  if (busy) return;
  setBusy(true);
  showOut("جارٍ المعالجة...");
  Android.askAi(id, mode, zxPrompt(prompt));
}
function askGenerate() {
  var txt = document.getElementById("aiText").value.trim();
  if (!txt) { showOut("اكتب وصف التصميم أولاً."); return; }
  var p = "أنت مساعد لمختبر ميكانيكي ثنائي الأبعاد. أعد JSON فقط بدون أي شرح خارجه وبدون markdown بالشكل: " +
    "{\"bodies\":[{\"type\":\"motor|dc_motor|gear|worm|bevel|flywheel|pulley|spring|ball|weight|pendulum|wheel|rod|rack|belt|chain|pump|piston|valve|reservoir|actuator|cam|crank|slider|anchor|beam|limit_switch\",\"x\":0,\"y\":0,\"size\":0,\"rpm\":0,\"k\":0,\"len\":0,\"x2\":0,\"y2\":0,\"fixed\":true}],\"note\":\"شرح قصير بالعربية\"}. " +
    "اللوحة بحجم " + Math.round(W) + "x" + Math.round(H) + " بكسل (x أفقي، y رأسي من الأعلى) وأعطِ x و y بالبكسل. " +
    "الأحجام الافتراضية (نصف القطر): المحرك 28 والترس 40 والبكرة 34 والكرة 18 والعجلة 22. لتعشيق تروس اجعل المسافة بين مركزيهما قريبة من مجموع نصفي القطرين + 8. " +
    "rpm للمحرك فقط. k ثابت النابض (20 إلى 200). len طول النابض أو البندول أو الجريدة بالبكسل. " +
    "الذراع rod يمتد من (x,y) إلى (x2,y2) وينربط طرفه تلقائياً بأي ترس أو عجلة أو بكرة أو محرك أو مسمار تثبيت anchor أو منزلق slider يقع الطرف داخله. " +
    "الحزام belt والسلسلة chain يمتدان من (x,y) إلى (x2,y2): ضع طرفيهما عند مركزي عنصرين دوّارين (بكرة/ترس/محرك) فيدور الثاني بنفس اتجاه الأول وبنسبة نصفي القطر. " +
    "الجريدة rack مركزها (x,y) وأسنانها للأعلى وتتحرك أفقياً عندما يلامسها ترس يقع فوقها (y الترس ≈ y الجريدة - 11 - نصف قطر الترس). " +
    "المضخة pump (rpm) تحرّك أي مكبس piston قريب منها (حتى 220 بكسل)، والصمام valve (state=true مفتوح أو false مغلق) إن وقع على الخط بينهما وكان مغلقاً أوقف المكبس. المكبس len طوله و spd معامل سرعته. الكامة cam (size نصف قطرها، ecc انحرافها، rpm) تدفع ذراع rod يقع طرفه فوقها أو منزلقاً بجانبها. المرفق crank (len طول الذراع، rpm) ويُربط طرف الذراع rod عند نهاية ذراعه، ويربط الطرف الآخر بمركز منزلق فيصبح مرفق-منزلق. الخزان reservoir (len العرض، size الارتفاع، level من 0 إلى 1). " +
    "المشغل الخطي actuator (x,y قاعدته، len أقصى طول، minlen أدنى طول، deg اتجاهه بالدرجات: 0 يمين و90 أسفل، spd) يتمدد ويتقلص ويدفع منزلقاً. المنزلق slider (x,y مركزه، len طول سكته الأفقية، size نصف عرضه، k ثابت إرجاع). " +
    "الترس الدودي worm (size) يحرّك ترساً مجاوراً بنسبة 1:عدد الأسنان ولا يُدار إلا من محرك. الترس المخروطي bevel يتعشق مع bevel آخر. الحدافة flywheel (size) قرص ثقيل يحتفظ بدورانه. مسمار التثبيت anchor نقطة ثابتة يُربط بها طرف ذراع. العارضة beam (len العرض، size السماكة) سطح ثابت تقف عليه الكرات والأثقال. الثقل weight (size نصف الضلع) يسقط بالجاذبية. المفتاح الحدي limit_switch (size) يحمرّ عند ملامسة أي جسم. المحرك dc_motor مثل المحرك مع volt الجهد. " +
    "fixed=true يثبّت العنصر في مكانه (الافتراضي true للمحرك والترس والبكرة والجريدة و false للكرة والعجلة والذراع والثقل). الطلب: " + txt;
  sendAI("mech_gen", "generate_mechanical", p);
}
function askExplain() {
  if (!bodies.length) { showOut("أضف عناصر أولاً ثم اطلب الشرح."); return; }
  var scene = bodies.map(function (b) {
    var o = { type: b.type, x: Math.round(b.x), y: Math.round(b.y), size: b.size, rpm: b.rpm,
              k: b.k, rest: b.rest, len: Math.round(b.len), fixed: !!b.fixed, w_rad_s: +(b.w || 0).toFixed(2) };
    if (isLink(b)) { o.x2 = Math.round(b.ex); o.y2 = Math.round(b.ey); o.attachedA = !!b.at; o.attachedB = !!b.bt; }
    if (b.type === "rack") o.vx = +(b.vx || 0).toFixed(1);
    if (b.type === "piston") { o.val = +(b.val || 0).toFixed(2); o.spd = b.spd; }
    if (b.type === "valve") o.open = !!b.state;
    if (b.type === "cam") o.ecc = b.ecc;
    if (b.type === "reservoir") o.level = b.val;
    if (b.type === "actuator") { o.extension = +(b.val || 0).toFixed(2); o.minlen = Math.round(b.rest); o.deg = b.deg; o.running = !!b.state; }
    if (b.type === "slider") { o.k = b.k; o.rail = Math.round(b.len); }
    if (b.type === "limit_switch") o.pressed = !!b.hit;
    if (b.type === "dc_motor") o.volt = b.volt;
    return o;
  });
  var p = "اشرح بإيجاز وبالعربية هذا التصميم الميكانيكي وفيزياءه (الجاذبية، الاحتكاك، قانون هوك، نسب التروس، الترس الدودي والمخروطي، الجريدة والترس، ذراع التوصيل، المرفق والمنزلق، الحدافة وعزم القصور، البندول، المضخة والمكبس والصمام الهيدروليكي، المشغل الخطي، الكامة، المفتاح الحدي) في بضع جمل. المشهد: " + JSON.stringify(scene);
  sendAI("mech_exp", "explain_mechanical", p);
}
function extractJSON(t) {
  t = String(t).replace(/```json|```/g, "");
  var a = t.indexOf("{"), b = t.lastIndexOf("}");
  if (a < 0 || b <= a) return null;
  try { return JSON.parse(t.substring(a, b + 1)); } catch (e) { return null; }
}
function fromAI(d) {
  if (!d || typeof d !== "object") return null;
  var t = String(d.type || "").toLowerCase();
  if (TYPES.indexOf(t) < 0) return null;
  var x = parseFloat(d.x), y = parseFloat(d.y);
  if (!isFinite(x) || !isFinite(y)) return null;
  if (x <= 1 && y <= 1) { x *= W; y *= H; }
  var o = {};
  if (d.size !== undefined) o.size = num(d.size, 30, 8, 120);
  if (d.rpm !== undefined) o.rpm = num(d.rpm, 30, -300, 300);
  if (d.k !== undefined) o.k = num(d.k, 60, 0, 400);
  var L = (d.rest !== undefined) ? d.rest : d.len;
  if (L !== undefined) { o.rest = num(L, 90, 30, 300); o.len = num(L, 120, 20, 400); }
  if (d.angle !== undefined) o.th = num(d.angle, 0.9, -3, 3);
  if (d.fixed !== undefined) o.fixed = (d.fixed === true || d.fixed === "true");
  if (d.ecc !== undefined) o.ecc = num(d.ecc, 12, 0, 40);
  if (d.spd !== undefined) o.spd = num(d.spd, 1, 0.1, 5);
  if (d.ori !== undefined) o.ori = num(d.ori, 0, 0, 1);
  if (d.level !== undefined) o.val = num(d.level, 0.6, 0, 1);
  if (d.deg !== undefined) o.deg = num(d.deg, 0, -180, 180);
  if (d.volt !== undefined) o.volt = num(d.volt, 12, 1, 48);
  if (d.state !== undefined) o.state = !(d.state === false || d.state === "false" || d.state === "closed");
  var b = mk(t, clamp(x, 10, W - 10), clamp(y, 10, H - GROUND - 10), o);
  if (t === "piston") b.len = clamp(b.len, 40, 200);
  if (t === "actuator") {
    b.len = num(d.len, 110, 30, 300);
    b.rest = num(d.minlen, Math.round(b.len * 0.45), 10, Math.max(10, b.len - 5));
  }
  if (isLinkT(t)) {
    var x2 = parseFloat(d.x2), y2 = parseFloat(d.y2);
    if (isFinite(x2) && isFinite(y2)) {
      if (x2 <= 1 && y2 <= 1) { x2 *= W; y2 *= H; }
      b.ex = clamp(x2, 10, W - 10); b.ey = clamp(y2, 10, H - GROUND - 10);
      b.len = clamp(dist(b.x, b.y, b.ex, b.ey), 20, 500);
      b.eox = b.ex; b.eoy = b.ey;
    }
  }
  return b;
}
window.onAiResult = function (id, ok, text) {
  setBusy(false);
  if (!ok) { showOut("خطأ: " + text); return; }
  if (id === "mech_gen" || id === "mech_fix") {
    var d = extractJSON(text);
    if (!d || !d.bodies || !d.bodies.length) { showOut("تعذّر فهم رد الذكاء الاصطناعي."); return; }
    var nb = [];
    for (var i = 0; i < d.bodies.length && i < 40; i++) { var b = fromAI(d.bodies[i]); if (b) nb.push(b); }
    if (!nb.length) { showOut("لم يتم إنشاء أي عنصر صالح."); return; }
    pushUndo();
    bodies = nb; sel = null; hideProps();
    for (var r = 0; r < bodies.length; r++) {
      if (isLink(bodies[r])) { tryAttach(bodies[r], "a"); tryAttach(bodies[r], "b"); refreshLen(bodies[r]); }
    }
    if (d.note) showOut(String(d.note)); else document.getElementById("out").style.display = "none";
  } else {
    showOut(String(text));
  }
};

// ============ التحكم الصوتي ============
var voiceListening = false;
var voiceRequestId = null;

function toggleVoice() {
  if (voiceListening) {
    if (window.Android && Android.stopVoice) Android.stopVoice();
    resetVoiceUI();
    return;
  }
  if (!(window.Android && Android.startVoice)) {
    showOut("التعرف الصوتي يعمل داخل التطبيق فقط.");
    return;
  }
  voiceRequestId = "v" + Date.now();
  voiceListening = true;
  var mic = document.getElementById("btnMic");
  mic.textContent = "🔴";
  mic.classList.add("listening");
  showOut("🎤 جارٍ الاستماع...");
  Android.startVoice(voiceRequestId);
}

function resetVoiceUI() {
  voiceListening = false;
  var mic = document.getElementById("btnMic");
  mic.textContent = "🎤";
  mic.classList.remove("listening");
}

window.onVoiceResult = function (id, ok, text) {
  if (id !== voiceRequestId) return;
  voiceRequestId = null;
  resetVoiceUI();
  if (!ok) {
    if (text === "cancelled") return;
    if (text === "permission_denied") {
      showOut("يجب السماح بإذن الميكروفون من إعدادات التطبيق.");
    } else {
      showOut("تعذر التعرف على الصوت (" + text + ").");
    }
    return;
  }
  var clean = String(text || "").trim();
  if (!clean) { showOut("لم أسمع شيئاً."); return; }
  dispatchVoice(clean);
};

function dispatchVoice(text) {
  var t = text.toLowerCase().trim();

  // النمط 🅰️ — أوامر محلية (في المختبر الميكانيكي)
  var localCommands = [
    { keys: ["امسح", "مسح", "clear"], fn: function () { clearAll(); showOut("تم المسح ✔"); } },
    { keys: ["احذف", "احذفي", "delete"], fn: function () {
        if (sel) { delSel(); showOut("تم الحذف ✔"); } else { showOut("اختر عنصراً أولاً."); }
    } },
    { keys: ["تراجع", "رجوع", "undo"], fn: function () { undo(); } },
    { keys: ["احفظ", "save"], fn: function () { saveScene(); } },
    { keys: ["حمّل", "حمل", "استرجع", "load"], fn: function () { loadSaved(); } },
    { keys: ["تشغيل", "شغل", "play", "resume"], fn: function () {
        if (paused) togglePause(); showOut("تم التشغيل ✔");
    } },
    { keys: ["ايقاف", "أوقف", "اوقف", "pause", "stop"], fn: function () {
        if (!paused) togglePause(); showOut("تم الإيقاف ✔");
    } },
    { keys: ["صورة", "لقطة", "screenshot"], fn: function () { exportImage(); } }
  ];
  for (var i = 0; i < localCommands.length; i++) {
    for (var j = 0; j < localCommands[i].keys.length; j++) {
      if (t.indexOf(localCommands[i].keys[j]) === 0) {
        localCommands[i].fn();
        return;
      }
    }
  }

  // النمط 🅲 — طلب على المشهد الحالي
  if (/^(اصلح|أصلح|صحح|صلح|fix)/.test(t)) { askFix(); return; }
  if (/^(اشرح|فسر|وضح|explain)/.test(t)) { askExplain(); return; }
  if (/^(ماذا|لماذا|كيف|what|why|how)/.test(t)) { askExplain(); return; }

  // النمط 🅱️ — توليد تصميم جديد
  var genVerbs = ["صمم", "صمّم", "ارسم", "ارسمي", "اعمل", "انشئ", "أنشئ", "سوي", "ولد", "ولّد",
                  "generate", "draw", "create", "design", "make"];
  for (var k = 0; k < genVerbs.length; k++) {
    var verb = genVerbs[k];
    if (t.indexOf(verb) === 0) {
      var rest = text.substring(verb.length).replace(/^\s*(لي|لي\s+)/, "").trim();
      if (rest) {
        document.getElementById("aiText").value = rest;
        askGenerate();
      } else {
        showOut("لم أسمع وصف التصميم بعد الأمر.");
      }
      return;
    }
  }

  // النمط 4 — غير معروف
  showOut('قلت: "' + text + '"\nلم أفهم الأمر. جرّب: "صمّم لي..." أو "أصلح" أو "اشرح" أو "امسح".');
}

resize();
bodies.push(mk("motor", W * 0.3, H * 0.45, {}));
bodies.push(mk("gear", W * 0.3 + 28 + 40 + 8, H * 0.45, {}));
requestAnimationFrame(loop);
</script>
<script>
/* ===================== زر الترجمة: العربية ⇄ English ===================== */
(function () {
  "use strict";
  var DICT = {
"روبوت تتبع خط":"Line-following robot",
"روبوت استكشاف":"Exploration robot",
"روبوت تفاضلي":"Differential-drive robot",
"قاعدة الذراع":"Arm base",
"جذع روبوت":"Robot torso",
"جسم رباعي الأرجل":"Quadruped body",
"هيكل مسيّرة":"Drone frame",
"قاعدة دلتا":"Delta base",
"مفتوح":"Open",
"مغلق":"Closed",
"خزان":"Tank",
"نصف القطر":"Radius",
"السرعة rpm":"Speed rpm",
"الحجم":"Size",
"الطول":"Length",
"الجهد V":"Voltage V",
"سرعة ابتدائية rpm":"Initial speed rpm",
"نصف الضلع":"Half side",
"السماكة":"Thickness",
"ثابت النابض k":"Spring constant k",
"الطول الطبيعي":"Rest length",
"سرعة الضخ rpm":"Pump speed rpm",
"السرعة":"Speed",
"الاتجاه (0 أفقي، 1 رأسي)":"Orientation (0 horizontal, 1 vertical)",
"العرض":"Width",
"الارتفاع":"Height",
"مستوى السائل (0-1)":"Fluid level (0-1)",
"الانحراف":"Offset",
"طول الذراع":"Arm length",
"أقصى طول":"Max length",
"أدنى طول":"Min length",
"الزاوية (0 يمين، 90 أسفل)":"Angle (0 right, 90 down)",
"طول السكة":"Rail length",
"نصف عرض الكتلة":"Block half-width",
"ثابت الإرجاع (0 = حر)":"Return constant (0 = free)",
"طول الأسطوانة":"Cylinder length",
"معامل السرعة":"Speed factor",
"الضغط المتراكم bar":"Accumulated pressure bar",
"ضغط الخزان bar":"Tank pressure bar",
"صلابة النابض k":"Spring stiffness k",
"التخميد":"Damping",
"ثابت الالتواء":"Torsion constant",
"📌 إلغاء التثبيت":"📌 Unpin",
"📌 تثبيت":"📌 Pin",
"🟢 الفرامل محررة":"🟢 Brake released",
"🔴 تفعيل الفرامل":"🔴 Apply brake",
"🟢 القابض موصول":"🟢 Clutch engaged",
"🔴 القابض مفصول":"🔴 Clutch disengaged",
"🟢 مفتوح (اضغط للإغلاق)":"🟢 Open (tap to close)",
"🔴 مغلق (اضغط للفتح)":"🔴 Closed (tap to open)",
"⏸ إيقاف المشغل":"⏸ Stop actuator",
"▶ تشغيل المشغل":"▶ Run actuator",
"القراءة الحالية:":"Current reading:",
"وحدة تدفق":"flow units",
"الحرارة التقديرية:":"Estimated temperature:",
"الضغط الحالي:":"Current pressure:",
"التدفق:":"Flow:",
"دورة/ث":"rev/s",
"سرعة المحرك الهيدروليكي:":"Hydraulic motor speed:",
"⬆ أمام":"⬆ Forward",
"⬇ خلف":"⬇ Back",
"↶ يسار":"↶ Left",
"↷ يمين":"↷ Right",
"⏹ توقف":"⏹ Stop",
"إيقاف الذاتي":"Stop autonomy",
"تشغيل تجوال ذاتي":"Start autonomous roaming",
"الدوران":"Rotation",
"شحن البطارية %":"Battery charge %",
"زاوية المفصل °":"Joint angle °",
"الحد الأدنى °":"Minimum °",
"الحد الأعلى °":"Maximum °",
"السعة mAh":"Capacity mAh",
"الشحن %":"Charge %",
"مدى الاستشعار px":"Sensing range px",
"زاوية الوصلة °":"Link angle °",
"عنصر ميكانيكي إضافي للتركيب والتوضيح البصري. يمكن تغيير موضعه وحجمه وخصائصه؛ لا تمثل وظيفته محاكاة هندسية كاملة.":"Extra mechanical element for assembly and visual illustration. Its position, size and properties can be changed; its function is not a full engineering simulation.",
"فك الربط":"Unlink",
"لا يوجد شيء لحفظه.":"Nothing to save.",
"تم الحفظ في الخانة":"Saved to slot",
"تعذّر الحفظ على هذا الجهاز.":"Could not save on this device.",
"تعذّر الوصول إلى التخزين.":"Could not access storage.",
"الخانة فارغة.":"The slot is empty.",
"تم التحميل ✔":"Loaded ✔",
"بيانات الحفظ غير صالحة.":"Invalid save data.",
"لا يوجد ما يمكن التراجع عنه.":"Nothing to undo.",
"تم التراجع ✔":"Undone ✔",
"لا يوجد شيء لتصديره.":"Nothing to export.",
"تم تصدير الصورة.":"Image exported.",
"تم حفظ الصورة في المعرض ✔":"Image saved to gallery ✔",
"تعذّر حفظ الصورة:":"Could not save the image:",
"أضف عناصر أولاً ثم اطلب الإصلاح.":"Add elements first, then ask for a fix.",
"أصلح التصميم الميكانيكي التالي ليعمل بشكل صحيح: تعشيق التروس بمسافة مركزين ≈ مجموع نصفي القطر + 8،":"Fix the following mechanical design so it works correctly: mesh the gears with a center distance ≈ sum of the two radii + 8,",
"ووضع الجريدة تحت ترس (y الجريدة ≈ y الترس + نصف قطر الترس + 11)، وربط الأذرع والأحزمة والسلاسل بمراكز العناصر الدوّارة،":"place the rack under a gear (rack y ≈ gear y + gear radius + 11), connect rods, belts and chains to the centers of rotating elements,",
"وتثبيت المحرك والتروس، وتجنب التداخل والخروج من اللوحة. اللوحة":"fix the motor and gears, and avoid overlaps and leaving the canvas. The canvas is",
"بكسل والإحداثيات بالبكسل.":"pixels and coordinates are in pixels.",
"أعد JSON فقط بنفس الصيغة {\"bodies\":[...],\"note\":\"ما الذي أصلحته\"} بدون markdown.":"Return JSON only, in the same format {\"bodies\":[...],\"note\":\"what you fixed\"}, without markdown.",
"ملاحظات المستخدم:":"User notes:",
"التصميم الحالي:":"Current design:",
"الذكاء الاصطناعي يعمل داخل التطبيق فقط.":"AI only works inside the app.",
"جارٍ المعالجة...":"Processing...",
"اكتب وصف التصميم أولاً.":"Type a design description first.",
"أنت مساعد لمختبر ميكانيكي ثنائي الأبعاد. أعد JSON فقط بدون أي شرح خارجه وبدون markdown بالشكل:":"You are an assistant for a 2D mechanical lab. Return JSON only, with no explanation outside it and no markdown, in this format:",
"{\"bodies\":[{\"type\":\"motor|dc_motor|gear|worm|bevel|flywheel|pulley|spring|ball|weight|pendulum|wheel|rod|rack|belt|chain|pump|piston|valve|reservoir|actuator|cam|crank|slider|anchor|beam|limit_switch\",\"x\":0,\"y\":0,\"size\":0,\"rpm\":0,\"k\":0,\"len\":0,\"x2\":0,\"y2\":0,\"fixed\":true}],\"note\":\"شرح قصير بالعربية\"}.":"{\"bodies\":[{\"type\":\"motor|dc_motor|gear|worm|bevel|flywheel|pulley|spring|ball|weight|pendulum|wheel|rod|rack|belt|chain|pump|piston|valve|reservoir|actuator|cam|crank|slider|anchor|beam|limit_switch\",\"x\":0,\"y\":0,\"size\":0,\"rpm\":0,\"k\":0,\"len\":0,\"x2\":0,\"y2\":0,\"fixed\":true}],\"note\":\"short explanation in English\"}.",
"اللوحة بحجم":"The canvas size is",
"بكسل (x أفقي، y رأسي من الأعلى) وأعطِ x و y بالبكسل.":"pixels (x horizontal, y vertical from the top); give x and y in pixels.",
"الأحجام الافتراضية (نصف القطر): المحرك 28 والترس 40 والبكرة 34 والكرة 18 والعجلة 22. لتعشيق تروس اجعل المسافة بين مركزيهما قريبة من مجموع نصفي القطرين + 8.":"Default sizes (radius): motor 28, gear 40, pulley 34, ball 18, wheel 22. To mesh gears, make the distance between their centers close to the sum of the radii + 8.",
"rpm للمحرك فقط. k ثابت النابض (20 إلى 200). len طول النابض أو البندول أو الجريدة بالبكسل.":"rpm is for motors only. k is the spring constant (20 to 200). len is the length of a spring, pendulum or rack in pixels.",
"الذراع rod يمتد من (x,y) إلى (x2,y2) وينربط طرفه تلقائياً بأي ترس أو عجلة أو بكرة أو محرك أو مسمار تثبيت anchor أو منزلق slider يقع الطرف داخله.":"A rod extends from (x,y) to (x2,y2); its end links automatically to any gear, wheel, pulley, motor, anchor pin or slider that contains the end.",
"الحزام belt والسلسلة chain يمتدان من (x,y) إلى (x2,y2): ضع طرفيهما عند مركزي عنصرين دوّارين (بكرة/ترس/محرك) فيدور الثاني بنفس اتجاه الأول وبنسبة نصفي القطر.":"A belt or chain extends from (x,y) to (x2,y2): put its ends at the centers of two rotating elements (pulley/gear/motor) so the second turns in the same direction as the first, at the ratio of their radii.",
"الجريدة rack مركزها (x,y) وأسنانها للأعلى وتتحرك أفقياً عندما يلامسها ترس يقع فوقها (y الترس ≈ y الجريدة - 11 - نصف قطر الترس).":"A rack is centered at (x,y) with teeth facing up and moves horizontally when a gear above it touches it (gear y ≈ rack y - 11 - gear radius).",
"المضخة pump (rpm) تحرّك أي مكبس piston قريب منها (حتى 220 بكسل)، والصمام valve (state=true مفتوح أو false مغلق) إن وقع على الخط بينهما وكان مغلقاً أوقف المكبس. المكبس len طوله و spd معامل سرعته. الكامة cam (size نصف قطرها، ecc انحرافها، rpm) تدفع ذراع rod يقع طرفه فوقها أو منزلقاً بجانبها. المرفق crank (len طول الذراع، rpm) ويُربط طرف الذراع rod عند نهاية ذراعه، ويربط الطرف الآخر بمركز منزلق فيصبح مرفق-منزلق. الخزان reservoir (len العرض، size الارتفاع، level من 0 إلى 1).":"A pump (rpm) drives any nearby piston (up to 220 pixels), and a valve (state=true open or false closed) on the line between them stops the piston when closed. A piston has len (length) and spd (speed factor). A cam (size = radius, ecc = offset, rpm) pushes a rod whose end rests on it, or a slider beside it. A crank (len = arm length, rpm): link a rod end to the tip of its arm and the other end to a slider center to make a slider-crank. A reservoir (len = width, size = height, level from 0 to 1).",
"المشغل الخطي actuator (x,y قاعدته، len أقصى طول، minlen أدنى طول، deg اتجاهه بالدرجات: 0 يمين و90 أسفل، spd) يتمدد ويتقلص ويدفع منزلقاً. المنزلق slider (x,y مركزه، len طول سكته الأفقية، size نصف عرضه، k ثابت إرجاع).":"A linear actuator (x,y = base, len = max length, minlen = min length, deg = direction in degrees: 0 right and 90 down, spd) extends and retracts and pushes a slider. A slider (x,y = center, len = horizontal rail length, size = half-width, k = return constant).",
"الترس الدودي worm (size) يحرّك ترساً مجاوراً بنسبة 1:عدد الأسنان ولا يُدار إلا من محرك. الترس المخروطي bevel يتعشق مع bevel آخر. الحدافة flywheel (size) قرص ثقيل يحتفظ بدورانه. مسمار التثبيت anchor نقطة ثابتة يُربط بها طرف ذراع. العارضة beam (len العرض، size السماكة) سطح ثابت تقف عليه الكرات والأثقال. الثقل weight (size نصف الضلع) يسقط بالجاذبية. المفتاح الحدي limit_switch (size) يحمرّ عند ملامسة أي جسم. المحرك dc_motor مثل المحرك مع volt الجهد.":"A worm (size) drives an adjacent gear at a ratio of 1:tooth count and can only be driven by a motor. A bevel gear meshes with another bevel. A flywheel (size) is a heavy disc that keeps spinning. An anchor pin is a fixed point to which a rod end is linked. A beam (len = width, size = thickness) is a fixed surface that balls and weights rest on. A weight (size = half side) falls under gravity. A limit_switch (size) turns red when any body touches it. A dc_motor is like a motor, with volt for voltage.",
"fixed=true يثبّت العنصر في مكانه (الافتراضي true للمحرك والترس والبكرة والجريدة و false للكرة والعجلة والذراع والثقل). الطلب:":"fixed=true fixes the element in place (default true for motor, gear, pulley and rack, and false for ball, wheel, rod and weight). Request:",
"أضف عناصر أولاً ثم اطلب الشرح.":"Add elements first, then ask for an explanation.",
"اشرح بإيجاز وبالعربية هذا التصميم الميكانيكي وفيزياءه (الجاذبية، الاحتكاك، قانون هوك، نسب التروس، الترس الدودي والمخروطي، الجريدة والترس، ذراع التوصيل، المرفق والمنزلق، الحدافة وعزم القصور، البندول، المضخة والمكبس والصمام الهيدروليكي، المشغل الخطي، الكامة، المفتاح الحدي) في بضع جمل. المشهد:":"Explain briefly, in English, this mechanical design and its physics (gravity, friction, Hooke's law, gear ratios, worm and bevel gears, rack and pinion, connecting rod, slider-crank, flywheel and inertia, pendulum, pump, piston and hydraulic valve, linear actuator, cam, limit switch) in a few sentences. Scene:",
"خطأ:":"Error:",
"تعذّر فهم رد الذكاء الاصطناعي.":"Could not understand the AI response.",
"لم يتم إنشاء أي عنصر صالح.":"No valid element was created.",
"التعرف الصوتي يعمل داخل التطبيق فقط.":"Voice recognition only works inside the app.",
"🎤 جارٍ الاستماع...":"🎤 Listening...",
"يجب السماح بإذن الميكروفون من إعدادات التطبيق.":"Allow microphone permission in the app settings.",
"تعذر التعرف على الصوت (":"Could not recognize speech (",
"لم أسمع شيئاً.":"I didn’t hear anything.",
"امسح":"clear",
"مسح":"Clear",
"تم المسح ✔":"Cleared ✔",
"احذف":"delete",
"احذفي":"delete",
"تم الحذف ✔":"Deleted ✔",
"اختر عنصراً أولاً.":"Select an element first.",
"تراجع":"Undo",
"رجوع":"Back",
"احفظ":"save",
"حمّل":"load",
"حمل":"load",
"استرجع":"restore",
"تشغيل":"Run",
"شغل":"run",
"تم التشغيل ✔":"Started ✔",
"ايقاف":"stop",
"أوقف":"stop",
"اوقف":"stop",
"تم الإيقاف ✔":"Stopped ✔",
"صورة":"Image",
"لقطة":"screenshot",
"صمم":"design",
"صمّم":"design",
"ارسم":"Draw",
"ارسمي":"Draw",
"اعمل":"make",
"انشئ":"create",
"أنشئ":"create",
"سوي":"make",
"ولد":"generate",
"ولّد":"generate",
"لم أسمع وصف التصميم بعد الأمر.":"I didn’t hear a design description after the command.",
"قلت: \"":"You said: \"",
"لم أفهم الأمر. جرّب: \"صمّم لي...\" أو \"أصلح\" أو \"اشرح\" أو \"امسح\".":"I didn’t understand the command. Try: \"design me...\", \"fix\", \"explain\" or \"clear\".",
"المختبر الميكانيكي ⚙️":"Mechanical Lab ⚙️",
"+ ذراع":"+ Rod",
"+ جريدة":"+ Rack",
"حذف المحدد":"Delete selected",
"+ قابض":"+ Clutch",
"+ توجيه":"+ Steering",
"+ ميزان ساعة":"+ Escapement",
"+ طاحونة":"+ Windmill",
"+ مشفّر":"+ Encoder",
"خانة 1":"Slot 1",
"خانة 2":"Slot 2",
"خانة 3":"Slot 3",
"💾 حفظ":"💾 Save",
"📂 تحميل":"📂 Load",
"🖼 صورة":"🖼 Image",
"↩ تراجع":"↩ Undo",
"🤖 روبوت بعجلتين":"🤖 Two-wheeled robot",
"🚙 روبوت استكشاف 4×4":"🚙 4×4 exploration robot",
"🦾 ذراع صناعي 6 محاور":"🦾 6-axis industrial arm",
"ذراع SCARA":"SCARA arm",
"🐾 روبوت رباعي":"🐾 Quadruped robot",
"🧍 روبوت شبيه بالبشر":"🧍 Humanoid robot",
"🚁 مسيّرة رباعية":"🚁 Quadcopter drone",
"اتباع الخط":"Line following",
"روبوت دلتا":"Delta robot",
"+ مفصل ذكي":"+ Smart joint",
"+ عجلة قيادة":"+ Drive wheel",
"+ ليدار":"+ LiDAR",
"+ حساس مسافة":"+ Distance sensor",
"+ كاميرا":"+ Camera",
"+ وحدة IMU":"+ IMU module",
"+ متحكم":"+ Controller",
"+ سيرفو مفصلي":"+ Joint servo",
"إغلاق":"Close",
"اشرح":"Explain",
"أصلح":"Fix",
"تحدث":"Speak",
"مثال: صمم نظام تروس مع محرك وجريدة":"e.g. design a gear system with a motor and a rack",
"محرك":"Motor",
"ترس":"Gear",
"بكرة":"Pulley",
"نابض":"Spring",
"كرة":"Ball",
"بندول":"Pendulum",
"عجلة":"Wheel",
"ذراع توصيل":"Connecting rod",
"جريدة مسننة":"Toothed rack",
"حزام":"Belt",
"مضخة":"Pump",
"مكبس":"Piston",
"صمام":"Valve",
"كامة":"Cam",
"عمود مرفق":"Crankshaft",
"مشغل خطي":"Linear actuator",
"منزلق":"Slider",
"ترس دودي":"Worm gear",
"ترس مخروطي":"Bevel gear",
"حدافة":"Flywheel",
"مسمار تثبيت":"Anchor pin",
"عارضة":"Beam",
"ثقل":"Weight",
"سلسلة":"Chain",
"مفتاح حدي":"Limit switch",
"محرك DC":"DC motor",
"قابض (كلابة)":"Clutch (dog)",
"ذراع روبوت":"Robot arm",
"سير ناقل":"Conveyor belt",
"مسمار حركة":"Lead screw",
"ترس تفاضلي":"Differential gear",
"ممتص صدمات":"Shock absorber",
"نظام توجيه":"Steering system",
"مفصل عام":"Universal joint",
"قابض احتكاكي":"Friction clutch",
"سقاطة":"Ratchet",
"آلية جنيف":"Geneva drive",
"ميزان الساعة":"Escapement",
"لسان سقاطة":"Ratchet pawl",
"منظم طرد مركزي":"Centrifugal governor",
"مروحة":"Fan",
"توربين":"Turbine",
"طاحونة هوائية":"Windmill",
"مشفّر دوّار":"Rotary encoder",
"مقياس ضغط":"Pressure gauge",
"مقياس قوة":"Force gauge",
"محمل كروي":"Ball bearing",
"بيت محمل":"Bearing housing",
"عمود دوران":"Rotating shaft",
"وصلة عمود":"Shaft coupling",
"فرامل":"Brake",
"قرص فرامل":"Brake disc",
"علبة تروس":"Gearbox",
"ترس كوكبي":"Planetary gear",
"عجلة جنزير":"Track wheel",
"ترس وسيط":"Idler gear",
"شداد حزام":"Belt tensioner",
"بكرة شداد":"Tensioner pulley",
"أسطوانة هيدروليكية":"Hydraulic cylinder",
"محرك هيدروليكي":"Hydraulic motor",
"مرشح زيت":"Oil filter",
"مبرد زيت":"Oil cooler",
"مبادل حراري":"Heat exchanger",
"مروحة تبريد":"Cooling fan",
"مشعاع":"Radiator",
"ضاغط هواء":"Air compressor",
"خزان هواء":"Air tank",
"منظم ضغط":"Pressure regulator",
"مزيت":"Lubricator",
"مقياس تدفق":"Flow meter",
"مقياس حرارة":"Thermometer",
"مخمّد نابضي":"Spring damper",
"نابض لوي":"Torsion spring",
"ثقل موازن":"Counterweight",
"مفصلة":"Hinge",
"سكة خطية":"Linear rail",
"محمل خطي":"Linear bearing",
"دعامة عمود":"Shaft support",
"مانع تسرب":"Seal",
"حشية":"Gasket",
"شبكة ترشيح":"Filter mesh",
"مخرج عادم":"Exhaust outlet",
"مدخل هواء":"Air intake",
"غرفة احتراق":"Combustion chamber",
"تابع كامة":"Cam follower",
"لامركزي":"Eccentric",
"محرك اهتزاز":"Vibration motor",
"خلية وزن":"Load cell",
"ملزمة تثبيت":"Fixture clamp",
"منجلة":"Vise",
"مثقاب":"Drill",
"منشار":"Saw",
"مخرطة":"Lathe",
"حساس ترس":"Gear sensor",
"محرك سيرفو":"Servo motor",
"محرك خطوي":"Stepper motor",
"مولد كهربائي":"Electric generator",
"مولد تيار متناوب":"Alternator",
"محرك بادئ":"Starter motor",
"ملف لولبي":"Solenoid",
"مغناطيس كهربائي":"Electromagnet",
"مشغل خطي كهربائي":"Electric linear actuator",
"لولب كروي":"Ball screw",
"سكة تلسكوبية":"Telescopic rail",
"دليل خطي":"Linear guide",
"مشفّر خطي":"Linear encoder",
"حساس اقتراب":"Proximity sensor",
"حساس ضوئي":"Light sensor",
"حساس حرارة":"Temperature sensor",
"منظم تدفق":"Flow regulator",
"صمام عدم رجوع":"Check valve",
"صمام تنفيس":"Relief valve",
"صمام اتجاهي":"Directional valve",
"مرشح هيدروليكي":"Hydraulic filter",
"مراكم هيدروليكي":"Hydraulic accumulator",
"مجمع هيدروليكي":"Hydraulic manifold",
"أسطوانة هوائية":"Pneumatic cylinder",
"صمام هوائي":"Pneumatic valve",
"مضخة تفريغ":"Vacuum pump",
"كاتم صوت":"Silencer",
"فوهة":"Nozzle",
"فوهة رش":"Spray nozzle",
"مسنن سلسلة":"Sprocket",
"ترس وجريدة":"Rack and pinion",
"ترس حلزوني":"Helical gear",
"ترس داخلي":"Internal gear",
"عجلة احتكاك":"Friction wheel",
"كاليبر فرامل":"Brake caliper",
"وصلة قرصية":"Disc coupling",
"وصلة مرنة":"Flexible coupling",
"قابض حدافة":"Flywheel clutch",
"مضخة زيت":"Oil pump",
"مضخة ماء":"Water pump",
"وحدة تزييت":"Lubrication unit",
"مجفف ومرشح هواء":"Air dryer and filter",
"منظم هواء":"Air regulator",
"مفتاح ضغط":"Pressure switch",
"مفتاح تدفق":"Flow switch",
"منظم حرارة":"Thermostat regulator",
"ملف تبريد":"Cooling coil",
"مكثف":"Condenser",
"مبخر":"Evaporator",
"محرك احتراق":"Combustion engine",
"عمود كامات":"Camshaft",
"رأس أسطوانة":"Cylinder head",
"حلقة مكبس":"Piston ring",
"حاقن وقود":"Fuel injector",
"مرشح هواء":"Air cleaner",
"كاتم عادم":"Muffler",
"مجمع عادم":"Exhaust manifold",
"قفل تفاضلي":"Differential lock",
"مفصل سرعة ثابتة":"CV joint",
"قضيب التواء":"Torsion bar",
"نابض ورقي":"Leaf spring",
"ممتص صدمات لولبي":"Coilover shock",
"قاعدة مطاطية":"Rubber mount",
"عازل اهتزاز":"Vibration isolator",
"خطاف حمولة":"Load hook",
"رافعة سلسلة":"Chain hoist",
"ونش":"Winch",
"رافعة":"Crane",
"رافعة مقصية":"Scissor lift",
"رافعة هيدروليكية":"Hydraulic lift",
"أسطوانة تثبيت":"Clamping cylinder",
"معصم روبوت":"Robot wrist",
"قابض خطي":"Linear gripper",
"منضدة دوارة":"Rotary table",
"منضدة تقسيم":"Indexing table",
"محمل منضدة دوارة":"Turntable bearing",
"قطعة تشغيل":"Workpiece",
"حامل أداة":"Tool holder",
"قاطع تفريز":"Milling cutter",
"قرص تجليخ":"Grinding wheel",
"ظرف مثقاب":"Drill chuck",
"قاطع تروس":"Gear cutter",
"شعلة لحام":"Welding torch",
"مغزل CNC":"CNC spindle",
"خزان سائل تبريد":"Coolant tank",
"ناقل رايش":"Chip conveyor",
"حاجز آلة":"Machine guard",
"قفل أمان":"Safety lock",
"إيقاف طوارئ":"Emergency stop",
"لوحة تحكم":"Control panel",
"قاعدة روبوت":"Robot base",
"مفصل روبوت":"Robot joint",
"عجلة روبوت":"Robot wheel",
"حساس ليدار":"LiDAR sensor",
"حساس فوق صوتي":"Ultrasonic sensor",
"كاميرا روبوت":"Robot camera",
"وحدة قياس الحركة IMU":"IMU (inertial measurement unit)",
"بطارية روبوت":"Robot battery",
"متحكم روبوت":"Robot controller",
"مشغل محركات":"Motor driver",
"محرك سيرفو مفصلي":"Joint servo motor",
"ساق روبوت":"Robot leg",
"جنزير روبوت":"Robot track",
"وصلة ذراع":"Arm link",
"مروحة مسيّرة":"Drone propeller",
"حساس تتبع خط":"Line-following sensor",
"هيكل ميكانيكي":"Mechanical frame",
"لوحة قاعدة":"Base plate",
"حامل تثبيت":"Mounting bracket",
"زاوية تثبيت":"Mounting angle",
"شفة ربط":"Connecting flange",
"فاصل ميكانيكي":"Mechanical spacer",
"وردة معدنية":"Metal washer",
"مسمار ربط":"Bolt",
"صامولة":"Nut",
"قضيب ملولب":"Threaded rod",
"قضيب قلاوظ":"Studding rod",
"مجرى مفتاح":"Keyway",
"مفتاح عمود":"Shaft key",
"حلقة تثبيت":"Retaining ring",
"حلقة حجز":"Circlip",
"جلبة":"Bushing",
"محمل انزلاقي":"Plain bearing",
"محمل دفع":"Thrust bearing",
"بيت محمل قائم":"Pillow block housing",
"طوق عمود":"Shaft collar",
"عمود مسنن طولي":"Splined shaft",
"عمود مرن":"Flexible shaft",
"دليل سلسلة":"Chain guide",
"دليل حزام":"Belt guide",
"غطاء حزام":"Belt cover",
"غطاء تروس":"Gear cover",
"غطاء عمود":"Shaft cover",
"محدد حركة":"Motion limiter",
"مصد نهاية":"End stop",
"مفصلة زنبركية":"Spring hinge",
"نابض غازي":"Gas spring",
"نابض شد":"Tension spring",
"نابض ضغط":"Compression spring",
"نابض قرصي":"Disc spring",
"نابض متموج":"Wave spring",
"مصد مطاطي":"Rubber bumper",
"قاعدة عزل اهتزاز":"Anti-vibration base",
"قدم ضبط":"Leveling foot",
"عجلة دوارة حرة":"Free-spinning caster",
"بكرة مسار":"Track roller",
"أسطوانة حرة":"Idle roller",
"أسطوانة توجيه":"Guide roller",
"محدد خطي":"Linear stop",
"سكة انزلاق":"Slide rail",
"عمود تلسكوبي":"Telescopic shaft",
"غطاء منفاخ":"Bellows cover",
"منفاخ مرن":"Flexible bellows",
"كوع أنبوب":"Pipe elbow",
"وصلة أنبوب T":"T pipe fitting",
"وصلة فك وتركيب":"Union fitting",
"خرطوم مرن":"Flexible hose",
"وصلة سريعة":"Quick coupler",
"مشبك أنبوب":"Pipe clamp",
"نافذة فحص":"Sight window",
"حوض زيت":"Oil pan",
"بلف تشحيم":"Grease fitting",
"خط تزييت":"Lubrication line",
"عداد ميكانيكي":"Mechanical counter",
"محدد عزم":"Torque limiter",
"قابض حر":"Freewheel clutch",
"قابض طرد مركزي":"Centrifugal clutch",
"طبلة فرامل":"Brake drum",
"حذاء فرامل":"Brake shoe",
"شريط فرامل":"Band brake",
"ثقل طرد مركزي":"Centrifugal weight",
"ثقل موازنة":"Balancing weight",
"مخمّد اهتزاز":"Vibration damper",
"مخمّد التواء":"Torsional damper",
"منظم بندولي":"Pendulum governor",
"عجلة سقاطة":"Ratchet wheel",
"دبوس تقسيم":"Index pin",
"قفل تعشيق":"Interlock",
"مشبك قلاب":"Toggle clamp",
"دبوس تحرير سريع":"Quick-release pin",
"حامل مشغل خطي":"Linear actuator mount",
"خرطوم هيدروليكي":"Hydraulic hose",
"خرطوم هوائي":"Pneumatic hose",
"خزان هيدروليكي":"Hydraulic tank",
"مرشح هوائي":"Pneumatic filter",
"مزيت هوائي":"Pneumatic lubricator",
"مجفف هواء":"Compressed air dryer",
"قاذف تفريغ":"Vacuum ejector",
"محرك مداري هيدروليكي":"Hydraulic orbital motor",
"مقسم تدفق":"Flow divider",
"صمام تخفيض ضغط":"Pressure reducing valve",
"صمام تسلسلي":"Sequence valve",
"صمام تحويل":"Changeover valve",
"صمام إبرة":"Needle valve",
"صمام فراشة":"Butterfly valve",
"صمام كروي":"Ball valve",
"صمام بوابة":"Gate valve",
"قابض هوائي":"Pneumatic gripper",
"مشغل دوار":"Rotary actuator",
"منزلق خطي":"Linear slide",
"منزلق عرضي":"Cross slide",
"طاولة آلة":"Machine table",
"عمود آلة":"Machine column",
"سرير مخرطة":"Lathe bed",
"غراب متحرك":"Tailstock",
"ظرف تثبيت":"Fixing chuck",
"قميط تثبيت":"Hold-down clamp",
"فك منجلة":"Vise jaw",
"لوح زاوية":"Angle plate",
"لوح تجهيز":"Fixture plate",
"مثقاب عمودي":"Vertical drill",
"منشار شريطي":"Band saw",
"آلة تجليخ":"Grinding machine",
"طاولة تفريز":"Milling table",
"محور CNC":"CNC axis",
"محرك خطي":"Linear motor",
"مشفّر دوار":"Rotary encoder",
"مصد مفتاح حدي":"Limit switch bumper",
"غطاء حماية":"Protective cover",
"باب حماية":"Safety door",
"مفتاح تعشيق أمان":"Safety interlock switch",
"وصلة قص أمان":"Shear safety coupling",
"مسمار قص":"Shear pin",
"حلقة رفع":"Lifting eye",
"قيد رفع":"Lifting shackle",
"مجموعة بكرات":"Pulley block",
"أسطوانة كابل":"Cable drum",
"حبل سلكي":"Wire rope",
"شداد كابل":"Cable tensioner",
"رافعة لولبية":"Screw jack",
"رافعة دودية":"Worm jack",
"شداد سلسلة":"Chain tensioner",
"وصلة جنزير":"Track link",
"مسنن جنزير":"Track sprocket",
"جنزير مطاطي":"Rubber track",
"صرة عجلة":"Wheel hub",
"محور عجلات":"Wheel axle",
"محور قصير":"Stub axle",
"مسمار محور توجيه":"Kingpin",
"ذراع توجيه":"Steering arm",
"جريدة توجيه":"Steering rack",
"ترس توجيه":"Steering gear",
"ذراع تعليق":"Suspension arm",
"ذراع تحكم":"Control arm",
"مفصل كروي":"Ball joint",
"محمل طرف قضيب":"Rod end bearing",
"جلبة مطاطية":"Rubber bushing",
"قضيب اتزان":"Stabilizer bar",
"نابض تعليق":"Suspension spring",
"حامل ممتص صدمات":"Shock mount",
"حامل محرك":"Motor mount",
"ذراع اختيار تروس":"Gear selector arm",
"شوكة تعشيق":"Shift fork",
"مزامن تروس":"Gear synchronizer",
"حامل تروس كوكبية":"Planet carrier",
"ترس شمسي":"Sun gear",
"ترس حلقي":"Ring gear",
"ترس كوكبي صغير":"Small planet gear",
"ترس مخروطي صغير":"Bevel pinion",
"ترس تاجي":"Crown gear",
"ترس هايبود":"Hypoid gear",
"ترس مستقيم":"Spur gear",
"ترس حلزوني مزدوج":"Double helical gear",
"مجموعة تروس":"Gear set",
"ترس قائد صغير":"Drive pinion",
"قرص احتكاك":"Friction disc",
"صفيحة قابض":"Clutch plate",
"صفيحة ضغط":"Pressure plate",
"محمل تحرير قابض":"Clutch release bearing",
"محمل اتجاه واحد":"One-way bearing",
"محمل إبر":"Needle bearing",
"محمل أسطواني":"Roller bearing",
"محمل كروي ذاتي المحاذاة":"Self-aligning ball bearing",
"مانع غبار المحمل":"Bearing dust seal",
"مشفّر عمود":"Shaft encoder",
"حساس عزم":"Torque sensor",
"حساس قوة":"Force sensor",
"حساس اهتزاز":"Vibration sensor",
"حساس سرعة دوران":"RPM sensor",
"مرسل ضغط":"Pressure transmitter",
"حساس تدفق":"Flow sensor",
"حساس مستوى زيت":"Oil level sensor",
"مسبار حرارة":"Temperature probe",
"ثرموستات ميكانيكي":"Mechanical thermostat",
"مضخة طرد مركزي":"Centrifugal pump",
"مضخة تروس":"Gear pump",
"مضخة مكبسية":"Piston pump",
"مضخة غشائية":"Diaphragm pump",
"مضخة تمعجية":"Peristaltic pump",
"بيت مرشح هيدروليكي":"Hydraulic filter housing",
"فاصل زيت":"Oil separator",
"فاصل زيت وهواء":"Oil-air separator",
"غطاء مروحة تبريد":"Cooling fan shroud",
"دافع مضخة":"Pump impeller",
"غلاف حلزوني":"Volute casing",
"ناشر تدفق":"Flow diffuser",
"دوار توربين مائي":"Water turbine rotor",
"مرحلة توربين بخاري":"Steam turbine stage",
"ضاغط توربين غازي":"Gas turbine compressor",
"أنبوب عادم":"Exhaust pipe",
"مجمع سحب":"Intake manifold",
"بوابة خانق":"Throttle body",
"ترس حدافة":"Flywheel ring gear",
"حزام توقيت":"Timing belt",
"سلسلة توقيت":"Timing chain",
"نابض صمام":"Valve spring",
"ذراع هزاز":"Rocker arm",
"قضيب دفع":"Pushrod",
"رافع صمام":"Valve lifter",
"كتلة محرك":"Engine block",
"مرشح زيت محرك":"Engine oil filter",
"مضخة وقود":"Fuel pump",
"قميص تبريد":"Cooling jacket",
"مروحة مشعاع":"Radiator fan",
"صمام حراري":"Thermostatic valve",
"مشتت حراري":"Heat sink",
"يتحرك المكبس دورياً، وإذا وُجدت مضخة ضمن 220 بكسل يتبع سرعتها؛ صمام مغلق على الخط بينهما يوقفه. يدفع منزلقاً أفقياً بطرف قضيبه.":"The piston moves cyclically; if a pump is within 220 pixels it follows its speed, and a closed valve on the line between them stops it. It pushes a horizontal slider with its rod end.",
"اسحب طرف ذراع (rod) فوق مسمار المرفق ليتحرك معه. اربط طرفه الآخر بمركز منزلق للحصول على آلية مرفق-منزلق.":"Drag a rod end onto the crank pin so it moves with it. Link its other end to a slider center to get a slider-crank mechanism.",
"اسحب طرفي الحزام فوق بكرتين/ترسين/محرك ليدورا معاً بنفس الاتجاه.":"Drag the belt ends onto two pulleys/gears/motor so they rotate together in the same direction.",
"اسحب طرفي السلسلة فوق ترسين ليدورا معاً بنفس الاتجاه وبنسبة نصفي القطر.":"Drag the chain ends onto two gears so they rotate together in the same direction at the ratio of their radii.",
"يتحرك أفقياً على سكته. يدفعه مشغل خطي أو مكبس أو كامة، وإذا ربطت ذراعاً بمركزه ومرفق يتحرك به. ثابت الإرجاع 0 = حر.":"Moves horizontally on its rail. It is pushed by a linear actuator, piston or cam, and if you link a rod to its center with a crank it moves with it. Return constant 0 = free.",
"نقطة ثابتة: اسحب طرف ذراع (rod) فوقها ليدور الذراع حولها.":"Fixed point: drag a rod end onto it so the rod rotates around it.",
"يحرّك ترساً مجاوراً بنسبة 1 : عدد أسنانه، ولا يُدار إلا من محرك (ذاتي القفل).":"Drives an adjacent gear at a ratio of 1 : its tooth count, and can only be driven by a motor (self-locking).",
"يتعشق مع ترس مخروطي آخر لنقل الحركة بزاوية 90° (الاتجاه اصطلاحي في الرسم ثنائي الأبعاد).":"Meshes with another bevel gear to transmit motion at 90° (the direction is conventional in the 2D drawing).",
"قرص ثقيل: يتسارع ببطء ولا يتوقف فجأة عند فصل المحرك. السرعة الابتدائية تُدخل من الخاصية rpm.":"Heavy disc: accelerates slowly and does not stop suddenly when the motor is disconnected. Set the initial speed with the rpm property.",
"يحمرّ ويضيء عند ملامسة أي جسم متحرك (كرة، ثقل، منزلق، ذراع...).":"Turns red and lights up when any moving body touches it (ball, weight, slider, rod...).",
"ثقل يسقط بالجاذبية ويقف على الأرض أو العارضة أو الجريدة. ألغِ التثبيت ليسقط.":"A weight that falls under gravity and rests on the ground, a beam or a rack. Unpin it to let it fall.",
"عارضة ثابتة تقف عليها الكرات والعجلات والأثقال.":"A fixed beam that balls, wheels and weights rest on.",
"فكّان يفتحان ويغلقان. انقر عليه لفتحه/إغلاقه يدوياً، أو اتركه يعمل تلقائياً.":"Two jaws that open and close. Tap it to open/close manually, or let it run automatically.",
"ذراع بثلاثة مفاصل تتحرك بسلاسة؛ طرفها يدفع منزلقاً أو يضغط مفتاحاً حدياً.":"A three-joint arm that moves smoothly; its tip pushes a slider or presses a limit switch.",
"يسحب أي كرة أو عجلة أو ثقل فوق سطحه أفقياً بسرعة sv (سالبة = للخلف).":"Drags any ball, wheel or weight on its surface horizontally at speed sv (negative = backward).",
"يحوّل الدوران إلى حركة خطية بطيئة لصامولة تدفع المنزلق، وتعكس اتجاهها عند الحدّين.":"Converts rotation into slow linear motion of a nut that pushes the slider, reversing at both limits.",
"يدير عجلتين (wheel) موضوعتين عند طرفيه. ثبّت إحداهما لترى الأخرى تتسارع. يُدار بتعشيقه مع ترس/محرك.":"Drives two wheels placed at its ends. Pin one to see the other speed up. Drive it by meshing it with a gear/motor.",
"نابض مع أسطوانة تخميد؛ زد التخميد ليقل الاهتزاز. اسحب كرته لتجربته.":"A spring with a damping cylinder; increase damping to reduce vibration. Drag its ball to try it.",
"يدوّر العجلتين الأماميتين عند تدويره (بتعشيق محرك) أو يدوياً من حقل الزاوية.":"Turns the two front wheels when rotated (by meshing a motor) or manually from the angle field.",
"ينقل الحركة بزاوية انحناء deg مع تذبذب في السرعة مثل المفصل الحقيقي.":"Transmits motion at a bend angle deg with speed fluctuation like a real joint.",
"انقر عليه: مغلق ينقل الحركة، مفتوح يقطعها. القيم بينهما = انزلاق.":"Tap it: engaged transmits motion, disengaged cuts it. Values in between = slip.",
"يدور في اتجاه واحد فقط؛ الاتجاه يُعكس بالحقل ori.":"Rotates in one direction only; reverse the direction with the ori field.",
"لسان يمنع الترس القريب منه من الدوران بعكس عقارب الساعة (يُعكس بالحقل ori).":"A pawl that stops the nearby gear from turning counterclockwise (reversed with the ori field).",
"يحوّل دوران الدخل المستمر إلى دوران متقطع (ربع لفة لكل دورة) لما يتعشق به.":"Converts continuous input rotation into intermittent rotation (a quarter turn per revolution) for whatever it meshes with.",
"ينظّم الدوران بنبضات tik-tok؛ السرعة بالحقل spd.":"Regulates rotation with tick-tock pulses; set speed with the spd field.",
"كرتان تتباعدان بزيادة سرعة الدوران (الطرد المركزي).":"Two balls that move apart as rotation speed increases (centrifugal force).",
"تدفع الأجسام القريبة في اتجاه deg؛ تدير أيضاً التوربين والطاحونة أمامها.":"Pushes nearby bodies in the deg direction; also drives a turbine or windmill in front of it.",
"يدور بتدفق مضخة قريبة (ما لم يُغلق صمام بينهما) أو بمروحة، ويدير ما يتعشق به.":"Rotates from the flow of a nearby pump (unless a valve between them is closed) or a fan, and drives whatever it meshes with.",
"تدور بسرعة الرياح (حقل rpm) وبمروحة أمامها، وتدير ما يتعشق بها.":"Rotates with the wind speed (rpm field) and with a fan in front of it, and drives whatever it meshes with.",
"يقرأ زاوية الدوران والسرعة ويعرضهما؛ يمرّر الحركة لما يتعشق به.":"Reads and displays rotation angle and speed; passes motion to whatever it meshes with.",
"يقرأ ضغط المضخات القريبة (يهبط عند إغلاق صمام بينهما). ألغِ الوضع التلقائي لضبطه يدوياً.":"Reads the pressure of nearby pumps (drops when a valve between them is closed). Turn off auto mode to set it manually.",
"يقيس قوة السحب/الدفع بالنيوتن من استطالة نابضه. علّق ثقلاً أو ادفعه بجسم.":"Measures pull/push force in newtons from its spring extension. Hang a weight on it or push it with a body.",
"أسطوانة هيدروليكية: تتحرك عند وجود مضخة قريبة، ويتوقف الشوط عند إغلاق الصمام الموجود على مسار المضخة.":"Hydraulic cylinder: moves when a pump is nearby, and the stroke stops when the valve on the pump line is closed.",
"محرك هيدروليكي: يستمد سرعة دورانه من أقرب مضخة؛ الصمام المغلق يقطع التدفق.":"Hydraulic motor: takes its speed from the nearest pump; a closed valve cuts the flow.",
"عمود نقل حركة: يتعشق مع التروس والعناصر الدوارة القريبة وينقل السرعة الزاوية.":"Transmission shaft: meshes with nearby gears and rotating elements and transfers angular speed.",
"وصلة مرنة بين عمودين متقاربين؛ ضعها بين عناصر الدوران لتوضيح نقطة الربط.":"Flexible coupling between two close shafts; place it between rotating elements to show the connection point.",
"فرامل: انقر زر التفعيل في الخصائص لإبطاء أقرب عنصر دوار مجاور.":"Brake: tap the activate button in the properties to slow the nearest rotating element.",
"قابض: افتح/أغلق نقل الحركة من زر الخصائص؛ عند الفتح ينقطع النقل عبر القابض.":"Clutch: open/close motion transfer from the properties button; when open, transfer through the clutch is cut.",
"ضاغط هواء: يدور عند تعشيقه مع محرك، ويغذي خزان الهواء القريب بضغط متزايد.":"Air compressor: rotates when meshed with a motor and feeds the nearby air tank with increasing pressure.",
"خزان هواء: يخزن ضغط الضاغط القريب ويعرض قيمة الضغط التقريبية.":"Air tank: stores pressure from the nearby compressor and shows the approximate pressure.",
"مروحة: تدور عند نقل الحركة إليها، وتظهر سرعة دورانها في الخصائص.":"Fan: rotates when motion is transferred to it, and shows its speed in the properties.",
"نابض ومخمّد: خصائصه k للصلابة و damp للتخميد؛ يمكن سحب طرفه لاختبار الاستجابة.":"Spring and damper: k sets stiffness and damp sets damping; drag its end to test the response.",
"مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.":"Extra component that can be moved and resized in size and length from the properties panel.",
"قاعدة متحركة؛ استخدم أزرار القيادة في الخصائص أو اختر قالب روبوت كامل.":"Mobile base; use the drive buttons in the properties or pick a complete robot template.",
"مفصل دوراني قابل لتغيير زاويته وحدود حركته.":"Revolute joint with adjustable angle and motion limits.",
"عجلة قيادة للروبوت الأرضي؛ ترتبط حركتها بأوامر القاعدة.":"Drive wheel for a ground robot; its motion follows base commands.",
"حساس مسح محيطي تمثيلي لإظهار مجال الرؤية.":"Illustrative surround scanning sensor showing the field of view.",
"حساس مسافة أمامي تمثيلي.":"Illustrative front distance sensor.",
"كاميرا روبوت تمثيلية مع مجال رؤية.":"Illustrative robot camera with a field of view.",
"حساس اتجاه وتسارع تمثيلي.":"Illustrative orientation and acceleration sensor.",
"مصدر طاقة افتراضي قابل لضبط الجهد والسعة.":"Virtual power source with adjustable voltage and capacity.",
"وحدة تحكم منطقية افتراضية للروبوت.":"Virtual logic control unit for the robot.",
"درايفر للتحكم بسرعة واتجاه المحركات.":"Driver for controlling motor speed and direction.",
"سيرفو لمفاصل الأذرع والروبوتات.":"Servo for arm and robot joints.",
"وصلة/ساق قابلة للتحريك في نماذج الروبوتات متعددة الأرجل.":"Movable link/leg in multi-legged robot models.",
"مجموعة جنزير للروبوتات المجنزرة.":"Track assembly for tracked robots.",
"وصلة هيكلية ضمن الذراع الروبوتية.":"Structural link within the robot arm.",
"وحدة دفع للمسيّرة؛ تمثيل بصري وليس نموذج طيران واقعي.":"Drone thrust unit; a visual representation, not a realistic flight model.",
"حساس تتبع خط تمثيلي لروبوتات المسار.":"Illustrative line-following sensor for path robots.",
"مسمار سداسي الرأس":"Hex head bolt",
"مسمار ألن":"Allen bolt",
"مسمار غاطس":"Countersunk screw",
"مسمار كتف":"Shoulder bolt",
"مسمار حلقي":"Eye bolt",
"صامولة فراشة":"Wing nut",
"صامولة قفل":"Lock nut",
"صامولة تاجية":"Castle nut",
"برشام":"Rivet",
"برشام أعمى":"Blind rivet",
"دبوس توجيه":"Dowel pin",
"دبوس مخروطي":"Taper pin",
"دبوس زنبركي":"Spring pin",
"دبوس شوكة":"Cotter pin",
"صفيحة معايرة":"Shim plate",
"صفيحة مقاومة تآكل":"Wear plate",
"صفيحة تقوية":"Reinforcement plate",
"دعامة تقوية":"Stiffening brace",
"عمود دعم":"Support column",
"عارضة I":"I-beam",
"قطاع ألمنيوم T":"Aluminum T-profile",
"وصلة قطاعات":"Profile connector",
"وصلة زاوية":"Corner connector",
"قاعدة مانعة للاهتزاز":"Anti-vibration pad",
"حامل صدمات":"Bumper mount",
"محمل تماس زاوي":"Angular contact bearing",
"محمل مخروطي":"Tapered bearing",
"محمل بكرات متصالبة":"Crossed roller bearing",
"عربة سكة خطية":"Linear rail carriage",
"كتلة توجيه خطية":"Linear guide block",
"مبيت محمل":"Bearing housing unit",
"مبيت محمل مشطور":"Split bearing housing",
"صامولة قفل محمل":"Bearing lock nut",
"مانع تسرب زيتي":"Oil seal",
"مانع تسرب متاهة":"Labyrinth seal",
"حلقة O":"O-ring",
"حلقة رباعية":"Quad ring",
"حشوة عمود":"Shaft packing",
"حشية شفة":"Flange gasket",
"عمود مجوف":"Hollow shaft",
"عمود متدرج":"Stepped shaft",
"عمود لا مركزي":"Eccentric shaft",
"محور مسنن داخلي":"Internal splined hub",
"جلبة تثبيت مخروطية":"Tapered locking bushing",
"مهايئ عمود":"Shaft adapter",
"قارنة فكّية":"Jaw coupling",
"قارنة شبكية":"Grid coupling",
"قارنة أولدهام":"Oldham coupling",
"قارنة منفاخية":"Bellows coupling",
"قارنة صفائح":"Laminated disc coupling",
"قارنة سلسلة":"Chain coupling",
"قارنة تروس":"Gear coupling",
"قارنة مائعة":"Fluid coupling",
"عمود نقل الحركة":"Drive shaft",
"عمود كردان":"Cardan shaft",
"نصف عمود":"Half shaft",
"أسطوانة فرامل رئيسية":"Brake master cylinder",
"دواسة فرامل":"Brake pedal",
"فرامل يد":"Handbrake",
"شوكة قابض":"Clutch fork",
"غلاف علبة تروس":"Gearbox casing",
"علبة تحويل الحركة":"Transfer case",
"علبة تخفيض":"Reduction gearbox",
"علبة زيادة سرعة":"Speed-increasing gearbox",
"مخفض سيكلويدي":"Cycloidal reducer",
"ناقل توافقي":"Harmonic drive",
"قطاع ترس":"Gear sector",
"مبيت تروس":"Gear housing",
"سلسلة بكرات":"Roller chain",
"سلسلة صفائحية":"Leaf chain",
"سلسلة صامتة":"Silent chain",
"وصلة سلسلة رئيسية":"Chain master link",
"حزام V":"V-belt",
"بكرة توقيت":"Timing pulley",
"بكرة حبل":"Rope sheave",
"بكرة رفع جانبية":"Side lifting pulley",
"بكرة كابل":"Cable pulley",
"كاشط حزام":"Belt scraper",
"أسطوانة ناقل":"Conveyor roller",
"أسطوانة قيادة ناقل":"Conveyor drive roller",
"أسطوانة نهاية ناقل":"Conveyor tail roller",
"ناقل لولبي":"Screw conveyor",
"رافعة دلاء":"Bucket elevator",
"مغذي اهتزازي":"Vibratory feeder",
"مغذي دوار":"Rotary feeder",
"وحدة كرات نقل":"Ball transfer unit",
"مقسم دوار":"Rotary diverter",
"كامة أسطوانية":"Barrel cam",
"كامة وجهية":"Face cam",
"مقعد صمام":"Valve seat",
"دليل صمام":"Valve guide",
"علبة عمود المرفق":"Crankcase",
"أنبوب سحب الزيت":"Oil pickup tube",
"بنز مكبس":"Piston pin",
"محمل ذراع التوصيل":"Connecting rod bearing",
"موازن اهتزاز المحرك":"Engine vibration damper",
"توربين شاحن توربيني":"Turbocharger turbine",
"ضاغط شاحن توربيني":"Turbocharger compressor",
"صمام تنفيس توربو":"Turbo wastegate",
"مبرد هواء الشحن":"Charge air cooler",
"أنبوب عادم مرن":"Flexible exhaust pipe",
"قلب المشعاع":"Radiator core",
"خزان تمدد":"Expansion tank",
"مراكم مكبسي":"Piston accumulator",
"مراكم غشائي":"Diaphragm accumulator",
"كتلة دائرة هيدروليكية":"Hydraulic circuit block",
"وصلة فصل هيدروليكية سريعة":"Hydraulic quick release coupling",
"صمام موازنة حمل":"Counterbalance valve",
"صمام تثبيت حمل":"Load holding valve",
"أسطوانة هيدروليكية تلسكوبية":"Telescopic hydraulic cylinder",
"أسطوانة مزدوجة القضيب":"Double-rod cylinder",
"أسطوانة بلا قضيب":"Rodless cylinder",
"محرك هوائي":"Air motor",
"محرك هوائي بريش":"Vane air motor",
"مولد تفريغ":"Vacuum generator",
"حامل كأس شفط":"Suction cup holder",
"محمل هوائي":"Air bearing",
"محمل هيدروستاتيكي":"Hydrostatic bearing",
"محمل مغناطيسي":"Magnetic bearing",
"محمل وسادات مائلة":"Tilting pad bearing",
"حلقة تشحيم محمل":"Bearing oil ring",
"حلقة تأريض عمود":"Shaft grounding ring",
"مجموعة قفل بلا مفتاح":"Keyless locking assembly",
"قرص تثبيت انكماشي":"Shrink disc",
"صامولة تركيب هيدروليكية":"Hydraulic mounting nut",
"شفة عمياء":"Blind flange",
"شفة عنق لحام":"Weld neck flange",
"شفة فتحة قياس":"Orifice flange",
"شريحة عزل نظارية":"Spectacle blind",
"قارنة أخدودية":"Grooved coupling",
"وصلة فك أنابيب":"Pipe union",
"مشبك إصلاح أنبوب":"Pipe repair clamp",
"حلقة تمدد أنابيب":"Pipe expansion loop",
"علاقة زنبركية":"Spring hanger",
"علاقة حمل ثابت":"Constant load hanger",
"مانع طرق مائي":"Water hammer arrestor",
"جسر حوامل أنابيب":"Pipe support bridge",
"باب آلة":"Machine door",
"غطاء تلسكوبي":"Telescopic cover",
"صينية رايش":"Chip tray",
"فوهة تبريد آلة":"Machine coolant nozzle",
"إسفين تسوية آلة":"Machine leveling wedge",
"مسمار أساس":"Foundation bolt",
"فك ظرف مخرطة":"Lathe chuck jaw",
"ظرف ثلاثي الفكوك":"Three-jaw chuck",
"ظرف رباعي الفكوك":"Four-jaw chuck",
"حامل أداة مخرطة":"Lathe tool holder",
"كم غراب متحرك":"Tailstock quill",
"عمود دوران آلة تفريز":"Milling machine spindle",
"ذراع مبدل أدوات":"Tool changer arm",
"مخزن أدوات CNC":"CNC tool magazine",
"منزلق ذيل حمامة":"Dovetail slide",
"سلسلة حمل كابلات":"Cable carrier chain",
"حلقة انزلاق":"Slip ring",
"محدد نهاية ميكانيكي":"Mechanical end limiter",
"مصد تجاوز الحركة":"Overtravel bumper",
"حافة أمان حساسة":"Sensitive safety edge",
"قاطع زيادة سرعة":"Overspeed breaker",
"مؤقت ميكانيكي":"Mechanical timer",
"مفتاح حدي ببكرة":"Roller limit switch",
"عارضة توزيع رفع":"Lifting spreader beam",
"حمالة سلسلة":"Chain sling",
"شداد لولبي":"Turnbuckle",
"ونش يدوي":"Hand winch",
"رافعة كهربائية":"Electric hoist",
"رافعة ذراع":"Jib crane",
"منصة رفع مقصية":"Scissor lift platform",
"طاولة رفع هيدروليكية":"Hydraulic lift table",
"شوكة رافعة شوكية":"Forklift fork",
"مفصل كوع روبوت":"Robot elbow joint",
"مفصل كتف روبوت":"Robot shoulder joint",
"مفصل رسغ روبوت":"Robot wrist joint",
"مبدل أداة روبوت":"Robot tool changer",
"قابض شفط روبوت":"Robot suction gripper",
"عجلة أومني روبوت":"Robot omni wheel",
"عجلة ميكانوم":"Mecanum wheel",
"عجلات هبوط مسيرة":"Drone landing gear",
"ذراع مسيرة قابل للطي":"Folding drone arm",
"دفة سفينة":"Ship rudder",
"ونش مرساة":"Anchor winch",
"عمود مأخذ قدرة":"Power take-off shaft",
"سكين محراث":"Plow share",
"وحدة توزيع بذور":"Seed metering unit",
"محرك تتبع شمسي":"Solar tracking motor",
"شفرة توربين رياح":"Wind turbine blade",
"فرامل كهرومغناطيسية":"Electromagnetic brake",
"فرامل تيارات دوامية":"Eddy current brake",
"عداد مسافة ميكانيكي":"Mechanical odometer",
"مفتاح عزم":"Torque wrench",
"ساحب محمل":"Bearing puller",
"مكبس عمودي يدوي":"Manual arbor press",
"هيكل مكبس هيدروليكي":"Hydraulic press frame",
"مجموعة قالب":"Die set",
"لولب بثق":"Extrusion screw",
"أسطوانة درفلة":"Rolling mill roll",
"مقوم أسلاك":"Wire straightener",
"منصة تدوير لحام":"Welding turntable",
"عدة تثبيت لحام":"Welding fixture kit",
"كتلة تثبيت معيارية":"Modular clamping block",
"مسبار قياس آلة":"Machine touch probe",
"مسبار طول أداة":"Tool length probe",
"قاطع تسوية":"Face mill",
"قاطع طرفي":"End mill",
"قاطع قلاوظ":"Thread tap",
"مقوم حجر جلخ":"Grinding wheel dresser",
"عجلة منشار شريطي":"Band saw wheel",
"غطاء شفط غبار":"Dust extraction hood",
"فاصل إعصاري":"Cyclone separator",
"ضاغط طرد مركزي":"Centrifugal compressor",
"ضاغط لولبي":"Screw compressor",
"منفاخ روتس":"Roots blower",
"مضخة غاطسة":"Submersible pump",
"خلاط ميكانيكي":"Mechanical mixer",
"ريشة خلاط":"Mixer blade",
"لوح مكبس ترشيح":"Filter press plate",
"غربال اهتزازي":"Vibrating screen",
"قفل هوائي دوار":"Rotary airlock",
"منظف حزام ناقل":"Conveyor belt cleaner",
"ميزان ناقل":"Conveyor scale",
"عجلة صناعية":"Industrial caster",
"بكرة بولي يوريثان":"Polyurethane roller",
"شداد هيدروليكي":"Hydraulic tensioner",
"محدد سرعة ميكانيكي":"Mechanical speed limiter",
"مفتاح حبل طوارئ":"Emergency pull cord switch",
"مسدس شحم":"Grease gun",
"مضخة شحم آلية":"Automatic grease pump",
"حساس حرارة محمل":"Bearing temperature sensor",
"ساعة قياس":"Dial indicator",
"قدمة ورنية":"Vernier caliper",
"ميكرومتر":"Micrometer",
"لوح قياس سطحي":"Surface plate",
"ملزمة آلة":"Machine vise",
"مشبك قدم":"Foot clamp",
"صامولة مجرى T":"T-slot nut",
"دبوس تحديد":"Locating pin",
"دعامة قابلة للضبط":"Adjustable support",
"طاولة لحام":"Welding table",
"منظم غاز":"Gas regulator",
"بكرة خرطوم":"Hose reel",
"موازن أداة":"Tool balancer",
"ذراع دعم مفصلية":"Articulated support arm",
"رجل دعم قابلة للطي":"Folding support leg",
"مفصلة احتكاكية":"Friction hinge",
"غالق باب":"Door closer",
"سكة باب منزلق":"Sliding door rail",
"آلية رفع نافذة":"Window lift mechanism",
"آلية ضبط مقعد":"Seat adjustment mechanism",
"قفل مغناطيسي":"Magnetic lock",
"مقبض مشبك ركبة":"Toggle clamp handle",
"مفتاح أنابيب":"Pipe wrench",
"مضاعف عزم":"Torque multiplier",
"سخان محمل حثي":"Induction bearing heater",
"أداة محاذاة عمود":"Shaft alignment tool",
"أداة محاذاة بكرات":"Pulley alignment tool",
"أساس آلة":"Machine foundation",
"مرساة كيميائية":"Chemical anchor",
"مسمار تسوية":"Leveling bolt",
"منزلق تمدد حراري":"Thermal expansion slide",
"دعم نابضي لأنبوب":"Pipe spring support",
"مهايئ هيدروليكي":"Hydraulic adapter",
"وصلة هواء سريعة":"Quick air coupler",
"قارنة كاملوك":"Camlock coupling",
"صمام ثلاثي الاتجاه":"Three-way valve",
"صمام تناسبي":"Proportional valve",
"أسطوانة هوائية موجهة":"Guided pneumatic cylinder",
"أسطوانة هوائية بلا قضيب":"Rodless pneumatic cylinder",
"مرشح تفريغ":"Vacuum filter",
"محمل عمود انزلاقي":"Plain shaft bearing",
"محمل وسادات دفع":"Thrust pad bearing",
"غلاف تبريد محمل":"Bearing cooling jacket",
"مفتاح قفل عمود":"Shaft lock key",
"جلبة سحب":"Withdrawal sleeve",
"شفة ملولبة":"Threaded flange",
"مخفض قطر أنبوب":"Pipe reducer",
"علاقة أنابيب":"Pipe hanger",
"دعامة زلزالية أنبوب":"Pipe seismic brace",
"درع عزل أنبوب":"Pipe insulation shield",
"مجمع أنابيب":"Pipe manifold",
"رأس توزيع أنابيب":"Pipe distribution header",
"كاشط مجاري آلة":"Machine way wiper",
"حامل أداة سريع التبديل":"Quick-change tool holder",
"صامولة مسمار كروي":"Ball screw nut",
"قاعدة روبوت متنقلة":"Mobile robot base",
"سلسلة طاقة روبوت":"Robot energy chain",
"حامي مروحة مسيرة":"Drone propeller guard",
"دافع نفاث مائي":"Water jet thruster",
"وصلة جر ثلاثية":"Three-point hitch",
"مرش ري دوار":"Rotary irrigation sprinkler",
"مقياس سرعة ميكانيكي":"Mechanical tachometer",
"ساحب هيدروليكي":"Hydraulic puller",
"سن مكبس ثني":"Press brake punch",
"قالب ثني أنابيب":"Pipe bending die",
"شفاط أبخرة لحام":"Welding fume extractor",
"مسدس نفخ هواء":"Air blow gun",
"عوامة ميكانيكية":"Mechanical float",
"مقياس أنبوب بوردون":"Bourdon tube gauge",
"مقياس ارتفاع":"Height gauge",
"كتلة قياس معيارية":"Gauge block",
"رافعة إسناد":"Support jack",
"مشبك ركبة هوائي":"Pneumatic toggle clamp",
"فاصل محمل":"Bearing separator",
"حامل محاذاة ليزر":"Laser alignment mount",
"وصلة تمدد أنبوب":"Pipe expansion joint",
"وصلة دوارة هيدروليكية":"Hydraulic rotary union",
"صمام منطق هوائي":"Pneumatic logic valve",
"محمل هوائي رقائقي":"Air foil bearing",
"جهاز قفل بلا مفتاح":"Keyless locking device",
"مهايئ شفة":"Flange adapter",
"سرج أنبوب":"Pipe saddle",
"غطاء مجرى آلة":"Machine way cover",
"قرص مبدل أدوات":"Tool changer carousel",
"محرك طاولة دوارة":"Rotary table motor",
"وحدة قدرة هيدروليكية":"Hydraulic power unit",
"وحدة قدرة هوائية":"Pneumatic power unit",
"فاصل طرد مركزي":"Centrifugal separator",
"مصرف خزان هواء":"Air tank drain",
"جسم وعاء ضغط":"Pressure vessel body",
"صمام أمان زنبركي":"Spring safety valve",
"قاعدة مضخة":"Pump base",
"حلقة تآكل مضخة":"Pump wear ring",
"مبرد لاحق للضاغط":"Compressor aftercooler",
"مجداف خلط":"Mixing paddle",
"شبكة غربال":"Screen mesh",
"بوابة منزلقة للصومعة":"Silo slide gate",
"سرير امتصاص صدمات ناقل":"Conveyor impact bed",
"حامل بكرات وسيطة":"Idler roller bracket",
"شداد سلسلة آلي":"Automatic chain tensioner",
"منظم زيادة سرعة":"Overspeed governor",
"حبل إيقاف طوارئ":"Emergency stop cord",
"صمام أخذ عينة زيت":"Oil sampling valve",
"مفتاح مستوى ميكانيكي":"Mechanical level switch",
"مقياس فرق ضغط":"Differential pressure gauge",
"ميزان زنبركي":"Spring scale",
"ميكرومتر ارتفاع":"Height micrometer",
"ملزمة دوارة":"Swivel vise",
"دبوس ماسي":"Diamond pin",
"برج تثبيت":"Tombstone fixture",
"مدور لحام":"Welding rotator",
"مانع رجوع اللهب":"Flashback arrestor",
"بكرة موازنة أدوات":"Tool balancer reel",
"مفصلة عزم":"Torque hinge",
"بكرة باب منزلق":"Sliding door roller",
"سكة مقعد":"Seat rail",
"قفل ربع دورة":"Quarter-turn lock",
"مفتاح سلسلة":"Chain wrench",
"سخان محمل":"Bearing heater",
"نابض عزل اهتزاز":"Vibration isolation spring",
"مرساة تمددية":"Expansion anchor",
"كوع هواء":"Air elbow",
"قارنة فصل جاف":"Dry break coupling",
"صمام رباعي الاتجاه":"Four-way valve",
"أسطوانة موجهة":"Guided cylinder",
"خزان تفريغ":"Vacuum tank",
"جلبة محول":"Adapter bushing",
"شفة منزلقة":"Slip-on flange",
"نقطة تصريف أنبوب":"Pipe drain point",
"سن غراب متحرك":"Tailstock center",
"مسطرة قياس خطية":"Linear measuring scale",
"شفة أداة روبوت":"Robot tool flange",
"وصلة توجيه بحرية":"Marine steering joint",
"قرص فتح تربة":"Soil opener disc",
"ريشة اتجاه الرياح":"Wind vane",
"مقياس قوة ميكانيكي":"Mechanical dynamometer",
"هيكل مكبس عمودي":"Vertical press frame",
"قالب سحب أسلاك":"Wire drawing die",
"بكرة مدور لحام":"Welding rotator roller",
"قاعدة تثبيت بالتفريغ":"Vacuum fixture base",
"حساس كسر أداة":"Tool breakage sensor",
"مروحة صناعية":"Industrial fan",
"مضخة لولبية":"Screw pump",
"خلاط ساكن":"Static mixer",
"عجلة دلاء":"Bucket wheel",
"قادوس ناقل":"Conveyor hopper",
"بكرة مطاطية":"Rubber roller",
"بكرة وسيطة زنبركية":"Spring-loaded idler pulley",
"مفتاح ضغط ميكانيكي":"Mechanical pressure switch",
"ميزان حرارة ميكانيكي":"Mechanical temperature gauge",
"مقياس خطوة قلاوظ":"Thread pitch gauge",
"ملزمة معيارية":"Modular vise",
"كتلة V تثبيت":"V-block",
"قابض متوازي روبوت":"Parallel robot gripper",
"زلاجة هبوط مسيرة":"Drone landing skid",
"سن عزاقة":"Tiller tine",
"كؤوس مقياس الرياح":"Anemometer cups",
"مأخذ قدرة ميكانيكي":"Mechanical power take-off",
"مضخة يدوية هيدروليكية":"Hydraulic hand pump",
"مضخة فصوص دوارة":"Rotary lobe pump",
"عمود خلاط ميكانيكي":"Mechanical mixer shaft",
"بيت كيس ترشيح":"Bag filter housing",
"غربال دوار":"Rotary screen",
"حاجز جانبي للناقل":"Conveyor skirt board",
"بكرة ضغط":"Pinch roller",
"قابض كهرومغناطيسي":"Electromagnetic clutch",
"قفل باب ميكانيكي":"Mechanical door lock",
"صمام قياس تشحيم":"Grease metering valve",
"مقياس مستوى عوامة":"Float level gauge",
"مقياس ارتفاع ورني":"Vernier height gauge",
"ملزمة قابلة للضبط":"Adjustable vise",
"محدد موضع قطعة":"Workpiece positioner",
"عربة أسطوانة غاز":"Gas cylinder cart",
"سكة أدوات علوية":"Overhead tool rail",
"مفصلة بيانو":"Piano hinge",
"محرك رافع نافذة":"Window lift motor",
"قفل ضغط":"Compression lock",
"لقمة صدمات":"Impact bit",
"صفيحة تصحيح قدم":"Foot correction plate",
"مرتكز تثبيت أنبوب":"Pipe anchor",
"كوع هيدروليكي":"Hydraulic elbow",
"صمام سيرفو هيدروليكي":"Hydraulic servo valve",
"أسطوانة هوائية صغيرة":"Mini pneumatic cylinder",
"منظم تفريغ":"Vacuum regulator",
"مفصل دوار هيدروليكي":"Hydraulic swivel joint",
"جلبة عبور جدار":"Wall penetration sleeve",
"امتداد قاعدة آلة":"Machine base extension",
"حزمة كابلات روبوت":"Robot cable bundle",
"مفصلة ذراع مسيرة":"Drone arm hinge",
"غطاء مأخذ قدرة":"PTO cover",
"محور توربين رياح":"Wind turbine hub",
"مقياس عزم":"Torque gauge",
"ساحب ترس":"Gear puller",
"قالب كبس":"Press die",
"موسع أنابيب":"Tube expander",
"شعلة لحام روبوتية":"Robotic welding torch",
"محدد عمق ميكانيكي":"Mechanical depth stop",
"مروحة طرد مركزي":"Centrifugal fan",
"مضخة تجويف متقدم":"Progressive cavity pump",
"عمود خلاط":"Mixer shaft",
"خرطوشة ترشيح":"Filter cartridge",
"صمام قفل هوائي دوار":"Rotary airlock valve",
"محراث تحويل ناقل":"Conveyor diverter plow",
"أسطوانة تغذية":"Feed roll",
"ثقل منظم طرد مركزي":"Centrifugal governor weight",
"حامل ستارة ضوئية":"Light curtain mount",
"مشحم آلي":"Automatic lubricator",
"عمود بيان مستوى":"Level indicator column",
"مقياس فنتوري":"Venturi meter",
"مقياس خلوص":"Feeler gauge",
"كتلة درجات":"Step block",
"قاعدة عدة تثبيت":"Fixture kit base",
"بكرة خرطوم غاز":"Gas hose reel",
"ساحب كابل أداة":"Tool cable puller",
"مفصلة قابلة للفك":"Detachable hinge",
"ترس آلية رفع نافذة":"Window regulator gear",
"مزلاج إغلاق تلقائي":"Self-closing latch",
"ذراع فك براغي":"Screw extractor arm",
"أداة تركيب محمل":"Bearing installation tool",
"دعم متغير الحمل لأنبوب":"Variable load pipe support",
"وصلة T هواء":"T air fitting",
"أسطوانة مدمجة":"Compact cylinder",
"قاطع تفريغ":"Vacuum breaker",
"محمل غشاء مائع":"Fluid film bearing",
"حامل بكرات أنبوب":"Pipe roller support",
"مبدل أدوات آلة":"Machine tool changer",
"محور خطي روبوتي":"Robotic linear axis",
"حامل مثبت كاميرا":"Camera mount bracket",
"قضيب جر جرار":"Tractor drawbar",
"صمام ري":"Irrigation valve",
"مكبس ضاغط":"Compactor ram",
"شفرة قص معادن":"Metal shear blade",
"ظرف منصة لحام":"Welding platform chuck",
"ذراع مشبك تثبيت":"Clamp arm",
"حامل مصباح آلة":"Machine lamp bracket",
"مخمّد دوراني":"Rotary damper",
"وصلة قيادة مضخة هيدروليكية":"Hydraulic pump drive coupling",
"وحدة تجهيز هواء":"Air preparation unit",
"علاقة زنبركية لأنبوب":"Pipe spring hanger",
"حذاء دعم أنبوب":"Pipe support shoe",
"حامل علبة تروس":"Gearbox mount",
"حامل تثبيت المحرك":"Engine mounting bracket",
"مضخة زيت علبة تروس":"Gearbox oil pump",
"إصبع قابض روبوت":"Robot gripper finger",
"وحدة عجلة روبوت":"Robot wheel module",
"مروحة سفينة":"Ship propeller",
"قابض مأخذ قدرة جرار":"Tractor PTO clutch",
"حاضنة توربين رياح":"Wind turbine nacelle",
"مكبس هيدروليكي":"Hydraulic ram",
"أسطوانة بثق":"Extrusion cylinder",
"مشبك طاولة لحام":"Welding table clamp",
"موازن أداة هوائي":"Pneumatic tool balancer",
"سكة نافذة منزلقة":"Sliding window rail",
"آلية إمالة مقعد":"Seat tilt mechanism",
"مزلاج تجاوز المركز":"Over-center latch",
"امتداد سقاطة":"Ratchet extension",
"ثقل موازنة دوار":"Rotating balance weight",
"مخمّد أنبوب":"Pipe damper",
"وصلة جدار هيدروليكية":"Hydraulic bulkhead fitting",
"مشغل دوار هوائي":"Pneumatic rotary actuator",
"أسطوانة هوائية مخمدة":"Cushioned pneumatic cylinder",
"حوض زيت محمل":"Bearing oil sump",
"جهاز قفل عمود":"Shaft locking device",
"شفة وصلة حرة":"Companion flange",
"محور ارتكاز أنبوب":"Pipe pivot support",
"كاسر رايش":"Chip breaker",
"نظام دفع ميكانوم روبوت":"Robot mecanum drive system",
"مروحة مسيرة قابلة للطي":"Folding drone propeller",
"أسطوانة زراعية":"Agricultural roller",
"مؤشر حمل ميكانيكي":"Mechanical load indicator",
"نقطة اختبار هيدروليكية":"Hydraulic test point",
"علبة تروس رافعة لولبية":"Screw jack gearbox",
"حامل كابل لحام":"Welding cable holder",
"مانع تسرب عمود بحري":"Marine shaft seal",
"نظام قيادة موزع بذور":"Seed metering drive system",
"صمام يدوي هيدروليكي":"Hydraulic hand valve",
"كاتم هواء":"Air silencer",
"غطاء نهاية محمل":"Bearing end cap",
"صفيحة فتحة معايرة":"Calibrated orifice plate",
"مرشد أنبوب":"Pipe guide",
"منفاخ حماية مجرى آلة":"Machine way protective bellows",
"حامل أداة CNC":"CNC tool holder",
"منصة روبوت متنقلة":"Mobile robot platform",
"ساق هبوط مسيرة":"Drone landing leg",
"قرص محراث مسنن":"Toothed plow disc",
"حزمة قدرة هيدروليكية":"Hydraulic power pack",
"قالب مكبس ثني":"Press brake die",
"حامل شعلة لحام":"Welding torch holder",
"خزان هواء مضغوط":"Compressed air tank",
"صمام عوامة ميكانيكي":"Mechanical float valve",
"مقياس تدفق بفتحة":"Orifice flow meter",
"كتلة توازٍ":"Parallel block",
"منفاخ تمدد أنبوب":"Pipe expansion bellows",
"وصلة دوارة":"Swivel joint",
"حامل محرك مسيرة":"Drone motor mount",
"محمل ضبط ريش توربين":"Turbine blade pitch bearing",
"ميزان زنبركي ميكانيكي":"Mechanical spring scale",
"حامل أسطوانة هيدروليكية":"Hydraulic cylinder mount",
"لوحة تثبيت آلة":"Machine mounting plate",
"ناقل توافقي لمفصل روبوت":"Harmonic drive for robot joint",
"محمل دفع بحري":"Marine thrust bearing",
"عمود قدرة زراعي":"Agricultural PTO shaft",
"⏸ إيقاف الحركة":"⏸ Stop motion",
"▶ تشغيل الحركة":"▶ Run motion",
"⏸ إيقاف الحركة التلقائية":"⏸ Stop automatic motion",
"▶ تشغيل الحركة التلقائية":"▶ Run automatic motion",
"🔄 تلقائي (اضغط لليدوي)":"🔄 Auto (tap for manual)",
"✋ يدوي (اضغط للتلقائي)":"✋ Manual (tap for auto)",
"بطارية":"Battery"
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
  style.textContent = "header{gap:5px}header h1{min-width:0;overflow:hidden;text-overflow:ellipsis}header input[type=range]{width:52px}#zx-lang{padding:6px 7px}";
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
</html>
'''

# ==============================================================================
# 2. MechSimulatorActivity.kt
# ==============================================================================
MECH_STYLE_CSS = '''
:root{--bg:#0f172a;--panel:#1e293b;--line:#334155;--text:#e2e8f0;--accent:#38bdf8}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent;-webkit-user-select:none;user-select:none}
html,body{margin:0;height:100%}
body{background:var(--bg);color:var(--text);font-family:system-ui,sans-serif;overflow:hidden;display:flex;flex-direction:column}
header{padding:8px;background:var(--panel);border-bottom:1px solid var(--line);display:flex;gap:8px;align-items:center;flex-shrink:0}
header h1{flex:1;margin:0;font-size:15px;white-space:nowrap}
header label{font-size:12px;display:flex;align-items:center;gap:4px;direction:ltr}
header input[type=range]{width:80px}
button{background:#334155;color:#fff;border:1px solid #475569;border-radius:8px;padding:6px 12px;font-size:13px;cursor:pointer;white-space:nowrap;flex-shrink:0}
button:disabled{opacity:.5}
button.primary{background:#0284c7;border-color:#0ea5e9}
button.danger{background:#7f1d1d;border-color:#991b1b}

/* التنسيق الجديد لحاوية الأدوات */
.toolbar-container {
    display: flex;
    flex-direction: column;
    flex-shrink: 0;
    max-height: 32vh; /* تأخذ كحد أقصى 32% من الشاشة */
    overflow-y: auto; /* التمرير العمودي إذا زادت الأدوات */
    border-bottom: 2px solid var(--line);
    background: var(--panel);
}
.toolbar {
    padding: 8px;
    display: flex;
    flex-wrap: wrap; /* تلتف الأزرار بشكل منظم */
    gap: 6px;
    border-bottom: 1px solid var(--line);
}
.toolbar:nth-child(even) { background: #172337; }
.toolbar:nth-child(odd) { background: #1b2638; }

#stage{flex:1;position:relative;background:#0b1220;min-height:200px} /* مساحة محمية للرسم */
canvas{position:absolute;inset:0;width:100%;height:100%;touch-action:none}
#out{display:none;position:absolute;left:8px;right:8px;bottom:8px;max-height:45%;overflow:auto;background:rgba(15,23,42,.94);border:1px solid var(--line);border-radius:10px;padding:10px;font-size:13px;line-height:1.6;white-space:pre-wrap;-webkit-user-select:text;user-select:text;z-index:10;}
#props{display:none;position:absolute;left:8px;right:8px;bottom:8px;background:rgba(15,23,42,.96);border:1px solid var(--accent);border-radius:10px;padding:8px 10px;z-index:10;}
#props .ph{display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;font-size:14px}
#pFields{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center}
#pFields label{font-size:12px;display:flex;align-items:center;gap:6px}
#pFields input[type=number]{width:72px;padding:5px;border-radius:6px;border:1px solid #475569;background:#0b1220;color:#fff;-webkit-user-select:text;user-select:text}
#pFields input[type=checkbox]{width:18px;height:18px}

#tools2 select{background:#334155;color:#fff;border:1px solid #475569;border-radius:8px;padding:6px;font-size:13px}

#ai{display:flex;gap:6px;padding:8px;background:var(--panel);border-top:1px solid var(--line);flex-shrink:0;}
#ai input{flex:1;min-width:0;padding:8px;border-radius:8px;border:1px solid #475569;background:#0b1220;color:#fff;-webkit-user-select:text;user-select:text}
#btnMic.listening{background:#ef4444;border-color:#dc2626;animation:micPulse .9s ease-in-out infinite}
@keyframes micPulse{0%,100%{transform:scale(1)}50%{transform:scale(1.15)}}
'''

ROBOT_PARTS_JS = r'''
var TYPES = ["motor", "gear", "pulley", "spring", "ball", "pendulum", "wheel", "rod", "rack", "belt",
             "pump", "piston", "valve", "reservoir", "cam", "crank",
             "actuator", "slider", "worm", "bevel", "flywheel", "anchor", "beam", "weight", "chain",
             "limit_switch", "dc_motor",
             "gripper", "robot_arm", "conveyor", "lead_screw", "differential", "shock_absorber", "steering",
             "universal_joint", "clutch", "ratchet", "geneva", "escapement", "pawl", "flyball_governor",
             "propeller", "turbine", "windmill", "encoder", "pressure_gauge", "dynamometer", "bearing", "bearing_block", "shaft", "coupling", "brake", "disc_brake", "gearbox", "planetary_gear", "chain_sprocket", "idler", "tensioner", "belt_tensioner", "hydraulic_cylinder", "hydraulic_motor", "filter", "oil_cooler", "heat_exchanger", "fan", "radiator", "compressor", "air_tank", "regulator", "lubricator", "flow_meter", "thermometer", "spring_damper", "torsion_spring", "counterweight", "hinge", "linear_rail", "linear_bearing", "shaft_support", "mechanical_seal", "gasket", "filter_screen", "exhaust", "intake", "combustion_chamber", "cam_follower", "eccentric", "vibration_motor", "load_cell", "clamp", "vise", "drill", "saw", "lathe", "gear_sensor", "servo_motor", "stepper_motor", "generator", "alternator", "starter_motor", "solenoid", "electromagnet", "linear_actuator", "ball_screw", "telescopic_rail", "guide_rail", "linear_encoder", "proximity_sensor", "photo_sensor", "temperature_sensor", "flow_control", "check_valve", "relief_valve", "directional_valve", "hydraulic_filter", "hydraulic_accumulator", "hydraulic_manifold", "pneumatic_cylinder", "pneumatic_valve", "vacuum_pump", "silencer", "nozzle", "spray_nozzle", "sprocket", "gear_rack", "helical_gear", "internal_gear", "friction_wheel", "brake_caliper", "disc_coupling", "flexible_coupling", "flywheel_clutch", "oil_pump", "water_pump", "lubrication_unit", "filter_dryer", "pneumatic_regulator", "pressure_switch", "flow_switch", "thermostat", "cooling_coil", "condenser", "evaporator", "combustion_engine", "crankshaft", "camshaft", "connecting_rod", "cylinder_head", "piston_ring", "fuel_injector", "air_filter", "muffler", "exhaust_manifold", "differential_lock", "cv_joint", "torsion_bar", "leaf_spring", "coilover", "rubber_mount", "vibration_isolator", "load_hook", "chain_block", "winch", "hoist", "scissor_lift", "hydraulic_jack", "clamp_cylinder", "robot_wrist", "linear_gripper", "rotary_table", "indexing_table", "turntable_bearing", "workpiece", "tool_holder", "milling_cutter", "grinding_wheel", "drill_chuck", "gear_hob", "welding_torch", "cnc_spindle", "coolant_tank", "chip_conveyor", "machine_guard", "safety_interlock", "emergency_stop", "control_panel", "robot_base", "robot_joint", "robot_wheel", "lidar", "ultrasonic", "robot_camera", "imu", "robot_battery", "robot_controller", "motor_driver", "robot_servo", "robot_leg", "robot_track", "arm_link", "drone_rotor", "line_sensor", "frame", "base_plate", "mounting_bracket", "angle_bracket", "flange", "spacer", "washer", "bolt", "nut", "stud", "threaded_rod", "keyway", "shaft_key", "circlip", "retaining_ring", "bushing", "sleeve_bearing", "thrust_bearing", "pillow_block", "shaft_collar", "splined_shaft", "flexible_shaft", "chain_guide", "belt_guide", "belt_guard", "gear_guard", "shaft_guard", "mechanical_stop", "buffer_stop", "torsion_hinge", "gas_spring", "extension_spring", "compression_spring", "disc_spring", "wave_spring", "rubber_bumper", "vibration_mount", "leveling_foot", "caster_wheel", "track_roller", "idler_roller", "guide_roller", "linear_stop", "drawer_slide", "telescopic_shaft", "universal_bellows", "bellows", "pipe_elbow", "pipe_tee", "pipe_union", "hose", "quick_coupler", "pipe_clamp", "sight_glass", "oil_sump", "grease_nipple", "lubrication_line", "mechanical_counter", "torque_limiter", "overrunning_clutch", "centrifugal_clutch", "brake_drum", "brake_shoe", "brake_band", "flyweight", "balance_weight", "vibration_damper", "torsional_damper", "pendulum_governor", "ratchet_wheel", "index_pin", "detent", "toggle_clamp", "quick_release_pin", "linear_actuator_mount", "hydraulic_hose", "pneumatic_hose", "hydraulic_reservoir", "pneumatic_filter", "pneumatic_lubricator", "air_dryer", "vacuum_ejector", "hydraulic_orbit_motor", "flow_divider", "pressure_reducing_valve", "sequence_valve", "shuttle_valve", "needle_valve", "butterfly_valve", "ball_valve", "gate_valve", "pneumatic_gripper", "rotary_actuator", "linear_slide", "cross_slide", "machine_table", "machine_column", "machine_bed", "tailstock", "chuck", "collet", "vise_jaw", "angle_plate", "fixture_plate", "drill_press", "bandsaw", "grinder", "milling_table", "cnc_axis", "linear_motor", "rotary_encoder", "limit_bumper", "safety_cover", "guard_door", "interlock_switch", "mechanical_fuse", "shear_pin", "lifting_eye", "shackle", "pulley_block", "cable_drum", "wire_rope", "cable_tensioner", "screw_jack", "worm_jack", "chain_tensioner", "track_link", "track_sprocket", "rubber_track", "wheel_hub", "axle", "stub_axle", "kingpin", "tie_rod", "steering_rack", "steering_pinion", "suspension_arm", "control_arm", "ball_joint", "rod_end_bearing", "rubber_bush", "stabilizer_bar", "suspension_spring", "damper_mount", "engine_mount", "gear_selector", "shift_fork", "synchromesh", "planet_carrier", "sun_gear", "ring_gear", "planet_gear", "bevel_pinion", "crown_gear", "hypoid_gear", "spur_gear", "double_helical_gear", "gear_train", "gear_pinion", "friction_disc", "clutch_plate", "pressure_plate", "release_bearing", "one_way_bearing", "needle_bearing", "roller_bearing", "spherical_bearing", "bearing_seal", "shaft_encoder", "torque_sensor", "force_sensor", "vibration_sensor", "rpm_sensor", "pressure_transducer", "flow_sensor", "oil_level_sensor", "temperature_probe", "mechanical_thermostat", "centrifugal_pump", "gear_pump", "piston_pump", "diaphragm_pump", "peristaltic_pump", "hydraulic_filter_housing", "oil_separator", "air_oil_separator", "cooling_fan_shroud", "impeller", "volute_casing", "diffuser", "water_turbine_runner", "steam_turbine_stage", "gas_turbine_compressor", "exhaust_pipe", "intake_manifold", "throttle_body", "flywheel_ring_gear", "timing_belt", "timing_chain", "valve_spring", "rocker_arm", "pushrod", "tappet", "engine_block", "oil_filter", "fuel_pump", "water_jacket", "radiator_fan", "thermostatic_valve", "heat_sink", "hex_bolt", "socket_head_bolt", "countersunk_screw", "set_screw", "shoulder_bolt", "eye_bolt", "wing_nut", "lock_nut", "castle_nut", "rivet", "blind_rivet", "dowel_pin", "taper_pin", "roll_pin", "clevis_pin", "shim_plate", "wear_plate", "gusset_plate", "stiffener", "support_column", "i_beam", "t_slot_extrusion", "profile_connector", "corner_connector", "anti_vibration_mount", "shock_mount", "angular_contact_bearing", "tapered_roller_bearing", "crossed_roller_bearing", "linear_guide_carriage", "linear_guide_block", "bearing_housing", "split_bearing_housing", "bearing_locknut", "oil_seal", "labyrinth_seal", "o_ring", "quad_ring", "packing_gland", "flange_gasket", "hollow_shaft", "stepped_shaft", "eccentric_shaft", "splined_hub", "taper_lock_bush", "shaft_adapter", "jaw_coupling", "grid_coupling", "oldham_coupling", "bellows_coupling", "disc_pack_coupling", "chain_coupling", "gear_coupling", "fluid_coupling", "drive_shaft", "propeller_shaft", "half_shaft", "brake_disc", "brake_master_cylinder", "brake_pedal", "parking_brake", "clutch_fork", "gearbox_housing", "transfer_case", "reduction_gearbox", "speed_increaser", "cycloidal_reducer", "harmonic_drive", "idler_gear", "gear_segment", "gear_housing", "roller_chain", "leaf_chain", "silent_chain", "chain_master_link", "v_belt", "timing_pulley", "rope_pulley", "snatch_block", "cable_sheave", "belt_scraper", "conveyor_roller", "conveyor_drive_drum", "conveyor_tail_drum", "screw_conveyor", "bucket_elevator", "vibratory_feeder", "rotary_feeder", "ball_transfer_unit", "rotary_indexer", "barrel_cam", "face_cam", "valve_seat", "valve_guide", "engine_crankcase", "oil_pickup_tube", "piston_pin", "connecting_rod_bearing", "harmonic_balancer", "turbocharger_turbine", "turbocharger_compressor", "wastegate", "intercooler", "exhaust_flex_pipe", "radiator_core", "expansion_tank", "hydraulic_piston_accumulator", "bladder_accumulator", "hydraulic_circuit_block", "hydraulic_quick_disconnect", "counterbalance_valve", "load_holding_valve", "telescopic_hydraulic_cylinder", "double_rod_cylinder", "rodless_cylinder", "air_motor", "vane_air_motor", "vacuum_generator", "vacuum_cup_mount", "air_bearing", "hydrostatic_bearing", "magnetic_bearing", "tilting_pad_bearing", "bearing_oil_ring", "shaft_grounding_ring", "keyless_locking_assembly", "shrink_disc", "hydraulic_mounting_nut", "blind_flange", "weld_neck_flange", "orifice_flange", "spectacle_blind", "grooved_coupling", "pipe_dismantling_joint", "pipe_repair_clamp", "expansion_loop", "spring_hanger", "constant_load_hanger", "water_hammer_arrestor", "pipe_rack", "machine_door", "telescopic_guard", "chip_tray", "coolant_nozzle", "machine_leveling_wedge", "foundation_bolt", "lathe_chuck_jaw", "three_jaw_chuck", "four_jaw_chuck", "tool_post", "tailstock_quill", "milling_spindle", "tool_changer_arm", "tool_magazine", "dovetail_slide", "cable_carrier", "slip_ring", "mechanical_limit_stop", "overtravel_stop", "safety_edge", "overspeed_trip", "mechanical_timer", "roller_limit_switch", "lifting_spreader", "chain_sling", "turnbuckle", "hand_winch", "electric_hoist", "lever_hoist", "scissor_platform", "hydraulic_lift_table", "forklift_fork", "robot_elbow_joint", "robot_shoulder_joint", "robot_wrist_joint", "robot_tool_changer", "robot_vacuum_gripper", "robot_omni_wheel", "robot_mecanum_wheel", "drone_landing_gear", "drone_foldable_arm", "marine_rudder", "anchor_windlass", "pto_shaft", "plow_share", "seed_drill_meter", "solar_tracker_drive", "wind_turbine_blade", "electromagnetic_brake", "eddy_current_brake", "mechanical_odometer", "torque_wrench", "bearing_puller", "arbor_press", "hydraulic_press_frame", "die_set", "extruder_screw", "rolling_mill_roll", "wire_straightener", "welding_positioner", "welding_fixture", "modular_fixture_block", "machine_probe", "tool_length_probe", "face_mill", "end_mill", "thread_mill", "grinding_dresser", "bandsaw_wheel", "dust_extraction_hood", "cyclone_separator", "centrifugal_compressor", "screw_compressor", "roots_blower", "submersible_pump", "mechanical_agitator", "agitator_impeller", "filter_press_plate", "vibrating_screen", "rotary_airlock", "conveyor_belt_cleaner", "conveyor_scale", "industrial_wheel", "polyurethane_roller", "hydraulic_tensioner", "pneumatic_clutch", "mechanical_speed_limiter", "safety_rope_pull_switch", "grease_gun", "automatic_grease_pump", "bearing_temperature_sensor", "dial_indicator", "vernier_caliper", "micrometer", "surface_plate", "machine_vise", "toe_clamp", "t_slot_nut", "locating_pin", "adjustable_support", "welding_table", "gas_regulator", "hose_reel", "tool_balancer", "articulated_support_arm", "folding_support_leg", "friction_hinge", "door_closer", "sliding_door_track", "window_regulator", "seat_adjuster", "magnetic_catch", "toggle_clamp_handle", "pipe_wrench", "torque_multiplier", "induction_bearing_heater", "shaft_alignment_tool", "pulley_alignment_tool", "machine_foundation", "chemical_anchor", "leveling_screw", "thermal_expansion_slide", "pipe_spring_support", "hydraulic_adapter", "pneumatic_push_in_fitting", "camlock_coupling", "three_way_valve", "proportional_valve", "pneumatic_guided_cylinder", "pneumatic_rodless_cylinder", "vacuum_filter", "journal_bearing", "thrust_pad_bearing", "bearing_cooling_jacket", "shaft_locking_key", "withdrawal_sleeve", "threaded_flange", "pipe_reducer", "pipe_hanger", "pipe_seismic_brace", "pipe_insulation_shield", "pipe_manifold", "pipe_header", "machine_scraper", "quick_change_toolpost", "ballscrew_nut", "robot_mobile_base", "robot_energy_chain", "drone_propeller_guard", "waterjet_impeller", "tractor_three_point_hitch", "irrigation_sprinkler", "mechanical_tachometer", "hydraulic_pullers", "press_brake_punch", "tube_bender_die", "weld_fume_extractor", "air_blow_gun", "mechanical_float", "bourdon_tube_gauge", "height_gauge", "gauge_block", "support_jack", "pneumatic_toggle_clamp", "bearing_separator", "laser_alignment_bracket", "pipe_expansion_joint", "hydraulic_rotary_union", "pneumatic_logic_valve", "foil_air_bearing", "keyless_locking_device", "flange_adapter", "pipe_saddle", "machine_way_cover", "tool_changer_carousel", "rotary_table_drive", "hydraulic_power_unit", "pneumatic_power_unit", "centrifugal_separator", "air_receiver_drain", "pressure_vessel_shell", "spring_safety_valve", "pump_baseplate", "pump_wear_ring", "compressor_aftercooler", "mixing_paddle", "screen_mesh", "silo_slide_gate", "conveyor_impact_bed", "idler_stand", "automatic_chain_tensioner", "overspeed_governor", "emergency_pull_cord", "oil_sampling_valve", "mechanical_level_switch", "differential_pressure_gauge", "spring_scale", "height_micrometer", "rotary_vise", "diamond_pin", "fixture_tower", "welding_rotator", "flashback_arrestor", "balancer_reel", "torque_hinge", "sliding_door_roller", "seat_rail", "quarter_turn_latch", "chain_wrench", "bearing_heater", "vibration_isolator_spring", "expansion_anchor", "pneumatic_elbow_fitting", "dry_break_coupling", "four_way_valve", "guided_cylinder", "vacuum_reservoir", "adapter_sleeve", "slip_on_flange", "pipe_drain_point", "tailstock_center", "linear_scale", "robot_tool_flange", "marine_steering_linkage", "agricultural_coulter", "wind_vane", "mechanical_force_gauge", "arbor_press_frame", "wire_drawing_die", "welding_rotator_roller", "vacuum_workholding", "tool_break_sensor", "industrial_fan", "screw_pump", "static_mixer", "bucket_wheel", "conveyor_hopper", "rubber_roller", "spring_loaded_idler", "mechanical_pressure_switch", "mechanical_thermometer", "thread_pitch_gauge", "modular_vise", "workholding_v_block", "robot_parallel_gripper", "drone_landing_skid", "agricultural_tine", "anemometer_cup", "mechanical_power_takeoff", "hydraulic_hand_pump", "rotary_lobe_pump", "mechanical_agitator_shaft", "filter_bag_housing", "rotary_screen", "conveyor_skirt", "nip_roller", "electromagnetic_clutch", "mechanical_door_interlock", "lubrication_metering_valve", "float_level_gauge", "vernier_height_gauge", "adjustable_vise", "fixture_locator", "gas_cylinder_cart", "overhead_tool_rail", "piano_hinge", "window_lifter_motor", "compression_latch", "impact_socket", "soft_foot_shim", "pipe_anchor_support", "hydraulic_elbow", "servo_hydraulic_valve", "pneumatic_mini_cylinder", "vacuum_regulator", "hydraulic_swivel", "pipe_wall_sleeve", "machine_bed_extension", "robot_cable_harness", "drone_arm_hinge", "pto_guard", "wind_turbine_hub", "torque_meter", "gear_puller", "stamping_die", "tube_expander", "robot_welding_torch", "mechanical_depth_stop", "centrifugal_fan", "progressive_cavity_pump", "agitator_shaft", "filter_cartridge", "rotary_airlock_valve", "conveyor_plow", "feed_roll", "centrifugal_governor_weight", "safety_light_curtain_mount", "automatic_lubricator", "sight_level_column", "venturi_meter", "feeler_gauge", "step_block", "fixture_base", "gas_hose_reel", "tool_cable_retractor", "lift_off_hinge", "window_regulator_gear", "slam_latch", "breaker_bar", "bearing_mounting_tool", "pipe_variable_support", "pneumatic_tee_fitting", "compact_cylinder", "vacuum_breaker", "fluid_film_bearing", "pipe_roller_support", "machine_tool_changer", "robot_linear_axis", "drone_gimbal_mount", "tractor_drawbar", "irrigation_valve", "press_ram", "metal_shear_blade", "welding_positioner_chuck", "fixture_clamp_arm", "machine_work_light_mount", "rotary_damper", "hydraulic_pump_drive", "pneumatic_air_prep", "pipe_spring_hanger", "pipe_support_shoe", "gearbox_mount", "engine_mount_bracket", "gearbox_oil_pump", "robot_gripper_finger", "robot_wheel_module", "marine_propeller", "tractor_pto_clutch", "wind_turbine_nacelle", "hydraulic_press_ram", "extruder_barrel", "welding_table_clamp", "pneumatic_tool_balancer", "sliding_window_track", "seat_recliner", "overcenter_latch", "ratchet_extension", "rotor_balance_weight", "pipe_snubber", "hydraulic_bulkhead_fitting", "pneumatic_rotary_actuator", "pneumatic_cushion_cylinder", "bearing_oil_bath", "shaft_locking_device", "lap_joint_flange", "pipe_trunnion", "machine_chip_breaker", "robot_mecanum_drive", "drone_foldable_propeller", "agricultural_roller", "mechanical_load_indicator", "hydraulic_test_point", "screw_jack_gearbox", "welding_cable_hanger", "marine_shaft_seal", "seed_meter_drive", "hydraulic_hand_valve", "pneumatic_muffler", "bearing_end_cover", "orifice_plate", "pipe_guide_support", "machine_way_bellows", "cnc_tool_pot", "robot_mobile_platform", "drone_landing_leg", "agricultural_disc_harrow", "hydraulic_power_pack", "press_brake_die", "welding_torch_holder", "air_receiver", "mechanical_float_valve", "flow_orifice_meter", "parallel_block", "pipe_expansion_bellows", "rotary_union", "drone_motor_mount", "wind_turbine_pitch_bearing", "mechanical_spring_scale", "hydraulic_cylinder_mount", "machine_fixture_plate", "robot_joint_harmonic_drive", "marine_thrust_bearing", "agricultural_pto_shaft"];

var NEW_TYPES = ["pump", "piston", "valve", "reservoir", "cam", "crank",
                 "actuator", "slider", "anchor", "beam", "limit_switch",
                 "gripper", "robot_arm", "conveyor", "lead_screw", "shock_absorber", "pawl",
                 "propeller", "pressure_gauge", "dynamometer"];   // عناصر بدون زر تثبيت

var ROT_TYPES = ["motor", "dc_motor", "gear", "pulley", "worm", "bevel", "flywheel", "differential", "steering",
                 "universal_joint", "clutch", "ratchet", "geneva", "escapement", "flyball_governor",
                 "windmill", "turbine", "encoder"];

var LINK_R = 220;              // أقصى مسافة بين المضخة والمكبس ليرتبطا هيدروليكياً

var NAMES = { motor: "محرك", gear: "ترس", pulley: "بكرة", spring: "نابض", ball: "كرة",
              pendulum: "بندول", wheel: "عجلة", rod: "ذراع توصيل", rack: "جريدة مسننة", belt: "حزام",
              pump: "مضخة", piston: "مكبس", valve: "صمام", reservoir: "خزان", cam: "كامة", crank: "عمود مرفق",
              actuator: "مشغل خطي", slider: "منزلق", worm: "ترس دودي", bevel: "ترس مخروطي", flywheel: "حدافة",
              anchor: "مسمار تثبيت", beam: "عارضة", weight: "ثقل", chain: "سلسلة", limit_switch: "مفتاح حدي",
              dc_motor: "محرك DC",
              gripper: "قابض (كلابة)", robot_arm: "ذراع روبوت", conveyor: "سير ناقل", lead_screw: "مسمار حركة",
              differential: "ترس تفاضلي", shock_absorber: "ممتص صدمات", steering: "نظام توجيه",
              universal_joint: "مفصل عام", clutch: "قابض احتكاكي", ratchet: "سقاطة", geneva: "آلية جنيف",
              escapement: "ميزان الساعة", pawl: "لسان سقاطة", flyball_governor: "منظم طرد مركزي",
              propeller: "مروحة", turbine: "توربين", windmill: "طاحونة هوائية", encoder: "مشفّر دوّار",
              pressure_gauge: "مقياس ضغط", dynamometer: "مقياس قوة", bearing: "محمل كروي", bearing_block: "بيت محمل", shaft: "عمود دوران", coupling: "وصلة عمود", brake: "فرامل", disc_brake: "قرص فرامل", gearbox: "علبة تروس", planetary_gear: "ترس كوكبي", chain_sprocket: "عجلة جنزير", idler: "ترس وسيط", tensioner: "شداد حزام", belt_tensioner: "بكرة شداد", hydraulic_cylinder: "أسطوانة هيدروليكية", hydraulic_motor: "محرك هيدروليكي", filter: "مرشح زيت", oil_cooler: "مبرد زيت", heat_exchanger: "مبادل حراري", fan: "مروحة تبريد", radiator: "مشعاع", compressor: "ضاغط هواء", air_tank: "خزان هواء", regulator: "منظم ضغط", lubricator: "مزيت", flow_meter: "مقياس تدفق", thermometer: "مقياس حرارة", spring_damper: "مخمّد نابضي", torsion_spring: "نابض لوي", counterweight: "ثقل موازن", hinge: "مفصلة", linear_rail: "سكة خطية", linear_bearing: "محمل خطي", shaft_support: "دعامة عمود", mechanical_seal: "مانع تسرب", gasket: "حشية", filter_screen: "شبكة ترشيح", exhaust: "مخرج عادم", intake: "مدخل هواء", combustion_chamber: "غرفة احتراق", cam_follower: "تابع كامة", eccentric: "لامركزي", vibration_motor: "محرك اهتزاز", load_cell: "خلية وزن", clamp: "ملزمة تثبيت", vise: "منجلة", drill: "مثقاب", saw: "منشار", lathe: "مخرطة", gear_sensor: "حساس ترس", servo_motor: "محرك سيرفو", stepper_motor: "محرك خطوي", generator: "مولد كهربائي", alternator: "مولد تيار متناوب", starter_motor: "محرك بادئ", solenoid: "ملف لولبي", electromagnet: "مغناطيس كهربائي", linear_actuator: "مشغل خطي كهربائي", ball_screw: "لولب كروي", telescopic_rail: "سكة تلسكوبية", guide_rail: "دليل خطي", linear_encoder: "مشفّر خطي", proximity_sensor: "حساس اقتراب", photo_sensor: "حساس ضوئي", temperature_sensor: "حساس حرارة", flow_control: "منظم تدفق", check_valve: "صمام عدم رجوع", relief_valve: "صمام تنفيس", directional_valve: "صمام اتجاهي", hydraulic_filter: "مرشح هيدروليكي", hydraulic_accumulator: "مراكم هيدروليكي", hydraulic_manifold: "مجمع هيدروليكي", pneumatic_cylinder: "أسطوانة هوائية", pneumatic_valve: "صمام هوائي", vacuum_pump: "مضخة تفريغ", silencer: "كاتم صوت", nozzle: "فوهة", spray_nozzle: "فوهة رش", sprocket: "مسنن سلسلة", gear_rack: "ترس وجريدة", helical_gear: "ترس حلزوني", internal_gear: "ترس داخلي", friction_wheel: "عجلة احتكاك", brake_caliper: "كاليبر فرامل", disc_coupling: "وصلة قرصية", flexible_coupling: "وصلة مرنة", flywheel_clutch: "قابض حدافة", oil_pump: "مضخة زيت", water_pump: "مضخة ماء", lubrication_unit: "وحدة تزييت", filter_dryer: "مجفف ومرشح هواء", pneumatic_regulator: "منظم هواء", pressure_switch: "مفتاح ضغط", flow_switch: "مفتاح تدفق", thermostat: "منظم حرارة", cooling_coil: "ملف تبريد", condenser: "مكثف", evaporator: "مبخر", combustion_engine: "محرك احتراق", crankshaft: "عمود مرفق", camshaft: "عمود كامات", connecting_rod: "ذراع توصيل", cylinder_head: "رأس أسطوانة", piston_ring: "حلقة مكبس", fuel_injector: "حاقن وقود", air_filter: "مرشح هواء", muffler: "كاتم عادم", exhaust_manifold: "مجمع عادم", differential_lock: "قفل تفاضلي", cv_joint: "مفصل سرعة ثابتة", torsion_bar: "قضيب التواء", leaf_spring: "نابض ورقي", coilover: "ممتص صدمات لولبي", rubber_mount: "قاعدة مطاطية", vibration_isolator: "عازل اهتزاز", load_hook: "خطاف حمولة", chain_block: "رافعة سلسلة", winch: "ونش", hoist: "رافعة", scissor_lift: "رافعة مقصية", hydraulic_jack: "رافعة هيدروليكية", clamp_cylinder: "أسطوانة تثبيت", robot_wrist: "معصم روبوت", linear_gripper: "قابض خطي", rotary_table: "منضدة دوارة", indexing_table: "منضدة تقسيم", turntable_bearing: "محمل منضدة دوارة", workpiece: "قطعة تشغيل", tool_holder: "حامل أداة", milling_cutter: "قاطع تفريز", grinding_wheel: "قرص تجليخ", drill_chuck: "ظرف مثقاب", gear_hob: "قاطع تروس", welding_torch: "شعلة لحام", cnc_spindle: "مغزل CNC", coolant_tank: "خزان سائل تبريد", chip_conveyor: "ناقل رايش", machine_guard: "حاجز آلة", safety_interlock: "قفل أمان", emergency_stop: "إيقاف طوارئ", control_panel: "لوحة تحكم", robot_base: "قاعدة روبوت", robot_joint: "مفصل روبوت", robot_wheel: "عجلة روبوت", lidar: "حساس ليدار", ultrasonic: "حساس فوق صوتي", robot_camera: "كاميرا روبوت", imu: "وحدة قياس الحركة IMU", robot_battery: "بطارية روبوت", robot_controller: "متحكم روبوت", motor_driver: "مشغل محركات", robot_servo: "محرك سيرفو مفصلي", robot_leg: "ساق روبوت", robot_track: "جنزير روبوت", arm_link: "وصلة ذراع", drone_rotor: "مروحة مسيّرة", line_sensor: "حساس تتبع خط", frame: "هيكل ميكانيكي", base_plate: "لوحة قاعدة", mounting_bracket: "حامل تثبيت", angle_bracket: "زاوية تثبيت", flange: "شفة ربط", spacer: "فاصل ميكانيكي", washer: "وردة معدنية", bolt: "مسمار ربط", nut: "صامولة", stud: "قضيب ملولب", threaded_rod: "قضيب قلاوظ", keyway: "مجرى مفتاح", shaft_key: "مفتاح عمود", circlip: "حلقة تثبيت", retaining_ring: "حلقة حجز", bushing: "جلبة", sleeve_bearing: "محمل انزلاقي", thrust_bearing: "محمل دفع", pillow_block: "بيت محمل قائم", shaft_collar: "طوق عمود", splined_shaft: "عمود مسنن طولي", flexible_shaft: "عمود مرن", chain_guide: "دليل سلسلة", belt_guide: "دليل حزام", belt_guard: "غطاء حزام", gear_guard: "غطاء تروس", shaft_guard: "غطاء عمود", mechanical_stop: "محدد حركة", buffer_stop: "مصد نهاية", torsion_hinge: "مفصلة زنبركية", gas_spring: "نابض غازي", extension_spring: "نابض شد", compression_spring: "نابض ضغط", disc_spring: "نابض قرصي", wave_spring: "نابض متموج", rubber_bumper: "مصد مطاطي", vibration_mount: "قاعدة عزل اهتزاز", leveling_foot: "قدم ضبط", caster_wheel: "عجلة دوارة حرة", track_roller: "بكرة مسار", idler_roller: "أسطوانة حرة", guide_roller: "أسطوانة توجيه", linear_stop: "محدد خطي", drawer_slide: "سكة انزلاق", telescopic_shaft: "عمود تلسكوبي", universal_bellows: "غطاء منفاخ", bellows: "منفاخ مرن", pipe_elbow: "كوع أنبوب", pipe_tee: "وصلة أنبوب T", pipe_union: "وصلة فك وتركيب", hose: "خرطوم مرن", quick_coupler: "وصلة سريعة", pipe_clamp: "مشبك أنبوب", sight_glass: "نافذة فحص", oil_sump: "حوض زيت", grease_nipple: "بلف تشحيم", lubrication_line: "خط تزييت", mechanical_counter: "عداد ميكانيكي", torque_limiter: "محدد عزم", overrunning_clutch: "قابض حر", centrifugal_clutch: "قابض طرد مركزي", brake_drum: "طبلة فرامل", brake_shoe: "حذاء فرامل", brake_band: "شريط فرامل", flyweight: "ثقل طرد مركزي", balance_weight: "ثقل موازنة", vibration_damper: "مخمّد اهتزاز", torsional_damper: "مخمّد التواء", pendulum_governor: "منظم بندولي", ratchet_wheel: "عجلة سقاطة", index_pin: "دبوس تقسيم", detent: "قفل تعشيق", toggle_clamp: "مشبك قلاب", quick_release_pin: "دبوس تحرير سريع", linear_actuator_mount: "حامل مشغل خطي", hydraulic_hose: "خرطوم هيدروليكي", pneumatic_hose: "خرطوم هوائي", hydraulic_reservoir: "خزان هيدروليكي", pneumatic_filter: "مرشح هوائي", pneumatic_lubricator: "مزيت هوائي", air_dryer: "مجفف هواء", vacuum_ejector: "قاذف تفريغ", hydraulic_orbit_motor: "محرك مداري هيدروليكي", flow_divider: "مقسم تدفق", pressure_reducing_valve: "صمام تخفيض ضغط", sequence_valve: "صمام تسلسلي", shuttle_valve: "صمام تحويل", needle_valve: "صمام إبرة", butterfly_valve: "صمام فراشة", ball_valve: "صمام كروي", gate_valve: "صمام بوابة", pneumatic_gripper: "قابض هوائي", rotary_actuator: "مشغل دوار", linear_slide: "منزلق خطي", cross_slide: "منزلق عرضي", machine_table: "طاولة آلة", machine_column: "عمود آلة", machine_bed: "سرير مخرطة", tailstock: "غراب متحرك", chuck: "ظرف تثبيت", collet: "قميط تثبيت", vise_jaw: "فك منجلة", angle_plate: "لوح زاوية", fixture_plate: "لوح تجهيز", drill_press: "مثقاب عمودي", bandsaw: "منشار شريطي", grinder: "آلة تجليخ", milling_table: "طاولة تفريز", cnc_axis: "محور CNC", linear_motor: "محرك خطي", rotary_encoder: "مشفّر دوار", limit_bumper: "مصد مفتاح حدي", safety_cover: "غطاء حماية", guard_door: "باب حماية", interlock_switch: "مفتاح تعشيق أمان", mechanical_fuse: "وصلة قص أمان", shear_pin: "مسمار قص", lifting_eye: "حلقة رفع", shackle: "قيد رفع", pulley_block: "مجموعة بكرات", cable_drum: "أسطوانة كابل", wire_rope: "حبل سلكي", cable_tensioner: "شداد كابل", screw_jack: "رافعة لولبية", worm_jack: "رافعة دودية", chain_tensioner: "شداد سلسلة", track_link: "وصلة جنزير", track_sprocket: "مسنن جنزير", rubber_track: "جنزير مطاطي", wheel_hub: "صرة عجلة", axle: "محور عجلات", stub_axle: "محور قصير", kingpin: "مسمار محور توجيه", tie_rod: "ذراع توجيه", steering_rack: "جريدة توجيه", steering_pinion: "ترس توجيه", suspension_arm: "ذراع تعليق", control_arm: "ذراع تحكم", ball_joint: "مفصل كروي", rod_end_bearing: "محمل طرف قضيب", rubber_bush: "جلبة مطاطية", stabilizer_bar: "قضيب اتزان", suspension_spring: "نابض تعليق", damper_mount: "حامل ممتص صدمات", engine_mount: "حامل محرك", gear_selector: "ذراع اختيار تروس", shift_fork: "شوكة تعشيق", synchromesh: "مزامن تروس", planet_carrier: "حامل تروس كوكبية", sun_gear: "ترس شمسي", ring_gear: "ترس حلقي", planet_gear: "ترس كوكبي صغير", bevel_pinion: "ترس مخروطي صغير", crown_gear: "ترس تاجي", hypoid_gear: "ترس هايبود", spur_gear: "ترس مستقيم", double_helical_gear: "ترس حلزوني مزدوج", gear_train: "مجموعة تروس", gear_pinion: "ترس قائد صغير", friction_disc: "قرص احتكاك", clutch_plate: "صفيحة قابض", pressure_plate: "صفيحة ضغط", release_bearing: "محمل تحرير قابض", one_way_bearing: "محمل اتجاه واحد", needle_bearing: "محمل إبر", roller_bearing: "محمل أسطواني", spherical_bearing: "محمل كروي ذاتي المحاذاة", bearing_seal: "مانع غبار المحمل", shaft_encoder: "مشفّر عمود", torque_sensor: "حساس عزم", force_sensor: "حساس قوة", vibration_sensor: "حساس اهتزاز", rpm_sensor: "حساس سرعة دوران", pressure_transducer: "مرسل ضغط", flow_sensor: "حساس تدفق", oil_level_sensor: "حساس مستوى زيت", temperature_probe: "مسبار حرارة", mechanical_thermostat: "ثرموستات ميكانيكي", centrifugal_pump: "مضخة طرد مركزي", gear_pump: "مضخة تروس", piston_pump: "مضخة مكبسية", diaphragm_pump: "مضخة غشائية", peristaltic_pump: "مضخة تمعجية", hydraulic_filter_housing: "بيت مرشح هيدروليكي", oil_separator: "فاصل زيت", air_oil_separator: "فاصل زيت وهواء", cooling_fan_shroud: "غطاء مروحة تبريد", impeller: "دافع مضخة", volute_casing: "غلاف حلزوني", diffuser: "ناشر تدفق", water_turbine_runner: "دوار توربين مائي", steam_turbine_stage: "مرحلة توربين بخاري", gas_turbine_compressor: "ضاغط توربين غازي", exhaust_pipe: "أنبوب عادم", intake_manifold: "مجمع سحب", throttle_body: "بوابة خانق", flywheel_ring_gear: "ترس حدافة", timing_belt: "حزام توقيت", timing_chain: "سلسلة توقيت", valve_spring: "نابض صمام", rocker_arm: "ذراع هزاز", pushrod: "قضيب دفع", tappet: "رافع صمام", engine_block: "كتلة محرك", oil_filter: "مرشح زيت محرك", fuel_pump: "مضخة وقود", water_jacket: "قميص تبريد", radiator_fan: "مروحة مشعاع", thermostatic_valve: "صمام حراري", heat_sink: "مشتت حراري" };

var HINTS = {
  piston: "يتحرك المكبس دورياً، وإذا وُجدت مضخة ضمن 220 بكسل يتبع سرعتها؛ صمام مغلق على الخط بينهما يوقفه. يدفع منزلقاً أفقياً بطرف قضيبه.",
  crank: "اسحب طرف ذراع (rod) فوق مسمار المرفق ليتحرك معه. اربط طرفه الآخر بمركز منزلق للحصول على آلية مرفق-منزلق.",
  belt: "اسحب طرفي الحزام فوق بكرتين/ترسين/محرك ليدورا معاً بنفس الاتجاه.",
  chain: "اسحب طرفي السلسلة فوق ترسين ليدورا معاً بنفس الاتجاه وبنسبة نصفي القطر.",
  slider: "يتحرك أفقياً على سكته. يدفعه مشغل خطي أو مكبس أو كامة، وإذا ربطت ذراعاً بمركزه ومرفق يتحرك به. ثابت الإرجاع 0 = حر.",
  anchor: "نقطة ثابتة: اسحب طرف ذراع (rod) فوقها ليدور الذراع حولها.",
  worm: "يحرّك ترساً مجاوراً بنسبة 1 : عدد أسنانه، ولا يُدار إلا من محرك (ذاتي القفل).",
  bevel: "يتعشق مع ترس مخروطي آخر لنقل الحركة بزاوية 90° (الاتجاه اصطلاحي في الرسم ثنائي الأبعاد).",
  flywheel: "قرص ثقيل: يتسارع ببطء ولا يتوقف فجأة عند فصل المحرك. السرعة الابتدائية تُدخل من الخاصية rpm.",
  limit_switch: "يحمرّ ويضيء عند ملامسة أي جسم متحرك (كرة، ثقل، منزلق، ذراع...).",
  weight: "ثقل يسقط بالجاذبية ويقف على الأرض أو العارضة أو الجريدة. ألغِ التثبيت ليسقط.",
  beam: "عارضة ثابتة تقف عليها الكرات والعجلات والأثقال.",
  gripper: "فكّان يفتحان ويغلقان. انقر عليه لفتحه/إغلاقه يدوياً، أو اتركه يعمل تلقائياً.",
  robot_arm: "ذراع بثلاثة مفاصل تتحرك بسلاسة؛ طرفها يدفع منزلقاً أو يضغط مفتاحاً حدياً.",
  conveyor: "يسحب أي كرة أو عجلة أو ثقل فوق سطحه أفقياً بسرعة sv (سالبة = للخلف).",
  lead_screw: "يحوّل الدوران إلى حركة خطية بطيئة لصامولة تدفع المنزلق، وتعكس اتجاهها عند الحدّين.",
  differential: "يدير عجلتين (wheel) موضوعتين عند طرفيه. ثبّت إحداهما لترى الأخرى تتسارع. يُدار بتعشيقه مع ترس/محرك.",
  shock_absorber: "نابض مع أسطوانة تخميد؛ زد التخميد ليقل الاهتزاز. اسحب كرته لتجربته.",
  steering: "يدوّر العجلتين الأماميتين عند تدويره (بتعشيق محرك) أو يدوياً من حقل الزاوية.",
  universal_joint: "ينقل الحركة بزاوية انحناء deg مع تذبذب في السرعة مثل المفصل الحقيقي.",
  clutch: "انقر عليه: مغلق ينقل الحركة، مفتوح يقطعها. القيم بينهما = انزلاق.",
  ratchet: "يدور في اتجاه واحد فقط؛ الاتجاه يُعكس بالحقل ori.",
  pawl: "لسان يمنع الترس القريب منه من الدوران بعكس عقارب الساعة (يُعكس بالحقل ori).",
  geneva: "يحوّل دوران الدخل المستمر إلى دوران متقطع (ربع لفة لكل دورة) لما يتعشق به.",
  escapement: "ينظّم الدوران بنبضات tik-tok؛ السرعة بالحقل spd.",
  flyball_governor: "كرتان تتباعدان بزيادة سرعة الدوران (الطرد المركزي).",
  propeller: "تدفع الأجسام القريبة في اتجاه deg؛ تدير أيضاً التوربين والطاحونة أمامها.",
  turbine: "يدور بتدفق مضخة قريبة (ما لم يُغلق صمام بينهما) أو بمروحة، ويدير ما يتعشق به.",
  windmill: "تدور بسرعة الرياح (حقل rpm) وبمروحة أمامها، وتدير ما يتعشق بها.",
  encoder: "يقرأ زاوية الدوران والسرعة ويعرضهما؛ يمرّر الحركة لما يتعشق به.",
  pressure_gauge: "يقرأ ضغط المضخات القريبة (يهبط عند إغلاق صمام بينهما). ألغِ الوضع التلقائي لضبطه يدوياً.",
  dynamometer: "يقيس قوة السحب/الدفع بالنيوتن من استطالة نابضه. علّق ثقلاً أو ادفعه بجسم.",
  hydraulic_cylinder: "أسطوانة هيدروليكية: تتحرك عند وجود مضخة قريبة، ويتوقف الشوط عند إغلاق الصمام الموجود على مسار المضخة.",
  hydraulic_motor: "محرك هيدروليكي: يستمد سرعة دورانه من أقرب مضخة؛ الصمام المغلق يقطع التدفق.",
  shaft: "عمود نقل حركة: يتعشق مع التروس والعناصر الدوارة القريبة وينقل السرعة الزاوية.",
  coupling: "وصلة مرنة بين عمودين متقاربين؛ ضعها بين عناصر الدوران لتوضيح نقطة الربط.",
  brake: "فرامل: انقر زر التفعيل في الخصائص لإبطاء أقرب عنصر دوار مجاور.",
  clutch: "قابض: افتح/أغلق نقل الحركة من زر الخصائص؛ عند الفتح ينقطع النقل عبر القابض.",
  compressor: "ضاغط هواء: يدور عند تعشيقه مع محرك، ويغذي خزان الهواء القريب بضغط متزايد.",
  air_tank: "خزان هواء: يخزن ضغط الضاغط القريب ويعرض قيمة الضغط التقريبية.",
  fan: "مروحة: تدور عند نقل الحركة إليها، وتظهر سرعة دورانها في الخصائص.",
  spring_damper: "نابض ومخمّد: خصائصه k للصلابة و damp للتخميد؛ يمكن سحب طرفه لاختبار الاستجابة.",
  servo_motor: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  stepper_motor: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  generator: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  alternator: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  starter_motor: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  solenoid: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  electromagnet: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  linear_actuator: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  ball_screw: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  telescopic_rail: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  guide_rail: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  linear_encoder: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  proximity_sensor: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  photo_sensor: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  temperature_sensor: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  flow_control: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  check_valve: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  relief_valve: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  directional_valve: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  hydraulic_filter: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  hydraulic_accumulator: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  hydraulic_manifold: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  pneumatic_cylinder: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  pneumatic_valve: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  vacuum_pump: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  silencer: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  nozzle: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  spray_nozzle: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  sprocket: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  gear_rack: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  helical_gear: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  internal_gear: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  friction_wheel: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  brake_caliper: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  disc_coupling: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  flexible_coupling: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  flywheel_clutch: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  oil_pump: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  water_pump: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  lubrication_unit: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  filter_dryer: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  pneumatic_regulator: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  pressure_switch: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  flow_switch: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  thermostat: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  cooling_coil: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  condenser: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  evaporator: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  combustion_engine: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  crankshaft: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  camshaft: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  connecting_rod: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  cylinder_head: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  piston_ring: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  fuel_injector: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  air_filter: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  muffler: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  exhaust_manifold: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  differential_lock: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  cv_joint: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  torsion_bar: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  leaf_spring: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  coilover: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  rubber_mount: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  vibration_isolator: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  load_hook: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  chain_block: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  winch: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  hoist: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  scissor_lift: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  hydraulic_jack: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  clamp_cylinder: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  robot_wrist: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  linear_gripper: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  rotary_table: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  indexing_table: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  turntable_bearing: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  workpiece: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  tool_holder: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  milling_cutter: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  grinding_wheel: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  drill_chuck: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  gear_hob: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  welding_torch: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  cnc_spindle: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  coolant_tank: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  chip_conveyor: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  machine_guard: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  safety_interlock: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  emergency_stop: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.",
  control_panel: "مكوّن إضافي قابل للتحريك وتعديل الحجم والطول من لوحة الخصائص.", robot_base: "قاعدة متحركة؛ استخدم أزرار القيادة في الخصائص أو اختر قالب روبوت كامل.", robot_joint: "مفصل دوراني قابل لتغيير زاويته وحدود حركته.", robot_wheel: "عجلة قيادة للروبوت الأرضي؛ ترتبط حركتها بأوامر القاعدة.", lidar: "حساس مسح محيطي تمثيلي لإظهار مجال الرؤية.", ultrasonic: "حساس مسافة أمامي تمثيلي.", robot_camera: "كاميرا روبوت تمثيلية مع مجال رؤية.", imu: "حساس اتجاه وتسارع تمثيلي.", robot_battery: "مصدر طاقة افتراضي قابل لضبط الجهد والسعة.", robot_controller: "وحدة تحكم منطقية افتراضية للروبوت.", motor_driver: "درايفر للتحكم بسرعة واتجاه المحركات.", robot_servo: "سيرفو لمفاصل الأذرع والروبوتات.", robot_leg: "وصلة/ساق قابلة للتحريك في نماذج الروبوتات متعددة الأرجل.", robot_track: "مجموعة جنزير للروبوتات المجنزرة.", arm_link: "وصلة هيكلية ضمن الذراع الروبوتية.", drone_rotor: "وحدة دفع للمسيّرة؛ تمثيل بصري وليس نموذج طيران واقعي.", line_sensor: "حساس تتبع خط تمثيلي لروبوتات المسار.", hex_bolt: "مسمار سداسي الرأس", socket_head_bolt: "مسمار ألن", countersunk_screw: "مسمار غاطس", set_screw: "مسمار تثبيت", shoulder_bolt: "مسمار كتف", eye_bolt: "مسمار حلقي", wing_nut: "صامولة فراشة", lock_nut: "صامولة قفل", castle_nut: "صامولة تاجية", rivet: "برشام", blind_rivet: "برشام أعمى", dowel_pin: "دبوس توجيه", taper_pin: "دبوس مخروطي", roll_pin: "دبوس زنبركي", clevis_pin: "دبوس شوكة", shim_plate: "صفيحة معايرة", wear_plate: "صفيحة مقاومة تآكل", gusset_plate: "صفيحة تقوية", stiffener: "دعامة تقوية", support_column: "عمود دعم", i_beam: "عارضة I", t_slot_extrusion: "قطاع ألمنيوم T", profile_connector: "وصلة قطاعات", corner_connector: "وصلة زاوية", anti_vibration_mount: "قاعدة مانعة للاهتزاز", shock_mount: "حامل صدمات", angular_contact_bearing: "محمل تماس زاوي", tapered_roller_bearing: "محمل مخروطي", crossed_roller_bearing: "محمل بكرات متصالبة", linear_guide_carriage: "عربة سكة خطية", linear_guide_block: "كتلة توجيه خطية", bearing_housing: "مبيت محمل", split_bearing_housing: "مبيت محمل مشطور", bearing_locknut: "صامولة قفل محمل", oil_seal: "مانع تسرب زيتي", labyrinth_seal: "مانع تسرب متاهة", o_ring: "حلقة O", quad_ring: "حلقة رباعية", packing_gland: "حشوة عمود", flange_gasket: "حشية شفة", hollow_shaft: "عمود مجوف", stepped_shaft: "عمود متدرج", eccentric_shaft: "عمود لا مركزي", splined_hub: "محور مسنن داخلي", taper_lock_bush: "جلبة تثبيت مخروطية", shaft_adapter: "مهايئ عمود", jaw_coupling: "قارنة فكّية", grid_coupling: "قارنة شبكية", oldham_coupling: "قارنة أولدهام", bellows_coupling: "قارنة منفاخية", disc_pack_coupling: "قارنة صفائح", chain_coupling: "قارنة سلسلة", gear_coupling: "قارنة تروس", fluid_coupling: "قارنة مائعة", drive_shaft: "عمود نقل الحركة", propeller_shaft: "عمود كردان", half_shaft: "نصف عمود", brake_disc: "قرص فرامل", brake_master_cylinder: "أسطوانة فرامل رئيسية", brake_pedal: "دواسة فرامل", parking_brake: "فرامل يد", clutch_fork: "شوكة قابض", gearbox_housing: "غلاف علبة تروس", transfer_case: "علبة تحويل الحركة", reduction_gearbox: "علبة تخفيض", speed_increaser: "علبة زيادة سرعة", cycloidal_reducer: "مخفض سيكلويدي", harmonic_drive: "ناقل توافقي", idler_gear: "ترس وسيط", gear_segment: "قطاع ترس", gear_housing: "مبيت تروس", roller_chain: "سلسلة بكرات", leaf_chain: "سلسلة صفائحية", silent_chain: "سلسلة صامتة", chain_master_link: "وصلة سلسلة رئيسية", v_belt: "حزام V", timing_pulley: "بكرة توقيت", rope_pulley: "بكرة حبل", snatch_block: "بكرة رفع جانبية", cable_sheave: "بكرة كابل", belt_scraper: "كاشط حزام", conveyor_roller: "أسطوانة ناقل", conveyor_drive_drum: "أسطوانة قيادة ناقل", conveyor_tail_drum: "أسطوانة نهاية ناقل", screw_conveyor: "ناقل لولبي", bucket_elevator: "رافعة دلاء", vibratory_feeder: "مغذي اهتزازي", rotary_feeder: "مغذي دوار", ball_transfer_unit: "وحدة كرات نقل", rotary_indexer: "مقسم دوار", barrel_cam: "كامة أسطوانية", face_cam: "كامة وجهية", valve_seat: "مقعد صمام", valve_guide: "دليل صمام", engine_crankcase: "علبة عمود المرفق", oil_pickup_tube: "أنبوب سحب الزيت", piston_pin: "بنز مكبس", connecting_rod_bearing: "محمل ذراع التوصيل", harmonic_balancer: "موازن اهتزاز المحرك", turbocharger_turbine: "توربين شاحن توربيني", turbocharger_compressor: "ضاغط شاحن توربيني", wastegate: "صمام تنفيس توربو", intercooler: "مبرد هواء الشحن", exhaust_flex_pipe: "أنبوب عادم مرن", radiator_core: "قلب المشعاع", expansion_tank: "خزان تمدد", hydraulic_piston_accumulator: "مراكم مكبسي", bladder_accumulator: "مراكم غشائي", hydraulic_circuit_block: "كتلة دائرة هيدروليكية", hydraulic_quick_disconnect: "وصلة فصل هيدروليكية سريعة", counterbalance_valve: "صمام موازنة حمل", load_holding_valve: "صمام تثبيت حمل", telescopic_hydraulic_cylinder: "أسطوانة هيدروليكية تلسكوبية", double_rod_cylinder: "أسطوانة مزدوجة القضيب", rodless_cylinder: "أسطوانة بلا قضيب", air_motor: "محرك هوائي", vane_air_motor: "محرك هوائي بريش", vacuum_generator: "مولد تفريغ", vacuum_cup_mount: "حامل كأس شفط", air_bearing: "محمل هوائي", hydrostatic_bearing: "محمل هيدروستاتيكي", magnetic_bearing: "محمل مغناطيسي", tilting_pad_bearing: "محمل وسادات مائلة", bearing_oil_ring: "حلقة تشحيم محمل", shaft_grounding_ring: "حلقة تأريض عمود", keyless_locking_assembly: "مجموعة قفل بلا مفتاح", shrink_disc: "قرص تثبيت انكماشي", hydraulic_mounting_nut: "صامولة تركيب هيدروليكية", blind_flange: "شفة عمياء", weld_neck_flange: "شفة عنق لحام", orifice_flange: "شفة فتحة قياس", spectacle_blind: "شريحة عزل نظارية", grooved_coupling: "قارنة أخدودية", pipe_dismantling_joint: "وصلة فك أنابيب", pipe_repair_clamp: "مشبك إصلاح أنبوب", expansion_loop: "حلقة تمدد أنابيب", spring_hanger: "علاقة زنبركية", constant_load_hanger: "علاقة حمل ثابت", water_hammer_arrestor: "مانع طرق مائي", pipe_rack: "جسر حوامل أنابيب", machine_door: "باب آلة", telescopic_guard: "غطاء تلسكوبي", chip_tray: "صينية رايش", coolant_nozzle: "فوهة تبريد آلة", machine_leveling_wedge: "إسفين تسوية آلة", foundation_bolt: "مسمار أساس", lathe_chuck_jaw: "فك ظرف مخرطة", three_jaw_chuck: "ظرف ثلاثي الفكوك", four_jaw_chuck: "ظرف رباعي الفكوك", tool_post: "حامل أداة مخرطة", tailstock_quill: "كم غراب متحرك", milling_spindle: "عمود دوران آلة تفريز", tool_changer_arm: "ذراع مبدل أدوات", tool_magazine: "مخزن أدوات CNC", dovetail_slide: "منزلق ذيل حمامة", cable_carrier: "سلسلة حمل كابلات", slip_ring: "حلقة انزلاق", mechanical_limit_stop: "محدد نهاية ميكانيكي", overtravel_stop: "مصد تجاوز الحركة", safety_edge: "حافة أمان حساسة", overspeed_trip: "قاطع زيادة سرعة", mechanical_timer: "مؤقت ميكانيكي", roller_limit_switch: "مفتاح حدي ببكرة", lifting_spreader: "عارضة توزيع رفع", chain_sling: "حمالة سلسلة", turnbuckle: "شداد لولبي", hand_winch: "ونش يدوي", electric_hoist: "رافعة كهربائية", lever_hoist: "رافعة ذراع", scissor_platform: "منصة رفع مقصية", hydraulic_lift_table: "طاولة رفع هيدروليكية", forklift_fork: "شوكة رافعة شوكية", robot_elbow_joint: "مفصل كوع روبوت", robot_shoulder_joint: "مفصل كتف روبوت", robot_wrist_joint: "مفصل رسغ روبوت", robot_tool_changer: "مبدل أداة روبوت", robot_vacuum_gripper: "قابض شفط روبوت", robot_omni_wheel: "عجلة أومني روبوت", robot_mecanum_wheel: "عجلة ميكانوم", drone_landing_gear: "عجلات هبوط مسيرة", drone_foldable_arm: "ذراع مسيرة قابل للطي", marine_rudder: "دفة سفينة", anchor_windlass: "ونش مرساة", pto_shaft: "عمود مأخذ قدرة", plow_share: "سكين محراث", seed_drill_meter: "وحدة توزيع بذور", solar_tracker_drive: "محرك تتبع شمسي", wind_turbine_blade: "شفرة توربين رياح", electromagnetic_brake: "فرامل كهرومغناطيسية", eddy_current_brake: "فرامل تيارات دوامية", mechanical_odometer: "عداد مسافة ميكانيكي", torque_wrench: "مفتاح عزم", bearing_puller: "ساحب محمل", arbor_press: "مكبس عمودي يدوي", hydraulic_press_frame: "هيكل مكبس هيدروليكي", die_set: "مجموعة قالب", extruder_screw: "لولب بثق", rolling_mill_roll: "أسطوانة درفلة", wire_straightener: "مقوم أسلاك", welding_positioner: "منصة تدوير لحام", welding_fixture: "عدة تثبيت لحام", modular_fixture_block: "كتلة تثبيت معيارية", machine_probe: "مسبار قياس آلة", tool_length_probe: "مسبار طول أداة", face_mill: "قاطع تسوية", end_mill: "قاطع طرفي", thread_mill: "قاطع قلاوظ", grinding_dresser: "مقوم حجر جلخ", bandsaw_wheel: "عجلة منشار شريطي", dust_extraction_hood: "غطاء شفط غبار", cyclone_separator: "فاصل إعصاري", centrifugal_compressor: "ضاغط طرد مركزي", screw_compressor: "ضاغط لولبي", roots_blower: "منفاخ روتس", submersible_pump: "مضخة غاطسة", mechanical_agitator: "خلاط ميكانيكي", agitator_impeller: "ريشة خلاط", filter_press_plate: "لوح مكبس ترشيح", vibrating_screen: "غربال اهتزازي", rotary_airlock: "قفل هوائي دوار", conveyor_belt_cleaner: "منظف حزام ناقل", conveyor_scale: "ميزان ناقل", industrial_wheel: "عجلة صناعية", polyurethane_roller: "بكرة بولي يوريثان", hydraulic_tensioner: "شداد هيدروليكي", pneumatic_clutch: "قابض هوائي", mechanical_speed_limiter: "محدد سرعة ميكانيكي", safety_rope_pull_switch: "مفتاح حبل طوارئ", grease_gun: "مسدس شحم", automatic_grease_pump: "مضخة شحم آلية", bearing_temperature_sensor: "حساس حرارة محمل", dial_indicator: "ساعة قياس", vernier_caliper: "قدمة ورنية", micrometer: "ميكرومتر", surface_plate: "لوح قياس سطحي", machine_vise: "ملزمة آلة", toe_clamp: "مشبك قدم", t_slot_nut: "صامولة مجرى T", locating_pin: "دبوس تحديد", adjustable_support: "دعامة قابلة للضبط", welding_table: "طاولة لحام", gas_regulator: "منظم غاز", hose_reel: "بكرة خرطوم", tool_balancer: "موازن أداة", articulated_support_arm: "ذراع دعم مفصلية", folding_support_leg: "رجل دعم قابلة للطي", friction_hinge: "مفصلة احتكاكية", door_closer: "غالق باب", sliding_door_track: "سكة باب منزلق", window_regulator: "آلية رفع نافذة", seat_adjuster: "آلية ضبط مقعد", magnetic_catch: "قفل مغناطيسي", toggle_clamp_handle: "مقبض مشبك ركبة", pipe_wrench: "مفتاح أنابيب", torque_multiplier: "مضاعف عزم", induction_bearing_heater: "سخان محمل حثي", shaft_alignment_tool: "أداة محاذاة عمود", pulley_alignment_tool: "أداة محاذاة بكرات", machine_foundation: "أساس آلة", chemical_anchor: "مرساة كيميائية", leveling_screw: "مسمار تسوية", thermal_expansion_slide: "منزلق تمدد حراري", pipe_spring_support: "دعم نابضي لأنبوب", hydraulic_adapter: "مهايئ هيدروليكي", pneumatic_push_in_fitting: "وصلة هواء سريعة", camlock_coupling: "قارنة كاملوك", three_way_valve: "صمام ثلاثي الاتجاه", proportional_valve: "صمام تناسبي", pneumatic_guided_cylinder: "أسطوانة هوائية موجهة", pneumatic_rodless_cylinder: "أسطوانة هوائية بلا قضيب", vacuum_filter: "مرشح تفريغ", journal_bearing: "محمل عمود انزلاقي", thrust_pad_bearing: "محمل وسادات دفع", bearing_cooling_jacket: "غلاف تبريد محمل", shaft_locking_key: "مفتاح قفل عمود", withdrawal_sleeve: "جلبة سحب", threaded_flange: "شفة ملولبة", pipe_reducer: "مخفض قطر أنبوب", pipe_hanger: "علاقة أنابيب", pipe_seismic_brace: "دعامة زلزالية أنبوب", pipe_insulation_shield: "درع عزل أنبوب", pipe_manifold: "مجمع أنابيب", pipe_header: "رأس توزيع أنابيب", machine_scraper: "كاشط مجاري آلة", quick_change_toolpost: "حامل أداة سريع التبديل", ballscrew_nut: "صامولة مسمار كروي", robot_mobile_base: "قاعدة روبوت متنقلة", robot_energy_chain: "سلسلة طاقة روبوت", drone_propeller_guard: "حامي مروحة مسيرة", waterjet_impeller: "دافع نفاث مائي", tractor_three_point_hitch: "وصلة جر ثلاثية", irrigation_sprinkler: "مرش ري دوار", mechanical_tachometer: "مقياس سرعة ميكانيكي", hydraulic_pullers: "ساحب هيدروليكي", press_brake_punch: "سن مكبس ثني", tube_bender_die: "قالب ثني أنابيب", weld_fume_extractor: "شفاط أبخرة لحام", air_blow_gun: "مسدس نفخ هواء", mechanical_float: "عوامة ميكانيكية", bourdon_tube_gauge: "مقياس أنبوب بوردون", height_gauge: "مقياس ارتفاع", gauge_block: "كتلة قياس معيارية", support_jack: "رافعة إسناد", pneumatic_toggle_clamp: "مشبك ركبة هوائي", bearing_separator: "فاصل محمل", laser_alignment_bracket: "حامل محاذاة ليزر", pipe_expansion_joint: "وصلة تمدد أنبوب", hydraulic_rotary_union: "وصلة دوارة هيدروليكية", pneumatic_logic_valve: "صمام منطق هوائي", foil_air_bearing: "محمل هوائي رقائقي", keyless_locking_device: "جهاز قفل بلا مفتاح", flange_adapter: "مهايئ شفة", pipe_saddle: "سرج أنبوب", machine_way_cover: "غطاء مجرى آلة", tool_changer_carousel: "قرص مبدل أدوات", rotary_table_drive: "محرك طاولة دوارة", hydraulic_power_unit: "وحدة قدرة هيدروليكية", pneumatic_power_unit: "وحدة قدرة هوائية", centrifugal_separator: "فاصل طرد مركزي", air_receiver_drain: "مصرف خزان هواء", pressure_vessel_shell: "جسم وعاء ضغط", spring_safety_valve: "صمام أمان زنبركي", pump_baseplate: "قاعدة مضخة", pump_wear_ring: "حلقة تآكل مضخة", compressor_aftercooler: "مبرد لاحق للضاغط", mixing_paddle: "مجداف خلط", screen_mesh: "شبكة غربال", silo_slide_gate: "بوابة منزلقة للصومعة", conveyor_impact_bed: "سرير امتصاص صدمات ناقل", idler_stand: "حامل بكرات وسيطة", automatic_chain_tensioner: "شداد سلسلة آلي", overspeed_governor: "منظم زيادة سرعة", emergency_pull_cord: "حبل إيقاف طوارئ", oil_sampling_valve: "صمام أخذ عينة زيت", mechanical_level_switch: "مفتاح مستوى ميكانيكي", differential_pressure_gauge: "مقياس فرق ضغط", spring_scale: "ميزان زنبركي", height_micrometer: "ميكرومتر ارتفاع", rotary_vise: "ملزمة دوارة", diamond_pin: "دبوس ماسي", fixture_tower: "برج تثبيت", welding_rotator: "مدور لحام", flashback_arrestor: "مانع رجوع اللهب", balancer_reel: "بكرة موازنة أدوات", torque_hinge: "مفصلة عزم", sliding_door_roller: "بكرة باب منزلق", seat_rail: "سكة مقعد", quarter_turn_latch: "قفل ربع دورة", chain_wrench: "مفتاح سلسلة", bearing_heater: "سخان محمل", vibration_isolator_spring: "نابض عزل اهتزاز", expansion_anchor: "مرساة تمددية", pneumatic_elbow_fitting: "كوع هواء", dry_break_coupling: "قارنة فصل جاف", four_way_valve: "صمام رباعي الاتجاه", guided_cylinder: "أسطوانة موجهة", vacuum_reservoir: "خزان تفريغ", adapter_sleeve: "جلبة محول", slip_on_flange: "شفة منزلقة", pipe_drain_point: "نقطة تصريف أنبوب", tailstock_center: "سن غراب متحرك", linear_scale: "مسطرة قياس خطية", robot_tool_flange: "شفة أداة روبوت", marine_steering_linkage: "وصلة توجيه بحرية", agricultural_coulter: "قرص فتح تربة", wind_vane: "ريشة اتجاه الرياح", mechanical_force_gauge: "مقياس قوة ميكانيكي", arbor_press_frame: "هيكل مكبس عمودي", wire_drawing_die: "قالب سحب أسلاك", welding_rotator_roller: "بكرة مدور لحام", vacuum_workholding: "قاعدة تثبيت بالتفريغ", tool_break_sensor: "حساس كسر أداة", industrial_fan: "مروحة صناعية", screw_pump: "مضخة لولبية", static_mixer: "خلاط ساكن", bucket_wheel: "عجلة دلاء", conveyor_hopper: "قادوس ناقل", rubber_roller: "بكرة مطاطية", spring_loaded_idler: "بكرة وسيطة زنبركية", mechanical_pressure_switch: "مفتاح ضغط ميكانيكي", mechanical_thermometer: "ميزان حرارة ميكانيكي", thread_pitch_gauge: "مقياس خطوة قلاوظ", modular_vise: "ملزمة معيارية", workholding_v_block: "كتلة V تثبيت", robot_parallel_gripper: "قابض متوازي روبوت", drone_landing_skid: "زلاجة هبوط مسيرة", agricultural_tine: "سن عزاقة", anemometer_cup: "كؤوس مقياس الرياح", mechanical_power_takeoff: "مأخذ قدرة ميكانيكي", hydraulic_hand_pump: "مضخة يدوية هيدروليكية", rotary_lobe_pump: "مضخة فصوص دوارة", mechanical_agitator_shaft: "عمود خلاط ميكانيكي", filter_bag_housing: "بيت كيس ترشيح", rotary_screen: "غربال دوار", conveyor_skirt: "حاجز جانبي للناقل", nip_roller: "بكرة ضغط", electromagnetic_clutch: "قابض كهرومغناطيسي", mechanical_door_interlock: "قفل باب ميكانيكي", lubrication_metering_valve: "صمام قياس تشحيم", float_level_gauge: "مقياس مستوى عوامة", vernier_height_gauge: "مقياس ارتفاع ورني", adjustable_vise: "ملزمة قابلة للضبط", fixture_locator: "محدد موضع قطعة", gas_cylinder_cart: "عربة أسطوانة غاز", overhead_tool_rail: "سكة أدوات علوية", piano_hinge: "مفصلة بيانو", window_lifter_motor: "محرك رافع نافذة", compression_latch: "قفل ضغط", impact_socket: "لقمة صدمات", soft_foot_shim: "صفيحة تصحيح قدم", pipe_anchor_support: "مرتكز تثبيت أنبوب", hydraulic_elbow: "كوع هيدروليكي", servo_hydraulic_valve: "صمام سيرفو هيدروليكي", pneumatic_mini_cylinder: "أسطوانة هوائية صغيرة", vacuum_regulator: "منظم تفريغ", hydraulic_swivel: "مفصل دوار هيدروليكي", pipe_wall_sleeve: "جلبة عبور جدار", machine_bed_extension: "امتداد قاعدة آلة", robot_cable_harness: "حزمة كابلات روبوت", drone_arm_hinge: "مفصلة ذراع مسيرة", pto_guard: "غطاء مأخذ قدرة", wind_turbine_hub: "محور توربين رياح", torque_meter: "مقياس عزم", gear_puller: "ساحب ترس", stamping_die: "قالب كبس", tube_expander: "موسع أنابيب", robot_welding_torch: "شعلة لحام روبوتية", mechanical_depth_stop: "محدد عمق ميكانيكي", centrifugal_fan: "مروحة طرد مركزي", progressive_cavity_pump: "مضخة تجويف متقدم", agitator_shaft: "عمود خلاط", filter_cartridge: "خرطوشة ترشيح", rotary_airlock_valve: "صمام قفل هوائي دوار", conveyor_plow: "محراث تحويل ناقل", feed_roll: "أسطوانة تغذية", centrifugal_governor_weight: "ثقل منظم طرد مركزي", safety_light_curtain_mount: "حامل ستارة ضوئية", automatic_lubricator: "مشحم آلي", sight_level_column: "عمود بيان مستوى", venturi_meter: "مقياس فنتوري", feeler_gauge: "مقياس خلوص", step_block: "كتلة درجات", fixture_base: "قاعدة عدة تثبيت", gas_hose_reel: "بكرة خرطوم غاز", tool_cable_retractor: "ساحب كابل أداة", lift_off_hinge: "مفصلة قابلة للفك", window_regulator_gear: "ترس آلية رفع نافذة", slam_latch: "مزلاج إغلاق تلقائي", breaker_bar: "ذراع فك براغي", bearing_mounting_tool: "أداة تركيب محمل", pipe_variable_support: "دعم متغير الحمل لأنبوب", pneumatic_tee_fitting: "وصلة T هواء", compact_cylinder: "أسطوانة مدمجة", vacuum_breaker: "قاطع تفريغ", fluid_film_bearing: "محمل غشاء مائع", pipe_roller_support: "حامل بكرات أنبوب", machine_tool_changer: "مبدل أدوات آلة", robot_linear_axis: "محور خطي روبوتي", drone_gimbal_mount: "حامل مثبت كاميرا", tractor_drawbar: "قضيب جر جرار", irrigation_valve: "صمام ري", press_ram: "مكبس ضاغط", metal_shear_blade: "شفرة قص معادن", welding_positioner_chuck: "ظرف منصة لحام", fixture_clamp_arm: "ذراع مشبك تثبيت", machine_work_light_mount: "حامل مصباح آلة", rotary_damper: "مخمّد دوراني", hydraulic_pump_drive: "وصلة قيادة مضخة هيدروليكية", pneumatic_air_prep: "وحدة تجهيز هواء", pipe_spring_hanger: "علاقة زنبركية لأنبوب", pipe_support_shoe: "حذاء دعم أنبوب", gearbox_mount: "حامل علبة تروس", engine_mount_bracket: "حامل تثبيت المحرك", gearbox_oil_pump: "مضخة زيت علبة تروس", robot_gripper_finger: "إصبع قابض روبوت", robot_wheel_module: "وحدة عجلة روبوت", marine_propeller: "مروحة سفينة", tractor_pto_clutch: "قابض مأخذ قدرة جرار", wind_turbine_nacelle: "حاضنة توربين رياح", hydraulic_press_ram: "مكبس هيدروليكي", extruder_barrel: "أسطوانة بثق", welding_table_clamp: "مشبك طاولة لحام", pneumatic_tool_balancer: "موازن أداة هوائي", sliding_window_track: "سكة نافذة منزلقة", seat_recliner: "آلية إمالة مقعد", overcenter_latch: "مزلاج تجاوز المركز", ratchet_extension: "امتداد سقاطة", rotor_balance_weight: "ثقل موازنة دوار", pipe_snubber: "مخمّد أنبوب", hydraulic_bulkhead_fitting: "وصلة جدار هيدروليكية", pneumatic_rotary_actuator: "مشغل دوار هوائي", pneumatic_cushion_cylinder: "أسطوانة هوائية مخمدة", bearing_oil_bath: "حوض زيت محمل", shaft_locking_device: "جهاز قفل عمود", lap_joint_flange: "شفة وصلة حرة", pipe_trunnion: "محور ارتكاز أنبوب", machine_chip_breaker: "كاسر رايش", robot_mecanum_drive: "نظام دفع ميكانوم روبوت", drone_foldable_propeller: "مروحة مسيرة قابلة للطي", agricultural_roller: "أسطوانة زراعية", mechanical_load_indicator: "مؤشر حمل ميكانيكي", hydraulic_test_point: "نقطة اختبار هيدروليكية", screw_jack_gearbox: "علبة تروس رافعة لولبية", welding_cable_hanger: "حامل كابل لحام", marine_shaft_seal: "مانع تسرب عمود بحري", seed_meter_drive: "نظام قيادة موزع بذور", hydraulic_hand_valve: "صمام يدوي هيدروليكي", pneumatic_muffler: "كاتم هواء", bearing_end_cover: "غطاء نهاية محمل", orifice_plate: "صفيحة فتحة معايرة", pipe_guide_support: "مرشد أنبوب", machine_way_bellows: "منفاخ حماية مجرى آلة", cnc_tool_pot: "حامل أداة CNC", robot_mobile_platform: "منصة روبوت متنقلة", drone_landing_leg: "ساق هبوط مسيرة", agricultural_disc_harrow: "قرص محراث مسنن", hydraulic_power_pack: "حزمة قدرة هيدروليكية", press_brake_die: "قالب مكبس ثني", welding_torch_holder: "حامل شعلة لحام", air_receiver: "خزان هواء مضغوط", mechanical_float_valve: "صمام عوامة ميكانيكي", flow_orifice_meter: "مقياس تدفق بفتحة", parallel_block: "كتلة توازٍ", pipe_expansion_bellows: "منفاخ تمدد أنبوب", rotary_union: "وصلة دوارة", drone_motor_mount: "حامل محرك مسيرة", wind_turbine_pitch_bearing: "محمل ضبط ريش توربين", mechanical_spring_scale: "ميزان زنبركي ميكانيكي", hydraulic_cylinder_mount: "حامل أسطوانة هيدروليكية", machine_fixture_plate: "لوحة تثبيت آلة", robot_joint_harmonic_drive: "ناقل توافقي لمفصل روبوت", marine_thrust_bearing: "محمل دفع بحري", agricultural_pto_shaft: "عمود قدرة زراعي"
};

// مكونات الكتالوج الموسع: نماذج مرئية قابلة للتحريك وتعديل الأبعاد؛
// لا تُعامل كتحليل إجهاد أو محاكاة تصنيع معتمدة.
var EXTENDED_MECH_TYPES = ["frame", "base_plate", "mounting_bracket", "angle_bracket", "flange", "spacer", "washer", "bolt", "nut", "stud", "threaded_rod", "keyway", "shaft_key", "circlip", "retaining_ring", "bushing", "sleeve_bearing", "thrust_bearing", "pillow_block", "shaft_collar", "splined_shaft", "flexible_shaft", "chain_guide", "belt_guide", "belt_guard", "gear_guard", "shaft_guard", "mechanical_stop", "buffer_stop", "torsion_hinge", "gas_spring", "extension_spring", "compression_spring", "disc_spring", "wave_spring", "rubber_bumper", "vibration_mount", "leveling_foot", "caster_wheel", "track_roller", "idler_roller", "guide_roller", "linear_stop", "drawer_slide", "telescopic_shaft", "universal_bellows", "bellows", "pipe_elbow", "pipe_tee", "pipe_union", "hose", "quick_coupler", "pipe_clamp", "sight_glass", "oil_sump", "grease_nipple", "lubrication_line", "mechanical_counter", "torque_limiter", "overrunning_clutch", "centrifugal_clutch", "brake_drum", "brake_shoe", "brake_band", "flyweight", "balance_weight", "vibration_damper", "torsional_damper", "pendulum_governor", "ratchet_wheel", "index_pin", "detent", "toggle_clamp", "quick_release_pin", "linear_actuator_mount", "hydraulic_hose", "pneumatic_hose", "hydraulic_reservoir", "pneumatic_filter", "pneumatic_lubricator", "air_dryer", "vacuum_ejector", "hydraulic_orbit_motor", "flow_divider", "pressure_reducing_valve", "sequence_valve", "shuttle_valve", "needle_valve", "butterfly_valve", "ball_valve", "gate_valve", "pneumatic_gripper", "rotary_actuator", "linear_slide", "cross_slide", "machine_table", "machine_column", "machine_bed", "tailstock", "chuck", "collet", "vise_jaw", "angle_plate", "fixture_plate", "drill_press", "bandsaw", "grinder", "milling_table", "cnc_axis", "linear_motor", "rotary_encoder", "limit_bumper", "safety_cover", "guard_door", "interlock_switch", "mechanical_fuse", "shear_pin", "lifting_eye", "shackle", "pulley_block", "cable_drum", "wire_rope", "cable_tensioner", "screw_jack", "worm_jack", "chain_tensioner", "track_link", "track_sprocket", "rubber_track", "wheel_hub", "axle", "stub_axle", "kingpin", "tie_rod", "steering_rack", "steering_pinion", "suspension_arm", "control_arm", "ball_joint", "rod_end_bearing", "rubber_bush", "stabilizer_bar", "suspension_spring", "damper_mount", "engine_mount", "gear_selector", "shift_fork", "synchromesh", "planet_carrier", "sun_gear", "ring_gear", "planet_gear", "bevel_pinion", "crown_gear", "hypoid_gear", "spur_gear", "double_helical_gear", "gear_train", "gear_pinion", "friction_disc", "clutch_plate", "pressure_plate", "release_bearing", "one_way_bearing", "needle_bearing", "roller_bearing", "spherical_bearing", "bearing_seal", "shaft_encoder", "torque_sensor", "force_sensor", "vibration_sensor", "rpm_sensor", "pressure_transducer", "flow_sensor", "oil_level_sensor", "temperature_probe", "mechanical_thermostat", "centrifugal_pump", "gear_pump", "piston_pump", "diaphragm_pump", "peristaltic_pump", "hydraulic_filter_housing", "oil_separator", "air_oil_separator", "cooling_fan_shroud", "impeller", "volute_casing", "diffuser", "water_turbine_runner", "steam_turbine_stage", "gas_turbine_compressor", "exhaust_pipe", "intake_manifold", "throttle_body", "flywheel_ring_gear", "timing_belt", "timing_chain", "valve_spring", "rocker_arm", "pushrod", "tappet", "engine_block", "oil_filter", "fuel_pump", "water_jacket", "radiator_fan", "thermostatic_valve", "heat_sink", "hex_bolt", "socket_head_bolt", "countersunk_screw", "set_screw", "shoulder_bolt", "eye_bolt", "wing_nut", "lock_nut", "castle_nut", "rivet", "blind_rivet", "dowel_pin", "taper_pin", "roll_pin", "clevis_pin", "shim_plate", "wear_plate", "gusset_plate", "stiffener", "support_column", "i_beam", "t_slot_extrusion", "profile_connector", "corner_connector", "anti_vibration_mount", "shock_mount", "angular_contact_bearing", "tapered_roller_bearing", "crossed_roller_bearing", "linear_guide_carriage", "linear_guide_block", "bearing_housing", "split_bearing_housing", "bearing_locknut", "oil_seal", "labyrinth_seal", "o_ring", "quad_ring", "packing_gland", "flange_gasket", "hollow_shaft", "stepped_shaft", "eccentric_shaft", "splined_hub", "taper_lock_bush", "shaft_adapter", "jaw_coupling", "grid_coupling", "oldham_coupling", "bellows_coupling", "disc_pack_coupling", "chain_coupling", "gear_coupling", "fluid_coupling", "drive_shaft", "propeller_shaft", "half_shaft", "brake_disc", "brake_master_cylinder", "brake_pedal", "parking_brake", "clutch_fork", "gearbox_housing", "transfer_case", "reduction_gearbox", "speed_increaser", "cycloidal_reducer", "harmonic_drive", "idler_gear", "gear_segment", "gear_housing", "roller_chain", "leaf_chain", "silent_chain", "chain_master_link", "v_belt", "timing_pulley", "rope_pulley", "snatch_block", "cable_sheave", "belt_scraper", "conveyor_roller", "conveyor_drive_drum", "conveyor_tail_drum", "screw_conveyor", "bucket_elevator", "vibratory_feeder", "rotary_feeder", "ball_transfer_unit", "rotary_indexer", "barrel_cam", "face_cam", "valve_seat", "valve_guide", "engine_crankcase", "oil_pickup_tube", "piston_pin", "connecting_rod_bearing", "harmonic_balancer", "turbocharger_turbine", "turbocharger_compressor", "wastegate", "intercooler", "exhaust_flex_pipe", "radiator_core", "expansion_tank", "hydraulic_piston_accumulator", "bladder_accumulator", "hydraulic_circuit_block", "hydraulic_quick_disconnect", "counterbalance_valve", "load_holding_valve", "telescopic_hydraulic_cylinder", "double_rod_cylinder", "rodless_cylinder", "air_motor", "vane_air_motor", "vacuum_generator", "vacuum_cup_mount", "air_bearing", "hydrostatic_bearing", "magnetic_bearing", "tilting_pad_bearing", "bearing_oil_ring", "shaft_grounding_ring", "keyless_locking_assembly", "shrink_disc", "hydraulic_mounting_nut", "blind_flange", "weld_neck_flange", "orifice_flange", "spectacle_blind", "grooved_coupling", "pipe_dismantling_joint", "pipe_repair_clamp", "expansion_loop", "spring_hanger", "constant_load_hanger", "water_hammer_arrestor", "pipe_rack", "machine_door", "telescopic_guard", "chip_tray", "coolant_nozzle", "machine_leveling_wedge", "foundation_bolt", "lathe_chuck_jaw", "three_jaw_chuck", "four_jaw_chuck", "tool_post", "tailstock_quill", "milling_spindle", "tool_changer_arm", "tool_magazine", "dovetail_slide", "cable_carrier", "slip_ring", "mechanical_limit_stop", "overtravel_stop", "safety_edge", "overspeed_trip", "mechanical_timer", "roller_limit_switch", "lifting_spreader", "chain_sling", "turnbuckle", "hand_winch", "electric_hoist", "lever_hoist", "scissor_platform", "hydraulic_lift_table", "forklift_fork", "robot_elbow_joint", "robot_shoulder_joint", "robot_wrist_joint", "robot_tool_changer", "robot_vacuum_gripper", "robot_omni_wheel", "robot_mecanum_wheel", "drone_landing_gear", "drone_foldable_arm", "marine_rudder", "anchor_windlass", "pto_shaft", "plow_share", "seed_drill_meter", "solar_tracker_drive", "wind_turbine_blade", "electromagnetic_brake", "eddy_current_brake", "mechanical_odometer", "torque_wrench", "bearing_puller", "arbor_press", "hydraulic_press_frame", "die_set", "extruder_screw", "rolling_mill_roll", "wire_straightener", "welding_positioner", "welding_fixture", "modular_fixture_block", "machine_probe", "tool_length_probe", "face_mill", "end_mill", "thread_mill", "grinding_dresser", "bandsaw_wheel", "dust_extraction_hood", "cyclone_separator", "centrifugal_compressor", "screw_compressor", "roots_blower", "submersible_pump", "mechanical_agitator", "agitator_impeller", "filter_press_plate", "vibrating_screen", "rotary_airlock", "conveyor_belt_cleaner", "conveyor_scale", "industrial_wheel", "polyurethane_roller", "hydraulic_tensioner", "pneumatic_clutch", "mechanical_speed_limiter", "safety_rope_pull_switch", "grease_gun", "automatic_grease_pump", "bearing_temperature_sensor", "dial_indicator", "vernier_caliper", "micrometer", "surface_plate", "machine_vise", "toe_clamp", "t_slot_nut", "locating_pin", "adjustable_support", "welding_table", "gas_regulator", "hose_reel", "tool_balancer", "articulated_support_arm", "folding_support_leg", "friction_hinge", "door_closer", "sliding_door_track", "window_regulator", "seat_adjuster", "magnetic_catch", "toggle_clamp_handle", "pipe_wrench", "torque_multiplier", "induction_bearing_heater", "shaft_alignment_tool", "pulley_alignment_tool", "machine_foundation", "chemical_anchor", "leveling_screw", "thermal_expansion_slide", "pipe_spring_support", "hydraulic_adapter", "pneumatic_push_in_fitting", "camlock_coupling", "three_way_valve", "proportional_valve", "pneumatic_guided_cylinder", "pneumatic_rodless_cylinder", "vacuum_filter", "journal_bearing", "thrust_pad_bearing", "bearing_cooling_jacket", "shaft_locking_key", "withdrawal_sleeve", "threaded_flange", "pipe_reducer", "pipe_hanger", "pipe_seismic_brace", "pipe_insulation_shield", "pipe_manifold", "pipe_header", "machine_scraper", "quick_change_toolpost", "ballscrew_nut", "robot_mobile_base", "robot_energy_chain", "drone_propeller_guard", "waterjet_impeller", "tractor_three_point_hitch", "irrigation_sprinkler", "mechanical_tachometer", "hydraulic_pullers", "press_brake_punch", "tube_bender_die", "weld_fume_extractor", "air_blow_gun", "mechanical_float", "bourdon_tube_gauge", "height_gauge", "gauge_block", "support_jack", "pneumatic_toggle_clamp", "bearing_separator", "laser_alignment_bracket", "pipe_expansion_joint", "hydraulic_rotary_union", "pneumatic_logic_valve", "foil_air_bearing", "keyless_locking_device", "flange_adapter", "pipe_saddle", "machine_way_cover", "tool_changer_carousel", "rotary_table_drive", "hydraulic_power_unit", "pneumatic_power_unit", "centrifugal_separator", "air_receiver_drain", "pressure_vessel_shell", "spring_safety_valve", "pump_baseplate", "pump_wear_ring", "compressor_aftercooler", "mixing_paddle", "screen_mesh", "silo_slide_gate", "conveyor_impact_bed", "idler_stand", "automatic_chain_tensioner", "overspeed_governor", "emergency_pull_cord", "oil_sampling_valve", "mechanical_level_switch", "differential_pressure_gauge", "spring_scale", "height_micrometer", "rotary_vise", "diamond_pin", "fixture_tower", "welding_rotator", "flashback_arrestor", "balancer_reel", "torque_hinge", "sliding_door_roller", "seat_rail", "quarter_turn_latch", "chain_wrench", "bearing_heater", "vibration_isolator_spring", "expansion_anchor", "pneumatic_elbow_fitting", "dry_break_coupling", "four_way_valve", "guided_cylinder", "vacuum_reservoir", "adapter_sleeve", "slip_on_flange", "pipe_drain_point", "tailstock_center", "linear_scale", "robot_tool_flange", "marine_steering_linkage", "agricultural_coulter", "wind_vane", "mechanical_force_gauge", "arbor_press_frame", "wire_drawing_die", "welding_rotator_roller", "vacuum_workholding", "tool_break_sensor", "industrial_fan", "screw_pump", "static_mixer", "bucket_wheel", "conveyor_hopper", "rubber_roller", "spring_loaded_idler", "mechanical_pressure_switch", "mechanical_thermometer", "thread_pitch_gauge", "modular_vise", "workholding_v_block", "robot_parallel_gripper", "drone_landing_skid", "agricultural_tine", "anemometer_cup", "mechanical_power_takeoff", "hydraulic_hand_pump", "rotary_lobe_pump", "mechanical_agitator_shaft", "filter_bag_housing", "rotary_screen", "conveyor_skirt", "nip_roller", "electromagnetic_clutch", "mechanical_door_interlock", "lubrication_metering_valve", "float_level_gauge", "vernier_height_gauge", "adjustable_vise", "fixture_locator", "gas_cylinder_cart", "overhead_tool_rail", "piano_hinge", "window_lifter_motor", "compression_latch", "impact_socket", "soft_foot_shim", "pipe_anchor_support", "hydraulic_elbow", "servo_hydraulic_valve", "pneumatic_mini_cylinder", "vacuum_regulator", "hydraulic_swivel", "pipe_wall_sleeve", "machine_bed_extension", "robot_cable_harness", "drone_arm_hinge", "pto_guard", "wind_turbine_hub", "torque_meter", "gear_puller", "stamping_die", "tube_expander", "robot_welding_torch", "mechanical_depth_stop", "centrifugal_fan", "progressive_cavity_pump", "agitator_shaft", "filter_cartridge", "rotary_airlock_valve", "conveyor_plow", "feed_roll", "centrifugal_governor_weight", "safety_light_curtain_mount", "automatic_lubricator", "sight_level_column", "venturi_meter", "feeler_gauge", "step_block", "fixture_base", "gas_hose_reel", "tool_cable_retractor", "lift_off_hinge", "window_regulator_gear", "slam_latch", "breaker_bar", "bearing_mounting_tool", "pipe_variable_support", "pneumatic_tee_fitting", "compact_cylinder", "vacuum_breaker", "fluid_film_bearing", "pipe_roller_support", "machine_tool_changer", "robot_linear_axis", "drone_gimbal_mount", "tractor_drawbar", "irrigation_valve", "press_ram", "metal_shear_blade", "welding_positioner_chuck", "fixture_clamp_arm", "machine_work_light_mount", "rotary_damper", "hydraulic_pump_drive", "pneumatic_air_prep", "pipe_spring_hanger", "pipe_support_shoe", "gearbox_mount", "engine_mount_bracket", "gearbox_oil_pump", "robot_gripper_finger", "robot_wheel_module", "marine_propeller", "tractor_pto_clutch", "wind_turbine_nacelle", "hydraulic_press_ram", "extruder_barrel", "welding_table_clamp", "pneumatic_tool_balancer", "sliding_window_track", "seat_recliner", "overcenter_latch", "ratchet_extension", "rotor_balance_weight", "pipe_snubber", "hydraulic_bulkhead_fitting", "pneumatic_rotary_actuator", "pneumatic_cushion_cylinder", "bearing_oil_bath", "shaft_locking_device", "lap_joint_flange", "pipe_trunnion", "machine_chip_breaker", "robot_mecanum_drive", "drone_foldable_propeller", "agricultural_roller", "mechanical_load_indicator", "hydraulic_test_point", "screw_jack_gearbox", "welding_cable_hanger", "marine_shaft_seal", "seed_meter_drive", "hydraulic_hand_valve", "pneumatic_muffler", "bearing_end_cover", "orifice_plate", "pipe_guide_support", "machine_way_bellows", "cnc_tool_pot", "robot_mobile_platform", "drone_landing_leg", "agricultural_disc_harrow", "hydraulic_power_pack", "press_brake_die", "welding_torch_holder", "air_receiver", "mechanical_float_valve", "flow_orifice_meter", "parallel_block", "pipe_expansion_bellows", "rotary_union", "drone_motor_mount", "wind_turbine_pitch_bearing", "mechanical_spring_scale", "hydraulic_cylinder_mount", "machine_fixture_plate", "robot_joint_harmonic_drive", "marine_thrust_bearing", "agricultural_pto_shaft"];
var TOGGLES = {
  actuator: ["⏸ إيقاف المشغل", "▶ تشغيل المشغل"],
  robot_arm: ["⏸ إيقاف الحركة", "▶ تشغيل الحركة"],
  gripper: ["⏸ إيقاف الحركة التلقائية", "▶ تشغيل الحركة التلقائية"],
  pressure_gauge: ["🔄 تلقائي (اضغط لليدوي)", "✋ يدوي (اضغط للتلقائي)"]
};
var cv = document.getElementById("cv"), ctx = cv.getContext("2d");
var props = document.getElementById("props"), pFields = document.getElementById("pFields");

'''

ROBOT_PHYSICS_JS = r'''
/* Core mechanics: classic script shares simulator global scene state. */
function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }

function num(v, d, a, b) { v = parseFloat(v); return isFinite(v) ? clamp(v, a, b) : d; }

function isMotor(b) { return b.type === "motor" || b.type === "dc_motor"; }

function isDrivenRotor(b) { return ["shaft","fan","hydraulic_motor","vibration_motor","drill","lathe","compressor","chain_sprocket","idler"].indexOf(b.type) >= 0; }

function isRot(b) {
  return b.type === "motor" || b.type === "dc_motor" || b.type === "gear" || b.type === "pulley" ||
         b.type === "worm" || b.type === "bevel" || b.type === "flywheel" || isDrivenRotor(b);
}

function isCircBody(b) { return b.type === "ball" || b.type === "wheel" || isRot(b); }

function isRoll(b) { return b.type === "ball" || b.type === "wheel"; }

function isBelt(b) { return b.type === "belt" || b.type === "chain"; }

function isLinkT(t) { return t === "rod" || t === "belt" || t === "chain"; }

function isLink(b) { return isLinkT(b.type); }

function beltHost(h) { return isRot(h) && h.type !== "worm"; }

function teethOf(r) { return Math.max(6, Math.round(r / 3.3)); }

function pistonLink(b) {
  var p = null, bd = LINK_R, i, o, d;
  for (i = 0; i < bodies.length; i++) {
    o = bodies[i];
    if (o.type !== "pump") continue;
    d = dist(b.x, b.y, o.x, o.y);
    if (d <= bd) { bd = d; p = o; }
  }
  if (!p) return { p: null, blocked: false };
  var blocked = false;
  for (i = 0; i < bodies.length; i++) {
    o = bodies[i];
    if (o.type === "valve" && !o.state && segDist(o.x, o.y, p.x, p.y, b.x, b.y) < o.size + 14) { blocked = true; break; }
  }
  return { p: p, blocked: blocked };
}

function camPushPt(b, kx, ky, kox, koy) {
  for (var i = 0; i < bodies.length; i++) {
    var c = bodies[i];
    if (c.type !== "cam") continue;
    var dx = b[kx] - c.x, dy = b[ky] - c.y;
    var ca = c.size + c.ecc, cb = c.size;
    if (Math.abs(dx) > ca || Math.abs(dy) > ca) continue;
    var s = Math.sin(c.angle), co = Math.cos(c.angle);
    var qa = s * s / (ca * ca) + co * co / (cb * cb);
    var qb = 2 * dx * s * co * (1 / (ca * ca) - 1 / (cb * cb));
    var qc = dx * dx * (co * co / (ca * ca) + s * s / (cb * cb)) - 1;
    var D = qb * qb - 4 * qa * qc;
    if (D < 0) continue;
    var sq = Math.sqrt(D), top = (-qb - sq) / (2 * qa), bot = (-qb + sq) / (2 * qa);
    if (dy > top && dy <= (top + bot) / 2) { b[ky] = c.y + top - 0.5; b[koy] = b[ky]; }
  }
}

function camPushSlider(s) {
  for (var i = 0; i < bodies.length; i++) {
    var c = bodies[i];
    if (c.type !== "cam") continue;
    var dy = s.y - c.y, ca = c.size + c.ecc, cb = c.size;
    if (Math.abs(dy) >= ca) continue;
    var sn = Math.sin(c.angle), co = Math.cos(c.angle);
    var A = co * co / (ca * ca) + sn * sn / (cb * cb);
    var B = 2 * dy * sn * co * (1 / (ca * ca) - 1 / (cb * cb));
    var C = dy * dy * (sn * sn / (ca * ca) + co * co / (cb * cb)) - 1;
    var D = B * B - 4 * A * C;
    if (D <= 0) continue;
    var sq = Math.sqrt(D), xl = c.x + (-B - sq) / (2 * A), xr = c.x + (-B + sq) / (2 * A);
    if (s.x >= c.x) { if (s.x - s.size < xr) { s.x = xr + s.size; s.vx = 0; } }
    else { if (s.x + s.size > xl) { s.x = xl - s.size; s.vx = 0; } }
  }
}

function dist(x1, y1, x2, y2) { var dx = x2 - x1, dy = y2 - y1; return Math.sqrt(dx * dx + dy * dy); }

function actLen(o) { return o.rest + (o.len - o.rest) * clamp(o.val, 0, 1); }

function actTip(o) {
  var a = o.deg * Math.PI / 180, L = actLen(o);
  return { x: o.x + Math.cos(a) * L, y: o.y + Math.sin(a) * L };
}

function pistonTip(o) {
  var pv = clamp(o.val, 0, 1), X = (-o.len / 2 + 6 + (o.len - 12) * pv) + o.len;
  return (o.ori >= 0.5) ? { x: o.x, y: o.y - X } : { x: o.x + X, y: o.y };
}

function meshing(a, c) { return dist(a.x, a.y, c.x, c.y) < a.size + c.size + MESH_GAP; }

function rackMesh(g, r) {
  if (!isRot(g)) return false;
  var d = (r.y - 11) - g.y;
  return Math.abs(d - g.size) < MESH_GAP && Math.abs(g.x - r.x) <= r.len / 2;
}

function transfer(a, c) {
  // قابض موضوع بين مركزي عنصرين: عند فصله يمنع انتقال الحركة بينهما.
  if (a.type !== "rack" && c.type !== "rack") {
    var mx = (a.x + c.x) / 2, my = (a.y + c.y) / 2;
    for (var ci = 0; ci < bodies.length; ci++) {
      var cl = bodies[ci];
      if (cl.type === "clutch" && !cl.state && dist(cl.x, cl.y, mx, my) < cl.size + 12) return false;
    }
  }
  if (a.type === "rack") {
    if (c.type === "rack" || !rackMesh(c, a)) return false;
    c.w = -a.vx / c.size; return true;
  }
  if (c.type === "rack") {
    if (!rackMesh(a, c)) return false;
    c.vx = -a.w * a.size; return true;
  }
  if (!meshing(a, c)) return false;
  if (c.type === "worm") {                       // الدودي ذاتي القفل: لا يُدار إلا من محرك
    if (!isMotor(a)) return false;
    c.w = -a.w * a.size / c.size; return true;
  }
  if (a.type === "worm") { c.w = -a.w / teethOf(c.size); return true; }     // نسبة 1 : عدد الأسنان
  if (a.type === "bevel" && c.type === "bevel") { c.w = a.w * a.size / c.size; return true; }   // محوران متعامدان
  c.w = -a.w * a.size / c.size; return true;
}

function circ(b) {
  if (b.type === "spring") return { o: b, x: "bx", y: "by", vx: "bvx", vy: "bvy", r: BOB_R, im: isDragging(b, "bob") ? 0 : 1 };
  return { o: b, x: "x", y: "y", vx: "vx", vy: "vy", r: b.size, im: (b.fixed || isDragging(b, "main")) ? 0 : 1 };
}

function isDragging(b, part) { return drag && drag.b === b && drag.part === part; }

function stepCircle(b, dt) {
  var roll = isRoll(b);
  var e = b.type === "wheel" ? E_WHEEL : (b.type === "ball" ? E_BALL : 0.2);
  b.vy += G * dt;
  b.vx *= (1 - 0.1 * dt);
  b.x += b.vx * dt; b.y += b.vy * dt;
  var floorY = H - GROUND - b.size;
  if (b.y > floorY) {
    var vin = Math.abs(b.vy);
    b.y = floorY; b.vy = -b.vy * e;
    if (Math.abs(b.vy) < 25) b.vy = 0;
    var N = vin + Math.abs(b.vy);                  // الدفع العمودي
    if (roll) {
      // قيد التدحرج بدون انزلاق: slip = vx - w*r ، قرص متجانس (I = m r²/2)
      var slip = b.vx - b.w * b.size;
      var J = clamp(-slip / 3, -MU * N, MU * N);
      b.vx += J; b.w += -2 * J / b.size;
      var damp = 1 - ROLL_RES * dt;                // مقاومة تدحرج تجعلها تستقر
      b.vx *= damp; b.w *= damp;
      if (Math.abs(b.vx) < 2 && Math.abs(b.w * b.size) < 2) { b.vx = 0; b.w = 0; }
    } else {
      b.vx *= (1 - 6 * dt);                        // انزلاق
    }
  }
  if (b.x - b.size < 0) { b.x = b.size; b.vx = -b.vx * e; }
  if (b.x + b.size > W) { b.x = W - b.size; b.vx = -b.vx * e; }
  beamHit(b, e, roll, dt);
  if (roll) b.angle += b.w * dt;
}

function beamHit(b, e, roll, dt) {
  for (var i = 0; i < bodies.length; i++) {
    var m = bodies[i];
    if (m.type !== "beam") continue;
    var hw = m.len / 2, hh = m.size / 2;
    var cx = clamp(b.x, m.x - hw, m.x + hw), cy = clamp(b.y, m.y - hh, m.y + hh);
    var dx = b.x - cx, dy = b.y - cy, d = Math.sqrt(dx * dx + dy * dy);
    if (d >= b.size) continue;
    var nx, ny;
    if (d < 0.001) { nx = 0; ny = -1; b.y = m.y - hh - b.size; }      // المركز داخل العارضة: ادفعها للأعلى
    else { nx = dx / d; ny = dy / d; b.x += nx * (b.size - d); b.y += ny * (b.size - d); }
    var vn = b.vx * nx + b.vy * ny;
    if (vn < 0) {
      b.vx -= (1 + e) * vn * nx; b.vy -= (1 + e) * vn * ny;
      if (ny < -0.5 && Math.abs(b.vy) < 25) b.vy = 0;
      if (ny < -0.5) {
        if (roll) {
          var N = -vn * (1 + e), slip = b.vx - b.w * b.size;
          var J = clamp(-slip / 3, -MU * N, MU * N);
          b.vx += J; b.w += -2 * J / b.size;
          var damp = 1 - ROLL_RES * dt;
          b.vx *= damp; b.w *= damp;
          if (Math.abs(b.vx) < 2 && Math.abs(b.w * b.size) < 2) { b.vx = 0; b.w = 0; }
        } else {
          b.vx *= (1 - 6 * dt);
        }
      }
    }
  }
}

function stepWeight(b, dt) {
  var s = b.size;
  if (b.fixed || isDragging(b, "main")) { b.vx = 0; b.vy = 0; return; }
  b.vy += G * dt;
  b.vx *= (1 - 4 * dt);
  b.x += b.vx * dt; b.y += b.vy * dt;
  var fy = H - GROUND - s;
  if (b.y > fy) { b.y = fy; b.vy = 0; b.vx *= (1 - 8 * dt); }
  b.x = clamp(b.x, s, W - s);
  for (var i = 0; i < bodies.length; i++) {
    var m = bodies[i], hw, hh;
    if (m === b) continue;
    if (m.type === "beam") { hw = m.len / 2; hh = m.size / 2; }
    else if (m.type === "rack") { hw = m.len / 2; hh = 7; }
    else if (m.type === "weight") { hw = m.size; hh = m.size; }
    else continue;
    var ox = hw + s - Math.abs(b.x - m.x), oy = hh + s - Math.abs(b.y - m.y);
    if (ox <= 0 || oy <= 0) continue;
    if (oy < ox) {
      if (b.y < m.y) { b.y -= oy; if (b.vy > 0) b.vy = 0; }
      else { b.y += oy; if (b.vy < 0) b.vy = 0; }
    } else {
      b.x += (b.x < m.x) ? -ox : ox; b.vx = 0;
    }
  }
}

function drivenByRod(s) {
  for (var i = 0; i < bodies.length; i++) {
    var r = bodies[i];
    if (r.type === "rod" && ((r.at && r.at.id === s.id) || (r.bt && r.bt.id === s.id))) return true;
  }
  return false;
}

function pusherTips() {
  var tips = [];
  for (var i = 0; i < bodies.length; i++) {
    var o = bodies[i];
    if (o.type === "actuator") tips.push(actTip(o));
    else if (o.type === "piston" && o.ori < 0.5) tips.push(pistonTip(o));
  }
  return tips;
}

function stepSlider(b, dt) {
  var lo = b.bx - b.len / 2 + b.size, hi = b.bx + b.len / 2 - b.size;
  if (lo > hi) { lo = b.bx; hi = b.bx; }
  if (isDragging(b, "main")) { b.vx = 0; return; }
  if (drivenByRod(b)) { b.vx = 0; }
  else {
    if (b.k > 0) b.vx += -b.k * (b.x - b.ox) * dt;
    b.vx *= (1 - 4 * dt);
    b.x += b.vx * dt;
  }
  var tips = pusherTips(), i, p;
  for (i = 0; i < tips.length; i++) {
    p = tips[i];
    if (Math.abs(p.y - b.y) > 11) continue;
    if (p.x > b.x - b.size && p.x < b.x) { b.x = p.x + b.size; b.vx = 0; }
    else if (p.x >= b.x && p.x < b.x + b.size) { b.x = p.x - b.size; b.vx = 0; }
  }
  camPushSlider(b);
  b.x = clamp(b.x, lo, hi);
}

function boxHit(sx, sy, sr, mx, my, hw, hh) {
  var cx = clamp(sx, mx - hw, mx + hw), cy = clamp(sy, my - hh, my + hh);
  return dist(sx, sy, cx, cy) < sr;
}

function touches(sw, o) {
  var sx = sw.x, sy = sw.y, sr = sw.size, t = o.type, tp;
  if (isCircBody(o)) return dist(sx, sy, o.x, o.y) < o.size + sr;
  if (t === "weight") return boxHit(sx, sy, sr, o.x, o.y, o.size, o.size);
  if (t === "rack") return boxHit(sx, sy, sr, o.x, o.y - 4, o.len / 2, 11);
  if (t === "slider") return boxHit(sx, sy, sr, o.x, o.y, o.size, 11);
  if (t === "spring") return dist(sx, sy, o.bx, o.by) < BOB_R + sr;
  if (t === "pendulum") return dist(sx, sy, o.x + Math.sin(o.th) * o.len, o.y + Math.cos(o.th) * o.len) < 15 + sr;
  if (t === "rod") return segDist(sx, sy, o.x, o.y, o.ex, o.ey) < sr + 5;
  if (t === "actuator") { tp = actTip(o); return dist(sx, sy, tp.x, tp.y) < sr + 5; }
  if (t === "piston") { tp = pistonTip(o); return dist(sx, sy, tp.x, tp.y) < sr + 4; }
  if (t === "crank") return dist(sx, sy, o.x + Math.cos(o.angle) * o.len, o.y + Math.sin(o.angle) * o.len) < sr + 6;
  if (t === "cam") {
    var dx = sx - o.x, dy = sy - o.y, cs = Math.cos(o.angle), sn = Math.sin(o.angle);
    var lx = dx * cs + dy * sn, ly = -dx * sn + dy * cs;
    var ea = o.size + o.ecc + sr, eb = o.size + sr;
    return (lx * lx) / (ea * ea) + (ly * ly) / (eb * eb) < 1;
  }
  return false;
}

function findBody(id) {
  for (var i = 0; i < bodies.length; i++) { if (bodies[i].id === id) return bodies[i]; }
  return null;
}

function pinPos(b, end) {
  var at = (end === "a") ? b.at : b.bt;
  if (!at) return null;
  var h = findBody(at.id);
  if (!h) { if (end === "a") b.at = null; else b.bt = null; return null; }
  var ang = h.angle + at.a;
  var pd = (h.type === "crank") ? h.len : at.d;
  return { x: h.x + Math.cos(ang) * pd, y: h.y + Math.sin(ang) * pd };
}

function slHost(b, end) {
  var at = (end === "a") ? b.at : b.bt;
  if (!at) return null;
  var h = findBody(at.id);
  return (h && h.type === "slider") ? h : null;
}

function slideTo(s, p, L) {
  var dy = s.y - p.y;
  if (Math.abs(dy) >= L) return;
  var dx = Math.sqrt(L * L - dy * dy), x1 = p.x + dx, x2 = p.x - dx;
  var nx = (Math.abs(x1 - s.x) <= Math.abs(x2 - s.x)) ? x1 : x2;
  var lo = s.bx - s.len / 2 + s.size, hi = s.bx + s.len / 2 - s.size;
  if (lo > hi) { lo = s.bx; hi = s.bx; }
  s.x = clamp(nx, lo, hi); s.vx = 0;
}

function refreshLen(b) {
  if (b.type !== "rod" || !b.at || !b.bt) return;
  var pa = pinPos(b, "a"), pb = pinPos(b, "b");
  if (pa && pb) b.len = clamp(dist(pa.x, pa.y, pb.x, pb.y), 10, 500);
}

function stepRod(b, dt) {
  var pa = pinPos(b, "a"), pb = pinPos(b, "b");
  var sa = slHost(b, "a"), sb = slHost(b, "b"), drv = false;
  if (sb && !sa && pa) { slideTo(sb, pa, b.len); drv = true; }
  else if (sa && !sb && pb) { slideTo(sa, pb, b.len); drv = true; }
  if (drv) { pa = pinPos(b, "a"); pb = pinPos(b, "b"); }
  var dA = isDragging(b, "a") || isDragging(b, "mid"), dB = isDragging(b, "b") || isDragging(b, "mid");
  var free = b.fixed ? 0 : 1;
  var imA = (pa || dA) ? 0 : free, imB = (pb || dB) ? 0 : free;
  var g2 = G * dt * dt, vx, vy;
  if (pa) { b.ox = b.x; b.oy = b.y; b.x = pa.x; b.y = pa.y; }
  if (pb) { b.eox = b.ex; b.eoy = b.ey; b.ex = pb.x; b.ey = pb.y; }
  if (dA) { b.ox = b.x; b.oy = b.y; }
  if (dB) { b.eox = b.ex; b.eoy = b.ey; }
  if (imA) { vx = (b.x - b.ox) * 0.995; vy = (b.y - b.oy) * 0.995; b.ox = b.x; b.oy = b.y; b.x += vx; b.y += vy + g2; }
  if (imB) { vx = (b.ex - b.eox) * 0.995; vy = (b.ey - b.eoy) * 0.995; b.eox = b.ex; b.eoy = b.ey; b.ex += vx; b.ey += vy + g2; }
  if ((pa || dA) && (pb || dB)) {
    if (!drv) b.len = clamp(dist(b.x, b.y, b.ex, b.ey), 10, 500);   // طرفان مثبتان: الطول يتبع المسافة
    return;
  }
  var floorY = H - GROUND - 4;
  for (var k = 0; k < 6; k++) {
    var dx = b.ex - b.x, dy = b.ey - b.y, d = Math.sqrt(dx * dx + dy * dy) || 0.001;
    var diff = (d - b.len) / d, tot = imA + imB;
    if (!tot) break;
    b.x += dx * diff * imA / tot; b.y += dy * diff * imA / tot;
    b.ex -= dx * diff * imB / tot; b.ey -= dy * diff * imB / tot;
    if (imA) {
      if (b.y > floorY) { b.y = floorY; b.ox = b.x - (b.x - b.ox) * 0.9; b.oy = b.y; }
      b.x = clamp(b.x, 0, W);
      camPushPt(b, "x", "y", "ox", "oy");
    }
    if (imB) {
      if (b.ey > floorY) { b.ey = floorY; b.eox = b.ex - (b.ex - b.eox) * 0.9; b.eoy = b.ey; }
      b.ex = clamp(b.ex, 0, W);
      camPushPt(b, "ex", "ey", "eox", "eoy");
    }
  }
}

function stepBelt(b) {
  var pa = pinPos(b, "a"), pb = pinPos(b, "b");
  if (pa) { b.x = pa.x; b.y = pa.y; }
  if (pb) { b.ex = pb.x; b.ey = pb.y; }
}

function beltR(h) { return h.size + (h.type === "gear" ? 6 : 2); }

function setRodLen(b, v) {
  var dx = b.ex - b.x, dy = b.ey - b.y, d = Math.sqrt(dx * dx + dy * dy) || 1;
  b.len = v;
  if (!b.bt) { b.ex = b.x + dx / d * v; b.ey = b.y + dy / d * v; b.eox = b.ex; b.eoy = b.ey; }
  else if (!b.at) { b.x = b.ex - dx / d * v; b.y = b.ey - dy / d * v; b.ox = b.x; b.oy = b.y; }
}

function tryAttach(b, end) {
  var px = (end === "a") ? b.x : b.ex, py = (end === "a") ? b.y : b.ey;
  var best = null, bd = 1e9, belt = isBelt(b);
  for (var i = 0; i < bodies.length; i++) {
    var h = bodies[i];
    if (belt ? !beltHost(h) : !(isRot(h) || h.type === "wheel" || h.type === "crank" || h.type === "anchor" || h.type === "slider")) continue;
    var d, reach;
    if (h.type === "crank") { d = dist(px, py, h.x + Math.cos(h.angle) * h.len, h.y + Math.sin(h.angle) * h.len); reach = 16; }
    else { d = dist(px, py, h.x, h.y); reach = h.size + 10; }
    if (d <= reach && d < bd) { bd = d; best = h; }
  }
  if (!best) return;
  if (best.type === "crank") {                       // يُربط الذراع بمسمار المرفق
    var cat = { id: best.id, d: best.len, a: 0 };
    if (end === "a") b.at = cat; else b.bt = cat;
    return;
  }
  if (best.type === "anchor" || best.type === "slider") {   // يُربط بمركز المسمار/المنزلق
    var sat = { id: best.id, d: 0, a: 0 };
    if (end === "a") b.at = sat; else b.bt = sat;
    return;
  }
  var at = belt ? { id: best.id, d: 0, a: 0 }          // الحزام/السلسلة يُربط بمركز العنصر
                : { id: best.id, d: bd, a: Math.atan2(py - best.y, px - best.x) - best.angle };
  if (end === "a") b.at = at; else b.bt = at;
}

function step(dt) {
  var i, j, b, a, c, q = [], nodes = [];

  // 1) انتقال الحركة: المحرك → تروس/بكرات → جريدة
  for (i = 0; i < bodies.length; i++) {
    b = bodies[i];
    if (isRot(b) || b.type === "rack") { b.seen = false; nodes.push(b); }
  }
  for (i = 0; i < nodes.length; i++) {
    if (isMotor(nodes[i])) { nodes[i].seen = true; nodes[i].w = nodes[i].rpm * 2 * Math.PI / 60; q.push(nodes[i]); }
  }
  var belts = [];
  for (i = 0; i < bodies.length; i++) {
    b = bodies[i];
    if (isBelt(b) && b.at && b.bt) {
      a = findBody(b.at.id); c = findBody(b.bt.id);
      if (a && c && a !== c && isRot(a) && isRot(c)) belts.push([a, c]);
    }
  }
  while (q.length) {
    a = q.shift();
    // الحدافة: تتسارع ببطء نحو سرعة المحرك (قصور ذاتي)
    if (a.type === "flywheel") { a.fw += (a.w - a.fw) * (1 - Math.exp(-dt / 1.5)); a.w = a.fw; }
    for (j = 0; j < nodes.length; j++) {
      c = nodes[j];
      if (!c.seen && transfer(a, c)) { c.seen = true; q.push(c); }
    }
    // الحزام/السلسلة: نفس اتجاه الدوران ونسبة السرعة = نسبة نصفي القطر
    for (j = 0; j < belts.length; j++) {
      var pA = belts[j][0], pB = belts[j][1];
      if (a === pA && !pB.seen) { pB.w = a.w * a.size / pB.size; pB.seen = true; q.push(pB); }
      else if (a === pB && !pA.seen) { pA.w = a.w * a.size / pA.size; pA.seen = true; q.push(pA); }
    }
  }
  for (i = 0; i < nodes.length; i++) {
    b = nodes[i];
    if (b.type === "rack") {
      var dr = isDragging(b, "main");
      if (dr) { b.vx = 0; b.vy = 0; continue; }
      if (!b.seen) b.vx *= Math.pow(0.2, dt);
      b.x += b.vx * dt;
      var hw = Math.min(b.len / 2, W / 2);
      b.x = clamp(b.x, hw, W - hw);
      if (b.fixed) { b.vy = 0; }
      else {
        b.vy += G * dt; b.y += b.vy * dt;
        var fy = H - GROUND - 7;
        if (b.y > fy) { b.y = fy; b.vy = 0; }
      }
    } else {
      if (!b.seen) {
        // عنصر غير متصل يتوقف تدريجياً؛ الحدافة تحتفظ بطاقتها وتتباطأ ببطء شديد
        b.w *= Math.pow(b.type === "flywheel" ? 0.9 : 0.2, dt);
        if (b.type === "flywheel") b.fw = b.w;
      }
      b.angle += b.w * dt;
    }
  }
  // فرامل محلية: العنصر الدوار القريب من وحدة الفرامل يتباطأ عند تفعيلها.
  for (i = 0; i < bodies.length; i++) if (bodies[i].type === "brake" && !bodies[i].state) {
    var br = bodies[i];
    for (j = 0; j < bodies.length; j++) if (isRot(bodies[j]) && bodies[j] !== br && dist(br.x,br.y,bodies[j].x,bodies[j].y) < br.size + bodies[j].size + 18) {
      bodies[j].w *= Math.pow(0.015, dt);
    }
  }

  // 1.45) حركيات قاعدة الروبوت التفاضلية: سرعة خطية وزاوية مع حدود مساحة المشهد.
  for (i = 0; i < bodies.length; i++) if (bodies[i].type === "robot_base") {
    b = bodies[i];
    if (b.autonomy) { b.cmdV = 24; b.cmdW = Math.sin(performance.now()/1700)*0.7; }
    var v = b.fixed ? 0 : num(b.cmdV,0,-100,100), w = b.fixed ? 0 : num(b.cmdW,0,-2.5,2.5);
    b.heading = (b.heading || 0) + w * dt;
    b.x += Math.cos(b.heading) * v * dt; b.y += Math.sin(b.heading) * v * dt;
    b.x = clamp(b.x, b.len/2+8, W-b.len/2-8); b.y = clamp(b.y, b.size+8, H-GROUND-b.size-8);
    b.vx = Math.cos(b.heading)*v; b.vy = Math.sin(b.heading)*v;
    for (j=0;j<bodies.length;j++) { var rb=bodies[j]; if (rb.robotBaseId === b.id) { var lx=rb.localX||0, ly=rb.localY||0; rb.x=b.x+lx*Math.cos(b.heading)-ly*Math.sin(b.heading); rb.y=b.y+lx*Math.sin(b.heading)+ly*Math.cos(b.heading); } }
  }
  // 1.5) المضخة والكامة والمرفق تدور مثل المحرك، والمكبس والمشغل يتحركان دورياً
  for (i = 0; i < bodies.length; i++) {
    b = bodies[i];
    if (b.type === "pump" || b.type === "cam" || b.type === "crank") {
      b.w = b.rpm * 2 * Math.PI / 60;
      b.angle += b.w * dt;
    } else if (b.type === "piston") {
      var lk = pistonLink(b);
      var rate = lk.p ? Math.abs(lk.p.rpm) / 60 * b.spd : 0.5 * b.spd;   // دورة/ث
      if (!lk.blocked) b.ph += 2 * Math.PI * rate * dt;
      b.val = 0.5 + 0.5 * Math.sin(b.ph);
    } else if (b.type === "actuator") {
      if (b.state) b.ph += 2 * Math.PI * 0.5 * b.spd * dt;
      b.val = 0.5 + 0.5 * Math.sin(b.ph);
    }
  }

  // 1.6) الدوائر الهيدروليكية والهوائية: مضخة -> صمام -> أسطوانة/محرك، وضاغط -> خزان
  for (i = 0; i < bodies.length; i++) {
    b = bodies[i];
    if (b.type === "hydraulic_cylinder" || b.type === "hydraulic_motor") {
      var hp = null, hd = LINK_R;
      for (j = 0; j < bodies.length; j++) {
        var candidate = bodies[j];
        if (candidate.type !== "pump") continue;
        var hdist = dist(b.x, b.y, candidate.x, candidate.y);
        if (hdist < hd) { hd = hdist; hp = candidate; }
      }
      var hblocked = false;
      if (hp) for (j = 0; j < bodies.length; j++) {
        var hv = bodies[j];
        if (hv.type === "valve" && !hv.state && segDist(hv.x, hv.y, hp.x, hp.y, b.x, b.y) < hv.size + 14) { hblocked = true; break; }
      }
      b.flow = hp && !hblocked ? Math.abs(hp.rpm) / 60 : 0;
      if (b.type === "hydraulic_cylinder") {
        if (b.flow > 0) b.ph += 2 * Math.PI * b.flow * (b.spd || 1) * dt;
        b.val = b.flow > 0 ? 0.5 + 0.5 * Math.sin(b.ph) : b.val;
      } else {
        b.w = b.flow * 2 * Math.PI * (b.spd || 1) * (hp && hp.rpm < 0 ? -1 : 1);
        b.angle += b.w * dt;
      }
    }
    if (b.type === "compressor") {
      var driven = Math.abs(b.w || 0) > 0.05;
      b.pressure = driven ? Math.min(10, (b.pressure || 0) + Math.abs(b.w) * 0.012 * dt) : Math.max(0, (b.pressure || 0) - 0.025 * dt);
      for (j = 0; j < bodies.length; j++) {
        var tank = bodies[j];
        if (tank.type === "air_tank" && dist(b.x, b.y, tank.x, tank.y) < LINK_R) {
          if (driven) tank.pressure = Math.min(10, (tank.pressure || 0) + Math.abs(b.w) * 0.009 * dt);
          else tank.pressure = Math.max(0, (tank.pressure || 0) - 0.003 * dt);
        }
      }
    }
    if (b.type === "air_tank") b.pressure = clamp(b.pressure || 0, 0, 10);
    if (b.type === "flow_meter") {
      var fp = null, fd = LINK_R;
      for (j = 0; j < bodies.length; j++) if (bodies[j].type === "pump") {
        var fdist = dist(b.x, b.y, bodies[j].x, bodies[j].y);
        if (fdist < fd) { fd = fdist; fp = bodies[j]; }
      }
      b.reading = fp ? Math.abs(fp.rpm) * 0.1 : 0;
    }
    if (b.type === "thermometer") {
      var hot = 20;
      for (j = 0; j < bodies.length; j++) if (["compressor","combustion_chamber","motor"].indexOf(bodies[j].type) >= 0 && dist(b.x,b.y,bodies[j].x,bodies[j].y) < 100) hot += 8;
      b.reading = hot;
    }
  }

  // 2) الأجسام الحرة
  var cs = [];
  for (i = 0; i < bodies.length; i++) {
    b = bodies[i];
    if (isCircBody(b)) {
      if (b.fixed) {
        b.vx = 0; b.vy = 0;
        if (isRoll(b)) { b.angle += b.w * dt; b.w *= Math.pow(0.5, dt); }
      } else if (!isDragging(b, "main")) {
        stepCircle(b, dt);
      }
      cs.push(circ(b));
    } else if (b.type === "spring") {
      // قانون هوك: F = -k (L - L0)  (الكتلة = 1)
      if (!isDragging(b, "bob")) {
        var dx = b.bx - b.x, dy = b.by - b.y;
        var L = Math.sqrt(dx * dx + dy * dy); if (L < 1) L = 1;
        var f = -b.k * (L - b.rest);
        b.bvx += (f * dx / L) * dt;
        b.bvy += (f * dy / L + G) * dt;
        b.bvx *= (1 - 0.6 * dt); b.bvy *= (1 - 0.6 * dt);
        b.bx += b.bvx * dt; b.by += b.bvy * dt;
        if (b.by + BOB_R > H - GROUND) { b.by = H - GROUND - BOB_R; b.bvy = -b.bvy * 0.5; }
        if (b.bx - BOB_R < 0) { b.bx = BOB_R; b.bvx = -b.bvx * 0.5; }
        if (b.bx + BOB_R > W) { b.bx = W - BOB_R; b.bvx = -b.bvx * 0.5; }
      }
      cs.push(circ(b));
    } else if (b.type === "pendulum") {
      if (!isDragging(b, "bob")) {
        var al = -(G / b.len) * Math.sin(b.th) - 0.15 * b.om;
        b.om += al * dt; b.th += b.om * dt;
      }
    } else if (b.type === "weight") {
      stepWeight(b, dt);
    } else if (b.type === "slider") {
      stepSlider(b, dt);
    } else if (b.type === "rod") {
      stepRod(b, dt);
    } else if (isBelt(b)) {
      stepBelt(b);
    }
  }

  // 3) تصادم الدوائر (كتل غير متساوية؛ المثبّت كتلته لانهائية)
  for (i = 0; i < cs.length; i++) {
    for (j = i + 1; j < cs.length; j++) {
      var A = cs[i], B = cs[j], oa = A.o, ob = B.o, tot = A.im + B.im;
      if (!tot) continue;
      var ddx = ob[B.x] - oa[A.x], ddy = ob[B.y] - oa[A.y];
      var d = Math.sqrt(ddx * ddx + ddy * ddy), mr = A.r + B.r;
      if (d < mr && d > 0.001) {
        var nx = ddx / d, ny = ddy / d, ov = mr - d;
        oa[A.x] -= nx * ov * A.im / tot; oa[A.y] -= ny * ov * A.im / tot;
        ob[B.x] += nx * ov * B.im / tot; ob[B.y] += ny * ov * B.im / tot;
        var rv = (ob[B.vx] - oa[A.vx]) * nx + (ob[B.vy] - oa[A.vy]) * ny;
        if (rv < 0) {
          var imp = -1.7 * rv / tot;
          oa[A.vx] -= imp * A.im * nx; oa[A.vy] -= imp * A.im * ny;
          ob[B.vx] += imp * B.im * nx; ob[B.vy] += imp * B.im * ny;
        }
      }
    }
  }

  // 4) المفاتيح الحدية: تتفعل إذا لامسها أي جسم آخر
  for (i = 0; i < bodies.length; i++) {
    b = bodies[i];
    if (b.type !== "limit_switch") continue;
    b.hit = false;
    for (j = 0; j < bodies.length; j++) {
      if (bodies[j] !== b && touches(b, bodies[j])) { b.hit = true; break; }
    }
  }
}
'''

MECH_ACTIVITY_KT = r'''package com.zevorix.assistant

import android.annotation.SuppressLint
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat
import com.zevorix.assistant.speech.SpeechRecognizerManager
import android.os.Bundle
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import com.zevorix.assistant.data.LicenseManager
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.concurrent.TimeUnit

class MechSimulatorActivity : ComponentActivity() {
    private var web: WebView? = null

    private val client: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .connectTimeout(30, TimeUnit.SECONDS)
            .readTimeout(70, TimeUnit.SECONDS)
            .build()
    }

    private var activeSpeech: SpeechRecognizerManager? = null
    private var pendingVoiceId: String? = null
    private var uiArabic: Boolean? = null

    private val micPermissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            if (granted) beginRecognition()
            else deliverVoice(false, "permission_denied")
        }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val wv = WebView(this)
        wv.settings.javaScriptEnabled = true
        wv.settings.domStorageEnabled = true
        wv.webViewClient = WebViewClient()
        wv.addJavascriptInterface(Bridge(), "Android")
        web = wv
        setContentView(wv)
        wv.loadUrl("file:///android_asset/mech_sim.html")

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() { finish() }
        })
    }

    override fun onDestroy() {
        web?.removeJavascriptInterface("Android")
        web?.destroy()
        web = null
        activeSpeech?.destroy()
        activeSpeech = null
        super.onDestroy()
    }

    private fun beginRecognition() {
        val id = pendingVoiceId ?: return
        val speech = SpeechRecognizerManager(this)
        speech.listener = object : SpeechRecognizerManager.Listener {
            override fun onReady() {}
            override fun onPartial(text: String) {}
            override fun onResult(text: String) { deliverVoice(true, text) }
            override fun onError(code: Int) { deliverVoice(false, "error_$code") }
            override fun onEnd() {}
        }
        speech.start(if (uiArabic ?: ((getSharedPreferences("app_lang", MODE_PRIVATE).getString("lang", "ar") ?: "ar") == "ar")) "ar-SA" else "en-US")
        activeSpeech = speech
    }

    private fun deliverVoice(ok: Boolean, text: String) {
        val id = pendingVoiceId ?: return
        pendingVoiceId = null
        activeSpeech?.destroy()
        activeSpeech = null
        runOnUiThread {
            web?.evaluateJavascript(
                "window.onVoiceResult(${JSONObject.quote(id)}, $ok, ${JSONObject.quote(text)})",
                null
            )
        }
    }

    private fun deliver(id: String, ok: Boolean, text: String) {
        runOnUiThread {
            web?.evaluateJavascript(
                "window.onAiResult(${JSONObject.quote(id)}, $ok, ${JSONObject.quote(text)})",
                null
            )
        }
    }

    private fun deliverSaved(ok: Boolean, msg: String) {
        runOnUiThread {
            web?.evaluateJavascript("window.onImageSaved($ok, ${JSONObject.quote(msg)})", null)
        }
    }

    inner class Bridge {
        @JavascriptInterface
        fun setArabic(value: Boolean) { runOnUiThread { uiArabic = value } }

        @JavascriptInterface
        fun close() { runOnUiThread { finish() } }

        @JavascriptInterface
        fun saveImage(dataUrl: String, name: String) {
            Thread {
                try {
                    val bytes = android.util.Base64.decode(dataUrl.substringAfter("base64,"), android.util.Base64.DEFAULT)
                    val fileName = name.replace(Regex("[^A-Za-z0-9_]"), "_") + ".png"
                    val savedPath: String
                    if (android.os.Build.VERSION.SDK_INT >= 29) {
                        val values = android.content.ContentValues().apply {
                            put(android.provider.MediaStore.Images.Media.DISPLAY_NAME, fileName)
                            put(android.provider.MediaStore.Images.Media.MIME_TYPE, "image/png")
                            put(android.provider.MediaStore.Images.Media.RELATIVE_PATH, "Pictures/MechLab")
                        }
                        val uri = contentResolver.insert(android.provider.MediaStore.Images.Media.EXTERNAL_CONTENT_URI, values)
                            ?: throw java.io.IOException("MediaStore insert failed")
                        contentResolver.openOutputStream(uri)?.use { it.write(bytes) }
                        savedPath = "Pictures/MechLab/$fileName"
                    } else {
                        val dir = getExternalFilesDir(android.os.Environment.DIRECTORY_PICTURES) ?: filesDir
                        val f = java.io.File(dir, fileName)
                        f.writeBytes(bytes)
                        savedPath = f.absolutePath
                    }
                    deliverSaved(true, savedPath)
                } catch (e: Exception) {
                    deliverSaved(false, e.message ?: "error")
                }
            }.start()
        }

        @JavascriptInterface
        fun startVoice(requestId: String) {
            runOnUiThread {
                if (pendingVoiceId != null) {
                    deliverVoice(false, "busy")
                    return@runOnUiThread
                }
                pendingVoiceId = requestId
                if (ContextCompat.checkSelfPermission(
                        this@MechSimulatorActivity, Manifest.permission.RECORD_AUDIO
                    ) == PackageManager.PERMISSION_GRANTED) {
                    beginRecognition()
                } else {
                    micPermissionLauncher.launch(Manifest.permission.RECORD_AUDIO)
                }
            }
        }

        @JavascriptInterface
        fun stopVoice() {
            runOnUiThread {
                activeSpeech?.cancel()
                activeSpeech?.destroy()
                activeSpeech = null
                val id = pendingVoiceId ?: return@runOnUiThread
                pendingVoiceId = null
                web?.evaluateJavascript(
                    "window.onVoiceResult(${JSONObject.quote(id)}, false, \"cancelled\")",
                    null
                )
            }
        }

        @JavascriptInterface
        fun askAi(id: String, mode: String, payload: String) {
            Thread {
                try {
                    val base = BuildConfig.VIDEO_SERVER_URL.trim()
                        .replace("/api/generate-video", "")
                        .removeSuffix("/api")
                        .trimEnd('/')
                    val key = LicenseManager.getBackendKey()
                    val body = JSONObject()
                        .put("licenseKey", key)
                        .put("mode", mode)
                        .put("prompt", payload)
                        .put("cost", 1)
                    val req = Request.Builder()
                        .url("$base/api/ai/circuit")
                        .post(body.toString().toRequestBody("application/json".toMediaType()))
                        .build()
                    client.newCall(req).execute().use { r ->
                        val raw = r.body?.string() ?: "{}"
                        val json = try { JSONObject(raw) } catch (e: Exception) { null }
                        val text = json?.optString("text", "") ?: ""
                        if (r.isSuccessful && text.isNotEmpty()) {
                            deliver(id, true, text)
                        } else {
                            val err = json?.optString("error", "") ?: ""
                            deliver(id, false, if (err.isNotEmpty()) err else "HTTP ${r.code}")
                        }
                    }
                } catch (e: Exception) {
                    deliver(id, false, "Network Error")
                }
            }.start()
        }
    }
}
'''

# ==============================================================================
# 2b. ورشة الميكانيك: قطع جديدة + قوالب جاهزة  (assets/workshop.js)
#     - القطع الجديدة تُسجَّل في TYPES/NAMES/HINTS فتعمل مع الحفظ والتحميل والتراجع.
#     - القوالب تُبنى من القطع الفيزيائية الموجودة (محرك، ترس، حزام، مرفق ...).
# ==============================================================================
import json

# كل مجموعة: (المعرّف، العنوان، العنوان EN، التلميح، [ "النوع|الاسم|EN|الرمز", ... ])
WS_GROUPS = [
    ("tools", "🔨 عدة الورشة", "🔨 Workshop tools",
     "أداة ورشة للتركيب والتوضيح البصري؛ حرّكها وغيّر حجمها من الخصائص.",
     ["hammer|مطرقة|Hammer|🔨", "claw_hammer|مطرقة مخلبية|Claw hammer|🔨",
      "rubber_mallet|مطرقة مطاطية|Rubber mallet|🔨", "sledge_hammer|مطرقة ثقيلة|Sledgehammer|🔨",
      "screwdriver|مفك|Screwdriver|🪛", "phillips_screwdriver|مفك صليب|Phillips screwdriver|🪛",
      "open_end_wrench|مفتاح فتح|Open-end wrench|🔧", "ring_spanner|مفتاح رنج|Ring spanner|🔧",
      "adjustable_wrench|مفتاح إنجليزي|Adjustable wrench|🔧", "socket_set|طقم بوكسات|Socket set|🧰",
      "hex_key|مفتاح ألن|Hex key|🔧", "combination_pliers|زرادية|Pliers|🗜️",
      "locking_pliers|زرادية قفل|Locking pliers|🗜️", "wire_cutter|قاطع أسلاك|Wire cutter|✂️",
      "metal_file|مبرد|Metal file|📏", "hacksaw|منشار حديد|Hacksaw|🪚", "hand_saw|منشار يدوي|Hand saw|🪚",
      "cold_chisel|إزميل|Cold chisel|⚒️", "center_punch|مثقب تعيين|Center punch|📍",
      "scriber|إبرة تخطيط|Scriber|✏️", "try_square|زاوية قائمة|Try square|📐",
      "spirit_level|ميزان ماء|Spirit level|📏", "tape_measure|شريط قياس|Tape measure|📏",
      "workshop_bench|طاولة عمل|Workbench|🛠️", "tool_cabinet|خزانة عدة|Tool cabinet|🧰"]),
    ("measure", "📐 قياس وفحص", "📐 Measuring & inspection",
     "أداة قياس وفحص للتوضيح البصري؛ لا تُنتج قراءات حقيقية.",
     ["digital_caliper|قدمة رقمية|Digital caliper|📏", "depth_gauge|مقياس عمق|Depth gauge|📏",
      "bore_gauge|مقياس تجويف|Bore gauge|🔍", "radius_gauge|مقياس أنصاف أقطار|Radius gauge|📐",
      "protractor|منقلة زوايا|Protractor|📐", "test_indicator|مؤشر اختبار|Test indicator|⏱️",
      "digital_tachometer|مقياس سرعة دوران|Digital tachometer|⏱️", "multimeter|مقياس متعدد|Multimeter|🔌",
      "mechanic_stethoscope|سماعة ميكانيكي|Mechanic's stethoscope|🩺", "borescope|منظار فحص|Borescope|🔍",
      "thickness_gauge|مقياس سماكة|Thickness gauge|📏", "hardness_tester|جهاز اختبار صلادة|Hardness tester|🔬",
      "laser_level|ليزر تسوية|Laser level|📐", "leak_tester|كاشف تسرب|Leak tester|💧",
      "compression_tester|مقياس ضغط الاحتراق|Compression tester|⏲️", "vacuum_gauge|مقياس تفريغ|Vacuum gauge|⏲️",
      "torque_tester|جهاز اختبار عزم|Torque tester|🔩", "sound_level_meter|مقياس ضجيج|Sound level meter|🔔",
      "infrared_thermometer|ميزان حرارة بالأشعة|Infrared thermometer|🌡️", "strain_gauge|مقياس إجهاد|Strain gauge|📏",
      "roughness_tester|مقياس خشونة سطح|Surface roughness tester|🔬", "balancing_machine|جهاز موازنة|Balancing machine|⚖️"]),
    ("weld", "🔥 لحام وتشكيل", "🔥 Welding & forming",
     "معدة لحام أو تشكيل للتوضيح البصري؛ لا تمثل عملية تصنيع حقيقية.",
     ["mig_welder|لحام ميج|MIG welder|🔥", "tig_welder|لحام تيج|TIG welder|🔥", "arc_welder|لحام قوس|Arc welder|⚡",
      "spot_welder|لحام نقطي|Spot welder|⚡", "plasma_cutter|قاطع بلازما|Plasma cutter|🔥",
      "oxy_torch|شعلة أوكسي أسيتيلين|Oxy-acetylene torch|🔥", "welding_helmet|خوذة لحام|Welding helmet|🪖",
      "welding_electrode|سلك لحام|Welding electrode|⚡", "anvil|سندان|Anvil|⚒️", "forge_furnace|فرن حدادة|Forge furnace|🔥",
      "bending_brake|مكبس ثني يدوي|Bending brake|📐", "slip_roller|مدرفلة صاج|Slip roller|⚙️",
      "pipe_bender|ثني أنابيب|Pipe bender|🔧", "sheet_shear|مقص صاج|Sheet metal shear|✂️",
      "punch_machine|مكبس تثقيب|Punch machine|🔩", "swage_tool|أداة سباكة|Swage tool|⚒️",
      "weld_clamp|ملزمة لحام|Welding clamp|🗜️", "ground_clamp|مشبك أرضي|Ground clamp|⚡",
      "flux_box|علبة فلكس|Flux box|🧪", "heat_shield|درع حراري|Heat shield|🛡️",
      "brazing_torch|شعلة لحام نحاس|Brazing torch|🔥", "casting_mold|قالب سباكة|Casting mold|🧱"]),
    ("trans", "⚙️ نقل حركة إضافي", "⚙️ More motion transmission",
     "عنصر نقل حركة للتوضيح البصري؛ للمحاكاة الحقيقية استخدم الترس والحزام والسلسلة.",
     ["double_sprocket|مسنن مزدوج|Double sprocket|⚙️", "timing_gear|ترس توقيت|Timing gear|⚙️",
      "spur_pinion|بنيون|Spur pinion|⚙️", "gear_cluster|مجموعة تروس|Gear cluster|⚙️",
      "sliding_gear|ترس منزلق|Sliding gear|⚙️", "reverse_gear|ترس عكس|Reverse gear|🔄",
      "cone_pulley|بكرة مخروطية|Cone pulley|🔻", "step_pulley|بكرة متدرجة|Step pulley|⚙️",
      "variable_pulley|بكرة متغيرة|Variable pulley|⚙️", "hand_crank|يد تدوير|Hand crank|🔄",
      "handwheel|عجلة يدوية|Handwheel|☸️", "lever_arm|ذراع رافعة|Lever arm|📏",
      "bell_crank|ذراع جرس|Bell crank|📐", "rocker_arm_link|ذراع متأرجح|Rocker link|📏",
      "toggle_link|وصلة توجل|Toggle link|🔗", "pantograph_link|وصلة بانتوغراف|Pantograph linkage|🔗",
      "scotch_yoke|آلية سكوتش|Scotch yoke|🔄", "four_bar_linkage|آلية رباعية الوصلات|Four-bar linkage|🔗",
      "cardan_shaft|عمود كاردان|Cardan shaft|🔩", "ratchet_handle|مقبض سقاطة|Ratchet handle|🔧",
      "freewheel_hub|محور عجلة حرة|Freewheel hub|⚙️", "speed_governor_weight|ثقل منظم السرعة|Governor weight|⚖️",
      "worm_wheel|عجلة دودية|Worm wheel|⚙️", "rack_bar|قضيب مسنن|Rack bar|📏",
      "elliptical_gear|ترس إهليلجي|Elliptical gear|⭕", "chain_link_set|وصلات سلسلة|Chain link set|⛓️"]),
    ("fluid", "💧 هيدروليك وهواء", "💧 Hydraulics & pneumatics",
     "عنصر هيدروليكي أو هوائي للتوضيح البصري؛ للدائرة الفعلية استخدم المضخة والصمام والمكبس.",
     ["double_acting_cylinder|أسطوانة مزدوجة الفعل|Double-acting cylinder|💧",
      "single_acting_cylinder|أسطوانة أحادية الفعل|Single-acting cylinder|💧",
      "hydraulic_tank_unit|خزان زيت هيدروليكي|Hydraulic oil tank|🛢️",
      "pilot_valve|صمام قيادة|Pilot valve|🔺", "solenoid_valve|صمام سولينويد|Solenoid valve|🔺",
      "quick_exhaust_valve|صمام عادم سريع|Quick exhaust valve|🔺", "time_delay_valve|صمام تأخير|Time delay valve|⏱️",
      "pressure_line|خط ضغط|Pressure line|➖", "return_line|خط رجوع|Return line|➖",
      "hydraulic_fan_motor|محرك مروحة هيدروليكي|Hydraulic fan motor|🌀", "oil_level_gauge|مؤشر مستوى الزيت|Oil level gauge|⛽",
      "pressure_relief_cartridge|خرطوشة تنفيس|Relief cartridge|🔺", "air_cylinder_small|أسطوانة هوائية صغيرة|Small air cylinder|💨",
      "air_manifold|مجمع هواء|Air manifold|💨", "air_hose_reel|بكرة خرطوم هواء|Air hose reel|💨",
      "pneumatic_grinder|جلاخة هوائية|Pneumatic grinder|💨", "pneumatic_hammer|مطرقة هوائية|Pneumatic hammer|💨",
      "impact_wrench_air|مفتاح صدمات هوائي|Air impact wrench|💨", "hydraulic_press_small|مكبس هيدروليكي صغير|Small hydraulic press|💧",
      "hydraulic_bottle_jack|رافعة زجاجة|Bottle jack|💧", "grease_press|مكبس شحم|Grease press|💧",
      "water_separator|فاصل ماء|Water separator|💧", "check_ball_valve|صمام كرة عدم رجوع|Ball check valve|🔺"]),
    ("engine", "🚗 محركات ومركبات", "🚗 Engines & vehicles",
     "قطعة محرك أو مركبة للتوضيح البصري؛ لا تمثل محاكاة احتراق حقيقية.",
     ["single_cyl_engine|محرك أسطوانة واحدة|Single-cylinder engine|🚗", "two_stroke_engine|محرك ثنائي الأشواط|Two-stroke engine|🚗",
      "four_stroke_engine|محرك رباعي الأشواط|Four-stroke engine|🚗", "diesel_injector_pump|مضخة حقن ديزل|Diesel injection pump|⛽",
      "spark_plug|شمعة إشعال|Spark plug|⚡", "ignition_coil|ملف إشعال|Ignition coil|⚡", "carburetor|مغذي وقود|Carburetor|⛽",
      "oil_dipstick|عصا قياس الزيت|Oil dipstick|📏", "gear_lever|ذراع تروس|Gear lever|🕹️",
      "wheel_rim|إطار معدني|Wheel rim|⭕", "tyre|إطار مطاطي|Tyre|⭕", "brake_pad_set|طقم تيل فرامل|Brake pad set|🛑",
      "brake_rotor_vented|قرص فرامل مهوّى|Vented brake rotor|🛑", "radiator_hose|خرطوم مشعاع|Radiator hose|➰",
      "water_pump_auto|مضخة مياه سيارة|Car water pump|💧", "alternator_belt|سير مولد|Alternator belt|➰",
      "car_battery|بطارية سيارة|Car battery|🔋", "exhaust_tip|نهاية عادم|Exhaust tip|💨",
      "catalytic_converter|محول حفاز|Catalytic converter|💨", "shock_strut|عمود ممتص صدمات|Shock strut|🔩",
      "drive_axle|محور دفع|Drive axle|🔩", "gear_stick_boot|غطاء ذراع التروس|Gear stick boot|🕹️"]),
    ("lift", "🏗️ رفع ومناولة", "🏗️ Lifting & handling",
     "معدة رفع أو مناولة للتوضيح البصري؛ لا تمثل حسابات حمل حقيقية.",
     ["crane_hook|خطاف رافعة|Crane hook|🪝", "tower_crane|رافعة برجية|Tower crane|🏗️", "overhead_crane|رافعة علوية|Overhead crane|🏗️",
      "gantry_crane|رافعة جسرية|Gantry crane|🏗️", "jib_crane|رافعة ذراعية|Jib crane|🏗️",
      "lifting_beam|عارضة رفع|Lifting beam|📏", "magnet_lifter|رافعة مغناطيسية|Magnet lifter|🧲",
      "vacuum_lifter|رافعة تفريغ|Vacuum lifter|💨", "pallet_jack|رافعة منصات يدوية|Pallet jack|🚜",
      "pallet|منصة تحميل|Pallet|📦", "forklift_mast|صاري رافعة شوكية|Forklift mast|🚜", "hand_trolley|عربة يد|Hand trolley|🛒",
      "drum_dolly|عربة براميل|Drum dolly|🛢️", "platform_truck|عربة منصة|Platform truck|🛒",
      "trolley_wheel|عجلة عربة|Trolley wheel|⭕", "chain_sling_set|طقم أحبال رفع|Sling set|⛓️",
      "rope_hoist|رافعة حبل|Rope hoist|🪢", "lifting_lug|أذن رفع|Lifting lug|🪝", "swivel_hook|خطاف دوار|Swivel hook|🪝",
      "load_cell_shackle|حلقة قياس حمل|Load cell shackle|⚖️", "scissor_table|طاولة مقصية|Scissor table|🪜",
      "ramp_platform|منحدر تحميل|Loading ramp|🪜"]),
    ("machine", "🏭 آلات الورشة", "🏭 Workshop machines",
     "آلة ورشة للتوضيح البصري؛ لا تمثل محاكاة تشغيل حقيقية.",
     ["milling_machine|فريزة|Milling machine|🏭", "shaper_machine|مكبس نحت|Shaper machine|🏭", "planer_machine|مسوّية|Planer machine|🏭",
      "surface_grinder|مجلخة أسطح|Surface grinder|🏭", "bench_drill|مثقاب طاولة|Bench drill|🏭", "radial_drill|مثقاب شعاعي|Radial drill|🏭",
      "bandsaw_machine|منشار شريطي|Band saw machine|🪚", "power_hacksaw|منشار حديد كهربائي|Power hacksaw|🪚",
      "guillotine_shear|مقص مقصلة|Guillotine shear|✂️", "router_table|طاولة روتر|Router table|🏭", "cnc_router|راوتر CNC|CNC router|🏭",
      "laser_cutter|قاطع ليزر|Laser cutter|🔴", "printer_3d|طابعة ثلاثية الأبعاد|3D printer|🖨️",
      "injection_molder|آلة حقن بلاستيك|Injection molding machine|🏭", "sand_blaster|رمّالة|Sand blaster|💨",
      "paint_sprayer|مرذاذ دهان|Paint sprayer|🎨", "parts_washer|غسالة قطع|Parts washer|🧼",
      "ultrasonic_cleaner|منظف بالموجات فوق الصوتية|Ultrasonic cleaner|🧼", "tumbling_machine|آلة تلميع دوارة|Tumbling machine|🏭",
      "lathe_bench|مخرطة طاولة|Bench lathe|🏭", "press_machine|مكبس ورشة|Workshop press|🏭", "air_compressor_small|ضاغط ورشة صغير|Small workshop compressor|💨"]),
    ("maint", "🧰 صيانة وسلامة", "🧰 Maintenance & safety",
     "عنصر صيانة أو سلامة للتوضيح البصري.",
     ["oil_can|مزيتة|Oil can|🛢️", "grease_cartridge|خرطوشة شحم|Grease cartridge|🧴", "drain_pan|حوض تفريغ زيت|Oil drain pan|🛢️",
      "funnel_tool|قمع|Funnel|🔻", "wire_brush|فرشاة سلكية|Wire brush|🧹", "parts_tray|صينية قطع|Parts tray|🧰",
      "magnetic_tray|صينية مغناطيسية|Magnetic tray|🧲", "creeper_board|لوح تحت السيارة|Creeper|🛹", "jack_stand|حامل رفع|Jack stand|🪜",
      "wheel_chock|وتد عجلة|Wheel chock|🛑", "safety_glasses|نظارة سلامة|Safety glasses|🥽", "ear_defenders|واقي أذن|Ear defenders|🎧",
      "work_gloves|قفازات عمل|Work gloves|🧤", "hi_vis_vest|سترة عاكسة|Hi-vis vest|🦺", "fire_extinguisher|طفاية حريق|Fire extinguisher|🧯",
      "first_aid_box|صندوق إسعاف|First aid box|🩹", "spill_kit|عدة تسرب|Spill kit|🧽", "lockout_tagout|قفل وعلامة أمان|Lockout tagout|🔒",
      "warning_sign|لوحة تحذير|Warning sign|⚠️", "eye_wash_station|محطة غسل عيون|Eye wash station|💧",
      "dust_mask|كمامة غبار|Dust mask|😷", "service_lamp|مصباح صيانة|Service lamp|💡"]),
]

# القوالب: (المعرّف، الاسم، EN، الرمز، الوصف، الوصف EN)
WS_TEMPLATES = [
    ("gears3", "علبة تروس", "Gearbox", "⚙️",
     "المحرك يدير أربعة تروس بأحجام مختلفة: الصغير يدور أسرع والكبير أبطأ. غيّر سرعة المحرك أو حجم أي ترس من الخصائص.",
     "The motor drives four gears of different sizes: small ones spin faster, big ones slower. Change motor speed or any gear size from Properties."),
    ("belt", "نقل بالحزام", "Belt drive", "➰",
     "المحرك يدير بكرة صغيرة وحزام ينقل الحركة إلى بكرة أكبر فتدور أبطأ بنفس الاتجاه.",
     "The motor turns a small pulley and a belt carries the motion to a bigger pulley, which turns slower in the same direction."),
    ("chain", "نقل بالسلسلة", "Chain drive", "⛓️",
     "المحرك يدير ترساً صغيراً وسلسلة تنقل الحركة إلى ترس كبير بنسبة نصفي القطر.",
     "The motor turns a small gear and a chain carries the motion to a big gear by the ratio of the radii."),
    ("flybelt", "حدافة بحزام", "Belt-driven flywheel", "🎡",
     "حزام يوصل المحرك بحدافة ثقيلة: تتسارع ببطء ولا تتوقف فجأة عند فصل الحركة.",
     "A belt links the motor to a heavy flywheel: it speeds up slowly and does not stop suddenly."),
    ("crank", "مرفق ومنزلق", "Crank-slider", "🔄",
     "المرفق يدور وذراع التوصيل يحوّل دورانه إلى حركة خطية ذهاباً وإياباً للمنزلق.",
     "The crank turns and the connecting rod converts its rotation to back-and-forth linear motion of the slider."),
    ("boxer", "محرك مكبسين متقابلين", "Opposed two-piston engine", "↔️",
     "مرفق واحد يحرك منزلقين متقابلين في الاتجاهين، مثل محرك البوكسر.",
     "One crank moves two opposed sliders, like a boxer engine."),
    ("rack", "ترس وجريدة", "Rack and pinion", "📏",
     "المحرك يدير ترساً يتعشق مع جريدة مسننة فتتحول حركته الدورانية إلى حركة خطية.",
     "The motor turns a pinion meshed with a rack, turning rotation into linear motion."),
    ("worm", "تخفيض بترس دودي", "Worm reduction", "🐛",
     "ترس دودي يعطي تخفيضاً كبيراً للسرعة بنسبة 1 : عدد أسنان الترس، ثم ترس ثان.",
     "A worm gives a large speed reduction of 1 : the gear's tooth count, then a second gear."),
    ("bevel", "تروس مخروطية", "Bevel gears", "📐",
     "ترسان مخروطيان لنقل الحركة بزاوية 90° ثم ترس عادي.",
     "Two bevel gears transmit motion at 90°, followed by a normal gear."),
    ("branch", "تفرّع الحركة", "Motion branching", "🔀",
     "ترس مركزي يوزع حركة المحرك على ثلاثة تروس في اتجاهات مختلفة.",
     "A central gear shares the motor's motion with three gears in different directions."),
    ("clutch", "نظام قابض", "Clutch system", "🔗",
     "قابض بين ترسين: افتح خصائصه وأوقف «متصل» ليُقطع انتقال الحركة عن الترس الأخير.",
     "A clutch between two gears: open its properties and turn off the engaged state to cut the motion to the last gear."),
    ("brake", "فرملة حدافة", "Flywheel brake", "🛑",
     "محرك وحدافة ووحدة فرامل: فعّل الفرامل من خصائصها فتتباطأ الحدافة بسرعة.",
     "A motor, a flywheel and a brake: activate the brake from its properties to slow the flywheel quickly."),
    ("hydro", "دائرة هيدروليكية", "Hydraulic circuit", "💧",
     "مضخة وصمام ومكبس يدفع منزلقاً حتى يضغط مفتاحاً حدياً. أغلق الصمام من خصائصه لإيقاف الدائرة.",
     "A pump, valve and piston push a slider until it presses a limit switch. Close the valve from its properties to stop the circuit."),
    ("actuator", "مشغل خطي ومنزلق", "Linear actuator slider", "➡️",
     "مشغل خطي يدفع منزلقاً بنابض إرجاع حتى يلمس مفتاحاً حدياً.",
     "A linear actuator pushes a spring-return slider until it touches a limit switch."),
    ("cam", "كامة وتابع", "Cam and follower", "🥚",
     "كامة لامركزية تدفع منزلقاً مع نابض إرجاع فيتحرك جيئة وذهاباً مع كل دورة.",
     "An eccentric cam pushes a spring-return slider back and forth on every turn."),
]


# ---- مجموعات قطع إضافية ----
WS_GROUPS += [
    ('cutting', '✂️ أدوات قطع وتشغيل', '✂️ Cutting & machining tools',
     'أداة قطع أو تشغيل للتوضيح البصري؛ لا تمثل عملية قطع حقيقية.',
     ['twist_drill|مثقاب لولبي|Twist drill bit|🔩', 'step_drill|مثقاب مدرّج|Step drill|🔩',
      'hole_saw|منشار ثقب|Hole saw|⭕', 'reamer_tool|مقشطة ثقوب|Reamer|🔩',
      'tap_tool|قلاووظ داخلي|Thread tap|🔩', 'die_threader|قلاووظ خارجي|Threading die|⭕',
      'countersink_bit|مثقاب غاطس|Countersink bit|🔻', 'boring_bar|عمود تجويف|Boring bar|📏',
      'turning_insert|إنسرت خراطة|Turning insert|◆', 'parting_blade|شفرة قطع مخرطة|Parting blade|📏',
      'knurling_tool|أداة تحزيز|Knurling tool|⚙️', 'center_drill|مثقاب تعيين مركز|Center drill|📍',
      'router_bit|سن راوتر|Router bit|🌀', 'slitting_saw|منشار شقّ|Slitting saw|⭕',
      'broach_tool|أداة سحب داخلي|Broach|📏', 'grinding_wheel_disc|حجر جلخ|Grinding wheel|⭕',
      'cutoff_wheel|قرص قطع|Cut-off wheel|⭕', 'flap_disc|قرص تلميع شرائحي|Flap disc|⭕',
      'carbide_tip|رأس كربيد|Carbide tip|◆', 'drill_chuck_key|ظرف مثقاب|Drill chuck|🔩',
      'morse_taper_sleeve|جلبة مورس|Morse taper sleeve|🔩', 'collet_set|طقم كولت|Collet set|⭕',
      'er_tool_holder|حامل أداة ER|ER tool holder|🔩', 'boring_head|رأس تجويف|Boring head|⭕']),
    ('fasten2', '🔩 مثبتات وإكسسوارات', '🔩 Fasteners & fittings',
     'مثبّت أو إكسسوار تركيب للتوضيح البصري.',
     ['stud_bolt|مسمار ساق|Stud bolt|🔩', 'u_bolt|مسمار U|U-bolt|➰',
      'carriage_bolt|مسمار عربة|Carriage bolt|🔩', 'flange_nut|صامولة بفلانشة|Flange nut|⬡',
      'nylon_nut|صامولة نايلون|Nylon insert nut|⬡', 'cap_nut|صامولة مقببة|Cap nut|⬡',
      'spring_washer|وردة نابضة|Spring washer|⭕', 'flat_washer|وردة مسطحة|Flat washer|⭕',
      'tooth_washer|وردة مسننة|Tooth lock washer|⭕', 'circlip_ring|حلقة تثبيت|Circlip|⭕',
      'e_clip_ring|حلقة E|E-clip|⭕', 'cotter_pin|دبوس شق|Cotter pin|📌',
      'hose_clamp|مشبك خرطوم|Hose clamp|⭕', 'cable_tie|رباط كابل|Cable tie|➰',
      'self_tapping_screw|مسمار ذاتي القلاووظ|Self-tapping screw|🔩', 'wood_screw|مسمار خشب|Wood screw|🔩',
      'drywall_anchor|رولبلج|Wall plug|🔩', 'pop_rivet_nut|صامولة برشام|Rivet nut|⬡',
      'spring_pin_clip|مشبك نابض|Spring clip|📎', 'snap_hook|خطاف سريع|Snap hook|🪝',
      'eye_nut|صامولة حلقية|Eye nut|⭕', 'hex_standoff|فاصل سداسي|Hex standoff|⬡',
      'captive_screw|مسمار محتجز|Captive screw|🔩']),
    ('pipes2', '🚰 أنابيب وصمامات إضافية', '🚰 More pipes & valves',
     'وصلة أو صمام للتوضيح البصري؛ للدائرة الفعلية استخدم المضخة والصمام والمكبس.',
     ['pipe_elbow_90|كوع 90 درجة|90° elbow|➰', 'pipe_cross|وصلة صليب|Pipe cross|➕',
      'pipe_cap|سدادة أنبوب|Pipe cap|⭕', 'pipe_nipple|نبل أنبوب|Pipe nipple|📏',
      'ball_valve_manual|صمام كروي يدوي|Manual ball valve|🔺', 'globe_valve|صمام كروي الجسم|Globe valve|🔺',
      'swing_check_valve|صمام عدم رجوع مرجحي|Swing check valve|🔺', 'y_strainer|مصفاة Y|Y-strainer|🧲',
      'flange_pair|زوج شفات|Flange pair|⭕', 'flexible_hose|خرطوم مرن|Flexible hose|➰',
      'pressure_transmitter|مرسل ضغط|Pressure transmitter|⏲️', 'steam_trap|مصيدة بخار|Steam trap|♨️',
      'valve_manifold_block|كتلة صمامات|Valve manifold block|🧱',
      'pipe_clamp_clevis|مشبك أنبوب|Pipe clamp|⭕',
      'expansion_tank_small|خزان تمدد صغير|Small expansion tank|🛢️']),
    ('electric2', '⚡ كهرباء وتحكم', '⚡ Electrical & control',
     'عنصر كهربائي أو تحكم للتوضيح البصري؛ لا يُنتج إشارات حقيقية.',
     ['contactor|ملامس كهربائي|Contactor|⚡', 'relay_box|علبة ريليه|Relay box|🔌',
      'vfd_drive|محول تردد|VFD drive|📟', 'circuit_breaker|قاطع دائرة|Circuit breaker|🔌',
      'estop_button|زر طوارئ|Emergency stop|🛑', 'push_button_station|محطة أزرار|Push-button station|🔘',
      'servo_motor_ac|محرك سيرفو|Servo motor|⚙️', 'gear_motor|محرك بمخفض|Gear motor|⚙️',
      'small_transformer|محول صغير|Small transformer|🔌', 'terminal_block|مشبك أطراف|Terminal block|🔌',
      'cable_gland|مدخل كابل|Cable gland|🔌', 'junction_box|علبة توصيل|Junction box|📦',
      'power_strip|مشترك كهرباء|Power strip|🔌', 'battery_charger|شاحن بطارية|Battery charger|🔋',
      'solar_panel_small|لوح شمسي صغير|Small solar panel|☀️',
      'thermal_overload|حماية حرارية|Thermal overload|🌡️', 'plc_unit|وحدة PLC|PLC unit|📟',
      'hmi_panel|شاشة HMI|HMI panel|🖥️', 'motor_starter|بادئ محرك|Motor starter|⚡',
      'signal_tower|برج إشارة|Signal tower|🚦', 'speed_potentiometer|مقاومة متغيرة|Speed potentiometer|🎛️']),
    ('material', '🧱 خامات ومقاطع', '🧱 Stock & profiles',
     'خامة أو مقطع معدني للتوضيح البصري عند تصميم الورشة.',
     ['steel_plate|صفيحة فولاذ|Steel plate|⬛', 'round_bar|سيخ دائري|Round bar|📏',
      'square_tube|ماسورة مربعة|Square tube|⬜', 'angle_iron|زاوية حديد|Angle iron|📐',
      'channel_bar|قطاع U|Channel bar|📏', 'flat_bar|حديد مفلطح|Flat bar|📏',
      'sheet_roll|لفة صاج|Sheet roll|🧻', 'wire_coil|لفة سلك|Wire coil|➰',
      'round_pipe_stock|ماسورة دائرية|Round pipe stock|⭕', 'brass_rod|قضيب نحاس أصفر|Brass rod|📏',
      'copper_pipe|أنبوب نحاس|Copper pipe|➰', 'hex_bar|سيخ سداسي|Hex bar|⬡',
      'steel_billet|بيليت فولاذ|Steel billet|⬛', 'casting_blank|قطعة سباكة خام|Casting blank|🧱',
      'forging_blank|قطعة حدادة خام|Forging blank|⚒️', 'plywood_sheet|لوح خشب|Plywood sheet|🟫',
      'rubber_sheet|صفيحة مطاط|Rubber sheet|⬛', 'gear_blank|قرص ترس خام|Gear blank|⭕',
      'aluminum_plate|صفيحة ألمنيوم|Aluminum plate|⬜', 'stainless_tube|أنبوب ستانلس|Stainless tube|⭕']),
    ('hand2', '🪛 أدوات يدوية إضافية', '🪛 More hand tools',
     'أداة يدوية للتوضيح البصري؛ حرّكها وغيّر حجمها من الخصائص.',
     ['bolt_cutter|قاطع مسامير|Bolt cutter|✂️', 'tin_snips|مقص صفيح|Tin snips|✂️',
      'pry_bar|عتلة|Pry bar|📏', 'nail_puller|ساحب مسامير|Nail puller|🔧',
      'ball_peen_hammer|مطرقة كروية|Ball-peen hammer|🔨',
      'dead_blow_hammer|مطرقة بلا ارتداد|Dead-blow hammer|🔨',
      'torque_screwdriver|مفك عزم|Torque screwdriver|🪛', 'nut_driver|مفتاح صواميل|Nut driver|🪛',
      'torx_key|مفتاح نجمي|Torx key|🔧', 'hex_key_set|طقم مفاتيح ألن|Hex key set|🔧',
      'pipe_cutter|قاطع أنابيب|Pipe cutter|✂️', 'hand_drill|مثقاب يدوي|Hand drill|🔧',
      'rivet_gun|مسدس برشام|Rivet gun|🔫', 'caulk_gun|مسدس سيليكون|Caulk gun|🔫',
      'heat_gun|مسدس حرارة|Heat gun|🔥', 'soldering_iron|كاوية لحام|Soldering iron|🔥',
      'glue_gun|مسدس غراء|Glue gun|🔫', 'utility_knife|سكين حادة|Utility knife|🔪',
      'c_clamp|مشبك C|C-clamp|🗜️', 'bar_clamp|مشبك قضيبي|Bar clamp|🗜️',
      'spring_clamp|مشبك زنبركي|Spring clamp|🗜️', 'pickup_magnet|مغناطيس التقاط|Pickup magnet|🧲',
      'inspection_mirror|مرآة فحص|Inspection mirror|🪞', 'wrench_rack|حامل مفاتيح|Wrench rack|🧰']),
    ('power2', '🔌 عدة كهربائية محمولة', '🔌 Power tools',
     'عدة كهربائية للتوضيح البصري؛ لا تمثل تشغيلاً حقيقياً.',
     ['angle_grinder|جلاخة يدوية|Angle grinder|🔌', 'cordless_drill|دريل لاسلكي|Cordless drill|🔋',
      'impact_driver|مفك صدمات|Impact driver|🔋', 'jigsaw_tool|منشار ترددي|Jigsaw|🪚',
      'circular_saw|منشار دائري|Circular saw|🪚', 'recip_saw|منشار سيفي|Reciprocating saw|🪚',
      'orbital_sander|صنفرة مدارية|Orbital sander|🧽', 'belt_sander|صنفرة سير|Belt sander|🧽',
      'rotary_tool|أداة دوارة صغيرة|Rotary tool|🌀', 'electric_planer|مسوّاة كهربائية|Electric planer|🪚',
      'rotary_hammer|مطرقة دوارة|Rotary hammer|🔨', 'bench_grinder|مجلخة طاولة|Bench grinder|⚙️',
      'polisher_buffer|آلة تلميع|Polisher|✨', 'nail_gun|مسدس مسامير|Nail gun|🔫',
      'air_ratchet|سقاطة هوائية|Air ratchet|💨', 'electric_screwdriver|مفك كهربائي|Electric screwdriver|🪛',
      'mixer_drill|خلاط دريل|Mixer drill|🌀', 'extension_reel|بكرة وصلة كهرباء|Extension reel|🔌',
      'drill_stand|حامل مثقاب|Drill stand|🛠️', 'battery_pack_tool|بطارية عدة|Tool battery pack|🔋']),
    ('plastic', '🧪 قوالب وتشكيل ونجارة', '🧪 Molding, forming & woodwork',
     'آلة أو جزء قالب للتوضيح البصري؛ لا تمثل عملية تصنيع حقيقية.',
     ['vacuum_former|آلة تشكيل بالتفريغ|Vacuum former|🏭', 'small_extruder|بثاق صغير|Small extruder|🏭',
      'blow_molder|آلة نفخ بلاستيك|Blow molder|🏭',
      'rotational_molder|آلة تشكيل دوراني|Rotational molder|🏭',
      'hot_wire_cutter|قاطع سلك ساخن|Hot-wire cutter|🔥', 'plastic_welder|لحام بلاستيك|Plastic welder|🔥',
      'filament_spool|بكرة خيط طباعة|Filament spool|🧵', 'resin_printer|طابعة راتنج|Resin printer|🖨️',
      'mold_base|قاعدة قالب|Mold base|🧱', 'cavity_insert|إدخال تجويف|Cavity insert|⬛',
      'ejector_pin|دبوس طرد|Ejector pin|📌', 'sprue_bush|جلبة مدخل|Sprue bushing|🔩',
      'cooling_plate|لوح تبريد قالب|Cooling plate|❄️', 'mold_clamp|مشبك قالب|Mold clamp|🗜️',
      'compression_press|مكبس ضغط|Compression press|🏭', 'laminating_press|مكبس تغليف|Laminating press|🏭',
      'edge_bander|آلة لصق حواف|Edge bander|🏭', 'panel_saw|منشار ألواح|Panel saw|🪚',
      'wood_lathe|مخرطة خشب|Wood lathe|🏭', 'thickness_planer|مسوّية سماكة|Thickness planer|🏭',
      'jointer_machine|آلة تسوية حواف|Jointer|🏭', 'dust_collector|مجمع غبار|Dust collector|💨',
      'glue_press|مكبس غراء|Glue press|🗜️']),
    ('hvac', '❄️ تبريد وتكييف ومياه', '❄️ HVAC & water',
     'عنصر تبريد أو مياه للتوضيح البصري؛ لا يمثل دورة حقيقية.',
     ['scroll_compressor|ضاغط سكرول|Scroll compressor|❄️', 'condenser_coil|ملف مكثف|Condenser coil|❄️',
      'evaporator_coil|ملف مبخر|Evaporator coil|❄️', 'expansion_valve_ac|صمام تمدد|Expansion valve|🔺',
      'refrigerant_gauge|مقياس غاز تبريد|Refrigerant gauge|⏲️', 'blower_wheel|عجلة نفخ|Blower wheel|🌀',
      'air_duct|مجرى هواء|Air duct|➖', 'duct_damper|ضلفة تحكم هواء|Duct damper|🔺',
      'vfd_fan|مروحة بمحول تردد|VFD fan|🌀', 'cooling_tower_fill|حشوة برج تبريد|Cooling tower fill|🧱',
      'heat_pump_unit|مضخة حرارية|Heat pump|♨️', 'tank_float_valve|صمام عوامة خزان|Tank float valve|💧',
      'booster_pump_set|مجموعة رفع ضغط|Booster pump set|💧', 'pressure_tank|خزان ضغط|Pressure tank|🛢️',
      'water_filter_housing|بيت فلتر مياه|Water filter housing|💧',
      'ro_membrane|غشاء تناضح عكسي|RO membrane|💧', 'softener_tank|خزان تليين|Softener tank|🛢️',
      'chiller_unit|وحدة تبريد مياه|Chiller unit|❄️', 'fan_coil_unit|وحدة مروحة ملف|Fan coil unit|❄️',
      'thermostat_valve|صمام ثرموستات|Thermostatic valve|🌡️']),
    ('auto2', '🚙 قطع سيارات إضافية', '🚙 More automotive parts',
     'قطعة سيارة للتوضيح البصري؛ لا تمثل محاكاة احتراق أو قيادة حقيقية.',
     ['timing_belt_auto|سير توقيت|Timing belt|➰', 'timing_chain_set|طقم جنزير توقيت|Timing chain set|⛓️',
      'camshaft_auto|عمود كامات|Camshaft|🔩', 'crankshaft_auto|عمود مرفق سيارة|Crankshaft|🔩',
      'rocker_arm_auto|ذراع روكر|Rocker arm|📏', 'piston_ring_set|طقم شنابر|Piston ring set|⭕',
      'con_rod_auto|ذراع توصيل سيارة|Connecting rod|📏', 'oil_pump_auto|مضخة زيت محرك|Engine oil pump|🛢️',
      'air_filter_box|علبة فلتر هواء|Air filter box|💨',
      'oil_filter_spin|فلتر زيت لولبي|Spin-on oil filter|🛢️', 'clutch_disc|دسك قابض|Clutch disc|⭕',
      'auto_flywheel|حدافة سيارة|Auto flywheel|⭕', 'tie_rod_end|رأس عصا توجيه|Tie rod end|🔩',
      'coil_spring_auto|نابض ملفوف|Coil spring|➰', 'sway_bar|عمود توازن|Sway bar|📏',
      'power_steering_pump|مضخة توجيه|Power steering pump|💧', 'alternator_unit|دينامو|Alternator|⚡',
      'turbo_unit|شاحن توربيني|Turbo unit|🌀', 'lug_nut|صامولة عجلة|Lug nut|⬡',
      'thermostat_auto|ثرموستات محرك|Engine thermostat|🌡️']),
    ('storage', '📦 تخزين وتنظيم الورشة', '📦 Shop storage & layout',
     'عنصر تنظيم أو تخزين لتخطيط مساحة الورشة بصرياً.',
     ['shelf_rack|رف تخزين|Storage rack|📚', 'bin_box|صندوق قطع|Parts bin|📦',
      'drawer_unit|وحدة أدراج|Drawer unit|🗄️', 'pegboard|لوح تعليق عدة|Pegboard|🔲',
      'tool_chest_roll|عربة عدة|Rolling tool chest|🧰', 'wall_rack|حامل جداري|Wall rack|🔲',
      'steel_locker|خزانة معدنية|Steel locker|🗄️', 'parts_cabinet|خزانة قطع صغيرة|Parts cabinet|🗄️',
      'drum_rack|حامل براميل|Drum rack|🛢️', 'gas_cylinder_rack|حامل أسطوانات غاز|Gas cylinder rack|🧯',
      'flammable_cabinet|خزانة سوائل قابلة للاشتعال|Flammable cabinet|🔥',
      'work_light_stand|حامل إنارة|Work light stand|💡', 'vise_stand|قاعدة ملزمة|Vise stand|🛠️',
      'anti_fatigue_mat|سجادة مريحة|Anti-fatigue mat|🟫', 'floor_marking|خطوط أرضية|Floor marking|➖',
      'bollard_post|عمود حماية|Bollard|🚧', 'wheel_stop|مصد عجلات|Wheel stop|🚧',
      'trash_bin_shop|سلة مهملات|Waste bin|🗑️', 'bench_stool|كرسي ورشة|Shop stool|🪑']),
]

# ---- قوالب إضافية ----
WS_TEMPLATES += [
    ('speedup', 'زيادة سرعة بالتروس', 'Speed-up gear train', '⏩',
     'المحرك يدير ترساً كبيراً ثم أصغر فأصغر: كل ترس أصغر يدور أسرع من سابقه، فتتضاعف السرعة في آخر الصف.',
     'The motor turns a big gear, then smaller and smaller ones: each smaller gear spins faster, so speed multiplies at the end.'),
    ('gear_same', 'ترس وسيط (نفس الاتجاه)', 'Idler gear (same direction)', '🔁',
     'ثلاثة تروس متساوية بعد المحرك: الترس الوسيط يعكس الاتجاه مرتين فيدور الأخير بنفس اتجاه الأول وبنفس السرعة.',
     'Three equal gears after the motor: the idler flips direction twice, so the last gear turns the same way and speed as the first.'),
    ('belt2', 'حزامان بخطوتين', 'Two-stage belt drive', '➰',
     'بكرة صغيرة تدير بكرة كبيرة بحزام ثم تدير بكرة صغيرة أخرى بحزام ثانٍ: تخفيض ثم زيادة سرعة.',
     'A small pulley drives a big one by belt, which drives another small one by a second belt: reduction then speed-up.'),
    ('chain2', 'سلسلتان بخطوتين', 'Two-stage chain drive', '⛓️',
     'ترس صغير يدير ترساً كبيراً بسلسلة ثم ترساً صغيراً بسلسلة ثانية؛ تتغير السرعة بنسبة نصفي القطر في كل خطوة.',
     'A small gear drives a big one by chain, then a small one by a second chain; speed changes by the radius ratio at each stage.'),
    ('flybrake', 'حدافة بحزام مع فرامل', 'Belt flywheel with brake', '🛑',
     'محرك وحزام وحدافة ثقيلة مع وحدة فرامل: فعّل الفرامل من خصائصها وراقب كيف تتباطأ الحدافة الثقيلة.',
     'A motor, belt and heavy flywheel with a brake unit: activate the brake from its properties and watch the heavy flywheel slow down.'),
    ('twin_cam', 'كامتان بإزاحتين مختلفتين', 'Twin cams, different lift', '🥚',
     'كامتان بإزاحة لامركزية مختلفة تدفعان منزلقين: الإزاحة الأكبر تعطي شوطاً أطول للمنزلق.',
     'Two cams with different eccentricity push two sliders: more eccentricity gives the slider a longer stroke.'),
    ('twin_crank', 'مرفقان بشوطين مختلفين', 'Twin cranks, different stroke', '🔄',
     'مرفقان بطولين مختلفين يحركان منزلقين: المرفق الأطول يعطي شوطاً أكبر للمنزلق.',
     'Two cranks of different lengths move two sliders: the longer crank gives a longer stroke.'),
    ('pendulums', 'بندولات بأطوال مختلفة', 'Pendulums of different lengths', '🕰️',
     'ثلاثة بندولات بأطوال مختلفة: كلما زاد الطول زادت الفترة الزمنية للتأرجح.',
     'Three pendulums of different lengths: the longer the pendulum, the longer its swing period.'),
    ('springs', 'نوابض بثوابت مختلفة', 'Springs with different stiffness', '➰',
     'ثلاثة نوابض بثوابت مرونة مختلفة: النابض الأقسى يهتز أسرع وبسعة أقل.',
     'Three springs with different stiffness: the stiffer spring oscillates faster with a smaller swing.'),
    ('drop_test', 'اختبار سقوط الأجسام', 'Drop test', '⬇️',
     'كرات وثقل بأحجام مختلفة تسقط معاً من نفس الارتفاع؛ غيّر قيمة g من أعلى الشاشة وقارن السقوط.',
     'Balls and a weight of different sizes drop together from the same height; change g at the top and compare.'),
    ('hydro_twin', 'دائرتان هيدروليكيتان', 'Twin hydraulic circuits', '💧',
     'دائرتان متوازيتان بمضختين وصمامين ومكبسين: أغلق صمام إحداهما لإيقافها وتبقى الأخرى تعمل.',
     'Two parallel circuits with two pumps, valves and pistons: close one valve to stop that circuit while the other keeps running.'),
    ('actuator_pair', 'مشغلان خطيان متوازيان', 'Parallel linear actuators', '➡️',
     'مشغلان خطيان بطولين مختلفين يدفعان منزلقين حتى يلمسا مفتاحين حديين.',
     'Two linear actuators of different length push two sliders until they touch two limit switches.'),
    ('worm_chain', 'تخفيض دودي ثم سلسلة', 'Worm reduction then chain', '🐛',
     'ترس دودي يعطي تخفيضاً كبيراً ثم سلسلة تنقل الحركة إلى ترس آخر: تخفيض مركب من نوعين مختلفين.',
     'A worm gives a big reduction, then a chain carries the motion to another gear: a compound reduction of two kinds.'),
]


# ---- مجموعات قطع إضافية ----
WS_GROUPS += [
    ('gears2', '⚙️ تروس وأعمدة متنوعة', '⚙️ Gear & shaft varieties',
     'ترس أو عمود للتوضيح البصري؛ للمحاكاة الفعلية استخدم الترس والحزام والسلسلة.',
     ['herringbone_gear|ترس سهمي|Herringbone gear|⚙️', 'internal_ring_gear|ترس داخلي|Internal ring gear|⭕',
      'spline_shaft|عمود مجرّى|Spline shaft|📏', 'miter_gear|ترس ميتر|Miter gear|📐',
      'pin_gear|ترس دبابيس|Pin gear|⚙️', 'lantern_gear|ترس فانوسي|Lantern gear|🏮',
      'sector_gear|ترس قطاعي|Sector gear|◔', 'worm_shaft|عمود دودي|Worm shaft|🐛',
      'gear_shaft_combo|عمود بترس|Gear shaft|🔩', 'keyed_shaft|عمود بخابور|Keyed shaft|🔩',
      'crank_pin|مسمار مرفق|Crank pin|📍', 'splined_coupling|وصلة مجرّاة|Splined coupling|🔗',
      'timing_belt_pulley|بكرة سير توقيت|Timing belt pulley|⚙️',
      'multi_groove_pulley|بكرة متعددة المجاري|Multi-groove pulley|⚙️',
      'crowned_pulley|بكرة محدبة|Crowned pulley|⚙️', 'sprocket_hub|محور مسنن سلسلة|Sprocket hub|⚙️',
      'gear_rack_pair|زوج ترس وجريدة|Gear-rack pair|📏', 'bevel_pair_set|زوج مخروطي|Bevel pair set|📐',
      'gear_train_frame|إطار قطار تروس|Gear train frame|🧱']),
    ('spring2', '➰ نوابض وتخميد ومطاط', '➰ Springs, damping & rubber',
     'نابض أو عنصر تخميد للتوضيح البصري.',
     ['tension_spring|نابض شد|Extension spring|➰',
      'constant_force_spring|نابض قوة ثابتة|Constant-force spring|🧻',
      'clock_spring|نابض ساعة|Clock spring|🌀', 'leaf_spring_stack|حزمة نوابض ورقية|Leaf spring stack|➰',
      'rubber_bushing|جلبة مطاط|Rubber bushing|⭕',
      'rubber_mount_block|كتلة تثبيت مطاطية|Rubber mount block|⬛',
      'polyurethane_bumper|مصد بولي يوريثان|Polyurethane bumper|⬛', 'foam_pad|وسادة إسفنج|Foam pad|⬜',
      'air_spring|نابض هوائي|Air spring|💨', 'viscous_damper|مخمّد لزج|Viscous damper|💧',
      'tuned_mass_damper|مخمّد كتلة مضبوطة|Tuned mass damper|⚖️',
      'friction_damper|مخمّد احتكاكي|Friction damper|🛑', 'spring_plunger|مكبس نابضي|Spring plunger|📌',
      'detent_ball|كرة تثبيت|Detent ball|⚪', 'bellville_stack|رصة صحون|Belleville stack|⭕']),
    ('foundry', '🔥 سباكة ومعالجة حرارية', '🔥 Foundry & heat treatment',
     'معدة سباكة أو معالجة حرارية للتوضيح البصري؛ لا تمثل عملية حقيقية.',
     ['induction_furnace|فرن حثي|Induction furnace|🔥', 'crucible_pot|بودقة|Crucible|🏺',
      'ladle_pour|مغرفة صب|Pouring ladle|🥄', 'sand_mold_box|صندوق قالب رملي|Sand mold box|🧱',
      'core_box|صندوق قلب سباكة|Core box|🧱', 'pattern_plate|لوح نموذج|Pattern plate|⬛',
      'riser_sprue|مدخل صب|Sprue & riser|🔻', 'tempering_oven|فرن تطبيع|Tempering oven|♨️',
      'quench_tank|حوض تبريد سريع|Quench tank|💧', 'annealing_furnace|فرن تلدين|Annealing furnace|♨️',
      'carburizing_box|صندوق كربنة|Carburizing box|📦', 'hardening_fixture|عدة تصليد|Hardening fixture|🧱',
      'tongs_forge|ملقط حدادة|Forge tongs|🗜️', 'swage_block|كتلة تشكيل|Swage block|⬛',
      'power_hammer|مطرقة قدرة|Power hammer|🔨', 'drop_forge_die|قالب مطرقة سقوط|Drop forge die|⬛',
      'die_cast_machine|آلة سباكة ضغط|Die-casting machine|🏭',
      'centrifugal_caster|آلة سباكة طرد مركزي|Centrifugal caster|🏭',
      'shot_blast_cabinet|كابينة رمل|Shot blast cabinet|💨',
      'thermocouple_probe|مجس حرارة|Thermocouple probe|🌡️', 'pyrometer|مقياس حرارة عالية|Pyrometer|🌡️',
      'refractory_brick|طوب حراري|Refractory brick|🧱']),
    ('finish', '🎨 دهان وتشطيب', '🎨 Painting & finishing',
     'معدة دهان أو تشطيب للتوضيح البصري.',
     ['spray_booth|كابينة رش|Spray booth|🎨', 'powder_gun|مسدس بودرة|Powder coating gun|🔫',
      'curing_oven|فرن تجفيف|Curing oven|♨️', 'paint_mixer|خلاط دهان|Paint mixer|🌀',
      'paint_gun_hvlp|مسدس دهان HVLP|HVLP spray gun|🔫',
      'airless_sprayer|مرذاذ بدون هواء|Airless sprayer|💨', 'paint_pot|وعاء ضغط دهان|Paint pressure pot|🛢️',
      'masking_stand|حامل شريط لاصق|Masking stand|🧻', 'sanding_block|قالب صنفرة|Sanding block|🧽',
      'buffing_wheel|عجلة تلميع|Buffing wheel|⭕', 'polishing_motor|محرك تلميع|Polishing motor|⚙️',
      'degreasing_tank|حوض إزالة شحوم|Degreasing tank|🧼', 'pickling_tank|حوض تنظيف حمضي|Pickling tank|🧪',
      'electroplating_tank|حوض طلاء كهربائي|Electroplating tank|⚡',
      'anodizing_tank|حوض أنودة|Anodizing tank|⚡', 'rinse_station|محطة غسيل|Rinse station|💧',
      'drying_rack|حامل تجفيف|Drying rack|🔲', 'paint_hanger|علاقة دهان|Paint hanger|🪝',
      'touch_up_pen|قلم ترميم|Touch-up pen|🖊️',
      'thickness_coating_gauge|مقياس سماكة طلاء|Coating thickness gauge|📏']),
    ('agri2', '🚜 زراعة ومعدات ثقيلة', '🚜 Agriculture & heavy equipment',
     'معدة زراعية أو ثقيلة للتوضيح البصري؛ لا تمثل حسابات حقيقية.',
     ['tractor_body|جرار|Tractor|🚜', 'plow_unit|محراث|Plow unit|🚜', 'seed_planter|بذّارة|Seed planter|🌱',
      'combine_header|رأس حصادة|Combine header|🌾', 'baler_unit|مكبس تبن|Baler|🌾',
      'hay_rake|مشط قش|Hay rake|🌾', 'sprayer_boom|ذراع رش|Sprayer boom|💦',
      'irrigation_pump_set|مجموعة ضخ ري|Irrigation pump set|💧', 'grain_auger|لولب حبوب|Grain auger|🌀',
      'silo_unloader|مفرغ صومعة|Silo unloader|🌾', 'excavator_bucket|جاروف حفارة|Excavator bucket|🚧',
      'excavator_boom|ذراع حفارة|Excavator boom|🏗️', 'bulldozer_blade|شفرة بلدوزر|Bulldozer blade|🚧',
      'loader_bucket|جاروف لودر|Loader bucket|🚧', 'dump_bed|صندوق قلاب|Dump bed|🚚',
      'hydraulic_breaker|مطرقة هيدروليكية|Hydraulic breaker|🔨',
      'concrete_mixer_drum|طبل خلاطة خرسانة|Concrete mixer drum|🌀',
      'concrete_pump_boom|ذراع مضخة خرسانة|Concrete pump boom|🏗️',
      'road_roller_drum|أسطوانة مدحلة|Road roller drum|⭕', 'track_link_set|وصلات جنزير|Track link set|⛓️',
      'crusher_jaw|فك كسارة|Crusher jaw|🪨', 'hopper_feeder|مغذي قادوس|Hopper feeder|🔻']),
    ('marine2', '⚓ بحري وطيران', '⚓ Marine & aviation',
     'قطعة بحرية أو جوية للتوضيح البصري؛ لا تمثل محاكاة ملاحة أو طيران.',
     ['ship_propeller_blade|ريشة مروحة سفينة|Ship propeller blade|⚓', 'stern_tube|أنبوب ذيل|Stern tube|📏',
      'rudder_stock|عمود دفة|Rudder stock|📏', 'deck_winch|ونش سطح|Deck winch|⚓',
      'capstan_drum|أسطوانة كابستان|Capstan|⚓', 'bilge_pump|مضخة قاع|Bilge pump|💧',
      'ballast_valve|صمام توازن|Ballast valve|🔺',
      'sea_chest_strainer|مصفاة مدخل مياه|Sea chest strainer|🧲',
      'engine_room_gauge|مقياس غرفة محركات|Engine room gauge|⏲️',
      'davit_arm|ذراع إنزال قوارب|Davit arm|🏗️', 'mooring_bollard|حامل ربط|Mooring bollard|⚓',
      'fairlead|موجه حبل|Fairlead|⭕', 'aircraft_propeller|مروحة طائرة|Aircraft propeller|✈️',
      'landing_gear_strut|عمود هبوط طائرة|Landing gear strut|✈️',
      'flap_actuator|مشغل جنيح|Flap actuator|✈️', 'aileron_linkage|وصلة جنيح|Aileron linkage|🔗',
      'turbofan_blade|ريشة توربوفان|Turbofan blade|🌀', 'jet_nozzle|فوهة نفاثة|Jet nozzle|🚀',
      'fuel_tank_wing|خزان وقود جناح|Wing fuel tank|⛽',
      'helicopter_rotor_head|رأس دوار مروحية|Helicopter rotor head|🚁',
      'swashplate|صفيحة مائلة|Swashplate|⭕', 'pitot_tube|أنبوب بيتو|Pitot tube|📏']),
    ('testing', '🔬 اختبار مواد ومعامل', '🔬 Material testing & labs',
     'جهاز اختبار للتوضيح البصري؛ لا ينتج قراءات حقيقية.',
     ['tensile_tester|جهاز شد|Tensile tester|🔬',
      'compression_tester_mat|جهاز اختبار ضغط|Compression test machine|🔬',
      'impact_tester|جهاز صدمة شاربي|Charpy impact tester|🔨', 'fatigue_tester|جهاز كلال|Fatigue tester|🔄',
      'rockwell_tester|صلادة روكويل|Rockwell tester|🔬', 'brinell_tester|صلادة برينل|Brinell tester|🔬',
      'microscope_metal|مجهر معادن|Metallurgical microscope|🔬',
      'specimen_grinder|مجلخة عينات|Specimen grinder|⭕', 'specimen_mount|مثبّت عينات|Specimen mount|🧱',
      'extensometer|مقياس استطالة|Extensometer|📏', 'torsion_tester|جهاز اختبار لي|Torsion tester|🔄',
      'bend_tester|جهاز اختبار ثني|Bend tester|📐', 'vibration_table|طاولة اهتزاز|Vibration table|📳',
      'thermal_chamber|غرفة حرارية|Thermal chamber|🌡️',
      'salt_spray_chamber|غرفة رذاذ ملحي|Salt spray chamber|🧂',
      'ultrasonic_flaw|كاشف عيوب بالموجات|Ultrasonic flaw detector|📡',
      'magnetic_particle|كاشف جسيمات مغناطيسية|Magnetic particle tester|🧲',
      'dye_penetrant_kit|عدة سائل نافذ|Dye penetrant kit|🧪',
      'xray_cabinet|كابينة أشعة سينية|X-ray cabinet|☢️', 'load_frame|إطار تحميل|Load frame|🧱',
      'lab_balance|ميزان مختبر|Lab balance|⚖️', 'data_logger|مسجل بيانات|Data logger|📟']),
    ('lube2', '🛢️ تشحيم وسوائل', '🛢️ Lubrication & fluids',
     'عنصر تشحيم أو سوائل للتوضيح البصري.',
     ['lube_distributor|موزع تشحيم|Lube distributor|🔀', 'oil_mist_unit|وحدة رذاذ زيت|Oil mist unit|💨',
      'drip_oiler|مزيتة تنقيط|Drip oiler|💧', 'wick_oiler|مزيتة فتيل|Wick oiler|🕯️',
      'oil_bath_housing|بيت حمام زيت|Oil bath housing|🛢️', 'coolant_pump|مضخة سائل تبريد|Coolant pump|💧',
      'mist_coolant_nozzle|فوهة رذاذ تبريد|Mist coolant nozzle|💨', 'oil_skimmer|كاشط زيت|Oil skimmer|🧽',
      'filter_paper_roll|لفة ورق ترشيح|Filter paper roll|🧻', 'oil_drum_pump|مضخة براميل زيت|Drum pump|🛢️',
      'oil_dispenser_reel|موزع زيت بمقصورة|Oil dispenser reel|🛢️',
      'waste_oil_tank|خزان زيت مستعمل|Waste oil tank|🛢️', 'viscosity_cup|كأس لزوجة|Viscosity cup|🥤',
      'oil_analysis_kit|عدة تحليل زيت|Oil analysis kit|🧪',
      'flow_indicator_oil|مؤشر تدفق زيت|Oil flow indicator|💧', 'breather_cap|غطاء تهوية|Breather cap|⭕',
      'magnetic_drain_plug|سدادة تصريف مغناطيسية|Magnetic drain plug|🧲']),
    ('robot2', '🤖 روبوتات وأتمتة إضافية', '🤖 More robotics & automation',
     'عنصر أتمتة أو روبوت للتوضيح البصري؛ للمحاكاة الفعلية استخدم عناصر الروبوت الأساسية.',
     ['scara_arm|ذراع سكارا|SCARA arm|🤖', 'delta_robot|روبوت دلتا|Delta robot|🤖',
      'cartesian_gantry|روبوت ديكارتي|Cartesian gantry|🤖',
      'pick_place_head|رأس التقاط ووضع|Pick-and-place head|🤖',
      'suction_cup_set|طقم كؤوس شفط|Suction cup set|💨', 'parallel_jaw|فكّان متوازيان|Parallel jaw|🗜️',
      'soft_gripper|قابض مرن|Soft gripper|🖐️', 'force_torque_sensor|حساس قوة وعزم|Force-torque sensor|📡',
      'vision_camera|كاميرا رؤية|Vision camera|📷', 'barcode_scanner|قارئ باركود|Barcode scanner|📡',
      'rfid_reader|قارئ RFID|RFID reader|📡', 'safety_laser_scanner|ماسح ليزر أمان|Safety laser scanner|🔴',
      'agv_chassis|هيكل مركبة آلية|AGV chassis|🚗', 'palletizer_arm|ذراع تحميل منصات|Palletizer arm|🤖',
      'part_feeder_bowl|وعاء تغذية|Bowl feeder|🥣',
      'rotary_index_table|طاولة تقسيم دوارة|Rotary index table|⭕',
      'linear_module|وحدة خطية|Linear module|📏',
      'pneumatic_gripper_small|قابض هوائي صغير|Small pneumatic gripper|💨',
      'cable_chain_robot|سلسلة كابلات روبوت|Robot cable chain|⛓️',
      'robot_teach_pendant|وحدة تعليم روبوت|Teach pendant|🎛️',
      'conveyor_sorter|فارز ناقل|Conveyor sorter|🔀', 'cobot_base|قاعدة روبوت تعاوني|Cobot base|🤖']),
    ('clean2', '🧼 تنظيف وصناعة عامة', '🧼 Cleaning & general industry',
     'معدة تنظيف أو صناعة عامة للتوضيح البصري.',
     ['pressure_washer|غسالة ضغط|Pressure washer|💦', 'steam_cleaner|منظف بخار|Steam cleaner|♨️',
      'floor_scrubber|ماكينة تنظيف أرض|Floor scrubber|🧽',
      'industrial_vacuum|مكنسة صناعية|Industrial vacuum|💨', 'air_scrubber|منقي هواء|Air scrubber|💨',
      'dry_ice_blaster|منظف ثلج جاف|Dry ice blaster|❄️',
      'abrasive_blaster|آلة رمل كاشطة|Abrasive blaster|💨', 'wash_cabinet|كابينة غسيل|Wash cabinet|🧼',
      'labeling_machine|آلة لصق ملصقات|Labeling machine|🏷️',
      'strapping_tool|أداة ربط شرائط|Strapping tool|📦', 'stretch_wrapper|آلة تغليف|Stretch wrapper|📦',
      'carton_sealer|آلة إغلاق كراتين|Carton sealer|📦', 'bag_filler|آلة تعبئة أكياس|Bag filler|📦',
      'bottle_capper|آلة إغلاق قوارير|Bottle capper|🍾', 'filling_nozzle|فوهة تعبئة|Filling nozzle|💧',
      'weigh_scale_platform|ميزان منصة|Platform scale|⚖️', 'roller_table|طاولة بكرات|Roller table|⚙️',
      'turntable_pallet|قاعدة دوارة|Turntable|⭕', 'scissor_gate|بوابة مقصية|Scissor gate|🚧',
      'roll_up_door|باب رول|Roll-up door|🚪']),
]

# ---- قوالب إضافية ----
WS_TEMPLATES += [
    ('reduction3', 'تخفيض مزدوج بالتروس', 'Double gear reduction', '⏬',
     'المحرك يدير ترساً صغيراً يتعشق بكبير، ثم صغير يتعشق بكبير آخر: تخفيض السرعة يتضاعف في الخطوتين.',
     'The motor turns a small gear meshed with a big one, then a small one with another big: the reduction multiplies over the two stages.'),
    ('chain3', 'ثلاث خطوات بالسلسلة', 'Three-gear chain line', '⛓️',
     'ثلاثة تروس على خط واحد تربطها سلسلتان: كل ترس يدور بحسب نصف قطره مقارنةً بجاره.',
     'Three gears in a line linked by two chains: each turns according to its radius relative to its neighbour.'),
    ('pendulum_angles', 'بندولات بزوايا بدء مختلفة', 'Pendulums, different start angles', '🕰️',
     'ثلاثة بندولات بنفس الطول وزوايا بدء مختلفة: قارن الفترة الزمنية لكل منها.',
     'Three equal-length pendulums released from different angles: compare their periods.'),
    ('springs_rest', 'نوابض بأطوال مختلفة', 'Springs of different rest length', '➰',
     'ثلاثة نوابض بنفس الصلابة وأطوال راحة مختلفة: يظهر الفرق في موضع الاستقرار والتأرجح.',
     'Three springs of equal stiffness but different rest length: compare their equilibrium and swing.'),
    ('drop_heights', 'سقوط من ارتفاعات مختلفة', 'Drops from different heights', '⬇️',
     'كرات متماثلة تُترك من ارتفاعات مختلفة: لاحظ اختلاف زمن الوصول إلى الأرض.',
     'Identical balls released from different heights: notice the different landing times.'),
    ('crank_speed', 'مرفقان بسرعتين مختلفتين', 'Twin cranks, different speed', '🔄',
     'مرفقان بالطول نفسه وسرعتين مختلفتين يحركان منزلقين: الأسرع يكرر الشوط أكثر.',
     'Two equal cranks at different speeds move two sliders: the faster one repeats its stroke more often.'),
    ('cam_speed', 'كامتان بسرعتين مختلفتين', 'Twin cams, different speed', '🥚',
     'كامتان متماثلتان بسرعتين مختلفتين تدفعان منزلقين: قارن تردد الحركة.',
     'Two identical cams at different speeds push two sliders: compare the motion frequency.'),
    ('flywheel_twin', 'حدافتان خفيفة وثقيلة', 'Light vs heavy flywheel', '🎡',
     'محركان يديران حدافة خفيفة وأخرى ثقيلة بحزام: الثقيلة تتسارع أبطأ وتحافظ على سرعتها أكثر.',
     'Two motors drive a light and a heavy flywheel by belt: the heavy one accelerates slower and holds speed longer.'),
    ('gear_compare', 'محركان بسرعتين مختلفتين', 'Two motors, two speeds', '⚙️',
     'صفّان متماثلان من محرك وترسين بسرعتي محرك مختلفتين: قارن دوران التروس.',
     'Two identical rows of a motor and two gears with different motor speeds: compare gear rotation.'),
    ('belt_equal', 'حزام بنسبة 1:1', '1:1 belt drive', '🟰',
     'بكرتان متساويتان بحزام: تدوران بنفس السرعة وبنفس الاتجاه.',
     'Two equal pulleys with a belt: they turn at the same speed in the same direction.'),
    ('belt_speedup', 'حزام لزيادة السرعة', 'Belt speed-up', '⏩',
     'بكرة كبيرة على المحرك تدير بكرة صغيرة بحزام: تدور الصغيرة أسرع.',
     'A big pulley on the motor drives a small one by belt: the small one spins faster.'),
    ('bevel_chain', 'مخروطي ثم سلسلة', 'Bevel then chain', '📐',
     'ترسان مخروطيان ثم سلسلة تنقل الحركة إلى ترس آخر بنسبة نصفي القطر.',
     'Two bevel gears then a chain carrying the motion to another gear by the radius ratio.'),
]

WS_UI_STRINGS = [
    ("🔧 قوالب الورشة الجاهزة", "🔧 Ready-made workshop templates"),
    ("🧩 قطع الورشة (اضغط للفتح والإغلاق)", "🧩 Workshop parts (tap to open/close)"),
    ("🔧 ورشة الميكانيك", "🔧 Mechanics workshop"),
]

WORKSHOP_JS = r'''
/* ورشة الميكانيك: قطع جديدة وقوالب جاهزة. يُحمَّل بعد robot_parts.js و robot_physics.js */
(function () {
  "use strict";
  var GROUPS = __WS_GROUPS__;
  var TPLS = __WS_TPLS__;
  window.WS_ICONS = window.WS_ICONS || {};

  GROUPS.forEach(function (g) {
    g.items.forEach(function (it) {
      if (TYPES.indexOf(it[0]) < 0) TYPES.push(it[0]);
      NAMES[it[0]] = it[1];
      WS_ICONS[it[0]] = it[3];
      if (!HINTS[it[0]]) HINTS[it[0]] = g.hint;
    });
  });

  // ------------------------------------------------------------ أدوات البناء
  function lay(designW) {
    var s = Math.max(0.45, Math.min(1, (W - 24) / designW));
    return { s: s, z: function (v) { return Math.max(8, Math.round(v * s)); } };
  }
  function P(t, x, y, o) { var b = mk(t, x, y, o || {}); bodies.push(b); return b; }

  // صف أجسام دائرية على خط أفقي؛ كل عنصر يلامس سابقه (مسافة = مجموع الأنصاف + 6) إلا إذا حُدد dx
  function seq(items, y, o) {
    var i, tot = 0, out = [], x, prev = null, it, dx;
    for (i = 0; i < items.length; i++) {
      it = items[i];
      if (i === 0) dx = 0; else dx = (it.dx !== undefined) ? it.dx : (items[i - 1].r + it.r + 6);
      tot += dx;
    }
    tot += items[0].r + items[items.length - 1].r;
    x = (W - tot) / 2 + items[0].r;
    for (i = 0; i < items.length; i++) {
      it = items[i];
      if (i > 0) x += (it.dx !== undefined) ? it.dx : (items[i - 1].r + it.r + 6);
      var oo = it.o || {}; oo.size = it.r;
      out.push(P(it.t, x, y, oo));
    }
    return out;
  }

  function link(kind, a, c) {          // حزام/سلسلة بين مركزي عنصرين دوارين
    var b = P(kind, a.x, a.y, {});
    b.ex = c.x; b.ey = c.y; b.ox = b.x; b.oy = b.y; b.eox = b.ex; b.eoy = b.ey;
    tryAttach(b, "a"); tryAttach(b, "b");
    return b;
  }

  function rod(ax, ay, bx, by, len) {
    var b = P("rod", ax, ay, { len: len });
    b.ex = bx; b.ey = by; b.ox = b.x; b.oy = b.y; b.eox = b.ex; b.eoy = b.ey;
    return b;
  }

  // ------------------------------------------------------------ القوالب
  var BUILD = {
    gears3: function (cy) {
      var L = lay(300), z = L.z;
      return seq([{ t: "motor", r: z(24) }, { t: "gear", r: z(34) }, { t: "gear", r: z(18) },
                  { t: "gear", r: z(40) }, { t: "gear", r: z(20) }], cy)[0];
    },
    belt: function (cy) {
      var L = lay(240), z = L.z;
      var r = seq([{ t: "motor", r: z(22) }, { t: "pulley", r: z(16) }, { t: "pulley", r: z(40), dx: z(125) }], cy);
      link("belt", r[1], r[2]); return r[0];
    },
    chain: function (cy) {
      var L = lay(240), z = L.z;
      var r = seq([{ t: "motor", r: z(22) }, { t: "gear", r: z(20) }, { t: "gear", r: z(44), dx: z(130) }], cy);
      link("chain", r[1], r[2]); return r[0];
    },
    flybelt: function (cy) {
      var L = lay(250), z = L.z;
      var r = seq([{ t: "motor", r: z(22) }, { t: "pulley", r: z(16) }, { t: "flywheel", r: z(40), dx: z(135) }], cy);
      link("belt", r[1], r[2]); return r[0];
    },
    crank: function (cy) {
      var L = lay(270), z = L.z, cl = z(36), rl = z(100), ss = z(12), tl = 2 * (cl + ss) + 14;
      var total = cl + rl + tl / 2 + cl, x0 = (W - total) / 2 + cl;
      var c = P("crank", x0, cy, { len: cl, size: z(10), rpm: 30 });
      var s = P("slider", x0 + rl, cy, { size: ss, len: tl, k: 0 });
      var r = rod(x0 + cl, cy, s.x, cy, rl);
      tryAttach(r, "a"); tryAttach(r, "b");
      return c;
    },
    boxer: function (cy) {
      var L = lay(330), z = L.z, cl = z(30), rl = z(90), ss = z(12), tl = 2 * (cl + ss) + 14, x0 = W / 2;
      var c = P("crank", x0, cy, { len: cl, size: z(10), rpm: 30 });
      var s1 = P("slider", x0 + rl, cy, { size: ss, len: tl, k: 0 });
      var s2 = P("slider", x0 - rl, cy, { size: ss, len: tl, k: 0 });
      var r1 = rod(x0 + cl, cy, s1.x, cy, rl), r2 = rod(x0 - cl, cy, s2.x, cy, rl);
      r1.at = { id: c.id, d: c.len, a: 0 };
      r2.at = { id: c.id, d: c.len, a: Math.PI };
      tryAttach(r1, "b"); tryAttach(r2, "b");
      return c;
    },
    rack: function (cy) {
      // المحرك فوق الترس (لا يلامس الجريدة)؛ الجريدة تبدأ من طرفها الأيسر وتتحرك يميناً أثناء التعشيق
      var L = lay(200), z = L.z, gs = z(30), ms = z(22), rl = z(150);
      var gx = W / 2, gy = cy + z(10);
      var m = P("motor", gx, gy - (ms + gs + 6), { size: ms, rpm: 12 });
      P("gear", gx, gy, { size: gs });
      P("rack", gx - rl / 2 + 10, gy + gs + 11, { len: rl });
      return m;
    },
    worm: function (cy) {
      var L = lay(240), z = L.z;
      return seq([{ t: "motor", r: z(22) }, { t: "worm", r: z(16) }, { t: "gear", r: z(40) }, { t: "gear", r: z(22) }], cy)[0];
    },
    bevel: function (cy) {
      var L = lay(250), z = L.z;
      return seq([{ t: "motor", r: z(22) }, { t: "bevel", r: z(30) }, { t: "bevel", r: z(20) }, { t: "gear", r: z(34) }], cy)[0];
    },
    branch: function (cy) {
      var L = lay(170), z = L.z, a = z(30), o = z(20), ms = z(22), x = W / 2;
      var m = P("motor", x - (ms + a + 6), cy, { size: ms, rpm: 20 });
      P("gear", x, cy, { size: a });
      P("gear", x + a + o + 6, cy, { size: o });
      P("gear", x, cy - (a + o + 6), { size: o });
      P("gear", x, cy + (a + o + 6), { size: o });
      return m;
    },
    clutch: function (cy) {
      var L = lay(260), z = L.z;
      var r = seq([{ t: "motor", r: z(22) }, { t: "gear", r: z(30) }, { t: "gear", r: z(30) }, { t: "gear", r: z(24) }], cy);
      P("clutch", (r[1].x + r[2].x) / 2, cy, { size: z(12), state: true });
      return r[0];
    },
    brake: function (cy) {
      var L = lay(190), z = L.z;
      var r = seq([{ t: "motor", r: z(22) }, { t: "flywheel", r: z(42) }], cy);
      var bs = z(14);
      P("brake", r[1].x, r[1].y - r[1].size - bs - 4, { size: bs, state: true });
      return r[0];
    },
    hydro: function (cy) {
      var L = lay(260), z = L.z, ps = z(20), pl = z(56), ss = z(14), sr = z(10), travel = pl / 2 - 6;
      var tl = 2 * (travel + ss) + 24;
      var total = z(100) + ps + pl + 2 * ss + travel + 2 * sr, x0 = (W - total) / 2 + z(100) + ps;
      var pump = P("pump", x0 - z(100), cy, { size: ps, rpm: 30 });
      P("valve", x0 - z(50), cy, { size: z(12), state: true });
      P("piston", x0, cy, { len: pl });
      var sx = x0 + pl + ss;
      P("slider", sx, cy, { size: ss, len: tl, k: 40 });
      P("limit_switch", sx + ss + travel + sr - 3, cy, { size: sr });
      return pump;
    },
    actuator: function (cy) {
      var L = lay(260), z = L.z, rest = z(40), len = z(90), ss = z(14), sr = z(10), travel = len - rest - 6;
      var tl = 2 * (travel + ss) + 24;
      var total = len + 2 * ss + 6 + travel + 2 * sr, x0 = (W - total) / 2;
      var a = P("actuator", x0, cy, { rest: rest, len: len, deg: 0 });
      var sx = x0 + rest + ss + 6;
      P("slider", sx, cy, { size: ss, len: tl, k: 40 });
      P("limit_switch", sx + ss + travel + sr - 3, cy, { size: sr });
      return a;
    },
    cam: function (cy) {
      var L = lay(200), z = L.z, cs = z(26), ec = z(12), ss = z(14), tl = 2 * (ec + ss) + 30;
      var total = cs + ec + cs + 2 * ss + tl / 2, x0 = (W - total) / 2 + cs;
      var c = P("cam", x0, cy, { size: cs, ecc: ec, rpm: 30 });
      P("slider", x0 + cs + ss + 1, cy, { size: ss, len: tl, k: 40 });
      return c;
    },

    speedup: function (cy) {
      var L = lay(320), z = L.z;
      return seq([{ t: "motor", r: z(22) }, { t: "gear", r: z(44) }, { t: "gear", r: z(24) },
                  { t: "gear", r: z(38) }, { t: "gear", r: z(16) }], cy)[0];
    },
    gear_same: function (cy) {
      var L = lay(240), z = L.z;
      return seq([{ t: "motor", r: z(22) }, { t: "gear", r: z(26) }, { t: "gear", r: z(26) }, { t: "gear", r: z(26) }], cy)[0];
    },
    belt2: function (cy) {
      var L = lay(340), z = L.z;
      var r = seq([{ t: "motor", r: z(22) }, { t: "pulley", r: z(14) }, { t: "pulley", r: z(36), dx: z(105) },
                   { t: "pulley", r: z(14), dx: z(95) }], cy);
      link("belt", r[1], r[2]); link("belt", r[2], r[3]); return r[0];
    },
    chain2: function (cy) {
      var L = lay(340), z = L.z;
      var r = seq([{ t: "motor", r: z(22) }, { t: "gear", r: z(18) }, { t: "gear", r: z(40), dx: z(110) },
                   { t: "gear", r: z(18), dx: z(100) }], cy);
      link("chain", r[1], r[2]); link("chain", r[2], r[3]); return r[0];
    },
    flybrake: function (cy) {
      var L = lay(260), z = L.z;
      var r = seq([{ t: "motor", r: z(22) }, { t: "pulley", r: z(16) }, { t: "flywheel", r: z(40), dx: z(135) }], cy);
      link("belt", r[1], r[2]);
      var bs = z(14);
      P("brake", r[2].x, r[2].y - r[2].size - bs - 4, { size: bs, state: true });
      return r[0];
    },
    twin_cam: function (cy) {
      var L = lay(210), z = L.z, cs = z(24), ss = z(13), gap = z(58), first = null;
      [{ ec: z(8), rpm: 30, y: cy - gap }, { ec: z(16), rpm: 30, y: cy + gap }].forEach(function (cfg) {
        var tl = 2 * (cfg.ec + ss) + 30, total = cs + cfg.ec + cs + 2 * ss + tl / 2, x0 = (W - total) / 2 + cs;
        var c = P("cam", x0, cfg.y, { size: cs, ecc: cfg.ec, rpm: cfg.rpm });
        P("slider", x0 + cs + ss + 1, cfg.y, { size: ss, len: tl, k: 40 });
        if (!first) first = c;
      });
      return first;
    },
    twin_crank: function (cy) {
      var L = lay(280), z = L.z, rl = z(100), ss = z(11), gap = z(52), first = null;
      [{ cl: z(24), y: cy - gap }, { cl: z(42), y: cy + gap }].forEach(function (cfg) {
        var tl = 2 * (cfg.cl + ss) + 14, total = cfg.cl + rl + tl / 2 + cfg.cl, x0 = (W - total) / 2 + cfg.cl;
        var c = P("crank", x0, cfg.y, { len: cfg.cl, size: z(9), rpm: 30 });
        var s = P("slider", x0 + rl, cfg.y, { size: ss, len: tl, k: 0 });
        var r = rod(x0 + cfg.cl, cfg.y, s.x, cfg.y, rl);
        tryAttach(r, "a"); tryAttach(r, "b");
        if (!first) first = c;
      });
      return first;
    },
    pendulums: function (cy) {
      var L = lay(300), z = L.z, gap = z(90), first = null;
      [60, 100, 150].forEach(function (len, i) {
        var p = P("pendulum", W / 2 + (i - 1) * gap, 40, { len: z(len), th: 0.7 });
        if (!first) first = p;
      });
      return first;
    },
    springs: function (cy) {
      var L = lay(300), z = L.z, gap = z(90), first = null;
      [25, 60, 130].forEach(function (k, i) {
        var s = P("spring", W / 2 + (i - 1) * gap, 40, { k: k });
        if (!first) first = s;
      });
      return first;
    },
    drop_test: function (cy) {
      var L = lay(300), z = L.z, gap = z(70), first = null;
      [{ t: "ball", s: 12 }, { t: "ball", s: 20 }, { t: "ball", s: 28 }, { t: "weight", s: 18 }].forEach(function (it, i) {
        var b = P(it.t, W / 2 + (i - 1.5) * gap, 50, { size: z(it.s) });
        if (!first) first = b;
      });
      return first;
    },
    hydro_twin: function (cy) {
      var L = lay(260), z = L.z, ps = z(18), pl = z(50), ss = z(12), sr = z(9), travel = pl / 2 - 6, gap = z(48), first = null;
      var tl = 2 * (travel + ss) + 24;
      var total = z(100) + ps + pl + 2 * ss + travel + 2 * sr, x0 = (W - total) / 2 + z(100) + ps;
      [cy - gap, cy + gap].forEach(function (yy) {
        var pump = P("pump", x0 - z(100), yy, { size: ps, rpm: 30 });
        P("valve", x0 - z(50), yy, { size: z(11), state: true });
        P("piston", x0, yy, { len: pl });
        var sx = x0 + pl + ss;
        P("slider", sx, yy, { size: ss, len: tl, k: 40 });
        P("limit_switch", sx + ss + travel + sr - 3, yy, { size: sr });
        if (!first) first = pump;
      });
      return first;
    },
    actuator_pair: function (cy) {
      var L = lay(260), z = L.z, ss = z(12), sr = z(9), gap = z(46), first = null;
      [{ rest: z(36), len: z(80), y: cy - gap }, { rest: z(44), len: z(110), y: cy + gap }].forEach(function (cfg) {
        var travel = cfg.len - cfg.rest - 6, tl = 2 * (travel + ss) + 24;
        var total = cfg.len + 2 * ss + 6 + travel + 2 * sr, x0 = (W - total) / 2;
        var a = P("actuator", x0, cfg.y, { rest: cfg.rest, len: cfg.len, deg: 0 });
        var sx = x0 + cfg.rest + ss + 6;
        P("slider", sx, cfg.y, { size: ss, len: tl, k: 40 });
        P("limit_switch", sx + ss + travel + sr - 3, cfg.y, { size: sr });
        if (!first) first = a;
      });
      return first;
    },
    worm_chain: function (cy) {
      var L = lay(360), z = L.z;
      var r = seq([{ t: "motor", r: z(20) }, { t: "worm", r: z(14) }, { t: "gear", r: z(34) },
                   { t: "gear", r: z(26), dx: z(105) }], cy);
      link("chain", r[2], r[3]); return r[0];
    },
    reduction3: function (cy) {
      var L = lay(300), z = L.z;
      return seq([{ t: "motor", r: z(20) }, { t: "gear", r: z(16) }, { t: "gear", r: z(40) },
                  { t: "gear", r: z(16) }, { t: "gear", r: z(40) }], cy)[0];
    },
    chain3: function (cy) {
      var L = lay(360), z = L.z;
      var r = seq([{ t: "motor", r: z(20) }, { t: "gear", r: z(18) }, { t: "gear", r: z(36), dx: z(105) },
                   { t: "gear", r: z(22), dx: z(100) }], cy);
      link("chain", r[1], r[2]); link("chain", r[2], r[3]); return r[0];
    },
    pendulum_angles: function (cy) {
      var L = lay(300), z = L.z, gap = z(90), first = null;
      [0.3, 0.7, 1.2].forEach(function (th, i) {
        var p = P("pendulum", W / 2 + (i - 1) * gap, 40, { len: z(110), th: th });
        if (!first) first = p;
      });
      return first;
    },
    springs_rest: function (cy) {
      var L = lay(300), z = L.z, gap = z(90), first = null;
      [60, 90, 130].forEach(function (rs, i) {
        var s = P("spring", W / 2 + (i - 1) * gap, 40, { rest: z(rs), k: 60 });
        if (!first) first = s;
      });
      return first;
    },
    drop_heights: function (cy) {
      var L = lay(300), z = L.z, gap = z(70), first = null;
      [40, 110, 180].forEach(function (yy, i) {
        var b = P("ball", W / 2 + (i - 1) * gap, yy, { size: z(16) });
        if (!first) first = b;
      });
      return first;
    },
    crank_speed: function (cy) {
      var L = lay(280), z = L.z, cl = z(32), rl = z(100), ss = z(11), gap = z(52), first = null;
      [{ rpm: 20, y: cy - gap }, { rpm: 60, y: cy + gap }].forEach(function (cfg) {
        var tl = 2 * (cl + ss) + 14, total = cl + rl + tl / 2 + cl, x0 = (W - total) / 2 + cl;
        var c = P("crank", x0, cfg.y, { len: cl, size: z(9), rpm: cfg.rpm });
        var s = P("slider", x0 + rl, cfg.y, { size: ss, len: tl, k: 0 });
        var r = rod(x0 + cl, cfg.y, s.x, cfg.y, rl);
        tryAttach(r, "a"); tryAttach(r, "b");
        if (!first) first = c;
      });
      return first;
    },
    cam_speed: function (cy) {
      var L = lay(210), z = L.z, cs = z(24), ec = z(12), ss = z(13), gap = z(58), first = null;
      [{ rpm: 15, y: cy - gap }, { rpm: 45, y: cy + gap }].forEach(function (cfg) {
        var tl = 2 * (ec + ss) + 30, total = cs + ec + cs + 2 * ss + tl / 2, x0 = (W - total) / 2 + cs;
        var c = P("cam", x0, cfg.y, { size: cs, ecc: ec, rpm: cfg.rpm });
        P("slider", x0 + cs + ss + 1, cfg.y, { size: ss, len: tl, k: 40 });
        if (!first) first = c;
      });
      return first;
    },
    flywheel_twin: function (cy) {
      var L = lay(250), z = L.z, gap = z(62), first = null;
      [{ fr: 26, y: cy - gap }, { fr: 42, y: cy + gap }].forEach(function (cfg) {
        var r = seq([{ t: "motor", r: z(20) }, { t: "pulley", r: z(14) }, { t: "flywheel", r: z(cfg.fr), dx: z(125) }], cfg.y);
        link("belt", r[1], r[2]);
        if (!first) first = r[0];
      });
      return first;
    },
    gear_compare: function (cy) {
      var L = lay(200), z = L.z, gap = z(48), first = null;
      [{ rpm: 15, y: cy - gap }, { rpm: 45, y: cy + gap }].forEach(function (cfg) {
        var r = seq([{ t: "motor", r: z(20), o: { rpm: cfg.rpm } }, { t: "gear", r: z(26) }, { t: "gear", r: z(18) }], cfg.y);
        if (!first) first = r[0];
      });
      return first;
    },
    belt_equal: function (cy) {
      var L = lay(260), z = L.z;
      var r = seq([{ t: "motor", r: z(22) }, { t: "pulley", r: z(24) }, { t: "pulley", r: z(24), dx: z(115) }], cy);
      link("belt", r[1], r[2]); return r[0];
    },
    belt_speedup: function (cy) {
      var L = lay(260), z = L.z;
      var r = seq([{ t: "motor", r: z(22) }, { t: "pulley", r: z(40) }, { t: "pulley", r: z(14), dx: z(125) }], cy);
      link("belt", r[1], r[2]); return r[0];
    },
    bevel_chain: function (cy) {
      var L = lay(360), z = L.z;
      var r = seq([{ t: "motor", r: z(20) }, { t: "bevel", r: z(26) }, { t: "bevel", r: z(18) },
                   { t: "gear", r: z(22), dx: z(100) }, { t: "gear", r: z(34), dx: z(100) }], cy);
      link("chain", r[3], r[4]); return r[0];
    },
  };

  window.addWorkshopTemplate = function (id) {
    var fn = BUILD[id];
    if (!fn) return;
    pushUndo();
    var cy = Math.max(110, Math.round(H * 0.45));
    var first = fn(cy);
    if (first) sel = first;
    var t = null;
    for (var i = 0; i < TPLS.length; i++) if (TPLS[i][0] === id) t = TPLS[i];
    if (t) showOut(t[1] + "\n" + t[4]);
  };

  // ------------------------------------------------------------ واجهة الورشة
  var host = document.querySelector(".toolbar-container");
  if (!host) return;
  function el(tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt) e.textContent = txt; return e; }
  function titleRow(txt) { var b = el("b", "", txt); b.style.width = "100%"; b.style.fontSize = "13px"; return b; }

  var tplBar = el("div", "toolbar"); tplBar.id = "wsTemplates";
  tplBar.appendChild(titleRow("🔧 قوالب الورشة الجاهزة"));
  TPLS.forEach(function (t, i) {
    var b = el("button", i === 0 ? "primary" : "", t[3] + " " + t[1]);
    b.addEventListener("click", function () { addWorkshopTemplate(t[0]); });
    tplBar.appendChild(b);
  });

  var toggleBar = el("div", "toolbar"); toggleBar.id = "wsToggleBar";
  var panel = el("div", ""); panel.id = "wsParts"; panel.style.display = "none";
  var tg = el("button", "primary", "🧩 قطع الورشة (اضغط للفتح والإغلاق)");
  tg.addEventListener("click", function () { panel.style.display = (panel.style.display === "none") ? "block" : "none"; });
  toggleBar.appendChild(tg);

  GROUPS.forEach(function (g) {
    var bar = el("div", "toolbar"); bar.id = "ws_" + g.id;
    bar.appendChild(titleRow(g.title));
    g.items.forEach(function (it) {
      var b = el("button", "", "+ " + it[1]);
      b.addEventListener("click", function () { addBody(it[0]); });
      bar.appendChild(b);
    });
    panel.appendChild(bar);
  });

  host.insertBefore(panel, host.firstChild);
  host.insertBefore(toggleBar, host.firstChild);
  host.insertBefore(tplBar, host.firstChild);
})();
'''


def build_workshop_js():
    groups = []
    for gid, title, title_en, hint, items in WS_GROUPS:
        groups.append({"id": gid, "title": title, "hint": hint,
                       "items": [it.split("|") for it in items]})
    tpls = [list(t[:5]) for t in WS_TEMPLATES]
    js = WORKSHOP_JS.replace("__WS_GROUPS__", json.dumps(groups, ensure_ascii=False))
    js = js.replace("__WS_TPLS__", json.dumps(tpls, ensure_ascii=False))
    return js


def workshop_dict_lines():
    """أسطر تُضاف إلى قاموس الترجمة (عربي ← English) في صفحة المختبر."""
    pairs = []
    for _gid, title, title_en, _hint, items in WS_GROUPS:
        pairs.append((title, title_en))
        for it in items:
            _t, ar, en, _ic = it.split("|")
            pairs.append(("+ " + ar, "+ " + en))
            pairs.append((ar, en))
    for _id, ar, en, icon, desc, desc_en in WS_TEMPLATES:
        pairs.append((icon + " " + ar, icon + " " + en))
        pairs.append((ar, en))
        pairs.append((desc, desc_en))
    pairs.extend(WS_UI_STRINGS)
    seen, lines = set(), []
    for k, v in pairs:
        if k in seen:
            continue
        seen.add(k)
        lines.append("%s:%s," % (json.dumps(k, ensure_ascii=False), json.dumps(v, ensure_ascii=False)))
    return "\n".join(lines) + "\n"


def apply_workshop_html(html):
    """يُدخل سكربت الورشة ورسم الرموز وترجمة الورشة في صفحة المختبر دون المساس بالباقي."""
    anchors = [
        ('<script src="robot_physics.js"></script>',
         '<script src="robot_physics.js"></script>\n<script src="workshop.js"></script>'),
        ('var DICT = {', 'var DICT = {\n' + workshop_dict_lines()),
        ('ctx.fillText(label, 0, radius + 14);',
         'if (window.WS_ICONS && WS_ICONS[b.type]) { ctx.save(); ctx.font = Math.round(radius * 0.95) + "px system-ui"; '
         'ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(WS_ICONS[b.type], 0, 1); ctx.restore(); }\n'
         '      ctx.fillText(label, 0, radius + 14);'),
    ]
    for old, new in anchors:
        if html.count(old) != 1:
            print("   ! الورشة: لم أجد نقطة الإدراج بشكل فريد:", old[:40])
            continue
        html = html.replace(old, new, 1)
    return html


# ==============================================================================
# 3. تعديل MainScreen.kt و AndroidManifest.xml
#    الفكرة: نستنسخ عنصر "مختبر الإلكترونيات" الموجود فعلاً (بكل متغيراته)
#    ونستبدل الاسم والـ Activity، فلا نفترض أسماء متغيرات غير موجودة.
# ==============================================================================
ELEC_AR = "مختبر الإلكترونيات"
ELEC_EN = "Electronics Lab"
MECH_AR = "المختبر الميكانيكي"
MECH_EN = "Mechanical Lab"

DEFAULT_ACTIVITY_BLOCK = (
    '        <activity\n'
    '            android:name=".MechSimulatorActivity"\n'
    '            android:exported="false"\n'
    '            android:theme="@style/Theme.VoiceAssistant" />\n'
)


def read_file(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def write_file(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def find_matching_paren(s, i):
    """i = فهرس '(' ، يرجع فهرس ')' المقابل مع تجاهل النصوص بين علامتي اقتباس."""
    depth = 0
    in_str = False
    j = i
    n = len(s)
    while j < n:
        c = s[j]
        if in_str:
            if c == "\\":
                j += 2
                continue
            if c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return j
        j += 1
    return -1


def patch_main_screen():
    if not os.path.isfile(MAIN_SCREEN):
        print("   ! MainScreen.kt غير موجود:", MAIN_SCREEN)
        return
    text = read_file(MAIN_SCREEN)
    if "MechSimulatorActivity" in text:
        print("   = MainScreen.kt (الزر موجود مسبقاً)")
        return

    pos = text.find(ELEC_AR)
    if pos < 0:
        pos = text.find(ELEC_EN)
    if pos < 0:
        print("   ! MainScreen.kt: لم أجد عنصر 'مختبر الإلكترونيات' - أضف الزر يدوياً")
        return

    start = text.rfind("DropdownMenuItem(", 0, pos)
    if start < 0 or pos - start > 1000:
        print("   ! MainScreen.kt: لم أجد DropdownMenuItem حول عنصر الإلكترونيات - أضف الزر يدوياً")
        return

    end = find_matching_paren(text, start + len("DropdownMenuItem"))
    if end < 0:
        print("   ! MainScreen.kt: تعذر تحديد نهاية DropdownMenuItem - أضف الزر يدوياً")
        return

    block = text[start:end + 1]
    if "CircuitSimulatorActivity" not in block:
        print("   ! MainScreen.kt: عنصر الإلكترونيات لا يفتح CircuitSimulatorActivity مباشرة - أضف الزر يدوياً")
        return

    new_block = (block.replace(ELEC_AR, MECH_AR)
                      .replace(ELEC_EN, MECH_EN)
                      .replace("CircuitSimulatorActivity", "MechSimulatorActivity"))
    new_block = re.sub(r"Icons\.(Filled|Default)\.[A-Za-z]+", "Icons.Filled.Build", new_block)

    line_start = text.rfind("\n", 0, start) + 1
    indent = re.match(r"[ \t]*", text[line_start:]).group(0)
    text = text[:end + 1] + "\n" + indent + new_block + text[end + 1:]

    if "Icons.Filled.Build" in new_block and "import androidx.compose.material.icons.filled.Build" not in text:
        m = re.search(r"^import .*$", text, re.M)
        if m:
            text = text[:m.start()] + "import androidx.compose.material.icons.filled.Build\n" + text[m.start():]

    write_file(MAIN_SCREEN, text)
    print("   + MainScreen.kt (تمت إضافة زر المختبر الميكانيكي)")


def patch_manifest():
    if not os.path.isfile(MANIFEST):
        print("   ! AndroidManifest.xml غير موجود:", MANIFEST)
        return
    text = read_file(MANIFEST)
    if "MechSimulatorActivity" in text:
        print("   = AndroidManifest.xml (النشاط مسجل مسبقاً)")
        return

    anchor = text.find("CircuitSimulatorActivity")
    if anchor >= 0:
        tag_start = text.rfind("<activity", 0, anchor)
        tag_end = text.find(">", anchor)
        if tag_start >= 0 and tag_end >= 0:
            if text[tag_end - 1] == "/":
                block_end = tag_end + 1
            else:
                close = text.find("</activity>", tag_end)
                block_end = close + len("</activity>") if close >= 0 else -1
            if block_end > 0:
                block = text[tag_start:block_end]
                new_block = block.replace("CircuitSimulatorActivity", "MechSimulatorActivity")
                line_start = text.rfind("\n", 0, tag_start) + 1
                indent = re.match(r"[ \t]*", text[line_start:]).group(0)
                text = text[:block_end] + "\n" + indent + new_block + text[block_end:]
                write_file(MANIFEST, text)
                print("   + AndroidManifest.xml (تم تسجيل النشاط)")
                return

    close_app = text.find("</application>")
    if close_app >= 0:
        text = text[:close_app] + DEFAULT_ACTIVITY_BLOCK + "    " + text[close_app:]
        write_file(MANIFEST, text)
        print("   + AndroidManifest.xml (تم تسجيل النشاط قبل </application>)")
    else:
        print("   ! AndroidManifest.xml: لم أجد </application> - سجّل النشاط يدوياً")


def main():
    print(">> MECH LAB MODULAR applied: split HTML, CSS, robot catalog and physics engine")
    os.makedirs(ASSETS_DIR, exist_ok=True)
    os.makedirs(PKG_DIR, exist_ok=True)
    write_file(MECH_HTML_PATH, apply_workshop_html(MECH_HTML))
    write_file(os.path.join(ASSETS_DIR, "workshop.js"), build_workshop_js())
    write_file(os.path.join(ASSETS_DIR, "robot_parts.js"), ROBOT_PARTS_JS)
    write_file(os.path.join(ASSETS_DIR, "robot_physics.js"), ROBOT_PHYSICS_JS)
    write_file(os.path.join(ASSETS_DIR, "mech_style.css"), MECH_STYLE_CSS)
    write_file(MECH_ACTIVITY_PATH, MECH_ACTIVITY_KT)
    print("   + assets/mech_sim.html")
    print("   + assets/robot_parts.js")
    print("   + assets/robot_physics.js")
    print("   + assets/workshop.js  (ورشة الميكانيك: %d قطعة جديدة و%d قالب)" % (sum(len(g[4]) for g in WS_GROUPS), len(WS_TEMPLATES)))
    print("   + assets/mech_style.css")
    print("   + MechSimulatorActivity.kt")
    patch_main_screen()
    patch_manifest()


if __name__ == "__main__":
    main()