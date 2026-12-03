# Admin receipt status: read-only candidate

**Owner:** Johannes Süss. **Prepared by:** Ari / Codex, 2026-12-03 Europe/Berlin.
**Sources:** Server B runtime `dist/server.js` lines 1468–1480, admin executor journal and the `nyxa-admin-receipt-v1` source in this repository. Runtime observation verified; deployment not performed. **Review:** pending independent review. **Previous state:** `nyxa_authority_status` returns `unknown_request` for an admin-bundle Request-ID.

`nyxa_authority_status` looks up only the actor-bound development authority lifecycle. An admin bundle is handled by the separate Human Gate admin executor. The observed `unknown_request` is therefore the correct result for the admin Request-ID; it does not imply the grant was absent or that execution failed.

`admin_status.py` is a bounded parser for a root-owned admin receipt, selected by **grant ID**. It returns only `grant_id`, `bundle_sha256`, `status` and `verification`; it never returns bundle paths, logs, output tails, claims, or credentials. Unknown, malformed, symlinked and ambiguous receipts fail closed. It has no execution method.

**Integration needed before live use:** Review the module and wire a distinct I0 `nyxa_admin_receipt_status` tool to a read-only adapter authorized to access `/var/lib/nyxa-admin/receipts`. The MCP runtime must not gain broad access to the admin tree. A constrained root-owned projection of the four fields to an allowlisted read-only directory is preferable; bind that directory read-only into the MCP unit. Authenticate the caller and limit scope to grants they are allowed to observe. Test the actual ChatGPT connector and Claude route using the same grant ID. Do not weaken the actor check in `nyxa_authority_status` or expose raw receipts through the tool.

**Next step:** independent security review, then an exact-hash Human Gate deployment with rollback and live verification. Current status: implementation candidate, **not installed**.
