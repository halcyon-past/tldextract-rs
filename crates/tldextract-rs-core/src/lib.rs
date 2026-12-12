#![forbid(unsafe_code)]
#![deny(clippy::all)]
#![warn(missing_docs)]

//! Pure-Rust, zero-copy-trie URL/domain extraction library compatible with Python's `tldextract`.
//!
//! # Quick Start
//!
//! ```
//! use tldextract_rs_core::TldExtractor;
//!
//! let extractor = TldExtractor::new();
//! let res = extractor.extract("https://forums.news.bbc.co.uk/article/123", None);
//!
//! assert_eq!(res.subdomain, "forums.news");
//! assert_eq!(res.domain, "bbc");
//! assert_eq!(res.suffix, "co.uk");
//! assert_eq!(res.registered_domain(), "bbc.co.uk");
//! assert_eq!(res.fqdn(), "forums.news.bbc.co.uk");
//! ```
//!
//! # Batch Extraction & Custom Suffixes
//!
//! ```
//! use tldextract_rs_core::TldExtractor;
//!
//! # fn main() -> Result<(), tldextract_rs_core::TldExtractError> {
//! let extractor = TldExtractor::builder()
//!     .include_private(true)
//!     .extra_suffixes(["internal"])
//!     .build()?;
//!
//! let domains = extractor.extract_domains_many(
//!     &[
//!         "https://docs.rs/tldextract-rs-core",
//!         "https://service.internal:8080/health",
//!         "http://127.0.0.1:3000",
//!     ],
//!     None,
//! );
//! assert_eq!(domains, vec!["docs.rs", "service.internal", ""]);
//! # Ok(())
//! # }
//! ```

/// Error types for `tldextract-rs-core`.
pub mod error;
mod parser;
mod trie;

use std::fs;
use std::path::Path;

use rayon::prelude::*;

pub use error::TldExtractError;
use parser::{
    host_from_authority, lenient_netloc, looks_like_ipv4_labels, looks_like_ipv4_str,
    looks_like_ipv6, normalize_idn_dots,
};
use trie::{collect_static_tlds, match_static_trie, DynamicPslTrie, ExtraTrie};

/// A URL's extracted subdomain, domain, public suffix, and registry suffix metadata.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct ExtractResult {
    /// All subdomains beneath the registered domain, or empty if none.
    pub subdomain: String,
    /// The topmost domain under the suffix, or a bare hostname/IP when `suffix` is empty.
    pub domain: String,
    /// The public (or private, when enabled) suffix, or empty if none matched.
    pub suffix: String,
    /// Whether `suffix` matched a rule in the PSL private domains section.
    pub is_private: bool,
    /// The ICANN/registry suffix ignoring private domains.
    pub registry_suffix: String,
}

impl ExtractResult {
    /// Returns the Fully Qualified Domain Name (FQDN) if there is a proper `domain` and `suffix`
    /// (or a private suffix), or else an empty string.
    #[must_use]
    pub fn fqdn(&self) -> String {
        if !self.suffix.is_empty() && (!self.domain.is_empty() || self.is_private) {
            let mut parts = Vec::with_capacity(3);
            if !self.subdomain.is_empty() {
                parts.push(self.subdomain.as_str());
            }
            if !self.domain.is_empty() {
                parts.push(self.domain.as_str());
            }
            parts.push(self.suffix.as_str());
            parts.join(".")
        } else {
            String::new()
        }
    }

    /// Returns `domain` and `suffix` joined with a dot if both are non-empty, or else an empty string.
    #[must_use]
    pub fn top_domain_under_public_suffix(&self) -> String {
        if !self.suffix.is_empty() && !self.domain.is_empty() {
            format!("{}.{}", self.domain, self.suffix)
        } else {
            String::new()
        }
    }

    /// Alias for [`ExtractResult::top_domain_under_public_suffix`].
    #[must_use]
    pub fn registered_domain(&self) -> String {
        self.top_domain_under_public_suffix()
    }

