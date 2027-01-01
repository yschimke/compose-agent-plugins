import test from "node:test";
import assert from "node:assert/strict";
import crypto from "node:crypto";

import worker, { PrWatchHub } from "../pr-watch-relay/src/index.mjs";
import { normalizeWebhookEvent, verifyWebhookSignature } from "../pr-watch-relay/src/github.mjs";

function makeMemoryStorage() {
  const store = new Map();
  return {
    async get(keys) {
      if (Array.isArray(keys)) {
        const result = new Map();
        for (const key of keys) {
          if (store.has(key)) {
            result.set(key, structuredClone(store.get(key)));
          }
        }
        return result;
      }
      return store.has(keys) ? structuredClone(store.get(keys)) : undefined;
    },
    async put(entries) {
      for (const [key, value] of Object.entries(entries)) {
        store.set(key, structuredClone(value));
      }
    },
  };
}

function makeEnv({ webhookSecret = "whsec_test", relayToken = "tok_test" } = {}) {
  const hub = new PrWatchHub({ storage: makeMemoryStorage() }, {});
  return {
    GITHUB_WEBHOOK_SECRET: webhookSecret,
    PR_WATCH_RELAY_TOKEN: relayToken,
    PR_WATCH_HUB: {
      idFromName: () => "global",
      get: () => ({
        fetch: (request) => hub.fetch(request),
      }),
    },
  };
}

function signBody(body, secret) {
  return "sha256=" + crypto.createHmac("sha256", secret).update(body).digest("hex");
}

test("verifyWebhookSignature accepts valid HMAC-SHA256 and rejects invalid", async () => {
  const body = JSON.stringify({ hello: "world" });
  const sig = signBody(body, "secret-1");
  assert.equal(await verifyWebhookSignature(body, sig, "secret-1"), true);
  assert.equal(await verifyWebhookSignature(body, sig, "wrong-secret"), false);
  assert.equal(await verifyWebhookSignature(body, "sha256=deadbeef", "secret-1"), false);
  assert.equal(await verifyWebhookSignature(body, "", "secret-1"), false);
});

test("normalizeWebhookEvent handles CI failures, review comments, agent markers, and base pushes", () => {
  const checkEvents = normalizeWebhookEvent(
    "check_run",
    {
      action: "completed",
      repository: { full_name: "yschimke/compose-agent-plugins" },
      check_run: {
        name: "validate",
        conclusion: "failure",
        head_sha: "abcdef1234567",
        html_url: "https://github.com/yschimke/compose-agent-plugins/runs/99",
        pull_requests: [{ number: 42, head: { ref: "agent/fix", sha: "abcdef1234567" } }],
      },
    },
    "deliv-1",
  );
  assert.equal(checkEvents.length, 1);
  assert.equal(checkEvents[0].kind, "ci_failed");
  assert.equal(checkEvents[0].pr_number, 42);
  assert.equal(checkEvents[0].pr_url, "https://github.com/yschimke/compose-agent-plugins/pull/42");

  // Passing check runs are ignored.
  const okCheck = normalizeWebhookEvent("check_run", {
    action: "completed",
    repository: { full_name: "yschimke/compose-agent-plugins" },
    check_run: { name: "validate", conclusion: "success", pull_requests: [{ number: 42 }] },
  });
  assert.equal(okCheck.length, 0);

  // Agent-authored comments are filtered out.
  const agentComment = normalizeWebhookEvent("issue_comment", {
    action: "created",
    repository: { full_name: "yschimke/compose-agent-plugins" },
    issue: { number: 42, pull_request: { html_url: "https://github.com/yschimke/compose-agent-plugins/pull/42" } },
    comment: { user: { login: "yschimke" }, body: "Fixed! <!-- pr-watch:ignore -->" },
  });
  assert.equal(agentComment.length, 0);

  // Human review comments are emitted.
  const reviewComment = normalizeWebhookEvent("pull_request_review_comment", {
    action: "created",
    repository: { full_name: "yschimke/compose-agent-plugins" },
    pull_request: {
      number: 42,
      html_url: "https://github.com/yschimke/compose-agent-plugins/pull/42",
      head: { ref: "agent/fix", sha: "abcdef1234567" },
    },
    comment: {
      user: { login: "reviewer" },
      path: "src/foo.py",
      line: 18,
      body: "Please add a unit test here.",
    },
  });
  assert.equal(reviewComment.length, 1);
  assert.equal(reviewComment[0].kind, "review_comment");
  assert.match(reviewComment[0].summary, /@reviewer on src\/foo\.py:18/);

  // Push to default branch emits base_pushed.
  const basePush = normalizeWebhookEvent("push", {
    ref: "refs/heads/main",
    after: "11223344",
    repository: { full_name: "yschimke/compose-agent-plugins", default_branch: "main" },
  });
  assert.equal(basePush.length, 1);
  assert.equal(basePush[0].kind, "base_pushed");
});

