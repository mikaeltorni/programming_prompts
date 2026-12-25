//! The X11 desktop: monitors, this window's position and new terminal windows.

use super::geometry::{Monitor, Rect, monitor_at, parse_monitors};
use super::log;
use crate::trace;
use std::collections::HashMap;
use std::env;
use std::io;
use std::os::unix::process::CommandExt;
use std::path::Path;
use std::process::Command;
use std::thread::sleep;
use std::time::Duration;

/// Size of a GNOME Terminal window in columns and rows.
const GNOME_SIZE: &str = "100x32";
/// Tries to move a new window, which may not be ready at first.
const MOVE_TRIES: u32 = 3;
/// Wait after the first failed move; later waits grow by the same amount.
const MOVE_WAIT: Duration = Duration::from_millis(150);

/// Run a desktop command.
///
/// Parameters: arguments - program and its arguments.
///
/// Returns: its output, or an error naming the command.
fn capture(arguments: &[&str]) -> Result<String, String> {
    trace!("capture arguments={arguments:?}");
    let failed = |reason: &str| format!("{} failed: {}", arguments.join(" "), reason.trim());
    let output =
        Command::new(arguments[0]).args(&arguments[1..]).output().map_err(|error| failed(&error.to_string()))?;
    let text = String::from_utf8_lossy(&output.stdout).into_owned();
    if !output.status.success() {
        let error = String::from_utf8_lossy(&output.stderr);
        return Err(failed(if error.is_empty() { &text } else { &error }));
    }
    trace!("capture bytes={}", text.len());
    Ok(text)
}

/// Find the centre of the window that started the launcher.
///
/// Parameters: none.
///
/// Returns: its x and y, or an error when the window cannot be read.
fn window_center() -> Result<(i64, i64), String> {
    trace!("window_center parameters=none");
    let own = env::var("WINDOWID").unwrap_or_default().trim().to_owned();
    let window = if own.is_empty() { capture(&["xdotool", "getactivewindow"])?.trim().to_owned() } else { own };
    let geometry = capture(&["xdotool", "getwindowgeometry", "--shell", &window])?;
    let values: HashMap<&str, i64> = geometry
        .lines()
        .filter_map(|line| line.split_once('='))
        .filter_map(|(key, value)| Some((key, value.trim().parse().ok()?)))
        .collect();
    let value = |key: &str| values.get(key).copied().unwrap_or(0);
    let result = (value("X") + value("WIDTH") / 2, value("Y") + value("HEIGHT") / 2);
    trace!("window_center result={result:?}");
    Ok(result)
}

/// Find the monitor showing the window that started the launcher.
///
/// Parameters: none.
///
/// Returns: the monitor and the window's centre, or an error.
pub fn current_monitor() -> Result<(Monitor, (i64, i64)), String> {
    trace!("current_monitor parameters=none");
    let mut monitors = parse_monitors(&capture(&["xrandr", "--current"])?);
    let (x, y) = window_center()?;
    let index = monitor_at(&monitors, x, y).and_then(|found| monitors.iter().position(|monitor| monitor == found));
    let monitor = monitors.swap_remove(index.ok_or("xrandr reported no connected monitors")?);
    trace!("current_monitor result={monitor:?}");
    Ok((monitor, (x, y)))
}

/// Check whether a program is on PATH.
///
/// Parameters: program - program name.
///
/// Returns: true when it is.
fn installed(program: &str) -> bool {
    trace!("installed program={program}");
    let result = env::var_os("PATH").is_some_and(|path| env::split_paths(&path).any(|part| part.join(program).is_file()));
    trace!("installed result={result}");
    result
}

/// Choose the terminal: Kitty from inside Kitty, otherwise GNOME Terminal first.
///
/// Parameters: none.
///
/// Returns: true for Kitty, or an error when neither is installed.
fn use_kitty() -> Result<bool, String> {
    trace!("use_kitty parameters=none");
    let inside = env::var_os("KITTY_WINDOW_ID").is_some_and(|id| !id.is_empty())
        || env::var_os("TERM").is_some_and(|term| term == "xterm-kitty");
    let result = match (installed("kitty"), installed("gnome-terminal")) {
        (true, gnome) => inside || !gnome,
        (false, true) => false,
        (false, false) => return Err("need gnome-terminal or kitty on PATH".to_owned()),
    };
    trace!("use_kitty result={result}");
    Ok(result)
}

/// Open a terminal that outlives the launcher.
///
/// Parameters: title - window title; directory - working directory; script - Bash
/// script to run; area - wanted window area.
///
/// Returns: None, or an error when it cannot start.
pub fn open_terminal(title: &str, directory: &Path, script: &str, area: Rect) -> Result<(), String> {
    trace!("open_terminal title={title} directory={} area={area:?}", directory.display());
    let Rect { x, y, width, height } = area;
    let kitty = use_kitty()?;
    let program = if kitty { "kitty" } else { "gnome-terminal" };
    let mut command = Command::new(program);
    if kitty {
        command.args(["--title", title, "--detach", "--directory"]).arg(directory);
        for setting in [
            "remember_window_size=no".to_owned(),
            format!("initial_window_width={width}"),
            format!("initial_window_height={height}"),
        ] {
            command.args(["-o", &setting]);
        }
    } else {
        command
            .arg(format!("--title={title}"))
            .arg(format!("--geometry={GNOME_SIZE}+{x}+{y}"))
            .arg(format!("--working-directory={}", directory.display()))
            .arg("--");
    }
    command.args(["bash", "-lc", script]).current_dir(directory);
    // SAFETY: setsid is async-signal-safe and touches no memory of this process.
    unsafe {
        command.pre_exec(|| if libc::setsid() < 0 { Err(io::Error::last_os_error()) } else { Ok(()) });
    }
    log(&format!("spawn {program} title='{title}' at {x},{y} {width}x{height}"));
    command.spawn().map_err(|error| format!("cannot start {program}: {error}"))?;
    trace!("open_terminal result=None");
    Ok(())
}

/// Move a new window into place, logging when that fails.
///
/// Parameters: title - window title; area - wanted window area.
///
/// Returns: None.
pub fn place_window(title: &str, area: Rect) {
    trace!("place_window title={title} area={area:?}");
    let (x, y) = (area.x.to_string(), area.y.to_string());
    let arguments = ["xdotool", "search", "--sync", "--limit", "1", "--name", title, "windowmove", &x, &y];
    let mut problem = String::new();
    for attempt in 1..=MOVE_TRIES {
        match capture(&arguments) {
            Ok(_) => {
                log(&format!("moved '{title}' to {x},{y}"));
                trace!("place_window result=None");
                return;
            }
            Err(error) => problem = error,
        }
        sleep(MOVE_WAIT * attempt);
    }
    log(&format!("could not move '{title}' onto this monitor: {problem}"));
    trace!("place_window result=None");
}
