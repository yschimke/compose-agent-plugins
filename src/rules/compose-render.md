# Compose Render

These rules load on every turn in hosts that read a plugin's `rules/` folder (Antigravity). The
workflows themselves are in the `compose-preview` and `antigravity-viewer-card` skills.

- **Render first.** To show or check a composable or `@Preview`, the first tool call is
  `render_preview` on the local `compose-preview-mcp` server with `preview=<FunctionName>` and
  `project=<absolute path of the open workspace>`. Always pass `project`: the server starts in the
  plugin folder and cannot find the workspace by itself. Don't search the project, read docs or
  list previews first. A miss names the closest matches; `pending` means call again with the same
  arguments.
- **No MCP server?** When `compose-preview-mcp` is not enabled or not allowed here, use the CLI
  from the workspace: `compose-render render --preview <FunctionName> --json` (or `check a11y` for
  accessibility), look at its `pngPath`, and build the card as `antigravity-viewer-card` says.
- **Library components** (Material 3, Wear) are not this plugin's: they come from the
  `compose-ui-builder` plugin's catalog server. Never write preview files into the person's
  project to show one.
- **After editing Compose UI**, render an affected preview and look at the PNG before calling the
  change done (R1). If rendering fails, say so with the error. Never hand-build a mock of a render.
- **Show it** with the `antigravity-viewer-card` skill: the `embed` line, a few bullets, no base64.
- **Sidecar:** offer `[Compose Preview](sidecar://compose-render/compose-render/)` to open the
  Auxiliary Pane sidecar and browse every `@Preview` live.
- **Running the whole app** is the `android-simulator` plugin's job, with its own
  `android-simulator` command; suggest it rather than driving the app from here.
- **Design reviews:** delegate with `invoke_subagent(TypeName="self")`, not the packaged
  `design-reviewer` type or `define_subagent`, and start the task with `Follow ~/.gemini/config/plugins/compose-preview/agents/design-reviewer.md: review only, no edits; local previews through compose-preview-mcp or the CLI; return its compact verdict. Subject: <preview>.`

Full contract: <https://github.com/yschimke/compose-agent-plugins/blob/main/docs/agent-rules.md>.
