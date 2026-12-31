#!/usr/bin/env python3
"""Materialize the patched Android sources locally, using Build.yml as the only source of truth.

Runs the workflow's source-generation `run` steps inside a fresh copy of the repo. No Gradle,
no signing and no real secrets. Repo Agent is excluded twice: any step that mentions it is dropped,
and its files are not copied, so an indirect command has nothing to run.

NOT A SANDBOX. The temporary copy only keeps build output away from the repository. Steps run as
the current user, with full filesystem and network access (some write under /tmp). Only the
environment variables are filtered. Run it only on a repository and workflow you trust.

    python3 assemble.py --out /tmp/zv-build
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

import yaml

FORBIDDEN = re.compile(r"repo[\s_.-]*agent", re.I)
FIRST = "Unpack Zevorix bundle"
LAST = "Apply silent wake word patch"
# Steps inside the range that need secrets, downloads, signing or an emulator (name prefixes).
SKIP = (
    "Check GitHub Secrets", "Install Python dependencies", "Install Playwright",
    "Download libv2ray", "Build hev-socks5-tunnel", "Write VPN servers list",
    "Apply Zevorix VPN patch", "Add V2Ray menu item", "Generate Gradle wrapper",
    "Decode Keystore", "Verify Keystore", "Print SHA-1", "Enable KVM",
)
# Placeholder so the google-services step can run; never a real credential.
FAKE_GOOGLE = json.dumps({"project_info": {"project_number": "1", "project_id": "local"}, "client": [
    {"client_info": {"mobilesdk_app_id": "1:1:android:0", "android_client_info": {"package_name": p}},
     "api_key": [{"current_key": "local"}]} for p in ("com.zevorix.assistant",)],
    "configuration_version": "1"})


# Stand-ins for secrets that the workflow validates; .invalid can never resolve.
PLACEHOLDERS = {"VIDEO_SERVER_URL": "https://video.example.invalid"}
REQUIRED_MODULES = {"PIL": "Pillow", "Crypto": "pycryptodome"}


def missing_prerequisites():
    """Check the tools the workflow steps call, using the same `python` they will use."""
    missing = [t for t in ("bash", "python", "node", "java") if not shutil.which(t)]
    if "python" not in missing:
        for module, package in REQUIRED_MODULES.items():
            if subprocess.run(["python", "-c", "import " + module], capture_output=True).returncode:
                missing.append("pip:" + package)
    return missing


def mentions_repo_agent(step):
    parts = (step.get(k, "") for k in ("name", "run", "env", "working-directory", "shell"))
    return bool(FORBIDDEN.search(" ".join(map(str, parts))))


def select_steps(workflow):
    steps = next(iter(workflow["jobs"].values()))["steps"]
    names = [s.get("name", "") for s in steps]
    for anchor in (FIRST, LAST):
        if not any(n.startswith(anchor) for n in names):
            raise SystemExit(f"anchor step not found in workflow: {anchor}")
    start = next(i for i, n in enumerate(names) if n.startswith(FIRST))
    end = next(i for i, n in enumerate(names) if n.startswith(LAST))
    return [s for s in steps[start:end + 1]
            if "run" in s and not s.get("name", "").startswith(SKIP) and not mentions_repo_agent(s)]


def read_github_env(path):
    """Parse the KEY=value and KEY<<DELIM forms that steps append to $GITHUB_ENV."""
    out, lines = {}, iter(path.read_text().splitlines())
    for line in lines:
        here = re.match(r"^(\w+)<<(.+)$", line)
        if here:
            body = []
            for inner in lines:
                if inner == here[2]:
                    break
                body.append(inner)
            out[here[1]] = "\n".join(body)
        elif "=" in line:
            key, value = line.split("=", 1)
            out[key] = value
    return out


def literal_env(env):
    """Keep literal values only; every ${{ ... }} expression (secrets, vars) becomes empty."""
    return {k: "" if "${{" in str(v) else str(v) for k, v in (env or {}).items()}


def assemble(repo, out, workflow_path=".github/workflows/Build.yml", keep_going=False, timeout=600):
    repo, out = Path(repo).resolve(), Path(out).resolve()
    if out.exists():
        raise SystemExit(f"output directory already exists: {out}")
    if out == repo or repo in out.parents:
        raise SystemExit("output directory must be outside the repository")
    workflow = yaml.safe_load((repo / workflow_path).read_text(encoding="utf-8"))
    steps = select_steps(workflow)
    src, work = out / "src", out / "runner"
    excluded = []
    ordinary = shutil.ignore_patterns(".git", "node_modules", "__pycache__")

    def ignore(folder, names):
        blocked = {n for n in names if FORBIDDEN.search(n)}
        excluded.extend((Path(folder) / n).relative_to(repo).as_posix() for n in blocked)
        return blocked | set(ordinary(folder, names))

    shutil.copytree(repo, src, ignore=ignore)
    work.mkdir()
    env_file = work / "github_env"
    env_file.touch()
    base = {k: os.environ[k] for k in ("PATH", "HOME", "LANG") if k in os.environ}
    base.update(RUNNER_TEMP=str(work), GITHUB_ENV=str(env_file), GITHUB_OUTPUT=str(work / "out"),
                GITHUB_WORKSPACE=str(src), PYTHONDONTWRITEBYTECODE="1")
    base.update(literal_env(next(iter(workflow["jobs"].values())).get("env")))
    results = []
    for number, step in enumerate(steps, 1):
        name = step.get("name", f"step {number}")
        env = {**base, **read_github_env(env_file), **literal_env(step.get("env"))}
        env.update({k: v for k, v in PLACEHOLDERS.items() if env.get(k) == ""})
        if "GOOGLE_SERVICES_JSON" in env:
            env["GOOGLE_SERVICES_JSON"] = FAKE_GOOGLE
        started = time.time()
        try:
            run = subprocess.run(["bash", "-e", "-c", step["run"]], cwd=src, env=env, timeout=timeout,
                                 capture_output=True, text=True, errors="replace")
            code, log = run.returncode, run.stdout + run.stderr
        except subprocess.TimeoutExpired:
            code, log = 124, "timeout"
        if any(FORBIDDEN.search(p.name) for p in src.rglob("*")):
            code, log = code or 1, log + "\nERROR: a repo agent file appeared in the build copy"
        (work / f"{number:03}.log").write_text(log, encoding="utf-8")
        results.append({"n": number, "name": name, "exit": code,
                        "seconds": round(time.time() - started, 1),
                        "warnings": sum(1 for l in log.splitlines() if "⚠" in l or "WARN" in l)})
        if code and not keep_going:
            break
    files = {p.relative_to(src).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted((src / "app").rglob("*")) if p.is_file()}
    report = {"ok": len(results) == len(steps) and not any(r["exit"] for r in results),
              "planned": len(steps), "ran": len(results), "steps": results, "app_files": files,
              "excluded_files": sorted(excluded),
              "excluded_steps": [s.get("name", "") for s in next(iter(workflow["jobs"].values()))["steps"]
                                 if mentions_repo_agent(s)]}
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--repo", default=Path(__file__).resolve().parent)
    ap.add_argument("--keep-going", action="store_true")
    a = ap.parse_args()
    if missing_prerequisites():
        raise SystemExit("missing prerequisites: " + ", ".join(missing_prerequisites()))
    report = assemble(a.repo, a.out, keep_going=a.keep_going)
    for r in report["steps"]:
        if r["exit"]:
            print(f"FAIL {r['n']:03} {r['name']} (exit {r['exit']})")
    print(f"{'OK' if report['ok'] else 'FAILED'}: {report['ran']}/{report['planned']} steps, "
          f"{len(report['app_files'])} files under app/")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
