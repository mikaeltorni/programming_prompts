"""Docker IPAM self-test group for leftover container detection fixtures."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .constants import (
    DEFAULT_ADDRESS_POOLS,
    DEFAULT_N_WHEN_UNLIMITED,
    LLM_MAX_CONCURRENT_DEFAULT,
    LLM_MAX_CONCURRENT_UNLIMITED,
    POOL_EXHAUSTED_NEEDLE,
    RECOMMENDED_ADDRESS_POOLS,
    WAIT_LOG_SEC,
)
from .math import (
    fair_share_slots,
    grant_trial_slots,
    is_harbor_trial_container,
    is_harbor_trial_image,
    is_harbor_trial_network,
    is_pool_exhausted_message,
    is_stale_harbor_network,
    leftover_harbor_container,
    merge_recommended_daemon_json,
    occupied_slots,
    parse_daemon_pools,
    pool_capacity,
    run_stamp_from_working_dir,
    subnet_count,
    trial_session_from_container,
    user_defined_capacity,
    wait_log_due,
)
from .slots import (
    default_n_concurrent,
    llm_max_concurrent,
    load_state,
    reap_holders,
    release_slots_for_pid,
    reserved_slots,
    state_path,
    with_lock,
)
from . import hygiene as hygiene_mod
from . import live as live_mod
from . import slots as slots_mod

Record = Callable[[str, bool, str], None]


def _check_leftover_containers_a(record: Record, raw: str, run: Path, trial: Path, wd: str, stamp: str) -> None:
    """Run the first leftover container detection checks.

    Parameters: record - case-recording callback; raw - temporary fixture directory; run - fixture run directory path; trial - fixture trial directory path; wd - fixture compose working dir string; stamp - fixture run stamp.

    Returns: None.
    """
    print(f"record={record.__name__} raw={raw} run={run} trial={trial} wd={wd} stamp={stamp}")
    record(
        "run_stamp_from_working_dir",
        run_stamp_from_working_dir(wd) == stamp,
        run_stamp_from_working_dir(wd) or "",
    )
    record(
        "reap_finished_running_trial",
        leftover_harbor_container(
            "calculator__hofedcp__env-main-1",
            "running",
            wd,
            live_stamps={stamp},
        ),
        "result.json means compose down failed",
    )
    record(
        "keep_live_running_trial",
        not leftover_harbor_container(
            "todo__abc1234__env-main-1",
            "running",
            wd,
            live_stamps={stamp},
        ),
        "in-progress trial without result.json",
    )
    record(
        "keep_created_trial_of_live_run",
        not leftover_harbor_container(
            "todo__abc1234__env-main-1",
            "created",
            wd,
            live_stamps={stamp},
        ),
        "compose up shows created before running; removing it cancels the trial",
    )
    record(
        "keep_exited_trial_of_live_run",
        not leftover_harbor_container(
            "todo__abc1234__env-main-1",
            "exited",
            wd,
            live_stamps={stamp},
        ),
        "the owning wrapper reclaims its own leftovers after releasing slots",
    )
    record(
        "keep_live_run_from_sibling_terminal",
        not any(
            leftover_harbor_container(
                "todo__abc1234__env-main-1",
                state,
                wd,
                live_stamps={stamp, "2026-08-26_120500_2"},
            )
            for state in ("created", "running", "restarting", "paused", "exited")
        ),
        "a second ./run_benchmark.sh terminal must not touch this run",
    )
    print(None)


def _check_leftover_containers_b(record: Record, raw: str, run: Path, trial: Path, wd: str, stamp: str) -> None:
    """Run the second leftover container detection checks.

    Parameters: record - case-recording callback; raw - temporary fixture directory; run - fixture run directory path; trial - fixture trial directory path; wd - fixture compose working dir string; stamp - fixture run stamp.

    Returns: None.
    """
    print(f"record={record.__name__} raw={raw} run={run} trial={trial} wd={wd} stamp={stamp}")
    record(
        "reap_exited_orphan",
        leftover_harbor_container(
            "todo__abc1234__env-main-1",
            "exited",
            wd,
            live_stamps={"2026-08-26_120500_2"},
        ),
        "exited container whose own run stamp is not live",
    )
    record(
        "reap_dead_job_orphan",
        leftover_harbor_container(
            "todo__abc1234__env-main-1",
            "running",
            wd,
            live_stamps=set(),
        ),
        "no live wrapper for this run stamp",
    )
    record(
        "keep_missing_working_dir_while_live",
        not leftover_harbor_container(
            "todo__abc1234__env-main-1",
            "running",
            str(Path(raw) / "gone" / "environment"),
            live_stamps={stamp},
        ),
        "unattributable container is kept while any wrapper is live",
    )
    record(
        "keep_unlabelled_container_while_live",
        not leftover_harbor_container(
            "todo__abc1234__env-main-1",
            "created",
            "",
            live_stamps={stamp},
        ),
        "missing compose working_dir label is not proof of an orphan",
    )
    record(
        "reap_missing_working_dir",
        leftover_harbor_container(
            "todo__abc1234__env-main-1",
            "running",
            str(Path(raw) / "gone" / "environment"),
            live_stamps=set(),
        ),
        "compose working dir is gone and no wrapper is live",
    )
    record(
        "reap_unlabelled_container_when_idle",
        leftover_harbor_container(
            "todo__abc1234__env-main-1",
            "exited",
            "",
            live_stamps=set(),
        ),
        "no compose label and no live wrapper",
    )
    record(
        "ignore_non_harbor_container",
        not leftover_harbor_container(
            "postgres",
            "running",
            "",
            live_stamps=set(),
        ),
        "unrelated containers are never touched",
    )
    print(None)


def run_leftover_checks(record: Record) -> None:
    """Run the leftover-detection fixture checks against one temporary run directory.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    with tempfile.TemporaryDirectory(prefix="harbor-leftover-") as raw:
        run = (
            Path(raw)
            / "2026-08-26_120000_1__harness-codex"
            / "harbor"
        )
        env = (
            run
            / "task-trees"
            / "codex-skills__stamp"
            / "calculator"
            / "environment"
        )
        env.mkdir(parents=True)
        trial = run / "codex-skills__stamp" / "calculator__Hofedcp"
        trial.mkdir(parents=True)
        (trial / "result.json").write_text("{}\n", encoding="utf-8")
        wd = str(env)
        stamp = "2026-08-26_120000_1"
        _check_leftover_containers_a(record, raw, run, trial, wd, stamp)
        _check_leftover_containers_b(record, raw, run, trial, wd, stamp)
    print(None)
