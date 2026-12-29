#!/usr/bin/env bash
# component_menu_render.sh - submenu rendering for the component menu TUI.
#
# Sourced by component_menu.sh (the entry facade) from the same directory.
# Owns cm_render_submenu (the component checklist for one repo) decomposed into
# scroll-window/section-heading/row helpers, plus the capability-driven footer.

if [[ -n "${CM_MENU_RENDER_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
CM_MENU_RENDER_SOURCED=1

# Echo the current terminal height in rows.
# Parameters: none. Returns: 0 and prints the row count (LINES or tput, else 24).
_cm_term_rows() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'parameters=none\n' >&2
  local rows="${LINES:-}"
  [[ "$rows" =~ ^[0-9]+$ ]] || rows="$(tput lines 2>/dev/null || printf '24')"
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$rows" >&2
  printf '%s' "$rows"
}

# Count the distinct consecutive section headings of a repo's component list.
# Parameters: $1 - repo id; $2 - nameref of the component id array.
# Returns: 0 and prints the section count.
_cm_submenu_section_count() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s\n' "$1" >&2
  local repo="$1" id section previous_section="" count=0
  local -n _ids_ref="$2"
  for id in "${_ids_ref[@]}"; do
    section="${CM_COMP_SECTION[$repo|$id]:-}"
    if [[ -n "$section" && "$section" != "$previous_section" ]]; then
      count=$((count + 1))
    fi
    previous_section="$section"
  done
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$count" >&2
  printf '%s' "$count"
}

# Compute the visible scroll window for a list.
# Parameters: $1 - term rows; $2 - chrome rows; $3 - footer rows; $4 - extra
#   reserved rows (sections/indicators); $5 - selected index; $6 - total rows.
# Returns: 0 and prints "offset end".
_cm_scroll_window() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'term_rows=%s chrome=%s footer=%s extra=%s sel=%s total=%s\n' "$1" "$2" "$3" "$4" "$5" "$6" >&2
  local term_rows="$1" chrome="$2" footer="$3" extra="$4" sel="$5" total="$6"
  local visible_rows offset end indicators
  visible_rows=$((term_rows - chrome - footer - extra))
  (( visible_rows < 1 )) && visible_rows=1
  offset=0
  if (( sel >= visible_rows )); then
    offset=$((sel - visible_rows + 1))
  fi
  end=$((offset + visible_rows))
  (( end > total )) && end=$total
  indicators=0
  (( offset > 0 )) && indicators=$((indicators + 1))
  (( end < total )) && indicators=$((indicators + 1))
  if (( indicators > 0 )); then
    visible_rows=$((term_rows - chrome - footer - indicators - extra))
    (( visible_rows < 1 )) && visible_rows=1
    offset=0
    if (( sel >= visible_rows )); then
      offset=$((sel - visible_rows + 1))
    fi
    end=$((offset + visible_rows))
    (( end > total )) && end=$total
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$offset $end" >&2
  printf '%s %s' "$offset" "$end"
}

# Print the section heading for row $3 when it starts a new section.
# Parameters: $1 - repo id; $2 - nameref of the id array; $3 - row index;
#   $4 - first visible row offset. Returns: 0 always.
_cm_maybe_print_section() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s index=%s offset=%s\n' "$1" "$3" "$4" >&2
  local repo="$1" i="$3" offset="$4" id section previous_section
  local -n _ids_ref="$2"
  id="${_ids_ref[$i]}"
  section="${CM_COMP_SECTION[$repo|$id]:-}"
  [[ -n "$section" ]] || return 0
  previous_section=""
  if (( i > offset )); then
    previous_section="${CM_COMP_SECTION[$repo|${_ids_ref[$((i - 1))]}]:-}"
  fi
  if (( i == offset )) || [[ "$section" != "$previous_section" ]]; then
    printf '      \033[1;34m%s\033[0m\n' "$section"
  fi
  return 0
}

