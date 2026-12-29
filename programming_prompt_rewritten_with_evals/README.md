# Programming Prompt Rewritten with Evals

This workspace contains programming skills rebuilt from the ground up and a
Harbor evaluation suite that grows alongside them.

## Current skills

Skills live under
[`prompts/programming-skills/`](prompts/programming-skills/README.md):

- [`srp`](prompts/programming-skills/srp/SKILL.md) — single-responsibility
  functions and focused edits that keep growing code simple
- [`commenting`](prompts/programming-skills/commenting/SKILL.md) — docstrings
  with description, Parameters, and Returns
- [`logging`](prompts/programming-skills/logging/SKILL.md) — plain `print` of
  parameters at entry and return value before exit
- [`logging-vague`](prompts/programming-skills/logging-vague/SKILL.md) —
  control one-liner (“Use logging.”); scored by the logging judge
- [`worktree`](prompts/programming-skills/worktree/SKILL.md) — sibling
  `.worktrees/<project>/<project>_<type-feature>` worktree, merge back, never push
  (programmatic judge)
- [`commits`](prompts/programming-skills/commits/SKILL.md) — scan for
  Features; one working worktree commit per Feature (semantic LLM judge)
- [`testing`](prompts/programming-skills/testing/SKILL.md) — meaningful regression
  and public-interface checks, existing tooling, and isolated execution
  (semantic LLM judge)
- [`debug_logs`](prompts/programming-skills/debug_logs/SKILL.md) — preserve the
  existing read-logs-first policy (semantic LLM judge)
- [`debug`](prompts/programming-skills/debug/SKILL.md) — diagnose, reproduce,
  repair and verify reported failures (semantic and public-behavior judges)
- [`docs`](prompts/programming-skills/docs/SKILL.md) — complete, plain
  README.md after the code, with long detail in `docs/` pages (programmatic judge)
- [`workflow`](prompts/programming-skills/workflow/SKILL.md) — explicit-only
  investigate → plan → per-feature 3.0 worktree / 3.1 tests / 3.2 code / 3.3 testing / 3.4 docs / 3.5 commit / 3.6 resolver, with a debug loop on failure (semantic LLM judge)
- [`codebase-port`](prompts/programming-skills/codebase-port/SKILL.md) — explicit-only
  cross-language codebase porting with compile checks and deferred tests/delivery (semantic LLM judge)
- [`cheap-model-delegation`](prompts/programming-skills/cheap-model-delegation/SKILL.md) — explicit-only
  delegation of very simple, mechanical or already-reasoned subtasks to each harness's cheapest low-effort model (semantic LLM judge)

Each real skill has a matching judge in
[`evals/judges/<skill>/`](evals/judges/). Vague controls reuse the base judge.
`workflow`, `debug_logs`, `codebase-port`, `cheap-model-delegation` and `multithreading` carry `.opt-in` markers;
`multithreading` has no judge yet. Omitted `--skills` selects
commenting, commits, debug, docs, logging, prompt_engineering, srp, testing and
worktree. Prompt engineering applies only to `prompt-create` and `prompt-repair`,
which share the regular job with coding/debug tasks and receive their own judge.
Use `--skills prompt_engineering` to select only those two cases. Runtime
installer defaults are unchanged. Select workflow explicitly alongside these defaults to
verify the per-feature cycle. `debug_logs` stays available for focused explicit
evaluation while its numeric positive score is pending.
Pair `logging` / `logging-vague` with `srp` when benchmarking so there are
enough functions to print. Pair `worktree` with `srp`. Pair `commits` with
`worktree` and a multi-Feature task such as `shop`, `todo`, `bank`, or `stats`.

## Current evaluation

