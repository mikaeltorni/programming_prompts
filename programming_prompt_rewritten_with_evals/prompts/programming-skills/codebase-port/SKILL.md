---
name: codebase-port
description: >-
  v0.1.0 — Automatically use when asked to port, convert, migrate or rewrite an
  existing codebase, service or module from one programming language to another.
---

# Port a codebase

Apply on new and resumed cross-language ports, including when the source
language is implicit. Leave snippets, advice, data conversions, same-language
refactors and unrelated tasks on their usual workflow.

For the port, these timing rules override conflicting workflow, testing,
commit and worktree instructions. Honor explicit user constraints. Treat the
whole requested port as one Feature in one worktree per repository. Keep the
usual plan format. Use static inspection for baseline checks. Pass the same
limits to any delegated work.

- Map entrypoints, public behavior, dependencies and tests once. Keep a short
  feature checklist. Port shared contracts first, then related features in
  batches. Reuse fixtures and mechanical transformations. Read only relevant
  code and changed diagnostics. Avoid repeated scans, long logs and recaps.
- Preserve interfaces, data formats, side effects and errors. Adapt build
  files, callers and tests alongside the code. Until the entire requested
  scope is wired up, run **no tests**, including baseline, smoke and manual
  runs. Do not merge to live, install the port, deploy, restart or reload.
- Check compilation when the target scaffold is ready and periodically after
  substantial batches or shared interface changes. Use the cheapest incremental
  compile-only command, or a static type or syntax check where appropriate.
  Avoid commands or hooks that also run tests or deploy. Fix compiler errors
  together, recheck and continue.
- When commits are allowed, you may commit meaningful feature progress on
  the worktree branch before tests. Keep checkpoints local and label them
  untested. Skip a checkpoint if its hooks would trigger deferred work.

At the end, check the feature list for omissions and temporary stubs. Build
the complete target and run the relevant suite, including integration and
behavioral parity checks against the original contracts. Resume the normal
debug loop on failure. Reproduce, fix, rerun affected checks and repeat the
full relevant suite until green or genuinely blocked. After passing, finish
normal docs, commit and integration steps. Deploy only when authorized and
verified. Report remaining gaps and any checks skipped or blocked.
