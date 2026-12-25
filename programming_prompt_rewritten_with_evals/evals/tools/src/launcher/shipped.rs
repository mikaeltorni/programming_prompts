//! The presets kept in Git: every group of coding agents, positive and baseline.

use super::presets::{Job, Preset, RUN_SCRIPT};
use crate::trace;

/// Coding agents, in display order.
pub const HARNESSES: [&str; 3] = ["codex", "cc", "grok"];
/// Skills every shipped job checks.
const SKILLS: &str = "commenting,commits,debug,docs,logging,srp,testing,worktree";

/// Build one preset in which every agent codes and all of them judge.
///
/// Parameters: agents - coding agents; baseline - run without the skills.
///
/// Returns: the preset.
fn matrix(agents: &[&str], baseline: bool) -> Preset {
    trace!("matrix agents={agents:?} baseline={baseline}");
    let mode = if baseline { "baseline" } else { "positive" };
    let judges = agents.join(",");
    let jobs = agents.iter().map(|agent| {
        let mut args = vec![format!("./{RUN_SCRIPT}"), format!("harness={agent}"), format!("evalAgent={judges}")];
        args.extend(baseline.then(|| "--baseline".to_owned()));
        args.extend(["--skills", SKILLS, "-k", "5"].map(str::to_owned));
        Job { title: format!("{agent} x {judges}"), args }
    });
    let absent: Vec<&str> = HARNESSES.into_iter().filter(|agent| !agents.contains(agent)).collect();
    let (name, without) = if absent.is_empty() {
        ("all-harnesses-all-judges".to_owned(), String::new())
    } else {
        (agents.join("-"), format!("; no {}", absent.join(",")))
    };
    let result = Preset {
        name: format!("{mode}-{name}"),
        description: format!("{mode}; judges={judges} on each coding run{without}; k=5"),
        jobs: jobs.collect(),
    };
    trace!("matrix result={result:?}");
    result
}

/// Build every shipped preset: all agents, then pairs, then single agents.
///
/// Parameters: none.
///
/// Returns: the presets in menu order.
pub fn shipped_presets() -> Vec<Preset> {
    trace!("shipped_presets parameters=none");
    let [codex, cc, grok] = HARNESSES;
    let groups: [&[&str]; 7] = [&HARNESSES, &[codex, cc], &[codex, grok], &[cc, grok], &[codex], &[cc], &[grok]];
    let result: Vec<Preset> =
        groups.into_iter().flat_map(|agents| [false, true].map(|baseline| matrix(agents, baseline))).collect();
    trace!("shipped_presets count={}", result.len());
    result
}

#[cfg(test)]
mod tests {
    use super::shipped_presets;
    use crate::launcher::presets::{list, load};
    use std::path::Path;

    /// Check that the presets in Git are the generated ones.
    ///
    /// Parameters: none.
    ///
    /// Returns: None.
    #[test]
    fn presets_in_git_match_the_shipped_ones() {
        println!("parameters=none");
        let directory = Path::new(env!("CARGO_MANIFEST_DIR")).join("../presets");
        let shipped = shipped_presets();
        assert_eq!(shipped.len(), 14);
        for preset in &shipped {
            assert_eq!(&load(&directory.join(format!("{}.json", preset.name))).unwrap(), preset);
            assert_eq!(preset.name.starts_with("baseline"), preset.jobs[0].args.contains(&"--baseline".to_owned()));
        }
        assert!(list(&directory).len() >= shipped.len());
        println!("None");
    }
}
