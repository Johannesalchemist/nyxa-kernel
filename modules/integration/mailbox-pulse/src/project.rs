//! Derives what a message's status really is from what the parties did afterwards.
//!
//! Rules (strongest first), each result names its basis so nobody mistakes an inference for a proof:
//!  1. a stored final state                                       -> closed          (basis chain)
//!  2. a status line written by an authorised party, unless the
//!     stored state changed after it                              -> as reported     (basis status_line)
//!  3. a stored COMPLETED                                         -> result_ready, notices: read
//!  4. a later reply by the recipient (`reply_to`)                -> notice: read, request: answered
//!  5. a later mention of the id by the recipient                 -> seen (a hint, not a receipt)
//!  6. the owner's statement, only for the ids it lists           -> closed_by_owner (never for BLOCKED)
//!  7. otherwise the stored state: open, in_work, blocked
//!
//! Status lines stand in the writer's block (see `block`) in a message body, note or result:
//!   `NYXA-STATUS m-<32 hex> DONE|READ|BLOCKED|OPEN|WITHDRAWN`
//! DONE/READ/BLOCKED/OPEN count only from the recipient, WITHDRAWN only from the sender. The latest line wins.
use crate::store::{is_id, terminal, Loaded, Msg};
use crate::time::parse_ms;
use std::collections::{HashMap, HashSet};

#[derive(Debug, Clone, PartialEq)]
pub struct Row {
    pub id: String,
    pub from: String,
    pub to: String,
    pub kind: String,
    pub task_id: String,
    pub sent_at: String,
    pub stored: String,
    pub status: &'static str,
    pub basis: &'static str,
    /// Message that carries the evidence, if any.
    pub evidence: Option<String>,
    pub head: String,
    /// Principal who has to act next.
    pub waiting: Option<String>,
}

/// The owner's statement that these messages to `to` were worked through: a fixed list, so nothing added later can fall under it.
#[derive(Debug, Clone)]
pub struct OwnerStatement {
    pub to: String,
    pub ids: HashSet<String>,
}

/// The directives of a text: the lines after `NYXA-BLOCK <writer>`, only at the very end of the text and only under the writer's own name.
/// A quoted example, or another agent's block, therefore has no effect.
pub fn block<'a>(text: &'a str, writer: &str) -> Vec<&'a str> {
    let lines: Vec<&str> = text.trim_end().lines().collect();
    let Some(at) = lines.iter().rposition(|l| l.strip_prefix("NYXA-BLOCK ").is_some_and(|w| w.trim_end() == writer)) else { return vec![] };
    let b = &lines[at + 1..];
    if b.iter().all(|l| ["NYXA-STATUS ", "NYXA-FACT ", "NYXA-RETRACT ", "NYXA-WORK ", "NYXA-WORK-DONE ", "NYXA-WORK-DROP "].iter().any(|p| l.starts_with(p))) { b.to_vec() } else { vec![] }
}

/// One piece of writing by a principal: a message body, or the note and result of an event.
pub struct Trace<'a> { pub by: &'a str, pub other: &'a str, pub at: i64, pub carrier: &'a str, pub texts: Vec<&'a str> }

/// Everything the principals wrote, in time order.
pub fn traces(ms: &[Msg]) -> Vec<Trace<'_>> {
    let mut v: Vec<Trace> = vec![];
    for m in ms {
        // a cancelled message is withdrawn: what it said no longer counts
        if let (Some(at), true) = (parse_ms(&m.sent_at), m.state != "CANCELLED") { v.push(Trace { by: &m.from, other: &m.to, at, carrier: &m.id, texts: vec![&m.body] }); }
        for e in &m.events {
            let other = if e.by == m.from { &m.to } else { &m.from };
            if let Some(at) = parse_ms(&e.at) { v.push(Trace { by: &e.by, other, at, carrier: &m.id, texts: vec![&e.note, &e.result] }); }
        }
    }
    v.sort_by_key(|t| (t.at, t.carrier));
    v
}

fn status_line(line: &str) -> Option<(&str, &'static str)> {
    let mut w = line.strip_prefix("NYXA-STATUS ")?.split_ascii_whitespace();
    let (id, st) = (w.next()?, w.next()?);
    if !is_id(id) || w.next().is_some() { return None; }
    Some((id, match st { "DONE" => "done", "READ" => "read", "BLOCKED" => "blocked", "OPEN" => "open", "WITHDRAWN" => "withdrawn", _ => return None }))
}

