#![forbid(unsafe_code)]
#![deny(clippy::all)]

//! PyO3 Python bindings for `tldextract-rs`.

use std::ffi::CString;
use std::path::{Path, PathBuf};
use std::sync::OnceLock;

use pyo3::exceptions::{PyTypeError, PyUserWarning, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyString, PyTuple};
use tldextract_rs_core::{ExtractResult as CoreExtractResult, TldExtractor as CoreTldExtractor};

static DEFAULT_EXTRACTOR: OnceLock<CoreTldExtractor> = OnceLock::new();

fn default_extractor() -> &'static CoreTldExtractor {
    DEFAULT_EXTRACTOR.get_or_init(CoreTldExtractor::new)
}

/// A URL's extracted subdomain, domain, public suffix, and registry suffix metadata.
#[pyclass(
    frozen,
    eq,
    ord,
    hash,
    name = "ExtractResult",
    module = "tldextract_rs"
)]
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct PyExtractResult {
    #[pyo3(get)]
    pub subdomain: String,
    #[pyo3(get)]
    pub domain: String,
    #[pyo3(get)]
    pub suffix: String,
    #[pyo3(get)]
    pub is_private: bool,
    #[pyo3(get)]
    pub registry_suffix: String,
}

impl From<CoreExtractResult> for PyExtractResult {
    fn from(res: CoreExtractResult) -> Self {
        Self {
            subdomain: res.subdomain,
            domain: res.domain,
            suffix: res.suffix,
            is_private: res.is_private,
            registry_suffix: res.registry_suffix,
        }
    }
}

impl PyExtractResult {
    fn as_core(&self) -> CoreExtractResult {
        CoreExtractResult {
            subdomain: self.subdomain.clone(),
            domain: self.domain.clone(),
            suffix: self.suffix.clone(),
            is_private: self.is_private,
            registry_suffix: self.registry_suffix.clone(),
        }
    }
}

#[pymethods]
impl PyExtractResult {
    #[classattr]
    #[allow(non_upper_case_globals)]
    const __match_args__: (
        &'static str,
        &'static str,
        &'static str,
        &'static str,
        &'static str,
    ) = (
        "subdomain",
        "domain",
        "suffix",
        "is_private",
        "registry_suffix",
    );

    #[new]
    #[pyo3(signature = (subdomain, domain, suffix, is_private=false, registry_suffix=None))]
    fn new(
        subdomain: String,
        domain: String,
        suffix: String,
        is_private: bool,
        registry_suffix: Option<String>,
    ) -> Self {
        let reg = registry_suffix.unwrap_or_else(|| {
            if is_private {
                String::new()
            } else {
                suffix.clone()
            }
        });
        Self {
            subdomain,
            domain,
            suffix,
            is_private,
            registry_suffix: reg,
        }
    }

    #[getter]
    fn fqdn(&self) -> String {
        self.as_core().fqdn()
    }

    #[getter]
    fn ipv4(&self) -> String {
        self.as_core().ipv4()
    }

    #[getter]
    fn ipv6(&self) -> String {
        self.as_core().ipv6()
    }

    #[getter]
    fn registered_domain(&self) -> String {
        self.as_core().registered_domain()
    }

    #[getter]
    fn top_domain_under_public_suffix(&self) -> String {
        self.as_core().top_domain_under_public_suffix()
    }

    #[getter]
    fn top_domain_under_registry_suffix(&self) -> String {
        self.as_core().top_domain_under_registry_suffix()
    }

    #[getter]
    fn reverse_domain_name(&self) -> String {
        self.as_core().reverse_domain_name()
    }

    fn __repr__(&self, py: Python<'_>) -> PyResult<String> {
        let sub_repr = PyString::new(py, &self.subdomain).repr()?;
        let dom_repr = PyString::new(py, &self.domain).repr()?;
        let suf_repr = PyString::new(py, &self.suffix).repr()?;
        let priv_repr = if self.is_private { "True" } else { "False" };
        Ok(format!(
            "ExtractResult(subdomain={}, domain={}, suffix={}, is_private={})",
            sub_repr, dom_repr, suf_repr, priv_repr
        ))
    }

    fn __iter__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let tuple = PyTuple::new(py, [&self.subdomain, &self.domain, &self.suffix])?;
        tuple.into_any().call_method0("__iter__")
    }

    fn __reduce__<'py>(&self, py: Python<'py>) -> PyResult<(Py<PyAny>, Bound<'py, PyTuple>)> {
        let cls = py.get_type::<Self>().into_any().unbind();
        let args = PyTuple::new(
            py,
            [
                self.subdomain.clone().into_pyobject(py)?.into_any(),
                self.domain.clone().into_pyobject(py)?.into_any(),
                self.suffix.clone().into_pyobject(py)?.into_any(),
                pyo3::types::PyBool::new(py, self.is_private)
                    .to_owned()
                    .into_any(),
                self.registry_suffix.clone().into_pyobject(py)?.into_any(),
            ],
        )?;
        Ok((cls, args))
    }
}

