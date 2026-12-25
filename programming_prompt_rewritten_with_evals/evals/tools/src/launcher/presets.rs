//! Presets: reading, checking, listing and saving them as JSON files.

use super::log;
use super::shipped::{HARNESSES, shipped_presets};
use crate::files::{at, children, name, write};
use crate::json::{present_text, text};
use crate::trace;
use regex::Regex;
use serde::Serialize;
use serde_json::Value;
use std::collections::{BTreeSet, HashMap};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

/// The only script a job may run.
pub const RUN_SCRIPT: &str = "run_benchmark.sh";

/// Characters that a file name replaces with one dash.
static UNSAFE_NAME: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"[^a-z0-9._+-]+|-{2,}").expect("valid pattern"));

/// One benchmark command and the title of its window.
#[derive(Debug, PartialEq, Serialize)]
pub struct Job {
    pub title: String,
    pub args: Vec<String>,
}

/// A named set of jobs that start together.
#[derive(Debug, PartialEq, Serialize)]
pub struct Preset {
    pub name: String,
    pub description: String,
    pub jobs: Vec<Job>,
}

/// Turn a name into a safe file name.
///
/// Parameters: name - any text.
///
/// Returns: the safe name, or `preset` when nothing is left.
pub fn slugify(name: &str) -> String {
    trace!("slugify name={name}");
    let lower = name.trim().to_lowercase();
    let dashed = UNSAFE_NAME.replace_all(&lower, "-");
    let joined = UNSAFE_NAME.replace_all(&dashed, "-");
    let kept = joined.trim_matches(['-', '.', '_']);
    let result = if kept.is_empty() { "preset" } else { kept }.to_owned();
    trace!("slugify result={result}");
    result
}

/// Check that a command runs the benchmark script.
///
/// Parameters: arguments - command and its arguments.
///
/// Returns: true when it does.
fn runs_benchmark(arguments: &[String]) -> bool {
    trace!("runs_benchmark arguments={arguments:?}");
    let result = arguments.first().is_some_and(|program| name(Path::new(program)) == RUN_SCRIPT);
    trace!("runs_benchmark result={result}");
    result
}

/// Read one job.
///
/// Parameters: job - job JSON; index - its place in the preset, from 1.
///
/// Returns: the job, or why it is invalid.
fn parse_job(job: &Value, index: usize) -> Result<Job, String> {
    trace!("parse_job index={index}");
    let title = present_text(job.get("title")).unwrap_or_else(|| format!("job-{index}")).trim().to_owned();
    let args: Vec<String> = job.get("args").and_then(Value::as_array).into_iter().flatten().map(text).collect();
    if args.is_empty() {
        return Err(format!("job {index} needs a non-empty args array"));
    }
    if !runs_benchmark(&args) {
        return Err(format!("job {index} must run {RUN_SCRIPT}, got '{}'", args[0]));
    }
    if title.is_empty() {
        return Err(format!("job {index} has an empty title"));
    }
    let result = Job { title, args };
    trace!("parse_job result={result:?}");
    Ok(result)
}

/// Read a preset file.
///
/// Parameters: path - JSON file.
///
/// Returns: the preset, or why it is invalid.
pub fn load(path: &Path) -> Result<Preset, String> {
    trace!("load path={}", path.display());
    let unreadable = |error: String| format!("cannot read {}: {error}", path.display());
    let content = fs::read_to_string(path).map_err(|error| unreadable(error.to_string()))?;
    let payload: Value = serde_json::from_str(&content).map_err(|error| unreadable(error.to_string()))?;
    if !payload.is_object() {
        return Err(format!("{} must be a JSON object", path.display()));
    }
    let jobs = payload.get("jobs").and_then(Value::as_array).filter(|jobs| !jobs.is_empty());
    let jobs = jobs.ok_or("preset needs a non-empty jobs array")?;
    let jobs = jobs.iter().zip(1..).map(|(job, index)| parse_job(job, index)).collect::<Result<Vec<_>, _>>()?;
    if jobs.iter().map(|job| &job.title).collect::<BTreeSet<_>>().len() != jobs.len() {
        return Err("preset job titles must be unique (window names)".to_owned());
    }
    let result = Preset {
        name: slugify(&present_text(payload.get("name")).unwrap_or_else(|| stem(path))),
        description: present_text(payload.get("description")).unwrap_or_default().trim().to_owned(),
        jobs,
    };
    trace!("load result={result:?}");
    Ok(result)
}

/// Read a file name without its extension.
///
/// Parameters: path - file.
///
/// Returns: the name.
pub fn stem(path: &Path) -> String {
    trace!("stem path={}", path.display());
    let result = path.file_stem().unwrap_or_default().to_string_lossy().into_owned();
    trace!("stem result={result}");
    result
}

