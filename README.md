# Home Infrastructure Automation

HIA is the Ansible project for Gateway, NAS, and PVE. Rotom runs the Ansible CLI from the pinned `ghcr.io/ansible-community/community-ee-minimal` container defined in Home Infrastructure Compose (HIC), the renamed Rotom Compose repository. Ansible is not installed on the Rotom host. Semaphore UI is a separate pinned container in that same Compose definition and provides the optional web interface. Neither container uses a Dockerfile or Builder, and neither has a Docker socket.

## Repository structure

```text
home-infrastructure-automation/
├── README.md
├── AGENTS.md
├── ansible.cfg
├── requirements.yml
├── requirements.txt
├── .ansible-lint
├── .gitignore
├── inventories/
│   ├── production.yml
│   ├── recovery.yml
│   └── testing.yml
├── playbooks/
│   ├── collect-system-information.yml
│   ├── recover-infrastructure.yml
│   ├── deploy-compose.yml
│   ├── rotom/
│   ├── pve/
│   ├── gateway/
│   ├── nas/
│   └── steam-deck/
├── roles/
│   ├── common/
│   ├── compose_deployment/
│   ├── rotom/
│   ├── pve/
│   ├── gateway/
│   ├── nas/
│   └── steam_deck/
├── scripts/
├── recovery/
└── tests/
```

## Design model

HIA separates target selection, operation coordination, and reusable implementation:

| Area | Planned responsibility |
| --- | --- |
| `inventories/` | Select managed devices for production, recovery, or isolated testing. |
| `playbooks/` | Define and coordinate operations. Device-specific directories hold operations applicable to those devices. `recover-infrastructure.yml` coordinates recovery; `deploy-compose.yml` is intended to deploy Compose configurations from [Home Infrastructure Compose (HIC)](https://github.com/jaredwines/home-infrastructure-compose). |
| `roles/` | Implement reusable tasks: shared checks in `common/`, Compose distribution in `compose_deployment/`, and device-specific configuration or recovery in the corresponding role. |
| `scripts/` | Hold supporting Python and shell tools. |
| `recovery/` | Hold independent disaster-recovery resources and packaging tools. |
| `tests/` | Verify automation behavior and safety. |

The workflow is: inventory selects where to act, a playbook selects what operation to perform, roles provide how it is performed, and the target receives only the authorized changes. Root files provide the project overview and usage (`README.md`), assistant guidance (`AGENTS.md`), Ansible settings (`ansible.cfg`), Ansible and Python dependencies (`requirements.yml` and `requirements.txt`), lint rules (`.ansible-lint`), and sensitive/generated-file exclusions (`.gitignore`).

This is the planned modular design; directory presence does not mean a capability is implemented or verified. Empty directories are tracked with `.gitkeep` markers. `inventories/recovery.yml` intentionally has no targets, and testing inventory hostnames remain under `.invalid`. HIC (GitHub repository ID `1427692148`) is now the renamed former Rotom Compose repository and contains Rotom's reviewed Compose definitions. The planned multi-host `hosts/` layout and HIA deployment mapping are not implemented. The recovery and Compose deployment entry points remain fail-closed, so no live Compose deployment integration is active. A separate `playbooks/rotom/stage-compose-bundle.yml` and its JSON manifest define a draft-only staging proposal: it can prepare one manifest-mapped Rotom unit as a checksummed review bundle only when future `/work/hic` and `/work/stage` mounts exist. This source-level playbook writes only under `/work/stage`; current CLI and Semaphore services have neither mount, the playbook is not mounted in the CLI container, and it is not exposed through Semaphore. It does not write `/srv/rotom/stacks`, validate or activate a container, or independently verify its declared HIC revision. A host-side installation helper and live deployment remain unimplemented. Standard-library tests cover the exact 27-file source-to-destination allowlist. The active production target set remains Gateway, NAS, and PVE. Rotom and Steam Deck paths are organizational placeholders; Steam Deck access and execution remain governed by Steam Deck Support and require separate authorization.

The container runs as the non-root Rotom host identity `ansible` (`1100:1100`). On each remote target, the dedicated `ansible` account uses `/bin/sh` and has no sudo grant. The Gateway and NAS keys use OpenSSH's `restrict` option; the existing PVE key policy remains unchanged. The accounts and key-only connections were verified on 2026-12-29. Gateway reported Debian 13.7; NAS and PVE reported Debian 13.8. The NAS SSH user allowlist now includes the new `ansible` group; its separate `root`/`unifi-drive-ssh` policy and restricted rsync command remain unchanged. UniFi reboot and firmware-update persistence are unverified.

`ansible.cfg` requires strict host-key checking, uses `/work/production.yml`, and disables SSH TTY requests so Ansible works with the Gateway and NAS keys' `restrict` option. Rotom mounts this configuration, the production inventory, and the selected playbook read-only. SSH keys and trusted host records stay outside Git in protected Rotom paths and are mounted read-only into the on-demand container. The production inventory contains only the `ansible-*` aliases; actual addresses and host-key records remain on Rotom.

The current playbook gathers a minimal set of system facts, uptime, and root-filesystem capacity on exactly one selected host per run. It uses read-only commands, does not use `become`, and does not modify system configuration. Ansible still creates temporary module files under the target account while running and removes them afterward. On 2026-12-29, the expanded PVE, Gateway, and NAS runs each reported six successful tasks, zero changes, and no unreachable or failed hosts; their temporary module directories were empty after the runs.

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

## Semaphore UI

Semaphore UI v2.20.26 bundles Ansible Core 2.20.12. The existing CLI image runs Ansible Core 2.22.1. Semaphore is an additional way to start the existing information check; it does not replace the CLI commands above. It uses the same public HIA repository, production inventory, `ansible.cfg`, target accounts, and one-playbook scope. Verify both runtimes when changing Ansible-dependent content.

The project has three manual templates: Gateway, NAS, and PVE. Each template selects only `playbooks/collect-system-information.yml`, uses the production inventory, and includes a fixed `--limit` argument for its one target. The UI does not prompt for a branch, inventory, limit, or extra arguments, and template arguments cannot be overridden at task launch. Automatic repository polling, schedules, webhooks, and other applications are not configured. The server administrator can still edit templates and run different repository code; an authenticated task runner can run the saved templates. Keep access to the administrator account limited to the authorized operator.

Semaphore runs Ansible inside its own container as the non-root Rotom `ansible` identity. Each target continues to use its existing dedicated `ansible` account without sudo. Gateway and NAS keys retain `restrict`; PVE key policy is unchanged. The service mounts the existing per-target keys and trusted-host records read-only, and its SSH config selects the matching key for each alias. A task can read all credentials available to the Semaphore service and reach networks available to its container, so only reviewed HIA code should be run there. The public HTTPS route is a Rotom deployment detail documented in RS; do not infer that a route or login is active from this repository description.

## Current limits

There is no automatic schedule, broad maintenance playbook, or sudo-enabled Ansible target account. Additional playbooks, target accounts, become privileges, task prompts, schedules, webhooks, or execution integrations require a separately reviewed design and authorization. Gateway and NAS account behavior may be affected by UniFi appliance updates; recheck their current account and SSH policy after updates before relying on them.
