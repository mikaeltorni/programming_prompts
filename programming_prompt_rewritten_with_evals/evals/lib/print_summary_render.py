"""Rendering of the categorized Harbor trial summary."""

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
    from .print_summary_data import (
        _eval_agent_from_reward_name, _load_json, _reward_from_job_result, _reward_value, _per_skill_rewards, _per_eval_agent_rewards, _nested_criterion_bits, _judge_criteria, _python_sources, _trial_dirs, _task_name, _harness_of,
    )
except ImportError:
    from print_summary_data import (
        _eval_agent_from_reward_name, _load_json, _reward_from_job_result, _reward_value, _per_skill_rewards, _per_eval_agent_rewards, _nested_criterion_bits, _judge_criteria, _python_sources, _trial_dirs, _task_name, _harness_of,
    )


def _fmt_rate(passed: int, total: int) -> str:
    if total <= 0:
        return "n/a"
    return f"{passed}/{total} ({100.0 * passed / total:.1f}%)"


def _section(title: str) -> None:
    print(file=sys.stderr)
    print("=" * 78, file=sys.stderr)
    print(title, file=sys.stderr)
    print("=" * 78, file=sys.stderr)


def _rate_line(label: str, values: list[float]) -> None:
    passed = sum(1 for value in values if value >= 1.0)
    print(f"  {label}: {_fmt_rate(passed, len(values))}", file=sys.stderr)


def _meta_for_summary(jobs_root: Path) -> dict:
    """Load archive metadata for the current run.

    Parameters: jobs_root - Harbor jobs directory passed to this summary.

    Returns: metadata object, or an empty dict when the archive is missing.
    """
    run_dir = os.environ.get("RUN_DIR", "").strip()
    candidates = []
    if run_dir:
        candidates.append(Path(run_dir))
    candidates.extend((jobs_root, jobs_root.parent, jobs_root.parent.parent))
    for path in candidates:
        payload = _load_json(path / "00-meta.json")
        if payload:
            return payload
    return {}


def _run_and_runtime(jobs_root: Path) -> tuple[str, str]:
    """Return the run stamp and formatted wall-clock runtime.

    Parameters: jobs_root - Harbor jobs directory passed to this summary.

    Returns: ``(stamp, runtime)``; empty strings when unknown.
    """
    meta = _meta_for_summary(jobs_root)
    stamp = str(meta.get("timestamp") or "").strip()
    runtime = format_runtime(run_elapsed_seconds(meta))
    if runtime == "-":
        runtime = ""
    return stamp, runtime


@dataclass(frozen=True)
class TrialReport:
    """One trial's console block, kept so highlights can reprint it.

    Parameters: index - 1-based trial number; total - trial count; harness -
        inferred harness id; name - Harbor trial directory name; verdict -
        PASS/FAIL/RATELIMIT/INFRA; reward_text - printable reward; limited - rate
        limit skip; infrastructure - incomplete-trial reason; per_skill - skill rewards; per_eval - skill/agent
        rewards; judge_rows - answer/reason pairs; sources - artifact paths
        and file text.
    """

    index: int
    total: int
    harness: str
    name: str
    verdict: str
    reward_text: str
    limited: bool
    infrastructure: str | None
    per_skill: dict[str, float]
    per_eval: dict[tuple[str, str], float]
    judge_rows: list[tuple[str, str | None, str | None]]
    sources: list[tuple[str, str]]


def _is_baseline(run_mode: str) -> bool:
    """Return whether *run_mode* is a baseline (no-skill) job.

    Parameters: run_mode - ``baseline`` or ``baseline-all``.

    Returns: True for baseline summaries.
    """
    return run_mode.startswith("baseline")


def _is_positive(run_mode: str) -> bool:
    """Return whether *run_mode* is a positive (skills-on) job.

    Parameters: run_mode - ``positive`` or ``positive-all``.

    Returns: True for positive summaries.
    """
    return run_mode.startswith("positive")


