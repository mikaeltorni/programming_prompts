"""Exercise LLM judge parsing, pinning, and retry behavior.

The check groups live in the focused ``self_test_*`` sibling modules; this
facade keeps the public :func:`run_self_test` entrypoint and runs every group
in its original order.
"""

from __future__ import annotations

from .self_test_homes import run_home_checks
from .self_test_judge_prompts import run_judge_prompt_checks
from .self_test_native import run_native_checks
from .self_test_parsing import run_parsing_checks
from .self_test_schema import (
    run_backend_schema_checks,
    run_criteria_checks,
    run_rewardkit_command_checks,
)
from .self_test_transport import run_transport_checks
from .self_test_wrapper import run_wrapper_checks
from .self_test_workspace import run_workspace_checks


def run_self_test() -> int:
    """Run fixture-only LLM judge checks without launching agents.

    Parameters: none.

    Returns: zero when every check passes, otherwise one.
    """
    print("parameters=none")
    cases: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        """Record and print one self-test result.

        Parameters: name - check name; ok - whether it passed; detail - expected behavior.

        Returns: None.
        """
        print(f"name={name} ok={ok} detail={detail}")
        cases.append((name, ok, detail))
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}", flush=True)
        print(None)

    criteria = [{"name": "single_responsibility", "description": "SRP helpers"}]
    run_criteria_checks(check, criteria)
    run_rewardkit_command_checks(check)
    run_home_checks(check)
    backend_schema = run_backend_schema_checks(check)
    run_wrapper_checks(check, backend_schema)
    run_judge_prompt_checks(check)
    commenting, rk_rows = run_parsing_checks(check, criteria)
    run_native_checks(check)
    run_workspace_checks(check, criteria, commenting, rk_rows)
    run_transport_checks(check)
    failed = [name for name, ok, _ in cases if not ok]
    if failed:
        print(f"{len(failed)}/{len(cases)} llm-judge self-test(s) failed", flush=True)
        print(1)
        return 1
    print(f"{len(cases)}/{len(cases)} llm-judge self-tests passed", flush=True)
    print(0)
    return 0
