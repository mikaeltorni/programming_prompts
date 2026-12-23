# Prompt Evaluation History

Back to the [Programming Prompts README](../README.md).

Dated benchmark results and policy revisions, kept so that earlier scores can be traced. Each result applies to the prompt version named beside it.

## testing skill

Revision v0.1.115 scored **32/32 (100%)** across all eight tasks with four
attempts each in archived run `2026-10-18_173046_2008563`. Coding and judging
used Codex `gpt-6-luna`/low on instance 2, with zero quota or infrastructure
failures. The archive confirms all 32 trials actually ran passing test suites,
collecting 142 test methods. Focused judge controls passed **21/21**; the original
15 expected verdicts remain unchanged. This result covers one frozen 32-trial sample.

The larger v0.1.115 sample `2026-10-18_174108_2620297` recorded **75/80**
with ten attempts per task and no terminal trial errors. Reviewing its five NOs
found two unfinished repairs and two suites without expected-result coverage
through the requested public function. The fifth verdict claimed a malformed-number
assertion was absent although it appears in the supplied current test body.
Original verdicts remain archived unchanged.

Revision v0.1.116 reinforced finishing repairs, testing the requested entrypoint
with expected results, and deriving corrected expectations from the contract.
Its subsequent user-run archive `2026-10-18_175752_3673349` recorded **76/80**,
with 80 completed trials and no terminal trial errors. All four failed trials'
coding and judge sessions used `gpt-6-luna`/low. Review of their saved evidence
found an obsolete decimal-transfer rejection, missing explicitly requested empty
history, public `count` coverage left at an internal class, and malformed-command
calls without asserted error returns. The judge also demanded unrequested empty
query cases and overlooked some actual public-function assertions; those reasons
do not replace the genuine gaps. Original verdicts remain unchanged.

Revision v0.1.117 aligns tests with explicit acceptance revisions, covers stated
result variants and every implemented requested form through the public entrypoint,
and requires error assertions in addition to state checks. Its paired judge credits
actual covered forms and requires extra states only when explicitly specified.
The user's next run `2026-10-18_180956_273001` recorded **39/40**, with 40 completed
trials and no terminal trial errors. Its sole failure, `bank__pTwwySW`, corrected
one obsolete rejection expectation but left another accepted decimal operation
in the shared rejection table. The final suite still failed and the agent stopped;
the judge correctly rejected it. The failed coding and judge sessions used
`gpt-6-luna`/low, and their delivered testing policy was v0.1.117.

Revision v0.1.118 reviews all related cases when correcting stale expectations,
including shared rejection tables, and identifies failing inputs in case loops.
Its user-run archive `2026-10-18_183646_1834400` recorded **61/64**, with all
64 trials completed and no terminal trial errors. Both bank NOs lack successful
whole-number transfers despite explicit preservation of that input class; the
greeter NO lacks malformed-input assertions. A nearby bank YES was also credited
for whole-number coverage absent from its saved assertions. The original raw
score and verdicts remain unchanged; 61/64 is not independently confirmed policy
compliance, and different sample sizes alone do not demonstrate improvement.

