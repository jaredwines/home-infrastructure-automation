#!/usr/bin/env python3
"""Prepare an unencrypted, operator-selected PVE recovery bundle; no secrets enter Git."""
import base64
import hashlib
import importlib.machinery
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import tarfile

HERE = Path(__file__).resolve().parent
recovery_assets = importlib.machinery.SourceFileLoader('pve_recovery_assets', str(HERE / 'recovery-assets.py')).load_module()
PROJECT = 'aa4a508c-7126-44be-bca4-f1a5a386034e'
DOMAIN = 'https://secrets.rotom.casa'
PACKAGE = Path('/var/cache/apt/archives/sudo_1.9.16p2-3+deb13u5_amd64.deb')
PACKAGE_SHA256 = 'fadefd6a81efae46d0fc5ba4299738a7335e53fd19e0c7bff1265b76c04efd50'
RESTIC_PACKAGE = Path('/var/cache/apt/archives/restic_0.18.0-1+b4_amd64.deb')
RESTIC_SHA256 = '4888fb20b272a28b84ac39171b7d7f0d9a58c2aeae51ec28e54684648d66e12c'
HOST_TYPES = ('ecdsa', 'ed25519', 'rsa')
USERS = ('jared', 'fran', 'ai')
# Rotom Personal Recovery stores the current PVE ai authorization under its
# ai account path; use that source for the current bundle.
AUTH_SOURCE_USERS = {'jared': 'jared', 'fran': 'fran', 'ai': 'ai'}
SSH_RECOVERY = {
    'root/id_rsa': ('/ssh/pve/users/root/keys/private', 'id_rsa'),
    'root/id_rsa.pub': ('/ssh/pve/users/root/keys/public', 'id_rsa.pub'),
    'root/config': ('/ssh/pve/users/root/config', 'config'),
    'root/known_hosts': ('/ssh/pve/users/root/known_hosts', 'known_hosts'),
    'root/authorized_keys': ('/ssh/pve/users/root/authorized_keys', 'authorized_keys'),
    'jared/known_hosts': ('/ssh/pve/users/jared/known_hosts', 'known_hosts'),
    'system/ssh_config': ('/ssh/pve/system/config', 'ssh_config'),
    'system/sshd_config': ('/ssh/pve/system/config', 'sshd_config'),
    'proxmox/pve/ssh_known_hosts': ('/ssh/pve/system/proxmox/nodes/pve', 'ssh_known_hosts'),
    'proxmox/proxmox/ssh_known_hosts': ('/ssh/pve/system/proxmox/nodes/proxmox', 'ssh_known_hosts'),
}

def fail(message):
    raise RuntimeError(message)

def fetch(folder):
    command = ['infisical', 'secrets-manager', 'secrets', 'get', '--env', 'prod',
               '--projectId', PROJECT, '--domain', DOMAIN, '--path', folder,
               '--output', 'json', '--silent', '--expand=false']
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode:
        fail('Infisical retrieval failed for ' + folder)
    entries = json.loads(result.stdout)
    if not isinstance(entries, list):
        fail('Unexpected Infisical response for ' + folder)
    out = {}
    for entry in entries:
        name = entry['secretKey']
        if name in out:
            fail('Duplicate Infisical entry in ' + folder)
        out[name] = base64.b64decode(entry['secretValue'], validate=True)
    return out

def put(path, data, mode):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(fd, 'wb') as f:
        f.write(data)
    if path.read_bytes() != data:
        fail('Verification failed for ' + str(path))

def canonical_origin(value):
    return value.strip().rstrip('/').removesuffix('.git').rstrip('/')

