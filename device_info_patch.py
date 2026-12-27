# device_info_patch.py: agent tool "device_info". Run AFTER agent_vision_patch.py.
import re
import sys

MARK = "ZV-DEVICE-INFO V1"
P = "app/src/main/java/com/zevorix/assistant/"
CONTROL = P + "service/ZvControlService.kt"
RUNNER = P + "data/AgentRunner.kt"
files = {p: open(p, encoding="utf-8").read() for p in (CONTROL, RUNNER)}
if MARK in files[CONTROL]:
    sys.exit(0)


def insert(path, pattern, text, after=False):
    s = files[path]
    found = list(re.finditer(pattern, s, re.M))
    if len(found) != 1:
        sys.exit("%s: %s: %r found %d times" % (MARK, path, pattern, len(found)))
    i = found[0].end() if after else found[0].start()
    files[path] = s[:i] + text + s[i:]


insert(CONTROL, r"^    fun run\(name: String", '''    // ZV-DEVICE-INFO V1
    /** Listens for under a second, then unregisters. No sensor that needs a permission is read. */
    private fun readSensors(done: (JSONObject) -> Unit) {
        val values = JSONObject()
        val manager = getSystemService(android.hardware.SensorManager::class.java)
        val wanted = listOf(
            Triple(android.hardware.Sensor.TYPE_ACCELEROMETER, "accelerometer m/s2", 3),
            Triple(android.hardware.Sensor.TYPE_GYROSCOPE, "gyroscope rad/s", 3),
            Triple(android.hardware.Sensor.TYPE_MAGNETIC_FIELD, "magnetic field uT", 3),
            Triple(android.hardware.Sensor.TYPE_GRAVITY, "gravity m/s2", 3),
            Triple(android.hardware.Sensor.TYPE_LIGHT, "light lux", 1),
            Triple(android.hardware.Sensor.TYPE_PROXIMITY, "proximity cm", 1),
            Triple(android.hardware.Sensor.TYPE_PRESSURE, "pressure hPa", 1),
            Triple(android.hardware.Sensor.TYPE_AMBIENT_TEMPERATURE, "air temperature C", 1),
            Triple(android.hardware.Sensor.TYPE_RELATIVE_HUMIDITY, "humidity %", 1))
        val listeners = mutableListOf<android.hardware.SensorEventListener>()
        for ((type, name, count) in wanted) {
            val sensor = manager.getDefaultSensor(type) ?: continue
            val listener = object : android.hardware.SensorEventListener {
                override fun onSensorChanged(e: android.hardware.SensorEvent) {
                    values.put(name, e.values.take(count).joinToString { "%.2f".format(java.util.Locale.US, it) })
                }
                override fun onAccuracyChanged(s: android.hardware.Sensor?, accuracy: Int) {}
            }
            if (manager.registerListener(listener, sensor, android.hardware.SensorManager.SENSOR_DELAY_UI, main)) {
                listeners.add(listener)
            }
        }
        main.postDelayed({
            listeners.forEach { manager.unregisterListener(it) }
            done(values)
        }, 800L)
    }

    private fun deviceInfo(readings: JSONObject): String {
        val info = JSONObject().put("sensor_readings", readings)
        fun section(name: String, read: () -> Any) {
            try { info.put(name, read()) } catch (_: Exception) { info.put(name, "unavailable") }
        }
        section("phone") { "${android.os.Build.MANUFACTURER} ${android.os.Build.MODEL}" }
        section("android") { "${android.os.Build.VERSION.RELEASE} (API ${android.os.Build.VERSION.SDK_INT}), ${android.os.Build.DISPLAY}" }
        section("security_patch") {
            if (android.os.Build.VERSION.SDK_INT >= 23) android.os.Build.VERSION.SECURITY_PATCH else "unavailable"
        }
        section("processor") {
            val soc = if (android.os.Build.VERSION.SDK_INT >= 31)
                listOf(android.os.Build.SOC_MANUFACTURER, android.os.Build.SOC_MODEL)
                    .filter { it.isNotBlank() && it != android.os.Build.UNKNOWN }.joinToString(" ")
            else ""
            val chip = soc.ifEmpty { android.os.Build.HARDWARE }
            "$chip, ${Runtime.getRuntime().availableProcessors()} cores, ${android.os.Build.SUPPORTED_ABIS.joinToString()}"
        }
        section("ram") {
            val m = android.app.ActivityManager.MemoryInfo()
            getSystemService(android.app.ActivityManager::class.java).getMemoryInfo(m)
            "total ${m.totalMem / 1048576} MB, free ${m.availMem / 1048576} MB"
        }
        section("storage") {
            val f = android.os.StatFs(android.os.Environment.getDataDirectory().path)
            "total ${f.totalBytes / 1000000000} GB, free ${f.availableBytes / 1000000000} GB"
        }
        section("battery") {
            val b = registerReceiver(null, android.content.IntentFilter(Intent.ACTION_BATTERY_CHANGED))!!
            fun n(key: String) = b.getIntExtra(key, -1)
            val status = when (n("status")) { 2 -> "charging"; 3 -> "discharging"; 4 -> "not charging"; 5 -> "full"; else -> "unknown" }
            val plug = when (n("plugged")) { 1 -> "AC charger"; 2 -> "USB"; 4 -> "wireless"; else -> "not plugged" }
            val health = when (n("health")) { 2 -> "good"; 3 -> "overheating"; 4 -> "dead"; 5 -> "over voltage"; 7 -> "cold"; else -> "unknown" }
            "${n("level") * 100 / n("scale")}%, $status, $plug, ${n("temperature") / 10.0} C, ${n("voltage")} mV, health $health"
        }
        section("screen") {
            @Suppress("DEPRECATION")
            val display = getSystemService(WindowManager::class.java).defaultDisplay
            val d = android.util.DisplayMetrics()
            @Suppress("DEPRECATION")
            display.getRealMetrics(d)
            val max = display.supportedModes.maxOf { it.refreshRate }
            "${d.widthPixels}x${d.heightPixels}, ${d.densityDpi} dpi, now ${Math.round(display.refreshRate)} Hz, max ${Math.round(max)} Hz"
        }
        section("network") {
            val c = getSystemService(android.net.ConnectivityManager::class.java)
            val n = c.getNetworkCapabilities(c.activeNetwork)
            when {
                n == null -> "offline"
                n.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI) -> "Wi-Fi"
                n.hasTransport(android.net.NetworkCapabilities.TRANSPORT_CELLULAR) -> "mobile data"
                else -> "connected"
            }
        }
        section("sensors") {
            JSONArray(getSystemService(android.hardware.SensorManager::class.java)
                .getSensorList(android.hardware.Sensor.TYPE_ALL).map { it.name }.distinct().take(50))
        }
        return info.toString()
    }

''')
insert(CONTROL, r'^            "read_screen" -> ', '            "device_info" -> readSensors { done(deviceInfo(it)) }\n')
insert(RUNNER, r'private val PHONE_TOOLS = setOf\(', '"device_info", ', after=True)
for path, text in files.items():
    open(path, "w", encoding="utf-8").write(text)
print(">> %s applied" % MARK)
