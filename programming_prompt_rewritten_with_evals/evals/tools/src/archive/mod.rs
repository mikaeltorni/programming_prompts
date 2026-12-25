//! Archiving Harbor benchmark jobs into readable run folders.

pub mod cli;
mod jobs;
mod projects;
mod results;
mod run_name;
pub mod runtime;
mod scores;
mod table;

/// Write one diagnostic line to stderr.
///
/// Parameters: message - text containing no secrets.
///
/// Returns: None.
fn log(message: &str) {
    eprintln!("archive: {message}");
}
