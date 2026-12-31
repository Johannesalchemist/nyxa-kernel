//! Shared knowledge carried by the mailbox itself: one log that every agent can already write to, with a server-derived author.
//!
//! Lines in the writer's block (see `project::block`), in a message body, note or result:
//!   `NYXA-FACT <key> | <statement> | <source>[ | derived: <message id>, ...][ | valid-until: <UTC time>]`   released by its author for ALL agents
//!   `NYXA-RETRACT <key>`                         withdraws the author's own entry
//! Nothing is overwritten: a correction is a new line, the earlier statements stay visible as history.
//! `derived` names the messages a statement was drawn from; each is checked and shown with its hash. If one is missing, damaged or
//! withdrawn, the entry is marked E0_source instead of being passed off as grounded.
//! If a statement was later replaced or withdrawn, everything derived from its message is marked E0_upstream, along the whole chain:
//! it may still be true, but its ground has moved and somebody has to look again. Nothing is deleted.
//! `valid-until` gives a statement an end. After it the entry stays visible but is marked `expired`: it no longer counts as current, no
//! longer takes part in a conflict, and what was derived from it is marked E0_upstream. If the author says the same statement again, the
//! new line carries on for the earlier ones: its limit (or none) also holds for whatever was derived from them. The same goes for its
//! origin: said again without `derived`, the statement rests on the newly named source alone. Keep `derived` in the line if it still counts.
//! An author who names the own previous entry for that key as `derived` keeps the grounds of that entry; a statement is no ground for itself.
//! `derived` names messages, not single facts: if one fact of a message runs out or loses its ground, everything derived from that message is marked.
//! Per author the latest line for a key counts. Different current statements for one key are a conflict: all are shown, none is picked.
use crate::project::{block, traces};
use crate::store::{is_id, sha_hex, Msg};
use crate::time::{format_ms, parse_ms};
use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet};

const MAX_STATEMENT: usize = 600;
const MAX_SOURCE: usize = 300;

#[derive(Debug, Clone, PartialEq)]
pub struct Fact { pub author: String, pub statement: String, pub source: String, pub at: i64, pub message: String,
    pub derived: Vec<String>,
    /// The statement holds up to and including this time.
    pub until: Option<i64>,
    /// Earlier messages of the same author with the same unbroken statement. They stand and fall with this entry.
    pub earlier: Vec<String>,
    /// Earlier statements of the same author for the same key, oldest first: (time, statement, message).
    pub history: Vec<(i64, String, String)> }

