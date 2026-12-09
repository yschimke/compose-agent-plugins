#!/usr/bin/env python3
"""Install or update the Compose plugins in Antigravity from GitHub (#39).

Run from anywhere; no checkout needed:
  python3 scripts/antigravity-install.py --plugin compose-render --plugin android-simulator
  python3 scripts/antigravity-install.py              # the combined compose-preview plugin
  python3 scripts/antigravity-install.py --catalogs   # compose-catalogs instead (no Java)
  python3 scripts/antigravity-install.py --dry-run    # print the agy commands only
  python3 scripts/antigravity-install.py --plugin android-simulator --no-cli   # plugin only

--plugin installs one per-tool plugin and may be repeated: compose-render (the
compose-render CLI's renderer, sidecar and viewer card), android-simulator (the
android-simulator CLI's running-app tools) and compose-ui-builder (the hosted UI
Builder and component catalogs). They replace the combined pair, which carry the
same MCP servers; per-tool plugins not named are left as they are.

compose-preview carries the local and hosted MCP servers and the compose-preview
and compose-ui-builder skills. compose-catalogs carries only the hosted server and
compose-ui-builder, for a machine without Java; it replaces compose-preview, and the
default replaces it, so the two never coexist. Either replaces the per-tool
plugins. The old skill bundles (yschimke-skills, compose-skills) are removed too.
The optional compose-review plugin is left as it is.

Antigravity copies a plugin at install time, an install over an existing one
kept its old record, and the bare repository URL adds a second, MCP-only
compose-preview. So each plugin is uninstalled until `agy plugin list` no
longer shows it, then installed from its /tree/main/plugins/<name> URL. Then
stale `compose-render`/`compose-preview mcp serve` processes are stopped; restart Antigravity after.

The android-simulator plugin only runs `android-simulator mcp serve`, so when it is installed and
that command is on neither PATH nor ~/.local/bin, the command is installed too, with its own
install.sh (Java 21 needed to run it). --no-cli skips that.
"""

import json
import os
import shutil
import subprocess
import sys

PLUGINS = "https://github.com/yschimke/compose-agent-plugins/tree/main/plugins"
# The two combined alternatives; each replaces the other.
TARGETS = ("compose-preview", "compose-catalogs")
# The per-tool plugins; any of them replaces the combined pair, and the pair replaces them.
TARGETED = ("compose-render", "android-simulator", "compose-ui-builder")
# Old installs whose skills the plugins now carry.
REPLACED = ("yschimke-skills", "compose-skills")
MAX_UNINSTALLS = 5
USAGE = ("usage: antigravity-install.py [--plugin compose-render|android-simulator|compose-ui-builder]... "
         "[--catalogs] [--no-cli] [--dry-run]")
DRY_RUN = "--dry-run" in sys.argv
NO_CLI = "--no-cli" in sys.argv
# The command a plugin's MCP server runs, and the script that installs it.
CLIS = {
    "android-simulator": ("android-simulator",
                          "https://raw.githubusercontent.com/yschimke/android-simulator/main/scripts/install.sh"),
}


def agy(*args: str) -> str:
    command = ["agy", "plugin", *args]
    if args[0] != "list":
        print("$ " + " ".join(command))
    if DRY_RUN and args[0] != "list":
        return ""
    result = subprocess.run(command, capture_output=True, text=True)
    output = (result.stdout + result.stderr).strip()
    if args[0] != "list" and output:
        print("  " + output.replace("\n", "\n  "))
    if result.returncode != 0 and args[0] in ("install", "list"):
        sys.exit(f"agy plugin {args[0]} failed (exit {result.returncode})")
    return output


def imports() -> list[dict]:
    listing = agy("list")
    if "no imported plugins" in listing.lower():  # agy 1.2.x prints this instead of JSON when empty
        return []
    if "{" not in listing and "[" not in listing:
        listing = agy("list", "--json")
    try:
        start = min(i for i in (listing.find("{"), listing.find("[")) if i >= 0)
        parsed = json.loads(listing[start:])
        if isinstance(parsed, list):
            return [entry for entry in parsed if isinstance(entry, dict)]
        return parsed.get("imports", parsed.get("plugins", []))
    except (ValueError, AttributeError):
        sys.exit("could not read `agy plugin list` output")


