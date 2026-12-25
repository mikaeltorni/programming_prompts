//! `docker_networks` run as a command against a fake `docker`.

use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::process::{Command, Output};
use tempfile::TempDir;

/// Fake Docker: one leftover container, one live one, one stale network and two images.
const FAKE_DOCKER: &str = r#"#!/bin/sh
echo "$*" >> "$FAKE_LOG"
case "$*" in
  "network ls -q") printf 'n1\nn2\nn3\n' ;;
  "network inspect"*) cat <<'JSON'
[{"Name":"bridge","IPAM":{"Config":[{"Subnet":"172.17.0.0/16"}]}},
 {"Name":"todo__abc__env_default","Created":"2020-01-01T00:00:00Z","Containers":{}},
 {"Name":"other","Created":"2020-01-01T00:00:00Z","Containers":{}}]
JSON
  ;;
  *'{{.Names}}'*) printf 'c1\ttodo__abc__env-main-1\trunning\t\nc2\tpostgres\trunning\t\n' ;;
  *'{{.Image}}'*) printf 'calc__x__env-main:latest\tc3\n' ;;
  images*) printf 'calc__x__env-main:latest\ti1\ntodo__abc__env-main:latest\ti2\npython:3\ti3\n' ;;
  "builder prune"*) printf 'ID\nTotal:\t0B\n' ;;
esac
"#;

/// A private slot directory and fake Docker.
struct Host {
    root: TempDir,
}

impl Host {
    /// Create the host.
    ///
    /// Parameters: none.
    ///
    /// Returns: the host.
    fn new() -> Self {
        println!("parameters=none");
        let root = tempfile::tempdir().unwrap();
        let docker = root.path().join("docker");
        fs::write(&docker, FAKE_DOCKER).unwrap();
        fs::set_permissions(&docker, fs::Permissions::from_mode(0o755)).unwrap();
        println!("root={}", root.path().display());
        Self { root }
    }

    /// Name a file in the private directory.
    ///
    /// Parameters: self - host; name - file name.
    ///
    /// Returns: the path.
    fn path(&self, name: &str) -> PathBuf {
        println!("name={name}");
        let path = self.root.path().join(name);
        println!("path={}", path.display());
        path
    }

    /// Run one command.
    ///
    /// Parameters: self - host; cap - `EVAL_LLM_MAX_CONCURRENT` value; arguments - arguments.
    ///
    /// Returns: the finished command.
    fn run(&self, cap: &str, arguments: &[&str]) -> Output {
        println!("cap={cap} arguments={arguments:?}");
        let search = format!("{}:/usr/bin:/bin", self.root.path().display());
        let output = Command::new(env!("CARGO_BIN_EXE_eval-tools"))
            .arg("docker-networks")
            .args(arguments)
            .env("PATH", search)
            .env("FAKE_LOG", self.path("log"))
            .env("HARBOR_DOCKER_SLOT_DIR", self.path("slots"))
            .env("EVAL_LLM_MAX_CONCURRENT", cap)
            .env_remove("EVAL_TOOLS_TRACE")
            .output()
            .unwrap();
        println!("output={output:?}");
        output
    }

    /// Run one command that must succeed.
    ///
    /// Parameters: self - host; cap - trial cap; arguments - arguments.
    ///
    /// Returns: trimmed stdout.
    fn succeed(&self, cap: &str, arguments: &[&str]) -> String {
        println!("cap={cap} arguments={arguments:?}");
        let output = self.run(cap, arguments);
        assert_eq!(output.status.code(), Some(0), "{arguments:?}: {output:?}");
        let text = String::from_utf8(output.stdout).unwrap().trim().to_owned();
        println!("text={text}");
        text
    }
}

/// Check the default number of trials for each cap setting.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn docker_networks_default_n_follows_the_cap() {
    println!("parameters=none");
    let host = Host::new();
    for (cap, expected) in [("", "64"), ("7", "7"), ("0", "64"), ("-1", "64"), ("many", "64")] {
        assert_eq!(host.succeed(cap, &["default-n"]), expected, "cap={cap}");
    }
    println!("None");
}

/// Check what each prune level removes.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn docker_networks_prune_levels_remove_only_their_share() {
    println!("parameters=none");
    for (option, images, builder) in
        [(Some("--ipam-only"), 0, false), (Some("--keep-builder-cache"), 1, false), (None, 1, true)]
    {
        let host = Host::new();
        let arguments: Vec<&str> = std::iter::once("prune").chain(option).collect();
        let expected = format!("{{\"containers\": 1, \"images\": {images}, \"networks\": 1}}");
        assert_eq!(host.succeed("", &arguments), expected, "{option:?}");
        let calls = fs::read_to_string(host.path("log")).unwrap();
        let called = |line: &str| calls.lines().any(|call| call == line);
        assert!(called("rm -f c1") && !called("rm -f c2"), "{calls}");
        assert!(called("network rm todo__abc__env_default") && !called("network rm other"), "{calls}");
        assert_eq!(called("rmi -f todo__abc__env-main:latest"), images == 1, "{calls}");
        assert!(!called("rmi -f calc__x__env-main:latest"), "{calls}");
        assert_eq!(called("builder prune -f"), builder, "{calls}");
    }
    println!("None");
}

