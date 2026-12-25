//! Command line of the run archiver.

use super::jobs::archive_jobs;
use super::log;
use super::results::{add_run, rebuild};
use super::run_name::{RunSettings, run_name};
use super::runtime::{elapsed_seconds, format_runtime, now};
use crate::files::{at, write, write_json};
use crate::{json, timestamps, trace};
use clap::{Args, Parser, Subcommand};
use serde_json::{Value, json};
use std::fs::File;
use std::io::Write;
use std::path::{Path, PathBuf};

/// Archive a Harbor benchmark job tree into an inspectable runs/ folder.
#[derive(Parser)]
#[command(name = "archive", infer_long_args = true)]
struct Arguments {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Create the run directory and its 00-meta.json
    Init(Init),
    /// Archive one Harbor job into an existing run directory
    SyncJob {
        #[command(flatten)]
        run: RunPaths,
        /// Job to archive
        #[arg(long)]
        job_name: String,
    },
    /// Archive every job, write the combined summary and update RESULTS.txt
    Finalize {
        #[command(flatten)]
        run: RunPaths,
    },
    /// Rewrite runs/RESULTS.txt as an aligned table of every archived run, newest first
    ResultsIndex {
        /// Folder of run folders
        #[arg(long)]
        runs_root: PathBuf,
    },
}

#[derive(Args)]
struct RunPaths {
    /// Run folder
    #[arg(long)]
    run_dir: PathBuf,
    /// Harbor jobs directory
    #[arg(long)]
    jobs_root: PathBuf,
    /// Captured summary to keep; a missing file or empty name is ignored
    #[arg(long, default_value = "")]
    summary_file: String,
}

#[derive(Args)]
struct Init {
    /// Folder of run folders
    #[arg(long)]
    runs_root: PathBuf,
    /// Run stamp that starts the folder name
    #[arg(long)]
    timestamp: String,
    /// Coding agent; repeat for several
    #[arg(long)]
    harness: Vec<String>,
    /// Benchmark mode
    #[arg(long)]
    mode: String,
    /// Skill; repeat for several
    #[arg(long)]
    skill: Vec<String>,
    /// Record that skills ran separately
    #[arg(long)]
    separately: bool,
    /// Task; repeat for several (default: all)
    #[arg(long)]
    task: Vec<String>,
    /// Attempts per task
    #[arg(long, default_value_t = 5)]
    attempts: i64,
    /// Trials to run at once
    #[arg(long, default_value_t = 5)]
    concurrent: i64,
    /// Judge agent; repeat for several
    #[arg(long)]
    eval_agent: Vec<String>,
    /// Harbor jobs directory to record
    #[arg(long, default_value = "")]
    jobs_temp: String,
    /// Command that started the run
    #[arg(long, default_value = "", allow_hyphen_values = true)]
    command: String,
    /// Extra JSON to record
    #[arg(long, default_value = "")]
    extra_json: String,
}

/// Run the archiver.
///
/// Parameters: arguments - arguments after the tool name.
///
/// Returns: 0 on success, 1 on failure, 2 for a usage error.
pub fn run(arguments: Vec<String>) -> u8 {
    trace!("archive::run arguments={arguments:?}");
    let program = std::iter::once("archive".to_owned());
    let code = match Arguments::try_parse_from(program.chain(arguments)) {
        Err(error) => {
            let _ = error.print();
            u8::try_from(error.exit_code()).unwrap_or(2)
        }
        Ok(parsed) => match execute(parsed.command) {
            Ok(path) => {
                println!("{}", path.display());
                0
            }
            Err(message) => {
                log(&message);
                1
            }
        },
    };
    trace!("archive::run result={code}");
    code
}

/// Execute one parsed command.
///
/// Parameters: command - parsed command.
///
/// Returns: the path to print, or an error message.
fn execute(command: Command) -> Result<PathBuf, String> {
    trace!("execute parameters=command");
    let path = match command {
        Command::Init(run) => init(run)?,
        Command::SyncJob { run, job_name } => sync_job(run, &job_name)?,
        Command::Finalize { run } => finalize(run)?,
        Command::ResultsIndex { runs_root } => rebuild(&runs_root)?,
    };
    trace!("execute result={}", path.display());
    Ok(path)
}

