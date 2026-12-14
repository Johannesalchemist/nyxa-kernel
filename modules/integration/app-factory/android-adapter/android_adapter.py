#!/usr/bin/env python3
"""NYXA App Factory - Android adapter (Server A, ubuntu-4gb-nbg1-2). v2, restored per owner decision 2026-12-09 (variant A).

Server B (172.21.0.1:7071 build runner + n8n workflow 7rQYxUIwBkaqPqjX) generates, orchestrates and does QA; this adapter only
PACKAGES Android artifacts with the existing toolchain in /home/deploy/android-build-toolchain (SDK + temurin container).

Routes
  GET  /health              liveness only (process answers). Never a readiness claim.
  GET  /ready[/native|/web] REAL readiness: every precondition measured per call; 200 only if all checks of that path hold.
  POST /jobs, /build-sync   UNCHANGED v1 web/Capacitor path (generated_html -> Capacitor shell). Rejects native projects.
  POST /native/jobs         native Kotlin/Gradle path (async). Never goes through the HTML/Capacitor path.
  POST /native/build-sync   same, synchronous.
  GET  /jobs/<id>           job state (both paths). Native jobs persist a job.json + build.log on disk.
  GET  /jobs/<id>/apk       the built APK (only for status=success; sha256 header).

Native payload: {"project": "<name>", "bundle_b64": "<git bundle>", "ref": "<branch in bundle>", "commit": "<40-hex>",
                 "task": "assembleDebug"}  -- the source is a git bundle so the built bytes are bound to one commit.
A native build is PASS only if: clone at exactly <commit>, Gradle exit 0, APK exists, aapt2 badging readable, package id read
from the APK itself. Every result carries commit, sha256, size, package, versionName, toolchain versions and the log tail.
"""
import base64, hashlib, http.server, json, os, re, shutil, subprocess, threading, time, uuid

ROOT = os.environ.get("AA_ROOT", "/home/deploy/android-build-toolchain")
TEMPLATE, JOBS = ROOT + "/bb-app", ROOT + "/jobs"
SDK = os.environ.get("AA_SDK", ROOT + "/sdk")   # sdk-v2: deploy-owned copy with android-35 (original sdk/platforms is root-owned)
BIND = (os.environ.get("AA_HOST", "100.82.152.107"), int(os.environ.get("AA_PORT", "7101")))
JDK_IMAGE = os.environ.get("AA_JDK_IMAGE", "eclipse-temurin:21-jdk")
GRADLE_DIST = os.environ.get("AA_GRADLE_DIST", ROOT + "/gradle-8.9")          # unpacked distribution, mounted read-only
MIN_FREE_GB = float(os.environ.get("AA_MIN_FREE_GB", "4"))
NATIVE_TIMEOUT = int(os.environ.get("AA_NATIVE_TIMEOUT", "2400"))
MAX_BODY = 200 * 1024 * 1024
SOURCE_EXPORT = os.environ.get("AA_SOURCE_EXPORT", "http://100.116.58.45:7102")   # commit-bound source service on Server B
os.makedirs(JOBS, exist_ok=True)
jobs, lock = {}, threading.Lock()
HEX40 = re.compile(r"^[0-9a-f]{40}$"); SAFE = re.compile(r"^[A-Za-z0-9._/-]{1,120}$")


def run(cmd, cwd=None, timeout=300, env=None):
    p = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True, timeout=timeout, env=env)
    return p.returncode, (p.stdout + p.stderr)


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- readiness (measured, never assumed)
def required_platforms():
    return sorted(x for x in os.environ.get("AA_REQUIRED_PLATFORMS", "android-35,android-36").split(",") if x)


