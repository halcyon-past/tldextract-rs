use thiserror::Error;

/// Errors returned by `tldextract-rs-core` configuration or extraction helpers.
#[derive(Debug, Error)]
pub enum TldExtractError {
    /// An extra suffix provided to the extractor was invalid (e.g., empty).
    #[error("invalid extra suffix: {0}")]
    InvalidSuffix(String),

    /// Failed to read or parse a custom Public Suffix List file.
    #[error("failed to load Public Suffix List: {0}")]
    PslLoadError(String),
}
