"""Self-test groups for the rewardkit transport, timeout and failure behavior."""

from __future__ import annotations

import hashlib
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable
from unittest.mock import patch

from .homes import codex_reasoning_on_path
from .rewardkit import run_rewardkit

Check = Callable[[str, bool, str], None]

def _check_codex_transport(check: Check, root: Path, runner: Path, work: Path, output: Path, prompt: str) -> None:
    """Run the large-prompt stdin transport and other-backend checks.

    Parameters: check - case-recording callback; root - fixture workspace root; runner - fixture rewardkit runner path; work - fixture judge work directory; output - fixture reward output path; prompt - large fixture prompt text

    Returns: None.
    """
    print(f"check={check.__name__} root={root} runner={runner} work={work} output={output} prompt_len={len(prompt)}")
    with patch.dict(os.environ, {
        "PATH": f"{root}{os.pathsep}{os.environ.get('PATH', '')}",
        "PYTHONPATH": str(root),
        "CODEX_HOME": str(root),
    }), patch("llm_judge.rewardkit.rewardkit_command", return_value=[str(runner)]), \
            patch("llm_judge.rewardkit.ensure_rewardkit_cli"):
        try:
            with codex_reasoning_on_path():
                run_rewardkit(work=work, output=output, backend="codex",
                              model="fixture model", workspace=root, timeout=30)
            result = json.loads(output.read_text())
            ok = (result['argv'] == ['exec', '-', '--model', 'fixture model']
                  and result['digest'] == hashlib.sha256(prompt.encode('utf-8')).hexdigest()
                  and not Path(result['transport_dir']).exists())
        except subprocess.CalledProcessError:
            ok = False
    check("codex_large_prompt_transport", ok,
          "complete evidence above Linux's per-argument limit reaches stdin unchanged")
    (work / "prompt.md").write_text("small prompt with spaces", encoding="utf-8")
    with patch.dict(os.environ, {
        "PATH": f"{root}{os.pathsep}{os.environ.get('PATH', '')}",
        "PYTHONPATH": str(root),
        "CODEX_HOME": str(root),
    }), patch("llm_judge.rewardkit.rewardkit_command", return_value=[str(runner)]), \
            patch("llm_judge.rewardkit.ensure_rewardkit_cli"):
        run_rewardkit(work=work, output=output, backend="claude-code",
                      model="fixture model", workspace=root, timeout=30)
    result = json.loads(output.read_text())
    check("other_backend_transport_unchanged",
          result['argv'] == ['exec', 'small prompt with spaces', '--model', 'fixture model']
          and result['transport_dir'] is None,
          "the Codex transport adapter does not change other backend launches")
    print(None)


def _check_timeout_cleanup(check: Check, root: Path, runner: Path, work: Path, output: Path, state: Path) -> None:
    """Run the timeout deadline, descendant cleanup and wall-budget checks.

    Parameters: check - case-recording callback; root - fixture workspace root; runner - fixture rewardkit runner path; work - fixture judge work directory; output - fixture reward output path; state - fixture attempt-count state path

    Returns: None.
    """
    print(f"check={check.__name__} root={root} runner={runner} work={work} output={output} state={state}")
    # Reproduce a silent native descendant through the same public runner.
    runner.write_text(
        f"#!{sys.executable}\n"
        "import os, subprocess, sys, time\nfrom pathlib import Path\n"
        "state = Path(os.environ['FIXTURE_STATE'])\n"
        "count = int(state.read_text()) + 1 if state.exists() else 1\n"
        "state.write_text(str(count))\n"
        "if count == 1:\n"
        "    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)'])\n"
        "    state.with_suffix('.pid').write_text(str(child.pid))\n"
        "    time.sleep(20)\n"
        "Path(sys.argv[sys.argv.index('--output') + 1]).write_text('recovered')\n",
        encoding="utf-8",
    )
    started = time.monotonic()
    expired = False
    with patch.dict(os.environ, {"FIXTURE_STATE": str(state), "PYTHONPATH": str(root)}), \
            patch("llm_judge.rewardkit.rewardkit_command", return_value=[str(runner)]), \
            patch("llm_judge.rewardkit.ensure_rewardkit_cli"):
        try:
            run_rewardkit(work=work, output=output, backend="codex",
                          model="fixture model", workspace=root, timeout=2)
        except subprocess.TimeoutExpired:
            expired = True
    child_pid = int(state.with_suffix('.pid').read_text())
    child_status = Path(f"/proc/{child_pid}/status")
    alive = child_status.exists() and "State:\tZ" not in child_status.read_text()
    if alive:
        os.kill(child_pid, signal.SIGKILL)
    check("codex_timeout_deadline", expired and state.read_text() == "1",
          "a transport timeout preserves its original deadline without adding model calls")
    check("codex_timeout_descendants", not alive,
          "timed-out rewardkit and native descendants stop together")
    check("codex_timeout_wall_budget", time.monotonic() - started < 3,
          "process cleanup does not extend the original two-second wall budget")
    print(None)


