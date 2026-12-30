# Home Infrastructure Automation (HIA)

HIA contains the reviewed Ansible inventories and playbooks for the home infrastructure. Rotom Support (RS) remains the operational authority for Rotom, Gateway, NAS, PVE, their accounts, networks, persistent data, backups, and recovery.

## Execution

- Keep the command-line workflow available through Rotom's pinned `ghcr.io/ansible-community/community-ee-minimal` image and reviewed Home Infrastructure Compose (HIC) definition, formerly maintained in Rotom Compose. Semaphore UI is a separate pinned native container defined in the same Compose file; do not install Ansible on the host or add a Dockerfile, image build, or Docker socket.
- Run one explicitly limited target at a time. Review the exact inventory and playbook before each run. The current information playbook does not use `become`; it collects minimal system facts, uptime, and root-filesystem capacity using read-only commands, then prints a concise summary without changing system configuration.
- Semaphore may run only the existing information playbook through three manual templates for Gateway, NAS, and PVE. Each template must select its matching target, use the production inventory, and disable prompts for branch, inventory, limit, and CLI arguments. Keep schedules, auto-run, webhooks, and other applications disabled.
- Semaphore's server administrator can edit templates and run arbitrary code available to the service; a task-runner role can start the saved templates. Limit administrator access to the authorized operator, and review HIA repository changes before any task is started. The playbook repository and task output are part of the execution trust boundary.
- Semaphore has a bundled Ansible runtime separate from the CLI execution environment. Review and verify both runtimes when changing dependencies or behavior.
- Ansible creates temporary module files on the selected target. Inspect the result and check that those temporary entries are gone afterward.
- Use each target's dedicated `ansible` account and strict, key-only SSH alias. These target accounts have no sudo access. Rotom's `ansible` host account is only the non-root container identity and file owner; Rotom itself is administered locally through RS.
- Keep the `restrict` option on the Gateway, NAS, and PVE Ansible service keys. `ansible.cfg` disables SSH TTY requests to remain compatible with these key restrictions.
- Stop on an unverified alias, unexpected host identity, missing account, unexpected or unreviewed SSH policy difference, unexpected inventory target, or RS conflict. Do not use personal credentials, agent forwarding, an SSH proxy, relaxed host checking, or broader privileges as fallback.
- Keep private keys, host keys, passwords, tokens, vault files, and appliance-only addressing/configuration out of this repository. Rotom mounts the exact required private inputs read-only from protected local paths. Semaphore uses the existing target keys through its read-only SSH configuration; do not copy them into Git or replace them with personal keys.
- Docker's standard bridge permits egress beyond the selected target. Inventory limits are not network isolation. Do not change firewall or Docker network policy without a separately reviewed authorization.

## Scope

The production inventory covers Gateway, NAS, and PVE. Testing inventory hostnames are reserved under `.invalid`. The recovery inventory intentionally has no hosts until an authorized recovery plan defines them. The current supported task is a one-host system information check. Domain-specific configuration playbooks and additional UI templates remain future work.

The Rotom and Steam Deck playbook/role directories are structural placeholders. Steam Deck access and execution remain governed by Steam Deck Support and require separate authorization. The `recover-infrastructure.yml` and `deploy-compose.yml` entry points fail closed until their tasks are reviewed and implemented. `recovery/pve-recovery/` contains a staged source mirror of the RS PVE recovery tools; it remains dormant and is not an HIA recovery capability. Its release and operator-document references still target the existing RS source package. `tests/pve-recovery/` contains synthetic tests for this staged source. Do not generate a recovery bundle, run recovery, or update recovery media from this source before the release boundary and operator-document inputs are migrated and reviewed.

Before changing HIA, inspect its current tree and these instructions. Before changing a host, read the relevant RS runbook and inspect current live state. Preserve account, UID/GID, SSH, appliance, ownership, backup, and recovery contracts. Do not add credentials or expand the playbook scope merely to make a run succeed.
