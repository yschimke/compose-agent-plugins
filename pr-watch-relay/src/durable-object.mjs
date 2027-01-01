/**
 * PrWatchHub Durable Object: stores active session watches, buffers normalized
 * GitHub PR events, and fans them out in real time over SSE (/stream) or pull (/events).
 */

const MAX_EVENTS = 500;
const WATCH_TTL_MS = 24 * 60 * 60 * 1000;
const HEARTBEAT_MS = 25 * 1000;

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8" },
  });
}

function normalizePrUrl(url) {
  if (typeof url !== "string") {
    return null;
  }
  const match = url.trim().match(/^https:\/\/[^/]+\/([^/]+\/[^/]+)\/pull\/([0-9]+)/i);
  if (!match) {
    return null;
  }
  return {
    url: `https://github.com/${match[1].toLowerCase()}/pull/${match[2]}`,
    repo: match[1].toLowerCase(),
    number: Number(match[2]),
  };
}

// Only listeners with no session or harness get these, such as a reviewer of pull requests. The
// session that opened a pull request or asked for a review knows already, and a new one must not
// start for each.
function isForSessions(event) {
  return event.kind !== "pr_opened" && event.kind !== "review_requested";
}

function matchesWatch(event, watch) {
  if (!isForSessions(event)) {
    return false;
  }
  const eventRepo = (event.repo || "").toLowerCase();
  const eventUrl = event.pr_url ? normalizePrUrl(event.pr_url)?.url : null;
  const eventBranch = event.branch || null;

  if (eventUrl && watch.prs.includes(eventUrl)) {
    return true;
  }
  if (event.kind === "base_pushed") {
    // Notify any watch that tracks a PR or branch in this repository so it can check mergeable state.
    if (watch.repos.includes(eventRepo)) {
      return true;
    }
  }
  if (eventBranch) {
    for (const target of watch.branches) {
      if (target.repo === eventRepo && target.branch === eventBranch) {
        return true;
      }
    }
  }
  return false;
}

export class PrWatchHub {
  constructor(state, env) {
    this.state = state;
    this.env = env;
    this.loaded = false;
    this.nextSeq = 1;
    this.events = [];
    this.watches = new Map();
    this.acks = new Map();
    this.streams = new Set();
  }

  async ensureLoaded() {
    if (this.loaded) {
      return;
    }
    const stored = await this.state.storage.get(["nextSeq", "events", "watches", "acks"]);
    if (typeof stored.get("nextSeq") === "number") {
      this.nextSeq = stored.get("nextSeq");
    }
    if (Array.isArray(stored.get("events"))) {
      this.events = stored.get("events");
    }
    const rawWatches = stored.get("watches");
    if (rawWatches && typeof rawWatches === "object") {
      for (const [key, value] of Object.entries(rawWatches)) {
        this.watches.set(key, value);
      }
    }
    const rawAcks = stored.get("acks");
    if (rawAcks && typeof rawAcks === "object") {
      for (const [key, value] of Object.entries(rawAcks)) {
        this.acks.set(key, value);
      }
    }
    this.pruneExpiredWatches();
    this.loaded = true;
  }

  pruneExpiredWatches() {
    const cutoff = Date.now() - WATCH_TTL_MS;
    for (const [sessionId, watch] of this.watches.entries()) {
      if ((watch.updated_at || 0) < cutoff) {
        this.watches.delete(sessionId);
      }
    }
  }

  async persist() {
    await this.state.storage.put({
      nextSeq: this.nextSeq,
      events: this.events,
      watches: Object.fromEntries(this.watches.entries()),
      acks: Object.fromEntries(this.acks.entries()),
    });
  }