fn collect_strings(obj: &Bound<'_, PyAny>) -> PyResult<Vec<String>> {
    if obj.is_instance_of::<PyString>() || obj.is_instance_of::<PyBytes>() {
        return Err(PyTypeError::new_err(
            "expected an iterable of str, not a single str or bytes",
        ));
    }
    let iter = obj.try_iter()?;
    let mut out = Vec::new();
    for item in iter {
        out.push(item?.extract::<String>()?);
    }
    Ok(out)
}

/// Configurable, reusable URL/domain extractor backed by a compile-time static PSL trie.
#[pyclass(frozen, name = "TLDExtract", module = "tldextract_rs", subclass)]
#[derive(Debug, Clone)]
pub struct PyTldExtractor {
    inner: CoreTldExtractor,
    #[pyo3(get)]
    pub include_psl_private_domains: bool,
    #[pyo3(get)]
    pub fallback_to_snapshot: bool,
    #[pyo3(get)]
    pub extra_suffixes: Vec<String>,
}

fn resolve_local_psl_path(url: &str) -> Option<PathBuf> {
    if let Some(rest) = url.strip_prefix("file://") {
        let trimmed = rest.strip_prefix("localhost").unwrap_or(rest);
        #[cfg(windows)]
        let path_str = {
            let bytes = trimmed.as_bytes();
            if bytes.len() >= 3
                && bytes[0] == b'/'
                && bytes[1].is_ascii_alphabetic()
                && bytes[2] == b':'
            {
                &trimmed[1..]
            } else {
                trimmed
            }
        };
        #[cfg(not(windows))]
        let path_str = trimmed;
        return Some(PathBuf::from(path_str));
    }
    if !url.contains("://") {
        return Some(PathBuf::from(url));
    }
    None
}

fn emit_user_warning(py: Python<'_>, msg: &str) -> PyResult<()> {
    let sanitized = msg.replace('\0', " ");
    if let Ok(c_msg) = CString::new(sanitized) {
        PyErr::warn(py, &py.get_type::<PyUserWarning>(), c_msg.as_c_str(), 1)?;
    }
    Ok(())
}

#[pymethods]
impl PyTldExtractor {
    #[new]
    #[pyo3(signature = (
        cache_dir=None,
        suffix_list_urls=None,
        fallback_to_snapshot=true,
        include_psl_private_domains=false,
        extra_suffixes=None,
        cache_fetch_timeout=None
    ))]
    fn new(
        py: Python<'_>,
        cache_dir: Option<Bound<'_, PyAny>>,
        suffix_list_urls: Option<Bound<'_, PyAny>>,
        fallback_to_snapshot: bool,
        include_psl_private_domains: bool,
        extra_suffixes: Option<Bound<'_, PyAny>>,
        cache_fetch_timeout: Option<Bound<'_, PyAny>>,
    ) -> PyResult<Self> {
        let _ = cache_fetch_timeout;

        let has_cache_dir = match cache_dir {
            Some(ref obj) if !obj.is_none() => obj.is_truthy()?,
            _ => false,
        };
        let suffix_urls: Vec<String> = match suffix_list_urls {
            Some(ref obj) if !obj.is_none() => collect_strings(obj)?
                .into_iter()
                .map(|u| u.trim().to_string())
                .filter(|u| !u.is_empty())
                .collect(),
            _ => Vec::new(),
        };
        let has_suffix_urls = !suffix_urls.is_empty();

        if !(has_suffix_urls || has_cache_dir || fallback_to_snapshot) {
            return Err(PyValueError::new_err(
                "The arguments you have provided disable all ways for tldextract to obtain the Public Suffix List. \
                 Provide a suffix_list_urls, cache_dir, or set fallback_to_snapshot=True.",
            ));
        }

        let extra_vec: Vec<String> = match extra_suffixes {
            Some(ref obj) if !obj.is_none() => collect_strings(obj)?,
            _ => Vec::new(),
        };

        let mut loaded_inner: Option<CoreTldExtractor> = None;
        let mut last_local_err: Option<String> = None;
        let mut saw_remote_url = false;

        for url in &suffix_urls {
            if let Some(path) = resolve_local_psl_path(url) {
                match CoreTldExtractor::with_custom_psl_file(
                    include_psl_private_domains,
                    &extra_vec,
                    Path::new(&path),
                ) {
                    Ok(ext) => {
                        loaded_inner = Some(ext);
                        break;
                    }
                    Err(err) => {
                        last_local_err = Some(err.to_string());
                    }
                }
            } else {
                saw_remote_url = true;
            }
        }

        let inner = if let Some(ext) = loaded_inner {
            ext
        } else {
            if let Some(err_msg) = last_local_err {
                if !fallback_to_snapshot {
                    return Err(PyValueError::new_err(err_msg));
                }
                emit_user_warning(
                    py,
                    &format!(
                        "Failed to load local Public Suffix List ({err_msg}); falling back to bundled static snapshot."
                    ),
                )?;
            } else if saw_remote_url {
                emit_user_warning(
                    py,
                    "tldextract-rs is offline-by-default and does not fetch remote suffix_list_urls over HTTP(S); \
                     using the bundled static PSL snapshot (pass a local file:// URL or extra_suffixes to customize).",
                )?;
            }
            CoreTldExtractor::with_options(include_psl_private_domains, &extra_vec)
                .map_err(|err| PyValueError::new_err(err.to_string()))?
        };

        Ok(Self {
            inner,
            include_psl_private_domains,
            fallback_to_snapshot,
            extra_suffixes: extra_vec,
        })
    }

    #[pyo3(signature = (url, include_psl_private_domains=None, session=None))]
    fn __call__(
        &self,
        url: &str,
        include_psl_private_domains: Option<bool>,
        session: Option<Bound<'_, PyAny>>,
    ) -> PyExtractResult {
        let _ = session;
        self.inner.extract(url, include_psl_private_domains).into()
    }

    #[pyo3(signature = (url, include_psl_private_domains=None))]
    fn extract_str(&self, url: &str, include_psl_private_domains: Option<bool>) -> PyExtractResult {
        self.inner.extract(url, include_psl_private_domains).into()
    }

    #[pyo3(signature = (url, include_psl_private_domains=None, session=None))]
    fn extract_urllib(
        &self,
        url: &Bound<'_, PyAny>,
        include_psl_private_domains: Option<bool>,
        session: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<PyExtractResult> {
        let _ = session;
        let netloc: String = url.getattr("netloc")?.extract()?;
        Ok(self
            .inner
            .extract_authority(&netloc, include_psl_private_domains)
            .into())
    }

    #[pyo3(signature = (urls, include_psl_private_domains=None))]
    fn extract_many(
        &self,
        py: Python<'_>,
        urls: Bound<'_, PyAny>,
        include_psl_private_domains: Option<bool>,
    ) -> PyResult<Vec<PyExtractResult>> {
        let owned = collect_strings(&urls)?;
        let results = py.allow_threads(|| {
            let refs: Vec<&str> = owned.iter().map(String::as_str).collect();
            self.inner.extract_many(&refs, include_psl_private_domains)
        });
        Ok(results.into_iter().map(PyExtractResult::from).collect())
    }

    #[pyo3(signature = (urls, include_psl_private_domains=None))]
    fn extract_domains_many(
        &self,
        py: Python<'_>,
        urls: Bound<'_, PyAny>,
        include_psl_private_domains: Option<bool>,
    ) -> PyResult<Vec<String>> {
        let owned = collect_strings(&urls)?;
        let results = py.allow_threads(|| {
            let refs: Vec<&str> = owned.iter().map(String::as_str).collect();
            self.inner
                .extract_domains_many(&refs, include_psl_private_domains)
        });
        Ok(results)
    }

    #[pyo3(signature = (fetch_now=false, session=None))]
    fn update(&self, fetch_now: bool, session: Option<Bound<'_, PyAny>>) {
        let _ = (fetch_now, session);
    }

    #[getter]
    fn tlds(&self) -> Vec<String> {
        self.inner.tlds(None)
    }
}

