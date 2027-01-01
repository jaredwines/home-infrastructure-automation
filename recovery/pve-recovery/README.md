# PVE recovery source mirror

This directory stages the PVE recovery implementation based on Rotom Support (RS) commit `383206014d30f65c27d73e668dc1061bf2973182`. It provides a reviewable first migration step for the HIA recovery tree.

This is a dormant source mirror. The legacy online recovery launcher, source verifier, USB builder, and operator release refer to the former RS release layout and handouts; they are not a verified current recovery capability. Do not run these tools from this HIA copy, build a recovery bundle, start a recovery, or update recovery media from it.

The recovery entry point in `playbooks/recover-infrastructure.yml` remains fail-closed and the recovery inventory remains empty. The existing RS release and recovery USB are unchanged. Recovery instructions and human-facing recovery procedures belong in HIS; this source mirror does not establish a new operator workflow.

Before HIA can become the recovery source, migrate the release boundary and HIS-owned operator documents together. Review the source pin, archive layout, launcher URL and checksum, bootstrap inputs, package pins, test fixtures, and offline media process. Validate the full flow in isolated recovery hardware before changing production recovery references or media.

See `../../tests/pve-recovery/` for synthetic tests. Those tests use synthetic credentials and source documents; passing them does not establish real online recovery, USB recovery, or fresh-hardware readiness.


## Status after RS deprecation

This staged source remains an unverified historical baseline, not a current recovery capability. The owner intends to use it as input for future HIA Ansible recovery playbooks. PVE verification and rehearsal are not required to retire RS. The Ansible recovery entry point remains fail-closed until separately designed and implemented; preserve any boot or installation media needed to bring PVE within reach of the independent control node.

The [PVE and Rotom recovery automation design candidate](../pve-ansible-recovery-design.md) describes proposed boundaries and open decisions. It is non-operational and has not been verified as a recovery procedure.
