//! Slot reservations shared by every eval job on this machine.

use super::hygiene::reclaim;
use super::live::{DAEMON_JSON_PATH, Usage, list_networks, usage};
use super::log;
use super::pools::{grant_trial_slots, slot_room, whole_number};
use crate::trace;
use serde_json::{Map, Value, json};
use std::collections::BTreeSet;
use std::fs::{self, File};
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

/// Stands for "no limit".
const UNLIMITED: i64 = 1_000_000_000;
/// Trials to run at once when nothing else sets a number.
const DEFAULT_TRIALS: i64 = 64;
/// Wait between attempts to get slots.
const POLL: Duration = Duration::from_secs(1);
/// Wait between progress messages.
const LOG_INTERVAL: Duration = Duration::from_secs(15);

/// A request for trial slots.
pub struct Request<'a> {
    pub slots: i64,
    pub holder: &'a str,
    pub pid: i64,
    pub timeout: Option<f64>,
    pub ignore_ipam: bool,
}

/// Slot counts seen by one attempt.
struct Snapshot {
    capacity: i64,
    used: i64,
    limit: i64,
    reserved: i64,
    free: i64,
}

/// Read an environment variable, ignoring surrounding spaces.
///
/// Parameters: name - variable name.
///
/// Returns: the value, or None when unset or blank.
fn setting(name: &str) -> Option<String> {
    trace!("setting name={name}");
    let value = std::env::var(name).unwrap_or_default().trim().to_owned();
    trace!("setting value={value}");
    (!value.is_empty()).then_some(value)
}

/// Locate and create the directory for the lock and state files.
///
/// Parameters: none.
///
/// Returns: the directory, or an error when it cannot be created.
fn slot_dir() -> Result<PathBuf, String> {
    trace!("slot_dir parameters=none");
    let path = setting("HARBOR_DOCKER_SLOT_DIR").map_or_else(
        || {
            PathBuf::from(setting("XDG_RUNTIME_DIR").unwrap_or_else(|| "/tmp".to_owned()))
                .join("programming-prompts-harbor-docker")
        },
        PathBuf::from,
    );
    fs::create_dir_all(&path).map_err(|error| format!("cannot create {}: {error}", path.display()))?;
    trace!("slot_dir result={}", path.display());
    Ok(path)
}

/// Read the reservations out of saved state.
///
/// Parameters: raw - state file text.
///
/// Returns: reservations by holder, empty for missing or invalid state.
fn parse_state(raw: &str) -> Map<String, Value> {
    trace!("parse_state bytes={}", raw.len());
    let holders = match serde_json::from_str::<Value>(raw) {
        Ok(Value::Object(mut state)) => match state.remove("holders") {
            Some(Value::Object(holders)) => holders,
            _ => Map::new(),
        },
        _ => Map::new(),
    };
    trace!("parse_state holders={}", holders.len());
    holders
}

/// Work on the reservations while holding the machine-wide lock.
///
/// Parameters: write - save the reservations afterwards; work - what to do with them.
///
/// Returns: the work's result, or an error when the files cannot be used.
pub fn with_state<T>(
    write: bool,
    work: impl FnOnce(&mut Map<String, Value>) -> T,
) -> Result<T, String> {
    trace!("with_state write={write}");
    let directory = slot_dir()?;
    let failed = |error: std::io::Error| format!("cannot use {}: {error}", directory.display());
    let lock = File::options()
        .append(true)
        .create(true)
        .open(directory.join("slots.lock"))
        .map_err(failed)?;
    lock.lock().map_err(failed)?;
    let path = directory.join("slots.json");
    let mut holders = parse_state(&fs::read_to_string(&path).unwrap_or_default());
    let result = work(&mut holders);
    if write {
        fs::write(&path, format!("{:#}\n", json!({ "holders": holders }))).map_err(failed)?;
    }
    trace!("with_state holders={}", holders.len());
    Ok(result)
}

/// Check whether a process exists and belongs to this user.
///
/// Parameters: pid - process id.
///
/// Returns: true when it can be signalled.
fn pid_alive(pid: i64) -> bool {
    trace!("pid_alive pid={pid}");
    let alive = i32::try_from(pid).is_ok_and(|pid| {
        // SAFETY: signal 0 only checks the process; it sends nothing and touches no memory.
        pid > 0 && unsafe { libc::kill(pid, 0) } == 0
    });
    trace!("pid_alive result={alive}");
    alive
}

