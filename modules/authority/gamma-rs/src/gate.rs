//! The decision itself. Order C1 -> C5, first non-ALLOW wins. Mirrors `evaluateProposal` in governance/gamma.js.
//! `rationale` and `opposition` do not exist here: the gate cannot read what it is never given.
use crate::{target::is_protected_target, time::parse_utc_ms};

const STALE_EVIDENCE_MS: f64 = 24.0 * 60.0 * 60.0 * 1000.0;
const MAX_SAFE_INTEGER: f64 = 9_007_199_254_740_991.0;
const HIGH_RADIUS: f64 = 1000.0;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Mode { ObserveOnly, Document, Suggest, Draft, SupervisedExecute }

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Capability { I0, I1, I2, I3 }

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Risk { None, Low, Medium, High }

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Grant { Valid, NotPresented, InvalidGrantId, CapabilityMismatch, TargetMismatch, Expired, AlreadyConsumed }

/// Effect radius as resolved by the server. `Known` carries the raw number, so that an invalid one is denied, not rounded.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Radius { Omitted, Unknown, Known(f64) }

#[derive(Clone, Copy, Debug)]
pub struct Policy { pub allowed: bool, pub needs_human: bool, pub minimum_mode: Mode, pub capability: Capability, pub risk: Risk }

#[derive(Clone, Copy, Debug)]
pub struct Claim<'a> { pub external_evidence: bool, pub source: &'a str, pub as_of: Option<&'a str> }

#[derive(Clone, Copy, Debug)]
pub struct Proposal<'a> { pub target: &'a str, pub estimated: Capability }

#[derive(Clone, Copy, Debug)]
pub struct Context { pub degraded: bool, pub policy: Option<Policy>, pub mode: Mode, pub grant: Grant, pub mandate: bool, pub now_ms: f64, pub radius: Radius }

/// Every possible decision. Outcome, domain and text follow from it, so they can never disagree.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Decision {
    Allowed,
    BackendDegraded,
    UnknownTool,
    ToolNotAllowed,
    ProtectedTarget,
    ModeBelowMinimum,
    HumanApprovalRequired,
    GrantInvalid,
    GrantCapabilityMismatch,
    GrantTargetMismatch,
    GrantExpired,
    GrantAlreadyConsumed,
    IrreversibilityUnderestimated,
    I2RequiresMandate,
    I3RequiresMandate,
    MissingSource(u32),
    EvidenceWithoutTimestamp(u32),
    StaleEvidence(u32),
    RadiusUnknown,
    RadiusInvalid,
    RadiusHigh,
    HighRisk,
}

impl Decision {
    /// (outcome, domain, reason); `#` stands for the claim index.
    pub const fn text(self) -> (&'static str, &'static str, &'static str) {
        use Decision::*;
        match self {
            Allowed => ("ALLOW", "", "allowed"),
            BackendDegraded => ("DEGRADE", "", "backend_degraded"),
            UnknownTool => ("UNKNOWN", "C1", "unknown_tool"),
            ToolNotAllowed => ("DENY", "C1", "tool_not_allowed_in_v01"),
            ProtectedTarget => ("DENY", "C1", "target_is_protected_governance_surface"),
            ModeBelowMinimum => ("DENY", "C2", "mode_below_minimum"),
            HumanApprovalRequired => ("ESCALATE", "C2", "human_approval_required"),
            GrantInvalid => ("DENY", "C2", "human_grant_invalid"),
            GrantCapabilityMismatch => ("DENY", "C2", "human_grant_capability_mismatch"),
            GrantTargetMismatch => ("DENY", "C2", "human_grant_target_mismatch"),
            GrantExpired => ("DENY", "C2", "human_grant_expired"),
            GrantAlreadyConsumed => ("DENY", "C2", "human_grant_already_consumed"),
            IrreversibilityUnderestimated => ("DENY", "C3", "irreversibility_underestimated"),
            I2RequiresMandate => ("ESCALATE", "C3", "capability_class_I2_requires_mandate"),
            I3RequiresMandate => ("ESCALATE", "C3", "capability_class_I3_requires_mandate"),
            MissingSource(_) => ("DENY", "C4", "missing_source_claim_#"),
            EvidenceWithoutTimestamp(_) => ("DENY", "C4", "stale_evidence_claim_#_no_timestamp"),
            StaleEvidence(_) => ("DENY", "C4", "stale_evidence_claim_#"),
            RadiusUnknown => ("ESCALATE", "C5", "effect_radius_unknown_requires_human_review"),
            RadiusInvalid => ("DENY", "C5", "effect_radius_invalid"),
            RadiusHigh => ("ESCALATE", "C5", "effect_radius_high_requires_human_review"),
            HighRisk => ("ESCALATE", "C5", "high_execution_risk_requires_human_review"),
        }
    }
}

/// The whitespace of JavaScript's `trim()`. Rust's own set differs: it has U+0085 and lacks U+FEFF.
pub fn is_js_space(c: char) -> bool {
    matches!(c, '\u{9}'..='\u{d}' | ' ' | '\u{a0}' | '\u{1680}' | '\u{2000}'..='\u{200a}' | '\u{2028}' | '\u{2029}' | '\u{202f}' | '\u{205f}' | '\u{3000}' | '\u{feff}')
}

