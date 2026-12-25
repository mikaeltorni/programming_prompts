//! Starting a preset's jobs on the monitor showing the launcher.

use super::display::{current_monitor, open_terminal, place_window};
use super::geometry::cascade;
use super::log;
use super::presets::Preset;
use super::script::{command_line, terminal_script, window_title};
use crate::trace;
use std::path::Path;

/// Open one terminal per job, then move them all into place.
///
/// Parameters: preset - jobs to start; evals - folder the jobs run in; dry - only
/// report what would open.
///
/// Returns: None, or an error when the desktop or a terminal is unavailable.
pub fn launch(preset: &Preset, evals: &Path, dry: bool) -> Result<(), String> {
    trace!("launch preset={} evals={} dry={dry}", preset.name, evals.display());
    let (monitor, (x, y)) = current_monitor()?;
    let (name, area) = (&monitor.name, monitor.area);
    log(&format!(
        "this window centre {x},{y} is on {name} {}x{} at {},{}",
        area.width, area.height, area.x, area.y
    ));
    let windows = cascade(area, preset.jobs.len());
    for (job, window) in preset.jobs.iter().zip(&windows) {
        let command = command_line(&job.args);
        log(&format!("job {}: {command} -> {},{} {}x{}", job.title, window.x, window.y, window.width, window.height));
        if !dry {
            let title = window_title(&job.title);
            open_terminal(&title, evals, &terminal_script(&title, &job.args), *window)?;
        }
    }
    if dry {
        log(&format!("dry run: {} job(s) not started", preset.jobs.len()));
    } else {
        for (job, window) in preset.jobs.iter().zip(&windows) {
            place_window(&window_title(&job.title), *window);
        }
        log(&format!("launched {} job(s) on {name}", preset.jobs.len()));
    }
    trace!("launch result=None");
    Ok(())
}