test("opened and ready pull requests reach unfiltered listeners only", async () => {
  const env = makeEnv();
  const auth = { Authorization: "Bearer tok_test", "content-type": "application/json" };
  const call = (path, init = {}) =>
    worker.fetch(new Request(`https://relay.example${path}`, { headers: auth, ...init }), env);
  const url = "https://github.com/o/r/pull/7";
  await call("/watch", {
    method: "POST",
    body: JSON.stringify({
      session_id: "s1",
      harness: "antigravity",
      prs: [url],
      branches: [{ repo: "o/r", branch: "agent/x" }],
    }),
  });

  for (const action of ["opened", "ready_for_review", "edited", "synchronize"]) {
    const body = JSON.stringify({
      action,
      repository: { full_name: "o/r" },
      pull_request: { number: 7, html_url: url, head: { ref: "agent/x", sha: "abc" } },
    });
    await call("/webhook", {
      method: "POST",
      headers: { "X-GitHub-Event": "pull_request", "X-Hub-Signature-256": signBody(body, "whsec_test") },
      body,
    });
  }

  const kinds = async (query) => (await (await call(`/events?${query}`)).json()).events.map((e) => e.kind);
  assert.deepEqual(await kinds(""), ["pr_opened", "pr_opened", "pr_updated"]);
  assert.deepEqual(await kinds("after=2"), ["pr_updated"]);
  assert.deepEqual(await kinds("session_id=s1"), ["pr_updated"]);
  assert.deepEqual(await kinds("harness=antigravity&unclaimed=true"), ["pr_updated"]);
  assert.deepEqual(await kinds("harness=other&unclaimed=true"), []);
});

test("a comment that asks for a review reaches unfiltered listeners, also from an agent", async () => {
  const env = makeEnv();
  const auth = { Authorization: "Bearer tok_test", "content-type": "application/json" };
  const call = (path, init = {}) =>
    worker.fetch(new Request(`https://relay.example${path}`, { headers: auth, ...init }), env);
  await call("/watch", {
    method: "POST",
    body: JSON.stringify({ session_id: "s1", harness: "claude", prs: ["https://github.com/o/r/pull/7"] }),
  });
  const footer = "\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_";
  for (const text of [
    "/antigravity review",
    `Fixed both.\r\n/antigravity review\r\n${footer}`,
    "Comment /antigravity review when ready",
    `Just a note${footer}`,
  ]) {
    const body = JSON.stringify({
      action: "created",
      repository: { full_name: "o/r" },
      issue: { number: 7, pull_request: {} },
      comment: { body: text, user: { login: "alice" } },
    });
    await call("/webhook", {
      method: "POST",
      headers: { "X-GitHub-Event": "issue_comment", "X-Hub-Signature-256": signBody(body, "whsec_test") },
      body,
    });
  }
  const events = async (query) => (await (await call(`/events?${query}`)).json()).events;
  const all = await events("");
  assert.deepEqual(all.map((e) => e.kind), ["review_requested", "review_requested", "comment"]);
  assert.equal(all[1].reviewer, "antigravity");
  assert.deepEqual((await events("session_id=s1")).map((e) => e.kind), ["comment"]);
});

