# Home Infrastructure Automation

Home Infrastructure Automation (HIA) is the planned home for reviewed Ansible automation for the home infrastructure. The repository is at an initial documentation stage; no playbooks, inventories, roles, runner, or recovery procedures have yet been implemented or verified here.

The first proposed workflow is an on-demand, read-only health check for Rotom, Gateway, NAS, and PVE. Its execution and restricted access design must be reviewed and verified before use. PVE changes remain subject to the applicable operator boundary.

## Planned layout

The intended structure includes `inventories/`, `playbooks/`, `roles/`, `scripts/`, `recovery/`, and `tests/`, along with Ansible configuration and dependency files. These paths are plans, not claims that the files exist.

## Boundaries

Rotom Support owns Rotom's operational and recovery guidance. Rotom Compose holds reviewed non-secret Rotom deployment configuration. HIA does not authorize changes to either repository or to infrastructure. Follow each target's governing instructions, preserve existing data and recovery paths, and never commit credentials or other secrets.

Semaphore UI is a proposed execution interface; its deployment, public access, runner identity, host access, and backup and recovery are not established by this repository. See [AGENTS.md](AGENTS.md) for working safeguards.
