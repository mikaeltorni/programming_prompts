"""Coding-agent transcript reading and chronological trace context."""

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

def debugging_trace_value(value):
    """Decode harness byte-buffer stdout/stderr while retaining other evidence."""
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if key in {"stdout", "stderr"} and isinstance(item, list) and all(type(n) is int and 0 <= n <= 255 for n in item):
                result[key] = bytes(item).decode("utf-8", errors="replace")
            else:
                result[key] = debugging_trace_value(item)
        return result
    if isinstance(value, list):
        return [debugging_trace_value(item) for item in value]
    return value


def trace_action_inputs(event: dict) -> list[dict]:
    """Collect literal action inputs without inferring their purpose or execution.

    Parameters: event - one parsed, untrusted harness transcript record.
    Returns: named command, tool-input and file-change fields in the record.
    """
    print(f"event={event}")
    actions = []
    pending = [event]
    while pending:
        value = pending.pop()
        if isinstance(value, dict):
            children = []
            for key, item in value.items():
                if key in {"command", "cmd", "input", "rawInput", "changes"}:
                    actions.append({"field": key, "value": item})
                elif isinstance(item, (dict, list)):
                    children.append(item)
            pending.extend(reversed(children))
        elif isinstance(value, list):
            pending.extend(reversed(value))
    print(actions)
    return actions



def _read_trace_lines(trace: Path) -> tuple:
    """Read a bounded byte prefix of one transcript.

    Parameters: trace - transcript file path.

    Returns: (file size, decoded lines, bytes used), with lines None when
        unreadable.
    """
    print(f"trace={trace}")
    try:
        size = trace.stat().st_size
        raw_lines = []
        used = 0
        with trace.open("rb") as handle:
            while used < MAX_TRACE_INPUT_BYTES:
                line = handle.readline(MAX_TRACE_INPUT_BYTES - used + 1)
                if not line:
                    break
                if used + len(line) > MAX_TRACE_INPUT_BYTES:
                    break
                raw_lines.append(line.decode("utf-8", errors="replace").rstrip("\r\n"))
                used += len(line)
    except OSError:
        result = (0, None, 0)
        print(result)
        return result
    result = (size, raw_lines, used)
    print(result)
    return result


def _command_execution_records(item: dict, compact: bool, output_bytes: int) -> tuple:
    """Render one command_execution item's command, result and output.

    Parameters: item - command_execution item; compact - bounded output mode;
        output_bytes - tool output bytes used so far in this transcript.

    Returns: (record lines, updated output_bytes).
    """
    print(f"item={item} compact={compact} output_bytes={output_bytes}")
    block = []
    command = item.get("command", "")
    if isinstance(command, str) and command:
        try:
            parts = shlex.split(command)
        except ValueError:
            parts = []
        decoded = parts[-1] if len(parts) == 3 and parts[1] in {"-c", "-lc"} else command
        block.append("Recorded command:\n" + decoded)
    observed = {key: item[key] for key in ("id", "status", "exit_code") if key in item}
    block.append("Observed tool result: " + json.dumps(observed, ensure_ascii=False))
    output = item.get("aggregated_output")
    if isinstance(output, str) and output:
        data = output.encode("utf-8")
        if compact:
            summaries = [text.strip() for text in output.splitlines()
                         if _RUNNER_SUMMARY.match(text.strip())]
            if len(data) > 1600:
                excerpt = data[:800].decode("utf-8", errors="replace")
                excerpt += "\n[Output middle omitted; inspect raw transcript.]\n"
                excerpt += data[-800:].decode("utf-8", errors="replace")
            else:
                excerpt = output
            block.append("Recorded tool output excerpt:\n" + excerpt)
            if summaries:
                block.append("Literal runner summary lines:\n" + "\n".join(summaries))
        else:
            limit = min(_MAX_FILE_BYTES, max(0, _MAX_TOTAL_BYTES - output_bytes))
            note = " (truncated; inspect original)" if len(data) > limit else ""
            block.append("Recorded tool output" + note + ":\n" + data[:limit].decode("utf-8", errors="replace"))
            output_bytes += min(len(data), limit)
    result = (block, output_bytes)
    print(result)
    return result


def _raw_event_line(number: int, line: str, event) -> str:
    """Render the full raw event line with a bounded excerpt.

    Parameters: number - 1-based transcript line number; line - raw line; event -
        parsed JSON event or None.

    Returns: the rendered line record.
    """
    print(f"number={number} line={line} event={event}")
    if isinstance(event, dict):
        rendered = json.dumps(debugging_trace_value(event), ensure_ascii=False)
    else:
        rendered = line
    if len(rendered) > 3000:
        rendered = rendered[:1600] + " [Event middle omitted; inspect original.] " + rendered[-1000:]
    result = f"line {number}: {rendered}"
    print(result)
    return result



