#!/usr/bin/env python3
"""MAILBOX-PAGE-01 (order of Johannes, 2027-01-01): nyxa.agent.inbox shows at most 50 messages, sorted by id, with no way to get the rest; new mail hides behind old mail.
Adds two OPTIONAL query keys to the LIVE generation: order:"newest" (by sent_at) and after:<next_cursor>; a truncated answer names next_cursor.
PREPARED, NOT INSTALLED. One passkey decision. Scope: dist/toolbox/agentMailboxV1.js ONLY, and inside it only the function inbox() (read path).
Base is the live file (commit 8621327 with MAX_OPEN_PER_SENDER = 500, sha256 fbfa545e...), NOT the V2 release: V2 carries the constant 100 and would undo the approved limit of 500.
Unchanged: state machine, send/transition, identity derivation, limit 500, page size 50, trio (pinned), store. Rollback restores the old file byte-exact.
usage: build_mailbox_page_bundle.py <out.sh> [--test-root DIR] [--attempt N]   (N only adds a comment line: a renewed approval needs a NEW bundle sha)"""
import base64, hashlib, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]
sha = lambda b: hashlib.sha256(b).hexdigest(); b64 = lambda b: base64.b64encode(b).decode()
LIVE_COMMIT = "8621327"
LIMIT = (b"MAX_OPEN_PER_SENDER = 100;", b"MAX_OPEN_PER_SENDER = 500;")
PATCH = [  # (old, new), each old text exactly once; all inside inbox()
 ('''const allowed = ["role", "state", "task_id", "message_id", "limit"];''', '''const allowed = ["role", "state", "task_id", "message_id", "limit", "after", "order"];'''),
 ('''return { error: { code: "query_invalid", allowed_keys: allowed } };\n''', '''return { error: { code: "query_invalid", allowed_keys: allowed } };
  const newest = q.order === "newest";   // after = opaque next_cursor of the previous page in the SAME order; unknown values are refused, never ignored
  if ((q.order !== undefined && !newest) || (q.after !== undefined && !(typeof q.after === "string" && (newest ? /^[^|]{0,40}\\|m-[0-9a-f]{32}$/ : /^m-[0-9a-f]{32}$/).test(q.after)))) return { error: { code: "query_invalid", hint: "order: newest; after: next_cursor of the previous page in the same order" } };
  if (q.message_id !== undefined && (q.order !== undefined || q.after !== undefined)) return { error: { code: "query_invalid", hint: "message_id is a direct lookup: no order, no after" } };
  if (q.message_id !== undefined && !(typeof q.message_id === "string" && /^m-[0-9a-f]{32}$/.test(q.message_id))) return { error: { code: "not_found" } };   // before any file access\n'''),
 ('''.filter((n) => /^m-[0-9a-f]{32}$/.test(n)).sort();\n''', '''.filter((n) => /^m-[0-9a-f]{32}$/.test(n)).sort();
    const at = new Map(), cursor = (id) => newest ? `${at.get(id)}|${id}` : id;
    if (newest) {   // unreadable messages sort first: a broken message stays visible to its parties
      for (const id of ids) { let t = "~"; try { await realDir(fs, path.join(dir, id)); t = String(JSON.parse(await readRegular(fs, path.join(dir, id, "message.json"))).sent_at ?? "~").replaceAll("|", "").slice(0, 40); } catch { t = "~"; } at.set(id, t); }
      ids.sort((a, b) => cursor(a) < cursor(b) ? 1 : -1);
    }
    const past = (id) => q.after === undefined || (newest ? cursor(id) < q.after : id > q.after);   // compares positions, so an unknown cursor reveals nothing\n'''),
 ('''    for (const id of ids) {
      let m; try { m = await loadMessage''', '''    for (const id of ids) {
      if (!past(id)) continue;
      let m; try { m = await loadMessage'''),
 (''': null; if (!role) continue;\n''', ''': null; if (!role) { if (q.message_id) return { error: { code: "not_found" } }; continue; }   // a stranger's message and a missing one answer alike\n'''),
 ('''truncated: true, messages: out };''', '''truncated: true, next_cursor: cursor(id), messages: out };'''),
]
LIVE = {"toolbox/agentMailboxV1.js": "fbfa545ed63be2e6a39b1ce6812da6ab8b436e185501dbcf150145282ae275bc",
  "server.js": "5ad526179690133ea1f0d460d8471ea7180a808f9f9dc630a556a63e883ea93d", "toolbox/registry.js": "6e27fe86e1002cc8cebef7edfb34fd6c478f7d07e11025c7322cb3b707e3ff8e",
  "policy/toolPolicy.js": "27b43794cb6d4b6ffded97e2f515501f76e6afe929dd8058269db9bbe75cabaf"}
