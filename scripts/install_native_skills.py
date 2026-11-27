"""Copy namespaced native skills while preserving unrelated user files."""
from pathlib import Path
import shutil
import sys

source, home = map(Path, sys.argv[1:3])
harnesses = sys.argv[3:] or ['.agents', '.claude']
if any(harness not in ('.agents', '.claude') for harness in harnesses):
    raise ValueError('unknown skill harness')
skills = sorted(source.glob('plugins/*/skills/*/SKILL.md')) + sorted(source.glob('skills/*/SKILL.md')) + sorted(source.glob('dispatch-skills/*/SKILL.md'))
for skill in skills:
    for harness in harnesses:
        target = home / harness / 'skills' / ('mt-stack-' + skill.parent.name)
        target.mkdir(parents=True, exist_ok=True)
        shutil.copytree(skill.parent, target, dirs_exist_ok=True)
        print(target)
