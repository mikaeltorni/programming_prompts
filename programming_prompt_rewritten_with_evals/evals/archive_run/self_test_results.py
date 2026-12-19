"""Results-index, rate-limit and native-quota fixture checks."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from .harbor_copy import archive_jobs_root, write_meta
from .infrastructure import trial_infrastructure_failure
from .ratelimit import trial_is_ratelimited
from .results_index import (
    format_runtime,
    looks_like_results_table,
    parse_results_table,
    prepend_results_line,
    rebuild_results_index,
    run_elapsed_seconds,
)
from .self_test_fixtures import _git, _write_results_fixture

Record = Callable[[str, bool, str], None]

def _check_runtime_format(record: Record) -> None:
    """Run format_runtime checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    record("runtime_format_zero", format_runtime(0) == "0h 00m 00s", format_runtime(0))
    record("runtime_format_hms", format_runtime(3723) == "1h 02m 03s", format_runtime(3723))
    record(
        "runtime_format_long",
        format_runtime(2 * 3600 + 15 * 60 + 3) == "2h 15m 03s",
        format_runtime(2 * 3600 + 15 * 60 + 3),
    )
    record("runtime_format_missing", format_runtime(None) == "-", format_runtime(None))
    local_tz = datetime.now().astimezone().tzinfo
    stamp_start = datetime(2026, 8, 16, 10, 0, 0, tzinfo=local_tz)
    stamp_end = stamp_start + timedelta(hours=0, minutes=9, seconds=3)
    stamp_elapsed = run_elapsed_seconds(
        {
            "timestamp": "2026-08-16_100000_99",
            "archived_at": stamp_end.astimezone(timezone.utc).isoformat(),
        }
    )
    record(
        "runtime_from_stamp",
        format_runtime(stamp_elapsed) == "0h 09m 03s",
        format_runtime(stamp_elapsed),
    )
    in_progress = run_elapsed_seconds(
        {"started_at": "2026-08-16T10:00:00+00:00"},
        now=datetime(2026, 8, 16, 11, 2, 3, tzinfo=timezone.utc),
    )
    record(
        "runtime_in_progress_uses_now",
        format_runtime(in_progress) == "1h 02m 03s",
        format_runtime(in_progress),
    )
    print(None)


