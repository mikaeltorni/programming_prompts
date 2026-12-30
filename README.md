# Programming Prompts — AI Coding-Agent Prompts

This repository is part of [Mt_stack](https://github.com/mikaeltorni/mt_stack), a collection of independent Linux setup projects.

[![Last commit](https://img.shields.io/github/last-commit/mikaeltorni/programming_prompts)](https://github.com/mikaeltorni/programming_prompts/commits/master)
[![Commit activity](https://img.shields.io/github/commit-activity/m/mikaeltorni/programming_prompts)](https://github.com/mikaeltorni/programming_prompts/graphs/commit-activity)
[![Issues](https://img.shields.io/github/issues/mikaeltorni/programming_prompts)](https://github.com/mikaeltorni/programming_prompts/issues)

Programming Prompts is a prompt library that provides reusable AI coding-agent prompts and engineering guidance for Codex and Claude Code users.

![Diagram showing Programming Prompts flowing into plugin prompts, direct skills, and dispatch skills for agents and installers](docs/content-flow.svg)

**Jump to:** [Quickstart](#quickstart) · [Requirements](#requirements) · [Install](#install-the-ai-coding-agent-skills) · [Usage](#use-the-prompts-with-codex-and-claude-code) · [Configuration](#configuration-and-environment-variables) · [Troubleshooting](#troubleshooting-and-faq)

## Quickstart

Clone the content source and read the testing skill:

```bash
git clone https://github.com/mikaeltorni/programming_prompts.git
cd programming_prompts
sed -n '1,120p' programming_prompt_rewritten_with_evals/prompts/programming-skills/testing/SKILL.md
```

For native Codex and Claude Code setup on Linux, see the
[Linux CLI installer's Programming Prompts guide](https://github.com/mikaeltorni/linux_codex_claude_code_setup/blob/master/README.md#installing-and-verifying-programming-prompts-components).
See the [skill catalog](programming_prompt_rewritten_with_evals/prompts/programming-skills/README.md)
for workflow, commit, and verification guidance.

## AI coding-agent prompt features

- **Programming policies**: plan work, test, debug, document, log and commit to one consistent standard.
- **[Cross-language ports](docs/skills.md#codebase-port)** batch the conversion, check compilation periodically and save tests and deployment for the end.
- **[Cheap-model delegation](docs/skills.md#cheap-model-delegation)** selects a low-effort worker for simple edits. The [orchestrator table](programming_prompt_rewritten_with_evals/prompts/programming-skills/workflow/SKILL.md#choose-a-model-before-spawning) covers five harnesses and includes examples for larger assignments.
- **Prompt engineering**: write short prompts and check them with a small evaluation.
- **Direct skills**: secure Python project setup, test-first refactoring, repository guidelines, and Ubuntu VM setup over SSH.
- **Plugins**: `commit-guidelines` for careful Git commits and `linux-desktop-configuration` for safe GNOME changes.
- **Dispatch skills**: audit GitHub discoverability, rank repositories for a portfolio, or clean up finished worktrees.
- **Benchmarks**: Harbor tasks that check whether an agent follows the prompts.

The [skill and plugin reference](docs/skills.md) describes each one.

## Requirements

- **To read or copy prompts:** any operating system. The prompts are Markdown and need no account.
- **To run the installer:** Bash, Git and Python 3. Developed and tested on Ubuntu 24.04.5 LTS (x86_64).
- **To use the skills:** a coding agent such as Codex or Claude Code, with its own account. Policies can also be assembled for Cline, Cursor, Grok and other agents.
- **To assemble global instructions:** Python 3.11 or newer.

## Repository dependencies

This repository has no runtime dependency on another repository. Repository ownership and routing are documented in [AGENTS.md](AGENTS.md).

## Install the AI coding-agent skills

From the cloned `programming_prompts` folder, open the component menu:

```bash
bash install.sh
```

To skip the menu, name the components you want:

```bash
bash install.sh --select codex_skills,claude_skills
```

`codex_skills` copies the direct skills to `~/.agents/skills/`, and `claude_skills` copies them to `~/.claude/skills/`. Each copy is named `mt-stack-*`, so your own skills are left alone. The installer works offline.

This installer does not add the plugins or the programming policies. The [Linux CLI setup](https://github.com/mikaeltorni/linux_codex_claude_code_setup) installs those. You can also find this project through the [mt_stack](https://github.com/mikaeltorni/mt_stack) hub.

### Check, update or uninstall

| Task | Command |
| --- | --- |
| Show what is installed | `bash install.sh --detect` |
| Update the skills | `git pull`, then `bash install.sh --reconfigure codex_skills,claude_skills` |
| Uninstall a component | `bash install.sh --uninstall claude_skills` |
| See every option | `bash install.sh --help` |

Uninstalling clears the component's install record but leaves the skill files in place. To remove them, delete the `mt-stack-*` folders yourself.

## Use the prompts with Codex and Claude Code

- **Use a skill:** start a new agent session and ask for it by name, such as "use the refactoring skill on this module".
- **Use one policy without installing:** copy its `SKILL.md` from the [programming skill catalog](programming_prompt_rewritten_with_evals/prompts/programming-skills/README.md) into your agent's instructions.
- **Combine policies into one file:** list the available names, then write the ones you want:

  ```bash
  python3 scripts/global_instructions.py --list
  python3 scripts/global_instructions.py --skills v2:testing,v2:commits --output my-instructions.md
  ```

- **Audit a repository:** follow a prompt from the [dispatch skills](dispatch-skills/README.md).
- **Run benchmarks:** read [benchmarks and evaluation](docs/evaluation.md) first. Runs use your model quota.

Choosing `--runtime` instead of `--output` updates that agent's own global file. It replaces only the blocks this tool owns and keeps your other text. See [global instruction assembly](docs/configuration.md#global-instruction-assembly).

## Configuration and environment variables

You do not need to set anything to read the prompts or install the skills. These variables affect where `scripts/global_instructions.py` reads and writes:

| Variable | Default | What it does |
| --- | --- | --- |
| `PP_DIR` | this checkout, else `~/projects/programming_prompts` | Folder that prompts are read from |
| `CODEX_HOME` | `~/.codex` | Codex configuration folder |
| `CLAUDE_CONFIG_DIR` | `~/.claude` | Claude Code configuration folder |
| `GROK_HOME` | `~/.grok` | Grok configuration folder |

Benchmark and Agent Command Center variables are in the [configuration reference](docs/configuration.md).

## Troubleshooting and FAQ

### Where should I start with Programming Prompts?

Start with the [programming skill catalog](programming_prompt_rewritten_with_evals/prompts/programming-skills/README.md)
and select the capabilities your task needs. Use `workflow` for explicit
coordination and `testing` for verification. The [workflow plan](docs/skills.md#workflow) records each agent’s model and effort and pairs each feature
with its tests and documentation before the commit. Browse the [plugin directories](plugins/)
for packaged Codex and Claude Code integrations.

### Is this repository a plugin marketplace?

No. It is the content source for plugins and skills. Marketplace generation and
installation are owned by the external installer workflow, so no marketplace
catalog is committed here.

### Which prompt is used for GitHub SEO audits?

Use the [github-seo dispatch skill](dispatch-skills/github-seo/SKILL.md). It
audits a repository, records a scorecard, and loops over verified gaps.

### Which prompt ranks a folder of repos for a GitHub resume portfolio?

Use the [github-portfolio-scan dispatch skill](dispatch-skills/github-portfolio-scan/SKILL.md).
Point it at any directory of git checkouts. It inventories live originals,
scores release-readiness, and reports positives and flaws without editing those
trees. Run `github-seo` only after you pick a repository to make public.

### How do I validate a plugin?

Run `claude plugin validate --strict plugins/<name>` from a checkout with the
Claude Code CLI installed. The two plugin directories each contain their own
Codex and Claude manifests.

### Why does the sibling installer own plugin installation?

Plugin marketplace registration and per-skill defaults are generated by the
sibling installer's committed `default.json`. This repository still ships a
standalone `install.sh` whose `codex_skills` / `claude_skills` components copy
the direct skills into `~/.agents/skills/mt-stack-*` and
`~/.claude/skills/mt-stack-*`; plugin directories remain independently
inspectable and installable from their own directory by compatible CLIs.

## More documentation

- [Skill and plugin reference](docs/skills.md)
- [Configuration reference](docs/configuration.md)
- [Benchmarks and evaluation](docs/evaluation.md)
- [Evaluation history](docs/evaluation-history.md)
- [Development guide](docs/development.md)

## Related projects

- [MT Stack](https://github.com/mikaeltorni/mt_stack): the wider set of Linux tools for coding agents.
- [Linux CLI setup](https://github.com/mikaeltorni/linux_codex_claude_code_setup): installs coding agents, plugins and policies.
- [Prompt Engineering for Software Development](https://github.com/mikaeltorni/prompt_engineering_for_software_development): related research.
- [Prompt Challenge Generator](https://github.com/mikaeltorni/prompt_challenge_generator): creates prompt challenges.
- [Coding Tools](https://github.com/mikaeltorni/coding_tools): local commit message suggestions from Git diffs.

## Contributing

Keep each skill self-contained, preserve the plugin/direct-skill ownership
rules in [AGENTS.md](AGENTS.md), and run `python3 -m pytest tests -v` before
opening a pull request. Changes to prompt-only content should include a clear
description of the behavior or policy they improve.

## License

This project is licensed under the [MIT License](LICENSE.md).

## Disclaimer

This software is provided under the MIT License on an **“as is”** basis, without warranties of any kind. To the maximum extent permitted by applicable law, the authors and copyright holders shall not be liable for any claims, damages, losses, or other liability arising from the use of this software.

You are solely responsible for determining whether this software is suitable, safe, lawful, and appropriate for your intended use. Unless explicitly stated otherwise, this project is general-purpose software and is not designed, tested, certified, or approved for safety-critical, medical, automotive, aviation, industrial-control, life-support, cybersecurity-critical, financial-critical, or other high-risk use cases.

The authors and copyright holders make no guarantees regarding security, reliability, availability, correctness, compliance, non-infringement, or fitness for any particular purpose.

This notice is intended to clarify the nature of the project and does not impose additional restrictions beyond the MIT License.