def _print_trial(report: TrialReport) -> None:
    """Write one trial header, judges, and source to stderr.

    Parameters: report - collected trial fields.

    Returns: none.
    """
    print(file=sys.stderr)
    print(
        f"[{report.index}/{report.total}] [{report.harness}] {report.name}  "
        f"{report.verdict}  reward={report.reward_text}",
        file=sys.stderr,
    )
    if report.limited:
        print("  failed due to ratelimit (excluded from pass_rate)", file=sys.stderr)
    if report.infrastructure:
        print(
            f"  {report.infrastructure} (excluded from pass_rate)",
            file=sys.stderr,
        )
    if report.limited or report.infrastructure:
        return
    if report.per_skill:
        bits = ", ".join(
            f"{name}={value:g}" for name, value in sorted(report.per_skill.items())
        )
        print(f"  per-skill: {bits}", file=sys.stderr)
    if report.per_eval:
        bits = ", ".join(
            f"{skill}/{agent}={value:g}"
            for (skill, agent), value in sorted(report.per_eval.items())
        )
        print(f"  per-evalAgent: {bits}", file=sys.stderr)
    if report.judge_rows:
        for skill_name, raw, reasoning in report.judge_rows:
            if raw is not None:
                print(f"  judge[{skill_name}] answer: {raw}", file=sys.stderr)
            if reasoning:
                print(f"  judge[{skill_name}] reason: {reasoning}", file=sys.stderr)
            elif raw is not None:
                print(
                    f"  judge[{skill_name}] reason: (none recorded)",
                    file=sys.stderr,
                )
    if report.sources:
        for rel, source in report.sources:
            print(f"  {rel}:", file=sys.stderr)
            for line in source.splitlines():
                print(f"    {line}", file=sys.stderr)
    else:
        print("  source: (no *.py artifacts downloaded)", file=sys.stderr)


def _print_highlights(run_mode: str, reports: list[TrialReport]) -> None:
    """Reprint the interesting trials after the rollup (console bottom).

    Positive jobs reprint FAILs (unexpected misses). Baseline jobs reprint
    PASSes (unexpected skill-following without skills). Source is included.
    Printed after the per-trial dump and before the rollup recap.

    Parameters: run_mode - positive or baseline label; reports - all trials.

    Returns: none.
    """
    if _is_positive(run_mode):
        chosen = [item for item in reports if item.verdict == "FAIL"]
        title = (
            f"Failed trials ({len(chosen)}) — reprinted above the recap "
            f"(positive run)"
        )
    elif _is_baseline(run_mode):
        chosen = [item for item in reports if item.verdict == "PASS"]
        title = (
            f"Successful trials ({len(chosen)}) — reprinted above the recap "
            f"with source (baseline run)"
        )
    else:
        return
    _section(title)
    if not chosen:
        print("  (none)", file=sys.stderr)
        return
    for report in chosen:
        _print_trial(report)


def _summary_header(jobs_root: Path, trial_dirs: list, run_mode: str, skills_csv: str) -> tuple:
    """Print the summary header and return run stamp, runtime text and identity.

    Parameters: jobs_root - Harbor jobs directory; trial_dirs - trial directory list; run_mode - positive or baseline; skills_csv - skill list for the header.

    Returns: (run_stamp, runtime_text, identity)
    """
    print(f"jobs_root={jobs_root} trial_dirs={trial_dirs} run_mode={run_mode} skills_csv={skills_csv}")
    run_stamp, runtime_text = _run_and_runtime(jobs_root)
    identity = ""
    if run_stamp:
        identity += f"run={run_stamp}  "
    if runtime_text:
        identity += f"runtime={runtime_text}  "

    _section(
        f"Trial results ({len(trial_dirs)}) — {identity}mode={run_mode} "
        f"skills={skills_csv or '-'} — {jobs_root}"
    )
    result = (run_stamp, runtime_text, identity)
    print(result)
    return result



