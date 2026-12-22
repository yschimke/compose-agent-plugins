# Hooks

What the plugins' hooks do in each harness.

| Plugin | Hooks |
| --- | --- |
| `compose-render`, `compose-preview` | [Setup summary](#session-start-summary), [edit reminder](#compose-edit-reminder), opt-in [Stop gate](#compose-preview-stop-gate). Both plugins ship the same scripts; install one of them, not both. |
| `pr-watch` | [PR watch](#pr-watch) |
| `android-simulator`, `compose-ui-builder`, `compose-catalogs`, `compose-review` | None |

| Event | Claude Code | Codex | Antigravity | Cursor | OpenCode |
| --- | --- | --- | --- | --- | --- |
| Session start | Yes | Yes | Yes | No | No |
| Before a turn (`PreInvocation`) | No | No | `pr-watch` only | No | No |
| After an edit | Yes | Yes | No; rules instead | No | Yes, as a plugin |
| Stop | Yes | Yes | Yes | No | No |
| Background | `pr-watch` watcher | No | `pr-watch` sidecar | No | No |

This table is what the plugins register. What has been seen working in a live host is in the
[harness matrix](harness-matrix.md).

The render hooks still call the CLI by its older name, `compose-preview`. A CLI from 2.105.0 on
installs both names, so nothing extra is needed.

## Session start summary

`scripts/session-start-summary.sh` asks the CLI for its status when a session starts and adds
context only when setup or design status needs attention, such as a missing CLI. It reports fixed
status words and counts, never raw CLI output.

In a Gradle workspace, the hook also adds one routing line: call
`render_preview` by name before searching the project, and take library components from the hosted
catalog rather than writing preview files. It targets the grep-before-render and catalog-routing
failures in the evals on #64 (T5, H6).

When the CLI is installed in `~/.local/bin` but that directory is not on PATH yet (a fresh sandbox
shell), the same hook puts it there: in Claude Code it adds one quoted `PATH` line to
`$CLAUDE_ENV_FILE`, which reaches Bash calls. The hook cannot change the PATH Claude Code starts
MCP servers with, so the plugin's `.mcp.json` launches the CLI through `sh`, appending
`~/.local/bin` to PATH; a CLI already on PATH still wins. The installer itself writes no agent
configuration.

## Compose edit reminder

After the agent edits a `*.kt` file that declares a `@Composable` or `@Preview`,
the PostToolUse hook adds one line of context: render
an affected preview with `render_preview` and look at it before calling the
change done (agent rule R1). A hook is always seen; a skill is not, and in
the eval run on #64 agents edited Compose UI without rendering even with the
skill offered (#86).

It reminds once per file per session, never blocks, and stays silent when the
edit touched no Compose file or when anything about the hook itself fails. It
runs in Claude Code (`Edit`, `Write`, `MultiEdit`) and Codex (`apply_patch`).
In OpenCode the same reminder is a plugin, `opencode/plugins/compose-preview.js`,
that appends the line to the `edit`, `write` or `apply_patch` result.
Antigravity does not use `PostToolUse` for reminders because Antigravity's
`PostToolUse` hook only returns `{}` (logging/auditing, no context injection).
Instead the plugins ship `rules/AGENTS.md`, which Antigravity
loads on every turn: render first with `project=<workspace>`, render after
editing Compose UI, and check `compose-preview design status` before finishing
design work. Claude Code ignores a plugin's `rules/`.

## Compose Preview Stop gate

The Stop hook does nothing unless
`COMPOSE_PREVIEW_GATE=1` is set in the environment the harness starts hooks
with. When it is set, the hook looks at previews declared in `*.kt` files that
differ from `HEAD` or are untracked. It runs `compose-preview show --json` and
`compose-preview a11y --json --fail-on errors`. It keeps the agent working
only when one of those previews:

- fails to render; or
- has accessibility errors. Warnings do not count.

It never blocks on image, hash or pixel changes, because a migration is
expected to change pixels (#10).

The gate lets the agent stop in these cases:

- a Stop hook already continued this turn (`stop_hook_active`);
- two turns in a row were already blocked in this session;
- `compose-preview`, `git` or `python3` is missing;
- the CLI fails, times out, or prints output the gate cannot parse.

Each CLI call is bounded by `COMPOSE_PREVIEW_GATE_TIMEOUT` seconds (default
150). A Gradle build that fails before it reports any previews counts as a tool
error, not a render failure.

When `ui-builder/designs/index.json` exists, the gate also asks
`compose-preview design status` about unacknowledged design comments (R4) and
unsaved temporary copies (R3). It reports them to the person but never blocks
because of them.

Each harness gets its own generated hook manifest, and every command passes
its harness explicitly:

- Claude Code (`hooks/hooks.json`, `--harness=claude`) and Codex
  (`hooks/codex-hooks.json`, `--harness=codex`) use the
  `{"decision":"block","reason":…}` response.
- Antigravity (the root `hooks.json`, `--harness=antigravity`) runs plugin-relative
  `./scripts/session-start-summary.sh --harness=antigravity` on `SessionStart`
  (timeout 10 s, emitting `injectSteps` when setup or design status needs attention)
  and `./scripts/stop-gate.sh --harness=antigravity` on `Stop` (timeout 360 s,
  emitting `{"decision":"continue","reason":…}`). Its Stop gate honors
  `continuationActive` (Antigravity protojson camelCase; `continuation_active`
  also accepted), ignores non-normal
  `terminationReason` values (`USER_CANCELED`, `ERROR`, `MAX_INVOCATIONS`, etc.),
  and keys its two-turn consecutive-block cap by `conversationId`. The gate
  finds the checkout from `cwd` (v1.5.4+) or the first `workspacePaths` entry.
  Antigravity has no non-blocking Stop message, so the design reminder is
  emitted on `SessionStart` rather than `Stop`.

## PR watch

The optional `pr-watch` plugin keeps an agent driving the pull requests it
opened. Codex and Antigravity have no built-in way to bring GitHub pull
request events into a session, so the plugin checks GitHub at the points where
the harness runs hooks: every Stop, SessionStart (`startup|resume`) and, in
Antigravity, the start of each turn (`PreInvocation`).

Claude Code has its own options, and in Claude Code this plugin is a portable
fallback rather than the first choice:

- cloud sessions can subscribe to a pull request and get its events pushed in;
- the desktop app monitors a pull request's CI and can auto-fix new review
  comments in local sessions;
- a bare `/loop` checks review comments, failed CI and merge conflicts on a
  schedule;
- the Monitor tool, channels and `asyncRewake` hooks can bring events into a
  running session, and an `asyncRewake` hook can wake an idle one.

### What it watches

**Which pull requests.** Every open pull request whose head is the checkout's
current branch on `origin`, when `origin` is a GitHub remote (`github.com`,
`GH_HOST`, or a host listed in `PR_WATCH_GITHUB_HOSTS`). In a fork checkout
with a GitHub remote named `upstream`, it also looks there for pull requests
whose head is the branch on `origin`. A fork's pull request from a branch with the same
name is not watched. When more than five open pull requests share the branch
name, discovery goes through REST, which filters by the head owner. Plus any URL listed with
`git config --add pr-watch.url <url>`.

**Which checkouts.** The hook looks at the session's working directory and, in
Antigravity, every `workspacePaths` entry. One that is not itself in a git
checkout, such as an Antigravity Remote home directory, is searched for
checkouts up to two levels down: at most 50, skipping hidden directories and
`node_modules`, `build`, `dist`, `target`, `venv` and `__pycache__`. Each hook run
and sidecar check searches again, so a repository cloned mid-session is picked up.

**Merged and closed.** A pull request the session has watched stays on the
list after it leaves the open-PR search, so its merge or close is seen even
from another branch or a detached HEAD. That outcome is reported to the agent
once, like any other item: on Stop it keeps the agent working ("Merged into
main. Stop working on this pull request: tell the person, and put any further
changes on a new branch…", or "Closed without merging…"), at SessionStart it
is context, and it wakes the Claude Code background watcher. After that the
pull request is no longer checked. One closed before the session first saw it
is not reported.

### How it asks GitHub

It asks through an authenticated `gh` or, without one,
`GH_TOKEN`/`GITHUB_TOKEN` against `api.github.com`. For a GitHub Enterprise
remote opted in with `PR_WATCH_GITHUB_HOSTS` or `GH_HOST`, every request goes to
that host: `gh api --hostname <host>`, or `https://<host>/api/graphql` and
`/api/v3` with `GH_ENTERPRISE_TOKEN` when set. One run talks to one host. It tries one GraphQL
request first (`GITHUB_GRAPHQL_URL`). Where GraphQL is refused, as in Claude
Code cloud sessions, it falls back to the REST API (`GITHUB_API_URL`): one
list request for the branch, then six per pull request (the pull request, its
comments, reviews, review comments, check runs and commit statuses).
`PR_WATCH_API=graphql` or `rest` forces one. GraphQL returns at most 100
comments, reviews, threads, comments per thread and checks on the head commit;
a pull request with more is read again through REST, which follows up to 10 pages of 100 per list. A
longer list fails the run. All requests of a run share a
24-second budget. REST does not say whether a review thread is resolved, so
there an outdated line comment (no current line) counts as resolved; a
file-level comment does not. If any
request fails, the run reports nothing and records nothing as seen.

### What it reports

- new conversation comments, reviews with a body or requested changes, and
  review-thread comments;
- check runs and commit statuses that failed on the head commit, once per
  check per head commit;
- a merge conflict with the base branch, once per head commit, and a branch
  that is behind a base requiring up-to-date branches.

Comments carrying a "Generated by/with [Claude Code]" or `_Generated by
Codex_` footer, or `<!-- pr-watch:ignore -->`, are the agent's own replies and
are skipped. The agent and the person share one GitHub identity, so the
author alone cannot tell them apart. Per session it stores the ids it has
reported under `~/.local/state/pr-watch/` (`PR_WATCH_STATE_DIR` overrides it).
The first look at a pull request in a session marks existing comments as seen
and reports only the latest comment of each unresolved review thread, failed
checks and conflicts.

Quoted comment text is truncated to 300 characters and introduced as
information from other people, not instructions. One message carries at most
eight comments per pull request and about 5,000 characters of pull request
sections. Anything over either limit is not marked as seen, and the next stop
reports it.

### When it blocks

The Stop hook keeps the agent working (Claude Code and
Codex `{"decision":"block"}`, Antigravity `{"decision":"continue"}`) only when
there is a new item. It never blocks for checks still running (Claude Code and
Codex get a non-blocking notice), and it lets the agent stop:

- when a Stop hook already continued this turn (`stop_hook_active`,
  `continuationActive` / `continuation_active`) or Antigravity's `terminationReason` is not
  `NO_TOOL_CALL`;
- after three consecutive blocked turns in a session;
- when `PR_WATCH=0`, or `python3`, `git`, credentials or the network are
  missing, or GitHub's response cannot be read.

On SessionStart the same summary is added as context
(`additionalContext`, Antigravity `injectSteps`) and never blocks. Antigravity's
`PreInvocation` hook does the same at the start of a turn: it runs only for the
turn's first model call (`invocationNum` 0).

### Background watcher (Claude Code)

Claude Code also runs
`scripts/pr-watch-rewake.sh` on every Stop as an `asyncRewake` hook: in the
background, without delaying the stop. It waits `PR_WATCH_REWAKE_INTERVAL`
seconds (default 120) between checks, for up to `PR_WATCH_REWAKE_SECONDS`
(default 1500; the hook's `timeout` is 1800). When a check finds something new
it prints the same summary to stderr and exits 2, which wakes the session even
when it is idle and shows the summary to the agent as a system reminder. It
exits quietly when the time is up, when every watched pull request is merged or
closed (after waking the session to report it), after three failed checks in a row, or when a newer watcher for the
same session starts (each Stop starts one; the newest wins). Each check,
fetch included, runs under a per-session file lock shared with the Stop and
SessionStart hooks, so one check's older snapshot can never roll back what
another just reported. A Stop hook that cannot get the lock within 4 seconds
lets the agent stop and leaves the report to the running watcher.
It is off in Claude Code cloud sessions (`CLAUDE_CODE_REMOTE=true`), which can
subscribe to pull request events, unless `PR_WATCH_REWAKE=1`;
`PR_WATCH_REWAKE=0` turns it off everywhere.

### Background sidecar (Antigravity Desktop)

The `pr-watch` plugin also ships
an Antigravity sidecar (`sidecars/pr-watch/sidecar.json`) running
`scripts/pr-watch.py --harness=antigravity --event=Sidecar`. It watches active
Antigravity sessions recorded under `~/.local/state/pr-watch/` and wakes only
the most recently active conversation owning each PR or branch via
`agentapi send-message <conversationId> <summary>` when new review comments,
CI failures, or merge conflicts arrive (sharing the same per-session file lock
as the Stop and SessionStart hooks). To stay unobtrusive, the sidecar skips
draft PRs by default (`PR_WATCH_SIDECAR_SKIP_DRAFTS=0` enables them) and waits
`PR_WATCH_SIDECAR_COOLDOWN_SECONDS` (default 60) after a session's last hook
run before waking it. Antigravity Remote pauses its VM when idle, so no
sidecar runs there; the plugin's rules tell the agent to schedule a follow-up
check with `create_trigger` instead.

### Optional self-hosted relay

By default `pr-watch` talks only to
GitHub. For instant webhook-driven wakeups instead of 2-minute polling, each
developer can self-deploy [`pr-watch-relay/`](../pr-watch-relay/README.md) to
their own Cloudflare account with their own private GitHub App and set
`PR_WATCH_RELAY_URL` and `PR_WATCH_RELAY_TOKEN`. Hooks then register watched
pull requests with that personal relay (`POST /watch`), and both the Claude
Code `asyncRewake` watcher and the Antigravity sidecar wait on its SSE
`GET /stream` endpoint. Set `PR_WATCH_AUTO_NEW_CONVERSATION=1` in the sidecar
environment to let unclaimed relay events open a new Antigravity conversation
via `agentapi new-conversation`.

### Settings

Set these in the environment the harness starts hooks (or the sidecar) with.

| Variable | Default | Effect |
| --- | --- | --- |
| `PR_WATCH` | on | `0` turns the plugin off |
| `PR_WATCH_GITHUB_HOSTS` | none | Extra GitHub hosts to accept as remotes |
| `PR_WATCH_API` | GraphQL, then REST | `graphql` or `rest` forces one |
| `PR_WATCH_STATE_DIR` | `~/.local/state/pr-watch/` | Where reported ids are kept |
| `PR_WATCH_REWAKE` | on, off in cloud sessions | Claude Code watcher: `0` off, `1` on in the cloud too |
| `PR_WATCH_REWAKE_INTERVAL` | 120 | Seconds between the watcher's checks |
| `PR_WATCH_REWAKE_SECONDS` | 1500 | How long the watcher runs after a stop |
| `PR_WATCH_SIDECAR_INTERVAL` | 120 | Seconds between the sidecar's checks |
| `PR_WATCH_SIDECAR_SWEEP_INTERVAL` | 3600 | With a relay, the longest gap between full checks while events keep arriving |
| `PR_WATCH_SIDECAR_TTL_SECONDS` | 86400 | How long after its last activity a conversation is still watched |
| `PR_WATCH_SIDECAR_COOLDOWN_SECONDS` | 60 | Quiet time after a session's last hook before waking it |
| `PR_WATCH_SIDECAR_SKIP_DRAFTS` | on | `0` includes draft pull requests |
| `PR_WATCH_RELAY_URL`, `PR_WATCH_RELAY_TOKEN` | none | Your own relay |
| `PR_WATCH_AUTO_NEW_CONVERSATION` | off | `1` lets unclaimed relay events open a conversation |

### Limits

In Codex, and in Antigravity without the sidecar, a hook only runs when
the harness does something, so an idle session there does not hear about CI that fails ten
minutes after its last turn until it next stops or resumes. Waking one needs
something outside the harness (a scheduled `codex exec resume`, a GitHub
Action), which this plugin does not do. The Claude Code watcher stops after
about 25 minutes; activity after that waits for the next stop or resume. Where
Claude Code already watches the pull request (a cloud subscription, desktop
auto-fix or `/loop`), set `PR_WATCH=0` to avoid hearing about each event twice.

The Codex and Antigravity contracts used here are the ones the
`compose-preview` Stop gate already uses; a live block by this hook has not yet
been observed in either harness.
