# Runtime lineage (Server B, /opt/nyxa-governed-memory-mcp-runtime/dist)

The production dist is the original build plus a chain of pinned, deterministic patches. Each patch refuses unless its input
hash matches; its output hash is recorded by the admin receipt. Rebuilding = applying the same patchers (from these commits) to
the same inputs; every step was re-run on Server B from the commit and produced the identical bundle hash before submission.

| Step | Bundle (sha256 prefix) / mandate | Commit | server.js | registry.js | toolPolicy.js | modules |
|---|---|---|---|---|---|---|
| base (pre-R11) | - | - | `0badc226` | `932f23ab` | `f135eed0` | digitalleriaPublishingV1 `aa9fa285` |
| order chain | `2d40fb4c` / ca8fd4f3 | e4f6bf5 | `5192f484` | `f9348b3a` | - | orderPassportV1 `bc7d1389`, digitalleria `f987b47c` |
| u2 experience | `6e27486b` / 654e5602 | 504523b | `01bc330e` | `69f904d0` | `0c37be95` | orderPassportV1 (504523b) |
| u3 hold/admissibility | `3865bdde` / f23b26ad | c7ac48a | `dd03e9e5` | - | - | orderPassportV1 `3d604150` |
| evidence pipeline | `8a11f9db` (pending red team + mandate) | 7c0872e | (patch of `dd03e9e5`) | (patch of `69f904d0`) | - | newsroomEvidenceStoreV1 |

Live check 2026-11-30 ~11:00 UTC: server.js `dd03e9e5`, registry.js `69f904d0`, toolPolicy.js `0c37be95`, orderPassportV1.js `3d604150`
(= repo HEAD module), digitalleriaPublishingV1.js `f987b47c` (= repo module) -> runtime and repository match for every file this
chain touches. Not covered: the remaining dist files of the original build (no source/build pipeline for them in this repository;
governed-dev holds an older TypeScript tree) - known gap, source convergence for the base remains an R10/WP6 open item.
