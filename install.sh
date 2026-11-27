#!/usr/bin/env bash
# Portable standalone component installer and selection menu.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_USER="${SUDO_USER:-${USER:-$(id -un)}}"
TARGET_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
TARGET_UID="$(id -u "$TARGET_USER")"
RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$TARGET_UID}"
USER_BUS="${DBUS_SESSION_BUS_ADDRESS:-unix:path=$RUNTIME_DIR/bus}"
DISPLAY_VAL="${DISPLAY:-:0}"
source "$SCRIPT_DIR/.installer-support/bootstrap.sh"
isc_load_helpers
isc_activate_components

# Install the committed Codex skill content without replacing unrelated skills.
# Parameters: none.
# Returns: the skill-copy process status.
install_codex_skills() {
  printf 'parameters=none\n' >&2
  local status=0
  run_as_target python3 "$SCRIPT_DIR/scripts/install_native_skills.py" "$SCRIPT_DIR" "$TARGET_HOME" .agents || status=$?
  printf '%s\n' "$status" >&2
  return "$status"
}

# Install the committed Claude skill content without replacing unrelated skills.
# Parameters: none.
# Returns: the skill-copy process status.
install_claude_skills() {
  printf 'parameters=none\n' >&2
  local status=0
  run_as_target python3 "$SCRIPT_DIR/scripts/install_native_skills.py" "$SCRIPT_DIR" "$TARGET_HOME" .claude || status=$?
  printf '%s\n' "$status" >&2
  return "$status"
}
ISC_REPO_NAME="mt_stack_programming_prompts"
ISC_REPO_LABEL="Programming prompt skills"
ISC_COMPONENTS=(
  "codex_skills|Codex native skills|on|install_codex_skills"
  "claude_skills|Claude native skills|on|install_claude_skills"
)
component_main "$@"
