use std::cmp::Ordering;
use std::collections::BTreeMap;

use crate::error::TldExtractError;
use crate::parser::decode_label;

const FLAG_PUBLIC_END: u8 = 1 << 0;
const FLAG_PRIVATE_END: u8 = 1 << 1;
const FLAG_PUBLIC_WILDCARD: u8 = 1 << 2;
const FLAG_PRIVATE_WILDCARD: u8 = 1 << 3;

#[derive(Debug, Clone, Copy)]
struct StaticNode {
    edge_start: u32,
    edge_len: u16,
    flags: u8,
}

#[derive(Debug, Clone, Copy)]
struct StaticEdge {
    label_packed: u32,
    child_idx: u32,
}

impl StaticEdge {
    #[inline]
    fn label(self) -> &'static str {
        let off = (self.label_packed >> 8) as usize;
        let len = (self.label_packed & 0xff) as usize;
        LABELS.get(off..off + len).unwrap_or("")
    }
}

mod generated {
    use super::{StaticEdge, StaticNode};
    include!(concat!(env!("OUT_DIR"), "/psl_trie.rs"));
}

use generated::{EDGES, LABELS, NODES};

#[inline]
fn node_edges(node: &StaticNode) -> &[StaticEdge] {
    let start = node.edge_start as usize;
    let end = start + node.edge_len as usize;
    &EDGES[start..end]
}

#[inline]
fn find_edge(node: &StaticNode, label: &str) -> Option<usize> {
    let edges = node_edges(node);
    edges
        .binary_search_by(|edge| edge.label().cmp(label))
        .ok()
        .map(|pos| edges[pos].child_idx as usize)
}

#[inline]
fn cmp_bang_label(edge_label: &str, label: &str) -> Ordering {
    let eb = edge_label.as_bytes();
    match eb.first() {
        None => Ordering::Less,
        Some(&b'!') => eb[1..].cmp(label.as_bytes()),
        Some(&b) => b.cmp(&b'!'),
    }
}

#[inline]
fn find_exception_edge(node: &StaticNode, label: &str) -> Option<usize> {
    let edges = node_edges(node);
    edges
        .binary_search_by(|edge| cmp_bang_label(edge.label(), label))
        .ok()
        .map(|pos| edges[pos].child_idx as usize)
}

/// Matches reverse domain `labels` against the compiled static PSL trie.
/// Returns `(suffix_label_count, is_private)`.
pub fn match_static_trie(labels: &[&str], include_private: bool) -> (usize, bool) {
    if NODES.is_empty() || labels.is_empty() {
        return (0, false);
    }

    let mut node_idx = 0usize;
    let mut best_len = 0usize;
    let mut best_is_private = false;

    for (i, raw_label) in labels.iter().rev().enumerate() {
        let label = decode_label(raw_label);
        let node = &NODES[node_idx];

        let has_public_wc = (node.flags & FLAG_PUBLIC_WILDCARD) != 0;
        let has_private_wc = include_private && (node.flags & FLAG_PRIVATE_WILDCARD) != 0;

        if has_public_wc || has_private_wc {
            if let Some(exc_idx) = find_exception_edge(node, &label) {
                let exc_node = &NODES[exc_idx];
                let exc_public = (exc_node.flags & FLAG_PUBLIC_END) != 0;
                let exc_private = include_private && (exc_node.flags & FLAG_PRIVATE_END) != 0;
                if exc_public || exc_private {
                    best_len = i;
                    best_is_private = !exc_public;
                    break;
                }
            }

            best_len = i + 1;
            best_is_private = !has_public_wc;
        }

        if let Some(child_idx) = find_edge(node, &label) {
            node_idx = child_idx;
            let child = &NODES[child_idx];
            let is_pub = (child.flags & FLAG_PUBLIC_END) != 0;
            let is_priv = include_private && (child.flags & FLAG_PRIVATE_END) != 0;
            if is_pub || is_priv {
                best_len = i + 1;
                best_is_private = !is_pub;
            }
        } else {
            break;
        }
    }

    (best_len, best_is_private)
}