def verified_repository(path, expected_origin, expected_branch='main'):
    origin = subprocess.run(['git', 'remote', 'get-url', 'origin'], cwd=path,
                            capture_output=True, text=True, check=False)
    if origin.returncode or canonical_origin(origin.stdout) != canonical_origin(expected_origin):
        fail('Repository origin does not match the expected public source')
    branch = subprocess.run(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], cwd=path,
                            capture_output=True, text=True, check=False)
    if branch.returncode or branch.stdout.strip() != expected_branch:
        fail('Recovery source checkout does not match the requested branch')
    upstream_name = subprocess.run(['git', 'rev-parse', '--symbolic-full-name', '@{upstream}'], cwd=path,
                                   capture_output=True, text=True, check=False)
    if upstream_name.returncode or upstream_name.stdout.strip() != 'refs/remotes/origin/' + expected_branch:
        fail('Recovery source branch must track its matching origin branch')
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=path,
                              capture_output=True, text=True, check=False)
    upstream = subprocess.run(['git', 'rev-parse', '@{upstream}'], cwd=path,
                              capture_output=True, text=True, check=False)
    if revision.returncode or upstream.returncode or revision.stdout.strip() != upstream.stdout.strip():
        fail('Recovery source checkout must match its tracked upstream')
    try:
        published_ref = 'refs/heads/' + expected_branch
        published = subprocess.run(['git', 'ls-remote', '--exit-code', expected_origin, published_ref],
                                   cwd=path, capture_output=True, text=True, check=False, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        fail('Cannot verify the published recovery source main branch')
    published_revisions = [line.split('\t', 1)[0] for line in published.stdout.splitlines()
                           if line.endswith('\t' + published_ref)]
    if published.returncode or len(published_revisions) != 1:
        if expected_branch == 'main':
            fail('Cannot verify the published recovery source main branch')
        fail('Cannot verify the requested published recovery source branch')
    if revision.stdout.strip() != published_revisions[0]:
        if expected_branch == 'main':
            fail('Recovery source checkout does not match published main')
        fail('Recovery source checkout does not match its published branch')
    status = subprocess.run(['git', 'status', '--porcelain', '--untracked-files=all'], cwd=path,
                            capture_output=True, text=True, check=False)
    if status.returncode or status.stdout:
        fail('Recovery source checkout must be clean')
    archive = subprocess.run(['git', 'archive', '--format=tar', 'HEAD'], cwd=path,
                             capture_output=True, check=False)
    if archive.returncode:
        fail('Cannot archive the verified recovery source')
    return revision.stdout.strip(), archive.stdout

def require_released_source(path):
    status_path = path / 'recovery/pve-recovery/RELEASE-STATUS.txt'
    if status_path.is_symlink() or not status_path.is_file() or status_path.read_bytes() != b'released\n':
        fail('HIA recovery source is not released; do not build recovery media')

def require_candidate_source(path):
    status_path = path / 'recovery/pve-recovery/RELEASE-STATUS.txt'
    if status_path.is_symlink() or not status_path.is_file():
        fail('HIA recovery candidate status is unavailable')
    status = status_path.read_text(encoding='utf-8').splitlines()
    if not status or status[0] != 'candidate — unreleased':
        fail('Rehearsal media requires an explicitly unreleased HIA candidate')

def require_candidate_branch(path, branch):
    if branch == 'main' or not branch.startswith('codex/'):
        fail('Rehearsal media requires an explicitly named codex candidate branch')
    check = subprocess.run(['git', 'check-ref-format', '--branch', branch], cwd=path,
                           capture_output=True, text=True, check=False)
    if check.returncode:
        fail('Rehearsal candidate branch name is invalid')

def require_candidate_pair(hia_branch, his_branch):
    if not hia_branch.endswith('-hia') or his_branch != hia_branch[:-3] + 'his':
        fail('Rehearsal media requires the matching HIA/HIS candidate branch pair')

def parse_invocation(argv):
    if len(argv) > 1 and argv[1] == '--rehearsal-only':
        if len(argv) not in (6, 7, 8):
            fail('Usage: build-usb-bundle.py --rehearsal-only EXISTING-USB-DIRECTORY CLEAN-HIS-CHECKOUT HIA-CANDIDATE-BRANCH HIS-CANDIDATE-BRANCH [SUDO-DEB [RESTIC-DEB]]')
        return {
            'parent': argv[2], 'his_root': argv[3], 'hia_branch': argv[4],
            'his_branch': argv[5], 'package': argv[6] if len(argv) >= 7 else None,
            'restic': argv[7] if len(argv) == 8 else None, 'rehearsal': True,
        }
    if len(argv) not in (3, 4, 5):
        fail('Usage: build-usb-bundle.py EXISTING-USB-DIRECTORY CLEAN-HIS-MAIN-CHECKOUT [SUDO-DEB [RESTIC-DEB]]')
    return {
        'parent': argv[1], 'his_root': argv[2],
        'package': argv[3] if len(argv) >= 4 else None,
        'restic': argv[4] if len(argv) == 5 else None,
        'hia_branch': 'main', 'his_branch': 'main', 'rehearsal': False,
    }

def verified_online_command(source_root, his_root, revision):
    launcher_path = source_root / 'recovery/pve-recovery/online-recovery-launcher.sh'
    renderer_path = source_root / 'recovery/pve-recovery/render-online-command.py'
    command_path = his_root / 'devices/pve/runbooks/ONLINE-COMMAND.txt'
    for path in (launcher_path, renderer_path, command_path):
        if path.is_symlink() or not path.is_file():
            fail('Recovery online command inputs must be regular files')
    renderer = runpy.run_path(str(renderer_path))
    launcher_sha = hashlib.sha256(launcher_path.read_bytes()).hexdigest()
    expected = (renderer['render'](revision, launcher_sha) + '\n').encode()
    if command_path.read_bytes() != expected:
        fail('HIS ONLINE-COMMAND.txt does not pin the verified HIA recovery launcher')
    return expected

def main():
    invocation = parse_invocation(sys.argv)
    parent = Path(invocation['parent']).resolve(strict=True)
    if not parent.is_dir():
        fail('Destination must be an existing directory')
    source_root = Path(__file__).resolve().parents[2]
    his_root = Path(invocation['his_root']).resolve(strict=True)
    if not his_root.is_dir():
        fail('HIS source must be an existing checkout directory')
    if parent == source_root or source_root in parent.parents or parent == his_root or his_root in parent.parents:
        fail('Destination must be outside both source checkouts')
    if invocation['rehearsal']:
        require_candidate_source(source_root)
        require_candidate_branch(source_root, invocation['hia_branch'])
        require_candidate_branch(his_root, invocation['his_branch'])
        require_candidate_pair(invocation['hia_branch'], invocation['his_branch'])
    else:
        require_released_source(source_root)
    hia_branch = invocation['hia_branch']
    his_branch = invocation['his_branch']
    target_name = 'pve-recovery-rehearsal' if invocation['rehearsal'] else 'pve-recovery'
    target = parent / target_name
    if target.exists() or target.is_symlink():
        fail('Destination ' + target_name + ' already exists; preserve it and choose another directory')
    revision, archive = verified_repository(
        source_root, 'https://github.com/jaredwines/home-infrastructure-automation', hia_branch)
    his_revision, his_archive = verified_repository(
        his_root, 'https://github.com/jaredwines/home-infrastructure-support', his_branch)
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:') as tar:
        names = set(tar.getnames())
        required = {'recovery/pve-recovery/bootstrap.sh', 'recovery/pve-recovery/restore-ssh.py',
                    'recovery/pve-recovery/restore-host.py', 'recovery/pve-recovery/setup-zsh.py',
                    'recovery/pve-recovery/recovery-assets.py', 'recovery/pve-recovery/README.md',
                    'recovery/pve-recovery/online-recovery-launcher.sh',
                    'recovery/pve-recovery/render-online-command.py'}
        if not required.issubset(names):
            fail('Committed HIA revision lacks required recovery files')
    with tarfile.open(fileobj=io.BytesIO(his_archive), mode='r:') as tar:
        his_names = set(tar.getnames())
        required_his = {'devices/pve/runbooks/PVE-Recovery-Online-and-USB-Methods.md',
                        'devices/pve/runbooks/START-HERE.txt', 'devices/pve/runbooks/ONLINE-COMMAND.txt',
                        'runbooks/disaster-recovery.md'}
        if not required_his.issubset(his_names):
            fail('Committed HIS revision lacks required offline recovery documents')
    bootstrap = (source_root / 'recovery/pve-recovery/bootstrap.sh').read_bytes()
    ssh_helper = (source_root / 'recovery/pve-recovery/restore-ssh.py').read_bytes()
    host_helper = (source_root / 'recovery/pve-recovery/restore-host.py').read_bytes()
    guide = (his_root / 'devices/pve/runbooks/PVE-Recovery-Online-and-USB-Methods.md').read_bytes()
    start_here = (his_root / 'devices/pve/runbooks/START-HERE.txt').read_bytes()
    online_command = verified_online_command(source_root, his_root, revision)
    package_source = Path(invocation['package']) if invocation['package'] else PACKAGE
    package = package_source.read_bytes()
    if hashlib.sha256(package).hexdigest() != PACKAGE_SHA256:
        fail('Cached sudo package does not match the reviewed checksum')
    restic_source = Path(invocation['restic']) if invocation['restic'] else RESTIC_PACKAGE
    restic_package = restic_source.read_bytes()
    if hashlib.sha256(restic_package).hexdigest() != RESTIC_SHA256:
        fail('Restic package does not match the reviewed checksum')
    print('Destination:', target, flush=True)
    if invocation['rehearsal']:
        print('Purpose: unreleased candidate rehearsal media; never production recovery media', flush=True)
    print('HIA recovery source revision:', revision, flush=True)
    print('HIS operator document revision:', his_revision, flush=True)
    subprocess.run(['findmnt', '-T', str(parent), '-o', 'TARGET,SOURCE,FSTYPE'], check=True)
    print('This writes unencrypted PVE host and root SSH private keys to the selected destination.')
    if invocation['rehearsal']:
        print('Use only under the HIS isolated recovery rehearsal procedure on a non-production target.')
        confirmation = 'REHEARSE'
        prompt = 'Type REHEARSE after confirming the exact rehearsal USB and isolated target: '
    else:
        confirmation = 'COPY'
        prompt = 'Type COPY after confirming this is the intended USB: '
    if input(prompt) != confirmation:
        fail('Cancelled')
    public_assets = {}
    try:
        with tempfile.TemporaryDirectory(prefix='pve-public-assets-', dir='/dev/shm') as temporary:
            for name in recovery_assets.PUBLIC_ASSETS:
                path = Path(temporary) / name
                recovery_assets.download_asset(name, path)
                public_assets[name] = path.read_bytes()
    except (OSError, ValueError) as exc:
        public_assets.clear()
        print('Optional offline Zsh packages omitted:', exc, file=sys.stderr)
    private = fetch('/ssh/pve/system/host-keys/private')
    public = fetch('/ssh/pve/system/host-keys/public')
    auth = {u: fetch('/ssh/pve/users/' + AUTH_SOURCE_USERS[u] + '/authorized_keys') for u in USERS}
    folders = {folder: fetch(folder) for folder in {item[0] for item in SSH_RECOVERY.values()}}
    ssh_recovery = {}
    for destination, (folder, name) in SSH_RECOVERY.items():
        data = folders[folder].get(name)
        if not data:
            fail('Missing PVE SSH recovery input: ' + destination)
        ssh_recovery[destination] = data
    with tempfile.TemporaryDirectory(prefix='pve-key-check-', dir='/dev/shm') as scratch:
        checkdir = Path(scratch)
        for kind in HOST_TYPES:
            name = 'ssh_host_' + kind + '_key'
            if name not in private or name + '.pub' not in public:
                fail('Missing backed-up PVE ' + kind + ' host key pair')
            keyfile = checkdir / name
            put(keyfile, private[name], 0o600)
            result = subprocess.run(['ssh-keygen', '-y', '-f', str(keyfile)], capture_output=True, check=False)
            if result.returncode or result.stdout.split()[:2] != public[name + '.pub'].split()[:2]:
                fail('Invalid or mismatched PVE ' + kind + ' host key pair')
        for user in USERS:
            data = auth[user].get('authorized_keys')
            if not data:
                fail('Missing authorized_keys for ' + user)
            checkfile = checkdir / (user + '-authorized-keys')
            put(checkfile, data, 0o600)
            if subprocess.run(['ssh-keygen', '-lf', str(checkfile)], capture_output=True).returncode:
                fail('Invalid authorized_keys for ' + user)
        root_key = checkdir / 'root-id-rsa'
        put(root_key, ssh_recovery['root/id_rsa'], 0o600)
        derived = subprocess.run(['ssh-keygen', '-y', '-f', str(root_key)], capture_output=True, check=False)
        if derived.returncode or derived.stdout.split()[:2] != ssh_recovery['root/id_rsa.pub'].split()[:2]:
            fail('Invalid or mismatched PVE root SSH key pair')
        root_auth = checkdir / 'root-authorized-keys'
        put(root_auth, ssh_recovery['root/authorized_keys'], 0o600)
        root_public = checkdir / 'root-id-rsa.pub'
        put(root_public, ssh_recovery['root/id_rsa.pub'], 0o600)
        auth_fingerprints = subprocess.run(['ssh-keygen', '-lf', str(root_auth)], capture_output=True)
        public_fingerprint = subprocess.run(['ssh-keygen', '-lf', str(root_public)], capture_output=True)
        if auth_fingerprints.returncode or public_fingerprint.returncode:
            fail('Invalid PVE root authorized_keys')
        fingerprints = [line.split()[1] for line in auth_fingerprints.stdout.splitlines() if len(line.split()) >= 2]
        if public_fingerprint.stdout.split()[1] not in fingerprints:
            fail('PVE root SSH key is not in saved root authorization')
    os.mkdir(target, 0o700)
    if invocation['rehearsal']:
        notice = (
            'UNRELEASED CANDIDATE — ISOLATED REHEARSAL ONLY\n\n'
            'This bundle contains real recovery credentials and is not an operational release. '
            'Use it only for the separately authorized HIS recovery rehearsal on a verified '
            'non-production replacement target, following the current RS recovery safety '
            'conditions and the HIS candidate procedure. Do not use it for production recovery. '
            'Keep, return, or destroy the media only as the applicable recovery procedure directs.\n'
        )
        put(target / 'REHEARSAL-ONLY.txt', notice.encode(), 0o600)
    for folder in ('keys', 'keys/pve-host', 'keys/authorized', 'packages'):
        os.mkdir(target / folder, 0o700)
    for user in USERS:
        os.mkdir(target / 'keys/authorized' / user, 0o700)
        put(target / 'keys/authorized' / user / 'authorized_keys', auth[user]['authorized_keys'], 0o600)
    for kind in HOST_TYPES:
        name = 'ssh_host_' + kind + '_key'
        put(target / 'keys/pve-host' / name, private[name], 0o600)
        put(target / 'keys/pve-host' / (name + '.pub'), public[name + '.pub'], 0o644)
    for directory in ('ssh-recovery', 'ssh-recovery/root', 'ssh-recovery/jared',
                      'ssh-recovery/system', 'ssh-recovery/proxmox',
                      'ssh-recovery/proxmox/pve', 'ssh-recovery/proxmox/proxmox'):
        os.mkdir(target / directory, 0o700)
    for destination, data in ssh_recovery.items():
        put(target / 'ssh-recovery' / destination, data, 0o600)
    put(target / 'pve-bootstrap', bootstrap, 0o700)
    put(target / 'pve-ssh-recovery', ssh_helper, 0o700)
    put(target / 'pve-host-recovery', host_helper, 0o700)
    put(target / 'pve-zsh-setup', (source_root / 'recovery/pve-recovery/setup-zsh.py').read_bytes(), 0o700)
    put(target / 'recovery-assets.py', (source_root / 'recovery/pve-recovery/recovery-assets.py').read_bytes(), 0o600)
    put(target / 'README.md', guide, 0o600)
    put(target / 'START-HERE.txt', start_here, 0o600)
    put(target / 'ONLINE-COMMAND.txt', online_command, 0o600)
    put(target / 'home-infrastructure-automation.tar', archive, 0o600)
    put(target / 'home-infrastructure-support.tar', his_archive, 0o600)
    purpose = 'unreleased isolated rehearsal only' if invocation['rehearsal'] else 'released recovery media'
    manifest = (f'Bundle purpose: {purpose}\n'
                f'HIA source branch: {hia_branch}\n'
                f'HIS source branch: {his_branch}\n'
                f'HIA recovery source commit: {revision}\n'
                f'HIA recovery source SHA-256: {hashlib.sha256(archive).hexdigest()}\n'
                f'HIS operator document commit: {his_revision}\n'
                f'HIS operator document SHA-256: {hashlib.sha256(his_archive).hexdigest()}\n')
    put(target / 'SOURCE-MANIFEST.txt', manifest.encode(), 0o600)
    put(target / 'packages' / PACKAGE.name, package, 0o600)
    put(target / 'packages' / RESTIC_PACKAGE.name, restic_package, 0o600)
    for name, data in public_assets.items():
        put(target / 'packages' / name, data, 0o600)
    print('Bundle created and each written file compared:', target)
    print('The bundle is unencrypted. Safely eject the USB and keep it available for recovery.')

if __name__ == '__main__':
    os.umask(0o077)
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        print('STOP:', str(exc), file=sys.stderr)
        sys.exit(1)
