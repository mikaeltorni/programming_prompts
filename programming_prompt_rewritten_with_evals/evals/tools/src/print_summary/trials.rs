//! Finding trials and describing each one.

use super::rewards::{JudgeNote, judge_notes, judge_rewards, skill_rewards, trial_reward};
use crate::files::{files_below, name, read_lossy};
use crate::trace;
use crate::trials::{infrastructure, ratelimit};
use std::collections::BTreeMap;
use std::fmt::Write;
use std::path::{Path, PathBuf};

/// Directory-name starts that identify each harness, as in `harbor_agents/harness_registry.py`.
const HARNESS_PREFIXES: [(&str, &str); 4] =
    [("codex-", "codex"), ("cc-", "cc"), ("claude", "cc"), ("grok-", "grok")];

/// How a trial ended.
#[derive(PartialEq)]
pub enum Verdict {
    Pass,
    Fail,
    RateLimit,
    Infra,
}

/// Everything the summary shows about one trial.
pub struct Report {
    index: usize,
    pub harness: &'static str,
    pub name: String,
    pub verdict: Verdict,
    pub score: Option<f64>,
    problem: Option<String>,
    pub skills: BTreeMap<String, f64>,
    pub judges: BTreeMap<(String, String), f64>,
    notes: Vec<JudgeNote>,
    sources: Vec<(String, String)>,
}

/// Find every trial, including ones that ended before they were judged.
///
/// Parameters: jobs_root - jobs directory.
///
/// Returns: the trial directories in path order.
pub fn find_trials(jobs_root: &Path) -> Vec<PathBuf> {
    trace!("find_trials jobs_root={}", jobs_root.display());
    // A project under `artifacts` may hold files with the same names.
    let mut trials: Vec<PathBuf> = files_below(jobs_root, "artifacts")
        .iter()
        .filter_map(|path| {
            let parent = path.parent()?;
            let started = || parent.join("trial.log").is_file() || parent.join("exception.txt").is_file();
            match name(path).as_str() {
                "config.json" if started() => Some(parent),
                "reward.json" if name(parent) == "verifier" => parent.parent(),
                _ => None,
            }
            .map(Path::to_owned)
        })
        .collect();
    trials.sort();
    trials.dedup();
    trace!("find_trials count={}", trials.len());
    trials
}

/// Identify the harness that ran a trial.
///
/// Parameters: trial - trial directory; jobs_root - jobs directory.
///
/// Returns: the harness, or `unknown`.
fn harness_of(trial: &Path, jobs_root: &Path) -> &'static str {
    trace!("harness_of trial={}", trial.display());
    let below = trial.strip_prefix(jobs_root).unwrap_or(trial);
    let places = below.iter().take(1).chain(trial.parent().and_then(Path::file_name)).chain(trial.iter());
    let result = places
        .filter_map(|place| {
            let place = place.to_string_lossy();
            HARNESS_PREFIXES.iter().find(|(prefix, _)| place.starts_with(prefix))
        })
        .next()
        .map_or("unknown", |(_, harness)| *harness);
    trace!("harness_of result={result}");
    result
}

/// Format a reward with up to six significant digits.
///
/// Parameters: value - reward.
///
/// Returns: the text without trailing zeros.
fn short_number(value: f64) -> String {
    trace!("short_number value={value}");
    #[allow(clippy::cast_possible_truncation, clippy::cast_sign_loss)]
    let decimals = (5.0 - value.abs().max(1e-4).log10().floor()).clamp(0.0, 9.0) as usize;
    let text = format!("{value:.decimals$}");
    let result = if text.contains('.') { text.trim_end_matches('0').trim_end_matches('.') } else { &text };
    trace!("short_number result={result}");
    result.to_owned()
}

