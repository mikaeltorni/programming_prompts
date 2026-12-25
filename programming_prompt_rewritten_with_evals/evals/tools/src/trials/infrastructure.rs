//! Recognising trials that broke before they could be scored.

use super::ratelimit::mentions_rate_limit;
use super::{is_complete, outcome, verifier_reports};
use crate::trace;
use crate::{files, json};
use serde_json::Value;
use std::path::Path;

/// Prefix Harbor puts before its exception names.
const ERROR_MODULE: &str = "harbor.trial.errors.";
/// Exception Harbor raises when the agent command fails.
const AGENT_FAILED: &str = "NonZeroAgentExitCodeError";

/// Explain an exception that ended a trial early.
///
/// Parameters: exception - exception name.
///
/// Returns: the reason, or None for other exceptions.
fn timeout_reason(exception: &str) -> Option<&'static str> {
    let result = match exception {
        "AgentTimeoutError" => Some("agent timeout"),
        "AgentSetupTimeoutError" => Some("agent setup timeout"),
        "EnvironmentStartTimeoutError" => Some("environment start timeout"),
        _ => None,
    };
    trace!("timeout_reason exception={exception} result={result:?}");
    result
}

/// Explain a judge error.
///
/// Parameters: error - error saved with the reward.
///
/// Returns: the reason, or None when there is no error or it is a rate limit.
fn judge_reason(error: &str) -> Option<String> {
    let result = match error {
        "" | "ratelimit" | "rate_limit" | "rate-limit" => None,
        "judge_inconsistent" => Some("judge verdict inconsistent".to_owned()),
        "judge_timeout" => Some("judge timeout".to_owned()),
        "judge_cli_error" => Some("judge CLI failed".to_owned()),
        other => Some(format!("judge failure: {other}")),
    };
    trace!("judge_reason error={error} result={result:?}");
    result
}

/// Explain a judge command failure recorded only in the verifier's report.
///
/// Parameters: report - verifier output.
///
/// Returns: the reason, or None when the report shows no such failure.
fn report_reason(report: &str) -> Option<String> {
    trace!("report_reason bytes={}", report.len());
    let lower = report.to_lowercase();
    let has = |needles: &[&str]| needles.iter().any(|needle| lower.contains(needle));
    let from_judge = has(&["rewardkit", "uvx", "agent cli", "--judge", "judge evidence batches"]);
    let result = if !from_judge {
        None
    } else if has(&["timeoutexpired", "timed out after", "shared wall budget"]) {
        judge_reason("judge_timeout")
    } else if has(&["calledprocesserror", "exited with code", "returned non-zero exit status"])
        && !mentions_rate_limit(report)
    {
        judge_reason("judge_cli_error")
    } else {
        None
    };
    trace!("report_reason result={result:?}");
    result
}

/// Explain an exception that Harbor saved for a trial.
///
/// Parameters: trial - trial directory.
///
/// Returns: the reason, or None when no saved exception invalidates the trial.
fn exception_reason(trial: &Path) -> Option<String> {
    trace!("exception_reason trial={}", trial.display());
    let mut agent_failures = Vec::new();
    let mut reason = None;
    for name in ["exception.txt", "20-exception.txt"] {
        let Some(text) = files::read_lossy(&trial.join(name)) else { continue };
        if text.contains("OAuth access token has expired") {
            return Some("agent authentication expired".to_owned());
        }
        let last = text.trim().lines().last().and_then(|line| line.strip_prefix(ERROR_MODULE));
        reason = reason.or_else(|| timeout_reason(last?.split(':').next()?));
        if text.contains(&format!("{ERROR_MODULE}{AGENT_FAILED}:")) {
            agent_failures.push(text);
        }
    }
    for name in ["result.json", "00-trial-result.json"] {
        let payload = json::load_object(&trial.join(name)).unwrap_or_default();
        let Some(Value::Object(info)) = payload.get("exception_info") else { continue };
        let kind = json::present_text(info.get("exception_type")).unwrap_or_default();
        reason = reason.or_else(|| timeout_reason(&kind));
        if kind == AGENT_FAILED {
            agent_failures.extend(json::present_text(info.get("exception_message")));
        }
    }
    let result = reason.or_else(|| {
        let unknown_model = agent_failures.iter().map(|text| text.to_lowercase()).any(|text| {
            text.contains("couldn't set model") && text.contains("unknown model id")
        });
        unknown_model.then_some("configured agent model unavailable")
    });
    trace!("exception_reason result={result:?}");
    result.map(str::to_owned)
}