def _check_mtime(record: Record) -> None:
    """Run the summary-mtime runtime check.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    with tempfile.TemporaryDirectory(prefix="archive-mtime-") as raw_mtime:
        mtime_root = Path(raw_mtime)
        stale = _write_results_fixture(
            mtime_root, "2026-08-16_100000_mtime", mode="positive",
            harness="codex", eval_agent="codex", overall=1.0, skill_ok=1.0,
            started_at="2026-08-16T10:00:00+00:00",
            archived_at="2026-08-16T10:00:01+00:00",
        )
        summary = stale / "01-SUMMARY.txt"
        summary.write_text("summary\n", encoding="utf-8")
        start_ts = datetime(2026, 8, 16, 10, 0, 0, tzinfo=timezone.utc).timestamp()
        os.utime(summary, (start_ts + 14 * 60, start_ts + 14 * 60))
        mtime_index = rebuild_results_index(mtime_root)
        mtime_rows = parse_results_table(mtime_index.read_text(encoding="utf-8"))
        record(
            "runtime_from_summary_mtime",
            bool(mtime_rows) and mtime_rows[0]["Runtime"] == "0h 14m 00s",
            mtime_rows[0].get("Runtime", "") if mtime_rows else "missing",
        )
    print(None)


def _check_index_rows(record: Record, runs_root: Path, index: Path) -> None:
    """Run the results-index table row checks.

    Parameters: record - case-recording callback; runs_root - fixture runs root; index - results index path.

    Returns: None.
    """
    print(f"record={record.__name__} runs_root={runs_root} index={index}")
    text = index.read_text(encoding="utf-8")
    rows = parse_results_table(text)
    record(
        "results_newest_first",
        len(rows) == 2 and rows[0]["Run"] == "2026-08-16_110000_2",
        f"rows={len(rows)} first={rows[0]['Run'] if rows else ''}",
    )
    record(
        "results_has_header",
        looks_like_results_table(text) and text.splitlines()[0].startswith("Run"),
        text.splitlines()[0] if text else "missing",
    )
    headers = [cell.strip() for cell in text.splitlines()[0].split(" | ")]
    record(
        "results_pass_before_runtime",
        headers[:3] == ["Run", "Pass", "Runtime"],
        str(headers[:5]),
    )
    record(
        "results_ratelimit_after_scored",
        "Pass" in headers
        and "RateLimit" in headers
        and headers.index("RateLimit") == headers.index("Scored") + 1,
        str(headers),
    )
    record(
        "results_ratelimit_zero",
        bool(rows) and rows[0].get("RateLimit") == "0",
        rows[0].get("RateLimit", "") if rows else "missing",
    )
    record(
        "results_infra_column",
        "Infra" in headers
        and headers.index("Infra") == headers.index("RateLimit") + 1
        and bool(rows)
        and rows[0].get("Infra") == "0",
        str(headers),
    )
    record(
        "results_runtime_hms",
        bool(rows)
        and rows[0]["Runtime"] == "1h 02m 03s"
        and rows[1]["Runtime"] == "0h 09m 03s",
        f"{rows[0].get('Runtime') if rows else ''} {rows[1].get('Runtime') if len(rows) > 1 else ''}",
    )
    record(
        "results_table_pass",
        rows[0]["Pass"] == "1/1"
        and rows[0]["srp"] == "1/1"
        and rows[0]["calculator"] == "1/1"
        and rows[0]["Mode"] == "positive"
        and rows[0]["Harness"] == "grok"
        and rows[0]["Judge"] == "grok",
        str(rows[0]) if rows else "missing",
    )
    record(
        "results_skips_agent_skill_file",
        "srp-codex" not in text.splitlines()[0],
        "per-agent 03-reward-srp-codex.json is not a column",
    )
    record(
        "results_baseline_fail",
        rows[1]["Pass"] == "0/1" and rows[1]["Mode"] == "baseline",
        str(rows[1]) if len(rows) > 1 else "missing",
    )
    print(None)


def _check_index_legacy(record: Record, runs_root: Path, index: Path) -> None:
    """Run the legacy one-liner wipe checks.

    Parameters: record - case-recording callback; runs_root - fixture runs root; index - results index path.

    Returns: None.
    """
    print(f"record={record.__name__} runs_root={runs_root} index={index}")
    extra = _write_results_fixture(
        runs_root, "2026-08-16_120000_3", mode="positive",
        harness="codex", eval_agent="codex", overall=1.0, skill_ok=1.0,
        started_at="2026-08-16T12:00:00+00:00",
        archived_at="2026-08-16T14:15:03+00:00",
    )
    prepend_results_line(runs_root, extra)
    prepend_results_line(runs_root, extra)
    rows = parse_results_table(index.read_text(encoding="utf-8"))
    record(
        "results_prepend_dedupes",
        len(rows) == 3 and rows[0]["Run"] == "2026-08-16_120000_3",
        f"rows={len(rows)} first={rows[0]['Run'] if rows else ''}",
    )
    record(
        "results_prepend_runtime",
        bool(rows) and rows[0]["Runtime"] == "2h 15m 03s",
        rows[0].get("Runtime", "") if rows else "missing",
    )
    record(
        "results_body_below_header",
        index.read_text(encoding="utf-8").splitlines()[2].startswith(
            "2026-08-16_120000_3"
        ),
        "newest data row sits under the header",
    )
    index.write_text(
        "2026-08-11_old mode=positive harness=codex pass=1/1\n",
        encoding="utf-8",
    )
    prepend_results_line(runs_root, extra)
    replaced = index.read_text(encoding="utf-8")
    record(
        "results_replaces_legacy",
        looks_like_results_table(replaced)
        and "mode=positive" not in replaced.splitlines()[0]
        and len(parse_results_table(replaced)) == 1
        and parse_results_table(replaced)[0]["Run"] == "2026-08-16_120000_3",
        "legacy one-liners are wiped",
    )
    print(None)


def _run_results_index_checks(record: Record) -> None:
    """Run the results-index fixture checks against one temporary runs root.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    with tempfile.TemporaryDirectory(prefix="archive-results-") as raw:
        runs_root = Path(raw)
        _write_results_fixture(
            runs_root, "2026-08-16_100000_1", mode="baseline",
            harness="codex", eval_agent="cc", overall=0.0, skill_ok=0.0,
            started_at="2026-08-16T10:00:00+00:00",
            archived_at="2026-08-16T10:09:03+00:00",
        )
        _write_results_fixture(
            runs_root, "2026-08-16_110000_2", mode="positive",
            harness="grok", eval_agent="grok", overall=1.0, skill_ok=1.0,
            started_at="2026-08-16T11:00:00+00:00",
            archived_at="2026-08-16T12:02:03+00:00",
        )
        index = rebuild_results_index(runs_root)
        _check_index_rows(record, runs_root, index)
        _check_index_legacy(record, runs_root, index)
    print(None)


