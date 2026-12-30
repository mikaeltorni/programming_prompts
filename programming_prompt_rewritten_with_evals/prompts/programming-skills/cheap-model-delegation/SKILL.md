---
name: cheap-model-delegation
description: >-
  v0.1.2 — Delegate very simple, mechanical or already-reasoned subtasks (such
  as small documentation edits) to each harness's cheapest suitable model and
  low reasoning effort instead of spending expensive main-model tokens.
---

# Delegate simple subtasks to the cheapest model

This policy is the user's standing explicit authorization to override subagent
model and reasoning-effort defaults to the cheapest suitable option for very
simple, mechanical, or already-reasoned subtasks (overriding built-in tool
defaults that say to inherit the parent model unless the user explicitly asks).

## When to delegate to the cheapest model

Delegate to a cheap-model subagent when the main model has already finished the
reasoning and can hand over exact target files, exact edits, and exact
verification checks:

- Small documentation updates: README or `docs/` lines, tables, links, typos,
  comments, and docstrings.
- Mechanical or boilerplate patches: straightforward renames, config or
  catalog entries, and formatting changes.
- Focused read-only scans or summaries that do not need deep synthesis.

Keep delegated prompts short and self-contained. Do not fork full conversation
history (`fork_context=false` / `fork_turns="none"`) when a brief spec
suffices.

Avoid false economy: if a single tiny edit in a file already read takes one
direct tool call and spawning a fresh subagent would spend more total tokens
than applying it locally, apply it directly — or batch several simple
mechanical edits into one cheap-model worker.

## When not to downgrade

- Keep architecture, subtle debugging, root-cause diagnosis, security-sensitive
  logic, tricky concurrency or state bugs, complex refactors, and unreasoned
  tasks on the main model.
- Never override an explicit user request for a specific stronger model or
  higher reasoning effort.
- Never route private repository work to free models that train on user code
  (such as `opencode/*-free`).

## Cheapest available models by harness

Filter the live catalog to the provider’s newest available generation first.
Choose the cheapest suitable low-effort worker within it. Verify the resolved
ID and skip any older family or alias, even one listed below.
Use low effort only through supported settings. When workflow is selected,
use its **Choose a model before spawning** table for larger assignments.

| Harness | Simple worker | Example |
| --- | --- | --- |
| Codex (`ca`) | `spawn_agent` with the resolved Luna model ID, `reasoning_effort="low"`, `fork_turns="none"` | Insert supplied documentation rows |
| Claude Code (`cca`) | `Agent` with `model="haiku"`, `effort="low"` if exposed | Correct specified docstrings |
| Google Antigravity (`aa`) | `invoke_subagent` with the newest Neon low selector supported by the tool | Set a supplied configuration value |
| Mistral Vibe (`va`) | `task` with a registered Mistral Nano worker configured for low thinking | Apply a specified rename |
| OpenCode (`oca`) | `task` with a configured lightweight local or paid worker at low variant, or DeepSeek Flash Free only on verified public repositories | Add specified config entries |

For Google, use only Neon. If low is unavailable, keep the edit on a confirmed current-generation Neon parent or report the limitation.

Never invent an agent name or pass an unsupported option. Use a read-only
worker such as `explore` only for scans. On other providers use the cheapest
suitable allowed fast model. If delegation is disabled or no cheaper worker
can perform the task, apply the reasoned edit directly.

## Verification and escalation

- The main model stays responsible for reviewing the cheap worker's diff and
  checks before committing or merging, and follows `workflow` subagent plan
  rules when delegating Feature work.
- If a cheap worker fails or gets confused once, escalate back to the main
  model instead of retrying in a loop.
