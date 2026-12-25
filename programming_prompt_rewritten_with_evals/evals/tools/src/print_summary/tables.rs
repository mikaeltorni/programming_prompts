//! Pass-rate tables of a summary.

use super::section;
use super::trials::Report;
use crate::trace;
use std::collections::BTreeMap;
use std::fmt::Write;

/// Passed and total trials.
pub type Tally = (usize, usize);

/// Pass rates by label parts.
type Table = BTreeMap<Vec<String>, Tally>;

/// Every pass-rate table.
#[derive(Default)]
pub struct Tables {
    harness: Table,
    judge: Table,
    harness_judge: Table,
    harness_judge_skill: Table,
    harness_skill: Table,
    harness_task: Table,
    harness_task_skill: Table,
    skill: Table,
    task: Table,
}

/// Format a pass rate.
///
/// Parameters: tally - passed and total trials.
///
/// Returns: text such as `1/2 (50.0%)`, or `n/a` without trials.
#[allow(clippy::cast_precision_loss)]
pub fn rate((passed, total): Tally) -> String {
    trace!("rate passed={passed} total={total}");
    let result = if total == 0 {
        "n/a".to_owned()
    } else {
        format!("{passed}/{total} ({:.1}%)", 100.0 * passed as f64 / total as f64)
    };
    trace!("rate result={result}");
    result
}

/// Count one reward.
///
/// Parameters: table - table to update; key - label parts; value - reward.
///
/// Returns: None.
fn count(table: &mut Table, key: &[&str], value: f64) {
    trace!("count key={key:?} value={value}");
    let (passed, total) = table.entry(key.iter().map(|part| (*part).to_owned()).collect()).or_default();
    *passed += usize::from(value >= 1.0);
    *total += 1;
    trace!("count result=None");
}

impl Tables {
    /// Count one trial; trials without a score change nothing.
    ///
    /// Parameters: self - tables; report - trial.
    ///
    /// Returns: None.
    pub fn add(&mut self, report: &Report) {
        trace!("Tables::add trial={}", report.name);
        let Some(reward) = report.score else { return };
        let (harness, task) = (report.harness, report.task());
        count(&mut self.harness, &[harness], reward);
        count(&mut self.task, &[task], reward);
        count(&mut self.harness_task, &[harness, task], reward);
        for (skill, value) in &report.skills {
            count(&mut self.skill, &[skill], *value);
            count(&mut self.harness_skill, &[harness, skill], *value);
            count(&mut self.harness_task_skill, &[harness, task, skill], *value);
        }
        for ((skill, judge), value) in &report.judges {
            let label = format!("evalAgent={judge}");
            count(&mut self.judge, &[judge], *value);
            count(&mut self.harness_judge, &[harness, &label], *value);
            count(&mut self.harness_judge_skill, &[harness, &label, skill], *value);
        }
        trace!("Tables::add result=None");
    }

    /// Add up every scored trial.
    ///
    /// Parameters: self - tables.
    ///
    /// Returns: passed and total trials.
    pub fn total(&self) -> Tally {
        trace!("Tables::total harnesses={}", self.harness.len());
        let result = self.harness.values().fold((0, 0), |sum, tally| (sum.0 + tally.0, sum.1 + tally.1));
        trace!("Tables::total result={result:?}");
        result
    }

    /// Add every table to a summary.
    ///
    /// Parameters: self - tables; out - summary text; mode - benchmark mode.
    ///
    /// Returns: None.
    pub fn render(&self, out: &mut String, mode: &str) {
        trace!("Tables::render mode={mode}");
        // Judge and skill tables only appear when a judge or skill was scored.
        for (title, table, optional) in [
            ("By harness", &self.harness, false),
            ("By eval agent", &self.judge, true),
            ("By harness × eval agent", &self.harness_judge, true),
            ("By harness × eval agent × skill", &self.harness_judge_skill, true),
            ("By harness × skill", &self.harness_skill, false),
            ("By harness × coding task", &self.harness_task, false),
            ("By harness × task × skill", &self.harness_task_skill, false),
            ("By skill judge — all harnesses", &self.skill, true),
            ("By coding task — all harnesses", &self.task, false),
        ] {
            if optional && table.is_empty() {
                continue;
            }
            section(out, &format!("{title} (mode={mode})"));
            for (labels, tally) in table {
                let _ = writeln!(out, "  {}: {}", labels.join(" / "), rate(*tally));
            }
        }
        if self.harness.len() > 1 {
            section(out, "Harness comparison (same mode/skills/tasks)");
            let _ = writeln!(out, "  {:<10} {:<22} {:>7} {:>7}", "harness", "pass_rate", "passed", "total");
            for (labels, tally) in &self.harness {
                let _ = writeln!(out, "  {:<10} {:<22} {:>7} {:>7}", labels[0], rate(*tally), tally.0, tally.1);
            }
        }
        trace!("Tables::render result=None");
    }
}