impl Report {
    /// Read one trial.
    ///
    /// Parameters: index - position in the summary; trial - trial directory;
    /// jobs_root - jobs directory.
    ///
    /// Returns: the report.
    pub fn load(index: usize, trial: &Path, jobs_root: &Path) -> Self {
        trace!("Report::load index={index} trial={}", trial.display());
        let reward = trial_reward(trial);
        let (verdict, problem) = if ratelimit::is_limited(trial) {
            (Verdict::RateLimit, Some("failed due to ratelimit".to_owned()))
        } else if let Some(problem) = infrastructure::failure(trial) {
            (Verdict::Infra, Some(problem))
        } else {
            match reward {
                None => (Verdict::Infra, Some("missing numeric reward".to_owned())),
                Some(reward) if reward >= 1.0 => (Verdict::Pass, None),
                Some(_) => (Verdict::Fail, None),
            }
        };
        let artifacts = trial.join("artifacts");
        let sources = files_below(&artifacts, "")
            .iter()
            .filter(|path| name(path).ends_with(".py"))
            .filter_map(|path| {
                let relative = path.strip_prefix(&artifacts).unwrap_or(path);
                Some((relative.display().to_string(), read_lossy(path)?.trim_end().to_owned()))
            })
            .collect();
        let report = Self {
            index,
            harness: harness_of(trial, jobs_root),
            name: name(trial),
            score: reward.filter(|_| problem.is_none()),
            verdict,
            problem,
            skills: skill_rewards(trial),
            judges: judge_rewards(trial),
            notes: judge_notes(trial),
            sources,
        };
        trace!("Report::load name={} score={:?}", report.name, report.score);
        report
    }

    /// Read the task from the trial's name.
    ///
    /// Parameters: self - report.
    ///
    /// Returns: the task.
    pub fn task(&self) -> &str {
        let result = self.name.split("__").next().unwrap_or_default();
        trace!("Report::task name={} result={result}", self.name);
        result
    }

    /// Describe the trial.
    ///
    /// Parameters: self - report; total - trials in the summary.
    ///
    /// Returns: the text.
    pub fn render(&self, total: usize) -> String {
        trace!("Report::render name={} total={total}", self.name);
        let verdict = match self.verdict {
            Verdict::Pass => "PASS",
            Verdict::Fail => "FAIL",
            Verdict::RateLimit => "RATELIMIT",
            Verdict::Infra => "INFRA",
        };
        let reward = self.score.map_or_else(|| "n/a".to_owned(), short_number);
        let mut out = format!(
            "\n[{}/{total}] [{}] {}  {verdict}  reward={reward}\n",
            self.index, self.harness, self.name
        );
        if let Some(problem) = &self.problem {
            let _ = writeln!(out, "  {problem} (excluded from pass_rate)");
            return out;
        }
        let skills: Vec<String> =
            self.skills.iter().map(|(skill, value)| format!("{skill}={}", short_number(*value))).collect();
        let judges: Vec<String> = self
            .judges
            .iter()
            .map(|((skill, judge), value)| format!("{skill}/{judge}={}", short_number(*value)))
            .collect();
        for (label, values) in [("per-skill", skills), ("per-evalAgent", judges)] {
            if !values.is_empty() {
                let _ = writeln!(out, "  {label}: {}", values.join(", "));
            }
        }
        for JudgeNote { judge, answer, reason } in &self.notes {
            if let Some(answer) = answer {
                let _ = writeln!(out, "  judge[{judge}] answer: {answer}");
            }
            if let Some(reason) = reason {
                let _ = writeln!(out, "  judge[{judge}] reason: {reason}");
            } else if answer.is_some() {
                let _ = writeln!(out, "  judge[{judge}] reason: (none recorded)");
            }
        }
        for (file, source) in &self.sources {
            let _ = writeln!(out, "  {file}:");
            for line in source.lines() {
                let _ = writeln!(out, "    {line}");
            }
        }
        if self.sources.is_empty() {
            out.push_str("  source: (no *.py artifacts downloaded)\n");
        }
        trace!("Report::render bytes={}", out.len());
        out
    }
}

#[cfg(test)]
mod tests {
    use super::{HARNESS_PREFIXES, harness_of, short_number};
    use std::path::Path;

    /// Check harness names, and that Harbor's own registry uses the same prefixes.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn print_summary_recognises_harness_directories() {
        println!("parameters=none");
        let registry = include_str!("../../../harbor_agents/harness_registry.py");
        for (prefix, harness) in HARNESS_PREFIXES {
            assert!(registry.contains(&format!("\"{prefix}\"")), "{prefix}");
            let trial = format!("/jobs/{prefix}skills/todo__a");
            assert_eq!(harness_of(Path::new(&trial), Path::new("/jobs")), harness);
        }
        assert_eq!(harness_of(Path::new("/jobs/x/todo__a"), Path::new("/jobs")), "unknown");
        println!("None");
    }

    /// Check reward text.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn print_summary_shortens_rewards() {
        println!("parameters=none");
        for (value, expected) in
            [(1.0, "1"), (0.0, "0"), (0.5, "0.5"), (1.0 / 3.0, "0.333333"), (12.345_678_9, "12.3457"), (100.0, "100")]
        {
            assert_eq!(short_number(value), expected);
        }
        println!("None");
    }
}