/// List preset files: shipped ones in their usual order, then the rest by name.
///
/// Parameters: directory - presets folder.
///
/// Returns: the files.
pub fn list(directory: &Path) -> Vec<PathBuf> {
    trace!("list directory={}", directory.display());
    let shipped = shipped_presets();
    let mut result = children(directory);
    result.retain(|path| path.extension().is_some_and(|extension| extension == "json"));
    result.sort_by_key(|path| {
        let stem = stem(path);
        (shipped.iter().position(|preset| preset.name == stem).unwrap_or(shipped.len()), stem)
    });
    trace!("list count={}", result.len());
    result
}

/// Find a preset by path, file name or name.
///
/// Parameters: wanted - path or name; directory - presets folder.
///
/// Returns: the file, or an error when there is none.
pub fn resolve(wanted: &str, directory: &Path) -> Result<PathBuf, String> {
    trace!("resolve wanted={wanted} directory={}", directory.display());
    let places = [PathBuf::from(wanted), directory.join(wanted), directory.join(format!("{wanted}.json"))];
    let result = places
        .into_iter()
        .find(|path| path.is_file())
        .ok_or_else(|| format!("preset not found: {wanted} (looked in {})", directory.display()));
    trace!("resolve result={result:?}");
    result
}

/// Save a preset under its name.
///
/// Parameters: preset - preset; directory - presets folder.
///
/// Returns: the file, or an error naming the path.
pub fn save(preset: &Preset, directory: &Path) -> Result<PathBuf, String> {
    trace!("save preset={preset:?} directory={}", directory.display());
    let path = directory.join(format!("{}.json", preset.name));
    let content = at(&path, serde_json::to_string_pretty(preset).map_err(Into::into))?;
    write(&path, &format!("{content}\n"))?;
    log(&format!("saved preset {}", path.display()));
    trace!("save result={}", path.display());
    Ok(path)
}

/// Read jobs from pasted command lines, skipping blank lines and comments.
///
/// Parameters: lines - one command per line.
///
/// Returns: jobs with unique titles, or which line is wrong.
pub fn jobs_from_lines(lines: &[String]) -> Result<Vec<Job>, String> {
    trace!("jobs_from_lines lines={lines:?}");
    let mut seen: HashMap<String, usize> = HashMap::new();
    let mut result = Vec::new();
    for (line, index) in lines.iter().map(|line| line.trim()).zip(1..) {
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let args = shlex::split(line).ok_or_else(|| format!("line {index} has an unclosed quote"))?;
        if !runs_benchmark(&args) {
            return Err(format!("line {index} must start with {RUN_SCRIPT}"));
        }
        let title = title_from(&args).unwrap_or_else(|| format!("job-{}", result.len() + 1));
        let count = seen.entry(title.clone()).or_default();
        *count += 1;
        let title = if *count == 1 { title } else { format!("{title} {count}") };
        result.push(Job { title, args });
    }
    if result.is_empty() {
        return Err("no commands to save".to_owned());
    }
    trace!("jobs_from_lines result={result:?}");
    Ok(result)
}

/// Read the last non-empty value given to an option such as `harness=codex`.
///
/// Parameters: arguments - job command; names - accepted option names.
///
/// Returns: the value, or None when absent.
fn option<'a>(arguments: &'a [String], names: &[&str]) -> Option<&'a str> {
    trace!("option arguments={arguments:?} names={names:?}");
    let result = arguments
        .iter()
        .rev()
        .filter_map(|argument| argument.split_once('='))
        .find(|(name, value)| names.contains(name) && !value.is_empty())
        .map(|(_, value)| value);
    trace!("option result={result:?}");
    result
}

/// Name a job after its coding agent and judges.
///
/// Parameters: arguments - job command.
///
/// Returns: the title, or None when the command names neither.
fn title_from(arguments: &[String]) -> Option<String> {
    trace!("title_from arguments={arguments:?}");
    let harness = option(arguments, &["harness"]);
    let judges = option(arguments, &["evalAgent", "eval-agent"]);
    let named = harness.is_some() || judges.is_some();
    let result = named.then(|| format!("{} x {}", harness.unwrap_or("harness"), judges.unwrap_or("inherit")));
    trace!("title_from result={result:?}");
    result
}

/// Describe a preset on one line.
///
/// Parameters: preset - preset with at least one job.
///
/// Returns: the number of coding runs, the judges and the description.
pub fn describe(preset: &Preset) -> String {
    trace!("describe preset={preset:?}");
    let first = preset.jobs.first().map(|job| job.args.as_slice()).unwrap_or_default();
    let judges = option(first, &["evalAgent", "eval-agent"]).unwrap_or_default();
    let mut judges: Vec<&str> = judges.split(',').filter(|judge| !judge.is_empty()).collect();
    judges.sort_by_key(|judge| (HARNESSES.iter().position(|known| known == judge).unwrap_or(HARNESSES.len()), *judge));
    judges.dedup();
    let result = format!("[{} coding × judges={}]  {}", preset.jobs.len(), judges.join(","), preset.description);
    trace!("describe result={result}");
    result
}

#[cfg(test)]
#[path = "presets_tests.rs"]
mod tests;
