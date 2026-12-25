#!/usr/bin/env bash
# installer_helpers.sh - Shared install-time helpers (single source of truth).
#
# This repository (linux_installation_scripts_functions) owns the reusable
# installer helpers that every setup repository previously redefined on its own
# (run_as_target, msg, need_cmd, apt_install, linked-repository auth gating, the
# sudo-skip reporting, the session-bus / root guards, and the generic
# isc_env_var_notice "variable already exists" notification). Consuming installers
# resolve and source this file via isc_load_helpers (component_loader.sh) instead
# of vendoring a copy, so a fix here reaches every standalone installer.
#
# Contract: callers may define TARGET_USER, TARGET_HOME, RUNTIME_DIR,
# USER_BUS, and DISPLAY_VAL before invoking run_as_target/ensure_session_bus;
# run_as_target defaults any unset one for the invoking (or sudo-invoked) user,
# so user-mode installs stay sudo-free.
# A repository may still define repo-specific helpers (e.g. desktop-file lookup)
# in its own lib; this file holds only what was duplicated everywhere.
#
# Safe to source standalone: it loads the centralized logger when available and
# provides a no-op fallback when it is absent, so logging never aborts an
# installer.

if [[ -n "${ISC_HELPERS_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
ISC_HELPERS_SOURCED=1

# Prefer the shared file logger from this framework checkout. Some older
# consuming repositories still provide their own log LEVEL MESSAGE helper; keep
# that as a compatibility input/output while routing this file's own diagnostics
# through the centralized isc_log_* API.
if ! declare -F isc_log >/dev/null 2>&1; then
  _isc_helpers_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd 2>/dev/null)" || _isc_helpers_dir=""
  if [[ -n "$_isc_helpers_dir" && -f "$_isc_helpers_dir/component_logging.sh" ]]; then
    # shellcheck source=/dev/null
    source "$_isc_helpers_dir/component_logging.sh"
  fi
  unset _isc_helpers_dir
fi
if ! declare -F isc_log >/dev/null 2>&1; then
  if declare -F log >/dev/null 2>&1; then
    isc_log() { log "$@"; }
  else
    isc_log() { :; }
  fi
fi
if ! declare -F isc_log_verbose >/dev/null 2>&1; then
  isc_log_verbose() { isc_log verbose "$@"; }
  isc_log_debug()   { isc_log debug   "$@"; }
  isc_log_info()    { isc_log info    "$@"; }
  isc_log_warn()    { isc_log warn    "$@"; }
  isc_log_error()   { isc_log error   "$@"; }
fi
if ! declare -F log >/dev/null 2>&1; then
  log() { isc_log "$@"; }
fi

# msg - Print a user-facing status line ("==> text") to stdout.
#   Args: $* - message text. Returns: 0.
msg() { printf "\n==> %s\n" "$*"; }

# isc_env_var_notice - Notify when VAR already exists in the system environment.
#
# Installers call this before writing/exporting an environment variable into the
# user's system (shell rc files, /etc/environment, systemd user environment, env
# files) so a pre-existing value is surfaced instead of being silently
# overwritten or kept. Every location where a definition is found prints one
# notice line naming the variable, the location, and the current value.
#
#   Args:
#     $1 - variable name (e.g. ISC_RECEIPT_DIR).
#     $2 - optional action word for the notice: "overwrite" (default) or "keep".
#
#   Checks: the current process environment, ~/.bashrc, ~/.profile, ~/.zshrc,
#     /etc/environment, `systemctl --user show-environment`, and
#     ~/.config/environment.d/*.conf (existing env files).
#
#   Returns: 0 when at least one existing definition was found, 1 otherwise.
isc_env_var_notice() {
  local var="${1:?isc_env_var_notice: variable name required}"
  local action="${2:-overwrite}"
  local home="${HOME:-${TARGET_HOME:-}}"
  local found=0 rc_file conf value
  # "Current environment" means an exported variable, so script-local defaults
  # assigned by the installer itself do not trigger the notice.
  if [[ -n "${!var+x}" ]] && case "$(declare -p "$var" 2>/dev/null)" in "declare -x"*) true;; *) false;; esac; then
    printf 'Notice: %s already exists in the current environment (current value: %s) - the installer will %s it\n' \
      "$var" "${!var}" "$action"
    isc_log_info "env var notice: $var exists in current environment (will $action)"
    found=1
  fi
  for rc_file in "$home/.bashrc" "$home/.profile" "$home/.zshrc" /etc/environment; do
    [[ -r "$rc_file" ]] || continue
    if grep -qE "^[[:space:]]*(export[[:space:]]+)?${var}=" "$rc_file" 2>/dev/null; then
      value="$(grep -E "^[[:space:]]*(export[[:space:]]+)?${var}=" "$rc_file" 2>/dev/null | tail -n1 | sed -E 's/^[^=]*=//; s/^["'\'']//; s/["'\'']$//')"
      printf 'Notice: %s already exists in %s (current value: %s) - the installer will %s it\n' \
        "$var" "$rc_file" "$value" "$action"
      isc_log_info "env var notice: $var exists in $rc_file (will $action)"
      found=1
    fi
  done
  if command -v systemctl >/dev/null 2>&1 \
    && systemctl --user show-environment 2>/dev/null | grep -qE "^${var}="; then
    value="$(systemctl --user show-environment 2>/dev/null | grep -E "^${var}=" | tail -n1 | cut -d= -f2-)"
    printf 'Notice: %s already exists in the systemd user environment (current value: %s) - the installer will %s it\n' \
      "$var" "$value" "$action"
    isc_log_info "env var notice: $var exists in systemd user environment (will $action)"
    found=1
  fi
  for conf in "$home/.config/environment.d/"*.conf; do
    [[ -r "$conf" ]] || continue
    if grep -qE "^[[:space:]]*${var}=" "$conf" 2>/dev/null; then
      value="$(grep -E "^[[:space:]]*${var}=" "$conf" 2>/dev/null | tail -n1 | sed -E 's/^[^=]*=//; s/^["'\'']//; s/["'\'']$//')"
      printf 'Notice: %s already exists in %s (current value: %s) - the installer will %s it\n' \
        "$var" "$conf" "$value" "$action"
      isc_log_info "env var notice: $var exists in $conf (will $action)"
      found=1
    fi
  done
  return $((1 - found))
}

