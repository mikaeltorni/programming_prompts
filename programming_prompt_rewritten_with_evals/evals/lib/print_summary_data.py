"""Data extraction helpers for the Harbor trial summary printer."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from collections import defaultdict
from contextlib import redirect_stderr
from dataclasses import dataclass
from io import StringIO
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from archive_run.infrastructure import trial_infrastructure_failure
from archive_run.ratelimit import trial_is_ratelimited
from archive_run.results_index import format_runtime, run_elapsed_seconds
from harbor_agents.harness_spec import HARNESSES, identify_harness


def _eval_agent_from_reward_name(skill: str) -> tuple[str, str] | None:
    """Return (skill, eval_agent) when *skill* is a per-eval-agent reward file stem."""
    for agent in HARNESSES:
        suffix = f"-{agent}"
        if skill.endswith(suffix) and skill != agent:
            return skill[: -len(suffix)], agent
    return None


def _load_json(path: Path) -> dict | None:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    # Harbor scrubs sensitive env VALUES from trial outputs. Flags like
    # CODEX_FORCE_AUTH_JSON=1 make the literal "1" a secret, so
    # {"reward": 1.0} becomes invalid {"reward": [REDACTED].0}. Restore only
    # that numeric reward pattern (not long-token [REDACTED] placeholders).
    if "[REDACTED]" in text:
        text = re.sub(
            r'("reward"\s*:\s*)\[REDACTED\](\.0\b)?',
            lambda m: f"{m.group(1)}1{m.group(2) or ''}",
            text,
        )
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _reward_from_job_result(trial_dir: Path) -> float | None:
    """Fall back to the parent Harbor job result.json reward_stats map."""
    job_result = trial_dir.parent / "result.json"
    payload = _load_json(job_result)
    if not payload:
        return None
    stats = payload.get("stats")
    if not isinstance(stats, dict):
        return None
    evals = stats.get("evals")
    if not isinstance(evals, dict):
        return None
    trial_name = trial_dir.name
    for eval_payload in evals.values():
        if not isinstance(eval_payload, dict):
            continue
        reward_stats = eval_payload.get("reward_stats")
        if not isinstance(reward_stats, dict):
            continue
        reward_map = reward_stats.get("reward")
        if not isinstance(reward_map, dict):
            continue
        for value_key, trial_names in reward_map.items():
            if not isinstance(trial_names, list):
                continue
            if trial_name not in trial_names:
                continue
            try:
                return float(value_key)
            except (TypeError, ValueError):
                continue
    return None


def _reward_value(trial_dir: Path) -> float | None:
    payload = _load_json(trial_dir / "verifier" / "reward.json")
    if payload is not None and "reward" in payload:
        try:
            return float(payload["reward"])
        except (TypeError, ValueError):
            pass
    return _reward_from_job_result(trial_dir)


def _per_skill_rewards(trial_dir: Path) -> dict[str, float]:
    out: dict[str, float] = {}
    verifier = trial_dir / "verifier"
    if not verifier.is_dir():
        return out
    for path in sorted(verifier.glob("reward-*.json")):
        skill = path.name[len("reward-") : -len(".json")]
        if skill.endswith("-details"):
            continue
        if _eval_agent_from_reward_name(skill) is not None:
            continue
        payload = _load_json(path)
        if payload is None or "reward" not in payload:
            continue
        try:
            out[skill] = float(payload["reward"])
        except (TypeError, ValueError):
            continue
    if out:
        return out
    details = _load_json(verifier / "reward-details.json")
    if not details:
        return out
    reward = details.get("reward")
    if not isinstance(reward, dict):
        return out
    criteria = reward.get("criteria")
    if not isinstance(criteria, list):
        return out
    for item in criteria:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        value = item.get("reward")
        if name is None or value is None:
            continue
        try:
            out[str(name)] = float(value)
        except (TypeError, ValueError):
            continue
    return out


def _per_eval_agent_rewards(trial_dir: Path) -> dict[tuple[str, str], float]:
    """Map (skill, eval_agent) to that agent's reward for one trial."""
    out: dict[tuple[str, str], float] = {}
    verifier = trial_dir / "verifier"
    if not verifier.is_dir():
        return out
    for path in sorted(verifier.glob("reward-*.json")):
        stem = path.name[len("reward-") : -len(".json")]
        if stem.endswith("-details"):
            continue
        parsed = _eval_agent_from_reward_name(stem)
        if parsed is None:
            continue
        skill, agent = parsed
        payload = _load_json(path)
        if payload is None or "reward" not in payload:
            continue
        try:
            out[(skill, agent)] = float(payload["reward"])
        except (TypeError, ValueError):
            continue
    if out:
        return out
    details = _load_json(verifier / "reward-details.json")
    if not details:
        return out
    reward = details.get("reward")
    if not isinstance(reward, dict):
        return out
    criteria = reward.get("criteria")
    if not isinstance(criteria, list):
        return out
    for item in criteria:
        if not isinstance(item, dict):
            continue
        skill = str(item.get("name") or "")
        agents = item.get("eval_agents")
        if not isinstance(agents, list):
            agents = reward.get("eval_agents")
        if not isinstance(agents, list) or not skill:
            continue
        for agent_item in agents:
            if not isinstance(agent_item, dict):
                continue
            agent = str(agent_item.get("agent") or "")
            value = agent_item.get("reward")
            if not agent or value is None:
                continue
            try:
                out[(skill, agent)] = float(value)
            except (TypeError, ValueError):
                continue
    return out


