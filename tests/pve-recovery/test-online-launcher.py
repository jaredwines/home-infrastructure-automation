#!/usr/bin/env python3
"""The candidate launcher must stop before network access or setup."""
import os
from pathlib import Path
import subprocess
import tempfile

TOOLING = Path(__file__).resolve().parents[2] / 'recovery/pve-recovery'
launcher = TOOLING / 'online-recovery-launcher.sh'

with tempfile.TemporaryDirectory(prefix='pve-launcher-candidate-test-') as temp:
    root = Path(temp)
    bin_dir = root / 'bin'; bin_dir.mkdir()
    marker = root / 'network-called'
    curl = bin_dir / 'curl'
    curl.write_text('#!/bin/sh\nprintf called > "$PVE_TEST_MARKER"\n')
    curl.chmod(0o700)
    fake_id = bin_dir / 'id'
    fake_id.write_text('#!/bin/sh\nif [ "$1" = -u ]; then echo 0; else exec /usr/bin/id "$@"; fi\n')
    fake_id.chmod(0o700)
    env = dict(os.environ, PATH=str(bin_dir) + ':' + os.environ['PATH'],
               PVE_TEST_MARKER=str(marker))
    result = subprocess.run(['bash', str(launcher)], env=env, capture_output=True, text=True)
    assert result.returncode != 0, 'unreleased candidate unexpectedly ran'
    assert 'not released' in result.stderr
    assert not marker.exists(), 'unreleased candidate accessed the network'

print('UNRELEASED ONLINE LAUNCHER FAIL-CLOSED TEST: PASS')