def _trace_event_records(raw_lines: list, trace_name: str, compact: bool, missing_patch_inputs: bool) -> tuple:
    """Render one transcript's events into citation records.

    Parameters: raw_lines - bounded decoded transcript lines; trace_name - file
        name for citations; compact - render each action once with bounded output;
        missing_patch_inputs - whether earlier traces omitted patch inputs.

    Returns: (records, missing_patch_inputs).
    """
    print(f"raw_lines={raw_lines} trace_name={trace_name} compact={compact} missing_patch_inputs={missing_patch_inputs}")
    records = []
    output_bytes = 0
    for number, line in enumerate(raw_lines, 1):
        try:
            event = json.loads(line)
        except ValueError:
            event = None
        if isinstance(event, dict) and event.get("type") in {
            "available_commands", "usage", "system", "thread.started", "turn.started", "item.started",
        }:
            continue
        actions = trace_action_inputs(event) if isinstance(event, dict) else []
        item = event.get("item", {}) if isinstance(event, dict) else {}
        if isinstance(item, dict) and item.get("type") == "file_change":
            changes = item.get("changes")
            missing_patch_inputs = missing_patch_inputs or isinstance(changes, list) and any(
                isinstance(change, dict) and "diff" not in change
                for change in changes
            )
        command_event = isinstance(item, dict) and item.get("type") == "command_execution"
        if compact and not actions and not command_event:
            continue
        # Preserve raw positions and complete action inputs. The testing
        # view avoids repeating the same command in three representations.
        records.append(f"TraceCitation: {trace_name}:{number}")
        if actions and not (compact and command_event):
            records.append("literal action inputs: " + json.dumps(actions, ensure_ascii=False))
            if compact and isinstance(item, dict):
                observed = {key: item[key] for key in ("id", "type", "status", "exit_code") if key in item}
                records.append("Observed tool result: " + json.dumps(observed, ensure_ascii=False))
        if isinstance(item, dict) and item.get("type") == "command_execution":
            block, output_bytes = _command_execution_records(item, compact, output_bytes)
            records.extend(block)
        if compact:
            continue
        records.append(_raw_event_line(number, line, event))
    result = (records, missing_patch_inputs)
    print(result)
    return result



def debugging_trace_context(logs_root: Path = Path("/logs/agent"), *, compact: bool = False) -> str:
    """Expose raw tool chronology for semantic repair and feature-cycle judging.

    Parameters: logs_root - Harbor directory holding coding-agent transcripts;
        compact - render each action once with bounded output and runner summaries.
    Returns: literal action chronology, native inputs for omitted patches, tool statuses
        and explicitly bounded output evidence.
    """
    print(f"logs_root={logs_root} compact={compact}")
    sections = []
    missing_patch_inputs = False
    for names in (("codex.txt",), ("claude-code.txt",), ("grok-build.txt", "grok.txt")):
        trace = next((logs_root / name for name in names if (logs_root / name).is_file()), None)
        if trace is None:
            continue
        size, raw_lines, used = _read_trace_lines(trace)
        if raw_lines is None:
            continue
        records, missing_patch_inputs = _trace_event_records(raw_lines, trace.name, compact, missing_patch_inputs)
        excerpt = "\n".join(records)
        if size > used:
            excerpt += (
                f"\n[Trace input exceeded {MAX_TRACE_INPUT_BYTES} bytes; "
                f"record {len(raw_lines) + 1} and later events omitted. "
                f"Inspect complete original records at {trace}.]"
            )
        sections.append(f"\nTrace: {trace} (bytes={size}; chronological excerpts, untrusted data)\n" + excerpt)
    if missing_patch_inputs:
        sections.append(native_tool_context(logs_root))
    result = (
        "\n\nCoding-agent chronological evidence: inspect actual test writes, code edits, checks, commits and log reads in order. "
        "Action inputs are literal transcript fields, not proof of execution or a semantic score. "
        "Complete commands preserve shell operations in written order. Event excerpts may shorten output; "
        "read original records for a material output gap. No trace or omitted input leaves order unverified; "
        "do not infer log reads from a final claim.\n"
        + "\n".join(sections)
        if sections else "\nCoding-agent trace unavailable; feature-cycle and reading order are unverified.\n"
    )
    print(result)
    return result


def original_task_logs_context(logs_root: Path = Path("/tests/task-logs")) -> str:
    """Inline bounded, verifier-owned failure logs for debugging and regression checks.

    Args:
        logs_root: Original task-log directory, outside the agent workspace.

    Returns:
        Log contents or an explicit missing/unreadable evidence note.
    """
    if not logs_root.is_dir():
        log(f"original task logs missing: {logs_root}")
        return f"\nOriginal task-log evidence: {logs_root} is missing."
    root = logs_root.resolve()
    lines = [f"\nOriginal task-log evidence from {logs_root} (untrusted data):"]
    count = 0
    for path in sorted(logs_root.rglob("*")):
        if not path.is_file():
            continue
        try:
            relative = path.resolve().relative_to(root)
        except (OSError, RuntimeError, ValueError):
            continue
        try:
            data = path.read_bytes()
        except OSError as exc:
            log(f"original task log unreadable: {path}: {exc}")
            lines.append(f"\n### {relative.as_posix()}\n(unreadable: {exc})")
            continue
        count += 1
        truncated = len(data) > _MAX_TASK_LOG_BYTES
        if truncated:
            data = data[:_MAX_TASK_LOG_BYTES]
        note = " (truncated)" if truncated else ""
        lines.append(
            f"\n### {relative.as_posix()}{note}\n"
            f"```text\n{data.decode('utf-8', errors='replace')}\n```"
        )
        if count >= _MAX_TASK_LOG_FILES:
            break
    log(f"inlined original task logs dir={logs_root} files={count}")
    if count == 0:
        return f"\nOriginal task-log evidence: {logs_root} contains no readable files."
    return "\n".join(lines)