Write-from-scratch tasks (`calculator`, `todo`, `counter`,
`temperature`, `shop`, `bank`, and `stats`) and `greeter` (broken greeter
plus planted logs) live as Markdown under
[`evals/coding-prompts/`](evals/coding-prompts/). The runner materializes Harbor
task trees under `evals/.generated/tasks/` from those prompts. Selected skills
are injected; each selected
skill’s judge scores the result. `todo`, `bank`, and `stats` require repeated
build/edit cycles: start with a working slice, revise an earlier rule, extend
the program, and check retained behavior at each committed stage. Their final
APIs stay aligned with the existing oracle solutions; intermediate behavior is
specified in the task prompts. SRP receives historical source and diffs to
assess unnecessary rewrites across stages alongside the final function structure.
See [`evals/README.md`](evals/README.md) for
CLI parameters, which all take the same `--flag value` form (`--harness`,
`--eval-agent`, `--eval-agent-model`, `--eval-agent-reasoning-effort`,
`--skills`, `--tasks`, `--suite`). Repository test runs explicitly use `--eval-agent codex`; additional judges
require an explicit user request.

Default models: Codex `openai/gpt-6-luna` @ low; Claude Code `claude-opus-5`
@ low; Grok `grok-4.6` @ low. Each new Harbor instance looks up the newest
stable CLI (npm `latest` for Codex and Claude Code, Grok `stable` channel).
Committed fallbacks:
[`evals/codex-version.txt`](evals/codex-version.txt),
[`evals/claude-version.txt`](evals/claude-version.txt),
[`evals/grok-version.txt`](evals/grok-version.txt).

## Layout

- `prompts/programming-skills/` — injectable skills (`srp`, `commenting`,
  `logging`, `worktree`, `commits`, `debug_logs`, `debug`, `testing`, `docs`, explicit-only `workflow`, `codebase-port`, `cheap-model-delegation`, `multithreading`,
  plus `*-vague` controls)
- `evals/coding-prompts/` — one `.md` per coding task, including the log-driven `greeter`
- `evals/debug-prompts/` — separate broken-project repair requests selected by `debug`
- `evals/debug-cases/` — independent public-call correctness contracts
- `evals/verify_debug_fixtures.py` — certify failing seeds, authentic logs and passing repairs
- `evals/seeds/` — optional planted files for a task (`log/` → image `.log/`)
- `evals/judges/` — one `prompt.md` (+ `judge.toml`) per skill
- `evals/verifier/run_judges.sh` — shared Harbor verifier (one LLM judge pass per eval agent)
- `evals/verifier/run_llm_judge.py` — Codex / Claude Code / Grok eval-agent runner
- `evals/verifier/llm_judge/` — pin workspace `*.py` files and retry skip-inspect scores
- `evals/.generated/tasks/` — generated at runtime (gitignored, hidden)
- `evals/run_benchmark.sh` — multi-harness runner (`--harness codex|cc|grok|both|all`, `--eval-agent …`)
- `evals/launch_benchmarks.sh` — preset menu; opens one terminal per job on this monitor
- `evals/presets/` — git-tracked launch presets (one coding run per harness; included harnesses all judge that tree)
- `evals/docker_networks` — prune leftover Harbor nets; slot lock so parallel terminals do not exhaust Docker IPAM
- `evals/tools/` — Rust source of the host tools. They build on first use, so the evals need `cargo` 1.89 or newer ([rustup.rs](https://rustup.rs)); installing the skills does not
- `evals/run_codex_benchmark.sh` — shim → `run_benchmark.sh --harness codex`
- `evals/run_grok_benchmark.sh` — shim → `run_benchmark.sh --harness grok`
- `evals/runs/` — timestamped archives; `RESULTS.txt` is a newest-first table
- `evals/testing/` — open a new terminal to verify `evals/runs/…/harbor` job roots with `ca` / `cca`

After each Harbor job the runner prints per-skill **judge answer + reasoning**
in the console summary. To audit a finished positive/baseline pair:

```bash
cd programming_prompt_rewritten_with_evals/evals/testing
./verify_with_ca.sh  ../runs/<positive-stamp>/harbor ../runs/<baseline-stamp>/harbor
./verify_with_cca.sh ../runs/<positive-stamp>/harbor ../runs/<baseline-stamp>/harbor
```

`debug` is evaluated on the dedicated repair family. Selecting it alone chooses
only those cases; selecting it with coding skills includes both families in one
wrapper invocation, isolated by applicable skills and judges. The original
`greeter` remains in the coding family and uses `debug_logs`. See the
[eval README](evals/README.md) for the isolated command and verified log lifecycle.
