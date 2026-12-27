//! Is the proposal aimed at the governance control plane? Mirrors `isProtectedTarget`, `splitVirtualPath` and `isProtectedDevPath`.

/// Same list as PROTECTED_DEV_PREFIXES in connector/pathGuard.js; the parity run compares both lists.
pub const PROTECTED: [&str; 16] = [
    ".git/", "config/", "scripts/", "src/audit/", "src/config/", "src/connector/", "src/policy/", "src/governance/", "src/srm/",
    "src/schema/audit.ts", "src/server.ts", "package.json", "package-lock.json", "tsconfig.json", ".env", ".gitignore",
];

enum Split<'a> { NotAPath, Traversal, Path(&'a str) }

/// `root-id:/relative/path`
fn split(v: &str) -> Split<'_> {
    if v.contains(['\0', '\\']) { return Split::NotAPath; }
    let Some((root, rest)) = v.split_once(':') else { return Split::NotAPath };
    let r = root.as_bytes();
    let id = (1..=64).contains(&r.len()) && r[0].is_ascii_alphabetic() && r.iter().all(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'-'));
    let Some(rel) = rest.strip_prefix('/').filter(|_| id) else { return Split::NotAPath };
    // `.` in the original pattern does not match line ends, so such a target is not a path at all
    if rel.contains(['\n', '\r', '\u{2028}', '\u{2029}']) { return Split::NotAPath; }
    if rel.starts_with('/') || rel.split('/').any(|s| s == "..") { return Split::Traversal; }
    Split::Path(rel)
}

/// Matches `posix.normalize(rel) == entry without its slash || starts with entry`, without building the string.
/// Normalising a relative path without `..` only drops empty and `.` segments and keeps one trailing slash.
fn is_protected(rel: &str) -> bool {
    let segs = || rel.split('/').filter(|s| !s.is_empty() && *s != ".");
    PROTECTED.iter().any(|entry| {
        let (path, dir) = entry.strip_suffix('/').map_or((*entry, false), |p| (p, true));
        let mut have = segs();
        let mut want = path.split('/').peekable();
        while let Some(w) = want.next() {
            let Some(h) = have.next() else { return false };
            let last = want.peek().is_none();
            // files are matched as plain prefixes ("package.json.bak" is protected as well), directories by whole name
            if last && !dir { return h.starts_with(w); }
            if h != w { return false; }
        }
        true // "config", "config/" and "config/x" alike
    })
}

pub fn is_protected_target(target: &str) -> bool {
    match split(target) {
        Split::NotAPath => false, // e.g. a test id: never was a virtual path
        Split::Traversal => true, // looks like one and tries to leave its root
        Split::Path(rel) => is_protected(rel),
    }
}

#[cfg(test)]
mod tests {
    use super::is_protected_target as t;
    #[test]
    fn protected_and_free_targets() {
        for p in ["r:/config", "r:/config/", "r:/config/x", "r:/./src//governance/gamma.ts", "R:/package.json.bak", "r:/.env.local", "r://etc", "r:/a/../b", "r:/..", "r:/src/server.tsx"] { assert!(t(p), "{p}"); }
        for p in ["unit-tests", "r:/", "r:/configx", "r:/src/govern", "r:/Config/x", "r:/a/config/x", "1r:/config", "r:config", "r:/config\n", "r:/config\\x", "mailbox:/message", "r:/...", "\u{212a}:/config"] { assert!(!t(p), "{p}"); }
    }
}
