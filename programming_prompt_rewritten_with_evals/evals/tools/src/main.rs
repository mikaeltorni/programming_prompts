//! One binary holding every host-side eval tool; the first argument picks the tool.

mod archive;
mod docker_networks;
mod files;
mod json;
mod launcher;
mod parallel;
mod print_summary;
mod timestamps;
mod trace;
mod trials;

use std::process::ExitCode;

/// Dispatch to the named tool.
///
/// Parameters: none.
///
/// Returns: the tool's exit code, or 2 for an unknown tool.
fn main() -> ExitCode {
    // SAFETY: runs before any thread starts; restores the default so that a closed
    // pipe, as in `launch_benchmarks.sh --list | head`, ends the tool quietly.
    unsafe {
        libc::signal(libc::SIGPIPE, libc::SIG_DFL);
    }
    let mut arguments: Vec<String> = std::env::args().skip(1).collect();
    trace!("main arguments={arguments:?}");
    let tool = if arguments.is_empty() { String::new() } else { arguments.remove(0) };
    let code = match tool.as_str() {
        "archive" => archive::cli::run(arguments),
        "docker-networks" => docker_networks::cli::run(arguments),
        "launcher" => launcher::cli::run(arguments),
        "print-summary" => print_summary::run(&arguments),
        _ => {
            eprintln!("usage: eval-tools archive|docker-networks|launcher|print-summary [arguments]");
            2
        }
    };
    trace!("main result={code}");
    ExitCode::from(code)
}