# safe_system_action - Run the framework-owned audible countdown before a
# destructive system action. Args: $1 - reboot or poweroff. Returns only when
# the helper is missing, cancelled, or the system action fails.
safe_system_action() {
  local action="$1"
  local helper="${ISC_COMPONENT_LIB_DIR:-}/safe_system_action.sh"
  if [[ ! -f "$helper" ]]; then
    isc_log_error "safe system action helper missing: $helper"
    msg "ERROR: refusing $action because safe_system_action.sh is unavailable"
    return 1
  fi
  isc_log_warn "starting guarded system action: $action"
  bash "$helper" "$action"
}

# need_cmd - Test whether a command is available on PATH.
#   Args: $1 - command name. Returns: 0 if present, non-zero otherwise.
need_cmd() { isc_log_debug "need_cmd: checking for '$1'"; command -v "$1" >/dev/null 2>&1; }

# is_root - Test whether the script runs with root privileges.
#   Args: none. Returns: 0 when root, non-zero otherwise.
is_root() { isc_log_debug "is_root: euid=$(id -u)"; [ "$(id -u)" -eq 0 ]; }

# ISC_REPO_URL_ALLOWLIST - URL prefixes accepted as clone/pull sources (fail closed).
#
# Only HTTPS URLs under the owner's GitHub account are trusted by default;
# anything else (other hosts, ssh://, git@, local paths) is rejected before any
# git command runs. Extend the list explicitly when mirroring elsewhere.
declare -gar ISC_REPO_URL_ALLOWLIST=("${ISC_REPO_URL_ALLOWLIST[@]:-https://github.com/mikaeltorni/}")

