#!/bin/sh
# PreInvocation entry point for PR watch (Antigravity): checks GitHub once at
# the start of each turn (invocationNum == 0) so activity that arrived while
# the session was idle or paused reaches the agent on resume or trigger wakeup.
# See pr-watch.py.
script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 0
command -v python3 >/dev/null 2>&1 || exit 0
exec python3 "$script_dir/pr-watch.py" --event=PreInvocation "$@"