  matchingEventsFor(filter, afterSeq) {
    const results = [];
    for (const event of this.events) {
      if (event.seq <= afterSeq) {
        continue;
      }
      if (filter.sessionId) {
        const watch = this.watches.get(filter.sessionId);
        if (!watch || !matchesWatch(event, watch)) {
          continue;
        }
        results.push({ ...event, session_id: filter.sessionId, harness: watch.harness });
      } else if (filter.harness) {
        const matchedSessions = [];
        for (const watch of this.watches.values()) {
          if (watch.harness === filter.harness && matchesWatch(event, watch)) {
            matchedSessions.push(watch.session_id);
          }
        }
        if (matchedSessions.length > 0) {
          results.push({ ...event, session_ids: matchedSessions, harness: filter.harness });
        } else if (filter.includeUnclaimed && !this.isClaimed(event)) {
          results.push({ ...event, session_ids: [], unclaimed: true });
        }
      } else if (filter.includeUnclaimed) {
        if (!this.isClaimed(event)) {
          results.push({ ...event, session_ids: [], unclaimed: true });
        }
      } else {
        results.push(event);
      }
    }
    return results;
  }

  isClaimed(event) {
    if (!isForSessions(event)) {
      return true;
    }
    for (const watch of this.watches.values()) {
      if (matchesWatch(event, watch)) {
        return true;
      }
    }
    return false;
  }

  broadcast(events) {
    if (this.streams.size === 0 || events.length === 0) {
      return;
    }
    const encoder = new TextEncoder();
    for (const client of Array.from(this.streams)) {
      for (const event of events) {
        let payload = null;
        if (client.sessionId) {
          const watch = this.watches.get(client.sessionId);
          if (watch && matchesWatch(event, watch)) {
            payload = { ...event, session_id: client.sessionId, harness: watch.harness };
          }
        } else if (client.harness) {
          const matchedSessions = [];
          for (const watch of this.watches.values()) {
            if (watch.harness === client.harness && matchesWatch(event, watch)) {
              matchedSessions.push(watch.session_id);
            }
          }
          if (matchedSessions.length > 0) {
            payload = { ...event, session_ids: matchedSessions, harness: client.harness };
          } else if (client.includeUnclaimed && !this.isClaimed(event)) {
            payload = { ...event, session_ids: [], unclaimed: true };
          }
        } else {
          payload = event;
        }
        if (!payload) {
          continue;
        }
        const chunk = `id: ${event.seq}\nevent: pr_watch\ndata: ${JSON.stringify(payload)}\n\n`;
        try {
          client.controller.enqueue(encoder.encode(chunk));
        } catch {
          this.streams.delete(client);
        }
      }
    }
  }

