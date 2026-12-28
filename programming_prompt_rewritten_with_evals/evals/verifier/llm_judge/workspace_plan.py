"""Workflow plan parsing, structure checks and plan context."""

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

def workflow_plan_path(workspace: Path) -> Path:
    """Choose the configured launch-project plan or its live-root fallback.

    Parameters: workspace - physical live launch-project directory.
    Returns: the retained authoritative Markdown plan path.
    """
    print(f"workspace={workspace}")
    plan = workspace / "tmp" / "workflow.md"
    configured = Path(os.environ.get("ACC_WORKFLOW_FILE", ""))
    if configured.is_absolute() and configured.suffix == ".md":
        try:
            configured.relative_to(workspace / "tmp" / "workflow")
        except ValueError:
            pass
        else:
            plan = configured
    print(plan)
    return plan


def _parse_plan_sections(text: str) -> tuple[list, list, list]:
    """Split the plan text into Tasks, ledger and Microsteps rows.

    Parameters: text - raw plan file text.

    Returns: (task rows, ledger rows, microstep rows).
    """
    print(f"text={text}")
    section = ""
    tasks, ledger, microsteps = [], [], []
    for line in text.splitlines():
        if line.startswith("## "):
            section = line.strip()
        elif section == "## Feature ledger" and re.match(r"^\s*\d+[.)]\s+", line):
            ledger.append([line.strip()])
        elif re.match(r"^\s*\|\s*\d+\s*\|", line):
            cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
            if section == "## Tasks":
                tasks.append(cells)
            elif section == "## Feature ledger":
                ledger.append(cells)
            elif section == "## Microsteps":
                microsteps.append(cells)
    result = (tasks, ledger, microsteps)
    print(result)
    return result



def _phase_names(tasks: list) -> list[str]:
    """Pick the prescribed phase names for the plan's task table.

    Parameters: tasks - parsed task rows.

    Returns: the expected ordered phase names.
    """
    print("tasks=<plan rows>")
    present = {row[1] for row in tasks if len(row) >= 2}
    if "Investigate" not in present:
        names = ["Establish worktree", "Plan", "Write code", "Write documentation"]
    elif "Establish worktree" in present:
        names = ["Investigate", "Plan", "Establish worktree", "Write code", "Write documentation"]
    else:
        names = ["Investigate", "Plan", "Write code"]
        if "Write documentation" in present:
            names.append("Write documentation")
    print(names)
    return names



def _task_table_issues(tasks: list, ledger: list, names: list[str]) -> list[str]:
    """Validate the Tasks table shape, statuses and ledger-count claims.

    Parameters: tasks - parsed task rows; ledger - parsed ledger rows; names -
        expected phase names.

    Returns: the task-table issues.
    """
    print(f"tasks={tasks} ledger={ledger} names={names}")
    issues = []
    if len(tasks) != len(names) or any(len(row) != 4 or row[0] != str(i + 1)
            or row[1] != names[i] for i, row in enumerate(tasks[:len(names)])):
        issues.append("Tasks table does not have the prescribed ordered phases")
    for row in tasks:
        if len(row) != 4:
            continue
        if row[2] not in {"pending", "in_progress", "complete", "skipped"}:
            issues.append(f"phase {row[1]} has invalid status {row[2]}")
        if ledger:
            for match in re.finditer(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:(?:distinct|original|requested|source|complete|sentence-level)\s+)*(?:capability sentences|features|feature commits|capability boundaries)\b", row[3], re.I):
                token = match.group(1).lower()
                words = "one two three four five six seven eight nine ten".split()
                count = int(token) if token.isdigit() else words.index(token) + 1
                if count != len(ledger):
                    issues.append(f"{row[1]} Details claims {match.group(0)!r}, but its saved ledger has {len(ledger)} rows")
    print(issues)
    return issues



def _microstep_issues(microsteps: list, names: list[str]) -> tuple[list, list]:
    """Validate Microsteps rows and collect the feature-cycle rows.

    Parameters: microsteps - parsed microstep rows; names - expected phase names.

    Returns: (microstep issues, Write code rows and numbered Write documentation rows).
    """
    print(f"microsteps={microsteps} names={names}")
    issues = []
    seen_steps = set()
    previous_step = (0, "")
    code_rows = []
    for row in microsteps:
        if len(row) != 7:
            issues.append("Microsteps row does not have the seven prescribed cells")
            continue
        normalized = row[0].lstrip("0")
        step_key = (len(normalized), normalized)
        if (not row[0].isascii() or not row[0].isdigit() or not normalized
                or normalized in seen_steps):
            issues.append("Microsteps Step is not a unique positive integer")
        elif step_key <= previous_step:
            issues.append("Microsteps Steps are not in execution order")
        seen_steps.add(normalized)
        previous_step = step_key
        if row[1] not in names or not row[4] or row[5] not in {"pending", "in_progress", "complete", "skipped"}:
            issues.append("Microsteps phase/action/status is malformed")
        if row[1] == "Write code" or (row[1] == "Write documentation" and row[2:4] != ["-", "-"]):
            code_rows.append(row)
            if not row[2] or row[2] == "-" or not re.fullmatch(r"3\.(?:0|[1-9][0-9]*)", row[3], re.ASCII):
                issues.append(f"{row[1]} row is missing its Feature or numbered 3.x Stage")
        elif row[2:4] != ["-", "-"]:
            issues.append("Non-code Microsteps row does not use - for Feature and Stage")
    result = (issues, code_rows)
    print(result)
    return result