def names() -> list[str]:
    return [entry.get("name") for entry in imports()]


def remove(name: str) -> None:
    for _ in range(MAX_UNINSTALLS):
        if name not in names():
            return
        agy("uninstall", name)
        if DRY_RUN:
            return
    sys.exit(f"{name} is still listed after {MAX_UNINSTALLS} uninstalls; remove it by hand")


def parse(args: list[str]) -> list[str]:
    """The plugins to install, in order. A mistyped --dry-run must not fall through to a real
    reinstall, so anything unrecognised is an error."""
    plugins: list[str] = []
    catalogs = False
    rest = iter(args)
    for arg in rest:
        if arg in ("--dry-run", "--no-cli"):
            continue
        if arg == "--catalogs":
            catalogs = True
        elif arg == "--plugin" or arg.startswith("--plugin="):
            name = arg.partition("=")[2] if "=" in arg else next(rest, "")
            if name not in TARGETED:
                sys.exit(f"unknown plugin {name or '(none)'}; {USAGE}")
            if name not in plugins:
                plugins.append(name)
        else:
            sys.exit(f"unknown option {arg}; {USAGE}")
    if catalogs and plugins:
        sys.exit(f"--catalogs and --plugin are alternatives; {USAGE}")
    if plugins:
        return plugins
    return ["compose-catalogs" if catalogs else "compose-preview"]


ASK = {
    "compose-preview": "render <one of your previews>",
    "compose-render": "render <one of your previews>",
    "android-simulator": "launch my app in the simulator and take a screenshot",
    "compose-catalogs": "show the available Compose component catalogs",
    "compose-ui-builder": "show the available Compose component catalogs",
}


def install_cli(plugin: str) -> bool:
    """Install the command `plugin`'s MCP server runs, unless it is already there. False on failure."""
    command, url = CLIS[plugin]
    local = os.path.join(os.path.expanduser("~"), ".local", "bin", command)
    if shutil.which(command) or os.access(local, os.X_OK):
        print(f"{command} is already installed; update it with `{command} self-update`")
        return True
    script = f"curl -fsSL {url} | bash"
    print(f"$ {script}")
    if DRY_RUN:
        return True
    if subprocess.run(["bash", "-o", "pipefail", "-c", script], check=False).returncode != 0:
        print(f"could not install {command}; run `{script}` yourself", file=sys.stderr)
        return False
    if not shutil.which("java"):
        print(f"{command} needs Java 21 to run; install a JDK 21 or later", file=sys.stderr)
    return True


def main() -> None:
    wanted = parse(sys.argv[1:])
    if not shutil.which("agy"):
        sys.exit("agy is not on PATH")
    # The combined pair replace everything; a per-tool plugin replaces only the combined pair,
    # and is itself reinstalled so the copy Antigravity keeps is current.
    replaced = (*TARGETS, *TARGETED) if wanted[0] in TARGETS else (*TARGETS, *wanted)
    for name in (*REPLACED, *replaced):
        remove(name)
    for name in wanted:
        agy("install", f"{PLUGINS}/{name}")
        agy("enable", name)
    if not DRY_RUN and shutil.which("pkill"):
        subprocess.run(["pkill", "-f", "compose-(preview|render).*mcp serve"], check=False)
    cli_ok = all([install_cli(name) for name in wanted if name in CLIS and not NO_CLI])
    if DRY_RUN:
        return
    final = imports()
    problems = []
    for name in wanted:
        entries = [e for e in final if e.get("name") == name]
        if not (len(entries) == 1 and entries[0].get("source") == "antigravity"):
            problems.append(f"{name}: {entries}")
    problems += [f"{name}: {e}" for e in final for name in (*REPLACED, *replaced)
                 if e.get("name") == name and name not in wanted]
    if problems:
        sys.exit("unexpected `agy plugin list` entries:\n  " + "\n  ".join(problems))
    if not cli_ok:
        sys.exit(f"Installed {', '.join(wanted)}, but not every command they run; see above.")
    asks = "; or ".join(dict.fromkeys(ASK[name] for name in wanted))
    print(f"\nInstalled {', '.join(wanted)}. Restart Antigravity, then in a new session ask: {asks}.")


if __name__ == "__main__":
    main()
