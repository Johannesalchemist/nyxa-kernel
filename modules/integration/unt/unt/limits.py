"""Harte Ressourcenbegrenzung (Prozessebene): RLIMIT_AS = aktueller virtueller Speicher + extra_mem, RLIMIT_CPU. Nur im Prozess aufrufen, der danach trainiert (nicht in Test-/Orchestrator-Prozessen)."""
import resource
def vm_size_mib():
    for l in open("/proc/self/status"):
        if l.startswith("VmSize:"): return int(l.split()[1]) / 1024
    return 0.0
def apply_hard_limits(extra_mem_mib, max_cpu_s):
    base = vm_size_mib(); lim = int((base + extra_mem_mib) * 1024 * 1024); resource.setrlimit(resource.RLIMIT_AS, (lim, lim))
    cpu = int(resource.getrusage(resource.RUSAGE_SELF).ru_utime + resource.getrusage(resource.RUSAGE_SELF).ru_stime) + int(max_cpu_s); resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 5))
    return {"vm_base_mib": round(base, 1), "as_limit_mib": round(lim / 1048576, 1), "cpu_limit_s": cpu}
