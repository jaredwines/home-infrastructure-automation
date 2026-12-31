#!/usr/bin/env python3
"""Exercise the printed command with a disposable launcher and fake downloader."""
import hashlib
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

TOOLING = Path(__file__).resolve().parents[2] / 'recovery/pve-recovery'
m = runpy.run_path(str(TOOLING / 'render-online-command.py'))
render = m['render']
for revision, digest in [('x' * 40, 'a' * 64), ('a' * 40, 'bad')]:
    try: render(revision, digest)
    except ValueError: pass
    else: raise AssertionError('Invalid release identity was accepted')

with tempfile.TemporaryDirectory(prefix='pve-command-test-') as temp:
    root = Path(temp); launcher = root / 'launcher.sh'; marker = root / 'ran'; workspace = root / 'tmp'
    workspace.mkdir()
    launcher.write_text('#!/bin/sh\nprintf ran > "$PVE_TEST_MARKER"\n')
    bin_dir = root / 'bin'; bin_dir.mkdir()
    (bin_dir / 'curl').write_text('''#!/bin/sh
while [ "$#" -gt 0 ]; do
  if [ "$1" = -o ]; then shift; out=$1; fi
  shift
done
cp "$PVE_TEST_LAUNCHER" "$out"
''')
    for f in bin_dir.iterdir(): f.chmod(0o700)
    env = dict(os.environ, PATH=str(bin_dir) + ':' + os.environ['PATH'],
               PVE_TEST_LAUNCHER=str(launcher), PVE_TEST_MARKER=str(marker), TMPDIR=str(workspace))
    digest = hashlib.sha256(launcher.read_bytes()).hexdigest()
    ok = subprocess.run(render('a' * 40, digest), shell=True, env=env, capture_output=True, text=True)
    assert ok.returncode == 0 and marker.read_text() == 'ran', 'verified launcher did not run'
    assert not list(workspace.iterdir()), 'verified command left its workspace behind'
    marker.unlink()
    bad = subprocess.run(render('a' * 40, '0' * 64), shell=True, env=env, capture_output=True, text=True)
    assert bad.returncode and not marker.exists(), 'unverified launcher was executed'

rendered = render('a' * 40, 'b' * 64)
assert 'raw.githubusercontent.com/jaredwines/home-infrastructure-automation/' in rendered
assert '/recovery/pve-recovery/online-recovery-launcher.sh' in rendered
assert 'b' * 64 in rendered
print('ONLINE COMMAND SYNTHETIC TEST: PASS')
