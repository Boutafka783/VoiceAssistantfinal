#!/usr/bin/env python3
"""Adds ServerFailoverInterceptor (Enzonic <-> Render) to every OkHttpClient that lacks it.
Runs LAST, just before Gradle. The interceptor only touches our own hosts, so other APIs pass through unchanged."""
import pathlib
import re
import sys

ROOT = pathlib.Path("app/src/main")
NAME = "ServerFailoverInterceptor"
ADD = ".addInterceptor(com.zevorix.assistant.ServerFailoverInterceptor())"

if not list(ROOT.rglob(NAME + ".kt")):
    sys.exit("❌ ServerFailoverInterceptor.kt not found (run setup.py first)")

builder = re.compile(r"\bOkHttpClient\s*\.\s*Builder\(\)(?!\s*\.addInterceptor\([\w.]*" + NAME + ")")
plain = re.compile(r"\bOkHttpClient\(\)")
total = 0
for f in ROOT.rglob("*.kt"):
    if f.name == NAME + ".kt":
        continue
    src = f.read_text(encoding="utf-8")
    out, a = builder.subn("OkHttpClient.Builder()" + ADD, src)
    out, b = plain.subn("OkHttpClient.Builder()" + ADD + ".build()", out)
    if a + b:
        f.write_text(out, encoding="utf-8")
        total += a + b
        print(f"  + {f.relative_to(ROOT)}: {a + b}")
print(f"✅ failover added to {total} OkHttp client(s)")
