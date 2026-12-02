use std::collections::BTreeMap;
use std::env;
use std::fs;
use std::io;
use std::path::{Path, PathBuf};
use std::process;

const IGNORED_DIRS: &[&str] = &[
    ".git", ".venv", "venv", "node_modules", "target", "build", "dist",
    "__pycache__", ".idea", ".vscode",
];

#[derive(Default)]
struct ScanSummary {
    files: u64,
    directories: u64,
    bytes: u64,
    extensions: BTreeMap<String, u64>,
}

fn scan(root: &Path) -> io::Result<ScanSummary> {
    let mut summary = ScanSummary::default();
    let mut pending = vec![root.to_path_buf()];

    while let Some(directory) = pending.pop() {
        let entries = match fs::read_dir(&directory) {
            Ok(entries) => entries,
            Err(error) if directory == root => return Err(error),
            Err(_) => continue,
        };

        for entry in entries.flatten() {
            let path = entry.path();
            let Ok(kind) = entry.file_type() else { continue };
            if kind.is_dir() {
                let name = entry.file_name();
                if name.to_str().is_some_and(|name| IGNORED_DIRS.contains(&name)) {
                    continue;
                }
                summary.directories += 1;
                pending.push(path);
            } else if kind.is_file() {
                let Ok(metadata) = entry.metadata() else { continue };
                summary.files += 1;
                summary.bytes += metadata.len();
                let extension = path.extension()
                    .and_then(|value| value.to_str())
                    .map(|value| format!(".{}", value.to_lowercase()))
                    .unwrap_or_else(|| "(no extension)".to_string());
                *summary.extensions.entry(extension).or_insert(0) += 1;
            }
        }
    }
    Ok(summary)
}

fn run() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = env::args().skip(1);
    match args.next().as_deref() {
        Some("--version") => println!("version={}", env!("CARGO_PKG_VERSION")),
        Some("scan") => {
            let root = args.next().ok_or("usage: prentice-rust-core scan <directory>")?;
            let root = PathBuf::from(root).canonicalize()?;
            if !root.is_dir() {
                return Err(format!("not a directory: {}", root.display()).into());
            }
            let summary = scan(&root)?;
            println!("engine=Rust");
            println!("files={}", summary.files);
            println!("directories={}", summary.directories);
            println!("bytes={}", summary.bytes);
            let mut extensions: Vec<_> = summary.extensions.into_iter().collect();
            extensions.sort_by(|left, right| right.1.cmp(&left.1).then_with(|| left.0.cmp(&right.0)));
            for (extension, count) in extensions.into_iter().take(12) {
                println!("extension|{}|{}", extension, count);
            }
        }
        _ => return Err("usage: prentice-rust-core <scan <directory>|--version>".into()),
    }
    Ok(())
}

fn main() {
    if let Err(error) = run() {
        eprintln!("prentice-rust-core: {error}");
        process::exit(2);
    }
}
