"""UNT-01 Ressourcenbegrenzung per cgroup v2 (Alternative zu RLIMIT_AS). Nutzt NUR unprivilegiertes `systemd-run --user` (eigene User-Einheit; keine Rechteausweitung, kein sudo).
Gemessen auf Server A (Nutzer jo, 2026-12-13): MemoryMax=64M + 200-MiB-Allokation → `oom-kill`; MemoryMax=300M + 50 MiB → success. MemoryMax zaehlt den GESAMTEN Prozess-Speicher (RSS+Cache), nicht "zusaetzlich":
Limit = Basis (Interpreter/Bibliotheken, vorher messen) + extra. Fail closed: ist Isolation nicht verfuegbar, wird NICHT ungebremst gestartet (IsolationUnavailable)."""
import os, re, shlex, shutil, subprocess
class IsolationUnavailable(Exception): pass
def build_command(argv, *, mem_total_mib, cpu_quota_pct=100, tasks_max=64, runtime_max_s=900, unit_prefix="unt", setenv=None, workdir=None):
    if mem_total_mib <= 0 or runtime_max_s <= 0: raise ValueError("limits_must_be_positive")
    props = [f"MemoryMax={int(mem_total_mib)}M", "MemorySwapMax=0", f"TasksMax={int(tasks_max)}", f"CPUQuota={int(cpu_quota_pct)}%", f"RuntimeMaxSec={int(runtime_max_s)}", "NoNewPrivileges=yes", "PrivateTmp=yes"]
    if workdir: props.append(f"WorkingDirectory={workdir}")
    env = [x for k, v in sorted((setenv or {}).items()) for x in ("-E", f"{k}={v}")]
    return ["systemd-run", "--user", "--wait", "--pipe", "--collect", f"--unit={unit_prefix}-{os.getpid()}-{os.urandom(3).hex()}"] + env + [x for p in props for x in ("-p", p)] + list(argv)      # ohne --quiet: systemd meldet Ergebnis (result=…), Laufzeit und CPU
def available(env=None):
    """True nur, wenn systemd-run vorhanden UND der User-Manager erreichbar ist (XDG_RUNTIME_DIR/Bus)."""
    env = dict(env or os.environ); rd = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    if not shutil.which("systemd-run") or not os.path.isdir(rd): return False, "systemd_run_or_user_runtime_missing"
    env["XDG_RUNTIME_DIR"] = rd
    try: r = subprocess.run(["systemctl", "--user", "is-system-running"], env=env, capture_output=True, text=True, timeout=5)
    except Exception as e: return False, f"user_manager_unreachable:{type(e).__name__}"
    return (r.stdout.strip() in ("running", "degraded"), r.stdout.strip() or r.stderr.strip()[:80])
_DUR = re.compile(r"([\d.]+)(ms|us|s|min|h)")
def _secs(t):
    """systemd-Dauer ('2.221s', '1min 3.5s', '33ms') -> Sekunden."""
    f = {"us": 1e-6, "ms": 1e-3, "s": 1.0, "min": 60.0, "h": 3600.0}
    return round(sum(float(n) * f[u] for n, u in _DUR.findall(t or "")), 3)
def parse_systemd(text):
    """Strukturierte Auswertung der systemd-run --wait Ausgabe (gemessen auf systemd 249): Result, Main-process-Ende, Service runtime, CPU time."""
    def g(pat): m = re.findall(pat, text, re.M); return m[-1] if m else None      # LETZTES Vorkommen: die systemd-Zeilen stehen am Ende; Ausgabe des Kindprogramms kann sie nicht ueberschreiben
    res = g(r"^Finished with result: (\S+)"); term = g(r"^Main processes terminated with: (.+)$"); rt = g(r"^Service runtime: (.+)$"); cpu = g(r"^CPU time consumed: (.+)$")
    return {"result": res, "terminated_with": term, "runtime_s": _secs(rt) if rt else None, "cpu_s": _secs(cpu) if cpu else None, "start_error": bool(re.search(r"^Failed to (find executable|start|connect)", text, re.M)) or res is None}
def classify(rc, parsed):
    """Eindeutige Abbruchursache. Ein beliebiger Rueckgabecode ungleich 0 ist KEIN Nachweis fuer OOM (Owner-Befund 13.12.): OOM nur bei result=oom-kill (systemd-Urteil), Timeout nur bei result=timeout, Startfehler getrennt."""
    r = parsed["result"]
    if r is None: return "start_failed"
    if r == "oom-kill": return "oom_kill"
    if r == "timeout": return "timeout"
    if r == "success" and rc == 0: return "ok"
    return "failed"
def run_isolated(argv, **kw):
    ok, why = available()
    if not ok: raise IsolationUnavailable(why)
    env = dict(os.environ); env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    cmd = build_command(argv, **kw)
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=kw.get("runtime_max_s", 900) + 30)
    parsed = parse_systemd(r.stderr + "\n" + r.stdout); cls = classify(r.returncode, parsed)
    return {"rc": r.returncode, "stdout": r.stdout, "stderr": r.stderr, "classification": cls, "oom_killed": cls == "oom_kill", "systemd": parsed, "cmd": shlex.join(cmd)}
