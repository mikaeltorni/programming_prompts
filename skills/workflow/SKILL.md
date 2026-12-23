---
name: workflow
description: >-
  v0.2.47 — Report investigation as the first ACC phase, plan from evidence,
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
3. **Establish worktree.** If the plan calls for codebase edits and the selected
   worktree policy applies, create and verify the editing checkout now. Reuse an
   explicitly assigned or retained checkout. Mark this step skipped for
   read-only work, answers, and work that requires no codebase edits. Follow an
   explicit user instruction to use the current checkout.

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

Give each coherent maintenance task its own 3.1-3.4 rows with a unique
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
`repository/feature` key for its 3.1-3.4 slice, using the actual repository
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
record the dependency and return point. Final documentation commits still follow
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

Keep ACC's five Tasks rows in this order. Start a fresh task with the initial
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
| 3 | Establish worktree | pending | After Plan, verify the editing checkout or record why it is skipped. |
| 4 | Write code | pending | Complete requested feature cycles. |
| 5 | Write documentation | pending | Selected docs, otherwise skipped. |

## Microsteps
| Step | Phase | Feature | Stage | Action | Status | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Investigate | - | - | Name the read-only discovery action. | in_progress | Record observed findings. |
```

Tasks has exactly those five rows and four columns. Microsteps has those seven columns,
unique positive Step numbers, and `pending`, `in_progress`, `complete` or `skipped`
statuses. Keep at most one microstep in_progress. Each Feature has consecutive
Stage `3.1`, `3.2`, `3.3`, `3.4` rows, as does each scheduled maintenance task. These
are the saved stage identifiers. ACC numbers displayed features after the
three startup phases. Other
phases use `-` for Feature/Stage. Name actual files/checks in Action and
observed results in Evidence. Keep each table row on one physical line and
escape literal pipes.

## Complete each feature

- **3.1 Checks:** inspect existing coverage and save/run the current Feature's
  missing public checks before application edits. Record the actual baseline;
  a correct-path missing entrypoint/import is valid for creation. Existing
  checks may protect a refactor. Static content and project test prohibitions
  use direct review. Explicit no-test instructions skip execution. Record the
  exception rather than inventing a passing result.
- **3.2 Code:** implement this Feature and necessary integrations, including its
  collected audit findings. Use focused checks while editing, then inspect the
  actual diff. Later
  requested capabilities remain deferred to their own cycles.
- **3.3 Testing:** run the cumulative relevant checks on the finished code and
  record the command and result. Do not repeat a passing suite on an unchanged
  candidate. When 3.1 used direct review or tests are not allowed, review the diff
  here instead and record that. If everything passes, go to Commit.
- **3.4 Commit** (the last row after a debug loop)**:** only after the latest
  testing row passed, stage this Feature's code and checks, excluding the plan, and
  create a conventional commit. Confirm HEAD advanced and record its actual hash.
  Complete any due worktree delivery before the next Feature. No Git or a user
  no-commit instruction skips this step with its reason. Related findings need
  no extra commit boundary; a later discovered defect may justify a repair commit.

### When testing fails

Mark the Testing row `complete` with the failure in Evidence. Replace the pending
commit row with a debug row, add three rows after it and renumber later pending Steps:

```markdown
| 6 | Write code | export | 3.3 | Test export and related behavior | complete | 1 failed: empty export writes no header |
| 7 | Write code | export | 3.4 | Debug the missing header | in_progress | - |
| 8 | Write code | export | 3.5 | Repair the header in export.py | pending | - |
| 9 | Write code | export | 3.6 | Test export again | pending | - |
| 10 | Write code | export | 3.7 | Commit and deliver export | pending | - |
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
row's evidence or inventory; only a failed testing row adds rows, not each discovery,
command or goal continuation. Read only the active rows and relevant inventory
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
handoff reconcile the original request, inventory, delivered files, actual hashes
and all applicable rows. State verification limits. Complete the task when this
evidence proves the requested result; do not manufacture new work to keep auditing.
