#!/usr/bin/env python3
"""Build and validate the distributable Wrapped plugin archive."""

from __future__ import annotations

import argparse
import json
import shutil
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / ".codex-plugin" / "plugin.json"
DIST = ROOT / "dist"
SKILL_ROOT = ROOT / "skills" / "wrapped"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Validate without keeping build output")
    return parser.parse_args()


def validate_source(manifest: dict) -> None:
    required = ("name", "version", "description", "author", "skills", "interface")
    missing = [key for key in required if not manifest.get(key)]
    if missing:
        raise SystemExit(f"Missing manifest fields: {', '.join(missing)}")

    interface = manifest["interface"]
    interface_required = (
        "displayName",
        "shortDescription",
        "longDescription",
        "developerName",
        "category",
        "capabilities",
        "defaultPrompt",
    )
    missing_interface = [key for key in interface_required if not interface.get(key)]
    if missing_interface:
        raise SystemExit(f"Missing interface fields: {', '.join(missing_interface)}")

    prompts = interface["defaultPrompt"]
    if len(prompts) > 3 or any(len(prompt) > 128 for prompt in prompts):
        raise SystemExit("Starter prompts must contain at most three entries of 128 characters or fewer")

    for source in (
        SKILL_ROOT / "SKILL.md",
        SKILL_ROOT / "reference.md",
        SKILL_ROOT / "eval.md",
        SKILL_ROOT / "agents" / "openai.yaml",
        SKILL_ROOT / "assets" / "template.html",
        SKILL_ROOT / "assets" / "thumb.png",
        SKILL_ROOT / "scripts" / "sessions.py",
        SKILL_ROOT / "scripts" / "build.py",
        ROOT / "LICENSE",
        ROOT / "PRIVACY.md",
        ROOT / "TERMS.md",
    ):
        if not source.is_file():
            raise SystemExit(f"Missing package source: {source.relative_to(ROOT)}")


def build_plugin(manifest: dict) -> tuple[Path, Path]:
    plugin_root = DIST / "wrapped"
    if plugin_root.exists():
        shutil.rmtree(plugin_root)

    (plugin_root / ".codex-plugin").mkdir(parents=True)
    shutil.copy2(MANIFEST, plugin_root / ".codex-plugin" / "plugin.json")
    shutil.copytree(
        SKILL_ROOT,
        plugin_root / "skills" / "wrapped",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
    )
    shutil.copy2(ROOT / "LICENSE", plugin_root / "LICENSE")
    shutil.copy2(ROOT / "PRIVACY.md", plugin_root / "PRIVACY.md")
    shutil.copy2(ROOT / "TERMS.md", plugin_root / "TERMS.md")

    archive = DIST / f"wrapped-plugin-{manifest['version']}.zip"
    if archive.exists():
        archive.unlink()
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as output:
        for path in sorted(plugin_root.rglob("*")):
            if path.is_file():
                output.write(path, path.relative_to(DIST))
    return plugin_root, archive


def validate_build(plugin_root: Path, archive: Path) -> None:
    expected = {
        ".codex-plugin/plugin.json",
        "skills/wrapped/SKILL.md",
        "skills/wrapped/reference.md",
        "skills/wrapped/eval.md",
        "skills/wrapped/agents/openai.yaml",
        "skills/wrapped/assets/template.html",
        "skills/wrapped/assets/thumb.png",
        "skills/wrapped/scripts/sessions.py",
        "skills/wrapped/scripts/build.py",
        "LICENSE",
        "PRIVACY.md",
        "TERMS.md",
    }
    actual = {
        path.relative_to(plugin_root).as_posix()
        for path in plugin_root.rglob("*")
        if path.is_file()
    }
    if expected != actual:
        raise SystemExit(f"Unexpected package files: expected {sorted(expected)}, found {sorted(actual)}")

    if not zipfile.is_zipfile(archive):
        raise SystemExit("Plugin archive is not a valid ZIP file")


def main() -> None:
    args = parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    validate_source(manifest)
    plugin_root, archive = build_plugin(manifest)
    validate_build(plugin_root, archive)
    if args.check:
        shutil.rmtree(DIST)
        print("plugin check ok")
    else:
        print(f"built {archive.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
