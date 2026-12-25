//! Recognising trials a provider's rate limit or quota stopped.

use super::{is_complete, outcome, verifier_reports};
use crate::trace;
use crate::{files, json};
use regex::RegexSet;
use serde_json::Value;
use std::path::Path;
use std::sync::LazyLock;

/// Rate-limit wording. The judge in `verifier/llm_judge/ratelimit.py` uses the same list.
const RATE_LIMIT_PATTERNS: [&str; 10] = [
    r"\b(?:api)?rate_?limit_?error\b",
    r"\brate[ -]limit(?:ed|ing)?\b",
    r"\btoo many requests\b",
    r"\b(?:http(?: error| status)?|status(?: code)?|error code)\s*[:=]?\s*429\b",
    r"\braw\s*=\s*ratelimit\b",
    r#""(?:raw|error|type)"\s*:\s*"(?:ratelimit|rate_limit(?:_error)?)""#,
    r#""ratelimit"\s*:\s*true\b"#,
    r"\bfailed due to ratelimit\b",
    r"\busage[ _]limit[ _]reached\b",
    r"\bhit your usage limit\b",
];
/// Exhausted-credit wording, also shared with the judge.
const CREDIT_NEEDLES: [&str; 3] =
    ["out of credits", "ask your workspace owner to refill", "grok build usage balance exhausted"];

static RATE_LIMITS: LazyLock<RegexSet> =
    LazyLock::new(|| RegexSet::new(RATE_LIMIT_PATTERNS).expect("valid patterns"));

/// Check for wording that says credits ran out.
///
/// Parameters: lower - lower-case text.
///
/// Returns: true when found.
fn has_credit_exhaustion(lower: &str) -> bool {
    let result = CREDIT_NEEDLES.iter().any(|needle| lower.contains(needle));
    trace!("has_credit_exhaustion bytes={} result={result}", lower.len());
    result
}

/// Check for wording that says a provider refused more requests.
///
/// Parameters: text - provider or judge output.
///
/// Returns: true when found.
pub fn mentions_rate_limit(text: &str) -> bool {
    trace!("mentions_rate_limit bytes={}", text.len());
    let lower = text.to_lowercase();
    let result = has_credit_exhaustion(&lower) || RATE_LIMITS.is_match(&lower);
    trace!("mentions_rate_limit result={result}");
    result
}

/// Read the errors Codex reported and never recovered from.
///
/// Parameters: trial - trial directory.
///
/// Returns: the error events after the last completed turn of each log.
fn codex_failures(trial: &Path) -> Vec<String> {
    trace!("codex_failures trial={}", trial.display());
    let mut failures = Vec::new();
    for name in ["agent/codex.txt", "logs/agent/codex.txt"] {
        let mut pending = Vec::new();
        for line in files::read_lossy(&trial.join(name)).unwrap_or_default().lines() {
            let Ok(event) = serde_json::from_str::<Value>(line) else { continue };
            match event["type"].as_str() {
                Some("error" | "turn.failed") => pending.push(event.to_string()),
                Some("turn.completed") => pending.clear(),
                _ => {}
            }
        }
        failures.append(&mut pending);
    }
    trace!("codex_failures count={}", failures.len());
    failures
}

/// Decide whether a rate limit or quota stopped a trial.
///
/// Parameters: trial - live or archived trial directory.
///
/// Returns: true when the trial must not be scored.
pub fn is_limited(trial: &Path) -> bool {
    trace!("is_limited trial={}", trial.display());
    let payloads: Vec<_> = [
        "01-reward.json",
        "verifier/reward.json",
        "02-reward-details.json",
        "verifier/reward-details.json",
    ]
    .iter()
    .filter_map(|name| json::load_object(&trial.join(name)))
    .collect();
    let flagged = payloads.iter().map(outcome).any(|details| {
        let error = json::present_text(details.get("error")).unwrap_or_default().to_lowercase();
        details.get("ratelimit") == Some(&Value::Bool(true))
            || error.contains("ratelimit")
            || error == "rate_limit"
            || error == "rate-limit"
    });
    // A full reward means the agent recovered, whatever its logs say.
    let result = flagged
        || !payloads.iter().any(is_complete)
            && (verifier_reports(trial).iter().any(|text| mentions_rate_limit(text))
                || codex_failures(trial).iter().any(|text| mentions_rate_limit(text))
                || agent_log_reports_limit(trial));
    trace!("is_limited result={result}");
    result
}

