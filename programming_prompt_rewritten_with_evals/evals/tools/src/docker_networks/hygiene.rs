//! Reclaiming leftover trial containers, images and build cache.
//!
//! Harbor names one Compose project per trial, so every trial leaves its own image
//! tag. When Harbor's own cleanup fails, containers stay behind and hold resources.

use super::docker;
use super::leftovers::{is_leftover, is_trial_image, trial_session};
use super::live::prune_stale_networks;
use super::log;
use super::slots::live_run_stamps;
use crate::trace;
use serde_json::{Value, json};
use std::collections::{BTreeSet, HashSet};

/// Row format for listing containers.
const CONTAINER_FORMAT: &str =
    "{{.ID}}\t{{.Names}}\t{{.State}}\t{{.Label \"com.docker.compose.project.working_dir\"}}";

/// Remove trial containers that no live run owns.
///
/// Parameters: none.
///
/// Returns: the number removed, or an error when live runs cannot be read.
fn prune_containers() -> Result<usize, String> {
    trace!("prune_containers parameters=none");
    // List first: a run that starts afterwards cannot have a container in these rows.
    let rows = docker::rows(&["ps", "-a", "--format", CONTAINER_FORMAT]);
    let live = live_run_stamps()?;
    if !live.is_empty() {
        let stamps: Vec<&str> = live.iter().map(String::as_str).collect();
        log(&format!("reclaim protects live run stamp(s): {}", stamps.join(", ")));
    }
    let (mut ids, mut leftovers, mut protected) = (Vec::new(), Vec::new(), 0);
    for row in &rows {
        let parts: Vec<&str> = row.split('\t').collect();
        let [id, name, state, rest @ ..] = parts.as_slice() else { continue };
        if is_leftover(name, rest.first().unwrap_or(&""), &live) {
            ids.push(*id);
            leftovers.push((*name, *state));
        } else if trial_session(name).is_some() {
            protected += 1;
        }
    }
    let (mut removed, mut running) = (0, 0);
    for ((name, state), finished) in leftovers.iter().zip(docker::run_each(&["rm", "-f"], &ids)) {
        if finished.ok {
            removed += 1;
            running += usize::from(state.trim().eq_ignore_ascii_case("running"));
        } else {
            log(&format!("could not remove container {name}: {}", finished.stderr.trim()));
        }
    }
    if protected > 0 {
        log(&format!("kept {protected} Harbor trial container(s) owned by a live run"));
    }
    if removed > 0 {
        log(&format!("removed {removed} leftover Harbor container(s) ({running} still running)"));
    }
    trace!("prune_containers result={removed}");
    Ok(removed)
}

/// Remove trial images no container uses, unless a run is alive.
///
/// Parameters: none.
///
/// Returns: the number removed, or an error when live runs cannot be read.
fn prune_images() -> Result<usize, String> {
    trace!("prune_images parameters=none");
    let live: BTreeSet<String> = live_run_stamps()?;
    if !live.is_empty() {
        log("skipping Harbor image prune: an evals wrapper is still running");
        return Ok(0);
    }
    let containers = docker::rows(&["ps", "-a", "--format", "{{.Image}}\t{{.ID}}"]);
    let mut in_use = HashSet::new();
    for image in containers.iter().filter_map(|row| row.split('\t').next()) {
        in_use.insert(image);
        in_use.extend(image.split(':').next());
    }
    let images = docker::rows(&["images", "--format", "{{.Repository}}:{{.Tag}}\t{{.ID}}"]);
    let unused: Vec<&str> = images
        .iter()
        .map(|row| row.split_once('\t').unwrap_or((row, "")))
        .filter(|(reference, id)| {
            let repository = reference.split(':').next().unwrap_or_default();
            is_trial_image(repository)
                && ![*reference, repository, *id].iter().any(|key| in_use.contains(key))
        })
        .map(|(reference, _)| reference)
        .collect();
    let mut removed = 0;
    for (reference, finished) in unused.iter().zip(docker::run_each(&["rmi", "-f"], &unused)) {
        if finished.ok {
            removed += 1;
        } else {
            log(&format!("could not remove image {reference}: {}", finished.stderr.trim()));
        }
    }
    if removed > 0 {
        log(&format!("removed {removed} unused Harbor trial image(s)"));
    }
    trace!("prune_images result={removed}");
    Ok(removed)
}

/// Remove unused build cache.
///
/// Parameters: options - extra `docker builder prune` arguments.
///
/// Returns: true when Docker accepted the command.
pub fn prune_builder(options: &[String]) -> bool {
    trace!("prune_builder options={options:?}");
    let mut arguments = vec!["builder", "prune", "-f"];
    arguments.extend(options.iter().map(String::as_str));
    let finished = docker::run(&arguments);
    if finished.ok {
        let summary = finished.stdout.trim().lines().last().unwrap_or("no unused cache");
        eprintln!("builder prune: {summary}");
    } else {
        eprintln!("builder prune failed: {}", finished.error());
    }
    trace!("prune_builder result={}", finished.ok);
    finished.ok
}

/// Remove everything finished or abandoned trials left in Docker.
///
/// Parameters: images - also remove unused trial images; builder_cache - also remove
/// unused build cache.
///
/// Returns: the counts removed as a JSON object, or an error when Docker or the state fails.
pub fn reclaim(images: bool, builder_cache: bool) -> Result<Value, String> {
    trace!("reclaim images={images} builder_cache={builder_cache}");
    let containers = prune_containers()?;
    let networks = prune_stale_networks()?;
    let removed_images = if images { prune_images()? } else { 0 };
    if builder_cache {
        prune_builder(&[]);
    }
    log(&format!(
        "reclaim containers={containers} networks={networks} images={removed_images} builder_cache={}",
        u8::from(builder_cache)
    ));
    let result = json!({"containers": containers, "networks": networks, "images": removed_images});
    trace!("reclaim result={result}");
    Ok(result)
}
