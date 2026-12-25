//! Scoring an archived run.

use crate::files::{children, matching, name};
use crate::trials::{infrastructure, ratelimit};
use crate::{json, trace};
use std::collections::BTreeMap;
use std::path::Path;

/// Passed and total counts by skill or task.
pub type Rates = BTreeMap<String, (usize, usize)>;

/// The outcome counts of one run.
#[derive(Default)]
pub struct Scores {
    pub trials: usize,
    pub scored: usize,
    pub passed: usize,
    pub limited: usize,
    pub broken: usize,
    pub skills: Rates,
    pub tasks: Rates,
}

/// Read the reward in a file.
///
/// Parameters: path - reward file.
///
/// Returns: the reward, or None when missing or not numeric.
fn reward(path: &Path) -> Option<f64> {
    trace!("reward path={}", path.display());
    let result = json::load_object(path).and_then(|payload| json::number(payload.get("reward")));
    trace!("reward result={result:?}");
    result
}

/// Count one result.
///
/// Parameters: rates - counts to update; key - skill or task; value - reward.
///
/// Returns: None.
fn count(rates: &mut Rates, key: String, value: f64) {
    trace!("count key={key} value={value}");
    let (passed, total) = rates.entry(key).or_default();
    *passed += usize::from(value >= 1.0);
    *total += 1;
    trace!("count result=None");
}

/// Score every trial of a run, leaving out rate-limited and broken ones.
///
/// Parameters: run_dir - run folder.
///
/// Returns: the counts.
pub fn score_run(run_dir: &Path) -> Scores {
    trace!("score_run run_dir={}", run_dir.display());
    let mut scores = Scores::default();
    let jobs = children(&run_dir.join("jobs"));
    for trial in jobs.iter().flat_map(|job| children(&job.join("trials"))).filter(|t| t.is_dir()) {
        scores.trials += 1;
        if ratelimit::is_limited(&trial) {
            scores.limited += 1;
            continue;
        }
        let value = reward(&trial.join("01-reward.json"));
        let Some(value) = value.filter(|_| infrastructure::failure(&trial).is_none()) else {
            scores.broken += 1;
            continue;
        };
        scores.scored += 1;
        scores.passed += usize::from(value >= 1.0);
        let task = name(&trial).split("__").next().unwrap_or_default().to_owned();
        count(&mut scores.tasks, task, value);
        for (path, skill) in matching(&trial, "03-reward-", ".json") {
            // Names with a dash hold details or one judge's result.
            if let Some(value) = reward(&path).filter(|_| !skill.contains('-')) {
                count(&mut scores.skills, skill, value);
            }
        }
    }
    trace!("score_run trials={} scored={} passed={}", scores.trials, scores.scored, scores.passed);
    scores
}
