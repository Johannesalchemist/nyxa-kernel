# R11 System integration and consolidation (2026-11-28), handoff for Ari

Baseline: R10 (`9f78862`). Status labels: **I** = implemented, **T** = tested, **P** = in production with verified effect.

## 1. Digitalleria language switching (P0): I · T · P
- `theme_patch.py` (commit `31fdefe`, final anchor fix in the next commit): the language mapping comes **dynamically** from Grav's existing page relations (`page.translatedLanguages`). This replaces the hand-maintained route lists in three places: `dg_article_no_en`, the EN switch, and `og:url`.
- Applied under the shared publishing lock with hash pins, concurrency check, dry run, backup and receipt. Revert: `theme_patch_v2.py revert` (only if the file is unchanged since the patch).
- Public verification with `pairs_verify.py`, all 215 DE/EN page pairs in both directions:

| Finding | before | after |
|---|---|---|
| EN switch not pointing to the translation | 152 | 28 (category pages with their own section mapping, **no articles**) |
| hreflang en wrong | 127 | 4 |
| og:url on EN pages wrong | 216 | 4 |
| Article pairs (10) with language findings | 10 | **0** |

- Still open (content, not theme): articles without their own cover/OG image (13 findings) use the theme default image. The 28 category pages keep their special mapping (`dg_en_target`) for now; making them dynamic would change section navigation and needs a decision.
- `hero_above_title` stays opt-in (existing articles unchanged).

## 2. Periodic `sudo docker exec … psql` (P0)
See section 2a (filled in after the live capture).

## 3. Capability lifecycle (P1): registry inventory
Correction (2026-11-30): it is **not** two runtime builds. A long-lived MCP session keeps the registry state from its start until it reconnects; after reconnecting, the NYXA MCP of this session also lists all `digitalleria.article.*`. Operations rule: after runtime bundles, reconnect long-lived clients (Claude/ChatGPT connectors) or restart the bridge.
Small defect: `toolbox.list` showed the schema of `digitalleria.article.verify` as `"[Circular]"` (shared schema object). Fixed in the repo; it ships with the next runtime bundle.

| Capability class | Registration | Authorisation | Execution | Status |
|---|---|---|---|---|
| `nyxa.*` status/trace (read) | ✔ | I0, policy | ✔ | P |
| `nyxa.dev.run_test` | ✔ `governedAction` | gamma | ✔ (isolated test runner since R10) | P |
| `nyxa_apply_patch` (frame mandate) | ✔ | Human Gate → frame → mandate | ✔ | **P (R10 A3: ALLOW, replay, scope, revoke)** |
| `digitalleria.article.*` | ✔ (bridge) | Human Gate op `nyxa-digitalleria-publish-v1` | read ✔, stage ✔ (gamma ALLOW → staging) | P except a positive publish run |
| `unreal.scene.*` | ✔ `governedAction` | gamma + broker | Server C retired, broker decommissioned | fail-closed |
| `xcode.*`, `apple.*`, `n8n.workflow.execute/sync.apply` | ✔ (effect) | **no `governedAction`** | fail-closed (`effect_capability_requires_governed_dispatch`) | not executable |
| `n8n.central.status` and others (read) | ✔ | I0 | stub/degraded per R10 inventory | not operational |

## 4. Routing (P1)
Preferred: governed NYXA MCP (bound bridge) → `toolbox.execute` / `nyxa_propose_action`. Privileged host effects only via Human Gate → admin executor (path units) or the publishing executor (forced command). RDC only for file/terminal operations without an MCP equivalent; the quota is about 89 % used this month. SentinelX on Server A is parked (host limit).

## 5. Publishing acceptance
The chain is active; the positive publish run is held for the next regular, editorially approved article (no test publication).
