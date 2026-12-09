#!/usr/bin/env python3
"""Run antigravity-install.py against a fake agy holding the 2026-10-02 state (#39)."""

import json
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "antigravity-install.py"

# A fake `agy plugin` that keeps its imports in $AGY_STATE. `uninstall` removes
# one entry per call, as two same-named entries need two uninstalls.
FAKE_AGY = r'''#!/usr/bin/env python3
import json, os, sys
state = os.environ["AGY_STATE"]
imports = json.load(open(state))
args = sys.argv[2:]
with open(state + ".log", "a") as log:
    log.write(" ".join(args) + "\n")
if args[0] == "list" and not imports:
    print("No imported plugins.")  # agy 1.2.x prints text, not JSON, when nothing is installed
elif args[0] == "list":
    print(json.dumps({"imports": imports}, indent=2))
elif args[0] == "uninstall":
    for i, entry in enumerate(imports):
        if entry["name"] == args[1]:
            del imports[i]
            print(f'Uninstalled plugin "{args[1]}"')
            break
elif args[0] == "install":
    name = args[1].rstrip("/").rsplit("/", 1)[-1]
    imports.append({"name": name, "source": "antigravity", "importedAt": "now"})
    print(f"  [ok]    {name}")
json.dump(imports, open(state, "w"))
'''

BEFORE = [
    {"name": "compose-preview", "source": "antigravity", "importedAt": "2026-09-27T10:16:45Z"},
    {"name": "compose-preview", "source": "gemini-cli", "importedAt": "2026-10-02T15:35:11Z"},
    {"name": "compose-catalogs", "source": "antigravity", "importedAt": "2026-10-02T15:40:53Z"},
    {"name": "yschimke-skills", "source": "antigravity", "importedAt": "2026-10-02T15:45:30Z"},
]


# A fake `curl` that logs its URL and serves an install.sh linking ~/.local/bin/android-simulator.
FAKE_CURL = r'''#!/bin/sh
echo "$@" >> "$HOME/curl.log"
[ -n "$CURL_FAIL" ] && exit 22
echo 'mkdir -p "$HOME/.local/bin" && printf "#!/bin/sh\n" > "$HOME/.local/bin/android-simulator" && chmod +x "$HOME/.local/bin/android-simulator"'
'''


def run(tmp: Path, *args: str, before: list = BEFORE, home: Path | None = None,
        **extra: str) -> tuple[subprocess.CompletedProcess, list[dict], list[str]]:
    state = tmp / "state.json"
    state.write_text(json.dumps(before))
    log = tmp / "state.json.log"
    log.unlink(missing_ok=True)
    home = home or Path(tempfile.mkdtemp(dir=tmp))
    env = dict(os.environ, AGY_STATE=str(state), HOME=str(home),
               PATH=f"{tmp}{os.pathsep}{os.environ['PATH']}", **extra)
    result = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=env)
    calls = [line for line in (log.read_text() if log.exists() else "").splitlines() if line != "list"]
    return result, json.loads(state.read_text()), calls


