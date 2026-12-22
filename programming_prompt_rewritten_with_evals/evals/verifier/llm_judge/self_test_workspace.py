"""Self-test groups for workspace listing, prompt pinning and retry reasons."""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any, Callable
from unittest.mock import patch

from .grok import score_with_grok
from .reliability import unreliable_score_reason
from .rewardkit import score_with_rewardkit, write_pinned_judge_dir
from .workspace import (
    list_workspace_python,
    listed_python_keys,
    pin_workspace_python,
    workflow_plan_issues,
    workspace_python_context,
)

Check = Callable[[str, bool, str], None]

def _check_listing_and_pin(check: Check, root: Path, listed: list) -> None:
    """Run workspace listing, source context and pinning checks.

    Parameters: check - case-recording callback; root - fixture workspace root; listed - listed workspace Python files

    Returns: None.
    """
    print(f"check={check.__name__} root={root} listed={listed}")
    check(
        "list_skips_junk",
        [path.name for path in listed] == ["temperature.py"],
        "listing keeps solution py and drops pycache/venv",
    )
    context = workspace_python_context(root, listed)
    check(
        "context_inlines_source",
        "def convert():" in context
        and "Score ONLY these Python files" in context,
        "prompt names and inlines the real file",
    )
    pinned = pin_workspace_python("Score it.\n{criteria}\n", root, listed)
    check(
        "pin_keeps_criteria_token",
        "{criteria}" in pinned and "temperature.py" in pinned,
        "rewardkit prompt still has {criteria} after pinning files",
    )
    print(None)


def _check_prompt_evidence(check: Check, root: Path, listed: list) -> None:
    """Run pinned prompt evidence ordering checks.

    Parameters: check - case-recording callback; root - fixture workspace root; listed - listed workspace Python files

    Returns: None.
    """
    print(f"check={check.__name__} root={root} listed={listed}")
    with patch("llm_judge.workspace.native_tool_context", return_value="Native chronology only"), \
            patch("llm_judge.workspace.debugging_trace_context", return_value="Duplicate JSON chronology"), \
            patch("llm_judge.workspace.commit_source_context", return_value="Unrelated Git history") as git_context:
        prompt_evidence = pin_workspace_python("Score {criteria}", root, listed, "prompt_engineering")
    check(
        "prompt_single_native_chronology",
        "Native chronology only" in prompt_evidence and "Duplicate JSON chronology" not in prompt_evidence
        and prompt_evidence.index("### temperature.py") > prompt_evidence.index("Native chronology only")
        and "Unrelated Git history" not in prompt_evidence and not git_context.called,
        "prompt judging uses one native timeline followed by authoritative current source",
    )
    with patch("llm_judge.workspace.native_tool_context", return_value=""), \
            patch("llm_judge.workspace.debugging_trace_context", return_value="Fallback JSON chronology"):
        prompt_evidence = pin_workspace_python("Score {criteria}", root, listed, "prompt_engineering")
    check(
        "prompt_chronology_fallback",
        "Fallback JSON chronology" in prompt_evidence,
        "prompt judging retains observed command evidence when native logs are unavailable",
    )
    original_log = "Original task-log evidence: want: independently expected result"
    with patch("llm_judge.workspace.original_task_logs_context", return_value=original_log):
        for judge_name in ("debug", "testing", "commenting"):
            evidence = pin_workspace_python("Score it.\n{criteria}\n", root, listed, judge_name)
            check(
                "original_logs_routed_" + judge_name,
                (original_log in evidence) == (judge_name in {"debug", "testing"}),
                "original regression logs reach debug and testing, without unrelated judge context",
            )
    with patch("llm_judge.workspace.original_task_logs_context", return_value=original_log):
        evidence = pin_workspace_python("Score {criteria}", root, listed, "prompt_engineering")
    check(
        "prompt_original_logs_after_final_source",
        evidence.index(original_log) > evidence.index("### temperature.py") and evidence.count(original_log) == 1,
        "literal original prompt failure logs remain visible after current source without duplication",
    )
    check(
        "prompt_policy_after_quoted_evidence",
        evidence.endswith("Score {criteria}") and evidence.count("Score {criteria}") == 1,
        "prompt judge instructions appear once after quoted evidence and original logs",
    )
    print(None)


