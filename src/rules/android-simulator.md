# Android Simulator

These rules load on every turn in hosts that read a plugin's `rules/` folder (Antigravity). The
workflow itself is in the `android-simulator` skill.

- **Run the app with the simulator tools.** To launch, drive or check a whole app, call
  `simulator_launch` on the `android-simulator` MCP server (`android-simulator mcp serve`) with
  `project` and `module` (or `apk`), then `simulator_screenshot`. Always pass an absolute
  `project`: the server starts in the plugin folder. No emulator, device or `adb` is needed.
- **No MCP server?** Use the `android-simulator` command from the workspace:
  `android-simulator start app-debug.apk`, then `android-simulator cmd …`, `events`, `logs` and
  `stop`. If the command is missing, the `android-simulator-setup` skill installs it.
- **Plugin commands.** From v0.26.0, `simulator_command`'s list names every built-in command and
  `cmd` also takes commands a plugin adds: `{"cmd":"plugins"}` lists them with their usage. Up to
  v0.25.0 some commands (`auth`, `controls`, `splash` and others) are missing from the list; if
  the host refuses one, send it with `android-simulator cmd` against a session started with
  `android-simulator start`.
- **Look before you report.** After a tap, swipe or text entry, take a screenshot and look at it
  before saying what the app did. If a launch fails, say so with the error; never describe a
  screen you have not seen.
- **Clean up:** stop every simulator you started (`simulator_stop`) before finishing.
- **Single previews** are the `compose-render` plugin's job; suggest it for one composable rather
  than launching the whole app.

Full contract: <https://github.com/yschimke/compose-agent-plugins/blob/main/docs/agent-rules.md>.
