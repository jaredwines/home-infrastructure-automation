# PVE and Rotom Recovery Automation: Design Candidate

> **Design only — not an operating procedure or a working recovery capability.** This proposal has not been tested against PVE, Rotom, recovery media, or real backups. Do not use it to restore, configure, or activate a system. The HIA recovery playbook remains fail-closed and its recovery inventory remains empty. HIS owns operator procedures; no existing source, media, credential, or backup is removed by this proposal.

## Objective and source boundary

Design a future, independently controlled recovery path for a lost PVE host and its Rotom guest. HIS is the authority for applicable operating procedures; HIA would implement reviewed automation under those procedures. The [HIS PVE source archive](https://github.com/jaredwines/home-infrastructure-support/blob/9633077ecca9903521eb7ab297042ca5d23963ee/history/pve-recovery-source/README.md) is unverified historical input, not a current procedure. The [HIA source mirror](pve-recovery/README.md) is dormant and does not establish a release or an authorized workflow.

This candidate does not change the owner's decision that PVE recovery verification is not a condition for retiring RS. Any later claim that recovery works, or any activation of recovery automation, requires its own appropriate review and verification.

## Design constraints

- **Independent control:** Recovery must not depend on the failed Rotom VM. Identify and prepare an independently available operator-controlled machine, PVE installation or first-boot media, and a protected offline route to required documentation. Neither controller readiness nor media contents are established by this design.
- **Identity and authority:** A human performs the PVE operations that HIS reserves to Jared. Do not create accounts, change SSH policy, reuse personal credentials for AI, broaden privileges, or bypass host trust to make automation work. Existing HIA `ansible` target accounts have no sudo grant; their availability and privileges cannot be assumed on a replacement host. A separate reviewed design and authorization are required for any recovery access or privilege change.
- **Data preservation:** Treat backup repositories, VM archives, NAS data, credentials, existing recovery media, and live systems as critical. Select explicit sources and destinations; preserve originals and independent recovery paths. Backup changes and destructive actions follow HIS's existing approval and human-operator boundaries.
- **Source integrity:** A future HIA release must identify its exact implementation and HIS operator documentation, verify their integrity and provenance through an approved mechanism, and provide an independently available offline path. Do not assume that the dormant mirror, former launcher, USB bundle, or current media is current or usable.
- **Isolation:** Recover into a distinct, explicitly selected target without network or identity collisions. Do not connect restored workloads, schedule jobs, or affect surviving infrastructure until separately reviewed gates permit them.
- **Secrets:** Keep private keys, host-key material, passwords, vault contents, recovery secrets, and sensitive diagnostics out of source, logs, and shared records. Inventory only non-secret evidence and record unavailable inputs without guessing.

## Proposed phases and safe stops

These are design boundaries, not instructions to execute. Each phase needs a separately reviewed HIS procedure, exact inputs, permissions, expected outcomes, and safe-stop behavior before implementation.

| Phase | Intended responsibility | Stop if |
| --- | --- | --- |
| Incident and source selection | Human operator records scope, surviving components, exact authorized target, and available independent control and recovery inputs. | Target, ownership, backup source, recovery point, or authority is uncertain. |
| Replacement host and trust | Human operator prepares the replacement PVE environment and establishes a separately authorized, independently verified management path. | Installation media, target identity, host trust, or access is unavailable or unverified. |
| Read-only preflight | Future HIA code checks the selected target and explicitly supplied non-secret manifest without mutating systems or backup sources. | Any source, destination, capacity, version, identity, or isolation check fails. |
| Host and guest recovery | A reviewed operator procedure and narrowly scoped future automation restore only the authorized PVE and Rotom components into isolated destinations. | The exact target, recovery point, dependencies, restore authorization, or safe-stop path is unclear. |
| Review and eventual activation | Operator reviews recovered identities, configuration, storage, applications, and network isolation before any separately authorized activation. | Evidence is incomplete, a conflict exists, or activation might affect a surviving system. |
| Handoff | Record non-secret evidence, unverified items, and exact follow-up ownership; preserve independent recovery options. | Any claimed result lacks evidence. |

## Future implementation contract

1. Keep `inventories/recovery.yml` empty and `playbooks/recover-infrastructure.yml` fail-closed until an exact target, reviewed design, authorization model, and HIS procedure are established.
2. Define a versioned, non-secret recovery manifest and explicit target-selection interface. Reject missing or ambiguous selections, paths outside approved boundaries, changed identity, and unsupported versions. Never infer production targets or secrets from defaults.
3. Implement independently reviewable preflight and recovery components with bounded effects, dry-run or synthetic fixtures where meaningful, explicit checkpoints, and no automatic service activation, schedule changes, or cleanup of backups. Do not add a sudo-enabled account, new access route, or host policy as an implicit prerequisite.
4. Create the HIS operator guidance alongside the implementation. Preserve inputs, authorization, human handoffs, evidence, safe-stop paths, and old source provenance; do not replace existing media or recovery copies merely because a candidate exists.
5. Before representing the future implementation as usable, review its source and release process and complete the appropriate isolated tests and owner-authorized rehearsal. This future verification is deferred; no PVE recovery verification was performed for this design and it is not an RS-retirement prerequisite.

## Decisions still needed

- Which independent controller, network, first-boot method, and trusted connection will be available when Rotom is lost?
- Which PVE installation media and versions, replacement hardware, storage mappings, NAS exports, and recovery points are intended?
- Which actions must Jared execute, and what narrowly scoped automation or privileges, if any, will be explicitly authorized?
- How will HIS instructions, HIA implementation, dependencies, integrity evidence, and protected inputs be made independently available without relying on the failed systems?
- Which recovery scenario and activation boundaries will a later test cover, and who will approve it?

Until those decisions are resolved, the existing HIA fail-closed entry point is the only supported state. This document does not authorize provisioning, changes, or recovery.
