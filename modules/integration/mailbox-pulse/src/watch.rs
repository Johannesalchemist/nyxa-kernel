//! Event-driven loop: inotify wakes it, a periodic rescan makes sure a lost event is only a delay.
use crate::know::{collect, knowledge_report, render_knowledge};
use crate::out::{render, status_report, write_atomic};
use crate::project::{project, OwnerStatement, Row};
use crate::store::load_all;
use crate::time::{format_ms, now_ms};
use crate::work::{self, render_work, work_report};
use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet, HashSet};
use std::ffi::CString;
use std::fs;
use std::io;
use std::os::unix::ffi::OsStrExt;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

pub struct Config {
    pub store: PathBuf,
    pub out: PathBuf,
    /// Shared copy for a set of parties: (directory, parties). Gets mailbox-status.json, knowledge.json and work.json.
    pub share: Option<(PathBuf, Vec<String>)>,
    pub owner_file: Option<PathBuf>,
    /// Executable called as `<hook> <principal>`; ids and count come in the environment, never message text.
    pub hook: Option<PathBuf>,
    pub hook_per_hour: usize,
    pub rescan: Duration,
}

const HEARTBEAT_MS: i64 = 300_000;
const HOOK_TIMEOUT: Duration = Duration::from_secs(30);

/// Something a principal has to act on. A mere progress step (open -> seen) is the same item and does not signal again.
pub fn signal_key(r: &Row) -> Option<String> {
    let class = match r.status { "open" | "seen" | "in_work" => "todo", s => s };
    r.waiting.as_ref().map(|w| format!("{w}|{}|{class}", r.id))
}

#[derive(Default, Debug, Clone, PartialEq)]
pub struct State {
    pub known: BTreeSet<String>,
    /// Signalled but not yet accepted by the hook: principal -> message ids.
    pub pending: BTreeMap<String, BTreeSet<String>>,
    pub last_signal: BTreeMap<String, String>,
    /// Hook attempts of the last hour: principal -> times.
    pub calls: BTreeMap<String, Vec<i64>>,
}

impl State {
    /// Missing file: first run. A damaged file is an error, because treating it as a first run would swallow signals.
    pub fn load(p: &Path) -> Result<Option<State>, String> {
        let s = match fs::read_to_string(p) {
            Ok(s) => s,
            Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(None),
            Err(e) => return Err(format!("state_unreadable: {e}")),
        };
        let v: Value = serde_json::from_str(&s).map_err(|_| "state_damaged")?;
        let strs = |v: &Value| -> BTreeSet<String> { v.as_array().into_iter().flatten().filter_map(|x| x.as_str().map(Into::into)).collect() };
        if v["schema"] != "nyxa-mailbox-pulse-state-v1" || !v["known"].is_array() { return Err("state_damaged".into()); }
        let obj = |k: &str| v[k].as_object().cloned().unwrap_or_default();
        Ok(Some(State {
            known: strs(&v["known"]),
            pending: obj("pending").iter().map(|(k, x)| (k.clone(), strs(x))).collect(),
            last_signal: obj("last_signal").iter().filter_map(|(k, x)| Some((k.clone(), x.as_str()?.into()))).collect(),
            calls: obj("calls").iter().map(|(k, x)| (k.clone(), x.as_array().into_iter().flatten().filter_map(Value::as_i64).collect())).collect(),
        }))
    }
    pub fn json(&self) -> String {
        json!({ "schema": "nyxa-mailbox-pulse-state-v1", "known": self.known, "pending": self.pending, "last_signal": self.last_signal, "calls": self.calls }).to_string() + "\n"
    }
    /// Takes over the current items and returns how many new ones each principal got. `quiet` records without signalling (first run).
    pub fn update(&mut self, rows: &[Row], now: i64, quiet: bool) -> BTreeMap<String, usize> {
        let current: BTreeSet<String> = rows.iter().filter_map(signal_key).collect();
        let mut fresh: BTreeMap<String, usize> = BTreeMap::new();
        if !quiet {
            for k in current.difference(&self.known) {
                let mut p = k.split('|');
                if let (Some(who), Some(id)) = (p.next(), p.next()) {
                    self.pending.entry(who.into()).or_default().insert(id.into());
                    self.last_signal.insert(who.into(), format_ms(now));
                    *fresh.entry(who.into()).or_default() += 1;
                }
            }
        }
        // whatever is no longer waiting for that principal needs no wake-up any more
        let waiting: HashSet<(&str, &str)> = rows.iter().filter_map(|r| Some((r.waiting.as_deref()?, r.id.as_str()))).collect();
        for (who, ids) in &mut self.pending { ids.retain(|id| waiting.contains(&(who.as_str(), id.as_str()))); }
        self.pending.retain(|_, ids| !ids.is_empty());
        self.known = current;
        fresh
    }
}

