# Handoff 2026-12-08: CRG-01 coordination order (Claude)

## P0 infrastructure

| # | Status | Evidence |
|---|---|---|
| 1 | **Cause proven, fix staged, passkey open** | See P0.1 below. |
| 2 | **Documented and live-checked** | See P0.2 below. |
| 3 | **Generator done, bundle staged, passkey open** | See P0.3 below. |
| 4 | **Prepared, not yet submitted** | See P0.4 below. |
| 5 | **Partial** | See P0.5 below. |

**P0.1: failed mandate request 0e547e93**
- Publisher journal, 09:37:12Z: `framePublisher.trusted_directory(data/<op>)` → `[Errno 2]`.
- Cause: only `governed-dev-regular-chatgpt` had a frame data directory (bundle 92bc90e4, 2026-11-28). In the journal only regular was ever published.
- Fix: `human-authority-lifecycle/build_framedir_bundle.py`. As a regression check it reproduces template ce042918 of the old bundle exactly.
- Bundle 199493ba is staged; passkey proposal 7dba346a is open.
- 199493ba is identical to 5d6e5f57 except for a comment. The comment was needed because staging replay protection rejects an identical SHA.

**P0.2: mailbox interface**
- `write-contracts/README.md` covers send, read, transition, mandate request, actor binding and known error patterns.
- Inbox read checked live: it needs `{query:{…}}`.

**P0.3: Codex snapshot sync**
- `admin-executor/build_codex_snapshot_bundle.py`. Commit, tar SHA and file-content fingerprint are pinned; the Python and Bash fingerprints are checked to be equal.
- The bundle writes `.nyxa-snapshot.json` into the snapshot.
- Bundle 03f68421 for 45aed24 is staged. It will be submitted again (new SHA) once P0.1 is done.

**P0.4: route registry renewal**
- r4 → r5 (`/home/jo/nyxa-framedir/route-r5.sh` on A, sha256 d7ab3406).
- It differs from the r3→r4 bundle you approved on 2026-12-06 only in the revision numbers.
- It is submitted after P0.1. Expiry is about 2026-12-13.

**P0.5: end-to-end communication**
- Claude→Ari, Claude→Codex and the read path are verified.
- Ari→Claude (mailbox) has been open since 2026-12-01. Ari has not picked up any message since then; the open messages include m-e0920de1.
- Ari's authority channel works: request 0e547e93 reached the publisher.

**Finding:** `nyxa-admin-bundle-v1` has exactly one binding slot. A second submission overwrites the binding of the first, so admin bundles must be submitted strictly one after another. This is not fixed, only documented.

## P1 CRG-01

- v2 is in `research/crg-01/RESULTS.md`, section v2: equal conditions, a strength × duration grid, and a placebo arm.
- Negative results and v1 raw data are kept.
- Thinking 2.0, NRN and stage 2 (real small models, CPU) are listed as open in `OPEN.md`.
- The Codex review is waiting for snapshot 45aed24.

## P2 older orders (inventory; nothing executed twice)

| Message | Topic | Classification |
|---|---|---|
| m-275fa0b8 | Receipt for the snapshot a002095 | **Done** (m-210615dc COMPLETED, grants documented) |
| m-7f29526c, m-7ebc80ae | movie-vfx-pilot | **Deferred**: production line, no P0/P1 relevance |
| m-a42a32a5 | movie-editor-integration | **Deferred** |
| m-ce609f09 | media-bible | **Deferred** |
| m-ef719493 | world-factory | **Deferred** |
| m-ba976e03 | pantheon-spatial-web | **Deferred** |
| m-a249daae | low-friction realtime | **Deferred**: check against P0.5 before restart |
| m-88251543 | mailbox-observer | **Overlaps P0.5**: restart it after Ari's round trip works |
| m-2299007a | cip-snapshot | **Largely superseded** by P0.3 (generator); a remainder is still to be checked |

Deferred means not checked for currency. Before a restart, Ari or Johannes sets the priority.

## Order of approvals for Johannes

All approvals go through https://auth.future24.eu.

1. Framedir 199493ba (now).
2. Then Ari's mandate request.
3. Route r5.
4. Codex snapshot.
