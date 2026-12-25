//! Recognising Harbor's trial networks and the ones left behind.

use crate::trace;
use chrono::{DateTime, Utc};

/// Ending Docker Compose gives every trial network.
const NETWORK_SUFFIX: &str = "__env_default";
/// Seconds an empty network is kept, so a starting trial does not lose it.
const GRACE_SECONDS: f64 = 60.0;

/// Recognise a trial network.
///
/// Parameters: name - network name.
///
/// Returns: true for a trial network.
pub fn is_trial_network(name: &str) -> bool {
    trace!("is_trial_network name={name}");
    let result = name.ends_with(NETWORK_SUFFIX);
    trace!("is_trial_network result={result}");
    result
}

/// Decide whether a trial network was left behind.
///
/// Parameters: name - network name; containers - attached containers;
/// created - Docker creation time; now - current time.
///
/// Returns: true for an empty trial network older than the grace period or of unknown age.
pub fn is_stale_network(name: &str, containers: usize, created: &str, now: DateTime<Utc>) -> bool {
    trace!("is_stale_network name={name} containers={containers} created={created} now={now:?}");
    let old = age_seconds(created, now).is_none_or(|age| age >= GRACE_SECONDS);
    let result = is_trial_network(name) && containers == 0 && old;
    trace!("is_stale_network result={result}");
    result
}

/// Measure how long ago Docker created a network.
///
/// Parameters: created - RFC 3339 time, read as UTC without an offset; now - current time.
///
/// Returns: the age, at least 0, or None for unreadable text.
fn age_seconds(created: &str, now: DateTime<Utc>) -> Option<f64> {
    trace!("age_seconds created={created} now={now:?}");
    let text = created.trim();
    let stamp = DateTime::parse_from_rfc3339(text)
        .or_else(|_| DateTime::parse_from_rfc3339(&format!("{text}Z")))
        .ok()?;
    let age = (now - stamp.with_timezone(&Utc)).as_seconds_f64().max(0.0);
    trace!("age_seconds result={age}");
    Some(age)
}

#[cfg(test)]
mod tests {
    use super::{age_seconds, is_stale_network, is_trial_network};
    use chrono::{DateTime, Utc};

    /// Check which networks count as stale.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn stale_networks_are_old_empty_trial_networks() {
        println!("parameters=none");
        let now: DateTime<Utc> = "2026-08-16T20:00:00Z".parse().unwrap();
        let trial = "calculator__abc__env_default";
        for (name, containers, created, expected) in [
            (trial, 0, "2026-08-16T18:17:51.123456789Z", true),
            (trial, 0, "2026-08-16T19:59:50.000000000Z", false),
            (trial, 1, "2026-08-16T18:17:51Z", false),
            (trial, 0, "2026-08-16T21:59:50+02:00", false),
            (trial, 0, "2026-08-16T19:59:50", false),
            (trial, 0, "2026-08-16T19:59:00Z", true),
            (trial, 0, "", true),
            ("bridge", 0, "2026-08-16T18:17:51Z", false),
        ] {
            let got = is_stale_network(name, containers, created, now);
            assert_eq!(got, expected, "{name} {containers} {created}");
        }
        assert!(is_trial_network("todo__rj6kp52__env_default"));
        assert_eq!(age_seconds("2026-08-16T20:01:00Z", now), Some(0.0));
        println!("None");
    }
}
