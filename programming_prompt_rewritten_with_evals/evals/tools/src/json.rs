//! Reading JSON that agents and judges wrote, tolerating small damage.

use crate::trace;
use regex::Regex;
use serde_json::{Map, Value};
use std::path::Path;
use std::sync::LazyLock;

/// A reward that Harbor's secret filter replaced; only `1` or `1.0` match its secrets.
static REDACTED_REWARD: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r#"("reward"\s*:\s*)\[REDACTED\](\.0\b)?"#).expect("valid pattern")
});

/// Load a JSON object, restoring redacted rewards.
///
/// Parameters: path - JSON file.
///
/// Returns: the object, or None when missing or invalid.
pub fn load_object(path: &Path) -> Option<Map<String, Value>> {
    trace!("load_object path={}", path.display());
    let text = std::fs::read_to_string(path).ok()?;
    let result = match serde_json::from_str(&REDACTED_REWARD.replace_all(&text, "${1}1${2}")) {
        Ok(Value::Object(object)) => Some(object),
        _ => None,
    };
    trace!("load_object present={}", result.is_some());
    result
}

/// Read a number stored as a JSON number, boolean or numeric text.
///
/// Parameters: value - JSON value, or None.
///
/// Returns: the number, or None for anything else.
pub fn number(value: Option<&Value>) -> Option<f64> {
    trace!("json::number value={value:?}");
    let result = match value? {
        Value::Number(number) => number.as_f64(),
        Value::Bool(flag) => Some(f64::from(u8::from(*flag))),
        Value::String(text) => text.trim().parse().ok(),
        _ => None,
    };
    trace!("json::number result={result:?}");
    result
}

/// Write a value as text, with `True` and `False` for booleans.
///
/// Parameters: value - JSON value.
///
/// Returns: the text; strings keep no quotes.
pub fn text(value: &Value) -> String {
    trace!("json::text value={value}");
    let result = match value {
        Value::String(text) => text.clone(),
        Value::Bool(true) => "True".to_owned(),
        Value::Bool(false) => "False".to_owned(),
        other => other.to_string(),
    };
    trace!("json::text result={result}");
    result
}

/// Write a value as text unless it is empty.
///
/// Parameters: value - JSON value, or None.
///
/// Returns: the text, or None for null, false, zero and empty values.
pub fn present_text(value: Option<&Value>) -> Option<String> {
    trace!("present_text value={value:?}");
    let value = value?;
    let empty = match value {
        Value::Null | Value::Bool(false) => true,
        Value::Number(number) => number.as_f64() == Some(0.0),
        Value::String(text) => text.is_empty(),
        Value::Array(items) => items.is_empty(),
        Value::Object(fields) => fields.is_empty(),
        Value::Bool(true) => false,
    };
    let result = (!empty).then(|| text(value));
    trace!("present_text result={result:?}");
    result
}
