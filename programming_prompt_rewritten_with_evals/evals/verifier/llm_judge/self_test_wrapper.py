"""Self-test group for the temporary Codex CLI schema wrapper."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Callable

from .homes import codex_reasoning_on_path

Check = Callable[[str, bool, str], None]

def run_wrapper_checks(check: Check, backend_schema: dict) -> None:
    """Run the Codex output-schema wrapper checks.

    Parameters: check - case-recording callback; backend_schema - backend schema fixture

    Returns: None.
    """
    print(f"check={check.__name__} backend_schema={backend_schema}")
    with tempfile.TemporaryDirectory() as tmp:
        temp_root = Path(tmp)
        real_cli = temp_root / "codex"
        real_cli.write_text(
            "#!/usr/bin/env python3\nimport json, sys\nprint(json.dumps(sys.argv[1:]))\n",
            encoding="utf-8",
        )
        real_cli.chmod(0o755)
        schema_path = temp_root / "response schema.json"
        saved_path = os.environ.get("PATH", "")
        os.environ["PATH"] = f"{temp_root}{os.pathsep}{saved_path}"
        try:
            with codex_reasoning_on_path():
                for flag in ["--output-schema", "--output-schema="]:
                    schema_path.write_text(json.dumps(backend_schema), encoding="utf-8")
                    argv = ["exec", "a quoted prompt with spaces", "-m", "test-model"]
                    argv += ([flag, str(schema_path)] if flag == "--output-schema"
                             else [flag + str(schema_path)])
                    proc = subprocess.run(["codex", *argv], capture_output=True, text=True, check=True)
                    rewritten = json.loads(schema_path.read_text(encoding="utf-8"))
                    check(
                        "codex_schema_wrapper_" + ("separate" if flag == "--output-schema" else "equals"),
                        json.loads(proc.stdout) == argv
                        and list(rewritten["properties"]) == ["reasoning", "score"]
                        and rewritten == backend_schema,
                        "schema order changes while multi-word argv and scoring semantics survive",
                    )
                proc = subprocess.run(["codex", "--version"], capture_output=True, text=True, check=True)
                check("codex_wrapper_probe", json.loads(proc.stdout) == ["--version"],
                      "calls without a schema pass through to the real CLI")
            check("codex_wrapper_restores_path", os.environ["PATH"].split(os.pathsep)[0] == tmp,
                  "the temporary CLI wrapper restores PATH after use")
        finally:
            os.environ["PATH"] = saved_path
    print(None)