  async fetch(request) {
    await this.ensureLoaded();
    const url = new URL(request.url);

    if (request.method === "POST" && url.pathname === "/internal/ingest") {
      const body = await request.json();
      const incoming = Array.isArray(body?.events) ? body.events : [];
      const stored = [];
      for (const item of incoming) {
        const record = { ...item, seq: this.nextSeq++ };
        this.events.push(record);
        stored.push(record);
      }
      if (this.events.length > MAX_EVENTS) {
        this.events = this.events.slice(-MAX_EVENTS);
      }
      await this.persist();
      this.broadcast(stored);
      return jsonResponse({ accepted: stored.length, next_seq: this.nextSeq });
    }

    if (request.method === "POST" && url.pathname === "/watch") {
      const body = await request.json();
      const sessionId = typeof body?.session_id === "string" ? body.session_id.trim() : "";
      if (!sessionId) {
        return jsonResponse({ error: "session_id is required" }, 400);
      }
      const harness = typeof body?.harness === "string" ? body.harness.trim() : "unknown";
      const prs = [];
      const repos = new Set();
      for (const raw of Array.isArray(body?.prs) ? body.prs : []) {
        const parsed = normalizePrUrl(raw);
        if (parsed && !prs.includes(parsed.url)) {
          prs.push(parsed.url);
          repos.add(parsed.repo);
        }
      }
      const branches = [];
      for (const raw of Array.isArray(body?.branches) ? body.branches : []) {
        const repo = typeof raw?.repo === "string" ? raw.repo.trim().toLowerCase() : "";
        const branch = typeof raw?.branch === "string" ? raw.branch.trim() : "";
        if (repo && branch) {
          branches.push({ repo, branch });
          repos.add(repo);
        }
      }
      const watch = {
        session_id: sessionId,
        harness,
        prs,
        branches,
        repos: Array.from(repos),
        updated_at: Date.now(),
      };
      this.watches.set(sessionId, watch);
      this.pruneExpiredWatches();
      await this.persist();
      return jsonResponse({ ok: true, watch, next_seq: this.nextSeq });
    }

    if (request.method === "DELETE" && url.pathname === "/watch") {
      const sessionId = url.searchParams.get("session_id") || "";
      if (!sessionId) {
        return jsonResponse({ error: "session_id is required" }, 400);
      }
      const existed = this.watches.delete(sessionId);
      await this.persist();
      return jsonResponse({ ok: true, deleted: existed });
    }

    if (request.method === "POST" && url.pathname === "/ack") {
      const body = await request.json();
      const sessionId = typeof body?.session_id === "string" ? body.session_id.trim() : "";
      const seq = Number(body?.seq);
      if (!sessionId || !Number.isFinite(seq)) {
        return jsonResponse({ error: "session_id and numeric seq are required" }, 400);
      }
      const prev = this.acks.get(sessionId) || 0;
      this.acks.set(sessionId, Math.max(prev, seq));
      await this.persist();
      return jsonResponse({ ok: true, acked_seq: this.acks.get(sessionId) });
    }

    if (request.method === "GET" && url.pathname === "/events") {
      const sessionId = url.searchParams.get("session_id") || "";
      const harness = url.searchParams.get("harness") || "";
      const includeUnclaimed = url.searchParams.get("unclaimed") === "true";
      const explicitAfter = url.searchParams.get("after");
      const afterSeq =
        explicitAfter !== null
          ? Number(explicitAfter) || 0
          : sessionId
            ? this.acks.get(sessionId) || 0
            : 0;
      const events = this.matchingEventsFor({ sessionId, harness, includeUnclaimed }, afterSeq);
      return jsonResponse({
        events,
        next_seq: this.nextSeq,
        latest_seq: events.length ? events[events.length - 1].seq : afterSeq,
      });
    }

    if (request.method === "GET" && url.pathname === "/stream") {
      const sessionId = url.searchParams.get("session_id") || "";
      const harness = url.searchParams.get("harness") || "";
      const includeUnclaimed = url.searchParams.get("unclaimed") === "true";
      const explicitAfter = url.searchParams.get("after") || request.headers.get("Last-Event-ID");
      const afterSeq =
        explicitAfter !== null
          ? Number(explicitAfter) || 0
          : sessionId
            ? this.acks.get(sessionId) || 0
            : this.nextSeq - 1;

      const encoder = new TextEncoder();
      let client = null;
      let heartbeat = null;
      const backlog = this.matchingEventsFor({ sessionId, harness, includeUnclaimed }, afterSeq);

      const stream = new ReadableStream({
        start: (controller) => {
          client = { sessionId, harness, includeUnclaimed, controller };
          this.streams.add(client);
          controller.enqueue(encoder.encode(`: connected next_seq=${this.nextSeq}\n\n`));
          for (const event of backlog) {
            controller.enqueue(
              encoder.encode(`id: ${event.seq}\nevent: pr_watch\ndata: ${JSON.stringify(event)}\n\n`),
            );
          }
          heartbeat = setInterval(() => {
            try {
              controller.enqueue(encoder.encode(`: ping ${Date.now()}\n\n`));
            } catch {
              clearInterval(heartbeat);
              this.streams.delete(client);
            }
          }, HEARTBEAT_MS);
        },
        cancel: () => {
          if (heartbeat) {
            clearInterval(heartbeat);
          }
          if (client) {
            this.streams.delete(client);
          }
        },
      });

      return new Response(stream, {
        status: 200,
        headers: {
          "content-type": "text/event-stream; charset=utf-8",
          "cache-control": "no-cache, no-transform",
          connection: "keep-alive",
        },
      });
    }

    return jsonResponse({ error: "not found" }, 404);
  }
}
