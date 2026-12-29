# Home Infrastructure Automation (HIA)

HIA contains the reviewed Ansible inventories and playbooks for the home infrastructure. Rotom Support (RS) remains the operational authority for Rotom, Gateway, NAS, PVE, their accounts, networks, persistent data, backups, and recovery.

## Execution

- Run Ansible from Rotom's pinned `ghcr.io/ansible-community/community-ee-minimal` image through the reviewed Rotom Compose definition. Do not install Ansible on the host or add a Dockerfile, image build, web interface, Docker socket, or unreviewed collection.
- Run one explicitly limited target at a time. Review the exact inventory and playbook before each run. The initial information playbook does not use `become`; it only collects minimal system facts and prints a small summary.
- Ansible creates temporary module files on the selected target. Inspect the result and check that those temporary entries are gone afterward.
- Use each target's dedicated `ansible` account and strict, key-only SSH alias. These target accounts have no sudo access. Rotom's `ansible` host account is only the non-root container identity and file owner; Rotom itself is administered locally through RS.
- Keep the `restrict` option on the Gateway and NAS service keys. The existing PVE key policy remains unchanged. `ansible.cfg` disables SSH TTY requests because Ansible's default PTY request is incompatible with the Gateway and NAS key restrictions.
- Stop on an unverified alias, unexpected host identity, missing account, unexpected or unreviewed SSH policy difference, unexpected inventory target, or RS conflict. Do not use personal credentials, agent forwarding, an SSH proxy, relaxed host checking, or broader privileges as fallback.
- Keep private keys, host keys, passwords, tokens, vault files, and appliance-only addressing/configuration out of this repository. Rotom mounts the exact required private inputs read-only from protected local paths.
- Docker's standard bridge permits egress beyond the selected target. Inventory limits are not network isolation. Do not change firewall or Docker network policy without a separately reviewed authorization.

## Scope

The initial production inventory covers Gateway, NAS, and PVE. Testing inventory hostnames are reserved under `.invalid`. The current supported task is a one-host system information check; domain-specific configuration playbooks and any web interface remain future work.

Before changing HIA, inspect its current tree and these instructions. Before changing a host, read the relevant RS runbook and inspect current live state. Preserve account, UID/GID, SSH, appliance, ownership, backup, and recovery contracts. Do not add credentials or expand the playbook scope merely to make a run succeed.
