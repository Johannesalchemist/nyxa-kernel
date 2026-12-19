"""Test harness: heartbeat (20 s, RSS), progress file, per-unit atomic evidence, resume, timeouts."""
import os, json, time, threading, resource, sys
def rss_mb(): return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
def save_atomic(path, obj):
    tmp = path + ".tmp"; open(tmp, "w").write(json.dumps(obj, indent=1)); os.replace(tmp, path)
class Harness:
    def __init__(self, outdir, name, hb=20, timeout=1200):
        self.dir = outdir; os.makedirs(outdir, exist_ok=True); self.name = name; self.t0 = time.time(); self.stage = "init"; self.timeout = timeout; self.deadline = None; self._stop = False; self.prog = {"name": name, "stage": "init"}
        threading.Thread(target=self._beat, args=(hb,), daemon=True).start()
    def _beat(self, hb):
        while not self._stop:
            time.sleep(hb); self.prog.update({"stage": self.stage, "elapsed_s": round(time.time() - self.t0), "rss_mb": rss_mb()}); save_atomic(os.path.join(self.dir, "progress.json"), self.prog); print(f"[hb] {self.name} stage={self.stage} t={self.prog['elapsed_s']}s rss={self.prog['rss_mb']}MB", file=sys.stderr, flush=True)
    def start_unit(self, key): self.stage = key; self.deadline = time.time() + self.timeout
    def check(self):
        if self.deadline and time.time() > self.deadline: raise TimeoutError(f"unit {self.stage} exceeded {self.timeout}s")
    def done(self, key): return os.path.exists(os.path.join(self.dir, f"unit_{key}.json"))
    def save_unit(self, key, obj): obj["_resources"] = {"rss_mb": rss_mb(), "unit_wall_s": round(time.time() - (self.deadline - self.timeout), 1)}; save_atomic(os.path.join(self.dir, f"unit_{key}.json"), obj)
    def load_unit(self, key): return json.load(open(os.path.join(self.dir, f"unit_{key}.json")))
    def stop(self): self._stop = True