fn hook_ok(hook: &Path, who: &str, ids: &BTreeSet<String>) -> bool {
    let child = Command::new(hook).arg(who).env_clear()
        .env("PATH", "/usr/local/bin:/usr/bin:/bin").env("HOME", std::env::var_os("HOME").unwrap_or_default())
        .env("NYXA_WAKE_COUNT", ids.len().to_string()).env("NYXA_WAKE_IDS", ids.iter().take(20).cloned().collect::<Vec<_>>().join(" "))
        .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::inherit()).spawn();
    let Ok(mut c) = child else { return false };
    let end = Instant::now() + HOOK_TIMEOUT;
    loop {
        match c.try_wait() {
            Ok(Some(s)) => return s.success(),
            Ok(None) if Instant::now() < end => std::thread::sleep(Duration::from_millis(50)),
            _ => { let _ = c.kill(); let _ = c.wait(); return false; }
        }
    }
}

pub fn read_owner(p: Option<&Path>) -> Result<(Vec<OwnerStatement>, Value), String> {
    let Some(p) = p else { return Ok((vec![], json!([]))) };
    let v: Value = serde_json::from_str(&fs::read_to_string(p).map_err(|e| format!("owner_file: {e}"))?).map_err(|_| "owner_file: invalid_json")?;
    let a = v.as_array().ok_or("owner_file: not a list")?;
    let s = a.iter().map(|x| Some(OwnerStatement { to: x["to"].as_str()?.into(), ids: x["ids"].as_array()?.iter().map(|i| i.as_str().map(Into::into)).collect::<Option<_>>()? }))
        .collect::<Option<Vec<_>>>().ok_or("owner_file: every entry needs 'to' and 'ids'")?;
    // the report names the statement and its size; the ids are visible on the rows themselves
    let note = a.iter().map(|x| { let mut y = x.clone(); y["ids"] = json!(x["ids"].as_array().map_or(0, Vec::len)); y }).collect::<Vec<_>>();
    Ok((s, json!(note)))
}

pub struct Cycle { digest: String, written_ms: i64 }
impl Default for Cycle { fn default() -> Self { Cycle { digest: String::new(), written_ms: i64::MIN / 2 } } }

