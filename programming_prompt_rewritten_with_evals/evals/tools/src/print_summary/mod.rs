//! Printing every trial's result and the pass rates of a Harbor jobs directory.

mod rewards;
mod tables;
mod trials;

use crate::archive::runtime::{elapsed_seconds, format_runtime, now};
use crate::{json, trace};
use std::fmt::Write;
use std::path::{Path, PathBuf};
use tables::{Tables, rate};
use trials::{Report, Verdict, find_trials};

/// Width of the lines between sections.
const WIDTH: usize = 78;

/// Print the summary of a jobs directory to stderr.
///
/// Parameters: arguments - jobs directory, then optionally the mode and skill list.
///
/// Returns: 0, or 2 without a jobs directory.
pub fn run(arguments: &[String]) -> u8 {
    trace!("print_summary::run arguments={arguments:?}");
    let argument = |index: usize, default: &'static str| {
        arguments.get(index).map_or(default, String::as_str)
    };
    let code = if arguments.is_empty() {
        eprintln!("Usage: print-summary JOBS_ROOT [MODE] [SKILLS_CSV]");
        2
    } else {
        eprint!("{}", summarize(Path::new(argument(0, "")), argument(1, "unknown"), argument(2, "")));
        0
    };
    trace!("print_summary::run result={code}");
    code
}

/// Add a section heading.
///
/// Parameters: out - summary text; title - heading.
///
/// Returns: None.
fn section(out: &mut String, title: &str) {
    trace!("section title={title}");
    let line = "=".repeat(WIDTH);
    let _ = writeln!(out, "\n{line}\n{title}\n{line}");
    trace!("section result=None");
}

/// Describe a run from its nearest metadata.
///
/// Parameters: jobs_root - jobs directory.
///
/// Returns: the run stamp and runtime, each empty when unknown.
fn run_identity(jobs_root: &Path) -> (String, String) {
    trace!("run_identity jobs_root={}", jobs_root.display());
    let run_dir = std::env::var("RUN_DIR").unwrap_or_default();
    let mut places = vec![jobs_root.to_owned(), jobs_root.join(".."), jobs_root.join("../..")];
    if !run_dir.trim().is_empty() {
        places.insert(0, PathBuf::from(run_dir.trim()));
    }
    let meta = places
        .iter()
        .find_map(|place| json::load_object(&place.join("00-meta.json")).filter(|m| !m.is_empty()))
        .unwrap_or_default();
    let stamp = json::present_text(meta.get("timestamp")).unwrap_or_default().trim().to_owned();
    let elapsed = elapsed_seconds(&meta, now(), None);
    let runtime = elapsed.map(|seconds| format_runtime(Some(seconds))).unwrap_or_default();
    trace!("run_identity stamp={stamp} runtime={runtime}");
    (stamp, runtime)
}

/// Repeat the trials worth reading: failures of positive runs, successes of baseline runs.
///
/// Parameters: out - summary text; mode - benchmark mode; reports - every trial.
///
/// Returns: None.
fn highlights(out: &mut String, mode: &str, reports: &[Report]) {
    trace!("highlights mode={mode} reports={}", reports.len());
    let (verdict, title, note) = if mode.starts_with("positive") {
        (Verdict::Fail, "Failed", "above the recap (positive run)")
    } else if mode.starts_with("baseline") {
        (Verdict::Pass, "Successful", "above the recap with source (baseline run)")
    } else {
        return;
    };
    let chosen: Vec<&Report> = reports.iter().filter(|report| report.verdict == verdict).collect();
    section(out, &format!("{title} trials ({}) — reprinted {note}", chosen.len()));
    if chosen.is_empty() {
        out.push_str("  (none)\n");
    }
    for report in chosen {
        out.push_str(&report.render(reports.len()));
    }
    trace!("highlights result=None");
}

/// Build the whole summary.
///
/// Parameters: jobs_root - jobs directory; mode - benchmark mode; skills - skill list.
///
/// Returns: the summary text.
fn summarize(jobs_root: &Path, mode: &str, skills: &str) -> String {
    trace!("summarize jobs_root={} mode={mode} skills={skills}", jobs_root.display());
    let trials = find_trials(jobs_root);
    if trials.is_empty() {
        return format!("No trial records found under {}\n", jobs_root.display());
    }
    let (stamp, runtime) = run_identity(jobs_root);
    let mut identity = String::new();
    for (label, value) in [("run", &stamp), ("runtime", &runtime)] {
        if !value.is_empty() {
            let _ = write!(identity, "{label}={value}  ");
        }
    }
    let mut out = String::new();
    let shown = if skills.is_empty() { "-" } else { skills };
    let count = trials.len();
    section(&mut out, &format!(
        "Trial results ({count}) — {identity}mode={mode} skills={shown} — {}", jobs_root.display()
    ));
    let numbered: Vec<(usize, PathBuf)> = trials.into_iter().enumerate().collect();
    let reports = crate::parallel::map(&numbered, |(index, trial)| Report::load(index + 1, trial, jobs_root));
    let mut tables = Tables::default();
    for report in &reports {
        out.push_str(&report.render(count));
        tables.add(report);
    }
    highlights(&mut out, mode, &reports);
    tables.render(&mut out, mode);
    let line = "-".repeat(WIDTH);
    let excluded = |label: &str, verdict: &Verdict| {
        match reports.iter().filter(|report| report.verdict == *verdict).count() {
            0 => String::new(),
            found => format!("  {label}={found} (excluded from pass_rate)"),
        }
    };
    let total = tables.total();
    let _ = writeln!(
        out,
        "\n{line}\nGRAND TOTAL pass_rate={}  trials={count} scored={}{}{}{}\n{line}",
        if total.1 == 0 { "n/a (no numeric rewards)".to_owned() } else { rate(total) },
        total.1,
        if runtime.is_empty() { String::new() } else { format!("  runtime={runtime}") },
        excluded("rate_limited", &Verdict::RateLimit),
        excluded("infra", &Verdict::Infra),
    );
    trace!("summarize bytes={}", out.len());
    out
}
