//! Reading saved times.

use crate::trace;
use chrono::{DateTime, Local, NaiveDateTime, Utc};

/// Read an RFC 3339 time, taking it as UTC when it has no offset.
///
/// Parameters: text - saved time.
///
/// Returns: the time, or None for unreadable text.
pub fn parse(text: &str) -> Option<DateTime<Utc>> {
    trace!("timestamps::parse text={text}");
    let text = text.trim();
    let result = DateTime::parse_from_rfc3339(text)
        .or_else(|_| DateTime::parse_from_rfc3339(&format!("{text}Z")))
        .ok()
        .map(|time| time.to_utc());
    trace!("timestamps::parse result={result:?}");
    result
}

/// Read the local start time out of a run stamp such as `2026-08-16_100000_99`.
///
/// Parameters: stamp - run stamp.
///
/// Returns: the time, or None for another format.
pub fn parse_run_stamp(stamp: &str) -> Option<DateTime<Utc>> {
    trace!("parse_run_stamp stamp={stamp}");
    let mut parts = stamp.trim().split('_');
    let text = format!("{}_{}", parts.next()?, parts.next()?);
    let naive = NaiveDateTime::parse_from_str(&text, "%Y-%m-%d_%H%M%S").ok()?;
    let result = naive.and_local_timezone(Local).earliest().map(|time| time.to_utc());
    trace!("parse_run_stamp result={result:?}");
    result
}

/// Format a time the way run metadata stores it.
///
/// Parameters: time - time to format.
///
/// Returns: RFC 3339 text with microseconds and a `+00:00` offset.
pub fn format(time: DateTime<Utc>) -> String {
    trace!("timestamps::format time={time:?}");
    let result = time.to_rfc3339_opts(chrono::SecondsFormat::Micros, false);
    trace!("timestamps::format result={result}");
    result
}
