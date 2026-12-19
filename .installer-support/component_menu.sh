#!/usr/bin/env bash
# component_menu.sh - Shared pure-Bash TUI for installer component selection.
#
# This is the single source of truth for the interactive selection menu used by
# the master installer (a two-level repo -> component menu) and by each child
# repository's standalone installer (a single-repo component submenu). It has no
# external dependencies beyond a POSIX terminal and Bash, so it works on a fresh
# Ubuntu install before any packages are added.
#
# The menu operates on a small set of well-known global arrays that the caller
# populates before invoking an entry point:
#
#   CM_REPOS              - ordered array of repo ids (top-level rows)
#   CM_REPO_LABEL[repo]   - human label for a repo row
#   CM_REPO_ENABLED[repo] - 1 when the whole repo is enabled, 0 when disabled
#   CM_COMP_IDS[repo]     - space-separated component ids belonging to a repo
#   CM_COMP_LABEL[repo|id]- human label for a component
#   CM_COMP_SECTION[repo|id] - optional visual section heading
#   CM_COMP_REQUIRES[repo|id] - optional comma/space-separated ids that must be
#                           selected or already installed before this row can
#                           be selected
#   CM_COMP_ON[repo|id]   - 1 when that component is selected, 0 otherwise
#   CM_COMP_INSTALLED[repo|id] - 1 when already installed on this machine
#                           (optional; defaults to 0 — drives the install-state
#                           markers and the reconfigure/uninstall actions)
#   CM_COMP_UNINSTALL[repo|id] - 1 when the user marked an installed component
#                           for removal with the [u] key (optional)
#   CM_COMP_FAVORITE_ELIGIBLE[repo|id] - 1 when a component can be pinned as a
#                           GNOME favourite app from the program menu
#   CM_COMP_FAVORITE_ON[repo|id] - 1 when the component should be included in
#                           the generated favourite-apps list
#   CM_COMP_STARTUP_ELIGIBLE[repo|id] - 1 when a component can be launched
#                           automatically at desktop login
#   CM_COMP_STARTUP_ON[repo|id] - 1 when startup is selected for the component
#   CM_COMP_STICKY_ELIGIBLE[repo|id] - 1 when a component's app can be made
#                           persistent on all workspaces with the [p] action
#   CM_COMP_STICKY_ON[repo|id] - 1 when all-workspaces persistence is selected
#   CM_COMP_CONFIGURE_ELIGIBLE[repo|id] - 1 when RIGHT opens a repository-owned
#                           nested detail/configuration screen
#   CM_COMP_CONFIG_VALUE[repo|id] - current friendly value shown in brackets
#                           beside an editable component (for example Super+W)
#   CM_CONFIGURE_CALLBACK - function name called as callback REPO COMPONENT
#   ISC_MENU_DEBUG       - 1 enables debug-only menu helpers such as [l] state
#                           logging in the aggregate menu
#
# Per-component states shown in the checklist:
#   [ ] absent, will be skipped          [x] absent, will be installed
#   [✓] installed, left as-is            [~] installed, will be reconfigured
#   [✗] installed, will be uninstalled
#   [F] app selected for dock favourites  [S] selected for startup
#   [FS] app selected for both favourite and startup
#   [W<n>] app pinned to workspace n      [P] persistent on all workspaces
# SPACE toggles install/reconfigure, [f] toggles dock favourite selection,
# [s] toggles startup for eligible apps, [1-9] pins an app to a workspace,
# [p] toggles all-workspaces persistence (mutually exclusive with [1-9],
# since a window cannot be both pinned to one workspace and shown on all),
# [u] toggles uninstall, and
# [r] marks every installed component for reconfigure. In aggregate-menu debug
# mode, [l] writes a quiet component state snapshot to the framework log file.
#
# Entry points (all mutate the arrays in place):
#   cm_aggregate_menu     - two-level menu: rows are repos; SPACE enables or
#                           disables a whole repo; RIGHT enters the repo's
#                           component submenu; ENTER accepts; q/Esc cancels.
#   cm_single_submenu REPO- flat component checklist for one repo; ENTER accepts
#                           (returns 0); q/Esc cancels (returns 1).
#
# This file is the entry facade: it keeps the source guard, the logging
# bootstrap and the shared CM_* state declarations, and sources the engine
# modules from its own directory (directory-relative, so the flat exported
# layout in .installer-support works unchanged):
#   component_menu_tty.sh       - terminal primitives and key reader
#   component_menu_state.sh     - CM_* state queries and dependency reconcile
#   component_menu_render.sh    - submenu renderer + footer
#   component_menu_loop.sh      - submenu key loop + cm_single_submenu
#   component_menu_aggregate.sh - aggregate repo menu
#
# Usage:
#   source "<dir>/component_menu.sh"
#   ... populate CM_* arrays ...
#   cm_aggregate_menu   # or: cm_single_submenu "<repo>"

