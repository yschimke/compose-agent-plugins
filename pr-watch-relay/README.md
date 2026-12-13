# PR Watch Relay

A zero-dependency Cloudflare Worker + Durable Object that receives signed GitHub
App webhooks and pushes pull request events in real time (over SSE or pull) to
`pr-watch` hooks, Claude Code `asyncRewake`, and the Antigravity `pr-watch`
sidecar.

## Deploy

1. Deploy the worker with Wrangler:

   ```sh
   cd pr-watch-relay
   npx wrangler deploy
   ```

2. Generate a bearer token for your agents and store it as a Worker secret:

   ```sh
   openssl rand -hex 32 | npx wrangler secret put PR_WATCH_RELAY_TOKEN
   ```

3. Register a private GitHub App using one of:
   - Visit `https://<your-worker>.workers.dev/setup` in a browser and click
     **Create GitHub App** (uses the embedded manifest pointed at your worker's
     `/webhook` URL).
   - Or create a GitHub App manually using [`github-app-manifest.json`](github-app-manifest.json)
     as a reference for permissions and subscribed events.

4. Save the GitHub App's webhook secret to the Worker:

   ```sh
   npx wrangler secret put GITHUB_WEBHOOK_SECRET
   ```

5. Install the GitHub App on the repositories you want your agents to monitor.

## Configure agents

Set two environment variables wherever your agents run (shell profile, desktop
environment, or Antigravity Remote Agents settings):

```sh
export PR_WATCH_RELAY_URL="https://<your-worker>.workers.dev"
export PR_WATCH_RELAY_TOKEN="<the token from step 2>"
```

When `PR_WATCH_RELAY_URL` is unset, `pr-watch` falls back to polling GitHub
directly via `gh` / `GITHUB_TOKEN`.

## API

- `GET /health` — liveness probe (`{"ok": true}`).
- `GET /setup` — one-click GitHub App manifest registration form.
- `POST /webhook` — signed GitHub webhook receiver (`X-Hub-Signature-256`).
- `POST /watch` — register a session's watched PR URLs and branches (Bearer auth).
- `DELETE /watch?session_id=...` — unregister a session (Bearer auth).
- `GET /events?session_id=...&after=<seq>` — pull queued events (Bearer auth).
- `GET /stream?session_id=...` or `GET /stream?harness=antigravity` — live SSE
  event stream (Bearer auth).
- `POST /ack` — advance a session's acknowledged sequence number (Bearer auth).
