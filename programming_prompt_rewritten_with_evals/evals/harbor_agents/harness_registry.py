"""Registry and lookup helpers for Harbor coding-agent harnesses."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from harbor_agents.clean_skills import (
    load_claude_version,
    load_codex_version,
    load_grok_version,
)

OauthKind = Literal["none", "claude", "grok"]

# Network modes that may receive host LLM credentials. ``public`` trials get
# internet access, so tokens and credential bind-mounts are stripped there.
RESTRICTED_NETWORK_MODES: frozenset[str] = frozenset({"none", "private"})

# Mode assumed when a task's network_mode cannot be determined: deny tokens.
DEFAULT_NETWORK_MODE = "public"

# Env keys that carry host LLM credentials (never passed to public trials).
SECRET_ENV_KEYS: frozenset[str] = frozenset(
    {
        "CLAUDE_CODE_OAUTH_TOKEN",
        "XAI_API_KEY",
        "CODEX_AUTH_JSON_PATH",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
    }
)
_SECRET_ENV_SUFFIXES = ("_API_KEY", "_TOKEN", "_SECRET", "_PASSWORD")


@dataclass(frozen=True)
class BindMount:
    """A Docker bind mount relative to the host home directory."""

    source_parts: tuple[str, ...]
    target: str
    optional: bool = False
    # True when the mounted file carries host LLM credentials; credential
    # mounts are stripped from trials whose network_mode is public.
    secret: bool = False


def is_secret_env_key(key: str) -> bool:
    """Return True when an env var name carries a credential value.

    Parameters: key - env var name without the ``=value`` part.

    Returns: True for known credential keys and credential-looking suffixes.
    """
    return key in SECRET_ENV_KEYS or key.endswith(_SECRET_ENV_SUFFIXES)


def tokens_allowed(network_mode: str) -> bool:
    """Return True when host LLM credentials may flow to these trials.

    Parameters: network_mode - effective task ``network_mode`` value.

    Returns: True only for ``none`` / ``private``; ``public`` or unknown denies.
    """
    return network_mode.strip().lower() in RESTRICTED_NETWORK_MODES


def read_task_network_mode(task_dir: Path) -> str:
    """Read one task's ``network_mode`` from its ``task.toml``.

    Parameters: task_dir - Harbor task directory containing ``task.toml``.

    Returns: The declared mode, or ``public`` when missing/unreadable/invalid
        (unknown modes deny tokens — fail closed).
    """
    toml_path = Path(task_dir) / "task.toml"
    try:
        text = toml_path.read_text(encoding="utf-8")
    except OSError:
        return DEFAULT_NETWORK_MODE
    match = re.search(
        r'^\s*network_mode\s*=\s*"([^"]+)"', text, re.MULTILINE
    )
    if match is None:
        return DEFAULT_NETWORK_MODE
    mode = match.group(1).strip().lower()
    if mode not in ("public", "none", "private"):
        return DEFAULT_NETWORK_MODE
    return mode


def iter_task_dirs(paths: tuple[str, ...]) -> list[Path]:
    """Expand task dirs / task roots into individual task directories.

    Parameters: paths - task directories (with ``task.toml``) or roots whose
        children are task directories.

    Returns: Sorted task directories that contain a ``task.toml``.
    """
    found: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if (path / "task.toml").is_file():
            found.append(path)
            continue
        if path.is_dir():
            for child in sorted(path.iterdir()):
                if (child / "task.toml").is_file():
                    found.append(child)
    return found


def resolve_network_mode(paths: tuple[str, ...]) -> str:
    """Return the effective network mode for a set of tasks.

    Parameters: paths - task directories or task roots.

    Returns: ``public`` when any task is public or unreadable (tokens are
        then stripped); otherwise the shared restricted mode, or ``private``
        when restricted tasks mix ``none`` and ``private``. No tasks at all
        fails closed to ``public``.
    """
    task_dirs = iter_task_dirs(paths)
    if not task_dirs:
        return DEFAULT_NETWORK_MODE
    modes = {read_task_network_mode(task_dir) for task_dir in task_dirs}
    if "public" in modes:
        return "public"
    if modes == {"none"}:
        return "none"
    return "private"


_TASK_PATH_RE = re.compile(r"^\s*-\s*path:\s*(\S+)\s*$", re.MULTILINE)


def task_paths_from_config(config_path: str) -> list[Path]:
    """Extract task paths listed under ``tasks:`` in a Harbor job config.

    Parameters: config_path - Harbor job YAML written by write_job_config.

    Returns: Task directories referenced by ``- path:`` entries.
    """
    try:
        text = Path(config_path).read_text(encoding="utf-8")
    except OSError:
        return []
    return [Path(match) for match in _TASK_PATH_RE.findall(text)]


REASONING_EFFORTS: tuple[str, ...] = ("low", "medium", "high")


@dataclass(frozen=True)
class HarnessSpec:
    """Metadata for one coding-agent harness."""

    id: str
    aliases: tuple[str, ...]
    import_path: str
    model_name: str
    eval_backend: str
    eval_model_name: str
    version_file: str
    path_prefixes: tuple[str, ...]
    extra_mounts: tuple[BindMount, ...]
    static_env: tuple[str, ...]
    oauth: OauthKind = "none"


# Codex auth is mounted for every coding harness so a default Codex judge can
# grade. ``mounts_json(*names)`` also unions each harness's extra mounts.
# Credential mounts (secret=True) are stripped from public-network trials.
CODEX_AUTH_MOUNT = BindMount(
    source_parts=(".codex", "auth.json"),
    target="/root/.codex/auth.json",
    secret=True,
)

HARNESSES: dict[str, HarnessSpec] = {
    "codex": HarnessSpec(
        id="codex",
        aliases=("codex", "openai", "gpt"),
        import_path="harbor_agents.benchmark_codex:BenchmarkCodex",
        model_name="openai/gpt-6-luna",
        eval_backend="codex",
        eval_model_name="gpt-6-luna",
        version_file="codex-version.txt",
        path_prefixes=("codex-",),
        extra_mounts=(),
        static_env=("CODEX_FORCE_AUTH_JSON=true",),
    ),
    "cc": HarnessSpec(
        id="cc",
        aliases=("cc", "claude", "claude-code", "claudecode", "anthropic"),
        import_path="harbor_agents.benchmark_claude_code:BenchmarkClaudeCode",
        model_name="claude-opus-5",
        eval_backend="claude-code",
        eval_model_name="claude-opus-5",
        version_file="claude-version.txt",
        path_prefixes=("cc-", "claude"),
        extra_mounts=(
            BindMount(
                source_parts=(".claude", ".credentials.json"),
                target="/root/.claude/.credentials.json",
                secret=True,
            ),
        ),
        static_env=(),
        oauth="claude",
    ),
    "grok": HarnessSpec(
        id="grok",
        aliases=("grok", "xai", "grok-build", "grok-code", "grokcli"),
        import_path="harbor_agents.benchmark_grok:BenchmarkGrok",
        model_name="grok-4.6",
        eval_backend="grok",
        eval_model_name="grok-4.6",
        version_file="grok-version.txt",
        path_prefixes=("grok-",),
        extra_mounts=(
            BindMount(
                source_parts=(".grok", "auth.json"),
                target="/root/.grok/auth.json",
                optional=True,
                secret=True,
            ),
        ),
        static_env=(),
        oauth="grok",
    ),
}

# Empty / ``both`` stay Codex+Claude so existing commands do not start Grok.
_DEFAULT_GROUP: tuple[str, ...] = ("codex", "cc")
GROUPS: dict[str, tuple[str, ...]] = {
    "": _DEFAULT_GROUP,
    "both": _DEFAULT_GROUP,
    "all": ("codex", "cc", "grok"),
}


def choices_help() -> str:
    """Return the harness names shown in CLI error messages.

    Parameters: None.

    Returns: Harness names formatted for an error message.
    """
    return "codex, cc, grok, both, or all"


def require_harness(name: str) -> HarnessSpec:
    """Return a harness specification or raise ``KeyError``.

    Parameters: name - canonical harness id.

    Returns: Matching harness specification.
    """
    spec = HARNESSES.get(name)
    if spec is None:
        raise KeyError(name)
    return spec


def identify_harness(*candidates: str) -> str:
    """Infer a harness id from job or trial directory names.

    Parameters: candidates - path components such as ``cc-skills__stamp``.

    Returns: Canonical harness id, or ``unknown`` when nothing matches.
    """
    for candidate in candidates:
        for spec in HARNESSES.values():
            if any(candidate.startswith(prefix) for prefix in spec.path_prefixes):
                return spec.id
    return "unknown"


def eval_backend(name: str) -> str:
    """Return the verifier backend for an eval agent.

    Parameters: name - canonical harness id.

    Returns: Verifier backend name.
    """
    return require_harness(name).eval_backend


def load_cli_version(name: str) -> str:
    """Load the pinned CLI version for a harness.

    Parameters: name - canonical harness id.

    Returns: Stripped CLI version pin.
    """
    spec = require_harness(name)
    loaders = {
        "codex-version.txt": load_codex_version,
        "claude-version.txt": load_claude_version,
        "grok-version.txt": load_grok_version,
    }
    return loaders[spec.version_file]()
