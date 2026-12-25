//! How long a run took.

use crate::files::{children, name};
use crate::{timestamps, trace};
use chrono::{DateTime, Utc};
use serde_json::{Map, Value};
use std::path::{Path, PathBuf};
use std::time::SystemTime;

/// Runs shorter than this many seconds are checked against their files' times.
const SUSPICIOUS_SECONDS: f64 = 5.0;

/// Read the current time.
///
/// Parameters: none.
///
/// Returns: the time.
pub fn now() -> DateTime<Utc> {
    let now = SystemTime::now().into();
    trace!("now result={now:?}");
    now
}

/// Format a duration as `1h 02m 03s`.
///
/// Parameters: seconds - duration, or None.
///
/// Returns: the text, or `-` without a duration.
#[allow(clippy::cast_possible_truncation, clippy::cast_sign_loss)]
pub fn format_runtime(seconds: Option<f64>) -> String {
    trace!("format_runtime seconds={seconds:?}");
    let result = seconds.map_or_else(
        || "-".to_owned(),
        |seconds| {
            let total = seconds.round_ties_even().max(0.0) as u64;
            format!("{}h {:02}m {:02}s", total / 3600, total / 60 % 60, total % 60)
        },
    );
    trace!("format_runtime result={result}");
    result
}

/// Find when a run's summary or results were last written.
///
/// Parameters: run_dir - run folder.
///
/// Returns: the latest time, or None without such files.
fn last_written(run_dir: &Path) -> Option<DateTime<Utc>> {
    trace!("last_written run_dir={}", run_dir.display());
    let mut paths: Vec<PathBuf> =
        ["01-SUMMARY.txt", "03-COMBINED-SUMMARY.txt"].iter().map(|file| run_dir.join(file)).collect();
    paths.extend(children(&run_dir.join("jobs")).iter().map(|job| job.join("00-job-result.json")));
    let result = paths
        .iter()
        .filter_map(|path| path.metadata().ok()?.modified().ok())
        .max()
        .map(DateTime::from);
    trace!("last_written result={result:?}");
    result
}

/// Measure how long a run took, or has taken so far.
///
/// Parameters: meta - run metadata; now - current time; run_dir - run folder used to
/// check a suspiciously short time, or None.
///
/// Returns: the seconds, or None when the start is unknown.
pub fn elapsed_seconds(
    meta: &Map<String, Value>,
    now: DateTime<Utc>,
    run_dir: Option<&Path>,
) -> Option<f64> {
    trace!("elapsed_seconds now={now:?} run_dir={}", run_dir.map(name).unwrap_or_default());
    let text = |key: &str| meta.get(key).and_then(Value::as_str);
    if let Some(stored) = meta.get("elapsed_sec").and_then(Value::as_f64).filter(|s| *s >= 0.0) {
        return Some(stored);
    }
    let started = text("started_at")
        .and_then(timestamps::parse)
        .or_else(|| timestamps::parse_run_stamp(text("timestamp")?))?;
    let since_start = |end: DateTime<Utc>| (end - started).as_seconds_f64();
    let ended = text("archived_at")
        .or_else(|| text("finished_at"))
        .and_then(timestamps::parse)
        .filter(|ended| *ended > started)
        .unwrap_or(now);
    let mut elapsed = since_start(ended).max(0.0);
    if elapsed < SUSPICIOUS_SECONDS
        && let Some(written) = run_dir.and_then(last_written)
    {
        elapsed = elapsed.max(since_start(written));
    }
    trace!("elapsed_seconds result={elapsed}");
    Some(elapsed)
}

#[cfg(test)]
mod tests {
    use super::{elapsed_seconds, format_runtime};
    use chrono::{Local, NaiveDate, TimeDelta};
    use serde_json::json;

    /// Check runtime text.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn archive_runtime_text_shows_hours_minutes_seconds() {
        println!("parameters=none");
        for (seconds, expected) in [
            (Some(0.0), "0h 00m 00s"),
            (Some(3723.0), "1h 02m 03s"),
            (Some(8103.4), "2h 15m 03s"),
            (Some(-4.0), "0h 00m 00s"),
            (None, "-"),
        ] {
            assert_eq!(format_runtime(seconds), expected);
        }
        println!("None");
    }

    /// Check which saved times decide the runtime.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn archive_runtime_uses_the_best_saved_times() {
        println!("parameters=none");
        let now = "2026-08-16T11:02:03Z".parse().unwrap();
        // The stamp has local time, so build the end the same way.
        let local = NaiveDate::from_ymd_opt(2026, 8, 16).unwrap().and_hms_opt(10, 0, 0).unwrap();
        let stamped = local.and_local_timezone(Local).unwrap() + TimeDelta::seconds(543);
        for (meta, expected) in [
            (json!({"elapsed_sec": 7.5, "started_at": "2026-08-16T10:00:00+00:00"}), Some(7.5)),
            (json!({"started_at": "2026-08-16T10:00:00+00:00"}), Some(3723.0)),
            (json!({"started_at": "2026-08-16T10:00:00Z", "archived_at": "2026-08-16T10:09:03Z"}), Some(543.0)),
            (json!({"started_at": "2026-08-16T10:00:00Z", "archived_at": "2026-08-16T09:00:00Z"}), Some(3723.0)),
            (json!({"timestamp": "2026-08-16_100000_99", "archived_at": stamped.to_rfc3339()}), Some(543.0)),
            (json!({}), None),
        ] {
            assert_eq!(elapsed_seconds(meta.as_object().unwrap(), now, None), expected, "{meta}");
        }
        println!("None");
    }
}
