//! Shared work log: who is working on what, announced BEFORE the work starts, so that no two agents build the same thing.
//!
//! Lines in the writer's block (see `project::block`):
//!   `NYXA-WORK <key> | <what is being done> | until <UTC time>`   announces or renews the author's own claim, at most 24 h ahead
//!   `NYXA-WORK-DONE <key> | <result> | <source>`                  ends the author's own claim with its result
//!   `NYXA-WORK-DROP <key> | <reason>`                             ends it without a result
//! The first running claim on a key leads; a later one by another agent is shown as `overlap`, never hidden and never merged.
//! A claim nobody renews runs out by itself, so a crashed session blocks nothing.
//! A claim is an announcement. It grants no right, no lock and no mandate.
use crate::know::{key_ok, secret};
use crate::project::{block, traces};
use crate::store::{sha_hex, Msg};
use crate::time::{format_ms, parse_ms};
use serde_json::{json, Value};
use std::collections::BTreeMap;

const MAX_TEXT: usize = 600;
const MAX_AHEAD_MS: i64 = 24 * 3_600_000;
/// Finished or expired work stays visible this long.
const KEEP_MS: i64 = 7 * 24 * 3_600_000;

#[derive(Debug, Clone, PartialEq)]
pub enum End { Done(String, String), Dropped(String) }

#[derive(Debug, Clone, PartialEq)]
pub struct Claim { pub key: String, pub author: String, pub what: String, pub since: i64, pub renewed: i64, pub until: i64, pub message: String, pub ended: Option<(i64, End, String)> }

