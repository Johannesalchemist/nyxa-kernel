//! Cost of the bare Rust decision, without the way through Node. `cargo run --release --example native`
use nyxa_gamma::gate::*;
use std::{hint::black_box, time::Instant};
fn main() {
    let policy = Policy { allowed: true, needs_human: false, minimum_mode: Mode::Draft, capability: Capability::I1, risk: Risk::Low };
    let c = Context { degraded: false, policy: Some(policy), mode: Mode::Draft, grant: Grant::NotPresented, mandate: false, now_ms: 1.798369e12, radius: Radius::Known(1.0) };
    let claims = [Claim { external_evidence: false, source: "Johannes, 2026-12-27", as_of: None }];
    let n = 20_000_000u32;
    let t = Instant::now();
    for _ in 0..n { black_box(evaluate(&black_box(Proposal { target: "mailbox:/message", estimated: Capability::I1 }), black_box(&claims).iter().copied(), black_box(&c))); }
    println!("native Rust, typical mailbox message: {:.0} ns per decision", t.elapsed().as_nanos() as f64 / f64::from(n));
}
