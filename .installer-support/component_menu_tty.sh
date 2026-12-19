#!/usr/bin/env bash
# component_menu_tty.sh - terminal primitives for the component menu TUI.
#
# Sourced by component_menu.sh (the entry facade) from the same directory.
# Owns the cursor/clear helpers and the single-keypress reader that normalizes
# raw terminal input into menu tokens (UP/DOWN/.../WORKSPACE<n>/...).

if [[ -n "${CM_MENU_TTY_SOURCED:-}" ]]; then
  return 0 2>/dev/null || true
fi
CM_MENU_TTY_SOURCED=1

# Hide the terminal cursor for clean rendering.
cm_hide_cursor() { printf '\033[?25l'; }

# Restore the terminal cursor.
cm_show_cursor() { printf '\033[?25h'; }

# Clear the screen and move the cursor to the home position.
cm_clear() { printf '\033[2J\033[H'; }

# Read a single keypress and echo a normalized token.
#
# Returns one of: UP DOWN LEFT RIGHT SPACE ENTER ESC QUIT ALL NONE FAVORITE
# STARTUP STICKY MONITOR WORKSPACE<n> UNINSTALL RECONFIG LOG OTHER.
cm_read_key() {
  local key rest
  IFS= read -rsn1 key 2>/dev/null || { echo QUIT; return; }
  case "$key" in
    '')   echo ENTER ;;
    ' ')  echo SPACE ;;
    $'\x1b')
      # Possible escape sequence (arrow keys). Read the rest with a short
      # timeout so a bare Esc is still recognized.
      read -rsn2 -t 0.005 rest 2>/dev/null || rest=''
      case "$rest" in
        '[A'|'OA') echo UP ;;
        '[B'|'OB') echo DOWN ;;
        '[C'|'OC') echo RIGHT ;;
        '[D'|'OD') echo LEFT ;;
        '')        echo ESC ;;
        *)         echo OTHER ;;
      esac
      ;;
    q|Q) echo QUIT ;;
    a|A) echo ALL ;;
    n|N) echo NONE ;;
    f|F) echo FAVORITE ;;
    s|S) echo STARTUP ;;
    p|P) echo STICKY ;;
    m|M) echo MONITOR ;;
    [0-9]) echo "WORKSPACE$key" ;;
    u|U) echo UNINSTALL ;;
    r|R) echo RECONFIG ;;
    l|L) echo LOG ;;
    *)   echo OTHER ;;
  esac
}
