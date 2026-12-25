//! Host Docker hygiene and the cross-process slot lock for Harbor eval jobs.

pub mod cli;
mod docker;
mod hygiene;
mod leftovers;
mod live;
mod pools;
mod slots;
mod stale;

/// Write one diagnostic line to stderr.
///
/// Parameters: message - text containing no secrets.
///
/// Returns: None.
fn log(message: &str) {
    eprintln!("docker_networks: {message}");
}
