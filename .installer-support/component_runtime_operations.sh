#!/usr/bin/env bash
# component_runtime_operations.sh - component install/uninstall operations.
#
# Sourced by component_runtime.sh (the entry facade) from the same directory.
# Owns the mutating operations behind --select/--default/--all/--uninstall:
# the ISC_CORE/ISC_PREFLIGHT/ISC_POSTFLIGHT hook runners, the per-component
# install step, requirement guards, and the reverse-order uninstall sweep.

if [[ -n "${ISC_RUNTIME_OPERATIONS_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
ISC_RUNTIME_OPERATIONS_SOURCED=1

# Remove converted component IDs in reverse manifest order; preserve receipt-only removal.
# Parameters: $@ - converted component identifiers. Returns: zero on success, two on rejection, one on execution failure.
_isc_uninstall_components() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'arguments=%s\n' "$*" >&2
  local selected=" " id_argument
  _isc_validate_ids "$@" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  for id_argument in "$@"; do selected+="$id_argument "; done
  local i entry id label def fn detect un ran=0
  local -a order=() failed=()
  isc_log_info "uninstall requested ids:${selected}"
  for entry in "${ISC_COMPONENTS[@]}"; do
    IFS='|' read -r id label def fn detect un <<<"$entry"
    order+=("$id")
  done
  for (( i=${#order[@]}-1; i>=0; i-- )); do
    id="${order[$i]}"
    [[ "$selected" == *" $id "* ]] || continue
    label="$(_isc_field "$id" 1)"
    un="$(_isc_field "$id" 5)"
    ran=$((ran + 1))
    if [[ -z "$un" ]]; then
      isc_log_warn "component '$id' has no uninstall function — clearing receipt only"
      msg "[$ISC_REPO_NAME] '$label' ($id) has no uninstall step — clearing its install record only."
      _isc_clear_receipt "$id" || failed+=("$id")
      continue
    fi
    if ! declare -F "$un" >/dev/null 2>&1; then
      isc_log_warn "uninstall function '$un' for '$id' is not defined — skipping"
      msg "WARN: uninstall function '$un' for component '$id' is not defined — skipping"
      failed+=("$id")
      continue
    fi
    isc_log_info "uninstalling component: $label ($id) via $un"
    msg "[$ISC_REPO_NAME] Uninstalling component: $label ($id)"
    if ! "$un"; then
      isc_log_error "uninstall of '$id' failed (continuing)"
      msg "WARN: uninstall of '$id' failed (continuing)"
      failed+=("$id")
    elif _isc_clear_receipt "$id"; then
      isc_log_info "component '$id' uninstalled"
    else
      failed+=("$id")
    fi
  done
  if (( ran == 0 )); then
    msg "[$ISC_REPO_NAME] No components selected to uninstall — nothing to do."
  fi
  if (( ${#failed[@]} > 0 )); then
    msg "[$ISC_REPO_NAME] Components with uninstall failures: ${failed[*]}"
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' 1 >&2
    return 1
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' 0 >&2
  return 0
}

# Run the optional ISC_CORE hook before any component runs.
# Parameters: none. Returns: zero to continue; two when the core install failed.
_isc_install_core_hook() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'parameters=none\n' >&2
  if [[ -n "${ISC_CORE:-}" ]] && declare -F "$ISC_CORE" >/dev/null 2>&1; then
    isc_log_info "running core install '$ISC_CORE'"
    if ! "$ISC_CORE"; then
      isc_log_error "core install '$ISC_CORE' failed — not installing components"
      msg "ERROR: [$ISC_REPO_NAME] core install '$ISC_CORE' failed — aborting" >&2
      return 2
    fi
  elif [[ -n "${ISC_CORE:-}" ]]; then
    isc_log_warn "core install function '$ISC_CORE' is not defined — skipping"
    msg "WARN: core install function '$ISC_CORE' is not defined — skipping" >&2
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Run the optional one-time ISC_PREFLIGHT hook when no component ran yet.
# Parameters: $1 - number of components already run. Returns: zero always.
_isc_run_preflight_hook() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'ran=%s\n' "$1" >&2
  if (( $1 == 0 )) && [[ -n "${ISC_PREFLIGHT:-}" ]] \
     && declare -F "$ISC_PREFLIGHT" >/dev/null 2>&1; then
    isc_log_debug "running preflight '$ISC_PREFLIGHT'"
    "$ISC_PREFLIGHT" || {
      isc_log_warn "preflight '$ISC_PREFLIGHT' reported a problem (continuing)"
      msg "WARN: preflight '$ISC_PREFLIGHT' reported a problem (continuing)"
    }
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Run the optional ISC_POSTFLIGHT hook after at least one component ran.
# Parameters: $1 - number of components that ran. Returns: zero always.
_isc_run_postflight_hook() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'ran=%s\n' "$1" >&2
  if (( $1 > 0 )) && [[ -n "${ISC_POSTFLIGHT:-}" ]] \
     && declare -F "$ISC_POSTFLIGHT" >/dev/null 2>&1; then
    isc_log_debug "running postflight '$ISC_POSTFLIGHT'"
    "$ISC_POSTFLIGHT" || {
      isc_log_warn "postflight '$ISC_POSTFLIGHT' reported a problem (continuing)"
      msg "WARN: postflight '$ISC_POSTFLIGHT' reported a problem (continuing)"
    }
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Check prerequisites once, in manifest order.
# Parameters: $1 - requirement list; $2 - completed IDs padded with spaces.
# Returns: zero if satisfied, one with the missing ID, or the detector error.
_isc_unmet_requirement() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'requires=%s completed=%s\n' "$1" "$2" >&2
  local requirement rc
  for requirement in ${1//,/ }; do
    if [[ "$2" == *" $requirement "* ]] || _isc_is_installed "$requirement"; then
      continue
    else
      rc=$?
      printf '%s\n' "$requirement"
      [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'requirement=%s status=%s\n' "$requirement" "$rc" >&2
      return "$rc"
    fi
  done
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Run one selected component's install function and record the outcome.
# Parameters: $1 - component id; $2 - install function name; $3 - label;
#   $4 - nameref of the completed-ids string; $5 - nameref of the failed array.
# Returns: zero always; failures are appended to the failed array.
_isc_install_one() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'id=%s fn=%s label=%s completed_ref=%s failed_ref=%s\n' "$1" "$2" "$3" "$4" "$5" >&2
  local id="$1" fn="$2" label="$3"
  local -n _completed_ref="$4" _failed_ref="$5"
  if [[ -z "$fn" ]]; then
    isc_log_warn "component '$id' has no install function — skipping"
    msg "WARN: component '$id' has no install function — skipping"
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
    return 0
  fi
  if ! declare -F "$fn" >/dev/null 2>&1; then
    isc_log_warn "install function '$fn' for component '$id' is not defined — skipping"
    msg "WARN: install function '$fn' for component '$id' is not defined — skipping"
    _failed_ref+=("$id")
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
    return 0
  fi
  isc_log_info "installing component: $label ($id) via $fn"
  msg "[$ISC_REPO_NAME] Installing component: $label ($id)"
  if ! "$fn"; then
    isc_log_error "component '$id' failed (continuing)"
    msg "WARN: component '$id' failed (continuing)"
    _failed_ref+=("$id")
  elif _isc_mark_installed "$id"; then
    isc_log_info "component '$id' completed"
    _completed_ref+="$id "
  else
    _failed_ref+=("$id")
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Install converted IDs in manifest order after validating the complete selection.
# Core runs for empty selections. Derived selections skip unavailable prerequisites;
# explicit selections report them as failures. Component failures do not stop siblings.
# Parameters: $1 - strict/derived origin; remaining arguments - converted component IDs.
# Returns: zero on success, one for component failures, two for rejected input or core failure.
_isc_install_components() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'arguments=%s\n' "$*" >&2
  local selected=" " id_argument
  local strictness="$1"; shift
  _isc_validate_ids "$@" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  for id_argument in "$@"; do selected+="$id_argument "; done
  local completed=" "
  local entry id label def fn detect uninstall section requires requirement rc ran=0
  local -a failed=()
  isc_log_info "run_selected requested ids:${selected}"
  # Install the repository core before anything else, regardless of selection.
  if ! _isc_install_core_hook; then
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' 2 >&2
    return 2
  fi
  for entry in "${ISC_COMPONENTS[@]}"; do
    IFS='|' read -r id label def fn detect uninstall section requires _ <<<"$entry"
    [[ "$selected" == *" $id "* ]] || continue
    rc=0
    requirement="$(_isc_unmet_requirement "$requires" "$completed")" || rc=$?
    if (( rc != 0 )); then
      if (( rc > 1 )); then
        failed+=("$id")
        continue
      fi
      msg "WARN: component '$id' requires component '$requirement' to be selected or installed — skipping"
      if [[ "$strictness" == "strict" ]]; then
        isc_log_error "component '$id' requires unavailable component '$requirement'"
        failed+=("$id")
      else
        isc_log_warn "skipping '$id': requirement '$requirement' is not selected or installed"
      fi
      continue
    fi
    # Run the optional one-time preflight (e.g. ensuring the session bus) just
    # before the first real component, so an empty/unmatched selection is a
    # genuine no-op.
    _isc_run_preflight_hook "$ran"
    ran=$((ran + 1))
    _isc_install_one "$id" "$fn" "$label" completed failed
  done
  # Optional postflight (e.g. audits, sudo-required summaries) after components.
  _isc_run_postflight_hook "$ran"

  if (( ran == 0 )); then
    isc_log_info "no components selected — nothing to do"
    msg "[$ISC_REPO_NAME] No components selected — nothing to do."
  fi
  if (( ${#failed[@]} > 0 )); then
    isc_log_error "components with failures: ${failed[*]}"
    msg "[$ISC_REPO_NAME] Components with failures: ${failed[*]}"
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' 1 >&2
    return 1
  fi
  isc_log_info "run_selected completed successfully ($ran component(s))"
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' 0 >&2
  return 0
}

# Preserve the legacy public list entrypoint while passing converted IDs to installation.
# Parameters: $1 - raw component list; $2 - optional strict/derived origin. Returns: operation exit status.
_isc_run_selected() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'raw_ids=%s origin=%s\n' "$1" "${2:-derived}" >&2
  local rc
  _isc_parse_ids "$1" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  _isc_install_components "${2:-derived}" "${_ISC_IDS[@]}"; rc=$?
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
  return "$rc"
}

# Preserve the legacy public list entrypoint while passing converted IDs to removal.
# Parameters: $1 - raw component list. Returns: operation exit status.
_isc_uninstall_selected() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'raw_ids=%s\n' "$1" >&2
  local rc
  _isc_parse_ids "$1" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  _isc_uninstall_components "${_ISC_IDS[@]}"; rc=$?
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
  return "$rc"
}