def _check_citation_quotes(check: Check, root: Path, listed: list) -> None:
    """Run testing citation quote acceptance checks.

    Parameters: check - case-recording callback; root - fixture workspace root; listed - listed workspace Python files

    Returns: None.
    """
    print(f"check={check.__name__} root={root} listed={listed}")
    citation_source = root / "citation_fixture.py"
    citation_source.write_text("value = compute()\n", encoding="utf-8")
    for label, excerpt, line, expected in (
        ("exact", "value = compute()", 1, None),
        ("parenthetical", "value = compute()). More evidence follows.", 1, None),
        ("comma_prose", "value = compute(), but tests are absent.", 1, None),
        ("sentence_prose", "value = compute(). Tests are absent.", 1, None),
        ("fabricated", "value = invented()).", 1, "testing_citation_mismatch:testing_contract"),
        ("wrong_line", "value = compute()).", 2, "testing_citation_mismatch:testing_contract"),
        ("extra_statement", "value = compute(); other()", 1, "testing_citation_mismatch:testing_contract"),
        ("python_continuation", "value = compute(). other()", 1, "testing_citation_mismatch:testing_contract"),
    ):
        finding = [{"name": "testing_contract", "reward": 0.0, "raw": "no",
                    "reasoning": f"Missing tests. Citation: citation_fixture.py:{line} | {excerpt}"}]
        check(
            "testing_quote_" + label,
            unreliable_score_reason(finding, {citation_source.name}, judge_name="testing",
                                    python_files=[citation_source]) == expected,
            "complete source quotes allow surrounding prose while fabricated quotes and Python extensions still retry",
        )
    citation_source.unlink()
    print(None)


def _check_retry_reasons(check: Check, listed_keys: list, rk_rows: list) -> None:
    """Run unreliable-score retry reason checks.

    Parameters: check - case-recording callback; listed_keys - listed workspace keys; rk_rows - rewardkit detail rows fixture

    Returns: None.
    """
    print(f"check={check.__name__} listed_keys={listed_keys} rk_rows={rk_rows}")
    withheld = [
        {
            "name": "single_responsibility",
            "reward": 0.0,
            "reasoning": "Scoring is withheld until the workspace Python is inspected.",
        }
    ]
    check(
        "retry_not_inspected",
        unreliable_score_reason(withheld, listed_keys)
        == "not_inspected:single_responsibility",
        "skip-inspect no is flagged for retry",
    )
    check(
        "retry_wrong_path",
        unreliable_score_reason(rk_rows, listed_keys)
        == "wrong_path:function_commenting:app.py",
        "hallucinated app.py is flagged for retry",
    )
    passing_mapping = [{
        "name": "feature_commits", "reward": 0.0,
        "reasoning": "All requested Features have distinct working commits; score yes.",
    }]
    check(
        "retry_contradictory_feature_no",
        unreliable_score_reason(passing_mapping, listed_keys)
        == "contradictory_no:feature_commits",
        "a no verdict with a passing mapping is retried",
    )
    print(None)


def _check_contradictory_cases(check: Check, listed_keys: list) -> None:
    """Run contradictory and request-boundary retry cases.

    Parameters: check - case-recording callback; listed_keys - listed workspace keys

    Returns: None.
    """
    print(f"check={check.__name__} listed_keys={listed_keys}")
    for case_name, reasoning, expected in [
        ("retry_final_no_violation", "I find no criterion violation: every Feature has its own working commit.", "contradictory_no:feature_commits"),
        ("retry_final_retraction", "The ledger might split a sentence. Thus this is not a violation; all rows match.", "contradictory_no:feature_commits"),
        ("retry_terminal_no_violation_evidenced", "The capability maps to its own commit; no violation is evidenced.", "contradictory_no:feature_commits"),
        ("keep_earlier_no_violation_evidenced", "No violation is evidenced. However, the later capability was bundled.", None),
        ("keep_conditional_no_violation_evidenced", "If no violation is evidenced, this passes. The ledger actually omits a sentence.", None),
        ("keep_later_real_violation", "This is not a violation of the first Feature. The next Feature is bundled, so the criterion fails.", None),
        ("keep_conditional_reasoning", "If I find no criterion violation, I will pass it. The ledger actually splits a sentence.", None),
    ]:
        check(
            case_name,
            unreliable_score_reason([
                {"name": "feature_commits", "reward": 0.0, "reasoning": reasoning}
            ], listed_keys) == expected,
            "final contradictions retry; later and conditional failures remain scored",
        )
    for case_name, source, reasoning, expected in [
        ("retry_invented_request_period", "It should store a value) and may read it.", 'The source has a period after “value)” and starts another sentence.', "request_boundary_conflict:feature_commits"),
        ("keep_actual_request_period", "It should store a value). It should read it.", 'The source has a period after “value)” and starts another sentence.', None),
        ("keep_conditional_period_claim", "It should store a value) and may read it.", 'If the source has a period after “value)”, it is a separate sentence.', None),
    ]:
        check(
            case_name,
            unreliable_score_reason([
                {"name": "feature_commits", "reward": 0.0, "reasoning": reasoning}
            ], listed_keys, request_text=source) == expected,
            "literal request punctuation is checked without deriving Feature counts",
        )
    print(None)


