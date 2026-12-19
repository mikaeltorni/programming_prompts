"""Docker mount serialization for Harbor coding-agent harnesses."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from harbor_agents.codex_account import selected_codex_auth_parts
from harbor_agents.harness_registry import (
    DEFAULT_NETWORK_MODE,
    BindMount,
    require_harness,
    tokens_allowed,
)
from harbor_agents.log import log


def _mount_dict(
    mount: BindMount, home: Path
) -> dict[str, str | bool] | None:
    """Build one Docker mount mapping.

    Parameters: mount - bind-mount metadata; home - host home directory.

    Returns: Mount mapping, or ``None`` when an optional source is absent.
    """
    source = home.joinpath(*mount.source_parts)
    if mount.optional and not source.is_file():
        return None
    return {
        "type": "bind",
        "source": str(source),
        "target": mount.target,
        "read_only": True,
    }


def _snapshot_catalog(source: Path, destination: Path) -> Path:
    """Freeze one run's metadata so native clients share identical model data.

    Parameters: source - selected account's existing cache; destination - run archive copy.
    Returns: existing or newly copied run snapshot path.
    """
    print(f"source={source} destination={destination}", file=sys.stderr)
    if not destination.is_file():
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=destination.parent) as temporary:
            shutil.copyfile(source, temporary.name)
            try:
                os.link(temporary.name, destination)
            except FileExistsError:
                pass
    print(destination, file=sys.stderr)
    return destination


def _resolve_mode(network_mode: str | None) -> tuple[str, bool]:
    """Resolve the effective network mode and its secret-mount permission.

    Parameters: network_mode - requested mode, or None for the default.

    Returns: the resolved mode and whether credential mounts are allowed.
    """
    print(f"network_mode={network_mode}", file=sys.stderr)
    mode = (
        network_mode
        if network_mode is not None
        else os.environ.get("HARNESS_NETWORK_MODE", DEFAULT_NETWORK_MODE)
    )
    allow_secrets = tokens_allowed(mode)
    if not allow_secrets:
        log(
            f"network_mode={mode}: stripping host LLM credential bind-mounts "
            "from trial containers (credentials only flow to network_mode "
            "none/private)"
        )
    result = (mode, allow_secrets)
    print(result, file=sys.stderr)
    return result


def _append_mount(
    mount: BindMount,
    home: Path,
    allow_secrets: bool,
    run_directory: Path | None,
    mounts: list[dict[str, str | bool]],
    seen_targets: set[str],
) -> None:
    """Append one available mount and freeze catalogue input once per run.

    Parameters: mount - converted mount specification; home - host home directory;
        allow_secrets - whether secret mounts may be emitted; run_directory - run
        archive directory for the catalogue snapshot; mounts - accumulated mount
        list; seen_targets - already-used mount targets.

    Returns: None.
    """
    print(
        f"mount={mount} home={home} allow_secrets={allow_secrets} "
        f"run_directory={run_directory}",
        file=sys.stderr,
    )
    if mount.secret and not allow_secrets:
        print(f"stripped secret mount target={mount.target}", file=sys.stderr)
        print(None, file=sys.stderr)
        return
    item = _mount_dict(mount, home)
    if item is None:
        print(None, file=sys.stderr)
        return
    target = str(item["target"])
    if target in seen_targets:
        print(None, file=sys.stderr)
        return
    if target == "/root/.codex/models_cache.json" and run_directory:
        item["source"] = str(_snapshot_catalog(
            Path(str(item["source"])), run_directory / "codex-model-catalog.json",
        ))
    seen_targets.add(target)
    mounts.append(item)
    print(None, file=sys.stderr)


def mounts_json(
    *names: str,
    home: Path | None = None,
    network_mode: str | None = None,
) -> str:
    """Serialize selected-account auth and optional catalogue mounts for harnesses.

    Parameters: names - canonical harness ids; home - optional host home;
        network_mode - effective task ``network_mode``. Defaults to the
        ``HARNESS_NETWORK_MODE`` env var, then to ``public`` (fail closed).
        Credential bind-mounts (auth.json, .credentials.json) are stripped
        unless the mode is ``none`` / ``private``.

    Returns: JSON array of bind mounts, deduplicated by target.
    """
    print(f"names={names} home={home} network_mode={network_mode}", file=sys.stderr)
    if not names:
        raise ValueError("mounts requires at least one harness id")
    _mode, allow_secrets = _resolve_mode(network_mode)
    home = home or Path.home()
    mounts: list[dict[str, str | bool]] = []
    seen_targets: set[str] = set()
    archive = os.environ.get("RUN_DIR")
    run_directory = Path(archive) if archive else None
    auth_parts = selected_codex_auth_parts(home)
    _append_mount(
        BindMount(
            source_parts=auth_parts,
            target="/root/.codex/auth.json",
            secret=True,
        ),
        home,
        allow_secrets,
        run_directory,
        mounts,
        seen_targets,
    )
    _append_mount(
        BindMount(
            source_parts=(*auth_parts[:-1], "models_cache.json"),
            target="/root/.codex/models_cache.json",
            optional=True,
        ),
        home,
        allow_secrets,
        run_directory,
        mounts,
        seen_targets,
    )
    for name in names:
        spec = require_harness(name)
        for extra in spec.extra_mounts:
            _append_mount(extra, home, allow_secrets, run_directory, mounts, seen_targets)
    result = json.dumps(mounts)
    print(result, file=sys.stderr)
    return result
