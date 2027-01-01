# PR Watch Relay (Self-Hosted)

A zero-dependency Cloudflare Worker + Durable Object that you deploy to **your
own** Cloudflare account and pair with **your own** private GitHub App. There
is no shared relay server and no hardcoded URL in `pr-watch`—your webhook
payloads, repository names, and review comments stay strictly between GitHub,
your Worker, and your own agents.

## Security model

- **No shared infrastructure:** Every developer deploys their own Worker +
  Durable Object (fits comfortably on Cloudflare Workers' free tier).
- **Private GitHub App (read-only):** Only subscribes to PR, review, check,
  status, and push events; never requests write permissions.
- **Auto-locking setup:** `GET /setup` and `GET /setup/done` are only active
  before `GITHUB_WEBHOOK_SECRET` is configured. Once you set that secret, both
  routes return `404`.
- **Signed webhooks + Bearer auth:** Every webhook is verified with
  `X-Hub-Signature-256` (constant-time HMAC-SHA256) and every agent route
  requires `Authorization: Bearer <PR_WATCH_RELAY_TOKEN>`.

## Self-deploy

### Option A: One-click deploy to your Cloudflare account

Open [Deploy to Cloudflare Workers](https://deploy.workers.cloudflare.com/?url=https://github.com/yschimke/compose-agent-plugins/tree/main/pr-watch-relay),
deploy the Worker to your own account, then continue at step 2 below.

### Option B: Deploy with Wrangler CLI

1. Clone this repository and deploy the Worker to your Cloudflare account:

   ```sh
   cd pr-watch-relay
   npx wrangler deploy
   ```

2. Open `https://<your-worker>.workers.dev/setup` in your browser:
   - Choose a unique GitHub App name (for example, `<your-handle>-pr-watch`)
     and optionally an organization.
   - Click **Create Private GitHub App**.
   - GitHub redirects back to `/setup/done`, which exchanges the one-time
     manifest code and displays your generated webhook secret once (without
     storing or logging it) along with the exact commands to finish setup.

3. Save your secrets on your Worker (setting `GITHUB_WEBHOOK_SECRET` also
   disables `/setup`):

   ```sh
   printf '%s' '<webhook-secret-from-setup>' | npx wrangler secret put GITHUB_WEBHOOK_SECRET
   openssl rand -hex 32 | npx wrangler secret put PR_WATCH_RELAY_TOKEN
   ```

4. Install your private GitHub App on the repositories you want to watch (using
   the link shown on `/setup/done`).

5. Point your agents at **your** Worker:

   ```sh
   export PR_WATCH_RELAY_URL="https://<your-worker>.workers.dev"
   export PR_WATCH_RELAY_TOKEN="<the token from step 3>"
   ```

When `PR_WATCH_RELAY_URL` is unset, `pr-watch` never talks to any relay and
falls back to polling GitHub directly via `gh` / `GITHUB_TOKEN`.

## API

- `GET /health` — liveness probe (`{"ok": true, "configured": true|false}`).
- `GET /setup` — one-click private GitHub App manifest form (disabled once
  `GITHUB_WEBHOOK_SECRET` is set).
- `GET /setup/done?code=...` — exchanges GitHub's manifest conversion code and
  displays the one-time setup commands (disabled once `GITHUB_WEBHOOK_SECRET`
  is set).
- `POST /webhook` — signed GitHub webhook receiver (`X-Hub-Signature-256`).
- `POST /watch` — register a session's watched PR URLs and branches (Bearer auth).
- `DELETE /watch?session_id=...` — unregister a session (Bearer auth).
- `GET /events?session_id=...&after=<seq>` — pull queued events (Bearer auth).
- `GET /stream?session_id=...` or `GET /stream?harness=antigravity` — live SSE
  event stream (Bearer auth). With neither parameter, it streams every event,
  including two that session and harness streams leave out: `pr_opened` (a pull
  request was opened or marked ready for review) and `review_requested` (a
  comment has the line `/<name> review`; the name is in `reviewer`). Anyone who
  can comment can send the second one, so check who wrote the comment. Add `after=<seq>` to get what
  you missed first.
- `POST /ack` — advance a session's acknowledged sequence number (Bearer auth).
