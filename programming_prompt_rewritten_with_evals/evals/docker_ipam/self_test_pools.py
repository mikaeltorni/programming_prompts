"""Docker IPAM self-test groups for pool math, slot granting, compose and job config."""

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


def _check_pool_math(record: Record) -> None:
    """Run address-pool capacity and trial-session checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    record(
        "default_pool_count",
        pool_capacity(DEFAULT_ADDRESS_POOLS) == 31,
        f"got {pool_capacity(DEFAULT_ADDRESS_POOLS)}",
    )
    record(
        "default_user_capacity",
        user_defined_capacity(None) == 30,
        f"got {user_defined_capacity(None)}",
    )
    recommended = pool_capacity(RECOMMENDED_ADDRESS_POOLS)
    record(
        "recommended_pool_count",
        recommended == 3840,
        f"got {recommended}",
    )
    record(
        "recommended_keeps_docker0",
        user_defined_capacity(RECOMMENDED_ADDRESS_POOLS) == 3840,
        "custom /24 pools do not include 172.17.0.0/16",
    )
    record(
        "subnet_count_slash16",
        subnet_count("172.18.0.0/16", 16) == 1,
        "one /16 per /16 pool",
    )
    record(
        "subnet_count_slash24",
        subnet_count("172.18.0.0/16", 24) == 256,
        "256 /24s per /16 pool",
    )
    record(
        "harbor_name",
        is_harbor_trial_network("todo__rj6kp52__env_default"),
        "trial compose network",
    )
    record(
        "harbor_image_compose",
        is_harbor_trial_image("calculator__hqedu6c__env-main"),
        "compose per-trial image tag",
    )
    record(
        "harbor_image_tagged",
        is_harbor_trial_image("greeter__z6op6af__env-main:latest"),
        "repo:tag still matches",
    )
    record(
        "harbor_image_content",
        is_harbor_trial_image("hb__2fed48270ac9ac752100518869fe4d51"),
        "content-addressed hb__ image",
    )
    record(
        "harbor_image_not_python",
        not is_harbor_trial_image("python"),
        "leave unrelated images alone",
    )
    record(
        "harbor_container",
        is_harbor_trial_container("todo__kbkd9sh__env-main-1"),
        "compose main service container",
    )
    record(
        "trial_session_from_container",
        trial_session_from_container("calculator__hofedcp__env-main-1")
        == "calculator__hofedcp",
        trial_session_from_container("calculator__hofedcp__env-main-1") or "",
    )
    print(None)


def _check_grant_slots(record: Record) -> None:
    """Run grant_trial_slots cap and wait checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    record(
        "grant_llm_cap",
        grant_trial_slots(5, ipam_free=28, ipam_max=28, reserved=0, llm_cap=2) == 2,
        "machine-wide LLM cap clamps -n 5 to 2",
    )
    record(
        "grant_wait_when_llm_full",
        grant_trial_slots(5, ipam_free=28, ipam_max=28, reserved=2, llm_cap=2) is None,
        "second wrapper waits when two coding trials are already live",
    )
    record(
        "grant_ipam_room",
        grant_trial_slots(5, ipam_free=1, ipam_max=28, reserved=0, llm_cap=8) == 1,
        "take remaining IPAM slot instead of waiting for full -n",
    )
    record(
        "grant_unlimited_llm",
        grant_trial_slots(5, ipam_free=20, ipam_max=28, reserved=0, llm_cap=10**9) == 5,
        "EVAL_LLM_MAX_CONCURRENT=0 keeps requested -n when IPAM allows",
    )
    record(
        "grant_k20_unlimited",
        grant_trial_slots(
            20, ipam_free=28, ipam_max=28, reserved=0,
            llm_cap=LLM_MAX_CONCURRENT_UNLIMITED,
        ) == 20,
        "EVAL_LLM_MAX_CONCURRENT=0 lets -k 20 run 20 trials when IPAM has room",
    )
    record(
        "grant_k20_ipam_clamps",
        grant_trial_slots(
            20, ipam_free=13, ipam_max=28, reserved=0,
            llm_cap=LLM_MAX_CONCURRENT_UNLIMITED,
        ) == 13,
        "Docker IPAM still clamps -k 20 when leftover networks fill the pool",
    )
    record(
        "grant_bridge_ignores_ipam",
        grant_trial_slots(
            20,
            ipam_free=LLM_MAX_CONCURRENT_UNLIMITED,
            ipam_max=LLM_MAX_CONCURRENT_UNLIMITED,
            reserved=0,
            llm_cap=LLM_MAX_CONCURRENT_UNLIMITED,
        ) == 20,
        "docker0 trials are not clamped by stock IPAM",
    )
    print(None)