impl Cycle {
    /// One full pass: read, derive, record, report, signal.
    pub fn run(&mut self, c: &Config) -> Result<BTreeMap<String, usize>, String> {
        let now = now_ms();
        let (owner, owner_note) = read_owner(c.owner_file.as_deref())?;
        let loaded = load_all(&c.store)?;
        let rows = project(&loaded, &owner);
        let io = |w: &str| { let w = w.to_string(); move |e: io::Error| format!("{w}: {e}") };

        let state_file = c.out.join("state.json");
        let before = State::load(&state_file)?;
        let mut st = before.clone().unwrap_or_default();
        let fresh = st.update(&rows, now, before.is_none());
        // state first: after a crash the pending wake-ups are still there and the files below are simply rewritten
        if before.as_ref() != Some(&st) { write_atomic(&state_file, &st.json()).map_err(io("state"))?; }

        let (d1, full) = status_report(&rows, &loaded.broken, None, &owner_note);
        let (d2, know) = knowledge_report(&collect(&loaded.messages), loaded.broken.len(), now);
        let (d3, wrk) = work_report(&work::collect(&loaded.messages), now); // changes with time too: a claim runs out
        let digest = d1 + &d2 + &d3;
        if digest != self.digest || now - self.written_ms >= HEARTBEAT_MS || !fresh.is_empty() {
            write_atomic(&c.out.join("status.json"), &render(full, now)).map_err(io("status"))?;
            let know = render_knowledge(know, now);
            write_atomic(&c.out.join("knowledge.json"), &know).map_err(io("knowledge"))?;
            let wrk = render_work(wrk, now);
            write_atomic(&c.out.join("work.json"), &wrk).map_err(io("work"))?;
            if let Some((dir, parties)) = &c.share {
                write_atomic(&dir.join("knowledge.json"), &know).map_err(io("share"))?;
                write_atomic(&dir.join("work.json"), &wrk).map_err(io("share"))?;
                write_atomic(&dir.join("mailbox-status.json"), &render(status_report(&rows, &loaded.broken, Some(parties), &owner_note).1, now)).map_err(io("share"))?;
            }
            let who: BTreeSet<&String> = rows.iter().flat_map(|r| [&r.from, &r.to]).collect();
            for w in who.into_iter().filter(|w| !w.is_empty() && w.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'_')) {
                let ids: Vec<Value> = rows.iter().filter(|r| r.waiting.as_ref() == Some(w)).map(|r| json!({ "id": r.id, "status": r.status, "sent_at": r.sent_at })).collect();
                let v = json!({ "schema": "nyxa-mailbox-wake-v1", "principal": w, "last_signal": st.last_signal.get(w), "checked_at": format_ms(now), "count": ids.len(), "items": ids,
                                "rule": "Wecksignal, kein Mandat: Inbox lesen und nach den bestehenden Regeln handeln." });
                write_atomic(&c.out.join("wake").join(format!("{w}.json")), &format!("{v}\n")).map_err(io("wake"))?;
            }
            (self.digest, self.written_ms) = (digest, now);
        }
        for (w, n) in &fresh { eprintln!("signal {w} new={n}"); }

        if let (Some(hook), false) = (&c.hook, c.out.join("KILL").exists()) {
            for who in st.pending.keys().cloned().collect::<Vec<_>>() {
                let calls = st.calls.entry(who.clone()).or_default();
                calls.retain(|t| now - t < 3_600_000);
                if calls.len() >= c.hook_per_hour { continue; } // stays pending, goes out when the hour has moved on
                calls.push(now);
                write_atomic(&state_file, &st.json()).map_err(io("state"))?; // count the attempt before making it
                let ok = hook_ok(hook, &who, &st.pending[&who]);
                eprintln!("hook {who} {}", if ok { "ok" } else { "failed (stays pending)" });
                if ok { st.pending.remove(&who); write_atomic(&state_file, &st.json()).map_err(io("state"))?; }
            }
        }
        Ok(fresh)
    }
}

