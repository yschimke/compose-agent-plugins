# Compose Agent Plugins

Let your agent see your Compose UI: start at <https://preview.coo.ee/start/>.
Designing a new screen with an agent? Start at <https://ui.coo.ee/start>.

## Quick start

Install the plugin for what you want to do. Each one stands alone, and they
combine without duplicating anything.

| You want to | Plugin |
| --- | --- |
| Render and review your project's previews | `compose-render` |
| Run a whole app without an emulator | `android-simulator` |
| Design screens from the Material 3 and Wear catalogs | `compose-ui-builder` |

Claude Code:

```text
/plugin marketplace add yschimke/compose-agent-plugins
/plugin install compose-render@compose-agent-plugins
```

(or `android-simulator@compose-agent-plugins`, `compose-ui-builder@compose-agent-plugins`).

Codex:

```sh
codex plugin marketplace add yschimke/compose-agent-plugins
```

then enable the plugins you want from `/plugins`.

Cursor, Antigravity and OpenCode take the same per-tool plugins from their installers' `--plugin`
option (any of `compose-render`, `android-simulator`, `compose-ui-builder`). Without it they install
the combined `compose-preview` plugin, which also stays supported on the hosts above. See
[Plugins](#plugins).

Antigravity:

```sh
curl -fsSL https://raw.githubusercontent.com/yschimke/compose-agent-plugins/main/scripts/antigravity-install.py | python3 - --plugin compose-render --plugin android-simulator
```

then restart Antigravity. With `android-simulator` it also installs the `android-simulator`
command when it is missing (`--no-cli` skips that).

Cursor:

```sh
curl -fsSL https://raw.githubusercontent.com/yschimke/compose-agent-plugins/main/scripts/cursor-install.py | python3 - --plugin compose-render --plugin android-simulator
```

then Developer: Reload Window. Pass any of `compose-render`, `android-simulator`,
`compose-ui-builder`; with no `--plugin` it installs the combined `compose-preview`.

OpenCode:

```sh
npx skills add yschimke/skills --global --yes --skill compose-preview --skill compose-ui-builder --skill compose-catalog --skill compose-design-review --skill android-simulator
curl -fsSL https://raw.githubusercontent.com/yschimke/compose-agent-plugins/main/scripts/opencode-install.py | python3 - --plugin compose-render --plugin android-simulator
compose-render mcp install --opencode
```

Any other agent (Gemini CLI, Copilot, …), or no plugin system:

```sh
curl -fsSL https://raw.githubusercontent.com/yschimke/skills/main/scripts/install.sh | bash
```

Then ask your agent to render one of your previews. Details and caveats for
each host are in [other hosts](docs/host-setup.md#install-per-host); when
something goes wrong, see [troubleshooting](docs/troubleshooting.md).

**No shell or Java?** In Claude chat, Cowork or ChatGPT, or to use only the UI
Builder and the hosted catalogs without a JDK, install `compose-catalogs`
instead (in Antigravity, `antigravity-install.py --catalogs`), or add the hosted
MCP server `https://preview.coo.ee/mcp` directly. Don't add it beside
`compose-ui-builder` or `compose-preview`, which already carry that server.

## Plugins

- **`compose-preview`**: the combined plugin, still supported everywhere as an
  alternative to the targeted ones, never beside them. Renders your
  project's previews through the local `compose-render mcp serve` server and
  reaches the hosted catalogs and UI Builder through `compose-preview-catalog`;
  ships the `compose-preview`, `compose-catalog`, `compose-design-review`,
  `android-simulator` and `compose-ui-builder` skills.
- **`compose-catalogs`**: the hosted server, the `compose-ui-builder`,
  `compose-catalog` and `compose-design-review` skills and,
  in Codex and ChatGPT, the registered Compose Preview app, for hosts with no
  shell or Java.
- **Targeted plugins**, one per tool, for an agent that needs only one of them
  ([product split](docs/product-split.md)). Install any combination; none
  duplicates another's server:
  - **`compose-render`**: render and review your project's previews (the local
    server, the `compose-preview` and `compose-design-review` skills, the render
    hooks). Needs the `compose-render` CLI and Java 17.
  - **`android-simulator`**: run a whole app with no emulator (the
    `android-simulator mcp serve` server and the `android-simulator` skill).
    Needs `android-simulator` 0.7.0 or later, and Java 21.
  - **`compose-ui-builder`**: design screens from the hosted catalogs (the
    hosted server, the `compose-ui-builder`, `compose-catalog` and
    `compose-design-review` skills). Needs nothing local.

  They are the recommended install on every host.
- **`compose-review`** (optional): the `compose-preview-review` and
  `compose-preview-ci` skills, to review Compose UI pull requests and set up CI
  that posts before/after previews. Your agent offers it when it is relevant.
- **`pr-watch`** (optional, experimental): Stop and SessionStart hooks that
  tell the agent about new review comments, CI failures and merge conflicts on
  the pull requests for its branch, for hosts with no built-in pull request
  watching (Codex, Antigravity). In Claude Code it is a portable fallback to
  the built-in options. Not Compose-specific; see
  [hooks](docs/hooks.md#pr-watch).

What each plugin contains and the data it sends are in its README under
[`plugins/`](plugins/).

## Documentation

| You want to | Read |
| --- | --- |
| Install, update or configure a host | [Host setup](docs/host-setup.md) |
| Fix something | [Troubleshooting](docs/troubleshooting.md) |
| Know what the hooks do, or change their settings | [Hooks](docs/hooks.md) |
| Change this repository | [Development](#development), then the [docs index](docs/README.md) |

## Moving from compose-ag-plugin

This repository and its marketplace were called `compose-ag-plugin`. GitHub
redirects the old URLs, but the marketplace name changed, so add it again:
in Claude Code `/plugin marketplace remove compose-ag-plugin`, in Codex
`codex plugin marketplace remove compose-ag-plugin`, then add
`yschimke/compose-agent-plugins` and reinstall the plugins under
`@compose-agent-plugins`. In Antigravity, reinstall from the new URLs.

**Moving from `compose-preview` to the targeted plugins.** Uninstall
`compose-preview` first, then install the ones you want; both at once load the
same servers twice. The Antigravity and Cursor installers do this for you when
you pass `--plugin`.

**Moving from the old skill bundles.** The plugins now carry the skills
themselves. Uninstall `compose-skills`, `compose-review-skills`
and `compose-design-skills`, remove the `yschimke-skills` marketplace, and on a
coding agent uninstall `compose-catalogs`; install `compose-review` if you used
the review skills. In Antigravity, rerun the installer, which does this for
you. The design-export and design-parity skills were removed; they remain in
the [`yschimke/skills` history](https://github.com/yschimke/skills/commits/main).

## Updating

See [host setup → Updating](docs/host-setup.md#updating).

## Development

Read [adoption](docs/adoption.md) before adding a default skill, a plugin or a
front-door install step: it is the rule for what loads by default and what is
reached through next-step hints.

Everything under `plugins/`, every manifest, `gemini-extension.json`,
`server.json` and `opencode/` is generated: edit
[`src/plugins.json`](src/plugins.json) or the files under `src/`, then run
`python3 scripts/generate.py`. The `compose-preview`, `compose-ui-builder`,
`compose-catalog`, `compose-design-review`, `android-simulator`,
`compose-preview-review` and `compose-preview-ci` skills are vendored from
[`yschimke/skills`](https://github.com/yschimke/skills) into `src/vendor/skills/`
by `python3 scripts/update-skills.py <ref>` (or `--from-local <clone> <ref>`),
which records the commit in `src/vendor/skills/provenance.json`; never edit
them here. The `Sync skills` workflow does that daily and opens a pull request.
The viewer in `src/assets/` is an unmodified compose-preview-mcp release asset,
pinned the same way by `scripts/update-viewer.py <tag>` and the `Sync viewer`
workflow.

Run the repository gate before sending a change; CI also runs the drift
regression tests and markdownlint:

```sh
scripts/check-plugins.sh
tests/check_plugins_test.sh
npx markdownlint-cli2 "**/*.md"
```

Other scripts:

- `python3 scripts/antigravity-install.py [--catalogs | --plugin NAME…] [--no-cli] [--dry-run]`: install
  or update `compose-preview` (or `compose-catalogs`, or one or more of the per-tool plugins) in
  Antigravity from GitHub, clearing stale and retired entries first, and the `android-simulator`
  command with that plugin when it is missing.
- `python3 scripts/antigravity-check.py`: plugin copies, MCP-only `gemini-cli` imports, card helper, CLI
  `preview=`/`project=` support, duplicate global MCP entries, stale servers.
- `python3 scripts/opencode-install.py [--plugin NAME…] [--dry-run] [--config-dir DIR]`: install
  or update the OpenCode bundle and add the MCP servers (only the named tools', with `--plugin`) to
  `opencode.json`.
- `python3 scripts/opencode-check.py [--run --project …]`: skills, bundle, MCP config,
  `opencode mcp list`, and optionally one timed model turn.
- `python3 scripts/cursor-install.py [--catalogs | --plugin NAME…] [--review] [--no-cli] [--dry-run]`:
  install or update `compose-preview` (or `compose-catalogs`, or one or more of the
  targeted `compose-render`, `android-simulator`, `compose-ui-builder`) into
  `~/.cursor/plugins/local/`; `--review` also installs optional `compose-review`.
  With `android-simulator`, it also installs the `android-simulator` command when missing
  (`--no-cli` skips that).
- `python3 scripts/cursor-check.py [--plugins-dir DIR]`: local plugin copy, MCP
  servers, empty inline hooks, design-reviewer, logo, and that the combined and
  targeted plugins do not coexist.
- `python3 scripts/cursor-smoke.py [--check-only]`: packaging checks plus the
  live Cursor smoke checklist (preview render + guidelines audit). Remaining
  human gates (Desktop smoke, marketplace submit, empty-shell server release,
  Cloud Agent dashboard MCP, VS Code extension): [Cursor](docs/cursor.md#remaining-gates-cursor-optimised).
- `python3 scripts/edit-render-bench.py --help`: time the edit → notify →
  render loop against the local server without a model.

## Releases

Release Please opens a release PR from Conventional Commits on `main`. A human merges it to
create a `vX.Y.Z` tag and GitHub release; releases always bump the minor version. The baseline
is the plugins' existing `0.3.0` version. The release PR updates `version.txt`, the release
manifest, and the local plugin and Gemini versions in `src/plugins.json`, then regenerates the
harness manifests with `scripts/generate.py`. Do not bump generated manifests by hand.

The validation workflow is explicitly dispatched on the release branch, because PRs and commits
created with `GITHUB_TOKEN` do not start `pull_request` workflows. The release workflow can also
be dispatched on `main` to retry an interrupted pass. No PR is automatically merged.

Tags version this repository's plugin packaging. The MCP Registry version still belongs to
`compose-preview-server` and is published by `mcp-registry.yml`; release-please does not bump it.
The vendored skills follow `yschimke/skills`; a `Sync skills` pull request moves them.

Repository setup: enable **Allow GitHub Actions to create and approve pull requests**, keeping
default workflow permissions read-only. The workflows request write access only in release jobs.
An optional `RELEASE_PLEASE_TOKEN` can supply a repository-scoped token when GitHub's default
token cannot create a release containing workflow changes; ordinary runs use `GITHUB_TOKEN`.

## Repository merge policy

Repository settings and required checks are managed by
[yschimke/renovate-config](https://github.com/yschimke/renovate-config/tree/main/repo-policy).
Pull requests use Conventional Commit titles and squash merges. Run
`scripts/install-git-hooks.sh` to enable the same attribution checks locally.

Release Please starts its first changelog after commit
`3fba026254eade5fd850916efa08885ed501c4c9`, which established the `0.3.0`
version manifest. The `bootstrap-sha` setting is ignored after the first release
PR merges; subsequent notes use the preceding release. This avoids importing
all pre-baseline history into the first automated release.
