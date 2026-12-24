# Release package: governed Digitalleria publishing (activation request)

Status: **implemented and tested; production activation locked until owner approval.** Host and network identity are set only at build time (protected, on Server B).

## Commit and files
Branch `ccr-05bf3d01-8z9z1d`, commit **`f3b7430`** (plus this release document).

| File | Role |
|---|---|
| `article_package.py` | Package model DE/EN + cover + sources; single-read snapshot, validation, digest, rendering |
| `publisher.py` | Publisher on the Grav host (user deploy): `check`, `publish`, `verify`, `rollback`, `receive` |
| `grant_verify.py` | Human Gate grant verification (same contract as the admin executor), action `digitalleria_article_publish` |
| `executor_bridge.py` | Executor on Server B (root, existing path-unit pattern): `stage`, `ship` |
| `theme_patch.py` | Opt-in theme: cover above the title (`hero_above_title`), language switch to the sibling page (`lang_pair`) |
| `gate_patch_publish.py` | Human Gate: operation `nyxa-digitalleria-publish-v1` (extends the R10 gate) |
| `nyxa/digitalleriaPublishingV1.(ts\|js)` | NYXA toolbox declarations + runtime module |
| `install/build_bundles.py` | Builds the two activation artefacts (Server A install, Server B admin bundle) |
| `../../authority/human-authority-lifecycle/publish_worker.py` | Publisher worker: publishing operation (display and target from the staged manifest) |

## Capability IDs (connector `digitalleria-news`, registry convention `domain.object.verb`)
| ID | Risk | Effect |
|---|---|---|
| `digitalleria.article.inspect` | read | Public GETs: title, cover, OG image, language switch, hreflang |
| `digitalleria.article.verify` | read | Checks a DE/EN pair against the acceptance contract |
| `digitalleria.article.stage` | effect | Untrusted submission into the outbox only; nothing is published |
| `digitalleria.article.validate` / `.publish` / `.rollback` | effect | Only via the governed route below, never directly |

## Execution chain and executor target
MCP → `digitalleria.article.stage` → root staging (validation, content-addressed package) → existing publisher worker writes the gate binding (titles + target + full package SHA **from the staged manifest**) → **Human Gate: passkey on exactly this package SHA and target** (TTL 300 s, one-time use) → existing gate persists the signed subject → executor `nyxa-publish-ship` (path unit on `authority-grants/issued`, no timer) → ssh forced command (key restricted to `from=<Server B>`, `restrict`, fixed command) → `publisher.py receive` on the Grav host **verifies grant, digest, target and time itself** → write under the shared publishing lock → public verification → receipts on both sides.
One passkey confirmation per package is enough; there is no second prompt, and an approved order cannot be executed twice.

## Scope and permissions
- **Server A (deploy, no root):** `~/digitalleria-publisher/` (code, env, gate public key), one `authorized_keys` line with a forced command. Writes only to `user/pages/<allow-listed category>/<new slug>` (create only, never overwrite) and to its own state directory.
- **Server B (root via admin bundle):** `/opt/nyxa-publishing`, `/var/lib/nyxa-publishing/{outbox,packages,ledger,receipts}`, `/etc/nyxa-publishing` (executor key, known_hosts, config), 2 path units, gate operation, worker, runtime module + 2 lines in `dist/toolbox/registry.js`, bridge drop-in (outbox write path only).
- No shell capability, no generic file access, no new authority, no new registry, no timer.

## Tests (all passing, run in isolation: temp directories, test key, synthetic HTML in the live theme format)
28 Python tests (`test_publishing`, `test_executor_bridge`, `test_redteam_regressions`) plus capability tests against the real live HTML of an existing bilingual article. Covered:
- successful bilingual publication, missing authorisation, expired grant, wrong target host, content manipulated after approval, forged signature
- replay (ledger, also after rollback), invalid media reference (HTML file with PNG magic, mismatched extension), path manipulation (slug, category, file names, symlinks)
- 4 parallel jobs (exactly one wins), failure during the write (no residue), language switch, OG image (no default theme image), cover above the title
- audit receipt, rollback (refused for foreign edits and forged receipts), frontmatter injection, active content, display spoofing, theme patch both-or-nothing

Independent red-team review (separate agent): 11 findings (3 high, 3 medium, 5 low); all fixed, each with a regression test.

## Known limits (stated honestly)
- **Manual mode** `publish --owner-instruction` has the same trust level as the existing per-article scripts: any process running as deploy could also write pages directly. It is recorded in the receipt and **not reachable** via the executor transport.
- The publisher's `verify` checks rendered HTML; a visual check (screenshot) is not part of it.
- The theme fix is opt-in. The existing per-route list in the base template (maintained by another session) stays unchanged.

## Rollback
- Per article: `publisher.py rollback <pkg> --receipt <own receipt>` (moves out only files whose hashes are unchanged).
- Theme: `theme_patch.py revert` (only if unchanged since the patch).
- Server B: `bundle-server-b.sh --rollback` (gate, registry, worker from backup; units and drop-in removed).
- Server A: `install-server-a.sh --rollback` (`authorized_keys` from backup, installation directory moved out).

## Activation (after approval)
1. Server B: build the bundle with live pins (gate, registry, worker) in protected storage, submit it to the admin inbox → **passkey** → executor `--apply` / `--verify`.
2. Server A: `install-server-a.sh --apply` as deploy, with the executor public key that step 1 generated.
3. Controlled end-to-end call: an unauthorised transport request must be refused (forced command reached, nothing published), then the first real article through the chain (stage → passkey → publish → verify).
