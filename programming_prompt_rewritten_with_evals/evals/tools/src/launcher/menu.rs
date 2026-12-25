//! The interactive menu and the plain preset list.

use super::display::current_monitor;
use super::launch::launch;
use super::presets::{Preset, describe, jobs_from_lines, list, load, save, slugify, stem};
use crate::trace;
use std::io::{self, BufRead, Write};
use std::path::Path;

/// Print the numbered presets.
///
/// Parameters: directory - presets folder; empty - line to print without presets.
///
/// Returns: None.
pub fn print_presets(directory: &Path, empty: &str) {
    trace!("print_presets directory={}", directory.display());
    let files = list(directory);
    if files.is_empty() {
        println!("{empty}");
    }
    for (path, index) in files.iter().zip(1..) {
        match load(path) {
            Ok(preset) => println!("  {index}) {}  {}", preset.name, describe(&preset)),
            Err(error) => println!("  {index}) {}  (invalid: {error})", stem(path)),
        }
    }
    trace!("print_presets result=None");
}

/// Ask for one line.
///
/// Parameters: input - where answers come from; question - prompt.
///
/// Returns: the answer without its line end, or an error when input has ended.
fn ask(input: &mut impl BufRead, question: &str) -> Result<String, String> {
    trace!("ask question={question}");
    print!("{question}");
    io::stdout().flush().map_err(|error| error.to_string())?;
    let mut answer = String::new();
    if input.read_line(&mut answer).map_err(|error| error.to_string())? == 0 {
        return Err("stdin closed".to_owned());
    }
    let result = answer.trim_end_matches(['\n', '\r']).to_owned();
    trace!("ask result={result}");
    Ok(result)
}

/// Save a preset from pasted commands.
///
/// Parameters: input - where answers come from; directory - presets folder.
///
/// Returns: None, or an error when input has ended.
fn save_pasted(input: &mut impl BufRead, directory: &Path) -> Result<(), String> {
    trace!("save_pasted directory={}", directory.display());
    let name = slugify(&ask(input, "Preset name: ")?);
    let description = ask(input, "Description (one line): ")?.trim().to_owned();
    println!("Paste ./run_benchmark.sh commands, one per line. Empty line ends.");
    let mut lines = Vec::new();
    loop {
        let line = ask(input, "")?;
        if line.trim().is_empty() {
            break;
        }
        lines.push(line);
    }
    let saved = jobs_from_lines(&lines).and_then(|jobs| {
        let preset = Preset { name, description, jobs };
        Ok((save(&preset, directory)?, preset.jobs.len()))
    });
    match saved {
        Ok((path, count)) => {
            println!("Saved {} ({count} jobs). Commit it if you want it in git.", path.display());
        }
        Err(error) => eprintln!("{error}"),
    }
    trace!("save_pasted result=None");
    Ok(())
}

/// Start the preset with a typed number.
///
/// Parameters: choice - typed text; evals - evals folder; directory - presets folder.
///
/// Returns: None, or what is wrong with the choice or the desktop.
fn start_choice(choice: &str, evals: &Path, directory: &Path) -> Result<(), String> {
    trace!("start_choice choice={choice} directory={}", directory.display());
    if choice.is_empty() || !choice.bytes().all(|digit| digit.is_ascii_digit()) {
        return Err("Unknown choice.".to_owned());
    }
    let index = choice.parse::<usize>().ok().and_then(|number| number.checked_sub(1));
    let files = list(directory);
    let path = index.and_then(|index| files.get(index)).ok_or("No preset with that number.")?;
    launch(&load(path)?, evals, false)?;
    trace!("start_choice result=None");
    Ok(())
}

/// Show the menu until the user quits.
///
/// Parameters: input - where answers come from; evals - evals folder; directory -
/// presets folder.
///
/// Returns: None after quitting, or an error when input has ended.
pub fn run(input: &mut impl BufRead, evals: &Path, directory: &Path) -> Result<(), String> {
    trace!("menu::run evals={} directory={}", evals.display(), directory.display());
    loop {
        let here = match current_monitor() {
            Ok((monitor, _)) => {
                let area = monitor.area;
                format!("{} {}x{} at {},{}", monitor.name, area.width, area.height, area.x, area.y)
            }
            Err(error) => format!("(cannot read display: {error})"),
        };
        println!("\nHarbor benchmark launcher\nThis terminal's monitor: {here}");
        println!("Presets in {}:", directory.display());
        print_presets(directory, "  (none yet — press s to save one)");
        println!("  s) save new preset from pasted commands\n  q) quit");
        match ask(input, "Number or letter: ")?.trim().to_lowercase().as_str() {
            "q" | "quit" => break,
            "s" | "save" => save_pasted(input, directory)?,
            choice => {
                if let Err(error) = start_choice(choice, evals, directory) {
                    eprintln!("{error}");
                }
            }
        }
    }
    trace!("menu::run result=None");
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::{load, run, save_pasted, start_choice};

    /// Check saving pasted commands and stopping on ended input.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn pasted_presets_are_saved() {
        println!("parameters=none");
        let folder = tempfile::tempdir().unwrap();
        let answers = "My Set\n two jobs \n./run_benchmark.sh harness=cc\n./run_benchmark.sh harness=cc\n\n";
        save_pasted(&mut answers.as_bytes(), folder.path()).unwrap();
        let preset = load(&folder.path().join("my-set.json")).unwrap();
        assert_eq!((preset.description.as_str(), preset.jobs[1].title.as_str()), ("two jobs", "cc x inherit 2"));
        save_pasted(&mut "bad\n\necho hi\n\n".as_bytes(), folder.path()).unwrap();
        assert!(!folder.path().join("bad.json").exists());
        assert_eq!(save_pasted(&mut "name\n".as_bytes(), folder.path()).unwrap_err(), "stdin closed");
        println!("None");
    }

    /// Check rejected choices and quitting.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn menu_rejects_unknown_choices() {
        println!("parameters=none");
        let folder = tempfile::tempdir().unwrap();
        for (choice, expected) in
            [("x", "Unknown choice."), ("", "Unknown choice."), ("0", "No preset with that number."), ("1", "No preset with that number.")]
        {
            assert_eq!(start_choice(choice, folder.path(), folder.path()).unwrap_err(), expected);
        }
        run(&mut "x\n1\n Q \n".as_bytes(), folder.path(), folder.path()).unwrap();
        assert_eq!(run(&mut "".as_bytes(), folder.path(), folder.path()).unwrap_err(), "stdin closed");
        println!("None");
    }
}
