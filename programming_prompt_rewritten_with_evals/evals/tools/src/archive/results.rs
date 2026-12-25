//! Keeping `RESULTS.txt`, the newest-first table of every run.

use super::log;
use super::runtime::{elapsed_seconds, format_runtime, now};
use super::scores::{Rates, score_run};
use super::table::{Row, parse, render};
use crate::files::{at, children, name};
use crate::{json, parallel, trace};
use serde_json::{Map, Value};
use std::fs::File;
use std::io::{Read, Seek, Write};
use std::path::{Path, PathBuf};

/// The table's file name.
const FILE_NAME: &str = "RESULTS.txt";

/// Read a list of names from run metadata.
///
/// Parameters: meta - run metadata; key - field name.
///
/// Returns: the names, empty when missing.
fn names(meta: &Map<String, Value>, key: &str) -> Vec<String> {
    trace!("names key={key}");
    let result: Vec<String> =
        meta.get(key).and_then(Value::as_array).into_iter().flatten().map(json::text).collect();
    trace!("names result={result:?}");
    result
}

/// Join names with commas.
///
/// Parameters: names - names.
///
/// Returns: the text, or `-` without names.
fn comma_list(names: &[String]) -> String {
    trace!("comma_list names={names:?}");
    let kept: Vec<&str> = names.iter().map(|name| name.trim()).filter(|name| !name.is_empty()).collect();
    let result = if kept.is_empty() { "-".to_owned() } else { kept.join(",") };
    trace!("comma_list result={result}");
    result
}

/// Add a pass-rate cell for each chosen or scored name.
///
/// Parameters: row - row to extend; chosen - names chosen for the run; rates - counts.
///
/// Returns: None.
fn add_rates(row: &mut Row, chosen: &[String], rates: &Rates) {
    trace!("add_rates chosen={chosen:?} rates={rates:?}");
    for name in chosen.iter().chain(rates.keys()) {
        let cell = rates.get(name).map_or("n/a".to_owned(), |(passed, total)| format!("{passed}/{total}"));
        row.insert(name.clone(), cell);
    }
    trace!("add_rates result=None");
}

/// Describe one run as a table row.
///
/// Parameters: run_dir - run folder.
///
/// Returns: the row.
fn row_for(run_dir: &Path) -> Row {
    trace!("row_for run_dir={}", run_dir.display());
    let meta = json::load_object(&run_dir.join("00-meta.json")).unwrap_or_default();
    let scores = score_run(run_dir);
    let (skills, mut tasks) = (names(&meta, "skills"), names(&meta, "tasks"));
    let judges = names(&meta, "eval_agents");
    let present = |key: &str| json::present_text(meta.get(key));
    let stamp = || name(run_dir).split("__").next().unwrap_or_default().to_owned();
    let cells = [
        ("Run", present("timestamp").unwrap_or_else(stamp)),
        ("Pass", if scores.scored == 0 { "n/a".to_owned() } else { format!("{}/{}", scores.passed, scores.scored) }),
        ("Runtime", format_runtime(elapsed_seconds(&meta, now(), Some(run_dir)))),
        ("Mode", present("mode").unwrap_or_else(|| "-".to_owned())),
        ("Harness", comma_list(&names(&meta, "harnesses"))),
        ("Judge", if judges.is_empty() { "inherit".to_owned() } else { comma_list(&judges) }),
        ("Skills", comma_list(&skills)),
        ("Tasks", comma_list(&tasks)),
        ("k", present("attempts_per_task").unwrap_or_else(|| "0".to_owned())),
        ("n", present("concurrent").unwrap_or_else(|| "0".to_owned())),
        ("Sep", if present("run_separately").is_some() { "yes" } else { "no" }.to_owned()),
        ("Trials", scores.trials.to_string()),
        ("Scored", scores.scored.to_string()),
        ("RateLimit", scores.limited.to_string()),
        ("Infra", scores.broken.to_string()),
    ];
    let mut row: Row = cells.into_iter().map(|(name, cell)| (name.to_owned(), cell)).collect();
    tasks.retain(|task| task != "all");
    add_rates(&mut row, &skills, &scores.skills);
    add_rates(&mut row, &tasks, &scores.tasks);
    trace!("row_for result={row:?}");
    row
}

/// Rewrite the table while holding its lock, so runs that finish together keep every row.
///
/// Parameters: runs_root - folder of run folders; change - makes new rows from the old text.
///
/// Returns: the table's path, or an error naming it.
fn update(runs_root: &Path, change: impl FnOnce(&str) -> Vec<Row>) -> Result<PathBuf, String> {
    trace!("update runs_root={}", runs_root.display());
    at(runs_root, std::fs::create_dir_all(runs_root))?;
    let path = runs_root.join(FILE_NAME);
    let options = File::options().read(true).write(true).create(true).truncate(false).open(&path);
    let mut file = at(&path, options)?;
    at(&path, file.lock())?;
    let mut old = String::new();
    at(&path, file.read_to_string(&mut old))?;
    let text = render(&change(&old));
    let written = file.set_len(0).and_then(|()| file.rewind()).and_then(|()| file.write_all(text.as_bytes()));
    at(&path, written)?;
    trace!("update result={}", path.display());
    Ok(path)
}

/// Rebuild the table from every archived run.
///
/// Parameters: runs_root - folder of run folders.
///
/// Returns: the table's path, or an error naming it.
pub fn rebuild(runs_root: &Path) -> Result<PathBuf, String> {
    trace!("rebuild runs_root={}", runs_root.display());
    let mut runs = children(runs_root);
    runs.retain(|path| !name(path).starts_with('.') && path.join("00-meta.json").is_file());
    runs.reverse();
    let path = update(runs_root, |_| parallel::map(&runs, |run| row_for(run)))?;
    log(&format!("wrote {} rows={}", path.display(), runs.len()));
    trace!("rebuild result={}", path.display());
    Ok(path)
}

/// Put one run at the top of the table, replacing its earlier row.
///
/// Parameters: run_dir - run folder inside the runs folder.
///
/// Returns: None, or an error naming the table.
pub fn add_run(run_dir: &Path) -> Result<(), String> {
    trace!("add_run run_dir={}", run_dir.display());
    let row = row_for(run_dir);
    let cell = |name: &str| row[name].clone();
    let details = format!(
        "stamp={} runtime={} pass={} ratelimit={} infra={}",
        cell("Run"), cell("Runtime"), cell("Pass"), cell("RateLimit"), cell("Infra")
    );
    let runs_root = run_dir.parent().unwrap_or(Path::new("."));
    let path = update(runs_root, |old| {
        let mut rows = parse(old).unwrap_or_else(|| {
            if !old.trim().is_empty() {
                log(&format!("replacing legacy {} with an aligned table", runs_root.join(FILE_NAME).display()));
            }
            Vec::new()
        });
        rows.retain(|kept| kept["Run"] != row["Run"]);
        rows.insert(0, row);
        rows
    })?;
    log(&format!("prepended {} {details}", path.display()));
    trace!("add_run result=None");
    Ok(())
}