/// Create a run folder.
///
/// Parameters: run - the run's settings.
///
/// Returns: the folder, or an error naming the failing path.
fn init(run: Init) -> Result<PathBuf, String> {
    trace!("init timestamp={} mode={}", run.timestamp, run.mode);
    let tasks = if run.task.is_empty() { vec!["all".to_owned()] } else { run.task };
    let dirname = run_name(&RunSettings {
        timestamp: &run.timestamp,
        harnesses: &run.harness,
        eval_agents: &run.eval_agent,
        mode: &run.mode,
        skills: &run.skill,
        separately: run.separately,
        tasks: &tasks,
        attempts: run.attempts,
        concurrent: run.concurrent,
    });
    let run_dir = run.runs_root.join(&dirname);
    let mut meta = json!({
        "timestamp": run.timestamp, "started_at": timestamps::format(now()),
        "harnesses": run.harness, "eval_agents": run.eval_agent,
        "eval_agent_inherit": run.eval_agent.is_empty(), "mode": run.mode, "skills": run.skill,
        "run_separately": run.separately, "tasks": tasks, "attempts_per_task": run.attempts,
        "concurrent": run.concurrent, "jobs_dir": run.jobs_temp, "jobs_temp": run.jobs_temp,
        "command": run.command, "dirname": dirname, "run_dir": run_dir.to_string_lossy(),
    });
    if !run.extra_json.is_empty() {
        match serde_json::from_str::<Value>(&run.extra_json) {
            Ok(extra) => meta["extra"] = extra,
            Err(_) => meta["extra_raw"] = json!(run.extra_json),
        }
    }
    write_json(&run_dir.join("00-meta.json"), &meta)?;
    if !run.command.is_empty() {
        write(&run_dir.join("02-command.txt"), &format!("{}\n", run.command.trim_end()))?;
    }
    trace!("init result={}", run_dir.display());
    Ok(run_dir)
}

/// Read a captured summary.
///
/// Parameters: file - summary file name, possibly empty.
///
/// Returns: the text, None without a file, or an error naming an unreadable file.
fn read_summary(file: &str) -> Result<Option<String>, String> {
    trace!("read_summary file={file}");
    let path = Path::new(file);
    let text = if path.is_file() { Some(at(path, std::fs::read_to_string(path))?) } else { None };
    trace!("read_summary present={}", text.is_some());
    Ok(text)
}

/// Add text to the run's summary, one writer at a time.
///
/// Parameters: run_dir - run folder; text - summary text.
///
/// Returns: None, or an error naming the summary.
fn append_summary(run_dir: &Path, text: &str) -> Result<(), String> {
    trace!("append_summary run_dir={} bytes={}", run_dir.display(), text.len());
    let path = run_dir.join("01-SUMMARY.txt");
    let end = if text.ends_with('\n') { "" } else { "\n" };
    let mut file = at(&path, File::options().append(true).create(true).open(&path))?;
    at(&path, file.lock().and_then(|()| write!(file, "{text}{end}")))?;
    trace!("append_summary result=None");
    Ok(())
}

/// Archive one job and its summary.
///
/// Parameters: run - run paths; job_name - job to archive.
///
/// Returns: the run folder, or an error naming the failing path.
fn sync_job(run: RunPaths, job_name: &str) -> Result<PathBuf, String> {
    trace!("sync_job run_dir={} job_name={job_name}", run.run_dir.display());
    archive_jobs(&run.jobs_root, &run.run_dir, Some(job_name))?;
    if let Some(text) = read_summary(&run.summary_file)? {
        append_summary(&run.run_dir, &text)?;
        write(&run.run_dir.join("jobs").join(job_name).join("01-SUMMARY.txt"), &text)?;
    }
    trace!("sync_job result={}", run.run_dir.display());
    Ok(run.run_dir)
}

/// Archive every job, then record the run's end and its result row.
///
/// Parameters: run - run paths.
///
/// Returns: the run folder, or an error naming the failing path.
fn finalize(run: RunPaths) -> Result<PathBuf, String> {
    trace!("finalize run_dir={}", run.run_dir.display());
    archive_jobs(&run.jobs_root, &run.run_dir, None)?;
    if let Some(text) = read_summary(&run.summary_file)? {
        append_summary(&run.run_dir, &format!("\n{text}"))?;
        write(&run.run_dir.join("03-COMBINED-SUMMARY.txt"), &text)?;
    }
    let meta_path = run.run_dir.join("00-meta.json");
    let mut meta = json::load_object(&meta_path).unwrap_or_default();
    let ended = now();
    let mut set = |key: &str, value: Value| meta.insert(key.to_owned(), value);
    set("archived_at", json!(timestamps::format(ended)));
    for key in ["jobs_dir", "jobs_temp"] {
        set(key, json!(run.jobs_root.to_string_lossy()));
    }
    set("run_dir", json!(run.run_dir.to_string_lossy()));
    meta.entry("started_at").or_insert_with(|| json!(timestamps::format(ended)));
    if let Some(elapsed) = elapsed_seconds(&meta, ended, None) {
        meta.insert("elapsed_sec".to_owned(), json!((elapsed * 10.0).round() / 10.0));
        meta.insert("runtime".to_owned(), json!(format_runtime(Some(elapsed))));
    }
    write_json(&meta_path, &Value::Object(meta))?;
    add_run(&run.run_dir)?;
    trace!("finalize result={}", run.run_dir.display());
    Ok(run.run_dir)
}
