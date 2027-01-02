// Checkpoints for the Thinking 2.0 stack: strict state check, digest made when SAVING and kept apart from the state, refused states kept as evidence.
// Answers Codex m-0d4be9fdff57f449847e3ebf80d1ac5a, findings 1, 3 and 4. Simulation and shadow use only. Written by Claude Opus 5.6, 02.01.2027.
import { createHash } from "node:crypto"; import fs from "node:fs"; import path from "node:path";
export const SCHEMA = "nyxa-stack-checkpoint-v2";
export const FIELDS = Object.freeze({ records: "array", log: "array", lib: "object", hist: "object", controls: "object", open: "object", step: "number" });
const fail = (code) => { throw Object.assign(Error(code), { code }); };
const digest = (r) => createHash("sha256").update(JSON.stringify([SCHEMA, r.seq, r.bytes])).digest("hex");
/** Sorted keys, so key order never causes a false refusal. Anything JSON would change or drop is refused, never converted. */
export function encode(v, at = "$", seen = new Set()) {
  if (v === null || typeof v === "boolean" || typeof v === "string") return JSON.stringify(v);
  if (typeof v === "number") return Number.isFinite(v) && !Object.is(v, -0) ? JSON.stringify(v) : fail(`not_json_safe:${at}`);
  if (typeof v !== "object" || seen.has(v)) fail(`not_json_safe:${at}`);
  const isArray = Array.isArray(v), proto = Object.getPrototypeOf(v), keys = Reflect.ownKeys(v).filter((k) => !(isArray && k === "length"));
  if (isArray ? proto !== Array.prototype || keys.length !== v.length || keys.some((k, i) => k !== String(i)) : proto !== Object.prototype && proto !== null) fail(`not_json_safe:${at}`);
  for (const k of keys) { const d = Object.getOwnPropertyDescriptor(v, k); if (typeof k !== "string" || k === "__proto__" || !d.enumerable || !("value" in d)) fail(`not_json_safe:${at}.${String(k)}`); }
  seen.add(v); const out = isArray ? `[${v.map((x, i) => encode(x, `${at}[${i}]`, seen)).join(",")}]` : `{${keys.sort().map((k) => `${JSON.stringify(k)}:${encode(v[k], `${at}.${k}`, seen)}`).join(",")}}`;
  seen.delete(v); return out;
}
export function assertState(m) {
  if (m === null || typeof m !== "object" || Array.isArray(m) || Object.keys(m).sort().join() !== Object.keys(FIELDS).sort().join()) fail("state_fields");
  for (const [k, t] of Object.entries(FIELDS)) if ((Array.isArray(m[k]) ? "array" : m[k] === null ? "null" : typeof m[k]) !== t) fail(`state_type:${k}`);
  if (!Number.isSafeInteger(m.step + 1) || m.step < 0) fail("state_step");
}
export const memoryStore = () => { let x = null; return { put: (s) => { x = s; }, get: () => x }; };
/** One file, replaced in one step. */
export const fileStore = (file) => ({ file,
  put(s) { const tmp = `${file}.tmp-${process.pid}`, fd = fs.openSync(tmp, "wx", 0o600); try { try { fs.writeFileSync(fd, s); fs.fsyncSync(fd); } finally { fs.closeSync(fd); } fs.renameSync(tmp, file); } finally { fs.rmSync(tmp, { force: true }); } },
  get() { try { return fs.readFileSync(file, "utf8"); } catch (e) { if (e.code === "ENOENT") return null; throw e; } } });
/** states: the state itself. seals: number and digest of the newest checkpoint. verifyState: extra check of the loaded state (log chain). */
export function createCheckpoints({ states = memoryStore(), seals = memoryStore(), verifyState = () => true, keep = 20 } = {}) {
  if (states === seals || (states.file && seals.file && path.dirname(path.resolve(states.file)) === path.dirname(path.resolve(seals.file)))) fail("digest_must_be_stored_apart");
  let latched = false; const held = [], readSeal = () => { const t = seals.get(); if (t === null) return null; const s = JSON.parse(t); if (s?.schema !== SCHEMA || !Number.isSafeInteger(s.seq) || s.seq < 1) fail("seal_invalid"); return s; };
  return {
    /** A refused save is written into the seal. The next load then refuses instead of quietly using an older state. */
    save(m) {
      if (latched) return { ok: false, seq: null, why: "load_was_refused" };
      const seq = (readSeal()?.seq ?? 0) + 1, seal = (x) => seals.put(JSON.stringify({ schema: SCHEMA, seq, ...x })); let rec;
      try { assertState(m); rec = { seq, bytes: encode(m) }; if (!verifyState(JSON.parse(rec.bytes))) fail("state_verify"); } catch (e) { const why = e.code ?? "encode_failed"; seal({ sha256: null, why }); return { ok: false, seq, why }; }
      const sha256 = digest(rec); seal({ sha256 }); states.put(JSON.stringify(rec)); return { ok: true, seq, sha256 };
    },
    /** Returns a fresh object built from verified bytes, or a reason. Never throws, never returns an unverified state. */
    load() {
      let raw = null, s = null, observed = null;
      try {
        s = readSeal(); raw = states.get(); if (!s) { if (raw === null) return { ok: false, why: "no_checkpoint" }; fail("seal_missing"); }
        if (s.sha256 === null) fail("save_was_refused"); if (raw === null) fail("state_missing");
        const r = JSON.parse(raw); if (typeof r?.bytes !== "string") fail("record_invalid"); observed = digest(r);
        if (r.seq !== s.seq) fail("not_the_newest_checkpoint"); if (observed !== s.sha256) fail("digest_mismatch");
        const state = JSON.parse(r.bytes); assertState(state); if (encode(state) !== r.bytes) fail("not_canonical"); if (!verifyState(state)) fail("state_verify");
        return { ok: true, seq: s.seq, state };
      } catch (e) { const why = e.code ?? "unreadable"; latched = true; held.push({ seq: s?.seq ?? null, why, expected: s?.sha256 ?? null, observed, raw }); if (held.length > keep) held.shift(); return { ok: false, why }; }
    },
    /** Evidence only: no raw state here, so nothing refused can reach recall or learning by this way. */
    recover() { const was = latched; latched = false; return was; },
    quarantine: () => held.map(({ raw, ...x }) => ({ ...x, size: raw?.length ?? 0 })),
    evidence: (i) => held[i]?.raw ?? null,
  };
}