def _collect_trial_stats(jobs_root: Path, trial_dirs: list) -> tuple:
    """Accumulate per-trial reward statistics and print each trial line.

    Parameters: jobs_root - Harbor jobs directory; trial_dirs - trial directory list.

    Returns: (by_harness, by_harness_skill, by_harness_task, by_harness_task_skill, by_eval_agent, by_harness_eval, by_harness_eval_skill, by_skill, by_task, rewards, ratelimited_n, infrastructure_n, reports)
    """
    print(f"jobs_root={jobs_root} trial_dirs={trial_dirs}")
    by_harness: dict[str, list[float]] = defaultdict(list)
    by_harness_skill: dict[tuple[str, str], list[float]] = defaultdict(list)
    by_harness_task: dict[tuple[str, str], list[float]] = defaultdict(list)
    by_harness_task_skill: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    by_eval_agent: dict[str, list[float]] = defaultdict(list)
    by_harness_eval: dict[tuple[str, str], list[float]] = defaultdict(list)
    by_harness_eval_skill: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    by_skill: dict[str, list[float]] = defaultdict(list)
    by_task: dict[str, list[float | None]] = defaultdict(list)
    rewards: list[float] = []
    ratelimited_n = 0
    infrastructure_n = 0
    reports: list[TrialReport] = []

    for index, trial_dir in enumerate(trial_dirs, start=1):
        reward = _reward_value(trial_dir)
        limited = trial_is_ratelimited(trial_dir)
        infrastructure = None if limited else trial_infrastructure_failure(trial_dir)
        if not limited and not infrastructure and reward is None:
            infrastructure = "missing numeric reward"
        judge_rows = _judge_criteria(trial_dir)
        sources = _python_sources(trial_dir)
        task = _task_name(trial_dir)
        harness = _harness_of(trial_dir, jobs_root)
        per_skill = _per_skill_rewards(trial_dir)
        per_eval = _per_eval_agent_rewards(trial_dir)
        if limited:
            ratelimited_n += 1
        elif infrastructure:
            infrastructure_n += 1
        else:
            by_task[task].append(reward)
            if reward is not None:
                rewards.append(reward)
                by_harness[harness].append(reward)
                by_harness_task[(harness, task)].append(reward)
            for skill, value in per_skill.items():
                by_skill[skill].append(value)
                by_harness_skill[(harness, skill)].append(value)
                by_harness_task_skill[(harness, task, skill)].append(value)
            for (skill, agent), value in per_eval.items():
                by_eval_agent[agent].append(value)
                by_harness_eval[(harness, agent)].append(value)
                by_harness_eval_skill[(harness, agent, skill)].append(value)

        if limited:
            verdict = "RATELIMIT"
        elif infrastructure:
            verdict = "INFRA"
        elif reward is not None and reward >= 1.0:
            verdict = "PASS"
        else:
            verdict = "FAIL"
        report = TrialReport(
            index=index,
            total=len(trial_dirs),
            harness=harness,
            name=trial_dir.name,
            verdict=verdict,
            reward_text="n/a" if limited or infrastructure or reward is None else f"{reward:g}",
            limited=limited,
            infrastructure=infrastructure,
            per_skill=per_skill,
            per_eval=per_eval,
            judge_rows=judge_rows,
            sources=sources,
        )
        reports.append(report)
        _print_trial(report)
    result = (by_harness, by_harness_skill, by_harness_task, by_harness_task_skill, by_eval_agent, by_harness_eval, by_harness_eval_skill, by_skill, by_task, rewards, ratelimited_n, infrastructure_n, reports)
    print(result)
    return result



def _print_breakdowns(run_mode: str, reports: list, by_harness: dict, by_harness_skill: dict, by_harness_task: dict, by_harness_task_skill: dict, by_eval_agent: dict, by_harness_eval: dict, by_harness_eval_skill: dict, by_skill: dict, by_task: dict) -> None:
    """Print highlights and every breakdown section.

    Parameters: run_mode - positive or baseline; reports - trial reports; by_harness - harness reward accumulator; by_harness_skill - harness-skill accumulator; by_harness_task - harness-task accumulator; by_harness_task_skill - harness-task-skill accumulator; by_eval_agent - eval-agent accumulator; by_harness_eval - harness-eval accumulator; by_harness_eval_skill - harness-eval-skill accumulator; by_skill - skill accumulator; by_task - task accumulator.

    Returns: None.
    """
    print(f"run_mode={run_mode} reports={reports}")
    _print_highlights(run_mode, reports)

    _section(f"By harness (mode={run_mode})")
    for harness in sorted(by_harness):
        _rate_line(harness, by_harness[harness])

    if by_eval_agent:
        _section(f"By eval agent (mode={run_mode})")
        for agent in sorted(by_eval_agent):
            _rate_line(agent, by_eval_agent[agent])

        _section(f"By harness × eval agent (mode={run_mode})")
        for harness, agent in sorted(by_harness_eval):
            _rate_line(
                f"{harness} / evalAgent={agent}",
                by_harness_eval[(harness, agent)],
            )

        _section(f"By harness × eval agent × skill (mode={run_mode})")
        for harness, agent, skill in sorted(by_harness_eval_skill):
            _rate_line(
                f"{harness} / evalAgent={agent} / {skill}",
                by_harness_eval_skill[(harness, agent, skill)],
            )

    _section(f"By harness × skill (mode={run_mode})")
    for harness, skill in sorted(by_harness_skill):
        _rate_line(f"{harness} / {skill}", by_harness_skill[(harness, skill)])

    _section(f"By harness × coding task (mode={run_mode})")
    for harness, task in sorted(by_harness_task):
        _rate_line(f"{harness} / {task}", by_harness_task[(harness, task)])

    _section(f"By harness × task × skill (mode={run_mode})")
    for harness, task, skill in sorted(by_harness_task_skill):
        _rate_line(
            f"{harness} / {task} / {skill}",
            by_harness_task_skill[(harness, task, skill)],
        )

    if by_skill:
        _section(f"By skill judge — all harnesses (mode={run_mode})")
        for skill in sorted(by_skill):
            _rate_line(skill, by_skill[skill])

    _section(f"By coding task — all harnesses (mode={run_mode})")
    for task in sorted(by_task):
        values = [value for value in by_task[task] if value is not None]
        passed = sum(1 for value in values if value >= 1.0)
        print(f"  {task}: {_fmt_rate(passed, len(values))}", file=sys.stderr)

    if len(by_harness) >= 2:
        _section("Harness comparison (same mode/skills/tasks)")
        print(
            f"  {'harness':<10} {'pass_rate':<22} {'passed':>7} {'total':>7}",
            file=sys.stderr,
        )
        for harness in sorted(by_harness):
            values = by_harness[harness]
            passed = sum(1 for value in values if value >= 1.0)
            print(
                f"  {harness:<10} {_fmt_rate(passed, len(values)):<22} "
                f"{passed:>7} {len(values):>7}",
                file=sys.stderr,
            )

    print(file=sys.stderr)
    print("-" * 78, file=sys.stderr)
    print(None)



