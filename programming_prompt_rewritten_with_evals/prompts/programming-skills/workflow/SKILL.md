---
name: workflow
description: >-
  v0.2.67 — Investigate first, plan from evidence, run independent features in
  parallel subagents, and record separate worktree, checks, code,
  testing, documentation, commit and resolver rows for each feature and maintenance task in ACC, with a debug
  loop until the tests pass.
---

# Programming workflow

This policy is active when supplied as a selected skill or invoked explicitly.
The workflow file is a required deliverable even if the requested response
is a single sentence. User constraints override this policy. Use selected
companions only, honor no-test requests, and push only if asked.

When `codebase-port` is selected, automatically apply it to cross-language
codebase or module ports before planning. Its single Feature and deferred
testing and delivery rules take precedence throughout this workflow.

## Start with the assigned workflow file

Only the parent writes `ACC_WORKFLOW_FILE`. Even when a subagent inherits the
`$ACC_WORKFLOW_FILE` environment variable, it must never edit or redirect to
`$ACC_WORKFLOW_FILE`; it creates and writes only to the literal plan path its
parent assigned. See [When work is delegated](#when-work-is-delegated).

Include `## Agent models` in the initial plan and preserve it on updates.
Use one plain bullet per agent, for example `- A1 | Astra | medium` or
`- S1 | Luna | low`. Record the current model family without release numbers
and the actual effort from the session or confirmed launch. Use `unknown`
for an unreported value. Never guess from a task or copy the example defaults.

On every turn, use a file tool first. Read `ACC_WORKFLOW_FILE` from disk
before composing a response. In a shell, run `cat -- "$ACC_WORKFLOW_FILE"`.
If the file is empty and the user refers to earlier work, find and read the
archive before asking for any missing context. In a shell, list it with
`ls -t -- "${ACC_WORKFLOW_FILE%.md}".*.previous.md` and read the relevant result.

- **Active follow-up.** On receipt, reread the same plan. Briefly summarize the message
  in the active or relevant row's Evidence and reconcile scope below before
  continuing or answering, even while waiting for a command. Keep the checkout
  and earlier work. A sibling `.request.json` with `steering` true confirms
  active delivery. A user need not say "new task" or request a plan update.
- **New prompt from idle.** ACC opens an empty file and archives the previous
  plan beside it as `*.previous.md`. Even for a follow-up in the same conversation,
  save and read back the initial tables with Investigate active before searching
  project files or running project commands. Keep Plan pending until you have
  findings. Update the active row as work proceeds instead of filling in a
  completed plan at handoff. For a brief question, investigate only what the answer
  needs, then record one Plan action and skip inapplicable phases. Carry
  forward unfinished actions, checkout details and evidence on explicit resume.
- **Automatic continuation, recovery or approval reply.** Read the retained
  plan, reconcile new instructions and resume in the same checkout. When a
  retained-plan question asks only for status, read it and answer that question.

Use a file tool to save and read back the required edit before the final
answer. An answer-only request still uses the tracker file. Follow an explicit
instruction to leave that file unchanged.

Keep the absolute Markdown path throughout the session, including when routing
work to another repository. ACC stores it in external tracker state. Read the
launch directory, resolve a linked checkout to its original live root, and
track each implementation repository's live checkout and Feature worktrees.

Without an ACC assignment, use `workflow.md` in a private directory created
with `mktemp -d /tmp/acc-workflow.XXXXXXXX` for a new task and retain it for
continuations. Create the parent directory if needed and keep plans and archives
outside source checkouts. Record hashes after committing and keep them out of
the commits they identify.

## Reconcile scope on every user message

Read the user's words before grouping work by component. Name each requested
action and its observable result. Give each capability sentence its own
Feature. In informal text, separate independent actions even when joined by
"and" or sharing a window, shortcut handler or file. If a user could use
one requested action while another is still missing, plan them separately.
Keep the forms, cases and options of one capability together. Setup, execution
rules and findings within one repair add no Features.

Compare those actions with the saved queue, including on resume. Apply each
change once.

- Give every added capability or requested revision of committed or delivered
  behavior a fresh Feature key. Insert its complete group in the queue. Do this immediately in an active plan, even during
  investigation. Fill in targets as you learn them. A fresh idle assignment
  uses the normal investigation and planning sequence for the new work.
  An Evidence note, reused completed key or lone 3.2 row is insufficient.
- A clarification or replacement of an unfinished requirement updates its
  existing group. Reopen affected checks or implementation if invalidated.
  Mark cancelled pending work skipped with the reason. Preserve prior
  evidence, hashes and unrelated progress. A question, new evidence about
  the same defect or a plain continuation adds no implementation scope.
- Keep unaffected work in progress. For added work, reopen any required
  skipped setup and return completed or skipped Write code to pending or in_progress.
  Include the affected docs in each added cycle. Keep at most one microstep active per plan.

Save and read back changed rows and outer statuses before resuming the first
unfinished action. Before each commit and final reply, check the latest user
messages against the queue again. Keep new Features out of the current commit.

## Investigate, plan, then set up a worktree per Feature

1. **Investigate.** At the start of a new task, save the tables below with
   Investigate active so ACC can show this phase. Keep Plan pending while you
   investigate in the launch directory and relevant existing checkouts. Read project guidance,
   inspect the relevant files, callers, logs or current state, and determine
   which repository owns any change. Gather enough evidence to decide whether
   the request needs codebase edits before drafting or marking Plan in progress.
   Record the investigation action and observations in Investigate microsteps.
   Mark Investigate complete before starting Plan.
2. **Plan.** Save and read back a scoped plan based on the investigation. Name
   the owners, findings, intended edit targets and evidence needed to finish.
   Save the whole known queue before worktree setup, checks or edits.
   Match each requested action and maintenance task to its own 3.2 row.
   Write the action and target in that row. If independent actions point to
   the same row, split the group before marking Plan complete.
   Then decide which Features are independent. Features are independent when none
   needs another's result, they change different files and shared interfaces, and
   each can be tested and delivered alone. Record the independent groups, and the
   order of interlinked Features, in a Plan row. Give independent groups to
   subagents as described in
   [Run independent Features in parallel](#run-independent-features-in-parallel).
3. **Worktree (`3.0`).** Each Feature group starts by creating and verifying its own
   editing checkout under the selected worktree policy. Create it when that Feature
   starts, so a later Feature begins from the delivered earlier work. Reuse an
   explicitly assigned or retained checkout and name it in Evidence. A maintenance
   task may name the worktree of the Feature it belongs to. Mark `3.0` skipped with
   the reason when worktree is unselected, there is no Git repository, or the user
   asked to use the current checkout.

Use this sequence whenever workflow is selected. Apply generic launch reminders
about creating a checkout or filling the workflow tables at the corresponding
step above. Continue retained work from its first unfinished action.

### Run independent Features in parallel

This policy is the user's standing request to use subagents for independent
Features, so do not ask again. It applies to Features in different repositories
and to independent Features inside one repository.

- Start one subagent per independent Feature, or per group of interlinked
  Features. There is no limit on their number: launch every group that is ready
  at once, so a request covering 27 repositories starts 27 subagents. Do not split
  ready groups into waves. If the tool refuses more, start the rest as slots free up.
- Cover every repository the request names. Leave one out only for a reason found
  during Investigate, and tell the user which and why.
- When many subagents build or test at once, limit the heavy commands instead of
  the subagents: tell each to use few build jobs and check free disk space first.
- Keep interlinked Features with one owner, in dependency order. If several
  Features need the same new interface or file format, finish and deliver that
  part first, then run the rest in parallel.
- Work without subagents when there is only one group, when an edit is smaller
  than the prompt needed to explain it, or when the user or the tools do not
  allow subagents. Record the reason in the Plan row.
- Give each subagent its own worktree and branch, the user's exact request for its
  Features, the relevant findings and files, and the required checks. It commits
  there and does not merge, install, reload or start more subagents.
- The parent runs each Resolver and installs or reloads once for the verified batch.

### Choose a model before spawning

The orchestrator (A1) keeps the current session model. For each independent
assignment, first restrict the live catalog to the **newest available generation**
of the provider. Within it choose the cheapest capable worker for the whole
job. Resolve the newest release and verify aliases before launch. Skip older
families even if listed below. Respect explicit user settings. Use low effort
where supported except for Google's task-based tiers below.

| Harness and tool | Simple edit or lookup | Scoped implementation | Complex independent Feature |
| --- | --- | --- | --- |
| Codex (`ca`) · `spawn_agent` | Luna | Sol | Astra |
| Claude Code (`cca`) · `Agent` | Haiku | Sonnet | Opus |
| Google Antigravity (`aa`) · `invoke_subagent` | Neon low | Neon medium | Neon high or xhigh |
| Mistral Vibe (`va`) · `task` | Mistral Nano | Mistral Flash | Mistral Large |
| OpenCode (`oca`) · `task` | Local lightweight model or DeepSeek Flash | Configured coding model | Strongest suitable reasoning model |

- **Simple** — set a supplied config value, insert README rows or locate callers.
  On Codex pass the resolved Luna ID as `model`, `reasoning_effort="low"`
  and `fork_turns="none"`. Give a short brief with files and checks. Do a
  single obvious insertion locally if explaining it costs more than the edit.
- **Scoped** — implement an agreed option and its validation tests. For example,
  use Neon medium for a new configuration option with validation and tests.
- **Complex** — assign an independent cross-module migration with a clear
  contract to a strong worker. Keep shared design, security decisions,
  uncertain diagnoses and final integration with A1.

For Google, keep Neon throughout. Use high for a cross-module migration and
xhigh for the hardest interdependent reasoning. Match `agy models` with the
selectors exposed by `invoke_subagent`. Pass the exact Neon tier ID in `Model`
when supported. Never substitute generic Pro, Flash or default selectors.
If the requested Neon tier cannot be selected, keep the work on a confirmed
current-generation Neon parent or report the limitation. Verify the worker
in the agent details and record the actual family and effort in both plans.

Use only exposed tool fields. For Vibe and OpenCode select a registered
subagent with the model, effort and permissions needed. Use `explore` only
for reads. Allow `opencode/*-free` only for verified public repositories.
Outside Google, choose a current-generation equivalent if needed or work on A1. Review the diff and checks. Take over after one failed
cheap attempt. When selected, `cheap-model-delegation` also applies to small
subtasks within a Feature.

### When work is delegated

The parent and every subagent each keep their own plan. ACC reads the subagent
plans beside the parent's file and shows every subagent's steps live.

**Parent, before launching.** Finish Investigate and Plan for the delegated scope,
then mark the phase of the delegated work `in_progress`. Features whose deliverable
is documentation, such as README rewrites, belong in Write documentation. Other
edits belong in Write code, even when the request calls them an audit.
Save separate `3.0` to `3.6` rows
for each delegated Feature or maintenance task, using a `repository/feature` key.
ACC labels the parent A1. Keep its active row on the exact step you are
doing, including planning and integration. While only workers are busy,
leave the parent microsteps pending or finished. Assign each worker a stable
number in launch order (S1, S2, ...). Use it in the filename, for example
`S1-export.md`. Keep that path across retries and resumes. Each worker marks
only its current step in_progress and clears it when done.

Add each worker to the parent roster on launch. Fill in its ID, model and
effort in the brief below. The worker reports its own effective settings in
its assigned file. Update the same bullet on model changes, retries and
fallbacks. Reconcile the parent roster with worker reports and keep finished
entries for review. Active microsteps determine which workers ACC shows.

Give no two running subagents the same key. Paste this block in every
subagent's prompt with the literal absolute subagent plan path and keys filled
in—never pass `$ACC_WORKFLOW_FILE`, any shell variable, or a shared brief with
`S<number>` placeholders. For documentation Features, write
`Write documentation` in the block's Phase cells:

```text
Your plan file: <ACC_WORKFLOW_FILE without .md>.agents/S<number>-<short-task-name>.md
Your Feature keys: <repository/feature>, ...
Create the parent directory and this file before other work. Write only to the
path above; never edit or redirect to $ACC_WORKFLOW_FILE (that is the parent's
workflow file). Use this format, with seven rows for every Feature key. If the
3.3 tests fail, make 3.4 `Debug`, add 3.5 code, 3.6 tests, 3.7 docs, 3.8 commit and 3.9 resolver, and repeat
until the tests pass. Never commit failing work. Keep your own model line
current and tell the parent if the harness changes your model or effort.

## Agent models
- <worker ID> | <model family> | <effort>

## Microsteps
| Step | Phase | Feature | Stage | Action | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Write code | app/export | 3.0 | Create the export worktree | in_progress | - |
| 2 | Write code | app/export | 3.1 | Inspect code and run baseline checks | pending | - |
| 3 | Write code | app/export | 3.2 | Implement export in export.py | pending | - |
| 4 | Write code | app/export | 3.3 | Test export and related behavior | pending | - |
| 5 | Write code | app/export | 3.4 | Docs for export in README.md | pending | - |
| 6 | Write code | app/export | 3.5 | Commit export | pending | - |
| 7 | Write code | app/export | 3.6 | Resolver for export | skipped | Parent integrates and tests |

## Edited worktrees
- `/absolute/worktree/root` | app/export

Save the file each time a step starts or finishes, before you continue. Keep one
row in_progress while working. Write the real result or commit hash in Evidence.
If a step does not apply, mark it skipped with the reason. List a worktree
and its Feature key after your first edit in it. Before your final report, leave no row pending or in_progress.
```

**Parent, while subagents run.** Do not copy their progress into the parent plan;
their rows replace the parent's rows for the same key on screen. When the scope
changes, update the parent queue, message the affected subagent with the new keys
and have it add seven rows for each. Give a subagent that is already running
without a plan file this same block by message.

A completion notice or subagent message continues the current plan. Never start a
new plan for one. Read the subagent's plan file, check its result against the latest
request, then copy its finished rows, evidence and verified hashes into the
matching parent groups, preserving Step uniqueness. Keep each parent Resolver
pending until the branch is ready. Start Resolver in the parent under the
original key. ACC then shows the parent group, preserving the worker file
for review. If a subagent stops early, mark its unfinished
rows `skipped` with the reason, or assign its plan file to a replacement.

### Schedule pre-existing policy gaps as Write code tasks

When inspection finds an independently fixable gap in an active policy within
the task's scope, add a named **Write code** maintenance task immediately. For
example, record missing function comments or console diagnostics in existing
code. Put it ahead of the affected Feature's pending implementation and
complete it at the earliest safe point, normally before the Feature's checks
and edits. If discovered during implementation, preserve in-progress changes
and separate the maintenance before committing the Feature.

Give each coherent maintenance task its own 3.0-3.6 rows with a unique
maintenance key and the affected files. Record the direct review or applicable
local checks, then record the maintenance commit hash in its commit row. Keep each
maintenance task in its own commit, including when the changes share a file
with the Feature. Related gaps may be handled in one maintenance task. Keep
policy compliance for newly authored code and updates required by the new
behavior in the Feature's own commit. Limit inspection and maintenance to the
authorized scope.

For comment-only or diagnostic-only maintenance that preserves application
behavior, review the diff directly. Run project-required checks when allowed.
Commit and record the hash promptly. With worktree selected, commit in its
worktree, mark the commit row complete and record the worktree
delivery checkpoint. Continue the queue. If delivery is still deferred at
handoff, report the retained branch, hash and delivery checkpoint.

### Apply the sequence per repository

For work spanning repositories, keep an ordered repository queue in this same
plan. Give each repository its own scoped tasks, retained LIVE and Feature worktrees/branches,
review inventory, checks or exceptions, delivery and documentation status. Use a
`repository/feature` key for its 3.0-3.6 slice, using the actual repository
name and retaining the original capability sentence; routing does not invent
new user capabilities. In each 3.2 Action, name the files or components the
feature will edit. Keep those targets in the Action after completion and update
them if the delivered scope differs. Qualify documentation Actions with the
repository and affected document paths when the plan spans repositories.
Never put the entire repository queue inside one active code/checks row. A task
explicitly limited to one repository stays there; record an outside dependency
without expanding the requested scope.

For each repository, investigate its actual files and callers, then record
findings and concrete execution actions before establishing an editing checkout.
End investigation when the named inventory has evidence and
findings are classified as repair, retain with reason, or unresolved with the
specific missing evidence. A no-change review can finish with evidence and
skipped code/commit actions. Finish that repository's batch, permitted
checks, due delivery and README review before moving to the next, unless the
repositories are independent and run in parallel subagents. Keep Feature order within each
repository. Record deferred maintenance delivery and any actual dependency
with its return point. Include documentation in the affected Feature commit.

For single-repository cleanup, investigate the current files and public forms,
then save the proposed repair batch and completion evidence before implementation.
For a large audit, use the discovered inventory to define named subsystems and
review checkpoints.
Batch related findings; do not create a delivery cycle per omission. Independent
subsystems may have separate delivery checkpoints within the original Feature.

After at most 15 minutes of active investigation or implementation without a
completed planned action, checkpoint: record evidence, remaining paths and the
next concrete action; split an oversized action along repository or subsystem
boundaries before continuing. Record a live long-running command separately;
waiting is not implementation progress. Elapsed time triggers replanning, not
abandoning scope or claiming success. Reflect actual completed checks, code and
delivery in their rows promptly, even while the broader audit remains open.

Track reviewed and remaining inventory once. Reopen reviewed items only for a
changed dependency, failed check or new evidence. Finish the full requested
queue; bounded batches must not silently discard unresolved or remaining work.

Keep ACC's three Tasks rows in this order. Start a fresh task with the initial
statuses below and put its actual actions in Microsteps. Keep the assigned
file and existing progress when resuming an earlier task.

```markdown
# Workflow

## Goal
Requested outcome and public interface.

## Enabled skills
Selected companions, or none.

## Agent models
- A1 | <model family> | <effort>

## Tasks
| Order | Task | Status | Details |
| --- | --- | --- | --- |
| 1 | Investigate | in_progress | Read-only discovery for this task. |
| 2 | Plan | pending | Findings, Features, affected files and completion evidence. |
| 3 | Write code | pending | Complete requested feature cycles, each in its own worktree. |

## Microsteps
| Step | Phase | Feature | Stage | Action | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Investigate | - | - | Name the read-only discovery action. | in_progress | Record observed findings. |
```

Keep four columns. Add a fourth Tasks row `Write documentation` only for
independently requested documentation Features. Preserve retained plans and
their progress, including earlier closing README rows. A retained plan with a separate
Establish worktree row keeps its format, with each group starting at 3.1. Microsteps has seven columns
and unique positive Step numbers. Use `pending`, `in_progress`, `complete` or
`skipped`, with at most one active microstep. Outside Feature groups, use `-` for
Feature and Stage. Keep each row on one line and escape literal pipes.

Keep one Write code row in Tasks. In Microsteps, repeat this group for each
Feature and maintenance task, using a distinct descriptive key per group.
When the requested deliverable is documentation, use Write documentation as the
Phase of its group. If every Feature is documentation, mark Write code skipped.
Use fresh Step numbers, name the actual checks, files and delivery in Action,
and record observed results in Evidence.

```markdown
| 4 | Write code | export | 3.0 | Create the export worktree | pending | - |
| 5 | Write code | export | 3.1 | Check export through the CLI | pending | - |
| 6 | Write code | export | 3.2 | Implement export in export.py | pending | - |
| 7 | Write code | export | 3.3 | Test export and related behavior | pending | - |
| 8 | Write code | export | 3.4 | Docs for export in README.md and affected guides | pending | - |
| 9 | Write code | export | 3.5 | Commit export | pending | - |
| 10 | Write code | export | 3.6 | Resolver for export and final tests | pending | - |
```

For each new key, advance Step and repeat the seven consecutive rows above.
The Stage cell must contain only `3.0`, `3.1`, `3.2` and so on in that order. Put
words like "Checks" in Action. ACC drops rows with labels in Stage. Keep skipped
stages with reasons. On every plan update, read back the affected groups.
Check seven cells per row, exact Stage values, and a distinct group for
each independent user action. Repair gaps in place and preserve evidence.

## Complete each feature

- **Worktree** (`3.0`) — create this Feature's worktree and branch, verify them, and
  record the path in Evidence. After the first edit there, list it under
  `## Edited worktrees` as ``- `/absolute/worktree/root` | feature key``. ACC shows
  that key beside the worktree in the review window.
- **Checks** (`3.1`) — inspect existing coverage and save/run the current Feature's
  missing public checks before application edits. Record the actual baseline;
  a correct-path missing entrypoint/import is valid for creation. Existing
  checks may protect a refactor. Static content and project test prohibitions
  use direct review. Explicit no-test instructions skip execution. Record the
  exception rather than inventing a passing result.
- **Code** (`3.2`) — implement this Feature and necessary integrations, including its
  collected audit findings. Use focused checks while editing, then inspect the
  actual diff. Later requested capabilities remain deferred to their own cycles.
- **Testing** (`3.3`) — run the cumulative relevant checks on the finished code and
  record the command and result. Reserve the final integration run for Resolver. When 3.1 used direct review or tests are not allowed, review the diff
  here instead and record that. If everything passes, go to Docs.
- **Docs** (`3.4`) — as the last step before each commit, update and verify
  the root README and every affected guide in this Feature's checkout. Name
  the files in Action and record the result. Follow selected docs guidance.
  Record why accurate docs need no edit or why docs are skipped. Repeat
  affected checks if documentation changes executable examples or behavior.
- **Commit** (`3.5`, shifted by repairs) — after passing checks or documented
  exceptions and the Docs step, stage this Feature's code, checks and docs together,
  excluding the plan, and
  create a conventional commit. Confirm HEAD advanced and record its actual hash.
  Leave delivery to Resolver. No Git or a user
  no-commit instruction skips this step with its reason. Related findings need
  no extra commit boundary; a later discovered defect may justify a repair commit.

- **Resolver** (`3.6`, shifted by repairs) — end every Feature with this row
  under its own key. The parent reviews the committed changes and integrates
  all participating modules. Merge ready branches one at a time into the
  appropriate repository, resolving conflicts in code, tests and docs without
  losing either side's intended behavior or unrelated edits. Respect the
  selected delivery checkpoint and record any deferred maintenance.
  Run the relevant suite one final time on the integrated result, even after
  a clean merge or a single-module change. When two or more modules changed,
  test each and their interaction together. For separate repositories combine
  the resulting versions for integration tests, keeping Git histories separate.
  Without a permitted merge, test the assembled working state and explain why.
  Honor no-test and direct-review exceptions. Record branches, conflict decisions,
  commands and outcomes. Only after successful resolution and verification
  finish due delivery, apply changed consumers and advance to dependent work.

### When Testing or Resolver fails

Keep every attempt in the failed Feature's existing teal Write code block.
Keep its key and phase, all earlier results and hashes. Continue the numeric
Stage sequence without restarting at 3.0. Begin each Docs, Debug and Resolver
Action with that word so ACC can distinguish attempts.

**Before commit.** Mark the Testing row `complete` with the failure in Evidence. Insert Debug, Code and Testing before the pending Docs, Commit and Resolver rows.
Renumber later stages in this group and subsequent Steps:

```markdown
| 7 | Write code | export | 3.3 | Test export and related behavior | complete | 1 failed: empty export writes no header |
| 8 | Write code | export | 3.4 | Debug the missing header | in_progress | - |
| 9 | Write code | export | 3.5 | Repair the header in export.py | pending | - |
| 10 | Write code | export | 3.6 | Test export again | pending | - |
| 11 | Write code | export | 3.7 | Docs for export in README.md | pending | - |
| 12 | Write code | export | 3.8 | Commit export | pending | - |
| 13 | Write code | export | 3.9 | Resolver for export and final tests | pending | - |
```

- **Debug** — read the failure, reproduce it and record the cause before editing.
- **Code** — repair that cause.
- **Testing** — rerun the failed checks and the relevant suite.

Repeat the insertion for every failed pre-commit test. Never commit known
failing work or weaken checks.

**After commit.** If integration or a final test fails, mark that Resolver
attempt `complete` with the failure in Evidence. Keep the Feature open and
pause delivery and dependent work. Append these six rows under the same key
immediately after the failed Resolver, shifting later Step numbers:

```markdown
| 11 | Write code | export | 3.7 | Debug the combined export failure | in_progress | - |
| 12 | Write code | export | 3.8 | Repair export.py against the merged version | pending | - |
| 13 | Write code | export | 3.9 | Test export again | pending | - |
| 14 | Write code | export | 3.10 | Docs for the repair in README.md | pending | - |
| 15 | Write code | export | 3.11 | Commit the repair | pending | - |
| 16 | Write code | export | 3.12 | Resolver to integrate and retest both modules | pending | - |
```

This example follows a failed 3.6. Use the actual next numbers. Diagnose on
the combined state and extend the responsible Feature, reopening it if needed.
If several modules need fixes, extend each affected group and bring their
repairs together for the final run. Keep unrelated work intact. Apply the
pre-commit loop to repair tests, then repeat Resolver on the entire integrated
result. Repeat on every failure until it passes. Record proven unrelated
baseline failures separately. For a genuine external blocker preserve completed
rows, explain any skipped work and report what remains unverified.

Update the responsible row at meaningful stage transitions and read back the
changed cells. Keep investigations, findings and command results inside that
row's evidence or inventory; extend the group on Testing or Resolver failure, not each discovery,
command or automatic continuation. Read only the active rows and relevant inventory
when updating a large plan; avoid repeatedly dumping its full history.

## Handoff

Close Write code only after all its cycles finish. Verify each delivered
Feature includes its affected docs. No separate closing README phase or commit.
Before handoff reconcile the current scope, inventory, delivered files, actual
hashes and all applicable rows. State verification limits.
