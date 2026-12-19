"""Shared constants for the llm_judge workspace evidence modules."""

from __future__ import annotations

from pathlib import Path


DEFAULT_WORKSPACE = Path("/Projects/app")
INSPECT_BEFORE_SCORE = (
    "Read every Python file in the supplied list and inlined source below "
    "before scoring. The inlined source counts as reading the file; a separate "
    "shell open or directory listing is not required. If a listed file is "
    "truncated or omitted, use tools to read its full content before scoring. "
    "Do not answer no merely because you have not made an optional shell call."
)
_SKIP_DIR_NAMES = frozenset(
    {
        "__pycache__",
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "site-packages",
        ".worktrees",
        "node_modules",
        ".tox",
        ".mypy_cache",
        ".pytest_cache",
    }
)
_MAX_LISTED_FILES = 40
_MAX_FILE_BYTES = 80_000
_MAX_TOTAL_BYTES = 200_000
_MAX_WORKFLOW_PLAN_BYTES = 32_000
_MAX_TASK_LOG_FILES = 8
_MAX_TASK_LOG_BYTES = 16_000
_MAX_RUNNER_FILES = 8
_MAX_RUNNER_FILE_BYTES = 8_000
_MAX_RUNNER_TOTAL_BYTES = 24_000
