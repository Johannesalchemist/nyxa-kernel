# Admin receipt status — review handoff

**Owner:** Johannes Süss. **Agent:** Ari / Codex. **Date:** 2026-12-03 Europe/Berlin. **State:** candidate on `agent/read-only-receipt-status`; not deployed. **Review:** independent security and integration review pending. **Predecessor:** admin executor at `7b2a1cc`.

## Verified observations

- On Server B, admin grant `a96d197b-ccfe-4c5e-a361-945ccdad1923` produced an `APPLIED` receipt, `RI_VERIFIED`, and 28/28 tests. Four snapshot hashes and TAP hash match the read-only export. The Codex home remains inaccessible to `jo`.
- The live `nyxa_authority_status` method requires the request's actor to equal `NYXA_DEVELOPMENT_ACTOR`. The admin-bundle Request-ID `1b1b10b3-c95c-4f77-b249-1636974083c8` was submitted through a distinct issuer/admin path; `unknown_request` is expected from this development lifecycle API.

## Files and hashes

- `modules/authority/admin-executor/admin_status.py`: `d97de731ab2a583c1e870ea627ad81033c44ad00bb486c3528ad5986f9440288`
- `modules/authority/admin-executor/test_admin_status.py`: `b18f097db5fb31bd5c918f72ce3775ba40d4f814667ea2ac5a881a015a760c44`
- `modules/authority/admin-executor/STATUS-READ.md`: `48047cd23c22c6271d88a792d389b4520c4e1ca65d95ed5aca4b3a80712d993c`

## Result and next action

The bounded reader handles grant IDs, projects only four fields, and fails closed on malformed or ambiguous receipts. Sixteen relevant tests pass. It is not wired to the live NYXA MCP endpoint and gives no new access by itself. Integrate with a constrained root-owned projection and actor-bound I0 read tool, review independently, deploy through Human Gate, and test through both ChatGPT and Claude. Keep the existing lifecycle actor boundary intact. The status of the other cognitive-loop HOLD items is unchanged.
