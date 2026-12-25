//! File helpers that name the path in every error.

use crate::trace;
use serde_json::Value;
use std::fs::{self, File, FileTimes};
use std::io;
use std::path::{Path, PathBuf};

/// Attach a path to an input or output error.
///
/// Parameters: path - file being used; result - operation result.
///
/// Returns: the value, or an error naming the path.
pub fn at<T>(path: &Path, result: io::Result<T>) -> Result<T, String> {
    trace!("files::at path={} ok={}", path.display(), result.is_ok());
    result.map_err(|error| format!("{}: {error}", path.display()))
}

/// Read a file as text, replacing invalid UTF-8.
///
/// Parameters: path - file.
///
/// Returns: the text, or None when it cannot be read.
pub fn read_lossy(path: &Path) -> Option<String> {
    trace!("read_lossy path={}", path.display());
    let bytes = fs::read(path).ok()?;
    trace!("read_lossy bytes={}", bytes.len());
    Some(String::from_utf8_lossy(&bytes).into_owned())
}

/// Write a file, creating its directory.
///
/// Parameters: path - file; text - content.
///
/// Returns: None, or an error naming the path.
pub fn write(path: &Path, text: &str) -> Result<(), String> {
    trace!("files::write path={} bytes={}", path.display(), text.len());
    create_parent(path)?;
    at(path, fs::write(path, text))?;
    trace!("files::write result=None");
    Ok(())
}

/// Write indented JSON with sorted keys and a final newline.
///
/// Parameters: path - file; value - content.
///
/// Returns: None, or an error naming the path.
pub fn write_json(path: &Path, value: &Value) -> Result<(), String> {
    trace!("write_json path={}", path.display());
    write(path, &format!("{value:#}\n"))?;
    trace!("write_json result=None");
    Ok(())
}

/// Create the directory that will hold a file.
///
/// Parameters: path - file.
///
/// Returns: None, or an error naming the directory.
fn create_parent(path: &Path) -> Result<(), String> {
    trace!("create_parent path={}", path.display());
    if let Some(parent) = path.parent() {
        at(parent, fs::create_dir_all(parent))?;
    }
    trace!("create_parent result=None");
    Ok(())
}

/// Copy a file with its permissions and times.
///
/// Parameters: source - file to copy; target - new file.
///
/// Returns: None, or an error naming the source.
pub fn copy_file(source: &Path, target: &Path) -> Result<(), String> {
    trace!("copy_file source={} target={}", source.display(), target.display());
    create_parent(target)?;
    let copied = fs::copy(source, target).and_then(|_| copy_times(source, target));
    at(source, copied)?;
    trace!("copy_file result=None");
    Ok(())
}

/// Copy access and modification times.
///
/// Parameters: source - existing path; target - path to change.
///
/// Returns: None, or the failure.
fn copy_times(source: &Path, target: &Path) -> io::Result<()> {
    trace!("copy_times source={} target={}", source.display(), target.display());
    let details = fs::metadata(source)?;
    let times = FileTimes::new().set_accessed(details.accessed()?).set_modified(details.modified()?);
    File::open(target)?.set_times(times)?;
    trace!("copy_times result=None");
    Ok(())
}

/// Replace a directory with a copy of another, keeping symbolic links as links.
///
/// Parameters: source - directory to copy; target - directory to replace.
///
/// Returns: None, or an error naming the failing path.
pub fn copy_tree(source: &Path, target: &Path) -> Result<(), String> {
    trace!("copy_tree source={} target={}", source.display(), target.display());
    if target.exists() {
        at(target, fs::remove_dir_all(target))?;
    }
    at(target, fs::create_dir_all(target))?;
    for entry in at(source, fs::read_dir(source))? {
        let entry = at(source, entry)?;
        let (from, to) = (entry.path(), target.join(entry.file_name()));
        let kind = at(&from, entry.file_type())?;
        if kind.is_symlink() {
            let link = at(&from, fs::read_link(&from))?;
            at(&to, std::os::unix::fs::symlink(link, &to))?;
        } else if kind.is_dir() {
            copy_tree(&from, &to)?;
        } else if kind.is_file() {
            copy_file(&from, &to)?;
        }
    }
    let permissions = at(source, fs::metadata(source))?.permissions();
    at(target, copy_times(source, target).and_then(|()| fs::set_permissions(target, permissions)))?;
    trace!("copy_tree result=None");
    Ok(())
}

/// List a directory in name order.
///
/// Parameters: directory - directory to list.
///
/// Returns: the entries' paths, empty when it cannot be read.
pub fn children(directory: &Path) -> Vec<PathBuf> {
    trace!("children directory={}", directory.display());
    let mut paths: Vec<PathBuf> =
        fs::read_dir(directory).into_iter().flatten().flatten().map(|entry| entry.path()).collect();
    paths.sort();
    trace!("children count={}", paths.len());
    paths
}

/// List every file below a directory, without entering linked directories.
///
/// Parameters: directory - directory to search; skip - directory name to leave out, or "".
///
/// Returns: the files in path order.
pub fn files_below(directory: &Path, skip: &str) -> Vec<PathBuf> {
    trace!("files_below directory={} skip={skip}", directory.display());
    let mut files = Vec::new();
    for path in children(directory) {
        if path.is_dir() {
            if !path.is_symlink() && name(&path) != skip {
                files.extend(files_below(&path, skip));
            }
        } else if path.is_file() {
            files.push(path);
        }
    }
    files.sort();
    trace!("files_below count={}", files.len());
    files
}

/// Read a path's last component.
///
/// Parameters: path - path.
///
/// Returns: the name as text, or empty text.
pub fn name(path: &Path) -> String {
    trace!("files::name path={}", path.display());
    path.file_name().unwrap_or_default().to_string_lossy().into_owned()
}

/// List a directory's files whose names have a prefix and suffix, with the text between.
///
/// Parameters: directory - directory; prefix - name start; suffix - name end.
///
/// Returns: the paths and middle texts in name order.
pub fn matching(directory: &Path, prefix: &str, suffix: &str) -> Vec<(PathBuf, String)> {
    trace!("matching directory={} prefix={prefix} suffix={suffix}", directory.display());
    let found: Vec<(PathBuf, String)> = children(directory)
        .into_iter()
        .filter_map(|path| {
            let name = name(&path);
            let middle = name.strip_prefix(prefix)?.strip_suffix(suffix)?.to_owned();
            Some((path, middle))
        })
        .collect();
    trace!("matching count={}", found.len());
    found
}
