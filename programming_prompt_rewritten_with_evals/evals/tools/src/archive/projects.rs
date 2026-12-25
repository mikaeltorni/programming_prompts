//! Saving a trial's project clone and worktrees.

use crate::files::copy_tree;
use crate::trace;
use std::path::{Path, PathBuf};
use std::process::Command;

/// Find where a trial kept its projects.
///
/// Parameters: artifacts - trial artifact directory.
///
/// Returns: the directory holding `app` or `.worktrees`, or None.
fn source_of(artifacts: &Path) -> Option<PathBuf> {
    trace!("source_of artifacts={}", artifacts.display());
    let result = [artifacts.join("Projects"), artifacts.to_owned()]
        .into_iter()
        .find(|path| path.join("app").exists() || path.join(".worktrees").exists());
    trace!("source_of result={result:?}");
    result
}

/// Run Git in a repository.
///
/// Parameters: repository - repository; arguments - Git arguments.
///
/// Returns: its output, or None when it fails.
fn git(repository: &Path, arguments: &[&str]) -> Option<String> {
    trace!("git repository={} arguments={arguments:?}", repository.display());
    let output = Command::new("git").arg("-C").arg(repository).args(arguments).output().ok()?;
    trace!("git ok={}", output.status.success());
    output.status.success().then(|| String::from_utf8_lossy(&output.stdout).into_owned())
}

/// Reset a copied clone to its first commit, so only worktrees show the agent's work.
///
/// Parameters: repository - copied clone; other directories are left alone.
///
/// Returns: None.
fn reset_to_first_commit(repository: &Path) {
    trace!("reset_to_first_commit repository={}", repository.display());
    let first = repository.join(".git").exists().then(|| {
        git(repository, &["rev-list", "--max-parents=0", "HEAD"])
            .and_then(|roots| roots.lines().next().map(str::to_owned))
    });
    if let Some(first) = first.flatten() {
        git(repository, &["reset", "--hard", &first]);
        git(repository, &["clean", "-fd"]);
        git(repository, &["worktree", "prune"]);
        // The copied worktrees still point at the trial's paths; missing records are fine.
        let _ = std::fs::remove_dir_all(repository.join(".git/worktrees"));
    }
    trace!("reset_to_first_commit result=None");
}

/// Copy a trial's clone and worktrees into the run archive.
///
/// Parameters: trial - trial directory; target - archive directory for this trial.
///
/// Returns: true when there was something to copy, or an error naming the failing path.
pub fn archive_projects(trial: &Path, target: &Path) -> Result<bool, String> {
    trace!("archive_projects trial={} target={}", trial.display(), target.display());
    let Some(source) = source_of(&trial.join("artifacts")) else { return Ok(false) };
    for name in ["app", ".worktrees"] {
        if source.join(name).exists() {
            copy_tree(&source.join(name), &target.join(name))?;
        }
    }
    reset_to_first_commit(&target.join("app"));
    trace!("archive_projects result=true");
    Ok(true)
}
