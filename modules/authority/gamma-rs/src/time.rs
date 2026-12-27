//! Timestamps in exactly the form the proposal schema admits (zod `string().datetime()`): `YYYY-MM-DDTHH:MM[:SS[.fraction]]Z`.
//! Anything else is None. JavaScript's `Date.parse` guesses at other forms; a gate must not.

pub fn parse_utc_ms(s: &str) -> Option<i64> {
    let b = s.as_bytes();
    let num = |from: usize, len: usize| -> Option<i64> {
        b.get(from..from + len)?.iter().try_fold(0i64, |n, c| c.is_ascii_digit().then(|| n * 10 + i64::from(c - b'0')))
    };
    let is = |i: usize, c: u8| b.get(i) == Some(&c);
    let (y, mo, d, h, mi) = (num(0, 4)?, num(5, 2)?, num(8, 2)?, num(11, 2)?, num(14, 2)?);
    if !(is(4, b'-') && is(7, b'-') && is(10, b'T') && is(13, b':')) { return None; }
    let leap = y % 4 == 0 && (y % 100 != 0 || y % 400 == 0);
    let days = match mo { 1 | 3 | 5 | 7 | 8 | 10 | 12 => 31, 4 | 6 | 9 | 11 => 30, 2 => 28 + i64::from(leap), _ => return None };
    if !(1..=days).contains(&d) || h > 23 || mi > 59 { return None; }
    let (mut sec, mut ms, mut i) = (0, 0, 16);
    if is(i, b':') {
        sec = num(17, 2).filter(|s| *s <= 59)?;
        i = 19;
        if is(i, b'.') {
            let digits = b[i + 1..].iter().take_while(|c| c.is_ascii_digit()).count();
            if digits == 0 { return None; }
            ms = v8_milliseconds(&b[i + 1..i + 1 + digits]);
            i += 1 + digits;
        }
    }
    if !is(i, b'Z') || b.len() != i + 1 { return None; }
    // days since 1970-01-01 (Howard Hinnant, days_from_civil)
    let y = if mo <= 2 { y - 1 } else { y };
    let era = y.div_euclid(400);
    let yoe = y - era * 400;
    let doy = (153 * ((mo + 9) % 12) + 2) / 5 + d - 1;
    let day = era * 146_097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719_468;
    Some((((day * 24 + h) * 60 + mi) * 60 + sec) * 1000 + ms)
}

/// Milliseconds from the digits after the point, exactly as V8 (Node 22) reads them.
/// Up to 9 digits this is plain truncation. From 10 digits on V8 drops leading zeros but still divides as if there were 9 digits,
/// so `.0001111111` becomes 1 ms instead of 0. The error stays below one second. It is kept on purpose: this port changes nothing.
fn v8_milliseconds(digits: &[u8]) -> i64 {
    let zeros = digits.iter().take_while(|c| **c == b'0').count();
    let n = digits[zeros..].iter().take(9).fold(0i64, |n, c| n * 10 + i64::from(c - b'0'));
    match digits.len() {
        1 => n * 100,
        2 => n * 10,
        len => n / 10i64.pow(len.min(9) as u32 - 3),
    }
}

#[cfg(test)]
mod tests {
    use super::parse_utc_ms as p;
    #[test]
    fn known_values_and_refusals() {
        assert_eq!(p("1970-01-01T00:00Z"), Some(0));
        assert_eq!(p("2027-01-15T08:00:00.1239Z"), Some(1_800_000_000_123));
        assert_eq!(p("0000-02-29T00:00:00Z"), Some(-62_162_121_600_000));
        for (f, ms) in [("5", 500), ("05", 50), ("0009", 0), ("123999999", 123), ("0001111111", 1), ("0000000001", 0)] { assert_eq!(p(&format!("1970-01-01T00:00:00.{f}Z")), Some(ms), "{f}"); }
        for s in ["", "2026-02-29T00:00Z", "2026-01-01", "2026-01-01T24:00Z", "2026-01-01T00:00:00.Z", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00Zx", "2026-01-01t00:00Z", "2026-00-01T00:00Z", "２026-01-01T00:00Z"] { assert_eq!(p(s), None, "{s}"); }
    }
}
