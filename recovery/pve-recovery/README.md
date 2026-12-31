# PVE recovery candidate

This is a candidate migration of the PVE recovery implementation into HIA's `recovery/pve-recovery/` tree. The implementation baseline is RS commit `383206014d30f65c27d73e668dc1061bf2973182`; the current RS release and operator procedure remain authoritative until the migration gates pass.

The proposed release layout separates owners: HIA supplies the recovery code and its source archive; HIS supplies the operator guide, checklist, online command, and disaster-recovery procedure. HIS's current handouts remain staged RS procedures and have not yet been rewritten and reviewed for this HIA release workflow. The USB builder requires clean, current `main` checkouts from both repositories and records both commit IDs and archive checksums in `SOURCE-MANIFEST.txt`.

Before it can create a bundle, the USB builder also requires HIS `ONLINE-COMMAND.txt` to exactly match the command rendered for the verified HIA launcher commit and SHA-256. The current RS-pinned command intentionally does not pass this check.

`RELEASE-STATUS.txt` is deliberately `candidate — unreleased`. The online launcher stops before network access, source verification refuses the candidate, and the USB builder refuses to create media. Do not run recovery or build a recovery bundle from this branch.

HIA's recovery playbook remains fail-closed and the recovery inventory remains empty. Synthetic tests verify candidate code behavior only; they do not establish a usable release, verified media, real online handoff, or fresh-hardware readiness.
