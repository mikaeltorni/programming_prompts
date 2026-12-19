"""Sandbox self-test for the codex_account registry reader.

The checks never touch the operator's login; they run against temporary
homes and the fake ``codex`` CLI below. The public :func:`codex_account.self_test`
facade calls :func:`run_self_test`.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

from harbor_agents.codex_account import (
    INSTANCE_ENV,
    NATIVE_CODEX_ENV,
    REGISTRY_NAME,
    codex_block_reason,
    harbor_codex_auth_env,
    native_codex_env,
    preflight_codex_account,
    read_codex_account_status,
    selected_codex_auth,
    selected_codex_auth_parts,
    selected_codex_home,
    selected_instance_id,
)

from typing import Callable

# Stand-in for the ``codex`` CLI used by :func:`self_test`. It mimics the ACC
# wrapper's fork in the road: without the in-place markers it "dispatches" (the
# real wrapper opens a tmux session window and never answers), and with them it
# behaves like ``codex app-server --stdio`` on the inherited pipes.
FAKE_CODEX_CLI = """#!/usr/bin/env python3
import json
import os
import sys

if os.environ.get("AGENT_COMMAND_CENTER_RAW_LAUNCH") != "1":
    with open(os.environ["FAKE_CODEX_DISPATCH_MARKER"], "w") as handle:
        handle.write("dispatched to an ACC session window")
    sys.exit(0)

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    message = json.loads(line)
    request_id = message.get("id")
    if request_id == 1:
        reply = {"id": 1, "result": {}}
    elif request_id == 2:
        reply = {"id": 2, "result": {"rateLimits": {"primary": {"usedPercent": 3}}}}
    else:
        continue
    sys.stdout.write(json.dumps(reply) + "\\n")
    sys.stdout.flush()
