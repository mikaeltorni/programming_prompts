---
name: cheap-model-delegation
description: >-
  v0.1.0 — Delegate very simple, mechanical or already-reasoned subtasks (such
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

Prefer the cheapest currently available model in the active harness (verify
against the live session catalog if exposed) at low reasoning effort:

- **Codex (`ca`)**: `spawn_agent` with `model="gpt-6-luna"`,
  `reasoning_effort="low"`, and `fork_context=false` / `fork_turns="none"`
  ($0.10/$0.50 per 1M tokens — half of legacy `gpt-5.6-luna`).
- **Google Antigravity (`aa`)**: `invoke_subagent` with `Model="flash_lite"`
  for trivial/mechanical edits or high-volume lookups, or `Model="flash"` when
  slightly more capability is needed.
- **Claude Code (`cca`)**: `Agent` tool with `model="haiku"` (resolves to
  Claude Haiku 5.5, $0.10/$0.50 per 1M up to 100K) and `effort="low"` when
  configurable, or a configured `haiku` + `effort: low` custom subagent.
- **Mistral Vibe (`va`)**: `task` tool targeting a cheap subagent configured on
  `mistral-5-0-nano` (`thinking="low"`, $0.105/$0.30 — half of
  `mistral-5-0-flash`) when available, or built-in `explore` for read-only
  scans; never invent unregistered subagent names.
- **Grok (`ga`)**: when `spawn_subagent` exposes `model`, choose the cheapest
  model in the session catalog (prefer `grok-composer-2.5-fast` or `grok-4.3`
  if listed; otherwise `grok-4.5` for cheaper cached input, or
  `grok-4.6`/`grok-4.7`) with `reasoning_effort="low"` where configurable.
  Never pick `grok-4.7-build-fast` (2x price).
- **OpenCode (`oca`)**: `task` tool targeting a lightweight subagent when
  configured. On **public repositories only**, free flash models
  (`opencode/deepseek-v4.1-flash-free`, `opencode/nemotron-3.5-lightning-free`)
  at `low` variant; on **private repositories**, never use `opencode/*-free`
  (trains on user code) — use a local `lmstudio/...` model or the cheapest
  non-free model at `low` variant.
- **Cursor (`cu`)**: `Task()` with `model="fast"` (`composer-2-fast` / fast
  tier) or built-in `Explore`.
- **Cline (`cla`) & alternate Codex providers (`qa` Local/Qwen, `oa`
  OpenRouter, `na` NVIDIA)**: when subagents and cheaper catalog models are
  enabled, use the cheapest fast/flash catalog model (for example
  `nvidia/nemotron-3.5-lightning`, DeepSeek Flash, Gemini Flash-Lite, or local
  LM Studio) at `low` reasoning effort; when `multi_agent` is disabled or only
  one model is configured, apply the reasoned edit directly without extra
  round-trips.

## Verification and escalation

- The main model stays responsible for reviewing the cheap worker's diff and
  checks before committing or merging, and follows `workflow` subagent plan
  rules when delegating Feature work.
- If a cheap worker fails or gets confused once, escalate back to the main
  model instead of retrying in a loop.