out, *rest = sys.argv[1:]
test_root = rest[rest.index("--test-root") + 1] if "--test-root" in rest else None
attempt = int(rest[rest.index("--attempt") + 1]) if "--attempt" in rest else 1
old = subprocess.run(["git", "-C", str(ROOT.parent), "show", f"{LIVE_COMMIT}:modules/integration/agent-mailbox/agentMailboxV1.mjs"], capture_output=True, check=True).stdout
if old.count(LIMIT[0]) != 1: raise SystemExit("BUNDLE_REFUSED: limit constant not found exactly once")
old = old.replace(*LIMIT)
if sha(old) != LIVE["toolbox/agentMailboxV1.js"]: raise SystemExit("BUNDLE_REFUSED: rebuilt file != live hash")
new = old.decode()
for a, b in PATCH:
    if new.count(a) != 1: raise SystemExit("BUNDLE_REFUSED: patch anchor not exactly once: " + a[:60])
    new = new.replace(a, b)
new = new.encode()
cut = lambda t: (t[:t.index(b"export async function inbox(")], t[t.index(b"/** Effect radius for gamma"):])
if cut(old) != cut(new): raise SystemExit("BUNDLE_REFUSED: change outside inbox()")
if test_root:
    for k in ("server.js", "toolbox/registry.js", "policy/toolPolicy.js"): LIVE[k] = sha((Path(test_root) / "opt/nyxa-governed-memory-mcp-runtime/dist" / k).read_bytes())