# Guard against double-sourcing.
if [[ -n "${CM_MENU_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
CM_MENU_SOURCED=1

# Ensure the centralized logging helpers exist. Source component_logging.sh from
# next to this engine when present, otherwise define silent no-op stubs so every
# isc_log* call below is always safe and never corrupts the TUI on the terminal.
if ! declare -F isc_log >/dev/null 2>&1; then
  _cm_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd 2>/dev/null)" || _cm_dir=""
  if [[ -n "$_cm_dir" && -f "$_cm_dir/component_logging.sh" ]]; then
    # shellcheck source=/dev/null
    source "$_cm_dir/component_logging.sh"
  fi
  unset _cm_dir
fi
if ! declare -F isc_log >/dev/null 2>&1; then
  isc_log()         { :; }
  isc_log_verbose() { :; }
  isc_log_debug()   { :; }
  isc_log_info()    { :; }
  isc_log_warn()    { :; }
  isc_log_error()   { :; }
fi

# Associative state shared with callers. Declared here so sourcing alone makes
# them available; callers may also declare them, which is harmless.
declare -gA CM_REPO_LABEL CM_REPO_ENABLED CM_COMP_IDS CM_COMP_LABEL CM_COMP_SECTION CM_COMP_REQUIRES CM_COMP_ON 2>/dev/null || true
declare -gA CM_COMP_INSTALLED CM_COMP_UNINSTALL 2>/dev/null || true
declare -gA CM_COMP_FAVORITE_ELIGIBLE CM_COMP_FAVORITE_ON 2>/dev/null || true
declare -gA CM_COMP_STARTUP_ELIGIBLE CM_COMP_STARTUP_ON 2>/dev/null || true
declare -gA CM_COMP_WORKSPACE_ELIGIBLE CM_COMP_WORKSPACE 2>/dev/null || true
declare -gA CM_COMP_STICKY_ELIGIBLE CM_COMP_STICKY_ON 2>/dev/null || true
declare -gA CM_COMP_MONITOR_ELIGIBLE CM_COMP_MONITOR 2>/dev/null || true
declare -gA CM_COMP_CONFIGURE_ELIGIBLE 2>/dev/null || true
declare -gA CM_COMP_CONFIG_VALUE 2>/dev/null || true
declare -gA CM_COMP_CONFIGURE_ON_SELECT 2>/dev/null || true
# Locked components: CM_COMP_LOCKED[repo|id]=1 means the component is
# force-selected and cannot be turned off by the user (SPACE, NONE, or disabling
# the whole repository). Used by the master installer to enforce cross-repository
# runtime dependencies such as tmux (installed by linux_installations_setup but
# required by components in sibling repositories).
declare -gA CM_COMP_LOCKED 2>/dev/null || true
# Optional callback invoked after every toggle action in both the submenu and
# the aggregate menu, so the caller can re-evaluate cross-repository dependency
# locks and update CM_NOTICE. Called with no arguments; reads/writes CM_* state.
declare -g  CM_POST_TOGGLE_CALLBACK="" 2>/dev/null || true
# Optional notice line printed below the item list (above the footer) in both
# the aggregate menu and submenus. Set by the post-toggle callback to surface
# auto-installed dependencies such as "tmux will be installed ...".
declare -g  CM_NOTICE="" 2>/dev/null || true
declare -ga CM_REPOS 2>/dev/null || true
# Display-monitor layout used by the [m] per-application monitor action.
# CM_MONITOR_COUNT is 0 until cm_detect_monitors runs (or when the layout
# cannot be detected), which keeps [m] hidden instead of offering monitors that
# may not exist. CM_MONITOR_CONNECTORS[n] holds the connector name for the menu.
declare -g  CM_MONITOR_COUNT="${CM_MONITOR_COUNT:-0}" 2>/dev/null || true
declare -gA CM_MONITOR_CONNECTORS 2>/dev/null || true

# Source the engine modules from this facade's own directory. All references are
# directory-relative so the flat exported layout in .installer-support (and the
# loader's download cache) works unchanged.
_cm_menu_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd 2>/dev/null)" || _cm_menu_dir=""
for _cm_module in \
  component_menu_tty.sh \
  component_menu_state.sh \
  component_menu_render.sh \
  component_menu_loop.sh \
  component_menu_aggregate.sh; do
  if [[ -z "$_cm_menu_dir" || ! -f "$_cm_menu_dir/$_cm_module" ]]; then
    echo "ERROR: missing menu module $_cm_module next to component_menu.sh" >&2
    return 1 2>/dev/null || true
  fi
  # shellcheck source=/dev/null
  source "$_cm_menu_dir/$_cm_module"
done
unset _cm_menu_dir _cm_module
