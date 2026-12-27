//! Files written by the pulse. Metadata only: ids, parties, states, times. Never bodies, notes or results.
use crate::project::{Row, OPEN_STATUSES};
use crate::store::sha_hex;
use crate::time::format_ms;
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::fs::{self, File, OpenOptions};
use std::io::{self, Write};
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;

/// temp file + fsync + rename + directory fsync: a reader sees the old or the new file, never half of one.
pub fn write_atomic(path: &Path, data: &str) -> io::Result<()> {
    let dir = path.parent().unwrap_or(Path::new("."));
    let tmp = dir.join(format!(".{}.{}.tmp", path.file_name().and_then(|n| n.to_str()).unwrap_or("out"), std::process::id()));
    let _ = fs::remove_file(&tmp);
    let r = (|| {
        let mut f = OpenOptions::new().write(true).create_new(true).mode(0o644).custom_flags(libc::O_NOFOLLOW).open(&tmp)?;
        f.write_all(data.as_bytes())?;
        f.sync_all()?;
        fs::rename(&tmp, path)?;
        File::open(dir)?.sync_all()
    })();
    if r.is_err() { let _ = fs::remove_file(&tmp); }
    r
}

pub fn is_open(r: &Row) -> bool {
    OPEN_STATUSES.contains(&r.status) || (r.waiting.is_some() && matches!(r.status, "result_ready" | "done"))
}

fn count<'a>(it: impl Iterator<Item = &'a str>) -> Value {
    let mut m: BTreeMap<&str, u64> = BTreeMap::new();
    for s in it { *m.entry(s).or_default() += 1; }
    json!(m)
}

/// Status report. With `parties`, only messages whose sender AND recipient are listed appear at all (same isolation as the inbox).
/// The digest covers everything except the times, so an unchanged mailbox keeps an unchanged digest.
pub fn status_report(rows: &[Row], broken: &[(String, String)], parties: Option<&[String]>, owner_note: &Value) -> (String, Value) {
    let vis: Vec<&Row> = rows.iter().filter(|r| parties.is_none_or(|p| p.contains(&r.from) && p.contains(&r.to))).collect();
    let mut open: Vec<&&Row> = vis.iter().filter(|r| is_open(r)).collect();
    open.sort_by(|a, b| b.sent_at.cmp(&a.sent_at).then(a.id.cmp(&b.id)));
    let mut waiting: BTreeMap<&str, u64> = BTreeMap::new();
    for r in &open { if let Some(w) = &r.waiting { *waiting.entry(w).or_default() += 1; } }
    let v = json!({
        "schema": "nyxa-mailbox-status-v1",
        "note": "Abgeleitete Sicht, aendert die Mailbox nie. 'stored' ist der gespeicherte Zustand, 'status' der abgeleitete, 'basis' nennt den Grund. closed_by_owner = Aussage des Owners, kein technischer Nachweis.",
        "view": parties.map_or(json!("all"), |p| json!(p)),
        "owner_statements": owner_note,
        "total": vis.len(),
        "by_stored": count(vis.iter().map(|r| r.stored.as_str())),
        "by_status": count(vis.iter().map(|r| r.status)),
        "by_basis": count(vis.iter().map(|r| r.basis)),
        "waiting_for": waiting,
        "broken": if parties.is_none() { json!(broken) } else { json!(broken.len()) },
        "open": open.iter().map(|r| json!({ "id": r.id, "from": r.from, "to": r.to, "kind": r.kind, "task_id": r.task_id, "sent_at": r.sent_at, "stored": r.stored,
            "status": r.status, "basis": r.basis, "evidence": r.evidence, "waiting": r.waiting, "head_sha256": r.head })).collect::<Vec<_>>(),
    });
    (sha_hex(v.to_string().as_bytes()), v)
}

/// One open message per line, so the governed line reader can page through it.
pub fn render(v: Value, checked_ms: i64) -> String {
    render_list(v, "open", checked_ms)
}

/// Pretty header, then the entries of `list` one per line.
pub fn render_list(mut v: Value, list: &str, checked_ms: i64) -> String {
    let open = v.as_object_mut().and_then(|o| o.remove(list)).unwrap_or(json!([]));
    v["checked_at"] = json!(format_ms(checked_ms));
    v["stale_after_sec"] = json!(900);
    let mut s = serde_json::to_string_pretty(&v).unwrap_or_default();
    s.truncate(s.strip_suffix("\n}").map_or(s.len(), str::len)); // exactly the outer brace, which is written again below
    s.push_str(&format!(",\n  \"{list}\": ["));
    for (i, r) in open.as_array().into_iter().flatten().enumerate() {
        s.push_str(if i > 0 { ",\n    " } else { "\n    " });
        s.push_str(&r.to_string());
    }
    s.push_str("\n  ]\n}\n");
    s
}
