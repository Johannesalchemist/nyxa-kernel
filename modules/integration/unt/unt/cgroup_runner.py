"""UNT-01 Ressourcenbegrenzung per cgroup v2 (Alternative zu RLIMIT_AS). Nutzt NUR unprivilegiertes `systemd-run --user` (eigene User-Einheit; keine Rechteausweitung, kein sudo).
Gemessen auf Server A (Nutzer jo, 2026-12-13): MemoryMax=64M + 200-MiB-Allokation → `oom-kill`; MemoryMax=300M + 50 MiB → success. MemoryMax zaehlt den GESAMTEN Prozess-Speicher (RSS+Cache), nicht "zusaetzlich":
Limit = Basis (Interpreter/Bibliotheken, vorher messen) + extra. Fail closed: ist Isolation nicht verfuegbar, wird NICHT ungebremst gestartet (IsolationUnavailable)."""
import os, shlex, shutil, subprocess
class IsolationUnavailable(Exception): pass
def build_command(argv, *, mem_total_mib, cpu_quota_pct=100, tasks_max=64, runtime_max_s=900, unit_prefix="unt"):
    if mem_total_mib <= 0 or runtime_max_s <= 0: raise ValueError("limits_must_be_positive")
    props = [f"MemoryMax={int(mem_total_mib)}M", "MemorySwapMax=0", f"TasksMax={int(tasks_max)}", f"CPUQuota={int(cpu_quota_pct)}%", f"RuntimeMaxSec={int(runtime_max_s)}", "NoNewPrivileges=yes", "PrivateTmp=yes"]
    return ["systemd-run", "--user", "--wait", "--pipe", "--quiet", f"--unit={unit_prefix}-{os.getpid()}"] + [x for p in props for x in ("-p", p)] + list(argv)
def available(env=None):
    """True nur, wenn systemd-run vorhanden UND der User-Manager erreichbar ist (XDG_RUNTIME_DIR/Bus)."""
    env = dict(env or os.environ); rd = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    if not shutil.which("systemd-run") or not os.path.isdir(rd): return False, "systemd_run_or_user_runtime_missing"
    env["XDG_RUNTIME_DIR"] = rd
    try: r = subprocess.run(["systemctl", "--user", "is-system-running"], env=env, capture_output=True, text=True, timeout=5)
    except Exception as e: return False, f"user_manager_unreachable:{type(e).__name__}"
    return (r.stdout.strip() in ("running", "degraded"), r.stdout.strip() or r.stderr.strip()[:80])
def run_isolated(argv, **kw):
    ok, why = available()
    if not ok: raise IsolationUnavailable(why)
    env = dict(os.environ); env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    r = subprocess.run(build_command(argv, **kw), env=env, capture_output=True, text=True, timeout=kw.get("runtime_max_s", 900) + 30)
    return {"rc": r.returncode, "stdout": r.stdout, "stderr": r.stderr, "oom_killed": "oom-kill" in (r.stdout + r.stderr), "cmd": shlex.join(build_command(argv, **kw))}
