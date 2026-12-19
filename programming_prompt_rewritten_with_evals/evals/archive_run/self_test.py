"""Exercise archive layout and results-index behavior.

The fixture builders and check groups live in the focused ``self_test_*``
sibling modules; this facade keeps the original public names and runs every
group in its original order.
"""

from __future__ import annotations

from typing import Callable

from .self_test_fixtures import _git, _write_results_fixture
from .self_test_projects import _check_projects
from .self_test_results import run_results_checks

Record = Callable[[str, bool, str], None]


def _check_results(record: Record) -> None:
    """Run results-index fixture checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    run_results_checks(record)
    print(None)


def _self_test() -> int:
    """Run all archive fixture checks.

    Parameters: none.

    Returns: zero when all existing cases pass, otherwise one.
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

    _check_projects(record)
    _check_results(record)
    failed = [(name, msg) for name, ok, msg in cases if not ok]
    for name, ok, msg in cases:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {msg}", flush=True)
    if failed:
        print(f"{len(failed)}/{len(cases)} archive layout case(s) failed", flush=True)
        print(1)
        return 1
    print(f"{len(cases)}/{len(cases)} archive layout cases passed", flush=True)
    print(0)
    return 0
