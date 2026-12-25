#!/usr/bin/env bash
# hotkey_text.sh - accelerator conversion and KEY=value reads in plain Bash.
#
# Sourced by hotkey_capture.sh. One installer listing resolves dozens of hotkey
# values, so these run inside the calling shell: no interpreter start per value,
# and the same behavior on machines without cargo. The results match the
# `accel`, `display`, `modifier`, `add-modifier` and `config-get` commands.
#
# Stdout carries only the result and stderr only the reason for a rejection,
# because prompts capture both. Functions return 2 for an invalid value.

# _isc_hotkey_strip TEXT - trim surrounding whitespace.
# Parameters: $1 - text. Returns: the trimmed text in REPLY.
_isc_hotkey_strip() {
  REPLY="${1#"${1%%[![:space:]]*}"}"
  REPLY="${REPLY%"${REPLY##*[![:space:]]}"}"
}

# _isc_hotkey_alias TOKEN - look up a modifier spelling, ignoring case.
# Parameters: $1 - typed modifier. Returns: 0 with the canonical name in REPLY,
# 1 when unknown.
_isc_hotkey_alias() {
  case "${1,,}" in
    ctrl|control)           REPLY=Control ;;
    alt|meta)               REPLY=Alt ;;
    super|win|windows|cmd)  REPLY=Super ;;
    shift)                  REPLY=Shift ;;
    *) return 1 ;;
  esac
}

# _isc_hotkey_split TEXT - split on "+" and trim every part, keeping empties.
# Parameters: $1 - typed chord. Returns: the parts in _isc_hotkey_parts.
_isc_hotkey_split() {
  local rest="$1+"
  _isc_hotkey_parts=()
  while [[ -n "$rest" ]]; do
    _isc_hotkey_strip "${rest%%+*}"
    _isc_hotkey_parts+=("$REPLY")
    rest="${rest#*+}"
  done
}

