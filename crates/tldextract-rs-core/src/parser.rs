use std::borrow::Cow;
use std::net::Ipv6Addr;

const IDN_DOTS: [char; 3] = ['\u{3002}', '\u{ff0e}', '\u{ff61}'];
const ALL_DOTS: [char; 4] = ['.', '\u{3002}', '\u{ff0e}', '\u{ff61}'];

#[inline]
fn is_scheme_char(b: u8) -> bool {
    b.is_ascii_alphanumeric() || matches!(b, b'+' | b'-' | b'.')
}

/// Strips a leading `scheme://` or `//` from a URL if present.
#[inline]
fn schemeless_url(url: &str) -> &str {
    if let Some(rest) = url.strip_prefix("//") {
        return rest;
    }
    if let Some(idx) = url.find("//") {
        if idx >= 2 && url.as_bytes()[idx - 1] == b':' {
            let scheme = &url[..idx - 1];
            if scheme.bytes().all(is_scheme_char) {
                return &url[idx + 2..];
            }
        }
    }
    url
}

/// Extracts the host (or `[ipv6]`) from an authority string (`[userinfo@]host[:port]`).
#[inline]
pub fn host_from_authority(authority: &str) -> &str {
    let host_port = authority
        .rsplit_once('@')
        .map_or(authority, |(_, after)| after);

    if host_port.starts_with('[') {
        if let Some(end) = host_port.find(']') {
            return &host_port[..=end];
        }
    }

    let host = host_port
        .split_once(':')
        .map_or(host_port, |(before, _)| before);
    host.trim().trim_end_matches(ALL_DOTS)
}

/// Leniently extracts the network location (host, or `[ipv6]`) from a URL or hostname string,
/// matching `tldextract`'s `lenient_netloc` behavior.
#[inline]
pub fn lenient_netloc(url: &str) -> &str {
    let schemeless = schemeless_url(url);
    let before_slash = schemeless
        .split_once('/')
        .map_or(schemeless, |(before, _)| before);
    let before_query = before_slash
        .split_once('?')
        .map_or(before_slash, |(before, _)| before);
    let authority = before_query
        .split_once('#')
        .map_or(before_query, |(before, _)| before);

    host_from_authority(authority)
}

/// Normalizes IDN dot separators (`\u{3002}`, `\u{ff0e}`, `\u{ff61}`) to ASCII `'.'`.
#[inline]
pub fn normalize_idn_dots(netloc: &str) -> Cow<'_, str> {
    if netloc.contains(IDN_DOTS) {
        let mut s = String::with_capacity(netloc.len());
        for ch in netloc.chars() {
            if matches!(ch, '\u{3002}' | '\u{ff0e}' | '\u{ff61}') {
                s.push('.');
            } else {
                s.push(ch);
            }
        }
        Cow::Owned(s)
    } else {
        Cow::Borrowed(netloc)
    }
}

/// Returns `true` if `inner` (without surrounding `[` and `]`) is a valid IPv6 address,
/// optionally with an RFC 6874 `%zone_id` suffix.
#[inline]
pub fn looks_like_ipv6(inner: &str) -> bool {
    let addr_part = match inner.split_once('%') {
        Some((addr, zone)) if !zone.is_empty() && !zone.contains('%') => addr,
        Some(_) => return false,
        None => inner,
    };
    addr_part.parse::<Ipv6Addr>().is_ok()
}

/// Returns `true` if `labels` represent a valid IPv4 address without leading zeros.
#[inline]
pub fn looks_like_ipv4_labels(labels: &[&str]) -> bool {
    if labels.len() != 4 {
        return false;
    }
    labels.iter().all(|label| {
        if label.is_empty() || label.len() > 3 {
            return false;
        }
        if label.len() > 1 && label.starts_with('0') {
            return false;
        }
        if !label.bytes().all(|b| b.is_ascii_digit()) {
            return false;
        }
        label.parse::<u8>().is_ok()
    })
}

/// Returns `true` if `s` is a valid IPv4 address without leading zeros.
#[inline]
pub fn looks_like_ipv4_str(s: &str) -> bool {
    let mut parts = s.split('.');
    let Some(a) = parts.next() else {
        return false;
    };
    let Some(b) = parts.next() else {
        return false;
    };
    let Some(c) = parts.next() else {
        return false;
    };
    let Some(d) = parts.next() else {
        return false;
    };
    if parts.next().is_some() {
        return false;
    }
    looks_like_ipv4_labels(&[a, b, c, d])
}

/// Decodes a single domain label for PSL trie matching:
/// - Pure lowercase ASCII without `xn--` prefix is borrowed with zero allocation.
/// - `xn--` punycode labels are decoded to lowercase Unicode via `idna`, falling back to ASCII lowercase.
/// - Non-ASCII labels are lowercased.
#[inline]
pub fn decode_label(raw_label: &str) -> Cow<'_, str> {
    if raw_label.is_ascii() {
        if raw_label.len() >= 4 && raw_label.as_bytes()[..4].eq_ignore_ascii_case(b"xn--") {
            let (unicode, res) = idna::domain_to_unicode(raw_label);
            if res.is_ok() {
                Cow::Owned(unicode)
            } else {
                Cow::Owned(raw_label.to_ascii_lowercase())
            }
        } else if raw_label.bytes().any(|b| b.is_ascii_uppercase()) {
            Cow::Owned(raw_label.to_ascii_lowercase())
        } else {
            Cow::Borrowed(raw_label)
        }
    } else {
        Cow::Owned(raw_label.to_lowercase())
    }
}
