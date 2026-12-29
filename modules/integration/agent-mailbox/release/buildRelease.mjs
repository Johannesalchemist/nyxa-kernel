// INV-MAILBOX-01 / MAILBOX-DRIFT-01: deterministic release assembly for the mailbox core.
// The runtime file dist/toolbox/agentMailboxV1.js is a verbatim copy of agentMailboxV1.mjs (no transpile, no bundling, no dependencies
// besides node: builtins - asserted below). A "build" is therefore: read the blob at a fixed commit, check its imports, copy it, write a manifest.
// Inputs are the git object store only (never the working tree), so two builds on different paths/times must give identical bytes.
// usage: node buildRelease.mjs <repo> <commit> <outDir>
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { pathToFileURL } from "node:url";

export const SRC = "modules/integration/agent-mailbox/agentMailboxV1.mjs";
export const DEST = "dist/toolbox/agentMailboxV1.js";
const sha = (b) => crypto.createHash("sha256").update(b).digest("hex");
const git = (repo, ...a) => execFileSync("git", ["-C", repo, ...a], { maxBuffer: 64 << 20 });
const canonical = (v) => Array.isArray(v) ? `[${v.map(canonical).join(",")}]` : v && typeof v === "object" ? `{${Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canonical(v[k])).join(",")}}` : JSON.stringify(v);

/** Every import must be a node: builtin: the artifact then has no dependency lock to drift. */
export function assertNoExternalDeps(text) {
  const bad = [...text.matchAll(/^\s*import\s[^"']*["']([^"']+)["']/gm)].map((m) => m[1]).filter((s) => !s.startsWith("node:"));
  if (bad.length) throw new Error("external_import:" + bad.join(","));
  if (/\brequire\(|\bimport\(\s*["'](?!node:)/.test(text)) throw new Error("dynamic_external_import");
}

const BUNDLES = "modules/integration/agent-mailbox/install";
const statesOf = (b) => { const m = /export const STATES = (\[[^\]]*\])/.exec(b.toString())?.[1]; return m ? JSON.parse(m) : null; };

/** Generations that exist only as a deployed artifact: an approved single-token patch applied by one of the bundle scripts in install/.
 * Derived from the bundle's own constants, never a hand-kept list, so a changed bundle changes this or fails loudly. */
export function patchedGenerations(repo, commit) {
  let names = [];
  try { names = git(repo, "ls-tree", "--name-only", `${commit}:${BUNDLES}`).toString().split("\n").filter((n) => /^build_mailbox_.*bundle\.py$/.test(n)); } catch { return []; }
  const out = [];
  for (const n of names) {
    const py = git(repo, "show", `${commit}:${BUNDLES}/${n}`).toString();
    const pick = (k) => new RegExp(`${k}\\s*=\\s*b"((?:[^"\\\\]|\\\\.)*)"`).exec(py)?.[1];
    const base = /LIVE_COMMIT\s*=\s*"([0-9a-f]{7,40})"/.exec(py)?.[1];
    const [oldTok, newTok] = [pick("OLD_TOKEN"), pick("NEW_TOKEN")];
    if (!base || !oldTok || !newTok) continue;                       // not a single-token patch bundle: nothing to derive
    const full = git(repo, "rev-parse", "--verify", `${base}^{commit}`).toString().trim();
    const b = git(repo, "show", `${full}:${SRC}`);
    const hits = b.toString("binary").split(oldTok).length - 1;
    if (hits !== 1) throw new Error(`patch_token_not_unique:${n}:${hits}`);  // never guess which occurrence was meant
    const patched = Buffer.from(b.toString("binary").replace(oldTok, newTok), "binary");
    out.push({ commit: full, patched_from: full, patched_by: `${BUNDLES}/${n}`, change: `${oldTok} -> ${newTok}`,
      committed_at: git(repo, "log", "-1", "--format=%cI", full).toString().trim(), bytes: patched.length, sha256: sha(patched), states: statesOf(patched) });
  }
  return out;
}

/** Every generation of the module in git history (oldest first), then the approved patched artifacts: the lineage lets a client
 * name the live generation from its hash alone. A patched entry carries `patched_from`, so a client can tell it apart from a built release. */
export function lineage(repo, commit) {
  const out = git(repo, "log", "--reverse", "--format=%H %cI", commit, "--", SRC).toString().trim().split("\n").filter(Boolean);
  const built = out.map((l) => { const [c, when] = l.split(" "); const b = git(repo, "show", `${c}:${SRC}`);
    return { commit: c, committed_at: when, bytes: b.length, sha256: sha(b), states: statesOf(b) }; });
  const seen = new Set(built.map((g) => g.sha256));
  return [...built, ...patchedGenerations(repo, commit).filter((g) => !seen.has(g.sha256))];
}

export async function buildRelease({ repo, commit, outDir }) {
  const full = git(repo, "rev-parse", "--verify", `${commit}^{commit}`).toString().trim();
  const blob = git(repo, "show", `${full}:${SRC}`); const text = blob.toString("utf8");
  assertNoExternalDeps(text);
  fs.mkdirSync(path.join(outDir, path.dirname(DEST)), { recursive: true });
  const file = path.join(outDir, DEST); fs.writeFileSync(file, blob, { mode: 0o644 });
  // contract hash as the runtime serves it (nyxa.agent.inbox {query:{contract:true}}): load the produced copy, do not trust the source text
  const probe = path.join(outDir, ".probe-agentMailboxV1.mjs"); fs.writeFileSync(probe, blob);
  const M = await import(pathToFileURL(probe).href + "?" + sha(blob).slice(0, 12)); fs.rmSync(probe);
  const served = await M.inbox("/nonexistent", { contract: true }, { channel: "c", principalMap: { c: "claude" } });
  const manifest = {
    schema: "nyxa-mailbox-release-v1", source_commit: full, source_path: SRC,
    environment: { node_major: Number(process.versions.node.split(".")[0]), dependencies: "none (node: builtins only, asserted)", build_steps: "verbatim copy of the git blob; no transpile, no bundling, no timestamps" },
    files: [{ path: DEST, bytes: blob.length, sha256: sha(blob) }],
    states: M.STATES, contract_sha256: served.contract_sha256, lineage: lineage(repo, full),
  };
  manifest.manifest_sha256 = sha(canonical(manifest));
  fs.writeFileSync(path.join(outDir, "release-manifest.json"), JSON.stringify(manifest, null, 2) + "\n");
  return manifest;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [repo, commit, outDir] = process.argv.slice(2);
  if (!repo || !commit || !outDir) { console.error("usage: node buildRelease.mjs <repo> <commit> <outDir>"); process.exit(2); }
  const m = await buildRelease({ repo, commit, outDir });
  console.log(JSON.stringify({ commit: m.source_commit, file: m.files[0], contract_sha256: m.contract_sha256, manifest_sha256: m.manifest_sha256, node_major: m.environment.node_major }));
}
