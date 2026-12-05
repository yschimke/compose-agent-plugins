# Android Simulator

Run a whole Android, Wear OS, car, XR or AI-glasses app in Robolectric's simulator,
with no emulator or device, and let your agent drive it: launch an APK or a Gradle
app module, tap and type, take screenshots and read its logs, inspect preferences
and navigation, run runtime findings / accessibility / localization / privacy
audits, record scenarios into `androidTest`s, and capture validated Google Play
Store screenshots for Fastlane `supply` and Gradle Play Publisher (AGPP). It is one
of the targeted plugins split out of `compose-preview`.

Start at <https://preview.coo.ee/start/>. This folder is generated from
[`yschimke/compose-agent-plugins`](https://github.com/yschimke/compose-agent-plugins);
install steps for each harness are in its
[host setup](https://github.com/yschimke/compose-agent-plugins/blob/main/docs/host-setup.md#install-per-host).

## Requirements

The `android-simulator` command on `PATH`, 0.7.0 or later (the first release
with `android-simulator mcp serve`; 0.31.0+ for runtime findings, screen reader,
and HAR replay, 0.32.0+ for `store` Fastlane/AGPP screenshots), Java 21 and an
Android SDK platform. Install it with:

```sh
curl -fsSL https://raw.githubusercontent.com/yschimke/android-simulator/main/scripts/install.sh | bash
```

and update it with `android-simulator self-update`. The `.deb`, `.msi`, `.dmg`
and pacman packages from
[its releases](https://github.com/yschimke/android-simulator/releases/latest)
bring their own Java. The plugin's `android-simulator-setup` skill walks the
agent through it; the plugin does not download or install anything itself.

## What it contains and runs

- An MCP server entry, `android-simulator`, that starts
  `android-simulator mcp serve` from your `PATH` over stdio. Each launched app
  runs in a child simulator JVM on your machine.
- The `android-simulator` skill, copied unchanged from
  [`yschimke/skills`](https://github.com/yschimke/skills) at the commit recorded
  in this repository's `src/vendor/skills/provenance.json`, and the
  `android-simulator-setup` onboarding skill.

It has no hooks.

## Data it sends

The simulator runs on your machine. The apps you run in it make whatever
network requests they make, unless you launch them with an offline `network`
mode or `networkReplay` HAR recording. The plugin itself sends nothing anywhere.

## License

Apache-2.0. See [`LICENSE`](LICENSE).
