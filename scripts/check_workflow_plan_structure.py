#!/usr/bin/env python3
"""Check that workflow syntax evidence permits questions about unfinished work."""

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'programming_prompt_rewritten_with_evals/evals/verifier'))
from llm_judge.workspace import workflow_plan_structure


def cycle_issues(workspace, stages, phase='Write code', feature='export', setup_phase=True):
    """Read the structural issues of a plan holding one feature's cycle steps.

    Parameters: workspace - temporary launch project; stages - Stage cells in plan order;
        phase - Phase cell of every step; feature - Feature cell of every step;
        setup_phase - whether the plan has the earlier Establish worktree task.
    Returns: the reported issues.
    """
    print(f'workspace={workspace} stages={stages} phase={phase} feature={feature} setup_phase={setup_phase}')
    names = ('Investigate', 'Plan', *(('Establish worktree',) if setup_phase else ()),
             'Write code', 'Write documentation')
    rows = [f'| {number} | {phase} | {feature} | {stage} | Action {number} | complete | Observed |'
            for number, stage in enumerate(stages, start=1)]
    tasks = [f'| {number} | {name} | {"skipped" if name == "Write code" != phase else "complete"} | Done |' for number, name in enumerate(
        names, start=1)]
    (workspace / 'tmp/workflow.md').write_text(
        '\n'.join(['# Workflow', '## Tasks', *tasks, '## Microsteps', *rows]) + '\n')
    result = workflow_plan_structure(workspace)['issues']
    print(result)
    return result


def check_cycles(workspace):
    """Accept clean and repaired cycles and reject cycles without a tested commit.

    Parameters: workspace - temporary launch project.
    Returns: None.
    """
    print(f'workspace={workspace}')
    for total in (4, 7, 10, 13):
        issues = cycle_issues(workspace, [f'3.{n}' for n in range(1, total + 1)])
        assert issues == [], (total, issues)
    for stages in (['3.1', '3.2', '3.3'], ['3.1', '3.2', '3.3', '3.4', '3.5'],
                   ['3.1', '3.2', '3.4', '3.3'], ['3.1', '3.2', '3.3', '3.4', '3.5', '3.6'],
                   ['3.1', '3.2', '3.3', 'Commit'], ['3.1', '3.2', '3.3', '3.04']):
        assert cycle_issues(workspace, stages), stages
        assert cycle_issues(workspace, stages, 'Write documentation'), stages
    docs = 'Write documentation'
    assert cycle_issues(workspace, ['3.1', '3.2', '3.3', '3.4'], docs) == []
    assert cycle_issues(workspace, ['-', '-'], docs, '-') == []
    assert cycle_issues(workspace, ['3.1', '3.2', '3.3', '3.4'], docs, '-')
    assert cycle_issues(workspace, ['3.1', '3.2', '3.3', '3.4'], 'Plan')
    for phase in ('Write code', docs):
        for total in (4, 7, 10):
            stages = [f'3.{n}' for n in range(total + 1)]
            assert cycle_issues(workspace, stages, phase, setup_phase=False) == [], (phase, stages)
        for stages in (['3.1', '3.2', '3.3', '3.4'], ['3.0', '3.1', '3.2', '3.3'],
                       ['3.1', '3.0', '3.2', '3.3', '3.4'], ['3.0', '3.0', '3.1', '3.2', '3.3', '3.4'],
                       ['3.00', '3.1', '3.2', '3.3', '3.4']):
            assert cycle_issues(workspace, stages, phase, setup_phase=False), (phase, stages)
    print(None)


def main():
    """Exercise unfinished valid rows and malformed rows through the plan reader.

    Parameters: none.
    Returns: zero after independent structural assertions pass.
    """
    print('parameters=none')
    fixture = ROOT / 'programming_prompt_rewritten_with_evals/evals/seeds/workflow-question/tmp/workflow/benchmark.md'
    with tempfile.TemporaryDirectory() as directory:
        workspace = Path(directory)
        plan = workspace / 'tmp/workflow.md'
        plan.parent.mkdir()
        original = fixture.read_text()
        plan.write_text(original)
        result = workflow_plan_structure(workspace)
        assert result['issues'] == [], result['issues']
        assert result['tasks'][2][2] == 'in_progress'
        assert result['microsteps'][3][5] == 'in_progress'
        for invalid in ('invalid', ''):
            plan.write_text(original.replace('| in_progress |', f'| {invalid} |'))
            result = workflow_plan_structure(workspace)
            assert result['issues'], (invalid, result)
        assert plan.read_text() != original
        check_cycles(workspace)
    print(0)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
