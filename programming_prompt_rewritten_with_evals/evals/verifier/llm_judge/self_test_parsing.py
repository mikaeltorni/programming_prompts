"""Self-test groups for score parsing, backends, judge env and judge commands."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from .grok import DEFAULT_MAX_TURNS, build_grok_command
from .homes import claude_judge_env, claude_wrapper_script
from .rewardkit import _rewardkit_error_excerpt, rewardkit_backend
from .scores import parse_scores, response_schema, rows_from_rewardkit_details
from .workspace import inspect_prompt

Check = Callable[[str, bool, str], None]

def _check_score_parsing(check: Check, criteria: list) -> list:
    """Run parse_scores envelope and fencing checks; return the commenting criteria fixture.

    Parameters: check - case-recording callback; criteria - judge criteria list

    Returns: the produced fixture rows.
    """
    print(f"check={check.__name__} criteria={criteria}")
    rows = parse_scores(
        '{"score": "yes", "reasoning": "parse helper plus core"}', criteria
    )
    check(
        "parse_yes",
        rows[0]["reward"] == 1.0 and rows[0]["raw"] == "yes",
        "flat yes maps to reward 1.0",
    )
    rows_no = parse_scores(
        "```json\n{\"score\": \"no\", \"reasoning\": \"monolith\"}\n```",
        criteria,
    )
    check("parse_fence_no", rows_no[0]["reward"] == 0.0, "fenced no maps to 0.0")
    commenting = [{"name": "function_commenting", "description": "docs"}]
    envelope = {
        "type": "result",
        "subtype": "success",
        "is_error": False,
        "result": "Here's a summary...",
        "structured_output": {
            "function_commenting": {
                "score": "yes",
                "reasoning": "Parameters and Returns present",
            }
        },
    }
    env_rows = parse_scores(json.dumps(envelope), commenting)
    check(
        "parse_grok_envelope",
        env_rows[0]["reward"] == 1.0,
        "unwrap structured_output from --output-format json",
    )
    text_envelope = {
        "structuredOutput": {},
        "structuredOutputError": "schema mismatch",
        "text": json.dumps(
            {
                "function_commenting": {
                    "score": "yes",
                    "reasoning": "All seven functions in counter.py have Parameters:",
                }
            }
        ),
    }
    text_rows = parse_scores(json.dumps(text_envelope), commenting)
    check(
        "parse_grok_text_when_structured_output_fails",
        text_rows[0]["reward"] == 1.0
        and "counter.py" in text_rows[0]["reasoning"],
        "unwrap scores from envelope text after structuredOutputError",
    )
    named = parse_scores(
        '{"function_commenting": {"score": "no", "reasoning": "Args:"}}',
        commenting,
    )
    check("parse_named_key", named[0]["reward"] == 0.0, "criterion-name key")
    result = commenting
    print(result)
    return result


def _check_backends_and_env(check: Check) -> None:
    """Run rewardkit backend mapping, Claude wrapper and judge env checks.

    Parameters: check - case-recording callback

    Returns: None.
    """
    print(f"check={check.__name__}")
    check(
        "backend_cc",
        rewardkit_backend("cc") == "claude-code",
        "cc maps to rewardkit claude-code",
    )
    check(
        "backend_codex",
        rewardkit_backend("codex") == "codex",
        "codex maps to rewardkit codex",
    )
    wrapper = claude_wrapper_script("/usr/bin/claude", "low")
    check(
        "claude_wrapper_bypass",
        "--permission-mode bypassPermissions" in wrapper and "--effort" in wrapper,
        "Claude PATH wrapper injects effort and bypassPermissions",
    )
    cc_env = claude_judge_env(Path("/tmp/claude-judge-x"), "secret-token")
    check(
        "claude_judge_env_config_dir",
        cc_env.get("CLAUDE_CONFIG_DIR") == "/tmp/claude-judge-x"
        and cc_env.get("CLAUDE_FORCE_OAUTH") == "true"
        and cc_env.get("CLAUDE_CODE_OAUTH_TOKEN") == "secret-token",
        "Claude judge overlay includes writable config dir and OAuth",
    )
    cc_env_no_token = claude_judge_env(Path("/tmp/claude-judge-x"), "")
    check(
        "claude_judge_env_omits_empty_token",
        "CLAUDE_CODE_OAUTH_TOKEN" not in cc_env_no_token
        and cc_env_no_token.get("CLAUDE_CONFIG_DIR") == "/tmp/claude-judge-x",
        "empty token is not exported as a blank OAuth env var",
    )
    excerpt = _rewardkit_error_excerpt(
        "Downloading litellm (23.1MiB)\n"
        "Installed 56 packages in 1.59s\n"
        "Exception Group Traceback: claude-code failed\n"
    )
    check(
        "rewardkit_error_skips_downloads",
        "Downloading" not in excerpt and "claude-code failed" in excerpt,
        "failed-judge logs keep the exception, not uvx download spam",
    )
    print(None)


def _check_commands_and_details(check: Check, criteria: list, schema: dict, commenting: list) -> list:
    """Run judge command, rewardkit detail and inspect-prompt checks; return the detail rows.

    Parameters: check - case-recording callback; criteria - judge criteria list; schema - response schema fixture; commenting - commenting criteria fixture

    Returns: the produced fixture rows.
    """
    print(f"check={check.__name__} criteria={criteria} schema={schema} commenting={commenting}")
    command = build_grok_command(
        prompt="score this",
        schema=schema,
        workspace=Path("/Projects/app"),
        model="grok-4.6",
        effort="low",
    )
    check(
        "cmd_max_turns",
        "--max-turns" in command and str(DEFAULT_MAX_TURNS) in command,
        "judge CLI allows tool rounds before JSON",
    )
    rk_details = {
        "commenting": {
            "score": 0.0,
            "criteria": [
                {
                    "name": "function_commenting",
                    "value": 0.0,
                    "raw": "no",
                    "reasoning": "Checked /Projects/app/app.py; missing Parameters:",
                }
            ],
            "judge_output": "{}",
        }
    }
    rk_rows = rows_from_rewardkit_details(rk_details, commenting)
    check(
        "rewardkit_details_keyed",
        rk_rows[0]["reward"] == 0.0
        and "app.py" in rk_rows[0]["reasoning"],
        "unwrap rewardkit {name: {criteria}} details",
    )
    filled = inspect_prompt(
        "Score it.\n{criteria}\n", criteria, Path("/Projects/app"), python_files=[]
    )
    check(
        "inspect_before_score",
        "inlined source counts as reading the file" in filled
        and "truncated or omitted" in filled
        and "Do not answer no merely because" in filled,
        "prompt accepts complete inlined source and requires tools for gaps",
    )
    result = rk_rows
    print(result)
    return result


def run_parsing_checks(check: Check, criteria: list) -> tuple:
    """Run every score-parsing check group in order.

    Parameters: check - case-recording callback; criteria - judge criteria list.

    Returns: the commenting criteria and rewardkit rows fixtures.
    """
    print(f"check={check.__name__} criteria={criteria}")
    schema = response_schema(criteria)
    commenting = _check_score_parsing(check, criteria)
    _check_backends_and_env(check)
    rk_rows = _check_commands_and_details(check, criteria, schema, commenting)
    result = (commenting, rk_rows)
    print(result)
    return result
