---
name: workflow
description: >-
  v0.2.57 — Investigate first, plan from evidence, run independent features in
  parallel subagents, and record separate worktree, checks, code,
  testing and commit rows for each feature and maintenance task in ACC, with a debug
  loop until the tests pass.
---

# Programming workflow

This policy is active when supplied as a selected skill or invoked explicitly.
The workflow file is a required deliverable even if the requested response
is a single sentence. User constraints override this policy. Use selected
companions only, honor no-test requests, and push only if asked.

## Start with the assigned workflow file

Only the parent writes `ACC_WORKFLOW_FILE`. A subagent never edits that file,
even when it inherits the path. It creates and maintains the separate plan file
its parent assigned; see [When work is delegated](#when-work-is-delegated).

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
  behavior a fresh Feature key. Insert its complete group before remaining
  final documentation. Do this immediately in an active plan, even during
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
  If already documenting or handing off, pause documentation, finish the
  added cycles, then revisit affected docs. Keep completed documentation
  history and schedule fresh actions where needed. Keep one microstep active.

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
- The parent reviews each finished branch, merges them into the live branch one at
  a time, reruns the affected checks after each merge, and then installs or reloads
  once for the batch.

### When work is delegated

The parent and every subagent each keep their own plan. ACC reads the subagent
plans beside the parent's file and shows every subagent's steps live.

**Parent, before launching.** Finish Investigate and Plan for the delegated scope,
then mark the phase of the delegated work `in_progress`. Features whose deliverable
is documentation, such as README rewrites, belong in Write documentation. Other
edits belong in Write code, even when the request calls them an audit.
Save separate `3.0` to `3.4` rows
for each delegated Feature or maintenance task, using a `repository/feature` key.
Give no two running subagents the same key. Put this block in every subagent's
prompt with the absolute path and keys filled in. For documentation Features,
write `Write documentation` in the block's Phase cells. Do not pass a shell variable:

```text
Your plan file: <ACC_WORKFLOW_FILE without .md>.agents/<short-task-name>.md
Your Feature keys: <repository/feature>, ...
Create the parent directory and this file before other work. Never edit the
parent's workflow file. Use this format, with five rows for every Feature key. If the
3.3 tests fail, make 3.4 `Debug`, add 3.5 code, 3.6 tests and 3.7 commit, and repeat
until the tests pass. Never commit failing work:

## Microsteps
| Step | Phase | Feature | Stage | Action | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Write code | app/export | 3.0 | Create the export worktree | in_progress | - |
| 2 | Write code | app/export | 3.1 | Inspect code and run baseline checks | pending | - |
| 3 | Write code | app/export | 3.2 | Implement export in export.py | pending | - |
| 4 | Write code | app/export | 3.3 | Test export and related behavior | pending | - |
| 5 | Write code | app/export | 3.4 | Commit export | pending | - |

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
and have it add five rows for each. Give a subagent that is already running
without a plan file this same block by message.

A completion notice or subagent message continues the current plan. Never start a
new plan for one. Read the subagent's plan file, check its result against the latest
request, then record the verified hashes and delivery in the parent's matching rows.
Keep review and merge work in separate parent rows under a `repository/merge` key,
so the subagent's rows do not hide it. If a subagent stops early, mark its unfinished
rows `skipped` with the reason, or assign its plan file to a replacement.

### Schedule pre-existing policy gaps as Write code tasks

When inspection finds an independently fixable gap in an active policy within
the task's scope, add a named **Write code** maintenance task immediately. For
example, record missing function comments or console diagnostics in existing
code. Put it ahead of the affected Feature's pending implementation and
complete it at the earliest safe point, normally before the Feature's checks
and edits. If discovered during implementation, preserve in-progress changes
and separate the maintenance before committing the Feature.

Give each coherent maintenance task its own 3.0-3.4 rows with a unique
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
`repository/feature` key for its 3.0-3.4 slice, using the actual repository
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
with its return point. Final documentation commits still follow
the selected docs policy.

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

Keep ACC's four Tasks rows in this order. Start a fresh task with the initial
statuses below and put its actual actions in Microsteps. Keep the assigned
file and existing progress when resuming an earlier task.

```markdown
# Workflow

## Goal
Requested outcome and public interface.

## Enabled skills
Selected companions, or none.

## Tasks
| Order | Task | Status | Details |
| --- | --- | --- | --- |
| 1 | Investigate | in_progress | Read-only discovery for this task. |
| 2 | Plan | pending | Findings, Features, affected files and completion evidence. |
| 3 | Write code | pending | Complete requested feature cycles, each in its own worktree. |
| 4 | Write documentation | pending | Selected docs, otherwise skipped. |

## Microsteps
| Step | Phase | Feature | Stage | Action | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Investigate | - | - | Name the read-only discovery action. | in_progress | Record observed findings. |
```

Keep exactly four Tasks rows and four columns. A retained plan with a separate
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
| 8 | Write code | export | 3.4 | Commit and deliver export | pending | - |
```

For each new key, advance Step and repeat the five consecutive rows above.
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
  record the command and result. Do not repeat a passing suite on an unchanged
  candidate. When 3.1 used direct review or tests are not allowed, review the diff
  here instead and record that. If everything passes, go to Commit.
- **Commit** (`3.4`, or the last row after a debug loop) — only after the latest
  Testing row passed, stage this Feature's code and checks, excluding the plan, and
  create a conventional commit. Confirm HEAD advanced and record its actual hash.
  Complete any due worktree delivery before the next Feature. No Git or a user
  no-commit instruction skips this step with its reason. Related findings need
  no extra commit boundary; a later discovered defect may justify a repair commit.

### When testing fails

Mark the Testing row `complete` with the failure in Evidence. Replace the pending
commit row with a debug row, add three rows after it and renumber later pending Steps:

```markdown
| 7 | Write code | export | 3.3 | Test export and related behavior | complete | 1 failed: empty export writes no header |
| 8 | Write code | export | 3.4 | Debug the missing header | in_progress | - |
| 9 | Write code | export | 3.5 | Repair the header in export.py | pending | - |
| 10 | Write code | export | 3.6 | Test export again | pending | - |
| 11 | Write code | export | 3.7 | Commit and deliver export | pending | - |
```

- **Debug** — read the failure, reproduce it and record the cause before editing.
- **Code** — repair that cause.
- **Testing** — rerun the failed checks and the relevant suite.

If testing fails again, the pending commit row becomes the next debug row: 3.7 debug,
3.8 code, 3.9 testing, 3.10 commit. Repeat until testing passes. Never commit failing
work or weaken a check to pass. A failure that also occurs without your change is not
yours to loop on: record that evidence and continue. If something outside your control
blocks the repair, mark the commit row `skipped` with the reason and report it.

Update the responsible row at meaningful stage transitions and read back the
changed cells. Keep investigations, findings and command results inside that
row's evidence or inventory; only a failed Testing row adds rows, not each discovery,
command or automatic continuation. Read only the active rows and relevant inventory
when updating a large plan; avoid repeatedly dumping its full history.

## Documentation and handoff

Plan two documentation microsteps from the start: **Write and verify
documentation** names the root README and public interface; **Commit
documentation** records its hash and selected delivery. Use `-` for Feature/Stage.
Keep the commit row pending while writing. If docs is unselected skip both rows;
no Git or a user no-commit instruction skips only its commit with the reason.

After all requested Feature cycles finish, mark Write code complete, then update
the README if needed. Existing accurate documentation needs no cosmetic edit or
empty commit. Record that inspection and skip a needless docs commit. Before
handoff reconcile the current scope, inventory, delivered files, actual hashes
and all applicable rows. State verification limits. Complete the task when this
evidence proves the requested result; do not manufacture new work to keep auditing.