def _feature_cycle_issues(code_rows: list, tasks: list) -> list[str]:
    """Validate per-feature worktree, test, code, test and commit cycles and the enabled Write code rule.

    A clean cycle ends with docs, commit and resolver at 3.4 through 3.6; every failed test run adds debug, code and test.
    Plans with a separate Establish worktree task start each cycle at 3.1.

    Parameters: code_rows - Write code and numbered Write documentation rows; tasks - parsed task rows.

    Returns: the feature-cycle issues.
    """
    print("code_rows=<feature rows> tasks=<plan rows>")
    issues = []
    first = 1 if any(len(row) >= 2 and row[1] == "Establish worktree" for row in tasks) else 0
    feature_rows = {}
    for row in code_rows:
        feature_rows.setdefault(row[2], []).append(row)
    for feature, rows in feature_rows.items():
        stages = [row[3] for row in rows]
        last = first + len(rows) - 1
        ordered = stages == [f"3.{number}" for number in range(first, last + 1)]
        retained = any(len(row) >= 2 and row[1] == "Write documentation" for row in tasks)
        legacy = retained and last >= 4 and last % 3 == 1
        current = first == 0 and last >= 6 and last % 3 == 0
        if not ordered or not (legacy or current):
            issues.append(f"Feature {feature!r} lacks its ordered cycle including repair rounds")
        positions = [code_rows.index(row) for row in rows]
        if positions != list(range(positions[0], positions[0] + len(positions))):
            issues.append(f"Feature {feature!r} is interleaved with another feature")
    if any(len(row) == 4 and row[1] == "Write code" and row[2] != "skipped" for row in tasks) and not any(
            row[1] == "Write code" for row in code_rows):
        issues.append("Enabled Write code has no feature-cycle microsteps")
    print(issues)
    return issues



def workflow_plan_structure(workspace: Path) -> dict:
    """Expose plan table syntax without assigning a semantic feature score.

    Parameters: workspace - physical launch-project directory containing the plan.
    Returns: parsed Tasks, microsteps and ledger rows with structural contradictions;
        valid pending progress remains available for semantic request-specific judging.
    """
    print(f"workspace={workspace}")
    path = workflow_plan_path(workspace)
    provenance = {"live_root": str(workspace.resolve()),
                  "expected_plan_path": str(path), "plan_available": False}
    try:
        path.resolve().relative_to(workspace.resolve())
        text = path.read_text(encoding="utf-8")
    except (OSError, RuntimeError, UnicodeError, ValueError):
        result = {**provenance, "issues": [f"required plan {path} is missing or unreadable"],
                  "tasks": [], "ledger_rows": [], "microsteps": []}
        print(result)
        return result
    tasks, ledger, microsteps = _parse_plan_sections(text)
    names = _phase_names(tasks)
    issues = []
    issues.extend(_task_table_issues(tasks, ledger, names))
    step_issues, code_rows = _microstep_issues(microsteps, names)
    issues.extend(step_issues)
    issues.extend(_feature_cycle_issues(code_rows, tasks))
    result = {**provenance, "plan_available": True,
              "tasks": tasks, "microsteps": microsteps, "ledger_rows": ledger, "issues": issues,
              "note": "Plan syntax and internal consistency only; no expected task Feature count, execution chronology or semantic score."}
    print(result)
    return result





def workflow_plan_issues(judge_name: str, workspace: Path) -> list[str] | None:
    """Select the plan issues that apply to one judge.

    Parameters: judge_name - selected skill judge; workspace - physical launch-project directory.
    Returns: concrete plan issues for the workflow judge, or None for every other judge.
    """
    print(f"judge_name={judge_name} workspace={workspace}")
    result = workflow_plan_structure(workspace)["issues"] if judge_name == "workflow" else None
    print(result)
    return result


def workspace_workflow_plan_context(workspace: Path) -> str:
    """Inline the authoritative live-root plan and its provenance facts.

    Parameters: workspace - physical live launch-project directory.
    Returns: plan contents or missing/unreadable evidence with structural facts.
    """
    print(f"workspace={workspace}")
    plan = workflow_plan_path(workspace)
    structural_context = (
        "\nPlan table structure and internal consistency evidence:\n"
        + json.dumps(workflow_plan_structure(workspace), indent=2)
    )
    try:
        plan.resolve().relative_to(workspace.resolve())
    except (OSError, RuntimeError, ValueError):
        result = f"\nWorkflow plan evidence: {plan} resolves outside the workspace." + structural_context
        print(result)
        return result
    if not plan.is_file():
        result = f"\nWorkflow plan evidence: {plan} is missing." + structural_context
        print(result)
        return result
    try:
        data = plan.read_bytes()
    except OSError as exc:
        result = f"\nWorkflow plan evidence: {plan} is unreadable ({exc})." + structural_context
        print(result)
        return result
    truncated = len(data) > _MAX_WORKFLOW_PLAN_BYTES
    if truncated:
        data = data[:_MAX_WORKFLOW_PLAN_BYTES]
    print(f"inlined workflow plan path={plan} bytes={len(data)} truncated={truncated}")
    note = " (truncated)" if truncated else ""
    text = data.decode("utf-8", errors="replace")
    references = []
    for number, line in enumerate(text.splitlines(), 1):
        hashes = re.findall(r"(?<![a-zA-Z0-9])[0-9a-f]{40}(?![a-zA-Z0-9])", line)
        if hashes:
            references.append({"line": number, "hashes": hashes})
    reference_context = (
        "\nPlain-text full Git hashes present in the plan (not a commit-validity score):\n"
        + json.dumps(references, indent=2)
    )
    result = (
        f"\n\nWorkflow plan evidence from {plan}{note}:\n"
        f"```markdown\n{text}\n```"
        + reference_context
        + structural_context
    )
    print(result)
    return result


