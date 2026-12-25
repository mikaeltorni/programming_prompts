#!/usr/bin/env bash
# component_menu_aggregate.sh - the two-level aggregate repo menu.
#
# Sourced by component_menu.sh (the entry facade) from the same directory.
# Owns cm_render_aggregate (the top-level repo rows) and the public
# cm_aggregate_menu entry point that the master installer drives.

if [[ -n "${CM_MENU_AGGREGATE_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
CM_MENU_AGGREGATE_SOURCED=1

# Render the top-level repo menu, scrolled so the selected row stays visible.
# Uses the scroll-window helpers owned by component_menu_render.sh.
# Parameters: $1 - currently selected row index.
# Returns: 0 after drawing the menu on stdout.
cm_render_aggregate() {
  local sel="$1"
  local i repo mark box label on total status window offset end
  if (( sel < 0 )); then sel=0; fi
  if (( sel >= ${#CM_REPOS[@]} )); then sel=$(( ${#CM_REPOS[@]} - 1 )); fi
  # Title, hint, and blank line above the rows; blank and footer line below.
  window="$(_cm_scroll_window "$(_cm_term_rows)" 3 2 0 "$sel" "${#CM_REPOS[@]}")"
  read -r offset end <<< "$window"
  cm_clear
  printf '  \033[1mInstallation Components\033[0m\n'
  printf '  \033[2mSelect what to install. Disabled repositories are skipped entirely.\033[0m\n\n'
  if (( offset > 0 )); then
    printf '     \033[2m... %s more above ...\033[0m\n' "$offset"
  fi
  for ((i = offset; i < end; i++)); do
    repo="${CM_REPOS[$i]}"
    if [[ "$i" == "$sel" ]]; then mark='\033[36m›\033[0m'; else mark=' '; fi
    if [[ "${CM_REPO_ENABLED[$repo]:-0}" == "1" ]]; then box='[\033[32mx\033[0m]'; else box='[ ]'; fi
    label="${CM_REPO_LABEL[$repo]:-$repo}"
    total="$(cm_repo_total_count "$repo")"
    if [[ "${CM_REPO_ENABLED[$repo]:-0}" == "1" ]]; then
      on="$(cm_repo_on_count "$repo")"
      if (( total > 0 )); then
        local inst
        inst="$(cm_repo_installed_count "$repo")"
        if (( inst > 0 )); then
          status="$(printf '(%s/%s, \033[32m%s installed\033[0m) \033[36m›\033[0m' "$on" "$total" "$inst")"
        else
          status="$(printf '(%s/%s) \033[36m›\033[0m' "$on" "$total")"
        fi
      else
        status='(no options)'
      fi
    else
      status='\033[2mdisabled\033[0m'
    fi
    printf '   %b %b %-44s %b\n' "$mark" "$box" "$label" "$status"
  done
  if (( end < ${#CM_REPOS[@]} )); then
    printf '     \033[2m... %s more below ...\033[0m\n' "$((${#CM_REPOS[@]} - end))"
  fi
  # Print the caller-supplied notice (e.g. tmux auto-install) between the repo
  # list and the footer help line.
  if [[ -n "${CM_NOTICE:-}" ]]; then
    printf '\n  %s\n' "$CM_NOTICE"
  fi
  if [[ "${ISC_MENU_DEBUG:-0}" == "1" ]]; then
    printf '\n  \033[2m[↑/↓] move   [space] enable/disable   [→] configure (incl. reconfigure/uninstall)   [l] log state   [enter] apply   [q] cancel\033[0m\n'
  else
    printf '\n  \033[2m[↑/↓] move   [space] enable/disable   [→] configure (incl. reconfigure/uninstall)   [enter] apply   [q] cancel\033[0m\n'
  fi
}

# Public: run the two-level aggregate menu.
#
# Returns:
#   0 when the user accepted the selection (ENTER); 1 when cancelled (q/Esc).
cm_aggregate_menu() {
  local sel=0 key repo
  isc_log_debug "opening aggregate menu with ${#CM_REPOS[@]} repo row(s)"
  cm_hide_cursor
  while true; do
    (( sel < 0 )) && sel=0
    (( sel >= ${#CM_REPOS[@]} )) && sel=$(( ${#CM_REPOS[@]} - 1 ))
    cm_render_aggregate "$sel"
    key="$(cm_read_key)"
    repo="${CM_REPOS[$sel]:-}"
    case "$key" in
      UP)    sel=$((sel - 1)) ;;
      DOWN)  sel=$((sel + 1)) ;;
      SPACE)
        [[ -z "$repo" ]] && continue
        # A repository that has any locked component (e.g. tmux locked because a
        # sibling-repo component depends on it) cannot be disabled from the
        # aggregate menu — the locked dependency must stay selected.
        if [[ "${CM_REPO_ENABLED[$repo]:-0}" == "1" ]] && cm_repo_has_locked "$repo"; then
          continue
        fi
        if [[ "${CM_REPO_ENABLED[$repo]:-0}" == "1" ]]; then
          CM_REPO_ENABLED[$repo]=0
        else
          CM_REPO_ENABLED[$repo]=1
        fi
        cm_run_post_toggle_callback
        ;;
      RIGHT)
        [[ -z "$repo" ]] && continue
        [[ "${CM_REPO_ENABLED[$repo]:-0}" != "1" ]] && continue
        [[ "$(cm_repo_total_count "$repo")" == "0" ]] && continue
        cm_submenu_loop "$repo" embedded
        cm_hide_cursor
        # Re-evaluate cross-repo locks after returning from a submenu: the user
        # may have toggled a component that adds or removes a tmux dependency.
        cm_run_post_toggle_callback
        ;;
      LOG)
        [[ "${ISC_MENU_DEBUG:-0}" == "1" ]] || continue
        cm_log_component_state_snapshot
        ;;
      ENTER)
        isc_log_info "aggregate menu accepted"
        cm_show_cursor; cm_clear
        return 0
        ;;
      ESC|QUIT)
        isc_log_info "aggregate menu cancelled"
        cm_show_cursor; cm_clear
        return 1
        ;;
    esac
  done
}
