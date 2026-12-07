"""Hypothesis differential fuzzing comparing tldextract_rs against upstream tldextract."""

from __future__ import annotations

import pytest
import tldextract

hypothesis = pytest.importorskip("hypothesis")
given = hypothesis.given
settings = hypothesis.settings
st = hypothesis.strategies

import tldextract_rs  # noqa: E402

_UPSTREAM_PUBLIC = tldextract.TLDExtract(
    suffix_list_urls=(),
    fallback_to_snapshot=True,
    include_psl_private_domains=False,
)
_UPSTREAM_PRIVATE = tldextract.TLDExtract(
    suffix_list_urls=(),
    fallback_to_snapshot=True,
    include_psl_private_domains=True,
)
_RS_PUBLIC = tldextract_rs.TLDExtract(include_psl_private_domains=False)
_RS_PRIVATE = tldextract_rs.TLDExtract(include_psl_private_domains=True)

_LABEL = st.text(
    alphabet=st.sampled_from("abcdefghijklmnopqrstuvwxyz0123456789-_"),
    min_size=1,
    max_size=12,
)
_HOST = st.lists(_LABEL, min_size=1, max_size=5).map(".".join)
_SCHEME = st.sampled_from(["", "http://", "https://", "//", "ftp://"])
_PORT = st.sampled_from(["", ":80", ":443", ":8080"])
_PATH = st.sampled_from(["", "/", "/a/b/c", "/path?q=1#frag"])
_URL_STRATEGY = st.one_of(
    st.builds(lambda s, h, p, path: f"{s}{h}{p}{path}", _SCHEME, _HOST, _PORT, _PATH),
    st.text(
        alphabet=st.sampled_from("abcdefghijklmnopqrstuvwxyz0123456789.-:/?#[]@._\u3002\uff0e"),
        min_size=0,
        max_size=40,
    ),
)


@given(url=_URL_STRATEGY, include_private=st.booleans())
@settings(max_examples=200, deadline=None)
def test_differential_fuzz_extract(url: str, include_private: bool) -> None:
    rs_ext = _RS_PRIVATE if include_private else _RS_PUBLIC
    up_ext = _UPSTREAM_PRIVATE if include_private else _UPSTREAM_PUBLIC

    rs_res = rs_ext(url)
    up_res = up_ext(url)

    assert rs_res.subdomain == up_res.subdomain
    assert rs_res.domain == up_res.domain
    assert rs_res.suffix == up_res.suffix
    assert rs_res.is_private == up_res.is_private
    assert rs_res.registry_suffix == up_res.registry_suffix
    assert rs_res.fqdn == up_res.fqdn
    assert rs_res.ipv4 == up_res.ipv4
    assert rs_res.ipv6 == up_res.ipv6
    assert rs_res.top_domain_under_public_suffix == up_res.top_domain_under_public_suffix
    assert rs_res.top_domain_under_registry_suffix == up_res.top_domain_under_registry_suffix
    assert rs_res.reverse_domain_name == up_res.reverse_domain_name
