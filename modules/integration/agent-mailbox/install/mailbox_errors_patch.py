#!/usr/bin/env python3
"""Mailbox rejections (idempotency_conflict, stale_head, body_invalid, too_many_open_messages, ...) were thrown as plain errors in
executeAllowedProposal and surfaced as a generic internal_error. Observed 2026-12-02: re-using a correlation_id with a different body
(deterministic message id) failed as internal_error. Patch: mailbox fail codes become ConnectorError(code, ..., "DENIED"), so the
caller sees the exact reason; all other errors keep the old path. server.js only, anchor count-checked, input hash pinned.
usage: mailbox_errors_patch.py <server.js in> <out> <expected sha256>"""
import hashlib, sys
from pathlib import Path
OLD = ('                const r = proposal.action === "nyxa_agent_message_send" ? await mailbox.sendMessage("/var/lib/nyxa-agent-mailbox", proposal.payload, mctx) : '
       'await mailbox.transition("/var/lib/nyxa-agent-mailbox", proposal.payload, mctx);\n')
NEW = ('                let r;\n'
       '                try { r = proposal.action === "nyxa_agent_message_send" ? await mailbox.sendMessage("/var/lib/nyxa-agent-mailbox", proposal.payload, mctx) : '
       'await mailbox.transition("/var/lib/nyxa-agent-mailbox", proposal.payload, mctx); }\n'
       '                catch (e) { if (e && typeof e.code === "string" && /^[a-z][a-z_]{2,63}$/.test(e.code)) throw new ConnectorError(e.code, "Mailbox rejected the request: " + e.code + ".", "DENIED"); throw e; }\n')
if __name__ == "__main__":
    src, dst, pin = sys.argv[1:4]; b = Path(src).read_bytes()
    if hashlib.sha256(b).hexdigest() != pin: raise SystemExit("MAILBOX_ERRORS_PATCH_REFUSED: input hash")
    t = b.decode()
    if t.count(OLD) != 1: raise SystemExit("MAILBOX_ERRORS_PATCH_REFUSED: anchor")
    if "ConnectorError(" not in t.split(OLD)[0] and "import { ConnectorError" not in t: raise SystemExit("MAILBOX_ERRORS_PATCH_REFUSED: ConnectorError not in scope")
    t = t.replace(OLD, NEW); Path(dst).write_bytes(t.encode()); print("server.js", hashlib.sha256(t.encode()).hexdigest())