# isc_repo_url_allowed - Check a Git URL against ISC_REPO_URL_ALLOWLIST.
#   Args: $1 - URL to check. Returns: 0 when allowlisted, non-zero otherwise.
isc_repo_url_allowed() {
  local url="$1" prefix
  for prefix in "${ISC_REPO_URL_ALLOWLIST[@]}"; do
    [[ "$url" == "$prefix"* ]] && return 0
  done
  return 1
}

# installer_auth_enabled - Test whether authenticated/private Git network
# operations are explicitly allowed for this run.
#   Args: none. Returns: 0 when INSTALLER_AUTH=1, non-zero otherwise.
installer_auth_enabled() { [[ "${INSTALLER_AUTH:-0}" == "1" ]]; }

# ensure_linked_repository - Ensure a linked setup repository checkout exists.
#
# The clone URL must be allowlisted (fail closed via isc_repo_url_allowed).
# Existing sibling checkouts are used as-is and are NEVER pulled silently:
# an update happens only when INSTALLER_UPDATE_REPOS=1 is set explicitly, the
# checkout's origin URL is allowlisted, and the before/after commit SHAs are
# logged. Passing --auth through the master/framework runtime sets
# INSTALLER_AUTH=1, which permits non-prompting git clone for missing
# checkouts (clones are --single-branch and the cloned commit is recorded and
# verified via git rev-parse HEAD).
#
# Args:
#   $1 - Human label used in messages.
#   $2 - Checkout directory path.
#   $3 - Git clone URL (must be allowlisted).
#
# Returns:
#   0 when the checkout exists or was cloned; 1 when the URL is not
#   allowlisted, when the checkout is missing with auth disabled, or when
#   clone/update setup fails.
ensure_linked_repository() {
  local label="$1"
  local repo_dir="$2"
  local repo_url="$3"

  if ! isc_repo_url_allowed "$repo_url"; then
    isc_log_warn "refusing non-allowlisted ${label} repository URL: ${repo_url}"
    msg "WARN: ${label} repository URL is not allowlisted: ${repo_url} (allowed: ${ISC_REPO_URL_ALLOWLIST[*]})"
    return 1
  fi

  if [[ -d "$repo_dir/.git" ]]; then
    if [[ "${INSTALLER_UPDATE_REPOS:-0}" == "1" ]]; then
      local origin_url before_sha after_sha
      origin_url="$(run_as_target git -C "$repo_dir" config --get remote.origin.url 2>/dev/null || true)"
      if ! isc_repo_url_allowed "$origin_url"; then
        isc_log_warn "refusing to update ${label}: origin not allowlisted: ${origin_url:-<none>}"
        msg "WARN: Not updating ${label}: origin '${origin_url:-<none>}' is not allowlisted; keeping existing checkout"
        return 0
      fi
      before_sha="$(run_as_target git -C "$repo_dir" rev-parse HEAD 2>/dev/null || true)"
      msg "Updating existing ${label} repository (before: ${before_sha:-unknown})"
      isc_log_info "git pull linked repository: ${repo_dir} before=${before_sha:-unknown}"
      if run_as_target env GIT_TERMINAL_PROMPT=0 git -C "$repo_dir" pull; then
        after_sha="$(run_as_target git -C "$repo_dir" rev-parse HEAD 2>/dev/null || true)"
        msg "Updated ${label} repository: ${before_sha:-unknown} -> ${after_sha:-unknown}"
        isc_log_info "git pull done: ${repo_dir} ${before_sha:-unknown} -> ${after_sha:-unknown}"
      else
        isc_log_warn "git pull failed for ${label}; keeping existing checkout at ${before_sha:-unknown}"
        msg "WARN: Update of ${label} failed (still at ${before_sha:-unknown}); keeping existing checkout"
      fi
    else
      msg "Using existing ${label} repository (not updating; set INSTALLER_UPDATE_REPOS=1 to update)"
      isc_log_info "using linked repository without git pull: ${repo_dir}"
    fi
    return 0
  fi

  if ! installer_auth_enabled; then
    msg "WARN: ${label} repository not found at '${repo_dir}'; pass --auth or set INSTALLER_AUTH=1 to clone it"
    isc_log_warn "linked repository missing and auth disabled: ${label} at ${repo_dir}"
    return 1
  fi

  msg "Cloning ${label} repository"
  run_as_target mkdir -p "$(dirname "$repo_dir")"
  isc_log_info "git clone --single-branch linked repository: ${repo_url} -> ${repo_dir}"
  if ! run_as_target env GIT_TERMINAL_PROMPT=0 git clone --single-branch "$repo_url" "$repo_dir"; then
    isc_log_warn "clone failed: ${label} from ${repo_url}"
    msg "WARN: Failed to clone ${label} from ${repo_url}"
    return 1
  fi
  # Record and verify the cloned commit so the executed code is pinned to a
  # logged SHA instead of whatever the remote happened to serve.
  local cloned_commit verified_commit
  if ! cloned_commit="$(run_as_target git -C "$repo_dir" rev-parse HEAD 2>/dev/null)" || [[ -z "$cloned_commit" ]]; then
    isc_log_warn "could not record cloned commit: ${label}"
    msg "WARN: Could not determine the cloned commit of ${label}"
    return 1
  fi
  verified_commit="$(run_as_target git -C "$repo_dir" rev-parse --verify HEAD 2>/dev/null || true)"
  if [[ "$verified_commit" != "$cloned_commit" ]]; then
    isc_log_warn "cloned commit verification failed: ${label} ${cloned_commit} != ${verified_commit}"
    msg "WARN: Cloned commit verification failed for ${label}"
    return 1
  fi
  msg "Cloned ${label} at commit: ${cloned_commit}"
  isc_log_info "cloned commit recorded and verified: ${label} ${cloned_commit} from ${repo_url}"
  return 0
}

