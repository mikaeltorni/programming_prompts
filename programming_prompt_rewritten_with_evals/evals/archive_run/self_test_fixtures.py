"""Shared git and results fixtures for archive_run self-tests."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .harbor_copy import archive_jobs_root, write_meta
from .infrastructure import trial_infrastructure_failure
from .ratelimit import trial_is_ratelimited
from .results_index import (
    format_runtime,
    looks_like_results_table,
    parse_results_table,
    prepend_results_line,
    rebuild_results_index,
    run_elapsed_seconds,
)


def _git(cwd: Path, *args: str) -> None:
    """Run git with a local identity for archive fixtures.

    Parameters: cwd - fixture repository; args - git arguments.

    Returns: nothing.
    """
    env = os.environ.copy()
    env["GIT_AUTHOR_NAME"] = "Eval Agent"
    env["GIT_AUTHOR_EMAIL"] = "eval@local"
    env["GIT_COMMITTER_NAME"] = "Eval Agent"
    env["GIT_COMMITTER_EMAIL"] = "eval@local"
    subprocess.run(
        [
            "git", "-C", str(cwd),
            "-c", "user.email=eval@local",
            "-c", "user.name=Eval Agent",
            *args,
        ],
        check=True,
        env=env,
        capture_output=True,
        text=True,
    )


def _write_results_fixture(
    runs_root: Path,
    stamp: str,
    *,
    mode: str,
    harness: str,
    eval_agent: str,
    overall: float,
    skill_ok: float,
    started_at: str,
    archived_at: str,
) -> Path:
    """Create one archived run for results-index checks.

    Parameters: runs_root - temporary runs root; stamp - run timestamp; mode - benchmark mode; harness - harness name; eval_agent - judge name; overall - overall reward; skill_ok - SRP reward; started_at - ISO start; archived_at - ISO end.

    Returns: fixture run directory.
    """
    run_dir = runs_root / f"{stamp}__harness-{harness}__mode-{mode}"
    trial = run_dir / "jobs" / f"{harness}-skills" / "trials" / "calculator__abc"
    trial.mkdir(parents=True)
    (trial / "01-reward.json").write_text(
        json.dumps({"reward": overall}) + "\n", encoding="utf-8"
    )
    (trial / "03-reward-srp.json").write_text(
        json.dumps({"reward": skill_ok}) + "\n", encoding="utf-8"
    )
    (trial / "03-reward-srp-codex.json").write_text(
        json.dumps({"reward": skill_ok}) + "\n", encoding="utf-8"
    )
    write_meta(
        run_dir,
        {
            "timestamp": stamp,
            "harnesses": [harness],
            "eval_agents": [eval_agent],
            "mode": mode,
            "skills": ["srp"],
            "tasks": ["calculator"],
            "attempts_per_task": 5,
            "concurrent": 5,
            "run_separately": False,
            "started_at": started_at,
            "archived_at": archived_at,
        },
    )
    return run_dir
