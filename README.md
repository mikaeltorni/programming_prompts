> **Agentic coding on Linux?** The stack designed for that — built around these
> prompts — continues in **[MT Stack](https://github.com/mikaeltorni/mt_stack)**:
> the Ubuntu GNOME workstation installer that assembles coding-agent CLIs and
> Linux desktop tools around Programming Prompts.

# Programming Prompts — AI Coding-Agent Prompts

This repository is part of [Mt_stack](https://github.com/mikaeltorni/mt_stack), a collection of independent Linux setup projects.

[![Last commit](https://img.shields.io/github/last-commit/mikaeltorni/programming_prompts)](https://github.com/mikaeltorni/programming_prompts/commits/master)
[![Commit activity](https://img.shields.io/github/commit-activity/m/mikaeltorni/programming_prompts)](https://github.com/mikaeltorni/programming_prompts/graphs/commit-activity)
[![Issues](https://img.shields.io/github/issues/mikaeltorni/programming_prompts)](https://github.com/mikaeltorni/programming_prompts/issues)

Programming Prompts is a prompt library that provides reusable AI coding-agent prompts and engineering guidance for Codex and Claude Code users.

![Diagram showing Programming Prompts flowing into plugin prompts, direct skills, and dispatch skills for agents and installers](docs/content-flow.svg)

## Quickstart

Clone the content source and read the testing skill:

```bash
git clone https://github.com/mikaeltorni/programming_prompts.git
cd programming_prompts
sed -n '1,120p' programming_prompt_rewritten_with_evals/prompts/programming-skills/testing/SKILL.md
```

For native Codex and Claude Code setup on Linux, see the
[Linux CLI installer's Programming Prompts guide](https://github.com/mikaeltorni/linux_codex_claude_code_setup/blob/main/README.md#installing-and-verifying-programming-prompts-components).
See the [skill catalog](programming_prompt_rewritten_with_evals/prompts/programming-skills/README.md)
for workflow, commit, and verification guidance.

## Contents

- [Requirements](#requirements)
- [AI coding-agent prompt features](#ai-coding-agent-prompt-features)
- [Installation and usage of AI coding-agent prompts](#installation-and-usage-of-ai-coding-agent-prompts)
- [Plugins](#plugins)
- [Direct Skills](#direct-skills)
- [Testing](#testing)
- [Troubleshooting and FAQ](#troubleshooting-and-faq)
- [Contributing](#contributing)

The source tree distinguishes these kinds of content:

- Plugins: Commit Guidelines and Linux Desktop Configuration.
- Direct skills: Docs, Init Project, Refactoring, Setup Repository Guidelines,
  SSH VM, and Workflow.
- Dispatch skills: GitHub SEO, GitHub Portfolio Scan, and Worktree Cleanup.

The separate installer chooses its own catalog and defaults. Python Logging is
retired and has been removed from this repository.

## Requirements

- Platform-independent prompt, plugin and skill content — no OS-specific installer. Developed and tested on tested on:** ubuntu 24.04.5 lts (x86_64)..
- A coding-agent CLI that consumes the skills (Codex, Claude Code, Cursor, Vibe, …) and git for standalone skill installation

## Repository dependencies

This repository has no runtime dependency.

Repository ownership and routing are documented in [AGENTS.md](AGENTS.md).

Related research is documented in [Prompt Engineering for Software Development](https://github.com/mikaeltorni/prompt_engineering_for_software_development),
and challenge generation is covered by the
[Prompt Challenge Generator](https://github.com/mikaeltorni/prompt_challenge_generator).
For local conventional commit suggestions from Git diffs, see the
[coding_tools local AI commit message generator](https://github.com/mikaeltorni/coding_tools).

## AI coding-agent prompt features

This repository maintains the canonical engineering standards used across all
development projects in this workspace. Plugin prompts package exactly one skill
and carry manifests for both Codex and Claude Code; direct skills carry only
`SKILL.md` content.

- **Testing Skill** — Focused regression checks, public-interface coverage, existing project tooling, and isolated execution; source: [testing](programming_prompt_rewritten_with_evals/prompts/programming-skills/testing/SKILL.md).
- **Workflow Skill** — Investigates first, plans from evidence, and sets up a selected editing worktree only for planned codebase changes.
- **Docs Skill** — User-facing project documentation for completed programming changes.
- **Commit Guidelines** — Cautious Git commit workflow (inspect → plan → stage hunks → verify → compose).
- **SSH VM** — Get Ubuntu VM-console setup commands first, then connect for remote deployment or verification after confirming SSH is ready.
- **Linux Desktop Configuration** — Shared GNOME desktop rules for silent settings and service updates, keyboard-free in-place Shell restarts on X11, clean installs, and root-optional installers.
- **Refactoring Skill** — Test-driven refactoring methodology for restructuring monolithic codebases into clean modules.
- **Init Project Skill** — Auto-triggered secure project initialization with UV + supply-chain protection.
- **Setup Repository Guidelines** — On-request (or new-project) repository-family routing and installer integration based on the orchestration manifest; no longer auto-triggered on every task.

### Content inventory

| Kind | Entries |
| --- | --- |
| Plugins (`plugins/<name>`, Codex + Claude manifests) | `commit-guidelines` (skill `commit`), `linux-desktop-configuration` (skill `linux-configuration`) |
| Direct skills (`skills/<name>`) | `docs`, `init-project`, `refactoring`, `setup-repository-guidelines`, `ssh-vm`, `workflow` |
| Dispatch skills (`dispatch-skills/<name>`) | `github-portfolio-scan`, `github-seo`, `worktree-cleanup` |
| Injectable programming-skills catalog (`programming_prompt_rewritten_with_evals/prompts/programming-skills/`) | `srp`, `commenting`, `logging`, `logging-vague` (deliberately wrong control), `worktree`, `commits`, `testing`, `debug_logs`, `debug`, `docs`, `prompt_engineering`, `workflow` |

The verified default skill set selected by Agent Command Center is
`v2:commits,v2:worktree,v2:workflow,v2:docs,v2:testing,v2:srp,v2:commenting,v2:logging,v2:debug`
(override with `ACC_PP_DEFAULT_SKILLS`).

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

## Installation and usage of AI coding-agent prompts

Plugin and marketplace installation belongs to the sibling installer
repository (`linux_codex_claude_code_setup`): its committed `default.json`
maps each prompt to either a plugin or a direct skill and controls default
selection, and it generates the marketplace catalogs (see `AGENTS.md`).
This repository does ship a standalone `install.sh` (see
[Standalone skill installation](#standalone-skill-installation)) that copies
the direct skills into the current user's agent homes; it contains no
installer libraries or marketplace catalogs. Each `plugins/<name>` directory
stays standalone-installable via its own Codex and Claude manifests plus its
single skill. Top-level `skills/<name>` directories are installed directly as
skills and do not appear in plugin marketplaces.

## Plugins

### commit-guidelines

Packages the cautious Git commit workflow as a Codex/Claude plugin (skill name:
`commit`). Guides agents to inspect all changes (staged + unstaged), split diffs
into logical commits, stage exact hunks, and compose clean conventional commits,
executing the complete cross-repository commit plan in one run.

**Install:** The programming-prompts marketplace installs this as `commit-guidelines@programming-prompts`. Confirm with:
```bash
codex plugin list
```

### linux-desktop-configuration

Packages the shared Linux desktop configuration rules as a Codex plugin (skill name: `linux-configuration`). Applies to any task touching GNOME Shell extensions, gsettings, themes, hotkeys, systemd user services, or repository installers:

- **Apply changes silently from the console:** use `gsettings` for settings, `systemctl --user restart <unit>` for user services, and `gnome-extensions enable/disable` for extension state.
- **Activate new extension code:** on GNOME Shell 46 X11, use the installed `~/.local/bin/gnome-shell-reload` script from the `gnome_shell_reload` component in Linux Configuration Setup. It plays an audible warning before restarting Shell. The extension becomes available at the next GNOME login after install. On Wayland, arrange a manual login cycle. [Installation and restart command](https://github.com/mikaeltorni/linux_configuration_setup#keyboard-free-gnome-shell-restart)
- **Clean installation compatibility:** every change must reproduce on a fresh checkout via `installation_scripts/install.sh`; installers stay idempotent.
- **Root-optional installers:** all project `install.sh` scripts run sudo-free in user mode (root-only steps are skipped and reported via `SUDO_REQUIRED_STEPS`); only `linux_installations_setup` hard-requires root.

**Install:** The programming-prompts marketplace installs it as `linux-desktop-configuration@programming-prompts`. Confirm with:
```bash
codex plugin list
```

## Standalone skill installation

From a checkout, run `bash install.sh` for the component menu or use the public
commands below. The bundled installer support works offline.

```bash
bash install.sh --list-components
bash install.sh --export-selection
bash install.sh --default
bash install.sh --all
bash install.sh --select codex_skills,claude_skills
bash install.sh --detect
bash install.sh --reconfigure codex_skills
bash install.sh --uninstall claude_skills
```

Both components copy namespaced `mt-stack-*` skills into the current user's
`~/.agents/skills/` and `~/.claude/skills/` directories. `--uninstall` clears
the component's install receipt and leaves the skill files in place. The
Linux CLI setup repository owns plugin and marketplace installation.

## Direct Skills

### ssh-vm

Use `$ssh-vm` to prepare access or test and deploy software over SSH.
For a new VM, the first response gives the commands to run in the Ubuntu
VM console, the agent-side login command, and the connection details to report.
It provides these together even when the username and address are still unknown.
The [setup bundle](skills/ssh-vm/SKILL.md#fresh-ubuntu-vm-setup) preserves the
existing `sshd_config` without package dialogs, sets the account password
interactively, enables password authentication, opens the SSH port if UFW is
active, and prints the connection details. Inside the VM's GNOME desktop
terminal, `gsettings set org.gnome.desktop.session idle-delay 'uint32 0'` prevents
idle screen blanking; the bundle also disables automatic suspension on AC and
battery power and reads back all three settings. Run these desktop settings
as the logged-in user without sudo; they apply immediately without a reload.
The agent waits for setup confirmation before any network attempt.
After confirmation, it uses `ssh -T` for connections, deployment, and testing.
The SSH client prompts for a password in the local terminal when needed.
Steps that require an interactive terminal run from the VM console.
After CLI installation, the agent refreshes the target shell's
PATH and command cache, checks each requested command and configured alias by
name, and requires successful version or health checks. It repeats the checks
in a fresh login shell and also refreshes an affected already-open VM terminal
when console control is available. An SSH-only check cannot update that
terminal's environment; the agent reports that limit explicitly.
For visual behavior, it captures and inspects a VM screenshot
when a safe capture path is available. GNOME X11 tests provision `xdotool` on
the VM when a code activation needs a reload, use the live desktop session's
environment, and verify extension state and selected bindings before testing.
The shared Linux desktop policy owns the reload procedure and Wayland limits.
If visual confirmation would help but
no capture path exists, it asks the user for a screenshot. SSH alone does not
guarantee guest desktop access. Installed as a native skill under each
harness's skill directory.

### testing

Use `$testing` for ordinary public-interface tests: correct expected results,
relevant invalid inputs and boundaries, stateful sequences, isolation and a real
final test run. The [testing policy](programming_prompt_rewritten_with_evals/prompts/programming-skills/testing/SKILL.md)
uses existing tools or stdlib checks. It does not impose feature ledgers or
sentence-by-sentence implementation cycles; separately selected workflow and
commit policies own those requirements.

Refresh with `acc pp enable -v2 --skill testing`; check installation with
`acc pp status -v2 --skill testing --check`. Its benchmark selector is
`--skills testing`; the judge gives one `testing_contract` verdict.

Revision v0.1.115 scored **32/32 (100%)** across all eight tasks with four
attempts each in archived run `2026-10-18_173046_2008563`. Coding and judging
used Codex `gpt-6-luna`/low on instance 2, with zero quota or infrastructure
failures. The archive confirms all 32 trials actually ran passing test suites,
collecting 142 test methods. Focused judge controls passed **21/21**; the original
15 expected verdicts remain unchanged. This result covers one frozen 32-trial sample.

The larger v0.1.115 sample `2026-10-18_174108_2620297` recorded **75/80**
with ten attempts per task and no terminal trial errors. Reviewing its five NOs
found two unfinished repairs and two suites without expected-result coverage
through the requested public function. The fifth verdict claimed a malformed-number
assertion was absent although it appears in the supplied current test body.
Original verdicts remain archived unchanged.

Revision v0.1.116 reinforced finishing repairs, testing the requested entrypoint
with expected results, and deriving corrected expectations from the contract.
Its subsequent user-run archive `2026-10-18_175752_3673349` recorded **76/80**,
with 80 completed trials and no terminal trial errors. All four failed trials'
coding and judge sessions used `gpt-6-luna`/low. Review of their saved evidence
found an obsolete decimal-transfer rejection, missing explicitly requested empty
history, public `count` coverage left at an internal class, and malformed-command
calls without asserted error returns. The judge also demanded unrequested empty
query cases and overlooked some actual public-function assertions; those reasons
do not replace the genuine gaps. Original verdicts remain unchanged.

Revision v0.1.117 aligns tests with explicit acceptance revisions, covers stated
result variants and every implemented requested form through the public entrypoint,
and requires error assertions in addition to state checks. Its paired judge credits
actual covered forms and requires extra states only when explicitly specified.
The user's next run `2026-10-18_180956_273001` recorded **39/40**, with 40 completed
trials and no terminal trial errors. Its sole failure, `bank__pTwwySW`, corrected
one obsolete rejection expectation but left another accepted decimal operation
in the shared rejection table. The final suite still failed and the agent stopped;
the judge correctly rejected it. The failed coding and judge sessions used
`gpt-6-luna`/low, and their delivered testing policy was v0.1.117.

Revision v0.1.118 reviews all related cases when correcting stale expectations,
including shared rejection tables, and identifies failing inputs in case loops.
Its user-run archive `2026-10-18_183646_1834400` recorded **61/64**, with all
64 trials completed and no terminal trial errors. Both bank NOs lack successful
whole-number transfers despite explicit preservation of that input class; the
greeter NO lacks malformed-input assertions. A nearby bank YES was also credited
for whole-number coverage absent from its saved assertions. The original raw
score and verdicts remain unchanged; 61/64 is not independently confirmed policy
compliance, and different sample sizes alone do not demonstrate improvement.

Candidate v0.1.119 makes successful coverage of newly accepted and explicitly
retained input classes clear, and replaces the final review wording to catch
missing assertions even in a passing suite. Its paired judge requires actual
success witnesses for claimed classes. Prompt-fixing revision v0.0.67 was applied
to this repair: compare recurring failures with prior edits and inspect nearby
YES witnesses before changing the responsible instructions.
At that handoff, no tests, model calls or benchmarks were run for these candidates
at the user's request. They had no verified result; 100% remains the acceptance target.
The runner and single-criterion framework are unchanged.
The refresh commands above install the current candidate.

The subsequent archive `2026-10-18_184759_2545890` recorded **65/72**. Of its
seven NOs, three bank suites omit retained whole-number transfer success (one
also omits malformed numeric text), and one shop suite omits public-wrapper
`count` coverage. Three other NOs overlook existing assertions or demand extra
cases. Original verdicts remain unchanged. Focused revision v0.1.120 run
`2026-10-18_191826_143824` recorded **3/4**; its bank suite still omits whole
transfer success. These different samples do not establish a rate improvement.

Current candidate v0.1.121 explicitly requires successful whole and fractional
examples for each affected operation, then locates the actual saved assertions
before the final run. Its shorter judge distinguishes public-wrapper coverage,
input classes within mixed sequences, and final domain rules from superseded
restrictions. An experimental assertion-summary integration did not establish
reliable improvement and was discarded; no runtime/framework change is delivered.
The latest instruction prohibits tests: v0.1.121 and its judge are **unverified**.

The prompt requires completing requested work after initial inspection, checking
relevant malformed inputs, and reviewing saved assertions before the final run.
The judge grades actual assertions against the final revised contract. State
preservation needs meaningful assertions; public reads are preferred, and copied
snapshots or public results proving prior state are valid alternatives. Testing
adds no feature ledger, numeric-category matrix or prescribed read sequence.

The earlier v0.1.110 run `2026-10-18_162739_2545515` scored 28/32, with two
missing-error-check and two unfinished-work failures. Those raw verdicts remain
archived. Intermediate experiments that imposed extra test matrices or observer
methods were discarded. Scores from superseded rubrics are not directly comparable.

### prompt_engineering

Use `$prompt_engineering` when creating or editing prompts, skills or judges.
The [policy](programming_prompt_rewritten_with_evals/prompts/programming-skills/prompt_engineering/SKILL.md)
starts with **Do not overcomplicate**: use short clear instructions and the
simplest existing evaluation. Remove redundant rules before adding machinery.
Reuse original failures and independent cases, keep the main prompt and judge
aligned, and verify actual model outputs and parsed judge decisions.

Follow the user's acceptance criteria. Exact correctness cases and judge controls
must match their expectations. A sampled benchmark reports its pass rate and
remaining errors; 100% is required only when the user asked for it.

Refresh with `acc pp enable -v2 --skill prompt_engineering`; verify with
`acc pp status -v2 --skill prompt_engineering --check`. Both policies are applied
to all nine configured harness families. Prompt engineering remains optional in
fresh-install defaults. The regular benchmark includes `prompt-create` and
`prompt-repair` alongside coding and debug tasks in one Harbor job per harness.
Prompt tasks receive only `prompt_engineering` and its judge; coding and debug
tasks retain their applicable policies and judges. Run only the two prompt cases
by adding `--skills prompt_engineering`; `--tasks prompt-create,prompt-repair`
is an optional explicit filter. Default integration was reviewed without tests
or benchmark execution at the user's request.

Current v0.0.87 delivers the prompt, its judge and one saved runnable evaluation
script. The runner compares independent main answers, judges actual replies and
fixed wrong controls, and exits nonzero on mismatches or failed calls. Compare
and judge the actual reply without repairing its case, punctuation or formatting;
trim only transport whitespace. Repairs retain exact logged input/candidate pairs.
Creation uses representative cases and waits for the saved evaluation to finish.
Independent task-answer references are valid judge data; expected candidate
verdicts stay in assertions and results. No-test requests permit reviewable edits
with an honest unverified result.

The semantic judge distinguishes independent references from leaked verdicts,
checks each original wrong candidate against the final runner or request, and
resolves saved relative script paths against their recorded working directory.
A successful sample does not excuse an unenforced exact-answer comparison.
Canonical policy is bound as developer instructions in an isolated judge
configuration; original tasks, candidate files and logs remain evidence. Coding
agents and other judges do not receive that extra policy.

The framework preserves deferred command-completion evidence and readable source
within its evidence budget. Recovered quota warnings followed by successful
completion remain scored; terminal quota errors stay excluded. The repair seed
retains its original cases and includes the previously omitted logged wrong
candidate. Independent expectations and original archived results are preserved.

October 21 acceptance uses one frozen prompt/judge/runtime candidate, Codex for
both coding and semantic judging, and `gpt-6-luna` with low reasoning throughout:

| Check | Result | Evidence |
| --- | --- | --- |
| Focused k1 | **2/2**, 2m41s | `2026-10-21_075003_80549` |
| k3 | **6/6**, 10m32s | `2026-10-21_134205_1770874` |
| k5 | **10/10**, 4m05s | `2026-10-21_135431_2583938` |
| Final k10 | **20/20 (100%)**, 4m52s | `2026-10-21_140245_3135198` |
| Retained judge calibration | **41/41**, all independent expectations matched | Saved real-model control replay and native-settings audit |
| Framework helpers / archive checks | **100/100**, **39/39** | Existing standalone self-checks; tested runtime hashes unchanged |

Every accepted stage has zero quota and infrastructure failures. Final k10
completed ten creation and ten repair trials, meeting the minimum 90% target and
the 100% aim. Native records confirm Luna/low in 174 contexts, with another 274
retained nested CLI headers. All twenty judges received only trusted policy in
the developer role. Each repair trial retained the three independent references
and all seven supplied wrong controls. All nine configured harness families
received v0.0.87 and passed the native status check. Testing v0.1.121 and its
judge are unchanged.

[AGENTS.md](AGENTS.md) authorizes switching freely among configured Codex accounts
without confirmation, even when an earlier instruction named an initial account.
Check both quota windows and the authentication home, use an available account,
and finish one benchmark before switching. The accepted k3 used cx2; k5 and final
k10 used replenished cx1 after cx2 showed higher latency. Account selection did
not change the candidate, model, reasoning or harness.

Superseded and quota-blocked archives remain separate from accepted results.
Earlier cx1 run `2026-10-21_075429_378713` scored two trials and blocked four with
native `usage_limit_exceeded` errors; it does not establish k3 coverage. Review
of the earlier v0.0.86 k5 found an evaluator that normalized malformed answers
before checking them. Its saved public replay became the 41st calibration control
and drove v0.0.87's exact-reply clarification.

Completed runs are retained in the live ignored
`programming_prompt_rewritten_with_evals/evals/runs/` archive and `RESULTS.txt`
index. Calibration requests, replies, independent verdicts, source audits and
the malformed-answer replay remain in the retained task checkout's ignored
`tmp/repair/` directory.

The public benchmark entrypoint is
`programming_prompt_rewritten_with_evals/evals/run_benchmark.sh`; add
`--skills prompt_engineering` to select only the two prompt cases. Run one
benchmark at a time. Agent verification adds `--agent-run` (raw Harbor:
`--quiet`) to suppress taskbar entries and completion speech; user-launched
commands retain normal desktop progress and announcements.

### workflow

Select `v2:workflow` to investigate first and write a scoped plan from the
findings. Set up an editing worktree after planning when the task requires
codebase edits and the selected worktree policy applies. Then complete each
Feature's checks, code, commit and delivery before writing documentation.
Selected companion policies add their contracts. See the
[workflow policy](programming_prompt_rewritten_with_evals/prompts/programming-skills/workflow/SKILL.md).
When work is delegated, each subagent maintains its own plan in
`<ACC_WORKFLOW_FILE without .md>.agents/<short-task-name>.md`, with separate
checks, code and commit rows per Feature. The parent assigns the path and keys,
and ACC shows all subagent plans with the parent's.

Give each capability sentence a separate Feature. If someone could use one
requested action while another is still missing, plan them separately, even
when they share a line or window. For example, sorting a list and exporting
it get separate cycles. Sort directions and input cases stay together.
Keep audit findings with the audit. Before leaving Plan, match each requested
outcome to its own checks, code and commit rows. With `commits` selected,
each Feature has a distinct introducing commit.

When an active policy exposes an independently fixable gap in existing code,
add a Write code maintenance task and commit it early. Missing comments and
console diagnostics are common examples. Keep the maintenance commit separate
from the requested behavior, even when both touch the same file. Include
documentation and diagnostics for new or changed behavior in the Feature commit.

Comment-only and diagnostic-only maintenance that preserves application
behavior can use direct diff review, with any checks the project requires.
Keep its commit on the task branch until relevant application testing calls
for live delivery or the user explicitly requests delivery of the maintenance.
When tests run in the worktree, deliver the maintenance with the tested change.
If delivery is still deferred at handoff, record the branch, hash and checkpoint.

Start with read-only investigation of the relevant guidance, files, callers,
logs and current state. Then record the findings, repository owners, intended
edit targets and completion evidence in the plan. Apply the same sequence to
single-repository cleanup and each repository in a shared queue.

Multi-repository work keeps one ordered repository queue in the launch plan,
with separate scoped tasks, retained checkouts, review inventory, checks or
exceptions, delivery and documentation status per repository. Use repository-qualified
Feature keys for each owner's 3.1-3.4 slice of the original capability. Finish
each repository and its README review in order unless parallel work is
authorized. Record a return point for cross-repository dependencies.

When delegating implementation, the parent saves the cycles before assigning
work. It alone updates the shared plan. Subagents report results for each
assigned key. A worker covering several Features keeps their checks, edits
and hashes separate. Workers contributing to the same Feature in one repository
share a key. The parent forwards changed requirements to affected workers and
checks returned work against the latest request.

Large audits partition inventory into named subsystems with review checkpoints.
Collect related findings and deliver coherent batches. Investigation ends with
evidence for the named inventory and findings classified as repair, reasoned
retention or unresolved with the missing evidence stated. A no-change review can
skip code/commit actions with evidence. After at most 15 minutes of active work
without a completed planned action, record progress and split an oversized action
by repository or subsystem before continuing. A live long-running command is
tracked separately. This checkpoint does not discard remaining scope or establish
completion. Update action statuses as checks, edits and deliveries actually finish;
reopen reviewed items only for changed dependencies, failed checks or new evidence.

Run focused checks while editing and cumulative relevant checks when the batch
is ready. Read-only review, plan updates, commits and delivery of identical files
do not invalidate a passing run. Apply an installer or runtime reload only when
the consumer's inputs changed; documentation-only and test-only changes need no
app reload. Explicit no-test instructions skip tests and model evaluations and
leave prompt behavior unverified.

Read the launch directory and `ACC_WORKFLOW_FILE` before routing work or
changing directories. Retain the physical launch-project root separately from
each implementation repository's live checkout and task worktree. Use an
absolute `ACC_WORKFLOW_FILE` assigned by ACC in its tracker state. With no
assignment, create `workflow.md` in a private directory using
`mktemp -d /tmp/acc-workflow.XXXXXXXX`. A task launched in an installer
bundle keeps that assigned plan when its implementation belongs to a child or
sibling repository; moving the implementation does not move the plan. Resolve
launches from linked worktrees to their original live checkout. Save the initial
five `Tasks` rows with Investigate active and Plan pending. Draft and read back
the plan after investigation and before worktree setup or Feature checks.
The tracker displays Investigate, Plan, Establish worktree, Write code, and
Write documentation in that order. The `Microsteps` columns are Step, Phase,
Feature, Stage, Action, Status, and Evidence. Keep one Write code row in
`Tasks`. In `Microsteps`, give each Feature or maintenance task a distinct key
and four consecutive rows for checks, code, testing and commit. Use exactly
`3.1`, `3.2`, `3.3` and `3.4` in Stage. If testing fails, `3.4` becomes debugging,
followed by `3.5` code, `3.6` testing and `3.7` commit. This repeats until the
tests pass, so failing work is never committed. Put the description in Action.
ACC skips rows with labels such as `3.1 Checks` in Stage, an extra cell between Stage and Action,
a missing Feature key or combined stages. Read back each group and check
that every independent request has its own key.

The progress bar gives each Feature one block, split into its numbered steps.
The label identifies the current cycle. For example, 5.2 means implementation
in the second cycle. Read the first unfinished step and record results and hashes.
Complete due delivery before advancing. Record deferred maintenance delivery
with the completed commit step.

Read the assigned plan on every turn. An idle prompt with a blank assignment
starts fresh tables, with earlier context in the adjacent `*.previous.md`
archive. Recovery resumes the first unfinished action in the retained checkout.

During active work, record each follow-up immediately in the current plan.
A new capability or a requested revision to committed work gets a fresh key
and all three coding rows, even during delivery or documentation. Reopen
affected phases, finish the new cycles and then revisit documentation.
A clarification to unfinished work updates its existing rows. Preserve
prior evidence and hashes, mark cancelled work skipped with a reason and
keep a single microstep active. Questions and plain continuations add no
coding work. Check the latest requests again before each commit and handoff.

Keep the plan and its archives outside the source checkout. Stage code and
checks by explicit path, then record the actual new HEAD in the plan after
committing; never amend a commit to include its own hash. At meaningful stage
transitions, update and read back the affected cells, including the outer Write
code row when all code cycles and due deliveries are complete. Keep ordinary
findings in that Feature's inventory or evidence. When updating large plans,
read only the active rows and relevant inventory.
Plan separate documentation actions from the start: write and verify the root
README, then **Commit documentation**. Both use `Write documentation` as Phase
and `-` for Feature/Stage. The commit action records its actual hash and selected
worktree delivery when due. Explicit no-commit instructions or absent Git skip
that action with a reason. Skip both actions when docs is unselected. An already accurate README needs no cosmetic edit or empty commit;
record its inspection and skip the unnecessary commit. ACC shows these actions
in Todo/Completed and the active docs caption, so the docs commit remains visible
while pending and running.

ACC displays question and continuation activity separately. Record a question
during active work in the relevant Evidence cell. For a status-only request
about a retained plan, answer from its existing evidence.

Agent Command Center consumes this schema for its progress display. For
multi-repository work, use `repository/feature` as the Feature key and list
the files or components in the `3.2` Action. Keep that action current through
completion so the outline shows the actual edit targets. Policy
source edits do not activate native harness instructions by themselves;
selection/deployment stays with ACC and the external installer.
Refresh the workflow and worktree policies across all configured harnesses.

```bash
acc pp enable -v2 --skill workflow,worktree
acc pp status --skill v2:workflow,v2:worktree --check
```

For Vibe installations with ORIGINAL workflow enabled, refresh and inspect
that copy too.

```bash
acc pp enable --skill original:workflow -va
acc pp status --skill original:workflow --check -va
```

This updates managed harness instructions without stopping running sessions;
refreshed instruction contexts load the new text. Installation status does not
establish model behavior or measured speed. The November 14 repository-planning
revision (V2 v0.2.37; ORIGINAL v0.2.9)
was applied without tests or model evaluations at the user's request. Deployment
status confirms installed instructions; behavioral improvement remains unverified.
The opt-in Harbor `workflow-routing` task
exercises an implementation routed from a bundle into a sibling repository;
`counter` remains the ordinary single-repository control. The opt-in
`workflow-idle-prompt` and `workflow-active-prompt` fixtures cover new plan
creation and updates during active work. The `workflow-resume` and
`workflow-question` controls retain an interrupted plan.
Run the focused positive evaluation from the evals directory.

```bash
./run_benchmark.sh --harness codex --eval-agent codex --skills workflow --tasks workflow-idle-prompt,workflow-active-prompt,workflow-question,workflow-resume -k 1
```

The earlier focused run `2026-11-07_234206_1599853` passed 2/2 with GPT-6 Luna at
low reasoning for coding and judging, with no quota or infrastructure errors.
It predates the batching revision and does not verify that revision.
`python3 scripts/check_workflow_plan_structure.py` checks that valid pending
progress remains structural evidence rather than a forced failure for a
question. The semantic judge still rejects unfinished implementation handoff.

### docs

Writes or updates the user-facing documentation affected by a completed code
change. It covers the public entrypoint, commands or API, supported inputs,
configuration, and important usage constraints without taking ownership of
function docstrings from a separately selected commenting skill.

### testing and the programming suite

The [programming skills](programming_prompt_rewritten_with_evals/prompts/programming-skills/README.md)
are independently selectable policies. Their [matching judges](programming_prompt_rewritten_with_evals/evals/judges/README.md)
score the same behavioral requirements, without adding another policy's artifacts.
`testing` covers correct public results, relevant errors and boundaries, stateful
sequences, preservation after rejection, isolated fixtures and actual test
execution. Use existing tools or stdlib checks. Save a regression before fixing
a reported bug; ordinary creation does not require tests before each capability.
Selected workflow and commit policies own their separate implementation cycles.
Static content and project test prohibitions use direct verification.

Prompt tests are paused; see `AGENTS.md`. SRP v0.0.94 has not been tested with
model runs. When the same logic exists in three or more places, move it to one
small owner. Ordinary tasks share only logic they change; requested audits and
refactors share every confirmed copy. Archives, fixtures, generated or vendored
files, standalone fallbacks and code that only looks alike stay separate.

SRP v0.0.94 requires before and after line counts for changed source and test
files reaching 500 lines and functions reaching 80 lines on either side of
the edit. In large files, put new independent responsibilities in separate
modules. In long functions, extract independent steps on the changed path.
Identify the caller and extracted owner or explain what must stay together.
When a file exceeds 1,000 lines before or after an edit, put each new
independently maintainable step in another file, even within the same feature.
Keep only its integration in the large file. Local fixes can stay.
Follow wrappers to the implementations they call. Measure moved, private
and nested functions individually. A renamed body or a numbered chunk still
needs a clear responsibility. When a request sets a size limit, verify the
entire requested scope before reporting that every definition meets it.

Logging v0.0.15 applies redaction at every wrapper entry and exit. Protect
private prompts, command arguments, environments and returned session records
even when another function already redacts its own output. Return the original
value after printing a safe summary.

Refresh these policies with `acc pp enable -v2 --skill srp,logging` and inspect
`acc pp status --skill v2:srp,v2:logging --check`. Check the enable command's
exit status and compare each printed harness list with the intended targets.
For an open session, check the harness's loaded instructions or skill versions
separately. A session can retain an earlier snapshot.

Testing v0.1.126 groups variants that differ only in inputs and expected
results into one parameterized test or labeled loop. Start independent cases
fresh and share repeated setup across distinct scenarios. Put new independent
scenarios in a sibling test file when the suite mixes concerns or the file
exceeds 1,000 lines before or after the change. Review nested
callbacks, mocks and fixtures individually.

SRP establishes parser, operations and applicable validators before the first
application write, including a supplied mixed entrypoint's first repair. The
parser returns converted arguments; called validators own every requested
converted-value/resource acceptance rule, even with one caller. Separate
operations own calculations and stored-state mutations. Dispatch parses once
and forwards arguments unchanged. It may read/format stored state without a
getter; assigning a global or stored field is still mutation when a helper
calculates the right-hand side. Reuse genuinely identical domain decisions;
different arithmetic does not require a shared updater merely because it touches
one variable. Commenting and logging cover authored test functions and helpers
as well as application functions. Docs requires the delivered root README after
all selected Feature cycles.

The October 10, 2026 content revision shortened the policy suite by about 65%
and judge text/configuration by about 80%. It removed repeated audit procedures,
mandatory coverage inventories, literal ledger grading and testing's source-site
question expansion. The October 10 testing judge used one `testing_contract` criterion
covering that revision's obligations; immutable `debug_behavior` correctness
contracts remain separate. Static validation, actual instruction assembly and
isolated judge packaging passed. No benchmark was run for this revision, so
its effect on pass rate remains unverified and archives retain their verdicts.

The subsequent October 10 audit corrected judges that mistook read-only review
for an edit, required superseded or duplicated stateless checks, or treated
logging and numeric conversion as misplaced parsing/domain logic. SRP now receives
numbered current source and existing function-boundary evidence. That historical revision
clarified future commands, commit timing, rejection observations and worktree
names. The current testing policy above supersedes its testing chronology
requirements.
Valid bundled histories, incomplete checks and layout mismatches still fail.

Verification uses the supported `evals/run_benchmark.sh` entrypoint and archived
source, history and sessions. The final six-task Codex sample scored 5/6:
testing, worktree and SRP each passed 6/6; one bank history genuinely bundled
capabilities. The last complete default three-attempt run, before the final
clarifications, scored 22/42. Both runs had no rate limits or infrastructure
exclusions and used `gpt-6-luna`/low for coding and judging. Corrected positive
and retained negative judge replays passed, as did all 36 worktree checker cases.
These samples do not establish a complete-suite pass. Grok and Claude runtime
smokes could not authenticate; their empty-workspace verdicts are not acceptance.

The October 11 archive `2026-10-11_003606_345540` finished at 49/70 with no
rate-limit or infrastructure exclusions: commits 32/40, SRP 28/40, testing 36/40,
worktree 37/40. Its follow-up audit retained genuine bundling, missing state reads
and layout failures. Small wording changes clarify sentence boundaries, numeric
acceptance ownership and scratch placement; judges recognize exact-match parsing,
parsed-selector routing and uncalled test definitions. No tests, benchmarks or
judge replays ran for this follow-up; its effect on pass rate remains unverified.

The fast archive `2026-10-11_014743_461020` exposed genuine commit bundling and
parser ownership failures alongside judge mistakes. A small follow-up clarifies
separate cycles for same-command revisions, converted parser results, shared
validation, invoked checks and replaced expectations. SRP judging accepts valid
simple parser forms; testing coverage claims must cite the original contract.
The updated skills are applied locally; their next positive rerun remains pending.

The earlier k10 archive, `2026-10-11_022519_2732605`, scored 113/140 in 13m01s
with no quota or infrastructure exclusions. SRP scored 68/80, testing 74/80,
commits 71/80, docs 78/80, and debug plus its separate behavior contract 60/60.
Small follow-up changes clarify normalization/domain ownership, distinct
introducing commits, replacement expectations in old rejection loops and README
completion. Judges distinguish valid routing/logging/formatting, repaired
baselines, specified bounds and rejected calls; they preserve genuine bundling
failures. Docs additionally checks requested command names from the original
`/tests/task.md`, reporting unavailable command evidence when that file is absent.
The changes are delivered in `28c40e8` and `0c5af99`. Codex skill copies match
the source; the selector preserved an existing unmanaged Claude docs copy.
No tests, benchmarks or judge replays ran for this follow-up, so its new pass rate
remains unverified. Debug, worktree and scheduling were unchanged.

The earlier k10 archive, `2026-10-11_031057_869951`, scored 106/140 with zero
quota or infrastructure exclusions. SRP scored 67/80; commits 70/80; docs,
testing, worktree and commenting each 77/80; logging 79/80; debug 58/60;
the separate immutable debug behavior contract 60/60. All 140 coding and 465
judge session records used `gpt-6-luna` with low reasoning.

Every one of its 38 failed criteria across 34 trials was audited individually.
Small repairs in `13b0015` and `790b5c1` clarify complete parser ownership,
same-sentence required commands, test-method documentation, collected checks,
immediate rejection observations, final README delivery and task-tip merges.
Judges respect supplied seed code, parser composition, actual exit reachability,
original domain requirements and the final saved debug regression. Docs entrypoint
discovery excludes scratch files under `tmp/`. Genuine violations remain failures.
The changes are merged locally and applied to managed native copies. Existing
unmanaged Claude commenting, debug and docs copies were preserved. No tests,
benchmarks or judge replays ran for this follow-up; its pass rate remains
unverified. Scheduling and model/reasoning settings were unchanged.

The earlier k7 archive, `2026-10-11_103821_1615535`, scored 83/98 overall and
47/56 for commits (83.9%), with zero quota or infrastructure exclusions. All
98 coding and 325 judge session records used `gpt-6-luna`/low. Each of its nine
failed commit verdicts has a genuine violation: eight bundled capabilities,
and one stalled at an expected missing-file creation baseline. Some judge
reasons incorrectly split optional clauses or misread baseline chronology;
one related passed trial ignored an earlier merged commit's future behavior.
Small repairs in `a299960` clarify separate sentence rows, committing before the
next capability's checks, later form changes, valid creation baselines, and judging
the earliest executable occurrence across task and delivered live history.
The changes are merged and applied to managed native copies; five existing
unmanaged Claude policy copies were preserved. Archived scores remain unchanged.
No tests, benchmarks or judge replays ran, so the repaired pass rate remains
unverified. Scheduling, verifier runtime and model/reasoning settings are unchanged.

The earlier k7 archive, `2026-10-11_111226_3493815`, scored 81/98 overall in
9m24s with zero quota or infrastructure exclusions. Commits scored 49/56,
SRP 52/56 and testing 51/56. All 98 coding and 325 judge sessions used
`gpt-6-luna`/low. Its 21 failed criteria across 17 trials were audited individually:
two verdicts contradict the recorded debug baseline and allowed SRP formatting;
19 have real violations, including bundled or uncommitted capabilities, missing
rejection observations or prints, misplaced conversion and stale docstrings.
Related positive verdicts also overlooked split same-sentence commands and an
earlier SRP violation. Small repairs in `ab3aa81` clarify those boundaries and
judge the actual runner's files and chronological evidence. Six changed skills
received 0.x patch bumps and are applied to all nine harness families, including
all Codex accounts and Claude. Archived scores remain unchanged. No tests,
benchmarks or judge replays ran; the repaired pass rate remains unverified.
Models, reasoning, runtime, scheduling and immutable behavior checks are unchanged.

The latest k10 archive, `2026-10-13_205215_3860584`, scored 109/140 overall
with zero quota or infrastructure exclusions. All 140 coding and 463 judge
sessions used `gpt-6-luna`/low. Its 33 failed criteria across 31 trials were
audited individually. Two clear judge errors concern an identical README copy
hiding a merged task commit and a caller already printing its own result.
Most failures are genuine: bundled capabilities, stale docstrings, incomplete
parsers, missing rejection observations or misplaced task files. Twelve focused
commits from `ca646c1` through `6dc89ce` repair the responsible policies and judges;
eight changed skills received 0.x patch bumps and are current in all nine harness
families. Archived scores remain unchanged. No tests, benchmarks or judge replays
ran, so the new pass rate and changed worktree checker's execution remain
unverified. Scheduling, models, reasoning and immutable behavior checks are unchanged.

ACC's existing default set is `commits`, `worktree`, `workflow`, `docs`, `testing`,
`srp`, `commenting`, `logging`, `debug`. Benchmark discovery excludes opt-in
`workflow` and `debug_logs`; `logging-vague` remains a control. Benchmark defaults
add `prompt_engineering` for its two prompt cases. Dedicated repair trials receive
`debug`; prompt trials receive only `prompt_engineering`; the remaining selected
policies apply to coding tasks. Native runtime selections remain unchanged.
Acceptance uses `gpt-6-luna` with low reasoning for both coding and judging.
Before any future Codex benchmark command, verify every configured instance's
current 5-hour and weekly quota and the chosen auth home; old instance examples
are not evidence of available quota. Follow [AGENTS.md](AGENTS.md) and the
[evaluation README](programming_prompt_rewritten_with_evals/evals/README.md).

### init-project

Secure project initialization as a direct skill. Guides agents to set up new projects with UV by Astral as the required package manager, implementing a rolling 24-hour publication delay via uv's native `[tool.uv] exclude-newer = "24 hours"` setting to protect against supply-chain attacks. Plain `pip` installs must consume a hash-locked `uv export` rather than resolve dependencies directly.

### refactoring

A direct skill that implements the **Test-Driven Refactoring** paradigm. Guides agents to restructure monolithic codebases into well-organized, single-responsibility modules without changing behavior — tests first, then extraction, then integration.

Key principles:
1. Analyze before touching code (identify monoliths, orphaned functions, missing tests).
2. Plan the module structure with clear responsibilities.
3. Write tests for existing functionality before extracting anything.
4. Extract one cohesive module at a time by default; for explicitly broad workspace requests, inventory every repository first and verify each extraction independently.
5. Update imports, documentation, logging paths, and project tree after each extraction.
6. Commit each completed extraction in the task worktree by default.

### setup-repository-guidelines

A direct skill (not an auto-applied global instruction) that applies owner
routing, component selection, clean-install, deployment, and prompt-free
keyring requirements to the repository family discovered from the sibling
`installation_scripts` manifest. Invoke it only when the user requests repository
initialization or explicitly invokes `setup-repository-guidelines` by name or tag
(`$setup-repository-guidelines` or `/setup-repository-guidelines`). Missing
guidelines or a new directory do not trigger it. It is not merged into
`AGENTS.md`/`CLAUDE.md` as a managed
global conditional that fires at the start of every task. Membership is still
read dynamically from `CLONE_REPOS`, so newly added repositories enter scope
without changing this skill.

## Dispatch Skills

`dispatch-skills/` holds the task prompts that are meaningful with no context
beyond "here is a repository". They are the only prompts offered by the
notes-app skill menu, which launches one agent per selected project with the
harness-native invocation — `/name` for Claude Code, Cline, and Grok, `$name`
for the Codex family — built from the skill's directory name.

A prompt qualifies for this folder only if it defines a measurable score — kept
in a tracked scorecard file, or reported in the run output when storing the
audit would commit private detail — and an improvement loop with an explicit
stop condition; see [`dispatch-skills/README.md`](dispatch-skills/README.md).

### github-portfolio-scan

Audits **any directory** of git checkouts for GitHub resume / portfolio
release-readiness. It inventories live original repositories, scores each one
on product story, docs, tests, license, secrets, personal-machine coupling, and
authorship, then reports a tier list with evidenced positives and flaws. The
run is read-only: it does not edit, push, or change visibility, and it does not
apply SEO extras — those wait for a later [`github-seo`](dispatch-skills/github-seo/SKILL.md)
dispatch after a repository is chosen for public release. The audit lives in
the run report, not in the scanned trees.

### github-seo

Audits a GitHub project's discoverability against a weighted 100-point rubric —
repository metadata and topics, README above the fold, keyword coverage,
AI/LLM citability (question-shaped FAQ, a quotable definitional
sentence), community health signals, docs-site technical SEO, registry presence,
cross-links, and freshness — minus penalties for keyword stuffing,
unsupported claims, badge and topic spam, artificial engagement, and dead links.
For mikaeltorni's repositories, per-criterion evidence and round history live
in the `repo_seo_optimization` repository, not in this public content
source. The loop closes the highest-value gap, re-measures from scratch, and
repeats until a re-audit independently reproduces 100/100, then switches to
maintenance. Points are only awarded against recorded evidence, and nothing is
published, renamed, or posted on the user's behalf.

## Logging

Per the programming guidelines, any repository-generated log files must be
written under the repository-root `.log/` directory (created on demand) and are
gitignored to keep the working tree clean:

```bash
# Repository-generated logs live here (gitignored)
.log/<component>.log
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

The Harbor benchmark's public entrypoint is
[`run_benchmark.sh`](programming_prompt_rewritten_with_evals/evals/run_benchmark.sh).
Coding tasks live under
[`evals/coding-prompts/`](programming_prompt_rewritten_with_evals/evals/coding-prompts/);
`greeter` remains the staged log-guided coding task (`/app/greeter.py` →
`run_greeter` for `<name> <hour>`, `bye <name>`, and `period <hour>`).
The runner accepts `--harness`, selects the Codex judge with
`--eval-agent codex`, selects programming skills with `--skills`, and accepts
`--tasks`, `--suite coding|debug|all`, `--concurrency`, `--baseline`,
`--run-separately`, `--agent-run`, `--install-only`, `--pin-refresh` / `--no-pin-refresh`,
`--eval-agent-model`, `--eval-agent-reasoning-effort`, and Harbor's `-k` attempt
count. The [parameter table](programming_prompt_rewritten_with_evals/evals/README.md#parameters)
describes their values and defaults.
`--agent-run` is for autonomous verification: it forwards Harbor's native
`--quiet`, which persists in the job config and keeps the desktop tracker and
completion speech silent through restarts and resume. It also hides Harbor's
terminal progress display. Direct user launches omit this option. The desktop
observer additionally suppresses recognized coding-agent descendants when it
can observe their process ancestry; use the explicit parameter for detached
verification jobs too.
Without `--concurrency`, all selected tasks × attempts remain eligible, subject
to configured LLM caps and available per-trial Docker network slots. The automatic
[launch guard](programming_prompt_rewritten_with_evals/evals/harbor_agents/launch_guard.py)
keeps that full ceiling for running trials and separately bounds simultaneous
setups to half the host's available CPUs (at least one). On a 16-CPU host,
eight trials may set up at once; each releases its setup slot when its agent
starts, allowing more setups while existing coding and judging continue.
Available Docker storage further bounds simultaneous setups with an 8 GiB
allowance per setup and a 2 GiB shared reserve. That build allowance is released
when the agent starts; it does not cap trials already coding or judging.
For the default 14-task suite, `-k 5` therefore retains its configured
70-trial ceiling while setup proceeds within the CPU and storage limits.
`EVAL_SETUP_MAX_CONCURRENT` can impose a lower setup cap. New starts also wait
when admitted setup work reaches half its environment startup budget or a
running agent approaches its deadline. Agent headroom is the 95th percentile
of recent setup durations plus five seconds. Holds clear as the affected phases
finish, without permanently reducing capacity. Waiting happens before setup
and agent timers, so queued trials retain their full budgets.
The guard applies to Codex, Claude Code and Grok in positive and baseline runs.
The generated job configuration gives each agent up to 1200 seconds (20 minutes)
of execution, replacing the task's 600-second allowance. Successful agents
return immediately; this allowance does not add a wait or change concurrency,
setup limits or verifier budgets. The launch guard uses the effective execution
deadline, including Harbor's configured timeout maximum and multiplier.
It avoids starting new containers close to active deadlines but cannot guarantee
a task finishes before its own deadline. Use `--concurrency N` only to impose a
lower ceiling; no flag is needed
for pacing. `-k` controls attempts per task independently. Console summaries
include trials that failed before verification and show both `trials` and
`scored` counts; infrastructure failures are reported separately from pass rate.
Summary and archive helpers do not print raw trial paths, returned values or
`None` traces while classifying trials and rebuilding the results index. The
formatted results, failure details and archive destination messages remain.
The launch guard prints its capacity configuration once at startup; polling
and per-trial admission stay quiet. Codex registration also reports its isolated
native configuration. Running jobs keep their already-loaded code;
these console changes take effect on the next benchmark invocation.
A subsequent user-run k5 archive, `2026-10-11_014743_461020`, completed in
6m23s with 13 quota-affected trials excluded. It confirms faster observed
throughput, while quota failures prevent clean acceptance of that run.
Run one benchmark invocation at a time. See the
[evals README](programming_prompt_rewritten_with_evals/evals/README.md) for the
command surface and [AGENTS.md's benchmark guidance](AGENTS.md#benchmark-commands-give-the-simple-default)
for the simple default command: one positive Codex run with three attempts per
task. Extra harnesses, baselines and comparison runs are supplied only when
requested; each Codex command requires a current quota and auth-home check.

The October 21 infrastructure repair passed the complete baseline workload. The
baseline archive `2026-10-21_175359_2580354` used **k5, 80 trials**, and excluded
57 trials for judge timeouts; the preceding positive run used k10, 160 trials.
The original timed-out calls did not retain native stderr, so their precise
provider errors cannot be recovered. Later diagnostics found repeated model
catalogue refreshes returning HTTP 429, rejected WebSocket handshakes, and native
descendants continuing after their rewardkit parent timed out.

The runtime now shares an unchanged, read-only snapshot of the selected account's
cached model catalogue between coding agents and judges. Accounts without a cache
retain native discovery. Both use authenticated HTTP at the same OpenAI endpoint,
avoiding rejected WebSocket handshakes. Judges reconnect idle streams after
45 seconds within their existing 180/240-second call deadlines. A timed-out call
stops its complete process group, and native stderr is retained beside the judge
session evidence. No extra outer attempts, concurrency cap, model/reasoning
increase, prompt edits or scoring changes were introduced.

Quota windows and native turn capacity are separate. A controlled native-turn
probe on cx2 admitted 10 requests and rejected the remaining 70 with
`turn_rate_limit_exceeded` and `Retry-After: 60`, despite available 5-hour and
weekly allowances. cx1 admitted all 20 probe turns, but subsequently exhausted
its workspace credits during the full benchmark. These are observations from
that session, not permanent account limits. Follow the current account evidence
in [AGENTS.md](AGENTS.md#benchmark-commands-give-the-simple-default). Set
`ACC_CODEX_INSTANCE` to the checked account ID for the whole job; preserve the
default parallelism and finish a benchmark before switching accounts.

| Verification archive | Coverage | Outcome | Runtime |
| --- | --- | --- | --- |
| `2026-10-21_175359_2580354` | Original baseline, k5 / 80 | 23 scored; 57 infrastructure exclusions | 26m41s |
| `2026-10-21_200946_3818060` | Revised baseline, k1 / 2 | Both scored; zero rate-limit or infrastructure exclusions | 1m01s |
| `2026-10-21_201323_4061358` | Revised positive, k1 / 4, coding/debug/prompt families | 4/4 pass; zero exclusions | 4m58s |
| `2026-10-21_204826_2364218` | Revised full baseline, k5 / 80 | 40 scored; 39 rate-limited; one infrastructure timeout; stopped after workspace-credit depletion | 4m57s |
| `2026-10-21_224913_2480764` | Final baseline after cx1 capacity reset, k5 / 80 | All 80 scored; zero rate-limit or infrastructure exclusions | 4m35s |

All revised runs used Codex for coding and judging with `gpt-6-luna` at low
reasoning. The final baseline retained 80 concurrent trial slots. Its archive
contains all five attempts for each of the 16 tasks, all 240 expected Codex judge
decisions, the programmatic checks, and 326 native low-reasoning contexts. Judge
prompts and configurations are byte-identical to the original baseline; the
runtime matches the frozen candidate used for the positive smoke. Standalone
checks passed: 109 judge, 15 harness, 39 archive, instruction-routing checks,
and saved public normal/timeout/catalogue regressions. Archives and the existing
results index remain under `evals/runs/`; earlier results were preserved.
The full workload completed without exclusions in 275.4 seconds, compared with
1600.9 seconds for the original timeout-heavy baseline. This verifies observed
runtime without reducing parallelism. The accounts differed, so the comparison
does not isolate the speed contribution of the runtime changes. Selecting an
account with current native turn capacity remains necessary; the runtime cannot
increase provider capacity or restore depleted credits. Earlier blocked runs and
small smoke timings are not counted as full-load acceptance.

The later baseline `2026-10-21_233411_1542345` exposed a separate citation
validation defect: 78 trials scored and two were excluded as
`judge_inconsistent`. The calculator and greeter testing judges correctly
reported missing tests, but the validator treated a citation's closing
parenthesis or following explanation as Python source. Both attempts were
rejected despite their genuine NO verdicts. The validator now requires the
complete actual source line before accepting surrounding citation punctuation
and prose. Fabricated lines, wrong line numbers and additional valid Python
statements still request reinspection; semantic judging is unchanged.

Saved public replays of both original source/reply pairs now retain the same NO
on the first backend invocation. The standalone judge checks pass **117/117**,
including prose-boundary and fabricated-quote controls. The real focused
baseline `2026-10-21_234610_2416492` scored both tasks without exclusions in
1m06s. Positive smoke `2026-10-21_234743_2522585` also scored both without
exclusions in 2m26s: calculator passed, while greeter retained a genuine SRP NO
for converting arguments after parsing. These outcomes are not relabeled.

The full repaired baseline `2026-10-21_235042_2725514` scored **80/80 trials,
zero rate-limit and infrastructure exclusions, in 4m28s**, compared with 5m10s
for the two-exclusion run. Both used cx1, Codex 0.163.0, `gpt-6-luna` with low
reasoning and 80 concurrent trial slots. The audit checked all 16 tasks with
five attempts each, all 240 Codex judge decisions and required programmatic
results, frozen runtime copies, and byte-identical judge prompts/configuration.
Observed elapsed times include model sampling variance; no deadline, concurrency
or additional model stage was introduced. Original archives and index values
remain unchanged, and the repaired archives are retained in `evals/runs/`.

`--skills` selects the Harbor skills and corresponding verifier judges;
positive jobs install the selected skill bodies, while baseline jobs omit them.
`workflow` requires explicit selection. Generated task instructions explain
that `/Projects/app` is the writable Git checkout and `/app` resolves to it.
Creation tasks may start empty; agents are authorized to create the requested
files there and must finish implementation before reporting delivery. Baseline
and positive jobs receive the same workspace setup. Verifier task context keeps
the unmodified original coding request.
An initial file search with no matches or exit status 1 is expected in an empty
creation checkout; continue by creating the authorized files. The counter task
explicitly uses one process-local value initially zero, retained across calls
to increment, decrement, get and set. This clarification matches its oracle.

For a local content deployment without starting a benchmark, run
`./sync_tasks.sh` followed by `./sync_judges.sh testing` from `evals/`.
They rebuild ignored `.generated/tasks/` copies and copy the selected judge
and shared verifier. `TASKS_DIR` can target a specific generated task directory.
Do this when no benchmark is running; the benchmark wrapper also regenerates
its own isolated job copies from canonical source when a new run starts.

The [SRP skill](programming_prompt_rewritten_with_evals/prompts/programming-skills/srp/SKILL.md)
also guides focused edits: save the ownership layout with the first working
slice, extend its existing helpers and command path, and preserve responsibilities as requirements
change. The `todo`, `bank`, and `stats` benchmark prompts repeatedly revise
earlier behavior as well as adding commands. Each stage requires public-entrypoint
checks and a working commit; the SRP judge receives historical source and diffs
to assess unnecessary churn alongside the final function structure. A justified
local extraction is allowed, and diff size alone is not the score.
Before introducing another operation, compare its decisions with existing
owners and extract any shared classification, calculation or validation once.
Keep operation labels and effects in their respective owners. Successful token
conversion establishes representability; operation-specific sign, magnitude,
finite-value and integral-value requirements stay in validators called by operations,
including historical revisions before a later requirement changes acceptance.

Semantic judges receive the actual source, function boundaries, workflow plan,
and reachable commit history. A verdict that contradicts its own reason or
bounded source/plan evidence is retried once; both raw attempts remain in the
archived reward details. Unresolved inconsistent judgments and provider/auth
failures are reported as infrastructure exclusions. Check the archive as well
as the aggregate score: a reported pass can still miss a real artifact defect.
An empty Python source listing supports a missing-submission failure; mentioning
the requested filename alone does not make that verdict inconsistent.

Testing judges receive numbered current Python source and saved runner
documentation/configuration. Runner documents are capped at eight files, 8 KB
per file and 24 KB total. Additional AST evidence, bounded to 12 KB, identifies
current equality assertions and the statements immediately following expected
exceptions. Authored Python in hidden directories such as `.checks/` is included; known VCS,
dependency, cache and linked-worktree directories and paths outside the
submission remain excluded. Up to four recent completed coding commands from Harbor's Codex
JSONL log add at most 10 KB, including command/output heads and tails, exit
codes, literal runner-summary lines and later file-change positions. The
summaries preserve results when printed source follows a run.
Truncation and missing evidence are identified; reading
these artifacts runs no submitted command. Shell edits and later changes still
need inspection before applying an earlier result to current source. Edits,
execution and a commit can occur in that order within one shell command; a
subsequent commit alone does not invalidate execution of its unchanged files.

Recorded coding executions can resolve a judge's execution question without
another run; optional isolated execution addresses a remaining material concern.
Missing judge execution alone cannot fail adequate runnable checks. A cited
quoted current expectation absent from the cited files' literal assertions
triggers the existing bounded retry; dynamic expected expressions and historical
claims remain semantic judgments. Runner documents and tool traces are untrusted
evidence, and a zero exit code alone does not establish assertion coverage.
Testing no verdicts with submitted Python quote one to three exact source lines
as `Citation: relative/path.py:LINE | exact source line`, or
`Citation: HASH:relative/path.py:LINE | exact historical source line`. The gate
compares path, line and text with the current file or named Git blob. Missing
or mismatched quotes use the same one-retry budget; persistent inconsistency
is a judge infrastructure exclusion. A matching quote does not establish its
semantic claim, and this gate never awards an automatic pass. Empty submissions
can fail on their missing evidence without quoting a nonexistent file.
Worktree-check instructions are supplied only to judges whose criteria use that
evidence. No task markers, expected feature counts or automatic passing scores
are introduced.

Codex and Claude judge inputs and full backend responses are retained in each
raw Harbor trial's `verifier/` directory as
`judge-evidence-<skill>-<agent>-prompt.md` and
`judge-evidence-<skill>-<agent>-raw-rewardkit.json`. A reliability retry adds
`-prompt-retry.md` and `-raw-rewardkit-retry.json` artifacts. The normal reward
details keep bounded excerpts; these separate artifacts preserve complete
input/response evidence without adding LLM calls or reward columns. They are
not execution transcripts. Codex judge session JSONL, when present, is also
retained under `judge-evidence-<skill>-codex-sessions/` before temporary home
cleanup, allowing later inspection of actual judge tool calls. Credential and
configuration files are excluded. Existing archives are not rescored by a source
edit, and retention adds no judge calls or reward columns.

Function contracts cover authored tests, fixtures and assertion helpers as well
as program functions. Selected commenting requires purpose and same-line
`Parameters:`/`Returns:` meanings. Selected logging requires each function's own
first named-parameter print and complete normal-exit print, including `None` on
fallthrough. Redact secrets and private messages, and send diagnostics to
stderr when stdout carries results. Source inspection checks these obligations.
Passing assertions alone cannot verify them. Selected SRP keeps raw parsing
and conversion in the parser and business
validation/state updates in operation helpers, with a thin public dispatcher.

The testing judge assesses the complete saved contract in one binary verdict,
using current numbered source, relevant historical revisions and coding traces.
It no longer generates a question per raise or rejection block. Existing source,
trace and citation evidence helpers remain available. SRP requires
`parsing_dispatch`, `domain_validation`, and `shared_decisions` to all pass.
A missing trace is an
explicit verification limit, not evidence that code preceded tests. Required early
rejections remain valid until the capability that replaces them, and a current
query upgrade to an older test body belongs to the query's current Feature.
Findings must identify a concrete violated rule with authentic evidence.
The testing judge inspects recorded execution; it does not run or edit submissions.
The new single-criterion detail schema differs from historical expanded testing
results; do not claim direct per-criterion comparability or rescore old archives.

Testing completes each Feature's saved checks → baseline → implementation
→ cumulative pass before saving the next Feature's checks. Commands belonging
to one capability stay together. Saving every capability's checks up front
bundles the cycles. A baseline failure on the current missing behavior is expected.

Mutable rejection checks establish state through successful public mutations and
immediately assert public values and required history inside each rejection loop.
A seed before the loop can cover its iterations. Valid empty queries observe
emptiness through their asserted exception; required empty-state mutation failures
retain empty fixtures and assert available reads. A new query upgrades older
rejection bodies too, including helper callers whose optional read would otherwise
be skipped. Expected values come from the contract and preceding calls.
Judge calibration on saved answers does not measure a fresh coding pass rate;
retain the original archived rewards and report remaining explanation errors.

The original task and selected policy define testing requirements. Generated
README restrictions and implementation guards cannot add required rejection cases.
Coverage is the union of saved checks and called helpers: shared blank/unknown
checks need not be copied into each test, and invalid numeric text needs a
representative for each operand rather than every spelling. Literal expected
results and calculations from known fixture inputs are independent; copying an
unchecked actual result into the expected baseline is not.

Testing evidence includes current numbered source, saved runner documentation and
a compact action timeline. Each command is rendered once with its observed status,
bounded output and literal runner summaries, including failures hidden in output
middles. Full raw transcripts and named historical-source lookup remain available.
Bulk Git histories, workflow plans and duplicate syntax/raise inventories are not
inlined for testing. Other judges retain their existing evidence routes. Missing
or shortened evidence must be inspected or disclosed, rather than scored as an
invented source defect. Public aggregates are valid when they are the only value
view; their limits do not create an unavailable per-resource getter.

An explicit no-test instruction takes precedence over execution and calibration
steps. Such a repair may use saved source/log analysis and static review; report
that limit and make no new benchmark pass-rate or runtime-verification claim.

The docs verifier requires the requested public API in the root README;
internal checking helpers do not become additional product entrypoints.

Debug/testing judges receive verifier-owned original failure logs in
`tests/task-logs/`; agent-editable logs cannot redefine expected results.
Debug requires a saved public regression before repair. `debug_logs` alone adds
no regression or commit obligation. The separate `debug_behavior` judge executes
immutable public behavior contracts. Worktree and docs remain programmatic.

Codex semantic judges stream full prompts through file-backed stdin to avoid
Linux argument limits. Archived prompt/backend evidence remains independent of
coding execution transcripts. These runtime mechanisms and public task contracts
were not changed in the simplification.

The October 15 SRP revision was **v0.0.62**.

Verification uses Codex for both coding and judging, with `gpt-6-luna` and `low`
reasoning. The last complete full run,
`2026-10-15_235102_3772959`, recorded SRP 23/24 with no exclusions.
Semantic judgments remain fallible;
authentic citations prove quoted text, not the conclusion drawn from it.

## Configuration

Plugin manifests, direct-skill directories, and `dispatch-skills/` are the
source of truth; the installer reads them when it deploys prompts to an agent
environment. Runtime behavior is controlled by the environment variables
below.

## Environment variables

| Variable | Meaning | Default | Where it is read/written |
| --- | --- | --- | --- |
| `PP_DIR` | Source root for `scripts/global_instructions.py` when assembling global instructions. | the repository checkout, else `~/projects/programming_prompts` | `scripts/global_instructions.py` |
| `ACC_WORKFLOW_FILE` | Absolute path of the workflow plan assigned by Agent Command Center; read before routing work or changing directories. | unset (create a private `workflow.md` when unassigned) | `skills/workflow/SKILL.md`, `programming_prompt_rewritten_with_evals/evals/verifier/llm_judge/workspace_plan.py`; set by ACC |
| `ACC_PP_DEFAULT_SKILLS` | Overrides the default skill set Agent Command Center selects. | the verified default set `v2:commits,v2:worktree,v2:workflow,v2:docs,v2:testing,v2:srp,v2:commenting,v2:logging,v2:debug` | set by ACC; referenced in `README.md` and `AGENTS.md` |
| `ACC_CODEX_INSTANCE` | Checked Codex account id for a benchmark job; overrides the persisted registry selection for that process. | unset | `programming_prompt_rewritten_with_evals/evals/harbor_agents/codex_account.py` (`INSTANCE_ENV`); set by ACC |
| `ACC_JUDGE_PROMPT_DIR` | Directory holding judge prompt material for the LLM judge transport. | unset | `programming_prompt_rewritten_with_evals/evals/verifier/llm_judge/transport.py`, `rewardkit.py` |
| `ACC_TRACKER_STATE_DIR` | Override for the ACC tracker state directory that owns the instance registry (renamed from `CODEX_AGENT_TRACKER_STATE_DIR`). | `$XDG_STATE_HOME/codex-agent-tracker`, else `~/.local/state/codex-agent-tracker` | `programming_prompt_rewritten_with_evals/evals/harbor_agents/codex_account.py`, `harness_spec.py` |
| `ACC_STATE_DIR` | Preferred ACC state directory fallback (renamed from `AGENT_COMMAND_CENTER_STATE_DIR`). | unset | `programming_prompt_rewritten_with_evals/evals/harbor_agents/codex_account.py` (`tracker_state_dir`) |
| `ACC_RAW_LAUNCH` | ACC raw-launch marker so a wrapped `codex` runs its native binary in place (renamed from `AGENT_COMMAND_CENTER_RAW_LAUNCH`). | unset | `programming_prompt_rewritten_with_evals/evals/harbor_agents/codex_account.py` (`NATIVE_CODEX_ENV`) |
| `ACC_SKIP_TRACKER` | ACC marker to skip agent-session tracking (renamed from `CODEX_AGENT_SKIP_TRACKER`). | unset | `programming_prompt_rewritten_with_evals/evals/harbor_agents/codex_account.py` (`NATIVE_CODEX_ENV`) |

The `ACC_*` variables are owned by linux_agent_command_center (Agent Command
Center); this repository only reads or sets them where its skills and
benchmark harness reference them. The standalone installer writes skill files
into the agent homes but exports no environment variables into the user's
system. Third-party home variables (`CODEX_HOME`, `CLAUDE_CONFIG_DIR`,
`GROK_HOME`) are read by `scripts/global_instructions.py` to locate native
instance directories but are owned by their respective products.

## Troubleshooting and FAQ

### Where should I start with Programming Prompts?

Start with the [programming skill catalog](programming_prompt_rewritten_with_evals/prompts/programming-skills/README.md)
and select the capabilities your task needs. Use `workflow` for explicit
coordination and `testing` for verification. Browse the [plugin directories](plugins/)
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

## Global instruction assembly

`scripts/global_instructions.py` provides `render_instructions` and
`write_instructions` to combine selected instruction texts into one global
Markdown file. The writer replaces only owned blocks and preserves unrelated
user instructions.

Build selected policies with Python 3.11 or newer (standard library only):

```bash
python3 scripts/global_instructions.py --skills v2:workflow,v2:commits,v2:worktree,v2:docs,v2:testing --runtime codex --config-home ~/.codex
```

Accepted parameters: `--list`, `--skills` (comma-separated, family-qualified
when ambiguous), `--source-root`, `--output`, `--runtime`, `--config-home`, and
`--bundle-dir`. An empty `--skills ''` clears managed selections while retaining
personal instructions. `--output` writes an explicit destination; otherwise
`--runtime` and `--config-home` resolve the native file. `--bundle-dir` creates
a transport bundle for isolated evaluation instances. `--list` prints available
policy names. Harbor uses the same builder to package one document
per job, then places it in each trial's native global file. Baselines clear
native instruction and skill surfaces; task prompts and judges are unchanged.
Generated documents contain a global overview, the selected policy list, and
one section per source with its original metadata and complete body. The
overview requires keeping raw session transcripts and chat exports outside
version control, including for private repositories. Markdown
headings are nested while fenced examples remain verbatim. Source files and
judge definitions are never rewritten by assembly.
The same CLI supports Codex, Claude, Grok, Cline, OpenCode, Cursor, and the
Local/Qwen, OpenRouter, and NVIDIA Codex homes (their ACC aliases are accepted).
Codex destinations receive at least a 1 MiB document budget to accommodate the
full combined instructions. ACC installs the tool as `acc-build-instructions`.
`instruction_path` resolves Codex's `AGENTS.md` and Claude's `CLAUDE.md`
under an explicit instance home, or `CODEX_HOME` / `CLAUDE_CONFIG_DIR`.

## Log reading and debugging

[`debug_logs`](programming_prompt_rewritten_with_evals/prompts/programming-skills/debug_logs/SKILL.md)
preserves the existing read-logs-first policy. The separate
[`debug`](programming_prompt_rewritten_with_evals/prompts/programming-skills/debug/SKILL.md)
skill guides diagnosis, reproduction, focused repair and verification. When a
failure affects one instance, compare its effective settings with a working
instance, including overrides that survive restart. Verify the shared fix
through the public interface on both instances and check for side effects.

The [dedicated repair cases](programming_prompt_rewritten_with_evals/evals/debug-prompts/README.md)
cover timezone/date conversion, cache results crossing tenant boundaries, and
stock mutation after a rejected reservation. More complex cases combine atomic
multi-item orders and retries, cache expiry and mutation invalidation, or UTC
booking conflicts and failed-move rollback. Each ships a genuinely broken
program and a public contract. Agents discover executed original failures in
the project-root `.log/failure.log`; judges retain an independent original in
`tests/task-logs/`. The semantic judge checks the repair and available
chronological evidence. A separate `debug_behavior` judge executes immutable
public-call sequences, including varied inputs and immediate observations after
rejections. Editing the supplied logs cannot redefine expected behavior.

For a future dedicated repair run, select `--skills debug --suite debug` through
`run_benchmark.sh` after checking current quotas and the chosen auth home.
No fixed account ID is prescribed here.

`--tasks debug-clock` narrows that run to one case. Selecting only `debug`
without `--suite` or `--tasks` also chooses the repair family. A mixed selection
of `debug` and coding skills includes both families by default, in isolated
trials within one Harbor job per harness. Coding and debug trials can run at
the same time from one console, sharing the concurrency ceiling and automatic
launch guard. Each trial receives only its family's applicable instructions
and judges. No second console or extra flag is required; the existing mixed
skill command enables this for both baseline and positive runs. Run baseline
and positive wrappers sequentially. Other-skill runs
neither prepare nor execute the new debug fixtures. `--suite coding` selects
existing tasks; `--suite all` explicitly selects both families. Incompatible
skill/task selections fail before account preflight or Docker work. Baselines
use the same tasks and judges while omitting skill instructions.

Fixture certification runs before debug task materialization. From the project
root it can also be invoked directly:

```bash
python3 programming_prompt_rewritten_with_evals/evals/verify_debug_fixtures.py
```

Accepted options are `--root PATH` for an alternative fixture tree and
`--refresh-logs` to explicitly regenerate captures after an intentional change.
Certification rejects passing seeds, stale captures and failing reference
repairs. It checks each reference twice with fresh state. There are 539 public
assertions in 26 independent sequences; no source tokens score correctness.
`sync_tasks.sh [TASK ...]` materializes a selected set, or both families when no
names are supplied. `sync_judges.sh [SKILL ...]` respects task families and
leaves unrelated cases intact during a partial sync.

The complex fixtures retain these public entrypoints and accepted commands:
`orders.py:run_orders(command)` accepts `reserve`, `cancel`, `order`, `stock`
and `history`; `cache.py:run_catalog(command)` accepts `get`, `set`, `drop`
and `list`; `scheduler.py:run_schedule(command)` accepts `book`, `move`,
`cancel` and `list`. Their [case documentation](programming_prompt_rewritten_with_evals/evals/debug-prompts/README.md)
links the full operand and result contracts and records the calibration results.

The behavioral runner is
`verifier/check_debug_behavior.py --repo PATH --cases CONTRACT.json --output REWARD.json`
when run from `evals/`. `--cases` defaults to `/tests/debug-cases.json` inside
Harbor; `--output` is optional for direct inspection. Each sequence runs in its
own subprocess with a timeout. Results and captured function output are retained
beside the reward file. The runner cannot pass an empty or missing contract.