/// Collects all suffix rules from the static PSL trie.
pub fn collect_static_tlds(include_private: bool) -> Vec<String> {
    fn dfs(
        node_idx: usize,
        include_private: bool,
        stack: &mut Vec<&'static str>,
        out: &mut Vec<String>,
    ) {
        let node = &NODES[node_idx];
        let is_pub = (node.flags & FLAG_PUBLIC_END) != 0;
        let is_priv = include_private && (node.flags & FLAG_PRIVATE_END) != 0;
        if (is_pub || is_priv) && !stack.is_empty() {
            let mut s = String::new();
            for (idx, part) in stack.iter().rev().enumerate() {
                if idx > 0 {
                    s.push('.');
                }
                s.push_str(part);
            }
            out.push(s);
        }
        for edge in node_edges(node) {
            stack.push(edge.label());
            dfs(edge.child_idx as usize, include_private, stack, out);
            stack.pop();
        }
    }

    let mut out = Vec::with_capacity(NODES.len());
    if !NODES.is_empty() {
        let mut stack = Vec::new();
        dfs(0, include_private, &mut stack, &mut out);
    }
    out
}

/// Dynamic reverse-label trie for user-supplied `extra_suffixes`.
#[derive(Debug, Clone, Default)]
pub struct ExtraTrie {
    root: ExtraNode,
}

#[derive(Debug, Clone, Default)]
struct ExtraNode {
    children: BTreeMap<String, ExtraNode>,
    is_end: bool,
}

impl ExtraTrie {
    /// Builds an `ExtraTrie` from a slice of suffix strings.
    pub fn from_suffixes(suffixes: &[String]) -> Result<Self, TldExtractError> {
        let mut root = ExtraNode::default();
        for raw in suffixes {
            let trimmed = raw.trim().trim_start_matches('.');
            if trimmed.is_empty() {
                return Err(TldExtractError::InvalidSuffix(raw.clone()));
            }
            let mut node = &mut root;
            for label in trimmed.rsplit('.') {
                if label.is_empty() {
                    return Err(TldExtractError::InvalidSuffix(raw.clone()));
                }
                let decoded = if let Some(rest) = label.strip_prefix('!') {
                    format!("!{}", decode_label(rest))
                } else {
                    decode_label(label).into_owned()
                };
                node = node.children.entry(decoded).or_default();
            }
            node.is_end = true;
        }
        Ok(Self { root })
    }

    /// Matches reverse domain `labels` against the extra suffixes trie.
    /// Returns the number of labels in the longest matching extra suffix.
    pub fn match_labels(&self, labels: &[&str]) -> usize {
        let mut node = &self.root;
        let mut best_len = 0usize;

        for (i, raw_label) in labels.iter().rev().enumerate() {
            let label = decode_label(raw_label);

            if let Some(star) = node.children.get("*") {
                if star.is_end {
                    let exc_key = format!("!{label}");
                    if node.children.get(&exc_key).is_some_and(|e| e.is_end) {
                        best_len = i;
                        break;
                    }
                    best_len = i + 1;
                }
            }

            if let Some(child) = node.children.get(label.as_ref()) {
                node = child;
                if node.is_end {
                    best_len = i + 1;
                }
            } else {
                break;
            }
        }

        best_len
    }

    /// Appends all extra suffixes into `out`.
    pub fn collect_tlds(&self, out: &mut Vec<String>) {
        fn dfs<'a>(node: &'a ExtraNode, stack: &mut Vec<&'a str>, out: &mut Vec<String>) {
            if node.is_end && !stack.is_empty() {
                let mut s = String::new();
                for (idx, part) in stack.iter().rev().enumerate() {
                    if idx > 0 {
                        s.push('.');
                    }
                    s.push_str(part);
                }
                out.push(s);
            }
            for (label, child) in &node.children {
                stack.push(label.as_str());
                dfs(child, stack, out);
                stack.pop();
            }
        }
        let mut stack = Vec::new();
        dfs(&self.root, &mut stack, out);
    }
}

/// Dynamic Public Suffix List trie loaded from a local `.dat` file at runtime.
#[derive(Debug, Clone, Default)]
pub struct DynamicPslTrie {
    root: DynamicPslNode,
}

#[derive(Debug, Clone, Default)]
struct DynamicPslNode {
    children: BTreeMap<String, DynamicPslNode>,
    flags: u8,
}

