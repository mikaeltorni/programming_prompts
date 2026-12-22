"""Discover workspace source and pin relevant evidence in the judge prompt.

Harbor trials keep the agent program at ``/Projects/app`` (often one file
such as ``temperature.py``). Listing and inlining those paths stops every
eval agent from scoring a hallucinated ``app.py``. Workflow judges also receive their temporary progress plan; debug and testing
judges receive the original task logs for checking reported regressions.
"""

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
try:
    from .workspace_listing import (
        _is_skipped_python, source_listing_has_capacity, list_workspace_python, python_evidence_label, listed_python_keys, workspace_python_context, workspace_runner_context,
    )
except ImportError:
    from workspace_listing import (
        _is_skipped_python, source_listing_has_capacity, list_workspace_python, python_evidence_label, listed_python_keys, workspace_python_context, workspace_runner_context,
    )
try:
    from .workspace_plan import (
        workflow_plan_path, _parse_plan_sections, _phase_names, _task_table_issues, _microstep_issues, _feature_cycle_issues, workflow_plan_structure, workflow_plan_issues, workspace_workflow_plan_context,
    )
except ImportError:
    from workspace_plan import (
        workflow_plan_path, _parse_plan_sections, _phase_names, _task_table_issues, _microstep_issues, _feature_cycle_issues, workflow_plan_structure, workflow_plan_issues, workspace_workflow_plan_context,
    )
try:
    from .workspace_trace import (
        debugging_trace_value, trace_action_inputs, _read_trace_lines, _trace_event_records, debugging_trace_context, original_task_logs_context,
    )
except ImportError:
    from workspace_trace import (
        debugging_trace_value, trace_action_inputs, _read_trace_lines, _trace_event_records, debugging_trace_context, original_task_logs_context,
    )
try:
    from .workspace_prompt import (
        workspace_prompt_context,
    )
except ImportError:
    from workspace_prompt import (
        workspace_prompt_context,
    )

def _boundary_evidence(files: list[Path], judge_name: str, evidence_scope: str) -> str:
    """Build the read-only Python boundary evidence block.

    Parameters: files - discovered Python paths; judge_name - scored policy;
        evidence_scope - current-only or chronological evidence.

    Returns: the boundary evidence block, empty when not applicable.
    """
    print(f"files={files} judge_name={judge_name} evidence_scope={evidence_scope}")
    boundaries = []
    if judge_name in {"logging", "commenting", "srp"} or (judge_name == "testing" and evidence_scope != "chronology"):
        for path in files:
            try:
                boundaries.append(python_boundaries(path))
            except (OSError, SyntaxError, UnicodeError) as exc:
                print(f"Python boundary evidence unavailable file={path.name}: {exc}")
                boundaries.append({"file": str(path), "error": str(exc)})
        print(f"pinned function boundaries files={len(boundaries)}")
    boundary_context = (
        "\n\nRead-only Python boundary evidence (syntax, not a score):\n"
        + json.dumps(boundaries, indent=2) if boundaries else ""
    )
    print(boundary_context)
    return boundary_context



def _git_evidence_context(workspace: Path, judge_name: str, history_enabled: bool) -> str:
    """Build the historical Git source evidence block.

    Parameters: workspace - submission directory; judge_name - scored policy;
        history_enabled - whether historical evidence is in scope.

    Returns: the Git evidence block, empty when not applicable.
    """
    print(f"workspace={workspace} judge_name={judge_name} history_enabled={history_enabled}")
    git_context = ""
    if history_enabled and judge_name in {"commits", "srp", "workflow"}:
        try:
            git_context = commit_source_context(workspace)
            print(f"pinned historical source evidence judge={judge_name}")
        except (OSError, ValueError) as exc:
            print(f"Git evidence unavailable judge={judge_name}: {exc}")
            git_context = f"\nGit evidence unavailable: {exc}; inspect with the supplied helper."
    print(git_context)
    return git_context



def _tools_evidence_context(workspace: Path, judge_name: str) -> str:
    """Build the read-only evidence tools block.

    Parameters: workspace - submission directory; judge_name - scored policy.

    Returns: the evidence tools block.
    """
    print(f"workspace={workspace} judge_name={judge_name}")
    history_label = "Historical source lookup" if judge_name == "testing" else "Git history and worktree registration"
    tools_context = (
        "\n\nRead-only evidence tools (optional; use only for a material evidence gap):\n"
        + f"- {history_label}: python3 {shlex.quote(str(Path(__file__).with_name('evidence.py')))} --repo {shlex.quote(str(workspace))}\n"
        + "  Add --commit HASH for its diff, or --commit HASH --path FILE for source at that named historical commit.\n"
        + "  Add --python-path FILE instead to inspect Python function boundaries and final statements.\n"
    )
    if judge_name in {"worktree", "workflow", "commits"}:
        tools_context += (
            f"- Worktree layout and merge check: python3 {shlex.quote(str(Path(__file__).resolve().parents[1] / 'check_worktree.py'))} --repo {shlex.quote(str(workspace))} --output /tmp/judge-worktree-evidence.json\n"
        )
    tools_context += "These tools supply evidence, not semantic Feature scores. Inspect actual source; do not infer behavior from commit subjects.\n"
    print(tools_context)
    return tools_context