def readiness():
    checks = {}
    def chk(name, ok, detail=""): checks[name] = {"ok": bool(ok), "detail": detail}
    chk("sdk_dir", os.path.isdir(SDK), SDK)
    for p in required_platforms():
        chk(f"platform:{p}", os.path.isfile(f"{SDK}/platforms/{p}/android.jar"), f"{SDK}/platforms/{p}/android.jar")
    bt = sorted(os.listdir(f"{SDK}/build-tools")) if os.path.isdir(f"{SDK}/build-tools") else []
    chk("build_tools", any(os.path.isfile(f"{SDK}/build-tools/{v}/aapt2") for v in bt), ",".join(bt))
    chk("sdk_licenses", os.path.isfile(f"{SDK}/licenses/android-sdk-license"), "")
    chk("gradle_dist", os.path.isfile(f"{GRADLE_DIST}/bin/gradle"), GRADLE_DIST)
    chk("capacitor_template", os.path.isfile(f"{TEMPLATE}/node_modules/@capacitor/cli/bin/capacitor"), TEMPLATE)
    try:
        rc, out = run(["docker", "image", "inspect", "--format", "{{.Id}}", JDK_IMAGE], timeout=20)
        chk("jdk_image", rc == 0, (out.strip()[:80] if rc == 0 else "missing: " + JDK_IMAGE))
    except Exception as e:
        chk("jdk_image", False, f"docker unavailable: {type(e).__name__}")
    st = os.statvfs(JOBS); free = st.f_bavail * st.f_frsize / 1e9
    chk("disk_free", free >= MIN_FREE_GB, f"{free:.1f} GB free, need {MIN_FREE_GB}")
    chk("jobs_writable", os.access(JOBS, os.W_OK), JOBS)
    with lock: busy = sum(1 for j in jobs.values() if j.get("status") in ("queued", "running"))
    chk("capacity", busy < 1, f"{busy} build(s) running (2 cores / 4 GB: one at a time)")
    return all(c["ok"] for c in checks.values()), checks


WEB_ONLY = {"capacitor_template"}                      # the native path does not use the Capacitor template


def readiness_for(path):
    ok, checks = readiness()
    if path == "native": return all(v["ok"] for k, v in checks.items() if k not in WEB_ONLY), checks
    return ok, checks


# ---------------------------------------------------------------- v1 web/Capacitor path (unchanged behaviour)
def slug(s):
    s = re.sub(r"[^a-z0-9]+", ".", str(s).lower()).strip(".")
    return (s or "app")[:40]


def build_web(jid, payload):
    j = jobs[jid]; j["status"] = "running"; wd = f"{JOBS}/{jid}"
    try:
        shutil.copytree(TEMPLATE, wd, ignore=shutil.ignore_patterns("build", ".gradle-user", "node_modules"))
        os.symlink(TEMPLATE + "/node_modules", wd + "/node_modules")
        html = payload.get("generated_html", "")
        if not html: raise RuntimeError("generated_html missing")
        name = str(payload.get("app_name") or payload.get("project_name") or "App")
        pkg = "eu.future24." + slug(name).replace(".", "")[:30]
        open(wd + "/www/index.html", "w").write(html)
        open(wd + "/capacitor.config.js", "w").write(f"module.exports={{appId:'{pkg}',appName:{json.dumps(name)},webDir:'www'}};\n")
        for f in ["android/app/build.gradle", "android/app/src/main/res/values/strings.xml"]:
            q = wd + "/" + f; s = open(q).read().replace("eu.future24.bb", pkg).replace(">BB<", f">{name}<"); open(q, "w").write(s)
        try: os.remove(wd + "/android/app/google-services.json")
        except FileNotFoundError: pass
        rc, log = run(["node", TEMPLATE + "/node_modules/@capacitor/cli/bin/capacitor", "sync", "android"], wd, 90)
        if rc: raise RuntimeError("cap sync failed\n" + log[-12000:])
        cs = wd + "/android/capacitor.settings.gradle"
        z = open(cs).read(); z = re.sub(r"new File\('[^']*node_modules/", "new File('../node_modules/", z); open(cs, "w").write(z)
        cmd = ["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "-e", "GRADLE_USER_HOME=/workspace/.gradle-user",
               "-v", wd + ":/workspace", "-v", TEMPLATE + "/node_modules:/workspace/node_modules:ro", "-v", SDK + ":/opt/android-sdk",
               "-e", "ANDROID_HOME=/opt/android-sdk", "-e", "ANDROID_SDK_ROOT=/opt/android-sdk", "-w", "/workspace/android", JDK_IMAGE,
               "sh", "-lc", "./gradlew assembleDebug --no-daemon"]
        rc, log = run(cmd, timeout=360)
        if rc: raise RuntimeError("gradle failed\n" + log[-12000:])
        apk = wd + "/android/app/build/outputs/apk/debug/app-debug.apk"
        if not os.path.isfile(apk): raise RuntimeError("APK missing after successful Gradle")
        j.update(status="success", verdict="PASS", path_kind="web-capacitor", package_id=pkg, sha256=sha_file(apk), apk_path=apk, log=log[-4000:])
    except Exception as e:
        j.update(status="failed", verdict="FAIL", path_kind="web-capacitor", error=str(e)[-6000:])


