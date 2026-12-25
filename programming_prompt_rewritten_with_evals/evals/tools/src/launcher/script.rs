//! Window titles and the shell script each terminal runs.

use crate::trace;

/// Name a job's window so that `xdotool` can find it.
///
/// Parameters: job - job title.
///
/// Returns: the window title.
pub fn window_title(job: &str) -> String {
    trace!("window_title job={job}");
    let result = format!("harbor-eval: {job}");
    trace!("window_title result={result}");
    result
}

/// Quote one word for a shell.
///
/// Parameters: word - text.
///
/// Returns: the word, in single quotes when it needs them.
fn quote(word: &str) -> String {
    trace!("quote word={word}");
    let plain = |letter: char| letter.is_ascii_alphanumeric() || "@%+=:,./-_".contains(letter);
    let result = if !word.is_empty() && word.chars().all(plain) {
        word.to_owned()
    } else {
        format!("'{}'", word.replace('\'', r#"'"'"'"#))
    };
    trace!("quote result={result}");
    result
}

/// Quote a command for a shell.
///
/// Parameters: arguments - command and its arguments.
///
/// Returns: the command line.
pub fn command_line(arguments: &[String]) -> String {
    trace!("command_line arguments={arguments:?}");
    let result = arguments.iter().map(|word| quote(word)).collect::<Vec<_>>().join(" ");
    trace!("command_line result={result}");
    result
}

/// Build the script that runs a job, then leaves a shell with the job in its history.
///
/// Parameters: title - window title; arguments - job command.
///
/// Returns: the Bash script.
pub fn terminal_script(title: &str, arguments: &[String]) -> String {
    trace!("terminal_script title={title} arguments={arguments:?}");
    let command = command_line(arguments);
    let title = quote(title);
    let recalled = quote(&command);
    let result = [
        &format!(r"printf '\033]0;%s\007' {title}"),
        &format!("echo {title}"),
        "echo",
        "hist=$(mktemp --tmpdir harbor-eval-hist.XXXXXX)",
        "rc=$(mktemp --tmpdir harbor-eval-rc.XXXXXX)",
        &format!(r#"printf '%s\n' {recalled} > "$hist""#),
        r#"printf 'export HISTFILE=%s\nexport HISTSIZE=1000\nexport HISTFILESIZE=1000\n' "$hist" > "$rc""#,
        r#"echo '[[ -f ~/.bashrc ]] && . ~/.bashrc' >> "$rc""#,
        &command,
        "status=$?",
        "echo",
        "echo exit=$status",
        r#"exec bash --rcfile "$rc" -i"#,
    ]
    .join("; ");
    trace!("terminal_script result={result}");
    result
}

#[cfg(test)]
mod tests {
    use super::command_line;

    /// Check that only words needing quotes get them.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn commands_are_quoted() {
        println!("parameters=none");
        let words = ["./run.sh", "a=b,c", "", "two words", "it's", "$HOME"].map(str::to_owned);
        assert_eq!(command_line(&words), r#"./run.sh a=b,c '' 'two words' 'it'"'"'s' '$HOME'"#);
        println!("None");
    }
}