    /// Returns the rightmost domain label and `registry_suffix` joined with a dot if available,
    /// or else an empty string.
    #[must_use]
    pub fn top_domain_under_registry_suffix(&self) -> String {
        let top = self.top_domain_under_public_suffix();
        if top.is_empty() || !self.is_private {
            return top;
        }
        if self.registry_suffix.is_empty() {
            return String::new();
        }
        let num_labels = self.registry_suffix.bytes().filter(|&b| b == b'.').count() + 2;
        let parts: Vec<&str> = top.split('.').collect();
        if parts.len() <= num_labels {
            top
        } else {
            parts[parts.len() - num_labels..].join(".")
        }
    }

    /// Returns the domain name in Reverse Domain Name Notation.
    #[must_use]
    pub fn reverse_domain_name(&self) -> String {
        let mut stack = Vec::new();
        if !self.suffix.is_empty() {
            stack.push(self.suffix.as_str());
        }
        if !self.domain.is_empty() {
            stack.push(self.domain.as_str());
        }
        if !self.subdomain.is_empty() {
            stack.extend(self.subdomain.split('.').rev());
        }
        stack.join(".")
    }

    /// Returns the IPv4 address if the extracted result represents an IPv4 address, or else an empty string.
    #[must_use]
    pub fn ipv4(&self) -> String {
        if !self.domain.is_empty()
            && self.suffix.is_empty()
            && self.subdomain.is_empty()
            && looks_like_ipv4_str(&self.domain)
        {
            self.domain.clone()
        } else {
            String::new()
        }
    }

    /// Returns the unbracketed IPv6 address if the extracted result represents an IPv6 address,
    /// or else an empty string.
    #[must_use]
    pub fn ipv6(&self) -> String {
        if self.domain.len() >= 4
            && self.domain.starts_with('[')
            && self.domain.ends_with(']')
            && self.suffix.is_empty()
            && self.subdomain.is_empty()
        {
            let inner = &self.domain[1..self.domain.len() - 1];
            if looks_like_ipv6(inner) {
                return inner.to_string();
            }
        }
        String::new()
    }
}

/// Builder for configuring a [`TldExtractor`].
#[derive(Debug, Clone, Default)]
pub struct TldExtractorBuilder {
    include_private: bool,
    extra_suffixes: Vec<String>,
}

impl TldExtractorBuilder {
    /// Sets whether PSL private domains are treated as suffixes by default.
    #[must_use]
    pub fn include_private(mut self, include: bool) -> Self {
        self.include_private = include;
        self
    }

    /// Adds extra public suffixes to recognize in addition to the compiled PSL.
    #[must_use]
    pub fn extra_suffixes<I, S>(mut self, suffixes: I) -> Self
    where
        I: IntoIterator<Item = S>,
        S: Into<String>,
    {
        self.extra_suffixes
            .extend(suffixes.into_iter().map(Into::into));
        self
    }

    /// Builds the [`TldExtractor`].
    pub fn build(self) -> Result<TldExtractor, TldExtractError> {
        TldExtractor::with_options(self.include_private, &self.extra_suffixes)
    }
}

/// High-performance domain/suffix extractor backed by a compile-time static PSL trie.
#[derive(Debug, Clone)]
pub struct TldExtractor {
    include_private: bool,
    extra_trie: Option<ExtraTrie>,
    custom_psl: Option<DynamicPslTrie>,
}

impl Default for TldExtractor {
    fn default() -> Self {
        Self::new()
    }
}

impl TldExtractor {
    /// Creates a new [`TldExtractor`] using the compiled PSL with `include_private = false`
    /// and no extra suffixes.
    #[must_use]
    pub fn new() -> Self {
        Self {
            include_private: false,
            extra_trie: None,
            custom_psl: None,
        }
    }