/// Check Harbor's own logs for a rate-limit error or exhausted credits.
///
/// Parameters: trial - trial directory.
///
/// Returns: true when found.
fn agent_log_reports_limit(trial: &Path) -> bool {
    trace!("agent_log_reports_limit trial={}", trial.display());
    let result =
        ["exception.txt", "20-exception.txt", "trial.log", "21-trial.log", "logs/agent/21-trial.log"]
            .iter()
            .filter_map(|name| files::read_lossy(&trial.join(name)))
            .any(|text| {
                text.contains("ApiRateLimitError") || has_credit_exhaustion(&text.to_lowercase())
            });
    trace!("agent_log_reports_limit result={result}");
    result
}

#[cfg(test)]
mod tests {
    use super::{CREDIT_NEEDLES, RATE_LIMIT_PATTERNS, is_limited};
    use std::fs;

    /// Check that the judge, which runs in the trial container, uses the same wording.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn archive_judge_and_host_share_rate_limit_wording() {
        println!("parameters=none");
        let judge =
            include_str!("../../../verifier/llm_judge/ratelimit.py").replace("\\'", "'");
        for wording in RATE_LIMIT_PATTERNS.iter().chain(&CREDIT_NEEDLES) {
            assert!(judge.contains(wording), "{wording}");
        }
        assert_eq!(judge.matches(r"\b").count(), RATE_LIMIT_PATTERNS.concat().matches(r"\b").count());
        println!("None");
    }

    /// Check which saved files mark a trial as limited.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn archive_only_provider_failures_mark_a_trial_limited() {
        println!("parameters=none");
        let quota = r#"{"type":"error","message":"You've hit your usage limit."}"#;
        let retry = r#"{"type":"error","message":"last status: 429 Too Many Requests"}"#;
        let completed = r#"{"type":"turn.completed"}"#;
        let coding_429 = "Classified failed command as ApiRateLimitError\n";
        let codex = "agent/codex.txt";
        for (reward, name, content, expected) in [
            (r#"{"reward": 0.0, "ratelimit": true}"#, "note", String::new(), true),
            (r#"{"reward": {"error": "rate_limit"}}"#, "note", String::new(), true),
            ("{}", "verifier/test-stdout.txt", "ERROR: You’ve hit your usage limit.".into(), true),
            ("{}", "verifier/test-stdout.txt", r#"Agent CLI 'claude' exited with code 1: {"is_error":[REDACTED]}"#.into(), false),
            ("{}", codex, format!("{retry}\n{completed}"), false),
            ("{}", codex, format!("{completed}\n{quota}\n"), true),
            ("{}", codex, quota.replace("error", "turn.failed"), true),
            ("{}", codex, quota.replace("\"error\"", "\"item.completed\""), false),
            ("{}", codex, r#"{"type":"error","message":"invalid configuration"}"#.into(), false),
            (r#"{"reward": 0.0}"#, "21-trial.log", coding_429.into(), true),
            (r#"{"reward": 1.0}"#, "21-trial.log", coding_429.into(), false),
            (r#"{"reward": 0.0}"#, "20-exception.txt", "You are out of credits".into(), true),
        ] {
            let trial = tempfile::tempdir().unwrap();
            fs::write(trial.path().join("01-reward.json"), reward).unwrap();
            let file = trial.path().join(name);
            fs::create_dir_all(file.parent().unwrap()).unwrap();
            fs::write(file, &content).unwrap();
            assert_eq!(is_limited(trial.path()), expected, "{reward} {name} {content}");
        }
        println!("None");
    }
}
