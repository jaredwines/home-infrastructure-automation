# PVE recovery candidate

This is a candidate migration of the PVE recovery implementation into HIA's `recovery/pve-recovery/` tree. The implementation baseline is RS commit `383206014d30f65c27d73e668dc1061bf2973182`; the current RS release and operator procedure remain authoritative until the migration gates pass.

The proposed release layout separates owners: HIA supplies the recovery code and its source archive; HIS supplies the operator guide, checklist, online command, and disaster-recovery procedure. HIS's current handouts remain staged RS procedures and have not yet been rewritten and reviewed for this HIA release workflow. The USB builder requires clean, current `main` checkouts from both repositories and records both commit IDs and archive checksums in `SOURCE-MANIFEST.txt`.

Before it can create a bundle, the USB builder also requires HIS `ONLINE-COMMAND.txt` to exactly match the command rendered for the verified HIA launcher commit and SHA-256. The current RS-pinned command intentionally does not pass this check.

`RELEASE-STATUS.txt` remains `candidate — unreleased`. The online launcher stops before network access, source verification refuses the candidate, and the normal USB-builder mode refuses to create media. A separate pre-release rehearsal mode accepts only explicit clean HIA and HIS `codex/*` branches that match their upstreams and published GitHub refs. It creates `pve-recovery-rehearsal/`, writes an `UNRELEASED CANDIDATE — ISOLATED REHEARSAL ONLY` marker before any recovery inputs, and requires typing `REHEARSE`; the production mode and `pve-recovery/` target remain unchanged. The marked media still contains real recovery credentials and must only be used under a separately reviewed and authorized HIS rehearsal procedure on a verified non-production replacement target. The mode does not make the online command usable and does not transfer recovery authority.

The source command is:

```bash
python3 recovery/pve-recovery/build-usb-bundle.py --rehearsal-only \
    /media/EXACT-USB-MOUNT /path/to/HIS-CANDIDATE-CHECKOUT \
    codex/retire-rs-recovery-hia codex/retire-rs-recovery-his
```

Both checkouts must be clean, on the named `codex/*` branches, track the matching `origin` branches, and exactly match the corresponding published refs. HIS `ONLINE-COMMAND.txt` must pin the verified HIA candidate launcher commit and SHA-256. Use the command only after a separately reviewed rehearsal procedure defines the exact hardware, isolation, backup-source, activation, and cleanup boundaries. Do not use rehearsal media for production recovery.

HIA's recovery playbook remains fail-closed and the recovery inventory remains empty. Synthetic tests verify candidate code behavior only; they do not establish a usable release, verified media, real online handoff, or fresh-hardware readiness.

This script-backed migration is the planned interim successor to the current RS recovery materials, subject to its release gates. The owner's longer-term direction is to add HIA Ansible recovery playbooks. That work is not implemented by this candidate. The Ansible design must remain runnable from an independent control node if Rotom and PVE are both unavailable, and must identify any PVE installation or first-boot steps that still need separate boot media. Keep RS as the current recovery reference until this candidate passes its gates; afterward, retain the verified HIA path until Ansible passes equivalent isolated fresh-hardware validation and is accepted.