# ---------------------------------------------------------------- native Kotlin/Gradle path
def validate_native(p):
    if "generated_html" in p: raise ValueError("native path takes no generated_html (use /jobs or /build-sync for web apps)")
    if "bundle_b64" not in p:   # preferred: commit-bound fetch from the source export service (no payload bundle)
        p["ref"] = "export"
    for k in ("project", "ref", "commit") + (("bundle_b64",) if "bundle_b64" in p else ()):
        if not isinstance(p.get(k), str) or not p[k]: raise ValueError(f"{k} missing")
    if not HEX40.match(p["commit"]): raise ValueError("commit must be a full 40-hex sha")
    if not SAFE.match(p["ref"]) or ".." in p["ref"]: raise ValueError("ref invalid")
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,60}", p["project"]): raise ValueError("project invalid")
    task = p.get("task", "assembleDebug")
    if task not in ("assembleDebug", "assembleRelease", "testDebugUnitTest assembleDebug"): raise ValueError("task not allowed")
    return task


def badging(apk):
    bts = sorted(v for v in os.listdir(f"{SDK}/build-tools") if os.path.isfile(f"{SDK}/build-tools/{v}/aapt2"))
    if not bts: return None
    rc, out = run([f"{SDK}/build-tools/{bts[-1]}/aapt2", "dump", "badging", apk], timeout=60)
    if rc: return None
    m = re.search(r"package: name='([^']+)' versionCode='([^']*)' versionName='([^']*)'", out)
    perms = re.findall(r"uses-permission: name='([^']+)'", out)
    sdk = re.search(r"(?:minSdkVersion|sdkVersion):'(\d+)'", out); tgt = re.search(r"targetSdkVersion:'(\d+)'", out)
    return m and {"package": m.group(1), "versionCode": m.group(2), "versionName": m.group(3), "permissions": perms,
                  "minSdk": sdk and sdk.group(1), "targetSdk": tgt and tgt.group(1)}


def persist(jid):
    wd = f"{JOBS}/{jid}"; os.makedirs(wd, exist_ok=True)
    with lock: snap = {k: v for k, v in jobs[jid].items() if k != "log"}
    tmp = f"{wd}/job.json.tmp"; open(tmp, "w").write(json.dumps(snap, indent=1)); os.replace(tmp, f"{wd}/job.json")


