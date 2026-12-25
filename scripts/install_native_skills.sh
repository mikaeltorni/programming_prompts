#!/usr/bin/env bash
# Copy the committed skills into a home folder as `mt-stack-<skill>`, keeping other files.
# Usage: install_native_skills.sh SOURCE HOME [.agents|.claude ...]   (default: both)
set -euo pipefail
export LC_ALL=C
shopt -s nullglob

# Copy every skill to each chosen harness folder, printing each target.
# Parameters: source - repository root; home - target home; the rest - harness folders.
# Returns: 0 on success, 2 for a usage error.
install_skills() {
  printf 'install_skills arguments=%s\n' "$*" >&2
  if (($# < 2)); then
    echo "usage: install_native_skills.sh SOURCE HOME [.agents|.claude ...]" >&2
    return 2
  fi
  local source="$1" home="$2" harness skill target
  shift 2
  (($#)) || set -- .agents .claude
  for harness in "$@"; do
    if [[ "$harness" != .agents && "$harness" != .claude ]]; then
      echo "unknown skill harness: $harness" >&2
      return 2
    fi
  done
  for skill in "$source"/{plugins/*/skills,skills,dispatch-skills}/*/SKILL.md; do
    skill="${skill%/SKILL.md}"
    for harness in "$@"; do
      target="$home/$harness/skills/mt-stack-${skill##*/}"
      mkdir -p "$target"
      cp -RL --preserve=mode,timestamps "$skill/." "$target"
      printf '%s\n' "$target"
    done
  done
  printf 'install_skills result=0\n' >&2
}

install_skills "$@"
