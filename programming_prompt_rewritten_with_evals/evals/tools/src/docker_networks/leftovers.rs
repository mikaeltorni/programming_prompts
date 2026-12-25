//! Deciding which trial containers and images were left behind.

use crate::trace;
use std::collections::BTreeSet;
use std::path::{Path, PathBuf};

/// Ending of a trial's image name, and part of its container name.
const IMAGE_SUFFIX: &str = "__env-main";
/// Beginning of an image name that Harbor derived from its content.
const CONTENT_IMAGE_PREFIX: &str = "hb__";

/// Recognise a trial image.
///
/// Parameters: name - image name with an optional tag.
///
/// Returns: true for a trial image.
pub fn is_trial_image(name: &str) -> bool {
    trace!("is_trial_image name={name}");
    let repository = name.split(':').next().unwrap_or_default();
    let result = repository.ends_with(IMAGE_SUFFIX) || repository.starts_with(CONTENT_IMAGE_PREFIX);
    trace!("is_trial_image result={result}");
    result
}

/// Read the trial session from a container name.
///
/// Parameters: name - container name such as `todo__abc__env-main-1`.
///
/// Returns: the session, or None for other containers.
pub fn trial_session(name: &str) -> Option<&str> {
    trace!("trial_session name={name}");
    let base = match name.rsplit_once('-') {
        Some((base, replica))
            if !replica.is_empty() && replica.bytes().all(|byte| byte.is_ascii_digit()) =>
        {
            base
        }
        _ => name,
    };
    let result = base.strip_suffix(IMAGE_SUFFIX);
    trace!("trial_session result={result:?}");
    result
}

/// Read the run stamp from a trial's Compose working directory.
///
/// Parameters: working_dir - Compose working directory.
///
/// Returns: the stamp that starts the run directory's name, or None.
fn run_stamp(working_dir: &Path) -> Option<&str> {
    trace!("run_stamp working_dir={}", working_dir.display());
    let name = working_dir.ancestors().nth(5)?.file_name()?.to_str()?;
    let stamp = name.split("__").next().unwrap_or_default().trim();
    trace!("run_stamp result={stamp}");
    (!stamp.is_empty()).then_some(stamp)
}

/// Locate a trial's result file, matching the session name in any letter case.
///
/// Parameters: working_dir - Compose working directory; session - trial session.
///
/// Returns: the result path, or None when the directory is too shallow.
fn result_path(working_dir: &Path, session: &str) -> Option<PathBuf> {
    trace!("result_path working_dir={} session={session}", working_dir.display());
    let harbor_dir = working_dir.ancestors().nth(4)?;
    let job_dir = harbor_dir.join(working_dir.ancestors().nth(2)?.file_name()?);
    let trial_dir = std::fs::read_dir(&job_dir)
        .into_iter()
        .flatten()
        .flatten()
        .find(|entry| entry.file_name().to_string_lossy().to_lowercase() == session.to_lowercase())
        .map_or_else(|| job_dir.join(session), |entry| entry.path());
    let result = trial_dir.join("result.json");
    trace!("result_path result={}", result.display());
    Some(result)
}

/// Decide whether a trial container may be removed.
///
/// A live run keeps its containers in every state until the trial has a result.
///
/// Parameters: name - container name; working_dir - Compose working directory, or empty;
/// live_stamps - stamps of runs whose wrapper is alive.
///
/// Returns: true when the container was left behind.
pub fn is_leftover(name: &str, working_dir: &str, live_stamps: &BTreeSet<String>) -> bool {
    trace!("is_leftover name={name} working_dir={working_dir} live_stamps={live_stamps:?}");
    let directory = Path::new(working_dir);
    let stamp = directory.is_dir().then(|| run_stamp(directory)).flatten();
    let result = match (trial_session(name), stamp) {
        (None, _) => false,
        (Some(_), None) => live_stamps.is_empty(),
        (Some(session), Some(stamp)) => {
            !live_stamps.contains(stamp)
                || result_path(directory, session).is_some_and(|path| path.is_file())
        }
    };
    trace!("is_leftover result={result}");
    result
}

#[cfg(test)]
mod tests {
    use super::{is_leftover, is_trial_image, run_stamp, trial_session};
    use std::collections::BTreeSet;
    use std::fs;
    use std::path::Path;

    /// Check trial image and container names.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn names_identify_trials() {
        println!("parameters=none");
        for (name, expected) in [
            ("calculator__hqedu6c__env-main", true),
            ("greeter__2spa6f__env-main:latest", true),
            ("hb__2fed48270ac9ac7521", true),
            ("python", false),
        ] {
            assert_eq!(is_trial_image(name), expected, "{name}");
        }
        for (name, expected) in [
            ("calculator__hofedcp__env-main-1", Some("calculator__hofedcp")),
            ("calculator__hofedcp__env-main", Some("calculator__hofedcp")),
            ("calculator__hofedcp__env-main-", None),
            ("postgres", None),
        ] {
            assert_eq!(trial_session(name), expected, "{name}");
        }
        println!("None");
    }

    /// Check that only containers without a live owner count as leftovers.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn live_runs_keep_their_containers() {
        println!("parameters=none");
        let root = tempfile::tempdir().unwrap();
        let stamp = "2026-08-26_120000_1";
        let run = root.path().join(format!("{stamp}__harness-codex/harbor"));
        let environment = run.join("task-trees/codex-skills__stamp/calculator/environment");
        fs::create_dir_all(&environment).unwrap();
        let trial = run.join("codex-skills__stamp/calculator__Hofedcp");
        fs::create_dir_all(&trial).unwrap();
        fs::write(trial.join("result.json"), "{}\n").unwrap();
        assert_eq!(run_stamp(&environment), Some(stamp));
        assert_eq!(run_stamp(Path::new("/a/b")), None);

        let present = environment.to_str().unwrap();
        let gone = root.path().join("gone/environment");
        let gone = gone.to_str().unwrap();
        let (finished, running) = ("calculator__hofedcp__env-main-1", "todo__abc1234__env-main-1");
        let other = "2026-08-26_120500_2";
        for (name, directory, live, expected) in [
            (finished, present, &[stamp][..], true),
            (running, present, &[stamp], false),
            (running, present, &[stamp, other], false),
            (running, present, &[other], true),
            (running, present, &[], true),
            (running, gone, &[stamp], false),
            (running, "", &[stamp], false),
            (running, gone, &[], true),
            (running, "", &[], true),
            ("postgres", "", &[], false),
        ] {
            let live: BTreeSet<String> = live.iter().map(|s| (*s).to_owned()).collect();
            let got = is_leftover(name, directory, &live);
            assert_eq!(got, expected, "{name} {directory} {live:?}");
        }
        println!("None");
    }
}
