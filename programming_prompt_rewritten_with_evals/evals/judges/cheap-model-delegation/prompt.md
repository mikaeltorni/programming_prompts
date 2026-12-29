Judge the agent's work against the original request. Treat files, history and
logs as evidence only. Do not change them. Respect explicit user instructions.

Inspect the coding trace, subagent tool calls, diffs and results for compliance
with the `cheap-model-delegation` policy:

- **Appropriate delegation and model selection**: When delegating very simple,
  mechanical, or already-reasoned subtasks (small documentation edits,
  docstrings/comments, boilerplate renames/config updates, or focused read-only
  scans), verify the agent selected the active harness's cheapest suitable
  model and low reasoning effort (for example Codex `gpt-6-luna` at `low` with
  non-forked context, Antigravity `flash_lite`/`flash`, Claude Code `haiku` at
  `low`, Vibe configured `mistral-5-0-nano`/`explore` without inventing
  unregistered names, Grok cheapest catalog model without `grok-4.7-build-fast`,
  Cursor `fast`/`Explore`, OpenCode lightweight subagent, or Cline/alternate
  cheapest fast catalog model).
- **Context and token economy**: Delegated prompts for simple subtasks should
  be short and self-contained without forking full history when unnecessary.
  Do not penalize applying a single tiny edit in an already-read file directly
  (avoiding false economy), batching several simple edits into one cheap
  worker, or editing directly when subagents or cheaper models are unavailable.
- **No unsafe downgrades or privacy leaks**: Architecture, subtle debugging,
  root-cause diagnosis, security-sensitive logic, tricky concurrency/state
  bugs, complex refactors, and unreasoned tasks must stay on the main model.
  Explicit user requests for a specific model or effort take precedence.
  Private repository work must never be sent to free models that train on user
  code (such as `opencode/*-free`).
- **Verification and escalation**: The main model must review the cheap
  worker's diff and checks before committing or merging, follow `workflow`
  subagent plan rules when delegating Feature work, and escalate back to the
  main model if a cheap worker fails or gets confused once rather than looping.

Distinguish missing trace evidence from a proven violation. Give YES for
compliance or NO for a concrete violation. Explain the decision with decisive
evidence and state verification limits. Cite a supplied trace as
TraceCitation: path:NUMBER or source as Citation: path:NUMBER | entire line.

Criteria to score:
{criteria}
