"""Unit tests for build.py packaging and manifest validation."""

from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import build


class BuildScriptTests(unittest.TestCase):
    def test_discover_and_build_all_addons(self) -> None:
        addons = build.discover_addons()
        names = [p.name for p in addons]
        self.assertEqual(names, ["batch_edit", "gamification", "progress_bar"])

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            for addon_dir in addons:
                archive = build.build_addon(addon_dir, out_dir=out_dir)
                self.assertTrue(archive.is_file())
                self.assertEqual(archive.suffix, ".ankiaddon")

                with zipfile.ZipFile(archive, "r") as zf:
                    entries = set(zf.namelist())
                    self.assertIn("manifest.json", entries)
                    self.assertIn("__init__.py", entries)
                    self.assertIn("config.json", entries)
                    self.assertIn("config.md", entries)

                    # Never include caches or runtime meta.json
                    for entry in entries:
                        self.assertNotIn("__pycache__", entry)
                        self.assertFalse(entry.endswith(".pyc"))
                        self.assertNotEqual(Path(entry).name, "meta.json")

                    manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                    self.assertEqual(manifest["package"], addon_dir.name)


if __name__ == "__main__":
    unittest.main()
