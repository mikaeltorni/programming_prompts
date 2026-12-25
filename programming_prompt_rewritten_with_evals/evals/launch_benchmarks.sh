#!/usr/bin/env bash
# Interactive Harbor benchmark launcher (presets + same-monitor terminals).
# `launch_benchmarks.sh --help` lists the options; `--self-test` runs its Rust tests.
set -euo pipefail
cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
if [[ "${1:-}" == "--self-test" ]]; then
  set -- self-test
fi
exec lib/eval_tool.sh launcher "$@"
