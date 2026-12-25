//! Tests for reading, listing and saving presets.

use super::*;

/// Check the file names made from preset names.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn names_become_file_names() {
    println!("parameters=none");
    for (name, expected) in
        [("Positive All!", "positive-all"), ("a -- b", "a-b"), ("../x", "x"), ("v1.2_b+c", "v1.2_b+c"), (" ! ", "preset")]
    {
        assert_eq!(slugify(name), expected, "{name}");
    }
    println!("None");
}

/// Check pasted commands: titles, repeated titles, comments and rejected lines.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn pasted_commands_become_jobs() {
    println!("parameters=none");
    let lines = |text: &str| text.lines().map(str::to_owned).collect::<Vec<_>>();
    let jobs = jobs_from_lines(&lines(
        "# note\n./run_benchmark.sh harness=codex evalAgent=grok --skills 'a b'\n\n/x/run_benchmark.sh harness=codex eval-agent=grok\n./run_benchmark.sh -k 1\n./run_benchmark.sh evalAgent=cc",
    ))
    .unwrap();
    let titles: Vec<&str> = jobs.iter().map(|job| job.title.as_str()).collect();
    assert_eq!(titles, ["codex x grok", "codex x grok 2", "job-3", "harness x cc"]);
    assert_eq!(jobs[0].args[4], "a b");
    for (text, expected) in [
        ("echo hi", "line 1 must start with run_benchmark.sh"),
        ("# only", "no commands to save"),
        ("./run_benchmark.sh 'open", "line 1 has an unclosed quote"),
    ] {
        assert_eq!(jobs_from_lines(&lines(text)).unwrap_err(), expected);
    }
    println!("None");
}

/// Check saving, finding, ordering and describing presets.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn saved_presets_load_again() {
    println!("parameters=none");
    let folder = tempfile::tempdir().unwrap();
    let directory = folder.path().join("presets");
    assert!(list(&directory).is_empty());
    let args = ["./run_benchmark.sh", "evalAgent=zed,grok,,codex,grok"].map(str::to_owned).to_vec();
    let preset = Preset {
        name: "a-mine".to_owned(),
        description: "one job".to_owned(),
        jobs: vec![Job { title: "one".to_owned(), args }],
    };
    let path = save(&preset, &directory).unwrap();
    assert_eq!(load(&path).unwrap(), preset);
    assert_eq!(describe(&preset), "[1 coding × judges=codex,grok,zed]  one job");
    for shipped in shipped_presets() {
        save(&shipped, &directory).unwrap();
    }
    let names: Vec<String> = list(&directory).iter().map(|path| stem(path)).collect();
    assert_eq!((names.len(), names[0].as_str(), names[14].as_str()), (15, "positive-all-harnesses-all-judges", "a-mine"));
    for wanted in ["a-mine", "a-mine.json", path.to_str().unwrap()] {
        assert_eq!(resolve(wanted, &directory).unwrap(), path);
    }
    assert!(resolve("absent", &directory).unwrap_err().starts_with("preset not found: absent"));
    println!("None");
}

/// Check that each kind of broken preset file is explained.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn broken_presets_are_explained() {
    println!("parameters=none");
    let folder = tempfile::tempdir().unwrap();
    let path = folder.path().join("x.json");
    let job = r#"{"title":"t","args":["./run_benchmark.sh"]}"#;
    for (content, expected) in [
        ("{", "cannot read".to_owned()),
        ("[]", format!("{} must be a JSON object", path.display())),
        (r#"{"jobs":[]}"#, "preset needs a non-empty jobs array".to_owned()),
        (r#"{"jobs":[{"title":"t"}]}"#, "job 1 needs a non-empty args array".to_owned()),
        (r#"{"jobs":[{"args":["rm"]}]}"#, "job 1 must run run_benchmark.sh, got 'rm'".to_owned()),
        (r#"{"jobs":[{"title":" ","args":["run_benchmark.sh"]}]}"#, "job 1 has an empty title".to_owned()),
        (&format!(r#"{{"jobs":[{job},{job}]}}"#), "preset job titles must be unique".to_owned()),
    ] {
        fs::write(&path, content).unwrap();
        let error = load(&path).unwrap_err();
        assert!(error.starts_with(&expected), "{content}: {error}");
    }
    println!("None");
}
