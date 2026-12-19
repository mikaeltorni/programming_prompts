"""Compatibility API and CLI for Harbor harness metadata.

The registry, normalization, and mount concerns live in sibling modules. This
shim remains executable by path and keeps historical imports working.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from harbor_agents.codex_account import harbor_codex_auth_env
from harbor_agents.harness_mounts import _mount_dict, mounts_json
from harbor_agents.harness_normalize import (
    _normalize_one_harness,
    _parse_csv_tokens,
    normalize_eval_agents,
    normalize_harness,
    resolve_eval_efforts,
    resolve_eval_models,
    zip_eval_overrides,
)
from harbor_agents.harness_registry import (
    GROUPS,
    HARNESSES,
    REASONING_EFFORTS,
    BindMount,
    HarnessSpec,
    OauthKind,
    choices_help,
    eval_backend,
    identify_harness,
    is_secret_env_key,
    load_cli_version,
    require_harness,
    resolve_network_mode,
    task_paths_from_config,
    tokens_allowed,
)


def _check_eval_agents(check) -> None:
    """Run evalAgent normalization checks.

    Parameters: check - case-recording callback.

    Returns: None.
    """
    print(f"check={check}", file=sys.stderr)
    check(
        "eval_inherit_empty",
        normalize_eval_agents("") == (),
        "empty evalAgent inherits coding harness",
    )
    check(
        "eval_csv_order",
        normalize_eval_agents("cc,codex,grok") == ("cc", "codex", "grok"),
        "comma list keeps order and aliases",
    )
    check(
        "eval_all_group",
        normalize_eval_agents("all") == ("codex", "cc", "grok"),
        "evalAgent=all expands like harness=all",
    )
    check(
        "eval_alias_claude",
        normalize_eval_agents("claude-code") == ("cc",),
        "claude-code alias maps to cc",
    )
    print(None, file=sys.stderr)


def _check_eval_models_efforts(check) -> None:
    """Run eval model, effort and rejection checks.

    Parameters: check - case-recording callback.

    Returns: None.
    """
    print(f"check={check}", file=sys.stderr)
    models = resolve_eval_models(("cc", "codex"), "")
    check(
        "eval_model_defaults",
        models == ("claude-opus-5", "gpt-6-luna"),
        f"defaults={models}",
    )
    models_one = resolve_eval_models(("cc", "codex"), "claude-opus-5")
    check(
        "eval_model_broadcast",
        models_one == ("claude-opus-5", "claude-opus-5"),
        "one model applies to every eval agent",
    )
    efforts = resolve_eval_efforts(("codex", "cc"), "low,high")
    check(
        "eval_effort_zip",
        efforts == ("low", "high"),
        f"efforts={efforts}",
    )
    unknown_ok = False
    try:
        normalize_eval_agents("not-a-harness")
    except ValueError:
        unknown_ok = True
    check("eval_unknown_rejected", unknown_ok, "unknown evalAgent token errors")
    effort_bad = False
    try:
        resolve_eval_efforts(("codex",), "extreme")
    except ValueError:
        effort_bad = True
    check("eval_effort_rejected", effort_bad, "invalid reasoning effort errors")
    length_bad = False
    try:
        resolve_eval_models(("cc", "codex"), "a,b,c")
    except ValueError:
        length_bad = True
    check(
        "eval_model_length",
        length_bad,
        "model list length must match evalAgent",
    )
    check(
        "eval_backend_cc",
        eval_backend("cc") == "claude-code",
        "cc eval backend is claude-code",
    )
    check(
        "eval_backend_grok",
        eval_backend("grok") == "grok",
        "grok eval backend is the CLI helper",
    )
    print(None, file=sys.stderr)


def _check_mounts(check) -> None:
    """Run credential mount checks.

    Parameters: check - case-recording callback.

    Returns: None.
    """
    print(f"check={check}", file=sys.stderr)
    payload = json.loads(
        mounts_json("cc", "grok", home=Path("/tmp/missing-home"), network_mode="private")
    )
    targets = [item["target"] for item in payload]
    check(
        "mounts_union",
        "/root/.codex/auth.json" in targets
        and "/root/.claude/.credentials.json" in targets
        and "/root/.grok/auth.json" not in targets,
        f"targets={targets}",
    )
    # Public-network trials must not receive credential bind-mounts; the
    # non-secret model catalogue mount is still allowed.
    public_payload = json.loads(
        mounts_json("cc", "grok", home=Path("/tmp/missing-home"), network_mode="public")
    )
    public_targets = [item["target"] for item in public_payload]
    check(
        "mounts_public_strips_credentials",
        "/root/.codex/auth.json" not in public_targets
        and "/root/.claude/.credentials.json" not in public_targets
        and "/root/.grok/auth.json" not in public_targets,
        f"targets={public_targets}",
    )
    check(
        "secret_env_keys",
        is_secret_env_key("CLAUDE_CODE_OAUTH_TOKEN")
        and is_secret_env_key("XAI_API_KEY")
        and is_secret_env_key("CODEX_AUTH_JSON_PATH")
        and is_secret_env_key("SOME_NEW_API_KEY")
        and not is_secret_env_key("EVAL_AGENTS")
        and not is_secret_env_key("CODEX_FORCE_AUTH_JSON"),
        "credential env keys are recognized, plain eval vars are not",
    )
    check(
        "tokens_allowed_modes",
        tokens_allowed("none")
        and tokens_allowed("private")
        and not tokens_allowed("public")
        and not tokens_allowed(""),
        "tokens only flow to none/private network modes",
    )
    print(None, file=sys.stderr)


def _check_task_fixtures(check, root: Path) -> None:
    """Run task-path and network-mode fixture checks.

    Parameters: check - case-recording callback; root - fixture root directory.

    Returns: None.
    """
    print(f"check={check} root={root}", file=sys.stderr)
    task_public = root / "t-public"
    task_none = root / "t-none"
    task_mixed = root / "t-mixed"
    for task, mode in (
        (task_public, "public"),
        (task_none, "none"),
        (task_mixed, "private"),
    ):
        task.mkdir()
        (task / "task.toml").write_text(
            f'[environment]\nnetwork_mode = "{mode}"\n', encoding="utf-8"
        )
    check(
        "network_mode_public_wins",
        resolve_network_mode((str(task_public), str(task_none))) == "public",
        "any public task makes the job public",
    )
    check(
        "network_mode_none",
        resolve_network_mode((str(task_none),)) == "none",
        "all-none job resolves to none",
    )
    check(
        "network_mode_mixed_restricted",
        resolve_network_mode((str(task_none), str(task_mixed))) == "private",
        "none+private mix resolves to private (tokens allowed)",
    )
    check(
        "network_mode_fail_closed",
        resolve_network_mode(()) == "public"
        and resolve_network_mode((str(root / "missing"),)) == "public",
        "no tasks or unreadable task fail closed to public",
    )
    broken = root / "t-broken"
    broken.mkdir()
    (broken / "task.toml").write_text(
        '[environment]\nnetwork_mode = "bogus"\n', encoding="utf-8"
    )
    check(
        "network_mode_invalid_is_public",
        resolve_network_mode((str(broken),)) == "public",
        "invalid mode fails closed to public",
    )
    config = root / "harbor.job.yaml"
    config.write_text(
        "tasks:\n"
        f"  - path: {task_public}\n"
        f"  - path: {task_none}\n",
        encoding="utf-8",
    )
    paths = task_paths_from_config(str(config))
    check(
        "task_paths_from_config",
        paths == [task_public, task_none]
        and resolve_network_mode(tuple(str(p) for p in paths)) == "public",
        f"paths={paths}",
    )
    print(None, file=sys.stderr)


def _check_cred_mounts(check, root: Path) -> None:
    """Run credential mount stripping fixture checks.

    Parameters: check - case-recording callback; root - fixture root directory.

    Returns: None.
    """
    print(f"check={check} root={root}", file=sys.stderr)
    cred_home = root / "home"
    (cred_home / ".codex").mkdir(parents=True)
    (cred_home / ".codex" / "auth.json").write_text("{}", encoding="utf-8")
    (cred_home / ".codex" / "models_cache.json").write_text("{}", encoding="utf-8")
    (cred_home / ".claude").mkdir()
    (cred_home / ".claude" / ".credentials.json").write_text("{}", encoding="utf-8")
    (cred_home / ".grok").mkdir()
    (cred_home / ".grok" / "auth.json").write_text("{}", encoding="utf-8")
    stripped = json.loads(
        mounts_json("cc", "grok", home=cred_home, network_mode="public")
    )
    stripped_targets = [item["target"] for item in stripped]
    check(
        "mounts_public_strips_all_credentials",
        stripped_targets == ["/root/.codex/models_cache.json"],
        f"targets={stripped_targets}",
    )
    kept = json.loads(
        mounts_json("cc", "grok", home=cred_home, network_mode="none")
    )
    kept_targets = [item["target"] for item in kept]
    check(
        "mounts_none_keeps_credentials",
        "/root/.codex/auth.json" in kept_targets
        and "/root/.claude/.credentials.json" in kept_targets
        and "/root/.grok/auth.json" in kept_targets,
        f"targets={kept_targets}",
    )
    print(None, file=sys.stderr)


def _run_task_fixtures(check) -> None:
    """Run the task fixture checks against one temporary root.

    Parameters: check - case-recording callback.

    Returns: None.
    """
    print(f"check={check.__name__}", file=sys.stderr)
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _check_task_fixtures(check, root)
        _check_cred_mounts(check, root)
    print(None, file=sys.stderr)


def _check_tracker_env(check) -> None:
    """Run the tracker state dir environment checks.

    Parameters: check - case-recording callback.

    Returns: None.
    """
    print(f"check={check}", file=sys.stderr)
    import os
    import tempfile
    previous = os.environ.get("CODEX_AGENT_TRACKER_STATE_DIR")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "tracker"
            extra = Path(tmp) / "home" / ".codex-account-2"
            extra.mkdir(parents=True)
            (extra / "auth.json").write_text("{}", encoding="utf-8")
            state.mkdir(parents=True)
            (state / "codex-instances.json").write_text(
                json.dumps(
                    {
                        "selected": 2,
                        "instances": [
                            {"id": 1, "home": str(Path(tmp) / "home" / ".codex")},
                            {"id": 2, "home": str(extra)},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            os.environ["CODEX_AGENT_TRACKER_STATE_DIR"] = str(state)
            (extra / "models_cache.json").write_text('{"models": []}')
            serialized = json.loads(
                mounts_json("codex", home=extra.parent, network_mode="private")
            )
            catalog_mount = next((item for item in serialized
                                  if item["target"] == "/root/.codex/models_cache.json"), None)
            check("codex_catalogue_selected_account", catalog_mount is not None
                  and catalog_mount["source"] == str(extra / "models_cache.json")
                  and catalog_mount["read_only"] is True,
                  "model metadata follows the selected auth account and stays read-only")
            env_lines = static_env_lines("codex")
            joined = "\n".join(env_lines)
            check(
                "codex_static_env_uses_selected_auth_path",
                any(
                    line.startswith("CODEX_AUTH_JSON_PATH=")
                    and line.endswith(str(extra / "auth.json"))
                    for line in env_lines
                ),
                joined,
            )
    finally:
        if previous is None:
            os.environ.pop("CODEX_AGENT_TRACKER_STATE_DIR", None)
        else:
            os.environ["CODEX_AGENT_TRACKER_STATE_DIR"] = previous
    print(None, file=sys.stderr)


def _self_test() -> int:
    """Run the harness spec fixture checks.

    Parameters: None.

    Returns: Zero when all checks pass, otherwise one.
    """
    print("parameters=none", file=sys.stderr)
    import os
    import tempfile

    cases: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        """Record and print one self-test case.

        Parameters: name - case name; ok - whether it passed; detail - expected behavior.

        Returns: None.
        """
        print(f"name={name} ok={ok} detail={detail}", file=sys.stderr)
        cases.append((name, ok, detail))
        status = "PASS" if ok else "FAIL"
        print(f"{status}  {name}: {detail}", file=sys.stderr)
        print(None, file=sys.stderr)

    _check_eval_agents(check)
    _check_eval_models_efforts(check)
    _check_mounts(check)
    _run_task_fixtures(check)
    _check_tracker_env(check)
    failed = [name for name, ok, _ in cases if not ok]
    if failed:
        print(
            f"{len(failed)}/{len(cases)} harness_spec self-test(s) failed",
            file=sys.stderr,
        )
        print(1, file=sys.stderr)
        return 1
    print(
        f"{len(cases)}/{len(cases)} harness_spec self-tests passed",
        file=sys.stderr,
    )
    print(0, file=sys.stderr)
    return 0


def static_env_lines(name: str) -> tuple[str, ...]:
    """Return ``--ae`` env pairs for one harness, including ACC Codex auth.

    Parameters: name - canonical harness id.

    Returns: Env lines. Codex (and any harness that sets
        ``CODEX_FORCE_AUTH_JSON``) also gets ``CODEX_AUTH_JSON_PATH`` pointing
        at the last ``caN`` login. Harbor otherwise copies host
        ``~/.codex/auth.json`` and ignores the Docker bind mount.
    """
    spec = require_harness(name)
    lines = list(spec.static_env)
    if any(line.startswith("CODEX_FORCE_AUTH_JSON=") for line in lines):
        lines = [
            line
            for line in lines
            if not line.startswith("CODEX_FORCE_AUTH_JSON=")
            and not line.startswith("CODEX_AUTH_JSON_PATH=")
        ]
        lines.extend(harbor_codex_auth_env())
    return tuple(lines)


def _cli_list_command(cmd: str, argv: list[str]) -> int | None:
    """Handle the list-style CLI subcommands.

    Parameters: cmd - CLI subcommand; argv - CLI argument vector.

    Returns: zero when handled, or None when the command is not a list command.
    """
    print(f"cmd={cmd} argv={argv}", file=sys.stderr)
    if cmd == "normalize":
        raw = argv[2] if len(argv) > 2 else ""
        print("\n".join(normalize_harness(raw)))
        return 0
    if cmd == "eval-agents":
        raw = argv[2] if len(argv) > 2 else ""
        agents = normalize_eval_agents(raw)
        if agents:
            print("\n".join(agents))
        return 0
    if cmd == "eval-models":
        agents = tuple(argv[2].split(",")) if len(argv) > 2 and argv[2] else ()
        raw = argv[3] if len(argv) > 3 else ""
        print(",".join(resolve_eval_models(agents, raw)), end="")
        return 0
    if cmd == "eval-efforts":
        agents = tuple(argv[2].split(",")) if len(argv) > 2 and argv[2] else ()
        raw = argv[3] if len(argv) > 3 else ""
        print(",".join(resolve_eval_efforts(agents, raw)), end="")
        return 0
    if cmd == "task-paths":
        if len(argv) < 3:
            raise ValueError("task-paths requires a Harbor job config path")
        for task_path in task_paths_from_config(argv[2]):
            print(task_path)
        return 0
    if cmd == "network-mode":
        print(resolve_network_mode(tuple(argv[2:])), end="")
        return 0
    print(None, file=sys.stderr)
    return None


def _cli_harness_command(cmd: str, argv: list[str]) -> int:
    """Handle the per-harness field CLI subcommands.

    Parameters: cmd - CLI subcommand; argv - CLI argument vector.

    Returns: Process exit code.
    """
    print(f"cmd={cmd} argv={argv}", file=sys.stderr)
    if len(argv) < 3:
        raise ValueError(f"{cmd} requires a harness id")
    name = argv[2]
    spec = require_harness(name)
    if cmd == "field":
        field_name = argv[3]
        value = getattr(spec, field_name)
        if isinstance(value, tuple):
            print("\n".join(str(item) for item in value), end="")
        else:
            print(value, end="")
        return 0
    if cmd == "version":
        print(load_cli_version(name), end="")
        return 0
    if cmd == "mounts":
        rest = argv[3:]
        mode: str | None = None
        if rest and rest[0] == "--network-mode":
            if len(rest) < 2:
                raise ValueError("mounts --network-mode requires a value")
            mode = rest[1]
            rest = rest[2:]
        print(mounts_json(name, *rest, network_mode=mode), end="")
        return 0
    if cmd == "oauth":
        print(spec.oauth, end="")
        return 0
    if cmd == "static-env":
        lines = static_env_lines(name)
        if lines:
            print("\n".join(lines))
        return 0
    print(f"unknown command {cmd!r}", file=sys.stderr)
    return 2


def _cli(argv: list[str]) -> int:
    """Dispatch the compatibility CLI used by the bash runner.

    Parameters: argv - command-line argument vector.

    Returns: Process exit code.
    """
    print(f"argv={argv}", file=sys.stderr)
    usage = (
        "usage: harness_spec.py normalize|eval-agents|eval-models|"
        "eval-efforts|field|version|mounts|oauth|static-env|"
        "task-paths|network-mode|choices|self-test"
    )
    if len(argv) < 2:
        print(usage, file=sys.stderr)
        print(2, file=sys.stderr)
        return 2
    cmd = argv[1]
    try:
        if cmd == "choices":
            print(choices_help(), end="")
            print(0, file=sys.stderr)
            return 0
        if cmd == "self-test":
            result = _self_test()
            print(result, file=sys.stderr)
            return result
        handled = _cli_list_command(cmd, argv)
        if handled is not None:
            print(handled, file=sys.stderr)
            return handled
        result = _cli_harness_command(cmd, argv)
        print(result, file=sys.stderr)
        return result
    except KeyError:
        unknown = argv[2] if len(argv) > 2 else ""
        print(f"Internal error: unknown harness '{unknown}'", file=sys.stderr)
        print(1, file=sys.stderr)
        return 1
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        print(1, file=sys.stderr)
        return 1



if __name__ == "__main__":
    raise SystemExit(_cli(sys.argv))
