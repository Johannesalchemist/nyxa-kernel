// ADR-0006 production prober (P0 item 5). An independent principal ("prober", own runtime channel data-prober) observes the live
// effect of a deployment; it is neither the implementer (claude) nor the reviewer (codex), and it runs NO model: each subject has a
// fixed, deterministic probe defined here. Reuses the mailbox worker core (pollOnce: leases, nonces, gamma-governed transitions);
// this file is the runner side: it reads spooled probe jobs and writes one result per job.
// A probe request names probe_subject, commit, receipt, bundle and test_vector (all exactly once). The prober reads the vector from
// the root-owned vector store, MEASURES every deployed file itself and checks the subject's live contract. Only then:
//   probe[<S>]: PASS for commit <C>
// Anything missing or unknown -> FAIL with the reason (never PASS on absence). Subjects without a probe here -> FAIL undefined.
// Provenance: Claude Code, 2026-12-09.
import fs from "node:fs"; import path from "node:path"; import { spawnSync } from "node:child_process"; import { createHash } from "node:crypto";
const sha = (b) => createHash("sha256").update(b).digest("hex");
const HEX64 = /^[0-9a-f]{64}$/, HEX40 = /^[0-9a-f]{40}$/, SUBJ = /^[A-Za-z0-9._-]{1,64}$/, UUID = /^[0-9a-f-]{36}$/;
export function probeJob(body) {
  const one = (k) => { const m = [...String(body ?? "").matchAll(new RegExp(`^${k}: (.*)$`, "gm"))]; return m.length === 1 ? m[0][1] : null; };
  const j = { subject: one("probe_subject"), commit: one("commit"), receipt: one("receipt"), bundle: one("bundle"), vector: one("test_vector") };
  return SUBJ.test(j.subject ?? "") && HEX40.test(j.commit ?? "") && UUID.test(j.receipt ?? "") && HEX64.test(j.bundle ?? "") && HEX64.test(j.vector ?? "") ? j : null;
}
const systemctl = (run, ...a) => String(run("systemctl", a, { encoding: "utf8", timeout: 20_000 }).stdout ?? "").trim();
/** Live contracts per subject. Each returns a list of failures (empty = contract holds). */
export const CONTRACTS = Object.freeze({
  // H6 v3 is INSTALL ONLY: new units present and valid, nothing enabled or running, worker timer still paused
  H6: (run) => { const f = [];
    for (const u of ["nyxa-claude-proxy.service", "nyxa-claude-cli.socket", "nyxa-claude-runner.path", "nyxa-claude-worker.timer"]) {
      const act = systemctl(run, "is-active", u), en = systemctl(run, "is-enabled", u);
      if (act !== "inactive") f.push(`${u} active=${act || "unknown"}`); if (en !== "disabled") f.push(`${u} enabled=${en || "unknown"}`); }
    const v = run("systemd-analyze", ["verify", "/etc/systemd/system/nyxa-claude-proxy.service", "/etc/systemd/system/nyxa-claude-cli.socket", "/etc/systemd/system/nyxa-claude-runner.service"], { encoding: "utf8", timeout: 60_000 });
    if (v.status !== 0) f.push(`systemd-analyze verify exit=${v.status}`);
    return f; },
});
export function probe(job, { vectors = "/var/lib/nyxa-status-ledger/vectors", root = "/", run = spawnSync, contracts = CONTRACTS, vectorOwner = 0 } = {}) {
  const FAIL = (why) => `probe[${job.subject}]: FAIL for commit ${job.commit}\nreason: ${why}`;
  const c = contracts[job.subject]; if (!c) return FAIL("no probe defined for subject");
  let vb; try { const p = path.join(vectors, `${job.vector}.json`), st = fs.lstatSync(p); if (!st.isFile() || st.uid !== vectorOwner) throw 0; vb = fs.readFileSync(p); } catch { return FAIL("test vector not in the root-owned store"); }
  if (sha(vb) !== job.vector) return FAIL("test vector hash mismatch");
  let v; try { v = JSON.parse(vb.toString("utf8")); } catch { return FAIL("test vector unreadable"); }
  if (v.subject !== job.subject || v.commit !== job.commit || !Array.isArray(v.deployed) || v.deployed.length === 0) return FAIL("vector not bound to subject/commit or without deployed files");
  const meas = [];
  for (const [p, h] of v.deployed) {
    if (!/^(opt|etc|usr|var)\/[A-Za-z0-9._@\/-]{1,300}$/.test(p) || p.split("/").includes("..")) return FAIL(`deployed path refused: ${p}`);
    let b; try { b = fs.readFileSync(path.join(root, p)); } catch { return FAIL(`deployed file missing: ${p}`); }
    const got = sha(b); meas.push(`${got}  ${p}`); if (got !== h) return FAIL(`deployed file differs from tested bytes: ${p}`);
  }
  const bad = c(run); if (bad.length) return FAIL(bad.join("; "));
  return `probe[${job.subject}]: PASS for commit ${job.commit}\nmeasured_manifest_sha256: ${sha(meas.map((l) => l + "\n").join(""))}\nreceipt: ${job.receipt}\nbundle: ${job.bundle}`;
}
/** Runner side: one result per spooled job, bound to the job nonce (same spool protocol as the codex runner). */
export function main({ jobs = "/var/lib/nyxa-prober-spool/jobs", results = "/var/lib/nyxa-prober-spool/results", opts = {} } = {}) {
  for (const n of fs.readdirSync(jobs).filter((x) => /^m-[0-9a-f]{32}\.json$/.test(x))) {
    let job; try { job = JSON.parse(fs.readFileSync(path.join(jobs, n), "utf8")); } catch { continue; }
    const id = job.message_id; if (id !== n.slice(0, -5)) continue;
    try { if (JSON.parse(fs.readFileSync(path.join(results, n), "utf8")).nonce === job.nonce) continue; } catch { /* none yet */ }
    const pj = probeJob(job.body), text = pj ? probe(pj, opts) : "probe[?]: FAIL\nreason: probe request malformed (probe_subject, commit, receipt, bundle, test_vector exactly once)";
    const p = path.join(results, n), tmp = `${p}.tmp-${process.pid}`;
    fs.writeFileSync(tmp, JSON.stringify({ message_id: id, nonce: job.nonce, ok: true, result: text, result_sha256: sha(text), at: new Date().toISOString() }), { mode: 0o640, flag: "wx" }); fs.renameSync(tmp, p);
  }
}
if (process.argv[1] && process.argv[1].endsWith("effectProber.mjs")) main();
