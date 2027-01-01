# Receipt — nyxa.admin.receipt.status (I0)

- Bundle: `87abe1fe2a31fe7b3eae0af6360fb4a19dedc638db57a6f58ed4684b456bdb73` (v3 = v2 39131d0e + revision comment; v2 request 28ee574e expired unapplied; v1 request 726efbf2 never approved)
- Request `9ddfea9e-8071-41b7-aba7-bb7be1103a5a`, grant `1b801e5d-6f09-4db1-9b5f-b0dec509aad4`, executed 2026-12-03 13:37:08Z
- `--apply`: rc 0, `AS_APPLIED`
- `--verify`: rc 0 — real dispatch block, live channel map, as nyxamcp:
  - data-tunnel-v2 (ari) -> ok APPLIED/PASSED
  - data-claude-epoch-20261106 (claude) -> ok APPLIED/PASSED
  - data-codex-worker -> caller_not_permitted
  - data-unknown-channel -> caller_unauthenticated
  - `DISPATCH_CHECK_OK`, `AS_VERIFIED`
- Claude via MCP (I0, ALLOWED): grant a96d197b -> 3fb6ef71…, APPLIED, PASSED; grant 1b801e5d -> 87abe1fe…, APPLIED, PASSED. Four fields only.
- Ari cross-check requested: mailbox m-a9389d4de552d59806788d2acf293e79 (pending).
- nyxa_authority_status unchanged. Rollback: bundle `--rollback`.
