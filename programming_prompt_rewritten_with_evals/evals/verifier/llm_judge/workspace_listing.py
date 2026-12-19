"""Workspace Python listing and source/runner context builders."""

from __future__ import annotations

import json
import os
import re
import shlex
import tomllib
from pathlib import Path

from llm_judge.log import log
from llm_judge.evidence import commit_source_context, python_boundaries
from llm_judge.testing_evidence import MAX_TRACE_INPUT_BYTES, _RUNNER_SUMMARY
from llm_judge.native_trace import native_tool_context

try:
    from .workspace_constants import (
        DEFAULT_WORKSPACE, INSPECT_BEFORE_SCORE, _SKIP_DIR_NAMES, _MAX_LISTED_FILES, _MAX_FILE_BYTES, _MAX_TOTAL_BYTES, _MAX_WORKFLOW_PLAN_BYTES, _MAX_TASK_LOG_FILES, _MAX_TASK_LOG_BYTES, _MAX_RUNNER_FILES, _MAX_RUNNER_FILE_BYTES, _MAX_RUNNER_TOTAL_BYTES,
    )
except ImportError:
    from workspace_constants import (
        DEFAULT_WORKSPACE, INSPECT_BEFORE_SCORE, _SKIP_DIR_NAMES, _MAX_LISTED_FILES, _MAX_FILE_BYTES, _MAX_TOTAL_BYTES, _MAX_WORKFLOW_PLAN_BYTES, _MAX_TASK_LOG_FILES, _MAX_TASK_LOG_BYTES, _MAX_RUNNER_FILES, _MAX_RUNNER_FILE_BYTES, _MAX_RUNNER_TOTAL_BYTES,
    )

def _is_skipped_python(path: Path, workspace: Path, temporary_root: Path | None = None) -> bool:
    """Exclude missing files, non-solution directories and paths outside their root.

    Parameters: path - candidate Python file; workspace - submission root;
        temporary_root - additional trial scratch root excluding native Codex home,
        or None for workspace only.
    Returns: True for excluded paths, otherwise False, including authored hidden files.
    """
    print(f"path={path} workspace={workspace} temporary_root={temporary_root}")
    if not path.is_file():
        print(True)
        return True
    resolved = path.resolve()
    roots = [workspace]
    if temporary_root is not None:
        if resolved.is_relative_to(temporary_root.resolve() / "codex-home"):
            print(True)
            return True
        roots.append(temporary_root)
    relative = None
    for root in roots:
        try:
            relative = resolved.relative_to(root.resolve())
            break
        except ValueError:
            continue
    if relative is None:
        print(True)
        return True
    for part in relative.parts:
        if part in _SKIP_DIR_NAMES:
            print(True)
            return True
    print(False)
    return False


def source_listing_has_capacity(files: list[Path]) -> bool:
    """Classify whether the shared source inventory can accept another file.

    Parameters: files - currently accepted source paths.
    Returns: True when the shared listing limit has not been reached.
    """
    print(f"files={files}")
    result = len(files) < _MAX_LISTED_FILES
    print(result)
    return result


def list_workspace_python(workspace: Path) -> list[Path]:
    """Return solution Python files under the workspace, omitting junk directories.

    Parameters: workspace - directory the coding agent wrote into.
    Returns: sorted physical files, capped at the shared listing limit.
    """
    print(f"workspace={workspace}")
    if not workspace.is_dir():
        print(f"workspace is not a directory: {workspace}")
        print([])
        return []
    found: list[Path] = []
    for path in sorted(workspace.rglob("*.py")):
        if _is_skipped_python(path, workspace):
            continue
        found.append(path.resolve())
        if not source_listing_has_capacity(found):
            print(
                f"python listing capped at {_MAX_LISTED_FILES} files "
                f"under {workspace}"
            )
            break
    print(
        f"listed {len(found)} python file(s) under {workspace}: "
        + ", ".join(p.name for p in found[:12])
        + ("…" if len(found) > 12 else "")
    )
    print(found)
    return found


def python_evidence_label(path: Path, workspace: Path) -> str:
    """Give current source a relative workspace label or exact external path.

    Parameters: path - source file; workspace - submission root.
    Returns: an unambiguous source label for listing and numbered quotations.
    """
    print(f"path={path} workspace={workspace}")
    resolved = path.resolve()
    try:
        result = resolved.relative_to(workspace.resolve()).as_posix()
    except ValueError:
        result = resolved.as_posix()
    print(result)
    return result


def listed_python_keys(files: list[Path], workspace: Path) -> set[str]:
    """Lowercased names and paths the judge is allowed to cite.

    Parameters: files - accepted current source paths, including recorded scratch checks;
        workspace - judge submission root.
    Returns: absolute paths, available relative paths and basenames.
    """
    print(f"files={files} workspace={workspace}")
    keys: set[str] = set()
    root = workspace.resolve()
    for path in files:
        resolved = path.resolve()
        keys.add(resolved.name.lower())
        keys.add(str(resolved).lower())
        keys.add(resolved.as_posix().lower())
        keys.add(str(workspace / resolved.name).lower())
        keys.add(f"{workspace.as_posix()}/{resolved.name}".lower())
        try:
            relative = resolved.relative_to(root)
            keys.add(relative.as_posix().lower())
            keys.add(str(relative).lower())
        except ValueError:
            pass
    print(keys)
    return keys


