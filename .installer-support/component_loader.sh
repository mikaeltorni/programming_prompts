#!/usr/bin/env bash
# component_loader.sh - Resolve and activate the shared installer component
# framework from a single source of truth.
#
# This repository (linux_installation_scripts_functions) owns the reusable
# installer selection framework: component_menu.sh (the pure-Bash TUI) and
# component_runtime.sh (the per-repository --list-components/--select/--default
# contract). Consuming repositories do NOT vendor copies of those files; instead
# each repository's install.sh sources this loader and calls
# isc_activate_components, which locates the framework next to a sibling
# checkout of this repository or downloads it on demand. Editing the framework
# here updates every standalone installer automatically.
#
# Resolution order for the library directory:
#   1. $ISC_COMPONENT_LIB_DIR        (explicit override)
#   2. $ISC_FUNCTIONS_DIR            (explicit path to this repo)
#   3. $ISC_LOADER_DIR               (the directory this loader was sourced from)
#   4. $SCRIPT_DIR/../linux_installation_scripts_functions   (sibling checkout)
#   5. $HOME/projects/linux_installation_scripts_functions   (default checkout)
#   6. download into $XDG_CACHE_HOME/installation_scripts/components
#
# The download fallback (step 6) is pinned to a full commit SHA (see
# ISC_FUNCTIONS_PINNED_REF below) and every downloaded file is verified against
# the sha256 entries in .installer-support/manifest.json before anything is
# sourced; a mismatch or a missing manifest/entry aborts the whole load.
#
# Usage (from a consuming install.sh):
#   source "<sibling-or-curled>/component_loader.sh"
#   isc_activate_components            # sources the runtime (and menu on demand)
#   source "$SCRIPT_DIR/installer/components.sh"
#   component_main "$@"

