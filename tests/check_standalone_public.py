"""Exercise public standalone installer discovery with network unavailable."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    home=Path(directory)
    tools=home/'bin'
    tools.mkdir()
    for name,body in {'getent':'printf "%s:x:%s:%s::%s:/bin/bash\\n" "$USER" "$(id -u)" "$(id -g)" "$TEST_HOME"', 'curl':'exit 67', 'wget':'exit 67'}.items():
        p=tools/name
        p.write_text('#!/bin/sh\n'+body+'\n')
        p.chmod(0o755)
    env=dict(os.environ,HOME=str(home),TEST_HOME=str(home),PATH=str(tools)+':'+os.environ['PATH'],XDG_STATE_HOME=str(home/'state'),XDG_CACHE_HOME=str(home/'cache'))
    for args in (['--list-components'],['--export-selection']):
        result=subprocess.run(['bash',str(root/'install.sh'),*args],env=env,text=True,capture_output=True,timeout=30)
        assert result.returncode==0,(args,result.stdout,result.stderr)
        if args==['--export-selection']:
            assert isinstance(json.loads(result.stdout),dict)
        else:
            assert '\t' in result.stdout,result.stdout
print('PASS: standalone public discovery and selection export with downloads blocked')

# Verify actual skill copies independently for both public component forms.
with tempfile.TemporaryDirectory() as directory:
    home=Path(directory)
    tools=home/'bin'
    tools.mkdir()
    (tools/'getent').write_text('#!/bin/sh\nprintf "%s:x:%s:%s::%s:/bin/bash\\n" "$USER" "$(id -u)" "$(id -g)" "$TEST_HOME"\n')
    (tools/'getent').chmod(0o755)
    env=dict(os.environ,HOME=str(home),TEST_HOME=str(home),PATH=str(tools)+':'+os.environ['PATH'],XDG_STATE_HOME=str(home/'state'),XDG_CACHE_HOME=str(home/'cache'))
    sentinel=home/'.agents/skills/personal/SKILL.md'
    sentinel.parent.mkdir(parents=True)
    sentinel.write_text('personal skill stays intact')
    for component,harness in (('codex_skills','.agents'),('claude_skills','.claude')):
        for attempt in range(2):
            result=subprocess.run(['bash',str(root/'install.sh'),'--select',component],env=env,text=True,capture_output=True,timeout=30)
            assert result.returncode==0,(component,result.stdout,result.stderr)
        actual=home/harness/'skills/mt-stack-commit/SKILL.md'
        assert actual.read_bytes()==(root/'plugins/commit-guidelines/skills/commit/SKILL.md').read_bytes(),component
    result=subprocess.run(['bash',str(root/'install.sh'),'--select','unknown'],env=env,text=True,capture_output=True,timeout=30)
    assert result.returncode!=0,(result.stdout,result.stderr)
    assert sentinel.read_text()=='personal skill stays intact'
    assert (home/'.agents/skills/mt-stack-commit/SKILL.md').is_file()
print('PASS: both real native skill forms, idempotence and rejection preserve isolated user state')