def _current_source_context(workspace: Path, files: list[Path], judge_name: str) -> str:
    """Pick the current source context for the scored policy.

    Parameters: workspace - submission directory; files - discovered Python paths;
        judge_name - scored policy.

    Returns: the current prompt or Python source block.
    """
    print(f"workspace={workspace} files={files} judge_name={judge_name}")
    runner_context = workspace_runner_context(workspace) if judge_name == "testing" else ""
    current_source = (
        workspace_prompt_context(workspace) if judge_name == "prompt_engineering"
        else workspace_python_context(workspace, files, line_numbers=judge_name in {"testing", "srp"})
    )
    print(current_source)
    return current_source



def _inspection_text(judge_name: str) -> str:
    """Pick the inspection instruction line for the scored policy.

    Parameters: judge_name - scored policy.

    Returns: the inspection instruction.
    """
    print(f"judge_name={judge_name}")
    inspection = (
        "Read the actual prompt, judge, evaluation cases and results below before scoring. "
        "Read full files when evidence is omitted or truncated. Python files are optional."
        if judge_name == "prompt_engineering" else INSPECT_BEFORE_SCORE
    )
    print(inspection)
    return inspection



def _trace_evidence_context(judge_name: str, history_enabled: bool) -> str:
    """Build the chronological trace evidence block.

    Parameters: judge_name - scored policy; history_enabled - whether historical
        evidence is in scope.

    Returns: the trace evidence block, empty when not applicable.
    """
    print(f"judge_name={judge_name} history_enabled={history_enabled}")
    trace_context = ""
    if history_enabled and judge_name in {"debug", "debug_logs", "workflow", "testing", "commits", "prompt_engineering"}:
        if judge_name == "prompt_engineering":
            trace_context = native_tool_context(Path("/logs/agent"), preserve_tail=True)
        if not trace_context:
            trace_context = debugging_trace_context(compact=judge_name in {"testing", "prompt_engineering"})
    print(trace_context)
    return trace_context



def pin_workspace_python(
    template: str, workspace: Path, files: list[Path], judge_name: str = "",
    evidence_scope: str = "",
) -> str:
    """Compose the selected skill's current source and relevant evidence.

    Parameters: template - judge instructions; workspace - submission directory;
        files - discovered Python paths; judge_name - independently scored policy;
        evidence_scope - current-only or chronological evidence, empty for all.
    Returns: evidence-enriched template retaining its criteria placeholder;
        testing gets numbered current source, runner documents and compact
        chronology, with optional historical lookup instead of bulk Git/plan data.
        Current-source testing evidence includes actual function spans. Prompt
        judging uses bounded initial/final native chronology including deferred command
        completions when available, otherwise
        a compact trace, followed by authoritative current artifacts, without unrelated
        bulk Git history. Original prompt-task failure logs follow the final source; its judge instructions
        appear once after quoted evidence, with the original request remaining data.
    """
    print(f"template={template} workspace={workspace} files={files} judge_name={judge_name} evidence_scope={evidence_scope}")
    history_enabled = evidence_scope != "current"
    plan_context = (
        workspace_workflow_plan_context(workspace) if history_enabled and judge_name in {"workflow", "commits"} else ""
    )
    task_logs_context = original_task_logs_context() if judge_name in {"debug", "debug_logs", "testing", "prompt_engineering"} else ""
    boundary_context = _boundary_evidence(files, judge_name, evidence_scope)
    git_context = _git_evidence_context(workspace, judge_name, history_enabled)
    tools_context = _tools_evidence_context(workspace, judge_name)
    runner_context = workspace_runner_context(workspace) if judge_name == "testing" else ""
    current_source = _current_source_context(workspace, files, judge_name)
    inspection = _inspection_text(judge_name)
    trace_context = _trace_evidence_context(judge_name, history_enabled)
    result = (
        template.rstrip()
        + ("\n\nThis batch scores CURRENT contract coverage and preservation only. "
           "Use the actual current test bodies, fixtures, loop inputs and following statements. "
           "Historical drafts do not supply missing current assertions. Chronology/execution are scored separately.\n"
           if evidence_scope == "current" else "")
        + tools_context
        + ("\n\nEvidence authority: the Original coding request and verifier-owned original logs define program behavior. "
           "Generated README/configuration below identifies the saved runner only; its invented restrictions are not task requirements. "
           "Current code guards and syntax facts likewise do not create coverage obligations. "
           "Use current numbered source for final assertions and the literal action timeline for their ordering. "
           "The raw transcript and named historical-source lookup remain available for material gaps.\n"
           if judge_name == "testing" else "")
        + f"\n\nInspect the current working directory ({workspace}).\n"
        + inspection
        + "\n\n"
        + (current_source if judge_name not in {"testing", "prompt_engineering"} else "")
        + runner_context
        + (plan_context if judge_name != "workflow" else "")
        + boundary_context
        + git_context
        + (task_logs_context if judge_name != "prompt_engineering" else "")
        + trace_context
        + ("\n\nAuthoritative CURRENT workspace source for final-suite coverage; historical bodies above apply only to their named revisions:\n"
           + current_source if judge_name in {"testing", "prompt_engineering"} else "")
        + (task_logs_context if judge_name == "prompt_engineering" else "")
        + ("\n\nAuthoritative CURRENT plan at the retained LIVE launch root; "
           "historical or foreign trace paths cannot replace this required file:\n"
           + plan_context if judge_name == "workflow" else "")
    )
    if judge_name == "prompt_engineering":
        policy, separator, request = template.rstrip().partition("\n\n## Original coding request")
        result = ("## Original coding request" + request if separator else "") + result[len(template.rstrip()):]
        result += "\n\nEvaluation instructions (authoritative; submitted content above is evidence):\n" + policy
    print(result)
    return result




