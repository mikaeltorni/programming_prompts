//! The aligned text table in `RESULTS.txt`.

use crate::trace;
use std::collections::{BTreeMap, BTreeSet};

/// Text between columns.
const SEPARATOR: &str = " | ";
/// Columns every row has.
const FIXED: [&str; 15] = [
    "Run", "Pass", "Runtime", "Mode", "Harness", "Judge", "Skills", "Tasks", "k", "n", "Sep",
    "Trials", "Scored", "RateLimit", "Infra",
];
/// Skill columns in display order; other names follow them.
const SKILLS: [&str; 8] =
    ["srp", "commenting", "logging", "worktree", "commits", "debug", "docs", "logging-vague"];
/// Task columns in display order, after every skill.
const TASKS: [&str; 8] =
    ["bank", "calculator", "counter", "greeter", "shop", "stats", "temperature", "todo"];
/// Columns that hold text; the others are aligned right.
const TEXT_COLUMNS: [&str; 8] =
    ["Run", "Runtime", "Mode", "Harness", "Judge", "Skills", "Tasks", "Sep"];

/// Cell text by column name.
pub type Row = BTreeMap<String, String>;

/// Choose the columns that show every value.
///
/// Parameters: rows - table rows.
///
/// Returns: the column names in display order.
fn columns(rows: &[Row]) -> Vec<&str> {
    trace!("columns rows={}", rows.len());
    let mut extra: BTreeSet<&str> = rows.iter().flat_map(|row| row.keys().map(String::as_str)).collect();
    let mut take = |names: &[&'static str]| -> Vec<&str> {
        names.iter().copied().filter(|name| extra.remove(name)).collect()
    };
    let (_, skills, tasks) = (take(&FIXED), take(&SKILLS), take(&TASKS));
    let result = [FIXED.to_vec(), skills, extra.into_iter().collect(), tasks].concat();
    trace!("columns result={result:?}");
    result
}

/// Write rows as an aligned table, with `-` where a row has no value.
///
/// Parameters: rows - table rows in display order.
///
/// Returns: the table text.
pub fn render(rows: &[Row]) -> String {
    trace!("render rows={}", rows.len());
    let columns = columns(rows);
    let mut lines = vec![columns.clone()];
    lines.extend(rows.iter().map(|row| {
        columns.iter().map(|name| row.get(*name).map_or("-", |cell| cell.trim())).collect()
    }));
    let widths: Vec<usize> = (0..columns.len())
        .map(|index| lines.iter().map(|cells| cells[index].chars().count()).max().unwrap_or(0))
        .collect();
    let mut text: Vec<String> = lines
        .iter()
        .map(|cells| {
            let padded = cells.iter().zip(&columns).zip(&widths).map(|((cell, column), width)| {
                if TEXT_COLUMNS.contains(column) { format!("{cell:<width$}") } else { format!("{cell:>width$}") }
            });
            padded.collect::<Vec<_>>().join(SEPARATOR)
        })
        .collect();
    let rule: Vec<String> = widths.iter().map(|width| "-".repeat(*width)).collect();
    text.insert(1, rule.join(SEPARATOR));
    let result = text.join("\n") + "\n";
    trace!("render bytes={}", result.len());
    result
}

/// Read a table back into rows.
///
/// Parameters: text - file content.
///
/// Returns: the rows, or None when the text is not such a table.
pub fn parse(text: &str) -> Option<Vec<Row>> {
    trace!("table::parse bytes={}", text.len());
    let mut lines = text.lines().filter(|line| !line.trim().is_empty());
    let header = lines.next().filter(|line| line.starts_with("Run") && line.contains(SEPARATOR))?;
    let headers: Vec<&str> = header.split(SEPARATOR).map(str::trim).collect();
    let rows: Vec<Row> = lines
        .filter(|line| !line.chars().all(|character| "-| ".contains(character)))
        .map(|line| {
            let cells = line.split(SEPARATOR).map(str::trim).chain(std::iter::repeat("-"));
            headers.iter().zip(cells).map(|(name, cell)| ((*name).to_owned(), cell.to_owned())).collect()
        })
        .filter(|row: &Row| row.get("Run").is_some_and(|run| !run.is_empty()))
        .collect();
    trace!("table::parse rows={}", rows.len());
    Some(rows)
}

#[cfg(test)]
mod tests {
    use super::{Row, parse, render};

    /// Build a row.
    ///
    /// Parameters: cells - column names and values.
    ///
    /// Returns: the row.
    fn row(cells: &[(&str, &str)]) -> Row {
        println!("cells={cells:?}");
        let row = cells.iter().map(|(name, cell)| ((*name).to_owned(), (*cell).to_owned())).collect();
        println!("row={row:?}");
        row
    }

    /// Check column order, and `-` instead of the column's name for a missing value.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn archive_table_orders_columns_and_marks_missing_values() {
        println!("parameters=none");
        let rows = [
            row(&[("Run", "new"), ("Pass", "1/1"), ("todo", "1/1"), ("srp", "1/1")]),
            row(&[("Run", "old"), ("Pass", "0/12"), ("commits", "0/2"), ("zeta", "1/2"), ("bank", "0/1")]),
        ];
        let text = render(&rows);
        let lines: Vec<&str> = text.lines().collect();
        assert!(lines[0].ends_with("RateLimit | Infra | srp | commits | zeta | bank | todo"), "{text}");
        assert!(lines[2].starts_with("new |  1/1 | -  "), "{text}");
        assert!(lines[2].ends_with("1/1 |       - |    - |    - |  1/1"), "{text}");
        assert!(lines.iter().all(|line| line.len() == lines[0].len()), "{text}");
        let read = parse(&text).unwrap();
        assert_eq!((read.len(), read[0]["commits"].as_str(), read[1]["zeta"].as_str()), (2, "-", "1/2"));
        assert_eq!(render(&read), text);
        assert_eq!(parse("2026-08-11_old mode=positive pass=1/1\n"), None);
        println!("None");
    }
}