def build_native(jid, p, task):
    j = jobs[jid]; j.update(status="running", path_kind="native-gradle", project=p["project"], commit=p["commit"], started_at=time.time()); persist(jid)
    wd = f"{JOBS}/{jid}"; src = f"{wd}/src"; logf = f"{wd}/build.log"
    try:
        bundle = f"{wd}/source.bundle"
        if "bundle_b64" in p:
            open(bundle, "wb").write(base64.b64decode(p["bundle_b64"], validate=True)); j["source_mode"] = "inline-bundle"
        else:
            import urllib.request
            with urllib.request.urlopen(f"{SOURCE_EXPORT}/bundle/{p['project']}/{p['commit']}", timeout=120) as r:
                data = r.read(MAX_BODY + 1)
                if len(data) > MAX_BODY: raise RuntimeError("source bundle too large")
                if r.headers.get("X-Commit") != p["commit"]: raise RuntimeError("source export answered for another commit")
                if hashlib.sha256(data).hexdigest() != r.headers.get("X-Bundle-SHA256"): raise RuntimeError("source bundle hash mismatch")
                j["source_branch"] = r.headers.get("X-Source-Branch")
            open(bundle, "wb").write(data); j["source_mode"] = "source-export"
        j["bundle_sha256"] = sha_file(bundle)
        genv = {"PATH": "/usr/bin:/bin", "HOME": wd, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_NO_REPLACE_OBJECTS": "1"}
        rc, out = run(["git", "clone", "-q", "--no-hardlinks", "-b", p["ref"], bundle, src], env=genv, timeout=120)
        if rc: raise RuntimeError("bundle clone failed: " + out[-600:])
        rc, out = run(["git", "-C", src, "checkout", "-q", "--detach", p["commit"]], env=genv, timeout=60)
        rc2, head = run(["git", "-C", src, "rev-parse", "HEAD"], env=genv, timeout=30)
        if rc or head.strip() != p["commit"]: raise RuntimeError("commit not in bundle")
        if os.path.isfile(f"{src}/package.json") and os.path.isdir(f"{src}/www") and not os.path.isdir(f"{src}/app/src/main/java") and not os.path.isdir(f"{src}/app/src/main/kotlin"):
            raise RuntimeError("not a native project (web/Capacitor layout): refused on the native path")
        if not os.path.isfile(f"{src}/settings.gradle.kts") and not os.path.isfile(f"{src}/settings.gradle"):
            raise RuntimeError("no Gradle settings file")
        open(f"{src}/local.properties", "w").write("sdk.dir=/opt/android-sdk\n")
        gradle = "./gradlew" if os.path.isfile(f"{src}/gradlew") else "/opt/gradle/bin/gradle"
        cmd = ["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "--memory", "3g", "--cpus", "2",
               "-e", "GRADLE_USER_HOME=/cache/gradle", "-e", "ANDROID_HOME=/opt/android-sdk", "-e", "ANDROID_SDK_ROOT=/opt/android-sdk",
               "-e", "GRADLE_OPTS=-Dorg.gradle.jvmargs=-Xmx1536m -Dorg.gradle.workers.max=2",
               "-v", f"{src}:/workspace", "-v", f"{SDK}:/opt/android-sdk", "-v", f"{GRADLE_DIST}:/opt/gradle:ro",
               "-v", f"{ROOT}/.gradle-native-cache:/cache/gradle",
               "-v", f"{ROOT}/robolectric-deps:/cache/robolectric:ro", "-e", "ROBOLECTRIC_DEPS_DIR=/cache/robolectric",
               "-v", f"{ROOT}/android-signing:/cache/android-user", "-e", "ANDROID_USER_HOME=/cache/android-user",
               "-w", "/workspace", JDK_IMAGE,
               "sh", "-lc", f"java -version 2>&1 | head -1; {gradle} --version | sed -n 3p; {gradle} {task} --no-daemon --stacktrace"]
        os.makedirs(f"{ROOT}/.gradle-native-cache", exist_ok=True)
        t0 = time.time(); rc, log = run(cmd, timeout=NATIVE_TIMEOUT)
        open(logf, "w").write(log); j["build_log_sha256"] = sha_file(logf); j["build_seconds"] = round(time.time() - t0, 1)
        j["log"] = log[-4000:]
        if rc: raise RuntimeError(f"gradle exit {rc}")
        kind = "release" if "Release" in task else "debug"
        apks = [os.path.join(dp, f) for dp, _, fs in os.walk(f"{src}/app/build/outputs/apk/{kind}") for f in fs if f.endswith(".apk")]
        if len(apks) != 1: raise RuntimeError(f"expected exactly one APK, found {len(apks)}")
        b = badging(apks[0])
        if not b: raise RuntimeError("APK unreadable by aapt2 (no badging)")
        out = f"{wd}/{p['project']}-{b['versionName']}-{p['commit'][:7]}-{kind}.apk"; shutil.copyfile(apks[0], out)
        j.update(status="success", verdict="PASS", apk_path=out, sha256=sha_file(out), size=os.path.getsize(out), badging=b,
                 toolchain={"jdk_image": JDK_IMAGE, "gradle_dist": GRADLE_DIST, "platforms": sorted(os.listdir(f"{SDK}/platforms"))},
                 finished_at=time.time())
    except Exception as e:
        j.update(status="failed", verdict="FAIL", error=str(e)[-3000:], finished_at=time.time())
    finally:
        shutil.rmtree(f"{src}/.gradle", ignore_errors=True); persist(jid)


# ---------------------------------------------------------------- HTTP
class H(http.server.BaseHTTPRequestHandler):
    def sendj(self, n, o):
        b = json.dumps(o).encode(); self.send_response(n); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def body(self):
        n = int(self.headers.get("Content-Length", "0"))
        if n <= 0 or n > MAX_BODY: raise ValueError("body size")
        return json.loads(self.rfile.read(n))

    def do_POST(self):
        try:
            if self.path in ("/jobs", "/build-sync"):
                p = self.body()
                if "bundle_b64" in p: return self.sendj(400, {"error": "native project sent to the web/Capacitor path; use /native/jobs"})
                jid = str(uuid.uuid4()); jobs[jid] = {"id": jid, "status": "queued", "created_at": time.time()}
                if self.path == "/build-sync": build_web(jid, p); return self.sendj(200, jobs[jid])
                threading.Thread(target=build_web, args=(jid, p), daemon=True).start(); return self.sendj(202, jobs[jid])
            if self.path in ("/native/jobs", "/native/build-sync"):
                p = self.body(); task = validate_native(p)
                ok, checks = readiness_for("native")
                if not ok: return self.sendj(503, {"error": "not ready", "checks": {k: v for k, v in checks.items() if not v["ok"]}})
                jid = str(uuid.uuid4())
                with lock: jobs[jid] = {"id": jid, "status": "queued", "created_at": time.time(), "path_kind": "native-gradle"}
                if self.path == "/native/build-sync":
                    build_native(jid, p, task); return self.sendj(200, {k: v for k, v in jobs[jid].items()})
                threading.Thread(target=build_native, args=(jid, p, task), daemon=True).start(); return self.sendj(202, jobs[jid])
            return self.sendj(404, {"error": "not found"})
        except ValueError as e:
            return self.sendj(400, {"error": str(e)})
        except Exception as e:
            return self.sendj(500, {"error": type(e).__name__})

    def do_GET(self):
        if self.path == "/health": return self.sendj(200, {"ok": True, "service": "android-adapter", "version": 2, "scope": "liveness_only"})
        rm = re.fullmatch(r"/ready(?:/(native|web))?", self.path)
        if rm:   # /ready = every path; /ready/native, /ready/web = that path only (measured each call)
            path = rm.group(1) or "all"; ok, checks = readiness_for(path)
            paths = {"native": readiness_for("native")[0], "web": readiness()[0]}
            return self.sendj(200 if ok else 503, {"ready": ok, "path": path, "paths": paths, "checks": checks})
        m = re.fullmatch(r"/jobs/([0-9a-f-]{36})(/apk)?", self.path)
        if m:
            j = jobs.get(m.group(1))
            if j is None:
                try: j = json.load(open(f"{JOBS}/{m.group(1)}/job.json"))
                except Exception: return self.sendj(404, {"error": "job not found"})
            if not m.group(2): return self.sendj(200, j)
            if j.get("status") != "success" or not os.path.isfile(j.get("apk_path", "")): return self.sendj(404, {"error": "no apk"})
            data = open(j["apk_path"], "rb").read(); self.send_response(200)
            self.send_header("Content-Type", "application/vnd.android.package-archive"); self.send_header("Content-Length", str(len(data)))
            self.send_header("X-SHA256", j["sha256"]); self.end_headers(); self.wfile.write(data); return
        return self.sendj(404, {"error": "not found"})

    def log_message(self, *a): pass


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(BIND, H).serve_forever()
