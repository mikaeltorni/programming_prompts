# Configuration

Back to the [Programming Prompts README](../README.md).

Reading the prompts needs no configuration. The variables below matter only when you assemble global instructions, run benchmarks or use Agent Command Center.

## Instruction assembly variables

| Variable | Default | What it does |
| --- | --- | --- |
| `PP_DIR` | this checkout, else `~/projects/programming_prompts` | Source root for `scripts/global_instructions.py`. |
| `CODEX_HOME` | `~/.codex` | Where Codex instructions are written. |
| `CLAUDE_CONFIG_DIR` | `~/.claude` | Where Claude Code instructions are written. |
| `GROK_HOME` | `~/.grok` | Where Grok instructions are written. |

## Benchmark variables

| Variable | Default | What it does |
| --- | --- | --- |
| `EVAL_JUDGE_WORKERS` | `4` | Number of parallel judge workers. |
| `EVAL_LLM_MAX_CONCURRENT` | unset | Caps concurrent LLM trials; `2` restores the old quota-safe cap. |
| `EVAL_SETUP_MAX_CONCURRENT` | automatic | Positive integer that lowers the container startup ceiling. |
| `HARNESS_PIN_REFRESH` | unset | `1` looks up the newest stable CLI versions, like `--pin-refresh`. |
| `HARBOR_DOCKER_SLOT_DIR` | a directory under `$XDG_RUNTIME_DIR`, else `/tmp` | Where Docker network slots are tracked. |
| `JOBS` | a folder inside the run folder | Where benchmark job files are written |
| `HARNESS_NETWORK_MODE` | `public` | Network access of the test containers. Only `none` and `private` let your sign-in details into a container; `public` removes them |
| `CLAUDE_CODE_OAUTH_TOKEN` | read from your Claude Code sign-in | Claude sign-in token for benchmark runs |
| `XAI_API_KEY` | read from `~/.grok/auth.json` | Grok key for benchmark runs |
| `CODEX_BIN` | `codex` | Codex program used to check account limits |

Keep the token and key out of files you commit or share.

## Agent Command Center variables

[Agent Command Center](https://github.com/mikaeltorni/linux_agent_command_center) owns the `ACC_*` variables and normally sets them for you.

| Variable | Meaning | Default | Where it is read/written |
| --- | --- | --- | --- |
| `ACC_WORKFLOW_FILE` | Absolute path of the workflow plan assigned by Agent Command Center; read before routing work or changing directories. | unset (create a private `workflow.md` when unassigned) | `skills/workflow/SKILL.md`, `programming_prompt_rewritten_with_evals/evals/verifier/llm_judge/workspace_plan.py`; set by ACC |
| `ACC_PP_DEFAULT_SKILLS` | Overrides the default skill set Agent Command Center selects. | the verified default set `v2:commits,v2:worktree,v2:workflow,v2:docs,v2:testing,v2:srp,v2:commenting,v2:logging,v2:debug` | set by ACC; referenced in `README.md` and `AGENTS.md` |
| `ACC_CODEX_INSTANCE` | Checked Codex account id for a benchmark job; overrides the persisted registry selection for that process. | unset | `programming_prompt_rewritten_with_evals/evals/harbor_agents/codex_account.py` (`INSTANCE_ENV`); set by ACC |
| `ACC_JUDGE_PROMPT_DIR` | Directory holding judge prompt material for the LLM judge transport. | unset | `programming_prompt_rewritten_with_evals/evals/verifier/llm_judge/transport.py`, `rewardkit.py` |
| `ACC_TRACKER_STATE_DIR` | Override for the ACC tracker state directory that owns the instance registry (renamed from `CODEX_AGENT_TRACKER_STATE_DIR`). | `$XDG_STATE_HOME/codex-agent-tracker`, else `~/.local/state/codex-agent-tracker` | `programming_prompt_rewritten_with_evals/evals/harbor_agents/codex_account.py`, `harness_spec.py` |
| `ACC_STATE_DIR` | Preferred ACC state directory fallback (renamed from `AGENT_COMMAND_CENTER_STATE_DIR`). | unset | `programming_prompt_rewritten_with_evals/evals/harbor_agents/codex_account.py` (`tracker_state_dir`) |
| `ACC_RAW_LAUNCH` | ACC raw-launch marker so a wrapped `codex` runs its native binary in place (renamed from `AGENT_COMMAND_CENTER_RAW_LAUNCH`). | unset | `programming_prompt_rewritten_with_evals/evals/harbor_agents/codex_account.py` (`NATIVE_CODEX_ENV`) |
| `ACC_SKIP_TRACKER` | ACC marker to skip agent-session tracking (renamed from `CODEX_AGENT_SKIP_TRACKER`). | unset | `programming_prompt_rewritten_with_evals/evals/harbor_agents/codex_account.py` (`NATIVE_CODEX_ENV`) |

The `ACC_*` variables are owned by linux_agent_command_center (Agent Command
Center); this repository only reads or sets them where its skills and
benchmark harness reference them. The standalone installer writes skill files
into the agent homes but exports no environment variables into the user's
system. Third-party home variables (`CODEX_HOME`, `CLAUDE_CONFIG_DIR`,
`GROK_HOME`) are read by `scripts/global_instructions.py` to locate native
instance directories but are owned by their respective products.

## Global instruction assembly

`scripts/global_instructions.py` provides `render_instructions` and
`write_instructions` to combine selected instruction texts into one global
Markdown file. The writer replaces only owned blocks and preserves unrelated
user instructions.

Build selected policies with Python 3.11 or newer (standard library only):

```bash
python3 scripts/global_instructions.py --skills v2:workflow,v2:commits,v2:worktree,v2:docs,v2:testing --runtime codex --config-home ~/.codex
```

Accepted parameters: `--list`, `--skills` (comma-separated, family-qualified
when ambiguous), `--source-root`, `--output`, `--runtime`, `--config-home`, and
`--bundle-dir`. An empty `--skills ''` clears managed selections while retaining
personal instructions. `--output` writes an explicit destination; otherwise
`--runtime` and `--config-home` resolve the native file. `--bundle-dir` creates
a transport bundle for isolated evaluation instances. `--list` prints available
policy names. Harbor uses the same builder to package one document
per job, then places it in each trial's native global file. Baselines clear
native instruction and skill surfaces; task prompts and judges are unchanged.
Generated documents contain a global overview, the selected policy list, and
one section per source with its original metadata and complete body. The
overview requires keeping raw session transcripts and chat exports outside
version control, including for private repositories. Markdown
headings are nested while fenced examples remain verbatim. Source files and
judge definitions are never rewritten by assembly.
The same CLI supports Codex, Claude, Grok, Cline, OpenCode, Cursor, and the
Local/Qwen, OpenRouter, and NVIDIA Codex homes (their ACC aliases are accepted).
Codex destinations receive at least a 1 MiB document budget to accommodate the
full combined instructions. ACC installs the tool as `acc-build-instructions`.
`instruction_path` resolves Codex's `AGENTS.md` and Claude's `CLAUDE.md`
under an explicit instance home, or `CODEX_HOME` / `CLAUDE_CONFIG_DIR`.

## Logging

Per the programming guidelines, any repository-generated log files must be
written under the repository-root `.log/` directory (created on demand) and are
gitignored to keep the working tree clean:

```bash
# Repository-generated logs live here (gitignored)
.log/<component>.log
```
