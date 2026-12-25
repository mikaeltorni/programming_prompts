//! Reading the rewards and judge explanations saved with a trial.

use crate::files::{matching, name};
use crate::{json, trace};
use serde_json::{Map, Value};
use std::collections::BTreeMap;
use std::path::Path;

/// Judges that may write their own reward file.
const JUDGES: [&str; 3] = ["codex", "cc", "grok"];

/// One judge's answer and explanation.
#[derive(Debug, PartialEq)]
pub struct JudgeNote {
    pub judge: String,
    pub answer: Option<String>,
    pub reason: Option<String>,
}

/// Read a trial's overall reward.
///
/// Parameters: trial - trial directory.
///
/// Returns: the verifier's reward, else the one in the job result, else None.
pub fn trial_reward(trial: &Path) -> Option<f64> {
    trace!("trial_reward trial={}", trial.display());
    let result = file_reward(&trial.join("verifier/reward.json")).or_else(|| job_reward(trial));
    trace!("trial_reward result={result:?}");
    result
}

/// Read the reward in a file.
///
/// Parameters: path - reward file.
///
/// Returns: the reward, or None when missing or not numeric.
fn file_reward(path: &Path) -> Option<f64> {
    trace!("file_reward path={}", path.display());
    let result = json::load_object(path).and_then(|payload| json::number(payload.get("reward")));
    trace!("file_reward result={result:?}");
    result
}

/// Find a trial's reward in its job result, which lists trial names by reward.
///
/// Parameters: trial - trial directory.
///
/// Returns: the reward, or None when not listed.
fn job_reward(trial: &Path) -> Option<f64> {
    trace!("job_reward trial={}", trial.display());
    let job = json::load_object(&trial.with_file_name("result.json"))?;
    let name = name(trial);
    let result = job.get("stats")?["evals"]
        .as_object()?
        .values()
        .filter_map(|stats| stats["reward_stats"]["reward"].as_object())
        .flatten()
        .filter(|(_, trials)| {
            trials.as_array().is_some_and(|trials| trials.iter().any(|trial| *trial == name))
        })
        .find_map(|(reward, _)| reward.trim().parse().ok());
    trace!("job_reward result={result:?}");
    result
}

/// Split a reward file's middle name into skill and judge.
///
/// Parameters: middle - text between `reward-` and `.json`.
///
/// Returns: the skill and judge, or None when no judge is named.
fn split_judge(middle: &str) -> Option<(&str, &str)> {
    let result = JUDGES
        .iter()
        .find_map(|judge| Some((middle.strip_suffix(judge)?.strip_suffix('-')?, *judge)));
    trace!("split_judge middle={middle} result={result:?}");
    result
}

/// Read every numeric `reward-*.json` file except details.
///
/// Parameters: trial - trial directory.
///
/// Returns: the middle names and rewards in name order.
fn reward_files(trial: &Path) -> Vec<(String, f64)> {
    trace!("reward_files trial={}", trial.display());
    let result: Vec<(String, f64)> = matching(&trial.join("verifier"), "reward-", ".json")
        .into_iter()
        .filter(|(_, middle)| middle != "details" && !middle.ends_with("-details"))
        .filter_map(|(path, middle)| Some((middle, file_reward(&path)?)))
        .collect();
    trace!("reward_files result={result:?}");
    result
}

/// Read the detailed outcome in a details file.
///
/// Parameters: trial - trial directory; file - name in the verifier directory.
///
/// Returns: the reward object, or None when missing.
fn details(trial: &Path, file: &str) -> Option<Map<String, Value>> {
    trace!("details trial={} file={file}", trial.display());
    let result = match json::load_object(&trial.join("verifier").join(file))?.remove("reward") {
        Some(Value::Object(reward)) => Some(reward),
        _ => None,
    };
    trace!("details present={}", result.is_some());
    result
}

/// List the criteria objects of an outcome.
///
/// Parameters: reward - reward object.
///
/// Returns: the criteria.
fn criteria(reward: &Map<String, Value>) -> impl Iterator<Item = &Map<String, Value>> {
    trace!("criteria fields={}", reward.len());
    reward.get("criteria").and_then(Value::as_array).into_iter().flatten().filter_map(Value::as_object)
}

