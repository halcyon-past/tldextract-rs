use tldextract_rs_core::{ExtractResult, TldExtractError, TldExtractor};

#[test]
fn standard_domains() {
    let ext = TldExtractor::new();

    let r = ext.extract("http://forums.news.cnn.com/", None);
    assert_eq!(
        r,
        ExtractResult {
            subdomain: "forums.news".into(),
            domain: "cnn".into(),
            suffix: "com".into(),
            is_private: false,
            registry_suffix: "com".into(),
        }
    );
    assert_eq!(r.fqdn(), "forums.news.cnn.com");
    assert_eq!(r.top_domain_under_public_suffix(), "cnn.com");
    assert_eq!(r.registered_domain(), "cnn.com");
    assert_eq!(r.top_domain_under_registry_suffix(), "cnn.com");
    assert_eq!(r.reverse_domain_name(), "com.cnn.news.forums");

    let r2 = ext.extract("http://forums.bbc.co.uk/path/to/file", None);
    assert_eq!(r2.subdomain, "forums");
    assert_eq!(r2.domain, "bbc");
    assert_eq!(r2.suffix, "co.uk");
    assert_eq!(r2.top_domain_under_public_suffix(), "bbc.co.uk");
    assert_eq!(r2.reverse_domain_name(), "co.uk.bbc.forums");
}

#[test]
fn wildcards_and_exceptions() {
    let ext = TldExtractor::new();

    // Exception: !www.ck
    let r = ext.extract("www.ck", None);
    assert_eq!(r.subdomain, "");
    assert_eq!(r.domain, "www");
    assert_eq!(r.suffix, "ck");

    let r = ext.extract("sub.www.ck", None);
    assert_eq!(r.subdomain, "sub");
    assert_eq!(r.domain, "www");
    assert_eq!(r.suffix, "ck");

    // Wildcard: *.ck
    let r = ext.extract("foo.ck", None);
    assert_eq!(r.subdomain, "");
    assert_eq!(r.domain, "");
    assert_eq!(r.suffix, "foo.ck");

    let r = ext.extract("bar.foo.ck", None);
    assert_eq!(r.subdomain, "");
    assert_eq!(r.domain, "bar");
    assert_eq!(r.suffix, "foo.ck");

    let r = ext.extract("baz.bar.foo.ck", None);
    assert_eq!(r.subdomain, "baz");
    assert_eq!(r.domain, "bar");
    assert_eq!(r.suffix, "foo.ck");

    // Multi-label wildcard & exception: *.kawasaki.jp and !city.kawasaki.jp
    let r = ext.extract("city.kawasaki.jp", None);
    assert_eq!(r.subdomain, "");
    assert_eq!(r.domain, "city");
    assert_eq!(r.suffix, "kawasaki.jp");

    let r = ext.extract("ward.kawasaki.jp", None);
    assert_eq!(r.subdomain, "");
    assert_eq!(r.domain, "");
    assert_eq!(r.suffix, "ward.kawasaki.jp");

    let r = ext.extract("site.ward.kawasaki.jp", None);
    assert_eq!(r.subdomain, "");
    assert_eq!(r.domain, "site");
    assert_eq!(r.suffix, "ward.kawasaki.jp");
}

#[test]
fn private_domains_and_registry_suffix() {
    let ext = TldExtractor::new();

    let pub_res = ext.extract("http://waiterrant.blogspot.com", Some(false));
    assert_eq!(pub_res.subdomain, "waiterrant");
    assert_eq!(pub_res.domain, "blogspot");
    assert_eq!(pub_res.suffix, "com");
    assert!(!pub_res.is_private);
    assert_eq!(pub_res.registry_suffix, "com");
    assert_eq!(pub_res.top_domain_under_public_suffix(), "blogspot.com");
    assert_eq!(pub_res.top_domain_under_registry_suffix(), "blogspot.com");

    let priv_res = ext.extract("http://waiterrant.blogspot.com", Some(true));
    assert_eq!(priv_res.subdomain, "");
    assert_eq!(priv_res.domain, "waiterrant");
    assert_eq!(priv_res.suffix, "blogspot.com");
    assert!(priv_res.is_private);
    assert_eq!(priv_res.registry_suffix, "com");
    assert_eq!(
        priv_res.top_domain_under_public_suffix(),
        "waiterrant.blogspot.com"
    );
    assert_eq!(priv_res.top_domain_under_registry_suffix(), "blogspot.com");

    let bare_priv = ext.extract("http://blogspot.com", Some(true));
    assert_eq!(bare_priv.subdomain, "");
    assert_eq!(bare_priv.domain, "");
    assert_eq!(bare_priv.suffix, "blogspot.com");
    assert!(bare_priv.is_private);
    assert_eq!(bare_priv.registry_suffix, "com");
    assert_eq!(bare_priv.fqdn(), "blogspot.com");
    assert_eq!(bare_priv.top_domain_under_public_suffix(), "");

    // Private wildcard: *.compute.amazonaws.com
    let aws_priv = ext.extract("ec2-1-2-3-4.compute-1.compute.amazonaws.com", Some(true));
    assert_eq!(aws_priv.subdomain, "");
    assert_eq!(aws_priv.domain, "ec2-1-2-3-4");
    assert_eq!(aws_priv.suffix, "compute-1.compute.amazonaws.com");
    assert!(aws_priv.is_private);
    assert_eq!(aws_priv.registry_suffix, "com");

    let aws_pub = ext.extract("ec2-1-2-3-4.compute-1.compute.amazonaws.com", Some(false));
    assert_eq!(aws_pub.domain, "amazonaws");
    assert_eq!(aws_pub.suffix, "com");
    assert!(!aws_pub.is_private);
}

