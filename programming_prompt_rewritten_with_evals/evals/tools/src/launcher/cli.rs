//! Command line of `launch_benchmarks.sh`.

use super::launch::launch;
use super::presets::{load, resolve, save};
use super::shipped::shipped_presets;
use super::{log, menu};
use crate::trace;
use clap::Parser;
use std::env;
use std::io::{self, IsTerminal};
use std::path::Path;

/// Start saved Harbor benchmark presets, one terminal per job.
///
/// Windows open staggered at normal size on the monitor that shows this terminal.
/// Without options a menu opens. Presets are the JSON files in `evals/presets/`.
#[derive(Parser)]
#[command(name = "launch_benchmarks.sh", infer_long_args = true)]
struct Arguments {
    /// Launch this preset (name or path) without the menu
    #[arg(long, default_value = "")]
    preset: String,
    /// Print presets and exit
    #[arg(long)]
    list: bool,
    /// Rewrite the shipped positive and baseline presets
    #[arg(long)]
    write_presets: bool,
    /// With --preset: show the jobs and positions without opening windows
    #[arg(long)]
    dry_run: bool,
    /// Run this tool's tests
    #[arg(long)]
    self_test: bool,
}

/// Run the launcher.
///
/// Parameters: arguments - arguments after the tool name.
///
/// Returns: 0 on success, 1 on failure, 2 for a usage error.
pub fn run(arguments: Vec<String>) -> u8 {
    trace!("launcher::run arguments={arguments:?}");
    let program = std::iter::once("launch_benchmarks.sh".to_owned());
    let code = match Arguments::try_parse_from(program.chain(arguments)) {
        Err(error) => {
            let _ = error.print();
            u8::try_from(error.exit_code()).unwrap_or(2)
        }
        Ok(parsed) => execute(&parsed).unwrap_or_else(|error| {
            eprintln!("{error}");
            1
        }),
    };
    trace!("launcher::run result={code}");
    code
}

/// Carry out the chosen action in the current folder, which holds `presets`.
///
/// Parameters: arguments - parsed options.
///
/// Returns: the exit code, or an error message.
fn execute(arguments: &Arguments) -> Result<u8, String> {
    trace!("launcher::execute parameters=parsed");
    let evals = env::current_dir().map_err(|error| error.to_string())?;
    let directory = evals.join("presets");
    let mut code = 0;
    if arguments.self_test {
        // The shell entry point handles this option when it comes first.
        eprintln!("--self-test must be the first and only option");
        code = 2;
    } else if arguments.write_presets {
        write_shipped(&directory)?;
    } else if arguments.list {
        menu::print_presets(&directory, &format!("No presets in {}", directory.display()));
    } else if !arguments.preset.is_empty() {
        launch(&load(&resolve(&arguments.preset, &directory)?)?, &evals, arguments.dry_run)?;
    } else if io::stdin().is_terminal() {
        menu::run(&mut io::stdin().lock(), &evals, &directory)?;
    } else {
        eprintln!("No TTY. Use --preset NAME, --list, or --self-test.");
        code = 2;
    }
    trace!("launcher::execute result={code}");
    Ok(code)
}

/// Rewrite every shipped preset.
///
/// Parameters: directory - presets folder.
///
/// Returns: None, or an error naming the path.
fn write_shipped(directory: &Path) -> Result<(), String> {
    trace!("write_shipped directory={}", directory.display());
    let presets = shipped_presets();
    for preset in &presets {
        save(preset, directory)?;
    }
    log(&format!("wrote {} shipped preset(s) under {}", presets.len(), directory.display()));
    trace!("write_shipped result=None");
    Ok(())
}
