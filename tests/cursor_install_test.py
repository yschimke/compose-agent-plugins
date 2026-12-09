#!/usr/bin/env python3
"""Tests for scripts/cursor-install.py: local copy, sibling removal, catalogs, review."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "cursor-install.py"
CHECK = ROOT / "scripts" / "cursor-check.py"
SMOKE = ROOT / "scripts" / "cursor-smoke.py"

# A fake `curl` that logs its URL and serves an install.sh creating ~/.local/bin/android-simulator.
FAKE_CURL = r'''#!/bin/sh
echo "$@" >> "$HOME/curl.log"
[ -n "$CURL_FAIL" ] && exit 22
echo 'mkdir -p "$HOME/.local/bin" && printf "#!/bin/sh\n" > "$HOME/.local/bin/android-simulator" && chmod +x "$HOME/.local/bin/android-simulator"'
'''


class CursorInstallTest(unittest.TestCase):
    def setUp(self) -> None:
        # Every run gets a fresh HOME and a fake curl first on PATH, so no test downloads anything
        # or sees an android-simulator command already on this machine.
        self.sandbox = Path(tempfile.mkdtemp(prefix="cursor-install-test-"))
        self.addCleanup(shutil.rmtree, self.sandbox, ignore_errors=True)
        bin_dir = self.sandbox / "bin"
        bin_dir.mkdir()
        (bin_dir / "curl").write_text(FAKE_CURL, encoding="utf-8")
        (bin_dir / "curl").chmod(0o755)
        self.home = self.sandbox / "home"
        self.home.mkdir()
        path = [d for d in os.environ["PATH"].split(os.pathsep)
                if d and not (Path(d) / "android-simulator").exists()]
        self.env = dict(os.environ, HOME=str(self.home), PATH=os.pathsep.join([str(bin_dir), *path]))

    def run_install(self, plugins_dir: Path, *args: str, **extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--plugins-dir", str(plugins_dir), *args],
            capture_output=True,
            text=True,
            check=False,
            env=dict(self.env, **extra),
        )

    def curl_log(self) -> list[str]:
        log = self.home / "curl.log"
        return log.read_text(encoding="utf-8").splitlines() if log.exists() else []

    def test_android_simulator_installs_its_command_once(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plugins_dir = Path(directory)
            first = self.run_install(plugins_dir, "--plugin", "android-simulator")
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            self.assertTrue(os.access(self.home / ".local" / "bin" / "android-simulator", os.X_OK))
            self.assertEqual(1, len(self.curl_log()))
            self.assertIn("yschimke/android-simulator/main/scripts/install.sh", self.curl_log()[0])
            second = self.run_install(plugins_dir, "--plugin", "android-simulator")
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertIn("already installed", second.stdout)
            self.assertEqual(1, len(self.curl_log()))

    def test_no_cli_dry_run_and_other_plugins_install_no_command(self) -> None:
        for args in (["--plugin", "android-simulator", "--no-cli"],
                     ["--plugin", "android-simulator", "--dry-run"],
                     ["--plugin", "compose-render"], []):
            with tempfile.TemporaryDirectory() as directory:
                result = self.run_install(Path(directory), *args)
                self.assertEqual(result.returncode, 0, (args, result.stdout + result.stderr))
                self.assertEqual([], self.curl_log(), args)
        dry = self.run_install(Path(self.sandbox / "dry"), "--plugin", "android-simulator", "--dry-run")
        self.assertIn("$ curl -fsSL https://raw.githubusercontent.com/yschimke/android-simulator", dry.stdout)

    def test_failed_command_install_fails_but_keeps_the_plugin(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plugins_dir = Path(directory)
            result = self.run_install(plugins_dir, "--plugin", "android-simulator", CURL_FAIL="1")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("could not install android-simulator", result.stderr)
            self.assertTrue((plugins_dir / "android-simulator" / ".cursor-plugin" / "plugin.json").is_file())

    def test_installs_compose_preview_from_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plugins_dir = Path(directory)
            result = self.run_install(plugins_dir)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            installed = plugins_dir / "compose-preview"
            manifest = json.loads(
                (installed / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8")
            )
            self.assertEqual("compose-preview", manifest["name"])
            self.assertIn("compose-preview-mcp", manifest["mcpServers"])
            self.assertIn("compose-preview-catalog", manifest["mcpServers"])
            self.assertEqual("./assets/compose-preview-logo.png", manifest.get("logo"))
            self.assertTrue(
                (installed / "assets" / "compose-preview-logo.png").is_file()
            )
            self.assertTrue((installed / "skills" / "compose-preview" / "SKILL.md").is_file())
            self.assertTrue((installed / "agents" / "design-reviewer.md").is_file())
            self.assertFalse((installed / ".claude-plugin").exists())
            self.assertFalse((installed / ".codex-plugin").exists())
            self.assertTrue((installed / "hooks" / "hooks.json").is_file())
            self.assertEqual({"version": 1, "hooks": {}}, manifest["hooks"])

    def test_catalogs_replaces_preview(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plugins_dir = Path(directory)
            first = self.run_install(plugins_dir)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            second = self.run_install(plugins_dir, "--catalogs")
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertFalse((plugins_dir / "compose-preview").exists())
            catalogs = plugins_dir / "compose-catalogs"
            manifest = json.loads(
                (catalogs / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8")
            )
            self.assertEqual("compose-catalogs", manifest["name"])
            self.assertEqual(["compose-preview-catalog"], sorted(manifest["mcpServers"]))
            self.assertNotIn("compose-preview-mcp", manifest["mcpServers"])
            self.assertEqual("./assets/compose-preview-logo.png", manifest.get("logo"))

    def test_targeted_plugins_replace_the_combined_pair_and_combine(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plugins_dir = Path(directory)
            first = self.run_install(plugins_dir)
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            second = self.run_install(
                plugins_dir, "--plugin", "compose-render", "--plugin", "android-simulator"
            )
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertFalse((plugins_dir / "compose-preview").exists())
            third = self.run_install(plugins_dir, "--plugin", "compose-ui-builder")
            self.assertEqual(third.returncode, 0, third.stdout + third.stderr)
            installed = sorted(path.name for path in plugins_dir.iterdir())
            self.assertEqual(["android-simulator", "compose-render", "compose-ui-builder"], installed)
            servers = json.loads(
                (plugins_dir / "android-simulator" / ".cursor-plugin" / "plugin.json").read_text(
                    encoding="utf-8"
                )
            )["mcpServers"]
            self.assertEqual(["android-simulator"], sorted(servers))
            check = subprocess.run(
                [sys.executable, str(CHECK), "--plugins-dir", str(plugins_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_the_combined_plugin_replaces_targeted_plugins(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plugins_dir = Path(directory)
            first = self.run_install(plugins_dir, "--plugin", "compose-render")
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            second = self.run_install(plugins_dir, "--catalogs")
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertEqual(["compose-catalogs"], sorted(p.name for p in plugins_dir.iterdir()))

    def test_catalogs_and_plugin_are_alternatives(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_install(Path(directory), "--catalogs", "--plugin", "compose-render")
            self.assertEqual(result.returncode, 2)
            self.assertIn("alternatives", result.stderr)

    def test_check_flags_mixed_families(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plugins_dir = Path(directory)
            self.run_install(plugins_dir, "--plugin", "compose-render")
            mixed = plugins_dir / "compose-preview" / ".cursor-plugin"
            mixed.mkdir(parents=True)
            (mixed / "plugin.json").write_text('{"name": "compose-preview"}', encoding="utf-8")
            check = subprocess.run(
                [sys.executable, str(CHECK), "--plugins-dir", str(plugins_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(check.returncode, 1, check.stdout)
            self.assertIn("carry the same MCP servers", check.stdout)

    def test_review_installs_alongside_preview(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plugins_dir = Path(directory)
            result = self.run_install(plugins_dir, "--review")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((plugins_dir / "compose-preview").is_dir())
            review = plugins_dir / "compose-review"
            manifest = json.loads(
                (review / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8")
            )
            self.assertEqual("compose-review", manifest["name"])
            self.assertTrue(
                (review / "skills" / "compose-preview-review" / "SKILL.md").is_file()
            )
            self.assertTrue(
                (review / "skills" / "compose-preview-ci" / "SKILL.md").is_file()
            )

    def test_dry_run_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plugins_dir = Path(directory)
            result = self.run_install(plugins_dir, "--dry-run")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual([], list(plugins_dir.iterdir()))
            self.assertIn("would copy", result.stdout)

    def test_check_passes_after_install(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            plugins_dir = Path(directory)
            install = self.run_install(plugins_dir)
            self.assertEqual(install.returncode, 0, install.stdout + install.stderr)
            check = subprocess.run(
                [sys.executable, str(CHECK), "--plugins-dir", str(plugins_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
            self.assertIn("empty inline hooks", check.stdout)
            self.assertIn("design-reviewer", check.stdout)
            self.assertIn("marketplace logo", check.stdout)

    def test_smoke_check_only(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SMOKE), "--check-only", "--skip-schema"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("design-reviewer", result.stdout)
        self.assertIn("marketplace logo", result.stdout)
        self.assertIn("submit fields ok", result.stdout)
        self.assertIn("Static checks passed", result.stdout)


if __name__ == "__main__":
    unittest.main()