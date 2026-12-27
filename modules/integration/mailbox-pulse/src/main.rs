use pulse::watch::{watch, Config, Cycle};
use std::path::PathBuf;
use std::process::exit;
use std::time::Duration;

const USAGE: &str = "nyxa-mailbox-pulse <once|watch> --store DIR --out DIR
  [--share DIR --parties a,b]    status for these parties only, plus the shared knowledge
  [--owner FILE]                 owner statements: [{\"to\":\"claude\",\"before\":\"2026-...Z\"}]
  [--hook EXE] [--hook-per-hour N=6] [--rescan SECONDS=60]
Reads the mailbox store, never writes to it. <out>/KILL switches the hook off.";

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let bad = |m: &str| -> ! { eprintln!("{m}\n{USAGE}"); exit(2) };
    let mode = a.first().map(String::as_str).unwrap_or("");
    if !["once", "watch"].contains(&mode) { bad("mode missing"); }
    let known = ["--store", "--out", "--share", "--parties", "--owner", "--hook", "--hook-per-hour", "--rescan"];
    let mut opt = std::collections::HashMap::new();
    for p in a[1..].chunks(2) {
        if p.len() != 2 || !known.contains(&p[0].as_str()) || opt.insert(p[0].clone(), p[1].clone()).is_some() { bad(&format!("bad option {}", p[0])); }
    }
    let path = |k: &str| opt.get(k).map(PathBuf::from);
    let num = |k: &str, d: u64| opt.get(k).map_or(d, |v| v.parse().ok().filter(|n| *n > 0).unwrap_or_else(|| bad(&format!("bad number for {k}"))));
    let (Some(store), Some(out)) = (path("--store"), path("--out")) else { bad("--store and --out are required") };
    let share = match (path("--share"), opt.get("--parties")) {
        (Some(f), Some(p)) => Some((f, p.split(',').map(str::to_string).collect())),
        (None, None) => None,
        _ => bad("--share and --parties belong together"),
    };
    if out.starts_with(&store) || share.as_ref().is_some_and(|(f, _): &(PathBuf, Vec<String>)| f.starts_with(&store)) { bad("output must not be inside the store"); }
    if let Err(e) = std::fs::create_dir_all(out.join("wake")) { eprintln!("error out: {e}"); exit(1); }
    let c = Config { store, out, share, owner_file: path("--owner"), hook: path("--hook"), hook_per_hour: num("--hook-per-hour", 6) as usize, rescan: Duration::from_secs(num("--rescan", 60)) };
    let r = if mode == "watch" { watch(&c) } else { Cycle::default().run(&c).map(|_| ()) };
    if let Err(e) = r { eprintln!("error {e}"); exit(1); }
}
