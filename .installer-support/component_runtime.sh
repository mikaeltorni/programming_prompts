#!/usr/bin/env bash
# component_runtime.sh - Shared per-repository installer component runtime.
#
# This is the single source of truth for the standalone installer contract every
# child repository implements. A repository's install.sh sources its step
# libraries, declares a component manifest, and calls component_main "$@". This
# runtime then provides a uniform command-line interface that both humans and
# the master installer rely on:
#
#   install.sh                 # interactive submenu on a TTY, else defaults
#   install.sh --default       # install every default-on component, no prompts
#   install.sh --all           # install every component, no prompts
#   install.sh --select a,b,c  # install exactly these component ids, no prompts
#   install.sh --list-components  # print "id\tlabel\tdefault[\tsection]" lines
#   install.sh --help          # usage
#
# The manifest is an array named ISC_COMPONENTS whose entries are
# "id|label|default|function[|detect_fn[|uninstall_fn[|section[|requires]]]]", where default is "on"
# or "off" and function is the shell function that installs that component
# (already defined by the repository's sourced libraries). The trailing four
# fields are optional:
#
#   detect_fn    - returns 0 when the component is already installed on this
#                  machine, 1 when absent and greater than 1 on error. When omitted, it falls
#                  back to an install receipt (a marker file written
#                  automatically after the component's install function
#                  succeeds), so detection works for every component with no
#                  per-component code.
#   uninstall_fn - reverses the component's installation. When omitted, the
#                  component cannot be uninstalled from the menu (only its
#                  receipt is cleared). When present, the runtime runs it and
#                  then clears the receipt.
#   section      - optional visual heading in the component menu.
#   requires     - optional comma-separated component ids. A dependent can be
#                  selected only when every requirement is selected in the same
#                  run or detected as already installed.
#
#   ISC_REPO_NAME="linux_configuration_setup"
#   ISC_REPO_LABEL="GNOME desktop configuration"
#   ISC_COMPONENTS=(
#     "dark_mode|Dark mode and themes|on|configure_dark_mode|detect_dark_mode|uninstall_dark_mode"
#     "easyeffects|EasyEffects EQ presets|off|configure_easyeffects_autostart"
#   )
#   component_main "$@"
#
# The master installer discovers components with --list-components and drives
# installation with --select, so disabled repositories are skipped and partially
# selected repositories install only their chosen components. It discovers
# install state with --detect, reverses components with --uninstall, and
# re-applies configuration of already-installed components with --reconfigure
# (an idempotent re-run of the install functions).
#
# This file is the entry facade: it keeps the source guard, the logging
# bootstrap, the pinned framework revision and the public entry points
# (argument parser, read-only router, planner, component_main). The subsystem
# modules it sources from its own directory are:
#   component_runtime_bootstrap.sh - integrity/verify helpers + msg fallback
#   component_runtime_manifest.sh  - manifest accessors and list sub-commands
#   component_runtime_receipts.sh  - install receipts and detection
#   component_runtime_operations.sh- install/uninstall operations
#   component_runtime_state.sh     - selection state, config module, usage
#   component_runtime_menu.sh      - menu module discovery + menu callbacks
# The interactive menu engine itself is loaded by _isc_load_menu below: from the
# local framework directory first, else downloaded from ISC_MENU_RAW_URL at
# ISC_FUNCTIONS_REF (default: the pinned ref below) and verified against the
# repo-local integrity manifest before anything is sourced.
#
# Usage:
#   source "<dir>/component_runtime.sh"

