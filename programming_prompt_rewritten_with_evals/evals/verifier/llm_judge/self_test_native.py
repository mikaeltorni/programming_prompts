"""Self-test groups for native tool-record formatting and prompt artifacts."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Callable

from .native_trace import format_native_tool_records, parse_native_tool_records
from .workspace import workspace_prompt_context

Check = Callable[[str, bool, str], None]

def run_native_trace_checks(check: Check) -> None:
    """Run native tool-record prompt preview checks.

    Parameters: check - case-recording callback

    Returns: None.
    """
    print(f"check={check.__name__}")
    with tempfile.TemporaryDirectory(prefix="llm-native-completion-") as raw:
        trace = Path(raw) / "session.jsonl"
        trace.write_text("\n".join(json.dumps(event) for event in (
            {"type": "response_item", "payload": {"type": "function_call", "name": "exec_command",
                "call_id": "call-1", "arguments": "python3 evaluate.py"}},
            {"type": "event_msg", "payload": {"type": "item_completed", "item": {
                "type": "AgentMessage", "content": "invented PASS"}}},
            {"type": "event_msg", "payload": {"type": "item_completed", "item": {
                "type": "CommandExecution", "id": "exec-1", "command": ["python3", "evaluate.py"],
                "status": "completed", "aggregated_output": "all checks completed", "exit_code": 0}}},
        )) + "\n")
        native, limit = parse_native_tool_records(trace, include_command_events=True)
        legacy, legacy_limit = parse_native_tool_records(trace)
        check(
            "prompt_native_async_completion",
            len(native) == 2 and native[-1][0] == 3
            and native[-1][1].get("aggregated_output") == "all checks completed"
            and native[-1][1].get("exit_code") == 0
            and len(legacy) == 1 and limit is None and legacy_limit is None
            and "Recorded native command completion: status=completed exit_code=0"
                in format_native_tool_records("sessions/fixture.jsonl", native, preserve_tail=True),
            "prompt native evidence retains actual deferred command completion, excludes claims, and preserves default parsing",
        )

    native_records = [(index, {"type": "function_call_output", "call_id": f"call-{index}",
                               "output": f"record-{index} " + "x" * 15000}) for index in range(30)]
    context = format_native_tool_records("sessions/fixture.jsonl", native_records, preserve_tail=True)
    check(
        "prompt_native_keeps_final_execution",
        "record-0 " in context and "record-29 " in context
        and context.index("record-0 ") < context.index("record-29 ")
        and "omitted" in context.lower() and len(context.encode("utf-8")) < 81000,
        "bounded prompt chronology retains its beginning and final execution with explicit middle omission",
    )

    multiline_input = 'const patch = ' + json.dumps("*** Update File: eval.py\n-old input\n+new input\n") + ';'
    decoded_context = format_native_tool_records("sessions/patch.jsonl", [
        (1, {"type": "custom_tool_call", "input": multiline_input})], preserve_tail=True)
    check(
        "prompt_native_multiline_source_readable",
        "Decoded multiline string literals" in decoded_context
        and "*** Update File: eval.py\n-old input\n+new input\n" in decoded_context
        and multiline_input in decoded_context,
        "prompt patch previews preserve raw evidence and readable decoded source within the existing budget",
    )

    command_records = [(index, {"type": "function_call", "input": f"command-{index} " + "y" * 15000})
                       for index in range(30)]
    command_context = format_native_tool_records("sessions/commands.jsonl", command_records, preserve_tail=True)
    check(
        "prompt_native_tail_after_long_commands",
        "command-0 " in command_context and "command-29 " in command_context
        and command_context.index("command-0 ") < command_context.index("command-29 ")
        and "Native middle records omitted" in command_context
        and len(command_context.encode("utf-8")) < 81000,
        "long original commands retain initial and final execution evidence within the prompt preview budget",
    )

    prefix_context = format_native_tool_records("sessions/fixture.jsonl", native_records)
    check(
        "native_default_prefix_preserved",
        "record-0 " in prefix_context and "record-29 " not in prefix_context
        and "Native inline budget reached at sessions/fixture.jsonl:" in prefix_context,
        "other judges retain the existing prefix-only native preview",
    )
    print(None)


def run_prompt_artifacts_check(check: Check) -> None:
    """Run the workspace prompt artifact ordering check.

    Parameters: check - case-recording callback

    Returns: None.
    """
    print(f"check={check.__name__}")
    with tempfile.TemporaryDirectory(prefix="llm-prompt-artifacts-") as raw:
        root = Path(raw)
        records = root / ".log" / "evidence"
        records.mkdir(parents=True)
        for index in range(60):
            (records / f"call-{index:03}.txt").write_text("recorded call reply\n")
        (records / "results.json").write_text('{"calls": 12, "failures": []}\n')
        (root / "prompt.md").write_text("Main prompt text\n")
        (root / "judge.md").write_text("Judge prompt text\n")
        (root / "cases.json").write_text('[]\n')
        (root / "eval").mkdir()
        (root / "eval" / "run_eval.py").write_text("# Saved runnable evaluation\n")
        context = workspace_prompt_context(root)
        sources = ["### prompt.md\n", "### judge.md\n", "### cases.json\n", "### eval/run_eval.py\n"]
        check(
            "prompt_artifacts_before_call_records",
            all(source in context for source in sources)
            and "### .log/evidence/results.json\n" in context
            and min(context.index(source) for source in sources) > context.index("### .log/evidence/results.json"),
            "source keeps collection priority and is rendered after call records as authoritative current evidence",
        )
    print(None)


def run_native_checks(check: Check) -> None:
    """Run the native trace and prompt artifact check groups.

    Parameters: check - case-recording callback.

    Returns: None.
    """
    print(f"check={check.__name__}")
    run_native_trace_checks(check)
    run_prompt_artifacts_check(check)
    print(None)