def _check_ratelimit_index(record: Record) -> None:
    """Run the rate-limited results-index checks.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    with tempfile.TemporaryDirectory(prefix="archive-ratelimit-") as raw_rl:
        rl_root = Path(raw_rl)
        rl_run = _write_results_fixture(
            rl_root, "2026-08-26_130000_rl", mode="positive",
            harness="codex", eval_agent="cc", overall=1.0, skill_ok=1.0,
            started_at="2026-08-26T10:00:00+00:00",
            archived_at="2026-08-26T10:10:00+00:00",
        )
        flagged = rl_run / "jobs" / "codex-skills" / "trials" / "counter__flag"
        flagged.mkdir(parents=True)
        (flagged / "01-reward.json").write_text(
            '{"reward": 0.0, "ratelimit": true}\n', encoding="utf-8"
        )
        heuristic = rl_run / "jobs" / "codex-skills" / "trials" / "todo__heur"
        heuristic.mkdir(parents=True)
        (heuristic / "01-reward.json").write_text('{"reward": 0.0}\n', encoding="utf-8")
        (heuristic / "10-test-stdout.txt").write_text(
            "CalledProcessError: Command '['uvx', '--from', 'harbor-rewardkit@0.1.7', "
            "'rewardkit', '--judge', 'codex']' returned non-zero exit status 1.\n",
            encoding="utf-8",
        )
        timeout = rl_run / "jobs" / "codex-skills" / "trials" / "shop__timeout"
        timeout.mkdir(parents=True)
        (timeout / "01-reward.json").write_text(
            '{"reward": 0.0}\n', encoding="utf-8"
        )
        (timeout / "20-exception.txt").write_text(
            "Traceback (most recent call last):\n"
            "harbor.trial.errors.AgentTimeoutError: agent timed out\n",
            encoding="utf-8",
        )
        record(
            "results_timeout_reads_archived_exception",
            trial_infrastructure_failure(timeout) == "agent timeout",
            "final archived exception identifies an incomplete trial",
        )
        expired = rl_run / "jobs" / "codex-skills" / "trials" / "bank__auth"
        expired.mkdir(parents=True)
        (expired / "01-reward.json").write_text(
            '{"reward": 0.0}\n', encoding="utf-8"
        )
        (expired / "20-exception.txt").write_text(
            "harbor.agents.installed.base.UnknownApiError: "
            "API Error: 401 OAuth access token has expired.\n",
            encoding="utf-8",
        )
        record(
            "results_expired_auth_is_infrastructure",
            trial_infrastructure_failure(expired) == "agent authentication expired",
            "expired agent OAuth is not a scored trial",
        )
        rl_rows = parse_results_table(
            rebuild_results_index(rl_root).read_text(encoding="utf-8")
        )
        record(
            "results_ratelimit_excludes_from_pass",
            bool(rl_rows)
            and rl_rows[0]["Trials"] == "5"
            and rl_rows[0]["Scored"] == "1"
            and rl_rows[0]["Pass"] == "1/1"
            and rl_rows[0]["RateLimit"] == "1"
            and rl_rows[0]["Infra"] == "3",
            str(rl_rows[0]) if rl_rows else "missing",
        )
    print(None)


def _check_harbor_rl(record: Record) -> None:
    """Run the Harbor stdout quota classification check.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    with tempfile.TemporaryDirectory(prefix="archive-harbor-rl-") as raw_live:
        live = Path(raw_live) / "trial"
        (live / "verifier").mkdir(parents=True)
        (live / "verifier" / "reward.json").write_text(
            '{"reward": 0.0}\n', encoding="utf-8"
        )
        (live / "verifier" / "test-stdout.txt").write_text(
            "CalledProcessError: Agent CLI 'claude' exited with code 1: "
            '{"is_error":[REDACTED],"duration_api_ms":0}\n',
            encoding="utf-8",
        )
        record(
            "results_generic_judge_error_is_not_quota",
            not trial_is_ratelimited(live),
            "a generic CLI failure in Harbor stdout does not establish quota",
        )
    print(None)


