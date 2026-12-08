#!/usr/bin/env bash
# Run rewritten-prompt Harbor jobs with clean, version-pinned coding agents.
#
# Each new instance installs the committed CLI pins (codex-version.txt,
# claude-version.txt, grok-version.txt). Pass --pin-refresh (or set
# HARNESS_PIN_REFRESH=1) to look up the newest stable CLI (npm latest for
# Codex and Claude Code, Grok stable channel) and install that instead;
# without it the committed pins are never overridden from the live channel.
# Lookups are tiny HTTP GETs — they do not call an LLM.
#
# Harnesses: Codex (`codex`), Claude Code (`cc`), and Grok CLI (`grok`).
# Omit --harness to run Codex and Claude Code. Defaults:
#   codex → openai/gpt-6-luna @ reasoning_effort=low
#   cc    → claude-opus-5       @ reasoning_effort=low (Claude CLI --effort)
#   grok  → grok-4.6            @ reasoning_effort=low (Grok CLI --reasoning-effort)
#
# Harness aliases, models, mounts, and pin files live in
# harbor_agents/harness_spec.py — do not add another case ladder here.
#
# Edit surfaces:
#   ../prompts/programming-skills/<skill>/SKILL.md
#   judges/<skill>/prompt.md
#   coding-prompts/<task>.md
#
# Flag format — one style for every parameter: a long, double-dashed,
# kebab-case flag followed by its value, `--skills commits,srp`. The
# `--skills=commits,srp` spelling is the same flag for scripted callers.
# Bare `harness=codex`, single-dash `-skills=…`, and camelCase `--evalAgent`
# are rejected with the canonical flag (see lib/parse_flags.sh). Switches:
# --install-only, --pin-refresh / --no-pin-refresh, --baseline,
# --run-separately. Value flags: --harness, --eval-agent, --eval-agent-model,
# --eval-agent-reasoning-effort, --skills, --tasks, --concurrency. Anything else (`-k 5`,
# `--ak …`, or whatever follows `--`) is passed through to Harbor.
#
# Usage (from this directory):
#   ./run_benchmark.sh
#   ./run_benchmark.sh --harness codex
#   ./run_benchmark.sh --harness cc
#   ./run_benchmark.sh --harness grok
#   ./run_benchmark.sh --harness both --skills srp,commenting --run-separately -k 5
#   ./run_benchmark.sh --baseline --skills srp,commenting -k 5
#   ./run_benchmark.sh --skills srp,logging -k 2
#   ./run_benchmark.sh --skills srp,worktree --tasks bank,stats -k 2
#   ./run_benchmark.sh --install-only --harness grok
#   ./run_benchmark.sh --no-pin-refresh --install-only --harness codex
#   ./run_benchmark.sh --harness codex --eval-agent cc,codex
#   ./run_benchmark.sh --harness cc --eval-agent grok --eval-agent-model grok-4.6 \
#       --eval-agent-reasoning-effort low
#
# Trial count (rule of thumb): harnesses × tasks × -k. Example: one harness,
# 5 tasks, -k 5 → 25 trials. --run-separately does not multiply jobs: one
# Harbor job, same trial count. Combined Pass ANDs every selected skill;
# separately scores each skill independently (Pass is not AND). --eval-agent
# does not multiply trials; it reruns the LLM judge on each trial
# (serialized unless EVAL_JUDGE_WORKERS > 1).
#
# Parallel terminals: each Harbor trial is a Docker container on the default
# bridge (task-template `network_mode: bridge`). That avoids Docker IPAM's
# ~28 user-defined /16 slots. Leftover ``*__env-main`` images plus BuildKit
# cache still fill the disk; docker_networks.py prunes leftover containers
# and empty nets (keeps images and BuildKit cache).
# The requested ceiling is all trials unless --concurrency or a configured
# capacity cap lowers it. The automatic launch guard uses that full ceiling,
# holding new containers only when active agents' remaining time is within
# measured setup p95 plus one polling interval. Waiting occurs before
# container setup and does not consume the waiting trial's execution budget.
# Harbor -n is not a user flag. Harbor retries ApiRateLimitError (too many
# requests) with backoff instead of dropping those trials. Run one wrapper
# at a time; admission pacing is scoped to that Harbor job.
# EVAL_LLM_MAX_CONCURRENT=20 serializes overlapping jobs to one proven -k 20
# wave. EVAL_LLM_MAX_CONCURRENT=2 restores the old quota-safe cap.
# --run-separately is one Harbor job; skill Pass is independent (not AND).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
ORIGINAL_ARGV=("$@")

