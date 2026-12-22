# Product split: one entry point per tool

**Status: in progress, at step 5 of the [order](#order).** The three targeted plugins ship and are
the recommended install ([adoption](adoption.md)); `compose-preview` still works and carries no
deprecation notice yet. "Today" in the sections below means before the split, and the future tense
describes the plan, so check [Order](#order) for what has landed. It touches five repositories;
each change below names the one it lands in.

| Still open | Tracked in |
| --- | --- |
| A release-please component and version per plugin | [#229](https://github.com/yschimke/compose-agent-plugins/issues/229) |
| The `compose-preview` deprecation notice and stub skill, moving the simulator tools out of compose-preview-mcp, and ending the window | [#230](https://github.com/yschimke/compose-agent-plugins/issues/230) |

## The problem

`compose-preview` started as one tool that rendered `@Preview` functions. The name now covers four
products from five release trains, and every agent surface (CLI, MCP, skill, plugin, installer)
bundles all of them under that one name.

| Surface | What `compose-preview` carries today | Owned by |
| --- | --- | --- |
| CLI | 36 commands. 9 of them only find, download and exec another repository's binary: `serve`, `browse`, `ui-builder`, `design`, `a2ui` (preview server), `mcp serve` (compose-preview-mcp), `android-simulator`, `launch`, `dwf-runtime` (android-simulator). Each has its own flag, environment variable, cache directory and version pin in `ReleasedDistribution`. | compose-ai-tools |
| Local MCP | `compose-preview-mcp`: render, history and data tools plus 9 `simulator_*` tools. A new simulator command needs a PR here after the simulator ships it (android-simulator's launcher design docs say so). | compose-preview-mcp |
| Hosted MCP | `compose-preview-catalog` at `preview.coo.ee/mcp`: about 11 `catalog_*` and 34 `ui_builder_*` tools. | compose-preview-server, compose-ui-builder |
| Skill | `compose-preview`: one description for "render a preview" *and* "run an APK without an emulator"; 27 references, about 5,500 lines, 5 of them (about 1,170 lines) for the simulator. | yschimke/skills |
| Plugin | `compose-preview`: both MCP servers, 5 skills, 3 hooks (including a 360 s Stop gate), an agent. `render_preview` and `simulator_open` are both eager tools. One version, 0.17.0, for content from four trains. | this repository |
| Install / update | `install.sh` (1,327 lines) installs the CLI *and* the skills. `compose-preview update` re-runs it, prunes the MCP cache and repairs host configs. The server and simulator are fetched lazily on first use, so "update" does not update them. | yschimke/skills, compose-ai-tools |

What this costs:

- **Wrong-tool context.** Someone rendering previews loads the simulator tools and the UI Builder
  tool list; someone designing a screen in the builder gets the render hooks and a JDK
  prerequisite. Hosts without deferred tool loading (Codex, Cursor, Gemini CLI) pay for every
  tool in every session.
- **A version nobody can read.** "compose-preview 0.x" says nothing about which simulator or
  server you get. Bug reports have to collect four versions, and `doctor` has to explain the
  lazy-provisioning rules to find them.
- **Releases that wait on each other.** A simulator feature is usable by agents only after an
  android-simulator release, a compose-preview-mcp change and release, and a plugin release. The
  UI Builder's tool text ships through a skill whose name says "preview".
- **Triggering by accident.** "Run my app" and "design a screen" both match a skill named for
  previews, and the reverse misses happen too: an agent asked to run an APK doesn't think of a
  preview tool.

The good news is that the split already exists underneath. Each product has its own repository,
binary and release; the simulator ships native installers; the UI Builder has a desktop app; the
two doors (`preview.coo.ee/start`, `ui.coo.ee/start`) are already per intent. Only the agent-facing
layer still pretends it is one tool.

## The proposal

Three products, each with **one binary, one MCP server, one skill, one plugin and one release
train**, named the same way everywhere. A fourth row is the optional review add-on that already
exists.

| Product | CLI | MCP server | Skill(s) | Plugin | Door |
| --- | --- | --- | --- | --- | --- |
| **Compose Render**: render, inspect and diff `@Preview`s offline | `compose-render` (compose-ai-tools) | `compose-render` (stdio, from compose-preview-mcp) | `compose-render`, `compose-design-review` | `compose-render` | preview.coo.ee/start |
| **Android Simulator**: run a whole APK on the JVM | `android-simulator` (exists) | `android-simulator mcp` (stdio, new, in android-simulator) | `android-simulator` | `android-simulator` | new: a "Run my app" section on preview.coo.ee/start until it earns its own |
| **Compose UI Builder**: design screens against hosted catalogs | `compose-ui-builder` (desktop app + launcher, compose-ui-builder); `compose-catalog` (compose-preview-server) | `compose-preview-catalog` (hosted, unchanged URL) | `compose-ui-builder`, `compose-catalog` | `compose-ui-builder` (absorbs `compose-catalogs`) | ui.coo.ee/start |
| Review add-on | none | none | `compose-preview-review`, `compose-preview-ci` | `compose-review` (unchanged) | via next-step hint |

`compose-preview` is **soft-deprecated**: every surface named that keeps working for a deprecation
window, says once where to go, and forwards. Nothing breaks on the day of the split.

The Gradle plugin is out of scope. `ee.schimke.composeai.preview` and the `composePreview*` tasks
are named for what they do — previews — and nobody installs them through an agent front door.

### CLI

**`compose-render`** is the compose-ai-tools distribution, cut down to the commands that are its
own and then simplified; the full reasoning is in
[The `compose-render` command line](#the-compose-render-command-line) below. It drops every
launcher: `ReleasedDistribution.SERVER`, `.MCP` and `.SIMULATOR`, and the provisioning code
behind them, go once the deprecation window closes. `mcp serve` is the one launcher that stays,
because the plugin's MCP config names it and the MCP binary lives in another repository; the
alternative (the plugin names `compose-render-mcp` directly) is an open question.

`serve`, `browse`, `design`, `a2ui` and `rc upload` talk to a preview server, so they become
`compose-preview-server <command>`, which is already the binary the first four exec. `auth` goes
to `compose-catalog`, below.

**`compose-catalog`** is new: a small client for the hosted component catalogs
(`preview.coo.ee`, or any `compose-preview serve` deployment). Today the only ways to find a
library component are the web pages or the hosted MCP tools, and neither searches:
`catalog_list_previews` returns a catalog's previews and the agent filters them itself.

```text
compose-catalog list                                    the catalogs, with ids and preview counts
compose-catalog search [<text>] [--catalog <id>] [--tag <t>]… [--component <name>]
                       [--form-factor phone|wear|tv|xr] [--svg] [--limit <n>] [--json]
compose-catalog show   <ref>                            metadata, tags, parameters, devices, data products, links
compose-catalog get    <ref> [-o <file>] [--format png|svg]   the published snapshot; renders nothing
compose-catalog render <ref> [--device <id>] [--dark] [--font-scale <f>] [-o <file>]   needs `live`
compose-catalog history <ref> [--diff]
compose-catalog devices
compose-catalog auth   request|status|revoke
compose-catalog mcp    call <tool> --input <args.json>  every other hosted tool (R2)
```

`<ref>` is `<catalog>/<previewId>` or a preview URI from `search`. `--server <url>` (or
`COMPOSE_CATALOG_SERVER`) picks the deployment, `https://preview.coo.ee` by default. `search`
matches `<text>` against the preview's id, function name, display name and component; `--tag`
and the other filters narrow by published metadata and intersect. Results are ranked and come
with the published snapshot's URL, so a person can open them and an agent can `get` one without
another lookup.

It needs one server change, made under R2 in both places: a `catalog_search` MCP tool and the
HTTP endpoint behind it, with the same input and output schema, over the index the catalog store
already builds. Tags are the one field that may not exist yet: if the published preview metadata
doesn't carry them, publishing gains a `tags` field (from `@Preview(group=…)` and catalog
annotations), and `search --tag` fails with that explanation until a catalog has republished.

It ships from compose-preview-server, which owns the catalog API and the access grants, as a
second launcher in the same distribution. The `compose-catalog` skill documents it beside the MCP
tools, and the `compose-ui-builder` plugin's setup skill installs it only on hosts with a shell;
hosts without one keep using the MCP tools.

**`android-simulator`** needs no new CLI, only three additions in its own repository:
`android-simulator mcp serve` (the `simulator_*` tools, moved from compose-preview-mcp and now
versioned with the `--control stdio` protocol they wrap), `android-simulator mcp install`, and
`android-simulator self-update` for the tarball install (the `.deb`, `.msi`, `.dmg` and pacman
paths keep their package manager). `dwf-runtime` becomes `android-simulator dwf-runtime`.

**`compose-ui-builder`** is the `ui-builder-desktop` distribution's launcher. `compose-ui-builder
open [<project>]` replaces `compose-preview ui-builder` and finds a local `compose-render
build-host` the same way the server does today. It needs no MCP server of its own while the
builder's tools are hosted; a local one is a later decision, not part of this split.

**`compose-preview`** keeps every command it has today for the window. Each one prints one line
to stderr, at most once a day per command —
`compose-preview render is now compose-render render; this alias goes away in <version>` — and
then runs. A launcher command execs the new binary rather than provisioning its own copy, and
installs it with the new installer if it is missing. `CliRouter` already separates the launchers
from the native commands, so the alias table is a small change.

### MCP servers

| Server | Tools | Moves from |
| --- | --- | --- |
| `compose-render` (stdio) | `render_preview`, `render_matrix`, `record_preview`, `history_*`, `list_*`, data products | compose-preview-mcp, minus simulator |
| `android-simulator` (stdio) | `simulator_*` | compose-preview-mcp → android-simulator |
| `compose-preview-catalog` (hosted) | `catalog_*`, `ui_builder_*` | unchanged, plus a new `catalog_search` (see `compose-catalog` above) |

compose-preview-mcp keeps its repository and becomes the render server; it publishes under the new
server name and keeps answering to the old one in host configs for the window (`mcp install`
rewrites the entry, as `McpHostRepair` already does for stale launchers). Each server's
`initialize` instructions name its own skill and nothing else, so a host that loads only the
server still gets pointed at the right workflow.

The hosted server is left whole on purpose. Splitting `catalog_*` from `ui_builder_*` would put a
second hosted URL and a second token on every no-shell host, which is the setup those users can
least afford. If the builder's 34 tools turn out to dominate catalog-only sessions, the server can
expose them behind a capability flag instead.

### Skills (yschimke/skills)

| New skill | Made from | Description triggers on |
| --- | --- | --- |
| `compose-render` | `compose-preview` minus the rows below | rendering, showing or verifying a composable or `@Preview`, before/after |
| `compose-design-review` | `design-guidelines.md`, `a11y.md` | reviewing UI against Material / Wear / accessibility guidance |
| `android-simulator` | the five `simulator*.md` references | running an APK, an app or a test suite without an emulator or device |
| `compose-catalog` | `catalog-mcp.md`, `server-access.md` | what a library component (Material 3, Wear M3) looks like; no project needed |
| `compose-ui-builder` | unchanged | unchanged |

`compose-render` should come out about two-thirds the size of today's `compose-preview` references. Wear tiles,
Remote Compose, runtime-permission states and data products stay with it: they are things you
render. `permissions.md` (agent-harness permission rules) names hosts, so it moves to this
repository's host setup instead. Each new skill keeps
the [context budget](adoption.md#context-budget) and its own "Offer the next step" table, so the
cookie trail between products still exists — it now crosses a plugin boundary and says which
plugin to install.

`compose-preview` stays in the repository for the window as a stub: a description that still
triggers on the old phrases and a body of a few lines that names the four skills above and how to
install them. `install.sh` and `npx skills add yschimke/skills` stop installing it by default on
day one; only existing installs keep it, until `self-update` removes it.

### Plugins (this repository)

| Plugin | MCP | Skills | Hooks |
| --- | --- | --- | --- |
| `compose-render` | `compose-render` | `compose-render`, `compose-design-review`, `harness-notes`, `compose-render-setup` | edit reminder, Stop gate, SessionStart summary |
| `android-simulator` | `android-simulator` | `android-simulator`, `android-simulator-setup` | none |
| `compose-ui-builder` | `compose-preview-catalog` | `compose-ui-builder`, `compose-catalog`, `compose-ui-builder-setup` | none |
| `compose-review` | none | unchanged | none |
| `pr-watch` | none | unchanged | unchanged |
| `compose-preview` (deprecated) | as today | as today, plus a one-time SessionStart notice | as today |

`compose-catalogs` folds into `compose-ui-builder`: both are the hosted server with the builder
skill, and the "don't install both" warning goes away because the render plugin no longer carries
the hosted server. A coding agent that wants library components and its own renders installs both
`compose-render` and `compose-ui-builder`, which is now allowed and does not duplicate a server.

`compose-preview` stays generated from `src/plugins.json` as the union of the three, so it costs
nothing to keep alive, and its SessionStart hook prints one line with the replacement install
commands. It stops receiving new skills at the start of the window and is removed from the
marketplace at the end.

Two generator changes make this work: per-plugin `version` values that release separately (see
below), and a way for several plugins to carry `harness-notes` without colliding where a host
installs skills into one shared directory (Cursor, Antigravity). The simplest answer is a
per-plugin copy under a plugin-prefixed name; that is an open question below.

`pr-watch` is not Compose-specific and arguably belongs in a general repository. This split is a
good moment to decide, but it does not depend on it.

### Install and update

**One install per intent, one installer per binary, and no skills in it.** Each command line
installs with one line, from its own repository, and updates itself with one command. A binary's
installer never installs a skill, a plugin or another binary; it ends by printing the update command
and, where the binary has one, the MCP server to register.

| Command | Install | Update | MCP server to register |
| --- | --- | --- | --- |
| `compose-render` | `curl -fsSL https://raw.githubusercontent.com/yschimke/compose-ai-tools/main/scripts/install.sh \| bash` | `compose-render self-update` | `compose-render mcp serve` |
| `android-simulator` | `curl -fsSL https://raw.githubusercontent.com/yschimke/android-simulator/main/scripts/install.sh \| bash`, or the `.deb`, `.msi`, `.dmg` or pacman package | `android-simulator self-update`, or the package manager | `android-simulator mcp serve` |
| `compose-ui-builder` | `curl -fsSL https://raw.githubusercontent.com/yschimke/compose-ui-builder/main/scripts/install.sh \| bash`, or the desktop installer | `compose-ui-builder self-update`, or the desktop installer | none (hosted) |
| `compose-catalog` | `curl -fsSL https://raw.githubusercontent.com/yschimke/compose-preview-server/main/scripts/install-compose-catalog.sh \| bash` | `compose-catalog self-update` | none (hosted) |

Every installer behaves the same way, so learning one is learning all four:

- It installs the newest release, or the version given as its one argument.
- It unpacks the release under `${XDG_DATA_HOME:-~/.local/share}/<command>/<version>/` (or the
  directory named by `<COMMAND>_HOME`), points `current` at it, links `~/.local/bin/<command>`, and
  removes older versions.
- It touches no shell startup file. It says so if `~/.local/bin` is not on `PATH`.
- Running it again is a no-op when that version is already installed.

`self-update [<version>]` reruns the installer, and only for an install the installer made. A
package-manager install is told which package manager updates it, and a build tree is told the
install command. android-simulator does this already
([android-simulator#155](https://github.com/yschimke/android-simulator/pull/155)); its
`install.sh` and `SelfUpdateCommand` are the template for the other three.

The skills installer (`yschimke/skills/scripts/install.sh`) installs skills and nothing else; it
prints which binary each installed skill needs and the one command that gets it. That splits a
1,300-line script along the line it already has inside it.

Updates follow ownership:

| What | Updated by |
| --- | --- |
| A plugin and its skills | the host's plugin update (Claude Code, Codex), or re-running the host installer |
| Skills without a plugin | `npx skills update`, or re-running the skills installer |
| A CLI and its MCP server | that CLI's `self-update` (or the OS package manager for the simulator's installers) |
| The hosted server | nothing; it is hosted |

Lazy provisioning of *other* repositories' binaries ends with the launchers. A missing binary is an
error with one install command in it, not a silent download, which also removes a network
dependency `NetworkPolicy` currently has to gate.

**Compatibility is declared, not assumed.** Each skill's front matter states the minimum version of
the binary it documents; each MCP server reports its version in `initialize`; each `setup` skill
compares the two once and says which to update. That replaces `doctor` reconstructing four
versions after the fact.

### Releases

| Train | Repository | Change |
| --- | --- | --- |
| `compose-render` CLI | compose-ai-tools | none to the train; the distribution gains a `compose-render` launcher and keeps `compose-preview` as an alias script for the window |
| `compose-render` MCP | compose-preview-mcp | loses the simulator tools; renames the published server |
| `android-simulator` | android-simulator | gains `mcp`, `self-update` and an `install.sh` asset; simulator tool changes now ship in the same release as the protocol |
| `compose-ui-builder` | compose-ui-builder | gains the `compose-ui-builder` launcher |
| skills | yschimke/skills | unchanged train; skills are added, `compose-preview` becomes a stub |
| plugins | this repository | one release-please component **per plugin**, so a simulator-only change does not bump `compose-render` |

The cross-repository train in
[`CROSS_REPO_RELEASES.md`](https://github.com/yschimke/compose-ai-tools/blob/main/docs/design/CROSS_REPO_RELEASES.md)
gets shorter for the simulator: android-simulator → this repository, with compose-preview-mcp off
the path.

## The `compose-render` command line

Moving the commands to a new name is the moment to cut them down, because nobody has a script
against `compose-render` yet. The rule for the cut:

> **The CLI does the simple things a person or a CI job asks for. Anything more complex goes
> through the MCP server.**

"Simple" means one render, check or setup step that takes a handful of flags and gives an exit
code. "More complex" means scripted interaction, a cross-product of settings, override knobs, data
products, a model in the loop, or anything a person tunes over several rounds. Those features stay;
they leave the CLI for `compose-render`'s MCP tools (`render_matrix`, `record_preview`,
`render_preview` overrides, the data products, `history_diff`), where an agent does the tuning and
the structured result saves it from parsing text.

They do not leave the CLI entirely. [R2](agent-rules.md#r2-typed-tools-with-schemas-not-raw-json)
requires every agent operation to exist as a typed tool in both the MCP server and the CLI, and a
CI job cannot hold an MCP session. One generic command covers that: `compose-render mcp call
<tool> --input <args.json>` (or `--input -` for stdin) starts the server, makes one `tools/call`,
prints the typed result as JSON and exits. The input is checked against the tool's published
`inputSchema`, and `mcp call <tool> --schema` prints the input and output schemas. So the tool is
the one definition of each complex operation, and the CLI reaches all of them without a flag
surface of its own to keep in step.

### What is there today

Measured on compose-ai-tools `main`:

- **36 commands, most with two names.** Every grouped command answers to both
  `compose-preview <group> <command>` and its bare name, and `launch` is a third name for
  `android-simulator`. `inspect` holds nine unrelated commands.
- **368 distinct `--flags`** across `cli/`, and **39 `COMPOSE_PREVIEW_*` environment variables**.
  `bazel` reads 31 flags, `bundle` 29, `guidelines` 28.
- **Three commands for one render.** `render` renders and copies one match with `--output`;
  `show` renders and prints id, path, sha256 and `changed`; `show-resources` does the same for
  XML resources. `render-matrix` is a fourth way, with axes.
- **Five preview selectors with their own rules.** `--preview`, `--id`, `--filter`, `--id-file`
  and `--target` intersect, except in `record`, where a fixed priority applies, and in
  `history`, where `--preview` means an exact id instead.
- **Names that collide.** `--format` is the image format for `render` and the video encoder for
  `record`. `render` writes to `--output` and `record` to `--out`. `profile` is a command, and
  `--profile` is a `guidelines` flag meaning something else. Exit code 3 means "no previews
  matched" everywhere except `review`, where it means "waiting for the agent's replies".
- **Hidden state.** `~/.compose-preview/settings.json`, which the MCP server's `settings_update`
  writes, fills in defaults for `render-matrix` and `record` but not for `render` or `show`.
- **Host- and pipeline-specific commands in the general surface.** `--link` prints ChatGPT and
  Codex deep links; `history-manifest` only exists for the publishing pipeline; `extensions` and
  `devices` only list what other flags accept.
- **The model tuning is in the flags.** `guidelines` exposes provider sorting, latency and
  throughput preferences, stream and idle timeouts, concurrency, reasoning effort, an experimental
  checker and a re-check model.

### The proposed surface

```text
compose-render render  [<preview>…] [--module <m>] [--format png|svg] [-o <path>]
                       [--json] [--changed-only]
compose-render list    [previews|devices|resources]       [--json]
compose-render check   a11y|guidelines [<preview>…]       [--fail-on errors|warnings] [--json]
compose-render diff    <base> <head>                      [--fail-on-change] [--json]
compose-render doctor  [--deep]
compose-render bundle  pack|inspect|extract|render|verify
compose-render rc      compile|dump|header
compose-render share   [<path>…]
compose-render setup   [provision|pin|init-script|bazel|buck]
compose-render mcp     serve|call|install|doctor
compose-render self-update
```

Eleven commands, one name each, no groups. `build-host --stdio` stays, hidden from help, because
the preview server spawns it.

**Shared options**, the same meaning everywhere:

| Option | Meaning | Replaces |
| --- | --- | --- |
| `<preview>…` | positional; the current `--preview` matching rule (id, `Class.function`, function name, or substring) | `--preview`, `--filter`, `--id`, `--id-file` |
| `--exact` | the positionals are exact ids | `--id` |
| `--module <m>` | unchanged | |
| `--build-system auto\|gradle\|bazel\|buck`, `--target <label>` | unchanged | |
| `-o`, `--output <path>` | one output path for every command | `--output`, `--out` |
| `--json` | one envelope per command, versioned as today | `--json`, `--brief` (brief becomes the default shape) |
| `--variant <name>`, `--gradle-arg <arg>` | unchanged | `--missing-renders` (a `-P` through `--gradle-arg`) |
| `--rerun` | re-run every Gradle input task | `--force=<reason>` |
| `-v` / `-vv` | progress lines / full Gradle output | `--progress`, `--verbose` |

Exit codes become one table for every command: 0 success, 1 tool or build error, 2 a render failed
or a `--fail-on` threshold tripped, 3 nothing matched, and 4 waiting for input (the guidelines
prompt loop), which frees 3.

The CLI ignores `~/.compose-preview/settings.json`. Settings an agent chose stay in the MCP
server's session, and a CLI run renders what its flags say.

### Where each command goes

| Today | `compose-render` | Notes |
| --- | --- | --- |
| `render`, `show` | `render` | `render` always prints id, path, sha256 and `changed`; `-o` copies a single match; `--images` stays as terminal-only sugar |
| `show-resources` | `list resources`, and `render` picks up resource previews | |
| `list`, `devices` | `list previews`, `list devices` | |
| `extensions` | `doctor` lists the available extensions | one place to ask "what does this install support" |
| `a11y` | `check a11y` | |
| `guidelines`, `review` | `check guidelines` | one command; `--backend auto` stays the default. Keeps `--backend`, `--model`, `--max-cost`, `--estimate` and `--guidelines`. The tuning flags move to a `guidelines.model` block in the project's guidelines config, which the MCP review tools read too |
| `guidelines key`, `guidelines models` | `setup` reports the key's state; model listing moves to MCP | |
| `diff-semantics` | `diff` | |
| `history list\|read\|diff` | MCP `history_*`, or `mcp call history_*` | browsing history is iterative; CI already diffs with `diff` |
| `history-manifest` | the publishing workflow's own step | not a user command |
| `render-matrix` | MCP `render_matrix`; `mcp call render_matrix` from the CLI | a cross-product of axes is the case MCP was built for |
| `record` | MCP `record_preview`; `mcp call record_preview` from the CLI | needs a script file and encoder knobs |
| `render-cases` | a new MCP tool beside `render_matrix`, reached the same way | Remote Compose document sweeps |
| `profile` | removed | a saved set of flags is a shell script or a CI step; MCP sessions keep their own settings |
| `bundle` (16 subcommands) | `bundle pack\|inspect\|extract\|render\|verify` | the other eleven (`embed`, `sign`, `keygen`, `merge`, `split`, `repack`, `externalize`, `prepare`, `daemon`, `android`, `dwf`) are publishing-pipeline steps: still callable, hidden from help, and candidates to move into the publishing workflow. `render --bundle` and `--embed-deps` go, since `bundle pack` does the same |
| `rc compile\|dump\|header` | `rc` | `rc upload` goes to `compose-preview-server` |
| `share-preview` | `share` | gist or capture branch, as today |
| `doctor --daemon` | `doctor --deep` | |
| `provision`, `pin`, `init-script`, `bazel`, `buck` | `setup …` | `--server`, `--mcp` and `--xr` leave `provision` with the launchers |
| `update` | `self-update` | updates this binary only |
| `--link`, `--openai-plugin-id`, `--openai-marketplace` | removed | host-specific; the plugin for that host can build the link |
| `--with-extension <id>` | removed from `render`; `check` turns on the extension it needs | other data products are MCP tools |
| `serve`, `browse`, `ui-builder`, `design`, `a2ui`, `auth`, `mcp serve` (server binary), `android-simulator`, `launch`, `dwf-runtime` | not in `compose-render` | see [CLI](#cli) above |

This removes most of `bazel`'s and `bundle`'s rarely used flags from help without deleting them:
`setup bazel --help` and `bundle --help` keep their full references, and the top-level help lists
only the shared options above.

The `compose-preview` alias keeps every old command and flag for the deprecation window and
translates each to the new form, printing the translation once, so a script's owner sees exactly
what to change. Commands that moved to MCP print the equivalent `mcp call` line, with their flags
translated into the tool's input, and keep running until the window ends.

## Order

Every step is additive until step 5, so each can land and be reverted on its own. The
command-line simplification lands with step 5, when the `compose-render` name ships, so no one
learns the old commands under the new name.

1. **Names: decided.** The render product is `compose-render`; `compose-preview` is the deprecated
   umbrella name, not kept for the narrowed product.
2. **android-simulator: `mcp serve`.** Port the `simulator_*` tools, keeping their names and
   schemas so an agent sees no difference. compose-preview-mcp keeps its copy for now.
3. **yschimke/skills: add the new skills** beside `compose-preview`, which is unchanged until step 5.
4. **This repository: add the three plugins and per-plugin versions.** The plugins are in (on the
   shared version line for now); per-plugin release-please components follow in
   [#229](https://github.com/yschimke/compose-agent-plugins/issues/229). `compose-preview` is
   regenerated as the union. Front doors and the adoption doc move to "one install per intent".
5. **Start the window.** Started: `compose-render` ships in compose-ai-tools 2.105.0 with the
   `compose-preview` alias's notice, `android-simulator mcp serve` in android-simulator 0.7.0, and
   a per-intent quick start for every host. The `compose-preview` plugin's own
   deprecation notice waits until the targeted plugins and upgrades from it have been tried.
   compose-preview-mcp keeps the simulator tools until the window ends, because the
   combined plugin still reaches the simulator through them. Still to do: the skills switch their
   CLI commands to `compose-render` and the `compose-preview` skill becomes a stub, `install.sh`
   stops installing it by default, and the `compose-ui-builder` launcher ships. The Cursor,
   Antigravity and OpenCode installers take `--plugin` for the targeted plugins; `compose-render`
   carries the Antigravity sidecar, viewer card and rules, and `android-simulator` its own rules.
   The targeted plugins launch `compose-render`, falling back to `compose-preview` on a CLI older
   than 2.105.0 where the launcher proxy runs
   ([details](troubleshooting.md#compose-render-command-not-found)).
6. **End the window** after two minor releases of each train, or 90 days, whichever is later:
   remove the `compose-preview` plugin from the marketplace, the stub skill, the alias launcher
   script, and `ReleasedDistribution`'s server, MCP and simulator entries with their provisioning.

`compose-catalog` and `catalog_search` need nothing from the other steps and can ship first, in
compose-preview-server, with `compose-preview auth` forwarding to `compose-catalog auth`.

## Open questions

1. **Does the render plugin's MCP config name `compose-render mcp serve` or the MCP binary
   directly?** Direct removes the last launcher but makes the plugin depend on a second install.
2. **`harness-notes` in several plugins.** Prefixed per-plugin copies, or one small shared
   `compose-agent-notes` plugin the others list as a dependency where the host supports one.
3. **A third door for the simulator**, or a section on preview.coo.ee/start until usage shows it
   needs one.
4. **Is a local UI Builder MCP server in scope?** It would let the desktop app serve the builder
   tools offline, but it is a new server, not a split of an existing one.
5. **Does `compose-catalog` need a JVM?** Every other CLI here does, and a coding host that
   renders already has one. A native build would let shell-only hosts without Java use it too.