def main() -> None:
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        agy = tmp / "agy"
        agy.write_text(FAKE_AGY)
        agy.chmod(agy.stat().st_mode | stat.S_IEXEC)
        # pkill is not needed for the test and must not touch real processes.
        (tmp / "pkill").write_text("#!/bin/sh\nexit 1\n")
        (tmp / "pkill").chmod(0o755)
        (tmp / "curl").write_text(FAKE_CURL)
        (tmp / "curl").chmod(0o755)

        prefix = "install https://github.com/yschimke/compose-agent-plugins/tree/main/plugins/"

        # Default: compose-preview alone; compose-catalogs and the old skill bundles go.
        result, after, calls = run(tmp)
        assert result.returncode == 0, result.stdout + result.stderr
        assert [(e["name"], e["source"]) for e in after] == [("compose-preview", "antigravity")], after
        assert all(e["importedAt"] == "now" for e in after), after
        assert calls.count("uninstall compose-preview") == 2, calls
        assert "uninstall yschimke-skills" in calls, calls
        assert "uninstall compose-catalogs" in calls, calls
        assert calls[-1] == "enable compose-preview", calls
        installs = [c for c in calls if c.startswith("install ")]
        assert installs == [prefix + "compose-preview"], installs

        result, after, calls = run(tmp, "--dry-run")
        assert result.returncode == 0, result.stdout + result.stderr
        assert after == BEFORE and calls == [], calls
        assert "$ agy plugin install https://github.com/yschimke/compose-agent-plugins/tree/main/plugins/compose-preview" in result.stdout

        # --catalogs installs compose-catalogs instead of compose-preview, never both.
        result, after, calls = run(tmp, "--catalogs")
        assert result.returncode == 0, result.stdout + result.stderr
        assert [(e["name"], e["source"]) for e in after] == [("compose-catalogs", "antigravity")], after
        assert calls.count("uninstall compose-preview") == 2, calls
        assert [c for c in calls if c.startswith("install ")] == [prefix + "compose-catalogs"], calls
        assert calls[-1] == "enable compose-catalogs", calls

        # The retired compose-skills bundle goes; the optional compose-review plugin stays.
        result, after, calls = run(tmp, before=[
            {"name": "compose-skills", "source": "antigravity", "importedAt": "then"},
            {"name": "compose-review", "source": "antigravity", "importedAt": "then"},
        ])
        assert result.returncode == 0, result.stdout + result.stderr
        assert sorted(e["name"] for e in after) == ["compose-preview", "compose-review"], after
        assert "uninstall compose-skills" in calls and "uninstall compose-review" not in calls, calls

        # --plugin installs the per-tool plugins and removes the combined pair.
        result, after, calls = run(tmp, "--plugin", "compose-render", "--plugin=android-simulator")
        assert result.returncode == 0, result.stdout + result.stderr
        assert sorted(e["name"] for e in after) == ["android-simulator", "compose-render"], after
        assert calls.count("uninstall compose-preview") == 2, calls
        assert "uninstall compose-catalogs" in calls, calls
        assert [c for c in calls if c.startswith("install ")] == [
            prefix + "compose-render", prefix + "android-simulator"], calls
        assert "enable compose-render" in calls and calls[-1] == "enable android-simulator", calls

        # The android-simulator plugin installs the command its MCP server runs, once.
        home = tmp / "home"
        home.mkdir()
        cli = home / ".local" / "bin" / "android-simulator"
        result, after, calls = run(tmp, "--plugin", "android-simulator", home=home)
        assert result.returncode == 0, result.stdout + result.stderr
        assert os.access(cli, os.X_OK), result.stdout + result.stderr
        assert "yschimke/android-simulator/main/scripts/install.sh" in (home / "curl.log").read_text()
        result, after, calls = run(tmp, "--plugin", "android-simulator", home=home)
        assert result.returncode == 0, result.stdout + result.stderr
        assert "already installed" in result.stdout, result.stdout
        assert len((home / "curl.log").read_text().splitlines()) == 1

        # --no-cli, --dry-run and plugins without a command install nothing; a failed install fails.
        for args in (["--plugin", "android-simulator", "--no-cli"], ["--plugin", "android-simulator", "--dry-run"],
                     ["--plugin", "compose-render"], []):
            fresh = Path(tempfile.mkdtemp(dir=tmp))
            result, after, calls = run(tmp, *args, home=fresh)
            assert result.returncode == 0, (args, result.stdout + result.stderr)
            assert not (fresh / "curl.log").exists(), args
        assert "$ curl -fsSL https://raw.githubusercontent.com/yschimke/android-simulator" in run(
            tmp, "--plugin", "android-simulator", "--dry-run")[0].stdout
        result, after, calls = run(tmp, "--plugin", "android-simulator", CURL_FAIL="1")
        assert result.returncode != 0 and "could not install android-simulator" in result.stderr, result.stderr
        assert [e["name"] for e in after] == ["android-simulator"], after

        # A per-tool plugin leaves the other per-tool plugins; the combined plugin replaces them.
        tools = [{"name": n, "source": "antigravity", "importedAt": "then"}
                 for n in ("compose-render", "android-simulator", "compose-ui-builder")]
        result, after, calls = run(tmp, "--plugin", "compose-render", before=tools)
        assert result.returncode == 0, result.stdout + result.stderr
        assert sorted(e["name"] for e in after) == [
            "android-simulator", "compose-render", "compose-ui-builder"], after
        assert [c for c in calls if c.startswith("uninstall ")] == ["uninstall compose-render"], calls
        result, after, calls = run(tmp, before=tools)
        assert result.returncode == 0, result.stdout + result.stderr
        assert [e["name"] for e in after] == ["compose-preview"], after

        # Unknown plugins, a missing name and mixing --catalogs with --plugin fail before agy runs.
        for args in (["--plugin", "compose-preview"], ["--plugin"], ["--catalogs", "--plugin", "compose-render"],
                     ["--dryrun"]):
            result, after, calls = run(tmp, *args)
            assert result.returncode != 0 and after == BEFORE and calls == [], (args, result.stderr)

        # A clean machine: `agy plugin list` says "No imported plugins." instead of JSON.
        result, after, calls = run(tmp, "--catalogs", before=[])
        assert result.returncode == 0, result.stdout + result.stderr
        assert [e["name"] for e in after] == ["compose-catalogs"], after
        assert not [c for c in calls if c.startswith("uninstall ")], calls
    print("antigravity install tests passed")


if __name__ == "__main__":
    main()
