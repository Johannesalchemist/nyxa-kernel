//! Byte interface for the WebAssembly build. Reads only from its own fixed buffer; every length is checked and every unknown
//! code refuses the input (`REFUSED`), so a caller can never turn a malformed message into a decision.
//!
//! Layout (little endian): 0 flags | 1 mode | 2 minimum mode | 3 capability | 4 risk | 5 estimated | 6 grant | 7 radius kind |
//! 8 now f64 | 16 radius f64 | 24 target length u32 | 28 claim count u32 | target | per claim: external u8, has asOf u8, 2 zero bytes,
//! source length u32, asOf length u32, source, asOf
use crate::gate::*;

pub const HEADER: usize = 32;
const CLAIM: usize = 12;
pub const REFUSED: u32 = u32::MAX;

fn u32_at(b: &[u8], i: usize) -> Option<usize> { Some(u32::from_le_bytes(b.get(i..i + 4)?.try_into().ok()?) as usize) }
fn f64_at(b: &[u8], i: usize) -> Option<f64> { Some(f64::from_le_bytes(b.get(i..i + 8)?.try_into().ok()?)) }
fn mode(c: u8) -> Option<Mode> { Some(match c { 0 => Mode::ObserveOnly, 1 => Mode::Document, 2 => Mode::Suggest, 3 => Mode::Draft, 4 => Mode::SupervisedExecute, _ => return None }) }
fn capability(c: u8) -> Option<Capability> { Some(match c { 0 => Capability::I0, 1 => Capability::I1, 2 => Capability::I2, 3 => Capability::I3, _ => return None }) }
fn flag(c: u8) -> Option<bool> { match c { 0 => Some(false), 1 => Some(true), _ => None } }

fn claim_at(b: &[u8], i: usize) -> Option<(Claim<'_>, usize)> {
    let head = b.get(i..i + CLAIM)?;
    if head[2] != 0 || head[3] != 0 { return None; }
    let (sl, al) = (u32_at(b, i + 4)?, u32_at(b, i + 8)?);
    let s = i + CLAIM;
    let a = s.checked_add(sl)?;
    let end = a.checked_add(al)?;
    let source = std::str::from_utf8(b.get(s..a)?).ok()?;
    let as_of = std::str::from_utf8(b.get(a..end)?).ok()?;
    let has = flag(head[1])?;
    if !has && al != 0 { return None; }
    Some((Claim { external_evidence: flag(head[0])?, source, as_of: has.then_some(as_of) }, end))
}

pub fn decode_and_evaluate(b: &[u8]) -> Option<Decision> {
    let h = b.get(..HEADER)?;
    let bit = |n: u8| h[0] & (1 << n) != 0;
    if h[0] >> 6 != 0 { return None; }
    let policy = Policy { allowed: bit(2), needs_human: bit(3), minimum_mode: mode(h[2])?, capability: capability(h[3])?,
        risk: match h[4] { 0 => Risk::None, 1 => Risk::Low, 2 => Risk::Medium, 3 => Risk::High, _ => return None } };
    let grant = match h[6] { 0 => Grant::NotPresented, 1 => Grant::Valid, 2 => Grant::InvalidGrantId, 3 => Grant::CapabilityMismatch, 4 => Grant::TargetMismatch, 5 => Grant::Expired, 6 => Grant::AlreadyConsumed, _ => return None };
    let radius = match (bit(5), h[7]) { (true, 0..=1) => Radius::Unknown, (false, 0) => Radius::Omitted, (false, 1) => Radius::Known(f64_at(b, 16)?), _ => return None };
    let ctx = Context { degraded: bit(0), policy: bit(1).then_some(policy), mode: mode(h[1])?, grant, mandate: bit(4), now_ms: f64_at(b, 8)?, radius };
    let first = HEADER.checked_add(u32_at(b, 24)?)?;
    let n = u32_at(b, 28)?;
    let target = std::str::from_utf8(b.get(HEADER..first)?).ok()?;
    // the whole message is checked before anything is decided
    let mut i = first;
    for _ in 0..n { i = claim_at(b, i)?.1; }
    if i != b.len() || n == 0 || n > 0xff_ffff { return None; }
    let mut i = first;
    let claims = (0..n).map_while(|_| { let (c, next) = claim_at(b, i)?; i = next; Some(c) });
    Some(evaluate(&Proposal { target, estimated: capability(h[5])? }, claims, &ctx))
}

