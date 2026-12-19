"""Fixture self-test for the Harbor trial summary printer."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from collections import defaultdict
from contextlib import redirect_stderr
from dataclasses import dataclass
from io import StringIO
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from archive_run.infrastructure import trial_infrastructure_failure
from archive_run.ratelimit import trial_is_ratelimited
from archive_run.results_index import format_runtime, run_elapsed_seconds
from harbor_agents.harness_spec import HARNESSES, identify_harness


try:
    from .print_summary_render import (
        _fmt_rate, _section, _rate_line, _meta_for_summary, _run_and_runtime, TrialReport, _is_baseline, _is_positive, _print_trial, _print_highlights, _summary_header, _collect_trial_stats, _print_breakdowns, _print_totals, _print_summary,
    )
except ImportError:
    from print_summary_render import (
        _fmt_rate, _section, _rate_line, _meta_for_summary, _run_and_runtime, TrialReport, _is_baseline, _is_positive, _print_trial, _print_highlights, _summary_header, _collect_trial_stats, _print_breakdowns, _print_totals, _print_summary,
    )


try:
    from .print_summary_data import (
        _eval_agent_from_reward_name, _load_json, _reward_from_job_result, _reward_value, _per_skill_rewards, _per_eval_agent_rewards, _nested_criterion_bits, _judge_criteria, _python_sources, _trial_dirs, _task_name, _harness_of,
    )
except ImportError:
    from print_summary_data import (
        _eval_agent_from_reward_name, _load_json, _reward_from_job_result, _reward_value, _per_skill_rewards, _per_eval_agent_rewards, _nested_criterion_bits, _judge_criteria, _python_sources, _trial_dirs, _task_name, _harness_of,
    )


def _write_trial_fixture(
    jobs_root: Path,
    *,
    name: str,
    reward: float,
    source_marker: str,
) -> None:
    """Create one Harbor-shaped trial for ``--self-test``.

    Parameters: jobs_root - fake jobs directory; name - trial folder;
        reward - overall reward; source_marker - unique string in the .py.

    Returns: none.
    """
    trial = jobs_root / "codex-skills" / name
    verifier = trial / "verifier"
    app = trial / "artifacts" / "Projects" / "app"
    verifier.mkdir(parents=True)
    app.mkdir(parents=True)
    (verifier / "reward.json").write_text(
        json.dumps({"reward": reward}) + "\n", encoding="utf-8"
    )
    (app / "app.py").write_text(
        f'"""marker={source_marker}"""\n', encoding="utf-8"
    )


def _check_positive_summary(check, jobs: Path) -> None:
    """Run the positive-run summary fixture checks.

    Parameters: check - case-recording callback; jobs - fixture jobs root.

    Returns: None.
    """
    print(f"check={check} jobs={jobs}")
    _write_trial_fixture(
        jobs, name="calculator__pass", reward=1.0, source_marker="PASS_SRC"
    )
    _write_trial_fixture(
        jobs, name="calculator__fail", reward=0.0, source_marker="FAIL_SRC"
    )
    _write_trial_fixture(
        jobs, name="calculator__timeout", reward=0.0,
        source_marker="TIMEOUT_SRC",
    )
    (jobs / "codex-skills" / "calculator__timeout" / "exception.txt").write_text(
        "harbor.trial.errors.AgentTimeoutError: agent timed out\n",
        encoding="utf-8",
    )
    _write_trial_fixture(
        jobs, name="calculator__auth", reward=0.0,
        source_marker="AUTH_SRC",
    )
    (jobs / "codex-skills" / "calculator__auth" / "exception.txt").write_text(
        "harbor.agents.installed.base.UnknownApiError: "
        "API Error: 401 OAuth access token has expired.\n",
        encoding="utf-8",
    )
    buf = StringIO()
    with redirect_stderr(buf):
        _print_summary(jobs, "positive", "commenting")
    positive = buf.getvalue()
    after_fail = positive.split("Failed trials", 1)
    check(
        "positive_has_fail_section",
        len(after_fail) == 2,
        "positive summary reprints failed trials after the trial dump",
    )
    tail = after_fail[1] if len(after_fail) == 2 else ""
    check(
        "positive_fail_has_source",
        "FAIL_SRC" in tail,
        "failed trial source is in the reprint above the recap",
    )
    check(
        "positive_fail_omits_pass_source",
        "PASS_SRC" not in tail,
        "passing trial source is not in the failed reprint",
    )
    check(
        "positive_timeout_is_infrastructure",
        "calculator__timeout  INFRA" in positive
        and "calculator__auth  INFRA  reward=n/a" in positive
        and "agent timeout (excluded from pass_rate)" in positive
        and "agent authentication expired (excluded from pass_rate)" in positive
        and "TIMEOUT_SRC" not in tail
        and "AUTH_SRC" not in tail
        and "GRAND TOTAL pass_rate=1/2" in positive
        and "infra=2" in positive,
        "incomplete trials omit meaningless judge results and scored rates",
    )
    grand_at = positive.rfind("GRAND TOTAL")
    recap_at = positive.find("By harness")
    fail_at = positive.rfind("Failed trials")
    check(
        "positive_fail_above_recap",
        fail_at != -1
        and recap_at != -1
        and grand_at != -1
        and fail_at < recap_at < grand_at,
        "failed reprint sits above the recap, not after GRAND TOTAL",
    )

    print(None)



def _check_baseline_summary(check, jobs: Path, tmp: str) -> None:
    """Run the baseline and all-pass summary fixture checks.

    Parameters: check - case-recording callback; jobs - fixture jobs root; tmp - temporary fixture directory.

    Returns: None.
    """
    print(f"check={check} jobs={jobs} tmp={tmp}")
    buf = StringIO()
    with redirect_stderr(buf):
        _print_summary(jobs, "baseline", "commenting")
    baseline = buf.getvalue()
    after_pass = baseline.split("Successful trials", 1)
    check(
        "baseline_has_pass_section",
        len(after_pass) == 2,
        "baseline summary reprints successful trials after the trial dump",
    )
    tail = after_pass[1] if len(after_pass) == 2 else ""
    check(
        "baseline_pass_has_source",
        "PASS_SRC" in tail,
        "successful trial source is in the reprint above the recap",
    )
    check(
        "baseline_pass_omits_fail_source",
        "FAIL_SRC" not in tail,
        "failed trial source is not in the successful reprint",
    )

    all_pass = Path(tmp) / "all-pass"
    _write_trial_fixture(
        all_pass, name="calculator__ok", reward=1.0, source_marker="ONLY_PASS"
    )
    buf = StringIO()
    with redirect_stderr(buf):
        _print_summary(all_pass, "positive", "commenting")
    empty = buf.getvalue()
    check(
        "positive_none_when_all_pass",
        "Failed trials (0)" in empty and "(none)" in empty,
        "all-pass positive run still prints an empty failed section",
    )
    print(None)



def _run_fixture_checks(check) -> None:
    """Run the summary fixture checks against one temporary jobs root.

    Parameters: check - case-recording callback.

    Returns: None.
    """
    print(f"check={check.__name__}")
    with tempfile.TemporaryDirectory() as tmp:
        jobs = Path(tmp) / "jobs"
        _check_positive_summary(check, jobs)
        _check_baseline_summary(check, jobs, tmp)
    print(None)


def _run_self_test() -> int:
    """Run the fixture-only summary checks.

    Parameters: none.

    Returns: 0 when every check passes.
    """
    print("parameters=none")
    cases: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        """Record and print one self-test case.

        Parameters: name - case name; ok - whether it passed; detail - expected behavior.

        Returns: None.
        """
        print(f"name={name} ok={ok} detail={detail}")
        cases.append((name, ok, detail))
        status = "PASS" if ok else "FAIL"
        print(f"{status}  {name}: {detail}", flush=True)
        print(None)

    _run_fixture_checks(check)
    failed = [name for name, ok, _ in cases if not ok]
    if failed:
        print(f"{len(failed)}/{len(cases)} print-summary self-test(s) failed", flush=True)
        print(1)
        return 1
    print(f"{len(cases)}/{len(cases)} print-summary self-tests passed", flush=True)
    print(0)
    return 0