def _print_totals(trial_dirs: list, rewards: list, ratelimited_n: int, infrastructure_n: int, runtime_text: str) -> None:
    """Print the grand total and closing separator.

    Parameters: trial_dirs - trial directory list; rewards - reward list; ratelimited_n - rate-limited count; infrastructure_n - infrastructure count; runtime_text - runtime text.

    Returns: None.
    """
    print(f"trial_dirs={trial_dirs} rewards={rewards}")
    runtime_suffix = f"  runtime={runtime_text}" if runtime_text else ""
    trial_suffix = f"  trials={len(trial_dirs)} scored={len(rewards)}"
    rate_suffix = (
        f"  rate_limited={ratelimited_n} (excluded from pass_rate)"
        if ratelimited_n
        else ""
    )
    infrastructure_suffix = (
        f"  infra={infrastructure_n} (excluded from pass_rate)"
        if infrastructure_n
        else ""
    )
    if rewards:
        passed = sum(1 for value in rewards if value >= 1.0)
        total = len(rewards)
        print(
            f"GRAND TOTAL pass_rate={_fmt_rate(passed, total)}"
            f"{trial_suffix}{runtime_suffix}{rate_suffix}{infrastructure_suffix}",
            file=sys.stderr,
        )
    else:
        print(
            f"GRAND TOTAL pass_rate=n/a (no numeric rewards)"
            f"{trial_suffix}{runtime_suffix}{rate_suffix}{infrastructure_suffix}",
            file=sys.stderr,
        )
    print("-" * 78, file=sys.stderr)
    print(None)



def _print_summary(jobs_root: Path, run_mode: str, skills_csv: str) -> None:
    """Print the categorized Harbor trial summary to stderr.

    Parameters: jobs_root - Harbor jobs directory; run_mode - positive or
        baseline; skills_csv - skill list for the header.

    Returns: none.
    """
    print(f"jobs_root={jobs_root} run_mode={run_mode} skills_csv={skills_csv}")
    trial_dirs = _trial_dirs(jobs_root)
    if not trial_dirs:
        print("No trial records found under", jobs_root, file=sys.stderr)
        print(None)
        return
    run_stamp, runtime_text, identity = _summary_header(jobs_root, trial_dirs, run_mode, skills_csv)
    stats = _collect_trial_stats(jobs_root, trial_dirs)
    (
        by_harness, by_harness_skill, by_harness_task, by_harness_task_skill,
        by_eval_agent, by_harness_eval, by_harness_eval_skill, by_skill, by_task,
        rewards, ratelimited_n, infrastructure_n, reports,
    ) = stats
    _print_breakdowns(
        run_mode, reports, by_harness, by_harness_skill, by_harness_task,
        by_harness_task_skill, by_eval_agent, by_harness_eval,
        by_harness_eval_skill, by_skill, by_task,
    )
    _print_totals(trial_dirs, rewards, ratelimited_n, infrastructure_n, runtime_text)
    print(None)