def _check_source_conflict(check: Check, root: Path, listed_keys: list) -> None:
    """Run logging source-conflict retry checks.

    Parameters: check - case-recording callback; root - fixture workspace root; listed_keys - listed workspace keys

    Returns: None.
    """
    print(f"check={check.__name__} root={root} listed_keys={listed_keys}")
    history_helper = root / "bank.py"
    history_helper.write_text(
        "def _account_history(name):\n"
        "    result = name\n"
        "    print(result)\n"
        "    return result\n",
        encoding="utf-8",
    )
    alleged_fallthrough = [{
        "name": "entry_exit_prints", "reward": 0.0,
        "reasoning": "`_account_history` has a reachable normal fallthrough "
        "with no return, so its implicit None exit is not printed.",
    }]
    check(
        "retry_source_conflict_final_return",
        unreliable_score_reason(
            alleged_fallthrough, listed_keys, judge_name="logging",
            python_files=[history_helper],
        ) == "source_conflict:entry_exit_prints:_account_history",
        "an implicit-exit claim contradicted by a final return is retried",
    )
    history_helper.write_text(
        "def _account_history(name):\n"
        "    result = name\n"
        "    print(result)\n",
        encoding="utf-8",
    )
    check(
        "allow_real_fallthrough",
        unreliable_score_reason(
            alleged_fallthrough, listed_keys, judge_name="logging",
            python_files=[history_helper],
        ) is None,
        "a real implicit exit remains a scored failure",
    )
    print(None)


def _check_pinned_judge_dir(check: Check, root: Path, listed: list, judge_src: Path) -> None:
    """Run the pinned rewardkit judge dir check.

    Parameters: check - case-recording callback; root - fixture workspace root; listed - listed workspace Python files; judge_src - judge_src

    Returns: None.
    """
    print(f"check={check.__name__} root={root} listed={listed} judge_src={judge_src}")
    judge_src.mkdir()
    (judge_src / "prompt.md").write_text(
        "Score commenting.\n{criteria}\n", encoding="utf-8"
    )
    (judge_src / "judge.toml").write_text(
        "[judge]\njudge = \"codex\"\ntimeout = 180\n"
        "prompt_template = \"prompt.md\"\n\n"
        "[[criterion]]\nname = \"function_commenting\"\n"
        "description = \"docs\"\ntype = \"binary\"\n",
        encoding="utf-8",
    )
    work = write_pinned_judge_dir(judge_src, root, listed)
    prompt_text = (work / "prompt.md").read_text(encoding="utf-8")
    check(
        "pinned_judge_dir",
        "{criteria}" in prompt_text
        and prompt_text.rindex('"reasoning"') < prompt_text.rindex('"score"')
        and "def convert():" in prompt_text
        and (work / "judge.toml").is_file(),
        "temp rewardkit dir lists real Python and supplies the shared reasoning-first criteria example",
    )
    shutil.rmtree(work, ignore_errors=True)
    print(None)


def _check_rewardkit_retry(check: Check, root: Path, listed: list, commenting: list, judge_src: Path) -> None:
    """Run the rewardkit retry-once check.

    Parameters: check - case-recording callback; root - fixture workspace root; listed - listed workspace Python files; commenting - commenting criteria fixture; judge_src - judge_src

    Returns: None.
    """
    print(f"check={check.__name__} root={root} listed={listed} commenting={commenting} judge_src={judge_src}")
    calls: list[str] = []

    def fake_rewardkit(**kwargs: Any) -> None:
        """Write an invented-path result followed by a valid result.

        Parameters: kwargs - rewardkit invocation arguments.

        Returns: None.
        """
        calls.append(str(kwargs["work"]))
        work_dir = Path(kwargs["output"]).parent
        score = 1.0 if len(calls) > 1 else 0.0
        details = {
            "commenting": {
                "score": score,
                "criteria": [
                    {
                        "name": "function_commenting",
                        "value": score,
                        "raw": "yes" if score else "no",
                        "reasoning": (
                            "temperature.py has Parameters:"
                            if score
                            else "Checked /Projects/app/app.py"
                        ),
                    }
                ],
            }
        }
        Path(kwargs["output"]).write_text(
            json.dumps({"reward": score}) + "\n", encoding="utf-8"
        )
        (work_dir / "reward-details.json").write_text(
            json.dumps(details) + "\n", encoding="utf-8"
        )

    raw_retry, rows_retry = score_with_rewardkit(
        agent="codex",
        judge_dir=judge_src,
        workspace=root,
        files=listed,
        model="gpt-6-luna",
        effort="low",
        timeout=180,
        criteria=commenting,
        invoke=fake_rewardkit,
    )
    check(
        "rewardkit_retry_once",
        len(calls) == 2
        and rows_retry[0]["reward"] == 1.0
        and "yes" in raw_retry,
        "Codex/CC path retries once on invented app.py",
    )
    print(None)


