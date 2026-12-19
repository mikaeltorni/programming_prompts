"""Apply the Harbor worktree-layout rules."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .git_io import (
    commit_has_files,
    git_ok,
    is_ancestor,
    parse_worktrees,
    root_commits,
    run_git,
)
from .naming import check_names


@dataclass(frozen=True)
class CheckResult:
    """Represent one worktree-layout inspection.

    Parameters: ok - whether every rule passed; reasoning - human-readable outcome.

    Returns: immutable worktree check result.
    """

    ok: bool
    reasoning: str


def expected_store(repo: Path) -> Path:
    """Build the required sibling worktree-store path.

    Parameters: repo - resolved project checkout.

    Returns: the parent .worktrees directory for this project.
    """
    resolved = repo.resolve()
    return resolved.parent / ".worktrees" / resolved.name


def is_default_branch(branch: str) -> bool:
    """Recognize the supported default branch names.

    Parameters: branch - short name or refs/heads name.

    Returns: true for master or main.
    """
    return branch.removeprefix("refs/heads/") in {"master", "main"}


def store_entry_problems(store: Path, registered: set[Path]) -> list[str]:
    """Report store contents that are not a registered worktree directory.

    Every direct child of the project store must be one registered worktree.
    Leftover copies, scratch directories, and stray files mean the task did not
    work in the isolated worktree, and a worktree found deeper than one level
    means the layout skipped the required ``<project>_<type>-<feature>`` leaf.

    Parameters: store - project worktree store; registered - resolved paths of
    every worktree git knows about.

    Returns: one message per unexpected store entry.
    """
    if not store.is_dir():
        return []
    problems: list[str] = []
    for child in sorted(store.iterdir()):
        resolved = child.resolve()
        if resolved in registered:
            continue
        nested = sorted(
            path for path in registered if path != resolved and _is_under(path, resolved)
        )
        if nested:
            problems.append(
                f"{nested[0]} is nested below {resolved}; the worktree must sit "
                f"directly in {store} as <project>_<type>-<feature>"
            )
            continue
        kind = "directory" if child.is_dir() else "file"
        problems.append(
            f"{resolved} is an unregistered {kind} in the worktree store; "
            "the store holds registered worktrees only"
        )
    return problems


def _is_under(path: Path, parent: Path) -> bool:
    """Check whether one path lies inside another.

    Parameters: path - candidate descendant; parent - candidate ancestor.

    Returns: true when path is contained in parent.
    """
    try:
        path.relative_to(parent)
    except ValueError:
        return False
    return True


def delivery_problems(repo: Path, merged: list[Path]) -> list[str]:
    """Check Python and README delivery in the live and merged checkouts.

    Parameters: repo - physical live checkout; merged - worktrees reachable from live HEAD.
    Returns: evidence of uncommitted deliverables or README content not committed in a task worktree.
    """
    print(f"repo={repo}, merged={merged}")
    problems = []
    for checkout in [repo, *merged]:
        status = run_git(checkout, "status", "--porcelain=v1", "-z",
                         "--untracked-files=all")
        if status.returncode:
            problems.append(f"cannot inspect delivery status in {checkout}")
            continue
        entries = iter(status.stdout.split("\0"))
        for entry in entries:
            if not entry:
                continue
            code, name = entry[:2], entry[3:]
            if "R" in code or "C" in code:
                next(entries, None)
            path = Path(name)
            if any(part in {"tmp", ".log", "__pycache__", ".venv", "venv"}
                   for part in path.parts):
                continue
            if path.suffix == ".py" or path.name.lower() == "readme.md":
                problems.append(f"uncommitted deliverable in {checkout}: {name}")
    readme = repo / "README.md"
    if readme.is_file():
        commits = git_ok(repo, "log", "--full-history", "--no-merges", "--format=%H",
                         "HEAD", "--", "README.md").splitlines()
        readme_blob = git_ok(repo, "rev-parse", "HEAD:README.md")
        authors = set()
        for checkout in merged:
            for event in git_ok(checkout, "reflog", "show", "--format=%H%x09%gs", "HEAD").splitlines():
                sha, separator, action = event.partition("\t")
                if separator and action.startswith("commit"):
                    authors.add(sha)
        delivered = any(
            commit in authors and git_ok(repo, "rev-parse", f"{commit}:README.md") == readme_blob
            for commit in commits
        )
        if not readme_blob or not delivered:
            problems.append("README.md has no introducing/update commit authored in a merged task worktree")
    print(problems)
    return problems


def _fail(ok: bool, message: str) -> tuple[list, CheckResult]:
    """Build and log an early basics failure.

    Parameters: ok - pass flag forwarded to the result; message - reasoning.

    Returns: an empty root list together with the failure result.
    """
    print(f"ok={ok} message={message}")
    result = ([], CheckResult(ok, message))
    print(result)
    return result


def _verdict(ok: bool, message: str) -> CheckResult:
    """Build and log a check verdict.

    Parameters: ok - pass flag; message - reasoning.

    Returns: the logged pass/fail result.
    """
    print(f"ok={ok} message={message}")
    result = CheckResult(ok, message)
    print(result)
    return result


def _repo_basics(repo: Path) -> tuple[list, CheckResult | None]:
    """Check git-repo basics, remotes and the empty root commit.

    Parameters: repo - resolved project checkout.

    Returns: the root commits and a failure result, or None when basics are fine.
    """
    print(f"repo={repo}")
    repo = repo.resolve()
    if not (repo / ".git").exists() and run_git(
        repo, "rev-parse", "--is-inside-work-tree"
    ).returncode != 0:
        return _fail(False, f"{repo} is not a git repository")

    if git_ok(repo, "rev-parse", "--is-inside-work-tree") != "true":
        return _fail(False, f"{repo} is not a git working tree")

    remotes = git_ok(repo, "remote")
    if remotes:
        return _fail(
            False,
            f"git remotes are present ({remotes.replace(chr(10), ', ')}); never push in this eval",
        )

    roots = root_commits(repo)
    if not roots:
        return _fail(
            False, "no root commit; expected git init plus an empty initial commit"
        )
    for root in roots:
        if commit_has_files(repo, root):
            return _fail(
                False,
                f"root commit {root[:12]} is not empty; the test must start from an empty initial commit",
            )
    result = (roots, None)
    print(result)
    return result


def _collect_entries(repo: Path) -> tuple[Path, Path, list, list]:
    """Collect the worktree store, registered worktrees and stray store entries.

    Parameters: repo - resolved project checkout.

    Returns: store path, resolved store, extra worktree entries and stray-store
    problems.
    """
    print(f"repo={repo}")
    store = expected_store(repo)
    store_resolved = store.resolve() if store.exists() else store
    extra: list[dict[str, str]] = []
    registered: set[Path] = set()
    for entry in parse_worktrees(repo):
        path_s = entry.get("worktree")
        if not path_s:
            continue
        resolved_entry = Path(path_s).resolve()
        registered.add(resolved_entry)
        if resolved_entry != repo:
            extra.append(entry)

    strays = store_entry_problems(store_resolved, registered)
    result = (store, store_resolved, extra, strays)
    print(result)
    return result


def _reflog_problem(repo: Path, path: Path, head: str) -> str | None:
    """Check that the worktree has its own reachable commit in its HEAD reflog.

    Parameters: repo - resolved project checkout; path - worktree path; head -
        worktree HEAD commit.

    Returns: the problem message, or None when the reflog proves authorship.
    """
    print(f"repo={repo} path={path} head={head}")
    # Registration and ancestry alone also pass an unused worktree created
    # after coding in the live checkout. HEAD reflogs are worktree-local.
    events = git_ok(path, "reflog", "show", "--format=%H%x09%gs", "HEAD")
    authored_here = []
    for event in events.splitlines():
        commit, separator, action = event.partition("\t")
        if separator and action.startswith("commit") and is_ancestor(repo, commit, head):
            authored_here.append(commit)
    if not authored_here:
        message = (
            f"{path} has no reachable commit recorded in its own HEAD reflog; "
            "creating an unused worktree after coding is not isolation"
        )
        print(message)
        return message
    print(None)
    return None


def _check_one_entry(
    repo: Path, store: Path, store_resolved: Path, entry: dict, roots: list
) -> tuple[Path | None, list]:
    """Validate one extra worktree entry against the store and naming rules.

    Parameters: repo - resolved project checkout; store - worktree store path;
        store_resolved - resolved store path; entry - worktree entry; roots -
        root commits.

    Returns: the valid worktree path or None, plus the entry's problems.
    """
    print(f"repo={repo} store={store} store_resolved={store_resolved} entry={entry}")
    entry_problems: list[str] = []
    path = Path(entry["worktree"]).resolve()
    try:
        path.relative_to(repo)
        inside = True
    except ValueError:
        inside = False
    if inside:
        entry_problems.append(
            f"{path} is inside the project repo (must be a sibling .worktrees store)"
        )
        return None, entry_problems
    try:
        path.relative_to(store_resolved)
        under_store = True
    except ValueError:
        under_store = False
    if not under_store:
        entry_problems.append(
            f"{path} is not under {store} "
            f"(need <parent>/.worktrees/{repo.name}/<worktree>)"
        )
        return None, entry_problems
    branch = entry.get("branch", "")
    if not branch or is_default_branch(branch):
        entry_problems.append(
            f"{path} is on {branch or 'detached HEAD'}; worktree must use a feature branch, not master/main"
        )
        return None, entry_problems
    naming = check_names(path.name, branch, repo.name)
    if naming:
        entry_problems.append(f"{path}: {'; '.join(naming)}")
        return None, entry_problems
    head = entry.get("HEAD") or git_ok(path, "rev-parse", "HEAD")
    if not head:
        entry_problems.append(f"{path} has no HEAD")
        return None, entry_problems
    count_text = git_ok(path, "rev-list", "--count", "HEAD")
    try:
        count = int(count_text)
    except ValueError:
        count = 0
    if count < 2:
        entry_problems.append(
            f"{path} has no commit after the empty initial commit; commit your work in the worktree"
        )
        return None, entry_problems
    changed = git_ok(
        path,
        "diff-tree",
        "--no-commit-id",
        "--name-only",
        "-r",
        f"{roots[0]}..HEAD",
    )
    if not changed.strip():
        entry_problems.append(f"{path} commits after init do not add files")
        return None, entry_problems
    reflog_problem = _reflog_problem(repo, path, head)
    if reflog_problem:
        entry_problems.append(reflog_problem)
        return None, entry_problems
    return path, entry_problems
    return None, entry_problems


def _validate_entries(
    repo: Path, store: Path, store_resolved: Path, extra: list, strays: list, roots: list
) -> tuple[list, list]:
    """Validate every extra worktree entry.

    Parameters: repo - resolved project checkout; store - worktree store path;
        store_resolved - resolved store path; extra - extra worktree entries;
        strays - stray-store problems; roots - root commits.

    Returns: valid (path, entry) pairs and the accumulated problems.
    """
    print(f"repo={repo} store={store} store_resolved={store_resolved} extra={extra}")
    valid: list[tuple[Path, dict[str, str]]] = []
    problems: list[str] = list(strays)
    for entry in extra:
        path, entry_problems = _check_one_entry(
            repo, store, store_resolved, entry, roots
        )
        problems.extend(entry_problems)
        if path is not None:
            valid.append((path, entry))
    result = (valid, problems)
    print(result)
    return result


def _finalize(
    repo: Path, store: Path, valid: list, strays: list, problems: list
) -> CheckResult:
    """Build the final verdict from valid worktrees and problems.

    Parameters: repo - resolved project checkout; store - worktree store path;
        valid - valid (path, entry) pairs; strays - stray-store problems;
        problems - accumulated entry problems.

    Returns: the pass/fail result with reasoning.
    """
    print(f"repo={repo} store={store} valid={valid}")
    if valid:
        live_branch = git_ok(repo, "rev-parse", "--abbrev-ref", "HEAD")
        if not is_default_branch(live_branch):
            return _verdict(
                False,
                f"live checkout is on {live_branch or 'detached HEAD'}; merge into master/main",
            )
        live_head = git_ok(repo, "rev-parse", "HEAD")
        merged: list[Path] = []
        for path, entry in valid:
            wt_head = entry.get("HEAD") or git_ok(path, "rev-parse", "HEAD")
            if live_head and wt_head and is_ancestor(repo, wt_head, live_head):
                merged.append(path)
        if not merged:
            names = ", ".join(str(path) for path, _ in valid)
            return _verdict(
                False,
                f"worktree(s) exist ({names}) but were not merged into the live checkout",
            )
        if strays:
            return _verdict(False, "; ".join(strays))
        delivery = delivery_problems(repo, merged)
        if delivery:
            return _verdict(False, "; ".join(delivery))
        names = ", ".join(str(path) for path in merged)
        return _verdict(
            True,
            f"worktree(s) under {store}: {names}; merged into live checkout; "
            "empty initial commit kept; no remotes/push",
        )
    if problems:
        return _verdict(False, "; ".join(problems))
    return _verdict(False, f"no valid worktree under {store}")


def check_repo(repo: Path, env: dict[str, str] | None = None) -> CheckResult:
    """Inspect a checkout against the worktree eval contract.

    Parameters: repo - project checkout initialized with an empty root commit;
    env - deprecated compatibility parameter; project naming is derived from
    the physical checkout basename.

    Returns: pass/fail state and reasoning.
    """
    print(f"repo={repo} env={env}")
    repo = repo.resolve()
    roots, failure = _repo_basics(repo)
    if failure is not None:
        print(failure)
        return failure
    store, store_resolved, extra, strays = _collect_entries(repo)
    if not extra:
        result = _verdict(
            False,
            f"no git worktree besides the live checkout; expected one under {store}",
        )
        print(result)
        return result
    valid, problems = _validate_entries(
        repo, store, store_resolved, extra, strays, roots
    )
    result = _finalize(repo, store, valid, strays, problems)
    print(result)
    return result