P = (lambda p: f"{test_root}{p}") if test_root else (lambda p: p)
RT, STORE, BK = P("/opt/nyxa-governed-memory-mcp-runtime"), P("/var/lib/nyxa-agent-mailbox"), P("/var/lib/nyxa-admin/backup-mailbox-page01")
trio = "\n".join(f'  [ "$(sha256sum $D/{k} | cut -d" " -f1)" = "{v}" ] || {{ echo "MBP_INPUT_DRIFT {k}"; exit 4; }}' for k, v in LIVE.items() if k != "toolbox/agentMailboxV1.js")
sys.path.insert(0, str(ROOT / "integration/service-lifecycle")); from bundle_lib import shell_block
restart = 'stop_all() { echo "STOP (test variant: skipped)"; }; gated_stop() { stop_all; }; restart_all() { echo "RESTART (test variant: skipped)"; }; lc_requiesce() { :; }; lc_recover() { echo "RECOVER (test variant: skipped)"; }; units() { :; }' if test_root else shell_block("mailbox-page01")
units_check = "true" if test_root else 'lc_verify_active || exit 1'
# Behavioural proof on a module file in a throw-away store (never the live store); runs before install (payload) and after (installed file).
smoke = r'''
import fs from "node:fs"; import os from "node:os"; import path from "node:path"; import { pathToFileURL } from "node:url";
const M = await import(pathToFileURL(process.argv[2]).href); const d = fs.mkdtempSync(path.join(os.tmpdir(), "mbp-")); fs.chmodSync(d, 0o750);
const MAP = { a: "ari", c: "claude", x: "codex" }; const now = (i) => new Date(Date.UTC(2026, 11, 1) + i * 60000).toISOString();
const ctx = (ch, i) => ({ channel: ch, principalMap: MAP, decision: { outcome: "ALLOW" }, now: now(i), proposal: { actor: MAP[ch] } });
const mk = (i, to) => ({ to, task_id: "t-" + i, correlation_id: "c-" + i, kind: "notice", body: "x" }); const ids = [];
for (let i = 0; i < 130; i++) ids.push((await M.sendMessage(d, mk(i, "ari"), ctx("c", i))).id);
const foreign = (await M.sendMessage(d, mk(500, "codex"), ctx("a", 999))).id;   // ari -> codex: claude must never see it
const walk = async (base) => { const seen = []; let after, pages = 0; for (;;) { const r = await M.inbox(d, { ...base, ...(after ? { after } : {}) }, ctx("c", 0)); if (r.error) return { error: r.error.code }; seen.push(...r.messages.map((m) => m.message.id)); pages++; if (!r.truncated || pages > 20) return { seen, pages }; after = r.next_cursor; } };
const same = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
const n = await walk({ order: "newest", limit: 50, role: "sender" }), o = await walk({ limit: 50, role: "sender" });
const plain = await M.inbox(d, { limit: 50 }, ctx("c", 0)); const bad = async (q) => (await M.inbox(d, q, ctx("c", 0))).error?.code === "query_invalid";
const checks = { newest_first: same(n.seen ?? [], [...ids].reverse()), id_order_complete: same(o.seen ?? [], [...ids].sort()), default_unchanged: same(plain.messages.map((m) => m.message.id), [...ids].sort().slice(0, 50)) && plain.truncated === true,
  foreign_hidden: !(n.seen ?? []).includes(foreign) && !(o.seen ?? []).includes(foreign), bad_refused: await bad({ order: "oldest" }) && await bad({ after: "x" }) && await bad({ after: ids[0], order: "newest" }) && await bad({ foo: 1 }) && await bad({ message_id: ids[0], order: "newest" }) && await bad({ message_id: ids[0], after: ids[0] }),
  stranger_equals_missing: same(await Promise.all([foreign, "m-" + "0".repeat(32), "../x", "m-1", "", null, 0, false].map(async (id) => JSON.stringify(await M.inbox(d, { message_id: id }, ctx("c", 0))))), Array(8).fill(JSON.stringify({ error: { code: "not_found" } }))),
  own_lookup: (await M.inbox(d, { message_id: ids[5] }, ctx("c", 0))).messages?.[0]?.message.id === ids[5],
  unauthenticated: (await M.inbox(d, { order: "newest" }, { channel: "zz", principalMap: MAP })).error?.code === "reader_unauthenticated" };
const hurt = path.join(d, ids[3], "message.json"); fs.rmSync(hurt); fs.writeFileSync(hurt, "{"); const b = await walk({ order: "newest", limit: 50, role: "sender" }).catch((e) => ({ error: String(e) }));
checks.broken_does_not_stop_reading = !b.error && same((b.seen ?? []).filter((i) => i !== ids[3]), ids.filter((i) => i !== ids[3]).reverse());
fs.rmSync(d, { recursive: true, force: true }); const ok = Object.values(checks).every(Boolean);
console.log(JSON.stringify({ ...checks, ok })); process.exit(ok ? 0 : 1);
'''
SMOKE = sha(smoke.encode() + b"\n")   # outside the f-string: Python before 3.12 allows no backslash in it
head = f"""#!/bin/bash
# approval attempt {attempt}
# MAILBOX-PAGE-01: inbox() gets order:newest and after:<cursor>; live generation {LIVE_COMMIT} + limit 500, read path only, dist/toolbox/agentMailboxV1.js. Reversible (--rollback restores the old file byte-exact).
set -u; RT={RT}; D=$RT/dist; T=$D/toolbox/agentMailboxV1.js; STORE={STORE}; W=$(mktemp -d) && [ -d "$W" ] || {{ echo "MBP_ABORT no work directory"; exit 7; }}; QUIET=0; BK={BK}
# Codex m-3897eb6e HIGH: a hash is 64 hex digits from a sha256sum that succeeded, or nothing and a failure; two missing hashes are never "equal"
hex() {{ [[ "$1" =~ ^[0-9a-f]{{64}}$ ]]; }}
sum() {{ local h; [ -f "$1" ] && h=$(sha256sum < "$1" 2>/dev/null) && h=${{h%% *}} && hex "$h" && echo "$h"; }}
pinned() {{ local a b; [ -f "$2" ] && a=$(sum "$1") && b=$(cat "$2" 2>/dev/null) && hex "$b" && [ "$a" = "$b" ]; }}
# Codex m-8fd258fd / m-7a8165ff HIGH: the exit trap starts consumers only on a module we know, and never after a restore or rollback that did not finish (QUIET=2).
# Limit: only root can write next to the module; a second root process replacing it between our check and our rename is not defended against
known() {{ [ ! -L $T ] && case "$(sum $T)" in $NEW|$OLD) true;; *) false;; esac; }}
cleanup() {{ local rc=$?; rm -rf "$W"; [ "$QUIET" = 0 ] && exit $rc; [ $rc = 0 ] && rc=8
  if [ "$QUIET" = 1 ] && known; then echo "MBP_RESUME (consumers were stopped by this bundle)"; restart_all || {{ echo MBP_RESUME_FAILED; rc=8; }}
  else echo "MBP_NOT_RESUMED consumers stay stopped: unknown module or unfinished restore. Run --rollback; without a backup an administrator has to restore the module"; fi; exit $rc; }}; trap cleanup EXIT
NEW={sha(new)}; OLD={LIVE['toolbox/agentMailboxV1.js']}
die() {{ echo "MBP_ABORT $*"; exit 7; }}
{restart}
quiesce() {{ gated_stop || die "could not stop the consumers"; QUIET=1; }}
resume() {{ if restart_all; then QUIET=0; return 0; fi; return 1; }}
# put FROM SHA: complete copy in our private directory, checked, then one rename onto the module. An abort leaves the old or the new file, never half of one.
# Owner and mode always come from the backup of the original; one file system is checked before every rename (mv would copy across two)
put() {{ local t o=$BK/agentMailboxV1.js; t=$(mktemp $BK/put.XXXXXXXX) && install -o "$(stat -c %U $o)" -g "$(stat -c %G $o)" -m "$(stat -c %a $o)" "$1" "$t" && [ "$(sum "$t")" = "$2" ] && sync "$t" && one_fs && mv -fT "$t" $T && sync "$(dirname $T)" && [ ! -L $T ] && [ "$(sum $T)" = "$2" ]; }}
restore_file() {{ put $BK/agentMailboxV1.js "$OLD"; }}
restore() {{ QUIET=2; lc_requiesce && restore_file && restart_all && QUIET=0; }}   # Codex m-7074afd8 HIGH: consumers started by a failed resume are stopped again BEFORE the file is replaced
rollback_die() {{ if restore; then die "$1 (restored)"; else echo MBP_ROLLBACK_FAILED; exit 8; fi; }}   # never claims "restored" when the restore itself failed (Codex m-c853b3bb)
# a message arriving while we read can make one pass fail; a list counts only if every step of it succeeded
live_manifest() {{ local i; for i in 1 2 3; do (set -o pipefail; cd "$STORE" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum) > "$1" 2>/dev/null && return 0; sleep 1; done; return 1; }}
base_ok() {{ [ -s $BK/store.before.manifest ] && pinned $BK/store.before.manifest $BK/store.before.manifest.sha256; }}
# unchanged: every line of the list from before is in the list of now; a step that fails is no proof
unchanged() {{ LC_ALL=C sort $BK/store.before.manifest > $W/a && LC_ALL=C sort $W/now.manifest > $W/b && LC_ALL=C comm -23 $W/a $W/b > $W/lost; }}
snap_ok() {{ pinned $BK/store.tar $BK/store.tar.sha256; }}
one_fs() {{ local a b; a=$(stat -c %d "$(dirname $T)") && b=$(stat -c %d "$(dirname $BK)") && [ -n "$a" ] && [ "$a" = "$b" ]; }}
cat > $W/smoke.mjs <<'EOSMOKE'
{smoke}
EOSMOKE
smoke() {{ [ "$(sum $W/smoke.mjs)" = {SMOKE} ] || {{ echo MBP_SMOKE_DAMAGED; return 1; }}; node $W/smoke.mjs "$1"; }}   # an empty or cut script would answer "ok" without testing anything
"""
body = f"""case "${{1:-}}" in
--recover-services) known || {{ echo "MBP_RECOVER_REFUSED unknown module: run --rollback first"; exit 9; }}; lc_recover; exit $?;;   # Codex m-aea8d704 HIGH
--abandon-tx) lc_abandon; exit $?;;
--apply)
  # Found live 2027-01-02: a rollback that put the original back but could not prove the restart leaves the backup (and an open lifecycle transaction) behind.
  # Only that state is taken up again: never accepted, original in place, backup of the original intact. Everything else is refused as before
  PREV=0; if [ -e "$BK" ]; then [ ! -e "$BK/accepted" ] && [ ! -L "$T" ] && [ "$(sum $T)" = "$OLD" ] && [ "$(sum $BK/agentMailboxV1.js)" = "$OLD" ] && PREV=1 || {{ echo MBP_ALREADY_APPLIED; exit 3; }}; fi
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$OLD" ] || {{ echo "MBP_INPUT_DRIFT toolbox/agentMailboxV1.js"; exit 4; }}
{trio}
  [ -e "$STORE/.v2-states-enabled" ] && {{ echo "MBP_ABORT v2 marker present: this bundle is for the live generation only"; exit 4; }}
  mkdir -p "$(dirname $BK)"; one_fs || die "module and backup are not on one file system"
  need=$(( $(du -sb "$STORE" | cut -f1) * 3 + 1048576 )); free=$(df -B1 --output=avail "$(dirname $BK)" | tail -1); [ "$free" -gt "$need" ] || die "not enough space for the snapshot ($free < $need)"
  printf %s '{b64(new)}' | base64 -d > $W/new.mjs; [ "$(sha256sum $W/new.mjs | cut -d' ' -f1)" = "$NEW" ] || exit 10
  node --check $W/new.mjs || exit 5
  cp $W/new.mjs $W/new-check.mjs; smoke $W/new-check.mjs || die "payload does not show the paging behaviour"
  quiesce
  if [ $PREV = 1 ]; then A=$BK.unfinished-$(date -u +%s); mv -nT $BK $A && [ ! -e $BK ] && [ -d $A ] && echo "MBP_PREVIOUS_ATTEMPT_KEPT $A" || die "earlier backup not archived"; fi
  mkdir -m 700 $BK || die backup-dir
  cp -a $T $BK/agentMailboxV1.js && printf '%s %s\\n' "$OLD" agentMailboxV1.js > $BK/expected-old-hash || die backup
  [ "$(sha256sum $BK/agentMailboxV1.js | cut -d' ' -f1)" = "$OLD" ] || {{ rm -rf $BK; die "backup hash"; }}
  tar --sort=name --numeric-owner -cf $BK/store.tar -C "$(dirname $STORE)" "$(basename $STORE)" || {{ rm -rf $BK; die tar; }}
  sum $BK/store.tar > $BK/store.tar.sha256 && snap_ok || {{ rm -rf $BK; die "snapshot hash"; }}
  live_manifest $BK/store.before.manifest && sum $BK/store.before.manifest > $BK/store.before.manifest.sha256 && base_ok && sync -f $BK || {{ rm -rf $BK; die "manifest"; }}
  echo "SNAPSHOT_OK files=$(wc -l < $BK/store.before.manifest) tar_sha256=$(cat $BK/store.tar.sha256)"
  [ "$(sum $T)" = "$OLD" ] || {{ rm -rf $BK; die "the module changed while the snapshot was taken"; }}
  put $W/new.mjs "$NEW" || {{ rollback_die "install"; }}
  resume || {{ echo MBP_ROLLING_BACK; if restore; then mv $BK $BK.auto-rolled-back-$(date -u +%s); exit 6; else echo MBP_ROLLBACK_FAILED; exit 8; fi; }}
  echo MBP_APPLIED;;
--verify)
  [ "$(sha256sum $T | cut -d' ' -f1)" = "$NEW" ] || {{ echo MBP_MODULE_HASH_BAD; exit 1; }}
{trio.replace('exit 4', 'exit 1').replace('MBP_INPUT_DRIFT', 'MBP_TRIO_CHANGED')}
  [ "$(grep -c 'MAX_OPEN_PER_SENDER = 500;' $T)" = 1 ] && ! grep -q 'MAX_OPEN_PER_SENDER = 100;' $T || {{ echo MBP_CONSTANT_BAD; exit 1; }}
  snap_ok || {{ echo MBP_SNAPSHOT_BROKEN; exit 1; }}
  base_ok || {{ echo MBP_BASELINE_MISSING_OR_CHANGED; exit 1; }}
  # messages preserved: every file of the pre-change manifest still exists with the same hash (the store is create-only; new files are allowed)
  live_manifest $W/now.manifest || {{ echo MBP_STORE_UNREADABLE; exit 1; }}; unchanged || {{ echo MBP_COMPARISON_FAILED; exit 1; }}; [ ! -s $W/lost ] || {{ echo "MBP_STORE_LOST_OR_CHANGED $(wc -l < $W/lost)"; exit 1; }}
  cp $T $W/installed-check.mjs; smoke $W/installed-check.mjs || {{ echo MBP_BEHAVIOUR_BAD; exit 1; }}
  {units_check}; {{ printf '%s\\n' "$NEW" > $BK/accepted.tmp && sync $BK/accepted.tmp && mv -fT $BK/accepted.tmp $BK/accepted && sync $BK; }} || {{ echo MBP_ACCEPT_MARK_FAILED; exit 1; }}; echo "MBP_VERIFIED paging=ok limit=500 store_files_before=$(wc -l < $BK/store.before.manifest) now=$(wc -l < $W/now.manifest)";;
--rollback)
  [ -d "$BK" ] || exit 1
  # Codex m-d130c207 / m-d4fd64e5: until the first successful --verify this is deployment recovery (executor-owned): a damaged live file must not block it.
  # After acceptance ($BK/accepted) a manual rollback never overwrites a later change. The backup must be intact in both cases.
  if [ -e "$BK/accepted" ] && [ "$(sha256sum $T | cut -d' ' -f1)" != "$NEW" ]; then echo "MBP_ROLLBACK_REFUSED the live file is not the one this bundle installed"; exit 9; fi
  [ "$(sha256sum $BK/agentMailboxV1.js | cut -d' ' -f1)" = "$OLD" ] || {{ echo "MBP_ROLLBACK_REFUSED backup hash"; exit 9; }}
  # Codex m-aea8d704 HIGH: the module is restored BEFORE anything is stopped (running processes keep what they have loaded, the rename is atomic).
  # A stop that fails half way starts the stopped consumers again by itself; they then find the original, never a damaged file
  restore_file || {{ echo "MBP_ROLLBACK_FAILED the original could not be put back, nothing was stopped"; exit 8; }}
  quiesce; QUIET=2
  if resume; then mv $BK $BK.rolled-back-$(date -u +%s) || {{ echo MBP_ROLLED_BACK_BUT_BACKUP_NOT_ARCHIVED; exit 9; }}; echo MBP_ROLLED_BACK; else echo MBP_ROLLBACK_FAILED; exit 8; fi;;
*) exit 2;;
esac
"""
Path(out).write_text(head + body); Path(out).chmod(0o755)
print(f"bundle={out} sha256={sha(Path(out).read_bytes())} new_module_sha256={sha(new)} bytes={Path(out).stat().st_size}")