# Echo the row label for a component, including the [config] value suffix.
# Parameters: $1 - repo id; $2 - component id. Returns: 0 and prints the label.
_cm_row_label() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s id=%s\n' "$1" "$2" >&2
  local repo="$1" id="$2" label config_value
  label="${CM_COMP_LABEL[$repo|$id]:-$id}"
  config_value="${CM_COMP_CONFIG_VALUE[$repo|$id]:-}"
  if [[ "${CM_COMP_CONFIGURE_ELIGIBLE[$repo|$id]:-0}" == "1" && -n "$config_value" ]]; then
    label+=" [$config_value]"
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$label" >&2
  printf '%s' "$label"
}

# Echo the checklist box marker (with ANSI colors) for a component row.
# Parameters: $1 - repo id; $2 - component id. Returns: 0 and prints the box.
_cm_row_box() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s id=%s\n' "$1" "$2" >&2
  local repo="$1" id="$2"
  local favorite startup workspace sticky monitor action_label box
  favorite="${CM_COMP_FAVORITE_ON[$repo|$id]:-0}"
  startup="${CM_COMP_STARTUP_ON[$repo|$id]:-0}"
  workspace="${CM_COMP_WORKSPACE[$repo|$id]:-0}"
  sticky="${CM_COMP_STICKY_ON[$repo|$id]:-0}"
  monitor="${CM_COMP_MONITOR[$repo|$id]:-0}"
  if [[ "${CM_COMP_UNINSTALL[$repo|$id]:-0}" == "1" ]]; then
    box='[\033[31m✗\033[0m]'
  elif ! cm_component_available "$repo" "$id"; then
    box='[\033[2m-\033[0m]'
  elif [[ "$favorite" == "1" || "$startup" == "1" || "$workspace" =~ ^[1-9]$ || "$sticky" == "1" || "$monitor" =~ ^[1-9]$ ]]; then
    box='[\033[36m'
    [[ "$favorite" == "1" ]] && box+='F'
    [[ "$startup" == "1" ]] && box+='S'
    [[ "$workspace" =~ ^[1-9]$ ]] && box+="W$workspace"
    [[ "$sticky" == "1" ]] && box+='P'
    [[ "$monitor" =~ ^[1-9]$ ]] && box+="M$monitor"
    box+='\033[0m]'
  elif [[ "${CM_COMP_INSTALLED[$repo|$id]:-0}" == "1" ]]; then
    if [[ "${CM_COMP_ON[$repo|$id]:-0}" == "1" ]]; then
      box='[\033[33m~\033[0m]'
    else
      box='[\033[32m✓\033[0m]'
    fi
  else
    if [[ "${CM_COMP_ON[$repo|$id]:-0}" == "1" ]]; then box='[\033[32mx\033[0m]'; else box='[ ]'; fi
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$box" >&2
  printf '%s' "$box"
}

