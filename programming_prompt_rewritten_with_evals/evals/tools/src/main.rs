//! One binary holding every host-side eval tool; the first argument picks the tool.

mod docker_networks;
mod trace;

use std::process::ExitCode;

/// Dispatch to the named tool.
///
/// Parameters: none.
///
/// Returns: the tool's exit code, or 2 for an unknown tool.
fn main() -> ExitCode {
    let mut arguments: Vec<String> = std::env::args().skip(1).collect();
    trace!("main arguments={arguments:?}");
    let tool = if arguments.is_empty() { String::new() } else { arguments.remove(0) };
    let code = match tool.as_str() {
        "docker-networks" => docker_networks::cli::run(arguments),
        _ => {
            eprintln!("usage: eval-tools docker-networks [arguments]");
            2
        }
    };
    trace!("main result={code}");
    ExitCode::from(code)
}