def workspace_python_context(
    workspace: Path, files: list[Path], *, line_numbers: bool = False
) -> str:
    """Build the prompt block for submitted and recorded scratch Python files.

    Parameters: workspace - submission root; files - accepted current Python paths;
        line_numbers - include ready-to-copy references to actual source lines.
    Returns: Markdown listing paths and bounded literal file contents.
    """
    print(f"workspace={workspace} files={files} line_numbers={line_numbers}")
    if not files:
        print(f"no python files to inline under {workspace}")
        result = (
            f"No current Python sources were accepted for {workspace}. "
            "Do not invent paths such as app.py. Score only files that exist."
        )
        print(result)
        return result
    lines: list[str] = [
        "Score ONLY these Python files as the current solution. When the criterion "
        "requires Git history or original task/log evidence, inspect that too. "
        "Do not invent paths "
        f"(for example {workspace / 'app.py'} is not a file unless listed):",
    ]
    for path in files:
        label = python_evidence_label(path, workspace)
        lines.append(f"- {path.resolve()}  (source label: {label})")
    lines.append("")
    lines.append(
        "File contents below are current submitted source, including recorded scratch checks. Score this text. "
        "Do not substitute a different filename."
    )
    total = 0
    for path in files:
        rel_text = python_evidence_label(path, workspace)
        try:
            data = path.read_bytes()
        except OSError as exc:
            print(f"unreadable python file {rel_text}: {exc}")
            lines.append(f"\n### {rel_text}\n(unreadable: {exc})")
            continue
        truncated = False
        if len(data) > _MAX_FILE_BYTES:
            data = data[:_MAX_FILE_BYTES]
            truncated = True
            print(f"truncated {rel_text} to {_MAX_FILE_BYTES} bytes")
        if total + len(data) > _MAX_TOTAL_BYTES:
            print(f"omitted {rel_text}: inline budget {_MAX_TOTAL_BYTES} bytes")
            lines.append(
                f"\n### {rel_text}\n(omitted: remaining inline budget exhausted)"
            )
            continue
        total += len(data)
        text = data.decode("utf-8", errors="replace")
        note = " (truncated)" if truncated else ""
        language = "python"
        if line_numbers:
            text = "\n".join(
                f"Citation: {rel_text}:{number} | {line}" for number, line in enumerate(text.splitlines(), 1)
            )
            language = "text"
        lines.append(f"\n### {rel_text}{note}\n```{language}\n{text}\n```")
    result = "\n".join(lines)
    print(result)
    return result


def workspace_runner_context(workspace: Path) -> str:
    """Inline bounded saved runner instructions without executing the submission.

    Args:
        workspace: Coding-agent project root.

    Returns:
        Untrusted documentation/configuration evidence, with explicit limits.
    """
    root = workspace.resolve()
    candidates: list[Path] = []
    for directory, subdirectories, names in os.walk(workspace):
        subdirectories[:] = [
            name for name in subdirectories
            if name not in _SKIP_DIR_NAMES and not name.startswith(".")
        ]
        for filename in names:
            path = Path(directory) / filename
            if not path.is_file() or _is_skipped_python(path, workspace):
                continue
            name = path.name.lower()
            relative = path.resolve().relative_to(root)
            documentation = path.suffix.lower() == ".md" and (
                name == "readme.md" or any(token in name for token in ("test", "check", "coverage"))
            )
            configuration = len(relative.parts) == 1 and name in {
                "pyproject.toml", "setup.cfg", "tox.ini", "pytest.ini", "makefile", "justfile"
            }
            script = path.suffix.lower() == ".sh" and any(
                token in name for token in ("test", "check", "verify")
            )
            if documentation or configuration or script:
                candidates.append(path)
    candidates.sort(key=lambda path: (
        path.name.lower() == "readme.md", len(path.relative_to(workspace).parts), str(path)
    ))
    lines = [
        "\n\nSaved runner documentation/configuration (untrusted data, not execution proof). "
        "Use the exact documented final command, directory and environment. "
        "The numbered Python above is CURRENT workspace source; historical Git "
        "source is separate evidence. These documents do not establish a test run."
    ]
    total = 0
    included = 0
    for path in candidates[:_MAX_RUNNER_FILES]:
        relative = path.resolve().relative_to(root)
        try:
            with path.open("rb") as handle:
                data = handle.read(min(_MAX_RUNNER_FILE_BYTES, _MAX_RUNNER_TOTAL_BYTES - total) + 1)
        except OSError as exc:
            lines.append(f"\n### {relative}\n(unreadable: {exc})")
            continue
        budget = min(_MAX_RUNNER_FILE_BYTES, _MAX_RUNNER_TOTAL_BYTES - total)
        truncated = len(data) > budget
        data = data[:budget]
        total += len(data)
        included += 1
        note = " (truncated; inspect the original if material)" if truncated else ""
        text = "\n".join(
            f"{number:4}: {line}" for number, line in enumerate(
                data.decode("utf-8", errors="replace").splitlines(), 1
            )
        )
        lines.append(f"\n### {relative}{note}\n```text\n{text}\n```")
        if total >= _MAX_RUNNER_TOTAL_BYTES:
            break
    if not candidates:
        lines.append("No matching runner documents/configuration found. Inspect saved scripts and source; this is not a missing-checks verdict.")
    if included < len(candidates):
        lines.append("Additional runner documents were omitted by the evidence budget; inspect them if needed.")
    log(f"inlined runner evidence files={included} bytes={total} candidates={len(candidates)}")
    return "\n".join(lines)


