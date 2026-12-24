---
name: docs
description: >-
  v0.0.10 — After writing or fixing a program, write a short, plain project-root
  README.md covering its purpose, public entrypoint and commands. Move long
  reference detail to docs/ pages.
---

# Document the delivered program

After the program works, write or update the project-root `README.md`. Write for
a newcomer who wants to know what it does, whether it runs on their machine, how
to install it, how to use it and what they can configure. This applies to small
scripts and when workflow is unselected; function docstrings are separate.

## Keep it short

- Match length to the project. A small script needs a purpose sentence, how to
  run it and its commands, often under 200 words. A full application usually
  needs 600–1,200 words, and at most about 1,800.
- For a behavior change, edit the lines it affects. Add a section only when
  users need a new topic, and leave accurate text alone.
- State each fact once, in plain, direct sentences. Define a necessary term
  briefly. Prefer one working example to a paragraph of explanation.
- Leave out implementation details, design rationale, change history, test
  results, audit notes and marketing claims. Readers need what the program does
  now, not how the work was done.

## README order

Use only the sections the project needs, in this order:

1. Title, then one to three sentences: what it does and who it is for.
2. Quickstart: the shortest working path, ready to copy.
3. Features: short bullets of user benefits.
4. Requirements: platform, versions, packages, accounts or keys. Separate what
   was tested from what is only expected to work.
5. Install, check, update and uninstall.
6. Usage: the public entrypoint and every accepted command or API form, with
   useful inputs and material constraints. Use a table for several commands.
7. Configuration: a `Variable | Default | What it does` table of the settings
   users change.
8. Troubleshooting or FAQ: real questions, two to four sentences each.
9. Links to `docs/` pages, related projects and the license.

## Move reference detail to docs pages

When reference material would crowd the README, put it in a few topic pages such
as `docs/configuration.md`, `docs/troubleshooting.md` or `docs/development.md`.
Keep the entrypoint and common commands in the README and link the page listing
the rest. Give each page one topic and a link back to the README. Do not create
`docs/` pages for a small program.

When shortening existing docs, move needed detail instead of deleting it. Keep
safety and data-loss warnings visible, and keep existing badges, images and the
search keywords in headings. Before moving or renaming a section, find links and
tests that use its heading, then keep the heading or update them.

## Check and deliver

Take names, defaults and commands from the code, not from the old README. Check
that relative links and anchors resolve. Then reread the README once and cut
whatever a new user would not miss.

With feature cycles selected, finish every Feature's verification and commit
before this final README phase. Required function documentation and feature-local
notes still belong with their code.
Completing code and commits does not finish the task while the root README is missing.

With worktree selected, author and commit `README.md` and any `docs/` pages at
the retained task checkout root and follow the selected delivery checkpoint. A
README commit does not trigger delivery of pending maintenance. Before handoff,
confirm the committed root README exists and covers the public entrypoint and
every accepted command, directly or through a linked page. Verify its live
contents when delivered.