if [[ -n "${ISC_LOADER_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
ISC_LOADER_SOURCED=1

# ISC_LOADER_DIR - the directory this loader was sourced from, when it is a real
# on-disk checkout. Consumers source this file by absolute path after locating it
# themselves, so its own location is the most reliable pointer back to the rest
# of the framework: it needs no environment hint and survives checkouts outside
# ~/projects as well as root/sudo runs where $HOME changes. It is empty when the
# loader was piped in (curl | bash), where BASH_SOURCE is not a real directory.
ISC_LOADER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd 2>/dev/null)" || ISC_LOADER_DIR=""
if [[ -n "$ISC_LOADER_DIR" && ! -f "$ISC_LOADER_DIR/component_loader.sh" ]]; then
  ISC_LOADER_DIR=""
fi
export ISC_LOADER_DIR

# Ensure the centralized logging helpers exist. Source component_logging.sh from
# next to this loader when present, otherwise define silent no-op stubs so every
# isc_log* call below is always safe (logging must never abort an installer).
if ! declare -F isc_log >/dev/null 2>&1; then
  if [[ -n "$ISC_LOADER_DIR" && -f "$ISC_LOADER_DIR/component_logging.sh" ]]; then
    # shellcheck source=/dev/null
    source "$ISC_LOADER_DIR/component_logging.sh"
  fi
fi
if ! declare -F isc_log >/dev/null 2>&1; then
  isc_log()         { :; }
  isc_log_verbose() { :; }
  isc_log_debug()   { :; }
  isc_log_info()    { :; }
  isc_log_warn()    { :; }
  isc_log_error()   { :; }
fi

# _isc_download - fetch one URL to a destination file with curl or wget.
# Parameters: $1 - URL to fetch; $2 - destination file path.
# Returns: 0 when the file was written; 1 when no downloader exists or the fetch failed.
_isc_download() {
  local url="$1" dest="$2"
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$url" -o "$dest"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$dest" "$url"
  else
    isc_log_error "neither curl nor wget available to download $url"
    return 1
  fi
}

# _isc_find_manifest - locate the repo-local integrity manifest for a framework
# directory. The manifest lives at .installer-support/manifest.json under the
# framework root (repo checkout or download cache) or at the root of a vendored
# support copy, where manifest.json sits next to the framework files.
# Parameters: $1 - candidate framework root directory (may be empty).
# Returns: 0 and prints the manifest path when found; 1 when no manifest exists.
_isc_find_manifest() {
  local dir="${1:-}" m
  [[ -n "$dir" ]] || return 1
  for m in "$dir/.installer-support/manifest.json" "$dir/manifest.json"; do
    if [[ -f "$m" ]]; then
      printf '%s\n' "$m"
      return 0
    fi
  done
  return 1
}

# _isc_manifest_expected_sha256 - print the manifest's expected sha256 for one
# framework file.
# Parameters: $1 - manifest.json path; $2 - file key relative to the framework root.
# Returns: 0 and prints the 64-hex digest; 1 when the manifest is unreadable or
#   has no entry for the key (fail closed).
_isc_manifest_expected_sha256() {
  local manifest="$1" key="$2" hash=""
  if command -v python3 >/dev/null 2>&1; then
    hash="$(python3 -c 'import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        files = json.load(handle)["files"]
    print(files[sys.argv[2]])
except Exception:
    sys.exit(1)' "$manifest" "$key" 2>/dev/null)" || return 1
  elif command -v jq >/dev/null 2>&1; then
    hash="$(jq -r --arg key "$key" '.files[$key] // empty' "$manifest" 2>/dev/null)" || return 1
  else
    isc_log_error "neither python3 nor jq available to read $manifest"
    return 1
  fi
  [[ "$hash" =~ ^[0-9a-fA-F]{64}$ ]] || return 1
  printf '%s\n' "$hash"
}

# _isc_manifest_source_revision - print the manifest's source_revision field.
# Parameters: $1 - manifest.json path.
# Returns: 0 and prints the revision string; 1 when the manifest is unreadable
#   or has no source_revision (fail closed).
_isc_manifest_source_revision() {
  local manifest="$1" rev=""
  if command -v python3 >/dev/null 2>&1; then
    rev="$(python3 -c 'import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        print(json.load(handle)["source_revision"])
except Exception:
    sys.exit(1)' "$manifest" 2>/dev/null)" || return 1
  elif command -v jq >/dev/null 2>&1; then
    rev="$(jq -r '.source_revision // empty' "$manifest" 2>/dev/null)" || return 1
  else
    isc_log_error "neither python3 nor jq available to read $manifest"
    return 1
  fi
  [[ -n "$rev" ]] || return 1
  printf '%s\n' "$rev"
}

# _isc_verify_file_sha256 - verify one file's sha256 against its manifest entry
# before the file may be sourced.
# Parameters: $1 - manifest.json path; $2 - file path to verify; $3 - manifest key.
# Returns: 0 when the digest matches the manifest entry; 1 on mismatch, missing
#   entry, or unreadable file/manifest (fail closed).
_isc_verify_file_sha256() {
  local manifest="$1" file="$2" key="$3" expected actual
  expected="$(_isc_manifest_expected_sha256 "$manifest" "$key")" || {
    isc_log_error "manifest $manifest has no usable sha256 entry for $key"
    return 1
  }
  command -v sha256sum >/dev/null 2>&1 || { isc_log_error "sha256sum unavailable"; return 1; }
  actual="$(sha256sum "$file" 2>/dev/null | awk '{print $1}')"
  [[ -n "$actual" ]] || { isc_log_error "cannot hash $file"; return 1; }
  if [[ "${actual,,}" != "${expected,,}" ]]; then
    isc_log_error "sha256 mismatch for $key: expected $expected, got $actual"
    return 1
  fi
  isc_log_debug "sha256 verified for $key"
  return 0
}

# Repository identity and download location. The default ref is a pinned full
# commit SHA — the same value recorded as source_revision in
# .installer-support/manifest.json — never a mutable branch name, so a pushed
# change cannot alter what curl|bash executes. Override ISC_FUNCTIONS_REF to
# select a different ref, or ISC_FUNCTIONS_RAW for a private mirror; either way
# every downloaded file is still verified against the manifest (fail closed).
ISC_FUNCTIONS_PINNED_REF="33d7d1306ec15a46ac11523c540008efc132af08"
ISC_FUNCTIONS_REPO="${ISC_FUNCTIONS_REPO:-linux_installation_scripts_functions}"
ISC_FUNCTIONS_REF="${ISC_FUNCTIONS_REF:-$ISC_FUNCTIONS_PINNED_REF}"
ISC_FUNCTIONS_RAW="${ISC_FUNCTIONS_RAW:-https://raw.githubusercontent.com/mikaeltorni/${ISC_FUNCTIONS_REPO}/${ISC_FUNCTIONS_REF}}"

# _isc_resolve_verify_manifest - locate the integrity manifest used to verify
#   downloads: the vendored copy next to this loader (the trust anchor) when
#   present, otherwise the manifest at the framework root (the cache),
#   downloading it from the selected ref first. When the manifest itself was
#   fetched and the ref is a full commit SHA, the manifest must record the same
#   revision (fail closed).
#   Parameters: $1 - cache directory used for the framework download fallback.
#   Returns: 0 and prints the manifest path; 1 when no usable manifest exists.
_isc_resolve_verify_manifest() {
  local cache="$1" verify_manifest="" downloaded_manifest=0 manifest_rev
  if _isc_find_manifest "${ISC_LOADER_DIR:-}" >/dev/null 2>&1; then
    verify_manifest="$(_isc_find_manifest "${ISC_LOADER_DIR:-}")"
    isc_log_debug "verifying downloads against vendored manifest: $verify_manifest"
  else
    verify_manifest="$cache/.installer-support/manifest.json"
    if [[ ! -f "$verify_manifest" || "${ISC_FUNCTIONS_REFRESH:-0}" == "1" ]]; then
      mkdir -p "$cache/.installer-support" 2>/dev/null \
        || { isc_log_error "cannot create $cache/.installer-support"; [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2; return 1; }
      isc_log_debug "downloading manifest.json from $ISC_FUNCTIONS_RAW"
      if ! _isc_download "$ISC_FUNCTIONS_RAW/.installer-support/manifest.json" "$verify_manifest"; then
        rm -f "$verify_manifest"
        isc_log_error "manifest.json download failed from $ISC_FUNCTIONS_RAW"
        echo "ERROR: could not download the integrity manifest (.installer-support/manifest.json); refusing to load unverified framework files." >&2
        [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
        return 1
      fi
      downloaded_manifest=1
    fi
  fi
  [[ -f "$verify_manifest" ]] || { isc_log_error "integrity manifest missing: $verify_manifest"; [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2; return 1; }
  # When the manifest itself was fetched from the selected ref and that ref is a
  # full commit SHA, the manifest must record the same revision (fail closed).
  if [[ "$downloaded_manifest" == "1" && "${ISC_FUNCTIONS_REF:-}" =~ ^[0-9a-fA-F]{40}$ ]]; then
    if ! manifest_rev="$(_isc_manifest_source_revision "$verify_manifest")" \
       || [[ -z "${manifest_rev:-}" ]] \
       || [[ "${manifest_rev,,}" != "${ISC_FUNCTIONS_REF,,}" ]]; then
      isc_log_error "manifest source_revision '${manifest_rev:-}' does not match pinned ref ${ISC_FUNCTIONS_REF}"
      echo "ERROR: integrity manifest revision does not match the pinned ref ${ISC_FUNCTIONS_REF}; aborting." >&2
      [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
      return 1
    fi
  fi
  printf '%s\n' "$verify_manifest"
}

# isc_component_lib_dir - echo a directory that contains both component_menu.sh
# and component_runtime.sh, downloading them into a cache directory when no
# local checkout is available.
#
# Parameters: none. Returns: directory on success; nonzero on failure.
isc_component_lib_dir() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'parameters=none\n' >&2
  local d cache f
  for d in \
      "${ISC_COMPONENT_LIB_DIR:-}" \
      "${ISC_FUNCTIONS_DIR:-}" \
      "${ISC_LOADER_DIR:-}" \
      "${SCRIPT_DIR:-}/../${ISC_FUNCTIONS_REPO}" \
      "${HOME}/projects/${ISC_FUNCTIONS_REPO}"; do
    [[ -n "$d" && -f "$d/component_runtime.sh" && -f "$d/component_menu.sh" ]] || continue
    isc_log_debug "resolved component library from local checkout: $d"
    ( cd "$d" && pwd )
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
    return 0
  done

  cache="${XDG_CACHE_HOME:-$HOME/.cache}/installation_scripts/components"
  mkdir -p "$cache" 2>/dev/null || { isc_log_error "cannot create cache dir: $cache"; [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2; return 1; }
  # Logging, installer helpers, and repeatable_fields.py are downloaded opportunistically
  # (they are not part of the existence gate above) so older checkouts without
  # them still resolve. The component_menu.sh / component_runtime.sh entry files
  # are thin facades that source their component_menu_*.sh / component_runtime_*.sh
  # sibling modules from the same directory, so the whole module set is downloaded.
  local framework_files=(
    component_logging.sh installer_helpers.sh safe_system_action.sh
    tmux_background_output.py repeatable_fields.py installation_config.py
    installation_config.sh component_menu.sh component_menu_aggregate.sh
    component_menu_loop.sh component_menu_render.sh component_menu_state.sh
    component_menu_tty.sh component_runtime.sh component_runtime_bootstrap.sh
    component_runtime_manifest.sh component_runtime_menu.sh
    component_runtime_operations.sh component_runtime_receipts.sh
    component_runtime_state.sh
  )
  # Integrity manifest: prefer the vendored copy next to this loader (the trust
  # anchor); otherwise the manifest at the framework root (the cache) is
  # downloaded from the selected ref first. No manifest at all means no load.
  local verify_manifest
  if ! verify_manifest="$(_isc_resolve_verify_manifest "$cache")"; then
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
    return 1
  fi
  # Every framework file is verified against the manifest BEFORE any of them can
  # be sourced; any mismatch or missing manifest entry aborts the whole load.
  if ! _isc_fetch_verified_framework_files "$cache" "$verify_manifest" "${framework_files[@]}"; then
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
    return 1
  fi
  isc_log_debug "resolved component library from download cache: $cache"
  printf '%s' "$cache"
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
}

# _isc_fetch_verified_framework_files - download missing framework files into
#   the cache and sha256-verify each one against the manifest before any of them
#   can be sourced; any mismatch or missing manifest entry aborts the whole load.
#   Parameters: $1 - cache directory; $2 - manifest.json path; remaining - file
#   keys to fetch and verify.
#   Returns: 0 when every file is present and verified; 1 on any failure.
_isc_fetch_verified_framework_files() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'cache=%s verify_manifest=%s files=%s\n' "$1" "$2" "${*:3}" >&2
  local cache="$1" verify_manifest="$2" f
  shift 2
  for f in "$@"; do
    if [[ ! -f "$cache/$f" || "${ISC_FUNCTIONS_REFRESH:-0}" == "1" ]]; then
      isc_log_debug "downloading $f from $ISC_FUNCTIONS_RAW"
      if ! _isc_download "$ISC_FUNCTIONS_RAW/$f" "$cache/$f"; then
        rm -f "$cache/$f"
        isc_log_error "download failed for $f"
        [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
        return 1
      fi
    fi
    if ! _isc_verify_file_sha256 "$verify_manifest" "$cache/$f" "$f"; then
      rm -f -- "$cache/$f" || isc_log_warn "cannot discard rejected cache entry: $f"
      isc_log_error "integrity check failed for $f — aborting framework load"
      echo "ERROR: sha256 verification failed for $f against $verify_manifest; no framework file was sourced." >&2
      [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
      return 1
    fi
  done
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
  return 0
}

# isc_activate_components - resolve the framework and source component_runtime.sh
# so component_main and the menu become available. Exports ISC_COMPONENT_LIB_DIR
# so the runtime can locate component_menu.sh from the same place.
#
# Returns:
#   0 on success; non-zero (with an error message) when the framework could not
#   be loaded.
isc_activate_components() {
  local dir
  dir="$(isc_component_lib_dir)" || {
    isc_log_error "could not resolve installer component framework (${ISC_FUNCTIONS_REPO})"
    echo "ERROR: could not resolve installer component framework (${ISC_FUNCTIONS_REPO})." >&2
    echo "       Clone ${ISC_FUNCTIONS_REPO} next to this repo, set ISC_FUNCTIONS_DIR, or enable network access." >&2
    return 1
  }
  export ISC_COMPONENT_LIB_DIR="$dir"
  isc_log_info "activating component runtime from $dir"
  # shellcheck source=/dev/null
  source "$dir/component_runtime.sh"
}

# isc_load_helpers - resolve the framework and source installer_helpers.sh so the
# shared install-time helpers (run_as_target, msg, need_cmd, apt_install, …)
# become available. Consuming installers call this from install.sh before doing
# any target-user work, instead of defining their own copies. Idempotent.
#
# Parameters: none
# Returns: zero when helpers load, otherwise the loading error status.
isc_load_helpers() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'parameters=none\n' >&2
  if declare -F run_as_target >/dev/null 2>&1 && [[ -n "${ISC_HELPERS_SOURCED:-}" ]]; then
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '0\n' >&2
    return 0
  fi
  local dir rc=0
  dir="$(isc_component_lib_dir)" || {
    isc_log_error "could not resolve installer helpers (${ISC_FUNCTIONS_REPO})"
    echo "ERROR: could not resolve installer helpers (${ISC_FUNCTIONS_REPO})." >&2
    echo "       Clone ${ISC_FUNCTIONS_REPO} next to this repo, set ISC_FUNCTIONS_DIR, or enable network access." >&2
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
    return 1
  }
  export ISC_COMPONENT_LIB_DIR="$dir"
  if [[ ! -f "$dir/installer_helpers.sh" ]]; then
    isc_log_error "installer_helpers.sh missing from resolved framework dir: $dir"
    echo "ERROR: installer_helpers.sh missing from ${ISC_FUNCTIONS_REPO}." >&2
    [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '1\n' >&2
    return 1
  fi
  isc_log_info "loading installer helpers from $dir"
  # shellcheck source=/dev/null
  source "$dir/installer_helpers.sh"
  # Also expose the shared interactive hotkey-capture helper when present, so
  # every consuming installer can offer configurable hotkeys without vendoring
  # the capture logic. Optional: older framework checkouts simply skip it.
  if [[ -f "$dir/hotkey_capture.sh" ]]; then
    # shellcheck source=/dev/null
    source "$dir/hotkey_capture.sh"
  fi
  # Shared display-monitor discovery (isc_list_monitors) used by installers that
  # persist per-application monitor placement. Optional for older checkouts.
  if [[ -f "$dir/monitor_layout.sh" ]]; then
    # shellcheck source=/dev/null
    source "$dir/monitor_layout.sh"
  fi
  # Python configurators resolve this path through ISC_REPEATABLE_FIELDS_PY.
  # It is optional for compatibility with older cached framework versions.
  [[ -f "$dir/repeatable_fields.py" ]] && \
    export ISC_REPEATABLE_FIELDS_PY="$dir/repeatable_fields.py" || rc=$?
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rc" >&2
  return "$rc"
}

# isc_load_menu - source only the TUI engine (component_menu.sh). The master
# installer uses this directly to drive the aggregate two-level menu without
# needing the per-repository runtime.
#
# Returns:
#   0 on success; non-zero when the framework could not be loaded.
isc_load_menu() {
  declare -F cm_aggregate_menu >/dev/null 2>&1 && return 0
  local dir
  dir="$(isc_component_lib_dir)" || {
    isc_log_error "could not resolve installer component framework for menu (${ISC_FUNCTIONS_REPO})"
    echo "ERROR: could not resolve installer component framework (${ISC_FUNCTIONS_REPO})." >&2
    return 1
  }
  export ISC_COMPONENT_LIB_DIR="$dir"
  isc_log_info "loading menu engine from $dir"
  # shellcheck source=/dev/null
  source "$dir/component_menu.sh"
}