# Echo the trailing tag (state hint, configure arrow, lock marker) for a row.
# Parameters: $1 - repo id; $2 - component id. Returns: 0 and prints the tag.
_cm_row_tag() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s id=%s\n' "$1" "$2" >&2
  local repo="$1" id="$2"
  local favorite startup workspace sticky monitor action_label requirement_labels config_value tag
  favorite="${CM_COMP_FAVORITE_ON[$repo|$id]:-0}"
  startup="${CM_COMP_STARTUP_ON[$repo|$id]:-0}"
  workspace="${CM_COMP_WORKSPACE[$repo|$id]:-0}"
  sticky="${CM_COMP_STICKY_ON[$repo|$id]:-0}"
  monitor="${CM_COMP_MONITOR[$repo|$id]:-0}"
  tag=''
  if [[ "${CM_COMP_UNINSTALL[$repo|$id]:-0}" == "1" ]]; then
    tag=' \033[31m(uninstall)\033[0m'
  elif ! cm_component_available "$repo" "$id"; then
    requirement_labels="$(cm_component_requirement_labels "$repo" "$id")"
    tag=" \\033[2m(requires: $requirement_labels)\\033[0m"
  elif [[ "$favorite" == "1" || "$startup" == "1" || "$workspace" =~ ^[1-9]$ || "$sticky" == "1" || "$monitor" =~ ^[1-9]$ ]]; then
    action_label=''
    [[ "$favorite" == "1" ]] && action_label='favourite'
    [[ "$startup" == "1" ]] && action_label="${action_label:+$action_label, }startup"
    [[ "$workspace" =~ ^[1-9]$ ]] && action_label="${action_label:+$action_label, }workspace $workspace"
    [[ "$sticky" == "1" ]] && action_label="${action_label:+$action_label, }all workspaces"
    [[ "$monitor" =~ ^[1-9]$ ]] && action_label="${action_label:+$action_label, }monitor $monitor${CM_MONITOR_CONNECTORS[$monitor]:+ (${CM_MONITOR_CONNECTORS[$monitor]})}"
    if [[ "${CM_COMP_INSTALLED[$repo|$id]:-0}" == "1" ]]; then
      tag=" \\033[2m(installed, $action_label)\\033[0m"
    else
      tag=" \\033[36m($action_label)\\033[0m"
    fi
  elif [[ "${CM_COMP_INSTALLED[$repo|$id]:-0}" == "1" ]]; then
    if [[ "${CM_COMP_ON[$repo|$id]:-0}" == "1" ]]; then
      tag=' \033[33m(reconfigure)\033[0m'
    else
      tag=' \033[2m(installed)\033[0m'
    fi
  fi
  if [[ "${CM_COMP_CONFIGURE_ELIGIBLE[$repo|$id]:-0}" == "1" ]]; then
    config_value="${CM_COMP_CONFIG_VALUE[$repo|$id]:-}"
    if [[ -n "$config_value" ]]; then
      tag+=" \033[36m(→ edit)\033[0m"
    else
      tag+=" \033[36m(→ details)\033[0m"
    fi
  fi
  # A locked component (force-selected cross-repo dependency) gets a lock
  # marker so the user understands why it cannot be deselected.
  if cm_component_locked "$repo" "$id"; then
    tag+=" \033[33m🔒 (locked)\033[0m"
  fi
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf '%s\n' "$tag" >&2
  printf '%s' "$tag"
}

# Print one checklist row for a component.
# Parameters: $1 - repo id; $2 - component id; $3 - 1 when the row is selected.
# Returns: 0 after printing the row line.
_cm_submenu_row() {
  [[ ${MT_STACK_VERBOSE:-0} != 1 ]] || printf 'repo=%s id=%s selected=%s\n' "$1" "$2" "$3" >&2
  local repo="$1" id="$2" mark
  if [[ "$3" == "1" ]]; then mark='\033[36m›\033[0m'; else mark=' '; fi
  printf '   %b %b %s%b\n' "$mark" "$(_cm_row_box "$repo" "$id")" "$(_cm_row_label "$repo" "$id")" "$(_cm_row_tag "$repo" "$id")"
  return 0
}

