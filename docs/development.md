# Development Guide

Back to the [Programming Prompts README](../README.md).

## Repository Structure

```text
programming_prompts/
├── AGENTS.md                               # Rule: no marketplace files in this repo
├── plugins/                                # One directory per plugin; each has
│   │                                       #   .codex-plugin/ + .claude-plugin/ manifests
│   │                                       #   and exactly one skills/<name>/SKILL.md
│   ├── commit-guidelines/                  # Cautious Git commit workflow
│   ├── linux-desktop-configuration/        # Console-only desktop deployment + sudo-free installers
├── skills/                                 # Direct skills, not plugins
│   ├── workflow/                            # Explicit-only programming orchestrator
│   ├── docs/                                # Post-code project documentation
│   ├── init-project/                       # Secure init with UV + supply-chain protection
│   ├── refactoring/                        # Test-driven refactoring workflow
│   ├── setup-repository-guidelines/        # On-request setup-family routing & install policy
│   └── ssh-vm/                             # SSH deployment and testing on a VM
├── dispatch-skills/                        # Menu-selectable task skills: repo in, score out
│   ├── github-seo/                        # GitHub discoverability audit, scored 0–100, looped
│   ├── github-portfolio-scan/             # Directory-wide resume/portfolio release-readiness audit
│   └── worktree-cleanup/                  # Finished-worktree reclaim, scored, never stored
├── tests/                                  # pytest policy tests for the plugin prompts
├── .log/                                  # Runtime logs (gitignored)
├── LICENSE.md                             # MIT License
└── README.md                              # This file
```

## Helper scripts

- `scripts/global_instructions.py` — assembles per-runtime global instruction
  files. `--runtime` accepts `claude`/`cc`/`cca`, `codex`/`ca`,
  `qwen`/`qa`, `openrouter`/`oa`, `nvidia`/`na`, `opencode`/`oca`,
  `grok`/`ga`, `cline`/`cla`, `cursor`/`cu`; destination files are
  `CLAUDE.md` (Claude), `AGENTS.md` (Codex homes, Grok, opencode, qwen/oa/na),
  `~/Documents/Cline/Rules/global-instructions.md` (Cline), and
  `~/.cursor/rules/agent-command-center-guidelines.mdc` (Cursor). Other flags:
  `--list`, `--skills v2:…,…`, `--source-root`, `--output`, `--config-home`,
  `--bundle-dir`. Env: `PP_DIR` (source root), `CODEX_HOME`,
  `CLAUDE_CONFIG_DIR`, `GROK_HOME` (native instance homes).
- `scripts/check_workflow_plan_structure.py` — validates an ACC workflow plan
  file's Tasks/Microsteps table structure.
- `scripts/install_native_skills.py` — the standalone installer's skill-copy
  engine behind `codex_skills` / `claude_skills`.

## Testing

Run the test suite with pytest:

```bash
python3 -m pytest tests -v
```

Each plugin is standalone-installable and can be validated directly:

```bash
claude plugin validate --strict plugins/<name>
codex plugin list
claude plugin list --json
```

## Installation ownership

Plugin and marketplace installation belongs to the sibling installer
repository (`linux_codex_claude_code_setup`): its committed `default.json`
maps each prompt to either a plugin or a direct skill and controls default
selection, and it generates the marketplace catalogs (see `AGENTS.md`).
This repository does ship a standalone `install.sh` (see
[Standalone skill installation](../README.md#install-the-ai-coding-agent-skills)) that copies
the direct skills into the current user's agent homes; it contains no
installer libraries or marketplace catalogs. Each `plugins/<name>` directory
stays standalone-installable via its own Codex and Claude manifests plus its
single skill. Top-level `skills/<name>` directories are installed directly as
skills and do not appear in plugin marketplaces.

## Contributing

Keep each skill self-contained, preserve the plugin/direct-skill ownership
rules in [AGENTS.md](../AGENTS.md), and run `python3 -m pytest tests -v` before
opening a pull request. Changes to prompt-only content should include a clear
description of the behavior or policy they improve.