impl DynamicPslTrie {
    /// Parses a Mozilla Public Suffix List `.dat` string into a [`DynamicPslTrie`].
    pub fn from_psl_str(content: &str) -> Result<Self, TldExtractError> {
        let mut root = DynamicPslNode::default();
        let mut in_private = false;
        let mut rule_count = 0usize;

        for raw_line in content.lines() {
            let line = raw_line.trim();
            if line.is_empty() {
                continue;
            }
            if line.starts_with("//") {
                if line.contains("===BEGIN PRIVATE DOMAINS===") {
                    in_private = true;
                } else if line.contains("===END PRIVATE DOMAINS===") {
                    in_private = false;
                }
                continue;
            }
            let Some(rule) = line.split_whitespace().next() else {
                continue;
            };
            if rule.split('.').any(str::is_empty) {
                continue;
            }
            let mut node = &mut root;
            for label in rule.rsplit('.') {
                let decoded = if let Some(rest) = label.strip_prefix('!') {
                    format!("!{}", decode_label(rest))
                } else {
                    decode_label(label).into_owned()
                };
                if decoded == "*" {
                    if in_private {
                        node.flags |= FLAG_PRIVATE_WILDCARD;
                    } else {
                        node.flags |= FLAG_PUBLIC_WILDCARD;
                    }
                }
                node = node.children.entry(decoded).or_default();
            }
            if in_private {
                node.flags |= FLAG_PRIVATE_END;
            } else {
                node.flags |= FLAG_PUBLIC_END;
            }
            rule_count += 1;
        }

        if rule_count == 0 {
            return Err(TldExtractError::PslLoadError(
                "Public Suffix List contained no valid rules".to_string(),
            ));
        }

        Ok(Self { root })
    }

    /// Matches reverse domain `labels` against this dynamic PSL trie.
    /// Returns `(suffix_label_count, is_private)`.
    pub fn match_labels(&self, labels: &[&str], include_private: bool) -> (usize, bool) {
        if labels.is_empty() {
            return (0, false);
        }
        let mut node = &self.root;
        let mut best_len = 0usize;
        let mut best_is_private = false;

        for (i, raw_label) in labels.iter().rev().enumerate() {
            let label = decode_label(raw_label);
            let has_public_wc = (node.flags & FLAG_PUBLIC_WILDCARD) != 0;
            let has_private_wc = include_private && (node.flags & FLAG_PRIVATE_WILDCARD) != 0;

            if has_public_wc || has_private_wc {
                let exc_key = format!("!{label}");
                if let Some(exc_node) = node.children.get(&exc_key) {
                    let exc_public = (exc_node.flags & FLAG_PUBLIC_END) != 0;
                    let exc_private = include_private && (exc_node.flags & FLAG_PRIVATE_END) != 0;
                    if exc_public || exc_private {
                        best_len = i;
                        best_is_private = !exc_public;
                        break;
                    }
                }
                best_len = i + 1;
                best_is_private = !has_public_wc;
            }

            if let Some(child) = node.children.get(label.as_ref()) {
                node = child;
                let is_pub = (child.flags & FLAG_PUBLIC_END) != 0;
                let is_priv = include_private && (child.flags & FLAG_PRIVATE_END) != 0;
                if is_pub || is_priv {
                    best_len = i + 1;
                    best_is_private = !is_pub;
                }
            } else {
                break;
            }
        }

        (best_len, best_is_private)
    }

    /// Collects all suffix rules from this dynamic PSL trie.
    pub fn collect_tlds(&self, include_private: bool) -> Vec<String> {
        fn dfs<'a>(
            node: &'a DynamicPslNode,
            include_private: bool,
            stack: &mut Vec<&'a str>,
            out: &mut Vec<String>,
        ) {
            let is_pub = (node.flags & FLAG_PUBLIC_END) != 0;
            let is_priv = include_private && (node.flags & FLAG_PRIVATE_END) != 0;
            if (is_pub || is_priv) && !stack.is_empty() {
                let mut s = String::new();
                for (idx, part) in stack.iter().rev().enumerate() {
                    if idx > 0 {
                        s.push('.');
                    }
                    s.push_str(part);
                }
                out.push(s);
            }
            for (label, child) in &node.children {
                stack.push(label.as_str());
                dfs(child, include_private, stack, out);
                stack.pop();
            }
        }

        let mut out = Vec::new();
        let mut stack = Vec::new();
        dfs(&self.root, include_private, &mut stack, &mut out);
        out
    }
}