/// Extract subdomain, domain, and suffix from `url` using the default global extractor.
#[pyfunction]
#[pyo3(signature = (url, include_psl_private_domains=None))]
fn extract(url: &str, include_psl_private_domains: Option<bool>) -> PyExtractResult {
    default_extractor()
        .extract(url, include_psl_private_domains)
        .into()
}

/// Batch-extract a sequence of URLs in parallel across all CPU cores with the Python GIL released.
#[pyfunction]
#[pyo3(signature = (urls, include_psl_private_domains=None))]
fn extract_many(
    py: Python<'_>,
    urls: Bound<'_, PyAny>,
    include_psl_private_domains: Option<bool>,
) -> PyResult<Vec<PyExtractResult>> {
    let owned = collect_strings(&urls)?;
    let extractor = default_extractor();
    let results = py.allow_threads(|| {
        let refs: Vec<&str> = owned.iter().map(String::as_str).collect();
        extractor.extract_many(&refs, include_psl_private_domains)
    });
    Ok(results.into_iter().map(PyExtractResult::from).collect())
}

/// Zero-object fast path returning `registered_domain` strings for each URL with the Python GIL released.
#[pyfunction]
#[pyo3(signature = (urls, include_psl_private_domains=None))]
fn extract_domains_many(
    py: Python<'_>,
    urls: Bound<'_, PyAny>,
    include_psl_private_domains: Option<bool>,
) -> PyResult<Vec<String>> {
    let owned = collect_strings(&urls)?;
    let extractor = default_extractor();
    let results = py.allow_threads(|| {
        let refs: Vec<&str> = owned.iter().map(String::as_str).collect();
        extractor.extract_domains_many(&refs, include_psl_private_domains)
    });
    Ok(results)
}

#[pymodule]
fn _tldextract_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<PyExtractResult>()?;
    m.add_class::<PyTldExtractor>()?;
    m.add_function(wrap_pyfunction!(extract, m)?)?;
    m.add_function(wrap_pyfunction!(extract_many, m)?)?;
    m.add_function(wrap_pyfunction!(extract_domains_many, m)?)?;
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}
