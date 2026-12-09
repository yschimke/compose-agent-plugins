#!/usr/bin/env python3
"""Install or update the Compose plugin for Cursor (#59).

Run from anywhere; no checkout needed:
  curl -fsSL https://raw.githubusercontent.com/yschimke/compose-agent-plugins/main/scripts/cursor-install.py | python3 -
  python3 scripts/cursor-install.py              # compose-preview
  python3 scripts/cursor-install.py --catalogs   # compose-catalogs instead (no Java)
  python3 scripts/cursor-install.py --plugin compose-render --plugin android-simulator
                                                 # targeted plugins instead (one or more)
  python3 scripts/cursor-install.py --review     # also install optional compose-review
  python3 scripts/cursor-install.py --no-cli     # skip installing the android-simulator command
  python3 scripts/cursor-install.py --dry-run    # print what would change
  python3 scripts/cursor-install.py --plugins-dir DIR

Cursor loads plugins from ~/.cursor/plugins/local/<name> after Developer: Reload
Window (or a restart). Until the public Cursor Marketplace lists this repository
(#59 / #81), that local folder is the one-install path: skills, agents and both
MCP servers from the plugin's .cursor-plugin/plugin.json. compose-catalogs
replaces compose-preview on a machine without Java; the two never coexist.
--plugin installs the targeted plugins (compose-render, android-simulator,
compose-ui-builder) instead; they combine with each other but replace the combined
compose-preview and compose-catalogs, which carry the same MCP servers.
--review adds compose-review (PR review / preview CI skills) next to the primary
plugin; it is not a substitute for compose-preview.

The android-simulator plugin only runs `android-simulator mcp serve`, so when it is installed and
that command is on neither PATH nor ~/.local/bin, the command is installed too, with its own
install.sh (Java 21 needed to run it). --no-cli skips that.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

REPO = "yschimke/compose-agent-plugins"
ARCHIVE = "https://github.com/{repo}/archive/{ref}.zip"
TARGETS = ("compose-preview", "compose-catalogs")
# One plugin per tool (docs/product-split.md). They combine with each other, not with TARGETS.
TARGETED = ("compose-render", "android-simulator", "compose-ui-builder")
PRIMARY = TARGETS + TARGETED
OPTIONAL_REVIEW = "compose-review"
# Host-foreign trees Cursor does not need; copying them only confuses a local install.
SKIP_DIR_NAMES = {".codex-plugin", ".claude-plugin", "__pycache__"}
# The command a plugin's MCP server runs, and the script that installs it.
CLIS = {
    "android-simulator": ("android-simulator",
                          "https://raw.githubusercontent.com/yschimke/android-simulator/main/scripts/install.sh"),
}


def default_plugins_dir() -> Path:
    return Path.home() / ".cursor" / "plugins" / "local"


def local_plugin_source(wanted: str) -> Path | None:
    """When this script lives in a checkout, use that checkout's plugins/<wanted>."""
    root = Path(__file__).resolve().parent.parent
    plugin = root / "plugins" / wanted
    if (plugin / ".cursor-plugin" / "plugin.json").is_file():
        return plugin
    return None


def download_plugin(wanted: str, ref: str) -> tuple[Path, Path]:
    """Download the repository archive.

    Returns (plugin_path, staging_root). The caller must delete staging_root.
    """
    url = ARCHIVE.format(repo=REPO, ref=ref)
    print(f"$ curl -fsSL {url}")
    with urllib.request.urlopen(url, timeout=60) as response:
        payload = response.read()
    staging = Path(tempfile.mkdtemp(prefix="compose-cursor-"))
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        archive.extractall(staging)
    tops = [path for path in staging.iterdir() if path.is_dir()]
    if len(tops) != 1:
        shutil.rmtree(staging, ignore_errors=True)
        sys.exit(f"unexpected archive layout under {staging}: {[p.name for p in tops]}")
    plugin = tops[0] / "plugins" / wanted
    if not (plugin / ".cursor-plugin" / "plugin.json").is_file():
        shutil.rmtree(staging, ignore_errors=True)
        sys.exit(f"archive at {ref} has no plugins/{wanted}/.cursor-plugin/plugin.json")
    return plugin, staging