# Root-only steps skipped during a non-root run; reported at the end.
SUDO_REQUIRED_STEPS=()

# note_sudo_required - Record a skipped root-only step for the final report.
#   Args: $1 - human-readable description. Returns: 0.
note_sudo_required() {
  SUDO_REQUIRED_STEPS+=("$1")
  isc_log_warn "root-only step deferred: $1"
  msg "SKIP (requires sudo): $1"
}

# report_sudo_required - Print all root-only steps skipped this run, if any.
#   Args: none. Returns: 0.
report_sudo_required() {
  [ "${#SUDO_REQUIRED_STEPS[@]}" -eq 0 ] && return 0
  isc_log_warn "root-only steps still pending: ${SUDO_REQUIRED_STEPS[*]}"
  msg "The following steps still require root and were skipped:"
  printf '    - %s\n' "${SUDO_REQUIRED_STEPS[@]}"
  msg "Apply them with: sudo bash install.sh"
}

# apt_install - Ensure one or more apt packages are installed (idempotent).
#   Skips already-present packages and only refreshes the cache when something is
#   missing. When not root, records the step via note_sudo_required and returns 0
#   so a sudo-free run still completes.
#   Args: $@ - apt package names. Returns: 0 on success/deferral; non-zero when
#     apt-get is unavailable or the install fails.
apt_install() {
  local pkg missing=()
  for pkg in "$@"; do
    if ! dpkg -s "$pkg" >/dev/null 2>&1; then
      missing+=("$pkg")
    fi
  done

  if [ "${#missing[@]}" -eq 0 ]; then
    isc_log_debug "apt_install: all packages already installed: $*"
    return 0
  fi

  if ! need_cmd apt-get; then
    isc_log_error "apt_install: apt-get not available; cannot install ${missing[*]}"
    return 1
  fi

  if ! is_root; then
    note_sudo_required "apt install ${missing[*]}"
    return 0
  fi

  isc_log_info "Installing apt packages: ${missing[*]}"
  DEBIAN_FRONTEND=noninteractive apt-get update -y >/dev/null 2>&1 || \
    isc_log_warn "apt_install: 'apt-get update' failed; attempting install anyway"
  DEBIAN_FRONTEND=noninteractive apt-get install -y "${missing[@]}"
}

