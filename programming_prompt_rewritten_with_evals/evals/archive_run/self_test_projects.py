"""Projects archive fixture checks."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Callable

from .harbor_copy import archive_jobs_root
from .self_test_fixtures import _git

Record = Callable[[str, bool, str], None]


def _check_projects(record) -> None:
    """Run Projects archive fixture checks.

    Parameters: record - case-recording callback.

    Returns: nothing.
    """
    with tempfile.TemporaryDirectory(prefix="archive-projects-") as raw:
        root = Path(raw)
        job = root / "harbor" / "cc-skills"
        trial = job / "calculator__abc123"
        artifacts = trial / "artifacts" / "Projects"
        app = artifacts / "app"
        wt = artifacts / ".worktrees" / "app" / "feat-calculator"
        trial.mkdir(parents=True)
        (trial / "result.json").write_text("{}\n", encoding="utf-8")
        (trial / "verifier").mkdir()
        (trial / "verifier" / "reward.json").write_text(
            '{"reward": 1.0}\n', encoding="utf-8"
        )
        app.mkdir(parents=True)
        _git(app, "init", "-b", "master")
        _git(app, "commit", "--allow-empty", "-m", "Initial empty commit")
        wt.parent.mkdir(parents=True)
        _git(app, "worktree", "add", "-b", "feat/calculator", str(wt))
        (wt / "calculator.py").write_text(
            "def run_calculator(c):\n    return c\n", encoding="utf-8"
        )
        _git(wt, "add", "calculator.py")
        _git(wt, "commit", "-m", "feat(calculator): add calculator")
        _git(app, "merge", "--no-ff", "feat/calculator", "-m", "Merge feat/calculator")
        record(
            "fixture_merged_clone",
            (app / "calculator.py").is_file(),
            "clone has merged file before archive"
            if (app / "calculator.py").is_file()
            else "expected calculator.py in clone after merge",
        )
        run_dir = root / "run"
        archive_jobs_root(root / "harbor", run_dir)
        dest_app = run_dir / "Projects" / trial.name / "app"
        dest_wt = (
            run_dir / "Projects" / trial.name / ".worktrees" / "app" / "feat-calculator"
        )
        dest_code = (
            run_dir / "jobs" / "cc-skills" / "trials" / trial.name / "code"
            / "calculator.py"
        )
        record("projects_clone_exists", dest_app.is_dir(), str(dest_app))
        record(
            "clone_reset_empty",
            dest_app.is_dir() and not (dest_app / "calculator.py").exists(),
            "cloned app must be the empty initial commit, not the merge",
        )
        record(
            "worktree_has_code",
            (dest_wt / "calculator.py").is_file(),
            str(dest_wt / "calculator.py"),
        )
        record("jobs_code_copy", dest_code.is_file(), str(dest_code))
