"""hotkey_config.py - validated KEY=value persistence for installer fields.

Owns the small installer-owned config file read/write pair
(:func:`_read_config_value` / :func:`_set_config_value`) used by the
``config-get`` / ``config-set`` CLI commands. Values are validated (key shape,
no newlines) and written atomically with 0600 permissions; shell syntax is
never evaluated.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path


def _read_config_value(path: Path, key: str, default: str = "") -> str:
    """Read one known key from a simple installer-owned ``KEY=value`` file."""
    if not path.is_file():
        return default
    for line in path.read_text(encoding="utf-8").splitlines():
        name, separator, value = line.partition("=")
        if separator and name == key:
            return value
    return default


def _set_config_value(path: Path, key: str, value: str) -> None:
    """Atomically update one validated value without evaluating shell syntax."""
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
        raise ValueError(f"invalid config key {key!r}")
    if "\n" in value or "\r" in value:
        raise ValueError("config values cannot contain newlines")
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    updated: list[str] = []
    replaced = False
    for line in lines:
        name, separator, _old = line.partition("=")
        if separator and name == key:
            updated.append(f"{key}={value}")
            replaced = True
        else:
            updated.append(line)
    if not replaced:
        updated.append(f"{key}={value}")
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write("\n".join(updated) + "\n")
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