const ALL: [Decision; 22] = {
    use Decision::*;
    [Allowed, BackendDegraded, UnknownTool, ToolNotAllowed, ProtectedTarget, ModeBelowMinimum, HumanApprovalRequired, GrantInvalid, GrantCapabilityMismatch,
     GrantTargetMismatch, GrantExpired, GrantAlreadyConsumed, IrreversibilityUnderestimated, I2RequiresMandate, I3RequiresMandate, MissingSource(0),
     EvidenceWithoutTimestamp(0), StaleEvidence(0), RadiusUnknown, RadiusInvalid, RadiusHigh, HighRisk]
};

/// Low byte: position in ALL; upper 24 bits: claim index.
pub fn encode(d: Decision) -> u32 {
    use Decision::*;
    let (key, idx) = match d { MissingSource(i) => (MissingSource(0), i), EvidenceWithoutTimestamp(i) => (EvidenceWithoutTimestamp(0), i), StaleEvidence(i) => (StaleEvidence(0), i), d => (d, 0) };
    ALL.iter().position(|x| *x == key).map_or(REFUSED, |p| p as u32 | idx << 8)
}

#[cfg(target_arch = "wasm32")]
mod wasm {
    use std::cell::RefCell;
    thread_local! { static BUF: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) }; }
    /// Makes room for `len` bytes and returns where to write them. The address may change with every call.
    #[no_mangle]
    pub extern "C" fn reserve(len: usize) -> *mut u8 { BUF.with_borrow_mut(|b| { if b.len() < len { b.resize(len, 0); } b.as_mut_ptr() }) }
    #[no_mangle]
    pub extern "C" fn decide(len: usize) -> u32 {
        BUF.with_borrow(|b| b.get(..len).and_then(super::decode_and_evaluate).map_or(super::REFUSED, super::encode))
    }
    /// Writes the decision table ("OUTCOME|DOMAIN|reason", one per line) into the buffer and returns its length.
    #[no_mangle]
    pub extern "C" fn table() -> usize {
        let t = super::ALL.iter().map(|d| { let (o, c, r) = d.text(); format!("{o}|{c}|{r}") }).collect::<Vec<_>>().join("\n");
        BUF.with_borrow_mut(|b| { if b.len() < t.len() { b.resize(t.len(), 0); } b[..t.len()].copy_from_slice(t.as_bytes()); });
        t.len()
    }
    #[no_mangle]
    pub extern "C" fn protected() -> usize {
        let t = crate::target::PROTECTED.join("\n");
        BUF.with_borrow_mut(|b| { if b.len() < t.len() { b.resize(t.len(), 0); } b[..t.len()].copy_from_slice(t.as_bytes()); });
        t.len()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn sample() -> Vec<u8> {
        let mut b = vec![0b0000_0110, 0, 0, 0, 0, 0, 0, 0];
        b.extend(1.8e12f64.to_le_bytes()); b.extend(0f64.to_le_bytes());
        b.extend(3u32.to_le_bytes()); b.extend(1u32.to_le_bytes()); b.extend(b"abc");
        b.extend([0, 0, 0, 0]); b.extend(1u32.to_le_bytes()); b.extend(0u32.to_le_bytes()); b.extend(b"s");
        b
    }
    #[test]
    fn truncated_or_altered_messages_never_panic_and_wrong_codes_are_refused() {
        let s = sample();
        assert_eq!(decode_and_evaluate(&s), Some(Decision::Allowed));
        for n in 0..s.len() { assert_eq!(decode_and_evaluate(&s[..n]), None, "length {n}"); }
        assert_eq!(decode_and_evaluate(&[&s[..], b"x"].concat()), None);
        for i in 0..s.len() { for v in 0..=255u8 { let mut t = s.clone(); t[i] = v; let _ = decode_and_evaluate(&t); } }
        for (i, v) in [(0, 0x46), (1, 5), (2, 5), (3, 4), (4, 4), (5, 4), (6, 7), (7, 2), (28, 0), (35, 2), (36, 1), (37, 1), (32, 0xff)] { let mut t = s.clone(); t[i] = v; assert_eq!(decode_and_evaluate(&t), if i == 36 { Some(Decision::Allowed) } else { None }, "byte {i}"); }
    }
    #[test]
    fn every_decision_has_its_own_code() {
        for (i, d) in ALL.iter().enumerate() { assert_eq!(encode(*d), i as u32); }
        assert_eq!(encode(Decision::StaleEvidence(7)), 17 | 7 << 8);
    }
}