CODEX_VERSION_FILE="$SCRIPT_DIR/codex-version.txt"
CLAUDE_VERSION_FILE="$SCRIPT_DIR/claude-version.txt"
GROK_VERSION_FILE="$SCRIPT_DIR/grok-version.txt"
if [[ ! -f "$CODEX_VERSION_FILE" ]]; then
  echo "Missing Codex version pin: $CODEX_VERSION_FILE" >&2
  exit 1
fi
if [[ ! -f "$CLAUDE_VERSION_FILE" ]]; then
  echo "Missing Claude Code version pin: $CLAUDE_VERSION_FILE" >&2
  exit 1
fi
if [[ ! -f "$GROK_VERSION_FILE" ]]; then
  echo "Missing Grok CLI version pin: $GROK_VERSION_FILE" >&2
  exit 1
fi
CODEX_VERSION="$(tr -d '[:space:]' <"$CODEX_VERSION_FILE")"
CLAUDE_VERSION="$(tr -d '[:space:]' <"$CLAUDE_VERSION_FILE")"
GROK_VERSION="$(tr -d '[:space:]' <"$GROK_VERSION_FILE")"
if [[ -z "$CODEX_VERSION" ]]; then
  echo "Empty Codex version pin: $CODEX_VERSION_FILE" >&2
  exit 1
fi
if [[ -z "$CLAUDE_VERSION" ]]; then
  echo "Empty Claude Code version pin: $CLAUDE_VERSION_FILE" >&2
  exit 1
fi
if [[ -z "$GROK_VERSION" ]]; then
  echo "Empty Grok CLI version pin: $GROK_VERSION_FILE" >&2
  exit 1
fi

export PYTHONPATH="$SCRIPT_DIR${PYTHONPATH:+:$PYTHONPATH}"
HARNESS_SPEC="$SCRIPT_DIR/harbor_agents/harness_spec.py"
CODEX_ACCOUNT="$SCRIPT_DIR/harbor_agents/codex_account.py"
REFRESH_VERSIONS="$SCRIPT_DIR/harbor_agents/refresh_versions.py"
DOCKER_NETWORKS="$SCRIPT_DIR/docker_networks.py"
_docker_slot_holder=""

# Harbor output stays inside the run archive (evals/runs/<stamp>/harbor).
# Export JOBS=... only to override that; the default is no longer /tmp.
JOBS_FROM_ENV="${JOBS:-}"
# Unique per invocation so a shared/reused $JOBS dir never collides on Harbor
# job names (FileExistsError) or archive dirname when terminals run in parallel.
RUN_STAMP="$(date +%Y-%m-%d_%H%M%S)_$$"
RUNS_ROOT="${RUNS_ROOT:-$SCRIPT_DIR/runs}"
SKILLS_ROOT="$SCRIPT_DIR/../prompts/programming-skills"
JUDGES_ROOT="$SCRIPT_DIR/judges"
CODING_PROMPTS_DIR="$SCRIPT_DIR/coding-prompts"
DEBUG_PROMPTS_DIR="$SCRIPT_DIR/debug-prompts"
TASKS_DIR="$SCRIPT_DIR/.generated/tasks"

source "$SCRIPT_DIR/lib/parse_flags.sh"
source "$SCRIPT_DIR/lib/docker_slots.sh"
source "$SCRIPT_DIR/lib/harness_cli.sh"
source "$SCRIPT_DIR/lib/skills_tasks.sh"
source "$SCRIPT_DIR/lib/auth_tokens.sh"
source "$SCRIPT_DIR/lib/job_config.sh"
source "$SCRIPT_DIR/lib/prepare_tasks.sh"
source "$SCRIPT_DIR/lib/archive_run.sh"
source "$SCRIPT_DIR/lib/harbor_invoke.sh"
source "$SCRIPT_DIR/lib/diagnose_job.sh"
source "$SCRIPT_DIR/lib/run_jobs.sh"
trap on_eval_shell_exit EXIT

echo "Committed CLI fallbacks: Codex $CODEX_VERSION | Claude Code $CLAUDE_VERSION | Grok $GROK_VERSION" >&2
echo "Run stamp: $RUN_STAMP" >&2
echo "PYTHONPATH includes: $SCRIPT_DIR" >&2

INSTALL_ONLY=0
PIN_REFRESH=0
BASELINE=0
RUN_SEPARATELY=0
SKILLS_ARG=""
TASKS_ARG=""
SUITE_ARG=""
CONCURRENCY_ARG=""
HARNESS_ARG=""
EVAL_AGENT_ARG=""
EVAL_AGENT_MODEL_ARG=""
EVAL_AGENT_EFFORT_ARG=""
HARBOR_ARGS=()

