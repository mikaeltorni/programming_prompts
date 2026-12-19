"""Print a categorized console summary of Harbor trial results."""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from .print_summary_data import (
        _eval_agent_from_reward_name, _load_json, _reward_from_job_result, _reward_value, _per_skill_rewards, _per_eval_agent_rewards, _nested_criterion_bits, _judge_criteria, _python_sources, _trial_dirs, _task_name, _harness_of,
    )
except ImportError:
    from print_summary_data import (
        _eval_agent_from_reward_name, _load_json, _reward_from_job_result, _reward_value, _per_skill_rewards, _per_eval_agent_rewards, _nested_criterion_bits, _judge_criteria, _python_sources, _trial_dirs, _task_name, _harness_of,
    )


try:
    from .print_summary_render import (
        _fmt_rate, _section, _rate_line, _meta_for_summary, _run_and_runtime, TrialReport, _is_baseline, _is_positive, _print_trial, _print_highlights, _summary_header, _collect_trial_stats, _print_breakdowns, _print_totals, _print_summary,
    )
except ImportError:
    from print_summary_render import (
        _fmt_rate, _section, _rate_line, _meta_for_summary, _run_and_runtime, TrialReport, _is_baseline, _is_positive, _print_trial, _print_highlights, _summary_header, _collect_trial_stats, _print_breakdowns, _print_totals, _print_summary,
    )


try:
    from .print_summary_selftest import (
        _write_trial_fixture, _check_positive_summary, _check_baseline_summary, _run_fixture_checks, _run_self_test,
    )
except ImportError:
    from print_summary_selftest import (
        _write_trial_fixture, _check_positive_summary, _check_baseline_summary, _run_fixture_checks, _run_self_test,
    )


def main(argv: list[str] | None = None) -> int:
    """Print a summary or run the fixture self-test.

    Parameters: argv - optional argument override.

    Returns: process exit code.
    """
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] == "--self-test":
        return _run_self_test()
    if not args:
        print(
            "Usage: print_summary.py JOBS_ROOT [MODE] [SKILLS_CSV]\n"
            "       print_summary.py --self-test",
            file=sys.stderr,
        )
        return 2
    _print_summary(
        Path(args[0]),
        args[1] if len(args) > 1 else "unknown",
        args[2] if len(args) > 2 else "",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