    /// Returns a [`TldExtractorBuilder`] for custom configuration.
    #[must_use]
    pub fn builder() -> TldExtractorBuilder {
        TldExtractorBuilder::default()
    }

    /// Creates a [`TldExtractor`] with explicit `include_private` and `extra_suffixes`.
    pub fn with_options(
        include_private: bool,
        extra_suffixes: &[String],
    ) -> Result<Self, TldExtractError> {
        let extra_trie = if extra_suffixes.is_empty() {
            None
        } else {
            Some(ExtraTrie::from_suffixes(extra_suffixes)?)
        };
        Ok(Self {
            include_private,
            extra_trie,
            custom_psl: None,
        })
    }

    /// Creates a [`TldExtractor`] backed by a custom PSL `.dat` string instead of the
    /// bundled static snapshot.
    pub fn with_custom_psl_str(
        include_private: bool,
        extra_suffixes: &[String],
        psl_content: &str,
    ) -> Result<Self, TldExtractError> {
        let custom_psl = DynamicPslTrie::from_psl_str(psl_content)?;
        let extra_trie = if extra_suffixes.is_empty() {
            None
        } else {
            Some(ExtraTrie::from_suffixes(extra_suffixes)?)
        };
        Ok(Self {
            include_private,
            extra_trie,
            custom_psl: Some(custom_psl),
        })
    }

    /// Creates a [`TldExtractor`] backed by a local PSL `.dat` file instead of the
    /// bundled static snapshot.
    pub fn with_custom_psl_file(
        include_private: bool,
        extra_suffixes: &[String],
        path: &Path,
    ) -> Result<Self, TldExtractError> {
        let content = fs::read_to_string(path)
            .map_err(|err| TldExtractError::PslLoadError(format!("{}: {err}", path.display())))?;
        Self::with_custom_psl_str(include_private, extra_suffixes, &content)
    }

    /// Extracts subdomain, domain, and suffix components from `url`.
    ///
    /// If `include_private` is `Some(val)`, it overrides the extractor's default setting.
    #[must_use]
    pub fn extract(&self, url: &str, include_private: Option<bool>) -> ExtractResult {
        self.extract_netloc(lenient_netloc(url), include_private)
    }

    /// Extracts subdomain, domain, and suffix components from a URL authority
    /// (`[userinfo@]host[:port]`), e.g. `urllib.parse.ParseResult.netloc`.
    ///
    /// If `include_private` is `Some(val)`, it overrides the extractor's default setting.
    #[must_use]
    pub fn extract_authority(
        &self,
        authority: &str,
        include_private: Option<bool>,
    ) -> ExtractResult {
        self.extract_netloc(host_from_authority(authority), include_private)
    }

    /// Extracts subdomain, domain, and suffix components from an already-isolated `raw_netloc`.
    #[must_use]
    pub fn extract_netloc(&self, raw_netloc: &str, include_private: Option<bool>) -> ExtractResult {
        let use_private = include_private.unwrap_or(self.include_private);
        if raw_netloc.is_empty() {
            return ExtractResult {
                subdomain: String::new(),
                domain: String::new(),
                suffix: String::new(),
                is_private: false,
                registry_suffix: String::new(),
            };
        }

        let netloc = normalize_idn_dots(raw_netloc);
        if netloc.starts_with('[') && netloc.ends_with(']') {
            let inner = &netloc[1..netloc.len() - 1];
            if looks_like_ipv6(inner) {
                return ExtractResult {
                    subdomain: String::new(),
                    domain: netloc.into_owned(),
                    suffix: String::new(),
                    is_private: false,
                    registry_suffix: String::new(),
                };
            }
        }

        let labels: Vec<&str> = netloc.split('.').collect();
        let (suffix_len, is_private) = self.match_suffix(&labels, use_private);

        if suffix_len == 0 {
            if looks_like_ipv4_labels(&labels) {
                return ExtractResult {
                    subdomain: String::new(),
                    domain: netloc.into_owned(),
                    suffix: String::new(),
                    is_private: false,
                    registry_suffix: String::new(),
                };
            }
            let len = labels.len();
            let subdomain = if len > 1 {
                labels[..len - 1].join(".")
            } else {
                String::new()
            };
            let domain = labels[len - 1].to_string();
            return ExtractResult {
                subdomain,
                domain,
                suffix: String::new(),
                is_private: false,
                registry_suffix: String::new(),
            };
        }

        let split_at = labels.len() - suffix_len;
        let suffix = labels[split_at..].join(".");
        let domain = if split_at >= 1 {
            labels[split_at - 1].to_string()
        } else {
            String::new()
        };
        let subdomain = if split_at >= 2 {
            labels[..split_at - 1].join(".")
        } else {
            String::new()
        };

        let registry_suffix = if is_private {
            let (reg_len, _) = self.match_suffix(&labels, false);
            if reg_len > 0 {
                labels[labels.len() - reg_len..].join(".")
            } else {
                String::new()
            }
        } else {
            suffix.clone()
        };

        ExtractResult {
            subdomain,
            domain,
            suffix,
            is_private,
            registry_suffix,
        }
    }