/// Ids mentioned in a text: `m-` followed by 8 to 32 hex digits, on word boundaries.
fn mentions(t: &str) -> Vec<&str> {
    let b = t.as_bytes();
    let hex = |c: u8| c.is_ascii_digit() || (b'a'..=b'f').contains(&c);
    let word = |c: u8| c.is_ascii_alphanumeric() || c == b'-' || c == b'_';
    let (mut v, mut i) = (vec![], 0);
    while i + 2 < b.len() {
        if &b[i..i + 2] == b"m-" && (i == 0 || !word(b[i - 1])) {
            let mut j = i + 2;
            while j < b.len() && hex(b[j]) { j += 1; }
            if (8..=32).contains(&(j - i - 2)) && (j == b.len() || !word(b[j])) { v.push(&t[i..j]); }
            i = j;
        } else { i += 1; }
    }
    v
}

pub fn project(l: &Loaded, owner: &[OwnerStatement]) -> Vec<Row> {
    let ms = &l.messages;
    let index: HashMap<&str, usize> = ms.iter().enumerate().map(|(i, m)| (m.id.as_str(), i)).collect();
    let mut sorted: Vec<&str> = ms.iter().map(|m| m.id.as_str()).collect();
    // broken ids take part in prefix resolution, so a short id never resolves to the wrong message
    sorted.extend(l.broken.iter().map(|(id, _)| id.as_str()));
    sorted.sort_unstable();
    let resolve = |p: &str| -> Option<usize> {
        let at = sorted.partition_point(|x| *x < p);
        let hit = *sorted.get(at)?;
        if !hit.starts_with(p) || sorted.get(at + 1).is_some_and(|n| n.starts_with(p)) { return None; }
        index.get(hit).copied()
    };

    #[derive(Default, Clone)]
    struct Found { line: Option<(&'static str, String)>, reply: Option<String>, mention: Option<String> }
    let mut found = vec![Found::default(); ms.len()];
    for t in &traces(ms) {
        for text in &t.texts {
            for (id, st) in block(text, t.by).into_iter().filter_map(status_line) {
                let Some(&i) = index.get(id) else { continue };
                let (m, need) = (&ms[i], if st == "withdrawn" { &ms[i].from } else { &ms[i].to });
                let settled = m.events.iter().filter_map(|e| parse_ms(&e.at)).max().unwrap_or(i64::MIN);
                if t.by == need && later(t.at, m) && t.at >= settled && !(st == "read" && m.kind == "request") { found[i].line = Some((st, t.carrier.into())); }
            }
            for p in mentions(text) {
                let Some(i) = resolve(p) else { continue };
                let m = &ms[i];
                // evidence only counts between the two parties, and never from the message's own text
                if t.by == m.to && t.other == m.from && t.carrier != m.id && later(t.at, m) && found[i].mention.is_none() { found[i].mention = Some(t.carrier.into()); }
            }
        }
    }
    for r in ms {
        let Some(&i) = r.reply_to.as_deref().and_then(|x| index.get(x)) else { continue };
        let m = &ms[i];
        if r.from == m.to && r.to == m.from && parse_ms(&r.sent_at).is_some_and(|at| later(at, m)) { found[i].reply = Some(r.id.clone()); }
    }

    ms.iter().zip(found).map(|(m, f)| {
        let notice = m.kind == "notice";
        let (mut status, mut basis, mut evidence) = if terminal(&m.state) { ("closed", "chain", None) }
            else if let Some((st, c)) = f.line { (st, "status_line", Some(c)) }
            else if m.state == "COMPLETED" { (if notice { "read" } else { "result_ready" }, "chain", None) }
            else if m.state == "BLOCKED" { ("blocked", "chain", None) }
            else if let Some(c) = f.reply { (if notice { "read" } else { "answered" }, "reply", Some(c)) }
            else if let (Some(c), "QUEUED") = (f.mention, m.state.as_str()) { ("seen", "mention", Some(c)) }
            else if m.state == "QUEUED" { ("open", "chain", None) }
            else { ("in_work", "chain", None) };
        if matches!(status, "open" | "seen" | "answered" | "in_work") && basis != "status_line"
            && owner.iter().any(|o| o.to == m.to && o.ids.contains(&m.id)) {
            (status, basis, evidence) = ("closed_by_owner", "owner_statement", None);
        }
        let waiting = match status {
            "seen" if notice => None, // noticed: nobody has to act, but it is not called read
            "open" | "seen" | "in_work" => Some(m.to.clone()),
            "answered" | "result_ready" | "blocked" => Some(m.from.clone()),
            "done" if !notice => Some(m.from.clone()),
            _ => None,
        };
        Row { id: m.id.clone(), from: m.from.clone(), to: m.to.clone(), kind: m.kind.clone(), task_id: m.task_id.clone(), sent_at: m.sent_at.clone(),
              stored: m.state.clone(), status, basis, evidence, head: m.head.clone(), waiting }
    }).collect()
}

fn later(at: i64, m: &Msg) -> bool {
    parse_ms(&m.sent_at).is_some_and(|s| at >= s)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::store::Event;
    const A: &str = "m-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    const B: &str = "m-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
    const C: &str = "m-cccccccccccccccccccccccccccccccc";

    fn msg(id: &str, from: &str, to: &str, kind: &str, min: u32, reply: Option<&str>, body: &str) -> Msg {
        Msg { id: id.into(), from: from.into(), to: to.into(), kind: kind.into(), task_id: "t".into(), sent_at: format!("2026-12-01T10:{min:02}:00.000Z"),
              reply_to: reply.map(Into::into), body: body.into(), events: vec![], state: "QUEUED".into(), head: "h".into(), sha: "s".into() }
    }
    fn run(m: Vec<Msg>, o: &[OwnerStatement]) -> Vec<Row> { project(&Loaded { messages: m, broken: vec![] }, o) }
    fn st(r: &[Row], id: &str) -> (&'static str, &'static str) { let x = r.iter().find(|x| x.id == id).unwrap(); (x.status, x.basis) }

    #[test]
    fn reply_reads_a_notice_but_only_answers_a_request() {
        let r = run(vec![msg(A, "ari", "claude", "notice", 0, None, "x"), msg(B, "ari", "claude", "request", 0, None, "x"),
                         msg(C, "claude", "ari", "notice", 5, Some(A), "ok")], &[]);
        assert_eq!(st(&r, A), ("read", "reply"));
        assert_eq!(st(&r, B), ("open", "chain"));
        let r = run(vec![msg(B, "ari", "claude", "request", 0, None, "x"), msg(C, "claude", "ari", "notice", 5, Some(B), "ok")], &[]);
        assert_eq!(st(&r, B), ("answered", "reply"));
        assert_eq!(r[0].waiting.as_deref(), Some("ari"));
    }
    #[test]
    fn status_line_counts_only_from_the_party_that_owes_it() {
        let line = format!("Fertig.\nNYXA-BLOCK claude\nNYXA-STATUS {A} DONE\n");
        let q = || msg(A, "ari", "claude", "request", 0, None, "x");
        assert_eq!(st(&run(vec![q(), msg(B, "claude", "ari", "notice", 5, None, &line)], &[]), A), ("done", "status_line"));
        assert_eq!(st(&run(vec![q(), msg(B, "ari", "claude", "notice", 5, None, &line.replace("claude", "ari"))], &[]), A), ("open", "chain")); // sender cannot report the work done
        assert_eq!(st(&run(vec![q(), msg(B, "codex", "ari", "notice", 5, None, &line.replace("claude", "codex"))], &[]), A), ("open", "chain")); // nor a third party
        let w = format!("NYXA-BLOCK ari\nNYXA-STATUS {A} WITHDRAWN");
        assert_eq!(st(&run(vec![q(), msg(B, "claude", "ari", "notice", 5, None, &w.replace("ari", "claude"))], &[]), A).0, "seen"); // recipient cannot withdraw
        assert_eq!(st(&run(vec![q(), msg(B, "ari", "claude", "notice", 5, None, &w)], &[]), A).0, "withdrawn");
    }
    #[test]
    fn latest_status_line_wins_and_quotes_do_not_count() {
        let l = |s: &str| format!("NYXA-BLOCK claude\nNYXA-STATUS {A} {s}");
        let bare = format!("NYXA-STATUS {A} DONE");
        let r = run(vec![msg(A, "ari", "claude", "request", 0, None, "x"), msg(B, "claude", "ari", "notice", 5, None, &l("DONE")), msg(C, "claude", "ari", "notice", 6, None, &l("OPEN"))], &[]);
        assert_eq!(st(&r, A).0, "open");
        for q in [bare.clone(), format!("> NYXA-BLOCK claude\n> {bare}"), format!("{} vielleicht", l("DONE")), l("done"), l("READ"),
                  format!("{}\nund weiterer Text", l("DONE")), format!("NYXA-BLOCK ari\n{bare}"), format!("NYXA-BLOCK claude\nText\n{bare}")] {
            assert_eq!(st(&run(vec![msg(A, "ari", "claude", "request", 0, None, "x"), msg(B, "claude", "ari", "notice", 5, None, &q)], &[]), A).0, "seen", "{q}");
        }
    }
    #[test]
    fn mention_needs_the_recipient_a_later_time_and_a_unique_prefix() {
        let q = || msg(A, "ari", "claude", "notice", 10, None, "x");
        let short = "ACK m-aaaaaaaa, danke";
        assert_eq!(st(&run(vec![q(), msg(B, "claude", "ari", "notice", 11, None, short)], &[]), A), ("seen", "mention"));
        assert_eq!(st(&run(vec![q(), msg(B, "claude", "ari", "notice", 9, None, short)], &[]), A).0, "open"); // earlier
        assert_eq!(st(&run(vec![q(), msg(B, "claude", "codex", "notice", 11, None, short)], &[]), A).0, "open"); // told someone else
        assert_eq!(st(&run(vec![q(), msg(B, "claude", "ari", "notice", 11, None, "m-aaaaaaa")], &[]), A).0, "open"); // too short
        let twin = "m-aaaaaaaabbbbbbbbbbbbbbbbbbbbbbbb";
        assert_eq!(st(&run(vec![q(), msg(twin, "ari", "claude", "notice", 10, None, "x"), msg(B, "claude", "ari", "notice", 11, None, short)], &[]), A).0, "open"); // ambiguous
        let l = Loaded { messages: vec![q(), msg(B, "claude", "ari", "notice", 11, None, short)], broken: vec![(twin.into(), "x".into())] };
        assert_eq!(st(&project(&l, &[]), A).0, "open"); // ambiguous with a broken message
    }
    #[test]
    fn owner_statement_is_scoped_and_never_hides_a_blocker_or_newer_mail() {
        let d = "m-dddddddddddddddddddddddddddddddd";
        let o = [OwnerStatement { to: "claude".into(), ids: [A, B, d].map(String::from).into() }]; // C came later and is not listed
        let mut blocked = msg(B, "ari", "claude", "request", 0, None, "x");
        blocked.state = "BLOCKED".into();
        let r = run(vec![msg(A, "ari", "claude", "request", 0, None, "x"), blocked, msg(C, "ari", "claude", "request", 40, None, "x"),
                         msg("m-dddddddddddddddddddddddddddddddd", "claude", "ari", "request", 0, None, "x")], &o);
        assert_eq!(st(&r, A), ("closed_by_owner", "owner_statement"));
        assert_eq!(st(&r, B).0, "blocked");
        assert_eq!(st(&r, C).0, "open");
        assert_eq!(r[3].status, "open");
        let reopen = run(vec![msg(A, "ari", "claude", "request", 0, None, "x"), msg(B, "claude", "ari", "notice", 5, None, &format!("NYXA-BLOCK claude\nNYXA-STATUS {A} OPEN"))], &o);
        assert_eq!(st(&reopen, A), ("open", "status_line")); // an explicit report beats the general statement
    }
    #[test]
    fn a_later_stored_state_beats_an_older_line() {
        let line = format!("NYXA-BLOCK claude\nNYXA-STATUS {A} DONE");
        let mut m = msg(A, "ari", "claude", "request", 0, None, "x");
        m.state = "BLOCKED".into();
        m.events = vec![Event { state: "BLOCKED".into(), by: "claude".into(), at: "2026-12-01T10:09:00Z".into(), note: "n".into(), result: String::new() }];
        assert_eq!(st(&run(vec![m.clone(), msg(B, "claude", "ari", "notice", 5, None, &line)], &[]), A), ("blocked", "chain"));
        assert_eq!(st(&run(vec![m, msg(B, "claude", "ari", "notice", 10, None, &line)], &[]), A), ("done", "status_line"));
    }
    #[test]
    fn codex_result_waits_for_the_sender() {
        let mut m = msg(A, "claude", "codex", "request", 0, None, "x");
        m.state = "COMPLETED".into();
        m.events = vec![Event { state: "COMPLETED".into(), by: "codex".into(), at: "2026-12-01T10:01:00Z".into(), note: String::new(), result: "r".into() }];
        let r = run(vec![m], &[]);
        assert_eq!((r[0].status, r[0].waiting.as_deref()), ("result_ready", Some("claude")));
    }
}
