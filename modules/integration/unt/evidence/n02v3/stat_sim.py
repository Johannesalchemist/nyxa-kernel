import sys, json, random
sys.path.insert(0, ".")
from unt.gate_stats import wilson, paired_counts, paired_ni_lower, Z1
def sim(pm, pb, n, delta, rho_off, trials, rng):
    """Items: baseline correct w.p. pb; model correct w.p. pm; Korrelation ueber gemeinsames 'Schwierigkeits'-Mischen."""
    r1 = r2 = 0
    for _ in range(trials):
        m = []; b = []
        for _ in range(n):
            u = rng.random(); v = u if rng.random() < rho_off else rng.random()   # Kopplung: gleiche Randverteilungen, Korrelation ueber geteiltes u
            m.append(u < pm); b.append(v < pb)
        k = sum(m); bp = sum(b) / n
        if wilson(k, n, Z1)[0] >= bp - delta: r1 += 1
        if paired_ni_lower(*paired_counts(m, b)) >= -delta: r2 += 1
    return r1 / trials, r2 / trials
rng = random.Random(7); out = []
for n in (240, 480):
    for pb, pm, lab in [(1.0, 1.0, "H1 gleich, Baseline 1.0"), (0.97, 0.97, "H1 gleich 0.97"), (0.97, 0.94, "H0 Grenze (-0.03)"), (1.0, 0.97, "H0 Grenze Baseline 1.0"), (0.97, 0.90, "H0 klar schlechter")]:
        a, c = sim(pm, pb, n, 0.02, 0.5, 400, rng); out.append({"n": n, "scenario": lab, "p_model": pm, "p_base": pb, "delta": 0.02, "declare_NI_wilson_vs_point": a, "declare_NI_paired_newcombe": c})
json.dump(out, open("/tmp/claude-0/sim_out.json", "w"), indent=1); [print(o) for o in out]