if [[ -n "${ISC_RUNTIME_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
ISC_RUNTIME_SOURCED=1

# Ensure the centralized logging helpers exist. Source component_logging.sh from
# next to this runtime when present, otherwise define silent no-op stubs so every
# isc_log* call below is always safe (logging must never abort an installer).
if ! declare -F isc_log >/dev/null 2>&1; then
  _isc_rt_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd 2>/dev/null)" || _isc_rt_dir=""
  if [[ -n "$_isc_rt_dir" && -f "$_isc_rt_dir/component_logging.sh" ]]; then
    # shellcheck source=/dev/null
    source "$_isc_rt_dir/component_logging.sh"
  fi
  unset _isc_rt_dir
fi
if ! declare -F isc_log >/dev/null 2>&1; then
  isc_log()         { :; }
  isc_log_verbose() { :; }
  isc_log_debug()   { :; }
  isc_log_info()    { :; }
  isc_log_warn()    { :; }
  isc_log_error()   { :; }
fi

# Pinned framework revision: the full commit SHA recorded as source_revision in
# .installer-support/manifest.json (never a mutable branch name).
# component_loader.sh defines the same constant; this fallback keeps a
# standalone-sourced runtime on the pinned ref as well.
ISC_FUNCTIONS_PINNED_REF="${ISC_FUNCTIONS_PINNED_REF:-33d7d1306ec15a46ac11523c540008efc132af08}"

# Source the subsystem modules from this facade's own directory. All references
# are directory-relative so the flat exported layout in .installer-support (and
# the loader's download cache) works unchanged.
_isc_runtime_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd 2>/dev/null)" || _isc_runtime_dir=""
for _isc_runtime_module in \
  component_runtime_bootstrap.sh \
  component_runtime_manifest.sh \
  component_runtime_receipts.sh \
  component_runtime_operations.sh \
  component_runtime_state.sh \
  component_runtime_menu.sh; do
  if [[ -z "$_isc_runtime_dir" || ! -f "$_isc_runtime_dir/$_isc_runtime_module" ]]; then
    echo "ERROR: missing runtime module $_isc_runtime_module next to component_runtime.sh" >&2
    return 1 2>/dev/null || true
  fi
  # shellcheck source=/dev/null
  source "$_isc_runtime_dir/$_isc_runtime_module"
done
unset _isc_runtime_dir _isc_runtime_module

###############################################################################
# Entry point
###############################################################################

# Normalize one public component list into converted identifier arguments.
# Parameters: $1 - raw comma/whitespace list. Returns: zero and _ISC_IDS, or two for malformed syntax.
_isc_parse_ids() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'raw_ids=%s\n' "$1" >&2
  local raw="$1" id
  _ISC_IDS=()
  if [[ "$raw" == ,* || "$raw" == *, || "$raw" =~ ,[[:space:]]*, ]]; then
    printf 'ERROR: malformed component list: %s\n' "$raw" >&2
    return 2
  fi
  raw="${raw//,/ }"
  raw="${raw//$'\n'/ }"
  read -r -a _ISC_IDS <<< "$raw"
  for id in "${_ISC_IDS[@]}"; do
    if [[ ! "$id" =~ ^[a-zA-Z0-9][a-zA-Z0-9_.:-]*$ ]]; then
      printf 'ERROR: malformed component identifier: %s\n' "$id" >&2
      return 2
    fi
  done
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'ids=%s status=0\n' "${_ISC_IDS[*]}" >&2
  return 0
}

