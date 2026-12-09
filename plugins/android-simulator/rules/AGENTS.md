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
- **MCP options and commands.** From v0.26.0, `simulator_command`'s list names every built-in
  command (including v0.30.0–v0.32.0 additions: `findings`, `localization`, `screenReader`,
  `focus`, `privacy`, `prefs`, `navigation`, `clock`, `idle`, `standby`, `roles`, `sms`, `camera`,
  `microphone`, `toasts`, and `http` HAR replay / routes) and `cmd` also takes plugin commands
  (`{"cmd":"plugins"}` lists them). From v0.31.0, `simulator_launch` also takes `findings`,
  `findingsIgnore`, `screenReader`, `networkReplay`, and `networkReplayMiss`. On older releases,
  send unlisted commands with `android-simulator cmd` against a session started with
  `android-simulator start`.
- **Play Store screenshots and QA CLI.** For Fastlane `supply` or Gradle Play Publisher (AGPP)
  screenshots (enforcing Google Play form-factor and Wear OS WO-G5 rules), use
  `android-simulator store init`, `store update` and `store validate`. For headless audits and
  repros, use `android-simulator check`, `privacy`, `--record` and `scenario export`.
- **The live view is the side pane.** From v0.40.0, `simulator_launch`'s chat card is a
  snapshot of the launch: one frame, never updated. The live, interactive view is the
  **Android Simulator** side pane (`simulator_open`). After a launch, call `simulator_open` or tell
  the person to open Android Simulator from the side pane rather than pointing at the card. The
  side pane's **Snapshot** button puts the current screen into the chat. A card's **Go live**
  button makes the card live, for hosts with no side pane.
- **Look before you report.** After a tap, swipe or text entry, take a screenshot and look at it
  before saying what the app did. If a launch fails, say so with the error; never describe a
  screen you have not seen.
- **Clean up:** stop every simulator you started (`simulator_stop`) before finishing.
- **Single previews** are the `compose-render` plugin's job; suggest it for one composable rather
  than launching the whole app.

Full contract: <https://github.com/yschimke/compose-agent-plugins/blob/main/docs/agent-rules.md>.
