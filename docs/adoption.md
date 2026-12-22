# Adoption: doors, one install, cookie trails

How a person gets from "I heard about this" to a working render, and what an agent loads on the
way. Read this before adding a default skill, a plugin, or a step to any front door or quick start.
It condenses the cross-repository adoption plan that `compose-ai-tools`, `yschimke/skills`,
`compose-ui-builder` and this repository were built to.

## Level 0: one door per intent

| Intent | Door |
| --- | --- |
| "Let my agent see my Compose UI" (the default) | <https://preview.coo.ee/start/> |
| "Design a new screen with an agent" | <https://ui.coo.ee/start> |

Every README opens with one line pointing at the right door, then the one install below. Nothing
else goes above the fold.

## Level 1: one install per host

The same text everywhere; do not invent variants.

- **Claude Code:** `/plugin marketplace add yschimke/compose-agent-plugins`, then
  `/plugin install compose-render@compose-agent-plugins` (or `android-simulator@…`,
  `compose-ui-builder@…`, for the tool you want; they combine).
- **Codex:** `codex plugin marketplace add yschimke/compose-agent-plugins`, then enable
  `compose-render`, `android-simulator` or `compose-ui-builder` from `/plugins`.
- **Antigravity:** `curl -fsSL https://raw.githubusercontent.com/yschimke/compose-agent-plugins/main/scripts/antigravity-install.py | python3 - --plugin compose-render --plugin android-simulator`,
  then restart Antigravity (the same per-tool plugins).
- **Cursor:** `curl -fsSL https://raw.githubusercontent.com/yschimke/compose-agent-plugins/main/scripts/cursor-install.py | python3 - --plugin compose-render --plugin android-simulator`,
  then Developer: Reload Window (the same per-tool plugins).
- **Anything else, or no plugin system:**
  `curl -fsSL https://raw.githubusercontent.com/yschimke/skills/main/scripts/install.sh | bash`
  (the `compose-render` CLI, the five default skills, and the `android-simulator` CLI when it is
  missing).
- **No shell (Claude chat, Cowork, ChatGPT):** the `compose-catalogs` plugin, or the hosted MCP
  URL `https://preview.coo.ee/mcp`. Only the UI Builder door and [host setup](host-setup.md)
  mention it.

The combined `compose-preview` plugin stays supported on every host, as an alternative to the
targeted plugins and never beside them. It is the only thing such an agent installs: the `compose-preview`,
`compose-catalog`, `compose-design-review`, `android-simulator` and `compose-ui-builder` skills
(the middle three split out of `compose-preview`), the local `compose-preview-mcp` server and the hosted
`compose-preview-catalog` server. Docs never tell a coding agent to install `compose-catalogs`
as well. Host-specific detail lives in [host setup](host-setup.md), linked as "other hosts", never
inlined on a front door.

Then: **"Ask your agent to render one of your previews."** That is the whole onboarding.

**Targeted plugins (product split, step 5).** On every host with a plugin or an installer the
recommended install is per intent: `compose-render` to render and review previews,
`android-simulator` to run an app, `compose-ui-builder` to design from the catalogs
([product split](product-split.md)). Claude Code and Codex take them from the marketplace; the
Antigravity, Cursor and OpenCode installers take them with `--plugin`, and install the combined
plugin's pieces without it. `compose-preview` carries no deprecation notice until the targeted
plugins and upgrades from it have been tried
([#230](https://github.com/yschimke/compose-agent-plugins/issues/230)).

## Level 2: cookie trails, not context

Further capability is discovered when it becomes relevant, never preloaded.

- **Next-step hints.** The `compose-preview` skill ends with an "Offer the next step" table: a
  signal the agent can see, and one sentence it may offer once, at the end of a reply. Preview CI
  and pull request review lead to the optional `compose-review` plugin; browsing everything leads
  to `compose-render browse` or the VS Code extension; a running app leads to the simulator
  reference; designing a new screen leads to the UI Builder. Never more than one offer per reply,
  and never repeat an ignored offer.
- **Reference index, not preload.** Everything in a skill's `references/` is reached by a table
  row. No description mentions a reference-only feature beyond a few trigger words.
- **The setup skill** (`compose-preview-setup`) ends after the first render with at most three
  "what next" bullets.
- **Sites** have one "When you need more" section after the install, ordered by how often people
  need it: review and CI, the UI Builder, the simulator, then data products and MCP details.
- **Optional plugins** (`compose-review`) are reached only through these hints, never the quick
  start.

## Context budget

Every installed skill's description loads into every session, and a skill's body loads whole
when it triggers. Checked in review:

- A default skill's `description:` is at most about 400 characters: trigger words only.
- A `SKILL.md` body is at most about 12 KB; everything else goes in `references/`.
- Optional skills are installed on request, not by default.
- Skills that always load here (`harness-notes`) stay small, about 5 KB, and point at the
  workflow skills instead of repeating them.
