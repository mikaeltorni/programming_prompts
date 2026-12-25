#!/usr/bin/env bash
# rust_build_helpers.sh — Shared steps of the repositories' scripts/build_*.sh
# Rust builders. Each repository sources its own exported .installer-support copy,
# so a clean clone still builds without a sibling checkout or network access.
#
# The sourcing script sets these before calling a helper:
#   REPO_ROOT - repository holding Cargo.toml, Cargo.lock and src/
#   DIST_DIR  - directory receiving the installed binary
#   DIST_BIN  - installed binary path
#   log       - function writing one diagnostic line to stderr
# shellcheck shell=bash

if [[ -n "${ISC_RUST_BUILD_HELPERS_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
ISC_RUST_BUILD_HELPERS_SOURCED=1

# Test whether a built binary is present and executable.
# Parameters: $1 - binary path. Returns: zero when executable, one otherwise.
have_binary() { [ -x "$1" ]; }

# Test whether Rust sources or manifests changed after DIST_BIN was built.
# Parameters: none. Returns: zero when DIST_BIN is missing or stale, one when fresh.
sources_newer_than_dist() {
  local bin="$DIST_BIN" newest
  [ -f "$bin" ] || return 0
  newest="$(find "$REPO_ROOT/src" "$REPO_ROOT/Cargo.toml" "$REPO_ROOT/Cargo.lock" \
    -type f -newer "$bin" 2>/dev/null | head -1 || true)"
  [ -n "$newest" ]
}

# Test whether DIST_BIN can be used without rebuilding.
# Parameters: none. Returns: zero when it is present and not stale, one otherwise.
dist_is_fresh() {
  have_binary "$DIST_BIN" && ! sources_newer_than_dist
}

# Prefer rustup cargo when present. When HOME is a sandbox (installer tests) or
# /root (sudo), the rustup proxy on PATH still needs the real user's
# CARGO_HOME/RUSTUP_HOME or it reports "no default" toolchain.
# Parameters: none. Returns: zero when cargo is on PATH, one otherwise.
ensure_cargo_on_path() {
  if [ -x "$HOME/.cargo/bin/cargo" ]; then
    # shellcheck disable=SC1091
    [ -f "$HOME/.cargo/env" ] && . "$HOME/.cargo/env"
    export PATH="$HOME/.cargo/bin:$PATH"
  fi
  if ! command -v cargo >/dev/null 2>&1; then
    return 1
  fi
  if [ -z "${RUSTUP_HOME:-}" ] && [ ! -d "$HOME/.rustup" ]; then
    local cargo_bin cargo_root rustup_dir
    cargo_bin="$(command -v cargo)"
    cargo_root="$(cd "$(dirname "$cargo_bin")/.." && pwd)"
    rustup_dir="$(cd "$cargo_root/../.rustup" 2>/dev/null && pwd || true)"
    if [ -d "$rustup_dir" ]; then
      export CARGO_HOME="${CARGO_HOME:-$cargo_root}"
      export RUSTUP_HOME="$rustup_dir"
      log "Using rustup toolchain at $RUSTUP_HOME (HOME has no .rustup)"
    fi
  fi
  command -v cargo >/dev/null 2>&1
}

# Select the container engine used when cargo is unavailable.
# Parameters: none. Returns: zero after printing docker or podman, one when neither exists.
container_engine() {
  if command -v docker >/dev/null 2>&1; then
    printf '%s\n' docker
  elif command -v podman >/dev/null 2>&1; then
    printf '%s\n' podman
  else
    return 1
  fi
}

# Hand root-owned build output back to SUDO_USER after a sudo run, so a later
# non-root build can rebuild without permission errors.
# Parameters: none. Returns: zero when nothing blocks later builds, one when chown fails.
reclaim_build_artifacts_for_invoker() {
  local owner
  [ "$(id -u)" -eq 0 ] || return 0
  owner="${SUDO_USER:-}"
  [ -n "$owner" ] && [ "$owner" != root ] || return 0
  for path in "$DIST_DIR" "$REPO_ROOT/target" "$REPO_ROOT/.cargo-container"; do
    [ -e "$path" ] || continue
    if ! chown -R "$owner:$owner" "$path"; then
      log "ERROR: could not chown $path to $owner (sudo-built artifacts would block later non-root rebuilds)"
      return 1
    fi
  done
}
