import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "playbooks" / "rotom" / "compose-deployment-manifest.json"
HIC_LAYOUT_COMMIT = "26f6937300d3aa3caa71c20715786bbc41fd3043"
EXPECTED_RELATIVE_PATHS = {
    "game-servers/palworld-fran/compose.yaml",
    "game-servers/palworld-jared/compose.yaml",
    "hosted-websites/alohamillworks.com/compose.yaml",
    "hosted-websites/jaredwines.com/compose.yaml",
    "libraries/audiobookshelf/compose.yaml",
    "libraries/jellyfin/compose.yaml",
    "libraries/paperless/compose.yaml",
    "libraries/prowlarr/compose.yaml",
    "libraries/qbittorrentvpn/compose.yaml",
    "libraries/radarr/compose.yaml",
    "libraries/romm/compose.yaml",
    "libraries/seerr/compose.yaml",
    "libraries/sonarr/compose.yaml",
    "platform/ansible/compose.yaml",
    "platform/arcane/compose.yaml",
    "platform/caddy/compose.yaml",
    "platform/cloudflare-ddns/compose.yaml",
    "platform/command-center/compose.yaml",
    "platform/homepage/compose.yaml",
    "platform/infisical/compose.yaml",
    "platform/mkdocs-rr/compose.yaml",
    "platform/mkdocs-rr/mkdocs.yml",
    "platform/mkdocs-rr/scripts/publish-source",
    "platform/sambee/compose.yaml",
    "platform/seafile/compose.yaml",
    "smart-home/home-assistant/compose.yaml",
    "smart-home/homebridge/compose.yaml",
}


class ComposeDeploymentManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        document = json.loads(MANIFEST.read_text(encoding="utf-8"))
        cls.mapping = document["compose_deployment_map"]
        cls.entries = cls.mapping["entries"]

    def test_schema_and_layout_revision_are_explicit(self):
        self.assertEqual(self.mapping["schema_version"], 1)
        self.assertEqual(
            self.mapping["mapping_source"]["repository"],
            "jaredwines/home-infrastructure-compose",
        )
        self.assertEqual(self.mapping["mapping_source"]["commit"], HIC_LAYOUT_COMMIT)
        self.assertRegex(self.mapping["mapping_source"]["commit"], r"^[0-9a-f]{40}$")

    def test_exact_hic_pull_request_allowlist_is_present(self):
        actual = {entry["source"][len("hosts/rotom/"):] for entry in self.entries}
        self.assertEqual(actual, EXPECTED_RELATIVE_PATHS)
        self.assertEqual(len(self.entries), 27)

    def test_sources_and_destinations_are_safe_exact_mappings(self):
        sources = [entry["source"] for entry in self.entries]
        destinations = [entry["destination"] for entry in self.entries]
        self.assertEqual(len(sources), len(set(sources)))
        self.assertEqual(len(destinations), len(set(destinations)))

        for entry in self.entries:
            source = entry["source"]
            destination = entry["destination"]
            self.assertTrue(source.startswith("hosts/rotom/"))
            self.assertFalse(source.startswith("/"))
            self.assertNotIn("..", source.split("/"))
            self.assertNotIn("", source.split("/"))
            self.assertRegex(
                source,
                r"^hosts/rotom/(platform|libraries|hosted-websites|game-servers|smart-home)/",
            )
            self.assertEqual(
                destination,
                source.replace("hosts/rotom/", "/srv/rotom/stacks/", 1),
            )
            self.assertTrue(
                re.fullmatch(
                    r"/srv/rotom/stacks/(platform|libraries|hosted-websites|game-servers|smart-home)/[A-Za-z0-9._/-]+",
                    destination,
                )
            )
            self.assertTrue(source.startswith(f"hosts/rotom/{entry['unit']}/"))

    def test_each_unit_is_a_known_stack_or_mkdocs_support_set(self):
        units = {entry["unit"] for entry in self.entries}
        expected_units = {
            relative.rsplit("/", 1)[0]
            for relative in EXPECTED_RELATIVE_PATHS
            if relative != "platform/mkdocs-rr/scripts/publish-source"
        }
        expected_units.add("platform/mkdocs-rr")
        self.assertEqual(units, expected_units)


if __name__ == "__main__":
    unittest.main()
