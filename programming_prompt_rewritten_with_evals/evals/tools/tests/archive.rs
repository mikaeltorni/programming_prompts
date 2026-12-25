//! `archive` and `print-summary` run as commands on small job trees.

use serde_json::{Value, json};
use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use tempfile::TempDir;

/// Write a file, creating its directory.
///
/// Parameters: path - file; text - content.
///
/// Returns: None.
fn write(path: &Path, text: &str) {
    println!("path={} text={text}", path.display());
    fs::create_dir_all(path.parent().unwrap()).unwrap();
    fs::write(path, text).unwrap();
    println!("None");
}

/// Run a tool.
///
/// Parameters: arguments - tool name and arguments.
///
/// Returns: the finished command.
fn run(arguments: &[&str]) -> Output {
    println!("arguments={arguments:?}");
    let output = Command::new(env!("CARGO_BIN_EXE_eval-tools"))
        .args(arguments)
        .env_remove("RUN_DIR")
        .env_remove("EVAL_TOOLS_TRACE")
        .output()
        .unwrap();
    println!("output={output:?}");
    output
}

/// Run `archive` and require success.
///
/// Parameters: arguments - arguments after the tool name.
///
/// Returns: the path it printed.
fn archive(arguments: &[&str]) -> PathBuf {
    println!("arguments={arguments:?}");
    let output = run(&[&["archive"], arguments].concat());
    assert!(output.status.success(), "{arguments:?}: {output:?}");
    let path = PathBuf::from(String::from_utf8(output.stdout).unwrap().trim());
    println!("path={}", path.display());
    path
}

/// Run Git in a repository and require success.
///
/// Parameters: directory - repository; arguments - Git arguments.
///
/// Returns: None.
fn git(directory: &Path, arguments: &[&str]) {
    println!("directory={} arguments={arguments:?}", directory.display());
    let status = Command::new("git")
        .arg("-C")
        .arg(directory)
        .args(["-c", "user.name=Eval", "-c", "user.email=eval@local"])
        .args(arguments)
        .output()
        .unwrap()
        .status;
    assert!(status.success(), "{arguments:?}");
    println!("None");
}

/// Create a run folder.
///
/// Parameters: root - private directory; stamp - run stamp; skill - chosen skill.
///
/// Returns: the run folder.
fn init(root: &Path, stamp: &str, skill: &str) -> PathBuf {
    println!("root={} stamp={stamp} skill={skill}", root.display());
    let runs = root.join("runs");
    let path = archive(&[
        "init", "--runs-root", runs.to_str().unwrap(), "--timestamp", stamp, "--mode", "positive",
        "--harness", "codex", "--skill", skill, "--command", "./run_benchmark.sh -k 5 ",
    ]);
    println!("path={}", path.display());
    path
}

/// Read a JSON file.
///
/// Parameters: path - file.
///
/// Returns: its content.
fn read_json(path: &Path) -> Value {
    println!("path={}", path.display());
    let value = serde_json::from_str(&fs::read_to_string(path).unwrap()).unwrap();
    println!("value={value}");
    value
}

/// Check the run folder's name and metadata.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn archive_init_names_and_describes_the_run() {
    println!("parameters=none");
    let root = TempDir::new().unwrap();
    let run_dir = init(root.path(), "2026-08-16_100000_1", "Odd  Name!");
    let name = "2026-08-16_100000_1__harness-codex__evalagent-inherit__mode-positive__skills-odd-name__separately-no__tasks-all__k5-n5";
    assert_eq!(run_dir.file_name().unwrap(), name);
    let meta = read_json(&run_dir.join("00-meta.json"));
    assert_eq!((&meta["dirname"], &meta["tasks"], &meta["eval_agent_inherit"]), (&json!(name), &json!(["all"]), &json!(true)));
    let command = fs::read_to_string(run_dir.join("02-command.txt")).unwrap();
    assert_eq!(command, "./run_benchmark.sh -k 5\n");
    println!("None");
}