Candidate v0.1.119 makes successful coverage of newly accepted and explicitly
retained input classes clear, and replaces the final review wording to catch
missing assertions even in a passing suite. Its paired judge requires actual
success witnesses for claimed classes. Prompt-fixing revision v0.0.67 was applied
to this repair: compare recurring failures with prior edits and inspect nearby
YES witnesses before changing the responsible instructions.
At that handoff, no tests, model calls or benchmarks were run for these candidates
at the user's request. They had no verified result; 100% remains the acceptance target.
The runner and single-criterion framework are unchanged.
The refresh commands in the [skill reference](skills.md#testing) install the current candidate.

The subsequent archive `2026-10-18_184759_2545890` recorded **65/72**. Of its
seven NOs, three bank suites omit retained whole-number transfer success (one
also omits malformed numeric text), and one shop suite omits public-wrapper
`count` coverage. Three other NOs overlook existing assertions or demand extra
cases. Original verdicts remain unchanged. Focused revision v0.1.120 run
`2026-10-18_191826_143824` recorded **3/4**; its bank suite still omits whole
transfer success. These different samples do not establish a rate improvement.

Current candidate v0.1.121 explicitly requires successful whole and fractional
examples for each affected operation, then locates the actual saved assertions
before the final run. Its shorter judge distinguishes public-wrapper coverage,
input classes within mixed sequences, and final domain rules from superseded
restrictions. An experimental assertion-summary integration did not establish
reliable improvement and was discarded; no runtime/framework change is delivered.
The latest instruction prohibits tests: v0.1.121 and its judge are **unverified**.

The prompt requires completing requested work after initial inspection, checking
relevant malformed inputs, and reviewing saved assertions before the final run.
The judge grades actual assertions against the final revised contract. State
preservation needs meaningful assertions; public reads are preferred, and copied
snapshots or public results proving prior state are valid alternatives. Testing
adds no feature ledger, numeric-category matrix or prescribed read sequence.

The earlier v0.1.110 run `2026-10-18_162739_2545515` scored 28/32, with two
missing-error-check and two unfinished-work failures. Those raw verdicts remain
archived. Intermediate experiments that imposed extra test matrices or observer
methods were discarded. Scores from superseded rubrics are not directly comparable.

## prompt_engineering skill

October 21 acceptance uses one frozen prompt/judge/runtime candidate, Codex for
both coding and semantic judging, and `gpt-6-luna` with low reasoning throughout:

| Check | Result | Evidence |
| --- | --- | --- |
| Focused k1 | **2/2**, 2m41s | `2026-10-21_075003_80549` |
| k3 | **6/6**, 10m32s | `2026-10-21_134205_1770874` |
| k5 | **10/10**, 4m05s | `2026-10-21_135431_2583938` |
| Final k10 | **20/20 (100%)**, 4m52s | `2026-10-21_140245_3135198` |
| Retained judge calibration | **41/41**, all independent expectations matched | Saved real-model control replay and native-settings audit |
| Framework helpers / archive checks | **100/100**, **39/39** | Existing standalone self-checks; tested runtime hashes unchanged |

Every accepted stage has zero quota and infrastructure failures. Final k10
completed ten creation and ten repair trials, meeting the minimum 90% target and
the 100% aim. Native records confirm Luna/low in 174 contexts, with another 274
retained nested CLI headers. All twenty judges received only trusted policy in
the developer role. Each repair trial retained the three independent references
and all seven supplied wrong controls. All nine configured harness families
received v0.0.87 and passed the native status check. Testing v0.1.121 and its
judge are unchanged.

[AGENTS.md](../AGENTS.md) authorizes switching freely among configured Codex accounts
without confirmation, even when an earlier instruction named an initial account.
Check both quota windows and the authentication home, use an available account,
and finish one benchmark before switching. The accepted k3 used cx2; k5 and final
k10 used replenished cx1 after cx2 showed higher latency. Account selection did
not change the candidate, model, reasoning or harness.

Superseded and quota-blocked archives remain separate from accepted results.
Earlier cx1 run `2026-10-21_075429_378713` scored two trials and blocked four with
native `usage_limit_exceeded` errors; it does not establish k3 coverage. Review
of the earlier v0.0.86 k5 found an evaluator that normalized malformed answers
before checking them. Its saved public replay became the 41st calibration control
and drove v0.0.87's exact-reply clarification.

Completed runs are retained in the live ignored
`programming_prompt_rewritten_with_evals/evals/runs/` archive and `RESULTS.txt`
index. Calibration requests, replies, independent verdicts, source audits and
the malformed-answer replay remain in the retained task checkout's ignored
`tmp/repair/` directory.

The public benchmark entrypoint is
`programming_prompt_rewritten_with_evals/evals/run_benchmark.sh`; add
`--skills prompt_engineering` to select only the two prompt cases. Run one
benchmark at a time. Agent verification adds `--agent-run` (raw Harbor:
`--quiet`) to suppress taskbar entries and completion speech; user-launched
commands retain normal desktop progress and announcements.

## testing and the programming suite

The [programming skills](../programming_prompt_rewritten_with_evals/prompts/programming-skills/README.md)
are independently selectable policies. Their [matching judges](../programming_prompt_rewritten_with_evals/evals/judges/README.md)
score the same behavioral requirements, without adding another policy's artifacts.
`testing` covers correct public results, relevant errors and boundaries, stateful
sequences, preservation after rejection, isolated fixtures and actual test
execution. Use existing tools or stdlib checks. Save a regression before fixing
a reported bug; ordinary creation does not require tests before each capability.
Selected workflow and commit policies own their separate implementation cycles.
Static content and project test prohibitions use direct verification.

Prompt tests are paused; see `AGENTS.md`. SRP v0.0.94 has not been tested with
model runs. When the same logic exists in three or more places, move it to one
small owner. Ordinary tasks share only logic they change; requested audits and
refactors share every confirmed copy. Archives, fixtures, generated or vendored
files, standalone fallbacks and code that only looks alike stay separate.

SRP v0.0.94 requires before and after line counts for changed source and test
files reaching 500 lines and functions reaching 80 lines on either side of
the edit. In large files, put new independent responsibilities in separate
modules. In long functions, extract independent steps on the changed path.
Identify the caller and extracted owner or explain what must stay together.
When a file exceeds 1,000 lines before or after an edit, put each new
independently maintainable step in another file, even within the same feature.
Keep only its integration in the large file. Local fixes can stay.
Follow wrappers to the implementations they call. Measure moved, private
and nested functions individually. A renamed body or a numbered chunk still
needs a clear responsibility. When a request sets a size limit, verify the
entire requested scope before reporting that every definition meets it.

Logging v0.0.15 applies redaction at every wrapper entry and exit. Protect
private prompts, command arguments, environments and returned session records
even when another function already redacts its own output. Return the original
value after printing a safe summary.

Refresh these policies with `acc pp enable -v2 --skill srp,logging` and inspect
`acc pp status --skill v2:srp,v2:logging --check`. Check the enable command's
exit status and compare each printed harness list with the intended targets.
For an open session, check the harness's loaded instructions or skill versions
separately. A session can retain an earlier snapshot.

Testing v0.1.126 groups variants that differ only in inputs and expected
results into one parameterized test or labeled loop. Start independent cases
fresh and share repeated setup across distinct scenarios. Put new independent
scenarios in a sibling test file when the suite mixes concerns or the file
exceeds 1,000 lines before or after the change. Review nested
callbacks, mocks and fixtures individually.

SRP establishes parser, operations and applicable validators before the first
application write, including a supplied mixed entrypoint's first repair. The
parser returns converted arguments; called validators own every requested
converted-value/resource acceptance rule, even with one caller. Separate
operations own calculations and stored-state mutations. Dispatch parses once
and forwards arguments unchanged. It may read/format stored state without a
getter; assigning a global or stored field is still mutation when a helper
calculates the right-hand side. Reuse genuinely identical domain decisions;
different arithmetic does not require a shared updater merely because it touches
one variable. Commenting and logging cover authored test functions and helpers
as well as application functions. Docs requires the delivered root README after
all selected Feature cycles.

The October 10, 2026 content revision shortened the policy suite by about 65%
and judge text/configuration by about 80%. It removed repeated audit procedures,
mandatory coverage inventories, literal ledger grading and testing's source-site
question expansion. The October 10 testing judge used one `testing_contract` criterion
covering that revision's obligations; immutable `debug_behavior` correctness
contracts remain separate. Static validation, actual instruction assembly and
isolated judge packaging passed. No benchmark was run for this revision, so
its effect on pass rate remains unverified and archives retain their verdicts.

The subsequent October 10 audit corrected judges that mistook read-only review
for an edit, required superseded or duplicated stateless checks, or treated
logging and numeric conversion as misplaced parsing/domain logic. SRP now receives
numbered current source and existing function-boundary evidence. That historical revision
clarified future commands, commit timing, rejection observations and worktree
names. The current testing policy above supersedes its testing chronology
requirements.
Valid bundled histories, incomplete checks and layout mismatches still fail.

Verification uses the supported `evals/run_benchmark.sh` entrypoint and archived
source, history and sessions. The final six-task Codex sample scored 5/6:
testing, worktree and SRP each passed 6/6; one bank history genuinely bundled
capabilities. The last complete default three-attempt run, before the final
clarifications, scored 22/42. Both runs had no rate limits or infrastructure
exclusions and used `gpt-6-luna`/low for coding and judging. Corrected positive
and retained negative judge replays passed, as did all 36 worktree checker cases.
These samples do not establish a complete-suite pass. Grok and Claude runtime
smokes could not authenticate; their empty-workspace verdicts are not acceptance.

The October 11 archive `2026-10-11_003606_345540` finished at 49/70 with no
rate-limit or infrastructure exclusions: commits 32/40, SRP 28/40, testing 36/40,
worktree 37/40. Its follow-up audit retained genuine bundling, missing state reads
and layout failures. Small wording changes clarify sentence boundaries, numeric
acceptance ownership and scratch placement; judges recognize exact-match parsing,
parsed-selector routing and uncalled test definitions. No tests, benchmarks or
judge replays ran for this follow-up; its effect on pass rate remains unverified.

The fast archive `2026-10-11_014743_461020` exposed genuine commit bundling and
parser ownership failures alongside judge mistakes. A small follow-up clarifies
separate cycles for same-command revisions, converted parser results, shared
validation, invoked checks and replaced expectations. SRP judging accepts valid
simple parser forms; testing coverage claims must cite the original contract.
The updated skills are applied locally; their next positive rerun remains pending.

The earlier k10 archive, `2026-10-11_022519_2732605`, scored 113/140 in 13m01s
with no quota or infrastructure exclusions. SRP scored 68/80, testing 74/80,
commits 71/80, docs 78/80, and debug plus its separate behavior contract 60/60.
Small follow-up changes clarify normalization/domain ownership, distinct
introducing commits, replacement expectations in old rejection loops and README
completion. Judges distinguish valid routing/logging/formatting, repaired
baselines, specified bounds and rejected calls; they preserve genuine bundling
failures. Docs additionally checks requested command names from the original
`/tests/task.md`, reporting unavailable command evidence when that file is absent.
The changes are delivered in `28c40e8` and `0c5af99`. Codex skill copies match
the source; the selector preserved an existing unmanaged Claude docs copy.
No tests, benchmarks or judge replays ran for this follow-up, so its new pass rate
remains unverified. Debug, worktree and scheduling were unchanged.

The earlier k10 archive, `2026-10-11_031057_869951`, scored 106/140 with zero
quota or infrastructure exclusions. SRP scored 67/80; commits 70/80; docs,
testing, worktree and commenting each 77/80; logging 79/80; debug 58/60;
the separate immutable debug behavior contract 60/60. All 140 coding and 465
judge session records used `gpt-6-luna` with low reasoning.

Every one of its 38 failed criteria across 34 trials was audited individually.
Small repairs in `13b0015` and `790b5c1` clarify complete parser ownership,
same-sentence required commands, test-method documentation, collected checks,
immediate rejection observations, final README delivery and task-tip merges.
Judges respect supplied seed code, parser composition, actual exit reachability,
original domain requirements and the final saved debug regression. Docs entrypoint
discovery excludes scratch files under `tmp/`. Genuine violations remain failures.
The changes are merged locally and applied to managed native copies. Existing
unmanaged Claude commenting, debug and docs copies were preserved. No tests,
benchmarks or judge replays ran for this follow-up; its pass rate remains
unverified. Scheduling and model/reasoning settings were unchanged.

The earlier k7 archive, `2026-10-11_103821_1615535`, scored 83/98 overall and
47/56 for commits (83.9%), with zero quota or infrastructure exclusions. All
98 coding and 325 judge session records used `gpt-6-luna`/low. Each of its nine
failed commit verdicts has a genuine violation: eight bundled capabilities,
and one stalled at an expected missing-file creation baseline. Some judge
reasons incorrectly split optional clauses or misread baseline chronology;
one related passed trial ignored an earlier merged commit's future behavior.
Small repairs in `a299960` clarify separate sentence rows, committing before the
next capability's checks, later form changes, valid creation baselines, and judging
the earliest executable occurrence across task and delivered live history.
The changes are merged and applied to managed native copies; five existing
unmanaged Claude policy copies were preserved. Archived scores remain unchanged.
No tests, benchmarks or judge replays ran, so the repaired pass rate remains
unverified. Scheduling, verifier runtime and model/reasoning settings are unchanged.

The earlier k7 archive, `2026-10-11_111226_3493815`, scored 81/98 overall in
9m24s with zero quota or infrastructure exclusions. Commits scored 49/56,
SRP 52/56 and testing 51/56. All 98 coding and 325 judge sessions used
`gpt-6-luna`/low. Its 21 failed criteria across 17 trials were audited individually:
two verdicts contradict the recorded debug baseline and allowed SRP formatting;
19 have real violations, including bundled or uncommitted capabilities, missing
rejection observations or prints, misplaced conversion and stale docstrings.
Related positive verdicts also overlooked split same-sentence commands and an
earlier SRP violation. Small repairs in `ab3aa81` clarify those boundaries and
judge the actual runner's files and chronological evidence. Six changed skills
received 0.x patch bumps and are applied to all nine harness families, including
all Codex accounts and Claude. Archived scores remain unchanged. No tests,
benchmarks or judge replays ran; the repaired pass rate remains unverified.
Models, reasoning, runtime, scheduling and immutable behavior checks are unchanged.

The latest k10 archive, `2026-10-13_205215_3860584`, scored 109/140 overall
with zero quota or infrastructure exclusions. All 140 coding and 463 judge
sessions used `gpt-6-luna`/low. Its 33 failed criteria across 31 trials were
audited individually. Two clear judge errors concern an identical README copy
hiding a merged task commit and a caller already printing its own result.
Most failures are genuine: bundled capabilities, stale docstrings, incomplete
parsers, missing rejection observations or misplaced task files. Twelve focused
commits from `ca646c1` through `6dc89ce` repair the responsible policies and judges;
eight changed skills received 0.x patch bumps and are current in all nine harness
families. Archived scores remain unchanged. No tests, benchmarks or judge replays
ran, so the new pass rate and changed worktree checker's execution remain
unverified. Scheduling, models, reasoning and immutable behavior checks are unchanged.

ACC's existing default set is `commits`, `worktree`, `workflow`, `docs`, `testing`,
`srp`, `commenting`, `logging`, `debug`. Benchmark discovery excludes opt-in
`workflow` and `debug_logs`; `logging-vague` remains a control. Benchmark defaults
add `prompt_engineering` for its two prompt cases. Dedicated repair trials receive
`debug`; prompt trials receive only `prompt_engineering`; the remaining selected
policies apply to coding tasks. Native runtime selections remain unchanged.
Acceptance uses `gpt-6-luna` with low reasoning for both coding and judging.
Before any future Codex benchmark command, verify every configured instance's
current 5-hour and weekly quota and the chosen auth home; old instance examples
are not evidence of available quota. Follow [AGENTS.md](../AGENTS.md) and the
[evaluation README](../programming_prompt_rewritten_with_evals/evals/README.md).