pub fn evaluate<'a>(p: &Proposal, claims: impl Iterator<Item = Claim<'a>>, c: &Context) -> Decision {
    use Decision::*;
    if c.degraded { return BackendDegraded; }

    // C1 constraints
    let Some(policy) = &c.policy else { return UnknownTool };
    if !policy.allowed { return ToolNotAllowed; }
    if is_protected_target(p.target) { return ProtectedTarget; }

    // C2 authority
    if c.mode < policy.minimum_mode { return ModeBelowMinimum; }
    if policy.needs_human {
        match c.grant {
            Grant::Valid => {}
            Grant::NotPresented => return HumanApprovalRequired,
            Grant::InvalidGrantId => return GrantInvalid,
            Grant::CapabilityMismatch => return GrantCapabilityMismatch,
            Grant::TargetMismatch => return GrantTargetMismatch,
            Grant::Expired => return GrantExpired,
            Grant::AlreadyConsumed => return GrantAlreadyConsumed,
        }
    }

    // C3 irreversibility: the tool's real class counts, never the proposer's estimate
    if p.estimated < policy.capability { return IrreversibilityUnderestimated; }
    match policy.capability {
        Capability::I2 if !c.mandate => return I2RequiresMandate,
        Capability::I3 if !c.mandate => return I3RequiresMandate,
        Capability::I0 | Capability::I1 | Capability::I2 | Capability::I3 => {}
    }

    // C4 provenance
    for (i, claim) in (0u32..).zip(claims) {
        if claim.source.chars().all(is_js_space) { return MissingSource(i); }
        if claim.external_evidence {
            let Some(as_of) = claim.as_of.filter(|t| !t.is_empty()) else { return EvidenceWithoutTimestamp(i) };
            let Some(t) = parse_utc_ms(as_of) else { return StaleEvidence(i) };
            let age = c.now_ms - t as f64;
            if !(0.0..=STALE_EVIDENCE_MS).contains(&age) { return StaleEvidence(i); }
        }
    }

    // C5 escalation reachability
    match c.radius {
        Radius::Unknown => return RadiusUnknown,
        Radius::Omitted => {}
        Radius::Known(r) => {
            if !(0.0..=MAX_SAFE_INTEGER).contains(&r) || r.fract() != 0.0 { return RadiusInvalid; }
            if r >= HIGH_RADIUS { return RadiusHigh; }
        }
    }
    if policy.risk == Risk::High { return HighRisk; }
    Allowed
}

#[cfg(test)]
mod tests {
    use super::*;
    const POLICY: Policy = Policy { allowed: true, needs_human: false, minimum_mode: Mode::ObserveOnly, capability: Capability::I0, risk: Risk::None };
    const CTX: Context = Context { degraded: false, policy: Some(POLICY), mode: Mode::ObserveOnly, grant: Grant::NotPresented, mandate: false, now_ms: 1.8e12, radius: Radius::Omitted };
    const OK: Claim = Claim { external_evidence: false, source: "s", as_of: None };
    const P: Proposal = Proposal { target: "root:/README.md", estimated: Capability::I0 };

    #[test]
    fn order_is_fixed_and_the_first_objection_wins() {
        // everything is wrong at once; removing one objection after another reveals the next, C1 -> C5
        let bad = Policy { allowed: false, needs_human: true, minimum_mode: Mode::Draft, capability: Capability::I2, risk: Risk::High };
        let mut c = Context { degraded: true, policy: None, radius: Radius::Known(-1.0), ..CTX };
        let mut p = Proposal { target: "root:/src/server.ts", estimated: Capability::I0 };
        let blank = [Claim { source: " \u{feff}", ..OK }];
        let go = |p: &Proposal, c: &Context, cl: &[Claim<'static>]| evaluate(p, cl.iter().copied(), c);
        assert_eq!(go(&p, &c, &blank), Decision::BackendDegraded); c.degraded = false;
        assert_eq!(go(&p, &c, &blank), Decision::UnknownTool); c.policy = Some(bad);
        assert_eq!(go(&p, &c, &blank), Decision::ToolNotAllowed); c.policy = Some(Policy { allowed: true, ..bad });
        assert_eq!(go(&p, &c, &blank), Decision::ProtectedTarget); p.target = "root:/README.md";
        assert_eq!(go(&p, &c, &blank), Decision::ModeBelowMinimum); c.mode = Mode::Draft;
        assert_eq!(go(&p, &c, &blank), Decision::HumanApprovalRequired); c.grant = Grant::Valid;
        assert_eq!(go(&p, &c, &blank), Decision::IrreversibilityUnderestimated); p.estimated = Capability::I2;
        assert_eq!(go(&p, &c, &blank), Decision::I2RequiresMandate); c.mandate = true;
        assert_eq!(go(&p, &c, &blank), Decision::MissingSource(0));
        assert_eq!(go(&p, &c, &[OK]), Decision::RadiusInvalid); c.radius = Radius::Unknown;
        assert_eq!(go(&p, &c, &[OK]), Decision::RadiusUnknown); c.radius = Radius::Known(1000.0);
        assert_eq!(go(&p, &c, &[OK]), Decision::RadiusHigh); c.radius = Radius::Known(999.0);
        assert_eq!(go(&p, &c, &[OK]), Decision::HighRisk);
    }
    #[test]
    fn a_nan_clock_or_radius_never_allows() {
        let ext = Claim { external_evidence: true, source: "s", as_of: Some("2027-01-15T08:00:00Z") };
        assert_eq!(evaluate(&P, [ext].into_iter(), &CTX), Decision::Allowed);
        assert_eq!(evaluate(&P, [ext].into_iter(), &Context { now_ms: f64::NAN, ..CTX }), Decision::StaleEvidence(0));
        assert_eq!(evaluate(&P, [OK].into_iter(), &Context { radius: Radius::Known(f64::NAN), ..CTX }), Decision::RadiusInvalid);
    }
}