/// Check that worktree code survives while the clone returns to its first commit.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn archive_keeps_worktrees_and_resets_the_clone() {
    println!("parameters=none");
    let root = TempDir::new().unwrap();
    let jobs = root.path().join("harbor");
    let trial = jobs.join("cc-skills/calculator__abc123");
    let app = trial.join("artifacts/Projects/app");
    let worktree = trial.join("artifacts/Projects/.worktrees/app/feat-calculator");
    write(&trial.join("verifier/reward.json"), r#"{"reward": 1.0}"#);
    fs::create_dir_all(&app).unwrap();
    git(&app, &["init", "-b", "master"]);
    git(&app, &["commit", "--allow-empty", "-m", "first"]);
    git(&app, &["worktree", "add", "-b", "feat", worktree.to_str().unwrap()]);
    write(&worktree.join("calculator.py"), "x = 1\n");
    git(&worktree, &["add", "."]);
    git(&worktree, &["commit", "-m", "feat"]);
    git(&app, &["merge", "--no-ff", "-m", "merge", "feat"]);
    assert!(app.join("calculator.py").is_file());

    let run_dir = init(root.path(), "2026-08-16_100000_1", "srp");
    let paths = ["--run-dir", run_dir.to_str().unwrap(), "--jobs-root", jobs.to_str().unwrap()];
    archive(&[&["sync-job", "--job-name", "cc-skills", "--summary-file", ""], &paths[..]].concat());
    let saved = run_dir.join("Projects/calculator__abc123");
    assert!(saved.join("app/.git").is_dir() && !saved.join("app/calculator.py").exists());
    assert!(saved.join(".worktrees/app/feat-calculator/calculator.py").is_file());
    let copied = run_dir.join("jobs/cc-skills/trials/calculator__abc123");
    assert!(copied.join("code/calculator.py").is_file());
    let index = read_json(&copied.join("00-trial-index.json"));
    assert_eq!((&index["reward"], &index["code_files"]), (&json!(1.0), &json!(2)));
    assert!(app.join("calculator.py").is_file(), "the trial itself must not change");
    println!("None");
}

