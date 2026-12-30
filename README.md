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

This remains the planned modular design; directory presence does not imply an active capability. HIC PR #1 proposes the host-separated source layout, reconciled with current `main` through draft head `9dff7fc7cf0a99c20effce9d17cb214e5e5107f9`. HIA PR #3 proposes stage-only bundling and its allowlist now contains 28 exact files, including the current Caddy JSON. The stage playbook needs read-only `/work/hic` and writable `/work/stage` mounts, which remain absent from persistent CLI and Semaphore services. The host source checkout, stage root, root-owned allowlist, and installer have been provisioned and used in a one-unit Homebridge install-and-rollback trial recorded in RS. The source checkout remains pinned to the earlier HIC trial head `5fe06b4250e09b0c029953b570f99da1c3f8d29b`, and the installed host allowlist remains at the earlier 27-file mapping; neither has been advanced to the reconciled draft. The installer verifies HIC origin, commit, checkout cleanliness, exact mapping, bundle hashes, path containment, and regular-file destinations; it preserves numeric owner/group/mode and extended attributes/ACLs, uses atomic replacement, validates Compose, and retains recovery snapshots for explicit rollback. The pinned Ansible image lacks Git and Docker, so host-side verification and installation remain separate from staging. Keep the new map and persistent mounts disabled until their exact revision, mapping, mount, validation, snapshot, and rollback inputs are reviewed. Deployment and recovery entry points remain fail-closed; Steam Deck remains governed by Steam Deck Support.

The container runs as the non-root Rotom host identity `ansible` (`1100:1100`). On each remote target, the dedicated `ansible` account uses `/bin/sh` and has no sudo grant. The Gateway, NAS, and PVE Ansible keys use OpenSSH's `restrict` option; PVE's host-wide SSH policy remains unchanged. The accounts and key-only connections were verified on 2026-12-29; the PVE Ansible key restriction was verified on 2026-12-30. Gateway reported Debian 13.7; NAS and PVE reported Debian 13.8. The NAS SSH user allowlist now includes the new `ansible` group; its separate `root`/`unifi-drive-ssh` policy and restricted rsync command remain unchanged. UniFi reboot and firmware-update persistence are unverified.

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

Semaphore runs Ansible inside its own container as the non-root Rotom `ansible` identity. Each target continues to use its existing dedicated `ansible` account without sudo. Gateway, NAS, and PVE Ansible keys retain OpenSSH `restrict`; PVE's host-wide SSH policy remains unchanged. The service mounts the existing per-target keys and trusted-host records read-only, and its SSH config selects the matching key for each alias. A task can read all credentials available to the Semaphore service and reach networks available to its container, so only reviewed HIA code should be run there. The public HTTPS route is a Rotom deployment detail documented in RS; do not infer that a route or login is active from this repository description.

## Current limits

There is no automatic schedule, broad maintenance playbook, or sudo-enabled Ansible target account. Additional playbooks, target accounts, become privileges, task prompts, schedules, webhooks, or execution integrations require a separately reviewed design and authorization. Gateway and NAS account behavior may be affected by UniFi appliance updates; recheck their current account and SSH policy after updates before relying on them.

## Draft HIC distribution and recovery proposal (not wired into persistent services)

The proposed workflow stages one unit with Ansible, then invokes the host helper. The helper is `scripts/hic_deploy.py`; its installed allowlist is `/usr/local/lib/hic-compose-deploy/compose-deployment-manifest.json`. The host source checkout is `/srv/rotom/hic-source`, and the host staging root is `/srv/rotom/appdata/platform/ansible/hic-stage`. These paths and the root-owned helper are provisioned on Rotom and documented in RS. The source checkout remains pinned to HIC PR #1 trial head `5fe06b4250e09b0c029953b570f99da1c3f8d29b`; the candidate allowlist in this draft maps 28 files from reconciled HIC PR #1 head `9dff7fc7cf0a99c20effce9d17cb214e5e5107f9`, including both Caddy Compose and Caddy JSON. The installed allowlist still reflects the earlier 27-file mapping. Current CLI and Semaphore services have no `/work/hic` or `/work/stage` mounts, so this proposal is not available through those persistent services.

The one-unit Homebridge install-and-rollback trial used an isolated one-off Ansible container with the source and stage binds; the source and live Compose bytes were already identical, and metadata was preserved. No other unit was installed. The trial and its scope are recorded in RS. Do not infer that the new 28-file map or Caddy JSON has been installed on Rotom.

Once the source checkout, installed allowlist, and selected draft revision are explicitly reconciled and the persistent mounts are separately reviewed, the intended sequence is: verify a clean HIC checkout at the selected commit on the host; mount its source read-only at `/work/hic` and the stage root read-write at `/work/stage`; run the stage playbook for one exact unit; invoke `sudo /usr/local/sbin/hic-compose-deploy install UNIT COMMIT`; inspect its result and retained transaction ID. The installer validates the selected Compose project with host `docker compose config -q` and never manages containers. If rollback is authorized, use `sudo /usr/local/sbin/hic-compose-deploy rollback TRANSACTION_ID`. Transaction snapshots are retained; cleanup has no automatic policy and needs separate review. These commands do not authorize a new install or persistent service change.

The candidate has synthetic tests for source identity and dirty state, allowlist and path checks, SHA-256 agreement, metadata and ACL preservation, interrupted and partial multi-file replacement, Compose validation failure, and rollback refusing a later destination change. Projects that require protected env files need validation in an authorized host context; never copy those files into the stage bundle.
