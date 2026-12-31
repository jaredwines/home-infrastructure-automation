#!/usr/bin/env python3
"""Install one verified HIC staging bundle. Draft only; never run on live paths."""

from __future__ import annotations

import argparse
import base64
import fcntl
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


SOURCE_ROOT = Path("/srv/rotom/hic-source")
STAGE_ROOT = Path("/srv/rotom/appdata/platform/ansible/hic-stage")
DEST_ROOT = Path("/srv/rotom/stacks")
MANIFEST_PATH = Path("/usr/local/lib/hic-compose-deploy/compose-deployment-manifest.json")
LOCK_PATH = Path("/run/lock/hic-compose-deploy.lock")
STATE_ROOT = Path("/srv/rotom/appdata/platform/ansible/hic-transactions")
DESTINATION_PREFIX = "/srv/rotom/stacks/"
CANONICAL_ORIGINS = {
    "https://github.com/jaredwines/home-infrastructure-compose",
    "https://github.com/jaredwines/home-infrastructure-compose.git",
}


class DeploymentError(RuntimeError):
    pass


def _parts(path: str) -> list[str]:
    if not path.startswith("/"):
        raise DeploymentError(f"Expected absolute path: {path}")
    parts = [part for part in path.split("/") if part]
    if any(part in {".", ".."} for part in parts):
        raise DeploymentError(f"Path traversal rejected: {path}")
    return parts


def _open_dir(path: Path) -> int:
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in _parts(str(path)):
            next_fd = os.open(
                part,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                dir_fd=fd,
            )
            os.close(fd)
            fd = next_fd
        return fd
    except Exception:
        os.close(fd)
        raise


def _open_relative(root_fd: int, relative: str, flags: int = os.O_RDONLY) -> int:
    parts = relative.split("/")
    if not parts or any(p in {"", ".", ".."} for p in parts):
        raise DeploymentError(f"Unsafe relative path: {relative}")
    current = os.dup(root_fd)
    try:
        for part in parts[:-1]:
            nxt = os.open(
                part,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                dir_fd=current,
            )
            os.close(current)
            current = nxt
        return os.open(parts[-1], flags | os.O_NOFOLLOW, dir_fd=current)
    finally:
        os.close(current)


def _read_fd(fd: int) -> bytes:
    chunks = []
    while True:
        chunk = os.read(fd, 1024 * 1024)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)


def _read_rel(root_fd: int, relative: str) -> tuple[bytes, os.stat_result, dict[str, bytes]]:
    fd = _open_relative(root_fd, relative)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise DeploymentError(f"Not a regular file: {relative}")
        attrs = {name: os.getxattr(fd, name) for name in os.listxattr(fd)}
        return _read_fd(fd), info, attrs
    finally:
        os.close(fd)


def _safe_parent(root_fd: int, relative: str) -> tuple[int, str]:
    parts = relative.split("/")
    if len(parts) < 2 or any(p in {"", ".", ".."} for p in parts):
        raise DeploymentError(f"Unsafe destination path: {relative}")
    current = os.dup(root_fd)
    try:
        for part in parts[:-1]:
            nxt = os.open(
                part,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                dir_fd=current,
            )
            os.close(current)
            current = nxt
        return current, parts[-1]
    except Exception:
        os.close(current)
        raise


