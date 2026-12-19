"""Docker IPAM self-test groups for reclaim and skip-while-live monkeypatch fixtures."""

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


def _check_reclaim(record: Record) -> None:
    """Run the reclaim leftovers monkeypatch checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    from . import hygiene as hygiene_mod
    from . import live as live_mod

    reclaim_calls: list[str] = []
    orig_containers = hygiene_mod.prune_exited_harbor_containers
    orig_images = hygiene_mod.prune_unused_harbor_images
    orig_cache = hygiene_mod.prune_unused_builder_cache
    orig_networks = live_mod.prune_stale_networks

    def fake_containers() -> list[str]:
        reclaim_calls.append("containers")
        return ["c1"]

    def fake_networks() -> list[str]:
        reclaim_calls.append("networks")
        return ["n1"]

    def fake_images() -> list[str]:
        reclaim_calls.append("images")
        return ["img"]

    def fake_cache() -> bool:
        reclaim_calls.append("cache")
        return True

    hygiene_mod.prune_exited_harbor_containers = fake_containers
    hygiene_mod.prune_unused_harbor_images = fake_images
    hygiene_mod.prune_unused_builder_cache = fake_cache
    live_mod.prune_stale_networks = fake_networks
    try:
        ipam = hygiene_mod.reclaim_docker_leftovers()
        record(
            "reclaim_default_ipam_only",
            reclaim_calls == ["containers", "networks"]
            and ipam == {"containers": 1, "networks": 1, "images": 0},
            f"calls={reclaim_calls} counts={ipam}",
        )
        reclaim_calls.clear()
        tagged = hygiene_mod.reclaim_docker_leftovers(
            images=True, builder_cache=False
        )
        record(
            "reclaim_images_keep_builder_cache",
            reclaim_calls == ["containers", "networks", "images"]
            and tagged == {"containers": 1, "networks": 1, "images": 1},
            f"calls={reclaim_calls} counts={tagged}",
        )
        reclaim_calls.clear()
        full = hygiene_mod.reclaim_docker_leftovers(images=True, builder_cache=True)
        record(
            "reclaim_full_disk",
            reclaim_calls == ["containers", "networks", "images", "cache"]
            and full == {"containers": 1, "networks": 1, "images": 1},
            f"calls={reclaim_calls} counts={full}",
        )
    finally:
        hygiene_mod.prune_exited_harbor_containers = orig_containers
        hygiene_mod.prune_unused_harbor_images = orig_images
        hygiene_mod.prune_unused_builder_cache = orig_cache
        live_mod.prune_stale_networks = orig_networks
    print(None)


def _check_skip_while_live(record: Record) -> None:
    """Run the skip-image-prune-while-live monkeypatch checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    from . import slots as slots_mod

    orig_stamps = slots_mod.live_run_stamps
    orig_rows = hygiene_mod._docker_rows
    docker_calls: list[list[str]] = []

    def fake_live_stamps() -> set[str]:
        return {"2026-08-26_232733_1"}

    def fake_rows(args: list[str]) -> list[str]:
        docker_calls.append(list(args))
        return []

    slots_mod.live_run_stamps = fake_live_stamps
    hygiene_mod._docker_rows = fake_rows
    try:
        skipped = hygiene_mod.prune_unused_harbor_images()
        record(
            "skip_image_prune_while_live",
            skipped == [] and docker_calls == [],
            f"removed={skipped} docker={docker_calls}",
        )
    finally:
        slots_mod.live_run_stamps = orig_stamps
        hygiene_mod._docker_rows = orig_rows
    print(None)


