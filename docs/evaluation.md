# Benchmarks and Evaluation

Back to the [Programming Prompts README](../README.md).

How the Harbor benchmark runs and judges prompts. For the full flag list see the [evaluation README](../programming_prompt_rewritten_with_evals/evals/README.md).

Prompt tests are paused; read [AGENTS.md](../AGENTS.md) before you start a run.

## Run the benchmark

The Harbor benchmark's public entrypoint is
[`run_benchmark.sh`](../programming_prompt_rewritten_with_evals/evals/run_benchmark.sh).
Coding tasks live under
[`evals/coding-prompts/`](../programming_prompt_rewritten_with_evals/evals/coding-prompts/);
`greeter` remains the staged log-guided coding task (`/app/greeter.py` →
`run_greeter` for `<name> <hour>`, `bye <name>`, and `period <hour>`).
The runner accepts `--harness`, selects the Codex judge with
`--eval-agent codex`, selects programming skills with `--skills`, and accepts
`--tasks`, `--suite coding|debug|all`, `--concurrency`, `--baseline`,
`--run-separately`, `--agent-run`, `--install-only`, `--pin-refresh` / `--no-pin-refresh`,
`--eval-agent-model`, `--eval-agent-reasoning-effort`, and Harbor's `-k` attempt
count. The [parameter table](../programming_prompt_rewritten_with_evals/evals/README.md#parameters)
describes their values and defaults.
`--agent-run` is for autonomous verification: it forwards Harbor's native
`--quiet`, which persists in the job config and keeps the desktop tracker and
completion speech silent through restarts and resume. It also hides Harbor's
terminal progress display. Direct user launches omit this option. The desktop
observer additionally suppresses recognized coding-agent descendants when it
can observe their process ancestry; use the explicit parameter for detached
verification jobs too.
Without `--concurrency`, all selected tasks × attempts remain eligible, subject
to configured LLM caps and available per-trial Docker network slots. The automatic
[launch guard](../programming_prompt_rewritten_with_evals/evals/harbor_agents/launch_guard.py)
keeps that full ceiling for running trials and separately bounds simultaneous
setups to half the host's available CPUs (at least one). On a 16-CPU host,
eight trials may set up at once; each releases its setup slot when its agent
starts, allowing more setups while existing coding and judging continue.
Available Docker storage further bounds simultaneous setups with an 8 GiB
allowance per setup and a 2 GiB shared reserve. That build allowance is released
when the agent starts; it does not cap trials already coding or judging.
For the default 14-task suite, `-k 5` therefore retains its configured
70-trial ceiling while setup proceeds within the CPU and storage limits.
`EVAL_SETUP_MAX_CONCURRENT` can impose a lower setup cap. New starts also wait
when admitted setup work reaches half its environment startup budget or a
running agent approaches its deadline. Agent headroom is the 95th percentile
of recent setup durations plus five seconds. Holds clear as the affected phases
finish, without permanently reducing capacity. Waiting happens before setup
and agent timers, so queued trials retain their full budgets.
The guard applies to Codex, Claude Code and Grok in positive and baseline runs.
The generated job configuration gives each agent up to 1200 seconds (20 minutes)
of execution, replacing the task's 600-second allowance. Successful agents
return immediately; this allowance does not add a wait or change concurrency,
setup limits or verifier budgets. The launch guard uses the effective execution
deadline, including Harbor's configured timeout maximum and multiplier.
It avoids starting new containers close to active deadlines but cannot guarantee
a task finishes before its own deadline. Use `--concurrency N` only to impose a
lower ceiling; no flag is needed
for pacing. `-k` controls attempts per task independently. Console summaries
include trials that failed before verification and show both `trials` and
`scored` counts; infrastructure failures are reported separately from pass rate.
Summary and archive helpers do not print raw trial paths, returned values or
`None` traces while classifying trials and rebuilding the results index. The
formatted results, failure details and archive destination messages remain.
The launch guard prints its capacity configuration once at startup; polling
and per-trial admission stay quiet. Codex registration also reports its isolated
native configuration. Running jobs keep their already-loaded code;
these console changes take effect on the next benchmark invocation.
A subsequent user-run k5 archive, `2026-10-11_014743_461020`, completed in
6m23s with 13 quota-affected trials excluded. It confirms faster observed
throughput, while quota failures prevent clean acceptance of that run.
Run one benchmark invocation at a time. See the
[evals README](../programming_prompt_rewritten_with_evals/evals/README.md) for the
command surface and [AGENTS.md's benchmark guidance](../AGENTS.md#benchmark-commands-give-the-simple-default)
for the simple default command: one positive Codex run with three attempts per
task. Extra harnesses, baselines and comparison runs are supplied only when
requested; each Codex command requires a current quota and auth-home check.

The October 21 infrastructure repair passed the complete baseline workload. The
baseline archive `2026-10-21_175359_2580354` used **k5, 80 trials**, and excluded
57 trials for judge timeouts; the preceding positive run used k10, 160 trials.
The original timed-out calls did not retain native stderr, so their precise
provider errors cannot be recovered. Later diagnostics found repeated model
catalogue refreshes returning HTTP 429, rejected WebSocket handshakes, and native
descendants continuing after their rewardkit parent timed out.

The runtime now shares an unchanged, read-only snapshot of the selected account's
cached model catalogue between coding agents and judges. Accounts without a cache
retain native discovery. Both use authenticated HTTP at the same OpenAI endpoint,
avoiding rejected WebSocket handshakes. Judges reconnect idle streams after
45 seconds within their existing 180/240-second call deadlines. A timed-out call
stops its complete process group, and native stderr is retained beside the judge
session evidence. No extra outer attempts, concurrency cap, model/reasoning
increase, prompt edits or scoring changes were introduced.

Quota windows and native turn capacity are separate. A controlled native-turn
probe on cx2 admitted 10 requests and rejected the remaining 70 with
`turn_rate_limit_exceeded` and `Retry-After: 60`, despite available 5-hour and
weekly allowances. cx1 admitted all 20 probe turns, but subsequently exhausted
its workspace credits during the full benchmark. These are observations from
that session, not permanent account limits. Follow the current account evidence
in [AGENTS.md](../AGENTS.md#benchmark-commands-give-the-simple-default). Set
`ACC_CODEX_INSTANCE` to the checked account ID for the whole job; preserve the
default parallelism and finish a benchmark before switching accounts.

| Verification archive | Coverage | Outcome | Runtime |
| --- | --- | --- | --- |
| `2026-10-21_175359_2580354` | Original baseline, k5 / 80 | 23 scored; 57 infrastructure exclusions | 26m41s |
| `2026-10-21_200946_3818060` | Revised baseline, k1 / 2 | Both scored; zero rate-limit or infrastructure exclusions | 1m01s |
| `2026-10-21_201323_4061358` | Revised positive, k1 / 4, coding/debug/prompt families | 4/4 pass; zero exclusions | 4m58s |
| `2026-10-21_204826_2364218` | Revised full baseline, k5 / 80 | 40 scored; 39 rate-limited; one infrastructure timeout; stopped after workspace-credit depletion | 4m57s |
| `2026-10-21_224913_2480764` | Final baseline after cx1 capacity reset, k5 / 80 | All 80 scored; zero rate-limit or infrastructure exclusions | 4m35s |

All revised runs used Codex for coding and judging with `gpt-6-luna` at low
reasoning. The final baseline retained 80 concurrent trial slots. Its archive
contains all five attempts for each of the 16 tasks, all 240 expected Codex judge
decisions, the programmatic checks, and 326 native low-reasoning contexts. Judge
prompts and configurations are byte-identical to the original baseline; the
runtime matches the frozen candidate used for the positive smoke. Standalone
checks passed: 109 judge, 15 harness, 39 archive, instruction-routing checks,
and saved public normal/timeout/catalogue regressions. Archives and the existing
results index remain under `evals/runs/`; earlier results were preserved.
The full workload completed without exclusions in 275.4 seconds, compared with
1600.9 seconds for the original timeout-heavy baseline. This verifies observed
runtime without reducing parallelism. The accounts differed, so the comparison
does not isolate the speed contribution of the runtime changes. Selecting an
account with current native turn capacity remains necessary; the runtime cannot
increase provider capacity or restore depleted credits. Earlier blocked runs and
small smoke timings are not counted as full-load acceptance.

The later baseline `2026-10-21_233411_1542345` exposed a separate citation
validation defect: 78 trials scored and two were excluded as
`judge_inconsistent`. The calculator and greeter testing judges correctly
reported missing tests, but the validator treated a citation's closing
parenthesis or following explanation as Python source. Both attempts were
rejected despite their genuine NO verdicts. The validator now requires the
complete actual source line before accepting surrounding citation punctuation
and prose. Fabricated lines, wrong line numbers and additional valid Python
statements still request reinspection; semantic judging is unchanged.

Saved public replays of both original source/reply pairs now retain the same NO
on the first backend invocation. The standalone judge checks pass **117/117**,
including prose-boundary and fabricated-quote controls. The real focused
baseline `2026-10-21_234610_2416492` scored both tasks without exclusions in
1m06s. Positive smoke `2026-10-21_234743_2522585` also scored both without
exclusions in 2m26s: calculator passed, while greeter retained a genuine SRP NO
for converting arguments after parsing. These outcomes are not relabeled.

The full repaired baseline `2026-10-21_235042_2725514` scored **80/80 trials,
zero rate-limit and infrastructure exclusions, in 4m28s**, compared with 5m10s
for the two-exclusion run. Both used cx1, Codex 0.163.0, `gpt-6-luna` with low
reasoning and 80 concurrent trial slots. The audit checked all 16 tasks with
five attempts each, all 240 Codex judge decisions and required programmatic
results, frozen runtime copies, and byte-identical judge prompts/configuration.
Observed elapsed times include model sampling variance; no deadline, concurrency
or additional model stage was introduced. Original archives and index values
remain unchanged, and the repaired archives are retained in `evals/runs/`.

`--skills` selects the Harbor skills and corresponding verifier judges;
positive jobs install the selected skill bodies, while baseline jobs omit them.
`workflow` requires explicit selection. Generated task instructions explain
that `/Projects/app` is the writable Git checkout and `/app` resolves to it.
Creation tasks may start empty; agents are authorized to create the requested
files there and must finish implementation before reporting delivery. Baseline
and positive jobs receive the same workspace setup. Verifier task context keeps
the unmodified original coding request.
An initial file search with no matches or exit status 1 is expected in an empty
creation checkout; continue by creating the authorized files. The counter task
explicitly uses one process-local value initially zero, retained across calls
to increment, decrement, get and set. This clarification matches its oracle.

For a local content deployment without starting a benchmark, run
`./sync_tasks.sh` followed by `./sync_judges.sh testing` from `evals/`.
They rebuild ignored `.generated/tasks/` copies and copy the selected judge
and shared verifier. `TASKS_DIR` can target a specific generated task directory.
Do this when no benchmark is running; the benchmark wrapper also regenerates
its own isolated job copies from canonical source when a new run starts.

The [SRP skill](../programming_prompt_rewritten_with_evals/prompts/programming-skills/srp/SKILL.md)
also guides focused edits: save the ownership layout with the first working
slice, extend its existing helpers and command path, and preserve responsibilities as requirements
change. The `todo`, `bank`, and `stats` benchmark prompts repeatedly revise
earlier behavior as well as adding commands. Each stage requires public-entrypoint
checks and a working commit; the SRP judge receives historical source and diffs
to assess unnecessary churn alongside the final function structure. A justified
local extraction is allowed, and diff size alone is not the score.
Before introducing another operation, compare its decisions with existing
owners and extract any shared classification, calculation or validation once.
Keep operation labels and effects in their respective owners. Successful token
conversion establishes representability; operation-specific sign, magnitude,
finite-value and integral-value requirements stay in validators called by operations,
including historical revisions before a later requirement changes acceptance.

Semantic judges receive the actual source, function boundaries, workflow plan,
and reachable commit history. A verdict that contradicts its own reason or
bounded source/plan evidence is retried once; both raw attempts remain in the
archived reward details. Unresolved inconsistent judgments and provider/auth
failures are reported as infrastructure exclusions. Check the archive as well
as the aggregate score: a reported pass can still miss a real artifact defect.
An empty Python source listing supports a missing-submission failure; mentioning
the requested filename alone does not make that verdict inconsistent.

Testing judges receive numbered current Python source and saved runner
documentation/configuration. Runner documents are capped at eight files, 8 KB
per file and 24 KB total. Additional AST evidence, bounded to 12 KB, identifies
current equality assertions and the statements immediately following expected
exceptions. Authored Python in hidden directories such as `.checks/` is included; known VCS,
dependency, cache and linked-worktree directories and paths outside the
submission remain excluded. Up to four recent completed coding commands from Harbor's Codex
JSONL log add at most 10 KB, including command/output heads and tails, exit
codes, literal runner-summary lines and later file-change positions. The
summaries preserve results when printed source follows a run.
Truncation and missing evidence are identified; reading
these artifacts runs no submitted command. Shell edits and later changes still
need inspection before applying an earlier result to current source. Edits,
execution and a commit can occur in that order within one shell command; a
subsequent commit alone does not invalidate execution of its unchanged files.

Recorded coding executions can resolve a judge's execution question without
another run; optional isolated execution addresses a remaining material concern.
Missing judge execution alone cannot fail adequate runnable checks. A cited
quoted current expectation absent from the cited files' literal assertions
triggers the existing bounded retry; dynamic expected expressions and historical
claims remain semantic judgments. Runner documents and tool traces are untrusted
evidence, and a zero exit code alone does not establish assertion coverage.
Testing no verdicts with submitted Python quote one to three exact source lines
as `Citation: relative/path.py:LINE | exact source line`, or
`Citation: HASH:relative/path.py:LINE | exact historical source line`. The gate
compares path, line and text with the current file or named Git blob. Missing
or mismatched quotes use the same one-retry budget; persistent inconsistency
is a judge infrastructure exclusion. A matching quote does not establish its
semantic claim, and this gate never awards an automatic pass. Empty submissions
can fail on their missing evidence without quoting a nonexistent file.
Worktree-check instructions are supplied only to judges whose criteria use that
evidence. No task markers, expected feature counts or automatic passing scores
are introduced.

Codex and Claude judge inputs and full backend responses are retained in each
raw Harbor trial's `verifier/` directory as
`judge-evidence-<skill>-<agent>-prompt.md` and
`judge-evidence-<skill>-<agent>-raw-rewardkit.json`. A reliability retry adds
`-prompt-retry.md` and `-raw-rewardkit-retry.json` artifacts. The normal reward
details keep bounded excerpts; these separate artifacts preserve complete
input/response evidence without adding LLM calls or reward columns. They are
not execution transcripts. Codex judge session JSONL, when present, is also
retained under `judge-evidence-<skill>-codex-sessions/` before temporary home
cleanup, allowing later inspection of actual judge tool calls. Credential and
configuration files are excluded. Existing archives are not rescored by a source
edit, and retention adds no judge calls or reward columns.

Function contracts cover authored tests, fixtures and assertion helpers as well
as program functions. Selected commenting requires purpose and same-line
`Parameters:`/`Returns:` meanings. Selected logging requires each function's own
first named-parameter print and complete normal-exit print, including `None` on
fallthrough. Redact secrets and private messages, and send diagnostics to
stderr when stdout carries results. Source inspection checks these obligations.
Passing assertions alone cannot verify them. Selected SRP keeps raw parsing
and conversion in the parser and business
validation/state updates in operation helpers, with a thin public dispatcher.

The testing judge assesses the complete saved contract in one binary verdict,
using current numbered source, relevant historical revisions and coding traces.
It no longer generates a question per raise or rejection block. Existing source,
trace and citation evidence helpers remain available. SRP requires
`parsing_dispatch`, `domain_validation`, and `shared_decisions` to all pass.
A missing trace is an
explicit verification limit, not evidence that code preceded tests. Required early
rejections remain valid until the capability that replaces them, and a current
query upgrade to an older test body belongs to the query's current Feature.
Findings must identify a concrete violated rule with authentic evidence.
The testing judge inspects recorded execution; it does not run or edit submissions.
The new single-criterion detail schema differs from historical expanded testing
results; do not claim direct per-criterion comparability or rescore old archives.

Testing completes each Feature's saved checks → baseline → implementation
→ cumulative pass before saving the next Feature's checks. Commands belonging
to one capability stay together. Saving every capability's checks up front
bundles the cycles. A baseline failure on the current missing behavior is expected.

Mutable rejection checks establish state through successful public mutations and
immediately assert public values and required history inside each rejection loop.
A seed before the loop can cover its iterations. Valid empty queries observe
emptiness through their asserted exception; required empty-state mutation failures
retain empty fixtures and assert available reads. A new query upgrades older
rejection bodies too, including helper callers whose optional read would otherwise
be skipped. Expected values come from the contract and preceding calls.
Judge calibration on saved answers does not measure a fresh coding pass rate;
retain the original archived rewards and report remaining explanation errors.

The original task and selected policy define testing requirements. Generated
README restrictions and implementation guards cannot add required rejection cases.
Coverage is the union of saved checks and called helpers: shared blank/unknown
checks need not be copied into each test, and invalid numeric text needs a
representative for each operand rather than every spelling. Literal expected
results and calculations from known fixture inputs are independent; copying an
unchecked actual result into the expected baseline is not.

Testing evidence includes current numbered source, saved runner documentation and
a compact action timeline. Each command is rendered once with its observed status,
bounded output and literal runner summaries, including failures hidden in output
middles. Full raw transcripts and named historical-source lookup remain available.
Bulk Git histories, workflow plans and duplicate syntax/raise inventories are not
inlined for testing. Other judges retain their existing evidence routes. Missing
or shortened evidence must be inspected or disclosed, rather than scored as an
invented source defect. Public aggregates are valid when they are the only value
view; their limits do not create an unavailable per-resource getter.

An explicit no-test instruction takes precedence over execution and calibration
steps. Such a repair may use saved source/log analysis and static review; report
that limit and make no new benchmark pass-rate or runtime-verification claim.

The docs verifier requires the requested public API in the root README;
internal checking helpers do not become additional product entrypoints.

Debug/testing judges receive verifier-owned original failure logs in
`tests/task-logs/`; agent-editable logs cannot redefine expected results.
Debug requires a saved public regression before repair. `debug_logs` alone adds
no regression or commit obligation. The separate `debug_behavior` judge executes
immutable public behavior contracts. Worktree and docs remain programmatic.

Codex semantic judges stream full prompts through file-backed stdin to avoid
Linux argument limits. Archived prompt/backend evidence remains independent of
coding execution transcripts. These runtime mechanisms and public task contracts
were not changed in the simplification.

The October 15 SRP revision was **v0.0.62**.

Verification uses Codex for both coding and judging, with `gpt-6-luna` and `low`
reasoning. The last complete full run,
`2026-10-15_235102_3772959`, recorded SRP 23/24 with no exclusions.
Semantic judgments remain fallible;
authentic citations prove quoted text, not the conclusion drawn from it.

## Log reading and debugging

[`debug_logs`](../programming_prompt_rewritten_with_evals/prompts/programming-skills/debug_logs/SKILL.md)
preserves the existing read-logs-first policy. The separate
[`debug`](../programming_prompt_rewritten_with_evals/prompts/programming-skills/debug/SKILL.md)
skill guides diagnosis, reproduction, focused repair and verification. When a
failure affects one instance, compare its effective settings with a working
instance, including overrides that survive restart. Verify the shared fix
through the public interface on both instances and check for side effects.

The [dedicated repair cases](../programming_prompt_rewritten_with_evals/evals/debug-prompts/README.md)
cover timezone/date conversion, cache results crossing tenant boundaries, and
stock mutation after a rejected reservation. More complex cases combine atomic
multi-item orders and retries, cache expiry and mutation invalidation, or UTC
booking conflicts and failed-move rollback. Each ships a genuinely broken
program and a public contract. Agents discover executed original failures in
the project-root `.log/failure.log`; judges retain an independent original in
`tests/task-logs/`. The semantic judge checks the repair and available
chronological evidence. A separate `debug_behavior` judge executes immutable
public-call sequences, including varied inputs and immediate observations after
rejections. Editing the supplied logs cannot redefine expected behavior.

For a future dedicated repair run, select `--skills debug --suite debug` through
`run_benchmark.sh` after checking current quotas and the chosen auth home.
No fixed account ID is prescribed here.

`--tasks debug-clock` narrows that run to one case. Selecting only `debug`
without `--suite` or `--tasks` also chooses the repair family. A mixed selection
of `debug` and coding skills includes both families by default, in isolated
trials within one Harbor job per harness. Coding and debug trials can run at
the same time from one console, sharing the concurrency ceiling and automatic
launch guard. Each trial receives only its family's applicable instructions
and judges. No second console or extra flag is required; the existing mixed
skill command enables this for both baseline and positive runs. Run baseline
and positive wrappers sequentially. Other-skill runs
neither prepare nor execute the new debug fixtures. `--suite coding` selects
existing tasks; `--suite all` explicitly selects both families. Incompatible
skill/task selections fail before account preflight or Docker work. Baselines
use the same tasks and judges while omitting skill instructions.

Fixture certification runs before debug task materialization. From the project
root it can also be invoked directly:

```bash
python3 programming_prompt_rewritten_with_evals/evals/verify_debug_fixtures.py
```

Accepted options are `--root PATH` for an alternative fixture tree and
`--refresh-logs` to explicitly regenerate captures after an intentional change.
Certification rejects passing seeds, stale captures and failing reference
repairs. It checks each reference twice with fresh state. There are 539 public
assertions in 26 independent sequences; no source tokens score correctness.
`sync_tasks.sh [TASK ...]` materializes a selected set, or both families when no
names are supplied. `sync_judges.sh [SKILL ...]` respects task families and
leaves unrelated cases intact during a partial sync.

The complex fixtures retain these public entrypoints and accepted commands:
`orders.py:run_orders(command)` accepts `reserve`, `cancel`, `order`, `stock`
and `history`; `cache.py:run_catalog(command)` accepts `get`, `set`, `drop`
and `list`; `scheduler.py:run_schedule(command)` accepts `book`, `move`,
`cancel` and `list`. Their [case documentation](../programming_prompt_rewritten_with_evals/evals/debug-prompts/README.md)
links the full operand and result contracts and records the calibration results.

The behavioral runner is
`verifier/check_debug_behavior.py --repo PATH --cases CONTRACT.json --output REWARD.json`
when run from `evals/`. `--cases` defaults to `/tests/debug-cases.json` inside
Harbor; `--output` is optional for direct inspection. Each sequence runs in its
own subprocess with a timeout. Results and captured function output are retained
beside the reward file. The runner cannot pass an empty or missing contract.