#[test]
fn url_parsing_edge_cases() {
    let ext = TldExtractor::new();

    let r = ext.extract("//example.com/path?q=1#frag", None);
    assert_eq!(r.domain, "example");
    assert_eq!(r.suffix, "com");

    let r = ext.extract("git+ssh://user:pass@sub.example.com:8080/repo", None);
    assert_eq!(r.subdomain, "sub");
    assert_eq!(r.domain, "example");
    assert_eq!(r.suffix, "com");

    let r = ext.extract("http://example.com./path", None);
    assert_eq!(r.domain, "example");
    assert_eq!(r.suffix, "com");

    let r = ext.extract("http://localhost:8080/test", None);
    assert_eq!(r.subdomain, "");
    assert_eq!(r.domain, "localhost");
    assert_eq!(r.suffix, "");
    assert_eq!(r.fqdn(), "");
    assert_eq!(r.top_domain_under_public_suffix(), "");
    assert_eq!(r.reverse_domain_name(), "localhost");

    let r = ext.extract("", None);
    assert_eq!(r.domain, "");
    assert_eq!(r.suffix, "");
}

#[test]
fn ipv4_and_ipv6() {
    let ext = TldExtractor::new();

    let r = ext.extract("http://127.0.0.1/path", None);
    assert_eq!(r.subdomain, "");
    assert_eq!(r.domain, "127.0.0.1");
    assert_eq!(r.suffix, "");
    assert_eq!(r.ipv4(), "127.0.0.1");
    assert_eq!(r.ipv6(), "");
    assert_eq!(r.fqdn(), "");

    // Leading zeros rejected by looks_like_ip
    let r = ext.extract("http://01.02.03.04/", None);
    assert_eq!(r.ipv4(), "");

    let r = ext.extract("http://256.1.1.1/", None);
    assert_eq!(r.ipv4(), "");

    let r = ext.extract("http://127.0.0.1.1/", None);
    assert_eq!(r.ipv4(), "");
    assert_eq!(r.subdomain, "127.0.0.1");
    assert_eq!(r.domain, "1");

    let r = ext.extract("http://[2001:db8::1]:8080/path", None);
    assert_eq!(r.domain, "[2001:db8::1]");
    assert_eq!(r.ipv6(), "2001:db8::1");
    assert_eq!(r.ipv4(), "");

    let r = ext.extract(
        "http://[aBcD:ef01:2345:6789:aBcD:ef01:127.0.0.1]/path/to/file",
        None,
    );
    assert_eq!(r.ipv6(), "aBcD:ef01:2345:6789:aBcD:ef01:127.0.0.1");
}

#[test]
fn idna_punycode_and_idn_dots() {
    let ext = TldExtractor::new();

    // .xn--p1ai == .рф in PSL
    let r = ext.extract("http://sub.xn--p1ai/", None);
    assert_eq!(r.domain, "sub");
    assert_eq!(r.suffix, "xn--p1ai");

    let r = ext.extract("http://sub.XN--P1AI/", None);
    assert_eq!(r.domain, "sub");
    assert_eq!(r.suffix, "XN--P1AI");

    // IDN dot normalization
    let r = ext.extract("http://www.example\u{3002}co\u{ff0e}uk\u{ff61}", None);
    assert_eq!(r.subdomain, "www");
    assert_eq!(r.domain, "example");
    assert_eq!(r.suffix, "co.uk");
}

#[test]
fn extra_suffixes_and_builder() {
    let ext = TldExtractor::builder()
        .include_private(false)
        .extra_suffixes(["corp.internal", "localhost"])
        .build()
        .expect("valid extra suffixes");

    let r = ext.extract("https://app.corp.internal/login", None);
    assert_eq!(r.subdomain, "");
    assert_eq!(r.domain, "app");
    assert_eq!(r.suffix, "corp.internal");
    assert!(!r.is_private);

    let err = TldExtractor::with_options(false, &["".to_string()]);
    assert!(matches!(err, Err(TldExtractError::InvalidSuffix(_))));
}

#[test]
fn parallel_batch_and_tlds() {
    let ext = TldExtractor::new();
    let urls = [
        "https://www.google.com/search",
        "https://forums.bbc.co.uk/",
        "http://localhost:8080",
        "http://127.0.0.1/",
        "https://waiterrant.blogspot.com/",
    ];

    let results = ext.extract_many(&urls, None);
    assert_eq!(results.len(), urls.len());
    assert_eq!(results[0].top_domain_under_public_suffix(), "google.com");
    assert_eq!(results[1].top_domain_under_public_suffix(), "bbc.co.uk");
    assert_eq!(results[2].top_domain_under_public_suffix(), "");
    assert_eq!(results[3].top_domain_under_public_suffix(), "");
    assert_eq!(results[4].top_domain_under_public_suffix(), "blogspot.com");

    let domains = ext.extract_domains_many(&urls, None);
    assert_eq!(
        domains,
        vec!["google.com", "bbc.co.uk", "", "", "blogspot.com",]
    );

    let priv_domains = ext.extract_domains_many(&urls, Some(true));
    assert_eq!(
        priv_domains,
        vec!["google.com", "bbc.co.uk", "", "", "waiterrant.blogspot.com",]
    );

    let public_tlds = ext.tlds(Some(false));
    let all_tlds = ext.tlds(Some(true));
    assert!(public_tlds.contains(&"co.uk".to_string()));
    assert!(!public_tlds.contains(&"blogspot.com".to_string()));
    assert!(all_tlds.contains(&"blogspot.com".to_string()));
    assert!(all_tlds.len() > public_tlds.len());
}
