#!/usr/bin/env bash
# component_runtime_manifest.sh - ISC_COMPONENTS manifest accessors and queries.
#
# Sourced by component_runtime.sh (the entry facade) from the same directory.
# Owns the field accessor for the "id|label|default|function[|detect[|uninstall[|
# section[|requires[|configure[|status[|select_configure]]]]]]]]]" manifest
# entries, the id listings, the read-only list sub-commands, the nested
# configurator runner, and the requirement predicate.

if [[ -n "${ISC_RUNTIME_MANIFEST_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
ISC_RUNTIME_MANIFEST_SOURCED=1

# Echo the field at index $2 (0-based) of the manifest entry for id $1.
#
# Arguments:
#   $1 - component id to look up.
#   $2 - field index: 0=id, 1=label, 2=default, 3=function, 4=detect,
#        5=uninstall, 6=section, 7=requires, 8=nested configurator,
#        9=config status function, 10="select_configure" when toggling the
#        component on in a menu must immediately open its nested configurator
#        (used for components that cannot install without a typed setting,
#        e.g. a repository name).
#
# Returns:
#   0 and prints the requested field when the id exists; 1 when no entry matches.
_isc_field() {
  local want_id="$1" field="$2" entry id label def fn detect uninstall section requires configure status select_configure
  for entry in "${ISC_COMPONENTS[@]}"; do
    IFS='|' read -r id label def fn detect uninstall section requires configure status select_configure <<<"$entry"
    if [[ "$id" == "$want_id" ]]; then
      case "$field" in
        0) printf '%s' "$id" ;;
        1) printf '%s' "$label" ;;
        2) printf '%s' "$def" ;;
        3) printf '%s' "$fn" ;;
        4) printf '%s' "$detect" ;;
        5) printf '%s' "$uninstall" ;;
        6) printf '%s' "$section" ;;
        7) printf '%s' "$requires" ;;
        8) printf '%s' "$configure" ;;
        9) printf '%s' "$status" ;;
        10) printf '%s' "$select_configure" ;;
      esac
      return 0
    fi
  done
  return 1
}

# Echo all component ids in manifest order, one per line.
#
# Arguments:
#   none (reads the ISC_COMPONENTS manifest).
#
# Returns:
#   0; prints every component id on its own line.
_isc_all_ids() {
  local entry id rest
  for entry in "${ISC_COMPONENTS[@]}"; do
    IFS='|' read -r id rest <<<"$entry"
    printf '%s\n' "$id"
  done
}

# Echo the ids whose default field is "on", in manifest order, one per line.
#
# Arguments:
#   none (reads the ISC_COMPONENTS manifest).
#
# Returns:
#   0; prints each default-on component id on its own line.
_isc_default_ids() {
  local entry id label def rest
  for entry in "${ISC_COMPONENTS[@]}"; do
    IFS='|' read -r id label def rest <<<"$entry"
    [[ "$def" == "on" ]] && printf '%s\n' "$id"
  done
}

# Print "id<TAB>label<TAB>default[<TAB>section[<TAB>requires]]" for every
# component. Consumed
# by the master installer to build the aggregate menu without sourcing internals.
#
# Arguments:
#   none (reads the ISC_COMPONENTS manifest).
#
# Returns:
#   0; prints one tab-separated line per component.
_isc_list_components() {
  local entry id label def fn detect uninstall section requires configure
  for entry in "${ISC_COMPONENTS[@]}"; do
    IFS='|' read -r id label def fn detect uninstall section requires configure <<<"$entry"
    if [[ -n "$requires" ]]; then
      printf '%s\t%s\t%s\t%s\t%s\n' "$id" "$label" "$def" "$section" "$requires"
    elif [[ -n "$section" ]]; then
      printf '%s\t%s\t%s\t%s\n' "$id" "$label" "$def" "$section"
    else
      printf '%s\t%s\t%s\n' "$id" "$label" "$def"
    fi
  done
}

# List component ids that expose repository-owned nested configuration screens.
_isc_list_configurable_components() {
  local id configure
  while IFS= read -r id; do
    configure="$(_isc_field "$id" 8)"
    [[ -n "$configure" ]] && printf '%s\n' "$id"
  done < <(_isc_all_ids)
  return 0
}

# List component ids whose nested configurator must open immediately when the
# component is toggled on in a menu (manifest field 10 = "select_configure").
_isc_list_select_configure_components() {
  local id
  while IFS= read -r id; do
    [[ "$(_isc_field "$id" 10)" == "select_configure" ]] && printf '%s\n' "$id"
  done < <(_isc_all_ids)
  return 0
}

# Print ``id<TAB>friendly current value`` for editable components whose tenth
# manifest field names a side-effect-free status function.
_isc_list_component_config_values() {
  local id status value
  while IFS= read -r id; do
    status="$(_isc_field "$id" 9)"
    [[ -n "$status" ]] || continue
    declare -F "$status" >/dev/null 2>&1 || continue
    value="$("$status" 2>/dev/null || true)"
    [[ -n "$value" ]] && printf '%s\t%s\n' "$id" "$value"
  done < <(_isc_all_ids)
}

# Run one component's nested configurator without installing the component.
_isc_configure_component() {
  local id="$1" configure
  configure="$(_isc_field "$id" 8)" || {
    isc_log_error "unknown component requested for nested configuration: $id"
    return 2
  }
  if [[ -z "$configure" ]] || ! declare -F "$configure" >/dev/null 2>&1; then
    isc_log_error "component '$id' has no callable nested configurator"
    return 2
  fi
  isc_log_info "running nested configurator component=$id function=$configure"
  "$configure"
}

# Decide whether every requirement for component id $1 is either selected in
# the current operation or already installed. This mirrors the interactive
# menu guard for explicit --select/--default/--all invocations.
#
# Arguments:
#   $1 - dependent component id.
#   $2 - normalized successfully-completed id string padded with spaces.
#
# Returns:
#   0 when all requirements are satisfied; 1 otherwise.
_isc_requirements_satisfied() {
  local id="$1" completed="$2" raw requirement
  raw="$(_isc_field "$id" 7)"
  [[ -z "$raw" ]] && return 0
  for requirement in ${raw//,/ }; do
    [[ -n "$requirement" ]] || continue
    if [[ "$completed" == *" $requirement "* ]] || _isc_is_installed "$requirement"; then
      continue
    fi
    return 1
  done
  return 0
}
