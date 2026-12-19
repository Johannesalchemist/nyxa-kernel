# P0 production acceptance: reconstructed HOLD criteria (2026-11-30)

No document defines "P0 HOLD" as one list. Reconstructed from the binding orders (R10 human authority, R11 system integration and
production closure: "GREEN only on verified productive effect", "no standing root rights for agents", "source convergence,
reproducible builds, cryptographic agent identity") and checked against today's evidence. Infrastructure details stay in the
protected reports on Server B (not in this public repository).

| # | Criterion (source) | Status | Evidence | Remaining work |
|---|---|---|---|---|
| 1 | Human Gate authority chain: request -> passkey -> one-time execution, replay/revoke (R10 A1-A4) | **PASS** | R10 A1-A4; today many passkey bundles with receipts, replay DENY, revoke | - |
| 2 | No standing root-equivalent rights for agents (R11 WP1) | **FAIL (deferred by owner)** | protected privilege report (30.11.): blanket rights still exist for several accounts, the remote agent channel shares the admin identity | owner decision; plan in the R11 handoff |
| 3 | Governed functional chain with verified effect | **PASS** | fi-02 passport PASS; evidence 33/33 verified; mailbox Ari<->Claude both directions VERIFIED; Codex worker live delivery | - |
| 4 | Source = runtime, reproducible build (WP6) | **PARTIAL** | RUNTIME-LINEAGE.md: all files touched by the R11 chain match the repo, pinned patches rebuild identically | base dist has no source/build here |
| 5 | Cryptographic agent identity (WP6) | **PARTIAL** | identity = server-derived channel; Ed25519 agent passports exist, enforcement in observe mode | per-agent keys, attestation required |
| 6 | Actor identity in the audit | **PARTIAL** | audit records transport only; order passport rates identity PARTIAL | record the server-derived principal in the audit |
| 7 | Positive publishing run (WP3) | **OPEN (by design)** | chain active; no regular article yet | next regular article |
| 8 | Operational resilience (WP5) | **PARTIAL** | consumer discovery live; registry epoch + runner quarantine implemented and tested | deploy both bundles (passkeys) |
| 9 | Security P0 (status guard) | **PASS** | DENY rc 126; rails/snapshot ALLOW | - |
| 10 | Runtime mode | **DECISION** | governance mode `draft` on all channels | owner: intended production mode? |

**Conclusion:** HOLD is justified by #2 (owner-deferred) and the PARTIAL items #4-#6/#8. Functional readiness (#1, #3, #9) is proven by
production evidence. Smallest path: deploy #8, record principals in the audit (#6), then owner decisions #2 and #10.
