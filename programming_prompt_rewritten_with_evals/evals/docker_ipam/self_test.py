"""Built-in fixture checks for Docker IPAM behavior.

The check groups live in the focused ``self_test_*`` sibling modules; this
facade keeps the public :func:`_self_test` entrypoint and runs every group in
its original order.
"""

from __future__ import annotations

from .self_test_env import _check_default_n_cli, _check_llm_cap_env
from .self_test_hygiene import _check_reclaim, _check_skip_while_live
from .self_test_leftovers import run_leftover_checks
from .self_test_pools import (
    _check_compose_and_daemon,
    _check_grant_slots,
    _check_job_config_and_pools,
    _check_pool_math,
)
from .self_test_slots import _check_fair_share, _check_occupied_and_wait_log, run_slot_checks


def _self_test() -> int:
    """Run fixture checks for the extracted package.

    Parameters: none.

    Returns: zero when every case passes.
    """
    print("parameters=none")
    cases: list[tuple[str, bool, str]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        """Record one self-test case.

        Parameters: name - case name; ok - whether it passed; detail - expected behavior.

        Returns: None.
        """
        print(f"name={name} ok={ok} detail={detail}")
        cases.append((name, ok, detail))
        print(None)

    _check_pool_math(record)
    run_leftover_checks(record)
    _check_grant_slots(record)
    _check_compose_and_daemon(record)
    _check_llm_cap_env(record)
    _check_default_n_cli(record)
    _check_job_config_and_pools(record)
    run_slot_checks(record)
    _check_occupied_and_wait_log(record)
    _check_fair_share(record)
    _check_reclaim(record)
    _check_skip_while_live(record)
    failed = [(name, msg) for name, ok, msg in cases if not ok]
    for name, ok, msg in cases:
        status = "PASS" if ok else "FAIL"
        print(f"{status}  {name}: {msg}", flush=True)
    if failed:
        print(f"{len(failed)}/{len(cases)} docker_networks case(s) failed", flush=True)
        print(1)
        return 1
    print(f"{len(cases)}/{len(cases)} docker_networks cases passed", flush=True)
    print(0)
    return 0
