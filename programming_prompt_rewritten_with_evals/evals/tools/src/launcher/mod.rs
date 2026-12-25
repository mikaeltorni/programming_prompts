//! Benchmark launcher: saved presets, each job in its own terminal on this monitor.

pub mod cli;
mod display;
mod geometry;
mod launch;
mod menu;
mod presets;
mod script;
mod shipped;

/// Write one diagnostic line to stderr.
///
/// Parameters: message - text containing no secrets.
///
/// Returns: None.
fn log(message: &str) {
    eprintln!("launch_benchmarks: {message}");
}
