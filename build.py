#!/usr/bin/env python3
"""Package Anki add-ons in ./addons into installable .ankiaddon archives.

Usage:
    python build.py                         # Build all add-ons into ./dist
    python build.py --addon aas_batch_edit  # Build a single add-on
    python build.py --check                 # Validate manifests & configs only
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
ADDONS_DIR = ROOT_DIR / "addons"
DIST_DIR = ROOT_DIR / "dist"

EXCLUDED_DIR_NAMES = {"__pycache__", ".git", ".pytest_cache", ".mypy_cache"}
EXCLUDED_FILE_NAMES = {"meta.json", ".DS_Store", "Thumbs.db"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".ankiaddon"}


def discover_addons(addons_dir: Path = ADDONS_DIR) -> list[Path]:
    """Return sorted paths to add-on directories containing manifest.json."""
    if not addons_dir.is_dir():
        return []
    return sorted(
        path
        for path in addons_dir.iterdir()
        if path.is_dir() and (path / "manifest.json").is_file()
    )


def validate_addon(addon_dir: Path) -> dict:
    """Validate required files and JSON schemas for an add-on directory."""
    manifest_path = addon_dir / "manifest.json"
    init_path = addon_dir / "__init__.py"

    if not manifest_path.is_file():
        raise ValueError(f"{addon_dir.name}: missing manifest.json")
    if not init_path.is_file():
        raise ValueError(f"{addon_dir.name}: missing __init__.py")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for required_key in ("name", "package"):
        value = manifest.get(required_key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"{addon_dir.name}: manifest.json must define non-empty '{required_key}'"
            )

    config_path = addon_dir / "config.json"
    if config_path.is_file():
        config_data = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(config_data, dict):
            raise ValueError(f"{addon_dir.name}: config.json must be a JSON object")

    return manifest


def iter_package_files(addon_dir: Path) -> list[Path]:
    """Return sorted relative file paths to include in the .ankiaddon archive."""
    files: list[Path] = []
    for path in sorted(addon_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(addon_dir)
        if any(part in EXCLUDED_DIR_NAMES for part in rel.parts[:-1]):
            continue
        if rel.name in EXCLUDED_FILE_NAMES or rel.suffix in EXCLUDED_SUFFIXES:
            continue
        files.append(rel)
    return files


def build_addon(addon_dir: Path, out_dir: Path = DIST_DIR) -> Path:
    """Validate and package a single add-on directory into a .ankiaddon zip."""
    manifest = validate_addon(addon_dir)
    package_name = manifest["package"]

    out_dir.mkdir(parents=True, exist_ok=True)
    archive_path = out_dir / f"{package_name}.ankiaddon"

    files = iter_package_files(addon_dir)
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            # Always use forward slashes inside zip archives for cross-platform Anki compatibility.
            zf.write(addon_dir / rel, arcname=rel.as_posix())

    return archive_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build .ankiaddon packages for a-as.")
    parser.add_argument(
        "--addon",
        action="append",
        help="Name of a specific add-on folder under addons/ to build (repeatable).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=DIST_DIR,
        help="Output directory for .ankiaddon files (default: ./dist).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate add-on metadata and configs without writing archives.",
    )
    args = parser.parse_args(argv)

    addon_dirs = discover_addons()
    if args.addon:
        requested = set(args.addon)
        by_name = {d.name: d for d in addon_dirs}
        missing = sorted(requested - set(by_name))
        if missing:
            print(f"Error: unknown add-on(s): {', '.join(missing)}", file=sys.stderr)
            return 1
        addon_dirs = [by_name[name] for name in sorted(requested)]

    if not addon_dirs:
        print("No add-ons found in ./addons", file=sys.stderr)
        return 1

    for addon_dir in addon_dirs:
        manifest = validate_addon(addon_dir)
        if args.check:
            print(f"OK   {manifest['package']} ({manifest['name']})")
        else:
            archive = build_addon(addon_dir, out_dir=args.out)
            size_kb = archive.stat().st_size / 1024
            print(f"BUILT {archive.relative_to(ROOT_DIR)} ({size_kb:.1f} KiB)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
