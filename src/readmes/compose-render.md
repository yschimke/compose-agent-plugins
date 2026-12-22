# Compose Render

Render your project's Jetpack Compose and Compose Multiplatform `@Preview`
functions on your machine, verify UI edits, and review previews against design
guidelines and accessibility checks. It is one of the targeted plugins split
out of `compose-preview`: library catalogs and the UI Builder are the
`compose-ui-builder` plugin, and running a whole app is `android-simulator`.

Start at <https://preview.coo.ee/start/>. This folder is generated from
[`yschimke/compose-agent-plugins`](https://github.com/yschimke/compose-agent-plugins);
install steps for each harness are in its
[host setup](https://github.com/yschimke/compose-agent-plugins/blob/main/docs/host-setup.md#install-per-host).

In Antigravity, install it with
`antigravity-install.py --plugin compose-render`: it carries the Auxiliary Pane
gallery sidecar, the viewer card and the Antigravity rules.

## Requirements

Java 17, a Gradle project with `@Preview` functions, and the `compose-render`
CLI, 2.105.0 or later, on `PATH`. Install the CLI with the
[setup guide](https://github.com/yschimke/skills/blob/main/skills/compose-preview/references/setup.md);
the plugin's `compose-render-setup` skill walks the agent through it. The
plugin does not download or install it.

## What it contains and runs

- An MCP server entry, `compose-preview-mcp`, that starts
  `compose-render mcp serve` from your `PATH` over stdio. It builds and renders
  your project locally with Gradle.
- The `compose-preview` and `compose-design-review` skills, copied unchanged
  from [`yschimke/skills`](https://github.com/yschimke/skills) at the commit
  recorded in this repository's `src/vendor/skills/provenance.json`, the
  `harness-notes` skill and the `compose-render-setup` onboarding skill.
- A `SessionStart` hook, `scripts/session-start-summary.sh`, that asks the
  CLI (by its older name, `compose-preview`, which it also installs) for its
  status and reports only fixed status words and counts.
- A `Stop` hook, `scripts/stop-gate.sh`, that does nothing unless you set
  `COMPOSE_PREVIEW_GATE=1`. When enabled, it runs `git`, `compose-preview show`
  and `compose-preview a11y` on previews in changed Kotlin files, and keeps the
  agent working only when one fails to render or has accessibility errors.
- A `PostToolUse` hook, `scripts/compose-edit-reminder.sh`, that adds one line
  asking for a render after the agent edits a Compose `*.kt` file. All three
  hooks are described in
  [hooks](https://github.com/yschimke/compose-agent-plugins/blob/main/docs/hooks.md).
- An Antigravity Auxiliary Pane sidecar, `sidecars/compose-render/sidecar.json`,
  that shows the preview gallery, and the `antigravity-viewer-card` skill with
  its viewer bundle in `assets/`.
- The `design-reviewer` agent.

## Data it sends

Rendering your project runs on your machine. Gradle may download your project's own
dependencies, as any build of that project would. A keyless guidelines prompt
returns source, accessibility data and pictures to the agent's model. An
explicit provider check (`check_preview_guidelines` or the CLI's `guidelines`
command) sends that evidence and rules to OpenRouter using the configured key.
Nothing goes to `preview.coo.ee`: this plugin has no hosted server.

## License

Apache-2.0. See [`LICENSE`](LICENSE).
