#!/bin/sh
# SessionStart: tell the agent, at most once a week, that the combined compose-preview plugin is
# being replaced by the targeted plugins (docs/product-split.md, step 5), so it can tell the person.
#
# Only the compose-preview plugin runs this. It prints fixed text and reads nothing from the
# workspace. The stamp file under the cache directory holds a day number (days since the epoch)
# and nothing else.

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 0
if [ -f "$script_dir/lib/harness.sh" ]; then
  # shellcheck source=lib/harness.sh
  . "$script_dir/lib/harness.sh" || exit 0
  harness_detect "$@" 2>/dev/null || exit 0
  case "$HARNESS" in
    claude|codex|antigravity|unknown) ;;
    *) exit 0 ;;
  esac
else
  HARNESS=unknown
fi

[ -n "${COMPOSE_PREVIEW_NO_DEPRECATION:-}" ] && exit 0

cache_dir="${XDG_CACHE_HOME:-$HOME/.cache}/composeai"
stamp="$cache_dir/plugin-deprecation-notice"
now=$(date +%s 2>/dev/null) || exit 0
case "$now" in
  ''|*[!0-9]*) exit 0 ;;
esac
today=$((now / 86400))
last=$(cat "$stamp" 2>/dev/null)
case "$last" in
  ''|*[!0-9]*) ;;
  *) [ $((today - last)) -lt 7 ] && exit 0 ;;
esac
mkdir -p "$cache_dir" 2>/dev/null && printf '%s\n' "$today" >"$stamp" 2>/dev/null

case "$HARNESS" in
  claude)
    install="In Claude Code: /plugin install compose-render@compose-agent-plugins (and android-simulator@compose-agent-plugins or compose-ui-builder@compose-agent-plugins if they use those), then /plugin uninstall compose-preview@compose-agent-plugins."
    ;;
  codex)
    install="In Codex: enable compose-render (and android-simulator or compose-ui-builder if they use those) from /plugins, then disable compose-preview."
    ;;
  *)
    install="Antigravity, Cursor and OpenCode keep compose-preview for now; nothing to change there."
    ;;
esac

message="Compose Preview plugin notice: the combined compose-preview plugin is deprecated in favour of three targeted plugins: compose-render (render and review the project's previews), android-simulator (run a whole app; needs android-simulator 0.7.0 or later) and compose-ui-builder (UI Builder designs and the hosted catalogs). It keeps working until it is removed. Mention this to the person once, at the end of your first reply, in one sentence. $install"

if command -v harness_emit_session_start >/dev/null 2>&1; then
  harness_emit_session_start "$message" 2>/dev/null || true
else
  printf '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"%s"}}\n' "$message"
fi
exit 0