# run_as_target - Run a command as TARGET_USER with that user's desktop session
#   environment (HOME, XDG_RUNTIME_DIR, D-Bus, DISPLAY) populated so that
#   gsettings/systemctl --user calls reach the live session. Uses sudo only when
#   the current user differs from the target, keeping the installer sudo-free in
#   the common standalone case.
#   Args: $@ - command and arguments. Returns: the command's exit status.
run_as_target() {
  isc_log_debug "run_as_target: $*"
  # Sudo-free user-mode installs may not define the target session variables;
  # default them to the invoking (or sudo-invoked) user so run_as_target never
  # aborts on an unbound variable under set -u.
  TARGET_USER="${TARGET_USER:-${SUDO_USER:-$(id -un)}}"
  TARGET_HOME="${TARGET_HOME:-$(getent passwd "$TARGET_USER" | cut -d: -f6)}"
  RUNTIME_DIR="${RUNTIME_DIR:-/run/user/$(id -u "$TARGET_USER")}"
  USER_BUS="${USER_BUS:-unix:path=${RUNTIME_DIR}/bus}"
  DISPLAY_VAL="${DISPLAY_VAL:-${DISPLAY:-:0}}"
  local command_path="${PATH:-}"
  local system_path="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
  local path_entry
  local IFS=:

  # sudo can provide a minimal PATH; keep caller entries but guarantee common
  # system command directories for git, env, bash, mkdir, and sudo.
  for path_entry in $system_path; do
    case ":${command_path}:" in
      *":${path_entry}:"*) ;;
      *) command_path="${command_path:+${command_path}:}${path_entry}" ;;
    esac
  done

  # The effective user cannot change within one shell, so look it up only once.
  if [ -z "${_ISC_EFFECTIVE_USER:-}" ]; then
    _ISC_EFFECTIVE_USER="$(PATH="$command_path" id -un)"
  fi

  if [ "$_ISC_EFFECTIVE_USER" = "$TARGET_USER" ]; then
    isc_log_debug "run_as_target: executing directly as $TARGET_USER"
    PATH="$command_path" env \
      HOME="$TARGET_HOME" \
      PATH="$command_path" \
      USER="$TARGET_USER" \
      LOGNAME="$TARGET_USER" \
      SUDO_USER= \
      SUDO_UID= \
      SUDO_GID= \
      XDG_RUNTIME_DIR="$RUNTIME_DIR" \
      DBUS_SESSION_BUS_ADDRESS="$USER_BUS" \
      DISPLAY="$DISPLAY_VAL" \
      "$@"
  else
    isc_log_debug "run_as_target: executing via sudo as $TARGET_USER"
    PATH="$command_path" sudo -H -u "$TARGET_USER" env \
      HOME="$TARGET_HOME" \
      PATH="$command_path" \
      USER="$TARGET_USER" \
      LOGNAME="$TARGET_USER" \
      SUDO_USER= \
      SUDO_UID= \
      SUDO_GID= \
      XDG_RUNTIME_DIR="$RUNTIME_DIR" \
      DBUS_SESSION_BUS_ADDRESS="$USER_BUS" \
      DISPLAY="$DISPLAY_VAL" \
      "$@"
  fi
}

# ensure_root - Abort unless running as root. For installers whose work is
#   inherently root-only (e.g. apt package installation).
#   Args: none. Exits 1 when not root.
ensure_root() {
  if [ "$(id -u)" -ne 0 ]; then
    isc_log_error "Please run with sudo: sudo bash $0"
    echo "Please run with sudo: sudo bash $0"
    exit 1
  fi
}

# ensure_session_bus - Abort if the target user has no live D-Bus session bus
#   (required for gsettings/systemctl --user to affect the running desktop).
#   Args: none. Exits 1 when the session bus socket is missing.
ensure_session_bus() {
  if [ ! -S "${RUNTIME_DIR}/bus" ]; then
    isc_log_error "No user session bus at ${RUNTIME_DIR}/bus"
    cat <<EOF
No user session bus at ${RUNTIME_DIR}/bus.
Open a terminal in ${TARGET_USER}'s *logged-in desktop* session and run:
  sudo bash $0
EOF
    exit 1
  fi
}
