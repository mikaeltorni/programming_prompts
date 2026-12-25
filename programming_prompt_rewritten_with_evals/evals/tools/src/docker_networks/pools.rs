//! Address-pool capacity and slot arithmetic.

use crate::trace;
use serde_json::{Map, Value, json};
use std::net::IpAddr;

/// Docker's built-in pools: base network and the prefix length of each subnet.
pub const DEFAULT_ADDRESS_POOLS: [(&str, i64); 7] = [
    ("172.17.0.0/16", 16),
    ("172.18.0.0/16", 16),
    ("172.19.0.0/16", 16),
    ("172.20.0.0/14", 16),
    ("172.24.0.0/14", 16),
    ("172.28.0.0/14", 16),
    ("192.168.0.0/16", 20),
];
/// Pools that give room for thousands of trial networks.
pub const RECOMMENDED_ADDRESS_POOLS: [(&str, i64); 5] = [
    ("172.18.0.0/16", 24),
    ("172.19.0.0/16", 24),
    ("172.20.0.0/14", 24),
    ("172.24.0.0/13", 24),
    ("192.168.0.0/16", 24),
];
/// The subnet `docker0` uses unless Docker reports another.
pub const DEFAULT_BRIDGE_SUBNET: &str = "172.17.0.0/16";
/// Slots kept free for networks created outside the evals.
const SAFETY_MARGIN: i64 = 2;

/// One address pool: base network and subnet prefix length.
pub type Pool = (String, i64);

/// A parsed network: address bits, prefix length and address width.
struct Network {
    bits: u128,
    prefix: i64,
    width: i64,
}

/// Parse a network such as `172.17.0.0/16`.
///
/// Parameters: text - address with an optional prefix length.
///
/// Returns: the network, or an error naming the bad text.
fn parse_network(text: &str) -> Result<Network, String> {
    trace!("parse_network text={text}");
    let invalid = || format!("'{text}' does not appear to be an IPv4 or IPv6 network");
    let (address, prefix) = text.split_once('/').map_or((text, None), |(a, p)| (a, Some(p)));
    let (bits, width) = match address.parse::<IpAddr>().map_err(|_| invalid())? {
        IpAddr::V4(value) => (u128::from(value.to_bits()), 32),
        IpAddr::V6(value) => (value.to_bits(), 128),
    };
    let prefix = prefix.map_or(Ok(width), |p| p.parse::<i64>().map_err(|_| invalid()))?;
    if !(0..=width).contains(&prefix) {
        return Err(invalid());
    }
    trace!("parse_network prefix={prefix} width={width}");
    Ok(Network { bits, prefix, width })
}

/// Count the subnets one pool provides.
///
/// Parameters: base - pool network; size - prefix length of each subnet.
///
/// Returns: the count, 0 when the size does not fit, or an error for a bad network.
fn subnet_count(base: &str, size: i64) -> Result<i64, String> {
    trace!("subnet_count base={base} size={size}");
    let network = parse_network(base)?;
    let count = if size < network.prefix || size > network.width {
        0
    } else {
        1_i64 << (size - network.prefix).min(40)
    };
    trace!("subnet_count result={count}");
    Ok(count)
}

/// Count the networks users can create, leaving out the one `docker0` holds.
///
/// Parameters: pools - configured pools, or None for Docker's own; bridge - `docker0` subnet.
///
/// Returns: the capacity, or an error for a bad pool.
pub fn user_defined_capacity(pools: Option<&[Pool]>, bridge: &str) -> Result<i64, String> {
    trace!("user_defined_capacity pools={pools:?} bridge={bridge}");
    let defaults: Vec<Pool>;
    let chosen = match pools {
        Some(pools) => pools,
        None => {
            defaults = owned(&DEFAULT_ADDRESS_POOLS);
            &defaults
        }
    };
    let mut total = 0;
    let mut holds_bridge = false;
    let bridge = parse_network(bridge).ok();
    for (base, size) in chosen {
        total += subnet_count(base, *size)?;
        let parent = parse_network(base)?;
        holds_bridge |= bridge.as_ref().is_some_and(|bridge| {
            let shift = u32::try_from(parent.width - parent.prefix).unwrap_or(0);
            bridge.width == parent.width
                && bridge.prefix == *size
                && bridge.prefix >= parent.prefix
                && (shift == 128 || bridge.bits >> shift == parent.bits >> shift)
        });
    }
    let result = if holds_bridge { (total - 1).max(0) } else { total };
    trace!("user_defined_capacity result={result}");
    Ok(result)
}

/// Copy a constant pool table into owned pools.
///
/// Parameters: table - pool constants.
///
/// Returns: the pools.
fn owned(table: &[(&str, i64)]) -> Vec<Pool> {
    trace!("owned table={table:?}");
    let pools = table.iter().map(|(base, size)| ((*base).to_owned(), *size)).collect();
    trace!("owned result={pools:?}");
    pools
}

