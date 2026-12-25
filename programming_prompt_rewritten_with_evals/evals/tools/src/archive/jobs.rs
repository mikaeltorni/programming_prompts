//! Copying Harbor jobs and trials into a run folder.

use super::projects::archive_projects;
use crate::files::{self, children, copy_file, files_below, matching, name, write_json};
use crate::{json, parallel, trace};
use serde_json::{Map, Value, json};
use std::path::{Component, Path, PathBuf};

/// Folders in the jobs directory that are not Harbor jobs.
const NOT_JOBS: [&str; 4] = ["task-trees", "Projects", "harbor", "jobs"];

/// One trial's archive folder and the files copied into it.
struct TrialCopy {
    target: PathBuf,
    files: Vec<String>,
}

impl TrialCopy {
    /// Copy one file into the archive and record it.
    ///
    /// Parameters: self - trial copy; source - file; relative - name inside the archive.
    ///
    /// Returns: None, or an error naming the source.
    fn add(&mut self, source: &Path, relative: String) -> Result<(), String> {
        trace!("TrialCopy::add source={} relative={relative}", source.display());
        copy_file(source, &self.target.join(&relative))?;
        self.files.push(relative);
        trace!("TrialCopy::add result=None");
        Ok(())
    }

    /// Copy a file only when it exists.
    ///
    /// Parameters: self - trial copy; source - file; relative - name inside the archive.
    ///
    /// Returns: None, or an error naming the source.
    fn add_if_present(&mut self, source: &Path, relative: &str) -> Result<(), String> {
        trace!("TrialCopy::add_if_present source={} relative={relative}", source.display());
        if source.is_file() {
            self.add(source, relative.to_owned())?;
        }
        trace!("TrialCopy::add_if_present result=None");
        Ok(())
    }
}

/// Shorten an artifact path to the part inside the project.
///
/// Parameters: relative - path below the artifact directory.
///
/// Returns: the path inside the clone, or only the file name for worktree files.
fn code_path(relative: &Path) -> PathBuf {
    trace!("code_path relative={}", relative.display());
    let inside = relative.strip_prefix("Projects").unwrap_or(relative);
    let result = if let Ok(project) = inside.strip_prefix("app") {
        project.to_owned()
    } else if inside.components().any(|part| part == Component::Normal(".worktrees".as_ref())) {
        PathBuf::from(name(relative))
    } else {
        inside.to_owned()
    };
    trace!("code_path result={}", result.display());
    result
}

/// Decide whether an agent log is worth keeping.
///
/// Parameters: relative - path below the agent directory.
///
/// Returns: false for deep session files and session files other than JSON or text.
fn keeps_agent_log(relative: &Path) -> bool {
    let parts: Vec<_> = relative.iter().collect();
    let in_sessions = parts.iter().any(|part| *part == "sessions");
    let readable = relative
        .extension()
        .is_some_and(|extension| ["json", "txt", "md"].iter().any(|kept| extension == *kept));
    let deep = parts.len() > 2 && parts[0] == "sessions";
    let result = !deep && (!in_sessions || readable);
    trace!("keeps_agent_log relative={} result={result}", relative.display());
    result
}

/// Copy a verifier's rewards and report.
///
/// Parameters: verifier - verifier directory; copy - trial copy.
///
/// Returns: None, or an error naming the failing path.
fn copy_verifier(verifier: &Path, copy: &mut TrialCopy) -> Result<(), String> {
    trace!("copy_verifier verifier={}", verifier.display());
    copy.add_if_present(&verifier.join("reward.json"), "01-reward.json")?;
    copy.add_if_present(&verifier.join("reward-details.json"), "02-reward-details.json")?;
    for (path, skill) in matching(verifier, "reward-", ".json") {
        if skill != "details" {
            copy.add(&path, format!("03-reward-{skill}.json"))?;
        }
    }
    copy.add_if_present(&verifier.join("test-stdout.txt"), "10-test-stdout.txt")?;
    trace!("copy_verifier result=None");
    Ok(())
}

