# Compose Preview

These rules load on every turn in hosts that read a plugin's `rules/` folder (Antigravity). The
workflows themselves are in the `compose-preview` and `compose-ui-builder` skills.

- **Render first.** To show or check a composable or `@Preview`, the first tool call is
  `render_preview` on the local `compose-preview-mcp` server with `preview=<FunctionName>` and
  `project=<absolute path of the open workspace>`. Always pass `project`: the server starts in the
  plugin folder and cannot find the workspace by itself. Don't search the project, read docs or
  list previews first. A miss names the closest matches; `pending` means call again with the same
  arguments.
- **No MCP server?** When `compose-preview-mcp` is not enabled or not allowed here, use the CLI
  from the workspace: `compose-preview show --preview <FunctionName> --json` (or `a11y` for
  accessibility), look at its `pngPath`, and build the card as `antigravity-viewer-card` says.
  The hosted catalog server is never a stand-in for a project preview.
- **Library components** (Material 3, Wear) come from the `compose-preview-catalog` server's
  `catalog_*` tools. Never write preview files into the person's project to show one.
- **After editing Compose UI**, render an affected preview and look at the PNG before calling the
  change done (R1). If rendering fails, say so with the error. Never hand-build a mock of a render.
- **Show it** with the `antigravity-viewer-card` skill: the `embed` line, a few bullets, no base64.
- **Sidecar & simulator:** offer `[Compose Preview](sidecar://compose-preview/compose-preview/)` to
  open the Auxiliary Pane sidecar (`browse`, `ui-builder`, or `simulator`). After calling
  `android_simulator_launch` (single or paired phone + watch), call `simulator_open` or surface
  `[Open Android Simulator](sidecar://compose-preview/compose-preview/simulator)`: the side pane
  is the one live view (its **Snapshot** button puts the screen into the chat), and from v0.40.0
  the launch's chat card is a snapshot that never updates. Or pair
  `compose-preview launch --project <dir> --live --adb` with `[Android Device Hub](sidecar://android-cli-plugin/device-hub/)`
  when testing standalone ADB flows.
- **Design reviews:** delegate with `invoke_subagent(TypeName="self")`, not the packaged
  `design-reviewer` type or `define_subagent`, and start the task with `Follow ~/.gemini/config/plugins/compose-preview/agents/design-reviewer.md: review only, no edits; local previews through compose-preview-mcp or the CLI, never the catalog server; return its compact verdict. Subject: <preview or design>.`
- **UI Builder designs:** before finishing work on one, run `compose-preview design status` once
  and report unacknowledged comments or unsaved temporary copies (R3, R4).

Full contract: <https://github.com/yschimke/compose-agent-plugins/blob/main/docs/agent-rules.md>.
