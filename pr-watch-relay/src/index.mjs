/**
 * Cloudflare Worker entrypoint for pr-watch-relay.
 *
 * Self-hosted per developer: receives signed webhooks from the developer's own
 * private GitHub App at POST /webhook, normalizes them, and routes them to the
 * PrWatchHub Durable Object for /events and /stream clients.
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

function htmlResponse(html, status = 200) {
  return new Response(html, {
    status,
    headers: {
      "content-type": "text/html; charset=utf-8",
      "cache-control": "no-store",
    },
  });
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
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

function buildManifest(origin, appName) {
  return {
    name: appName,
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
}

function renderSetupPage(origin) {
  const defaultManifest = JSON.stringify(buildManifest(origin, "my-pr-watch-relay"));
  return `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>PR Watch Relay — Self-Hosted GitHub App Setup</title></head>
<body style="font-family: system-ui, sans-serif; max-width: 680px; margin: 3rem auto; padding: 0 1rem; line-height: 1.5;">
  <h1>PR Watch Relay — Self-Hosted Setup</h1>
  <p>Register your own private GitHub App pointing at <code>${escapeHtml(origin)}/webhook</code>.
  This page disables itself automatically once <code>GITHUB_WEBHOOK_SECRET</code> is set.</p>

  <label for="app-name" style="display:block; margin-top: 1rem; font-weight: 600;">GitHub App name (must be unique on GitHub)</label>
  <input id="app-name" type="text" value="my-pr-watch-relay" style="width: 100%; padding: 0.5rem; font-size: 1rem; box-sizing: border-box;">

  <label for="org-name" style="display:block; margin-top: 1rem; font-weight: 600;">GitHub Organization (optional — leave blank for personal account)</label>
  <input id="org-name" type="text" placeholder="e.g. my-org" style="width: 100%; padding: 0.5rem; font-size: 1rem; box-sizing: border-box;">

  <form id="manifest-form" action="https://github.com/settings/apps/new" method="post" style="margin-top: 1.25rem;">
    <input id="manifest-input" type="hidden" name="manifest" value="${escapeHtml(defaultManifest)}">
    <button type="submit" style="padding: 0.65rem 1.25rem; font-size: 1rem; cursor: pointer;">Create Private GitHub App</button>
  </form>

  <script>
    const baseManifest = ${defaultManifest.replace(/</g, "\\u003c")};
    const form = document.getElementById("manifest-form");
    const appNameInput = document.getElementById("app-name");
    const orgInput = document.getElementById("org-name");
    const manifestInput = document.getElementById("manifest-input");
    form.addEventListener("submit", () => {
      const name = (appNameInput.value || "").trim() || "my-pr-watch-relay";
      const org = (orgInput.value || "").trim();
      manifestInput.value = JSON.stringify({ ...baseManifest, name });
      form.action = org
        ? "https://github.com/organizations/" + encodeURIComponent(org) + "/settings/apps/new"
        : "https://github.com/settings/apps/new";
    });
  </script>
</body>
</html>`;
}

function renderSetupDonePage(appData, origin) {
  const appUrl = appData?.html_url || "https://github.com/settings/apps";
  const installUrl = appData?.html_url ? `${appData.html_url}/installations/new` : appUrl;
  const webhookSecret = appData?.webhook_secret || "";
  // Without a name, wrangler asks for one outside pr-watch-relay/, and the app's name looks right there.
  const host = new URL(origin).hostname;
  const worker = host.endsWith(".workers.dev") ? host.split(".")[0] : "pr-watch-relay";
  return `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>PR Watch Relay — Finish Setup</title></head>
<body style="font-family: system-ui, sans-serif; max-width: 680px; margin: 3rem auto; padding: 0 1rem; line-height: 1.5;">
  <h1>GitHub App Created</h1>
  <p>Your private GitHub App <strong>${escapeHtml(appData?.name || "")}</strong> is registered.
  This secret is shown once and is <strong>not stored</strong> by the worker.</p>
  <ol>
    <li>Save the webhook secret to your Cloudflare Worker (this also locks <code>/setup</code>):
      <pre style="background:#f4f4f5; padding:0.75rem; overflow-x:auto;">printf '%s' '${escapeHtml(webhookSecret)}' | npx wrangler secret put GITHUB_WEBHOOK_SECRET --name ${escapeHtml(worker)}</pre>
    </li>
    <li>Generate and save your agent bearer token (if you haven't already):
      <pre style="background:#f4f4f5; padding:0.75rem; overflow-x:auto;">openssl rand -hex 32 | npx wrangler secret put PR_WATCH_RELAY_TOKEN --name ${escapeHtml(worker)}</pre>
    </li>
    <li>Install your app on the repositories you want to watch:
      <a href="${escapeHtml(installUrl)}">${escapeHtml(installUrl)}</a>
    </li>
    <li>Configure your agents:
      <pre style="background:#f4f4f5; padding:0.75rem; overflow-x:auto;">export PR_WATCH_RELAY_URL="${escapeHtml(origin)}"
export PR_WATCH_RELAY_TOKEN="&lt;your token&gt;"</pre>
    </li>
  </ol>
</body>
</html>`;
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "GET" && url.pathname === "/health") {
      return jsonResponse({
        ok: true,
        service: "pr-watch-relay",
        configured: Boolean(env?.GITHUB_WEBHOOK_SECRET && env?.PR_WATCH_RELAY_TOKEN),
      });
    }

    if (request.method === "GET" && url.pathname === "/setup") {
      if (env?.GITHUB_WEBHOOK_SECRET) {
        return jsonResponse({ error: "setup disabled: GITHUB_WEBHOOK_SECRET is already configured" }, 404);
      }
      return htmlResponse(renderSetupPage(url.origin));
    }

    if (request.method === "GET" && url.pathname === "/setup/done") {
      if (env?.GITHUB_WEBHOOK_SECRET) {
        return jsonResponse({ error: "setup disabled: GITHUB_WEBHOOK_SECRET is already configured" }, 404);
      }
      const code = url.searchParams.get("code") || "";
      if (!/^[A-Za-z0-9_-]{8,128}$/.test(code)) {
        return jsonResponse({ error: "missing or invalid manifest conversion code" }, 400);
      }
      const apiBase = (env?.GITHUB_API_URL || "https://api.github.com").replace(/\/+$/, "");
      const convertRes = await fetch(`${apiBase}/app-manifests/${encodeURIComponent(code)}/conversions`, {
        method: "POST",
        headers: {
          Accept: "application/vnd.github+json",
          "User-Agent": "pr-watch-relay",
        },
      });
      if (!convertRes.ok) {
        return jsonResponse({ error: "GitHub manifest conversion failed", status: convertRes.status }, 502);
      }
      const appData = await convertRes.json();
      return htmlResponse(renderSetupDonePage(appData, url.origin));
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