"""

Check = Callable[[str, bool, str], None]

def _check_registry(check, root: Path, state: Path, extra: Path) -> dict:
    """Run the initial registry and auth env checks.

    Parameters: check - case-recording callback; root - fixture home root; state - fixture tracker state dir; extra - fixture second account dir.

    Returns: the registry payload fixture.
    """
    print(f"check={check} root={root} state={state} extra={extra}", file=sys.stderr)
    check(
        "missing_registry_defaults",
        selected_codex_home(root) == root / ".codex",
        str(selected_codex_home(root)),
    )
    state.mkdir(parents=True)
    payload = {
        "version": 1,
        "selected": 2,
        "instances": [
            {"id": 1, "home": str(root / ".codex")},
            {"id": 2, "home": str(extra), "label": "main"},
        ],
    }
    (state / REGISTRY_NAME).write_text(json.dumps(payload), encoding="utf-8")
    check(
        "selected_home_is_instance_two",
        selected_codex_home(root) == extra,
        str(selected_codex_home(root)),
    )
    check(
        "selected_instance_id_is_two",
        selected_instance_id(root) == 2,
        str(selected_instance_id(root)),
    )
    check(
        "selected_auth_is_instance_two",
        selected_codex_auth(root) == extra / "auth.json",
        str(selected_codex_auth(root)),
    )
    check(
        "mount_parts_use_account_home",
        selected_codex_auth_parts(root) == (".codex-account-2", "auth.json"),
        str(selected_codex_auth_parts(root)),
    )
    env_pairs = harbor_codex_auth_env(root)
    check(
        "harbor_env_points_at_instance_two",
        any(pair.endswith(str(extra / "auth.json")) for pair in env_pairs),
        str(env_pairs),
    )

    result = payload
    print(result, file=sys.stderr)
    return result



def _check_instance_override(check, root: Path, state: Path, extra: Path, payload: dict) -> None:
    """Run the ACC_CODEX_INSTANCE override checks.

    Parameters: check - case-recording callback; root - fixture home root; state - fixture tracker state dir; extra - fixture second account dir; payload - registry payload fixture.

    Returns: None.
    """
    print(f"check={check} root={root} state={state} extra={extra} payload={payload}", file=sys.stderr)
    # ACC_CODEX_INSTANCE must override the persisted selection the
    # same way Agent Command Center's resolve_selected_instance does.
    payload["selected"] = 1
    (state / REGISTRY_NAME).write_text(json.dumps(payload), encoding="utf-8")
    check(
        "registry_selection_is_one_without_env",
        selected_instance_id(root) == 1,
        str(selected_instance_id(root)),
    )
    os.environ[INSTANCE_ENV] = "2"
    check(
        "env_override_wins_over_registry",
        selected_instance_id(root) == 2,
        str(selected_instance_id(root)),
    )
    check(
        "env_override_moves_auth_to_instance_two",
        selected_codex_auth(root) == extra / "auth.json",
        str(selected_codex_auth(root)),
    )
    check(
        "env_override_moves_harbor_env",
        any(
            pair.endswith(str(extra / "auth.json"))
            for pair in harbor_codex_auth_env(root)
        ),
        str(harbor_codex_auth_env(root)),
    )
    os.environ[INSTANCE_ENV] = "9"
    unknown_rejected = False
    try:
        selected_instance_id(root)
    except ValueError:
        unknown_rejected = True
    check(
        "unknown_env_instance_raises",
        unknown_rejected,
        "ValueError raised" if unknown_rejected else "no error raised",
    )
    os.environ[INSTANCE_ENV] = "not-an-id"
    garbage_rejected = False
    try:
        selected_instance_id(root)
    except ValueError:
        garbage_rejected = True
    check(
        "non_numeric_env_instance_raises",
        garbage_rejected,
        "ValueError raised" if garbage_rejected else "no error raised",
    )
    os.environ.pop(INSTANCE_ENV, None)
    check(
        "clearing_env_restores_registry_selection",
        selected_instance_id(root) == 1,
        str(selected_instance_id(root)),
    )

    print(None, file=sys.stderr)



def _check_rate_limit_reasons(check) -> None:
    """Run the codex_block_reason quota checks.

    Parameters: check - case-recording callback.

    Returns: None.
    """
    print(f"check={check}", file=sys.stderr)
    healthy_limits = {
        "primary": {"usedPercent": 42},
        "secondary": {"usedPercent": 17},
        "spendControlReached": False,
        "rateLimitReachedType": None,
    }
    check(
        "healthy_rate_limits_are_usable",
        codex_block_reason(healthy_limits) is None,
        str(codex_block_reason(healthy_limits)),
    )
    depleted_limits = {
        **healthy_limits,
        "rateLimitReachedType": "workspace_member_credits_depleted",
    }
    check(
        "workspace_credit_depletion_blocks",
        codex_block_reason(depleted_limits)
        == "workspace_member_credits_depleted",
        str(codex_block_reason(depleted_limits)),
    )
    exhausted_window = {
        **healthy_limits,
        "primary": {"usedPercent": 100},
    }
    check(
        "exhausted_primary_window_blocks",
        codex_block_reason(exhausted_window)
        == "primary usage window is 100% used",
        str(codex_block_reason(exhausted_window)),
    )
    spend_control = {
        **healthy_limits,
        "spendControlReached": True,
    }
    check(
        "spend_control_blocks",
        codex_block_reason(spend_control) == "spend control reached",
        str(codex_block_reason(spend_control)),
    )

    print(None, file=sys.stderr)



def _check_native_preflight(check, root: Path, tmp: str) -> None:
    """Run the native env marker and fake-CLI preflight checks.

    Parameters: check - case-recording callback; root - fixture home root; tmp - temporary fixture directory.

    Returns: None.
    """
    print(f"check={check} root={root} tmp={tmp}", file=sys.stderr)
    # Regression: an ACC-wrapped ``codex`` must not re-dispatch the
    # preflight probe into a tmux session window. The fake CLI records
    # a dispatch when the in-place markers are absent and otherwise
    # answers the two JSON-RPC requests on its pipes.
    markers_seen = dict(native_codex_env({"PATH": "/usr/bin"}))
    check(
        "native_env_sets_in_place_markers",
        all(
            markers_seen.get(key) == value
            for key, value in NATIVE_CODEX_ENV.items()
        )
        and markers_seen.get("PATH") == "/usr/bin",
        str(sorted(markers_seen)),
    )
    base_env = {"PATH": "/usr/bin"}
    native_codex_env(base_env)
    check(
        "native_env_does_not_mutate_input",
        base_env == {"PATH": "/usr/bin"},
        str(base_env),
    )

    marker = Path(tmp) / "acc-dispatch.txt"
    fake_codex = Path(tmp) / "fake-codex"
    fake_codex.write_text(FAKE_CODEX_CLI, encoding="utf-8")
    fake_codex.chmod(0o755)
    previous_bin = os.environ.get("CODEX_BIN")
    os.environ["CODEX_BIN"] = str(fake_codex)
    os.environ["FAKE_CODEX_DISPATCH_MARKER"] = str(marker)
    try:
        status = read_codex_account_status(root, timeout=10.0)
    except (OSError, RuntimeError, TimeoutError) as exc:
        status = {"error": str(exc)}
    finally:
        os.environ.pop("FAKE_CODEX_DISPATCH_MARKER", None)
        if previous_bin is None:
            os.environ.pop("CODEX_BIN", None)
        else:
            os.environ["CODEX_BIN"] = previous_bin
    check(
        "probe_runs_without_acc_session_window",
        not marker.exists(),
        "dispatched to ACC" if marker.exists() else "ran in place",
    )
    check(
        "probe_reads_rate_limits_over_pipes",
        isinstance(status.get("rateLimits"), dict),
        str(status),
    )
    print(None, file=sys.stderr)



def run_self_test() -> int:
    """Run sandbox checks for the ACC instance registry reader.

    Parameters: None.

    Returns: 0 when every check passes, 1 otherwise.
    """
    print("parameters=none", file=sys.stderr)
    cases: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        """Record one self-test case.

        Parameters: name - case name; ok - whether it passed; detail - expected behavior.

        Returns: None.
        """
        print(f"name={name} ok={ok} detail={detail}", file=sys.stderr)
        cases.append((name, ok, detail))
        print(None, file=sys.stderr)

    previous = os.environ.get("CODEX_AGENT_TRACKER_STATE_DIR")
    # The self-test is often run from a ``ca2`` shell, which exports
    # ACC_CODEX_INSTANCE. Clear it so the registry-selection checks below
    # assert on the registry, not on the operator's ambient account.
    previous_instance = os.environ.pop(INSTANCE_ENV, None)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "home"
            root.mkdir()
            state = root / ".local" / "state" / "codex-agent-tracker"
            extra = root / ".codex-account-2"
            extra.mkdir(parents=True)
            os.environ["CODEX_AGENT_TRACKER_STATE_DIR"] = str(state)
            payload = _check_registry(check, root, state, extra)
            _check_instance_override(check, root, state, extra, payload)
            _check_rate_limit_reasons(check)
            _check_native_preflight(check, root, tmp)
    finally:
        if previous is None:
            os.environ.pop("CODEX_AGENT_TRACKER_STATE_DIR", None)
        else:
            os.environ["CODEX_AGENT_TRACKER_STATE_DIR"] = previous
        if previous_instance is None:
            os.environ.pop(INSTANCE_ENV, None)
        else:
            os.environ[INSTANCE_ENV] = previous_instance

    failed = [name for name, ok, _ in cases if not ok]
    for name, ok, detail in cases:
        status = "ok" if ok else "FAIL"
        print(f"{status} {name}: {detail}", file=sys.stderr)
    if failed:
        print(f"{len(failed)}/{len(cases)} codex_account self-test(s) failed", file=sys.stderr)
        print(1, file=sys.stderr)
        return 1
    print(f"{len(cases)}/{len(cases)} codex_account self-tests passed", file=sys.stderr)
    print(0, file=sys.stderr)
    return 0