def should_skip(path: Path, root: Path) -> bool:
    return any(part in SKIP_DIR_NAMES for part in path.relative_to(root).parts)


def copy_plugin(source: Path, destination: Path, dry_run: bool) -> None:
    """Replace destination with a copy of source, skipping host-foreign plugin folders."""
    prefix = "would " if dry_run else ""
    if destination.exists() or destination.is_symlink():
        print(f"{prefix}remove {destination}")
        if not dry_run:
            if destination.is_symlink() or destination.is_file():
                destination.unlink()
            else:
                shutil.rmtree(destination)
    print(f"{prefix}copy {source} -> {destination}")
    if dry_run:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    for path in source.rglob("*"):
        if should_skip(path, source):
            continue
        relative = path.relative_to(source)
        target = destination / relative
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif path.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def conflicts(wanted: str) -> tuple[str, ...]:
    """The installed plugins `wanted` replaces: the combined pair replace each other and every
    targeted plugin; a targeted plugin replaces the combined pair only."""
    if wanted in TARGETS:
        return tuple(name for name in PRIMARY if name != wanted)
    if wanted in TARGETED:
        return TARGETS
    return ()


def remove_sibling(plugins_dir: Path, name: str, dry_run: bool) -> None:
    path = plugins_dir / name
    if not (path.exists() or path.is_symlink()):
        return
    prefix = "would " if dry_run else ""
    print(f"{prefix}remove {path} (it carries the same MCP servers)")
    if dry_run:
        return
    if path.is_symlink() or path.is_file():
        path.unlink()
    else:
        shutil.rmtree(path)