struct Inotify { fd: i32, seen: HashSet<PathBuf> }
impl Inotify {
    fn new() -> io::Result<Self> {
        let fd = unsafe { libc::inotify_init1(libc::IN_CLOEXEC | libc::IN_NONBLOCK) };
        if fd < 0 { Err(io::Error::last_os_error()) } else { Ok(Inotify { fd, seen: HashSet::new() }) }
    }
    /// Watches the store and every message directory. Called before each pass, so nothing falls between watch and read.
    fn cover(&mut self, store: &Path) -> io::Result<()> {
        self.add(store)?;
        for e in fs::read_dir(store)? {
            let e = e?;
            if e.file_name().to_str().is_some_and(crate::store::is_id) && !self.seen.contains(&e.path()) { self.add(&e.path())?; }
        }
        Ok(())
    }
    fn add(&mut self, p: &Path) -> io::Result<()> {
        if self.seen.contains(p) { return Ok(()); }
        let c = CString::new(p.as_os_str().as_bytes()).map_err(|_| io::ErrorKind::InvalidInput)?;
        // events are published with link(), new messages with mkdir(): both arrive as IN_CREATE
        let mask = libc::IN_CREATE | libc::IN_MOVED_TO | libc::IN_ONLYDIR | libc::IN_DONT_FOLLOW;
        if unsafe { libc::inotify_add_watch(self.fd, c.as_ptr(), mask) } < 0 { return Err(io::Error::last_os_error()); }
        self.seen.insert(p.into());
        Ok(())
    }
    /// True if something happened before the timeout. Drains the queue; the content does not matter because every pass rescans.
    fn wait(&self, t: Duration) -> bool {
        let mut p = libc::pollfd { fd: self.fd, events: libc::POLLIN, revents: 0 };
        let hit = unsafe { libc::poll(&mut p, 1, t.as_millis().min(i32::MAX as u128) as i32) } > 0;
        let mut buf = [0u8; 16384];
        while unsafe { libc::read(self.fd, buf.as_mut_ptr().cast(), buf.len()) } > 0 {}
        hit
    }
}
impl Drop for Inotify { fn drop(&mut self) { unsafe { libc::close(self.fd); } } }

pub fn watch(c: &Config) -> Result<(), String> {
    let mut ino = Inotify::new().map_err(|e| format!("inotify: {e}"))?;
    let (mut cycle, mut last_err) = (Cycle::default(), String::new());
    loop {
        let r = ino.cover(&c.store).map_err(|e| format!("watch: {e}")).and_then(|_| cycle.run(c));
        match r {
            Ok(_) => last_err.clear(),
            Err(e) if e != last_err => { eprintln!("error {e}"); last_err = e; } // the status file then goes stale visibly
            Err(_) => {}
        }
        if ino.wait(c.rescan) {
            // a send writes several files within milliseconds: let it settle, but never for long
            let end = Instant::now() + Duration::from_secs(2);
            while Instant::now() < end && ino.wait(Duration::from_millis(150)) {}
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn row(id: &str, status: &'static str, waiting: Option<&str>) -> Row {
        Row { id: id.into(), from: "ari".into(), to: "claude".into(), kind: "request".into(), task_id: "t".into(), sent_at: "x".into(), stored: "QUEUED".into(),
              status, basis: "chain", evidence: None, head: "h".into(), waiting: waiting.map(Into::into) }
    }
    #[test]
    fn first_run_is_quiet_then_each_new_item_signals_once() {
        let mut s = State::default();
        assert!(s.update(&[row("m-1", "open", Some("claude"))], 0, true).is_empty());
        assert!(s.update(&[row("m-1", "open", Some("claude"))], 0, false).is_empty());
        let r = [row("m-1", "seen", Some("claude")), row("m-2", "open", Some("claude"))];
        assert_eq!(s.update(&r, 0, false), BTreeMap::from([("claude".into(), 1)])); // open -> seen is no news
        assert!(s.update(&r, 0, false).is_empty());
        assert_eq!(s.pending["claude"], BTreeSet::from(["m-2".to_string()]));
        assert_eq!(s.update(&[row("m-2", "answered", Some("ari"))], 0, false), BTreeMap::from([("ari".into(), 1)]));
        assert!(!s.pending.contains_key("claude")); // handled meanwhile: no late wake-up
    }
    #[test]
    fn state_roundtrip_and_damage() {
        let d = std::env::temp_dir().join(format!("pulse-st-{}", std::process::id()));
        fs::create_dir_all(&d).unwrap();
        let p = d.join("s.json");
        assert_eq!(State::load(&p), Ok(None));
        let mut s = State::default();
        s.update(&[row("m-1", "open", Some("claude"))], 5, false);
        s.calls.insert("claude".into(), vec![1, 2]);
        write_atomic(&p, &s.json()).unwrap();
        assert_eq!(State::load(&p), Ok(Some(s)));
        fs::write(&p, "{").unwrap();
        assert!(State::load(&p).is_err());
        fs::remove_dir_all(d).unwrap();
    }
}
