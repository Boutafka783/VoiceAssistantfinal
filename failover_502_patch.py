# failover_502_patch.py — لا تنتقل للخادم الثاني عندما يرد خادمنا نفسه بخطأ 502 بصيغة JSON (مثل AI_FAILED).
# السبب: كان الطلب يُعاد على الخادم الثاني فيظهر للمستخدم خطأه (503) بدل السبب الحقيقي.
# يُشغَّل بعد failover_all_patch.py وقبل Gradle. آمن عند تكراره.
import glob

OLD = "if (!isLast && isGatewayDown(resp.code)) {"
NEW = ('if (!isLast && isGatewayDown(resp.code) &&\n'
       '                    !(resp.code == 502 && resp.header("Content-Type").orEmpty().contains("json", ignoreCase = true))) {')

paths = glob.glob("app/src/main/java/**/ServerFailoverInterceptor.kt", recursive=True)
if len(paths) != 1:
    raise RuntimeError("failover-502: ServerFailoverInterceptor.kt matches: %d" % len(paths))
with open(paths[0], encoding="utf-8") as f:
    src = f.read()
if NEW in src:
    print(">> failover-502 already applied")
else:
    if src.count(OLD) != 1:
        raise RuntimeError("failover-502: anchor found %d times" % src.count(OLD))
    with open(paths[0], "w", encoding="utf-8", newline="\n") as f:
        f.write(src.replace(OLD, NEW))
    print(">> failover-502 applied")