def _check_compose_and_daemon(record: Record) -> None:
    """Run compose template and recommended daemon pool checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    compose = (
        Path(__file__).resolve().parents[1]
        / "task-template"
        / "environment"
        / "docker-compose.yaml"
    )
    compose_text = compose.read_text(encoding="utf-8") if compose.is_file() else ""
    record(
        "template_bridge_network_mode",
        compose.is_file() and "network_mode: bridge" in compose_text,
        f"path={compose}",
    )
    record(
        "template_tmpfs_scratch",
        "tmpfs:" in compose_text
        and "/tmp/scratch:exec" in compose_text
        and "TMPDIR: /tmp/scratch" in compose_text
        and "/tmp:exec" not in compose_text
        and "/var/tmp:" in compose_text
        and "/root/.cache:" in compose_text,
        "scratch tmpfs is /tmp/scratch so Harbor /tmp/codex-secrets stays on overlay2",
    )
    record(
        "template_cpu_quota",
        "cpus: 1.0" in compose_text
        and "GOMAXPROCS" in compose_text
        and "UV_THREADPOOL_SIZE" in compose_text,
        "per-container CFS quota stops host-nproc thread explosion",
    )
    record(
        "grant_explicit_cap_honors_n10",
        grant_trial_slots(
            10, ipam_free=28, ipam_max=28, reserved=0,
            llm_cap=LLM_MAX_CONCURRENT_DEFAULT,
        ) == 10,
        "EVAL_LLM_MAX_CONCURRENT default still lets -n 10 run 10 trials",
    )
    print(None)


def _check_job_config_and_pools(record: Record) -> None:
    """Run job_config.sh retry and daemon-pool parsing checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    job_config = Path(__file__).resolve().parents[1] / "lib" / "job_config.sh"
    job_text = job_config.read_text(encoding="utf-8") if job_config.is_file() else ""
    record(
        "job_retries_api_rate_limit",
        job_config.is_file()
        and "max_retries: 4" in job_text
        and "ApiRateLimitError" in job_text
        and "wait_multiplier: 2.0" in job_text,
        "Harbor job YAML retries Codex 429s instead of capping overlapping jobs",
    )
    record(
        "not_harbor_bridge",
        not is_harbor_trial_network("bridge"),
        "builtin bridge",
    )
    record(
        "pool_message",
        is_pool_exhausted_message(
            "failed to create network x: " + POOL_EXHAUSTED_NEEDLE
        ),
        "needle match",
    )
    now = datetime(2026, 8, 16, 20, 0, tzinfo=timezone.utc)
    record(
        "stale_empty_old",
        is_stale_harbor_network(
            "calculator__abc__env_default",
            0,
            "2026-08-16T18:17:51.123456789Z",
            now=now,
        ),
        "hours-old leftover",
    )
    record(
        "fresh_empty_kept",
        not is_stale_harbor_network(
            "calculator__abc__env_default",
            0,
            "2026-08-16T19:59:50.000000000Z",
            now=now,
        ),
        "compose-up grace",
    )
    record(
        "busy_kept",
        not is_stale_harbor_network(
            "calculator__abc__env_default",
            1,
            "2026-08-16T18:17:51Z",
            now=now,
        ),
        "container attached",
    )
    merged = merge_recommended_daemon_json({"log-driver": "json-file"})
    record(
        "daemon_merge_preserves",
        merged.get("log-driver") == "json-file"
        and merged["default-address-pools"][0]["size"] == 24,
        "other keys kept; /24 pools set",
    )
    record(
        "parse_empty_daemon",
        parse_daemon_pools({}) is None,
        "missing key → built-in defaults",
    )
    parsed = parse_daemon_pools(merged)
    record(
        "parse_recommended",
        parsed == RECOMMENDED_ADDRESS_POOLS,
        str(parsed),
    )
    print(None)