# Render the component checklist for one repo.
#
# Arguments:
#   $1 - repo id
#   $2 - currently selected row index
#   $3 - title line
#   $4 - footer/help line
cm_render_submenu() {
  local repo="$1" sel="$2" title="$3" footer="$4"
  local -a ids=()
  local i id on total inst term_rows section_count window offset end
  cm_comp_ids_for_repo "$repo" ids
  if (( ${#ids[@]} > 0 )); then
    if (( sel < 0 )); then sel=0; fi
    if (( sel >= ${#ids[@]} )); then sel=$(( ${#ids[@]} - 1 )); fi
  else
    sel=0
  fi
  on="$(cm_repo_on_count "$repo")"
  total="$(cm_repo_total_count "$repo")"
  inst="$(cm_repo_installed_count "$repo")"
  term_rows="$(_cm_term_rows)"
  # Title, status, blank, and footer consume fixed rows; scroll hints add one
  # line each so the selected row never renders past the terminal bottom.
  # Reserve one line for every named section. This is conservative while
  # scrolling (not every section is visible), but guarantees headings never
  # push the footer beyond the terminal.
  section_count="$(_cm_submenu_section_count "$repo" ids)"
  window="$(_cm_scroll_window "$term_rows" 4 2 "$section_count" "$sel" "${#ids[@]}")"
  read -r offset end <<< "$window"
  cm_clear
  printf '  \033[1m%s\033[0m\n' "$title"
  if (( inst > 0 )); then
    printf '  \033[2m%s — %s/%s selected, %s/%s already installed\033[0m\n\n' \
      "${CM_REPO_LABEL[$repo]:-$repo}" "$on" "$total" "$inst" "$total"
  else
    printf '  \033[2m%s — %s/%s selected\033[0m\n\n' "${CM_REPO_LABEL[$repo]:-$repo}" "$on" "$total"
  fi
  if (( offset > 0 )); then
    printf '     \033[2m... %s more above ...\033[0m\n' "$offset"
  fi
  for ((i = offset; i < end; i++)); do
    id="${ids[$i]}"
    _cm_maybe_print_section "$repo" ids "$i" "$offset"
    if [[ "$i" == "$sel" ]]; then
      _cm_submenu_row "$repo" "$id" 1
    else
      _cm_submenu_row "$repo" "$id" 0
    fi
  done
  if (( end < ${#ids[@]} )); then
    printf '     \033[2m... %s more below ...\033[0m\n' "$((${#ids[@]} - end))"
  fi
  # Print the caller-supplied notice (e.g. tmux auto-install) between the item
  # list and the footer help line.
  if [[ -n "${CM_NOTICE:-}" ]]; then
    printf '\n  %s\n' "$CM_NOTICE"
  fi
  printf '\n  \033[2m%s\033[0m\n' "$footer"
}

# Drive the component checklist for one repo until the user leaves it.
# Print the controls that are meaningful for a repository's current component
# metadata. Optional controls are capability-driven so callers add them by
# returning framework metadata, never by teaching this renderer repository ids.
#
# Arguments:
#   $1 - repo id whose component capabilities are inspected.
#   $2 - "standalone" for an apply action, otherwise an embedded back action.
cm_submenu_footer() {
  local repo="$1" mode="${2:-embedded}" id
  local has_edit=0 has_details=0 has_favorite=0 has_startup=0
  local has_workspace=0 has_sticky=0 has_monitor=0 has_installed=0 footer

  for id in ${CM_COMP_IDS[$repo]:-}; do
    [[ -n "$id" ]] || continue
    if [[ "${CM_COMP_CONFIGURE_ELIGIBLE[$repo|$id]:-0}" == "1" ]]; then
      if [[ -n "${CM_COMP_CONFIG_VALUE[$repo|$id]:-}" ]]; then
        has_edit=1
      else
        has_details=1
      fi
    fi
    [[ "${CM_COMP_FAVORITE_ELIGIBLE[$repo|$id]:-0}" == "1" ]] && has_favorite=1
    [[ "${CM_COMP_STARTUP_ELIGIBLE[$repo|$id]:-0}" == "1" ]] && has_startup=1
    [[ "${CM_COMP_WORKSPACE_ELIGIBLE[$repo|$id]:-0}" == "1" ]] && has_workspace=1
    [[ "${CM_COMP_STICKY_ELIGIBLE[$repo|$id]:-0}" == "1" ]] && has_sticky=1
    [[ "${CM_COMP_MONITOR_ELIGIBLE[$repo|$id]:-0}" == "1" ]] && has_monitor=1
    [[ "${CM_COMP_INSTALLED[$repo|$id]:-0}" == "1" ]] && has_installed=1
  done

  footer='[↑/↓] move'
  if (( has_edit && has_details )); then
    footer+='  [→] edit/details'
  elif (( has_edit )); then
    footer+='  [→] edit'
  elif (( has_details )); then
    footer+='  [→] details'
  fi
  footer+='  [space] toggle'
  (( has_favorite )) && footer+='  [f] favourite'
  (( has_startup )) && footer+='  [s] startup'
  (( has_workspace )) && footer+='  [1-9] workspace'
  (( has_sticky )) && footer+='  [p] all workspaces'
  # [m] cycles through the detected monitors; hidden on a single-monitor (or
  # undetectable) layout where there is nothing to choose between.
  (( has_monitor && CM_MONITOR_COUNT > 1 )) && footer+='  [m] monitor'
  (( has_installed )) && footer+='  [u] uninstall'
  if [[ "$mode" == "standalone" ]]; then
    footer+='  [enter] apply'
  else
    footer+='  [←/enter] back'
  fi
  printf '%s' "$footer"
}
