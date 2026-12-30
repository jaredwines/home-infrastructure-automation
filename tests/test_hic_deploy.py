import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import scripts.hic_deploy as hic_deploy
from scripts.hic_deploy import DeploymentError, Installer


REVISION = "d42f261232f4428edfceaa4472c61c5922b10668"
SOURCE = "hosts/rotom/platform/homepage/compose.yaml"
DESTINATION = "/srv/rotom/stacks/platform/homepage/compose.yaml"
UNIT = "platform/homepage"


class HicDeployTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source_root = self.root / "hic"
        self.stage_root = self.root / "stage"
        self.dest_root = self.root / "dest"
        self.state_root = self.root / "transactions"
        self.manifest_path = self.root / "allowlist.json"
        self.source_file = self.source_root / SOURCE
        self.destination_file = self.dest_root / "platform/homepage/compose.yaml"
        self.source_file.parent.mkdir(parents=True)
        self.destination_file.parent.mkdir(parents=True)
        self.stage_root.mkdir()
        self.source_bytes = b"services:\n  homepage:\n    image: example.invalid/homepage:test\n"
        self.old_bytes = b"services:\n  homepage:\n    image: example.invalid/homepage:old\n"
        self.source_file.write_bytes(self.source_bytes)
        self.destination_file.write_bytes(self.old_bytes)
        os.chmod(self.destination_file, 0o640)
        self.entry = {"unit": UNIT, "source": SOURCE, "destination": DESTINATION}
        self.mapping_source = {
            "repository": "jaredwines/home-infrastructure-compose",
            "commit": REVISION,
        }
        self.manifest_path.write_text(
            json.dumps({"compose_deployment_map": {
                "mapping_source": self.mapping_source,
                "entries": [self.entry],
            }}),
            encoding="utf-8",
        )
        self.bundle_relative = f"platform_homepage/{REVISION}"
        self.bundle_dir = self.stage_root / self.bundle_relative
        (self.bundle_dir / "files" / SOURCE).parent.mkdir(parents=True)
        (self.bundle_dir / "files" / SOURCE).write_bytes(self.source_bytes)
        record = self.entry | {"sha256": hashlib.sha256(self.source_bytes).hexdigest()}
        (self.bundle_dir / "manifest.json").write_text(json.dumps({
            "schema_version": 1,
            "mapping_source": self.mapping_source,
            "declared_hic_source_revision": REVISION,
            "unit": UNIT,
            "files": [record],
        }), encoding="utf-8")
        self.validator_calls = []
        self.installer = Installer(
            self.source_root,
            self.stage_root,
            self.dest_root,
            self.manifest_path,
            validator=lambda path: self.validator_calls.append(path),
            check_git=False,
            state_root=self.state_root,
        )

    def tearDown(self):
        self.temp.cleanup()

    def make_git_source(self, origin="https://github.com/jaredwines/home-infrastructure-compose.git"):
        subprocess.run(["git", "init", "-q", str(self.source_root)], check=True)
        subprocess.run(["git", "-C", str(self.source_root), "config", "user.name", "Synthetic Test"], check=True)
        subprocess.run(["git", "-C", str(self.source_root), "config", "user.email", "synthetic@example.invalid"], check=True)
        subprocess.run(["git", "-C", str(self.source_root), "remote", "add", "origin", origin], check=True)
        subprocess.run(["git", "-C", str(self.source_root), "add", SOURCE], check=True)
        subprocess.run(["git", "-C", str(self.source_root), "commit", "-qm", "synthetic source"], check=True)
        revision = subprocess.run(
            ["git", "-C", str(self.source_root), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        bundle = json.loads((self.bundle_dir / "manifest.json").read_text(encoding="utf-8"))
        bundle["declared_hic_source_revision"] = revision
        new_relative = f"platform_homepage/{revision}"
        new_dir = self.stage_root / new_relative
        new_dir.parent.mkdir(parents=True, exist_ok=True)
        self.bundle_dir.rename(new_dir)
        (new_dir / "manifest.json").write_text(json.dumps(bundle), encoding="utf-8")
        return revision, new_relative

    def test_install_changes_only_allowlisted_file_and_preserves_metadata(self):
        subprocess.run(["setfacl", "-m", "u:65534:r--", str(self.destination_file)], check=True)
        before = self.destination_file.stat()
        before_xattrs = {name: os.getxattr(self.destination_file, name) for name in os.listxattr(self.destination_file)}
        self.installer.install(self.bundle_relative)
        after = self.destination_file.stat()
        self.assertEqual(self.destination_file.read_bytes(), self.source_bytes)
        self.assertEqual((after.st_uid, after.st_gid, after.st_mode),
                         (before.st_uid, before.st_gid, before.st_mode))
        self.assertEqual(
            {name: os.getxattr(self.destination_file, name) for name in os.listxattr(self.destination_file)},
            before_xattrs,
        )
        self.assertEqual(self.validator_calls, [self.destination_file])

    def test_compose_validation_failure_restores_prior_bytes_and_metadata(self):
        subprocess.run(["setfacl", "-m", "u:65534:r--", str(self.destination_file)], check=True)
        before = self.destination_file.stat()
        before_xattrs = {name: os.getxattr(self.destination_file, name) for name in os.listxattr(self.destination_file)}
        calls = []
        def fail_first_validation(path):
            calls.append(path)
            if len(calls) == 1:
                raise DeploymentError("synthetic validation failure")
        self.installer.validator = fail_first_validation
        with self.assertRaisesRegex(DeploymentError, "prior files were restored"):
            self.installer.install(self.bundle_relative)
        after = self.destination_file.stat()
        self.assertEqual(self.destination_file.read_bytes(), self.old_bytes)
        self.assertEqual((after.st_uid, after.st_gid, after.st_mode),
                         (before.st_uid, before.st_gid, before.st_mode))
        self.assertEqual(
            {name: os.getxattr(self.destination_file, name) for name in os.listxattr(self.destination_file)},
            before_xattrs,
        )
        self.assertEqual(calls, [self.destination_file, self.destination_file])

    def test_manifest_path_tampering_is_rejected(self):
        path = self.bundle_dir / "manifest.json"
        bundle = json.loads(path.read_text(encoding="utf-8"))
        bundle["files"][0]["destination"] = "/srv/rotom/stacks/platform/../other/compose.yaml"
        path.write_text(json.dumps(bundle), encoding="utf-8")
        with self.assertRaises((DeploymentError, OSError)):
            self.installer.install(self.bundle_relative)
        self.assertEqual(self.destination_file.read_bytes(), self.old_bytes)

    def test_symlinked_destination_ancestor_is_rejected(self):
        real_platform = self.dest_root / "platform"
        moved = self.dest_root / "platform-real"
        real_platform.rename(moved)
        real_platform.symlink_to(moved, target_is_directory=True)
        with self.assertRaises((DeploymentError, OSError)):
            self.installer.install(self.bundle_relative)
        self.assertEqual((moved / "homepage/compose.yaml").read_bytes(), self.old_bytes)

    def test_second_file_failure_restores_the_whole_unit(self):
        unit = "platform/mkdocs-rr"
        second_source = "hosts/rotom/platform/mkdocs-rr/mkdocs.yml"
        second_destination = "/srv/rotom/stacks/platform/mkdocs-rr/mkdocs.yml"
        first_entry = {
            "unit": unit,
            "source": "hosts/rotom/platform/mkdocs-rr/compose.yaml",
            "destination": "/srv/rotom/stacks/platform/mkdocs-rr/compose.yaml",
        }
        second_entry = {"unit": unit, "source": second_source, "destination": second_destination}
        first_source = self.source_root / first_entry["source"]
        first_dest = self.dest_root / "platform/mkdocs-rr/compose.yaml"
        second_src = self.source_root / second_source
        second_dest = self.dest_root / "platform/mkdocs-rr/mkdocs.yml"
        for path in (first_source, second_src, first_dest, second_dest):
            path.parent.mkdir(parents=True, exist_ok=True)
        new_data = [b"services: {}\n", b"site_name: synthetic\n"]
        old_data = [b"old compose\n", b"old config\n"]
        for path, data in zip((first_source, second_src), new_data):
            path.write_bytes(data)
        for path, data in zip((first_dest, second_dest), old_data):
            path.write_bytes(data)
            os.chmod(path, 0o640)
        mapping = {"compose_deployment_map": {
            "mapping_source": self.mapping_source,
            "entries": [first_entry, second_entry],
        }}
        self.manifest_path.write_text(json.dumps(mapping), encoding="utf-8")
        multi_relative = f"platform_mkdocs-rr/{REVISION}"
        bundle_dir = self.stage_root / multi_relative
        records = []
        for entry, data in zip((first_entry, second_entry), new_data):
            staged = bundle_dir / "files" / entry["source"]
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(data)
            records.append(entry | {"sha256": hashlib.sha256(data).hexdigest()})
        (bundle_dir / "manifest.json").write_text(json.dumps({
            "mapping_source": self.mapping_source,
            "declared_hic_source_revision": REVISION,
            "unit": unit,
            "files": records,
        }), encoding="utf-8")
        installer = Installer(self.source_root, self.stage_root, self.dest_root,
                              self.manifest_path, validator=lambda path: None,
                              check_git=False, state_root=self.state_root)
        real_write = hic_deploy._atomic_write
        calls = []
        def fail_second_write(*args, **kwargs):
            calls.append(args[1])
            if len(calls) == 2:
                raise OSError("synthetic second-file failure")
            return real_write(*args, **kwargs)
        with patch.object(hic_deploy, "_atomic_write", side_effect=fail_second_write):
            with self.assertRaisesRegex(DeploymentError, "prior files were restored"):
                installer.install(multi_relative)
        self.assertEqual(first_dest.read_bytes(), old_data[0])
        self.assertEqual(second_dest.read_bytes(), old_data[1])

    def test_interrupted_install_can_be_rolled_back_from_durable_snapshot(self):
        real_write = hic_deploy._atomic_write
        def interrupt_after_replace(*args, **kwargs):
            real_write(*args, **kwargs)
            raise KeyboardInterrupt()
        with patch.object(hic_deploy, "_atomic_write", side_effect=interrupt_after_replace):
            with self.assertRaises(KeyboardInterrupt):
                self.installer.install(self.bundle_relative)
        self.assertEqual(self.destination_file.read_bytes(), self.source_bytes)
        transaction_id = next(self.state_root.iterdir()).name
        self.installer.rollback(transaction_id)
        self.assertEqual(self.destination_file.read_bytes(), self.old_bytes)

    def test_rollback_refuses_to_overwrite_a_later_destination_change(self):
        self.installer.install(self.bundle_relative)
        transaction_id = next(self.state_root.iterdir()).name
        self.destination_file.write_bytes(b"newer reviewed change\n")
        with self.assertRaisesRegex(DeploymentError, "destination changed after installation"):
            self.installer.rollback(transaction_id)
        self.assertEqual(self.destination_file.read_bytes(), b"newer reviewed change\n")

    def test_wrong_origin_checkout_is_rejected(self):
        self.installer.check_git = True
        _, new_relative = self.make_git_source("https://example.invalid/wrong.git")
        with self.assertRaises(DeploymentError):
            self.installer.install(new_relative)
        self.assertEqual(self.destination_file.read_bytes(), self.old_bytes)

    def test_clean_canonical_checkout_is_revision_verified(self):
        self.installer.check_git = True
        _, new_relative = self.make_git_source()
        self.installer.install(new_relative)
        self.assertEqual(self.destination_file.read_bytes(), self.source_bytes)

    def test_dirty_checkout_is_rejected(self):
        self.installer.check_git = True
        _, new_relative = self.make_git_source()
        self.source_file.write_bytes(b"uncommitted change\n")
        with self.assertRaises(DeploymentError):
            self.installer.install(new_relative)
        self.assertEqual(self.destination_file.read_bytes(), self.old_bytes)


if __name__ == "__main__":
    unittest.main()
