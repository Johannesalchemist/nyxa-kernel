#!/usr/bin/python3 -I
"""NYXA status guard (R11 P0): ssh forced command for the Digitalleria dashboard key on the NYXA host.
Replaces an unrestricted login (full shell -> passwordless docker -> root equivalence) by EXACTLY the read-only commands the
two existing status timers send. Anything else is denied and logged. Commands are compared byte-exactly; the snapshot psql
call is only accepted with the exact approved SQL on stdin (sha256). No change is needed on the calling side."""
import hashlib, os, shlex, subprocess, sys, syslog
RAILS = [
    "hostname; sudo docker ps --format '{{.Names}}|{{.Status}}' | grep -E '^(n8n|supabase-db|searxng)\\|' || true",
    "sudo docker exec supabase-db psql -U postgres -d postgres -Atc \"select 'tasks|'||count(*) from arbeitsbahnhof.tasks union all select 'runs|'||count(*) from arbeitsbahnhof.runs union all select 'approvals|'||count(*) from arbeitsbahnhof.approvals union all select 'incidents|'||count(*) from arbeitsbahnhof.incidents union all select 'models|'||count(*) from arbeitsbahnhof.models union all select 'generators|'||count(*) from arbeitsbahnhof.generators;\"",
    "sudo docker exec supabase-db psql -U postgres -d postgres -Atc \"select status::text||'|'||count(*) from arbeitsbahnhof.tasks group by status order by status;\"",
    "sudo docker exec n8n-postgres psql -U n8n -d n8n -Atc \"select id||'|'||name||'|'||active from workflow_entity where id in ('W3v7XqRUcs0SB7ZD','dWwJlnewA5c9mUCq','DGLResearchV1A01','mpVucQoAITg2l2Qt','boaBBbwh28kUygxu','7rQYxUIwBkaqPqjX') order by name;\"",
]
ALLOWED = {"bash -lc " + shlex.quote(s): s for s in RAILS}
# exact plain commands (no shell): disk usage probe of the snapshot timer (R11 live finding after activation)
PLAIN = {"df -P -B1 /": ["/bin/df", "-P", "-B1", "/"]}
SNAPSHOT_CMD = "sudo -n docker exec -i supabase-db psql -X -q -v ON_ERROR_STOP=1 -U postgres -d postgres -At"
SNAPSHOT_SQL_SHA256 = {"3cf0a0407c357c9c8834262d5ab9a01b73f90dbc043c77af73a7dcb80467c826"}
ENV = {"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8", "HOME": os.environ.get("HOME", "/")}

def log(msg): syslog.openlog("nyxa-status-guard"); syslog.syslog(syslog.LOG_NOTICE, msg)

def decide(cmd, stdin_bytes=b""):
    """Returns ('rails', script) | ('snapshot', None) | ('deny', reason). Pure function for tests."""
    if cmd in ALLOWED: return "rails", ALLOWED[cmd]
    if cmd in PLAIN: return "plain", PLAIN[cmd]
    if cmd == SNAPSHOT_CMD:
        return ("snapshot", None) if hashlib.sha256(stdin_bytes).hexdigest() in SNAPSHOT_SQL_SHA256 else ("deny", "snapshot_sql_not_approved")
    return "deny", "command_not_allowlisted"

def main():
    cmd = os.environ.get("SSH_ORIGINAL_COMMAND", ""); data = b""
    if cmd == SNAPSHOT_CMD: data = sys.stdin.buffer.read(65537)
    kind, x = decide(cmd, data if len(data) <= 65536 else b"")
    tag = hashlib.sha256(cmd.encode()).hexdigest()[:16]
    if kind == "deny":
        log(f"DENY reason={x} cmd_sha256_16={tag} client={os.environ.get('SSH_CLIENT', '?').split(' ')[0]}")
        sys.stderr.write(f"nyxa-status-guard: denied ({x})\n"); sys.exit(126)
    log(f"ALLOW kind={kind} cmd_sha256_16={tag}")
    if kind == "rails": os.execve("/bin/bash", ["bash", "-lc", x], ENV)
    if kind == "plain": os.execve(x[0], x, ENV)
    r = subprocess.run(["sudo", "-n", "docker", "exec", "-i", "supabase-db", "psql", "-X", "-q", "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "postgres", "-At"],
                       input=data, env=ENV); sys.exit(r.returncode)

if __name__ == "__main__": main()
