---
name: commits
description: >-
  v0.3.8 — Commit each requested capability separately; batch related findings
  within an audit instead of creating a delivery cycle per finding.
---

# Complete one requested capability per commit

Selection authorizes local commits and selected worktree delivery. Honor user
no-commit and no-test instructions. Never push unless asked.

Identify each requested action and what the user can observe when it works.
Each capability sentence gets its own Feature and introducing commit, including
each separate `It should also` sentence and revisions to earlier commands.
Split independent requests in bullets or informal text even on one line.
If the user could use one requested action while another is still missing,
commit them separately, even in the same window, handler or file.

For example, sorting a list and exporting it can ship independently. The
sort directions, options and input cases of a single sort command stay
together. Keep all commands specified as forms of one capability together.
Shared contracts, artifact setup and execution instructions add no Features.

Batch findings within a requested audit, repair or refactor. Agent-discovered
omissions, files, helpers, plan bullets and automatic continuations add no
Features. Preserve every distinct change the user requested within that work.

Pre-existing gaps in active policies that can be fixed independently within
the task's scope get their own maintenance task and commit. Record and
prioritize them as soon as discovered. Fix and commit a coherent maintenance
batch as early as possible, preferably before the affected Feature's checks
and edits. Stage only maintenance paths or hunks and inspect the staged diff.
Even in a shared file, keep requested behavior and its tests out of that
commit. If discovered late, isolate the maintenance against the existing
behavior and commit it before the affected Feature. Policy compliance for new
code and policy updates required by changed behavior belong with that code.
Record the maintenance commit immediately and follow selected worktree rules
for its later delivery. Committing maintenance does not trigger a merge.

Before implementation record the ordered queue in the selected workflow plan,
or brief task evidence otherwise: original request text, allowed behavior and a
unique conventional subject for each Feature. Record actual introducing hashes
as they happen; Git output is sufficient evidence. Work on the first unfinished
Feature and complete the whole queue.

Recheck the queue on every user follow-up, including during commit, delivery
or documentation. Queue each added capability and each requested change to
committed or delivered behavior for its own cycle and commit. Keep the current commit
scoped to its Feature. A clarification or replacement of unfinished work
updates that Feature. Preserve earlier hashes and skip superseded pending
work. Questions and plain resumes add no Features.

For each Feature:

1. Save/run its missing public checks before application edits and record the
   baseline. Existing checks may protect a refactor; correct-path missing imports
   are valid creation baselines. Static content and project test prohibitions
   use direct checks; explicit no-test instructions skip execution honestly.
2. Implement this Feature and its necessary integrations. Batch related findings
   before the cumulative relevant run, fix failures and review the diff. Every
   required form in this Feature must work; earlier behavior remains unless
   intentionally revised. Later Features must not become executable yet, even
   as test observers. Inspect pending forms; use a focused public probe only
   where source review leaves their availability uncertain and tests are allowed.
3. With docs selected, update and verify all affected docs after testing, in
   this same checkout. Commit the Feature only after its latest test run passes; on failure debug, repair
   and test again first. Commit it before starting the next Feature's checks or code.
   Do not interleave another Feature or postpone all commits until the end.
   Stage this code, its checks and affected docs by explicit path. Run `git commit` as its own
   command with `type: summary` or `type(scope): summary`, using `feat`, `fix`,
   `refactor`, `chore`, `docs`, `style`, `test` or `perf`. Confirm HEAD advanced,
   inspect its contents, record the hash, and finish any due local delivery.

A passing run remains valid through read-only review, staging and plan updates.
Rerun affected checks if relevant code changes, not because a status was read or
a commit was about to happen. Do not create empty or cosmetic commits. A later
concrete defect can justify a repair commit recorded against its original Feature;
this is not a requirement to commit every finding separately.

At handoff map every requested Feature to its distinct introducing hash in order
and delivered behavior. Include each maintenance task's separate hash.
Later splits cannot repair a bundled implementation.
If Git is
absent or commits are forbidden, record that exception and finish permitted work.
