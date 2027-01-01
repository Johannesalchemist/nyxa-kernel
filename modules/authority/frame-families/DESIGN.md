# Frame families (Authority V2 extension) — design

Owner: Johannes Süß · Author: Claude Code · 2026-12-02 · Status: DESIGN → implementation in increments

## Goal
One owner passkey authorises a bounded **work frame** (default 7 days, revocable at any time) instead of one passkey per action.
Security-critical changes (issuer, governance, runtime/root code) keep their single-use passkey.

## Reused components (no parallel authority)
frame-v2 lifecycle (`REQUESTED → PENDING → APPROVED → CLAIMING → ACTIVE → COMPLETED|REVOKED`), publisher worker, issuer IPC with
pinned frame transactions, `MandateStore` (budgets per window/total, `derive`, `revoke`), gamma C1–C5/E0, ExecutionGate,
Authority V2 executor (once per request), agent mailbox (identity from the serving channel).

## Change: data-driven families instead of hard-coded `nyxa_apply_patch`
Today the family is hard-coded in four places (delegationPolicy `frameOperation`/`validEffectPath`, lifecycle `FRAME`,
framePublisher `FRAME`, issuer `frame_transactions` pins). New: one root-owned registry `families.json`, pinned by hash in
the issuer config, read by all four. Adding a family = registry entry + frame files + pins (data, one passkey), **no code change**.

```json
{ "schema": "nyxa-frame-families-v1",
  "families": [
    { "root": "governed-dev", "action": "nyxa_apply_patch", "scopePrefix": "governed-dev:/", "class": "development",
      "actors": ["chatgpt", "claude", "sophia"], "maxTtl": 604800, "budget": {"perWindow": 30, "effects": 100, "total": 300} },
    { "root": "nyxa-diag", "action": "nyxa_ops_probe", "scopePrefix": "nyxa-diag:/", "class": "diagnostics",
      "actors": ["chatgpt", "claude", "codex"], "maxTtl": 604800, "budget": {"perWindow": 30, "effects": 30, "total": 300} }
  ] }
```

## Family classes (risk-graded budgets)
| class | examples | effect | default budget / 7 d | rollback |
|---|---|---|---|---|
| diagnostics | ops probes (receipts, unit state, journal counts, metadata, ledger) | none | 300 calls | n/a |
| development | `nyxa_apply_patch` in governed-dev / silicon-dev | dev tree only | 300 | git revert |
| reversible | restart of allowlisted NYXA units, re-run of fixed test targets | bounded, reversible | 30 | unit restart |
| operations | fixed, parameter-checked operational tasks with receipt + rollback step | bounded | 10 | mandatory rollback step |

Never via frames: issuer/governance/runtime/root-code changes, new families, budget increases (each needs its own passkey).

## Invariants
- No self-authorisation: an agent can request a frame, only the owner's passkey activates it; `derive` stays within the
  parent's actors, action, scope and budget; budgets and TTL come from the registry, not from the request.
- Principal binding: actor = server-derived identity of the serving channel (`NYXA_DEVELOPMENT_ACTOR` / channel map), never
  from the proposal. Codex gets its own development actor on its worker channel.
- Target binding: scope and target must match the family prefix (`validEffectPath` per family root).
- Every frame execution leaves gamma + audit evidence; revocation is immediate (`MandateStore.revoke`), lifecycle → REVOKED.

## Increments
1. Registry + family-aware validation in delegationPolicy/lifecycle/publisher/issuer (data-driven), behaviour for the
   existing dev family unchanged (regression tests on today's frames and pins).
2. Diagnostics family `nyxa-diag` with the ops-probe runner (`modules/authority/ops-probe`), Codex as third principal.
3. Reversible family (allowlisted restarts) and operations family with mandatory rollback step.
