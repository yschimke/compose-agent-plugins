# PR Watch

Keeps a coding agent driving the pull requests it opens. When the agent stops,
and when a session starts or resumes, a hook asks GitHub about the open pull
requests for the checkout's current branch and reports new review comments,
failed checks and merge conflicts, so the agent handles them instead of
leaving them for you. It is optional and not Compose-specific.

This folder is generated from
[`yschimke/compose-agent-plugins`](https://github.com/yschimke/compose-agent-plugins);
install steps for each harness are in its
[host setup](https://github.com/yschimke/compose-agent-plugins/blob/main/docs/host-setup.md#install-per-host).
How the hooks behave is in its [hooks](https://github.com/yschimke/compose-agent-plugins/blob/main/docs/hooks.md#pr-watch)
doc.

## What it contains

- A Stop hook (`scripts/pr-watch.py`) for Claude Code, Codex and Antigravity.
  It keeps the agent working only when there is something new; it never
  waits for CI that is still running, and it lets the agent stop after three
  blocked turns in a row or when anything about the hook fails.
- A SessionStart hook (`scripts/pr-watch-session-start.sh`) that reports the
  same items as context when a session starts or resumes. In Antigravity, a
  `PreInvocation` hook (`scripts/pr-watch-pre-invocation.sh`) does the same at
  the start of each turn.
- In Claude Code only, a background watcher (`scripts/pr-watch-rewake.sh`, an
  `asyncRewake` Stop hook). After each stop it checks every two minutes for
  about 25 minutes and wakes an idle session when something new arrives. It is
  off in Claude Code cloud sessions, which can subscribe to pull request
  events; `PR_WATCH_REWAKE=0` turns it off, `PR_WATCH_REWAKE=1` turns it on in
  the cloud.
- In Antigravity Desktop, a sidecar (`sidecars/pr-watch/sidecar.json`) runs
  `scripts/pr-watch.py --harness=antigravity --event=Sidecar` in the
  background and wakes idle conversations via `agentapi send-message` when
  new PR activity arrives (or `agentapi new-conversation` for unclaimed relay
  events when `PR_WATCH_AUTO_NEW_CONVERSATION=1`).
- The `pr-watch` skill: how to handle each kind of item.

It needs `python3`, `git`, and either an authenticated `gh` or a `GH_TOKEN` /
`GITHUB_TOKEN` in the environment hooks run with. It discovers pull requests
only for a GitHub `origin`; list a GitHub Enterprise or proxied host in
`PR_WATCH_GITHUB_HOSTS`. When the session starts outside a git checkout, it looks
for checkouts up to two folders down. `PR_WATCH=0` turns it off; the other
settings are listed in
[hooks](https://github.com/yschimke/compose-agent-plugins/blob/main/docs/hooks.md#settings).

For instant webhook-driven wakeups across hosts without trusting any shared
server, self-deploy the optional Cloudflare Worker relay in
[`pr-watch-relay/`](https://github.com/yschimke/compose-agent-plugins/tree/main/pr-watch-relay)
to your own Cloudflare account with your own private GitHub App, then set
`PR_WATCH_RELAY_URL` and `PR_WATCH_RELAY_TOKEN`. Hooks then register watched
pull requests with your relay and both the Claude Code watcher and Antigravity
sidecar listen on its SSE `/stream` endpoint. Without `PR_WATCH_RELAY_URL`,
`pr-watch` talks only to GitHub.

## Data it sends

Requests to GitHub (`api.github.com`, or `GITHUB_GRAPHQL_URL` /
`GITHUB_API_URL`) naming the repository and branch of the checkout: one
GraphQL request per hook run, or, where GraphQL is refused, a few REST
requests per pull request. The Claude Code watcher and Antigravity sidecar
repeat that check every two minutes unless `PR_WATCH_RELAY_URL` is set, in
which case they register the session's watched PRs/branches with your relay
and wait on its SSE stream. It stores the ids of comments it has already
reported under `~/.local/state/pr-watch/`.

## License

Apache-2.0. See [`LICENSE`](LICENSE).