/// Read a number from a reservation.
///
/// Parameters: info - reservation; key - field name.
///
/// Returns: the number, or 0 when missing or invalid.
fn number(info: &Value, key: &str) -> i64 {
    trace!("number key={key}");
    let result = info.get(key).and_then(whole_number).unwrap_or(0);
    trace!("number result={result}");
    result
}

/// Drop reservations whose process has ended, and log how many.
///
/// Parameters: holders - reservations by holder.
///
/// Returns: None.
pub fn reap_and_log(holders: &mut Map<String, Value>) {
    trace!("reap_and_log holders={}", holders.len());
    let before = holders.len();
    holders.retain(|_, info| pid_alive(number(info, "pid")));
    if holders.len() < before {
        log(&format!("reaped {} dead slot holder(s)", before - holders.len()));
    }
    trace!("reap_and_log result=None");
}

/// Add up reserved slots.
///
/// Parameters: holders - reservations by holder; excluding - holder to leave out.
///
/// Returns: the reserved slots.
pub fn reserved_slots(holders: &Map<String, Value>, excluding: &str) -> i64 {
    trace!("reserved_slots holders={} excluding={excluding}", holders.len());
    let total = holders
        .iter()
        .filter(|(holder, _)| *holder != excluding)
        .map(|(_, info)| number(info, "slots").max(0))
        .sum();
    trace!("reserved_slots result={total}");
    total
}

/// List the runs whose wrapper is still alive.
///
/// Parameters: none.
///
/// Returns: the run stamps, or an error when the state cannot be read.
pub fn live_run_stamps() -> Result<BTreeSet<String>, String> {
    trace!("live_run_stamps parameters=none");
    let stamps = with_state(false, |holders| {
        holders
            .iter()
            .filter(|(_, info)| pid_alive(number(info, "pid")))
            .filter_map(|(holder, _)| holder.split(':').next())
            .map(|stamp| stamp.trim().to_owned())
            .filter(|stamp| !stamp.is_empty())
            .collect()
    })?;
    trace!("live_run_stamps result={stamps:?}");
    Ok(stamps)
}

/// Read the machine-wide cap on trials from `EVAL_LLM_MAX_CONCURRENT`.
///
/// Parameters: none.
///
/// Returns: the cap, or `UNLIMITED` when unset, invalid or not positive.
fn trial_cap() -> i64 {
    trace!("trial_cap parameters=none");
    let cap = match setting("EVAL_LLM_MAX_CONCURRENT").map(|raw| (raw.parse::<i64>(), raw)) {
        None => UNLIMITED,
        Some((Err(_), raw)) => {
            log(&format!("ignoring invalid EVAL_LLM_MAX_CONCURRENT='{raw}'"));
            UNLIMITED
        }
        Some((Ok(value), _)) if value <= 0 => {
            log("EVAL_LLM_MAX_CONCURRENT<=0: LLM cap disabled");
            UNLIMITED
        }
        Some((Ok(value), _)) => value,
    };
    trace!("trial_cap result={cap}");
    cap
}

/// Choose the trials to run at once when the caller gave no number.
///
/// Parameters: none.
///
/// Returns: the trial cap, or 64 without one.
pub fn default_trials() -> i64 {
    trace!("default_trials parameters=none");
    let cap = trial_cap();
    let result = if cap == UNLIMITED { DEFAULT_TRIALS } else { cap };
    trace!("default_trials result={result}");
    result
}

/// Count slots for one attempt, dropping dead reservations first.
///
/// Parameters: holders - locked reservations; request - slot request.
///
/// Returns: the counts, or an error for a bad configured pool.
fn snapshot(holders: &mut Map<String, Value>, request: &Request) -> Result<Snapshot, String> {
    trace!("snapshot holders={} holder={}", holders.len(), request.holder);
    reap_and_log(holders);
    let reserved = reserved_slots(holders, request.holder);
    let result = if request.ignore_ipam {
        Snapshot { capacity: UNLIMITED, used: 0, limit: UNLIMITED, reserved, free: UNLIMITED }
    } else {
        let networks = list_networks().unwrap_or_else(|error| {
            log(&error);
            Vec::new()
        });
        let Usage { capacity, used, harbor_live } = usage(&networks, Path::new(DAEMON_JSON_PATH))?;
        let (limit, free) = slot_room(capacity, used, harbor_live, reserved);
        Snapshot { capacity, used, limit, reserved, free }
    };
    trace!("snapshot free={} reserved={}", result.free, result.reserved);
    Ok(result)
}