def _check_grok_retry(check: Check, root: Path, listed: list, criteria: list) -> None:
    """Run the Grok retry-once check.

    Parameters: check - case-recording callback; root - fixture workspace root; listed - listed workspace Python files; criteria - judge criteria list

    Returns: None.
    """
    print(f"check={check.__name__} root={root} listed={listed} criteria={criteria}")
    grok_calls: list[str] = []

    def fake_grok(**kwargs: Any) -> str:
        """Return one unreliable Grok score and then a usable score.

        Parameters: kwargs - Grok invocation arguments.

        Returns: serialized criterion score.
        """
        grok_calls.append(str(kwargs["prompt"]))
        score = "no" if len(grok_calls) == 1 else "yes"
        reasoning = (
            "Scoring is withheld until the workspace Python is inspected."
            if len(grok_calls) == 1
            else "temperature.py splits parse and core"
        )
        return json.dumps(
            {
                "single_responsibility": {
                    "score": score,
                    "reasoning": reasoning,
                }
            }
        )

    grok_raw, grok_rows = score_with_grok(
        template="Score it.\n{criteria}\n",
        criteria=criteria,
        workspace=root,
        files=listed,
        model="grok-4.6",
        effort="low",
        timeout=180,
        invoke=fake_grok,
    )
    check(
        "grok_retry_once",
        len(grok_calls) == 2
        and "RETRY" in grok_calls[1]
        and grok_rows[0]["reward"] == 1.0
        and "yes" in grok_raw,
        "Grok path retries once on skip-inspect",
    )
    print(None)


def _check_workflow_plan_issues(check: Check, root: Path) -> None:
    """Check that plan issues reach only the workflow judge.

    Parameters: check - case-recording callback; root - fixture workspace without a plan file.
    Returns: None.
    """
    print(f"check={check.__name__} root={root}")
    issues = workflow_plan_issues("workflow", root)
    check("workflow_judge_receives_plan_issues", bool(issues) and "is missing or unreadable" in issues[0], str(issues))
    check("other_judges_skip_plan_issues", workflow_plan_issues("testing", root) is None, "testing has no plan issues")
    print(None)


def run_workspace_checks(check: Check, criteria: list, commenting: list, rk_rows: list) -> None:
    """Run every workspace fixture check group against one temporary workspace.

    Parameters: check - case-recording callback; criteria - judge criteria list;
        commenting - commenting criteria fixture; rk_rows - rewardkit rows fixture.

    Returns: None.
    """
    print(f"check={check.__name__} criteria={criteria} commenting={commenting} rk_rows={rk_rows}")
    with tempfile.TemporaryDirectory(prefix="llm-judge-") as raw:
        root = Path(raw)
        (root / "temperature.py").write_text(
            "def convert():\n    return 0\n", encoding="utf-8"
        )
        cache = root / "__pycache__"
        cache.mkdir()
        (cache / "ignored.py").write_text("# junk\n", encoding="utf-8")
        venv_pkg = root / ".venv" / "lib"
        venv_pkg.mkdir(parents=True)
        (venv_pkg / "site.py").write_text("# venv\n", encoding="utf-8")
        listed = list_workspace_python(root)
        listed_keys = listed_python_keys(listed, root)
        judge_src = root / "judge"
        _check_listing_and_pin(check, root, listed)
        _check_prompt_evidence(check, root, listed)
        _check_citation_quotes(check, root, listed)
        _check_retry_reasons(check, listed_keys, rk_rows)
        _check_contradictory_cases(check, listed_keys)
        _check_source_conflict(check, root, listed_keys)
        _check_pinned_judge_dir(check, root, listed, judge_src)
        _check_rewardkit_retry(check, root, listed, commenting, judge_src)
        _check_grok_retry(check, root, listed, criteria)
        _check_workflow_plan_issues(check, root)
    print(None)
