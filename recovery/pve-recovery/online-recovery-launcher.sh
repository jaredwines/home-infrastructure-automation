#!/usr/bin/env bash
set -euo pipefail
umask 077

test "$(id -u)" -eq 0 || { echo "Run at the fresh PVE root console" >&2; exit 1; }

release='UNRELEASED'
archive_sha='UNRELEASED'
if [[ ! $release =~ ^[0-9a-f]{40}$ || ! $archive_sha =~ ^[0-9a-f]{64}$ ]]; then
    echo "HIA recovery candidate is not released; follow the current RS procedure." >&2
    exit 1
fi
work=$(mktemp -d "${TMPDIR:-/tmp}/pve-online-source.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT

curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' \
    --output "$work/source.tar.gz" \
    "https://github.com/jaredwines/home-infrastructure-automation/archive/${release}.tar.gz"
printf '%s  %s\n' "$archive_sha" "$work/source.tar.gz" |
    sha256sum --check --status || { echo "Source checksum mismatch" >&2; exit 1; }
mkdir -m 700 "$work/source"
tar -xzf "$work/source.tar.gz" --strip-components=1 -C "$work/source"
python3 "$work/source/recovery/pve-recovery/setup-online-recovery.py" \
    "$work/source.tar.gz" "$archive_sha"