# Accept only distinct converted component IDs present in this manifest.
# Parameters: $@ - converted identifiers. Returns: zero, or two before mutation on invalid IDs/resources.
_isc_validate_ids() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'ids=%s\n' "$*" >&2
  local id entry manifest_id rest found
  local -A seen=()
  if ! declare -p ISC_COMPONENTS >/dev/null 2>&1 || [[ ${#ISC_COMPONENTS[@]} -eq 0 ]]; then
    printf 'ERROR: ISC_COMPONENTS manifest is not defined\n' >&2
    return 2
  fi
  for id in "$@"; do
    found=0
    for entry in "${ISC_COMPONENTS[@]}"; do
      IFS='|' read -r manifest_id rest <<< "$entry"
      [[ "$id" != "$manifest_id" ]] || found=1
    done
    if [[ "$found" == 0 || -n "${seen[$id]:-}" ]]; then
      printf 'ERROR: unknown or duplicate component: %s\n' "$id" >&2
      return 2
    fi
    seen[$id]=1
  done
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Parse the entire command before routing any operation; reuse a prepared parse.
# Parameters: $@ - raw installer arguments. Returns: zero and converted ISC_ARGUMENT_* globals, or two.
isc_parse_arguments() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'arguments=%s\n' "$*" >&2
  local key token value mode="" origin=derived config="" auth=0 list=""
  printf -v key '%q ' "$@"
  key="$#:$key"
  if [[ "${_ISC_ARGUMENT_KEY:-unset}" == "$key" ]]; then
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
    return 0
  fi
  while (( $# )); do
    token="$1"; shift
    case "$token" in
      --auth) auth=1; continue ;;
      --config|--select|--reconfigure|--uninstall|--configure-component)
        if (( $# == 0 )) || [[ "$1" == --* ]]; then
          printf 'ERROR: missing value for %s\n' "$token" >&2
          return 2
        fi
        value="$1"; shift
        ;;
      --config=*|--select=*|--reconfigure=*|--uninstall=*|--configure-component=*)
        value="${token#*=}"; token="${token%%=*}" ;;
      --default|--all|--list-components|--list-configurable-components|--list-select-configure-components|--list-component-config-values|--detect|--export-selection|--help|-h)
        value="" ;;
      *) printf 'ERROR: unknown option or argument: %s\n' "$token" >&2; return 2 ;;
    esac
    if [[ "$token" == --config ]]; then
      if [[ -z "$value" || -n "$config" ]]; then
        printf 'ERROR: config needs one nonempty value\n' >&2
        return 2
      fi
      config="$value"
      continue
    fi
    if [[ -n "$mode" ]]; then
      printf 'ERROR: conflicting installer modes\n' >&2
      return 2
    fi
    case "$token" in
      --default) mode=default ;;
      --all) mode=all ;;
      --select|--reconfigure) mode="${token#--}"; origin=strict; list="$value" ;;
      --uninstall) mode=uninstall; list="$value" ;;
      -h) mode=--help ;;
      *) mode="$token"; list="$value" ;;
    esac
    if [[ "$token" == --configure-component && ( -z "$value" || "$value" == *[,$' \t\n']* ) ]]; then
      printf 'ERROR: configure-component requires one identifier\n' >&2
      return 2
    fi
  done
  _isc_parse_ids "$list" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  ISC_ARGUMENT_MODE="$mode"
  ISC_ARGUMENT_ORIGIN="$origin"
  ISC_ARGUMENT_CONFIG="$config"
  ISC_ARGUMENT_AUTH="$auth"
  ISC_ARGUMENT_IDS=("${_ISC_IDS[@]}")
  _ISC_ARGUMENT_KEY="$key"
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'mode=%s origin=%s config=%s auth=%s ids=%s status=0\n' "$mode" "$origin" "$config" "$auth" "${ISC_ARGUMENT_IDS[*]}" >&2
  return 0
}

# Resolve a manifest-derived default or complete selection as an argument array.
# Parameters: $1 - default/all selector. Returns: zero and _ISC_DERIVED_IDS.
_isc_resolve_derived_ids() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'selector=%s\n' "$1" >&2
  local entry id label default rest
  _ISC_DERIVED_IDS=()
  for entry in "${ISC_COMPONENTS[@]}"; do
    IFS='|' read -r id label default rest <<< "$entry"
    if [[ "$1" == all || "$default" == on ]]; then
      _ISC_DERIVED_IDS+=("$id")
    fi
  done
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'ids=%s status=0\n' "${_ISC_DERIVED_IDS[*]}" >&2
  return 0
}

# Route read-only and removal requests before an owner's separately managed core.
# Parameters: $@ - raw installer arguments. Returns: one for installation, otherwise exits with the handled status.
isc_route_readonly_args() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'arguments=%s\n' "$*" >&2
  local rc
  isc_parse_arguments "$@" || { rc=$?; [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2; exit "$rc"; }
  _isc_route_prepared "$ISC_ARGUMENT_MODE" "$ISC_ARGUMENT_ORIGIN" "$ISC_ARGUMENT_CONFIG" "$ISC_ARGUMENT_AUTH" "${ISC_ARGUMENT_IDS[@]}"; rc=$?
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
  return "$rc"
}