/// Read the pools set in Docker's daemon configuration.
///
/// Parameters: payload - parsed `daemon.json`, or None when absent.
///
/// Returns: the valid pools, or None when Docker's defaults apply.
pub fn parse_daemon_pools(payload: Option<&Map<String, Value>>) -> Option<Vec<Pool>> {
    trace!("parse_daemon_pools present={}", payload.is_some());
    let pools: Vec<Pool> = payload?
        .get("default-address-pools")?
        .as_array()?
        .iter()
        .filter_map(|item| {
            let base = item.get("base")?.as_str()?;
            Some((base.to_owned(), whole_number(item.get("size")?)?))
        })
        .collect();
    trace!("parse_daemon_pools result={pools:?}");
    if pools.is_empty() { None } else { Some(pools) }
}

/// Read a whole number stored as a JSON number or numeric text.
///
/// Parameters: value - JSON value.
///
/// Returns: the number, or None for anything else.
pub fn whole_number(value: &Value) -> Option<i64> {
    trace!("whole_number value={value}");
    #[allow(clippy::cast_possible_truncation)]
    let result = match value {
        Value::Number(number) => number.as_i64().or_else(|| number.as_f64().map(|n| n as i64)),
        Value::String(text) => text.trim().parse().ok(),
        _ => None,
    };
    trace!("whole_number result={result:?}");
    result
}

/// Put the recommended pools into a daemon configuration, keeping its other keys.
///
/// Parameters: existing - current configuration, or None.
///
/// Returns: the merged configuration.
pub fn merge_recommended(existing: Option<Map<String, Value>>) -> Map<String, Value> {
    trace!("merge_recommended present={}", existing.is_some());
    let mut data = existing.unwrap_or_default();
    let pools = RECOMMENDED_ADDRESS_POOLS
        .iter()
        .map(|(base, size)| json!({"base": base, "size": size}))
        .collect();
    data.insert("default-address-pools".to_owned(), Value::Array(pools));
    trace!("merge_recommended keys={}", data.len());
    data
}

/// Work out the most slots the evals may hold and how many are free.
///
/// Parameters: capacity - user-defined network capacity; used - existing networks;
/// harbor_live - existing trial networks; reserved - slots held by other jobs.
///
/// Returns: the slot limit and the free slots.
pub fn slot_room(capacity: i64, used: i64, harbor_live: i64, reserved: i64) -> (i64, i64) {
    trace!("slot_room capacity={capacity} used={used} harbor_live={harbor_live} reserved={reserved}");
    let limit = (capacity - SAFETY_MARGIN).max(1);
    let free = (limit - occupied_slots(used, harbor_live, reserved)).max(0);
    trace!("slot_room limit={limit} free={free}");
    (limit, free)
}

/// Count occupied slots without counting a reserved trial network twice.
///
/// Parameters: used - existing networks; harbor_live - existing trial networks;
/// reserved - reserved slots.
///
/// Returns: the occupied slots.
fn occupied_slots(used: i64, harbor_live: i64, reserved: i64) -> i64 {
    trace!("occupied_slots used={used} harbor_live={harbor_live} reserved={reserved}");
    let result = (used - harbor_live).max(0) + reserved + (harbor_live - reserved).max(0);
    trace!("occupied_slots result={result}");
    result
}

/// Decide how many trial slots a job gets now.
///
/// Parameters: requested - wanted slots; ipam_free - free network slots;
/// ipam_max - network slot limit; reserved - slots held by others; llm_cap - trial cap.
///
/// Returns: the granted slots, or None when the job must wait.
pub fn grant_trial_slots(
    requested: i64,
    ipam_free: i64,
    ipam_max: i64,
    reserved: i64,
    llm_cap: i64,
) -> Option<i64> {
    trace!("grant_trial_slots requested={requested} ipam_free={ipam_free} ipam_max={ipam_max} reserved={reserved} llm_cap={llm_cap}");
    let room = ipam_free.min(ipam_max).min(llm_cap - reserved);
    let result = (room >= 1).then(|| requested.max(1).min(room));
    trace!("grant_trial_slots result={result:?}");
    result
}

/// Split free slots across jobs that run in parallel.
///
/// Parameters: free - free slots; jobs - job count; requested - slots each job wants.
///
/// Returns: the slots per job and the jobs to run at once, or an error without jobs.
pub fn fair_share_slots(free: i64, jobs: i64, requested: i64) -> Result<(i64, i64), String> {
    trace!("fair_share_slots free={free} jobs={jobs} requested={requested}");
    if jobs < 1 {
        return Err("job_count must be >= 1".to_owned());
    }
    let result = if free < 1 {
        (1, 1)
    } else if free < jobs {
        (1, free)
    } else {
        (requested.max(1).min(free / jobs), jobs)
    };
    trace!("fair_share_slots result={result:?}");
    Ok(result)
}

#[cfg(test)]
#[path = "pools_tests.rs"]
mod tests;
