/**
 * Cloudflare Worker entrypoint for pr-watch-relay.
 *
 * Receives signed GitHub App webhooks at POST /webhook, normalizes them, and
 * routes them to the PrWatchHub Durable Object for /events and /stream clients.
 */

import {
  normalizeWebhookEvent,
  timingSafeEqualString,
  verifyWebhookSignature,
} from "./github.mjs";

export { PrWatchHub } from "./durable-object.mjs";

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8" },
  });
}

function isAuthorized(request, env) {
  const expected = env?.PR_WATCH_RELAY_TOKEN;
  if (!expected) {
    return false;
  }
  const auth = request.headers.get("Authorization") || "";
  if (!auth.startsWith("Bearer ")) {
    return false;
  }
  return timingSafeEqualString(auth.slice("Bearer ".length).trim(), expected);
}

function hubStub(env) {
  const id = env.PR_WATCH_HUB.idFromName("global");
  return env.PR_WATCH_HUB.get(id);
}

function renderSetupPage(origin) {
  const manifest = {
    name: "PR Watch Relay",
    url: origin,
    hook_attributes: {
      url: `${origin}/webhook`,
      active: true,
    },
    redirect_url: `${origin}/setup/done`,
    public: false,
    default_permissions: {
      pull_requests: "read",
      checks: "read",
      statuses: "read",
      issues: "read",
      contents: "read",
    },
    default_events: [
      "pull_request",
      "pull_request_review",
      "pull_request_review_comment",
      "issue_comment",
      "check_run",
      "check_suite",
      "status",
      "push",
    ],
  };
  const escaped = JSON.stringify(manifest).replace(/&/g, "&amp;").replace(/"/g, "&quot;");
  return `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>PR Watch Relay — GitHub App Setup</title></head>
<body style="font-family: system-ui, sans-serif; max-width: 640px; margin: 3rem auto; padding: 0 1rem;">
  <h1>PR Watch Relay</h1>
  <p>Click below to register a private GitHub App pointed at <code>${origin}/webhook</code>.</p>
  <form action="https://github.com/settings/apps/new" method="post">
    <input type="hidden" name="manifest" value="${escaped}">
    <button type="submit" style="padding: 0.6rem 1.2rem; font-size: 1rem;">Create GitHub App</button>
  </form>
  <p>After creating the app, copy its webhook secret into <code>wrangler secret put GITHUB_WEBHOOK_SECRET</code>
  and install the app on the repositories you want your agents to watch.</p>
</body>
</html>`;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "GET" && url.pathname === "/health") {
      return jsonResponse({ ok: true, service: "pr-watch-relay" });
    }

    if (request.method === "GET" && url.pathname === "/setup") {
      return new Response(renderSetupPage(url.origin), {
        status: 200,
        headers: { "content-type": "text/html; charset=utf-8" },
      });
    }

    if (request.method === "POST" && url.pathname === "/webhook") {
      const rawBody = await request.text();
      const signature = request.headers.get("X-Hub-Signature-256") || "";
      const valid = await verifyWebhookSignature(rawBody, signature, env?.GITHUB_WEBHOOK_SECRET);
      if (!valid) {
        return jsonResponse({ error: "invalid webhook signature" }, 401);
      }
      const eventName = request.headers.get("X-GitHub-Event") || "";
      const deliveryId = request.headers.get("X-GitHub-Delivery") || "";
      if (eventName === "ping") {
        return jsonResponse({ ok: true, pong: true });
      }
      let payload;
      try {
        payload = JSON.parse(rawBody);
      } catch {
        return jsonResponse({ error: "invalid json" }, 400);
      }
      const events = normalizeWebhookEvent(eventName, payload, deliveryId);
      if (events.length === 0) {
        return jsonResponse({ accepted: 0, ignored: true });
      }
      const stub = hubStub(env);
      return stub.fetch(
        new Request("https://hub.internal/internal/ingest", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({ events }),
        }),
      );
    }

    if (
      url.pathname === "/watch" ||
      url.pathname === "/events" ||
      url.pathname === "/ack" ||
      url.pathname === "/stream"
    ) {
      if (!isAuthorized(request, env)) {
        return jsonResponse({ error: "unauthorized" }, 401);
      }
      return hubStub(env).fetch(request);
    }

    return jsonResponse({ error: "not found" }, 404);
  },
};
