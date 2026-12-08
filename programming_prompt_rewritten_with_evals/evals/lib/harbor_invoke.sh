# Assemble credentials, mounts, and arguments for one Harbor invocation.
#
# Host LLM credentials only flow to trials whose task network_mode is
# none/private. When the job's tasks are public, token env pairs (--ae/--ve)
# and credential bind-mounts (auth.json, .credentials.json) are stripped and
# a warning is logged.

resolve_job_network_mode() {
  # Print the effective network_mode of the tasks in this Harbor invocation.
  # Parameters: the harbor argument vector (uses -c <config> when present,
  #   falling back to $TASKS_DIR).
  # Returns: 0; prints public|none|private. Fails closed to public.
  local -a args=("$@") task_paths=()
  local config="" i
  for ((i = 0; i < ${#args[@]}; i++)); do
    if [[ "${args[$i]}" == "-c" || "${args[$i]}" == "--config" ]]; then
      config="${args[$((i + 1))]:-}"
    fi
  done
  if [[ -n "$config" && -f "$config" ]]; then
    mapfile -t task_paths < <(python3 "$HARNESS_SPEC" task-paths "$config")
  fi
  if [[ ${#task_paths[@]} -eq 0 && -n "${TASKS_DIR:-}" && -d "$TASKS_DIR" ]]; then
    task_paths=("$TASKS_DIR")
  fi
  if [[ ${#task_paths[@]} -eq 0 ]]; then
    echo "public"
    return 0
  fi
  python3 "$HARNESS_SPEC" network-mode "${task_paths[@]}"
}

run_harbor_for_harness() {
  local harness="$1"
  shift
  local network_mode
  network_mode="$(resolve_job_network_mode "$@")"
  export HARNESS_NETWORK_MODE="$network_mode"
  if network_tokens_allowed; then
    echo "network_mode=$network_mode: host LLM credentials allowed for trial containers" >&2
  else
    echo "WARNING: network_mode=$network_mode is public; token env vars (--ae/--ve) and credential bind-mounts are STRIPPED from trial containers (credentials only flow to network_mode none/private)" >&2
  fi
  local -a eval_agents=()
  mapfile -t eval_agents < <(eval_agents_for_harness "$harness")
  local eval_csv models_csv efforts_csv
  eval_csv="$(eval_agents_csv_for_harness "$harness")"
  models_csv="$(resolve_eval_models_csv "$eval_csv")" || exit 1
  efforts_csv="$(resolve_eval_efforts_csv "$eval_csv")" || exit 1
  echo "Job evalAgent(s): ${eval_agents[*]} models=$models_csv effort=$efforts_csv" >&2

  local mounts version
  mounts="$(harness_mounts_json "$harness" --network-mode "$network_mode" "${eval_agents[@]}")"
  version="$(harness_cli_version "$harness")"
  local -a env_flags=()
  local -a seen_env_keys=()
  local line oauth_harness pair key
  # Keep nonsecret authentication booleans out of sensitive-key env pairs:
  # Harbor replaces their literal values throughout every archived text file.
  # Select auth through the explicit account path or the harness auth hook.
  add_env_pair() {
    local candidate="$1"
    local cand_key="${candidate%%=*}"
    if ! network_tokens_allowed && is_secret_env_key "$cand_key"; then
      echo "WARNING: network_mode=$HARNESS_NETWORK_MODE is public; stripping secret env $cand_key from --ae/--ve" >&2
      return 0
    fi
    local existing
    for existing in "${seen_env_keys[@]:-}"; do
      if [[ "$existing" == "$cand_key" ]]; then
        return 0
      fi
    done
    seen_env_keys+=("$cand_key")
    env_flags+=("$candidate")
  }

  while IFS= read -r line; do
    [[ -n "$line" ]] && add_env_pair "$line"
  done < <(python3 "$HARNESS_SPEC" static-env "$harness")
  append_oauth_env "$harness" env_flags
  for oauth_harness in "${eval_agents[@]}"; do
    while IFS= read -r line; do
      [[ -n "$line" ]] && add_env_pair "$line"
    done < <(python3 "$HARNESS_SPEC" static-env "$oauth_harness")
    if [[ "$oauth_harness" != "$harness" ]]; then
      append_oauth_env "$oauth_harness" env_flags
    fi
  done
  add_env_pair "EVAL_AGENTS=$eval_csv"
  add_env_pair "EVAL_AGENT_MODELS=$models_csv"
  add_env_pair "EVAL_AGENT_REASONING_EFFORT=$efforts_csv"
  add_env_pair "EVAL_JUDGE_WORKERS=${EVAL_JUDGE_WORKERS:-4}"
  # Defensive sweep: no credential pair may survive into a public trial.
  if ! network_tokens_allowed; then
    strip_secret_env_pairs env_flags
  fi
  # Verifier must see the same secrets (--ve). Agent phase still uses --ae.
  local -a ve_flags=(
    --ve "EVAL_AGENTS=$eval_csv"
    --ve "EVAL_AGENT_MODELS=$models_csv"
    --ve "EVAL_AGENT_REASONING_EFFORT=$efforts_csv"
  )
  for pair in "${env_flags[@]}"; do
    key="${pair%%=*}"
    case "$key" in
      EVAL_AGENTS|EVAL_AGENT_MODELS|EVAL_AGENT_REASONING_EFFORT) ;;
      *) ve_flags+=(--ve "$pair") ;;
    esac
  done

  # Judges default to four workers so selected skills (LLM + programmatic)
  # overlap after the coding agent finishes. Set EVAL_JUDGE_WORKERS=1 to
  # serialize them.

  # Env vars must be visible to Harbor's agent process; export for this call only.
  # Clear EXIT so this subshell does not inherit the wrapper's slot/FIFO trap —
  # otherwise Harbor's return would release IPAM slots and separately worker
  # tokens before run_one_job finishes summarizing.
  (
    trap - EXIT
    export "${env_flags[@]}"
    local -a ae_flags=()
    for pair in "${env_flags[@]}"; do
      ae_flags+=(--ae "$pair")
    done
    # Admission waits before container setup and before the agent timeout.
    # Applied to every coding harness; no user concurrency flag is required.
    harbor run \
      --plugin harbor_agents.launch_guard:DeadlineLaunchGuard \
      --mounts "$mounts" \
      --ak "version=$version" \
      "${ae_flags[@]}" \
      "${ve_flags[@]}" \
      "$@"
  )
}
