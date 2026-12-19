#!/usr/bin/env bash
# component_menu_state.sh - CM_* state queries for the component menu.
#
# Sourced by component_menu.sh (the entry facade) from the same directory.
# Owns the read-only state helpers: monitor detection, on/total/installed
# counts, component id iteration, locked-component guards, availability and
# dependency reconciliation, per-component state classification, and the debug
# state snapshot logger.

if [[ -n "${CM_MENU_STATE_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
CM_MENU_STATE_SOURCED=1

# Echo the number of installed components for a repo (CM_COMP_INSTALLED==1).
#
# Arguments:
#   $1 - repo id whose installed components are counted.
cm_repo_installed_count() {
  local repo="$1" id count=0
  for id in ${CM_COMP_IDS[$repo]:-}; do
    [[ -n "$id" ]] || continue
    [[ "${CM_COMP_INSTALLED[$repo|$id]:-0}" == "1" ]] && count=$((count + 1))
  done
  printf '%s' "$count"
}

# Populate CM_MONITOR_COUNT and CM_MONITOR_CONNECTORS from the live display layout.
#
# Sources monitor_layout.sh from the framework directory when isc_list_monitors
# is not already available. Detection failure is not an error: the count stays 0
# and the [m] action stays hidden, so a headless or pre-GNOME install still runs
# the menu (manifest monitor defaults are applied unchanged).
#
# Arguments:
#   None.
# Returns:
#   0 when at least one monitor was detected; 1 otherwise.
cm_detect_monitors() {
  local dir number connector name primary rest rows
  CM_MONITOR_COUNT=0
  CM_MONITOR_CONNECTORS=()
  if ! declare -F isc_list_monitors >/dev/null 2>&1; then
    for dir in "${ISC_COMPONENT_LIB_DIR:-}" \
               "${ISC_FUNCTIONS_DIR:-}" \
               "$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"; do
      [[ -n "$dir" && -f "$dir/monitor_layout.sh" ]] || continue
      # shellcheck source=/dev/null
      source "$dir/monitor_layout.sh"
      break
    done
  fi
  if ! declare -F isc_list_monitors >/dev/null 2>&1; then
    isc_log_warn "monitor layout helper unavailable; [m] monitor action disabled"
    return 1
  fi
  rows="$(isc_list_monitors)" || {
    isc_log_warn "no display layout detected; [m] monitor action disabled"
    return 1
  }
  while IFS=$'\t' read -r number connector name primary rest; do
    [[ "$number" =~ ^[0-9]+$ ]] || continue
    CM_MONITOR_CONNECTORS[$number]="$connector"
    (( number > CM_MONITOR_COUNT )) && CM_MONITOR_COUNT="$number"
  done <<<"$rows"
  isc_log_info "detected $CM_MONITOR_COUNT monitor(s) for the [m] application monitor action"
  (( CM_MONITOR_COUNT > 0 ))
}

# Echo the number of enabled components for a repo.
#
# Arguments:
#   $1 - repo id whose enabled components are counted.
#
# Returns:
#   0; prints the count of components with CM_COMP_ON set to 1.
cm_repo_on_count() {
  local repo="$1" id count=0
  for id in ${CM_COMP_IDS[$repo]:-}; do
    [[ -n "$id" ]] || continue
    [[ "${CM_COMP_ON[$repo|$id]:-0}" == "1" ]] && count=$((count + 1))
  done
  printf '%s' "$count"
}

# Echo the total number of components for a repo.
#
# Arguments:
#   $1 - repo id whose components are counted.
#
# Returns:
#   0; prints the total number of component ids registered for the repo.
cm_repo_total_count() {
  local repo="$1" id count=0
  for id in ${CM_COMP_IDS[$repo]:-}; do
    [[ -n "$id" ]] && count=$((count + 1))
  done
  printf '%s' "$count"
}

# Copy non-empty component ids for a repo into a caller-provided array.
#
# Arguments:
#   $1 - repo id
#   $2 - name of the destination array variable (nameref)
cm_comp_ids_for_repo() {
  local repo="$1" raw
  local -n _dest="$2"
  _dest=()
  for raw in ${CM_COMP_IDS[$repo]:-}; do
    [[ -n "$raw" ]] && _dest+=("$raw")
  done
}

# Return whether a component is locked (force-selected, cannot be deselected).
# A locked component stays on through SPACE, NONE, and aggregate-repo-disable;
# the master installer uses this to enforce cross-repository runtime deps.
#
# Arguments:
#   $1 - repo id
#   $2 - component id
cm_component_locked() {
  [[ "${CM_COMP_LOCKED[$1|$2]:-0}" == "1" ]]
}

# Return whether a repository has any locked component.
#
# Arguments:
#   $1 - repo id
cm_repo_has_locked() {
  local repo="$1" id
  for id in ${CM_COMP_IDS[$repo]:-}; do
    [[ -n "$id" ]] || continue
    cm_component_locked "$repo" "$id" && return 0
  done
  return 1
}

# Invoke the post-toggle callback when one is registered. The callback re-
# evaluates cross-repository dependency locks (e.g. tmux) and updates CM_NOTICE.
# Called with no arguments; reads/writes the shared CM_* arrays.
cm_run_post_toggle_callback() {
  [[ -n "${CM_POST_TOGGLE_CALLBACK:-}" ]] || return 0
  declare -F "$CM_POST_TOGGLE_CALLBACK" >/dev/null 2>&1 || return 0
  "$CM_POST_TOGGLE_CALLBACK"
}

# Return whether a component's required rows are selected or already installed.
# A requirement marked for uninstall is treated as unavailable immediately.
cm_component_available() {
  local repo="$1" id="$2" raw requirement
  raw="${CM_COMP_REQUIRES[$repo|$id]:-}"
  [[ -z "$raw" ]] && return 0
  for requirement in ${raw//,/ }; do
    [[ -n "$requirement" ]] || continue
    [[ "${CM_COMP_UNINSTALL[$repo|$requirement]:-0}" == "1" ]] && return 1
    if [[ "${CM_COMP_ON[$repo|$requirement]:-0}" != "1" \
       && "${CM_COMP_INSTALLED[$repo|$requirement]:-0}" != "1" ]]; then
      return 1
    fi
  done
  return 0
}

# Clear pending apply state for dependents whose requirements became
# unavailable. Installed components remain removable with [u].
cm_reconcile_dependencies() {
  local repo="$1" id changed=1
  while (( changed )); do
    changed=0
    for id in ${CM_COMP_IDS[$repo]:-}; do
      [[ -n "$id" ]] || continue
      if [[ "${CM_COMP_ON[$repo|$id]:-0}" == "1" ]] && ! cm_component_available "$repo" "$id"; then
        CM_COMP_ON[$repo|$id]=0
        changed=1
      fi
    done
  done
}

# Render the human labels of a component's requirements for its disabled tag.
cm_component_requirement_labels() {
  local repo="$1" id="$2" raw requirement out=""
  raw="${CM_COMP_REQUIRES[$repo|$id]:-}"
  for requirement in ${raw//,/ }; do
    [[ -n "$requirement" ]] || continue
    out="${out:+$out, }${CM_COMP_LABEL[$repo|$requirement]:-$requirement}"
  done
  printf '%s' "$out"
}

# Echo the action/state currently represented by a component's menu flags.
#
# Arguments:
#   $1 - repo id
#   $2 - component id
#
# Returns:
#   0; prints one of installed, absent, pending_install, pending_reconfigure,
#   or pending_uninstall.
cm_component_state() {
  local repo="$1" id="$2"
  if [[ "${CM_COMP_UNINSTALL[$repo|$id]:-0}" == "1" ]]; then
    printf 'pending_uninstall'
  elif [[ "${CM_COMP_INSTALLED[$repo|$id]:-0}" == "1" ]]; then
    if [[ "${CM_COMP_ON[$repo|$id]:-0}" == "1" ]]; then
      printf 'pending_reconfigure'
    else
      printf 'installed'
    fi
  elif [[ "${CM_COMP_ON[$repo|$id]:-0}" == "1" ]]; then
    printf 'pending_install'
  else
    printf 'absent'
  fi
}

# Log a full aggregate-menu state snapshot without writing to the terminal.
#
# The snapshot is intentionally line-oriented so grep/tail can answer what was
# installed, absent, selected, marked for uninstall, or disabled during a debug
# installer run.
#
# Arguments:
#   none; reads the global CM_* arrays.
#
# Returns:
#   0 always.
cm_log_component_state_snapshot() {
  local repo id state label enabled selected total installed favorite startup
  isc_log_info "component state snapshot begin"
  for repo in "${CM_REPOS[@]}"; do
    [[ -n "$repo" ]] || continue
    enabled="${CM_REPO_ENABLED[$repo]:-0}"
    selected="$(cm_repo_on_count "$repo")"
    total="$(cm_repo_total_count "$repo")"
    installed="$(cm_repo_installed_count "$repo")"
    isc_log_info "component_state repo=$repo enabled=$enabled selected=$selected total=$total installed=$installed label=${CM_REPO_LABEL[$repo]:-$repo}"
    for id in ${CM_COMP_IDS[$repo]:-}; do
      [[ -n "$id" ]] || continue
      state="$(cm_component_state "$repo" "$id")"
      label="${CM_COMP_LABEL[$repo|$id]:-$id}"
      favorite="${CM_COMP_FAVORITE_ON[$repo|$id]:-0}"
      startup="${CM_COMP_STARTUP_ON[$repo|$id]:-0}"
      isc_log_info "component_state repo=$repo component=$id label=$label state=$state favorite=$favorite startup=$startup workspace=${CM_COMP_WORKSPACE[$repo|$id]:-0} sticky=${CM_COMP_STICKY_ON[$repo|$id]:-0} monitor=${CM_COMP_MONITOR[$repo|$id]:-0} selected=${CM_COMP_ON[$repo|$id]:-0} installed=${CM_COMP_INSTALLED[$repo|$id]:-0} uninstall=${CM_COMP_UNINSTALL[$repo|$id]:-0}"
    done
  done
  isc_log_info "component state snapshot end"
}