/// Check that a live wrapper protects containers it may own and all images.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn docker_networks_prune_spares_live_runs() {
    println!("parameters=none");
    let host = Host::new();
    let pid = std::process::id().to_string();
    host.succeed("", &["acquire", "--slots", "1", "--holder", "stamp:job", "--pid", &pid, "--ignore-ipam"]);
    fs::remove_file(host.path("log")).unwrap();
    let counts = host.succeed("", &["prune"]);
    assert_eq!(counts, "{\"containers\": 0, \"images\": 0, \"networks\": 1}");
    println!("None");
}

/// Check reserving, waiting, timing out, reaping and releasing.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn docker_networks_slots_are_shared_and_released() {
    println!("parameters=none");
    let host = Host::new();
    let pid = std::process::id().to_string();
    let acquire = |holder: &str, slots: &str, pid: &str| {
        let arguments =
            ["acquire", "--slots", slots, "--holder", holder, "--pid", pid, "--timeout-sec", "0", "--ignore-ipam"];
        let output = host.run("20", &arguments);
        (output.status.code(), String::from_utf8(output.stdout).unwrap().trim().to_owned())
    };
    let granted = |slots: &str| (Some(0), slots.to_owned());
    assert_eq!(acquire("a", "15", &pid), granted("15"));
    assert_eq!(acquire("b", "15", &pid), granted("5"));
    assert_eq!(acquire("c", "15", &pid), (Some(1), String::new()));
    host.succeed("", &["release", "--holder", "a"]);
    let mut finished = Command::new("true").spawn().unwrap();
    let dead = finished.id().to_string();
    finished.wait().unwrap();
    assert_eq!(acquire("dead", "15", &dead), granted("15"));
    assert_eq!(acquire("c", "10", &pid), granted("10"));
    host.succeed("", &["release", "--pid", &pid]);
    let state: serde_json::Value =
        serde_json::from_str(&fs::read_to_string(host.path("slots/slots.json")).unwrap()).unwrap();
    assert_eq!(state, serde_json::json!({"holders": {}}));
    println!("None");
}

/// Check rejected commands and their exit codes.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn docker_networks_rejects_bad_requests() {
    println!("parameters=none");
    let host = Host::new();
    for (arguments, code) in [
        (&["acquire", "--slots", "0", "--holder", "a"][..], 1),
        (&["acquire", "--slots", "1", "--holder", " "], 1),
        (&["acquire", "--slots", "x", "--holder", "a"], 2),
        (&["release"], 1),
        (&["fair-share", "--jobs", "0", "--requested", "1", "--free", "1"], 1),
        (&["unknown"], 2),
        (&[], 2),
    ] {
        let output = host.run("", arguments);
        assert_eq!(output.status.code(), Some(code), "{arguments:?}");
        assert!(output.stdout.is_empty(), "{arguments:?}");
    }
    println!("None");
}

/// Check build-cache limits are passed on.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn docker_networks_prune_builder_passes_limits() {
    println!("parameters=none");
    let host = Host::new();
    host.succeed("", &["prune-builder", "--all", "--min-free-space", "16", "--reserved-space", "1", "--max-used-space", "1"]);
    let expected = "builder prune -f -a --min-free-space 16 --reserved-space 1 --max-used-space 1\n";
    assert_eq!(fs::read_to_string(host.path("log")).unwrap(), expected);
    println!("None");
}

/// Check that the trial template and job configuration keep the settings slots rely on.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn docker_networks_trial_templates_keep_required_settings() {
    println!("parameters=none");
    let evals = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..");
    for (file, required) in [
        (
            "task-template/environment/docker-compose.yaml",
            &[
                "network_mode: bridge", "tmpfs:", "/tmp/scratch:exec", "TMPDIR: /tmp/scratch",
                "/var/tmp:", "/root/.cache:", "cpus: 1.0", "GOMAXPROCS", "UV_THREADPOOL_SIZE",
            ][..],
        ),
        ("lib/job_config.sh", &["max_retries: 4", "ApiRateLimitError", "wait_multiplier: 2.0"]),
    ] {
        let text = fs::read_to_string(evals.join(file)).unwrap();
        for setting in required {
            assert!(text.contains(setting), "{file} lacks {setting}");
        }
        // Harbor keeps secrets in /tmp, so /tmp itself must not be a tmpfs.
        assert!(!text.contains("/tmp:exec"), "{file}");
    }
    println!("None");
}
