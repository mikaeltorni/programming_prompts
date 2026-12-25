//! Tests for address-pool capacity and slot arithmetic.

use super::*;

/// Check subnet counts and pool capacity.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn capacity_counts_subnets_and_leaves_out_docker0() {
    println!("parameters=none");
    assert_eq!(subnet_count("172.18.0.0/16", 16), Ok(1));
    assert_eq!(subnet_count("172.18.0.0/16", 24), Ok(256));
    assert_eq!(subnet_count("172.18.0.0/16", 8), Ok(0));
    assert!(subnet_count("nonsense", 24).is_err());
    assert_eq!(user_defined_capacity(None, ""), Ok(31));
    assert_eq!(user_defined_capacity(None, DEFAULT_BRIDGE_SUBNET), Ok(30));
    let recommended = owned(&RECOMMENDED_ADDRESS_POOLS);
    assert_eq!(user_defined_capacity(Some(&recommended), DEFAULT_BRIDGE_SUBNET), Ok(3840));
    println!("None");
}

/// Check that merging keeps other settings and parses back.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn recommended_pools_merge_and_parse() {
    println!("parameters=none");
    let existing = json!({"log-driver": "json-file"}).as_object().cloned();
    let merged = merge_recommended(existing);
    assert_eq!(merged["log-driver"], "json-file");
    assert_eq!(parse_daemon_pools(Some(&merged)), Some(owned(&RECOMMENDED_ADDRESS_POOLS)));
    assert_eq!(parse_daemon_pools(Some(&Map::new())), None);
    assert_eq!(parse_daemon_pools(None), None);
    println!("None");
}

/// Check how many slots a job gets.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn grants_respect_networks_and_cap() {
    println!("parameters=none");
    let unlimited = 1_000_000_000;
    for (requested, free, limit, reserved, cap, expected) in [
        (5, 28, 28, 0, 2, Some(2)),
        (5, 28, 28, 2, 2, None),
        (5, 5, 28, 0, 8, Some(5)),
        (5, 1, 28, 0, 8, Some(1)),
        (5, 0, 28, 0, 8, None),
        (20, 28, 28, 20, 20, None),
        (10, 28, 28, 0, 20, Some(10)),
        (20, 28, 28, 20, unlimited, Some(20)),
        (20, 13, 28, 0, unlimited, Some(13)),
        (20, unlimited, unlimited, 0, unlimited, Some(20)),
    ] {
        let got = grant_trial_slots(requested, free, limit, reserved, cap);
        assert_eq!(got, expected, "{requested} {free} {limit} {reserved} {cap}");
    }
    println!("None");
}

/// Check that reserved trial networks are counted once.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn occupied_slots_count_each_network_once() {
    println!("parameters=none");
    assert_eq!(occupied_slots(0, 0, 25), 25);
    assert_eq!(occupied_slots(25, 25, 25), 25);
    assert_eq!(occupied_slots(8, 8, 0), 8);
    assert_eq!(slot_room(30, 3, 1, 4), (28, 22));
    println!("None");
}

/// Check how free slots are split across jobs.
///
/// Parameters: none.
///
/// Returns: None.
#[test]
fn fair_share_splits_free_slots() {
    println!("parameters=none");
    for (free, jobs, requested, expected) in [
        (18, 4, 5, (4, 4)),
        (18, 4, 2, (2, 4)),
        (20, 2, 5, (5, 2)),
        (3, 4, 5, (1, 3)),
        (0, 4, 5, (1, 1)),
        (5, 1, 5, (5, 1)),
        (5, 5, 5, (1, 5)),
    ] {
        assert_eq!(fair_share_slots(free, jobs, requested), Ok(expected), "{free} {jobs} {requested}");
    }
    assert!(fair_share_slots(5, 0, 5).is_err());
    println!("None");
}