/// Reserve slots if any are free.
///
/// Parameters: holders - locked reservations; request - slot request; seen - current counts.
///
/// Returns: the granted slots, or None when the job must wait.
fn try_grant(holders: &mut Map<String, Value>, request: &Request, seen: &Snapshot) -> Option<i64> {
    trace!("try_grant holder={} slots={}", request.holder, request.slots);
    let cap = trial_cap();
    let Snapshot { capacity, used, limit, reserved, free } = seen;
    let granted = grant_trial_slots(request.slots, *free, *limit, *reserved, cap)?;
    let holder = request.holder;
    if holders.get(holder).is_none_or(|info| number(info, "slots") != granted) {
        let host = fs::read_to_string("/proc/sys/kernel/hostname").unwrap_or_default();
        let info = json!({"pid": request.pid, "slots": granted, "host": host.trim()});
        holders.insert(holder.to_owned(), info);
        if granted < request.slots {
            log(&format!(
                "clamped -n {} → {granted} (llm_cap={cap} IPAM free={free} max_slots={limit})",
                request.slots
            ));
        }
        let networks = if *capacity == UNLIMITED {
            "IPAM ignored, trials use docker0".to_owned()
        } else {
            format!("docker user-defined={used}/{capacity}")
        };
        log(&format!(
            "acquired {granted} slot(s) for {holder} (reserved others={reserved} llm_cap={cap}; {networks})"
        ));
    }
    trace!("try_grant result={granted}");
    Some(granted)
}

/// Reserve slots, waiting until some are free.
///
/// Parameters: request - slot request.
///
/// Returns: the granted slots, or an error for a bad request, a timeout or unusable state.
pub fn acquire(request: &Request) -> Result<i64, String> {
    trace!("acquire slots={} holder={} pid={}", request.slots, request.holder, request.pid);
    if request.slots < 1 {
        return Err("--slots must be >= 1".to_owned());
    }
    if request.holder.trim().is_empty() {
        return Err("--holder is required".to_owned());
    }
    reclaim(true, false)?;
    let started = Instant::now();
    let mut last_log: Option<Instant> = None;
    loop {
        let (seen, granted) = with_state(true, |holders| {
            let seen = snapshot(holders, request)?;
            let granted = try_grant(holders, request, &seen);
            Ok::<_, String>((seen, granted))
        })??;
        if let Some(granted) = granted {
            trace!("acquire result={granted}");
            return Ok(granted);
        }
        if request.timeout.is_some_and(|limit| started.elapsed().as_secs_f64() >= limit) {
            return Err(format!(
                "timed out waiting for {} Docker network slots (capacity={} used={} reserved={})",
                request.slots, seen.capacity, seen.used, seen.reserved
            ));
        }
        if last_log.is_none_or(|last| last.elapsed() >= LOG_INTERVAL) {
            log(&format!(
                "waiting for coding-trial slot(s) requested={} llm_cap={} IPAM free={} reserved={}",
                request.slots, trial_cap(), seen.free, seen.reserved
            ));
            last_log = Some(Instant::now());
            reclaim(true, false)?;
        }
        std::thread::sleep(POLL);
    }
}

/// Release one holder's slots.
///
/// Parameters: holder - holder given to `acquire`.
///
/// Returns: None, or an error when the state cannot be used.
pub fn release(holder: &str) -> Result<(), String> {
    trace!("release holder={holder}");
    match with_state(true, |holders| holders.remove(holder))? {
        Some(info) => log(&format!("released {} slot(s) for {holder}", number(&info, "slots"))),
        None => log(&format!("no slot holder {holder} to release")),
    }
    trace!("release result=None");
    Ok(())
}

/// Release every slot one process holds.
///
/// Parameters: pid - process id.
///
/// Returns: None, or an error when the state cannot be used.
pub fn release_pid(pid: i64) -> Result<(), String> {
    trace!("release_pid pid={pid}");
    if pid > 0 {
        with_state(true, |holders| {
            holders.retain(|holder, info| {
                let keep = number(info, "pid") != pid;
                if !keep {
                    let slots = number(info, "slots");
                    log(&format!("released {slots} slot(s) for {holder} (pid={pid})"));
                }
                keep
            });
        })?;
    }
    trace!("release_pid result=None");
    Ok(())
}
