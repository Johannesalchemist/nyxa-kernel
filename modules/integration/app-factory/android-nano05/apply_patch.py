#!/usr/bin/env python3
"""Apply the Nano.05 Kotlin runtime to an Android repo checkout. Idempotent. Usage: apply_patch.py <android_repo>"""
import os, shutil, sys
repo, here = sys.argv[1], os.path.dirname(os.path.abspath(__file__))
java = os.path.join(repo, "app/src/main/java/eu/future24/nyxanative/core")
tj = os.path.join(repo, "app/src/test/java/eu/future24/nyxanative")
tr = os.path.join(repo, "app/src/test/resources/nano05")
os.makedirs(tr, exist_ok=True)
shutil.copy(os.path.join(here, "NanoRuntime.kt"), java)
shutil.copy(os.path.join(here, "NanoRuntimeTest.kt"), tj)
for f in ("bundle.bin", "reference.json"): shutil.copy(os.path.join(here, "res", f), tr)
p = os.path.join(java, "Build001.kt"); s = open(p, encoding="utf-8").read()
old = s[s.index("    fun register(reg: CapabilityRegistry, dir: File?)"):s.index("// ---------------------------------------------------------------- traffic light")]
new = '''    const val LANGUAGE_ID = "nano.05.language"
    private fun bound(s: NanoSlot): Pair<CapabilityState, String> {
        if (s.state() == CapabilityState.NOT_CONFIGURED) return CapabilityState.NOT_CONFIGURED to "no weights installed; nothing simulated"
        if (s.id != LANGUAGE_ID) return CapabilityState.DEGRADED to "weights present, runtime not yet bound"
        return when (val r = NanoBundle.load(s.weights, s.id)) {
            is NanoBundle.Load.Ok -> CapabilityState.DEGRADED to "DEV artefact bound (weights sha256 ${r.model.weightsSha256.take(12)}); not qualified; production NO-GO"
            is NanoBundle.Load.Err -> CapabilityState.UNAVAILABLE to "bundle rejected: ${r.code}"
        }
    }
    fun register(reg: CapabilityRegistry, dir: File?) = slots(dir).forEach { s ->
        val (st, note) = bound(s)
        reg.register(Capability(s.id, CapabilityKind.MODEL, "0", st, "nano-slot", note))
    }
    /** Runs the verified Nano.05 bundle; null when the slot is not bound (never simulates an answer). */
    fun language(dir: File?, text: String, minMargin: Double = 0.0): NanoResult? {
        val s = slots(dir).first { it.id == LANGUAGE_ID }
        return (NanoBundle.load(s.weights, s.id) as? NanoBundle.Load.Ok)?.model?.infer(text, minMargin)
    }
}

'''
if "LANGUAGE_ID" not in s:
    s = s.replace(old, new); open(p, "w", encoding="utf-8").write(s)
print("patched", repo)