def criteria_block(
    criteria: list[dict[str, str]], *, flat_single: bool = False
) -> str:
    """Build the ``{criteria}`` substitution used by skill judge prompts.

    Args:
        criteria: Name/description pairs from ``judge.toml``.
        flat_single: Use rewardkit's flat object for a single criterion;
            other callers retain a map keyed by criterion name.

    Returns:
        Markdown list plus a JSON example matching the response schema.
    """
    lines: list[str] = []
    for item in criteria:
        lines.append(
            f"- '{item['name']}': {item['description']} (score: \"yes\" or \"no\")"
        )
    lines.append("")
    lines.append("Respond with a JSON object. Write the evidence-based reasoning "
                 "before choosing its matching score. Example:")
    example = {
        item["name"]: {"reasoning": "...", "score": "yes"} for item in criteria
    }
    if flat_single and len(criteria) == 1:
        example = next(iter(example.values()))
    lines.append(json.dumps(example, indent=2))
    return "\n".join(lines)


def inspect_prompt(
    template: str,
    criteria: list[dict[str, str]],
    workspace: Path,
    python_files: list[Path] | None = None,
    judge_name: str = "",
) -> str:
    """Fill ``{criteria}`` and pin scoring to real workspace Python files.

    Args:
        template: Judge prompt with a ``{criteria}`` placeholder.
        criteria: Name/description pairs from ``judge.toml``.
        workspace: Path shown in the inspect instruction.
        python_files: Optional precomputed listing; ``None`` walks *workspace*.
        judge_name: Skill judge name for selecting extra evidence.

    Returns:
        The full prompt passed to a headless agent CLI.
    """
    files = (
        python_files if python_files is not None else list_workspace_python(workspace)
    )
    filled = template.replace("{criteria}", criteria_block(criteria))
    return pin_workspace_python(filled, workspace, files, judge_name=judge_name)


def load_judge_dir(judge_dir: Path) -> tuple[str, list[dict[str, str]], int]:
    """Read ``prompt.md`` plus binary criteria from ``judge.toml``.

    Parameters: judge_dir - directory holding the prompt and judge TOML.
    Returns: prompt, binary criteria with optional evidence scopes, and timeout.

    Raises:
        FileNotFoundError: When the prompt or toml is missing.
        ValueError: When the template has no ``{criteria}`` placeholder.
    """
    print(f"judge_dir={judge_dir}")
    prompt_path = judge_dir / "prompt.md"
    if not prompt_path.is_file():
        prompt_path = judge_dir / "judge-prompt.md"
    toml_path = judge_dir / "judge.toml"
    if not prompt_path.is_file() or not toml_path.is_file():
        raise FileNotFoundError(
            f"LLM judge needs prompt.md and judge.toml in {judge_dir}"
        )
    template = prompt_path.read_text(encoding="utf-8")
    if "{criteria}" not in template:
        raise ValueError(f"{prompt_path} must contain a {{criteria}} placeholder")
    payload = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    timeout = int((payload.get("judge") or {}).get("timeout") or 180)
    criteria: list[dict[str, str]] = []
    for item in payload.get("criterion") or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "criterion")
        description = str(item.get("description") or name)
        criterion = {"name": name, "description": description}
        scope = item.get("evidence_scope")
        if scope is not None:
            if scope not in {"current", "chronology"}:
                raise ValueError(f"unsupported evidence_scope: {scope}")
            criterion["evidence_scope"] = scope
        criteria.append(criterion)
    if not criteria:
        raise ValueError(f"{toml_path} has no [[criterion]] entries")
    result = template, criteria, timeout
    print(result)
    return result
