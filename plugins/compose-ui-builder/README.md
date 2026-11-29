# Compose UI Builder

Design Compose screens and Wear widgets in the Compose UI Builder from the
hosted Material 3 and Wear catalogs, look up library components, review designs
against their guidelines, and turn approved designs into Compose code. It needs
no local toolchain. It is one of the targeted plugins split out of
`compose-preview`, and carries what `compose-catalogs` does apart from the
registered ChatGPT app.

Start at <https://ui.coo.ee/start>. This folder is generated from
[`yschimke/compose-agent-plugins`](https://github.com/yschimke/compose-agent-plugins);
install steps for each harness are in its
[host setup](https://github.com/yschimke/compose-agent-plugins/blob/main/docs/host-setup.md#install-per-host).

## What it contains

- An MCP server entry, `compose-preview-catalog`, for the hosted server at
  `https://preview.coo.ee/mcp` (Streamable HTTP). `https://ui.coo.ee/mcp` is
  the same server: don't configure it as well.
- The `compose-ui-builder`, `compose-catalog` and `compose-design-review`
  skills, copied unchanged from
  [`yschimke/skills`](https://github.com/yschimke/skills) at the commit recorded
  in this repository's `src/vendor/skills/provenance.json`, the `harness-notes`
  skill and the `compose-ui-builder-setup` onboarding skill.

It has no hooks and runs no local programs.

## Data it sends

Every catalog, render and UI Builder tool call goes to `preview.coo.ee`, which
the plugin author operates. A call carries the tool arguments: component and
preview names, device settings, and any design document or comment text you ask
the agent to create or change there. Nothing is sent until the agent calls one
of those tools.

The optional **Compose Preview token** is sent as the `X-Compose-Preview-Token`
header. In Claude Code you enter it when you enable the plugin; it is stored in
the system credential store. Leave it blank to use the service's interactive
access grant instead.

## License

Apache-2.0. See [`LICENSE`](LICENSE).
