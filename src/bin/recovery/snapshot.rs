use std::ffi::OsStr;
use std::fs;
use std::io;
use std::path::{Component, Path, PathBuf};
use std::process::Command;

const BTRFS: &str = "/usr/bin/btrfs";
const SNAPSHOT_DIR: &str = "@snapshots";

fn run(args: &[&OsStr]) -> io::Result<std::process::Output> {
    let output = Command::new(BTRFS).args(args).output()?;
    if output.status.success() {
        Ok(output)
    } else {
        Err(io::Error::other(format!(
            "btrfs {} failed: {}",
            args.iter()
                .map(|arg| arg.to_string_lossy())
                .collect::<Vec<_>>()
                .join(" "),
            String::from_utf8_lossy(&output.stderr).trim()
        )))
    }
}

fn verify_filesystem(root: &Path) -> io::Result<PathBuf> {
    let root = fs::canonicalize(root)?;
    if !root.is_dir() {
        return Err(io::Error::other("mount point is not a directory"));
    }
    let root_arg = root.as_os_str();
    run(&[OsStr::new("filesystem"), OsStr::new("show"), root_arg])?;
    let root_id = run(&[
        OsStr::new("inspect-internal"),
        OsStr::new("rootid"),
        root_arg,
    ])?;
    if String::from_utf8_lossy(&root_id.stdout).trim() != "5" {
        return Err(io::Error::other(
            "mount point must expose the Btrfs top-level tree (subvolid=5)",
        ));
    }
    Ok(root)
}

fn safe_relative(path: &str) -> io::Result<PathBuf> {
    let path = Path::new(path);
    if path.as_os_str().is_empty()
        || path
            .components()
            .any(|component| !matches!(component, Component::Normal(_)))
    {
        return Err(io::Error::other(
            "path must be a non-empty relative path without '..'",
        ));
    }
    Ok(path.to_path_buf())
}

fn is_subvolume(path: &Path) -> io::Result<()> {
    let path_arg = path.as_os_str();
    run(&[OsStr::new("subvolume"), OsStr::new("show"), path_arg])?;
    Ok(())
}

/// List subvolumes and snapshots below a Btrfs top-level mount (subvolid=5).
pub fn list(mountpoint: &str) -> io::Result<()> {
    let root = verify_filesystem(Path::new(mountpoint))?;
    let output = run(&[
        OsStr::new("subvolume"),
        OsStr::new("list"),
        OsStr::new("-o"),
        OsStr::new("-a"),
        root.as_os_str(),
    ])?;
    let text = String::from_utf8_lossy(&output.stdout);
    if text.trim().is_empty() {
        println!("No nested Btrfs subvolumes found under {}.", root.display());
    } else {
        print!("{text}");
    }
    Ok(())
}

/// Create a read-only snapshot of a relative source subvolume in @snapshots.
pub fn create(mountpoint: &str, source: &str, name: &str) -> io::Result<()> {
    if name.is_empty()
        || name.starts_with('.')
        || !name
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"._-".contains(&byte))
    {
        return Err(io::Error::other(
            "snapshot name may contain only ASCII letters, digits, '.', '_' and '-' and may not start with '.'",
        ));
    }

    let root = verify_filesystem(Path::new(mountpoint))?;
    let source_rel = safe_relative(source)?;
    if source_rel == Path::new(SNAPSHOT_DIR) || source_rel.starts_with(SNAPSHOT_DIR) {
        return Err(io::Error::other(
            "refusing to snapshot the snapshot directory",
        ));
    }
    let source_path = fs::canonicalize(root.join(source_rel))?;
    let snapshot_dir = fs::canonicalize(root.join(SNAPSHOT_DIR)).map_err(|_| {
        io::Error::other(format!(
            "{} must already exist as a Btrfs subvolume on the top-level mount",
            root.join(SNAPSHOT_DIR).display()
        ))
    })?;
    if !source_path.starts_with(&root)
        || !snapshot_dir.starts_with(&root)
        || source_path == root
        || source_path == snapshot_dir
        || source_path.starts_with(&snapshot_dir)
    {
        return Err(io::Error::other(
            "source and snapshot directory must be separate subvolumes inside the selected Btrfs filesystem",
        ));
    }
    is_subvolume(&source_path)?;
    is_subvolume(&snapshot_dir)?;
    let destination = snapshot_dir.join(name);
    if destination.exists() {
        return Err(io::Error::new(
            io::ErrorKind::AlreadyExists,
            format!("snapshot already exists: {}", destination.display()),
        ));
    }

    run(&[
        OsStr::new("subvolume"),
        OsStr::new("snapshot"),
        OsStr::new("-r"),
        source_path.as_os_str(),
        destination.as_os_str(),
    ])?;
    println!("Created read-only snapshot: {}", destination.display());
    Ok(())
}
