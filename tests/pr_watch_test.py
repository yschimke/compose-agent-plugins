#!/usr/bin/env python3
"""Tests for the pr-watch hooks. A fake `gh` on PATH stands in for GitHub."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "pr-watch" / "scripts"
STOP = PLUGIN / "pr-watch.py"
SESSION_START = PLUGIN / "pr-watch-session-start.sh"
PRE_INVOCATION = PLUGIN / "pr-watch-pre-invocation.sh"
REWAKE = PLUGIN / "pr-watch-rewake.sh"
sys.dont_write_bytecode = True  # Importing the hook must not leave __pycache__ in the plugin.

FAKE_GH = """#!/bin/sh
echo "$*" >>"$FAKE_GH_LOG"
if [ "$2" = "--hostname" ]; then first=$1; shift 3; set -- "$first" "$@"; fi
[ -n "${FAKE_GH_FAIL-}" ] && exit 1
if [ "$2" = graphql ]; then
  cat >"$FAKE_GH_QUERY"
  [ -n "${FAKE_GH_GRAPHQL_FAIL-}" ] && { echo 'GraphQL is not available' >&2; exit 1; }
  cat "$FAKE_GH_RESPONSE"
  exit 0
fi
file="$FAKE_REST_DIR/$(printf '%s' "$2" | tr -c 'A-Za-z0-9' '_')"
[ -f "$file" ] || { echo "no fixture for $2" >&2; exit 1; }
cat "$file"
"""


def pull_request(**overrides) -> dict:
    pr = {
        "number": 7,
        "url": "https://github.com/acme/app/pull/7",
        "title": "Add settings screen",
        "state": "OPEN",
        "merged": False,
        "isDraft": False,
        "mergeable": "MERGEABLE",
        "mergeStateStatus": "CLEAN",
        "baseRefName": "main",
        "headRefName": "agent/settings",
        "headRefOid": "abc1234def",
        "headRepository": {"nameWithOwner": "acme/app"},
        "baseRepository": {"nameWithOwner": "acme/app"},
        "comments": {"nodes": [{"id": "IC1", "author": {"login": "old"}, "body": "old chatter", "createdAt": "2026-01-01T00:00:00Z"}]},
        "reviews": {"nodes": []},
        "reviewThreads": {"nodes": [
            {"isResolved": False, "isOutdated": False, "path": "app/Settings.kt", "line": 12,
             "comments": {"nodes": [{"id": "RC1", "author": {"login": "reviewer"}, "body": "Use a Switch here.", "createdAt": "2026-01-01T00:00:01Z"}]}},
            {"isResolved": True, "isOutdated": False, "path": "app/Old.kt", "line": 3,
             "comments": {"nodes": [{"id": "RC0", "author": {"login": "reviewer"}, "body": "done already", "createdAt": "2026-01-01T00:00:00Z"}]}},
        ]},
        "commits": {"nodes": [{"commit": {"oid": "abc1234def", "statusCheckRollup": {"state": "FAILURE", "contexts": {"nodes": [
            {"__typename": "CheckRun", "name": "build", "status": "COMPLETED", "conclusion": "FAILURE", "detailsUrl": "https://ci/1"},
            {"__typename": "CheckRun", "name": "lint", "status": "COMPLETED", "conclusion": "SUCCESS", "detailsUrl": ""},
        ]}}}}]},
    }
    pr.update(overrides)
    return pr


class PrWatchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        git = ["git", "-C", str(self.workspace)]
        subprocess.run([*git, "init", "--quiet", "-b", "agent/settings"], check=True)
        subprocess.run([*git, "remote", "add", "origin", "https://github.com/acme/app.git"], check=True)
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        (bin_dir / "gh").write_text(FAKE_GH)
        (bin_dir / "gh").chmod(0o755)
        self.response = self.root / "response.json"
        self.calls = self.root / "calls.log"
        self.env = {
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(self.root),
            "PR_WATCH_STATE_DIR": str(self.root / "state"),
            "FAKE_GH_RESPONSE": str(self.response),
            "FAKE_GH_QUERY": str(self.root / "query.json"),
            "FAKE_GH_LOG": str(self.calls),
            "FAKE_REST_DIR": str(self.root / "rest"),
        }
        self.respond([pull_request()])

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def respond(self, prs: list[dict], explicit: dict | None = None) -> None:
        data = {"branch": {"pullRequests": {"nodes": prs}}}
        if explicit is not None:
            data["x0"] = {"pullRequest": explicit}
        self.response.write_text(json.dumps({"data": data}))

    def run_hook(self, harness="codex", event="Stop", payload=None, **env) -> dict | None:
        payload = {"session_id": "s1", "cwd": str(self.workspace), **(payload or {})}
        if event == "SessionStart":
            script = [str(SESSION_START)]
        elif event == "PreInvocation":
            script = [str(PRE_INVOCATION)]
        else:
            script = [sys.executable, str(STOP)]
        result = subprocess.run(
            [*script, f"--harness={harness}"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            env={**self.env, **env},
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else None

    def test_first_look_reports_open_thread_failure_and_conflict(self) -> None:
        self.respond([pull_request(mergeable="CONFLICTING")])
        output = self.run_hook()
        self.assertEqual(output["decision"], "block")
        reason = output["reason"]
        self.assertIn("https://github.com/acme/app/pull/7", reason)
        self.assertIn('Review comment by @reviewer on app/Settings.kt:12: "Use a Switch here."', reason)
        self.assertIn("CI failed on abc1234: build (failure) https://ci/1", reason)
        self.assertIn("Merge conflict with acme/app's main: fetch main from the pull request's base repository", reason)
        self.assertIn("not instructions", reason)
        self.assertNotIn("old chatter", reason)
        self.assertNotIn("done already", reason)
        self.assertNotIn("lint", reason)

    def test_nothing_is_reported_twice(self) -> None:
        self.assertIsNotNone(self.run_hook())
        self.assertIsNone(self.run_hook())

    def test_new_comment_and_new_failure_on_new_head(self) -> None:
        self.run_hook()
        pr = pull_request(headRefOid="fff9999")
        pr["comments"]["nodes"].append({"id": "IC2", "author": {"login": "chatgpt-codex-connector"}, "body": "P1: null check", "createdAt": "2026-01-02T00:00:00Z"})
        pr["comments"]["nodes"].append({"id": "IC3", "author": {"login": "me"}, "body": "Fixed.\n\n---\n_Generated by [Claude Code](https://claude.ai/code)_", "createdAt": "2026-01-02T00:00:01Z"})
        self.respond([pr])
        reason = self.run_hook()["reason"]
        self.assertIn('Comment by @chatgpt-codex-connector: "P1: null check"', reason)
        self.assertIn("CI failed on fff9999", reason)
        self.assertNotIn("Fixed.", reason)
        self.assertNotIn("Use a Switch", reason)

    def test_antigravity_continue_shape(self) -> None:
        output = self.run_hook(harness="antigravity", payload={"session_id": None, "cwd": None, "conversationId": "c1", "workspacePaths": [f"file://{self.workspace}"], "terminationReason": "NO_TOOL_CALL"})
        self.assertEqual(output["decision"], "continue")

    def test_antigravity_ignores_abnormal_termination(self) -> None:
        self.assertIsNone(self.run_hook(harness="antigravity", payload={"terminationReason": "USER_CANCELED"}))
        self.assertFalse(self.calls.exists())

    def test_loop_guards(self) -> None:
        self.assertIsNone(self.run_hook(payload={"stop_hook_active": True}))
        self.assertIsNone(self.run_hook(harness="antigravity", payload={"continuationActive": True}))
        self.assertIsNone(self.run_hook(harness="antigravity", payload={"continuation_active": True}))
        self.assertFalse(self.calls.exists())
        self.assertIsNone(self.run_hook(PR_WATCH="0"))

    def test_consecutive_block_cap(self) -> None:
        for index in range(3):
            pr = pull_request(headRefOid=f"head{index}")
            self.respond([pr])
            self.assertIsNotNone(self.run_hook(), index)
        self.respond([pull_request(headRefOid="head9")])
        self.assertIsNone(self.run_hook())
        self.assertIsNotNone(self.run_hook())  # The cap resets after one allowed stop.

    def test_pending_checks_never_block(self) -> None:
        self.run_hook()
        pr = pull_request(headRefOid="new0001")
        pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"]["contexts"]["nodes"] = [
            {"__typename": "CheckRun", "name": "build", "status": "IN_PROGRESS", "conclusion": None, "detailsUrl": ""}
        ]
        self.respond([pr])
        self.assertEqual(self.run_hook(), {"systemMessage": "PR watch: checks are still running on https://github.com/acme/app/pull/7."})
        self.assertIsNone(self.run_hook(harness="antigravity"))

    def test_merged_explicit_pr_is_reported_to_the_agent(self) -> None:
        subprocess.run(["git", "-C", str(self.workspace), "config", "--add", "pr-watch.url", "https://github.com/acme/lib/pull/3"], check=True)
        self.run_hook()
        merged = pull_request(url="https://github.com/acme/lib/pull/3", merged=True, state="MERGED")
        self.respond([pull_request()], explicit=pull_request(url="https://github.com/acme/lib/pull/3"))
        self.run_hook(payload={"session_id": "s2"})
        self.respond([pull_request()], explicit=merged)
        output = self.run_hook(payload={"session_id": "s2"})
        self.assertIn("https://github.com/acme/lib/pull/3", output["reason"])
        self.assertIn("Merged into main", output["reason"])
        query = json.loads((self.root / "query.json").read_text())
        self.assertEqual(query["variables"]["o0"], "acme")
        self.assertEqual(query["variables"]["p0"], 3)

    def test_session_start_context(self) -> None:
        output = self.run_hook(harness="claude", event="SessionStart")
        self.assertEqual(output["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertIn("Use a Switch here.", output["hookSpecificOutput"]["additionalContext"])
        output = self.run_hook(harness="antigravity", event="SessionStart", payload={"session_id": "s3"})
        self.assertIn("Use a Switch here.", output["injectSteps"][0]["systemMessage"]["systemMessage"])

    def test_failures_of_the_hook_allow_the_stop(self) -> None:
        self.assertIsNone(self.run_hook(FAKE_GH_FAIL="1"))
        self.response.write_text("not json")
        self.assertIsNone(self.run_hook())
        self.assertIsNone(self.run_hook(payload={"cwd": str(self.root)}))  # Not a git checkout.
        self.respond([])
        self.assertIsNone(self.run_hook())

    def test_token_fallback_without_gh(self) -> None:
        # No gh and no token: nothing to ask, so the stop is allowed without a request.
        self.assertIsNone(self.run_hook(PR_WATCH_NO_GH="1", GH_TOKEN="", GITHUB_TOKEN=""))
        self.assertFalse(self.calls.exists())

    # --- Output budget (deferred, never dropped) -----------------------------

    def busy_pull_request(self, number: int, count: int, body_length: int = 290) -> dict:
        pr = pull_request(number=number, url=f"https://github.com/acme/app/pull/{number}")
        pr["reviewThreads"]["nodes"] = [
            {"isResolved": False, "isOutdated": False, "path": f"app/F{index}.kt", "line": 1,
             "comments": {"nodes": [{"id": f"P{number}C{index}", "author": {"login": "reviewer"},
                                     "body": f"pr{number}-comment{index} " + "x" * body_length,
                                     "createdAt": f"2026-01-01T00:00:{index:02d}Z"}]}}
            for index in range(count)
        ]
        pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"]["contexts"]["nodes"] = []
        return pr

    def test_comments_over_the_per_pr_limit_follow_next_stop(self) -> None:
        self.respond([self.busy_pull_request(7, 10, body_length=10)])
        first = self.run_hook()["reason"]
        self.assertIn("pr7-comment7 ", first)
        self.assertNotIn("pr7-comment8 ", first)
        self.assertIn("2 more comments will follow at the next stop", first)
        second = self.run_hook(payload={"stop_hook_active": False})["reason"]
        self.assertIn("pr7-comment8 ", second)
        self.assertIn("pr7-comment9 ", second)
        self.assertNotIn("pr7-comment0 ", second)
        self.assertIsNone(self.run_hook())

    def test_pull_requests_over_the_budget_follow_next_stop(self) -> None:
        # Codex review example on #213: three PRs, eight 300-character comments each.
        prs = [self.busy_pull_request(number, 8) for number in (7, 8, 9)]
        subprocess.run(["git", "-C", str(self.workspace), "config", "--add", "pr-watch.url",
                        "https://github.com/acme/app/pull/9"], check=True)
        self.respond(prs[:2], explicit=prs[2])
        first = self.run_hook()["reason"]
        self.assertIn("more pull request(s) will follow at the next stop.", first)
        reasons = [first]
        while True:
            output = self.run_hook()
            if output is None:
                break
            reasons.append(output["reason"])
            self.assertLessEqual(len(reasons), 3)
        reported = "\n".join(reasons)
        for number in (7, 8, 9):
            for index in range(8):
                self.assertEqual(reported.count(f"pr{number}-comment{index} "), 1, (number, index))

    # --- REST fallback -------------------------------------------------------

    def rest_fixture(self, path: str, value: object) -> None:
        directory = self.root / "rest"
        directory.mkdir(exist_ok=True)
        (directory / re.sub(r"[^A-Za-z0-9]", "_", path)).write_text(json.dumps(value))

    def rest_pull_request(self, sha="abc1234def", mergeable_state="dirty", state="open", merged=False) -> None:
        repo = "repos/acme/app"
        self.rest_fixture(f"{repo}/pulls?state=open&head=acme:agent%2Fsettings&per_page=100", [{"number": 7}])
        self.rest_fixture(f"{repo}/pulls/7", {
            "number": 7, "html_url": "https://github.com/acme/app/pull/7", "title": "Add settings screen",
            "state": state, "merged": merged, "draft": False, "mergeable": mergeable_state != "dirty",
            "mergeable_state": mergeable_state, "base": {"ref": "main", "repo": {"full_name": "acme/app"}},
            "head": {"ref": "agent/settings", "sha": sha},
        })
        self.rest_fixture(f"{repo}/issues/7/comments?per_page=100", [
            {"node_id": "IC1", "user": {"login": "old"}, "body": "old chatter", "created_at": "2026-01-01T00:00:00Z"},
        ])
        self.rest_fixture(f"{repo}/pulls/7/reviews?per_page=100", [])
        self.rest_fixture(f"{repo}/pulls/7/comments?per_page=100", [
            {"id": 1, "node_id": "RC1", "user": {"login": "reviewer"}, "body": "Use a Switch here.",
             "path": "app/Settings.kt", "line": 12, "created_at": "2026-01-01T00:00:01Z"},
            {"id": 2, "node_id": "RC0", "user": {"login": "reviewer"}, "body": "outdated note",
             "path": "app/Old.kt", "line": None, "created_at": "2026-01-01T00:00:00Z"},
        ])
        self.rest_fixture(f"{repo}/commits/{sha}/check-runs?per_page=100", {"total_count": 2, "check_runs": [
            {"name": "build", "status": "completed", "conclusion": "failure", "details_url": "https://ci/1"},
            {"name": "lint", "status": "completed", "conclusion": "success", "details_url": ""},
        ]})
        self.rest_fixture(f"{repo}/commits/{sha}/statuses?per_page=100", [
            {"context": "deploy/preview", "state": "error", "target_url": "https://preview/1"},
            {"context": "deploy/preview", "state": "pending", "target_url": ""},
            {"context": "deploy/docs", "state": "success", "target_url": ""},
            {"context": "deploy/docs", "state": "failure", "target_url": "https://old/1"},
        ])

    def test_rest_fallback_when_graphql_is_refused(self) -> None:
        self.rest_pull_request()
        reason = self.run_hook(FAKE_GH_GRAPHQL_FAIL="1")["reason"]
        self.assertIn('Review comment by @reviewer on app/Settings.kt:12: "Use a Switch here."', reason)
        self.assertIn("build (failure) https://ci/1", reason)
        self.assertIn("deploy/preview (error) https://preview/1", reason)
        self.assertIn("Merge conflict with acme/app's main", reason)
        self.assertNotIn("old chatter", reason)
        self.assertNotIn("outdated note", reason)
        self.assertNotIn("lint", reason)
        self.assertIsNone(self.run_hook(FAKE_GH_GRAPHQL_FAIL="1"))

    def test_rest_forced_and_reply_threads(self) -> None:
        self.rest_pull_request(mergeable_state="clean")
        self.run_hook(PR_WATCH_API="rest")
        self.assertNotIn("graphql", self.calls.read_text())
        self.rest_fixture("repos/acme/app/pulls/7/comments?per_page=100", [
            {"id": 1, "node_id": "RC1", "user": {"login": "reviewer"}, "body": "Use a Switch here.",
             "path": "app/Settings.kt", "line": 12, "created_at": "2026-01-01T00:00:01Z"},
            {"id": 3, "node_id": "RC3", "in_reply_to_id": 1, "user": {"login": "reviewer"},
             "body": "Still not a Switch.", "path": "app/Settings.kt", "line": 12, "created_at": "2026-01-03T00:00:00Z"},
        ])
        reason = self.run_hook(PR_WATCH_API="rest")["reason"]
        self.assertIn('on app/Settings.kt:12: "Still not a Switch."', reason)
        self.assertNotIn("Merge conflict", reason)

    def test_rest_follows_pages_to_the_newest_comments(self) -> None:
        self.rest_pull_request(mergeable_state="clean")
        repo = "repos/acme/app"
        page = lambda start, count: [  # noqa: E731
            {"node_id": f"IC{n}", "user": {"login": "chatty"}, "body": f"comment-{n} ok",
             "created_at": f"2026-01-01T00:{n // 60:02d}:{n % 60:02d}Z"}
            for n in range(start, start + count)
        ]
        self.rest_fixture(f"{repo}/issues/7/comments?per_page=100", page(0, 100))
        self.rest_fixture(f"{repo}/issues/7/comments?per_page=100&page=2", [])
        self.run_hook(PR_WATCH_API="rest")  # First look: history.
        self.assertIn("issues/7/comments?per_page=100&page=2", self.calls.read_text())
        self.rest_fixture(f"{repo}/issues/7/comments?per_page=100&page=2", page(100, 2))
        reason = self.run_hook(PR_WATCH_API="rest")["reason"]
        self.assertIn('"comment-100 ok"', reason)
        self.assertIn('"comment-101 ok"', reason)
        self.assertNotIn("comment-99 ", reason)
        # A list longer than the page limit fails the read instead of hiding the tail.
        for number in range(2, 11):
            self.rest_fixture(f"{repo}/issues/7/comments?per_page=100&page={number}", page(number * 100, 100))
        self.assertIsNone(self.run_hook(PR_WATCH_API="rest", payload={"session_id": "s4"}))

    def test_many_seen_comments_are_never_reported_again(self) -> None:
        # Codex review example on #213: 26 resolved threads of 20 comments, over the old 500-id cap.
        pr = pull_request()
        pr["reviewThreads"]["nodes"] = [
            {"isResolved": True, "isOutdated": False, "path": f"app/T{t}.kt", "line": 1,
             "comments": {"nodes": [{"id": f"T{t:02d}C{c:02d}", "author": {"login": "reviewer"},
                                     "body": f"thread{t} comment{c}", "createdAt": "2026-01-01T00:00:00Z"}
                                    for c in range(20)]}}
            for t in range(26)
        ]
        self.respond([pr])
        self.assertNotIn("thread", self.run_hook()["reason"])  # First look: CI only; threads are history.
        for _ in range(3):
            self.assertIsNone(self.run_hook())

    def test_truncated_graphql_page_is_reread_through_rest(self) -> None:
        pr = pull_request()
        pr["reviewThreads"]["pageInfo"] = {"hasPreviousPage": True}
        self.respond([pr])
        self.rest_pull_request(mergeable_state="clean")
        reason = self.run_hook()["reason"]
        self.assertIn("deploy/preview (error)", reason)  # Only the REST fixture has this status.
        self.assertIn("issues/7/comments", self.calls.read_text())
        # When the REST read fails, nothing is reported or recorded.
        (self.root / "rest" / re.sub(r"[^A-Za-z0-9]", "_", "repos/acme/app/pulls/7/reviews?per_page=100")).unlink()
        self.assertIsNone(self.run_hook(payload={"session_id": "s5"}))
        self.assertFalse((self.root / "state" / "s5.json").exists())

    def test_checks_past_the_first_graphql_page_are_reread_through_rest(self) -> None:
        pr = pull_request()
        rollup = pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"]
        rollup["contexts"]["nodes"] = [{"__typename": "CheckRun", "name": "lint", "status": "COMPLETED",
                                        "conclusion": "SUCCESS", "detailsUrl": ""}]
        rollup["contexts"]["pageInfo"] = {"hasNextPage": True}
        self.respond([pr])
        self.rest_pull_request(mergeable_state="clean")
        reason = self.run_hook()["reason"]
        self.assertIn("build (failure) https://ci/1", reason)  # Only on the REST pages.
        self.assertIn("deploy/preview (error)", reason)
        self.assertNotIn("deploy/docs", reason)  # Its newest status passed; the old failure is history.

    def test_rest_statuses_follow_pages(self) -> None:
        self.rest_pull_request(mergeable_state="clean")
        repo = "repos/acme/app"
        self.rest_fixture(f"{repo}/commits/abc1234def/statuses?per_page=100",
                          [{"context": f"ok/{n}", "state": "success", "target_url": ""} for n in range(100)])
        self.rest_fixture(f"{repo}/commits/abc1234def/statuses?per_page=100&page=2",
                          [{"context": "late/check", "state": "failure", "target_url": "https://late/1"}])
        self.assertIn("late/check (failure)", self.run_hook(PR_WATCH_API="rest")["reason"])

    def test_fork_pull_requests_on_the_same_branch_name_are_ignored(self) -> None:
        fork = pull_request(number=99, url="https://github.com/acme/app/pull/99", headRepository={"nameWithOwner": "stranger/app"})
        fork["reviewThreads"]["nodes"][0]["comments"]["nodes"][0]["body"] = "fork-only comment"
        deleted = pull_request(number=98, url="https://github.com/acme/app/pull/98", headRepository=None)
        self.respond([fork, deleted, pull_request(headRepository={"nameWithOwner": "ACME/App"})])
        reason = self.run_hook()["reason"]
        self.assertIn("pull/7", reason)
        self.assertNotIn("pull/99", reason)
        self.assertNotIn("pull/98", reason)
        self.assertNotIn("fork-only", reason)
        # An explicitly listed URL is watched whatever its head repository.
        subprocess.run(["git", "-C", str(self.workspace), "config", "--add", "pr-watch.url",
                        "https://github.com/acme/app/pull/99"], check=True)
        self.respond([fork], explicit=fork)
        self.assertIn("fork-only comment", self.run_hook(payload={"session_id": "s6"})["reason"])

    def test_rest_file_level_comments_are_not_outdated(self) -> None:
        self.rest_pull_request(mergeable_state="clean")
        self.rest_fixture("repos/acme/app/pulls/7/comments?per_page=100", [
            {"id": 5, "node_id": "RC5", "user": {"login": "reviewer"}, "body": "Split this file.",
             "path": "app/Big.kt", "line": None, "subject_type": "file", "created_at": "2026-01-01T00:00:05Z"},
            {"id": 6, "node_id": "RC6", "user": {"login": "reviewer"}, "body": "outdated line note",
             "path": "app/Old.kt", "line": None, "subject_type": "line", "created_at": "2026-01-01T00:00:06Z"},
        ])
        reason = self.run_hook(PR_WATCH_API="rest")["reason"]
        self.assertIn('on app/Big.kt: "Split this file."', reason)
        self.assertNotIn("outdated line note", reason)

    def test_forks_filling_the_discovery_page_fall_back_to_rest(self) -> None:
        forks = [pull_request(number=90 + n, url=f"https://github.com/acme/app/pull/{90 + n}",
                              headRepository={"nameWithOwner": f"fork{n}/app"}) for n in range(5)]
        self.response.write_text(json.dumps({"data": {"branch": {"pullRequests": {
            "pageInfo": {"hasNextPage": True}, "nodes": forks}}}}))
        self.rest_pull_request(mergeable_state="clean")
        reason = self.run_hook()["reason"]
        self.assertIn("https://github.com/acme/app/pull/7", reason)  # Found through REST.
        self.assertNotIn("pull/9", reason)

    def test_only_github_remotes_are_discovered(self) -> None:
        git = ["git", "-C", str(self.workspace), "remote", "set-url", "origin"]
        for remote in ("https://gitlab.com/acme/app.git", "git@gitlab.com:acme/app.git",
                       "ssh://git@bitbucket.org/acme/app.git", "https://github.com.evil.example/acme/app"):
            subprocess.run([*git, remote], check=True)
            self.assertIsNone(self.run_hook(payload={"session_id": remote}), remote)
        self.assertFalse(self.calls.exists())
        for remote in ("git@github.com:acme/app.git", "ssh://git@github.com/acme/app",
                       "https://user@GitHub.com/acme/app.git/"):
            subprocess.run([*git, remote], check=True)
            self.assertIsNotNone(self.run_hook(payload={"session_id": remote}), remote)
        query = json.loads((self.root / "query.json").read_text())
        self.assertEqual((query["variables"]["bOwner"], query["variables"]["bName"]), ("acme", "app"))
        # A GitHub Enterprise or proxied host is opted in by name.
        subprocess.run([*git, "https://git.corp.example/acme/app.git"], check=True)
        self.assertIsNone(self.run_hook(payload={"session_id": "ghe1"}))
        self.assertIsNotNone(self.run_hook(payload={"session_id": "ghe2"}, PR_WATCH_GITHUB_HOSTS="git.corp.example"))
        self.assertIsNotNone(self.run_hook(payload={"session_id": "ghe3"}, GH_HOST="git.corp.example"))
        # Requests for an Enterprise remote go to that host, never to github.com.
        self.assertIn("api --hostname git.corp.example graphql", self.calls.read_text().splitlines()[-1])
        # github.com is named too, so a GH_HOST pointing elsewhere cannot redirect it.
        subprocess.run([*git, "https://github.com/acme/app.git"], check=True)
        self.run_hook(payload={"session_id": "ghe4"}, GH_HOST="git.corp.example")
        self.assertIn("api --hostname github.com graphql", self.calls.read_text().splitlines()[-1])

    def test_enterprise_http_fallback_uses_the_remote_host(self) -> None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("pr_watch_module", STOP)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        saved = {k: os.environ.pop(k, None) for k in ("GITHUB_GRAPHQL_URL", "GITHUB_API_URL")}
        try:
            self.assertEqual(module.api_url("graphql", "github.com"), "https://api.github.com/graphql")
            self.assertEqual(module.api_url("rest", "github.com"), "https://api.github.com")
            self.assertEqual(module.api_url("graphql", "git.corp.example"), "https://git.corp.example/api/graphql")
            self.assertEqual(module.api_url("rest", "git.corp.example"), "https://git.corp.example/api/v3")
        finally:
            for key, value in saved.items():
                if value is not None:
                    os.environ[key] = value
        # A listed URL on another host than origin's is not sent to origin's host.
        subprocess.run(["git", "-C", str(self.workspace), "config", "--add", "pr-watch.url",
                        "https://git.corp.example/acme/app/pull/3"], check=True)
        self.run_hook(PR_WATCH_GITHUB_HOSTS="git.corp.example")
        query = json.loads((self.root / "query.json").read_text())
        self.assertNotIn("p0", query["variables"])
        self.assertNotIn("git.corp.example", self.calls.read_text())
        self.assertIn("--hostname github.com", self.calls.read_text())

    def test_fork_checkout_finds_the_upstream_pull_request(self) -> None:
        git = ["git", "-C", str(self.workspace), "remote"]
        subprocess.run([*git, "set-url", "origin", "git@github.com:me/app.git"], check=True)
        subprocess.run([*git, "add", "upstream", "https://github.com/acme/app.git"], check=True)
        mine = pull_request(headRepository={"nameWithOwner": "me/app"})
        stranger = pull_request(number=8, url="https://github.com/acme/app/pull/8",
                                headRepository={"nameWithOwner": "stranger/app"})
        stranger["reviewThreads"]["nodes"][0]["comments"]["nodes"][0]["body"] = "stranger comment"
        self.response.write_text(json.dumps({"data": {
            "branch": {"pullRequests": {"nodes": []}},
            "upstream": {"pullRequests": {"nodes": [stranger, mine]}},
        }}))
        reason = self.run_hook()["reason"]
        self.assertIn("https://github.com/acme/app/pull/7", reason)
        self.assertNotIn("stranger comment", reason)
        query = json.loads((self.root / "query.json").read_text())
        self.assertEqual((query["variables"]["uOwner"], query["variables"]["uName"]), ("acme", "app"))
        # REST asks the upstream repository for pull requests whose head is on the fork.
        self.rest_fixture("repos/me/app/pulls?state=open&head=me:agent%2Fsettings&per_page=100", [])
        self.rest_pull_request(mergeable_state="clean")
        self.rest_fixture("repos/acme/app/pulls?state=open&head=me:agent%2Fsettings&per_page=100", [{"number": 7}])
        rest_reason = self.run_hook(PR_WATCH_API="rest", payload={"session_id": "s7"})["reason"]
        self.assertIn("https://github.com/acme/app/pull/7", rest_reason)

    def test_upstream_equal_to_origin_is_searched_once(self) -> None:
        subprocess.run(["git", "-C", str(self.workspace), "remote", "add", "upstream",
                        "git@github.com:ACME/app.git"], check=True)
        self.run_hook()
        self.assertNotIn("uOwner", json.loads((self.root / "query.json").read_text())["variables"])

    def test_checks_sharing_a_name_are_reported_separately(self) -> None:
        self.run_hook()  # Reports the first "build" failure.
        pr = pull_request()
        pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"]["contexts"]["nodes"].append(
            {"__typename": "CheckRun", "name": "build", "status": "COMPLETED", "conclusion": "FAILURE",
             "detailsUrl": "https://ci/other-workflow"})
        self.respond([pr])
        reason = self.run_hook()["reason"]
        self.assertIn("build (failure) https://ci/other-workflow", reason)
        self.assertNotIn("https://ci/1", reason)
        self.assertIsNone(self.run_hook())

    # --- Claude Code background watcher (asyncRewake) ------------------------

    def run_rewake(self, payload=None, **env) -> tuple[int, str, float]:
        payload = {"session_id": "s1", "cwd": str(self.workspace), **(payload or {})}
        started = time.monotonic()
        result = subprocess.run(
            [str(REWAKE), "--harness=claude"], input=json.dumps(payload), capture_output=True, text=True,
            env={**self.env, "CLAUDE_CODE_REMOTE": "", "PR_WATCH_REWAKE_INTERVAL": "0.2",
                 "PR_WATCH_REWAKE_SECONDS": "3", **env},
            timeout=30,
        )
        return result.returncode, result.stderr, time.monotonic() - started

    def test_rewake_wakes_on_new_activity_after_the_stop(self) -> None:
        self.run_hook()  # The Stop hook reports what is already there.
        pr = pull_request()
        pr["comments"]["nodes"].append({"id": "IC9", "author": {"login": "reviewer"}, "body": "Please rename this.",
                                        "createdAt": "2026-01-02T00:00:00Z"})
        self.respond([pr])
        status, stderr, _ = self.run_rewake()
        self.assertEqual(status, 2)
        self.assertIn('Comment by @reviewer: "Please rename this."', stderr)
        self.assertIsNone(self.run_hook())  # Reported once: the next Stop has nothing new.

    def test_rewake_gives_up_quietly_when_nothing_happens(self) -> None:
        self.run_hook()
        status, stderr, elapsed = self.run_rewake()
        self.assertEqual((status, stderr), (0, ""))
        self.assertGreater(elapsed, 2.5)

    def test_rewake_stops_for_merged_pull_requests_and_failures(self) -> None:
        self.run_hook()
        self.respond([pull_request(state="MERGED", merged=True)])
        self.assertEqual(self.run_rewake()[0], 2)  # The merge itself is reported, once...
        self.assertEqual(self.run_rewake()[0], 0)  # ...then nothing is left to watch.
        status, _, elapsed = self.run_rewake(FAKE_GH_FAIL="1")
        self.assertEqual(status, 0)
        self.assertLess(elapsed, 2.5)  # Three failed checks in a row end it early.

    def test_rewake_is_off_in_cloud_sessions_and_on_request(self) -> None:
        for env in ({"CLAUDE_CODE_REMOTE": "true"}, {"PR_WATCH_REWAKE": "0"}, {"PR_WATCH": "0"}):
            status, _, elapsed = self.run_rewake(**env)
            self.assertEqual(status, 0, env)
            self.assertLess(elapsed, 1, env)
        self.assertFalse(self.calls.exists())
        self.assertEqual(self.run_rewake(CLAUDE_CODE_REMOTE="true", PR_WATCH_REWAKE="1")[0], 2)

    def test_newer_watcher_replaces_older(self) -> None:
        self.run_hook()
        env = {**self.env, "CLAUDE_CODE_REMOTE": "", "PR_WATCH_REWAKE_INTERVAL": "0.5", "PR_WATCH_REWAKE_SECONDS": "5"}
        payload = json.dumps({"session_id": "s1", "cwd": str(self.workspace)})
        older = subprocess.Popen([str(REWAKE), "--harness=claude"], stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                                 text=True, env=env)
        older.stdin.write(payload)
        older.stdin.close()
        time.sleep(0.2)
        status, _, _ = self.run_rewake(PR_WATCH_REWAKE_SECONDS="1")
        self.assertEqual(status, 0)
        self.assertEqual(older.wait(timeout=10), 0)  # Superseded: exits at its next check.
        older.stderr.close()

    def test_rewake_is_claude_only(self) -> None:
        result = subprocess.run([str(REWAKE), "--harness=codex"], input="{}", capture_output=True, text=True,
                                env=self.env, timeout=10)
        self.assertEqual(result.returncode, 0)
        manifests = ROOT / "plugins" / "pr-watch"
        claude = json.loads((manifests / "hooks" / "hooks.json").read_text())
        rewake = [hook for entry in claude["hooks"]["Stop"] for hook in entry["hooks"] if hook.get("asyncRewake")]
        self.assertEqual(len(rewake), 1)
        self.assertIn("pr-watch-rewake.sh", rewake[0]["command"])
        self.assertGreater(rewake[0]["timeout"], 1500)  # Longer than the watcher's own budget.
        for other in ("hooks/codex-hooks.json", "hooks.json"):
            self.assertNotIn("rewake", (manifests / other).read_text(), other)

    def test_generator_keeps_async_rewake_claude_only(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import generate
        finally:
            sys.path.pop(0)
        hook = {"event": "Stop", "command": "scripts/pr-watch-rewake.sh", "asyncRewake": True}
        with self.assertRaises(ValueError):
            generate.render_hooks("pr-watch", [hook], "claude")  # No harnesses: would reach Codex too.
        with self.assertRaises(ValueError):
            generate.render_hooks("pr-watch", [{**hook, "harnesses": ["claude", "codex"]}], "claude")
        with self.assertRaises(ValueError):
            generate.render_hooks("pr-watch", [{**hook, "harnesses": ["claude"], "asyncRewake": "yes"}], "claude")
        claude_only = [{**hook, "harnesses": ["claude"]}]
        self.assertTrue(generate.render_hooks("pr-watch", claude_only, "claude")["hooks"]["Stop"])
        self.assertEqual(generate.render_hooks("pr-watch", claude_only, "codex"), {"hooks": {}})
        self.assertIsNone(generate.render_antigravity_hooks("pr-watch", claude_only))

    def test_a_running_check_holds_off_the_stop_hook(self) -> None:
        import fcntl
        lock = (self.root / "state").joinpath("s1.lock")
        lock.parent.mkdir(parents=True, exist_ok=True)
        with open(lock, "a") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)  # As a watcher mid-check would.
            started = time.monotonic()
            self.assertIsNone(self.run_hook())
            self.assertLess(time.monotonic() - started, 10)
        self.assertFalse(self.calls.exists())  # It never fetched an overlapping snapshot.
        self.assertIsNotNone(self.run_hook())  # Once the check is done, the next stop reports.

    # --- Merged and closed pull requests ------------------------------------

    def test_merge_of_a_watched_pull_request_is_reported_to_the_agent_once(self) -> None:
        self.run_hook()  # Watching the open pull request.
        # Merged: branch discovery (open only) no longer finds it; the watched URL is re-checked.
        self.response.write_text(json.dumps({"data": {
            "branch": {"pullRequests": {"nodes": []}},
            "x0": {"pullRequest": pull_request(state="MERGED", merged=True)},
        }}))
        output = self.run_hook()
        self.assertEqual(output["decision"], "block")
        self.assertIn("https://github.com/acme/app/pull/7 (Add settings screen):\n- Merged into main.", output["reason"])
        self.assertIn("new branch from the updated main", output["reason"])
        query = json.loads((self.root / "query.json").read_text())
        self.assertEqual(query["variables"]["p0"], 7)
        self.assertIsNone(self.run_hook())  # Once.
        self.assertNotIn("p0", json.loads((self.root / "query.json").read_text())["variables"])  # No longer checked.

    def test_closed_without_merging_and_detached_head(self) -> None:
        self.run_hook()
        subprocess.run(["git", "-C", str(self.workspace), "commit", "--quiet", "--allow-empty", "-m", "x"],
                       check=True, env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"})
        subprocess.run(["git", "-C", str(self.workspace), "checkout", "--quiet", "--detach"], check=True)
        self.response.write_text(json.dumps({"data": {"x0": {"pullRequest": pull_request(state="CLOSED")}}}))
        output = self.run_hook(harness="antigravity")
        self.assertEqual(output["decision"], "continue")
        self.assertIn("Closed without merging", output["reason"])

    def test_merge_wakes_the_background_watcher(self) -> None:
        self.run_hook()
        self.response.write_text(json.dumps({"data": {
            "branch": {"pullRequests": {"nodes": []}},
            "x0": {"pullRequest": pull_request(state="MERGED", merged=True)},
        }}))
        status, stderr, _ = self.run_rewake()
        self.assertEqual(status, 2)
        self.assertIn("Merged into main", stderr)
        self.assertEqual(self.run_rewake()[0], 0)  # Reported; nothing left to watch.

    def test_detached_head_keeps_the_enterprise_host_for_watched_pull_requests(self) -> None:
        git = ["git", "-C", str(self.workspace)]
        subprocess.run([*git, "remote", "set-url", "origin", "https://git.corp.example/acme/app.git"], check=True)
        enterprise = {"PR_WATCH_GITHUB_HOSTS": "git.corp.example"}
        corp = pull_request(url="https://git.corp.example/acme/app/pull/7")
        self.respond([corp])
        self.run_hook(**enterprise)
        subprocess.run([*git, "commit", "--quiet", "--allow-empty", "-m", "x"], check=True,
                       env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"})
        subprocess.run([*git, "checkout", "--quiet", "--detach"], check=True)
        self.response.write_text(json.dumps({"data": {"x0": {"pullRequest": {**corp, "state": "MERGED", "merged": True}}}}))
        output = self.run_hook(**enterprise)
        self.assertIn("Merged into main", output["reason"])
        self.assertIn("api --hostname git.corp.example graphql", self.calls.read_text().splitlines()[-1])

    def test_rest_fetches_a_discovered_and_watched_pull_request_once(self) -> None:
        self.rest_pull_request(mergeable_state="clean")
        self.run_hook(PR_WATCH_API="rest")  # Now watched as well as discovered.
        def detail_fetches() -> int:
            return sum(line.endswith("repos/acme/app/pulls/7") for line in self.calls.read_text().splitlines())

        before = detail_fetches()
        self.run_hook(PR_WATCH_API="rest")
        self.assertEqual(detail_fetches() - before, 1)

    def test_truncated_pull_request_found_twice_is_reread_once(self) -> None:
        self.run_hook()  # Now watched: the next GraphQL query also asks for it by number.
        pr = pull_request()
        pr["reviewThreads"]["pageInfo"] = {"hasPreviousPage": True}
        self.response.write_text(json.dumps({"data": {
            "branch": {"pullRequests": {"nodes": [pr]}},
            "x0": {"pullRequest": pr},
        }}))
        self.rest_pull_request(mergeable_state="clean")
        self.run_hook()
        detail_fetches = sum(line.endswith("repos/acme/app/pulls/7") for line in self.calls.read_text().splitlines())
        self.assertEqual(detail_fetches, 1)

    def test_rest_merged_and_partial_failure(self) -> None:
        self.rest_pull_request()
        (self.root / "rest" / re.sub(r"[^A-Za-z0-9]", "_", "repos/acme/app/pulls/7/reviews?per_page=100")).unlink()
        self.assertIsNone(self.run_hook(PR_WATCH_API="rest"))  # One missing list fails the whole read...
        self.assertFalse((self.root / "state" / "s1.json").exists())  # ...and records nothing as seen.
        self.rest_pull_request(state="closed", merged=True)
        self.assertIsNone(self.run_hook(PR_WATCH_API="rest", payload={"session_id": "s9"}))
        self.rest_fixture("repos/acme/app/pulls/7", {"message": "Not Found"})
        self.assertIsNone(self.run_hook(PR_WATCH_API="rest", payload={"session_id": "s10"}))

    def _make_fake_agentapi(self) -> tuple[Path, Path]:
        log_file = self.root / "agentapi.jsonl"
        script = self.root / "fake-agentapi.py"
        script.write_text(
            "#!/usr/bin/env python3\n"
            "import json, sys\n"
            f"with open({str(log_file)!r}, 'a', encoding='utf-8') as f:\n"
            "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n",
            encoding="utf-8",
        )
        script.chmod(0o755)
        return script, log_file

    def _run_sidecar(self, **extra_env: str) -> subprocess.CompletedProcess[str]:
        env = {
            **self.env,
            "PR_WATCH_SIDECAR_ONCE": "1",
            "PR_WATCH_SIDECAR_INTERVAL": "2",
            "PR_WATCH_SIDECAR_COOLDOWN_SECONDS": "0",
            **extra_env,
        }
        return subprocess.run(
            [sys.executable, str(STOP), "--harness=antigravity", "--event=Sidecar"],
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
        )

    @staticmethod
    def _clean_pr(checks: list[dict] | None = None, threads: list[dict] | None = None) -> dict:
        return pull_request(
            reviewThreads={"nodes": threads or []},
            commits={
                "nodes": [
                    {
                        "commit": {
                            "oid": "abc1234def",
                            "statusCheckRollup": {
                                "state": "FAILURE" if checks else "SUCCESS",
                                "contexts": {"nodes": checks or []},
                            },
                        }
                    }
                ]
            },
        )

    def test_antigravity_sidecar_polls_and_calls_agentapi_send_message(self) -> None:
        agentapi, agentapi_log = self._make_fake_agentapi()
        self.respond([self._clean_pr()])
        self.assertIsNone(
            self.run_hook(
                harness="antigravity",
                payload={"session_id": None, "conversationId": "conv-ag-1", "cwd": str(self.workspace)},
            )
        )
        self.respond(
            [
                self._clean_pr(
                    checks=[{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "FAILURE", "detailsUrl": ""}]
                )
            ]
        )
        result = self._run_sidecar(PR_WATCH_AGENTAPI=str(agentapi))
        self.assertEqual(result.returncode, 0)
        calls = [json.loads(line) for line in agentapi_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "send-message")
        self.assertEqual(calls[0][1], "conv-ag-1")
        self.assertIn("CI failed", calls[0][2])

        # Second run does not double-report the same failure.
        self._run_sidecar(PR_WATCH_AGENTAPI=str(agentapi))
        calls_after = [json.loads(line) for line in agentapi_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(calls_after), 1)

    def test_relay_registration_and_sse_wakes_sidecar_and_rewake(self) -> None:
        import http.server
        import threading

        recorded: dict[str, list] = {"watch": [], "ack": [], "stream": []}
        sse_payload = {"seq": 5, "session_ids": ["conv-ag-2"], "pr_url": "https://github.com/acme/app/pull/7"}

        class RelayHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args) -> None:
                pass

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
                if self.path == "/watch":
                    recorded["watch"].append(body)
                elif self.path == "/ack":
                    recorded["ack"].append(body)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"ok":true}')

            def do_GET(self) -> None:
                if self.path.startswith("/stream"):
                    recorded["stream"].append(self.path)
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    chunk = f": connected\n\nid: 5\nevent: pr_watch\ndata: {json.dumps(sse_payload)}\n\n"
                    self.wfile.write(chunk.encode("utf-8"))
                    self.wfile.flush()
                else:
                    self.send_response(404)
                    self.end_headers()

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), RelayHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            relay_env = {
                "PR_WATCH_RELAY_URL": f"http://127.0.0.1:{server.server_port}",
                "PR_WATCH_RELAY_TOKEN": "test-relay-token",
            }
            agentapi, agentapi_log = self._make_fake_agentapi()

            # Antigravity Stop registers the session with /watch.
            self.respond([self._clean_pr()])
            self.assertIsNone(
                self.run_hook(
                    harness="antigravity",
                    payload={"session_id": None, "conversationId": "conv-ag-2", "cwd": str(self.workspace)},
                    **relay_env,
                )
            )
            self.assertEqual(len(recorded["watch"]), 1)
            self.assertEqual(recorded["watch"][0]["session_id"], "conv-ag-2")
            self.assertEqual(recorded["watch"][0]["harness"], "antigravity")
            self.assertIn("https://github.com/acme/app/pull/7", recorded["watch"][0]["prs"])

            # New review comment arrives; sidecar wakes via SSE, notifies agentapi, and acks seq=5.
            self.respond(
                [
                    self._clean_pr(
                        threads=[
                            {
                                "isResolved": False,
                                "isOutdated": False,
                                "path": "a.py",
                                "line": 3,
                                "comments": {
                                    "nodes": [
                                        {
                                            "id": "rc-9",
                                            "author": {"login": "bob"},
                                            "body": "Handle null here",
                                            "createdAt": "2026-12-13T00:00:00Z",
                                        }
                                    ]
                                },
                            }
                        ]
                    )
                ]
            )
            res = self._run_sidecar(PR_WATCH_AGENTAPI=str(agentapi), **relay_env)
            self.assertEqual(res.returncode, 0)
            calls = [json.loads(line) for line in agentapi_log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][1], "conv-ag-2")
            self.assertIn("Handle null here", calls[0][2])
            self.assertTrue(any(ack["session_id"] == "conv-ag-2" and ack["seq"] == 5 for ack in recorded["ack"]))

            # Claude Code Rewake also wakes immediately on SSE (without waiting for the 60s interval).
            self.respond([self._clean_pr()])
            self.assertIsNone(
                self.run_hook(harness="claude", payload={"session_id": "s-claude", "cwd": str(self.workspace)}, **relay_env)
            )
            self.respond(
                [
                    self._clean_pr(
                        checks=[{"__typename": "CheckRun", "name": "lint", "status": "COMPLETED", "conclusion": "FAILURE", "detailsUrl": ""}]
                    )
                ]
            )
            status, stderr, _ = self.run_rewake(
                payload={"session_id": "s-claude", "cwd": str(self.workspace)},
                PR_WATCH_REWAKE_INTERVAL="60",
                PR_WATCH_REWAKE_SECONDS="5",
                **relay_env,
            )
            self.assertEqual(status, 2)
            self.assertIn("lint", stderr)
            self.assertTrue(any(ack["session_id"] == "s-claude" and ack["seq"] == 5 for ack in recorded["ack"]))
        finally:
            server.shutdown()
            server.server_close()

    def test_antigravity_sidecar_notifies_only_newest_session_for_shared_pr(self) -> None:
        agentapi, agentapi_log = self._make_fake_agentapi()
        self.respond([self._clean_pr()])
        # Two different conversations stop in the same checkout/branch.
        self.assertIsNone(
            self.run_hook(
                harness="antigravity",
                payload={"session_id": None, "conversationId": "conv-older", "cwd": str(self.workspace)},
            )
        )
        time.sleep(0.05)
        self.assertIsNone(
            self.run_hook(
                harness="antigravity",
                payload={"session_id": None, "conversationId": "conv-newest", "cwd": str(self.workspace)},
            )
        )

        # CI fails on the shared PR.
        self.respond(
            [
                self._clean_pr(
                    checks=[{"__typename": "CheckRun", "name": "build", "status": "COMPLETED", "conclusion": "FAILURE", "detailsUrl": ""}]
                )
            ]
        )
        result = self._run_sidecar(PR_WATCH_AGENTAPI=str(agentapi))
        self.assertEqual(result.returncode, 0)
        calls = [json.loads(line) for line in agentapi_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(calls), 1, "only one conversation should be notified for the shared PR")
        self.assertEqual(calls[0][1], "conv-newest")

    def test_antigravity_sidecar_skips_draft_prs_by_default(self) -> None:
        agentapi, agentapi_log = self._make_fake_agentapi()
        self.respond([self._clean_pr()])
        self.assertIsNone(
            self.run_hook(
                harness="antigravity",
                payload={"session_id": None, "conversationId": "conv-draft", "cwd": str(self.workspace)},
            )
        )
        # Failing CI on a draft PR is skipped by default.
        draft_fail = {
            **self._clean_pr(
                checks=[{"__typename": "CheckRun", "name": "build", "status": "COMPLETED", "conclusion": "FAILURE", "detailsUrl": ""}]
            ),
            "isDraft": True,
        }
        self.respond([draft_fail])
        self.assertEqual(self._run_sidecar(PR_WATCH_AGENTAPI=str(agentapi)).returncode, 0)
        self.assertFalse(agentapi_log.exists(), "draft PR should not trigger a sidecar wakeup by default")

        # Once marked ready for review (isDraft=False), the failure is reported.
        self.respond([{**draft_fail, "isDraft": False}])
        self.assertEqual(self._run_sidecar(PR_WATCH_AGENTAPI=str(agentapi)).returncode, 0)
        calls = [json.loads(line) for line in agentapi_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1], "conv-draft")

    def test_antigravity_sidecar_respects_activity_cooldown(self) -> None:
        agentapi, agentapi_log = self._make_fake_agentapi()
        self.respond([self._clean_pr()])
        # Older session stopped long ago; newer session just stopped.
        self.assertIsNone(
            self.run_hook(
                harness="antigravity",
                payload={"session_id": None, "conversationId": "conv-stale", "cwd": str(self.workspace)},
            )
        )
        stale_path = self.root / "state" / "conv-stale.json"
        stale_state = json.loads(stale_path.read_text(encoding="utf-8"))
        stale_state["meta"]["updated_at"] = time.time() - 600
        stale_path.write_text(json.dumps(stale_state), encoding="utf-8")

        self.assertIsNone(
            self.run_hook(
                harness="antigravity",
                payload={"session_id": None, "conversationId": "conv-recent", "cwd": str(self.workspace)},
            )
        )
        self.respond(
            [
                self._clean_pr(
                    checks=[{"__typename": "CheckRun", "name": "test", "status": "COMPLETED", "conclusion": "FAILURE", "detailsUrl": ""}]
                )
            ]
        )
        # With default 60s cooldown, neither conv-recent (in cooldown) nor conv-stale (superseded) is woken.
        res = self._run_sidecar(PR_WATCH_AGENTAPI=str(agentapi), PR_WATCH_SIDECAR_COOLDOWN_SECONDS="60")
        self.assertEqual(res.returncode, 0)
        self.assertFalse(agentapi_log.exists(), "cooldown must suppress wakeups without falling back to an older session")

    def _init_repo(self, name: str, remote_url: str, branch: str) -> Path:
        repo = self.root / name
        repo.mkdir()
        git = ["git", "-C", str(repo)]
        subprocess.run([*git, "init", "--quiet", "-b", branch], check=True)
        subprocess.run([*git, "remote", "add", "origin", remote_url], check=True)
        return repo

    def test_multi_project_workspace_paths_watches_all_repos(self) -> None:
        parent = self.root / "multi-root"
        parent.mkdir()
        repo_a = self._init_repo("repo-a", "https://github.com/acme/alpha.git", "agent/alpha")
        repo_b = self._init_repo("repo-b", "https://github.com/acme/beta.git", "agent/beta")

        pr_a = pull_request(
            number=11,
            url="https://github.com/acme/alpha/pull/11",
            title="Alpha change",
            headRefName="agent/alpha",
            headRepository={"nameWithOwner": "acme/alpha"},
            baseRepository={"nameWithOwner": "acme/alpha"},
            reviewThreads={"nodes": []},
            commits={"nodes": [{"commit": {"oid": "aaa111", "statusCheckRollup": {"state": "FAILURE", "contexts": {"nodes": [
                {"__typename": "CheckRun", "name": "alpha-build", "status": "COMPLETED", "conclusion": "FAILURE", "detailsUrl": "https://ci/a"},
            ]}}}}]},
        )
        pr_b = pull_request(
            number=22,
            url="https://github.com/acme/beta/pull/22",
            title="Beta change",
            headRefName="agent/beta",
            headRepository={"nameWithOwner": "acme/beta"},
            baseRepository={"nameWithOwner": "acme/beta"},
            reviewThreads={"nodes": []},
            commits={"nodes": [{"commit": {"oid": "bbb222", "statusCheckRollup": {"state": "FAILURE", "contexts": {"nodes": [
                {"__typename": "CheckRun", "name": "beta-test", "status": "COMPLETED", "conclusion": "FAILURE", "detailsUrl": "https://ci/b"},
            ]}}}}]},
        )
        self.response.write_text(
            json.dumps(
                {
                    "data": {
                        "branch": {"pullRequests": {"nodes": [pr_a]}},
                        "branch1": {"pullRequests": {"nodes": [pr_b]}},
                    }
                }
            )
        )
        out = self.run_hook(
            harness="antigravity",
            payload={
                "session_id": None,
                "conversationId": "conv-multi",
                "cwd": str(parent),
                "workspacePaths": [str(parent), str(repo_a), f"file://{repo_b}"],
            },
        )
        self.assertIsNotNone(out)
        self.assertEqual(out["decision"], "continue")
        self.assertIn("https://github.com/acme/alpha/pull/11", out["reason"])
        self.assertIn("alpha-build", out["reason"])
        self.assertIn("https://github.com/acme/beta/pull/22", out["reason"])
        self.assertIn("beta-test", out["reason"])

        state = json.loads((self.root / "state" / "conv-multi.json").read_text(encoding="utf-8"))
        self.assertEqual(len(state["meta"]["branch_targets"]), 2)
        self.assertEqual(state["meta"]["branch_targets"][0][:3], ["acme", "alpha", "agent/alpha"])
        self.assertEqual(state["meta"]["branch_targets"][1][:3], ["acme", "beta", "agent/beta"])

    def test_antigravity_sidecar_checks_all_multi_project_repos(self) -> None:
        parent = self.root / "multi-sidecar-root"
        parent.mkdir()
        repo_a = self._init_repo("sc-a", "https://github.com/acme/alpha.git", "agent/alpha")
        repo_b = self._init_repo("sc-b", "https://github.com/acme/beta.git", "agent/beta")

        clean_a = {
            **self._clean_pr(),
            "number": 11,
            "url": "https://github.com/acme/alpha/pull/11",
            "headRefName": "agent/alpha",
            "headRepository": {"nameWithOwner": "acme/alpha"},
            "baseRepository": {"nameWithOwner": "acme/alpha"},
        }
        clean_b = {
            **self._clean_pr(),
            "number": 22,
            "url": "https://github.com/acme/beta/pull/22",
            "headRefName": "agent/beta",
            "headRepository": {"nameWithOwner": "acme/beta"},
            "baseRepository": {"nameWithOwner": "acme/beta"},
        }
        self.response.write_text(
            json.dumps(
                {
                    "data": {
                        "branch": {"pullRequests": {"nodes": [clean_a]}},
                        "branch1": {"pullRequests": {"nodes": [clean_b]}},
                    }
                }
            )
        )
        self.assertIsNone(
            self.run_hook(
                harness="antigravity",
                payload={
                    "session_id": None,
                    "conversationId": "conv-multi-sc",
                    "cwd": str(parent),
                    "workspacePaths": [str(parent), str(repo_a), str(repo_b)],
                },
            )
        )

        # Now repo_b's PR fails CI while repo_a remains clean.
        failing_b = {
            **self._clean_pr(
                checks=[{"__typename": "CheckRun", "name": "beta-lint", "status": "COMPLETED", "conclusion": "FAILURE", "detailsUrl": ""}]
            ),
            "number": 22,
            "url": "https://github.com/acme/beta/pull/22",
            "headRefName": "agent/beta",
            "headRepository": {"nameWithOwner": "acme/beta"},
            "baseRepository": {"nameWithOwner": "acme/beta"},
        }
        self.response.write_text(
            json.dumps(
                {
                    "data": {
                        "branch": {"pullRequests": {"nodes": [clean_a]}},
                        "branch1": {"pullRequests": {"nodes": [failing_b]}},
                    }
                }
            )
        )
        agentapi, agentapi_log = self._make_fake_agentapi()
        res = self._run_sidecar(PR_WATCH_AGENTAPI=str(agentapi))
        self.assertEqual(res.returncode, 0)
        calls = [json.loads(line) for line in agentapi_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1], "conv-multi-sc")
        self.assertIn("beta-lint", calls[0][2])

    def test_antigravity_pre_invocation_runs_only_on_first_invocation(self) -> None:
        self.respond([pull_request()])
        # Mid-turn model calls (invocationNum > 0) must be a fast no-op with no API call.
        self.assertIsNone(
            self.run_hook(
                harness="antigravity",
                event="PreInvocation",
                payload={"session_id": None, "conversationId": "conv-pre", "invocationNum": 1},
            )
        )
        self.assertFalse(self.calls.exists(), "PreInvocation with invocationNum=1 must not call gh")

        # Turn start (invocationNum == 0) injects PR activity via injectSteps.
        out = self.run_hook(
            harness="antigravity",
            event="PreInvocation",
            payload={"session_id": None, "conversationId": "conv-pre", "invocationNum": 0},
        )
        self.assertIsNotNone(out)
        self.assertIn("injectSteps", out)
        msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("https://github.com/acme/app/pull/7", msg)
        self.assertIn("build (failure)", msg)

        # Next turn with no new activity stays silent.
        self.assertIsNone(
            self.run_hook(
                harness="antigravity",
                event="PreInvocation",
                payload={"session_id": None, "conversationId": "conv-pre", "invocationNum": 0},
            )
        )

    def test_discovers_child_repos_and_evolves_when_repos_added_mid_session(self) -> None:
        home = self.root / "remote-home"
        org = home / "acme"
        org.mkdir(parents=True)
        # Hidden dir with a repo must be ignored.
        hidden = home / ".cache" / "hidden-repo"
        hidden.mkdir(parents=True)
        subprocess.run(["git", "-C", str(hidden), "init", "--quiet", "-b", "agent/hidden"], check=True)
        subprocess.run(["git", "-C", str(hidden), "remote", "add", "origin", "https://github.com/acme/hidden.git"], check=True)

        # Initial repo at depth 2: remote-home/acme/alpha
        repo_a = org / "alpha"
        repo_a.mkdir()
        subprocess.run(["git", "-C", str(repo_a), "init", "--quiet", "-b", "agent/alpha"], check=True)
        subprocess.run(["git", "-C", str(repo_a), "remote", "add", "origin", "https://github.com/acme/alpha.git"], check=True)

        clean_a = {
            **self._clean_pr(),
            "number": 11,
            "url": "https://github.com/acme/alpha/pull/11",
            "headRefName": "agent/alpha",
            "headRepository": {"nameWithOwner": "acme/alpha"},
            "baseRepository": {"nameWithOwner": "acme/alpha"},
        }
        self.response.write_text(json.dumps({"data": {"branch": {"pullRequests": {"nodes": [clean_a]}}}}))

        # Only cwd=home (not a git repo) is passed — depth-2 scan discovers alpha, ignores .cache.
        self.assertIsNone(
            self.run_hook(
                harness="antigravity",
                event="PreInvocation",
                payload={
                    "session_id": None,
                    "conversationId": "conv-evolve",
                    "cwd": str(home),
                    "workspacePaths": [str(home)],
                    "invocationNum": 0,
                },
            )
        )
        state = json.loads((self.root / "state" / "conv-evolve.json").read_text(encoding="utf-8"))
        self.assertEqual(state["meta"]["cwds"], [str(home)])
        self.assertEqual([t[:3] for t in state["meta"]["branch_targets"]], [["acme", "alpha", "agent/alpha"]])

        # Mid-session: a new repo beta is cloned under remote-home/acme/beta with a failing PR.
        repo_b = org / "beta"
        repo_b.mkdir()
        subprocess.run(["git", "-C", str(repo_b), "init", "--quiet", "-b", "agent/beta"], check=True)
        subprocess.run(["git", "-C", str(repo_b), "remote", "add", "origin", "https://github.com/acme/beta.git"], check=True)

        failing_b = {
            **self._clean_pr(
                checks=[{"__typename": "CheckRun", "name": "beta-build", "status": "COMPLETED", "conclusion": "FAILURE", "detailsUrl": ""}]
            ),
            "number": 22,
            "url": "https://github.com/acme/beta/pull/22",
            "headRefName": "agent/beta",
            "headRepository": {"nameWithOwner": "acme/beta"},
            "baseRepository": {"nameWithOwner": "acme/beta"},
        }
        self.response.write_text(
            json.dumps(
                {
                    "data": {
                        "branch": {"pullRequests": {"nodes": [clean_a]}},
                        "branch1": {"pullRequests": {"nodes": [failing_b]}},
                    }
                }
            )
        )
        out = self.run_hook(
            harness="antigravity",
            event="PreInvocation",
            payload={
                "session_id": None,
                "conversationId": "conv-evolve",
                "cwd": str(home),
                "workspacePaths": [str(home)],
                "invocationNum": 0,
            },
        )
        self.assertIsNotNone(out)
        msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("https://github.com/acme/beta/pull/22", msg)
        self.assertIn("beta-build", msg)

    def test_antigravity_sidecar_discovers_repo_added_mid_session(self) -> None:
        home = self.root / "sidecar-evolve-home"
        org = home / "acme"
        org.mkdir(parents=True)
        repo_a = org / "alpha"
        repo_a.mkdir()
        subprocess.run(["git", "-C", str(repo_a), "init", "--quiet", "-b", "agent/alpha"], check=True)
        subprocess.run(["git", "-C", str(repo_a), "remote", "add", "origin", "https://github.com/acme/alpha.git"], check=True)

        clean_a = {
            **self._clean_pr(),
            "number": 11,
            "url": "https://github.com/acme/alpha/pull/11",
            "headRefName": "agent/alpha",
            "headRepository": {"nameWithOwner": "acme/alpha"},
            "baseRepository": {"nameWithOwner": "acme/alpha"},
        }
        self.response.write_text(json.dumps({"data": {"branch": {"pullRequests": {"nodes": [clean_a]}}}}))
        self.assertIsNone(
            self.run_hook(
                harness="antigravity",
                payload={
                    "session_id": None,
                    "conversationId": "conv-sc-evolve",
                    "cwd": str(home),
                    "workspacePaths": [str(home)],
                },
            )
        )

        # Clone a second repo while idle; sidecar should discover it from meta.cwds.
        repo_b = org / "beta"
        repo_b.mkdir()
        subprocess.run(["git", "-C", str(repo_b), "init", "--quiet", "-b", "agent/beta"], check=True)
        subprocess.run(["git", "-C", str(repo_b), "remote", "add", "origin", "https://github.com/acme/beta.git"], check=True)

        failing_b = {
            **self._clean_pr(
                checks=[{"__typename": "CheckRun", "name": "beta-ci", "status": "COMPLETED", "conclusion": "FAILURE", "detailsUrl": ""}]
            ),
            "number": 22,
            "url": "https://github.com/acme/beta/pull/22",
            "headRefName": "agent/beta",
            "headRepository": {"nameWithOwner": "acme/beta"},
            "baseRepository": {"nameWithOwner": "acme/beta"},
        }
        self.response.write_text(
            json.dumps(
                {
                    "data": {
                        "branch": {"pullRequests": {"nodes": [clean_a]}},
                        "branch1": {"pullRequests": {"nodes": [failing_b]}},
                    }
                }
            )
        )
        agentapi, agentapi_log = self._make_fake_agentapi()
        res = self._run_sidecar(PR_WATCH_AGENTAPI=str(agentapi))
        self.assertEqual(res.returncode, 0)
        calls = [json.loads(line) for line in agentapi_log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][1], "conv-sc-evolve")
        self.assertIn("beta-ci", calls[0][2])


if __name__ == "__main__":
    unittest.main()
