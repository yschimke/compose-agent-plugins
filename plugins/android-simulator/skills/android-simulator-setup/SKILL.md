---
name: android-simulator-setup
description: Run right after the android-simulator plugin is installed, or when the simulator_* tools are missing or a launch fails because android-simulator, Java 21 or an Android SDK is missing. Checks the android-simulator command and its MCP server, and launches one app so the person sees it working.
---

# Set up the Android simulator

This is the plugin's onboarding skill. Keep it to a few commands and report each step in one line.
The plugin's MCP server is `android-simulator mcp serve`, from the `android-simulator` command.

1. **Command.** Run `android-simulator --help` (in non-interactive shells where `~/.local/bin` is
   not on `PATH`, check `~/.local/bin/android-simulator --help` too).
   - If it is missing, tell the person and offer the installer. Run it only once they agree:
     `curl -fsSL https://raw.githubusercontent.com/yschimke/android-simulator/main/scripts/install.sh | bash`
     Then rerun the check (or `~/.local/bin/android-simulator --help`). If `android-simulator` is
     still not on `PATH`, note `export PATH="$HOME/.local/bin:$PATH"` or a new terminal / app
     restart, and stop.
   - If `android-simulator mcp serve --help` reports an unknown command, the installed release is
     older than 0.7.0, the first with the MCP server: `android-simulator self-update` (or the
     package manager for an installer package), then restart the app so the server starts. Until then the `simulator_*`
     tools are also served by `compose-preview mcp serve`.
2. **Java and SDK.** The simulator needs Java 21 and an Android SDK platform. A launch error that
   names either is reported as it is, with the fix it gives (`--java <jdk>`, `ANDROID_HOME`, or
   `sdkmanager "platforms;android-36"`), and you stop. If neither can be installed here, mention
   once that `android-simulator remote` (v0.23.0+) runs apps registered on a simulator service such
   as sim.coo.ee instead; its sign-in needs a browser (`android-simulator remote login`) or an
   `ANDROID_SIMULATOR_TOKEN`. Don't sign in for the person.
3. **First launch.** Only if the workspace has an app module or an APK the person points at:
   call `simulator_launch` with `project` and `module` (or `apk`), then `simulator_screenshot`,
   and describe the first screen in a line. Stop the simulator with `simulator_stop`. With
   nothing to launch, say the plugin is ready and stop.
4. **Close** with one line: ask what to do in the app ("open settings and turn on dark mode").
   Point at the `android-simulator` skill's references for Wear, networks, live reload, Play Store
   screenshots (Fastlane / AGPP), and QA / findings / privacy audits only if the person asks.

Never start an emulator or a device for this plugin, and never claim the app did something without
a command result or screenshot that shows it.