# _isc_hotkey_parse TEXT - reduce a friendly or GTK accelerator to its parts.
# Parameters: $1 - accelerator. Returns: 0 with " Name Name " in
# _isc_hotkey_modifiers and the lower-case key in _isc_hotkey_key; 2 when invalid.
_isc_hotkey_parse() {
  local text="$1" value token index key="" gtk='<([^>]+)>'
  local -a tokens=() _isc_hotkey_parts=()
  _isc_hotkey_modifiers=" "
  _isc_hotkey_strip "$text"
  value="$REPLY"
  [[ -n "$value" ]] || { printf 'Invalid hotkey: empty accelerator\n' >&2; return 2; }
  if [[ "$value" == *"<"* ]]; then
    while [[ "$value" =~ $gtk ]]; do
      tokens+=("${BASH_REMATCH[1]}")
      key+="${value%%"${BASH_REMATCH[0]}"*}"
      value="${value#*"${BASH_REMATCH[0]}"}"
    done
    key+="$value"
  else
    _isc_hotkey_split "$value"
    for token in "${_isc_hotkey_parts[@]}"; do
      [[ -n "$token" ]] && tokens+=("$token")
    done
    if (( ${#tokens[@]} )); then
      index=$(( ${#tokens[@]} - 1 ))
      key="${tokens[index]}"
      unset "tokens[index]"
    fi
  fi
  for token in "${tokens[@]}"; do
    _isc_hotkey_alias "$token" || {
      printf "Invalid hotkey: unknown modifier '%s' in accelerator '%s'\n" "$token" "$text" >&2
      return 2
    }
    _isc_hotkey_modifiers+="$REPLY "
  done
  [[ -n "$key" ]] || {
    printf "Invalid hotkey: accelerator '%s' has no key\n" "$text" >&2
    return 2
  }
  _isc_hotkey_key="${key,,}"
}

# _isc_hotkey_prefix MODIFIERS - render modifiers as an ordered GTK prefix.
# Parameters: $1 - " Name Name " list. Returns: "<Name><Name>" in REPLY.
_isc_hotkey_prefix() {
  local name prefix=""
  for name in Control Alt Super Shift; do
    [[ "$1" == *" $name "* ]] && prefix+="<$name>"
  done
  REPLY="$prefix"
}

# isc_hotkey_text_accel SPEC - convert a friendly "super+shift+s" spec.
# Parameters: $1 - spec. Returns: 0 after printing the GTK accelerator, else 2.
isc_hotkey_text_accel() {
  local spec="$1" token key modifiers=" " index last
  local -a _isc_hotkey_parts=()
  _isc_hotkey_strip "$spec"
  [[ -n "$REPLY" ]] || { printf 'Invalid hotkey: empty hotkey specification\n' >&2; return 2; }
  _isc_hotkey_split "$REPLY"
  for token in "${_isc_hotkey_parts[@]}"; do
    [[ -n "$token" ]] || {
      printf "Invalid hotkey: malformed hotkey '%s': empty modifier or key\n" "$spec" >&2
      return 2
    }
  done
  last=$(( ${#_isc_hotkey_parts[@]} - 1 ))
  key="${_isc_hotkey_parts[last]}"
  for (( index = 0; index < last; index++ )); do
    token="${_isc_hotkey_parts[index]}"
    _isc_hotkey_alias "$token" || {
      printf "Invalid hotkey: unknown modifier '%s' in hotkey '%s'\n" "$token" "$spec" >&2
      return 2
    }
    modifiers+="$REPLY "
  done
  _isc_hotkey_prefix "$modifiers"
  printf '%s%s\n' "$REPLY" "$key"
}

# isc_hotkey_text_display ACCELERATOR - render a friendly "Ctrl+Super+W" value.
# Parameters: $1 - friendly or GTK accelerator. Returns: 0 after printing, else 2.
isc_hotkey_text_display() {
  local name shown="" _isc_hotkey_modifiers _isc_hotkey_key
  _isc_hotkey_parse "$1" || return 2
  for name in Control Alt Super Shift; do
    [[ "$_isc_hotkey_modifiers" == *" $name "* ]] && shown+="${name/Control/Ctrl}+"
  done
  (( ${#_isc_hotkey_key} == 1 )) && _isc_hotkey_key="${_isc_hotkey_key^^}"
  printf '%s%s\n' "$shown" "$_isc_hotkey_key"
}

# isc_hotkey_text_modifier VALUE - validate exactly one modifier.
# Parameters: $1 - typed modifier. Returns: 0 after printing its name, else 2.
isc_hotkey_text_modifier() {
  _isc_hotkey_strip "$1"
  if [[ -z "$REPLY" || "$REPLY" == *[+\<\>]* ]]; then
    printf 'Invalid modifier: enter exactly one modifier: Shift, Ctrl, Alt, or Super\n' >&2
    return 2
  fi
  _isc_hotkey_alias "$REPLY" || {
    printf "Invalid modifier: unknown modifier '%s'\n" "$1" >&2
    return 2
  }
  printf '%s\n' "$REPLY"
}

# isc_hotkey_text_add_modifier ACCELERATOR MODIFIER - derive an accelerator.
# Parameters: $1 - base accelerator; $2 - modifier it must not already contain.
# Returns: 0 after printing the GTK accelerator, else 2.
isc_hotkey_text_add_modifier() {
  local canonical shown _isc_hotkey_modifiers _isc_hotkey_key
  _isc_hotkey_parse "$1" || return 2
  canonical="$(isc_hotkey_text_modifier "$2")" || return 2
  if [[ "$_isc_hotkey_modifiers" == *" $canonical "* ]]; then
    shown="$(isc_hotkey_text_display "$1")"
    printf 'Invalid modifier: %s is already part of %s\n' "${canonical/Control/Ctrl}" "$shown" >&2
    return 2
  fi
  _isc_hotkey_prefix "$_isc_hotkey_modifiers$canonical "
  printf '%s%s\n' "$REPLY" "$_isc_hotkey_key"
}

# isc_hotkey_field_values CONFIG KEY DEFAULT [KEY DEFAULT]... - resolve many
# fields with one read of CONFIG. Each field uses its environment override, then
# the first saved KEY=value line, then DEFAULT.
# Parameters: $1 - config path; then key and default pairs.
# Returns: 0 after printing one value per line in argument order; 1 when CONFIG
# exists but cannot be read; 2 when a key has no default.
isc_hotkey_field_values() {
  local config="$1" line key
  local -A saved=()
  shift
  (( $# % 2 == 0 )) || { printf 'Every hotkey field needs a KEY and a DEFAULT\n' >&2; return 2; }
  if [[ -f "$config" ]]; then
    [[ -r "$config" ]] || { printf 'Cannot read hotkey settings: %s\n' "$config" >&2; return 1; }
    while IFS= read -r line || [[ -n "$line" ]]; do
      line="${line%$'\r'}"
      key="${line%%=*}"
      [[ "$line" == *=* && -n "$key" && -z "${saved[$key]+set}" ]] && saved["$key"]="${line#*=}"
    done < "$config"
  fi
  while (( $# )); do
    if [[ -n "${!1:-}" ]]; then
      printf '%s\n' "${!1}"
    else
      printf '%s\n' "${saved[$1]-$2}"
    fi
    shift 2
  done
}
