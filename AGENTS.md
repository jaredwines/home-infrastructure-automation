# Home Infrastructure Automation instructions

HIA contains reviewed automation for home infrastructure. Its initial documentation does not establish that automation, deployment, access, or recovery has been implemented or authorized.

Before project changes, inspect the relevant repository state and instructions, identify the target and applicable governing operational sources, and preserve unrelated work. Follow target-specific authorization and change procedures. For Rotom, resolve Rotom Support with `rs path` and follow its applicable runbooks; administer Rotom locally. Use only verified, authorized dedicated connections for remote hosts. PVE work remains subject to its documented operator boundary.

Keep playbooks, inventories, and configuration non-secret. Never commit passwords, tokens, private keys, credentials, or sensitive application data. Preserve existing identities, ownership, persistent data, backups, networks, and recovery paths. Do not change production backup jobs, repositories, schedules, or settings as an AI agent; follow the Rotom Support Backup Preservation Rule and applicable human-operator procedures.

A read-only objective is not enforced by Ansible check mode alone. Design and test actual identity, runner, host-access, and command boundaries. Do not expose existing broad administrative keys to an automation runner or assume that a container's localhost is the Rotom host. Do not recreate retired interfaces without separate authorization.

Changes to HIA do not authorize deployment, host access provisioning, service lifecycle actions, or changes to Rotom Compose or Rotom Support. Follow each repository's own procedures, and perform applicable cross-repository impact assessment without automatically modifying downstream repositories. Validate changes proportionately and report untested behavior and recovery limitations.
