import json
import os
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest

from scripts.package_release import package


class ReleasePackageTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.app = self.root / "app"
        self.app.mkdir()
        self.output = self.root / "out"
        self.manifest = self.app / "neocloud.json"
        self.write_manifest()
        (self.app / "main.luau").write_text("return nil\n")

    def write_manifest(self, **overrides):
        manifest = {"app": "renamed-app", "version": "0.0.0-dev", "apis": ["neocloud:http"], **overrides}
        self.manifest.write_text(json.dumps(manifest))

    def test_release_uses_manifest_identity_and_roots_the_archive(self):
        (self.app / "public").mkdir()
        (self.app / "public/index.html").write_text("<p>Hi</p>")
        (self.app / "public/.private").write_text("hidden")
        (self.app / ".env").write_text("local")
        (self.app / "notes.txt").write_text("author notes")
        release = package(self.app, "v1.2.3-rc.1", self.output)
        self.assertEqual(release.name, "renamed-app-1.2.3-rc.1.tar.gz")
        with tarfile.open(release) as bundle:
            self.assertEqual(set(bundle.getnames()), {"neocloud.json", "main.luau", "public/index.html"})
            manifest = json.load(bundle.extractfile("neocloud.json"))
        self.assertEqual(manifest["version"], "1.2.3-rc.1")
        self.assertEqual(json.loads(self.manifest.read_text())["version"], "0.0.0-dev")

    def test_nested_entry_and_other_modules_are_included(self):
        (self.app / "server").mkdir()
        (self.app / "server/entry.lua").write_text("return nil\n")
        self.write_manifest(entry="server/entry.lua")
        with tarfile.open(package(self.app, "v1.0.0", self.output)) as bundle:
            self.assertIn("server/entry.lua", bundle.getnames())
            self.assertIn("main.luau", bundle.getnames())

    def test_archive_bytes_ignore_source_mtime_and_output_path(self):
        first = package(self.app, "v1.0.0", self.output).read_bytes()
        os.utime(self.app / "main.luau", (100, 200))
        second = package(self.app, "v1.0.0", self.root / "another-output").read_bytes()
        self.assertEqual(first, second)

    def test_telemetry_release_has_only_runtime_assets_and_existing_permissions(self):
        source = Path(__file__).resolve().parents[1] / "app"
        with tarfile.open(package(source, "v1.0.0", self.output)) as bundle:
            names = set(bundle.getnames())
            # The Vite build (npm run build): the page, one hashed module and stylesheet, and the notices.
            assets = {name for name in names if name.startswith("public/assets/")}
            self.assertEqual(names - assets, {"neocloud.json", "main.luau", "public/index.html", "public/notices.txt"})
            self.assertEqual(sorted(Path(name).suffix for name in assets), [".css", ".js"])
            manifest = json.load(bundle.extractfile("neocloud.json"))
            self.assertEqual(manifest["apis"], ["neocloud:http"])
            self.assertEqual(manifest["resource_allowlist"], ["kv://apps/registry"])

    def test_invalid_tag_name_or_entry_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "version tag"):
            package(self.app, "latest", self.output)
        self.write_manifest(app="../outside")
        with self.assertRaisesRegex(ValueError, "app name"):
            package(self.app, "v1.0.0", self.output)
        self.write_manifest(entry="../outside.luau")
        with self.assertRaisesRegex(ValueError, "entry"):
            package(self.app, "v1.0.0", self.output)

    def test_symlink_is_rejected(self):
        try:
            (self.app / "elsewhere.luau").symlink_to(self.root / "elsewhere.luau")
        except OSError as error:  # Windows without Developer Mode cannot make symlinks
            self.skipTest(f"cannot make a symlink here: {error}")
        with self.assertRaisesRegex(ValueError, "symlink"):
            package(self.app, "v1.0.0", self.output)
