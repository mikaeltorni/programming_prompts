#!/usr/bin/env bash
# component_menu_loop.sh - the single-repo submenu key loop.
#
# Sourced by component_menu.sh (the entry facade) from the same directory.
# Owns cm_submenu_loop decomposed into one key-handler per action (SPACE toggle
# with select-configure, RIGHT configurator, UNINSTALL, FAVORITE/STARTUP
# flags, STICKY, MONITOR, WORKSPACE pinning, RECONFIG/ALL/NONE sweeps) plus the
# public cm_single_submenu wrapper.

if [[ -n "${CM_MENU_LOOP_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
CM_MENU_LOOP_SOURCED=1

# Handle SPACE: toggle the selected component's apply state.
# Parameters: $1 - repo; $2 - component id (may be empty); $3 - selected row;
#   $4 - title; $5 - footer. Returns: 0 always (the loop re-renders).
_cm_key_space() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s id=%s sel=%s\n' "$1" "$2" "$3" >&2
  local repo="$1" id="$2" sel="$3" title="$4" footer="$5"
  [[ -z "$id" ]] && return 0
  cm_component_available "$repo" "$id" || return 0
  # A locked component (cross-repo dependency such as tmux) cannot be
  # deselected — SPACE is a no-op when it is already on.
  if cm_component_locked "$repo" "$id" && [[ "${CM_COMP_ON[$repo|$id]:-0}" == "1" ]]; then
    return 0
  fi
  # SPACE selects a component to apply (install if absent, reconfigure if
  # installed) and always clears any pending uninstall mark.
  CM_COMP_UNINSTALL[$repo|$id]=0
  if [[ "${CM_COMP_ON[$repo|$id]:-0}" == "1" ]]; then
    CM_COMP_ON[$repo|$id]=0
  else
    CM_COMP_ON[$repo|$id]=1
    # Components flagged select_configure cannot install without a typed
    # setting (e.g. a repository name): open their configurator right
    # here, and revert the toggle when it is cancelled or fails.
    if [[ "${CM_COMP_CONFIGURE_ON_SELECT[$repo|$id]:-0}" == "1" ]] \
       && [[ -n "${CM_CONFIGURE_CALLBACK:-}" ]] \
       && declare -F "$CM_CONFIGURE_CALLBACK" >/dev/null 2>&1; then
      isc_log_info "opening select-configure prompt repo=$repo component=$id"
      if ! "$CM_CONFIGURE_CALLBACK" "$repo" "$id"; then
        isc_log_warn "select-configure cancelled or failed repo=$repo component=$id — reverting toggle"
        CM_COMP_ON[$repo|$id]=0
      fi
      # Re-render immediately so the prompt output is replaced by a
      # fresh submenu frame (same as the RIGHT/edit flow).
      cm_render_submenu "$repo" "$sel" "$title" "$footer"
    fi
  fi
  cm_reconcile_dependencies "$repo"
  cm_run_post_toggle_callback
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Handle RIGHT: open the selected component's inline configurator.
# Parameters: $1 - repo; $2 - component id (may be empty); $3 - selected row;
#   $4 - title; $5 - footer. Returns: 0 always.
_cm_key_right() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s id=%s sel=%s\n' "$1" "$2" "$3" >&2
  local repo="$1" id="$2" sel="$3" title="$4" footer="$5"
  [[ -n "$id" ]] || return 0
  [[ "${CM_COMP_CONFIGURE_ELIGIBLE[$repo|$id]:-0}" == "1" ]] || return 0
  [[ -n "${CM_CONFIGURE_CALLBACK:-}" ]] || return 0
  declare -F "$CM_CONFIGURE_CALLBACK" >/dev/null 2>&1 || return 0
  isc_log_info "opening inline configurator repo=$repo component=$id"
  if "$CM_CONFIGURE_CALLBACK" "$repo" "$id"; then
    CM_COMP_ON[$repo|$id]=1
    CM_COMP_UNINSTALL[$repo|$id]=0
    isc_log_info "inline configurator accepted repo=$repo component=$id"
  else
    isc_log_warn "inline configurator cancelled or failed repo=$repo component=$id"
  fi
  # Re-render immediately so capture UI is replaced by a fresh submenu frame.
  cm_render_submenu "$repo" "$sel" "$title" "$footer"
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Handle [u]: toggle the pending-uninstall mark of an installed component.
# Parameters: $1 - repo; $2 - component id (may be empty). Returns: 0 always.
_cm_key_uninstall() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s id=%s\n' "$1" "$2" >&2
  local repo="$1" id="$2"
  [[ -z "$id" ]] && return 0
  # Uninstall only applies to installed components; toggling it clears the
  # apply/reconfigure selection so the two actions never conflict.
  [[ "${CM_COMP_INSTALLED[$repo|$id]:-0}" == "1" ]] || return 0
  if [[ "${CM_COMP_UNINSTALL[$repo|$id]:-0}" == "1" ]]; then
    CM_COMP_UNINSTALL[$repo|$id]=0
  else
    CM_COMP_UNINSTALL[$repo|$id]=1
    CM_COMP_ON[$repo|$id]=0
    CM_COMP_FAVORITE_ON[$repo|$id]=0
    CM_COMP_STARTUP_ON[$repo|$id]=0
    CM_COMP_WORKSPACE[$repo|$id]=0
    CM_COMP_STICKY_ON[$repo|$id]=0
    CM_COMP_MONITOR[$repo|$id]=0
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Toggle a boolean per-component flag array (favourite/startup).
# Parameters: $1 - repo; $2 - component id; $3 - nameref of the ON array;
#   $4 - nameref of the ELIGIBLE array. Returns: 0 always.
_cm_toggle_flag_array() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s id=%s on=%s eligible=%s\n' "$1" "$2" "$3" "$4" >&2
  local repo="$1" id="$2"
  local -n _on_ref="$3" _eligible_ref="$4"
  [[ -z "$id" ]] && return 0
  cm_component_available "$repo" "$id" || return 0
  [[ "${_eligible_ref[$repo|$id]:-0}" == "1" ]] || return 0
  CM_COMP_UNINSTALL[$repo|$id]=0
  if [[ "${_on_ref[$repo|$id]:-0}" == "1" ]]; then
    _on_ref[$repo|$id]=0
  else
    _on_ref[$repo|$id]=1
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Handle [f]: toggle dock-favourite selection.
# Parameters: $1 - repo; $2 - component id. Returns: 0 always.
_cm_key_favorite() {
  _cm_toggle_flag_array "$1" "$2" CM_COMP_FAVORITE_ON CM_COMP_FAVORITE_ELIGIBLE
}

# Handle [s]: toggle startup-at-login selection.
# Parameters: $1 - repo; $2 - component id. Returns: 0 always.
_cm_key_startup() {
  _cm_toggle_flag_array "$1" "$2" CM_COMP_STARTUP_ON CM_COMP_STARTUP_ELIGIBLE
}

# Handle [p]: toggle all-workspaces persistence (clears any workspace pin).
# Parameters: $1 - repo; $2 - component id. Returns: 0 always.
_cm_key_sticky() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s id=%s\n' "$1" "$2" >&2
  local repo="$1" id="$2"
  [[ -z "$id" ]] && return 0
  cm_component_available "$repo" "$id" || return 0
  [[ "${CM_COMP_STICKY_ELIGIBLE[$repo|$id]:-0}" == "1" ]] || return 0
  CM_COMP_UNINSTALL[$repo|$id]=0
  if [[ "${CM_COMP_STICKY_ON[$repo|$id]:-0}" == "1" ]]; then
    CM_COMP_STICKY_ON[$repo|$id]=0
  else
    # A window cannot be pinned to one workspace and shown on all of
    # them at once, so [p] clears any [1-9] assignment (and vice versa).
    CM_COMP_STICKY_ON[$repo|$id]=1
    CM_COMP_WORKSPACE[$repo|$id]=0
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Handle [m]: cycle the per-application monitor assignment.
# Parameters: $1 - repo; $2 - component id. Returns: 0 always.
_cm_key_monitor() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s id=%s\n' "$1" "$2" >&2
  local repo="$1" id="$2" monitor_next
  [[ -z "$id" ]] && return 0
  cm_component_available "$repo" "$id" || return 0
  [[ "${CM_COMP_MONITOR_ELIGIBLE[$repo|$id]:-0}" == "1" ]] || return 0
  (( CM_MONITOR_COUNT > 1 )) || return 0
  CM_COMP_UNINSTALL[$repo|$id]=0
  # Cycle 0 (no pin - keep the session's own placement) -> 1 .. N -> 0.
  monitor_next=$(( ${CM_COMP_MONITOR[$repo|$id]:-0} + 1 ))
  (( monitor_next > CM_MONITOR_COUNT )) && monitor_next=0
  CM_COMP_MONITOR[$repo|$id]="$monitor_next"
  isc_log_info "monitor action repo=$repo component=$id monitor=$monitor_next"
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Handle [1-9]: pin an app to a workspace (clears all-workspaces persistence).
# Parameters: $1 - repo; $2 - component id; $3 - workspace number. Returns: 0.
_cm_key_workspace() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s id=%s workspace=%s\n' "$1" "$2" "$3" >&2
  local repo="$1" id="$2"
  [[ -z "$id" ]] && return 0
  cm_component_available "$repo" "$id" || return 0
  [[ "${CM_COMP_WORKSPACE_ELIGIBLE[$repo|$id]:-0}" == "1" ]] || return 0
  CM_COMP_UNINSTALL[$repo|$id]=0
  CM_COMP_WORKSPACE[$repo|$id]="$3"
  if [[ "$3" =~ ^[1-9]$ ]]; then
    CM_COMP_STICKY_ON[$repo|$id]=0
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Handle [r]: mark every installed component for reconfigure.
# Parameters: $1 - repo; remaining - component ids. Returns: 0 always.
_cm_key_reconfig() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s ids=%s\n' "$1" "${*:2}" >&2
  local repo="$1" id
  shift
  # Mark every installed component for reconfigure (idempotent re-apply).
  for id in "$@"; do
    if [[ "${CM_COMP_INSTALLED[$repo|$id]:-0}" == "1" ]] && cm_component_available "$repo" "$id"; then
      CM_COMP_ON[$repo|$id]=1
      CM_COMP_UNINSTALL[$repo|$id]=0
    fi
  done
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Handle [a]: select every available component.
# Parameters: $1 - repo; remaining - component ids. Returns: 0 always.
_cm_key_all() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s ids=%s\n' "$1" "${*:2}" >&2
  local repo="$1" id
  shift
  for id in "$@"; do
    if cm_component_available "$repo" "$id"; then
      CM_COMP_ON[$repo|$id]=1
      CM_COMP_UNINSTALL[$repo|$id]=0
    fi
  done
  cm_reconcile_dependencies "$repo"
  cm_run_post_toggle_callback
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Handle [n]: clear all selections (locked components stay on).
# Parameters: $1 - repo; remaining - component ids. Returns: 0 always.
_cm_key_none() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s ids=%s\n' "$1" "${*:2}" >&2
  local repo="$1" id
  shift
  # Locked components stay on even when the user clears all selections.
  for id in "$@"; do
    cm_component_locked "$repo" "$id" && continue
    CM_COMP_ON[$repo|$id]=0
  done
  cm_run_post_toggle_callback
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Drive the component checklist for one repo until the user leaves it.
#
# Arguments:
#   $1 - repo id
#   $2 - "standalone" to make ENTER accept and return 0 / q-Esc return 1, or
#        "embedded" to make ENTER and LEFT return 0 (back to the parent menu).
#
# Returns:
#   0 when accepted / returned to parent; 1 when cancelled in standalone mode.
cm_submenu_loop() {
  local repo="$1" mode="${2:-embedded}"
  local -a ids=()
  local sel=0 key id title footer
  cm_comp_ids_for_repo "$repo" ids
  title="Configure components"
  footer="$(cm_submenu_footer "$repo" "$mode")"
  if [[ "$mode" != "standalone" ]]; then
    cm_show_cursor
  fi
  if (( ${#ids[@]} == 0 )); then
    cm_clear
    printf '  \033[1m%s\033[0m\n\n' "$title"
    printf '  \033[2mNo selectable components for %s.\033[0m\n\n' "${CM_REPO_LABEL[$repo]:-$repo}"
    printf '  \033[2m%s\033[0m\n' "$footer"
    cm_read_key >/dev/null
    return 0
  fi
  while true; do
    cm_reconcile_dependencies "$repo"
    (( sel < 0 )) && sel=0
    (( ${#ids[@]} > 0 && sel >= ${#ids[@]} )) && sel=$(( ${#ids[@]} - 1 ))
    cm_render_submenu "$repo" "$sel" "$title" "$footer"
    key="$(cm_read_key)"
    case "$key" in
      UP)    sel=$((sel - 1)) ;;
      DOWN)  sel=$((sel + 1)) ;;
      SPACE)   _cm_key_space "$repo" "${ids[$sel]:-}" "$sel" "$title" "$footer" ;;
      RIGHT)   _cm_key_right "$repo" "${ids[$sel]:-}" "$sel" "$title" "$footer" ;;
      UNINSTALL) _cm_key_uninstall "$repo" "${ids[$sel]:-}" ;;
      FAVORITE) _cm_key_favorite "$repo" "${ids[$sel]:-}" ;;
      STARTUP)  _cm_key_startup "$repo" "${ids[$sel]:-}" ;;
      STICKY)   _cm_key_sticky "$repo" "${ids[$sel]:-}" ;;
      MONITOR)  _cm_key_monitor "$repo" "${ids[$sel]:-}" ;;
      WORKSPACE[0-9]) _cm_key_workspace "$repo" "${ids[$sel]:-}" "${key#WORKSPACE}" ;;
      RECONFIG) _cm_key_reconfig "$repo" "${ids[@]}" ;;
      ALL)      _cm_key_all "$repo" "${ids[@]}" ;;
      NONE)     _cm_key_none "$repo" "${ids[@]}" ;;
      LEFT)
        [[ "$mode" == "embedded" ]] && return 0
        ;;
      ENTER) return 0 ;;
      ESC|QUIT)
        [[ "$mode" == "standalone" ]] && return 1
        return 0
        ;;
    esac
  done
}

# Public: run a standalone single-repo component submenu.
#
# Arguments:
#   $1 - repo id
#
# Returns:
#   0 when the user accepted (install), 1 when cancelled.
cm_single_submenu() {
  local repo="$1"
  isc_log_debug "opening standalone submenu for repo '$repo'"
  cm_hide_cursor
  trap 'cm_show_cursor' RETURN
  cm_submenu_loop "$repo" standalone
  local rc=$?
  cm_show_cursor
  cm_clear
  trap - RETURN
  isc_log_debug "standalone submenu for repo '$repo' closed with rc=$rc"
  return $rc
}
