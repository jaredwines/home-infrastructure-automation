# Home Infrastructure Automation

HIA is the Ansible project for Gateway, NAS, and PVE. Rotom runs the Ansible CLI from the pinned `ghcr.io/ansible-community/community-ee-minimal` container defined in Rotom Compose. Ansible is not installed on the Rotom host, and the container has no Docker socket or web interface. No Dockerfile or Builder is used.

The container runs as the non-root Rotom host identity `ansible` (`1100:1100`). On each remote target, the dedicated `ansible` account uses `/bin/sh` and has no sudo grant. The Gateway and NAS keys use OpenSSH's `restrict` option; the existing PVE key policy remains unchanged. The accounts and key-only connections were verified on 2026-12-29. Gateway reported Debian 13.7; NAS and PVE reported Debian 13.8. The NAS SSH user allowlist now includes the new `ansible` group; its separate `root`/`unifi-drive-ssh` policy and restricted rsync command remain unchanged. UniFi reboot and firmware-update persistence are unverified.

`ansible.cfg` requires strict host-key checking, uses `/work/production.yml`, and disables SSH TTY requests so Ansible works with the Gateway and NAS keys' `restrict` option. Rotom mounts this configuration, the production inventory, and the selected playbook read-only. SSH keys and trusted host records stay outside Git in protected Rotom paths and are mounted read-only into the on-demand container. The production inventory contains only the `ansible-*` aliases; actual addresses and host-key records remain on Rotom.

The current playbook gathers a minimal set of system facts on exactly one selected host per run. It does not use `become` or modify system configuration. Ansible still creates temporary module files under the target account while running and removes them afterward. On 2026-12-29, the Gateway, NAS, and PVE runs each reported three successful tasks, zero changes, and no unreachable or failed hosts; their temporary module entries were absent after the runs.

## Run the information check

Run these commands on Rotom after reviewing the selected host's RS procedure and verifying account, key, host trust, Compose inputs, and Docker health. Each command runs one service in a short-lived container and removes that run container after it exits. The standard Docker bridge allows outbound traffic beyond the selected host; `--limit` scopes Ansible's host selection but is not a network firewall.

### PVE

```bash
sudo docker compose -p ansible-pve -f /srv/rotom/stacks/platform/ansible/compose.yaml \
  run --rm -T --no-deps ansible-pve ansible-playbook --limit pve \
  /work/collect-system-information.yml
```

### Gateway

```bash
sudo docker compose -p ansible-gateway -f /srv/rotom/stacks/platform/ansible/compose.yaml \
  run --rm -T --no-deps ansible-gateway ansible-playbook --limit gateway \
  /work/collect-system-information.yml
```

### NAS

```bash
sudo docker compose -p ansible-nas -f /srv/rotom/stacks/platform/ansible/compose.yaml \
  run --rm -T --no-deps ansible-nas ansible-playbook --limit nas \
  /work/collect-system-information.yml
```

An Ansible module run is not a zero-write check: it uses a temporary remote directory. If authentication, host trust, account policy, the one-host assertion, or cleanup differs from expectation, stop and follow RS. Do not switch to `ai`, personal keys, `become`, or relaxed host checking to make it pass.

## Current limits

There is no web interface, automatic schedule, broad maintenance playbook, or sudo-enabled Ansible target account. Web UI work and additional playbooks need a separate reviewed design and authorization. Gateway and NAS account behavior may be affected by UniFi appliance updates; recheck their current account and SSH policy after updates before relying on them.