# Validate a converted request before an owner performs its separately managed core.
# Parameters: $1 - mode; $2 - origin; $3 - config; $4 - auth; remaining - converted IDs.
# Returns: one for installation; handled requests exit with their operation status.
_isc_route_prepared() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'mode=%s origin=%s config=%s auth=%s ids=%s\n' "$1" "$2" "$3" "$4" "${*:5}" >&2
  local rc
  _isc_validate_request_ids "$1" "${@:5}" || { rc=$?; [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2; exit "$rc"; }
  case "$1" in
    --*|uninstall)
      _isc_apply_request "$@"; rc=$?
      [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
      exit "$rc"
      ;;
  esac
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
  return 1
}


# Apply already converted configuration and authentication options.
# Parameters: $1 - config name; $2 - authentication flag. Returns: zero.
_isc_apply_options() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'config=%s auth=%s\n' "$1" "$2" >&2
  if [[ -n "$1" ]]; then
    ISC_CONFIG_NAME="$1"; ISC_CONFIG_EXPLICIT=1
    export ISC_CONFIG_NAME ISC_CONFIG_EXPLICIT
  fi
  if [[ "$2" == 1 ]]; then INSTALLER_AUTH=1; export INSTALLER_AUTH; fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Locate and source the shared menu engine, downloading it if necessary.
#
# Looks next to this runtime file first (the vendored copy), then falls back to
# downloading the whole component_menu*.sh module set from the
# installation_scripts repository at the pinned commit. Every downloaded file
# is verified against the sha256 entry for it in the repo-local
# .installer-support/manifest.json BEFORE it is sourced; any mismatch or missing
# manifest/entry aborts the load (fail closed). Returns non-zero if the engine
# could not be made available.
_isc_load_menu() {
  declare -F cm_single_submenu >/dev/null 2>&1 && return 0
  local here
  here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  # Prefer the directory resolved by component_loader.sh, then this file's own
  # directory (the two are normally the same vendored/cloned location).
  local dir
  for dir in "${ISC_COMPONENT_LIB_DIR:-}" "$here"; do
    [[ -n "$dir" && -f "$dir/component_menu.sh" ]] || continue
    isc_log_debug "sourcing menu engine from local dir: $dir"
    # shellcheck source=/dev/null
    source "$dir/component_menu.sh" && return 0
  done
  # Default to the pinned full commit SHA (source_revision in
  # .installer-support/manifest.json), never a mutable branch. ISC_MENU_RAW_URL
  # still overrides the location, but the hash check below applies regardless.
  local ref="${ISC_FUNCTIONS_REF:-$ISC_FUNCTIONS_PINNED_REF}"
  local raw="${ISC_MENU_RAW_URL:-https://raw.githubusercontent.com/mikaeltorni/linux_installation_scripts_functions/${ref}/component_menu.sh}"
  isc_log_debug "menu engine not found locally — downloading from $raw"
  local staging manifest="" m candidate
  staging="$(mktemp -d 2>/dev/null)" || { isc_log_error "mktemp failed while fetching menu engine"; return 1; }
  if ! _isc_download "$raw" "$staging/component_menu.sh"; then
    rm -rf "$staging"
    isc_log_error "could not download menu engine from $raw"
    echo "ERROR: could not download the menu engine from $raw." >&2
    return 1
  fi
  # Repo-local manifest first (the framework root, then this runtime's own
  # vendored copy); otherwise fetch the manifest published beside the remote file.
  for m in "${ISC_COMPONENT_LIB_DIR:-}" "$here"; do
    if _isc_find_manifest "$m" >/dev/null 2>&1; then
      manifest="$(_isc_find_manifest "$m")"
      break
    fi
  done
  if [[ -z "$manifest" ]]; then
    for candidate in "${raw%/*}/.installer-support/manifest.json" "${raw%/*}/manifest.json"; do
      if _isc_download "$candidate" "$staging/manifest.json"; then
        manifest="$staging/manifest.json"
        break
      fi
    done
    if [[ -z "$manifest" ]]; then
      rm -rf "$staging"
      isc_log_error "no manifest.json available to verify component_menu.sh — aborting"
      echo "ERROR: no manifest.json available to verify the downloaded component_menu.sh; aborting." >&2
      return 1
    fi
  fi
  # Download and verify the whole menu module set, then source the facade.
  if _isc_download_verified_menu "$raw" "$manifest" "$staging"; then
    rm -rf "$staging"
    return 0
  fi
  rm -rf "$staging"
  isc_log_error "could not load menu engine (downloading or verifying the menu modules failed)"
  return 1
}

