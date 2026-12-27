// Calls the Rust gate from Node. Same signature and same result shape as evaluateProposal(proposal, context) in governance/gamma.js.
// Expects a proposal that already passed parseProposal(). Anything outside that contract throws gamma_input_refused: the caller gets no decision,
// so it can never be read as ALLOW. rationale, opposition, payload, actor and scope are not handed over at all.
import { readFileSync } from "node:fs";
const MODES = ["observe_only", "document", "suggest", "draft", "supervised_execute"], CAPS = ["I0", "I1", "I2", "I3"], RISKS = ["none", "low", "medium", "high"];
const GRANTS = ["not_presented", "valid", "invalid_grant_id", "capability_mismatch", "target_mismatch", "expired", "already_consumed"];
const HEADER = 32, CLAIM = 12, enc = new TextEncoder(), dec = new TextDecoder();
const refuse = (what) => { throw Object.assign(new Error("gamma_input_refused"), { code: "gamma_input_refused", what }); };
const code = (list, v, what) => { const i = list.indexOf(v); return i < 0 ? refuse(what) : i; };
const bool = (v, what) => (v === true ? 1 : v === false || v === undefined ? 0 : refuse(what));
const str = (v, what) => (typeof v !== "string" ? refuse(what) : v);

export function loadGate(file = new URL("./nyxa_gamma.wasm", import.meta.url)) {
  const x = new WebAssembly.Instance(new WebAssembly.Module(readFileSync(file)), {}).exports;   // no imports: the module cannot reach anything outside
  let mem = new Uint8Array(0), view, base = 0;
  const room = (n) => { base = x.reserve(n) >>> 0; if (mem.buffer !== x.memory.buffer) { mem = new Uint8Array(x.memory.buffer); view = new DataView(x.memory.buffer); } };
  const text = (n) => { room(n); return dec.decode(mem.subarray(base, base + n)); };
  const table = text(x.table()).split("\n").map((l) => { const [outcome, domain, reason] = l.split("|"); return { outcome, domain: domain || null, reason }; });
  const protectedPrefixes = text(x.protected()).split("\n");
  // Lone surrogates cannot be written as UTF-8. encodeInto turns them into U+FFFD, which no rule of the gate distinguishes from them.
  const put = (s, at) => enc.encodeInto(s, mem.subarray(at)).written;

  function evaluateProposal(p, c) {
    const claims = p.claims, target = str(p.target, "target"), tp = c.toolPolicy;
    if (!Array.isArray(claims) || claims.length === 0) refuse("claims");
    let max = HEADER + target.length * 3;
    for (const k of claims) max += CLAIM + (str(k.source, "source").length + (k.asOf === undefined ? 0 : str(k.asOf, "asOf").length)) * 3;
    room(max);
    const b = base, unknown = bool(c.effectRadiusUnknown, "effectRadiusUnknown"), r = c.effectRadius;
    if (typeof c.now !== "number") refuse("now");
    if (r !== undefined && typeof r !== "number") refuse("effectRadius");
    mem[b] = bool(c.backendDegraded, "backendDegraded") | (tp ? 2 | bool(tp.allowedInV01, "allowedInV01") << 2 | bool(tp.requiresHumanApproval, "requiresHumanApproval") << 3 : 0) | bool(c.mandateAuthorized, "mandateAuthorized") << 4 | unknown << 5;
    mem[b + 1] = code(MODES, c.mode, "mode");
    mem[b + 2] = tp ? code(MODES, tp.minimumMode, "minimumMode") : 0;
    mem[b + 3] = tp ? code(CAPS, tp.capabilityClass, "capabilityClass") : 0;
    mem[b + 4] = tp ? code(RISKS, tp.executionRisk, "executionRisk") : 0;
    mem[b + 5] = code(CAPS, p.estimatedIrreversibility, "estimatedIrreversibility");
    mem[b + 6] = c.humanGrant ? code(GRANTS, c.humanGrant.status, "humanGrant") : 0;
    mem[b + 7] = r === undefined ? 0 : 1;
    view.setFloat64(b + 8, c.now, true); view.setFloat64(b + 16, r ?? 0, true);
    let at = b + HEADER; const tl = put(target, at); at += tl;
    view.setUint32(b + 24, tl, true); view.setUint32(b + 28, claims.length, true);
    for (const k of claims) {
      const has = k.asOf !== undefined, s = put(k.source, at + CLAIM), a = has ? put(k.asOf, at + CLAIM + s) : 0;
      mem[at] = k.tag === "EXTERNAL_EVIDENCE" ? 1 : 0; mem[at + 1] = has ? 1 : 0; mem[at + 2] = 0; mem[at + 3] = 0;
      view.setUint32(at + 4, s, true); view.setUint32(at + 8, a, true); at += CLAIM + s + a;
    }
    const v = x.decide(at - b) >>> 0;
    if (v === 0xffffffff) refuse("message");
    const d = table[v & 0xff];
    return { outcome: d.outcome, domain: d.domain, reason: d.reason.includes("#") ? d.reason.replace("#", String(v >>> 8)) : d.reason };
  }
  return { evaluateProposal, protectedPrefixes, table, memoryBytes: () => x.memory.buffer.byteLength };
}
