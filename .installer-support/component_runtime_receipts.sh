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

# Record that a successful component is installed.
# Parameters: $1 - component ID.
# Returns: zero, with a warning if the receipt could not be written.
_isc_mark_installed() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'id=%s\n' "$1" >&2
  local id="$1" dir
  dir="$(_isc_receipt_dir)"
  if _isc_receipt_command mkdir -p -- "$dir" &&
    date -u +%Y-%m-%dT%H:%M:%SZ | _isc_receipt_command tee -- "$dir/$id" >/dev/null; then
    isc_log_debug "wrote install receipt for '$id' in $dir"
  else
    isc_log_warn "could not write receipt in $dir for '$id' (detection degraded)"
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Remove the receipt after its component is uninstalled.
# Parameters: $1 - component ID.
# Returns: zero, with a warning if the receipt could not be removed.
_isc_clear_receipt() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'id=%s\n' "$1" >&2
  local id="$1" dir
  dir="$(_isc_receipt_dir)"
  if _isc_receipt_command rm -f -- "$dir/$id"; then
    isc_log_debug "cleared install receipt for '$id'"
  else
    isc_log_warn "could not remove receipt in $dir for '$id'"
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Classify live installation state without leaking detector diagnostics into query data.
# Parameters: $1 - converted component identifier. Returns: the detector status, or zero/one for its receipt.
_isc_is_installed() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'id=%s\n' "$1" >&2
  local id="$1" detect dir rc
  detect="$(_isc_field "$id" 4)"
  if [[ -n "$detect" ]] && declare -F "$detect" >/dev/null 2>&1; then
    if "$detect" >&2; then rc=0; else rc=$?; fi
  else
    dir="$(_isc_receipt_dir)"
    if [[ -f "$dir/$id" ]]; then rc=0; else rc=1; fi
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
  return "$rc"
}

# Print "id<TAB>installed|absent" for every component, in manifest order.
# Consumed by the master installer to mark install state in the aggregate menu.
#
# Returns:
#   0; prints one tab-separated state line per component.
_isc_detect_all() {
  local id
  while IFS= read -r id; do
    [[ -z "$id" ]] && continue
    if _isc_is_installed "$id"; then
      printf '%s\tinstalled\n' "$id"
    else
      printf '%s\tabsent\n' "$id"
    fi
  done < <(_isc_all_ids)
}
