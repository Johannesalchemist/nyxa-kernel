//! Loads messages exactly as `agentMailboxV1.mjs` does: canonical JSON, SHA-256 chain, strict transitions.
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::fs::{self, OpenOptions};
use std::io::{self, Read};
use std::os::unix::fs::OpenOptionsExt;
use std::path::Path;

const MAX_FILE: u64 = 60 * 1024;
const MAX_EVENTS: usize = 200;

#[derive(Debug, Clone)]
pub struct Event {
    pub state: String,
    pub by: String,
    pub at: String,
    pub note: String,
    pub result: String,
}

#[derive(Debug, Clone)]
pub struct Msg {
    pub id: String,
    pub from: String,
    pub to: String,
    pub kind: String,
    pub task_id: String,
    pub sent_at: String,
    pub reply_to: Option<String>,
    pub body: String,
    pub events: Vec<Event>,
    pub state: String,
    pub head: String,
    /// Hash of the immutable message itself (the head moves on with every event).
    pub sha: String,
}

pub struct Loaded {
    pub messages: Vec<Msg>,
    /// Unreadable or tampered messages: (id, error code). Never dropped silently.
    pub broken: Vec<(String, String)>,
}

/// Same output as the JavaScript `canonical()`: sorted keys, no whitespace, `JSON.stringify` scalars.
pub fn canonical(v: &Value, out: &mut String) {
    match v {
        Value::Array(a) => {
            out.push('[');
            for (i, x) in a.iter().enumerate() {
                if i > 0 { out.push(','); }
                canonical(x, out);
            }
            out.push(']');
        }
        Value::Object(o) => {
            let mut keys: Vec<&String> = o.keys().collect();
            keys.sort_by(|a, b| a.encode_utf16().cmp(b.encode_utf16()));
            out.push('{');
            for (i, k) in keys.iter().enumerate() {
                if i > 0 { out.push(','); }
                out.push_str(&Value::String((*k).clone()).to_string());
                out.push(':');
                canonical(&o[*k], out);
            }
            out.push('}');
        }
        scalar => out.push_str(&scalar.to_string()),
    }
}

pub fn sha_hex(b: &[u8]) -> String {
    Sha256::digest(b).iter().map(|x| format!("{x:02x}")).collect()
}

pub fn is_id(s: &str) -> bool {
    s.len() == 34 && s.starts_with("m-") && s[2..].bytes().all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
}

fn allowed(from: &str, to: &str) -> bool {
    let next: &[&str] = match from {
        "QUEUED" => &["ACCEPTED", "DECLINED", "CANCELLED", "ACKNOWLEDGED", "SUPERSEDED"],
        "ACCEPTED" => &["RUNNING", "DECLINED", "CANCELLED", "SUPERSEDED"],
        "RUNNING" => &["BLOCKED", "COMPLETED", "CANCELLED"],
        "BLOCKED" => &["RUNNING", "CANCELLED"],
        "COMPLETED" => &["VERIFIED", "RUNNING", "CANCELLED"],
        _ => &[],
    };
    next.contains(&to)
}

pub fn terminal(state: &str) -> bool {
    matches!(state, "VERIFIED" | "DECLINED" | "CANCELLED" | "ACKNOWLEDGED" | "SUPERSEDED")
}

fn code(e: io::Error) -> String {
    match e.kind() {
        io::ErrorKind::NotFound => "missing".into(),
        io::ErrorKind::PermissionDenied => "permission_denied".into(),
        _ => "unreadable".into(),
    }
}

fn read_json(p: &Path) -> Result<Value, String> {
    let mut f = OpenOptions::new().read(true).custom_flags(libc::O_NOFOLLOW | libc::O_NONBLOCK).open(p).map_err(code)?;
    let md = f.metadata().map_err(code)?;
    if !md.is_file() { return Err("not_regular".into()); }
    if md.len() > MAX_FILE { return Err("too_large".into()); }
    let mut s = String::new();
    f.by_ref().take(MAX_FILE + 1).read_to_string(&mut s).map_err(code)?;
    serde_json::from_str(&s).map_err(|_| "invalid_json".into())
}

/// Removes `field`, hashes the rest canonically and compares.
fn check_hash(v: &Value, field: &str) -> Option<String> {
    let mut o = v.as_object()?.clone();
    let want = o.remove(field)?.as_str()?.to_string();
    let mut c = String::new();
    canonical(&Value::Object(o), &mut c);
    (sha_hex(c.as_bytes()) == want).then_some(want)
}

fn text(v: &Value, k: &str) -> String {
    v[k].as_str().unwrap_or("").to_string()
}

pub fn load_message(store: &Path, id: &str) -> Result<Msg, String> {
    if !is_id(id) { return Err("message_id_invalid".into()); }
    let dir = store.join(id);
    if !fs::symlink_metadata(&dir).map_err(code)?.is_dir() { return Err("store_unsafe".into()); }
    let m = read_json(&dir.join("message.json"))?;
    let mut head = check_hash(&m, "message_sha256").ok_or("message_integrity")?;
    let sha = head.clone();
    if m["id"].as_str() != Some(id) { return Err("message_id_mismatch".into()); }

    let mut names: Vec<String> = fs::read_dir(&dir).map_err(code)?
        .filter_map(|e| e.ok()?.file_name().into_string().ok())
        .filter(|n| n.len() == 11 && n.starts_with("e-") && n.ends_with(".json") && n[2..6].bytes().all(|c| c.is_ascii_digit()))
        .collect();
    names.sort();
    let kind = text(&m, "kind");
    let (mut state, mut events) = ("QUEUED".to_string(), Vec::new());
    for n in names.iter().take(MAX_EVENTS) {
        let e = read_json(&dir.join(n))?;
        let h = check_hash(&e, "event_sha256").ok_or("event_chain_broken")?;
        let st = text(&e, "state");
        if e["prev_sha256"].as_str() != Some(&head) || e["seq"].as_u64() != Some(events.len() as u64 + 1)
            || !allowed(&state, &st) || (st == "ACKNOWLEDGED" && kind != "notice") {
            return Err("event_chain_broken".into());
        }
        events.push(Event { state: st.clone(), by: text(&e, "by"), at: text(&e, "at"), note: text(&e, "note"), result: text(&e, "result") });
        head = h;
        state = st;
    }
    Ok(Msg {
        id: id.into(), from: text(&m, "from"), to: text(&m, "to"), kind, task_id: text(&m, "task_id"), sent_at: text(&m, "sent_at"),
        reply_to: m["reply_to"].as_str().map(str::to_string), body: text(&m, "body"), events, state, head, sha,
    })
}

/// Fails only if the store itself cannot be listed: an unreadable store is an error, never an empty mailbox.
pub fn load_all(store: &Path) -> Result<Loaded, String> {
    let mut ids = Vec::new();
    for e in fs::read_dir(store).map_err(code)? {
        if let Ok(n) = e.map_err(code)?.file_name().into_string() {
            if is_id(&n) { ids.push(n); }
        }
    }
    ids.sort();
    let mut l = Loaded { messages: vec![], broken: vec![] };
    for id in ids {
        match load_message(store, &id) {
            Ok(m) => l.messages.push(m),
            Err(e) => l.broken.push((id, e)),
        }
    }
    Ok(l)
}
