#!/usr/bin/env bash
# component_runtime_receipts.sh - install receipts and live state detection.
#
# Sourced by component_runtime.sh (the entry facade) from the same directory.
# Owns the XDG-state install receipts (marker files written after a component's
# install function succeeds), the fallback installed/absent detection, and the
# --detect listing. Receipt commands run as the target user through
# run_as_target when no explicit ISC_RECEIPT_DIR override is present.

if [[ -n "${ISC_RUNTIME_RECEIPTS_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
ISC_RUNTIME_RECEIPTS_SOURCED=1

# Echo the directory that holds this repository's install receipts.
#
# Receipts are small marker files (one per installed component id) that let the
# runtime report install state and drive reconfigure/uninstall without requiring
# a hand-written detect function for every component. The location follows the
# XDG state convention and can be overridden with ISC_RECEIPT_DIR for tests.
#
# Returns:
#   0; prints the receipt directory path for ISC_REPO_NAME.
_isc_receipt_dir() {
  local state_home
  if [[ -n "${ISC_RECEIPT_DIR:-}" ]]; then
    printf '%s/%s' "$ISC_RECEIPT_DIR" "${ISC_REPO_NAME:-installer}"
    return 0
  fi
  state_home="${XDG_STATE_HOME:-}"
  if [[ -z "$state_home" ]]; then
    # Setup installers can run as root while applying user-level work through
    # run_as_target. Component receipts describe the target user's install state,
    # so default them to TARGET_HOME instead of /root when no explicit XDG state
    # override is present.
    state_home="${TARGET_HOME:-$HOME}/.local/state"
  fi
  local base="${state_home}/isc/receipts"
  printf '%s/%s' "$base" "${ISC_REPO_NAME:-installer}"
}

# Use desktop-user ownership for default state and caller ownership for overrides.
# Parameters: $@ - receipt filesystem command and its arguments.
# Returns: status of the requested command.
_isc_receipt_command() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'command=<redacted>\n' >&2
  local status=0
  if [[ -z "${ISC_RECEIPT_DIR:-}" ]] && declare -F run_as_target >/dev/null; then
    run_as_target "$@" || status=$?
  else
    "$@" || status=$?
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$status" >&2
  return "$status"
}

# Resolve the live detector used in place of receipt-based state.
# Parameters: $1 - component ID.
# Returns: zero with a defined detector name, or one for receipt-based detection.
_isc_live_detector() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'id=%s\n' "$1" >&2
  local detect
  detect="$(_isc_field "$1" 4)"
  if [[ -n "$detect" ]] && declare -F "$detect" >/dev/null 2>&1; then
    printf '%s' "$detect"
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'detect=%s status=0\n' "$detect" >&2
    return 0
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
  return 1
}

# Record that a successful component is installed.
# Parameters: $1 - component ID.
# Returns: one when receipt-based detection cannot be recorded, zero otherwise.
_isc_mark_installed() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'id=%s\n' "$1" >&2
  local id="$1" dir
  dir="$(_isc_receipt_dir)"
  if _isc_receipt_command mkdir -p -- "$dir" &&
    date -u +%Y-%m-%dT%H:%M:%SZ | _isc_receipt_command tee -- "$dir/$id" >/dev/null; then
    isc_log_debug "wrote install receipt for '$id' in $dir"
  else
    isc_log_warn "could not write receipt in $dir for '$id'"
    if ! _isc_live_detector "$id" >/dev/null; then
      [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
      return 1
    fi
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Remove the receipt after its component is uninstalled.
# Parameters: $1 - component ID.
# Returns: zero after removal, one on failure.
_isc_clear_receipt() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'id=%s\n' "$1" >&2
  local id="$1" dir
  dir="$(_isc_receipt_dir)"
  if _isc_receipt_command rm -f -- "$dir/$id"; then
    isc_log_debug "cleared install receipt for '$id'"
  else
    isc_log_warn "could not remove receipt in $dir for '$id'"
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
    return 1
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Classify live installation state without leaking detector diagnostics into query data.
# Parameters: $1 - converted component identifier. Returns: the detector status, or zero/one for its receipt.
_isc_is_installed() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'id=%s\n' "$1" >&2
  local id="$1" detect dir rc
  if detect="$(_isc_live_detector "$id")"; then
    if "$detect" >&2; then rc=0; else rc=$?; fi
  else
    dir="$(_isc_receipt_dir)"
    if [[ -f "$dir/$id" ]]; then rc=0; else rc=1; fi
  fi
  if (( rc > 1 )); then
    printf "ERROR: detector for '%s' failed with status %s\n" "$id" "$rc" >&2
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
  return "$rc"
}

# Print "id<TAB>installed|absent" for every component, in manifest order.
# Consumed by the master installer to mark install state in the aggregate menu.
#
# Parameters: none.
# Returns: zero after listing states, or the failing detector status.
_isc_detect_all() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'parameters=none\n' >&2
  local id rc
  while IFS= read -r id; do
    [[ -z "$id" ]] && continue
    if _isc_is_installed "$id"; then
      printf '%s\tinstalled\n' "$id"
    else
      rc=$?
      if (( rc > 1 )); then
        [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
        return "$rc"
      fi
      printf '%s\tabsent\n' "$id"
    fi
  done < <(_isc_all_ids)
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
}

# Require a complete list of installed components for reconfiguration.
# Parameters: $1 - parsed action; remaining - converted component IDs.
# Returns: zero for accepted IDs or two before any application effects.
_isc_validate_request_ids() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'mode=%s ids=%s\n' "$1" "${*:2}" >&2
  local mode="$1" id
  shift
  _isc_validate_ids "$@" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  if [[ "$mode" == reconfigure ]]; then
    if (( $# == 0 )); then
      printf 'ERROR: --reconfigure requires at least one installed component\n' >&2
      [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2
      return 2
    fi
    for id in "$@"; do
      if ! _isc_is_installed "$id"; then
        printf 'ERROR: cannot reconfigure component without a confirmed installation: %s\n' "$id" >&2
        [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2
        return 2
      fi
    done
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}
