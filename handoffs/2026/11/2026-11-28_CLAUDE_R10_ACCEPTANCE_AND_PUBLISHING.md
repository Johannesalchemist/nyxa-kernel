# R10 acceptance + Digitalleria publishing activation (2026-11-28)

## R10 acceptance (bound Claude transport, Server A -> B)
| Criterion | Result |
|---|---|
| A1 installation | installed (21:15 UTC on 27.11.); live effectiveness check 20/20 (`R10_LIVE_EFFECT_OK`); runner hotfix adopted into the repo (byte-identical) |
| A2 request -> PENDING | ✔ 11 s |
| A3 frame mandate | ✔ passkey -> ACTIVE; **ALLOW** in scope (`governed-dev:/authority-v1/R10-A3-allow-…`, post-patch typecheck in the isolated test runner, `SUPPORTED`); **replay** DENY (`REPLAY: already_executed`); **out of scope** (silicon-dev) ESCALATE `patch_mandate_required`, no file; **release** -> REVOKED; write after release ESCALATE; mandate survived several bridge restarts |
| A4 admin bundle | ✔ probe as root (`uid=0`), APPLIED, no re-run; frame grant ignored by the executor |

Fixes needed for A3 (admin bundles approved by passkey): dev scope for the bound bridge (`draft`, write path governed-dev only); isolated post-patch test runner (only this unit may create sandbox namespaces; agent units keep `RestrictNamespaces=yes`).

## Digitalleria publishing
Activated in production: Server B (gate op, worker, executor bridge, path units, executor key, runtime wiring 1+2), Server A (deploy install, forced-command entry bound to Server B). Capability `digitalleria.article.*` registered. Over MCP, verified: read capabilities live; direct effect calls refused; `stage` -> gamma ALLOW -> outbox -> root staging refuses an invalid package (no package, no gate offer).
Not executed: the positive publication run (the article was cancelled by the owner). Details: `modules/publishing/digitalleria/RELEASE.md`.

## CEE-01
CEE-01 not accepted; CEE-01b (ACS-lite) accepted with synthetic data only; see `research/cee-01/README.md`.
