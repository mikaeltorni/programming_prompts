//! Command line of `docker_networks`.

use super::hygiene::{prune_builder, reclaim};
use super::live::{DAEMON_JSON_PATH, current_capacity, load_daemon_json};
use super::log;
use super::pools::{fair_share_slots, merge_recommended};
use super::slots::{Request, acquire, default_trials, release, release_pid};
use crate::trace;
use clap::{Parser, Subcommand};
use serde_json::Value;
use std::path::{Path, PathBuf};

/// Host Docker hygiene and slot lock for Harbor eval jobs.
///
/// Automatic reclaim is `prune --keep-builder-cache`. Plain `prune` also drops
/// unused build cache when you need disk space back. `self-test` runs the tests.
#[derive(Parser)]
#[command(name = "docker_networks", infer_long_args = true)]
struct Arguments {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Print Harbor -n when neither -n nor -k is given (LLM cap, or 64 if uncapped)
    DefaultN,
    /// Remove leftover Harbor Docker state (full disk reclaim unless --ipam-only)
    Prune {
        /// Drop containers and empty networks only; keep images and build cache
        #[arg(long)]
        ipam_only: bool,
        /// Drop unused trial images too, but keep build cache so the next job does not rebuild
        #[arg(long)]
        keep_builder_cache: bool,
    },
    /// Remove unused build cache within space limits, in bytes
    PruneBuilder {
        /// Free space to aim for
        #[arg(long)]
        min_free_space: Option<u64>,
        /// Cache to always keep
        #[arg(long)]
        reserved_space: Option<u64>,
        /// Most unused cache to keep
        #[arg(long)]
        max_used_space: Option<u64>,
        /// Include internal and frontend records
        #[arg(long)]
        all: bool,
    },
    /// Print an IPAM snapshot as JSON
    Capacity {
        /// daemon.json path
        #[arg(long, default_value = DAEMON_JSON_PATH)]
        daemon_json: PathBuf,
    },
    /// Reserve trial slots, waiting until some are free
    Acquire {
        /// Slots wanted
        #[arg(long, allow_negative_numbers = true)]
        slots: i64,
        /// Name for this reservation
        #[arg(long)]
        holder: String,
        /// Process that owns the reservation (default: the calling process)
        #[arg(long, default_value_t = i64::from(std::os::unix::process::parent_id()))]
        pid: i64,
        /// Give up after this many seconds
        #[arg(long, allow_negative_numbers = true)]
        timeout_sec: Option<f64>,
        /// Do not clamp to Docker network capacity (docker0 trials)
        #[arg(long)]
        ignore_ipam: bool,
    },
    /// Drop a slot reservation
    Release {
        /// Holder id passed to acquire
        #[arg(long, default_value = "")]
        holder: String,
        /// Drop every holder owned by this pid
        #[arg(long, default_value_t = 0, allow_negative_numbers = true)]
        pid: i64,
    },
    /// Split free IPAM slots across parallel Harbor jobs (stdout: n workers free)
    FairShare {
        /// How many Harbor jobs want to run
        #[arg(long, allow_negative_numbers = true)]
        jobs: i64,
        /// Each job's requested -n / --n-concurrent
        #[arg(long, allow_negative_numbers = true)]
        requested: i64,
        /// Free slots to split instead of asking Docker
        #[arg(long, allow_negative_numbers = true)]
        free: Option<i64>,
    },
    /// Print daemon.json with /24 pools, merged into the existing file if present
    RecommendedDaemonJson {
        /// Existing daemon.json to merge
        #[arg(long, default_value = DAEMON_JSON_PATH)]
        daemon_json: PathBuf,
    },
}

/// Run `docker_networks`.
///
/// Parameters: arguments - arguments after the tool name.
///
/// Returns: 0 on success, 1 on failure, 2 for a usage error.
pub fn run(arguments: Vec<String>) -> u8 {
    trace!("docker_networks::run arguments={arguments:?}");
    let program = std::iter::once("docker_networks".to_owned());
    let code = match Arguments::try_parse_from(program.chain(arguments)) {
        Err(error) => {
            let _ = error.print();
            u8::try_from(error.exit_code()).unwrap_or(2)
        }
        Ok(parsed) => match execute(parsed.command) {
            Ok(output) => {
                if !output.is_empty() {
                    println!("{output}");
                }
                0
            }
            Err(message) => {
                log(&message);
                1
            }
        },
    };
    trace!("docker_networks::run result={code}");
    code
}

/// Execute one parsed command.
///
/// Parameters: command - parsed command.
///
/// Returns: the text for stdout, possibly empty, or an error message.
fn execute(command: Command) -> Result<String, String> {
    trace!("execute parameters=command");
    let output = match command {
        Command::DefaultN => default_trials().to_string(),
        Command::Prune { ipam_only, keep_builder_cache } => {
            one_line(&reclaim(!ipam_only, !ipam_only && !keep_builder_cache)?)
        }
        Command::PruneBuilder { min_free_space, reserved_space, max_used_space, all } => {
            let mut options: Vec<String> = all.then(|| "-a".to_owned()).into_iter().collect();
            for (name, value) in [
                ("--min-free-space", min_free_space),
                ("--reserved-space", reserved_space),
                ("--max-used-space", max_used_space),
            ] {
                options.extend(value.into_iter().flat_map(|v| [name.to_owned(), v.to_string()]));
            }
            if !prune_builder(&options) {
                return Err("build cache was not pruned".to_owned());
            }
            String::new()
        }
        Command::Capacity { daemon_json } => one_line(&current_capacity(&daemon_json)?),
        Command::Acquire { slots, holder, pid, timeout_sec, ignore_ipam } => {
            let request = Request { slots, holder: &holder, pid, timeout: timeout_sec, ignore_ipam };
            acquire(&request)?.to_string()
        }
        Command::Release { holder, pid } => {
            match (holder.as_str(), pid) {
                ("", 0) => return Err("release requires --holder or --pid".to_owned()),
                ("", pid) => release_pid(pid)?,
                (holder, _) => release(holder)?,
            }
            String::new()
        }
        Command::FairShare { jobs, requested, free } => fair_share(jobs, requested, free)?,
        Command::RecommendedDaemonJson { daemon_json } => {
            format!("{:#}", Value::Object(merge_recommended(load_daemon_json(&daemon_json))))
        }
    };
    trace!("execute output={output}");
    Ok(output)
}

/// Split free slots across jobs and describe the split.
///
/// Parameters: jobs - job count; requested - slots each job wants; free - free slots,
/// or None to ask Docker.
///
/// Returns: `slots workers free`, or an error message.
fn fair_share(jobs: i64, requested: i64, free: Option<i64>) -> Result<String, String> {
    trace!("fair_share jobs={jobs} requested={requested} free={free:?}");
    let free = match free {
        Some(free) => free,
        None => current_capacity(Path::new(DAEMON_JSON_PATH))?["free"].as_i64().unwrap_or(0),
    };
    let (slots, workers) = fair_share_slots(free, jobs, requested)?;
    log(&format!("fair-share jobs={jobs} requested={requested} free={free} → -n {slots} workers={workers}"));
    let output = format!("{slots} {workers} {free}");
    trace!("fair_share result={output}");
    Ok(output)
}

/// Format a flat JSON object on one line with a space after each separator.
///
/// Parameters: counts - object holding only numbers.
///
/// Returns: the text.
fn one_line(counts: &Value) -> String {
    trace!("one_line counts={counts}");
    let text = counts.to_string().replace(',', ", ").replace(':', ": ");
    trace!("one_line result={text}");
    text
}
