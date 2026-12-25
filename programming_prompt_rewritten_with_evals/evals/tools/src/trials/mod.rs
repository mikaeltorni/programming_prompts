//! Judging whether a trial's outcome can be scored.

pub mod infrastructure;
pub mod ratelimit;

use crate::trace;
use crate::{files, json};
use serde_json::{Map, Value};
use std::path::Path;

/// Read the verifier reports of a live or archived trial.
///
/// Parameters: trial - trial directory.
///
/// Returns: the text of each report that exists.
fn verifier_reports(trial: &Path) -> Vec<String> {
    trace!("verifier_reports trial={}", trial.display());
    let reports: Vec<String> = [
        "10-test-stdout.txt",
        "verifier/10-test-stdout.txt",
        "verifier/test-stdout.txt",
        "logs/verifier/test-stdout.txt",
    ]
    .iter()
    .filter_map(|name| files::read_lossy(&trial.join(name)))
    .collect();
    trace!("verifier_reports count={}", reports.len());
    reports
}

/// Pick the part of a reward file that holds the judge's outcome.
///
/// Parameters: payload - reward file content.
///
/// Returns: the nested reward object, or the whole content.
fn outcome(payload: &Map<String, Value>) -> &Map<String, Value> {
    trace!("outcome fields={}", payload.len());
    payload.get("reward").and_then(Value::as_object).unwrap_or(payload)
}

/// Check whether a reward file records full success.
///
/// Parameters: payload - reward file content.
///
/// Returns: true for a reward of at least 1.
fn is_complete(payload: &Map<String, Value>) -> bool {
    let result = json::number(payload.get("reward")).is_some_and(|score| score >= 1.0);
    trace!("is_complete payload={payload:?} result={result}");
    result
}
