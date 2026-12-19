"""Self-test groups for judge schemas, rate-limit classification and the rewardkit command."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from .ratelimit import JUDGE_CLI_FAILURES, looks_like_judge_rate_limit
from .rewardkit import rewardkit_command
from .scores import reasoning_first_schema, response_schema
from .workspace import criteria_block

Check = Callable[[str, bool, str], None]

def run_criteria_checks(check: Check, criteria: list) -> None:
    """Run response-schema, criteria-block and rate-limit classification checks.

    Parameters: check - case-recording callback; criteria - judge criteria list

    Returns: None.
    """
    print(f"check={check.__name__} criteria={criteria}")
    schema = response_schema(criteria)
    check(
        "single_schema",
        schema.get("required") == ["single_responsibility"],
        "named yes/no schema even for one criterion",
    )
    check(
        "reasoning_precedes_score",
        list(schema["properties"]["single_responsibility"]["properties"])
        == ["reasoning", "score"],
        "constrained output presents the explanation before the verdict",
    )
    block = criteria_block(criteria)
    check(
        "reasoning_first_example",
        block.index('"reasoning"') < block.index('"score"'),
        "the prompt example matches explanation-first schema order",
    )
    check(
        "rewardkit_flat_example",
        '"single_responsibility": {' not in criteria_block(criteria, flat_single=True),
        "a single rewardkit criterion uses its existing flat response shape",
    )
    check("criteria_token", '"yes" or "no"' in block, "prompt lists yes/no scores")
    check(
        "ratelimit_ignores_generic_cli_error",
        not looks_like_judge_rate_limit(
            "CalledProcessError: Agent CLI 'claude' exited with code 1: "
            '{"is_error":true,"duration_api_ms":0}'
        ),
        "generic is_error plus exit 1 does not establish provider quota",
    )
    check(
        "ratelimit_ignores_rewardkit_crash",
        not looks_like_judge_rate_limit(
            "subprocess.CalledProcessError: Command '['uvx', '--from', "
            "'harbor-rewardkit@0.1.7', 'rewardkit', '--judge', 'codex']' "
            "returned non-zero exit status 1."
        ),
        "a rewardkit crash without quota evidence is infrastructure",
    )
    check(
        "ratelimit_ignores_scored_no",
        not looks_like_judge_rate_limit("Judge srp: raw=no reasoning=too many helpers"),
        "a scored no is not a rate-limit",
    )
    check(
        "ratelimit_ignores_uvx_warmup_timeout",
        not looks_like_judge_rate_limit(
            "subprocess.TimeoutExpired: Command '['uvx', '--from', "
            "'harbor-rewardkit@0.1.7', 'rewardkit', '--help']' "
            "timed out after 180 seconds"
        ),
        "a warmup timeout is infrastructure, not provider quota or a scored no",
    )
    check(
        "timeout_expired_is_cli_failure",
        subprocess.TimeoutExpired in JUDGE_CLI_FAILURES,
        "TimeoutExpired is caught as a judge CLI skip (it is not TimeoutError)",
    )
    print(None)


def run_rewardkit_command_checks(check: Check) -> None:
    """Run rewardkit command resolution checks.

    Parameters: check - case-recording callback

    Returns: None.
    """
    print(f"check={check.__name__}")
    with tempfile.TemporaryDirectory() as tmp:
        fake_bin = Path(tmp) / "rewardkit"
        fake_bin.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        fake_bin.chmod(0o755)
        saved_path = os.environ.get("PATH", "")
        os.environ["PATH"] = f"{tmp}{os.pathsep}{saved_path}"
        try:
            cmd = rewardkit_command()
            check(
                "rewardkit_prefers_preinstalled_binary",
                cmd == [str(fake_bin)],
                "preinstalled rewardkit on PATH skips uvx --from",
            )
        finally:
            os.environ["PATH"] = saved_path
    with tempfile.TemporaryDirectory() as tmp:
        saved_path = os.environ.get("PATH", "")
        os.environ["PATH"] = tmp
        try:
            cmd = rewardkit_command()
            check(
                "rewardkit_falls_back_to_uvx",
                cmd[:3] == ["uvx", "--from", "harbor-rewardkit@0.1.7"],
                "uvx --from remains the fallback when rewardkit is absent",
            )
        finally:
            os.environ["PATH"] = saved_path
    print(None)


def run_backend_schema_checks(check: Check) -> dict:
    """Run the reasoning-first backend schema immutability check.

    Parameters: check - case-recording callback

    Returns: the backend schema fixture.
    """
    print(f"check={check.__name__}")
    backend_schema = {
        "type": "object",
        "properties": {
            "score": {"type": "string", "enum": ["yes", "no"]},
            "reasoning": {"type": "string"},
        },
        "required": ["score", "reasoning"],
        "additionalProperties": False,
    }
    reordered = reasoning_first_schema(backend_schema)
    check(
        "backend_schema_keeps_contract",
        reordered == backend_schema
        and list(reordered["properties"]) == ["reasoning", "score"]
        and list(backend_schema["properties"]) == ["score", "reasoning"],
        "the backend schema keeps types and required fields without mutating input",
    )
    result = backend_schema
    print(result)
    return result