def _check_terminal_failure(check: Check, root: Path, runner: Path, work: Path, output: Path, state: Path) -> None:
    """Run the terminal provider failure check.

    Parameters: check - case-recording callback; root - fixture workspace root; runner - fixture rewardkit runner path; work - fixture judge work directory; output - fixture reward output path; state - fixture attempt-count state path

    Returns: None.
    """
    print(f"check={check.__name__} root={root} runner={runner} work={work} output={output} state={state}")
    runner.write_text(
        f"#!{sys.executable}\n"
        "import sys\nfrom pathlib import Path\n"
        f"state=Path({str(state)!r})\n"
        "state.write_text(str(int(state.read_text())+1))\n"
        "sys.stderr.write('explicit provider failure')\n"
        "raise SystemExit(7)\n",
        encoding="utf-8",
    )
    state.write_text("0")
    actual_code = None
    with patch.dict(os.environ, {"PYTHONPATH": str(root)}), \
            patch("llm_judge.rewardkit.rewardkit_command", return_value=[str(runner)]), \
            patch("llm_judge.rewardkit.ensure_rewardkit_cli"):
        try:
            run_rewardkit(work=work, output=output, backend="codex",
                          model="fixture model", workspace=root, timeout=2)
        except subprocess.CalledProcessError as exc:
            actual_code = exc.returncode
    check("codex_terminal_failure_unchanged", actual_code == 7 and state.read_text() == "1",
          "a terminal provider/process failure is preserved and never transport-retried")
    print(None)


def run_transport_checks(check: Check) -> None:
    """Run every rewardkit transport check group against one fixture tree.

    Parameters: check - case-recording callback.

    Returns: None.
    """
    print(f"check={check.__name__}")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        package = root / "rewardkit"
        package.mkdir()
        (package / "__init__.py").write_text("", encoding="utf-8")
        (package / "agents.py").write_text(
            "class CodexCLI:\n"
            "    def build_command(self, prompt, schema, allowed_tools=()):\n"
            "        return ['codex', 'exec', prompt, '--model', 'fixture model']\n",
            encoding="utf-8",
        )
        cli = root / "codex"
        cli.write_text(
            f"#!{sys.executable}\n"
            "import hashlib, json, os, sys\n"
            "payload = sys.stdin.read() if sys.argv[2] == '-' else sys.argv[2]\n"
            "print(json.dumps({'argv': sys.argv[1:], 'transport_dir': "
            "os.environ.get('ACC_JUDGE_PROMPT_DIR'), 'digest': "
            "hashlib.sha256(payload.encode('utf-8')).hexdigest()}))\n",
            encoding="utf-8",
        )
        cli.chmod(0o755)
        # The installed rewardkit command has this basename and import boundary.
        runner = root / "rewardkit-bin" / "rewardkit"
        runner.parent.mkdir()
        runner.write_text(
            f"#!{sys.executable}\n"
            "import json, subprocess, sys\n"
            "from pathlib import Path\n"
            "from rewardkit.agents import CodexCLI\n"
            "args = sys.argv[1:]\n"
            "prompt = (Path(args[0]) / 'prompt.md').read_text(encoding='utf-8')\n"
            "proc = subprocess.run(CodexCLI().build_command(prompt, {}), "
            "capture_output=True, text=True, check=True)\n"
            "Path(args[args.index('--output') + 1]).write_text(proc.stdout)\n",
            encoding="utf-8",
        )
        runner.chmod(0o755)
        work = root / "judge"
        work.mkdir()
        prompt = "Full evidence with spaces, quotes and \nUnicode: é漢字\n" * 5000
        (work / "prompt.md").write_text(prompt, encoding="utf-8")
        output = root / "reward.json"
        state = root / "attempt-count"
        _check_codex_transport(check, root, runner, work, output, prompt)
        _check_timeout_cleanup(check, root, runner, work, output, state)
        _check_terminal_failure(check, root, runner, work, output, state)
    print(None)
