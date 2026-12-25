//! Running the `docker` command.

use crate::trace;
use std::process::{Command, Output};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Mutex, PoisonError};

/// Most `docker` commands to run at once.
const MAX_DOCKER_JOBS: usize = 8;

/// Finished `docker` command output.
pub struct Finished {
    pub ok: bool,
    pub stdout: String,
    pub stderr: String,
}

impl Finished {
    /// Pick the text that explains a failure.
    ///
    /// Parameters: self - finished command.
    ///
    /// Returns: trimmed stderr, or stdout when stderr is empty.
    pub fn error(&self) -> &str {
        let source = if self.stderr.is_empty() { &self.stdout } else { &self.stderr };
        trace!("Finished::error ok={}", self.ok);
        source.trim()
    }
}

/// Run Docker and capture its output.
///
/// Parameters: arguments - arguments after `docker`.
///
/// Returns: the output; a command that cannot start counts as failed.
pub fn run(arguments: &[&str]) -> Finished {
    trace!("docker::run arguments={arguments:?}");
    let finished = match Command::new("docker").args(arguments).output() {
        Ok(Output { status, stdout, stderr }) => Finished {
            ok: status.success(),
            stdout: String::from_utf8_lossy(&stdout).into_owned(),
            stderr: String::from_utf8_lossy(&stderr).into_owned(),
        },
        Err(error) => Finished {
            ok: false,
            stdout: String::new(),
            stderr: format!("cannot run docker: {error}"),
        },
    };
    trace!("docker::run ok={}", finished.ok);
    finished
}

/// Run the same Docker command once per target, several at a time.
///
/// Parameters: arguments - arguments before the target; targets - final arguments.
///
/// Returns: one result per target, in target order.
pub fn run_each(arguments: &[&str], targets: &[&str]) -> Vec<Finished> {
    trace!("docker::run_each arguments={arguments:?} targets={targets:?}");
    let next = AtomicUsize::new(0);
    let results = Mutex::new(Vec::with_capacity(targets.len()));
    std::thread::scope(|scope| {
        for _ in 0..targets.len().min(MAX_DOCKER_JOBS) {
            scope.spawn(|| {
                while let Some((index, target)) = {
                    let index = next.fetch_add(1, Ordering::Relaxed);
                    targets.get(index).map(|target| (index, *target))
                } {
                    let finished = run(&[arguments, &[target]].concat());
                    results
                        .lock()
                        .unwrap_or_else(PoisonError::into_inner)
                        .push((index, finished));
                }
            });
        }
    });
    let mut results = results.into_inner().unwrap_or_else(PoisonError::into_inner);
    results.sort_by_key(|(index, _)| *index);
    trace!("docker::run_each count={}", results.len());
    results.into_iter().map(|(_, finished)| finished).collect()
}

/// Run Docker and split its output into rows.
///
/// Parameters: arguments - arguments after `docker`.
///
/// Returns: trimmed non-empty lines, or none after logging a failure.
pub fn rows(arguments: &[&str]) -> Vec<String> {
    trace!("docker::rows arguments={arguments:?}");
    let finished = run(arguments);
    let rows = if finished.ok {
        lines(&finished.stdout)
    } else {
        let error = finished.error();
        if !error.is_empty() {
            super::log(&format!("docker {} failed: {error}", arguments.join(" ")));
        }
        Vec::new()
    };
    trace!("docker::rows count={}", rows.len());
    rows
}

/// Split command output into trimmed non-empty lines.
///
/// Parameters: text - command output.
///
/// Returns: the lines.
pub fn lines(text: &str) -> Vec<String> {
    trace!("docker::lines bytes={}", text.len());
    let result: Vec<String> = text
        .lines()
        .map(str::trim)
        .filter(|line| !line.is_empty())
        .map(str::to_owned)
        .collect();
    trace!("docker::lines count={}", result.len());
    result
}