    /// Extracts results for a slice of URLs in parallel using Rayon.
    #[must_use]
    pub fn extract_many(&self, urls: &[&str], include_private: Option<bool>) -> Vec<ExtractResult> {
        urls.par_iter()
            .map(|url| self.extract(url, include_private))
            .collect()
    }

    /// Extracts `top_domain_under_public_suffix` strings for a slice of URLs in parallel using Rayon.
    #[must_use]
    pub fn extract_domains_many(
        &self,
        urls: &[&str],
        include_private: Option<bool>,
    ) -> Vec<String> {
        let use_private = include_private.unwrap_or(self.include_private);
        urls.par_iter()
            .map(|url| self.extract_domain_fast(url, use_private))
            .collect()
    }

    /// Returns all suffix rules known to this extractor.
    #[must_use]
    pub fn tlds(&self, include_private: Option<bool>) -> Vec<String> {
        let use_private = include_private.unwrap_or(self.include_private);
        let mut out = match &self.custom_psl {
            Some(custom) => custom.collect_tlds(use_private),
            None => collect_static_tlds(use_private),
        };
        if let Some(extra) = &self.extra_trie {
            extra.collect_tlds(&mut out);
        }
        out
    }

    #[inline]
    fn match_suffix(&self, labels: &[&str], include_private: bool) -> (usize, bool) {
        let (base_len, base_priv) = match &self.custom_psl {
            Some(custom) => custom.match_labels(labels, include_private),
            None => match_static_trie(labels, include_private),
        };
        if let Some(extra) = &self.extra_trie {
            let extra_len = extra.match_labels(labels);
            if extra_len > base_len || (extra_len == base_len && extra_len > 0 && base_priv) {
                return (extra_len, false);
            }
        }
        (base_len, base_priv)
    }

    #[inline]
    fn extract_domain_fast(&self, url: &str, use_private: bool) -> String {
        let raw_netloc = lenient_netloc(url);
        if raw_netloc.is_empty() {
            return String::new();
        }
        let netloc = normalize_idn_dots(raw_netloc);
        if netloc.starts_with('[') && netloc.ends_with(']') {
            let inner = &netloc[1..netloc.len() - 1];
            if looks_like_ipv6(inner) {
                return String::new();
            }
        }
        let labels: Vec<&str> = netloc.split('.').collect();
        let (suffix_len, _) = self.match_suffix(&labels, use_private);
        if suffix_len == 0 || suffix_len >= labels.len() {
            return String::new();
        }
        let domain_idx = labels.len() - suffix_len - 1;
        if labels[domain_idx].is_empty() {
            return String::new();
        }
        labels[domain_idx..].join(".")
    }
}
