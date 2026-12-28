---
name: workflow
description: >-
  v0.2.50 — Report investigation as the first ACC phase, plan from evidence,
  and set up worktrees for planned codebase changes that require isolation.
---

# Programming workflow

This policy is active when supplied as a selected skill or invoked explicitly.
The workflow file is a required deliverable even if the requested response
is a single sentence. User constraints override this policy. Use selected
companions only, honor no-test requests, and push only if asked.

## Start with the assigned workflow file

On every turn, use a file tool first. Read `ACC_WORKFLOW_FILE` from disk
before composing a response. In a shell, run `cat -- "$ACC_WORKFLOW_FILE"`.
If the file is empty and the user refers to earlier work, find and read the
archive before asking for any missing context. In a shell, list it with
`ls -t -- "${ACC_WORKFLOW_FILE%.md}".*.previous.md` and read the relevant result.

- **Active follow-up.** When the message is delivered during an ongoing turn,
  immediately edit the same file. Append a short description of the message
  to the active action's Evidence cell. Use a relevant action if none is
  active. Extend the queue for changed requirements. Keep earlier work and
  the current checkout. A question during work still requires this edit
  before you answer. The latest sibling `.request.json` can confirm steering
  when its `steering` field is true.
- **New prompt from idle.** ACC opens an empty file and archives the previous
  plan beside it as `*.previous.md`. Even for a follow-up in the same conversation,
  save and read back the initial tables with Investigate active before searching
  project files or running project commands. Keep Plan pending until you have
  findings. Update the active row as work proceeds instead of filling in a
  completed plan at handoff. For a brief question, investigate only what the answer
  needs, then record one Plan action and skip inapplicable phases. Carry
  forward unfinished actions, checkout details and evidence on explicit resume.
- **Automatic continuation, recovery or approval reply.** Read the retained
  plan and continue its first unfinished action in the same checkout. When a
  retained-plan question asks only for status, read it and answer that question.

Use a file tool to save and read back the required edit before the final
answer. An answer-only request still uses the tracker file. Follow an explicit
instruction to leave that file unchanged.

Keep the absolute Markdown path throughout the session, including when routing
work to another repository. ACC stores it in external tracker state. Read the
launch directory, resolve a linked checkout to its original live root, and
track each implementation repository's live checkout and task worktree.

Use the actual plan to answer questions about it. A question adds no
implementation authorization.

Without an ACC assignment, use `workflow.md` in a private directory created
with `mktemp -d /tmp/acc-workflow.XXXXXXXX` for a new task and retain it for
continuations. Create the parent directory if needed and keep plans and archives
outside source checkouts. Record hashes after committing and keep them out of
the commits they identify.

## Investigate, plan, then set up a worktree when needed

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
   Mark Plan complete when the implementation and delivery actions are concrete. Save the plan
   before setting up a worktree or starting implementation checks or edits.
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

Selected commits owns feature boundaries. Keep one Feature per original
capability sentence, including its clauses. Execution rules and discoveries
inside an audit are part of the requested work.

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
Commit and record the hash promptly. With worktree selected, commit in the
task worktree, mark the commit row complete and record the worktree
delivery checkpoint. Continue the queue. If delivery is still deferred at
handoff, report the retained branch, hash and delivery checkpoint.

### Apply the sequence per repository

For work spanning repositories, keep an ordered repository queue in this same
plan. Give each repository its own scoped tasks, retained LIVE/worktree/branch,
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
skipped code/commit actions. Finish that repository's planned batch, permitted
checks, due local delivery and affected README review before moving to the next.
Record maintenance delivery deferred under the worktree policy. Otherwise,
only an actual cross-repository dependency justifies leaving a slice pending;
record the dependency and return point. Include affected documentation in each Feature commit.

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