def verify(plugins_dir: Path, wanted: str) -> None:
    installed = plugins_dir / wanted
    manifest_path = installed / ".cursor-plugin" / "plugin.json"
    if not manifest_path.is_file():
        sys.exit(f"missing {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("name") != wanted:
        sys.exit(f"{manifest_path} name is {manifest.get('name')!r}, expected {wanted!r}")
    if wanted in PRIMARY:
        servers = manifest.get("mcpServers")
        if not isinstance(servers, dict) or not servers:
            sys.exit(f"{manifest_path} has no mcpServers")
        other = [name for name in conflicts(wanted) if (plugins_dir / name).exists()]
        if other:
            sys.exit(f"also installed: {', '.join(other)}; remove them and rerun")
    if not (installed / "skills").is_dir():
        sys.exit(f"missing skills directory at {installed / 'skills'}")


ASKS = {
    "compose-preview": "render <one of your previews>",
    "compose-render": "render <one of your previews>",
    "android-simulator": "run this app in the Android simulator",
    "compose-catalogs": "show the available Compose component catalogs",
    "compose-ui-builder": "show the available Compose component catalogs",
}


def next_steps(wanted: list[str], plugins_dir: Path, *, installed: bool, review: bool) -> None:
    verb = "Installed" if installed else "Would install"
    print()
    for name in wanted:
        print(f"{verb} {name} into {plugins_dir / name}.")
    ask = ASKS[wanted[0]]
    if review:
        print(f"{verb} {OPTIONAL_REVIEW} into {plugins_dir / OPTIONAL_REVIEW}.")
    print("Reload Cursor (Developer: Reload Window), open Customize and confirm the plugin,")
    print(f"then in a new chat ask: {ask}.")
    print("For audit: ask to review a preview against catalog design guidelines,")
    print("or use the design-reviewer agent. Prefer a local @Preview or catalog")
    print("component before UI Builder.")
    renders = {"compose-preview", "compose-render"} & set(wanted)
    if renders and not (shutil.which("compose-render") or shutil.which("compose-preview")):
        print("Note: local renders need the compose-render CLI on PATH; the plugin's setup")
        print("skill installs it on first use, or run:")
        print("  curl -fsSL https://raw.githubusercontent.com/yschimke/skills/main/scripts/install.sh | bash")


def install_cli(plugin: str, dry_run: bool) -> bool:
    """Install the command `plugin`'s MCP server runs, unless it is already there. False on failure."""
    command, url = CLIS[plugin]
    local = Path.home() / ".local" / "bin" / command
    if shutil.which(command) or os.access(local, os.X_OK):
        print(f"{command} is already installed; update it with `{command} self-update`")
        return True
    script = f"curl -fsSL {url} | bash"
    print(f"$ {script}")
    if dry_run:
        return True
    if subprocess.run(["bash", "-o", "pipefail", "-c", script], check=False).returncode != 0:
        print(f"could not install {command}; run `{script}` yourself", file=sys.stderr)
        return False
    if not shutil.which("java"):
        print(f"{command} needs Java 21 to run; install a JDK 21 or later", file=sys.stderr)
    return True


def install_one(wanted: str, plugins_dir: Path, ref: str, dry_run: bool) -> Path | None:
    """Install one plugin. Returns a staging root the caller must delete, if any."""
    source = local_plugin_source(wanted)
    staging: Path | None = None
    if source is None:
        if dry_run:
            print(f"would download plugins/{wanted} from {REPO}@{ref}")
            for name in conflicts(wanted):
                remove_sibling(plugins_dir, name, dry_run=True)
            print(f"would install into {plugins_dir / wanted}")
            return None
        source, staging = download_plugin(wanted, ref)
    for name in conflicts(wanted):
        remove_sibling(plugins_dir, name, dry_run)
    copy_plugin(source, plugins_dir / wanted, dry_run)
    return staging


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--catalogs", action="store_true",
                        help="install compose-catalogs instead of compose-preview")
    parser.add_argument("--plugin", action="append", choices=TARGETED, default=[],
                        help="install this targeted plugin instead of compose-preview (repeatable)")
    parser.add_argument("--review", action="store_true",
                        help="also install optional compose-review (PR review / preview CI)")
    parser.add_argument("--plugins-dir", type=Path, default=None,
                        help="Cursor local plugins directory (default ~/.cursor/plugins/local)")
    parser.add_argument("--ref", default="main",
                        help="git ref to download when not running from a checkout")
    parser.add_argument("--no-cli", action="store_true",
                        help="do not install the command a plugin's MCP server runs (android-simulator)")
    parser.add_argument("--dry-run", action="store_true")
    options = parser.parse_args()

    if options.catalogs and options.plugin:
        parser.error("--catalogs and --plugin are alternatives; choose one")
    if options.plugin:
        wanted = list(dict.fromkeys(options.plugin))
    else:
        wanted = ["compose-catalogs" if options.catalogs else "compose-preview"]
    plugins_dir = options.plugins_dir or default_plugins_dir()
    staging_roots: list[Path] = []
    try:
        for name in wanted:
            staging = install_one(name, plugins_dir, options.ref, options.dry_run)
            if staging is not None:
                staging_roots.append(staging)
        if options.review:
            review_staging = install_one(OPTIONAL_REVIEW, plugins_dir, options.ref, options.dry_run)
            if review_staging is not None:
                staging_roots.append(review_staging)
        if not options.dry_run:
            for name in wanted:
                verify(plugins_dir, name)
            if options.review:
                verify(plugins_dir, OPTIONAL_REVIEW)
    finally:
        for staging in staging_roots:
            shutil.rmtree(staging, ignore_errors=True)

    cli_ok = all([install_cli(name, options.dry_run) for name in wanted
                  if name in CLIS and not options.no_cli])
    next_steps(wanted, plugins_dir, installed=not options.dry_run, review=options.review)
    if not cli_ok:
        print(f"\nInstalled {', '.join(wanted)}, but not every command they run; see above.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130) from None