/// Read the reward for each skill.
///
/// Parameters: trial - trial directory.
///
/// Returns: rewards by skill, from separate files or else the details file.
pub fn skill_rewards(trial: &Path) -> BTreeMap<String, f64> {
    trace!("skill_rewards trial={}", trial.display());
    let mut result: BTreeMap<String, f64> =
        reward_files(trial).into_iter().filter(|(middle, _)| split_judge(middle).is_none()).collect();
    if result.is_empty() {
        let reward = details(trial, "reward-details.json").unwrap_or_default();
        result = criteria(&reward)
            .filter_map(|item| {
                let skill = item.get("name").filter(|skill| !skill.is_null())?;
                Some((json::text(skill), json::number(item.get("reward"))?))
            })
            .collect();
    }
    trace!("skill_rewards result={result:?}");
    result
}

/// Read the reward each judge gave each skill.
///
/// Parameters: trial - trial directory.
///
/// Returns: rewards by skill and judge, from separate files or else the details file.
pub fn judge_rewards(trial: &Path) -> BTreeMap<(String, String), f64> {
    trace!("judge_rewards trial={}", trial.display());
    let mut result: BTreeMap<(String, String), f64> = reward_files(trial)
        .iter()
        .filter_map(|(middle, value)| {
            let (skill, judge) = split_judge(middle)?;
            Some(((skill.to_owned(), judge.to_owned()), *value))
        })
        .collect();
    if result.is_empty() {
        let reward = details(trial, "reward-details.json").unwrap_or_default();
        for item in criteria(&reward) {
            let Some(skill) = json::present_text(item.get("name")) else { continue };
            let judges = judge_list(item).or_else(|| judge_list(&reward));
            for judge in judges.into_iter().flatten() {
                let value = json::number(judge.get("reward"));
                if let Some((name, value)) = json::present_text(judge.get("agent")).zip(value) {
                    result.insert((skill.clone(), name), value);
                }
            }
        }
    }
    trace!("judge_rewards result={result:?}");
    result
}

/// Read the `eval_agents` list of a criterion or outcome.
///
/// Parameters: holder - object that may hold the list.
///
/// Returns: the list, or None when missing.
fn judge_list(holder: &Map<String, Value>) -> Option<&Vec<Value>> {
    trace!("judge_list fields={}", holder.len());
    holder.get("eval_agents").and_then(Value::as_array)
}

/// Read a criterion's answer and explanation, looking into nested judge output.
///
/// Parameters: item - criterion.
///
/// Returns: the answer and explanation.
fn answer_and_reason(item: &Map<String, Value>) -> (Option<String>, Option<String>) {
    trace!("answer_and_reason fields={}", item.len());
    let answer = |from: &Map<String, Value>| from.get("raw").filter(|raw| !raw.is_null()).map(json::text);
    let mut raw = answer(item);
    let mut reason = json::present_text(item.get("reasoning"));
    if reason.is_none()
        && let Some(nested) = item.get("details").and_then(|details| details["reward"].as_object())
    {
        if let Some(first) = criteria(nested).next() {
            raw = raw.or_else(|| answer(first));
            reason = json::present_text(first.get("reasoning"));
        }
        reason = reason.or_else(|| json::present_text(nested.get("judge_output")));
    }
    trace!("answer_and_reason raw={raw:?} reason={reason:?}");
    (raw, reason)
}

/// Collect every judge's answer and explanation.
///
/// Parameters: trial - trial directory.
///
/// Returns: a note per criterion, each followed by its separate judges' notes.
pub fn judge_notes(trial: &Path) -> Vec<JudgeNote> {
    trace!("judge_notes trial={}", trial.display());
    let reward = details(trial, "reward-details.json").unwrap_or_default();
    let mut notes = Vec::new();
    for item in criteria(&reward) {
        let name = json::present_text(item.get("name")).unwrap_or_else(|| "judge".to_owned());
        let own = details(trial, &format!("reward-{name}-details.json")).unwrap_or_default();
        let first = criteria(&own).next();
        let (mut answer, mut reason) = answer_and_reason(item);
        if reason.is_none()
            && let Some(first) = first
        {
            let nested = answer_and_reason(first);
            answer = answer.or(nested.0);
            reason = nested.1;
        }
        notes.push(JudgeNote { judge: name.clone(), answer, reason });
        let judges = judge_list(item).or_else(|| judge_list(&own)).or_else(|| judge_list(first?));
        for judge in judges.into_iter().flatten() {
            if let Some(agent) = json::present_text(judge.get("agent")) {
                notes.push(JudgeNote {
                    judge: format!("{name}/{agent}"),
                    answer: judge.get("raw").filter(|raw| !raw.is_null()).map(json::text),
                    reason: json::present_text(judge.get("reasoning")),
                });
            }
        }
    }
    trace!("judge_notes count={}", notes.len());
    notes
}
