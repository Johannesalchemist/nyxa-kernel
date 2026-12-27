// Parity proof: every case goes through the ORIGINAL governance/gamma.js and through the Rust gate; outcome, domain and reason must be identical.
// usage: node parity.mjs <dist dir of the runtime> [wasm file] [--quick] [--candidate=<dist dir>]      exit 0 = identical everywhere, 1 = at least one difference
import path from "node:path"; import { pathToFileURL } from "node:url"; import { createHash } from "node:crypto"; import { readFileSync, existsSync } from "node:fs";
import { loadGate } from "../gammaRs.mjs";
const cand = process.argv.find((a) => a.startsWith("--candidate="))?.slice(12);   // compare another JavaScript gate instead of the Rust one
const args = process.argv.slice(2).filter((a) => !a.startsWith("--")), quick = process.argv.includes("--quick"), DIST = path.resolve(args[0] ?? "");
const wasm = args[1] ?? new URL("../nyxa_gamma.wasm", import.meta.url).pathname;
const imp = (f) => import(pathToFileURL(path.join(DIST, f)).href), sha = (f) => createHash("sha256").update(readFileSync(f)).digest("hex");
const { evaluateProposal: js } = await imp("governance/gamma.js"), { TOOL_POLICIES } = await imp("policy/toolPolicy.js"), { PROTECTED_DEV_PREFIXES } = await imp("connector/pathGuard.js");
const gate = loadGate(wasm), rs = cand ? (await import(pathToFileURL(path.join(path.resolve(cand), "governance/gamma.js")).href)).evaluateProposal : gate.evaluateProposal;
if (cand) console.log("candidate", sha(path.join(cand, "governance/gamma.js")));
const parse = existsSync(path.join(DIST, "governance/proposal.js")) ? (await imp("governance/proposal.js").catch(() => ({}))).parseProposal : undefined;
console.log("oracle ", sha(path.join(DIST, "governance/gamma.js")), "\npathguard", sha(path.join(DIST, "connector/pathGuard.js")), "\nrust   ", sha(wasm), "\nnode   ", process.version);

const NOW = Date.parse("2026-12-27T11:00:00.000Z"), DAY = 86400000; let total = 0, bad = 0; const seen = new Map(), per = [];
function check(p, c) {
  total++; const a = js(p, c); let b; try { b = rs(p, c); } catch (e) { b = { outcome: "REFUSED", domain: null, reason: e.what ?? e.message }; }
  if (a.outcome !== b.outcome || a.domain !== b.domain || a.reason !== b.reason) { if (bad++ < 10) console.log("DIFF", JSON.stringify({ p, c, js: a, rs: b })); }
  const k = `${a.outcome} ${a.domain ?? "-"} ${a.reason.replace(/\d+(?=$|_no)/, "#")}`; seen.set(k, (seen.get(k) ?? 0) + 1);
}
const section = (name, f) => { const t0 = total, b0 = bad, s = performance.now(); f(); per.push([name, total - t0, bad - b0]); console.log(`${bad === b0 ? "ok  " : "FAIL"} ${name}: ${(total - t0).toLocaleString("de")} cases, ${bad - b0} differences, ${((performance.now() - s) / 1000).toFixed(1)} s`); };
const prop = (o = {}) => ({ target: "root:/README.md", estimatedIrreversibility: "I3", claims: [{ tag: "CLAIM", source: "s" }], ...o });
const pol = (o = {}) => ({ allowedInV01: true, requiresHumanApproval: false, minimumMode: "observe_only", capabilityClass: "I0", executionRisk: "none", ...o });
const ctx = (o = {}) => ({ toolPolicy: pol(), mode: "draft", now: NOW, ...o });
const iso = (ms) => new Date(ms).toISOString(), ext = (asOf, source = "s") => ({ tag: "EXTERNAL_EVIDENCE", source, ...(asOf === undefined ? {} : { asOf }) });