def _check_agent_rl(record: Record) -> None:
    """Run the agent log quota classification check.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    with tempfile.TemporaryDirectory(prefix="archive-agent-rl-") as raw_agent:
        live = Path(raw_agent) / "trial"
        live.mkdir()
        (live / "01-reward.json").write_text('{"reward": 0.0}\n', encoding="utf-8")
        (live / "21-trial.log").write_text(
            "Classified failed command as ApiRateLimitError "
            "(pattern: 'too many requests')\n",
            encoding="utf-8",
        )
        record(
            "results_ratelimit_reads_coding_agent_log",
            trial_is_ratelimited(live),
            "Harbor 21-trial.log ApiRateLimitError is a rate-limit skip",
        )
    print(None)


def _check_recovered_rl(record: Record) -> None:
    """Run the recovered coding 429 check.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    with tempfile.TemporaryDirectory(prefix="archive-recovered-rl-") as raw_ok:
        live = Path(raw_ok) / "trial"
        live.mkdir()
        (live / "01-reward.json").write_text('{"reward": 1.0}\n', encoding="utf-8")
        (live / "21-trial.log").write_text(
            "Classified failed command as ApiRateLimitError "
            "(pattern: 'too many requests')\n",
            encoding="utf-8",
        )
        record(
            "results_ratelimit_ignores_recovered_coding_429",
            not trial_is_ratelimited(live),
            "ApiRateLimitError after a 1.0 reward is a pass, not a skip",
        )
    print(None)


def _check_native_rl_cases(record: Record) -> None:
    """Run the native judge quota case loop.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    for name, relative, content, limited in (
        ("native_judge_usage", "verifier/test-stdout.txt",
         "ERROR: You’ve hit your usage limit. Try again later.", True),
        ("recovered_native_retry_with_semantic_no", "agent/codex.txt",
         "\n".join(json.dumps(event) for event in (
             {"type": "error", "message": "Reconnecting... last status: 429 Too Many Requests"},
             {"type": "turn.completed"},
         )), False),
        ("terminal_quota_after_prior_success", "agent/codex.txt",
         "\n".join(json.dumps(event) for event in (
             {"type": "turn.completed"},
             {"type": "error", "message": "You've hit your usage limit."},
             {"type": "turn.failed", "error": {"message": "You've hit your usage limit."}},
         )), True),
        ("native_coding_usage", "agent/codex.txt",
         json.dumps({"type": "error", "message": "You've hit your usage limit."}), True),
        ("native_failed_turn_usage", "agent/codex.txt",
         json.dumps({"type": "turn.failed", "error": {"message": "You’ve hit your usage limit."}}), True),
        ("quoted_usage_is_data", "agent/codex.txt",
         json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": "You've hit your usage limit."}}), False),
        ("native_nonquota_error", "agent/codex.txt",
         json.dumps({"type": "error", "message": "invalid configuration"}), False),
    ):
        with tempfile.TemporaryDirectory(prefix="archive-native-quota-") as raw:
            trial = Path(raw)
            diagnostic = trial / relative
            diagnostic.parent.mkdir(parents=True)
            diagnostic.write_text(content + "\n", encoding="utf-8")
            record(name, trial_is_ratelimited(trial) is limited,
                   "only explicit provider failure records identify native quota exhaustion")
    print(None)


def run_results_checks(record: Record) -> None:
    """Run every results fixture check group in order.

    Parameters: record - case-recording callback.

    Returns: None.
    """
    print(f"record={record.__name__}")
    _check_runtime_format(record)
    _check_mtime(record)
    _run_results_index_checks(record)
    _check_ratelimit_index(record)
    _check_harbor_rl(record)
    _check_agent_rl(record)
    _check_recovered_rl(record)
    _check_native_rl_cases(record)
    print(None)