/// Explain why a trial cannot be scored.
///
/// Parameters: trial - live or archived trial directory.
///
/// Returns: the reason, or None when the trial can be scored.
pub fn failure(trial: &Path) -> Option<String> {
    trace!("failure trial={}", trial.display());
    if let Some(reason) = exception_reason(trial) {
        return Some(reason);
    }
    let mut paths: Vec<_> = ["verifier/reward.json", "01-reward.json", "03-reward.json"]
        .iter()
        .map(|name| trial.join(name))
        .collect();
    paths.extend(files::matching(trial, "03-reward-", ".json").into_iter().map(|(path, _)| path));
    paths.push(trial.join("verifier/reward-details.json"));
    paths.push(trial.join("02-reward-details.json"));
    let payloads: Vec<_> = paths.iter().filter_map(|path| json::load_object(path)).collect();
    let saved = payloads
        .iter()
        .find_map(|payload| judge_reason(&json::present_text(outcome(payload).get("error"))?));
    let result = saved.or_else(|| {
        if payloads.iter().any(is_complete) {
            return None;
        }
        verifier_reports(trial).iter().find_map(|report| report_reason(report))
    });
    trace!("failure result={result:?}");
    result
}

#[cfg(test)]
mod tests {
    use super::failure;
    use std::fs;

    /// Check the reason given for each kind of broken trial.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn archive_broken_trials_name_their_cause() {
        println!("parameters=none");
        let cli = "Command '['uvx', 'rewardkit', '--judge', 'codex']'";
        for (name, content, expected) in [
            ("20-exception.txt", "Traceback:\nharbor.trial.errors.AgentTimeoutError: late\n".to_owned(), Some("agent timeout")),
            ("exception.txt", "harbor.trial.errors.EnvironmentStartTimeoutError: x".into(), Some("environment start timeout")),
            ("20-exception.txt", "UnknownApiError: 401 OAuth access token has expired.".into(), Some("agent authentication expired")),
            ("exception.txt", "harbor.trial.errors.NonZeroAgentExitCodeError: Couldn't set model x: Unknown model id".into(), Some("configured agent model unavailable")),
            ("result.json", r#"{"exception_info": {"exception_type": "AgentSetupTimeoutError"}}"#.into(), Some("agent setup timeout")),
            ("01-reward.json", r#"{"reward": 0, "error": "judge_inconsistent"}"#.into(), Some("judge verdict inconsistent")),
            ("02-reward-details.json", r#"{"reward": {"error": "odd"}}"#.into(), Some("judge failure: odd")),
            ("01-reward.json", r#"{"reward": 0, "error": "ratelimit"}"#.into(), None),
            ("10-test-stdout.txt", format!("CalledProcessError: {cli} returned non-zero exit status 1."), Some("judge CLI failed")),
            ("10-test-stdout.txt", format!("TimeoutExpired: {cli} timed out after 9 seconds"), Some("judge timeout")),
            ("10-test-stdout.txt", "test exited with code 1".into(), None),
        ] {
            let trial = tempfile::tempdir().unwrap();
            fs::write(trial.path().join(name), &content).unwrap();
            assert_eq!(failure(trial.path()).as_deref(), expected, "{name} {content}");
        }
        println!("None");
    }
}