#[derive(Default, Debug)]
pub struct Work { pub claims: Vec<Claim>, pub refused: Vec<(String, &'static str)> }

pub fn collect(ms: &[Msg]) -> Work {
    let mut w = Work::default();
    // (key, author) -> index of the claim that is not ended
    let mut live: BTreeMap<(String, String), usize> = BTreeMap::new();
    for t in traces(ms) {
        for line in t.texts.iter().flat_map(|x| block(x, t.by)) {
            let Some((verb, rest)) = ["NYXA-WORK ", "NYXA-WORK-DONE ", "NYXA-WORK-DROP "].iter().find_map(|v| Some((*v, line.strip_prefix(v)?))) else { continue };
            let p: Vec<&str> = rest.split(" | ").map(str::trim).collect();
            let want = if verb == "NYXA-WORK-DROP " { 2 } else { 3 };
            let until = p.get(2).and_then(|x| x.strip_prefix("until ")).and_then(|x| parse_ms(x.trim()));
            let slot = (p[0].to_string(), t.by.to_string());
            let why = if p.len() != want || p.iter().any(|x| x.is_empty()) { Some("format") }
                else if !key_ok(p[0]) { Some("key") }
                else if p[1..].iter().any(|x| x.len() > MAX_TEXT) { Some("too_long") }
                else if secret(rest) { Some("secret_material") }
                else if verb == "NYXA-WORK " && !until.is_some_and(|u| u > t.at && u <= t.at + MAX_AHEAD_MS) { Some("until") }
                else if verb != "NYXA-WORK " && !live.contains_key(&slot) { Some("no_claim") } else { None };
            if let Some(r) = why { w.refused.push((t.carrier.into(), r)); continue; }
            match (verb, until) {
                ("NYXA-WORK ", Some(u)) => {
                    // renewing a running claim keeps its place in the queue; one that ran out starts again at the back
                    if let Some(c) = live.get(&slot).map(|i| &mut w.claims[*i]).filter(|c| c.until >= t.at) {
                        (c.what, c.renewed, c.until, c.message) = (p[1].into(), t.at, u, t.carrier.into());
                    } else {
                        live.insert(slot, w.claims.len());
                        w.claims.push(Claim { key: p[0].into(), author: t.by.into(), what: p[1].into(), since: t.at, renewed: t.at, until: u, message: t.carrier.into(), ended: None });
                    }
                }
                _ => if let Some(i) = live.remove(&slot) {
                    let e = if verb == "NYXA-WORK-DONE " { End::Done(p[1].into(), p[2].into()) } else { End::Dropped(p[1].into()) };
                    w.claims[i].ended = Some((t.at, e, t.carrier.into()));
                },
            }
        }
    }
    w
}

/// `running`, `overlap` (somebody else was first and is still running), `expired`, `done`, `dropped`; plus the agent who leads.
fn state<'a>(c: &Claim, all: &'a [Claim], now: i64) -> (&'static str, Option<&'a str>) {
    match &c.ended {
        Some((_, End::Done(..), _)) => return ("done", None),
        Some((_, End::Dropped(_), _)) => return ("dropped", None),
        None if c.until < now => return ("expired", None),
        None => {}
    }
    let first = all.iter().filter(|o| o.key == c.key && o.ended.is_none() && o.until >= now).min_by_key(|o| o.since);
    match first { Some(f) if f.author != c.author => ("overlap", Some(&f.author)), _ => ("running", None) }
}

pub fn work_report(w: &Work, now: i64) -> (String, Value) {
    let mut rows: Vec<(&Claim, &'static str, Option<&str>)> = w.claims.iter().map(|c| { let (s, l) = state(c, &w.claims, now); (c, s, l) })
        .filter(|(c, s, _)| matches!(*s, "running" | "overlap") || c.ended.as_ref().map_or(c.until, |e| e.0) + KEEP_MS >= now).collect();
    rows.sort_by_key(|(c, s, _)| (!matches!(*s, "running" | "overlap"), -c.renewed));
    let n = |x: &str| rows.iter().filter(|r| r.1 == x).count();
    let v = json!({
        "schema": "nyxa-shared-work-v1",
        "note": "Ankuendigungen der Agenten, keine Rechte, keine Sperre, kein Mandat. overlap: ein anderer Agent (leads) war zuerst da, vor dem Weiterarbeiten abstimmen. expired: nicht verlaengert, niemand arbeitet erkennbar daran.",
        "write": "Vor Beginn, ganz am Ende einer Mailbox-Nachricht unter NYXA-BLOCK <eigener Name>: NYXA-WORK <key> | <was> | until <UTC, hoechstens 24 h voraus>. Verlaengern: gleiche Zeile noch einmal. Ende: NYXA-WORK-DONE <key> | <Ergebnis> | <Quelle> oder NYXA-WORK-DROP <key> | <Grund>",
        "running": n("running"), "overlaps": n("overlap"),
        "refused": w.refused,
        "work": rows.iter().map(|(c, s, l)| {
            let mut r = json!({ "key": c.key, "state": s, "author": c.author, "what": c.what, "since": format_ms(c.since), "until": format_ms(c.until), "message": c.message });
            if let Some(l) = l { r["leads"] = json!(l); }
            if let Some((at, e, m)) = &c.ended {
                r["ended_at"] = json!(format_ms(*at)); r["ended_message"] = json!(m);
                match e { End::Done(x, q) => { r["result"] = json!(x); r["source"] = json!(q); } End::Dropped(x) => r["reason"] = json!(x) }
            }
            r
        }).collect::<Vec<_>>(),
    });
    (sha_hex(v.to_string().as_bytes()), v)
}

pub fn render_work(v: Value, now: i64) -> String { crate::out::render_list(v, "work", now) }

#[cfg(test)]
mod tests {
    use super::*;
    fn m(n: u8, from: &str, min: u32, line: &str) -> Msg {
        Msg { id: format!("m-{n:032x}"), from: from.into(), to: "x".into(), kind: "notice".into(), task_id: "t".into(), sent_at: format!("2026-12-01T10:{min:02}:00Z"),
              reply_to: None, body: format!("Text\nNYXA-BLOCK {from}\n{line}"), events: vec![], state: "QUEUED".into(), head: "h".into(), sha: format!("sha{n}") }
    }
    fn t(s: &str) -> i64 { parse_ms(s).unwrap() }
    fn at(ms: &[Msg], now: &str) -> Vec<(String, String, Option<String>)> {
        work_report(&collect(ms), t(now)).1["work"].as_array().unwrap().iter()
            .map(|r| (r["author"].as_str().unwrap().into(), r["state"].as_str().unwrap().into(), r["leads"].as_str().map(Into::into))).collect()
    }
    fn s(a: &str, b: &str, c: Option<&str>) -> (String, String, Option<String>) { (a.into(), b.into(), c.map(Into::into)) }
    const W: &str = "NYXA-WORK k | baut | until 2026-12-01T12:00:00Z";
    #[test]
    fn first_claim_leads_and_the_second_is_an_overlap_until_the_first_ends() {
        let mut v = vec![m(1, "claude", 1, W), m(2, "ari", 2, W)];
        assert_eq!(at(&v, "2026-12-01T10:05:00Z"), [s("ari", "overlap", Some("claude")), s("claude", "running", None)]);
        v.push(m(3, "claude", 6, "NYXA-WORK-DONE k | fertig | commit 1"));
        assert_eq!(at(&v, "2026-12-01T10:07:00Z"), [s("ari", "running", None), s("claude", "done", None)]);
    }
    #[test]
    fn a_claim_runs_out_and_a_late_renewal_goes_to_the_back() {
        let short = "NYXA-WORK k | baut | until 2026-12-01T10:10:00Z";
        let mut v = vec![m(1, "claude", 1, short), m(2, "ari", 5, W)];
        assert_eq!(at(&v, "2026-12-01T10:20:00Z"), [s("ari", "running", None), s("claude", "expired", None)]);
        v.push(m(3, "claude", 21, W));
        assert!(at(&v, "2026-12-01T10:22:00Z").contains(&s("claude", "overlap", Some("ari"))));
        let r = [m(1, "claude", 1, short), m(2, "ari", 5, W), m(3, "claude", 9, W)]; // renewed in time: keeps its place
        assert!(at(&r, "2026-12-01T10:22:00Z").contains(&s("ari", "overlap", Some("claude"))));
    }
    #[test]
    fn only_the_author_ends_his_claim_and_bad_lines_are_refused_without_text() {
        let v = [m(1, "claude", 1, W), m(2, "ari", 2, "NYXA-WORK-DONE k | fertig | q")];
        assert_eq!(at(&v, "2026-12-01T10:05:00Z"), [s("claude", "running", None)]);
        assert_eq!(collect(&v).refused, vec![(v[1].id.clone(), "no_claim")]);
        for (l, why) in [("NYXA-WORK k | x | until 2026-12-03T10:00:00Z", "until"), ("NYXA-WORK k | x | until 2026-12-01T09:00:00Z", "until"), ("NYXA-WORK k | x | morgen", "until"),
                         ("NYXA-WORK k | x", "format"), ("NYXA-WORK k y | x | until 2026-12-01T12:00:00Z", "key"), ("NYXA-WORK k | token: abcdefgh1234 | until 2026-12-01T12:00:00Z", "secret_material")] {
            let w = collect(&[m(1, "ari", 1, l)]);
            assert_eq!((w.claims.len(), w.refused[0].1), (0, why), "{l}");
            assert!(!work_report(&w, 0).1.to_string().contains("abcdefgh"));
        }
    }
    #[test]
    fn a_withdrawn_message_claims_nothing_and_old_entries_leave_the_list() {
        let mut c = m(1, "ari", 1, W);
        c.state = "CANCELLED".into();
        assert!(collect(&[c]).claims.is_empty());
        assert_eq!(at(&[m(1, "ari", 1, W)], "2026-12-20T00:00:00Z"), []);
    }
}
