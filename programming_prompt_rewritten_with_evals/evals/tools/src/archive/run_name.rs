//! Naming a run folder after its settings.

use crate::trace;

/// Longest slug kept.
const MAX_SLUG: usize = 80;
/// Longest task list spelled out in a name.
const MAX_TASKS: usize = 60;

/// The settings that make up a run's folder name.
pub struct RunSettings<'a> {
    pub timestamp: &'a str,
    pub harnesses: &'a [String],
    pub eval_agents: &'a [String],
    pub mode: &'a str,
    pub skills: &'a [String],
    pub separately: bool,
    pub tasks: &'a [String],
    pub attempts: i64,
    pub concurrent: i64,
}

/// Turn text into a safe part of a file name.
///
/// Parameters: value - any text.
///
/// Returns: lower-case letters, digits and `._+-`, or `na` when nothing is left.
fn slug(value: &str) -> String {
    trace!("slug value={value}");
    let mut text = String::new();
    for character in value.trim().to_lowercase().chars() {
        let safe = character.is_ascii_alphanumeric() || "._+".contains(character);
        if safe {
            text.push(character);
        } else if !text.ends_with('-') {
            text.push('-');
        }
    }
    let trimmed = text.trim_matches(['-', '.', '_']);
    let result: String =
        if trimmed.is_empty() { "na".to_owned() } else { trimmed.chars().take(MAX_SLUG).collect() };
    trace!("slug result={result}");
    result
}

/// Join slugs with `+`.
///
/// Parameters: values - texts; empty - result when there are none.
///
/// Returns: the joined text.
fn joined(values: &[String], empty: &str) -> String {
    trace!("joined values={values:?} empty={empty}");
    let slugs: Vec<String> = values.iter().map(|value| slug(value)).collect();
    let result = if slugs.is_empty() { empty.to_owned() } else { slugs.join("+") };
    trace!("joined result={result}");
    result
}

/// Name a run folder.
///
/// Parameters: run - the run's settings.
///
/// Returns: the folder name.
pub fn run_name(run: &RunSettings) -> String {
    trace!("run_name timestamp={}", run.timestamp);
    let mut tasks = joined(run.tasks, "all");
    if tasks.len() > MAX_TASKS {
        tasks = format!("{}-tasks", run.tasks.len());
    }
    let result = [
        run.timestamp.to_owned(),
        format!("harness-{}", joined(run.harnesses, "na")),
        format!("evalagent-{}", joined(run.eval_agents, "inherit")),
        format!("mode-{}", slug(run.mode)),
        format!("skills-{}", joined(run.skills, "all")),
        format!("separately-{}", if run.separately { "yes" } else { "no" }),
        format!("tasks-{tasks}"),
        format!("k{}-n{}", run.attempts, run.concurrent),
    ]
    .join("__");
    trace!("run_name result={result}");
    result
}
