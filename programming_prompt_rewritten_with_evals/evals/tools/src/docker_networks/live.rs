//! Live Docker network and daemon state.

use super::docker;
use super::log;
use super::pools::{DEFAULT_BRIDGE_SUBNET, parse_daemon_pools, slot_room, user_defined_capacity};
use super::slots::{reap_and_log, reserved_slots, with_state};
use super::stale::{is_stale_network, is_trial_network};
use crate::trace;
use serde_json::{Map, Value, json};
use std::path::Path;

/// Docker's daemon configuration file.
pub const DAEMON_JSON_PATH: &str = "/etc/docker/daemon.json";
/// Networks Docker always has.
const BUILTIN_NETWORKS: [&str; 3] = ["bridge", "host", "none"];

/// Network capacity and current use.
pub struct Usage {
    pub capacity: i64,
    pub used: i64,
    pub harbor_live: i64,
}

/// Read Docker's daemon configuration.
///
/// Parameters: path - configuration file.
///
/// Returns: the settings, or None when missing or invalid.
pub fn load_daemon_json(path: &Path) -> Option<Map<String, Value>> {
    trace!("load_daemon_json path={}", path.display());
    let text = std::fs::read_to_string(path).ok()?;
    let result = match serde_json::from_str(&text) {
        Ok(Value::Object(settings)) => Some(settings),
        Ok(_) => None,
        Err(_) => {
            log(&format!("ignoring invalid JSON in {}", path.display()));
            None
        }
    };
    trace!("load_daemon_json present={}", result.is_some());
    result
}

/// Inspect every Docker network.
///
/// Parameters: none.
///
/// Returns: the networks, or an error when Docker fails.
pub fn list_networks() -> Result<Vec<Value>, String> {
    trace!("list_networks parameters=none");
    let listed = docker::run(&["network", "ls", "-q"]);
    if !listed.ok {
        return Err(format!("docker network ls failed: {}", listed.stderr.trim()));
    }
    let ids = docker::lines(&listed.stdout);
    if ids.is_empty() {
        return Ok(Vec::new());
    }
    let mut arguments = vec!["network", "inspect"];
    arguments.extend(ids.iter().map(String::as_str));
    // A network can vanish after listing; Docker then fails but still prints the others.
    let inspected = docker::run(&arguments);
    let parsed = serde_json::from_str::<Vec<Value>>(&inspected.stdout);
    let networks = match parsed {
        Ok(networks) if inspected.ok || !networks.is_empty() => networks,
        _ => return Err(format!("docker {} failed: {}", arguments.join(" "), inspected.error())),
    };
    trace!("list_networks count={}", networks.len());
    Ok(networks)
}

/// Read a network's name.
///
/// Parameters: network - inspected network.
///
/// Returns: the name, or empty text.
fn name_of(network: &Value) -> &str {
    let name = network["Name"].as_str().unwrap_or_default();
    trace!("name_of network={name}");
    name
}

/// Find the IPv4 subnet `docker0` uses.
///
/// Parameters: networks - inspected networks.
///
/// Returns: the subnet, or Docker's default.
fn bridge_subnet(networks: &[Value]) -> &str {
    trace!("bridge_subnet networks={}", networks.len());
    let result = networks
        .iter()
        .find(|network| name_of(network) == "bridge")
        .and_then(|network| network["IPAM"]["Config"].as_array())
        .into_iter()
        .flatten()
        .filter_map(|config| config["Subnet"].as_str())
        .find(|subnet| !subnet.contains(':'))
        .unwrap_or(DEFAULT_BRIDGE_SUBNET);
    trace!("bridge_subnet result={result}");
    result
}

/// Measure network capacity and use.
///
/// Parameters: networks - inspected networks; daemon_path - Docker configuration file.
///
/// Returns: the usage, or an error for a bad configured pool.
#[allow(clippy::cast_possible_wrap)]
pub fn usage(networks: &[Value], daemon_path: &Path) -> Result<Usage, String> {
    trace!("usage networks={} daemon_path={}", networks.len(), daemon_path.display());
    let pools = parse_daemon_pools(load_daemon_json(daemon_path).as_ref());
    let names = || networks.iter().map(name_of);
    let usage = Usage {
        capacity: user_defined_capacity(pools.as_deref(), bridge_subnet(networks))?,
        used: names().filter(|name| !BUILTIN_NETWORKS.contains(name)).count() as i64,
        harbor_live: names().filter(|name| is_trial_network(name)).count() as i64,
    };
    trace!("usage capacity={} used={} harbor_live={}", usage.capacity, usage.used, usage.harbor_live);
    Ok(usage)
}

/// Snapshot capacity, use and reservations.
///
/// Parameters: daemon_path - Docker configuration file.
///
/// Returns: the counts as a JSON object, or an error when Docker or the lock fails.
pub fn current_capacity(daemon_path: &Path) -> Result<Value, String> {
    trace!("current_capacity daemon_path={}", daemon_path.display());
    let Usage { capacity, used, harbor_live } = usage(&list_networks()?, daemon_path)?;
    let reserved = with_state(true, |state| {
        reap_and_log(state);
        reserved_slots(state, "")
    })?;
    let (max_slots, free) = slot_room(capacity, used, harbor_live, reserved);
    let result = json!({
        "capacity": capacity, "used": used, "harbor_live": harbor_live,
        "reserved": reserved, "max_slots": max_slots, "free": free,
    });
    trace!("current_capacity result={result}");
    Ok(result)
}

/// Remove empty trial networks that were left behind.
///
/// Parameters: none.
///
/// Returns: the number removed, or an error when Docker cannot list networks.
pub fn prune_stale_networks() -> Result<usize, String> {
    trace!("prune_stale_networks parameters=none");
    let networks = list_networks()?;
    let now = std::time::SystemTime::now().into();
    let stale: Vec<&str> = networks
        .iter()
        .filter(|network| {
            let containers = network["Containers"].as_object().map_or(0, Map::len);
            let created = network["Created"].as_str().unwrap_or_default();
            is_stale_network(name_of(network), containers, created, now)
        })
        .map(name_of)
        .collect();
    let mut removed = Vec::new();
    for (name, finished) in stale.iter().zip(docker::run_each(&["network", "rm"], &stale)) {
        if finished.ok {
            removed.push(*name);
        } else {
            log(&format!("could not remove {name}: {}", finished.error()));
        }
    }
    if removed.is_empty() {
        log("no stale Harbor networks to prune");
    } else {
        log(&format!("pruned {} stale Harbor network(s): {}", removed.len(), removed.join(", ")));
    }
    trace!("prune_stale_networks result={}", removed.len());
    Ok(removed.len())
}