test("worker end-to-end: /watch, signed /webhook, /events, /ack, and /stream SSE", async () => {
  const env = makeEnv();

  // Unauthorized request rejected.
  const unauth = await worker.fetch(new Request("https://relay.test/events"), env);
  assert.equal(unauth.status, 401);

  // Health works without auth; /setup is locked once GITHUB_WEBHOOK_SECRET is configured.
  const health = await worker.fetch(new Request("https://relay.test/health"), env);
  assert.equal(health.status, 200);
  const setupLocked = await worker.fetch(new Request("https://relay.test/setup"), env);
  assert.equal(setupLocked.status, 404);

  // Register an Antigravity session watch.
  const watchRes = await worker.fetch(
    new Request("https://relay.test/watch", {
      method: "POST",
      headers: {
        Authorization: "Bearer tok_test",
        "content-type": "application/json",
      },
      body: JSON.stringify({
        session_id: "conv-123",
        harness: "antigravity",
        prs: ["https://github.com/yschimke/compose-agent-plugins/pull/77"],
        branches: [{ repo: "yschimke/compose-agent-plugins", branch: "agent/pr-watch" }],
      }),
    }),
    env,
  );
  assert.equal(watchRes.status, 200);

  // Open an SSE stream for harness=antigravity before delivering a webhook.
  const streamRes = await worker.fetch(
    new Request("https://relay.test/stream?harness=antigravity", {
      headers: { Authorization: "Bearer tok_test" },
    }),
    env,
  );
  assert.equal(streamRes.status, 200);
  const reader = streamRes.body.getReader();
  const decoder = new TextDecoder();

  // First chunk is the connected comment.
  const first = await reader.read();
  assert.match(decoder.decode(first.value), /: connected/);

  // Deliver a signed webhook for PR #77.
  const webhookBody = JSON.stringify({
    action: "completed",
    repository: { full_name: "yschimke/compose-agent-plugins" },
    check_run: {
      name: "ci",
      conclusion: "failure",
      head_sha: "99887766",
      pull_requests: [{ number: 77, head: { ref: "agent/pr-watch", sha: "99887766" } }],
    },
  });
  const hookRes = await worker.fetch(
    new Request("https://relay.test/webhook", {
      method: "POST",
      headers: {
        "X-GitHub-Event": "check_run",
        "X-GitHub-Delivery": "d-77",
        "X-Hub-Signature-256": signBody(webhookBody, "whsec_test"),
        "content-type": "application/json",
      },
      body: webhookBody,
    }),
    env,
  );
  assert.equal(hookRes.status, 200);

  // SSE stream immediately receives the event targeting conv-123.
  const second = await reader.read();
  const sseText = decoder.decode(second.value);
  assert.match(sseText, /event: pr_watch/);
  assert.match(sseText, /"conv-123"/);
  await reader.cancel();

  // Pull endpoint also returns the event until acknowledged.
  const eventsRes = await worker.fetch(
    new Request("https://relay.test/events?session_id=conv-123", {
      headers: { Authorization: "Bearer tok_test" },
    }),
    env,
  );
  const eventsBody = await eventsRes.json();
  assert.equal(eventsBody.events.length, 1);
  assert.equal(eventsBody.events[0].seq, 1);

  // Acking seq=1 clears subsequent pulls.
  const ackRes = await worker.fetch(
    new Request("https://relay.test/ack", {
      method: "POST",
      headers: {
        Authorization: "Bearer tok_test",
        "content-type": "application/json",
      },
      body: JSON.stringify({ session_id: "conv-123", seq: 1 }),
    }),
    env,
  );
  assert.equal(ackRes.status, 200);

  const afterAck = await worker.fetch(
    new Request("https://relay.test/events?session_id=conv-123", {
      headers: { Authorization: "Bearer tok_test" },
    }),
    env,
  );
  assert.equal((await afterAck.json()).events.length, 0);
});

test("self-hosted /setup and /setup/done work only before GITHUB_WEBHOOK_SECRET is set", async () => {
  const unconfiguredEnv = makeEnv({ webhookSecret: "", relayToken: "" });

  const setupRes = await worker.fetch(new Request("https://alice-relay.workers.dev/setup"), unconfiguredEnv);
  assert.equal(setupRes.status, 200);
  const setupHtml = await setupRes.text();
  assert.match(setupHtml, /https:\/\/alice-relay\.workers\.dev\/webhook/);
  assert.match(setupHtml, /id="app-name"/);
  assert.match(setupHtml, /id="org-name"/);

  // Mock global fetch for GitHub's manifest conversion endpoint.
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async (url, init) => {
    assert.equal(url, "https://api.github.com/app-manifests/abc123456789/conversions");
    assert.equal(init.method, "POST");
    return new Response(
      JSON.stringify({
        name: "alice-pr-watch",
        html_url: "https://github.com/apps/alice-pr-watch",
        webhook_secret: "whsec_generated_once",
      }),
      { status: 201, headers: { "content-type": "application/json" } },
    );
  };
  try {
    const doneRes = await worker.fetch(
      new Request("https://alice-relay.workers.dev/setup/done?code=abc123456789"),
      unconfiguredEnv,
    );
    assert.equal(doneRes.status, 200);
    const doneHtml = await doneRes.text();
    assert.match(doneHtml, /alice-pr-watch/);
    assert.match(doneHtml, /whsec_generated_once/);
    // The Worker's name, not the app's.
    assert.match(doneHtml, /secret put GITHUB_WEBHOOK_SECRET --name alice-relay</);
    assert.match(doneHtml, /secret put PR_WATCH_RELAY_TOKEN --name alice-relay</);
    assert.match(doneHtml, /https:\/\/github\.com\/apps\/alice-pr-watch\/installations\/new/);
  } finally {
    globalThis.fetch = originalFetch;
  }

  // Once GITHUB_WEBHOOK_SECRET is set, both /setup and /setup/done return 404.
  const configuredEnv = makeEnv({ webhookSecret: "whsec_real" });
  assert.equal(
    (await worker.fetch(new Request("https://alice-relay.workers.dev/setup"), configuredEnv)).status,
    404,
  );
  assert.equal(
    (await worker.fetch(new Request("https://alice-relay.workers.dev/setup/done?code=abc123456789"), configuredEnv))
      .status,
    404,
  );
});
