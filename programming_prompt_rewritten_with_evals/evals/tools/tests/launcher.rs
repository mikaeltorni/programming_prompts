//! `launcher` run as a command against a fake desktop.

use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::process::{Command, Output, Stdio};
use std::thread::sleep;
use std::time::Duration;
use tempfile::TempDir;

/// Fake desktop programs; each one records how it was called.
const FAKES: [(&str, &str); 3] = [
    ("xrandr", "printf 'DP-0 connected 3840x2160+0+0 (n)\\nDP-4 connected primary 3840x2160+0+2160 (n)\\n'"),
    (
        "xdotool",
        "echo \"$*\" >>\"$LOG/moves\"\n[ \"$1\" = search ] || printf 'X=1000\\nY=3000\\nWIDTH=800\\nHEIGHT=600\\n'",
    ),
    ("gnome-terminal", "printf '%s\\n' \"$PWD\" \"$@\" >\"$LOG/part.$$\"; mv \"$LOG/part.$$\" \"$LOG/window.$$\""),
];

/// Create a private evals folder with the fake programs and shipped presets.
///
/// Parameters: none.
///
/// Returns: the folder.
fn desktop() -> TempDir {
    println!("parameters=none");
    let root = tempfile::tempdir().unwrap();
    fs::create_dir(root.path().join("bin")).unwrap();
    for (name, body) in FAKES {
        let path = root.path().join("bin").join(name);
        fs::write(&path, format!("#!/bin/sh\n{body}\n")).unwrap();
        fs::set_permissions(&path, fs::Permissions::from_mode(0o755)).unwrap();
    }
    assert!(run(root.path(), &["--write-presets"]).status.success());
    println!("root={}", root.path().display());
    root
}

/// Run the launcher.
///
/// Parameters: root - private evals folder; arguments - launcher options.
///
/// Returns: the finished command.
fn run(root: &Path, arguments: &[&str]) -> Output {
    println!("root={} arguments={arguments:?}", root.display());
    let output = Command::new(env!("CARGO_BIN_EXE_eval-tools"))
        .arg("launcher")
        .args(arguments)
        .current_dir(root)
        .env("PATH", format!("{}/bin:/usr/bin:/bin", root.display()))
        .env("LOG", root)
        .env("TERM", "xterm")
        .env_remove("KITTY_WINDOW_ID")
        .env_remove("WINDOWID")
        .env_remove("EVAL_TOOLS_TRACE")
        .stdin(Stdio::null())
        .output()
        .unwrap();
    println!("output={output:?}");
    output
}

/// Read what each fake terminal received, waiting for all of them.
///
/// Parameters: root - private evals folder; count - expected terminals.
///
/// Returns: the calls in name order.
fn windows(root: &Path, count: usize) -> Vec<String> {
    println!("root={} count={count}", root.display());
    let mut calls = Vec::new();
    for _ in 0..100 {
        calls = fs::read_dir(root)
            .unwrap()
            .flatten()
            .filter(|entry| entry.file_name().to_string_lossy().starts_with("window."))
            .map(|entry| fs::read_to_string(entry.path()).unwrap())
            .collect();
        if calls.len() >= count {
            break;
        }
        sleep(Duration::from_millis(50));
    }
    calls.sort();
    println!("calls={calls:?}");
    calls
}

/// Check that each job gets a terminal, and that windows move only after all opened.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn launcher_opens_one_terminal_per_job() {
    println!("parameters=none");
    let root = desktop();
    assert!(run(root.path(), &["--preset", "positive-codex-cc"]).status.success());
    let calls = windows(root.path(), 2);
    assert_eq!(calls.len(), 2);
    for (call, (agent, geometry)) in calls.iter().zip([("cc", "104+2264"), ("codex", "48+2208")]) {
        let start = format!(
            "{}\n--title=harbor-eval: {agent} x codex,cc\n--geometry=100x32+{geometry}\n",
            root.path().canonicalize().unwrap().display()
        );
        assert!(call.starts_with(&start), "{call}");
        assert!(call.contains(&format!("; ./run_benchmark.sh harness={agent} evalAgent=codex,cc --skills ")), "{call}");
    }
    let moves = fs::read_to_string(root.path().join("moves")).unwrap();
    let places: Vec<&str> = moves.lines().filter_map(|line| line.split_once("windowmove ")).map(|(_, to)| to).collect();
    assert_eq!(places, ["48 2208", "104 2264"]);
    println!("None");
}

/// Check that a dry run opens and moves nothing.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn launcher_dry_run_opens_nothing() {
    println!("parameters=none");
    let root = desktop();
    let output = run(root.path(), &["--dry-run", "--preset", "baseline-cc"]);
    let text = String::from_utf8(output.stderr).unwrap();
    assert!(output.status.success() && text.contains("harness=cc evalAgent=cc --baseline"), "{text}");
    assert!(text.contains("DP-4") && text.contains("not started"), "{text}");
    assert!(!fs::read_to_string(root.path().join("moves")).unwrap().contains("windowmove"));
    assert!(windows(root.path(), 0).is_empty());
    println!("None");
}

/// Check the preset list and the exit codes of failures.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn launcher_lists_presets_and_reports_failures() {
    println!("parameters=none");
    let root = desktop();
    fs::write(root.path().join("presets/zz.json"), "{}").unwrap();
    let listing = String::from_utf8(run(root.path(), &["--list"]).stdout).unwrap();
    let lines: Vec<&str> = listing.lines().collect();
    assert_eq!(lines.len(), 15);
    assert!(lines[0].starts_with("  1) positive-all-harnesses-all-judges  [3 coding × judges=codex,cc,grok]"), "{listing}");
    assert!(lines[14].starts_with("  15) zz  (invalid: preset needs"), "{listing}");
    for (arguments, code, expected) in [
        (&["--preset", "absent"][..], 1, "preset not found: absent"),
        (&["--preset", "zz"], 1, "non-empty jobs array"),
        (&[], 2, "No TTY"),
        (&["--unknown"], 2, "--unknown"),
    ] {
        let output = run(root.path(), arguments);
        assert_eq!(output.status.code(), Some(code), "{arguments:?}");
        assert!(String::from_utf8(output.stderr).unwrap().contains(expected), "{arguments:?}");
    }
    println!("None");
}

/// Check that a reader closing early does not make the tool panic.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn launcher_list_survives_a_closed_pipe() {
    println!("parameters=none");
    let root = desktop();
    let (reader, writer) = std::io::pipe().unwrap();
    drop(reader);
    let output = Command::new(env!("CARGO_BIN_EXE_eval-tools"))
        .args(["launcher", "--list"])
        .current_dir(root.path())
        .env_remove("EVAL_TOOLS_TRACE")
        .stdout(writer)
        .stderr(Stdio::piped())
        .output()
        .unwrap();
    assert_eq!(String::from_utf8(output.stderr).unwrap(), "");
    println!("None");
}