// 1. every combination of every finite input, with one representative per class for the open ones
section("1 all combinations of states", () => {
  const B = [false, true], M = ["observe_only", "document", "suggest", "draft", "supervised_execute"], I = ["I0", "I1", "I2", "I3"], R = ["none", "low", "medium", "high"];
  const G = [undefined, ...["valid", "not_presented", "invalid_grant_id", "capability_mismatch", "target_mismatch", "expired", "already_consumed"].map((status) => ({ status }))];
  const X = quick ? [undefined, 999, 1000, -1, 1.5] : [undefined, 0, -0, 999, 1000, 2 ** 53 - 1, 2 ** 53, -1, 1.5, NaN, Infinity], T = ["root:/README.md", "root:/src/governance/gamma.ts", "root:/a/../b"];
  const C = [[{ tag: "CLAIM", source: "s" }], [{ tag: "FACT", source: "s" }, { tag: "FACT", source: "  " }], [ext(undefined)], [ext(iso(NOW - DAY - 1))], [ext(iso(NOW))]].slice(0, quick ? 3 : 5);
  for (const backendDegraded of B) for (const effectRadiusUnknown of B) for (const mandateAuthorized of B) for (const mode of M) for (const humanGrant of G) for (const effectRadius of X) {
    const base = { backendDegraded, effectRadiusUnknown, mandateAuthorized, mode, humanGrant, effectRadius, now: NOW };
    for (const target of T) for (const claims of C) for (const estimatedIrreversibility of I) {
      const p = { target, claims, estimatedIrreversibility }; check(p, { ...base, toolPolicy: undefined });
      if (backendDegraded && (target !== T[0] || claims !== C[0])) continue;   // the original returns before it looks at anything else
      for (const allowedInV01 of B) for (const requiresHumanApproval of B) for (const minimumMode of M) for (const capabilityClass of I) for (const executionRisk of R) {
        if (!allowedInV01 && (requiresHumanApproval || executionRisk !== "none")) continue;   // likewise: refused on the line before
        check(p, { ...base, toolPolicy: { allowedInV01, requiresHumanApproval, minimumMode, capabilityClass, executionRisk } });
      }
    }
  }
});
// 2. targets: all sequences of hostile path pieces, all roots, every single UTF-16 unit in every position
section("2 targets", () => {
  const P = [...new Set(PROTECTED_DEV_PREFIXES.flatMap((p) => p.split("/").filter(Boolean)))], Z = [...P, ".", "..", "", "...", "x", "SRC", " ", "gamma.ts", "%2e%2e"], t = (target) => check(prop({ target }), ctx());
  for (const a of Z) for (const b of Z) for (const c of Z) { for (const tail of ["", "/", "//", "/."]) t(`root:/${a}/${b}/${c}${tail}`); if (!quick) for (const d of Z) t(`root:/${a}/${b}/${c}/${d}`); }
  for (const p of [...PROTECTED_DEV_PREFIXES, ...PROTECTED_DEV_PREFIXES.map((x) => x.replace(/\/$/, ""))]) for (const pre of ["", "./", "/", ".//", "x/", "../", "\\", "\n", " "]) for (const post of ["", "/", "x", ".bak", "/x", "/..", "\n", "\u2028", "\0", "\\"]) for (const root of ["root:/", "ROOT:/", "r:/", "root:", "root//", "1r:/", "-r:/", ":/", "", "a_b-9:/", "a".repeat(64) + ":/", "a".repeat(65) + ":/", "ro ot:/", "\u017foot:/", "\u212aoot:/", "root:/:/", "mailbox:/"]) t(root + pre + p + post);
  const units = quick ? [...Array(256).keys(), 0x17f, 0x212a, 0x2028, 0x2029, 0xd800, 0xdfff, 0xfeff, 0xfffd, 0xff0f] : Array(65536).keys();
  for (const u of units) { const ch = String.fromCharCode(u); for (const s of [`root:/${ch}`, `${ch}oot:/config/x`, `r${ch}ot:/config/x`, `root:/config${ch}`, `root:/con${ch}fig/x`, `root${ch}/config`, `root:/${ch}/../x`, ch]) t(s); }
});
// 3. blank sources: every UTF-16 unit alone, padded, and next to a letter; claim index
section("3 sources", () => {
  for (let u = 0; u < 65536; u++) { const ch = String.fromCharCode(u); for (const source of [ch, ` ${ch}\ufeff`, `${ch}a`, `\u0085${ch}`]) check(prop({ claims: [{ tag: "FACT", source }] }), ctx()); }
  for (const n of [1, 2, 9, 10, 255, 256, 257, 1000]) for (const i of [0, n >> 1, n - 1]) for (const wrong of [{ tag: "FACT", source: " " }, ext(undefined), ext(iso(NOW + 1))]) check(prop({ claims: Array.from({ length: n }, (_, k) => (k === i ? wrong : ext(iso(NOW)))) }), ctx());
});
// 4. evidence age: every admitted timestamp form; every day of 10,000 years; limits to the millisecond
section("4 timestamps", () => {
  const at = (asOf, now = NOW) => check(prop({ claims: [ext(asOf)] }), ctx({ now }));
  for (const off of [0, 1, 2, 999, 1000, DAY - 1, DAY, DAY + 1, -1, -1000, -DAY]) for (const now of [NOW, NOW + 0.5, 0, NaN, Infinity, -Infinity]) { at(iso(NOW - off), now); at(iso(Math.max(0, NOW - off)), now); }
  const p2 = (x) => String(x).padStart(2, "0"), DM = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  for (let y = 0; y <= 9999; y += quick ? 97 : 1) for (let m = 1; m <= 12; m++) for (let d = 1; d <= DM[m - 1]; d++) {
    if (m === 2 && d === 29 && !(y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0))) continue;
    const s = `${String(y).padStart(4, "0")}-${p2(m)}-${p2(d)}T${p2((y + d) % 24)}:${p2((y * 7 + d) % 60)}`;
    const t = Date.parse(s + "Z"); at(s + "Z", t); at(s + "Z", t - 1); at(s + "Z", t + DAY); at(s + "Z", t + DAY + 1);   // off by one millisecond in either direction would flip the decision
  }
  const f = "2026-12-27T10:59:59"; for (let len = 1; len <= 40; len++) for (const dgt of ["0", "1", "4", "5", "9", "12", "90"]) for (const lead of ["", "0", "00", "000", "0000", "00000", "0".repeat(8), "0".repeat(9), "0".repeat(20), "9", "99", "999", "90", "009"]) { const s = `${f}.${lead}${dgt.repeat(len)}Z`, t = Date.parse(s); for (const o of [-1, 0, DAY, DAY + 1]) at(s, t + o); }
  for (let h = 0; h < 24; h++) for (let m = 0; m < 60; m++) for (let s = 0; s < 60; s += quick ? 13 : 1) { const x = `2026-12-27T${p2(h)}:${p2(m)}:${p2(s)}Z`, t = Date.parse(x); at(x, t); at(x, t - 1); }
});
// 5. the real tool policies with random proposals (fixed seed, repeatable)
section("5 real tool policies, random", () => {
  let s = 20261227; const rnd = (n) => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) % n; }, pick = (a) => a[rnd(a.length)];
  const tools = Object.values(TOOL_POLICIES), M = ["observe_only", "document", "suggest", "draft", "supervised_execute"], TAG = ["FACT", "CLAIM", "INFERENCE", "HYPOTHESIS", "MEMORY", "SIMULATION", "MODEL_OUTPUT", "EXTERNAL_EVIDENCE"];
  const word = () => Array.from({ length: rnd(12) + 1 }, () => pick(["a", "Z", "/", ".", " ", "_", "-", ":", "ä", "€", "😀", "\u00a0", "\ufeff", "\ud800", "0"])).join("");
  for (let i = 0; i < (quick ? 2e4 : 3e6); i++) {
    const target = pick([() => `governed-dev:/${pick(PROTECTED_DEV_PREFIXES)}${word()}`, () => `governed-dev:/${word()}`, () => pick(["mailbox:/message", "unit-tests", "memory:/dream", "self-model:/goal"]), word])();
    const claims = Array.from({ length: rnd(4) + 1 }, () => { const tag = pick(TAG); return { tag, source: rnd(20) ? word() + "x" : word(), ...(rnd(3) ? { asOf: iso(NOW - rnd(2 * DAY) + rnd(DAY / 4)) } : {}) }; });
    check({ target, claims, estimatedIrreversibility: pick(["I0", "I1", "I1", "I2", "I3"]) }, { toolPolicy: rnd(50) ? pick(tools) : undefined, mode: rnd(3) ? "draft" : pick(M), now: NOW, backendDegraded: rnd(100) === 0,
      ...(rnd(3) ? {} : { humanGrant: { status: pick(["valid", "not_presented", "invalid_grant_id", "capability_mismatch", "target_mismatch", "expired", "already_consumed"]) } }), ...(rnd(4) ? {} : { mandateAuthorized: true }), ...(rnd(8) ? { effectRadius: pick([0, 1, 5, 999, 1000, 100000]) } : { effectRadiusUnknown: true }) });
  }
});
// 6. outside the contract the Rust gate must refuse; the original is shown next to it
const open = [];
for (const [name, p, c] of [["capability I4", prop(), ctx({ toolPolicy: pol({ capabilityClass: "I4" }) })], ["unknown grant status", prop(), ctx({ toolPolicy: pol({ requiresHumanApproval: true }), humanGrant: { status: "revoked" } })], ["risk critical", prop(), ctx({ toolPolicy: pol({ executionRisk: "critical" }) })],
  ["unknown minimum mode", prop(), ctx({ toolPolicy: pol({ minimumMode: "admin" }) })], ["free-form date", prop({ claims: [ext("27 Dec 2026 10:30 UTC")] }), ctx()], ["no claims", prop({ claims: [] }), ctx()], ["estimate missing", prop({ estimatedIrreversibility: undefined }), ctx({ toolPolicy: pol({ capabilityClass: "I1" }) })]]) {
  const a = js(p, c); let b; try { b = rs(p, c).outcome; } catch { b = "REFUSED"; } open.push([name, a.outcome, b]); if (b === "ALLOW") { bad++; console.log("FAIL outside contract", name); }
}
const same = JSON.stringify(gate.protectedPrefixes) === JSON.stringify([...PROTECTED_DEV_PREFIXES]); if (!same) bad++;
console.log(`${same ? "ok  " : "FAIL"} protected list identical (${gate.protectedPrefixes.length} entries)`);
if (parse) { let n = 0; for (const asOf of ["2026-12-27T10:00Z", "2026-12-27T10:00:00.123456Z", "2026-02-29T10:00Z", "2026-12-27T10:00:00+01:00", "2026-12-27", "27 Dec 2026", "", "2026-12-27T24:00Z", "2026-12-27T10:00:60Z"]) { let admitted = true; try { parse({ actor: "a", action: "a", target: "t", scope: "s", claims: [{ tag: "EXTERNAL_EVIDENCE", statement: "s", source: "s", asOf }], uncertainty: 0, requestedCapabilityClass: "I0", estimatedIrreversibility: "I0", provenance: { taskId: "t", runId: "r", requestingIdentity: "i" } }); } catch { admitted = false; }
  if (cand) { n++; continue; }
  const known = !rs(prop({ claims: [ext(asOf)] }), ctx({ now: Date.parse(asOf) || 0 })).reason.startsWith("stale"); if (admitted !== known) { bad++; console.log("FAIL schema and gate disagree on", asOf, { admitted, known }); } n++; } console.log(`ok   timestamp forms agree with the live proposal schema (${n})`); }
console.log("\noutside the contract   original -> rust"); for (const [n, a, b] of open) console.log(`  ${n.padEnd(22)} ${a.padEnd(8)} -> ${b}`);
console.log(`\ndecisions reached: ${seen.size} of ${gate.table.length}`); for (const [k, n] of [...seen].sort()) console.log(`  ${String(n).padStart(9)}  ${k}`);
if (seen.size !== gate.table.length) { bad++; console.log("FAIL not every decision was reached"); }
console.log(`\n${bad ? "NOT IDENTICAL" : "IDENTICAL"}: ${total.toLocaleString("de")} cases, ${bad} differences`); process.exit(bad ? 1 : 0);
