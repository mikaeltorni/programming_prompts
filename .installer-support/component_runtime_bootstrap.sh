#!/usr/bin/env bash
# component_runtime_bootstrap.sh - integrity helpers and fallbacks for the runtime.
#
# Sourced by component_runtime.sh (the entry facade) from the same directory.
# Owns the download/verify helpers shared with component_loader.sh (defined
# here only when the loader has not already provided them, so a
# standalone-sourced runtime can still verify a downloaded file against the
# repo-local manifest before sourcing it — fail closed) and the fallback
# status printer used when the repository did not define msg().

if [[ -n "${ISC_RUNTIME_BOOTSTRAP_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
ISC_RUNTIME_BOOTSTRAP_SOURCED=1

# Integrity helpers shared with component_loader.sh, which is the primary
# definition. They are defined here only when the loader has not already
# provided them, so a standalone-sourced runtime can still verify a downloaded
# file against the repo-local manifest before sourcing it (fail closed).
if ! declare -F _isc_find_manifest >/dev/null 2>&1; then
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
  # directory: .installer-support/manifest.json under the framework root, or
  # manifest.json at the root of a vendored support copy.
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

  # _isc_manifest_list_keys - print every file key recorded in a manifest, one
  # per line. Used to discover the sibling modules an entry file (for example
  # component_menu.sh) sources, so a downloaded entry pulls its whole module
  # set instead of a single file.
  # Parameters: $1 - manifest.json path.
  # Returns: 0 and prints the sorted keys; 1 when the manifest is unreadable.
  _isc_manifest_list_keys() {
    local manifest="$1" keys=""
    if command -v python3 >/dev/null 2>&1; then
      keys="$(python3 -c 'import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        print("\n".join(sorted(json.load(handle)["files"])))
except Exception:
    sys.exit(1)' "$manifest" 2>/dev/null)" || return 1
    elif command -v jq >/dev/null 2>&1; then
      keys="$(jq -r '.files | keys[]' "$manifest" 2>/dev/null)" || return 1
    else
      isc_log_error "neither python3 nor jq available to read $manifest"
      return 1
    fi
    [[ -n "$keys" ]] || return 1
    printf '%s\n' "$keys"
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
fi

# Fallback status printer if the repository did not define msg().
if ! declare -F msg >/dev/null 2>&1; then
  msg() { printf "\n==> %s\n" "$*"; }
fi
