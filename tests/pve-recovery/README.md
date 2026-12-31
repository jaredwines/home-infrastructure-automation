# PVE recovery synthetic tests

These tests exercise the dormant source mirror in `recovery/pve-recovery/`. They use temporary directories, synthetic key material, fake commands, and fixture documents. They do not access production credentials or sources and do not rehearse recovery hardware.

Run from the HIA repository root:

```bash
for test in tests/pve-recovery/test-*.py; do
  python3 "$test"
done
```

A pass covers only the behavior represented by the synthetic fixtures. It does not verify the live RS release, the recovery USB, a real NAS or Bitwarden session, or fresh PVE hardware.
