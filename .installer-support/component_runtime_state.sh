#!/usr/bin/env bash
# component_runtime_state.sh - selection state, config module loading, usage.
#
# Sourced by component_runtime.sh (the entry facade) from the same directory.
# Owns loading installation_config.sh from the framework directory, building
# the CM_* menu state arrays for a standalone run, and the --help text.

if [[ -n "${ISC_RUNTIME_STATE_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
ISC_RUNTIME_STATE_SOURCED=1

# Load installation_config.sh from the framework directory when available.
_isc_load_config_module() {
  declare -F isc_config_apply_active >/dev/null 2>&1 && return 0
  local here dir
  here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  for dir in "${ISC_COMPONENT_LIB_DIR:-}" "$here"; do
    [[ -n "$dir" && -f "$dir/installation_config.sh" ]] || continue
    ISC_CONFIG_REPO_ROOT="${SCRIPT_DIR:-$PWD}"
    # shellcheck source=/dev/null
    source "$dir/installation_config.sh" && return 0
  done
  isc_log_warn "installation_config.sh not found — config flags disabled"
  return 1
}

# Populate standalone component state, including headless export fields.
# Parameters: none. Returns: zero after preparing state, or the failing detector status.
_isc_prepare_selection_state() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'parameters=none\n' >&2
  local repo="${ISC_REPO_NAME:-repo}" id def rc
  if ! declare -p CM_REPOS >/dev/null 2>&1; then
    declare -gA CM_REPO_LABEL CM_REPO_ENABLED CM_REPO_AWARE
    declare -gA CM_COMP_IDS CM_COMP_LABEL CM_COMP_SECTION CM_COMP_REQUIRES CM_COMP_ON
    declare -gA CM_COMP_INSTALLED CM_COMP_UNINSTALL
    declare -gA CM_COMP_FAVORITE_ELIGIBLE CM_COMP_FAVORITE_ON CM_COMP_FAVORITE_DESKTOPS
    declare -gA CM_COMP_STARTUP_ELIGIBLE CM_COMP_STARTUP_ON CM_COMP_STARTUP_SPECS
    declare -gA CM_COMP_WORKSPACE_ELIGIBLE CM_COMP_WORKSPACE CM_COMP_WORKSPACE_SPECS
    declare -gA CM_COMP_STICKY_ELIGIBLE CM_COMP_STICKY_ON CM_COMP_STICKY_SPECS
    declare -gA CM_COMP_MONITOR_ELIGIBLE CM_COMP_MONITOR
    declare -gA CM_COMP_CONFIGURE_ELIGIBLE CM_COMP_CONFIG_VALUE CM_COMP_CONFIGURE_ON_SELECT
    declare -ga CM_REPOS
  fi
  CM_REPOS=("$repo")
  CM_REPO_LABEL[$repo]="${ISC_REPO_LABEL:-$repo}"
  CM_REPO_ENABLED[$repo]=1
  local ids=""
  while IFS= read -r id; do
    [[ -z "$id" ]] && continue
    ids+="$id "
    CM_COMP_LABEL[$repo|$id]="$(_isc_field "$id" 1)"
    CM_COMP_SECTION[$repo|$id]="$(_isc_field "$id" 6)"
    CM_COMP_REQUIRES[$repo|$id]="$(_isc_field "$id" 7)"
    if [[ -n "$(_isc_field "$id" 8)" ]]; then
      CM_COMP_CONFIGURE_ELIGIBLE[$repo|$id]=1
    else
      CM_COMP_CONFIGURE_ELIGIBLE[$repo|$id]=0
    fi
    if [[ "$(_isc_field "$id" 10)" == "select_configure" ]]; then
      CM_COMP_CONFIGURE_ON_SELECT[$repo|$id]=1
    else
      CM_COMP_CONFIGURE_ON_SELECT[$repo|$id]=0
    fi
    CM_COMP_CONFIG_VALUE[$repo|$id]=""
    local status_fn
    status_fn="$(_isc_field "$id" 9)"
    if [[ "${ISC_EXPORT_MANIFEST_DEFAULTS:-0}" != 1 && -n "$status_fn" ]] && declare -F "$status_fn" >/dev/null 2>&1; then
      CM_COMP_CONFIG_VALUE[$repo|$id]="$("$status_fn" 2>/dev/null || true)"
    fi
    CM_COMP_UNINSTALL[$repo|$id]=0
    CM_COMP_FAVORITE_ELIGIBLE[$repo|$id]=0
    CM_COMP_FAVORITE_ON[$repo|$id]=0
    CM_COMP_STARTUP_ELIGIBLE[$repo|$id]=0
    CM_COMP_STARTUP_ON[$repo|$id]=0
    CM_COMP_WORKSPACE_ELIGIBLE[$repo|$id]=0
    CM_COMP_WORKSPACE[$repo|$id]=0
    CM_COMP_STICKY_ELIGIBLE[$repo|$id]=0
    CM_COMP_STICKY_ON[$repo|$id]=0
    if [[ "${ISC_EXPORT_MANIFEST_DEFAULTS:-0}" == "1" ]]; then
      CM_COMP_INSTALLED[$repo|$id]=0
      def="$(_isc_field "$id" 2)"
      [[ "$def" == "on" ]] && CM_COMP_ON[$repo|$id]=1 || CM_COMP_ON[$repo|$id]=0
    elif _isc_is_installed "$id"; then
      CM_COMP_INSTALLED[$repo|$id]=1
      CM_COMP_ON[$repo|$id]=0
    else
      rc=$?
      if (( rc > 1 )); then
        [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
        return "$rc"
      fi
      CM_COMP_INSTALLED[$repo|$id]=0
      def="$(_isc_field "$id" 2)"
      [[ "$def" == "on" ]] && CM_COMP_ON[$repo|$id]=1 || CM_COMP_ON[$repo|$id]=0
    fi
  done < <(_isc_all_ids)
  CM_COMP_IDS[$repo]="${ids% }"
  # The menu module (owner of cm_reconcile_dependencies) is only loaded for
  # interactive runs; a missing function must not fail this helper, or callers
  # running under `set -e` (every child install.sh) abort in the no-TTY path.
  if declare -F cm_reconcile_dependencies >/dev/null 2>&1; then
    cm_reconcile_dependencies "$repo"
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Print usage.
_isc_usage() {
  cat <<EOF
${ISC_REPO_NAME:-installer} — component-based installer

Usage:
  bash install.sh                 Interactive component selection (TTY), else defaults
  bash install.sh --config NAME   Load installation_configs/NAME (default: default.json)
  bash install.sh --default       Install all default-on components, no prompts
  bash install.sh --all           Install every component, no prompts
  bash install.sh --select a,b,c  Install exactly these component ids, no prompts
  bash install.sh --reconfigure a,b,c  Re-apply config of these (idempotent re-run)
  bash install.sh --uninstall a,b,c    Uninstall exactly these component ids
  bash install.sh --auth          Allow authenticated Git clone/pull in components
  bash install.sh --list-components  List: id<TAB>label<TAB>default[<TAB>section[<TAB>requires]]
  bash install.sh --list-configurable-components  List ids with nested detail screens
  bash install.sh --list-select-configure-components  List ids that configure on select
  bash install.sh --list-component-config-values  List editable ids and current values
  bash install.sh --configure-component ID  Open one nested detail screen
  bash install.sh --detect        Show install state as: id<TAB>installed|absent
  bash install.sh --export-selection  Export resolved selection as JSON (side-effect free)
  bash install.sh --help          Show this help

Components:
$(_isc_list_components | sed 's/^/  /')
EOF
}
