#!/usr/bin/env bash
# Self-test for credential stripping in auth_tokens.sh / harbor_invoke.sh.
# Usage: bash lib/self_test_tokens.sh   (silent, no Docker, no LLM, no network)
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EVALS_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
export HARNESS_SPEC="$EVALS_DIR/harbor_agents/harness_spec.py"
source "$SCRIPT_DIR/auth_tokens.sh"
source "$SCRIPT_DIR/harbor_invoke.sh"

fails=0
check() { # $1 label, $2 expected, $3 actual
  if [[ "$3" == "$2" ]]; then
    echo "PASS $1"
  else
    echo "FAIL $1 (expected: $2, got: $3)"
    fails=$((fails + 1))
  fi
}

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

# --- network_tokens_allowed: only none/private allow credentials ---
HARNESS_NETWORK_MODE=public network_tokens_allowed && rc=0 || rc=1
check "tokens_denied_public" 1 "$rc"
HARNESS_NETWORK_MODE=none network_tokens_allowed && rc=0 || rc=1
check "tokens_allowed_none" 0 "$rc"
HARNESS_NETWORK_MODE=private network_tokens_allowed && rc=0 || rc=1
check "tokens_allowed_private" 0 "$rc"
unset HARNESS_NETWORK_MODE
network_tokens_allowed && rc=0 || rc=1
check "tokens_denied_unset_fail_closed" 1 "$rc"

# --- is_secret_env_key ---
is_secret_env_key CLAUDE_CODE_OAUTH_TOKEN && rc=0 || rc=1
check "secret_key_oauth_token" 0 "$rc"
is_secret_env_key XAI_API_KEY && rc=0 || rc=1
check "secret_key_xai" 0 "$rc"
is_secret_env_key CODEX_AUTH_JSON_PATH && rc=0 || rc=1
check "secret_key_codex_auth_path" 0 "$rc"
is_secret_env_key FUTURE_VENDOR_API_KEY && rc=0 || rc=1
check "secret_key_suffix" 0 "$rc"
is_secret_env_key EVAL_AGENTS && rc=0 || rc=1
check "plain_key_not_secret" 1 "$rc"
is_secret_env_key CODEX_FORCE_AUTH_JSON && rc=0 || rc=1
check "boolean_flag_not_secret" 1 "$rc"

# --- strip_secret_env_pairs removes credentials, keeps eval config ---
# (called directly, not in a subshell: the nameref edit must reach `pairs`)
pairs=(
  "EVAL_AGENTS=cc"
  "CLAUDE_CODE_OAUTH_TOKEN=secret-value"
  "XAI_API_KEY=another-secret"
  "CODEX_AUTH_JSON_PATH=/home/host/.codex/auth.json"
  "EVAL_JUDGE_WORKERS=4"
)
strip_secret_env_pairs pairs 2>"$tmp/strip.log"
check "strip_warns" 3 "$(grep -c 'WARNING: network_mode=public' "$tmp/strip.log")"
check "strip_removes_secrets" "EVAL_AGENTS=cc EVAL_JUDGE_WORKERS=4" "${pairs[*]}"

# --- append_oauth_env: public mode strips and never requires a token ---
HARNESS_NETWORK_MODE=public
pairs=()
append_oauth_env cc pairs 2>"$tmp/append-public.log" && rc=0 || rc=1
check "append_public_rc" 0 "$rc"
check "append_public_empty" "" "${pairs[*]:-}"
check "append_public_warns" 1 "$(grep -c 'STRIPPED' "$tmp/append-public.log")"

# --- append_oauth_env: restricted mode still requires and passes tokens ---
mkdir -p "$tmp/home/.claude"
printf '{"claudeAiOauth": {"accessToken": "tok-123"}}' \
  >"$tmp/home/.claude/.credentials.json"
orig_home="${HOME:-}"
HARNESS_NETWORK_MODE=none
pairs=()
HOME="$tmp/home" append_oauth_env cc pairs 2>/dev/null
check "append_none_adds_token" "CLAUDE_CODE_OAUTH_TOKEN=tok-123" "${pairs[*]:-}"
HOME="$orig_home"

mkdir -p "$tmp/empty-home"
pairs=()
( HOME="$tmp/empty-home" HARNESS_NETWORK_MODE=none append_oauth_env cc pairs ) \
  >/dev/null 2>&1 && rc=0 || rc=1
check "append_none_requires_token" 1 "$rc"

# --- resolve_job_network_mode from harbor_invoke.sh ---
mk_task() { # $1 dir, $2 mode
  mkdir -p "$1"
  printf '[environment]\nnetwork_mode = "%s"\n' "$2" >"$1/task.toml"
}
mk_task "$tmp/tasks/pub-a" public
mk_task "$tmp/tasks/none-b" none
mk_task "$tmp/tasks/priv-c" private
printf 'tasks:\n  - path: %s\n  - path: %s\n' \
  "$tmp/tasks/pub-a" "$tmp/tasks/none-b" >"$tmp/job-public.yaml"
printf 'tasks:\n  - path: %s\n' "$tmp/tasks/none-b" >"$tmp/job-none.yaml"
printf 'tasks:\n  - path: %s\n  - path: %s\n' \
  "$tmp/tasks/none-b" "$tmp/tasks/priv-c" >"$tmp/job-mixed.yaml"

export TASKS_DIR="$tmp/tasks"
unset HARNESS_NETWORK_MODE
check "job_mode_public_wins" "public" "$(resolve_job_network_mode -c "$tmp/job-public.yaml" -o /tmp)"
check "job_mode_none" "none" "$(resolve_job_network_mode -c "$tmp/job-none.yaml")"
check "job_mode_mixed_restricted" "private" "$(resolve_job_network_mode -c "$tmp/job-mixed.yaml")"
check "job_mode_fallback_tasks_dir" "public" "$(resolve_job_network_mode)"
check "job_mode_no_config_no_tasks" "public" "$(TASKS_DIR="$tmp/missing" resolve_job_network_mode)"

if [[ "$fails" -ne 0 ]]; then
  echo "$fails token-stripping self-test(s) failed"
  exit 1
fi
echo "all token-stripping self-tests passed"