/// Check the table after runs finish, including broken trials and old formats.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn archive_finalize_keeps_one_row_per_run() {
    println!("parameters=none");
    let root = TempDir::new().unwrap();
    let jobs = root.path().join("harbor");
    for (trial, file, text) in [
        ("todo__a", "verifier/reward.json", r#"{"reward": 1.0}"#),
        ("todo__a", "verifier/reward-srp.json", r#"{"reward": 1.0}"#),
        ("todo__a", "verifier/reward-srp-codex.json", r#"{"reward": 1.0}"#),
        ("todo__b", "verifier/reward.json", r#"{"reward": 0.0}"#),
        ("shop__c", "verifier/reward.json", r#"{"reward": 0.0, "ratelimit": true}"#),
        ("bank__d", "verifier/reward.json", r#"{"reward": 0.0}"#),
        ("bank__d", "exception.txt", "harbor.trial.errors.AgentTimeoutError: late"),
    ] {
        write(&jobs.join("codex-skills").join(trial).join(file), text);
    }
    let table = root.path().join("runs/RESULTS.txt");
    write(&table, "2026-08-11_old mode=positive pass=1/1\n");
    let summary = root.path().join("summary.txt");
    write(&summary, "scores");
    let finalize = |run_dir: &Path| {
        archive(&[
            "finalize", "--run-dir", run_dir.to_str().unwrap(), "--jobs-root", jobs.to_str().unwrap(),
            "--summary-file", summary.to_str().unwrap(),
        ]);
    };
    let first = init(root.path(), "2026-08-16_100000_1", "srp");
    finalize(&first);
    finalize(&first);
    finalize(&init(root.path(), "2026-08-16_110000_2", "docs"));
    let text = fs::read_to_string(&table).unwrap();
    let rows: Vec<Vec<&str>> =
        text.lines().map(|line| line.split(" | ").map(str::trim).collect()).collect();
    let cell = |row: usize, name: &str| rows[row][rows[0].iter().position(|cell| *cell == name).unwrap()];
    assert_eq!(rows.len(), 4, "{text}");
    assert_eq!((cell(2, "Run"), cell(3, "Run")), ("2026-08-16_110000_2", "2026-08-16_100000_1"));
    for (name, newest, oldest) in [
        ("Pass", "1/2", "1/2"), ("Trials", "4", "4"), ("RateLimit", "1", "1"), ("Infra", "1", "1"),
        ("srp", "1/1", "1/1"), ("docs", "n/a", "-"), ("todo", "1/2", "1/2"),
    ] {
        assert_eq!((cell(2, name), cell(3, name)), (newest, oldest), "{name}\n{text}");
    }
    assert!(!rows[0].contains(&"srp-codex"), "{text}");
    assert_eq!(fs::read_to_string(first.join("01-SUMMARY.txt")).unwrap(), "\nscores\n\nscores\n");
    let meta = read_json(&first.join("00-meta.json"));
    assert!(meta["archived_at"].is_string() && meta["elapsed_sec"].is_number(), "{meta}");
    println!("None");
}

/// Check that runs finishing together all keep their rows.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn archive_runs_that_finish_together_keep_every_row() {
    println!("parameters=none");
    let root = TempDir::new().unwrap();
    let jobs = root.path().join("harbor");
    fs::create_dir_all(&jobs).unwrap();
    let runs: Vec<PathBuf> =
        (0..12).map(|index| init(root.path(), &format!("2026-08-16_1000{index:02}_1"), "srp")).collect();
    std::thread::scope(|scope| {
        for run_dir in &runs {
            let jobs = jobs.to_str().unwrap();
            scope.spawn(move || {
                archive(&["finalize", "--run-dir", run_dir.to_str().unwrap(), "--jobs-root", jobs]);
            });
        }
    });
    let text = fs::read_to_string(root.path().join("runs/RESULTS.txt")).unwrap();
    assert_eq!(text.lines().count(), 2 + runs.len(), "{text}");
    println!("None");
}

/// Check rebuilding uses file times when a saved runtime is implausibly short.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn archive_results_index_sorts_runs_and_repairs_runtimes() {
    println!("parameters=none");
    let root = TempDir::new().unwrap();
    let started: chrono::DateTime<chrono::Utc> = "2026-08-16T10:00:00Z".parse().unwrap();
    for (stamp, archived_at) in
        [("2026-08-16_100000_1", "2026-08-16T10:00:01Z"), ("2026-08-16_110000_2", "2026-08-16T12:15:03Z")]
    {
        let meta = json!({"timestamp": stamp, "started_at": started.to_rfc3339(), "archived_at": archived_at});
        write(&root.path().join(stamp).join("00-meta.json"), &meta.to_string());
    }
    let summary = root.path().join("2026-08-16_100000_1/01-SUMMARY.txt");
    write(&summary, "scores\n");
    let written = started + chrono::TimeDelta::minutes(14);
    fs::File::open(&summary).unwrap().set_modified(written.into()).unwrap();
    let text = fs::read_to_string(archive(&["results-index", "--runs-root", root.path().to_str().unwrap()])).unwrap();
    let lines: Vec<&str> = text.lines().collect();
    assert!(lines[2].starts_with("2026-08-16_110000_2") && lines[2].contains("2h 15m 03s"), "{text}");
    assert!(lines[3].starts_with("2026-08-16_100000_1") && lines[3].contains("0h 14m 00s"), "{text}");
    println!("None");
}

/// Check failures and their exit codes.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn archive_reports_bad_requests() {
    println!("parameters=none");
    for (arguments, code) in [
        (&["archive"][..], 2),
        (&["archive", "init", "--mode", "x"], 2),
        (&["archive", "finalize", "--run-dir", "/dev/null/x", "--jobs-root", "/none"], 1),
        (&["print-summary"], 2),
        (&["unknown"], 2),
    ] {
        let output = run(arguments);
        assert_eq!(output.status.code(), Some(code), "{arguments:?}");
        assert!(output.stdout.is_empty() && !output.stderr.is_empty(), "{arguments:?}");
    }
    println!("None");
}

/// Check which trials a summary repeats, where, and what it counts.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn print_summary_repeats_the_trials_worth_reading() {
    println!("parameters=none");
    let root = TempDir::new().unwrap();
    let jobs = root.path().join("jobs");
    for (name, reward, source, exception) in [
        ("calculator__pass", 1.0, "PASS_SRC", ""),
        ("calculator__fail", 0.0, "FAIL_SRC", ""),
        ("calculator__timeout", 0.0, "TIMEOUT_SRC", "harbor.trial.errors.AgentTimeoutError: late"),
        ("calculator__auth", 0.0, "AUTH_SRC", "401 OAuth access token has expired."),
    ] {
        let trial = jobs.join("codex-skills").join(name);
        write(&trial.join("verifier/reward.json"), &json!({"reward": reward}).to_string());
        write(&trial.join("artifacts/Projects/app/app.py"), &format!("x = '{source}'\n"));
        if !exception.is_empty() {
            write(&trial.join("exception.txt"), exception);
        }
    }
    let summarize = |mode: &str| {
        let output = run(&["print-summary", jobs.to_str().unwrap(), mode, "commenting"]);
        assert!(output.status.success() && output.stdout.is_empty());
        String::from_utf8(output.stderr).unwrap()
    };
    let positive = summarize("positive");
    let (_, repeated) = positive.split_once("Failed trials (1)").unwrap();
    assert!(repeated.contains("FAIL_SRC"));
    for hidden in ["PASS_SRC", "TIMEOUT_SRC", "AUTH_SRC"] {
        assert!(!repeated.contains(hidden), "{hidden}");
    }
    assert!(repeated.find("By harness").unwrap() < repeated.find("GRAND TOTAL pass_rate=1/2 (50.0%)").unwrap());
    for expected in [
        "calculator__auth  INFRA  reward=n/a",
        "agent timeout (excluded from pass_rate)",
        "agent authentication expired (excluded from pass_rate)",
        "infra=2",
    ] {
        assert!(positive.contains(expected), "{expected}");
    }
    let baseline = summarize("baseline");
    let (_, repeated) = baseline.split_once("Successful trials (1)").unwrap();
    assert!(repeated.contains("PASS_SRC") && !repeated.contains("FAIL_SRC"));
    fs::remove_dir_all(jobs.join("codex-skills/calculator__fail")).unwrap();
    assert!(summarize("positive").contains("Failed trials (0) — reprinted above the recap (positive run)"));
    println!("None");
}
