use std::collections::{BTreeMap, HashMap};
use std::env;
use std::error::Error;
use std::fs::{self, File};
use std::io::{BufWriter, Write};
use std::path::Path;

const FLAG_PUBLIC_END: u8 = 1 << 0;
const FLAG_PRIVATE_END: u8 = 1 << 1;
const FLAG_PUBLIC_WILDCARD: u8 = 1 << 2;
const FLAG_PRIVATE_WILDCARD: u8 = 1 << 3;

#[derive(Default)]
struct BuildNode {
    children: BTreeMap<String, BuildNode>,
    is_public_end: bool,
    is_private_end: bool,
}

#[derive(Default)]
struct FlatNode {
    edge_start: usize,
    edge_len: usize,
    flags: u8,
}

struct FlatEdge {
    label: String,
    child_idx: usize,
}

fn insert_rule(root: &mut BuildNode, rule: &str, is_private: bool) {
    if rule.split('.').any(|label| label.is_empty()) {
        return;
    }
    let mut node = root;
    for label in rule.rsplit('.') {
        node = node.children.entry(label.to_lowercase()).or_default();
    }
    if is_private {
        node.is_private_end = true;
    } else {
        node.is_public_end = true;
    }
}

fn flatten(node: &BuildNode, nodes: &mut Vec<FlatNode>, edges: &mut Vec<FlatEdge>) -> usize {
    let idx = nodes.len();
    nodes.push(FlatNode::default());

    let mut child_edges = Vec::with_capacity(node.children.len());
    for (label, child) in &node.children {
        let child_idx = flatten(child, nodes, edges);
        child_edges.push((label.clone(), child_idx));
    }

    let edge_start = edges.len();
    let edge_len = child_edges.len();
    for (label, child_idx) in child_edges {
        edges.push(FlatEdge { label, child_idx });
    }

    let mut flags = 0u8;
    if node.is_public_end {
        flags |= FLAG_PUBLIC_END;
    }
    if node.is_private_end {
        flags |= FLAG_PRIVATE_END;
    }
    if let Some(star) = node.children.get("*") {
        if star.is_public_end {
            flags |= FLAG_PUBLIC_WILDCARD;
        }
        if star.is_private_end {
            flags |= FLAG_PRIVATE_WILDCARD;
        }
    }

    nodes[idx] = FlatNode {
        edge_start,
        edge_len,
        flags,
    };
    idx
}

fn main() -> Result<(), Box<dyn Error>> {
    println!("cargo:rerun-if-changed=data/public_suffix_list.dat");

    let manifest_dir = env::var("CARGO_MANIFEST_DIR")?;
    let psl_path = Path::new(&manifest_dir).join("data/public_suffix_list.dat");
    let content = fs::read_to_string(&psl_path)?;

    let mut root = BuildNode::default();
    let mut in_private = false;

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

        if let Some(rule) = line.split_whitespace().next() {
            insert_rule(&mut root, rule, in_private);
        }
    }

    let mut nodes = Vec::new();
    let mut edges = Vec::new();
    flatten(&root, &mut nodes, &mut edges);

    let out_dir = env::var("OUT_DIR")?;
    let out_path = Path::new(&out_dir).join("psl_trie.rs");
    let mut out = BufWriter::new(File::create(&out_path)?);

    let mut labels_blob = String::new();
    let mut label_intern: HashMap<String, u32> = HashMap::new();

    writeln!(out, "pub static NODES: &[StaticNode] = &[")?;
    for n in &nodes {
        let edge_start = u32::try_from(n.edge_start)?;
        let edge_len = u16::try_from(n.edge_len)?;
        writeln!(
            out,
            "    StaticNode {{ edge_start: {}, edge_len: {}, flags: {} }},",
            edge_start, edge_len, n.flags
        )?;
    }
    writeln!(out, "];")?;

    writeln!(out, "pub static EDGES: &[StaticEdge] = &[")?;
    for e in &edges {
        let packed = if let Some(&p) = label_intern.get(&e.label) {
            p
        } else {
            let off = labels_blob.len();
            let len = e.label.len();
            if off >= (1 << 24) || len > 255 {
                return Err(format!("PSL label exceeds packed bounds: {:?}", e.label).into());
            }
            labels_blob.push_str(&e.label);
            let p = ((off as u32) << 8) | (len as u32);
            label_intern.insert(e.label.clone(), p);
            p
        };
        writeln!(
            out,
            "    StaticEdge {{ label_packed: {}, child_idx: {} }},",
            packed, e.child_idx
        )?;
    }
    writeln!(out, "];")?;

    writeln!(out, "pub static LABELS: &str = {:?};", labels_blob)?;

    out.flush()?;
    Ok(())
}
