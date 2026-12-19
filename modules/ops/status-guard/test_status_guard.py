import hashlib, shlex, unittest, importlib.util
from pathlib import Path
spec = importlib.util.spec_from_file_location("g", Path(__file__).parent / "nyxa_status_guard.py"); G = importlib.util.module_from_spec(spec); spec.loader.exec_module(G)
class Guard(unittest.TestCase):
    def test_exact_rails_commands_allowed(self):
        for s in G.RAILS: self.assertEqual(G.decide("bash -lc " + shlex.quote(s)), ("rails", s))
    def test_df_probe_allowed_exactly(self):
        self.assertEqual(G.decide("df -P -B1 /"), ("plain", ["/bin/df", "-P", "-B1", "/"]))
        for c in ["df -P -B1 / ; id", "df -P -B1 /etc", "df  -P -B1 /"]: self.assertEqual(G.decide(c)[0], "deny", c)
    def test_anything_else_denied(self):
        for c in ["", "id", "bash", "bash -lc id", "bash -lc " + shlex.quote(G.RAILS[0] + "; id"), "sudo docker exec supabase-db psql -U postgres -c 'drop table x'",
                  "bash -lc " + shlex.quote(G.RAILS[1]).replace("tasks", "secrets"), G.RAILS[0]]:
            self.assertEqual(G.decide(c)[0], "deny", c)
    def test_snapshot_only_with_approved_sql(self):
        self.assertEqual(G.decide(G.SNAPSHOT_CMD, b"select 1;"), ("deny", "snapshot_sql_not_approved"))
        G.SNAPSHOT_SQL_SHA256.add(hashlib.sha256(b"approved").hexdigest()); self.assertEqual(G.decide(G.SNAPSHOT_CMD, b"approved"), ("snapshot", None))
if __name__ == "__main__": unittest.main()