/// Archive one trial.
///
/// Parameters: trial - trial directory; target - its archive folder; projects - folder
/// for project clones.
///
/// Returns: the trial's index entry, or an error naming the failing path.
fn archive_trial(trial: &Path, target: &Path, projects: &Path) -> Result<Value, String> {
    trace!("archive_trial trial={} target={}", trial.display(), target.display());
    let mut copy = TrialCopy { target: target.to_owned(), files: Vec::new() };
    for (source, relative) in [
        ("result.json", "00-trial-result.json"),
        ("exception.txt", "20-exception.txt"),
        ("trial.log", "21-trial.log"),
        ("config.json", "00-trial-config.json"),
    ] {
        copy.add_if_present(&trial.join(source), relative)?;
    }
    let mut index = Map::from_iter([("trial".to_owned(), json!(name(trial)))]);
    copy_verifier(&trial.join("verifier"), &mut copy)?;
    let reward = json::load_object(&trial.join("verifier/reward.json"));
    if let Some(reward) = reward.and_then(|mut payload| payload.remove("reward")) {
        index.insert("reward".to_owned(), reward);
    }
    let artifacts = trial.join("artifacts");
    let mut code_files = 0;
    for path in files_below(&artifacts, "").iter().filter(|path| name(path).ends_with(".py")) {
        let relative = code_path(path.strip_prefix(&artifacts).unwrap_or(path));
        copy.add(path, format!("code/{}", relative.display()))?;
        code_files += 1;
    }
    index.insert("code_files".to_owned(), json!(code_files));
    let project = projects.join(name(trial));
    if archive_projects(trial, &project)? {
        index.insert("projects".to_owned(), json!(project.to_string_lossy()));
    }
    let agent = trial.join("agent");
    for path in files_below(&agent, "") {
        let relative = path.strip_prefix(&agent).unwrap_or(&path);
        if keeps_agent_log(relative) {
            copy.add(&path, format!("agent/{}", relative.display()))?;
        }
    }
    index.insert("files".to_owned(), json!(copy.files));
    let index = Value::Object(index);
    write_json(&target.join("00-trial-index.json"), &index)?;
    trace!("archive_trial files={}", copy.files.len());
    Ok(index)
}

/// Recognise a trial directory.
///
/// Parameters: path - directory in a job.
///
/// Returns: true when it has a verifier or a result.
fn is_trial(path: &Path) -> bool {
    let result = path.join("verifier").is_dir() || path.join("result.json").is_file();
    trace!("is_trial path={} result={result}", path.display());
    result
}

/// Archive one job.
///
/// Parameters: job - job directory; jobs_root - directory holding the jobs and their
/// configurations; run_dir - run folder.
///
/// Returns: None, or an error naming the failing path.
fn archive_job(job: &Path, jobs_root: &Path, run_dir: &Path) -> Result<(), String> {
    trace!("archive_job job={} run_dir={}", job.display(), run_dir.display());
    let target = run_dir.join("jobs").join(name(job));
    for (source, file) in [
        (job.join("result.json"), "00-job-result.json"),
        (jobs_root.join(format!("harbor.{}.yaml", name(job))), "00-harbor-config.yaml"),
    ] {
        if source.is_file() {
            copy_file(&source, &target.join(file))?;
        }
    }
    let mut trials = children(job);
    trials.retain(|path| name(path) != "task-trees" && is_trial(path));
    let projects = run_dir.join("Projects");
    let archived = parallel::map(&trials, |trial| {
        archive_trial(trial, &target.join("trials").join(name(trial)), &projects)
    });
    let trials = archived.into_iter().collect::<Result<Vec<_>, _>>()?;
    let index = json!({"job": name(job), "source": job.to_string_lossy(), "trials": trials});
    write_json(&target.join("00-job-index.json"), &index)?;
    trace!("archive_job result=None");
    Ok(())
}

/// Archive the jobs in a Harbor jobs directory.
///
/// Parameters: jobs_root - jobs directory; run_dir - run folder; only - one job's name,
/// or None for all.
///
/// Returns: None, or an error naming the failing path.
pub fn archive_jobs(jobs_root: &Path, run_dir: &Path, only: Option<&str>) -> Result<(), String> {
    trace!("archive_jobs jobs_root={} run_dir={} only={only:?}", jobs_root.display(), run_dir.display());
    files::at(run_dir, std::fs::create_dir_all(run_dir))?;
    files::at(jobs_root, std::fs::read_dir(jobs_root))?;
    for job in children(jobs_root) {
        let wanted = !NOT_JOBS.contains(&name(&job).as_str()) && only.is_none_or(|only| name(&job) == only);
        if wanted && (job.join("result.json").is_file() || children(&job).iter().any(|t| is_trial(t))) {
            archive_job(&job, jobs_root, run_dir)?;
        }
    }
    trace!("archive_jobs result=None");
    Ok(())
}
