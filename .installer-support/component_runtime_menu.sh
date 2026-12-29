#!/usr/bin/env bash
# component_runtime_menu.sh - menu-engine module discovery and menu callbacks.
#
# Sourced by component_runtime.sh (the entry facade) from the same directory.
# Owns the manifest-driven discovery of the component_menu.sh module set (the
# facade plus its component_menu_*.sh siblings, so a downloaded entry file
# pulls its whole module set), the standalone menu-repository guard, and the
# nested-configurator callback used by the shared submenu.

if [[ -n "${ISC_RUNTIME_MENU_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
ISC_RUNTIME_MENU_SOURCED=1

# Print the manifest keys that make up the menu engine's module set.
# Parameters: $1 - manifest.json path.
# Returns: 0 and prints one component_menu*.sh key per line; 1 when unreadable.
_isc_menu_module_files() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'manifest=%s\n' "$1" >&2
  local key keys
  keys="$(_isc_manifest_list_keys "$1")" || return 1
  for key in $keys; do
    [[ "$key" == component_menu*.sh ]] && printf '%s\n' "$key"
  done
  return 0
}

# Download and sha256-verify every menu module into $3, then source the entry.
# Parameters: $1 - raw entry URL; $2 - manifest.json path; $3 - staging dir.
# Returns: 0 after the verified menu facade was sourced; 1 on any failure.
_isc_download_verified_menu() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'raw=%s manifest=%s staging=%s\n' "$1" "$2" "$3" >&2
  local raw="$1" manifest="$2" staging="$3" key
  local -a menu_files=()
  while IFS= read -r key; do
    [[ -n "$key" ]] && menu_files+=("$key")
  done < <(_isc_menu_module_files "$manifest")
  if (( ${#menu_files[@]} == 0 )); then
    isc_log_error "manifest $manifest lists no component_menu*.sh modules — aborting"
    return 1
  fi
  for key in "${menu_files[@]}"; do
    if [[ ! -f "$staging/$key" ]]; then
      if ! _isc_download "${raw%/*}/$key" "$staging/$key"; then
        isc_log_error "could not download menu module $key from ${raw%/*}/$key"
        echo "ERROR: could not download the menu module $key from ${raw%/*}/$key." >&2
        return 1
      fi
    fi
  done
  # Verify every downloaded module against the manifest BEFORE sourcing.
  for key in "${menu_files[@]}"; do
    if ! _isc_verify_file_sha256 "$manifest" "$staging/$key" "$key"; then
      isc_log_error "sha256 verification failed for downloaded $key — aborting"
      echo "ERROR: sha256 verification failed for the downloaded $key against $manifest; nothing was sourced." >&2
      return 1
    fi
  done
  # shellcheck source=/dev/null
  source "$staging/component_menu.sh"
  return 0
}

# Accept only this standalone repository's menu callback target.
# Parameters: $1 - converted repository name. Returns: zero or two.
_isc_validate_menu_repository() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repository=%s\n' "$1" >&2
  if [[ "$1" != "${ISC_REPO_NAME:-repo}" ]]; then
    printf 'ERROR: unknown menu repository: %s\n' "$1" >&2
    return 2
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# Configure a component from the common standalone selection screen.
# Parameters: $1 - repository; $2 - component. Returns: callback status.
_isc_menu_configure_callback() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repository=%s component=%s\n' "$1" "$2" >&2
  local rc status_fn
  _isc_validate_menu_repository "$1" || { [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '2\n' >&2; return 2; }
  _isc_configure_component "$2" || { rc=$?; [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2; return "$rc"; }
  status_fn="$(_isc_field "$2" 9)"
  if [[ -n "$status_fn" ]] && declare -F "$status_fn" >/dev/null 2>&1; then
    CM_COMP_CONFIG_VALUE[$1|$2]="$("$status_fn" 2>/dev/null || true)"
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}
