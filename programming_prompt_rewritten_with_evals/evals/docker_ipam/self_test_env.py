"""Docker IPAM self-test groups for the LLM cap environment variable and default-n CLI."""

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


def _check_llm_cap_env(record: Record) -> None:
    """Run EVAL_LLM_MAX_CONCURRENT environment cap checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    prev_llm = os.environ.pop("EVAL_LLM_MAX_CONCURRENT", None)
    try:
        record(
            "unset_llm_cap_unlimited",
            llm_max_concurrent() == LLM_MAX_CONCURRENT_UNLIMITED,
            f"got {llm_max_concurrent()}",
        )
        record(
            "default_n_unset_unlimited",
            default_n_concurrent() == DEFAULT_N_WHEN_UNLIMITED,
            f"got {default_n_concurrent()}",
        )
        record(
            "grant_overlapping_k20_when_uncapped",
            grant_trial_slots(
                20,
                ipam_free=LLM_MAX_CONCURRENT_UNLIMITED,
                ipam_max=LLM_MAX_CONCURRENT_UNLIMITED,
                reserved=20,
                llm_cap=LLM_MAX_CONCURRENT_UNLIMITED,
            )
            == 20,
            "two overlapping -k 20 jobs both get 20 slots when the LLM cap is unset",
        )
        record(
            "grant_k20_when_cap_set",
            grant_trial_slots(
                20,
                ipam_free=LLM_MAX_CONCURRENT_UNLIMITED,
                ipam_max=LLM_MAX_CONCURRENT_UNLIMITED,
                reserved=0,
                llm_cap=LLM_MAX_CONCURRENT_DEFAULT,
            )
            == 20,
            "EVAL_LLM_MAX_CONCURRENT=20 still lets one -k 20 job run 20 trials",
        )
        record(
            "grant_second_k20_waits_when_cap_set",
            grant_trial_slots(
                20,
                ipam_free=LLM_MAX_CONCURRENT_UNLIMITED,
                ipam_max=LLM_MAX_CONCURRENT_UNLIMITED,
                reserved=LLM_MAX_CONCURRENT_DEFAULT,
                llm_cap=LLM_MAX_CONCURRENT_DEFAULT,
            )
            is None,
            "EVAL_LLM_MAX_CONCURRENT=20 makes a second wrapper wait",
        )
        os.environ["EVAL_LLM_MAX_CONCURRENT"] = "2"
        record(
            "default_n_follows_env",
            default_n_concurrent() == 2,
            f"got {default_n_concurrent()}",
        )
        os.environ["EVAL_LLM_MAX_CONCURRENT"] = "0"
        record(
            "default_n_unlimited",
            default_n_concurrent() == DEFAULT_N_WHEN_UNLIMITED,
            f"got {default_n_concurrent()}",
        )
    finally:
        if prev_llm is None:
            os.environ.pop("EVAL_LLM_MAX_CONCURRENT", None)
        else:
            os.environ["EVAL_LLM_MAX_CONCURRENT"] = prev_llm
    print(None)


def _check_default_n_cli(record: Record) -> None:
    """Run the default-n CLI subprocess check.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    default_n_cli = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve().parents[1] / "docker_networks.py"),
            "default-n",
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=str(Path(__file__).resolve().parents[1]),
        env={
            **os.environ,
            "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
            "EVAL_LLM_MAX_CONCURRENT": "7",
        },
    )
    record(
        "default_n_cli",
        default_n_cli.returncode == 0 and default_n_cli.stdout.strip() == "7",
        f"rc={default_n_cli.returncode} out={default_n_cli.stdout!r} err={default_n_cli.stderr!r}",
    )
    print(None)


