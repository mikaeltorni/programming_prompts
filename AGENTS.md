# Agent guidance for programming_prompts

## Never generate or commit marketplace files here

This repository is the **content source** only. Most workflows are standalone
plugins (one `plugins/<name>/` directory with `.codex-plugin/plugin.json`,
`.claude-plugin/plugin.json`, and exactly one `skills/*/SKILL.md`). Prompt-only
workflows live under top-level `skills/<name>/` and must not carry plugin
manifests. Dispatchable task prompts live under `dispatch-skills/<name>/` and
must not carry plugin manifests either — see the next section.

Do **not** create, regenerate, or commit any marketplace catalog in this
repository — neither `.claude-plugin/marketplace.json` nor
`.agents/plugins/marketplace.json` nor any other `marketplace.json`. Marketplace
generation and plugin/CLI installation are owned exclusively by the sibling
[`linux_codex_claude_code_setup`](https://github.com/mikaeltorni/linux_codex_claude_code_setup)
repository, which reads these plugins from source. Adding marketplace files here
duplicates that ownership and drifts out of sync.

The plugin prompts remain fully functional standalone: each `plugins/<name>`
carries its own Codex and Claude manifests plus its single skill, so the
installer (or a manual `claude plugin`/`codex plugin` install pointed at a
plugin directory) can consume them without any repo-level marketplace catalog.

## Dispatch skills are the only menu-selectable prompts

`dispatch-skills/<name>/SKILL.md` holds prompts written to be handed to an agent
together with nothing but a target repository. They are the set the Agent
Command Center / notes-app skill menu offers, so anything added there becomes
one-click launchable against any project — keep the bar in
[`dispatch-skills/README.md`](dispatch-skills/README.md): the directory name is
the `name` in the front matter (the menu builds `/<name>` and `$<name>` from it),
the prompt must define a measurable score — tracked in a scorecard file, or
reported in the run output when a stored audit would commit private detail —
and it must define an improvement loop with an explicit stop condition. Prompts that need a
conversation before they can act belong in `skills/`, not here.

## Keep the workflow prompt and ACC display in sync

Whenever you change the workflow prompt's phase names, order, or plan table
structure, update the corresponding Agent Command Center parser, Kitty
progress strip, and status payload in the same delivery. Update affected
displays that consume the status, including the GNOME taskbar. Apply the prompt
to the configured harnesses, deploy the display changes, and verify that the
live display shows the revised workflow from startup through measured progress.
Preserve progress in retained plans.

## Prompt tests are paused for now

**Do not run tests on prompts, at the user's request.** This covers Harbor
jobs, benchmarks, smoke runs, LLM judge calls and other model calls made to
check a prompt, skill or judge. It overrides every rule below and any selected
skill that asks for such a run, including the smoke runs for evals code.

Check prompt edits by reading the diff, and say in the handoff that they were
not tested. Never report an untested prompt as passing. Existing policies may
still be edited and refreshed; adding a new default policy still needs the
benchmark evidence described below.

Run a prompt test only when the user asks for one in that request. This pause
stays until the user removes it.

## Evidence-gated programming-skill activation

The injectable V2 programming policies live under
`programming_prompt_rewritten_with_evals/prompts/programming-skills/`.
Agent Command Center owns their native harness instructions and fresh-install
selection. A skill file existing in the source tree does not mean that it is
active in a harness.

Only add a real policy to the shared default after a positive archived
benchmark result with no rate-limit or infrastructure failures. The currently
verified default set is
`v2:commits,v2:worktree,v2:workflow,v2:docs,v2:testing,v2:srp,v2:commenting,v2:logging,v2:debug`.
The positive run `2026-10-06_232302_1042609` scored 55/56 with zero
rate-limited or infrastructure trials across `srp`, `commenting`, `logging`,
`worktree`, `commits`, `debug`, `docs`, and `testing`; the latest aggregate
policy scores were 56/56 except `logging` at 55/56. Workflow also scored 27/27
in positive run `2026-09-29_123912_3648118`, with no infrastructure failures.

`debug_logs` is available for explicit selection, but the archived results do
not record a numeric positive score for it; keep it out of runtime defaults
until the focused `greeter` positive evaluation is scored. `logging-vague` is a
benchmark control and must never be installed as a runtime default.

When a policy earns its first positive result, update both
`ACC_PP_DEFAULT_SKILLS` defaults and the matching saved installer assertions
in the sibling `linux_agent_command_center` repository, then record the policy here.
Apply new defaults to the current harnesses with `acc pp enable -v2 --skill
<names>` and verify every harness with `acc pp status --skill <v2:names>
--check`. Native runtime defaults remain aligned with this verified set. Benchmark
defaults additionally include `prompt_engineering` for `prompt-create` and
`prompt-repair`, with prompt-only policies and judges in the same shared job.
Select `--skills prompt_engineering` to run only these two cases.
Include `workflow` only when the evaluation needs it, because benchmark default
discovery excludes opt-in skills. Omit `--skills` when the runner's default
selection already contains every skill the requested evaluation needs.

## Efficient low-reasoning acceptance

Prompts, skills, judges and benchmark runtime must pass with the most efficient
models available. As of October 2026, use **`gpt-6-luna` with `low` reasoning
for both the Codex coding model and the Codex semantic judge**. Verify the actual
archived model and reasoning settings; a default or command label alone is not
evidence that the run used them.

Keep all acceptance runs on low reasoning. Do not raise reasoning to medium or
higher, or switch to a stronger model, to obtain a pass. Diagnose original logs,
saved source, history and judge findings; repair the responsible prompt, judge or
runtime, then rerun on the efficient model at low reasoning. Preserve genuine
failure verdicts and required behavior. A stronger-model or higher-effort result
cannot establish acceptance. Authentication, quota and infrastructure failures
remain excluded limits, never passing trials or evidence of prompt quality.

## Harness smoke tests when the agent verifies evals code

**Codex-only verification is the temporary default, at the user's request.**
Use Codex as both the coding harness and semantic judge. Do not run Grok or
Claude smoke jobs unless the user explicitly requests another harness.

When an agent changes Harbor wrappers, verifier code, `run_benchmark.sh`,
or other evals runtime — not prompt-only edits — it must run a **1-attempt
baseline and a 1-attempt positive** job with **the Codex coding harness**
before reporting the task done. Use `--harness codex` and `-k 1`.
Always pass `--eval-agent codex` — see *Judges: Codex only while testing* below.
Prompt-only work still uses Harbor when a live check is needed; do not add
pytest under `programming_prompt_rewritten_with_evals/`.

Agent-executed verification runs must include `--agent-run` on
`run_benchmark.sh` (`--quiet` on raw `harbor run`). This persists the run's
quiet setting so neither taskbar entries nor completion TTS appear, including
baseline, positive, smoke and repeated checks. Commands provided for a human
to initiate directly omit this switch and retain desktop progress and speech.

## Judges: Codex only while testing

**Every test run uses `--eval-agent codex` and nothing else.** Do not add `cc`,
`grok`, or any second LLM judge to a run, and do not "just also check with the
other judge" — a multi-judge run doubles cost and runtime, splits Pass across
per-judge reward files, and makes results incomparable to the Codex-only
baselines already in `evals/runs/`. The programmatic judges (`worktree`,
`docs`) run regardless of this flag.

**Current eval policy:** Do not use marker files, feature-count/debug-token
catalogs, or the retired commit/debug checkers. Commits, debug and debug_logs are scored by
semantic LLM judges using the original task and logs; worktree and docs remain
programmatic. Dedicated debug repair scenarios additionally use immutable public
behavior contracts through `check_debug_behavior.py`. These executable
correctness checks must remain separate from semantic skill policy and must not
be replaced by source tokens, Feature counts or hidden diagnosis markers.

Deterministic helpers may inspect worktree registration, physical paths, Git
history and commit contents, or Python syntax and expose that evidence to LLM
judges. They must not encode task-specific markers or expected Feature counts.
Judge semantic compliance from the original request and actual evidence;
report infrastructure or missing-evidence failures separately from code defects.
Standalone helper self-tests and temporary replay fixtures are permitted for
these checks; the prohibition on pytest suites for this tree still applies.

Only use a different or additional eval agent when the user explicitly asks for
it in that request, and drop back to `--eval-agent codex` on the next run.

## Temporary evaluation reports

Markdown reports produced from Harbor or evaluation analysis belong under
`programming_prompt_rewritten_with_evals/evals/tmp/reports/`, not in the tracked
`programming_prompt_rewritten_with_evals/evals/reports/` directory. The root
`.gitignore` ignores this nested `tmp/` directory through its general `tmp/` rule;
create it when saving a report and do not force-add its contents.
Only create a report when the requested task genuinely needs one;
otherwise keep findings in the task output or existing logs.

## Never generate tests for rewritten-prompt evals

Work under `programming_prompt_rewritten_with_evals/` is prompt-and-Harbor
evaluation content, not application code. **Do not create, update, or commit
pytest/unit/integration tests for that tree** — not for judge prompts, Harbor
wrappers, Dockerfiles, job configs, or skills — even when the selected
`testing` skill would normally require tests first.

Verify eval changes by reading the prompt/config and running Harbor tasks
(oracle / `nop` / Codex) when a live check is needed. LLM judges are not
deterministic; wrapping them in repo unit tests does not make the evaluation
deterministic and is not wanted here. This AGENTS.md rule overrides the selected
testing guidance on tests for this path.

## Benchmark commands: give the simple default

When asked for benchmark commands, or handing off prompt/skill/judge/runtime
changes, give **one positive Codex command** by default. It uses the default
skill suite, Codex as harness and judge, three attempts per task, and automatic
concurrency. Do not add baseline, smoke, other-harness or separate-scoring runs
unless requested. If the user names a harness/model or comparison, give only
that requested selection. Runtime smoke checks above are agent verification
requirements, not extra commands to append to every handoff.

Switch freely among configured Codex accounts whenever useful, including quota,
credit or authentication failures and available headroom, without asking for confirmation.
A named instance is a starting preference, not a restriction on later switching.
This authorization applies even when the user previously named a specific `cxN`
account. Continue the authorized work on an available account; keep the prompt,
model, reasoning, harness and evaluation requirements unchanged.

Before launching or sharing any Codex harness/evaluator command, check every
configured instance's current 5-hour and weekly quota using `/status`, Settings →
Usage, or fresh shared-status observations sourced from `/status`. Use an
instance with both windows available. Prefer more headroom in its more constrained
window; observed native turn throttling, latency or authentication failures may
favor another available instance. Fresh usage-window headroom alone does not establish native turn-rate capacity.
In the October 21 investigation, native requests returned
`turn_rate_limit_exceeded` with `Retry-After: 60` despite available 5-hour and
weekly allowances. Use current native error/throughput evidence alongside the
quota windows when selecting an account; preserve the default concurrency rather
than extending judge deadlines or lowering parallelism to mask account throttling.
Never infer quota or turn capacity from account IDs, plans, aliases or old runs. Verify
its auth home from `evals/` with
`ACC_CODEX_INSTANCE=<selected-id> python3 harbor_agents/codex_account.py --auth`,
then replace `<selected-id>` with the checked ID and set it for the whole run.
Finish the active benchmark before switching accounts or starting its replacement.
Quota-blocked trials remain excluded; a replacement run must complete the requested
coverage. If every configured instance is unavailable, report the execution block
and obtain fresh quota/auth information before giving a runnable command.

Put setup and each benchmark invocation in separate fenced `bash` blocks.
Run **one benchmark at a time on this machine**; finish one before starting
another. Giving commands does not authorize executing them, and explicit user
prohibitions on benchmark execution override verification requirements.

```bash
cd /home/mk/projects/programming_prompts/programming_prompt_rewritten_with_evals/evals
```

```bash
ACC_CODEX_INSTANCE=<selected-id> ./run_benchmark.sh --harness codex --eval-agent codex -k 3
```

Keep this command simple: omit `--skills`, `--tasks`, `--concurrency`,
`--pin-refresh` and `--no-pin-refresh` by default. The wrapper checks the current
stable CLI version and manages capacity without extra flags. Add a concurrency
limit or pin option only if requested. When evaluation specifically needs
opt-in `workflow`, include it alongside the default skills in an explicit
`--skills` list. Preserve Codex-only judging and the low-reasoning model policy
above unless the user explicitly requests an exception.

## The benchmark testing framework (read before running an eval)

### Coding, debug and prompt trials share one schedule

The regular default includes coding, debug and prompt-engineering tasks in one
Harbor job per harness. A mixed selection containing `debug` and coding skills
runs their applicable families together; `prompt_engineering` adds the two
prompt cases with only their own policy and judge. Do not launch a second wrapper or console to
overlap them. `lib/run_jobs.sh` owns the shared job and capacity reservation;
`lib/prepare_tasks.sh` builds per-task instruction documents, and
`harbor_agents/clean_skills.py` selects the document using Harbor's trial session
identity. `sync_judges.sh` retains family-specific judges. Baselines use the same
task/judge routing without skill bodies, and `--run-separately` changes scoring
within the same job. Preserve these boundaries when modifying scheduling.

Use `bash lib/self_test_skills.sh` from `evals/` for isolated scheduling,
instruction-routing and native-registration checks. In a live mixed-family
smoke run, read the archived execution timestamps and judge outputs to verify
that the families overlap and receive only applicable policies. Continue to
run one wrapper invocation at a time; baseline and positive runs are sequential.

`evals/run_benchmark.sh` is the only supported entrypoint. It refreshes CLI
versions, prepares tasks, starts one Harbor job per selected harness, then
summarizes and archives each job under `evals/runs/<stamp>/`.

Use the simple command above. Run one invocation at a time.

### One flag format: `--flag value`

Every wrapper parameter is a long, double-dashed, kebab-case flag followed by
its value — `--harness codex`, `--eval-agent codex`, `--skills commits,srp`,
`--tasks bank,stats`, `--concurrency 9`, `--eval-agent-model …`,
`--eval-agent-reasoning-effort …`. Switches are `--install-only`,
`--pin-refresh` / `--no-pin-refresh`, `--baseline`, `--run-separately`. The
`--skills=commits,srp` spelling is the same flag for scripted callers.

The old spellings (`harness=codex`, `evalAgent=codex`, `-skills=srp`,
`--evalAgentModel`, `--task`) are **rejected** with the canonical flag to use;
`lib/parse_flags.sh` owns the parsing and `bash lib/self_test_flags.sh` covers
it. Anything the wrapper does not own (`-k 5`, `--ak …`, or whatever follows
`--`) is passed through to Harbor unchanged. When writing commands for the
user, use only this format.

### Mistakes already made here — do not repeat them

These are real failures from earlier sessions, each of which produced a
misleading result rather than an obvious error.

1. **Two runs at once wipe each other out → `0/140`.** Every run performs a
   Docker reclaim/prune sweep. A second `./run_benchmark.sh` started while the
   first was still executing deleted the first run's live trial containers, so
   Harbor logged `no container found for service` and every trial scored zero.
   The score was *not* a model result. Reclaim now protects containers owned by
   a live run stamp, but the rule stands: **wait for a run to finish**, or check
   for live containers before starting another. A bare `docker rm`/`docker
   prune`/daemon restart during a run causes the identical failure.
2. **`0/140` was reported as a real score.** Never present a zero run as a
   model finding until the archived job has been read. A wiped run and a
   genuinely failing model look identical in `RESULTS.txt`. Check the job's
   `job.log` and the printed `DIAGNOSIS for job …` block first.
3. **A failed job used to vanish silently.** Harbor exiting non-zero killed the
   wrapper under `set -e` *before* the summary and archive steps, leaving no
   `RESULTS.txt` row and nothing to read. `run_one_job` now captures the exit
   code, always archives, and calls `diagnose_failed_job`. Do not reintroduce a
   bare `run_harbor_for_harness …` call without `|| rc=$?`.
4. **`--run-separately` was misread as "more trials".** It does not change the
   trial count and does not start extra Harbor jobs: it is still one job per
   harness. It only makes the judges score independently, so Pass is no longer
   the AND of all judges. Comparing a `--run-separately` run against a combined
   run as if the workload changed is an invalid comparison.
5. **Docker address-pool exhaustion looks like a model failure.** When the
   daemon runs out of network space, trials die during environment start. Use
   the IPAM handling in `docker_networks` (`--ignore-ipam` only when you have
   confirmed the pools are healthy) instead of assuming the harness misbehaved.
6. **An out-of-credits workspace scores every trial `0.0`.** When the provider
   account has no credits (or the API key is rejected), the agent turn fails
   immediately and every LLM judge returns `raw=ratelimit reward=0.0`, so
   `RESULTS.txt` shows a plausible-looking total failure with
   `rate_limited=<all trials>` and `pass_rate=n/a`. The programmatic judges
   (`commits`, `worktree`, `docs`) then honestly report an empty repository —
   "found 0 commits", "missing README" — because the agent never ran, which
   makes the run read like a catastrophic prompt regression. Before believing
   any near-total zero, read a trial's `agent/<harness>.txt`: a line such as
   `Your workspace is out of credits` or an `ApiRateLimitError` means the run is
   void. `rate_limited` in the summary is an infrastructure counter, never a
   score — a run with a non-zero `rate_limited` count cannot be compared against
   any other run.
6. **The run used the wrong ChatGPT account and burned a whole eval.** The
   Codex account is resolved by `harbor_agents/codex_account.py`, which used to
   read *only* the persisted `selected` id in
   `~/.local/state/codex-agent-tracker/codex-instances.json`. Launching the
   benchmark from a `ca2` shell therefore still ran on instance 1 — the
   out-of-credits **team** plan — and produced the void all-zero run described
   in mistake 5. The resolver now honors `ACC_CODEX_INSTANCE` first, exactly
   like Agent Command Center's own `resolve_selected_instance`, and raises
   instead of silently falling back when the id is unknown. The instance and
   plan details below describe that past incident, not a current quota choice.
   Notes:
   - The switch is the env var `ACC_CODEX_INSTANCE` (which `ca2` exports), or
     the persisted selection. **`cat2` is not a thing** — that dispatch name
     was removed from ACC and there is a test asserting it stays gone; `caN` is
     the current surface. Do not "restore" `cat2`.
   - Confirm the selected account *before* a long run:
     `ACC_CODEX_INSTANCE=<selected-id> python3 harbor_agents/codex_account.py --auth`
     must print the intended home, and the startup line
     `Codex Harbor auth: ACC instance <id> path=…` must match it.
   - Account IDs, plans, and remaining allowances can differ and change. Check
     the current 5-hour and weekly usage for each configured instance; do not
     use historical instance 1 or 2 values to choose an account.
   - Export the variable for the whole run
     (`ACC_CODEX_INSTANCE=<selected-id> ./run_benchmark.sh …`); the runner does not
     sanitize env, so the host process's value reaches the agent env, the
     container auth mount, and the LLM judge alike.

7. **A skill that tells the agent to *search* before committing loses the
   commit.** The `commits` skill used to end with "search the staged file for
   that Feature's exact prefix text and confirm it is there". Agents obeyed it
   literally and chained the search into the commit:
   `git add counter.py && rg -n 'up=' counter.py && git commit -m 'Feature 1: …'`.
   The task image has **no `ripgrep`**, so `rg` exited 127, the `&&` chain
   short-circuited, and the Feature 1 commit never happened — while the agent
   read the step as done. Feature 1's code then rode along in the "Feature 2"
   commit, and `check_commits.py` correctly failed the trial ("found 2"). This
   cost exactly one trial in `2026-08-30_150453_1483202`, but **27 of those 210
   trials hit `rg: command not found`** — the rest happened to recover. Lessons:
   - Never write an instruction into a skill that presumes a specific CLI tool
     exists in the task container. `rg` does not; `grep` does.
   - State a *requirement* ("the prefix is in the source"), not a *procedure*
     that invokes tooling.
   - When a trial fails a programmatic judge, read the agent transcript
     (`harbor/<job>/<trial>/agent/codex.txt`) for `exit_code":127` and
     `command not found` before assuming the model reasoned badly. Here the
     model's plan was correct end to end; only the shell chain failed.

8. **The commits checker matched Feature markers by commit *position*.** A
   marker line (`3 has:bye=`) used to be tested against the *third* Python
   commit. When the agent inserted a perfectly legitimate extra commit — e.g.
   greeter's `Add hello…`, `Add hour-based greetings`, `Fix hour command
   dispatch`, `Add farewell…` — every later Feature shifted by one and the trial
   failed with `Feature 3 commit 'Fix hour command dispatch' missing ['bye=']`,
   even though each Feature did land in its own commit in order. The skill never
   forbade fixup commits, so this was a checker bug, not a model failure.
   `_check_markers` now matches each marker to the **earliest commit at or after
   the previous marker's commit + 1** whose Python tree holds all its
   has-tokens, and still fails when a later Feature's token is already present
   in that commit or when a Feature never lands after its predecessor. Lesson:
   before "fixing" a prompt because one trial failed a programmatic judge, read
   the trial's `git log` — if the model's history satisfies the skill's stated
   rule, the judge is what needs the fix.

9. **A skill that names a Feature *count* caps the split.** The `commits` skill
   opened with "break it into about 3 Features" and closed with "three Features
   means exactly three commits". Every three-capability task passed, but the
   four-capability tasks (`bank`, `stats`) failed
   `need at least 4 Python Feature commit(s) …; found 3` — 13/15 bank trials in
   `2026-09-04_110517_989702` — because agents folded the last two sentences
   ("transfer" + "history") into one commit to reach the number the skill
   advertised. The per-sentence rule further down was correct; the leading
   number outranked it. Lessons:
   - Skill text must state the *rule* ("one Feature per capability the prompt
     names; N sentences means N commits"), never a concrete count, an example
     count, or a closing line that repeats one.
   - Prompts stay task-agnostic: no skill may be worded around the particular
     tasks in the suite (no "calculator: add, subtract, multiply-and-divide"
     ledgers). If a skill only works for the shapes currently in
     `coding-prompts/`, adding one task of a different shape silently
     regresses it. Adding a task with a new Feature count is the cheap way to
     detect this class of anchoring.
10. **An SRP allowance was read as a licence.** The `srp` skill said
    "`int()`/`float()` of an already-split token is not a business conversion"
    and listed `helper(int(token))` as thin. Agents extended that to
    `index = int(token) - 1` and `_total = int(token)` in the entrypoint, and
    the judge — correctly, per its own "the entrypoint still performs core
    arithmetic or state updates" clause — failed those trials. Lesson: every
    allowance in a skill needs its boundary in the same bullet ("the converted
    value is passed on, never worked on"), and the judge prompt has to carry
    the identical boundary so skill and judge stay 1-1.

### How to verify changes to this tree

Per the rule above, **do not add pytest/unit/integration tests** for
`programming_prompt_rewritten_with_evals/`. Verify instead with:

- the standalone self-test scripts next to the code they cover —
  `./docker_networks self-test` (Rust tests in `tools/`, run by `cargo`, covering
  pool math, stale networks, slots and reclaim), `./launch_benchmarks.sh --self-test`,
  `lib/eval_tool.sh archive self-test`, `lib/eval_tool.sh print-summary self-test`
  and `bash lib/self_test_diagnose.sh`
  — all run from `evals/`, with no Docker, no GUI, and no LLM calls. Host tools
  are Rust subcommands of `tools/`; `lib/eval_tool.sh` rebuilds them when their
  sources change. Account resolution has its own:
  `python3 harbor_agents/codex_account.py self-test` (13 cases; the
  subcommand is `self-test`, **not** `--self-test` — the flag form silently
  falls through to printing the selected home and exits 0, which looks like a
  pass);
- `bash -n` on every edited shell file;
- a real short run of `./run_benchmark.sh` when the change touches job
  execution, and then **read the archived job**, not just the score line;
- for worktree changes, temporary fixture repositories checked with
  `python3 verifier/check_worktree.py --repo <fixture> --output <reward.json>`;
  for semantic judges, inspect archived source/history and replay focused
  cases through the real judge. A fixture check does not replace a live Harbor
  run for LLM-scored skills. References to retired marker checkers in the
  historical mistakes above describe old implementations, not current commands.

A green self-test alone does not prove an eval fix. The change is only verified
once a real run produced a non-zero scored trial and its archive was read.

## Skill versions

Every `SKILL.md` in this repository declares a `vMAJOR.MINOR.PATCH` version as
the start of its YAML `description` (the `vX.Y.Z — …` form). Whenever a skill's
text is changed, that `vMAJOR.MINOR.PATCH` value must be strictly increased —
never left the same, and never decreased or reset to a lower number — so later
edits cannot leave versions stale. Keep an already-versioned skill at its
current number unless its text also changes.

## Installer performance

On targeted updates, reuse prerequisites only after their owner's detection
check confirms they are current. For missing, stale or uncertain results,
run the relevant setup and verify again. Honor explicit updates and reinstalls.
Limit install.sh to native skills. Keep marketplace setup with its owner.
The Rust guidance applies to evaluation tools. Keep prompt tests paused.

Group compatible Rust targets in one `cargo build --locked` per workspace
and profile. Show progress and lock waits on stderr. Measure link-time
optimization costs before changing release settings.

Check clean and repeated installs in isolation. For overlapping builds,
verify shared cache behavior and final artifacts. Simulate detection and
build failures to ensure stale outputs cannot signal success.
