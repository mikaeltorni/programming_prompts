"""Docker IPAM self-test groups for slot locking, occupancy and fair-share."""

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


def run_slot_checks(record: Record) -> None:
    """Run the slot lock fixture checks against one temporary slot directory.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    with tempfile.TemporaryDirectory(prefix="harbor-docker-slots-") as raw:
        os.environ["HARBOR_DOCKER_SLOT_DIR"] = raw
        dead = subprocess.Popen(["true"])
        dead.wait()
        with with_lock(write=True) as state:
            state["holders"]["gone"] = {"pid": dead.pid, "slots": 3}
            state["holders"]["job-a"] = {"pid": os.getpid(), "slots": 5}
        with with_lock(write=True) as state:
            reaped = reap_holders(state)
            record(
                "reap_dead_pid",
                "gone" in reaped and "gone" not in state["holders"],
                f"reaped={reaped}",
            )
        record(
            "reserved_sum",
            reserved_slots(load_state(state_path().read_text(encoding="utf-8")))
            == 5,
            "job-a holds 5 after reap",
        )
        extra = subprocess.Popen(["sleep", "60"])
        try:
            with with_lock(write=True) as state:
                state["holders"]["job-b"] = {"pid": extra.pid, "slots": 2}
                state["holders"]["job-a"] = {"pid": os.getpid(), "slots": 5}
            dropped = release_slots_for_pid(extra.pid)
            record(
                "release_slots_for_pid",
                dropped == 1
                and "job-b"
                not in load_state(state_path().read_text(encoding="utf-8"))["holders"]
                and "job-a"
                in load_state(state_path().read_text(encoding="utf-8"))["holders"],
                f"dropped={dropped}",
            )
        finally:
            extra.terminate()
            extra.wait()
    print(None)


def _check_occupied_and_wait_log(record: Record) -> None:
    """Run occupied_slots and wait_log_due checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    record(
        "occupied_leftovers_only",
        occupied_slots(used=8, harbor_live=8, reserved=0) == 8,
        "empty Harbor leftovers still consume the pool",
    )
    record(
        "occupied_reserved_before_compose",
        occupied_slots(used=0, harbor_live=0, reserved=25) == 25,
        "reservations count before networks exist",
    )
    record(
        "occupied_no_double_count",
        occupied_slots(used=25, harbor_live=25, reserved=25) == 25,
        "live Harbor nets already reserved count once",
    )
    record(
        "wait_log_immediate",
        wait_log_due(100.0, 100.0 - WAIT_LOG_SEC),
        "first wait logs immediately",
    )
    record(
        "wait_log_interval",
        not wait_log_due(100.0 + WAIT_LOG_SEC - 0.1, 100.0),
        "no wait spam inside the interval",
    )
    print(None)


def _check_fair_share(record: Record) -> None:
    """Run fair-share slot matrix and CLI checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    share_cases = (
        ((18, 4, 5), (4, 4), "four jobs share 18 slots under -n 5"),
        ((18, 4, 2), (2, 4), "do not inflate -n above the request"),
        ((20, 2, 5), (5, 2), "two jobs keep full -n 5"),
        ((3, 4, 5), (1, 3), "queue the fourth job when only 3 slots remain"),
        ((0, 4, 5), (1, 1), "block on a single worker when IPAM is empty"),
        ((5, 1, 5), (5, 1), "one job uses its requested -n"),
        ((5, 5, 5), (1, 5), "one slot each when jobs equal free slots"),
    )
    for (free, jobs, requested), expected, detail in share_cases:
        got = fair_share_slots(free, jobs, requested)
        record(
            f"fair_share_{free}_{jobs}_{requested}",
            got == expected,
            f"{detail}; got {got}",
        )
    share_cli = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parents[1] / "docker_networks.py"),
            "fair-share",
            "--jobs",
            "4",
            "--requested",
            "5",
            "--free",
            "18",
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=str(Path(__file__).resolve().parents[1]),
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])},
    )
    record(
        "fair_share_cli",
        share_cli.returncode == 0 and share_cli.stdout.strip() == "4 4 18",
        f"rc={share_cli.returncode} out={share_cli.stdout!r} err={share_cli.stderr!r}",
    )
    print(None)


