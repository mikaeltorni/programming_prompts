//! Entry and exit diagnostics, printed to stderr when `EVAL_TOOLS_TRACE` is set.

/// Print one diagnostic line to stderr when tracing is on.
#[macro_export]
macro_rules! trace {
    ($($part:tt)*) => {
        if std::env::var_os("EVAL_TOOLS_TRACE").is_some() {
            eprintln!($($part)*);
        }
    };
}
