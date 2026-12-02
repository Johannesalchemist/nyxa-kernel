// WP3a (ADR-0003): migration of existing experience stores into the common research store format.
// Sources are READ, never modified. Each imported record keeps its ORIGINAL digest (verified on import), the migration
// writes a NEW store + manifest (source digests, output head). Rollback = restore the pre-migration head: the store is
// truncated to that head in a new file and verified; nothing in the sources changes. Provenance: Claude Code.
import fs from "node:fs"; import path from "node:path"; import { createHash } from "node:crypto";
import { append, verify, importLegacy, save, load } from "./store.mjs";
import { verifyChain } from "../cooperation/cooperation.mjs";
import { ingestRecall } from "./runtimeAdapter.mjs";
const sha = (b) => createHash("sha256").update(b).digest("hex");

export const ADAPTERS = {
  /** runtime autobiography (nyxa.experience.recall snapshot): eventHash kept; structural ingest via runtimeAdapter */
  runtime_recall: (log, src, ctx) => ingestRecall(log, JSON.parse(fs.readFileSync(src.file, "utf8")), ctx).log,
  /** mailbox state chains (inbox read snapshot): chain verified with the cooperation verifier, head hash kept */
  mailbox: (log, src, ctx) => { const m = JSON.parse(fs.readFileSync(src.file, "utf8")); const v = verifyChain(m); if (!v.ok) throw Error(`mailbox_chain_invalid:${v.errs}`);
    return importLegacy(log, [{ id: m.message.id, state: v.state, events: m.events.length, head_sha256: m.head_sha256, task_id: m.message.task_id ?? null }], { source: "mailbox", digestField: "head_sha256", recompute: () => m.head_sha256, ...ctx }); },
  /** research run artefacts (e.g. ACF-01 raw outputs): file SHA-256 is the original digest */
  run_files: (log, src, ctx) => { const recs = src.files.map((f) => ({ file: f, sha256: sha(fs.readFileSync(path.join(src.root, f))) }));
    return importLegacy(log, recs, { source: src.label, digestField: "sha256", recompute: (r) => sha(fs.readFileSync(path.join(src.root, r.file))), ...ctx }); },
};
export function migrate({ sources, out, by, at, base = null }) {
  let log = base ? load(base) : []; const before = log.length ? log.at(-1).hash : null;
  const srcDigests = sources.map((s) => ({ kind: s.kind, label: s.label ?? s.kind, digest: s.file ? sha(fs.readFileSync(s.file)) : sha(JSON.stringify(s.files)) }));
  for (const s of sources) { const a = ADAPTERS[s.kind]; if (!a) throw Error(`adapter_unknown:${s.kind}`); log = a(log, s, { by, at }); }
  log = append(log, { kind: "migration", body: { sources: srcDigests, preMigrationHead: before, entriesAfter: log.length + 1 }, provenance: { by, at } });
  const v = verify(log); if (!v.ok) throw Error(`migration_chain_invalid:${v.at}`);
  save(out, log); const manifest = { out, head: v.head, length: v.length, preMigrationHead: before, sources: srcDigests, at, by };
  fs.writeFileSync(`${out}.manifest.json`, JSON.stringify(manifest, null, 1)); return manifest;
}
/** Rollback to a previous head: new file containing the chain up to that head; refuses unknown heads. */
export function rollback({ store, toHead, out }) {
  const log = load(store); if (toHead === null) { save(out, []); return { length: 0 }; }
  const i = log.findIndex((e) => e.hash === toHead); if (i < 0) throw Error("unknown_head");
  const cut = log.slice(0, i + 1); const v = verify(cut); if (!v.ok) throw Error("rollback_chain_invalid"); save(out, cut); return v;
}