def _nested_criterion_bits(
    item: dict,
) -> tuple[str | None, str | None]:
    """Return (raw, reasoning) from a reward-details criterion object.

    Walks a nested ``details.reward.criteria[0]`` (or ``judge_output``) when
    the top-level fields are empty — the shape written by run_judges.sh.

    Args:
        item: One criterion dict from ``reward.criteria``.

    Returns:
        Raw yes/no string and reasoning text, either of which may be None.
    """
    raw = item.get("raw")
    reasoning = item.get("reasoning")
    if (reasoning is None or reasoning == "") and isinstance(item.get("details"), dict):
        nested = item["details"].get("reward")
        if isinstance(nested, dict):
            nested_criteria = nested.get("criteria")
            if isinstance(nested_criteria, list) and nested_criteria:
                nested_first = nested_criteria[0]
                if isinstance(nested_first, dict):
                    if reasoning is None or reasoning == "":
                        reasoning = nested_first.get("reasoning")
                    if raw is None:
                        raw = nested_first.get("raw")
            if (reasoning is None or reasoning == "") and nested.get("judge_output"):
                reasoning = nested.get("judge_output")
    return (
        str(raw) if raw is not None else None,
        str(reasoning) if reasoning else None,
    )


def _judge_criteria(trial_dir: Path) -> list[tuple[str, str | None, str | None]]:
    details = _load_json(trial_dir / "verifier" / "reward-details.json")
    if not details:
        return []
    reward = details.get("reward")
    if not isinstance(reward, dict):
        return []
    criteria = reward.get("criteria")
    if not isinstance(criteria, list):
        return []
    out: list[tuple[str, str | None, str | None]] = []
    for item in criteria:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "judge")
        raw, reasoning = _nested_criterion_bits(item)
        out.append((name, raw, reasoning))
        skill_details = _load_json(
            trial_dir / "verifier" / f"reward-{name}-details.json"
        )
        if skill_details and (reasoning is None or reasoning == ""):
            nested_reward = skill_details.get("reward")
            if isinstance(nested_reward, dict):
                nested_criteria = nested_reward.get("criteria")
                if isinstance(nested_criteria, list) and nested_criteria:
                    nested_first = nested_criteria[0]
                    if isinstance(nested_first, dict):
                        raw2, reasoning2 = _nested_criterion_bits(nested_first)
                        out[-1] = (name, raw or raw2, reasoning or reasoning2)
        agents = item.get("eval_agents")
        if not isinstance(agents, list) and isinstance(skill_details, dict):
            nested_reward = skill_details.get("reward")
            if isinstance(nested_reward, dict):
                agents = nested_reward.get("eval_agents")
                if not isinstance(agents, list):
                    nested_criteria = nested_reward.get("criteria")
                    if isinstance(nested_criteria, list) and nested_criteria:
                        agents = nested_criteria[0].get("eval_agents") if isinstance(nested_criteria[0], dict) else None
        if isinstance(agents, list):
            for agent_item in agents:
                if not isinstance(agent_item, dict):
                    continue
                agent = str(agent_item.get("agent") or "")
                if not agent:
                    continue
                agent_raw = agent_item.get("raw")
                agent_reason = agent_item.get("reasoning")
                out.append(
                    (
                        f"{name}/{agent}",
                        str(agent_raw) if agent_raw is not None else None,
                        str(agent_reason) if agent_reason else None,
                    )
                )
    return out


def _python_sources(trial_dir: Path) -> list[tuple[str, str]]:
    artifacts = trial_dir / "artifacts"
    if not artifacts.is_dir():
        return []
    found: list[tuple[str, str]] = []
    for path in sorted(artifacts.rglob("*.py")):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8").rstrip()
        except OSError:
            continue
        rel = path.relative_to(artifacts).as_posix()
        found.append((rel, text))
    return found


def _trial_dirs(jobs_root: Path) -> list[Path]:
    """Discover scored and interrupted trials without requiring a reward.

    Parameters: jobs_root - one Harbor job or the directory containing jobs.
    Returns: sorted unique trial directories, including startup failures.
    """
    dirs: set[Path] = set()
    for config_path in jobs_root.rglob("config.json"):
        trial_dir = config_path.parent
        if "artifacts" in trial_dir.relative_to(jobs_root).parts:
            continue
        if (trial_dir / "trial.log").is_file() or (trial_dir / "exception.txt").is_file():
            dirs.add(trial_dir)
    # Keep supporting reward-only fixtures and older partial archives.
    for reward_path in sorted(jobs_root.rglob("verifier/reward.json")):
        trial_dir = reward_path.parents[1]
        if "artifacts" not in trial_dir.relative_to(jobs_root).parts:
            dirs.add(trial_dir)
    result = sorted(dirs)
    return result


def _task_name(trial_dir: Path) -> str:
    name = trial_dir.name
    if "__" in name:
        return name.split("__", 1)[0]
    return name


def _harness_of(trial_dir: Path, jobs_root: Path) -> str:
    try:
        rel = trial_dir.relative_to(jobs_root)
        top = rel.parts[0] if rel.parts else ""
    except ValueError:
        top = trial_dir.parent.name
    return identify_harness(top, trial_dir.parent.name, *trial_dir.parts)