# Resolve an accepted command or terminal selection without deploying its core.
# Parameters: $1 - converted install selector; remaining - converted IDs.
# Returns: zero with ISC_PLAN_ACTION and ready apply/uninstall arrays, or an error status.
_isc_plan_selection() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'mode=%s ids=%s\n' "$1" "${*:2}" >&2
  local mode="$1" repo="${ISC_REPO_NAME:-repo}" id rc
  shift
  ISC_PLAN_APPLY_IDS=(); ISC_PLAN_UNINSTALL_IDS=(); ISC_PLAN_ACTION=install
  _isc_validate_request_ids "$mode" "$@" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  case "$mode" in
    select|reconfigure) ISC_PLAN_APPLY_IDS=("$@") ;;
    default|all)
      _isc_resolve_derived_ids "$mode"
      ISC_PLAN_APPLY_IDS=("${_ISC_DERIVED_IDS[@]}")
      ;;
    "")
      _isc_prepare_selection_state || { rc=$?; [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2; return "$rc"; }
      if _isc_load_config_module; then isc_bootstrap_selection config_active; fi
      if [[ -t 0 && -t 1 ]]; then
        if _isc_load_menu; then
          CM_CONFIGURE_CALLBACK=_isc_menu_configure_callback
          if cm_single_submenu "$repo"; then rc=0; else rc=$?; fi
          if (( rc != 0 )); then
            ISC_PLAN_ACTION=cancel
            msg "Selection cancelled — nothing changed."
            [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0 action=cancel\n' >&2
            return 0
          fi
        else
          printf "ERROR: Interactive menu unavailable. Installation aborted.\n" >&2
          [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf "1\n" >&2
          return 1
        fi
        if _isc_load_config_module; then isc_config_prompt_save standalone "$repo"; fi
      fi
      # Component IDs here are serialized manifest/menu metadata, not raw CLI operands.
      for id in ${CM_COMP_IDS[$repo]:-}; do
        if [[ "${CM_COMP_UNINSTALL[$repo|$id]:-0}" == 1 ]]; then
          ISC_PLAN_UNINSTALL_IDS+=("$id")
        elif [[ "${CM_COMP_ON[$repo|$id]:-0}" == 1 ]]; then
          ISC_PLAN_APPLY_IDS+=("$id")
        fi
      done
      ;;
  esac
  _isc_validate_ids "${ISC_PLAN_APPLY_IDS[@]}" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  _isc_validate_ids "${ISC_PLAN_UNINSTALL_IDS[@]}" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  if (( ${#ISC_PLAN_UNINSTALL_IDS[@]} && ${#ISC_PLAN_APPLY_IDS[@]} == 0 )); then ISC_PLAN_ACTION=remove; fi
  ISC_SELECTED_APPLY="${ISC_PLAN_APPLY_IDS[*]}"
  ISC_SELECTED_UNINSTALL="${ISC_PLAN_UNINSTALL_IDS[*]}"
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'action=%s apply=%s uninstall=%s status=0\n' "$ISC_PLAN_ACTION" "${ISC_PLAN_APPLY_IDS[*]}" "${ISC_PLAN_UNINSTALL_IDS[*]}" >&2
  return 0
}

# Plan a request already parsed by isc_route_readonly_args before an owner's bare core call.
# Parameters: none. Returns: zero with a ready plan or an error status.
isc_plan_install() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'parameters=none\n' >&2
  local rc
  _isc_apply_options "$ISC_ARGUMENT_CONFIG" "$ISC_ARGUMENT_AUTH"
  _isc_plan_selection "$ISC_ARGUMENT_MODE" "${ISC_ARGUMENT_IDS[@]}"; rc=$?
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
  return "$rc"
}

# Execute a prepared terminal or command plan through common component operations.
# Parameters: $1 - converted selection origin. Returns: combined operation status.
_isc_apply_plan() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'origin=%s\n' "$1" >&2
  local failure=0
  _isc_validate_ids "${ISC_PLAN_APPLY_IDS[@]}" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  _isc_validate_ids "${ISC_PLAN_UNINSTALL_IDS[@]}" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  if [[ "$ISC_PLAN_ACTION" == cancel ]]; then [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2; return 0; fi
  if (( ${#ISC_PLAN_UNINSTALL_IDS[@]} )); then
    _isc_uninstall_components "${ISC_PLAN_UNINSTALL_IDS[@]}" || failure=1
  fi
  if [[ "$ISC_PLAN_ACTION" == install ]]; then
    _isc_install_components "$1" "${ISC_PLAN_APPLY_IDS[@]}" || failure=1
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$failure" >&2
  return "$failure"
}

# Dispatch one completely parsed installer request.
# Parameters: $@ - raw installer arguments. Returns: selected operation exit status.
component_main() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'arguments=%s\n' "$*" >&2
  local rc
  isc_parse_arguments "$@" || { rc=$?; [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2; return "$rc"; }
  _isc_apply_request "$ISC_ARGUMENT_MODE" "$ISC_ARGUMENT_ORIGIN" "$ISC_ARGUMENT_CONFIG" "$ISC_ARGUMENT_AUTH" "${ISC_ARGUMENT_IDS[@]}"; rc=$?
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
  return "$rc"
}

# Apply converted options and invoke installation, removal or read-only operations.
# Parameters: $1 - mode; $2 - origin; $3 - config; $4 - auth; remaining - converted IDs. Returns: operation status.
_isc_apply_request() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'mode=%s origin=%s config=%s auth=%s ids=%s\n' "$1" "$2" "$3" "$4" "${*:5}" >&2
  local mode="$1" origin="$2" config="$3" auth="$4" rc=0
  shift 4
  _isc_validate_request_ids "$mode" "$@" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  _isc_apply_options "$config" "$auth"
  case "$mode" in
    --list-components) _isc_list_components ;;
    --list-configurable-components) _isc_list_configurable_components ;;
    --list-select-configure-components) _isc_list_select_configure_components ;;
    --list-component-config-values) _isc_list_component_config_values ;;
    --configure-component) _isc_configure_component "$@" ;;
    --detect) _isc_detect_all ;;
    --help) _isc_usage ;;
    --export-selection)
      local bootstrap_mode="manifest"
      [[ "${ISC_CONFIG_EXPLICIT:-0}" == "1" ]] && bootstrap_mode="config_export"
      if _isc_load_config_module; then
        ISC_EXPORT_MANIFEST_DEFAULTS=1 _isc_prepare_selection_state &&
          isc_bootstrap_selection "$bootstrap_mode" &&
          isc_config_export_json "standalone" "${ISC_REPO_NAME:-repo}" "/dev/stdout"
      else
        printf 'ERROR: selection export requires installation_config.sh\n' >&2
        [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
        return 1
      fi
      ;;
    default|all)
      _isc_resolve_derived_ids "$mode"
      _isc_install_components "$origin" "${_ISC_DERIVED_IDS[@]}"; rc=$?
      [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
      return "$rc"
      ;;
    select|reconfigure) _isc_install_components "$origin" "$@"; rc=$?; [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2; return "$rc" ;;
    uninstall) _isc_uninstall_components "$@"; rc=$?; [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2; return "$rc" ;;
    "")
      _isc_plan_selection "$mode" "$@" || { rc=$?; [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2; return "$rc"; }
      _isc_apply_plan "$origin"; rc=$?
      [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
      return "$rc"
      ;;
  esac
  rc=$?
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
  return "$rc"
}