def _atomic_write(
    parent_fd: int,
    name: str,
    data: bytes,
    uid: int,
    gid: int,
    mode: int,
    xattrs: dict[str, bytes] | None = None,
) -> None:
    temp_name = f".{name}.hic-tmp-{os.getpid()}-{os.urandom(6).hex()}"
    fd = os.open(
        temp_name,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        0o600,
        dir_fd=parent_fd,
    )
    try:
        os.fchown(fd, uid, gid)
        os.fchmod(fd, mode)
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            view = view[written:]
        for attr_name, attr_value in (xattrs or {}).items():
            os.setxattr(fd, attr_name, attr_value)
        os.fsync(fd)
    except Exception:
        os.close(fd)
        try:
            os.unlink(temp_name, dir_fd=parent_fd)
        except FileNotFoundError:
            pass
        raise
    else:
        os.close(fd)
    os.replace(temp_name, name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
    os.fsync(parent_fd)


@dataclass
class Change:
    relative: str
    old_data: bytes
    old_stat: os.stat_result
    new_data: bytes
    old_xattrs: dict[str, bytes]


class Installer:
    def __init__(
        self,
        source_root: Path,
        stage_root: Path,
        dest_root: Path,
        manifest_path: Path,
        validator: Callable[[Path], None] | None = None,
        check_git: bool = True,
        state_root: Path = STATE_ROOT,
    ):
        self.source_root = source_root
        self.stage_root = stage_root
        self.dest_root = dest_root
        self.manifest_path = manifest_path
        self.validator = validator or self._validate_compose
        self.check_git = check_git
        self.state_root = state_root

    @staticmethod
    def _ensure_directory(path: Path) -> int:
        fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
        try:
            for part in _parts(str(path)):
                try:
                    next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                except FileNotFoundError:
                    os.mkdir(part, 0o700, dir_fd=fd)
                    next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                os.close(fd)
                fd = next_fd
            state_info = os.fstat(fd)
            if state_info.st_uid != os.geteuid() or stat.S_IMODE(state_info.st_mode) & 0o022:
                raise DeploymentError("Transaction directory must be owned by the installer and not group/other writable")
            return fd
        except Exception:
            os.close(fd)
            raise

    def _write_transaction(self, changes: list[Change], revision: str, unit: str) -> str:
        state_fd = self._ensure_directory(self.state_root)
        transaction_id = f"{unit.replace('/', '_')}-{revision}-{uuid.uuid4().hex}"
        try:
            os.mkdir(transaction_id, 0o700, dir_fd=state_fd)
            transaction_fd = os.open(transaction_id, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=state_fd)
            try:
                records = []
                for index, change in enumerate(changes):
                    backup_name = f"prior-{index:02d}.bin"
                    backup_fd = os.open(
                        backup_name,
                        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                        0o600,
                        dir_fd=transaction_fd,
                    )
                    try:
                        view = memoryview(change.old_data)
                        while view:
                            written = os.write(backup_fd, view)
                            view = view[written:]
                        os.fsync(backup_fd)
                    finally:
                        os.close(backup_fd)
                    records.append({
                        "relative": change.relative,
                        "backup": backup_name,
                        "uid": change.old_stat.st_uid,
                        "gid": change.old_stat.st_gid,
                        "mode": stat.S_IMODE(change.old_stat.st_mode),
                        "xattrs": {
                            name: base64.b64encode(value).decode("ascii")
                            for name, value in change.old_xattrs.items()
                        },
                        "prior_sha256": hashlib.sha256(change.old_data).hexdigest(),
                        "installed_sha256": hashlib.sha256(change.new_data).hexdigest(),
                    })
                metadata = json.dumps({"revision": revision, "unit": unit, "files": records}).encode()
                metadata_fd = os.open(
                    "transaction.json",
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                    0o600,
                    dir_fd=transaction_fd,
                )
                try:
                    view = memoryview(metadata)
                    while view:
                        written = os.write(metadata_fd, view)
                        view = view[written:]
                    os.fsync(metadata_fd)
                finally:
                    os.close(metadata_fd)
                os.fsync(transaction_fd)
            finally:
                os.close(transaction_fd)
            os.fsync(state_fd)
            return transaction_id
        finally:
            os.close(state_fd)

    def rollback(self, transaction_id: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9._-]+-[0-9a-f]{40}-[0-9a-f]{32}", transaction_id):
            raise DeploymentError("Transaction identifier is malformed")
        state_fd = _open_dir(self.state_root)
        transaction_fd = os.open(transaction_id, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=state_fd)
        dest_fd = _open_dir(self.dest_root)
        try:
            metadata = json.loads(_read_rel(transaction_fd, "transaction.json")[0])
            restore = []
            for record in metadata["files"]:
                old_data, _, _ = _read_rel(transaction_fd, record["backup"])
                old_xattrs = {
                    name: base64.b64decode(value, validate=True)
                    for name, value in record.get("xattrs", {}).items()
                }
                parent_fd, name = _safe_parent(dest_fd, record["relative"])
                try:
                    current_fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent_fd)
                    try:
                        current_info = os.fstat(current_fd)
                        current_data = _read_fd(current_fd)
                        current_xattrs = {attr: os.getxattr(current_fd, attr) for attr in os.listxattr(current_fd)}
                    finally:
                        os.close(current_fd)
                    current_sha = hashlib.sha256(current_data).hexdigest()
                    metadata_matches = (
                        current_info.st_uid == int(record["uid"])
                        and current_info.st_gid == int(record["gid"])
                        and stat.S_IMODE(current_info.st_mode) == int(record["mode"])
                        and {
                            name: base64.b64encode(value).decode("ascii")
                            for name, value in current_xattrs.items()
                        } == record.get("xattrs", {})
                    )
                    if current_sha == record["prior_sha256"] and metadata_matches:
                        continue
                    if current_sha != record["installed_sha256"] or not metadata_matches:
                        raise DeploymentError(
                            f"Rollback stopped because destination changed after installation: {record['relative']}"
                        )
                    restore.append((record, old_data, old_xattrs, current_info))
                finally:
                    os.close(parent_fd)
            for record, old_data, old_xattrs, expected_info in reversed(restore):
                parent_fd, name = _safe_parent(dest_fd, record["relative"])
                try:
                    current = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
                    if (current.st_dev, current.st_ino, current.st_mtime_ns) != (
                        expected_info.st_dev, expected_info.st_ino, expected_info.st_mtime_ns
                    ):
                        raise DeploymentError(
                            f"Rollback stopped because destination changed during recovery: {record['relative']}"
                        )
                    _atomic_write(
                        parent_fd, name, old_data, int(record["uid"]), int(record["gid"]),
                        int(record["mode"]), old_xattrs,
                    )
                finally:
                    os.close(parent_fd)
            compose_file = next((f["relative"] for f in metadata["files"] if f["relative"].endswith("/compose.yaml")), None)
            if compose_file:
                self.validator(self.dest_root / compose_file)
        finally:
            os.close(dest_fd)
            os.close(transaction_fd)
            os.close(state_fd)

    def _git(self, *args: str) -> str:
        result = subprocess.run(
            ["git", "-c", f"safe.directory={self.source_root}", "-C", str(self.source_root), *args],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.stdout.strip()

    def _verify_checkout(self, revision: str) -> None:
        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise DeploymentError("Bundle revision is not a full lowercase Git commit")
        if self.check_git:
            if self._git("rev-parse", "HEAD") != revision:
                raise DeploymentError("HIC checkout HEAD does not match the staged revision")
            if self._git("remote", "get-url", "origin").rstrip("/") not in CANONICAL_ORIGINS:
                raise DeploymentError("HIC checkout origin is not the canonical repository")
            if self._git("status", "--porcelain=v1", "--untracked-files=all"):
                raise DeploymentError("HIC checkout contains tracked or untracked changes")

    def _load_bundle(self, bundle_relative: str) -> tuple[dict, list[dict], str]:
        stage_fd = _open_dir(self.stage_root)
        try:
            manifest_bytes, _, _ = _read_rel(stage_fd, f"{bundle_relative}/manifest.json")
            bundle = json.loads(manifest_bytes)
            revision = bundle.get("declared_hic_source_revision", "")
            self._verify_checkout(revision)
            reference = json.loads(self.manifest_path.read_text(encoding="utf-8"))[
                "compose_deployment_map"
            ]
            if bundle.get("mapping_source") != reference.get("mapping_source"):
                raise DeploymentError("Bundle mapping revision does not match the installed allowlist")
            unit = bundle.get("unit")
            entries = [e for e in reference["entries"] if e["unit"] == unit]
            files = bundle.get("files")
            if not entries or not isinstance(files, list) or len(files) != len(entries):
                raise DeploymentError("Bundle does not contain exactly one complete allowlisted unit")
            by_source = {item.get("source"): item for item in files if isinstance(item, dict)}
            if len(by_source) != len(files):
                raise DeploymentError("Bundle contains duplicate or malformed file records")
            for entry in entries:
                record = by_source.get(entry["source"])
                if not record or any(record.get(k) != entry[k] for k in ("unit", "source", "destination")):
                    raise DeploymentError("Bundle path does not match the installed allowlist")
                if not re.fullmatch(r"[0-9a-f]{64}", str(record.get("sha256", ""))):
                    raise DeploymentError("Bundle contains an invalid SHA-256 checksum")
            return bundle, entries, bundle_relative
        finally:
            os.close(stage_fd)

    def _validated_changes(self, bundle_relative: str, entries: list[dict]) -> list[Change]:
        source_fd = _open_dir(self.source_root)
        stage_fd = _open_dir(self.stage_root)
        dest_fd = _open_dir(self.dest_root)
        changes = []
        try:
            bundle = json.loads(_read_rel(stage_fd, f"{bundle_relative}/manifest.json")[0])
            records = {item["source"]: item for item in bundle["files"]}
            for entry in entries:
                source_data, _, _ = _read_rel(source_fd, entry["source"])
                staged_data, _, _ = _read_rel(stage_fd, f"{bundle_relative}/files/{entry['source']}")
                digest = hashlib.sha256(source_data).hexdigest()
                if digest != records[entry["source"]]["sha256"] or staged_data != source_data:
                    raise DeploymentError(f"Source, bundle, and checksum differ: {entry['source']}")
                if not entry["destination"].startswith(DESTINATION_PREFIX):
                    raise DeploymentError("Allowlist destination is outside Rotom stacks")
                relative = entry["destination"][len(DESTINATION_PREFIX):]
                parent_fd, name = _safe_parent(dest_fd, relative)
                try:
                    info = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
                    if not stat.S_ISREG(info.st_mode):
                        raise DeploymentError(f"Destination is not a regular file: {entry['destination']}")
                    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent_fd)
                    try:
                        old_data = _read_fd(fd)
                        old_xattrs = {attr: os.getxattr(fd, attr) for attr in os.listxattr(fd)}
                    finally:
                        os.close(fd)
                finally:
                    os.close(parent_fd)
                changes.append(Change(relative, old_data, info, staged_data, old_xattrs))
            return changes
        finally:
            os.close(source_fd)
            os.close(stage_fd)
            os.close(dest_fd)

    def _validate_compose(self, compose_path: Path) -> None:
        result = subprocess.run(
            ["docker", "compose", "-f", str(compose_path), "config", "-q"],
            cwd=compose_path.parent,
            capture_output=True,
            text=True,
        )
        if result.returncode:
            raise DeploymentError("docker compose config -q failed for the selected unit")

    def install(self, bundle_relative: str) -> None:
        bundle, entries, bundle_relative = self._load_bundle(bundle_relative)
        changes = self._validated_changes(bundle_relative, entries)
        transaction_id = self._write_transaction(
            changes, bundle["declared_hic_source_revision"], bundle["unit"]
        )
        compose_entry = next((e for e in entries if e["source"].endswith("/compose.yaml")), None)
        dest_fd = _open_dir(self.dest_root)
        applied: list[Change] = []
        try:
            for change in changes:
                parent_fd, name = _safe_parent(dest_fd, change.relative)
                try:
                    current = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
                    if (current.st_dev, current.st_ino, current.st_mtime_ns) != (
                        change.old_stat.st_dev,
                        change.old_stat.st_ino,
                        change.old_stat.st_mtime_ns,
                    ):
                        raise DeploymentError(f"Destination changed during preflight: {change.relative}")
                    applied.append(change)
                    _atomic_write(
                        parent_fd,
                        name,
                        change.new_data,
                        change.old_stat.st_uid,
                        change.old_stat.st_gid,
                        stat.S_IMODE(change.old_stat.st_mode),
                        change.old_xattrs,
                    )
                finally:
                    os.close(parent_fd)
            if compose_entry:
                relative = compose_entry["destination"][len(DESTINATION_PREFIX):]
                self.validator(self.dest_root / relative)
        except Exception as install_error:
            rollback_errors = []
            for change in reversed(applied):
                try:
                    parent_fd, name = _safe_parent(dest_fd, change.relative)
                    try:
                        _atomic_write(
                            parent_fd,
                            name,
                            change.old_data,
                            change.old_stat.st_uid,
                            change.old_stat.st_gid,
                            stat.S_IMODE(change.old_stat.st_mode),
                            change.old_xattrs,
                        )
                    finally:
                        os.close(parent_fd)
                except Exception as rollback_error:
                    rollback_errors.append(str(rollback_error))
            if rollback_errors:
                raise DeploymentError(
                    f"Install failed ({install_error}); rollback also failed ({'; '.join(rollback_errors)})"
                ) from install_error
            if compose_entry:
                relative = compose_entry["destination"][len(DESTINATION_PREFIX):]
                try:
                    self.validator(self.dest_root / relative)
                except Exception as rollback_validation_error:
                    raise DeploymentError(
                        f"Prior files were restored, but rollback Compose validation failed: {rollback_validation_error}"
                    ) from install_error
            raise DeploymentError(
                f"Install failed; prior files were restored; recovery snapshot {transaction_id} was retained: {install_error}"
            ) from install_error
        finally:
            os.close(dest_fd)
        print(f"Recovery snapshot retained as transaction {transaction_id}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    install_parser = subparsers.add_parser("install", help="install one verified staged HIC unit")
    install_parser.add_argument("unit", help="one exact HIC unit, for example platform/homepage")
    install_parser.add_argument("revision", help="full HIC commit ID recorded by the staging playbook")
    rollback_parser = subparsers.add_parser("rollback", help="restore one retained transaction snapshot")
    rollback_parser.add_argument("transaction_id")
    args = parser.parse_args()
    if os.geteuid() != 0:
        print("Run through the existing password-prompted sudo policy.", file=sys.stderr)
        return 2
    if args.action == "install" and (
        not re.fullmatch(r"[a-z-]+/[A-Za-z0-9._-]+", args.unit)
        or not re.fullmatch(r"[0-9a-f]{40}", args.revision)
    ):
        print("Supply one well-formed unit name and a full lowercase HIC commit ID.", file=sys.stderr)
        return 2
    try:
        lock_fd = os.open(LOCK_PATH, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            installer = Installer(SOURCE_ROOT, STAGE_ROOT, DEST_ROOT, MANIFEST_PATH)
            if args.action == "install":
                installer.install(f"{args.unit.replace('/', '_')}/{args.revision}")
            else:
                installer.rollback(args.transaction_id)
        finally:
            os.close(lock_fd)
    except Exception as exc:
        print(f"HIC installation stopped: {exc}", file=sys.stderr)
        return 1
    if args.action == "install":
        print("Selected HIC configuration installed and Compose-validated; no container lifecycle action was run.")
    else:
        print("Selected HIC transaction restored and Compose-validated; no container lifecycle action was run.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
