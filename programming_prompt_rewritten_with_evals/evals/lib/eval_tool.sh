#!/usr/bin/env bash
# Run one Rust eval tool, building it first when its sources changed.
# Usage: eval_tool.sh <tool> [arguments]
set -euo pipefail
TOOLS_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../tools" && pwd)"
BINARY="$TOOLS_DIR/target/release/eval-tools"

# Require cargo, which is only needed to build or test the tools.
# Parameters: none.
# Returns: 0 when cargo is available; exits 127 otherwise.
require_cargo() {
  if ! command -v cargo >/dev/null 2>&1; then
    echo "eval_tool: cargo is required to build $TOOLS_DIR (install Rust from https://rustup.rs)" >&2
    exit 127
  fi
}

# Build the binary when it is missing or older than any source file.
# Parameters: none.
# Returns: the cargo build status.
build_if_stale() {
  if [[ -x "$BINARY" && -z "$(find "$TOOLS_DIR/src" "$TOOLS_DIR/Cargo.toml" "$TOOLS_DIR/Cargo.lock" -newer "$BINARY" -print -quit)" ]]; then
    return 0
  fi
  require_cargo
  cargo build --quiet --release --locked --manifest-path "$TOOLS_DIR/Cargo.toml" --target-dir "$TOOLS_DIR/target" >&2
  touch "$BINARY"
}

tool="${1:?usage: eval_tool.sh <tool> [arguments]}"
shift
if [[ "${1:-}" == "self-test" ]]; then
  require_cargo
  exec cargo test --quiet --locked --manifest-path "$TOOLS_DIR/Cargo.toml" --target-dir "$TOOLS_DIR/target" "${tool//-/_}"
fi
build_if_stale
exec "$BINARY" "$tool" "$@"