# Canonical flag format lives in lib/parse_flags.sh: --flag value.
BENCHMARK_HARNESS_CHOICES="$(python3 "$HARNESS_SPEC" choices)"
parse_benchmark_flags "$@" || { rc=$?; [[ $rc -eq 10 ]] && exit 0; exit 1; }

# User -n / --n-concurrent is ignored; use --concurrency to override the default.
strip_user_harbor_n_concurrent HARBOR_ARGS

_norm_out="$(normalize_harness "$HARNESS_ARG")" || exit 1
mapfile -t SELECTED_HARNESSES <<< "$_norm_out"
unset _norm_out
echo "Selected harness(es): ${SELECTED_HARNESSES[*]}" >&2

# Empty --eval-agent → inherit the coding harness for each job. Explicit
# values use the same aliases/groups as --harness (comma lists, both, all).
_eval_out="$(python3 "$HARNESS_SPEC" eval-agents "$EVAL_AGENT_ARG")" || exit 1
SELECTED_EVAL_AGENTS=()
if [[ -n "$_eval_out" ]]; then
  mapfile -t SELECTED_EVAL_AGENTS <<< "$_eval_out"
fi
unset _eval_out
if [[ ${#SELECTED_EVAL_AGENTS[@]} -eq 0 ]]; then
  echo "Eval agent: inherit coding harness (same CLI as --harness)" >&2
else
  echo "Eval agent(s): ${SELECTED_EVAL_AGENTS[*]}" >&2
fi
if [[ -n "$EVAL_AGENT_MODEL_ARG" ]]; then
  echo "Eval agent model override: $EVAL_AGENT_MODEL_ARG" >&2
fi
if [[ -n "$EVAL_AGENT_EFFORT_ARG" ]]; then
  echo "Eval agent reasoning effort override: $EVAL_AGENT_EFFORT_ARG" >&2
fi
# Fail fast on zip/length/effort errors before Harbor starts.
if [[ ${#SELECTED_EVAL_AGENTS[@]} -gt 0 ]]; then
  _eval_csv="$(IFS=','; printf '%s' "${SELECTED_EVAL_AGENTS[*]}")"
  python3 "$HARNESS_SPEC" eval-models "$_eval_csv" "$EVAL_AGENT_MODEL_ARG" >/dev/null || exit 1
  python3 "$HARNESS_SPEC" eval-efforts "$_eval_csv" "$EVAL_AGENT_EFFORT_ARG" >/dev/null || exit 1
  unset _eval_csv
else
  for _h in "${SELECTED_HARNESSES[@]}"; do
    python3 "$HARNESS_SPEC" eval-models "$_h" "$EVAL_AGENT_MODEL_ARG" >/dev/null || exit 1
    python3 "$HARNESS_SPEC" eval-efforts "$_h" "$EVAL_AGENT_EFFORT_ARG" >/dev/null || exit 1
  done
  unset _h
fi

_skills_out="$(resolve_skills "$SKILLS_ARG")" || exit 1
mapfile -t SELECTED_SKILLS <<< "$_skills_out"
unset _skills_out
echo "Selected skill(s): ${SELECTED_SKILLS[*]}" >&2

_tasks_out="$(resolve_tasks "$TASKS_ARG")" || exit 1
mapfile -t SELECTED_TASKS <<< "$_tasks_out"
unset _tasks_out
echo "Selected coding task(s): ${SELECTED_TASKS[*]}" >&2

# Ask Codex's account endpoint before Docker/Harbor fan-out. Rolling-window
# percentages and workspace credit state are separate fields; authentication
# alone cannot prove the selected account can start an LLM turn. This read does
# not consume a turn or an available one-time reset credit.
if [[ "$INSTALL_ONLY" -eq 0 ]]; then
  _codex_required=0
  for _h in "${SELECTED_HARNESSES[@]}" "${SELECTED_EVAL_AGENTS[@]}"; do
    if [[ "$_h" == "codex" ]]; then
      _codex_required=1
      break
    fi
  done
  if [[ "$_codex_required" -eq 1 ]]; then
    python3 "$CODEX_ACCOUNT" preflight || exit $?
  fi
  unset _codex_required _h
fi

# Install the committed pins unless --pin-refresh / HARNESS_PIN_REFRESH=1
# explicitly enables the live-channel lookup (tiny registry GETs, no LLM).
if [[ "$PIN_REFRESH" -eq 0 ]]; then
  python3 "$REFRESH_VERSIONS" --offline >&2
else
  HARNESS_PIN_REFRESH=1 python3 "$REFRESH_VERSIONS" >&2
fi
CODEX_VERSION="$(python3 "$HARNESS_SPEC" version codex)"
CLAUDE_VERSION="$(python3 "$HARNESS_SPEC" version cc)"
GROK_VERSION="$(python3 "$HARNESS_SPEC" version grok)"
echo "Instance CLI versions: Codex $CODEX_VERSION | Claude Code $CLAUDE_VERSION | Grok $GROK_VERSION" >&2

if [[ -z "${EVAL_LLM_MAX_CONCURRENT:-}" ]]; then
  echo "LLM trial ceiling: unset; full configured capacity with measured deadline headroom (no launch ramp-up)." >&2
else
  echo "LLM trial cap: EVAL_LLM_MAX_CONCURRENT=$EVAL_LLM_MAX_CONCURRENT (coding trials live on this machine)" >&2
fi
echo "Judge workers: EVAL_JUDGE_WORKERS=${EVAL_JUDGE_WORKERS:-4}" >&2
reclaim_docker_leftovers

# --- install-only path uses a minimal generated config ---
if [[ "$INSTALL_ONLY" -eq 1 ]]; then
  init_run_archive "install"
  SELECTED_SKILLS_FOR_JOB=("${SELECTED_SKILLS[@]}")
  "$SCRIPT_DIR/sync_tasks.sh" "${SELECTED_TASKS[@]}"
  for install_harness in "${SELECTED_HARNESSES[@]}"; do
    install_version="$(harness_cli_version "$install_harness")"
    install_job_name="$(harbor_job_name "${install_harness}-install-$install_version")"
    install_tasks_root="$(prepare_job_tasks "$install_job_name" "${SELECTED_SKILLS[@]}")"
    collect_artifact_flags
    install_config="$JOBS/harbor.${install_job_name}.yaml"
    write_job_config "$install_harness" "$install_config" "$(skills_yaml_block "$SKILLS_ROOT/${SELECTED_SKILLS[0]}")" "$install_tasks_root"
    echo "Reinstalling/verifying $install_harness @$install_version inside the task environment" >&2
    if harbor_uses_per_trial_networks; then
      acquire_docker_slots "${RUN_STAMP}:${install_job_name}" 1 >/dev/null
    elif harbor_uses_docker_env; then
      acquire_docker_slots "${RUN_STAMP}:${install_job_name}" 1 _install_slots ignore-ipam >/dev/null
    fi
    run_harbor_for_harness "$install_harness" \
      -c "$install_config" \
      -o "$JOBS" \
      "${ARTIFACT_FLAGS[@]}" \
      --install-only \
      --job-name "$install_job_name" \
      "${HARBOR_ARGS[@]}"
    release_docker_slots
  done
  reclaim_docker_leftovers
  exit 0
fi

"$SCRIPT_DIR/sync_tasks.sh" "${SELECTED_TASKS[@]}"
TASK_COUNT="$(list_task_dirs | wc -l | tr -d ' ')"
echo "Discovered $TASK_COUNT coding task(s) under $TASKS_DIR" >&2

# Estimate total trials for the user. --run-separately does not multiply
# by skill count (one Harbor job; independent skill Pass).
HARNESS_FACTOR=${#SELECTED_HARNESSES[@]}

if [[ "$BASELINE" -eq 1 ]]; then
  RUN_MODE_LABEL="baseline"
else
  RUN_MODE_LABEL="positive"
fi
init_run_archive "$RUN_MODE_LABEL"

ESTIMATED_TRIALS=$((HARNESS_FACTOR * TASK_COUNT * ATTEMPTS_PER_TASK))
echo "Estimated trials ≈ $ESTIMATED_TRIALS (= $HARNESS_FACTOR harness(es) × $TASK_COUNT task(s) × $ATTEMPTS_PER_TASK attempts)." >&2

for HARNESS in "${SELECTED_HARNESSES[@]}"; do
  echo "======== harness=$HARNESS ========" >&2
  run_jobs_for_harness "$HARNESS"
done

if [[ ${#SELECTED_HARNESSES[@]} -gt 1 ]]; then
  echo "Combined categorized summary across all jobs in $JOBS:" >&2
  if [[ "$BASELINE" -eq 1 ]]; then
    capture_print_summary "$JOBS" "baseline-all" "${SELECTED_SKILLS[*]}"
  else
    capture_print_summary "$JOBS" "positive-all" "${SELECTED_SKILLS[*]}"
  fi
fi
archive_finalize