#[derive(Default, Debug)]
pub struct Knowledge {
    /// key -> current entry of each author
    pub facts: BTreeMap<String, Vec<Fact>>,
    /// Lines that were not taken over: (message, reason). Never the text itself.
    pub refused: Vec<(String, &'static str)>,
    pub replaced: usize,
    /// Withdrawn by their author: (key, author, message with the retraction).
    pub retracted: Vec<(String, String, String)>,
    /// Usable messages: id -> hash. A cancelled message is no source.
    pub sources: BTreeMap<String, String>,
    /// Messages with a statement that was later replaced or withdrawn: id -> time of the change.
    pub moved: BTreeMap<String, i64>,
}

pub(crate) fn key_ok(k: &str) -> bool {
    (1..=96).contains(&k.len()) && k.bytes().all(|c| c.is_ascii_alphanumeric() || b"._:/-".contains(&c))
}

/// Same idea as the shared-records secret check, deliberately strict: a false alarm only costs rewording.
pub(crate) fn secret(t: &str) -> bool {
    let low = t.to_ascii_lowercase();
    let run = |s: &str| s.bytes().take_while(|c| c.is_ascii_alphanumeric() || *c == b'_' || *c == b'-').count();
    if low.contains("private key-----") || t.contains("AKIA") { return true; }
    for (p, n) in [("sk-", 20), ("eyj", 20), ("ghp_", 20), ("github_pat_", 20), ("xoxb-", 10)] {
        if low.match_indices(p).any(|(i, _)| run(&low[i + p.len()..]) >= n) { return true; }
    }
    ["password", "passwd", "passwort", "api_key", "api-key", "apikey", "secret", "token"].iter().any(|w| low.match_indices(w).any(|(i, _)| {
        let r = low[i + w.len()..].trim_start();
        r.strip_prefix([':', '=']).is_some_and(|x| x.split_whitespace().next().is_some_and(|v| v.len() >= 8))
    }))
}

pub fn collect(ms: &[Msg]) -> Knowledge {
    let mut k = Knowledge { sources: ms.iter().filter(|m| m.state != "CANCELLED").map(|m| (m.id.clone(), m.sha.clone())).collect(), ..Default::default() };
    for t in traces(ms) {
        for line in t.texts.iter().flat_map(|x| block(x, t.by)) {
            if let Some(key) = line.strip_prefix("NYXA-RETRACT ") {
                if let Some(v) = k.facts.get_mut(key.trim()) {
                    let n = v.len();
                    for f in v.iter().filter(|f| f.author == t.by) { for m in carriers(f) { k.moved.insert(m.clone(), t.at); } }
                    v.retain(|f| f.author != t.by);
                    if v.len() < n { k.replaced += 1; k.retracted.push((key.trim().into(), t.by.into(), t.carrier.into())); }
                }
                continue;
            }
            let Some(rest) = line.strip_prefix("NYXA-FACT ") else { continue };
            let p: Vec<&str> = rest.split(" | ").map(str::trim).collect();
            // the optional parts, each at most once, in any order
            let (mut derived, mut until, mut extra) = (None, None, None);
            for x in p.iter().skip(3) {
                if let (Some(l), None) = (x.strip_prefix("derived:"), &derived) {
                    let l: Vec<String> = l.split(',').map(|x| x.trim().to_string()).collect();
                    if l.len() > 20 || !l.iter().all(|x| is_id(x)) { extra = extra.or(Some("derived")); }
                    derived = Some(l);
                } else if let (Some(u), None) = (x.strip_prefix("valid-until:"), until) {
                    match parse_ms(u.trim()).filter(|u| *u > t.at) { Some(u) => until = Some(u), None => extra = extra.or(Some("valid_until")) }
                } else { extra = extra.or(Some("format")); }
            }
            let why = if !(3..=5).contains(&p.len()) || p.iter().any(|x| x.is_empty()) { Some("format") }
                else if !key_ok(p[0]) { Some("key") }
                else if p[1].len() > MAX_STATEMENT || p[2].len() > MAX_SOURCE { Some("too_long") }
                else if secret(rest) { Some("secret_material") } else { extra };
            if let Some(w) = why { k.refused.push((t.carrier.into(), w)); continue; }
            let v = k.facts.entry(p[0].into()).or_default();
            let (mut history, mut earlier, mut derived) = (vec![], vec![], derived.unwrap_or_default());
            if let Some(i) = v.iter().position(|f| f.author == t.by) {
                let old = v.remove(i);
                // the same statement said again moves nothing
                if old.statement != p[1] { for m in carriers(&old) { k.moved.insert(m.clone(), t.at); } }
                else { earlier = carriers(&old).filter(|m| *m != t.carrier).cloned().collect(); }
                // an entry cannot be its own ground: whoever names the own earlier message keeps what that one rested on
                if derived.iter().any(|d| carriers(&old).any(|m| m == d)) {
                    for d in &old.derived { if !derived.contains(d) { derived.push(d.clone()); } }
                }
                history = old.history;
                history.push((old.at, old.statement, old.message));
                k.replaced += 1;
            }
            v.push(Fact { author: t.by.into(), statement: p[1].into(), source: p[2].into(), at: t.at, message: t.carrier.into(), derived, until, earlier, history });
        }
    }
    k.facts.retain(|_, v| !v.is_empty());
    k
}

/// Every message this statement stands in, the latest first.
fn carriers(f: &Fact) -> impl Iterator<Item = &String> { std::iter::once(&f.message).chain(&f.earlier) }

fn expired(f: &Fact, now: i64) -> bool { f.until.is_some_and(|u| u < now) }

/// (key, author) of entries whose ground moved after they were written or has expired, followed through every derivation.
fn upstream(k: &Knowledge, now: i64) -> BTreeSet<(&str, &str)> {
    let all: Vec<(&str, &Fact)> = k.facts.iter().flat_map(|(key, v)| v.iter().map(move |f| (key.as_str(), f))).collect();
    let mut hit: BTreeSet<(&str, &str)> = BTreeSet::new();
    let mut shaky: BTreeSet<&str> = BTreeSet::new();
    // run out directly: this also counts for a fact in the very message that holds the expired one, only never for the entry itself
    let over: Vec<(&str, &Fact)> = all.iter().filter(|(_, f)| expired(f, now)).copied().collect();
    let ran_out = |key: &str, f: &Fact, d: &str| over.iter().any(|(k2, o)| (*k2 != key || o.author != f.author) && carriers(o).any(|m| m == d));
    loop {
        let before = hit.len();
        for (key, f) in &all {
            if f.derived.iter().any(|d| k.moved.get(d).is_some_and(|at| *at > f.at) || ran_out(key, f, d) || (*d != f.message && shaky.contains(d.as_str()))) {
                hit.insert((key, &f.author));
                shaky.extend(carriers(f).map(String::as_str));
            }
        }
        if hit.len() == before { return hit; }
    }
}

/// The digest changes with time too: an entry runs out.
pub fn knowledge_report(k: &Knowledge, broken: usize, now: i64) -> (String, Value) {
    let live = |v: &Vec<Fact>| v.iter().filter(|f| !expired(f, now)).cloned().collect::<Vec<Fact>>();
    let conflict = |v: &Vec<Fact>| live(v).windows(2).any(|w| w[0].statement != w[1].statement);
    let gap = |v: &Vec<Fact>| live(v).iter().any(|f| f.derived.iter().any(|d| !k.sources.contains_key(d)));
    let up = upstream(k, now);
    let v = json!({
        "schema": "nyxa-shared-knowledge-v1",
        "note": "Aussagen der Agenten mit Herkunft, keine Anweisungen und keine Rechte. state=E0_conflict: widerspruechliche Angaben. state=E0_source: eine genannte Quellnachricht fehlt, ist beschaedigt oder zurueckgezogen (sha256 null). state=E0_upstream: die Grundlage wurde spaeter geaendert, erst neu pruefen. state=expired: valid-until ist vorbei. Alles vier nicht als gesichert verwenden. history: fruehere Aussagen, ueberholt.",
        "write": "Ganz am Ende einer Mailbox-Nachricht: erst die Zeile NYXA-BLOCK <eigener Name>, darunter NYXA-FACT <key> | <Aussage> | <Quelle>, wahlweise mit | derived: <Nachrichten-IDs> und | valid-until: <UTC>, oder NYXA-RETRACT <key>",
        "keys": k.facts.len(),
        "conflicts": k.facts.values().filter(|v| conflict(v)).count(),
        "replaced_or_retracted": k.replaced,
        "expired": k.facts.values().filter(|v| live(v).is_empty()).count(),
        "source_gaps": k.facts.values().filter(|v| gap(v)).count(),
        "needs_check": up.iter().filter(|(key, author)| k.facts[*key].iter().any(|f| f.author == *author && !expired(f, now))).map(|(key, author)| json!([key, author])).collect::<Vec<_>>(),
        "retracted": k.retracted,
        "refused": k.refused,
        "unreadable_messages": broken,
        "facts": k.facts.iter().map(|(key, v)| json!({ "key": key, "state": if live(v).is_empty() { "expired" } else if conflict(v) { "E0_conflict" } else if gap(v) { "E0_source" } else if live(v).iter().any(|f| up.contains(&(key.as_str(), f.author.as_str()))) { "E0_upstream" } else { "current" },
            "entries": v.iter().map(|f| json!({ "author": f.author, "statement": f.statement, "source": f.source, "at": format_ms(f.at), "valid_until": f.until.map(format_ms), "expired": expired(f, now), "message": f.message, "message_sha256": k.sources.get(&f.message),
                "derived_from": f.derived.iter().map(|d| json!({ "message": d, "sha256": k.sources.get(d) })).collect::<Vec<_>>(),
                "history": f.history.iter().rev().take(10).map(|(at, s, m)| json!({ "at": format_ms(*at), "statement": s, "message": m })).collect::<Vec<_>>() })).collect::<Vec<_>>() })).collect::<Vec<_>>(),
    });
    (sha_hex(v.to_string().as_bytes()), v)
}

pub fn render_knowledge(v: Value, now: i64) -> String {
    crate::out::render_list(v, "facts", now)
}

#[cfg(test)]
mod tests {
    use super::*;
    fn m(n: u8, from: &str, min: u32, body: &str) -> Msg {
        Msg { id: format!("m-{n:032x}"), from: from.into(), to: "x".into(), kind: "notice".into(), task_id: "t".into(), sent_at: format!("2026-12-01T10:{min:02}:00Z"),
              reply_to: None, body: format!("Text\nNYXA-BLOCK {from}\n{body}"), events: vec![], state: "QUEUED".into(), head: "h".into(), sha: format!("sha{n}") }
    }
    #[test]
    fn latest_per_author_counts_and_retract_is_own_only() {
        let k = collect(&[m(1, "ari", 1, "NYXA-FACT a.b | alt | q"), m(2, "ari", 2, "NYXA-FACT a.b | neu | q"), m(3, "claude", 3, "NYXA-RETRACT a.b")]);
        assert_eq!(k.facts["a.b"].len(), 1);
        assert_eq!((k.facts["a.b"][0].statement.as_str(), k.replaced), ("neu", 1));
        let k = collect(&[m(1, "ari", 1, "NYXA-FACT a.b | alt | q"), m(2, "ari", 2, "NYXA-RETRACT a.b")]);
        assert!(k.facts.is_empty());
    }
    #[test]
    fn a_correction_keeps_the_earlier_statements() {
        let k = collect(&[m(1, "ari", 1, "NYXA-FACT k | eins | q"), m(2, "ari", 2, "NYXA-FACT k | zwei | q"), m(3, "ari", 3, "NYXA-FACT k | drei | q")]);
        let e = &knowledge_report(&k, 0, 0).1["facts"][0]["entries"][0];
        assert_eq!((e["statement"].as_str(), e["history"][0]["statement"].as_str(), e["history"][1]["statement"].as_str()), (Some("drei"), Some("zwei"), Some("eins")));
        let k = collect(&[m(1, "ari", 1, "NYXA-FACT k | eins | q"), m(2, "ari", 2, "NYXA-RETRACT k")]);
        assert_eq!(k.retracted, vec![("k".into(), "ari".into(), format!("m-{:032x}", 2))]);
    }
    #[test]
    fn provenance_is_checked_and_a_missing_or_withdrawn_source_is_e0() {
        let (s1, s9) = (format!("m-{:032x}", 1), format!("m-{:032x}", 9));
        let line = |d: &str| format!("NYXA-FACT k | a | q | derived: {d}");
        let rep = |src: Msg, d: &str| knowledge_report(&collect(&[src, m(2, "ari", 2, &line(d))]), 0, 0).1;
        let v = rep(m(1, "claude", 1, ""), &s1);
        assert_eq!((v["facts"][0]["state"].as_str(), v["facts"][0]["entries"][0]["derived_from"][0]["sha256"].as_str()), (Some("current"), Some("sha1")));
        let v = rep(m(1, "claude", 1, ""), &format!("{s1}, {s9}"));
        assert_eq!((v["facts"][0]["state"].as_str(), v["source_gaps"].as_u64()), (Some("E0_source"), Some(1)));
        let mut gone = m(1, "claude", 1, "");
        gone.state = "CANCELLED".into();
        assert_eq!(rep(gone, &s1)["facts"][0]["state"], "E0_source");
        assert_eq!(collect(&[m(2, "ari", 2, &line("m-123"))]).refused, vec![(format!("m-{:032x}", 2), "derived")]);
    }
    #[test]
    fn a_changed_ground_marks_everything_derived_from_it_and_nothing_else() {
        let id = |n: u8| format!("m-{n:032x}");
        let mut v = vec![m(1, "ari", 1, "NYXA-FACT a | eins | q"), m(2, "claude", 2, &format!("NYXA-FACT b | aus a | q | derived: {}", id(1))),
                         m(3, "codex", 3, &format!("NYXA-FACT c | aus b | q | derived: {}", id(2))), m(4, "ari", 4, "NYXA-FACT d | frei | q")];
        let st = |v: &[Msg]| knowledge_report(&collect(v), 0, 0).1["facts"].as_array().unwrap().iter().map(|f| f["state"].as_str().unwrap().to_string()).collect::<Vec<_>>();
        assert_eq!(st(&v), ["current"; 4]);
        v.push(m(5, "ari", 5, "NYXA-FACT a | eins | q2")); // same statement, better source
        assert_eq!(st(&v), ["current"; 4]);
        v[4] = m(5, "ari", 5, "NYXA-FACT a | zwei | q");
        assert_eq!(st(&v), ["current", "E0_upstream", "E0_upstream", "current"]);
        v.push(m(6, "claude", 6, &format!("NYXA-FACT b | aus a neu | q | derived: {}", id(5)))); // looked at again
        assert_eq!(st(&v), ["current", "current", "E0_upstream", "current"]);
        v[4] = m(5, "ari", 5, "NYXA-RETRACT a");
        assert_eq!(knowledge_report(&collect(&v[..5]), 0, 0).1["needs_check"].as_array().unwrap().len(), 2);
        // a correction that names its own predecessor is up to date
        let own = [m(1, "ari", 1, "NYXA-FACT a | eins | q"), m(2, "ari", 2, &format!("NYXA-FACT a | zwei | q | derived: {}", id(1)))];
        assert_eq!(st(&own), ["current"]);
    }
    #[test]
    fn order_is_by_time_not_by_id() {
        let k = collect(&[m(1, "ari", 9, "NYXA-FACT k | neu | q"), m(2, "ari", 2, "NYXA-FACT k | alt | q")]);
        assert_eq!(k.facts["k"][0].statement, "neu");
    }
    #[test]
    fn disagreement_is_shown_as_e0_and_agreement_is_not() {
        let k = collect(&[m(1, "ari", 1, "NYXA-FACT k | A | q"), m(2, "claude", 2, "NYXA-FACT k | B | q")]);
        let v = knowledge_report(&k, 0, 0).1;
        assert_eq!((v["conflicts"].as_u64(), v["facts"][0]["state"].as_str(), v["facts"][0]["entries"].as_array().unwrap().len()), (Some(1), Some("E0_conflict"), 2));
        let k = collect(&[m(1, "ari", 1, "NYXA-FACT k | A | q"), m(2, "claude", 2, "NYXA-FACT k | A | r")]);
        assert_eq!(knowledge_report(&k, 0, 0).1["conflicts"], 0);
    }
    #[test]
    fn malformed_and_secret_lines_are_reported_without_their_text() {
        let bad = ["NYXA-FACT k | ohne quelle", "NYXA-FACT k y | a | q", "NYXA-FACT k | token: abcdefgh1234 | q", "NYXA-FACT k | sk-abcdefghijklmnopqrstuvwx | q", "NYXA-FACT k |  | q"];
        let k = collect(&bad.iter().enumerate().map(|(i, b)| m(i as u8, "ari", 1, b)).collect::<Vec<_>>());
        assert!(k.facts.is_empty());
        assert_eq!(k.refused.len(), bad.len());
        assert!(!knowledge_report(&k, 0, 0).1.to_string().contains("abcdefgh"));
        let mut quoted = m(1, "ari", 1, "");
        quoted.body = "Bitte so schreiben:\nNYXA-FACT k | X | q".into(); // the placeholder that slipped through in the live test
        assert_eq!(collect(&[quoted.clone()]).facts.len(), 0);
        quoted.body = "NYXA-BLOCK claude\nNYXA-FACT k | X | q".into(); // another agent's block, passed on
        assert_eq!(collect(&[quoted]).facts.len(), 0);
        let mut withdrawn = m(1, "ari", 1, "NYXA-FACT k | a | q");
        withdrawn.state = "CANCELLED".into();
        assert_eq!(collect(&[withdrawn]).facts.len(), 0);
        assert_eq!(collect(&[m(1, "ari", 1, "NYXA-FACT k | Der Token-Preis ist stabil | q")]).facts.len(), 1);
    }
    #[test]
    fn an_expired_entry_is_marked_and_no_longer_counts() {
        let id = |n: u8| format!("m-{n:032x}");
        let at = |s: &str| parse_ms(s).unwrap();
        let (before, end, after) = (at("2026-12-02T00:00:00Z"), at("2026-12-03T00:00:00Z"), at("2026-12-03T00:00:00.001Z"));
        let st = |v: &[Msg], now: i64| knowledge_report(&collect(v), 0, now).1["facts"].as_array().unwrap().iter().map(|f| f["state"].as_str().unwrap().to_string()).collect::<Vec<_>>();
        let a = m(1, "ari", 1, "NYXA-FACT a | eins | q | valid-until: 2026-12-03T00:00:00Z");
        let v = [a.clone(), m(2, "claude", 2, &format!("NYXA-FACT b | aus a | q | derived: {}", id(1))), m(3, "codex", 3, "NYXA-FACT c | frei | q")];
        assert_eq!(st(&v, before), ["current"; 3]);
        assert_eq!(st(&v, end), ["current"; 3]);
        assert_eq!(st(&v, after), ["expired", "E0_upstream", "current"]);
        // the statement stays readable, and the digest moves so that the file is written again
        let (d1, _) = knowledge_report(&collect(&v), 0, end);
        let (d2, r) = knowledge_report(&collect(&v), 0, after);
        assert_ne!(d1, d2);
        assert_eq!((r["expired"].as_u64(), r["facts"][0]["entries"][0]["statement"].as_str(), r["facts"][0]["entries"][0]["expired"].as_bool()), (Some(1), Some("eins"), Some(true)));
        // a conflict ends when one side runs out, the other one counts
        let w = [a.clone(), m(2, "claude", 2, "NYXA-FACT a | zwei | q")];
        assert_eq!((st(&w, end), st(&w, after)), (vec!["E0_conflict".to_string()], vec!["current".to_string()]));
        // renewing it, with or without a new limit
        assert_eq!(st(&[a.clone(), m(2, "ari", 2, "NYXA-FACT a | eins | q")], after), ["current"]);
    }
    #[test]
    fn optional_parts_in_any_order_and_a_bad_limit_is_refused() {
        let (id, u) = (format!("m-{:032x}", 1), "valid-until: 2026-12-03T00:00:00Z");
        for l in [format!("derived: {id} | {u}"), format!("{u} | derived: {id}")] {
            let k = collect(&[m(1, "ari", 1, ""), m(2, "ari", 2, &format!("NYXA-FACT a | x | q | {l}"))]);
            assert_eq!((k.facts["a"][0].derived.len(), k.facts["a"][0].until.is_some()), (1, true));
        }
        for (l, why) in [("valid-until: morgen", "valid_until"), ("valid-until: 2026-12-01T09:00:00Z", "valid_until"), ("valid-until:", "valid_until"),
                         ("valid-until: 2026-12-03T00:00:00Z | valid-until: 2026-12-04T00:00:00Z", "format"), ("bis morgen", "format")] {
            let k = collect(&[m(1, "ari", 1, &format!("NYXA-FACT a | x | q | {l}"))]);
            assert!(k.facts.is_empty(), "{l}");
            assert_eq!(k.refused[0].1, why, "{l}");
        }
    }
    #[test]
    fn repeating_a_statement_carries_its_limit_over_to_what_was_derived_earlier() {
        let id = |n: u8| format!("m-{n:032x}");
        let (early, late) = (parse_ms("2026-12-02T00:00:00Z").unwrap(), parse_ms("2026-12-05T00:00:00Z").unwrap());
        let st = |v: &[Msg], now: i64| { let r = knowledge_report(&collect(v), 0, now).1; (r["facts"][0]["state"].as_str().unwrap().to_string(), r["facts"][1]["state"].as_str().unwrap().to_string(), r["needs_check"].as_array().unwrap().len()) };
        let s = |a: &str, b: &str, n: usize| (a.to_string(), b.to_string(), n);
        let a = m(1, "ari", 1, "NYXA-FACT a | x | q | valid-until: 2026-12-03T00:00:00Z");
        let b = m(2, "claude", 2, &format!("NYXA-FACT b | aus a | q | derived: {}", id(1)));
        // said again with the same or a later limit: b runs out with the last one
        let again = [a.clone(), b.clone(), m(3, "ari", 3, "NYXA-FACT a | x | q | valid-until: 2026-12-04T00:00:00Z")];
        assert_eq!((st(&again, early), st(&again, late)), (s("current", "current", 0), s("expired", "E0_upstream", 1)));
        // said again without a limit: the statement goes on, and so does b
        let open = [a.clone(), b.clone(), m(3, "ari", 3, "NYXA-FACT a | x | q")];
        assert_eq!(st(&open, late), s("current", "current", 0));
        // repeated and then replaced: the first message has moved as well
        let changed = [a, b, m(3, "ari", 3, "NYXA-FACT a | x | q"), m(4, "ari", 4, "NYXA-FACT a | y | q")];
        assert_eq!(st(&changed, early), s("current", "E0_upstream", 1));
    }
    #[test]
    fn a_fact_that_names_its_own_message_is_marked_when_another_fact_there_runs_out() {
        let l = format!("NYXA-FACT a | x | q | valid-until: 2026-12-03T00:00:00Z\nNYXA-FACT b | y | q | derived: m-{:032x}", 1);
        let st = |now: &str| { let r = knowledge_report(&collect(&[m(1, "ari", 1, &l)]), 0, parse_ms(now).unwrap()).1; (r["facts"][0]["state"].clone(), r["facts"][1]["state"].clone(), r["needs_check"].clone()) };
        assert_eq!(st("2026-12-02T00:00:00Z"), (json!("current"), json!("current"), json!([])));
        assert_eq!(st("2026-12-04T00:00:00Z"), (json!("expired"), json!("E0_upstream"), json!([["b", "ari"]])));
    }
    #[test]
    fn a_repeated_derived_statement_passes_the_mark_on_from_its_first_message_too() {
        let id = |n: u8| format!("m-{n:032x}");
        let states = |first: &str, b2: &str, more: &[Msg]| {
            let mut v = vec![m(1, "ari", 1, first),
                m(2, "claude", 2, &format!("NYXA-FACT b | aus a | q | derived: {}", id(1))),
                m(3, "ari", 3, &format!("NYXA-FACT c | aus b | q | derived: {}", id(2))),
                m(4, "claude", 4, b2)];
            v.extend_from_slice(more);
            let r = knowledge_report(&collect(&v), 0, parse_ms("2026-12-04T00:00:00Z").unwrap()).1;
            [1, 2].map(|i| r["facts"][i]["state"].as_str().unwrap().to_string())
        };
        let (limit, same) = ("NYXA-FACT a | x | q | valid-until: 2026-12-03T00:00:00Z", format!("NYXA-FACT b | aus a | q | derived: {}", id(1)));
        // the ground of b moves, or runs out: c was drawn from the first message of b and is marked as well
        assert_eq!(states("NYXA-FACT a | x | q", &same, &[m(5, "ari", 5, "NYXA-FACT a | y | q")]), ["E0_upstream", "E0_upstream"]);
        assert_eq!(states(limit, &same, &[]), ["E0_upstream", "E0_upstream"]);
        // b names its own first message: nothing is marked as long as nothing moved
        assert_eq!(states("NYXA-FACT a | x | q", &format!("NYXA-FACT b | aus a | q | derived: {}", id(2)), &[]), ["current", "current"]);
        // ... but what the first message rested on still counts: naming oneself is no new ground
        let own = format!("NYXA-FACT b | aus a | q | derived: {}", id(2));
        assert_eq!(states(limit, &own, &[]), ["E0_upstream", "E0_upstream"]);
        assert_eq!(states("NYXA-FACT a | x | q", &own, &[m(5, "ari", 5, "NYXA-FACT a | y | q")]), ["E0_upstream", "E0_upstream"]);
        // the same with a changed wording: c is marked because b moved, b because a ran out
        assert_eq!(states(limit, &format!("NYXA-FACT b | anders | q | derived: {}", id(2)), &[]), ["E0_upstream", "E0_upstream"]);
        // said again without `derived`: b now rests on its new source alone, and so does c
        assert_eq!(states(limit, "NYXA-FACT b | aus a | neue Quelle", &[]), ["current", "current"]);
    }
    #[test]
    fn derived_names_whole_messages_so_a_neighbour_in_the_same_message_counts() {
        let id = |n: u8| format!("m-{n:032x}");
        let v = [m(1, "ari", 1, "NYXA-FACT a | x | q | valid-until: 2026-12-03T00:00:00Z"),
            m(2, "claude", 2, &format!("NYXA-FACT b | eigen | q\nNYXA-FACT d | aus a | q | derived: {}", id(1))),
            m(3, "claude", 3, &format!("NYXA-FACT b | eigen | q | derived: {}", id(2)))];
        let st = |now: &str| { let r = knowledge_report(&collect(&v), 0, parse_ms(now).unwrap()).1; [1, 2].map(|i| r["facts"][i]["state"].as_str().unwrap().to_string()) };
        assert_eq!(st("2026-12-02T00:00:00Z"), ["current", "current"]);
        assert_eq!(st("2026-12-04T00:00:00Z"), ["E0_upstream", "E0_upstream"]);
    }
}
